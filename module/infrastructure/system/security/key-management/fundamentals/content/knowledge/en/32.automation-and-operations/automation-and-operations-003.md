# Key provisioning pipeline: Automating cryptographic key provisioning

A **key provisioning pipeline** is a controlled workflow for receiving requests, authenticating principals, evaluating policies, generating or importing keys, registering metadata, granting usage permissions, distributing required information, validating, and activating keys. The pipeline turns key provisioning into a repeatable, auditable process that can recover when a step fails.

In cryptographic key management, provisioning is more than generating a sequence of random bytes. A key is only ready for an application when its algorithm and purpose are approved, it is generated inside an appropriate protection boundary, permissions are granted to the right principal, metadata is recorded, consumers can access it per policy, and its state is consistently activated.

A pipeline can serve many asset types: KEKs in a KMS/HSM, DEKs for envelope encryption, signing key pairs, TLS keys, HMAC keys, or PKI certificates. Each type has different generation and distribution methods. For example, a signing private key should normally stay inside an HSM; a public key can be distributed more broadly; a DEK may be returned once in plaintext to the application alongside its wrapped copy for storage.

## 1. Objectives and scope of a key provisioning pipeline

A well-designed pipeline must achieve these objectives:

- **Correct identity:** only authenticated and authorized principals may request key creation or retrieval.
- **Correct purpose:** algorithm, size, purpose, environment, and data scope must comply with policy.
- **Key material protection:** generate keys inside a KMS/HSM where appropriate; restrict export and avoid putting plaintext keys into logs or configuration stores.
- **Least privilege:** applications receive only the operational permissions needed on the exact key.
- **State consistency:** metadata, policy, grants, and key status reflect the same provisioning outcome.
- **Auditability:** each critical step has a request ID, actor, timestamp, result, and evidence.
- **Resilience:** retries do not create unintended duplicate keys; mid-flight errors have compensation and reconciliation mechanisms.
- **Long-term operability:** supports lifecycle operations such as rotate, revoke, disable, backup, recovery, and destroy.

The pipeline may run when creating environments, deploying services, onboarding tenants, issuing certificates, or when an application requests a DEK. You should not use an identical flow for every key type. Build shared stages and then apply profiles based on key type and purpose.

## 2. Key types and differing provisioning methods

Before designing the pipeline, distinguish what asset is being provisioned:

| Asset type | Common generation method | What is distributed |
|---|---|---|
| KEK in KMS/HSM | Created directly inside the KMS/HSM. | Key ID/handle and permissions to call wrap/unwrap or encrypt/decrypt. |
| Data DEK | Generated randomly in the application or via KMS `GenerateDataKey` API. | Short-lived plaintext DEK and wrapped DEK copy to store alongside ciphertext. |
| Signing key pair | Generated inside HSM/KMS if private key must be non-exportable. | Private key handle for signing operations and public key/certificate for verification. |
| TLS key | Generate private key in workload/HSM, then send CSR to CA; or follow approved PKI workflow. | Protected private key at generation site and public certificate. |
| HMAC key | Generated via CSPRNG or KMS/HSM. | Handle or key material provisioned only to components authorized for MAC/verify. |
| Externally imported key | Imported via a controlled process with source and format checks. | Key ID/handle along with corresponding metadata and policy. |

**CreateKey** and **GenerateDataKey** typically have different purposes. `CreateKey` creates a long-lived managed key such as a KEK; `GenerateDataKey` creates a data key for a single object or encryption session. With envelope encryption, an application can receive a plaintext DEK to encrypt data while also receiving a wrapped DEK for storage. The application must clear the plaintext DEK after completing the task within its memory control capabilities.

Do not distribute a private key simply because an application needs to sign. If the KMS/HSM supports signing via a key handle, keep the signing operation within the protection boundary and grant only sign permission to the workload.

## 3. Overall pipeline architecture

A typical pipeline consists of the following components:

~~~text
Application / Platform / Tenant onboarding
                |
                v
         Provisioning request
                |
                v
      Identity authentication
                |
                v
       Policy and approval gate
                |
                v
       Key generation/import
          KMS / HSM / PKI
                |
                v
       Metadata registration
                |
                v
       Grant / access binding
                |
                v
    Handle / certificate / wrapped key
                |
                v
       Validation and activation
                |
                v
       Audit + inventory + monitor
