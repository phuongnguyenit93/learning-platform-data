# Displaying Account, Action, and Requesting Device in Push Approvals

A user is reading a document when their phone suddenly pops up **"Approve sign-in?"**. If the notification only has **Approve** and **Deny** buttons, they do not know which account the request comes from, whether they just signed in, or which device is requesting. When an attacker already knows the password or repeatedly triggers logins, this ambiguity can lead to **accidental approval** or **push fatigue / MFA bombing**.

Push notifications are only truly useful for authentication when the user has **clear enough context to decide** and the service **verifies that the approval belongs to the exact pending request**. This lesson focuses on the three core pieces of information in push approvals: **which account, what action, which initiating device/session**, along with limits on trustworthiness, privacy, phishing resistance, and server-side technical controls.

This is **general information security** content in the multi-factor authentication (MFA) module, not tied to any programming language or specific product.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish between a **push notification**, a **registered authenticator/app**, and the **approval proof** the verifier actually checks.
2. Design approval details so users identify the **exact account, exact action, and exact initiating request/device**.
3. Evaluate the trustworthiness of device names, browsers, IP addresses, geolocation, and managed-device signals.
4. Explain why **displaying details and number matching reduce accidental approvals yet do not automatically provide phishing resistance**.
5. Describe **request – approval – session/transaction binding**, single-use enforcement, expiration, anti-replay, and concurrent request handling.
6. Design **Deny/Report anomaly** options, notification spam limits, privacy protection, and account recovery.
7. Build a test checklist using practical scenarios and determine when stronger authentication than ordinary push is required.

## 2. Push is a notification channel; authentication lies in the approval proof

A system may use a notification service to tell a phone a new request exists. **The notification reaching the phone does not automatically prove the user authenticated**.

~~~text
Initiating Device                  Verifier                Approving Device
(computer/browser)                 (service)                (authenticator)
         |                            |                            |
         |--- sign-in request ------->|                            |
         |                            |--- notify new request ---->|
         |                            |                            |
         |                            |<--- app opens / fetches ---|
         |                            |     details securely       |
         |                            |--- account/action -------->|
         |                            |     device/context         |
         |                            |                            |
         |                            |<--- Approve/Deny + --------|
         |                            |     bound proof            |
         |<--- session result --------|                            |
         |                            |                            |
~~~

**Three components must be kept distinct:**

- **Requesting device:** where the login session or sensitive action is initiated; may be a computer running a browser, an app on another phone, or the very device receiving the alert.
- **Approving device:** the device/authenticator registered with the account to receive and process requests.
- **Verifier:** the service creating the request, determining trusted context, verifying approval proof, and deciding whether to grant access.

Depending on design, the response may use a cryptographic key bound to the authenticator, an app authentication mechanism, or a protected session. **A UI tap, a push token, or a delivered notification is not on its own proof of a strong possession factor**. To conclude this method satisfies MFA, inspect device enrollment and verification of authenticator control.

## 3. Three mandatory questions before tapping "Approve"

The user must be able to answer:

| Question | Information to display | What to compare against |
|---|---|---|
| **Which account?** | Account identifier and, when applicable, organization/workspace | Is this the account I am signing into? |
| **What is happening?** | Action type: sign-in, add MFA factor, password change, grant permission, approve transaction... | Does this match the action I just initiated myself? |
| **Where did the request come from?** | Initiating device/app/browser, device status, timestamp, and location signal if available | Do the device and context match what I am using? |

If **anything mismatches or the user did not actively create the request**, the default response must be **do not approve**, check via a trusted channel, and report if suspicious signs appear.

These fields do not replace technical verification; they support **informed user decision-making**. A UI showing accurate information whose response can still accidentally confirm another request remains an unsafe design.

## 4. Displaying the account: accurate identity and scope

### 4.1. What should be included

