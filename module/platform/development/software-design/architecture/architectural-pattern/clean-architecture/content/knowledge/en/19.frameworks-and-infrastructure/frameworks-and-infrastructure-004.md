# Separating Environment Configuration, Credentials, and Connection Pools from Business Logic

An order management system runs on a developer machine with a local database; in staging and production, it uses different databases, different token-verification key sets, different partner access credentials, and different connection pool limits. A hasty implementation lets `GetMyOrders` read `process.env.DATABASE_URL` directly, instantiate `new Pool()` on every execution, decode an access token, and query SQL to fetch the user's orders.

At first this looks convenient: one class does everything. Yet merely changing the deployment environment, rotating the database password, increasing concurrent requests, or swapping the HTTP framework forces **changes to the use case**. If secrets slip into output DTOs, logs, or exception messages, the risk escalates to **credential leakage and broken authorization boundaries**. Creating a new pool per request can quickly exhaust the database's connection limit.

In **Clean Architecture**, deployment environment settings, secrets, connections, pools, and frameworks are **outer-ring details**. The **domain** owns business invariants; the **application/use case** owns goals and action permissions; **ports** express needed capabilities; **interface adapters/infrastructure** talk to real systems; and the **composition root** reads configuration, builds concrete adapters, and wires dependencies according to the **Dependency Rule**.

This lesson belongs to the **Frameworks and Infrastructure** chapter: **separating environment configuration, credentials, and connection pools from business logic**. It uses an API to **list a customer's own orders** alongside a shipping quote gateway to illustrate distinct boundaries.

After this lesson, you can:

- Distinguish **business policy**, **deployment configuration**, **secrets**, **actor identity**, and **lifecycle-managed infrastructure** such as connection pools.
- Explain why a use case must not read `process.env`, use `PrismaClient`/`pg.Pool`, know API keys, or hold HTTP `Request` objects.
- Create an **application port** for reading orders, check permissions in the use case, and let the SQL adapter execute tenant-scoped queries.
- Design a validated, fail-fast **environment configuration loader** that separates public configuration from sensitive secrets.
- Place **secret providers** and token verifiers in the outer ring, never confusing service credentials with end-user permissions.
- Manage **one pool per application process lifecycle**, acquire/release properly, pin a single connection per transaction, and clean up on shutdown.
- Handle pool exhaustion, timeouts, credential rotation, autoscaling, and infrastructure errors without leaking drivers or secrets across boundaries.
- Test dependency isolation, configuration, authentication, pooling, transaction cleanup, and security scenarios.

## 1. Five categories of data/objects that must never be mixed

One way to reduce coupling is to classify information **before** placing it into constructors or interfaces:

| Category | Examples | Who owns its meaning? | Where should it live? |
| --- | --- | --- | --- |
| **Business policy** | `CANCELLED` orders cannot be shipped; customers see only their own orders. | Domain/application. | Entities, use cases, authorization policies in inner rings. |
| **Deployment configuration** | HTTP port, DB host, pool max, timeouts, JWT issuer. | Operations and composition root. | Infrastructure/bootstrap, typed internal outer-ring config. |
| **Secrets** | DB password, carrier API key, private keys. | Secret management/operations. | Secret provider, credential adapters; never in business DTOs. |
| **Caller identity and permissions** | Verified `tenantId`, `customerId`, scopes. | Auth adapter verifies; application decides action permission. | Verified actor passed into each use case invocation. |
| **Runtime resources** | DB pool, connections/sessions, HTTP clients, token verifiers, caches. | Infrastructure and composition root. | Scoped appropriately per application/request/operation. |

Not all configuration is secret. `POOL_MAX=8` or `HTTP_PORT=8080` are typically operational parameters; passwords, private keys, and access tokens are sensitive. Even **non-secret configuration must not leak into the domain**, because maximum connection count is not a rule about order status.

### 1.1. Service credentials differ from end-user identity

Three things casually lumped together as "auth":

1. **Database credentials**: authenticate the *application* when connecting to the database (service account, managed identity, or DB access token).
2. **Carrier API key**: authenticates *our service* when calling the shipping carrier API.
3. **User access token**: authenticates the *caller* against our API; once verified, yields a `VerifiedActor`.

A valid DB password does **not** prove a customer may read an order. A valid access token does **not** prove the DB pool has sufficient `SELECT` privileges. A `403` response from a shipping carrier may mean our integration API key is wrong, **not** that the customer lacks business permission.

### 1.2. Two data flows across the system

**Control flow at startup**:

~~~text
Environment / Secret store / Deployment settings
                 ↓
      Configuration adapter (validate)
                 ↓
           Composition root
                 ↓
     Pool + JWT verifier + Gateways
                 ↓
        Inject into adapters
~~~

**Processing flow on a request**:

~~~text
Authorization header → authentication adapter → VerifiedActor
HTTP input              → controller              → use case
                                                  → OrderSummaryReader port
                                                  → SQL adapter + shared pool
                                           result → presenter/HTTP response
~~~

The two flows **must not merge**: the use case receives the actor and ports, never the secrets used to construct those ports.

## 2. Dependency Rule: configuration and connections flow inward from outside

~~~mermaid
flowchart TB
  subgraph OUT["Frameworks & Infrastructure / Interface Adapters"]
    ENV["Environment config loader"]
    SEC["Secret provider"]
    JWKS["JWT verifier / auth middleware"]
    POOL["DB connection pool"]
    SQL["SqlOrderSummaryReader"]
    CAR["CarrierGatewayAdapter"]
    HTTP["HTTP controller"]
    ROOT["Composition Root"]
  end
  subgraph APP["Application"]
    IB["ListMyOrdersInputBoundary"]
    UC["ListMyOrders Interactor"]
    PORT["OrderSummaryReader Port"]
    ACTOR["VerifiedActor / Output DTO"]
    CPORT["CarrierQuoteGateway Port"]
  end
  subgraph DOM["Domain"]
    STATUS["Order status / Business rules"]
  end
  HTTP --> IB
  UC -. "implements" .-> IB
  UC --> PORT
  UC --> ACTOR
  UC --> STATUS
  SQL -. "implements" .-> PORT
  CAR -. "implements" .-> CPORT
  ROOT --> ENV
  ROOT --> SEC
  ROOT --> POOL
  ROOT --> JWKS
  ROOT --> SQL
  ROOT --> CAR
  ROOT --> HTTP
  ROOT --> UC
  SQL --> POOL
  HTTP --> JWKS
~~~

The diagram shows **source code dependencies and implementation relationships**, not every runtime call. The application knows the `OrderSummaryReader` interface, not `pg.Pool`. Infrastructure imports application contracts to implement them; the composition root knows all concrete implementations to wire them together.

### 2.1. A class that is wrong even when it works

~~~ts
// WRONG: application directly depends on concrete infrastructure.
import { Pool } from "pg";

export class ListMyOrders {
  async execute(userId: string) {
    const pool = new Pool({
      connectionString: process.env.DATABASE_URL,
    });
    const rows = await pool.query(
      "SELECT * FROM orders WHERE customer_id = $1",
      [userId],
    );
    return rows.rows;
  }
}
~~~

Specific issues:

- `pg` and `process.env` are outer-ring details imported by the use case.
- A `Pool` is created per invocation with no clear shutdown owner.
- `userId` is just a caller-supplied string, not an authenticated actor.
- No tenant filtering; `SELECT *` can leak sensitive fields or raw schema columns into the response.
- No row validation; no driver-neutral error boundary.
- Business unit tests depend on DB config, networking, or complex module fakes.

The proper fix is **not** moving that file into `infrastructure` and letting the application call it. You must invert the **dependency direction**: the application calls an interface; the adapter uses the pool.

### 2.2. Where the composition root lives

The composition root typically sits in the application's entrypoint/bootstrapping, such as `main.ts` or a framework DI registration module. It is **allowed** to import both application and concrete infrastructure; it is the intentional place to construct:

~~~text
EnvConfig → Pool → SqlOrderSummaryReader ─┐
                                         ├→ ListMyOrders interactor
Request verifier → HTTP route/controller ┘
~~~

Never let entities instantiate dependencies, never let repositories read raw environment variables on every query, and never let use cases instantiate HTTP clients holding API keys.

## 3. End-to-end example and business assumptions

We build an illustrative application:

- Endpoint `GET /my/orders?limit=20` returns the orders of the **logged-in customer** within **their tenant**.
- The actor has `tenantId`, `customerId`, and a permissions list **verified** from a trusted credential.
- The use case requires `orders:read-own`. Callers lacking that permission receive `FORBIDDEN` without querying the DB.
- The SQL query filters by `tenant_id` and `customer_id`, selecting only fields safe for exposure.
- Returns at most 50 orders, stably sorted by timestamp and order ID.
- Finalized order totals are stored as **non-negative integer VND**; the output DTO represents them as **digit strings** to avoid JavaScript precision loss.
- The database service account holds only permissions needed for its schema; connections use a process-lifecycle pool.
- A separate shipping-quote endpoint calls the carrier via `CarrierQuoteGateway`; its API key lives in the secret provider, **never** passing through `ListMyOrders`.

These are pedagogical conventions, not mandatory structures for every app. If orders have different statuses or currency rules, change contracts/domain policies intentionally. For deep pagination, design a proper keyset cursor rather than `limit` alone.

## 4. Application port: describes read capability, not the pool

The port expresses the **data the use case needs**, without letting query/driver structure inside:

~~~ts
// application/list-my-orders-contract.ts
export type VerifiedActor = Readonly<{
  tenantId: string;
  customerId: string;
  permissions: readonly string[];
}>;

export type OrderStatus =
  | "PLACED" | "PAID" | "SHIPPED" | "CANCELLED";

export type OrderSummary = Readonly<{
  orderId: string;
  status: OrderStatus;
  placedAtEpochMs: number;
  totalVnd: string; // Non-negative integer, base 10.
}>;

export type OrderSummaryQuery = Readonly<{
  tenantId: string;
  customerId: string;
  limit: number;
}>;

export interface OrderSummaryReader {
  readForCustomer(
    query: OrderSummaryQuery,
  ): Promise<readonly OrderSummary[]>;
}

export type ListMyOrdersInput = Readonly<{
  actor: VerifiedActor;
  limit: number;
}>;

export type ListMyOrdersResult =
  | Readonly<{
      ok: true;
      orders: readonly OrderSummary[];
    }>
  | Readonly<{
      ok: false;
      code: "INVALID_INPUT" | "FORBIDDEN" | "DEPENDENCY_UNAVAILABLE";
    }>;

export interface ListMyOrdersInputBoundary {
  execute(input: ListMyOrdersInput):
    Promise<ListMyOrdersResult>;
}

// Technical errors translated by the adapter into neutral contracts.
export class OrderReadUnavailable extends Error {}
export class OrderStoreMisconfigured extends Error {}
export class CorruptOrderSummary extends Error {}
export class UnexpectedOrderStoreFailure extends Error {}
~~~

**Intentionally absent** from this file:

- `process.env`, `DATABASE_URL`, `POOL_MAX`, `PGPASSWORD`.
- `Pool`, `PoolClient`, `PrismaClient`, `EntityManager`, SQL row types.
- Express/Fastify `Request`, `Response`, and raw JWT tokens.
- Connection strings, access tokens, third-party credentials, secret references.

This is an **application read projection**; it is not necessary to rehydrate the entire `Order` aggregate when listing four summary fields. However, if a use case changes an order's state, it must still use the entity/domain policy and persist through an appropriate contract rather than bypassing invariants via display DTOs.

### 4.1. Who owns tenant filtering?

The use case decides **the actor may read only their own orders**; the SQL adapter enforces the tenant/customer filter right inside the database query. Never load system-wide orders and filter in the controller: unauthorized data has already crossed the boundary, pagination breaks, and leakage becomes likely.

`VerifiedActor` is a type name and a promise about provenance, **not cryptographic proof**. The authentication adapter must verify credentials, claims, and issuer before constructing the actor. The use case then enforces the relevant permissions.

## 5. Use case: contains only orchestration and business authorization

~~~ts
// application/list-my-orders.ts
import type {
  ListMyOrdersInputBoundary,
  ListMyOrdersInput,
  ListMyOrdersResult,
  OrderSummaryReader,
} from "./list-my-orders-contract";
import {
  OrderReadUnavailable,
} from "./list-my-orders-contract";

export class ListMyOrders implements ListMyOrdersInputBoundary {
  constructor(private readonly reader: OrderSummaryReader) {}

