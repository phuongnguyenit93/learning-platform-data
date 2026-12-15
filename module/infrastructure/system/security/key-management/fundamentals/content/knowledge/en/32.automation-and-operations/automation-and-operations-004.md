# Key deployment pipeline

## Learning objectives

After this lesson, you can:

- Explain the role of a key deployment pipeline in the cryptographic key management lifecycle.
- Distinguish deploying a key resource from deploying an application that references a key.
- Model key specifications and desired state as controlled configuration.
- Build the validate, approve, provision, bind permissions, deploy, and verify stages.
- Use workload identity and short-lived credentials for CI/CD instead of static secrets.
- Integrate KMS/HSM, IaC, Kubernetes, and Java runtimes without placing raw keys into artifacts or configurations.
- Design idempotency, retries, rollback, rotation, and drift detection.
- Ensure auditing, separation of duties, testing, and runbooks for production operations.

## 1. What is a key deployment pipeline?

A key deployment pipeline is an automated, controlled workflow for bringing a key resource into a state ready to serve a workload. The workflow can include request validation, approval, key creation or import, policy enforcement, granting workload permissions, deploying key references, and verifying operation.

This pipeline falls within key lifecycle management. It connects the software development lifecycle with the KMS/HSM, IAM, configuration management systems, auditing, and operations. The goal is to produce a consistent, reproducible, and traceable state.

Deploying a key does not mean copying a raw key onto application servers. In many architectures, the pipeline simply creates the key in the KMS/HSM and then provides the application with a key ID, alias, or URI to request permitted operations. The key material stays inside the cryptographic boundary.

## 2. Distinguishing key deployment from application deployment

The two pipelines are related but manage different assets:

| Pipeline | Primary inputs | Outputs |
|---|---|---|
| Key deployment | Key specification, owner, purpose, policy, environment | Key resource, key reference, access policy, audit evidence |
| Application deployment | Source code, build artifact, runtime configuration | Deployed application version and workload identity |

An application can be deployed many times without needing a new key each time. Conversely, a key can be provisioned or rotated independently of application releases. Version key references and configurations so both workflows coordinate without forcing key material to travel alongside build artifacts.

## 3. Desired state and actual state

The pipeline typically starts from a desired state description: which keys must exist, who owns them, which algorithm they use, their purpose, which operations are permitted, and which workloads may use them.

Actual state is the real state in the KMS/HSM and IAM system: whether the key resource exists, which version is active, what its attributes are, whether policies match, and what effective permissions workloads hold.

Automation compares both states and applies necessary changes. If a key already exists with the right configuration, the pipeline should recognize that state rather than creating a second key. If actual state drifts from policy, the pipeline needs to report drift or return the resource to a safe state following an approved process.

Do not blindly auto-remediate every discrepancy. A key still used to decrypt legacy data may not be eligible for destruction simply because a new manifest no longer declares it.

## 4. Components and trust boundaries

A key deployment pipeline may include:

- Requester declaring the requirement and owner.
- Source repository storing reviewed manifests/policies.
- CI runner checking configurations and building artifacts.
- Policy engine validating algorithm, key size, purpose, and environment.
- Approver confirming sensitive actions.
- Provisioning service calling KMS/HSM to create or import keys.
- IAM/policy service granting permissions to workload identities.
- Deployment system delivering key references into runtime configurations.
- Audit/monitoring storing evidence and detecting anomalies.

```mermaid
flowchart TD
    SRC[Reviewed key manifest] --> CI[CI validation]
    CI --> POL[Policy as code]
    POL --> APP{Approval required?}
    APP -->|Yes| APR[Independent approval]
    APP -->|No| PROV[Provisioning service]
    APR --> PROV
    PROV --> KMS[KMS / HSM]
    KMS --> REF[Key ID and metadata]
    REF --> IAM[Bind workload permissions]
    IAM --> DEP[Deploy application reference]
    DEP --> VER[Runtime verification]
    PROV --> AUD[Audit and inventory]
    IAM --> AUD
    VER --> AUD
```

