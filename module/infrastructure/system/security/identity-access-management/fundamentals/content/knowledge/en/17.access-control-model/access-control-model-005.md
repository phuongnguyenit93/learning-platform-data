# Distributed authorization

## 1. Authorization when a request crosses multiple services

Distributed authorization is the organization of permission checks and enforcement in a multi-component system where identity, policies, relational data, and resources are managed in different places.

A request may traverse an API gateway, business services, a policy evaluator, and data stores. When creating background work, it also crosses queues and asynchronous worker workloads. Each step must know which permissions it enforces and which facts it can trust.

For example, Lan requests an invoice export:

~~~text
Lan
-> Gateway
-> ReportService
-> InvoiceService
-> ObjectStorage
-> Lan downloads the result
~~~

The Gateway identifies Lan and constrains API routes. `ReportService` checks permission to create the job. `InvoiceService` checks permissions on the exact invoice. Object storage protects the exported file. A single allow at the start of the flow does not automatically resolve all permissions at later steps.

The problem has three interconnected parts:

- Policies and permission data must be managed with clear authoritative sources.
- The decision component must have sufficiently trustworthy and sufficiently fresh context.
- Enforcement points must block unauthorized operations, even under failures or alternate call paths.

Distributed authorization can use RBAC, ABAC, ReBAC, or a combination of those models. “Distributed” describes the architecture and enforcement boundaries; it does not prescribe a single permission model.

In this article, JSON schemas, versions, algorithms, and Java code are illustrative designs for an invoicing application. They are not a mandatory universal protocol for all products.

## 2. Why splitting services makes authorization harder

In a simple application, the service layer can read user roles, resource metadata, and target data within the same process. When splitting the system, those facts may belong to different services:

| Fact | Managing entity in the example |
|---|---|
| Lan's identity and session | `IdentityProvider` and authentication layer |
| Tenant membership | `OrganizationService` |
| Roles and functional scopes | Permission management system |
| Tenant, owner, invoice classification | `InvoiceService` |
| Sharing and delegation relationships | `RelationStore` |
| Approved policies | `PolicyRepository` |
| Export files and download rights | `ReportService`, `ObjectStorage` |

A sound decision must combine relevant facts without turning every request into an unbounded chain of network calls.

New failure modes emerge:

- Permission data is read at different points in time.
- One service does not know the full semantics of another service's resources.
- User identity can be replaced by broad workload privileges.
- Policy versions are deployed inconsistently.
- Caches continue holding a Permit after revocation.
- Network errors prevent the evaluator from returning a decision.
- REST, GraphQL, background jobs, and admin paths may use inconsistent checking mechanisms.

You cannot solve all of this merely by adding another role into a token. Tokens can carry identity and certain attributes, but permissions on live resources still depend on authoritative data sources and operation semantics.

## 3. Separating responsibilities: administration, decision, and enforcement

Common logical roles:

| Role | Responsibility |
|---|---|
| PAP — Policy Administration Point | Manage, test, approve, and publish policies |
| PDP — Policy Decision Point | Evaluate authorization requests against policies and facts |
| PEP — Policy Enforcement Point | Allow or block operations based on valid decisions |
| PIP — Policy Information Point | Supply attributes or data needed for evaluation |

One role can be deployed across multiple instances. Multiple roles can also coexist within a single service. Logical separation clarifies responsibilities without forcing a specific process count.

Policies can be governed logically in one place and distributed to multiple PDPs close to services. Alternatively, a remote PDP cluster can serve many PEPs.

~~~mermaid
flowchart TB
    P["Policy administration: test, approve, publish"]
    P --> D1["InvoiceService PDP"]
    P --> D2["ReportService PDP"]
    I["Identity, attribute, and relation sources"]
    I --> D1
    I --> D2
    C["Client"] --> G["Gateway PEP"]
    G --> S1["InvoiceService PEP"]
    G --> S2["ReportService PEP"]
    S1 --> D1
    S2 --> D2
    S2 --> S1
    S1 --> R["Invoice store"]
~~~

Arrows from administration to PDPs represent policy distribution; they do not mean every business request passes through the policy publishing system.

