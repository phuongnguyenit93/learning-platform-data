# Test key access denial

In a key management system, successfully testing an `Encrypt`, `Decrypt`, or `Sign` operation only proves that the happy path works. The system must also prove that unauthorized principals are denied, keys in the wrong state cannot be used, and denied operations do not leak key material or produce unintended side effects. **Test key access denial** is the negative testing category that verifies key access boundaries are properly enforced across the application, IAM/policy engine, and KMS/HSM.

In the Security Key Management Fundamentals module, access permissions must align with the entire key lifecycle: creation, provisioning, storage, usage, export, rotation, revocation, and destruction. A good test must simultaneously consider principal, key ID/version, action, environment, key state, and contextual conditions. Testing must also confirm that denial events are recorded, logs contain no secrets, and caches or replicas do not continue honoring revoked permissions.

## 1. Objectives of key access denial testing

Key access denial testing answers these questions:

- Are unauthorized principals denied when invoking key operations?
- Is `Decrypt` permission separated from `Encrypt`, `Sign`, `Export`, and `Unwrap`?
- Are permissions on one key ID isolated from other key IDs or versions?
- Are deny rules enforced when a key is disabled, revoked, compromised, or destroyed?
- Are environment, tenant, region, workload identity, and validity period conditions checked?
- When policy or KMS/HSM denies an action, does the application prevent data and key material from proceeding?
- Are denials audited without logging passwords, tokens, key bytes, or plaintext?
- Do recently revoked permissions remain valid in any cache, session, or replica?

The expected outcome is not just an exception. The system must deny the right principal/action/resource, perform no cryptographic operation, return no data, make no key state changes, and produce appropriate audit evidence.

## 2. Distinguishing denial layers

Access can be denied at multiple layers. Tests must know which layer is responsible and which event proves the decision.

| Layer | Example | What to verify |
|---|---|---|
| Application | User without required role calls decrypt endpoint | Application denies before calling KMS; no plaintext returned |
| IAM/RBAC/ABAC | Workload lacks `kms:Decrypt` action or fails condition | Policy engine returns deny; no successful KMS operation |
| KMS/HSM | Principal is authenticated but key policy disallows operation | KMS/HSM denies and emits corresponding audit event |
| Key state | Key is disabled, pending deletion, or no longer active | Operation is not performed per service semantics |
| Provider/API | Provider does not support operation or key usage | Error is classified properly, not mistaken for authorization success |
| Context | Wrong tenant, region, purpose, or environment | Request is denied even if principal has permission in another context |

Do not lump all errors into `AccessDenied`. For example, `InvalidCiphertext`, `BadPadding`, network errors, and `AccessDenied` have different root causes. Tests must distinguish authorization errors from data or infrastructure errors while ensuring responses returned to clients do not disclose sensitive details.

## 3. Building a principal, action, and key matrix

Before writing tests, build an expected permission matrix. The matrix should include both allowed and denied permissions so testing does not inadvertently break legitimate functionality.

| Principal | Encrypt | Decrypt | Sign | Export plaintext | Export wrapped |
|---|---:|---:|---:|---:|---:|
| `billing-writer` | Allow on billing DEK | Deny | Deny | Deny | Deny |
| `billing-reader` | Deny | Allow on billing DEK | Deny | Deny | Deny |
| `signing-service` | Deny | Deny | Allow on signing key | Deny | Deny |
| `key-migration-job` | Deny | Deny by default | Deny | Deny | Conditional allow on approved keys |
| `unknown-workload` | Deny | Deny | Deny | Deny | Deny |

The matrix above is only an example. Actual permissions must be derived from approved policy. A principal with decrypt permission does not automatically gain export permission; a key operator permitted to view metadata does not automatically gain permission to use the key for signing or decryption.

Test across these axes as well:

