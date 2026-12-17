# Auditing Schema, Sanitizer, and Policy Changes

## Objectives

Schemas, HTML sanitizers, and security policies determine how untrusted data is accepted, transformed, and emitted from an application. A small change—such as allowing an additional HTML attribute, expanding a URL scheme, raising a size limit, or changing a field type—can alter the security boundary of multiple endpoints and services.

Therefore, these changes require a clear audit history: who proposed it, who approved it, what changed, why, how it was tested, where it was deployed, and whether a rollback was needed. Auditing supports incident investigation, detects unauthorized changes, demonstrates governance controls, and identifies which policy version was active when a given payload was processed.

After this lesson, you will be able to:

- Identify which schema, sanitizer, and policy changes require auditing.
- Design audit records containing identity, timestamp, version, diff, rationale, and evidence.
- Distinguish audit logs from operational logs and debug logs.
- Establish reviews, approvals, separation of duties, and emergency change management.
- Track deployments, detect configuration drift, and correlate runtime events with policy versions.
- Store evidence securely, protect the audit trail, and execute traceable rollbacks.

## 1. Why Audit Security Changes?

A schema or policy is not merely technical configuration. It defines which data is accepted and how the application handles that data.

For example:

- Adding `style` to an HTML allowlist can permit CSS that was previously stripped.
- Permitting a new URL scheme can open new navigation or resource-loading vectors.
- Removing a JSON depth limit can increase CPU and memory exhaustion risks.
- Changing a field from integer to string can alter validation and how the data is used in downstream sinks.
- Adding a subtype to polymorphic deserialization can expand the set of instantiable classes.
- Adding a content type or header can change how browsers or downstream services interpret responses.

Without change history, when XSS, injection, malicious file uploads, or data leaks occur, operations teams struggle to determine which policy was active at the time of the incident. An audit trail must answer:

1. Who created or requested the change?
2. Who reviewed and approved it?
3. How do the old and new versions differ?
4. What is the business rationale and risk assessment?
5. Which tests ran, and where is the evidence?
6. Which environments received the change, and when?
7. Were there any subsequent rollbacks, hotfixes, or exceptions?

Auditing does not replace security testing or expert review. It provides the evidence and traceability needed to verify those controls.

## 2. Scope of Changes Requiring Auditing

Inventory all artifacts capable of altering how the system accepts, canonicalizes, sanitizes, serializes, or outputs data.

| Category | Example Changes | Impacts to Assess |
| --- | --- | --- |
| API schema | Adding fields, changing types, modifying enums, loosening ranges | New data may reach unchecked logic or sinks |
| JSON constraints | Changing max depth, max bytes, cardinality | Impacts on parsers, memory, and CPU |
| HTML sanitizer | Adding tags, attributes, URL protocols, or hooks | Expands permitted markup and behavior |
| URL policy | Changing host, scheme, port, or redirect allowlists | Open redirects, resource loading, or SSRF in server-side fetches |
| Output encoding | Changing templates, serializers, or encoders | May alter how browsers or APIs interpret data |
| Deserialization | Adding subtypes or enabling type metadata | Expands classes/types that can be reconstructed |
| File validation | Changing extensions, MIME types, signatures, or parsers | Previously rejected files may be accepted |
| HTTP policy | Changing CORS, CSP, caching, or security headers | Alters browser behavior and data accessibility |
| Logging policy | Changing fields, redaction, or retention | Impacts data leakage and investigation |
| Runtime configuration | Changing feature flags or policy references | Can alter behavior without code changes |

Do not audit only configuration files. Schemas can live in code, database migrations, API gateways, schema registries, service meshes, or admin dashboards. Identify the source of truth and actual deployment path for each policy.

## 3. Identifying a Security-Relevant Change

Not all text edits carry the same level of risk. Evaluate changes according to how they affect data and behavior.

### 3.1. Changes Expanding Acceptance

The following changes typically widen the input surface:

- Adding HTML tags or attributes to an allowlist.
- Permitting additional URL schemes, hostnames, or redirect destinations.
- Raising byte limits, depth limits, element counts, or string lengths.
- Adding enum values or deserializable subtypes.
- Loosening patterns, ranges, or validation constraints.
- Allowing new content types, file extensions, or formats.

These changes must explicitly state the rationale, affected endpoints and consumers, and tests proving the new data does not open unintended execution paths.

### 3.2. Changes Reducing or Shifting Controls

Swapping a sanitizer, encoder, parser, or middleware can alter behavior even if the surface allowlist appears unchanged. For instance, a newer parser version may handle malformed markup differently; a new serializer may alter type handling; a framework upgrade may change default auto-escaping.

Audits must record library versions, configurations, related dependencies, and regression test outcomes. Never write just “dependency upgrade” while ignoring policy impacts.

