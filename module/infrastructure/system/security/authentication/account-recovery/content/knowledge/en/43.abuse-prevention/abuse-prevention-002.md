# Enumeration abuse — Account enumeration abuse through recovery flows

## 1. What is enumeration abuse?

**Account enumeration** is inferring whether an identifier belongs to an account in a system. In a recovery flow, information can leak through messages, HTTP status codes, processing times, displayed authentication methods, or the behavior of the resend feature.

**Enumeration abuse** occurs when that inference capability is exploited to probe many identifiers, validate target lists, or learn the security posture of a specific person.

For example, an endpoint accepts an email and returns:

```text
Account exists:
    "Code sent to phone number ending in 1234."

No account:
    "This email is not registered."
```

The caller has not had to prove control over the email yet already knows which emails are registered. For existing accounts, they also learn part of the phone number and that the account has an SMS recovery channel.

For an account recovery service handling lost passwords, MFA, passkeys, or authenticators, at least three categories of information must be protected:

- Account existence.
- Account status and recoverability.
- Authentication methods, contact addresses, or devices linked to the account.

Having a strong password or MFA on the account should not be treated as a reason to expose the information above publicly.

## 2. Why can account enumeration lead to takeover?

"Account exists" information is usually not enough to sign in by itself, but it can serve as preparation for other actions:

1. Attackers confirm which identifiers are actually in use.
2. Select accounts with more easily abused recovery methods.
3. Personalize phishing content based on exposed channels or status.
4. Send numerous recovery requests to create noise or lower user vigilance.
5. Combine with leaked passwords, inbox compromise, or support manipulation.

This is an illustrative threat model; it does not mean every mistyped email is an attack.

Beyond takeover risk, confirming that someone has an account on a service can also affect privacy. Therefore, the protection goal is not only preventing unauthorized login, but also limiting the information disclosed before sufficient authorization is established.

## 3. Generic responses must cover the entire observable interface