  async execute(input: ListMyOrdersInput):
    Promise<ListMyOrdersResult> {
    if (!input ||
        !input.actor ||
        typeof input.actor.tenantId !== "string" ||
        !input.actor.tenantId.trim() ||
        typeof input.actor.customerId !== "string" ||
        !input.actor.customerId.trim() ||
        !Array.isArray(input.actor.permissions) ||
        !Number.isSafeInteger(input.limit) ||
        input.limit < 1 || input.limit > 50) {
      return { ok: false, code: "INVALID_INPUT" };
    }

    if (!input.actor.permissions.includes("orders:read-own")) {
      return { ok: false, code: "FORBIDDEN" };
    }

    try {
      const orders = await this.reader.readForCustomer({
        tenantId: input.actor.tenantId,
        customerId: input.actor.customerId,
        limit: input.limit,
      });
      return { ok: true, orders };
    } catch (error) {
      if (error instanceof OrderReadUnavailable) {
        return { ok: false, code: "DEPENDENCY_UNAVAILABLE" };
      }
      // Misconfigured/corrupt/unknown: outer error boundary handles.
      throw error;
    }
  }
}
~~~

Notes:

1. No `process.env` and no constructor accepting `poolMax`.
2. No SQL or connection creation inside `execute()`.
3. The `orders:read-own` permission is **application policy**.
4. The query takes tenant/customer from the **authenticated actor**.
5. Transient database errors map to an application code; bad DB credentials **never become a user `FORBIDDEN`**.
6. The interactor class can be instantiated once when its dependencies are stateless/thread-safe ports; it holds no `currentActor` or `lastOrders` across requests.

### 5.1. Unit tests without environment or database

~~~ts
// application/list-my-orders.test.ts
import { strict as assert } from "node:assert";
import { ListMyOrders } from "./list-my-orders";
import type {
  OrderSummaryReader,
  OrderSummaryQuery,
} from "./list-my-orders-contract";

const received: OrderSummaryQuery[] = [];
const fake: OrderSummaryReader = {
  async readForCustomer(query) {
    received.push(query);
    return [{
      orderId: "O-1",
      status: "PAID",
      placedAtEpochMs: 1_700_000_000_000,
      totalVnd: "9007199254740993",
    }];
  },
};
const uc = new ListMyOrders(fake);
const actor = {
  tenantId: "T-1",
  customerId: "C-1",
  permissions: ["orders:read-own"],
};

const ok = await uc.execute({ actor, limit: 20 });
assert.equal(ok.ok, true);
assert.deepEqual(received, [{
  tenantId: "T-1", customerId: "C-1", limit: 20,
}]);

const denied = await uc.execute({
  actor: { ...actor, permissions: [] },
  limit: 20,
});
assert.deepEqual(denied, { ok: false, code: "FORBIDDEN" });
assert.equal(received.length, 1); // Port not called when unauthorized.
~~~

This test proves the use case's policy and dependency boundary. It does **not** prove the SQL adapter filters by tenant, that the pool is created only once, or that connections are released—those require dedicated outer-ring tests.

## 6. Reading environment configuration once at startup and failing fast

Deployment conditions vary across development, staging, and production. The use case does not need to know what those environments are called; it needs the same `OrderSummaryReader` everywhere. Settings that vary by deployment are resolved in the **configuration adapter** and **composition root**.

### 6.1. Do not scatter `process.env` across the codebase

Wrong:

~~~ts
// Arbitrary code reading env with inconsistent defaults.
const max1 = Number(process.env.POOL_MAX || 10);
const max2 = parseInt(process.env.POOL_MAX ?? "100", 10);
const issuer = process.env.JWT_ISSUER!;
~~~

Problems:

- `Number("abc")` yields `NaN`, not valid configuration.
- One service defaults to 10, another to 100.
- The `!` assertion performs no runtime validation.
- A bad variable may only be caught when the first request arrives.
- Unit tests depend on machine environment; mutating `process.env` between tests causes state pollution.

Better: **snapshot the config source once**, parse it into a typed object, validate constraints, and inject only the required fields into each adapter that needs them.

### 6.2. Distinguishing configuration values from secret references

An illustrative convention:

| Key | Example | Category |
| --- | --- | --- |
| `HTTP_PORT` | `8080` | Non-secret config. |
| `ORDERS_DB_POOL_MAX` | `8` | Non-secret config. |
| `ORDERS_DB_CONNECT_TIMEOUT_MS` | `2500` | Non-secret config. |
| `ORDERS_DB_IDLE_TIMEOUT_MS` | `30000` | Non-secret config. |
| `ORDERS_DB_DSN_SECRET_REF` | `orders/prod/connection` | **Reference** to a secret; still requires access control. |
| `AUTH_ISSUER` | `https://identity.example.org/` | Trusted auth-source config. |
| `AUTH_AUDIENCE` | `order-api` | Audience config. |
| `AUTH_JWKS_URL` | `https://identity.example.org/keys` | Trusted issuer public-key location config. |
| `CARRIER_API_BASE_URL` | `https://carrier.example.org` | Integration endpoint config. |
| `CARRIER_API_KEY_SECRET_REF` | `carrier/prod/api-key` | Secret reference, not the API key itself. |

**Never store DB passwords or API keys directly in source code or config files committed to a repository.** Platforms offer secret managers, workload identities, or short-lived issued credentials; pick the mechanism matching your infrastructure. Environment variables holding actual secrets are sometimes used in containers/deployments, yet remain **secrets** requiring read permissions, log redaction, and rotation—they do not magically become public data.

### 6.3. Pure typed runtime config in the outer ring

~~~ts
// infrastructure/config/runtime-config.ts
export type EnvironmentVariables =
  Readonly<Record<string, string | undefined>>;

export type RuntimeConfig = Readonly<{
  http: Readonly<{ port: number }>;
  database: Readonly<{
    dsnSecretRef: string;
    poolMax: number;
    connectTimeoutMs: number;
    idleTimeoutMs: number;
  }>;
  auth: Readonly<{
    issuer: string;
    audience: string;
    jwksUrl: string;
  }>;
  carrier: Readonly<{
    baseUrl: string;
    apiKeySecretRef: string;
  }>;
}>;

export class InvalidRuntimeConfig extends Error {
  constructor(readonly key: string) {
    // Do not interpolate value: key may point to credentials.
    super("Invalid application configuration: " + key);
  }
}

function required(
  source: EnvironmentVariables,
  key: string,
): string {
  const value = source[key];
  if (typeof value !== "string" || !value.trim()) {
    throw new InvalidRuntimeConfig(key);
  }
  return value.trim();
}

function integerInRange(
  source: EnvironmentVariables,
  key: string,
  fallback: number,
  min: number,
  max: number,
): number {
  const raw = source[key];
  if (raw === undefined) return fallback;
  if (!/^(0|[1-9][0-9]*)$/.test(raw)) {
    throw new InvalidRuntimeConfig(key);
  }
  const n = Number(raw);
  if (!Number.isSafeInteger(n) || n < min || n > max) {
    throw new InvalidRuntimeConfig(key);
  }
  return n;
}

function httpsUrl(
  source: EnvironmentVariables,
  key: string,
): string {
  const raw = required(source, key);
  let url: URL;
  try {
    url = new URL(raw);
  } catch {
    throw new InvalidRuntimeConfig(key);
  }
  if (url.protocol !== "https:" ||
      !url.hostname ||
      url.username || url.password ||
      url.hash) {
    throw new InvalidRuntimeConfig(key);
  }
  return url.toString();
}

export function loadRuntimeConfig(
  env: EnvironmentVariables,
): RuntimeConfig {
  const database = Object.freeze({
    dsnSecretRef: required(env, "ORDERS_DB_DSN_SECRET_REF"),
    poolMax: integerInRange(
      env, "ORDERS_DB_POOL_MAX", 8, 1, 100,
    ),
    connectTimeoutMs: integerInRange(
      env, "ORDERS_DB_CONNECT_TIMEOUT_MS", 2500, 100, 60000,
    ),
    idleTimeoutMs: integerInRange(
      env, "ORDERS_DB_IDLE_TIMEOUT_MS", 30000, 1000, 300000,
    ),
  });

  return Object.freeze({
    http: Object.freeze({
      port: integerInRange(env, "HTTP_PORT", 8080, 1, 65535),
    }),
    database,
    auth: Object.freeze({
      issuer: httpsUrl(env, "AUTH_ISSUER"),
      audience: required(env, "AUTH_AUDIENCE"),
      jwksUrl: httpsUrl(env, "AUTH_JWKS_URL"),
    }),
    carrier: Object.freeze({
      baseUrl: httpsUrl(env, "CARRIER_API_BASE_URL"),
      apiKeySecretRef: required(
        env, "CARRIER_API_KEY_SECRET_REF",
      ),
    }),
  });
}
~~~

In the snippet above:

- **Does not read global `process.env` directly**; the function accepts a config source so tests are deterministic and the entrypoint passes the real source.
- Accepts ports/pool sizes only within valid ranges; invalid values **fail startup**.
- Never passes raw config into domain/application interfaces.
- Enforces HTTPS URLs for deployment-trusted endpoints; this alone **does not** automatically guard against DNS changes or every SSRF vector. For sensitive configurations, organizations may require domain allowlists or certificate policies.
- `Object.freeze` is **shallow**; the code explicitly freezes nested objects, and all fields are primitives.

The `poolMax <= 100` bound is only a sanity guard against absurd configuration in this example, **not a claim that 100 is safe in production**. Proper limits must be calculated from instance counts, load, and DB capacity. A config error may log the **key name**; never log `source[key]` because the source sometimes holds real secrets.

### 6.4. Fail fast without exposing configuration

If `ORDERS_DB_DSN_SECRET_REF` is missing or `AUTH_ISSUER` is malformed, the application should **refuse to accept traffic** when required dependencies cannot be wired. Startup logs may emit:

~~~text
BOOT_CONFIG_INVALID key=AUTH_ISSUER
~~~

Never log:

~~~text
AUTH_ISSUER=https://user:password@internal-host/... is invalid
DATABASE_URL=postgres://username:password@private-db/...
~~~

When failing fast, distinguish **invalid configuration** from **temporarily unavailable dependency**: invalid credentials need operational intervention; a briefly saturated database might be monitored, retried within bounds, or reflected via readiness probes depending on deployment architecture.

## 7. Secret provider: keeping secret values outside the application

Instead of passing `carrierApiKey` into `ReserveOrderStock` or `ListMyOrders`, define an **infrastructure-only** contract:

~~~ts
// infrastructure/secrets/secret-provider.ts
export interface SecretProvider {
  getSecret(reference: string): Promise<string>;
}

export class SecretUnavailable extends Error {}
export class SecretPermissionDenied extends Error {}
export class InvalidSecret extends Error {}

export async function resolveRequiredSecret(
  provider: SecretProvider,
  reference: string,
): Promise<string> {
  if (!reference.trim()) throw new InvalidSecret();
  const value = await provider.getSecret(reference);
  if (!value || !value.trim()) throw new InvalidSecret();
  return value; // Do not trim the secret value to avoid altering it.
}
~~~

An implementation can call a managed secrets API using an authorized **workload identity**. It must never log secrets or return a `credential` object to the application. `SecretProvider` belongs in infrastructure because **business use cases have no concept of "fetching a secret."**

### 7.1. Use credentials where needed rather than passing them across layers

~~~text
Composition root
  ├─ secretProvider.getSecret(dbDsnRef)
  │       ↓
  │    Pool factory → Pool → SqlOrderSummaryReader → application port
  └─ secretProvider + carrierKeyRef
          ↓
      Carrier API adapter → CarrierQuoteGateway → application port
~~~

Once the pool is created, `ListMyOrders` receives only the reader; when calling the carrier, the use case receives only a business-contracted gateway. **There is no path passing API keys or DB passwords from the application into infrastructure on each request.**

### 7.2. Least privilege and workload-identity access

If a service only reads orders, its database account should have read-appropriate privileges rather than database superuser by default. If a service has write use cases, grant permissions based on actual capabilities and boundaries, using table/schema/row-level controls where appropriate.

Secret managers also require **least privilege**: the order service should read only the secrets it uses, not list or fetch every key in the organization. Never use shared developer credentials in production or bake private keys into build artifacts.

### 7.3. Secrets are not "safe-to-print" configuration objects

A common mistake:

~~~ts
logger.info({ config, secrets }); // DANGEROUS.
~~~

Even if typed as `Readonly` or frozen with `Object.freeze`, the values are still secret; freezing does not stop logging, memory snapshots, or serialization. Allowlist non-sensitive fields for logging and avoid dumping the full config or dependency graph.

### 7.4. Never mix secret rotation with business policy

If the carrier's API key changes, the adapter or credential provider refreshes the token; the use case has no reason to change. If the JWT issuer changes, the authentication adapter/boot config updates its trust settings; the rule "customers may view only their own orders" remains unchanged. If DB credentials rotate, the pool needs a refresh or safe instance-replacement strategy without making entities aware of the new password.

## 8. Connection pools: shared resources, not business data

Opening a database connection incurs network, authentication, and session setup overhead. A pool reuses established connections, bounds active/idle connections, and manages an acquisition queue. Yet **a pool is an infrastructure resource**, not a business repository.

