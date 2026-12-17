# Subjects Being Authenticated: Users, Devices, Servers, and Services

Certificate-based authentication is not solely for web servers. In a system with Public Key Infrastructure (PKI), a certificate can represent a user, device, server, or service. What must be clarified is which identity the certificate affirms, which party verifies the certificate, and what evidence demonstrates that the connecting subject truly controls the corresponding private key.

This lesson presents common subjects in certificate-based authentication, how each type's identity is verified, and points to consider when designing trust policies. The scope is general information security, applicable across platforms and operational environments.

After this lesson, you will be able to:

- Distinguish certificates representing users, devices, servers, and services.
- Explain the roles of the Certificate Authority (CA), public key, private key, and trust chain.
- Describe how a party validates a certificate and proof of private key possession.
- Distinguish identity authentication from access permission decisions.
- Identify risks when mapping identities, issuing, storing, and revoking certificates.

## 1. What Does a Certificate Affirm?

A digital certificate, typically in X.509 format, binds an identity or set of identifying attributes to a public key. The certificate is signed by a CA so the verifying party can confirm that the certificate was issued by a CA it trusts and that the certificate content has not been altered after signing.

A certificate typically contains information such as:

- **Subject:** the subject represented by the certificate. Representation can be a Distinguished Name or identifying information in extensions.
- **Subject Alternative Name (SAN):** DNS name, IP address, email address, URI, or other identifier type depending on certificate purpose.
- **Public key:** the public key used to verify signatures or establish an appropriate cryptographic mechanism.
- **Issuer:** the CA issuing the certificate.
- **Validity:** start and end times of validity.
- **Key Usage and Extended Key Usage (EKU):** restrict the usage purposes of the key and certificate.
- **Basic Constraints:** determines whether the certificate can represent a CA and related limits.
- **Serial number and revocation information:** support identifying the certificate and checking revocation status.

A certificate does not by itself prove that the connecting party is the subject named in the certificate. During authentication, the connecting party must also prove control of the corresponding private key, typically by signing handshake data or responding to a cryptographic challenge. The private key is not sent to the verifier.

Therefore, three questions must be distinguished:

1. Was the certificate issued by a CA within an accepted trust chain?
2. Is the certificate valid for the current connection's identity and purpose?
3. Did the connecting party prove control of the corresponding private key?

Only when all appropriate checks pass does the system have grounds to authenticate the subject under established policy.

## 2. Users: Authenticating an Individual or Account

User certificates are typically issued to an individual or an organizational account. Certificates can be used to log into internal portals, access private networks, sign transactions, or authenticate to a system supporting client-side certificates.

### How User Identity Is Bound

The issuance process must verify the recipient's identity before the CA or certificate issuance system issues the certificate. Depending on assurance level, verification can rely on in-person identification workflows, controlled organizational accounts, approval workflows, or another identity verification method.

A certificate may contain a name, email address, employee ID, or identifier in Subject/SAN. The authentication system then maps that information to an internal account. Mapping should rely on a stable, unique identifier, with checks for uniqueness, account status, and organizational scope. Relying solely on a display name or email can cause confusion when names change, addresses are reused, or multiple accounts share info.

### Example User Authentication Flow

1. The user selects the certificate issued to their account from the device or certificate store.
2. The system requests certificate authentication, such as in a TLS session with client authentication.
3. The device uses the private key to create a signature proving key control; the private key does not leave protected storage.
4. The server verifies the signature, CA chain, validity period, intended usage, and revocation status per policy.
5. The server maps the identifier in the certificate to a user account.
6. Only after authentication succeeds does the system apply authorization policies for that account.

A user certificate does not automatically grant administrative privileges. A user whose identity is properly authenticated is still allowed to access only the resources permitted by authorization policy.

## 3. Devices: Authenticating a Machine or Managed Asset

A device certificate represents a specific device such as a laptop, phone, network appliance, industrial controller, or IoT device. Certificates help systems distinguish an enrolled device from a device of unknown provenance.

