# Rotate key permission

Rotate key permission is the process of rotating access permissions for cryptographic keys across the lifecycle of workloads, personnel, applications, and security policies. The process may include granting new permissions to a replacement principal or role, verifying the new permissions work properly, and then revoking old grants. The goal is to maintain required access while removing grants that are outdated, overly broad, or no longer within the trust scope.

In the SECURITY_KEY_MANAGEMENT_FUNDAMENTALS module, permission rotation is part of key access control. It involves identities, policies, operation permissions, auditing, and recoverability. Distinguish rotating permissions from cryptographic key rotation: changing permissions does not change key material; changing key material likewise does not automatically remove old principals from policies.

## 1. What is rotate key permission?

Key access permissions are typically granted to a principal such as a machine identity, service account, application, operations group, or administrative role. A grant may permit a principal to perform certain operations on a key resource under specific conditions.

Permission rotation is the planned replacement or renewal of grants. Examples:

- A service migrates from an old service account to a new workload identity.
- An operations team changes members and needs to revoke permissions of departed personnel.
- An application transitions from broad `Decrypt` permissions to permissions restricted to a single key and a single tenant.
- An old access role is replaced with a new role having tighter durations and conditions.
- An administrative credential is suspected compromised and permissions tied to that principal must be replaced or revoked.

Permission rotation is not merely renaming a role or creating a new policy version. The process must ensure the new principal truly has the exact right permissions, the old principal loses permissions at the right time, and all operations are recorded.

## 2. Distinguishing permission rotation and key rotation

These two activities often occur together but address different risks:

| Activity | What changes | Goal | Example |
|---|---|---|---|
| Permission rotation | Principals, roles, grants, policies, or credentials allowed to use the key | Remove old permissions, reduce access scope, and maintain access for valid workloads | Migrate an application to a new machine identity then revoke the old identity |
| Cryptographic key rotation | Key material or cryptographic key version | Reduce key material usage duration, meet cryptoperiod, or respond to suspected key exposure | Generate a new key version and encrypt new data with that version |
| Credential rotation | Tokens, passwords, access keys, or certificates proving identity | Reduce risk of credentials being copied or persisting too long | Replace a client secret and revoke the old secret |

Changing permissions does not re-encrypt data already encrypted under the old key. Changing key material also does not guarantee the old principal loses access if the new policy still permits that principal. An operational plan must specify which activities are required and the dependency order between them.

## 3. When is key access permission rotation needed?

Permission rotation can be triggered on a schedule or by events:

- Workloads are redeployed, or change clusters, namespaces, service accounts, or platforms.
- Personnel change roles, switch teams, or leave the organization.
- An application is split into multiple services with separate permission boundaries.
- Granted permissions no longer match actual duties or exceed needs.
- Credentials, tokens, certificates, or workload hosts are suspected compromised.
- Security policies change, requiring shorter grant lifetimes or additional context conditions.
- Systems migrate from static credentials to workload identities or short-lived credentials.
- A key moves to another KMS/HSM, tenant, or new governance boundary.

Do not wait for periodic review cycles if an event has undermined trust in a principal or credential. In emergencies, revoke affected permissions per incident response workflows and assess impact on dependent workloads.

## 4. Permission model to review before rotation

Before replacing grants, fully understand current permissions. A policy is typically evaluated across these components:

1. **Principal:** which user or workload is granted permissions.
2. **Action:** which operations are allowed, such as `Encrypt`, `Decrypt`, `GenerateDataKey`, `Sign`, `WrapKey`, or `UnwrapKey`.
3. **Resource:** which key or group of keys is accessed.
4. **Condition:** conditions regarding environment, tenant, time, call source, workload claims, or encryption context.
5. **Effect:** allow or deny; must account for other applicable policies.

Effective permissions can result from combining multiple policy layers: IAM, key policies, grants, resource policies, session policies, permission boundaries, or HSM policies. Deleting a single grant does not guarantee permissions are gone if the principal is still granted access through another path.

~~~mermaid
flowchart TD
    A[Principal requests key operation] --> B[Identity policy]
    B --> C[Key/resource policy]
    C --> D[Grants and session constraints]
    D --> E[Condition/context]
    E --> F{Effective permissions allow?}
    F -->|Yes| G[Execute operation]
    F -->|No| H[Deny]
