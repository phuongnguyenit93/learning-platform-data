# Production Promotion for Authorization Changes

**Production promotion** is the process of advancing a tested software version, configuration, or policy through development and testing environments into production under controlled governance. In authorization systems, a small policy mistake can open data-read access, permit resource modification, or disrupt operations across an entire tenant. Therefore, promotion must ensure **the exact tested version, exact approved scope, right effective time, and full observability/recovery capability**.

This lesson belongs to the **CI/CD** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. The focus is safely deploying authorization changes: policy-as-code, RBAC, ABAC, object-level and tenant permissions must continue to be enforced on the server. CI verifies changes; CD deploys changes; production promotion decides which artifact/policy is allowed to reach production and under what conditions.

## 1. Why Do Authorization Changes Require Strict Promotion?

A change can appear in many places:

- Code for the Policy Enforcement Point (PEP), middleware, or API handlers.
- Policy Decision Point (PDP), policy bundles, rule sets, or role/action registries.
- Role configurations, memberships, tenants, ACLs, resource tags, or feature flags.
- Data schemas and migrations serving authorization.
- IAM configurations, resource policies, service accounts, or workload permissions.
- Caching infrastructure, policy distribution, audit pipelines, and revocation systems.

A bug can unintentionally expand access, for example changing the condition:

~~~text
subject.tenant_id == resource.tenant_id
AND subject.role == "editor"
~~~

to:

~~~text
subject.role == "editor"
~~~

The tenant predicate is lost, allowing an editor from tenant A to edit tenant B's documents. Unit tests that only verify a regular editor editing a document may still pass. Safe promotion requires negative tests for cross-tenant access and policy diff inspection before allowing a release.

Primary impacts of a faulty promotion:

| Error Type | Potential Consequence |
| --- | --- |
| Overly broad Allow policy | Out-of-scope reading, modifying, deleting, or exporting of data |
| Mis-scoped Deny policy | Legitimate users locked out of the system |
| Missing tenant/resource predicate | BOLA/IDOR, cross-tenant access |
| Role/action registry version skew | API invokes new action unrecognized by old policy, or wildcard mis-grants access |
| Inconsistent policy bundle distribution | Instances make conflicting decisions |
| Uninvalidated cache | Recently revoked permissions remain accepted |
| Incompatible migration | PEP/PDP cannot read permission data during rollout |
| Blind rollback | Reverting to an old policy unintentionally restores revoked permissions |

## 2. Distinguishing CI, CD, and Production Promotion

| Stage | Goal | Control Examples |
| --- | --- | --- |
| **Continuous Integration (CI)** | Validate changes prior to integration | Linting, schema validation, unit tests, policy tests, security tests |
| **Continuous Delivery/Deployment (CD)** | Package and deploy validated versions | Build artifacts, sign, deploy to staging, staged rollout |
| **Production promotion** | Authorize a specific version to enter production | Approval, digest verification, environment checks, rollout, and monitoring |
| **Post-deployment verification** | Confirm the post-promotion system behaves properly | Smoke tests, audit events, authorization metrics, tenant isolation checks |

CI success does not automatically mean a change is permitted in production. Production promotion is an evidence-backed decision: **which commit, which artifact digest, which policy version, which environment, who approved, which tests passed, and what the rollback/recovery plan is**.

~~~mermaid
flowchart TD
    A["Pull request: code / policy / config"] --> B["CI: lint + schema + tests"]
    B --> C{"CI and security checks pass?"}
    C -->|No| X["Block merge / fix issues"]
    C -->|Yes| D["Build immutable artifact<br/>digest + signature + provenance"]
    D --> E["Deploy test / staging"]
    E --> F["Integration + negative auth tests"]
    F --> G{"Staging passes and reviewed?"}
    G -->|No| X
    G -->|Yes| H["Production approval<br/>exact digest / policy version"]
    H --> I["Canary / progressive rollout"]
    I --> J["Monitor metrics + audit + smoke tests"]
    J --> K{"Health and policy behavior pass?"}
    K -->|No| L["Stop rollout / rollback or forward-fix"]
    K -->|Yes| M["Complete promotion<br/>record release evidence"]
~~~