CI runners should not have broad privileges to export arbitrary keys. Provisioning identity, workload identity, policy administrator, and auditor must be separated by duty.

## 5. Key specification and manifest

The manifest describes requirements for creating and operating a key. Commonly needed fields:

| Field | Meaning |
|---|---|
| `keyName` / `keyAlias` | Management-friendly identifier name |
| `environment` | Development, staging, or production |
| `owner` | Accountable team/service |
| `purpose` | Business purpose and cryptographic purpose |
| `keyType` | Symmetric, asymmetric, HMAC, or appropriate type |
| `algorithm` / `keySize` | Required algorithm and strength |
| `allowedUsages` | Encrypt, decrypt, sign, verify, wrap, unwrap, derive |
| `origin` | Generated, imported, or derived |
| `exportable` | Whether export is permitted per policy |
| `rotationPolicy` | Rotation period or conditions |
| `region` / `partition` | Permitted KMS/HSM location |
| `workloadIdentity` | Principal permitted to use the key |
| `retention` | Rules for retention, disabling, and destruction |

The manifest must not contain passwords, PINs, raw key bytes, private key PEMs, seeds, or KMS credentials. Secret inputs for imports must go through a separate protected workflow with wrapping and policy approval.

## 6. Manifest versioning and reviewed changes

Manifests should be stored in source control with change history. Pull requests or change requests must state:

- Reason for needing a new key or modifying an existing key.
- Related owner, workload, tenant, and data domain.
- Changes to algorithm, size, usage, or exportability.
- Impact on existing data and compatibility.
- Rotation, backup, recovery, and retirement plan.
- Approval from security/key owner if required by policy.

Do not let CI infer purpose from a branch name or application name. Purpose and owner must be explicitly reviewed and checked by policy.

## 7. Policy as code and preflight validation

Before calling the KMS/HSM, the pipeline must validate the manifest against security baselines.

Example rules:

- Only allow algorithms and key sizes on the allowlist.
- Production keys must have a valid owner and purpose.
- Signing keys must not be used for data encryption.
- Sensitive keys must be non-exportable if supported by the provider and required by policy.
- Workload identity must belong to the proper environment and tenant.
- Region/partition must be on the approved list.
- Production key creation or import may require independent approval.
- Rotation and retirement policies must be declared.

Policy validation should fail closed when the policy engine is unavailable or applicable rules cannot be determined. Do not use warnings for a violation that production policy requires rejecting.

## 8. Workload identity for CI/CD

The CI runner needs to authenticate to the provisioning service or KMS. Prefer platform-supported workload identity federation/OIDC or short-lived credential mechanisms.

Benefits:

- Avoids storing long-lived cloud access keys in repositories or CI variables.
- Credentials are bound to repository, branch, environment, or runner identity.
- Audience, lifetime, and permissions can be restricted.
- Trust relationships can be revoked without hunting down every copy of a static secret.

The trust policy must strictly constrain issuer, subject, audience, repository/project, and environment. Do not accept any token from an identity provider solely because the token signature is valid.

## 9. Separating provisioning identity and runtime identity

The provisioning identity creates key resources and modifies policies. The runtime identity only has permissions to execute required operations on specific keys.

Example:

| Identity | Typical permissions | Should not have |
|---|---|---|
| CI validation runner | Read manifest, run policy checks | Export keys or decrypt production data |
| Key provisioning service | Create/import, set tags, configure scoped policies | Admin rights across the entire cloud account |
| Application workload | Encrypt/decrypt or sign per use case | Create, export, policy admin, destroy |
| Key administrator | Manage policies and lifecycle upon approval | Arbitrarily use business keys |
| Auditor | Read audits/inventory | Modify keys or delete evidence |

