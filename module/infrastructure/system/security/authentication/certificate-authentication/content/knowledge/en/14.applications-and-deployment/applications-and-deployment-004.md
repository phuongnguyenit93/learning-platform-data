# IoT Device Registration, Authentication, and Certificate Replacement

## Objectives

Internet of Things (IoT) devices often operate over long lifespans, are deployed across multiple locations, and may connect over unreliable networks. A device might be manufactured by one entity, registered by another, operated within a tenant, and remotely managed by multiple systems. Consequently, systems need a reliable way to identify each device, verify the device upon connection, and replace certificates when keys or trust states change.

Digital certificates enable devices to prove identity with cryptographic keys. However, a certificate is only trustworthy when registration verified eligibility to receive the identity, private keys are protected, verifiers properly check trust chains and certificate status, and the lifecycle is managed until device retirement.

This lesson falls within the scope of SECURITY_AUTHENTICATION_CERTIFICATE_AUTHENTICATION: understanding digital certificate authentication and related factors. The content covers general PKI and device security principles, independent of programming languages or deployment platforms. After this lesson, you will be able to:

- Distinguish device registration, device authentication, and certificate issuance.
- Design unique device identities and bind them to authoritative management records.
- Explain the roles of initial bootstrap credentials, CSRs, and proof of key possession.
- Build a device registration workflow that verifies identity and issuance authorization.
- Describe how devices use certificates to authenticate to services.
- Plan renewal, rekeying, certificate replacement, and revocation.
- Handle offline, lost, transferred, or decommissioned devices.
- Control risks across manufacturing, shipping, deployment, and fleet operations.

## 1. Why Do IoT Devices Need Certificate-Based Identities?

An IoT system may consist of sensors, controllers, meters, gateways, industrial equipment, or consumer appliances connecting to management services. If all devices share one password or one secret key, credential compromise on a single device can impact the entire fleet.

Certificate-based identity enables issuing a distinct key pair to each device. A device proves its ability to use the private key corresponding to the public key in its certificate. Verifiers check the certificate, CA chain, intended purpose, validity period, revocation status, and identity against policy.

Key benefits:

- **Individual identity:** each device has a governed identity rather than sharing a common account.
- **Mutual authentication:** devices can verify servers, and servers can verify devices when using mutual TLS (mTLS).
- **Per-device authorization:** systems can attach permissions to individual devices, device groups, tenants, or roles.
- **Controlled key replacement:** new certificates can be issued without changing the device's logical identity.
- **Targeted revocation:** a compromised certificate or device can be disabled per policy without replacing credentials across the entire fleet.

A certificate does not automatically guarantee a device is secure. It proves a key is used in a trusted context and bound to identity attributes issued by a CA. It does not prove firmware is vulnerability-free, sensors are reading accurately, or the device has not been hijacked after authentication.

## 2. Distinguishing Registration, Authentication, and Lifecycle Management

Three activities are often grouped under certificate management but address distinct questions.

| Activity | Question to Answer | Outcome |
|---|---|---|
| Registration / enrollment | What is this device, who is authorized to register it, and which identity may it receive? | Device record and approved certificate issuance request |
| Authentication | Does the connecting party prove the right to use the key of the issued identity? | Verified device identity within the session |
| Lifecycle management | Is the certificate still suitable; when must it be renewed, rekeyed, revoked, or retired? | Certificate and device status maintained or ended under control |

### Registration Does Not Equal Authentication

Registration occurs before a device is accepted as a subject with an identity in the system. This process verifies device origin or registration authority, creates or links the device record, selects the certificate profile, and issues the certificate.

After registration, each time the device connects it must still authenticate. A previously registered device must not be assumed permanently trustworthy: certificates can expire or be revoked, private keys can be copied, or the device may have changed ownership.

### Authentication Does Not Equal Authorization

Authentication determines which device is connecting. Authorization decides what that device is permitted to do.

For example, a successfully authenticated temperature sensor may only be allowed to send its own telemetry. It should not automatically have permission to alter gateway configurations, read data from other devices, or register new devices.

### Lifecycle Management Begins Before Expiration

