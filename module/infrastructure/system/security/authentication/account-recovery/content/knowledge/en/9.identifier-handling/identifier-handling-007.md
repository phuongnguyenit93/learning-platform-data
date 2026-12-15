# Identifier Privacy Protection — Identifier Privacy Protection

## 1. What Do Identifiers in a Recovery Flow Reveal?

In account recovery, an **identifier** is data that helps the system locate the right account: email, phone number, username, or customer ID. Identifiers are usually not authentication secrets. Knowing someone's email does not prove ownership of their account.

However, the association between an identifier and a service can be highly sensitive. A “Forgot password” screen answering that an email is registered confirms the person uses the service. If the next screen displays a backup phone number or MFA type, an observer also harvests data for phishing and account takeover.

For example, a stranger enters `mai.nguyen@example.test` and receives:

> We have sent a code to the phone number ending in 4821. The account has an authenticator app enabled.

This reply simultaneously reveals account existence, partial contact details, and authentication methods. Masking a few characters does not render that information harmless.

In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, identifier protection must span locating accounts, sending single-use tokens, verifying channel control, replacing authentication factors, and managing post-recovery sessions. The goal is helping users who lost their password, MFA, passkey, or authentication device without turning the recovery flow into a personal-data harvesting tool.

After this lesson, learners should be able to:

- Distinguish finding an account, controlling a contact channel, and holding sufficient authority to perform recovery.
- Identify identifier leakage across UI, APIs, response timing, logs, and notification services.
- Choose which data to mask, encrypt, replace with reference IDs, or omit from processing.
- Design public responses and access boundaries aligned with the verification level achieved.

## 2. Three Boundaries to Keep Separate

A recovery request passes through three distinct questions:

1. **Does the identifier map to an account?** This is an internal lookup operation.
2. **Does the caller control a linked channel or factor?** This is one piece of verification proof.
3. **Is the current proof sufficient for the specific action?** This is an authorization decision based on policy and risk.

Never use the answer to the first question as the answer to the remaining two. An account ID, well-formed email, last four phone digits, or profile screenshot never automatically creates permission to change passwords or remove MFA.

| Stage | Data That May Be Provided | Data That Must Be Protected |
|---|---|---|
| No verification proof yet | Generic instructions and confirmation that the request was received | Account existence, real name, avatar, backup channels, types and counts of authentication factors |
| Proven control of one channel | Only data needed for the policy-permitted step | Full list of identifiers and permission to swap stronger factors without sufficient proof |
| Meets requirements for recovery action | Minimal info to confirm and complete that action | Unrelated data, tokens, recovery codes, and factor secrets |
| Support or internal investigation | Data appropriate to role and processing purpose | Bulk lookup, arbitrary data export, unaudited access |

Visibility levels must be enforced server-side. A `verified=true` flag in the browser or a screen hidden with CSS does not form an access boundary.

## 3. Anti-Enumeration Across the Entire Public Surface

### 3.1. Use a Generic Ingestion Outcome

For structurally valid requests, the recovery-initiation endpoint can return the same status code and same body across all cases: account not found, account lacking an eligible channel, restricted account, and request accepted for processing.

```http
POST /recovery/requests
Content-Type: application/json

{"identifierType":"EMAIL","identifier":"mai.nguyen@example.test"}
```

```http
HTTP/1.1 202 Accepted
Cache-Control: no-store
Content-Type: application/json

{"message":"If the information matches, you will receive recovery instructions via the linked channel."}
```

This message acknowledges receipt; it does not assert that a message was sent or that an account exists. Do not add fields such as `accountFound`, `mfaEnabled`, `destination`, `deliveryStatus`, or `availableFactors` to unverified responses.

Format errors may be explained, such as an email missing a domain or data exceeding length limits. That decision must depend solely on public input, never on whether a matching record exists in the database.

Never send emails or SMS to every entered identifier just to create identical side effects. Doing so generates spam and misleads recipients into thinking they have an account. The system sends instructions only when an account association and eligible channel are found per policy.

