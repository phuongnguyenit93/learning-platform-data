# Protecting Signing Keys with Secrets Vaults, KMS, or HSM

JWT signing keys are a core security asset of the token issuer. If a private key or HMAC secret is leaked, an attacker can forge tokens that will be accepted by every verifier trusting that key. Storing keys in configuration files or environment variables is therefore typically insufficient for production systems. Storage, usage permissions, signing operations, auditing, backups, rotation, and revocation must be designed as a unified process.

This lesson belongs to the **Keys and JWKS** chapter of the **Security - JSON Web Token (JWT)** module. It focuses on secrets vaults (Secrets Manager/Vault), key management services (KMS), and hardware security modules (HSM), applicable to security systems generally, independent of programming language and framework.

## 1. Objectives and Protection Boundaries

After this lesson, the reader will be able to:

1. Distinguish the roles of a secrets manager, KMS, and HSM.
2. Select storage and usage models suited to HMAC, RSA, EC, or OKP keys.
3. Design a JWT signing service where private keys never leave the KMS/HSM.
4. Restrict permissions for signing, key administration, export, rotation, and deletion.
5. Establish auditing, backup, disaster recovery, and incident response workflows for compromised keys.
6. Identify JOSE integration errors such as signing the wrong signing input, double-hashing, or mishandling ECDSA signature formats.

The protection goal is not merely **keeping key bytes unreadable**. The system must also prevent unauthorized identities from invoking signing operations, prevent tampering with algorithm configurations, detect anomalous usage, and ensure verifiers identify the right active public key version.

## 2. Why Do JWT Signing Keys Need Special Protection?

With JWS, the issuer signs the signing input constructed from the protected header and payload. The verifier uses the corresponding key to validate the signature. If a signing key is compromised:

- An attacker can mint JWTs with arbitrary issuer, subject, audience, scopes, roles, or other claims.
- Forged tokens pass signature verification on every verifier still trusting the corresponding public key or secret.
- With HMAC, any party holding the secret for verification can also compute valid MACs.
- If a private key is shared across multiple issuers, tenants, or environments, the compromise spreads across all of those domains.
- Rotating user passwords or revoking a single JWT does not remediate a compromised private key.

Impact depends on the **key's trust scope**. A key signing only internal tokens with a narrow audience has a different blast radius than a key signing tokens consumed by hundreds of APIs. Keys should therefore be scoped appropriately by issuer, environment, purpose, and token class.

## 3. Distinguishing Secrets Manager/Vault, KMS, and HSM

These three components are often used together, yet they address different layers.

| Component | Primary Role | How Applications Use It | Limitations to Understand |
| --- | --- | --- | --- |
| **Secrets Manager / Vault** | Stores, distributes, and controls access to secrets such as API credentials, passwords, tokens, certificates, or sometimes private keys. | Fetches secrets via API/agent after workload identity authentication; some products support signing or KMS/HSM integration. | If an application reads plaintext secrets, those secrets can appear in memory or be extracted if the process is compromised. Not every vault offers non-exportable signing. |
| **KMS (Key Management Service)** | Manages key lifecycle and usage policies; exposes APIs for encryption, decryption, signing, verification, wrapping, or unwrapping depending on the product. | Invokes cryptographic operations via API using an authorized workload identity. | Capabilities, key types, algorithms, exportability, and hardware guarantees vary by provider. |
| **HSM (Hardware Security Module)** | Generates and executes cryptographic operations within a protected hardware boundary; enforces access controls and key material protection per device design. | Accessed via API, library, protocol, or a KMS sitting in front of the HSM. | An HSM does not solve issuer binding, JWT claims, application authorization, system-wide rotation, or security of calling services. |

A KMS may be backed by an HSM underneath. Thus, KMS and HSM are not necessarily mutually exclusive: the KMS often provides the management/API layer, while the HSM provides the execution boundary and key material protection.

**A Vault is not an HSM.** A vault product may store encrypted secrets in a database and decrypt them when issuing to an application; an HSM can hold non-exportable private keys and sign inside hardware. Some systems combine both.

