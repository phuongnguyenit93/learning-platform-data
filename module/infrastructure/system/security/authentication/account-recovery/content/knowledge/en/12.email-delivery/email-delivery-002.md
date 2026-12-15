# Recovery email sender identity

In the **Email Delivery** chapter, **Recovery email sender identity** is the set of signals and constraints that establish under which identity, through which infrastructure, and within what authorization scope recovery emails are sent. This is part of **SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY**, serving users who have lost a password, MFA, passkey, or authenticator device.

Recipients need to recognize the service contacting them. Receiving mail systems need to verify sending domain usage. The recovery application needs to control the sending address, where replies go, and the link domain. These three needs are related but not identical: a familiar display name does not prove a message is authentic, and a message passing domain authentication does not prove the recipient is authorized to change credentials.

This lesson builds a controlled sender profile, explains the role of email authentication layers, and shows how to keep identity consistent from delivery configuration to the server-side recovery path.

## 1. Why is sender identity a security boundary?

Lan is waiting for a recovery email from the Hoc May service. At the same time, she receives a message with the display name "Hoc May - Security", a product-like logo, and a "Recover now" button. Looking only at the display name, Lan could mistake an email from an attacker's domain for a real email.

Another bug lies in the application: an API lets the caller pass `fromAddress` or `replyTo`. An attacker can use the product's legitimate sending infrastructure to generate a message with their own reply address. The recipient clicks Reply and sends sensitive information to a destination not controlled by the service.

Sender identity must therefore be managed as security configuration. It should not be arbitrary data flowing from a recovery request into an email.

Three questions must be kept separate:

| Question | Component that must answer |
|---|---|
| Does this email use a properly authenticated sending domain identity? | Email infrastructure and domain authentication mechanisms |
| Is the recipient going to the right recovery service? | URL domain, message content, and target application |
| Does the token presenter have sufficient proof for the requested action? | Server-side recovery policy and state |

A favorable answer in one row does not automatically decide the other two. An abused mail-sending system can still emit emails with valid domain authentication; the recovery endpoint must still verify token, expiration, single-use, risk, and action scope.

## 2. Identification layers in an email

The word "sender" can refer to several different components:

| Component | Role | Control point |
|---|---|---|
| Display name | Human-readable label in the mail UI | Chosen from product profile, not used to prove authenticity |
| `From` address | Author identity shown in header content | Use approved address and domain |
| SMTP `MAIL FROM` | Address at the SMTP envelope layer, used for bounce handling | Configured via sending infrastructure and bounce path verified |
| `Return-Path` | Bounce address trace recorded by the delivery system on the receiving side | Do not assume editing a header in a template configures the SMTP envelope |
| DKIM signing domain `d=` | Domain taking responsibility via signature for the message | Control signing domain and key usage permissions |
| `Reply-To` | Address mail clients typically select when replying | Fixed per support policy; never accepted from an anonymous client |
| Domain in URL | Where the browser goes when opening the link | Must belong to a controlled recovery path; not verified by `From` |

An illustrative profile for a product:

```text
Display name:    Hoc May - Security
From:            security@example.com
MAIL FROM:       b+<opaque-ref>@bounce.example.com
DKIM domain:     example.com
Reply-To:        help@example.com
Recovery domain: accounts.example.com
```

The `example.com` and `example.net` addresses and domains in this lesson are for illustration only, not production configuration. The reference portion in the bounce address must not contain recovery tokens, passwords, or unnecessary personal data.

A profile does not require every component to be the same address string. Each component has its own role; what matters is that the relationship between them is designed, approved, and verified.

## 3. Choosing a stable, recognizable identity

For recovery emails, choose a stable functional address, such as `security@example.com`, along with a display name consistent with the product. Do not use individual employee accounts as the default identity for security workflows.

The sending address and message content should match instructions published in the application or help center. Constantly changing domain names and sending addresses makes it hard for users to distinguish legitimate changes from spoofed emails.

Security email flows can be separated from marketing flows via dedicated sender profiles, API permissions, subdomains, or operational pipelines. This separation should be treated as a privilege-limiting and blast-radius reduction measure; simply creating another subdomain does not guarantee sending reputation is completely isolated.

A no-reply address may suit some products, but the message must clearly indicate the official support path. If a reply-accepting address is used, that mailbox must be operated and protected as a channel that may receive sensitive data. Do not create the expectation that users can reply to an email and then let replies fall into an unmonitored mailbox.

In particular, content must never instruct users to send passwords, OTPs, recovery codes, or full token links to staff. A valid support address does not turn collecting these secrets over email into a safe verification step.

