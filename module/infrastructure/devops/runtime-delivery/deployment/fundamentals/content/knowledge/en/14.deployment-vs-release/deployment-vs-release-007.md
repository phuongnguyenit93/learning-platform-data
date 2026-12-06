# Access Control, Auditing, and Testing for Flag Changes

Feature flags allow altering application behavior via configuration without redeploying source code for every toggle. This mechanism separates deploying code into an environment from delivering features to users. However, a flag change can immediately impact business flows, data, costs, or access permissions. Consequently, flag changes require accountable owners, proper permissions, audit trails, and testing before and after application.

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, feature flag governance is part of separating deployment from release. New code may already be deployed while disabled; only when the flag is enabled for a user group is the new feature actually released to that group. Operations teams must control who can change state, in which environments, under what rollout criteria, and how to respond when metrics turn abnormal.

## 1. Distinguishing deployment, release, and feature flags

These three related concepts describe distinct actions:

- **Deployment:** delivering an artifact or application version to a runtime environment.
- **Release:** deciding to provide a feature or change to users or user groups.
- **Feature flag:** a configuration condition used to enable, disable, or select application behavior at runtime.

For example, a new version of the orders API is deployed to production, yet the `checkout-v2` flag stays off. The application continues serving the legacy checkout flow. After testing and approval, the release team enables the flag for internal employees, then 5% of users, and expands gradually.

~~~mermaid
flowchart TD
    A["Build artifact with new code"] --> B["Deploy to production"]
    B --> C["Feature flag remains OFF"]
    C --> D["Technical and operational checks"]
    D --> E["Release approval"]
    E --> F["Enable flag for small group"]
    F --> G["Monitor metrics and feedback"]
    G --> H{"Criteria met?"}
    H -- "Yes" --> I["Expand target audience"]
    H -- "No" --> J["Turn off flag / halt rollout"]
~~~

Separating deployment and release limits the scope of change at any single moment. Yet flags do not automatically make features safe. New code can still fail during initialization, data access, or background jobs even when the flag is off. Both flag OFF and flag ON states must be tested.

## 2. Feature flag types and risk levels

Not every flag has the same purpose or lifecycle. Classification determines permissions, lifespan, and appropriate testing.

| Flag type | Purpose | Example | Governance approach |
| --- | --- | --- | --- |
| Release flag | Phased release of a feature | `checkout-v2` | Has owner, rollout plan, and cleanup date |
| Experiment flag | Run experiments or A/B tests | `new-search-ranking` | Document hypothesis, control group, and test duration |
| Operational flag | Tune operational behavior or shed load | `disable-recommendations` | Has runbook, on-call owner, and emergency toggle rules |
| Permission flag | Control feature visibility or access by business entitlement | `bulk-export-enabled` | Paired with server-side authorization; never replaces permission checks |
| Kill switch | Rapidly disable a feature that could cause an incident | `payment-provider-fallback` | Clear emergency permissions, auditing, and drills |

A flag may span categories, though its primary purpose and highest risk should guide governance. Flags controlling payments, data exports, or migrations carry higher impact than minor UI flags.

### Flags are not a security authorization mechanism

A feature flag can decide whether to show a button or offer a workflow. It does not replace authentication and server-side authorization.

For example, hiding a data-export button in the UI does not stop users from calling the export API directly. The backend must still verify identity, role, data scope, and permissions on every request. When using permission flags to enable features for a group, resource access checks must still run independently.

## 3. Flag change permission model

Permissions to modify feature flags should be granted by responsibility, environment, and blast radius. Having permission to write code does not automatically warrant permission to enable flags in production.

Common roles:

- **Flag owner:** accountable for the flag's purpose, behavior, user segments, rollout criteria, and expiration date.
- **Developer:** creates flags and tests in development; may propose state changes.
- **Release operator:** executes approved rollouts and monitors outcomes.
- **Approver:** reviews risks and approves production changes per policy.
- **On-call operator:** may use restricted emergency permissions to disable flags during incidents.
- **Auditor:** reads change history and approval evidence without needing write access.

Illustrative permission matrix:

| Role | Development | Staging | Production | Audit |
| --- | --- | --- | --- | --- |
| Developer | Create and edit flags | Propose or test | No default enable permission | Read related changes |
| Flag owner | Manage metadata and rules | Propose rollout | Require approval or scoped policy rights | View own flag history |
| Release operator | Execute | Execute test rollouts | Change after approval | Record outcomes |
| Approver | No write needed | Approve when needed | Approve high-risk changes | Full evidence read access |
| On-call operator | Per policy | Per policy | Shut off kill switch or emergency rollback | Record reason and incident |
| Auditor | Read | Read | Read | Read and export reports per policy |

Real matrices depend on organization size. Smaller teams may share roles, yet high-risk changes should still receive independent review or post-change audit. Emergency permissions must be scoped to necessary actions, time-bound, and logged.

### Least privilege and permission scoping

When assigning permissions, scope by:

- **Flag:** only flags owned by the user or service account.
- **Environment:** development, staging, or production.
- **Action:** create, edit metadata, update targeting, toggle, delete, or read audit logs.
- **Project/service:** only relevant projects or services.
- **Time:** temporary permissions for a release window or incident.

Avoid sharing one global admin account across all pipelines and environments. Separate identities, short-lived credentials, and auditing establish who or which process changed a flag.

## 4. Controlled flag change workflow

A flag change should follow steps similar to a production configuration change:

1. **Propose:** state the flag, current state, desired state, environment, and affected audience.
2. **Explain purpose:** record business or operational reason, linked release/ticket, and expected outcome.
3. **Assess risk:** identify impact on data, security, performance, cost, and dependencies.
4. **Define targeting:** choose user group, tenant, region, or percentage; describe stable cohort selection.
5. **Test:** verify ON/OFF states, targeted groups, and excluded groups.
6. **Review and approve:** apply approval rigor matching environment and risk.
7. **Execute:** update the flag using an authorized identity.
8. **Monitor:** compare metrics and behavior before and after the change.
9. **Decide:** continue expanding, hold, disable the flag, or trigger recovery.
10. **Close change:** store results, update release status, and schedule flag cleanup once no longer needed.

~~~mermaid
flowchart TD
    A["Propose flag change"] --> B["Assess risk and targeting"]
    B --> C["Test ON/OFF and user groups"]
    C --> D{"Review passed?"}
    D -- "No" --> E["Revise proposal or reject"]
    D -- "Yes" --> F["Approve per environment"]
    F --> G["Operator updates flag"]
    G --> H["Audit event recorded"]
    H --> I["Monitor metrics and business impact"]
    I --> J{"Criteria met?"}
    J -- "Yes" --> K["Expand or complete release"]
    J -- "No" --> L["Turn off flag / halt rollout"]
    K --> M["Review lifecycle and cleanup"]
    L --> M
~~~

Not all changes require the same heavyweight process. Toggling an internal UI flag can use a streamlined flow; enabling payments, altering pricing logic, or opening production data exports requires stricter review.

## 5. Auditing every flag change

The audit trail must answer: who changed what, where, when, why, who approved it, and what happened.

An audit event should capture:

| Field | Content |
| --- | --- |
| Event ID | Unique identifier of the event |
| Timestamp | Time of change with timezone |
| Actor | User, service account, or pipeline identity |
| Action | Create, enable, disable, edit targeting, update rule, or delete flag |
| Flag key | Stable flag identifier |
| Environment | Affected environment |
| Before/after | State or rules before and after change |
| Targeting | Groups, percentage, tenants, or conditions applied |
| Reason | Reason, ticket, release, or related incident |
| Approval | Approver or approval ID |
| Result | Success/failure and non-sensitive error code |
| Correlation | Request ID, pipeline run, or change ID |

Example audit record:

~~~json
{
  "eventId": "flag-change-5821",
  "timestamp": "2026-12-02T09:30:00Z",
  "actor": "release-pipeline-prod",
  "action": "update_targeting",
  "flagKey": "checkout-v2",
  "environment": "production",
  "before": {
    "enabled": true,
    "percentage": 5
  },
  "after": {
    "enabled": true,
    "percentage": 10
  },
  "reason": "Expand canary after verification",
  "approvalId": "change-5821",
  "result": "success",
  "pipelineRun": "release-9032"
}
~~~