Waiting until a certificate expires to begin renewal can disconnect devices, especially when devices are offline or require slow deployment pipelines. Renewal schedules must account for certificate lifetime, connection cadence, network latency, storage capacity, and incident handling time.

## 3. Device Identity and Management Records

Each device needs a unique identifier within a defined administrative scope. This identifier is typically called a Device ID or Device Identity. It must be linked to an authoritative asset record or registration record.

Records may include:

- Stable device identifier.
- Manufacturer and model.
- Verified serial number or asset tag.
- Owning tenant, customer, or organization.
- Device type and operational role.
- Lifecycle state: provisioned, registered, active, suspended, revoked, or retired.
- Permitted trust domain and certificate profile.
- References to active certificates and certificate history.
- Deployment location or group if needed for management.

### Choosing a Suitable Identifier

A device identifier should be:

- Issued by an authoritative management body.
- Unique within the defined namespace or tenant.
- Unchanged when the device changes IP addresses, gateways, or networks.
- Independent of arbitrarily editable display names.
- Never reused for another device after the old device is retired.
- Reconcilable against manufacturing or registration records.

Serial numbers can be useful, though not always sufficient. They can be cloned, duplicated across manufacturers, or lack a global namespace. If using serial numbers, combine them with verified manufacturer or namespace identifiers.

A URI SAN can carry a device identifier within a governed namespace. Illustrative example:

~~~text
urn:example:iot:tenant-17:device:8f31a2
~~~

This string is meaningful only if the organization defines who is authorized to issue within the namespace, how devices are verified, and how another device is prevented from claiming the same value.

### Do Not Use Network Addresses as Long-Term Identities

IP addresses and hostnames normally serve routing or service discovery. They can change when devices switch networks, change gateways, or receive new leases. Device identity should remain stable across infrastructure changes that do not change the underlying subject.

Model names or product-line codes should likewise never be treated as unique identifiers. Thousands of devices may share the same model.

## 4. Establishing Initial Trust Before Issuing Certificates

A new device must prove it is authorized to join the system before receiving an operational certificate. This is the bootstrap trust problem.

Common approaches include:

- Unique initial credentials provisioned per device during manufacturing.
- Bootstrap certificates issued by the manufacturer or deploying organization.
- Root keys or credentials stored in the device's secure hardware.
- Registration workflows requiring administrator or owner approval.
- Mechanisms verifying supply chain and device ownership prior to activation.

No single approach fits every device. Required assurance depends on asset value, physical exposure, operational lifespan, and the impact of registering a rogue device.

### Bootstrap Credentials Must Be Unique per Device

A password or bootstrap key shared across a batch creates severe risk. If one device is disassembled to extract the secret, an attacker can attempt to register counterfeit devices.

Prefer:

- Distinct secrets or keys per device.
- Scoped and time-limited usage rights.
- Ability to revoke one credential without impacting the entire batch.
- Registration rate limits and anomaly detection.
- Binding bootstrap credentials to a verified Device ID.
- Avoiding long-term operational use of bootstrap credentials once individual identities can be issued after onboarding.

If using a bootstrap certificate, clearly separate the bootstrap CA or trust anchor from the CA issuing operational certificates. A device should not be allowed to choose its trust domain or profile solely via self-submitted data.

### Verifying Origin and Ownership

Across the supply chain, devices may be manufactured, shipped, sold, delivered to customers, and deployed by multiple parties. You must determine which party is authorized to register a device into which tenant.

A factory record or manufacturer attestation can help confirm a device is genuine. However, proof of origin does not automatically prove the current customer owns or is authorized to operate the device. Workflows must link manufacturing identity to the receiving entity and approved tenant.

## 5. Key Generation and Private-Key Protection on Devices

The private key is the core of certificate-based identity. If a private key is copied, another party can impersonate the device to systems trusting that certificate.

### Prefer On-Device Key Generation

When hardware capability and profiles allow, devices should generate their own key pairs inside a protected environment. The private key need not leave the device; the device sends only the public key in a CSR.

Benefits:

