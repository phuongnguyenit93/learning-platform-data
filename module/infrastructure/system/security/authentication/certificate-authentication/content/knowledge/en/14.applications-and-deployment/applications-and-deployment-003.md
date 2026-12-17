# Certificates in Network Access: EAP-TLS and VPN

Digital certificates are used to authenticate devices, users, or services when they join a controlled network. Two common applications are network access using EAP-TLS in an IEEE 802.1X architecture and remote access or site-to-site connectivity over VPN. In both cases, a certificate binds a public key to an identity under CA policy; the verifier validates the trust chain and requires proof that the connecting party controls the corresponding private key.

EAP-TLS is an EAP method that uses TLS for mutual authentication in environments such as wired Ethernet or Wi-Fi with access control. VPNs are a broader category: TLS-based VPNs can use certificate authentication during the TLS handshake, whereas IPsec VPNs typically use IKEv2 and IKE authentication payloads to verify certificates. IKEv2 can also use EAP as an authentication method in certain configurations, though not all VPNs use EAP-TLS.

Secure deployment requires coordinating CAs, certificate profiles, private-key protection, authentication servers, network authorization policies, revocation checks, and lifecycle operations. A valid certificate verifies identity within its issued scope; network policy still determines which resources a device or user may access.

This lesson presents general network security and PKI principles, independent of programming languages and deployment platforms.

## 1. Roles in Certificate-Based Network Access

A controlled network access architecture typically includes these components:

| Component | Role |
|---|---|
| Supplicant or VPN client | Device/user requesting connectivity and presenting a certificate when required. |
| Authenticator or VPN gateway | Connection control point; relays or executes the authentication exchange and enforces access outcomes. |
| Authentication server | Verifies certificates, key proof, and identity policies; typically integrated with an AAA system. |
| Certificate Authority (CA) | Issues, renews, and revokes certificates according to profiles and identity verification workflows. |
| Trust store | Set of trust anchors managed by the verifying party. |
| Identity registry / directory | Links verified identifiers to users, devices, workloads, organizations, or groups. |
| Policy decision point | Determines access permissions based on identity and context. |

In 802.1X, the authenticator is typically a switch or access point. It controls the network port and relays EAP messages between the supplicant and the authentication server. The authentication server typically performs certificate validation; the authenticator receives the result and required keying material over a protected AAA channel. Some architectures may combine roles, but responsibility boundaries must be clearly defined.

A VPN gateway typically both terminates the VPN protocol and performs or delegates authentication. It may contact identity services, CAs, CRL/OCSP responders, or policy systems to make decisions.

## 2. EAP-TLS in IEEE 802.1X

IEEE 802.1X controls access to a network port before allowing normal traffic to pass. EAP (Extensible Authentication Protocol) provides the framework for exchanging authentication methods. EAP-TLS is a method in which both sides use a TLS handshake to authenticate with certificates.

Typical roles:

- **Supplicant:** endpoint device or software requesting network access.
- **Authenticator:** switch or access point controlling the access port.
- **Authentication server:** typically an AAA server verifying identity and determining the authentication outcome.

In common deployments, the supplicant exchanges EAP with the authenticator; the authenticator forwards EAP messages to the authentication server over an AAA protocol, typically RADIUS. The authentication server and supplicant run the EAP-TLS logic across the authenticator.

### 2.1. General EAP-TLS Authentication Flow

```text
Supplicant                 Authenticator                 Authentication Server
    |                            |                                  |
    |---- access request ------->|                                  |
    |<--- EAP Request/Identity --|                                  |
    |---- EAP Response/Identity->|---- relay EAP ------------------>|
    |                            |                                  |
    |<======= EAP-TLS / TLS handshake via authenticator ===========>|
    |                            |                                  |
    |  verify server certificate |<---- verify client cert ---------|
    |  and prove private key     |      and proof of possession     |
    |                            |                                  |
    |<----------- EAP Success or Failure result --------------------|
    |                            |                                  |
    |<--- access permissions per policy / port config --------------|
```

The diagram illustrates the logical flow; message details, fragmentation, and transport depend on the EAP-TLS version, TLS version, and AAA protocol.

### 2.2. Mutual Authentication