- **Principal:** user, service account, workload identity, administrator, unknown identity.
- **Action:** encrypt, decrypt, sign, verify, wrap, unwrap, export, import, rotate, disable, destroy.
- **Resource:** key ID, key version, alias, tenant, or key classification.
- **Key state:** active, disabled, decrypt-only, scheduled for deletion, compromised, destroyed.
- **Context:** environment, region, network, time, request purpose, ticket/approval.
- **Decision:** allow, explicit deny, implicit deny, expired permission, or policy evaluation failure.

## 4. Testing default deny and least privilege

Default deny means requests without an explicit allow rule are rejected. This is critical when new keys, new principals, or new actions are added to the system.

Tests must cover:

1. A principal granted no policy cannot call any sensitive operation.
2. A principal with only `Encrypt` cannot call `Decrypt`.
3. A principal with only `Decrypt` cannot call `ExportKey` or `UnwrapKey` unless granted by policy.
4. Permission on `key-A` does not allow operations on `key-B`.
5. Permission on the current version does not automatically extend to a new version if policy requires explicit grants.
6. A policy missing a required condition must deny.
7. Unreadable policies or evaluation failures must fail-closed for sensitive operations.

Tests must verify there are no unintended wildcards such as `key/*` or `kms:*` in production policies. If the system uses policy inheritance, verify inherited permissions from organization, project, folder, account, group, and resource policies.

## 5. Testing explicit deny and policy precedence

A policy engine may support allow rules, deny rules, and inheritance. Explicit deny typically overrides allow, though semantics depend on the IAM system. Test according to the exact rules of the platform.

Example scenarios:

| Policy condition | Allow rule | Deny rule | Expected outcome |
|---|---|---|---|
| Principal has decrypt permission | Yes | No | Allow if other conditions are valid |
| Principal has decrypt permission | Yes | Explicit deny present | Deny |
| Principal has no rule | No | No | Deny via default deny |
| Workload in wrong environment | Yes | Condition unsatisfied | Deny |
| Permission expired | Yes | Expired | Deny |
| Policy evaluation indeterminate | Unclear | Unclear | Fail-closed per policy |

Do not test policy documents merely by reading their contents. Send actual requests through the policy engine or KMS/HSM in a test environment to confirm actual enforcement matches expectations.

## 6. Testing key state and lifecycle

Valid permissions do not mean a key can always be used. Key state can cause operations to be denied or actions to be restricted.

| Key state | Test to perform | Expected outcome |
|---|---|---|
| Active | Unauthorized principal calls encrypt/decrypt | Deny due to authorization |
| Disabled | Authorized principal calls operation on disabled key | Cryptographic operation not performed |
| Decrypt-only | Call encrypt using a decrypt-only key | Deny; valid decrypt may still be permitted |
| Scheduled for deletion | Call operations per KMS semantics during waiting period | Outcome matches service state machine |
| Compromised/revoked | Call new operations per incident response policy | Deny or allow only approved recovery workflows |
| Destroyed | Call any operation requiring key material | Destroyed key cannot be used |

Do not assume all KMS/HSM services share the same state machine. Some services have `PendingDeletion`, others use `Disabled` or `Deactivated`; some support decrypt-only through a separate policy rather than a native state. Tests must follow the semantics of the specific service in use.

For older keys still needed to decrypt data, tests must verify that decrypt permission continues working while new encrypt operations are denied. Conversely, if a key is compromised and policy requires complete blocking, do not let normal decrypt paths continue working merely because old data still depends on it.

## 7. Testing key ID, version, and tenant boundaries

A common mistake is checking permissions at the alias or logical key level without binding to the actual version used. This can let a principal authorized for one key inadvertently access another.

Test cases:

- A principal authorized for `customer-key` cannot use `payroll-key`.
- Permissions for tenant A cannot be used to access keys belonging to tenant B.
- Updating an alias to a new version does not automatically expand old permissions if the new version has a different policy.
- Ciphertext containing an invalid key ID or a key ID from another tenant must be rejected.
- Requests altering the key ID in metadata/AAD must fail or be denied by policy.
- Retired/disabled key versions must follow legacy data reading policies.
- Principals cannot use wildcards or alias injection to bypass resource boundaries.

