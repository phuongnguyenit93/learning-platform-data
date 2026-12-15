# Error message usability

> **Chapter:** User Experience  
> **Module:** SECURITY_AUTHENTICATION_FUNDAMENTALS  
> **Focus:** Designing authentication error messages that are easy to understand, provide appropriate next steps, and protect account details, credentials, and security state.

## 1. What is error message usability?

**Error message usability** is the ability to help users understand what just happened, know their next step, and continue without guessing or repeating futile actions. In authentication flows, error messages must also protect sensitive information: never reveal whether an account exists, which factors are enrolled, which tokens are accepted, or internal system details.

For example, when a user enters a wrong password, the message should state clearly that the sign-in details were not accepted and suggest checking them or using the official recovery process—without indicating whether the email exists. Once a user has verified control of the account and is registering a passkey, the system can show more specific guidance on the next step because the context and trust level have changed.

A message like “Authentication error 401” may be accurate for a developer but fails to help the user resolve the issue. Conversely, an overly detailed message can accidentally disclose account state or create opportunities for attackers. Good design balances clarity, actionability, security, accessibility, and consistency.

### Learning Outcomes

After this lesson, learners can:

- Write concise, specific error messages that guide users to the next step.
- Distinguish messages shown in unauthenticated states from those shown after user verification.
- Reduce account enumeration across copy, status codes, redirects, and timing.
- Design messages for passwords, MFA, passkeys, tokens, sessions, federation, and recovery.
- Explain dependency failures without misattributing them as credential errors.
- Build multilingual, readable content compatible with assistive technologies.
- Test the usability, privacy, and security of error messages.

## 2. What must a good error message do?

A helpful message typically answers three questions:

1. **What just happened?** Describe the state in words users understand.
2. **What can the user do next?** Offer a feasible, safe action.
3. **If it still fails, where can they get help?** Provide official support channels or a non-sensitive reference code.

Examples:

| Weak message | More helpful message |
|---|---|
| Error 401 | Your sign-in details were not accepted. Please check and try again. |
| Invalid input | Please enter an email address in a valid format. |
| Session error | Your session has expired. Please sign in again to continue. |
| MFA failed | Unable to verify the code. Check the latest code or try another configured method. |
| Internal server error | The sign-in service is temporarily unavailable. Please try again in a few minutes. |

Messages do not need to explain entire cryptographic mechanisms or backend architectures. They need to tell users the status and the appropriate action.

### Writing principles

- Use short sentences, everyday words, and a calm tone.
- State the action; do not blame the user.
- Avoid technical error codes in the primary message body.
- Avoid vague lines like “An error occurred” when clearer guidance is possible.
- Never promise certainty about things the system has not verified.
- Do not mix conflicting instructions inside one message.
- Keep naming consistent for passwords, passkeys, verification codes, sessions, and accounts.

## 3. Security depends on authentication state

Not every context permits the same level of detail. Appropriate content depends on what the system already knows and what proof the user has supplied.

### Before verifying the account

During login, forgot password, or public registration, the requester could be an attacker. Do not disclose:

- Whether an account or email exists.
- Whether an account is active, disabled, or locked.
- Whether the user has enrolled TOTP, push, SMS, passkeys, or a recovery email.
- Names, counts, or identifiers of an account’s factors.
- Internal reasons a specific account is restricted.

Use consistent public messages for scenarios that could enable enumeration. For example, a password reset request can reply: “If these details match an account, recovery instructions will be sent to the registered channel.”

### After verifying control

Once a user completes an appropriate proof, the application can provide more specific guidance, such as:

- “This security key did not complete registration. Please restart the process to add a passkey.”
- “This recovery code has already been used. Generate a new set after signing in.”
- “You must re-verify before changing your recovery email.”

The level of detail must match the assurance achieved. Verifying only an email or a weak factor may not be sufficient to disclose the entire security configuration.

## 4. Preventing account enumeration while staying helpful

**Account enumeration** is using an application’s responses to infer which accounts exist, are active, or have specific authentication methods. Attackers use that information for phishing, credential stuffing, social engineering, and recovery abuse.

### Points requiring consistency

- Response content when a username does not exist vs. when the password is wrong.
- Public API status codes and response shapes.
- Redirects after login or recovery.
- Cookies set or cleared.
- Observable processing times.
- Responses from endpoints sending OTPs or reset links.
- Messages when registering with an already-used email.

