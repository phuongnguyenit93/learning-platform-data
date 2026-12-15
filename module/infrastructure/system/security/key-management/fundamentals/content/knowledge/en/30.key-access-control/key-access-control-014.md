# Default deny

Default deny is an access control principle in which every request is denied unless a valid policy explicitly grants permission for the principal to perform the action on the resource in the right context. For cryptographic keys, this principle restricts who can use a key, which operations can be performed, on which data or tenant, from which workload, and under what conditions.

An application may need `Decrypt` without needing `Sign`; an artifact-signing service may need `Sign` without being permitted `ExportPrivateKey`, `DisableKey`, or `ScheduleDeletion`. Permission to view metadata also differs from permission to use a key. Having permission to access a key object should never be treated as permission to execute every operation on that key.

In cryptographic key management, default deny combines with least privilege, separation of duties, workload identity, resource-scoped policies, and auditing to reduce blast radius when an account or workload is compromised. This lesson explains how to evaluate allow/deny decisions, design KMS/HSM policies, apply RBAC/ABAC, handle errors via fail-closed, manage permissions across the key lifecycle, and test denied cases.

## 1. What problem does default deny solve?

If a system allows by default, a new principal or newly deployed service could access resources that administrators never intended to grant. Default deny reverses the approach: a principal has no permissions until an explicit allow policy exists.

This principle is valuable because:

- A new service does not automatically receive permission to use every key in an account or namespace.
- Adding a new key does not grant all existing workloads permission to use that key.
- A new action is not automatically granted to roles holding permissions on other actions.
- Missing identity, resource, or context information is never interpreted as access permission.
- Failures in the policy engine, IAM service, or metadata lookup do not turn into allow permissions.
- Key administration permissions are separated from workload key usage permissions.
- Blast radius can be constrained by key, purpose, tenant, environment, and operation.

Default deny does not automatically make a system secure. An overly broad allow policy such as `principal=*`, `resource=*`, `action=*` can still grant nearly everything. Combine default deny with least privilege, policy reviews, identity protection, and change controls.

## 2. Authentication and authorization are two separate steps

Authentication determines who the principal is. Authorization decides what that principal is permitted to do on which resource.

For example, a workload authenticates via workload identity and obtains the principal `service:orders-api`. That only proves the workload's identity within the trust configuration. It does not prove the workload is permitted to call `Decrypt` on the `orders-data-kek` key.

| Component | Question | Example |
|---|---|---|
| Authentication | Who is sending the request? | Workload identity, service account, user certificate |
| Authorization | What is the principal allowed to do? | `Decrypt` or `GenerateDataKey` |
| Resource scope | Which resources does the permission apply to? | Specific key `orders-data-kek`, version, or tenant |
| Context/condition | Under what conditions? | Production environment, workload namespace, encryption context |
| Audit | What happened? | Principal, operation, key ID/version, decision, and request ID |

Never infer permissions from the fact that a principal logged in successfully. Also never treat a valid token as proof that every KMS operation is permitted.

## 3. Default deny and two forms of deny

In many policy engines, implicit deny and explicit deny can be distinguished.

- **Implicit deny:** no policy grants allow permission for the request. The request is denied due to lacking explicit permission.
- **Explicit deny:** a policy matches the request and actively denies that action. In many policy models, explicit deny takes precedence over allow.

Example: the `orders-reader` role is allowed `Decrypt` on key `orders-data-key`. Another policy explicitly denies `Decrypt` when the request comes from the `development` environment. Then requests from production may be permitted, while requests from development are denied.

Not all KMS/IAM products share the same policy merging algorithm. Some systems use key policies, identity policies, grants, permission boundaries, organization policies, or resource policies with distinct evaluation orders. Read the exact semantics of the platform in use. Do not assume an explicit deny rule has the same scope or precedence across every service.

## 4. Access decisions based on principal, action, resource, and context

A key usage request should be evaluated across at least four components:

1. **Principal:** user, service account, workload identity, role, or service principal.
2. **Action:** requested operation such as `Encrypt`, `Decrypt`, `Sign`, `Verify`, `WrapKey`, `UnwrapKey`, `RotateKey`, or `DisableKey`.
3. **Resource:** resolved key ID, key version, key alias, tenant, or resource domain.
4. **Context:** environment, workload, region, network boundary, encryption context, approval state, and additional conditions.

```mermaid
flowchart TD
    A[Key usage request] --> B[Authenticate principal]
    B --> C{Identity valid?}
    C -->|No| X[Deny + audit]
    C -->|Yes| D[Resolve action and key resource]
    D --> E[Evaluate policy and context]
    E --> F{Explicit deny present?}
    F -->|Yes| X
    F -->|No| G{Valid allow exists?}
    G -->|No| X
    G -->|Yes| H[Execute operation in key boundary]
    H --> I[Audit outcome]
```

If principal, action, resource, or mandatory conditions cannot be determined, the outcome must be deny. Never fall back to broad permissive defaults when an attribute is missing.

## 5. Default deny at the key operation level

Operations on the same key carry different risk levels. A principal granted `DescribeKey` does not implicitly receive `Decrypt`; `Sign` permission does not imply permission to export the private key.

| Operation | Purpose | Risk if granted broadly |
|---|---|---|
| `DescribeKey` | Read key metadata | Discloses inventory, aliases, state, or system structure |
| `GetPublicKey` | Retrieve public key | Usually less sensitive than private keys, though can expose metadata or aid reconnaissance |
| `Encrypt` | Encrypt data | May produce ciphertext outside purpose or consume cost/quota |
| `Decrypt` | Decrypt data | Exposes plaintext or DEKs, impacting confidentiality |
| `GenerateDataKey` | Generate DEK and wrapped DEK | May allow encrypting data under an out-of-scope KEK |
| `Sign` | Generate signature | Can forge artifacts, transactions, or identities |
| `Verify` | Verify signature | Usually less sensitive than signing, though still needs resource and quota limits |
| `WrapKey` | Protect another key | May create wrapped keys outside policy or purpose |
| `UnwrapKey` | Extract plaintext key from wrapped key | Can expose DEKs or key material |
| `RotateKey` | Change key material/version via service | Can disrupt consumers if uncoordinated |
| `DisableKey` | Disable key | Can cause loss of decryption/verification capability or outages |
| `ScheduleDeletion` | Schedule key deletion | Can cause loss of data recovery capability if misused |
| `PutKeyPolicy` | Modify policy | Can grant permissions to attackers or lock out operators |
| `ExportKey` | Export key material if supported | Can break the security boundary and expose the key |

Grant only the exact operations required by the use case. A workload needing only `Sign` should not hold `ExportKey`, `PutKeyPolicy`, or `ScheduleDeletion`. A data-reading service should only hold decryption permissions within the required key/tenant scope.

## 6. Default deny across the key lifecycle

Key usage permissions must adapt to key state and lifecycle stage. A newly created key should not automatically be usable by every service; a retired key should not continue accepting new write operations.

| State/stage | Default permissions to consider |
|---|---|
| Planned | Deny all operations until the key is provisioned and policy approved |
| Generated/imported | Only key administrators and provisioning workflows may perform required operations |
| Active | Only designated workloads hold operations matching purpose |
| Rotation pending | Allow new version per rollout policy; restrict creating new operations with old version |
| Decrypt-only/verify-only | Deny new encrypt/sign; allow only historical read/verify within timeframe |
| Disabled/suspended | Deny key usage operations, except permitted administrative operations |
| Compromised | Deny usage per incident policy; revoke identities/grants and migrate to new key |
| Scheduled for deletion | Deny workload operations; only recovery/administrator roles may cancel schedule if allowed by policy |
| Destroyed | No operations available; audit and metadata retention per policy |

State names and state transitions depend on the KMS/HSM. The table above is a policy model; map it onto the platform's actual state machine.

## 7. Least privilege: granting strictly minimum permissions

Least privilege requires each principal to hold only the permissions needed to complete its defined task. Combined with default deny, permissions are granted by specific operation, resource, and context.

Separation examples:

- `orders-api` receives `GenerateDataKey` and `Decrypt` on the Orders KEK under tenant context.
- `artifact-signer` receives `Sign` on a dedicated signing key.
- `security-admin` manages policies and rotation without default permission to decrypt business data.
- `auditor` reads audit events and required metadata without being able to use keys.
- `recovery-operator` holds recovery permissions under dual-control workflows, not daily operational permissions.

Do not grant account-wide permissions if a workload uses only one key. Do not use `*` for actions or resources when a specific set can be named. When wildcards are needed for key versions or dynamically created resources, constrain by prefix, tag, namespace, or condition per policy engine capabilities.

## 8. RBAC: role-based access control

Role-Based Access Control (RBAC) assigns permissions to roles; principals receive permissions via role membership or workload bindings. RBAC is easy to govern when organizations have stable duty groups.

Example roles:

| Role | Typical permissions | Should not hold by default |
|---|---|---|
| Key administrator | Create keys, configure metadata/policies, rotate upon approval | Decrypt business data, export private keys |
| Key user/encryptor | `Encrypt` or `GenerateDataKey` within scope | `PutKeyPolicy`, `ScheduleDeletion` |
| Key decryptor | `Decrypt`/`UnwrapKey` within scope | `Sign`, `ExportKey`, policy administration |
| Signing workload | `Sign` with a specific signing key | `Decrypt`, `ExportKey`, `DisableKey` |
| Auditor | Read audits and required metadata | `Encrypt`, `Decrypt`, `Sign`, policy mutation |
| Recovery operator | Restore or cancel deletion schedules per quorum | Standing permissions to use business keys |

RBAC can become overly broad if a role bundles too many responsibilities. A role named `developer` should not automatically access every development key, and certainly should not hold production permissions merely because members belong to engineering. Combine roles with resource scopes and context when needed.

## 9. ABAC: attribute-based access control

Attribute-Based Access Control (ABAC) evaluates attributes of the principal, resource, action, and context. ABAC is useful when the number of workloads, tenants, environments, or keys is large and permissions must vary by attributes.

Example conditions:

- Principal has `workload=orders-api`.
- Resource has `purpose=data-encryption` and `environment=production`.
- Request has `tenant_id` matching the encryption context.
- Action is `Decrypt` and the deployment uses an approved identity.
- Request originates from a permitted account, region, or network boundary.

ABAC reduces the number of individual policies, but depends on attribute quality. If an attacker can self-attach tag `environment=production` or alter `tenant_id`, policies can be bypassed. Security attributes must be generated and protected by a trusted authority; never trust caller-asserted values without verification.

## 10. Combining RBAC and ABAC

A practical model often uses RBAC to define operation groups and ABAC to constrain resources/context.

Example: the `orders-decryptor` role permits `Decrypt`, but only when the key carries tags `application=orders` and `environment=production` and the request context contains the matching tenant. The role determines the type of task; attributes determine the permitted scope.

Do not rely on role membership as the sole condition for critical keys. Likewise, do not rely on a single tag as the authorization basis if that tag can be modified by the controlled principal.

## 11. Policy example: default deny, allow by scope

The policy below is a provider-independent illustrative schema. It shows allow granted by principal, action, resource, and context; any non-matching request is denied.

```yaml
policy_version: 1
default_effect: DENY
statements:
  - id: orders-generate-data-key
    effect: ALLOW
    principals:
      - workload:orders-api
    actions:
      - GenerateDataKey
    resources:
      - key:orders-data-kek
    conditions:
      environment: production
      application: orders

  - id: orders-decrypt-own-tenant
    effect: ALLOW
    principals:
      - workload:orders-api
    actions:
      - Decrypt
    resources:
      - key:orders-data-kek
    conditions:
      environment: production
      application: orders
      tenant_context_required: true

  - id: deny-development-on-production-key
    effect: DENY
    principals:
      - workload:orders-api
    actions:
      - Decrypt
      - GenerateDataKey
    resources:
      - key:orders-data-kek
    conditions:
      environment: development
```

This is an example for discussing policies; its syntax is not a policy document directly loadable into a specific KMS. Clearly verify how the platform handles explicit deny, wildcards, conditions, principal inheritance, and key policies.

