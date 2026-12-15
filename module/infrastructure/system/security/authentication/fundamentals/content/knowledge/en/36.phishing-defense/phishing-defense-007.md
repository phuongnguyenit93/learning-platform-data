# Suspicious login

## 1. What is a Suspicious Login?

A **suspicious login** is a sign-in event or sequence of authentication activities containing signals that indicate an account may be used by someone else, credentials may have been exposed, or requests are being manipulated. Signals can come from a new device, unusual network, password attempts across multiple accounts, uninitiated MFA prompts, a newly added passkey/credential, or a session continuing activity in an anomalous manner.

Example: Huy normally signs into his work system from his personal laptop using a passkey. One evening, the system records multiple failed password attempts for Huy's account, followed by a successful login from an unseen browser. Minutes later, the account attempts to add an MFA method and change the recovery email. This sequence warrants investigation because it may indicate credential stuffing followed by account takeover and establishing persistence.

A single sign-in from a new device or new IP is not enough to conclude the account was compromised. A user may have changed phones, traveled for work, used a VPN, or switched networks. The system must correlate signals, distinguish succeeded vs. failed requests, evaluate source trustworthiness, and take proportional action.

In the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, handling suspicious logins connects credentials, phishing, MFA, passkeys, sessions, tokens, risk-based authentication, and account recovery. The objective is early detection, limiting attacker persistence, and guiding users to verify events via safe channels.

### Learning Objectives

After this lesson, learners can:

- Distinguish suspicious login attempts, anomalous successful logins, and suspected hijacked sessions.
- Recognize signals linked to phishing, credential stuffing, AiTM, MFA fatigue, and token theft.
- Correlate signals without drawing conclusions solely from IP, location, or fingerprint.
- Design safe "Was this you?" alert and verification flows.
- Build response workflows when users confirm or deny a login.
- Protect sessions, tokens, authenticators, and recovery channels post-incident.
- Design telemetry, auditing, rate limits, privacy, and detection testing.

## 2. Classifying Suspicious Login Events

Not every event carries the same meaning. Distinguish at least three categories:

| Category | Example | Meaning |
|---|---|---|
| Anomalous but failed attempt | Password spraying, repeated wrong OTPs, bot requests | Indicates probing or abuse; does not prove attacker gained access |
| Anomalous successful login | Valid credentials from new device, unintended MFA approval | Could be legitimate user or compromised credential/session |
| Suspicious post-login activity | Adding passkey, changing recovery email, creating API key, bulk data download | Could indicate persistence or attacker actions after hijacking session |

A system that alerts only on successful logins may miss password-guessing and MFA fatigue phases. Conversely, alerting on every mistyped password overwhelms users with notifications. Classify by severity, frequency, account impact, and verifiability.

### Attempt, Authentication, and Session Are Three Distinct Points

- **Login attempt:** an authentication request. It may be rejected before a session is created.
- **Authentication result:** the outcome of verifying credentials and additional factors.
- **Session activity:** requests using an authenticated state; an attacker may use stolen cookies/tokens without logging in again.

Therefore, "new login" alerts must clarify whether the event was a failed attempt, a successful sign-in, or activity from an existing session. Never describe a failed attempt as though an attacker accessed the account.

## 3. Common Signals

### 3.1. New Device or Browser

- A device never previously seen in the account's history.
- Unusual changes in browser, operating system, or device binding.
- One account accumulating multiple new sessions in a short span.
- A new device appearing right after a password reset or account recovery.

A new device can be completely legitimate. User-Agent strings and browser fingerprints can change after updates or be spoofed; they are supporting signals rather than proof of device identity. Device-bound keys or signals from device management systems carry more value when properly verified.

### 3.2. Unusual Network and Location

- New IP/ASN or poor reputation per threat intelligence sources.
- VPNs, proxies, Tor exit nodes, or hosting providers appearing in unexpected contexts.
- Rapid shifts in inferred geographic location.
- High request velocity or multiple accounts probed from one source.

