# Login usability — Designing a secure, clear, and accessible sign-in experience

> **Chapter:** User Experience  
> **Topic:** Login usability  
> **Scope:** Security Authentication Fundamentals — designing sign-in experiences for web, mobile, and enterprise applications; reducing confusion and unnecessary steps, supporting password managers, passkeys, and MFA, protecting privacy and accessibility, while preserving system authentication requirements.

## Learning Objectives

After this lesson, you can:

1. Distinguish usability, accessibility, and security in a sign-in flow.
2. Model the journey from opening the login page to the user entering the right account and resource.
3. Design forms, labels, input types, and autocomplete attributes compatible with browsers/password managers.
4. Reduce password entry errors without weakening the credential policy.
5. Design MFA, passkeys, and federation with clear, recoverable guidance.
6. Write helpful error messages without disclosing account existence or security details.
7. Design sessions, remember-me, and risk-based step-up authentication.
8. Ensure keyboard navigation, screen reader support, contrast, focus management, and responsive layout.
9. Measure completion rate, errors, abandonment, recovery, and support contact while protecting privacy.
10. Test login usability using task-based tests, assistive technology, and real devices.

## 1. What is login usability?

**Login usability** is the degree to which users can complete authentication in an understandable, efficient, low-error manner suited to their needs. A good sign-in flow helps users know what they need to do, understand the outcome of their actions, handle errors, and proceed safely on the appropriate device or authentication method.

Sign-in is a critical touchpoint between the user and the application's trust boundary. An overly difficult design can drive users to choose weak passwords, share OTPs, ignore warnings, or try to bypass procedures. An overly permissive design can create bypass paths around MFA, recovery, or session policies.

### Four goals to balance

| Goal | Question |
| --- | --- |
| Usability | Do users understand and complete the flow? |
| Accessibility | Can users operate it with a keyboard, screen reader, zoom, or assistive technology? |
| Security | Does the flow verify identity properly and resist abuse? |
| Privacy | Does the UI disclose account data or collect unnecessary data? |

The fewest steps should not automatically be treated as the best experience. An extra confirmation step may be necessary for high-risk actions; conversely, prompting for MFA repeatedly without reason can cause fatigue and increase the risk of accidental approvals.

## 2. Identifying users and the sign-in journey

Before designing screens, you need to understand who is signing in, from where, and for what purpose.

### User groups

- Individual users signing in with an email or phone number;
- Employees using enterprise accounts and SSO;
- High-privilege administrators;
- Customers using a mobile app;
- Passkey-only or passwordless users;
- Users needing assistive technology support;
- Users on a new device or a shared device;
- Users recovering an account or changing factors.

Each group has different knowledge, devices, languages, and assurance levels. Do not assume everyone owns a smartphone, can receive SMS, or has permission to install an authenticator app.

### Core journey

1. The user opens the application or follows a valid link;
2. Identifies the correct website/app and account context;
3. Selects or enters an identifier;
4. Chooses an authentication method;
5. Completes password, passkey, MFA, or federation;
6. Handles a challenge or error if one occurs;
7. Receives confirmation of successful sign-in;
8. Is directed to the right destination page;
9. Maintains the session according to policy;
10. Can view devices/sessions and sign out when needed.

### Alternative journeys

You must also design for these cases:

- Forgotten password;
- Lost phone or authenticator;
- No network connectivity or OTP not received;
- Passkey unavailable on the device;
- User cancels the challenge;
- External IdP does not respond;
- Session expires while working;
- Account is locked or requires additional verification;
- User signs in to the wrong tenant/account.

A flow is complete only when both the happy path and the error/recovery paths have clear guidance.

## 3. Principles for designing sign-in screens

### One screen, one primary goal

Each step should have a clear objective:

- Enter identifier;
- Choose method;
- Verify factor;
- Confirm recovery;
- Complete sign-in.

Avoid displaying too many choices, marketing content, banners, registration forms, recovery options, and unrelated warnings at the same time. If multiple methods exist, order them by supported methods suited to the user, while always providing an approved alternative path.

