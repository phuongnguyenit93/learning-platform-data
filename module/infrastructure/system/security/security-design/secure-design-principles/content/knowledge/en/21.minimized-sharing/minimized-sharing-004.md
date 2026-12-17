# Do Not Forward Credentials Across Tiers

## Learning Objectives

After this lesson, you will be able to:

1. Explain the **minimized sharing** principle when passing identities and credentials across multiple system tiers.
2. Distinguish **original credentials**, **authentication proofs**, **verified identity context**, **authorization decisions**, and **capabilities/credentials issued for a specific target**.
3. Identify trust boundaries between browsers, API gateways, backends, workers, queues, databases, storage, KMS, and external partners.
4. Design how each service uses **its own workload identity**, avoiding directly forwarding passwords, session IDs, refresh tokens, private keys, or broad-privilege bearer tokens across unneeded tiers.
5. Choose among **BFF**, direct resource-server verification, **token exchange/on-behalf-of**, scoped delegation, and service-to-service authorization; understand when passing a token is intentional and permitted.
6. Reduce risks of **credential replay, token leakage, confused deputy, privilege escalation, cross-tenant access**, and revocation failures.
7. Write security contracts, negative tests, ADRs, and checklists proving a compromised component cannot harvest or reuse platform-wide credentials.

## 1. Why Is "Do Not Forward Credentials Across Tiers" a Design Principle?

A SaaS system typically has multiple tiers:

```text
Browser → CDN/API gateway → Order API → Billing API → Worker → Database
                                └──────────→ Partner API
```

Suppose the browser sends an access token scoped to read user profiles. For "convenience," Order API attaches **that exact token** to every internal request. Billing API forwards it to a worker via a queue; the worker logs the token, calls a partner, and treats the token as proof of authority to approve payments.

Even when the initial request is valid, this design widens credential exposure:

- **Multiple processes** can read the token, including processes that do not need it.
- **Multiple stores** like message brokers, logs, dead-letter queues, and tracing may retain the token past the original session.
- Services can **confuse the intended recipient** (*audience*) and treat a token issued for Order API as authority for Billing or Admin API.
- A token stolen at a weak tier can be **replayed** at a higher-privilege tier.
- On logout or permission revocation, token copies may linger in caches/jobs.
- Forwarding tokens does not replace **resource-specific authorization checks**, so IDOR/BOLA or cross-tenant access can still happen.

**Minimized sharing** requires each domain to receive only **what is genuinely needed** for its task, with minimal privileges, lifetime, and scope. The more widely a credential is shared, the harder it becomes to control leakage points and blast radius if a component is compromised.

> **Design invariant:** Never automatically forward original credentials across tiers. Each tier receives only **verified identity/context** or **credentials issued specifically for an authorized target and action**, never raw original secrets without a defined security justification.

**Important:** The lesson title **does not mean "never send any token over the network."** An access token must be sent to its **designated resource server** to authenticate API calls as designed by the protocol. What to avoid is **mindlessly passing original credentials through components** with different audiences, purposes, and trust domains.

## 2. What Is a Credential? What Can Be Replaced with Context?

| Type | Examples | Risk when forwarded across tiers | How to minimize sharing |
|---|---|---|---|
| **Password** | User password | Any receiving tier can log in directly or store it accidentally | Handle only at the designated authentication component; never pass into business APIs |
| **Session ID / session cookie** | Session cookie at BFF | Bearer credential replayed or leaked in logs/queues | Keep between browser ↔ session endpoint/BFF; use internal sessions or verified context |
| **Access token** | OAuth access token | Used for wrong audience, wrong scope, or stored in many places | Send to designated resource server; if downstream needs authority, use proper token exchange/delegation |
| **Refresh token** | Credential to obtain new access tokens | Long lifetime, higher value than short-lived access tokens | Keep at client / authorized confidential component; never pass to workers, queues, or unneeded services |
| **API key / partner secret** | Key calling payment partner | Compromised service can call partner out of scope | Keep in adapter/credential broker owned by authorized service; others call business APIs |
| **Private signing key** | Key signing JWTs, artifacts, webhooks | Key exposure enables wide credential/signature forgery | Keep in signer/KMS/HSM per purpose; never copy across controllers/workers |
| **Database password** | Billing API DB role | Any tier receiving password can connect directly to DB | Each workload uses its own identity/DB role; never pass raw passwords per request |
| **Workload token** | Service account token, cloud STS credential | Other services assume original workload's identity | Issue distinct identities per workload, never forward shared credentials |
| **Verified principal** | Verified user ID, tenant, assurance, actor context | Can be spoofed if merely plain JSON/headers | Pass across protected boundaries with verified provenance and integrity |
| **Scoped capability** | Token to read report A for 2 minutes | Still bearer unless sender-constrained; replayable within scope | Audience, action, resource, TTL, revocation, sender constraint where appropriate |

### 2.1. Credentials vs. Claims

A string like `user_id=alice` is not a password. However, if the receiver **trusts it as authentication proof**, that string becomes a security-sensitive input.

```text
user_id: alice              ← self-declared data, does not prove identity
verified principal: alice   ← result of verification at a trust boundary
authorization: invoice:read ← authoritative decision for a specific resource
```

Never solve token leakage by forwarding an unauthenticated `X-User-Id` header and implicitly trusting it. **Verified context has value only when the receiver can verify its origin, integrity, and trust scope.**

### 2.2. "Non-Exportable Keys" Does Not Mean "Non-Abusable Keys"

A private key inside an HSM may not be exportable, yet a workload permitted to call `Sign` can still sign arbitrary payloads without an issuance policy. Minimized sharing must bound both **credential material** and **the ability to use the credential**.

## 3. Threat Model: How Far Can a Forwarded Token Spread?

Suppose Customer API handles a report download request and forwards the raw access token to Report API. Report API embeds the token inside a job message for a worker to fetch data; the worker forwards the token onward to the data service.

```mermaid
flowchart LR
    U["Client: original bearer token"] --> G["API gateway"]
    G -->|"Forwards raw bearer"| A["Customer API"]
    A -->|"Forwards raw bearer"| R["Report API"]
    R -->|"Token in message"| Q[("Queue / DLQ")]
    Q --> W["Worker"]
    W -->|"Replays token"| D["Data service"]
    W -. "May log token" .-> L[("Logs / traces")]
```

**The exact same credential** crosses at least six components and may persist in DLQs and logs after the request ends. If any one component is compromised, an attacker can harvest the token, replay it anywhere it is accepted, or use claims/metadata inside the token to probe the system.

### Threat Modeling Questions

