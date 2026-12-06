# Connecting Development Environments to Required Supporting Services

## Learning Objectives

After this lesson, you can:

1. Classify the **supporting services** an application needs for development and testing: databases, caches, queues/streams, object storage, identity systems, internal APIs, and observability.
2. Design **dependency and service binding contracts** per project type, specifying endpoints, credentials, permissions, schemas, versions, health, test data, and lifecycles.
3. Choose appropriately among **local containers**, **mocks/emulators**, **managed sandboxes**, **shared services**, and **ephemeral environments** based on fidelity, cost, and risk.
4. Connect applications running on a host, inside a Dev Container, or in a remote workspace to supporting services using proper address discovery, DNS, port forwarding, TLS, and network permissions.
5. Build an example using **Docker Compose, environment variables, and migrations/fixtures**, and design a self-service workflow to provision sandboxes and reclaim resources safely.
6. Operate connections with **readiness, retry/backoff, isolated data, observability, troubleshooting, guardrails, and Developer Experience KPIs** in an Internal Developer Platform (IDP).

## 1. Connecting Dependencies Is Essential to a Development Environment

Suppose a new developer is assigned to fix an ordering feature in **checkout-api**. The repository has source code, a standardized runtime, and a working build command. Yet when running integration tests, the app fails to reach PostgreSQL; creating an order cannot find Redis; publishing events lacks a message broker; logging in needs an identity provider. An environment with only a compiler and source code **is not enough for real development tasks**.

Common pain points:

- The README says `localhost:5432`, while the API runs inside a container where container `localhost` is not the host.
- A shared database has its schema reset by another team, unexpectedly breaking the developer's tests.
- Developers copy production connection strings into `.env` because no sandbox is available.
- The container starts before the database is ready, crashing the app at startup.
- An object storage mock fails to simulate critical policies or behaviors of the managed cloud service.
- A worker pushes a message to a queue without visibility into duplicate deliveries or dead-letter routing.
- A remote workspace has ample CPU/RAM yet is blocked from resolving DNS or reaching the test database's region.

Therefore, a **development environment** should be understood as **toolchain + source + versioned configuration + usable, verifiable dependencies**. A project does not necessarily need a full clone of production; it needs dependencies faithful enough for testing goals, fast to provision, protective of data, and cleanly deprovisioned.

This topic belongs to the **Development Environments** chapter of the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module. Under the module's framing, an Internal Developer Platform is an **internal product** enabling developers to create services, provision resources, and deploy along golden paths—combining the **service catalog, templates, self-service APIs, guardrails, platform operations, and Developer Experience metrics**. Dependency connectivity turns a "Create development environment" button into a workflow that **genuinely runs and passes tests** rather than merely spawning a container or VM.

## 2. Classifying Dependency Types and Required Fidelity

| Dependency Type | Examples | Dev Tasks Requiring It | Risks When Misconnected |
|---|---|---|---|
| **Relational database** | PostgreSQL, MySQL | Migrations, transactions, queries, data tests | Wrong schema, hitting shared/prod DB, data loss |
| **NoSQL or search** | Document DB, search index | Indexing, queries, mappings, consistency | Analyzer/index drift, stale data |
| **Cache / session** | Redis | TTLs, cache invalidation, rate limits, sessions | Key collisions, evictions, stale state |
| **Message queue / stream** | RabbitMQ, Kafka, cloud queues | Async jobs, retries, event consumers, ordering | Duplicate messages, shared topics/queues, unmonitored DLQs |
| **Object / file storage** | S3-compatible storage, blob stores | Uploads/downloads, pre-signed URLs, metadata | Object leaks, wrong ACLs, real data entering sandboxes |
| **Identity / authentication** | OIDC provider, test JWT issuer | Login, roles, token verification | Auth bypass, production tokens, broken redirect config |
| **Internal / partner APIs** | Pricing API, payment gateway sandbox | Contracts, error handling, circuit breakers | Calling live endpoints, unintended state changes |
| **Observability** | Collectors, logging/tracing backends | Debugging, traces, correlation checks | PII/secrets logged, cross-tenant telemetry mixing |
| **Feature / config service** | Feature flags, config registries | Flag-driven behavior, rollout testing | Wrong environment or defaults |
| **Provisioning / IAM** | Secret brokers, cloud sandbox resources | Accounts, test permissions | Quota exhaustion, orphaned resources, excessive privileges |

### 2.1. Classifying by Relationship to the Application

An API might **require PostgreSQL** for core endpoints, **require Redis** only when testing caching, and **require a payment gateway sandbox** only for end-to-end tests. Never force every developer to spin up every dependency just to edit a unit test.

Tier them by execution mode:

- **Required for boot:** without this dependency, the app cannot start in the declared mode.
- **Required for functional smoke:** without this dependency, a basic user flow cannot complete.
- **Required for integration tests:** needed for a defined integration suite.
- **Optional / local substitute:** replaceable by a mock or fake for fast coding loops.
- **External-only:** exists strictly in a managed sandbox due to cost, permissions, licensing, or data restrictions.

The contract must state **the dependency set per run mode** (`unit`, `local-dev`, `integration`, `e2e`) instead of lumping everything into one giant list.

### 2.2. Do Not Equate Component, Resource, and Instance

In a Backstage-style service catalog, a `Component` can declare a dependency on a logical `Resource`, such as `resource:default/orders-db`. However:

- A logical resource is not a password, hostname, or specific database instance.
- One Component can bind to local PostgreSQL, a per-user sandbox, or managed staging PostgreSQL via different **environment bindings**.
- One resource definition can back multiple provisioned instances with separate identities, TTLs, and quotas.
- Declaring a dependency neither creates an endpoint nor proves connectivity currently works.

**The service catalog describes dependencies and ownership; provisioning and discovery supply instances and bindings; the application consumes connection details.** Keep these boundaries clear when designing an IDP.

## 3. Connection Model: From Dependency Request to Usable Binding

~~~mermaid
flowchart LR
    Dev["Developer / Dev Container / Remote IDE"] --> Portal["IDP Portal / Template"]
    Portal --> Policy["Identity + Policy + Quota"]
    Policy --> Broker["Sandbox Provisioner / Binding API"]
    Broker --> DB["Database sandbox"]
    Broker --> Cache["Cache service"]
    Broker --> Queue["Queue / Stream namespace"]
    Broker --> Store["Object storage sandbox"]
    Broker --> Secret["Credential broker"]
    Broker --> Binding["Binding metadata + DNS + Lease"]
    Binding --> App["Application / Test runner"]
    App --> DB
    App --> Cache
    App --> Queue
    App --> Store
~~~

This diagram shows a **reference architecture**; not every environment requires a central broker. With local Compose, the "broker" may simply be scripts and container configs. With remote workspaces or managed services, the control plane truly must handle IAM, networking, TTLs, quotas, and audits.

### 3.1. Elements of a Service Binding

A **service binding** is the bundle of metadata and access capabilities enabling a dev/test workload to use the right supporting service instance. At minimum, include:

| Field | Conceptual Example | Meaning |
|---|---|---|
| **Consumer identity** | Workspace ID or workload identity | Who is requesting and using the service |
| **Dependency kind** | postgres, redis, queue, object-storage | Type of service needed |
| **Resource ID** | sandbox-db-273 | Provisioned and managed instance |
| **Scope** | user/team, project, dev environment | Prevents cross-tenant overlap |
| **Endpoint** | Host/port or internal service DNS | Routes to the exact instance |
| **Protocol / TLS** | PostgreSQL TLS, HTTPS, AMQPS if required | How secure connections are established |
| **Credential reference** | Secret lease / workload identity | Not a plaintext password stored in the catalog |
| **Schema / namespace** | database, schema, queue, bucket prefix | Isolates test data |
| **Version / capability** | PostgreSQL 16, required extensions | Matches the test contract |
| **Lifecycle** | READY, STALE, REVOKED, DELETING | Whether the binding is currently usable |
| **Lease / expiry** | Expiration timestamp or TTL policy | Drives revocation and cleanup |
| **Owner / provenance** | Team, operation ID, provisioning source | Auditing and incident support |

