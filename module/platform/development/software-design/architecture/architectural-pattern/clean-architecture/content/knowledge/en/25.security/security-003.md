# Keeping Tokens, Security Context, and Security Library Details Out of Use Cases

An API lets customers view orders. Requests carry an access token; the framework authenticates the token and attaches a principal to the request. If the use case directly accepts `Request`, `ClaimsPrincipal`, `Authentication`, or a JWT token, application policy becomes coupled to the HTTP framework and security library. If the use case accepts a raw token and decodes it itself, the domain/application must know about issuers, audiences, signatures, key rotation, and OAuth rules.

In **Clean Architecture**, an access token is an outer-boundary credential. The security adapter verifies the credential using an appropriate library, then transforms the result into a **minimal, verified security context**. The application receives this context through the input boundary and decides whether the use case is permitted. The domain preserves business invariants. When calling external services, infrastructure uses credentials belonging to that specific integration; the use case does not need to know tokens or how secrets are retrieved.

This lesson belongs to the **Security** chapter of the Clean Architecture module: separating business policy from UI, databases, and frameworks according to the Dependency Rule. The focus is on keeping tokens, security context, and security library details outside use cases.

After this lesson, you will be able to:

- Distinguish authentication, authorization, and domain invariants.
- Verify tokens at the security adapter and pass only the necessary actor context into the application.
- Avoid passing raw tokens, framework principals, JWT claims, or security-library types into use cases.
- Enforce authorization by actor, tenant, and resource at the application boundary.
- Manage credentials when calling external services without arbitrarily forwarding tokens.
- Protect secrets, logs, caches, and background jobs from leaking security context.
- Independently test token adapters, use case authorization, and dependency direction.

## 1. Three Concepts to Keep Separate

| Concept | Question | Example | Primary Responsibility |
| --- | --- | --- | --- |
| **Authentication** | Who is the caller and is the credential valid? | Verify token signature, issuer, audience, expiration, and status. | Security/input adapter. |
| **Authorization** | Is the authenticated caller allowed to perform this action on this resource? | Does the actor have permission to view an order in their tenant? | Application/use case and policy port. |
| **Domain invariant** | Does the behavior keep business state valid? | A cancelled order cannot be confirmed; totals must remain consistent. | Entity, value object, aggregate. |

A valid token does not mean the caller is allowed to do everything. A `role=admin` claim also does not automatically replace policies checking resource, tenant, state, and current permissions.

## 2. Flow of Credentials and Security Context

~~~mermaid
flowchart TD
  A["HTTP Authorization header"] --> B["Security adapter"]
  B --> C["JWT / OAuth library verifies credential"]
  C --> D["Map trusted claims to VerifiedActor"]
  D --> E["HTTP input adapter builds use-case input"]
  E --> F["Application authorization and workflow"]
  F --> G["Domain behavior and invariants"]
  G --> H["Output port / presenter"]
  X["Secret manager / key provider"] --> C
  Y["Partner credential provider"] --> Z["Outbound gateway"]
  F --> Z
~~~

**The raw token only needs to exist inside the adapter verifying it.** After verification, the adapter drops the token from business processing and constructs a compact context containing only the subject, tenant, permissions, or assurance level actually needed.

In the diagram, `VerifiedActor` is data understood by the application. It is not a JWT claims object, not `HttpContext.User`, not Spring Security's `Authentication`, and not a new token.

### 2.1. Dependency Flow

- The domain does not import JWT/OAuth packages, HTTP frameworks, cookie parsers, or security middleware.
- The application defines input contracts and required policies/ports.
- The security adapter depends on application contracts to create the context.
- The composition root wires together the verifier, adapter, use case, and presenter.
- Infrastructure adapters manage their own credentials when calling external systems.

If JWT is replaced with opaque tokens/introspection, Passport is replaced with Spring Security, or HTTP is switched to a message consumer, the use case still receives the exact same application contract.

## 3. Verifying Tokens in the Security Adapter

Never hand-roll signature verification algorithms or decode a JWT and treat its payload as trustworthy. Use a maintained library and explicitly configure all verification checks.

### 3.1. Conditions the Verifier Must Check

For a JWT access token, the adapter typically needs to verify:

- **Signature** using the public key or secret matching the issuer.
- **Algorithm allowlist** configured on the server; do not choose the algorithm solely from an untrusted token header.
- **Issuer (`iss`)** matches the configured issuer.
- **Audience (`aud`)** matches the receiving API/service.
- **Expiry (`exp`)** has not passed; check `nbf` if present.
- **Token purpose/type** fits an access token, avoiding misuse of ID tokens or tokens meant for another API.
- **Key ID (`kid`) and rotation** handled via a trusted key provider/JWKS with reasonable caching and refresh.
- Required claims such as `sub`, tenant, or scope have expected types and lie within supported domains.

JWTs are typically only signed, not encrypted by default. The payload can be read by anyone holding the token; do not put secrets, passwords, or sensitive data into claims assuming they are hidden.

If the system accepts multiple issuers, `sub` is only meaningful within an issuer's namespace. The adapter needs to map the issuer/subject pair to a stable internal user ID or keep the issuer namespace inside the actor context; do not assume two issuers cannot emit the same `sub`.

With **opaque access tokens**, the adapter can call an introspection endpoint or token service. It must verify active status, audience/resource, expiry, and scope, and handle timeouts/outages. Never treat a network error reaching the introspection service as a valid token.

### 3.2. Example Adapter Mapping a Token to an Actor

The snippet below illustrates the boundary; `JwtLibrary` represents a concrete library imported and configured inside the adapter file. In a real project, use the exact API and types of your chosen package.

~~~ts
// adapters/security/jwt-actor-verifier.ts
import type { VerifiedActor } from "../../application/security/verified-actor";

type VerifiedClaims = Readonly<{
  subject: string;
  tenantId: string;
  permissions: readonly string[];
  expiresAtEpochSeconds: number;
  tokenUse: "access";
  authenticationMethod: "PASSWORD" | "MFA" | "SERVICE";
}>;

function extractBearerToken(
  header: string | undefined,
): string | null {
  if (!header || header.length > 17000) return null;
  const match = /^Bearer\s+([^\s]+)$/i.exec(header);
  return match?.[1] ?? null;
}

function isStringArray(value: unknown): value is string[] {
  return Array.isArray(value) &&
    value.every((item): item is string => typeof item === "string");
}

function mapRequiredClaims(
  claims: Record<string, unknown>,
): VerifiedClaims | null {
  const subject = claims.sub;
  const tenantId = claims.tenant_id;
  const permissions = claims.permissions;
  const expiresAt = claims.exp;
  const tokenUse = claims.token_use;
  const method = claims.auth_method;

  if (typeof subject !== "string" || !subject || subject.length > 200 ||
      typeof tenantId !== "string" || !tenantId || tenantId.length > 128 ||
      !isStringArray(permissions) ||
      permissions.length > 100 ||
      permissions.some((permission) => permission.length > 128) ||
      typeof expiresAt !== "number" || !Number.isFinite(expiresAt) ||
      tokenUse !== "access") {
    return null;
  }
  if (method !== "PASSWORD" && method !== "MFA" && method !== "SERVICE") {
    return null;
  }

  return {
    subject,
    tenantId,
    permissions: [...permissions],
    expiresAtEpochSeconds: expiresAt,
    tokenUse: "access",
    authenticationMethod: method,
  };
}

function toVerifiedActor(claims: VerifiedClaims): VerifiedActor {
  return Object.freeze({
    subjectId: claims.subject,
    tenantId: claims.tenantId,
    permissions: Object.freeze([...claims.permissions]),
    authenticationMethod: claims.authenticationMethod,
  });
}

interface JwtLibrary {
  verify(
    rawToken: string,
    options: {
      algorithms: readonly ["RS256"];
      issuer: string;
      audience: string;
      clockToleranceSeconds: number;
    },
  ): Promise<Record<string, unknown>>;
}

export type AuthenticationResult =
  | Readonly<{ ok: true; actor: VerifiedActor }>
  | Readonly<{
      ok: false;
      code: "MISSING_CREDENTIAL" | "INVALID_CREDENTIAL" | "VERIFIER_UNAVAILABLE";
    }>;

export class VerifierDependencyUnavailable extends Error {}