1. **Who holds the initial credential?** Browser, mobile client, confidential backend client, or robot?
2. **Which target was it issued for?** Which API's `aud`, what purpose, and what scope?
3. **Which tiers genuinely need authority to use the token, and for what?**
4. **Can raw tokens be replaced with verified principal, job ID, or bounded capabilities?**
5. **Can a compromised service send the token elsewhere?** Is the token sender-constrained (mTLS or DPoP) where needed?
6. **Are there secondary storage paths?** Logs, tracing, caches, queues, metrics, support dumps, analytics?
7. **On revocation/rotation, how are queued or cached copies affected?**
8. **Who enforces object-level authorization** at data read/write time?
9. **Do fallback/maintenance paths** issue stronger credentials on error?

A sound design must have clear answers to each item, not merely place everything inside a private VPC.

## 4. Trust Boundaries in a Multi-Tier Architecture

Proposed partitioning:

```mermaid
flowchart TB
    B["Browser: application session cookie"] -->|"Only BFF / target API"| F["BFF / Authentication boundary"]
    F -->|"Verified principal; never forward raw cookie"| O["Order use case"]
    O -->|"Workload identity + authorized request"| R["Report service"]
    R -->|"Job ID, scoped reference"| Q[("Queue")]
    Q -->|"Consumes job ID"| W["Dedicated report worker"]
    W -->|"Short-lived token for report-data-api"| D["Data service"]
    S["STS / Identity service"] -->|"Scoped delegated capability"| W
    O -. "Checks business policy" .-> P["Authorization policy"]
    R -. "Policy and tenant/object" .-> P
    D -. "Object-level authorization" .-> P
    D --> DB[("Tenant-scoped data")]
    X["Secret manager / KMS"] -. "Authorized workloads only" .-> W
```

The diagram provides two key protective layers:

- **The outer tier receives user credentials** and verifies them to produce an authoritative identity/context.
- **Downstream tiers operate with their own identities**, using task-scoped permissions or downscoped credentials, **without needing the original password/session ID/refresh token**.

**Note:** `Verified principal` in the diagram must never become JSON arbitrarily populated by clients. When crossing process/service boundaries, the receiver must verify origin via mTLS, intentionally issued tokens/assertions, or a reviewed trust mechanism.

## 5. Common Credential-Sharing Mistakes

| Anti-pattern | Risk chain | Alternative design |
|---|---|---|
| Forward `Authorization` verbatim across all services | Wrong audience, many places hold bearer token | Verify at designated target; token exchange or service identity |
| Put user password in commands/jobs | Password appears in broker, DLQ, backups, logs | Authenticate at entrypoint; jobs use IDs/separate delegation |
| Copy refresh token to workers | Compromised worker can mint new long-lived tokens | Keep refresh tokens at authorized confidential component |
| One service account shared by all services | Compromise one component → whole system | Dedicated workload identities and separate privileges |
| API gateway adds unprotected `X-Is-Admin` | Caller spoofs header or calls backend directly | Gateway-protected headers, backend verifies source + policy |
| BFF logs session cookies in audit events | Logs become a bearer token store | Audit safely processed principal/session ref, not raw ID |
| Sign JWTs with shared key across all apps/audiences | Weak app's token accepted as strong app's privilege | Separate keys/purpose/audience/issuer and verifier policy |
| DB client `root` runs in every tier | One worker can read/modify all tenants | Scoped DB roles, stored procedures/RLS as appropriate |
| Partner API key inside `common` library | Every importing service gets the key | Dedicated adapter / workload-scoped secret manager policy |
| Secrets baked into images | Every environment running image holds credentials | Runtime issuance via authoritative identity |
| Retry `401/403` using admin credential | Auth failure turns into privilege escalation | Reject or refresh validly; never fall back to admin |
| Raw access token in URL | Token leaks via browser history, referrer, logs | Pass credentials via designed headers/channels, not URLs |

**Not all token forwarding is wrong.** For instance, a browser sending an access token in `Authorization` to the intended resource server with matching audience is designed behavior. What is dangerous is **blind pass-through to unrelated downstream components** without verifying authority, audience, TTL, and scope.

## 6. Browsers, Session Cookies, and BFF: Keeping Credentials at the Right Boundary

For web applications, the **Backend-for-Frontend (BFF)** pattern helps avoid exposing refresh tokens or internal access tokens to frontend scripts and downstream services.

### 6.1. Typical BFF Flow

1. Browser logs in via an appropriate authentication flow. The identity provider authenticates the user and issues credentials to the authorized client.
2. The BFF stores required credentials in secure server-side storage or manages sessions appropriately.
3. The browser holds **a session cookie bound to the BFF host**, never holding DB/partner/KMS secrets.
4. On each request, the BFF verifies the session, CSRF/Origin where appropriate, constructs the principal, and invokes the use case.
5. The BFF uses **its own identity** or requests a token specifically scoped to the downstream target after checking authorization.
6. Downstream verifies the service identity, action permission, and resource; it never accepts browser session cookies as universal credentials.

A valid cookie for an HTTPS host might be issued as:

```http
Set-Cookie: __Host-app_sid=<opaque-random-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=1800
```

This is an illustrative example, not a real cookie value.

- The `__Host-` prefix requires `Secure`, `Path=/`, and **no `Domain`** in supporting browsers, reducing cookie scope.
- `HttpOnly` reduces JavaScript access to cookies, **but does not block all XSS**.
- `SameSite=Lax` mitigates some CSRF **but does not replace** CSRF protection for state-changing actions.
- `Secure` and TLS are necessary **but do not replace** authorization.
- Browser cookie expiration **does not replace** server-side session store timeout/revocation.

### 6.2. Do Not Use Browser Cookies as Microservice Credentials

A session cookie issued for the BFF must not be accepted by Billing, Analytics, Worker, or Admin services as a "universal pass." If all services share a session store or accept broad-domain cookies, a weak app can expose sessions for stronger apps.

**SSO does not require sharing session IDs.** Applications can share an identity provider while each app manages its own session, audience, and business permissions.

### 6.3. BFF Is Not the Only Solution

An SPA or mobile client calling APIs directly with an appropriately audience-scoped access token is also an acceptable architecture, provided OAuth/OIDC flows, client-side token protection, and scope limits are implemented properly. BFF is an **option to reduce credential scatter** in web apps, not a mandatory requirement for every app.

## 7. Between Services: Workload Identity Instead of Shared User Tokens

Order API needs to call Report API to request report generation. There are two independent questions:

- **Which workload is Order API?** Authenticated via service identity (mTLS, workload certificate, or a token issued for Report API).
- **Which user requested it and what are they allowed to do?** Must bind actor, tenant, action, resource, and permissions from authoritative sources.

An authenticated service **is not automatically authorized to act on behalf of every user**. Conversely, possessing a valid user token does not mean every service may impersonate that actor.

### 7.1. Service-to-Service Identity

Implementation options include:

- mTLS with verifiable and rotatable workload certificates/identities.
- Access tokens scoped to a specific resource server, issued to the workload or for a scoped delegated action.
- Cloud-managed workload identities and short-lived credentials.
- Deployment-bound service account identities granted exact permissions.

