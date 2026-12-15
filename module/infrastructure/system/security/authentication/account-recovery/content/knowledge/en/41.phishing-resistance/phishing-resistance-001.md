# Recovery message authenticity

An account recovery message often arrives at the exact moment a user is anxious about losing a password, phone, MFA, or passkey. The user may accept an unusual instruction simply because it promises to restore access. Therefore, this message is both a support mechanism and an attack surface.

**Recovery message authenticity** is the ability to verify the issuing source and appropriate integrity of a message, while correlating it with a specific recovery request. The design goal is to help the recipient understand who is contacting them, what action is being proposed, and where recovery secrets are permitted to be received.

This lesson focuses on email, SMS, and in-app notifications in the recovery flow. The content templates, expiration times, and architectures below are illustrative designs; they must be adjusted according to the service's risk profile.

## 1. Three questions that must be separated

| Question | Relevant evidence | What cannot be concluded yet |
| --- | --- | --- |
| Was the message issued through infrastructure authorized by the organization? | Sending domain authentication, sending service authorization, internal event data | The legitimate owner requested recovery |
| Does the message belong to an active transaction? | Operation type, request ID, timestamp, server-side state | The person reading it is the account owner |
| Is the requester eligible to perform the change? | Recovery evidence and corresponding verification policy | All old sessions or authentication methods are safe |

A completely genuine email can still be sent because an attacker entered the victim's address into the forgot-password feature. Conversely, a fake email can contain the exact name, address, and device details obtained from another source.

Therefore, do not infer:

```text
Message looks on-brand
    ⇒ genuine message
    ⇒ request created by the legitimate owner
    ⇒ allowed to remove MFA
```

Each arrow requires its own verification mechanism. Logos, tone of voice, and email footers only assist identification; they are not authorization evidence.

## 2. Attack scenario: using a real message as a prop

Lan receives a password reset email from the genuine service. Immediately afterward, someone calls claiming to be support staff and says: "I just sent a verification email, please read the code to cancel the unusual request."

The actual sequence of events may be:

1. The attacker initiates a recovery request for Lan's account.
2. The system sends a genuine message to the registered channel.
3. The attacker uses the appearance of the email to increase the credibility of the call.
4. Lan gives the code or link to the caller.
5. The caller uses the received secret to continue the recovery flow.

The incident does not require spoofing the sending domain. The design needs to prevent jumping from "I received a real message" to "the person calling me is authorized to handle the account."

A useful convention for the service is: support staff do not collect passwords, OTPs, recovery codes, or recovery links over the phone, reply emails, or chat. If verification is needed in the support process, the user operates within an independently opened official interface.

## 3. Trust chain from event to action

An illustrative architecture can separate components as follows:

```mermaid
sequenceDiagram
    participant U as User
    participant R as Recovery Service
    participant S as State Store
    participant M as Sending Service
    participant O as Official App or Website
    U->>R: Start request
    R->>S: Store transaction, purpose, recipient channel, expiration
    R->>M: Send using trusted template and configuration
    M-->>U: Recovery message
    U->>O: Open official channel and cross-check request
    O->>S: Verify transaction and evidence
    S-->>O: Status and permitted actions
    O-->>U: Display next step
```

Boundaries to keep in mind:

- The client may request to start recovery, but must not determine the sending domain, action URL, or alternative recipient address.
- The sending service only delivers messages; a delivery webhook does not mean the recipient has proven their identity.
- The code-entry interface must check server-side state; text in the message is not the authoritative source of recovery permissions.
- A screen displaying request history when unauthenticated must also be protected so it does not leak account information to outsiders.

If the user opens the website via a bookmark or types a known address manually, the service still needs a suitable way to proceed: entering a code in the official flow, using backup evidence, or going through a support workflow. Do not design an independent verification option that only exists on paper.

## 4. Email authentication: understanding SPF, DKIM, and DMARC properly

The three mechanisms serve different roles:

| Mechanism | Primary meaning | Limitations to remember |
| --- | --- | --- |
| SPF | Checks whether the sending host is authorized by the domain used in SMTP | Does not authenticate the sender's display name; not a content-signing mechanism |
| DKIM | Signature of the signing domain over covered message parts | The signing domain may differ from the domain the reader sees; does not prove the request is legitimate |
| DMARC | Requires valid SPF or DKIM with alignment to the domain in the From header | Does not guarantee the content is safe or that the account owner requested recovery |