~~~

The orchestrator coordinates steps and persists workflow state. The KMS/HSM or CA performs cryptographic operations. The registry stores metadata and dependency relationships. IAM or key policies determine which principals can perform operations. The audit pipeline stores evidence independently. Applications only receive the information required to use the key.

The pipeline must not become an entity with unlimited privileges. The orchestrator account should be scoped by key type, environment, operation, and resource boundaries. If one workflow has permission to create, grant, export, and destroy every key, compromising the orchestrator could impact the entire system.

## 4. Provisioning state model

Every request needs clear states for operations and recovery. Specific state names may vary, but a logical model can include:

| State | Meaning |
|---|---|
| REQUESTED | Request received and assigned a request ID. |
| VALIDATING | Authenticating principal, validating input, and evaluating policy. |
| APPROVAL_PENDING | Awaiting approval if the key type requires it. |
| GENERATING | KMS/HSM/CA is generating or importing the key. |
| GENERATED | Backend returned a key ID or handle. |
| REGISTERING | Recording metadata and ownership relationships. |
| GRANTING | Granting permissions to workload or role. |
| DISTRIBUTING | Distributing handle, public key, certificate, or wrapped key. |
| VERIFYING | Verifying attributes, permissions, and usability. |
| ACTIVE | Key is ready per policy and permitted for use. |
| FAILED | A step could not complete; requires handling or retry. |
| COMPENSATING | Revoking grants, disabling, or handling partially created resources. |
| CANCELLED | Workflow was cancelled before activation. |

Do not transition to ACTIVE solely because the key-creation API returned success. Verify that metadata, permissions, policies, and outputs were stored properly. Likewise, a FAILED state does not mean the resource vanished automatically: the backend may have created the key before a later step failed.

Every state transition should record timestamp, actor or service identity, request ID, outcome, and normalized error. The current state must be reconcilable with the backend rather than blindly trusting the orchestrator's record.

## 5. Step 1: Request intake and normalization

A provisioning request must contain enough attributes for the policy engine to decide. A request may include:

- Business owner and technical owner.
- Principal or workload identity that will use the key.
- Purpose: encrypt, decrypt, sign, verify, wrap, unwrap, or MAC.
- Key type: symmetric, asymmetric, HMAC, KEK, DEK, or TLS/PKI.
- Requested algorithm, key size, curve, or parameters.
- Environment: development, test, staging, or production.
- Tenant, application, data classification, and resource scope.
- Exportability, backup, recovery, and KMS/HSM location requirements.
- Cryptoperiod, TTL, or expiration date if applicable.
- Request ID/idempotency key, justification, and change/approval reference.

Callers should not freely choose arbitrary algorithms or key sizes. Callers can state needs, but the pipeline must validate against an allowlist and approved profiles. Fields such as owner, tenant, and environment should be derived or verified from identity and resource management systems rather than trusting client-supplied values alone.

Logical request example:

~~~yaml
request:
  request_id: req-2026-00421
  owner: payments-platform
  principal: service:invoice-api
  environment: production
  tenant: tenant-042
  key_profile: invoice-signing-rsa3072
  purpose: sign
  exportable: false
  approval_ref: change-2026-1182
~~~

This is an illustrative structure. Real configurations require schema validation, length limits, enum allowlists, and source verification for each attribute.

## 6. Step 2: Principal authentication and policy evaluation

Before creating a key, the pipeline must authenticate the requester. Common mechanisms include workload identity, cloud identity, service accounts, mTLS certificates, or short-lived tokens. Avoid embedding a long-lived admin token in source code or container images to bootstrap every request.

After authentication comes authorization. The policy engine should verify:

1. Is the principal allowed to request creating this key type?
2. Does the principal belong to the designated owner or tenant?
3. Are the purpose and environment within allowed scope?
4. Are the algorithm, size, and parameters on the allowlist?
5. Are the export, backup, and recovery requirements permitted?
6. Is independent approval or dual control required?
7. Are quotas, key-count limits, and rate limits within bounds?

Apply default deny. Do not grant permission to create production keys merely because a workload can read regular secrets. Key creation, grant issuance, export, and destruction permissions must be separated by role.

### Risk-based approvals

