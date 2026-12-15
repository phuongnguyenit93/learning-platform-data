# Identifying Trust Boundaries in Threat Modeling

A Java/Spring Boot application exposes the API `GET /api/orders/{id}`. The user is logged in and the API gateway has validated the JWT, so the development team assumes requests reaching `order-service` are trustworthy. However, if the service immediately uses `orderId` to fetch data without verifying that the order belongs to the caller, a valid account can still read someone else's order. The problem is not "missing authentication," but that **data or authority crossed a trust boundary without appropriate controls**.

A **trust boundary** is where two zones, components, or contexts **that do not share the same assumptions regarding identity, permissions, control level, or data trustworthiness** communicate with each other. When information or actions cross a boundary, the system must verify the necessary assumptions before deciding how to proceed. Accurately identifying these boundaries is a central task of **threat modeling**.

In the `SECURITY_SECURITY_ASSURANCE` module, we use trust boundaries to connect **threat model → risks → security requirements → security controls → testing/audit → evidence → remediation and re-evaluation**. A boundary line on a diagram is the starting point for asking: **"Who is trusted for what; why, within what scope, and what evidence proves the checks here work?"**

> **Remember:** "Already inside the internal network," "already passed through the gateway," or "within the same application" **do not automatically** make all data, identities, and operations trustworthy. Trust boundaries reflect **shifts in assumptions and authority**, which may or may not align with network boundaries.

## 1. Understanding the Trust Boundary Concept Properly

A **trust domain** can be a set of resources/principals governed by a defined set of policies and control mechanisms. Examples include a user's browser, the gateway execution zone, business processing services, data stores, administrative systems, and third-party services.

A **trust boundary** appears when a data flow or action moves from one context to another where the receiver **cannot implicitly accept one or more assertions from the sender**. Those assertions may relate to:

- **Identity:** which user or workload does the request actually belong to?
- **Authorization:** which specific resources is that identity permitted to act upon?
- **Origin:** did the message/artifact come from a registered and verified source?
- **Integrity:** was the data modified before reaching its point of use?
- **Sensitivity:** is the data allowed to leave the current zone or tenant?
- **Privilege:** is the sender authorized to trigger actions with higher privileges?
- **Time and state:** is the message fresh, non-replayed, and still valid for the current session/context?
- **Intended purpose:** may a token, secret, or permission issued for service A be used at service B?

A trust boundary **does not have to be a firewall, subnet, or physical line**. A boundary can exist **inside a single process**—for example, moving from decoded JWT data to an authenticated identity conclusion, from an authenticated user to accessing another tenant's records, or from regular business code to functionality running with administrative privileges.

### Typical Examples

| Transition Point | What Cannot Be Implicitly Trusted | Checks Typically Needed |
|---|---|---|
| Browser → API | Headers, cookies, parameters, file uploads, and any client-sent data | Authentication, authorization, input validation, rate limiting, and session protection |
| Gateway → service | Any client-spoofable headers, unprotected identity context | Workload authentication, anti-header-spoofing, propagating verified identity over a trusted channel |
| User → order | Permission for `orderId` solely because the caller is logged in | Object-level authorization and tenant isolation |
| Service A → queue → consumer B | Actual producer, content, expiration, and publish permissions | Queue IAM, message authenticity when needed, validation, idempotency |
| Third party → webhook | Self-declared `provider`/event from the client | Signature/MAC, key mapping, freshness, replay protection |
| Application → database | DB account permissions and query parameter validity | Least privilege, parameterized queries, tenant checks, and data isolation |
| Developer → pipeline → production | Who created/changed artifacts, which code/config is allowed to release | Reviews, CI permissions, provenance, approvals, and deploy authorization |
| Service → secrets manager | Workload identity and scope of secrets allowed to be retrieved | IAM, secret scoping, audit logs, rotation, and policy checks |

Crossing a boundary does not mean all data is unusable. It means **the receiver needs a clear basis of trust** before using that data in security decisions.

## 2. Why Identify Boundaries Before Selecting Security Controls?

Without knowing where boundaries are, teams may place controls at the wrong layer or miss a path altogether.

For example, a gateway validates JWTs and blocks unauthenticated requests. However, `order-service` also has a queue consumer processing data export commands that does not pass through the gateway. If the team assumes "all traffic goes through the gateway," they may omit authentication/authorization on the consumer.