- **Account name or identifier** recognizable to the user, e.g., `m***@example.invalid`.
- **Organization/tenant/workspace** when a user holds multiple work accounts or tenants.
- **Service name** requesting approval; avoid confusing a prompt from App A with activity on Service B.
- Internal request ID shown only when helpful for matching/support, **never replacing a human-readable account name**.

Example:

> **Sign-in request for Workplace Portal**  
> Account: **m***@example.invalid**  
> Organization: **Operations Group A**

Showing only "Hello, user!" or "Authentication required" raises the risk of choosing wrong when one authenticator manages multiple accounts.

### 4.2. Do not trade privacy for excessive detail

**Lock-screen** notifications can be seen by bystanders. Therefore:

1. OS push notifications should carry minimal text, e.g., **"New authentication request — open app to view"**.
2. Account details, organization, and sensitive transactions should appear **inside the opened and appropriately protected app**.
3. Email addresses/IDs can be partially masked while staying distinct enough across accounts a user holds.
4. Never send passwords, active OTPs, session tokens, private keys, or sensitive data in the notification payload.

**Goal:** the user identifies the exact request after opening the app, while someone glancing at the lock screen cannot read unnecessary data.

## 5. Displaying the action: "sign-in" differs from "changing permissions"

A dangerous UX bug is showing **"Approve sign-in?"** in every case even when the actual request is adding an authentication device, changing recovery email, or granting admin access.

| Action type | Minimum content to show | Reason |
|---|---|---|
| **Sign-in** | Service/account, initiating device or browser, timestamp | Match against the login just started |
| **Enroll new authenticator** | Which factor type is added, to which account, new device if identified | Changes future access paths |
| **Remove/replace MFA** | Which factor is removed/replaced and security implication | Attackers may use this path to disable MFA |
| **Change password/email/recovery phone** | Field being changed and appropriately masked target info | Prevent approving unintended changes |
| **Grant permissions/delegation** | Which permissions, to whom, and in what scope | Prevent unintended privilege escalation |
| **High-value transaction** | Amount, currency/unit, recipient, critical action | User needs to confirm exact transaction contents |

For high-risk operations, showing only **"Confirm activity"** is insufficient. The system itself must also distinguish:

- **Authentication:** does the requester have authority to use the authenticator?
- **Authorization/transaction approval:** did that person actively confirm the **specific action**?

A single MFA push at login **is not automatically** proof the user consented to every subsequent action in that session.

### 5.1. For transactions: display the exact bound data

If the approval app shows "Transfer 100 units to A" while the server executes "Transfer 900 to B," a detailed screen is meaningless. Ensure:

1. The service creates the **canonical transaction record** to approve.
2. The approval app receives and displays **that exact data from an authenticated source**.
3. Approval consent proof is **bound to the transaction record/hash**, purpose, and specific request.
4. The server checks the binding before execution; **modifying data after approval must require re-approval**.

This is stronger than "sending a push notification with the recipient's name." If the threat model includes a malware-infected login device altering UI, evaluate whether an **independent, trusted display channel** is sufficient for the user to verify the transaction.

## 6. Displaying the requesting device: do not treat every label as truth

Users commonly see details such as:

- "Windows · Chrome" or "Android · App X."
- Self-named devices, e.g., "Work Laptop."
- IP address, estimated geographic region, and timestamp.
- Status "known device" or "managed device."

These details carry **different levels of trustworthiness**.

| Field | Common source | Trust level to understand |
|---|---|---|
| Browser/OS | User-Agent or client data | **Can be spoofed**; hint only |
| User-assigned device name | Supplied by user/client | **Does not prove** the exact device |
| Connection IP | Observed at server/edge | IP of the connection; may pass through VPN/proxy/NAT |
| Estimated location | Inferred from IP or other signals | **Not exact physical location**, can be inaccurate |
| Device ID/known-device cookie | Prior registration state | Useful, yet copyable/hijackable depending on protection |
| Managed device with verification proof | Management mechanism, certificate, or attestation | More trustworthy on verified attributes; **does not guarantee malware-free** |