## 4. Choosing a Model by Key Type

| JWT Key Type | Protection Requirement | Commonly Suitable Model |
| --- | --- | --- |
| HMAC (HS256, HS384, HS512) | Single shared secret for both signing and verification. | Secrets Manager/Vault or KMS supporting HMAC; tightly limit secret holders or use a non-exportable KMS MAC API. |
| RSA (RS256, PS256, ...) | Private key signs; public key is distributed for verification. | Asymmetric KMS key or non-exportable HSM key; publish public JWK from public components. |
| EC (ES256, ES384, ES512) | Private scalar signs; public point verifies. | KMS/HSM supporting the exact curve and algorithm; verify returned signature format. |
| OKP/EdDSA | Private key signs; public key verifies. | KMS/HSM or specialized vault supporting the exact curve/algorithm; do not assume every service supports Ed25519. |

With asymmetric signatures, verifiers need only the public key. Never distribute private keys to individual APIs just so they can verify JWTs. With HMAC, every verifier needs the secret or permission to call a MAC verification service; every secret holder can mint tokens, requiring tighter trust boundaries.

## 5. Recommended Architecture: Application Calls Signing Service, Private Key Never Leaves KMS/HSM

A typical design:

~~~mermaid
flowchart LR
    A["Token-issuing application"] -->|"Signing request / signing input"| B["JWT signing component"]
    B -->|"Workload identity + key version"| C["KMS API"]
    C --> D["HSM boundary"]
    D -->|"Signature"| C
    C --> B
    B -->|"Compact JWT"| A
    E["Public JWK exporter"] -->|"Public parameters"| F["JWKS endpoint"]
    D -. "Public key / metadata" .-> E
    F --> G["JWT verifiers"]
~~~

In this model:

- The private key is generated or imported into the KMS/HSM per policy and may be marked non-exportable.
- The application authenticates using a workload or service identity; static access keys are not embedded in source code.
- The signing component builds the proper JWS signing input and asks the KMS/HSM to sign with a **specific key version**.
- The KMS/HSM returns the signature; the application assembles the compact JWT and sets the key ID matching the exact key version that signed it.
- The JWKS publisher exports only public parameters, with no private material.

If using a dedicated signing service, business applications can submit token issuance requests according to a contract. The signing service validates the caller, allowed claims, issuer/profile, audience, TTL, and active key before signing. This centralizes policy, though the signing service itself becomes a sensitive component requiring commensurate protection and monitoring.

## 6. Generating and Provisioning Keys

### 6.1. Prefer Generating Keys Inside the KMS/HSM

When supported by the platform, generate private keys directly within the protection boundary:

1. Select key type, size/curve, and algorithm compliant with policy.
2. Instruct the KMS/HSM to create a new key object.
3. Set permitted key usage and algorithm attributes upon creation.
4. Assign a unique version identifier and key ID for the issuer.
5. Extract public parameters to build the public JWK.
6. Verify the public key and run a test sign/verify cycle before activation.

Internal generation ensures private material never transits the application or temporary files. However, confirm whether the product genuinely generates keys inside the HSM or creates them in software and imports them into the hardware.

### 6.2. Importing Existing Keys

Occasionally keys must be imported from another HSM, legacy system, or migration workflow. In that case:

- Use only KMS/HSM-supported import workflows with transport protection such as key wrapping or secure key import.
- Verify origin, fingerprint/public parameters, key type, and ownership prior to import.
- Restrict which humans or services are authorized to perform imports.
- Never store plaintext private keys in temporary directories, build artifacts, logs, or clipboards.
- Verify key policy, usage attributes, and exportability after import.
- Plan destruction or revocation of the source key copy once migration is complete and verified.

Never treat Base64, PEM, or JWK JSON as protection mechanisms. They are merely representation formats.

### 6.3. Assigning Identifiers and Metadata

Each key version should carry governance metadata, for example:

| Metadata | Example | Purpose |
| --- | --- | --- |
| Key resource ID | kms://jwt-prod/issuer-a/signing-key/versions/7 | Exact reference to the key version. |
| Key ID | issuer-a-sign-2026-07 | Identifier in public JWK and JWT header. |
| Issuer | https://id.example.test/issuer-a | Binds key to the issuing party. |
| Algorithm | RS256 | Constrains permitted algorithm. |
| Purpose | JWT JWS signing | Separates purpose from encryption or other signing keys. |
| Environment | production | Prevents mixing test/staging/prod keys. |
| State | staged, active, verify-only, revoked, destroyed | Tracks lifecycle state. |
| Owner / approver | Team or service owner | Operational accountability and approval. |

This metadata can live in a governance registry; it does not all need to be stuffed into the JWK. Avoid putting sensitive details into key IDs or public metadata.

## 7. Storing Private Keys in a Vault vs. Calling KMS/HSM Signing APIs

These two approaches carry different risk boundaries.

### 7.1. Application Fetches Private Key from Vault

~~~mermaid
flowchart LR
    A["Application"] -->|"Authenticate"| V["Secrets Manager / Vault"]
    V -->|"Private key / secret bytes"| A
    A -->|"Signs in-process"| A
~~~

Advantages:

- Simple integration with standard JOSE libraries.
- The application can sign offline or when KMS is unavailable, provided the key was already fetched.
- Vaults can manage versions, leases, access policies, and auditing depending on the product.

Risks:

- The private key/secret enters application memory.
- A compromised process can extract the key or abuse it to sign tokens.
- Memory dumps, crash dumps, debuggers, logs, or telemetry may inadvertently capture secret material.
- Revoking a secret in the Vault does not immediately erase copies cached or downloaded by applications.

If using this approach, harden runtime memory, minimize secret lifetime, suppress sensitive dumps, restrict memory access, and implement mechanisms to rotate/revoke all distributed copies.

### 7.2. Application Calls KMS/HSM to Sign

~~~mermaid
flowchart LR
    A["Application / signer"] -->|"Sign request"| K["KMS API"]
    K --> H["HSM holding private key"]
    H -->|"Signature only"| K
    K -->|"Signature"| A
~~~

Advantages:

- Private keys can remain non-exportable inside the KMS/HSM boundary.
- Permissions are enforced per key resource, version, operation, principal, and policy.
- Signing operations are centrally audited.
- Verifiers need only the public JWK; private keys need not be provisioned to multiple services.

Risks and costs:

- Signing depends on network connectivity and KMS/HSM availability.
- Introduces latency, quotas, payload size limits, and per-request costs.
- The KMS may support only a subset of algorithms or curves.
- Requires matching the signing API's exact input/output data types.
- A compromised service identity with signing permission can still abuse the API even if the private key cannot be exported.

For high-impact production JWT signing keys, the KMS/HSM signing API model generally reduces private material exposure risk compared to distributing plaintext private keys to multiple applications.

## 8. HSM: Hardware Boundaries and Governance

An HSM provides dedicated hardware to generate, store, and perform cryptographic operations. Depending on device class and certification, an HSM can protect key objects, enforce access controls, audit usage, manage backups, and separate administrative roles.

### 8.1. What an HSM Helps Protect

- Private keys are generated inside the device and cannot be exported in plaintext when key policy forbids it.
- Signing operations execute inside the hardware boundary.
- Administrative or recovery actions can require multi-party authorization.
- Key objects can bind usage, algorithm, and exportability attributes.
- Certain HSMs support partitions, clustering, replication, and protected backups.

### 8.2. What an HSM Does Not Automatically Solve

- Does not decide which issuers an application trusts.
- Does not validate JWT issuer, audience, expiration, not-before, or token profile.
- Does not stop an authorized signing application from minting policy-violating claims.
- Does not fully protect against theft of a legitimate service identity.
- Does not automatically synchronize JWKS rotation across all verifiers.
- Does not guarantee backup/restore or multi-region setups are configured properly.

An HSM is a key protection layer. Access policies, operational procedures, calling applications, and JWT trust policies still require dedicated design.

### 8.3. Separating HSM Administrative Roles

