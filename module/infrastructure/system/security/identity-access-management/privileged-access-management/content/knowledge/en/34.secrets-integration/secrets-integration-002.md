# PAM vault with KMS

## 1. Objectives and scope

In a Privileged Access Management (PAM) system, the vault holds secrets that can open paths to administrative accounts, databases, and critical infrastructure. When the vault uses a Key Management Service (KMS), the question to solve is: **who is permitted to use the keys protecting the vault, under what circumstances, and how can the service be recovered while preserving privileged access controls?**

This lesson belongs to the **Secrets integration** chapter and focuses on the relationship between a PAM vault and a key management service. After this lesson, learners can:

- Distinguish target account credentials, data encryption keys, and key encryption keys.
- Explain the envelope encryption model and the limits of KMS-based protection.
- Separate vault administration permissions, key usage permissions, and KMS administration permissions.
- Design a vault startup path that does not depend on the very secrets locked inside.
- Plan key rotation, recovery, and audit evidence collection.

The AWS KMS and HashiCorp Vault examples illustrate one concrete implementation. HashiCorp Vault can provide the secret management component in a PAM architecture, but its auto-unseal configuration does not by itself deliver all PAM capabilities such as JIT approval, JEA command restriction, or administrative session recording.

## 2. Three commonly confused asset types

Suppose PAM manages the `db-maintenance` account used for database maintenance. There are at least three distinct asset layers:

| Asset | Example | Purpose | Consequence of exposure or loss |
| --- | --- | --- | --- |
| Target account credential | Password of `db-maintenance` | Log in to the target system | Can be used outside PAM if the target system still accepts it |
| Data Encryption Key, abbreviated DEK | Key used to encrypt records in the vault | Protect vault data | Data within the key's scope can be decrypted given the corresponding ciphertext |
| Key Encryption Key, abbreviated KEK | KMS key used to protect DEKs or a higher-level vault key | Protect other keys | Loss of key usability can prevent the vault from opening required data |

A product may have more internal key tiers than shown above. Do not infer that every PAM vault uses one DEK per secret, or that every secret read calls KMS. You must inspect the key hierarchy of the specific product and deployment mode.

This distinction leads to three independent operations:

1. **Rotate credential:** change the password, API token, or SSH key accepted by the target system.
2. **Rotate DEK:** change the data encryption key according to the vault's mechanism.
3. **Rotate or replace KEK:** change key material in KMS or migrate to another key resource.

For example, changing the KEK does not change the password of `db-maintenance`. If the password was stolen, you must change the credential on the target system and handle active sessions or tokens.

## 3. What are the vault and KMS responsible for?

### 3.1. Role of the PAM vault

In this lesson's architecture, the PAM vault is responsible for data and privileged access workflows:

- Storing, classifying, and assigning owners to secrets.
- Authenticating users, workloads, or broker components.
- Checking permissions to read, use, provision, or update secrets.
- Linking requests to tickets, purposes, time windows, and approvals.
- Coordinating with connectors to rotate credentials on target systems.
- Providing evidence of access requests and processing outcomes.

Depending on the product, some functions reside in the control plane or session broker rather than the vault process. Document accurately where controls are enforced to avoid testing only the UI while overlooking direct APIs.

### 3.2. Role of KMS

KMS provides key resources and authorized cryptographic operations. With an appropriate architecture, the vault does not need to store the KEK in plaintext inside the same database holding secrets.