IP geolocation can be inaccurate due to VPNs, NAT, roaming, cellular networks, and routing. "Impossible travel" is a signal for further inspection, not an automatic verdict of account compromise. Accounts should not be locked solely because a user is in another country.

### 3.3. Anomalous Authentication Behavior

- Many wrong passwords, or multiple usernames probed in the same pattern.
- One valid password tested across multiple accounts.
- Continuous invalid OTP/TOTP entries or unexpected MFA push bursts.
- MFA approved immediately after a sequence of repeated pushes.
- A new passkey or authenticator enrolled after an unusual login.
- Successful login following a password-spraying wave.

An MFA prompt the user did not initiate is a notable signal. Users should never approve simply to dismiss the prompt; they must reject it and report via official apps/support channels.

### 3.4. Post-Login Activity

- Changing password, email, phone number, or recovery factors.
- Adding/removing passkeys, security keys, TOTP, or trusted devices.
- Creating API keys, app passwords, or OAuth authorization grants.
- Disabling MFA, altering policies, or adding admins.
- Creating email forwarding rules, modifying mailbox delegation, or exporting data.
- Accessing sensitive data or downloading volumes deviating from baseline.

These actions may represent legitimate work, yet are also how attackers maintain access or exfiltrate data. Evaluate according to account role and action sensitivity.

### 3.5. Phishing and AiTM Signals

- User reports entering password/OTP on a login page from an email or message.
- Successful login after the user visited a spoofed URL.
- Indicators of MFA relay or unexpected push approval.
- Token/session used from a different client right after user sign-in.
- OAuth consent granted to an application of unknown origin.

In an adversary-in-the-middle (AiTM) attack, an intermediary page relays login details and MFA in real time to the real service and captures session cookies. Simply changing the password may not terminate stolen session cookies; sessions/tokens must be revoked and persistence checked.

## 4. Evaluating Signals and Avoiding False Conclusions

Each signal should be assessed for source, timing, confidence, spoofability, and relation to other events.

| Attribute | Question to answer |
|---|---|
| Provenance | Did the data come from the server, IdP, browser, managed device, or external source? |
| Freshness | When did the event occur; is it still relevant to current state? |
| Confidence | Is the source verified and how accurate is it? |
| Integrity | Can an attacker alter or spoof this signal? |
| Correlation | Do independent events reinforce or weaken the assessment? |
| Impact | If wrong, what are the consequences of allowing vs. denying? |

For example, a new IP and new browser appearing together might simply mean a user switched laptops on a business trip. If paired simultaneously with password spraying, uninitiated MFA pushes, and a recovery email change, the sequence carries far greater weight.

### Unknown Does Not Mean Safe

If a device fails to supply telemetry, the system must not assume the device is clean. Record an `unknown` state and apply policy using remaining evidence. Similarly, missing threat intelligence does not mean an IP is benign.

### Do Not Double-Count Correlated Signals

A new IP, new ASN, and new country can stem from a single network observation. Counting them as three independent pieces of evidence inflates risk. Group signals by source and relationship, cap weights, and record reason codes for investigation.

### Distinguish Anomaly from Compromise

- **Anomaly:** deviates from baseline; may be legitimate.
- **Suspicious:** exhibits one or more signals warranting review.
- **Confirmed compromise:** backed by strong evidence, such as user denial of activity, verified credential exposure, or investigation confirming session hijacking.

Never promote a single anomaly to confirmed compromise purely due to a high score. Automatic blocking decisions require clear policy, evidence, and recovery/support paths.

## 5. Suspicious Login Detection Pipeline

A typical pipeline:

1. Collect events from login gateways, IdP, MFA providers, session services, and APIs.
2. Normalize account, device, network, timestamp, result, and authentication context.
3. Correlate events by account/session/device and time window.
4. Evaluate signal quality, freshness, and reliability.
5. Classify attempt, successful login, or post-login activity.
6. Compute risk/evaluate rules and apply policy.
7. Execute monitor, step-up, restrict, revoke, or deny.
8. Send appropriate notifications and store audit logs.
9. Gather user feedback and verified investigation outcomes to improve detection.

