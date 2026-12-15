# Validating account recovery requests

## 1. Purpose and scope

In the **Initiation Requests** chapter, a recovery request is the opening message when a user loses a password, MFA device, passkey, or another authentication factor. **Recovery request validation** is the process by which the server checks whether that message can be accepted and routed to a verification step under policy.

A well-formed request does not prove the sender owns the account. Someone who knows the victim's email address can also send a properly structured request. Therefore, validation at this stage only permits starting a restricted workflow; it does not grant permission to reset a password, remove MFA, add a passkey, or sign in.

After this lesson, learners should be able to:

- Distinguish syntactic validation, business-meaning validation, and ownership verification.
- Design a small, explicit input contract that accepts no client-asserted privileges.
- Bind requests to the exact tenant, account, purpose, and registered recovery channel.
- Accept requests without disclosing account existence or locking the victim's account.
- Handle rate limits, duplicate submissions, and account state changes before issuing recovery evidence.

## 2. Running example: losing a phone with MFA

Lan uses an application protected by a password and MFA. After losing her phone, Lan opens the recovery page, enters her email, and selects the reason that she lost her MFA factor.

The server can verify that the email is properly formatted and the reason is in the supported list. However, the server does not yet know whether the sender is truly Lan. The browser sending extra values like “verified”, “admin account”, or “send code to new email” creates no evidence.

A request like the following only expresses what the sender wants to do:

~~~http
POST /v1/account-recovery/requests
Content-Type: application/json

{
  "identifier": "lan@example.invalid",
  "requestedAction": "RECOVER_MFA_ACCESS"
}
~~~

After intake, the system must independently determine the account, available recovery options, and required evidence. If Lan can no longer use her registered channel, the system must go through a pre-designed fallback verification path. A new address Lan just entered cannot be treated as an already-trusted channel.

## 3. Three types of validation to keep separate

| Validation type | Question answered | Example | Maximum conclusion |
|---|---|---|---|
| Syntax and structure | Can the server parse the request unambiguously? | Valid JSON, no duplicate property names, lengths within bounds | Message can be parsed |
| Business meaning and policy | Does the request fit the account and permitted recovery flow? | Supported purpose, valid tenant, eligible active channel | Next step can be started |
| Evidence and authority | Has the sender met verification requirements for the specific action? | Valid evidence bound to the exact transaction | A policy-restricted recovery privilege can be granted |

In this lesson, the focus is on the first two rows. The last row is the boundary that the intake process must never cross on its own.

The internal condition can be expressed as a formula:

~~~text
eligible to start verification =
    input has valid structure
    AND tenant context is reliably resolved
    AND purpose is supported
    AND account is eligible under policy
    AND a suitable verification path exists
    AND abuse controls permit
~~~

The formula has no condition “the sender claims to own the account”. Nor does the result mean “immediately recovered”.

Furthermore, **public response and internal decision are two different things**. A well-formed request for a non-existent account may still receive a generic intake message, while internally creating no privileged recovery transaction.

## 4. Input contract: accept intent, not authority

An initiation API should accept the minimum information necessary. The table below is an illustrative contract, not a set of limits applicable to every product.

| Component | Illustrative rule | Rationale |
|---|---|---|
| Method and format | POST, JSON; bound body size before parsing | Avoid side effects via GET and avoid oversized inputs |
| identifier | Required string, length-bounded by identifier type | Resource control and lookup input specification |
| requestedAction | One value from a server-defined enum | Avoid arbitrary action names or overly broad recovery privileges |
| Out-of-contract fields | Reject under a consistent rule | Avoid accidentally mapping client data onto internal models |
| Idempotency-Key if supported | Clear length limit, scope, and retention lifetime | Support retries without repeatedly creating transactions or sending notifications |

For example, an implementation chooses an 8 KiB body limit and a 320-character identifier maximum. These are **illustrative design decisions**; they must be checked against the identifier types the product actually supports, while distinguishing raw body byte count from decoded character count.

Do not accept the following fields directly as decision sources:

~~~json
{
  "accountId": "account-of-victim",
  "tenantId": "another-tenant",
  "isVerified": true,
  "skipMfa": true,
  "recoveryLevel": "ADMIN",
  "deliveryEmail": "attacker@example.invalid",
  "callbackUrl": "https://attacker.example.invalid/collect"
}
~~~

If business logic requires a similar field, it must be defined and validated separately. For instance, a tenant code may be public routing information, yet the server must still verify that the tenant belongs to a valid serving domain and look up within the exact account namespace. Raw client-sent values must never be used to cross tenant boundaries.

### 4.1. Browser validation does not replace the server

The browser can guide the user to fix an email typo or choose a valid reason. Those checks aid user experience, but a sender can bypass the UI and call the API directly.

The server must re-check structure, data types, length limits, and value sets. If the gateway and service parse JSON differently, avoid ambiguous interpretations such as two `identifier` properties in the same object. Do not let one layer use the first value while another uses the last.

### 4.2. Do not bind payloads directly to account entities

Use a dedicated DTO for initiation requests. Do not pass the entire payload into an Account object or an automatic property-binding mechanism. Adding a field to the account model later must not inadvertently open write access to that field via the recovery API.

Lookup queries use parameterized queries or equivalent mechanisms, never string-concatenating identifiers into SQL. If validating formats with regular expressions, choose an evaluation method with bounded cost; abnormally long inputs must be blocked beforehand.

## 5. Normalizing identifiers without changing identity

Normalization ensures consistent lookups, but wrong normalization can route a request to a different account.

Apply the exact identifier policy the system used when registering and verifying accounts. Do not invent new rules solely for the recovery page.

For emails, distinguish the operations:

- Trim surrounding whitespace only if the product's identifier contract permits it.
- Handle domain parts, internationalized domains, and lookup forms according to established policy.
- Preserve or normalize the local part before `@` per existing account rules; do not assume all email providers behave identically.
- Do not arbitrarily strip dots or `+tag` parts to merge accounts.
- Do not fold two visually similar Unicode strings together simply because they look alike when rendered.

If the product supports aliases, alias relationships must be explicitly stored and verified. A string transformation alone does not establish an ownership relationship.

For example, if the system originally treated two addresses as two separate accounts while the recovery endpoint strips `+tag`, lookups can hit the wrong account. The right approach is to use the same canonical identifier index designed for the product, within the corresponding tenant scope.

Lookup values and display values also serve different roles. Never output raw identifiers in logs or error messages just to aid debugging.

## 6. Validating business meaning with server data

After receiving input, the server must load authoritative state instead of relying on sender assertions.

### 6.1. Binding tenant and account

Lookup keys may consist of a validly resolved tenant and a normalized identifier. The same email appearing in two tenants does not mean a request for tenant A is allowed to affect an account in tenant B.

For tenants inferred from hostname or gateway information, validate the serving domain and trusted proxy configuration. Do not treat arbitrary `Host`, `X-Forwarded-Host`, or Internet-supplied headers as authoritative routing data.

Once lookup succeeds, store the internal account identifier in the transaction. Subsequent steps use that bound relationship and never let the client swap `accountId` mid-flow.

### 6.2. Binding purpose

`requestedAction` is a declared need, whereas the permitted recovery method is chosen by the server.

| Need | What must be checked | What must not be inferred |
|---|---|---|
| Forgot password | Does the account have a local password and an appropriate reset path? | Permission to remove MFA after changing password |
| Lost MFA factor | Are there backup codes, remaining factors, or an alternative verification flow? | Knowing the email is enough to delete MFA |
| Lost passkey or device | Is there another passkey or a designed recovery path? | Permission to register a new passkey immediately upon submitting the request |
| Lost all factors | Is there an approved identity review or manual support workflow? | Ability to switch to a new channel without evidence |
| Account managed by an external identity provider | Which system is responsible for credential recovery? | That the application may create a local password to bypass that provider |

For instance, a federated-only account might have no local password. A forgot-password flow must not silently create a new password for that account. Guidance or redirection must still consider avoiding disclosing account status to unverified callers.

### 6.3. Binding recovery channels

Channels receiving links or codes must come from trusted records and remain eligible under policy.

Points to consider:

- Was the channel verified previously or only just entered?
- Was the channel recently changed and still restricted against recovery operations?
- Does the channel type meet the purpose and risk level of the account?
- Can the user still use that channel or must they go through an alternative workflow?
- Did channel status change between intake and evidence dispatch?

Do not return lists of emails, phone numbers, or account factor types immediately after entering an identifier. Even partially masked values can help someone guess information. Displaying channel details should be gated behind a verification level appropriate to the product's design.

### 6.4. Binding account state

An account disabled due to an incident or restricted by policy must not be automatically unlocked via a routine recovery request.

Distinguish at least these internal states: non-existent account, ineligible for recovery, eligible for self-service, requires additional review, and belongs to a different authentication system. These labels must not be included in public responses.

A transient database or risk-service failure is also not valid evidence. If conditions cannot be evaluated to decide safely, defer or deny sensitive steps per policy; never default to bypassing checks.

## 7. Public responses without disclosing accounts

The initiation endpoint usually does not require sign-in because the user has lost access. Consequently, it easily becomes an account enumeration tool if responses vary with lookup results.

For a well-formed request, an illustrative contract is:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Cache-Control: no-store

{
  "message": "If the information matches recovery eligibility, further instructions will be sent via the registered method."
}
~~~

In this design, the message neither confirms the account exists, nor that delivery succeeded, nor that the sender was verified. Status 202 describes intake for processing; it does not certify recovery completion.

Keep response behavior consistent across cases dependent on account state: not found, ineligible, restricted, or throttled by per-account sending limits.

Syntax errors can be returned separately if independent of the account, such as:

| Scenario | Possible public response |
|---|---|
| Body is not JSON or wrong data types | Consistent input error, such as 400 |
| Body exceeds limit | Size rejection, such as 413 |
| Unsupported content format | Format error, such as 415 |
| Sender exceeds budget applied independently of account | Source rate limit, such as 429 |
| Well-formed email but account does not exist | Same generic intake response |
| Real account but sending budget exhausted | Same generic intake response; send nothing extra |

Do not return 429 exclusively for “this account exists and is rate-limited”. If source rate-limiting policies depend on whether an account exists, that too can create a leak channel.

Beyond body content and status code, inspect headers, body length, redirects, and processing times. Performing lookups and notifications behind a queue can reduce observable differences, though it does not automatically guarantee equal timing. Do not treat a fixed sleep as a complete solution for all timing channels.

If returning a public receipt ID, the ID must be unpredictable and carry no information about the account. A receipt-check endpoint, if present, must also never disclose sensitive state that the initiation stage intentionally hid.

## 8. Abuse prevention before side effects

A structurally valid request can still be spam, a resource-exhaustion attempt, or preparation for account takeover.

### 8.1. Applying multi-dimensional limits

| Control dimension | Risk reduced | Signal limitation |
|---|---|---|
| IP, source network, or sender | Traffic spikes, automated API calls | Shared NATs and distributed bots exist |
| Target identifier or account | One victim flooded with notifications | Others can intentionally exhaust the budget |
| Notification channel | Concentrated email or SMS flooding | One channel may relate to multiple requests |
| Tenant and system-wide | Sending costs and wide overload | Prevent one tenant from impacting all others |
| Temporal behavior patterns | Sender probing many identifiers | Signals must be combined, not proof of ownership |

Limits must be checked before expensive or side-effecting actions. In multi-instance systems, check-and-increment on counters requires appropriate atomicity; using only per-instance in-memory variables can let parallel requests slip through.

CAPTCHA or anti-bot challenges can be applied based on risk. Passing a challenge only increases confidence that the request is less automated; it does not prove account ownership.

### 8.2. Do not turn controls into denial-of-service tools

Do not lock normal sign-in simply because there are many unverified recovery requests. Otherwise, anyone knowing an email could lock the victim's account.

Similarly, do not continuously invalidate all pending tokens just because a new initiation request arrives. An attacker could send repeated requests to invalidate a valid link the user just received. Policies for concurrent pending transactions, resend cooldowns, and evidence replacement must be clearly designed alongside anti-abuse budgets.

