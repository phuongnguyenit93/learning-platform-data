# Certificate authentication — Authenticating with certificates in PAM

## 1. What problem do certificates solve?

In Privileged Access Management (PAM), passwords are not the only way to prove identity. Administrators, devices, gateways, or workloads can authenticate using a private key bound to a certificate issued by a trusted party.

**Certificate authentication** is a mechanism that uses a certificate and proof of possession of the corresponding private key to authenticate. A certificate provides a signed binding between a public key and identity attributes under the issuer's policy.

A typical example is mTLS: client and server authenticate each other with certificates over a TLS connection. In PAM, this mechanism can be used for:

- Workstations or administrators accessing the management portal.
- Gateways authenticating to target systems.
- Agents or workloads authenticating to a vault to obtain short-lived permissions.
- Internal services calling permission-management APIs.
- Certain administrative paths using hardware authenticators and appropriate certificates.

The value of this mechanism goes beyond eliminating password typing. It enables cryptographic keys, time-bound credentials, separating identity from shared secrets, and automating the authentication lifecycle.

However, a valid certificate does not automatically mean the subject has full permissions. PAM must still verify resources, roles, approvals, access windows, and risk conditions.

This lesson focuses on X.509 certificates, especially in mTLS, while distinguishing them from other certificate types to avoid applying the wrong trust model.

## 2. Certificate, private key, and identity are three different concepts

### 2.1. Public key and private key

An asymmetric key pair consists of:

- **Private key:** protected by the subject and used for appropriate cryptographic operations.
- **Public key:** used by the verifier to check the corresponding proof.

In an authentication mechanism, the subject proves it can use the private key. The private key does not need to be sent to the server for the server to verify it.

If a private key is stolen or used without authorization, someone else can impersonate the subject within the scope the mechanism accepts that key. Therefore, protecting the private key is just as important as protecting a password.

### 2.2. A certificate is not a copy of the private key

A certificate typically contains:

| Component | Meaning |
|---|---|
| Public key | Key bound to the certified identity or attributes |
| Issuer | CA or subject that signed the certificate |
| Certificate identifier | Typically includes serial and issuer for management and revocation |
| Subject and identity attributes | Information used to describe or map the subject |
| SAN if present | Name or identifier forms per the certificate profile |
| Validity period | Start and end times of validity |
| Constraints and usage purposes | Limits how the certificate or key may be used |
| Issuer signature | Enables verifying integrity and issuance source along a trust chain |

Certificates are generally not secrets in the sense of a private key. Copying a certificate alone is not enough to complete an authentication mechanism that checks proof of possession of the private key.

Even so, certificates may contain internal information such as system names, identities, or organizational addresses. They should not be exposed publicly or logged in full indiscriminately.

### 2.3. Certified identity depends on the issuance process

A CA's signature does not by itself prove that all information in a certificate is accurate for PAM's needs. The relying party must understand what the CA verified and for what scope it is authorized to issue.

For example:

- A device certificate can prove a key belongs to a managed device.
- A user certificate can bind to a personal identity under an enrollment process.
- A workload certificate can bind to a service, environment, and deployment unit.
- A server certificate can be used to authenticate the service a user connects to.

Do not use a device certificate to implicitly conclude that the person sitting at the machine is a specific administrator.

## 3. Trust model and certificate chains

### 3.1. Root, intermediate, and end-entity certificates

A common model consists of:

~~~text
Configured trust anchor
    → Intermediate CA authorized to issue
        → End-entity certificate of a user, device, or service
~~~

The verifier constructs and validates the certificate path according to policy. Seeing a certificate with a signature is not enough; it is necessary to know that the signature leads to an accepted trust anchor and that all constraints along the path are satisfied.

Typical checks relate to:

- Valid signatures and a trusted certificate path.
- Validity periods of the certificates per validation rules.
- CA roles and intermediate certificate constraints.
- Appropriate key and certificate usage purposes.
- Algorithm policies and applicable constraints.
- Revocation status according to design.
- Whether the resulting identity matches what the application requires.

