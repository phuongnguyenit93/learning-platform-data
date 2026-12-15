# MFA for VPNs, Access Gateways, and RADIUS-Based Systems

## 1. The Problem: Bringing MFA into Network Access Authorization Paths

An organization operates a VPN for remote employees, administrative access gateways, and network devices authenticating via **RADIUS**. Users already have passwords or certificates, yet the organization wants to require **Multi-Factor Authentication (MFA)** before granting access to critical resources.

In modern web applications, authentication can happen directly over OpenID Connect (OIDC) with passkeys. With traditional VPNs or network appliances, the path is often different: the appliance receives a connection request, forwards credentials to a RADIUS server, awaits a decision, and only then opens a network session. Consequently, you cannot simply “turn on MFA at the Identity Provider (IdP)” and assume every VPN path is protected.

For example, a VPN communicates with RADIUS to verify a password. A loose MFA integration might return **`Access-Accept` right after the password succeeds**, and only then send a push notification. If the push is denied or never arrives, the network session **is already open**: MFA is no longer a gating condition for access. A sound design must ensure **the final allow decision** is issued **only after all mandatory evidence has been verified**.

This lesson belongs to the **Identity System Integration** chapter of module `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION`, aiming to **understand the fundamentals of multi-factor authentication and related factors**. This is **general authentication security knowledge**, independent of any specific programming language, VPN product, firewall, or identity vendor.

After this lesson, you will be able to:

1. Diagram the **user → VPN/access gateway (NAS) → RADIUS/AAA → identity source → MFA** flow.
2. Explain the roles of `Access-Request`, `Access-Challenge`, `Access-Accept`, `Access-Reject`, `State`, and RADIUS accounting.
3. Distinguish **PAP, CHAP/MS-CHAPv2, EAP**, OTP/push methods, and federated login via SAML/OIDC.
4. Select an integration model aligned with the capabilities of the **VPN client, gateway, RADIUS server, and IdP**.
5. Enforce MFA policy **prior to granting access**, separating verified evidence from environmental/device signals.
6. Handle timeouts, retransmissions, HA/failover, RADIUS link security, and **fail-closed** decisions.
7. Protect VPN session lifecycles, network permissions, access revocation, and recovery/bypass paths.
8. Build a deployment checklist, test matrix, and incident troubleshooting workflow at an architectural level.

> **Key principle:** MFA is considered **enforced** when the access-granting component permits entry only after **required factors have been successfully verified by the verifier**, bound to the exact user and connection attempt. A sent push notification, a valid password alone, or an ambiguous RADIUS response **is not enough**.

## 2. Roles in an AAA Architecture

**AAA** comprises three related yet distinct functions:

- **Authentication:** who is requesting connection, and what evidence did they prove?
- **Authorization:** which VPN, VLAN, group, application, or resource may that user access?
- **Accounting:** when did the session start/end, how long was it active, and related operational telemetry?

| Component | Role | Example |
| --- | --- | --- |
| **User and endpoint device** | Initiates connection, supplies evidence | Laptop, VPN client, FIDO2/TOTP authenticator |
| **NAS (Network Access Server)** | Access control point, typically acting as the **RADIUS client** | VPN concentrator, firewall, gateway, switch, network access portal |
| **RADIUS server** | Receives AAA messages from the NAS and returns decisions | On-prem AAA server or managed service |
| **Primary identity store / verifier** | Verifies identity or first-factor evidence | Directory, account store, IdP |
| **MFA service / verifier** | Validates additional factors or multi-factor authenticators | TOTP verifier, push service, cryptographic key verifier |
| **Policy engine** | Determines required methods, assurance, and permissions | Rules by group, application, sensitivity, risk |
| **Session/accounting service** | Records and revokes sessions, reconciles privileges | VPN session table, RADIUS accounting, session store |

**The RADIUS client is not the end user.** It is the **NAS/gateway** communicating with the RADIUS server over the RADIUS protocol. Users typically interact only with the VPN client or login portal, while the NAS relays requests and enforces `Accept/Reject`.

### 2.1. Critical trust boundaries

```mermaid
flowchart LR
    U["User + authenticator"] -->|Protected login/connection| G["VPN / Portal / NAS"]
    G -->|RADIUS AAA| R["RADIUS server or proxy"]
    R -->|First-factor auth| I["Identity store / IdP"]
    R -->|Additional factor auth| M["MFA verifier"]
    R -->|Valid decision| G
    G -->|Only after policy satisfied| N["Protected Network / Applications"]
    G -. "Accounting / session state" .-> S["Session and audit systems"]
```

Evaluate these boundaries independently:

1. **Endpoint ↔ NAS:** VPN protocol, TLS, portal, server verification, credential protection.
2. **NAS ↔ RADIUS:** allowed client list, shared secrets/certificates, transport protocol.
3. **RADIUS ↔ directory/IdP/MFA:** accurate account mapping, evidence genuinely verified.
4. **NAS ↔ target network:** grant access only when authentication and authorization policies pass; enforce proper segmentation.
5. **Sessions ↔ revocation system:** never assume deleting an authenticator immediately drops all active VPN sessions.

Every path granting the same privileges—**main VPN, admin portal, mobile clients, local fallbacks, emergency modes, and legacy protocols**—must enter the same risk model.

## 3. What RADIUS Does and Does Not Do

RADIUS is an AAA protocol; by itself, it is **not an MFA method**. It transports requests and decisions between the NAS and the RADIUS server, and can carry payloads for other authentication protocols depending on device support.

| Message | Logical Direction | Meaning in Access Flow |
| --- | --- | --- |
| `Access-Request` | NAS → RADIUS server | Requests authentication/authorization for a connection |
| `Access-Challenge` | RADIUS server → NAS | Asks the NAS/client to perform an additional challenge step supported by the client |
| `Access-Accept` | RADIUS server → NAS | Allow decision per server configuration/policy |
| `Access-Reject` | RADIUS server → NAS | Denies authentication/access |
| `Accounting-Request` and `Accounting-Response` | NAS ↔ accounting server | Records session start/stop/interim updates and usage |

