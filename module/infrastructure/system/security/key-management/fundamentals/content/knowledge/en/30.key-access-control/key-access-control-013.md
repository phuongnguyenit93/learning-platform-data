# Access review

**Access review** is a periodic or event-driven activity to confirm which identities, workloads, and administrative groups still need access to cryptographic keys, whether those permissions remain properly scoped, and whether they align with current duties. Review outcomes can be to retain, reduce, revoke, investigate, or approve a time-bound exception.

In key management, access reviews must examine both permissions to invoke cryptographic operations and permissions to administer key lifecycles. A workload might never see raw key material yet still hold `Decrypt`, `Sign`, `Unwrap`, or `Export` permissions; those permissions can cause impacts equivalent to holding the key. Conversely, an administrator can modify policies, create grants, or restore backups and thereby indirectly open key usage access.

Access review is a vital control within **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS**. It connects identity, least privilege, RBAC/ABAC, KMS/HSM, separation of duties, key inventory, auditing, and the key lifecycle. The goal is to ensure every permission retains an accountable owner, valid purpose, and clear usage scope throughout the key's existence.

## 1. Why review key access permissions?

Access permissions are typically granted when an application is deployed, an employee takes on duties, or a system needs integration. Over time, workloads are replaced, employees switch teams, tenants become inactive, keys change purpose, or policies are broadened to resolve incidents. Without reviews, old permissions can persist far beyond actual need.

Common risks:

- **Excessive permissions:** a service only needs `Encrypt`, yet still holds `Decrypt`, `Export`, or administrative permissions.
- **Orphaned identities:** service accounts, access keys, or workload identities retain permissions after the application is decommissioned.
- **Hidden inherited permissions:** group memberships, role chaining, federation, or resource policies produce broader effective access than intended.
- **Wrong scope:** tenant A's workload can use tenant B's keys or keys with a different purpose.
- **Concentrated administrative permissions:** a single principal can edit policies, create grants, or alter metadata to open access for itself.
- **Lingering exceptions:** emergency or temporary permissions never get revoked after an incident ends.
- **Missing evidence:** the organization cannot prove who certified that permissions remained needed or who is accountable for remediating findings.

An effective review does not merely confirm a list of existing permissions. It compares actual permissions against current duties, assets, workload status, and approved policies.

## 2. Scope of an access review

Key access reviews must include both direct permissions and indirect permissions capable of affecting key usage or administration.

| Permission category | Examples | Review questions |
|---|---|---|
| Key usage | `Encrypt`, `Decrypt`, `Sign`, `Verify`, `Wrap`, `Unwrap` | Does the workload still need this operation for its declared purpose? |
| Export and material read | `Export`, `GetKeyMaterial`, keystore file or HSM object access | Is there a valid reason to export or read key material? Can a key handle replace it? |
| Key administration | Create, import, edit metadata, enable, disable, rotate, schedule deletion, destroy | Does the subject hold the right role and approval workflow? |
| Policy administration | Edit key policies, IAM policies, grants, ACLs, tags, or ABAC attributes | Can the editor grant permissions to themselves or others? |
| Backup and recovery | Create backups, restore, access escrow, manage quorum | Are permissions task-restricted and dual-controlled? |
| Platform administration | HSM partitions, tokens, slots, providers, secret managers, KMS accounts | Can infrastructure permissions open paths to keys or audits? |
| Human identity access | Operators, auditors, security approvers, administrators | Do personnel still hold those duties and appropriate authentication assurance? |
| Workload access | Service accounts, pod identities, VM roles, CI/CD principals | Is the workload still active and still in need of permissions? |

Do not restrict reviews to raw key read permissions. In many systems, key material never leaves the KMS/HSM, yet a workload permitted to call `Decrypt` can still obtain plaintext. Permissions to create or edit grants can also matter more than routine usage permissions because they expand access scope to other principals.

## 3. Types of access reviews

Combine scheduled reviews with event-driven reviews. Specific schedules should reflect key criticality, data sensitivity, regulatory/contractual requirements, and internal policies.

| Review type | Timing | Example |
|---|---|---|
| Periodic review | On a defined cadence | Quarterly or risk-cycle review of production key usage permissions |
| Event-driven review | Upon significant change | Employee transfers teams, workload is decommissioned, tenant ends, or key changes purpose |
| Pre-change review | Before major permission or policy changes | Evaluate principals and grants before opening decrypt access to a new system |
| Post-incident review | After an incident or suspected credential exposure | Review all principals that accessed the key and permissions that could be abused |
| Privileged access review | Dedicated to sensitive administrative permissions | Export, destroy, policy editing, HSM administration, and break-glass permissions |
| Recertification | Owners re-confirm ongoing need | Owners attest that each entitlement still serves business operations |