```mermaid
flowchart TD
    A["Login / MFA / session / account events"] --> B["Normalize and correlate"]
    B --> C["Check provenance, freshness, confidence"]
    C --> D["Classify attempt, success or post-login"]
    D --> E["Risk and policy evaluation"]
    E --> F{"Decision"}
    F -->|Low / expected| G["Continue and monitor"]
    F -->|Uncertain| H["Step-up or notify"]
    F -->|Strong compromise signal| I["Block / revoke / contain"]
    G --> J["Audit and feedback"]
    H --> J
    I --> J
    J --> K["Review confirmed outcomes"]
```

Never let the detector grant roles or permissions directly. The detector outputs an assessment; the policy engine decides; authentication/session/resource servers enforce while still performing standard authorization checks.

## 6. Graduated Response Policies

Actions must align with event type, confidence, and impact:

| Situation level | Example | Applicable actions |
|---|---|---|
| Low | Single failed login with no other indicators | Log only; do not disturb user |
| Notable | New device, successful login with valid strong authenticator | Send lightweight notice; increase monitoring |
| Suspicious | Multiple login failures, unexpected MFA push, or unusual recovery activity | Independent step-up, restrict sensitive operations, require verification |
| High compromise suspicion | User denies successful login, session used from incompatible environment, verified credential compromise | Revoke sessions/tokens, block affected credentials, initiate incident response |
| Confirmed compromise | Investigation confirms attacker controls account | Broad containment, controlled recovery, inspect persistence, and notify |

Not every high-risk situation is solved by an OTP. If an attacker is relaying OTPs or controls email/SIM, sending another code over the same channel adds no independent proof. Prioritize phishing-resistant passkeys/WebAuthn or security keys when appropriate.

### Step-Up Authentication

Step-up may require:

- Passkeys/WebAuthn bound to the right RP ID and origin.
- Registered security keys.
- An independent MFA method not suspected of compromise.
- Re-authentication for sensitive actions.
- Transaction confirmation bound to recipient/amount if the action is a transaction.

Step-up must bind to the exact account, session, and transaction. The server verifies the result; never trust a client-sent "MFA complete" flag.

### Restrict Rather Than Full Lockout When Appropriate

When evidence is insufficient to revoke the entire account, temporarily block recovery modifications, authenticator additions, API key creation, or wire transfers while letting the user reach the security page to review activity. For confirmed compromise signals, apply stronger containment.

## 7. Safe Login Alerts for Users

Login notifications help users spot unauthorized activity. However, notifications themselves can be spoofed by attackers to lure users onto phishing sites.

### What to Include

- Clearly state whether the event was a successful login or failed login attempt.
- Timestamp and timezone.
- High-level device/browser description, if the source is sufficiently reliable.
- Approximate location, explicitly labeled as an estimate.
- Authentication method without exposing secrets.
- Instructions to open the official app/security page via saved bookmark or known address.
- How to contact support via official channels.

### What to Exclude

- Passwords, OTPs, recovery codes, session IDs, or tokens.
- Direct login links inside unexpected emails/SMS messages.
- Requests to reply with passwords or send verification codes to support staff.
- Unverified support phone numbers or URLs.
- Detector internals that could help attackers tune evasion.

Notifications may link to a security center if the organization maintains clear anti-phishing protections, yet the safest guidance remains opening the official app or typing the known domain directly. Never ask users to sign in via an unfamiliar link just to "confirm it wasn't you".

### Notification Example

```text
We detected a successful sign-in to your account.

Time: 21:14, 22/11/2026 (UTC+7)
Device: Desktop browser, not seen before
Approximate location: Ho Chi Minh City
Method: Passkey

If this was you, no action is needed.
If this was not you, open the official app yourself or enter the service
address you normally use, and go to Security to review active sessions.
Never share your password, OTP, or recovery codes with anyone.
```

This text is illustrative only. Systems should display methods/locations only when accurate and permitted by policy. Do not send this example verbatim as a real alert.

