# Distinguishing IKE VPN, EAP-TLS, and SSH Certificate Authentication

Certificate- or public-key-based authentication can power IKE VPNs, EAP-TLS network access, and SSH logins, yet they solve problems at different layers. IKE negotiates and authenticates IPsec security associations; EAP-TLS is an authentication method within the EAP framework commonly used for network access control and also transportable inside IKEv2; SSH authenticates servers or users within a remote administration session. These mechanisms are not three names for the same protocol.

Confusion arises because all three can employ digital signatures and public keys. However, certificate formats, signed data, verifiers, identity mapping, and authorization policies differ. X.509 certificates used in IKE or EAP-TLS are not automatically compatible with SSH certificates. Nor is a CA trusted for VPNs implicitly trusted to authenticate SSH users.

This lesson compares the roles, authentication flows, trust models, and deployment risks of IKE VPNs, EAP-TLS, and SSH certificate authentication. The content focuses on general protocol and security principles, independent of programming languages and deployment platforms.

## 1. Three Mechanisms Solving Three Different Scopes

Before comparing details, clarify the layer each mechanism protects.

| Mechanism | Primary Scope | Typically Authenticated Parties | Direct Outcome |
|---|---|---|---|
| IKE for IPsec VPN | Establish and manage Security Associations for IPsec | Two IKE peers, such as gateway-to-gateway or user device-to-gateway | IKE SA and one or more Child SAs negotiated |
| EAP-TLS | Authenticate a peer via EAP method using TLS | EAP peer and EAP server; mutual authentication depth depends on profile and TLS flow | EAP outcome and keying material for network access control |
| SSH certificate authentication | Authenticate SSH server or SSH user in an SSH session | SSH client verifies host; SSH server verifies user | Host/user identity accepted within the SSH session |

IKE is a key management protocol for IPsec. It authenticates peers and negotiates parameters to create SAs protecting IP traffic. EAP is a framework carrying authentication methods; EAP-TLS is a method in which TLS supplies authentication and establishes keying material. SSH is a remote-access protocol in which host and user authentication are distinct steps of an SSH session.

### An Architecture Can Combine IKE and EAP-TLS

In remote-access VPNs, IKEv2 can establish the session with the gateway while users authenticate via EAP-TLS inside the IKEv2 exchange. The gateway proves its identity with an IKE certificate, and the user authenticates via EAP-TLS against a backend authentication server. Thus, IKE and EAP-TLS can serve as complementary components within one VPN solution.

SSH is normally a separate administrative access channel—for instance, an operator logging into a server after the network connects. A user's SSH certificate does not substitute for an IKE certificate or EAP-TLS certificate merely because the same person uses them.

## 2. IKE in IPsec VPNs

IKE (Internet Key Exchange) negotiates cryptographic parameters, authenticates peers, and establishes Security Associations so IPsec protects traffic. In modern deployments, IKEv2 is commonly used; IKEv1 message details and authentication differ, so IKEv2 diagrams should not be applied verbatim to IKEv1.

### What Does IKEv2 Do?

- Negotiates versions, algorithms, and key-exchange parameters.
- Establishes shared secrets and session keys via Diffie-Hellman exchanges and nonces.
- Authenticates identities of both peers per configured method.
- Negotiates Child SAs, traffic selectors, and IPsec traffic protection parameters.
- Supports rekeying, updating, and deleting SAs over the connection lifecycle.

IKEv2 typically features two main exchange phases. `IKE_SA_INIT` negotiates initial parameters and performs key exchange. `IKE_AUTH` authenticates peers, negotiates configuration, and establishes the initial Child SA. Subsequent exchanges manage or alter SAs over their lifecycle.

### Certificate Authentication in IKEv2

A peer can use digital signatures to prove control over the private key matching a certificate. In the authentication flow, the peer sends identity details, required certificates, and `AUTH` authentication payloads. The other party verifies the signature per IKE rules, checks the certificate, and maps identity per policy.