EAP-TLS supports certificate-based authentication on both sides:

1. The supplicant verifies the authentication server's certificate to avoid sending authentication information to a rogue server.
2. The authentication server checks the client certificate to confirm the device or user is permitted to request access.
3. Each side checks cryptographic proof during the TLS handshake to confirm control of the corresponding key.

The client must configure the right trust anchors and server-identity matching policy. If a client accepts any certificate chaining to a broad CA without verifying server identity per profile, an attacker could stand up a rogue EAP server using a certificate from an accepted CA issued for a different name.

The authentication server must validate the client certificate against allowed CAs and profiles. Chaining to a trusted CA is not enough; the server must also map the SAN or verified identifier to a device/user record and decide access permissions.

### 2.3. EAP Identity and Privacy

EAP may exchange an outer identity before TLS is established. This value is often called the outer identity. It can be used to route requests to the appropriate authentication realm, but should not be treated as final proof of identity.

An implementation can use an anonymous or minimally revealing outer identity, and then verify the real identity via the certificate inside EAP-TLS. Specific handling depends on protocol version, supplicant configuration, and privacy policy. Usernames, employee IDs, or sensitive data should not be placed in the outer identity unnecessarily.

### 2.4. EAP-TLS Fragmentation and Transport

TLS messages can exceed the size that a single EAP exchange or network link can carry. EAP-TLS defines how to fragment and reassemble messages. Both sides must handle fragmentation flags, acknowledgments, and message ordering properly.

Fragmentation issues can cause timeouts or handshake failures, especially with long certificate chains or numerous extensions. Do not fix these by disabling certificate validation or weakening security requirements. Check size limits, MTU, compatibility, and the sent certificate chain.

## 3. Certificates and Issuance Profiles for EAP-TLS

Certificate profiles must distinguish authentication server certificates from supplicant certificates.

### 3.1. Authentication Server Certificate

The server certificate must accurately represent the EAP server identity that supplicants are configured to trust. A profile typically defines:

- SAN matching the server name or identifier configured on the supplicant.
- EKU permitting server authentication per policy, typically `serverAuth` when the profile uses EKU.
- KU permitting cryptographic operations required by the TLS suite and key type.
- Appropriate CA chain, algorithms, key strength, and validity period.
- Protected private key accessible only to the authentication service.

Supplicants must verify the server identity according to trust configuration. Do not check solely that the certificate was signed by a CA in the trust store, as that CA may issue certificates for many different systems.

### 3.2. Supplicant Certificate

A client certificate may represent a device, a user, or a combined client identity. The profile must specify:

- SAN or identity attribute uniquely mappable to a managed record.
- EKU suited for client authentication if the profile uses EKU, typically `clientAuth`.
- KU suited for signatures used in TLS.
- Accepted algorithms and key types.
- Validity period, renewal, and revocation policy.
- Private-key protection commensurate with the device type and network privileges.

Do not share the same certificate or private key across all devices. Individual identities allow revoking a lost device without affecting the entire fleet and support more accurate auditing.

### 3.3. Shared Computers, Personal Devices, and User Authentication

Certificates may represent a device (machine authentication), a user (user authentication), or both through dedicated authentication steps. A device certificate may place the device into a restricted network segment before a user logs in. Afterward, user authentication can add permissions tied to the individual identity.

Do not confuse a device certificate with a user certificate. When multiple users share a device, the device identity does not identify who is operating it. Conversely, a user certificate does not prove the device is compliant with policy. If both conditions are required, the system must verify and combine them explicitly.

## 4. From EAP-TLS Authentication to Network Access

The EAP-TLS result indicates whether cryptographic authentication succeeded. The AAA server or policy engine can use the mapped identity to return an access decision to the authenticator.

Policy outcomes may include:

- Allowing access to a standard network or VLAN.
- Placing the device in a restricted onboarding, update, or remediation VLAN/privilege tier.
- Applying ACLs or network roles scoped to the device group.
- Permitting access only to management services or required servers.
- Denying access if the certificate, device status, or identity fails requirements.

Some deployments support dynamic authorization attributes, such as VLANs or traffic filters, sent from the AAA server to the authenticator. Verify that the authenticator supports and enforces those attributes properly. Do not rely on a supplicant-declared attribute to determine VLANs or access rights.