- Reduces the number of places where the private key exists.
- Avoids transmitting private keys across factories, provisioning systems, or networks.
- Prevents firmware images from carrying shared keys across multiple devices.
- Enables hardware security modules to gate signing operations.

If manufacturing requires pre-generating keys, each device must receive a unique key over a controlled channel with inventory tracking and handover records. Never embed a single private key into firmware or default configurations for an entire product line.

### Protecting Keys Inside the Device

Mechanisms may include secure elements, Trusted Platform Modules (TPMs), integrated secure hardware, or OS-protected key stores. Specific choices depend on device capabilities.

Evaluate:

- Can the key be exported in raw form?
- Who or which process is allowed to request signatures?
- Can usage be locked based on device state?
- Is key data protected when the device is powered off?
- Are appropriate physical read/copy protections present?
- Can firmware updates alter key usage rights?
- Do recovery processes create uncontrolled copies of the key?

Secure hardware reduces key-extraction risk, but does not by itself prevent compromised firmware from asking the hardware to sign arbitrary data. Both key-usage permissions and authorized software state must be controlled.

### Selecting Algorithms and Key Sizes

Certificate profiles must mandate algorithms suited to device capabilities, assurance level, and compatibility requirements. Constrained IoT devices may not support all algorithms or key sizes.

Do not select weak algorithms solely because a device is legacy. If a device cannot meet minimum requirements, evaluate replacement, an appropriate gateway, or limiting its operational scope. Profiles must plan algorithm transitions before current algorithms are deprecated.

## 6. CSRs and Proof of Key Possession

After generating a key pair, a device can create a Certificate Signing Request (CSR) to request a certificate from a CA. A CSR typically contains the public key, requested attributes, and a signature generated with the corresponding private key.

A CSR proves the creator can use the private key at request time. This signature is commonly called Proof of Possession (PoP).

A CSR does not by itself prove:

- The device is genuine.
- The sender is authorized to register the Device ID.
- The device belongs to the requested tenant.
- The proposed SANs are accurate.
- The device is approved for deployment.

Those conditions must be verified separately in the registration workflow.

### Do Not Trust SANs Merely Because They Appear in a CSR

A device can propose any SAN permitted by the CSR format. The CA or Registration Authority must verify authorization to claim each identifier before issuance.

For example, a device could submit a CSR requesting another device's URI SAN. A valid CSR signature only shows the sender controls the key in the CSR; it does not prove ownership of that URI.

Issuance workflows must fetch approved identities from a registry or device management system and construct or validate certificate contents per profile. Do not blindly copy all SANs from a CSR into a certificate without policy checks.

### Basic CSR Checks

- Can the CSR be parsed cleanly?
- Is the CSR signature valid?
- Are the algorithm and public key allowed by the profile?
- Does the key meet minimum size and parameter requirements?
- Is the subject authorized to claim the corresponding Device ID and SAN?
- Is the request bound to the right registration transaction and bootstrap credential?
- Are there signs of replay or resubmission of an old request?

If a device does not support standard CSR signing, use another approved and designed PoP method. Never skip proof of key possession simply because a device is resource-constrained.

## 7. Initial Registration and Certificate Issuance Flow

A reference onboarding workflow:

~~~mermaid
sequenceDiagram
    participant D as IoT Device
    participant R as Registration Service
    participant A as RA/CA
    participant I as Device Registry

    D->>R: Connect using bootstrap credential
    R->>I: Look up Device ID and status
    I-->>R: Record and registration eligibility
    R->>D: Request key generation and CSR
    D->>D: Generate private and public keys
    D->>R: Send CSR and bootstrap proof
    R->>A: Submit verified request
    A->>A: Verify PoP, profile, and issuance authority
    A-->>R: Device certificate
    R->>I: Record serial, fingerprint, and status
    R-->>D: Certificate and required chain
    D->>D: Store certificate, key, and trust config
    D->>R: Re-authenticate with operational certificate
~~~

### Step 1: Device Connects to the Registration Service

The device verifies the registration service against its configured bootstrap trust anchor. If the device fails to verify the server, it could send CSRs or bootstrap credentials to a rogue party.

