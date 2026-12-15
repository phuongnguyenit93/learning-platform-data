# Attribute-based key access

**Attribute-based access control (ABAC) for keys** is a model that decides permissions to use cryptographic keys based on attributes of the requesting identity, the accessed key, the requested operation, and the context at access time. Instead of merely asking which role an account belongs to, ABAC evaluates a set of conditions such as which tenant the workload belongs to, what purpose the key serves, what classification level the data has, whether the operation is `Decrypt` or `Sign`, which environment the request originates from, and whether those conditions remain valid.

In key management, ABAC helps constrain key usage to business context. For example, the `billing-api` service can decrypt payment data belonging to its tenant using a key with purpose `payment-data`, but cannot use that same key to sign documents or decrypt HR data. An administrator can manage key metadata without having permission to use the key to read data. A request from outside a trusted network or from an unauthenticated workload can be denied even if that identity is normally permitted to call the service.

ABAC is part of key access control within the scope of **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS**. This model combines with identity authentication, least privilege, separation of duties, KMS/HSM, key lifecycle, and auditing. ABAC does not replace protecting key material; it determines who is allowed to perform which operation, on which key, and under what conditions.

## 1. Why is ABAC needed for keys?

A purely role-based policy often grows into many roles per service, tenant, environment, and data type. For example, if there are 20 services, 5 tenants, and 3 environments, creating a separate role for every combination can bloat policies and make them hard to review.

ABAC expresses conditions using attributes, allowing one policy to be reused across many keys and workloads:

- Only workloads with `service=billing-api` may read keys with `purpose=payment-data`.
- Only workloads belonging to `tenant=tenant-42` may decrypt data with the matching tenant context.
- Allow `Decrypt` only when `key.status=ENABLED`, data has an appropriate `classification`, and the request originates from an authenticated production environment.
- Only someone holding a key administration role with an approved ticket may request rotation; destroy permissions require separate conditions and approvals.
- Allow `Sign` only with keys having `purpose=document-signing`; disallow using TLS or encryption keys to sign documents.

These constraints reduce overly broad permissions and align policies more closely with data, workload, and usage-purpose boundaries.

## 2. How do RBAC and ABAC differ?

Role-based access control (RBAC) decides permissions primarily based on roles assigned to a subject. ABAC evaluates multiple attributes and conditions, which can include role as an attribute in the expression.

| Criterion | RBAC | ABAC |
|---|---|---|
| Decision basis | Roles and permissions attached to roles | Attributes of subject, object, action, and environment |
| Example | `billing-decryptor` is allowed to decrypt | Billing workload decrypts only keys belonging to its tenant, matching purpose, and in production |
| Granularity | Easy to understand when roles are few | Expresses many contexts without creating a role per combination |
| Management | Manage role membership and permissions | Manage attribute sources, data quality, and policies |
| Primary risk | Roles accumulate permissions or are misassigned | Stale/wrong attributes or complex policies may misgrant access |

RBAC and ABAC can be used together. Roles express base functions like `key-operator`; ABAC further restricts that operator by key purpose, environment, ticket status, sensitivity level, and operation. ABAC should not be treated as a reason to skip roles or identity governance processes.

## 3. Four attribute categories in ABAC

The ABAC model typically classifies attributes into four groups: subject, object, action, and environment.

| Category | Meaning | Examples in key management |
|---|---|---|
| Subject attributes | Attributes of the requesting person or workload | `principalId`, `service`, `tenant`, `role`, `environment`, `authenticationStrength`, `workloadAttested` |
| Object attributes | Attributes of the key or accessed resource | `keyId`, `purpose`, `owner`, `tenant`, `classification`, `region`, `status`, `exportable` |
| Action attributes | Requested operation | `Encrypt`, `Decrypt`, `Sign`, `Verify`, `Wrap`, `Unwrap`, `Export`, `Rotate`, `Disable`, `Destroy` |
| Environment attributes | Request conditions at evaluation time | `timestamp`, `sourceNetwork`, `devicePosture`, `requestRisk`, `changeWindow`, `ticketApproved`, `region` |

Policies combine these categories to reach a decision. For instance, `Decrypt` is permitted only when the subject belongs to the key's tenant, the key has the appropriate purpose, the key status is active, and the request comes from an attested workload.