With signature authentication, certificates typically travel in `CERT` payloads; `CERTREQ` may indicate CAs a peer requests or accepts to aid certificate-chain selection. The CA list in `CERTREQ` is a protocol hint for selecting certificates. It neither replaces trust stores, proves path validity, nor grants access permissions.

Verifiers must check:

- Certificate path to a configured trust anchor.
- Validity period, signatures, algorithms, and CA constraints.
- Key Usage, Extended Key Usage, and profile suited for IKE authentication.
- Revocation status per policy.
- Whether the IKE identity in the ID payload matches the identity represented by the certificate.
- Whether the `AUTH` signature is valid against the public key and current IKE context.

### IKE IDs and Certificate Identities

IKE defines identifier types such as IP addresses, FQDNs, user FQDNs, or other protocol-defined types. Receivers must verify the relationship between the ID declared in the IKE exchange and certificate attributes per configured rules. Never check only the CA while ignoring ID alignment.

For example, a gateway may authenticate using a certificate containing `vpn.partner.example`. If the peer declares a mismatched ID or the certificate does not represent the expected gateway, a valid CA chain alone does not suffice to accept that identity.

### Direct Authentication vs. EAP Inside IKEv2

IKEv2 supports multiple authentication methods. In one setup, both peers authenticate using certificate-based signatures. In another remote-access setup, the gateway authenticates via certificate while the initiator authenticates via EAP. EAP-TLS can be the EAP method used for the user.

Inspect actual configuration and flows to see who authenticates via IKE `AUTH` and who authenticates via EAP. Never infer that every certificate in a VPN connection operates under the same mechanism.

## 3. EAP-TLS in Network Access Control

EAP (Extensible Authentication Protocol) is a framework enabling diverse authentication methods to exchange messages between peer, authenticator, and authentication server. EAP-TLS is a method using TLS to execute authentication and derive keying material.

EAP-TLS commonly appears in network access control such as wired/wireless access over 802.1X. It can also operate in certain remote-access architectures, including EAP carried inside IKEv2.

### Three Roles in EAP

| Role | Responsibility |
|---|---|
| EAP peer | Device or user requesting network access and participating in the EAP method |
| Authenticator | Access-control enforcement point; relays EAP messages and enforces network access based on received outcomes |
| EAP server | Executes the EAP method, validates certificates, and determines auth outcome per policy; typically integrated with AAA |

In the 802.1X model, the authenticator may be an access point or network switch. It typically relays EAP to the authentication server over a backend protocol such as RADIUS. The authenticator is not necessarily where full peer certificate chains are constructed and validated.

### General EAP-TLS Flow

    EAP peer  <---- EAP ---->  Authenticator  <---- Backend ---->  EAP server
       |                          |                                  |
       +--------- TLS handshake inside EAP-TLS ---------------------+
       |<---- verify server cert / prove peer identity ------------->|
                                  |
                           EAP Success/Failure
                                  |
                         Network access decision

The diagram simplifies relay roles. EAP messages pass through the authenticator to the EAP server; the TLS handshake runs between the peer and EAP server per the EAP-TLS method.

### Certificates in EAP-TLS

In EAP-TLS, the EAP server presents a TLS certificate so the peer verifies server identity; the peer presents a client certificate per the authentication method so the EAP server verifies peer identity. Both sides must validate certificates and prove private-key control according to the profile and EAP-TLS version in use.

Peers must verify EAP server identity, including trust chain and expected server name. If a peer accepts any certificate from a broad CA without checking server identity, attackers can exploit overly broad trust configs to impersonate authentication servers.

The EAP server must verify client certificates per profile: accepted CAs, validity, purpose, revocation status, identity attributes, and key control. After authentication, AAA systems map identities to accounts, groups, or network policies.

### EAP Success Does Not Equal Unlimited Access

An EAP success outcome indicates the authentication method passed per policy. The authenticator and AAA system must still enforce access decisions—such as assigning VLANs, network roles, ACLs, or service scopes. Access can be constrained by user, device, management state, location, and risk level.

A user might authenticate via EAP-TLS yet be placed only onto an isolated network or specific service group. Never treat EAP-Success as permission for every resource.