Similarly, code might check `role=ADMIN`, yet that role is passed via a header populated by the client. **Checking permissions based on an unverified identity** does not establish a trustworthy boundary control.

Identifying trust boundaries helps teams:

1. Identify **risks of spoofing, tampering, privilege abuse, leakage, and disruption** at each handoff.
2. Establish **who is responsible** for checking and enforcing policy at the boundary.
3. Write **verifiable security requirements** such as "the `X-User-Id` header from the Internet must not be treated as an identity."
4. Place controls at the **actual point of authority**, including side paths, jobs, and consumers.
5. Build **assurance evidence** proving controls operate in a specific version and environment.
6. Re-evaluate when diagrams, infrastructure, identities, trust anchors, or data flows change.

## 3. Sequence for Identifying Trust Boundaries

A practical approach starts with a **Data Flow Diagram (DFD)**: which actors, processes, and datastores exist, and what data flows pass through them.

### Step 1 — Set Scope and Security Objectives

Choose a specific feature or scenario, avoiding putting the entire organization on one diagram. For example:

- **Feature:** view orders via API.
- **Scope:** browser, API gateway, `order-service`, orders database, and asynchronous export flow.
- **Objective:** protect confidentiality of order data and prevent tenant A from viewing/modifying tenant B's data.
- **Assets:** tokens, user identity, orders, `ownerId`, customer information, exported report data, and audit logs.
- **Assumptions:** an IdP issues tokens; workload authentication and IAM configuration are only trusted when backed by evidence of actual configuration.

Clearly state what is **out of scope**, such as payment workflows or other administrative paths. Do not extrapolate conclusions from a narrow DFD to the entire platform.

### Step 2 — List Actors, Processes, Datastores, and Data Flows

| DFD Element | Illustration | Reviewer's Question |
|---|---|---|
| **External entity** | Browser, provider, partner system | Who controls the input and declared identity? |
| **Process** | Gateway, order service, worker | Where is data turned into actions or authorization decisions? |
| **Data store** | Order DB, queue, object storage | Who reads/writes, and how are permissions and data isolated? |
| **Data flow** | HTTP request, JWT, queue event, SQL query | What data traverses it, and what controls protect it? |
| **Trust boundary** | Internet → gateway; user → resource; service → tenant data | At which point do assumptions about origin, permissions, and data change? |

Each flow should specify **direction**, **data type**, **source and destination**, **method/channel**, and **control owner**. A generic arrow "service → DB" is too vague if it is unclear which commands are sent, what permissions the DB role has, and where `tenantId` comes from.

### Step 3 — Partition by Trust Assumptions, Not Just by Subnet

Zones in a DFD can be marked by:

- **Administrative authority:** who can configure, deploy, or modify data in each zone.
- **Identity and authentication method:** browser session, service account, workload identity, certificates, or mTLS.
- **Data and tenant:** public data, sensitive data, tenant A/B, and administrative data.
- **Origin/supply chain:** developer code, dependencies/artifacts from the build system, production workloads.
- **Privilege level:** regular user, customer support, admin, root, or control plane.
- **Environment:** developer workstation, CI, staging, production, external service provider.

Boundaries should generally be placed **where control capability or policy changes**, not at every network hop. If two services share the same cluster but service B can read PII while service A cannot, there is still a boundary around **privilege and data** between them.

### Step 4 — Mark Every Flow Crossing a Boundary

For each flow, ask: "Does any data, identity, or decision originate from a **less-trusted side** and get used by a **more-privileged side**?" Also check the reverse direction: how is sensitive data from a high-privilege zone returned to a less-trusted zone?

Use boundary IDs (`TB-01`, `TB-02`, etc.) to link the diagram to assessment tables, threats, and tests. **Do not treat the "inbound" direction as the only concern**: responses, logs, callbacks, and exports can all carry data across trust boundaries.

### Step 5 — Check Assumptions and Overlooked Paths

Helpful questions include:

- Are there endpoints, health/debug routes, callbacks, cron jobs, or queue consumers bypassing the gateway?
- Does the proxy/gateway **strip** untrusted client headers and **set** trusted identity headers itself, while the service authenticates the gateway/workload?
- Could a token issued for service A be accepted at service B because `aud` is not validated?
- Can a tenant modify `tenantId` or `ownerId` in the URL/body/claim and cause the service to read another tenant's data?
- Does the service send logs, events, traces, or exports containing sensitive data to tools managed by external providers?
- Do CI runners have access to production secrets or deploy directly from untrusted branches?
- When the network drops, the gateway fails, or the secrets manager is temporarily unavailable, does the system "fail open" or "fail closed"?