Not every attribute should be used for every operation. A policy reading a key to `Verify` signatures may differ from a policy for `Sign`; a `Rotate` or `Destroy` policy requires separate administrative controls and should not inherit encryption workload permissions.

## 4. Policy evaluation architecture

An ABAC system typically includes the following components:

- **Policy Enforcement Point (PEP):** the point that intercepts requests and enforces decisions. The PEP may reside in an API gateway, application, KMS, or service layer.
- **Policy Decision Point (PDP):** evaluates policies against collected attributes and returns `Permit`, `Deny`, or an indeterminate state.
- **Policy Administration Point (PAP):** where policies are authored, approved, tested, published, and versioned.
- **Policy Information Point (PIP):** supplies attributes from identity providers, key inventories, CMDBs, workload attestation, ticket/change systems, and trusted context sources.
- **Audit service:** records the request, policy version, attributes used at an appropriate level, decision, and execution outcome.

```mermaid
flowchart TD
    A[Workload / operator] --> B[PEP: Key API]
    B --> C[Authenticate principal]
    C --> D[Collect trusted attributes]
    D --> E[PDP: Evaluate ABAC policy]
    P[PAP: Policy administration] --> E
    I[PIP: Identity / key inventory / context] --> D
    E -->|Permit| F[KMS / HSM operation]
    E -->|Deny / Indeterminate| G[Reject request]
    F --> H[Result]
    B --> L[Audit log]
    E --> L
    F --> L
    G --> L
```

The PEP must enforce decisions at a trust boundary. If an application checks a policy and then calls the KMS with a broad administrative credential, an attacker could bypass the application and call the KMS directly. Whenever possible, enforce policies inside the KMS or a service layer through which all access paths must pass; if application-level policies are needed, backend KMS permissions must be restricted so they cannot be bypassed.

## 5. Designing subject attributes

The subject is the identity actually performing the request. In modern systems, the subject is typically a workload identity or service principal rather than a direct end user.

Attributes may include:

| Attribute | Purpose | Suggested trusted source |
|---|---|---|
| `principalId` | Unique identifier of the caller | Identity provider or workload platform |
| `service` | Workload/service name | Identity claim signed by a trusted issuer |
| `tenant` | Data or customer partition | Authenticated token/claim, server-side mapping |
| `environment` | `dev`, `staging`, `production` | Deployment identity or protected control-plane configuration |
| `role` | Base function such as `key-operator` | IAM/identity governance |
| `authenticationStrength` | Authentication level or assurance | Identity provider |
| `workloadAttested` | Whether the workload meets posture/attestation | Runtime attestation service |
| `employmentStatus` | Personnel status for administrative operations | HR/identity lifecycle system, if needed for human operators |

Do not trust self-submitted client attributes such as `tenant=trusted`, `role=admin`, or `environment=production`. The PIP must retrieve or verify attributes from an authoritative issuer. If a token contains claims, verify signature, issuer, audience, expiration, and corresponding constraints.

For workloads, prefer short-lived identities bound to a specific workload. Avoid sharing one service account across multiple applications, because ABAC cannot then distinguish the real caller.

## 6. Designing object attributes for keys

The object is the key object or key resource requested for use. Key metadata must be clear enough for policies to evaluate intended purpose and scope accurately.

Important attributes:

- `keyId` and `keyVersion`: specific key identifier and version.
- `purpose`: `payment-data`, `database-backup`, `document-signing`, `tls`, `token-signing`, or another defined purpose.
- `owner` and `tenant`: business owner and data partition.
- `classification`: sensitivity level of the data protected by the key.
- `keyType` and `algorithm`: symmetric/asymmetric, AES, RSA, EC, or permitted algorithms.
- `status`: `ENABLED`, `DISABLED`, `PENDING_DELETION`, or equivalent system state.
- `region` or `residency`: geographic scope and data residency requirements.
- `exportable`: whether key material is allowed to be exported.
- `createdAt`, `expiresAt`, and `rotationDueAt`: data supporting lifecycle policies.

Metadata must be managed by an authoritative control plane. Do not let workloads modify `purpose`, `tenant`, `classification`, or `owner` themselves to make their own requests succeed. Changes to attributes affecting permissions require an approval workflow, auditing, and potentially dual control.

Alias names are not a reliable attribute source. For example, an alias `prod-payment-key` can be renamed or miscreated; policies should rely on structured, governed metadata.

## 7. Designing action and environment attributes

Action describes the operation the caller wants to perform. Operations must be distinguished because their security impacts differ.