~~~

During review, inspect both direct permissions and permissions inherited through groups, role assumption, service account bindings, or wildcards. A policy restricting `Decrypt` to a specific key might still be broadened by another policy granting `kms:*` or permissions across all keys.

## 5. Permission rotation design principles

A sound process follows these principles:

- **Least privilege:** new permissions include only the actions and resources the workload genuinely needs.
- **Dedicated identity:** avoid transferring a shared grant from an old principal to another generic principal.
- **Verifiable change:** confirm the new grant via real operations and audit logs.
- **Explicit revocation:** pinpoint the exact old grants, policy statements, role bindings, or credentials to remove.
- **Avoid unintended permission gaps:** coordinate change timing with active workloads and live connections/sessions.
- **Rollback capability:** retain prior policy versions or configurations during a controlled transition window.
- **Separation of duties:** requester, approver, and executor of sensitive changes should not implicitly be the same principal.
- **Complete audit:** log the acting identity, change scope, justification, timestamp, and outcome.

Permission rotation should not create a new grant with broader permissions simply to avoid disruption. If old permissions are unclear, determine actual needs before creating replacement permissions.

## 6. Phased rotation workflow

A typical permission transition can be divided into phases:

~~~mermaid
flowchart TD
    A[Inventory current permissions] --> B[Design new principal/policy]
    B --> C[Approve change]
    C --> D[Issue new grant]
    D --> E[Test operations and audit]
    E --> F{New workload operates properly?}
    F -->|No| R[Rollback or adjust]
    F -->|Yes| G[Migrate workload to new identity]
    G --> H[Monitor connections and errors]
    H --> I[Revoke old grant]
    I --> J[Verify old permissions removed]
    J --> K[Close record and audit]
~~~

**Phase 1 – Inventory:** list key resources, principals, grants, policy statements, credentials, dependent workloads, and actual operations in audit logs. Distinguish actively used permissions from permissions that exist without remaining need.

**Phase 2 – Design:** define the new principal, actions, resources, and required conditions. Review credential lifetimes, token refresh mechanisms, and how the application obtains the new identity.

**Phase 3 – Approval:** document justification, scope, accountable owner, deployment window, success criteria, and rollback plan.

**Phase 4 – Issue new permissions:** add grants or policies for the new principal. If the platform supports time-bound grants, set expiration matching the purpose and transition window.

**Phase 5 – Test:** execute the exact required operations on the exact keys in the appropriate environment. Test both permitted cases and cases that must be denied.

**Phase 6 – Migrate workload:** configure workloads to use the new identity, update credential providers, and refresh sessions per platform guidance.

**Phase 7 – Revoke old permissions:** once the new workload operates stably, remove old grants, policy statements, or role bindings; revoke old credentials if needed.

**Phase 8 – Verify:** verify the old principal is denied, the new principal retains only intended permissions, and audit logs accurately reflect the change.

## 7. Grant new permissions first, revoke old permissions later

For non-emergency changes, a two-phase transition reduces disruption:

1. Grant minimum permissions to the new principal within the transition scope and timeframe.
2. Switch workloads to the new principal and verify valid operations.
3. Revoke old grants once workloads no longer use them.

During the transition window, both the old and new principals may be allowed simultaneously. This is a temporary expanded-access window, so set an end deadline, monitor usage, and never let the dual state linger indefinitely.

If old credentials are suspected exposed or the old principal is attacker-controlled, emergency revocation takes priority over continuity. In that case, accept potential workload disruption, restrict network access, or halt services while provisioning the new identity.

Do not delete old permissions solely based on a successful deployment. Confirm old instances, jobs, workers, batch processes, and connection pools have switched to the new identity; some processes cache credentials longer than deployment duration.

## 8. Safe policy modification and versioning

Key policies are sensitive configurations. Manage policies as versioned, reviewable changes:

- Store desired policies in a controlled configuration management system.
- Review diffs to identify added/removed principals, actions, resources, and conditions.
- Use automated checks to detect wildcards, runtime administrative permissions, and cross-environment permissions.
- Roll out changes in waves or by environment before broad deployment.
- Save before/after policy snapshots alongside approval metadata.
- Verify effective policies after updates, because multi-layer policies can interact.

