# SSH Certificates, Principals, and Differences from X.509 Certificates

SSH typically authenticates servers using host keys and users using public keys. As the number of servers, users, and workloads grows, distributing individual public keys to every client or every account becomes difficult to manage. SSH certificates solve the trust distribution problem by allowing a Certificate Authority (CA) to sign a certification over a public key along with identity, principals, validity periods, and usage constraints.

SSH certificates can be used for both authentication directions:

- **User certificate:** certifies a user's or workload's public key so an SSH server can verify it upon login.
- **Host certificate:** certifies a server's host key so an SSH client can verify the server's identity.

In the OpenSSH ecosystem, SSH certificates have their own format and rules. They are not X.509 certificates, do not use X.509 ASN.1/DER encoding, and do not automatically participate in TLS PKI. Both certificate types rely on digital signatures and public keys, yet differ in trust models, data fields, principal selection, revocation mechanisms, and usage contexts.

This lesson explains how an SSH CA signs certificates, the meaning of principals, user/host validation, validity and revocation management, and key differences from X.509. The content focuses on general security principles, independent of programming languages and deployment platforms.

## 1. Why Does SSH Need Certificates?

In traditional public-key authentication, a server typically must know which public keys may log in to which accounts. Clients also need to store server host keys or have a reliable host-key verification mechanism.

At small scale, managing individual public keys can be done manually. In environments with hundreds of servers, multiple operational teams, automated accounts, and rapidly changing workloads, updating individual key lists introduces several problems:

- When a user changes or loses a device, the old public key must be removed from many servers.
- A newly provisioned server must be recognized by many clients.
- Key lists can be copied, forgotten, or updated inconsistently.
- It is difficult to tell who owns a key, what purpose it was issued for, and until when it remains valid.
- Revoking a key may require configuration changes in many places.

SSH certificates allow servers or clients to trust a configured SSH CA. The CA signs a certificate for a public key together with required attributes. The verifier checks the CA signature, validity window, principals, and local policy. When a key or certificate is no longer accepted, the organization can revoke or remove trust through a centralized management mechanism.

### Direct Public Keys vs. SSH Certificates

| Aspect | Directly Installed Public Key | SSH Certificate |
|---|---|---|
| Trust evidence | Public key listed in configuration or account | Signature of a trusted SSH CA |
| Distribution | Must distribute key to every verifier | Distribute certificate and configure trust for CA |
| Identity | Usually tied to account or external record | Can carry key ID and valid principals list |
| Expiration | Typically depends on admin removing the key | Has explicit start and end timestamps |
| Revocation | Remove key from all installed locations | Can use a central revocation list such as KRL |
| Scalability | Tends to produce fragmented configurations | Supports centralized management through the CA |

Certificates do not eliminate the need to manage identities, private keys, and authorization. They provide a more structured way to distribute trust evidence.

## 2. SSH CA and Trust Model

An SSH CA is a key pair used to sign certificates. The CA's public key is installed or configured as a trust anchor on the verifying side. The CA's private key must be strictly protected because anyone controlling that key can issue certificates accepted by parties trusting the CA.

General model:

~~~text
             Identity Issuance System
                       |
             Verify user/workload
                       |
                       v
                  SSH CA
               (private key)
                       |
              Sign public key with
              principals and limits
                       |
                       v
                SSH certificate
                       |
          +------------+------------+
          |                         |
          v                         v
    SSH client                 SSH server
  trusts host CA             trusts user CA
          |                         |
  verify host cert           verify user cert
~~~

In deployments, one CA can be used for user certificates and a separate CA for host certificates. This separation limits blast radius: a user CA cannot inadvertently certify server host identities, and vice versa.

### SSH CA Does Not Equal X.509 CA

An SSH CA public key is trusted directly via SSH configuration. SSH certificates do not by default feature an X.509 issuer chain of root and intermediate CAs. Organizations may still build external CA governance hierarchies, but the standard SSH certificate format does not provide an equivalent X.509 path-validation model.

Verifiers must know which CA is trusted for which specific purpose. Installing a public CA without restricting principals and usage scope can expand trust overly broadly.