Do not share one service account across CI, runtime, and administration. If CI has key creation privileges, those permissions must be scoped by namespace, environment, and action.

## 10. Provisioning keys in KMS/HSM

The provisioning service invokes the appropriate API or provider to create the key. Steps typically include:

1. Authenticate the provisioning identity.
2. Evaluate policies and approvals.
3. Select the KMS account/project, region, or HSM partition.
4. Invoke create/generate with algorithm, size, purpose, and attributes.
5. Receive the key ID/reference and effective metadata.
6. Verify key state, usage, and extractability against policy.
7. Write inventory and audit events.
8. Only then grant permissions to the workload.

If a non-exportable key is required, generate the key inside the HSM/KMS and keep the raw key inside the boundary. For key imports, follow a dedicated secure import procedure; never place private keys or symmetric keys into command lines, build logs, or manifests.

## 11. Idempotency and avoiding duplicate keys

CI/CD may retry due to timeouts or interrupted runners. If every retry creates a new key, the inventory accumulates orphan keys and workloads might reference the wrong version.

Idempotent design requires:

- A stable logical key identifier per application/environment/purpose.
- Idempotency tokens or request IDs if supported by the KMS API.
- Looking up resources by ID/alias before creation.
- Checking actual metadata before reusing a key.
- Handling pending creation states and ambiguous timeouts.
- Never automatically overwriting or destroying an existing key when specs differ.

An alias is only a reference name; it is not always a unique immutable ID. Store both the resource ID/version returned by the KMS and the correlation ID of the provisioning request.

## 12. Tagging, ownership, and inventory

As soon as a key is created, the pipeline should attach governance metadata:

- Owner/team and service.
- Environment, region, and tenant.
- Purpose and data classification.
- Application/repository reference.
- Change ticket or approval ID.
- Creation pipeline run ID.
- Rotation schedule and lifecycle state.

Tags support inventory, access reviews, cost allocation, and incident response. However, caller-supplied tags are not an authorization boundary. Policies must check tags or attributes from trusted sources and prevent principals from modifying tags to escalate privileges.

## 13. Binding permissions to workloads

After creating the key, the pipeline grants usage permissions to a specific workload identity. Grant permissions by key ID and action—for example, only `Encrypt`/`Decrypt` or only `Sign`.

With envelope encryption, a workload may need `GenerateDataKey` or `Decrypt` on a KEK; it does not necessarily need to export the KEK. For token signing, only the signing service is permitted to call `Sign`, while resource servers only need the public key to `Verify`.

After granting permissions, the pipeline should check effective policy or execute a safe test operation in a sandbox. Do not test permissions by exporting the raw key.

## 14. Separating development, staging, and production environments

Do not share keys across environments merely for configuration convenience. Each environment must have separate key resources, identities, policies, and audit scopes.

- Development uses synthetic data and limited privileges.
- Staging validates pipelines, rotation, and failover with production-like configurations.
- Production uses dedicated keys, stricter approvals, independent audits, and minimal runtime privileges.

Do not promote raw key material from development to production. Promote manifests, policies, and application artifacts; production keys are provisioned under the production pipeline and trust boundary.

## 15. Delivering key references into application deployment

Applications should receive key IDs, aliases, URIs, or logical references via configuration. A reference does not replace authorization; the workload still needs an authorized identity at the KMS/HSM.

Example configuration:

```yaml
crypto:
  provider: cloud-kms
  key-reference: projects/payments-prod/locations/asia/keyRings/data/cryptoKeys/invoice-v3
  purpose: invoice-data-encryption
  expected-algorithm: AES
  data-transformation: AES/GCM/NoPadding
```

The values above are illustrative references. Do not put raw AES keys, HMAC secrets, private keys, or passwords into YAML files, environment variables, images, or deployment artifacts.

The application must verify the key reference belongs to the expected environment and purpose. Do not allow arbitrary requests to swap key IDs to access another tenant's or service's keys.