Scheduled reviews do not replace event-driven reviews. If a workload is deleted today, do not wait until next quarter to revoke permissions. Likewise, a policy change affecting hundreds of keys must be checked before release and re-reviewed after deployment.

## 4. Identifying subjects and effective permissions

Before sending lists to certifiers, collect **effective access**, not just an isolated list of policies.

Permission sources may include:

- Policies attached directly to a key or key ring.
- Identity policies on users, groups, service accounts, or workload roles.
- Resource policies, key policies, and dedicated grants for a principal.
- Permissions inherited from group memberships, nested groups, or role chaining.
- Trust relationships and federation across accounts, projects, subscriptions, or tenants.
- Permission boundaries, organization policies, service control policies, or higher-level deny rules.
- ACLs, file permissions, OS permissions, keystore access permissions, and HSM administration permissions.
- Permissions capable of creating additional permissions, such as `PutKeyPolicy`, `CreateGrant`, `AttachPolicy`, `UpdateRole`, or group management.

Specific operation names depend on the KMS, IAM, and HSM. When building inventory, map them to general capability groups such as usage, export, administration, granting, backup/restore, and destruction.

### 4.1. Distinguishing granted permissions from observed usage

Granted permissions represent capability under policy; usage logs represent observed behavior over a timeframe. These two datasets complement each other:

- A principal holding permissions without usage events can still pose risk if the permissions are unnecessary.
- Recent activity by a principal does not prove current permissions remain properly scoped.
- Missing logs can result from incomplete logging, short retention, services not emitting that event type, or activity occurring in another system.
- Restore or break-glass permissions may be rarely used yet remain essential for disaster recovery; never revoke based solely on low call frequency.

Therefore, reviewers must examine entitlements, business purpose, owners, actual activity, and standby requirements together.

## 5. Required inventory for access reviews

A thorough review requires an inventory linking principal, key, action, and owner. Use stable identifiers rather than relying only on display names or aliases.

| Entity | Required metadata |
|---|---|
| Key | Key ID/version, purpose, algorithm, owner, tenant, classification, environment, status, region, rotation date |
| Principal | Principal ID, identity type, service/team, owner, tenant, environment, status, and identity source |
| Entitlement | Policy/grant ID, resource scope, action, condition, grant date, grantor, expiry, and permission source |
| Workload | Service name, namespace/account, deployment state, repository/application reference, owner, and lifecycle state |
| Review | Review ID, scope, review cycle, reviewer, deadline, policy snapshot version, and status |
| Decision | Approve, reduce, revoke, investigate, or exception; justification, certifier, and timestamp |
| Remediation | Ticket/change ID, assignee, action taken, timestamp, outcome, and verification evidence |

Do not include raw key material, passwords, tokens, or private credentials in the inventory. Reviews need metadata about permissions and assets, not secret values.

## 6. Roles and responsibilities

Access reviews must clearly assign who prepares data, who understands business needs, who approves, and who executes remediation.

| Role | Responsibilities |
|---|---|
| Key owner | Accountable for key purpose, scope, and lifecycle |
| Data/system owner | Confirms which systems or data still depend on the key |
| Workload owner | Confirms workloads and service accounts remain active and which permissions are still needed |
| Reviewer/certifier | Evaluates entitlements and records justified decisions |
| IAM/KMS administrator | Supplies permission snapshots and applies approved changes |
| Security governance | Defines criteria, reviews exceptions, and tracks critical findings |
| Auditor | Inspects process, evidence, and record integrity |

Approvers should not self-certify their own permissions whenever separation of duties can be enforced. For highly sensitive permissions such as export, policy modification, backup/restore, or destroy, require independent approval or dual control per policy.

## 7. Access review workflow

A workflow can operate through these steps:

1. **Define scope:** select keys, key groups, environments, tenants, principals, actions, and timeframe to review.
2. **Take snapshot:** collect policies, grants, group memberships, federation, key metadata, and administrative permissions at a point in time; tag with review ID and snapshot version.
3. **Compute effective permissions:** merge direct permissions, inherited permissions, policy conditions, and permissions capable of granting further permissions.
4. **Assign owners:** link each key and principal to an accountable owner; flag unowned items for investigation.
5. **Assess risk:** locate overly broad permissions, wrong tenant/purpose, orphaned principals, expired permissions, sensitive permissions, and stale exceptions.
6. **Send for certification:** provide reviewers with full context, specific permissions, original justification, observed activity, and decision options.
7. **Record decisions:** approve, reduce, revoke, investigate, or exception; require justification and expiration when needed.
8. **Remediate:** create changes/tickets, update policies or grants at source systems, and revoke related credentials.
9. **Verify:** recompute effective permissions, verify no alternate access paths remain, and confirm legitimate workloads still operate.
10. **Close review:** reconcile entitlement counts, archive evidence, record open exceptions, and schedule the next review.

```mermaid
flowchart TD
    A[Initiate review and define scope] --> B[Collect policies, grants, identities, key metadata]
    B --> C[Compute effective access and assign owners]
    C --> D[Detect excessive / orphaned / sensitive permissions]
    D --> E[Owners and reviewers certify]
    E --> F{Decision}
    F -->|Approve| G[Retain access and record rationale]
    F -->|Reduce / Revoke| H[Create remediation ticket]
    F -->|Investigate / Exception| I[Investigate or approve time-bound exception]
    H --> J[Apply changes at IAM / KMS / HSM]
    I --> J
    J --> K[Recompute permissions and test]
    G --> L[Close review and archive evidence]
    K --> L
```

A review is complete only once decisions have been executed or exceptions approved. A spreadsheet column marked “revoke” while the permission still exists in the KMS is not completed remediation.

## 8. Evaluating by action and purpose

Do not evaluate permissions solely by role name or key name. Inspect the exact operation and intended usage.

| Action | What reviewers must confirm | Indicators requiring investigation |
|---|---|---|
| `Encrypt` | Does the workload still produce data for that purpose/tenant? | Decommissioned service still holds write permissions |
| `Decrypt` | Which data does the workload still need to read and is scope bounded? | Decrypt permission across entire key ring or multiple tenants |
| `Sign` | Does the identity match signing functions and document types? | Unrelated service able to sign tokens/documents |
| `Verify` | Are public key sources and algorithms governed? | Deprecated algorithms or trust sources permitted |
| `Wrap` / `Unwrap` | Are DEK/KEK relationships and context accurate? | Workload able to unwrap many DEKs out of scope |
| `Export` | Is there a technical need and special approval? | Broad export permission, missing owner, or missing expiry |
| `CreateGrant` / policy admin | Does the principal truly need to grant permissions to others? | Caller able to create grants for itself |
| `Rotate` / `Disable` | Is the role accurate and tied to change/incident references? | Runtime workload holding key administration permissions |
| `Destroy` | Have dependencies, backups, legal holds, and approvals been verified? | One individual able to self-request and self-destroy |

`Verify` permissions usually do not carry the same impact as `Sign`, because verification uses public keys; however, public key sources, algorithms, and trust policies still require governance. Similarly, metadata read permissions are not equivalent to decrypt, yet can reveal sensitive architectural and asset information.

## 9. Identifying high-risk permissions

Reviews should categorize findings to prioritize remediation. Common red flags:

- Principals with `Decrypt` on keys protecting sensitive data without an owner or workload reference.
- A workload holding access across multiple tenants or environments without clear justification.
- Broadly granted `Export`, `CreateGrant`, `PutKeyPolicy`, `Destroy`, or HSM administration permissions.
- Human administrators holding both policy modification permissions and business key usage permissions.
- Service accounts with no remaining matching workload, repository, or deployment.
- Grants lacking expiration or created by principals that are no longer active.
- Key purpose/owner mismatching principal or application metadata.
- Break-glass, emergency tokens, or vendor support permissions still active after an incident.
- Wildcard policies allowing more keys or actions than declared requirements.
- A principal able to modify ABAC attributes that policies use to decide that principal's own permissions.

Not every wildcard is wrong in every scenario; some platforms require wildcards for resource patterns or shared services. Reviewers must demand justification, scope, compensating controls, and expiration rather than relying solely on syntax.

## 10. Evaluating ABAC permissions and attribute sources

For ABAC, reviewers must inspect both policy expressions and attribute sources. A seemingly strict policy can still misgrant permissions if `tenant`, `purpose`, `environment`, or `workloadAttested` is self-asserted by the caller.