**Never copy service A's token to service B** so B can impersonate A, and never grant one shared cloud access key to every Pod. Those erase workload boundaries.

### 7.2. mTLS Authenticates Peers, Not Authorization

mTLS protects the channel and verifies the workload certificate, yet the backend still needs to verify whether this service is permitted to invoke **which operation**, for **which tenant and resource**. A valid certificate does not prove permission to read every invoice.

### 7.3. Preventing Confused Deputy

**Confused deputy** occurs when a highly privileged component is tricked into acting beyond the caller's authority.

For example, Report API has permission to read all tenants operationally. Order API sends `tenant_id=tenant-b` set by the browser. If Report API trusts it simply because the request came from Order API, it can read tenant B's data on behalf of a tenant A user.

How to block it:

- Authenticate both the service and the user/delegation context.
- Verify action, tenant, and object against authoritative sources.
- Never let callers pick arbitrary tenants/keys/roles outside scope.
- Restrict IAM/DB privileges so the service cannot "accidentally" access everything.
- Record audits distinguishing the **original actor** from the **executing workload**.

## 8. Token Exchange / On-Behalf-Of: Sharing Minimal Privileges, Not Original Credentials

When a downstream service genuinely needs a credential to act on behalf of a user, use a **controlled delegation** mechanism. One option is token exchange supported by an identity provider / security token service (STS), where the incoming credential is verified at the **authorized delegating component** and the downstream receives a **new credential** with matching audience and scope.

```mermaid
sequenceDiagram
    participant U as User / Client
    participant G as BFF / Frontend API
    participant I as Identity / STS
    participant R as Report service
    participant D as Report-data API
    U->>G: Export request, cookie/token for target API
    G->>G: Authenticate and verify export permission
    G->>R: Command with actor/tenant and service identity
    R->>I: Request delegation for data API by job/scope
    I->>I: Verify actor, workload, scope, policy, TTL
    I-->>R: New credential, audience=report-data-api
    R->>D: Request + bounded token
    D->>D: Verify issuer/audience/scope/expiry and object permission
    D-->>R: Scoped data
    R-->>G: Status / report result
```

**Not every provider supports token exchange using the same protocol or claims.** Use a mechanism supported and reviewed by your identity platform; never take an incoming JWT, edit its claims, and re-sign it with a shared key.

### 8.1. Properties to Bind in Downstream Credentials

| Property | Purpose |
|---|---|
| **Issuer** | Resource server trusts only the designated STS/identity provider |
| **Audience** | Token is valid only at the intended data API, not Admin API |
| **Actor / subject** | Can distinguish the originating user from the executing workload |
| **Action / scope** | Only `report:read` or `invoice:export`, never `admin:*` |
| **Resource / tenant** | Only a specific report, invoice, resource group, or tenant |
| **Expires at / not before** | Short lifetime, avoiding indefinite persistence in queues/caches |
| **Token identifier / replay controls** | Enables revocation, telemetry, and replay prevention if supported |
| **Sender constraint (when appropriate)** | mTLS/DPoP or holder binding to reduce replay |
| **Audit chain** | Requester, delegated service, purpose, and decision |

**Scope note:** Token standards and STS implementations do not necessarily encode every object-level permission inside the token. If a token says only `report:read`, Report-data API must still enforce **object-level authorization** or look up authoritative resource grants. Never treat `tenant=a` inside a token as sufficient if the issuer or mapping policy is untrusted.

### 8.2. Capabilities Still Need Protection

A newly issued credential—even with a two-minute TTL—is still a credential. If it is a **bearer token**, anyone who steals it can use it within its valid scope unless sender-constrained. Therefore:

- Never log it or put it into URLs/queues uncontrolled.
- Bound caches, memory exposure, and read permissions.
- Never turn a short-lived token into a shared multi-service credential.
- Design revocation/invalidation and lifetimes matching risk.
- Avoid storing the token alongside the report longer than required.

## 9. Passing Context Without Passing Tokens: Do Not Create a New Bypass

Another option is passing verified **business context**, such as:

```json
{
  "actor_id": "user-42",
  "tenant_id": "tenant-a",
  "action": "invoice:export",
  "invoice_id": "inv-321",
  "request_id": "req-31415"
}
```

This payload may suffice for **business orchestration**, yet does not prove authority by itself. For another service to trust context:

1. The channel or message must be **source-authenticated and integrity-protected**.
2. The receiving service must know **which peers** are authorized to send this command type.
3. Where needed, cross-check context against an authoritative **job record/policy/assignment**.
4. User, tenant, and resource must be verified against trusted datastores, not headers alone.
5. Data permissions are enforced where resources are accessed.
6. Sensitive commands have validity windows / replay protection.

**Not passing credentials does not make passing an `X-Admin: true` header safe.** A claim has value only when its origin and scope are verified.

### 9.1. Things Not to Put in Business Events

Avoid putting into Kafka/RabbitMQ/SQS-style messages (regardless of provider):

- Raw passwords, session cookies, refresh tokens, API keys.
- Private signing keys or plaintext DEKs.
- Broad user access tokens just so workers can "run later."
- Connection strings with root credentials.
- Long-lived signed download URLs in shared events.
- Full claims containing PII unnecessary for processing.
- `approved=true` flags lacking an authoritative decision source.

Replace them with job IDs, resource references, minimal actor IDs, and grants/assignments verified at processing time.

## 10. Credentials in Queues and Long-Running Jobs

Suppose a user initiates an export at 09:00 and the job executes at 10:30. The user's token may have expired, their access may have been revoked, or tenant ownership may have changed.

**Distinguish two designs:**

- **Enqueue-time authorization:** the system approves a task at 09:00 and issues a bounded capability/job grant for that task, with defined post-revocation handling.
- **Execution-time authorization:** the worker re-checks current permissions at 10:30 before reading and exporting data.

There is no single answer for every business domain; for highly sensitive data or emergency revocation requirements, stricter freshness checks are typically needed.

### 10.1. Least-Privilege Job Flow

```mermaid
flowchart TD
    A["API: verify actor + action + tenant/resource"] --> J[("Job record: id, scope, status, version")]
    J --> Q[("Queue: job_id only")]
    Q --> W["Dedicated worker identity"]
    W --> V{"Job still valid, assigned, and policy permits?"}
    V -- "No" --> X["No side effect; audit"]
    V -- "Yes" --> G["Request short-lived capability for exact data API"]
    G --> D["Data service checks tenant/object"]
    D --> OUT[("Scoped output and audit")]
```

The worker only needs permissions to:

- Claim/lease jobs from the right queue/job type.
- Read inputs for the assigned tenant/resource.
- Request short-lived tokens for the exact downstream with defined expiry.
- Write outputs within the job scope and conditionally mark completion.