### Required content

- Application/organization name and domain context;
- Heading describing the action;
- Clear label for each input;
- Specifically named primary action button;
- Easy-to-find help or recovery link;
- Error messages next to the relevant field and a summary when needed;
- Guidance on SSO/passkey/MFA when required by the flow.

### Do not let users lose context

When transitioning to MFA or an external identity provider, let users know:

- Which application they are verifying for;
- Why an additional step is needed;
- Which device they need to act on;
- How they can go back or choose another method;
- What happens if they cancel.

Do not display internal details such as issuer URL, client secret, signing key, or policy rules.

## 4. Identifiers and input handling

An identifier can be an email, username, phone number, or enterprise identity. Labels and validation must accurately reflect the data the system accepts.

### Clear labels

Use labels such as:

- Email or username;
- Registered phone number;
- Work account;
- Employee ID, if that is actually a supported identifier.

Do not use a placeholder as the sole label. Placeholders disappear when the user types and may not be recognized as labels by screen readers.

### Input normalization

- Trim leading/trailing whitespace if semantics allow;
- Do not arbitrarily change identifier letter casing if the system is case-sensitive;
- Support paste;
- Do not apply input masks that interfere with password managers;
- Do not reject valid characters because of an overly narrow regex;
- Do not silently truncate identifier strings;
- Show an example format if specific formatting is required.

### Validation

Client-side validation helps users fix mistakes early, but the server remains the final authority. Do not use client-side errors to reveal whether an account exists.

For example, an email format error can be shown before submission. After submission, however, messages for a nonexistent account should be designed consistently with the anti-enumeration policy.

## 5. Password inputs and password managers

Password managers and autofill help users adopt long, unique passwords. Login forms should support them rather than obstruct them.

### Proper HTML inputs

    <form method="post" action="/session">
      <label for="username">Email or username</label>
      <input id="username" name="username" type="text"
             autocomplete="username" required />
      <label for="password">Password</label>
      <input id="password" name="password" type="password"
             autocomplete="current-password" required />
      <button type="submit">Sign in</button>
    </form>

This example only illustrates semantic forms and autocomplete. Production requires HTTPS, appropriate CSRF protection, server-side validation, secure session handling, and rate limiting.

### Important attributes

- Username field uses `autocomplete=username`;
- Sign-in password uses `autocomplete=current-password`;
- Newly created password uses `autocomplete=new-password`;
- OTP can use `autocomplete=one-time-code` when appropriate;
- Forms have labels associated with inputs;
- Do not disable paste or autofill;
- Do not block password managers with arbitrary JavaScript.

### Show/hide password

A show/hide password button helps users spot typing errors, especially on mobile. The button must have an accessible name, announce its state to assistive technology, and preserve the input value.

Do not show passwords by default. When visibility is toggled on, keep the state controllable and avoid exposing the password during screen sharing or on shared devices.

### Do not impose frustrating input rules

- Do not cap passwords at a low maximum length;
- Do not automatically trim or alter passwords;
- Do not force users to memorize unnecessary character-composition rules;
- Do not force periodic password rotation without a risk or policy basis;
- Do not block long passwords or valid passphrases;
- Do not force users to retype their password because of a safely retryable network error.

### Copy and paste

Allow pasting passwords and OTPs when appropriate. Blocking paste makes life harder for password managers, assistive technology, and users with disabilities, while failing to stop attackers who already have credentials.

## 6. Helpful and safe error messages

Error messages should tell users what they can do next without disclosing account state, internal credential policies, or signals that help attackers enumerate accounts.

### Principles

- Use plain, understandable language;
- Avoid technical error codes;
- State the next step;
- Keep messages consistent when anti-enumeration is required;
- Do not blame or shame the user;
- Do not include sensitive data in messages;
- Manage focus and announce errors to screen readers.

### Examples

