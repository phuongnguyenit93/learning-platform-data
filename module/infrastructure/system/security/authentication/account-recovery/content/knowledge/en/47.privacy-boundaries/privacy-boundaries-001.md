# Account existence privacy

## 1. Why does account existence need protection?

**Account existence privacy** is restricting the ability of an unverified party to infer whether an email address, phone number, or identifier has an account in the system. In recovery, the requester is typically not signed in and can enter someone else's identifier. Therefore, this is a privacy boundary that must be designed starting from the intake step.

For example, someone submits recovery requests for two addresses:

```text
Email A → "Password reset link sent"
Email B → "Account not found"
```

Even without obtaining the password, they already know which address is associated with the service. That information can facilitate targeted phishing, user enumeration, or inferring that a person uses a sensitive service.

Protecting this boundary is not just about changing the message text. An outsider can also observe HTTP status codes, response times, page redirects, cookies, CAPTCHA challenges, or code resend results.

OWASP recommends returning consistent responses for forgot-password requests for both existing and non-existing accounts, while also paying attention to processing time. [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#forgot-password-request)

The APIs, states, and flows below are design examples to explain the principles, not a complete recovery protocol.

## 2. Distinguishing declared identifiers from verified evidence

An email entered into a form is only a **claim about the account being sought**. It does not prove that the sender controls that email, has the right to use the account, or is permitted to know the account's recovery methods.

An access boundary can be divided into:

| Stage | What has the requester proven? | Information appropriate to provide |
| --- | --- | --- |
| Identifier entry only | No proof of ownership | General instructions and appropriate intake acknowledgment |
| Issued a public request reference | Only knows the reference of the request submission | Intake information that does not disclose account lookup results |
| Verified recovery evidence | Has evidence with a specific scope | Next step within the verified scope |
| Completed recovery and authenticated per policy | Meets conditions corresponding to the session or action | Account data according to granted permissions |

A random tracking code does not automatically elevate the requester to the verified stage. If an outsider can create a request themselves and then use that code to see "account exists", the privacy boundary is still broken.

Similarly, controlling a mailbox is a type of channel evidence; it does not automatically imply that this evidence is sufficient to remove MFA or replace a passkey. The disclosed scope and granted permissions need to follow what was actually verified.

## 3. The outsider observation model

Assume an attacker can:

- Submit recovery requests for many identifiers.
- Repeat requests and measure timing.
- Read API responses directly, including fields the UI does not display.
- Try the resend button, choose another method, or view request status.
- Change browsers, source addresses, and tenants within the public interface's scope.
- Call support with someone else's identifier.

The design goal is to avoid letting **account existence status** determine a public difference that this party can exploit.

The desired property can be described as:

```text
For two syntactically valid inputs,
under equivalent intake and public limit conditions:

public_observation(existing_account)
    ≈
public_observation(non_existing_account)
```

The approximately-equal sign represents a goal regarding observable behavior, not a promise that every network packet or response time is identical.

A syntactically invalid identifier can receive an input validation message. What must be avoided is using "invalid format" to disguise an existence lookup: a syntactically valid email must not be reported as invalid just because it is not in the database.

## 4. Keeping the entire public response consistent

An illustrative response for a request accepted by the system:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Cache-Control: no-store

{
  "message": "If the information matches an account and a supported recovery method, you will receive next instructions."
}
```

In this example, `202` indicates it has been accepted for processing; it does not assert that the account exists or that an email was successfully sent. Choosing a different status code may fit a different API contract, provided it does not branch based on account existence.

Components that need to preserve the same semantics across account states:

| Component | Example of information leakage |
| --- | --- |
| HTTP status code | Real account receives `200`, non-existing receives `404` |
| JSON body | Same message but with `accountFound: true` added |
| Optional fields | Only real account receives `deliveryChannel` |
| Headers | `Location` appears only when an account is found |
| Cookies | Only the existing branch is issued a uniquely structured cookie |
| Page redirects | One branch goes to the OTP entry page, the other stays on the form |
| HTML page | Same text, but account data is present in HTML or scripts |
| Technical errors | Only the existing branch returns an email provider error |

HTTP responses do not need to be identical for every type of error across the entire system. For example, an oversized input or a failing global intake queue can have its own response. That difference must reflect technical conditions or public controls, rather than the secret of "whether an account exists".

OWASP notes that error codes, URLs, and timing can create differences for account enumeration even when messages have been made generic. [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#authentication-and-error-messages)

## 5. Do not disclose methods before verification

An interface can accidentally answer the existence question by listing:

```text
Choose a recovery method:
- Send email to l***@example.com
- Send SMS to number ending in 82
- Use a registered passkey
```

Even when partially masked, the data above still confirms that an account exists and discloses security configuration. Someone with additional external information can piece together the masked fragments to deduce the full address or phone number.

One design approach is to provide general guidance on the methods the system supports, and only display specific configurations once appropriate evidence and access scope are present.

If a product needs an account or organization discovery step before sign-in, it must clearly define what information is considered public. The fact that an email domain supports SSO does not automatically mean a specific individual has an account in that tenant.

Any decision to allow partial information disclosure must be explicitly reflected in the product design. Do not let a separate recovery branch leak configuration on its own just to save a few clicks.

## 6. Response timing is a separate channel

Two responses with the same content can still differ due to internal processing:

```text
Account does not exist:
    lookup → return

Account exists:
    lookup → create token → call email provider → return
```

If the second branch is consistently slower, an outsider can repeat the request many times to infer a statistical difference.

### 6.1. Decoupling intake from recovery processing

An illustrative design:

```mermaid
flowchart LR
    A[Public request] --> B[Input validation and intake controls]
    B --> C[Enqueue request]
    C --> D[Generic response]
    C --> E[Internal processing]
    E --> F[Account lookup]
    F --> G[Apply policy and send when appropriate]
```

In this design, the response step does not wait for the lookup result or email delivery result. Valid inputs go through the same intake mechanism, even when no account is later found.

The queue must maintain bounded capacity, resource quotas, and abuse controls. Enqueuing every valid input does not mean accepting unbounded storage or unbounded sending.

### 6.2. Asynchronous processing alone does not solve every leak

A priority queue, anti-abuse branch, or cache can still create differences on the public path. If the API waits for an internal step that branches on the account before enqueuing, timing can continue to leak.

The entire response path from the gateway to the application needs to be examined, rather than seeing a background worker and concluding it is sealed.

### 6.3. Random delays do not eliminate the underlying difference

Adding a random wait can make individual measurements harder to read, but it does not guarantee eliminating systematic differences across many measurements. Long waits also consume resources and increase latency for legitimate users.

The goal is to reduce the response path's dependence on existence data while limiting bulk observation capabilities. A network API with variable latency should not be called "constant-time" simply because a sleep command was added.

## 7. Rate limits and CAPTCHAs can also leak accounts

Suppose the system only creates a resend counter for real accounts:

```text
Identifier with an account:
    4th attempt → "Please wait 60 seconds"

Identifier without an account:
    4th attempt → normal intake message
```

An outsider does not need to know whether an email was sent; the difference on the fourth attempt is enough to serve as a signal.

One design approach is to separate two layers:

| Layer | Data used for decision | Behavior |
| --- | --- | --- |
| Public intake control | Request source, traffic volume, declared identifier, public challenge state | Does not need to know whether the account exists |
| Internal delivery control and account protection | Account history, channel state, send count, risk | Decides whether to send or hold, without exposing details to the public API |

Counters keyed by the declared identifier can be applied to both existing and non-existing identifiers. The number of counter keys must be bounded to avoid unbounded data creation.

If the API returns `429` or requires a CAPTCHA, the public reason should not be a hidden flag like "this account is real and has already received three emails". Rate limit headers and `Retry-After` also need to follow the same boundary.

Do not lock an account solely because an outsider initiated many recovery requests. Prioritize controlling requests and notification delivery so an attacker cannot easily cause disruption for the account owner.

## 8. Pseudocode for the intake step

The following pseudocode illustrates the separation between the public contract and private processing:

```text
function requestRecovery(input, requestContext):
    validateSizeAndSyntaxWithoutAccountLookup(input)

    identifier = normalizeUsingIdentityRules(input.identifier)
    publicLimits.check(requestContext, identifier)

    receipt = createRandomReceipt()

    queue.enqueue(
        receipt = receipt,
        identifier = identifier,
        tenantContext = resolveAllowedTenantContext(requestContext)
    )

    return genericAcceptedResponse(receipt)

function processRecovery(job):
    account = findAccountWithinTenant(
        job.identifier,
        job.tenantContext
    )

    if account is absent:
        recordRestrictedOutcome(job.receipt, NO_ACTION)
        return

    decision = recoveryPolicy.evaluate(account, job)

    if not decision.maySend:
        recordRestrictedOutcome(job.receipt, NO_ACTION)
        return

    token = createScopedSingleUseRecoveryToken(account, job)
    sendViaApprovedRegisteredChannel(account, token)
    recordRestrictedOutcome(job.receipt, DISPATCH_REQUESTED)
```

Some boundaries in this example:

- `receipt` is not a verification token and must not grant permission to read account configuration.
- A receipt viewing page, if present, must not expose lookup results or private delivery status.
- The delivery channel comes from policy and configured account data, not arbitrarily switched to an address provided by an unverified party.
- Queue data may contain sensitive identifiers, so it requires appropriate protection and retention periods.
- Normalization rules must match the identity system. Do not arbitrarily strip dots, plus-addressing suffixes, or alter emails according to one provider's rules across all domains.

The code snippet does not fully describe queue durability, data transactions, deduplication, or token handling. It illustrates the disclosure boundary; the remaining mechanisms need to be designed separately.

## 9. Protecting subsequent steps

A sealed first step with a leaky second step still allows account enumeration.

### 9.1. Resending instructions

The resend button needs to follow the same principle as the initial request: do not return reasons such as "no registered email", "passkey is enabled so not sending", or "address is locked" to an unverified party.

### 9.2. Switching recovery methods

An endpoint like `GET /recovery/methods?email=...` can nullify all protections of the intake endpoint. Method selection must be placed at the appropriate verification stage and scope.

### 9.3. Verifying codes or tokens

Invalid, expired, or unusable inputs should not return account data that is not yet permitted to be known. A generic message can be used stating that the evidence is invalid or no longer valid, along with instructions to start over.

When a valid token is presented, the system can allow the next step within the scope proven by the token. Do not automatically turn knowledge of a recovery token into permission to enumerate all sessions, contact details, or MFA methods.

### 9.4. Special account states

Accounts that are disabled, deleted per workflow, using federated login, or not supporting the selected method all require internal policies. Do not return each detailed state through a public API that only accepts an email address.

Tenant isolation is also a boundary: a request in tenant A must not be usable to confirm whether an individual has an account in tenant B.

## 10. Email, SMS, and notification senders

A generic response to the initiator does not mean the system must send fake messages to every non-existing identifier. Doing so causes harassment and creates unnecessary cost.

For eligible accounts, send instructions through an approved channel. For identifiers without an account, handle internally according to policy while maintaining the public response contract.

Side channels to watch out for:

- The public API does not surface provider errors like "mailbox does not exist".
- Delivery status webhooks must be authenticated and restricted to authorized systems.
- Do not provide a public tracking page indicating which accounts had recovery emails sent.
- Message templates minimize unnecessary personal data.
- Tokens or URLs containing secrets must not be sent to arbitrary analytics systems.

A legitimate user who controls the mailbox receiving instructions can know that the system sent recovery to them. This is a different boundary from allowing any outsider to query via an API. The design needs to clearly state who is being protected and what information is strictly necessary to provide so the user can recover.

## 11. Logs and support must not become another enumeration port

A system may need to distinguish internal outcomes for investigation. That does not mean every support agent or every monitoring tool gets to view all account data.

A restricted log record might contain:

```json
{
  "eventType": "RECOVERY_REQUEST_PROCESSED",
  "receiptRef": "opaque-reference",
  "publicOutcome": "ACCEPTED",
  "internalOutcome": "NO_ACTION",
  "policyVersion": "existence-privacy-example-v1"
}
```

Do not place `internalOutcome` in public responses or browser-side analytics. If more detailed reasons are needed, restrict read permissions and retain data only for its intended purpose.

OWASP recommends avoiding logging access tokens, session values, and inappropriate secrets or sensitive data directly. [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#data-to-exclude)

An email address or phone number has lower entropy than a long random secret; plain hashing alone does not prevent re-identification against a candidate list. When event correlation is needed without storing plaintext identifiers, a keyed derived identifier with appropriate scope, retention, and key management can be considered. That data remains linkable and must be protected.

Support agents should not confirm "yes, that email has an account" just because a caller reads the address aloud. Initial guidance can be general; specific data should only appear after the verification workflow and within the authorized job scope.

## 12. Keeping the experience clear without leaking

An overly terse generic message like "Processed" can leave legitimate users unsure what to do. Additional guidance can be provided without relying on account data:

```text
If the information matches an account and a supported method,
you will receive next instructions.

Check the address you entered and your spam folder.
If you normally sign in through an organization or federated provider,
use the corresponding sign-in flow.
If you no longer have access to your recovery methods, see the support guide.
```

This is general guidance for everyone, not a conclusion that a specific account has SSO, has an email, or is still active.

Syntax error messages should help correct input without performing an existence lookup. Support pages also need to avoid public branching like "account not found so a request cannot be opened".

If a product intentionally accepts a certain level of disclosure to serve another goal, the scope and consequences must be clearly documented in the design. Do not call such a flow full account existence protection and rely on a generic message text to justify it.

## 13. Subtle differences that can break the boundary

| Design thought to be sealed | Information still leaked | Architectural fix |
| --- | --- | --- |
| Same message in the UI | JSON has `userId` in one branch | Restrict the public schema |
| Same HTTP code and body | Email-sending branch is noticeably slower | Decouple intake from sensitive processing |
| First API responds generically | Resend API returns "account does not exist" | Maintain the boundary across the entire transaction |
| Email and phone are masked | Still leaks recovery configuration | Disclose only after appropriate evidence |
| CAPTCHA shown for real accounts | Challenge confirms account existence | Use public criteria without account lookup |
| Email status is not public | Receipt tracking endpoint returns `DELIVERED` | Separate private outcomes from the public receipt |
| Passwords are not logged | Logs still contain recovery tokens and plaintext emails | Minimize data and protect secrets |
| Recovery does not leak | Registration or support still confirms email | Keep policies consistent across flows |

One sealed endpoint is not enough if registration, sign-in, SSO discovery, or support publicly exposes the same information. The goal needs to be applied at the appropriate product scope, even though implementation responsibilities differ per endpoint.

## 14. Guiding principles

Before verification, an identifier entered by a user does not grant them the right to know whether an account exists, what state it is in, or what security methods it uses. Design public responses based on request intake and publicly permissible conditions.

Keep lookup results, delivery channel selection, and internal decisions on the authorized side; only reveal additional information when evidence and access scope permit. In doing so, recovery can guide legitimate users without becoming an account directory lookup service.