### 3.2. Align All Observable Behavior

Changing wording alone is insufficient. An account enumerator can compare:

- HTTP status codes, JSON structure, response size, and redirect chains.
- Appearance of cookies, CAPTCHAs, resend buttons, or method-selection screens.
- States on status-polling, code-resend, and token-confirmation endpoints.
- Response latency when an account exists versus when none exists.
- Rate-limit responses triggered only when an identifier matches a record.

Notification delivery can be offloaded to a queue so the public response does not wait on email or SMS providers. However, lookup and queue enqueuing can still introduce latency differences. Design processing paths, indexes, and resource limits properly, then measure latency distributions under comparable load.

Do not rely on a fixed sleep or random delay as an anti-enumeration guarantee: repeated measurements can still expose differences, while long waits increase resource pressure. The goal is minimizing distinguishability under real operational conditions, paired with rate limiting and abuse detection.

If an API returns a request reference ID, that ID must be unpredictable and must not encode account existence. Status endpoints queried by reference ID must uphold corresponding security boundaries; never use them to expose `UNKNOWN_ACCOUNT` or `EMAIL_SENT`.

## 4. Normalize Identifiers Without Merging the Wrong People

Normalization ensures consistent input handling, yet a flawed rule can tie two people to the same account. Recovery flows must apply the same identifier policy as registration, login, and contact updates.

| Identifier Type | Principle | Pitfall to Avoid |
|---|---|---|
| Email | Apply the defined system policy; handle domains consistently and preserve the committed local-part rule | Automatically stripping dots, `+tag`, or lowercasing all parts of every address without a corresponding system policy |
| Phone number | Parse with explicit country context and store in the chosen canonical form, typically international format | Guessing country from IP and silently looking up another number; colliding national numbers from different countries |
| Username | Use identical casing, whitespace, and Unicode rules across flows | Normalizing only in recovery, causing inputs to map differently than login |
| Internal account ID | Use as a reference; enforce authorization independently | Treating an unpredictable ID or UUID as permission to view profiles |

Lookalike characters do not imply the same identifier. Never automatically swap lookalike Unicode letters to find an “account that looks right”. If input cannot be resolved under established rules, ask the user to correct the info without suggesting near-matching records.

Phone numbers can be reassigned, corporate emails can change owners, and contact addresses can become stale. The `verified_at` attribute records a past verification, not proof that the current requester owns the account. Lookup outcomes must still pass risk-appropriate recovery policy, especially when replacing MFA or passkeys.

## 5. Mask Identifiers Based on Context and Verification Level

### 5.1. Masking Only Reduces Displayed Data

Strings such as `m***@example.test` or `***4821` can help users recognize their channels after an appropriate verification step. They remain linkable personal data, particularly when combined with a name, organization, or leaked third-party data.

Before verification, even trailing phone digits can confirm that a primary identifier matched an account and reveal a secondary contact channel. Therefore, do not display a masked backup channel immediately after a user enters an email.

When policy permits hints, scope them strictly by purpose:

- Expose only channels eligible for the current step.
- Mask more aggressively for short identifiers, where leaving a few characters can reveal almost everything.
- Never allow parameter tampering to request the unmasked value or less masking.
- Never send the raw value in JSON and mask it in the browser.
- Never treat reading back the masked portion as verification proof.

The server should return a DTO tailored to each step rather than serializing the full user object and expecting the UI to drop sensitive fields.

### 5.2. Losing MFA or a Passkey Does Not Open Access to All Channels

Someone who clicked an email link may control the mailbox, yet that mailbox could also be compromised. Policy must specify whether this proof authorizes a password reset, triggers supplemental review, or permits replacing specific authenticators. Never automatically treat it as authority to list backup phones, delete all passkeys, and open a full session.