| Situation | Suggested message |
| --- | --- |
| Invalid credentials | “That email or password didn’t match. Please check and try again.” |
| Rate limit | “Too many attempts. Please wait a moment and try again.” |
| MFA timeout | “The verification code has expired. Please request a new code.” |
| Push challenge pending | “Open your registered authenticator app and check the sign-in request.” |
| Passkey unavailable | “No matching passkey was found on this device. You can try another verification method.” |
| Service unavailable | “Unable to sign in right now. Your details have not been verified; please try again later.” |
| Recovery request | “If those details match an account, we will send instructions to the registered channel.” |

### Do not confuse system errors with wrong credentials

If the token endpoint, database, or MFA provider fails, do not display “incorrect password.” Misleading messages cause users to reset passwords unnecessarily, increase support load, and mask outages.

### Error summary and inline errors

For multi-field forms:

- Show a summary at the top of the form when submission fails;
- Associate each error with its corresponding input;
- Do not rely solely on red color to convey errors;
- Retain the identifier value when safe and helpful;
- Do not retain the password after an error according to policy;
- Move focus to the summary or the erroneous field with predictable behavior.

## 7. MFA usability

MFA is an additional step that increases assurance but also adds friction. Instructions must be clear enough for users to know which login a challenge belongs to and how to act correctly.

### Before sending a challenge

- State why MFA is required;
- Indicate which factor will be used, such as an authenticator app or security key;
- Do not expose full recovery phone numbers or email addresses;
- Do not send repeated challenges without user action;
- Display the pending status and how to cancel.

### OTP

- Allow paste and autofill;
- Support entering the code in a single field when compatible with password managers/OSes;
- Do not force splitting into multiple boxes if it harms screen readers or pasting;
- State the digit count and expiration window when needed;
- Do not display the entered OTP after submission;
- Provide a resend cooldown with clear feedback;
- Do not allow unlimited resends.

### Push notifications

- Display the service name and sign-in context;
- Use number matching or transaction context when available;
- Make denying easy;
- Instruct users to deny if they did not initiate the request;
- Avoid pressuring wording such as “Approve immediately to prevent account lock”;
- Provide a way to report unwanted prompts.

### Factor fallback

Fallbacks must be defined by the assurance policy. Do not automatically downgrade to SMS/email just because a strong factor failed. If an alternative method is needed, explain why and apply appropriate risk controls.

## 8. Passkey usability

Passkeys reduce password typing and resist phishing thanks to relying-party-bound credentials. However, the experience must explain the action clearly and support multiple devices.

### Sign-in

- Use familiar labels such as “Sign in with a passkey”;
- Inform users they can use a registered device/security key;
- Invoke the platform/browser UI properly;
- Do not require users to understand WebAuthn, RP ID, or challenge terminology;
- Provide a safe fallback if a passkey is unavailable;
- Do not treat a platform prompt error as an incorrect password.

### Registration

- Explain the benefits and the device being used;
- Require sufficiently strong current authentication before adding a credential;
- Confirm a friendly device name without exposing sensitive metadata;
- Allow managing and deleting passkeys;
- Notify users when a new credential is added;
- Provide a recovery path that does not weaken security.

### Multiple devices

Users may have synced passkeys or device-bound passkeys. The UI should avoid claiming “this passkey is stored only on this device” unless the exact credential type is known. Provide credential management details based only on metadata the server actually possesses.

### Do not force passkeys in every situation

If a user is on an unsupported device or lacks a matching credential, offer a policy-approved alternative path. Do not create a fallback so weak that it nullifies the benefits of passkeys.

## 9. SSO and federation usability

Federated sign-in redirects users to another identity provider. The UI must help users understand which application they are leaving and where they are signing in.

### Button copy

Prefer specific labels:

- “Continue with work account”;
- “Sign in with Microsoft Entra ID” if that is the actual provider;
- “Sign in with organization account”.

Avoid generic buttons like “Continue” when multiple IdPs are present.

### Redirection

- Clearly state that the user will be redirected to their organization’s sign-in page;
- Use a verified domain/brand;
- Do not embed an IdP password form inside an untrusted WebView;
- Preserve transaction context and return to the right application;
- Handle cancellation, timeout, and state mismatch clearly;
- Do not display raw protocol errors or issuer URLs to users.