### 6.1. Avoid messages creating false certainty

Do not write **"Request definitely came from your laptop in Hanoi"** based solely on User-Agent and IP. Better wording:

> **Requesting device (from connection info):** Windows · Chrome  
> **Estimated IP location:** Hanoi — may be inaccurate  
> **Enrollment status:** Unrecognized device

If a cryptographically bound device exists, clearly state "registered device" with appropriate context. Still distinguish **registered** from **currently secure** and **user actively operating**.

### 6.2. Why is device origin still useful if not 100% trustworthy?

Signals like "unfamiliar browser," "request from new session," or "from a device the user doesn't recognize" help the user **decide to deny**. They are signals reducing accidental approvals, not an independent authentication factor.

**Principle:** display origin details labeled with trust caveats, never letting easily spoofed metadata decide on its own to allow login.

## 7. Contextual approval screen template

Example for **a legitimate sign-in request**:

~~~text
SIGN-IN REQUEST

Service:         Workplace Portal
Account:         m***@example.invalid
Organization:    Operations Group A
Action:          Sign in

Requesting device:
  Browser:       Chrome on Windows (self-reported)
  Device:        Unrecognized computer
  IP location:   Hanoi, estimated
  Time:          10:24

Matching code:   42
Expires in:      00:40

Did you just request this action?

[DENY]      [APPROVE]

Not you? [REPORT UNFAMILIAR REQUEST]
~~~

Details and numbers are **illustrative**. The matching code must come from the real session's verification mechanism; never hardcode a value like the example.

**Key design points:**

- **Action type** is prominent, not buried in metadata fields.
- **Account identifier** is clear enough for multi-account/tenant cases.
- **Requesting device** is clearly distinguished from **approving phone**.
- **Time and expiration** help users spot stale requests.
- **Deny/Report** is clear and prominent, not visually sabotaged to nudge approvals.
- For high-value actions, add **transaction details** and corresponding binding mechanisms rather than reusing a generic login screen.

### 7.1. Do not make "Approve" the default path

Avoid:

- Making Approve oversized while Deny is nearly invisible.
- Allowing approval simply by **tapping a lock-screen banner**.
- Auto-confirming after a timeout or once the alert is opened.
- Presenting multiple unlabeled requests, causing users to guess.
- Using coercive wording like "Tap Accept to keep using your account" for requests the user did not initiate.

A good interface makes **denying unfamiliar requests normal and safe**, never making users feel they did something wrong.

## 8. Secure authentication flow from server to device

An example design flow:

~~~text
1. Client submits request to perform action X on account U
                        |
                        v
2. Verifier determines:
      U, tenant, action X, verified context,
      challenge_id, nonce, expiration, policy
                        |
                        v
3. Send push: "New request available" (carries no secrets)
                        |
                        v
4. Registered authenticator app connects to verifier
   over protected channel to fetch request details
                        |
                        v
5. App shows exact account, action, and device context
   + requires user presence/verification if policy needs
                        |
                        v
6. App sends authenticated approval/denial response
   bound to exact challenge/account/action
                        |
                        v
7. Verifier checks:
      authenticator, challenge, action, freshness,
      unused state, and relevant policy
                        |
                        v
8. Execute action or issue session for exact request
   only when all checks pass; write appropriate audit
~~~

In this design, **the push service only signals an event occurred**, while the trusted app fetches data from the verifier over a separate authenticated channel. This reduces dependence on OS/push-provider notification content that can be displayed, delayed, or truncated.

### 8.1. Sample context data

~~~json
{
  "request_id": "req-example-1042",
  "account_hint": "m***@example.invalid",
  "tenant": "Operations Group A",
  "action": "sign_in",
  "service": "Workplace Portal",
  "initiating_device": {
    "os_hint": "Windows",
    "browser_hint": "Chrome",
    "recognized": false,
    "ip_location_approximate": "Hanoi"
  },
  "issued_at": "<server-timestamp>",
  "expires_at": "<server-timestamp>",
  "challenge_reference": "<unpredictable-request-reference>"
}
~~~

