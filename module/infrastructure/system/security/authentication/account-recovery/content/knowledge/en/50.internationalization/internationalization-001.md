# Localized recovery emails: localizing account recovery emails

Account recovery emails must help recipients understand why they received the message, what action is being requested, and when the link is no longer usable. If users do not understand the language of the email, they may ignore a valid request, click the wrong link, or share a secret code with someone claiming to be support staff.

In SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY, **localized recovery emails** are recovery emails tailored to the language and formatting conventions appropriate for the recipient. Their content may relate to password resets, MFA recovery, or starting an authorized workflow when a passkey or authentication device is lost.

Localization must clarify instructions while preserving the security policy. A Vietnamese email and an English email for the same event type must describe the same action, the same validity limits, and the same handling steps when the recipient did not request recovery.

## 1. What parts make up a localized email?

Localization is more than translating the subject line. Recipients may read the message in an email list, mobile notifications, an HTML version, a plain-text version, or a screen reader.

| Component | What must be conveyed |
| --- | --- |
| Sender name and subject | Identifies the service, accurately describes the event, contains no secrets |
| Preview text | Appropriate summary without exposing tokens or unnecessary account data |
| Main body | Why the message was received and what action is being requested |
| Button or link | Clear action label pointing to a system-controlled address |
| Expiration | Accurately explains usage limits and avoids time zone ambiguity |
| Unrequested action guidance | Do not use the link; access the application through familiar channels for help |
| Support information | Officially configured channel; never asks for passwords or codes |
| Plain-text version | Contains the same instructions and recovery destination as the HTML version |

A "Confirm email address" email, a "Reset password" email, and a "Recover authentication method" email should not share identical wording just because each has a single button. They represent different actions and different risks.

In particular, do not phrase a link that begins verification as "Click to unlock your entire account" if the system still requires additional evidence.

## 2. Selecting the language from controlled sources

### 2.1. Distinguish account owner preference from requester hint

A recovery request is usually submitted before the requester signs in. Therefore, the language in the request may not be the language in which the account owner wants to receive emails.

For example, an account stores Vietnamese as its language, but someone else submits a request in English. If the system immediately writes English to the profile, an unverified request has modified the account owner's preference.

A policy like the following can be applied:

1. Prioritize the saved and confirmed notification language in the profile.
2. If unavailable, use the current flow's hint when permitted by the product.
3. If the hint is invalid or unsupported, use the service's default language.
4. Do not persist language changes to the profile solely from an unverified recovery operation.

This is an example policy. A product may allow users to actively choose the email language within the flow, but that choice must be restricted to presentation purposes. It does not grant permission to change the recipient address, verification methods, or risk policy.

Do not definitively infer language from IP address, username, nationality, or email domain suffix. These signals are insufficient to determine which language the recipient can read.

### 2.2. List of supported languages

The application should map input to a finite list, for example:

```json
{
  "supportedLocales": ["vi", "en", "en-GB", "zh-Hans", "zh-Hant"],
  "defaultLocale": "en",
  "fallbacks": {
    "vi-VN": "vi",
    "en-AU": "en-GB"
  }
}
```

This configuration only illustrates a single product's decision; it is not a universal fallback table for all systems. In particular, do not automatically merge different scripts simply because they share the same language subtag.