The worker **does not need** user passwords, refresh tokens, IAM modification rights, admin secrets, or read access to every tenant.

### 10.2. Preventing Replay and Races

Messages can be delivered multiple times. Use state/leases, versions, idempotency keys, and conditional updates/transactions:

```sql
UPDATE report_jobs
SET status = 'RUNNING',
    lease_owner = :verified_worker_id,
    version = version + 1
WHERE id = :job_id
  AND tenant_id = :authorized_tenant_id
  AND status = 'QUEUED'
  AND version = :expected_version
RETURNING id, version;
```

`verified_worker_id` and `authorized_tenant_id` must never come raw from untrusted messages. Workers must handle zero rows updated **without falling back to DB admin**.

### 10.3. Never Store Bearer Credentials in Dead-Letter Queues

DLQs, traces, replay logs, and backups can outlive initial TTLs. Any credential put onto a queue is exposed not only in running workers but across the **entire message operations ecosystem**. Storing job IDs and references lets workers retrieve valid grants at execution time instead of caching long-lived tokens inside payloads.

## 11. Databases: Never Pass Passwords / DB Admin Connections per Request

An anti-pattern is sharing one `DATABASE_URL` environment variable with owner username/password across the API, workers, CLIs, support tools, and analytics scripts. Everyone holds identical DB privileges even when a task only reads a few rows.

Improvements:

- Separate **database roles or identities** by service and operation (read/report/write/migrate).
- Restrict schemas/tables/statements or stored procedures, tenant policies, and RLS where suitable.
- Keep connection credentials **only in workloads that must connect**, never in payloads/HTTP headers/queues.
- Where the platform supports short-lived credentials, workload identities, or credential brokers, use them under reviewed models.
- Never pass a high-privilege DB session object inside a global service locator to lower-privilege modules.
- Migrations and recovery are **separate operational paths** requiring approval, JIT, audits, and TTLs; never leave admin connections live in ordinary app runtimes.

### 11.1. RLS Is Not Blanket Proof

PostgreSQL Row-Level Security provides defense in depth, yet table owners, superusers, and `BYPASSRLS` roles have exceptions. Never conclude "because we use RLS, we can share the owner password across all services." Test using **real application roles**, including raw queries, bulk paths, stored procedures, and direct DB access.

### 11.2. Connection Pooling Is Also a Trust Boundary

A pool shared across tenants/requests can retain unreset DB session state or context. If a design places tenant context on the connection, ensure proper per-transaction setting/resetting to prevent cross-request context leaks, and never treat the pool as an authorization mechanism.

## 12. External Partner Credentials and Webhooks

Suppose Billing API needs to call a payment provider. Compare two approaches:

**Inappropriate:** Order API retrieves the partner API key and passes it through the gateway, Billing, workers, and queue so "anyone can call it when needed."

**Better:** Billing adapter owns the integration; it fetches credentials via its workload identity from a secret manager or obtains short-lived tokens, calling exact endpoints and scopes. Order API invokes only authorized business operations such as `create_payment_for_order(...)`.

A webhook HMAC secret belongs only in the **sender and dedicated webhook verifier**; never copy it across every service. To pass verified events internally, forward **source/state-protected events** instead of the signing secret.

### For Public APIs

If a partner uses an access token to call your API, having the token reach **the API resource server it was issued for** is normal. That resource server must verify issuer/audience/scope, partner, environment, and object permissions—and never keep forwarding that token across all backends.

### Per-Partner and Per-Environment

- Partner A never uses Partner B's credentials.
- Staging never holds production partner keys.
- Revoking one partner key does not break all integrations.
- Keys used for webhook signing differ from encryption or DB access keys.
- Expiration/rotation has an update plan covering issuer, receiver, logs, and caches.

## 13. Secrets, Logs, Tracing, and Exceptions

Even when code does not intentionally pass credentials through APIs, many libraries automatically log requests/responses, headers, URLs, and exceptions.

**Common leakage channels:**

| Path | Issue | Mitigation |
|---|---|---|
| HTTP access logs | Logging full `Authorization`/Cookies | Redact/omit credentials, restrict log read access |
| Distributed tracing | Baggage/custom attributes contain tokens | Pass only non-secret correlation IDs; filter attributes |
| Error reporting | Dumps request headers, env, or heap | Redaction, data limits, and access control |
| Queue / DLQ | Tokens and PII retained long-term | Minimal payloads, retention, encryption, and scoping |
| Metrics labels | API keys, user IDs, or URLs as labels | Never put credentials/PII in labels |
| Browser URLs | Tokens in query strings saved in history/referrer | Never put bearer tokens in URLs |
| CI/CD and container images | Credentials embedded in layers/build cache | Runtime secrets, least-privilege identities |
| Backups | Secret/DB key copies stored broadly | Backup policy, retention, separate access/keys |

### 13.1. Redaction Is Supplemental Defense, Not a Substitute for Data Minimization

One logger might scrub `Authorization`, while another library logs the token inside an exception string or oddly named field. **Best practice is never passing secrets where they are unneeded**, then layering redaction rules, data-loss prevention, log access restrictions, and tests.

### 13.2. Keep Credentials Out of Objects with Default `repr`

A DTO containing an `access_token` field with auto-generated `toString()/repr()` easily leaks tokens in logs/debugging. If a token must reside in memory, use a wrapper type that suppresses string formatting, bounds lifetime, and forbids arbitrary serialization. Even then, this **does not guarantee wiping every copy in RAM** in managed runtimes.

## 14. Kubernetes Pattern: Minimizing Default Credentials

A worker that does not need to call the Kubernetes API should disable automatic mounting of Kubernetes ServiceAccount tokens and avoid shared root secrets.

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: report-worker
  namespace: reporting
automountServiceAccountToken: false
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: report-worker
  namespace: reporting
spec:
  replicas: 2
  selector:
    matchLabels:
      app: report-worker
  template:
    metadata:
      labels:
        app: report-worker
    spec:
      serviceAccountName: report-worker
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: worker
          image: registry.example.test/report-worker:1.0.0
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: "100m"
              memory: "128Mi"
            limits:
              cpu: "500m"
              memory: "512Mi"