export class JwtActorVerifier {
  constructor(
    private readonly jwt: JwtLibrary,
    private readonly issuer: string,
    private readonly audience: string,
  ) {}

  async authenticate(
    authorizationHeader: string | undefined,
  ): Promise<AuthenticationResult> {
    const rawToken = extractBearerToken(authorizationHeader);
    if (!rawToken) {
      return { ok: false, code: "MISSING_CREDENTIAL" };
    }

    try {
      const claims = await this.jwt.verify(rawToken, {
        algorithms: ["RS256"],
        issuer: this.issuer,
        audience: this.audience,
        clockToleranceSeconds: 5,
      });
      const verified = mapRequiredClaims(claims);
      if (!verified) {
        return { ok: false, code: "INVALID_CREDENTIAL" };
      }
      return {
        ok: true,
        actor: toVerifiedActor(verified),
      };
    } catch (error) {
      if (error instanceof VerifierDependencyUnavailable) {
        return { ok: false, code: "VERIFIER_UNAVAILABLE" };
      }
      // Do not return signature/claim details to the caller.
      return { ok: false, code: "INVALID_CREDENTIAL" };
    }
  }
}
~~~

`extractBearerToken`, `mapRequiredClaims`, and `toVerifiedActor` are helpers belonging to the same adapter. `mapRequiredClaims` must check runtime types, length bounds, and pick only allowed claims; do not cast `claims as VerifiedClaims`. The adapter also must not log raw tokens or full claims.

The `RS256` configuration example only applies if the issuer and key infrastructure actually use that algorithm. Do not copy example allowlists into systems using different algorithms without verifying the issuer's contract. Key rotation should be supported via a key provider/JWKS cache, rather than hard-coding an immutable public key if the issuer plans key rotation.

The JWKS URI should come from trusted issuer configuration or a verified discovery document; do not fetch keys from arbitrary URLs embedded in a token header. Cache keys by `kid` with bounded capacity and controlled refresh so random requests cannot trigger continuous key fetches.

If the library reports an error because the JWKS/key provider is unreachable, the adapter wrapper should translate that network error into `VerifierDependencyUnavailable`. Signature/claim failures remain `INVALID_CREDENTIAL`; outages of the verification system are `VERIFIER_UNAVAILABLE` and map to 503.

### 3.3. Never Trust a Payload Just Because Decoding Succeeded

Wrong:

~~~ts
const claims = decodeJwt(token); // Only decodes, does not verify signature.
const actor = {
  subject: claims.sub,
  tenantId: claims.tenant_id,
};
return useCase.execute({ actor });
~~~

Decoding only reads the contents. A sender can forge the payload if signatures and associated conditions are not verified. Construct `VerifiedActor` only from a verified verifier result.

### 3.4. Safe Handling of Token Errors

- Missing, malformed, expired, wrong issuer/audience, or invalid signature token → authentication failure.
- Verifier/introspection service unreachable → dependency/system failure, typically returning a transient error; never turn it into "valid token".
- Required claim has wrong type or is missing → reject credential.
- Never reveal to the caller whether a token failed due to `exp`, `kid`, signature, or a specific claim; record technical details only in safe telemetry if needed.

## 4. Minimal Security Context for the Application

The application needs to know the caller and authorization context, not how the credential was signed.

~~~ts
// application/security/verified-actor.ts
export type VerifiedActor = Readonly<{
  subjectId: string;
  tenantId: string;
  permissions: readonly string[];
  authenticationMethod: "PASSWORD" | "MFA" | "SERVICE";
}>;

export type GetOrderInput = Readonly<{
  actor: VerifiedActor;
  orderId: string;
}>;
~~~

The context contains only data needed by the use case. Depending on the system, `sessionId`, `clientId`, `assuranceLevel`, or `issuedAt` can be added, provided their usage reason and trust lifetime are defined. Do not copy all JWT claims simply because they are available.

Take the tenant from a claim only if the issuer actually asserts that tenant. If users can select an active tenant via header/path, the adapter must verify membership/authorization for the selected tenant before building the actor context; never copy a client-sent value directly into `VerifiedActor.tenantId`.

### 4.1. Data That Must Never Enter Use Cases