### Device Identity

Identity can be tied to an asset tag, device ID, hardware identifier, or an identifier assigned by a device management system. The certificate is typically installed in the device's key store or security hardware. Whenever possible, the private key should be generated directly on the device and protected by security hardware, TPM, secure element, or an equivalent mechanism to restrict copying.

### Devices Proving Key Control

In a certificate-authenticated connection, the device presents its certificate and performs a cryptographic operation using its private key. The verifier checks the certificate along with the device's signature. Depending on policy, the system also checks whether the device is managed, still authorized to operate, meets compliance status, and has not been disabled.

For example, a corporate network may require devices to present a certificate before permitting connection to the internal network. The certificate indicates the device belongs to the organization and underwent enrollment; the device management system can provide additional info on patch status, disk encryption, or security configuration. Such compliance attributes are supplementary policy data and should not be inferred solely from a valid certificate.

### Specific Risks

- Device is lost or stolen while the private key is not sufficiently protected.
- A copy of the private key is extracted and used on another device.
- Device is decommissioned while the certificate remains valid.
- Device identifier is reused or mapped wrongly to an asset record.
- Certificate re-issuance workflow fails to verify that the requesting device is truly the enrolled device.

When a device is lost, compromised, or leaves the organization, procedures must exist to disable the device account, revoke the certificate, or block the corresponding identifier.

## 4. Servers: Authenticating the Endpoint Users Connect To

Server certificates are typically used to help browsers, applications, or client systems verify they are connecting to the exact intended server. In HTTPS, the server sends its certificate during TLS setup. The client side validates the certificate chain and checks whether the hostname requested by the user matches an identifier in SAN.

For example, when accessing `https://portal.example.com`, the browser must verify that `portal.example.com` matches a valid DNS SAN in the certificate. A certificate signed by a trusted CA containing only another server's name is insufficient to authenticate the target server.

Important checks include:

- The certificate chain leads to a trust anchor accepted by the client side.
- Each certificate's signature in the chain is valid.
- The certificate is within its validity period.
- SAN matches the hostname or identifier the client side needs to verify.
- Key Usage and EKU permit using the certificate for server authentication.
- CA limits, certificate policies, and revocation status conform to trust policy.

Common Name (CN) should not be used instead of SAN verification in modern systems. Hostname verification is an essential part of authentication; checking only the CA signature while skipping target name checks can cause clients to accept a valid certificate issued to a different server.

A server certificate authenticates the endpoint or server identity per published name. It does not prove that the entire backend application is secure, data is processed properly, or server operators are trustworthy in every aspect.

## 5. Services: Authenticating Identity Between Software Components

In multi-service architectures, one service may call another over the network. Service certificates help the receiver identify the connecting workload or component. This approach is commonly called mutual TLS (mTLS) when both client and server present certificates to one another.

### Service Identity

Service identifiers should reflect a stable workload identity within a management scope. For example, a URI SAN can represent a service name under the organization's identity namespace. A DNS SAN can be used when service identity is bound to a DNS name. Policy must clearly define which identifier formats are accepted and how they map to service accounts, workloads, or roles.

Do not rely purely on IP addresses as long-term identities if addresses can change or be reused. Nor should a single certificate with an overly broad identifier be allowed to represent many services without clear reason and control.

### mTLS Flow Between Two Services

```text
Service A (client)                         Service B (server)
      |                                          |
      |------ TLS connection request ----------->|
      |<----- server certificate ----------------|
      |                                          |
      | verify CA, validity, SAN, EKU            |
      |                                          |
      |------ client certificate --------------->|
      |                                          | verify CA, SAN, EKU,
      |                                          | status, and policy
      |------ proof of private key possession -->|
      |<----- TLS handshake result --------------|
      |                                          |
      |------ authenticated application req ---->|
```