This is a **data structure illustration**, not a standard schema or sufficient data to implement authentication alone. `os_hint`/`browser_hint` are only hints; the verifier must store the trusted request record and **never accept a client-submitted JSON object as the source of truth to mark an action approved**.

### 8.2. Binding approval to the exact request

Verifier-side properties to check appropriately for the mechanism:

| Property | Why it matters |
|---|---|
| **Account/tenant** | Prevent Account A's approval from issuing a session for B |
| **Request/challenge ID and nonce** | Response valid only for fresh request; anti-replay |
| **Registered authenticator** | Never trust responses not coming from the exact credential |
| **Action/purpose** | Approving login is not approving MFA removal or fund transfer |
| **Critical transaction contents** | Do not alter recipient/amount/permissions after user approval |
| **Expiration/state** | Only process pending, unexpired, unused requests |
| **Security proof** | Signature/MAC/auth mechanism and user verification when policy requires |

It is **insufficient** if the app displays "Sign in to Account A," while the response sent back is just `approved: true` and the server attaches it to "the user's latest request." Under concurrent requests, that mistake easily leads to **cross-session mis-approval**.

## 9. Preventing mis-selection when multiple requests appear

Someone might have two browsers or two computers open, or an attacker might repeatedly trigger MFA requests. If the app merely lists **"Request 1 / Request 2"** without context, the user can approve the wrong request.

Safer design:

1. Give each request a **unique, unpredictable internal ID** bound to the exact initiating session.
2. Display each request separately with **account, action, device, and timestamp**.
3. Have clear **cancellation and expiration**; late alerts never revive old requests.
4. When Approve is tapped, the system must **verify that exact `request_id`**, never guessing by timestamp or "most recent pending request."
5. Handle **concurrency** cleanly: one request transitions to accepted only once, never letting two conflicting replies both take effect.

### 9.1. State lifecycle

~~~text
     CREATED
        |
        v
     PENDING
      / |  \
     /  |   \
    v   v    v
APPROVED DENIED EXPIRED
    |            |
    v            |
CONSUMED         |
    |            |
    +------------+
         End
~~~

`APPROVED` should lead to session issuance/execution only when **all policy and binding conditions still hold**. Once a request is `DENIED`, `EXPIRED`, `CANCELLED`, or `CONSUMED`, late responses must be rejected. State transitions must stay consistent when processing parallel requests.

## 10. Number matching: increases matching, not an absolute shield

**Number matching** typically asks the user to read a short number on the initiating device and enter/select it in the approving app. The goal is making the user **actively match a specific request**, instead of blindly tapping "Yes" on unexpected prompts.

~~~text
Signing-in Device                Approving Phone

Matching code: 42          ->    Enter/select code: __

User matches code and verifies account,
action, and source device before approving
~~~

**What number matching helps reduce:**

- Reflexive agreement when receiving strange notifications.
- Accidental approval across nearby requests if bound to the exact request.
- Certain *MFA bombing/push fatigue* styles relying on mindless Approve taps.

**What it does not solve on its own:**

- A phishing page relaying requests in real time can display the number of the attacker-initiated session.
- A malware-infected login device can display fake context or hijack the authenticated session.
- If the verifier fails to bind the number to the exact request/account/action, UI matching can be bypassed.
- Number matching **does not turn ordinary push into phishing-resistant FIDO/WebAuthn**.

Therefore, combine number matching with **contextual details**, authenticator protection, verifier checks, and stronger methods for high risk.

## 11. Push fatigue and non-user-initiated requests

Someone receiving continuous approval alerts may grow exhausted, confused, or tricked into thinking it is a glitch requiring them to "tap agree to stop." Systems must treat **anomalous requests as a risk signal**, not a reason to pressure users.