### 4.1. Authentication Does Not Equal Device Posture Assessment

A certificate verifies that a device possesses an issued key, but it does not prove the OS is patched, the device is free of malware, or security settings are compliant. If policy requires evaluating device health, EAP-TLS can be combined with device management systems, posture assessment, or other compliance mechanisms.

Posture results must have a trusted source, check timestamp, and clear scope. Do not infer device health solely from an unexpired certificate.

### 4.2. Protecting AAA Exchanges and Keying Material

In the RADIUS model, the authenticator relays EAP exchanges to the authentication server. The EAP result and keying material derived from authentication may be sent to the authenticator to protect the network link. The AAA channel between the authenticator and server must be properly protected, with peer authentication, integrity protection, and access control.

Do not log master secrets, MSK, EMSK, TLS traffic secrets, or session keys. Distribute only the keying material required by the protocol and authenticator role; never transmit the client certificate's private key over RADIUS or any AAA channel. The private key remains under the supplicant's control.

## 5. Certificate-Based VPNs

A VPN establishes a protected tunnel between a client and a gateway or between gateways. Certificates can authenticate one or both ends. You must identify the VPN type because certificate usage differs between TLS-based VPNs and IPsec VPNs.

### 5.1. TLS-Based VPNs

A TLS-based VPN establishes a TLS session between the VPN client and gateway. The gateway typically presents a server certificate for the client to verify. If client certificate authentication is enabled, the gateway requires the client to present a certificate and prove private-key control during the TLS handshake.

Verification steps mirror TLS authentication:

1. The client verifies the gateway certificate chain and identity.
2. The gateway verifies the client certificate chain and identity against allowed CAs.
3. Both sides check proof of private-key control in the handshake.
4. The gateway maps the client certificate to a user, device, or workload.
5. Authorization policy determines VPN groups, target networks, routes, ACLs, and session lifetime.

A valid certificate should not automatically grant access to the entire internal network. The gateway must apply least privilege according to identity and access purpose.

### 5.2. IPsec VPNs with IKEv2

IPsec typically uses IKEv2 to authenticate peers and negotiate keys for Security Associations (SAs). In certificate-based authentication, each side can send its certificate in the IKE_AUTH message and generate AUTH data based on a signature per IKEv2 rules. The other party verifies the certificate, the IKE identity (`IDi` or `IDr`), and the AUTH signature.

Key points:

- IKEv2 certificate authentication is not a TLS handshake and is not automatically EAP-TLS.
- Certificates authenticate the IKE peers; IPsec traffic keys are derived during IKE and used to protect tunnel data.
- The verifier must match the IKE identity against the certificate and configured policy.
- CA certificates, trust chains, signature algorithms, validity periods, and revocation status must still be checked.
- Access after tunnel establishment must be restricted using traffic selectors, network policies, routing, and appropriate ACLs.

IKEv2 also supports EAP in certain authentication models—for example, a client using EAP with an authentication server after the gateway has been authenticated per configuration. EAP-TLS can be an EAP method used where appropriate. However, accurately describe the deployed configuration: direct IKEv2 certificate authentication and EAP-TLS authentication are distinct options.

### 5.3. Site-to-Site and Remote Access VPNs

Site-to-site VPNs typically authenticate gateway to gateway. Certificates represent the network device or administrative domain of each site. Peer identity must be bound to addresses, IKE IDs, and permitted tunnel scopes.

Remote access VPNs typically authenticate individual users or endpoint devices. Personal or device certificates can be combined with additional authentication factors and group-based policies. Sharing a single certificate across all employees reduces accountability and makes revoking an individual user difficult.

## 6. Comparing EAP-TLS and VPN Models

