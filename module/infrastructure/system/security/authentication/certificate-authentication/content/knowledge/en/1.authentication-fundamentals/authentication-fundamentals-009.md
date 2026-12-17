# When a Certificate Identifies a Device but Is Insufficient to Authenticate the User

A digital certificate can prove that a connecting device possesses the private key corresponding to the public key in the certificate. That helps the system identify and assess the trust of the device. However, **identifying a device does not mean authenticating the person using the device**.

One computer can be shared by multiple users. A phone can be picked up by someone else. A server can run multiple workloads or serve multiple accounts. A device certificate typically represents a machine, endpoint, or technical component; it does not by itself identify the person sitting in front of the screen or the person requesting a business action.

This lesson distinguishes device identity from human identity, explains the limitations of certificate-based authentication, and presents how to combine device authentication with user authentication to create a controllable working session.

## 1. What Does a Digital Certificate Prove?

A digital certificate is a data structure signed by a Certificate Authority (CA). It binds a public key to an identity or a set of attributes according to issuance policy. The verifier checks the signature and certificate chain, then uses the public key to verify proof that the connecting party possesses or controls the corresponding private key.

In device authentication, a certificate may contain or map to information such as:

- Device identifier in an asset management system.
- Endpoint identifying DNS name or URI.
- Organization, managing unit, or deployment environment.
- Key usage purposes restricted via Extended Key Usage (EKU) or certificate policies.
- Issuing CA information and validity timeframe.

In mutual TLS (mTLS), the server requests the client to present a certificate. The client proves control of the private key by participating in the TLS handshake. The server checks the certificate against its trust policy. If the certificate represents a corporate laptop, the accurate authentication result is: **the connection comes from a recognized device that proved control of that device's key**.

This result does not by itself answer these questions:

- Who is logged into the laptop?
- Is that person an employee with an active account?
- Did that person authenticate recently?
- Does that person have permission to view records, approve transactions, or access the requested data?
- Is the person using the device an authorized subject, or someone borrowing or hijacking control of the device?

This is a core boundary to preserve when designing systems.

## 2. Distinguishing Device Identity from User Identity

Device identity describes a technical asset or endpoint. User identity describes a human subject or system-managed account. The two identities may be linked at a given moment, yet they have different lifecycles and authentication evidence.

| Attribute | Device Identity | User Identity |
|---|---|---|
| Subject | Laptop, phone, server, specialized appliance | Employee, customer, administrator, operator |
| Typical evidence | Device certificate and private key control | Passkey, personal certificate, password combined with MFA, identity provider method |
| Lifecycle | Enroll, issue, renew, replace, revoke, retire | Create account, change roles, lock account, offboard, recover |
| Question answered | Which endpoint is connecting? | Who is requesting access? |
| Typical risks | Lost device, key extraction, compromised firmware or OS | Credential leak, account takeover, phishing, stolen login session |
| Common related decisions | Is the device managed and compliant with policy? | Is the user permitted to perform the action? |

For example, a laptop is issued a valid corporate certificate. In the morning Employee A logs in; in the afternoon Employee B uses the same laptop. The device certificate remains identical across both sessions. If the system relies solely on that certificate, it has no basis to distinguish A from B.

Another scenario is a reception desk computer. A certificate can confirm the machine belongs to the organization's reception desk. Operators at the desk rotate across work shifts. The system still needs to authenticate each person and attribute actions to the acting person's account.

## 3. Why a Device Certificate Cannot Authenticate the User

There are several independent reasons. They must be evaluated in the threat model rather than collapsed into an assumption that if the device is trusted, the user is trusted too.

### 3.1. One Device Can Have Multiple Users

Device certificates are typically installed at the machine level, OS certificate store, or security hardware. Multiple accounts on the same machine can share connections authenticated with that certificate.

Therefore, device identity cannot distinguish individuals. To attribute actions to the performing person, the application needs authentication evidence tied to each user account.

### 3.2. Devices Can Be Borrowed, Lost, or Hijacked

A certificate can remain valid after a device is taken from its owner. If the private key can be used without verifying user presence, whoever holds the device can establish connections bearing the device identity.

Even when the private key cannot be exported from hardware, malware running on the device can attempt to ask the hardware to perform signing operations. Resistance to key extraction protects the key, but does not by itself prove the legitimate person is controlling the device.

