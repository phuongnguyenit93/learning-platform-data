# Use key permission: Cryptographic key usage authorization

**Use key permission** is the authorization allowing an identity or application to perform a specific cryptographic operation with a key. This permission may allow encrypting, decrypting, digital signing, verifying signatures, generating MACs, wrapping, or unwrapping keys. It must be constrained by key, purpose, calling identity, and usage context.

Having a valid key in a KeyStore or knowing a key's alias does not mean every application is permitted to use that key. File read permissions, permission to obtain a key handle, permission to invoke cryptographic operations, and lifecycle administration permissions are distinct control layers. A secure key management system must clearly define who can use which key, for what purpose, in which environment, and during what timeframe.

In the cryptographic key management module, key usage authorization protects key material from unauthorized access and limits impact when an account or workload is compromised. It also helps separate operational permissions: an application may be permitted to sign with a key without being allowed to export the private key, modify policies, or destroy the key.

## 1. What is use key permission?

Use key permission is the set of permissions tied to operations performed on a key. Instead of granting vague permissions like “access key,” policies must specify exactly which operations are allowed and which identities may perform them.

Examples:

- The payment service is allowed to sign transactions using the service's signing key.
- The verification service is allowed to read the public key and verify signatures, but not sign.
- The storage service is allowed to ask the KMS to decrypt DEKs for the right tenant and right purpose.
- The reporting service may only encrypt output data with a designated key, not decrypt other data.
- The operations team is allowed to view status and request key rotation, but not export private keys.

Usage permissions should be tied to authenticated identities such as service identities, workload identities, users, or roles. Do not grant permissions based solely on an application name self-asserted by the caller; identity must be verified using a trusted mechanism.

## 2. Permission categories on a key

A key can support multiple operations. Key policies should distinguish data-plane usage permissions from control-plane administration permissions.

### Cryptographic operation permissions

| Permission | Meaning | Usage example |
|---|---|---|
| Encrypt | Encrypt data using the key. | Service writing new data into storage. |
| Decrypt | Decrypt already-encrypted data. | Service reading records or unwrapping DEKs. |
| Sign | Create digital signatures using a signing key, typically a private key. | Service signing tokens, invoices, or artifacts. |
| Verify | Verify signatures using a public key. | API gateway verifying tokens or webhook signatures. |
| Generate MAC | Generate message authentication codes using a secret key. | Authenticating messages between two services. |
| Verify MAC | Verify a MAC. | Verifying received data. |
| Wrap | Wrap another key using a wrapping key/KEK. | Protecting DEKs before storage or transmission. |
| Unwrap | Unwrap a wrapped key. | Obtaining a DEK to decrypt data. |
| Derive | Derive child keys or secrets via permitted mechanisms. | Generating context- or session-specific keys. |
| Export | Export key material outside the protection boundary. | Migrating keys under special workflows. |

Not every algorithm or key type supports all operations. For example, public keys are typically used to verify signatures or encrypt; corresponding private keys are used to sign or decrypt depending on the algorithm. AES keys can be used for encrypt/decrypt or wrap if created for the appropriate purpose.

### Lifecycle administration permissions

| Administrative permission | Meaning |
|---|---|
| View metadata | View alias, key ID, algorithm, state, version, and expiration. |
| Create/Generate | Create a new key. |
| Import | Bring key material into the system if allowed by policy. |
| Change policy/Grant | Edit permissions or grant access to another identity. |
| Rotate | Create a new version and transition the system to use it. |
| Disable/Enable | Temporarily pause or re-enable key usage. |
| Revoke | Revoke keys, certificates, or usage permissions per system mechanisms. |
| Backup/Restore | Create or restore key backups per approved workflows. |
| Destroy | Destroy keys or key material per policy. |

Administrative permissions can indirectly expand usage permissions. For instance, someone with permission to change a key policy can grant decrypt access to themselves. Therefore, grant, policy update, import, export, and destroy permissions generally need tighter restrictions than viewing metadata or performing a predefined cryptographic operation.