| Action | Typical risks and required conditions |
|---|---|
| `Encrypt` | Verify purpose, tenant, algorithm, and permission to create new data |
| `Decrypt` | Verify data ownership/context, tenant, classification, and key state |
| `Sign` | Verify signing identity, purpose, permitted documents/objects, and approval if required |
| `Verify` | May be granted more broadly than `Sign`, but must validate public key source and algorithm policy |
| `Wrap` / `Unwrap` | Verify DEK/KEK relationship, key purpose, and encryption context |
| `Export` | Very sensitive; usually prohibited or requires dual control and special conditions |
| `Rotate` | Requires key owner, change ticket, change window, and migration plan |
| `Disable` / `Destroy` | Can cause disruption or data loss; requires approval and dependency verification |

Environment attributes can include time, source network, device posture, deployment region, risk level, change window status, tickets, and attestation results. These attributes must come from trusted sources with clear validity timestamps and expiration.

For example, a condition `sourceNetwork=corporate` is trustworthy only if the PEP obtains the network address from the actual connection or a trusted proxy, not from a client-declared value. A condition `ticketApproved=true` must be cross-checked against an approved ticket matching the exact resource, exact action, and active validity.

## 8. Writing ABAC policies for keys

Policies should clearly specify subject, object, action, environment, and outcome. The JSON example below is an illustrative representation, not the syntax of a specific KMS or policy engine:

```json
{
  "policyId": "billing-decrypt-v3",
  "effect": "PERMIT",
  "actions": ["Decrypt"],
  "subject": {
    "service": "billing-api",
    "environment": "production"
  },
  "object": {
    "purpose": "payment-data",
    "status": "ENABLED"
  },
  "conditions": [
    "subject.tenant == object.tenant",
    "subject.workloadAttested == true",
    "request.tenant == subject.tenant",
    "request.sourceNetwork in trustedNetworks"
  ]
}
```

This policy permits `Decrypt` only when an attested production billing workload accesses an enabled `payment-data` key and the tenants of subject, key, and request all match. An actual policy must also specify how to handle missing attributes, policy conflicts, stale versions, expiration times, and unavailable attribute sources.

Principles for writing policies:

1. Default deny; permit only when all mandatory conditions are satisfied.
2. Separate policies by action and purpose; do not bundle `Decrypt`, `Export`, and `Destroy` in a single broad permission.
3. Use exact matching for tenant, key ID, and environment; avoid wildcards without clear justification.
4. Clearly define precedence between deny and permit. Explicit deny should beat permit in the chosen policy model.
5. Treat `Indeterminate` as deny for sensitive operations when attributes cannot be verified.
6. Give every policy an owner, version, duration, approval, and test cases.
7. Test policies before publishing and monitor impact after deployment.

## 9. Binding encryption context and AAD

When using KMS or envelope encryption, requests can carry an encryption context consisting of key-value pairs such as `tenant`, `recordType`, `purpose`, or `environment`. Context can bind encrypt/decrypt operations to a specific data context.

Encryption context is generally not secret. It may appear in audit logs or metadata. Do not place passwords, tokens, sensitive personal data, or key material in the context. Context values must be canonicalized and matched exactly; differences in casing, encoding, or missing fields can cause decryption to fail.

With AEAD such as AES-GCM, an application can pass canonicalized metadata into Additional Authenticated Data (AAD). AAD is authenticated alongside ciphertext without being encrypted. If an attacker alters tenant, record ID, or purpose in metadata, tag verification fails when those fields are properly bound into AAD.

Encryption context/AAD does not replace ABAC. ABAC determines whether the caller is allowed to request the operation; context/AAD binds the ciphertext or operation to defined data and context. Both should be used together when supported by the architecture.

## 10. ABAC with KMS and HSM

A KMS can provide policies by key, identity, tag, operation, or encryption context. Some platforms allow conditions based on principal tags, resource tags, network, region, or request context. Attribute names and policy combination rules depend on the product; never assume every KMS supports the same set of conditions.

When designing integration:

- Determine which policies are enforced directly in the KMS and which live in the application/PEP.
- Ensure workloads do not possess other credentials to bypass the PEP.
- Apply key policies and identity policies together under least privilege.
- Bind encryption context to tenant/purpose if supported by the service.
- Do not allow workloads to modify key tags or policy attributes affecting their own permissions.
- Use KMS audit logs to reconcile application decisions with actual operations.
- Test behavior when a key is disabled, a policy is updated, or a provider is unavailable.