Do not just swap text while leaving status codes, response sizes, or redirects noticeably different. Those differences can still leak information.

### Login example

Public message:

> Invalid sign-in details. Please check and try again, or use the official recovery process.

The backend can still record distinct reason codes such as `account_not_found` or `password_mismatch` in protected logs. Never include such sensitive reason codes in responses to unauthenticated callers.

### Forgot password example

Public message:

> If the details you entered match an account, recovery instructions will be sent to the registered channel.

Never show “Email not registered” or “Sent to m***@example.com” before the user proves account control. Once verified, partially masked channels can be displayed per policy.

## 5. Password error messages

Passwords have several failure modes, not all of which should be distinguished publicly.

### Incorrect password

Suggestion:

> Invalid sign-in details. Please check and try again.

You may include a “Forgot password?” link if that is the official recovery path. Do not say whether the email exists, the password was wrong, or the account is locked in public responses.

### Invalid input

If the error involves only formatting before account lookup, specific guidance can be given:

- “Please enter an email address in a valid format.”
- “The password field cannot be empty.”
- “The value exceeds the maximum supported length.”

Do not silently truncate passwords. If the system enforces an input limit, state the limit clearly without echoing the entered password.

### New password fails policy

In an authenticated flow, you can state:

> The new password does not meet requirements. Use a longer password and avoid common or breached passwords.

Show requirements before submission if possible. Do not force users into trial-and-error without telling them the criteria. Support password managers, paste, and autofill.

### Password rejected due to rate limit

Message:

> Too many attempts in a short time. Please wait a moment and try again, or use official support channels.

Do not expose remaining attempts, exact lockout thresholds, or account state to unauthenticated callers. Never lock accounts permanently based solely on wrong attempts, as attackers can cause denial of service for users.

## 6. MFA and verification code error messages

MFA can involve TOTP, push, security keys, passkeys, certificates, or organization-managed factors. Each type has different remediation steps.

### Wrong or expired TOTP

Suggestion:

> Unable to verify the code. Enter the latest code from your authenticator app and check that your device time is set automatically.

Do not indicate which digits were wrong or reveal internal time windows. If clock skew is possible, instruct users to check automatic time settings rather than widening acceptance windows indefinitely.

### Denied or expired push

Suggestion:

> Verification request was not approved. If you did not initiate this request, deny it and report it through the official security channel.

Do not encourage users to approve a stale prompt just to finish logging in. Display clear context such as application name or action if the design supports it, alongside a way to report unwanted prompts.

### Code not received

Suggestion:

> Didn’t receive a code? Check your connection and try resending once the timer allows. If you still do not receive it, use another configured backup method.

Resend buttons must have cooldowns and rate limits. Never generate multiple concurrent OTPs that leave users unsure which code is valid.

### Current factor unusable

Before the user is verified, do not list the account’s enrolled factors. After suitable proof, guide them to backup methods or the recovery workflow.

## 7. Passkey and WebAuthn error messages

Passkeys depend on the browser, OS, authenticator, RP ID, origin, and device state. Technical errors can have multiple causes; users need actionable instructions.

### Message examples

| Situation | Suggested message |
|---|---|
| User cancels dialog | You cancelled verification. Try again when ready. |
| No matching passkey found | Could not complete with this device. Try another configured device or method. |
| Unsupported device | This browser or device does not currently support this method. Update or use another method. |
| Challenge expired | The verification request has expired. Start again from the sign-in page. |
| Origin/RP ID error | Do not display internal details; log a reason code for engineering investigation. |
| User verification required | Unlock your device or complete biometric/PIN verification as prompted by your device. |

Never say the server received or stored a private key. WebAuthn never sends private keys to websites. Never ask users to send credential IDs, authenticator responses, or screenshots containing security details to helpdesk.

### During passkey registration

Explain upfront:

- The passkey is used to sign in to this service.
- The user needs to complete the action on their device/authenticator.
- Never share device PINs or biometric data.
- Appropriate recovery methods exist if a device is lost.

If registration fails, preserve non-sensitive form data when safe to avoid re-entry, but never store or log raw assertions.

## 8. Token and session error messages