## 3. Authorization under the principle of least privilege

**Least privilege** requires each identity to receive only the minimum permissions necessary to complete its task. For cryptographic keys, apply this principle across multiple dimensions:

- **By key:** grant access only on needed key IDs or key groups.
- **By operation:** allow encrypt, sign, or decrypt only when actually required by the task.
- **By identity:** bind to authenticated service accounts, workload identities, or users.
- **By environment:** separate keys and permissions for development, test, staging, and production.
- **By tenant/data:** restrict permissions by tenant, data classification, or encryption context.
- **By time:** temporary permissions have expiration and auto-expire upon task completion.
- **By condition:** require valid call source, workload posture, approval, or context.

For example, a write-only service might need `encrypt` without needing `decrypt`. A signature-checking service can use the public key without accessing the private key. A service processing tenant A's records should not be permitted to use tenant B's keys.

Do not grant wildcard permissions across all keys or all operations if the application only needs a small subset. Broad permissions increase blast radius when a token, host, or service account is compromised.

## 4. Identities, roles, and authorization models

Key usage permissions are typically determined from caller identity combined with policy. Several common models exist:

### RBAC – Role-Based Access Control

RBAC assigns permissions to roles, then assigns users or workloads to roles. Examples:

- **payment-signer:** allowed only to sign using the payment service's key.
- **document-reader:** allowed to decrypt DEKs belonging to assigned record groups.
- **key-auditor:** allowed only to view metadata and audit logs.
- **key-operator:** allowed to rotate or disable per workflow, not export key material.

RBAC is easy to administer when organizational roles are stable. However, overly broad roles or roles with too many members undermine least privilege.

### ABAC – Attribute-Based Access Control

ABAC decides permissions based on attributes of the principal, key, and request. Attributes can include:

- Principal: service identity, team, workload, tenant, or environment.
- Resource: key ID, key purpose, classification, owner, or state.
- Action: encrypt, decrypt, sign, rotate, or destroy.
- Context: time, caller source, workload attestation, request purpose, or encryption context.

For example, allow only the order application's service identity to call `decrypt` on the corresponding tenant's key when the request carries an encryption context matching the tenant and production environment. ABAC is flexible, though policies must be tested to avoid missing conditions or overly broad expressions.

### ACLs, resource policies, and grants

A system may use per-key access control lists (ACLs), resource policies attached to keys, or temporary grants for a principal. Grants are useful when scoped permissions are needed for a task, but must have clear expiration, operation scope, and revocation workflows.

Regardless of the model used, policies should default to deny (`deny by default`), open only needed permissions, and have a way to express explicit deny for prohibited operations. Always understand evaluation order across identity policies, resource policies, organization policies, permission boundaries, and grants on the platform in use.

## 5. Separating key usage permissions from key administration permissions

A secure design typically divides into two groups:

**Data plane** handles cryptographic operations serving business functions: encrypt, decrypt, sign, verify, MAC, wrap, and unwrap. Routine running applications typically need only a small subset of this group.

**Control plane** manages key assets: create, import, modify policies, issue grants, rotate, disable, backup, restore, and destroy. These operations are typically executed by security or key operations teams through approved workflows.

| Role | Appropriate permissions | Permissions to restrict |
|---|---|---|
| Encrypting application | Encrypt using application/tenant keys. | Grant, export, destroy, policy changes. |
| Signing service | Sign with designated signing keys. | Export private keys, create grants, change key purpose. |
| Verification service | Verify using public keys. | Sign, decrypt with private or symmetric keys. |
| Decrypting service | Decrypt/unwrap within assigned data scope. | Administer key policies and grant permissions to other callers. |
| Key operator | Create, rotate, disable, or restore upon approval. | Arbitrarily use keys to read business data or export keys. |
| Security administrator | Manage policies and approve grants. | Unilaterally execute destructive operations without controls. |
| Auditor | View metadata and audit events. | Encrypt/decrypt/sign, modify policies, or destroy. |