Conceptual diff illustration:

~~~diff
- principal: workload://prod/legacy-invoice
- actions: [Encrypt, Decrypt, CreateGrant]
- resource: key://prod/*
+ principal: workload://prod/invoice-api-v2
+ actions: [Decrypt]
+ resource: key://prod/invoice-data
+ condition:
+   environment: production
+   purpose: invoice-read
~~~

This only illustrates narrowing permissions. Actual policy syntax depends on the KMS/IAM provider. Never apply a diff like this without first confirming whether `CreateGrant` was used by the old workload and whether the new workload genuinely needs only `Decrypt`.

If the platform supports policy versioning, know which version is active and how to rollback. Policy rollbacks should not restore permissions previously revoked for a security incident without incident response approval.

## 9. Permission rotation with KMS and HSM

A KMS may manage grants, key policies, and IAM permissions at the service layer. An HSM may manage users, roles, partitions, sessions, key object attributes, and per-device operation permissions. Specific mechanisms differ across providers.

When rotating permissions in a KMS:

- Check both IAM policies and key policies; one layer can grant or constrain permissions of the other.
- Inspect active grants and principals authorized to create grants.
- Revoke old grants by grant ID or equivalent mechanism.
- Verify policy propagation time and behavior of already-issued credentials/sessions.
- Monitor audit events for `CreateGrant`, `RevokeGrant`, `PutKeyPolicy`, or equivalent operations.

When rotating permissions in an HSM:

- Identify clients, tokens, partitions, and roles currently in use.
- Create or issue new credentials per HSM administration procedures.
- Assign minimum object permissions for required operations.
- Test using the exact provider/PKCS#11 library and key objects on the device.
- Revoke old client credentials or permissions.
- Inspect active login sessions and HSM audit logs.

Do not assume revoking an IAM grant automatically terminates an already-authenticated HSM session, or that changing a KMS policy immediately invalidates all issued credentials/sessions. Verify the exact platform semantics and effective lifetimes.

## 10. Example: migrating permissions for a Java workload

Suppose the `invoice-api` service currently uses an old machine identity `invoice-service-v1`. The service needs `Decrypt` permission on the `invoice-data` key to read data. The operations team transitions to a new identity `invoice-service-v2`.

| Step | Principal v1 | Principal v2 | Verification |
|---|---|---|---|
| Before change | Has `Decrypt` | No permissions yet | Record baseline audits and confirm active workload |
| Grant new permissions | Has `Decrypt` | Granted `Decrypt` on exact key | Positive/negative testing |
| Migrate workload | May retain grant, no longer used by new workload | New workload uses v2 | Confirm request logs record principal v2 |
| Revoke | Grant removed | Has `Decrypt` | Requests from v1 must be denied |
| Complete | No remaining permissions | Retains only required permissions | Verify effective policies and audits |

Application-side verification pseudocode:

~~~java
// Pseudocode: specific APIs depend on the KMS SDK.
Identity identity = workloadIdentityProvider.currentIdentity();

if (!identity.subject().equals("workload://prod/invoice-service-v2")) {
    throw new SecurityException("Unexpected workload identity");
}

KmsClient kms = kmsClientFactory.forIdentity(identity);
byte[] plaintextDataKey = kms.decrypt(
        invoiceKey,
        encryptedDataKey,
        authenticatedContext);
~~~

An application should not treat a subject string it reads as standalone authentication proof. The SDK or identity provider must verify credentials; the KMS must evaluate the actual principal against policy. Application checks are only an additional defense layer and do not replace KMS authorization.

After cutover, inspect KMS audit logs to confirm new requests are attributed to identity v2. After revoking v1, perform a controlled verification request to confirm v1 is denied.

## 11. Emergency permission revocation

If a principal or credential is compromised, there is no need to wait for replacement provisioning to complete. An emergency workflow may include:

1. Identify affected principals and key resources.
2. Disable credentials, revoke grants, or deny the principal per platform mechanisms.
3. Block workloads or restrict network access if needed to stop new requests.
4. Check active sessions/tokens and revoke or wait out expiration according to risk level.
5. Create a new identity/credential from a trusted source after addressing the compromise root cause.
6. Grant minimum permissions to clean workloads and verify with real operations.
7. Inspect audit logs to determine which key operations occurred.
8. Assess whether plaintext keys/data keys could have been extracted; if so, consider cryptographic key rotation and separate re-encryption.

Revoking permissions prevents a principal from performing new operations once the policy takes effect. It cannot erase plaintext data keys or decrypted data an attacker already obtained earlier. If key material may be exposed, separately evaluate rotating keys and re-encrypting data.

## 12. Testing new permissions and revoked permissions

Do not verify only that the new workload can perform desired operations. Also test cases that must be denied:

- New principal is allowed to use the exact key resource and action.
- New principal is denied when accessing keys in another environment.
- New principal is denied administrative actions such as `ScheduleDeletion` or `PutKeyPolicy`.
- Old principal is denied after grant revocation and propagation delay.
- Expired tokens or wrong-audience tokens are rejected.
- Other workloads on the same cluster cannot borrow the new workload's identity.
- Wrong-tenant or wrong-purpose context cannot bypass policy.

Tests must run with real identities or equivalent test principals in a controlled environment. Do not use production keys or real sensitive data to test broad policies without approval and a safety plan.

## 13. Auditing and completion evidence

A permission rotation needs enough documentation for someone else to verify:

- Principals and grants before the change.
- New principal, actions, resources, and conditions.
- Justification, requester, approver, and executor.
- Timestamps for granting new permissions, workload migration, and revoking old permissions.
- Positive and negative test results.
- KMS/HSM or IAM audit events for each change.
- Verification results showing the old principal has no effective permissions remaining.
- Final policy version and whether rollback plans were closed or retained per requirements.

Do not record tokens, private keys, or plaintext data keys in records. Audits should store principal identifiers and operation metadata, not authentication secrets.

## 14. Risks and common mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Adding new permissions while forgetting to revoke old ones | Permissions accumulate, expanding attack surface | Set revocation deadlines and verify effective policies |
| Revoking old permissions before new workload is ready | Service disruption or inability to read data | Test new identity and plan the transition |
| Editing IAM policy while forgetting key policies/grants | Old principal retains access via another layer | Evaluate effective permissions across all policy layers |
| Granting wildcard permissions to avoid operational errors | Workloads can access keys outside needs | Restrict specific actions/resources/conditions |
| Ignoring token/session caches | Old credentials may continue working | Check TTL, revocation, propagation, and session semantics |
| Sharing the new principal across multiple workloads | Loss of individual traceability and revocation | Provision dedicated identities per workload |
| Rolling back to old policy after an incident | Restores permissions revoked due to risk | Require security approval before rollback |
| Confusing permission rotation with key rotation | Old key material or old permissions persist | Plan separately for identities, grants, and key versions |
| Not testing negative cases | Fails to catch unintended permissions | Test both allow and deny |
| Lacking audit evidence | Hard to prove old permissions were removed | Save policy diffs, approvals, and audit events |

## 15. Implementation checklist

- [ ] Clearly distinguish permission rotation, credential rotation, and cryptographic key rotation.
- [ ] Inventory principals, key resources, actions, grants, policies, and dependent workloads.
- [ ] Determine effective permissions across IAM, key policies, grants, sessions, and context conditions.
- [ ] Design the new principal and grant strictly minimum permissions.
- [ ] Approve policy diffs and the transition schedule.
- [ ] Grant new permissions first during controlled transitions.
- [ ] Test allowed operations and operations that must be denied.
- [ ] Migrate workloads and verify requests use the new identity.
- [ ] Revoke old grants, role bindings, credentials, and sessions per platform semantics.
- [ ] Verify old principals retain no effective permissions after propagation time.
- [ ] Record audit events, policy versions, approvers, and test results.
- [ ] Separately evaluate replacing key material if key or plaintext data key exposure is suspected.

Rotate key permission keeps key access aligned with the exact workloads and current needs. A secure workflow requires inventorying effective permissions, granting new permissions under control, verifying operation, revoking old grants, and preserving audit evidence—while handling cryptographic key rotation separately whenever key material is at risk of exposure.