When the answer is "unknown," record an **assumption/open question** and an owner to verify it. An unverified control is an investigation gap, not a basis to assume safety.

## 4. Illustrative DFD: Order Management Application

```mermaid
flowchart LR
    subgraph Z1["TB-01: Client / Internet Zone"]
        U["User + Browser"]
    end
    subgraph Z2["Gateway / Edge Zone"]
        GW["API Gateway"]
    end
    subgraph Z3["Application / Workload Zone"]
        SVC["Order Service"]
        WORKER["Export Worker"]
    end
    subgraph Z4["Sensitive Data Zone"]
        DB[("Order Database")]
        STORE[("Export Storage")]
    end
    subgraph Z5["Asynchronous Flow Zone"]
        QUEUE[("Export Queue")]
    end
    U -- "JWT + orderId" --> GW
    GW -- "Verified identity context + request" --> SVC
    SVC -- "Read order by ownership" --> DB
    SVC -- "Create export request" --> QUEUE
    QUEUE -- "Event / job" --> WORKER
    WORKER -- "Read tenant-scoped data" --> DB
    WORKER -- "Write export file" --> STORE
    STORE -. "Controlled download link" .-> U
```

**How to read the diagram:** The `subgraph` blocks represent **zones with different trust assumptions**; arrows are flows requiring analysis at zone crossings. The label `TB-01` in the figure indicates the less-trusted client zone; in the table below, each **zone crossing point** is assigned its own boundary ID. This is a logical diagram for discussion, **not a description of verified security configuration of a real system**.

| Boundary ID | Boundary-Crossing Flow | Assumption to Verify | Risk if Ignored |
|---|---|---|---|
| `TB-01` | Browser → gateway | Token validity, untrusted request, unknown sender resource permissions | Identity spoofing, malicious input |
| `TB-02` | Gateway → service | Service identifies trusted gateway/workload; identity context cannot be forged | Header spoofing, unvalidated JWT, privilege confusion |
| `TB-03` | User identity → order resource | Principal has permission for the **exact object** and **exact tenant** | BOLA, cross-account data reading |
| `TB-04` | Service → DB | Least-privilege DB account; queries constrained by owner/tenant; injection controls | Logic bypass, mass data leak/modification |
| `TB-05` | Service → queue → worker | Jobs originate from authenticated sources, data validated, replay protection and context binding | Forged exports, privilege escalation via consumer |
| `TB-06` | Worker → export storage → user | Tenant-correct files, no PII leakage, scoped download links and access controls | Data exposure via storage, signed URLs, or cache |

Boundaries can be **nested**. For example, `TB-03` is a **resource-permission** boundary inside `order-service`, not a separate network connection. This is why a DFD showing only subnets often misses the most critical logical risks.

## 5. Threat Analysis at Trust Boundaries Using STRIDE

STRIDE is a way to ask questions across six threat categories: **Spoofing, Tampering, Repudiation, Information Disclosure, Denial of Service, Elevation of Privilege**. Not every category applies equally to every component; use them to guide thinking at the **right flow and right boundary**, rather than turning them into a mechanical checklist.

| STRIDE | Question at the Boundary | Example in the Order System |
|---|---|---|
| **S — Spoofing** | Can an actor assert they are a trusted user/service? | Client sends `X-User-Id: admin` |
| **T — Tampering** | Can data/claims/jobs be altered before use? | Modifying `tenantId`, `amount`, or payload in the queue |
| **R — Repudiation** | Is there sufficient evidence to trace sensitive actions? | Missing logs of principal and export-link issuance events |
| **I — Information Disclosure** | Does confidential data flow to an unauthorized party? | Viewing another tenant's order or downloading their export file |
| **D — Denial of Service** | Can a low-privilege party exhaust resources or block critical zones? | Submitting numerous large export jobs overwhelming workers/storage |
| **E — Elevation of Privilege** | Can a request/job trigger actions exceeding granted permissions? | Regular account creating administrative data export jobs |

### Example Boundary Analysis

At `TB-05` (queue → export worker):