Separating roles reduces the risk of a single account creating keys, self-granting permissions, using keys to access data, and erasing traces. For sensitive operations such as export or destroy, dual control, quorum, or independent approval may be required.

## 6. Permissions by usage purpose and key type

Keys should be created with an explicit purpose. Never reuse a single key across unrelated purposes merely because the algorithm supports it.

| Key type | Typically needed permissions | Permissions to restrict |
|---|---|---|
| AES data encryption key | Encrypt/decrypt data within assigned scope. | Export, use as MAC key, share across tenants. |
| Key Encryption Key (KEK) | Wrap/unwrap DEKs per policy. | Direct business data encryption or export. |
| RSA/EC signing private key | Sign per defined algorithm and purpose. | Decrypt if unneeded, export private key, modify policy. |
| Public verification key | Verify signatures; read public key if needed. | No private operations; verify provenance and integrity. |
| TLS private key | Perform handshake/signing operations matching the certificate. | Use for unrelated business signing or export. |
| HMAC key | Generate/verify MACs in designated protocols. | Use as AES key or share with parties not needing authentication rights. |

If a key is allowed for multiple operations, there must be a clear design justification reflected in policy. Separating keys by purpose limits blast radius when an application or protocol is compromised.

## 7. Use key permission in Java

The Java KeyStore API provides mechanisms to load and access key entries, but **KeyStore is not a complete authorization system per business operation**. The ability to call `getKey` or use a `PrivateKey` also depends on file read permissions, passwords, process identity, providers, and where keys are stored.

If a private key is exported onto the JVM heap, any code in the process able to reach that object can attempt to use it with the process's privileges. Choosing hard-to-guess aliases or hiding key names does not replace authorization. When per-operation and per-caller control is required, enforce permissions at a KMS/HSM or a signing/decryption service with server-side authentication and policies.

### Example using a local key in JCA

~~~java
import java.security.PrivateKey;
import java.security.Signature;

public byte[] sign(byte[] message, PrivateKey privateKey)
        throws Exception {
    Signature signature = Signature.getInstance("SHA256withRSA");
    signature.initSign(privateKey);
    signature.update(message);
    return signature.sign();
}
~~~

This snippet illustrates signing. If `PrivateKey` is an exportable software key, controlling who can call the `sign` method must primarily occur at the application and OS layers. If `PrivateKey` is a handle supplied by an HSM provider, the provider can delegate signing to the device; the HSM can enforce its own policies. Never assume using JCA alone automatically enforces per-principal authorization.

### Example calling a signing service with server-side authorization

~~~java
public interface SigningService {
    byte[] sign(
            String keyId,
            String algorithm,
            byte[] message,
            RequestContext context) throws Exception;
}

public byte[] signInvoice(
        SigningService signingService,
        String keyId,
        byte[] invoiceDigest,
        RequestContext authenticatedContext) throws Exception {

    return signingService.sign(
            keyId,
            "SHA256withRSA",
            invoiceDigest,
            authenticatedContext);
}
~~~

This is an illustrative application-defined interface. In real implementations, caller identity must be verified via tokens/certificates or workload identity; the server/KMS must independently evaluate policies based on the authenticated identity. Never trust a `principal` or `role` field self-submitted by the caller in `RequestContext` unless that field is bound to authentication credentials.

Authorization must be verified for each sensitive operation at a trust boundary. Do not rely on a single UI check or a client-side boolean flag, because callers can bypass the client and invoke APIs directly.

## 8. X.509 KeyUsage is different from key access permissions

X.509 certificates have **KeyUsage** and **ExtendedKeyUsage (EKU)** extensions describing the cryptographic purposes for which the public key in the certificate is permitted under PKI policy.

For example, KeyUsage has bits such as:

- `digitalSignature`
- `contentCommitment` (`nonRepudiation`)
- `keyEncipherment`
- `dataEncipherment`
- `keyAgreement`
- `keyCertSign`
- `cRLSign`