Use appropriate verifiers and libraries rather than writing partial signature checks and treating them as full certificate validation.

### 3.2. Server trust store differs from client-authentication trust store

A system may trust public CAs to verify external websites. That does not mean every certificate from those CAs should be accepted for privileged login.

For client authentication into PAM, explicitly define:

- Which CAs or trust domains are accepted.
- Which certificate profiles apply to which identity types.
- The environment and scope for which the CA issues.
- How certificates map to internal principals.
- Which roles may be granted after authentication.

If the application only checks "certificate signed by a CA in the trust list" and lets the user in, the scope of who can sign in may be far wider than intended.

### 3.3. Self-signed certificates do not automatically become trustworthy

A self-signed certificate has no chain to another CA. It is only accepted when an appropriate trust-establishment mechanism exists, such as configuring a trust anchor or pinning via a governed process.

Do not disable all certificate checks simply because internal infrastructure is used. Doing so removes the identity verification foundation this mechanism requires.

If pinning is used, prepare key rotation, revocation, and trust-update procedures. An unmanaged pin configuration can cause outages or force operations teams to keep an unsafe key indefinitely.

## 4. How does mTLS authentication work?

### 4.1. One-way TLS and mTLS

In server-authenticated TLS, the client verifies the server certificate to identify the connected service. The client may authenticate with a password or another mechanism at the application layer.

In **mutual TLS — mTLS**, the server also requires the client to present a certificate and prove possession of the corresponding private key per the protocol.

Conceptual flow:

1. The client connects to the service.
2. The client verifies the server's identity and certificate.
3. The server requests a client certificate per configuration.
4. The client presents an appropriate certificate and produces proof using its private key.
5. The server verifies the trust path, attributes, and proof.
6. The application maps the identity and then checks permissions.

Specific steps depend on the protocol and implementation. Do not invent a custom protocol that "sends a certificate over HTTP and grants login," because sending a public certificate does not prove the sender possesses the private key.

### 4.2. Server authentication still matters

Having a client certificate is no reason to skip server checks. The client must verify it is connecting to the right service, including verifying the server identity via the appropriate mechanism, such as DNS names in SAN for hostname-based TLS connections.

If an administrator bypasses warnings or the client is configured to accept any server certificate, they could connect to an impostor service or the wrong environment. Client authentication does not replace authenticating the opposite side.

### 4.3. mTLS does not automatically grant application permissions

After mTLS succeeds, the application only knows a subject satisfied the authentication mechanism. It still needs to decide:

- Is the subject a human, device, or workload?
- Which internal principal corresponds to it?
- Is that principal still active?
- Does it have permission to call this API or open this session?
- Are approvals sufficient and still within the window?
- What is the scope of this authorization grant?

A workload authenticated to a vault to retrieve one secret must not automatically infer administrative rights over the entire vault.

## 5. Mapping certificates to PAM identities

### 5.1. Do not rely solely on display names

Subject or Common Name may be human-readable, but is not necessarily unique, stable, or suitable for granting permissions.

For example, two different CAs could issue certificates with the same Subject. Someone who changes their name may also need to keep their internal principal unchanged. Therefore, a mapping rule with an explicit trust scope is needed.

A conceptual model:

~~~text
Accepted trust domain or issuer
    + identity type
    + identifier attribute defined in profile
        → internal principal
~~~

If the profile uses a URI-format SAN for identification, use only values in the exact namespace and format accepted by policy. An illustrative example might be:

~~~text
Subject type: human
Profile identifier: urn:example:pam:user:engineer-17
Internal principal: engineer-17
Environment: production
~~~

This encoding only illustrates the model. Do not assume every product natively supports the same SAN format or the same mapping rules.

### 5.2. Separate identity from role

Do not grant full administrator simply because the Subject contains the word "admin" or because the requester could supply that attribute when requesting a certificate.

Roles must be decided by an authoritative assignment source or policy. If certificate attributes are used for permission mapping, the issuance process must strictly control who receives which attributes, for what scope, and for how long.

A useful principle:

~~~text
The certificate answers: which identity does this key belong to according to a trusted source?