If a workflow requires a recovery session, restrict that session by purpose, lifetime, and bound account. Its privileges differ from a normal login session. Upon completing recovery, apply changes and revoke related sessions or factors per policy; never let a recovery session persist as a profile-reading path.

For passkeys, credential IDs and user handles must be treated as linkable references. Not being passwords does not mean they can be exposed publicly on recovery pages or accepted as ownership proof.

## 6. Protecting Data at Rest and During Lookup

### 6.1. Match Controls to the Operation Needed

| Need | Approach | Limitation to Understand |
|---|---|---|
| Displaying hints post-verification | Server-side partial masking | Still identifiable; never substitutes for authorization checks |
| Sending email or SMS | Store addresses with authenticated encryption; decrypt inside authorized components | Delivery app and provider still handle the target address |
| Exact lookup while minimizing plaintext in indexes | Keyed HMAC index over canonical value | Exposes equality within scope; key compromise enables dictionary probing |
| Tracking requests internally | Random request ID or controlled internal reference | IDs still require authorization checks when reading data |
| Operational analytics | Aggregated metrics with low-cardinality labels | Overly small cohorts or granular filters can still reveal individual behavior |

Encryption at rest does not stop an application holding decryption rights from accidentally leaking data in APIs or logs. Access controls, per-component data minimization, and output filtering are needed simultaneously.

### 6.2. Why Not Use Plain Email Hashes?

Emails and phone numbers typically occupy predictable spaces. If `SHA-256(email)` is stored and exposed in logs or APIs, anyone holding a list of candidate emails can hash each one to match them. Hashing does not make identifiers anonymous.

A keyed index can be expressed as:

```text
canonical = canonicalize(identifierType, input)
lookupKey = HMAC-SHA-256(
    secretKeyForLookup,
    encodeLengthPrefixed(
        "recovery-identifier-lookup-v1",
        tenantId,
        identifierType,
        canonical
    )
)
```

This is pseudocode for indexing concepts, not an authentication mechanism. Length-prefixed encoding of each field avoids concatenation ambiguity. Separating purpose, identifier type, and tenant avoids conflating distinct identifier namespaces.

The HMAC key must reside outside the index table with proper access control, versioning, and rotation. Lookup indexes, rate-limit keys, and audit correlation markers should use separate purpose keys rather than creating one universal tag linking all user activity.

Because HMAC is deterministic, it still reveals when two records share the same input within a scope. It is a leakage-reduction control, not an anonymity guarantee. Never send `lookupKey` to the browser or analytics just because it is not a plaintext email.

If decrypting emails is needed to send mail, a data model can separate:

```text
RecoveryContact
  accountId             // internal reference
  tenantId
  identifierType
  lookupKeyVersion
  lookupKey             // keyed index
  encryptedDestination  // authenticated-encrypted address
  encryptionKeyVersion
  verificationState
  verifiedAt
  lifecycleState        // active, revoked, pending change...
```

Separate lookup privileges from decryption privileges where architecture permits. When rotating keys or changing normalization rules, maintain a consistent migration plan so users can still locate the right account. Never silently try multiple rules in a way that routes recovery to a different principal.

## 7. Minimizing Data Across Queues, URLs, Logs, and Observability

### 7.1. Pass Only Required Data to Components That Need It

Mail workers generally need the target address, whereas analytics needs only request counts and aggregate outcomes. A job should prefer a request ID and channel reference rather than copying an entire account profile. For unmatched inputs, if temporary storage is needed for async processing, minimize data, protect the store, and set clear deletion deadlines.

Before sending, verify the channel still belongs to the account, remains eligible, and has not been revoked. Never assume the relationship still holds merely because it held at request creation.

The delivery target must come from the appropriate stored, verified relationship. A caller-supplied `sendTo` parameter must never override the delivery destination after account lookup. If the user lost their old channel as well, route them to a separate alternate-verification workflow instead of editing the address inside the initial recovery request.

### 7.2. Keep Identifiers Out of Easily Copied Locations

