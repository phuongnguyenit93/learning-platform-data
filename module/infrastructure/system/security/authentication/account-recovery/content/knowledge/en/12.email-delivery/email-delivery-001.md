# Recovery email template

## 1. A recovery email template needs to help users do the right thing

An account recovery email is a security message that may carry a link or code proving access to a registered channel. The email template must help recipients understand why they received the message, what action is being requested, its expiration time, and what to do if they did not initiate the request.

In systems supporting lost passwords, MFA, passkeys, or authenticator devices, the same phrase "account recovery" can conceal very different permission levels. An address verification email does not prove eligibility to disable MFA. A case receipt notification does not mean the account has been recovered either. Template content must accurately reflect the state and purpose of the workflow.

The email template is also where data from the recovery service is transferred into message headers, HTML, plain text, and the delivery provider. If data comes from the wrong source or is escaped in the wrong context, a well-formatted template can still direct users to a fake page, leak tokens, or mislead them about account safety.

This lesson focuses on template design and the data contract for recovery emails. The examples use `.test` domains and placeholders for illustration; they do not contain real links or tokens.

### Learning objectives

- Build email content suited to each recovery purpose and state.
- Separate trusted data from input that the requester can control.
- Produce consistent, readable HTML and plain text versions with minimal external resource dependencies.
- Protect secrets during rendering, sending, retrying, and delivery observation.
- Distinguish sending an email, opening an email, verifying proof, and completing recovery.

## 2. Content contract of a recovery email

Recipients need to be able to answer the following questions without guessing:

| Question | Required content | What to avoid |
| --- | --- | --- |
| Which service does this email relate to? | Familiar service name and stable sender identity. | Brand name taken from an unverified request. |
| Why am I receiving this email? | Brief description of the purpose, such as a password reset request. | Claiming the recipient requested it themselves when the system only knows someone entered an identifier. |
| What do I need to do? | One primary action with a clear label. | Competing buttons, advertisements, or asking to reply with secrets. |
| How long is the action valid? | Expiration reflecting the token record and an explicit time zone. | Stating a duration that mismatches the token or always recalculating from when the message is opened. |
| What if I did not request this? | Instructions to ignore it and an official support path for unusual activity. | Threatening to lock the account if not clicked, or guaranteeing the account is definitely safe. |
| Can this email be shared? | Reminder not to share links, codes, or passwords. | Asking to forward the entire email to support. |

An initiation email should not say "Account has been verified" or "MFA has been removed" if the business event was only issuing proof. The wording must not get ahead of the permissions the server has actually granted.

### 2.1. Subject and preheader

The subject should be short, accurately describe the purpose, and avoid sensitive data. For example:

```text
Password reset instructions for Example Service
```

Do not put tokens, OTPs, full email addresses, phone numbers, session IDs, or sensitive device details in the subject. The subject and preview text can appear on lock screens, shared mailboxes, or notification archives.

The preheader is the preview text that many email clients display next to the subject. You can use:

```text
Verify email access to continue your password reset request.
```

Do not let the preview inadvertently pull a token-bearing URL from the top of the body. However, a hidden preheader does not guarantee every email client will display the same snippet. The entire email still needs to minimize unnecessary personal data.

### 2.2. Choosing wording by level of certainty

You can write "We received a password reset request". You should not write "You just requested" by default because someone else may have initiated it.

Also avoid writing "Click the link to sign in now" if the link only opens a verification flow. A label such as "Continue password reset" indicates a more accurate destination. For lost MFA or passkeys, the label can be "Continue recovery verification".

## 3. Selecting templates by server-side purpose and state

Do not use a single template and inject an arbitrary purpose string sent by the client. The server should map a set of valid business values to approved templates:

| Event or purpose | Main message | Appropriate action |
| --- | --- | --- |
| Password reset request | A request was made and verification is needed to continue. | Open the password reset flow. |
| Start recovery for lost MFA | Policy-required verification steps must be completed. | Continue the flow, without promising MFA removal yet. |
| Recovery for lost passkey or device | A request was made to recover an access method. | Verify and perform the permitted step, without auto-enrolling a new factor. |
| Case pending review | The case has been received or is pending. | View public instructions or permission-controlled status. |
| Credential change completed | A specific change has completed. | Instructions to check security if the activity is not recognized. |