In many systems, endpoints and credentials must be **resolved dynamically**; never hardcode an IP or token in source code. A binding is more than a URL: it encompasses **identity, access rights, network reachability, status, lifecycle, and accountability**.

### 3.2. Distinguishing Endpoint, Secret, and Permission

- **Endpoint:** where to connect, safe to display to authorized developers.
- **Credential:** authentication material—short-lived password, token, or workload identity; never write to logs.
- **Authorization:** permissions to read/write data, queues, buckets, or roles; can differ even on the same endpoint.
- **Network access:** a valid network path from the dev environment to the endpoint; holding credentials does not guarantee reachability.
- **Service readiness:** the server actually accepts requests under the target protocol; never infer this just because a container started.

`connection refused` differs from `authentication failed`, `permission denied`, `certificate verify failed`, and `wrong schema`. IDP doctor tools and error messages must distinguish them so users fix the right layer.

## 4. Dependency Inventory by Project Type and Task

Before integrating, the platform team and service owner should build a **dependency inventory**.

### 4.1. Example: checkout-api

| Dependency | Required Mode | Local Form | Remote Form | Maintainer |
|---|---|---|---|---|
| PostgreSQL | Local API + integration | Compose DB + migrations | Per-workspace database sandbox | Service owner + DB platform |
| Redis | Cache-related tests | Compose Redis, dedicated namespace | TTL-governed cache namespace/sandbox | Service owner + platform |
| Message broker | Async integration | Local queue container or fake | Broker sandbox, per-user queues | Messaging platform |
| Pricing API | API contract/integration | Versioned stub/mock server | Sandbox endpoint or contract tests | Pricing API owner |
| Identity issuer | Auth tests | Fake OIDC/JWT issuer for unit tests | Isolated test IdP tenant/realm | Identity platform |
| Object storage | Upload tests | Local emulator/object store | Policy-governed dev bucket/prefix | Storage platform |
| Observability | Debug/local tracing | Local logs/collector if needed | Tenant-isolated dev collector with quota | SRE/observability |

**This table is a design example**, not a claim that checkout-api needs all of these in every project. A task to "fix pricing logic" may need only the Pricing API mock and unit tests; an order-migration task needs PostgreSQL and possibly the queue.

### 4.2. Spectrum of Fidelity Options

Organizations typically choose among:

1. **Pure fake/stub:** controlled responses and errors running in-process; fast, though easy to miss real behavior differences.
2. **Mock/contract server:** simulates HTTP/gRPC from a schema; tests consumer contracts without simulating full backend state.
3. **Emulator:** mimics a cloud-managed service's API at a supported level; may lack IAM policies, timeouts, or consistency behaviors.
4. **Local real engine:** real PostgreSQL/Redis/RabbitMQ running in a container with dev data.
5. **Ephemeral managed sandbox:** real managed engine provisioned temporarily with quotas, TTLs, and restricted permissions.
6. **Shared integration/staging:** multiple teams sharing an environment; closer to production in some ways, but harder to isolate.

No option suits all tests. **Unit tests** should be fast and network-free whenever possible; **integration/contract tests** need sufficiently faithful services; **E2E tests** require realistic topologies to verify cross-system flows.

### 4.3. Selection Criteria

| Criterion | Question |
|---|---|
| **Behavior fidelity** | Do tests require real transactions, ordering, TTLs, IAM, or failure semantics? |
| **Setup latency** | How fast is the environment ready for a developer to edit code? |
| **Isolation** | Can two developers run the same test suite without trampling each other's data? |
| **Cost** | What do engine licenses, compute, storage, and egress cost? |
| **Security** | Are datasets, secrets, regions, and networks permitted locally? |
| **Reliability** | Will a registry/sandbox/host outage block the entire team? |
| **Offline support** | Do developers need to test without network connectivity? |
| **Observability** | Can logs, metrics, and traces of the dependency be viewed per tenant? |
| **Lifecycle** | Who deletes resources once a workspace or PR expires? |

**A real managed service is not the default best choice for unit tests.** If spinning up a cloud database takes ten minutes just to run small tests, provide local fakes/ephemeral containers for the fast loop and reserve managed sandboxes for high-fidelity testing.

## 5. Addressing Rules: `localhost` Does Not Mean the Same Thing Everywhere

Wrong addresses are one of the most common pitfalls when moving from a host laptop to a Dev Container or remote workspace.

### 5.1. Four Typical Topologies

| Where the App Runs | Where the Database Runs | Address the App Should Use |
|---|---|---|
| Process on host laptop | PostgreSQL container publishing port to host loopback | `127.0.0.1:<host-port>` |
| App container on same Compose network | `postgres` service in Compose | `postgres:5432` via internal DNS |
| Remote workspace Pod/VM | Database sandbox in same network/region | Provisioner-issued internal DNS, with TLS and IAM as needed |
| Local host or Dev Container | Managed sandbox via private endpoint | Binding-issued DNS/port over permitted network connectivity |

These are **example topologies** to verify in your actual environment. `localhost` always resolves inside the process's own network namespace. It **does not automatically mean "the developer's laptop"** when the process executes inside a container or remote workspace.

### 5.2. DNS, Port Mapping, and Port Forwarding

- **Container-to-container** on the same Compose network: use the service name such as `postgres`; publishing ports to the host is usually unnecessary for app containers.
- **Host-to-container:** publish ports to `127.0.0.1` only when host access is needed, avoiding exposing databases on all interfaces.
- **Remote IDE port forwarding:** tunnels typically pass through a gateway or client; port URLs and access must be identity-bound and private by default.
- **Remote-to-managed sandbox:** use internal DNS and private networking in approved regions; never open public endpoints simply because networking feels inconvenient.
- **Kubernetes:** service DNS is namespace/cluster-scoped; laptops do not automatically resolve cluster-internal DNS names.

**Port forwarding is not authorization.** Forwarded API/DB ports still require viewer authorization, short-lived tokens, and traffic policies—especially around sensitive data.

### 5.3. Network Reachability Alone Does Not Mean the App Works

A successful TCP handshake only proves a socket opened on that port; it does not verify:

1. The service speaks the expected application protocol.
2. TLS certificates and hostname verification succeed.
3. Credentials are accepted.
4. The user/role has permissions on the target database, schema, or queue.
5. Required schemas, migrations, topics, or buckets exist.
6. Test data is accurate and dependencies are fresh/non-stale.

Therefore `doctor` should separate **DNS → TCP → TLS → AuthN → AuthZ → Capability → Data readiness** instead of showing one generic "Database reachable" check.

## 6. Local Development Example: PostgreSQL, Redis, and Message Broker

An API project template can use **Docker Compose** to supply integration-test services. The snippet below is a **development-only** example, not a production deployment.

### 6.1. Sample Compose File

~~~yaml
# compose.dev.yaml - local sandbox example
services:
  postgres:
    image: postgres:16.6
    environment:
      POSTGRES_DB: checkout_local
      POSTGRES_USER: checkout_dev
      POSTGRES_PASSWORD: local-example-only
    ports:
      - "127.0.0.1:55432:5432"
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U checkout_dev -d checkout_local"]
      interval: 5s
      timeout: 3s
      retries: 15
    volumes:
      - pg_dev_data:/var/lib/postgresql/data

  redis:
    image: redis:7.4
    ports:
      - "127.0.0.1:56379:6379"
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10

  broker:
    image: rabbitmq:3.13-management
    environment:
      RABBITMQ_DEFAULT_USER: checkout_dev
      RABBITMQ_DEFAULT_PASS: local-example-only
    ports:
      - "127.0.0.1:55672:5672"
      - "127.0.0.1:55673:15672"
    healthcheck:
      test: ["CMD", "rabbitmq-diagnostics", "-q", "ping"]
      interval: 5s
      timeout: 3s
      retries: 20

volumes:
  pg_dev_data:
~~~

**Verify** image tags, registry policies, CPU architectures, and security patches before adopting in real projects. `local-example-only` credentials apply strictly to **personal sandboxes on developer machines**, never staging, production, or shared environments. Never put real data or internal secrets into these containers.