Prefer sending identifiers in request bodies over TLS rather than URLs, and configure middleware not to capture sensitive bodies. Using POST does not automatically stop reverse proxies, APMs, middleware, or support tools from recording contents.

Avoid placing emails, phone numbers, or usernames in:

- Query strings, page paths, and redirect URLs.
- Span names, metric labels, or cache keys exported to monitoring tools.
- Exception messages and request snapshots on error reports.
- Analytics events, session replays, browser consoles, and support tickets.

Recovery links may need to carry a secret token, yet do not need to include the email as well. Token-landing pages should restrict third-party resources, apply appropriate referrer policies, and keep tokens out of logs. After exchanging a valid token for a scoped recovery state, redirect to a clean URL per design; account for browser history and intermediary logs.

Signed-only JWTs do not hide their payload. If using this format, never embed emails or phone numbers assuming recipients cannot read them. Token selection must evaluate purpose, lifetime, revocation, and single-use guarantees.

### 7.3. Investigation-Ready Yet Bounded Logs

```text
Avoid:
recovery_requested email=mai.nguyen@example.test token=<secret>

Acceptable in controlled audit:
event=recovery_requested request_id=<opaque-reference>
channel=email decision=accepted policy_version=<version>
```

Distinguish internal audits from public responses. Audits may require detailed processing reasons for investigation, yet must restrict readers, bulk queries, and retention periods. When linking to an account is genuinely necessary, use an internal reference in an appropriate audit store; do not push it into every operational log by default.

Log redaction must cover gateways, applications, queues, provider errors, and observability tools. Email delivery failures can echo the recipient address inside exception strings even when the application did not explicitly log an `email` field.

## 8. Limiting Abuse While Protecting Identifiers

An account does not need to exist for a request to be rate-limited. Compute a keyed HMAC over the user-submitted normalized identifier and apply request budgets even when lookup finds no match. This reduces the risk of endpoints returning `429` exclusively for real accounts.

Coordinate multiple dimensions: network source, device or session, submitted identifier, resolved internal account, delivery channel, and service-wide budgets. IP-only limits fall short against distributed attackers; hard per-account locks can be weaponized to block real users from recovering.

Rate-limit responses, CAPTCHAs, and public cooldowns must be designed so they never signal account existence. For example, source budgets can return `429` regardless of lookup outcomes, while per-channel send throttling can be handled internally behind the same generic acknowledgment message. This is a design decision that must be verified end-to-end.

Token resends must also be throttled without disclosing the delivery destination. Never let someone submit bulk emails and use the resend endpoint to identify which emails were actually processed.

## 9. Sample Flow with Clear Data Boundaries

Scenario: Mai lost her password and the phone holding her authenticator app, yet still has email access. The system must not treat finding her email as sufficient to remove MFA.

```mermaid
sequenceDiagram
    participant U as Requester
    participant R as Recovery API
    participant Q as Internal Processing
    participant C as Linked Channel
    U->>R: Submit identifier
    R->>R: Validate structure and abuse limits
    R->>Q: Request processing with minimal data
    R-->>U: Generic acknowledgment message
    Q->>Q: Lookup and eligibility checks
    opt Eligible channel per policy
        Q->>C: Send instructions and single-use token
    end
    U->>R: Submit received token
    R->>R: Verify token and account binding
    R-->>U: Next step per granted privilege
    U->>R: Complete supplemental proof if needed
    R->>R: Perform authorized change
```

Key decisions in this flow:

1. **Initiation:** Do not return Mai's name, phone number, MFA state, or passkey list from the entered email.
2. **Instruction delivery:** Pull destination from an eligible channel in account data; jobs never accept replacement addresses from the requester.
3. **Token verification:** Tokens bind server-side to purpose, expiration, single-use state, and account/request. Never trust a new `accountId` sent by the browser.
4. **Authorizing next steps:** Email verification unlocks only actions permitted by policy. Removing MFA or replacing passkeys may require supplemental proof, risk evaluation, or support workflows.
5. **Completion:** Record minimal audit entries, notify remaining trusted channels appropriately, and manage related sessions per policy. Do not expose other contact info in notifications or confirmation pages.

