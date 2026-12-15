# Minimizing Personal Data in Messages and URLs

## Goals and context

Within the **Registration and Recovery** chapter, Keycloak handles flows rich in sensitive data: registration, email verification, forgot password, changing contact addresses, and resuming login after an action. Messages and URLs help users complete those steps, yet can also leak email addresses, account existence, tenants, or links carrying authority to execute actions.

Minimizing personal data does not mean stripping all information from the UI. The goal is giving the right data to the right person at the right step, while avoiding placing data where it gets copied widely—such as browser history, access logs, analytics, email subjects, and support screenshots.

This lesson applies to Keycloak as a centralized identity management platform using OIDC/SAML, multiple realms, and multiple applications. Content is independent of specific programming languages or frameworks.

After this lesson, learners can:

- Distinguish protocol-required data from personal data added by applications.
- Design notices that do not accidentally confirm account existence or sensitive account status.
- Spot leak paths across URLs, tokens, callbacks, logs, and third-party services.
- Reduce data exposure in emails, auth screens, claims, and protocol attributes.
- Test end-to-end across Keycloak, proxies, applications, and operational tools.

## 1. Identify data needing protection

Email addresses, phone numbers, and full names are obvious personal data. In identity systems, many technical values also link back to an individual.

| Data group | Examples | Why minimize |
|---|---|---|
| Direct identifiers | Email, full name, phone number | Directly identifies or contacts the user |
| Account identifiers | User ID, `sub`, username | Can correlate activities of the same person |
| Organizational data | Realm, tenant, group, corporate IdP name | Can disclose employer or memberships |
| Account status | Registered, locked, password change required, unverified email | Aids account enumeration and phishing pretexts |
| Auth artifacts | Action token, authorization code, session identifier | Can enable continuing or executing sensitive flows |
| Behavioral context | Login time, IP, device, recovery actions | Describes activity and can identify users when combined |

A random `sub` contains no name yet remains a durable correlation identifier within a system scope. Replacing data with an ID does not automatically make it anonymous.

Similarly, hashing an email with an unkeyed hash is not reliable anonymization. Email spaces can be guessed and identical hashes link multiple records. When controlled correlation IDs are needed, design purpose, scope, access control, and generation method deliberately rather than assuming any hashed string is safe to publish.

## 2. Principle: show only the data needed for the current step

For each data field, ask four questions:

1. Does the recipient of this notice genuinely need to see this value?
2. Has the system authenticated the recipient and verified permission to view it?
3. Does the value need to appear in a URL, or can it stay server-side?
4. Once this step ends, where else is the data retained and for how long?

For instance, prior to authentication, someone requesting forgot password does not need to know whether an account exists. Once a user has logged into the right account and requests an email change, showing a partially masked target address helps catch typos. Two screens have different purposes and trust levels, so they need different detail levels.

Look beyond main page text. Information can surface in page titles, `document.title`, toast banners, error messages, tooltips, HTML attributes, email preview snippets, and downloaded filenames.

## 3. Design notices for unauthenticated users

### 3.1. Avoid confirming account existence

A message like "This email is not registered" in forgot password turns into an account lookup tool. Attackers simply test a list of addresses to learn who uses the service.

Better wording for a public entry point:

```text
If the information matches an eligible account,
you will receive next steps through your registered channel.
```

The message must reflect actual workflow behavior. Never claim an email was sent when the mail service clearly failed, yet avoid revealing an individual account's lookup outcome to unauthenticated callers. General service errors or retry guidance can be shown without exposing status for a specific email.

### 3.2. Check signals beyond wording

Two processing branches with identical text can still differ in:

- HTTP status codes or response formats.
- Redirects to different pages.
- Response length or supplementary messages.
- Noticeably different processing durations.
- Resend, CAPTCHA, or rate-limit behavior per branch.

Evaluate these signals on live flows. Do not promise identical execution times in every scenario, yet eliminate obvious self-inflicted differences and layer rate limiting, monitoring, and abuse controls.

Default behaviors also vary across Keycloak versions, authentication flows, themes, and extensions. Do not conclude that editing one message bundle eliminates all enumeration risks.