| Feature | EAP-TLS in 802.1X | TLS-Based VPN | IPsec/IKEv2 VPN |
|---|---|---|---|
| Primary purpose | Wired/wireless network port access control. | Create VPN tunnel over a TLS session. | Create IPsec tunnel via IKE SA and CHILD SA. |
| Auth protocol | EAP-TLS carrying TLS handshake. | TLS handshake; can authenticate client via certificate. | IKEv2 AUTH using signature/certificate; may use EAP depending on config. |
| Intermediary role | Authenticator relays EAP to AAA server. | VPN gateway terminates or delegates authentication. | IKE peer/gateway negotiates SAs and policies. |
| Common identities | Device, user, or workstation. | User, device, or workload. | Site gateway, device, or remote access user. |
| Authorization outcome | Network port, VLAN, ACL, or network role. | VPN group, routes, target networks, and ACLs. | Traffic selectors, SA, routes, and IPsec policies. |
| Revocation checks | Authentication server per CA/OCSP/CRL policy. | VPN gateway per certificate status policy. | IKE peer/gateway per certificate status policy. |

Do not use a single certificate profile for all scenarios if purpose, EKU, SAN, trust domain, or identity mapping rules differ. Profiles must accurately reflect the peer role and system policy.

## 7. Private Key Management for EAP-TLS and VPN

Private keys are the decisive factor for impersonation if compromised. In network access deployments, keys may reside on workstations, mobile devices, network appliances, or gateways. Each device class needs appropriate protection.

Measures to consider:

- Generate private keys on the device or within the protected boundary where they will be used whenever possible.
- Prefer TPM, smart cards, secure elements, or HSMs for high-impact keys.
- Restrict key-usage permissions by user account or service process.
- Do not distribute the same private key inside OS images or installation packages for multiple devices.
- Protect key files, parent directories, backups, and temporary data if keys are exportable.
- Use per-device or per-principal private keys to support independent revocation.
- Monitor key usage and permission changes.

Non-exportable keys can still be abused if a process authorized to invoke signing operations is compromised. Therefore, control key-calling permissions, usage purposes, process identity, and anomalous activity.

## 8. Revocation and Status Checking in Network Environments

A revoked certificate must cease to be accepted according to policy. This is especially critical for lost devices, departing employees, compromised gateways, or exposed private keys.

Common status sources:

- **CRL:** certificate revocation list issued by the CA.
- **OCSP:** online status query for an individual certificate.
- **Internal management mechanisms:** registry or supplemental blocklists for devices and principals.

The system must define:

1. Which component is responsible for checking certificate status.
2. Which CRL/OCSP sources are accepted and how signature/freshness is verified.
3. Behavior when the responder or status source is unavailable.
4. Maximum allowed lifetime for cached data.
5. How already-established network sessions or tunnels are terminated when a certificate is revoked.
6. How revocation updates are synchronized across authenticators, VPN gateways, and authentication servers.

Checking status only at handshake time may be insufficient if a tunnel remains open for a long time. Organizations must decide whether to periodically re-evaluate, bound session lifetimes, require re-authentication, or terminate sessions upon revocation notices.

## 9. Post-Authentication Authorization Policies

Certificates establish identity per profile; network policies establish permissions. Decisions can rely on multiple attributes:

| Attribute | Usage Example |
|---|---|
| Principal ID | Link certificate to a managed account or device. |
| Organization / tenant | Scope resources within an organization. |
| Environment | Distinguish test and production access permissions. |
| Device status | Reject lost, quarantined, or unmanaged devices. |
| User group / role | Apply network policies by job group. |
| Certificate profile / EKU | Accept only certificates with the right purpose. |
| Network context | Evaluate connection type, network location, or risk level per policy. |

Do not encode all network privileges inside a self-declared SAN attribute. Permissions must come from an authoritative governance source and be evaluated at access time.

For example, a device successfully authenticated with EAP-TLS might only be placed into an onboarding VLAN. Only after completing updates and passing compliance checks does the system grant access to the production work VLAN. A VPN user may be allowed access to support systems while denied access to management networks. These are post-authentication authorization decisions.

## 10. Controlled EAP-TLS Deployment

A typical deployment workflow includes:

1. Classify subjects to be authenticated: devices, users, or both.
2. Design separate CAs and certificate profiles for supplicants and authentication servers.
3. Define SAN, EKU, KU, algorithms, validity periods, and revocation policies.
4. Configure trust stores on supplicants to accurately verify the EAP server.
5. Configure trust stores and client certificate validation policies on the AAA server.
6. Configure authenticators and protected AAA channels.
7. Define how identities map to groups, tenants, and network privileges.
8. Test issuance, renewal, revocation, missing intermediates, and responder connectivity failures.
9. Test server certificates with mismatched identities to ensure supplicants reject them.
10. Test devices without certificates, expired certificates, and certificates from unauthorized CAs.
11. Monitor authentication outcomes, authorization decisions, and configuration changes.

