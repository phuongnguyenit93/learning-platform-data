# Machine identity key access

Machine identity is an identity assigned to a workload, service, server, container, job, or device so the system can authenticate and authorize it. When a workload needs to use a key in a KMS or HSM, machine identity helps determine accurately which workload is allowed to perform which operation on which key, under what conditions.

In the SECURITY_KEY_MANAGEMENT_FUNDAMENTALS module, machine identity is the foundation of key access control. Instead of distributing a shared key or a shared administrative password across many machines, the system authenticates each workload with its own distinct identity, then applies least-privilege policies. This approach supports traceability, revocation, and blast-radius containment when a workload is compromised.

## 1. What is a machine identity?

A machine identity is a digital identity representing a non-human entity. That entity can be:

- A backend application running on a virtual machine.
- A Kubernetes workload running in a pod.
- A serverless function or scheduled job.
- A software deployment agent.
- An IoT device or gateway.
- A data processing service that needs to call the KMS to decrypt a data key.

The identity may be represented by a service account, workload identity, certificate, token, or a platform-issued identifier. Machine identity allows the system to distinguish one workload from another, even when they run on the same cluster or the same host.

For example, the payment service and the reporting service run together in a Kubernetes cluster. Both need to read encrypted data. The payment service may be allowed to request decryption of data keys for a group of payment data; the reporting service may only be allowed to decrypt approved aggregated data. Using a single shared credential for both eliminates the ability to distinguish between them and restrict permissions.

Machine identity is not synonymous with hostname, IP address, or process name. Those values can change, be spoofed, or be shared by multiple workloads. The identity must be provisioned and verified by a trusted authority.

## 2. Distinguishing authentication and authorization

Key access control has two separate questions:

- **Authentication:** which workload is requesting the operation? The system verifies whether the identity proof is valid and still within its validity period.
- **Authorization:** what is the authenticated workload allowed to do, on which key or resource, and under what conditions?

A valid token only proves the identity or delegated claims represented by the token. It does not automatically mean the workload is allowed to decrypt every key. The KMS/HSM must enforce authorization policies after authentication.

~~~mermaid
flowchart TD
    A[Workload requests key operation] --> B[Authentication]
    B --> C{Identity valid?}
    C -->|No| D[Deny]
    C -->|Yes| E[Authorization policy]
    E --> F{Valid principal, action, resource, and context?}
    F -->|No| D
    F -->|Yes| G[KMS/HSM executes operation]
    G --> H[Audit event]
~~~

For example, a workload may be authenticated as the invoice service's service account. The policy still needs to determine whether that account has `Decrypt` permission on the `invoice-production` key or only `GenerateDataKey` permission. Successful authentication must never bypass this step.

## 3. Why does each workload need its own machine identity?

If multiple services share a single API key or administrative credential, the system cannot easily identify the source of a decryption operation. When that credential is compromised, all services sharing it may be affected, and revoking it can disrupt the entire system.

Separate identities provide the following benefits:

- **Per-workload authorization:** each service receives only the permissions required for its function.
- **Blast-radius containment:** a compromise in one workload does not implicitly grant permissions to other workloads.
- **Clear auditing:** logs can attribute operations to a specific principal.
- **Independent revocation:** disable one identity without rotating credentials across the entire system.
- **Environment isolation:** production, staging, and development have separate identities and permissions.
- **Secure automation:** the platform can issue short-lived credentials instead of storing static secrets in configuration.

A workload should not borrow the identity of a node, host, or generic service account if the platform can issue a dedicated identity for that workload. If multiple applications run under the same OS user or the same cloud role, the permission boundary between them may not be clear enough.

## 4. Components of machine identity

A machine identity system typically consists of the following components:

| Component | Role |
|---|---|
| Principal / subject | Workload identifier, e.g., service account or SPIFFE ID |
| Identity provider | Issues or validates identities, such as a cloud identity service, OIDC provider, or internal CA |
| Credential / proof | Authentication proof such as a short-lived token or a certificate and private key |
| Trust configuration | Specifies accepted issuers, CAs, audiences, subjects, or credential types |
| Authorization policy | Maps principals to actions, key resources, and conditions |
| KMS/HSM | Executes key operations and enforces policy checks |
| Audit system | Records requests, principals, outcomes, and metadata for investigation |

An identity needs a stable identifier within the administrative scope, while the credentials proving that identity should be time-bound and renewable. For example, a SPIFFE ID can represent a workload by trust domain and path; a short-lived SVID certificate is issued to prove the workload possesses that identity.

Do not use a metadata field self-asserted by the workload as proof of identity. The identity provider must verify the workload based on trusted sources such as node attestation, the orchestrator, the cloud control plane, or a certificate authority.

## 5. Methods for provisioning and authenticating machine identity

### Platform workload identity

Cloud or container platforms can assign a service account/role to a workload. The workload obtains credentials through a platform-protected mechanism and uses them to call the KMS service. For example, a pod can be associated with its own service account; a workload on a VM can receive an instance role.

The advantage is reducing the need to store long-lived access keys in configuration files. However, the binding between the workload and the identity must be configured properly. If every pod can share the node identity or access an unrestricted metadata endpoint, a compromised pod could attempt to obtain credentials belonging to other workloads.

### OIDC workload federation

A workload can obtain an OIDC token from the platform's identity provider. A KMS or STS service verifies the issuer, audience, subject, and expiration, then exchanges it for short-lived credentials with restricted permissions.

Fields that need verification include:

- **Issuer:** which identity provider issued the token.
- **Audience:** which service the token was issued for; avoid accepting tokens intended for other applications.
- **Subject:** which workload or service account the token represents.
- **Expiry / issued-at:** whether the token is still valid and its issuance time is valid.
- **Signature / key ID:** the token signature is verified using the correct public key of the issuer.

Do not accept a token solely because its signature is valid. The issuer, audience, subject, and required claims must be bound to the permitted workload.

### Mutual TLS and workload certificates

In the mTLS model, each workload has its own certificate and private key. Both sides verify each other's certificates against configured CAs and policies. The certificate can carry a URI SAN or other workload identifier.

The private key proving the identity must be protected. If certificates are issued with short lifetimes, the system can automatically renew them and revoke them when the workload is no longer valid. The chain, validity period, key usage purpose, and identity inside the certificate must be verified; do not merely check that the TLS handshake succeeded.

### Static API keys or client secrets

Some legacy systems use long-lived access keys or client secrets. This works, but increases risks around storage, copying, and secret rotation. If they cannot yet be eliminated, store them in a secret manager, restrict permissions, monitor usage, rotate on a schedule, and ensure emergency revocation capability.

Prefer automatically issued short-lived credentials when supported by the platform. Static credentials should not be embedded in source code, container images, deployment scripts, or broadly shared environment variables.

## 6. How does a machine identity call a KMS/HSM?

A typical flow when an application uses envelope encryption:

~~~mermaid
sequenceDiagram
    participant W as Workload
    participant ID as Identity provider
    participant K as KMS/HSM
    participant D as Data store
    W->>ID: Request credential for workload
    ID-->>W: Short-lived token or credential
    W->>K: GenerateDataKey or Decrypt
    K->>K: Authenticate principal and check policy
    K-->>W: Plaintext data key or wrapped data key
    W->>W: Encrypt/decrypt data with data key
    W->>D: Store ciphertext and encrypted data key
    K-->>W: Audit event recorded
~~~

In envelope encryption, the KMS typically protects a Key Encryption Key (KEK) or equivalent management key. The workload requests data key generation; the KMS returns a plaintext data key for the workload to use in memory along with a copy encrypted by the KEK. The workload encrypts the data with the data key, stores the ciphertext alongside the encrypted data key, and discards the plaintext copy when no longer needed.

When reading data, the workload sends the encrypted data key to the KMS to decrypt if policy permits. The KMS does not need to hand the KEK to the workload. This approach reduces root key distribution and allows controlling `Decrypt` operations at the KMS.