## 4. Certificate Authentication in SSH

SSH (Secure Shell) establishes a secure channel for remote access, command execution, or data transfer. SSH features server authentication and user authentication. SSH certificates can serve both roles, yet those roles must be kept separate.

In many SSH implementations supporting certificates, certificates are signed by an SSH CA in an SSH certificate format. A common example is the OpenSSH certificate format. They are not X.509 certificates by default and cannot be fed directly into X.509 validation workflows of IKE or EAP-TLS.

### Host Certificates and User Certificates

| SSH Certificate Type | Who Checks It? | What Does It Prove? |
|---|---|---|
| Host certificate | SSH client | Connecting server represents the host principal certified by the SSH CA |
| User certificate | SSH server | Logging-in user holds a user cert accepted by the SSH CA and proves private-key usage |

Host certificates simplify managing server trust without distributing individual host keys to every client. User certificates simplify managing login permissions via CAs and principals instead of adding individual public keys to every account.

### Verifying Host Certificates

Clients must verify whether the host CA is trusted for the corresponding host domain, whether the certificate is valid, and whether a principal in the certificate matches the hostname requested by the user. If a host certificate is valid yet principals mismatch the target hostname, the client must reject it.

Host CA trust configurations need clear scope. Do not accept every host certificate from a CA if that CA issues across unrelated environments or domains.

### Verifying User Certificates

SSH servers check trusted user CAs, certificate signature, validity, principals, critical options, and enforced policies. Principals in the certificate must be permitted for the target account. Servers also verify client signatures during public-key authentication to prove control of the corresponding private key.

Attributes or constraints in SSH certificates can limit usage—for instance, source address limits, forced commands, or forwarding capabilities. These constraints must be checked and enforced per exact SSH certificate format rules.

### SSH Certificates Differ from X.509

SSH certificates carry dedicated structures and fields, such as certificate type, key ID, principals, validity timestamps, serial, critical options, extensions, and SSH CA signature. Trust is typically configured separately for host CAs and user CAs. These fields are not X.509 SANs, EKUs, or CRLs/OCSP.

An organization might share a CA key organizationally across systems, yet should never assume X.509 and SSH certificates are interchangeable. Issuance, verification, revocation, and identity mapping must adhere to each protocol's format and policy.

## 5. Comparing Authentication Flows and Signed Data

All three mechanisms can rely on signatures, yet signed data and authentication contexts differ.

| Attribute | IKEv2 with Certificates | EAP-TLS | SSH Certificate Authentication |
|---|---|---|---|
| Goal | Authenticate peers and establish IPsec SAs | Authenticate peer for network access via EAP | Authenticate host or user within SSH session |
| Common cert data | X.509 | X.509 | Supported SSH certificate format |
| Key proof | Signature-based IKE `AUTH` bound to IKE context | TLS handshake and signatures inside TLS | Public-key auth signature bound to SSH session |
| Verifier | Other IKE peer | EAP server and peer by auth direction | SSH client checks host; SSH server checks user |
| Identity to match | IKE ID against cert identity/policy | EAP identity and cert against record/realm | Host or user principal against target name/account |
| Post-auth output | IKE SA/Child SA and traffic policy | EAP result, keying material, and network policy | SSH session with account rights and SSH constraints |
| Authorization | VPN policies, traffic selectors, routes, and ACLs | AAA, VLANs, roles, or contextual policies | Accounts, groups, commands, shell, and session limits |

Never extract a signature from one protocol and verify it inside another. Every protocol constructs distinct transcripts, nonces, contexts, and message formats.

## 6. Separating Certificate Authentication from Authorization in Each Mechanism

### In IKE VPNs

Certificates and `AUTH` authenticate IKE peers. Afterward, VPN policies decide which Child SAs and traffic selectors the peer may negotiate, which subnets it may reach, and which resources it may use. An authenticated gateway does not mean every internal network is allowed across the tunnel.

### In EAP-TLS

Client certificates help the EAP server identify the peer. The AAA system maps identity to a user or device record and determines network access policy. Successful EAP may grant only a restricted network, require posture checks, or assign specific roles.