The registration service verifies the device's bootstrap credential, checks status, and rate-limits requests per device record.

### Step 2: Verify Device ID and Registration Eligibility

The service queries the registry to confirm the device exists, is assigned to the right tenant, and is in a state eligible for registration.

If the device has not been handed over or is locked, the request must be rejected or queued for approval per process. Do not issue certificates merely because a device knows a serial number.

### Step 3: Key Generation and CSR

The device generates a private key and retains it in protected storage. It builds a CSR containing the public key and permitted proposed attributes. The registration service binds the CSR to the authenticated bootstrap session.

### Step 4: Verification and Approval

The RA or CA checks the CSR signature, algorithm, profile, authorization for requested identifiers, and issuance conditions. The system may require additional attestation or administrator approval depending on assurance level.

### Step 5: Issuance and Recording

The CA issues the certificate with appropriate SAN, Key Usage, Extended Key Usage, validity period, and policies. The registry records serial, fingerprint, issuer, issuance time, status, and device reference.

### Step 6: Installation and Operational Verification

The device installs the certificate, required chain, and trust configuration. It then performs an authenticated connection using the operational certificate to confirm the key and certificate work properly.

Do not treat a "certificate downloaded successfully" message as completed onboarding. Verify the device can actually use the key and the verification service accepts the right identity.

## 8. Certificate Profiles for IoT Devices

A profile defines which device types a certificate may represent and for what purposes it may be used. Clear profiles prevent device certificates from being misused as server, CA, or unrelated certificates.

A client-authentication profile may specify:

| Attribute | Control Purpose |
|---|---|
| Subject/SAN | Represent Device ID or approved identifier |
| Key Usage | Allow signature operations matching the authentication mechanism |
| Extended Key Usage | Restrict purpose, typically including client authentication when using mTLS |
| Basic Constraints | End-entity device certificates must not become CAs |
| Algorithm and key size | Ensure security level and compatibility |
| Validity | Limit usage lifetime |
| Certificate Policies | Bind to profile or assurance level if used |
| CRL Distribution Points / AIA | Support status retrieval and issuer discovery when needed |
| Issuer | Identify CA authorized to issue for the device group |

Profiles must clearly define mandatory fields, optional fields, SAN constraints, and handling of disallowed extensions. Do not allow devices to dictate Basic Constraints, EKU, or critical policies.

### Separating CAs by Role and Trust Domain

Different CAs or profiles can be used for devices, gateways, servers, and signing services. This limits blast radius if one CA or key group is compromised.

Devices should not receive certificates from a CA authorized to issue other CA certificates without special need and controls. End-device certificates must have appropriate Basic Constraints so they cannot act as CAs.

## 9. Device Authentication When Connecting to Services

After onboarding, the device uses its operational certificate to prove identity when connecting. In mTLS, both the device and the server verify each other's certificates.

General flow:

1. The device connects to the service endpoint.
2. The device verifies the server certificate, endpoint name, and trust chain.
3. The server requests a client certificate if policy requires.
4. The device sends its device certificate and proves private-key possession within the session.
5. The server checks chain, validity, revocation status, purpose, and identifier.
6. The server maps the certificate to the device record and enforces authorization policy.
7. The device may access only resources within its granted scope.

### Server-Side Checks

The server must verify:

- The certificate chain terminates at an allowed trust anchor.
- The certificate is within its validity window per policy.
- The certificate is not revoked under the applicable status mechanism.
- Key Usage and EKU match client authentication.
- The SAN or identity attribute matches a registered device record.
- CertificateVerify or equivalent proof is valid in the current session.
- The device is in an active state and permitted to connect.
- Firmware version or attestation state meets policy if required by the system.

A valid certificate does not mean the device may always send arbitrary data types. Services must constrain permissions by Device ID, device type, tenant, deployment location, and operational state.

### Device-Side Verification

The device must also verify the server. If server certificate validation is skipped, an attacker can stand up a rogue endpoint, harvest data, or trick the device into faulty registration and certificate replacement operations.

Devices need managed trust anchors, profile-compliant service-name validation, and safe handling of certificate errors. Do not accept certificates merely because they are signed by any CA known to the device.