**Crucial point:** `Access-Accept` only indicates the RADIUS server **approved access under its active policy**. It does not inherently carry standardized proof that **the user achieved AAL2, used FIDO2, or completed two independent factors**. Whenever the NAS/RP must decide based on assurance level, you need an **explicit trust contract and mapping rules**, never inferring assurance from packet names.

### 3.1. Simple flow: authenticating before opening the VPN

```mermaid
sequenceDiagram
    participant U as User / VPN client
    participant G as VPN gateway (NAS)
    participant R as RADIUS server
    participant I as Primary verifier
    participant M as MFA verifier
    U->>G: Request VPN connection
    G->>R: Access-Request, context
    R->>I: Verify first-factor evidence
    I-->>R: Result
    alt First factor invalid or account unauthorized
        R-->>G: Access-Reject
        G-->>U: Deny access
    else First factor valid and MFA required
        R->>M: Verify additional factor bound to login attempt
        M-->>R: Success or failure
        alt Both MFA and policy satisfied
            R-->>G: Access-Accept + permitted network rights
            G->>G: Establish VPN session per policy
            G-->>U: VPN established
        else MFA denied/expired/error
            R-->>G: Access-Reject or deny access
            G-->>U: Do not open protected network session
        end
    end
```

This diagram shows a **logical flow**: specific methods may use `Access-Challenge`, out-of-band push, chained RADIUS proxies, or direct SSO protocols. The invariant is **never granting access before MFA is verified when policy requires it**.

### 3.2. `Access-Challenge` and the `State` attribute

Some implementations support RADIUS `Access-Challenge`: the server asks for further input, the NAS displays or forwards the challenge to the user, and then sends a new `Access-Request` carrying the response.

```text
NAS                  RADIUS server                    User
 |--- Access-Request ------>|                           |
 |<-- Access-Challenge -----|                           |
 |    State + message       |                           |
 |------------------------- Display challenge --------->|
 |<------------------------ Receive response -----------|
 |--- Access-Request ------>|                           |
 |    State + response      |                           |
 |<-- Accept / Reject ------|                           |
```

The server-set `State` attribute links **multiple rounds** of one transaction per RADIUS semantics. It **does not replace** binding the challenge to the **exact account, NAS, purpose, usage status, and expiration**. Never treat every client-returned `State` string as valid forever.

**Not every VPN client/NAS can display challenges.** A device supporting only a username/password form may be unable to prompt interactively for a second OTP step. Before selecting a design, verify **both client and gateway capabilities**, not just RADIUS server features.

## 4. Common MFA Integration Models

| Model | How It Operates | When Suitable | Primary Limitations |
| --- | --- | --- | --- |
| **MFA-capable RADIUS server** | Single component or tightly coupled service verifies first and additional factors | AAA platform supports MFA, policies, and state tracking | Product-specific integration, supported methods, and lifecycle |
| **RADIUS proxy/MFA bridge** | NAS sends RADIUS to proxy; proxy checks primary auth via backend and calls MFA service before replying | Legacy gateway only speaks RADIUS while IdP/MFA lives elsewhere | Timeouts, retransmissions, identity mapping, PAP/CHAP constraints, HA |
| **RADIUS challenge–response** | Server returns `Access-Challenge` to prompt for OTP or next step | Client/NAS genuinely supports multi-round challenges | Limited UX/compatibility; phishable if manually entered codes are used |
| **Out-of-band (OOB) push** | After first-factor check, MFA verifier prompts user on registered device | RADIUS client lacks second OTP box but tolerates waiting for approval | MFA fatigue, wait timeouts, binding to exact request |
| **Portal/SSO via SAML/OIDC** | VPN/portal redirects user to an MFA-capable IdP and connects upon verified result | Modern web/VPN gateways supporting identity federation | Must validate tokens/assertions, context/AAL, and close weak fallbacks |
| **Certificates or EAP with local factor** | Cryptographic auth in network protocol; may combine PIN/UV or other factors | Managed devices, 802.1X/VPN supporting EAP and device policies | A standalone machine certificate does not prove human MFA |

**There is no “best model” for every VPN.** Prefer **phishing-resistant** methods such as WebAuthn/FIDO2 via an IdP whenever feasible, especially for privileged access. For devices restricted to legacy RADIUS, an MFA bridge can work provided OTP/push risks, session state, and protocol limits are actively managed.

### 4.1. RADIUS or direct SAML/OIDC?

- If the **VPN/portal has solid SAML/OIDC support**: consider direct IdP integration to leverage WebAuthn/passkeys, assurance policies, reauthentication, and clearer session management.
- If the **appliance only supports RADIUS**: ensure the RADIUS server/proxy enforces MFA and sends `Accept` only after full policy compliance.
- If the **network uses 802.1X/EAP**: evaluate the EAP method, machine vs. user identity, certificate trust, and assurance independently; never try to force web MFA screens blindly inside EAP packets.
- If **machine-to-machine or unattended devices** connect: design workload/device authentication, authorization, and certificates—**never treat that as human MFA**.

Choose based on **device capabilities, threat model, AAL targets, user experience, offline constraints, availability, and observability**.

## 5. PAP, CHAP, MS-CHAPv2, and EAP: Protocol Capabilities Dictate MFA Options

Appliances/NASes use different authentication methods when speaking to RADIUS. They are **not freely interchangeable**; how authentication data travels dictates how proxies can verify credentials and insert MFA.