Questions to ask:

- Which identity provider or workload platform supplies subject attributes?
- Are object attributes such as key purpose, owner, tenant, and classification protected against unauthorized edits?
- Are environment attributes such as source network, change window, and device posture verified from trusted sources?
- Do claims have valid issuer, audience, expiration, and signature?
- Does the policy enforce default deny, explicit deny, and clear handling for `Indeterminate`?
- Can any principal modify tags, groups, or policy attributes used to grant permissions to itself?
- How long can caches retain stale permissions after a principal, key, or policy is revoked?

ABAC reviews must evaluate both data governance and policy administration. If attribute sources are untrustworthy, reviewing policy expressions alone is insufficient.

## 11. Reviewing permissions on KMS and HSM

### 11.1. KMS

A KMS typically has multiple policy layers: identity policies, key policies, resource policies, grants, conditions, and account/project/organization permissions. Reviewers must combine these layers to determine effective access.

Items to verify:

- Which principals can call `Encrypt`, `Decrypt`, `GenerateDataKey`, `Sign`, `Verify`, `ReEncrypt`, or equivalent operations.
- Who can edit key policies, create/delete grants, change aliases, or modify tags affecting permissions.
- Whether policies constrain by key ID, purpose, tenant, encryption context, region, and workload identity.
- Whether grants have appropriate retiring principals, expiration, or revocation mechanisms.
- Whether cross-account/cross-project permissions have owners on both sides.
- Whether key administration permissions are separated from key usage permissions.
- Whether audit logs sufficiently trace principal, operation, key reference, and outcome.

API names and semantics vary by provider. A permission named `Decrypt` does not necessarily allow exporting key material; a schedule-deletion operation also differs from actual destruction. Reviews must map the exact APIs and semantics of the service in use.

### 11.2. HSM

For HSMs, reviews must examine users, roles, partitions, slots, tokens, key object attributes, sessions, and device administration permissions. Attributes such as `sensitive`, `extractable`, `sign`, `decrypt`, `wrap`, or `unwrap` can govern allowed operations depending on PKCS#11 and the device.

Check:

- Who can log in as SO, Crypto Officer, Crypto User, or equivalent roles?
- Who can create, import, export, back up, restore, or destroy key objects?
- Do keys carry non-extractable attributes compliant with policy?
- Does dual control/M-of-N apply to administrative and recovery operations?
- Which partitions or tokens are accessed by workloads, and are environments isolated?
- Are credentials, PINs, client certificates, and drivers/providers managed separately?
- Are any vendor/support or break-glass accounts still active?

Do not inspect only HSM user lists. A service account with access to a PKCS#11 token via a node or provider is also an access path that must be included in reviews.

## 12. Reviewing human and workload permissions

### 12.1. Humans

For users and administrators, reconcile permissions against current duties, employment status, groups, approval tiers, and authentication requirements. When personnel switch teams or leave the organization, trigger an event-driven review and revoke permissions no longer needed.

Examine privileged permissions more closely: daily administrative accounts, break-glass accounts, vendor support accounts, human-owned automation accounts, and accounts able to edit audits/policies. Never use personal accounts to run long-term workloads.

### 12.2. Workloads and service identities

For service accounts, workload roles, or machine identities, confirm:

- Is the service still deployed and does it have an accountable owner?
- Do the repository, deployment, or namespace still exist?
- Are credentials used by the exact intended workload rather than shared?
- Are permissions scoped to the exact key, purpose, tenant, and environment?
- Can the workload create additional identities/grants or edit policies?
- Is there automatic revocation when a deployment or service is deleted?
- Do credentials have appropriate TTLs/rotation, and are copies absent from CI/CD, images, or configs?

If no workload owner can be identified, never retain permissions indefinitely by default. Put the entitlement under investigation, apply temporary limits per risk policy, and require an assigned owner before closing the review.

## 13. Review decisions and remediation

Each entitlement needs an auditable decision. Use a consistent set of outcomes:

| Decision | Meaning | Next action |
|---|---|---|
| `APPROVE` | Permission remains necessary and properly scoped | Retain; record owner, rationale, and next review cycle |
| `REDUCE` | Only partial permissions or smaller scope needed | Modify actions, resources, tenants, conditions, or duration |
| `REVOKE` | No longer needed or lacks valid basis | Revoke grant/policy/identity and verify effective access |
| `INVESTIGATE` | Missing owner, conflicting data, or anomalous signs | Open investigation, assign accountable owner, and set deadline |
| `EXCEPTION` | Temporary need cannot yet fit standard policy | Approve risk, compensating controls, and expiration |