For example, AWS KMS supports customer managed keys so customers control key policies and key lifecycles. Choosing a key type should be based on administrative control, audit requirements, and integration capabilities, rather than merely looking at the label "KMS". [Source: AWS KMS keys](https://docs.aws.amazon.com/kms/latest/developerguide/concepts.html).

KMS does not replace PAM business policy. KMS may see that a runtime role requests decryption, but it does not necessarily know which end user was approved to maintain which server. PAM must retain that information and link it to credential usage behavior.

### 3.3. Protection boundaries

A stolen copy of the vault database is a different scenario from a compromised running vault process. KMS can add a barrier against decrypting a copied dataset, whereas a running process may already hold keys or secrets in memory.

Therefore, an integration evaluation must examine simultaneously:

- Protection of data at rest and backups.
- Protection of the runtime identity authorized to use KMS.
- Least privilege on the host, container, and tools inspecting the vault process.
- Control over API paths, brokers, and connectors delivering secrets to target systems.

## 4. Envelope encryption: encrypting data with protected keys

A common conceptual model is:

```text
C_data = Encrypt(DEK, secret, authenticated_metadata)
C_key  = Wrap(KEK_in_KMS, DEK)

Vault stores: C_data + C_key + metadata required for decryption
Vault does not store: plaintext DEK as an ordinary record attribute
```

When using AWS KMS `GenerateDataKey`, the caller can receive a plaintext DEK and an encrypted DEK wrapped by the KMS key. The application uses the plaintext copy to encrypt data and then removes it from memory within the capabilities of the runtime environment; the encrypted copy is stored alongside the data. [Source: GenerateDataKey](https://docs.aws.amazon.com/kms/latest/APIReference/API_GenerateDataKey.html).

```mermaid
sequenceDiagram
    participant P as PAM policy / broker
    participant V as Vault runtime
    participant S as Encrypted storage
    participant K as KMS
    P->>V: Authenticated and authorized request
    V->>S: Read ciphertext and wrapped key
    S-->>V: Encrypted data and metadata
    V->>K: Request unwrap under runtime identity
    K-->>V: Unwrapped key if permitted
    V->>V: Decrypt within required processing scope
    V-->>P: Result per PAM policy
```

The diagram illustrates a processing pattern to clarify responsibilities. In real deployments, a vault may unwrap a higher-tier key at startup, use an internal keyring, or cache keys. Do not use this diagram to conclude the exact number of KMS calls per checkout.

### 4.1. What must accompany ciphertext

The design team must clearly specify what metadata is mandatory to read data back:

- Key identifier or key version in the product's format.
- Envelope format and supported algorithm.
- Nonce, authentication tag, and additional authenticated data if required by the encryption mechanism.
- Tenant, environment, or record scope information used by the design to bind data.

Metadata is not necessarily secret, yet its integrity must still be managed. Losing metadata can render a byte-intact backup undecryptable.

Do not invent a custom cryptographic protocol for PAM based solely on illustrative formulas. In deployment, use mechanisms supported by the product and document backup, restore, and format upgrade procedures.

## 5. Distinguishing two ways to integrate with KMS

### 5.1. KMS protects the key used to unseal the vault

In this approach, KMS helps unwrap the key tier needed for the vault to operate. Once unsealed, the vault may serve various operations using keys already in memory, depending on the product.

For example, HashiCorp Vault supports AWS KMS auto-unseal. The `seal "awskms"` stanza configures the seal mechanism; permissions listed by the connector documentation include `kms:Encrypt`, `kms:Decrypt`, and `kms:DescribeKey`. Vault Enterprise's seal wrapping mechanism also carries operational KMS dependencies. [Source: AWS KMS seal configuration](https://developer.hashicorp.com/vault/docs/configuration/seal/awskms).

What must be measured during testing is the impact of losing KMS across each state: running nodes, newly starting nodes, nodes transitioning roles, and clusters restoring from snapshots. These states can yield different outcomes.

### 5.2. KMS participates in runtime data or key processing

Some integrations use KMS to wrap or unwrap keys per record, data group, or operation. KMS latency, quotas, and errors can then appear directly on the request processing path.

When evaluating a PAM vault, obtain concrete answers to these questions:

| Question | Why you must know |
| --- | --- |
| Which key object does KMS protect? | Determines the scope of data dependent on the key |
| When does the vault call KMS? | Estimates load and outage impact |
| Is there caching, and for how long? | Evaluates latency and how quickly revoked access takes effect |
| Where is key metadata stored? | Ensures restores do not lack required information |
| Is changing the KMS key supported? | Builds a key replacement and rollback plan |
| Which keys do older backups require? | Avoids deleting keys still needed for recovery |

Do not infer answers from a UI option labeled "customer key" or "auto-unseal."

## 6. Designing identity to avoid circular dependencies

A common design mistake:

```text
Vault needs credentials to call KMS
        ↓
That credential is stored only inside the sealed vault
        ↓
No way to open the vault to retrieve the credential
```

The startup path should rely on a platform-provided identity controlled independently of the locked data. In an AWS model, this can be a role attached to the workload or host, provided the connector and deployment environment support the corresponding credential retrieval mechanism.

Recommended design for a hypothetical system:

1. The vault's runtime identity has only the required cryptographic permissions on the key for the exact environment.
2. Trust policies restrict which sources can assume that identity.
3. Operators must go through a JIT process to change runtime configuration or deploy new code to the vault.
4. The identity issuance path continues functioning while the vault is sealed.
5. Role assumption or identity issuance is logged and has an owner.

Short credential lifetimes alone do not fix an overly broad trust policy. If an out-of-scope workload can assume the same role, it can keep obtaining fresh sessions.

### 6.1. Do not let CI/CD become a backdoor into the vault

Deployment pipelines typically have permissions to replace the vault's image, configuration, or service account. Even if the pipeline lacks `kms:Decrypt`, permission to deploy code running under the runtime role can become indirect permission to use the key.

Therefore, the threat model must treat the following permissions as vault-related privileges:

- Modifying images or binaries running on vault nodes.
- Attaching, changing, or spoofing the runtime identity.
- Altering the role's trust policy.
- Reading memory, generating core dumps, or attaching a debugger to the process.
- Modifying audit configuration or redirecting log destinations.

This is why KMS authorization must be paired with infrastructure governance and deployment pipeline controls.

## 7. Least privilege and separation of duties

### 7.1. Recommended responsibility matrix

| Role | Permissions needed in design | Permissions to separate or tightly control |
| --- | --- | --- |
| Vault runtime | Use only the assigned key for the chosen integration mechanism | Modify key policy, delete keys, grant arbitrary key usage |
| PAM admin | Manage PAM policies and workflows within scope | Self-grant KMS permissions or directly edit runtime role |
| Key admin | Manage key lifecycle per approved change | Use keys to decrypt business data outside procedure |
| Platform admin | Maintain nodes, network, and workload identity | Arbitrary memory access or modifying vault code |
| Auditor | Read metadata, change history, and authorized logs | Read plaintext secrets or perform decryption operations |

The matrix is a design target, not a guarantee automatically achieved merely by creating multiple roles. For example, someone allowed to edit a key policy can grant themselves key usage permissions if no other control layer exists. You must inspect effective permissions, self-escalation paths, and indirect paths through identity administration.

### 7.2. Example identity policy for an auto-unseal connector

The following JSON illustrates runtime role permissions for the AWS KMS connector mentioned above. Account, region, and key ARN are example values; replace them with approved lab resources.

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "UseOnlyTheAssignedVaultSealKey",
      "Effect": "Allow",
      "Action": [
        "kms:Encrypt",
        "kms:Decrypt",
        "kms:DescribeKey"
      ],
      "Resource": "arn:aws:kms:ap-southeast-1:111122223333:key/12345678-1234-1234-1234-123456789012"
    }
  ]
}
```

This is an identity policy, not the entire authorization configuration. AWS KMS uses key policies as the primary control mechanism; whether an IAM policy grants access also depends on the key policy and applicable conditions. Explicit denies and organizational control layers must also be evaluated when assessing effective permissions. [Source: Key policies in AWS KMS](https://docs.aws.amazon.com/kms/latest/developerguide/key-policies.html).

Do not add `kms:*` "to get it working first." If an operation is denied, identify the API action, principal, key ARN, and policy layer causing the failure. Nor does this auto-unseal connector need `GenerateDataKey` merely because this lesson explained envelope encryption.

### 7.3. Context constraints when supported by integration

An AWS KMS encryption context is a set of non-secret key-value pairs bound to ciphertext; decryption requires the exact same context. The context can appear in CloudTrail, so do not put passwords, tokens, or sensitive data into it. [Source: Encryption context](https://docs.aws.amazon.com/kms/latest/developerguide/encrypt_context.html).

Conceptual context example for a supporting connector:

```json
{
  "application": "pam-vault",
  "environment": "training",
  "security-domain": "privileged-access"
}
```

Context does not replace authentication: a caller can send the string `environment=training` itself if policy and design do not constrain the caller properly. Nor should you blindly add encryption context conditions to a policy for a connector not verified to send that context; the result may render the vault unable to unseal.

## 8. Example HashiCorp Vault configuration with AWS KMS

This configuration snippet covers **only the seal stanza** in a lab, not a complete configuration to deploy a vault cluster:

```hcl
seal "awskms" {
  region     = "ap-southeast-1"
  kms_key_id = "arn:aws:kms:ap-southeast-1:111122223333:key/12345678-1234-1234-1234-123456789012"
}
```

The configuration does not embed static access keys. In the lab scenario, the process obtains runtime role credentials through the platform mechanism and credential provider supported by the connector. `seal` parameters must be checked against the installed product version. [Source: awskms seal parameters and authentication](https://developer.hashicorp.com/vault/docs/configuration/seal/awskms).

Components still required in a full deployment include storage, TLS listeners, cluster configuration, networking, auditing, monitoring, and initialization procedures. Auto-unseal does not replace those components.

### 8.1. Verifying identity and metadata before starting the vault

The commands below illustrate metadata inspection only. Run them under the exact lab environment identity; no secrets need to be created or displayed to perform this step.

```bash
aws sts get-caller-identity

