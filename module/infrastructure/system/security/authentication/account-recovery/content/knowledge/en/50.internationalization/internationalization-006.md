# Translation consistency

## 1. Translation consistency in account recovery

Translation consistency means ensuring translations express the exact same concepts, states, and actions across an account recovery flow. This must be maintained across languages, journey steps, and channels such as web UI, email, SMS, and support guides.

A user may start in Vietnamese on a phone, open an email in English, and finish on another computer. If one place says "backup code" and another says "verification code" for the same type of evidence, they may enter the wrong code. If an email says "your password has been reset" while the UI has only received the request, they may misunderstand the account's security state.

[W3C distinguishes internationalization and localization](https://www.w3.org/International/questions/qa-i18n): internationalization design provides the foundation for localizing content and presentation for specific languages and regions. Here, the focus is keeping account recovery meaning stable when wording changes.

A good translation must preserve four pieces of information:

- What action the user is currently performing.
- What the system has already confirmed.
- What information is permitted to be disclosed at the current stage.
- What the user can do next.

Tone and phrasing may differ to sound natural in each language. Verification status, access permissions, and token validity must be governed by the same server policy.

## 2. Start from terminology and definitions

A useful glossary needs terms, business definitions, preferred usage, and easily confused cases. Merely listing two columns of English and Vietnamese terms is insufficient for translators to distinguish code types or operations on authentication methods.

The table below is an illustrative convention for a product:

| Term | Vietnamese usage | Meaning to preserve |
| --- | --- | --- |
| Account recovery | Khôi phục tài khoản | Process of regaining access using accepted evidence |
| Password reset | Đặt lại mật khẩu | Creating a new password; not retrieving or revealing the old password |
| Verification code | Mã xác minh | Code used for a verification step in a specific context |
| Recovery code | Mã dự phòng | Pre-issued code used when normal methods are unavailable |
| Passkey | Passkey | Credential type; keep name consistent and explain when needed |
| Recovery session | Phiên khôi phục | Temporary context for the recovery journey with limited privileges |
| Login session | Phiên đăng nhập | Session granted privileges by the system after sign-in |
| Revoke | Thu hồi hiệu lực | Render unusable within policy scope |
| Resend | Gửi lại | Request re-delivery of instructions or codes; old code validity depends on policy |

A "recovery code" and an "email verification code" may both be single-use, yet that does not make them the same concept. Similarly, revoking a passkey on the service side does not mean the system deleted the passkey copy stored on the user's device.

The glossary should specify which terms are product names, which are translated, and when explanations are needed. Once a naming choice is made, use it consistently across field labels, buttons, notifications, emails, and help documentation.

## 3. Preserve the meaning of security states

Translated sentences must match the actual event. "Request received", "instructions sent", "evidence verified", and "recovery completed" are distinct states.

| Event | What can be described | Inferences to avoid |
| --- | --- | --- |
| Initial request accepted | The system processed the request through the public flow | Account definitely exists |
| Evidence for one step accepted | The user may proceed to an authorized next step | All verification steps are complete |
| New password saved successfully | The password has been reset | Old MFA or passkeys were also revoked |
| Specified session revocation completed | Those sessions are no longer valid | Every device and every method has been removed |
| Code resend request accepted | The request was handled per policy | All previous codes are definitely invalidated |

The [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html) recommends consistent responses for existing and non-existing accounts at the recovery request step. When translating, preserve both the conditional phrasing and the permitted disclosure level.

Example:

```text
VI: Nếu thông tin phù hợp với tài khoản, hướng dẫn khôi phục
    sẽ được gửi qua kênh đã đăng ký.

EN: If the information matches an account, recovery instructions
    will be sent through a registered channel.
```

If the English version is shortened to "We found your account", the security meaning has changed even though the sentence is shorter and easier to read. If the Vietnamese version states "Đã gửi thành công" (Successfully sent) when the system only accepted the request, the translation is likewise promising more than the actual result.

This consistency covers accessibility labels, hidden page content, and API messages. Keeping only the visible sentence neutral while exposing internal reasons in other fields still leaves an unwanted signal.

## 4. Bind translations to message identifiers and context

Never use English sentence text itself as a business-logic condition. A punctuation edit can break navigation branches if the client relies on string matching.

Content can be organized into three components:

1. Stable message identifier.
2. Semantic contract: event, display conditions, parameters, and action.
3. Translations by language and channel.

Illustrative data example:

```yaml
messageId: recovery.password_reset.committed
event: PASSWORD_RESET_COMMITTED
meaning: New password has been saved successfully.
audience: verified_recovery_context
parameters: []
translations:
  vi: Mật khẩu đã được đặt lại.
  en: Your password has been reset.
```

Here, keys and events are not translated. The display sentence is used only when the server has confirmed that exact event. An illustrative API response could be:

```json
{
  "event": "PASSWORD_RESET_COMMITTED",
  "messageId": "recovery.password_reset.committed",
  "nextAction": "SIGN_IN"
}
```

The client selects the sentence by language but does not infer login privileges from the translated string. If an unsupported event is received, the client uses a defined fallback behavior rather than treating that event as success.

Translators need context such as "appears after saving the password", "user is not automatically signed in", or "does not refer to passkeys". These notes help prevent adding promises absent from the contract.

Refining wording for naturalness can keep the same identifier when meaning is unchanged. If behavior changes—for instance, session revocation scope differs from before—update the contract and related messages rather than patching only one translation.

## 5. Parameters and complete sentences

Messages with variables must preserve data types, units, and purpose. A variable named `waitSeconds` cannot be translated as "minutes" while leaving the numeric value unchanged.

[ICU documentation on message formatting](https://unicode-org.github.io/icu/userguide/format_parse/messages/) explains using complete messages with placeholders as well as selecting plural forms per language. This lets translators adjust word order while keeping structured data intact.

The example below uses ICU MessageFormat syntax to illustrate a cooldown message when the system is allowed to disclose timing:

```text
VI:
Bạn có thể yêu cầu mã mới sau {seconds, number, integer} giây.

EN:
{seconds, plural,
  one {You can request a new code in # second.}
  other {You can request a new code in # seconds.}
}
```

This is a pattern for the corresponding formatter, not a string that can be dropped verbatim into every Java or JavaScript library. Products must pick a consistent syntax and formatter so placeholders are interpreted properly.

Rules to preserve in the parameter contract:

- Wait durations come from server state; translations do not decide when resending is permitted.
- Displayed dates and times need proper time zone resolution; language does not identify where the user is located.
- OTPs, recovery codes, and tokens follow their own protocol and must not be formatted like ordinary counts.
- Identifiers and user data must be inserted via channel-safe rendering mechanisms.
- Include only data permitted for disclosure at the current step.

If language is switched mid-cooldown, remaining wait time is computed from the same deadline. Never reset the timer or issue a new attempt merely to re-render the translated sentence.

## 6. Consistency across UI, email, SMS, and support

Each channel has different constraints. SMS is typically brief, email can provide more explanation, and web pages can offer interactive actions. They must preserve the same concepts and outcomes despite differing lengths.

Example when a password has been reset:

| Channel | Illustrative content | Shared meaning preserved |
| --- | --- | --- |
| UI | "Your password has been reset. Please sign in with your new password." | Action completed; next step is sign-in |
| Notification email | "Your account password has been reset. If you did not perform this action, open our official support channel." | Notifies of change and path for suspected abuse |
| SMS, if policy sends one | "Password reset. If this was not you, use our official support channel." | Same event, fewer details |
| Support guidance | Distinguishes password reset from MFA recovery and passkey revocation | Does not overstate scope of change |

These examples are design illustrations and do not mean every system must send across all three channels. Actual channels and detail levels depend on policy and verification state.

Brevity must not drop qualifiers that change meaning. An SMS must not turn "request received" into "recovery succeeded" just to save characters.

Support documentation must also match the exact terminology in the UI. If an agent tells the user to find their "recovery code" while the screen calls the exact same secret a "security code", the user may pick the wrong evidence. Guidance must never ask users to send passwords, OTPs, or tokens to support staff.

## 7. Content changes and handling unavailable translations

Translations may be complete in key count yet outdated in meaning. For example, a system changed from revoking all sessions to revoking only a specific session scope, while one language's email still says "signed out of all devices".

To manage changes, each message can store its source text, context notes, and the contract version it expresses. Channels describing the same event should be audited against that contract. A translation is reused only while its semantic scope still matches.

Fallback situations must be distinguished:

- Missing key while contract is still supported: use the designated fallback translation.
- Key exists but meaning belongs to an older contract: do not treat it as valid merely because lookup succeeded.
- Missing sensitive message with no semantically accurate fallback: follow a product-defined handling path instead of fabricating a confirmation of success.
- Catalog load failure: preserve server-confirmed state and permissions; content errors must never bypass verification steps.

Fallback paths must apply consistently to existing and non-existing accounts at public steps. Never let fallback language depend on account lookup results.

Operational telemetry can record `messageId`, requested language, actual language, and catalog version appropriately. There is no need to log recovery secrets to troubleshoot translation issues. Stable message IDs also help content and support teams refer to the exact same situation.

## 8. End-to-end scenario

Ha lost a device holding a passkey, starts recovery in Vietnamese, and chooses to use a saved recovery code. The UI, email instructions, and support documentation all use the same concept of "mã dự phòng" (recovery code), distinct from a verification code sent for another step.

After one piece of evidence is accepted, the notice states only that Ha can proceed to the next step. The English screen Ha opens on another computer must not phrase this as "Your account has been recovered" if verification or change confirmation steps remain.

While waiting to resend a code, Ha switches languages. The wait message changes language, while the cooldown deadline, token validity, and attempt limits remain unchanged. If a translation is not yet ready, the fallback message still accurately expresses the exact same state.

Finally, the server confirms the changes are complete. The UI and notifications describe only actual changes: password, passkey, MFA, and sessions handled according to real scope. No translation invents a promise that all devices were removed.

Translation consistency allows users to move through a recovery journey across multiple languages while understanding the exact same system. A unified glossary, clear message contracts, and reliable state data keep wording across every channel aligned with security semantics.