Emails carrying recovery proof and post-change notification emails can share the same delivery system, but they need separate templates. Completion notifications generally do not need to contain a new recovery token.

Email wording does not determine identity assurance level. Even if the template states the right purpose, the token-receiving endpoint must still check the account, tenant, purpose, expiration, and state. Do not rely on the template name or a field in the URL to replace those checks.

## 4. Data contract for the renderer

An illustrative model can be organized as follows:

```text
RecoveryEmailModel
  templateId
  templateVersion
  locale
  serviceName
  purpose
  recipientAddress
  actionUrl
  expiresAt
  expiresAtText
  officialRecoveryUrl
  supportUrl
  correlationId
```

Each field must have a clear source and usage rules:

| Field | Appropriate source | Constraints |
| --- | --- | --- |
| `templateId`, `templateVersion` | Server-controlled business mapping. | Do not use a template path supplied by the requester. |
| `locale` | Saved preference or selection from a supported list. | Do not concatenate locale directly into an arbitrary file path. |
| `serviceName` | Verified brand or tenant configuration. | Restrict length, control characters, and escape when rendering. |
| `purpose` | The created recovery workflow. | Only use valid values; do not insert free-form descriptions into security content. |
| `recipientAddress` | Valid recovery channel bound to the account. | Do not use an arbitrary `sendTo` to divert proof to another address. |
| `actionUrl` | Link issuer with a trusted origin and route. | HTTPS, allowed destination, matching token, and matching workflow. |
| `expiresAt` | Token expiration in the server-side record. | Do not recalculate from render time or email open time. |
| `expiresAtText` | Formatted from `expiresAt` with a defined locale and time zone. | State the time zone clearly; do not take a raw string from the request. |
| `officialRecoveryUrl`, `supportUrl` | Verified public URL configuration. | Must not contain tokens or arbitrary redirects. |
| `correlationId` | Operational identifier with no recovery privileges. | Do not use in place of a token; avoid putting unnecessary internal details in the email. |

Just because data resides in a database does not automatically make it trusted in every context. A tenant name or display name might be entered by an administrator. They still need to be constrained and escaped when used in body content or headers.

### 4.1. Minimal data is usually better than excessive personalization

Templates can start with "Hello," instead of the account name. This reduces reliance on profile data and reduces the chance of unintended content injection.

If the product needs to display request time, approximate location, or device, only use processed signals that meaningfully support decision-making. Do not treat User-Agent or IP geolocation as identity proof. Do not include raw User-Agent strings, overly precise locations, or unnecessary identifiers in the email.

The recipient address, CC/BCC lists, and Reply-To address must be built using a structured mail API. Do not concatenate header strings with unvalidated input; in particular, reject CR/LF characters in fields where the contract does not allow line breaks.

## 5. Vietnamese plain text template

The following example is for a password reset request. The placeholders are illustrative symbols for a template engine, not required syntax for a specific library.

```text
Subject: Password reset instructions for {{serviceName}}

Hello,

We received a password reset request for your account at
{{serviceName}}.

Use the link below to verify email access and continue
the password reset steps:

{{actionUrl}}

This link can only be used once and expires at {{expiresAtText}}.
If the link has expired, open the official recovery page directly to start
a new request:
{{officialRecoveryUrl}}

If you did not request a password reset, you can ignore this email.
If you receive multiple unusual requests, visit the service directly to check
account security or view the guide at:
{{supportUrl}}

Do not share this link. Support staff will never ask you to send
your password, verification code, or the full recovery link by email.

The {{serviceName}} Team
```

The statement "can only be used once" is only accurate when the server genuinely performs atomic proof consumption. If the design exchanges the link for a time-limited recovery grant, single-use here means exchanging the token for the grant; subsequent steps may require multiple requests within that grant's scope.

Do not use wording like "Ignoring this email will cancel all recovery sessions" unless the system has a corresponding mechanism. Inaction does not equate to recording a rejection, revoking a token, or performing a security check.

The expiration time should be in a clear format, such as `14:30 on 23/11/2026 (UTC+07:00)` in illustrative data. A string like "in 15 minutes" easily becomes inaccurate when emails are queued or delayed. If using relative duration, clearly state that it is counted from the time of issuance and ensure it remains consistent with the actual expiration.

## 6. Corresponding HTML template