Both paths must be protected:

**Administration path:** who may edit policies, which sources are trusted, and which versions are deployed.

**Request-handling path:** who may query decisions, which facts are accepted, and whether PEPs enforce properly.

An accurate PDP fed policies from an uncontrolled source can still grant wrong access. A sound policy bypassed by a PEP also fails to protect resources.

## 4. PDP deployment patterns

| Deployment pattern | Characteristics | Operational concerns |
|---|---|---|
| Embedded library or evaluator | Decisions made inside the app process | Engine updates, policy updates, and language integration |
| Nearby sidecar or agent | Calls a local evaluator with a partially decoupled lifecycle | Resource overhead, readiness, and data distribution |
| Remote PDP service | Multiple PEPs call a shared evaluation cluster | Network latency, scaling, availability, and tenant isolation |
| Hybrid | Stable rules evaluated locally; dynamic data from dedicated services | Coordination contract, freshness, and missing-data handling |

[OPA deployment documentation](https://www.openpolicyagent.org/docs/deploy) describes OPA as a PDP with sidecar or centralized service options. Locality near the PEP reduces network cost for local checks; remote deployments fit other scenarios.

The table expands these into architectural options for application analysis. No option automatically guarantees all attributes are fresh or all revocations take immediate effect.

For example, a sidecar may evaluate policies very fast yet still use stale membership synced yesterday. A remote PDP with fresh permission data still fails to protect if a PEP caches an old Permit for ten minutes.

“Centralized governance” also does not mean “every decision runs on one machine”. You can use multiple replicas, regions, or local PDPs as long as version and data contracts are clear.

Choose placement based on required checks, data dependencies, freshness, latency, and operability. Picking a tool first and forcing every right into one schema often loses business semantics.

## 5. Gateways, service meshes, and business object permissions

A gateway fits ingress controls such as API routes, methods, client types, and authentication requirements. Service mesh proxies can govern workload-to-workload connections and certain request conditions.

[NIST SP 800-204B](https://csrc.nist.gov/pubs/sp/800/204/b/final) provides authentication and authorization guidance for microservices using a service mesh, including service-to-service auth and ABAC. It is a reference for infrastructure protecting call paths.

In the invoicing app, you still must know who holds the facts to answer:

~~~text
Is Lan allowed to export invoice inv-2048 of tenant acme
given its current status, classification, and sharing relations?
~~~

If a gateway inspects only URLs and tokens, it may not know which tenant actually owns the invoice or who its owner is. The service managing the resource usually must participate in building context and enforcing at that granularity.

An illustrative design:

- The Gateway requires a valid identity and allows only appropriate clients to call the export route.
- `ReportService` verifies permission to create the job, requested scope, and usage limits.
- `InvoiceService` verifies the calling workload and business rights on each identified invoice or dataset.
- The download endpoint verifies rights to fetch the output artifact.

Each control answers a different question. Never turn a gateway Permit into a `trusted=true` flag that skips all downstream checks.

Nor must you duplicate the exact same policy identically at every layer. Divide checks clearly so duplicated rules do not drift apart over time.

## 6. Identity must cross service boundaries explicitly

Within an internal call, distinguish:

~~~text
caller workload     = service:report-api
requesting subject  = user:lan
effective tenant    = acme
action              = invoice:export
target resource     = invoice:inv-2048
delegation          = grant:dg-501, if any
~~~

Workload identity indicates which service is calling. User or delegated subject identity explains on whose behalf the business request executes.

If `InvoiceService` checks only `ReportService`’s broad privileges, a low-privilege user can use `ReportService` to read out-of-scope data. The privileged service becomes a deputy acting for an unauthorized caller.

Delegated context must be verified via designed mechanisms, such as appropriate backend credentials and confirmed delegation grants. Never treat self-declared `X-User-Id` or `X-On-Behalf-Of` headers as proof.

Identity passed across proxies also requires clear rules:

- Which components are permitted to set or modify identity fields.
- Which headers are stripped from external requests.
- Credential audience and intended usage.
- How the actor is bound to the represented subject.
- Expiration and revocation rules.
- Which fields are strictly for tracing and must never serve as authorization evidence.

Tenants must also be verified. Clients may select an active tenant, but that selection must belong to granted memberships. Target resources must still belong to that tenant or an explicitly policy-recognized cross-tenant sharing mechanism.

A workload running system tasks can act under its own authority. In that case, policy must model system actions explicitly instead of inventing a fake user or treating every background job as an administrator.

## 7. What must an authorization request carry?

Illustrative request to a PDP:

~~~json
{
  "schemaVersion": "authz-input-v1",
  "requestId": "authz-729",
  "actor": {
    "workloadId": "service:report-api"
  },
  "subject": {
    "id": "user:lan",
    "tenantId": "acme",
    "attributeVersion": 42
  },
  "resource": {
    "type": "invoice",
    "id": "inv-2048",
    "tenantId": "acme",
    "securityVersion": 17
  },
  "action": "invoice:export",
  "environment": {
    "purpose": "customer-requested-export",
    "assurance": "mfa"
  },
  "requiredFreshness": {
    "relationFence": "opaque-relation-fence"
  }
}
~~~

This is an example-specific contract. Do not assume any arbitrary PDP accepts these exact fields.

Principles when building requests:

**Resource identifiers must have stable semantics.** `invoice:inv-2048` and `report:inv-2048` are two different resource types. Using arbitrary unnormalized URLs as identity can cause one object to appear under multiple names.

**Action must be the actual operation performed.** `invoice:read`, `invoice:export`, and `invoice:approve` do not necessarily share the same policy.

**Attributes need trustworthy sources.** A valid token signature proves only that claims were issued by the issuer under the token contract; it does not guarantee current account state has not changed.

**Pass only needed data.** A PDP typically does not need full invoice contents to evaluate tenant, classification, or sharing grants.

**Freshness must have defined semantics.** A field named `requiredFreshness` means something only if the adapter and datastore actually enforce it or fail when unable to satisfy it.

Do not force the PDP to guess missing fields by querying the entire system. Define fact sources, mandatory inputs, and error handling in the contract.

## 8. Decisions must bind to the evaluated context

Illustrative response:

~~~json
{
  "schemaVersion": "authz-decision-v1",
  "requestId": "authz-729",
  "effect": "PERMIT",
  "policyRelease": "invoice-policy-r12",
  "evaluatedRelationFence": "opaque-evaluated-fence",
  "contextFingerprint": "fingerprint-of-canonical-request",
  "validUntil": "2026-11-26T04:00:30Z",
  "obligations": [
    {"id": "MASK_TAX_ID", "parameters": {}}
  ]
}
~~~

The PEP must verify that the response came from a trusted PDP, corresponds to the exact request, satisfies the contract, and remains valid at enforcement time.

`contextFingerprint` is strictly an application binding mechanism. Both sides must agree on canonicalization and include all decision-affecting factors. A hash alone neither authenticates the sender nor turns a response into a freely transferable credential.

Never reuse a Permit issued for `invoice:read` to perform `invoice:export`. Never swap `resourceId` or `tenant` while keeping the decision. If security-relevant facts change, follow re-evaluation or version-checking contracts.

Attached obligations must also be enforced. If a Permit requires masking tax IDs yet the service does not support it, the service must not return unmasked data and merely log a warning.

Markers from different sources are not necessarily directly comparable. `policyRelease`, `relationFence`, and `securityVersion` represent distinct axes. Never pick “the highest number” among them and treat it as a global system revision.

## 9. Policy distribution and compatibility management

When multiple PDPs serve traffic, a window may exist where some instances run `r11` and others run `r12`. Know whether that overlap is acceptable or must be blocked.

A release should include:

- Policy content with an identifier or checksum.
- Input and output schema versions.
- Compatible data sources and versions.
- Test cases for expected permits, denies, and errors.
- Readiness criteria and load-verification checks.
- Rollback rules and emergency permission-change handling.

An illustrative workflow:

~~~text
Author policy
-> test and review
-> build artifact
-> verify origin and integrity
-> deploy canary or shadow as appropriate
-> verify PDP readiness states
-> expand rollout scope
~~~

Shadow evaluation lets you compare decisions before enforcing new outcomes. However, protect data sent to shadow evaluators and account for extra load.

Rollouts may require backward compatibility between PEPs and PDPs. If a new policy emits a mandatory obligation unknown to old PEPs, still returning Permit from the PDP does not solve compatibility.

Policy rollbacks also affect permissions. Reverting to an older version can reopen a privilege that was just closed. Therefore, rollbacks must be reviewed for authorization outcomes, not merely whether processes start cleanly.

Before loading an accepted policy bundle, an instance should not report ready for features depending on that bundle. PDP readiness must also reflect required data availability and freshness per system contract.

## 10. Consistency: the policy is right, yet the data can be stale

A distributed system has multiple axes of change:

| Data axis | Example change |
|---|---|
| Policy | Release `r12` requires MFA for export |
| Identity and membership | Lan is removed from the finance group |
| ReBAC relationships | Invoice sharing grant is revoked |
| Resource metadata | Invoice changes tenant or classification |
| Session | Session expired or assurance no longer suffices |
| Workload | `ReportService` loses permission to call `InvoiceService` |

Updating policy does not automatically update memberships. Incrementing a resource version does not automatically refresh session status.

Decisions must rest on a contract-approved combination of facts—either a consistent snapshot of one store, or multiple sources within bounded staleness. Never assume the newest read at each independent place forms a system-wide atomic snapshot.

Example:

~~~text
T0: Lan has permission to read inv-2048.
T1: Lan's permission is revoked.
T2: Someone else adds new sensitive data to the invoice.
T3: The PEP uses pre-T1 permission to return post-T2 content.
~~~

Here, permission freshness must be coordinated with the protected content.

The [Zanzibar paper at USENIX ATC 2019](https://www.usenix.org/conference/atc19/presentation/pang) presents an authorization system respecting causal ordering between permission changes and content updates. This illustrates how permission consistency is an architectural requirement alongside policy logic.

The illustrative application can require decisions not to use relation data older than a known change fence. Concrete mechanisms depend on the permission store; a revision token may be opaque and must not be compared naively as a string.

Two questions must be answered:

1. Who knows the minimum freshness fence to require?
2. By what mechanism do the PEP and PDP guarantee that fence?

If only the client sends a fresh fence after clicking revoke, other clients can still hit stale state. The server must ensure freshness requirements are enforced on protected access paths.

## 11. Caching and decision validity limits

Caches can live at the gateway, application, PDP, relation store, and attribute sources. Each layer holds different data.

A cache key with only `userId` and `role` easily omits resource, tenant, or action. For the export example, dependencies may include:

~~~text
subject and attribute version
actor workload
tenant
resource type + id + security version
action
grant or relation revision
policy release
relevant environmental conditions
~~~

You do not have to concatenate every value into one long string. You can use structured keys, fingerprints, or dependency indexes. What matters is never sharing cached decisions across contexts with different permission semantics.

Cache lifetimes must match underlying data sources. A Permit must never outlive an expired mandatory condition merely because a local TTL remains.

Freshness controls can be combined:

- Bounded TTL clamped to the earliest known expiration timestamp.
- Change events for relationships or attributes.
- Resource- or organization-scoped epochs.
- Minimum revision fences required at check time.
- Disabling caching for certain sensitive operations.
- Re-evaluating at critical checkpoints.

Invalidation events can arrive delayed, duplicated, or out of order. Short TTLs bound certain staleness windows, yet cannot fix a key that omitted `action` in the first place.

Also isolate caches by tenant and resource type. Two tenants sharing the same string invoice ID must never share cached authorization results.

Never use an expired decision as an indefinite fallback when the PDP fails. That alters authorization policy rather than merely optimizing a cache.

## 12. Latency, dependency failures, and availability

Suppose a request has a finite processing budget. Authorization must fit within that budget rather than making unbounded network calls and retries.

A processing path may consist of:

~~~text
Read context
+ call PDP
+ read dependent data
+ enforce obligations
+ execute business operation
+ emit result
~~~

If a PDP calls three data sources sequentially, placing it beside the PEP removes only part of the cost. Observe the full decision path, not just policy expression execution time.

In the illustrative design, three outcome groups are separated:

| Group | Meaning | Action behavior |
|---|---|---|
| Valid Permit | Authorization basis per contract | Proceed strictly within granted scope |
| Policy Deny | Context disallowed by policy | Block |
| Indeterminate or unusable response | Timeout, missing data, malformed schema, stale data | Do not auto-permit; classify dependency error |

Never conflate a PDP outage with a user lacking a role in operational logs. One calls for fixing policies or grants; the other calls for system recovery.

Operational controls include deadlines, concurrency limits, circuit breakers, and budgeted retries. Retries must preserve accurate context or re-evaluate if facts changed; avoid causing retry storms when the PDP is overloaded.

Local fallbacks are valid only if they possess policies and data meeting the operation’s requirements. You may continue evaluating using verified artifacts while the control plane is briefly down, while still accounting for data age and revocation limits.

Decoupling the control plane from the request path helps services survive some policy-distribution outages. It does not prove the system still holds fresh enough dynamic facts to grant every permission.

If emergency access exists, model it as a dedicated authorization flow with scope, authority, and auditing. Never hide “allow all” inside a network error `catch` block.

## 13. Java example: a guard for distributed decisions

The snippet illustrates a shared check boundary. Interfaces are application contracts, not OPA APIs or a specific engine’s SDK. It is not a standalone runnable program.

~~~java
public final class DistributedAuthorizationGuard {

    private final PolicyClient client;
    private final DecisionContract contract;
    private final PolicyCompatibility compatibility;
    private final ObligationSupport obligationSupport;
    private final java.time.Clock clock;

    public DistributedAuthorizationGuard(
            PolicyClient client,
            DecisionContract contract,
            PolicyCompatibility compatibility,
            ObligationSupport obligationSupport,
            java.time.Clock clock) {
        this.client = client;
        this.contract = contract;
        this.compatibility = compatibility;
        this.obligationSupport = obligationSupport;
        this.clock = clock;
    }

    public AuthorizedOperation requirePermit(
            AuthorizationRequest request,
            EvaluationDeadline deadline) {

        final PolicyResponse response;

        try {
            response = client.evaluate(request, deadline);
        } catch (PolicyTransportFailure ex) {
            throw new AuthorizationUnavailable(
                    "Policy dependency unavailable", ex);
        }

        // Covers schema, response origin, request correlation,
        // context, and freshness requirements per provider adapter.
        contract.requireValidDecision(request, response);

        if (response.effect() == Effect.DENY) {
            throw new AccessRejected("Operation not permitted");
        }

        if (response.effect() != Effect.PERMIT) {
            throw new AuthorizationUnavailable(
                    "No usable authorization decision");
        }

        compatibility.requireAccepted(response.policyRelease());
        obligationSupport.requireSupported(response.obligations());

        if (!clock.instant().isBefore(response.validUntil())) {
            throw new AuthorizationUnavailable("Decision expired");
        }

        if (deadline.exhausted()) {
            throw new AuthorizationUnavailable(
                    "Authorization budget exhausted");
        }

        return new AuthorizedOperation(
                request,
                response.decisionId(),
                response.policyRelease(),
                response.evidence(),
                response.obligations(),
                response.validUntil()
        );
    }
}
~~~

Meaning of the contracts:

**`AuthorizationRequest`** is an immutable snapshot built by the server from verified identity and trustworthy data. Never convert raw client request bodies into verified facts.

**`PolicyClient`** calls a properly configured and protected endpoint. Business callers must never pick arbitrary PDPs or URLs to authorize themselves.

**`DecisionContract`** checks structure, source identity, and whether the response applies to the current request. For freshness, the adapter must use provider-supported mechanisms. Looking at an evidence string name alone does not prove snapshot freshness.

**`PolicyCompatibility`** checks whether the policy release is accepted during rollout. It does not compare arbitrary version strings to guess compatibility.

**`ObligationSupport`** confirms only that the PEP understands and can execute obligations. Afterward, the PEP must actually enforce them.

**`AuthorizedOperation`** is data used within the application’s enforcement boundary. It is not automatically a bearer token safe to forward to other services. Crossing a network requires appropriate protocols and proofs.

Callers must bind `AuthorizedOperation` to the exact requested operation. For example:

~~~text
Fetch metadata for inv-2048
-> build AuthorizationRequest for invoice:export
-> requirePermit
-> read exact data under version constraint
-> perform field masking
-> verify validity conditions right before release
-> return result
~~~

The guard does not eliminate the gap between check and use. The resource can change after receiving a Permit; writes need version checks or transactions, and streams need periodic or checkpoint re-evaluation contracts.

An outer layer must never catch `AccessRejected` and fall back to calling the repository directly. The enforcement boundary must cover every path to the protected operation.

## 14. Combining multiple decisions while preserving semantics

An operation may simultaneously require:

~~~text
Workload is permitted to call the service
AND user is permitted to perform the business action
AND resource falls within the allowed scope
AND global policy does not block it
~~~

In this model, one Permit cannot compensate for an unmet mandatory condition.

A different question is when a user has multiple independent grant paths:

~~~text
owner
OR editor via group
OR valid delegated grant
~~~

Those are branches of resource access policy. Combining branches should be handled by the policy or evaluator rather than services ad-hoc combining booleans.

Do not confuse the two relationships by writing:

~~~text
gateway permits OR service permits
~~~

when both layers are mandatory controls. Combining them with `OR` turns one layer into a bypass around the other.

Errors on one grant branch must also follow evaluator semantics. If policy holds another independent sufficient basis to permit, the evaluator may handle it accordingly; do not let the PEP guess when receiving an ambiguous error.

Inter-service contracts should use clearly named business actions. If two services both use `read` while one means viewing summary fields and the other means downloading full records, a semantic gap exists even when schemas match.

For bulk APIs, map each decision to the exact resource and action. Never apply a Permit for the first element to the entire batch. Listings must also govern query scope, fields, total counts, and pagination metadata.

## 15. Transactions and asynchronous flows across services

A Permit at request-creation time does not prove permission persists indefinitely.

Example:

~~~text
Lan creates an export job at 09:00.
Grant is revoked at 09:05.
Worker starts reading the invoice at 09:10.
~~~

The application must choose explicit semantics:

- Either the worker requires live permissions at execution time.
- Or the job was issued a dedicated task grant with explicit scope, lifetime, and cancellation mechanics.

Never replace that design choice with an `authorized=true` field inside a queue message honored forever.

Distinguish commands from events:

| Message type | Meaning | Authorization questions |
|---|---|---|
| Command requesting future action | “Export this invoice” | Is the requester or task authority still permitted at execution time? |
| Event announcing a completed fact | “Invoice was approved and committed” | Is the producer trusted, is the consumer allowed to process it, and is the event valid? |

Revoking permission after an invoice was approved does not erase that historical event. Conversely, a queued command not yet executed may need re-verification.

For critical writes, handle the gap between evaluation and commit. When permission data and resources share a supporting store, bind them via versions, locks, or transactions. Across separate systems, local transactions do not cover the whole path.

For example, an approval-then-payout flow must specify:

1. Which service decides approval authority?
2. When is approval considered accepted?
3. Which proof does the payout service trust?
4. If permissions change between steps, does payout proceed or halt?
5. If external side effects already occurred, what business compensations are allowed?

These belong to business and consistency contracts and cannot be solved merely by retrying a PDP call.

Messaging also requires origin verification, workload scoping, and idempotency. Permission to publish to a topic does not mean every payload a producer sends should execute as an administrative command.

## 16. Tenant isolation and protecting the authorization system itself

A shared authorization service can become a concentration point for sensitive organization, resource, and relationship metadata.

Control these capabilities separately:

- Querying decisions for a resource type.
- Reading or listing relationships.
- Creating, editing, and revoking relationships.
- Publishing or rolling back policies.
- Viewing decision logs and diagnostics.

A PEP allowed to ask “May Lan read this invoice?” should not implicitly be able to enumerate every member and resource in the tenant.

Identifiers must avoid cross-tenant collisions:

~~~text
tenant:acme / invoice:2048
tenant:beta / invoice:2048
~~~

Two invoices with the same local code remain distinct resources. Caches, relation stores, APIs, and audits must all respect that boundary.

In designs allowing cross-tenant sharing, sharing relationships need explicit grant sources and policies. You cannot implement sharing simply by dropping tenant filters on every query.

Request and compute limits also matter. Deep graph queries or huge batches can exhaust PDP resources. Enforce sensible limits and never turn rate-limit or resource errors into Permits.

Policy management paths must verify artifact origin and write rights. For local sidecars, policy-loading or config APIs must not be exposed to unprivileged callers merely because the evaluation API listens on the same host.

Data minimization limits blast radius if logs or auth components are exposed. Avoid sending full personal profiles, tokens, or invoice contents when decisions need only a handful of attributes.

## 17. Audits must connect decisions to actual operations

A decision log shows what the PDP evaluated. An enforcement log shows what the PEP did. A business event shows what milestone the domain reached.

These three records can link via `requestId` or `traceId`, without conflating their meanings.

~~~json
{
  "event": "authorization_enforced",
  "requestId": "authz-729",
  "traceId": "trace-836",
  "pep": "service:invoice-api",
  "actorWorkload": "service:report-api",
  "subject": "user:lan",
  "tenant": "acme",
  "resource": "invoice:inv-2048",
  "action": "invoice:export",
  "decisionId": "decision-551",
  "policyRelease": "invoice-policy-r12",
  "effect": "PERMIT",
  "enforcementResult": "masked_export_ready"
}
~~~

This illustrative event does not prove the client finished downloading. The file may be ready yet fail over the network before delivery.

Questions to answer during investigations:

- Which PEP let the operation proceed?
- Which PDP and policy release produced the decision?
- Which version of attributes or relations was used?
- Who were the actual workload and user identities?
- Were obligations executed?
- Could another grant path explain the Permit?
- Was the decision still valid when the protected operation occurred?

Useful metrics include decision latency, dependency error rates, policy age across instances, relation freshness, and unfulfillable-obligation rejections.

Monitor actual policy distribution rather than checking only that the publish pipeline succeeded. A published artifact does not prove all PDPs loaded or can evaluate it.

Logs must avoid access tokens, session cookies, and unnecessary business payloads. Even knowing who has access to which resource is sensitive data to protect.

If an operation requires durable audit proof before execution, implement that contract explicitly. Never assume an asynchronous in-memory log call satisfies durability requirements.

## 18. Testing both decisions and enforcement paths

| Scenario | What to verify |
|---|---|
| Valid user, valid workload, sufficient rights | Only the evaluated operation and resource execute |
| Unauthorized workload calls backend | Blocked even if the user holds business permission |
| Self-asserted `subjectId` or `tenantId` | Does not replace verified context |
| Same `resourceId` across two tenants | No shared cache or cross-tenant permissions |
| Permit for `read` reused for `export` | Blocked due to action mismatch |
| PDP returns Deny | Protected operation produces no side effects |
| PDP timeout or malformed schema | No unconditional allow branch |
| Unsupported obligation | Non-compliant data is not released |
| Old PEP receives policy with new output | Handled per compatibility contract |
| Instance missing mandatory policy | Does not serve as a ready PDP |
| Permission revoked before content update | Stale authority does not expose new content beyond contract |
| Policy rollout version skew | Behavior stays within accepted version bounds |
| GraphQL or admin endpoint uses another path | Appropriate enforcement point still applies |
| Batch contains one denied element | Outcomes map accurately per resource |
| Job runs after grant expires | Re-evaluates or uses valid task authority |
| Committed business event followed by revocation | History handled per contract without rewriting events |
| Region cannot read sufficiently fresh data | Does not grant access using out-of-bounds evidence |
| Mandatory audit write fails | Obeys pre-execution durability requirement |

Unit-testing policies alone verifies rules, not complete mediation across every access path. Test through real PEPs and data paths.

Use distinct test layers:

**Policy tests:** input combinations and expected outcomes.

**Contract tests:** schemas, actions, obligations, and versions between PEPs and PDPs.

**Integration tests:** decisions leading to accurate resource behavior.

**State-transition tests:** grants, revocations, tenant switches, owner changes, and policy rollouts.

**Failure tests:** timeouts, unreachable attribute sources, stale data, and unready artifacts.

For race conditions, deterministic barriers are more effective than firing random concurrent requests. For caches and expirations, controllable clocks verify boundary behavior cleanly.

Do not assert merely that the app called the PDP. An app can call the PDP and ignore Deny. Proof requires verifying whether business side effects occurred or were blocked per the decision.

## 19. Analyzing an architecture with an authorization bypass

Suppose the Gateway verifies Lan is logged in, `ReportService` holds an export role, yet Lan still exports an invoice from tenant `beta`.

Trace the authority path:

1. Is the export role bound to Lan or to the workload?
2. Was tenant `acme` verified or taken straight from the request?
3. Did `ReportService` pass a client-chosen `resourceId` downstream without checking scope?
4. Did `InvoiceService` check rights on each invoice or defined query scope?
5. Does the cache include tenant in its context key?
6. Does `ObjectStorage` protect the output for the intended recipient?
7. Does a direct download path bypass the PEP?

One likely cause is that `InvoiceService` verified only whether `ReportService` could call the export API. The workload had infrastructure permission, while user scope went unenforced.

A fix aligned with business requirements would:

- Preserve workload controls at the backend.
- Propagate and verify the requesting user’s identity.
- Resolve tenant and metadata from server-side sources.
- Verify `invoice:export` on the exact resource or query scope.
- Bind decisions to versions and required conditions.
- Independently protect result artifacts and download endpoints.

If jobs run asynchronously, also address execution-time authorization. If an export spans multiple invoices, enforce checks across items, counts, and exposed fields.

Verify the fix through the exact failing export path. Adding a check to the single-invoice view endpoint does not prove the export pipeline is protected.

## 20. Knowledge check

**Does centralized policy management force every evaluation to call a remote PDP?**

No. Policies can be distributed to local PDPs while centralizing governance, publishing, and observability.

**Does mTLS between two workloads prove a user can read an invoice?**

No. It authenticates the call channel per configuration; business object permissions still require corresponding facts and policies.

**Why can a local PDP still return stale permissions?**

The policies, attributes, memberships, or relationships it reads may be unsynced. Local placement primarily changes latency and transport dependencies.

**Can a Permit be passed directly to another service for reuse?**

Only with an explicit contract and suitable proof for forwarding. An internal result object or boolean does not automatically become a backend-trusted credential.

**Why can `policyVersion` alone not represent all permission state?**

Memberships, relationships, session state, and resource metadata have independent lifecycles. Policies can remain unchanged while access to a resource is revoked.

**Why should network errors not be logged simply as missing permissions?**

Because doing so hides operational causes and leads to wrong fixes. Both withhold data, yet their reasons must remain distinct.

## 21. Key points to keep in design

Distributed authorization needs a unified contract for identities, resources, actions, facts, and outcomes. Every component must know its responsibilities and the limits of the evidence it receives.

PDP placement, policy distribution, and data sources must be chosen together with freshness, revocation latency, availability, and latency requirements. Optimizing expression evaluation alone does not solve the full decision path.

PEPs must guard real operations, enforce obligations, and bind decisions to exact contexts. Internal calls, asynchronous flows, and artifact-download endpoints must all be controlled per contract.

Audits and tests must link decisions to actual execution results. Across multiple services, correctness lives in how components coordinate, not solely in one policy or one token.

## References

- [NIST SP 800-204B — Attribute-based Access Control for Microservices-based Applications using a Service Mesh](https://csrc.nist.gov/pubs/sp/800/204/b/final): guidance on authentication and authorization in service-mesh microservices architectures.
- [Open Policy Agent — How to Deploy OPA](https://www.openpolicyagent.org/docs/deploy): PDP roles and deployment choices near applications or centralized.
- [Zanzibar: Google’s Consistent, Global Authorization System — USENIX ATC 2019](https://www.usenix.org/conference/atc19/presentation/pang): reference on causal consistency between permission updates and protected content.