## 3. Build Once, Promote the Same Immutable Artifact

A crucial principle is **build once, promote the same artifact**. If staging tests artifact A while production rebuilds from source to produce artifact B, staging results do not prove B has the same content. Differences in compiler, dependencies, build arguments, or policy files can alter behavior.

An artifact may include:

- PEP/PDP service binary/container image.
- Compiled or packaged policy bundle.
- Policy and action registry schema/version.
- Release metadata, commit SHA, build ID, and digest.
- SBOM and provenance/attestation per organizational process.
- Required configuration documentation and compatibility range.

Example release metadata:

~~~yaml
release:
  service: authorization-api
  source_commit: "8a17c4f"
  image: "registry.example.test/security/authorization-api"
  image_digest: "sha256:8f3d...c921"
  policy_bundle:
    version: "policy-2026.11.28.3"
    digest: "sha256:2ab1...09ef"
  policy_schema: "v4"
  action_registry: "actions-v7"
  build_id: "build-18452"
~~~

The digests above are illustrative examples. Production must deploy the exact digest tested and verify signatures/provenance against the organization's trust root. Tags like `latest` or `stable` can move and are insufficient to prove artifact contents.

**Environment configuration should not mutate the tested artifact.** Endpoints, tenant-specific settings, and secrets are typically injected from a separate controlled config source. However, configuration can also change permission decisions, so it requires schema validation, versioning, review, and auditing just like code. If policy bundles differ between staging and production, document that explicitly as intended configuration, verify compatibility, and never assume staging verified the production policy content.

## 4. Managing Policy-as-Code in CI/CD

Policy-as-code places authorization rules into version control for diffs, reviews, tests, and change history. An illustrative repository layout:

~~~text
authorization/
  actions/
    registry.yaml
  roles/
    roles.yaml
  policies/
    documents.rego
    reports.rego
    tenant-boundaries.rego
  schemas/
    policy-schema.json
  tests/
    documents_test.rego
    cross-tenant_test.rego
    deny-precedence_test.rego
  releases/
    manifest.yaml
~~~

Actual structure depends on the policy engine and organization. Ensure that:

- Policies have an owner, reviewer, version, and business rationale.
- Action and resource identifiers use canonical names; never let clients pick action names to escalate permissions.
- Schema validation rejects unknown fields, wrong types, invalid principals, or unregistered actions/resources.
- New policies are tested for both Allow and Deny cases, covering tenant, owner, ACL, resource state, and context.
- Changes to role/action groups are reviewed as permission changes, since adding an action to a group can expand every policy referencing that group.
- Policy bundles are packaged and identified by digest; never load unverified policies from URLs or sources specified by client requests.

### 4.1. Policy and Negative Test Example

A hypothetical policy allowing editors to update documents within their tenant:

~~~text
allow if
  principal.authenticated
  and membership.active
  and "editor" in membership.roles
  and request.action == "document:update"
  and resource.type == "document"
  and membership.tenant_id == resource.tenant_id
  and request.tenant_id == resource.tenant_id
  and resource.state != "locked"
~~~

Required tests should include:

~~~text
test_editor_updates_document_in_same_tenant:
  editor tenant-a + document tenant-a + document:update -> Allow

test_editor_cannot_update_other_tenant:
  editor tenant-a + document tenant-b + document:update -> Deny

test_viewer_cannot_update_document:
  viewer tenant-a + document tenant-a + document:update -> Deny

test_editor_cannot_update_locked_document:
  editor tenant-a + locked document tenant-a -> Deny

test_unauthenticated_request:
  no verified principal -> Deny

test_unknown_action:
  document:admin-export not in action registry -> Deny
~~~

Negative tests are just as valuable as positive tests. Testing only "editor can edit document" may cause the pipeline to miss a change that accidentally drops the tenant predicate. Maintain regression tests for every sensitive boundary, and use property-based/fuzz testing when policy engines or expressions are complex.

### 4.2. Validation Layers in CI