If Mai also lost email access, the system can offer generic guidance toward support workflows. Support staff must not read out full phone numbers or confirm account existence merely because a caller knows the name and email. Lookup rights, disclosure conditions, and audit trails must be defined separately.

## 10. Scenarios to Test During Design

The table below provides behavioral test criteria for the flow without requiring extra files or running programs in this lesson.

| Scenario | What to Observe | Expected Outcome |
|---|---|---|
| Identical well-formed input, one existing and one non-existing address | HTTP, body, cookies, redirects, page structure | Does not reveal lookup result via any of these signals |
| High volume across both identifier groups under comparable load | Latency distribution, errors, observable queue states | No clear difference usable to classify accounts |
| Account with MFA vs. account without MFA | Pre-verification screens, auxiliary APIs | Does not reveal factor configuration at identifier entry |
| Calling channel-view API directly, bypassing UI | Server authorization checks and JSON payloads | Cannot read data beyond current verification level |
| Tampering with request reference ID or account ID | Request, token, and recovery session bindings | Cannot read or modify another account |
| Changing `sendTo` in request | Source of delivery destination | Does not redirect instructions to an arbitrary channel |
| Email variants and phone numbers with different country contexts | Normalization rules, lookup outcomes | Consistent with registration; never merges wrong principals |
| Channel revoked while job is queued | Checks before sending and before sensitive actions | Does not continue using an invalidated relationship |
| Notification provider returns an error | Logs, traces, alerts, generated tickets | Does not leak addresses or tokens from exceptions |
| User proves control of email only | Recovery session privileges | Does not automatically remove all factors and expose full profile |

Testing must observe both the application and intermediary infrastructure. An endpoint secure at the code level can still leak request bodies via reverse proxies or expose tokens via session-replay tools.

## 11. Common Design Mistakes

**“Email is not a password, so it can go into every log.”** Emails can still identify individuals and correlate events across systems. Collect only when necessary, restrict readers, and enforce retention limits.

**“The phone number is masked, so anyone can see it.”** Masked portions can still confirm an account and expose backup channels. Visibility must depend on verification step and purpose.

**“Using SHA-256 makes data anonymous.”** Hashes of predictable identifiers can be matched via dictionaries; HMAC reduces certain risks yet still demands key management and access control.

**“The API returns the same sentence, so accounts cannot be enumerated.”** Timing, status codes, cookies, next pages, and resend endpoints can all become distinguishing channels.

**“Clicking an email link lets you change any factor.”** Controlling one channel is only one type of proof. Recovery authority must match the action and account-takeover risk.

**“Deleting app logs deletes all data.”** Copies may persist in queues, APMs, support systems, exports, and backups. Lifecycle design must address every store; backups need access limits and expiration schedules, plus mechanisms to avoid restoring data marked for deletion.

## 12. Applied Exercise

A system exposes the following API response:

```json
{
  "exists": true,
  "displayName": "Mai Nguyễn",
  "maskedPhone": "***4821",
  "mfaType": "TOTP",
  "resetUrl": "/reset?email=mai.nguyen@example.test&token=..."
}
```

Redesign the initiation response, mail-delivery job payload, and recovery session privileges following email verification.

A sound solution must explain why the public response only acknowledges receipt, why identifiers are kept out of URLs and routine logs, why delivery targets come from linked channels, and why replacing MFA carries separate conditions. At the same time, it must outline how to inspect leak channels outside the JSON body and how to support users who lost all contact channels without letting them override the token delivery destination.

The overarching principle is disclosing only the data required for the current step, grounded in verified proof and server-controlled privileges. Identifiers locate the account; deciding who gets to recover that account requires a separate verification boundary.