OWASP recommends generic authentication responses, including when an account does not exist, is locked, or is disabled. The guide also notes that different HTTP status codes can leak status even when displayed messages are identical. [OWASP, Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#authentication-and-error-messages)

### 3.1. Common leakage channels

| Observable channel | Example that may leak account status |
| --- | --- |
| Message content | "User not found" appears only for unknown identifiers |
| HTTP status code | Real accounts return 200; non-existing accounts return 404 |
| JSON fields | Only real accounts include `accountId`, `methods`, or `locked` |
| Redirect or URL | Only real accounts redirect to an OTP entry page |
| Cookies and headers | Only the existing-account branch issues a recovery cookie or special header |
| Processing time | Non-existing branch returns early; existing branch waits to send email |
| CAPTCHA | Shown only when the identifier matches an account |
| Resend limits | Only real accounts receive "too many codes sent" errors |
| Status lookup | Request ID reports "no account" at the next step |

Comparisons must examine the shape and semantics of responses. There is no requirement for random values like trace IDs to be identical; what matters is whether they carry information distinguishing account state.

### 3.2. An illustrative initiation response

For a syntactically valid identifier, the service might use:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Cache-Control: no-store

{
  "message": "If the information matches a recoverable account, instructions will be sent via the registered channel."
}
```

The message acknowledges receipt of the request under the endpoint's contract. It does not guarantee that the account exists, that an email has been sent, or that the caller has been granted a privileged recovery session.

This example does not mandate that every system use status code 202. What matters is designing public responses consistently across corresponding account states.

### 3.3. Errors that can still be presented separately

Invalid input format, missing required fields, or payloads exceeding size limits can still be reported if these checks do not depend on whether the account exists.

For example, the response "Invalid email address format" can be based purely on the input string. Conversely, "Valid email domain but user is not registered" already discloses account data.

It is not necessary to make every request in the system return the same HTTP status code. What must be avoided is using account existence or secret account state to create observable differences for unauthorized callers.

## 4. Processing time is a separate leakage channel

### 4.1. Early return can leak the execution branch

A common design:

```text
account = findAccount(identifier)

if account == null:
    return genericResponse()

token = createRecoveryToken(account)
sendEmailSynchronously(account.recoveryAddress, token)

return genericResponse()
```

Both branches share the same body but perform different amounts of work. Repeated observation allows inference from latency characteristics, even with network jitter.

OWASP recommends consistent messaging and uniform response times for forgot-password requests; noted options include asynchronous processing or avoiding fast-exit branches that leak information. [OWASP, Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#forgot-password-request)

### 4.2. Adding sleep does not solve the problem by itself

Waiting a random amount of time may add noise, but it does not prove the two branches are indistinguishable. If account-dependent work still occurs before the response, timing characteristics can persist.

Long waits on every request can also increase the number of open connections or resource-holding tasks. For a public endpoint, this is a cost that must be factored into the design.

An approach suited to this article's example is moving account lookup and notification dispatch off the direct response path while controlling queue admission capacity.

An asynchronous design still needs to account for resource limits, admission failures, and subsequent endpoints. It does not automatically guarantee the system is free of all side channels.

## 5. Illustrative asynchronous initiation flow

The following model is a proposal for the service in this article, not a mandatory standard architecture:

```mermaid
flowchart TD
    A[Public recovery request] --> B[Check size and syntax]
    B --> C[Source rate control and capacity]
    C --> D[Enqueue request into bounded queue]
    D --> E[Return generic response]
    D --> F[Internal processing worker]
    F --> G[Apply per-destination budget]
    G --> H[Look up account and policy]
    H --> I{Can instructions be sent?}
    I -->|Yes| J[Send via registered channel]
    I -->|No| K[End internally]
```

Notable design points:

- Both existing and non-existing identifiers go through the same public admission step.
- Do not wait for the email or SMS provider before responding to the sender.
- Do not create a recovery token or send email for a non-existing account.
- Ineligibility for recovery is handled internally, not turned into a JSON field leaking status.
- Data in the queue must be protected and have appropriate retention limits.

If the queue genuinely cannot accept work, the endpoint can report a dependency error reflecting overall infrastructure health. It should not return "accepted" when the contract promises durable acceptance yet data is actually lost.

Nor should the system spin up a heavy task for every user-entered string without limits. Making two branches look identical must not become an excuse for uncontrolled resource creation.

## 6. Rate limiting must curb abuse without becoming an oracle

### 6.1. Limit across multiple dimensions

Limiting by a single IP can burden users behind shared networks while remaining insufficient against distributed sources. Limiting only by account does not stop probing across many different identifiers.

The illustrative design uses these layers:

| Control dimension | Purpose |
| --- | --- |
| Sender source or source group | Limit one source from testing too many identifiers |
| Target identifier | Limit sending too many instructions to one person |
| Source combined with target | Control behavior focused on a single target |
| Endpoint or tenant | Protect processing capacity of a service scope |
| System-wide budget | Limit queue exhaustion and notification costs |

Specific thresholds should be chosen based on traffic and service impact. No single fixed number fits every system.

### 6.2. Do not create counters only when an account is found

Suppose the system increments a counter only for existing emails. After several attempts:

```text
Existing email:
    "You have made too many requests."

Non-existing email:
    "If the information matches, instructions will be sent."
```

The rate limiter has become an existence check.

One way to reduce this risk is to derive the budget key from the normalized input identifier without requiring an account match first. Both existing and non-existing identifiers are counted under the same rule.

Even so, counter state can still reflect prior activity. Applying the same rule is therefore not enough to justify exposing remaining attempts or reset times for a specific target publicly.

In this article's model:

- Source rate limits may produce a public response requiring waiting or completing a challenge.
- Per-destination limits are enforced internally by delaying, coalescing, or suppressing additional notifications.
- Public recovery responses do not disclose whether a target has hit its individual dispatch threshold.

### 6.3. Use 429 according to its semantics

HTTP 429 describes sending too many requests; the response may include `Retry-After`. The specification does not mandate a single way to identify senders or count requests. [RFC 6585, 429 Too Many Requests](https://www.rfc-editor.org/rfc/rfc6585.html#section-4)

In this example, a 429 response is based on the sender's source budget or public admission capacity, rather than appearing only when the identifier matches a real account.

Headers such as remaining quota, reset timestamp, and throttle reason must also be treated as part of the observable interface. Do not expose the victim's budget state in public headers merely because the response body is generic.

## 7. Identifier normalization and counter key design

### 7.1. Use the same identifier rules as the account system

Handling of whitespace, letter case, tenant-scoped identifiers, and service-supported rules must be consistent.

Do not automatically strip dots or everything after a plus sign on all email addresses. Alias rules depend on the system; wrong assumptions can merge two distinct identifiers or cause users to be charged to the wrong budget.

Anti-abuse normalization must not alter the identifier semantics defined by the login system.

### 7.2. Avoid using raw identifiers directly as log or cache keys

Pseudocode key example:

```text
canonicalTarget = normalizeUsingAccountIdentifierRules(input)

targetKey = HMAC(
    key = abuseLimiterSecret,
    message = encodeLengthPrefixed(
        "recovery-target-v1",
        trustedRealmId,
        canonicalTarget
    )
)
```

HMAC with a server-side secret key avoids putting raw identifiers into key names and reduces dictionary matching if only key names are exposed. It is not decryptable encryption, nor does it automatically render the data completely anonymous.

An unkeyed hash of an email address can be matched against a candidate email list. Replacing an email with a plain hash should not be considered sufficient data protection.

Counter keys need TTLs, size limits, and controls on the number of distinct targets. If every input string creates a long-lived key, a sender can grow memory consumption even without finding any account.

Source limits and global budgets should be applied early enough to reduce the ability to create unbounded per-target keys.

## 8. Pseudocode coordinating responses and internal processing

The following describes application policy, not complete production code:

```text
requestRecovery(httpRequest):
    input = parseWithBodyAndFieldLimits(httpRequest)

    if not hasValidIdentifierSyntax(input.identifier):
        return invalidFormatResponse()

    realm = resolveAllowedRealmWithoutAccountLookup(httpRequest)
    target = normalizeUsingAccountIdentifierRules(input.identifier)
    source = deriveSourceContextFromTrustedIngress(httpRequest)

    if not publicAdmission.tryConsume(source, realm):
        return genericRateLimitResponse()

    if sourceRiskPolicy.requiresChallenge(source):
        require validPublicChallenge(httpRequest, source)

    job = {
        realm: realm,
        protectedTarget: protectForQueue(target),
        operation: START_ACCOUNT_RECOVERY,
        acceptedAt: trustedServerTime()
    }

    if not boundedQueue.acceptDurably(job):
        return genericDependencyUnavailableResponse()

    return genericRecoveryAcceptedResponse()


processRecoveryJob(job):
    target = recoverQueueTargetForAuthorizedWorker(job)
    targetKey = derivePrivateLimiterKey(job.realm, target)

    if not targetDispatchBudget.tryConsume(targetKey):
        recordInternalOutcome(DISPATCH_SUPPRESSED)
        return

    account = directory.findByRealmAndIdentifier(job.realm, target)

    if account == null:
        recordInternalOutcome(NO_ELIGIBLE_DELIVERY)
        return

    if not recoveryPolicy.mayStartDelivery(account):
        recordInternalOutcome(NO_ELIGIBLE_DELIVERY)
        return

    delivery = recoveryRequests.createOrCoalesceAuthorizedDelivery(account)
    dispatchToPreviouslyRegisteredChannel(delivery)
```

Key takeaways:

1. **Public admission does not depend on account lookup results.** Lookup happens on the internal processing branch.
2. **Dispatch budgets apply before deciding to send.** They do not produce a separate public message for real accounts.
3. **Senders do not choose an alternate delivery address.** Instructions go to a registered channel per policy.
4. **CAPTCHAs or public challenges depend on appropriate source and behavior signals.** Account existence alone must not decide whether to show a CAPTCHA.
5. **Accepting a request grants no recovery authority.** Sensitive privileges still require evidence and subsequent steps.

In real implementations, budget and coalescing operations must tolerate concurrent requests. `tryConsume` should not be implemented as a non-atomic read-then-write.

## 9. Do not shift the vulnerability to the next step

### 9.1. Resending instructions

If initiation returns a generic message but the "Resend" button returns "Account does not exist", enumeration remains possible.

Resend limits, error templates, and redirects must respect the same information boundary before the caller presents sufficient evidence.

In addition, each new public request should not automatically invalidate all previous valid instructions. Otherwise, someone else can repeatedly submit requests to disrupt the victim's recovery process.

Request coalescing, token lifetimes, and the number of allowed concurrent tokens need to be designed together.

### 9.2. Lookup by request ID

A random tracking ID does not automatically prevent enumeration. If a status endpoint returns:

```text
request A -> EMAIL_SENT
request B -> ACCOUNT_NOT_FOUND
```

then someone who initiated both requests still receives the information hidden at the first step.

This article's model does not expose per-account delivery status to unauthorized callers. If a public reference ID is needed, that ID must not become authorization to read recovery case details.

### 9.3. Displaying partially masked methods and contacts

Information such as "email starting with a", "phone number ending in 1234", "passkey enabled", or "SSO-only account" is still account data.

Do not treat partial masking as sufficient justification to disclose it immediately after entering an identifier. The service must define what evidence authorizes showing that data and display only what is necessary.

### 9.4. Other product surfaces

Login, registration, username-check, and customer support endpoints can leak the same information through other paths. Protecting one recovery endpoint does not prove the entire product prevents enumeration.

Within the scope of recovery design, this dependency must be documented to coordinate policy. Do not claim system-wide security merely because a single message string was changed.

## 10. Dispatch throttling and account locking are two different actions

Temporarily blocking further emails is not synonymous with locking the account's ability to sign in.

If an unauthenticated caller can get a victim locked out by sending many recovery requests, the anti-enumeration mechanism has created a denial-of-service capability.

In the illustrative design:

- Public request limits protect ingestion infrastructure.
- Per-destination limits reduce harassment and notification costs.
- Unverified recovery requests do not change passwords, disable MFA, or revoke the victim's sessions.
- When there are signs of actual takeover, incident response procedures use separate evidence and policies.

Users should be guided to check the address entered, wait according to general policy, and use secure support channels if they do not receive instructions. Support staff should also avoid confirming account existence based solely on an unverified inquiry.

## 11. Observe abuse while minimizing data

Useful activity patterns:

| Activity pattern | Possibility to examine |
| --- | --- |
| One source probing many different targets | Account list enumeration |
| Multiple sources converging on one target | Disrupting recovery or harassing a victim |
| Repeatedly switching endpoints after being throttled | Seeking paths with weaker controls |
| Traffic spike accompanied by notification cost spike | Abuse of sending functionality |
| Many requests with malformed identifiers | Automation or integration bugs |

These are signals, not definitive conclusions about individual senders. Multiple people may share a network; a legitimate user may also change IPs or mistype repeatedly.

Logs should prioritize event types, service scope, control decisions, and data-minimized references. Limit logging raw identifiers, tokens, email bodies, or OTPs.

Metrics should distinguish accepted requests, coalesced notifications, actual dispatches, and dependency errors. Do not infer takeover counts solely from throttled request counts.

Internal data indicating whether an account is real must have restricted access. Do not let a dashboard, debug endpoint, or response header re-expose classification results.

## 12. Applied scenarios

**Scenario A — Same body, different HTTP codes:** real emails return 202, unknown emails return 404. Existence-based differences in the public response contract must be removed; changing only the message text is insufficient.

**Scenario B — Limiter only counts real accounts:** after several tries, only existing accounts receive a "too many codes sent" error. Counter keys must be derived from input, and per-destination budgets must not be exposed publicly as an account lookup oracle.

**Scenario C — User mistypes email:** the system returns generic guidance, lets the user edit the input, and offers appropriate help. It does not need to reveal whether an account exists to help a user fix a syntax error.

**Scenario D — Queue is full:** the service throttles admission based on overall infrastructure health. Do not look up the account first and return overload errors only for real accounts.

**Scenario E — Recovery is flooded:** the service coalesces or throttles notifications per destination while preserving authorization boundaries. Unauthenticated callers must not be able to use request floods to lock accounts or cancel all valid sessions.

## 13. Self-check questions

1. Why can identical messages still leak account existence?
2. When does an invalid-format response not create account enumeration?
3. Why is adding a random wait time alone insufficient to address timing side channels?
4. How can a per-destination rate limiter turn into an oracle?
5. Why must request IDs and status endpoints obey the same information boundary as the initiation step?
6. Does partially masking a phone number automatically make it safe to expose publicly?
7. How can you limit recovery emails without allowing strangers to lock a victim's account?

The core point is controlling information across the entire observable flow. Generic responses, appropriate processing paths, anti-abuse budgets, and authorization boundaries at subsequent steps must work together so unverified callers cannot use recovery as an account lookup tool.