aws kms describe-key \
  --region ap-southeast-1 \
  --key-id arn:aws:kms:ap-southeast-1:111122223333:key/12345678-1234-1234-1234-123456789012 \
  --query 'KeyMetadata.{Arn:Arn,State:KeyState,Usage:KeyUsage,Spec:KeySpec}'
```

Verify that:

- The actual principal matches the intended runtime identity, not an administrator account logged in on a personal workstation.
- Account and region match the configured key.
- Key type, state, and usage match the connector.
- DNS, TLS, and endpoint policies permit required connectivity.

`DescribeKey` succeeding proves permissions and connectivity only for that operation. It does not prove `Decrypt` or the full unseal flow will succeed. Functional testing must use product-supported flows and lab data.

### 8.2. When the vault already contains data

Adding or changing a `seal` stanza on an existing cluster can constitute a seal migration, requiring a corresponding migration procedure. Do not treat it as an ordinary configuration edit followed by restarting the whole cluster.

The change record should include product version, current seal mechanism, target mechanism, pre-change backup, permissions on old and new keys, operation order, stop conditions, and recovery procedures. If no supported procedure exists for the specific case, do not apply that change to real data.

## 9. Rotating keys without losing data

### 9.1. Distinguishing operations

| Operation | Primary change | Do not automatically infer |
| --- | --- | --- |
| Rotate key material of a KMS key | New cryptographic material under the existing key resource | All old ciphertext has been rewritten |
| Migrate to another KMS key | The protecting key resource changes | Old data and backups no longer need the previous key |
| Rewrap | Key wrapping layer is changed per supported mechanism | Plaintext secrets changed or DEKs changed |
| Rotate DEK | Data encryption key is changed | All historical data was immediately re-encrypted |
| Rotate credential | Target account credential is changed | Issued login sessions or tokens have been terminated |

With AWS KMS, rotating key material does not automatically rotate data keys and does not automatically re-encrypt data. KMS continues selecting the appropriate material to decrypt old ciphertext belonging to that key resource. [Source: Rotate AWS KMS keys](https://docs.aws.amazon.com/kms/latest/developerguide/rotate-keys.html).

### 9.2. Recommended procedure to migrate to a new key

This example is a planning framework and does not replace product migration procedures:

1. **Inventory dependencies:** identify active data, snapshots, DR replicas, and configurations still referencing the old key.
2. **Prepare the new key:** clear owner; runtime has required permissions; lifecycle management goes through change control.
3. **Test recovery in lab:** use dummy data to test both pre- and post-migration states.
4. **Set stop conditions:** unwrap error rate, failure reading old secrets, failure writing new secrets, or nodes failing to join the cluster.
5. **Execute per product documentation:** do not manually edit key IDs in storage or modify ciphertext with custom tools.
6. **Verify scope:** old data readable, new data writable and readable, test node starts up, and backups across required retention points restore properly.
7. **Retain usability of the old key:** until there is evidence all dependencies requiring maintenance have been handled.
8. **Close change:** record results, executor, approvals, and remaining exceptions.

AWS KMS provides the `ReEncrypt` API for KMS-compatible ciphertext; this API is not a generic tool to rewrite arbitrary vault storage formats. Use it only in flows supported by the connector or vendor. [Source: ReEncrypt](https://docs.aws.amazon.com/kms/latest/APIReference/API_ReEncrypt.html).

### 9.3. Why changing an alias is not enough

An alias is a reference name, not evidence that all old data has migrated to a new key. A system may use the alias for new writes while still needing the old key to read prior data.

Therefore, completion criteria must be based on the ability to read and restore data within the required scope. Merely taking a screenshot showing the alias pointing to the new key does not satisfy that criterion.

## 10. Availability and disaster recovery

### 10.1. Multiple vault nodes do not eliminate KMS dependency

Three vault nodes sharing a single identity path, a single endpoint, or a disabled key can still suffer a common-mode failure. Availability assessments must cover the dependency chain:

```text
Vault node
  → Workload identity issuance
  → DNS / network / TLS / endpoint policy
  → KMS and permission to use the right key
  → Storage / key metadata
  → Ability to unseal and serve vault requests