## 8. The "Was This You?" Flow

Response buttons in alerts or security centers must route into a secure verification workflow. Never let a single unauthenticated click automatically lock someone else's account.

### If the User Confirms "Yes, It Was Me"

- Record the feedback linked to the event and account.
- Do not automatically mark the device as trusted from an email click alone.
- If remembering the device, require completing sign-in with an authenticator under policy.
- Do not bypass other risk signals or policies for sensitive operations.

### If the User Selects "Not Me"

1. Verify the user via the official security center/app or an independent trusted session/credential.
2. Revoke the corresponding session/token; if the session cannot be isolated, consider revoking all devices per policy.
3. Block credentials or authenticators suspected of compromise.
4. Require changing the password if password exposure is possible.
5. Inspect newly added passkeys, MFA factors, recovery email/phone, OAuth grants, and API keys.
6. Audit post-login activity: account changes, email rules, data downloads, and admin permissions.
7. Send confirmation of containment and recovery guidance.

If the user cannot verify via a trusted channel, route them into account recovery. Never send verification codes to a new email/phone added by the suspicious session itself.

### Do Not Turn Email Responses into a Vulnerability

An attacker knowing an email address could submit spoofed "not me" requests to lock out a victim's account. Email responses should only generate a verification signal; broad revocation actions require policy protection and supplemental verification. For severe incidents, suspicious sessions can be temporarily held while preserving an account-owner recovery path.

## 9. Defending Against Common Login Attack Patterns

### 9.1. Credential Stuffing

Attackers test leaked username/password pairs from prior breaches across multiple services.

Measures:

- Rate limit by account, IP, subnet, ASN, and velocity; never solely by a single IP.
- Detect patterns where multiple accounts are tested from the same source or with the same passwords.
- Use password blocklists and check for breached passwords during password changes.
- Enforce MFA, prioritizing phishing-resistant methods.
- Return login errors that do not reveal whether an account exists.
- Never permanently lock accounts merely because attackers repeatedly submit wrong passwords; use throttling/risk controls.

### 9.2. Password Spraying

Attackers try a few common passwords across many accounts to evade per-account lockout thresholds.

Measures:

- Correlate by IP/ASN/device and account sets over extended time windows.
- Track failure distributions and username patterns.
- Apply adaptive rate limiting, bot defenses, and MFA.
- Alert when many accounts show identical attempt sequences.

### 9.3. Adversary-in-the-Middle (AiTM)

An intermediary page forwards login requests to the real IdP, capturing passwords/OTPs and potentially session cookies.

Measures:

- Use phishing-resistant passkeys/WebAuthn or security keys; credentials bind to origin/RP ID.
- Do not rely solely on TOTP/SMS OTP to stop AiTM.
- Harden session cookies with Secure/HttpOnly/SameSite and TLS.
- Revoke sessions/tokens when cookie theft is suspected.
- Monitor anomalous post-MFA logins and session usage.

### 9.4. MFA Fatigue and Push Bombing

Attackers flood push requests until the user grows weary and approves by mistake.

Measures:

- Number matching or displaying device/location context.
- Rate limits and caps on prompt counts.
- Allow denying/reporting unexpected prompts.
- Cancel older prompts when new requests arrive and audit push bursts.
- Transition to passkeys/security keys where suitable.

### 9.5. Session/Token Theft

Attackers steal cookies, refresh tokens, or access tokens and reuse them after the user has signed in.

Measures:

- Protect token storage and prevent XSS.
- Never place tokens in URLs or logs.
- Use short access token TTLs, refresh rotation/reuse detection.
- Use sender-constrained tokens where the ecosystem supports them.
- Check session/version state and revoke when compromise evidence exists.

### 9.6. OAuth Consent Phishing

Users are tricked into granting permissions to untrustworthy third-party applications.

Measures:

- Clearly display client name, publisher, and scopes.
- Restrict self-service consent for sensitive scopes.
- Monitor new grants or unusually broad scopes.
- Let users review and revoke connected apps.
- Revoke related grants/tokens when abuse is confirmed.