### Multiple organizations/tenants

If users must choose an organization, display recognizable and verifiable names. Do not let an arbitrary query parameter decide the tenant without server-side validation.

## 10. Account recovery and forgotten passwords

Recovery is often when users are stressed and impatient. The flow must be clear, consistent, and free of bypass paths.

### Recovery UX

- An easy-to-find “Forgot password?” link;
- Guidance for entering an identifier;
- Consistent messaging to prevent account enumeration;
- Explanation of link expiration and how to request a new link;
- Official support channels clearly stated;
- Guidance for lost MFA/passkeys;
- After recovery, confirm changes and prompt session review.

### Recovery security

- High-entropy, purpose-bound, short-lived, single-use tokens;
- GET requests must not automatically complete sensitive side effects where email scanners/prefetching pose a risk;
- Tokens must not be written to logs or analytics;
- Factor changes require appropriate assurance;
- Revoke old sessions/tokens according to policy;
- Send notifications via trusted channels;
- Do not use an email/phone suspected of compromise as sole proof.

### User guidance

Never ask users to send passwords, OTPs, or recovery codes to support. Support should not ask for secrets to verify an account; use identity proofing procedures and audited tickets.

## 11. Sessions, remember me, and trusted devices

Users want to avoid repeated logins, but long-lived sessions increase impact if a device or cookie is lost.

### Remember me

A “Keep me signed in” label should clearly explain what it means:

- May maintain the session on this device;
- Should not be enabled by default on shared devices;
- Can be signed out from the devices/sessions list;
- Certain sensitive actions still require re-verification.

Do not use non-expiring remember-me tokens or cookies without a rotation/revocation policy.

### Session visibility

Allow users to view:

- Signed-in devices or browsers;
- Most recent activity time;
- Current session;
- An action to sign out other devices;
- Understandable security details without displaying raw session IDs.

### Reauthentication

Require re-verification when:

- Changing passwords or MFA;
- Adding/removing passkeys;
- Changing recovery email/phone;
- Viewing or exporting sensitive data;
- Performing high-risk transactions;
- Changing permissions or account links.

Explain why re-verification is needed and which factors are accepted.

## 12. Risk-based login and step-up

Risk-based authentication can adjust verification levels based on context, but the UI must be transparent and avoid surprises.

### Signals that may be used

- New device or new browser;
- Unusual location/network;
- Credential failures prior to login;
- Recent account changes;
- Sensitive actions;
- Session age and authentication age;
- Risk signals from an IdP or device posture.

Signals must not be treated as standalone proof of identity. IP/geolocation can be inaccurate due to VPNs, roaming, or shared networks.

### Step-up UX

- State the action requiring additional verification;
- Do not force users to guess the reason;
- Show supported factors;
- Preserve unsubmitted work if safe to do so;
- Provide a timeout and a way to continue;
- Do not expose risk rules or internal detection details.

### Avoiding MFA fatigue

Do not ask users to approve challenges without a clear transaction. For push flows, provide context and a deny option; do not automatically send multiple prompts on retries.

## 13. Accessibility for login

Login is an essential function; users must be able to complete it using diverse interaction methods.

### Keyboard

- All inputs, buttons, and links reachable via Tab/Shift+Tab;
- Focus order follows reading and interaction order;
- Clear focus indicator;
- No keyboard traps;
- Enter/Space operate appropriately for each control type;
- Do not move focus unexpectedly while the user is typing.

### Screen reader

- Every input has an accessible name/label;
- Hints and errors are associated with the input;
- Loading/challenge states are announced;
- Error summaries can receive focus;
- Show/hide password toggle has a name and state;
- Do not convey state solely by color or icon;
- OTP fields are not read out as confusing fragments.

### Visual accessibility

- Text and control contrast meets applicable standards;
- Zoom/reflow does not hide buttons or inputs;
- Do not use color as the sole signal;
- Text is not clipped when font size increases;
- Focus is not obscured by sticky footers/dialogs;
- Error messages have clear placement and wording.