## 12. Do not use broad permissions to resolve access errors

A common mistake is hitting `AccessDenied` and temporarily granting `kms:*`, `Resource:*`, or administrator permissions to make the application run. This hides the root cause and creates excessive permissions.

When denied, inspect in order:

1. The actual principal used by the workload.
2. The specific action requested by the SDK/API, which may differ from the application-layer operation name.
3. The resolved key ID/ARN/reference after alias resolution.
4. Relevant resource policies, key policies, identity policies, grants, and permission boundaries.
5. Conditions such as environment, region, encryption context, tags, or network.
6. Explicit denies, organization policies, or key state.
7. Expired credentials, identity federation, or session policies.
8. Audit events and request IDs from KMS/IAM.

Add only the exact missing permission after identifying the root cause and obtaining owner approval. Never grant long-term admin permissions just to diagnose issues; use a scoped, expiring temporary role if needed.

## 13. Fail-closed when policies cannot be evaluated

Fail-closed means that when the system cannot verify security conditions, the request is not allowed to proceed. For key access, the following situations must result in deny:

- Authorization service unresponsive or timed out.
- Policy failed to load, failed to parse, or has an invalid version.
- Principal unauthenticated or token expired.
- Resource/key ID unresolvable.
- Mandatory attribute missing, wrong type, or untrusted.
- Encryption context mismatch.
- Policy evaluation returns an indeterminate result or internal error.
- Required key state or revocation/grant state cannot be verified.

Never interpret a timeout as allow, never use stale cached policies indefinitely, and never fall back to another key to bypass authorization. If the system has a degraded mode, predefine which operations can safely continue; sensitive key operations generally must fail closed.

## 14. Policy precedence and merging order

A request can be affected by multiple policy layers: identity policies, key/resource policies, grants, organization policies, session policies, permission boundaries, and application authorization. These layers do not share a universal ordering across all platforms.

When designing, explicitly document:

- Which policies can grant allow.
- Which policies can apply explicit deny.
- Whether explicit deny overrides allow and within what scope.
- Whether grants can add permissions or only constrain existing permissions.
- Whether permission boundaries cap maximum permissions.
- Whether organization policies can block even administrators.
- Which resource an alias/key version is evaluated against.
- Who supplies context and who verifies it.

Do not copy policies from one cloud provider to another platform without checking semantics. Similar-looking JSON can be interpreted differently.

## 15. Separating key administration permissions and key usage permissions

Separation of duties prevents a single principal from holding all permissions to create, use, modify policies, back up, and delete keys. This is a critical control for high-value keys.

A reference separation:

| Task | Executing role | Additional controls |
|---|---|---|
| Create key | Key provisioning role | Change request and naming/purpose validation |
| Change policy | Key administrator | Peer review, approval, and audit |
| Use key | Workload identity | Operation allowlist and resource scope |
| Rotate key | Key operations | Consumer inventory, rollout, and rollback plan |
| Disable key | Security/key operations | Incident/change approval depending on scenario |
| Schedule deletion | Recovery/security custodian | Dual control, delay window, and impact review |
| Backup/restore | Recovery custodian | Quorum, evidence, and restore testing |
| Audit | Auditor/SOC | Read-only access and log integrity |

Not every organization needs a separate person for every role, yet critical keys should have two-person controls for operations capable of causing data loss or altering trust boundaries. Avoid giving one account both key usage permissions and the ability to delete audit evidence.

## 16. Constraining permissions by tenant and encryption context

In multi-tenant systems, default deny must prevent one tenant from using another tenant's keys or ciphertexts. Checking only `Decrypt` on a shared KEK may be insufficient if policies do not bind context.

For example, when creating a wrapped DEK, the application attaches an encryption context containing `tenant_id`, `application`, and `purpose`. When unwrapping, the exact same context must be resubmitted and verified by the KMS or an authoritative application layer.

```json
{
  "tenant_id": "tenant-42",
  "application": "orders",
  "purpose": "order-record-encryption",
  "schema_version": "3"
}
```

