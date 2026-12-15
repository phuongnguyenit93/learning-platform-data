# Protecting QR Codes, OTP Secrets, and Enrollment Data from Logs and Support

When enabling multi-factor authentication (MFA) with a TOTP authenticator app, users typically scan a **QR code** and enter a six-digit code to finish enrollment. The QR code looks like a minor convenience step, yet it usually contains **the secret used to generate all future OTPs**. If that QR image, setup string, or secret enters system logs, monitoring tools, screenshots, or support tickets, unauthorized parties can clone the authentication factor **without ever holding the user's phone**.

Key distinctions to establish immediately:

- **Current OTP code:** short-lived evidence that may expire or be consumed.
- **OTP secret (shared secret/seed):** long-term data generating many OTPs; when exposed, usually requires **revoking and re-enrolling the factor**, not merely waiting for the current code to expire.
- **TOTP enrollment QR code:** typically an **encoding of provisioning data including the seed**, not a separate protective encryption layer.
- **Enrollment data:** may include account, display label, issuer, OTP type, enrollment status, and device details; not every field is as secret as the seed, yet all still need privacy and integrity protection.

This lesson belongs to the **Factor Enrollment and Lifecycle** chapter of module **SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION**, aiming to **understand the nature of multi-factor authentication and related factors**. The content covers **general information security** knowledge, unbound to any programming language or authentication product.

After this lesson, you will know how to read risks in provisioning QR codes, design secure OTP enrollment, set boundaries for logging systems and support staff, build revocation workflows upon suspected seed leakage, and test frequently overlooked leak paths.

## 1. Assets to Protect in the OTP Factor Lifecycle

An OTP factor is more than a code entry screen. It has an entire lifecycle:

~~~mermaid
flowchart LR
    A[Enrollment request] --> B[Generate seed]
    B --> C[Present QR / URI to user]
    C --> D[Authenticator app stores seed]
    D --> E[Verify initial code]
    E --> F[Activate factor]
    F --> G[Usage and monitoring]
    G --> H{Replace / lost / suspected leak?}
    H -- No --> G
    H -- Yes --> I[Revoke / recover securely]
    I --> A
~~~

| Asset | Sensitivity | What Needs Protection |
| --- | --- | --- |
| **TOTP/HOTP seed** | Very high | Confidentiality, integrity, access rights, and lifecycle |
| **Seed-bearing provisioning QR/URI** | Very high, equal to the seed it holds | Never leak into logs, images, third-party tools, or tickets |
| **Live OTP code** | High yet usually short-lived | Never log/disclose; attempt limits and anti-reuse |
| **Credential/factor ID** | Internal data, not inherently a seed | Prevent tampering/misbinding; limit unnecessary exposure |
| **Issuer, account label** | May contain email/personal identifiers | Accuracy and privacy |
| **Pending/active/revoked status** | Security control state | Never let clients alter state arbitrarily |
| **Recovery codes** | High, yet **distinct from OTP seed** | Store independently, limit use, protect recovery path |
| **Enrollment/revocation events** | For auditing | Sufficient to investigate without containing secrets |

**Do not equate every QR code with a TOTP seed.** QRs used for FIDO cross-device, pairing, or one-time login may hold a **short-lived pairing token/identifier** instead of a TOTP shared secret. Inspect **the actual payload and usage mechanism**; however, any QR enabling takeover of an authentication flow must be protected commensurate with its risk.

## 2. What Does a TOTP QR Code Actually Contain?

A common TOTP enrollment format expresses content as a **URI with the `otpauth` scheme**. The QR usually holds only a **visual encoding of that URI string** for the authenticator app to read.

Example **containing placeholders only, not a usable secret**:

~~~text
otpauth://totp/Example%20Service:user%40example.test
  ?secret=<SECRET_BASE32_PLACEHOLDER>
  &issuer=Example%20Service
  &algorithm=SHA1
  &digits=6
  &period=30
~~~

Real URIs are typically **one line**; line breaks here are for readability. Parameter meanings:

| Component | Role |
| --- | --- |
| **totp** or **hotp** | OTP algorithm type |
| **Account label** | Helps users distinguish accounts inside the app |
| **secret** | **Shared secret** used by both authenticator and verifier |
| **issuer** | Service name displayed in app; must be accurate and non-misleading |
| **algorithm, digits, period** | Algorithm parameters, digit count, and time step for TOTP |
| **counter** | Parameter commonly used with HOTP to track the counter |

**Base32 is not secret encryption.** It is simply a character representation of bytes. Anyone obtaining the seed inside the URI can load it into another authenticator and generate codes under the same algorithm. The user **does not have to enter a current OTP** for the seed to be sensitive.