### Cognitive accessibility

- Short, direct instructions;
- Avoid internal jargon;
- Do not require memorizing codes or unnecessary steps;
- Preserve progress when possible;
- Allow reviewing the entered identifier;
- Use timeouts with warnings and reasonable extensions if policy permits.

### Motion and timing

Do not auto-advance screens too quickly. Users need time to read and act. If a challenge expires, warn before expiration when possible and allow requesting a new one.

## 14. Responsive and mobile usability

Mobile login must account for virtual keyboards, small screens, autofill, camera/passkey prompts, app switching, and unstable networks.

### Mobile forms

- Touch targets large enough to tap;
- Labels remain visible;
- Appropriate keyboard for the input type;
- Do not obscure the submit button;
- Do not require re-entering information unnecessarily;
- Allow paste and autofill;
- Support landscape mode/zoom;
- Avoid layout jumps when the keyboard or browser chrome appears.

### App switching

MFA or federation may switch the user to another authenticator/browser. Upon return:

- Restore transaction state safely;
- Retain the entered identifier if policy permits;
- Display the challenge status;
- Handle late or duplicate callbacks;
- Do not complete a transaction twice;
- Allow the user to cancel or retry.

### Weak networks

- Distinguish timeouts from credential failures;
- Display sending/submitting status;
- Prevent double-submission;
- Retry only when the operation has safe semantics;
- Do not resend OTPs or passwords endlessly;
- Retain non-sensitive form info when safe.

## 15. Localization and plain language

Authentication UX often uses terms with security implications. Literal machine translation can cause users to misunderstand an action.

### Content requiring localization

- Labels, buttons, and helper text;
- Error, recovery, and MFA instructions;
- Expirations and date/time formats;
- Authentication method names;
- Device and accessibility instructions;
- Sign-in/factor-change notifications;
- Support channels and policies.

### Principles

- Use common words and avoid technical jargon;
- Do not translate the same concept differently across screens;
- Do not concatenate strings following English grammar;
- Support text expansion;
- Do not assume date, phone number, or name formats;
- Do not use flag icons in place of language names;
- Test translations with real users.

### Wording examples

Instead of “Invalid authentication factor”, use “The verification code is incorrect or expired. Please check and try again.” Instead of “OIDC provider unavailable”, use “Your organization’s sign-in service is not responding right now. You can try again later.”

## 16. Privacy and trust signals

Users need to recognize they are signing in to the right application and that their data is handled responsibly.

### Useful trust signals

- Clear domain/app identity;
- Accurate organization/tenant name;
- HTTPS and platform-rendered browser security indicators;
- Notifications when a factor is added or sign-in occurs from a new device;
- Session and credential management page;
- Official support channels.

Do not draw fake padlock icons or claim “100% secure” to replace browser/OS trust indicators.

### Privacy

- Do not show full email/phone unnecessarily;
- Do not reveal account existence during recovery;
- Do not send sign-in details to analytics;
- Do not display sensitive claims on lock-screen notifications;
- Do not collect device fingerprints beyond stated purpose;
- Clearly state when redirecting to an external IdP;
- Provide privacy notices where appropriate without cluttering the login screen.

### Shared devices

On shared devices, avoid auto-saving identifiers or enabling remember-me. Provide a clear sign-out option and remind users to close their session when finished.

## 17. Performance and resilience

Login UX is affected by latency, dependency outages, and retry behavior.

### Clear states

- Idle;
- Submitting;
- Waiting for MFA/passkey;
- Redirecting to IdP;
- Success;
- Recoverable error;
- Service unavailable.

Buttons must prevent double-submission while a request is in flight. Loading states should not hang indefinitely; provide timeouts and clear retry paths.

### Safe retries

- Do not automatically retry password submissions endlessly;
- Do not generate multiple MFA challenges when the user clicks repeatedly;
- Do not resend an authorization request while an old transaction is still pending;
- For timeouts where it is unclear whether the server processed the request, check transaction status before creating a new transaction;
- Use backoff when a dependency is temporarily unavailable.