The record above illustrates metadata only. Never log tokens, passwords, cookies, personal data, or sensitive request payloads in audit events.

### Protecting audit integrity

Store audit logs where actors cannot arbitrarily alter or delete their own trails. Use append-only permissions, centralized storage, retention policies, time synchronization, and alerts if log delivery stops.

If the flag provider offers built-in audit logs, verify retention periods, export capabilities, read permissions, and linkage to organizational tickets/approvals. Do not rely solely on UI-displayed history if records can be purged or expire.

## 6. Targeting and group distribution

Feature flags can apply to all users or a defined audience:

- By user ID or account ID.
- By tenant or organization.
- By region or cell.
- By internal/beta group.
- By traffic percentage.
- By defined attributes or segments.

Targeting needs explicit rule precedence. For instance, an internal-staff rule may evaluate ahead of a system-wide percentage rule. If multiple rules match without defined precedence, outcomes become unpredictable.

### Stable grouping

For percentage rollouts, systems typically hash a stable identifier to pick cohorts. The same user should keep receiving the same result over time instead of flipping between old and new versions on every request.

Pick the key matching the goal:

- User ID when per-user consistency is desired.
- Tenant ID when releasing by organization.
- Account ID when data or billing is managed per account.

Avoid using IP addresses as the sole identifier when users switch networks or share IPs. Do not write raw personal data into audit logs; prefer internal IDs or controlled reference identifiers.

### Verifying excluded groups

Testing must confirm more than just that selected users see the new feature. Verify that excluded users still receive the legacy behavior, especially when targeting relies on tenant, region, role, or potentially missing attributes.

When targeting attributes are absent or invalid, define safe defaults. For instance, if tenant identity cannot be resolved, do not automatically grant access to high-risk features.

## 7. Designing default states and failure behavior

Every flag needs an explicit default state. When the flag provider is unreachable, caches expire, or the app has not loaded rules yet, the app needs an appropriate fallback.

Examples:

- New release flag: default OFF if no release decision has been made.
- Kill switch: fallback must preserve defined safe behavior; for features risking data loss or runaway costs, disabling may be required.
- Operational flag: select fallback based on impact when config cannot be read.
- Permission flag: never treat flag evaluation failure as granting access; backend authorization must still deny when permissions cannot be verified.

No single fallback value fits every flag. Owners must specify what happens when the flag service is unavailable, rules are invalid, or caches are stale.

### Snapshots and consistency

If a request reads a flag multiple times during execution, rules could change mid-flight. For critical workflows, evaluate flags once at the request or transaction boundary and carry that decision throughout the flow.

For changes spanning multiple services, understand the provider's propagation mechanism and sync lag. Some instances may receive updated rules earlier than others. Where high consistency is required, use version/config revisions and verify state propagation.

## 8. Testing flag changes

Feature flag testing must cover both states and how states are selected. Testing only the new code path with the flag ON is insufficient.

### Baseline state testing

For each flag, verify at least:

1. Flag OFF: application maintains existing behavior and never accidentally runs new code.
2. Flag ON: new behavior matches its defined contract.
3. Missing flag: application applies the designed fallback.
4. Flag service error or timeout: application obeys defined fail-safe/fail-closed policy.
5. Targeting mismatch: users outside the cohort do not receive the feature.
6. Targeting match: users inside the cohort receive the expected feature.
7. Malformed value or rule schema: application rejects or falls back safely.

### Transition testing

Some bugs appear only when flags change while the application is running:

- OFF switching to ON with requests in flight.
- ON switching to OFF during long-lived sessions or jobs.
- Rollout percentage rising from 5% to 10%.
- Aliases or segments changing.
- Flag provider disconnecting and reconnecting.
- New instances booting while rules are being updated.

For operations with side effects, ensure transitions do not create duplicate transactions, lost updates, or incompatible concurrent flows.

## 9. Testing flag combinations

An application with many flags can produce vast numbers of state combinations. With \(n\) independent flags, the maximum number of ON/OFF combinations is:

\[
2^n
\]

Examples:

| Flag count | ON/OFF combinations |
| ---: | ---: |
| 2 | 4 |
| 3 | 8 |
| 5 | 32 |
| 8 | 256 |
| 10 | 1,024 |