Context is typically not secret and may appear in audits per policy. Never put passwords, PII, or key material in context. Context binding works only if values are verified from trusted resources/identities; if callers self-assert `tenant_id` without permission verification, attackers can spoof tenants.

## 17. Preventing confused deputy and privilege escalation

Confused deputy occurs when a service holding broad permissions is exploited by a caller to perform operations on resources the caller is not allowed to access. For example, an encryption service allowed to `Decrypt` across all tenants accepts a user request and uses an arbitrary key ID without checking tenant permissions.

Required controls:

- Service authenticates callers and determines tenant/resource from trusted sources.
- Never let callers arbitrarily pick key IDs if the service holds broad permissions.
- Mappings among tenant, data class, and key reference are governed by the control plane.
- Authorization is verified before the service calls the KMS.
- Encryption context is attached from trusted metadata and verified during decryption.
- Audits record both the original caller and the workload principal executing the KMS operation.
- Disallow principals from self-attaching tags or editing policies to grant permissions to themselves.

In many models, the KMS sees only the service's workload identity. If the service fails to verify end-user/tenant authorization, KMS audits may merely show a legitimate service decrypted data, even though the originating request came from an unauthorized caller.

## 18. Key access via aliases and versions

Aliases are convenient reference names, yet can be reassigned to different keys. Authorization must understand which resource an alias resolves to and whether policies apply to the alias or the actual key ID.

Principles:

- Do not treat hard-to-guess aliases as secrets or authorization mechanisms.
- Verify the actual key ID after alias resolution.
- Record key ID/version in audits, not just the alias.
- Restrict who can change alias targets.
- During rotation, control permissions on both new and old versions.
- Never allow workloads to reassign aliases to out-of-scope keys.
- Clearly define decrypt-only/verify-only for old versions.

If policies evaluate on an alias while operations execute on a key ID, verify how the platform links policies. Do not assume alias permissions automatically equal permissions on all future versions or target keys.

## 19. Temporary permissions and just-in-time access

Some operations require elevated permissions yet occur rarely, such as recovery, policy repair, or disabling keys during incidents. Instead of granting standing privileges, use just-in-time access:

1. Operator creates a request with a ticket/incident ID and justification.
2. An independent approver confirms scope and duration.
3. System grants a temporary role/grant to the specific principal.
4. Permissions apply only to the needed key/action.
5. Upon expiration, the grant auto-revokes or the session terminates.
6. Audits record requester, approver, scope, timestamps, and actual operations.

Temporary permissions still require default deny. If approval workflows, identity, or expiration services fail, never grant open-ended permissions. Do not use a shared break-glass credential distributed among multiple people.

## 20. Break-glass access

Break-glass is an emergency access mechanism when normal operational paths fail. It is not a standing admin role and must never skip auditing.

A break-glass design requires:

- Dedicated emergency account/identity, strongly protected and unused daily.
- Clear activation criteria, such as incident severity or primary IAM outage.
- Approval or dual control if circumstances allow.
- Smallest possible scope and short duration.
- Immediate alerts when permissions are activated or used.
- Complete logging of requester, approver, reason, key ID, action, and operation outcome.
- Post-incident review of credentials, sessions, and policies.
- Periodic drills to verify the mechanism works when needed.

If an emergency cannot wait for a second approval, the exception must be predefined, logged immutably, and require post-incident review. Never turn exceptions into broad allow policies and never delete audits for emergency reasons.

## 21. Revoking permissions and handling compromised principals

When a workload or user is compromised, prevent the principal from continuing to use keys. Steps may include:

1. Disable or revoke affected identities/sessions/credentials.
2. Revoke associated grants or role bindings.
3. Block key operations in key policies or authorization layers when needed.
4. Identify key IDs/versions and operations executed during the suspicious window.
5. Assess decrypted data, generated signatures, or extracted wrapped DEKs.
6. Rotate/revoke keys if key material or usage permissions may be compromised.
7. Verify deny propagation across all regions/replicas/caches.
8. Preserve audit evidence and investigate root cause.