### In SSH

User certificates help the server verify the logging-in user's identity. Actual rights still depend on OS accounts, groups, SSH configuration, allowed commands, sudo rights, or session limits. A valid user certificate must never automatically confer administrative privileges.

### General Rule

Authentication answers "who is this party and did they prove key possession?". Authorization answers "what may this party do, where, and for how long?". The two decisions must be recorded and verified separately.

## 7. Trust Models and CA Management

Each mechanism uses different trust stores. Manage CAs by purpose, subject type, and scope.

| Mechanism | Where Trust Is Configured | Scope to Constrain |
|---|---|---|
| IKEv2 | Trust store or CA/certificate policy on IKE peers | Allowed gateways, users, site-to-site IDs, and profiles |
| EAP-TLS | Peer trust store to verify EAP server; EAP server trust store to verify clients | Server identity, realm, client profiles, org, and device types |
| SSH | Host CA on clients and user CA on servers per SSH config | Host principals, user principals, accounts, and critical options |

Avoid using one broad CA for every purpose when CAs or profiles can be separated. If sharing a CA, enforce distinct profiles and verification policies. One CA may issue for users, devices, and servers; trusting the CA without checking purpose and attributes widens trust beyond intent.

### Risks of Sharing a CA

- Server certificates may be misused in client contexts if profiles are unchecked.
- Test-environment certificates may be accepted in production.
- Overlapping identities across organizations may be mis-mapped.
- A CA key compromise can impact VPNs, network access, and SSH simultaneously.
- Differing revocation workflows can leave one system trusting a certificate another has already rejected.

### Separating Host and User CAs in SSH

In the SSH CA model, separating host CAs and user CAs limits impact and clarifies purpose. The host CA signs certificates representing servers; the user CA signs certificates representing users. Never place a user CA into host trust stores or vice versa without explicit design and controls.

## 8. Revocation and Certificate Lifecycles

Each system expresses and distributes status differently.

### IKE and EAP-TLS with X.509

IKEv2 and EAP-TLS typically use X.509 certificates. Verifiers may use CRL, OCSP, or other status mechanisms per profile and policy. Verify the right CA, right certificate, response signature, and data freshness. A stale "good" response is not proof a certificate remains unrevoked right now.

### SSH Certificates

SSH certificates include validity fields and serial numbers in SSH format. In some implementations, key/certificate revocation lists (such as Key Revocation Lists in the OpenSSH ecosystem) can reject revoked certificates or keys. Never assume X.509 CRL/OCSP applies automatically to SSH certificates.

### Shared Lifecycle

- Issue certificates after verifying identity and request authorization.
- Protect private keys commensurate with access sensitivity.
- Renew before expiration and re-verify subject status.
- Rotate keys upon changes or suspected compromise.
- Revoke certificates and disable principals when needed.
- Terminate already-established sessions, tunnels, or tokens if policy demands.
- Maintain records of issuance, usage, replacement, and revocation.

Revoking a certificate does not always automatically terminate active sessions. Systems need separate mechanisms to tear down IKE SAs/Child SAs, network access sessions, or SSH sessions if subject status changes mid-connection.

## 9. Common Configuration Mistakes

| Mistake | Potentially Affected Mechanisms | Consequence | Control |
|---|---|---|---|
| Trusting CA without matching identity | IKE, EAP-TLS, SSH | Accepts wrong peer, server, or user | Match IKE ID, server name, EAP identity, or SSH principal |
| Using one broad CA for all purposes | All three | Widens issuance and acceptance scope | Separate CAs/profiles or constrain purposes and namespaces |
| Treating CERTREQ as trust store | IKEv2 | Selects cert from hints while skipping real verification | Independently validate chain and trust anchors |
| Mistaking authenticator for EAP server | EAP-TLS | Misunderstands where TLS and cert validation occur | Distinguish peer, authenticator, and EAP server |
| Skipping EAP server identity verification | EAP-TLS | Peer may connect to rogue auth servers | Verify chain and expected server name |
| Treating EAP Success as full network access | EAP-TLS | Grants access broader than policy | Enforce AAA and network segmentation |
| Using user CA to verify SSH hosts | SSH | Wrong purpose and expanded trust scope | Separate host/user CAs and principals |
| Skipping SSH principal verification | SSH | Valid cert used for wrong host or account | Match principals against target hostname or user |
| Ignoring revocation status | All three | Compromised keys or certs remain accepted | Check status and freshness per mechanism |
| Revoking without terminating sessions | All three | Existing connections continue operating | Maintain workflows to tear down SAs, network, or SSH sessions |
| Treating valid cert as admin permission | All three | Subjects gain excessive privileges | Separate authentication from resource/action authorization |