Exhaustively testing every combination is rarely required. Identify flags that interact or mutate the same data flow, then prioritize:

- High-risk combinations.
- Combinations actively used in production targeting.
- Default and fallback states.
- Pairwise testing so every value pair of key flags is covered.
- Invalid combinations that must be blocked or explicitly handled.

If two flags govern two different data-write approaches, test both ON together as well as one ON and one OFF. Never assume flags are independent if they touch the same schema, API, or business workflow.

### Example test matrix

Suppose there are two flags: `checkout-v2` and `new-tax-engine`.

| `checkout-v2` | `new-tax-engine` | Primary check |
| --- | --- | --- |
| OFF | OFF | Existing checkout flow and legacy tax calculation |
| ON | OFF | New checkout compatible with legacy tax outputs |
| OFF | ON | Legacy checkout compatible with new tax engine |
| ON | ON | Both changes coordinate properly; data and totals remain consistent |

If the ON/ON combination is unsupported, add a rule preventing simultaneous activation and a test verifying that guard works.

## 10. Layered testing strategy

A strong testing strategy combines multiple layers:

| Layer | Scope | Goal |
| --- | --- | --- |
| Unit tests | Flag evaluation logic and both code branches | Verify conditions and fallbacks |
| Integration tests | Flag provider, caches, databases, and dependencies | Verify real interactions |
| Contract tests | APIs or events between old and new versions | Verify coexistence compatibility |
| End-to-end tests | User flows across the system | Verify UX and business outcomes |
| Security tests | Targeting, permissions, and server endpoints | Ensure flags cannot bypass authorization |
| Operational tests | Kill switches, flag service disconnects, propagation | Verify incident response readiness |

Name tests after behaviors and flag states rather than just flag keys. For example, "users outside canary cohort continue creating orders via legacy flow" expresses outcomes better than a generic test named "checkout-v2 false."

## 11. Phased rollout of flag changes

A flag change can be released progressively:

1. **Internal:** enable for employees or test accounts.
2. **Small cohort:** enable for a small user group or pilot tenant.
3. **Canary percentage:** enable a small percentage, such as 1% or 5%, where bucketing fits.
4. **Progressive expansion:** raise through predefined milestones while checking metrics after each step.
5. **General availability:** enable for all eligible audiences.
6. **Cleanup:** remove old code branches and flags once flag-based rollback is no longer needed.

Define observation duration and decision criteria at every stage. Do not raise percentages just because no errors appeared in the first few requests.

### Guardrails and stop criteria

Metrics to monitor vary by feature:

- Error rate and failed request ratio.
- p95/p99 latency.
- Transaction success rate.
- Duplicate transactions, wrong totals, or data inconsistencies.
- CPU, memory, connection pools, and queue backlogs.
- Retry rates, timeouts, and dependency errors.
- Abnormal cost or resource consumption spikes.
- User complaints or feedback.

Define stop criteria before rollout. For instance, if payment error rates exceed threshold during the observation window, halt percentage increases and shut off the flag per the runbook. Separate pre-existing baseline errors from regressions introduced by the release.

## 12. Kill switches and incident response

A kill switch is a flag enabling rapid shutoff of a high-impact feature. It is valuable when:

- An external dependency suffers an outage.
- A feature drives up errors or latency.
- Background tasks cause overload or build backlogs.
- A new flow corrupts data.
- An integration risks unintended charges or transactions.

Kill switches require:

- Owners and on-call engineers who know the flag's location and meaning.
- Restricted, audited emergency permissions.
- Tested safe fallbacks.
- Independence from the failing component itself whenever avoidable.
- Runbooks describing post-shutoff verification.

Disabling a flag does not always reverse side effects that already occurred. If new code wrote data under a different schema, emitted messages, or executed transactions, handle data and dependencies separately. Kill switches prevent new actions from continuing; they do not undo prior ones.

## 13. Flag lifecycle and cleanup

Long-lived flags bloat code complexity and test state counts. Each flag should record metadata:

- Stable key and purpose description.
- Responsible owner or team.
- Flag type and risk level.
- Creation date, review date, and target expiration date.
- Applicable environments and user segments.
- Default state and fallback when the provider fails.
- Related release/ticket.
- Criteria for removal or conversion into permanent config.