Revoking permissions does not automatically revoke previously read plaintext or previously exported keys. If an attacker already obtained raw key material, handle as a key compromise and evaluate re-encryption, certificate revocation, or signature trust.

## 22. Policy caching and revocation latency

Applications or proxies may cache authorization decisions to reduce latency. Caching too long lets revoked permissions remain effective.

When designing caches, define:

- Maximum TTL aligned with operation risk level.
- Invalidation mechanisms when roles, policies, grants, or key states change.
- Whether online re-checks are required for `Decrypt`, `Sign`, `UnwrapKey`, or special operations.
- Behavior when the policy service is unavailable or caches expire.
- How stale allow and stale deny are handled.
- How policy version/fingerprint is attached to decisions.

Never use unbounded cached allows. For critical keys, prefer KMS-side authorization on every operation or short-lived grants/sessions with clear semantics. Caching non-sensitive metadata differs from caching key usage permissions.

## 23. Java example: default deny when no allow exists

The following snippet illustrates a simple evaluator: only a matching `ALLOW` rule permits access; a matching explicit `DENY` rejects access; missing policies or evaluation errors also reject access. This is an educational example, not a substitute for a tested policy engine or KMS-side authorization.

```java
import java.util.List;
import java.util.Map;
import java.util.function.Predicate;

enum Effect {
    ALLOW, DENY
}

record AccessRequest(
    String principal,
    String action,
    String resource,
    Map<String, String> context
) {}

record PolicyRule(
    Effect effect,
    Predicate<AccessRequest> condition
) {}

final class DefaultDenyAuthorizer {
    private DefaultDenyAuthorizer() {}

    static boolean isAllowed(
            AccessRequest request,
            List<PolicyRule> rules) {
        if (request == null || rules == null) {
            return false;
        }

        boolean matchedAllow = false;
        try {
            for (PolicyRule rule : rules) {
                if (rule == null || rule.effect() == null
                        || rule.condition() == null) {
                    return false;
                }

                if (rule.condition().test(request)) {
                    if (rule.effect() == Effect.DENY) {
                        return false;
                    }
                    matchedAllow = true;
                }
            }
            return matchedAllow;
        } catch (RuntimeException policyFailure) {
            return false;
        }
    }
}
```

The example applies explicit deny precedence in this evaluator. Production policies must be parsed/validated before accepting requests, rules must be immutable and versioned, conditions must use verified attributes, and decisions must be audited. Do not swallow exceptions without emitting safe metrics/audits; this snippet simply returns deny to demonstrate fail-closed behavior.

## 24. Java: checking permissions before calling KMS

Applications should verify business permissions and context before calling the KMS, yet must never treat client checks as the sole defense layer. KMS/IAM policies must still block operations if a workload is invoked outside intended flows.

```java
public final class KeyOperationService {
    private final PolicyRepository policyRepository;
    private final KmsClient kmsClient;

    public KeyOperationService(
            PolicyRepository policyRepository,
            KmsClient kmsClient) {
        this.policyRepository = policyRepository;
        this.kmsClient = kmsClient;
    }

    public byte[] decrypt(
            AccessRequest request,
            byte[] ciphertext,
            byte[] encryptionContext) {

        java.util.List<PolicyRule> rules;
        try {
            rules = policyRepository.loadActivePolicy();
        } catch (RuntimeException policyUnavailable) {
            throw new AccessDeniedException("Key operation denied");
        }

        if (!DefaultDenyAuthorizer.isAllowed(request, rules)) {
            throw new AccessDeniedException("Key operation denied");
        }

        // KMS must independently enforce the workload's key permissions.
        return kmsClient.decrypt(
            request.resource(), ciphertext, encryptionContext
        );
    }

}

public interface PolicyRepository {
    java.util.List<PolicyRule> loadActivePolicy();
}
```

`KmsClient` and `AccessDeniedException` must be defined per application; `PolicyRepository` must return only provenance-verified, schema-validated, versioned policies. This is an architectural illustration, not standalone compilable code. If a verified policy cannot be retrieved, deny. Avoid TOCTOU: the authorized context must be the exact context sent to KMS, and the resource must be the resolved key ID, unchanged between the two steps.

