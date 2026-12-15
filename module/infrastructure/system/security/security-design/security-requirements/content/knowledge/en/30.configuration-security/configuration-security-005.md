# Secure feature flag — Security requirements specification for feature flags

## 1. Objective and scope

A feature flag is a mechanism that decides software behavior through configuration, often enabling changes without redeploying code. This lets development teams roll out features in stages, experiment with a user group, or pause a business operation during an incident.

This mechanism also introduces a new control plane: anyone authorized to edit flags can alter production behavior almost immediately. A misconfigured flag, one applied to the wrong environment, or one evaluated from untrusted data can expose features to the wrong audience, disable controls, or prolong an incident.

In the **Configuration security** chapter, this lesson aims to turn those risks into concrete, measurable, and verifiable security requirements. The material connects requirements to threat modeling, design, authorization, data, logging, recovery, and verification tests across the development lifecycle.

After this lesson, learners can:

- Distinguish release flags, experiment flags, and operational kill switches.
- Identify who may edit flags, which data may be used for evaluation, and where decisions must be enforced.
- Specify safe values when configuration is missing, malformed, or the flag management service is unreachable.
- Write verification criteria for configuration changes, caching, kill switches, and recovery.
- Manage flag lifecycles to reduce dead configuration and avoid re-activating obsolete code paths.

The time thresholds and values in examples are assumptions of an illustrative system. When applying them, re-select values based on risk, architecture, and real system capabilities.

## 2. Where do feature flags sit in the trust model?

### 2.1. Three flag types with distinct purposes

| Type | Example | What must be specified |
| --- | --- | --- |
| Release flag | Enable new checkout UI for 10% of customers | Audience, environment, default branch, and rollout-increase conditions |
| Experiment flag | Compare two product-list layouts | Grouping method, collected data, and blast-radius limits |
| Operational flag or kill switch | Stop creating new refund orders | Activation authority, effective latency, impact on in-flight work, and re-enabling conditions |

A release flag does not itself become an authorization mechanism. If a user is not permitted to issue refunds, belonging to the group with the refund UI flag enabled does not grant that permission.

Foundational controls such as authentication, resource permissions, tenant isolation, input validation, and transaction integrity must be enforced independently. Never design a flag that can bypass these mandatory controls.

A flag may be used to deploy an enhanced safeguard, such as requiring extra review for high-risk transactions. When turning off the enhanced safeguard, the approved baseline controls must still remain intact.

### 2.2. Control plane and execution path

Flag systems typically have two parts:

- **Control plane:** where flags are created, targeting rules edited, approved, and configurations published.
- **Evaluation and enforcement path:** where applications receive configuration, evaluate context, and decide whether to allow a code branch.

There are also configuration stores, caches, SDKs, sync pipelines, and audit systems. Each component can make the outcome differ from the operator's intent.

```mermaid
flowchart LR
    O["Authenticated operator"] --> C["Control plane: permissions and approvals"]
    C --> V["Validate schema, environment, and version"]
    V --> P["Publish configuration snapshot"]
    P --> E["Server-side SDK or evaluator"]
    E --> G["Enforcement point before business action"]
    U["User request"] --> A["Independent authentication and authorization"]
    A --> G
    G --> B["Business logic and data constraints"]
    C --> L["Audit log"]
    E --> M["Freshness and evaluation-error metrics"]
    G --> L
```

The diagram must be made concrete with specifics: which workloads may read which environments, which snapshot is active, and when an application must stop using an old configuration.

### 2.3. Representative assets and threats

| Asset | Threat | Consequence |
| --- | --- | --- |
| Production config edit privileges | Admin account compromised or overly broad grants | Enabling sensitive features, altering targeting, or disabling enhanced controls |
| Evaluation context | Client sends its own tenant, role, or privileged group code | Feature opened to the wrong audience |
| Distributed config artifact | Tampering, swapping environments, or replaying an old version | App applies wrong policy despite valid config format |
| Cache and fallback | Provider outage causes app to use a permissive value | Continuing business operations that needed to stop |
| SDK credentials | Server-side credential exposed to the browser | Reading configurations or accessing services out of scope |
| Audit and telemetry | Logging entire user context | Leaking personal data or secrets |
| Flag lifecycle | Expired flags still control production code | Reactivating unmaintained or untested branches |