### 8.1. Anti-pattern: creating a pool on every use case call

~~~ts
// Wrong: 100 requests can spawn 100 distinct pools.
async function execute() {
  const pool = new Pool({ connectionString: process.env.DATABASE_URL });
  const rows = await pool.query("SELECT ...");
  return rows.rows;
}
~~~

If each pool allows up to 10 connections and 100 pools exist, **potential connections** reach 1,000 in that single process alone, even if actual demand stays lower. Having no clear owner for `pool.end()` also leaks connections. Instead: create **one pool—or a clearly managed set of pools per data source—at the composition root** and inject it into SQL adapters.

### 8.2. Recommended lifetimes

| Object | Recommended lifetime | Why |
| --- | --- | --- |
| Parsed runtime config | Startup / config generation scope. | Single validated snapshot; never read piecemeal. |
| Secret manager client | Usually application-scoped. | Shares client/identity; separate refresh policy. |
| Database pool | Application/process-scoped, per datasource. | Reuses connections, bounds connection count. |
| Stateless SQL repository adapter | Can be application-scoped. | Holds pool; never holds current user or query result. |
| HTTP request actor | **Per request**. | Accurate identity and permissions; no shared mutable state. |
| Transaction connection/client | **Per transaction**; pinned. | Same transaction must share one session; release when done. |
| Request-specific presenter/result | Per operation or stateless presenter. | Never share sensitive output across requests. |
| External API client | Application-scoped if thread-safe/stateless. | Shared config with proper secret acquisition/refresh. |

A singleton repository **can be safe** if it holds only the pool and never stores `this.currentTenant`, `lastRow`, or `currentClient`. Conversely, request scoping alone will not cure storing outputs in module-level variables or un-scoped global caches.

### 8.3. Connection budgeting under autoscaling

An upper-bound **configuration estimate**:

\[
C_{\text{possible}} \approx N_{\text{instances}} \times P_{\text{max per instance}}
\]

If 24 instances run with `poolMax=8` each, the instances may request up to **192 connections** (excluding maintenance, workers, migrations, admin access, and other services). This is not the number of connections always open; pools usually open on demand and retain idle connections per configuration.

When designing, account for:

- Total DB connection limit and headroom reserved for admin/replication/maintenance.
- Maximum app instances during autoscaling and deployment overlap.
- Background workers/processes maintaining their own pools.
- Separate databases or per-role/per-tenant pools, if any.
- Query/transaction/lock duration and request rate.
- Acquisition queue depth, timeouts, and backpressure.

**Raising `poolMax` does not always speed up the application**: the database can saturate on CPU/I/O or lock contention across too many sessions, worsening p95/p99 latency. Measure and size according to real workload.

## 9. Creating the Pool in infrastructure, once per datasource

Example using `pg` (PostgreSQL driver) **strictly inside infrastructure**:

~~~ts
// infrastructure/db/create-orders-pool.ts
import { Pool } from "pg";
import type { RuntimeConfig } from "../config/runtime-config";

export interface InfrastructureLogger {
  error(event: Readonly<{
    code: string;
    component: string;
  }>): void;
}

export function createOrdersPool(
  databaseDsn: string,
  config: RuntimeConfig["database"],
  logger: InfrastructureLogger,
): Pool {
  if (!databaseDsn || !databaseDsn.trim()) {
    throw new Error("DB credential is not ready");
  }

  const pool = new Pool({
    connectionString: databaseDsn,
    max: config.poolMax,
    connectionTimeoutMillis: config.connectTimeoutMs,
    idleTimeoutMillis: config.idleTimeoutMs,
    // TLS/CA/certificate policy must be properly configured
    // for the provider and deployment environment.
  });

  // Pool can emit errors from idle connections outside active queries.
  pool.on("error", () => {
    logger.error({
      code: "DB_POOL_IDLE_CLIENT_ERROR",
      component: "OrdersPool",
    });
  });
  return pool;
}
~~~

This snippet illustrates pool lifecycle and configuration, **not a complete production TLS template**. When connecting to a DB over a network, verify TLS, CA, hostnames, and provider/driver policies. **Never set `rejectUnauthorized: false` to "fix" certificate errors**; that weakens server authentication. If credentials are short-lived tokens, the pool factory also needs a strategy to supply fresh credentials to new connections or replace the pool safely on rotation.

### 9.1. `pool.query` versus `pool.connect`

An independent SQL statement:

~~~ts
const result = await pool.query(
  "SELECT id FROM orders WHERE tenant_id = $1 LIMIT $2",
  [tenantId, 10],
);
~~~

`pool.query` acquires and releases a client automatically per driver contract, suitable for a **single query that does not require retaining a dedicated session**.

When multiple statements must run in the **same transaction**, acquire a single client:

~~~ts
const client = await pool.connect();
try {
  await client.query("BEGIN");
  await client.query(
    "UPDATE inventory SET reserved = reserved + $1 " +
    "WHERE tenant_id = $2 AND sku = $3 " +
    "AND on_hand - reserved >= $1",
    [quantity, tenantId, sku],
  );
  // Subsequent statements must use the exact same "client".
  await client.query("COMMIT");
} catch (error) {
  try {
    await client.query("ROLLBACK");
  } catch {
    // Record internal rollback failure metric; never log SQL params.
  }
  throw error;
} finally {
  client.release();
}
~~~

**Note:** This transaction snippet illustrates **connection pinning** only; it does not classify indeterminate commit results, rollback failures, or `rowCount` checks. In production, place this mechanism in a **transaction/UoW adapter** with a strict contract; **never** copy it into application use cases.

Never call `pool.query("BEGIN")`, then `pool.query("UPDATE ...")`, and `pool.query("COMMIT")` to build a multi-statement transaction: each `pool.query` may check out a **different connection**.

### 9.2. Resources instantiated once, with per-request context

~~~ts
// Correct: one pool, one stateless repository adapter.
const ordersPool = createOrdersPool(dbDsn, config.database, logger);
const reader = new PgOrderSummaryReader(ordersPool);
const useCase = new ListMyOrders(reader);

// Each request passes its own actor without mutating global fields:
await useCase.execute({ actor: actorA, limit: 20 });
await useCase.execute({ actor: actorB, limit: 20 });
~~~

In this architecture, the shared pool manages **connection channels**, never storing `currentCustomerId`. The actor is passed into the use case and then into the query port. If a repository stores `this.currentTenant` or uses a module variable for filters, concurrent requests A and B can interleave and leak data across tenants.

## 10. SQL adapter: DB credentials stay on the pool, output holds only needed data

The adapter receives `Pool` via its constructor. It **does not read `DATABASE_URL`** on every query and needs no access to the secret provider.

~~~ts
// infrastructure/sql/pg-order-summary-reader.ts
import type { Pool } from "pg";
import type {
  OrderSummaryReader,
  OrderSummaryQuery,
  OrderSummary,
  OrderStatus,
} from "../../application/list-my-orders-contract";
import {
  OrderReadUnavailable,
  OrderStoreMisconfigured,
  CorruptOrderSummary,
  UnexpectedOrderStoreFailure,
} from "../../application/list-my-orders-contract";

type DbOrderRow = Readonly<{
  id: unknown;
  status: unknown;
  placed_at_ms_text: unknown;
  total_vnd_text: unknown;
}>;

function sqlCode(error: unknown): string | null {
  if (!error || typeof error !== "object") return null;
  const value = (error as { code?: unknown }).code;
  return typeof value === "string" ? value : null;
}

function toBoundaryError(error: unknown): Error {
  // SQLSTATEs below illustrate PostgreSQL;
  // an ORM may wrap error codes in different fields.
  const code = sqlCode(error);
  if (code === "08001" || code === "08006" ||
      code === "57P01" || code === "53300") {
    return new OrderReadUnavailable();
  }
  if (code === "28P01" || code === "42501") {
    // DB account privilege issue, NOT actor lacking permission.
    return new OrderStoreMisconfigured();
  }
  return new UnexpectedOrderStoreFailure();
}

function requiredText(raw: unknown): string {
  if (typeof raw !== "string" || !raw.trim()) {
    throw new CorruptOrderSummary();
  }
  return raw;
}

function orderStatus(raw: unknown): OrderStatus {
  switch (raw) {
    case "PLACED":
    case "PAID":
    case "SHIPPED":
    case "CANCELLED":
      return raw;
    default:
      throw new CorruptOrderSummary();
  }
}

function unsignedIntegerText(raw: unknown): string {
  if (typeof raw !== "string" ||
      !/^(0|[1-9][0-9]*)$/.test(raw)) {
    throw new CorruptOrderSummary();
  }
  return raw;
}

function epochMilliseconds(raw: unknown): number {
  const s = unsignedIntegerText(raw);
  const value = BigInt(s);
  if (value > 8_640_000_000_000_000n) {
    throw new CorruptOrderSummary();
  }
  return Number(value); // Safely within safe integer range.
}

function mapRow(row: DbOrderRow): OrderSummary {
  return Object.freeze({
    orderId: requiredText(row.id),
    status: orderStatus(row.status),
    placedAtEpochMs: epochMilliseconds(row.placed_at_ms_text),
    totalVnd: unsignedIntegerText(row.total_vnd_text),
  });
}

export class PgOrderSummaryReader
  implements OrderSummaryReader {
  constructor(private readonly pool: Pool) {}

  async readForCustomer(
    query: OrderSummaryQuery,
  ): Promise<readonly OrderSummary[]> {
    if (!query ||
        typeof query.tenantId !== "string" ||
        !query.tenantId.trim() ||
        typeof query.customerId !== "string" ||
        !query.customerId.trim() ||
        !Number.isSafeInteger(query.limit) ||
        query.limit < 1 || query.limit > 50) {
      throw new TypeError("Invalid OrderSummaryQuery");
    }

    let rows: readonly DbOrderRow[];
    try {
      const result = await this.pool.query<DbOrderRow>(
        "SELECT id, status, " +
        "placed_at_epoch_ms::text AS placed_at_ms_text, " +
        "total_vnd::text AS total_vnd_text " +
        "FROM orders " +
        "WHERE tenant_id = $1 AND customer_id = $2 " +
        "ORDER BY placed_at_epoch_ms DESC, id DESC " +
        "LIMIT $3",
        [query.tenantId, query.customerId, query.limit],
      );
      rows = result.rows;
    } catch (error) {
      throw toBoundaryError(error);
    }

    // Mapping sits outside I/O try/catch: bad row != network error.
    if (rows.length > query.limit) {
      throw new CorruptOrderSummary();
    }
    return Object.freeze(rows.map(mapRow));
  }
}
~~~

At this boundary:

- `pg.Pool` appears only in infrastructure.
- The adapter uses `pool.query` for a single `SELECT`; it does not open a new connection per row.
- Tenant/customer are always bound as **SQL parameters**, never interpolated into SQL strings.
- `SELECT` returns only the four required fields; never expose full DB rows, internal notes, or payment tokens.
- `total_vnd` maps to an **integer string**. Never coerce large monetary values through `Number` and lose precision.
- Mapped results are fresh objects, never ORM proxies or connection handles.
- Driver failures translate into application-neutral errors. **`42501` is a DB account permission failure and must never map to an actor `FORBIDDEN`**.

In a real system, if `placed_at_epoch_ms` is stored as a timestamp instead of integer milliseconds, the mapper must convert cleanly under a UTC/epoch contract. Never use `new Date(ambiguousLocaleString)` and guess timezones. If output requires totals after discounts, taxes, and fees, read authoritative values or apply appropriate domain policy rather than labeling a simplified subtotal `totalVnd`.

### 10.1. `StoreUnavailable` does not mean `NOT_FOUND`

Connection errors, pool wait timeouts, or DB failures **do not prove** the customer has no orders. If the adapter catches all exceptions and returns `[]`, the UI could claim "no orders placed yet" while monitoring misses the outage. Separate clearly:

| Situation | Meaning | Proper handling |
| --- | --- | --- |
| Query succeeds, `rows.length=0`. | No matching orders in scope. | Return empty array. |
| Pool timeout / DB unavailable. | Reliable read could not complete. | `OrderReadUnavailable` or internal fault. |
| DB credentials expired/invalid. | Infrastructure config/secret fault. | `OrderStoreMisconfigured` and ops alert. |
| Row has invalid status or amount. | Mapping/data integrity error. | `CorruptOrderSummary`; do not fake empty result. |
| Query raises unknown error code. | Cause cannot be inferred. | `UnexpectedOrderStoreFailure`. |

### 10.2. Should pool exhaustion errors be caught by error code?

`pool.connect()` or `pool.query()` can fail due to a **client-side timeout waiting for an idle client**, without carrying SQLSTATE `53300`. The `toBoundaryError` example handles only a few specific codes; production implementations should also classify the **typed pool/driver errors documented by the actual library** and map them to `OrderReadUnavailable` when appropriate. Never rely on `error.message.includes("timeout")` as a long-term contract and never catch every `TypeError` or bug and disguise it as unavailable.