## 10. Protecting Login Pages and Support Channels

Login pages are primary phishing targets. Systems must make genuine pages recognizable and limit attackers' ability to abuse brand cues.

- Use HTTPS and stable, recognizable login domains.
- Use passkeys/WebAuthn so browsers/authenticators verify origins.
- Do not embed IdP login forms inside inappropriate iframes/embedded webviews.
- Never send passwords or OTPs via chat, email, or support tickets.
- Instruct users to open known domains/apps directly rather than clicking unexpected links.
- Maintain a phishing report channel and workflows for spoofed URLs.
- Control redirect URIs, open redirects, and links in emails.
- Enforce CSP, XSS defenses, and cookie/session protection.

The HTTPS padlock icon indicates only that the connection is encrypted to the open domain; it does not prove that domain is the right service. Guiding users to verify domains and use password managers/passkeys helps uncover spoofed sites.

### Customer Support

Support personnel must never ask users to read OTPs, recovery codes, passwords, or private keys. Support workflows must verify identity per policy and record audit trails. Never alter recovery emails/phones based solely on caller-supplied claims or an "urgent" email.

## 11. Handling Suspected Account Compromise

A playbook can be divided into containment, eradication, recovery, and monitoring.

### Containment

- Revoke suspicious sessions and refresh-token families; if scope is unclear, consider revoking all devices.
- Block credentials confirmed compromised.
- Temporarily restrict recovery modifications, adding authenticators, creating API keys, and sensitive transactions.
- Preserve logs/events for investigation.

### Eradication

- Change passwords from a clean device if password exposure is likely.
- Remove unfamiliar passkeys/MFA factors after verifying the account owner.
- Revoke abused OAuth grants, app passwords, API keys, certificates, or service credentials.
- Inspect mailbox forwarding, delegation, inbox rules, admin roles, and trusted devices.
- Remediate root causes such as phishing, XSS, malware, or weak token storage.

### Recovery

- Verify the account owner via independent methods.
- Restore secure recovery email/phone.
- Re-enroll MFA/backup passkeys.
- Perform a fresh sign-in and confirm remaining trusted devices.
- Notify of security changes and how to report further unusual activity.

### Monitoring

- Monitor logins, refreshes, MFA, recovery, and credential enrollments post-containment.
- Alert if old credentials continue being attempted.
- Track active sessions/tokens during propagation windows.
- Close the incident only after verifying no persistence or unauthorized access remains.

Changing passwords is insufficient if the attacker still holds session cookies, refresh tokens, rogue passkeys, or OAuth grants. Audit every persistence path.

## 12. Telemetry and Audit Data

A login event can include:

| Field | Purpose |
|---|---|
| Event ID | Correlation and idempotency |
| Account reference | Link event to account without exposing excess data |
| Timestamp | Time and timezone |
| Result | Success, failure, challenged, blocked |
| Authentication method | Password, passkey, TOTP, certificate, federation |
| Session reference | Link post-login activity |
| Device/network summary | Assessment signals, with provenance |
| Risk reason codes | Explain decisions |
| Policy/model version | Reproduce decisions |
| Correlation ID | Link gateway, IdP, MFA, and resource logs |

Never log passwords, OTPs, recovery codes, private keys, cookies, access tokens, refresh tokens, or full authorization headers. IP addresses, locations, and fingerprints require clear retention, access controls, and purpose limitations.

### Metrics to Track

- Login failure rates by account, IP, ASN, and client.
- Number of accounts targeted by password spraying/credential stuffing within the same window.
- MFA prompt counts, deny rates, and anomalous push approvals.
- Login success rates from new devices and confirmation rates as legitimate.
- Rate of users selecting "Not me".
- Time from report to session/token revocation.
- Rate of old sessions remaining active post-containment.
- False positive, false negative, and abandonment rates.