### Two Distinct Security Issues

1. **Confidentiality of the seed:** a copied QR/URI enables generating all future codes.
2. **Integrity of the seed and label:** a swapped QR during enrollment can trick the user into setting up the wrong factor or feeding authentication data into an unintended flow.

Protect both **against leakage** and **against QR substitution/swapping**. HTTPS, verified sign-in sessions, UI context checks, and restricting third-party resources all play a role.

## 3. Why Is Leaking a Seed Worse Than Leaking One OTP Code?

Standard TOTP computes codes from **seed and time**; HOTP uses **seed and counter**. The seed is data reused throughout the factor's active lifetime.

Suppose:

- Someone leaks **the currently displayed TOTP code**: that code works only under verifier-accepted conditions and time window, if unconsumed.
- Someone leaks **the enrollment seed**: anyone holding a copy can **compute fresh codes** as time advances, until the seed is revoked or replaced.

Therefore, never dismiss a QR leak as minor just by **"waiting 30 seconds."** Thirty seconds is merely a common time-step example, not a universal duration across all systems.

**A leaked seed does not automatically mean account takeover:** an attacker may still need the password or other authentication conditions. However, **possession based on that seed can no longer be trusted as exclusively user-controlled**, and must be handled as a compromised factor.

### Does Knowing the Seed Prove Holding the Phone?

No. Shared-secret OTPs can be cloned, so receiving a valid code **does not prove a single physical device is in use**. If policy requires an authenticator with non-extractable private keys bound to the service, consider **FIDO2/WebAuthn** instead of trying to treat TOTP seeds as device-bound.

## 4. Threat Model: Which Boundaries Can a Seed Cross?

Start with the actors and systems with opportunities to touch provisioning:

- **Users and devices:** receive QR, manually type seed, store inside authenticator.
- **Identity service:** generates seed, manages factor state, verifies OTPs.
- **Browser/enrollment app:** renders QR/URI on screen.
- **Intermediary infrastructure:** reverse proxy, API gateway, CDN, load balancer.
- **Observability systems:** application logs, access logs, APM, distributed tracing, error reports, analytics, session replay.
- **Operations/support teams:** dashboards, admin permissions, tickets, chat, email, remote support.
- **Storage and backups:** databases, snapshots, backups, diagnostic exports.