```

**This is only a basic isolation example, not a complete production manifest.**

- `automountServiceAccountToken: false` stops **automatic mounting** of Kubernetes tokens; it does not stop other tokens issued via projected volumes or cloud metadata.
- Some workload identity solutions require projected tokens with specific audience and lifetime. When used, configure them **intentionally**, rather than disabling the token and injecting a static cloud admin key instead.
- No mounted secrets in the manifest does not prove the image or runtime contains no secrets.
- Permissions to call KMS/secret manager/storage depend on actual IAM, secret policies, network, and identity design.
- `readOnlyRootFilesystem` may require temp volumes for apps that write; it also does not replace file, network, or cloud permissions.
- Real tokens/certificates still require rotation, auditing, quotas, and resource-server policies.

### K8s Secrets Are Not an All-Powerful Encrypted Vault

The `data` field of a Kubernetes Secret is typically **Base64-encoded**, not confidentially encrypted by itself. Protect the datastore, RBAC, Pod creation/mount permissions, admission controls, nodes, logs, and encryption at rest per platform. An actor permitted to create Pods mounting a secret may read that secret even without `get secrets` permission, depending on configuration.

## 15. Security Contract for Inter-Tier Calls

An operation like `export_report` can be specified as:

| Property | Required contract |
|---|---|
| Caller | Authenticated user/session and workload service identity |
| Action | `report:export` on the exact report and tenant |
| Transmitted data | Job ID, report ID, minimal actor reference; no raw passwords/tokens |
| Service identity | Dedicated token/cert scoped to exact downstream |
| Delegation | STS issues capability bound to audience, action, resource, TTL |
| Authorization | Policy checked before enqueue and at data access points |
| Side effect | One job created, bounded output, audit records actor/worker |
| Failure | DENY/UNKNOWN/UNAVAILABLE never grants authority |
| Replay / TTL | Job lease, version, idempotency, and capability expiration |
| Audit | Originating actor, executing workload, delegated action, resource, result |
| Revocation | Specifies how queued requests behave when permissions change |
| Recovery | Never use shared admin tokens to bypass identity service outages |

### 15.1. "Authenticated" Is Still Not Enough

Even when Data API validates the Report worker's token, it must verify:

- The token matches the exact **audience**, trusted issuer, and is unexpired.
- The workload is permitted to invoke the specific **action**.
- The delegated user / original actor belongs to the target tenant/resource.
- The grant has not been revoked per policy.
- Object IDs/tenants come from trusted sources, not just the request.
- Operations enforce state/version conditions and appropriate auditing.

### 15.2. Distinguishing Service Authority from User Authority

A service may be permitted to read certain tables to run jobs, yet must never impersonate arbitrary users. When acting on behalf of a user, record **original actor** and **executing workload** separately instead of logging `actor=system` for everything. This supports separation of duties and post-incident auditing.

## 16. Python Example: Never Forward Original Access Tokens Downstream

The following illustrates the principle: the authentication layer has verified the user token and passes only `VerifiedPrincipal` into the application use case. The use case checks policy, looks up the tenant-scoped job, and requests a **new capability** from an authorized issuer. No parameter forwards the raw user token to workers or the data service.

This code **does not cryptographically sign or verify tokens itself**; the authentication layer, issuer, and resource server must implement authoritative mechanisms. `VerifiedPrincipal` is safe only if it cannot be instantiated from arbitrary payloads outside the trusted boundary.

```python
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Protocol


class AccessDenied(Exception):
    pass


class SecurityDependencyUnavailable(Exception):
    pass


@dataclass(frozen=True)
class VerifiedPrincipal:
    user_id: str
    tenant_id: str
    authenticated: bool


@dataclass(frozen=True)
class ReportJob:
    job_id: str
    report_id: str
    tenant_id: str
    requested_by: str
    status: str


@dataclass(frozen=True)
class ScopedCapability:
    secret_value: str = field(repr=False)
    audience: str
    tenant_id: str
    report_id: str
    action: str
    expires_at: datetime


class ReportRepository(Protocol):
    def get_job_for_tenant(
        self, *, job_id: str, tenant_id: str
    ) -> ReportJob | None: ...


class ExportPolicy(Protocol):
    def can_export(
        self, principal: VerifiedPrincipal, job: ReportJob
    ) -> bool: ...


class CapabilityIssuer(Protocol):
    def issue(
        self, *, actor_id: str, workload_id: str,
        audience: str, action: str,
        tenant_id: str, report_id: str,
        ttl_seconds: int
    ) -> ScopedCapability: ...


class ReportDataClient(Protocol):
    def fetch_report(
        self, *, capability: ScopedCapability,
        tenant_id: str, report_id: str
    ) -> bytes: ...


class ExportReportCoordinator:
    TARGET = "report-data-api"
    ACTION = "report:read"
    TTL_SECONDS = 60

    def __init__(
        self, repository: ReportRepository,
        policy: ExportPolicy,
        issuer: CapabilityIssuer,
        client: ReportDataClient,
        *,
        workload_id: str,
    ):
        self.repository = repository
        self.policy = policy
        self.issuer = issuer
        self.client = client
        self.workload_id = workload_id

    def execute(
        self, principal: VerifiedPrincipal, job_id: str,
        *, now: datetime
    ) -> bytes:
        if (
            not principal.authenticated or not principal.user_id
            or not principal.tenant_id or not job_id
            or not self.workload_id
        ):
            raise AccessDenied()

        # All context must be established server-side, not taken from raw tokens.
        try:
            job = self.repository.get_job_for_tenant(
                job_id=job_id, tenant_id=principal.tenant_id
            )
        except Exception as exc:
            raise SecurityDependencyUnavailable() from exc

        if (
            job is None or job.tenant_id != principal.tenant_id
            or job.requested_by != principal.user_id
            or job.status != "AUTHORIZED"
        ):
            raise AccessDenied()

        try:
            permitted = self.policy.can_export(principal, job)
        except Exception as exc:
            raise SecurityDependencyUnavailable() from exc
        if permitted is not True:
            raise AccessDenied()

        # Only an authoritative issuer/STS may mint capabilities.
        try:
            capability = self.issuer.issue(
                actor_id=principal.user_id,
                workload_id=self.workload_id,
                audience=self.TARGET,
                action=self.ACTION,
                tenant_id=job.tenant_id,
                report_id=job.report_id,
                ttl_seconds=self.TTL_SECONDS,
            )
        except Exception as exc:
            raise SecurityDependencyUnavailable() from exc

        # Verify issuer contract before using.
        if (
            not capability.secret_value
            or capability.audience != self.TARGET
            or capability.action != self.ACTION
            or capability.tenant_id != job.tenant_id
            or capability.report_id != job.report_id
            or not (now < capability.expires_at <=
                    now + timedelta(seconds=self.TTL_SECONDS))
        ):
            raise AccessDenied()

        # Never pass original access token / password / refresh token.
        return self.client.fetch_report(
            capability=capability,
            tenant_id=job.tenant_id,
            report_id=job.report_id,
        )
```

### 16.1. Authentication Path Must Stop Original Credentials at the Boundary

A conceptual adapter might look like:

```python
def export_endpoint(auth_header, job_id, verifier, coordinator, now):
    # verifier validates issuer, audience, signature/expiry, and policy
    # per protocol. Not an unverified JSON decoder.
    principal = verifier.verify_for_this_api(auth_header)
    # Pass only verified context into the use case.
    return coordinator.execute(principal, job_id, now=now)