## 16. CI/CD pipeline stages

A key deployment pipeline can be divided into stages:

1. **Source review:** review manifest, owner, and change request.
2. **Static validation:** check schema, algorithm, key size, usages, and naming.
3. **Policy evaluation:** check security rules and environment constraints.
4. **Approval:** require independent approval for production or sensitive actions.
5. **Provision:** create/import the key in KMS/HSM using an idempotency token.
6. **Verify metadata:** verify key ID, state, algorithm, attributes, and origin.
7. **Bind permissions:** grant permissions to workload identity.
8. **Deploy reference:** release configuration containing the key reference.
9. **Runtime smoke test:** verify the workload invokes the right operation on the right key.
10. **Audit and inventory:** store results, correlation IDs, and desired state.

```mermaid
flowchart TD
    A[Commit manifest] --> B[Schema and static checks]
    B --> C[Policy evaluation]
    C --> D{Policy pass?}
    D -->|No| X[Fail and audit]
    D -->|Yes| E{Approval required?}
    E -->|Yes| F[Independent approval]
    E -->|No| G[Provision key]
    F --> G
    G --> H[Verify effective metadata]
    H --> I[Bind workload IAM]
    I --> J[Deploy key reference]
    J --> K[Runtime smoke test]
    K --> L[Audit, inventory and monitor]
```

Each stage must produce traceable outputs, but key material must never be included in artifacts passed between stages.

## 17. IaC and Terraform state

Infrastructure as Code enables declaring KMS keys, aliases, IAM policies, and tags as code. However, state files can contain sensitive attributes, secrets, or imported key material depending on the resource/provider.

Principles:

- Prefer resources that generate keys inside KMS/HSM rather than passing raw keys into IaC.
- Never place private key PEMs or symmetric key bytes in variables/plans.
- Protect remote state with encryption, access control, versioning, and auditing.
- Restrict who can read state, plan artifacts, and debug outputs.
- Do not enable outputs containing sensitive values solely for inspection convenience.
- Review provider behavior before importing key material or using resources with sensitive attributes.
- Do not treat `sensitive = true` as state encryption; it primarily controls visibility in certain outputs.

Destroy/recreate actions in IaC can break data decryption capability. Before applying a plan, analyze dependencies, retention, backups, and the key's deletion schedule.

## 18. Kubernetes and workload runtime

In Kubernetes, workloads should access KMS/HSM via workload identity, CSI integration, or managed providers/agents. Avoid putting raw keys into container images or ConfigMaps.

If Kubernetes Secrets must be used:

- Enable encryption at rest for `etcd` per cluster configuration.
- Restrict RBAC permissions to read Secrets by namespace/service account.
- Do not treat Base64 encoding as encryption.
- Avoid mounting secrets into containers unnecessarily.
- Restrict environment variables because they can leak through process inspection, crash dumps, or diagnostics.
- Use external secrets/CSI integration when appropriate and control refresh/rotation.

For non-exportable KMS keys, applications should invoke operations via SDK/agent or appropriate provider. Do not copy key bytes out of KMS into Kubernetes Secrets just to avoid identity integration.

## 19. Java runtime: using key references instead of raw keys

Java applications can read key references from configuration and call a KMS client or JCA provider. Exact APIs depend on the vendor; the example below models this boundary:

```java
import java.util.Objects;
import java.util.Arrays;
import java.security.GeneralSecurityException;
import javax.crypto.Cipher;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;

record CryptoConfig(String environment, String keyReference,
                    String purpose, String expectedAlgorithm) {}

interface KeyManagementClient {
    KeyMetadata describe(String keyReference);
    byte[] unwrapDataKey(String keyReference, byte[] wrappedDataKey,
                         byte[] encryptionContext);
}

record KeyMetadata(String keyId, String algorithm,
                   String state, String purpose, String environment) {}

final class InvoiceCryptoService {
    private final KeyManagementClient kms;
    private final CryptoConfig config;

    InvoiceCryptoService(KeyManagementClient kms, CryptoConfig config) {
        this.kms = Objects.requireNonNull(kms);
        this.config = Objects.requireNonNull(config);
    }

    void verifyConfiguration() {
        KeyMetadata metadata = kms.describe(config.keyReference());
        if (!"ENABLED".equals(metadata.state())
                || !config.expectedAlgorithm().equals(metadata.algorithm())
                || !config.purpose().equals(metadata.purpose())
                || !config.environment().equals(metadata.environment())) {
            throw new IllegalStateException("Configured key does not match policy");
        }
    }

    byte[] decryptInvoice(byte[] wrappedDataKey, byte[] nonce,
                          byte[] ciphertextAndTag,
                          byte[] kmsEncryptionContext, byte[] gcmAad)
            throws GeneralSecurityException {
        byte[] dekBytes = Objects.requireNonNull(kms.unwrapDataKey(
                config.keyReference(), wrappedDataKey, kmsEncryptionContext));
        try {
            Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(Cipher.DECRYPT_MODE,
                    new SecretKeySpec(dekBytes, "AES"),
                    new GCMParameterSpec(128, nonce));
            cipher.updateAAD(gcmAad);
            return cipher.doFinal(ciphertextAndTag);
        } finally {
            Arrays.fill(dekBytes, (byte) 0);
        }
    }
}
```

This is an illustrative interface, not a specific SDK. The KMS unwraps the DEK; the application uses the DEK in memory to decrypt the AES-GCM payload. Workload identity and KMS policy must enforce unwrap permissions server-side; checking metadata in Java does not replace authorization. In production, verify environment/tenant, bound input sizes, and handle exceptions, timeouts, retries, and auditing. `SecretKeySpec`/providers may hold copies of the key in memory; zeroing `dekBytes` is only best effort and does not guarantee full JVM zeroization. The raw KEK remains inside the KMS/HSM.

## 20. Runtime startup and health checks

At application startup, check:

- The key reference is configured and parses correctly.
- The KMS/HSM endpoint or provider is reachable.
- The workload identity holds the minimum required permissions.
- The key is enabled and algorithm/purpose match policy.
- Key version or alias resolution matches the deployment manifest.
- Auditing/monitoring can record operations.

Health checks should not decrypt real data or log plaintext. Use metadata checks or canary operations on separately managed test data. Distinguish liveness from readiness: a temporary KMS outage may make a workload unready to serve requests, without necessarily requiring continuous restarts.

## 21. Rollout when changing key versions

Rotation requires coordinating writers and readers. A common model is single writer, dual reader:

- Writers start using the new key version.
- Readers continue accepting both the new and old versions during migration.
- New data is encrypted with the new key.
- Old data is read/rewrapped as scheduled.
- Retire the old key only after dependencies, backups, and retention are handled.

For signing keys, publish the new public key to verifiers before the issuer starts signing with the new private key. Keep the old public key in JWKS until old tokens expire or until emergency revocation requires immediate rejection.

Do not switch all workloads to the new key simultaneously without verifying readability of old data and compatibility across application versions.

## 22. Automating rotation

A rotation pipeline can run on a schedule or upon an event:

1. Check rotation policy and dependencies.
2. Create a new key version using the provisioning identity.
3. Verify algorithm, attributes, and policy.
4. Update the key alias/reference or key version binding.
5. Deploy the new configuration following a rollout strategy.
6. Monitor decrypt/verify errors and old-key usage.
7. Rewrap/re-encrypt if needed.
8. Retire the old key after dependencies and retention end.
9. Record audit logs, inventory, and rotation report.

Do not automatically destroy the old key solely because a new key was created. Retention and data recoverability must be explicit conditions in the pipeline.

## 23. Rollback and partial failures

The pipeline may halt after creating a key but before granting permissions or deploying the application. Define stage states and compensating actions.