## 3. Structure of an SSH Certificate

An OpenSSH SSH certificate is a binary data structure in SSH wire format. It carries the subject's public key, descriptive certificate fields, and the CA's signature.

Important fields include:

| Field | Meaning |
|---|---|
| Nonce | Random value embedded in the certificate structure |
| Public key | User's or host's certified public key |
| Serial | Certificate identifier within the CA's scope |
| Type | Distinguishes user certificate from host certificate |
| Key ID | Label assigned by the issuer for identification or auditing |
| Valid principals | List of principals the certificate is issued for |
| Valid after | Timestamp when the certificate becomes valid |
| Valid before | Timestamp when the certificate expires |
| Critical options | Mandatory conditions or restrictions that must be understood |
| Extensions | Capabilities granted to the certificate per SSH definitions |
| Reserved | Format-reserved field |
| Signature key | Public key of the CA that signed the certificate |
| Signature | CA signature over the certificate contents |

SSH certificates do not have X.509 Subject, Issuer, Subject Alternative Name, Basic Constraints, or Extended Key Usage fields. Some ideas appear similar, such as principals or certificate types, yet their semantics and verification rules differ.

### Certificate Signature and Proof of Private-Key Possession

The CA signature confirms the CA signed the certificate contents. It does not prove the party currently connecting holds the corresponding private key.

In SSH authentication, the authenticated party must still prove control over the private key corresponding to the certificate's public key via an SSH protocol signature. The verifier checks the certificate and then checks proof of key possession within the authentication session.

Therefore, distinguish:

- **CA signature:** proves the certificate was signed by a trusted CA.
- **Proof of possession:** proves the connecting peer can use the corresponding private key.

If only the CA signature were checked without proof of key possession, someone holding merely a copy of the certificate could be mistaken for the legitimate subject.

## 4. User Certificates and Principals

A user certificate authenticates a user or workload when connecting to an SSH server. The valid principals field lists the principal names for which the certificate was issued.

A principal is an identifier used in SSH authentication policy. It may correspond to a login account name, a role name, or an identifier governed via an authorized principals list.

For example, a user certificate may carry the principals:

~~~text
ops-alex
release-operator
~~~

The server must enforce policy to determine which principals may log in to the target account. Depending on configuration, the principal may be matched against the account name or against an authorized principals list for that account.

### Principals Are Not Automatically OS Accounts

A principal is a value inside a certificate. It does not automatically create an account, grant administrative rights, or replace the server's authorization policy.

| Principal in Certificate | Target Account | Decision |
|---|---|---|
| build-agent | build-agent | May be allowed if all other checks pass |
| release-operator | deploy | Allowed only if policy maps it explicitly |
| auditor | root | Not automatically allowed; requires dedicated policy |

A principal sharing the name of a privileged account does not mean the certificate holder may access that account. Verifiers must check CA, principal, validity window, certificate options, and account policy.

### Key ID and Principal Differ

Key ID is a label set by the issuer to aid identification, tracking, or auditing of the certificate. Principal is the value used during authentication and login authorization matching.

Do not use Key ID as the sole evidence to grant permissions. Key ID can be a descriptive name, ticket ID, or administrative value; it replaces neither principals nor the CA signature.

## 5. Host Certificates and Server Principals

A host certificate certifies the public host key of an SSH server. The client trusts a host CA and verifies the server certificate presented during connection.

Host certificate principals are typically hostnames or DNS names clients use to connect. Examples:

~~~text
ssh-gateway.example.net
db-primary.example.net
~~~

When a client connects to a hostname, it must verify that a principal in the host certificate matches the target name per policy. A certificate signed by a trusted CA whose principals do not match the target name must still be rejected.

### Why Are Host Certificates Useful?

- New servers can be verified via a CA already installed on clients.
- When host keys are rotated, the CA can issue new certificates without distributing every new host key to every client.
- A server can have multiple DNS names managed in its principal list.
- Replacing a server does not necessarily require every client to manually accept a new key.

### Host Certificates Do Not Bypass Name Verification

The CA signature confirms the CA signed the certificate. Principals define which hostnames the certificate is allowed to represent. Clients must still verify that the name requested by the user or application falls within valid principals.