For high-assurance deployments, separate duties:

- **Security/key administrator:** manages partitions, key policies, and administrative permissions.
- **Key custodian:** participates in key creation, recovery, or activation workflows per policy.
- **Application operator:** operates the signing service without permission to alter policies or export keys.
- **Auditor:** reads audit records without signing or key-administration privileges.

Some systems enforce quorum or M-of-N approval for sensitive actions—for example, requiring two of three custodians to approve a recovery action. Exact counts and workflows must follow the threat model rather than copying sample numbers blindly.

## 9. Access Control: Who May Sign, Who May Administer?

Never grant permissions solely because an application runs on the same network or host account. Use dedicated workload identities and least privilege.

### 9.1. Separating Permissions

| Permission | Typical Grantee | Notes |
| --- | --- | --- |
| sign | Signing service or token-issuing workload | Scoped strictly to required key version and algorithm. |
| verify | May not need KMS if public keys are distributed; if KMS is used, grant only as needed | For asymmetric keys, verifiers typically verify locally using public JWKs. |
| getPublicKey / export public | JWKS publishing component | Retrieves public material only. |
| createKey | Key administrator or approved automation | Separated from daily signing permissions. |
| importKey | Migration workflow / key custodian | Requires origin validation and key wrapping. |
| rotate / change alias | Key governance workflow | Impacts new tokens and key IDs. |
| disable / revoke | Incident responder or designated administrator | Requires an audited emergency workflow. |
| delete / destroy | Privileged role with approval | Potentially irreversible; verify retention and backups first. |
| setPolicy / manage IAM | Security administrator | Never granted to token-issuing applications. |

### 9.2. Using Workload Identities

A signing service should authenticate to the KMS using an automatically issued workload identity, such as a workload identity, managed identity, service account, or equivalent federation mechanism. Avoid embedding long-lived access keys in source code or configuration files.

Policy constraints can include:

- Specific principals permitted to invoke signing.
- Specific key resources/versions belonging to the corresponding issuer.
- Signing operations only, with no permission to export private material.
- Approved algorithms only.
- Environment, account/project, network, or attestation conditions where supported by the platform.
- Separating application deployment permissions from key-policy modification permissions.

### 9.3. Separation of Duties and Break-Glass

A service developer should not simultaneously have the power to silently create production keys, grant themselves signing rights, alter the JWKS endpoint, and delete audit logs. Privileged actions should require independent approval, thorough logging, and periodic review.

Break-glass access provides time- and scope-bounded emergency privileges when normal workflows cannot handle an incident. It requires strong authentication, documented justification, approval when feasible, real-time alerts, and post-incident review.

## 10. JWT Signing Service and Key Version Management

A secure signer must bind the **exact key version executing the signature** to the key ID placed in the JWT header.

Conceptual workflow:

1. Determine issuer and token profile from configuration or authenticated caller.
2. Validate allowed claims, audience, TTL, scopes, and business constraints.
3. Resolve the active key version from a registry or KMS alias via a consistent flow.
4. Build the protected header with the exact version's algorithm, type, and key ID.
5. Construct the JWS signing input per compact serialization rules.
6. Call the KMS/HSM to sign using the **exact selected key version**.
7. Encode the signature per JOSE rules and assemble the compact JWT.
8. Emit audit metadata without sensitive tokens or secrets.

### 10.1. Avoiding Race Conditions When Aliases Change

An alias such as `jwt-signing-active` might be switched from key version A to B while multiple signing requests are in flight. If the application resolves the key ID from the alias at one moment, then tells the KMS to sign via the alias after the alias shifts, the JWT may carry key ID A while signed by B.

The solution is to resolve the alias into an **immutable resource ID/version** once per signing operation, and use that exact version for both signing and the key ID. Never resolve an alias twice at two separate points.

### 10.2. Example Contract for a Signing Service

Illustrative internal request:

~~~json
{
  "issuerProfile": "customer-access",
  "subject": "account-482",
  "audience": ["orders-api"],
  "scopes": ["orders.read"],
  "expiresInSeconds": 600
}
~~~