Not every request requires human approval. A short-lived DEK for an authenticated workload can follow automated policy. Issuance signing keys, CA keys, production KEKs, or import/export requests may require change approval, two approvers, or special governance workflows.

Approvals must be bound to the exact key profile, owner, purpose, environment, and request ID. Do not reuse a generic approval for another request or modify attributes after approval.

## 7. Step 3: Generating or importing keys within the proper boundary

When policy permits, the pipeline calls the KMS/HSM/PKI to create the key. For software keys, use a CSPRNG and standard APIs such as `SecureRandom`, `KeyGenerator`, or `KeyPairGenerator`. For critical keys, prefer generating inside an HSM/KMS so private keys or KEKs never enter the application heap.

Required controls:

- Select an approved provider, device, or KMS endpoint.
- Specify algorithm, key size, curve, usage, and exportability.
- Confirm the key is generated from an appropriate cryptographic random source.
- Verify the backend returns a valid key ID/handle belonging to the right account/project/partition.
- Never log key bytes, private keys, plaintext DEKs, or responses containing key material.
- If importing, verify source, format, checksum/manifest per procedure, and import permissions.
- Record provider, HSM partition, or key store location where metadata storage is allowed.

### Example with symmetric keys and envelope encryption

An application needing to encrypt a record can call the KMS to create a DEK bound to a KEK:

~~~text
Application -> KMS: GenerateDataKey(KEK, AES-256)
KMS -> Application: plaintext DEK + wrapped DEK
Application: encrypt record with plaintext DEK
Application: store ciphertext + wrapped DEK + key metadata
Application: clear plaintext DEK buffer
~~~

The wrapped DEK is stored alongside the ciphertext so the KMS can unwrap it later according to policy. The plaintext DEK exists only as long as needed and only within the authorized workload. When reading data, the application sends the wrapped DEK to the KMS to unwrap, then uses the DEK in memory to decrypt.

### Example with signing key pairs

For production signing keys, the pipeline instructs the KMS/HSM to generate a key pair with `sign` usage. The private key stays inside the device; the application receives a key ID/handle to invoke signing. The public key is exported to create a certificate or distribute to verifiers. Do not pass private keys through a secret manager if remote signing operations can be used.

## 8. Step 4: Registering metadata and inventory

After the backend creates the key, the pipeline must record metadata in a registry or inventory. Metadata helps look up owners, purposes, status, and dependencies without reading key material.

Commonly needed fields:

| Field | Purpose |
|---|---|
| key_id / alias | Backend identifier and lookup name. |
| version | Key version or active version. |
| algorithm / key_size | Algorithm and key size. |
| purpose / usage | Permitted purposes. |
| owner / principal | Owner and workload permitted to use the key. |
| tenant / environment | Data scope and environment. |
| provider / location | KMS, HSM partition, or provider. |
| exportable | Whether the key is exportable per backend metadata. |
| created_at / activated_at | Lifecycle timestamps. |
| cryptoperiod / expires_at | Usage lifetime or review date. |
| status | Provisioning status and backend status. |
| approval_ref / request_id | Workflow linkage and approval evidence. |
| dependencies | Dependent DEKs, KEKs, certificates, services, or data. |

Do not store raw key material, private keys, passwords, or plaintext DEKs in the inventory. If public keys or certificates are needed, store the public portion with its fingerprint and issuance source. The registry requires restricted write access, change history, and reconciliation capability with the KMS/HSM.

Metadata must be durably persisted before the workflow publishes the key as ACTIVE. If the backend creates the key successfully but metadata recording fails, the pipeline must mark the resource incomplete and provide a mechanism to find/reconcile orphan keys.

## 9. Step 5: Granting permissions and binding principals

After registering metadata, the pipeline grants permissions to the workload. Permissions must be scoped by key ID, operation, and context. Examples:

- The invoice service can sign using the invoice signing key.
- The verification service can only fetch the public key and verify.
- The storage service can encrypt or decrypt data for its assigned tenant.
- The KEK management service can wrap/unwrap DEKs but cannot read business data.
- Auditors can only view metadata and audit events.

Do not grant administrative permissions to an application just so it can use a key. Separate the data plane from the control plane: applications perform business operations, while permissions to grant, change policy, import/export, disable, and destroy belong to separate administrative roles.