| Risk | Viable defense |
|---|---|
| Many pushes in a short time | Rate limits and cap pending requests; consider grouping alerts |
| User receives uninitiated requests | Clear instructions to **Deny/Report**; do not approve |
| Intentional harassment/account lockout via fake requests | Separate source-level limits from account policy to prevent DoS abuse |
| Requests from unusual IP/device | Increase verification, monitoring, and appropriate investigation |
| Resending push repeatedly for one challenge | Do not spawn extra independent approval requests; keep binding and expiry |
| Support agent tells user to "tap Approve" | Support procedures must **never ask** to approve a request the user did not initiate |

### 11.1. What to do when seeing an unfamiliar request?

Easy-to-remember guidance for users:

1. **Do not approve** requests you did not just create yourself.
2. Select **Deny** or **Report unfamiliar request** if available.
3. Open the service via a **known trusted bookmark/URL** to check recent sign-in activity.
4. If password exposure/account takeover is suspected, change credentials from a **trusted device** and follow incident guidance.
5. Never read codes, matching numbers, or follow approval demands sent by someone claiming to be support.

**Denying is not a user mistake.** The system should confirm the denial and clearly guide next steps.

## 12. "Deny" and "Report" should not be one vague action

These two actions serve different purposes:

- **Deny:** marks the current request unapproved and does not issue the corresponding session/action.
- **Report suspicious:** denies the request and emits a security event that can trigger alerts, temporary restrictions, further review, or user outreach via an appropriate channel.

Not every Deny tap means the account was compromised. A user might have opened the wrong tab or canceled their own login. Yet when they actively choose **"Not me,"** that signal needs dedicated handling rather than merely storing `status=denied`.

**Avoid permanently locking accounts from one fake request**: attackers can abuse push sending to cause denial of service. Response policies should balance protection with recoverability, backed by evidence distinguishing real incidents.

## 13. Protecting the approval app and post-authentication sessions

Displaying accurate details is an important layer, yet **insufficient** if the approval app is compromised or responses are unauthenticated.

Points to check:

1. **Authenticator securely enrolled:** device/credential bound to the right account, impossible to add via a weak recovery flow.
2. **Channel between app and verifier protected:** displayed details come from a verifiable source, not solely an untrusted push payload.
3. **User verified when required:** app unlock, PIN, or biometrics/UV per design; do not equate screen-lock unlock with verifier-received proof.
4. **Responses bound to real requests:** protected against spoofing, reuse, and cross-account transfer.
5. **No out-of-scope privilege grants:** login approval does not grant admin rights or allow swapping authenticators.
6. **Sessions protected after MFA:** session cookies/tokens, expiration, revocation, and re-authentication for sensitive operations still require dedicated controls.

### 13.1. Is push necessarily a possession factor?

**Not every push notification is MFA.** If an approval app merely sends an API request without proving authority to use a registered authenticator, or an old login session is abused to tap Approve without adequate protection, the assurance level can differ drastically from cryptographic authenticators with key binding and user verification.

The number of screens, alerts, and buttons **does not replace factor classification and what evidence the verifier actually checks**.

## 14. Evaluating trust boundaries of displayed info

Information users see can originate from many places. Good design distinguishes:

~~~text
Request-initiating Client
  |
  +-- User-Agent/host name/client IP ---> Observed data, can be wrong
  |
  +-- Requested action type ------------> Verifier checks and normalizes
                                         |
                                         v
                                Trusted request record
                                         |
                                         v
                                Registered approval app
                                         |
                                         v
                                User cross-checks
                                         |
                                         v
                              Authenticated/bound response
                                         |
                                         v
                                Verifier re-validates
~~~

For example, a client sending `device_name = "My Laptop"` does not make that name trustworthy. Services should rely on **registered or proven device identity** when available, treating self-reported names only as supplemental info. Likewise, never trust a client-supplied `action = "safe-login"` string masking a server-side permission change.