- Raw access tokens, refresh tokens, API keys, cookies, or Authorization headers.
- Passwords, client secrets, private keys, or secret manager contents.
- JWT library token objects, `ClaimsPrincipal`, `HttpContext`, `SecurityContextHolder`, or framework principals.
- Entire request headers/cookies.
- Claims irrelevant to the use case.

A token is a credential for verification; `VerifiedActor` is a context curated by the adapter. The two data types have different lifecycles and access rules.

### 4.2. Security Context Is Not Global Mutable State

Do not store `currentUser`, `currentTenant`, or tokens in singletons, static fields, or shared services:

~~~ts
// Wrong: two requests can overwrite each other's actor.
class CurrentSecurityContext {
  currentActor?: VerifiedActor;
}
~~~

Pass context per invocation:

~~~ts
await getOrder.execute({
  actor: verifiedActorForThisRequest,
  orderId,
});
~~~

`Readonly` expresses immutability intent at compile time, but TypeScript `readonly` does not automatically protect against runtime mutation through aliases. Create copies/freeze objects in the adapter and place only controlled primitives/readonly collections into the context.

### 4.3. The `VerifiedActor` Type Is Not Cryptographic Proof

TypeScript uses structural typing; internal code can still construct an object with the same shape. Trust comes from the architecture: only the security adapter is wired from the public input boundary into the use case; internal endpoints are never exposed to unauthenticated callers; tests and reviews guard call paths. Branded types or private factories can reduce accidental construction at compile time, but they do not replace token verification and do not create a runtime security boundary.

## 5. Authorization Lives Within the Application Boundary

Middleware may authenticate the token, but the use case must still check permissions and resource scope. Do not rely solely on hiding UI buttons or route guards; callers can invoke the API directly, and the same use case can be invoked from messages or CLIs.

### 5.1. Policy Port Independent of Security Libraries

~~~ts
// application/orders/order-access-policy.ts
import type { VerifiedActor } from "../security/verified-actor";

export type OrderAccessFacts = Readonly<{
  tenantId: string;
  customerId: string;
  visibility: "PRIVATE" | "TENANT";
}>;

export interface OrderAccessPolicy {
  canRead(
    actor: VerifiedActor,
    order: OrderAccessFacts,
  ): Promise<boolean>;
}
~~~

The policy can be pure rules inside the application, or call a port to a permission service when decisions require external data. Do not import JWT packages or framework principals into this interface.

### 5.2. Use Case Checking Actor and Resource

~~~ts
// application/orders/get-order.ts
import type { VerifiedActor } from "../security/verified-actor";
import type { OrderAccessPolicy, OrderAccessFacts } from "./order-access-policy";

export interface OrderReader {
  findByIdInTenant(
    orderId: string,
    tenantId: string,
  ): Promise<OrderRecordForAccess | null>;
}

export type OrderDetails = Readonly<{
  id: string;
  total: string;
}>;

export type OrderRecordForAccess = Readonly<
  OrderAccessFacts & { details: OrderDetails }
>;

export type GetOrderResult =
  | Readonly<{ ok: true; order: OrderDetails }>
  | Readonly<{ ok: false; code: "NOT_FOUND" | "FORBIDDEN" }>;

export class GetOrder {
  constructor(
    private readonly orders: OrderReader,
    private readonly access: OrderAccessPolicy,
  ) {}

  async execute(input: {
    actor: VerifiedActor;
    orderId: string;
  }): Promise<GetOrderResult> {
    if (!input.actor.permissions.includes("orders:read")) {
      return { ok: false, code: "FORBIDDEN" };
    }

    const facts = await this.orders.findByIdInTenant(
      input.orderId,
      input.actor.tenantId,
    );
    if (!facts) return { ok: false, code: "NOT_FOUND" };

    if (!await this.access.canRead(input.actor, facts)) {
      return { ok: false, code: "FORBIDDEN" };
    }

    return { ok: true, order: facts.details };
  }
}
~~~

The crucial point is that `findByIdInTenant` receives the verified tenant. Tenant-scoped queries reduce cross-tenant access risks right at the persistence adapter. The policy then decides ownership/visibility. Depending on the API, non-existent resources and out-of-tenant resources can both return `NOT_FOUND` to avoid enumeration.