HTML should have minimal components, readable text, one primary action, and one public support path. There is no need for JavaScript, forms, external images, external fonts, or promotional content in recovery emails.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Password reset instructions</title>
</head>
<body style="margin:0; padding:0; background:#f3f4f6; color:#111827;">
  <div aria-hidden="true"
       style="display:none; max-height:0; overflow:hidden;">
    Verify email access to continue your password reset request.
  </div>
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0">
    <tr>
      <td align="center" style="padding:24px 16px;">
        <table role="presentation" cellpadding="0" cellspacing="0"
               style="width:100%; max-width:600px; background:#ffffff;">
          <tr>
            <td style="padding:28px; font-family:Arial,sans-serif;
                       font-size:16px; line-height:1.6;">
              <p style="margin:0 0 16px; font-weight:bold;">
                {{serviceName}}
              </p>
              <h1 style="margin:0 0 20px; font-size:24px; line-height:1.3;">
                Continue password reset
              </h1>
              <p>Hello,</p>
              <p>
                We received a password reset request
                for your account at {{serviceName}}.
              </p>
              <p>
                Use the link below to verify email access
                and continue the password reset steps.
              </p>
              <p style="margin:24px 0;">
                <a href="{{actionUrl}}"
                   style="display:inline-block; padding:12px 20px;
                          background:#1e40af; color:#ffffff;
                          text-decoration:none; border-radius:6px;">
                  Continue password reset
                </a>
              </p>
              <p>
                This link can only be used once and expires at
                <strong>{{expiresAtText}}</strong>.
              </p>
              <p>If the button does not work, copy the full link below:</p>
              <p style="word-break:break-all;">
                <a href="{{actionUrl}}" style="color:#1e40af;">
                  {{actionUrl}}
                </a>
              </p>
              <p>
                If the link has expired, open the
                <a href="{{officialRecoveryUrl}}" style="color:#1e40af;">
                  official recovery page
                </a>
                directly to start a new request.
              </p>
              <p>
                If you did not request a password reset, you can ignore
                this email. If you receive multiple unusual requests, visit
                the service directly to check account security or view the
                <a href="{{supportUrl}}" style="color:#1e40af;">
                  security support guide
                </a>.
              </p>
              <p>
                Do not share this link. Support staff will never ask
                you to send your password, verification code, or the full
                recovery link by email.
              </p>
              <p style="margin:24px 0 0;">The {{serviceName}} Team</p>
            </td>
          </tr>
        </table>
      </td>
    </tr>
  </table>