The example publishes the broker management UI on local loopback for developer visibility; omit port `15672` if unnecessary. Redis here omits authentication and must therefore **run only inside an isolated local sandbox**, never exposed to a network; remote/shared environments require network policies and proper authentication.

### 6.2. Starting, Checking, and Stopping

~~~bash
# Run from the repository directory containing compose.dev.yaml
docker compose -f compose.dev.yaml up -d
docker compose -f compose.dev.yaml ps

# View diagnostic logs (verify no secrets appear)
docker compose -f compose.dev.yaml logs --tail=50 postgres

# When finished with the work session
docker compose -f compose.dev.yaml down
~~~

`down` leaves named volumes intact; `pg_dev_data` can retain schemas and data from earlier sessions. To test from a clean slate, provide a **development-only reset** command that clearly confirms what it deletes. Never casually pass volume-deletion flags to "fix an environment error" without checking whether valuable data resides in the volume.

### 6.3. Configuring an App Running Directly on the Laptop

A `.env.example` file can declare required variables and non-sensitive local defaults:

~~~dotenv
APP_PORT=3000
DATABASE_HOST=127.0.0.1
DATABASE_PORT=55432
DATABASE_NAME=checkout_local
DATABASE_USER=checkout_dev
DATABASE_PASSWORD=SET_LOCAL_ONLY
REDIS_HOST=127.0.0.1
REDIS_PORT=56379
BROKER_HOST=127.0.0.1
BROKER_PORT=55672
BROKER_USERNAME=checkout_dev
BROKER_PASSWORD=SET_LOCAL_ONLY
LOG_LEVEL=debug
~~~

These variables illustrate a **configuration contract**. The actual application must implement code to read, type-validate, and instantiate clients—Compose does not wire configs into arbitrary apps automatically. Never commit `.env` with real secrets. `.env.example` documents required keys and safe local defaults.

### 6.4. What If the App Runs Inside Another Container?

Inside the same Compose network, the app typically uses:

~~~text
DATABASE_HOST=postgres
DATABASE_PORT=5432
REDIS_HOST=redis
REDIS_PORT=6379
BROKER_HOST=broker
BROKER_PORT=5672
~~~

`127.0.0.1:55432` from the host example **does not point to the same destination** inside an app container. A Dev Container can reach Compose services by service name if attached to the appropriate network; if running outside that network, explicit networking/addressing is required.

Never copy `host.docker.internal` as a universal fix across all OSes, Docker engines, or remote workspaces. Its behavior varies by platform and must be checked against published deployment paths.

### 6.5. Compose Healthchecks and Their Limits

`pg_isready` confirms the PostgreSQL server accepts connections; it **does not guarantee migrations have run or the app account holds proper query permissions**. Redis `PING` checks neither TTLs/key prefixes nor namespace policies. Broker `ping` does not prove exchanges, bindings, and consumers are declared.

To declare the project READY, add **application-level checks**: authenticate with actual sandbox credentials, verify migration versions, execute harmless queries, verify required queues/buckets, and validate test fixtures.

## 7. Connecting Applications Through Configuration and Contract Validation

An application needs a **clear configuration layer** instead of scattering hostname concatenation and secret reads across modules. TypeScript pseudocode example:

~~~typescript
// Illustrative: configuration layer validated before initializing clients.
// Not a standalone runnable app without packages/frameworks.
type DevBindingConfig = {
  dbHost: string;
  dbPort: number;
  dbName: string;
  dbUser: string;
  dbPassword: string;
  redisHost: string;
  redisPort: number;
  brokerHost: string;
  brokerPort: number;
};

function requiredEnv(name: string): string {
  const value = process.env[name];
  if (!value) throw new Error("Missing required configuration: " + name);
  return value;
}

function parsePort(name: string): number {
  const value = Number(requiredEnv(name));
  if (!Number.isInteger(value) || value < 1 || value > 65535) {
    throw new Error("Invalid port configuration: " + name);
  }
  return value;
}

function loadConfig(): DevBindingConfig {
  return {
    dbHost: requiredEnv("DATABASE_HOST"),
    dbPort: parsePort("DATABASE_PORT"),
    dbName: requiredEnv("DATABASE_NAME"),
    dbUser: requiredEnv("DATABASE_USER"),
    dbPassword: requiredEnv("DATABASE_PASSWORD"),
    redisHost: requiredEnv("REDIS_HOST"),
    redisPort: parsePort("REDIS_PORT"),
    brokerHost: requiredEnv("BROKER_HOST"),
    brokerPort: parsePort("BROKER_PORT")
  };
}
~~~

Key practices:

- Fail fast naming **missing or invalid variable names**, never logging secret values.
- Separate local, remote, and CI configs via **injected bindings**; never hardcode environments in application code.
- Configure client libraries with proper **timeouts, connection pooling, TLS, retries**, and graceful shutdown cleanup.
- Never format secrets into URLs and log the full URL in logs or exceptions.
- In production deployments, use production workload identities and policies rather than reusing local-only variables.

### 7.1. Treat Connection Strings as Sensitive Data

A `DATABASE_URL` often embeds username and password directly in the string, risking leakage whenever exceptions log it. Diagnostic output should print **authorized hostnames, database/schema names, protocols, connection status, and error codes** after redacting credentials—never raw secret-bearing URLs.

When TLS is enabled, verify certificate chains and hostnames per policy. Never work around TLS errors by disabling certificate verification by default, especially for cloud sandboxes or remote workspaces.

### 7.2. One Environment Contract Across Multiple Topologies

| What the App Needs | Local Host | App in Compose | Remote Workspace |
|---|---|---|---|
| Database endpoint | `127.0.0.1:55432` | `postgres:5432` | Binding-issued internal DNS |
| Queue endpoint | `127.0.0.1:55672` | `broker:5672` | Specific sandbox queue/namespace |
| Credentials | Local-only | Local-only | Short-lived credentials from broker |
| TLS | Optional in isolated local sandbox | Per test topology | Per remote/managed service policy |
| Data ownership | Local developer | Compose project volume | Workspace/team sandbox ID |
| Cleanup | Confirmed local script | Compose/volume policy | Self-service operation / TTL |

Endpoint examples apply **only to the earlier illustrative configuration**; never assume them present in arbitrary systems. Real contracts come from profiles and provisioning responses.

## 8. Provisioning Dependencies via Self-Service API Instead of Manual Handoffs

When dependencies cannot run locally or require managed engines with separate access control, the IDP can provide a **sandbox provisioning service**.

### 8.1. Proposed Journey

1. The developer opens a Component in the service catalog or scaffolds a project from a template.
2. The IDP reads **dependency requirements**, project type, owner, profile, and data classification.
3. The developer selects `postgres-dev`, `queue-dev`, or `object-storage-dev`, along with scope (per-user/per-workspace/team), duration, and resource class.
4. The backend validates **identity, permissions, policies, quotas, and region**; it never blindly trusts client metadata.
5. The provisioning workflow creates resources via IaC/operators/provider APIs and assigns a scoped principal/role.
6. Network policies and DNS/bindings are created; the secret broker issues time-bound credentials or configures workload identity.
7. The workflow verifies connectivity, authentication, schema/permissions, and returns READY along with authorized binding metadata.
8. The developer runs setup/migrations/fixtures and tests; resources carry clear TTLs, auditing, cost attribution, and cleanup.

A "Create database" button in the portal must never grant broad production permissions. Resource provisioning and authorization belong in a **policy-enforcing backend**, not the browser or catalog metadata.

### 8.2. Illustrative HTTP API for Sandbox Requests

This is a **hypothetical organization-designed API**, not a standard endpoint of Backstage or a cloud provider:

~~~http
POST /platform/v1/development-bindings
Authorization: Bearer <short-lived-user-token>
Idempotency-Key: create-checkout-postgres-dev-unique
Content-Type: application/json