## 10. Renewing and Replacing Certificates

Certificates expire. Before expiration, a device must obtain a new certificate and transition to using it through a controlled workflow.

Two main scenarios exist:

- **Renewal:** issuing a new certificate for the same identity, potentially keeping the existing key pair if policy allows.
- **Rekey:** generating a new key pair and issuing a new certificate containing the new public key. This is typically preferable when the old key is at risk of exposure, algorithms must transition, or policy mandates key rotation.

Do not use the term "renewal" to mask a key-compromise incident. When private-key exposure is suspected, rekey and handle the old certificate under incident response procedures.

### Scheduling Renewal

A well-designed schedule initiates renewal far enough ahead of expiration to accommodate offline devices, flaky networks, or temporary CA unavailability.

Define:

- Threshold time to initiate renewal.
- Retry counts and backoff intervals between attempts.
- How to stagger requests so many devices do not overload services simultaneously.
- How devices verify the issuance service.
- Handling when a new certificate is issued but fails to install.
- Fallback to the old certificate during an authorized transition window.
- When the old certificate is revoked or no longer accepted.

Renewal should be automated yet include rate limits, permission controls, and outcome monitoring. An automated job must not be allowed to request certificates for another Device ID merely because it can read a device record.

### Safe Transition to the New Certificate

A reference sequence:

1. The device authenticates to the registration service using its current certificate.
2. The device generates a new key if rekeying is required.
3. The device submits a CSR and proof of possession for the new key.
4. The service verifies the device is still authorized to claim the same identity.
5. The CA issues the new certificate.
6. The device stores the new certificate and verifies structure, issuer, SAN, validity, and matching public key.
7. The device performs a test connection or fresh authentication.
8. The system marks the new certificate as active.
9. The old certificate is retained for a short approved transition window or revoked immediately per policy.

Do not delete the old certificate before the new certificate is verified and usable by the device, unless the old key is compromised and requires emergency invalidation.

### Avoiding Indefinite Dual Acceptance

During transition, systems may need to accept both old and new certificates to prevent disruption. The overlap window must be strictly bounded and monitored. If both are accepted indefinitely, the old certificate could continue to be used despite a new certificate being issued.

## 11. Certificate Revocation and Compromised Device Handling

Certificates must be revoked or rejected when:

- The private key is lost, copied, or suspected of unauthorized access.
- The device is stolen or physical control is lost.
- The device changes ownership and policy requires issuing a new identity.
- The device reaches end of support or no longer meets security requirements.
- The certificate was issued with the wrong Device ID, tenant, profile, or purpose.
- The CA or issuance workflow suffers an incident affecting trustworthiness.
- The device is removed from the fleet or reaches end of life.

### Revocation and Device Blocking Are Two Related Layers

Certificate revocation signals that a certificate is no longer trusted under PKI mechanisms. However, the system must also update device status and access rights.

A device may hold multiple active certificates, such as certificates for different services or purposes. When a device is compromised, identify all associated certificates and keys and revoke or block them commensurate with incident scope.

### CRL and OCSP in IoT Environments

CRL (Certificate Revocation List) lets verifiers download a list of revoked certificates. OCSP (Online Certificate Status Protocol) lets verifiers query status for a specific certificate. Each approach has trade-offs in constrained device environments.

- CRLs can be pre-fetched and used while devices or services are temporarily offline, though large lists consume memory and bandwidth.
- OCSP queries specific certificate status, yet requires connectivity to the responder and freshness handling.
- Some systems use internal status registries or blocklists synchronized to gateways.

Clearly define behavior when revocation status cannot be checked. For sensitive operations, do not assume an unchecked certificate is trustworthy. For offline devices, time-bounded policies, reduced privilege scopes, and re-synchronization upon reconnection may be needed.

### Handling Key Compromise Incidents

When key exposure is suspected:

1. Identify the Device ID, certificates, issuer, and services accepting the key.
2. Block the device or reduce access permissions according to emergency severity.
3. Revoke associated certificates per CA procedures.
4. Generate new keys on the device, or replace the device if hardware can no longer be trusted.
5. Issue new certificates after re-verifying the device and ownership.
6. Look for indicators of unauthorized use and assess accessed data.
7. Update registries, blocklists, caches, and gateways.
8. Verify the recovered device meets firmware and key-protection requirements.

If the device can no longer protect keys or verify software integrity, merely issuing a new certificate may not address the root cause.

## 12. Offline Devices and Constrained Networks

Many IoT devices do not maintain continuous connectivity. They may deep-sleep, connect only on schedules, sit in weak signal areas, or be isolated in industrial networks.

PKI workflows must account for:

- Certificates may expire while a device is offline.
- Devices may be unable to download CRLs or query OCSP.
- Device clocks may drift or reset after power loss.
- Registration channels may be unavailable for extended periods.
- Devices may need to hold new certificates until the next connection.
- Gateways may need to relay requests without spoofing device identity.

### Planning Appropriate Validity Periods

Certificate lifetimes must balance risk against operability. Overly long certificates extend the window during which a compromised key can be abused. Overly short certificates can sever connectivity if devices cannot renew on time.

There is no universal lifetime for all IoT deployments. Consider connection cadence, data sensitivity, revocation capability, device capabilities, and the consequences of disruption.

### Policies When Revocation Cannot Be Checked

Different policies can apply by risk level:

- Deny sensitive operations when status cannot be checked.
- Permit limited functionality within an approved offline window.
- Allow queuing only non-sensitive telemetry locally.
- Require status synchronization before the device executes control commands.
- Block devices exceeding maximum uncontactable thresholds.

Decisions must be documented in policy. Do not silently ignore revocation failures or extend certificate acceptance indefinitely.

### Synchronizing State Upon Reconnection

When a device returns to the network, it must synchronize certificate status, firmware, configuration, and access rights. If the device was revoked while offline, the gateway or service must block it per policy before permitting normal operation.

## 13. Gateways and Centralized Authentication Models

In some systems, IoT devices do not connect directly to central services but go through a gateway. A gateway may terminate TLS, relay data, or represent devices in certain protocols.

Two models must be distinguished:

### Devices Authenticate Directly to Services

The device holds its private key and uses its own certificate when connecting to the service. The gateway merely forwards traffic. The central service directly verifies the device identity.

This model keeps authentication proof on the device, though it may consume more network and cryptographic resources on the device.

### Gateway Terminates TLS on Behalf of Devices

The device authenticates to the gateway, and then the gateway opens a separate connection to the central service. In that setup, the central service verifies the gateway. If the gateway forwards device identity, that information must be protected and trusted only when arriving from an authenticated, authorized gateway.

Devices must not be allowed to send headers or fields self-declaring a verified Device ID. The gateway must strip device-supplied identity claims, construct identity metadata after verification, and transmit it over a protected internal channel. Downstream services must restrict which sources are permitted to assert this identity.

### Limiting Gateway Blast Radius

If a gateway is compromised and can act on behalf of thousands of devices, risk can spread widely. You must:

- Scope which device groups and tenants a gateway manages.
- Separate registration permissions from telemetry-forwarding permissions.
- Track device identities verified by the gateway.
- Log operations performed on behalf of devices.
- Maintain the ability to revoke gateway certificates and block individual devices.
- Avoid using a single gateway key as an identity substitute for all devices when applications require per-device auditing.

## 14. Ownership Transfer, Redeployment, and Device Retirement

Devices may be resold, transferred between tenants, redeployed at new sites, or retired from service. These lifecycle events require clear handling.

### Ownership or Tenant Transfer

Before transferring a device:

- Verify the transfer request.
- Remove permissions and mappings of the previous tenant.
- Revoke certificates tied to the old tenant if policy requires.
- Wipe old data and credentials securely.
- Generate new keys if possible.
- Register the device into the new tenant using an approved bootstrap process.
- Issue new certificates with the proper namespace and profile.
- Verify the device can access only resources of the new tenant.

Do not simply change a tenant field in the registry while keeping all old credentials if the certificate remains valid within the old trust domain.

### Redeploying Devices

