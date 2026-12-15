# Localized recovery errors

## 1. What is account recovery error localization?

Localized recovery errors are error messages in a recovery flow presented in a language the user understands, while the verification result and security policy remain unchanged. Translating a phrase like "Invalid code" is the visible part; what is harder is ensuring every translation guides the user toward the right action, avoids disclosing identity, and does not mislead the user into thinking the account has already been recovered.

A recovery flow may involve passwords, MFA, passkeys, or lost devices. Users need to distinguish input errors, rejected evidence, cooldown periods, and temporary outages. At the same time, the system must not disclose full internal reasons to an unverified requester.

Therefore, three layers must be separated:

| Layer | Example | Language-dependent? |
| --- | --- | --- |
| Internal reason | Token already used, challenge does not exist, policy denied | No |
| Public result code | `RECOVERY_PROOF_REJECTED` | No |
| Display message | "Unable to verify this code. Please check the code or request a new one." | Yes |

A single public code can represent multiple internal reasons. The UI branches on the stable code, not by comparing Vietnamese or English sentences to decide the next step.

## 2. Determine what information may be disclosed before translating

At the start of recovery, a message like "Email not found" tells an outsider whether an identifier belongs to the system. Translating that exact sentence into multiple languages still preserves the vulnerability.

The [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html) recommends consistent responses for existing and non-existing accounts, as well as paying attention to response timing to mitigate account enumeration. This principle must be preserved across every supported language.

A neutral response can be used:

> If the information matches an account, recovery instructions will be sent through a registered channel.

This confirms request processing, not account existence or guaranteed email delivery. Every localized version must preserve the corresponding conditional phrasing; do not shorten it to "We sent a recovery email".

In the design, define disclosure boundaries by stage:

- Before verification: do not disclose account existence, MFA lists, phone numbers, or stored recovery emails.
- When the user submits evidence: disclose only details appropriate to the permissions of the current recovery context.
- After eligible verification: provide more specific guidance on permitted changes and actual outcomes.

Do not infer from the presence of a `challengeId` that verification has succeeded. An initial challenge may be issued for every request to maintain neutral behavior.

## 3. Public error code contract

The error catalog should describe both meaning and permitted actions. The following names are design examples for the module, not mandatory standards.

| Public code | When used | Suggested English message | Action |
| --- | --- | --- | --- |
| `RECOVERY_INPUT_INVALID` | Submitted data format is invalid | "Check the format of the information entered." | Correct input field |
| `RECOVERY_PROOF_REJECTED` | Evidence not accepted at the current step | "Unable to verify this code. Please check the code or request a new one." | Correct code or choose an allowed continuation path |
| `RECOVERY_REQUEST_RETRY_LATER` | Request is rate-limited under a disclosable policy | "Unable to continue right now. Please try again later." | Wait or use appropriate help |
| `RECOVERY_TEMPORARILY_UNAVAILABLE` | Temporary processing failure | "Temporarily unable to process the request. Please try again." | Retry in a controlled manner |
| `RECOVERY_CONTEXT_UNUSABLE` | Recovery context is no longer usable | "The recovery session is no longer valid. Please start over." | Start a new flow |

Formatting errors can be specific when they only reflect data the user just entered, such as "Enter all 6 digits". Never forward raw messages from databases, SMS providers, or token verifiers to the UI.

Expiration details can be helpful in a context already eligible for disclosure. If distinguishing between "wrong code", "already used code", and "valid but expired code" creates an unauthorized signal, map them to the same public code. Translations must not re-split cases that the security layer intentionally grouped together.

Do not control only the displayed sentence: `code`, HTTP status, JSON structure, headers, and hidden data can also leak differences. For example, two accounts receiving the same localized sentence while one has `ACCOUNT_NOT_FOUND` in the JSON can still be distinguished.

## 4. Choosing a language without depending on account existence

A language selection policy may prioritize:

1. The language the user just actively selected in the UI.
2. The saved UI preference for the browser or recovery context.
3. The browser-suggested language, matched against the supported list.
4. The product's default language.

This is an illustrative design order; apply it consistently across web, mobile app, and error pages. Do not require sign-in before allowing a language change when the user is locked out.