The threat model must also consider unintentional mistakes. Selecting the wrong environment or inverting a boolean's meaning can create impact similar to an attack.

## 3. Describing a flag as a security object

Before writing an `if` condition, create a profile for the flag. A name and a boolean value are not enough.

| Attribute | Content to specify |
| --- | --- |
| Identifier and meaning | Exact behavior controlled by the flag, and which value means allowed |
| Type and impact level | Release, experiment, or operational; any data or financial impact |
| Owner | Business team, engineering team, and incident responder |
| Scope | Environment, service, tenant, region, or target group |
| Evaluation data source | Which attributes are trusted and where they come from |
| Enforcement location | Backend, worker, gateway, or UI only |
| Failure value | Absent flag, wrong type, expired, timeout, and config not yet loaded |
| Freshness | Allowed snapshot usage duration and expiration detection method |
| Change permissions | Who may create, edit, publish, re-enable, or use emergency privileges |
| Audit and alerting | Which events are stored, who receives alerts, and retention |
| Lifecycle | Review date, removal conditions, and handling of older app versions |

Abbreviated profile example:

```yaml
key: refund_creation_allowed
purpose: Allow accepting new refund orders after authorization checks
kind: operational
owner: payments-platform
environment: production
valueType: boolean
safeFallback: false
evaluationLocation: server
maxSnapshotAgeSeconds: 30
reviewDate: "2027-01-15"
```

This is an illustrative schema for a requirement profile, not a configuration directly usable across all flag products. Writing `maxSnapshotAgeSeconds` does not automatically create an expiration mechanism; the SDK or wrapper must enforce and test it.

A flag such as "require additional review" may have a safe value of `true`. Therefore, do not apply a blanket "return false on error" rule to all flags. Identify the **safe behavior** first, then select the representing value.

## 4. Specifying administrative permissions and change control

### 4.1. Permissions by action and scope

At minimum, distinguish read, propose, edit rules, publish, emergency activation, and credential management permissions. Permission scopes must account for environments and flag groups.

Example:

- Developers may propose production flag changes for services they own.
- Release roles may publish changes within their granted scope.
- For flags with financial impact, proposer and approver must be two distinct identities.
- Application identities may only read or evaluate needed configs, not edit them.
- Test environment credentials must not read or edit production configs.
- Emergency privileges must have narrow scope, time limits, and usage trails.

Example requirement:

> **FF-ADM-01:** For every publish operation on a high-impact production flag, the control plane must verify permissions by environment and flag group, and verify approval bound to the exact change version. Edits after approval must invalidate the prior approval.

Acceptance criteria include: read-only users cannot edit via API; staging-authorized users cannot publish production; proposers cannot self-approve; edited content cannot reuse approval from earlier content.

Do not check only UI buttons. Administrative APIs, automated pipelines, and service accounts must also be subject to matching policies.

### 4.2. Versioned publishing and preventing overwrites

Two people editing a flag concurrently can accidentally overwrite each other's changes. Requirements should stipulate optimistic concurrency or an equivalent mechanism: updates must declare the base version; if configuration changed, the system rejects and requires re-evaluation.

Approvals must bind to precisely identifiable content, such as a revision or digest of the change. Previews must display before/after values, environment, targeting, dependencies, and affected target groups.

For a set of interdependent flags, atomic snapshot publishing may be necessary. Do not let applications see half new config and half old config if a mixed state could violate business requirements.

### 4.3. Emergency path

Quickly halting a business operation and re-enabling it need not share the exact same workflow:

- Halting a dangerous operation may be granted to on-call operators within approved scope.
- Re-enabling requires evidence that the root cause is resolved and recovery conditions are met.
- Every emergency action requires identity, reason, ticket or incident ID, and audit.
- Emergency privilege expiration must not automatically flip flag state to reopen the operation.
- If the control plane is unreachable, a fallback response suited to the architecture must exist, be bounded, and be drilled beforehand.