## 10. Choosing a Mechanism by Requirement

Choosing a mechanism should begin with the resource to protect and connection type, then determine the authentication method.

| Requirement | Typically Suitable Mechanism | Key Design Questions |
|---|---|---|
| Secure link between two gateways or two IP networks | IKE/IPsec | Which peers may establish tunnels and which traffic selectors are allowed? |
| Wired/wireless network access by user or device identity | EAP-TLS over EAP/802.1X | Which EAP server is trusted, which client certs accepted, and which network granted? |
| User authentication for remote server login | SSH user cert or public-key auth | Which user principals may enter which accounts and with what commands/rights? |
| Authenticating SSH servers | SSH host certificate | Which host principals must match target names and which host CA is trusted? |
| Remote-access VPN with user auth over EAP | IKEv2 combined with EAP-TLS if supported | How is gateway authenticated, how is user authenticated, and how does AAA authorize? |

Do not pick EAP-TLS merely because it uses TLS, or SSH certificates merely because an X.509 CA already exists. Protocols must fit the connection layer, credential format, and operational model.

## 11. Integration Example: Remote-Access VPN with IKEv2 and EAP-TLS

An organization allows employees to access internal networks remotely. The VPN gateway uses IKEv2; employees authenticate via EAP-TLS against the organization's authentication server.

General flow:

1. Device and gateway run `IKE_SA_INIT`, negotiating algorithms and exchanging keys.
2. In `IKE_AUTH`, the gateway presents its certificate and authentication proof so the device verifies gateway identity.
3. The gateway requests user authentication via EAP.
4. EAP-TLS runs a TLS handshake between peer and EAP server; peer checks server cert, and EAP server validates client cert per profile.
5. The EAP server maps the client cert to an account, checks status, and sends the authentication outcome and policy attributes over AAA.
6. The gateway receives the outcome and applies VPN policies, such as access groups or network scopes.
7. IKEv2 completes authentication and negotiates Child SAs/traffic selectors per policy.
8. When an account is locked or a certificate is revoked, the system executes workflows to terminate sessions and update access states.

In this design, the gateway certificate and user certificate serve different roles. IKEv2 builds the IPsec tunnel; EAP-TLS authenticates the user; AAA and VPN policies decide which networks the user can reach. Do not collapse these three outcomes into one `certificate-valid` flag.

## 12. Example: SSH CA for Users and Servers

An organization manages many administrative servers. Instead of distributing individual host keys to every client and user keys to every server, the organization operates scoped SSH CAs.

- The host CA signs certificates for server hostnames.
- SSH clients trust the host CA within managed server domains and verify principals match target hostnames.
- The user CA signs certificates for user principals.
- SSH servers trust the user CA and verify certificate principals are permitted for target accounts.
- Certificates carry short or policy-aligned lifetimes alongside critical options and needed constraints.
- When personnel leave or keys are exposed, the organization revokes certificates, updates revocation lists, and terminates active sessions if needed.

A valid user certificate only authenticates the user under CA and principal rules. Rights to run administrative commands still depend on accounts, groups, command policies, OS permissions, and approval processes. Likewise, a valid host certificate authenticates the server to clients without granting user login privileges.

## 13. Security Testing and Verification

Testing must verify exact mechanisms, roles, identities, and post-authentication policies.