When a device moves to a new location or function, decide whether its logical identity remains unchanged. If the physical device represents the same subject and policy permits, the Device ID may remain while location, group, and permissions are updated. If the device moves to a different entity or is repurposed after wiping, run a re-registration and credential replacement workflow.

### Retirement (Decommissioning)

When a device reaches end of life:

- Set device status to retired or decommissioned.
- Revoke or block all active certificates.
- Remove access permissions, tokens, and bootstrap credentials.
- Unlink the device from tenants and gateways.
- Handle private keys under secure erasure or hardware destruction policies.
- Retain necessary audit metadata without retaining unnecessary secrets.
- Update inventory to prevent the old device from re-registering.

A retired Device ID should never be reissued to another device.

## 15. Common Risks in IoT PKI

| Risk | Consequence | Required Control |
|---|---|---|
| Shared key across a device batch | One exposed key can impersonate many devices | Per-device keys and inventory tracking |
| Embedding private key in firmware | Key can be extracted from firmware images | On-device key generation or secure manufacturing provisioning |
| Trusting self-declared SANs in CSR | A device can claim another device's identity | Registry and issuance authorization checks before CA signing |
| Shared bootstrap credentials | Exposing one secret compromises the entire batch | Per-device secrets, limits, and revocation |
| Skipping server verification | Devices can connect to rogue endpoints | Verified trust anchors, hostnames, and server chains |
| No renewal schedule | Devices expire and lose connectivity | Monitored automated renewal with buffer margins |
| Indefinite acceptance of old certificates | Old keys continue being used | Bounded overlap windows and revocation |
| Skipping revocation checks | Compromised devices remain trusted | CRL, OCSP, or internal state with clear freshness |
| Overly broad gateway delegation | One compromised gateway affects many devices | Partitioning, least privilege, and auditing |
| Reusing Device IDs | Old certificates may be mistaken for new devices | Unique namespaces and retired states |
| Unsynchronized offline devices | Stale certificates or status | Bounded offline policies and sync on reconnect |
| Unhandled ownership transfer | Old tenant may retain device access | Revocation, wiping old credentials, and re-registration |

## 16. Testing and Monitoring IoT Certificate Lifecycles

Testing should not merely prove a valid device can connect. It must verify states and transitions across the full lifecycle.

### Registration Testing

- Device with valid bootstrap credential.
- Expired or revoked bootstrap credential.
- Nonexistent Device ID or wrong tenant.
- CSR with invalid signature.
- CSR requesting unauthorized SAN.
- Two devices requesting the same Device ID.
- Device replaying an old request.
- Device unable to generate keys in protected storage.
- Missing or expired administrator approval.

### Authentication Testing

- Valid, active device certificate.
- Certificate from an untrusted CA.
- Certificate with wrong EKU or Key Usage.
- SAN mismatch against device record.
- Invalid CertificateVerify.
- Revoked certificate.
- Suspended or retired device in the registry.
- Invalid server certificate or wrong hostname.
- Gateway sending an unauthorized delegated identity.

### Renewal and Rekeying Testing

- Renewal ahead of expiration.
- Device offline past the renewal start threshold.
- New certificate issued but installation fails.
- New key mismatches new certificate.
- Old and new certificates coexisting during the transition window.
- Old certificate revoked immediately after rekeying.
- Device restoring from a backup containing an old certificate.
- Old algorithm removed from the profile.

### Revocation and Decommissioning Testing

- Lost device requiring emergency block.
- Suspected private-key compromise.
- Device tenant transfer.
- Device removed from registry.
- Gateway loses connectivity to status-checking service.
- Offline device returning after certificate revocation.
- Retired device attempting to re-register with old bootstrap credentials.

### Monitoring Metrics

Track:

- Devices nearing expiration by group and tenant.
- Renewal success and failure rates.
- Rejected registrations by reason.
- Active certificates by issuer and profile.
- Time from revocation until enforcement points apply updated state.
- Devices silent for unusual durations.
- Devices using unapproved keys or algorithms.
- Certificate requests with anomalous SANs or Device IDs.
- Authentications from unexpected locations or gateways.