Emergency procedures must be defined prior to incidents. A shared admin account does not provide reliable individual accountability.

## 5. Protecting configuration, targeting, and data

### 5.1. Integrity, provenance, and freshness

Applications must receive configuration from an approved source over an authenticated, transport-protected channel. Credentials must be scoped by function, environment, and workload; administrative credentials must not be used for read-only SDKs.

If the architecture distributes snapshots via caches, files, or partially untrusted channels, snapshot signing may be needed. In that case, specify:

- Signed content, format, and accepted algorithms.
- Trusted key source and rotation/revocation method.
- Binding to application, environment, and config set identifier.
- Version, issuance time, expiration time, and anti-replay policy.
- Behavior on invalid signature, wrong environment, expiration, or unknown key.

A valid signature proves only that the content came from the signing-key holder. It does not prove this is the latest configuration. An old snapshot can still have a valid signature.

Example requirement:

> **FF-CFG-01:** The application must not apply snapshots with wrong source, wrong environment, wrong data type, or violating the freshness policy. Rejected snapshots must not replace the currently accepted snapshot; the application applies the corresponding fallback policy when current configuration is no longer permitted for use.

If using monotonically increasing revisions in one config stream, rollbacks should be published as a new revision containing the re-selected values rather than loading an old revision and turning off anti-replay checks.

For time checks, specify the time source and clock-skew limits. Reloading the same expired snapshot must not make it fresh by resetting the local cache receipt timestamp. If the flag product lacks required attributes, build an alternative mechanism or record the real limitation rather than claiming unenforceable guarantees.

### 5.2. Targeting using trusted context

Backends must build evaluation context from verified identity and data. Never directly trust client-sent fields such as `tenantId`, `isAdmin`, `plan`, or `internalUser`.

Example requirement:

> **FF-CTX-01:** When evaluating server-side flags by tenant or product entitlement, tenant and service plan must be taken from the authenticated context and server-side data sources. Corresponding values in the request must not override these attributes.

A user may belong to multiple tenants; the system must still verify permissions for the active tenant. That a flag is enabled for a tenant does not prove the current user is a valid member.

Percentage rollouts typically provide stability only for gradual release. If users can choose their own bucketing key, they can try many values to enter the desired group. Never use rollout percentages as proof of authorization or to protect a secret feature.

### 5.3. Client-side flags and sensitive information

Browser or mobile-app flags can assist UI rendering, but clients sit outside the backend trust boundary. Users can modify local storage, requests, or executable code to toggle switches.

Therefore:

- The backend must independently authenticate, authorize, and verify business conditions for every sensitive action.
- Client credentials may hold only capabilities appropriate for public exposure; never embed server secrets.
- Never place secrets, passwords, internal tokens, or sensitive authorization logic into flag values.
- Distribute only necessary metadata; targeting lists can leak customers, test groups, or product plans.
- For offline mobile, never promise instant remote kill when devices are disconnected. Server-side effects must still remain under server control.

For external flag providers, specify transmitted context fields, purpose, access permissions, retention, and deletion mechanisms. Using pseudonymous IDs or hashing identifiers does not automatically render data anonymous; evaluate linkability and re-identification risk.

## 6. Fallback, cache, and kill switches

### 6.1. Defining behavior for each failure state

Safe behavior must be specified per flag and per scenario, rather than letting an SDK choose an implicit default.

| State | Example requirement for refund-creation flag |
| --- | --- |
| App just started, no valid config yet | Do not accept new refund orders |
| Flag does not exist or mistyped | Do not accept; emit config error signal |
| Provider temporary error, snapshot within allowed lifetime | Use snapshot only if the flag's policy permits |
| Snapshot exceeds freshness limit | Do not accept; do not extend cache age with a local read |
| Snapshot has bad signature or wrong environment | Reject snapshot; keep old version only if still valid and unexpired |
| Evaluator throws exception | Do not turn an error into an allow value |
| Worker picks up work after interruption | Check policy applying to queued work before creating new side effects |