### Graceful degradation

If the passkey platform API fails, you may display a policy-approved alternative method. If the MFA provider has an outage, do not automatically skip MFA for high-assurance actions. If an IdP is unavailable, show a service-issue status instead of telling the user to change their password.

## 18. Usability telemetry and privacy

Measurement helps locate friction, but events must be minimized and must never contain credentials.

### Useful metrics

- Login completion rate;
- Time to complete;
- Abandonment by step;
- Error rate by reason family;
- Password reset initiation/completion;
- MFA challenge success/timeout/deny;
- Passkey availability and completion;
- SSO redirect success/failure;
- Recovery support contact rate;
- Login failures caused by service dependencies;
- Accessibility task completion.

### Suggested events

| Event | Minimal data |
| --- | --- |
| login.viewed | Flow ID, client, locale |
| login.method.selected | Method class, flow ID |
| login.submitted | Flow ID, method, outcome pending |
| login.completed | Flow ID, duration bucket, method |
| login.failed | Reason family, no raw credential |
| mfa.started | Factor type, flow reference |
| mfa.completed | Outcome, duration bucket |
| passkey.started | Platform class, browser/app version |
| passkey.completed | Outcome, flow reference |
| recovery.completed | Purpose, outcome, duration bucket |

### Do not collect

- Passwords, OTPs, recovery codes;
- Raw access/refresh/ID tokens;
- Session cookies;
- Full email/phone unless necessary;
- Sensitive claims;
- Raw WebAuthn assertions;
- Raw user form input.

Use pseudonymous flow references and aggregate metrics. Avoid high-cardinality labels like user ID/session ID in metric systems.

## 19. Usability testing and user research

You cannot conclude a login flow is usable from a UI review alone. You must observe users completing tasks.

### Task-based testing

Example tasks:

- Sign in using a password manager;
- Sign in using a passkey on a device with a credential;
- Use a security key or authenticator app;
- Complete SSO and return to the app;
- Recover a password;
- Change or delete a passkey;
- Sign out from another device;
- Handle an uninitiated MFA prompt;
- Complete login using a keyboard/screen reader.

### Observations

- Task completion rate;
- Time to complete;
- Number of entry errors;
- Number of back/forward navigations;
- Points where users get stuck;
- Rate of needing assistance;
- Comprehension of error messages;
- Ability to recognize domain/tenant;
- Ability to distinguish legitimate vs. unwanted MFA prompts.

### Participant diversity

Include new and experienced users, old/new devices, small screens, weak networks, keyboard-only users, and screen reader users. Do not test only with technical staff already familiar with the system.

### Moderation

Ask participants to think aloud while operating, but never ask them to use real passwords. Use test accounts, mock data, and an environment without access to production.

## 20. Common usability failures

| Design flaw | Impact | Improvement |
| --- | --- | --- |
| Placeholder as sole label | Users forget field purpose after typing | Persistent label and accessible name |
| Blocking paste | Hard for password managers/assistive tech | Allow paste and autofill |
| Disabling autocomplete | Users have to memorize passwords | Use proper autocomplete tokens |
| “Something went wrong” error | Users do not know the next step | Messages by reason family and action |
| Revealing email existence | Account enumeration | Consistent public responses |
| Contextless MFA prompt | Users easily approve by mistake | Show service/context and number matching |
| Hard-to-use multi-box OTP | Screen reader/paste issues | Single semantic input when appropriate |
| No passkey fallback | Users locked out of account | Policy-aligned fallback |
| Recovery via weak email only | MFA bypass | Independent recovery proof and audit |
| Abrupt session expiration | Lost work | Warnings and clear session expiry handling |
| Remember-me enabled by default | Shared-device risk | Clear option, not preselected |
| Error indicated only by color | Color-blind users miss it | Text/icon/ARIA |
| Focus lost after error | Keyboard users struggle to continue | Deliberate focus management |
| Unexplained redirect | Users suspect phishing | Clearly name IdP/organization |
| Infinite retries | Generates load and duplicate challenges | Timeout, backoff, transaction state |