### 3.3. Emergency Changes

Hotfixes to block an active vulnerability or restore service still require auditing. Approval timelines can be compressed under an emergency change workflow, but you must record the executor, emergency rationale, scope, approver, timestamp, and a post-deployment retrospective review.

## 4. Designing Audit Records for Policy Changes

Audit records should follow a stable schema with strongly typed fields. Never cram all change details into a single free-form message.

Example record:

~~~json
{
  "event_name": "security.policy.changed",
  "schema_version": 1,
  "event_time": "2026-12-12T13:00:00Z",
  "actor_id": "user_184",
  "actor_type": "engineer",
  "action": "update",
  "resource_type": "html_sanitizer_policy",
  "resource_id": "rich_text_default",
  "previous_version": "12",
  "new_version": "13",
  "change_request_id": "CHG-2048",
  "approval_reference": "APR-991",
  "environment": "production",
  "result": "applied",
  "reason_code": "allow_required_link_attribute",
  "diff_reference": "artifact://policy-diff/sha256:..."
}
~~~

This is an illustrative schema. Field names and IDs should align with your actual change management system. Records must never contain raw payloads, secrets, access tokens, or full user-submitted content.

Key fields:

| Field | Meaning |
| --- | --- |
| event_time | UTC timestamp of the event from a trusted time source |
| actor_id / actor_type | Authenticated identity of the person or workload performing the action |
| action | Create, update, approve, deploy, rollback, or reject |
| resource_type / resource_id | Which schema, sanitizer, encoder, or policy changed |
| previous_version / new_version | Links prior and new versions |
| change_request_id | Ticket or change request documenting purpose and scope |
| approval_reference | Evidence of approval per process |
| environment | Development, staging, production, or specific environment |
| result | Succeeded, failed, rolled back, or rejected |
| reason_code | Stable reason code for querying and aggregation |
| diff_reference | Reference to an immutable diff or artifact |

You can add repository commit, build ID, deployment ID, service name, region, correlation ID, and policy checksum when those values help pinpoint the exact running artifact.

## 5. Storing Reproducible Diffs and Versions

An audit record stating only “policy changed” is insufficient for investigation. Link the event to a specific version and an inspectable diff.

### 5.1. Artifact Versioning

Every schema, sanitizer policy, and security policy should have a version or immutable identifier. Options include:

- Monotonic version numbers governed by the release process.
- Reviewed Git commits or release tags.
- Schema registry versions.
- Artifact digests/checksums for content verification.
- Policy bundle IDs tied to deployments.

Never rely solely on a filename or a `latest` tag as evidence, since contents can be mutated in place.

### 5.2. Recording Semantic Diffs

A diff should clearly show:

- Which fields were added, removed, or changed type.
- Which min/max, pattern, and cardinality constraints changed.
- Which HTML tags, attributes, protocols, or hostnames were opened/closed.
- Which directives, sources, or exceptions in CSP/CORS changed.
- Which sanitizer/parser/library versions were upgraded.
- Which endpoints, services, tenants, or environments are affected.

For generated files or formats with unstable ordering, produce canonical diffs to eliminate meaningless formatting noise. However, never ignore ordering changes if ordering affects how the policy is evaluated.

### 5.3. Storing Artifacts and Checksums

Store approved artifacts in a repository or artifact store with controlled access. Record the content digest to verify that the deployed artifact matches the reviewed artifact. A digest does not replace signatures or access controls, yet it detects tampering between review and deployment.

Do not log entire configurations containing secrets into the audit log. Separate public/non-sensitive policy rules from secret references; audit records should store only reference IDs or appropriate digests.

## 6. Approvals and Separation of Duties

The author of a change should not self-approve changes that significantly affect security boundaries whenever the organization can enforce separation of duties.

Typical workflow:

1. The proposer opens a change request describing rationale, scope, and expected impact.
2. The service owner or policy reviewer inspects the diff.
3. A security reviewer examines changes expanding input acceptance, sanitizer allowlists, output sinks, or privileges.
4. CI executes schema validation, unit/integration tests, and security regression tests.
5. An authorized release approver approves deployment per environment.
6. Deployment logs the artifact version, actor, and outcome.
7. Monitoring confirms the running policy matches the target version with no anomalous behavior.

Not every change requires the same approval tier. You can classify them:

| Change Tier | Examples | Suggested Controls |
| --- | --- | --- |
| Low | Editing descriptions or comments without semantic impact | Routine review, CI |
| Medium | Adding optional fields or adjusting non-sensitive limits | Owner review, contract tests, deployment trace |
| High | Opening HTML attributes, URL schemes, deserialization subtypes, or relaxing sanitizers | Security review, negative tests, staged rollout, rollback plan |
| Emergency | Blocking an actively exploited vulnerability | Emergency approval, logged rationale, retrospective review, heightened monitoring |