Never accept a host certificate solely because its CA signature is valid. If every host certificate from a CA is accepted for any hostname, a server issued an incorrect identity could impersonate another server.

## 6. SSH Certificate Validity Periods

SSH certificates carry two timestamps:

- `valid after`: start of validity.
- `valid before`: end of validity.

Verifiers must check that the current time falls within the interval permitted by the certificate. Not-yet-valid or expired certificates must be rejected per policy.

Short validity periods reduce the exposure window when a certificate or private key is leaked. For example, a user certificate issued for an operational session can have a much shorter lifetime than the user's account lifespan.

### Clock Management Is Required

If a server or client clock is wrong, a certificate may appear not yet valid or expired despite real wall-clock time. Systems must synchronize clocks, monitor drift, and define clear clock-skew handling.

Do not extend lifetimes indefinitely just to avoid clock errors. If tolerance margins exist, bound them and apply them consistently.

## 7. Critical Options and Extensions

SSH certificates can carry critical options and extensions to constrain or grant capabilities for the authenticated session.

### Critical Options

Critical options carry conditions that the verifier must understand and enforce. If an unsupported critical option or one that cannot be safely interpreted is encountered, the verifier must reject the certificate rather than ignoring that restriction.

Common OpenSSH restriction examples:

- `source-address`: restricts source addresses permitted to use the certificate.
- `force-command`: restricts the login session to a specified command.

These options can reduce a certificate's privileges. They must be checked during verification and must not be disabled by other configuration.

### Extensions

Extensions represent capabilities granted to a user certificate. Some OpenSSH examples:

- `permit-pty`: allows allocating a pseudo-terminal.
- `permit-port-forwarding`: allows port forwarding.
- `permit-agent-forwarding`: allows SSH agent forwarding.
- `permit-X11-forwarding`: allows X11 forwarding.
- `permit-user-rc`: allows processing user-specific startup logic per the corresponding mechanism.

Grant these capabilities following least privilege. If a workload only needs to execute a single remote command, do not grant terminal allocation, agent forwarding, or tunneling unnecessarily.

### Do Not Confuse Critical Options and Extensions

Critical options impose conditions that must be understood. Extensions describe granted capabilities or permissions per SSH definitions. They are not X.509 extensions, even though both use the word "extension".

Systems must clearly define the supported set of options, how invalid values are handled, and behavior when unrecognized fields appear. Never interpret an unrecognized field as permission granted.

## 8. Configuring CA Trust for User Certificates

An SSH server must know which CAs are accepted to verify user certificates. CAs can be configured in trust stores or corresponding SSH authentication settings.

Upon receiving a user certificate, the server must check:

1. The certificate is signed by a trusted user CA.
2. The certificate type is user certificate.
3. The certificate is within its validity window.
4. Principals match the target account or authorized principals list.
5. Critical options are understood and enforced.
6. Extensions do not grant unnecessary privileges.
7. The certificate or key has not been revoked.
8. The connecting user proves control of the corresponding private key.
9. Account and authorization policies permit subsequent actions.

### Authorized Principals Lists

Servers can use dedicated principal policies to decide which principals may log in to an account. This decouples CA-signed identities from local account names.

For instance, a `release-operator` principal may be permitted access to the `deploy` account while denied access to system-admin accounts. Mappings must be governed explicitly and audited.

Avoid using one broad principal list across all accounts. Each account or account group should have scope tailored to its duties.

## 9. Configuring CA Trust for Host Certificates

SSH clients must trust a host CA to verify host certificates. When connecting, the server presents its host certificate and proves control of the host private key.

The client must check:

- Is the CA signing the host certificate in the trusted CA list for host authentication?
- Is the certificate of the correct host certificate type?
- Does a principal match the target hostname?
- Is the certificate currently valid?
- Has the certificate or host key been revoked?
- Does the handshake signature prove control of the host private key?

Host CAs should be distributed over an independent administrative channel with change control. Never add a new CA solely based on a prompt or notice received over the very SSH connection being verified.

## 10. Revoking SSH Certificates