1. **Data crossing:** `jobId`, `tenantId`, filter list, requester identity, and export type.
2. **Sender:** `order-service` or an approved producer.
3. **Receiver:** worker capable of reading multiple orders and writing files to storage.
4. **Assumptions to clarify:** queue IAM restricts producers, consumer trusts only verified fields, source and tenant are bound to the job in the database.
5. **Threat:** an actor with queue publish access submits a job with `tenantId=B` or reuses a valid `jobId`.
6. **Impact:** disclosure of tenant B's data or writing sensitive files downloadable by regular users.
7. **Controls:** restrict publish/consume permissions, look up job from a trusted datastore by ID, verify requester permissions, idempotency, quotas, and file download authorization.
8. **Evidence:** IAM policies, code review, tests for forged/wrong-tenant/duplicate jobs, production config verification, and audit logs.

A useful conclusion is not "the queue is inside the VPC so it is trusted," but rather "**producers are authenticated and authorized**, the worker **does not independently trust `tenantId` from the payload**, and tests show invalid jobs do not generate exports."

## 6. Do Not Confuse Trust Boundaries with Infrastructure Layers

### 6.1. Network Boundaries vs. Identity Boundaries

TLS can protect transport and authenticate endpoints as configured, but **it does not by itself prove the end user is authorized** for a resource. Conversely, properly checked application permissions do not replace transport protection when transmitting sensitive data.

For instance, mTLS authenticates the service calling `order-service`; the receiving service must still check whether that workload is allowed to invoke the data export function. An authenticated service could be compromised, have a bug, or be over-privileged.

### 6.2. Authentication Boundaries vs. Authorization Boundaries

After verifying a JWT, the server may trust a set of claims according to appropriate criteria such as issuer, audience, expiration, and signature. However, `sub=user-A` **does not prove access rights to `order-42`**. Access decisions require additional data and policy evaluation at the resource layer.

Do not use client-supplied `X-Tenant-Id` as the source of truth for tenant identity unless matched against a verified identity and permission scope. Especially in multi-tenant systems, queries should bind `tenantId` close to the data; depending on architecture, row-level security and cross-tenant testing may also be needed.

### 6.3. Control-Plane Boundaries vs. Data-Plane Boundaries

Anyone permitted to modify IAM policies, pipeline configurations, secrets, gateways, or databases can affect the security of many transactions. The path from developer/CI to production is a **trust boundary of system-change authority**, even though it does not carry regular business requests.

Control who can modify pipelines, who can approve releases, how builds establish provenance, which artifacts are deployed, and whether production secrets are exposed to untrusted branches or runners.

### 6.4. Data Lifecycle Boundaries

Data can move from databases to caches, queues, analytics, logs, partners, and backups. Every transfer to a **different owner, access group, or protection policy** is a moment to review the boundary. Deleting data in the primary database does not necessarily delete it from exports or backups; file download permissions must also be protected independently of file creation permissions.

## 7. Java/Spring Boot Example: Designing Controls Right at the Boundary

Suppose `order-service` provides an order-reading API and users can modify `orderId` in the URL. The security requirement is:

> `SEC-ORDER-01`: authenticated users may only receive order data belonging to their tenant and permission scope; unauthorized users receive no data.

One service-layer implementation pattern is **binding the query to a trusted principal**, instead of accepting a client-supplied `tenantId`:

```java
import java.util.Optional;

record PrincipalContext(String userId, String tenantId) {}
record Order(String id, String tenantId, String ownerId) {}

interface OrderRepository {
    Optional<Order> findByIdAndTenantIdAndOwnerId(
            String id, String tenantId, String ownerId);
}

final class OrderReader {
    private final OrderRepository repository;

    OrderReader(OrderRepository repository) {
        this.repository = repository;
    }

    Order readOwnOrder(String orderId, PrincipalContext principal) {
        if (orderId == null || orderId.isBlank()
                || principal == null
                || principal.userId() == null
                || principal.userId().isBlank()
                || principal.tenantId() == null
                || principal.tenantId().isBlank()) {
            throw new SecurityException("Access denied");
        }

        return repository.findByIdAndTenantIdAndOwnerId(
                        orderId, principal.tenantId(), principal.userId())
                .orElseThrow(() -> new SecurityException("Access denied"));
    }
}
```

In a real application, `PrincipalContext` must be constructed from a **verified authentication context** (e.g., a token whose signature, issuer, audience, expiry, and relevant conditions were checked) via server-controlled code. Simply renaming a variable to `PrincipalContext` does not make the data trustworthy.

