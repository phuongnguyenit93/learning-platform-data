# Policy Decision Point

## 1. What Authorization Question Does a PDP Answer?

A **Policy Decision Point (PDP)** is the component that evaluates applicable policies for an access request and returns an authorization decision. In an IAM platform, the PDP's question takes the form: "Is this identity permitted to perform this action on this resource, given the current context?"

For example, a user logged into a document portal is not automatically allowed to read every report. The system must still check which organization the user belongs to, which project the document belongs to, whether the account is active, and whether the login session meets assurance requirements. The PDP is where those conditions come together into an explainable and testable decision.

ABAC evaluates attributes of subjects, objects, operations, and possibly environments against policies. This is the basis enabling a PDP to make finer-grained decisions than checking role names alone. [NIST SP 800-162](https://csrc.nist.gov/pubs/sp/800/162/upd2/final)

A conceptual representation:

```text
decision = evaluate(
    policy_snapshot,
    subject_attributes,
    resource_attributes,
    requested_action,
    environment_attributes
)
```

This notation prescribes no library, protocol, or product. A PDP can be a function inside an application, an embedded library, a sidecar process beside a service, or a remote service. What is essential is clearly defined evaluation responsibility.

After this lesson, learners should be able to explain the flow from request to decision, distinguish the PDP from enforcement points, design trustworthy inputs, and recognize cases where a right decision can still lead to wrong access during integration.

## 2. End-to-End Example: Reading a Project Report

Suppose a SaaS platform stores internal reports. The system has multiple tenants; each tenant has multiple projects. The illustrative policy for action `report:read` requires:

- Subject's account is active.
- The tenant currently used by the subject matches the report's tenant.
- The subject holds active membership in the project containing the report.
- For reports labeled `restricted`, the session must hold an assurance level accepted by the system for that data.

These conditions are rules of the example, not a universal authorization standard for all organizations. In particular, "sufficient assurance level" must be defined in the system's authentication policy; never infer it solely from the client sending `mfa=true`.

Consider the data:

```text
Subject:          user-42
Selected tenant:  tenant-a
Account:          ACTIVE
Current projects: project-9
Session level:    HIGH

Report:           report-730
Tenant:           tenant-a
Project:          project-9
Label:            restricted
```

The PDP can permit reading this report. If the resource changes to a report belonging to `tenant-b`, the outcome must change even though the user keeps the same role and login session.

Notice that **the decision binds to a specific request**. Permission to read `report-730` does not automatically allow editing the report, reading every report in the project, or downloading aggregated data exports.

Even when two endpoints both return report contents, the system must decide whether they share the same security meaning. `report:read` and `report:export` may need different policies because exports are easily copied and hold more data.

## 3. Which Components Does the PDP Sit Between?

Four common roles in policy-based architectures are:

| Component | Key question | Example in reporting platform |
|---|---|---|
| PAP — Policy Administration Point | Where are policies authored and managed? | Policy repository with approval and release workflows |
| PIP — Policy Information Point | Where do attributes for evaluation come from? | Account state sources, memberships, report metadata |
| PDP — Policy Decision Point | Does the specific request satisfy policies? | Evaluator returning decisions for `report:read` |
| PEP — Policy Enforcement Point | Where is the decision applied? | Service blocking or allowing reading report contents |

The PDP evaluates; the PEP requests decisions and enforces outcomes; the PIP supplies attributes; the PAP creates policies. This is the role division in XACML architecture. [OASIS XACML 3.0, Terminology](https://docs.oasis-open.org/xacml/3.0/xacml-3.0-core-spec-os-en.html)

Each role does not have to correspond to a separate server. In a small application, PEP and PDP can be two layers in the same process; PIP can be an adapter to an existing database. Separating responsibilities aids testing and governance, even before splitting deployments.

### 3.1. Authentication and Access Decisions

Authentication verifies identity and establishes an accepted identity context. The PDP uses that context alongside other attributes to evaluate permissions on resources.

A token with a valid signature still does not prove the user may read an arbitrary report. Conversely, the PDP must never trust a `userId` string sent by a browser and treat it as an authenticated identity.

In SSO or OAuth/OIDC, token claims can become part of inputs. Which claims to use, which issuers to trust, which audiences to require, and how much staleness to tolerate must be defined before using claims for authorization. A PDP does not automatically turn a token issued for another application into valid evidence.

### 3.2. A PDP Does Not Replace PEP Path Protection

Suppose the PDP returns `DENY` yet the controller reads contents and returns them before checking the outcome. The policy may be completely right, while the system still leaks data.

Another example: an HTTP API has a PEP, yet a background job reads the exact same data directly without equivalent checks. Anyone able to invoke the background job can bypass the HTTP enforcement point.

Therefore, enumerate all paths actually touching resources: APIs, queues, background workers, admin tools, and service-to-service calls. Every path needs controls suited to its identity and action.

## 4. Input Quality Determines Output Quality

A PDP can compute accurately on wrong data. To avoid this, the input contract must specify which source is authorized to assert each attribute.

| Data | Appropriate source in example | Risk if taken directly from caller |
|---|---|---|
| Subject identity | Backend-verified authentication context | Spoofing another person's `userId` |
| Account status | Identity lifecycle management source | Locked account self-declares `ACTIVE` |
| Usable tenant | Backend-verified tenant relationship | Picking a tenant outside authorized scope |
| Report's project | Resource metadata from report-managing source | Declaring a project the caller is a member of |
| Membership | Project membership management source | Adding membership into the request |
| Session assurance | Authentication context and system mapping rules | Self-sending MFA flags or strong-session labels |
| Evaluation time | Managed server clock and context | Shifting time to fall inside allowed window |

That the PEP authenticated to the PDP does not mean every attribute sent by the PEP is accurate. If the PEP copies tenant, ownership, or roles from a user-controlled body, decisions can still rely on unauthoritative data. [OWASP, Request-Time Data](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Policy_And_Data_Distribution_Cheat_Sheet.html#request-time-data)

In the illustrative design, the frontend only provides the report code to access. The backend identifies the user from the verified session, fetches report metadata from internal storage, and fetches membership from designated sources. Clients do not send a full attribute set expecting the backend to evaluate it as-is.

### 4.1. Normalize Before Evaluation

Unify action and resource identifiers. If one PEP sends `READ_REPORT`, the policy expects `report:read`, and another PEP sends `GET`, the system can evaluate the wrong scope or fail to find a policy.

A contract might specify:

```text
subject.id:       stable internal ID
subject.issuer:   accepted identity issuing domain
resource.type:    report
resource.id:      canonical report ID
action:           report:read
tenantId:         verified internal tenant
schemaVersion:    input contract version
```

If the system has multiple identity domains, do not assume identical `sub` strings from two issuers refer to the same person. Map `(issuer, subject)` pairs to an internal ID, then use that internal ID throughout decisions.

Normalization also covers data types. String `"false"` is not boolean `false`; an empty project list differs from failing to load the list. An explicitly validated schema catches errors instead of silently falling back to defaults.

### 4.2. Freshness Is a Property of Evidence

An account loaded from a trusted source hours ago may no longer reflect current status. Membership can also be revoked after a session was issued.

In this example, each attribute snapshot should carry an observation timestamp or appropriate version. The system sets freshness requirements per action: reading ordinary documents and approving privileged grants may have different staleness budgets.

Concrete numbers must come from product requirements. There is no universal TTL making every decision both fast and reflective of instant revocation.

## 5. How Does an Evaluation Proceed?

Illustrative flow when a user calls the report-read API:

```mermaid
sequenceDiagram
    participant U as User
    participant P as Report service / PEP
    participant A as Attribute source
    participant D as PDP
    participant R as Report store

    U->>P: Request to read report-730
    P->>P: Check authentication context
    P->>A: Fetch authoritative attributes
    A-->>P: Subject, membership, metadata
    P->>D: Normalized decision request
    D->>D: Evaluate active policy snapshot
    D-->>P: Outcome and decision info
    alt Permitted and enforcement conditions met
        P->>R: Read exact evaluated resource
        R-->>P: Report content
        P-->>U: Return permitted content
    else No valid permit decision
        P-->>U: Block access per API contract
    end
```

In this diagram, the PEP fetches attributes and sends them to the PDP. Another design lets the PDP query the PIP directly or use synced data replicas. Define clearly which side fetches and verifies each attribute so neither assumes the other did it.

Inside the PDP, a conceptual cycle includes:

1. Validate request contract and required attributes.
2. Identify policy set applicable to resource type and action.
3. Evaluate conditions against selected policy snapshot and data.
4. Combine outcomes per published algorithm.
5. Return decision plus info sufficient for PEP enforcement and operational tracing.

Internal evaluation order can vary by engine. What must hold is that outcomes have defined semantics, never depending arbitrarily on file-load order or database return order.

The PDP should not produce business side effects like modifying membership or updating reports during evaluation. Keeping evaluation separated from data mutation makes retries, explainability, and testing easier.

## 6. PDP Outcomes Are Not Always Booleans

XACML distinguishes four outcomes at the decision interface: `Permit`, `Deny`, `NotApplicable`, and `Indeterminate`. They express allow, refuse, no applicable policy, and inability to evaluate a deterministic outcome, respectively. [OASIS XACML 3.0, Section 5.53](https://docs.oasis-open.org/xacml/3.0/xacml-3.0-core-spec-os-en.html)

The table below uses uppercase names for this lesson's illustrative contract:

| Outcome | Meaning in illustrative contract | Handling at report-protecting PEP |
|---|---|---|
| `PERMIT` | Policy permits the exact evaluated request | Proceed only if enforcement conditions are also met |
| `DENY` | Policy determines not permitted | Block reading content |
| `NOT_APPLICABLE` | No applicable policy grants permission for request | Block due to lacking grant basis |
| `INDETERMINATE` | Missing required data or evaluation error | Block and record technical reason |

This is the example's deny-biased enforcement choice. Not every product emits these four enums; some return booleans, JSON documents, or other structures. Integration adapters must map per actual contracts.

Do not equate "receiving HTTP 200 from PDP" with `PERMIT`. HTTP 200 might only confirm the evaluation call was processed. The payload could be deny, not applicable, or shaped differently from what the PEP expects.

In this example, responses missing decision fields, having unrecognized values, failing schemas, or mismatched to the request grant no access. The PEP does not check "anything other than DENY is allowed."

Also distinguish an indeterminate outcome from a transport failure. When the PDP does not respond, the PEP did not receive `INDETERMINATE` from the PDP; the PEP encountered a service call failure. Both block the action in the example, yet telemetry must preserve the difference for investigations.

### 6.1. Mandatory Constraints Attached to Decisions

A system can return a permit decision accompanied by enforcement requirements, such as returning only filtered fields or mandating an audit event before releasing data.

If the contract treats such a requirement as mandatory, the PEP completes access only when it can fulfill that requirement. Not supporting a mandatory constraint type does not grant permission to ignore it.

Distinguish mandatory constraints from advisory info. In this lesson, the illustrative response structure does not use this mechanism; if extended, both sides must agree on names, data types, execution timing, and error handling before enabling corresponding policies.

## 7. Designing the Contract Between PEP and PDP

The illustrative contract below is custom JSON, not an XACML request/response and not meant to be fed verbatim into an arbitrary engine API.

### 7.1. Request Constructed by PEP from Trusted Sources

```json
{
  "schemaVersion": "reports.authz.request.v1",
  "requestId": "req-8c21",
  "subject": {
    "id": "user-42",
    "tenantId": "tenant-a",
    "accountStatus": "ACTIVE",
    "assurance": "HIGH",
    "projectIds": ["project-9"]
  },
  "resource": {
    "type": "report",
    "id": "report-730",
    "tenantId": "tenant-a",
    "projectId": "project-9",
    "classification": "restricted",
    "version": 12
  },
  "action": "report:read",
  "evidence": {
    "identityRevision": 41,
    "membershipRevision": 208,
    "observedAt": "2026-11-26T02:00:00Z"
  }
}
```

Version fields here are supplied by trusted data sources or collection components. Users must not pick an old `membershipRevision` and ask the system to evaluate revoked permissions.

`observedAt` indicates when the illustrative snapshot was gathered, without proving all sources share identical freshness. If account, membership, and metadata update separately, real designs must track freshness separately for sources affecting permissions.

Send only needed attributes. For instance, the PDP needs to know the account is active and session assurance level, not passwords, MFA keys, full access tokens, or full HR profiles.

### 7.2. Response Carrying Enough Context for Accurate Use

```json
{
  "schemaVersion": "reports.authz.response.v1",
  "requestId": "req-8c21",
  "decisionId": "dec-c045",
  "effect": "PERMIT",
  "reasonCode": "REPORT_READ_ALLOWED",
  "subjectId": "user-42",
  "resourceId": "report-730",
  "action": "report:read",
  "policyRevision": "reports-17",
  "dataVersions": {
    "identityRevision": 41,
    "membershipRevision": 208,
    "resourceVersion": 12
  }
}
```

The PEP must verify the response belongs to the pending request, matching subject, resource, and action. In asynchronous protocols or batch processing, mismatched outcomes between two requests can turn a right decision into a wrong action.

Repeating `resourceId` in JSON does not provide cryptographic protection. Over networks, transport channels and responder identity must be appropriately protected; if decisions are persisted for later reuse, a dedicated design for integrity, expiration, and replay protection is needed.

`decisionId` serves log correlation, not as a standalone access ticket. Do not expose an API "present any past PERMIT decisionId to read arbitrary resources."

`reasonCode` should be a stable code for operations. User-facing messages can be less detailed to avoid leaking other tenants, secret project names, or internal conditions. Access decisions and explanation granularity per audience are two separate choices to manage.

### 7.3. Identity of the Service Calling the PDP

In multi-service systems, distinguish:

```text
caller service: report-service
subject:        user-42
resource:       report-730
action:         report:read
```

`report-service` is the workload authorized to send evaluation requests within a defined scope. `user-42` is the user on whose behalf the operation runs. Both may appear in one request yet do not substitute for each other.

If any service is allowed to assert any subject or tenant, the decision API can be abused to probe data or exploit overly broad trust relationships. In the illustrative design, a service's PDP call permissions should bind to the resource namespaces and attribute sources it is authorized to supply.

For tasks running purely under workload identity, the subject can be the workload. Policies then evaluate workload identity and task permissions; do not fabricate a fake human user to fit a human-only contract.

## 8. From Business Requirements to Evaluation Logic

The illustrative policy can be described in pseudocode:

```text
If request or required attributes are invalid:
    INDETERMINATE

If resource type or action falls outside policy scope:
    NOT_APPLICABLE

If account is not ACTIVE:
    DENY

If subject tenant differs from report tenant:
    DENY

If no valid membership in the report's project:
    DENY

If report is restricted and session level is not HIGH:
    DENY

Otherwise:
    PERMIT
```

This ordering is part of the illustrative design. It gives outcomes deterministic reasons, without becoming a standardized policy combining algorithm.

When a system has multiple policies, define combining explicitly. For instance, a business policy allows project members to read reports; an org rule blocks all suspended accounts. If the engine stops at the first permitting policy, the suspension rule might not run as intended.

Blocking guardrails can be designed in an outer layer before business policies are evaluated. Alternatively, use an engine-supported combining algorithm and test against the engine's exact semantics. Do not assume every algorithm with "deny" in its name handles errors and inapplicable policies identically.

In this example, all conditions are mandatory within one policy. There is no "admin is always allowed" rule sitting ahead of tenant checks. If the product needs cross-tenant support access, model it as a dedicated permission with approved scope and conditions, rather than a branch bypassing all guardrails.

## 9. Pure Evaluator Example in Java Syntax

The Java snippet below illustrates the core decision logic. It uses `record`, makes no network calls, and accesses no databases. Input objects must be internal snapshots whose sources and freshness were checked in the attribute-collection layer.

This is not an authentication layer, a full PDP server, or an XACML standard implementation. The code focuses on separating decision outcomes from data-reading actions.

```java
import java.util.Set;

public final class ReportPolicyDecisionPoint {
    private static final String POLICY_REVISION = "reports-17";

    public enum Effect {
        PERMIT, DENY, NOT_APPLICABLE, INDETERMINATE
    }

    public enum AccountStatus {
        ACTIVE, SUSPENDED, CLOSED
    }

    public enum Assurance {
        STANDARD, HIGH
    }

    public enum Classification {
        INTERNAL, RESTRICTED
    }

    public record Subject(
            String id,
            String tenantId,
            AccountStatus status,
            Assurance assurance,
            Set<String> activeProjectIds) {
    }

    public record Resource(
            String type,
            String id,
            String tenantId,
            String projectId,
            Classification classification,
            long version) {
    }

    public record Request(
            Subject subject,
            Resource resource,
            String action) {
    }

    public record Decision(
            Effect effect,
            String reasonCode,
            String policyRevision) {
    }

    public Decision evaluate(Request request) {
        if (!valid(request)) {
            return result(Effect.INDETERMINATE, "INVALID_INPUT");
        }

        Subject subject = request.subject();
        Resource resource = request.resource();

        if (!"report".equals(resource.type())
                || !"report:read".equals(request.action())) {
            return result(Effect.NOT_APPLICABLE, "OUT_OF_SCOPE");
        }

        if (subject.status() != AccountStatus.ACTIVE) {
            return result(Effect.DENY, "ACCOUNT_NOT_ACTIVE");
        }

        if (!subject.tenantId().equals(resource.tenantId())) {
            return result(Effect.DENY, "TENANT_MISMATCH");
        }

        if (!subject.activeProjectIds().contains(resource.projectId())) {
            return result(Effect.DENY, "PROJECT_MEMBERSHIP_REQUIRED");
        }

        if (resource.classification() == Classification.RESTRICTED
                && subject.assurance() != Assurance.HIGH) {
            return result(Effect.DENY, "STRONG_SESSION_REQUIRED");
        }

        return result(Effect.PERMIT, "REPORT_READ_ALLOWED");
    }

    private static Decision result(Effect effect, String reason) {
        return new Decision(effect, reason, POLICY_REVISION);
    }

    private static boolean valid(Request request) {
        if (request == null || request.subject() == null
                || request.resource() == null || !text(request.action())) {
            return false;
        }

        Subject subject = request.subject();
        Resource resource = request.resource();

        return text(subject.id())
                && text(subject.tenantId())
                && subject.status() != null
                && subject.assurance() != null
                && subject.activeProjectIds() != null
                && subject.activeProjectIds().stream()
                        .allMatch(ReportPolicyDecisionPoint::text)
                && text(resource.type())
                && text(resource.id())
                && text(resource.tenantId())
                && text(resource.projectId())
                && resource.classification() != null
                && resource.version() >= 0;
    }

    private static boolean text(String value) {
        return value != null && !value.isBlank();
    }
}
```

`activeProjectIds` must be built from active memberships in the exact selected tenant. An empty list is a valid snapshot leading to denial when membership is required; failure to fetch membership must be represented as a data-collection error rather than faking an empty snapshot if operational distinction is needed.

Before calling the evaluator, the snapshot-building layer should copy collections into unmodifiable data, such as via `Set.copyOf` after validation. `record` only makes component references non-reassignable; it does not automatically make referenced collections immutable.

This code also does not verify the semantics of `HIGH`. Authentication layers must map session evidence to defined assurance levels. Letting browsers choose the `HIGH` enum breaks the trust assumptions of the example.

### 9.1. When Does the PEP Use the Decision?

Integration pseudocode in the service:

```text
principal = authenticate_and_resolve_subject()
metadata = load_report_metadata(reportId)
snapshot = collect_trusted_attributes(principal, metadata)

decision = pdp.evaluate(snapshot, action = "report:read")

if decision is not a valid PERMIT for this request:
    terminate_without_reading_or_returning_content()

content = read_content_while_metadata_still_matches(metadata.version)
if metadata changed:
    reload_and_reevaluate_within_defined_bounds()

return_content()
```

Reading minimal metadata may need to occur before permissions are known. That activity is an internal backend operation and does not mean metadata is disclosed to callers. Enforcement points must still block returning content, sensitive metadata, and side effects prior to authorization.

## 10. Decisions Can Become Stale Before Use

Consider this sequence of events:

```text
T1: PEP reads report-730, project-9, version=12.
T2: PDP permits user-42 to read per version=12.
T3: Report is moved to project-18, version=13.
T4: PEP reads new content yet still uses T2 decision.
```

The decision at T2 may have been valid for its snapshot. The problem is that the T4 operation no longer matches the evaluated resource. This is a form of gap between check time and use time, commonly called TOCTOU.

In the report example, version-conditional reads, suitable transactional snapshots, or re-checking state before releasing content can be used. The choice depends on where metadata and content live and what consistency guarantees the data store provides.

A database version-check statement does not automatically lock membership state living in another system. If requirements include near-immediate permission revocation, account for freshness and coordination across those sources too.

For write actions, checks must also tie to the commit operation. For instance, invoice-approval permission may be valid only while the report remains `PENDING`. After the PDP permits, the update statement still needs to bind expected state and version, or an equivalent mechanism.

Infinite re-evaluation on conflict is also not a solution. Systems should bound retries and return a handleable outcome when state changes continuously.

## 11. Decision Caching and Permission Revocation

Caching reduces evaluation frequency, yet turns a point-in-time decision into a reused result. To reuse safely within design scope, know what can change the result.

For example, a cache key containing only `userId + reportId` is incomplete. The same user and report can have different permissions for different actions. New sessions, different tenants, revoked memberships, or newly updated policies can also change outcomes.

In the illustrative system, dependencies to consider include:

```text
Identity and selected tenant
Action and resource identifier
Resource state and version
Account status and membership
Policy-relevant session context
Actual policy version evaluated
Freshness of required attributes
```

You do not necessarily have to pack all these fields into one long key string. Revisions, invalidation mechanisms, or bounded reuse windows can be used. However, every factor affecting permissions must be handled explicitly; omitting a factor does not stop it from affecting the decision.

### 11.1. TTL Does Not Equal Revocation Time

Suppose, purely for illustration:

```text
00s: Membership revoked at primary source.
29s: Membership replica still stale; PDP generates a new PERMIT.
30s: Replica receives the revocation.
89s: PERMIT cached at 29s expires its 60-second TTL.
```

Even with a 60-second decision cache TTL, permissions could be used nearly 89 seconds after revocation in this scenario without invalidation or extra checks.

When analyzing revocation requirements, sum attribute propagation delay, snapshot staleness, decision retention time, and PEP enforcement timing. Numbers above are example data, not recommended configurations.

`DENY` caches also need governance. After granting membership, an old cached denial can continue blocking valid users. This is an availability and UX bug, even though it grants no extra permissions.

### 11.2. Caching Does Not Suit Every Action

A low-sensitivity read decision may allow reuse within defined bounds. Privilege-granting, permission-revoking, or bulk data-export actions may need evaluation closer to execution time.

Do not take a TTL used for read endpoints and apply it by default to all APIs. Multi-record resources and long-running actions also need authorization checks at start time, during processing, and upon releasing results.

A decision permitting creation of a report-export job also does not automatically let anyone download the output file. File download paths are separate access paths needing their own identity, scope, and controls.

## 12. Choosing Where to Deploy the PDP

Centralized policy administration can be separated from where requests are evaluated. OPA, for example, supports sidecar or node-agent models as well as centralized service models, trading off latency, resources, and network dependencies. [OPA, How to Deploy OPA](https://www.openpolicyagent.org/docs/deploy)

Options for the reporting system can be analyzed as follows:

| Option | Potential benefits | Issues to address |
|---|---|---|
| Embedded library in service | Direct calls, low communication overhead | Syncing library versions, policies, and data across instances |
| PDP beside the application | Process isolation, evaluation close to PEP | Sidecar lifecycle, readiness, and local data freshness |
| Shared PDP service | Centralized operation of decision point | Network latency, fault isolation, and serving capacity |
| Centrally managed policy, distributed evaluation | Unified governance with decisions near app | Detecting slow-updating instances and version control |

These are design directions, not a quality ranking. A small system can start with a pure evaluator class and a clean policy release process. Adding a remote service pays off only when solving concrete needs.

Placing the PDP near the PEP does not eliminate remote data dependencies. If the evaluator still queries membership over the network on every request, attribute-fetching time can dominate latency even when policy computation is fast.

For sequential flows, an approximate breakdown is:

```text
Authorization time =
    attribute retrieval
    + PDP communication
    + evaluation
    + condition checking and enforcement
```

This is an analytical model for a single request, not a performance guarantee formula. Measure percentiles, error rates, action types, and cache states; averages can hide slow evaluations hurting users.

## 13. Operational Failures Must Have Deterministic Behavior

In the report-protecting design, only a valid permit decision opens the path to reading content. The table below describes expected behavior of the example:

| Scenario | Expected behavior | Traces to distinguish |
|---|---|---|
| PDP returns `DENY` | Block access | Policy-based denial |
| PDP returns `NOT_APPLICABLE` | Block access | Missing applicable policy or out-of-scope action |
| Required attribute absent | Do not grant permission | Missing input evidence |
| PDP times out or loses connection | Do not grant permission for request | Service call error |
| Response violates schema or mismatches request | Do not use response | Contract or correlation error |
| Snapshot exceeds allowed staleness | Do not use snapshot to grant permission | Freshness requirement violation |
| PEP cannot fulfill mandatory condition | Do not release protected content | Condition enforcement error |

How HTTP errors are reported to clients is a separate API contract. Permission denials and dependency outages may require distinct status codes. Never let a desire to return a "clean" HTTP status alter resource-protection behavior.

### 13.1. Distinguishing Policy Publishing Failures from Evaluation Failures

If policy administration is temporarily down while the PDP retains a verified snapshot still meeting validity requirements, the evaluator can keep running per design. This differs from a PDP lacking valid policies or missing required data.

In the illustrative system, startup must check that necessary policies are loaded and data has reached readiness. An alive process alone is insufficient to accept data-protecting requests.

If a policy update fails, the old version can be retained within permitted bounds. However, track the actually active revision and define when an old version ceases to be acceptable. "Having a policy in memory" does not prove that policy fits current requirements.

### 13.2. Retries and Circuit Breakers

Retries on evaluation calls need time and count bounds. When the PDP is overloaded, unbounded retries can amplify load across PEP, PDP, and attribute sources.

If using a circuit breaker, open-circuit states must have explicit behavior per action group. Never let fallback libraries return `true` by default just to keep the API succeeding.

Pure policy evaluation can be retried without creating business side effects. Still, evaluation logs may record multiple entries per request. Use correlation IDs and separate attempt counts from actual business executions.

## 14. Publishing Policies and Tracing Decisions

A bug in a shared policy can affect multiple services. In the illustrative design, each release needs an identifiable revision, corresponding attribute contract, and test evidence prior to activation.

Approvals can be structured like source code changes: inspect diffs, check syntax, run allow and deny scenarios, and observe rollout. Test content must reflect business requirements, not merely confirm the engine runs.

In environments with multiple PDP instances, know which instance runs which revision. Two healthy-reporting instances running two revisions can yield different outcomes. Intentional rollouts may tolerate that difference within defined scope; the system must observe it.

Rolling back to a prior policy revision does not roll back membership data. When investigating or replaying, inspect the policy, schema, and attribute snapshot actually used together.

### 14.1. Separating Evaluation Logs from Enforcement Logs

A useful decision log for the example might contain:

```text
requestId
decisionId
callerService
subjectId or appropriately protected identifier
tenantId
resourceType and resourceId
action
effect and reasonCode
policyRevision
necessary data versions or observation timestamps
evaluation duration and cache status
```

The PEP must record corresponding enforcement outcomes. `PERMIT` at the PDP does not prove the report was successfully read. The request could cancel, the data store could fail, or the resource version could change before reading.

Conversely, seeing a data-read event without a corresponding evaluation trace may suggest an unprotected access path or incomplete observability. Investigation should distinguish these two possibilities rather than jumping to conclusions.

Do not place passwords, raw tokens, or report contents into decision logs just for "full context." If replay is needed, design minimal evidence retention with access protections and suitable retention windows. A revision set supports replay only while the system can still retrieve corresponding snapshots.

## 15. Scenarios Needed to Verify the Design

This table is a learning scenario set for the report policy, not test results from a production system:

| Scenario | Expected outcome in example | What to observe at PEP |
|---|---|---|
| Active account, same tenant, membership present, HIGH session | `PERMIT` | Only evaluated report is read |
| Subject in tenant-a, report in tenant-b | `DENY` | No metadata or sensitive content returned |
| Same tenant, missing project membership | `DENY` | Do not use general role to bypass membership |
| Membership revoked and snapshot updated | `DENY` | Cache does not continue allowing past bounds |
| Restricted report, STANDARD session | `DENY` | Step-up flow must build new context and re-evaluate |
| SUSPENDED account despite membership | `DENY` | Do not permit because another condition holds |
| Action `report:delete` sent to read-only policy | `NOT_APPLICABLE` | Do not treat "not applicable" as permitted |
| Missing required classification | `INDETERMINATE` | Do not default to a less sensitive label |
| PDP unresponsive | Service call error, no valid decision | Do not read or release data |
| Response belongs to another user's request | Do not use result | No mismatched decision binding |
| Report changes project after being permitted | Handle conflict and re-evaluate | Do not apply old-metadata permission to new state |
| Permitted to read one report, then calls list API | Evaluate permission for list operation | Do not generalize single-object permission to whole set |

A complete test case must observe both engine outcomes and side effects at the enforcement point. Asserting `effect=DENY` without checking whether data was returned misses critical integration bugs.

For list APIs, a dedicated design is needed for permission-based filtering and pagination. Fetching all reports, computing total counts, and filtering only returned content can still leak counts or metadata of unauthorized resources.

## 16. Misconceptions to Spot When Reading a PDP Design

**"The PDP is a single central server."** The PDP is a decision role. Policy administration and request evaluation can sit in different places.

**"Having a role in the token removes the need for resource evaluation."** Roles are just part of authorization data. Tenant, resource relationships, action, and current state can still decide the outcome.

**"A correct evaluation function means the system is secure."** You must also inspect attribute sources, policy scope, response contracts, enforcement paths, and the window between decision and operation.

**"Putting a PDP at the gateway is enough."** Gateways can check coarse endpoint permissions, while resource-owning services usually hold the data needed for per-object checks. Internal call paths must also be examined.

**"One PERMIT works for all subsequent operations."** Decisions have specific scope and assumptions. Reuse requires dedicated caching designs or delegation mechanisms with defined bounds.

**"On errors, let it pass to ensure availability."** In this lesson's reporting system, errors create no basis for permission. Availability must be improved through deployments, data, and latency budgets fitting product requirements.

When reading or designing an IAM flow, trace one concrete operation from verified identity, through attribute evidence and policy version, to the decision, and finally to the actual resource read or modified. That trace reveals exactly what the PDP guarantees and what the PEP must still enforce to complete access.
