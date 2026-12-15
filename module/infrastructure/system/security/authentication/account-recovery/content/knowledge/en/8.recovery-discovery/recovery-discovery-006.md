# Generic Discovery Responses

## 1. What Must the Discovery Step Answer?

In an account recovery flow, **recovery discovery** is the stage that accepts details such as an email, phone number, or username so the system can determine internally how to proceed. Users may have forgotten a password, lost an MFA phone, lost a passkey, or no longer have an authentication device. However, entering a valid identifier does not prove the submitter owns that account.

If the screen replies "Email does not exist," "This account has MFA," or "You have two passkeys registered," outsiders can use recovery to harvest intelligence. This risk is called **account enumeration**: inferring the existence or attributes of an account by observing responses.

A **generic discovery response** is a standardized response designed so sensitive cases produce the same public manifestation when the requester has not yet supplied adequate evidence. Its goal is to guide the user to the next step without confirming whether the account exists, is eligible for recovery, or has specific methods configured.

An appropriate message might be:

> If the details you provided match an eligible account, recovery instructions will be sent through a registered channel. Please check your spam folder or view support guidance if you no longer have access to that channel.

This message describes conditional behavior. It does not assert that a message was sent, does not promise the account can definitely be recovered, and grants no access privileges.

After this lesson, learners can identify what data must stay hidden during discovery, design consistent HTTP contracts, explain leakage channels beyond message wording, and build anti-enumeration test scenarios.

## 2. Threat Model and Protection Boundaries

Assume an unauthenticated attacker holds a list of emails and can send many requests. They observe not just UI copy, but also HTTP status codes, JSON, cookies, redirects, response sizes, and processing times. They can also call the API directly, bypassing the web UI.

Information requiring protection prior to verification includes:

| Information | Leakage Example | Potential Consequence |
| --- | --- | --- |
| Account existence | "Email not found" | Building user lists for phishing or credential stuffing |
| Authentication methods | `hasMfa: true`, `passkeyCount: 2` | Selecting support-impersonation pretexts tailored to the victim |
| Registered contact channels | `recoveryEmail: n***@example.net` | Enriching personal data or inferring links between addresses |
| Account state | "Account locked" or "Company sign-in only" | Inferring usage status or organization type |
| Recovery capability | "No backup codes" | Identifying accounts likely routed to manual support workflows |

Generic responses reduce inference from public interfaces. They do not replace rate limiting, contact-channel protection, single-use tokens, or identity verification. If a victim's email is already compromised, hiding discovery messages cannot remediate that intrusion on its own.

Likewise, never claim that all response times across the Internet will be identical. The engineering goal is to eliminate systematic differences caused by account state and verify whether repeated observations can still distinguish groups.

## 3. Identifying Cases That Must Share the Same Response

Before writing copy, list the internal branches outsiders must not distinguish. Given a syntactically valid identifier and equal public rate-limit conditions, the following cases typically require the same discovery contract:

| Internal Case | Public Discovery Response | Separate Internal Handling |
| --- | --- | --- |
| No matching account | Generic response | Grant no recovery privileges for any account |
| Account with valid recovery email | Generic response | May send guidance per policy |
| Account using MFA or passkey | Generic response | Preserve appropriate evidence requirements |
| Account ineligible for self-recovery | Generic response | Do not open shortcuts; apply permitted process |
| Account delivery budget reached | Generic response | Do not send more; log internal decision |
| Account requires IdP sign-in | Generic response | Apply federated identity policy if permitted |

"Same response" covers observable structure and behavior, not merely identical wording. For instance, if the same message appears yet real accounts return HTTP `202` while missing ones return `404`, the API still leaks the lookup result.

### When Can Specific Errors Be Returned?

Errors independent of account state can be described clearly so users can fix them:

- Invalid JSON, missing required fields, or an identifier exceeding length limits.
- Syntactically invalid email detectable before looking up an account.
- Requests exceeding public limits tracked by access source, under rules applied identically across all identifiers.
- Intake service unavailability affecting all requests of the same kind.

For example, `400 INVALID_INPUT` for both existing and non-existent emails with the same syntax error does not disclose lookup results. Conversely, `422 NO_RECOVERY_CHANNEL` appearing only after locating an account is a sensitive signal.

If a product intentionally makes organization domains public to locate SSO providers, treat that as a deliberate domain-disclosure decision. Never let that decision implicitly reveal individual user existence within the domain.