| Scenario | IKE/VPN | EAP-TLS | SSH Certificate |
|---|---|---|---|
| Untrusted CA | Reject IKE peer | Reject server/client cert by verifying side | Reject unconfigured host or user CA |
| Valid cert with wrong identity | Reject if IKE ID mismatches | Reject if server/client identity mismatches policy | Reject if host/user principal mismatches |
| Wrong private-key proof | Reject AUTH | TLS handshake fails | Public-key authentication fails |
| Expired or revoked cert | Reject per status policy | Reject per status policy | Reject per SSH validity/revocation policy |
| Right identity lacking rights | Deny corresponding traffic selectors or VPN rights | Deny corresponding VLAN/role or network access | Deny corresponding account/command rights |
| Auth status source unavailable | Enforce defined fail policy | Enforce defined EAP/AAA policy | Enforce defined CA/identity policy |
| Subject disabled mid-session | Verify SA/tunnel termination | Verify network session disconnect | Verify SSH session termination |

### Required Negative Tests

- Certificate issued by the right CA yet using the wrong profile.
- Overlapping identities across two organizations or tenants.
- CAs sharing the same name yet holding different public keys.
- Host certificate presented as user certificate or vice versa.
- EAP peer mistakenly trusting rogue authentication server due to skipped server-name checks.
- IKE peer sending an ID mismatching its certificate.
- SSH certificate with principal mismatching target hostname or account.
- Certificate revoked while stale status remains in caches.
- Subject authenticates successfully yet requests out-of-scope actions.
- CA removed while existing sessions or permissions remain unrevoked.

Run tests in isolated environments using test CAs and keys. Never alter trust stores, revoke certificates, or kill sessions on production systems without an approved plan.

## 14. Deployment Checklist

Before deploying, confirm corresponding items for each mechanism:

### IKE/IPsec

1. Clearly determine IKEv1 vs. IKEv2 and the authentication method used.
2. Define expected peer IDs and how they match certificates.
3. Constrain trust anchors, CAs, profiles, and algorithms.
4. Treat `CERTREQ` only as a selection hint, never a substitute for verification.
5. Configure CRL/OCSP or status mechanisms with appropriate freshness.
6. Restrict traffic selectors, routes, and network access per peer.
7. Maintain procedures to terminate SAs when identities or privileges are revoked.

### EAP-TLS

1. Identify peer, authenticator, and EAP server in the architecture.
2. Peer verifies EAP server certificate and identity.
3. EAP server verifies client certificate and proof of possession per profile.
4. Client identities map to accounts/devices with clear namespaces.
5. AAA decides VLAN, role, or access scope; EAP Success never grants unlimited access.
6. Certificate and account statuses have clear cache/failure policies.
7. Mechanisms exist to disconnect sessions when subjects are locked or revoked.

### SSH Certificates

1. Separate host certificates and user certificates.
2. Host CA and user CA have clear trust scopes.
3. Principals are verified against target hostnames or accounts.
4. Validity, critical options, extensions, and revocation status are checked.
5. Account, command, and session permissions are constrained separately.
6. Issuance, renewal, revocation, and CA replacement workflows exist.
7. Never treat an SSH CA as an X.509 CA without an explicitly designed conversion mechanism.

## 15. Key Takeaways

IKE, EAP-TLS, and SSH certificate authentication may all employ certificates or digital signatures, yet they serve different layers. IKE manages keys and authenticates peers to establish IPsec SAs. EAP-TLS is an EAP method using TLS to authenticate peers through an authenticator to an EAP server. SSH certificate authentication authenticates hosts or users in SSH sessions using supported SSH certificate formats.

IKEv2 can combine with EAP-TLS in remote-access VPN authentication flows, so the two mechanisms are not mutually exclusive. In every case, clearly determine who authenticates whom, which certificate format applies, what data is signed, which identities must match, and who makes authorization decisions.

A trusted CA does not automatically grant permissions. Valid certificates do not replace status checks, principal mapping, or resource policies. Secure deployment requires separating trust stores and profiles by purpose, verifying server/peer/principal identities, handling revocation, constraining permissions, and terminating active sessions when status changes.