## 11. Authenticate the caller in the input adapter, authorize in the use case

Every request carrying an access token must pass through the **authentication boundary** before constructing `VerifiedActor`. Parsing a JWT payload via `Buffer.from(token.split(".")[1])` merely decodes untrusted data—it **does not verify the signature**.

A proper flow:

1. Extract the credential from `Authorization: Bearer ...` over HTTPS.
2. Verify the signature against keys **trusted for the configured issuer**.
3. Check `issuer`, `audience`, expiration, allowed algorithms, and required claims.
4. Map trusted claims into `VerifiedActor` with accepted `tenantId`, `customerId`, and permissions.
5. Only then call the use case; the use case continues checking permissions and resource bounds.

### 11.1. Example JWT verification adapter

~~~ts
// infrastructure/auth/jwt-actor-verifier.ts
import { createRemoteJWKSet, jwtVerify } from "jose";
import type {
  VerifiedActor,
} from "../../application/list-my-orders-contract";
import type { RuntimeConfig } from "../config/runtime-config";

export class UnauthenticatedRequest extends Error {}

export class JwtActorVerifier {
  private readonly keySet;
  private readonly config: RuntimeConfig["auth"];

  constructor(config: RuntimeConfig["auth"]) {
    this.config = config;
    this.keySet = createRemoteJWKSet(new URL(config.jwksUrl));
  }

  async verifyBearer(
    authorizationHeader: unknown,
  ): Promise<VerifiedActor> {
    if (typeof authorizationHeader !== "string") {
      throw new UnauthenticatedRequest();
    }
    const match = /^Bearer ([A-Za-z0-9_.-]+)$/i.exec(
      authorizationHeader,
    );
    if (!match || match[1].length > 8192) {
      throw new UnauthenticatedRequest();
    }

    let claims: Awaited<ReturnType<typeof jwtVerify>>["payload"];
    try {
      const verified = await jwtVerify(match[1], this.keySet, {
        issuer: this.config.issuer,
        audience: this.config.audience,
        algorithms: ["RS256"], // Per contract with the chosen issuer.
      });
      claims = verified.payload;
    } catch {
      // Never leak tokens or raw verifier errors to clients/logs.
      throw new UnauthenticatedRequest();
    }

    const tenantId = claims.tenant_id;
    const customerId = claims.sub;
    const permissions = claims.permissions;

    if (typeof tenantId !== "string" ||
        !tenantId.trim() ||
        typeof customerId !== "string" ||
        !customerId.trim() ||
        !Array.isArray(permissions) ||
        !permissions.every(
          (p): p is string => typeof p === "string",
        )) {
      throw new UnauthenticatedRequest();
    }

    return Object.freeze({
      tenantId,
      customerId,
      permissions: Object.freeze([...permissions]),
    });
  }
}
~~~

This example uses a JWT verification library API to show how technology belongs in infrastructure; verify **library version, algorithms, and claim contracts** against your real identity provider. A system may use opaque tokens/introspection instead of JWT, or mTLS/service identities; in that case swap the authentication adapter without touching `ListMyOrders`.

**Distinguishing errors:** verifier cannot authenticate token -> **`UNAUTHENTICATED`/HTTP 401**; actor is authenticated yet lacks `orders:read-own` -> **`FORBIDDEN`/HTTP 403**. If the JWKS/identity provider loses connectivity, classify dependency failures separately rather than treating every technical failure as an invalid token, depending on security policy and supported failure modes.

### 11.2. Actor must never come from the request body

Wrong:

~~~ts
const actor = {
  tenantId: req.body.tenantId,
  customerId: req.query.customerId,
  permissions: req.body.permissions,
};
~~~

Correct: the **HTTP middleware/adapter** passes the verified actor:

~~~ts
const actor = await verifier.verifyBearer(
  req.headers.authorization,
);
const result = await useCase.execute({ actor, limit: 20 });
~~~

In the example, JWT `sub` is assumed to be `customerId`. If the identity provider uses `sub` as a generic login ID and customer IDs are mapped via an internal table, perform a **contracted identity-mapping step** before building `VerifiedActor`, rather than assuming every `sub` is a customer.

### 11.3. Authorization is policy, not part of the pool

The pool must never hold `currentUser` or `currentTenant` in a singleton field. The use case knows which permission the actor needs; the SQL adapter constrains tenant/customer in the query. If using database Row-Level Security, design explicit session/transaction context handling, especially when the pool reuses connections (see Section 16).

### 11.4. A valid token may carry stale permissions

An access token has a lifetime; permissions embedded inside it can become **stale** if revoked after issuance. Production systems must define token lifetimes, revocation/introspection, session expiration, and dynamic permission checks. Never treat a valid signature as proof that permissions never change. The use case retains specific business permission checks and may consult an authorization port if up-to-date permissions are required.

## 12. Partner gateways: API keys live in adapters, never in business inputs

The same principle applies to shipping carrier services. A use case needs a **shipping quote**, not whether the carrier uses `X-Api-Key` headers or OAuth bearer tokens.

### 12.1. Application port expresses business needs

~~~ts
// application/carrier-quote-contract.ts
export type ShippingQuoteInput = Readonly<{
  provinceCode: string;
  weightGrams: number;
}>;

export type ShippingQuote = Readonly<{
  priceVnd: string;
  estimatedBusinessDays: number;
}>;

export interface CarrierQuoteGateway {
  getQuote(input: ShippingQuoteInput): Promise<ShippingQuote>;
}

export class CarrierUnavailable extends Error {}
export class CarrierMisconfigured extends Error {}
export class InvalidCarrierResponse extends Error {}
~~~

No `apiKey`, `Authorization`, HTTP statuses, provider URLs, or SDK response objects appear in this contract. The use case validates region, weight, and quote-viewing permission, calls `CarrierQuoteGateway`, and returns neutral business data.

### 12.2. Adapter uses secret provider, HTTPS, and timeouts

~~~ts
// infrastructure/carrier/http-carrier-quote-gateway.ts
import type {
  CarrierQuoteGateway,
  ShippingQuoteInput,
  ShippingQuote,
} from "../../application/carrier-quote-contract";
import {
  CarrierUnavailable,
  CarrierMisconfigured,
  InvalidCarrierResponse,
} from "../../application/carrier-quote-contract";
import type {
  SecretProvider,
} from "../secrets/secret-provider";
import { resolveRequiredSecret } from "../secrets/secret-provider";

interface HttpJsonClient {
  postJson(
    url: string,
    options: Readonly<{
      headers: Readonly<Record<string, string>>;
      body: unknown;
      timeoutMs: number;
    }>,
  ): Promise<Readonly<{ status: number; body: unknown }>>;
}

function record(value: unknown): Record<string, unknown> {
  if (!value || typeof value !== "object" ||
      Array.isArray(value)) {
    throw new InvalidCarrierResponse();
  }
  return value as Record<string, unknown>;
}

export class HttpCarrierQuoteGateway
  implements CarrierQuoteGateway {
  constructor(
    private readonly baseUrl: string,
    private readonly keyRef: string,
    private readonly secrets: SecretProvider,
    private readonly http: HttpJsonClient,
  ) {}

  async getQuote(
    input: ShippingQuoteInput,
  ): Promise<ShippingQuote> {
    if (!input ||
        typeof input.provinceCode !== "string" ||
        !input.provinceCode.trim() ||
        !Number.isSafeInteger(input.weightGrams) ||
        input.weightGrams <= 0) {
      throw new TypeError("Invalid quote parameters");
    }

    // Credentials stay inside the infrastructure adapter.
    let apiKey: string;
    try {
      apiKey = await resolveRequiredSecret(
        this.secrets, this.keyRef,
      );
    } catch {
      throw new CarrierMisconfigured();
    }

    let reply: Readonly<{ status: number; body: unknown }>;
    try {
      reply = await this.http.postJson(
        new URL("/quotes", this.baseUrl).toString(),
        {
          headers: { "X-Api-Key": apiKey },
          body: {
            province_code: input.provinceCode,
            weight_grams: input.weightGrams,
          },
          timeoutMs: 3000,
        },
      );
    } catch {
      // Real implementations also classify abort/network errors
      // and documented HTTP client error classes.
      throw new CarrierUnavailable();
    }

    if (reply.status === 401 || reply.status === 403) {
      throw new CarrierMisconfigured();
    }
    if (reply.status === 429 || reply.status === 503) {
      throw new CarrierUnavailable();
    }
    if (reply.status !== 200) {
      throw new InvalidCarrierResponse();
    }

    const body = record(reply.body);
    if (typeof body.price_vnd !== "string" ||
        !/^(0|[1-9][0-9]*)$/.test(body.price_vnd) ||
        !Number.isSafeInteger(body.days) ||
        typeof body.days !== "number" ||
        body.days < 1 || body.days > 60) {
      throw new InvalidCarrierResponse();
    }
    return {
      priceVnd: body.price_vnd,
      estimatedBusinessDays: body.days,
    };
  }
}
~~~

**This is an illustrative carrier protocol**: the example uses `POST /quotes`, `X-Api-Key`, `price_vnd`, and `days` to demonstrate the boundary, not claiming any specific carrier has this API. Real adapters must follow vendor documentation on endpoints, authentication, retries/rate limits, schemas, validation, and timeouts.

**A 401/403 from the carrier** means our *integration service's* credential was rejected, **not that the actor calling our API lacks permission**. A secret manager network error is also not always "misconfigured": the snippet deliberately simplifies the `catch` when fetching the secret; production should distinguish `SecretUnavailable` (transient) from `SecretPermissionDenied`/`InvalidSecret` (permissions/config) to retry and alert properly.

### 12.3. Should secrets be fetched on every request?

The example fetches the secret per call to keep code easy to follow, yet a real service often caches **by secret reference + version** with controlled TTL/refresh; hitting the secret manager on every request increases latency and turns a third dependency into a bottleneck.

When caching credentials:

- Ensure expiration and token rotation are supported.
- Never log cache contents; never use credentials as display keys.
- Avoid caching indefinitely once access is revoked.
- On provider auth failure, invalidate the credential cache per policy and retry **within bounds** if the request is idempotent.
- Never store "user A's current API key" in a singleton if credentials actually vary across tenants.

**Secret caching is an infrastructure decision**; never move `secretRefreshSeconds` or `providerApiKey` into the domain.

### 12.4. The quote use case still owns permissions and input policy

Do not let an HTTP controller call `CarrierQuoteGateway` directly and bypass policy. A small interactor still fulfills application responsibilities:

~~~ts
// application/get-shipping-quote.ts
import type {
  VerifiedActor,
} from "./list-my-orders-contract";
import type {
  CarrierQuoteGateway, ShippingQuote,
} from "./carrier-quote-contract";
import {
  CarrierUnavailable,
} from "./carrier-quote-contract";

export type GetShippingQuoteInput = Readonly<{
  actor: VerifiedActor;
  provinceCode: string;
  weightGrams: number;
}>;

export type GetShippingQuoteResult =
  | Readonly<{ ok: true; quote: ShippingQuote }>
  | Readonly<{
      ok: false;
      code: "INVALID_INPUT" | "FORBIDDEN" |
        "DEPENDENCY_UNAVAILABLE";
    }>;

export interface GetShippingQuoteInputBoundary {
  execute(input: GetShippingQuoteInput):
    Promise<GetShippingQuoteResult>;
}

export class GetShippingQuote implements GetShippingQuoteInputBoundary {
  constructor(private readonly gateway: CarrierQuoteGateway) {}

  async execute(
    input: GetShippingQuoteInput,
  ): Promise<GetShippingQuoteResult> {
    if (!input ||
        !input.actor ||
        typeof input.actor.tenantId !== "string" ||
        !input.actor.tenantId.trim() ||
        typeof input.actor.customerId !== "string" ||
        !input.actor.customerId.trim() ||
        !Array.isArray(input.actor.permissions) ||
        typeof input.provinceCode !== "string" ||
        !/^[A-Za-z0-9-]{2,20}$/.test(input.provinceCode) ||
        !Number.isSafeInteger(input.weightGrams) ||
        input.weightGrams <= 0) {
      return { ok: false, code: "INVALID_INPUT" };
    }
    if (!input.actor.permissions.includes("shipping:quote")) {
      return { ok: false, code: "FORBIDDEN" };
    }
    try {
      const quote = await this.gateway.getQuote({
        provinceCode: input.provinceCode,
        weightGrams: input.weightGrams,
      });
      return { ok: true, quote };
    } catch (error) {
      if (error instanceof CarrierUnavailable) {
        return { ok: false, code: "DEPENDENCY_UNAVAILABLE" };
      }
      // CarrierMisconfigured and invalid vendor responses are internal faults,
      // never mapped to user permissions.
      throw error;
    }
  }
}
~~~