### 5.3. Token Scopes Do Not Replace Resource Authorization

An `orders:read` scope usually states that a client has the capability to call a group of APIs. It does not necessarily mean the caller may view **every** order. The use case needs to apply rules such as:

- Which tenant does the resource belong to?
- Is the actor the customer/owner of the order?
- Is the order shared within the tenant?
- Has the permission been revoked or changed?
- Does the action depend on business state?

Do not treat role/scope claims as the final verdict for every resource.

Permissions inside a token are a snapshot at issuance time and can go stale before the token expires. For sensitive operations or permissions needing fast revocation, the application should query a policy/permission port or use an appropriate token lifetime/revocation strategy; never assume claims always reflect current permissions.

## 6. Keeping Security Library Details in Adapters

Frameworks represent principals differently. Convert them at the adapter into the application contract.

| External Framework / Library | Types Not to Pass Into Use Cases | Type Received by Application |
| --- | --- | --- |
| Express + Passport | `Request`, `req.user`, strategy objects | `VerifiedActor` |
| ASP.NET Core | `ClaimsPrincipal`, `HttpContext`, `IIdentity` | `VerifiedActor` |
| Spring Security | `Authentication`, `SecurityContextHolder` | `VerifiedActor` |
| OAuth/OIDC SDK | token response, JWT claims object, SDK credential | `VerifiedActor` or minimal verification result |
| Message broker | message headers, broker principal | actor/service context after verifying producer |

### 6.1. Adapter Converting a Framework Principal

~~~ts
// adapters/http/passport-actor-mapper.ts
import type { VerifiedActor } from "../../application/security/verified-actor";

type PassportPrincipal = {
  id?: unknown;
  tenant?: unknown;
  permissions?: unknown;
  authMethod?: unknown;
};

export function toVerifiedActor(
  principal: PassportPrincipal,
): VerifiedActor | null {
  if (typeof principal.id !== "string" || !principal.id ||
      principal.id.length > 200 ||
      typeof principal.tenant !== "string" || !principal.tenant ||
      principal.tenant.length > 128 ||
      !Array.isArray(principal.permissions) ||
      principal.permissions.length > 100 ||
      !principal.permissions.every(
        (p) => typeof p === "string" && p.length <= 128,
      )) {
    return null;
  }

  const method = principal.authMethod;
  if (method !== "PASSWORD" && method !== "MFA" && method !== "SERVICE") {
    return null;
  }

  return Object.freeze({
    subjectId: principal.id,
    tenantId: principal.tenant,
    permissions: Object.freeze([...principal.permissions]),
    authenticationMethod: method,
  });
}
~~~

This mapper is only used after the Passport strategy has authenticated the request. Never take an arbitrary `principal` object from the body or headers and pass it to the mapper. For other frameworks, create a matching mapper in the outer adapter; the application contract stays stable.

### 6.2. Composition Root Wiring Adapters to Use Cases

~~~ts
const verifier = new JwtActorVerifier(
  jwtLibrary,
  config.auth.issuer,
  config.auth.audience,
);
const getOrder = new GetOrder(orderReader, orderAccessPolicy);

const httpController = new GetOrderController({
  verifier,
  useCase: getOrder,
});
~~~

The composition root knows the concrete verifier and controller. `GetOrder` knows only `VerifiedActor`, `OrderReader` (returning `OrderRecordForAccess`), and `OrderAccessPolicy`. Do not pass a DI container or service locator into the use case so it can resolve security services on its own.

## 7. Outbound Tokens and Credentials for External Services

A use case may need to submit an invoice to a partner or call a payment provider. Do not forward the user's access token by default to every API the use case calls.

### 7.1. Use Credentials Matching the Target Audience and Principal

- **Service-to-service:** the gateway uses workload identity, client credentials, or credentials supplied by a secret manager.
- **Delegated access / on-behalf-of:** use only when the business truly requires the partner to act under the user's authority; perform token exchange according to configured issuer/audience/scope.
- **Partner API keys:** store and rotate in a secret manager; never place in source code or DTOs.

A token whose audience is API A is not automatically valid for API B. Arbitrary token forwarding can escalate privileges, leak credentials, or cause the receiving service to misidentify the principal.