SSH certificates have validity periods, yet expiration does not solve every incident. If a private key is leaked, personnel leave the organization, or a server is compromised, the organization may need to revoke a certificate prior to expiration.

OpenSSH supports Key Revocation Lists (KRLs) to represent revoked keys or certificates. KRLs can be distributed to servers or clients performing revocation checks.

General revocation workflow:

1. Identify the affected certificate or key by CA, serial, key ID, or fingerprint per management records.
2. Confirm the incident and scope of impact.
3. Place the certificate or key into the revocation mechanism in use.
4. Distribute the KRL or update revocation configuration across verifying parties.
5. Verify that enforcement points received the update.
6. Revoke or replace related identities, keys, and certificates.
7. Record timestamp, reason, and remediation outcome.

### KRL Is Not X.509 CRL

KRL is a revocation mechanism in the OpenSSH ecosystem. It is not an X.509 Certificate Revocation List (CRL) and does not share the same structure or distribution workflow. The SSH certificate model also lacks a universally built-in OCSP equivalent like X.509 PKI.

Therefore, do not assume SSH systems automatically check OCSP merely because the organization deployed OCSP for TLS certificates. Configure, distribute, and monitor SSH revocation separately.

### Revoking a CA

If an SSH CA's private key is compromised, all certificates signed by that CA become suspect. In that scenario, revoking individual leaf certificates may be insufficient. The organization must remove the affected CA from trust points, create a new CA, reissue certificates, and verify all participating parties have updated.

## 11. Comparing SSH Certificates and X.509 Certificates

Both certificate types use digital signatures to bind public keys to identifying metadata, but they differ substantially in structure and ecosystem.

| Criterion | SSH Certificate (OpenSSH) | X.509 Certificate |
|---|---|---|
| Primary ecosystem | SSH authentication | TLS, PKI, digital signing, and diverse identity systems |
| Format | SSH binary wire structure | ASN.1, typically DER-encoded; can be PEM-wrapped |
| CA trust | SSH CA public key trusted directly | Trust anchor and path validation via issuer/intermediates |
| Identity | Principal list and key ID | Subject, SAN, and related fields |
| Certificate type | User or host | No identical user/host type model; purpose bound via extensions and policies |
| Validity | Valid after / valid before | Not Before / Not After |
| Usage constraints | SSH critical options and extensions | Key Usage, EKU, Basic Constraints, Name Constraints, and policies |
| Common revocation | OpenSSH KRL and CA/key management | CRL, OCSP, and other status mechanisms |
| Proof of key possession | SSH authentication/key exchange protocol | TLS CertificateVerify or corresponding signing/auth protocol |
| Usage context | SSH client/server | TLS endpoints, PKI apps, document signing, and other protocols |

### Differences in Trust Paths

X.509 supports building a certification path from a leaf certificate through one or more intermediate CAs to a trust anchor. Verification can evaluate Basic Constraints, Name Constraints, policies, signatures, and status.

SSH certificates in the OpenSSH model are typically verified directly against a configured CA public key. The certificate carries the CA signature and principal details, but does not provide an X.509 issuer/intermediate chain for path validation in the same way.

### Differences in Identifiers

X.509 typically uses SANs to express DNS names, IPs, emails, URIs, and other identifiers. SSH certificates use principal lists scoped to user or host context.

SSH principals are not X.509 SANs. Do not copy an X.509 SAN mapping rule directly onto SSH without considering login semantics, hostnames, and account policies.

### Differences in Purpose

SSH certificates primarily support peer authentication in the SSH protocol. X.509 is used more broadly for TLS and many PKI applications. An SSH certificate cannot be fed into a TLS handshake as an X.509 certificate; likewise, an X.509 certificate is not automatically accepted by SSH as an SSH certificate.

## 12. Can the Same Key Pair Be Used for Both SSH and X.509?

Technically, certain public key types can be represented or converted across storage formats. However, the ability to represent the same algorithm or key pair does not mean the two certificates share semantics or should share a lifecycle.

Risks of sharing keys:

- An incident in one system can impact multiple protocols.
- Difficult to bound usage purpose and scope.
- Revocation or rotation may require coordinating multiple systems.
- Permissions to access the private key may become broader than either protocol needs.
- Logs and investigations struggle to determine in which context a key was used.