Use specific key IDs/versions in test fixtures. Do not inspect only the client-supplied alias string; verify that the server resolves the alias to the right resource and enforces authorization on the actual resource.

## 8. Testing context and ABAC conditions

ABAC may determine access based on attributes of the principal, resource, and request. Tests should vary each attribute to verify that conditions are enforced accurately.

Example:

| Attribute | Valid value | Value to deny |
|---|---|---|
| Environment | `production` for approved production workloads | `development` or mismatched environment |
| Region | Policy-approved region | Region outside the allowlist |
| Tenant | Tenant owning the key | Different tenant |
| Purpose | Declared `customer-data-decrypt` | Unknown or unrelated purpose |
| Approval | Valid ticket/approval | Missing, expired, or revoked |
| Network/workload identity | Authenticated workload identity | Spoofed identity, wrong namespace, or untrusted source |
| Time window | Within granted validity period | Before start time or after expiry |

Test boundary times, timezones, null/missing attributes, and malformed values. Do not treat a missing attribute as valid if policy requires it. For context derived from request bodies, do not trust client-asserted values; obtain or verify them from an identity provider, gateway, or authoritative source.

## 9. Testing for no side effects on denial

A denied request must stop before executing unauthorized operations. Beyond error codes, verify:

- KMS/HSM does not receive cryptographic operation requests if the application denied at the authorization layer.
- No plaintext, new ciphertext, or signature is returned.
- No unintended key creation, rotation, disabling, or export occurs.
- Key metadata, aliases, versions, usage counters, or migration checkpoints are unchanged.
- No partial data is written to databases/object storage.
- Transactions are not left in an incomplete state and jobs do not continue running after denial.
- No automatic retry occurs using a different principal or broader credentials.

For multi-step operations such as unwrapping a DEK and then decrypting a payload, tests must verify that if authorization is denied, subsequent steps are not executed. If failure occurs after an irreversible side effect, the application needs a transaction/state machine and audit to determine final state.

## 10. Testing error responses and leakage prevention

Error messages returned to clients should be sufficient for handling without disclosing details that help attackers probe keys or policies.

For example, clients may receive a generic `403 Forbidden` or business code `KEY_OPERATION_NOT_ALLOWED`. Internal audit logs may record specific reasons such as `PRINCIPAL_NOT_AUTHORIZED`, `KEY_DISABLED`, or `CONDITION_NOT_MET` subject to log access controls.

Tests must verify responses do not contain:

- Key material, private key encodings, or secret bytes.
- Passwords, PINs, API tokens, access tokens, or credentials.
- Plaintext or partial decrypted data.
- Full policy documents, internal group names, or unnecessary sensitive IAM details.
- Stack traces, file paths, HSM slot details, or sensitive infrastructure configuration.

Do not use the same detailed error message for clients and audit logs. Client responses can be standardized while internal audit records retain controlled reason codes to support investigations.

## 11. Testing audit events on access denial

Access denial is also a security event requiring visibility. Tests must verify events are recorded at the right layer:

- If the application denies before calling KMS, the application/policy audit must log `DENY` and KMS should have no corresponding crypto request.
- If a request reaches KMS/HSM and is denied by key policy, the KMS/HSM audit must record principal, key ID, action, decision, and reason/result per service capabilities.
- If the policy engine errors or times out, the system must record the decision failure and not allow the operation by default.
- If the audit sink is temporarily unavailable, behavior must follow defined policy; sensitive operations may need to fail-closed.

Audit events need event ID, timestamp, principal, key ID/version, action, decision, outcome, request/correlation ID, and reason code. Do not log secret values. Tests must also verify that events are not duplicated infinitely on retries and can be correlated with the original request.

## 12. Java example: unit test verifying KMS is not called on denial