The application receives the **quote capability**, not API keys, HTTP clients, or secret providers. The controller calls `GetShippingQuoteInputBoundary` after authenticating the actor. Specific carrier pricing rules may also require checking quote validity windows, currency conversions, or versions; when applicable, model those explicitly instead of trusting every vendor response as a final payment amount.

## 13. HTTP adapter: separating authentication, authorization, and infrastructure errors

The illustrative code below uses an Express-like shape; `Router`, `req`, `res`, and `next` belong to the outer ring. The goal is to see the boundary:

~~~ts
// infrastructure/http/list-my-orders-route.ts (illustrative)
import type {
  ListMyOrdersInputBoundary,
} from "../../application/list-my-orders-contract";
import {
  JwtActorVerifier,
  UnauthenticatedRequest,
} from "../auth/jwt-actor-verifier";

function readLimit(raw: unknown): number | null {
  if (raw === undefined) return 20;
  if (typeof raw !== "string" ||
      !/^[1-9][0-9]?$/.test(raw)) return null;
  const value = Number(raw);
  return value >= 1 && value <= 50 ? value : null;
}

export function registerListMyOrdersRoute(
  router: Router,
  verifier: JwtActorVerifier,
  useCase: ListMyOrdersInputBoundary,
): void {
  router.get("/my/orders", async (req, res, next) => {
    // Sensitive response: do not cache publicly.
    res.setHeader("Cache-Control", "no-store");
    try {
      let actor;
      try {
        actor = await verifier.verifyBearer(
          req.headers.authorization,
        );
      } catch (error) {
        if (error instanceof UnauthenticatedRequest) {
          res.status(401).json({ code: "UNAUTHENTICATED" });
          return;
        }
        throw error;
      }

      const limit = readLimit(req.query.limit);
      if (limit === null) {
        res.status(400).json({ code: "INVALID_INPUT" });
        return;
      }

      const result = await useCase.execute({ actor, limit });
      if (!result.ok) {
        const status = result.code === "FORBIDDEN" ? 403 :
          result.code === "INVALID_INPUT" ? 400 : 503;
        res.status(status).json({ code: result.code });
        return;
      }
      res.status(200).json({ orders: result.orders });
    } catch (error) {
      next(error);
    }
  });
}
~~~

The application knows nothing of JWT, Express, cache headers, or HTTP status codes. A CLI or worker can construct an actor via its own trusted identity mechanism and invoke `ListMyOrders` under the exact same permission policy. A frontend presenter can format `totalVnd` using `BigInt`/decimals per locale without demanding currency-formatted strings from SQL.

### 13.1. Never return raw exceptions from drivers, JWT verifiers, or secret managers

This route returns only stable codes. An outer error handler can map `OrderStoreMisconfigured` and `CorruptOrderSummary` into a generic internal error message, recording a **correlation ID** and corresponding metric. Never serialize raw exceptions:

~~~ts
// WRONG:
res.status(500).json({
  message: error.message,
  stack: error.stack,
  config: process.env,
});
~~~

Raw driver info can contain SQL text, file paths, hostnames, query params, or credentials; verifier info can contain token claims that should not be exposed. Log only allowlisted safe metadata and control log access.

## 14. Composition root: assembling the application without putting config into business logic

The composition root sits at the **entrypoint**, which has authority to know drivers, config, secret managers, and frameworks. It constructs the object graph in order:

1. Parse/validate runtime config.
2. Initialize the secret provider based on workload identity.
3. Fetch the DB DSN secret and create a `Pool` with application lifetime.
4. Build the SQL reader from the pool and inject it into `ListMyOrders`.
5. Build the JWT verifier from issuer/audience/JWKS URL.
6. Build the carrier adapter from base URL, secret reference, secret provider, and HTTP client.
7. Wire use cases to controllers/routes; never give controllers direct driver access.
8. Start the HTTP server once required dependencies are ready.
9. Register shutdown to stop accepting requests, finish in-flight transactions per policy, and call `pool.end()`.

### 14.1. Composition root example with explicit injection

~~~ts
// infrastructure/bootstrap/application-bootstrap.ts
import type {
  EnvironmentVariables,
} from "../config/runtime-config";
import { loadRuntimeConfig } from "../config/runtime-config";
import type {
  SecretProvider,
} from "../secrets/secret-provider";
import {
  resolveRequiredSecret,
} from "../secrets/secret-provider";
import {
  createOrdersPool,
  type InfrastructureLogger,
} from "../db/create-orders-pool";
import { PgOrderSummaryReader } from
  "../sql/pg-order-summary-reader";
import { JwtActorVerifier } from "../auth/jwt-actor-verifier";
import { ListMyOrders } from "../../application/list-my-orders";
import { GetShippingQuote } from
  "../../application/get-shipping-quote";
import { HttpCarrierQuoteGateway } from
  "../carrier/http-carrier-quote-gateway";

// These interfaces sit at bootstrap, not in application.
interface AppHttpServer {
  start(port: number): Promise<void>;
  stopAcceptingAndDrain(): Promise<void>;
}
interface AppHttpServerFactory {
  create(dependencies: {
    listMyOrders: ListMyOrders;
    shippingQuote: GetShippingQuote;
    verifier: JwtActorVerifier;
  }): AppHttpServer;
}
interface CarrierHttpClient {
  postJson(
    url: string,
    options: {
      headers: Readonly<Record<string, string>>;
      body: unknown;
      timeoutMs: number;
    },
  ): Promise<Readonly<{ status: number; body: unknown }>>;
}

export async function buildApplication(deps: {
  env: EnvironmentVariables;
  secrets: SecretProvider;
  logger: InfrastructureLogger;
  carrierHttp: CarrierHttpClient;
  httpServerFactory: AppHttpServerFactory;
}): Promise<{
  start(): Promise<void>;
  stop(): Promise<void>;
}> {
  const config = loadRuntimeConfig(deps.env);
  const dbDsn = await resolveRequiredSecret(
    deps.secrets, config.database.dsnSecretRef,
  );
  const pool = createOrdersPool(
    dbDsn, config.database, deps.logger,
  );

  try {
    // Connection failures are handled by system startup/readiness.
    await pool.query("SELECT 1");

    const reader = new PgOrderSummaryReader(pool);
    const listMyOrders = new ListMyOrders(reader);
    const verifier = new JwtActorVerifier(config.auth);
    const carrierQuoteGateway = new HttpCarrierQuoteGateway(
      config.carrier.baseUrl,
      config.carrier.apiKeySecretRef,
      deps.secrets,
      deps.carrierHttp,
    );
    const shippingQuote = new GetShippingQuote(carrierQuoteGateway);
    const server = deps.httpServerFactory.create({
      listMyOrders,
      shippingQuote,
      verifier,
    });

    let stopped = false;
    return {
      async start() {
        if (stopped) throw new Error("Application already closed");
        await server.start(config.http.port);
      },
      async stop() {
        if (stopped) return;
        stopped = true;
        try {
          await server.stopAcceptingAndDrain();
        } finally {
          await pool.end();
        }
      },
    };
  } catch (error) {
    await pool.end(); // Failed startup must not leave pool open.
    throw error;
  }
}
~~~

In this example, `buildApplication` receives the secret provider, HTTP client, and server factory from **bootstrap infrastructure** (specific implementations omitted). They are created in the infrastructure layer, typically from deployment SDKs or DI registries. The code shows **object ownership**, without claiming any particular framework's server factory shares this exact API.

**Important note:** `AppHttpServerFactory.create` receives the application interactors `ListMyOrders` and `GetShippingQuote`, not the carrier gateway for the controller to call directly. Real HTTP routes can accept `ListMyOrdersInputBoundary` and `GetShippingQuoteInputBoundary` interfaces to lower coupling even further. All credentials live inside adapters; the application depends only on the `CarrierQuoteGateway` port.

### 14.2. Entrypoint is the only place reading `process.env`

~~~ts
// infrastructure/bootstrap/main.ts (sketch)
// const app = await buildApplication({
//   env: process.env, // Only at bootstrap.
//   secrets: secretProviderFromWorkloadIdentity,
//   logger: safeInfrastructureLogger,
//   carrierHttp: configuredHttpsClient,
//   httpServerFactory: frameworkServerFactory,
// });
// await app.start();
// Register shutdown handler to await app.stop().
~~~

This approach also enables unit testing `loadRuntimeConfig` and `buildApplication` with fake dependencies without mutating global environment variables. You do not need an absolute ban on env reads in every infrastructure file, but **every configuration lookup must have clear ownership** and never spill into domain/use cases.

### 14.3. Startup probe does not replace runtime readiness

`SELECT 1` at startup proves connectivity **at that moment**, not that the DB stays healthy forever. When the database drops or the pool saturates, readiness must reflect actual ability to serve so the orchestrator shifts traffic away, while liveness does not necessarily depend directly on every external service. Probes need timeouts, rate limits, and care not to add load during dependency incidents.

### 14.4. Shutdown must have an owner

When the server receives a stop signal:

1. Stop accepting new requests.
2. Wait for active requests to finish within a deadline, or cancel per policy.
3. Conclude in-flight transactions / mark unknown outcomes for reconciliation.
4. Close the pool (`pool.end()`) and other client/runtime resources.
5. If the deadline expires, handle forced termination per platform rules without falsely claiming everything committed.

Closing the pool **before** stopping inbound requests causes active requests to fail needlessly. Never closing it leaves connections open and stalls shutdown/deployments.

## 15. Secret rotation, credential expiry, and safe pool replacement

"Storing secrets outside source code" is **insufficient** if an application reads a secret once and uses it forever. Secrets have a lifecycle: issued, used, rotated, revoked, and eventually invalidated.

### 15.1. API key rotation differs from DB credential rotation

| Credential | Usage | Rotation challenge | Design approach |
| --- | --- | --- | --- |
| Carrier API key | Sent in HTTPS request header. | Old key revoked; new requests need new key. | Cache secret with TTL/version, refresh/invalidate, bounded retry if idempotent. |
| Database password | Used when opening connections. | Pool holds old connections, new ones fail with expired password. | Support overlapping credentials and managed pool replacement/reconfiguration. |
| Short-lived DB token | Grants connection access briefly. | Token expires before pool opens next connection. | Use driver/provider **per-connection credential refresh** or rebuild pool in time. |
| Issuer JWT signing key | Verifier uses public keys/JWKS. | New `kid`, old key expired or revoked. | JWKS caching/refresh per issuer policy; never store private signing keys in verify-only APIs. |
| TLS certificate | Authenticates DB/API endpoints. | CA/cert rotated, chain mismatch. | Controlled trust-store/CA lifecycle and deploys; never disable cert verification. |

### 15.2. Replacing a pool without killing every active request

Suppose a service uses pool A with an older DB credential generation, and the secret manager now has a newer generation. A transition flow can:

1. Fetch the new secret from the verified source.
2. Create **pool B** with matching config/TLS settings.
3. Verify B's connectivity and required permissions.
4. Stop issuing **new operations** to pool A, routing the reader/gateway to B via a safe adapter/router mechanism.
5. Wait for in-flight operations/transactions on A to finish within a deadline; close A after draining.
6. Revoke the old credential per defined overlap policy and monitor error rates.

This is an **operational pattern**, not required for every driver. Some platforms support automatic credential refresh, while others prefer redeploys/rolling restarts. Crucially, the use case **knows nothing of pool A vs. B**; connection abstraction belongs to infrastructure.

### 15.3. Never write secrets into errors or metric labels

When credentials are invalid:

~~~text
Auth failed for DB user ... password=...       // Do not log verbatim.
carrier error request headers={X-Api-Key: ...} // Do not log.
~~~

Logs should carry only `component`, `operation`, classified error code, correlation ID, and safe metadata. If deep forensics are required, restrict access, redact, and enforce retention per policy. **Never put raw secrets or connection strings into metric labels**: both cardinality and leakage risk spike.

### 15.4. Managed identities are also credential boundaries

If infrastructure uses workload identity to obtain DB tokens or access the secret manager, that identity is still a credential. It avoids static passwords in env files, yet requires configuring roles, token refresh, and least-privilege scopes. The application still receives only `OrderSummaryReader`, never the workload token.

## 16. Multi-tenancy, pooled sessions, and Row-Level Security

A multi-tenant application can combine **tenant filtering in the SQL adapter** with **Row-Level Security (RLS)** in the database for defense in depth.

### 16.1. Risk of storing tenant state on a pooled session

Wrong:

~~~sql
-- Unsafe if connection is reused for another tenant
-- without resetting context.
SET app.tenant_id = 'TENANT-A';
SELECT * FROM orders;  -- Assumes RLS reads app.tenant_id.
-- Connection returns to pool, TENANT-A context lingers!
~~~

Request B receives the old session. If the adapter fails to set/reset the context properly, RLS sees the wrong tenant. A shared pool **must never** retain `currentTenant` across connections without guaranteed lifecycle cleanup.