### 7.2. Gateway Acquires Credentials on Its Own

~~~ts
// application/billing/receipt-gateway.ts
export interface ReceiptGateway {
  submitReceipt(input: {
    orderId: string;
    totalMinorUnits: bigint;
    currency: string;
  }): Promise<void>;
}

// adapters/outbound/partner-receipt-gateway.ts
interface PartnerCredentialProvider {
  getAccessToken(): Promise<string>;
}

interface PartnerHttpClient {
  post(
    path: string,
    body: unknown,
    headers: Readonly<Record<string, string>>,
  ): Promise<void>;
}

export class PartnerReceiptGateway implements ReceiptGateway {
  constructor(
    private readonly credentials: PartnerCredentialProvider,
    private readonly http: PartnerHttpClient,
  ) {}

  async submitReceipt(input: {
    orderId: string;
    totalMinorUnits: bigint;
    currency: string;
  }): Promise<void> {
    const token = await this.credentials.getAccessToken();
    await this.http.post(
      "/receipts",
      {
        orderId: input.orderId,
        totalMinorUnits: input.totalMinorUnits.toString(),
        currency: input.currency,
      },
      { Authorization: "Bearer " + token },
    );
  }
}
~~~

The use case calls `ReceiptGateway` with business data; the gateway owns the HTTP client and partner token. If the token provider fails, the adapter returns a classified dependency error; the use case never reads secrets or refreshes tokens itself.

### 7.3. Safe Token Caching

If a credential provider caches access tokens to avoid fetching them repeatedly, the cache needs to:

- Key by issuer, client identity, audience, and scope; never reuse one token across all partners.
- Refresh safely ahead of `expiresAt` to avoid mid-request expiration.
- Coalesce concurrent refreshes (single-flight) so multiple requests do not fetch tokens simultaneously.
- Never cache past validity and handle revocation/rotation per contract.
- Never log tokens in logs, metrics, exceptions, cache keys, or tracing baggage.

A token cache is infrastructure state, not a domain service or application singleton holding credentials.

## 8. Secrets, Logs, and Sensitive Data

Access tokens, refresh tokens, client secrets, private keys, session cookies, and API keys are all credentials. Protect them throughout their lifecycle:

- Fetch secrets from a secret manager/workload identity; avoid hard-coding in repositories, images, committed configs, or shared test fixtures.
- Grant least privilege to processes and individual integrations; separate credentials by environment and service.
- Rotate/revoke upon exposure or end of lifecycle; support key rotation without full-system downtime.
- Never log Authorization headers, Cookies, raw tokens, secrets, or full JWT claims.
- Redact sensitive data in proxies, APMs, exception reporters, and HTTP client debug logging.
- Never place tokens in URLs/query strings; URLs easily leak into browser history, access logs, and referrers.
- Never place tokens in event payloads, queue messages, or audit records.

Audit logs should record **normalized events and identities** (such as actor ID, action, resource ID, outcome, and correlation ID) under a retention policy; never log credentials for "easier debugging".

### 8.1. Cookies and Bearer Tokens

If browsers use session cookies, configure `Secure`, `HttpOnly`, and `SameSite` appropriately and apply CSRF protections according to the threat model. If using bearer tokens in Authorization headers, protect tokens against XSS and unsafe storage. CORS does not replace authorization; hiding UI buttons also does not protect endpoints.

No single storage choice fits every application. Choose based on client type, threat model, OAuth/OIDC flow, and XSS/CSRF defenses.

## 9. Tenant, Service Identity, and Background Jobs

### 9.1. Tenant Must Come from the Verified Context

Never use `tenantId` from the request body to scope queries:

~~~ts
// Wrong: caller can tamper with tenantId.
await orders.findById(input.orderId, request.body.tenantId);
~~~

Use the tenant from the actor constructed by the adapter:

~~~ts
await orders.findByIdInTenant(
  input.orderId,
  input.actor.tenantId,
);
~~~

The database can add row-level security or composite keys/foreign keys. Even with RLS, the application must still pass the right tenant scope; RLS is an additional defense layer, not a reason to omit authorization.

### 9.2. Do Not Serialize User Access Tokens Into Jobs