## 25. Testing default deny

Do not test only permitted requests. The system must prove requests lacking permissions or having invalid conditions are denied.

| Case | Expected outcome |
|---|---|
| Valid principal, matching action and resource allow | Allow |
| No matching policy | Deny |
| Matching explicit deny | Deny per defined policy precedence |
| Unauthenticated principal | Deny |
| Action not in allowlist | Deny |
| Out-of-scope key ID | Deny |
| Tenant context mismatch | Deny |
| Wrong environment | Deny |
| Missing or unparseable policy | Deny and alert |
| Authorization service timeout | Deny or approved degraded behavior; never silent allow |
| Missing or untrusted attribute | Deny |
| Key disabled/compromised | Deny usage operations per policy |
| Grant expired | Deny |
| Alias pointing to out-of-scope key | Deny |
| Caller requests admin permission from workload role | Deny |
| Cache holds stale allow after revocation | Decision must expire within revocation SLA |

Negative tests should run in unit, integration, and staging environments against real IAM/KMS policies. Mocked tests at the application layer do not prove KMS resource policies are enforced.

## 26. Auditing and monitoring deny decisions

Deny events are valuable for detecting misconfigurations and anomalous behavior. However, logs must avoid exposing secrets or leaking excessive internal policy details to attackers.

Appropriate audit fields:

- Verified principal/workload reference.
- Requested action and key ID/version.
- Policy version or decision source if available.
- `ALLOW`/`DENY` decision and normalized reason code.
- Timestamp, request ID, service, environment, and region.
- KMS operation ID or identity provider event ID if available.
- Minimized context containing no secrets or unnecessary PII.

Track metrics:

- Deny counts by principal, action, key, and service.
- Spikes in deny rate after deployments or policy changes.
- `Decrypt`/`Sign` attempts on out-of-scope keys.
- Changes to key policies, role bindings, grants, and break-glass activations.
- `DisableKey`, `ScheduleDeletion`, `PutKeyPolicy` operations outside change windows.
- Authorization timeouts, policy load failures, and stale caches.

Do not log plaintext, passwords, PINs, private keys, or DEKs in events. Reason codes should suffice for operators to investigate without necessarily exposing detailed internal policies to external callers.

## 27. Safe policy deployment

Policy changes can grant new permissions or lock operators themselves out of keys. A controlled change workflow is required.

1. Define use case, principal, action, resource, and context.
2. Author policy using default deny and minimum allows.
3. Review by key owner and security/platform teams.
4. Test positive and negative cases using a policy simulator/test environment if available.
5. Verify the policy does not inadvertently grant administrative permissions to the policy editor.
6. Roll out via canary or by key/workload groups.
7. Monitor deny/allow events, error rates, and operation latency.
8. Maintain a rollback plan and tested break-glass.
9. Record policy version, approver, and deployment reference in audits.

Do not deploy a replacement policy before confirming required access remains intact. For critical keys, maintain an independent, protected recovery path to avoid permanent lockouts.

## 28. Real-world scenario: Orders workload granted overly broad permissions

An Orders system shared a KMS key to protect DEKs across multiple data types. To fix an `AccessDenied` error, the operations team granted the `orders-api` role `kms:*` across all keys in the account. Later, an SSRF vulnerability in the service allowed an attacker to call internal endpoints and use the workload's identity to decrypt ciphertexts outside the Orders scope.

The team revoked the broad role, inspected operation audits, and identified potentially accessed keys/tenants. They separated keys by purpose, restricted the `orders-api` role to `GenerateDataKey` and `Decrypt` on the Orders KEK, added an encryption context with verified tenant ID, and kept key administration in a separate role. Signing keys and CA keys were no longer within this role's scope.

The team added negative tests for other keys, other tenants, development environment, `Sign`, `PutKeyPolicy`, and `ScheduleDeletion` actions. They verified actual KMS resource policies, not just the application's policy evaluator. Audits alerted whenever the workload requested operations outside baseline. After rollout, the service held only the permissions needed to process Orders data.

## 29. Common mistakes when applying default deny