If the platform supports temporary grants, set an expiration and limit operations. For long-lived permissions, conduct periodic reviews and revoke them when workloads are decommissioned or change owners.

## 10. Step 6: Distributing required information

The pipeline does not necessarily distribute key material. What is returned to the caller depends on key type:

| Key type | Appropriate output |
|---|---|
| Non-exportable KEK | Key ID/handle and permission to call KMS/HSM. |
| Non-exportable private signing key | Key ID/handle for remote signing; public key/certificate for verification. |
| DEK in envelope encryption | Short-lived plaintext DEK and wrapped DEK for storage. |
| Public verification key | Public key or certificate over a trusted distribution channel. |
| TLS credential | Certificate and reference to the private key protected at its generation site. |
| HMAC key | Handle or key material only to workloads needing it, depending on design and provider. |

Distribution channels must use mutual authentication where needed, encryption in transit, and restricted read permissions. Do not put private keys or plaintext DEKs into long-lived configuration variables, source code, images, logs, tickets, or CI/CD artifacts.

If transferring key material is unavoidable, establish a dedicated process: verify the recipient, protect the channel, wrap-encrypt the key, control copies, limit retention time, confirm receipt, and destroy temporary copies. Exporting must be approved per key policy.

## 11. Step 7: Pre-activation validation

Before marking ACTIVE, the pipeline should verify:

- Key ID, version, and owner match the request.
- Algorithm, key size, usage, and exportability match the profile.
- Backend status is usable/enabled per platform semantics.
- Policies and grants bind the right principal, key ID, and operations.
- The caller cannot perform out-of-scope operations.
- The caller can perform required operations in an appropriate test environment.
- Public key/certificate has a valid fingerprint and trust chain if applicable.
- Metadata is recorded and linked to the request/approval.
- Audit events for critical steps have been ingested or have a reconciliation mechanism.

Self-tests must avoid side effects or data exposure. For example, a signing key can sign a random challenge and verify with the public key; an encryption key can test encrypt/decrypt on non-sensitive test data. Do not log challenges containing secrets or key material.

When testing permissions, verify both allowed and denied cases. A test showing `sign` succeeds does not prove the principal cannot export the private key or call `decrypt` unauthorized.

## 12. Step 8: Activation and state publication

Once previous steps succeed, the pipeline updates the status to ACTIVE in the registry and notifies the requester. Activation requires consistency:

1. The backend key is created and enabled.
2. Metadata is recorded.
3. Grants/policies are applied.
4. Necessary references/outputs are distributed.
5. Validation checks PASS.
6. Audit events and request status are updated.

If any step fails, do not publish the key as ACTIVE. Depending on the key type, the pipeline can disable the key, revoke grants, or hold a generated/pending state for investigation. Do not automatically destroy every partially created key immediately: destruction can be irreversible and must follow policy, especially if the backend has a recovery window or the key has already been referenced.

## 13. Idempotency, retries, and mid-flight error handling

Provisioning is a multi-step workflow and can encounter timeouts after the backend has executed an operation. For example, the KMS creates a key successfully, but the response is lost; the orchestrator retries and accidentally creates another key. Therefore, idempotency and reconciliation must be designed in.

### Idempotency

- Each request has a unique ID or idempotency key.
- Persist state and result by request ID before calling the backend.
- If the backend supports idempotency tokens, pass the same token on retries.
- If unsupported, look up already created resources by correlation metadata before recreating.
- Do not treat a timeout as a definite failure; query the backend to determine the outcome.
- Block two concurrent workflows from processing the same request or logical key.

### Retries

Retries are only suitable for transient errors such as throttling, network timeouts, or unavailable backends. Use exponential backoff with jitter and bound the number of attempts. Do not retry indefinitely on policy errors, invalid parameters, or rejected approvals.

### Compensation

There is no atomic distributed transaction across KMS, registry, IAM, and secret delivery. Pipelines typically need a saga pattern with compensating actions:

| Failure | Applicable compensating action |
|---|---|
| Key created, metadata write failed | Place key ID in reconciliation queue; disable or hold pending per policy. |
| Metadata succeeded, grant failed | Keep status non-active; retry grant or roll back workflow metadata. |
| Grant succeeded, distribution failed | Revoke grant if no longer needed; keep key pending for investigation. |
| Distribution succeeded, validation failed | Halt new permissions, revoke grant, and disable according to risk level. |
| Audit sink unavailable | Do not skip audit; persist to a durable outbox and retry per policy before completing. |