A "Yes, it was me" response is not automatically a perfect benign label; responses can be mistaken or sent by an attacker controlling the mailbox. Compromise labels should rely on investigation or sufficiently reliable evidence.

## 13. Java Example for Classifying Login Events

The following Java snippet illustrates separating event data from policy decisions. Boolean signals and thresholds are illustrative only; production systems require provenance, freshness, confidence, `unknown` states, and governed data.

```java
import java.time.Instant;
import java.util.Set;

enum LoginResult {
    SUCCESS, FAILURE, CHALLENGED, BLOCKED
}

enum LoginSignal {
    NEW_DEVICE,
    SUSPICIOUS_NETWORK,
    PASSWORD_SPRAY_PATTERN,
    MFA_PUSH_NOT_REQUESTED,
    RECENT_RECOVERY,
    CREDENTIAL_COMPROMISE_CONFIRMED,
    UNUSUAL_POST_LOGIN_ACTION
}

enum LoginResponse {
    RECORD_ONLY,
    NOTIFY,
    STEP_UP,
    RESTRICT_SENSITIVE_ACTIONS,
    REVOKE_SESSION,
    CONTAIN_ACCOUNT
}

record LoginEvent(
    String eventId,
    String accountId,
    Instant occurredAt,
    LoginResult result,
    Set<LoginSignal> signals
) {}

record LoginAssessment(
    int score,
    boolean confirmedCompromise,
    Set<LoginSignal> reasons
) {}

final class SuspiciousLoginDetector {

    LoginAssessment assess(LoginEvent event) {
        if (event == null || event.eventId() == null
                || event.eventId().isBlank()
                || event.accountId() == null || event.accountId().isBlank()
                || event.occurredAt() == null
                || event.result() == null || event.signals() == null) {
            throw new IllegalArgumentException("login event is incomplete");
        }

        int score = 0;
        Set<LoginSignal> signals = Set.copyOf(event.signals());

        if (signals.contains(LoginSignal.NEW_DEVICE)) score += 10;
        if (signals.contains(LoginSignal.SUSPICIOUS_NETWORK)) score += 15;
        if (signals.contains(LoginSignal.PASSWORD_SPRAY_PATTERN)) score += 25;
        if (signals.contains(LoginSignal.MFA_PUSH_NOT_REQUESTED)) score += 25;
        if (signals.contains(LoginSignal.RECENT_RECOVERY)) score += 15;
        if (signals.contains(LoginSignal.UNUSUAL_POST_LOGIN_ACTION)) score += 20;

        boolean confirmed = signals.contains(
                LoginSignal.CREDENTIAL_COMPROMISE_CONFIRMED);
        if (confirmed) score = 100;

        return new LoginAssessment(Math.min(score, 100), confirmed, signals);
    }
}

final class SuspiciousLoginPolicy {

    LoginResponse decide(LoginEvent event, LoginAssessment assessment) {
        if (event == null || event.result() == null || assessment == null
                || assessment.reasons() == null
                || assessment.score() < 0 || assessment.score() > 100) {
            return LoginResponse.CONTAIN_ACCOUNT;
        }

        if (assessment.confirmedCompromise()) {
            return LoginResponse.CONTAIN_ACCOUNT;
        }

        if (event.result() == LoginResult.FAILURE) {
            return assessment.score() >= 40
                    ? LoginResponse.NOTIFY
                    : LoginResponse.RECORD_ONLY;
        }

        if (assessment.score() >= 70) {
            return LoginResponse.REVOKE_SESSION;
        }
        if (assessment.score() >= 45) {
            return LoginResponse.STEP_UP;
        }
        if (assessment.score() >= 20) {
            return LoginResponse.NOTIFY;
        }
        return LoginResponse.RECORD_ONLY;
    }
}
```

Limitations of the example:

- Score is not a probability of compromise, and weights are not production thresholds.
- `CREDENTIAL_COMPROMISE_CONFIRMED` may only be set from a verified source, never from a standalone IP reputation lookup.
- A single login failure does not prove attacker access; production policy must weigh velocity and cross-account patterns.
- Before revoking sessions or containing an account, verify scope, authenticate the actor, and ensure recovery flows exist.
- Never use a standalone email reply as the sole proof to label a confirmed compromise.