{
  "consumer": {
    "catalogRef": "component:default/checkout-api",
    "workspaceId": "workspace-174"
  },
  "dependency": {
    "kind": "postgresql",
    "profile": "postgres-dev-small",
    "majorVersionPolicy": "organization-approved"
  },
  "scope": "per-workspace",
  "region": "approved-dev-region-a",
  "requestedTtlHours": 24,
  "purpose": "integration-testing"
}
~~~

**A `202 Accepted` response** only confirms the request was accepted—not that the database is ready:

~~~json
{
  "operationId": "sandbox-op-402",
  "bindingId": "binding-checkout-postgres-174",
  "state": "PROVISIONING",
  "statusUrl": "/platform/v1/development-bindings/binding-checkout-postgres-174"
}
~~~

The backend must pair `Idempotency-Key` with caller identity and parameters to handle retries safely without creating duplicate resources during network glitches. Maintain **operation IDs, checkpoints, step outcomes, and reconciliation**; record SUCCESS only after the binding satisfies published acceptance checks.

### 8.3. Binding Model When Ready

~~~json
{
  "bindingId": "binding-checkout-postgres-174",
  "consumerRef": "component:default/checkout-api",
  "workspaceId": "workspace-174",
  "resourceId": "sandbox-db-273",
  "kind": "postgresql",
  "state": "READY",
  "network": {
    "endpoint": "checkout-db.dev.internal.example",
    "port": 5432,
    "tlsRequired": true
  },
  "dataScope": {
    "databaseName": "checkout_ws174",
    "tenant": "workspace-174"
  },
  "credential": {
    "delivery": "workload-identity-or-secret-broker",
    "secretRef": "secret-broker-reference-only"
  },
  "expiresAt": "2026-12-02T08:00:00Z",
  "lastValidatedAt": "2026-12-01T08:03:00Z",
  "source": "platform-dev-sandbox-provisioner"
}
~~~

This is an **illustrative JSON contract**; `secretRef` is a symbolic reference only, not an active secret. Returned data must be filtered by caller permissions. `READY` carries a freshness bound: if connectors can no longer verify the endpoint, the portal must display stale/unknown rather than claiming live health.

### 8.4. Precision Around Permissions

- `catalogRef` states which logical service needs the dependency; **it does not grant access**.
- `workspaceId` identifies the consumer and lifecycle; it does not prove user access to the resource.
- `resourceId` is for tracking/governance, distinct from a hostname that may change.
- `secretRef` points to an ACL-protected credential delivery mechanism rather than carrying plaintext secrets in the catalog.
- `expiresAt` marks lease expiration or renewal decision time; it does not imply immediate data deletion if legal holds or retention rules apply.
- `state: READY` may only reflect provisioning/binding, while **application schema readiness** requires separate migrations or checks.

## 9. Data and Resource Isolation Models

A common mistake is sharing **one database, one bucket, and one queue** across all developers without data boundaries.

| Model | Benefits | Limitations | Best Fit When |
|---|---|---|---|
| **Per-developer instance** | Clear isolation, easy resets | Cost, instance sprawl, startup time | Small DBs, schema-modifying tests |
| **Per-workspace instance** | Lifecycle tied to workspace, ID-based cleanup | Tied to workspace lifespan; data needs separate retention if kept | Remote development |
| **Shared engine, per-user database/schema** | Compute efficiency, logical separation | IAM, quotas, backups, noisy neighbors | Shared managed DB engines where tests do not alter engine-level state |
| **Shared broker, per-user queue/vhost/topic prefix** | Resource efficiency | Incomplete capacity/metadata isolation | Messaging sandboxes with explicit policies |
| **Shared object store, per-tenant bucket/prefix** | Easy governance and auditing | Prefix/bucket policies easy to misconfigure | Synthetic data with dedicated IAM |
| **Fully shared staging resource** | Useful for multi-service integration checks | Data pollution, instability, contention | Scheduled or tenant-isolated E2E runs |

Never treat **schema names or prefixes** as sufficient security boundaries if a database user or object-storage IAM role can access all data. Isolation must evaluate **real permissions, networking, quotas, and engine behavior**.

### 9.1. Avoiding Cache and Queue Collisions

In a shared cache, using bare keys like `session:123` lets two developers or environments overwrite each other. Scope keys with structured prefixes:

~~~text
dev:workspace-174:checkout-api:session:123
dev:workspace-175:checkout-api:session:123
~~~

However, key prefixes are an **organizational convention**, not an independent security boundary. Enforce TLS/auth, ACLs, and quotas. For queues, use provisioned names/vhosts/topics with explicit lifecycles so one developer's consumer never consumes another's messages.

### 9.2. Managed Sandboxes and Data Governance

- Use **synthetic fixtures** or authorized datasets; never copy real customer data into workspaces.
- Document sandbox retention and snapshot/backup policies; a test database may hold debugging data worth preserving, though not every instance is backed up.
- For data residency, provision resources inside approved regions and verify replicas, backups, and egress.
- When deleting, reconcile volumes, secrets, IAM roles, buckets, queues, and network endpoints by resource ID; never delete by ambiguous name prefixes.
- When a database must outlive a workspace, decouple database **ownership/TTL** from the workspace and clearly state the consequences of retaining data.

## 10. Migrations, Fixtures, and Preparing Test State

**A Healthy database container does not prove checkout-api is ready**: schemas may be stale, migrations unapplied, roles under-privileged, or fixtures missing.

### 10.1. A Verifiable Initialization Sequence

~~~text
1. Verify binding/resource ID and network access
2. Wait for database protocol readiness
3. Verify credentials and minimum permissions
4. Check current schema/version
5. Apply versioned migrations with history and locking
6. Create/seed versioned synthetic fixtures
7. Initialize test cache keys/topics/exchanges/buckets if needed
8. Run application-level smoke tests
9. Report READY for integration testing only now
~~~

Steps must have **explicit commands and owners**, such as `dev db migrate`, `dev fixtures seed`, and `dev doctor`. These are suggested IDP CLIs, not built-in commands of Docker Compose or every project.

### 10.2. Schema Drift and Stale State from Earlier Runs

Two environments on the same PostgreSQL version still diverge in schema if one lacks a migration or holds leftover state. Control this via:

- Version-controlled migrations with a migration history table and version checks.
- Tests starting from an empty database or isolated recreated schema per policy.
- Fixtures with deterministic identifiers, independent of real data or unseeded randomness.
- A **dev-only scoped** reset command clearly stating what it deletes and requiring confirmation when state is lost.
- CI creating fresh databases or isolated test namespaces and cleaning up afterward.
- Warnings when database versions or extensions are incompatible with the app.

**Never run production migrations from a local setup command.** If developers test migrations against managed sandboxes, use dedicated principals and verified database IDs; shared environments must route schema changes through controlled workflows.

### 10.3. Fixtures and Consistency

A good fixture set should:

1. Have a clear source version, synthetic dataset, and testing purpose.
2. Contain zero PII or secrets.
3. Produce the exact same logical state from an empty database at the same revision.
4. Seed idempotently or reset cleanly under controlled workflows.
5. Include edge cases required by tests: expired records, failed transactions, missing keys, retries.
6. Avoid baking in wall-clock time or unseeded randomness for key assertions; inject clocks or log seeds when needed.

Pseudocode example:

~~~text
Given: sandbox-db-273 is provisioned and empty
When:
  apply migration set checkout@commit-abc123
  seed fixture version checkout-fixture-v4
  run checkout integration tests
Then:
  schema_version is valid
  test orders have fixed IDs and expected states
  real payment API is never called
  cleanup affects sandbox-db-273 only
~~~

## 11. Retries, Readiness, and Dependency Failure Behavior

### 11.1. Failures Originate at Multiple Layers

A failed connection chain may stem from:

| Layer | Signal | How to Check |
|---|---|---|
| **DNS** | Hostname cannot resolve | Verify app network scope and DNS |
| **Routing/firewall** | Timeout or no route | Network policies, private networks, VPN |
| **Port/process** | Connection refused | Correct port, process/healthcheck |
| **TLS** | Certificate/hostname verification failed | CA chain, server name, TLS policy |
| **Authentication** | Credentials invalid/expired | Secret broker, principal, rotation |
| **Authorization** | Permission denied | DB role, queue ACL, bucket IAM |
| **Schema/capability** | Missing table/topic/bucket | Migrations, initializers, environment |
| **Data/business behavior** | Bad query, message format mismatch | Fixtures, contract tests, logs/traces |
| **Resource pressure** | Rate limited / too many connections | Pool limits, quotas, capacity |

Each failure needs a **different fix**. "Disable TLS to test," "borrow a production admin token," or "make the DB public" are never valid fixes for a securely designed sandbox.

### 11.2. Startup Ordering Is Not Enough

Attributes like Compose `depends_on` coordinate startup order, especially with health conditions, yet **they do not guarantee dependencies stay healthy throughout testing**. Databases can restart, brokers can drop connections, and credentials can expire.

Applications should implement:

- **Connection timeouts** and clear error messages.
- **Bounded retries** for transient errors using backoff + jitter.
- **No blind retries** on validation/authorization failures or non-idempotent side-effecting operations.
- **Circuit breakers/bulkheads** on external calls where architecturally appropriate.
- **Health/readiness checks** distinguishing "app alive" from "app able to serve a defined task."
- **Graceful shutdown** to close pools, flush in-flight tasks, and prevent corrupting test data.

### 11.3. Backoff Retry Pseudocode

~~~python
import random
import time

def connect_with_retry(connect_once, max_attempts=5):
    for attempt in range(1, max_attempts + 1):
        try:
            return connect_once()
        except TransientConnectionError:
            if attempt == max_attempts:
                raise
            # Illustrative timings; tune per profile/test.
            backoff = min(2 ** (attempt - 1), 8)
            jitter = random.uniform(0, 0.25)
            time.sleep(backoff + jitter)
~~~

This pseudocode assumes `TransientConnectionError` and `connect_once` are supplied by the application—**it is not standalone runnable code**. Classify transient failures explicitly; never retry permission errors, bad schemas, or unsafe queries. For deadline-bound tests, cap total wait time so CI pipelines do not hang.

### 11.4. Environment Readiness and Liveness

- **Liveness:** whether the process is still running; avoid coupling tightly to external services to prevent crash-loops during transient DB outages.
- **Readiness:** whether the app can serve target requests/tests; may require connectivity to mandatory dependencies.
- **Dependency readiness:** DB/broker/cache accepts target operations.
- **Environment readiness:** source, toolchain, dependencies, network, credentials, schemas, and fixtures are sufficient to complete the promised development workflow.

An environment showing `postgres: healthy` alongside `migration missing` still cannot report **integration-ready**.

## 12. Queues, Streams, and Object Storage Must Be Tested with True Semantics

### 12.1. Message Brokers Are More Than Host and Port

Key properties when testing consumers:

- Exchange/topic/queue names, vhosts/namespaces, and publish/consume permissions.
- Delivery semantics: at-most-once, at-least-once, or provider-defined guarantees.
- Consumer groups and partitions/ordering when using streams.
- Acks, retries, visibility timeouts, dead-letter queues, and poison messages.
- Message schemas/versions, correlation IDs, TTLs, and retention.
- Testing **idempotent consumers** against duplicate deliveries; never send real emails or payments.

In many systems, **publishing a message to the broker does not mean the consumer processed it successfully**. Developers need logs/metrics or a test harness to observe end-to-end message handling.

### 12.2. Example Workspace-Scoped Queue Naming

~~~text
Environment: dev
Workspace ID: workspace-174
Component: checkout-api

Queue name: dev.workspace-174.checkout-events
DLQ name:   dev.workspace-174.checkout-events.dlq
~~~

This is an **illustrative convention**; brokers have varying character/length limits and namespace models. Queue provisioners must track resource IDs and permissions rather than relying on naming conventions as the sole security control.

### 12.3. Local vs. Managed Object Storage

Upload tests can often use an object-store emulator or fake. However, these behaviors may differ from real managed systems:

- IAM/bucket/prefix policies and encryption.
- Pre-signed URLs, CORS, expiration, and clock skew.
- Multipart uploads, versioning, and lifecycle/retention rules.
- Event notifications, replication, and regional consistency.
- Error codes, throttling, and quotas.

Test **object-handling logic** locally, then run **contract/integration tests** against a managed sandbox with real engines and permissions. Never test against production buckets without explicit authorization and strict safeguards.

### 12.4. Using API Mocks Without Creating False Confidence

For payment/pricing APIs:

1. Derive contracts from OpenAPI/AsyncAPI/protobuf or managed schemas.
2. Mock critical error paths alongside happy paths: timeouts, 4xx/5xx, retries, idempotency.
3. Run consumer contract tests and verify provider compatibility.
4. In sandboxes, use test-environment credentials to verify real behavior per policy.
5. Never trigger live transactions or real customer notifications from local/remote workspaces.

A mock returning `200 OK` to every request can convince a developer an integration works even after the real contract broke.

## 13. Connecting Identity Providers and Safe Auth Configuration

Auth is a special dependency: **misconfiguration can let tests pass while leaving production insecure**.

### 13.1. Three Testing Modes

| Mode | Form | What It Verifies |
|---|---|---|
| **Unit auth tests** | Fake principal/JWT verifier or isolated dependency injection | In-process authorization logic without network |
| **Integration auth** | Test OIDC issuer/realm with JWKS and defined claims | Token validation, issuer/audience, role mapping |
| **E2E sandbox** | Test IdP tenant with synthetic users/groups | Redirect/login flows, sessions, SSO policies in test scope |

Never use "disable auth in dev" as the sole path, as it skips audience, scope, expiration, and role-mapping checks. Mock auth may serve unit tests, while networked execution environments should test **fail-closed** enforcement per policy.

### 13.2. Configurable Fields

~~~yaml
# Illustrative OIDC test configuration only, not a standard schema.
authTestProfile:
  mode: test-issuer
  expectedIssuer: https://auth-test.example.org/realms/checkout
  expectedAudience: checkout-api-dev
  requiredScopes:
    - checkout:read
    - checkout:write
  tokenValidation:
    verifySignature: true
    verifyExpiry: true
    verifyAudience: true
  principals:
    - fixtureUser: buyer-example
      permissions: [checkout:read]
    - fixtureUser: checkout-developer
      permissions: [checkout:read, checkout:write]
~~~

This **does not work out of the box across every OIDC library**. Integrate a real test issuer/JWKS and test claims and permissions. No tokens or secrets are stored in this YAML. From remote workspaces, allow access to the test issuer only over authorized networks and tenant ACLs.

### 13.3. Separating Three Permission Groups

- **Developer permissions:** create workspaces, read repos, provision sandboxes.
- **In-workspace app permissions:** query sandbox databases/queues or call sandbox APIs under an app principal.
- **Production permissions:** independent, enforced by CI/CD/GitOps/IAM policies; never implicitly granted just because a developer works on the source code.

This same separation applies to Git, registries, observability, and feature-flag services.

## 14. Observability Shows Developers Which Dependency Is Failing

Developers should not have to stare at application logs alone to guess whether the database, queue, or an API failed. **Development dependencies** also need basic observability without replicating full production telemetry stacks.

### 14.1. Signals per Dependency

| Signal | Examples | Question Answered |
|---|---|---|
| **Connectivity** | DNS lookup, TCP connect, TLS handshake | Is the endpoint reachable? |
| **Authentication/authorization** | Connection/query outcome with dev principal | Do credentials and permissions work? |
| **Readiness** | DB query, queue declare, object HEAD/LIST per permissions | Is the service ready for the test? |
| **Latency/errors** | Query duration, timeouts, retries, HTTP statuses | Is the dependency slow or the app mishandling calls? |
| **Resource pressure** | Connection pools, memory, quotas, disk | Is a sandbox limit causing bottlenecks? |
| **Lifecycle** | Lease expiry, restarts, pending deletion | Is the resource still alive and valid? |
| **Data version** | Schema revision, fixture version, topic schema | Is test data aligned? |
| **Trace correlation** | Trace ID, authorized service/workspace ID | Which components handled the request? |

