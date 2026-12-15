# Key management boundary

## 1. What is a key management boundary?

In an account recovery system, a **key management boundary** defines which components are allowed to manage or use cryptographic keys, which operations they may perform, on what data, and under what conditions.

This boundary encompasses:

- Where key material is generated, stored, and processed.
- Which service or human identities are permitted to invoke cryptographic operations.
- Authority to modify policies, grant permissions, and manage key lifecycles.
- What sensitive data leaves the component holding the key.
- How misuse of keys is detected, constrained, and handled.

A key residing in a KMS or HSM may be harder to extract than a key in a configuration file. However, if a compromised application can still invoke arbitrary decryption or signing calls, an attacker can use the key without ever obtaining the key's bytes.

Therefore, we must distinguish:

```text
unable to read key material
    is different from
unable to exercise the key's privileges
```

OWASP recommends identifying components that handle key material, restricting permissions on a need-to-know basis, and separating key usage purposes. See [OWASP Key Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Key_Management_Cheat_Sheet.html).

The components and key names in this article serve as a reference design for account recovery. They clarify responsibilities rather than prescribing a mandatory deployment diagram for every product.

## 2. Distinguishing system keys, tokens, and user keys

A recovery flow involves several types of secrets with different owners and lifecycles.

| Data type | Example | Managing principal and purpose |
| --- | --- | --- |
| Recovery token | Single-use secret in a link | Issued by a service for a specific request and scope |
| Verifier-generation key | HMAC key for verifiers | Used by the system to verify token secrets |
| Delivery-payload encryption key | Key protecting tokens in an outbox | Used by the system to maintain confidentiality while messages are in transit |
| Recovery assertion signing key | Issuer's private key | Used by the system to authenticate the origin of a grant or result |
| Data-key-wrapping key | KEK protecting DEKs | Key management infrastructure used for envelope encryption |
| Passkey private key | Key managed by an authenticator | Belongs to the user's authentication mechanism, not a backend token encryption key |

A single-use token is not a service master key. Deleting a token does not mean keys protecting other tokens have been deleted; rotating a key does not automatically mark old tokens as used.

Recovering a user's password must not implicitly grant KMS administration privileges. Likewise, an account recovery support agent should not by default be able to obtain signing keys or decrypt all recovery payloads.

For passkeys, the backend does not use a recovery token to reconstruct the user's private key. The flow may permit registering an alternative method or continuing through an appropriate platform recovery mechanism, subject to corresponding proof and policy.

## 3. Three boundaries to examine separately

### Key material boundary

The question is: **in which processes do the secret key bytes appear?**

A signing operation with a non-exportable key can occur inside an HSM. The application sends data, receives a signature, and never sees the private key.

In envelope encryption, the wrapping key may reside in a KMS, while the plaintext DEK is returned so the application can encrypt data locally. In that case, application memory falls within the scope requiring protection for the DEK.