Users rarely need to know about JWTs, signatures, or introspection. They need to know whether their session still works and how to proceed.

### Expired session

Suggestion:

> Your session has expired. Please sign in again to continue.

If unsaved data exists, warn before session expiry and allow saving safe drafts when appropriate. Do not keep sessions alive indefinitely just to avoid inconvenience.

### Signed out for account protection

Suggestion:

> For security reasons, you need to sign in again before continuing.

Do not show detailed risk signals, IPs, or detection rules to unauthenticated callers. Once the user re-verifies, provide guidance to review account activity if policy permits.

### Invalid token or dependency failure

For end-users, prompt re-authentication if a token expired. If an IdP or verification service is unavailable, report the true status:

> The sign-in service is temporarily unavailable. Please try again in a few minutes.

Never report “Incorrect password” when the backend cannot reach the IdP. Never tell users to change their password to resolve a system outage.

## 9. Federated login and SSO error messages

OpenID Connect or SSO flows can route users across multiple domains. Messages must help them understand the next step and avoid creating phishing opportunities.

### States

- IdP requires sign-in or MFA.
- User cancels sign-in at the IdP.
- Callback fails to complete.
- IdP session expires.
- Application receives no response from the IdP.
- Account is not permitted to access the application by policy.

### Suggested copy

- “You cancelled sign-in. Return to the application if you want to try again.”
- “Unable to connect to your organization’s sign-in service. Please try again later.”
- “You cannot access this application yet. If you believe this is a mistake, contact your administrator through official channels.”

Never display authorization codes, `state`, `nonce`, ID tokens, access tokens, issuer metadata, or internal redirect URLs. Never direct users to an unverified sign-in domain.

## 10. Account recovery error messages

Recovery is when users are anxious and vulnerable to deception. Messages must be clear without disclosing account state or granting access via an unsafe link.

### Reset requests

Public message:

> If the details you entered match an account, instructions will be sent to the registered channel.

Do not confirm account existence. Do not show full email addresses or phone numbers before proper proof-of-control.

### Expired or used links

On the recovery page after the user opens a link:

> This recovery link is no longer valid. Start a new request from the official page.

Never display tokens or query strings. Once a link is successfully used, invalidate the token and do not reuse it to automatically grant a session outside policy.

### Additional verification required

Suggestion:

> We need additional verification before changing your recovery method. Follow the instructions on the official page.

Never ask users to send passwords, OTPs, recovery codes, or private keys to support staff.

## 11. Policy and access permission error messages

A user may authenticate successfully yet lack authorization for an action. Never call that a password error.

### Authentication failure

Credentials or challenges could not be verified. Guide users to retry, check factors, or recover based on state.

### Authorization denial

The principal is verified but lacks permissions. Message:

> You do not have permission to perform this action. If you need access, submit a request through your organization’s approved process.

Do not expose internal roles, groups, or permissions if users do not need to know them. Do not automatically redirect to login when a user merely lacks permission, as that forces repeated authentication without solving the problem.

### Restricted accounts

Before verification, use consistent public messages. After suitable verification, provide guidance on contacting support, retry timing, or requesting review. Do not expose detection rule details or evidence that helps attackers evade controls.

## 12. System and dependency error messages

Failures such as IdP timeouts, unavailable session stores, KMS/HSM failures, or network outages are not user errors.

### How to phrase

- “The sign-in service is temporarily unavailable. Please try again in a few minutes.”
- “Unable to complete verification right now. Your details have not been changed.”
- “Request not completed. Try again later; if the issue persists, contact support and provide the reference code.”

Say “your details have not been changed” only if the system knows for certain the transaction did not commit. For operations with indeterminate outcomes, explicitly state to check status before retrying to avoid duplicate actions.

### Safe retries

- Provide retry delays or `Retry-After` when appropriate.
- Do not instruct users to refresh continuously.
- For actions creating transactions or modifying credentials, use idempotency or status checks to prevent double execution.
- Do not retry IdP/MFA providers infinitely.
- When dependencies fail, never fail open and never skip MFA.

## 13. Structure of an error message

An error component can include:

1. **Title:** brief status name.
2. **Description:** what just happened in plain language.
3. **Action:** next button or link.
4. **Help:** official support path if needed.
5. **Reference:** non-sensitive reference code to aid investigation.