Logs should capture Device ID, certificate serial, issuer, outcome, timestamp, reason, and transaction reference as needed. Do not log private keys, bootstrap passwords, or secret payloads.

## 17. IoT PKI Deployment Checklist

Before deploying a fleet of devices, verify:

- [ ] Does each device have a unique Device ID in a governed namespace?
- [ ] Are device records bound to the right manufacturer, tenant, and ownership?
- [ ] Does bootstrap verify both device origin and registration eligibility?
- [ ] Are initial bootstrap credentials issued uniquely per device?
- [ ] Are private keys generated and stored within appropriate protected boundaries?
- [ ] Are shared private keys or shared secrets avoided in firmware?
- [ ] Do CSRs carry valid PoP signatures bound to registration sessions?
- [ ] Are CSR SANs checked for issuance authority before CA signing?
- [ ] Do profiles clearly define SAN, Key Usage, EKU, algorithms, and validity?
- [ ] Are device certificates barred from CA capabilities unless authorized?
- [ ] Do devices verify server certificates and endpoint names?
- [ ] Do servers verify chains, validity, revocation, purpose, and device identity?
- [ ] Are application permissions constrained by Device ID, tenant, and role?
- [ ] Are advance renewal schedules and rekeying mechanisms in place?
- [ ] Is the overlap window accepting old and new certificates bounded?
- [ ] Are revocation procedures ready for lost devices, exposed keys, or ownership transfers?
- [ ] Do CRL/OCSP or internal status policies account for offline devices?
- [ ] Are gateways prevented from self-asserting device identities without verification?
- [ ] Do tenant transfers and decommissioning properly clean up certificates, keys, and bootstrap credentials?
- [ ] Are expiration, anomalous registrations, revocations, and device states monitored?

## 18. Analysis Exercise

An organization deploys 20,000 sensors across multiple sites. The manufacturer proposes pre-installing the same bootstrap certificate across the entire batch to reduce cost. Each device will then submit a CSR containing its serial number and IP address. The system issues operational certificates if the CSR signature is valid. The sensors connect only a few times a day, and some devices may remain offline for weeks.

Analyze:

1. Why does a shared bootstrap credential create risk for the entire batch?
2. What does a valid CSR signature prove, and what does it not prove?
3. How can you verify that a serial number belongs to a genuine device and that the device is permitted into the corresponding tenant?
4. Should IP addresses be used as primary identifiers? Why or why not?
5. Where should private keys be generated and stored to reduce copying risk?
6. What information must be recorded in the registry after the CA issues a certificate?
7. How should you design the renewal schedule for devices connecting only a few times per day?
8. If a sensor is lost while offline, how should the system handle its certificate and device state?
9. If a device transfers from one tenant to another, what must be done with old keys, certificates, and permissions?
10. If a new certificate has been issued but the device has not yet installed it successfully, how can you avoid connectivity loss while still limiting use of the old certificate?

**Self-check hints:**

- A shared secret creates a large blast radius; prefer unique bootstrap credentials per device.
- CSR PoP proves ability to use the private key, not device origin or authority to claim a Device ID.
- Reconcile manufacturing records, handover authorization, and registry before issuance.
- IPs are mutable locators; use governed, stable identifiers.
- Generate private keys on-device inside appropriate protected storage whenever possible.
- The registry must track Device ID, tenant, issuer, serial, fingerprint, profile, validity, and status.
- Start renewals early enough, stagger requests, and apply bounded retries.
- Lost devices must be blocked and revoked per policy even when offline.
- Tenant transfers require removing old rights, revoking old certificates, and re-registering with appropriate identities.
- Retain old certificates only during an approved transition window; if keys are compromised, perform emergency blocking and rekeying.

IoT PKI must combine governed device identities, secure bootstrapping, protected private keys, authorization-checked certificate issuance, and consistent authentication flows. Renewal, rekeying, revocation, and device retirement must be designed from the start, especially when devices may stay offline for long periods or operate behind gateways. A certificate is only one part of trust: systems must also check device status, firmware when required, access rights, and lifecycle history before permitting a device to operate.