| Failure point | Handling approach |
|---|---|
| Manifest validation | Stop before calling KMS/HSM |
| Approval rejected | Do not provision; log audit decision |
| Create timeout, ambiguous result | Query by idempotency/request ID before retrying |
| Key created, IAM binding failed | Keep key inactive for workloads; retry or quarantine |
| IAM succeeded, app deploy failed | Do not delete key immediately; maintain safe state and reconcile |
| Smoke test failed | Halt rollout, investigate identity/reference/provider |
| Rotation rollout failed | Maintain reader compatibility; switch writer per runbook, do not destroy old key |

Application rollback is not equivalent to key-version rollback. Reverting the key can render newly written data unreadable. Often you must roll forward or keep dual-read active until the data is safely processed.

## 24. Drift detection and reconciliation

Drift occurs when actual state diverges from desired state or baseline policy. Examples:

- Key usage or exportability was changed outside the pipeline.
- A new workload was granted decrypt permission.
- An alias points to a different key version.
- A production key appears in a disallowed region.
- Rotation was missed or an old key remains in use past its deadline.
- Key inventory lacks an owner/purpose or audit reference.
- IaC state and actual KMS state mismatch.

Reconciliation should compare manifests, KMS/HSM inventory, effective IAM policies, application configurations, and audit events. Classify drift as informational, remediation requiring approval, or critical violation. Do not automatically delete keys with unidentified dependencies.

## 25. Pipeline auditing and provenance

Each pipeline run requires a correlation ID linking stages. Audits should record:

- Commit, manifest version, and artifact digest.
- Pipeline run ID, runner/workload identity, and environment.
- Policy version and approval reference.
- Key ID/version, provider, region/partition, and effective attributes.
- Created or modified IAM bindings.
- Deployed application version and released key reference.
- Smoke test results, exceptions, and remediation.
- Rotation, disable, rollback, retire, or destroy decisions.

Do not log raw keys, private keys, plaintext DEKs, passwords, or authentication tokens in pipeline logs. Log masking is an extra safeguard; the safest approach is never passing secrets into command lines or outputs in the first place.

## 26. Monitoring and alerting

Pipeline monitoring must observe both key state and automation state:

- Increased creation/import failures or timeouts.
- Pipeline creating too many keys or creating outside change windows.
- Policy denials or bypassed approvals.
- Newly created keys having weaker attributes than baseline.
- Workload bindings expanding unexpectedly.
- Delayed rotations, un-updated aliases, or continued usage of old keys.
- KMS/HSM quotas, latency, availability, and throttling.
- Missing, duplicate, or delayed audit events.
- Drift between manifest, IAM, inventory, and runtime configuration.

Alerts should include key ID, pipeline run ID, principal, policy rule, and correlation ID. Never include key material in alert payloads. Set severity by impact and attach a concrete runbook for each type.

## 27. Testing the pipeline

Before production, test at least:

| Test category | Contents |
|---|---|
| Manifest validation | Missing owner/purpose, non-allowlisted algorithm, wrong key size |
| Authorization | CI identity, approver, and workload hold only required permissions |
| Idempotency | Retries after timeouts do not create duplicate keys |
| Provisioning | KMS/HSM creates the expected type, attributes, and region |
| Policy binding | Workload A cannot access Workload/Tenant B's key |
| Deployment | App receives the expected key reference and environment |
| Rotation | Dual-read, new-write, old-key retirement |
| Failure injection | KMS outage, IAM failure, audit sink failure, runner interruption |
| Recovery | Backups/restores and key dependencies are preserved |
| Audit | Complete correlation, no secret logging |
| Drift | Detects policy/key/IAM changes made outside the pipeline |

Use a KMS/HSM sandbox or test partition whenever possible. Never run destructive tests against production keys. Tests must verify both negative paths and recovery from partial failures.

## 28. Operations runbook

Runbooks should describe actions and accountable owners:

- Provision a new key and verify metadata.
- Grant or revoke workload permissions.
- Handle key creation timeouts and requests with unknown outcomes.
- Rotate keys and verify reader compatibility.
- Revoke/disable keys upon suspected compromise.
- Recover KMS/HSM connections or providers.
- Handle quota/throttling and audit pipeline outages.
- Reconcile key inventory and policy drift.
- Back up/restore, retire, and destroy upon approval.

Each runbook must specify stop conditions, rollback/roll-forward steps, dependencies, audit evidence, and escalation paths. Never instruct operators to copy raw keys into tickets or chat to remediate issues.

## 29. Case study: deploying an encryption key for an invoice service

An invoice service needs an AES key to encrypt data per tenant. The team declares a manifest with owner, purpose, environment, algorithm, usage, and rotation policy. The pull request is checked by the policy engine; production requires an independent security approver.

The provisioning service uses a short-lived workload identity to create a KEK in the KMS. The KMS returns a key reference and metadata; the pipeline verifies the key is enabled, uses the right algorithm, is non-exportable, and has appropriate policies. The invoice service's workload identity is granted wrap/unwrap or decrypt permissions constrained by an encryption context containing tenant and purpose.

The pipeline deploys configuration containing only the key reference. The Java service calls the KMS via SDK without receiving the raw KEK. Smoke tests run on test data, and audits link the request ID to the pipeline run and KMS events. Upon rotation, a new key version is provisioned first, the workload switches to the new version, and readers retain the ability to process old ciphertexts until rewrapping completes. The old key is retired only after inventory and dependency scans confirm no remaining data requires it.

## 30. Anti-patterns to avoid

1. **Putting raw keys into repositories or CI variables.** Creates hard-to-control copies and risks exposure via logs/artifacts.
2. **Using long-lived cloud credentials in runners.** Credentials outlive the pipeline and are hard to revoke thoroughly.
3. **One identity performing both provisioning and runtime.** Creation/admin privileges leak into the workload.
4. **Creating a new key on every retry.** Produces orphan keys and mismatched bindings.
5. **Sharing keys between dev and production.** Expands blast radius and weakens isolation.
6. **Putting private keys into IaC state.** State becomes a storage location for key material.
7. **Treating Base64 Kubernetes Secrets as encryption.** Encoding does not protect confidentiality.
8. **Granting wildcard KMS permissions.** Workloads can access keys outside their purpose.
9. **Rolling back by immediately deleting the new key.** Can lose newly written data or break recovery.
10. **Destroying the old key right after rotation.** Backups or historical ciphertexts may become undecryptable.
11. **Not verifying effective metadata.** The actual key may differ from the manifest.
12. **Lacking reconciliation.** Drift and orphan keys persist undetected.
13. **Logging full API responses.** Can accidentally record plaintext DEKs or credentials.
14. **Running smoke tests on production data.** Tests can cause side effects or expose data.

## 31. Implementation checklist

- [ ] Manifest specifies owner, purpose, environment, algorithm, usage, and lifecycle policy.
- [ ] Manifest is versioned and reviewed via change control.
- [ ] Policy as code validates algorithm, key size, exportability, and region.
- [ ] CI uses workload identity/short-lived credentials.
- [ ] Provisioning identity is separated from runtime identity and administrators.
- [ ] Production actions have risk/policy-based approvals.
- [ ] KMS/HSM creates keys inside the proper boundary; no raw keys in artifacts.
- [ ] Pipeline is idempotent and handles ambiguous timeout outcomes.
- [ ] Key ID/version and effective metadata are stored in inventory.
- [ ] IAM bindings are restricted by workload, key, action, tenant, and purpose.
- [ ] Dev/staging/prod environments have isolated keys and identities.
- [ ] Application configs contain only key references.
- [ ] IaC state, CI logs, plan artifacts, and Kubernetes Secrets are protected.
- [ ] Runtime startup checks key state, algorithm, and purpose.
- [ ] Rotation supports overlap, dual-read, and old-key retention.
- [ ] Rollback/partial failures have runbooks and avoid blind key destruction.
- [ ] Drift detection reconciles manifest, IAM, KMS/HSM, and runtime.
- [ ] Audits capture pipeline run ID, commit, approval, key reference, and policy version.
- [ ] Alerts exist for unusual creations, permission drift, delayed rotation, and audit gaps.
- [ ] Idempotency, negative policies, outages, recovery, and secret leakage are tested.