A request schedules a job to run minutes later. Do not push a raw user token onto a queue for the worker to reuse:

- The token may expire before the job executes.
- Queues, retry logs, or dead-letter queues may retain credentials far longer than intended.
- The worker may have broader permissions or a different audience than the user.

Instead, the message stores `jobId`, resource ID, contract-validated tenant ID, correlation ID, and necessary actor/audit metadata. The worker verifies the producer/message against the broker's trust boundary, then uses a dedicated **service identity** and checks policies at execution time. If the business requires user authority at execution time, design delegated authorization/token exchange with clear expiry and revocation semantics; never implicitly reuse raw tokens.

## 10. Error Mapping at the Outer Boundary

The application returns neutral outcomes; the presenter/controller translates them to protocol responses:

| Outcome | Typical HTTP Status | Notes |
| --- | ---: | --- |
| Missing credential or invalid token | 401 | May return appropriate `WWW-Authenticate` header. |
| Valid actor lacking permission | 403 | Can return 404 when hiding resource existence. |
| Resource does not exist in tenant scope | 404 | Avoids confirming another tenant's resource. |
| Verifier/introspection service temporarily unavailable | 503 | `VERIFIER_UNAVAILABLE`; do not downgrade to anonymous or accept the token. |
| Unexpected internal error | 500 | Never return library details or stack traces. |

Do not return details to callers such as "signature key does not exist" or "issuer valid but audience wrong" if that helps probe configuration. Internal telemetry can classify errors, but must never record tokens or secrets.

## 11. Testing the Security Boundary and Use Cases

Never rely on a unit test with a mocked verifier to conclude that the JWT library verifies signatures properly. Test the adapter separately with the real library/configuration and test the use case with verified actors.

### 11.1. Security Adapter Tests

Test cases:

- Missing Authorization header or non-Bearer scheme.
- Malformed token, invalid signature, or expired token.
- Wrong issuer/audience.
- Algorithm outside the allowlist.
- Missing or wrongly typed `sub`, tenant, or permission claims.
- Token with `nbf` in the future.
- Key rotation: tokens signed with a new key are accepted after the key provider refreshes; old keys are handled per policy.
- Introspection timeout/outage never turns into authentication success.
- Responses/logs contain neither raw tokens nor full claims.

Integration tests must generate test tokens with test keys and verify them using the exact library/config deployed. Never use production tokens or production secrets in tests.

### 11.2. Application Authorization Tests

~~~ts
import { strict as assert } from "node:assert";
import { GetOrder } from "./get-order";
import type { VerifiedActor } from "../security/verified-actor";
import type { OrderAccessFacts } from "./order-access-policy";

let reads = 0;
const reader = {
  async findByIdInTenant(orderId: string, tenantId: string) {
    reads++;
    assert.equal(tenantId, "TENANT-A");
    return {
      tenantId,
      customerId: "CUSTOMER-A",
      visibility: "PRIVATE" as const,
      details: { id: orderId, total: "150000" },
    };
  },
};
const access = {
  async canRead(actor: VerifiedActor, order: OrderAccessFacts) {
    return actor.subjectId === order.customerId &&
      actor.tenantId === order.tenantId;
  },
};
const useCase = new GetOrder(reader, access);

const denied = await useCase.execute({
  actor: {
    subjectId: "CUSTOMER-B",
    tenantId: "TENANT-A",
    permissions: ["orders:read"],
    authenticationMethod: "MFA",
  },
  orderId: "ORDER-1",
});

assert.deepEqual(denied, { ok: false, code: "FORBIDDEN" });
assert.equal(reads, 1);

const allowed = await useCase.execute({
  actor: {
    subjectId: "CUSTOMER-A",
    tenantId: "TENANT-A",
    permissions: ["orders:read"],
    authenticationMethod: "MFA",
  },
  orderId: "ORDER-1",
});
assert.deepEqual(allowed, {
  ok: true,
  order: { id: "ORDER-1", total: "150000" },
});
assert.equal(reads, 2);
~~~

The test verifies that an authenticated actor who is not the owner is denied. Add tests for missing permission, different tenant, non-existent order, and policy allowance. There is no need to spin up a JWT library in use case tests; the actor is an input context already verified by the adapter.