## 21. Example login flow specification

An enterprise application supports passwords, passkeys, and SSO.

### Entry screen

- Heading: “Sign in to your account”;
- Identifier field: “Email or work account”;
- Primary action: “Continue”;
- Alternative: “Sign in with a passkey”;
- Enterprise option: “Sign in with organization account”;
- Recovery link: “Can’t access your account?”.

### Behavior

1. The user enters an identifier and selects Continue;
2. The server returns permitted methods for the account/tenant without revealing account existence via public responses;
3. If password flow, show the password field with `current-password` autocomplete;
4. If passkey flow, invoke the platform/browser API and display the system prompt;
5. If SSO, redirect via an external user-agent to the configured IdP;
6. If policy requires MFA/step-up, display context and factors;
7. On success, show signed-in status and route to an allowlisted destination;
8. On error, the message provides an appropriate next step;
9. Recovery and factor changes are handled in separate flows with corresponding assurance.

### Diagram

    flowchart TD
        A["Open sign-in"] --> B["Enter identifier or choose passkey"]
        B --> C{"Available method"}
        C -->|Password| D["Password form"]
        C -->|Passkey| E["Platform passkey prompt"]
        C -->|SSO| F["External identity provider"]
        D --> G["Verify credential"]
        E --> H["Verify WebAuthn assertion"]
        F --> I["Validate federation response"]
        G --> J{"Step-up required?"}
        H --> J
        I --> J
        J -->|Yes| K["MFA / step-up"]
        J -->|No| L["Create application session"]
        K --> L
        L --> M["Show success and safe destination"]

### Error states

- Invalid identifier format: guide user to fix the field;
- Invalid credentials: generic message, do not reveal account existence;
- Passkey unavailable: suggest alternative methods;
- MFA timeout: allow requesting a new challenge subject to cooldown;
- IdP unavailable: report a service issue;
- Rate limited: state wait time if policy permits;
- Session expired: direct to login and preserve a safe destination.

## 22. Acceptance test suite

| Case | How to test | Expected result |
| --- | --- | --- |
| Label semantics | Read form with screen reader | Every input has a clear label |
| Placeholder | Clear input content | Label remains visible |
| Keyboard order | Tab through entire form | Logical focus order |
| Focus indicator | Navigate with keyboard | Focus is always visible |
| Keyboard trap | Use Tab/Shift+Tab in dialogs | Can exit and return |
| Screen reader error | Submit form with errors | Errors announced and linked to fields |
| Contrast | Check text/controls | Meets applicable contrast standards |
| Zoom/reflow | Zoom to 200%/400% | No loss of primary functionality |
| Mobile keyboard | Open identifier/password | Appropriate keyboard, does not cover submit |
| Password manager | Autofill login | Username/password recognized |
| Paste password | Paste long password | Not blocked or truncated |
| Current password autocomplete | Inspect input | Uses `current-password` |
| New password autocomplete | Inspect reset form | Uses `new-password` |
| OTP autofill | Receive OTP on supported device | Can autofill/paste |
| Show password | Toggle visibility | Correct accessible name/state |
| Double submit | Click button multiple times | Does not create multiple login transactions |
| Wrong credential | Submit wrong password | Helpful message, no enumeration |
| Unknown account | Submit nonexistent identifier | Consistent public response |
| Rate limit | Too many attempts | Wait notice without leaking internal policy |
| MFA context | Send push challenge | User knows service and transaction |
| MFA deny | Reject uninitiated prompt | Clear guidance and appropriate event |
| MFA timeout | Let challenge expire | Can request again subject to cooldown |
| MFA outage | Provider unresponsive | Does not report wrong password or bypass MFA |
| Passkey available | Log in on device with passkey | Flow completes clearly |
| Passkey unavailable | Device lacks credential | Safe fallback displayed |
| Passkey registration | Add new credential | Reauthentication, confirmation, and audit |
| SSO redirect | Select organization | Domain/provider clearly shown |
| SSO cancel | User cancels at IdP | Returns to app with helpful message |
| SSO outage | IdP timeout | Service error, no protocol details leaked |
| Recovery enumeration | Test existing/nonexistent email | Consistent public response |
| Recovery scanner | Email scanner opens link | GET does not consume sensitive action |
| Recovery replay | Reuse consumed link | Rejected with safe guidance |
| Remember me | Log in on shared device | Not enabled by default |
| Session visibility | View devices/sessions | No raw session IDs exposed |
| Logout other sessions | Revoke other sessions | Sessions revoked within SLA |
| Step-up | Perform sensitive action | Appropriate factor required |
| Destination | Log in with unfamiliar return path | Redirects only to allowed destination |
| Localization | Switch locale | Wording and layout intact |
| Privacy | Inspect analytics/logs | No passwords, OTPs, or tokens |
| Network timeout | Drop network on submit | No infinite retries or duplicate challenges |
| App switching | Switch to authenticator and back | Transaction safely restored |
| Shared device | Log out and reopen app | No leftover old account info |
| User research | Observe tasks with diverse participants | Task completion and friction measured |