## 4. Designing Consistent HTTP Contracts and Experiences

### 4.1. Input Request

Illustrative example:

```http
POST /account-recovery/discovery HTTP/1.1
Content-Type: application/json

{
  "identifier": "lan@example.com",
  "locale": "vi"
}
```

Length limits, syntax, body size, and language are validated under identical rules for every request. Identifiers must be normalized using the account system's rules; do not strip dots or `+` suffixes across all email addresses blindly, because providers interpret them differently.

Response language should come from the public request or UI selection. If existing addresses reply in Vietnamese from the user profile while non-existent ones reply in English, language becomes a lookup oracle.

### 4.2. Response When Accepting a Valid Request

```http
HTTP/1.1 202 Accepted
Content-Type: application/json; charset=utf-8
Cache-Control: no-store

{
  "code": "RECOVERY_REQUEST_ACCEPTED",
  "message": "If the details match an eligible account, recovery instructions will be sent via a registered channel.",
  "requestId": "random-opaque-value"
}
```

In this example, `202` means the system accepted the work for processing, not that an account was found or a message was delivered. This code fits when the system genuinely performs asynchronous processing. If a design uses a different success code, it must still apply uniformly and accurately convey its meaning.

`requestId` is a meaningless random value generated for every accepted request. The placeholder above is not a real token. This identifier must not embed a user ID, decryptable email, existence flag, or authentication method type.

If no continuation tracking UI is needed, `requestId` can be omitted. Do not add an identifier just to create the illusion of a transaction when it serves no specific purpose.

### 4.3. Components That Must Be Uniform

| Component | Design Rule |
| --- | --- |
| HTTP codes and business error codes | Independent of account lookup outcomes on the public intake branch |
| JSON fields | No `accountExists`, `hasMfa`, `availableMethods`, masked addresses, or real delivery status |
| Data length and shape | Same field set; random identifiers share the same type and length |
| Headers and cookies | No extra cookies, debug headers, or per-account quotas only for real accounts |
| Redirects | Do not route one branch to OTP entry and another to account signup |
| UI | Same result page, buttons, loading states, and resend guidance |
| Caching | Do not cache sensitive results or let `ETag`, cache hits/misses reflect lookup results |
| Tracking APIs | Never let `requestId` become an oracle for whether mail was sent or the account exists |

Not every byte across every response has to match: random trace IDs may differ. What must hold is zero account-state information leakage. Compression, proxies, CDNs, and middleware must also be reviewed because they can introduce behavior outside application code.

Resend UIs should explain wait times under general policy—such as "You can try again shortly"—rather than "Your email has already received three messages." Help buttons for lost contact channels can appear for everyone; clicking them must never automatically bypass verification.

## 5. Decoupling Public Intake from Lookup and Notification Delivery

An easily controlled design accepts valid requests along a single path and only looks up the account inside an internal worker. Here, a worker is a background processing component of the system described in the lesson.

```mermaid
sequenceDiagram
    participant U as Unverified browser
    participant A as Discovery API
    participant Q as Internal queue
    participant W as Background worker
    participant D as Account store
    participant M as Registered contact channel
    U->>A: Syntactically valid identifier
    A->>A: Validate input and public limits
    A->>Q: Enqueue identical job type for every identifier
    Q-->>A: Acknowledge intake
    A-->>U: 202 and generic message
    Q->>W: Dispatch job
    W->>D: Look up and evaluate policy
    alt Eligible account exists and delivery budget remains
        W->>M: Send guidance with single-use evidence
    else No match or sending disallowed
        W->>W: Finish internally, issue no recovery privileges
    end
```

Intake pseudocode:

```text
receiveDiscovery(request):
    input = validatePublicInput(request)
    enforcePublicAdmissionLimits(request.source, input)

    requestId = generateOpaqueRandomId()
    job = buildJob(requestId, protect(input.identifier), input.locale)

    if not acceptIntoDurableProcessing(job):
        return genericServiceUnavailable()

    return acceptedWithGenericMessage(requestId, input.locale)
```

The pseudocode intentionally avoids calling `findAccount` before the public response. The intake path does not wait on email providers, SMS gateways, or external authentication systems. Queues holding identifiers must be protected with appropriate encryption, access control, and retention limits; never push raw personal data into logs.

Internal processing can be described as follows:

```text
processDiscovery(job):
    account = resolveAccount(recoverProtectedIdentifier(job))

    if account is absent:
        recordInternalOutcome(job.requestId, NO_MATCH)
        return

    decision = evaluateRecoveryPolicyAndDeliveryBudget(account)
    if decision does not allow notification:
        recordInternalOutcome(job.requestId, NOT_SENT)
        return

    challenge = createScopedSingleUseChallenge(account, decision)
    sendViaPreviouslyRegisteredChannel(account, challenge)
    recordInternalOutcome(job.requestId, NOTIFICATION_REQUESTED)
```

This is a flow model, not complete implementation code. Challenge creation requires state persistence and separate handling for resends, delivery errors, retries, expiration, and single-use consumption. Never create password-reset-capable challenges for fake accounts just to make two branches appear alike.

If the queue cannot accept the job, the API should not claim durable intake. Return a generic error like `503` for all requests experiencing the same outage. Avoid designs where only real accounts attempt queuing and encounter public failures.

### Why Not Just Add a Sleep Interval?

If real accounts take extra time calling an email provider, adding the same sleep duration to both branches preserves the exact difference. Adding random noise also fails to remove mean differences when an attacker collects many samples.

Moving account-dependent work off the response path reduces causes of divergence. Still, check for differences in normalization, caching, quotas, data-store access, and system load. Asynchronous jobs are a design tool, not automatic proof that timing side channels have vanished.

## 6. A Discovery ID Is Not Proof of Ownership

Two objects are easily confused:

| Object | Role | Permitted Authority |
| --- | --- | --- |
| Request ID or discovery session | Links pre-verification actions, aids tracing | At most continuing the public UI within narrow scope |
| Verified recovery evidence | Proves a policy condition, such as access to a registered channel | Only executes the next step allowed by policy |

A `requestId` received directly by a caller cannot prove they own the entered email. Anyone can initiate a request for someone else's email.

If the API exposes `/account-recovery/requests/{requestId}`, never return states like `ACCOUNT_FOUND`, `SMS_SENT`, `MFA_REQUIRED`, or `NO_ACCOUNT` to someone merely holding a discovery ID. Return only general guidance, or omit tracking APIs altogether if unnecessary.

If setting a cookie for the pre-verification flow, that cookie is also not a login session. When using cookies, enforce appropriate protections such as `Secure`, `HttpOnly`, `SameSite`, short lifetimes, and request-forgery defenses suited to the application architecture. Never create a special cookie only when an account exists.

After the user provides valid evidence, the system may disclose info or unlock the next step within policy limits. Evidence must bind to the exact account, transaction, and purpose. Ability to read email does not automatically allow removing MFA, adding new passkeys, or replacing all contact details.

Discovery must never automatically change passwords, disable MFA, delete passkeys, revoke all sessions, or sign the user in. Those actions happen only at stages granted corresponding authority. Attaching session-destroying actions to a public request creates a denial-of-service vector against victims.

## 7. Generic Responses Must Pair with Abuse Controls

Hiding lookup results does not stop an attacker from requesting thousands of emails. Separate **public intake quotas** from **account-impacting quotas**.

### 7.1. Public Intake Quotas

Combine limits across network source, browser session, device signals, entered identifier, and overall load. Keys based on identifiers must be computed for every valid input, not only after finding an account.

To avoid storing raw emails in quota stores, a key can take the form:

```text
identifierKey = HMAC(serverSecret, canonicalIdentifier)
```

HMAC must use a server-side secret key and enforce access control; this does not make the data completely anonymous. Unkeyed hashes of emails with predictable domains can still be reversed against candidate lists. Normalization rules for quota keys must align with account lookup rules.

HTTP `429` may be returned when public policy applies equally to existing and non-existent identifiers. Do not return `Retry-After` computed from an account's private internal email budget. If using anti-bot challenges, trigger conditions should rely on public behavior, not on whether the account has MFA or exists.

### 7.2. Per-Account Send Quotas and Decisions

An account may need its own delivery budget, duplicate request coalescing, controls across identifier variants, and distributed-attack detection. When this budget is exhausted, the worker stops sending while the discovery response maintains the generic contract.

Do not lock sign-in functionality merely because many forgot-password requests arrive. Otherwise, an attacker can continuously disrupt others' accounts. Whether issuing a new challenge invalidates prior challenges should also be designed so a mere discovery request cannot easily break an ongoing transaction by the account owner.