Restrict write permissions on production policies by role. Do not grant runtime service accounts permission to modify policies or delete audit records when they only need to read and enforce policies.

## 7. Tying Test Evidence to Versions

Test evidence must correspond to the exact approved artifact. A test suite run on an older commit does not prove the new commit is safe.

For schemas:

- Test valid payloads and payloads with invalid types, ranges, and cardinalities.
- Test consumer compatibility with the new version.
- Verify new fields are not exposed to mass assignment or unsafe sinks.
- Verify legacy data during migrations or revalidation.

For sanitizers:

- Verify tag/attribute/protocol allowlists before and after the change.
- Test event handlers, URL schemes, namespaces, and malformed markup.
- Check post-sanitization mutation and final browser DOM rendering.
- Run against an approved regression corpus.

For policies:

- Test realistic requests/responses and failure branches.
- Test affected endpoints, services, and environments.
- Run negative cases proving prohibited behaviors remain blocked.
- Test caching, fallbacks, and behavior when a policy fails to load.

Audit records should store outcomes, test run IDs, build IDs, and links to reports. Do not embed full test logs inside audit records; keep detailed evidence in CI systems with proper access control and retention.

## 8. Staged Rollouts and Runtime State Verification

A policy can pass review properly yet deploy incorrectly, update only a subset of instances, or be overridden by a gateway. Therefore, auditing must capture both intended changes and applied runtime state.

A deployment workflow can include:

1. Validate the artifact and signature/digest prior to deployment.
2. Deploy to staging or a canary group.
3. Confirm services loaded the exact version and checksum.
4. Run smoke tests and security regression tests.
5. Monitor error rates, validation reject rates, sanitizer reject rates, and related events.
6. Expand deployment in stages.
7. Record completion status and the list of verified instances/regions.

If policies are distributed dynamically, each service should expose active policy version metadata on a controlled health/diagnostic endpoint or telemetry stream. Do not expose sensitive policy details to public clients; expose only metadata needed for internal observability.

Never treat a deployment job exit code of 0 as proof that every instance runs the new version. Verify runtime state and detect instances still holding stale versions.

## 9. Detecting Configuration Drift and Out-of-Band Changes

Configuration drift occurs when running configuration diverges from the approved artifact. Causes include manual edits, partial rollouts, stale caches, sync failures, or automation outside the standard pipeline.

Countermeasures:

- Compare runtime checksums/versions against approved artifacts.
- Detect policy updates lacking a change request or approval reference.
- Record who made the change, and from which control plane or workload.
- Alert when sanitizer allowlists or schema constraints deviate from baselines.
- Periodically review production policies and edit permissions.
- Detect unsupported versions or vulnerable dependencies.

When drift is detected, do not blindly overwrite it before understanding the cause. Gather evidence, determine whether the change was intentional or unauthorized, assess impact, and remediate via a controlled process.

## 10. Protecting the Audit Trail Against Tampering or Deletion

An audit trail is only trustworthy if audited actors cannot silently alter the evidence. Enforce:

- Append-only or write-once permissions where supported by the platform.
- Separation between permissions to emit audit events and permissions to delete or administer logs.
- Centralized storage with independent access control and auditing.
- Retention/immutability policies matching legal and investigative requirements.
- Clock synchronization using trusted sources and UTC timestamps.
- Monitoring for changes to audit permissions, retention, and backend configuration.
- Backups and regular verification of evidence retrievability.

Hash chains or cryptographic signatures can be applied to audit streams requiring integrity verification. Such mechanisms require key management, rotation handling, and chain verification; simply adding a hash field without verification procedures does not create a trustworthy audit trail.

Do not write secrets, raw payloads, or unnecessary PII into the audit trail. Audit logs typically have long retention and broader access than business records; over-collecting turns the audit system itself into a leak vector.

## 11. Auditing Sensitive Content and Data Minimization

To prove a policy changed, storing the diff, version, digest, and ticket reference usually suffices. There is no need to copy the request content that motivated the change or full user data.

If samples must be saved for investigation:

- Define the purpose and retention limit.
- Redact tokens, cookies, passwords, keys, and PII.
- Restrict the size and content types stored.
- Enforce role-based read access for investigators.
- Audit access and exports of evidence.
- Prefer synthetic payloads or anonymized test fixtures.

When auditing a sanitizer change, storing the allowlist diff is far more useful than storing raw user HTML. When auditing a schema, storing field/type/constraint changes is sufficient; never copy production records.

## 12. Rollbacks and Compatibility Changes

Rollbacks must be auditable events, not untracked manual edits. A rollback record should link:

- The superseded version and the restored version.
- The rollback rationale and triggering event.
- The approver and the executor.
- Affected environments, services, instances, or regions.
- Post-rollback verification results.
- Data processed while the newer policy was active.