If `PrincipalContext` is built from the request body or self-declared headers, the boundary can still be bypassed. Additionally, a service must check other endpoints, export flows, caching, administrative actions, and data-layer permissions. Filtering by `ownerId` as shown illustrates only **one read path** and may not fit legitimate administrative roles; real access rules must be designed per policy.

### Boundary-Aligned Negative Testing

Using JUnit 5/Mockito to illustrate that the query uses the received identity and tenant, rather than fetching another tenant's data:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.*;
import java.util.Optional;
import org.junit.jupiter.api.Test;

class OrderReaderTest {
    @Test
    void returnsOnlyOrderOfAuthenticatedOwnerAndTenant() {
        OrderRepository repository = mock(OrderRepository.class);
        when(repository.findByIdAndTenantIdAndOwnerId(
                "o-42", "tenant-A", "user-A"))
                .thenReturn(Optional.of(new Order(
                        "o-42", "tenant-A", "user-A")));

        Order actual = new OrderReader(repository)
                .readOwnOrder("o-42",
                        new PrincipalContext("user-A", "tenant-A"));

        assertEquals("tenant-A", actual.tenantId());
        verify(repository).findByIdAndTenantIdAndOwnerId(
                "o-42", "tenant-A", "user-A");
    }

    @Test
    void deniesAnotherUserOrTenant() {
        OrderRepository repository = mock(OrderRepository.class);
        when(repository.findByIdAndTenantIdAndOwnerId(
                "o-42", "tenant-B", "user-B"))
                .thenReturn(Optional.empty());

        assertThrows(SecurityException.class, () ->
                new OrderReader(repository).readOwnOrder(
                        "o-42", new PrincipalContext("user-B", "tenant-B")));
    }

    @Test
    void deniesMissingPrincipal() {
        OrderRepository repository = mock(OrderRepository.class);
        assertThrows(SecurityException.class, () ->
                new OrderReader(repository).readOwnOrder("o-42", null));
        verifyNoInteractions(repository);
    }
}
```

These tests **illustrate behavior at the unit level with mocks**. To prove the boundary in a real product, add **integration tests** with real authentication sources, verifying token-to-principal mapping, real DB queries, API response policies, and all related data-reading paths.

An integration assessment matrix may include:

| Case | Expectation | Evidence to Retain |
|---|---|---|
| Valid token, matching user/tenant, and matching order | Returns data within proper scope | API test, DB fixture, and build record |
| Valid token but `orderId` belongs to another user | Does not return order data; response follows API contract | Negative integration test, response payload check |
| Token belongs to tenant B, order ID belongs to tenant A | No cross-tenant data disclosure | Cross-tenant integration test |
| Expired JWT, wrong `aud`, or invalid signing source | Rejected prior to resource processing | Security filter/gateway test and issuer/audience configuration |
| Client sends spoofed `X-User-Id` or `X-Tenant-Id` | Header cannot alter verified identity/tenant | Spoofing test through gateway and service |
| Calling service via side path bypassing gateway | Still cannot bypass protection policy | Internal/queue path test, network, and workload IAM |
| Cache contains another tenant's data | Does not return wrong tenant's data | Cache-key/authorization test |
| IdP or policy source failure | Does not allow unauthorized operations by default | Failure-mode test |
| Export or batch order-reading endpoint | Policy applied consistently | Job test, object storage, and download authorization |

Evidence must record **commit, build, environment, configuration, timestamp, and test criteria**. A "test passed" log unlinked to a release is insufficient to conclude production protects the boundary as tested.

## 8. Recording Trust Boundaries in a Boundary Register

A DFD provides the big picture, while a **boundary register** turns boundary lines into tracked items with owners, controls, and evidence. Below is an **illustrative template** for `TB-03`, not an actual test record:

```yaml
boundary_id: TB-03
name: "Authenticated principal -> order resource"
system: "order-service"
scope: "GET /api/orders/{id}"
from_context:
  source: "Authenticated API caller"
  trusted_claims: ["validated_user_id", "validated_tenant_id"]
to_context:
  target: "Order domain data"
  elevated_capability: "Read order content"
assets: ["order_details", "customer_data"]
threats:
  - id: TH-ORDER-01
    category: "Information Disclosure / Elevation of Privilege"
    scenario: "Caller reads an order owned by another user or tenant"