Once a feature is fully released and no longer needs flag-based rollback, teams should:

1. Confirm no active targeting or experiments remain.
2. Choose the final default behavior.
3. Remove unused code branches and tests specific to the old flag.
4. Remove the flag from the provider after the simplified code is safely released.
5. Retain audit history per retention policy.
6. Update the inventory and close tickets.

Never delete a flag from the provider before code stops referencing it. Deleting configuration prematurely can push applications into unintended fallbacks or split state across instances.

## 14. Example: releasing `checkout-v2`

An engineering team deployed `checkout-v2` code to production. The flag is created in an OFF default state owned by the Checkout team. The goal is migrating payment traffic gradually while preserving the ability to fall back to the legacy flow.

Process:

1. Developers test both OFF and ON in development.
2. QA tests combinations with the `tax-engine` flag and confirms totals, taxes, and fees match without discrepancies.
3. The flag owner documents the rollout plan, stop criteria, and cleanup deadline.
4. An approver reviews the production change; the release operator receives scoped permission specifically for `checkout-v2`.
5. Enable for internal staff and one pilot tenant.
6. Monitor payment success rate, p95 latency, gateway errors, and duplicate transactions.
7. Expand to 5%, then 20% as guardrails pass.
8. If errors cross thresholds, the on-call operator shuts off the flag and confirms new requests return to the legacy flow.
9. Once at 100% and stable, the team schedules removing legacy code and the flag.

Audit records log actor, environment, before/after percentages, approval ID, ticket, timestamp, and outcome. No card numbers, payment tokens, or credentials appear in the audit log.

This example demonstrates that a flag toggle is a production-impacting release action. It deserves permissions and testing commensurate with its risk, even though it creates no new deployment.

## 15. Common mistakes

**Giving every developer permission to enable production flags:** coding rights and release rights are distinct scopes. Separate roles and restrict access by flag and environment.

**Logging only the final state:** without before/after values, actor, and reason, investigating why a feature turned on becomes difficult. Keep full audit trails.

**Using flags instead of authorization:** hiding UI does not secure APIs. The backend must verify permissions on every request.

**Testing only flag ON:** OFF paths, fallbacks, and state transitions can also fail. Cover both states and provider outages.

**Enabling interacting flags together without testing:** can trigger unsupported code combinations. Maintain combination matrices and blocking rules.

**Unstable targeting:** users repeatedly switch cohorts or see inconsistent UX. Use stable identifiers and deterministic bucketing.

**Missing or undrilled kill switches:** during an incident, responders may not know which flag to toggle or lack permission to act.

**Assuming turning off a flag restores data:** prior side effects may persist. Assess data, queues, and transactions separately.

**Leaving flags around indefinitely:** stale flags multiply code branches and testing cost. Assign owners, review dates, and cleanup tasks.

## 16. Flag change governance checklist

- [ ] Every flag has a purpose, type, owner, and review date.
- [ ] Default states and flag-provider failure behaviors are defined.
- [ ] Create, edit, toggle, and delete permissions are restricted by role, flag, and environment.
- [ ] Production changes carry a reason, ticket/release link, and proper approval.
- [ ] Targeting and cohorts are clearly documented with stable selection.
- [ ] Audits log actor, timestamp, environment, before/after, reason, and outcome.
- [ ] Audit logs are protected against tampering/deletion and omit secrets/unneeded PII.
- [ ] Backend enforces authorization independently of feature flags.
- [ ] Tests cover OFF, ON, missing flag, provider failure, and targeting mismatches.
- [ ] Key flag combinations and state transitions have been tested.
- [ ] Rollouts have clear milestones, observation windows, and guardrails.
- [ ] Kill switches have owners, emergency permissions, and drilled runbooks.
- [ ] Post-release, flags are reviewed and cleaned up when no longer needed.

## Conclusion

A feature flag change is a release action capable of directly impacting users even without deploying a new artifact. Safe governance requires role- and environment-scoped permissions, before/after auditing with reasons, testing across states and flag combinations, and phased rollouts backed by guardrails. When every flag has an owner, fallback, kill switch, and cleanup deadline, organizations can decouple deployment from release while preserving control and traceability.