When displaying logs/traces, apply **redaction and data classification**. Tokens, database passwords, signed URLs, PII, and sensitive request bodies must not be logged solely for debugging.

### 14.2. Correlation Conventions

For a request inside `workspace-174`, attach safe metadata to telemetry:

~~~text
environment       = dev
component_ref     = component:default/checkout-api
workspace_id      = workspace-174
sandbox_binding   = binding-checkout-postgres-174
trace_id          = <generated-trace-id>
schema_revision   = checkout-migration-014
~~~

Never use raw access tokens or personal emails as correlation keys. Access to these fields must be governed, with cardinality and retention controlled; `workspace_id` often suffices for authorized tracing without logging developer names.

### 14.3. Narrow Health Definitions

A portal view might display:

| Dependency | Connectivity | Capability Check | Freshness | Action |
|---|---|---|---|---|
| PostgreSQL sandbox | PASS | Schema needs migration | 2 mins ago | Run dev migration |
| Local Redis | PASS | Cache PING succeeded | 30 secs ago | View Redis logs |
| Broker sandbox | PASS | Consumer queue missing | 1 min ago | Initialize broker topology |
| Pricing API mock | PASS | Stale contract version | 5 mins ago | Update mock contract |
| OIDC test issuer | UNKNOWN | Unable to validate JWT | Stale data | Check IdP/gateway |

**Values above are illustrative only**, not live runtime status. A timestamped PASS does not guarantee continued health; an uncheckable connector must display **Unknown/Stale** rather than guessing healthy or unhealthy without evidence.

## 15. Connecting Across Local, Dev Container, Remote Workspace, and CI

### 15.1. One Application, Multiple Network Environments

A project must distinguish:

| Execution Mode | Dependency Provisioning | Connection Method | Cleanup Owner |
|---|---|---|---|
| **Local host** | Compose or emulators | Host loopback or sandbox DNS | Developer + local scripts |
| **Local Dev Container** | Same-network Compose or sandbox | Service DNS, network routing, dev credentials | Dev Container/Compose scripts |
| **Remote workspace** | Sandbox provisioner, managed engines, or sidecars | Private network/DNS, workspace identity | Workspace platform + resource owner |
| **CI unit test** | In-process mocks/fakes | In-process, no external services | Test runner |
| **CI integration test** | Ephemeral DB/queue/containers | Isolated CI network, test-scoped secrets | Final CI job / garbage collector |
| **PR preview** | Ephemeral PR-scoped services | Authenticated endpoint with TTL | Preview environment controller |
| **Shared staging** | Workflow-managed services | Staging IAM/network and service discovery | SRE/platform owner |

**Never reuse production accounts in CI or local just because the source code is identical.** Environment parity focuses on behavior, versions, and contracts, while permissions and data stay isolated by environment.

### 15.2. Local Dependencies Are Not Automatically Reachable from Remote

PostgreSQL running at `127.0.0.1:55432` on a laptop **does not exist** at that address inside a remote workspace. To debug equivalent state:

- Export authorized synthetic data or regenerate matching fixtures in a remote sandbox.
- Use the provisioning API to create a database in a policy-compliant region.
- Never expose a local database to the public Internet through unmanaged tunnels.
- If the organization supports managed tunnels, verify identity, TLS, scope, expiration, and permitted data transfers.

Conversely, a sandbox exposing only private DNS inside a remote cluster may be unreachable from laptops. The IDP must publish **supported topologies** instead of promising every binding works from everywhere.

### 15.3. CI Must Not Depend on Personal Sandbox Data

A reliable pipeline should:

1. Use defined source revisions, toolchains/profiles, and dependency locks.
2. Create dependency resources **isolated per job or test run** whenever possible.
3. Run migrations/fixtures and test suites from deterministic states.
4. Scope network access and credentials strictly to the test run.
5. Clean up resources on both success and failure, backed by reconciliation for incomplete cleanups.
6. Retain necessary test artifacts with appropriate TTLs and ACLs—never store secrets or stale test data needlessly.

If CI must share an integration service, enforce tenant/namespace isolation and collision checks; never depend on another developer's data for green tests.

## 16. Sandbox Lifecycle, TTLs, Quotas, and Deletion Handling

A fast-provisioned sandbox creates **resource debt** without owners, expiration limits, and cleanup.

### 16.1. Proposed Lifecycle Model

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Validating
    Validating --> Rejected: Missing permissions/policy/quota
    Validating --> Provisioning: Eligible
    Provisioning --> Configuring: Instance provisioned
    Configuring --> Verifying: Network/credentials/binding
    Verifying --> Ready: Capability checks pass
    Verifying --> NeedsAction: Missing schema/fixtures
    NeedsAction --> Verifying: Developer or workflow fixes
    Ready --> Expiring: Lease nearing expiry
    Expiring --> Ready: Renewed per policy
    Ready --> Deleting: Expired or revocation requested
    Expiring --> Deleting: Not renewed
    Deleting --> Deleted: Cleanup verified
    Provisioning --> Failed: Infrastructure error
    Failed --> Provisioning: Controlled retry
    Deleted --> [*]
    Rejected --> [*]
~~~

This is a **reference IDP state machine**, not a built-in enum of Backstage, Docker Compose, or cloud providers. States like `WAITING_FOR_CAPACITY`, `DEGRADED`, `AUTH_FAILED`, `DELETE_FAILED`, and `RETAINED_BY_POLICY` may be needed depending on the system.

### 16.2. Meaningful States

- **PROVISIONING:** request approved, though the instance or binding is not yet usable.
- **CONFIGURING:** setting up networking, permissions, schemas, or credentials.
- **READY:** passes **defined capability checks**; an application-ready tier may exist separately.
- **NEEDS_ACTION:** user-fixable issues like pending migrations or exhausted quotas.
- **DEGRADED/STALE:** source lost connectivity or state data is stale.
- **EXPIRING:** lease nearing end; renewal or permitted data migration available.
- **DELETING:** cleanup underway; deletion not yet declared complete.
- **DELETED:** resource reclaimed per policy and valid retention recorded.

Never return `READY` immediately when a cloud API reports "resource created" before DNS, permissions, and schemas are verified. Likewise, never report `DELETED` while volumes, network policies, or credentials remain unhandled.

### 16.3. Sandbox TTLs and Workspace Lifecycles Do Not Always Match

A database sandbox might need to survive multiple workspace rebuilds, whereas a CI test database lives for just a few minutes. Define:

- **Binding scope:** per-job, per-workspace, per-user, per-team, or per-project.
- **Lease:** hours/days, who may renew, maximum limits.
- **Retention:** data kept by policy versus regenerable caches or fixtures.
- **Deletion authority:** who may revoke and whether confirmation is required.
- **Cost and quota:** how active and idle usage are accounted for.
- **Owner linkage:** when a workspace is deleted, which resources persist versus get cleaned up.

**Deleting a workspace does not automatically delete its database** unless the lifecycle contract specifies it. **Removing a catalog binding does not necessarily deprovision the instance**; actual teardown belongs to the authoritative provisioning system.

### 16.4. Cleanup and Reconciliation

A safe cleanup runbook:

1. Resolve binding ID → resource ID → external provider ID → owner/scope.
2. Check TTL, lease, retention, and any legal hold or data-preservation requirements.
3. Verify no other workspace or CI job is authorized to use the resource.
4. Revoke credentials and network access per plan.
5. Delete or retain data per policy with auditing.
6. Deprovision the instance and dependent resources by exact identity.
7. Verify the provider shows no orphaned resources outside valid retention.
8. Update operation status, cost attribution, and alert on incomplete cleanups.

Never delete resources merely because a hostname begins with `dev-`: names collide and do not prove ownership. Rely on verified resource IDs and provider IDs.

## 17. Mandatory Guardrails When Connecting Dependencies