requirement_ids: ["SEC-ORDER-01"]
control_ids: ["CTRL-ORDER-OWNER-CHECK"]
control_owner: "<team>"
assumptions:
  - "Principal is derived from verified authentication context"
  - "Owner/tenant columns match the authoritative data model"
evidence:
  unit_test: "<ci-run-url>"
  integration_test: "<integration-test-report-url>"
  review: "<review-url>"
  deployment: "<release-id>"
limitations:
  - "Export worker and cached responses assessed separately"
status: "<ASSESSMENT_PENDING_OR_VERIFIED>"
reassessment_triggers:
  - "New read endpoint, auth mapping or multi-tenant data flow"
```

Useful fields in a minimal register:

- **Boundary ID / source / destination:** unique identifier and traversing flow.
- **Trust assumption:** what is trusted, verified by which component, and relying on which trust anchor.
- **Data / operation / asset:** what data and actions could be impacted.
- **Threat and risk IDs:** violation scenarios if assumptions break.
- **Security requirement and control IDs:** what behavior must be assured and where controls reside.
- **Control owner:** team responsible for implementing and operating the control.
- **Evidence:** assessment method, raw results, version/environment, and limitations.
- **Residual risk / exception:** open gaps, owner, authority, and review deadline.
- **Reassessment trigger:** when the boundary or conclusion must be reviewed.

## 9. From Boundary to Security Assurance Case

A trust boundary is not itself security evidence. It helps create **verifiable claims**.

| Component | Illustration |
|---|---|
| **Risk** | `RISK-ORDER-01`: users access unauthorized order data via API or side flows |
| **Claim** | `CLAIM-ORDER-01`: order data is returned only to authorized principals within assessed flows |
| **Argument** | Every data read path authenticates identity, verifies tenant and owner, and enforces permissions right at the boundary crossing |
| **Controls** | Token validation, workload identity, object-level authorization, data access policy, audit logging |
| **Evidence** | Reviewed DFD, code review, API/queue/cross-tenant tests, production configuration, verification logs |
| **Limitations** | Untested flows, special configurations, and assumptions lacking sufficient evidence |
| **Decision** | Scoped conclusion, finding remediation plan, and authorized residual risk decision-maker |

```mermaid
flowchart LR
    B["TB-03: Principal -> Order"] --> T["TH-ORDER-01: Cross-tenant read"]
    T --> R["RISK-ORDER-01"]
    R --> Q["SEC-ORDER-01: Only authorized read"]
    Q --> C["Control: owner + tenant policy"]
    C --> E["Tests + review + deployment evidence"]
    E --> A["Scoped assurance claim"]
    A --> F["Finding / gap if evidence missing"]
    F --> C