A signer should not accept an arbitrary complete JWT from a caller and sign it blindly. It must enforce policy, choose permitted claims, and verify caller authorization. Letting callers specify arbitrary issuer, audience, key ID, algorithm, or expiration turns the signing service into a privileged-token minting oracle.

Responses should return only the JWT or necessary result. Never return private keys, key bytes, or KMS administrative rights to callers.

## 11. Integrating JOSE Algorithms with KMS/HSM Signing APIs

Many implementations fail here despite protecting keys well. KMS/HSM signing APIs and JWS may expect different input/output representations.

### 11.1. Signing the Exact JWS Signing Input

For compact JWS, the signed input is:

~~~text
BASE64URL(UTF8(protected-header))
    + "."
    + BASE64URL(payload)
~~~

Do not sign the raw payload JSON alone, do not sign an already-signed JWT string, and do not re-parse and re-serialize the header/payload before constructing the signing input. Even a single byte difference changes the signature.

### 11.2. Does the API Take a Message or a Digest?

Some KMS/HSM APIs accept raw message bytes and hash internally using the chosen algorithm; others accept a precomputed digest; some require explicitly specifying a prehashed mode. Read the product contract carefully:

- If the API hashes internally, pass the original signing input and select the matching algorithm/hash.
- If the API expects a digest, compute the exact hash once and enable the matching prehashed mode.
- Never pass a precomputed digest into an API that hashes again if standard JWS compatibility is required.
- Never pick an algorithm solely from caller input; the signer must enforce policy.

For example, RS256 is RSASSA-PKCS1-v1_5 with SHA-256. PS256 is RSA-PSS with SHA-256 and JWA-specified PSS parameters, including the defined salt length. Selecting a generic RSA algorithm without specifying the right padding and hash is insufficient.

### 11.3. ECDSA Formats: DER vs. JOSE Differ

Many cryptographic APIs return ECDSA signatures in ASN.1 DER format containing two INTEGERs, `r` and `s`. JWS ES256/ES384/ES512 require fixed-width concatenated signatures:

~~~text
I2OSP(r, n) || I2OSP(s, n)
~~~

Here `n` is the octet length of each component for the curve (for example, 32 bytes for P-256, 48 bytes for P-384, 66 bytes for P-521). If the API returns DER, the JOSE integration layer must properly convert DER into fixed-width `R || S`; verification must similarly understand the format expected by the library/API.

Never Base64url-encode a DER signature directly into a compact JWT. That format does not conform to standard ECDSA JWS.

### 11.4. EdDSA and Support Considerations

Not every KMS/HSM supports Ed25519/EdDSA. Before choosing it, verify:

- The exact curve and algorithm are supported.
- Whether the signing API takes raw messages or prehashes; pure EdDSA cannot arbitrarily be replaced with a prehash workflow.
- Returned signature format matches JOSE expectations.
- The public key can be exported as an OKP JWK with the right curve and parameters.

Never emulate EdDSA using another algorithm or convert keys arbitrarily just to satisfy an API.

### 11.5. Using a JOSE Library as the Normalization Layer

Prefer a maintained JOSE/JWT library, with official KMS/HSM adapters or providers where available. If a custom signer is needed, confine that adapter strictly to converting message/digest/signature formats; never implement RSA, ECDSA, or EdDSA cryptographic primitives yourself.

## 12. Public JWK and JWKS from KMS/HSM

The KMS/HSM holds the private key; verifiers need the public key. The JWKS publisher should:

1. Extract public parameters from a specific key version.
2. Convert them into a JWK with the correct key type and parameters.
3. Assign a key ID matching the version used for signing.
4. Publish appropriate metadata such as `use=sig` and `alg` if required by policy.
5. Never export private members such as RSA `d`, EC/OKP `d`, or symmetric `k`.
6. Publish the new key before the signer switches to the new version.
7. Retain the old public key while verifiers still need to verify older tokens.