### 3.3. Distinguish syntax checks from account-status checks

| Case | Potentially appropriate notice | Data to avoid |
|---|---|---|
| Malformed email | "Please check your email format." | No need to look up or announce account existence |
| Forgot-password request | Generic notice for syntactically valid input | "This account is an admin" or "email does not exist" |
| Failed login | Non-differentiating notice | Publicly distinguishing wrong password, locked account, or nonexistent user |
| Verification resend from public entry | Limited-information response | Full address, verification state, and login counts |
| Duplicate identifier at registration | Follow product policy and flow capability | Never add details about account owner or their login methods |

Registration can present tension between UX and anti-enumeration. Define clear policy, inspect duplicate email/username branches, and omit unnecessary extras like owner name, linked IdP, or registration date. A generic forgot-password message does not fix enumeration on the registration path.

## 4. Notices after authentication

After authentication and authorization checks, extra context can help users act accurately. Even then, expose the minimum data necessary.

Example email-verification waiting screen:

```text
Check inbox l***@example.net to complete verification.
You can edit the address if you entered it by mistake.
```

Masked addresses help when the user just entered an address and wants to confirm the target. Never expose masked addresses to arbitrary callers entering a username on an unauthenticated screen. Masking never replaces authorization checks.

Masking patterns also have limits. `a***@small-company.example` can single out one person in a tiny group. Domains reveal organizations, and character counts add clues. Choose display granularity per context instead of applying one rigid mask across every screen.

Never put another account's information into error messages to explain conflicts. When a user tries changing to an already-used email, the UI must not return the current holder's name, user ID, roles, or status.

## 5. Why URLs are prime leak points

URLs get copied across many places outside the current page:

```mermaid
flowchart TD
    A[URL containing data] --> B[Browser history and sync]
    A --> C[Proxy and application access logs]
    A --> D[Analytics, APM, error reports]
    A --> E[Screenshots and support tickets]
    A --> F[Referer per browser policy]
    A --> G[Email link scanners or rewriters]
```

Data in paths can leak too, not only query strings. For example, `/recover/lan@example.net` still places the email in the path. Fragments after `#` are normally excluded from HTTP requests to the server, yet remain readable by page JavaScript, saved in history, and captured by client-side tools. Moving data from query to fragment therefore does not solve the whole problem.

HTTPS protects URLs in transit between compliant endpoints, yet receiving servers, TLS-terminating reverse proxies, and authorized tooling still see full URLs. HTTPS does not scrub URLs from access logs or screenshots.

### Application anti-patterns to avoid

```text
/recovery?email=lan@example.net&fullName=Nguyen%20Thi%20Lan
/verify?userId=12345&department=Finance&role=admin
/auth-result?email=lan@example.net&status=disabled
```

Those details rarely belong in URLs. Business state can live server-side, referenced by an unpredictable, time-limited opaque token bound to the proper session/context.

Reference tokens must also be protected. If knowing the code alone lets someone read data or act, it is a capability secret—not harmless text for every log.

## 6. Do not break protocols while minimizing data

OIDC/OAuth and SAML require certain parameters in the front channel. The goal is cutting arbitrary custom data and protecting sensitive parameters, never blindly deleting standard protocol fields.

### 6.1. For OIDC

| Parameter/value | How to treat |
|---|---|
| `login_hint` | May contain email or username; omit when unnecessary, keep out of analytics/logs |
| `state` | Use an unpredictable value to bind transactions and block attacks per design; never stuff full user profiles inside |
| `nonce` | Serves flow transaction/token binding; never use as personal-data storage |
| `redirect_uri` | Use registered, controlled URIs; never embed emails or profile attributes in callback URIs |
| Authorization `code` | Sensitive, short-lived; avoid logging and process per protocol with PKCE where applicable |
| `id_token_hint` | May hold JWT with personal claims; use only when needed and inspect transport handling |
| `error_description` | Never put profile details, internal queries, or other users' data into error messages |