| Method | General Nature | MFA Compatibility | Security Notes |
| --- | --- | --- | --- |
| **PAP over RADIUS** | NAS sends password info using RADIUS `User-Password` protocol-layer protection | Many proxies can verify password and OTP; still check specific appliance | Traditional RADIUS PAP obfuscation is **not modern end-to-end encryption**; transport must be protected |
| **CHAP** | Challenge/response; does not transmit plaintext password to RADIUS proxy like PAP | Some setups need specific backends or integration modes; no default proxy MFA | Cannot assume a proxy can read the password to split an OTP; check verification and compatibility |
| **MS-CHAPv2** | Legacy challenge–response often seen in older VPN/PPP setups | Varies by NAS, RADIUS server, and MFA vendor | Has well-known cryptographic weaknesses; avoid as a strong choice for new designs |
| **EAP inside RADIUS** | Transports EAP messages between endpoint and EAP server via NAS | Depends on EAP method; supports user/device auth and certain multi-factor architectures | Must evaluate the exact **EAP method**, tunnel protection, and certificates |
| **SAML/OIDC at VPN/portal** | Federated auth outside traditional PAP/CHAP paths | Leverages IdP MFA and passkeys | Secure only when gateway verifies assertions/tokens and closes bypasses |

### 5.1. PAP does not mean “secure password transmission”

In classic RADIUS, `User-Password` uses an **obfuscation** scheme tied to the shared secret and Request Authenticator, not an end-to-end TLS tunnel to the verifier. The path from **user device to NAS** and from **NAS to RADIUS** must be evaluated **separately**. Avoid sending credentials across untrusted networks without proper protection.

Whenever possible, protect NAS–RADIUS links with **RADIUS over TLS (RadSec)** or equivalent infrastructure protection supported by the deployment. TLS between NAS and RADIUS **cannot fix** client–NAS weaknesses, poor password checks, or VPN tunnels opened prior to MFA.

### 5.2. Why you cannot arbitrarily append OTPs to passwords

Some legacy setups offer a single input field and instruct users to type `password+OTP`. This approach depends on proxy parsing rules, delimiters, RADIUS methods, and appliances; **it is not a standard RADIUS feature**.

Drawbacks to evaluate:

- If the NAS uses **CHAP/MS-CHAPv2**, intermediaries may **lack plaintext** from which to split the OTP.
- Users struggle to tell password errors from OTP errors, leading to retries or formatting mistakes.
- Typed OTP codes remain vulnerable to real-time phishing/relay.
- Logging, password length policies, password managers, and client behaviors can expose or mangle the combined string.
- Concatenation does not automatically enforce **single-use OTP** or verify MFA properly.

**Prefer multi-step flows and explicit evidence** whenever supported; if concatenation is unavoidable, test the entire client–NAS–RADIUS–backend chain thoroughly and treat it strictly as a compatibility measure, not a default architecture.

### 5.3. EAP does not automatically mean multi-factor user authentication

For instance, **EAP-TLS** authenticates a client using a certificate and private key. That proves cryptographic possession of the key; if the key belongs to a **device** rather than an individual, it **does not prove a human user** logged in with MFA. Claiming multi-factor assurance requires knowing who the key binds to, whether an activation factor like PIN/UV is required, what the verifier checks, and how policy governs combinations.

For tunneled EAP methods, **validate server certificates and trust policies** to prevent credential harvesting. Never cite the label `EAP` in place of evaluating the specific EAP method's security.

## 6. Proving Sufficient MFA Before Sending `Access-Accept`

Before issuing `Access-Accept`, the architecture must evaluate logic equivalent to:

```text
subject = reliably_identified_account
attempt = pending_VPN_connection_attempt
resource = target_VPN_group_or_gateway

require account_is_active_and_authorized
require primary_authentication_completed_if_required
require MFA_completed_according_to_assurance_policy
require MFA_result.bound_to(subject, attempt, purpose)
require all_challenges_unexpired_and_not_illegitimately_consumed
require no_active_revocation_or_mandatory_block

if all_conditions_met:
    return Access-Accept + permitted_network_attributes
else:
    return Access-Reject or secure_challenge_completion
```

This pseudocode represents **policy logic**, not a standard RADIUS attribute called `MFA_completed`. The integration must **verify MFA outcomes from a trusted source**, never accepting an unverified “approved” flag declared by the NAS or client.

### 6.1. Distinguishing “push sent” from “approved”

Push states may follow:

```text
CREATED -> DELIVERED -> PENDING -> APPROVED -> VERIFIED
                            |           |
                            +-> DENIED  +-> check transaction binding
                            +-> EXPIRED
                            +-> CANCELED
```

Only when a **valid approval** is bound to the exact account, registered device, and VPN login attempt does the verifier mark MFA successful. `DELIVERED` or `PENDING` **is not success**.

If the user taps deny, the challenge expires, the backend fails, or the outcome is indeterminate, **never fall back to `Access-Accept`** for sessions requiring MFA.

### 6.2. Returned network permissions must also match policy

`Access-Accept` may carry authorization attributes depending on NAS and policy—such as groups, filters, or access zones. Those attributes **must never grant broader access** merely because a proxy returned `Accept`. The gateway must enforce permissions for the **exact user, session, and authentication level**.

Privileged access may require phishing-resistant authenticators or extra administrative controls. An account authenticating via password+OTP must not automatically receive admin group membership just because RADIUS authentication succeeded.

## 7. TOTP and Push in Legacy VPNs: Freshness and Timeouts

### 7.1. TOTP in a RADIUS verification

When the NAS can prompt for a second step, the user enters a TOTP code into a separate challenge. The MFA verifier must:

1. Identify the **authenticator registered to that exact account**.
2. Verify the code within the permitted time window.
3. **Reject reuse of an already-used code** within the relevant validity interval.
4. Rate-limit failed attempts per account/authenticator; never reset budgets when a new `Access-Request` arrives.
5. Bind the result to the current **connection attempt** and VPN policy.
6. Issue `Access-Accept` only after the verified state is durably recorded.

**Additional risk:** TOTP is user-entered text; it lacks cryptographic binding to hostname/RP like WebAuthn. Rate limits and single-use checks do not stop codes from being **relayed in real time**.

### 7.2. Asynchronous push and timeout budgets

Traditional RADIUS request/response relies on **timeouts and retransmissions**. A push notification requires the user to unlock their phone and approve, which can outlast a single request cycle. Therefore:

- Align timeout budgets across **VPN client, NAS, RADIUS proxy/server, and MFA backend** together.
- Only **hold requests open** if the full chain supports it within safe resource limits.
- If using `Access-Challenge`/polling, manage **State, request binding, expiry, and round limits**; never spawn a new push on every poll.
- When the overall login attempt expires, cancel pending challenges and **never grant late access** from an approval tapped after cancellation.
- Show the user **which VPN request** they are approving, with a clear deny/report option.

There is **no single universal timeout** across all vendors. Simply cranking timeouts very high can exhaust gateway resources, increase latency, and complicate retransmission handling.

### 7.3. A retransmission is not a new login attempt

A NAS may **retransmit** `Access-Request` if no timely reply arrives. If each retransmission triggers a **new push** or resets OTP state, users get spammed and the system can make inconsistent decisions.

The design should distinguish:

- **Retransmitted requests** belonging to the same login attempt.
- **A legitimately initiated new MFA verification**.
- **A separate request** from another device/source sharing the same username.

Do not rely solely on the RADIUS Identifier (which has a small value space and gets reused) to treat every packet as unique. Track NAS context, request/challenge IDs, and server state properly; if `State` is used, verify its integrity/semantics and lifetime per design.

**Committed success outcomes** may need to be replayed for the **exact bound transaction**, but never allow a prior OTP or push approval to authorize **a different connection**.

## 8. Phishing-Resistant Authentication and Assurance Targets

Some MFA methods combine **two factor categories** yet remain vulnerable to phishing. For example, **password + TOTP** counts as MFA when two independent proofs are verified properly; however, a real-time attacker can lure users into entering both on a spoofed site.

**WebAuthn/FIDO2** cryptographically binds assertions to RP ID/origin/challenge per protocol, defending far better against credential-relay phishing. For VPNs supporting SAML/OIDC, organizations can let the IdP verify passkeys and return authentication claims to the VPN gateway—**provided the gateway actually verifies those claims**.

| Method / Model | Can Satisfy MFA? | Phishing-Resistant at Protocol Layer? | Notes |
| --- | --- | --- | --- |
| Password + TOTP via RADIUS | Yes, if two factor types are verified properly | **Not by default** | Guess-resistant, single-use, not immune to real-time relay |
| Password + push approval | Possible, depending on authenticator and verifier | **Not by default** | Requires anti-push-fatigue controls and request matching |
| Standalone device certificate | Usually proves control of device key | Not human MFA on its own | Must separate device identity from user identity |
| WebAuthn/passkey with proper UV via IdP | Can be multi-factor cryptographic auth | Yes, when RP/origin binding is properly enforced | Must evaluate UV, key protection, assurance, and federation |
| Touch-only cryptographic key (UP), no UV | Proves possession/control of key | Can be protocol phishing-resistant | **Not two factors alone** without another independent factor |

### 8.1. RADIUS does not magically convey “AAL2”

**AAL (Authentication Assurance Level)** in NIST reflects the **entire authentication method and process**. A RADIUS `Access-Accept` does not automatically certify AAL2/AAL3. If the VPN must distinguish tiers:

- Identify which trusted source emits **authentication context**.
- Establish an explicit contract for RADIUS/vendor-specific attributes or **`amr/acr/auth_time`** at the SSO layer, if used.
- Check **agreed semantics** and policies mapped to each VPN group.
- Never treat an attribute like `Filter-Id=admins` as proof of MFA or AAL.
- If mandatory assurance evidence is missing, **deny or require step-up**—never guess.

**Risk signals** such as familiar IP, country, device fingerprint, or compliant-device flags can trigger extra checks, but **never replace a factor** or elevate assurance on their own.

## 9. Protecting RADIUS Links and Credentials

Traditional RADIUS uses UDP and a **shared secret** between NAS and RADIUS server. Never treat that as equivalent to modern TLS protecting every payload field.

### 9.1. Hop-by-hop protection model

```text
User device
   |  VPN tunnel / TLS / EAP method per design
VPN / NAS
   |  RADIUS with peer auth, appropriate transport protection
RADIUS server / proxy
   |  Secure connection, least privilege
Directory / IdP / MFA verifier
```

Verify the following:

1. **Trusted NAS identification:** only authorized RADIUS clients may submit valid requests; maintain explicit client configs and shared secrets/certificates.
2. **Transport protection:** prefer **RADIUS over TLS** (commonly called RadSec) or equivalent link protection supported by appliances/architecture.
3. **Server authentication:** when using TLS/EAP, verify certificates, hostnames, trust chains, and certificate policies properly.
4. **Message integrity:** implement integrity checks and attributes such as **`Message-Authenticator`** per protocol and current security guidance; never rely on weak shared secrets and IP allowlists alone.
5. **Secret management:** shared secrets must be high-entropy, distinct per client group where practical, stored securely, least-privileged, and rotated on schedule.
6. **Network segmentation:** RADIUS listens only on required interfaces/subnets; restrict backend access and secure proxy chains.
7. **No credential logging:** never log plaintext `User-Password`, OTPs, seeds, PINs, private keys, recovery codes, or session tokens.

**Note:** Simply naming a component “RADIUS” does not mean every attribute is encrypted. Inspect the **actual protocol** and each NAS/proxy implementation, especially over untrusted networks.

### 9.2. A RADIUS proxy chain is a trust chain

When requests traverse multiple proxies:

- Every hop must be **authenticated and protected** per requirements.
- Restrict which hops may rewrite attributes affecting username, policy, NAS identity, and authorization.
- Verify proxies do not strip **`State`, `EAP-Message`, `Message-Authenticator`**, or other essential attributes.
- Enforce **realm routing** rules so organizational credentials are never sent to the wrong realm or partner.
- Clearly audit **who made the final decision** and why the NAS received `Accept`.

A single misconfigured intermediary proxy can **bypass MFA** even when the backend RADIUS server is tightly hardened.

## 10. High Availability, Timeouts, and Decisions When MFA Is Unavailable

Adding MFA introduces dependencies: gateway, RADIUS, directory, MFA service, network paths, and user devices. A design that only works under sunny-day conditions creates pressure to **disable MFA during outages**.