- **Having default deny with overly broad allows:** policies still grant access to nearly the entire system.
- **Equating authentication with authorization:** valid principals are assumed allowed to use any key.
- **Granting permissions per key without per action:** reading metadata implies decrypt/sign.
- **Using one role for admins and workloads:** services can modify policies or delete keys.
- **Trusting caller-submitted attributes:** attackers can spoof tenant/environment/tags.
- **Not checking policies at the KMS:** application guards can be bypassed via other APIs.
- **Failing open on IAM/KMS timeouts:** dependency errors turn into allows.
- **Caching allows indefinitely:** revocations have no practical effect.
- **Using aliases without resolving key IDs:** permissions may apply to unintended target keys.
- **Not separating rotation and deletion permissions:** one operational action can cause data loss.
- **Break-glass without audit or expiry:** emergency permissions become standing admin paths.
- **Not testing explicit deny:** allows from other policies can unintentionally open access.
- **Lacking recovery paths:** policy changes can lock out legitimate operators.
- **Overly detailed logging:** deny events leak secrets or sensitive information.
- **Ignoring propagation:** some regions/replicas continue using stale policies.

## 30. Default deny implementation checklist

- [ ] Every request starts in a deny state.
- [ ] Principals are authenticated from a trusted identity provider/workload identity.
- [ ] Actions are defined individually per key operation.
- [ ] Resources are resolved to exact, scoped key IDs/versions.
- [ ] Mandatory context/attributes are verified from trusted sources.
- [ ] Allow policies grant only the minimum required permissions.
- [ ] Explicit deny and precedence are properly understood per the actual policy engine.
- [ ] RBAC/ABAC and role memberships are reviewed periodically.
- [ ] Key administrators, key users, auditors, and recovery operators are separated.
- [ ] Workloads lack policy mutation, export, or deletion permissions unless needed.
- [ ] Tenant isolation is bound via resource scope and encryption context.
- [ ] Confused deputy and privilege escalation are tested.
- [ ] Authorization timeouts, missing attributes, and policy errors all fail closed.
- [ ] Decision caching has TTLs and revocation propagation is measured.
- [ ] Break-glass has approval/dual control, expiry, alerts, and post-review.
- [ ] KMS/HSM independently enforces policies; application checks are an extra layer.
- [ ] Positive and negative tests cover actions, resources, context, and key states.
- [ ] Audits log principal, action, key ID/version, decision, reason code, and request ID.
- [ ] Policy changes have reviews, simulators/tests, canaries, rollbacks, and recovery paths.
- [ ] Procedures exist for revoking permissions and responding when a principal is compromised.

## 31. Self-check questions

1. What is default deny and why does it fit cryptographic key management?
2. How does authentication differ from authorization?
3. How do implicit deny and explicit deny differ?
4. Why should you not assume every KMS shares the same policy precedence?
5. Which principal, action, resource, and context components does a key operation request require?
6. Why should `DescribeKey` not imply `Decrypt`?
7. How does least privilege apply to a workload that only needs to sign artifacts?
8. How do RBAC and ABAC differ; when should they be combined?
9. Why are caller-asserted attributes untrustworthy?
10. How should fail-closed behave when the policy service times out?
11. Why does application authorization not replace KMS policy enforcement?
12. Which roles should separation of duties keep separate?
13. How does encryption context help restrict tenant access?
14. How can confused deputy happen when an encryption service holds broad KMS permissions?
15. Why must aliases and key IDs/versions be verified separately?
16. Which controls do just-in-time and break-glass access require?
17. How can caching authorization decisions delay permission revocation?
18. When a workload identity is compromised, what must be revoked?
19. Which negative tests prove default deny works?
20. What should audit events record to investigate denials without exposing key material?

Default deny sets a clear boundary for every key operation: only authenticated principals with specific permissions, targeting the right resource, and meeting all conditions may proceed. When policies are separated by operation, combining RBAC/ABAC, fail-closed, separation of duties, context binding, auditing, and deny testing, organizations reduce excess permissions and contain damage when an identity or workload is compromised throughout the entire key lifecycle.