Testing must include real browsers/OSes, common password managers, screen readers, keyboard-only navigation, mobile apps, and external IdPs. Automated accessibility scans do not replace usability testing with users.

## 23. Login usability design checklist

- **User context:** Are user types, devices, tenants, languages, and tasks identified?
- **Flow:** Are success, cancel, timeout, recovery, and fallback paths covered?
- **Form:** Are labels, input types, autocomplete, and validation accurate?
- **Password:** Are password managers, paste, show/hide, and password length supported?
- **Errors:** Are messages helpful without disclosing account existence or secrets?
- **MFA:** Do challenges include context, cooldowns, deny options, and policy-compliant fallbacks?
- **Passkey:** Are registration/login/management and recovery clear?
- **SSO:** Are provider/domain, redirects, cancellations, and errors explained?
- **Recovery:** Are tokens purpose-bound, single-use, expiring, with notifications?
- **Session:** Are remember-me, timeouts, device visibility, logout, and reauthentication covered?
- **Risk-based:** Does step-up explain reasons and avoid MFA fatigue?
- **Accessibility:** Are keyboard, focus, screen reader, contrast, zoom, and timing addressed?
- **Mobile:** Are autofill, app switching, keyboards, network handling, and deep links supported?
- **Localization:** Are wording, date/time, layout, and text expansion handled?
- **Privacy:** Are identifiers/claims/tokens protected with minimal analytics?
- **Resilience:** Are loading, retry, timeout, and dependency outages distinguished?
- **Measurement:** Are completion, abandonment, duration, errors, and support contacts measured?
- **Testing:** Is usability testing conducted with diverse users and real devices?

### Self-check questions

1. Why cannot placeholders replace labels?
2. How do password managers and paste support both usability and security?
3. Why must login errors balance helpfulness with anti-account-enumeration?
4. What context does an MFA push need to reduce accidental approvals?
5. How should passkey UX handle a device without credentials?
6. Why must recovery be treated as part of login usability?
7. When is step-up needed and how should it be explained to users?
8. What accessibility checks must be run with keyboard and screen reader?
9. Why should MFA not be automatically skipped when a provider suffers an outage?
10. What metrics measure friction without collecting passwords or tokens?

## Conclusion

**Good login usability helps users complete authentication properly, understand what is happening, and recover from errors without sacrificing trust boundaries.** Designs must support password managers, passkeys, MFA, SSO, and recovery; error messages must be helpful without revealing account state; sessions and step-up must reflect risk. Accessibility, responsive behavior, localization, and privacy must be considered from the outset. Finally, measure task completion, abandonment, errors, and support burden with minimal telemetry, then test across diverse browsers, devices, and users. A login flow is truly usable only when legitimate users can complete it, users facing issues have clear support paths, and attackers gain no new bypass routes.