For a flag changing only UI appearance, continuing with the last known good config may fit. For an operational kill switch with financial impact, continuing to allow indefinitely on disconnect defeats the purpose of the kill switch.

Requirements should not state "always use the last known good configuration" without lifetimes and business bounds. Similarly, fail closed must be defined by action: block new side effects while still permitting observation, investigation, and reconciliation when appropriate.

### 6.2. Effective latency must be measured at the enforcement point

Suppose the example requirement is:

> **FF-KILL-01:** After the stop command is confirmed effective by the control plane, all serving and connected instances must stop accepting new refund orders within at most 30 seconds. Instances unable to fetch new configuration must stop accepting when their active configuration hits the 30-second freshness limit.

To make this requirement feasible, constrain publishing method, distribution latency, polling or push intervals, multi-layer caches, and clock skew. Do not merely set a 30-second polling interval and conclude the 30-second target is met.

Measure from the confirmation-effective timestamp to decisions at the API or worker. For disconnected instances, test actual expiration timing. Freshness bounds must also include clock skew and config-source rules.

A dashboard showing "flag disabled" reflects only the control plane. To confirm impact, observe revisions and behavior of serving instances, including recently scaled-out, restarted, or network-partitioned processes.

### 6.3. Defining the scope of "stop"

A kill switch may block only accepting new requests, or may also need to stop workers from creating side effects from queues. These two scopes differ.

The specification must classify:

- **New requests:** check at the entry gate before recording the permitted operation.
- **Queued work:** re-check before sensitive side effects if policy requires halting the backlog.
- **In-flight work:** identify cancellation points and transitional states.
- **Side effects already occurred in external systems:** do not assume toggling a flag reverses them; require reconciliation or compensation workflows.
- **Other paths:** batches, scheduled jobs, support tools, and internal APIs must obey the same scope.

There is a gap between flag evaluation and when side effects occur. If requirements demand stopping all side effects past a precise cutoff, a single flag read at request start is insufficient. Design coordination or execution-permit checks at the impact point with suitable consistency, while accounting for external systems.

A more realistic example might specify: stop intake within 30 seconds, stop workers from starting new side effects within the same deadline, while already-dispatched calls complete and are reconciled. That scope must be accepted beforehand by the business owner.

### 6.4. Consistent evaluation within a single decision

One operation should not read interdependent flags from different revisions and combine them into an unapproved state. A valid snapshot can be captured at the start of a business decision, used consistently, and its revision logged appropriately in audit.

However, a request-start snapshot must not be used to bypass kill-switch checks at the side-effect point. Design must distinguish decision consistency from execution-capability revocation.

## 7. Specification templates and implementation

### 7.1. Sample requirements set

| ID | Requirement | Risk | Enforcement point | Acceptance criteria |
| --- | --- | --- | --- | --- |
| FF-ADM-01 | Authorization and approvals bound to exact change version | Unauthorized edits or post-approval changes | Control plane | API rejects wrong role, wrong environment, and mismatched approvals |
| FF-CFG-01 | Apply only configs matching source, environment, schema, and freshness | Forged config, wrong environment, replay | Config loader | Invalid or expired snapshots never enter evaluator |
| FF-CTX-01 | Use trusted tenant and attributes | Context spoofing, cross-tenant exposure | Backend | Request self-declaring tenant or plan cannot alter valid outcome |
| FF-BASE-01 | Flags never bypass mandatory security controls | Unauthorized access when feature enabled | Domain service | Every flag branch denies unauthorized callers |
| FF-FALL-01 | Fallbacks defined and enforced per flag | Provider outage opens business flow | Evaluator wrapper | Missing key, wrong type, timeout, and exceptions yield specified behavior |
| FF-KILL-01 | Stop within defined deadline and work scope | Side effects continue past stop command | API, worker, and cache | Effective time measured on connected and disconnected instances |
| FF-DATA-01 | Transmit only permitted context without secrets | Data leak via provider | SDK and telemetry pipeline | Actual payloads and logs contain no prohibited fields |
| FF-AUD-01 | Complete audit of sensitive changes and alerting | Uninvestigable or undetected abuse | Control plane and observability | Traceable who changed what, which revision, and alerts reach right targets |
| FF-LIFE-01 | Flags have owners and removal conditions | Old branches live indefinitely | Development process | Flag catalog identifies overdue flags and cleanup tasks |