## 14. Testing Suspicious Login Detection

| Test case | Expected result |
|---|---|
| Single login failure from a new IP | Logged; does not auto-lock |
| Multiple accounts probed with same password pattern | Detects spraying/credential stuffing |
| Successful passkey login from a new device | Evaluates context; does not default to compromise |
| User receives uninitiated MFA push | Way to deny/report exists; does not nudge toward approve |
| Successful login after anomalous MFA push burst | Step-up/contain per policy and investigate |
| User denies successful login | Independent verification, revokes appropriate sessions/tokens |
| Attacker uses cookie after password change | Session/token revoked or rejected per policy |
| Login right after completed account recovery | Increases scrutiny on sensitive actions |
| Device fingerprint shifts after browser update | Does not conclude compromise from fingerprint alone |
| Impossible travel via VPN/roaming | Combines other signals; does not deny purely on IP |
| New OAuth grant with sensitive scopes | Alerts/steps up/revokes grant per policy |
| Spoofed alert email | Users instructed to open known apps/domains directly |
| "Not me" click from unauthenticated email | Generates signal only; does not auto-lock account |
| Risk/detection service timeout | Fallback defined; sensitive actions do not fail-open |
| Duplicate event delivery | Idempotent consumer, no uncontrolled duplicate alerts |
| Login event missing device telemetry | Marked `unknown`, never treated as safe device |

### Tabletop Exercises

Run an end-to-end scenario: a user receives a spoofed email, enters password and OTP on an AiTM site, the attacker grabs the session cookie, signs in from another device, adds a recovery factor, and creates an OAuth grant. Operations must demonstrate ability to detect, verify with the account owner, revoke sessions/tokens, revoke credentials/grants, restore recovery channels, and inspect persistence.

Record time to detect, time to contain, number of sessions/tokens remaining valid, services receiving revoke events, and places where user instructions fell short. Update runbooks after every exercise.

## 15. Design and Operations Checklist

- [ ] Distinguish failed login attempts, successful logins, and post-login activity.
- [ ] Correlate account, device, network, MFA, session, and action signals.
- [ ] Track provenance, freshness, confidence, and `unknown` states.
- [ ] Never use IP, geolocation, or fingerprint as sole proof.
- [ ] Detect credential stuffing, password spraying, MFA fatigue, AiTM, and token theft.
- [ ] Define explicit allow/monitor/notify/step-up/restrict/revoke/contain policies.
- [ ] Prioritize phishing-resistant passkeys/WebAuthn or security keys for appropriate step-up.
- [ ] Bind step-up to the exact account, session, and transaction.
- [ ] Distinguish login failures from login successes in alerts.
- [ ] Alerts never ask for passwords, OTPs, or recovery codes; instruct opening known apps/domains.
- [ ] "Not me" requires verification; never let a single email click lock an account.
- [ ] Upon compromise, revoke both sessions/tokens and related credentials/grants.
- [ ] Inspect recovery methods, new passkeys/MFA, OAuth grants, API keys, and persistence.
- [ ] Protect logs; never record passwords, OTPs, tokens, cookies, or private keys.
- [ ] Maintain metrics, incident playbooks, tabletops, and false-positive/negative testing.

## 16. Summary

A suspicious login is a contextual signal requiring investigation, not an automatic conclusion of account compromise. Systems must distinguish failed login attempts, anomalous successful logins, and suspicious post-login actions; combine signals from trustworthy sources; and apply policies spanning monitor/notify through step-up, restrict, revoke, or contain.

User notifications are also part of the phishing surface. Alerts must accurately state the event type, omit secrets, never request OTPs, and guide users to open official apps/domains directly. When users deny a login or compromise evidence exists, verify independently, revoke related sessions/tokens and credentials, check persistence, and recover accounts safely. A well-built system protects users without turning every device upgrade or network switch into a false incident.