Remediation must occur at the source system. Deleting a row in a review spreadsheet does not revoke an IAM policy; deleting an alias does not revoke a grant; deleting a service account in one identity provider does not necessarily delete credentials issued in another system.

After remediation, recompute effective permissions and verify indirect access paths. For instance, removing an inline policy may have no effect if the principal still receives permissions via a group or another resource policy.

## 14. Handling exceptions

Some permissions must be retained for rare operations such as disaster recovery, CA recovery, HSM quorum, or incident response. Do not eliminate standby permissions solely because no usage logs appeared during the review period.

Exceptions require:

- Business justification and risk if revoked.
- Exact key ID/resource, principal, action, and scope.
- Owner and independent approver.
- Expiration date and re-review date.
- Compensating controls such as dual control, MFA, network restrictions, alerting, or session recording.
- Activation conditions and usage runbook.
- Evidence of revocation after expiration or event conclusion.

Never accept open-ended exceptions simply because legacy systems are hard to change. If renewal is needed, re-evaluate justification and record a new decision.

## 15. Review frequency and trigger events

Frequency should reflect risk level and organizational policy. Groupings can include:

| Risk level | Examples | Review approach |
|---|---|---|
| Very high | Root/KEK, CA signing keys, HSM admins, destroy/export permissions | Review more frequently, with dual control and event-driven reviews |
| High | Keys protecting sensitive data, broad decrypt, production signing | Review on shorter cycles and whenever owner/workload changes |
| Medium | Keys for internal services with narrow scope | Review on standard cycle and upon service changes |
| Low | Test keys or non-sensitive data | Review with environment lifecycle, auto-revoke upon expiration |

This is a reference grouping, not a mandatory schedule. Organizations must define specific intervals based on regulations, contracts, threat models, and operational capacity.

Events that should trigger immediate review:

- Personnel leave the organization or transfer to another role.
- Services, pods, VMs, repositories, or tenants are decommissioned.
- Keys change owner, purpose, classification, region, or state.
- Policies, grants, group memberships, or trust relationships change significantly.
- Incidents, credential exposures, or anomalous activities occur.
- Providers, KMS accounts, HSM partitions, or deployment architectures change.
- Exceptions approach expiration or break-glass was just used.

## 16. Automating access reviews

Automation helps collect data and flag anomalies, though permission-retention decisions require owner and policy context. A pipeline can:

1. Pull snapshots from IAM, KMS, HSM, identity providers, CMDBs, and workload platforms.
2. Canonicalize principal, key, action, and resource references.
3. Compute effective access by merging policies, grants, groups, and trusts.
4. Link entitlements to owners, services, tenants, and purposes.
5. Detect broad permissions, orphaned permissions, expired grants, and sensitive permissions.
6. Generate review items for accountable individuals.
7. Collect decisions and approvals via authenticated workflows.
8. Create remediation tickets or invoke approved APIs.
9. Run post-change checks and update review status.
10. Save snapshots, policy versions, decisions, and evidence manifests.

Never automatically revoke permissions solely because an algorithm flags “unused.” Before revoking, consider backup/restore schedules, seasonal transactions, periodic jobs, failover activities, and standby permissions. Automation can prioritize reviews or propose reductions; operations that break recoverability require explicit approval.

## 17. Example access review record

A structured record tracks each entitlement and links decisions to remediation. The JSON example below is illustrative data, not a specific provider's schema:

```json
{
  "reviewId": "KEY-ACCESS-2026-Q4-0142",
  "snapshotAt": "2026-11-28T03:00:00Z",
  "snapshotVersion": "iam-kms-export-2026-11-28T0300Z",
  "resource": {
    "keyId": "kms://prod/payments/data-key",
    "keyVersion": "v5",
    "purpose": "payment-data",
    "tenant": "tenant-42",
    "status": "ENABLED"
  },
  "entitlement": {
    "principalId": "workload://billing-api-prod",
    "principalType": "WORKLOAD",
    "actions": ["Decrypt"],
    "source": "key-policy-and-workload-role",
    "grantedAt": "2026-04-12T08:00:00Z",
    "expiresAt": null
  },
  "ownership": {
    "keyOwner": "payments-platform",
    "workloadOwner": "billing-team"
  },
  "review": {
    "decision": "APPROVE",
    "reviewer": "owner-id-018",
    "reason": "Workload still reads payment records for tenant-42",
    "decidedAt": "2026-11-28T04:00:00Z"
  },
  "evidence": {
    "policyVersion": "policy-31",
    "activityWindowDays": 90,
    "activityReference": "audit://key-access/2026-Q4/entry-142",
    "nextReviewAt": "2027-02-28T00:00:00Z"
  }
}
```