For RSA, the public JWK includes key type, modulus, and exponent. For EC, key type, curve, and `x`/`y` coordinates. For OKP, key type, curve, and public key `x`. There is no public counterpart for an HMAC secret; never publish an `oct` JWK containing a secret in a public JWKS.

If a KMS alias switches versions, the JWKS must publish the new version's public key and new key ID. Never update an alias and assume verifiers can deduce the new public key.

## 13. Rotation with KMS/HSM

Rotation may involve creating a new version under the same logical key resource or creating an entirely new key resource. Mechanics depend on the platform; what matters is that the key ID and public JWK identify the exact key material.

Reference workflow:

1. Create key version B with the exact algorithm/usage policy.
2. Fetch public parameters and build JWK B with a new key ID.
3. Publish B in the JWKS alongside A.
4. Wait for verifiers to refresh their JWKS; monitor errors and caches.
5. Switch the signer to version B; each signing operation resolves the exact version.
6. Keep public A verify-only for unexpired A tokens.
7. After the transition window, remove A from the JWKS and forbid signing with A.
8. Disable/destroy private A per retention, backup, and approval policies.

Reference retention mark for the old key:

~~~text
T_remove_old >= T_stop_signing_old
                 + max_token_lifetime
                 + allowed_clock_skew
                 + operational_buffer
~~~

Account for caches, offline consumers, and special token profiles. When a key is compromised, perform emergency revocation instead of waiting out the normal rotation window.

### 13.1. HMAC Rotation

With HMAC, every verifier holding the secret can also mint tokens. If using a KMS MAC API to avoid exporting the secret, verifiers may need to call a MAC verification service or use a different architecture; never assume a public JWKS solves HMAC distribution.

If the secret is provisioned across multiple services:

- Distribute the new version through a secrets manager with per-consumer permissions.
- Use a new key ID and map the exact version.
- Allow verification with both A and B during the transition window if permitted by policy.
- Stop provisioning and delete copies of A once no valid tokens remain.
- Inventory downloaded caches/copies before concluding rotation.

## 14. Auditing and Monitoring Key Usage

The audit trail must answer: **who invoked which operation, on which key version, when, from which workload, and with what outcome?**

Events to monitor:

- Key creation, import, public key export, disabling, enabling, rotation, and destruction.
- Changes to IAM, key policies, aliases, network access, and audit configurations.
- Volume and rate of signing requests by workload, issuer, and key version.
- Off-hours signing, sudden spikes, repeated failures, or calls from unfamiliar identities.
- Quota exceeded errors, algorithm errors, key-state errors, and access-denied events.
- Metadata/JWKS changes and when verifiers pick up new versions.

Avoid logging private keys, secrets, sensitive raw signing inputs, or full JWTs unnecessarily. Log key ID, issuer profile, principal, request ID, algorithm, key version, timestamp, and outcome. If logs capture subjects or claims, apply appropriate personal-data policies.

Audit logs should be protected against modification or deletion by the same principals that hold signing rights. Ship copies to an independent logging/security monitoring system where supported by the architecture.

## 15. Backup, Recovery, and Availability

Not every key requires exportable backups. For non-exportable HSM/KMS keys, backup and replication typically rely on provider-supported mechanisms protected within the trust boundary.

### 15.1. Defining Recovery Requirements

Before deployment, answer:

- If a region or HSM cluster fails, must the issuer continue signing with the same key version?
- Will verifiers still trust the corresponding public key and verify existing tokens?
- Can the key object be restored from backup, or must the system fail over to a new key?
- Which quorum/custodians are needed for recovery?
- If recovery is impossible, can the system switch to a new key and force users to re-authenticate?

### 15.2. Backup and Replication

- Use only backup/replication mechanisms supported by the KMS/HSM.
- Protect backups with key wrapping/encryption and separate restore permissions.
- Separate permissions for creating backups, reading backups, and restoring.
- Control copies across regions, accounts, or standby hardware.
- Never copy plaintext private keys into object storage or file shares as backups.
- Inventory and destroy backups when retention periods expire per policy.

### 15.3. Testing Disaster Recovery