~~~mermaid
flowchart TD
    S[Identity service generates seed] -->|Protected channel| B[Enrollee's browser]
    B -->|Scan QR| A[Authenticator app]
    S -->|Controlled storage| V[Protected seed store]
    S -.->|Risk of payload logging| L[Logs / APM / traces]
    B -.->|Risk of screenshot / sharing| T[Tickets / chat / support]
    V -.->|Risk of snapshot / backup| R[Backup storage]
    L --> X[Log readers]
    T --> Y[Support staff]
    R --> Z[Backup admins]
~~~

**Design goal:** parties who only need to know **"did factor enrollment succeed?"** must never see data sufficient to **generate OTP codes themselves**.

### Leak Surfaces to Account For

| Surface | How Seed/QR Can Appear | Mitigation |
| --- | --- | --- |
| Gateway access logs | Secret-bearing URI placed in HTTP path/query | Never put seeds in HTTP URLs; avoid logging sensitive requests |
| Application logs | Dumping entire objects/requests/responses | Log field allowlists; redaction before writing |
| Distributed tracing/APM | Auto-capturing bodies, queries, baggage, or exceptions | Disable sensitive payload capture; configure agent and backend scrubbing |
| Analytics/session replay | Recording DOM, images, or forms holding QR | Disable replay on provisioning screens; mask sensitive content |
| Error reports/crash dumps | State dumps holding seed | Strip/mask secrets before collecting reports |
| Tickets/chat/email | Users send QR images or staff request screenshots | Support workflow never collects seeds; filter and sanitize attachments |
| Backups/snapshots | Storing databases holding seeds in secondary copies | Encryption, access control, retention, restore controls |
| Browser cache | QR/URI cached or saved in history | Appropriate Cache-Control; avoid seed-bearing URLs |
| Third-party SDKs | Scripts/extensions authorized to read page contents | Isolate provisioning screens; restrict scripts and permissions |

**Hiding the secret field in the admin UI is insufficient** if the same value still appears in traces, backups, or support tickets.

## 5. Secure Factor Enrollment Workflow

A TOTP flow should have a **dedicated pending state** prior to activating the factor.

~~~mermaid
sequenceDiagram
    participant U as User
    participant W as Website / App
    participant S as Auth Service
    participant A as Authenticator
    U->>W: Request to add TOTP
    W->>S: Enrollment request in authenticated session
    S->>S: Step-up, authz check, generate seed & pending enrollment
    S-->>W: Provisioning data over protected channel
    W-->>U: Display temporary QR/secret
    U->>A: Scan QR in authenticator app
    A-->>U: Display OTP
    U->>W: Enter initial verification OTP
    W->>S: Send OTP and enrollment ID
    S->>S: Check pending seed, attempt limit, expiry, and state
    S-->>U: Activate successfully and notify
~~~

Mandatory design controls:

1. **Verify enrollment authority:** user must be authenticated strongly enough, especially when adding a method usable to satisfy current protections.
2. **Secure seed generation:** use cryptographic randomness, independent per account/factor; for HOTP/TOTP, meet standard and policy entropy lengths.
3. **Pending enrollment:** bind new seed to **account, session, purpose, and expiration**; never treat the factor as active just because QR was shown.
4. **Deliver provisioning over protected channel:** HTTPS and session protection; never use public URLs or third-party QR rendering services receiving the secret.
5. **Verify initial code:** require the user to prove the seed was loaded into the authenticator before activation.
6. **Attempt limits and anti-reuse:** enforce on verification OTP; manage state against concurrent requests.
7. **Controlled activation:** server sets active state only upon passing checks; avoid client-side decisions.
8. **Notify and audit:** inform the user a new factor was added, yet **never repeat the seed/QR in notifications**.

### Verifying a Code Does Not Mean Only One Copy of the Seed Exists

A valid TOTP code proves **at least one party holds the matching seed** at verification time. It **does not prove only the user's phone uniquely holds that seed**. Thus, protecting QR/seeds **throughout provisioning** remains vital even after verification passes.

## 6. Generating, Storing, and Handling Seeds at the Verifier

Standard TOTP/HOTP is a **shared-secret** mechanism: both authenticator and verifier need the seed to compute/verify codes.

### Seed Generation

- Use a **cryptographically secure random number generator**.
- Never derive seeds from emails, user IDs, timestamps, predictable UUIDs, or passwords.
- Never reuse one seed across multiple accounts or factors unless a special design is verified secure; standard practice is **unique seeds**.
- Protect seeds from creation onward, including buffers, objects, error handlers, and diagnostic paths.
- Never try to "hide" seeds using Base32, Base64, or renaming fields.

### Storage

OTP seeds must be usable by the verifier to compute or check codes. **You cannot simply store a one-way hash of the seed as in standard password verification** under standard TOTP/HOTP, because generating expected codes requires the underlying secret or an equivalently designed cryptographic mechanism.

Protection options may include:

- **Encrypting seeds at rest** with separately managed keys and controlled decryption.
- **KMS/HSM or isolated auth service** to minimize components allowed to access plaintext seeds.
- **Least privilege** for application/verifier and operational accounts.
- **Encryption in transit** and protected flows between components.
- **Auditing administrative access** to databases/encryption keys.
- **Encryption key rotation, backup, and recovery workflows** per policy.
- Never return seeds in account-read APIs, routine responses, or admin tools.

**Encryption at rest is insufficient if the app repeatedly decrypts and logs the seed.** Protect from generation through app memory, retrieval, code checking, and revocation.

### OTP Codes vs. Seeds vs. Recovery Codes

- **OTP code:** short-lived, checked against seed; never log.
- **OTP seed:** long-term secret; may require controlled access to compute codes.
- **Recovery code:** typically issued as single-use random codes; **can be stored as protected hashes** with consumed state if verifier design fits.

Do not apply the exact same storage mechanism to every secret type without examining how it is verified.

## 7. Presenting QR/URI on Screen Without Leaking the Seed

The enrollment screen is the most sensitive moment because the seed must move from the service to the user's authenticator app.

### UI Design

- Display QR only when the user is **inside an authorized enrollment flow**, after proper verification.
- Deliver seed over protected channel and generate QR image **inside a trusted component**; never send seed-bearing URIs to public QR generator services.
- Keep seeds out of page **HTTP URLs**, shared links, analytics parameters, history, or referrers.
- Limit display duration and re-viewing in the enrollment flow; if navigating away, re-check state and permissions before continuing.
- Show **manual secret** only when genuinely needed; apply the same protection as QR.
- Disable analytics or session replay capturing DOM/images on provisioning pages.
- Restrict third-party scripts; enforce appropriate web content security and access controls.
- Consider preventing browser/proxy caching of sensitive data via proper **Cache-Control** policies alongside keeping URIs out of history.
- Mask account details per privacy policy; prevent spoofed labels/issuers from tricking users into scanning the wrong code.

**A critical technical limit:** once the seed is displayed to the user, the device or browser controlling the page can read it. You cannot fully solve a compromised device risk merely by "hiding the code after a few seconds." Endpoints, websites, and enrollment workflows all need protection.

### Does a QR Expire on Its Own?

**A QR image holding a static seed does not expire just by disappearing from screen.** What changes is **the seed's state at the verifier**:

- If the QR belonged to an expired pending enrollment and the seed was **destroyed**, the old QR can no longer authenticate the account.
- If the seed was **activated**, copies of the QR can continue generating valid codes until the factor is revoked.
- Closing the page or clearing the image from screen **does not revoke an active seed**.

Thus, lifetimes for the **UI**, **pending enrollment**, and **active factor** are three distinct concepts.

## 8. Where Logs and Observability Accidentally Capture Seeds

A common mistake is logging full requests/responses to debug enrollment errors. If the API returns the provisioning URI or base64 QR, a "normal" log entry can capture the entire seed.

### Log Types to Control

| Layer | Example Content to Log | Strictly Avoid |
| --- | --- | --- |
| **Access log** | Method, templated route, status, timestamp, correlation ID | Seed-bearing query strings, full response bodies |
| **Application log** | Internal factor ID, action, pending/active, reason code | Seed, QR data, otpauth URI, OTP |
| **Audit log** | Who requested enrollment, when, outcome, source per policy | Data sufficient to generate codes |
| **Error log** | Error code and sanitized context | Full state/secret exception dumps |
| **APM/tracing** | Span name, duration, status, pseudonymized/filtered IDs | Request/response bodies, attributes holding seeds |
| **Session replay** | Do not capture provisioning page or fully mask per tool capability | QR DOM/images, OTP/seed inputs |
| **Analytics** | "enrollment_completed" event and aggregate metrics | QR/URI, OTP codes, secret parameters |

**Protect at the collection point**, rather than deleting fields in a dashboard after data has already traversed multiple systems. If a monitoring agent captures the body first before the backend masks it, the seed may already sit in buffers, networks, queues, or other replicas.

### Allowlisting Beats "Log Everything Then Redact"

A safer event pattern:

~~~json
{
  "event": "mfa_factor_enrollment",
  "correlation_id": "example-correlation-id",
  "factor_type": "totp",
  "factor_id": "example-internal-id",
  "phase": "verification",
  "result": "success",
  "reason_code": "verified",
  "secret_present": false
}
~~~

This is an **illustrative event**, not a mandatory schema. Never use **factor ID** as an authentication key; it is solely a management identifier. A field named **secret_present: false** does not substitute for actually verifying that payloads/logs contain no seeds.

### Do Not Forget Testing Tools

In test environments, **verbose debug** features, API snapshot capture, network request recording, failure screenshots, CI artifacts, and error trackers can retain seeds. Even if test data involves no real accounts, organizations should build consistent logging rules so dangerous configurations do not accidentally reach production.

## 9. URLs, Caches, Referrers, and Third Parties

An **otpauth URI** can include a **secret** parameter in the query portion of that URI itself. That is characteristic of **the provisioning format**, yet does not make it safe to put into an **HTTP URL** or logging system.

Distinguish:

~~~text
QR containing otpauth payload:
  otpauth://totp/...?...secret=<PLACEHOLDER>

DO NOT put seeds into HTTP URLs:
  https://service.example.test/setup?secret=<PLACEHOLDER>
~~~

When a seed sits in a web URL, it can appear in:

- Browser history and address bar.
- Server, proxy, or CDN access logs.
- URL analytics and campaign tracking tools.
- Referrer headers under certain navigation conditions.
- Bookmarks, link previews, screen-sharing tools, or tickets.
- Bug reports, screenshots, and browser logs.

**Safer approach:** return provisioning data via a protected authenticated channel without seeds in URLs; use appropriate response/cache headers; never attach secrets to navigation or analytics; avoid relying on external QR rendering scripts/services.

Policies such as **Referrer-Policy, Content Security Policy, and Cache-Control** can reduce some web exposure paths, yet **cannot replace keeping seeds out of URLs and logs by design**.

## 10. Customer Support Workflows: Helping Without Seeing Seeds

A support agent usually needs to know:

- Whether the user has a TOTP factor.
- Whether the factor is **pending/active/revoked**.
- Whether the latest verification succeeded or failed.
- Whether there were excessive wrong codes, clock drift, or rate limits.
- Whether the factor needs recovery/replacement per approved workflow.

**Support agents do not need to see QR codes, otpauth URIs, or shared secrets** to answer those questions.

### Support Permission Boundaries

| Action | Handling Approach |
| --- | --- |
| View MFA status | Permitted for authorized roles, minimal metadata only |
| Read or export seed/QR | **Disallowed** in routine support tools |
| Ask user to send QR image | **No**; instruct never to share seeds |
| Ask user to read OTP over phone/chat | **No**; auth codes enter only official user-initiated flows |
| Re-send an active QR | **No**; no reason to reissue old seeds via support channels |
| Reset factor | Through verified recovery workflow with approvals, auditing, and notifications |
| Diagnose wrong TOTP | Check time, state, attempt limits, guide self-check in app |
| Suspected seed leak | Trigger revocation/replacement and incident response |

### Safe Guidance for Users

> "You never need to send us your QR code, secret key, or OTP codes. Please open the official security page inside your account. If you no longer have access to your authenticator app, we will guide you through our policy-based account recovery process."

This is a **support communication template**, not an excuse to skip identity verification. If a user proactively sends a QR image, support must **treat it as a potentially compromised secret**, rather than merely deleting the image in chat and letting that seed remain in use without review.

### Remote Support and Screen Sharing

If live guidance is needed:

- Ask the user to **hide QR screens, seeds, and recovery codes** before sharing.
- Never have staff control the authenticator app or enter codes on the user's behalf.
- Never record enrollment screens displaying real QR codes.
- If support software records sessions, disable recording or mask sensitive regions per policy and verify whether raw recordings persist.
- Discourage screenshots "to prove an error," as screenshots can capture seeds.

## 11. Leaks Through Tickets, Email, or Chat Apps

The problem does not stop at "do not share." Support systems often have **multiple viewers, replicas, email alerts, bot integrations, and long retention periods**.

A support ticket holding a QR image can replicate into:

- Ticket notification emails.
- Attachment stores or backups.
- Internal search indexes.
- Chat integration bots or triage systems.
- Exports for reporting/training.
- Dev or staging environments seeded from ticket data.

### Response Workflow Upon Discovery

1. Restrict ticket/attachment viewing permissions and stop further spread.
2. Identify **which account/factor owns the seed**, if possible without further copying sensitive content.
3. **Revoke/re-enroll the factor** according to risk level and current state.
4. Remove or redact content across controllable copies per data procedures; inspect integrated systems, exports, notifications, and retention.
5. Record the event by identifier, scope, and timestamp—**never copy the seed into the incident report**.
6. Notify the user and help them create a new factor via the official flow.
7. Review permissions and attachment policies to prevent recurrence.

**Deleting an image from one ticket cannot prove every copy vanished.** When an active seed has leaked into an uncontrolled environment, **revoking the old seed** is usually far more reliable than merely trying to scrub traces.

## 12. Pending Enrollment, Timeouts, and Concurrent Request Controls

A secure implementation must distinguish states:

~~~text
not_enrolled
    |
    v
pending  --valid verify--> active
    |                       |
    |--expire/cancel------> discarded
                            |
active --revoke/replace--> revoked
~~~

Review carefully:

- **Pending is not active.** A generated QR not yet verified by the user must not implicitly grant a sign-in factor.
- **Pending TTL:** expiration invalidates that enrollment data; late verification requests are rejected.
- **Clear single owner:** pending seeds must bind to the exact account and authorized session/context.
- **Concurrency limits:** if two enrollment flows open simultaneously, never allow verifying flow A's code to activate flow B's seed.
- **Never auto-reuse cancelled pending seeds:** when the user restarts, use a new seed and invalidate old provisioning info.
- **Never keep seed copies in unmanaged app caches** after a request fails.
- **Atomic activation and state updates:** prevent the same request from being simultaneously cancelled and activated.
- **Notify on activation:** helps users notice unauthorized factor additions.

### When a User Scans a QR and Fails to Verify

Their app may still hold the pending seed, yet **the verifier must not treat it as an active factor**. Once pending expires or cancels, codes from that seed cannot be used to sign in. The user should delete the stale TOTP entry from their app and restart via the official flow.

### When an Active QR Is Photographed

**Signing out, closing the tab, or UI TTL expiration** does not invalidate an active seed. You must **revoke and replace the factor** if the seed is exposed or suspected exposed at an actionable level.

## 13. Backups, Recovery, and Replacing Authenticators

Seeds can appear in **database backups/snapshots**, as well as in **user authenticator backups**, depending on apps and policies.

### Service Side

- Encrypt and control access to backups containing seeds.
- Protect decryption keys and restore rights; audit access.
- Define retention, deletion policies, and revoked-factor lifecycle handling.
- Never send database exports containing seeds to support vendors when only metadata is needed.
- Ensure recovery environments do not accidentally **reactivate revoked seeds** by restoring old state.
- Never copy production seed data into under-protected test environments.

### User Side

- Authenticator apps may support backup or sync; understand whether and how seeds are **backed up, transferred, or synced**.
- If a device is lost, use **backup authenticators/recovery codes** or policy recovery workflows.
- When changing devices, discourage emailing/chatting QR codes for "convenience"; prefer **re-enrolling or secure transfer mechanisms**.
- After enrolling a new device, **revoke the old factor** if no longer trusted.

**Never assert TOTP is always locked to one phone.** Because seeds can be copied, sync and recovery capabilities must factor into the threat model.

### Recovery Codes Are Not Provisioning QRs

Single-use recovery codes are also highly sensitive, yet usually differ from TOTP seeds: recovery codes can be **consumed individually** and stored by the verifier as appropriate hashes. Keep them out of logs and support chats; when suspected leaked, revoke/regenerate per policy.

## 14. Suspected Seed Exposure: Assessment and Response

When a QR/URI/seed is found in logs, tickets, screenshots, APM, or exports, do not just ask **"was the latest OTP already used?"** Assess whether an unauthorized party gained a **long-term copy of the secret**.

### Priority Steps

1. **Scope:** which account/factor owns the seed, is it pending or active, which systems hold it, and since when?
2. **Stop spread:** disable further secret logging/tracing/ticketing; restrict access to existing copies.
3. **Assess access:** who or which systems could have read, downloaded, or synced copies?
4. **Protect account:** if an active seed was likely exposed, prioritize **revoking the old seed and enrolling a new seed** via a secure authenticated channel.
5. **Check for takeover signs:** sign-in history, unfamiliar devices/sessions, MFA/recovery changes, and post-login actions.
6. **Revoke sessions/tokens when needed:** if signs point to takeover, do not stop at rotating the seed.
7. **Notify and assist:** guide the user via official channels without asking them to resend QRs/seeds.
8. **Handle copies and root cause:** redact/remove per policy, review retention, fix APM/log/analytics configs, and add regression tests.

### Revocation Decisions by State

| State | Assessment | Typical Response |
| --- | --- | --- |
| **Pending, not yet active** | Seed may not yet hold account auth rights | Cancel pending, generate new seed, inspect enrollment flow |
| **Active, seed copied only inside limited trusted environment** | Still requires reviewing access and storage purpose | Minimize storage, assess risk; policy may mandate rotation |
| **Active, QR/seed entered multi-viewer tickets/logs or external channels** | Cannot guarantee only account owner holds seed | **Revoke and re-enroll**, investigate sessions/actions |
| **Already revoked, yet seed lingers in logs/backups** | Should no longer authenticate; data still needs protection | Verify real revocation, scrub copies per policy |
| **Seed exposed alongside takeover signs** | Risk is not confined to the OTP factor | Account incident response covering sessions, privileges, and alerts |

**Rotating a seed does not mean merely waiting for the TOTP digits to change.** True rotation creates a **new shared secret**, updates verifier state, destroys the old secret, and securely enrolls a new authenticator.

## 15. Security Testing for Provisioning and Observability

Tests should use **dummy accounts, seeds, and QRs in authorized environments**. Never generate images or exports from real user accounts just to test logging tools.

| Test Case | Expected Result |
| --- | --- |
| API returning provisioning data | Received only by authorized session/flow; channel protected |
| Seed appears in HTTP URL | **FAIL**; eliminate secret from URL |
| Gateway/access logs with enrollment request | Contain no seed, QR/URI, or OTP |
| Application logs during QR creation | Event metadata only, no seed |
| Tracing/APM on enrollment error | Does not capture bodies/headers/exceptions containing secrets |
| Analytics/session replay on QR page | Does not record DOM/images containing QR or otpauth URI |
| Auto-screenshot on test failure | Does not save real QRs or seeds into artifacts |
| Support opens MFA status page | Sees permitted metadata, **no seed** |
| Support attempts exporting active QR | Denied, properly audited |
| User submits QR in ticket | Process exists to restrict access, respond, and notify |
| Pending expired | Codes from pending seed cannot activate factor |
| Verification code valid for another pending | Does not activate wrong account/flow |
| Two requests activate same pending | Never yields two unexpected successful activations |
| Revoked seed | Codes computed from old seed rejected |
| Restore from old backup | Does not reactivate revoked factor |
| Enroll new seed | Neither old nor new seed placed in logs, notifications, or tickets |
| Change MFA method | Requires appropriate modification-authority verification |
| Recovery lacking authenticator | Never skips identity checks by asking public information |
| Monitoring system error | Never turns on full secret logging as a quick fix |

### Does Passing Non-Leak Tests Prove Absolute Safety?

No. A log-scan test using a dummy seed can catch some leak paths, yet **cannot prove every retrieval path is safe**. Combine restrictive data-capture configs, APM reviews, access controls, auditing, and checks of backups/integrated services.

In particular, logs may store **transformed values** such as Base64, Base32, URL encoding, JSON escaping, or QR images. Never search for just one plaintext string and conclude there are no leaks.

## 16. Real-World Scenarios and Decision Making

### Scenario A — QR Captured in Debug Logs

A developer enables full response logging to investigate enrollment bugs. The response contains an `otpauth` URI.

**Analysis:** logs can hold long-term seeds even if passwords were excluded. Stop capture, identify affected accounts/factors, restrict viewing access, and revoke per seed state. Fix logging policy using allowlists rather than deleting one line while leaving full response logging enabled.

### Scenario B — User Sends Screenshot to Support

A user hits a QR scanning error and attaches a screenshot of the enrollment page to a ticket.

**Analysis:** the screenshot may be a seed copy. Support must stop asking for sensitive images, restrict the received copy, guide re-generating a seed when needed, and determine whether the seed became active or leaked outside controlled bounds.

### Scenario C — Using an External QR Web Service

The service sends the `otpauth` URI to a public QR-generation API to fetch an image for display.

**Analysis:** a third party can see the seed. Generate QRs inside trusted components without sending secrets outside necessary boundaries. If already used, evaluate and remediate affected seeds.

### Scenario D — QR Disappears After One Minute

The screen auto-closed, yet the TOTP factor was activated and someone photographed the QR beforehand.

**Analysis:** display timeout **does not invalidate the seed**. Revoke and enroll a new seed when exposure risk exists; do not merely wait one minute.

### Scenario E — Support Agent Wants to "Re-View QR"

Support asks to add a "View QR" button for active accounts to ease diagnostics.

**Analysis:** this expands the seed leak surface rather than solving a valid support need. Replace with **status metadata, code-check errors, clock guidance, and reset/re-enroll workflows** under proper permissions.

### Scenario F — Restoring an Old Backup

The system previously revoked a seed, yet restoring the database from a snapshot predating revocation returns the factor to active state.

**Analysis:** this is a **revocation lifecycle** flaw, not merely a backup error. Implement state recovery/reconciliation, auditing, and tests ensuring revoked credentials never revive.

### Scenario G — Two Concurrent Enrollment Tabs

A user opens two tabs, each with a different seed. Tab A verifies a code yet the server activates Tab B's seed.

**Analysis:** missing binding between pending enrollment and request/session. Verify enrollment ID, matching seed, state, and atomic update operations.

### Scenario H — TOTP Seed Synced to Unintended Device

A user's authenticator app supports backup/sync; the sync account is compromised.

**Analysis:** the seed may no longer reside on only one phone. Evaluate ecosystem protection, revoke/require re-enrollment if cloning is suspected, and consider service/device-bound cryptographic authenticators for higher assurance.

## 17. Self-Assessment Exercises

**Exercise 1 — Classifying Secrets.** Compare six-digit OTPs, TOTP seeds, `otpauth` QRs, and recovery codes regarding validity lifetime, clonability, and response upon leakage.

**Exercise 2 — Reading Provisioning QRs.** In an `otpauth` URI containing **secret, issuer, account label, digits, period**, which field must be protected as a long-term secret? Which fields may be personal data or require tamper resistance?

**Exercise 3 — Log Analysis.** A trace records the raw response of an MFA enrollment endpoint. List at least five points to check to determine whether the seed spread to APM, dashboards, exports, retention, or support.

**Exercise 4 — Supporting Users.** Write a reply to a user wanting to send their QR via chat so IT can "check it for them," while still guiding them safely to resolve the issue.

**Exercise 5 — Pending vs. Active.** A QR is created yet the user has not entered the verification code. Is this seed already a login factor? What must the server do when pending expires?

**Exercise 6 — Photographed Seed.** An active QR can be copied. Why is waiting for the current OTP code to expire insufficient? What action truly invalidates the old seed?

**Exercise 7 — URLs and Cache.** Explain the difference between an `otpauth` URI encoded inside a QR and putting the seed into the query string of an enrollment page's HTTPS URL.

**Exercise 8 — Recovery.** A user loses their TOTP phone, while support staff only have permission to view MFA status. Design a recovery path without exposing seeds/OTPs to staff.

**Exercise 9 — Restore.** A revoked seed reappears after a restore. State how to test and which states to protect so cancelled factors never reactivate.

**Exercise 10 — Control Design.** Build checklists for four roles—**users, authentication service, operations team, support team**—so seeds never spread outside the provisioning path.

### Core Answer Hints

- TOTP QRs **usually contain the seed**, not a harmless decorative image.
- A copied seed can generate many future OTPs; **code rotation over time does not revoke a seed**.
- **Pending** state must be verified before becoming **active**.
- Support teams usually need only **metadata and revocation/recovery tools**, never seed-reading capability.
- **Logs, APM, screenshots, session replay, tickets, and backups** are surfaces that must be controlled.
- When an active seed risks exposure outside trust boundaries, **revoking and enrolling a new seed** is usually far more trustworthy than merely deleting an image from one screen.

## 18. Acceptance Checklist

- [ ] Seeds are generated via a secure random source and unique per factor.
- [ ] Seed-bearing QRs/URIs are classified and handled as **high-value secrets**.
- [ ] Factor enrollment requires appropriate authentication/step-up and the right account owner.
- [ ] Pending enrollment has **account, session, TTL, state**, and verification code prior to activation.
- [ ] Never activate a factor solely because a QR was displayed or scanned.
- [ ] QR is presented over a protected channel, never sent to untrusted external QR rendering services.
- [ ] Secrets never appear in HTTP URLs, access logs, browser history, or referrers.
- [ ] Application logs and audit logs use **metadata allowlists**, never logging OTPs/seeds.
- [ ] APM/tracing/error reporting never capture request/response bodies or states containing seeds.
- [ ] Analytics/session replay/auto-screenshots do not capture QR screens.
- [ ] Caching, third-party scripts, and enrollment UI access are restricted.
- [ ] Verifier protects seeds at rest, in transit, during decryption, and in backups.
- [ ] Customer support lacks buttons to view/export active seeds or QRs.
- [ ] Support staff never ask users to send OTPs, QRs, or recovery codes over chat/email.
- [ ] Workflow exists for when users accidentally submit QRs into tickets.
- [ ] Expired pending seeds are destroyed; revoked seeds cannot be reused.
- [ ] Restoring from backups cannot revert revoked seeds back to active.
- [ ] On suspected seed exposure, workflows exist for **revocation, re-enrollment, and session/account review**.
- [ ] Secret-free auditing/notifications occur when adding, replacing, or removing factors.
- [ ] Testing covers logs/tracing, screenshots, URLs, support, concurrent enrollment, and incident response.

## 19. Summary

**TOTP enrollment QR codes are usually the very mechanism delivering a shared secret to an authenticator app.** QR images and `otpauth` strings do not encrypt the secret; they can be copied, logged, or accidentally forwarded. Unlike short-lived OTPs, **an exposed seed can keep generating new codes until revoked**.

A complete security design must govern **the entire factor lifecycle**: generating seeds, displaying QRs, verifying before activation, protecting storage and backups, limiting support privileges, monitoring incidents, and revoking upon suspected exposure. Specifically:

- **Never place seeds in URLs, logs, traces, APM, analytics, or tickets.**
- **Never let support view/export QRs/seeds for routine diagnostics.**
- **Never treat hiding a QR screen as revoking the secret.**
- **Never treat a TOTP seed as something that can exist on only one phone.**
- **Never reactivate revoked factors through restores or buggy enrollment flows.**

**Key message:** *Protecting MFA is not just checking OTP codes at sign-in; it starts with protecting provisioning secrets from the very first QR scan and holding that boundary across logs, support, backups, and every recovery action.*

### Further Reading

- **RFC 4226 — HOTP:** counter-based OTP algorithm, shared secrets, and security considerations.
- **RFC 6238 — TOTP:** time-based OTP and related requirements.
- **NIST Digital Identity Guidelines, SP 800-63B:** authenticators, enrollment/revocation lifecycle, shared secrets, and assurance levels.
- **OWASP Multifactor Authentication Cheat Sheet:** MFA design, factor replacement, recovery, and support controls.
- **OWASP Logging Cheat Sheet:** excluding sensitive data from logs and protecting collection pipelines.

Standards and products evolve. When implementing real systems, consult current documentation and verify organizational policies and applicable laws; this lesson explains design principles rather than mandatory configurations for every service.