PAM policy answers: what is that identity allowed to do in the current request?
~~~

### 5.3. User identity and connection identity on targets

A PAM gateway may authenticate a user via one mechanism, then authenticate to the target system using the gateway's certificate or a technical account.

In that case, the target system may only see the gateway identity or technical account. The link must be preserved:

~~~text
Operator
    → PAM session
    → request and approval
    → gateway identity or credential used on target
    → target session and actions
~~~

Do not describe a gateway certificate as if the target system directly authenticated the human operator.

If passing identity via a proxy or headers, the backend must trust data only from an authenticated, protected hop. Client-supplied headers do not replace a certificate or a trusted assertion.

## 6. Certificate authentication in PAM flows

```mermaid
flowchart TD
    A[User or workload requests connection] --> B[Verify target service identity]
    B --> C[Present certificate and prove private key possession]
    C --> D[Check chain, validity, purpose, and status]
    D --> E{Certificate and proof valid?}
    E -- No --> F[Deny and record appropriate reason]
    E -- Yes --> G[Map to principal per trusted source]
    G --> H[Check permissions, approvals, time, and context]
    H --> I{Conditions met?}
    I -- No --> F
    I -- Yes --> J[Issue bounded session or lease]
    J --> K[Monitor lifecycle, expiration, and revocation]
```

### 6.1. Interactive human access

Certificates can form part of a user authentication mechanism. For sensitive permissions, it must still be determined whether that method satisfies MFA, authentication freshness requirements, and device conditions.

If the key is stored only in an easily copied file, the assurance level differs from a hardware-protected key with appropriate user verification.

### 6.2. Workload authentication to a vault

A workload can use a short-lived certificate to authenticate and then receive credentials or a lease scoped to the right service.

Avoid turning the same certificate and key into a shared identity across all deployments. When many workloads share one key, revocation and accountability become harder.

Scope must distinguish service, environment, and role. A development workload's certificate should not automatically receive production credentials merely because the application name matches.

### 6.3. Short-lived certificates for JIT

A design may issue certificates only after a request is approved and cap certificate expiration by the access window:

~~~text
certificate_not_after <= approved_access_end
session_end <= min(
    certificate_policy_limit,
    approved_access_end,
    session_start + maximum_session_duration
)
~~~

The second formula is an application-policy requirement, not automatic behavior of every TLS session. The system must actually enforce session limits and corresponding conditions.

If a certificate is exchanged for an application token, the token has its own lifecycle. Certificate expiration or revocation does not automatically guarantee all issued tokens immediately become invalid.

## 7. Certificate and key lifecycle

### 7.1. Enrollment and identity bootstrap

Before having a certificate, it is necessary to verify who or which workload is allowed to receive it. This is initial trust establishment, often called bootstrap or enrollment.

Key questions:

- Who can request issuance?
- What evidence confirms the identity?
- Who is allowed to set attributes in the request?
- Does the CA independently verify or replace untrusted attributes?
- Is it verified that the subject can use the corresponding private key?
- Under what conditions are renewals or re-issuances permitted?

Users should not be allowed to enter an admin-named Subject themselves and automatically receive a high-privilege certificate. A certificate signing request is not proof of authority for every attribute inside it.

### 7.2. Key generation and protection

Private keys may be protected by software mechanisms, OS key stores, or hardware such as TPM, smart cards, or HSMs depending on the architecture.

Determine:

- Where the key is generated and whether it can be exported.
- Which subjects or processes are permitted to use the key.
- Whether a PIN, user verification, or device conditions are required.
- How anomalous usage is detected.
- How revocation works if the device is lost or the subject becomes inactive.

Hardware does not automatically prevent all abuse. A compromised endpoint can attempt to ask the hardware to sign on the user's behalf within permitted bounds. Protecting the device and key-usage permissions remains essential.

Do not send private keys through tickets or commit them to source code. If a process strictly requires key distribution, assess risks and protect the distribution channel; do not treat it as an ordinary file copy.

### 7.3. Issuance and validity period