This example uses JUnit 5 and Mockito to test that authorization occurs before the crypto operation. This tests the application layer; it does not replace integration tests with real IAM/KMS/HSM.

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class KeyAccessServiceTest {
    @Mock KeyAuthorizer authorizer;
    @Mock KmsClient kmsClient;

    @Test
    void deniesDecryptBeforeCallingKms() {
        Principal principal = new Principal("workload:reporting-job");
        KeyRef key = new KeyRef("customer-data-key", "v4");

        when(authorizer.isAllowed(principal, key, KeyAction.DECRYPT))
                .thenReturn(false);

        KeyAccessService service = new KeyAccessService(authorizer, kmsClient);

        assertThrows(
                KeyAccessDeniedException.class,
                () -> service.decrypt(principal, key, new byte[] {1, 2, 3}));

        verify(kmsClient, never()).decrypt(eq(key), any(byte[].class));
    }
}
```

Types `Principal`, `KeyRef`, `KeyAction`, `KeyAuthorizer`, `KmsClient`, `KeyAccessService`, and `KeyAccessDeniedException` are illustrative domain types to be defined per application. Matchers `eq(key)` and `any(byte[].class)` verify there is no `decrypt` call for that key regardless of byte array identity.

A simple service can follow this principle:

```java
public final class KeyAccessService {
    private final KeyAuthorizer authorizer;
    private final KmsClient kmsClient;

    public KeyAccessService(KeyAuthorizer authorizer, KmsClient kmsClient) {
        this.authorizer = authorizer;
        this.kmsClient = kmsClient;
    }