| Risk | Guardrail |
|---|---|
| Dev accidentally hits production endpoints | Environment classification, deny-by-default, profile-based resource allowlists |
| Hardcoded credentials in repos | Secret scanners, brokers, short-lived tokens, rotation/revocation |
| Over-privileged admin rights in sandboxes | Least-privilege IAM/DB roles, separate test read/write from provisioning admin |
| Exposed dev DB/queues | Private by default, loopback port binds, network policies, context-appropriate TLS |
| PII flowing to local machines | Synthetic fixtures, data policies, allowed regions, export checks |
| Cross-developer data access | Per-tenant identities, ACLs, namespaces, and isolation testing |
| Untrusted dependency images | Approved registries, versions/digests, provenance, vulnerability reviews |
| Sandbox API triggering live transactions | Test accounts, capability limits, contract tests, and outbound policies |
| Uncleaned resources post-TTL | Leases, owner tags, reconciliation, cost alerts, verified cleanup |
| Tokens appearing in error logs | Redaction, logging policies, access controls, and retention |
| Duplicate resource creation on retry | Idempotency keys, operation checkpoints, and unique resource mapping |
| Control plane exposed to untrusted workspace code | Separate identities, networks, sandbox permissions, and admission controls |

### 17.1. A Critical Security Principle

**Visibility in the service catalog does not equal permission to access a dependency.** The catalog may list `orders-db` as a logical Resource, yet connecting to the dev PostgreSQL instance, viewing data, altering schemas, or administering production must be authorized by the **authoritative system**.

In addition, **a local container is not a strong security boundary** when the user has broad host privileges and volumes hold sensitive data; a remote workspace is not automatically secure if it uses privileged containers, host sockets, or shared admin tokens.

### 17.2. Network Policies Must Serve Both Security and UX

Overly narrow policies stop developers from fetching dependencies or reaching brokers, driving workarounds for wider access. Effective policies provide:

- Supported endpoint sets per project/profile.
- Clear denial reasons, error codes, and permission-request paths.
- Managed DNS/CA/proxy options with diagnostic docs.
- Essential metadata logging without capturing secrets.
- Time-bound, scoped exceptions with owners rather than disabling all controls.
- Network contract validation during workspace/sandbox provisioning rather than failing only at final test time.

## 18. Troubleshooting Runbooks for Common Issues

### 18.1. Containerized API Cannot Reach Local PostgreSQL

**Symptom:** `ECONNREFUSED 127.0.0.1:5432` or application timeout.

**Checks:**

1. Is the app running on the host or inside Compose / a Dev Container?
2. Which host port is the database actually publishing? For instance, `55432`, not `5432`.
3. If the app shares the Compose network, try service DNS `postgres:5432`.
4. Inspect Compose `ps`, healthchecks, process logs, and schema readiness.
5. Never disable the host firewall or expose the DB publicly to bypass topology mismatches.

**Typical root cause:** confusing `localhost` and port numbers across two network namespaces.

### 18.2. DNS Resolves but Authentication Fails

**Symptom:** PostgreSQL reports invalid username/password or database role.

**Checks:**

1. Does the binding point to the right resource ID and environment?
2. Are the principal and secret lease still valid?
3. Is app configuration reading stale variables or a cached connection string?
4. If Compose uses a pre-existing named volume, check which user/password initialized the DB on first boot. Changing Compose environment variables may **not update credentials in an existing database**.
5. For remote sandboxes, refresh credentials through the broker per granted permissions; never borrow another engineer's admin password.

**Do not:** paste plaintext connection strings into tickets.

### 18.3. PostgreSQL Healthy Yet Integration Tests Fail

**Symptom:** `relation does not exist`, missing tables, or wrong test data.

**Checks:**

1. Migration history and schema version on the actual target resource.
2. Test client's DB name/schema and role permissions.
3. Fixture versions, unreset leftover data, and test execution order.
4. If using a shared database, did another team recently alter the schema?
5. Run migrations/fixtures through approved dev workflows; never edit shared or production schemas directly.

### 18.4. Queue Accepts Messages but Consumers Do Not Process Them

**Symptom:** publisher reports success, worker produces no output.

**Checks:**

1. Are queue/exchange/topic/vhost names and scopes exact?
2. Are routing keys, bindings, and consumer groups configured properly?
3. Does the consumer have read permissions and an active subscription?
4. Were messages routed to a DLQ, expired via TTL, or endlessly retried?
5. Is payload schema compatible, and is a correlation ID visible in logs/traces?
6. Test idempotent redelivery behavior; never trigger live payments.

### 18.5. Remote Workspace Cannot Reach Managed Sandbox

**Symptom:** local sandbox connectivity works, while remote times out or throws TLS errors.

**Checks:**

1. Which region/VPC/network/namespace is active?
2. Is private DNS configured for the workspace?
3. Do IAM/workload identity and network policies permit this consumer scope?
4. Do TLS hostnames and CA chains match?
5. Did the secret broker issue the lease for the right environment?
6. If data is region-bound, never switch to public endpoints or another region to bypass policy.

### 18.6. Resource Past TTL Continues Accruing Costs

**Symptom:** IDP marks binding deleted, yet cloud inventory still shows databases, buckets, or volumes.

**Checks:**

1. Operation ID, binding ID, provider resource ID.
2. Which resources are under valid retention versus orphaned.
3. Did cleanup fail on IAM permissions, retries, or blocking resource dependencies?
4. Are principals, secrets, or network rules still unrevoked?
5. Reconcile against source inventory, execute dry-run-checked cleanup, and verify completion; never delete by similar name patterns.

## 19. Measuring Supporting Service Connectivity Effectiveness

**Technical metrics and Developer Experience metrics must go together.** A database provisioning API with high success rates is not yet a good self-service product if developers still wait on manual migrations or lack network access.

| Metric | Suggested Definition | Value |
|---|---|---|
| **Dependency-ready time** | From request until service + binding + capability checks pass | How fast work can begin |
| **First integration test time** | From opening repo to first passing integration test | End-to-end journey friction |
| **Provisioning success rate** | Valid requests provisioned per contract / total valid requests | Control-plane reliability |
| **Binding readiness rate** | Bindings passing DNS/TLS/auth/capability checks / provisioned bindings in scope | Avoids counting bare instances alone |
| **Sandbox setup ticket rate** | Dependency tickets / developers or valid setups | Manual support burden |
| **Dependency-related test failures** | Tests failing due to dependency setup/drift / total classified test failures | Separates environment from code bugs |
| **Data isolation incidents** | Cross-sandbox/team collisions or leaks per period | Safety and independence |
| **Credential failure rate** | Unintended grant/renewal failures / total operations | IAM/secret broker quality |
| **Resource cleanup completion** | Expired resources handled per policy / total resources due for cleanup | Lifecycle sustainability |
| **Orphaned resource count/cost** | Resources lacking valid owners/leases still existing, and their cost | Cost control |
| **Dev sandbox utilization** | Actual compute/storage/connection use vs. allocated quotas | Sizing and resource efficiency |
| **Developer task completion** | Tasks "clone → start deps → migrate → test → fix bug" completed / attempted | Real user value |

### 19.1. Illustrative Example

In a hypothetical pilot with **60 valid PostgreSQL sandbox requests**:

- **54** successfully create instances.
- Of those 54, **48** pass network, auth, and schema capability checks and are usable for integration tests on time.
- **6** instances were created but still lack permissions or migrations.
- **6** requests fail provisioning.

~~~text
Provisioning success = 54 / 60 × 100% = 90%
Binding ready for intended test = 48 / 60 × 100% = 80%
Created but not test-ready = 6 / 60 × 100% = 10%
Provisioning failure = 6 / 60 × 100% = 10%
~~~

Measuring only **resource created** lets the platform report 90% success when **only 80% can actually run tests**. Publish denominators and READY criteria upfront, separating legitimate policy rejections from system errors so metrics remain honest.

### 19.2. Slicing KPIs by Context

Slice by:

- **Project type:** frontend, Java backend, Python data, worker.
- **Execution mode:** host, Dev Container, remote workspace, CI.
- **Dependency type:** DB, cache, queue, object storage, auth, external API.
- **Profile/image revision:** catch regressions after updates.
- **Region/OS/architecture:** surface network or image incompatibilities.
- **Sandbox scope:** per-user, per-workspace, shared.
- **Fresh creation vs. reuse:** cold start differs from warm start.