EKU can specify purposes such as `serverAuth`, `clientAuth`, `codeSigning`, or `emailProtection`.

These extensions help verifiers assess whether a certificate fits the intended purpose. They **do not grant access permissions to a process or user**. A certificate having `digitalSignature` does not mean every application on a machine is permitted to sign with the corresponding private key. Permission to invoke signing must still be controlled by the KMS/HSM, operating system, provider, or signing service.

Conversely, a KMS policy allowing a principal to call `sign` does not replace certificate and PKI usage validation. Enforce simultaneously:

1. Authorization: does the caller have permission to invoke the operation on this key ID?
2. Key policy/algorithm constraints: is the key permitted for that operation and algorithm?
3. Certificate validation: are the certificate, trust chain, validity period, KeyUsage/EKU, and identity valid?

## 9. Contextual and tenant-based access permissions

In multi-tenant systems, checking permissions on the key ID alone can be insufficient. Requests must be bound to data context to avoid exercising a valid decrypt permission on another tenant's data.

Attributes that can be bound include:

- Tenant ID or customer ID.
- Environment such as production or staging.
- Application ID and authenticated workload identity.
- Data classification or purpose.
- Encryption context/AAD accompanying the ciphertext.
- Resource path or data type.
- Time, call source, and approval status.

For example, a record processing service may only call `decrypt` when the key belongs to the corresponding tenant and the encryption context has a tenant ID matching the record. Encryption context must be authenticated by cryptographic mechanisms such as AEAD or bound by the KMS per service semantics; merely adding an unauthenticated metadata field is insufficient.

Do not let callers arbitrarily pick key ID, tenant, or context without authorization checks. The server must derive scope from authenticated identity and business data, then check policy before executing operations.

## 10. Provisioning and revoking usage permissions

A permission provisioning workflow should include these steps:

1. **Identify need:** application or team states key ID/purpose, needed operations, data, and duration.
2. **Verify owners:** identify the key owner and workload owner.
3. **Assess scope:** specify principal, operation, environment, tenant, and conditions.
4. **Approve:** require independent approval for broad decrypt, critical signing, export, or policy modifications.
5. **Provision:** update IAM/key policy or create a scoped grant.
6. **Test:** confirm allowed operations succeed and out-of-scope operations are denied.
7. **Track:** record grant, approver, timestamp, permissions, and purpose.
8. **Review/revoke:** remove permissions when workloads change roles, decommission, or expire.

Temporary permissions should have TTLs and auto-revocation mechanisms. Long-term permissions must be reviewed periodically, especially decrypt, sign, export, and policy-management permissions.

When revoking permissions, account for propagation delay, issued tokens or grants, authorization caches, and active sessions. Do not claim permissions took effect instantaneously if the platform has propagation latency. For emergencies, have mechanisms to disable the key or block the principal at the enforcement layer, and verify the backend applied the change.

## 11. Illustrative policy template

The template below illustrates permission concepts at a logical level. This is not the syntax of a specific KMS provider:

~~~yaml
key_id: payments-signing-v3
purpose: invoice-signing
default: deny

principals:
  - id: service:invoice-api
    allow:
      - sign
    conditions:
      environment: production
      algorithm: SHA256withRSA
      purpose: invoice-signing

  - id: service:invoice-verifier
    allow:
      - get-public-key
      - verify
    conditions:
      environment:
        - production
        - staging

  - id: group:key-auditors
    allow:
      - view-metadata
      - view-audit-events

administration:
  allow:
    - rotate: group:key-operators
    - change-policy: group:security-admins
    - destroy: group:security-admins
  require_approval:
    - change-policy
    - destroy
~~~

The template demonstrates the principle: invoice API can sign, verifier can only verify, auditors can only view metadata/logs, and administration permissions are assigned to separate groups. In real implementations, map principals to authenticated identities, define condition evaluation behavior, and use policy syntax supported by the KMS/HSM.