A signed `state` remains readable if merely Base64-encoded or using an unencrypted JWS. Signatures protect integrity, not confidentiality. Keeping state server-side behind an opaque reference usually cuts browser-exposed data.

If using self-contained state, assess confidentiality, expiration, session binding, replayability, and log exposure. Checking signature validity alone is not enough.

### 6.2. For SAML

`SAMLResponse` can contain assertions and personal attributes. Base64 is not encryption. Using HTTP POST binding also does not guarantee data won't be captured by debug tools, body-logging proxies, or browser extensions.

`RelayState` should be a flow-appropriate reference, never a JSON blob carrying full name, email, and permissions. Attributes sent to a service provider must match actual needs; avoid shipping all groups or profile fields simply because a template exists.

SAML signatures protect integrity and source authenticity per configuration; assertion encryption is a separate mechanism when the model requires it and both sides support it. Never equate "signed" with "unreadable."

### 6.3. Front-channel reduction mechanisms

Some protocols/versions offer back-channel mechanisms or alternative response modes. Adopt them only when supported by both Keycloak and the client, properly configured, and tested against CSRF, cookie, and redirect requirements.

Never blindly switch every callback from query to POST and declare the job finished. POST reduces certain URL leaks, yet bodies can still be logged; cookie policies and client callback handling also change.

## 7. Action tokens in email links

Verification or recovery links may carry an action token. Depending on type and version, tokens may embed identifiers or action context. Never assume a long opaque-looking string is encrypted.

For JWS-formatted JWTs, the payload can usually be decoded without the signing key. Never paste real tokens into public decoders to inspect them. To examine structure, use test accounts and appropriate local tools.

Example sanitized representation for operational support:

```text
GET /realms/{realm}/login-actions/action-token
    ?key=[REDACTED]
    &client_id=learning-web
```

This example shows log redaction only, not a URL for users to open. Real tokens must stay intact for Keycloak to process. Never strip claims or edit query parameters inside signed links to "hide email," as doing so breaks verification or alters security bindings.

If built-in tokens carry data policy forbids in the front channel, evaluate supported architecture or extension options. Any solution must preserve account binding, purpose, lifespan, and single-use state. Swapping a token for a short ID still demands a protected state store.

Essential practices:

- Bound lifespans to the exact action type and risk model.
- Test post-completion behavior, post-resend behavior, and opening in another session.
- Never leak tokens into analytics, support chats, or unnecessary click trackers.
- Never use action links as URLs for images, pixels, or auto-loaded assets.
- Minimize third parties handling email bodies and links.

## 8. Minimize data inside emails and notifications

Emails expose multiple surfaces: sender display name, subject, preview snippet, body, signature, hidden HTML, and headers. A subject like "Password reset for admin account lan@example.net in tenant X" leaks details right on a lock screen.

Action emails typically need only service name and purpose:

```text
Subject: Confirm your request on Learning Portal

There is a request regarding your account.
Open the link below if you initiated this request.
This link has a limited lifetime. Do not share this link.
```

Purpose specificity should prevent confusion without excess detail. Saying "Verify email address" or "Reset password" works without adding roles, groups, full addresses, or internal metadata.

When customizing Keycloak email themes:

- Use only attributes genuinely needed for content.
- Check all translations, as one locale may inadvertently reveal more than another.
- Escape data by context; never insert user input unescaped into HTML or URLs.
- Omit user IDs, emails, or tokens from image and tracking URLs.
- Inspect plain-text and HTML variants, including hidden preview text.

An email delivered to the right address can still be forwarded, viewed on a shared device, or accessed via mail moderation systems. Minimizing message content limits damage in those cases.

## 9. Minimize data delivered to clients

The issue goes beyond URLs. If clients receive more claims than needed and then put whole tokens or profiles into URLs, frontend logs, or error notices, exposure spreads.

For OIDC, audit client scopes, protocol mappers, and issuance targets—ID token, access token, or UserInfo—per configuration capabilities. Scopes like `profile` or `email` should not be requested by habit if unneeded.

However, dropping a scope from the request may not strip every claim if default client scopes or other mappers remain on the realm/client. Inspect actual tokens and responses using test users.