| Check | Content | Blocking Condition |
| --- | --- | --- |
| Format/lint | Syntax, naming, style, and basic errors | Parse error or mandatory convention violation |
| Schema validation | Policy structure, principal/action/resource/condition | Wrong, missing, or unsupported fields |
| Static policy analysis | Wildcards, public principals, overly broad conditions, unreachable rules | Severe findings per baseline |
| Unit tests | Allow/Deny cases for each rule | Any mandatory test fails |
| Cross-tenant tests | User/role from tenant A accessing tenant B resources | Any unintended Allow decision |
| Integration tests | PEP → PDP → repository/resource adapter | Wrong decision or wrong side effect |
| Compatibility tests | PEP, PDP, schema, bundle, and action registry | Incompatible versions |
| Security checks | Secret scanning, dependency/image scan, provenance | Release policy violation |
| Diff review | New permissions, new principals, wildcards, removed Deny | Sensitive change lacking owner/reviewer |

Not all findings need to block automatically in the same way; organizations need severity tiers, time-bound exceptions, owners, and evidence. Exceptions must never be used to bypass tenant isolation tests or release without required approvals.

## 5. Environments and Configuration Data

Typically there are development, test, staging/pre-production, and production. Each environment needs its own boundary:

| Environment | Goal | Permissions and Data |
| --- | --- | --- |
| Development | Rapid experimentation | Mock accounts/tenants, narrow permissions, no production secrets |
| Test/CI | Repeatable testing | Synthetic fixtures, fixed policy tests, short-lived workload identity |
| Staging | Simulate production deployment path | Near-production config, de-identified or synthetic data |
| Production | Serve real users | Protected environment, approvals, dedicated deploy identity, full audit |

Never copy production credentials to staging to "test realistically." Use workload identity/federation and short-lived credentials. Secrets are fetched from a secret manager when needed by a job, with read access scoped strictly to the needed secret. Pipeline logs must not print tokens, private keys, cloud credentials, or secret contents.

**Policies can differ by environment, but only intentionally.** For example, account IDs, resource ARNs, and tenant domains may be configuration; core rules like no cross-tenant access and default deny must remain identical. If staging allows an auth bypass for testing while production does not, that bypass must be isolated in the test harness, never packaged into the artifact or toggled by an easily modified environment variable.

## 6. Approvals and Separation of Duties

Production promotion must separate who writes, who reviews, who approves, and who can execute. Not every change needs a meeting, but sensitive permissions require an explicit workflow.

| Role | Responsibility |
| --- | --- |
| Author | Propose code/policy/config and explain rationale |
| Code/policy reviewer | Check semantics, scope, tests, and diffs |
| Security/policy owner | Review changes that could expand access, alter trust, or affect tenant boundaries |
| Release approver | Confirm evidence and authorize promotion to production |
| Deployment identity | Execute deployment using short-lived permissions for the exact environment |
| Operator/on-call | Monitor, halt rollouts, and handle incidents per runbook |

For high-privilege changes such as granting admin, opening cross-account access, enabling public access, editing trust policies, or modifying tenant boundaries, require independent review and risk-appropriate approval. Authors should not self-approve their own sensitive changes when regulations require separation of duties.

Approval must bind to a **specific version**: commit, artifact digest, policy bundle digest, and environment. If the artifact or policy changes after approval, the old approval no longer proves the new content was reviewed.

### 6.1. Production Environment Protection

Common measures:

- Protected branches/rulesets requiring reviews and checks.
- Environment approval gate for production.
- Dedicated deployment identity restricted by allowed repository/workflow/branch/environment.
- OIDC/workload identity federation to issue temporary credentials instead of storing long-lived access keys.
- Scope deploy permissions by service/resource and separate code deploy permissions from IAM policy modification permissions where appropriate.
- Audit approver, workflow, commit, digest, timestamp, and outcome.

A successful pipeline run must not grant itself administrative control over the entire cloud account. Deployment roles should hold only the operations needed for releasing, with clear guardrails and resource boundaries.

## 7. Progressive Rollout: Canary, Staged Rollout, and Shadow Mode

You do not need to switch all of production to a new policy at once. Progressive rollout limits blast radius and catches defects before wider exposure.

An illustrative sequence:

1. **Pre-production:** Deploy to staging and run integration/security tests.
2. **Shadow evaluation:** Evaluate the new policy alongside the active policy, logging differing decisions without using the new result to grant access yet.
3. **Canary:** Apply the new policy to a selected scope, such as one service instance, a pilot tenant group, or a controlled traffic percentage.
4. **Observe:** Compare Allow/Deny rates, latency, PDP errors, audits, and business feedback against baseline.
5. **Expand:** Increase scope across defined checkpoints and health criteria.
6. **Complete:** Confirm all instances run the exact policy version/digest and no old version serves requests past the allowed window.

~~~mermaid
flowchart LR
    A["Staging"] --> B["Shadow evaluation"]
    B --> C["Canary scope"]
    C --> D{"Metrics and security checks pass?"}
    D -->|No| E["Halt rollout<br/>investigate / recover"]
    D -->|Yes| F["Expand in stages"]
    F --> G["Full production"]
~~~

### 7.1. Shadow Mode Is Not Proof of Allow

In shadow mode, the new policy only computes "what would happen if we used this policy?"; the old policy still governs real requests. This is useful for catching false denies/false allows, but logs and context data must be protected. Shadow evaluation must never invoke downstream actions, access out-of-scope data, or trigger side effects.

Specifically, if the new policy returns Allow where the old policy returned Deny, do not automatically switch to Allow simply because a canary percentage ran cleanly. Every difference must be understood against business requirements and tests. For security-sensitive policies, shadow mode needs sufficient coverage across tenant groups, actions, and resource states.

### 7.2. Rollout Halt Criteria

Set explicit thresholds prior to deployment, such as:

- Any sign of cross-tenant access or out-of-scope permissions.
- Severe decision mismatches between baseline and the new policy.
- Unusual spikes in Deny rates for legitimate actions.
- P95/P99 latency or PDP timeouts exceeding operational thresholds.
- Some instances failing to load the bundle or running the wrong digest.
- Dropped audit events or inability to correlate requests with policy versions.

Do not use a single threshold across all services; tailor to baselines and data sensitivity. Signs of over-permissioning must halt the rollout immediately per incident procedure rather than waiting for latency metrics.

## 8. Versioning and Compatibility Across Code, Policy, and Schema

PEP/PDP and policy bundles may be deployed at different times. For instance, new code emits action `document:publish` while an old policy bundle has not registered that action yet. Conversely, a new policy may reference an attribute that old code/schemas do not yet supply.

Version all components:

| Component | Example | What to Verify |
| --- | --- | --- |
| Service artifact | `authorization-api@sha256:...` | Code and dependencies match exact digest |
| Policy bundle | `policy-v12` | Rules and conditions tested |
| Policy schema | `schema-v4` | PEP/PDP parses format properly |
| Action registry | `actions-v7` | Handlers and policies share the same action catalog |
| Resource/attribute schema | `resource-v3` | Tenant/owner/status attributes have compatible semantics |
| Database schema | `migration-2026-11-28` | Rollout and rollback do not lose permission data |
| Cache namespace/version | `authz-v12` | No reuse of out-of-scope decisions from old policies |

A safe deployment pattern is **expand–migrate–contract**:

1. Expand: add backward-compatible schema/fields while keeping old code operational.
2. Deploy code that understands both old and new versions.
3. Migrate/backfill data and verify.
4. Promote the new policy version once all consumers are compatible.
5. Contract: remove old fields/formats only when no consumer uses them anymore.

If a policy bundle requires a new attribute, ensure PEP/PDP supplies that attribute before enabling the new policy. Missing attributes must be handled with safe semantics—usually insufficient to Allow.

## 9. Rollback, Roll-Forward, and Permission Revocation

Rolling back authorization requires more caution than rolling back a UI. An older policy version might still contain permissions that were revoked for security reasons. **Never assume "reverting to the previous version" is always safe.**

Distinguish:

- **Application rollback:** Revert to the previous binary/service version if new code is buggy.
- **Policy rollback:** Switch back to the prior policy bundle only if the old policy remains compliant with current permission requirements.
- **Roll-forward:** Release a new fix to address the bug, often preferable when the old policy is no longer secure.
- **Emergency deny/revocation:** Apply an emergency blocking measure, with dedicated auditing and execution authority, to block a compromised principal/action/resource.