## 32. Self-check questions

**1. What is a key deployment pipeline?**

It is an automated, controlled workflow to validate, provision, grant permissions, deploy references, and verify a key resource.

**2. How does key deployment differ from application deployment?**

Key deployment manages key resources and policies; application deployment releases the application along with key references.

**3. What are desired state and actual state?**

Desired state is the approved configuration; actual state is the real status in KMS/HSM, IAM, and runtime.

**4. Why shouldn't manifests contain raw keys?**

Manifests pass through source control, CI, and artifacts; putting keys there creates multiple copies and increases exposure risk.

**5. Why should CI use workload identity?**

Short-lived credentials reduce reliance on static secrets and can be bound to repositories, runners, or environments.

**6. How does provisioning identity differ from runtime identity?**

Provisioning identity creates/configures keys; runtime identity only executes granted operations on specific keys.

**7. How does idempotency help when the pipeline retries?**

It prevents retries from creating duplicate keys and helps determine the outcome of timed-out requests.

**8. Why must effective metadata be verified?**

To confirm the provider actually created the key with the policy-compliant algorithm, usage, origin, and attributes.

**9. Is an alias an immutable key ID?**

Not necessarily. You must store the resource ID/version returned by the KMS/HSM.

**10. Why separate keys between dev and production?**

To isolate permissions, data, audits, and blast radius across environments.

**11. What should application config contain?**

Key ID, alias, or URI along with purpose; raw key material must remain inside the protection boundary.

**12. Does `sensitive = true` encrypt Terraform state?**

No. It primarily controls display visibility; the state backend still requires encryption and access controls.

**13. Do Base64 Kubernetes Secrets protect confidentiality?**

No. Base64 is only encoding; encryption at rest and proper RBAC are needed.

**14. When should workload permissions be granted?**

After the key is provisioned and metadata is verified; permissions must be scoped by key/action/purpose.

**15. What principles should rotation follow?**

Create a new version, verify it, switch writers, keep dual-read for old data, and retire once no dependencies remain.

**16. Should rollback delete the new key?**

Not automatically. The new key may already protect data; assess dependencies and follow roll-forward/rollback per runbook.

**17. What does drift detection compare?**

Manifests, KMS/HSM inventory, IAM policies, application configurations, and audit evidence.

**18. Why do audits need the pipeline run ID?**

To connect key creation, IAM bindings, application deployment, and approvals into one traceable chain.

**19. What should smoke tests avoid?**

Never use sensitive production data or log plaintext/keys; use canary data and controlled operations.

**20. When can an old key be destroyed?**

When dependencies, ciphertexts, backups, retention, and recovery have been handled, with proper approval and auditing.

## 33. Conclusion

A key deployment pipeline turns key management requirements into a reviewable, executable, verifiable, and traceable workflow. A good pipeline validates manifests and policies before provisioning, uses short-lived workload identities, creates keys inside the KMS/HSM, grants least-privilege permissions, deploys key references instead of raw keys, and verifies runtime state.

Automation must handle idempotency, partial failures, rotation, rollback, and drift without breaking encrypted data dependencies. IaC state, CI logs, Kubernetes configurations, and application runtimes all lie within the protection scope. When audits, inventory, monitoring, and runbooks are linked to the pipeline run ID, organizations can operate keys consistently across releases and environments while preserving the protection boundary of key material.