[W3C Internationalization on Accept-Language](https://www.w3.org/International/questions/qa-accept-lang-locales) notes that this header is a language preference hint and is not sufficient to infer full locale; users need a way to change the selection. Do not use it to guess time zone, nationality, or recovery permissions.

Before verification, avoid automatically switching languages based on a profile looked up from the entered email. If a real account receives Vietnamese while a non-existent account receives English, language selection itself becomes an enumeration signal.

Example of controlled fallback:

```text
Language requested: vi-VN
Supported list: vi, en
Selected result: vi

Language requested: an unsupported tag
Selected result: en, per product default
```

Match the locale against the supported list using a proper parser. Never concatenate user-submitted values directly into translation file paths or template names. Changing the language changes presentation only: it must not reissue tokens, reset attempt counters, or create a higher-privilege session.

## 5. Catalog design and API responses

Catalogs should contain complete, meaningful sentences. Avoid concatenating fragments such as "Try again in" + number + "minutes" because word order and plural forms vary across languages.

Example of two translations for the same public code:

```json
{
  "vi": {
    "RECOVERY_PROOF_REJECTED":
      "Không thể xác minh mã này. Hãy kiểm tra mã hoặc yêu cầu mã mới.",
    "RECOVERY_TEMPORARILY_UNAVAILABLE":
      "Tạm thời chưa thể xử lý yêu cầu. Vui lòng thử lại."
  },
  "en": {
    "RECOVERY_PROOF_REJECTED":
      "We could not verify this code. Check it or request a new one.",
    "RECOVERY_TEMPORARILY_UNAVAILABLE":
      "We cannot process this request right now. Please try again."
  }
}
```

An illustrative response at the code-entry step:

```json
{
  "code": "RECOVERY_PROOF_REJECTED",
  "message": "We could not verify this code. Check it or request a new one.",
  "language": "en",
  "requestId": "req_K7P4M9"
}
```

In this contract:

- `code` determines how the UI handles the response, such as staying on the code-entry step.
- `message` is for display; never use it as a business-logic condition.
- `language` states the actual language of the returned message after fallback.
- `requestId` is a support lookup identifier containing no account identifiers or secrets.

Either the server can return the translated message as in the example, or the client can translate the public code. Clearly designate one owner of translations to prevent client and server from producing two sentences with different meanings for the same outcome.

When a translation key is missing, use an intentional public fallback message. Never print technical key names, stack traces, or internal reasons in place of a user message. If the error code's meaning can be preserved with a fallback translation, do so; if the client does not yet recognize a new code, use a defined safe fallback behavior instead of treating it as success.

## 6. Parameters, wait times, and Unicode data

Allow only parameters explicitly defined per message template. For example, a cooldown message may accept a wait duration that the server permits disclosing. Never accept an arbitrary `reason` string and interpolate it into a translated sentence.

Distinguish three types of data:

| Type | Handling |
| --- | --- |
| Displayed counts or durations | Format and apply pluralization rules per language |
| OTP, recovery code, or token | Keep per code protocol; do not add grouping separators or translate characters |
| Absolute timestamps | Display time zone clearly according to actual selection |

If the protocol accepts only six ASCII digits, instructions must state the accepted format clearly. If the product supports converting certain Unicode digits, that rule must be explicit and consistent between the UI and the server. Do not automatically apply OTP normalization rules to passwords, passkeys, or other tokens.

Validity duration is decided by the server. Translating "1 minute" into another language does not change when a retry is permitted. Return wait seconds or remaining attempts only when policy permits; a value drawn from private account state can leak additional information during anonymous steps.

For right-to-left languages, an identifier containing Latin letters and digits may display confusingly inside a translated sentence. [W3C guidance on bidirectional text](https://www.w3.org/International/questions/qa-bidi-unicode-controls) explains how to isolate segments with different text directions.

In HTML, a publicly disclosable support code can be placed inside an element with appropriate directionality while inserting the value via safe text operations. In plain-text email or SMS, handle text direction appropriately for the channel. Do not "fix" a token string by injecting control characters into the value the server will verify.

## 7. Preserving security semantics in translations

Translators need to know when a message appears, what level of disclosure is allowed, and what the next action is. Sending only a disconnected list of English strings easily produces grammatically correct translations with wrong security semantics.

The following distinctions have direct impact:

- "If the information matches…" is not equivalent to "Your account…".
- "Unable to verify code" does not claim the code has expired.
- "Your request has been received" does not confirm the change is complete.
- "Try again later" does not mean resending bypasses rate limits.
- "Password recovery" is not always synonymous with "MFA recovery" or "Replace passkey".

Avoid blaming tones such as "You keep entering it wrong" when the system only knows the evidence was not accepted. Error messages should be concise, state what the user can do, and provide an appropriate help path. Never instruct users to send OTPs, passwords, or tokens to support staff.

Internal logs need stable reason codes so operations can analyze across languages. Do not use full translated sentences as analytics labels; also never log recovery codes or passwords. Users can provide a support lookup ID instead of copying secrets out of messages.

Error messages may be read aloud by screen readers. Translations must apply consistently to inline field errors, error summaries, status announcements, and action labels. Do not translate only a visible toast while leaving the rest in another language.

## 8. Applied scenario

Minh lost his phone containing his MFA app and opens the recovery page on a borrowed computer with an English browser. Minh selects Vietnamese before entering account details; this choice does not depend on whether a profile is found.

The initial request receives a neutral response in Vietnamese. At the step where entering a backup code is allowed, the server rejects the evidence and returns `RECOVERY_PROOF_REJECTED`. The UI keeps the user on the current step, announces the Vietnamese message, and offers only policy-permitted actions.

Minh switches the UI to English so a family member can read the instructions. The error text changes language, while used evidence, challenge expiration, and attempt counters remain unchanged. If the challenge expires, the system guides him to start over according to server state; it does not turn a language switch into an extra off-policy attempt.

Only after Minh provides valid evidence and completes the change does the system announce the corresponding result. If re-authentication or setting up a new backup method is still required, those actions must be presented in the currently selected language.

Good localization helps users understand the same security decision across languages. Stable public codes, disclosure limits, and server state form the foundation; translated wording helps users take the next step accurately.