### 10.1. Classifying failures

| Failure | Meaning | Appropriate Response |
| --- | --- | --- |
| Wrong password/credential | First-factor authentication failed | Reject; rate-limit attempts; do not spam pushes |
| User denies push | Explicit non-approval received | Reject; alert if abuse indicators appear |
| OTP expired/already used | Evidence no longer allowed | Reject; guide safe retry |
| MFA service unresponsive | MFA outcome cannot be determined | Never treat as MFA success |
| RADIUS server unavailable | Cannot obtain a trusted AAA decision | Enforce disconnect policy; never default to `Accept` |
| One HA node fails, healthy node exists | Can fail over to another verifier | Ensure **shared attempt/consumption state** and identical policy |
| Directory/IdP unreachable | Cannot verify identity/assurance level | Fail-safe; use approved fallback if any, never lower controls |

**Fail-closed** means that when mandatory conditions cannot be verified, **no new protected access is granted**. It does not mean dropping every existing session or crashing every service in all cases; handling existing sessions, emergency services, and standing privileges requires a **dedicated risk-based policy**.

### 10.2. Why “fail-open to preserve connectivity” is dangerous

If a gateway is configured with “RADIUS or MFA timeout → fall back to password-only/local allow”, attackers can exploit service degradation or integration errors to gain entry through a weaker path than advertised.

If the organization requires **break-glass** access for operational continuity:

- Clearly define accounts, resource scope, duration, and purpose.
- Enforce strong alternative controls (e.g., hardware authentication, procedural approvals).
- Block broad access when unnecessary; log and monitor in near real time.
- Test periodically, revoke exceptions post-incident, and conduct independent reviews.

Never turn a local “emergency” account with a shared password into a daily no-MFA login path.

### 10.3. HA and MFA state synchronization

Two RADIUS/MFA nodes can receive the same request due to NAS retries or failover. Synchronize:

- **Attempt/challenge IDs**, expirations, and `PENDING/APPROVED/DENIED/EXPIRED` states.
- **Single-use OTPs**, failed attempt counters, and push/SMS rate limits.
- **Revocations**, enrollment/recovery events, and policy versions.
- **Committed decisions** bound to the exact attempt; never let an old approval satisfy a different request.

If state lives only in one node's memory and a proxy fails over to another node, **duplicate pushes**, OTP replay, or conflicting decisions can occur. HA is not merely having two RADIUS IPs—it requires **consistent state semantics**.

## 11. VPN Sessions, Network Privileges, Accounting, and Disconnection

After `Access-Accept`, the NAS opens a **network access session**. Authentication is complete, yet session security still requires active management.

### 11.1. Authentication, Authorization, and Accounting differ

| Phase | Decision Component | What to Verify |
| --- | --- | --- |
| **Authentication** | Verifier/IdP/RADIUS | User provided valid, fresh, context-appropriate evidence |
| **Authorization** | Policy engine and NAS | Which VPN group, VLAN/resources, and duration are granted |
| **Accounting** | NAS/accounting service | Session start/stop, duration, operational audit |
| **Session enforcement** | Gateway/firewall/RP | Is the token/session still valid, unrevoked, and free of unauthorized elevation? |

RADIUS accounting messages such as `Accounting-Start`, `Accounting-Stop`, or `Interim-Update` (where supported) help correlate sessions and assist investigations. **`Accounting-Start` is not proof of MFA**; it records that access occurred, without proving the verifier checked sufficient factors.

### 11.2. Session lifetime and reauthentication

- Set **idle timeouts** and **absolute/session timeouts** suited to network access.
- Enforce least-privilege access by group, device, and resource; avoid “once on VPN, see everything”.
- When users **elevate privileges**, step-up may be required at the IdP/portal or application layer.
- Do not treat an active VPN session from the morning as proof that **MFA just occurred** for an afternoon administrative change.
- When authenticators change, a device is reported lost, or account status changes, evaluate **terminating active VPN sessions**.

### 11.3. Dynamic Authorization / CoA and Disconnect

Some NAS/RADIUS setups implement **Change of Authorization (CoA)** or **Disconnect** via dynamic authorization (related to RFC 5176). This can update privileges or terminate active sessions **when appliances and infrastructure support, configure, and authenticate it properly**.

However:

- Do not assume all VPN gateways support CoA/Disconnect identically.
- CoA signals must be **authenticated and protected** so unauthorized actors cannot alter privileges or kill sessions.
- Never treat “Disconnect sent” as sufficient: confirm **the session actually terminated** and assess whether other connections/tokens also need revocation.
- For applications behind the VPN, **revoking the VPN** does not automatically destroy previously issued web sessions.

## 12. MFA Bypass Paths to Inspect

| Alternate Access Path | Risk | Control |
| --- | --- | --- |
| **Local accounts on VPN/firewall** | Login bypassing RADIUS/MFA | Restrict, govern separately, reserve for controlled emergencies |
| **Legacy VPN protocols or clients** | Weak auth bypassing modern policy | Disable/restrict legacy flows; test all clients |
| **Direct admin portal** | Web portal with separate login bypassing IdP | Enforce equal assurance and proper authorization |
| **SSH/console management** | Admin channel outside RADIUS policy | Apply proper auth/authorization and harden management plane |
| **Fallback on RADIUS timeout** | Auto-`Accept` or password-only | Fail-safe; explicit approved fallbacks only |
| **Guest/contractor VLANs** | Low-privilege accounts reaching sensitive assets | Network segmentation and post-NAS resource checks |
| **MFA recovery/reset** | Swapping factors via weak email/SMS | Assurance-matched recovery, step-up, and auditing |
| **Misconfigured RADIUS proxy realm/route** | Requests bypass MFA verifier | Control routing, allowlist clients, monitor outcomes |
| **Stale VPN sessions after account lock** | Continued resource access | Session revocation, timeouts, CoA/Disconnect where available |

**Gateway controls are necessary but not sufficient for all resources.** Sensitive applications behind the VPN still require application-layer authentication, authorization, and step-up; VPN never replaces application security controls.