Certificate profiles must match the subject type and purpose. For example, in TLS client authentication, policy may require usage attributes suitable for client authentication.

Short lifetimes reduce the usage window of a compromised credential, but increase reliance on issuance or renewal availability. Balance based on risk and operational capability.

Do not pick multi-year lifetimes just to avoid designing renewal. Also do not pick very short lifetimes without monitoring and recovery when the issuing service fails.

### 7.4. Renewal differs from key rotation

- **Renewal or issuing a new certificate:** creating a certificate with a new validity period per procedure.
- **Key rotation:** generating a new key pair and transitioning to using that key.

A renewal may still reuse the old key if policy allows; do not report that keys were rotated when in fact only the certificate was replaced.

When there are signs of key compromise, re-issuing a certificate for the same key does not address the root cause. Address the key, associated certificates, and created sessions or tokens.

### 7.5. Transitioning without unintended disruption

During a certificate or CA change, a transition window may be needed. Clearly manage:

- Which parties have received the new trust anchor or chain.
- When the new certificate takes effect.
- Until when old certificates and keys remain accepted.
- How to roll back if errors occur.
- How old trust is removed after the transition.

Do not leave a "temporarily accept both old and new" configuration in place indefinitely.

## 8. Revocation and handling expired certificates

### 8.1. When is revocation required?

Situations may include:

- Lost device or suspected key compromise.
- Staff departure or loss of eligibility.
- Compromised or decommissioned workload.
- Certificate issued with incorrect attributes.
- Compromised CA or issuance process.
- Change in permissions or trust domain.

Revoking a certificate and revoking application permissions are related but not identical. Someone might still hold a valid certificate while having lost PAM permissions; the application must check current permission status.

### 8.2. CRL, OCSP, and status-checking policies

A system may use Certificate Revocation Lists (CRLs), status queries like OCSP, local status information, or another appropriate model.

Specify:

- Which component performs the check.
- Update frequency and acceptable data age.
- How stale data is handled.
- How unknown status is handled.
- Behavior when the status source is unavailable.
- Maximum revocation latency the design meets.

A prior "good" result does not prove a certificate has not been revoked right now if the data is stale. Conversely, a network error should not be interpreted as "definitely not revoked."

For privileged access, behavior when status cannot be verified must be decided in advance based on risk. If an emergency path exists, that path needs separate controls; do not silently disable revocation checks.

### 8.3. Short-lived certificates do not eliminate all revocation needs

Short lifetimes limit a certificate's remaining usage window. However, if a certificate is still valid during an incident, the organization still needs to know how to block the identity, stop further issuance, and handle already-created permissions.

Do not claim "no revocation needed" solely because credentials are short-lived. Explicitly explain what latency the organization accepts and what supplementary controls exist.

### 8.4. Expiration does not automatically close all connections

A TLS session established while a certificate was valid may persist past certificate expiration if the application does not enforce additional limits.

Similarly, revoking a certificate does not necessarily make all open connections vanish automatically. Mechanisms are needed to:

- Block new connections.
- Limit session duration.
- Re-evaluate or terminate sessions upon revocation signals.
- Handle session resumption according to deployment capabilities and policy.
- Revoke downstream entitlements, tokens, or leases as needed.

Testing must reach actual outcomes at enforcement points, not merely observe a certificate record changing status.

## 9. Is certificate authentication MFA?

Not all certificate authentication is MFA.

If a process has a private key file and can use it on its own, that mechanism primarily provides proof of key possession. Password-protecting the file does not by itself prove that every login verifies a second factor per PAM requirements; the key may already be unlocked and cached in memory.

A mechanism using a smart card or authenticator with a protected key and user verification via PIN can satisfy multiple factors when properly designed and verified. Base conclusions on enforced capabilities, not merely device names.

Also distinguish:

- User performed MFA when requesting the certificate.
- User performs MFA when using the certificate.
- Device holds a valid certificate.
- User is present and verified for the current action.

These four things do not substitute for one another.

For sensitive operations such as credential checkout or changing PAM policy, a fresh or stronger authentication step may be required. A valid certificate does not automatically keep authentication evidence fresh forever.