With an HSM, attributes can come from partitions, tokens, key object attributes, user roles, or authenticated sessions. An HSM can control attributes such as extractable, sensitive, sign, or decrypt depending on device and API. However, an HSM does not natively understand tenants or business logic unless the system passes those constraints into policies or an orchestration layer. Maintain clear control boundaries among the application, policy service, PKCS#11 provider, and HSM.

## 11. Java: modeling an ABAC decision

In Java, attributes can be represented with explicit data types and fed into a policy evaluator. The example below illustrates a `Decrypt` decision; it is not a complete PDP implementation and does not replace KMS-side policy enforcement.

```java
import java.util.Set;

enum KeyAction {
    ENCRYPT, DECRYPT, SIGN, VERIFY, WRAP, UNWRAP, EXPORT, ROTATE, DESTROY
}

record SubjectAttributes(
        String principalId,
        String service,
        String tenant,
        String environment,
        boolean workloadAttested) {}

record KeyAttributes(
        String keyId,
        String purpose,
        String tenant,
        String status,
        boolean exportable) {}

record RequestContext(
        KeyAction action,
        String tenant,
        String sourceNetwork,
        Set<String> trustedNetworks) {}

final class KeyAccessPolicy {
    private KeyAccessPolicy() {}

    static boolean mayDecrypt(
            SubjectAttributes subject,
            KeyAttributes key,
            RequestContext request) {

        if (subject == null || key == null || request == null) {
            return false;
        }

        return request.action() == KeyAction.DECRYPT
                && "billing-api".equals(subject.service())
                && "production".equals(subject.environment())
                && subject.workloadAttested()
                && "payment-data".equals(key.purpose())
                && "ENABLED".equals(key.status())
                && subject.tenant().equals(key.tenant())
                && subject.tenant().equals(request.tenant())
                && request.trustedNetworks().contains(request.sourceNetwork());
    }
}
```

The example uses explicit types and defaults to deny if input objects are missing. In production, also check null fields inside records, canonicalize values, verify attribute provenance, handle claim expiration, policy versions, explicit deny, auditing, and PIP/PDP errors. Never take `trustedNetworks` or `workloadAttested` from a client-controlled request body.

The `record` declarations in the example require Java 16 or later. For Java 8 or 11, replace them with standard immutable classes with corresponding constructors and getters.

Applications should also not rely solely on a local boolean result if the KMS can be called directly with broad credentials. Constrain KMS permissions so only approved principals can invoke the key, while passing required context in the KMS request.

## 12. ABAC for each stage of the key lifecycle

Access permissions must change according to key state and lifecycle stage:

| Stage | Operations | Suggested ABAC conditions |
|---|---|---|
| Creation | `Create` / `Generate` | Subject is the key provisioning service; purpose and algorithm are on allowlist; valid owner and environment |
| Provisioning | `Grant` / `ReadMetadata` | Permitted owner or key administrator; scope limited by workload/tenant |
| Usage | `Encrypt`, `Decrypt`, `Sign`, `Verify` | Subject purpose, key purpose, tenant, action, and context must match |
| Rotation | `Rotate` | Owner, change ticket, deployment window, policy version, and valid key state |
| Revocation | `Disable` / `Revoke` | Incident/change approval and data dependency assessment |
| Destruction | `Destroy` | Dual control, backup/legal hold verification, key dependency check, and valid approval |

Do not use the same policy across the entire lifecycle. A workload may be allowed to `Encrypt` and `Decrypt` within its data scope, but not `Rotate`, `Export`, or `Destroy`. A key administrator can manage policies and rotation without needing permission to decrypt business data.

## 13. Separation of duties and dual control

ABAC can check attributes of approvers and executors to support separation of duties (SoD). For example, `Destroy` is permitted only if:

- The requester is the authorized key owner or incident commander.
- The approver belongs to the security approver group.
- The executor is a key operator distinct from both the requester and the approver.
- The ticket is approved for the exact key ID, version, and action.
- The key no longer has data dependencies requiring retention, or has an approved destruction decision.
- The operation takes place within a change window or under an emergency procedure.

With HSMs, dual control or M-of-N may require multiple people to participate in unlocking administration or executing sensitive operations. This is a device/procedural control; ABAC can supplement it, but does not replace the quorum mechanisms required by the HSM.