```

At the assurance assessment step, asking **"does a security control exist?"** is not enough. You must also ask **"is the control placed at all boundary crossings in scope; does it operate on the target release and production configuration?"**

When a claim is insufficiently supported, the appropriate conclusion may be **insufficient evidence** or **criteria not met**, along with limitations and residual risk. Do not mark it `PASS` simply because all current unit tests are green.

## 10. Reviewing Commonly Overlooked Boundaries

### 10.1. Reverse Proxies and Identity Headers

A backend may receive `X-User-Id`, `X-Role`, or `X-Forwarded-For` added by a proxy. If Internet clients can also send these headers and the backend trusts them unconditionally, **header spoofing** can cross the boundary.

Design checks must verify that the proxy strips untrusted headers, sets trusted headers per policy, blocks direct backend access, and that the backend appropriately authenticates the origin/context. Depending on the environment, signed tokens or explicit identity propagation mechanisms may be used. Do not assume `X-Forwarded-For` is trustworthy without a configured proxy trust chain.

### 10.2. Queues, Event Buses, and Asynchronous Processing

A message broker does not make payloads trustworthy by default. A legitimate producer can still generate bad data or be compromised; consumers often hold privileges exceeding the original requester.

Controls to consider include producer/consumer IAM, schema validation, binding jobs to verified origins, object-level authorization at execution time, least-privilege access, freshness/replay/idempotency, and audit logging. When events traverse multiple queues, each step must preserve or re-verify critical attributes.

### 10.3. Multi-Tenancy, Shared Data, and Caches

A boundary between tenant A and tenant B exists even when both share the same DB, service, process, and subnet. A cache key missing `tenantId`, an improperly filtered query, or overly broad object storage permissions can cross the boundary without traffic ever "going to the Internet."

To evaluate, test tenant A/B with identical IDs, inspect query indexes/rules, storage authorization mechanisms, and all export/batch paths. For sensitive data, tenant controls should consider defense-in-depth at both the DB and application layers depending on architecture.

### 10.4. Webhooks and External Providers

A webhook self-declaring `provider=trusted` does not prove its origin. If HMAC or digital signatures are used, verify proper key mapping, signed payload scope, timestamps, event IDs, and business execution permissions. TLS protects the connection and authenticates the server as configured, but may be insufficient to authenticate message origin through intermediaries.

Testing should cover missing/invalid signatures, payload modification, using another tenant's key, replays, and mismatched transaction contexts. Do not treat "MAC valid" as proof that an account was paid when amounts and statuses still need reconciliation.

### 10.5. CI/CD and the Software Supply Chain

A trust boundary emerges when code, dependencies, or builds from mutable sources become artifacts authorized to run in production.

Questions include: who can edit pipelines; do workflows on forks/branches receive secrets; can artifacts be traced to reviewed commits; who signs/approves releases; are runner identities and permissions protected; can production environment configurations be controlled from untrusted sources?

**Artifact provenance** and release permission controls provide critical evidence, though a valid artifact signature does not prove the code inside has no vulnerabilities.

### 10.6. Logs, Telemetry, and Analytics/Training Data

Logs can contain tokens, PII, or transaction details. Forwarding logs to analytics systems, storage buckets, or third-party services crosses a data boundary. Control masking, retention, access permissions, processing regions, and log edit/delete protections. Auditors also need to know whether logs are complete and tamper-protected before relying on them as evidence.

## 11. Detecting Flawed Boundaries: Example Finding and Remediation

Suppose during a DFD review, the team discovers `export-worker` reads data using `tenantId` taken directly from the queue payload. A technical account permitted to publish to the internal queue could set an arbitrary `tenantId` and instruct the worker to export data. This is a gap at `TB-05`, because the worker **elevated input data into authority to read sensitive data**.

A good finding should include:

| Element | Illustration |
|---|---|
| **Finding ID** | `F-TB05-01` |
| **Criteria** | Every export job must bind to an authenticated/authorized requester and tenant |
| **Condition** | Consumer trusts `tenantId` from queue payload without cross-checking a trusted source |
| **Evidence** | Code review, producer IAM config, cross-tenant job test in an authorized environment |
| **Risk / impact** | Cross-tenant data reading and export; potential PII exposure |
| **Root cause** | Missing trust revalidation at queue → worker point; requires full confirmation via investigation |
| **Owner** | Worker team and queue/IAM management team |
| **Proposed remediation** | Restrict producers, look up approved jobs from trusted datastore, enforce tenant/owner binding, check export download permissions |
| **Verification** | Tests for forged jobs, cross-tenant, replay, queue permission checks, and actual deployment |
| **Residual risk** | Other export features unassessed; reassessment schedule |

The development team can fix the worker to accept only `jobId` and query a job record with confirmed origin, requester, and tenant, while restricting producer/consumer IAM and applying idempotency. However, **fixing one consumer does not prove other export flows are safe**. The DFD, boundary register, tests, and release-tied evidence must be updated.

If the risk cannot be fully resolved before release, document temporary mitigations, impact scope, owner, deadline, and risk acceptance by the appropriate authority. Implementers should not mark a finding `VERIFIED` solely because a PR was merged.

## 12. Embedding Trust Boundary Identification into SDLC and Operations

Trust boundaries shift when adding APIs, services, tenants, providers, or authentication mechanisms. Therefore, threat modeling and assurance must occur **during design, change, and operations**, not only at project kickoff.

| Timing | Work to Perform | Appropriate Evidence |
|---|---|---|
| **Feature design** | Build DFD, mark trust domains and boundary crossings, identify risks/controls | Versioned DFD, threat list, risk IDs, assumptions |
| **Architecture review** | Challenge assumptions on identity, tenant, privilege, queues, providers, and data | Review record, design decisions, threat-to-control mapping |
| **PR / Coding** | Verify code enforces permissions at boundaries, add negative tests for bypass paths | PR, test report, commit, code review |
| **CI / Pre-release** | Test primary and side paths; reconcile gateway/IAM/DB config against assumptions | CI run, verified config, artifact/release ID |
| **Production** | Monitor anomalies, auth failures, cross-tenant access, duplicate or rogue jobs | Protected logs/alerts, operational reports |
| **Post-incident / major change** | Update DFD, re-verify affected claims and controls | Incident review, retest, revised risk register and assurance case |

Changes that should trigger boundary review include:

- Adding or removing gateways, APIs, consumers, queues, caches, or datastores.
- Changing IdP mechanisms, JWT claims, audience, mTLS, or trust anchors.
- Changing IAM, service account permissions, admin roles, or user-to-tenant mapping.
- Moving data to a new provider, storage region, or environment.
- Changing pipelines, deploy permissions, runners, or how artifacts are built/verified.
- Detecting incidents involving impersonation, BOLA, SSRF, tampering, or data leakage.

### Tracking Metrics in an Assurance Program

The following **governance** metrics can be used:

1. Percentage of critical data flows with explicitly documented trust boundaries and control owners.
2. Percentage of high-risk boundaries with negative tests and valid deployment evidence.
3. Number of unverified assumptions or overdue reviews.
4. Number of findings caused by missing authorization or trust propagation at boundaries, along with time to retest.
5. Percentage of architectural changes with updated DFDs and boundary assessments prior to release.

These metrics measure **coverage and traceability**, not directly "how secure the system is in percentage." A DFD with plenty of arrows that omits an actual debug/export flow can still lead to wrong conclusions.

## 13. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "A trust boundary is just a firewall/VPC." | Boundaries also exist between identities, privileges, tenants, data, and pipelines even on shared infrastructure |
| "Internal services are always trustworthy." | Workload identity/permissions, config, and payloads still require contextual verification |
| "A decoded JWT means an authenticated user." | Decoding is not verification; signature, issuer, audience, expiry, and relevant policies must be checked |
| "Successful login means access to any `orderId`." | Authentication does not replace object-level authorization and tenant isolation |
| "Data passing through the gateway is completely trusted." | Gateways may not enforce resource-level checks; side paths or header spoofing can still bypass them |
| "Having mTLS makes forging business commands impossible." | mTLS authenticates peers/channels as configured; command authorization and payload validity must still be checked |
| "Internal queues do not need payload checks." | Workers may hold greater privileges than producers; payloads and contexts must be authenticated/validated |
| "Drawing a diagram provides assurance." | Diagrams are models; controls, tests/audits, and version-tied evidence are needed |
| "One passing test case proves all boundaries are secure." | Scope/limitations, side paths, and post-test changes must be stated |
| "A merged fix ends the risk." | Deployment verification and retesting, plus updating DFD, findings, and residual risk are required |

## 14. Trust Boundary Identification Checklist

When analyzing a new feature or reviewing a running system, check:

- [ ] **Scope:** feature, assets, data, environments, tenants, and security objectives are clearly stated.
- [ ] **DFD:** includes external entities, processes, datastores, primary/side flows, and data directions.
- [ ] **Trust domains:** partitioned by manageability, identity, privilege, tenant, and sensitivity, not just network.
- [ ] **Boundaries:** every change in assumptions is marked; assigned IDs and owners.
- [ ] **Threats:** uses STRIDE/threat scenarios, reviewing both data directions and privileged actions.
- [ ] **Trust assertions:** knows precisely which source is trusted, through which control and trust anchor.
- [ ] **Authentication vs. authorization:** verifies both identity origin and resource/tenant permissions.
- [ ] **Asynchronous/alternative paths:** considers queues, jobs, caches, webhooks, exports, admin/debug, and direct service calls.
- [ ] **Controls:** requirements have pass criteria, are enforced at the right boundaries, and fail safely.
- [ ] **Evidence:** includes negative tests, code/config reviews, and results tied to commit/build, environment, and timestamp.
- [ ] **Findings:** gaps recorded with risk, impact, owner, remediation, verification, and limitations.
- [ ] **Reassessment:** triggers defined for changes in architecture, permissions, identity, partners, incidents, or data.

**Key takeaway:** Identifying trust boundaries means identifying **where data, identities, or authority move from one context to another with different trust assumptions**. At each such point, the team must ask concrete threat questions, prove appropriate security controls, and explicitly record limitations. When trust boundaries are linked to **risk → requirement → control → test/audit → evidence → remediation → re-evaluation**, threat modeling becomes a substantive part of a **continuous security assurance** program.