Compensating actions must be idempotent. Before disabling or destroying, verify the key has not been activated or validly referenced by another workflow.

## 14. Reconciliation and drift detection

Even a pipeline with retries can leave discrepancies between the registry, IAM, and the backend. Reconciliation is a periodic job comparing desired state with actual state.

Cases to detect:

- KMS has a key ID, but the registry lacks corresponding metadata.
- Registry shows ACTIVE, while the backend key is disabled or pending deletion.
- Backend policy contains principals outside the approved list.
- Grants have expired but have not been revoked.
- A new key version was created, yet the application still uses the old version unexpectedly.
- A key lacks an owner or a clear purpose.
- Backups/replicas are not recorded in the inventory.
- A request has stayed in pending state too long.

Reconciliation should not automatically delete resources of unknown origin. Before fixing drift, classify the root cause, check the owner, and generate an audit event. For changes that could cause data loss, require approval or a dry-run mode.

## 15. Integrating the pipeline with CI/CD and Infrastructure as Code

CI/CD can automate creating roles, key policies, KMS aliases, audit subscriptions, and workload permissions. However, an infrastructure deployment pipeline and a runtime key provisioning pipeline serve different purposes:

- **Infrastructure as Code:** defines desired configuration, policies, roles, networking, and foundational resources.
- **Runtime provisioning:** creates key instances or DEKs when workloads, tenants, or tasks require them.
- **Key lifecycle automation:** rotates, disables, revokes, backs up, and destroys on schedule or upon events.

Do not store secrets or private keys in repositories, IaC state files, build logs, or artifacts. IaC state can hold sensitive values if modules return key material or secret outputs; design outputs to contain only key IDs/handles and public metadata.

For production, enforce reviews on key policy changes, separate deploy permissions from destroy permissions, use approval gates for high-risk actions, and store audit events independently of CI runners. Runners must not have permissions to export or destroy all keys simply because they deploy applications.

## 16. Key rotation and linkage to provisioning

Rotation creates a new key version or replaces an old key due to cryptoperiod, key exposure, or algorithm changes. The provisioning pipeline provides the mechanism to create and register the new key; the rotation workflow coordinates the transition and retirement of the old version.

A rotation workflow may:

1. Create a new version per current profile.
2. Verify metadata, policy, permissions, and usability.
3. Update applications or aliases to use the new version for new data.
4. Maintain decryption/verification capability for old data using the old version during transition.
5. Rewrap DEKs or re-encrypt data as needed.
6. Monitor old-version usage rates and confirm no dependencies remain.
7. Disable, revoke, or destroy the old version per key policy.

Do not delete the old version right after the new version becomes ACTIVE if data, signatures, backups, or clients still need it. Rotation and destruction must have proper state tracking, auditing, and approvals.

## 17. Java provisioning orchestration example

The following example illustrates boundaries between the orchestrator, KMS, and metadata registry. These are application-defined abstract APIs, not standard JDK APIs or a specific KMS vendor SDK.

~~~java
import java.util.Objects;

public final class KeyProvisioningService {
    private final PolicyService policyService;
    private final KeyBackend keyBackend;
    private final KeyRegistry registry;
    private final GrantService grantService;
    private final AuditPublisher auditPublisher;

    public KeyProvisioningService(
            PolicyService policyService,
            KeyBackend keyBackend,
            KeyRegistry registry,
            GrantService grantService,
            AuditPublisher auditPublisher) {
        this.policyService = policyService;
        this.keyBackend = keyBackend;
        this.registry = registry;
        this.grantService = grantService;
        this.auditPublisher = auditPublisher;
    }