## 13. Enrollment and Recovery Workflows for VPN Users

Adding MFA to a VPN without preparing **enrollment and recovery** forces organizations to turn off policy whenever users replace phones or lose keys.

### 13.1. Initial enrollment

1. Identify **which directory/IdP owns the account** and whether VPN access is authorized.
2. Verify the person authorized to enroll factors per onboarding procedures.
3. Bind the new authenticator to the **exact account** and verify possession with proper evidence.
4. Apply group policies: general users, admins, and partners may have different **assurance floors**.
5. Test first-time VPN login with MFA active; never grant broad access to un-enrolled users.
6. Provision backup authenticators or appropriate recovery codes/support workflows.
7. Send enrollment notifications and log audit records without OTPs, seeds, or private keys.

### 13.2. Replacing a phone or losing a key

- **Old authenticator still available:** reauthenticate with current factor → add/verify new factor → revoke old factor → review active sessions.
- **One factor lost, backup exists:** use approved backup, revoke lost method, and enroll replacement.
- **All factors lost:** follow authoritative account recovery—never rely solely on help-desk verbal claims or knowing a username/employee ID.

**Important:** the VPN might block users from reaching the MFA enrollment portal until they pass MFA—a chicken-and-egg problem. Provide a **restricted, independently protected enrollment/recovery portal** allowing only factor setup without granting full VPN access.

### 13.3. Help desk and exceptions

Support personnel need:

- Identity verification procedures for factor resets that do not rely on easily looked-up data alone.
- Role-based permissions, extra approvals for sensitive accounts, and time limits for exceptions.
- Audit trails recording actor, timestamp, modified method, session correlation, and justification.
- Alerts sent to the account owner via trusted registered channels.
- Mechanisms to revoke suspect sessions/tokens/credentials after incidents.

A **weak recovery channel** can nullify the benefits of strong MFA on the primary VPN login path.

## 14. Three Case Studies to Compare

### Scenario A — Legacy VPN with only a password field

**Current state:** NAS supports password-only RADIUS with no second-step challenge UI. Organization wants to add MFA.

**Evaluation:** An MFA bridge with out-of-band push can work if the appliance supports waiting and policy guarantees `Accept` only after valid approval. Inspect timeouts, retransmissions, MFA fatigue, backend failure behavior, and fallbacks. Where feasible, plan gateway upgrades to support SSO and phishing-resistant methods.

**Avoid:** configuring “allow on push timeout” or accepting a push approval unbound to the login attempt.

### Scenario B — VPN supporting web SSO

**Current state:** VPN redirects to the IdP via SAML/OIDC, and users authenticate with registered passkeys.

**Evaluation:** IdP verifies WebAuthn/UV per policy; VPN/SP/RP verifies assertion/token signature, issuer, audience, subject, expiration, request binding, and assurance context. Enforce session lifetimes and logout/revocation policies.

**Avoid:** treating a successful redirect or any arbitrary SSO token as sufficient without verifying the actual assurance level.

### Scenario C — Admins joining the network via 802.1X with device certificates

**Current state:** Managed laptops hold client certificates; once on the internal network, routes exist to admin systems.

**Evaluation:** Certificates can authenticate the **device**. Distinguish that from the **human operator**; enforce user MFA / phishing-resistant auth or step-up at the admin portal/system per required assurance. Maintain network segmentation and least privilege.

**Avoid:** treating “machine has a trusted certificate” as proof that everyone using that machine passed MFA.

## 15. Deployment Design Checklist

### 15.1. Before choosing a solution

- [ ] Inventory all NASes/VPNs/portals, client types, firmware, and existing auth protocols.
- [ ] Identify actual methods: PAP, CHAP/MS-CHAPv2, EAP, SAML/OIDC; ability to handle `Access-Challenge`.
- [ ] Map identity flows, realm routing, RADIUS proxies, MFA backends, and final decision points.
- [ ] Define **minimum assurance and privileges** for each VPN group/resource.
- [ ] Audit existing local accounts, break-glass paths, recovery, and fallbacks.

### 15.2. During configuration and integration

- [ ] `Access-Accept` sent only after **MFA verified + authorization** checks pass.
- [ ] Retransmissions/polling never spawn duplicate pushes or consume OTPs twice.
- [ ] OTPs are single-use, rate-limited, and bound to the exact account/login attempt.
- [ ] All NAS–RADIUS–backend links are properly protected and mutually authenticated.
- [ ] NAS accurately enforces approved network/access authorization attributes.
- [ ] Timeouts, failover, retries, and MFA backend outage states have fail-safe policies.
- [ ] Sessions, accounting, logout, and credential revocation are managed as distinct lifecycles.

### 15.3. Before enabling for real users

- [ ] Pilot across client types/OSes, poor networks, device changes, and lost-authenticator scenarios.
- [ ] Train users to **approve only push prompts they personally initiated**.
- [ ] Provide secure enrollment/recovery accessible before VPN connection succeeds.
- [ ] Monitor login successes/failures, push spam, rate limits, lockouts, timeouts, and failover.
- [ ] Maintain a rollback runbook **that does not lower protection** and an approved break-glass procedure.
- [ ] Retest all access paths after policy or firmware updates.

## 16. Integration Test Matrix in Authorized Environments

Run only in **lab/staging with authorized test accounts and devices**—never spam real users, send bulk SMS, or disrupt production connectivity.