## 14. Managing attribute sources and data quality

ABAC is only accurate when attributes are accurate, fresh, and from trustworthy sources. Each attribute should have metadata about issuer, update time, expiration, confidence, and fallback rules.

| Source | Attributes provided | Risks to control |
|---|---|---|
| Identity provider | Principal, role, tenant, group, assurance | Stale tokens, wrong claims, invalid issuer/audience |
| Workload platform | Service, namespace, environment, attestation | Compromised node/pod or self-assigned workload metadata |
| Key inventory/KMS | Purpose, owner, status, algorithm, key version | Modified tags/metadata or synchronization lag |
| CMDB/data catalog | Data classification, system owner, region | Missing data, un-updated records, or wrong mappings |
| Change/ticket system | Approval, change window, incident state | Expired tickets, approval for wrong resource/action |
| Network/security service | Source network, device posture, risk | Spoofed proxy headers, delayed signals, or lost connectivity |

Do not trust an attribute merely because it has a plausible name. The PIP must verify issuer, signature, audience, freshness, and modification permissions. Sensitive attributes such as tenant, purpose, owner, and classification must be governed as security metadata.

## 15. Caching, policy updates, and evaluation timing

Policies or attributes can be cached to reduce latency, but caching creates a window where old decisions continue to be used after permissions change.

Principles:

- Set TTLs according to risk level; `Destroy`, `Export`, and sensitive `Decrypt` require more conservative caching.
- Provide invalidation mechanisms when role, tenant, key state, policy, or workload identity changes.
- Attach policy version and attribute timestamps to decision records.
- Do not use expired claims or stale metadata to grant permissions.
- Clearly define consistency behavior when a key is disabled or a principal is revoked.
- For irreversible operations, re-evaluate attributes immediately prior to execution.

A request might be permitted at evaluation time, yet the key gets disabled before the operation reaches the HSM. Therefore, the execution point must re-check state and permissions at the final boundary, avoiding a time-of-check to time-of-use (TOCTOU) gap.

## 16. Error handling and fail-closed principle

The PDP may be unable to reach the PIP, tokens may lack claims, key metadata may be out of sync, or a policy may yield an indeterminate result. For sensitive operations, the system should fail closed: do not execute the operation if mandatory conditions cannot be verified.

| Situation | Recommended behavior |
|---|---|
| Cannot authenticate subject | Deny and log authentication failure |
| Missing tenant or purpose | Deny; do not guess from alias name |
| PIP unavailable | Deny sensitive operations or use unexpired cache per explicit policy |
| PDP timeout | Do not permit by default; return a controlled retryable error |
| Policy conflict | Apply defined precedence; explicit deny beats permit |
| Key state unknown | Deny and check KMS/HSM state |
| Audit pipeline failure | Per operational policy; especially sensitive operations may require durable audit before execution |

Do not use fallbacks such as `allow all`, `admin role`, or skipping tenant conditions when the policy service fails. Break-glass must be a separate path with time limits, approval, alerting, and post-review.

## 17. Auditing and decision explainability

An ABAC decision must be explainable after the fact. Audit records should capture:

- Request ID/correlation ID and timestamp.
- Principal ID and identity type; avoid logging tokens or credentials.
- Key ID, key version, and action.
- Evaluated policy ID/version.
- Relevant attributes and their sources at a level that does not expose sensitive data.
- Decision: `PERMIT`, `DENY`, or `INDETERMINATE`.
- Reason code or failing condition.
- Actual operation outcome from the KMS/HSM.
- Policy, tag, key metadata changes, and related approvals.

Do not write raw key material, passwords, private tokens, or plaintext into audits. If tenant IDs or sensitive metadata must be masked, use internal identifiers or encrypt logs per policy. Audit logs must be shipped to an independent store with modification/deletion restrictions and synchronized clocks.

Explainability should pinpoint which condition permitted or denied the request. For example, `DENY: subject.tenant != key.tenant` is more useful than a generic `Access denied` message, provided reason codes do not leak information to unauthorized callers. Full details can be restricted to security operators and auditors.

## 18. Testing ABAC policies

Policies must be tested like source code. A test suite must include permit, deny, missing-attribute, untrusted-source, and policy-update cases.