A DR plan is trustworthy only after it has been rehearsed. Test in an appropriate environment:

1. Simulate loss of connectivity to the primary KMS/HSM.
2. Fail over to a replica/standby region.
3. Restore the key object or activate a replacement key version.
4. Verify the signing service uses the right key ID.
5. Verify JWKS updates and verifiers receive the new key.
6. Measure recovery time and inspect audit logs.

Never run restore or deletion drills against live production keys without corresponding procedures and approvals.

## 16. Responding When Keys or KMS/HSM Are Compromised

Incidents may include private key leakage, theft of workload credentials with signing access, KMS administrative compromise, policy tampering, or JWKS endpoint compromise.

High-level playbook:

1. **Triage:** identify the affected key ID/version, issuer, algorithm, tenant, environment, and time window.
2. **Stop ongoing abuse:** revoke workload credentials, disable signing rights or key versions, and isolate compromised principals/endpoints.
3. **Stop verifiers from trusting the key:** broadcast revocation signals, block the key ID, refresh caches, and push emergency JWKS/policy updates.
4. **Replace key:** generate a new key inside a clean trust boundary, publish the public JWK, switch the signer, and test new tokens.
5. **Handle existing tokens:** reject tokens signed by the compromised key per policy; session invalidation and re-authentication may be required.
6. **Investigate:** preserve audit logs, trace access paths, inspect backups, key exports, IAM changes, and configuration changes.
7. **Recover:** reissue workload identities, tighten policies, test verifiers, and monitor for recurrence.
8. **Post-incident review:** document blast radius, determine notifications, and strengthen controls.

Distinguish two incident types:

- **Private key leaked:** the attacker can sign offline outside your system; the corresponding public key must be untrusted.
- **Workload identity with signing rights stolen:** the private key may remain unexported and intact, yet the attacker can call the KMS to sign. Revoke the identity/permissions, audit logs, and evaluate tokens minted during the compromise window.

Non-exportable keys reduce material-theft risk, but do not prevent abuse of the signing API via a compromised principal.

## 17. Anti-Patterns to Avoid

| Anti-Pattern | Consequence | Remediation |
| --- | --- | --- |
| Committing private keys or HMAC secrets to Git | Leaks via history, forks, artifacts, and caches. | Secrets manager/KMS/HSM; if leaked, rotate/revoke even after removing the commit. |
| Putting private keys in environment variables held long-term by processes | Exposed via memory dumps, debugging, process inspection, or logs. | Prefer non-exportable keys and signing APIs; if loading secrets is unavoidable, limit lifetime and harden runtime. |
| Granting KMS administrative privileges to applications | A compromised app can alter policies, create, or delete keys. | Separate signing rights from administrative rights. |
| Sharing one key across multiple issuers/tenants | Compromise in one domain impacts all others. | Isolate keys per issuer, environment, and purpose. |
| Distributing HMAC secrets broadly to verifiers | Every verifier can mint forged tokens. | Prefer asymmetric signatures or verify MACs via a dedicated service. |
| Using aliases without pinning version per signing call | Header key ID can mismatch the actual signing key version. | Resolve version once and use it consistently. |
| KMS signing digest in the wrong mode | Signature breaks JWS format or hashes twice. | Check whether the API expects message vs. digest and exact algorithm. |
| Putting raw ECDSA DER into JWS | Signature violates JOSE fixed-width `R || S` format. | Convert using a trusted JOSE adapter/library. |
| Failing to audit signing operations | Hard to detect anomalous tokens or trace incidents. | Audit by principal, key version, algorithm, and result. |
| Deleting keys without checking backups/retention | Keys may remain recoverable or break required historical verification. | Follow retire/destroy workflows and inventory copies. |
| Believing an HSM eliminates all risks | Compromised valid principals can still abuse signing calls. | Protect workload identities, policies, rate limits, and monitoring. |

## 18. Reference Design Example for a Production Issuer

Suppose an issuer emits `RS256` access tokens for multiple APIs.

**Key governance**