### 3.3. A Certificate Does Not Prove Current Login State

A certificate may be valid for months or follow the organization's renewal cycle. It does not automatically change when a user logs out of the OS, changes shifts, or has their account locked.

If an application treats a valid certificate as proof of a fresh user session, it uses a device signal beyond what that signal proves.

### 3.4. Attributes in Certificates Depend on Issuance Policy

Subject or Subject Alternative Name (SAN) fields only carry meaning according to how the CA issued them and how the verifying system maps them. A machine name, asset ID, or device URI does not become a user identity just because an application reads that string.

Do not infer human identity from a device name, IP address, hostname, or an arbitrary CN field. The system must validate the certificate per trust chain, intended usage, permitted identifiers, and published mapping rules.

## 4. Distinguishing Three Commonly Confused Authentication Outcomes

A clear design must distinguish three questions:

1. **Device authentication:** which device is connecting and is there valid proof of key control?
2. **User authentication:** who is requesting the operation and is that person's identity proof valid?
3. **Access evaluation:** is the authenticated identity permitted to perform the action on this resource in the current context?

For example, a device certificate identifies laptop D-104. The user logs in with a passkey and is confirmed by an identity provider as account U-27. The system then checks whether U-27 has permission to access a specific record, while also confirming D-104 remains managed and meets device policy.

Possible outcomes are:

- Valid device, valid user, appropriate permissions: allow.
- Valid device, unauthenticated user: require login.
- Valid user, but device is revoked or non-compliant with policy: deny or require remediation workflow.
- Both identities valid, yet user lacks permissions on the resource: deny operation.

Successful authentication does not automatically grant all permissions. The final decision also depends on authorization, resource policy, and context.

## 5. Combining Device Authentication with User Authentication

A common workflow can be broken into the following steps:

1. **Establish connection and authenticate device.** The client presents the device certificate. The server checks the certificate chain to a trusted CA, validity period, signature, intended usage, device identifier, and revocation status per policy.
2. **Bind connection to device principal.** The system maps the validated certificate to an internal device identifier. Never use raw client-declared strings as trusted identities.
3. **Require user authentication.** The user logs in using an appropriate method, such as a passkey, organizational MFA method, or personal certificate with user verification.
4. **Verify user evidence.** The system checks the output from the authentication component or identity provider, including issuer, audience, authentication timestamp, account status, and required assurance claims.
5. **Link both identities in the session.** The application session stores both the verified user principal and verified device principal along with required attributes such as authentication time, assurance level, and applicable policies.
6. **Evaluate permissions per request.** The system evaluates user, device, resource, action, risk, and session state before allowing.

The general flow can be envisioned as follows:

```mermaid
sequenceDiagram
    participant U as User
    participant C as Device
    participant S as Application / Server
    participant I as Identity Provider
    participant P as Policy Decision Point

    U->>C: Open application
    C->>S: Establish TLS and present device certificate
    S->>S: Verify certificate and map device
    S-->>C: Device recognized
    C->>S: Request user login
    S->>I: Forward authentication request
    I->>U: User authentication challenge
    U->>I: Complete passkey / MFA
    I-->>S: User authentication outcome
    S->>P: Evaluate user + device + resource + action
    P-->>S: Allow or deny decision
    S-->>C: Create appropriate session or report denial
```

In practice, the user authentication step can occur inside the application, through an identity federation protocol, or via Single Sign-On (SSO). What matters is that the user authentication result is independently verified and bound to the application session processing requests.

## 6. Choosing an Appropriate User Authentication Method

Authentication methods must match risk level, deployability, and user experience. A device certificate can be an additional signal to evaluate context, but should not be counted as a user authentication factor if it only represents the machine.

| Method | Primary Evidence | Points to Note |
|---|---|---|
| Passkey / FIDO2 | User controls credential and completes user verification per authenticator mechanism | Must verify origin, challenge, RP ID, and verification result; assurance level depends on authenticator and policy |
| Personal certificate on smart card | Personal key issued to user; operation usually protected by PIN or user verification | Must protect card, PIN, issuance, revocation, and verify user is genuinely using the card |
| Password combined with MFA | Secret info and supplementary factor | Phishing resistance and account recovery management must be evaluated |
| SSO via identity provider | Assertion or token issued by trusted issuer post-authentication | Must verify signature, issuer, audience, expiration, nonce/state, and authentication level per protocol |