Requirements need priority, accountable owners, and evidence storage locations. If SDK or provider product limitations exist, explicitly document gaps relative to requirements.

### 7.2. Pseudocode for a sensitive business operation

```text
createRefund(request, authenticatedContext):
    actor = requireAuthenticatedActor(authenticatedContext)
    order = loadOrderWithinAuthorizedTenant(actor, request.orderId)
    authorize(actor, action = CREATE_REFUND, resource = order)

    decision = flagPolicy.evaluateRequiredBoolean(
        key = "refund_creation_allowed",
        trustedContext = buildServerContext(actor, order),
        onUnavailable = DENY_NEW_REFUND,
        enforceConfiguredFreshness = true
    )

    if decision.doesNotPermitAction:
        recordSafeDecisionMetadata(
            action = "refund_create",
            reason = decision.reason,
            revision = decision.revision
        )
        return controlledUnavailableResponse()

    validateRefundBusinessRules(order, request)
    enqueueRefundIdempotently(order, request, decision.revision)

refundWorker(job):
    claimJobDurably(job)
    revalidateRequiredBusinessState(job)
    checkCurrentExecutionPermitIfStopPolicyRequiresIt(job)
    performExternalRefundWithStableIdempotencyKey(job)
    persistOutcomeAndAudit(job)
```

Pseudocode describes responsibilities; do not assume SDKs include these functions out of the box. The evaluator wrapper must expose value, decision source, revision, freshness, and fallback reason per contract.

A check inside the worker can still have a gap before the external call. If requirements demand cutting off side effects tighter than the defined scope, design a corresponding execution-permit mechanism; do not call an ordinary boolean check an atomic guarantee.

Never log full requests or trusted contexts. Nor rely on flags to replace idempotency, locking, or business constraints of refund operations.

## 8. Logging, monitoring, and recovery

### 8.1. Configuration change audit

Each high-impact change must record at minimum:

- Human or workload identity, action, and outcome.
- Flag, environment, base revision, and new revision.
- Change content in a form matching data classification.
- Approver, reason, or change reference.
- Request time, effective publish time, and emergency-path usage.
- Links to rollback or re-enablement actions.

Audits need appropriate write and read permissions, protection against unauthorized modification or deletion, retention periods, and investigative retrieval methods. Do not store SDK credentials or sensitive full user lists inside diffs viewable by everyone reading logs.

Requirements for "immutable audit" must be implemented through concrete storage capabilities and permissions. A log file on the same machine that an application admin can freely edit does not satisfy that requirement.

### 8.2. Observing actual decisions

Metrics and logs should help answer:

- Which revision is each instance using, how old is the config, and where did it come from?
- Are evaluation error rates or fallback usage increasing?
- Is any instance still permitting business operations past the expected cutoff?
- Are there anomalous targeting or admin permission changes?
- After re-enabling, do business errors recur?

Metrics can be tracked by critical flag, environment, service, and bounded reason categories. Do not use unbounded user IDs or tenant IDs as metric labels; that causes cardinality explosions and leaks information.

Not every evaluation of every flag needs logging. For sensitive decisions, define audit and sampling policies if appropriate so investigation needs remain met. Configuration change audits and business-impact audits serve different purposes and should correlate via revision or correlation IDs.

Example measurable requirement: alert when a production instance reports expired configuration or when a kill switch is off yet new side effects occur outside permitted scope. Thresholds, windows, and alert latencies must be filled in concretely in the project specification.

### 8.3. Recovery and rollback

Rolling back a flag value does not automatically reverse side effects already produced. The new branch may have written data, altered schemas, or sent operations to partners.

Before re-enabling or reverting to an old branch, check:

