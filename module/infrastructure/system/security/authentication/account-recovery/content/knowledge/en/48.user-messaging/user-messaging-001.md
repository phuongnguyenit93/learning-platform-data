# Generic recovery response

## 1. What does a generic recovery response protect?

A **generic recovery response** is a public response that does not disclose whether an identifier matches an account, what state the account is in, or which authentication methods are configured.

The initial requester could be the account owner, someone who mistyped an address, or an attacker enumerating a list of users. The system cannot yet treat knowing an email address or username as proof of ownership.

For example, a recovery page might display:

> Your request has been received. If the information matches an eligible account, you will receive instructions through your configured recovery channel. If you no longer have access to that channel, select Recovery Support.

This message confirms receipt of the request according to the service contract. It does not assert that an account exists, that a message has been sent, or that the requester is authorized to change a password, MFA, or passkey.

OWASP recommends using consistent messages for existing and non-existing accounts in forgot-password functionality, while avoiding processing time differences that leak lookup results. [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

The goal is to help a legitimate user know the next step, while an unverified party receives no additional private account information.

## 2. Why fixing the message text alone is not enough

Suppose the UI always displays “Please check recovery instructions”, but the API returns:

```text
Email with an account:    HTTP 200
Email without an account: HTTP 404
```

UI users might not see a difference. A program calling the API can still distinguish them by status code.

OWASP describes information leaked through response content, HTTP codes, URLs, and timing as discrepancies that can aid account enumeration. [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html).

In the illustrative design of this lesson, the public contract is examined across multiple layers:

| Observable component | Information disclosure example | Design approach |
| --- | --- | --- |
| Displayed content | “Account does not exist” | Conditional acknowledgment message |
| Status code | Returning 404 only when lookup finds no result | Same acknowledgment outcome for the same type of public request |
| JSON | Including `accountExists: true` | Do not return internal lookup results |
| Header | Including `X-Recovery-Channel: email` only for real accounts | Do not place account configuration in public headers |
| Redirect | Redirecting to another page if an account exists | Use the same display step at the unverified boundary |
| Cookie | Setting a cookie carrying account ID only when a user is found | Separate the intake context from an authenticated session |
| Timing | Non-existent accounts return immediately | Do not place lookup branches with noticeable differences on the response path |
| UI | Showing a “Resend” button only for real accounts | Control state according to the public contract |
| Secondary endpoint | Progress API reports “Account not found” | Maintain the same security boundary across related APIs |

Not every system response needs to be identical in all situations. What must be avoided are differences that depend on account information that is not yet permitted to be disclosed.

For example, a malformed JSON error and a valid request may have different statuses. That difference stems from the data the sender provided, not from the account lookup result.

## 3. Defining the boundary between public and verified

What information can be disclosed depends on the evidence and permissions of the current context.

| Context | Can guide on | Cannot be automatically disclosed or granted |
| --- | --- | --- |
| Only email or username entered | General next steps, checking entered info, support path | Account existence, owner name, MFA type |
| Has an intake reference code | Reference for support if designed securely | Account lookup result or permission to reset credentials |
| Completed a challenge | Next step permitted by policy | All account information and permissions |
| Appropriately verified for an operation | Details needed to complete that exact operation | Other changes outside the approved scope |
| Logged-in session with appropriate permissions | Account management guidance per permissions and authentication recency | Bypassing re-authentication for all sensitive actions |

A token sent via email might allow proceeding in a product-supported password reset flow. That does not automatically authorize removing MFA or changing a recovery address.

For accounts with multiple methods, a public page should not return a list pulled from the real configuration such as:

```json
{
  "accountExists": true,
  "hasTotp": true,
  "hasPasskey": false,
  "recoveryPhone": "***1234"
}
```

Masking part of a phone number still leaks information that exists only in the account profile. Masking does not replace the decision of whether the viewer is authorized to know that data.

After a qualifying verification step, the product may display specific options within the scope of granted permissions. This permission is enforced by the server; the fact that the UI navigated to a different screen is not proof of verification.

## 4. Writing generic content with clear guidance

A message template should have three parts:

1. **What the system actually did:** received the request if intake succeeded.
2. **Condition for the next step:** instructions are sent or provided when the information and policy qualify.
3. **What the user can do:** check the entered info, check the contact channel, or choose a support path.

### 4.1. Examples by screen type

| Screen | Illustrative content |
| --- | --- |
| Request by email address | “If this address matches an eligible account, you will receive recovery instructions. Please check your inbox and spam folder.” |
| Recovery when MFA or device is lost | “Your request has been received. Continue following the instructions sent through your configured channel. If you no longer have access to that channel, select Recovery Support.” |
| After a resend request is received | “Your resend request has been received. Instructions will be provided if the request meets the criteria.” |
| Unable to accept due to service issue | “Unable to accept your request right now. Please try again later.” |
| Invalid email format | “Please enter a validly formatted email address.” |

Wording may vary by the channel the user actively selected or by the public form type. It must not vary based on whether the looked-up account has email, SMS, TOTP, or passkey.

### 4.2. Phrases to avoid at the unverified step

- “This email is not registered.”
- “We sent a code to the number ending in 1234.”
- “Your account is locked due to high risk.”
- “This account only signs in with SSO.”
- “You have TOTP enabled but no passkey.”
- “Link sent successfully” when the system has only accepted the job.

A phrase like “If the information matches…” protects the lookup result. It still needs to be paired with specific enough guidance so the user is not left retrying indefinitely.

### 4.3. Helping users who mistype without confirming the account

The UI can allow editing the entered information, explain accepted formats, and provide instructions to check the inbox. That is assistance based on user-supplied data.

There is no need to confirm that an address exists in order to remind users to check for typos. If echoing input back, output must be properly encoded, and storing sensitive information in URLs, analytics, or browser logs should be restricted.

## 5. Designing the API contract for the intake step

A hypothetical API might receive a request:

```http
POST /account-recovery/requests
Content-Type: application/json

{
  "identifier": "lan@example.test",
  "purpose": "RESET_PASSWORD",
  "locale": "vi"
}
```

If a valid request is accepted for processing, the API returns:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json; charset=utf-8
Cache-Control: no-store

{
  "code": "RECOVERY_REQUEST_RECEIVED",
  "message": "If the information matches an eligible account, you will receive recovery instructions."
}
```

For the same type of valid request and same public context, the intake response does not change depending on whether the identifier matches an account.

Per RFC 9110, `202 Accepted` indicates that the request has been accepted for processing, but processing has not been completed. It does not guarantee that subsequent actions will occur. [RFC 9110, Section 15.3.3](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.3.3).

Therefore, do not use `202` to say “recovery succeeded”, “email sent”, or “identity verified”. A product may choose another HTTP contract fitting its architecture; the key is accurate semantics and not branching on account information not yet permitted for public disclosure.

### 5.1. Fields to exclude from the public boundary

```text
accountExists
accountId
accountStatus
recoveryEligible
registeredChannels
maskedStoredEmail
maskedStoredPhone
mfaEnabled
passkeyCount
internalRiskReason
notificationDeliveryResult
```

A response code like `RECOVERY_REQUEST_RECEIVED` describes the intake state. A code like `USER_NOT_FOUND` describes an internal lookup result.

If a reference code is needed for support, it is generated for every accepted request under the same rule, without containing or encoding information from which an account ID can be inferred. A reference code does not equate to permission to access an account profile.

### 5.2. Which errors may differ from the intake response?

In the illustrative design:

| Condition | Possible public response | Security condition |
| --- | --- | --- |
| Malformed JSON or missing required field | 400 with input correction guidance | No account lookup needed to determine |
| Unsupported identifier format | Clear input error per contract | Rule does not depend on account data |
| Request exceeds public source rate limit | Rate-limit response such as 429 | Must not appear only for real accounts |
| Required anti-automation challenge not completed | Guidance to complete the challenge | Display rule does not reveal account state |
| System cannot accept the request | Generic service error, possibly 503 where appropriate | Do not turn a single account's error into a distinct signal |
| Account does not exist, is disabled, or has no self-service path | Generic intake response once request is accepted | Handled separately on the server side |

There is no need to force every error into a 200. A generic response must be truthful about whether the system accepted the request.

If recording the request fails before acceptance, displaying “received” will leave a real user waiting for instructions that will never be processed. Intake errors should be handled uniformly before the secret lookup branch.

## 6. Decoupling the intake path from account-dependent work

An illustrative architecture accepts the request first, then lets an internal worker handle lookup and notification.

```mermaid
flowchart TD
    A[User submits information] --> B[Syntax validation and public controls]
    B --> C{Can accept durably?}
    C -->|No| D[Generic intake error response]
    C -->|Yes| E[Store request under same contract]
    E --> F[Return generic intake response]
    E --> G[Internal worker processes]
    G --> H[Lookup, eligibility check, and send limits]
    H --> I{Permitted to provide instructions?}
    I -->|Yes| J[Send or provide via approved channel]
    I -->|No| K[Record minimal internal outcome]
```

Pseudocode for the intake path:

```text
receiveRecoveryRequest(input, requestContext):
    normalized = validatePublicInput(input)
    enforcePublicRequestControls(requestContext, normalized)
    command = createRecoveryCommand(normalized, requestContext)
    acceptanceStore.acceptDurably(command)
    return genericAcknowledgment()
```

In this model, `acceptDurably` returns success only when the request has been recorded durably enough per the contract. It is not a promise that an email or SMS has reached the recipient.

The internal worker may execute:

```text
processRecoveryCommand(command):
    account = resolveAccountWithinScope(command.identifier)

    if account is absent:
        recordInternalOutcomeWithoutSensitivePayload()
        finish

    if selfServiceRecoveryIsNotAllowed(account, command.purpose):
        recordInternalOutcomeWithoutPublicDisclosure()
        finish

    if notificationSuppressedByInternalPolicy(account, command):
        recordSuppression()
        finish

    arrangeApprovedRecoveryInstructions(account, command)
```

Internal branches may differ because real business logic differs. The design avoids returning the outcome or specific completion timing of those branches back to an unverified party.

### 6.1. Do not merely offload email sending asynchronously

If the API still looks up the account synchronously, returns immediately when there is no account, and enqueues only when one exists, response timing can still differ.

In the illustrative architecture, every valid input is accepted along the same path before lookup. This cost must be managed via input size limits, capacity, rate limits, retention periods, and anti-abuse mechanisms.

Shared infrastructure must also be examined. Backpressure, caches, shards, or account-dependent routing paths can reintroduce differences into the intake path. Using a queue does not by itself prove the entire system is free of leak channels.

### 6.2. Do not promise strictly equal response times

Network latency and system load always fluctuate. The design goal is to avoid systematic, exploitable differences derived from account state.

Adding a fixed sleep only to the “non-existent” branch can still create distinguishable patterns under load. Adding random noise also does not automatically eliminate baseline differences when a caller makes many observations.

Prioritize removing secret-dependent work from the response path, using consistent rules, and observing latency distributions under appropriate operating conditions. Do not treat a single call with close timings as sufficient proof of consistency.

## 7. Rate-limiting requests without creating a new enumeration oracle

A generic response does not replace abuse controls. An attacker can still flood the system or send repeated requests to harass an account owner.

Two layers can be separated:

### Public layer

This layer applies rules explainable from the request or source, such as source rate limits, payload size, and anti-automation challenges.

A message like “You have sent too many requests from this source” should not appear only when the identifier resolves to an account. If a challenge appears only for real accounts, the challenge itself becomes an account confirmation signal.

### Internal account or channel layer

This layer controls the number of instruction deliveries and actual actions. A request may be accepted while notification delivery is coalesced or temporarily suppressed by policy.

Do not return remaining send counts, the timestamp of the last email, or account rate-limit status to an unverified party. Those values can disclose another person's activity.

All identifiers and rate-limit keys must be processed according to the system's identity resolution rules. Do not arbitrarily alter addresses by stripping dots, substituting domains, or applying one provider's specific rules to all addresses.

A public request should also not automatically lock an account or revoke all sessions just to enforce a limit. Request rate limiting and changing an account's security state are two actions requiring different permissions and grounds.

## 8. Maintaining the principle at resend and request tracking steps

A safe initial message can be undermined by the next endpoint.

### 8.1. Resending instructions

For example, the first API returns a generic response, but the resend button calls another API and receives:

```text
Account exists:         "Code resent"
Account does not exist: "Request does not exist"
```

The account enumeration channel still exists. The resend step must preserve the same public boundary and not disclose lookup results or notification delivery status.

A countdown timer in the UI can start based on the time of the request the user just submitted and public configuration. Do not use the account's actual last send timestamp as public data.

Do not invalidate every valid link or corrupt a verified record just because an outsider repeatedly requests resends. Token lifecycle and anti-abuse policies must be designed to limit disruptive impact.

### 8.2. Reference codes and progress APIs

If there is a reference code, it describes an accepted request under the same rule. Do not issue a code only when an account is found.

A public API should not turn that code into read access for statuses like:

```text
ACCOUNT_NOT_FOUND
ACCOUNT_DISABLED
SMS_SENT_TO_REGISTERED_PHONE
RECOVERY_BLOCKED_HIGH_RISK
```

Even differences in “processing completed” timing can reflect internal branches. It may be appropriate to display only a generic accepted status and next instructions at the unverified step, rather than exposing detailed worker progress.

A code used to communicate with support is not itself proof of ownership. Support staff still need a verification process before providing private information or making changes.

## 9. Designing the experience for real users

Generic messages should not leave users stuck.

### 9.1. Providing actionable paths

The response page can include actions:

- Go back to edit the entered email or username.
- View instructions for checking inbox, spam, or the actively selected channel.
- Resend according to public rules.
- Select support when the recovery channel is no longer accessible.
- Return to sign-in if an active authentication method is still available.

These options can appear consistently without disclosing whether the account exists or which methods are registered.

If the service publishes an expected wait time, that time should reflect operational capacity and the public workflow type. Do not promise a message will arrive in a fixed number of seconds when the system does not control final delivery.

### 9.2. Aligning web, mobile apps, and APIs

A web app showing a generic message while a mobile app shows “User not found” still leaks the same data. Clients should use consistent business codes and public contracts.

Do not load internal fields into JavaScript and merely hide them with CSS. API responses, page initialization data, and debug errors remain observable.

Locale can be taken from the requester's selection or public context. If a page automatically switches to the language stored in the account only when an account is found, that change can become a side channel.

### 9.3. Accessibility

Post-submit messages must appear in an easy-to-find location and be discoverable by assistive technologies, such as an appropriate status region on the web. Users should not have to infer the outcome from color or a single icon.

A temporarily disabled resend button needs a clear explanation and state. This must be based on public rules, not inadvertently creating two different experiences based on lookup results.

Text should be concise, avoid blaming the user, and clearly state available actions. Details about queues, risk codes, or account categorization belong to internal operations and do not need to be included in user messages.

## 10. Notifications over verified channels and support

Public responses and content sent to a system-authorized channel serve different purposes.

In an appropriate channel, the service can provide instructions for completing a challenge, link expiration, and how to report an unrecognized request. That information still must comply with policy for the operation in progress.

An email containing a password reset link should not say that the recipient is already authorized to remove MFA. Instructions to register a new passkey should not claim that an old private key is being restored.

In an unverified support interface, confirming account details should continue to be avoided. Staff must not use a name, partially masked phone number, or MFA configuration as an answer to anyone who merely reads out a reference code.

Once sufficient evidence and permissions are established, support can clearly state the pending step, missing conditions, and permitted scope of changes. There is no need to maintain vague messaging once the system has grounds to provide specific guidance.

A final-stage message must also reflect the actual outcome. Display “Password updated” only when the change has successfully committed; do not use the initial intake response as proof that recovery is complete.

## 11. End-to-end example and internal states

Suppose three requests use the same password reset form:

| Internal case | Response when request is accepted | Server-side work |
| --- | --- | --- |
| Identifier does not match an account | Generic intake message | Ends per policy, no lookup result disclosed |
| Account has an allowed recovery path | Generic intake message | Checks eligibility then arranges instructions via configured channel |
| Account requires a dedicated support flow | Generic intake message | Applies dedicated policy, no sensitive state disclosed |

Another case is when the intake store is down. In that case, all three inputs have not been accepted under this architecture's contract and may receive a generic service error message. The system does not claim acceptance just to keep the wording identical.

### 11.1. When a real user has not received instructions

Lan enters an old address and waits, but sees no email. The page lets Lan edit the information, check her inbox, and choose support if she no longer has the configured channel.

If Lan still has an active passkey on another device, the normal sign-in path can let Lan access account management according to the system's permissions and authentication requirements. The public page does not need to look up and disclose that Lan's account has a passkey.

### 11.2. When a caller tries to infer information

Someone tries multiple identifiers and compares message text, response codes, redirects, resend state, and timing. The design protects the boundary across all of those points, rather than only making the paragraph on the page look identical.

Rate limiting and automation detection reduce large-scale enumeration. They do not compensate for a JSON field directly returning `accountExists`.

### 11.3. When notification delivery fails after intake

The request has been stored, but the worker encounters an email provider error. The system logs the internal error, handles retries per policy, and monitors job age.

The initial response still means accepted for processing; it never asserted that the email was delivered. Do not expose a public endpoint specifically explaining that the address has an account but email sending failed.

## 12. Operational observability without creating new leaks

The system needs to distinguish these events:

```text
RECOVERY_REQUEST_RECEIVED
RECOVERY_COMMAND_ACCEPTED
RECOVERY_NOTIFICATION_SUPPRESSED
RECOVERY_NOTIFICATION_DISPATCHED
RECOVERY_NOTIFICATION_FAILED
RECOVERY_EVIDENCE_VERIFIED
RECOVERY_CHANGE_COMPLETED
```

“Dispatched” may mean only that the job was sent or accepted by the provider, depending on the internal contract. State names must be clearly defined; do not collapse every milestone into “recovery succeeded”.

Logs and dashboards for authorized personnel can help find intake errors, slow queues, failed notification deliveries, or support handoff rates. Do not put tokens, OTPs, recovery codes, cookies, or secret-bearing payloads into logs.

A random correlation ID can help trace a request. It does not need to contain an account identifier, and does not itself grant permission to view logs or profiles.

Useful metrics include intake error rate, processing latency, resend counts, automated attempt spikes, and drop-off rates. When observing response consistency, examine distributions across load conditions and infrastructure layers, rather than looking only at wording or a single isolated call.

## 13. Principles to uphold

1. Knowing an email or username does not grant the right to know account information.
2. A generic intake response is not confirmation of email delivery or recovery completion.
3. Content, APIs, headers, redirects, and resend steps all belong to the public boundary.
4. Input errors and intake errors can be stated clearly when they do not reveal lookup results.
5. Account information should be disclosed progressively based on verified evidence and permissions.
6. Abuse controls must operate without creating a new account enumeration oracle.
7. Real users still need input-editing guidance and actionable support paths.
8. Permission to change a password, MFA, or passkey is enforced by the server separately from displayed messages.

A good generic recovery response both protects information at the unverified step and accurately states what the system did while helping users understand how to proceed.