Roll out by device group or network zone, with rollback plans and controlled emergency access mechanisms. Fallback accounts or methods must not become permanent bypass paths around authentication policy.

## 11. Controlled Certificate-Based VPN Deployment

For VPNs, the workflow must clearly establish the protocol type and certificate roles:

1. Determine whether the VPN is TLS-based or IPsec/IKEv2.
2. Determine which peers present certificates and whether mutual authentication is required.
3. Build distinct profiles for VPN gateways, users, devices, or site peers.
4. Configure trust anchors and identity validation rules on each side.
5. Match peer IDs against SAN/Subject per protocol policy.
6. Protect private keys on clients and gateways; restrict processes allowed to use them.
7. Map principals to minimal VPN groups, traffic selectors, routes, and ACLs.
8. Configure CRL/OCSP and policies for unavailable status sources.
9. Define session lifetimes, re-authentication, and tunnel termination upon revocation.
10. Test out-of-scope access, mismatched names, wrong CAs, and unavailable keys.

For IKEv2, verify both the IKE identity and the peer certificate. For TLS-based VPNs, verify the gateway hostname and the client certificate if client certificate authentication is enabled. Do not infer appropriate network access merely from tunnel establishment.

## 12. Failure Scenarios and Diagnostics

| Symptom | Possible Cause | Diagnostic Direction |
|---|---|---|
| Supplicant rejects EAP server | Trust anchor or server name mismatch; expired cert; wrong EKU. | Check trust store, SAN, chain, validity, and server profile. |
| AAA server rejects client certificate | Disallowed CA, expired/revoked cert, unmappable SAN. | Check chain, CertID/serial in issuer context, status, and registry. |
| TLS/EAP-TLS fails on long chains | Incompatible EAP fragmentation, MTU, or size limits. | Check fragmentation support, ordering, and message sizes. |
| Auth succeeds but no network access | Misconfigured AAA policy, VLAN, ACL, or authenticator config. | Check authorization attributes and how the authenticator enforces them. |
| VPN tunnel fails to establish | Peer cert, IKE ID, AUTH signature, or algorithm mismatch. | Check trust, IDi/IDr, profile, validity, and IKE algorithms. |
| Tunnel up but resources unreachable | Incorrect routes, traffic selectors, ACLs, or authorization. | Check post-authentication network policies. |
| Certificate revoked while session remains active | Checked only at handshake; no re-authentication or session termination. | Review session lifetime, status updates, and disconnect mechanisms. |
| Multiple devices share one identity | Certificate/key copied or issued as shared credential. | Audit issuance workflow and migrate to individual identities. |

Diagnostic logs should record failure stage, error code, certificate fingerprint, issuer, mapped principal, and policy decision. Do not log private keys, passwords, MSK/EMSK, TLS traffic secrets, or session secrets.

## 13. Example: Employee Device Accessing Corporate Wi-Fi

An organization wants company-managed devices to access internal Wi-Fi using EAP-TLS. Each device is issued an individual certificate containing a verified device identifier. The private key is generated in the device's protected storage and only the network authentication component is permitted to use it.

Workflow:

1. The device connects to the 802.1X-protected SSID.
2. The authenticator requests EAP identity and forwards the exchange to the AAA server.
3. The AAA server and supplicant perform the EAP-TLS handshake.
4. The supplicant verifies the server certificate; the AAA server verifies the chain and device certificate.
5. The device proves private-key control in the TLS handshake.
6. AAA maps the SAN or verified identifier to the asset record and checks device status.
7. Authorization policy places the device into the work VLAN, onboarding VLAN, or denies access.
8. The authenticator enforces the outcome; authentication and authorization events are logged.

If a device is lost, the organization revokes the certificate, updates status, and applies existing session termination policies. If a device is merely removed from the managed group, the registry and policy must remove corresponding access even if the certificate has not expired.