## 12. Monitoring and auditing key usage

Audit logs must show who requested which operation on which key, at what time, and with what outcome. Commonly useful fields:

- Authenticated principal or workload identity.
- Key ID and key version.
- Operation: encrypt, decrypt, sign, verify, wrap, unwrap, export, or admin action.
- Timestamp, caller source, request ID, and environment.
- Appropriately masked or canonicalized context/tenant.
- Allow/deny decision and policy reason at a level that does not disclose sensitive data.
- Grant or approval ID if the operation requires approval.

Do not log plaintext, private keys, DEKs, passwords, tokens, or full requests containing secrets. Audit logs should be protected from modification, have dedicated read permissions, and be shipped to an independent monitoring system.

Monitor for anomalous signals:

- A principal suddenly calling `decrypt` or `sign` at elevated frequency.
- A workload requesting another tenant's key.
- Repeated policy denials or attempts on out-of-scope key IDs.
- Export, policy update, or destroy permissions used outside change schedules.
- A key called from an environment or identity never seen before.
- Grants persisting longer than expected duration or unrevoked.

Audits are valuable only with review and response workflows. Configure alerts by risk level, investigate events, retain evidence, and update policies when excess permissions are discovered.

## 13. Common mistakes

**Granting permissions on the entire key store.** An application needs only one key yet can read every alias or invoke every operation. Restrict by key ID, purpose, and operation.

**Giving applications administrative permissions for deployment convenience.** Business applications typically do not need to create, export, grant, modify policies, or destroy keys. Separate data plane and control plane.

**Assuming a secret alias is authorization.** An alias is only a lookup name. Knowing an alias should never suffice to use a key; the system must authenticate callers and check policies.

**Assuming KeyUsage replaces IAM.** KeyUsage/EKU constrains certificate purpose in PKI, not which processes are permitted to call a private key.

**Allowing overly broad decrypt.** Decrypt permissions can expose all data protected by the key. Restrict by tenant, resource, context, and workload; consider separating keys.

**Allowing private key export by default.** Export creates copies of key material outside the protection boundary. Permit only when an approved need, secure transport, and secure storage process exist.

**Failing to revoke old grants.** Workloads change roles or shut down while permissions remain. Review permissions alongside identity and asset lifecycles.

**Trusting client-side authorization.** Permission checks only in the UI or client code can be bypassed. Enforce policies at the KMS/HSM or a trusted server-side service.

**Not testing permissions after policy changes.** New policies might inadvertently broaden or block operations. Test both allow and deny cases before deployment.

## 14. Use key permission implementation checklist

- [ ] Every key has a clear owner, purpose, algorithm, version, and classification.
- [ ] Principals are authenticated with trusted identities; self-asserted caller names are not used.
- [ ] Permissions are granted strictly by required key ID, operation, environment, and tenant.
- [ ] Default deny; grant only minimum operations.
- [ ] Data plane is separated from control plane.
- [ ] Export, grant, policy change, disable, and destroy permissions are controlled separately.
- [ ] Appropriate RBAC/ABAC/ACL is used and policy evaluation order is verified.
- [ ] Dual control or independent approval exists for high-risk operations.
- [ ] Authorization is enforced at a trust boundary, not solely on the client.
- [ ] X.509 KeyUsage/EKU is validated separately from IAM/KMS authorization.
- [ ] Temporary permissions have TTLs; long-term permissions are reviewed periodically.
- [ ] Audit logs record principal, key ID, operation, outcome, and approval without containing key material.
- [ ] Allow, deny, revocation, policy propagation, and emergency scenarios have been tested.

Use key permission defines who is allowed to perform which operation on a key in a specific context. When permissions are bound by identity, key ID, purpose, operation, and tenant, applications hold only the capabilities needed to fulfill their tasks. Combining least privilege, separating usage from administration, controlling export, and independent auditing reduces key exposure risk as well as limits impact when a workload is compromised.