## 4. What do SPF, DKIM, and DMARC protect?

### 4.1. SPF: sending authorization at the SMTP layer

SPF lets a domain publish which servers are authorized to send under the `MAIL FROM` or `HELO` identity. It does not itself authenticate the display name or `From` address the user sees. Therefore, an SPF pass for the provider's domain is not enough to prove the product's author identity. See [RFC 7208 on SPF](https://www.rfc-editor.org/rfc/rfc7208.html).

In deployment, operations teams need to confirm the actual SMTP identity used by the provider. Do not just look at an "SPF configured" checkbox on a dashboard and conclude every sender profile is right.

### 4.2. DKIM: signature bound to the signing domain

DKIM uses a signature and the signing domain's public key to verify signed message parts. The `d=` tag identifies the signing domain, and `s=` is the selector used when looking up the key. DKIM does not encrypt email content and does not itself prove the recipient is the account owner. See [RFC 6376 on DKIM](https://www.rfc-editor.org/rfc/rfc6376.html).

The application needs to know which domain the service is signing with, rather than merely checking that a `DKIM-Signature` line exists. Providers may sign with their own domain if a custom domain profile has not been properly configured.

### 4.3. DMARC: authentication results must align with the author domain

DMARC ties the domain in `From` to a passing SPF or DKIM identity. Passing DMARC requires at least one passing branch and proper alignment. Strict alignment requires an exact domain match; relaxed alignment relies on sharing the same Organizational Domain per the standard's mechanism. Domain owners publish policy, but the receiver decides how to handle the message. See [RFC 9989 on DMARC](https://www.rfc-editor.org/rfc/rfc9989.html).

Do not compare the last two labels of a domain name to infer Organizational Domain yourself. This lesson uses appropriate email inspection on the receiving infrastructure to observe results rather than re-implementing DMARC inside the recovery service.

The mechanisms above do not verify that a website inside the message body is a legitimate recovery destination. A spoofed domain can configure valid authentication for its own mail. The design still needs separate management of brand domains and target URLs.

## 5. Putting sender identity into an approved profile

An illustrative configuration profile:

```yaml
senderProfileId: recovery-primary
profileVersion: 3
tenantScope: public-product
fromDisplayName: Hoc May - Security
fromAddress: security@example.com
replyToAddress: help@example.com
envelopeFromDomain: bounce.example.com
expectedDkimDomain: example.com
providerIdentityRef: recovery-domain-primary
recoveryOrigin: https://accounts.example.com
allowedTemplateIds:
  - password-recovery-vi
  - recovery-verification-vi
status: APPROVED
```

This is an illustrative schema for design thinking, not required field names for a specific provider or a file structure to add to a project. Do not put API keys, DKIM private keys, or recovery tokens in profiles exported to clients.

Profile approval must confirm at least:

1. The organization has authority to manage the identity and domain being used.
2. The provider has been properly configured for that profile.
3. The reply address leads to a managed support channel.
4. Templates are permitted for the exact recovery purpose.
5. The target URL is a controlled origin with appropriate TLS.
6. Sending permissions are scoped to the required service and environment.

A "verified" profile at a provider is only part of approval. It does not automatically allow every tenant or every feature in the system to use that identity.

Profiles should be versioned so audit records know which configuration a message used. There is no need to copy secrets into audit logs to achieve this; use IDs and versions with appropriate lookup permissions.

## 6. Sending flows must select the profile from a trusted context

The initiating client should only supply necessary business inputs, such as an account identifier and an API-supported purpose. The server determines the tenant, target account, registered channel, template, and sender profile according to policy.

```mermaid
sequenceDiagram
    participant U as User
    participant A as Recovery API
    participant P as Policy and Sender Profiles
    participant Q as Queue
    participant W as Mail Worker
    participant M as Email Provider
    U->>A: Request recovery per API contract
    A->>P: Select profile from trusted tenant and purpose
    P-->>A: Approved profile ID and version
    A->>Q: Record send intent bound to request and challenge
    W->>Q: Pick up job
    W->>P: Verify profile is still permitted for use
    W->>W: Check channel, challenge state, and expiration
    W->>M: Send using controlled identity
```

Do not pass fields such as `From`, `Reply-To`, `Bcc`, `senderDomain`, or `recoveryBaseUrl` directly from a public request into the send command. When an admin API allows editing configuration, it must have separate authorization and checks; this is not a privilege of an anonymous recovery requester.

Illustrative pseudocode:

```text
context = resolveTrustedRecoveryContext(request)
profile = loadApprovedSenderProfile(
    context.tenant,
    context.purpose,
    environment
)

require profile is allowed for context
require template is approved for profile and purpose
require recipient is the eligible registered recovery channel
require challenge is active and unexpired
require profile.recovery_origin is an approved HTTPS origin

message = renderWithTypedMailLibrary(profile, template, challenge)
submitWithScopedProviderCredential(message)
```

This is an invariant model, not complete code. The send job still needs deduplication, error handling, and corresponding state checks. A provider reporting message acceptance is not proof that the user read the message or completed verification.

If no suitable profile is found, halt or defer according to policy. Do not silently fall back to a personal address, test domain, or unapproved default identity just to "get the mail out".

## 7. Templates must aid recognition and avoid dangerous habits

Example content for a password reset request:

```text
From: Hoc May - Security <security@example.com>
Reply-To: help@example.com
Subject: Hoc May account recovery instructions

You received this email because an account recovery request was made for Hoc May.
If you made this request, continue at the official recovery page.
The link is time-limited and valid only for the specified recovery step.

If you did not make this request, do not share the link or code with anyone.
You can open the official app or help page directly to check.
We will never ask you to send your password, OTP, or recovery code
in a reply email.
```

The snippet above is illustrative content, not a complete MIME-compliant message, and contains no real token. The HTML and plain text versions should convey the same purpose, navigation destination, and security guidance.

Do not write "password has been changed" if this is only an initiation email. Do not write "MFA has been removed" when the server has not performed that action yet. Mismatches between content and state can cause users to panic, seek support through fake channels, or misunderstand what has been authorized.

Logos, colors, and grammar help recognize a product, but they can be copied. Avoid teaching users that merely seeing a logo or display name means an email can be trusted. Guidance should provide an independent access path, such as opening the known official app or page directly.

Do not place unnecessary security information in the subject or preview, as they can appear on lock screens. Do not put tokens in display names, subjects, Reply-To addresses, or classification fields used by analytics tools.

## 8. Sender domain and link domain are two configurations to protect

Suppose an email has `From: security@example.com`, but the recovery button leads to a URL passed in by the initiator. A valid sender identity cannot save the recipient from that malicious link.

The server should construct the URL from an approved origin. Do not take `Host`, `X-Forwarded-Host`, or an arbitrary URL parameter directly to build the link. This is also the guidance in the [OWASP Forgot Password Cheat Sheet, URL Tokens section](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#url-tokens).

In the illustrative design, only the following origin is allowed for a profile:

```text
https://accounts.example.com
```

URLs must be parsed with an appropriate library to check scheme, host, port, and required constraints. Do not use simple string checks like "URL contains example.com". The following strings show why such checks are insufficient:

```text
https://accounts.example.com.attacker.example.net/recovery
https://accounts.example.com@attacker.example.net/recovery
```

In both cases, the actual host is not `accounts.example.com`. Do not use real tokens in examples, logs, or error reports.

If a provider offers URL rewriting for click tracking, evaluate it separately for recovery emails. The token could pass through another domain and another data-storage system. Tracking can be disabled for sensitive flows, or only a reviewed path used; do not assume marketing settings are also safe for emails carrying bearer tokens.

A domain starting with something resembling the brand, a valid HTTPS certificate, or a valid email signature does not prove the target domain belongs to the product. Each boundary must inspect its own subject.

## 9. Protecting DNS management, providers, and support mailboxes

Sender identity can be misused if DNS management accounts, signing keys, sending API permissions, or provider admin accounts are compromised. Defense must cover these points rather than only protecting token-issuing endpoints.

Design measures should include:

- Grant least-privilege sending API permissions per service and environment; restrict identity-modification permissions where only sending is needed.
- Manage secrets in an appropriate store, without embedding keys in templates, frontends, or logs.
- Protect admin and DNS accounts with access control, strong authentication, and change auditing.
- Manage the lifecycle of signing keys, selectors, sender profiles, and provider accounts under a clear ownership process.
- Isolate template-editing permissions so a less-trusted component cannot turn security emails into phishing emails.

In multi-tenant systems, each profile must be bound to its permitted tenant scope. Verifying domain ownership for tenant A does not allow tenant B to choose that address. A tenant without its own approved identity may use a platform profile per policy, provided the display name does not mislead users about who is responsible.

Test environments need safeguards to prevent accidental sends: controlled recipient allowlists, sandbox providers, or equivalent blocks. Do not let a test build use production configuration and send links pointing to the wrong environment to real users.

The Reply-To mailbox must be protected with role-based access control. If staff receive an email containing a recovery link, they must not open or submit the token on the user's behalf; handle it under the organization's sensitive data procedures.

## 10. Verifying on real emails and handling changes

Configuration checks are necessary, but do not reliably reflect what is actually emitted. Perform controlled test sends and inspect the email on the receiving side to confirm the display name, From address, bounce path, signing domain, and actual URL destination.

Authentication results should come from a trusted receiving system. An `Authentication-Results` line inside a header block supplied arbitrarily by a sender is not proof on its own. When analyzing, identify the results recorded by a trusted receiving boundary.

If a message uses the product's From address but only passes authentication for the provider's domain, review the signing profile and sending configuration. Do not tweak the display name to mask an unexpected signing domain or SMTP identity.

Identity changes should be rolled out in verifiable steps:

1. Inventory which profiles and flows use the old identity.
2. Prepare the configuration, sending permissions, and keys needed for the new identity.
3. Verify actual messages across the relevant sending paths.
4. Synchronize in-app copy and support documentation.
5. Shift traffic in a controlled manner, watching for errors and abnormal mail classification.
6. Revoke permissions no longer needed after the planned transition period.

Choosing stricter anti-spoofing policies must also account for legitimate flows and operational data. Do not blindly change shared DNS policies without knowing whether support, billing, or other services still use that domain.

Changing providers or rotating email signing keys does not automatically revoke already-issued recovery tokens. If a recovery secret exposure occurs, handle challenge lifecycles, recovery privileges, and sessions with dedicated mechanisms. If an incident affects only sender identity, do not mass-lock user accounts without corresponding grounds either.

## 11. Scenario: a real email leads the user to a fake channel

An application allows clients to pass `supportEmail` and `baseUrl` in a recovery request. The server uses a valid provider account to send a message with `From: security@example.com`, but populates Reply-To and the link from those two fields.

An attacker requests recovery for Lan, choosing their own Reply-To and a spoofed site as the target URL. The email may look on-brand and be delivered through real infrastructure. The flaw is that the application allowed untrusted data to dictate the rest of the identity and journey.

The proper fix is to remove both configuration privileges from the public API. The server selects an approved profile by tenant, purpose, and environment; that profile determines From, Reply-To, and the recovery origin. The recipient must be an eligible channel of the account per policy, not an arbitrary new address in the request.

Audit events record the profile and template used for investigation. Client-supplied fields are ignored or rejected per contract. Data placed into headers is constructed with a typed email library, without raw string concatenation; CR/LF characters are not allowed to inject extra headers.

When Lan submits the token, the server still verifies the matching request, account, and purpose, checking expiration, revocation, and single-use. The success of sending the email does not allow skipping those conditions or automatically creating a full-privilege login session.

## 12. Behaviors to verify during implementation

This table describes expected behavior, not test results executed alongside this lesson.

| Scenario | Required behavior |
|---|---|
| Client supplies arbitrary From or Reply-To | Does not alter the identity of the approved profile |
| Client injects CR/LF into a field that can enter headers | Does not create extra headers, recipients, or unauthorized content |
| Correct display name but address belongs to another domain | Do not treat display name as proof of authentication |
| Provider changes default signing identity | Detect that actual message mismatches profile and fix configuration |
| SPF passes but for a domain not aligned with From as required | Do not conclude product identity is authenticated from SPF alone |
| Tenant B selects tenant A's profile | Reject according to profile scope |
| Sender profile unapproved or revoked | Do not silently send with an out-of-policy fallback identity |
| Marketing template with tracking enabled used for token email | Block or evaluate configuration under recovery email policy |
| URL contains brand name but actual host differs | Fails origin check |
| Request modifies Host or forwarding headers | Does not alter the approved recovery origin |
| Reply-To is an unmanaged mailbox | Do not consider the profile ready for user support |
| Test environment receives real user list | Do not send outside the permitted recipient scope |
| Provider reports message acceptance | Do not yet treat as proof of ownership or recovery completion |
| Email signing key rotated | Do not assume old recovery tokens are revoked |
| Log records a send event | Store only appropriate references and versions; do not leak tokens, API keys, or secret URLs |
| User who lost MFA receives email with correct identity | Still apply proof policy for MFA recovery actions |

A good sender profile helps users recognize the service and helps email infrastructure verify domain usage. Its security value depends on keeping configuration privileges, actual sending paths, Reply-To, target URLs, and recovery policy controlled together. All permissions to change credentials or replace sessions must still be decided from server-side proof and state.