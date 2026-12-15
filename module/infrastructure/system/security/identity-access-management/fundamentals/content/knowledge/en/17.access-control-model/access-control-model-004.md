# Centralized authorization

## 1. What problem does centralized authorization solve?

Centralized authorization is an organizational approach in which applications rely on a unified policy source or centrally governed decision mechanism. The goal is to prevent each service from interpreting a business rule differently while enabling controlled policy updates, verification, and explanation of access rights.

Suppose a platform has a document service, an invoice service, and a report-export service. A user is suspended in the organization, yet the document service checks live membership status, the invoice service trusts a role inside an old token, and the report service contains a hardcoded exception list. The system has no consistent answer for whether that person is still permitted to access data.

Centralized authorization helps standardize how conditions such as active membership, tenant boundaries, resource rights, and MFA requirements are described and evaluated. However, putting policies in one place does not automatically guarantee every access path is protected.

Applications still must identify the caller, action, and actual target object correctly, supply trustworthy inputs, and enforce the outcome before allowing operations to proceed.

```text
Caller + action + resource + trustworthy context
    -> centrally governed policies
    -> authorization decision
    -> enforcement where the resource is protected
```

In this article, the B2B document platform is a custom illustrative example. API names, JSON schemas, and sample code are not the default contracts of OPA, Cedar, XACML, or any specific IAM service.

## 2. “Centralized” has multiple meanings

### 2.1. Centralized policy administration

A responsible team manages policies through a common workflow: ownership, versioning, testing, approval as required, and release mechanics. Multiple services may receive the same policy bundle or the portions scoped to them.

Decisions can still be computed inside the application process or a nearby agent. Thus, centralized administration does not mean every request must make a network call to a single central server.

### 2.2. Centralized decision evaluation

Services send requests to a shared authorization service. That service evaluates policies and returns decisions. This is the remote PDP — Policy Decision Point — model.

A logical service can have multiple replicas, deployment regions, or tenant partitions. Being “centralized” in decision responsibility does not require a single process or single host.

### 2.3. Distributed enforcement across multiple points

Documents are returned by the document service; invoices are updated in the invoice service; exports are produced by report workers. Each place executing an operation must protect its own access paths.

```text
Centrally governed policies
    does not mean
only a single gateway checks permissions and every backend service is implicitly trusted.
```