</body>
</html>
```

The button is a standard anchor tag so it still works when an email client does not support certain CSS. The button text clearly states the action; users do not need to rely on color alone to distinguish it. Tables with `role="presentation"` are for layout and do not present tabular data to assistive technologies.

No logo loaded from an external server is needed to know what to do. If a logo is used, the content and button must remain readable when images are blocked; images must have appropriate alt text and must not be used as tracking pixels.

The HTML and plain text versions must use the same token, same purpose, same expiration, and same support destination. They are two representations of one email, not two separate recovery requests.

## 7. Escaping data and validating URLs before rendering

### 7.1. Escaping does not replace semantic validation

`actionUrl` must be built from a trusted origin and route. After checking URL semantics and structure, the renderer must also escape it when placing it into HTML attributes.

If you only HTML-escape a `javascript:...` URL or a link to a disallowed domain, the attribute may be syntactically valid yet still unsafe. Conversely, a URL with the right destination can still break HTML structure if data is inserted in the wrong context.

| Context | Required handling |
| --- | --- |
| Link query values | URI-component encode when issuing the link. |
| `href` attribute | Validated URL, then HTML-attribute escape. |
| HTML text | HTML-escape dynamic data. |
| Plain text body | Do not use HTML entities; control control characters and layout. |
| Subject, From, Reply-To | Use a MIME/header API, validate data, and disallow CR/LF injection. |

In HTML, the query separator `&` is represented as `&amp;` when inside attribute markup. In plain text, the URL still uses `&`. Do not reuse an HTML-escaped string as the raw URL or plain text body.

Do not enable raw HTML rendering for usernames, tenant names, or sender-supplied messages. Security email templates should not accept an uncontrolled `customHtml` field. Translations also need to go through a content review process, especially where links and markup appear.

### 7.2. Missing model data must halt before sending

If a token is missing, the URL destination is wrong, the purpose does not match the template, or the expiration is invalid, do not send an "approximate" email. Halt the send job and log an operational error with sensitive data masked.

A button with `href=""`, an unreplaced placeholder, or a link to the home page can cause users to retry repeatedly, increasing load and increasing the risk that they trust a spoofed email that arrives later.

Do not include the entire model in error messages. Many automatic object-logging mechanisms can print both `actionUrl` and `recipientAddress`. Only log the failing field name, template ID, version, and a correlation ID that holds no recovery privileges.

## 8. Language, time, and accessibility

### 8.1. Controlled locale selection

Locale can come from account preferences or a valid selection in the request, depending on policy. Do not let locale determine the origin, tenant, or recovery purpose. If no matching translation exists, use an approved fallback for the same purpose.

Do not fall back from a lost-MFA email to a "sign in with link" template just because that template happens to exist. A missing translation must be treated as a content or configuration issue, without changing security semantics.

Action names, expiration times, and instructions for when a request was not made must stay consistent across languages. Avoid translating by concatenating sentence fragments if doing so causes confusion about the actor or expiration time.

### 8.2. Expiration must be based on the same point in time

Store the canonical timestamp in business data, then format it into a display string with an explicit time zone. Do not rely on a worker's default time zone because workers may run in different regions.

If an email sits in the queue long enough for the token to expire, the worker must not extend the token or rewrite the timeline to make the email look fresh. It must apply a policy to skip, cancel, or require re-issuing proof through a controlled operation.

An email sent successfully at the last minute can still arrive after expiration. Instructions to start a new request via the official page help users handle that situation without sending tokens to support.

### 8.3. Designing for restricted HTML or CSS

Emails need to be readable on small screens, when images are blocked, and when part of the CSS is not applied. Use real text, reasonable font sizes, and links with descriptive labels. The plain text version is a supplementary access path, not a single line saying "please open the HTML version".

Dark mode, email client color rewriting, and link-protection mechanisms can make content render differently. Test across product-supported clients before release; syntactically valid HTML does not guarantee consistent appearance everywhere.

## 9. Mail sending and operations must not alter template semantics

### 9.1. One message, two MIME representations

The email can use the structure:

```text
multipart/alternative
  text/plain; charset=UTF-8
  text/html; charset=UTF-8