    public ProvisionedKey provision(ProvisionRequest request)
            throws Exception {
        Objects.requireNonNull(request, "request");
        policyService.validate(request);
        auditPublisher.publishRequested(request);

        KeyHandle handle = keyBackend.create(
                request.idempotencyKey(),
                request.keyProfile());

        boolean registered = false;
        boolean granted = false;
        try {
            KeyMetadata metadata =
                    KeyMetadata.from(request, handle);
            registry.register(metadata);
            registered = true;

            grantService.grant(
                    handle.keyId(),
                    request.principal(),
                    request.allowedOperations());
            granted = true;

            keyBackend.verifyUsable(
                    handle,
                    request.allowedOperations());
            registry.activateWithAuditOutbox(
                    handle.keyId(), request.idempotencyKey());

            return new ProvisionedKey(
                    handle.keyId(), handle.version());
        } catch (Exception failure) {
            if (granted) {
                grantService.revokeBestEffort(handle.keyId(),
                        request.principal());
            }
            if (registered) {
                registry.markProvisioningFailed(handle.keyId());
            }
            keyBackend.disableBestEffort(handle);
            auditPublisher.publishFailed(
                    request, handle, failure.getClass().getSimpleName());
            throw failure;
        }
    }

    public record ProvisionRequest(
            String idempotencyKey,
            String principal,
            String owner,
            String keyProfile,
            String purpose,
            String environment,
            java.util.Set<String> allowedOperations) {
    }

    public record KeyHandle(String keyId, String version) {
    }

    public record KeyMetadata(
            String keyId,
            String version,
            String owner,
            String purpose,
            String environment) {
        static KeyMetadata from(
                ProvisionRequest request, KeyHandle handle) {
            return new KeyMetadata(
                    handle.keyId(),
                    handle.version(),
                    request.owner(),
                    request.purpose(),
                    request.environment());
        }
    }

    public record ProvisionedKey(String keyId, String version) {
    }

    public interface PolicyService {
        void validate(ProvisionRequest request) throws Exception;
    }

    public interface KeyBackend {
        KeyHandle create(String idempotencyKey, String profile)
                throws Exception;
        void verifyUsable(
                KeyHandle handle,
                java.util.Set<String> operations) throws Exception;
        void disableBestEffort(KeyHandle handle);
    }

    public interface KeyRegistry {
        void register(KeyMetadata metadata) throws Exception;
        void activateWithAuditOutbox(
                String keyId, String requestId) throws Exception;
        void markProvisioningFailed(String keyId);
    }

    public interface GrantService {
        void grant(
                String keyId,
                String principal,
                java.util.Set<String> operations) throws Exception;
        void revokeBestEffort(String keyId, String principal);
    }

    public interface AuditPublisher {
        void publishRequested(ProvisionRequest request) throws Exception;
        void publishFailed(
                ProvisionRequest request,
                KeyHandle handle,
                String reason);
    }
}
~~~

The example uses `record` and therefore requires JDK 16 or later. Interfaces such as `KeyBackend`, `KeyRegistry`, and `GrantService` are application-defined abstractions; actual implementations must map them to the KMS/HSM APIs and IAM system in use.

This is a skeleton illustrating each component's responsibility. Production requires adding schema validation, extracting the authenticated principal from the security context, approvals, deriving owner/purpose/environment from trusted sources, durable workflow persistence, idempotency, timeouts, retries, and error handling for each compensating action. The `activateWithAuditOutbox` method represents updating the state to ACTIVE and writing an audit event into a transactional outbox within the same registry transaction; a separate worker forwards the event to the audit sink and retries as needed. Do not use this skeleton as production code as-is.

## 18. Testing the pipeline

Testing does not only confirm that keys get created. It must verify success paths, denial paths, and failure scenarios:

| Test category | Scenario |
|---|---|
| Input validation | Missing owner, purpose, environment, or invalid profile. |
| Authentication | Expired principal, invalid signature, invalid workload identity. |
| Authorization | Caller requests an out-of-scope key profile or operation. |
| Policy | Disallowed algorithm, key size, exportability, or TTL. |
| Approval | Missing approval, expired approval, or approval mismatching request. |
| Backend | KMS throttling, timeout, HSM unavailable, key created but response lost. |
| Registry | Metadata write error, duplicate key ID, or database unavailable. |
| Grant | Grant failure, permission assigned to wrong principal, or broader than requested. |
| Distribution | Disconnection, wrong certificate, unreadable wrapped key. |
| Validation | Key unusable, incompatible algorithm, or denied operation. |
| Retry/idempotency | Same request sent multiple times or two workers processing concurrently. |
| Compensation | Grant revocation or disable fails; workflow must retain needs-handling status. |
| Reconciliation | Orphan key, metadata out of sync with backend, or ownerless grant. |