`GenerateDataKey` and `Decrypt` permissions carry different impact levels. A write-only workload may need `GenerateDataKey`; a read workload needs `Decrypt`. Separating permissions by business flow helps limit the ability of a single compromised service to both generate keys and decrypt all data.

## 7. Designing least-privilege permissions for key access

A policy must define at least four elements:

1. **Principal:** which machine identity is allowed to call.
2. **Action:** which key operations are permitted.
3. **Resource:** which key or group of keys may be accessed.
4. **Condition/context:** additional conditions such as environment, tenant, encryption context, network source, validity period, or workload claims.

Common actions:

| Action | Meaning | Required level of control |
|---|---|---|
| Encrypt | Encrypt data or a data key | Grant only to workloads that need to encrypt |
| Decrypt | Decrypt ciphertext or an encrypted data key | Highly sensitive because it can expose protected data |
| GenerateDataKey | Generate a data key for envelope encryption | Grant per key and data-writing use case |
| Sign | Sign data using a private key | Grant only to services responsible for signing |
| Verify | Verify a signature | Usually does not require private key permission; can verify with the public key |
| GetPublicKey | Retrieve the corresponding public key | May be granted more broadly depending on key type and policy |
| CreateKey / ImportKey | Create or import key material | Sensitive administrative permission |
| UpdateKeyPolicy / DisableKey / ScheduleDeletion | Modify or disable a key | Should be separated from routine runtime permissions |

A runtime application typically does not need permission to create keys, modify policies, delete keys, or grant permissions to other principals. Key administration permissions should belong to a separate operational role with approvals and auditing.

### Conceptual policy example

The JSON example below illustrates the idea of granting the invoice workload permission only to decrypt using a specific key in production. This is not a policy that can be applied verbatim to every KMS; syntax, action names, and principal representations depend on the provider.

~~~json
{
  "principal": "workload://prod/invoice-service",
  "resource": "key://prod/invoice-data",
  "actions": [
    "Decrypt"
  ],
  "conditions": {
    "environment": "production",
    "purpose": "invoice-read",
    "tenant": "tenant-42"
  }
}
~~~

Conditions must be verified by the KMS or a trusted authorization layer using context bound to the request. Do not trust a tenant or purpose value self-supplied by the client if the client can alter it. With envelope encryption, encryption context/AAD can bind ciphertext to business metadata, but it must be designed consistently between encryption and decryption.

## 8. Separating permissions by environment and workload

Do not use the same machine identity or the same key policy across all environments. Development, test, staging, and production have different trust levels, data, and operational permissions.

Example:

| Workload | Environment | Required permissions | Permissions to avoid |
|---|---|---|---|
| Invoice API | Production | Decrypt invoice data keys; GenerateDataKey if writing | CreateKey, UpdateKeyPolicy, ScheduleDeletion |
| Invoice API | Staging | Use staging keys | Decrypt production keys |
| Reporting job | Production | Decrypt keys for approved reporting data | Decrypt payment or secret keys |
| CI/CD deployer | Production | Provision or attach identities per deployment workflow | Decrypt application data |
| Key administrator | Production | Administer policies, rotation, and key state per approval | Use runtime permissions to routinely read business data |

Separating identities per workload prevents permissions from accidentally spilling over to other applications. Separating keys by environment or data domain also creates clearer boundaries when revocation or investigation is needed.

Do not rely on alias names to distinguish production from staging if policies do not bind to the exact key resource. An alias is a reference label, not an authorization mechanism.

## 9. Context conditions and key usage constraints

In addition to principal/action/resource, policies can constrain by context:

- Workload belongs to a specific namespace, cluster, or trust domain.
- Token has permitted issuer, audience, and subject.
- Request is executed only in production or an approved network zone.
- Encryption context contains the matching tenant, record type, or business purpose.
- Key is used only for defined Encrypt/Decrypt or Sign operations.
- Request is tied to a valid session or transaction.