Use consistent language codes to select catalogs and set HTML attributes. [W3C guidance on HTML language declarations](https://www.w3.org/International/questions/qa-html-language-declarations.en) explains how to use the `lang` attribute while distinguishing language from text direction.

Do not directly concatenate a locale value from a request into file paths, template names, or class names. It must be looked up through a controlled mapping; a string like `../../template` must never become a template loading path.

## 3. Fallbacks must keep the email complete

An email that is half Vietnamese and half English can make it difficult for users to recognize the critical action. Even more dangerous is per-string fallback causing the subject to say "password reset" while the body gives MFA recovery instructions.

For recovery emails, the following bundle can be treated as a single versioned unit:

```text
eventType
templateVersion
locale
subject
preview
plainText
html
requiredVariables
```

If a translation lacks a required component, select a complete fallback bundle for the same event type and security semantics. Do not send unsubstituted placeholders, empty content, or outdated translations that no longer match the actual action.

For example:

| Condition | Decision |
| --- | --- |
| Complete Vietnamese bundle exists | Send the entire email in Vietnamese |
| Only the Vietnamese preview text is missing | Use a complete fallback bundle according to the chosen policy |
| Vietnamese content for MFA recovery is missing | Do not mistakenly substitute the Vietnamese password reset template |
| No bundle is compatible with the event | Do not send a semantically wrong email; handle the operational error and keep the public response appropriate |
| Input locale name is unsupported | Select fallback before rendering |

The default language is also part of the experience that must be designed. If an email uses a fallback language, a language selector can be provided on the recovery page without requiring the user to sign in first.

Changing the display language on the page must not grant new permissions, extend the expiration time, or automatically make an old token valid again.

## 4. Separating translated content from security data

### 4.1. Values that must not be translated

The following components must preserve their technical values:

- Tokens, one-time codes, and transaction identifiers.
- Recipient email address determined according to account policy.
- Server-configured recovery destination.
- Expiration timestamp and token status.
- Action type authorized by the token.

A sentence like "This link can be used once" may be translated, but never convert a token into localized digits, change character casing, add spaces, or apply arbitrary Unicode normalization.

If a code contains visually confusing characters, code design should be addressed in the issuance mechanism. Translations must not alter characters to make a code "easier to read".

### 4.2. A shared context across formats

The application can build an immutable context for each send:

```text
RecoveryMailContext
  eventType
  templateVersion
  locale
  registeredRecipient
  recoveryUrl
  issuedAt
  expiresAt
  expiryDescription
  officialSupportUrl
```

Both the HTML version and the plain-text version use this same context. Do not generate separate new tokens per format, calculate expiration using two different formulas, or let translators modify the host.

According to the [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html), recovery links should use HTTPS and be constructed from a trusted domain, avoiding reliance on unverified Host headers. Tokens need sufficient randomness, limited lifetime, and invalidation after use. Localization preserves all of these properties.

An illustrative URL might look like:

```text
https://accounts.example.com/recovery/continue?token=<opaque-token>&lang=vi
```

This is an illustrative structure, not a real-world link. If `lang` is editable, the server uses it only as a validated display hint. Token permissions remain independently determined.

Do not allow translation catalogs to contain arbitrary destination domains. A translation with accurate wording can still lead users to a token-stealing page if the link address is altered.

### 4.3. Context-appropriate escaping

Translated messages and dynamic data should not be concatenated into arbitrary HTML.

- Data inserted into HTML body content must be escaped as text.
- HTML attribute values must be handled according to attribute context.
- URL parameters must be constructed using a URL builder, and only then should the complete URL be placed into the template.
- Email headers must pass through an email library that handles headers properly; do not concatenate untrusted values containing line breaks.

HTML escaping does not verify whether a URL belongs to an allowed domain. Destination validation and escaping are two separate steps.

## 5. Writing consistent wording across languages

### 5.1. Translate complete messages

Avoid concatenating fragments such as:

```text
"Link" + "will expire in" + minutes + "minutes"
```

Word order, pluralization, and unit placement can differ across languages. Catalogs should contain complete messages with clearly named variables.

Illustrative example:

```json
{
  "vi": {
    "subject": "Đặt lại mật khẩu cho tài khoản của bạn",
    "intro": "Chúng tôi đã nhận được yêu cầu đặt lại mật khẩu.",
    "action": "Tiếp tục đặt lại mật khẩu",
    "expiry": "Liên kết chỉ dùng một lần và hết hiệu lực vào {expiresAt}.",
    "unexpected": "Nếu bạn không gửi yêu cầu này, đừng sử dụng liên kết."
  },
  "en": {
    "subject": "Reset your account password",
    "intro": "We received a request to reset your password.",
    "action": "Continue password reset",
    "expiry": "This link can be used once and expires at {expiresAt}.",
    "unexpected": "If you did not request this, do not use the link."
  }
}
```

This catalog only represents wording. It is not a template engine and does not automatically guarantee safe variable substitution, escaping, or URL construction.

In MFA recovery emails, both the event type and the corresponding message must be updated. Do not simply replace the word "password" in a sentence and treat it as an equivalent workflow.

### 5.2. Expiration and time zones

Language does not determine time zone. A Vietnamese reader may be in another country; a locale such as `en` also does not indicate where they live.

If displaying an absolute timestamp:

- Take the value from `expiresAt` enforced by the server.
- Select the time zone from a product-approved source, or display UTC explicitly.
- Write dates and time zone labels clearly enough to understand.
- Avoid numeric-only date formats that can be read in two different orders.

For example, "Expires at 09:30 on November 24, 2026 (UTC)" is clearer than "Expires 11/24 at 9:30".

If using a relative phrase such as "in about 15 minutes", specify whether that duration is measured from issuance time or email rendering time. Time spent in email queues and transit can make this statement inaccurate by the time the recipient opens the message.

One option is to state the expiration timestamp with its time zone. Regardless of how it is displayed, the server still decides whether the token is valid at the moment of use. Do not automatically extend the lifetime due to email delivery delays.

### 5.3. When the recipient did not make the request

Guidance should be short, calm, and actionable:

> If you did not submit this request, do not use the link. You can open the application in your usual way to review account activity and security guidance.

Do not claim that every unexpected request means the account has been compromised. Also do not promise that "simply ignoring it is guaranteed to be safe" for every recovery type.

If the workflow includes a pending state for changing an authentication method, the email must accurately describe that state and the response mechanism provided by the product. Translations must not invent a "cancel" button that the system does not yet support.

## 6. HTML and plain text must be equivalent

A visually appealing HTML email does not guarantee the user will be able to read it. Email clients may block images, alter layouts, or render text only.

`multipart/alternative` can be used with a plain-text part and an HTML part containing the same essential information. [RFC 2046, Section 5.1.4](https://www.rfc-editor.org/rfc/rfc2046.html#section-5.1.4) describes these parts as alternative representations of the same data; typically the simpler format comes first and the richer format follows.

Let the email library generate MIME structure, UTF-8 charset, boundaries, and appropriate header encoding. Do not manually assemble full messages from raw string lines taken from requests.

### Plain-text template

```text
Reset your password

We received a request to reset your account password.

To continue, open this link:
{recoveryUrl}

This link can be used once.
Expires: {expiresAtDisplay}

If you did not submit this request, do not use the link.
Open the application in your usual way to review security guidance.

We will never ask you to send your password or verification codes by email.
```

### Corresponding HTML template

```html
<!doctype html>
<html lang="en" dir="ltr">
<head>
  <meta charset="utf-8">
  <title>Reset your password</title>
</head>
<body>
  <h1>Reset your password</h1>
  <p>
    We received a request to reset your account password.
  </p>
  <p>
    <a href="{{ recoveryUrl }}">
      Continue password reset
    </a>
  </p>
  <p>This link can be used once.</p>
  <p>Expires: {{ expiresAtDisplay }}</p>
  <p>
    If you did not submit this request, do not use the link.
    Open the application in your usual way to review security guidance.
  </p>
  <p>
    We will never ask you to send your password
    or verification codes by email.
  </p>
</body>
</html>
```

The `{{ ... }}` markers only illustrate variable substitution sites; real templates require an engine with context-aware escaping. Never send raw placeholder markers to recipients.

The HTML button and the URL in the plain-text version must point to the exact same transaction. Never let the plain-text version point to a generic sign-in page while the HTML version contains the specific recovery path.

A token may need to appear in the link sent to the recipient by system design. However, do not place it in the subject, preview text, image filenames, or tracking parameters. URLs containing tokens should also not be logged in raw form.

## 7. Text direction, readability, and service recognition

For right-to-left languages, appropriate text direction must be specified rather than just replacing wording. `lang` describes language; `dir` describes writing direction.

Within a right-to-left content block, one-time codes, URLs, or domain names still need to be presented so they are not visually reversed. Technical content can be placed inside elements with appropriate directionality, without altering the underlying value.

Email clients vary in their HTML and CSS support. Therefore, critical information must retain its meaning when layouts simplify:

- Use real text for instructions and action labels.
- Do not put all instructions inside images.
- Keep paragraphs short and link labels descriptive.
- Do not rely on color alone to distinguish expired from valid links.
- Avoid internal abbreviations that recipients will not understand.
- Keep brand names and sender addresses consistent with official configuration.

Do not instruct users to trust a message merely because it displays a logo or is written in the right language. Those characteristics can also be spoofed. Guidance should help them recognize the specific action and know how to access the service independently when in doubt.

If personalizing with a display name, treat the name as untrusted data and insert it only in an appropriate text context. A neutral greeting is usually sufficient for recovery emails and reduces account information exposed on lock screens.

## 8. Server-side email generation flow

The following pseudocode illustrates the separation of responsibilities. It is not a complete implementation of token issuance or email delivery.

```text
handleRecoveryRequest(input):
    applyAbuseControls(input)

    account = findEligibleAccountInternally(input.identifier)
    publicResult = genericAcceptedResult()

    if account is not eligible:
        completeWithoutPublicAccountDisclosure()
        return publicResult

    locale = resolveSupportedLocale(
        savedPreference = account.notificationLocale,
        requestHint = input.locale,
        policy = recoveryLocalePolicy
    )

    bundle = selectCompleteBundle(
        eventType = input.allowedRecoveryEvent,
        locale = locale,
        version = configuredTemplateVersion
    )

    tokenRecord = issueRecoveryToken(
        account = account,
        purpose = input.allowedRecoveryEvent,
        policy = serverRecoveryPolicy
    )

    context = buildImmutableMailContext(
        recipient = account.registeredRecoveryAddress,
        tokenRecord = tokenRecord,
        bundle = bundle,
        trustedOrigin = configuredRecoveryOrigin
    )

    plainText = renderPlainText(bundle, context)
    html = renderHtmlWithEscaping(bundle, context)

    enqueueRecoveryMail(
        recipient = context.recipient,
        subject = bundle.subject,
        plainText = plainText,
        html = html,
        expiresAt = tokenRecord.expiresAt
    )

    return publicResult
```

Here, `allowedRecoveryEvent` is a server-authorized value, not an arbitrary string from the request. Similarly, the recipient address is taken from account policy, not from an unverified "send to another email" field.

The non-existent account branch must not become a fast response that is easily distinguishable from the existing-account branch. This pseudocode does not implement timing equalization, queuing, abuse prevention, or error handling; applications need dedicated mechanisms for those parts.

In queued designs, persist the template version and locale of the send so retries do not silently switch to a different message type. Token expiration must not reset each time an email worker retries delivery.

There is no need to log raw tokens in observability events. Internal transaction IDs, event types, actual locale, template version, and delivery outcome can be recorded instead. If a queue must carry token-bearing payloads, protect access controls, retention periods, and data masking appropriate to that sensitivity.

## 9. Common pitfalls

| Pitfall | Consequence | Design decision |
| --- | --- | --- |
| Taking locale from request and immediately saving to profile | Unverified request alters account preference | Use only as a presentation hint per policy |
| Per-sentence fallback | Mixed languages or wrong action type | Select a complete, event-compatible bundle |
| Translating codes or tokens | Codes no longer match server values | Translate only explanatory text |
| Building domain from Host header or translated strings | Links can be redirected to another domain | Use server-side trusted origin |
| HTML and plain text show different expirations | Recipient receives conflicting instructions | Share a single context and expiration timestamp |
| Resending email arbitrarily issues new tokens | Multiple tokens or out-of-policy lifetimes | Separate delivery retries from new recovery requests |
| Action button inside an image only | Action lost when images are blocked | Include text-based links |
| Attaching tracking to every link | Tokens pass through extra intermediaries | Restrict tracking and rewriting on sensitive links |

Email security scanners may open links before the user does. Loading a link via GET should not automatically complete a password change or authentication method modification. The destination page must perform the action according to transaction design and the system's verification conditions.

## 10. Applied scenario

An account that selected Vietnamese receives a password reset request from a browser set to English. Under the policy prioritizing saved preferences, the system sends the Vietnamese email bundle to the registered recovery address.

The email clearly states this is a password reset request, includes a single link for the transaction, and shows an expiration timestamp with a time zone label. If the Vietnamese translation for the new version is incomplete, the system uses a fallback bundle for the exact same event instead of mixing strings.

The recipient can change the language on the recovery page if needed. That change affects only the interface; the token retains the same purpose, account, expiration, and usage conditions.

If the recipient did not submit the request, the email does not pressure them to share secrets with staff. It instructs them not to use the link and to access the application through familiar channels for help.

Well-localized recovery emails help users understand the exact action taking place, while verification data and transaction permissions remain consistently controlled by the server.