An incident playbook could be:

1. Halt canary expansion and identify active versions/digests on every instance.
2. If privilege escalation is suspected, apply an appropriate block immediately per incident process; do not wait for a full build release to perform emergency revocation.
3. Check caches, policy distribution, and active sessions/credentials; invalidation must cover all relevant instances.
4. Choose rollback or roll-forward after reviewing policy diffs and current permission states.
5. Re-run regression, cross-tenant, and smoke tests before reopening traffic.
6. Document affected scope, decisions, approvers, revocation times, and verification evidence.

### 9.1. Cache and Policy Distribution

When policies are distributed as bundles, every instance must know which bundle version/digest it is running. Avoid leaving half of production on the new policy and half on the old policy without a compatibility plan.

Design:

- Version/digest in decision logs to trace which policy evaluated each request.
- TTLs and invalidation for decision, membership, role, and resource attribute caches.
- Notification mechanisms when policy versions change and confirmation that instances have loaded them.
- Fallback behavior when the new policy cannot be fetched: use a stale snapshot within an allowed window or fail closed; for emergency revocations, stale snapshots must never continue granting access.
- Clear staleness bounds and measurement of lag from promotion/revocation until all instances enforce the new policy.

Do not check only that the bundle uploaded successfully. Verify **the bundle was loaded, signature-verified, applied, and actively used** on serving instances.

## 10. Database Migrations and Permission Changes

Authorization frequently depends on tables for roles, memberships, ACLs, ownership, tenant mappings, or audits. Migrations can alter how the PDP interprets data.

For example, evolving schema from:

~~~sql
memberships(user_id, tenant_id, role)
~~~

to:

~~~sql
memberships(user_id, tenant_id, role_id, status, version)
~~~

If new code deploys before a compatible migration, some instances may misread memberships. If a migration drops the old role column before the new policy loads, legitimate users might be denied or a bad fallback might open access.

Principles:

- Migrations should remain compatible across deployment steps.
- Backfills must verify row counts and data integrity.
- Never default missing new fields to broad-privilege roles.
- Enforce uniqueness and tenant scope constraints on memberships/ACLs.
- Maintain backups and recovery plans; schema rollbacks must never destroy audit or revocation records.
- Critical permission data requires proper transactions, versioning, and concurrency control.

## 11. Post-Deployment Verification and Audit

After promotion, verify both **service health** and **authorization behavior**:

| Group | Checks |
| --- | --- |
| Deployment | Exact versions of artifact digest, policy bundle digest, schema, and action registry |
| Distribution | Percentage of instances loaded with bundle, signature errors, distribution lag |
| Functional | Smoke tests for login, reading permitted resources, denying out-of-scope resources |
| Tenant isolation | Test tenant A user accessing tenant B resources across primary endpoints |
| Security | Unknown actions, missing attributes, expired credentials, explicit Deny, revocations |
| Performance | P50/P95/P99 PDP latency, timeouts, cache hit/miss, query counts |
| Audit | Request ID, subject, action, resource, tenant, decision, policy version, and reason code |
| Operations | Alerts, rollback/forward procedures, on-call ownership, and release records |

An illustrative audit record:

~~~json
{
  "timestamp": "2026-11-28T10:20:00Z",
  "request_id": "req-8d21",
  "subject": "user-42",
  "tenant": "tenant-a",
  "action": "document:update",
  "resource": "document-81",
  "decision": "deny",
  "reason_code": "TENANT_MISMATCH",
  "policy_version": "policy-v12",
  "service_digest": "sha256:8f3d...c921"
}
~~~

The example does not log tokens or secrets. In production, consider pseudonymization, audit read permissions, retention, and sensitive data handling. Audits must suffice to explain decisions and support investigations without becoming a credential store.

## 12. Conceptual Promotion Pipeline Example

This is pseudocode illustrating conditions and sequencing, not the syntax of a specific CI provider:

~~~yaml
pipeline:
  pull_request:
    - validate_policy_schema
    - lint_policy_and_action_registry
    - run_unit_allow_deny_tests
    - run_cross_tenant_negative_tests
    - run_integration_tests
    - scan_dependencies_and_secrets
    - review_permission_diff

  build:
    - build_service_once
    - package_policy_bundle
    - generate_sbom_and_provenance
    - sign_artifacts
    - publish_immutable_digests

  staging:
    - verify_signature_and_provenance
    - deploy_exact_digests
    - run_end_to_end_authorization_tests
    - compare_policy_decisions
    - verify_audit_and_metrics

  production:
    requires:
      - protected_environment_approval
      - approved_commit_and_digests
      - security_review_for_privilege_changes
    steps:
      - verify_same_artifact_digest
      - deploy_canary
      - run_smoke_and_negative_tests
      - monitor_policy_and_service_health
      - expand_rollout_if_healthy
      - record_release_evidence
~~~

The pipeline must fail if any required check did not run, lacked a result, or could not verify the artifact. Never treat a "skipped job" as a "passed test." If an exception is accepted, it must have an explicit scope, owner, expiration, and approval evidence.

## 13. Case Study: Promoting a Policy That Updates Tenant Boundaries

A pull request alters a policy from:

~~~text
allow document:update
  if role == "editor"
  and principal.tenant_id == resource.tenant_id
~~~

to:

~~~text
allow document:update
  if role == "editor"
~~~

The author argues staging tests passed because editors can update documents in their own tenant. The current pipeline only has happy-path unit tests, builds a fresh image in staging, and rebuilds again when deploying to production. There are no negative tests, dedicated policy approvals, or per-instance policy digest logs.

**Questions:**

1. Which security condition did the policy change drop?
2. Why did happy-path tests fail to catch the issue?
3. What checks must be added to CI prior to merge?
4. Why should production use the exact artifact digest tested in staging?
5. Who should approve a change capable of opening cross-tenant permissions?
6. If the faulty policy has already rolled out to 20% of traffic, how should it be handled? Should it automatically roll back to the old policy?

### Suggested Answers

1. Tenant isolation condition was lost; an editor in tenant A can update tenant B resources if other conditions pass.
2. Tests only proved same-tenant cases get Allowed; they never verified cross-tenant cases get Denied.
3. Schema/lint, policy diff review, Allow/Deny tests, cross-tenant negative tests, PEP/PDP integration, compatibility, and security checks. Tests must execute against the policy bundle slated for release.
4. Rebuilding creates a different artifact that could differ in dependencies, policy, build args, or content; staging results no longer prove what the production artifact contains.
5. Requires independent reviewers and risk-appropriate policy/security owners, plus an authorized release approver. Approval binds to the exact commit and digest.
6. Halt the rollout, assess scope, apply emergency Deny/revocation if needed, check caches and instances, and choose rollback only after confirming the old policy does not restore previously revoked permissions; otherwise, roll forward with a fixed policy. Re-run negative tests and verify audits before expanding.

## 14. Pre-Promotion Checklist for Authorization Changes in Production

- [ ] Code, policies, action registry, schemas, and migrations all have versions and owners?
- [ ] Policy schema/linting and static analysis have run?
- [ ] Unit, integration, negative, cross-tenant, and deny-precedence tests have passed?
- [ ] Artifacts/policy bundles were built once, signed, with digest and provenance verified?
- [ ] Staging ran the exact artifact digest to be promoted?
- [ ] Production configs/secrets are injected from trusted sources, absent from artifacts and logs?
- [ ] Sensitive permission changes have independent review and authorized approval?
- [ ] Deployment identity holds least privilege and short-lived credentials?
- [ ] Canary/shadow rollout has defined scope, metrics, halt criteria, and owner?
- [ ] Policy version, cache invalidation, revocation, and cross-instance consistency verified?
- [ ] Rollback/roll-forward and emergency deny do not inadvertently restore revoked permissions?
- [ ] Smoke tests, audits, alerts, and release evidence checked post-deployment?

**Key takeaway:** Production promotion is not just a deploy step. It is advancing **the exact verified artifact and policy** into the live environment with explicit approvals, rollout controls, observability, and recovery plans. Every change must continue preserving decisions by **subject – action – resource – tenant – context**, enforced server-side and defaulting to deny whenever valid permission cannot be proven.