### Personal Certificates Differ from Device Certificates

A certificate can be issued to an individual rather than a device. For example, a smart card certificate can map to an employee account. In that case, the certificate can participate in user authentication if the system proves that person controls the personal key per policy.

Even so, merely seeing a personal certificate does not guarantee the right person is present. If a card and PIN are shared, borrowed, or stolen, someone else can use them. Therefore, policies may require PINs, presence verification, hardware tokens, reader controls, and lost-card workflows.

Distinguish between:

- Device certificate: key representing a device or endpoint.
- User certificate: key issued and mapped to an individual.
- User verification at authenticator: step confirming the person using the credential, such as PIN or biometrics per authenticator policy.

These three concepts can be combined, yet cannot automatically substitute for one another.

## 7. Binding the Session to Both User and Device

After authentication succeeds, the application should create a session with a clear context. The session can record at minimum:

- Verified user identifier.
- Verified device identifier.
- Authoritative identity provider or issuer.
- User authentication timestamp and achieved assurance level.
- Session creation time, expiration time, and re-authentication time.
- Device attributes needed for policy, such as management state or compliance level.

Every request needs to be checked against the current session and policy. Never rely solely on long-lived cookies or tokens while ignoring account status, device revocation, or permission changes.

### Shared Devices

On shared devices, user sessions must be isolated:

- Each user logs in with their own account.
- Upon logout, tokens and session data of the previous user must be cleared or invalidated by design.
- The next person must authenticate with their own identity.
- Do not store user credentials in shared areas readable by others.
- Screen locking or re-authentication may be required when switching users or when a session is idle beyond a defined timeout.

The device certificate can still reside on a shared machine. It only tells the application which device group the endpoint belongs to; it must not be used to inherit the previous user's session.

### Re-Authentication for Sensitive Operations

A logged-in session is not permanent proof for every action. Operations such as approving payments, changing security settings, granting administrative rights, or exporting sensitive data may require re-authentication.

Re-authentication policy should consider:

- Time elapsed since last user authentication.
- Assurance level of the method used.
- Sensitivity level of the action.
- Risk signals or device changes.
- Requirement to verify user presence at execution time.

If only checking whether the device certificate is valid, the system could allow someone holding an already logged-in device to execute a critical action without verifying that person's identity or intent.

## 8. Protecting Private Keys and Device Certificate Lifecycles

Device authentication is only trustworthy when certificate issuance and management workflows are controlled. Key principles include:

**Issuance and Enrollment**

- Issue certificates only after verifying the device belongs to the organization or meets enrollment workflow criteria.
- Link the certificate to the device identifier in the asset management inventory.
- Restrict key usage purposes, such as client authentication, per policy.
- Record issuer, issuance time, validity period, managing owner, and renewal process.

**Key Protection**

- Prefer storing private keys in a TPM, secure element, or equivalent security hardware when supported by the platform.
- Assess whether keys can be exported and who can ask the device to sign.
- Apply least privilege to key stores and services using keys.
- Monitor abnormal signing requests, authentication failures, and malware indicators.

Non-exportable keys help reduce the risk of copying keys to another device, but do not guarantee the OS is clean or the user is the device owner. Device controls and user authentication must be combined.

**Renewal, Revocation, and Retirement**

- Renew before certificate expiration through a controlled workflow.
- Revoke or disable the device identity when lost, stolen, retired, or no longer permitted to connect.
- Have procedures for compromised keys or suspected abuse.
- Update device status in management systems and access policies.
- Verify CRL, OCSP, or revocation status sources appropriate for architecture and availability requirements.

Revoking a device certificate does not automatically lock user accounts logged in on other devices. Conversely, locking a user account does not automatically revoke device certificates. Both lifecycles must be managed independently and coordinated during incidents.

## 9. Common Design Mistakes