- An asymmetric RSA key is generated inside KMS/HSM.
- The private key is non-exportable.
- Key policy permits only the signing service to call signing operations on the active version.
- Key administrators can create/rotate keys without holding daily token-issuance rights.
- Auditors can read audit logs without signing privileges.

**Token issuance**

- Business applications submit issuance requests containing subject, audience, and scopes.
- The signing service authenticates the caller's workload identity and enforces policy.
- The signer resolves a specific key version, retrieves its key ID, and constructs the protected header.
- The signer builds the JWS signing input and calls KMS/HSM using `RS256`.
- The signer formats the signature into a compact JWT and returns the token.

**Key distribution**

- The public exporter retrieves modulus and exponent for the key version.
- Constructs a public JWK with RSA key type, key ID, signature purpose, and `RS256` algorithm.
- The JWKS endpoint publishes the new public key before the signer switches to the new version.
- Verifiers fetch the JWKS from the trusted issuer and validate signatures and claims.

**Rotation**

- Create version B and publish public JWK B alongside A.
- Wait for verifiers to update caches.
- Resolve the signer to B; every request uses version B and key ID B consistently.
- Retain public A for unexpired A tokens.
- After the acceptance period, remove A from JWKS, disable signing rights, and destroy private A per policy.

This design lets many APIs verify tokens with public keys without receiving private keys or signing permissions.

## 19. Secrets Vault, KMS, and HSM Review Checklist

**Key design**

- [ ] Key type, algorithm, size/curve, and purpose are appropriate.
- [ ] Keys are generated inside KMS/HSM where possible; imports follow protected procedures.
- [ ] Each issuer, tenant, environment, and purpose has clear key scoping.
- [ ] Key IDs map to exact key versions and are never reused.

**Protection and permissions**

- [ ] Private keys/secrets never appear in repositories, artifacts, or logs.
- [ ] Non-exportable keys are preferred for asymmetric KMS/HSM signing.
- [ ] Workload identities replace static credentials.
- [ ] Applications have signing rights solely on required keys/versions.
- [ ] Create/import/export/rotate/destroy and IAM admin rights are separated.
- [ ] Break-glass and separation of duties apply to privileged operations.

**JWT/JOSE integration**

- [ ] Exact original JWS signing input is signed.
- [ ] KMS API message vs. digest behavior is explicitly verified.
- [ ] RSA padding/hash and ECDSA/EdDSA algorithms match JWA.
- [ ] ECDSA DER signatures are converted properly to JOSE `R || S` when needed.
- [ ] Key ID in header matches the exact key version that signed.
- [ ] Public JWKS contains strictly public material.

**Operations**

- [ ] Auditing and anomaly alerting exist for signing operations.
- [ ] Backups/replication and DR workflows are rehearsed.
- [ ] Rotation defines pre-publish, overlap, and retirement clearly.
- [ ] Emergency revocation exists for both keys and workload identities.
- [ ] Backups, caches, and consumers are inventoried upon key destruction.

## 20. Reference Standards

- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): public/private key representation and JWKS.
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518): JWS/JWE algorithms, RSA, ECDSA, and HMAC.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): JWS signing input and signature formatting.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): secure JWT verification requirements and algorithm restrictions.
- [NIST SP 800-57 Part 1 Rev. 5 — Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final): cryptographic key lifecycle management principles.
- [NIST Cryptographic Key Management](https://csrc.nist.gov/projects/key-management): NIST key management guidance and resources.
- [FIPS 140-3 — Security Requirements for Cryptographic Modules](https://csrc.nist.gov/pubs/fips/140/3/final): security requirements for cryptographic modules when systems require evaluation under this standard.

**Remember:** a Vault manages and provisions secrets; a KMS provides key governance and operational APIs; an HSM creates a hardware boundary protecting key material. For production JWTs, restrict signing principals, keep private keys inside KMS/HSM whenever possible, bind key IDs to exact key versions, audit all sensitive operations, and rehearse rotation, DR, and revocation. Non-exportable keys can still be abused via signing APIs if a workload identity is compromised, so protecting usage permissions is just as critical as protecting key bytes.