Prefer dedicated private keys per purpose or security boundary. If a special reason exists to reuse a key, assess blast radius, access permissions, algorithm policies, and revocation workflows before approving.

## 13. Lifecycle Management for User and Host Certificates

SSH certificates must be managed from request creation through expiration or revocation.

### User Certificate Lifecycle

1. Verify user or workload identity.
2. Determine target account and permitted principals.
3. Generate or select a key pair per policy.
4. CA signs the user certificate with short lifetime and least privilege.
5. Distribute the certificate to the issued subject.
6. Server verifies CA, principal, validity, options, and proof of key possession.
7. Renew or reissue before expiration.
8. Revoke upon key exposure, user departure, or permission changes.

### Host Certificate Lifecycle

1. Register hostname and server owner.
2. Verify the server or workload is authorized to claim that name.
3. Generate host key pair and protect the private key.
4. CA signs host certificate with principals matching permitted hostnames.
5. Distribute host certificate and host CA trust config to clients.
6. Client verifies CA, hostname, validity, and proof of host-key possession.
7. Rotate keys/certificates upon server replacement or schedule.
8. Revoke certificate or CA during incidents.

User and host certificates should have separate profiles, CAs, and issuance policies when risk boundaries differ. This prevents a user certificate issuance workflow from inadvertently having authority to mint host identities.

## 14. Protecting the SSH CA and Private Keys

The SSH CA is a critical trust anchor. If the CA private key is compromised, an attacker can forge certificates accepted by parties trusting that CA within configured scope.

Protections:

- Keep the CA private key inside an appropriate protected boundary and restrict authorized operators.
- Separate certificate request rights from approval rights and signing rights.
- Require identity and principal verification prior to signing.
- Separate user CA and host CA when usage scopes differ.
- Use appropriate certificate lifetimes; avoid overly long validity windows.
- Log serial, key ID, principals, validity, requester, and approver.
- Inventory CAs trusted on servers and clients.
- Maintain emergency procedures to replace the CA, revoke certificates, and distribute new configs.

Never distribute the CA private key to end servers or clients. End parties need only the CA public key to verify signatures.

## 15. Authorization After SSH Authentication

A valid certificate only confirms the key and principal satisfy authentication criteria. It does not automatically grant all privileges on the server.

After authentication, enforce:

- Target account permissions.
- Command or shell execution rights.
- Terminal usage permissions.
- Port, agent, or X11 forwarding permissions.
- Source connection restrictions if required.
- Resource access rights and administrative operations.

For instance, a user certificate carrying principal `backup-reader` may be allowed to run a backup-reading job yet barred from opening an interactive shell or deleting data. Restrictions must be configured server-side and evaluated alongside certificate critical options/extensions.

Do not rely on principal names like `admin` or `operator` to grant unconditional permissions. Permissions must originate from managed policy bound to accounts, actions, and resources.

## 16. Common Mistakes When Deploying SSH Certificates

| Anti-Pattern | Risk | Remediation |
|---|---|---|
| Installing one broad CA for all purposes | CA can issue both user and host identities out of scope | Separate CAs and restrict where trusted |
| Skipping principal checks | Valid certificate may log into the wrong account | Match principals against allowed accounts/policies |
| Treating Key ID as verified identity | Admin label used as authorization basis | Use principals and standard authentication proof |
| Ignoring certificate validity | Old certificates remain accepted | Check valid after/before and synchronize clocks |
| Issuing overly long certificate lifetimes | Extends abuse window if key leaks | Use appropriate lifetimes and automate renewal |
| Not distinguishing user and host certificates | Certificate used in wrong role | Check certificate type and matching profile |
| Trusting host certificate without checking hostname | Another server can impersonate target name | Match principal against requested hostname |
| Granting unnecessary forwarding rights | Expands lateral movement capability | Grant only required extensions |
| Ignoring unrecognized critical options | Fails to enforce mandatory constraints | Reject certificates with unsupported critical options |
| Not distributing KRLs | Revoked certificates remain accepted | Update and monitor revocation mechanisms at all verifiers |
| Treating SSH CA like an X.509 root CA | Confuses formats and path validation | Use exact trust configuration for each protocol |
| Sharing SSH and TLS keys without assessment | Incidents or access bleed across protocols | Separate keys by purpose and security boundary |
| Assuming all CA-signed certs carry admin rights | Authentication confused with authorization | Enforce separate account and action policies |