For transaction context, trusted sources must reflect **the final values the server will execute**; it is insufficient for the approval app to show a description submitted directly by a potentially compromised browser.

## 15. When are mechanisms stronger than ordinary push needed?

| Risk level/situation | Design direction |
|---|---|
| Standard account login | Contextual push, verifier binding, spam limits, clear Deny/Report |
| Sensitive data login | Prioritize strong MFA, device checks, and suitable session policies |
| Admin/high-privilege accounts | Consider **phishing-resistant cryptographic authentication** and user verification; limit weak fallbacks |
| Changing recovery email, removing MFA factor, adding device | **Step-up authentication** and explicit action verification; auditing and alerts |
| Granting major permissions or approving high-value transactions | Approval **bound to exact action contents**, trusted display channel |
| Initiating device suspected compromised | Do not treat push as proof of a clean endpoint; tighten controls, isolate/investigate per policy |

**Phishing-resistant authentication** like WebAuthn/FIDO2 is designed with cryptographic binding to service/origin, unlike merely adding matching numbers to push. Meanwhile, strong login auth must still pair with session, recovery, and post-login action protections.

## 16. UX design guide: clear, secure, and accessible

The goal is not cramming in as much data as possible; **put decisive data first**, explain trust levels, and ensure users can act safely.

### 16.1. Display priority order

1. **Action type** (sign-in, grant permission, change MFA, transaction...) — in plain language.
2. **Account and service/organization** — clear enough to distinguish accounts.
3. **Request origin** — device/app, timestamp, location labeled "estimated."
4. **Operation details** — recipient, permission scope, amount... if content approval is required.
5. **Matching code/expiration** — when used by the protocol.
6. **Safe actions** — Deny, Approve, Report unfamiliar request.

### 16.2. Accessibility

- Action labels must be clear to **screen readers**, not relying solely on color or button placement.
- Important text must not truncate under font zoom, language changes, or small screens.
- Button spacing avoids mis-taps; describe the impact of approving.
- Avoid forcing users to memorize too many digits/characters when they can compare through a safe, readable UI.
- Expiration must suit the threat model without pressuring users to **tap hastily**.

**Clarity is a security control:** a mechanism with plenty of data that is too confusing can also cause wrong approvals.

## 17. Functional and security test matrix

Every test case must check **what the UI displays** and **what the verifier actually accepts**. Testing only that the push screen looks nice is insufficient.

| ID | Lab scenario | Expectation |
|---|---|---|
| **T1** | One account, one valid sign-in request | Displays right account, action, initiating device; issues session only after valid approval |
| **T2** | Two accounts belonging to one user | Each request shows clear ID/tenant; no cross-approval |
| **T3** | Two requests arrive simultaneously | Selecting one approves only that one; never arbitrarily picks "latest" |
| **T4** | Client metadata reports misleading host name | UI labels data source or uses verified attributes; never treats name as trusted proof |
| **T5** | User did not initiate request | Deny/Report clear; no session issued, risk event logged |
| **T6** | Late push arrives after request expired | Cannot reopen or approve stale request |
| **T7** | Resubmit an already-used approval response | Verifier rejects replay, issues no extra session |
| **T8** | Login approval applied to MFA-change request | Verifier rejects due to action/request mismatch |
| **T9** | Matching code enabled, mismatched number picked | Approval does not complete |
| **T10** | Many push requests in a short window | Rate limits, spam controls engage without unreasonably locking account |
| **T11** | Lock screen and OS notification | No full email or sensitive details exposed before opening app |
| **T12** | Denied or canceled by requesting device | Request enters terminal state; old alert no longer valid |
| **T13** | Transaction altered after user viewed it | Old proof rejected for modified contents |
| **T14** | Revoke a registered approving device | Revoked device cannot approve new requests |
| **T15** | Device offline or missing push | Timeout and protected recovery option exist; MFA not silently dropped |
| **T16** | Screen reader/zoom/multilingual | Key content and Deny/Approve choices remain clear, not hidden |