```

Use an email sending library to handle MIME, Unicode encoding, addresses, and headers. Do not manually assemble raw data into an entire message via string concatenation.

The From identity should be stable and come from a domain controlled by the service. Reply-To should accurately reflect operational support practices; do not use an address entered by the initiator. You can clearly state that the mailbox does not accept replies if that is actually the case, and provide the official support channel.

Sending-domain authentication mechanisms such as SPF, DKIM, and DMARC help prevent spoofing and support mail delivery according to email system configuration. They do not prove the recipient requested recovery, nor can they fix an `actionUrl` built with the wrong domain in the template.

### 9.2. Do not measure success by email opens

Open-tracking pixels and click-tracking systems can leak additional data or route tokens through intermediaries. Avoid them in emails containing recovery proof, and also check provider default settings.

States to keep separate:

| Signal | What can be concluded | What cannot be concluded yet |
| --- | --- | --- |
| Provider accepted send | The job was accepted by the provider. | The email reached the inbox or the user read it. |
| Delivery event received | There is a delivery signal per provider semantics. | The recipient verified their identity. |
| GET on the link | An agent opened the URL. | The account owner clicked; a scanner could also have opened it. |
| Token exchanged for valid grant | Proof was accepted by the system under that step's policy. | All recovery steps are complete. |
| Recovery state transitions to complete | Final business conditions have been met. | All old sessions have been revoked if session policy has not been executed. |

Email templates should not contain GET links that modify credentials immediately upon opening. A landing page can require an active confirmation step and protect state-changing requests; the button text needs to accurately describe that experience.

### 9.3. Retries and template versions

A send command can be tied to `eventId`, `templateId`, `templateVersion`, locale, resolved recipient, and issued proof. Retrying the same event preserves the token and semantics; do not auto-generate new proof on every re-render.

To prevent a retry from using incompatible new content, you can pin the template version to the event or store an encrypted rendered output with appropriate access controls and retention. Both approaches must balance content reproducibility against the risk of storing copies of the token.

Sending once in business logic does not guarantee the provider will only deliver one email if a timeout occurs between the two systems. Deduplication by event ID and provider capabilities must be designed separately. Templates cannot solve this gap, but must avoid promising that the user will receive exactly one email in every situation.

If a bounce occurs or an address is suppressed, do not automatically divert the token-bearing message to a new address supplied by the requester. Changing a recovery channel is a security decision requiring its own verification workflow.

## 10. Content mistakes that increase risk

| Mistake in template or renderer | Consequence | Appropriate handling |
| --- | --- | --- |
| Using subject "Account about to be deleted, click now" for normal recovery requests | Creates pressure and trains users to follow threatening emails. | Event-accurate subject and calm, specific instructions. |
| Placing token or verification code in preheader | Leaks secrets through previews and notifications. | Only describe the purpose in the preview text. |
| Button label displays official domain while href goes elsewhere | Makes it hard for users to recognize the real destination. | Use URLs from trusted configuration and inspect rendered output. |
| Asking users to send passwords or forward the entire email to support | Turns support into a concentration point for secrets. | Direct support inquiries through a correlation ID with no recovery privileges. |
| Using requester-supplied name or description as raw HTML | Can inject spoofed links or content into the email. | Constrain data and escape by context. |
| Saying "MFA has been removed" when review has only just started | Misleads about account state and permissions. | Select templates based on recorded state transitions. |
| Generating a new expiration on send retry | Content and token become inconsistent. | Reformat from the exact stored `expiresAt`. |
| Enabling click tracking on token-bearing links | Secrets pass through tracking services and their logs. | Disable tracking for security emails and inspect actual send flows. |
| Logging the full model on render error | Leaks links and recipients in operational logs. | Only log bounded diagnostic data and mask secrets. |

Do not add a "Not me" link capable of locking the account or terminating all sessions via GET alone. If the product needs a reporting or rejection mechanism, that action requires its own authorization, confirmation, and impact design; a single button in a template is not enough to make that decision safe.

## 11. End-to-end illustrative scenario

Suppose a user who lost their password submits a request at 14:00. The server creates a token expiring at 14:15, records the send event, and selects the approved version of template `recovery.password.start`.

1. The renderer receives the recipient from the account's recovery channel, not from a `sendTo` field in the request.
2. `actionUrl` is generated from the configured recovery origin; both email versions use that same URL.
3. `expiresAtText` displays the exact time 14:15 in the chosen time zone, not 15 minutes after the worker runs.
4. The template describes the password reset request and email verification; it does not claim the password has changed.
5. The worker sends at 14:02, and a provider scanner performs a GET on the link before the user; scanning must not consume the token.
6. The user opens the email at 14:05 and completes confirmation steps per policy; the server determines permissions based on the token and workflow.
7. After a successful password change, the system may send a separate completion notification and execute session policy. Do not reuse the initiation email as proof that those steps occurred.

If the worker only starts at 14:20, the template must not be changed to "expires at 14:35". The system handles expired proof per operational policy; rendering has no authority to extend validity.

If the recipient did not initiate the request, the instruction to ignore it does not cause the system to treat them as having confirmed a rejection. The token will expire or be revoked according to the mechanism actually designed, and unusual requests still need server-side anti-abuse controls.

## 12. Items to verify before releasing a template

The following scenarios help evaluate templates in an executable system:

- Render every supported purpose and locale; cross-check subject, button label, state, and expiration in both HTML and plain text.
- Test brand names containing HTML characters, long strings, and control characters; ensure they do not create unintended markup or headers.
- Test URLs with wrong schemes, wrong domains, missing tokens, and unreplaced placeholders; the send job must be blocked before calling the provider.
- Test near-expiration times, slow queues, and retries; the message must not automatically reissue or extend proof.
- Open the email with images blocked, on small screens, with screen readers, and across product-supported clients.
- Inspect the message after provider processing to detect tracking, URL rewriting, or auto-inserted footers that alter the secret flow.
- Search for dummy test tokens in logs, APM, analytics events, and diagnostic dumps; do not use real user tokens for this check.
- Simulate scanner GET requests and confirm the email does not trigger sensitive operations from a single link open.
- Cross-check recovery completion events with notification delivery and session handling; do not use email delivery status as proof of completion.

The items above are verification requirements for implementation, not test results already executed for a specific system. A good recovery email template preserves workflow semantics, guides the user clearly, and carries the minimum sensitive data required to complete the permitted recovery step.