## 17. Illustrative Scenario: Granting SSH Access to an Operations Team

An organization has an operations team needing access to many servers. Instead of installing every operator's public key on every server, the organization establishes separate user and host CAs.

~~~text
Personnel Identity
       |
       v
Verification and Approval Workflow
       |
       v
User CA
       |
       | signs public key with principals,
       | validity, and constraints
       v
User Certificate
       |
       v
SSH Server
       |
       +--> Verify CA and validity
       +--> Match principal against account
       +--> Check KRL and critical options
       +--> Verify private-key possession
       +--> Enforce account permissions
~~~

Workflow:

1. Users authenticate via the organization's identity system.
2. The certificate issuance system assigns principals `ops-reader` or `release-operator` per approved roles.
3. The CA signs the user's public key with a short lifetime and required permissions.
4. SSH servers trust the user CA and permit only configured principals for target accounts.
5. Upon connection, servers verify the certificate, revocation status, and proof of private-key possession.
6. Command execution or resource access permissions are enforced per account and policy.
7. When a user leaves the team, the organization stops issuing new certificates, revokes existing certificates per mechanism, and removes associated privileges.

Clients can also trust the host CA to verify server host certificates. As a result, rotating host keys is managed through the CA without distributing individual new host keys to all users.

## 18. SSH Certificate Deployment Checklist

**CA and Trust**

- [ ] User CA and host CA have clearly defined scopes of use.
- [ ] CA public keys are distributed through a trusted administrative channel.
- [ ] CA private keys are protected and signing rights are restricted.
- [ ] Servers and clients trusting each CA are inventoried.

**User Certificates**

- [ ] Principals are issued based on verified identities and roles.
- [ ] Target accounts have explicit principal policies.
- [ ] Certificates have appropriate validity periods.
- [ ] Critical options and extensions grant only necessary permissions.
- [ ] Servers check certificate type, CA, principals, validity, and revocation.
- [ ] Servers verify proof of private-key possession.

**Host Certificates**

- [ ] Principals contain permitted hostnames.
- [ ] Clients verify target hostname against principals.
- [ ] Host CA trust is established independently of the connection being verified.
- [ ] Host keys and private keys are protected and rotated under control.

**Revocation and Operations**

- [ ] Procedures exist to generate and distribute KRLs or equivalent revocation mechanisms.
- [ ] All enforcement points receive revocation updates.
- [ ] System clocks are synchronized.
- [ ] Logs capture serial, key ID, principals, CA, and decisions.
- [ ] Incident procedures cover compromised user keys, host keys, or CA keys.
- [ ] Plans exist to replace CAs and reissue certificates when trust anchors are compromised.

**Authorization**

- [ ] Principals are not automatically treated as accounts or administrative privileges.
- [ ] Access permissions are bounded by account, action, and resource.
- [ ] Terminal, port forwarding, or agent forwarding are omitted unless required.
- [ ] Permissions are reviewed when users or workloads change roles.

## 19. Key Principles to Remember

An SSH certificate is a certification signed by an SSH CA over a public key, accompanied by principals, certificate type, validity period, and usage constraints. User certificates serve to authenticate users or workloads to servers; host certificates serve to authenticate servers to clients. Principals are critical inputs for identity matching, yet they do not by themselves grant accounts or access permissions.

SSH and X.509 certificates both rely on digital signatures, yet belong to distinct models. OpenSSH SSH certificates use SSH binary structure, direct CA public-key trust, and revocation mechanisms like KRL; X.509 uses ASN.1/DER, subject/SAN, certification paths, and status mechanisms such as CRL/OCSP. Systems must implement the exact mechanics of each protocol, protect CAs, verify principals and proof of private-key possession, and enforce least-privilege authorization post-authentication.