Conditions must be based on authenticated attributes or attributes generated by a trusted service. If the application sends an arbitrary context field, an attacker can alter it to bypass policy. Both missing claims, invalid claims, expired tokens, and context mismatches must be tested.

For multi-tenant systems, ensure the tenant identity is obtained from an authenticated source and bound to the encrypted data. Do not rely solely on a tenant ID in the URL or request body to determine which key is used.

## 10. Revoking identities and credentials

When a workload is compromised, decommissioned, or no longer permitted to access keys, its identity and associated credentials must be disabled. Steps may include:

1. Identify the affected principal, workload instance, token/certificate, and accessed key resources.
2. Stop issuing new credentials for the workload or revoke the service account/role binding.
3. Disable the affected certificate, client secret, or access key.
4. Revoke or wait for expiration of short-lived tokens per the identity provider's mechanism; review session/token cache limits.
5. Remove the principal's permissions from key policies or IAM policies.
6. If key material or plaintext data keys may have been extracted, assess data scope and consider re-encrypting with a new key.
7. Review audit logs to determine operations, timestamps, resources, and affected data.

Deleting a service account from configuration does not necessarily invalidate all issued tokens immediately. Some systems only check tokens until expiration or rely on caches. Understand the platform's credential validity periods, revocation mechanisms, and policy propagation times.

If only the workload credential was compromised and key material was not exported, revoking the identity and permissions can block new requests. If an attacker already obtained plaintext data keys or plaintext data, revoking the identity does not erase those copies; the data must be reassessed and appropriate incident response measures executed.

## 11. Auditing and monitoring key access

Every sensitive key operation should produce an audit event linkable to a machine identity. At a minimum, log:

- Authenticated principal or workload identity.
- Requested action and key resource.
- Timestamp, success/failure outcome, and error code.
- Request ID, session, or correlation ID.
- Required context such as environment, tenant, or encryption context permitted by policy for logging.
- Authenticated caller source or workload metadata.

Do not write plaintext keys, passphrases, access tokens, private keys, or plaintext data keys into audit logs. Logs must be protected from unauthorized modification/deletion and retained according to investigation requirements.

Signals to alert on:

- A workload calling `Decrypt` for the first time or calling it on a key outside its normal scope.
- Sudden spikes in `Decrypt`/`GenerateDataKey` request volume.
- Key operations from an unexpected environment, cluster, or location.
- Repeated authentication failures or tokens with invalid issuer/audience.
- Key policy changes, new permission grants, or audit disabling.
- A runtime principal attempting to call `CreateKey`, `UpdateKeyPolicy`, or `ScheduleDeletion`.

Audits must help answer who requested which operation on which key, during what timeframe, and with what outcome. If logs only record a generic username or node IP, investigative capability will be limited.

## 12. Machine identity and HSMs

When keys reside in an HSM, machine identities still require authentication and authorization. An HSM may use tokens, partitions, roles, or sessions to determine which applications are allowed to invoke operations. A PKCS#11 provider or specialized provider forwards requests from JCA/JCE to the device.

Principles:

- Each workload or workload group has its own identity/token if supported by the HSM and architecture.
- Restrict key objects to the required `Sign`, `Decrypt`, `Derive`, `Wrap`, or `Unwrap` permissions.
- Do not share administrator PINs or tokens across all applications.
- Separate HSM administration, key administration, and runtime key usage permissions.
- Use non-extractable keys when protection requires preventing private/secret key export.
- Audit logins, object access, key operations, and policy changes.

Not every HSM has a per-workload IAM model. Some devices rely on partitions or client credentials. In those cases, workload boundaries must be designed at the gateway/provider layer and device access credentials must be restricted. Do not assume an HSM natively understands Kubernetes service accounts or cloud workload identities without specific integration.

## 13. Example key access flow design for a Java service

A Java service can use the platform's credential provider to fetch and refresh workload credentials, then use a KMS SDK to request `GenerateDataKey` or `Decrypt`. Conceptual structure:

~~~java
// Pseudocode: specific APIs and data types depend on the KMS SDK.
KmsClient kms = KmsClient.builder()
        .credentialProvider(workloadIdentityProvider)
        .build();

DataKeyResult result = kms.generateDataKey(
        productionInvoiceKey,
        "AES_256",
        Map.of(
                "environment", "production",
                "purpose", "invoice-write"));

byte[] plaintextDataKey = result.plaintextKey();
byte[] encryptedDataKey = result.encryptedKey();

try {
    byte[] ciphertext = encryptWithAead(
            plaintextDataKey,
            nonce,
            invoicePayload,
            authenticatedContext);
    persist(ciphertext, encryptedDataKey, nonce);
} finally {
    Arrays.fill(plaintextDataKey, (byte) 0);
}
~~~

This is pseudocode describing the flow, not a specific provider's API. In a real implementation, the credential provider needs to fetch and refresh short-lived credentials from a trusted identity source; the SDK may manage retries and key objects in its own way. Ensure the KMS policy grants only the exact actions/resources to the service.

Zeroing out the byte array by overwriting reduces the time the plaintext data key remains in that array, but does not guarantee that every copy created by the SDK, JVM, or cryptographic library has been erased. Minimize copying key material and do not write it to logs or temporary files.

## 14. Common mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Using one machine identity for multiple services | Difficult to trace and revoke individually | Provision separate identities per workload and environment |
| Using static access keys in images or source code | Credentials can be copied and persist long-term | Use workload identity or short-lived credentials |
| Validating token signature without checking audience/subject | Tokens intended for other workloads may be accepted | Bind issuer, audience, subject, and expiration |
| Granting KMS administrative permissions to runtime | Compromised workload can change policies or delete keys | Separate key usage permissions from administrative permissions |
| Allowing Decrypt on all keys | Increases the scope of potentially exposed data | Restrict resources and conditions by tenant/use case |
| Relying on IP or hostname as identity | Can be spoofed or change with infrastructure | Use platform/CA-issued and verified identities |
| Deleting service account while ignoring active tokens | Old credentials can continue to be used | Revoke via platform mechanisms, shorten TTLs, and check caches |
| Writing tokens or plaintext data keys to logs | Exposes credentials or key material | Redact logs and restrict audit data |
| Assuming HSM handles per-workload authorization natively | Workloads may end up sharing tokens/partitions | Verify the HSM's actual client identity and authorization model |
| Trusting self-asserted tenant/purpose from the request | May access the wrong key or another tenant's data | Bind context to authenticated identity and AAD |

## 15. Implementation checklist

- [ ] Each workload has its own machine identity per environment and function.
- [ ] Identities are issued by a trusted authority; IP or process name is not used as sole proof.
- [ ] Workload identity or short-lived credentials are preferred over static access keys.
- [ ] Verify issuer, audience, subject, expiration, and signature of tokens/certificates.
- [ ] Separate authentication from authorization and enforce policies at the KMS/HSM.
- [ ] Grant permissions strictly by required principal, action, key resource, and context.
- [ ] Separate `Encrypt`, `Decrypt`, `GenerateDataKey`, `Sign`, and administrative permissions.
- [ ] Isolate identities and keys across production, staging, development, and tenants.
- [ ] Bind encryption context/AAD to data and authenticated identities.
- [ ] Protect credentials, private keys, and plaintext data keys; never write them to logs.
- [ ] Establish procedures to revoke identities, tokens, certificates, and key access permissions.
- [ ] Audit all key operations by principal and alert on anomalous behavior.
- [ ] Test wrong-audience tokens, spoofed workloads, out-of-scope permissions, and revocation scenarios.
- [ ] Verify the actual authorization model if integrating an HSM or PKCS#11.

Machine identity enables the KMS/HSM to know which workload is requesting key usage and enforce permissions strictly according to purpose. A secure design requires distinct identities, revocable credentials, strict authentication, least-privilege policies by action/resource/context, and auditing tied to each workload.