For example, the standard AWS KMS `GenerateDataKey` API returns both a plaintext copy and an encrypted copy of the data key. This differs from all keys always remaining inside KMS. See [AWS KMS — GenerateDataKey](https://docs.aws.amazon.com/kms/latest/APIReference/API_GenerateDataKey.html).

Do not describe an architecture as "keys never leave KMS" if plaintext DEKs are actually used by the application.

### Operation invocation boundary

The question is: **who is allowed to ask the key to perform what operation?**

Permission to read ciphertext differs from permission to decrypt. Permission to verify signatures using a public key differs from permission to sign. Permission to verify a MAC via a controlled interface also differs from holding the raw MAC key directly.

If a verifier holds the raw HMAC key in-process, labeling it a "verify-only" service does not prevent the process from computing MACs itself. Enforcing restrictions at the operation level requires an appropriate permission-enforcing mechanism—such as a cryptographic service that exposes a verification operation without granting MAC-generation calls to that caller.

### Business decision boundary

The question is: **who decides that an account can be recovered?**

Successful decryption only proves the data could be opened under the matching key and context. It does not prove the requester provided sufficient identity evidence.

A valid signature proves integrity and origin under trusted configuration. The recipient must still check the account, tenant, purpose, expiration, single-use state, and recovery conditions.

All three boundaries must align. Separating key material from the application while letting an API arbitrarily sign client-chosen data can still hand the client a dangerous privilege.

## 4. Separating usage permissions from administrative permissions

Permissions can be divided into two groups:

| Group | Examples | Risk if granted too broadly |
| --- | --- | --- |
| Key usage | Encrypt, Decrypt, Sign, Verify, GenerateMac, VerifyMac, generate data keys | Reading secrets or forging data trusted by the system |
| Key administration | Edit policies, create grants, change aliases, disable, schedule deletion | Expanding permissions or causing the service to lose access to data |

Exact operation names depend on the product and key type. Not every key management system supports every operation listed in the table.

AWS KMS distinguishes administrative permissions from key usage permissions in its key policy model. See [AWS KMS — Default key policy](https://docs.aws.amazon.com/kms/latest/developerguide/key-policy-default.html).

However, administrative permissions can indirectly create usage permissions. If someone without Decrypt permission can edit the policy to grant Decrypt to themselves, the separation boundary fails to block that escalation path.

The design should also examine:

- Who can edit policies or create delegation grants?
- Who can change the identity a workload runs under?
- Who can deploy code running under an identity with decryption privileges?
- Who can change key aliases or registries so an application uses a different key?
- Who can open an emergency access path and how is that path constrained?

A change-approval workflow, segregated roles, and independent auditing can help control these paths. Having two different role names does not by itself prove two independent privilege domains exist.

## 5. A responsibility diagram for account recovery

Illustrative design:

```text
User
    |
    v
Recovery API ------> Verification and recovery decision workflow
    |                                  |
    v                                  v
Token issuer --------------------> Token and state store
    |
    v
Encrypted delivery payload --------> Delivery worker ------> Delivery channel
                                         |
                                         v
                                  Crypto service / KMS

Token redeemer ------------------> Verifier and current state store
```

A permission matrix can start as follows:

| Component | Required permissions in the model | Permissions it should not have by default |
| --- | --- | --- |
| Public Recovery API | Accept requests, invoke scoped business workflows | Arbitrarily sign or decrypt data from request bodies |
| Token issuer | Create tokens and verifiers, record approved grants | Modify key policies or retrieve unrelated keys |
| Token redeemer | Verify tokens, check grants, and complete the exact action | Read back all issued plaintext tokens |
| Delivery worker | Decrypt payloads for assigned jobs and deliver to bound destinations | Sign recovery assertions or alter identity proof |
| Backup reader | Read backup data per role | Simultaneously decrypt all payloads |
| Key administrator | Manage lifecycles under controlled workflows | Automatically hold permissions to manipulate user credentials |
| Support staff | Execute authorized support flows | Export keys or view raw tokens in bulk |

This is an analytical starting point, not a copy-paste policy. A small application may combine some components, provided the increased blast radius of merging permissions is understood.

A delivery worker permitted to see tokens in order to send them is itself a trusted component with respect to those tokens. KMS permission limits do not eliminate plaintext visibility that business logic requires the worker to handle. Jobs, token lifetimes, destinations, and data access must still be restricted.

## 6. Separating keys by purpose, environment, and scope

Do not use one shared key across all functions simply because the entire system is called "authentication".

A reference set of keys:

```text
K_recovery_verifier_prod
    create or check token verifiers

K_recovery_delivery_prod
    encrypt outbound delivery payloads

K_recovery_assertion_signing_prod
    sign clearly scoped recovery assertions

K_recovery_wrapping_prod
    protect data keys under envelope encryption
```

If a function is not used, there is no need to create extra keys just to fill out a list. For instance, opaque random tokens verified via hashing may not need an HMAC key for verifiers.

Test-environment keys must be isolated from production. A test workload must never be able to use production keys or produce tokens accepted by production.

Per-tenant separation is another option:

| Organization approach | Benefit | Trade-offs to evaluate |
| --- | --- | --- |
| One key for multiple tenants | Fewer objects to manage | Key usage permissions may span multiple tenants |
| Dedicated keys per tenant or tenant group | Limits blast radius of certain incidents and lifecycle operations | Operational cost, quotas, registries, and access permissions |
| Shared key with context and policy constraints | Can constrain operations conditionally | Effectiveness depends on context source and actual principal permissions |

Dedicated keys do not create isolation if the same principal can use every key. Conversely, a `tenantId` field in a request does not create isolation if the principal can freely choose any tenant.

If subkeys must be derived, use a properly designed and managed KDF mechanism with explicit domain separation. Do not invent new keys by appending a tenant name to an old key or slicing part of a secret string.

## 7. Using context to constrain operations, not merely as labels

A decryption call should be bound to an expected purpose and context, for example:

```json
{
  "service": "account-recovery",
  "environment": "production",
  "purpose": "delivery-payload",
  "tenantRef": "tenant_demo_1"
}
```

This is illustrative data and contains no tokens, OTPs, or user email addresses.

Context serves two distinct roles:

1. **Cryptographic binding:** ciphertext is rejected if the authenticated context does not match.
2. **Authorization condition:** the principal is permitted to invoke the operation only when policy conditions match.

In AWS KMS, the encryption context of a symmetric encryption key operation is bound to the ciphertext and can be referenced in policies or grants. Context is not encrypted and may appear in logs, so it must not contain secrets. This mechanism does not apply identically to asymmetric or KMS HMAC keys. See [AWS KMS — Encryption context](https://docs.aws.amazon.com/kms/latest/developerguide/encrypt_context.html).

For signatures or MACs, if tenant and purpose must be bound in authenticated data, define them in the message according to the protocol while controlling invocation permissions separately.

### Who determines the context?

If a worker can decrypt for every tenant and is allowed to supply `tenantRef` itself, adding that field does not stop a compromised worker from reading other tenants' data.

Context must be validated against trusted sources: workload identity, assigned job, record access permissions, and corresponding policy conditions. Inputs writable by the client must not be elevated into authorization attributes.

AAD or encryption context does not replace authorization. Ciphertext belonging to the right tenant still does not mean every user in that tenant is permitted to decrypt it.

## 8. Designing business-oriented cryptographic interfaces

An overly broad interface can turn a service into a decryption oracle for callers:

```text
POST /crypto/decrypt
    keyId
    ciphertext
    context
    destination
```

If an API simply forwards those fields to KMS under the application's privileged identity, callers can abuse the application's permissions. This problem persists even when KMS authenticates the workload accurately.

An interface better suited to token delivery might accept an **authorized job identifier**, and determine the data and key internally.

Pseudocode:

```text
deliverRecoveryMessage(jobId, authenticatedWorkload):
    authenticate workload and permission to receive the job
    job = read job from authoritative store

    verify job belongs to the scope assigned to the workload
    verify request is still permitted to be sent
    verify tenant, account, purpose, and expiration
    verify destination is bound according to policy

    keyReference = select from application's trusted registry
    expectedContext = build from verified server-side data

    plaintext = decrypt payload using keyReference and expectedContext
    send to job's destination
    end plaintext and payload lifecycle per retention policy
```

The `keyReference`, tenant, and destination fields must never be overridden by arbitrary values in the request.

Nor should the API return the plaintext token to a browser merely because a delivery job exists. If a support tool exists, it should display status and appropriate trace identifiers rather than opening a viewer for all secrets.

### Do not let the registry become an arbitrary key-selection path

A token or envelope may carry a `kid` or key version. That is data used to look up within an accepted configuration set, not permission to select any key.

The recipient must verify:

```text
expected issuer
+ environment
+ key purpose
+ allowed algorithm
+ accepted key/version set
```

Do not interpret `kid` as an arbitrary file path or sender-controlled URL. Do not try every key in the system sequentially until one succeeds.

Aliases behave differently across providers. Distinguish the logical key name, resource identifier, and actual key material version, and design legacy-data reading around the platform's semantics.

## 9. Key management boundaries in token issuance and verification

### For opaque tokens

A random token is bound by a server-side record. If HMAC is used to store the verifier, permission to compute HMAC does not automatically create an accepted token if the caller cannot create a valid grant record.

However, if the same principal can create verifiers, arbitrarily write account IDs, and mark requests approved, it can bypass multiple controls. Examine combined permissions across KMS, databases, and decision services.

### For signed self-contained tokens or assertions

A signing private key directly affects the ability to forge messages trusted by recipients. Services authorized to sign must restrict signed data, issuer, audience, purpose, and issuance workflows.

A signature-verifying service may only need the public key. That is a privilege-separation advantage: verification does not require holding the ability to create signatures.

Even with a valid signature, the endpoint must still check scope, time bounds, and required state. An active key does not turn every signed claim into a valid recovery grant.

### For symmetric MACs

If a party holds the shared MAC key directly, it can compute MACs mathematically. Enforcing a "verify-only" restriction requires a service or module boundary enforcing that permission; naming a method `verifyOnly` inside a process holding the raw key is insufficient.

Choosing signatures versus MACs should be driven by the trust model and protocol requirements. Do not switch algorithms just to avoid designing access controls.

## 10. Key lifecycle must track recovery privilege lifecycle

### Creation and activation

A key needs an accountable owner, purpose, environment, algorithm, and explicit usage rules. Workloads use their own identities to access keys rather than sharing a long-lived administrative credential.

Do not package real keys into repositories or images so every instance can run. Using a secret manager or KMS must accompany policies restricting which principals have access.

### Routine rotation

A rotation plan can shift new signing or encryption to a new key while allowing only a limited set of operations on the old key to process data that still needs it.

Distinguish:

- Is the key still used to issue new grants?
- Is the key still permitted to decrypt legacy payloads?
- Which data can an old public key still verify?
- Are tokens bound to the old key still accepted by the system?

Changing the active key does not automatically expire old tokens. Continuing to accept legacy grants is a decision of the recovery service.

### When a principal or key is suspected of compromise

Response must address both invocation permissions and key material:

```text
compromised principal
    -> block ability to continue exercising permissions
    -> identify affected data and operations
    -> handle at-risk tokens, requests, and credentials

compromised key
    -> stop generating new data under that key
    -> apply rotation plan and handle legacy data
    -> revoke at-risk grants when policy requires
```

Do not simply rotate workload credentials and treat previously read tokens as safe again. An attacker may retain raw tokens or signatures generated before being blocked.

Disabling a key in KMS also does not purge cached DEKs or secrets that already left the service. Key cache scope and duration must be factored into incident response contracts.

### Outages and recovery

If KMS is unavailable, do not fall back to a debug key in source code or allow recovery while skipping verification steps.

The system needs bounded retry policies, appropriate user notices, and pre-designed continuation paths. Emergency support branches must still preserve evidence, privilege scope, and auditing.

Key recoverability must also match the data. Short-lived recovery payloads can be canceled and reissued through the workflow, whereas long-term archived data has different requirements. Do not keep every key forever simply because needs have not been classified.

## 11. Elements commonly overlooked outside the boundary

### Deployment pipelines

A principal authorized only to deploy code can still cause major impact if it can replace the program running under an identity permitted to sign or decrypt.

Treat code-modification permissions, runtime configuration, service accounts, and deployment mechanisms as paths capable of reaching key usage privileges. Separating database and KMS accounts is not enough if a single CI credential administers both sides.

### Memory and diagnostic tools

DEKs, decrypted tokens, and signing results can appear in heap dumps, core dumps, request logs, or error-tracking tools.

A system with non-exportable root keys can still leak decrypted data. Restrict collection and access to diagnostics containing secrets, and minimize plaintext retention time.

### Backups and disaster recovery environments

Backup readers should not automatically be permitted to unwrap all DEKs. Recovery environments need dedicated identities and privilege scopes suited to the task.

Restoring an old database backup can resurrect tokens or pre-revocation state. Restoring key access must never automatically restore the business validity of those tokens.

### Delivery channel providers

Email or SMS providers receive token contents to fulfill message delivery. They become part of the trust scope for the delivered secret, even without access to backend key management.

Know what data leaves the system, how long it is retained, and who can access it. Database encryption does not hide tokens from the party tasked with delivering that plaintext.

## 12. Recording and reconciling boundaries

Audit records should link key usage operations to a specific action:

```text
workloadIdentity
logicalKeyPurpose
keyReference or applicable version
operation
recoveryRequestRef
tokenRecordRef
correlationId
timestamp
result
```

Do not put raw keys, plaintext DEKs, tokens, OTPs, or full decrypted payloads into logs.

A successful KMS call only proves the principal was permitted by policy to invoke the operation. It does not prove the original recovery request was valid. Full investigation requires linking key audits to business decisions and request states.

Illustrative scenarios for defining boundaries:

| Scenario | Required design assurance |
| --- | --- |
| Database reader obtains ciphertext | Does not implicitly gain decryption permission |
| Delivery worker requests signing an assertion | Blocked by key permissions and purpose |
| Token redeemer only needs verification | Cannot by default read back all plaintext tokens |
| Administrator edits policy to grant self-access | Treated as a privilege-change path with matching controls |
| Test workload selects a production key | Does not cross environment boundaries |
| Request specifies tenant in context | Not treated as proof of authorization for that tenant |
| Client sends URL or path in kid | Does not cause the service to load arbitrary keys |
| KMS experiences an outage | Does not drop security checks or fall back to unmanaged temporary keys |
| Principal revoked while DEKs remain cached | Included in incident blast radius and risk-acceptance window |
| Old backup restored | Does not resurrect ended recovery grants |

A key management boundary has value when **key material, operation invocation permissions, policy-change permissions, and recovery decisions are tied to clear accountability**. Placing keys in a dedicated store is one part of the design; the practical ability to use keys and their business impact must be constrained across the entire system.