In testing, use test keys and test data. Never use production private keys or real sensitive data to test the pipeline. Inspect logs and traces as well to guarantee key material is never written out.

## 19. Operational metrics and alerts

Metrics that help evaluate whether the pipeline is stable and secure:

- Provisioning requests by profile, principal, tenant, and environment.
- Success/failure rates by stage.
- Latency from request to ACTIVE, separating approval time and backend time.
- Retry, timeout, throttling, and idempotency conflict rates.
- Number of key resources created but unregistered or unactivated.
- Number of grants existing without a corresponding owner metadata record.
- Requests pending beyond SLA or stuck in a state.
- Policy denial counts and quota-exceeded requests.
- Keys lacking an owner, purpose, or cryptoperiod.
- Delayed or undelivered audit events.

Set alerts when a principal creates an unusual number of keys, a production profile is invoked from an invalid environment, mass provisioning failures occur, grants exceed scope, or orphan key resources appear. Avoid putting secrets or key material into metric labels.

## 20. Common mistakes

**Treating key creation as complete provisioning.** A key lacking metadata, policies, and proper permissions is not yet ready for workloads. Require an ACTIVE state only after validation.

**Letting callers choose arbitrary algorithms and key sizes.** Requests can be abused to create weak or incompatible parameters. Use approved profiles and a policy gate.

**Exporting private keys for easier distribution.** This expands the number of locations holding key material. Prefer key handles and remote sign/decrypt operations inside the KMS/HSM.

**Logging key material or writing it to CI artifacts.** Logs, traces, and build artifacts often have broad read access and long retention. Only log key IDs, request IDs, and necessary metadata.

**Not using idempotency.** Retries after timeouts can create duplicate keys. Attach request IDs and reconcile with the backend before recreating.

**Lacking compensation.** Failures after key creation can leave orphan key resources or grants. Define compensating actions and pending-remediation states.

**Granting administrative permissions to workloads.** Applications only need `sign` or `decrypt`, yet receive `grant`, `export`, and `destroy`. Separate the data plane and control plane.

**Activating before testing.** Keys may be used by the wrong principal or with the wrong algorithm. Validate metadata, policy, and allow/deny operations before ACTIVE.

**Immediately deleting partially created keys.** Destruction may be irreversible or affect other workflows. Verify dependencies and follow the destruction workflow.

**Failing to reconcile the registry with the KMS/HSM.** Stale metadata or orphan keys can persist long-term. Run periodic reconciliation and remediate drift with approval.

## 21. Key provisioning pipeline implementation checklist

- [ ] Requests carry a unique ID, owner, principal, purpose, profile, and environment.
- [ ] Principals are authenticated via workload identity or a trusted mechanism.
- [ ] Policy gate checks algorithm, key size, usage, exportability, and approvals.
- [ ] Keys are generated in KMS/HSM or via an approved CSPRNG/provider.
- [ ] KEK, DEK, signing, TLS, and HMAC keys are distinguished to select the proper provisioning method.
- [ ] Metadata is registered without containing key material.
- [ ] Grants are scoped by principal, key ID, operation, tenant, and environment.
- [ ] Only handles, public keys/certificates, or wrapped keys are distributed where appropriate.
- [ ] Validation runs before transitioning to ACTIVE.
- [ ] Workflow has a state machine, idempotency, retries, and compensation.
- [ ] Reconciliation detects orphan keys, excess grants, and state drift.
- [ ] CI/CD stores no secrets or private keys in source, state, logs, or artifacts.
- [ ] Rotation and destruction are coordinated under separate lifecycle workflows.
- [ ] Audit events and metrics cover every critical step.
- [ ] Backend failures, timeouts, duplicate requests, policy denials, and recovery have been tested.

A key provisioning pipeline brings key allocation into a workflow with clear identity, policy, metadata, usage permissions, verification, and auditing. Automation is only truly safe when the pipeline controls the entire state from request to activation, handles mid-flight failures, and reconciles actual resources against inventory. As a result, keys are created for the right purpose, assigned to the right workloads, and ready for usage, rotation, revocation, and destruction across the key management lifecycle.