| Test case | Subject | Key | Request/context | Expected outcome |
|---|---|---|---|---|
| Valid tenant and purpose | billing, tenant A, production, attested | payment-data, tenant A, enabled | `Decrypt`, tenant A, trusted network | Permit |
| Wrong tenant | billing, tenant A | payment-data, tenant B | `Decrypt`, tenant A | Deny |
| Wrong purpose | billing, tenant A | document-signing, tenant A | `Decrypt`, tenant A | Deny |
| Key disabled | billing, tenant A | payment-data, disabled | `Decrypt`, tenant A | Deny |
| Unattested workload | billing, tenant A, unattested | payment-data, tenant A | `Decrypt`, trusted network | Deny |
| Untrusted network | billing, tenant A, attested | payment-data, tenant A | `Decrypt`, untrusted network | Deny |
| Missing attribute | No tenant claim | payment-data, tenant A | `Decrypt` | Deny/Indeterminate per policy, not permit |
| Wrong action | billing, tenant A | payment-data, tenant A | `Destroy` | Deny |
| Expired ticket | key operator | valid key | `Rotate`, expired approval | Deny |
| PDP/PIP failure | Unable to verify | valid key | `Decrypt` | Fail closed |

Beyond unit tests, integration tests with the KMS/HSM are needed to prove permissions are enforced service-side and cannot bypass the PEP. Test negative paths, policy precedence, cache invalidation, concurrent updates, and TOCTOU. When policies change, run regression tests across the entire critical action/purpose/tenant matrix.

## 19. Common mistakes when implementing ABAC for keys

| Mistake | Consequence | Control |
|---|---|---|
| Trusting client-sent attributes | Callers self-assert tenant/role to bypass permissions | Obtain claims from trusted issuers and verify signature/audience |
| Checking policy only in the application | Callers can invoke KMS directly with broad credentials | Enforce at mandatory PEP and restrict backend KMS IAM |
| Using aliases as security attributes | Renaming or spoofed aliases can break policy | Use governed key IDs and metadata |
| Bundling all actions into one policy | Decrypt workloads may gain export/destroy | Separate actions by risk and purpose |
| Not handling missing attributes | PDP might permit via default expressions | Default deny and test null/missing/unknown |
| Caching policies too long | Revoked permissions remain active | TTL, invalidation, and re-evaluate sensitive operations |
| Allowing workloads to edit key tags | Workloads alter object attributes to gain permit | Separate metadata administration and require approvals |
| Lacking explicit deny/precedence | Policy conflicts yield unpredictable outcomes | Define precedence and regression tests |
| Not binding context to ciphertext | Metadata can be swapped across tenants/records | Use authenticated encryption context/AAD |
| Not logging policy version | Cannot reconstruct why a request was permitted | Log policy ID/version, decision, and reason code |
| Failing open when PDP errors | Policy outages become permission bypasses | Fail closed and separate break-glass |

## 20. Implementation checklist

Before putting ABAC for keys into production, confirm:

- [ ] Subject, object, action, and environment attributes are defined for each operation.
- [ ] Every attribute has a trusted source, owner, freshness, and expiration.
- [ ] Workload identities are unique and credentials are not shared overly broadly.
- [ ] Key metadata such as purpose, tenant, owner, classification, and status are governed with controls.
- [ ] Policies default to deny, separate actions, and have clear explicit deny/precedence.
- [ ] The PEP cannot be bypassed; KMS/HSM policies also restrict principals and operations.
- [ ] Encryption context/AAD binds data to tenant, purpose, or record where appropriate.
- [ ] `Export`, `Rotate`, `Disable`, and `Destroy` permissions have dedicated controls.
- [ ] Separation of duties and dual control are applied to sensitive operations.
- [ ] Caching, policy updates, attribute freshness, and TOCTOU have been addressed.
- [ ] PDP/PIP failures result in fail-closed behavior per policy.
- [ ] Audits log principal, key ID/version, action, policy version, decision, and outcome.
- [ ] Tests cover permit/deny, missing attributes, conflicts, bypass attempts, and KMS/HSM integration.
- [ ] Break-glass has limits, approvals, alerts, and post-review.

ABAC for keys enables authorization decisions aligned with exact identity, resource, operation, and context. Its effectiveness depends on attribute quality, clear policies, and enforcement at an unbypassable boundary. When combined with least privilege, separation of duties, encryption context, KMS/HSM, and auditing, ABAC restricts key usage by tenant, purpose, and actual system state.