In this flow, Service A verifies Server B's identity; Service B verifies Client A's identity. After the handshake succeeds, Service B must still verify A's permissions for the requested API or resource. mTLS authentication answers "which service is connecting"; authorization answers "what is that service allowed to do".

### Managing Service Identity Lifecycle

- Automatically issue certificates for workloads whose identity has been verified.
- Limit certificate lifetime and usage scope.
- Renew prior to expiration to avoid service disruption.
- Revoke or disable identities when workloads are deleted, compromised, or change ownership.
- Avoid sharing one private key across multiple independent services.
- Monitor issuance, renewal, revocation, and authentication failures.

## 6. Comparing the Four Subject Types

| Subject | Certificate Represents | Typically Verified By | Usage Example |
|---|---|---|---|
| User | Individual or account | Access portals, VPNs, enterprise applications | Logging in with a user certificate |
| Device | Enrolled machine or asset | Enterprise networks, device management systems | Authenticating a device before granting connectivity |
| Server | Service endpoint by published DNS/IP or identifier | Browsers, client apps, other servers | HTTPS/TLS server authentication |
| Service | Workload or component in a system | Peer services, gateways, service meshes | mTLS between services |

The main differences lie in the issuance process, identifier type in the certificate, where the private key is stored, the verifying party, and post-authentication authorization policies. All four types require checking trust chain, validity period, intended usage, and proof of private key control.

## 7. Trust Chain and Common Verification Process

A certificate verifier typically executes the following steps, with order and details depending on protocol and deployment policy:

1. **Receive certificate:** receive the subject's certificate via the authentication protocol.
2. **Build certificate path:** find a chain from the subject certificate through intermediate CAs to a configured trust anchor.
3. **Check signatures and limits:** verify signatures, Basic Constraints, Key Usage, EKU, and related policies along the path.
4. **Check validity period:** confirm current time lies within validity window; system clocks must be reliably synchronized.
5. **Check identifier:** match DNS SAN, URI SAN, email, or identifier according to subject type and authentication purpose.
6. **Check status:** inspect CRL, OCSP, or another status mechanism per policy; if status cannot be checked, the system needs clear rules on whether to proceed or reject.
7. **Verify key control:** check signature or cryptographic proof in the connection session to confirm the connecting party has the corresponding private key.
8. **Map identity:** translate verified identifier to an internal principal, account, or workload.
9. **Authorize:** enforce access policy based on principal, resource, action, context, and required state.

Trusting a root CA does not mean accepting every certificate that CA can issue for every purpose. Trust stores, intermediate CAs, issuance policies, EKU, SAN, and identity mapping rules must be configured appropriately for each role.

## 8. Authentication Does Not Mean Authorization

This is a critical design boundary:

- **Authentication:** verifying who the connecting subject is or which identity they represent, based on the certificate and proof of key control.
- **Authorization:** deciding which actions the authenticated subject is allowed to perform on which resources.

For example, a certificate confirms that a service with identifier `inventory-api` connected successfully. Policy may allow that service to read inventory data but not modify payment configuration. Permissions should not be granted merely because a certificate was signed by an internal CA; the specific identity must be mapped and least privilege applied.

A user with a valid certificate can still be denied if their account is locked, they left the organization, they lack resource permissions, or their login session fails supplementary policies. Likewise, a valid device certificate does not prove the device currently complies with every security requirement.

## 9. Risks and Control Measures