    public byte[] decrypt(Principal principal, KeyRef key, byte[] ciphertext) {
        if (!authorizer.isAllowed(principal, key, KeyAction.DECRYPT)) {
            throw new KeyAccessDeniedException("KEY_OPERATION_NOT_ALLOWED");
        }
        return kmsClient.decrypt(key, ciphertext);
    }
}
```

In production, authorization must derive the principal from an authenticated identity rather than accepting an arbitrary client-supplied principal string. `KeyAuthorizer` must evaluate resource, action, and context; KMS/HSM still needs independent policies to protect against application bypass or compromise.

## 13. Integration testing with KMS/HSM or providers

Unit tests prove application code invokes checks in the right order, but do not prove policies are deployed accurately on KMS/HSM. Integration tests must use a test key and test principal in an isolated account/project/partition.

An integration test scenario:

1. Create a test key with a defined key ID and version.
2. Create a test principal lacking `Decrypt` permission on that key.
3. Authenticate the principal via workload identity or test credentials.
4. Call the KMS/HSM `Decrypt` API directly, bypassing the application layer.
5. Verify the service returns the corresponding authorization/state error.
6. Query the audit source and verify a `DENY` event with the right principal, key ID, action, and timestamp.
7. Verify no plaintext or crypto result is returned.
8. Grant proper permission in a separate test and verify the valid operation succeeds, proving the deny test did not fail due to broken key configuration.
9. Revoke the permission and verify subsequent requests are denied within the defined propagation window.

Do not use production keys or customer data in deny tests. Use test keys, test ciphertexts, and principals with dedicated lifecycles; after testing, revoke credentials and clean up resources per procedure. If KMS/HSM incurs costs or API limits, control retries so tests do not generate unnecessary load.

## 14. Testing caches, sessions, and propagation after permission revocation

A newly revoked policy may not take effect everywhere immediately. Applications may cache allow decisions, gateways may cache token introspection, or workers may retain old sessions.

Tests should verify:

- After revoking a role/permission, new requests are denied within the target propagation time.
- Cache invalidation is emitted and processed successfully.
- Replicas or regions do not continue using old policies beyond the defined TTL.
- Tokens/sessions issued prior to revocation are invalidated according to policy.
- Workload restarts do not restore old credentials or policies from local cache.
- If the policy service is unavailable, sensitive operations do not default to allow.

Measure **revocation latency** from when the policy takes effect at the source until all enforcement points reject requests. Do not test only one instance or one request immediately after updating policy; test across different nodes, regions, and access paths.

## 15. Testing race conditions and concurrent requests

Authorization can change while a request is in flight. For example, a principal is granted permission at the start but revoked before KMS executes the operation. Policy must define the linearization point: when an allow decision is considered effective and whether an already-started request may complete.

Scenarios to test:

- Two concurrent requests when permission is revoked.
- Key rotation or disable occurring between authorization and cryptographic operation.
- Alias changing version while a request is in flight.
- Policy cache refreshing while multiple workers are using it.
- Request retries after timeout when the first outcome is unknown.

Depending on architecture, short-lived authorization decisions, fencing/version tokens, policy revisions, or letting KMS/HSM re-evaluate permissions at execution time may be needed. Do not assume a single permission check at the start of a request guarantees validity at every subsequent step.

## 16. Mutation testing and regression testing for policies

Mutation testing helps evaluate whether the test suite catches policy errors. Create policy variants in a test environment:

- Remove the `tenantId` condition.
- Change `Deny` to `Allow`.
- Widen resource from a single key ID to a wildcard.
- Add `ExportKey` action to a decrypt-only role.
- Remove environment or approval conditions.
- Change default deny to default allow.

The test suite must fail on mutations that grant unauthorized permissions. With policy-as-code, store policies and tests together in version control, require independent reviews, and run tests on every policy change.

The regression suite should retain deny cases that previously caused incidents. Re-run relevant tests whenever roles, key policies, providers, KMS configuration, or key ID resolution logic change.

## 17. Minimum test matrix

| Category | Test case | Expected result to confirm |
|---|---|---|
| Identity | Unauthenticated principal | Deny before accessing key |
| Least privilege | Has encrypt, lacks decrypt | Decrypt denied |
| Resource boundary | Has key A permission, calls key B | Deny |
| Action boundary | Has decrypt, calls export plaintext | Deny |
| Explicit deny | Allow and explicit deny both match | Per precedence, usually deny |
| Context | Wrong tenant/environment/region | Deny |
| Key state | Key disabled or destroyed | Crypto operation fails |
| Version | Alias points to unpermitted version | Denied per resource/version policy |
| Side effect | Request denied | No crypto result or metadata mutation |
| Audit | Access denied | Deny event present, no secrets in logs |
| Error handling | Policy/KMS unavailable | Fail-closed per policy |
| Propagation | Permission recently revoked | Request rejected within propagation SLA |
| Concurrency | Revoke runs concurrently with decrypt | Behavior matches defined effective point |
| Regression | Policy mutation broadens permissions | Test suite detects and fails |

## 18. Implementation checklist for Test key access denial

- Build a principal × action × key ID/version × context matrix.
- Test default deny and explicit deny precedence.
- Test least privilege across encrypt, decrypt, sign, wrap, unwrap, and export.
- Test key states: active, disabled, decrypt-only, pending deletion, compromised, and destroyed.
- Test tenant, environment, region, purpose, approval, and validity period.
- Verify application-layer denial occurs before calling KMS/HSM where applicable.
- Test KMS/HSM policies directly to avoid relying solely on unit tests.
- Verify no plaintext, key material, signatures, or side effects occur on denial.
- Check that client responses do not leak policies, key existence, or sensitive infrastructure info.
- Check that deny audit events have full context without containing secrets.
- Test caches, sessions, replicas, and propagation after revoking permissions.
- Test race conditions between authorization, key state changes, and cryptographic operations.
- Use test keys/principals/ciphertexts in an isolated environment.
- Run regression and policy mutation tests when modifying IAM or key policies.
- Store test evidence, policy version, key ID, principal, timestamp, and results.

Test key access denial is mandatory testing for key protection boundaries. A system is trustworthy only when permissions are granted accurately to principals and resources, and all out-of-scope requests are consistently denied. Test results must prove the deny decision, the absence of cryptographic operations or side effects, complete auditing, and propagation of revoked permissions across all workloads. Combining unit tests, KMS/HSM integration tests, context tests, concurrency tests, and policy regressions helps detect authorization bugs early before they become key or data exposure incidents.

## References

- [NIST SP 800-57 Part 1 Rev. 5: Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final)
- [NIST SP 800-53 Rev. 5: Security and Privacy Controls for Information Systems and Organizations](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final)
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)
- [Java SE API: `java.security.Provider`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/Provider.html)