Hitting a limit should stop further dispatches or defer initiation per policy. It must never become a command to revoke sessions, remove factors, or alter credentials.

### 8.3. Browser context and proxies

If an endpoint relies on cookies or browser sessions, apply appropriate CSRF protections such as origin checks, CSRF tokens, and cookie attributes per design. CORS alone is not sufficient to block all cross-origin requests.

For completely anonymous endpoints, bulk sending and notification abuse must still be prevented; Origin checks alone do not replace rate limiting.

If using IP for risk evaluation, extract forwarded addresses only from a proxy chain configured as trusted. Client-supplied `X-Forwarded-For` headers are not trustworthy data.

## 9. Persisting decisions and asynchronous processing

An illustrative design separates public intake from internal processing as follows:

~~~mermaid
flowchart TD
    A[Receive request] --> B[Validate structure and context]
    B -->|Invalid structure| C[Return generic input error]
    B -->|Valid structure| D[Source intake controls]
    D -->|Exceeds source limit| E[Source rate-limit response]
    D -->|Accepted| F[Persist processing job durably]
    F --> G[Return generic intake response]
    F --> H[Internal account and policy lookup]
    H -->|Ineligible| I[Do not issue evidence]
    H -->|Eligible| J[Atomically check budgets and state]
    J -->|Allowed| K[Create pending-verification transaction]
    K --> L[Write dispatch task to registered channel]
    J -->|Not allowed| I
~~~

The diagram has no direct path from “valid structure” to “recovered”. Durable work here can be implemented with a queue or another task-persistence mechanism; never return success while keeping work only in process memory.

The pseudocode below illustrates the order of responsibilities, not complete implementation code:

~~~text
handleInitiation(httpRequest):
    envelope = parseBoundedRequest(httpRequest)
    input = validateStrictSchema(envelope)
    tenant = resolveAndValidateTenant(httpRequest)
    lookupKey = canonicalizeUsingRegisteredIdentityPolicy(input.identifier)

    enforceSourceAdmissionLimits(httpRequest.trustedSourceContext)

    enqueueDurably(
        tenant = tenant,
        lookupKey = lookupKey,
        requestedAction = input.requestedAction,
        callerRetryScope = validatedRetryScope(httpRequest)
    )

    return genericAcceptedResponse()

processInitiation(job):
    account = findAccount(job.tenant, job.lookupKey)

    if account is absent:
        recordMinimalOutcome("NO_ACTION")
        return

    decision = evaluateCurrentRecoveryPolicy(account, job.requestedAction)

    if decision does not allow initiation:
        recordMinimalOutcome("NO_ACTION")
        return

    transaction:
        recheckAccountAndChannelVersions(account, decision)
        enforceAtomicAccountAndDeliveryBudgets(account, decision.channel)
        deduplicateWithinValidatedRetryScope(job)
        request = createPendingProofRequest(
            accountId = account.id,
            tenantId = job.tenant,
            purpose = decision.allowedPurpose,
            channelReference = decision.channel,
            policyVersion = decision.policyVersion
        )
        appendDeliveryOutbox(request)
~~~

The pseudocode omits details of anti-bot challenges, risk evaluation systems, evidence storage, and notification dispatch. If an additional evaluation step is needed, add it to the policy before issuing evidence, without adding shortcuts based on caller-asserted data.

Characteristics to maintain during implementation:

- Persist transaction and dispatch task consistently, such as via a transactional outbox. Avoid a transaction failing to persist while the notification still gets sent.
- Select channels from server data. If a channel or policy changes after a job enters the queue, re-check before issuance or dispatch; stale jobs must not automatically switch to a new address.
- When multiple processes execute concurrently, limits and deduplication must defend against cross-instance races.
- Sender retries must not turn into multiple independent recovery privileges outside policy.
- If the queue cannot durably accept work, return an appropriate generic service error. Do not claim to have accepted work that is guaranteed to be lost.

Persisted state may include request ID, tenant, internal accountId, purpose, channel reference, creation time, expiration, policy version, and **PENDING_PROOF** status. This data is created or determined by the server; never copy raw client payloads into privileged transactions.