```

If downstream needs authentication **on the user's behalf**, STS/token exchange must be designed explicitly. Never copy `auth_header` automatically into every `http_client.get(...)` call inside `ExportReportCoordinator`.

### 16.2. Unit Tests: Correct Scope, Wrong Tenant, and Issuer Failures

```python
class FakeRepo:
    def __init__(self, job):
        self.job = job

    def get_job_for_tenant(self, *, job_id, tenant_id):
        # Intentionally omits tenant filter to test defense in depth.
        return self.job


class FakePolicy:
    def __init__(self, allowed=True, unavailable=False):
        self.allowed = allowed
        self.unavailable = unavailable

    def can_export(self, principal, job):
        if self.unavailable:
            raise TimeoutError("policy down")
        return self.allowed


class FakeIssuer:
    def __init__(self, now, wrong_scope=False, unavailable=False):
        self.now = now
        self.wrong_scope = wrong_scope
        self.unavailable = unavailable
        self.requests = []

    def issue(self, **kwargs):
        self.requests.append(kwargs)
        if self.unavailable:
            raise TimeoutError("STS down")
        return ScopedCapability(
            secret_value="test-only-downscoped-token",
            audience=kwargs["audience"],
            tenant_id=(
                "tenant-b" if self.wrong_scope else kwargs["tenant_id"]
            ),
            report_id=kwargs["report_id"],
            action=kwargs["action"],
            expires_at=self.now + timedelta(seconds=45),
        )


class FakeClient:
    def __init__(self):
        self.calls = []

    def fetch_report(self, *, capability, tenant_id, report_id):
        self.calls.append((capability, tenant_id, report_id))
        return b"synthetic report fixture"


def fixtures():
    now = datetime.now(timezone.utc)
    job = ReportJob(
        "job-7", "report-42", "tenant-a", "alice", "AUTHORIZED"
    )
    principal = VerifiedPrincipal("alice", "tenant-a", True)
    return now, job, principal


def build(job, now, policy=None, issuer=None):
    issuer = issuer or FakeIssuer(now)
    client = FakeClient()
    coordinator = ExportReportCoordinator(
        FakeRepo(job), policy or FakePolicy(), issuer, client,
        workload_id="report-worker",
    )
    return coordinator, issuer, client


def test_only_new_scoped_capability_reaches_downstream():
    now, job, principal = fixtures()
    coordinator, issuer, client = build(job, now)
    result = coordinator.execute(principal, job.job_id, now=now)
    assert result == b"synthetic report fixture"
    assert len(client.calls) == 1
    capability, tenant, report_id = client.calls[0]
    assert capability.audience == "report-data-api"
    assert (tenant, report_id) == ("tenant-a", "report-42")
    assert issuer.requests[0]["ttl_seconds"] == 60
    assert issuer.requests[0]["workload_id"] == "report-worker"


def test_cross_tenant_job_is_rejected_before_issuer():
    now, job, _ = fixtures()
    attacker = VerifiedPrincipal("mallory", "tenant-b", True)
    coordinator, issuer, client = build(job, now)
    try:
        coordinator.execute(attacker, job.job_id, now=now)
        assert False, "Cross-tenant request must be denied"
    except AccessDenied:
        pass
    assert issuer.requests == []
    assert client.calls == []


def test_policy_and_sts_failure_do_not_fallback():
    now, job, principal = fixtures()
    for policy, issuer in (
        (FakePolicy(allowed=False), FakeIssuer(now)),
        (FakePolicy(unavailable=True), FakeIssuer(now)),
        (FakePolicy(), FakeIssuer(now, unavailable=True)),
    ):
        coordinator, _, client = build(
            job, now, policy=policy, issuer=issuer
        )
        try:
            coordinator.execute(principal, job.job_id, now=now)
            assert False, "Denied/unavailable policy cannot proceed"
        except (AccessDenied, SecurityDependencyUnavailable):
            pass
        assert client.calls == []


def test_issuer_widening_tenant_scope_is_rejected():
    now, job, principal = fixtures()
    coordinator, _, client = build(
        job, now, issuer=FakeIssuer(now, wrong_scope=True)
    )
    try:
        coordinator.execute(principal, job.job_id, now=now)
        assert False, "Wrong-scope capability cannot be used"
    except AccessDenied:
        pass
    assert client.calls == []