Example:

~~~text
Unable to complete sign-in

The verification service is temporarily unavailable. Your account has not been signed in.

[Try again]

If the problem continues, contact support through the official help portal.
Reference code: RQ-7F31
~~~

Display an action button only when it is genuinely available. If retrying could create duplicate transactions or lock an account, check status before suggesting it.

## 14. Inline errors, form-level errors, and page-level errors

Place errors where users can find and understand them.

| Placement | When to use | Example |
|---|---|---|
| Inline | A specific field has a format error or missing data | Invalid email format |
| Form-level | The overall action failed | Invalid sign-in details |
| Page-level | Service or entire flow is unavailable | Sign-in service temporarily unavailable |
| Field hint | Guidance prior to input | Use the latest code from your authenticator app |
| Toast/status | Brief result of an action without losing context | Request has been sent |

Do not rely solely on red color to signify errors. Combine icons, labels, text, and placement. When an error sits on a field, link the message to the input so screen readers can announce it.

### Retaining entered data

If submission fails due to a network or dependency error, you can retain the identifier and non-sensitive fields so users do not retype them. Passwords, OTPs, and recovery codes must follow policy; never persist them in local storage, analytics, or form state beyond safe necessity.

## 15. Accessibility and keyboard experience

Error messages must work for users of screen readers, keyboards, zoom, and assistive devices.

- Use clear text, not color or icons alone.
- Move focus to the error summary or field needing correction consistently.
- Link errors to input fields via platform accessibility mechanisms.
- Announce state changes via appropriate live regions without excessive repetition.
- Maintain logical tab order.
- Name retry, recovery, and help buttons clearly.
- Do not automatically clear user-entered content on unrelated errors.
- Allow paste and password managers.
- Do not require drag-and-drop or inaccessible interactions as the sole verification method.
- For timeouts, warn beforehand and support safe extensions when policy permits.

### Avoid confusing messages

Never use “Invalid” without specifying the field or action. Never move focus to a control that has vanished. Never show errors only in auto-dismissing toasts if users need time to read or act on them.

## 16. Localization and consistent language

Authentication errors often appear when users are stressed. Machine-translating sentence by sentence without consistent terminology can mislead users.

### Localization rules

- Use everyday words and short sentences.
- Maintain consistent terminology for account, session, verification code, passkey, and recovery method.
- Never build sentences by concatenating fragmented strings that break grammar.
- Support Unicode characters and valid user names.
- Never assume all users share the same date, time, or phone formats.
- Never embed sensitive data inside translation strings.
- Check string lengths because translations may expand and break layouts.
- Have native speakers or domain-savvy reviewers verify critical copy.

### Terminology examples

| Term | Consistent usage |
|---|---|
| Password | Password |
| Passkey | Passkey (explain when first introduced if needed) |
| Session | Sign-in session |
| Verification code | Verification code |
| Recovery code | Recovery code |
| Sign in | Sign in |
| Sign out | Sign out |
| Identity provider | Identity provider (IdP) |

Never translate passkey as password or OTP code. They are distinct mechanisms with different troubleshooting steps.

## 17. Error messages and phishing defense

Error messages can be spoofed by attackers in emails, SMS, web pages, or support calls.

### Safe design

- Never include sign-in links pointing to unfamiliar or unpublished domains.
- For recovery, instruct users to open the official app/website themselves.
- Never ask users to send OTPs, recovery codes, or passwords via email/chat/phone.
- Never display full email addresses or phone numbers prior to suitable verification.
- Never use threatening tones like “Your account will be deleted immediately” to pressure users.
- Security alerts should state the activity and protective actions users can take.
- Provide a path to report uninitiated login/MFA prompts.

### Security alert example

> A sign-in request requires verification. If you did not initiate this request, deny it and open the official security page to check your account activity.

Do not send links containing long-lived bearer recovery tokens in notifications if a link to the official site lets users initiate the workflow safely themselves.

## 18. Error messages in APIs and machine clients

API error contracts for developers/clients must be stable and machine-processable. Technical payloads must never be displayed verbatim to end-users.

### Field separation

- HTTP status: categorizes protocol outcome.
- Stable error code: tells clients the handling group.
- Safe detail: public message.
- Request reference: for contacting support.
- Retry metadata: only when clients can retry safely.