When a later step generates tokens or codes, evidence must be bound to the exact transaction, account, and purpose. A password-reset token does not implicitly allow removing MFA. Expiration, single-use, and atomic consumption must be enforced at the evidence verification and corresponding action execution steps.

## 10. Retries, duplicate requests, and state changes

Unstable networks can make users click again. Attackers can also intentionally generate many duplicate requests. The system must handle both without inferring that a retry is a new verification.

If `Idempotency-Key` is supported:

1. Validate key format, length, and retention period.
2. Scope the key within a server-established sender context, such as a random initiation session, bound with tenant and request content.
3. Never return another person's transaction solely because two parties chose the same key string.
4. Handle same key with different content via explicit rules, independent of whether the account exists.
5. Continue applying rate limits; changing keys must not replenish sending budgets.

Idempotency does not replace transaction locks, data constraints, or atomic counters. A design can still create two transactions if two processes both check “does not exist” before either commits.

Another scenario: a request is accepted at 09:00, but at 09:01 the account owner or security team changes account status or revokes the channel. At 09:02, the dispatch job runs. Data read at 09:00 is insufficient to authorize sending at 09:02.

The solution is to attach versions or state conditions to the transaction, re-check at critical issuance and execution points, and cancel or re-evaluate the request if conditions have changed.

## 11. Operational observability without leaking secrets

Logs should help explain why the system accepted, deferred, or declined to issue evidence, without becoming a store of authentication data.

Logs may record internal correlation IDs, operation type, outcome category, rate-limit decisions, and processing latency. Never log tokens, OTPs, full recovery links, or complete destination addresses in ordinary logs.

If correlating multiple submissions by identifier is necessary, use an exposure-reducing mechanism such as a keyed HMAC with managed keys and access controls. Unkeyed hashes of emails do not guarantee anonymity because the email space can be guessed and matched.

Necessary identifiers in queues remain sensitive data: restrict read permissions, protect the data, and set appropriate retention times. Do not put emails, phone numbers, or accountIds into high-cardinality metric labels.

Monitor at least structural error rates, source throttling rates, request volumes by tenant, actual notifications sent, and processing latency. Spikes should trigger investigation or anti-abuse tuning, never automatic relaxation of verification requirements.

## 12. Scenarios to verify during implementation

| Scenario | Expected outcome |
|---|---|
| Malformed JSON types or duplicate properties | Blocked before lookup or side effects |
| Two similar identifiers belonging to two separate accounts | Not merged by ad-hoc normalization rules |
| Existing vs. non-existent account, same contract input | No difference in account-status information in public responses |
| Client adds skipMfa or deliveryEmail | Does not alter policy or delivery channel |
| Same email across two tenants | Looked up and bound only within the valid tenant |
| Multiple concurrent requests for the same account | Limits and deduplication still enforce exact budgets |
| Continuously changing Idempotency-Key | Does not bypass sending limits |
| Someone floods recovery requests for a victim | Does not auto-lock sign-in, remove MFA, or revoke victim's sessions |
| Forged forwarded IP header | Does not override trusted source used by policy |
| Channel revoked while job is queued | No evidence sent to invalidated channel |
| Risk evaluation service or queue fails | Does not skip checks or report durable intake when unachievable |
| Request is only at PENDING_PROOF | Cannot change password, add passkey, or create a full sign-in session |

Anti-enumeration comparisons must inspect body content, HTTP codes, headers, and latency distributions over multiple calls. Lack of a timing leak cannot be concluded from a single pair of responses.

## 13. Applying to Lan's example

For Lan's lost-MFA request, the server first checks structure and source intake limits. After acceptance, it looks up within the exact tenant using the existing identity policy.

If the account is found and an eligible path exists, the system creates a pending-verification transaction for MFA access recovery. The delivery channel and evidence requirements are chosen from server data. A new address entered by the sender is not used in place of a trusted channel.

If the account is not found, is restricted, or has exhausted sending budgets, the public response still does not confirm those states. The system neither removes MFA nor revokes sessions merely because the request arrived.

When Lan completes evidence in the next step, the server must still verify transaction validity and specific operation authority. Resetting credentials, handling sessions, and registering new factors occur only at the step granted the corresponding authority.