1. Does the current application version still support the intended configuration?
2. Is already-written data compatible with the old branch?
3. Should queued tasks be kept, canceled, migrated, or retried?
4. Do credentials or admin accounts need revocation and replacement?
5. Can ambiguous-outcome side effects be reconciled?
6. What evidence shows the incident's root cause has been resolved?

Recovery drills must cover control plane outage, unexpired caches, newly starting instances, and unavailable emergency-privilege holders. Steps depending on one individual need controlled fallback options.

## 9. Verification in the development lifecycle

### 9.1. From requirements to design

In the requirements phase, identify assets and damage when each flag is in the wrong state. From there, choose authorization, approval, freshness, fallback, and observability mechanisms.

In design, bind each requirement to its enforcement point. For instance, flag-edit controls sit in the control plane; cross-tenant controls in the backend; cache limits in the SDK or wrapper; backlog halting in workers. Never lump all responsibility into "the flag vendor already provides security."

Exceptions need scope, risk acceptor, expiration, and review conditions. For example, inability to guarantee updates on offline devices must be reflected in operational commitments.

### 9.2. Meaningful test scenarios

| Scenario | Evidence to observe |
| --- | --- |
| User flips flag in browser and calls API directly | Backend still enforces permissions and rejects unauthorized actions |
| Staging-authorized user calls API to edit production | Change is denied with appropriate audit |
| Edit targeting after approval | Cannot publish using the old approval |
| Load snapshot with valid signature yet wrong environment or expired | Snapshot rejected; fallback follows contract |
| Replay old revision after receiving new revision | Not applied, violating anti-replay policy |
| Provider loses connectivity while flag allows | Uses cache only within limit; then stops specified side effects |
| Control plane disables flag yet one instance misses push | Polling or expiration brings instance to safe behavior within deadline |
| New instance boots during outage | Does not use a value that implicitly enables the operation |
| Two dependent flags updated together | No mixed state violating requirements appears |
| Kill switch turns off with backlog and in-flight work | Behavior matches stop scope, with audit and reconciliation |
| Rollback after new branch wrote data | Data still handled properly or operations blocked per recovery plan |
| Telemetry sent to provider | No secrets or context fields outside allowlist |

It is unnecessary to test every combination of hundreds of flags. Identify dependencies, hazardous states, and high-impact branches; prioritize combinations that could alter security invariants. Foundational controls must be proven on both relevant enabled and disabled branches.

Testing evaluators with mocks is insufficient to prove kill-switch latency. Run integration tests or drills across real distribution paths, real cache configs, and a representative instance set. Conversely, one successful manual toggle does not replace testing error branches in code.

### 9.3. Retiring flags on time

Flags can outlive the initial release. Every flag needs an explicit review date or end condition.

When retiring:

- Confirm the target branch is stable and accepted.
- Remove obsolete code branches, dependencies, and tests.
- Account for older app versions still reading the key, especially mobile or multi-version deployments.
- Update runbooks, alerts, permissions, and related docs.
- Retain necessary change evidence per audit policy.

Never delete a key first and hope every client has the right fallback. Nor reuse an old key for a different meaning because old clients or caches may interpret it under the prior contract.

## 10. Practice exercise

A platform wants to launch a per-tenant customer data export feature while having the ability to halt rapidly if misdirected data exports are detected.

Build a specification containing:

1. Profiles for the release flag and operational stop flag, highlighting distinct purposes.
2. Diagram of the control plane, evaluation path, and export worker.
3. At least five threats, including unauthorized config edits, tenant spoofing, stale cache usage, telemetry data leakage, and unsafe re-enablement.
4. Eight requirements with IDs, owners, enforcement points, and evidence.
5. Policies for new requests, queued tasks, in-flight tasks, and already-created files.
6. Verification scenario for stop latency when an instance loses connectivity.
7. Recovery conditions and release-flag retirement conditions.

The specification must explain why someone lacking export permission is still denied while the flag is on, why provider outages do not unintentionally enable the operation, and what evidence confirms the stop command took effect. When answers tie to measurable behavior and concrete enforcing components, feature flags become a configuration mechanism governed by security requirements.