Example:

~~~json
{
  "type": "https://api.example.test/problems/session-expired",
  "title": "Session expired",
  "status": 401,
  "detail": "Your session has expired. Please sign in again to continue.",
  "code": "SESSION_EXPIRED",
  "request_id": "req-7f31"
}
~~~

Never return stack traces, SQL errors, full token claims, secret key IDs, or internal account details. Clients should not parse the `detail` string for control flow; rely on documented `status` and `code`.

### Distinguishing common errors

- 401: missing, invalid, or expired credentials per contract.
- 403: authenticated but insufficient permissions.
- 429: rate limit or cooldown.
- 5xx/503: service or dependency unable to process.

Exact statuses should follow the API contract and protocol in use. Never convert a dependency outage into a 401 just to force users to sign in again.

## 19. Copy for helpdesk and support

Messages should help users reach official support channels while protecting support agents from social engineering.

### Helpdesk guidance

- Explain how to open the official support portal.
- Ask for reference codes, timestamps, and steps taken; never ask for secrets.
- Never ask for passwords, OTPs, recovery codes, or private keys.
- Verify identity using an independent process before resetting MFA or changing recovery methods.
- Never disclose account state on an unverified call.
- Record support actions and approvers in audit logs.

### Example

> If you still cannot sign in, open the internal support portal from your bookmark or organization homepage and provide reference code RQ-7F31. Support staff will never ask you for your password or verification code.

Never use predictable sequential reference codes that leak incident volumes or user information.

## 20. Messages for sensitive operations

When users change passwords, add passkeys, modify recovery methods, or revoke sessions, messages must confirm the outcome and indicate next steps.

### Success

- “Your password has been updated.”
- “Passkey added to your account.”
- “Device session ended.”
- “Recovery method updated.”

Show success only after the server confirms the operation committed.

### Indeterminate outcome

If a request times out after the server may already have committed, claim neither failure nor success. Instruct users to check status:

> Could not confirm the outcome of this action. Check your status on the security page before trying again.

This prevents users from unintentionally repeating factor additions, key rotations, or recovery code generation.

### Denied by policy

Suggestion:

> Unable to complete this change right now. Re-verify your identity or contact an administrator through official channels.

Never expose internal rules, risk scores, or detection conditions that could be evaded.

## 21. Content patterns and message libraries

Organizations should maintain a reviewed message library rather than letting every screen author ad-hoc copy.

A content entry can include:

- Stable message ID.
- Authentication context and state.
- Audience: end-user, admin, or machine client.
- Title, description, and action.
- Sensitivity level and enumeration considerations.
- Reviewed translations.
- Accessibility notes.
- Owner and version.
- Associated test cases.

### Library example

| Message ID | Context | Primary copy |
|---|---|---|
| AUTH-LOGIN-01 | Credentials rejected | Invalid sign-in details. Please try again. |
| AUTH-LOGIN-02 | Login service failure | Sign-in service is temporarily unavailable. |
| AUTH-MFA-01 | Invalid verification code | Unable to verify the code. Check the latest code. |
| AUTH-SESSION-01 | Session expired | Your session has expired. Please sign in again. |
| AUTH-RECOVERY-01 | Public recovery request | If those details match an account, instructions will be sent to the registered channel. |
| AUTH-ACCESS-01 | Insufficient permissions | You do not have permission to perform this action. |

Never reuse one message ID for states with different meanings. When changing copy, review impacts on localization, automated tests, and support documentation.

## 22. Anti-patterns to avoid

- **Showing only error codes:** users have no idea what to do.
- **Blaming:** “You entered it wrong” when a dependency could be down.
- **Exposing account state:** aids account enumeration.
- **Overly technical:** displaying stack traces, claims, or exceptions.
- **Overly generic:** “Something went wrong” with no remediation guidance.
- **Unsafe retries:** asking users to re-trigger operations that may have committed.
- **Losing form data:** wiping identifiers or non-sensitive input after network failures.
- **Color-only cues:** color-blind or screen reader users cannot perceive them.
- **Auto-dismissing toasts:** critical details vanish before being read.
- **Suspicious recovery links:** sending users to unverified domains.
- **Overpromising:** “Your account is completely safe” before investigation.
- **Misstating causes:** reporting wrong password during an IdP timeout.
- **Mixing terminology:** calling passkeys OTPs or sessions tokens.