```

Testing should separate scenarios: losing one node, losing the path to KMS, runtime identity expiration, misconfigured policy changes, and restoring in a DR environment. Do not use "cluster still passes health checks" to infer all functions remain operational.

### 10.2. Backups require both data and key usability

A realistic recovery package must identify:

- Snapshots or backups of the exact point in time and exact cluster.
- Configuration and metadata needed to identify keys.
- Identity issuable at the recovery site.
- Permissions to use the keys that backups still depend on.
- Connectivity to the key service, storage, and related dependencies.
- Recovery procedure, owners, and authorized approvers.

With HashiCorp Vault auto-unseal, recovery key shares do not replace the decryption capability of the seal mechanism. If the required KMS key is permanently lost, holding recovery shares and snapshots is still insufficient to restore the cluster under that mechanism. [Source: Seal/Unseal and recovery keys](https://developer.hashicorp.com/vault/docs/concepts/seal).

Given this limitation, the recommended design separates backup storage, key administration, and key deletion permissions, coupled with verified recovery drills. Do not promise DR capability merely because data has been replicated to another region.

### 10.3. Do not use key deletion as a routine revocation action

AWS KMS allows scheduling deletion of a customer managed key with a waiting period. A key pending deletion cannot be used for cryptographic operations; once deleted, loss of the key can render dependent data unrecoverable. [Source: Delete an AWS KMS key](https://docs.aws.amazon.com/kms/latest/developerguide/deleting-keys.html).

In PAM, revoking a user should start with identities, policies, sessions, and credentials within the incident scope. Affecting the key protecting the entire vault is a different decision, requiring understanding of disruption scope and backup dependencies.

## 11. Troubleshooting by control layer

| Symptom | Direction to inspect | What to avoid |
| --- | --- | --- |
| New node fails to auto-unseal | Principal, key ARN, key state, KMS permissions, and network path | Restarting all remaining healthy nodes |
| `AccessDenied` calling KMS | Effective identity, key policy, IAM policy, denies, and related grants | Opening `kms:*` across all keys |
| Timeouts or throttling | Endpoint, DNS, call load, retries, and applied limits | Unbounded retries causing cascading load |
| Only old data unreadable | Old keys, metadata, and migration results | Deleting old keys just because the alias changed |
| Checked-out credential still works after revoking vault access | Credential state, sessions, and policies on the target system | Assuming blocking KMS revokes already-issued secrets |
| Storage restored but vault fails to unseal | Seal dependencies, DR identity, metadata, and keys required by backup | Arbitrarily initializing a new cluster to replace recovered data |

### 11.1. Example incident: abused runtime role

Suppose an investigation discovers a workload outside the vault can assume the runtime role. Recommended response scope includes:

1. Identify the abused trust path and prevent further unauthorized identity assumption.
2. Collect role usage logs, policy changes, and KMS operations during the suspected window.
3. Check whether that workload could read storage, backups, memory, or vault APIs.
4. Identify potentially exposed secrets and rotate target credentials by priority.
5. Consider revoking existing sessions and tokens via mechanisms of the relevant systems.
6. Restore valid runtime permissions and test before returning the service to full operation.

Not every suspicious KMS call proves a secret was exfiltrated. Conversely, the absence of new calls does not prove safety if an attacker already obtained plaintext data or cached keys earlier. Conclusions must rely on the chain of evidence.

## 12. Audit: linking access permissions with cryptographic operations

The evidence design should answer three sets of questions:

1. **PAM:** who requested access, for what approved scope, for how long, under which ticket?
2. **Vault:** which identity read or used which secret, via which path, with what outcome?
3. **KMS and infrastructure:** which principal used which key, changed which policy, from which deployment?

AWS KMS integrates with CloudTrail to log administrative and cryptographic operations. Check log retention settings because a trail can exclude KMS events; sensitive fields such as plaintext and cryptographic outputs are not logged in events. [Source: Logging AWS KMS API calls with AWS CloudTrail](https://docs.aws.amazon.com/kms/latest/developerguide/logging-using-cloudtrail.html).

### 12.1. Evidence correlation template

```text
Change or ticket: CHG-TRAINING-104
PAM request: req-7f2a
Secret reference: pam/training/db-maintenance
Vault node or cluster: vault-training-a
Runtime role: pam-vault-training-runtime
KMS key ARN: approved training key
Time window: operation start to end, in UTC
Result: allowed / denied / dependency failure
```

The values above are illustrative metadata only. Do not store plaintext credentials, DEKs, or recovery shares in tickets to prove an operation succeeded.

Correlation is not necessarily one-to-one: a single unseal can serve many secret reads. Document the integration model and relevant time windows to avoid attributing a KMS event to an end user based solely on close timestamps.

### 12.2. Recommended operational signals

- Spikes in KMS errors by principal, key ARN, and error code.
- Changes to key policies, trust policies, grants, or aliases outside change windows.
- Keys disabled or scheduled for deletion.
- Nodes failing to unseal after rollout.
- Increased secret issuance latency when processing paths depend on KMS.
- Backups or restore drills failing recovery time objectives.
- Audit pipeline interruptions or changes to event logging configuration.

Thresholds must be built from each environment's baseline. High KMS call rates may indicate a workload restarting repeatedly, rather than many humans reading secrets.

## 13. Design and verification lab exercise

### 13.1. Context

An operations team needs to protect a vault containing maintenance credentials for lab servers. The team wants a dedicated KMS key for the training environment, a short-lived runtime identity, and JIT approval for all key administration changes.

Practice data consists of dummy secrets that cannot log in to real infrastructure. Disruptive actions are performed only on a recoverable lab cluster. The lab does not require displaying secrets or creating admin accounts on production systems.

### 13.2. Steps

1. Draw boundaries among PAM policy, vault, storage, runtime identity, KMS, and target systems.
2. Select the integration mechanism and specify which objects the KMS key protects.
3. Create a permission matrix for runtime, PAM admin, key admin, platform, and audit roles.
4. Confirm the identity issuance path works while the vault is sealed.
5. Check key metadata and effective permissions per connector configuration.
6. Unseal the vault per lab procedure; write and read a dummy secret via an allowed policy.
7. Send a request from an out-of-scope identity; confirm rejection at the expected layer.
8. Restart a lab node per product procedure; verify the unseal mechanism and service availability.
9. Simulate losing the KMS path in an isolated scope; record impacts on running nodes and newly started nodes.
10. Restore connectivity and verify recovery without expanding runtime permissions.
11. Perform a restore drill from a selected backup and verify dummy data remains readable.
12. Save evidence with secrets removed and close JIT access after the lab.

### 13.3. Acceptance criteria

| Criterion | Evidence to collect |
| --- | --- |
| Runtime uses the right key | Key metadata and actual principal |
| Out-of-scope identity denied | Negative test results and corresponding logs |
| No circular dependency | Bootstrap diagram and startup results |
| Auditable changes | Change record, approvals, logs, and executor |
| Understand KMS loss impact | Observation table across node states and workflows |
| Backup genuinely restorable | Backup timestamp, required dependencies, and dummy data read results |
| Credentials excluded from evidence | Verify lab artifacts contain only necessary metadata |

Do not mark as passing simply because configuration contains the right key ARN. Results must prove both valid paths and paths that must be denied.

## 14. Analysis scenario: having a backup but failing to open the vault

A team migrated a vault from key A to key B. New data functioned normally, so they concluded key A was no longer needed. Six months later, they needed to restore a snapshot created before the migration, but key A was no longer usable.

Layer-by-layer analysis:

- **Data:** the old snapshot may still carry keys or metadata dependent on A.
- **Identity:** runtime at the restore location may only be permitted to use B.
- **Key lifecycle:** keeping B does not restore the function of A.
- **Evidence:** successfully reading new data after the change only verified part of the scope.

The design lesson is to track key dependencies across backup generations and include historical restore in migration completion criteria. If dependency on A must end, there must be a product-supported process to handle those backups, or retention scope must be altered under an approved decision. Do not assume you can edit a key ID inside a snapshot to turn it into data protected by B.

## 15. Key takeaways

- PAM controls the use of special privileges; the vault manages secrets; KMS protects keys and performs authorized cryptographic operations.
- KMS protection must be paired with controls on runtime identity, deployment permissions, and platform administration.
- Rotating credentials, rotating DEKs, and rotating KEKs are operations with different objectives.
- Revoking KMS access permissions does not automatically delete issued secrets, keys in memory, or active sessions on target systems.
- Integration is complete only after verifying least privilege, bootstrap paths, dependency-loss handling, backup recovery, and audit evidence.