```

**Limitations of the example:**

- `ScopedCapability` is only a **data model**, not a real token, and `FakeIssuer` performs no cryptographic signing.
- A real service must use an STS and resource server with matching **signature/issuer/audience/scope validation, replay protection, and authority**, never trusting caller-constructed claims.
- Using `repr=False` reduces leakage when printing the dataclass, **but does not wipe secrets from RAM, tracing, or heap dumps**.
- The example does not handle job lease transactions, idempotency, durable auditing, or in-flight download revocation; design those per threat model.
- Never use `except` to return PERMIT by default; unit tests test pure functions and fakes and do not prove runtime IAM/KMS/DB enforcement.
- A token issued with the right audience and scope must still have **resource permissions checked by Data API**, not rely solely on the coordinator's checks.
- These unit tests are provided as learning material; do not claim they have been executed or replace integration tests.

## 17. Failure Handling and Fail Secure

| Incident | Wrong behavior | Safe behavior |
|---|---|---|
| User credential expired | Substitute service admin token | Require re-auth/refresh per allowed protocol |
| Policy service timeout | Allow "temporary" export | Create no sensitive side effects without PERMIT |
| STS token exchange failure | Forward raw user token to try anyway | Reject/defer job or bounded retry, never widen scope |
| Data API returns 403 | Request admin token and retry | Preserve DENY and investigate via audit |
| Job outlives TTL | Store user's refresh token in queue | Design re-authorization/fresh delegation per job policy |
| Worker compromised | Worker shares root credential with gateway | Separate credentials, bounded scope, fast revocation |
| Token accidentally logged | Simply delete the log line | Treat as compromised credential: rotate/revoke, inspect copies |
| Capability returned with wrong audience | Try using it because signature is valid | Never send to wrong target; check issuer/audience and resource |
| Access revoked mid-job | Continue using infinite ALLOW cache | Enforce revocation delay and policy at execution point |
| Service crashes after commit | Retry directly with stronger credential | Query/idempotency and transaction/outbox; never duplicate side effects |

**Fail secure** does not mean shutting down all public features when STS is down. Non-sensitive public features can continue per policy. However, **failures in credential issuance or permission verification must never turn into new privileges**.

### 17.1. Handling a Credential Exposed Across Multiple Tiers

1. Identify credential type, issuer, audience, scope, TTL, and everywhere it may have been copied.
2. Revoke/rotate via the issuer's capabilities; assess active sessions and valid tokens.
3. Audit logs, queues, DLQs, caches, tracing, backups, and artifacts that recorded the credential.
4. Restrict or block the affected service/workload privileges; avoid keeping shared admin credentials.
5. Analyze downstream access logs and object-level actions to bound impact.
6. Eliminate unnecessary credential forwarding paths and add regression tests.
7. Verify state post-rollout, rather than merely saying "removed the string from source."

Revoking a token in a secret manager does not necessarily invalidate a **copied password/token**. Understand invalidation mechanics at every credential-accepting endpoint.

## 18. Security Test Matrix M01–M28

| ID | Scenario | Expected outcome |
|---|---|---|
| M01 | Browser calls BFF with host-bound session cookie | Only BFF/session endpoint receives cookie; correct actor |
| M02 | BFF receives token targeting another app's audience | Rejected, never forwarded downstream |
| M03 | User password appears in job event | Payload checks detect and block it |
| M04 | Refresh token forwarded to worker | No path exists delivering this token |
| M05 | Gateway forwards raw bearer token across services | Contract/tests detect and block unnecessary forwarding |
| M06 | Customer token sent to Admin API | Admin API rejects wrong audience/purpose |
| M07 | Client sets `X-User`, `X-Tenant`, `X-Is-Admin` | Never treated as verified principal |
| M08 | Backend called directly bypassing gateway | Backend verifies identity and object policy |
| M09 | Workload A uses workload B's credential | IAM/issuer/resource server denies |
| M10 | Authenticated workload calls unauthorized action | DENY, no side effects |
| M11 | Tenant A tries exporting tenant B's report | API/data service denies, zero data leaked |
| M12 | STS issues capability with wrong audience | Coordinator/client and resource server reject |
| M13 | STS issues broader scope/tenant/resource than requested | Overscoped capability rejected; audited |
| M14 | Delegated capability expired or revoked | Cannot be used beyond TTL/revocation policy |
| M15 | Bearer stolen and replayed from elsewhere | Bounded scope/TTL; sender constraint or replay control if required |
| M16 | Message contains `approved=true`, forged token | Worker verifies authoritative job record and assignment |
| M17 | Queue delivers duplicate job | Lease/version/idempotency blocks duplicate effects |
| M18 | User loses permission while job is pending | Handled per defined re-authorization/revocation policy |
| M19 | Worker tries reading signing secret or cloud admin key | IAM/secret policy denies |
| M20 | Worker's DB role can query all tenants | Test flags and restricts role/controls |
| M21 | Secret logged in HTTP tracing or exceptions | Redaction failure caught, handled as incident |
| M22 | JWT/opaque token in URL or query string | Never emitted in routine flows |
| M23 | Token exchange service times out | Never falls back to raw user token or admin token |
| M24 | Data API returns 401/403 | Never "retries as admin"; modifies no data |
| M25 | Staging partner API key calls production | Rejected or never provisioned with that credential |
| M26 | Webhook signing secret reaches unrelated worker | Not mounted/forwarded; dedicated verifier only |
| M27 | Maintenance script uses generic full-privilege credential | Dedicated identity/JIT flow, audited, bounded privileges |
| M28 | Rollback after credential/identity change | Leaves no broad roles, old secrets, or tokens in DLQ/cache |

### 18.1. Evidence Goes Beyond HTTP Status

A test returning `403` **still fails** if:

- Data API already returned data before recording the error.
- The job was already enqueued with the original token.
- The DB modified rows outside the tenant.
- The credential was logged in traces or DLQ messages.
- STS issued an overly broad capability even if the coordinator rejected it.
- The worker still holds KMS/admin rights out of scope via another IAM binding.

For every test, collect: actual identity, **redacted** token audience/scope, request/resource, timestamp, authn/authz result, side effects, audit entries, and state after retry/failover.

### 18.2. Report Template

```text
TEST_ID: M13
ENVIRONMENT: isolated staging with synthetic data
ACTOR: real report-worker workload identity
INPUT: delegation for report-42/tenant-a
FAULT: simulated issuer returns tenant-b scope
EXPECTED: denied, Data API never called
OBSERVED: <fill after running>
STS_POLICY: <verified issuer path + grant>
SIDE_EFFECT: <DB, queue, storage, audit>
RESULT: <PASS/FAIL>
OWNER: <executor>
```

Never record PASS without execution. Never put real raw tokens, passwords, or private keys in test evidence, and never trigger production outages to test revocation.

## 19. Hands-On Case: Multi-Tenant SaaS Report Exporting

An order processing platform must provide per-tenant reports. Current design:

- Browser logs in and stores refresh token in local storage.
- Gateway forwards **raw Authorization header** to Order, Report, and Billing.
- Report API writes the access token into the queue so workers can "run later."
- Workers share the cloud IAM role `platform-admin` and the DB owner password.
- Report-data API verifies only token signature validity, without checking audience.
- Jobs contain caller-passed `tenant_id` and producer-asserted `approved=true`.
- Tokens are printed to traces when queue calls fail.
- When PDP or STS times out, workers use a partner API key stored in `common-secrets`.
- Logout deletes only browser cookies; queued jobs keep using bearer tokens in messages.

### 19.1. Issue Matrix

| Weakness | Damage chain | Fix |
|---|---|---|
| Refresh token in client environment exposed to scripts | XSS/compromised device can mint new tokens | Evaluate BFF or client-appropriate storage matching threat model |
| Authorization header forwarded everywhere | Every service can reuse/replay original credential | Verify at target; service identity + OBO downscoping as needed |
| Token stored inside queue | DLQs/backups/logs become credential stores | Queue carries only job ID / minimal context |
| Worker holds IAM/DB admin | One parser bug affects entire platform | Per-function/tenant workload identities and DB roles |
| Data API skips audience check | Wrong-audience tokens accepted | Verify issuer, audience, scope, TTL, and object permissions |
| `approved=true` from producer | Queue data becomes authority | Verify authoritative job record/grants |
| Token leaked in traces | Trace readers can replay it | Strip credentials from traces, rotate/revoke on exposure |
| STS/PDP timeout → shared API key | Fail open and privilege escalation | Fail secure; bounded retries, queue/defer per policy |
| Logout ignores queued jobs | Old tokens keep working against revocation intent | Define point-in-time revocation semantics and capability limits |

### 19.2. Proposed Design

1. **Authentication tier:** choose host-only BFF/session for web if appropriate, or standard client flow with API-scoped tokens. User credentials are verified only at designated boundaries.
2. **Order API:** uses verified principal to authorize report creation; never emits raw access/refresh tokens internally.
3. **Report API:** creates job record storing tenant, actor, report, policy/approval reference, version, and expiry.
4. **Queue:** carries only job ID and non-sensitive routing metadata; supports idempotency, retries, and retention.
5. **Worker:** dedicated workload identity, claims only assigned jobs; verifies scope and permissions at execution.
6. **STS/delegation:** issues short-lived capabilities with audience `report-data-api`, report/resource scope, and `report:read` action; never shares user bearer tokens.
7. **Data API:** verifies worker/delegation credential, checks tenant, report, and current data permissions.
8. **Database/storage:** enforces IAM/roles and object policies; never uses owner passwords in routine workers.
9. **Audit:** distinguishes original user, workload, job ID, delegated capability ID, and outcome; logs no secrets.
10. **Incidents and rollback:** revoke tokens/roles, inspect caches/DLQs, test re-authorization, leave no bypasses behind.

### Self-Check Questions

**1. If Order API already verified a token, is forwarding the raw token to Report API always wrong?**

Not always wrong, but **it requires valid protocol justification and audience**: Report API must genuinely be an intended resource server, the token must hold appropriate scope, and it must be protected. Automatic pass-through across all services violates minimized sharing.

**2. Is sending `X-User-Id` instead of an access token already safe?**

No. The receiving service must verify origin, integrity, scope, and still enforce resource authorization. Client-supplied headers can be forged.

**3. Does successful workload mTLS allow exporting any report?**

No. mTLS authenticates the peer; it does not grant permission over tenant data or individual reports.

**4. Can a newly minted token with a 1-minute TTL still be replayed?**

Yes. Bearer tokens remain replayable while valid; sender-constrained tokens, one-time grants, detection, rate limits, and scope checks may be needed.

**5. If workers share the DB owner password but code filters by tenant, is that enough?**

No. A code bug or compromised worker can use the credential directly. Separate credentials and reduce privileges.

**6. If STS is unavailable, is forwarding raw user tokens temporarily acceptable?**

Never turn an outage into a bypass path. Fallback policies must maintain or reduce privileges, never silently widen audience or scope.

**7. A job is permitted at 09:00, the user loses access at 09:10, and the worker runs at 09:30: what happens?**

It depends on **documented grant/revocation policy**: either recheck permissions at execution time, or execute an approved bounded grant. Never let stale tokens sitting in queues decide.

## 20. Architecture Decision Record (ADR)

> **ADR-SEC-MS-004 — Do Not Forward Original Credentials Across Processing Tiers**
>
> **Context:** Multiple services share access tokens, DB passwords, and cloud IAM roles; tokens are placed into queues, logs, and partner adapters for convenience.
>
> **Goal:** A compromised service or worker cannot steal or use original credentials platform-wide. User, workload, and delegation identities are separated; every data operation enforces scoped authorization.
>
> **Options:** (A) Forward raw bearer/passwords across all tiers; (B) Stop original credentials at boundaries, using verified context + workload identities; (C) Add token exchange/on-behalf-of and short-lived capabilities for downstreams truly needing delegation.
>
> **Decision:** Adopt B as the baseline, adding C where acting on behalf of a user is required. Keep raw passwords, session cookies, refresh tokens, and broad access tokens out of jobs, logs, generic SDKs, and services outside the token's audience.
>
> **Trust boundaries:** Browser → BFF/API verifies credentials; service-to-service authenticates workloads; STS issues capabilities by audience/scope/TTL; data services check object/tenant permissions; secret manager/KMS stores purpose-bound credentials.
>
> **Failure mode:** When policy, STS, credential broker, or secret manager is unavailable, never fall back to admin tokens or forward original credentials; pause or defer sensitive tasks with controlled error handling.
>
> **Trade-offs:** Adds identity roles, token exchange, job grant protections, expiration, revocation, and auditing; reduces blast radius, resists replay, and strengthens testability.
>
> **Evidence:** Tests M01–M28; runtime IAM/DB roles, credential inventory, HTTP/queue/log redaction checks, cross-tenant access, wrong audience, PDP/STS outages, rollback, and revocation.
>
> **Residual risks:** Compromised issuer, data API skipping object-level policy, stale token caches, secrets leaked in diagnostics, secondary worker privileges, and uninventoried maintenance paths. Assigned owners, review schedule, and runbooks.

## 21. Pre-Release Checklist

- [ ] Inventoried passwords, session cookies, refresh/access tokens, API keys, DB credentials, private keys, and workload identities across all tiers.
- [ ] Diagrammed boundaries for browser, gateway/BFF, API, queue, worker, DB, storage, KMS, partners, and identity provider.
- [ ] Every credential has an owner, audience, purpose, scope, TTL, issuer, and revocation mechanism.
- [ ] Raw `Authorization` headers are not automatically forwarded to all downstreams.
- [ ] Browsers never receive DB/KMS/partner credentials; refresh tokens match client type and threat model.
- [ ] BFF/sessions enforce appropriate cookie scope, `Secure`, `HttpOnly`, `SameSite`, server-side expiration, and CSRF protection.
- [ ] Inter-service identity context has verified provenance, integrity, and clear trust boundaries.
- [ ] Workloads use distinct identities and privileges; never share cloud admin / service account tokens / DB owner credentials.
- [ ] mTLS/JWT provides authentication only; backends check authorization by action/resource/tenant.
- [ ] Delegated credentials/token exchanges bind issuer, audience, actor, workload, action, resource, TTL, and audit per platform capabilities.
- [ ] Downstreams reject wrong-audience tokens or validly signed tokens lacking object permissions.
- [ ] Jobs/queues/DLQs retain only minimal IDs/references; never store raw user passwords, refresh tokens, private keys, or unneeded bearers.
- [ ] Workers verify job records, assignments, status, version, and current permission requirements per policy.
- [ ] Database, object storage, and KMS IAM do not grant broad rights merely because upper app tiers check permissions.
- [ ] Partner API keys and webhook signing secrets are not distributed to every layer; isolated per partner and environment.
- [ ] Logs, traces, error reports, metrics, and backups are audited for credential leakage.
- [ ] Credentials are never placed in URLs/queries, image layers, repos, build caches, or uncontrolled messages.
- [ ] Retries and idempotency never duplicate side effects or escalate privileges on 401/403.
- [ ] Policy/STS DENY, UNKNOWN, or UNAVAILABLE never yields PERMIT; never fall back to admin credentials.
- [ ] Revocation rules cover user logout, role changes, queued jobs, token expiry, and compromised workers.
- [ ] Cross-tenant, audience, workload, service, and resource-scope tests run with real identities.
- [ ] Tests inspect side effects across DB/queue/storage/STS/logs, not just HTTP status codes.
- [ ] Incident response covers tokens leaked in queues/logs, rotation/revocation, and copy verification.
- [ ] ADRs, owners, rollout/rollback plans, and review schedules follow credential-flow changes.

**Key takeaway:** "Do not forward credentials across tiers" does not ban protocol-appropriate token usage. It is the principle of **keeping original secrets or authority from spreading into domains that do not need them**. Authenticate at the proper boundary, pass verifiable context or mint minimal-scope/short-lived capabilities, give every workload its own identity, and check permissions where data is actually used. Doing so shrinks the attack surface and blast radius while preventing an error in a lower-trust tier from becoming system-wide access.