Workloads have no human to enter a PIN or receive an OTP on every run. They need a proper machine-identity authentication model, key protection, least privilege, and revocation mechanisms rather than sharing employees' interactive MFA factors.

## 10. Distinguishing X.509 from SSH certificates

Both contain the word "certificate," yet their ecosystems do not share all structures and rules.

| Aspect | X.509 in TLS | User certificates in a certificate-capable SSH system |
|---|---|---|
| Typical model | Certificate path up to a trust anchor | Trusted SSH CA keys configured per deployment |
| Identity attributes | Subject, SAN, and related profiles | Principals and attributes per SSH format and policy |
| Verification purpose | TLS-layer authentication, followed by application authorization | Authenticating SSH login and applying related restrictions |
| Revocation mechanism | Per deployed X.509 status model | Per SSH system's own capabilities and configuration |
| Interchangeability | Cannot directly serve as an SSH certificate | Not automatically accepted by X.509 verifiers |

Therefore, do not take an X.509 CRL configuration or SAN rule and assume it applies intact to SSH certificates.

In PAM, short-lived SSH certificates can be used for an approved request, but trusted CAs, principals, validity periods, login restrictions, and revocations must be managed separately. Login certificates still do not replace command policies or OS-level permission limits.

## 11. Illustrative policy and verification logic

### 11.1. Policy model

The configuration below expresses intent only, not syntax for a specific product:

~~~yaml
certificate_authentication:
  use_case: "workload-to-pam-vault"
  certificate_family: "x509"
  trusted_domain: "production-workload-pki"

  validation:
    verify_certificate_path: true
    enforce_validity: true
    enforce_applicable_constraints: true
    require_client_auth_usage: true
    check_revocation_according_to_policy: true

  identity_mapping:
    source: "approved-certificate-profile"
    bind_issuer_scope_and_identity: true
    unknown_principal_action: "deny"
    certificate_text_does_not_assign_admin_role: true

  authorization:
    require_active_principal: true
    restrict_to_workload_environment: true
    issue_scoped_short_lived_lease: true

  sessions:
    enforce_application_lifetime: true
    handle_revocation_for_existing_sessions: true

  operations:
    monitor_expiry: true
    record_issuance_and_revocation: true
    protect_private_keys: true
~~~

How `require_client_auth_usage` is enforced depends on the verifier and profile. Do not merely store a value in config while ignoring verification results at the TLS layer.

### 11.2. Service-side pseudocode

~~~text
authenticate_and_authorize(connection, request):
    peer = get_verified_peer_from_trusted_transport(connection)
    require(peer.certificate_path_is_valid)
    require(peer.proof_of_private_key_possession_is_valid)
    require(peer.certificate_meets_profile_and_status_policy)

    identity = map_trusted_certificate_identity(peer)
    require(identity.exists)
    require(identity.active)

    require(request.scope_matches(identity.allowed_scope))
    require(required_approvals_are_current(request))
    require(access_window_is_open(request))
    require(current_context_is_acceptable(request))

    result = issue_bounded_access(identity, request)
    audit_without_private_keys_or_reusable_tokens(result)
    return result
~~~

This snippet only illustrates boundaries of responsibility. Variables like `peer.*` should not be populated with arbitrary request information or an unprotected header.

If TLS terminates at a proxy, the backend service does not directly observe the original mTLS evidence. It must trust the proxy through a protected, verifiable mechanism while keeping the identity model clear across every hop.

## 12. Operational evidence and troubleshooting

### 12.1. Lifecycle logging

Events to correlate include:

| Stage | Useful data |
|---|---|
| Enrollment | Requesting identity, evidence, and issuance basis |
| Issuance | Issuer, serial, profile, subject identifier, validity period |
| Usage | Mapped principal, receiving service, outcome, and reason |
| Authorization | Associated request, approval, entitlement, lease, or session |
| Renewal or key rotation | Relationship between old and new credentials, transition timestamp |
| Revocation | Cause, decision timestamp, and status-distribution outcome |
| Termination | Actual session and permission state after revocation |