Track P50/P95 alongside **real tasks**. A fast median setup paired with severe P95 tail latency from registry outages or unclear approvals still creates heavy developer friction.

## 20. Implementation Roadmap in an Internal Developer Platform

A risk-reducing plan:

1. **Survey developer journeys:** which project types hit "missing database/queue" errors, where are permissions requested, and how often do setups run?
2. **Build dependency contracts:** kind, profile, required/optional, versions, source of truth, scope, readiness, TTL, owners.
3. **Standardize one local path:** Compose/test containers/mocks with scripts, migrations/fixtures, doctor, and topology-accurate networking docs.
4. **Integrate the service catalog:** describe logical Resource/Component dependencies, link docs, owners, and provisioning flows; never store secrets in catalog entities.
5. **Launch minimal self-service sandboxes:** start with high-demand PostgreSQL or queues, async APIs, IAM, quotas, private DNS, and auditing.
6. **Standardize binding injection:** apps consume env/secret references/workload identities without hardcoding hosts or production secrets.
7. **Test local, remote, and CI:** verify DNS, TLS, auth, schemas, fixtures, failure paths, and cleanup.
8. **Add guardrails:** resource classification, data residency, registry/network allowlists, expirations, secret rotation, and least-privilege roles.
9. **Add observability and runbooks:** layered error causes, capability checks, timeouts, source timestamps, and support contacts.
10. **Measure value before expanding:** first integration test time, binding readiness, support tickets, orphan costs; add object storage/IdP/streams as real demand grows.

### 20.1. Defining a Useful MVP

An MVP does not need to provision every database, stream, cloud account, and identity tenant on day one. Start with:

- One project type such as `node-api` or `java-api`.
- One easily reproducible **local PostgreSQL sandbox** and one **managed sandbox** for cases unsuitable locally.
- One clear env/secret contract, migrations + fixtures, and doctor.
- One self-service API/portal supporting create, status, renew, and delete alongside quotas and auditing.
- One acceptance check verifying "a new developer can run integration tests" and a dashboard tracking completion time.

Once these core capabilities are reliable and safe, expanding to caches, queues, object storage, and test IdPs is far easier than shipping a dozen "Provision" buttons lacking cleanup or support.

## 21. Case Study Exercise: Connecting Dependencies for checkout-api

**Context:** A company has 100 developers across Commerce and Platform teams. A Node.js/TypeScript checkout API requires:

- PostgreSQL for orders and migrations.
- Redis for TTL caching.
- RabbitMQ or an equivalent broker for order-created events.
- Pricing API for price calculations.
- OIDC test issuer for authentication.
- Object storage for attachments.

Half the developers use local Dev Containers; the rest use remote Linux workspaces. CI runs tests on Linux runners, and real customer data must never leave production. Workspaces have TTLs; managed sandboxes have separate quotas and cleanup.

### Requirements

1. **Dependency inventory:** classify all six dependencies by type, required fidelity for unit/integration/E2E, and responsible owner.
2. **Topology:** trace connection paths to PostgreSQL from a host app, an app container on the same Compose network, and a remote workspace. Explain `localhost` in all three places.
3. **Compose:** build a local Compose example providing PostgreSQL, Redis, and a broker with healthchecks, proper port binds, and local-only credentials.
4. **Binding contract:** specify fields of a managed PostgreSQL binding: consumer ID, resource ID, endpoint, scope, credential reference, TTL, region, and state.
5. **Security:** show how to prevent production database/payment tokens from leaking, manage credentials, and isolate developer data.
6. **Migrations/fixtures:** define steps turning an empty database test-ready and how resets avoid wiping out-of-sandbox data.
7. **Queue semantics:** write a test delivering the same message twice and specify idempotent consumer requirements.
8. **Identity:** explain differences between unit fake principals and an E2E OIDC sandbox; which validations must never be skipped?
9. **Failure diagnosis:** if the app container reaches Redis while PostgreSQL throws `relation does not exist`, what succeeded and what is missing?
10. **Resource lifecycle:** design create/extend/delete and recovery for an orphaned database after workspace deletion.
11. **KPIs:** pick at least three DX metrics, three reliability/security metrics, and one cost metric; define denominators.

### Solution Hints

Unit tests should use fast fakes/mocks; integration tests use isolated PostgreSQL and brokers; E2E needs contract-backed API sandboxes and authorized test issuers. Host apps connect over loopback-published ports; app containers use service DNS; remote workspaces use provisioner-issued DNS/private bindings. Credentials follow identity and stay dev-scoped.

`pg_isready` passing does not mean migrations/fixtures are ready; verify schema versions and query execution under the app role. Queue consumers must handle duplicate deliveries idempotently by message ID or business key. Sandboxes track resource IDs, leases, quotas, and cleanup rather than blindly deleting retained databases on workspace expiry. Measure time-to-first-integration-test, binding readiness, support tickets, credential failures, orphan cost, and task completion.

### Evaluation Criteria

| Dimension | Passes When |
|---|---|
| **Accurate topology** | Distinguishes host, container, and remote addressing with explicit DNS/ports |
| **Accurate semantics** | Separates declared services, instances, bindings, and readiness |
| **Complete test context** | Covers migrations, fixtures, and appropriate test tiers |
| **Security** | Excludes production secrets/data; verifies access and network policies |
| **Operability** | Concrete retries, TTLs, quotas, cleanup, auditing, and runbooks |
| **Developer value** | Enables going from repo open to passing integration tests with minimal manual steps |

## 22. Self-Check Questions

1. Why can an environment with complete compilers and runtimes still be insufficient to develop checkout-api?
2. Distinguish logical dependencies in the service catalog, sandbox resource instances, and service bindings.
3. How does a database being "required for boot" differ from "required for integration tests"?
4. Why should managed sandboxes not be used for every unit test?
5. What does `localhost` mean when an application runs inside a container?
6. Why can `postgres:5432` work inside a Compose network while failing from the host?
7. What does a successful TCP connection prove, and what does it fail to prove?
8. Why does `pg_isready` not prove application schemas and fixtures are complete?
9. Should a password-bearing connection string ever be written to debug logs?
10. What minimum fields belong in a remote service binding?
11. Why does viewing Resource `orders-db` in the catalog not grant permission to read the database?
12. Do sandbox TTLs and remote workspace TTLs always match?
13. When deleting a workspace, what must be checked to avoid missing or accidentally deleting supporting resources?
14. When do you use a fake OIDC principal versus a real issuer in a test sandbox?
15. Why does successfully publishing a message not guarantee the consumer processed it?
16. Is a Redis key prefix alone enough to isolate data between two tenants? Why or why not?
17. How do local Compose healthchecks differ from application-level smoke tests?
18. If DNS resolves but the TLS certificate mismatches, why should TLS verification not be disabled by default?
19. What does it indicate when a backend creates databases 100% successfully yet binding readiness is only 75%?
20. Which signals distinguish dependency failures from application logic bugs?
21. When a sandbox holds leftover data from an earlier run, how do you restore a reliable test state?
22. How do you integrate dependency provisioning into golden paths without turning the portal into an over-privileged production tool?

## Conclusion

**Connecting development environments to required supporting services** means delivering not only source and toolchains, but also sufficiently faithful **databases, caches, queues, storage, identity, and API sandboxes** so developers can complete their work. Good designs separate logical dependencies, resource instances, and bindings; pick appropriate simulation fidelity; declare network/endpoint topologies; issue identity-based permissions; initialize schemas and fixtures; verify true readiness; and govern resource lifecycles with quotas, TTLs, and auditing.

In an **Internal Developer Platform**, these capabilities tie directly into **the service catalog, templates, self-service APIs, golden paths, guardrails, and platform operations**. Success is not "database created"—it is **developers opening a project, connecting the right dependencies, running tests, and diagnosing and fixing issues safely**, while the platform knows who owns each resource, where data lives, what is still needed, and when to reclaim it.