The corresponding protocol specifications are in [RFC 7208 on SPF](https://www.rfc-editor.org/rfc/rfc7208.html), [RFC 6376 on DKIM](https://www.rfc-editor.org/rfc/rfc6376.html), and [RFC 9989 on DMARC](https://www.rfc-editor.org/rfc/rfc9989.html). RFC 9989 explicitly notes that a DMARC pass does not guarantee a message is safe.

For example, an email from a lookalike domain owned by an attacker can pass authentication for that domain itself. Additionally, if a legitimate sending account is compromised, sending-domain checks cannot automatically detect the intent of individual messages.

### How to apply in a recovery system

In the illustrative design, the organization selects a stable sending identity, such as `security@notify.example.com`, and manages mail providers and signing keys as security assets. Every legitimate sending source is inventoried before tightening receiving-policy enforcement.

Do not switch policies mechanically in a way that causes legitimate recovery emails to be blocked en masse. Likewise, do not downgrade controls indefinitely just to keep an unmanaged email integration running.

Authentication results must be interpreted by trusted receiving infrastructure. A "verified" label or a header block copied into the email body has no equivalent value.

## 5. Action URLs must come from trusted configuration

A message with a legitimate sending source is still dangerous if its link is constructed from client data. For example, if the service reads the request's `Host` header to build the link, an attacker can cause the system to send a genuine email containing a URL of their choosing if the proxy and application chain do not properly control headers.

OWASP recommends constructing HTTPS URLs from a fixed value or a list of trusted domains, rather than relying directly on the Host header; tokens should be cryptographically random, expire, and be single-use. The recovery page should use `Referrer-Policy: no-referrer` to limit leakage via the referrer. See [Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

For the illustrative system, the design decisions are:

- The public origin is configured as `https://accounts.example.com`.
- Action routes belong to a set owned by the service.
- The client does not send arbitrary `recoveryBaseUrl`, `sender`, `replyTo`, or `redirectUrl` values.
- The handling page does not forward tokens to external websites.
- Link shortening and click tracking features of the sending provider are specifically disabled for messages containing recovery secrets.

URL comparison:

| Illustrative URL | How to interpret |
| --- | --- |
| `https://accounts.example.com/recovery/continue` | Host matches example configuration; server must still verify the transaction |
| `https://accounts.example.com.attacker.example/recovery` | Host belongs to `attacker.example`, not `example.com` |
| `https://accounts.example.com@attacker.example/recovery` | Host is `attacker.example`; the part before `@` is not the host |
| `https://accounts.example.com/redirect?next=...` | Initial host is correct, but the redirect target must still be controlled |
| `https://short.example/abc` | Readers cannot easily identify the true destination from the message |

HTTPS protects the connection to the accessed host; it does not confirm that the host is the brand the user intends to contact.

### Java example: fixing the destination

The following snippet only illustrates constructing a URI from a fixed origin and route. It assumes the token has already been generated by the service using a CSPRNG and encoded in URL-safe Base64 without padding.

```java
import java.net.URI;
import java.util.Objects;
import java.util.regex.Pattern;

public final class RecoveryLinkFactory {
    private static final String PUBLIC_ORIGIN =
            "https://accounts.example.com";

    private static final Pattern TOKEN_FORMAT =
            Pattern.compile("[A-Za-z0-9_-]{43}");

    private RecoveryLinkFactory() {
    }

    public static URI passwordResetLink(String token) {
        Objects.requireNonNull(token, "token");

        if (!TOKEN_FORMAT.matcher(token).matches()) {
            throw new IllegalArgumentException("Invalid token format");
        }

        return URI.create(
                PUBLIC_ORIGIN + "/recovery/password?token=" + token
        );
    }
}
```

The 43-character length in the example corresponds to the unpadded Base64 URL representation of 32 bytes. Format validation does not prove the token was issued, is unexpired, or belongs to the right account; the receiving endpoint must perform those checks.

Do not add a `host` parameter from the request to the factory just to support multi-tenancy. For multi-tenancy, the server should select an approved configuration from a reliably established tenant identifier.

## 6. Designing content to help users verify

A good message answers: what operation, when, for which account at a minimal disclosure level, and what the recipient should do if they did not initiate the request.

Example content for a hypothetical service:

```text
Subject: Password reset request

We received a password reset request for account p***@example.net
at 09:20 on 23/11/2026, Vietnam time.

Request reference code: RQ-7K2M
The continuation link is valid until 09:35 on the same day.
Processing location: accounts.example.com

If you made this request, please continue in the official recovery flow.
Do not send this code or link to anyone, including people claiming to be support.

If you did not make this request, do not proceed.
Open the installed app or your saved service address to check security.
Receiving this message does not mean your password has been changed.
```

In an actual transmission, the link containing the token can be placed in an action button and its corresponding plain-text version. The mention of `accounts.example.com` is only an example; the organization must use a real domain it manages.

A reference code like `RQ-7K2M` is for cross-checking and support, **not a secret proving identity**. If a code is used to grant authorization, it must be managed as a token and must not be presented as a harmless public code.

The 15-minute expiration here is only an example. The server must determine validity based on actual state; a delayed email must not extend the expiration window.

### Details to avoid

- Bundling "reset password", "remove MFA", and "change recipient address" under a vague button like "verify account".
- Threatening to lock or delete the account if the recipient does not click immediately.
- Asking to reply to the message with an OTP, recovery code, or photos of identity documents.
- Inserting promotional links, attachments, or unnecessary QR codes into recovery messages.
- Presenting a guessed device name or location as a definitive assertion of identity.

Client-supplied information, such as display names and device descriptions, must be treated as untrusted data. In HTML, use templates with proper escaping; in headers, do not directly concatenate strings that may contain CR/LF. Ideally, recovery messages do not need to contain free-form content entered by the initiator.

## 7. Binding the message to a server-side transaction

An illustrative transaction record has the following attributes:

```text
RecoveryRequest
  requestId
  accountId
  purpose                  // RESET_PASSWORD, RECOVER_MFA...
  channelId
  channelVersionAtIssue
  tokenDigest
  createdAt
  expiresAt
  state                    // PENDING, CONSUMED, EXPIRED, CANCELLED
  templateVersion
```

`channelId` points to a channel that is already registered and compliant with the recovery policy. The service does not switch to an address newly entered by the requester just because the old address "no longer works." Lost-channel scenarios must go through a separate recovery policy.

`channelVersionAtIssue` helps detect if the channel configuration changed while the request was pending. With a cautious design, if the version no longer matches, the old request is halted for re-evaluation instead of sending a token to an unexpected new destination.

The purpose must also be bound. A password reset token does not implicitly allow registering a new passkey or removing MFA. The landing page displays the operation based on the server-side record rather than trusting an `action` parameter in the URL.

### Permissions of each component

A reasonable permission boundary is:

- Recovery Service creates and controls the transaction.
- Notification Service only builds content from approved templates and sends it to a validly selected destination.
- Support Console looks up status according to granted permissions, without letting staff read raw tokens.
- Completion endpoint verifies the transaction and performs an atomic state transition to prevent reuse.

If a token must exist temporarily in a queue or sending provider, that transit path and storage must be protected with restricted read access and retention limits. Storing only a digest in the primary database does not mean the token is absent elsewhere.

### Opening a link does not mean approving a change

Mail filters or link preview tools may access URLs before the user does. Therefore, the design should not change passwords, remove MFA, or enroll authenticators solely on a GET request.

A GET request can take the user to an explanation page and the continuation step. Impactful actions require an appropriate explicit step, CSRF protection, and server-side state verification. If exchanging the token for a limited recovery session is implemented, it must clearly design how to prevent scanners from needlessly consuming the token and ensure that session only has necessary permissions.

These measures help the flow function properly, but they do not turn clicking a link into cryptographic phishing-resistant evidence.

## 8. Differences between email, SMS, and app notifications

| Channel | Risks when assessing authenticity | Illustrative design direction |
| --- | --- | --- |
| Email | Spoofed display name, lookalike domain, rewritten links, compromised mailbox | Manage sending domain, stable link destination, provide an independent way to open the service |
| SMS | Sender name or phone number easily mistaken for a guarantee; short URLs hard to inspect | Short content, state purpose clearly, avoid asking to forward codes to others |
| Push | Users approve due to fatigue; lock screen content may leak | Hide secrets, open official app, reload details from server |
| In-app inbox | Session may no longer be trusted; device may be lost | Check view permissions, authentication timestamp, and policy for sensitive actions |

For push notifications, do not grant permission to make changes merely because the OS displayed a notification. The app needs to re-read the event from a trusted API, check access permissions, and show the user the exact type of change.

If the user loses all devices, push cannot be the sole continuation path. Email and push should also not be treated as two independent pieces of evidence if both are controlled by the same device suspected of being compromised.

## 9. Message authenticity and phishing resistance

A well-operated email flow can still be tricked into forwarding a token to someone else. DMARC, clear templates, and stable destination domains reduce many risks, but do not cryptographically bind the authentication output to the right session and the right verifier.

NIST SP 800-63B-4 distinguishes phishing-resistant mechanisms based on channel binding or verifier name binding. Manually entered OTP codes are not considered phishing-resistant; WebAuthn is an example of verifier name binding. See [NIST, Phishing Resistance section](https://pages.nist.gov/800-63-4/sp800-63b.html#phish).

The design implication for account recovery with passkeys is: do not infer the quality of the recovery path from the quality of the everyday sign-in path. If a single email link is enough to remove all strong factors and attach a new one, account protection still depends on that recovery policy.

In an illustrative design for high-risk accounts, email may notify or open a workflow, while permission to replace an authenticator requires additional evidence, risk assessment, or a defined support procedure. The message must accurately state this role, avoiding leading users to think "confirming an email" always means "full authority to recover the entire account."

## 10. When receiving an unexpected message

Two situations need to be distinguished.

**Only a request was created:** inform that a recovery request occurred, without asserting the account has been compromised. The recipient does not need to complete that request. Do not automatically lock the account just because someone knows the address and repeatedly requests recovery.

**A change has been completed:** the notification must clearly state which password, MFA, passkey, or recovery channel changed at an appropriate disclosure level. Incident response guidance needs to direct the user to the official support channel or security interface.

In both cases, allow the recipient to independently open a known address or app. The FTC recommends contacting organizations using known genuine contact information when suspecting a message, rather than relying on contact details inside that message itself. See [Phishing scams can be hard to spot](https://consumer.ftc.gov/consumer-alerts/2024/12/phishing-scams-can-be-hard-spot).

A "not me" button is also an action that requires careful design. If anyone with the link or a link scanner can lock the account, the anti-abuse feature becomes a denial-of-service tool. Users can be directed to a review and support page; authority to cancel requests, revoke sessions, or lock accounts must be defined separately.

## 11. Operational observability without leaking secrets

Authenticity also depends on the ability to explain why a message was sent. An illustrative event model might record:

```json
{
  "event": "RECOVERY_MESSAGE_DISPATCHED",
  "requestId": "internal-request-id",
  "purpose": "RESET_PASSWORD",
  "channelId": "registered-channel-id",
  "templateVersion": "password-reset-v3",
  "providerMessageId": "provider-generated-id",
  "dispatchState": "ACCEPTED"
}
```

`ACCEPTED` only describes that the provider accepted the send request. Delivery, open, link-click, and verification completion statuses are distinct events; do not use a single metric to represent all of them.

Do not log tokens, verification codes, or full recovery URLs. OWASP also recommends limiting email address data in logs and controlling access to related data. See [Email Validation and Verification — Logging and Monitoring](https://cheatsheetseries.owasp.org/cheatsheets/Email_Validation_and_Verification_Cheat_Sheet.html#logging-and-monitoring).

In the illustrative architecture, points that may store requests—such as reverse proxies, APM, analytics, traces, and support tools—all need to be configured according to that principle. Disabling click tracking in email does not solve the issue of tokens still being recorded in the landing page's access logs.

Sending frequency per account and channel can be observed to detect campaigns generating genuine emails as bait. When rate-limiting sends, clearly communicate the status to users on legitimate flows so they are not driven to seek "support" through an unfamiliar channel.

## 12. Applied example: MFA recovery after losing a phone

A hypothetical service receives an MFA recovery request from a new device. An email is sent to the registered channel, containing a reference code and instructions to open the official page. There, the system indicates this is an MFA recovery request, not a password reset request.

There are three ways to interpret this:

| Situation | What the system should infer | Appropriate next step |
| --- | --- | --- |
| Account owner created the request and still has backup evidence | Basis to continue verification | Verify evidence according to policy before replacing MFA |
| Account owner did not create the request | Unexpected request, insufficient to conclude compromise | Do not complete; open official security or support flow |
| Someone calls demanding the code from the email | Sign of secret harvesting via another channel | Do not relay the code; end interaction and contact independently |

Even when the email passes sending-domain checks, the system still does not skip evidence verification. Even when the request is validly completed, managing old sessions, lost methods, and change notifications must still follow post-recovery policy.

What must remain consistent throughout is: **the message states what is happening; the server decides what is permitted; the user has a path back to the official channel to verify independently**.

## References

- [OWASP — Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): password reset URLs and tokens.
- [OWASP — Email Validation and Verification Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Email_Validation_and_Verification_Cheat_Sheet.html): sensitive data in email flows and logs.
- [RFC 7208 — SPF](https://www.rfc-editor.org/rfc/rfc7208.html), [RFC 6376 — DKIM](https://www.rfc-editor.org/rfc/rfc6376.html), [RFC 9989 — DMARC](https://www.rfc-editor.org/rfc/rfc9989.html): meaning and limits of sending domain authentication.
- [NIST SP 800-63B-4](https://pages.nist.gov/800-63-4/sp800-63b.html): phishing resistance in authentication protocols.
- [FTC — Phishing scams can be hard to spot](https://consumer.ftc.gov/consumer-alerts/2024/12/phishing-scams-can-be-hard-spot): verifying via known contact information.