OPA describes logically centralized policy management paired with engines placed close to applications for distributed decisions and enforcement in [Management APIs and Architecture](https://www.openpolicyagent.org/docs/management-introduction). This distinction matters when evaluating architecture rather than just counting authorization servers.

### 2.4. Distinct from centralized authentication

SSO or a centralized identity provider lets applications authenticate identities through a unified mechanism. That alone does not decide which documents a user may read, which invoices they may approve, or to whom they may grant access.

A valid token can be an input to authorization. It is not proof that every operation requested by the token holder is permitted. Roles, groups, or memberships inside a token must also be interpreted with proper scope and freshness.

## 3. Logical roles to distinguish

| Role | Responsibility in the example |
|---|---|
| Policy administration | Authoring, testing, versioning, and publishing policies |
| PDP — Policy Decision Point | Evaluating requests against policies and relevant data |
| PIP — Policy Information Point | Supplying identity, membership, resource, or environmental attributes |
| PEP — Policy Enforcement Point | Allowing or blocking operations per valid decisions and enforcement conditions |
| Identity source | Authenticating principals and supplying identity facts per contract |

These roles divide responsibilities. One service may fulfill several roles; one role may span multiple components. There is no need to spin up extra microservices merely so each acronym gets its own process.

In the Zero Trust model of [NIST SP 800-207](https://nvlpubs.nist.gov/nistpubs/specialpublications/NIST.SP.800-207.pdf), decision and enforcement components are also separated. Structural details in Zero Trust do not mean every application must copy those components verbatim.

Decision and enforcement are two distinct responsibilities:

```text
PDP: Lan is permitted to READ document:doc-701 under the provided context.
PEP: Return doc-701 content to Lan only while that decision still applies.
```

A PDP cannot stop a repository from being invoked via another unguarded path. Nor may a PEP flip Deny to Permit because the caller “looks like an admin”.

## 4. Three common deployment patterns

| Deployment pattern | Where decisions are computed | Design considerations |
|---|---|---|
| Remote authorization service | A service called over the network by multiple applications | Latency, availability, API protection, and per-caller scope |
| Nearby agent or sidecar | A process on the same host or deployment unit as the app | Policy distribution, local data, and version skew |
| Embedded engine or library | Inside the application process | Runtime compatibility, library lifecycle, and policy updates |

All three can use centrally managed policies. They differ in evaluation locality, data distribution, and operational failure modes.

In [OPA deployment guidance](https://www.openpolicyagent.org/docs/deploy), OPA covers both local agents and centralized services along with their latency and availability tradeoffs. No single deployment fits every application.

A remote PDP is convenient when sharing large datasets or supporting diverse runtimes. An engine close to the application avoids a network hop per decision, but distributing new policies and data across instances must be carefully managed.

Do not equate centralized policies with strictly centralized data. Document owners may live in the document database, user status in the identity provider, and sharing relationships in a ReBAC store. The PDP needs a way to consume those facts while respecting their authoritative sources.

## 5. Illustrative architecture with a remote PDP

The example has three business components: a document service, an invoice service, and a report-export worker. They call a shared logical authorization service while enforcing decisions along each business path.

```mermaid
flowchart TB
    P[Policy store and release pipeline] --> D[Authorization service / PDP]
    I[Identity and membership source] --> D
    R[Resource attribute and relation source] --> D
    A[Document service / PEP] -->|Decision request| D
    B[Invoice service / PEP] -->|Decision request| D
    C[Report worker / PEP] -->|Decision request| D
    A --> S1[Document store]
    B --> S2[Invoice store]
    C --> S3[Report store]
```

This diagram illustrates responsibilities. Attribute data need not be pulled directly from sources on every evaluation; it can be passed alongside requests or synchronized according to the contracts described later.

AWS similarly illustrates a centralized PDP paired with API-level PEPs in [Design models for Amazon Verified Permissions](https://docs.aws.amazon.com/prescriptive-guidance/latest/saas-multitenant-api-access-authorization/using-avp.html). The article’s example borrows only the separation of responsibilities and does not assume identical operational behavior.

### 5.1. How does a document read request flow?

```mermaid
sequenceDiagram
    participant U as User
    participant A as Document service / PEP
    participant S as Document store
    participant D as Authorization / PDP
    U->>A: READ doc-701
    A->>A: Authenticate and build context
    A->>S: Fetch scoped metadata
    S-->>A: Owner, organization, version
    A->>D: Subject, action, resource, context
    D-->>A: Decision and validity metadata
    alt Valid permit decision
        A->>S: Read content under checked conditions
        S-->>A: Content
        A-->>U: Permitted data
    else Denied or no valid decision
        A-->>U: Appropriate response
    end
```

The PEP does not send sensitive document content if the policy needs only owner, organization, and classification. The PDP receives only the decision inputs specified by the defined schema.

### 5.2. A gateway lacks full context

A gateway can validate tokens, quotas, and coarse functional access. However, current owner, document state, ACLs, and version may be known only to the document service.

Therefore, multiple check layers with clear scopes can coexist. A gateway forwarding a request does not allow the service to skip object authorization. Conversely, identical evaluations need not be repeated across layers when an enforcement boundary is already guaranteed and proven.

## 6. What does an authorization contract need?

### 6.1. Naming subject, action, and resource

Actions should express business operations such as `document.read`, `invoice.approve`, or `membership.invite`. HTTP methods and route paths alone may fail to distinguish impact levels.

Resources need types and stable identifiers. `document:701` is not `invoice:701`. If IDs are unique only within a tenant, the contract must include tenant in the identifier or a dedicated scope field.

Illustrative JSON request constructed by the backend:

```json
{
  "requestId": "req-5101",
  "schemaVersion": "1",
  "callerService": "document-service",
  "subject": {
    "id": "user-lan"
  },
  "action": "document.read",
  "resource": {
    "type": "document",
    "id": "doc-701",
    "organizationId": "org-a",
    "ownerId": "user-binh",
    "version": "18"
  },
  "context": {
    "organizationId": "org-a",
    "sessionAssurance": "mfa",
    "requestTime": "2026-11-26T03:00:00Z"
  }
}
```

`callerService` in the JSON is descriptive only. The PDP must authenticate the calling service through an implemented mechanism rather than trusting a self-declared name string.

### 6.2. Responses must be explicit enough for the PEP

```json
{
  "requestId": "req-5101",
  "decisionId": "dec-8901",
  "decision": "Permit",
  "policyVersion": "document-policy-23",
  "resourceVersion": "18",
  "reasonCodes": ["EXPLICIT_READ_RELATION"],
  "obligations": [],
  "validUntil": "2026-11-26T03:00:02Z"
}
```

This example uses a very short validity window to illustrate the validity contract; it is not a general TTL recommendation. Some systems use a decision strictly for a single in-flight operation and allow no temporal reuse.

Responses must arrive from the authenticated PDP over a protected channel. `requestId` helps correlate requests and responses; it is neither a signature nor independent authorization proof. Never accept a client-submitted response JSON to bypass server-side checks.

Never infer Permit from HTTP 200 alone. The body may contain Deny, omit `decision`, violate the schema, or carry mismatched types. The PEP must validate the response contract before executing the operation.

## 7. Input data determines policy quality

### 7.1. The PDP cannot tell by itself which facts are true

A policy can be correct yet still authorize wrongly if callers can self-assert `ownerId`, `organizationId`, membership, or session assurance.

In the example, the document service reads `owner` from governed resource data. Identity comes from the verified session. Membership comes from the authoritative identity or relationship store. MFA evidence must reflect verified authentication mechanisms.

Do not forward raw client request bodies to the PDP and assume every field is trustworthy. Introduce a step that constructs authorization inputs strictly from server-verified facts.

### 7.2. Pass inline, look up directly, or synchronize?

| Data provisioning method | Design benefit | Issues to resolve |
|---|---|---|
| PEP sends verified attributes | Business service knows resources well, reducing PDP lookups | How far is the caller trusted; could attributes be forged? |
| PDP looks up from authoritative sources | Centralizes fetching certain attributes | Latency, source failures, query permissions, and cross-service load |
| Synchronize data to PDP or agent | Avoids lookups during evaluation | Sync lag, event ordering, versioning, and revocation |

You do not need one approach for every field. Owner might be passed by the document service, membership looked up or synced, and evaluation time taken from the server.

What must be documented is who owns each attribute, who is allowed to present it, and what staleness is acceptable. When a membership is suspended, the newest policy can still authorize based on stale membership if synchronization has not caught up.

### 7.3. Service identity vs. user identity

When the document service calls the PDP on Lan’s behalf, two principals must be distinguished:

```text
Caller: document-service, authenticated on the PDP call channel.
Subject: user-lan, whom the business request represents.
```

The PDP must know whether that service is permitted to request evaluations for that subject, resource namespace, and action. An internal service should not be allowed to arbitrarily claim to act on behalf of any user in any tenant.

When delegating across multiple services, preserve actor and subject information by design. Do not use a privileged service account to convert every user request into an administrative request.

User tokens also must not be forwarded blindly to every service regardless of audience. Use authentication and delegation mechanisms suited to each hop rather than treating the internal network as proof of permission.

## 8. Java illustration of a PEP validating outcomes

The Java 17 snippet below illustrates an enforcement gate using an abstract client. The client handles PDP authentication, transport security, timeouts, response decoding, and basic schema checks. The code does not implement HTTP or a specific product SDK.

The example supports only Permit without obligations. Responses carrying obligations unsupported by this gate will not allow the operation to run.

```java
import java.time.Clock;
import java.time.Instant;
import java.util.List;
import java.util.Objects;

public final class CentralizedAuthorizationGate {
    enum Decision { PERMIT, DENY, INDETERMINATE }

    record Request(
            String requestId,
            String subjectId,
            String organizationId,
            String action,
            String resourceType,
            String resourceId,
            String resourceVersion) {}

    record Response(
            Request evaluatedRequest,
            Decision decision,
            String policyVersion,
            Instant validUntil,
            List<String> obligations) {}

    interface PolicyClient {
        Response decide(Request request) throws Unavailable;
    }

    static final class Denied extends RuntimeException {}

    static final class Unavailable extends RuntimeException {
        Unavailable(String message) {
            super(message);
        }
    }

    private final PolicyClient client;
    private final Clock clock;

    CentralizedAuthorizationGate(PolicyClient client, Clock clock) {
        this.client = Objects.requireNonNull(client);
        this.clock = Objects.requireNonNull(clock);
    }

    void requirePermit(Request request) {
        Objects.requireNonNull(request, "request");
        Response response = client.decide(request);

        if (response == null
                || !request.equals(response.evaluatedRequest())
                || response.policyVersion() == null
                || response.policyVersion().isBlank()) {
            throw new Unavailable("Invalid authorization response");
        }

        if (response.decision() == Decision.DENY) {
            throw new Denied();
        }

        Instant receivedAt = clock.instant();
        if (response.decision() != Decision.PERMIT
                || response.validUntil() == null
                || !receivedAt.isBefore(response.validUntil())
                || response.obligations() == null
                || !response.obligations().isEmpty()) {
            throw new Unavailable("No usable permit");
        }
    }
}
```

The PEP passes through the gate only upon receiving a qualifying Permit. Null responses, mismatched requests, expired decisions, or unsupported obligations grant no access. The client signals timeouts via `Unavailable`; no branch turns that exception into an allow.

`Request` here must be an immutable snapshot constructed from validated inputs before calling. Echoing the request in the response helps catch mismatched data pairing; it does not replace service authentication or transport integrity.

The gate checks the clock after receiving the response rather than using a pre-call timestamp that could accept a decision that expired while waiting. Distributed systems still need clock-skew policies and appropriate lifetimes; a single timestamp does not guarantee permission data did not change.

The business service must still execute the operation on the exact `resourceId`, scope, and state evaluated. This code does not solve TOCTOU, does not execute obligations, and does not show write-transaction protection.

If the PEP must support obligations such as field masking, implement and test each obligation type explicitly before accepting such responses. Never ignore an obligation merely because the decision is Permit.

## 9. When the authorization service fails

### 9.1. Distinguish permission denial from lacking a valid decision

| Situation | Meaning | Enforcement behavior in the example |
|---|---|---|
| PDP returns a valid Deny | Policy decides not to allow | Block operation |
| PDP returns a valid, qualifying Permit | Usable allow decision exists | Proceed within exact scope |
| Timeout, connection error, or failed PDP authentication | No trustworthy decision yet | Block operation, log operational error |
| Malformed schema or missing decision | No usable result | Block operation, investigate integration contract |
| Permit carries an unsupported obligation | PEP cannot satisfy enforcement condition | Do not execute access |

Fail-closed in this article means not executing the protected operation without a valid Permit. It does not require every failure to return the same HTTP status code or message. Authorization denials and system outages must remain distinguishable in operational observability.

Do not boost success rates with `catch (...) { return true; }`. That turns infrastructure outages into authorization bypasses.

### 9.2. Timeouts and retries must be budgeted

PDP calls need time limits fitting the business request budget. Unbounded retries can cause multiple services to hold connections, threads, or coroutines waiting on an overloaded dependency.

A pure computational check can be retried per contract, though it still adds load and may emit duplicate decision logs. If evaluation triggers side effects such as mandatory audit writes, understand retry semantics and idempotency.

A circuit breaker can stop sending further requests to a failing dependency. It does not grant permissions on behalf of the PDP. When open, processing must still follow the chosen policy: block, or use a pre-designed local decision mechanism that remains valid.

### 9.3. Fallbacks must be valid policies

A local engine or distributed policy snapshot can keep evaluating in certain architectures. However, you must know how long that snapshot remains valid, whether attribute data is fresh enough, and which actions are supported.

Do not invent a fallback where “admins can do everything” when the remote PDP stops responding. If emergency access is required by the product, it needs its own identity, scope, duration, auditing, and activation controls.

## 10. Performance and availability

### 10.1. Latency is not just in the engine

Total authorization time can include input preparation, attribute lookups, network hops, queueing, policy evaluation, and response handling. An engine running a few comparisons in microseconds still produces slow requests if preceded by slow lookups.

```text
Business request time
    includes data access paths and required dependencies,
    within which authorization has its own time budget.
```

Measure end-to-end latency and per-dependency latency, especially high percentiles and queue wait times. Do not naively sum component p99 latencies and treat that sum as the true request p99; measure the real execution path.

Optimizations include connection reuse, placing PDPs near serving regions, minimizing payload size, batching independent checks, or using agents close to PEPs. Each optimization must preserve decision scope.

### 10.2. One business request can trigger many checks

A page displaying 100 documents can generate many evaluations if every row, button, and attachment triggers a separate check. If a request crosses multiple services and each calls the PDP multiple times, check volume can far exceed external request volume.

Batch checks cut network round trips, though they do not automatically guarantee a single consistent snapshot across the batch. List APIs need appropriate permission filtering; do not check one document and assume every item in the list shares the same permissions.

### 10.3. Logical centralization does not mean a single physical point of failure

A remote PDP requires plans for replicas, load balancing, capacity, rate limiting, and recovery. One tenant sending a flood of checks should not deprive other tenants of authorization decisions.

Replicas can also lag on policy versions or attribute data. High availability does not automatically guarantee decisions evaluate the same snapshot. Monitor both service health and served versions.

Do not define readiness solely as “the process is alive”. Readiness must reflect prerequisites for making valid decisions, such as having loaded a valid policy bundle and required data meeting design criteria.

## 11. Consistency, caching, and revocation

### 11.1. Three different kinds of changes

When a user loses access, know where the change occurred:

```text
Policy change: MEMBER is no longer allowed to perform an action.
Attribute change: Lan's membership was suspended.
Relationship change: Lan's READ grant on doc-701 was deleted.
```

Publishing a new policy does not automatically update memberships or ACLs. Conversely, fresh relationship data does not help if an agent still runs an overly permissive old policy.

Within a single request, a resource can also change owner or organization after evaluation. The PEP must bind reads or writes to the checked resource and conditions using versions, transactions, or equivalent mechanisms.

### 11.2. Decision caches must reflect inputs

A cache key with only `subjectId` is too broad. Lan might be permitted to read a document but not update it, or hold different roles across two organizations.

```text
decisionKey may require:
    subject + action + resourceType + resourceId
    + organizationContext + sessionAssurance
    + policyVersion + relevant data revisions
```

Not every system exposes every revision. If checking whether revisions changed requires reading live sources anyway, reassess the cache’s net value. If relying solely on TTL or invalidation events, publish the actual staleness bounds.

Never use a cached Permit beyond grant expiration, session expiration, or policy time bounds. A live cache TTL is not proof that permissions remain valid.

Content caching also does not replace authorization. Having a document in memory does not mean it can be served to any subject; permissions still apply to the exact caller and object.

### 11.3. Centralizing decisions does not create instant revocation

Suppose a membership is suspended in the source store, yet the event takes seconds to reach the PDP. During that window, the remote PDP can still compute decisions from stale data.

Revocation latency spans source updates, event delivery or sync, PDP data refresh, PEP caches, and in-flight operations. Open connections or already-issued download URLs also have lifecycles to consider.

A fresh read from the PDP’s own store only sees data that store has already ingested. It does not make unprocessed events materialize.

Define revocation targets per action. High-risk operations may require fresher data or live checks on certain conditions; less sensitive screens may accept snapshots within a stated contract. This is a reasoned design choice, not one global TTL applied across all rights.

## 12. Governing policies as part of the product

### 12.1. Policies need business owners

Centralizing policies does not mean an infrastructure team must invent every business rule. The document team defines who can share documents; the finance team defines who can approve invoices; the platform team may own the engine, common schema, and release pipeline.

Rights to edit policies, provide attribute data, and deploy PEPs can all alter effective permissions. Know who can change each part and how those changes are verified.

### 12.2. Illustrative release lifecycle

```text
Business requirement
    -> specify behavior and scope
    -> update policy and schema if needed
    -> test permit, deny, and error cases
    -> versioned release
    -> observe decisions and enforcement
    -> expand or roll back version under defined conditions
```

Policy versions must be identifiable in logs and deployment telemetry. Naming a version is insufficient if the content under that version can be mutated silently; identify the actual artifact through the release process.

### 12.3. Schemas and policies must stay compatible with PEPs

Suppose a new policy requires `resource.classification`, while an older service does not yet send that field. If the policy treats a missing value as permissive, it can grant unauthorized access. If it always denies when missing, rollout can disrupt the older service.

You need a concrete transition plan: update callers to send the new field, verify presence and validity, and then enable the policy requiring it. Schema versions or compatibility policy branches can bridge transitions.

Never inject a default like `classification = public` solely to avoid rollout errors, unless that is genuinely the valid business meaning of missing data.

### 12.4. Gradual rollout and rollback

With multiple remote PDP replicas or distributed agents, multiple versions may coexist temporarily. Know which service runs which policy and which behaviors are acceptable during the overlap.

Rolling back a policy does not automatically revert attribute or relationship data changes. If schemas and data were migrated, the older policy may no longer be compatible. Rollback plans must consider policies, inputs, and enforcement paths together.

One policy change can affect many services simultaneously. Uniform updates carry broad blast radius; testing and rollouts must reflect that impact.

## 13. Tenant isolation and protecting the authorization service

### 13.1. Do not let callers pick arbitrary policy scopes

When multiple policy namespaces or tenant policy stores exist, the backend must map the verified tenant to the exact evaluation scope. Never let clients supply an arbitrary policy store ID to use directly.

In a shared-store model, rules must enforce tenant boundaries. In a per-store model, verify which caller may access which store and whether resource data belongs to that scope.

Amazon Verified Permissions describes policy stores as policy containers and requires specifying the store on authorization requests in [policy stores documentation](https://docs.aws.amazon.com/verifiedpermissions/latest/userguide/policy-stores.html). Splitting stores is an implementation choice; separate stores alone do not replace accurate tenant mapping in the application.

### 13.2. Separate decision APIs from administration APIs

An application needing to call check should not necessarily be able to modify or delete policies. Similarly, tenant administrators should manage only the rules the product allows within their tenant.

```text
Decision API: request evaluations within granted scope.
Management API: modify policies, schemas, or configuration.
Data update path: modify attributes and relationships affecting rights.
```

If one credential grants unrestricted access to all three paths, a compromised service could call check and alter conditions to permit itself. Separate permissions by responsibility and protect the policy release path.

### 13.3. Centralizing data requires data minimization

A PDP may observe facts across many applications and tenants. Send only attributes needed for decisions; do not bundle passwords, raw tokens, or full business payloads unnecessarily.

Logs, traces, diagnostics, and policy replicas also require appropriate access controls. Seemingly harmless reason codes can leak organizational relationships or resource existence if returned verbatim in excessive detail to clients.

## 14. Observability across both decisions and enforcement

Centralization simplifies log aggregation, yet a Permit line does not prove data was served properly. Correlate PDP outcomes with actual PEP actions.

Illustrative log:

```json
{
  "requestId": "req-5101",
  "decisionId": "dec-8901",
  "callerService": "document-service",
  "subjectId": "user-lan",
  "action": "document.read",
  "resourceId": "doc-701",
  "organizationId": "org-a",
  "policyVersion": "document-policy-23",
  "decision": "Permit",
  "enforcementOutcome": "SERVED",
  "decisionSource": "remote-pdp"
}
```

Useful metrics include end-to-end latency, timeout rates, invalid response rates, active versions, sync lag, and PEP rejections caused by unmet enforcement conditions.

A spike in Denies could mean a new policy accurately blocked overly broad legacy access, or that inputs went missing. Looking at a single denial count chart is not enough to conclude which occurred.

Distinguish policy Denies from dependency errors and integration bugs. If all three log `access_denied`, operators struggle to know whether to fix permissions, schemas, or data sources.

Decision logs should not contain access tokens, OTPs, secrets, or full resource payloads. When investigating, use identifiers and versions to correlate controlled sources rather than dumping all inputs into one shared log store.

## 15. Testing and migrating from scattered logic

### 15.1. Inventory before replacing mechanisms

Identify every access path: detail APIs, listings, file downloads, exports, background jobs, WebSockets, admin tools, and service-to-service calls.

Also catalog existing permission sources: token roles, database ACLs, team relationships, hardcoded exceptions, and special admin privileges. Do not migrate every exception verbatim into new policies without understanding its intent and scope.

### 15.2. Compare decisions in observation mode

You can feed the same context to the new policy to compare against the current mechanism while keeping the primary enforcement mechanism explicit. Ensure observation neither triggers unintended side effects nor leaks extra data.

Discrepancies between two outcomes do not automatically mean the new policy is wrong. Legacy logic may have been overly permissive; the new policy may also omit a valid grant path. Each discrepancy group needs business-level explanation.

Never `OR` two engines to avoid disruption: `oldPermit OR newPermit` preserves privileges the new policy intends to revoke. A parallel run requires concrete enforcement rules and a migration deadline.

### 15.3. Suggested test matrix

These cases are suggestions for the illustrative design, not reports from running any specific system or SDK.

| Category | Scenario | What to assert |
|---|---|---|
| Scope | Change resource, action, or organization | Decisions from other inputs are not reused |
| Trustworthy data | Client sends owner, role, or MFA itself | Self-declared values are not used as evidence |
| Caller | Service uses unauthorized namespace or subject | Blocked per service-to-service contract |
| Decisions | Valid Permit and Deny | PEP enforces properly and binds to real resource |
| Contract | HTTP 200 with missing or mistyped decision | Does not allow by default |
| Failures | Timeout, PDP auth failure, or open breaker | Creates no bypass path |
| Obligations | Permit with obligation unsupported by PEP | Does not execute non-compliant access |
| Expiration | Response expires while waiting | Expired Permit is not used |
| Rollout | Older caller lacks newly required field | Matches compatibility plan, no silent allow |
| Sync | Membership suspended while replica lags | Meets published revocation bounds |
| Caching | Grant or policy changes while Permit is cached | Invalidated or expired per contract |
| Load | One tenant spikes check volume | Impact on other tenants is bounded |
| Completeness | File download, export, or job calls repository | Does not bypass designed PEP |
| Observability | PDP permits yet write fails | Logs distinguish decision from enforcement outcome |

### 15.4. Controlled enforcement cutover

Once discrepancies are understood, cut over business scopes incrementally to the new policy and monitor outcomes. Define rollback criteria and conditions under which legacy fallback is permitted.

When a scope has fully migrated, leftover legacy checks can cause conflicts or backdoors. Removing them must accompany verification that all access paths use the authoritative mechanism.

## 16. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| Having SSO means having centralized authorization | SSO authenticates identities; action and object rights still require policies |
| Centralized policy requires a single server | Logic and governance can be centralized while running many replicas or agents |
| If the gateway lets it through, the service skips data checks | The gateway may lack owner, state, and real ACL facts |
| A right PDP means the whole system is right | Inputs and PEPs can still be wrong or bypassed |
| HTTP 200 from a PDP means Permit | Must inspect the decision and response contract |
| Fail-closed means every error returns 403 | Blocking the operation and choosing API error codes are separate decisions |
| Short caches mean instant revocation | Sync lag, invalidation, and in-flight operations still exist |
| Policy version alone reproduces every decision | You also need the data and context evaluated at the time |
| Querying the freshest PDP guarantees all sources are fresh | Unsynced data from upstream sources can still be stale |
| Centralizing policies removes business ownership | Each domain still needs owners defining and accountable for permission semantics |

## 17. Self-check exercises

1. A system shares a policy repository while each service runs a local engine. In what respect is it centralized, and which data can still diverge across instances?
2. Why are a valid access token and a single gateway check insufficient to read every document in downstream services?
3. The PDP returns HTTP 200 with a body missing the `decision` field. May the example PEP proceed?
4. A membership is suspended in the identity store while the PDP holds a stale copy. Which components must be measured to determine revocation latency?
5. A new policy requires `classification` while an older caller does not yet send it. How can a rollout plan avoid both default allow and unexpected outages?
6. When running old and new mechanisms in parallel, why can combining two Permits with `OR` defeat the purpose of a policy change?

Reference hint: administration, decision evaluation, and enforcement are distinct responsibilities. System correctness depends on data sources, request scope, response contracts, and conditions of use—not merely where the engine runs.

Centralized authorization delivers value when it establishes a unified way to express, evolve, and explain permissions. To translate that value into real behavior, every PEP must use trustworthy context, obey decisions, and maintain authorization constraints when resources are accessed.