| Code | Scenario | Expected Result |
| --- | --- | --- |
| **A1** | Wrong password, MFA factor not yet started | `Access-Reject`; no push spam |
| **A2** | Valid password, MFA succeeds for the exact login attempt | `Access-Accept` and only authorized privileges granted |
| **A3** | Valid password, user denies push | `Access-Reject` / VPN stays closed |
| **A4** | Push unanswered before RADIUS timeout | No `Accept` on timeout |
| **A5** | Push approved **after login attempt expired** | Stale approval does not open a new VPN session |
| **A6** | Valid OTP already consumed earlier | Rejected on another session |
| **A7** | Two retransmitted RADIUS requests for same attempt | Does not generate two pushes or unauthorized sessions |
| **A8** | Client/NAS lacks `Access-Challenge` support | Rejects or uses designed flow; never drops MFA |
| **A9** | PAP vs. CHAP/MS-CHAPv2 mismatch on test gateway | Enable only integrations supported across the whole chain |
| **A10** | EAP client uses device certificate | Evaluate device auth separately from user MFA; do not mislabel |
| **P1** | Standard user with valid group policy | Assigned right VLAN/group/permissions |
| **P2** | User lacks assurance required for admin VPN | Denied privileged group despite valid primary auth |
| **P3** | Access via local account/portal/legacy client | No unapproved bypass paths exist |
| **F1** | MFA backend unavailable | Fail-safe; no automatic password-only `Accept` |
| **F2** | Primary RADIUS fails, failover to secondary | Accurate decision; consistent MFA/OTP state |
| **F3** | NAS retransmits while backend is slow | Single logical verification; no push flood |
| **F4** | Wrong shared secret/certificate/client identity | RADIUS rejects or distrusts request |
| **F5** | Proxy corrupts `State` or realm routing | Blocks cross-context authentication/authorization |
| **S1** | Active VPN session while credential is revoked | Enforce disconnect/re-auth policy; do not merely hide in UI |
| **S2** | CoA/Disconnect sent to test NAS | Only authenticated commands execute; verify actual session drop |
| **S3** | Accounting-Start/Stop recorded | Properly logs session without treating accounting as MFA proof |
| **R1** | Lost device, approved recovery used | Grants only needed enrollment/recovery access, not broad VPN |
| **R2** | Multiple rapid pushes triggered for a user | Rate limiting / MFA fatigue detection; victim not coerced |
| **R3** | Factor rotated via API/support portal | Requires policy reauthentication/approval, audit, and notification |

### 16.1. Evidence to retain

Do not rely merely on a “VPN connected” popup. Each test case should capture:

- **RADIUS Access-Accept/Reject/Challenge** result and safely correlatable request ID.
- States of **primary auth, MFA challenge, approval, timeouts**, and policy version.
- Identifiers of **NAS, verification source, realm**, and actual granted groups/privileges.
- Session/accounting records and post-revocation behavior.
- Timings/latencies to validate retries, HA, and asynchronous handling.

Never place **passwords, OTPs, seeds, QR provisioning data, private keys, RADIUS shared secrets, session cookies, or refresh tokens** in logs or shared docs. For user records, use minimal reference IDs and appropriate retention.

## 17. Symptom-Based Troubleshooting

| Symptom | Check First | Avoid Doing |
| --- | --- | --- |
| Valid password yet VPN rejects | Group policy, RADIUS method, IdP mapping, MFA outcome, timeouts | Disabling MFA in production to test |
| Multiple pushes per single login | RADIUS retransmissions, timeouts, idempotency, pending challenges | Raising push limits indefinitely |
| User approves yet VPN times out | NAS/proxy/MFA timeouts, challenge expiry, request binding | Allowing accept before MFA verification |
| Second OTP field never renders | Client/NAS `Access-Challenge` support, PAP/CHAP mode | Blindly concatenating OTP onto passwords without testing |
| User gets `Access-Accept` but wrong VLAN/group | RADIUS attributes, NAS authorization, policy, realm | Assuming `Accept` guarantees proper authorization |
| IdP-locked user still keeps VPN | Session lifetime, Disconnect/CoA, revocation sync | Assuming account lock instantly kills VPN |
| Failover node allows OTP reuse | MFA state store, replication, reuse detection | Storing state solely in single-node memory |
| EAP-TLS device joins network yet app asks for MFA | Device certificate vs. user auth, app policy | Treating app MFA prompt as a misconfiguration |
| Frequent `invalid Message-Authenticator`/client warnings | Keys/certs, RADIUS security config, proxy attributes | Disabling integrity checks to “restore traffic” |

### 17.1. Investigation workflow

1. Identify the **exact test user, NAS, client type, timestamp, realm, and login attempt**.
2. Inspect the RADIUS auth type and **actual proxy traversal path**.
3. Cross-check primary verifier, MFA verifier, request binding, and policy.
4. Review `Accept/Reject/Challenge`, timeouts, retries, and post-connection network permissions.
5. For existing sessions, check accounting, session tables, and revocation mechanisms.
6. Make configuration changes only within authorized scope and regression-test **all bypass paths**.

When account takeover is suspected, **revoke related sessions and authenticators** and audit used privileges—do not merely reset the password.

## 18. Scenario Exercises

### Exercise 1 — “MFA pending” yet VPN already opened

The gateway reports connected immediately after password validation, and only then triggers a phone push. Identify the trust-boundary flaw and show how `Access-Accept` must be sequenced.

### Exercise 2 — One password box, three protocols

The VPN client only has username/password fields; the NAS can run PAP or MS-CHAPv2. A vendor suggests “appending the OTP code to the password”. List at least four compatibility and security test questions before accepting that approach.

### Exercise 3 — Push timeouts and retransmissions

The NAS times out after 15 seconds; users typically respond in 20 seconds. One connection attempt generates three push alerts. Design challenge states, retry handling, overall timeout, and behavior when late approvals arrive.

### Exercise 4 — Two RADIUS nodes, one TOTP code

In a lab, the NAS fails over a retry to a backup node. Both nodes share the same seed yet track TOTP consumption locally, so both return `Access-Accept`. Point out the single-use violation and how to maintain an authoritative state store.

### Exercise 5 — VPN using machine certificates

A corporate laptop authenticates with EAP-TLS using a client certificate and enters the network. An admin concludes “MFA is active because certificates are used”. Distinguish device authentication from user authentication and propose protections for sensitive admin operations.

### Exercise 6 — RADIUS proxy and realm routing

Accounts with one domain suffix route through Proxy A (with MFA); another suffix routes to Server B (password-only). Identify the bypass path, policy standardization steps, and test evidence to collect.