### 11.3. Outbound Credential Tests

Use a fake `PartnerCredentialProvider` and HTTP client to verify:

- The gateway acquires the right credential for the integration.
- The Authorization header is attached to the partner request.
- The payload contains no raw user tokens or secrets.
- When the token provider fails, no request is sent.
- Token refresh/caching respects expiry, audience, and scope.
- Error logs on HTTP failures never log Authorization headers.

### 11.4. Architecture Tests

Verify dependency graphs/import rules:

- `domain/**` does not import `jsonwebtoken`, OAuth SDKs, `express`, ASP.NET/Spring types, or secret manager SDKs.
- `application/**` never accepts raw tokens, requests, cookies, or framework principals.
- Security adapters are allowed to import security libraries and depend on application contracts.
- Outbound gateways/credential providers belong to infrastructure.
- The composition root is where concrete implementations are wired.

An architecture test can use the project's dependency rules/linter or an import-checking script. What matters is verifying **dependency direction**, not just folder names.

## 12. Anti-Patterns and Review Checklist

| Anti-pattern | Risk | Fix |
| --- | --- | --- |
| Use case accepts raw JWT. | Application must know token formats, keys, and issuers. | Security adapter verifies and passes `VerifiedActor`. |
| Decode token and trust claims. | Payload has not had signature/audience verified. | Use a properly configured verifier. |
| Use case imports framework principal. | Business policy becomes coupled to framework. | Map at the adapter. |
| Store tokens in singletons/global security context. | Token/actor leaks across requests. | Credentials live only in adapters; actor passed per invocation. |
| Trust roles/scopes without checking resources. | Allows cross-tenant access or reading others' orders. | Authorize by actor + resource inside use cases. |
| Use tenant ID from request body. | Caller chooses their own data scope. | Take tenant from the verified actor. |
| Forward user token to every downstream service. | Wrong audience, excessive privilege, credential leakage. | Dedicated credentials or deliberate on-behalf-of flow. |
| Log Authorization headers. | Exposes bearer credentials. | Redact in app, proxy, and APM. |
| Put raw tokens into queues. | Token lingers and leaks into retry/dead-letter queues. | Service identity and minimal job context. |
| Treat introspection outage as valid token. | Fail-open when verification breaks. | Fail closed and return dependency failure. |

Checklist:

- [ ] Tokens are only read/processed in the security adapter.
- [ ] Verifier checks signature, issuer, audience, expiry, algorithm, and token purpose.
- [ ] Required claims are runtime-checked before mapping.
- [ ] Opaque token introspection has timeouts and safe outage handling.
- [ ] `VerifiedActor` contains only information the application needs.
- [ ] Raw tokens, secrets, cookies, and framework principals do not appear in domain/application contracts.
- [ ] Actor/tenant are passed explicitly per invocation, never stored in global mutable state.
- [ ] Authorization checks both permissions and resource/tenant scope.
- [ ] Repository queries are scoped by the verified tenant.
- [ ] Downstream gateways use credentials with the right audience and least privilege.
- [ ] User tokens are exchanged/forwarded only when a delegated access flow explicitly requires it.
- [ ] Tokens/secrets are redacted from logs, traces, exceptions, and URLs.
- [ ] Background jobs do not hold raw user tokens; workers verify messages and use appropriate service identities.
- [ ] Authentication failures, authorization denials, and dependency outages are classified separately.
- [ ] Unit/integration tests cover the verifier, authorization, credential provider, and import boundaries.

## Conclusion

In Clean Architecture, **tokens are credentials at the outer boundary; security context is verified data the application needs to make decisions**. The security adapter uses a JWT/OAuth/framework library to verify credentials and maps them to `VerifiedActor`. The use case receives the actor via the input boundary, checks permissions and resource scope, and invokes domain behavior. The domain neither decodes tokens nor depends on security frameworks.

When calling external services, gateways acquire credentials matching the integration's audience and principal on their own. Secrets and raw tokens do not enter entities, business DTOs, queues, or logs. Preserving this boundary allows swapping security libraries, frameworks, or authentication mechanisms without modifying business policies, while making authorization, tenant isolation, and credential lifecycles far easier to test.