Not every change can be rolled back cleanly. For example:

- A new schema may have written data incompatible with the old version.
- A new sanitizer may have stripped markup from persisted content.
- A new policy may have admitted files or messages into the system.
- A new consumer may have written fields unknown to the old producer.

Before deployment, assess backward/forward compatibility, migrations, and handling of interim data. For input-widening changes, consider feature flags or staged rollouts to limit blast radius. During a rollback, inspect both persisted data and caches populated during the change window.

## 13. Handling Emergency Changes

When blocking an actively exploited vulnerability, an organization can invoke an emergency change workflow. The process must be fast while retaining minimum evidence:

1. Record the incident ID and justification for immediate change.
2. Identify the affected policy or service.
3. Record proposer, approver, and executor.
4. Archive the deployed diff or artifact.
5. Run minimum safety checks before or immediately after deployment per policy.
6. Verify runtime state and monitor outcomes.
7. Conduct a retrospective review, add tests, and update documentation.

Never use the emergency label to bypass auditing or maintain permanent exceptions. Every exception requires an owner, scope, expiration date, and removal plan.

## 14. Example Sanitizer Change Audit Workflow

Suppose the product requires allowing the `rel` attribute on rich-text links. This may be reasonable, yet still demands control:

**Before the change**

- Record current policy version and digest.
- Identify endpoints and templates using the sanitizer.
- Document currently permitted tags/attributes.
- Open a change request detailing the requirement and risks.

**Review and testing**

- Reviewer verifies `rel` is permitted only on `a`.
- Verify attribute values are constrained or normalized as required.
- Run the regression corpus for event handlers, URL schemes, and malformed markup.
- Inspect the final DOM in a browser.
- Save the test run ID and artifact diff.

**Deployment**

- Publish the new policy version with its digest.
- Deploy to canary and confirm runtime version.
- Monitor sanitized item counts, rendering errors, and XSS alerts.
- Expand deployment if results are healthy.

**Audit record**

- Actor, reviewer, and approver.
- Change request and rationale.
- Old/new versions with diff reference.
- Test evidence and build ID.
- Environment, deployment ID, and outcome.
- Rollback reference if needed.

This example illustrates that even a seemingly minor attribute needs clear intent, bounds, and evidence.

## 15. Testing the Audit System

Do not test only the policies; test the audit mechanism itself to ensure evidence cannot be lost or falsified.

| Category | Test Case | Expected Result |
| --- | --- | --- |
| Actor identity | Unauthenticated user or wrong service account | Cannot submit an accepted change |
| Approval | High-risk change missing an approver | Blocked or routed to emergency workflow |
| Version | Artifact lacks version/digest | Rejected for deployment by policy |
| Diff | Field, constraint, or allowlist modified | Diff pinpoints the exact modification |
| Test evidence | Tests ran on a different commit than the artifact | Pipeline detects mismatch |
| Deployment | Some instances fail to load the new policy | Rollout status is not marked complete |
| Runtime drift | Configuration edited manually | Alert and audit event emitted |
| Audit integrity | Deploy account attempts to delete records | Denied or logged by an independent audit |
| Sensitive data | Diff or metadata contains secret/PII | Redacted or excluded |
| Rollback | Restoring an older version | Event links versions, rationale, and verification |
| Emergency change | Hotfix deployed without pre-deploy review | Incident reference logged and retrospective review mandated |
| Retention | Audit record expires | Handled per retention policy with governance evidence |

Verify the entire path: event emission, collector, storage, search, export, and access control. An event emitted by the application that gets dropped at the collector still leaves an audit gap.

## 16. Implementation Review Checklist

- Have all security-relevant schemas, sanitizers, encoders, and policies been inventoried?
- Does each artifact have a version or immutable identifier and a digest?
- Do diffs explicitly show changed fields, types, constraints, allowlists, and directives?
- Do change requests capture rationale, scope, owner, and impact assessment?
- Are independent reviews and separation of duties enforced according to risk tier?
- Is test evidence tied to the exact commit, build, and artifact version?
- Do deployments record environment, instance/region, actor, and outcome?
- Can runtime verify which policy version is actually active?
- Are drift and out-of-band changes detected?
- Does the audit trail enforce proper access control, retention, and integrity?
- Do records avoid unnecessary raw payloads, secrets, and PII?
- Do rollbacks and emergency changes retain full history and retrospective reviews?
- Is the audit pipeline tested end-to-end from producer to storage and export?

Auditing schema, sanitizer, and policy changes tells the organization exactly when security boundaries shifted, by whom, and with what evidence. Version artifacts, record semantic diffs, link test and deployment evidence, protect the audit trail, and verify runtime state. Whenever a change widens accepted inputs, enforce proportionate review and testing before reaching production.