| Mistake | Risk | How to Address |
|---|---|---|
| Treating device certificate as user identity | Cannot distinguish shared machine users or someone hijacking the device | Authenticate users separately and bind both principals to the session |
| Using machine name or CN as user ID | Wrong identification, untrustworthy mapping | Verify SAN and map against an authoritative enrollment registry |
| Assuming a key in a TPM is sufficient | Malware can still request signing; person holding machine may be unauthorized | Add user verification, device status, and session protection |
| Assuming unexpired certificate means device is still secure | Certificate not yet expired, yet device may be lost or compromised | Check revocation and device management status |
| Sharing one account on kiosks or workstations | Cannot attribute actions to individuals | Separate accounts, per-shift or per-session auth, and per-user logging |
| Treating successful login as granting permissions | Users can access beyond authorized permissions | Check authorization for each resource and action |
| Keeping sessions indefinitely because TLS authenticated the device | Others can use an open session | Enforce timeouts, logout, session locking, and re-authentication |

## 10. Logging and Traceability

When investigation is needed, logs must distinguish who authenticated and which device was used. A useful event record can include:

- Authenticated user principal and authentication source.
- Verified device principal and related certificate or certificate identifier.
- Device and user authentication outcomes.
- Timestamp, application, resource, and action.
- Policy decision: allow, deny, or require additional authentication.
- Denial reason or risk signal that triggered policy.

Do not log private keys, passwords, PINs, secret tokens, or sensitive authentication data. When recording certificate traces, log only necessary identifying information per security policy and retention period.

If logs only record "client certificate valid" without recording the user principal, the system can prove a device connected but cannot reliably attribute actions to the individual who performed them.

## 11. Testing Trust Boundaries

Testing should not stop at valid certificate and successful login cases. Scenarios where device identity and user identity diverge must be tested:

| Scenario | Expected Outcome |
|---|---|
| Valid device, no user logged in | Confirm device only; require user authentication before accessing functions needing human identity |
| Valid device, User A logged in | Session binds User A with verified device |
| User A logs out, User B uses same device | B must authenticate with own account; does not inherit A's session |
| Device certificate expired or revoked | Reject or apply remediation workflow per device policy |
| User locked while device certificate remains valid | Do not create new user session |
| Valid user on non-compliant device | Reject or restrict per policy; do not ignore device state |
| Valid user lacking permissions on resource | Deny action at authorization step |
| Session expired or operation requires re-authentication | Require user to re-authenticate |
| Device lost after logging in | Revoke or block device, invalidate related sessions per system capability |
| Certificate has SAN not mapping to enrolled device | Reject mapping or route to controlled enrollment workflow |

Beyond functional tests, also test:

- Certificates from untrusted CAs.
- Certificates with wrong intended usage or wrong identifier.
- Certificates valid by signature yet revoked.
- Compromised private keys or cloned device configurations.
- User logging out while a request is in flight.
- Account locked or permissions changed while session remains active.
- Token or cookie replayed from another device.
- Multiple users logging in sequentially on the same machine.

Test results must demonstrate that the system does not turn a device trust signal into proof of human identity.

## 12. Design Decision Framework

Before introducing certificate authentication into a system, clearly determine:

1. **Who or what does the certificate represent?** Device, workload, service, or individual? CA policy and identity mapping must answer this question.
2. **How is proof of key control generated?** Where is the key stored, can it be exported, who can request signing, and is user presence verification required?
3. **Who is requesting the operation?** How does the system authenticate the user and check account status?
4. **In which session are the two identities linked?** Are users isolated on shared devices? Are expiration and re-authentication enforced?
5. **Where are access permissions decided?** Does the system evaluate user, device, resource, action, and risk?
6. **What happens when an identity is revoked?** Are certificate revocation, account locking, session invalidation, and incident logging coordinated?

A secure design typically keeps both principals separate and combines them in policy decisions. This approach helps the system know which device is used, who is using it, and whether the specific action is permitted.

## Conclusion

A device certificate is useful evidence for identifying an endpoint and verifying control of a private key. It does not by itself prove the identity of the person using the endpoint. In environments with shared devices, lost devices, or hijacking risks, this distinction is especially critical.

Authenticate devices and users with evidence tailored to each subject, bind both identities within a time-bounded session, and evaluate permissions by resource and action. Doing so lets certificates fulfill their proper role in authentication architecture without creating a false sense of security that a valid device equals a valid user.