### Exercise 7 — Fail-open during backend failure

When the MFA service stops responding, the firewall falls back to local password-only logins for employees. Analyze the risk, specify a fail-safe policy, and design bounded break-glass access.

### Exercise 8 — Account revoked yet VPN persists

The IdP revokes an account, but the existing VPN session never drops, and the user keeps accessing resources. Explain why credential revocation does not automatically terminate active sessions; propose checks for NAS sessions, accounting, CoA/Disconnect, and app permissions.

### Self-assessment questions

1. What is a NAS, and why is it called a RADIUS client?
2. Distinguish Authentication, Authorization, and Accounting.
3. Does `Access-Accept` itself confirm the user achieved AAL2?
4. How do `Access-Challenge` and `State` support multi-step flows?
5. Why can not every VPN client prompt for an OTP in a second step?
6. Why does concatenating password + OTP pose problems for certain CHAP/MS-CHAPv2 flows?
7. Is password + push inherently phishing-resistant?
8. Why is it a bug for a RADIUS server to return `Accept` while a push is `PENDING`?
9. What must be managed to prevent duplicate pushes when a NAS retransmits?
10. What is the difference between a device certificate and human user MFA?
11. Does fail-closed always mean terminating every existing active session?
12. Why does revoking an authenticator not automatically revoke all VPN/RP sessions?

## 19. Answer Hints and Evaluation Criteria

**Exercise 1:** `Access-Accept` opened access before MFA finished. A sound design waits until the verifier confirms the **right factor, right account, and right login attempt** before returning allow; denial or timeout must not grant access.

**Exercise 2:** Verify the actual RADIUS method, whether proxies ever see the plaintext to split, length/format constraints, credential handling, invalid-code handling, replay protection, timeouts, and recovery. Never assume `password+OTP` is a universal protocol feature.

**Exercise 3:** One logical login attempt must emit only the policy-allowed number of pushes; retransmissions must correlate to the pending challenge with a total expiry and idempotency. Approvals arriving after the attempt expires must never open a new session.

**Exercise 4:** Two independent nodes accepting the same OTP violates single-use. You need atomic consumption state in a shared store with proper consistency/durability before issuing `Accept`.

**Exercise 5:** A certificate can prove the device holds a key. Claiming human MFA requires human evidence and independent factors or a properly verified multi-factor authenticator. Keep network segmentation and step-up at administrative apps.

**Exercise 6:** Realm route B granting the same access without MFA is a bypass path. Enforce consistent policy across all routes, test actual allow/deny behavior, and log by NAS, realm, backend, and factor.

**Exercise 7:** Password-only fallback opens a weak path whenever the backend fails. Fail safe for new access; break-glass must have approved scope, duration, monitoring, and independent controls.

**Exercise 8:** Credentials serve **login-time authentication**; a previously granted NAS VPN session is a separate object. You need session timeouts, verified revocation or disconnect, and accounting correlation; downstream apps may also hold separate web sessions.

**Criteria for a passing solution:** must identify **the NAS enforcement point**, a trusted MFA decision source, **actual protocol/method mechanics**, timeout/retry/HA handling, post-`Accept` session state, and closure of **weaker login paths**—never merely saying “install a RADIUS MFA plugin” while ignoring these conditions.

## 20. Summary

Integrating MFA into **VPNs, access gateways, and RADIUS systems** requires connecting **user authentication, access authorization, and session governance** across multiple components. RADIUS carries AAA decisions, while MFA must actually be verified by the verifier. **`Access-Accept` should open access only when required policy conditions are met**—never merely upon dispatching an OTP/push or checking a password alone.

Choose architectures based on device capabilities for **PAP/CHAP/EAP, RADIUS challenges, push, SAML/OIDC, and IdPs**. Protect RADIUS transport, shared secrets/certificates, realm routing, anti-replay state, retries/timeouts, and failover. When the IdP or MFA service fails, never downgrade to a weak login path without an approved policy. After sign-in, **accounting, session lifetimes, CoA/Disconnect, and application-layer authorization** must still be managed independently.

A trustworthy system does more than show an MFA prompt: it preserves the chain of **verified identity → right factors and assurance → accurate NAS decision → right network permissions → sound session lifecycle and revocation**.

### References

- [RFC 2865 — Remote Authentication Dial In User Service (RADIUS)](https://www.rfc-editor.org/rfc/rfc2865): `Access-Request`, `Access-Accept`, `Access-Reject`, `Access-Challenge`, `State`, and RADIUS attributes.
- [RFC 2866 — RADIUS Accounting](https://www.rfc-editor.org/rfc/rfc2866): Accounting-Request/Response and usage recording lifecycle.
- [RFC 2869 — RADIUS Extensions](https://www.rfc-editor.org/rfc/rfc2869): extensions, `Message-Authenticator` attribute, and related elements.
- [RFC 3579 — RADIUS Support for EAP](https://www.rfc-editor.org/rfc/rfc3579): carrying EAP within RADIUS, `EAP-Message`, and associated checks.
- [RFC 6614 — Transport Layer Security (TLS) Encryption for RADIUS](https://www.rfc-editor.org/rfc/rfc6614): RADIUS over TLS and link protection.
- [RFC 5176 — Dynamic Authorization Extensions to RADIUS](https://www.rfc-editor.org/rfc/rfc5176): CoA and Disconnect.
- [RFC 6238 — TOTP](https://www.rfc-editor.org/rfc/rfc6238): time-based codes, verification, and non-reuse requirements.
- [NIST SP 800-63B-4 — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): MFA, phishing resistance, authenticators, sessions, and assurance levels.
- [NIST SP 800-63B-4 — Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/): AAL requirements by authentication type.
- [NIST SP 800-63C-4 — Federation and Assertions](https://pages.nist.gov/800-63-4/sp800-63c.html): IdP/RP models and assurance in identity federation.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): MFA selection, push fatigue, fallback, and recovery.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): authentication governance, attempt limits, and reauthentication.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session lifecycle, timeouts, and revocation.