Example need segmentation:

| Application | Data potentially needed | Data needing separate justification before sending |
|---|---|---|
| Logged-in content viewer | Stable identifier, content access permissions | Email, phone number, full group list |
| Contact management page | Email and purpose-specific verification state | Auth history, device details |
| Grading service | Identifier linking submissions and relevant permissions | Full name if grading anonymously, contact address |
| Admin portal | Attributes required for authorized operations | All attributes of all users by default |

Applications still need sufficient data for business logic and authorization. Cutting claims never means skipping authorization checks or inferring roles from email. Roles/groups must be supplied and consumed under clear contracts where required.

Never pass access tokens in API query strings. Use the token transport required by the protocol and API—typically the `Authorization` header for bearer tokens—and keep headers out of logs. For token parameters mandated by another protocol, follow supported mechanisms rather than improvising.

## 10. Clean up callbacks and minimize third-party dependencies

Callback pages typically receive authorization codes, state, or other protocol values. Loading analytics and third-party scripts before processing allows those scripts to read URLs and exfiltrate data.

A sound pattern:

1. Callbacks run on a trusted component with minimal dependencies.
2. That component validates state, protocol constraints, and exchanges codes per flow.
3. Session data is persisted securely.
4. The user redirects to a clean URL free of codes or profile attributes.
5. Only afterward are non-auth features loaded.

If a client handles callbacks in the browser, preserve the protocol library's handling sequence and strip the URL once verification data is captured. Never wipe `state` or `code` before the responsible handler consumes them.

Cleaning URLs via redirect or `history.replaceState` applies only from that point onward. It does not erase query strings already captured in proxy access logs or earlier scripts.

Additional safeguards:

- Suitable `Referrer-Policy`, considering `no-referrer` on sensitive pages if flow-compatible.
- CSP restricting resource origins and script execution on the page.
- Proper cache controls on sensitive responses to keep personal data out of shared caches.
- Keep callback pages free of ad scripts and heavy trackers.
- Review service worker and app-level caching if present.

Never rely blindly on browser defaults for `Referer`. Behavior varies with page policies, navigation types, and running scripts. Test header/cookie changes to ensure they neither break OIDC/SAML nor introduce other security bugs.

## 11. Logs, APMs, and support tools

### 11.1. Prefer allowlisting what may be logged

Masking only the `password` field is insufficient. URLs can hold `key`, `code`, `state`, `login_hint`, `id_token_hint`, `access_token`, `SAMLResponse`, `RelayState`, and flow-specific parameters. The real list depends on version, apps, and extensions.

A stronger approach defines allowed fields per endpoint category and verifies outputs. For sensitive URLs, logging the route pattern, result code, duration, and correlation ID often suffices.

```json
{
  "route": "/realms/{realm}/login-actions/{action}",
  "result": "completed",
  "correlation_id": "flow-example-001",
  "duration_ms": 180
}
```

This is an illustrative observability schema, not Keycloak's default log. Even real realm names or correlation IDs require access scoping, as they can link user activities.

### 11.2. Inspect every layer

Data can be captured by:

- Load balancers, reverse proxies, WAFs, or CDNs.
- Keycloak, custom authentication flows, and event listeners.
- Application backends/SDKs handling callbacks.
- APMs, error trackers, session replay, and analytics.
- Support tools, clipboards, screenshots, or screen recordings.

Backend filtering does not sanitize upstream proxy logs. An error tracker may attach full URLs, request bodies, and app state even when a log call emits only an error code.

Be especially careful with session replay on authentication and recovery pages. Masking password inputs does not stop capture of emails in page text, URLs, or DOM nodes. Exclude sensitive pages and fields per tool capabilities, then verify what actually gets transmitted.

### 11.3. Support and retention

Instruct users not to paste raw recovery links into tickets. Use timestamps, request IDs, or masked info for initial triage. When screenshots are unavoidable, require masking tokens and unnecessary data.