Manual support instructions must retain identity verification requirements. Generic responses do not mean every unverified request escalates to an agent authorized to bypass security preconditions.

## 8. End-to-End Example: Lan Lost Her MFA Phone

Lan enters `lan@example.com` on the recovery page. Lan's account has a password and MFA, yet Lan lost her phone. An outsider can enter the exact same address.

Appropriate flow:

1. The API checks syntax and intake preconditions, then returns a generic notice.
2. Internally, the system locates the account, evaluates policy, and sends guidance via a registered channel if permitted.
3. The pre-verification screen still reveals neither MFA presence, backup codes, nor other devices.
4. When Lan supplies valid evidence from that channel, the system determines which actions that evidence suffices for. If resetting MFA requires extra preconditions, the flow still enforces them.
5. Credential changes and session controls occur under verified privileges at a later stage.

Now an outsider enters `not-a-user@example.com`, a syntactically valid address with no account. The API uses the exact same HTTP code, JSON structure, and guidance. The background worker finds no account and terminates without creating recovery privileges.

The difference—"Lan may receive mail, an unmatched address receives none"—is conditional behavior of a registered channel. The public API must not offer a side endpoint to ask whether mail was actually sent. Someone already controlling the mailbox or delivery infrastructure holds a different observation vantage point; generic responses do not promise hiding info from parties with that level of access.

A common mistake is writing: "We sent a code to the phone number ending in 42." If that screen appears right after entering an email, it simultaneously confirms the account, reveals partial phone digits, and discloses an SMS channel. Changing the sentence to conditional phrasing is still insufficient if the JSON still carries the masked phone number.

## 9. Verifying the Contract Without Creating Leakage Channels

Use test accounts and non-existent identifiers in an authorized environment. Never use real customer data to build test suites. Choose pairs of matching shape, similar length, and identical source conditions to reduce confounding variables.

| Scenario | What to Observe |
| --- | --- |
| Standard account vs. non-existent identifier | Identical codes, schema, guidance, cookies, and redirect rules |
| With MFA, passkey-only, or no fallback method | Attributes do not leak during discovery |
| Send-limited account or ineligible for self-recovery | No distinct error codes or counters appear |
| Same identifier submitted repeatedly | Public limits stay consistent; send budgets do not leak via status |
| Malformed inputs across groups | Identical pre-lookup validation rules |
| Slow or failing email provider | Public intake latency does not wait on delivery outcomes |
| Intake queue outage | Public errors follow service outage, not account existence |
| Querying by request ID, clicking resend, or going to support | Creates no bypass disclosing methods or account state |

For processing times, sample repeatedly, interleave group ordering, and record load, cache, and connection states. Compare distributions, medians, and percentiles rather than concluding from one measurement. If consistent differences emerge, trace their cause along the response path. Never pick an arbitrary millisecond threshold and call it an anti-enumeration guarantee.

Test both raw APIs and the UI: the UI may mask errors while the API leaks `404`, or the API may be uniform while the UI branches on a hidden field. Browser analytics tools, debug events, and progress-tracking pages can also leak internal outcomes.

Internal logs may retain outcomes like `NO_MATCH`, `POLICY_DENIED`, or `DELIVERY_SUPPRESSED` for investigation and operations. They must sit behind access controls, carry proper retention limits, and never reflect out to APIs. Never log recovery tokens, OTPs, secret-bearing links, or full sensitive payloads. Public dashboards must also not permit querying outcomes by email or discovery ID.

## 10. Design Mistakes to Spot

- **Changing copy only:** uniform body yet HTTP codes, headers, cookies, or redirects still differ.
- **Showing registered methods too early:** an "email, SMS, passkey" list generated from the account profile before verification.
- **Using a discovery ID to grant authority:** caller creates a request and uses that ID to change passwords or disable MFA.
- **Returning success based on synchronous mail delivery:** real-account path waits on the provider while missing-account path returns immediately.
- **Leaking internal quotas:** send counters, wait timers, or errors appear only for real accounts.
- **Blocking sign-in from public recovery requests:** enables disrupting victim accounts.
- **Opening bypasses through support:** a "didn't get a code" button leaks information or skips verification policy.

A design meets its goal when unverified callers receive clear, conditional guidance while account existence stays internal. The same response contract must hold across discovery, resends, and pre-verification continuation paths. Every recovery privilege must stem from policy-verified evidence, never from the system merely having accepted an identifier.