## 14. Example: Remote User Accessing VPN

A user is issued a personal certificate for VPN authentication. The gateway presents a server certificate; the client verifies the gateway against its trust store and configured identity. The gateway requests a client certificate, verifies the chain and `clientAuth` purpose, validates proof of private-key control, and maps the principal to an access group.

A user in the support group may be granted access to support servers while denied access to management networks. If the certificate is valid but the principal is inactive or the device is marked lost, the gateway denies or restricts the connection per policy. If the certificate is revoked while a tunnel is active, session management must ensure the tunnel is re-evaluated or terminated within the defined time window.

If the VPN uses IKEv2/IPsec, the gateway and client perform peer authentication in IKE_AUTH using certificates and AUTH signatures per configuration. Once the tunnel is established, IPsec keys protect traffic; the certificate authenticated the peer rather than directly encrypting individual data packets.

## 15. Common Design Mistakes

| Mistake | Risk | Control |
|---|---|---|
| Supplicant trusts any cert from a broad CA | Can connect to rogue EAP servers. | Verify both trust chain and server identity. |
| Server accepts any cert from a public CA | Outsiders may hold valid certs without network authorization. | Restrict CAs, profiles, and client identity mapping. |
| Treating outer EAP identity as verified identity | Sender can self-declare a username or device name. | Rely on certificate verification and authoritative registry. |
| Sharing one cert/key across many devices | Difficult accountability and individual revocation. | Issue certificates and private keys per device or principal. |
| Treating EAP-TLS and all VPNs as the same protocol | Misconfigured roles, profiles, or verification workflows. | Distinguish EAP-TLS, TLS VPN, and IKEv2/IPsec. |
| Assuming tunnel success grants access to all networks | Over-privileged access beyond need. | Enforce minimal VLANs, routes, traffic selectors, and ACLs. |
| Checking revocation only at handshake | Long-lived sessions persist after certificate revocation. | Enforce session lifetimes, re-authentication, and termination mechanisms. |
| Neglecting AAA channel protection | Auth results or keying material can be exposed/altered. | Protect AAA channels, authenticate peers, and restrict access. |
| Logging keying material | Exposes session secrets or authentication keys. | Log only required metadata and error codes. |
| Using device certificates in place of user identity | Cannot identify who is operating a shared device. | Combine device and user authentication when policy requires. |

## 16. Deployment Checklist

Before placing EAP-TLS or certificate-based VPNs into production, verify:

1. The exact model is identified: EAP-TLS/802.1X, TLS-based VPN, or IPsec/IKEv2.
2. Roles of supplicant, authenticator, authentication server, and gateway are clearly separated.
3. Server and client certificates have appropriate profiles, SAN, KU, EKU, and algorithms.
4. Clients properly verify the identity of the EAP server or VPN gateway.
5. Servers verify client certificate chain, identity, status, and purpose.
6. Proof of private-key control is verified in the handshake; private keys are never transmitted over the network.
7. Private keys are protected and restricted to authorized users/processes.
8. AAA channels are protected; keying material is transferred only as needed by protocol and role.
9. Certificate identities map to authoritative principals, tenants, and groups.
10. Network access is constrained by appropriate VLANs, ACLs, routes, traffic selectors, or roles.
11. Certificate authentication is separated from posture assessment and business authorization.
12. CRL/OCSP and policies for unavailable status sources are defined.
13. Handling exists for active sessions when certificates are revoked or devices are lost.
14. Issuance, renewal, rotation, revocation, and decommissioning procedures exist.
15. Tested mismatched names, wrong CAs, expired, revoked, missing intermediates, unavailable keys, and wrong network permissions.
16. Logs correlate certificates, principals, decisions, and sessions without containing secrets.

EAP-TLS and VPNs can both use certificates to establish cryptographic identities for devices, users, or gateways. EAP-TLS serves network access control via EAP/802.1X; TLS-based VPNs use TLS handshakes, while IPsec/IKEv2 uses IKE peer authentication and may support EAP per configuration. In all models, a certificate is only an input to authentication. Systems must properly verify peers, protect private keys, map identities under control, and apply least-privilege network access while managing revocation and active sessions throughout the connection lifecycle.