Serial and issuer help identify a certificate in context. Fingerprints can aid in cross-referencing a specific certificate, but calculation methods must be consistent and must not be used as sole proof of human identity.

Do not log private keys or tokens. Storing raw certificates also requires evaluating sensitive information and practical necessity.

### 12.2. Distinguishing failure classes

When a connection is rejected, distinguish:

- Unable to build a trust path.
- Wrong purpose or profile.
- Not yet valid or expired.
- Certificate revoked or status fails policy.
- Failed proof of key possession.
- Unable to map principal.
- Valid principal but lacks permission.
- Approval or window conditions unmet.

User-facing messages must be sufficient for resolution without over-exposing data. Internal logs can be more detailed under appropriate access controls.

Do not resolve errors by disabling chain checks, skipping server identity verification, or mapping all certificates to an admin account.

### 12.3. Monitoring issuance and expiration

Monitor upcoming certificate expirations, failed renewals, anomalous issuance, and trust store changes.

An application working today does not prove the renewal path works. Test new issuance, key rotation, and trust updates before expiration arrives.

If a CA or signing key is compromised, the incident can affect many identities. Determine scope, prevent unauthorized issuance, update trust, and reissue per plan. Revoking a single end-entity certificate may not be enough.

## 13. Scenario: workload obtaining database credentials via vault

A production service needs short-lived credentials to perform an authorized task. Instead of keeping a shared vault password in config, the service authenticates using a certificate from the production workload trust domain.

Reference flow:

1. The workload is enrolled via a deployment-identity verification mechanism.
2. It uses a protected private key and receives a certificate per profile.
3. When connecting to the vault, the workload verifies the server identity.
4. The vault checks the client certificate, proof of key possession, and status policy.
5. The certificate is mapped to the principal of the exact service and environment.
6. The vault checks the role and issues only database credentials with matching scope and lifetime.
7. Lease issuance and termination activities are recorded.
8. When the workload is decommissioned or suspected compromised, the organization blocks the identity, stops new issuance, and handles associated credentials and sessions.

Critical conditions:

- Development certificates must not map to production roles.
- There is no rule saying "any valid certificate receives the same secret."
- Do not copy one private key into every service.
- Certificate expiration must not automatically be treated as having revoked every previously obtained credential.
- If database credentials were revealed, handle them where they are accepted.
- If certificate renewal fails, the service must behave predictably when current credentials expire.

This example shows certificate authentication is the start of a control chain. Actual permissions must still be granted, bounded, and revoked independently according to their lifecycle.

## 14. Verification before deployment

Testing must cover protocol checks, identity mapping, and permission enforcement.

| Test case | Required outcome |
|---|---|
| Certificate only, unable to use private key | Cannot authenticate |
| Certificate issued by an unaccepted CA | Rejected |
| Certificate not yet valid or expired | Rejected per policy |
| Certificate with unsuitable purpose or profile | Not accepted on this authentication path |
| Admin-like Subject in a different trust scope | Not auto-mapped to an administrative principal |
| Valid identity lacking resource permission | Denied at the authorization layer |
| Device with certificate but user not verified per requirements | Not automatically counted as full user MFA |
| Certificate revoked and status reached enforcement point | New connections blocked per policy |
| Revocation status source unavailable or stale | Behaves per defined rules, not assumed valid |
| Expiration or revocation while session is open | Session and permissions handled per documented mechanism |
| Certificate used to obtain tokens or leases | Independent lifecycle of tokens or leases verified |
| Self-asserted client identity header | Not trusted by backend as verified identity |
| Certificate or CA change | Smooth transition and old trust removed per plan |
| Suspected key compromise | Able to block new issuance and handle related credentials/sessions |
| Post-test logs | Sufficient for correlation and contain no private keys or reusable secrets |

Certificate authentication delivers value when trust chains, proof of key possession, identity mapping, and permission lifecycles are designed together. A valid certificate is only an input to PAM; the system must still ensure the right subject, right scope, right time, and revocable effective permissions.