Testing uses only **authorized lab accounts, devices, data, and systems**. For replay/concurrency cases, evaluate state and valid-proof conditions in the test environment without attempting to compromise real accounts.

### 17.1. Invariants to preserve

- No **valid approval proof** → no session issued / action executed.
- Approval for **request A** → invalid for **request B**.
- Approval for **sign-in** → invalid for **changing MFA / transferring funds**.
- Approval for **transaction X** → cannot be swapped to **transaction Y** afterward.
- Request **expired, denied, canceled, or consumed** → cannot complete again.
- Self-reported **device/location info** → never used as unverified security truth.
- Reporting unfamiliar requests → investigable with appropriate response; never leaks secrets.

## 18. Logging, monitoring, and incident response

To investigate an erroneously approved or spammed push, log **events**, never secrets:

| Audit field | Purpose |
|---|---|
| Request ID, creation/expiration times | Identify specific request and validity window |
| Account/tenant, action type | Avoid confusing accounts and purposes |
| Initiating device and data trust level | Reconstruct context seen by user |
| Handling authenticator (internal ID) | Verify right registered authenticator |
| Outcome Approve/Deny/Report/Expired | Separate valid approvals from suspicious events |
| Verification method, binding/UV state if relevant | Assess which policy conditions actually passed |
| Request count per time window | Detect push fatigue or abnormal behavior |
| Resulting session/action after approval | Audit outcomes and trace incidents |

Never log raw private keys, active OTPs, session tokens, unnecessary sensitive transaction data, or reusable authentication payloads. Restrict log access, retention periods, and linkage to identifying data per privacy policy.

### 18.1. Runbook when user reports "I wasn't signing in"

1. Identify the reported push's **request ID, account, and timestamp**.
2. Confirm the request was denied/expired or halted per system mechanism; never suggest tapping Approve.
3. Check **whether any new session was issued** and whether sensitive actions ran.
4. Review consecutive requests, connection origins, and authenticator status.
5. If password leak or account takeover is suspected, guide credential rotation on a **trusted device/channel**, revoke needed sessions, and inspect enrolled devices.
6. If the approving device is suspected compromised, assess unauthorized credential use and revoke/re-enroll per policy.
7. Record conclusions, notify account owner, and tune controls to curb recurrence.

Do not equate a single strange push with the account **definitely being compromised**; it is a signal to verify. Conversely, do not treat the user tapping **Deny** as proof no other session is being abused.

## 19. Three applied scenarios

### Scenario A — Notification missing account info

An employee uses one authenticator for personal and work accounts. The phone shows "Approve sign-in" with no account ID; the work computer is signing into the work account while an unauthorized login hits the personal account almost simultaneously.

**Analysis:** the two requests are easy to confuse. The UI must show **account/tenant, action type, initiating device, and timestamp** per request; the backend must never attach approvals to the latest request.

### Scenario B — Device metadata creates false trust

A push displays "Request from Your Laptop — Hanoi." Yet host names are client-reported and IP geolocation can be wrong. The user assumes it is definitely their familiar device.

**Analysis:** UI must explicitly mark **self-reported/estimated signals** alongside verified device status if present. Never use such metadata as independent authentication proof.

### Scenario C — Approving a transaction with missing contents

A banking app uses push showing "Confirm transaction" with only Approve. The user sees neither amount nor recipient.

**Analysis:** this is not full-context transaction approval. Valuable operations require showing **the most critical fields** and using proof **bound to the exact final contents** the server will execute. If contents change, re-confirmation is required.

## 20. Practice exercises

**Exercise 1 — Redesign the screen.** A push only says "Login attempt detected — Allow / Deny." Rewrite it into a screen with account, service, action, initiating device, timestamp, trust status, matching code (if any), Deny, and Report.