Never store tokens, passwords, or raw keys in review records. If reasons or activity must be shown, use metadata and references to controlled audit sources. `activityWindowDays` only describes the inspected log window; it does not prove all dependent systems had complete telemetry.

## 18. Java: modeling review decisions

Applications can represent entitlements, decisions, and remediation with explicit data types. The example below only models validating a decision; it does not modify policies or call KMS itself.

```java
import java.time.Instant;
import java.util.Objects;

enum ReviewDecision {
    APPROVE, REDUCE, REVOKE, INVESTIGATE, EXCEPTION
}

record KeyEntitlement(
        String reviewId,
        String keyId,
        String principalId,
        String action,
        String owner,
        String purpose,
        Instant expiresAt) {}

record ReviewResult(
        ReviewDecision decision,
        String reviewerId,
        String reason,
        Instant decidedAt,
        Instant exceptionExpiresAt) {}

final class AccessReviewValidator {
    private AccessReviewValidator() {}

    static void validate(KeyEntitlement entitlement, ReviewResult result) {
        Objects.requireNonNull(entitlement, "entitlement");
        Objects.requireNonNull(result, "result");

        if (isBlank(entitlement.reviewId())
                || isBlank(entitlement.keyId())
                || isBlank(entitlement.principalId())
                || isBlank(entitlement.owner())) {
            throw new IllegalArgumentException("Incomplete entitlement identity");
        }
        if (result.decision() == null
                || isBlank(result.reviewerId())
                || isBlank(result.reason())
                || result.decidedAt() == null) {
            throw new IllegalArgumentException("Incomplete review decision");
        }
        if (result.decision() == ReviewDecision.EXCEPTION
                && (result.exceptionExpiresAt() == null
                    || !result.exceptionExpiresAt().isAfter(result.decidedAt()))) {
            throw new IllegalArgumentException("Exception must have a future expiry");
        }
        if (result.decision() != ReviewDecision.EXCEPTION
                && result.exceptionExpiresAt() != null) {
            throw new IllegalArgumentException("Expiry is only valid for an exception");
        }
    }

    private static boolean isBlank(String value) {
        return value == null || value.isBlank();
    }
}
```

The example requires entitlements and decisions to have identifiers, reviewer, rationale, and timestamps. In production, add checks ensuring the reviewer is not the person who self-granted permissions when policy requires SoD, verify reviewer authority, check policy/snapshot versions, handle entitlement state changes mid-review, and write immutable audits. `record` and `String.isBlank()` require Java 11 or later, with `record` requiring Java 16; replace with standard immutable classes and string helper methods if using an older JDK.

## 19. Verifying remediation and closing reviews

After a reviewer chooses `REDUCE` or `REVOKE`, execute the change and verify the outcome. Verification steps should include:

- Cross-check the ticket against the exact principal ID, key ID, action, and policy/grant source.
- Verify the change was applied at IAM/KMS/HSM or the source identity system.
- Recompute effective access after the change, including inherited permissions and remaining grants.
- Confirm the principal cannot execute the revoked operation using old credentials or alternate access paths.
- Verify legitimate workloads remain operational; if disrupted, log an incident and roll back under an approved workflow.
- Record executor, timestamp, operation ID, outcome, and audit reference.
- Mark the entitlement as remediated only after verification evidence exists.

If a permission is granted via multiple sources, revoking one source does not necessarily eliminate access. For example, deleting an inline policy while a group membership still grants the same action; deleting a grant while a key policy still permits it; revoking a cloud role while tokens remain valid until expiration. Verify against platform semantics and actual effective validity windows.

## 20. Evidence and record integrity

Access review records must enable auditors to reconstruct scope, inputs, decisions, remediation, and outcomes.

An evidence package should include:

- Review ID, objective, scope, and snapshot timestamp.
- List of reviewed keys/principals/entitlements and data sources.
- Policy versions, identity/group mappings, and key metadata at review time.
- Reviewers, owners, approvers, and decision timestamps.
- Rationales for approve/reduce/revoke/investigate/exception.
- Ticket/change IDs and execution evidence.
- Recomputed effective access results after remediation.
- List of exceptions, expiries, owners, and re-review schedules.
- Manifests/hashes or record integrity protection mechanisms per requirements.

Do not record secret values, private keys, passwords, bearer tokens, or plaintext in evidence. Audit logs should be stored in an independent system with modification/deletion restrictions, synchronized clocks, and appropriate retention. If snapshots are exported to files, protect those files because they can reveal account structures, key IDs, permissions, and inter-system relationships.

## 21. Metrics for tracking access review quality

Metrics help determine whether reviews run on schedule and whether findings are genuinely remediated.

| Metric | Meaning |
|---|---|
| Review coverage | Percentage of in-scope entitlements included in reviews |
| Certification completion | Percentage of items with valid decisions |
| Overdue review items | Number of overdue items awaiting owner certification |
| Orphan principal count | Number of principals lacking an owner or workload reference |
| High-risk entitlement count | Count of export, destroy, policy admin, or broad decrypt permissions |
| Revocation/remediation rate | Percentage of findings remediated and verified |
| Mean time to remediate | Average time from decision to actual permission revocation/reduction |
| Exception age | Age of active exceptions and renewal count |
| Reopened finding rate | Percentage of findings recurring after remediation |
| Evidence completeness | Percentage of records containing complete snapshots, reviewers, decisions, and verification evidence |

Do not treat a high revocation rate as a standalone goal. A good review program may legitimately retain many valid permissions; what matters is that decisions are justified, excessive permissions are remediated, and evidence is complete.

## 22. Common mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Reviewing only users, skipping service accounts | Old workloads retain key permissions | Include non-human identities in scope |
| Inspecting only direct policies | Misses groups, grants, federation, or resource policies | Compute effective access from all sources |
| Relying solely on usage logs | Unused permissions can still be abused | Review entitlements alongside activity and business need |
| Auto-revoking rarely used permissions | Can break DR or periodic jobs | Classify standby permissions and require owner certification |
| Owners self-approving their own permissions | Lacks independent control | Enforce SoD and independent reviewers |
| Reviewing without key purpose/tenant | Cannot evaluate business scope | Link key inventory and data owners |
| Marking complete before remediation | Actual permissions remain active | Close only after verifying effective access |
| Exceptions without expiry | Temporary permissions persist indefinitely | Mandate owner, expiry, and recertification |
| Skipping policy/grant editing permissions | Principals can self-expand permissions | Include control-plane privileges in reviews |
| Not preserving snapshots/evidence | Cannot reconstruct decisions | Store snapshot versions and evidence manifests |
| Revoking one policy while missing another path | Permissions persist via grants/groups/resource policies | Recompute effective access and run negative tests |

## 23. Key access review checklist

Before closing a review cycle, confirm:

- [ ] Scope includes keys, principals, workloads, actions, and related administrative permissions.
- [ ] Snapshots have clear timestamps, data sources, and versions.
- [ ] Effective access accounts for policies, grants, groups, federation, and inherited permissions.
- [ ] Every key and principal has an owner or is flagged for investigation.
- [ ] Reviewers understand purpose, tenant, classification, and workload dependencies.
- [ ] `Decrypt`, `Sign`, `Export`, `CreateGrant`, `PolicyAdmin`, `Backup`, and `Destroy` permissions are evaluated separately.
- [ ] Human, workload, vendor, and break-glass permissions are all appropriately scoped.
- [ ] Reviewers are authorized and separated from self-granters where required.
- [ ] Every decision has justification; exceptions have owners, expiries, and compensating controls.
- [ ] Remediation is executed at source systems.
- [ ] Effective access is recomputed and negative tests are run for revoked permissions.
- [ ] Legitimate workloads remain operational after permission reductions.
- [ ] Audits/evidence contain no secret values or key material.
- [ ] Open exceptions have deadlines and re-review schedules.
- [ ] Results, metrics, and critical findings are reported to security governance.

Access reviews help organizations keep key usage permissions aligned with current needs. A quality process sees effective access across all IAM/KMS/HSM layers, ties entitlements to owners and purposes, requires reviewers to make justified decisions, and verifies permission reduction or revocation at the enforcement systems. By combining scheduled reviews with event-driven reviews, organizations reduce orphaned permissions, excessive permissions, and key misuse risks throughout their lifecycle.