Enforce access controls and purpose-based retention on logs. Events needed for short-term troubleshooting rarely need indefinite storage alongside full URLs. If logs already captured tokens, remediate the stored data and impact scope rather than only fixing config going forward.

## 12. Notes on multiple realms and identity providers

Realm or IdP names may reveal organizations, units, or tenants. These values are often legitimate parts of architecture and cannot always be hidden. Still, avoid embedding person names, emails, or internal metadata into realm names, client IDs, or paths unnecessarily.

When routing users to external IdPs, inspect what travels in URLs and what the IdP logs. A `login_hint` pre-filling email may be a deliberate UX choice, yet weigh transferring data to recipients and avoid logging it unnecessarily.

Claims and error messages returned by IdPs may be rendered by Keycloak or apps. Never surface raw external errors containing identifiers, group details, or config info. Keep internal error codes needed for lookup while showing appropriate user messages.

Across multiple realms, audit themes, message bundles, client scopes, and callbacks per config group. Minimized data in one realm does not prove other realms follow the same policy.

## 13. Scenario-based testing

These scenarios guide implementation testing; they do not guarantee every Keycloak release ships identical built-in controls.

### Notices and account enumeration

- Enter existing and non-existing emails in forgot password; compare wording, status codes, and redirects.
- Test unverified, disabled, and external-IdP accounts; check for overly detailed state disclosure.
- Test duplicate username/email registration and resend flows.
- Test all translations and themes, including messages from custom components.
- Verify unauthenticated callers cannot retrieve masked addresses of arbitrary accounts.

### URLs and protocol flows

- Inspect URLs at every step using test accounts; flag personal data and tokens.
- Verify `state`, `RelayState`, redirect URIs, and hints carry no extra profile data.
- Verify callbacks load no third-party tools before handling sensitive data.
- Test disallowed redirects and malformed IdP error payloads.
- Test opening action links across browsers, sessions, and post-completion.

### Data copies

- Search for test data across access logs, APMs, error trackers, analytics, and session replay.
- Check whether link rewriters and email trackers receive token-bearing URLs.
- Check email subjects, previews, hidden HTML, and remote images.
- Test support workflows to ensure tickets do not capture full links by default.
- Inspect browser cache and history after flow completion.

Use easily recognizable test data, such as a dedicated test-only address. Never use production tokens or real people's data to test public analytics tools.

## 14. Improvement example for a learning portal

A learning portal uses Keycloak with a callback URL like:

```text
/auth/callback?code=...&state=...
```

Before improvement, the app stuffed the entire user object into `state`, loaded analytics as soon as the callback opened, and logged full URLs into an error tracker. Password-reset emails also put full emails and tenant names in the subject line.

Improved design:

1. `state` is an unpredictable transaction code properly bound to the flow; needed navigation data stays on the trusted side per design.
2. Callbacks execute protocol handling only and redirect users to clean URLs before loading non-auth tools.
3. Proxies and apps strip queries on sensitive endpoints; APMs capture neither tokens nor out-of-scope profiles.
4. Forgot-password notices never disclose whether an account exists.
5. Authenticated screens show only partial addresses when helping users confirm send targets.
6. Emails use clear purpose-driven subjects without roles, groups, or unnecessary identifiers.
7. Client scopes and mappers are audited so apps receive only business-needed data.
8. Support triages via correlation IDs rather than requesting raw links.

These steps cut duplicate copies and exposed surfaces while keeping required protocol parameters and enough user clarity to finish operations.

## 15. Key principles to remember

- Notices should disclose proportionally to authentication and authorization; even masked addresses can identify individuals.
- URLs are widely copied data. Never place user profiles into paths, queries, fragments, `state`, or `RelayState` merely for convenience.
- Base64 and signatures do not encrypt contents. Long tokens can remain readable and carry authority to act.
- Preserve OIDC/SAML semantics while minimizing data; never strip or alter security parameters arbitrarily.
- Cleaning callback URLs does not replace log filtering and blocking early capture.
- Emails, themes, mappers, proxies, APMs, and support workflows all shape the data exposure footprint.
- Testing live flows with test markers confirms every minimization layer works in concert.