### 16.2. Transaction-local session state, not global session state

In PostgreSQL, one approach is using `SET LOCAL` or `set_config(..., true)` **inside a transaction** on a pinned client:

~~~ts
// infrastructure/sql/tenant-scoped-reader.ts (illustrative)
const client = await pool.connect();
try {
  await client.query("BEGIN");
  await client.query(
    "SELECT set_config('app.tenant_id', $1, true)",
    [verifiedActor.tenantId],
  );
  const result = await client.query(
    "SELECT id FROM orders WHERE customer_id = $1",
    [verifiedActor.customerId],
  );
  await client.query("COMMIT");
  return result.rows;
} catch (error) {
  try { await client.query("ROLLBACK"); } catch { /* safe log */ }
  throw error;
} finally {
  client.release();
}
~~~

The third parameter `true` of `set_config` scopes the setting **locally to the transaction** in PostgreSQL. Ensure the RLS policy actually reads that setting, missing context **denies by default**, the service account does not accidentally bypass RLS, transaction/connection cleanup is sound, and any connection pooler mode is compatible.

**Important warning:** This is a specific infrastructure technique, not mandatory for every application. Never pass `verifiedActor` from the controller directly to a SQL driver in the business layer; a **tenant-scoped database adapter** receives the tenant from a validated query port/application context. Relying on SQL `WHERE` tenant/customer clauses paired with least-privilege roles and no session state can yield a simpler design.

### 16.3. RLS does not replace use case authorization

RLS restricts rows at the database; it does not know whether a user holds `orders:read-own`, may issue refunds, or when order statuses can transition. The application/domain still owns **permissions and business rules**. Also never trust a query string `?tenant=T2` to set session tenant—identity must come from verified credentials.

### 16.4. One pool per tenant can exhaust connections

If a system has 500 tenants and allocates a pool of max 10 per tenant per instance, connection demand balloons quickly. Choosing between **shared pool + tenant filter/RLS** vs. **tenant-specific databases/pools** depends on isolation/security requirements and connection budgets. If tenants have separate databases, cache/evict/drain pools bounded by active tenants rather than spawning unbounded pools for arbitrary user IDs.

## 17. Infrastructure errors and operational messages: classify by true owner

| Event | Which boundary detects it? | Expected outcome | What NOT to do |
| --- | --- | --- | --- |
| Missing `AUTH_ISSUER`. | Startup config loader. | Fail startup, log safe key. | Start up and accept JWTs without issuer verification. |
| `POOL_MAX=abc`. | Startup config loader. | Fail startup. | Use `NaN` or silent default. |
| DB password expired. | Pool/DB auth adapter. | Misconfigured/credential refresh and alert. | Return 403 "customer unauthorized." |
| Pool waits too long for connection. | Pool/driver adapter. | Unavailable/backpressure, measure saturation. | Spawn a second pool per request to "dodge the queue." |
| DB returns zero valid rows. | SQL adapter. | Empty array, no orders in scope. | Treat as outage. |
| DB query fails to execute. | SQL adapter. | Neutral error, outer error mapping. | Return `[]` and display "no orders." |
| Invalid/unverified JWT. | Auth adapter. | 401, do not invoke use case. | Decode token and trust `sub`. |
| Valid actor lacks permission. | Use case. | 403 or equivalent mapping. | Catch DB `42501` to decide user permissions. |
| JWKS endpoint temporarily fails. | Auth adapter/dependency. | Classify incomplete verification per security policy; fail closed. | Accept unverified tokens. |
| Carrier returns 401 due to bad API key. | Carrier adapter. | `CarrierMisconfigured` + alert. | Return 401 to user as if login token failed. |
| Carrier rate-limits us. | Carrier adapter. | Unavailable/backoff per retry policy. | Retry infinitely on a synchronous request. |
| Pool shutdown while requests run. | Bootstrap/HTTP adapter. | Drain/cancel with deadline; safe log. | Drop promises or claim all requests succeeded. |
| ACK lost after `COMMIT`. | Transaction host/UoW. | Indeterminate state; reconcile. | Assume rollback because the network failed. |

### 17.1. Do not let raw errors cross the application

An application port can expose `OrderReadUnavailable`. The SQL adapter maps specific driver errors to it, the HTTP adapter maps it to 503 (per API contract), and an outer handler maps unknown errors to a generic message.

Never do this:

~~~ts
if (error.message.includes("password authentication failed")) {
  return { ok: false, code: "FORBIDDEN" };
}
~~~

Driver messages vary by version/locale and leak internals. Authentication failures of the **DB service account** have nothing to do with a customer's business permissions.

### 17.2. Pool exhaustion is a system incident, not a customer quota

If the pool hits max, requests queue for an idle client or time out. That does not mean a customer "has too many orders" or "lacks access." Inspect:

- Active/idle/waiting connection counts.
- Concurrent requests, transaction durations, and lock waits.
- Slow queries, connection leaks, or `poolMax` sized too small for workload.
- DB CPU/IO, autoscaled instance count, and `max_connections`.

Fixes include optimizing queries/transactions, shortening connection hold times, adding admission control, or sizing pools reasonably—not blindly raising `max` every time.

## 18. Observability and safe logging policies

Infrastructure orchestration needs **health visibility** without placing secrets into telemetry.

### 18.1. Useful metrics

| Metric | Meaning | Usage |
| --- | --- | --- |
| `db.pool.total`, `idle`, `waiting` | Pool size and wait queue (per driver support). | Detect saturation/leaks; monitor after autoscale. |
| `db.acquire.duration` | Latency to check out a connection. | Separate pool contention from slow queries. |
| `db.query.duration` | Query execution time. | Spot slow queries/N+1, p95/p99. |
| `db.transaction.duration` | Transaction hold duration. | Spot lock contention / overly long transactions. |
| `db.unavailable.count` | Connection errors / DB transiently unavailable. | Track outages and retry policy. |
| `db.credential.failure.count` | Bad/expired service credentials. | Ops alerts and rotation monitoring. |
| `auth.invalid_token.count` | Tokens failing verification. | Security monitoring without logging raw tokens. |
| `secrets.fetch.failure.count` | Secret provider failures. | Separate permission denials from outages. |
| `carrier.auth_failure.count` | Partner API key rejected. | Detect broken key rotations. |

Drivers do not automatically emit these exact names; they are **illustrative names** for an organization's telemetry. Never use `customerId`, raw tokens, connection strings, or dynamic secret references as metric labels to avoid high cardinality and data exposure.

### 18.2. Allowlist-based logging

~~~ts
logger.error({
  requestId: safeRequestId,
  code: "ORDER_DB_UNAVAILABLE",
  operation: "readForCustomer",
  component: "PgOrderSummaryReader",
  // No dbDsn, SQL params, Authorization header, or raw error.
});
~~~

When deep diagnostics are needed, technical details can go to a protected/redacted internal channel. User data, SQL bindings, and secrets must comply with retention, access controls, and third-party telemetry export rules.

### 18.3. Health/readiness must not expose private infrastructure

A public endpoint should never return:

~~~json
{
  "databasePassword": "...",
  "jdbcUrl": "...",
  "poolConnections": ["...raw internal address..."]
}
~~~

Return minimal aggregated health signals instead (e.g., ready/not ready, request/correlation ID where appropriate). Detailed diagnostics belong on access-controlled operational channels. Readiness can depend on the DB if core functionality cannot serve when the DB is down, while avoiding probes so frequent that they worsen load.

## 19. Testing by boundary: no real secrets needed for use cases

A well-separated design proves **use cases test with fake ports**, config loaders test with key/value maps, authentication tests with test-only credentials, and pooling tests at adapters/bootstrapping. Production DSNs never belong in unit tests.

### 19.1. Config unit tests without touching global `process.env`

~~~ts
// infrastructure/config/runtime-config.test.ts
import { strict as assert } from "node:assert";
import {
  loadRuntimeConfig,
  InvalidRuntimeConfig,
} from "./runtime-config";

const validEnv = Object.freeze({
  HTTP_PORT: "8080",
  ORDERS_DB_POOL_MAX: "8",
  ORDERS_DB_CONNECT_TIMEOUT_MS: "2500",
  ORDERS_DB_IDLE_TIMEOUT_MS: "30000",
  ORDERS_DB_DSN_SECRET_REF: "test/orders/db",
  AUTH_ISSUER: "https://identity.example.org/",
  AUTH_AUDIENCE: "order-api",
  AUTH_JWKS_URL: "https://identity.example.org/keys",
  CARRIER_API_BASE_URL: "https://carrier.example.org/",
  CARRIER_API_KEY_SECRET_REF: "test/carrier/key",
});

const cfg = loadRuntimeConfig(validEnv);
assert.equal(cfg.http.port, 8080);
assert.equal(cfg.database.poolMax, 8);
assert.equal(cfg.auth.audience, "order-api");
assert.equal(cfg.database.dsnSecretRef, "test/orders/db");

assert.throws(
  () => loadRuntimeConfig({
    ...validEnv, ORDERS_DB_POOL_MAX: "NaN",
  }),
  InvalidRuntimeConfig,
);
assert.throws(
  () => loadRuntimeConfig({
    ...validEnv, ORDERS_DB_POOL_MAX: "0",
  }),
  InvalidRuntimeConfig,
);
assert.throws(
  () => loadRuntimeConfig({
    ...validEnv, AUTH_JWKS_URL: "http://unsafe.invalid/keys",
  }),
  InvalidRuntimeConfig,
);
assert.throws(
  () => loadRuntimeConfig({
    ...validEnv, ORDERS_DB_DSN_SECRET_REF: "",
  }),
  InvalidRuntimeConfig,
);
~~~

Tests do not mutate `process.env`, connect to a database, or use real credentials. Also assert that error messages **contain no sensitive values** when input is invalid; in `InvalidRuntimeConfig` above, the message includes only the key name.

### 19.2. Use case unit tests with fake ports

Section 5.1 tested permissions and query bounds. Add:

~~~ts
import { strict as assert } from "node:assert";
import { ListMyOrders } from "./list-my-orders";
import {
  OrderReadUnavailable,
  type OrderSummaryReader,
} from "./list-my-orders-contract";

let called = 0;
const failingReader: OrderSummaryReader = {
  async readForCustomer() {
    called++;
    throw new OrderReadUnavailable();
  },
};
const useCase = new ListMyOrders(failingReader);
const actor = {
  tenantId: "T-1",
  customerId: "C-1",
  permissions: ["orders:read-own"],
};

assert.deepEqual(await useCase.execute({
  actor, limit: 20,
}), { ok: false, code: "DEPENDENCY_UNAVAILABLE" });
assert.equal(called, 1);

assert.deepEqual(await useCase.execute({
  actor: { ...actor, permissions: [] },
  limit: 20,
}), { ok: false, code: "FORBIDDEN" });
assert.equal(called, 1); // Lacks permission: dependency not called.
~~~

Here, the fake knows nothing of DSNs, secrets, or pools. If testing `ListMyOrders` requires constructing a `Pool`, infrastructure has already leaked into the use case.

### 19.3. SQL adapter contract tests: verifying scope and exposed data

Adapter tests should cover:

| Scenario | Expected behavior |
| --- | --- |
| `tenantId=T1`, `customerId=C1`. | SQL receives both parameters; returns only T1/C1 orders. |
| Same ID across two tenants. | No cross-tenant access even when IDs match in another scope. |
| Query returns 0 rows. | `[]`, does not report unavailable. |
| DB connection error. | `OrderReadUnavailable`, never returns `[]`. |
| Driver returns `42501`. | `OrderStoreMisconfigured`, never actor `FORBIDDEN`. |
| Raw status outside enum. | `CorruptOrderSummary`. |
| `total_vnd_text = "9007199254740993"`. | Preserved as exact string, no precision loss. |
| `total_vnd_text = "-1"`. | Mapping error per non-negative money contract. |
| Raw row contains token/`internal_note` columns. | DTO includes only the four allowed fields. |
| `limit > 50`. | Adapter rejects; sends no SQL. |
| Unknown error code. | Never masquerades as `NOT_FOUND` or `FORBIDDEN`. |

Unit tests using a fake `Pool.query` can assert **parameterized SQL patterns** and mapping. Yet fakes do not prove the real DB enforces RLS, has proper indexes, executes transactions cleanly, or matches our assumptions about driver error shapes. Add integration tests against a real database and schema.

### 19.4. Testing pool lifetime and connection release

A composition/bootstrap test should verify:

1. One application initialization creates **exactly one pool** for the datasource in this example.
2. Handling 100 requests does not create 100 additional pools.
3. Two repositories sharing a datasource receive the **same pool instance**, not the same **transaction client**.
4. `stop()` stops accepting requests and then invokes `pool.end()` once via the owner.
5. Startup failing after pool creation cleans up the resource.
6. When calling `pool.connect()`, connections are released in `finally` on success, query errors, and thrown callbacks.
7. Multi-statement transactions reuse one client; never three separate `pool.query()` calls for BEGIN/UPDATE/COMMIT.
8. On connection acquisition timeout, the system returns an unavailable error per contract without spawning extra pools outside policy.

Tests can inject a **fake pool factory/HTTP server factory** at the composition root or run adapter composition tests in an isolated environment. For example, `buildApplication` currently accepts a server factory while hardcoding `createOrdersPool`; to make pure unit testing easier, pass the pool factory as a **bootstrap** parameter (never into the application), or test `createOrdersPool` separately via an integration harness. That is an **outer-ring seam** that leaves the use case untouched.

### 19.5. Authentication testing must not stop at payload decoding

Test using **test-only** keys, tokens, and a controlled JWKS test server:

- Valid token with matching issuer, audience, signature, `exp`, tenant ID, subject, and permissions -> `VerifiedActor`.
- Missing/bad signature, `alg=none`, expired, wrong audience, wrong issuer -> rejected.
- Token with wrong-type `tenant_id`, non-string-array `permissions`, missing `sub` -> rejected.
- Valid token lacking `orders:read-own` -> **use case** returns `FORBIDDEN`.
- JWKS endpoint unavailable or key rotation -> security policy fails closed, classifying dependency issues so they are not confused with bad user credentials if required.
- No test logs raw access tokens or private test keys to public output.

Never place production tokens or real secrets in fixtures. Claim-mapping tests must match the **real identity provider's contract**, never assuming every issuer shares one claim schema.

### 19.6. Testing secret providers and carrier gateways

A fake secret provider can return `"test-key"` for test references or simulate `SecretUnavailable` / `SecretPermissionDenied`. A fake HTTP client checks:

- The API key goes into the adapter's header and **never** appears in input/output DTOs.
- The HTTP request targets the configured HTTPS endpoint with a timeout.
- Provider returns 200/valid body -> properly typed `ShippingQuote`; no floating-point money.
- Provider returns 401/403 -> `CarrierMisconfigured`, not user permission error.
- Provider returns 429/503 -> `CarrierUnavailable`.
- Provider returns malformed body or negative price -> `InvalidCarrierResponse`.
- Secret fetch errors -> handled per designed policy without exposing raw secret exceptions to users.
- Credential caching/refresh, if present, is tested with controllable rotation/expiry.

Tests should assert **codes and side effects** rather than asserting full error messages containing sensitive headers or URLs.

### 19.7. Integration tests protecting real resources

Against an isolated DB/identity test environment:

1. T1/C1 and T2/C1 data remain isolated in queries; an actor cannot override tenant via query string.
2. An under-privileged DB account triggers an **operational error**, never an empty result or user 403.
3. Small pool under concurrent requests respects the configured connection budget; timeouts are handled cleanly.
4. A transaction shares one client and rolls back completely when the second statement fails.
5. RLS, if enabled, denies access when session context is missing/wrong; returned clients do not carry prior request tenants.
6. Connection leak check: repeated failing queries/rollbacks never steadily climb active client counts.
7. Rolling restarts/rotations neither leak secrets nor sever transactions contrary to contract.
8. Observability records needed metrics without writing raw DSNs, tokens, API keys, or PII.

You do not need one giant end-to-end suite for everything. Unit tests prove policy, adapter contract tests prove mapping, and integration tests prove infrastructure behavior—the three complement each other.

### 19.8. Architecture tests: forbidding inward-violating imports

Static dependency checks by folder/layer:

~~~text
domain/**         MUST NOT IMPORT infrastructure/**, frameworks, pg, prisma
application/**    MUST NOT IMPORT infrastructure/**, process.env, pg.Pool,
                  Express.Request, SecretProvider implementations
infrastructure/** MAY import application ports to implement them
bootstrap/**      MAY know both application and concrete adapters
~~~

A subtle point: **blocking the string `process.env` via regex is not enough** if the application imports a framework `ConfigService` or takes `DatabaseSettings` in its constructor to create its own pool. Architecture reviews must examine **dependency scope and meaning**, not just keywords.

## 20. Anti-patterns: incomplete ways of separating infrastructure

### 20.1. Moving `process.env` into a helper called by the use case

~~~ts
// application
const dsn = envUtil.getDatabaseUrl();
~~~

Still wrong: the application is querying infrastructure config. Moving the env read into a utility does not satisfy the Dependency Rule if the use case depends on that utility.

### 20.2. Passing the entire `RuntimeConfig` to every class

~~~ts
new ListMyOrders(reader, runtimeConfig);
~~~

The use case can accidentally read `poolMax` or API keys, and its constructor becomes coupled to every deployment change. **Inject only the business ports**, never a system-wide "config bag."

### 20.3. Creating a pool per request or per repository method

Creating a pool per request is not "connection pooling." Pools must be created at the composition root per datasource, reused across requests, and shut down by their owner.

### 20.4. Storing `currentTenant` in a singleton

~~~ts
class UnsafeDbGateway {
  currentTenant = "";
}
~~~

Concurrent requests A and B can overwrite the field, causing cross-tenant queries. Pass parameters per invocation, filter in SQL, and scope tenant context properly.

### 20.5. Using `pool.query` for multi-statement transactions

`pool.query("BEGIN")` and `pool.query("COMMIT")` can run on different connections. Transactions must pin a dedicated client/session with proper rollback and release.

### 20.6. Setting an enormous max pool size to "fix slowness"

This can overload the DB or hit `max_connections` during autoscaling. Measure waiting queues, query durations, pool leaks, and deployment-wide budgets instead of guessing.

### 20.7. Decoding JWTs without verifying signatures

`JSON.parse(Buffer.from(payload).toString())` reads unverified payloads **that an attacker can forge**. The auth adapter must verify issuer, audience, expiry, and signature against trusted keys.

### 20.8. Trusting `tenantId` and `permissions` from HTTP bodies

That is an authorization boundary failure. Construct the actor from verified credentials; let the application enforce policy and the SQL adapter filter scope.

### 20.9. Calling `OrderStoreMisconfigured` a `FORBIDDEN`

DB service-account privileges and user business permissions belong to different principals. Classify and report operational faults separately.

### 20.10. Putting secrets into exceptions, logs, or health responses

Even if `logger.debug(config)` runs only in staging, staging often holds real credentials. Use allowlists, redaction, and block raw error output at the outer boundary.

### 20.11. Keeping credentials forever in a singleton without rotation support

A pool holding a stale DSN or a carrier client with a cached API key breaks after rotation. Credential lifecycle belongs in infrastructure with appropriate refresh/rebuild support.

### 20.12. Disabling TLS certificate verification just to connect

`rejectUnauthorized: false` leaves connections without proper server authentication. Fix trust chains, CAs, hostnames, and deployment config rather than bypassing verification.

### 20.13. Calling `SET tenant` without resetting on pooled connections

Session state can linger into the next request. With session-variable-based RLS, use transaction-local context and thoroughly test missing context and connection reuse.

### 20.14. Caching DataLoaders, actors, or tenant responses in a global object

Shared singletons fit **user-neutral resources** like pools, not mutable per-request data. Caches holding sensitive data require tenant isolation, permission checks, and invalidation—never share blindly.

### 20.15. Having a repository instantiate its own secret provider and DB pool

~~~ts
class OrdersRepository {
  constructor() {
    const cfg = loadRuntimeConfig(process.env);
    // this.pool = new Pool(...);
  }
}
~~~

A repository that spawns its own pool obscures ownership and complicates testing and shutdown. Receive the pool or query executor from the composition root rather than owning application-wide config.

### 20.16. Swallowing all errors as `[]` so "the UI won't crash"

If the DB drops and the repository returns an empty list, users see false information and monitoring cannot distinguish empty data from an outage. Use explicit result/error contracts and user-friendly presenters.

## 21. Procedure for refactoring infrastructure out of a use case

A codebase may currently have a use case calling `process.env`, creating `PrismaClient`, verifying JWTs, reading API keys, and returning HTTP JSON. Refactor around **contracts and tests**, not just "moving files between folders":

1. **Document current business goals.** For instance, `ListMyOrders` returns only the logged-in caller's orders when they hold `orders:read-own`.
2. **Inventory technical dependencies.** Locate `process.env`, connection strings, DB pools, ORMs, JWT libraries, HTTP frameworks, SDKs, caches, and logs imported by use cases/domain.
3. **Classify information.** Separate business policy, deployment config, secrets, verified actor, and runtime resources; identify each owner.
4. **Write policy-protecting unit tests.** Unauthorized actors must not invoke the repository; query tenant/customer come from the verified actor; monetary amounts preserve precision.
5. **Define the application output port.** `OrderSummaryReader.readForCustomer(query)` returns a narrow projection, never ORM models or pools.
6. **Make the interactor accept only ports.** Remove `DATABASE_URL`, JWTs, SQL, `Request`, and connection managers from use-case constructors and methods.
7. **Create a typed configuration loader.** Read env at the entrypoint, validate ranges/URLs/secret references, fail fast on error, and never log secrets.
8. **Design the secret provider.** Pick a trusted credential source, enforce least privilege, and plan rotation/caching per operations policy.
9. **Move SQL into the infrastructure adapter.** Bind tenant/customer parameters, select minimal fields, parse rows, and translate driver errors.
10. **Create the pool in the composition root.** One pool per datasource/process in the example, shared across stateless repository adapters.
11. **Extract the authentication adapter.** Verify tokens against trusted issuer/audience/keys and map to `VerifiedActor`; let the application decide permissions.
12. **Move external API keys into gateway adapters.** The application depends only on the `CarrierQuoteGateway` capability.
13. **Update the controller.** Parse HTTP, invoke verifier/use case, map results to status codes; never query the DB or call the carrier directly to bypass policy.
14. **Design shutdown/readiness.** Drain servers, close pools, handle secret refresh/rotation, and keep health checks free of internal details.
15. **Add layered tests.** Config unit, application fakes, adapter contracts, auth verifier, DB integration, pooling/concurrency, cache/logging safety.
16. **Verify deployment scale.** Connection budget = instances × max pool, including workers and rolling deployments.
17. **Verify isolated transactions.** Multi-statement transactions pin one client; never use global session state or independent `pool.query` calls for BEGIN/COMMIT.
18. **Protect tenants and sensitive data.** SQL filters/RLS policies, response caching rules, log redaction, no secret/stack leaks.
19. **Remove legacy paths.** Leave no routes creating pools inside handlers or reading identity from bodies.
20. **Monitor production.** Pool waiting, query p95, auth failures, DB credential errors, secret fetch failures, and unexpected errors.

### 21.1. Before/after refactoring table

| Before | After | Value |
| --- | --- | --- |
| `new Pool(process.env.DATABASE_URL)` in use case. | Pool created at composition root, injected into SQL adapter. | Clear pool lifecycle; no driver leakage into application. |
| Using `req.body.customerId`. | Verified actor from auth adapter; policy in use case. | Caller cannot spoof identity. |
| `useCase.execute(token, dbPassword)`. | `useCase.execute({ actor, limit })`. | Business inputs carry no secrets. |
| Repository returns `Prisma.Order[]`. | Port returns `OrderSummary[]`. | No ORM proxy or query implementation leakage. |
| Every repository reads `POOL_MAX`. | Typed startup config + pool factory. | Single validated source of configuration. |
| Controller catches `pg.DatabaseError`. | Adapter translates errors; controller maps application result. | Driver swaps barely affect API; exceptions never leak. |
| API key lives inside use case class. | Secret provider + carrier gateway adapter. | Secret lifecycle independent of business policy. |
| No `pool.end()`. | Bootstrap manages drain/close. | Prevents connection leaks on deploy/shutdown. |
| Tests require a real DB for all logic. | Use case fakes port; integration tests target adapters. | Fast tests and clear boundaries. |

### 21.2. Do not turn feature flags into uncontrolled business config in env

A `POOL_MAX` variable is infrastructure. Yet `DISCOUNT_RATE=20%` may be a **business policy** hidden in environment variables. When discount rates vary by customer, schedule, policy version, or audit requirements, do not let entities read `process.env.DISCOUNT_RATE`.

Instead, model a **pricing policy** in the domain/application and inject a **trusted policy data source** when needed, with versioning, effective dates, and tests. Runtime config can select an **implementation** (e.g., strategy) at the composition root, while business rules and invariants remain explicit in the inner rings. Never equate "moving everything to env" with successful infrastructure separation.

### 21.3. Serverless and workers still need a resource owner

In serverless environments, an instance may be reused across invocations, while cold starts spawn many independent pools. Module-scoped pools per instance reduce creation inside one instance, yet **do not cap total connections** during autoscaling.

Therefore consider managed pooling/proxies, lower pool max, shorter transactions, and connection budgets. For queue workers, pools can live per worker process; each job carries its own actor/service identity and transaction session—never write `currentJobTenant` into a singleton.

### 21.4. ADR for infrastructure decisions

A concise, reviewable record:

~~~text
Decision: Use case ListMyOrders receives only OrderSummaryReader.
Auth: verified actor from HTTP auth adapter; permissions checked in application.
Config: loaded/validated once at bootstrap.
Secrets: DSN/API key fetched via secret provider, never through business ports.
DB pool: 1 pool per datasource per process, max 8 per environment.
Connections: pool.query for single reads; pinned client for transactions.
Tenant isolation: WHERE tenant/customer queries; RLS if required by policy.
HTTP: no-store for personal data, stable public error codes.
Rotation: new credentials via pool refresh/rebuild per runbook.
Tests: application fakes, config parser, DB adapter contract,
       auth verifier, pool lifecycle, and tenant integration tests.
Revisit when: autoscaling, secret rotation, RLS, or DB topology changes.
~~~

An ADR does not replace code or tests, yet clarifies guarantees and limits so future engineers do not accidentally create per-request pools or throw SQL errors into use cases.

## 22. Practice exercises

### Exercise A — Classifying dependencies

A class holds: `discountRate`, `DATABASE_URL`, `poolMax`, `customerId` from a JWT, and `carrierApiKey`.

**Task:** Which category does each belong to? Which are allowed into the domain/use case?

**Hint:** `discountRate` may be a business policy to model explicitly; DSN/`poolMax` are infrastructure, API key is a secret. `customerId` is valid only after credential verification and belongs to the **invocation's actor**. Domain/use cases must never receive raw secrets or pool settings.

### Exercise B — Per-request pools and autoscaling

A system runs 20 instances. Each request creates a pool with max 10; an instance handles up to 40 concurrent requests.

**Task:** Calculate the maximum **potential connection count** if all pools open fully, and explain why that is not a fixed runtime number.

**Hint:** 20 × 40 × 10 = **8,000 potential connections** in this hypothetical model. Pools open lazily and OS/resource limits may cap them earlier; the flaw is spawning huge numbers of unmanaged pools. With one pool of max 10 per instance, the configured budget becomes 20 × 10 = 200 before counting workers/maintenance.

### Exercise C — Loss of database access privileges

An API caller is authenticated with `orders:read-own`, yet PostgreSQL returns SQLSTATE `42501` when querying `orders`.

**Task:** Should HTTP return a customer authorization error? Why or why not?

**Hint:** No. `42501` reflects the DB connection account's privileges, an operational/configuration fault; the adapter maps it to `OrderStoreMisconfigured`. Never pretend it is `FORBIDDEN`; the outer handler returns a generic error and alerts operations.

### Exercise D — Forgeable JWT payload

A developer merely decodes a JWT to extract `sub` and `tenant_id`, then invokes `ListMyOrders`.

**Task:** Explain how an attacker can exploit this and what checks must be added.

**Hint:** An unsigned/unverified payload can be forged to impersonate anyone. The auth adapter must verify signature, algorithm allowlist, issuer, audience, expiration, and claim schema using trusted keys; raw user input never becomes `VerifiedActor`.

### Exercise E — Testing the application without credentials

`ListMyOrders`'s constructor takes `Pool` and `JwtVerifier`. Every unit test must supply a DB URL and JWKS.

**Task:** Refactor the signatures and design appropriate fakes.

**Hint:** Have the interactor take `OrderSummaryReader`, and its input take `VerifiedActor`. Test with a fake `readForCustomer` asserting permissions/tenant/limit without needing JWTs or pools. Test the verifier and SQL adapter separately.

### Exercise F — Shared pool, unshared tenant

Two requests A/Tenant-A and B/Tenant-B query concurrently. A singleton SQL adapter has `setTenant(tenant)` and reads `this.currentTenant` inside its query.

**Task:** Identify the bug and how to fix it.

**Hint:** Mutable singleton fields get overwritten across requests, leaking data. Pass tenant in each `readForCustomer(query)`, use parameterized SQL, and never store `currentTenant` in a singleton.

### Exercise G — Broken transaction with `pool.query`

A repository executes:

~~~ts
await pool.query("BEGIN");
await pool.query("UPDATE orders SET ...");
await pool.query("COMMIT");
~~~

**Task:** Why is there no guarantee all statements share a transaction?

**Hint:** Each `pool.query` can check out and release a different client. You must `const client = await pool.connect()`, run every statement on **that same client** inside `try/catch/finally`, and release it; across multiple repositories, use a transaction/UoW adapter.

### Exercise H — Rotating database secrets

The secret manager updated the DB password, yet the pool was created from the old DSN and still holds open connections.

**Task:** What mechanism does the application need without editing the use case?

**Hint:** Refresh/recreate the pool with the new credential, verify connectivity, switch new operations to the new pool, and drain/close the old pool—or use a driver credential callback/managed identity if supported. Never pass passwords into `ListMyOrders`.

### Exercise I — Pool max vs. DB connection limit

The database allows 300 connections for this service group, yet deployment runs 45 app instances (pool max 8 each) and 8 worker instances (pool max 6 each).

**Task:** Compute the configured connection demand and propose two mitigations.

**Hint:** 45×8 + 8×6 = **408**, exceeding the 300 budget (even before maintenance reserve). Lower per-instance pool maxima/concurrency, optimize query duration, evaluate a managed pool proxy, or rebalance workloads; monitor p95/waiting counts.

### Exercise J — Secrets appearing in logs

The application logs `logger.info({ runtimeConfig, dbDsn, error })` when startup fails.

**Task:** List which data must be removed and how to preserve debuggability without exposing secrets.

**Hint:** Never log DSNs, passwords, tokens, or raw errors with SQL params. Log only config **keys**, error class codes, components, request/correlation IDs, and safe metadata; keep sensitive diagnostics in access-controlled redacted channels.

### Exercise K — RLS and pooled connections

Request A runs `SET app.tenant_id='A'` and releases the connection; request B reuses it without setting a tenant.

**Task:** What can happen, and how do you design safe context handling?

**Hint:** Request A's session state can affect B. Use a pinned transaction with `SET LOCAL`/`set_config(..., true)`, deny-by-default on missing context, cleanup, and connection-reuse integration tests; or rely on strict SQL tenant filters without session state.

### Exercise L — Carrier returns 403

The customer holds `shipping:quote`, yet the partner responds with `403 INVALID_API_KEY`.

**Task:** Which layer owns this error, and should the customer be asked to log in again?

**Hint:** Our integration service's credential was rejected; the gateway maps it to `CarrierMisconfigured` and alerts ops/rotation. Never blame the customer's login token.

### Exercise M — Readiness under pool saturation

`SELECT 1` succeeds at startup. An hour later, the pool has a long wait queue and most requests time out.

**Task:** Why is a startup probe insufficient, and which metrics should be monitored?

**Hint:** Startup connectivity does not guarantee ongoing serviceability. Monitor active/idle/waiting counts, acquisition latency, query duration, transaction duration, error counts, and DB resource budgets; implement readiness/backpressure with proper timeouts.

### Exercise N — Using env for business discounts

A team adjusts promotional pricing via `DISCOUNT=0.20` in environment variables for every campaign.

**Task:** Highlight what must be considered so business policy is not buried in infrastructure.

**Hint:** Model domain pricing policy with effective dates, versioning, and audit/tests; config may pick an implementation, yet dynamic business rules should not become an unchecked global env variable.

### Exercise O — Unit tests using real tokens/JWKS

A test suite logs into a production account to fetch a JWT and hits a real secret manager.

**Task:** Propose how to split the tests.

**Hint:** Application unit tests use a fake reader and typed actor; verifier tests use test-only keys/tokens and a fake JWKS; secret provider/gateway tests use stubs; integration tests use isolated identity/DB sandboxes. Never store production tokens or secrets in fixtures.

## 23. Checklist for reviewing separation of frameworks, config, and secrets from business logic

- [ ] Domain/application never reads `process.env`, OS keychains, secret stores, or deployment metadata.
- [ ] Domain/application never imports `pg.Pool`, `PrismaClient`, `EntityManager`, HTTP frameworks, or cloud SDKs.
- [ ] Use cases receive capability ports, never raw DSNs, API keys, JWTs/tokens, or global config bags.
- [ ] Business policies are explicitly modeled rather than hidden in `POOL_MAX` or env-only discounts.
- [ ] Runtime config is parsed/validated only at the bootstrap/config-adapter boundary with clear ownership.
- [ ] Port/pool/timeout numbers are validated for format, range, and safe integer bounds.
- [ ] Secret references are distinct from secret values; values are never serialized into public config.
- [ ] No credentials/private keys are hardcoded in source, image builds, or fixtures.
- [ ] Secret providers use least privilege and separate permission denials from transient unavailability.
- [ ] Credential rotation/expiry strategies exist for drivers, pools, and external API clients.
- [ ] TLS/CA/hostname verification is properly configured; verification is never disabled to bypass errors.
- [ ] Pools are created per datasource/application lifecycle, never per request.
- [ ] Pools/factories have shutdown owners, startup-failure cleanup, and graceful draining.
- [ ] Connection budgets account for autoscaling, workers, rolling deploys, and DB headroom.
- [ ] Pool max is tuned against real workloads rather than raised blindly when queries are slow.
- [ ] Single independent queries use the pool per contract; multi-statement transactions pin a single client.
- [ ] Transaction clients are always released in `finally` and never escape their scope.
- [ ] Singleton interactors/repositories hold no `currentTenant`, `currentUser`, `currentConnection`, or `lastResult`.
- [ ] Caller identity comes from verified tokens/sessions; bodies/queries never self-assert `tenantId` or permissions.
- [ ] Auth adapters verify signature, issuer, audience, expiration, and claim schema.
- [ ] Invalid/unauthenticated tokens are kept distinct from authenticated actors lacking permissions.
- [ ] Use cases still enforce permissions and business rules after authentication.
- [ ] SQL queries always filter by tenant/customer scope with bound parameters.
- [ ] If using RLS over pooled sessions, context is transaction-local, deny-by-default, and reuse-tested.
- [ ] DB service accounts use least privilege; `42501` is never confused with actor `FORBIDDEN`.
- [ ] SQL adapters return only required output DTOs/projections, never raw rows or ORM proxies.
- [ ] Money and timestamps map with explicit units/precision; large amounts are never rounded via `Number`.
- [ ] DB network/credential/data-corruption errors are kept distinct from `NOT_FOUND`/empty arrays.
- [ ] Partner gateways hold secrets inside adapters; quote use cases never receive API keys.
- [ ] Carrier 401/403 errors are distinguished from end-user HTTP 401/403 responses.
- [ ] API responses/errors never expose raw SQL, stack traces, secrets, bearer tokens, or private endpoints.
- [ ] Logging uses allowlists and redaction; metric labels contain no secrets or PII.
- [ ] Readiness/liveness probes have timeouts and leak no private infrastructure state.
- [ ] Application unit tests use fake ports, needing no production env or real DB.
- [ ] Config loader tests use fake maps without mutating global `process.env` across tests.
- [ ] Auth verifier is tested with test-only keys/tokens, covering issuer/audience/expiry/forgery.
- [ ] DB adapter tests check tenant SQL parameters, bounded results, and error codes.
- [ ] Pool lifecycle tests verify reuse, release, shutdown, and error cleanup.
- [ ] DB integration tests verify tenant isolation, connection limits, and RLS if present.
- [ ] Tests for secret rotation/failover and network failures verify errors are not masked as empty data.
- [ ] Static architecture rules uphold the Dependency Rule; the composition root wires concrete dependencies.
- [ ] ADRs/runbooks clearly document owners for config, secrets, pools, retries, rotation, and connection budgets.

## Conclusion

**Separating environment configuration, credentials, and connection pools from business logic** is not merely gathering `process.env` into a helper file. It is a decision about **dependency ownership and resource lifecycles**: the domain and application do not need to know whether they run in development or production, which DB driver is used, how API keys rotate, or how many clients live in a connection pool.

In the `ListMyOrders` example, the **authentication adapter** verifies credentials and constructs a request-scoped `VerifiedActor`; the **use case** enforces permissions and invokes `OrderSummaryReader`; the **SQL adapter** uses an injected pool to filter tenant/customer, read projections, and translate driver errors; and the **composition root** validates env, resolves secrets, creates pools/JWT verifiers/carrier gateways, and manages startup/shutdown. Every dependency obeys the **Dependency Rule**, and neither secrets nor drivers enter business inputs/outputs.

A reliable production design also demands **least privilege, TLS, rotation, pool budgeting, transaction session isolation, monitoring, and real-infrastructure testing**. When those concerns live cleanly in the outer rings under clear ownership, business policies evolve independently of frameworks and databases, systems scale without exhausting connections, and infrastructure failures are never disguised as erroneous business outcomes.