**Exercise 2 — Classify trust levels.** Categorize these fields into **verifier-verified**, **observable without certainty of physical source**, and **client-self-reported**: User-Agent, device name, source IP, authenticated tenant, bound device credential, estimated location.

**Exercise 3 — Race condition analysis.** Two login requests for the same account occur close together. The user approves the request from the device they are using. Describe why the system must not pick "the latest request" and which states/bindings must be checked.

**Exercise 4 — Approving sensitive actions.** Design push content for adding a new security key or granting admin privileges. List the exact UI fields to show and backend properties to bind.

**Exercise 5 — Push fatigue tabletop.** A user receives ten unexpected alerts in a short window. Propose Deny/Report UX, rate limiting, logging, alerts, and incident response; explain why users must not be told to "tap Accept to stop it."

**Exercise 6 — Analyzing number-matching limits.** A fake site relays an authentication request in real time. Explain how number matching reduces mis-taps yet does not create phishing resistance on its own.

**Exercise 7 — Privacy.** Compare details appropriate on the lock screen versus details shown only after opening the approval app.

## 21. Self-check questions

**Q:** Why is an "Approve sign-in?" alert insufficient?

**A:** The user does not know **which account, which action, and which device/session** is requesting. Missing context easily causes accidental approvals, especially with multiple accounts or push fatigue.

**Q:** Are the initiating device and approving device always the same?

**A:** No. The initiating device may be a desktop browser; the approving device is a registered phone/authenticator. There are also designs where both steps occur on the same device, requiring separate evaluation.

**Q:** Should "Chrome on Windows in Hanoi" be trusted completely?

**A:** No. User-Agent can be spoofed, IP location is only an estimate, and device names can be client-supplied. These are contextual hints, not hard proof.

**Q:** Does number matching make push phishing-resistant authentication?

**A:** Not automatically. It helps matching and lowers accidental approvals, yet can be tricked in a real-time phishing relay flow. Origin/RP-bound cryptographic methods like WebAuthn serve a different defensive goal.

**Q:** If two requests are pending, can one approval satisfy the newest request?

**A:** No. Responses must bind to the **exact request/challenge**, account, action, and state. Picking "the latest" can authorize a session the user never approved.

**Q:** Should a "Add new device" push display only "Sign in"?

**A:** No. That action modifies authentication mechanisms and future access, so it must state the exact action type and related info while applying appropriate step-up/binding.

**Q:** Is putting full details directly inside the OS push payload good?

**A:** Not necessarily. Lock screens can expose information; the app should open a protected channel to fetch trusted details and display them after appropriate access control.

**Q:** Does a successful login approval prove the user agreed to transfer funds?

**A:** No. Login authentication differs from transaction approval. Sensitive transactions require showing critical contents and binding confirmation to the final executed data.

**Q:** Can a successfully delivered push notification be used as authentication proof?

**A:** No. Push delivery only proves notification infrastructure processed the alert. The verifier must verify **an authenticated response from the registered authenticator** and all related binding/policy conditions.

## 22. Summary

Secure push approval design must combine **context users understand** with **proof the server can verify**:

1. **Account and organization:** who is being authenticated?
2. **Specific action:** sign-in, changing authenticators, updating recovery info, granting permissions, or which transaction?
3. **Initiating device/session:** which source, what is verified, and what is merely self-reported/estimated?
4. **Verifier-side binding:** right request, right account, right action, right authenticator, unexpired, and unused.
5. **Safe decisions:** deny, report, spam limits, protecting lock-screen privacy, and maintaining response capability.

**Remember:** **Never ask users to "tap Approve" without telling them exactly what they are approving, for which account, and from which device.** Equally, do not confuse a detailed screen with strong authentication: **displayed info must come from an accurate source, bind to the real request, and be verified by the verifier**. Number matching and contextual details cut errors; for high-risk accounts/transactions, add appropriate cryptographic mechanisms, device protection, session security, and recovery.