| Risk | Impact | Control Measures |
|---|---|---|
| Private key stolen | Attacker can impersonate subject within certificate scope | Store keys in protected stores, TPM/HSM/secure element; restrict access and monitor usage |
| CA misissues certificate | Wrong identity accepted by trusted system | Control enrollment workflow, identity verification, approval, and CA permissions |
| Wrong SAN or usage check | Accepting certificate for wrong server or wrong role | Check identifier and EKU accurately for connection type |
| Not checking revocation | Compromised or disallowed certificate remains accepted | Implement CRL/OCSP workflows, short lifetimes, and policy for unreachable status |
| Weak identity mapping | Valid certificate binds to wrong account or role | Use unique identifiers, check status, and control mapping changes |
| Expired certificate | Legitimate connections disrupted or system tempted to skip checks | Monitor validity, alert, and automate renewal |
| Shared certificates | Difficult attribution and larger blast radius on key leak | Issue separate identifiers/private keys per subject or workload |
| Skipping authentication on error | Allowing access when certificate validation fails | Design fail-closed for paths requiring mandatory authentication |

Not every scenario requires the same level of control. Systems must classify resource sensitivity, consequences of subject spoofing, and PKI operational capability to choose appropriate certificate lifetimes, key protection mechanisms, revocation checks, and incident response workflows.

## 10. Design and Operations Checklist

Before putting certificate-based authentication into use, confirm the following questions:

### Identity and Issuance

- [ ] Clearly defined whether certificates represent users, devices, servers, or services.
- [ ] Enrollment process verifies the right subject before issuing certificates.
- [ ] Identifiers in Subject/SAN are unique, meaningful, and appropriate for intended usage.
- [ ] Re-issuance, renewal, replacement, and revocation workflows are defined.

### Keys and Certificates

- [ ] Private keys are generated, stored, and used in an appropriately protected environment.
- [ ] Certificates have appropriate validity periods and intended usage; Key Usage/EKU are checked.
- [ ] Trust store contains only necessary CAs; certificate issuance authority is restricted.
- [ ] Procedures exist for handling key compromise or CA breach.

### Verification and Authorization

- [ ] Trust chain, signatures, validity period, and identifiers are thoroughly checked.
- [ ] Proof of private key control is verified in the protocol.
- [ ] Revocation status is checked according to published policy.
- [ ] Certificate identities map accurately to accounts or principals.
- [ ] Access permissions are granted separately under the principle of least privilege.

### Operations and Testing

- [ ] Monitoring exists for expiring certificates and renewal failures.
- [ ] Logging is sufficient to investigate successful/failed authentications without exposing private keys or secrets.
- [ ] Tested valid, expired, wrong-CA, wrong-SAN, wrong-EKU, and revoked certificates.
- [ ] Tested keys unable to prove control or invalid signatures.
- [ ] Tested accounts/devices/services disabled after certificates were issued.
- [ ] Defined behavior when certificate status checking services are unavailable.

## 11. Self-Assessment Scenarios

**Scenario 1: A server certificate is signed by a trusted CA, but SAN does not match the domain the user is accessing.** Should it be accepted?

No. A valid CA signature only confirms the trust path; it does not prove the certificate represents the exact target server. The client side must reject because identifier verification failed.

**Scenario 2: A device has an unexpired certificate, but the device was stolen.** Is the valid certificate sufficient to permit connections?

No. Operational status and the risk of private key compromise must be considered. The organization must disable the device identity and revoke or block the certificate per incident response procedures.

**Scenario 3: Two services succeed in mTLS authentication.** Can the calling service access every API on the receiving service?

No. mTLS authenticates the identities on both ends. The receiving service must still check the calling identity's permissions for each resource and action.

**Scenario 4: A user has a valid certificate, but their account has been locked.** Should login be permitted?

No. The certificate may still be cryptographically valid, yet account mapping and status policies must deny the locked subject.

## 12. Conclusion

Digital certificates can represent users, devices, servers, or services. The commonality is that the verifying party must check trust chain, validity period, intended usage, identifiers, and proof of private key control. The differences lie in how subjects are enrolled, how identifiers are represented, where keys are protected, and operational policies.

Secure design must separate authentication from authorization, manage the certificate lifecycle from issuance to revocation, and test both invalid certificates and changing subject states. When it is clearly defined who a certificate represents, which party verifies it, and which permissions are granted post-authentication, systems can use PKI consistently across users, devices, servers, and services.