## 23. Testing error message usability and security

Test across different states and users, not merely by reviewing copy in a document.

| Case | Expected result |
|---|---|
| Existing account, wrong password | Safe public message |
| Nonexistent account | Content/shape reveals no account state |
| Forgot password for different accounts | Consistent public response |
| IdP timeout | Reports temporary service issue, not wrong password |
| Wrong/expired MFA code | Guides to get new code without revealing secrets |
| Uninitiated push | Guides to deny and report |
| Passkey cancelled | Can retry without mistaking for compromise |
| Passkey origin mismatch | Safe public message; internal reason supports investigation |
| Session expired | Guides user to sign in again |
| User lacks permission | Shows access denied, does not force repeated login |
| Rate limit | Appropriate wait/retry instructions |
| Recovery token expired | Guides starting a new flow from the official page |
| Dependency fails after sensitive action | Does not assert outcome when commit state is unknown |
| API returns stack trace | Test must fail |
| Response contains tokens or account details | Privacy test must fail |
| Screen reader reads error | Content and focus announced properly |
| Color-only red error | Accessibility test flags it |
| Longer language translation | Layout does not clip text/actions |
| Retry might duplicate transaction | Status check or idempotency enforced |
| Spoofed support link | Only official published domains/channels used |

### Usability testing with users

Ask after each scenario:

- Did the user understand what just happened?
- Did they know the next step?
- Could they distinguish their own mistake from a service failure?
- Did they know where to find official help?
- Were they ever asked to share a secret?
- Were messages readable with keyboard and screen reader?

Never ask participants to use real passwords or real accounts. Use test identities and mock data.

## 24. Measuring message quality

Usability metrics can surface confusing messages or flows causing repeated errors.

Track:

- Rate of users completing the next step after seeing an error.
- Successful retry rate following a message.
- Abandonment rate by status type.
- Help link opens or recovery initiations.
- Repeated error rate within the same attempt.
- Support tickets linked to a message ID.
- Accessibility test pass rate.

Never collect passwords, OTPs, tokens, or full user-entered text for usability analysis. Metrics should use message IDs and bounded status groups; drilling down to individual accounts must occur only via authorized processes.

Never optimize retry success rates by loosening authentication controls. The goal is reducing confusion and helping legitimate users complete the flow properly.

## 25. Error message usability design checklist

- [ ] Messages state the status in plain language users understand.
- [ ] Safe, feasible next steps are provided.
- [ ] Account existence, lock state, or MFA enrollment is never revealed before appropriate proof.
- [ ] Content, status codes, redirects, and timing are reviewed against enumeration.
- [ ] Credential failures, authorization denials, and dependency errors are distinguished.
- [ ] Password errors do not disclose password or account details.
- [ ] MFA messages guide the right factor type and do not encourage approving unfamiliar prompts.
- [ ] Passkey/WebAuthn messages give device guidance without exposing protocol secrets.
- [ ] Session/token expirations guide re-authentication appropriately.
- [ ] Recovery messages do not expose accounts or send users to untrusted domains.
- [ ] API error codes are stable; details contain no stack traces or secrets.
- [ ] Retries are suggested only when safe; indeterminate actions offer status checks.
- [ ] Inline/form/page errors are placed appropriately.
- [ ] Keyboard, screen reader, zoom, and non-color indicators are supported.
- [ ] Terminology and translations are consistent.
- [ ] Helpdesk never requests passwords, OTPs, recovery codes, or private keys.
- [ ] Sensitive operations report success only after server commit confirmation.
- [ ] Message IDs, owners, versions, and tests exist in a library.
- [ ] Usability tests and security tests cover enumeration/privacy.
- [ ] Metrics collect no secrets or unnecessary personal data.

## Key Takeaways

Good error messages help users understand the situation and know their next step, while revealing only the amount of information appropriate for the authentication state. Prior to verification, login and recovery messages must be consistent to prevent account enumeration. After suitable proof, more specific guidance on factors, devices, or support procedures can be given.

Distinguish credential failures, access permissions, and dependency failures; never ask users to share secrets; never assert outcomes when transaction status is unknown. Write concisely, support accessibility and localization, and test both usability and side channels so a great experience never weakens security.
