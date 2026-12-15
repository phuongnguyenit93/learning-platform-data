# Automated recovery abuse

An account recovery flow typically has to accept requests from someone who is not signed in or has just lost an authentication method. This is a necessary condition to assist users who forgot their password, lost their MFA phone, or lost a device holding a passkey. However, that very public entry point also allows automated software to generate large volumes of requests at low cost.

**Automated recovery abuse** is the use of automation to exploit the recovery flow to cause harm: enumerating accounts, sending bulk emails or SMS messages, guessing codes, consuming resources, overwhelming support, or finding paths to replace authentication methods without authorization.

The design goal is to limit harmful behavior and the costs it generates, while preserving a viable recovery path for the account owner. A system that blocks bots but prevents a user who lost their device from recovering their account still fails to meet the purpose of the recovery flow.

## 1. Automation does not automatically mean abuse

Not every repeated or automated-looking request is malicious. A user might click resend because an email arrives late; an app might retry when the network drops; multiple people might access the service through a shared corporate network. Assistive accessibility tools can also interact differently from typical mouse movements.

Behavior must be evaluated in context:

| Observed behavior | Potential harm | Additional context to examine |
| --- | --- | --- |
| Multiple requests for one email | Flooding the victim's inbox | Actual dispatch cadence, transaction history, and retries |
| Multiple emails from one source | Account list enumeration | Range of identifiers tried and processing outcomes |
| One account targeted from many sources | Distributed abuse | Total traffic per account or destination |
| Multiple incorrect code entries | Evidence guessing | Total attempt count, not just request count on a single instance |
| Multiple support requests with identical content | Filling the queue or pressuring staff | Links between cases and verified evidence |
| Sharp spike in SMS provider calls | Budget exhaustion | Send count, retries, destinations, and cost limits |

A risk signal supports control decisions. It does not by itself prove the caller is an attacker, nor that someone who passed a risk check is the account owner.

## 2. Look at the entire recovery surface

Placing limits only on the "forgot password" button easily misses other paths leading to the same side effect.

Points that must be treated as part of the flow:

- Starting recovery by email, username, or phone number.
- Resending email, SMS, voice calls, or device notifications.
- Generating and answering challenges; entering tokens, OTPs, or backup codes.
- Selecting alternative methods when MFA or a passkey is lost.
- Uploading evidence and opening support cases.
- Confirming a password change, adding an authentication method, and completing recovery.
- Reading transaction status, canceling a transaction, and submitting "this wasn't me" responses.

Web APIs, mobile apps, and legacy endpoints may all call the same dispatch service. If each endpoint has an unlinked separate budget, switching endpoints can multiply the number of allowed dispatches.

Similarly, a single request that allows sending to multiple destinations can trigger multiple side effects. Limiting the request count is insufficient if the number of operations within a request is not bounded.

## 3. Separate the attack objectives

### Account existence enumeration

Callers test multiple identifiers and compare messages, HTTP status codes, payload sizes, response times, or rate-limit metadata. Simply changing wording to "if the account exists" is not enough if the rest of the response remains distinguishable.

### Channel flooding

Each request may be completely well-formed syntactically yet cause the system to send another email or SMS. The victim's inbox is harassed, important alerts are buried, and the service's sending reputation can be harmed.

### Evidence guessing

Requests trying tokens or short codes exploit the number of allowed attempts. If counters are tracked only by IP, the caller can distribute requests across sources. If creating a new transaction resets the total counter, per-transaction limits are also no longer sufficient.

### Resource and budget exhaustion

Lookups, token generation, database writes, file uploads, document verification, provider calls, and support handling all carry costs. OWASP API4:2023 emphasizes that API resources include pay-per-call third-party services, and highlights payload limits, operation rates, and integration budgets. See [Unrestricted Resource Consumption](https://api-security.owasp.org/editions/2023/en/0xa4-unrestricted-resource-consumption/).

### Triggering lockouts or forcing weaker paths

Malicious actors may repeatedly trigger recovery to expire the victim's links, lock the account, or create pressure for support staff to skip evidence checks. Defense mechanisms must not inadvertently grant those capabilities to unauthenticated callers.

## 4. Place controls before expensive side effects

The flow below is an illustrative design, not a mandatory process for every product:

~~~mermaid
flowchart TD
    A["Public request"] --> B["Limit input size and cost"]
    B --> C["Per-source and service-wide budgets"]
    C --> D["Normalize identifier per account rules"]
    D --> E["Policy by identifier, transaction, and channel"]
    E --> F["Decide allowed side effects"]
    F --> G["Bounded, deduplicated queue"]
    G --> H["Check dispatch budget at execution time"]
    H --> I["Send or process per policy"]
    F --> J["Consistent public response"]
~~~

Cheap checks capable of rejecting early should run before expensive steps. For example, limit body size before parsing large payloads; enforce dispatch count controls before calling providers.

The evidence verification path can be handled separately from the new-dispatch request path. A flood against the dispatch endpoint should not by default prevent a user holding a valid token from completing their transaction. The verification endpoint still needs appropriate limits to prevent guessing and protect resources.

A queue does not create safety by itself. An API that responds quickly by pushing every request into an unbounded queue merely moves the bottleneck downstream.

## 5. Use multiple limiting dimensions

No single rate-limit key fits all types of abuse.

| Control dimension | Objective | Limitation if used alone |
| --- | --- | --- |
| Properly identified network source | Limit one source from generating many requests | Shared networks are easily impacted; sources can rotate |
| Submitted identifier | Reduce continuous targeting of one identifier | Can be abused to exhaust the victim's budget |
| Registered destination | Limit actual emails, SMS, or calls | Requires careful handling when multiple accounts share a destination |
| Recovery transaction | Limit resends and evidence attempts within a single flow | Creating new transactions can bypass limits without an aggregate layer |
| Account and evidence family | Limit guessing spread across multiple transactions | Must avoid turning public attempt counts into a global login lockout |
| Tenant or organization | Prevent one group from exhausting shared resources | Requires fairness policies across groups |
| Provider and service-wide | Keep costs, queues, and capacity within limits | Global overload can impact legitimate users |

These dimensions work together. Do not sum per-endpoint limits and treat them as a total budget. Nor should you assume every dimension must trigger the same response when a threshold is exceeded.

Design example: exceeding the dispatch budget for a destination may cause the system to suppress additional dispatches during a cooldown period, while an already issued and still valid piece of evidence continues to be evaluated under its own policy.

Threshold values should be based on traffic, risk, channel latency, and the product's operational capacity. A fixed number copied from another system does not automatically become a suitable policy.

## 6. Rate-limit keys must reflect the true entity

If the same identifier has multiple valid representations and each uses a separate counter, a caller can spread requests across variants.

Normalization must follow the rules of the account system itself. Do not strip dots, drop everything after a plus sign, or lowercase every part of an email address if the identity model does not permit it. Incorrect normalization can merge two distinct accounts or misassociate recovery channels.

For source addresses, trust metadata only from configured proxies. Client-supplied headers are not proof that a request originated from the declared address. An IP address is also only a signal; it is not synonymous with a person or a device.

Internal keys can be generated using an HMAC over the normalized identifier, combined with a namespace for purpose and tenant. This avoids putting raw email addresses into key names or logs. It remains linkable data that requires access controls and retention limits; it should not be called anonymous data.

Counter stores need TTLs and caps on the number of keys. If every arbitrary string creates a long-lived record, the anti-abuse mechanism itself can become a target for memory exhaustion.

## 7. Public responses must not disclose account status

OWASP recommends consistent messages for existing and non-existing accounts, controlling timing differences, limiting excessive automated sending, and avoiding account changes before a valid token is presented. Reference [Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#forgot-password-request).

An illustrative message:

~~~text
If the information matches an account, recovery instructions
will be sent according to service policy.

Please check your registered contact channel before trying again.
~~~

Internal execution behavior can differ: if no account exists, nothing is sent; if the dispatch budget is reached, no additional notification is created. The public response does not need to disclose those details.

Content, status codes, headers, and latency must be considered together:

- Do not return "account limit reached" only for existing emails.
- Do not expose remaining per-account send counts on an unauthenticated endpoint.
- Do not return immediately for non-existing emails while waiting on a provider call for existing ones.
- When source-based throttling is needed, apply responses under the same rule across tested identifiers rather than letting the account lookup outcome decide whether a limit is revealed.

Asynchronous processing and structurally similar response paths help reduce differences. Holding every connection open with an arbitrary long sleep can increase the risk of resource exhaustion, so it should not be treated as a complete timing solution.

Non-existing identifiers also need to be counted within an appropriate probing budget, without creating unbounded state for arbitrary inputs.

## 8. Reduce amplification in the dispatch channel

In the illustrative design, the dispatch-request step and the actual-sending step are controlled separately:

1. Check the request's budget.
2. Determine whether a side effect is permitted to be created.
3. Reserve budget or hold a slot for the dispatch job using a consistent mechanism.
4. Prevent duplicate job creation within the defined scope.
5. Re-verify validity conditions when the job executes.
6. Record the outcome without placing secrets into logs.

A resend cooldown can reduce the number of notifications a victim receives. However, each rejected request should not automatically extend the wait time indefinitely; otherwise, an outsider can sustain a denial-of-service condition.

Do not automatically invalidate all active tokens on every new public recovery request. If a token-replacement policy is used, define who has authority to replace tokens and within which transaction. The goal is to prevent a victim from opening a valid link only to find it just invalidated by another request.

Idempotency can prevent a retry from creating two dispatches, but a client-supplied idempotency key is not a license to bypass budgets. Keys must be bound to operation scope and context while maintaining aggregate limits when callers rotate keys continuously.

Provider retries must also be bounded and accounted for in costs. When the delivery result is unclear, do not assume retrying is always free or produces no extra notification.

For email, do not complete an account change solely because a GET request was opened. Link scanners and preview features can also access URLs. For push notifications, avoid turning context-free confirmations into actions a user easily accepts just to silence alerts.

## 9. Progressive friction does not replace evidence

Interaction requirements can be increased when risk is high: delaying new dispatches, requiring completion of an anti-bot challenge, restricting costly dispatch paths, or routing to a managed support workflow.

These measures throttle service usage. They do not replace proof of account ownership.

Someone who passes a CAPTCHA may still be requesting recovery for someone else's account. A client with a "clean" history is also not permitted to register new MFA unless recovery requirements are met.

Anti-bot challenges must be verified server-side with appropriate scope and expiration. Simply hiding a button in the UI or trusting a client-sent `captchaPassed=true` field does not establish a control boundary.

Suitable alternatives are needed for users who struggle with challenges, lost their old device, or use accessibility tools. Alternative paths must still have budgets and verification procedures; they must not automatically become less protected paths.

User-facing messages should clearly state what can be done next. Avoid revealing scoring formulas, internal thresholds, or details that help tune evasion behavior.

## 10. Maintain consistency across multiple processing instances

A counter held solely in each instance's memory does not reflect total traffic. Concurrent requests can also both read "one attempt remaining" and both dispatch if checking and reserving budget are not atomic.

Decision points should rely on a shared mechanism with appropriate guarantees:

~~~text
Request A: requests to reserve a slot for a dispatch job to destination D.
Request B: concurrently requests to reserve a slot for the same destination D.

The control store grants only the number of slots allowed by the budget.
Only jobs with a valid reservation proceed to the provider.
~~~

This is a conceptual model. Implementation depends on the data store, queue architecture, and availability requirements. Reservation expiration, job cancellation, timeouts, and late delivery confirmations must all be accounted for.

API gateway checks are useful for external traffic, but side effects still require controls at the executing service. Queued jobs, internal endpoints, or alternative API paths must not inadvertently bypass the same policy.

When the anti-abuse component fails, fallback behavior must be defined in advance. Do not open unlimited SMS sending or automatically bypass evidence-attempt limits. The system can temporarily reduce new dispatch capacity, preserve protected status-reading paths, or prioritize transactions with valid evidence within system capacity.

Overload is not a reason to weaken verification requirements before changing a password, MFA, or passkey.

## 11. Do not turn controls into a tool to lock out the victim

An initial recovery request does not prove who is calling. Therefore, an outsider generating many requests should not automatically lead to:

- Locking login for the victim's entire account.
- Revoking all valid active sessions.
- Deleting or replacing authentication methods.
- Canceling all transactions the account owner is currently performing.
- Automatically elevating a case to "verified" simply because there are many urgent requests.

Evidence-attempt limits can stop a transaction or require new evidence per policy. That local reaction must be distinguished from locking all access capabilities on the account.

Once the account owner is verified and completes recovery, session or authenticator changes are applied according to the transaction's policy. That is an evidence-backed decision, unlike automatic side effects from a public request flood.

If manual support is needed, staff must see an aggregated history and a clear verification procedure. High ticket volume, urgency claims, or numerous bot-generated traces must not be treated as proof of identity.

## 12. Observe cost, effectiveness, and user impact

Blocked request counts alone are not enough to evaluate a mechanism. Blocking many requests while still sending thousands of SMS messages is a very different result from reducing actual dispatches.

Useful operational data groups:

| Group | Data to understand |
| --- | --- |
| Side effects | Jobs created, actual dispatches, retries, and corresponding costs |
| Behavior | Identifiers per source, sources targeting the same destination, failure rates |
| Capacity | Queue depth, latency, coalesced or suppressed jobs, control-store load |
| Experience | Legitimate user completion rate, resend count, and support demand |
| Policy | Decision types, policy versions, and categorized reasons |

Avoid using emails, phone numbers, or tokens as high-cardinality metric labels. Tokens, OTPs, backup codes, and URLs containing secrets must not be written to analytics logs.

Per-source or per-destination metrics need appropriate access controls and retention windows. When using network or device signals, also evaluate the impact on users sharing networks and users who just lost a device—precisely the group likely to lack trusted history.

Cost alerts should tie to concrete operational actions, such as throttling an abused channel or adjusting queue capacity. Do not automatically turn every alert into an account lockout.

## 13. Example: multiple sources flooding a single inbox

Ha loses her MFA phone and begins recovery. At the same time, an automated wave sends hundreds of requests for Ha's email from multiple network sources.

If limits are only per IP, each source may stay below the threshold while the total email count remains large. If each dispatch invalidates previous tokens, Ha might not even be able to use the instructions she just received.

In this design, source budgets block part of the traffic, destination budgets cap side effects, and deduplication keeps the queue from growing with every request. Public responses still do not disclose account status. New requests do not automatically revoke sessions or cancel valid evidence Ha is using.

When Ha opens the link and performs the verification step, the service applies a separate attempt budget along with the account's recovery requirements. Passing anti-bot controls does not automatically allow changing MFA; evidence still has to be fully verified.

If sending volume exceeds overall capacity, the system throttles the dispatch channel and protects transactions authorized to proceed under policy. Operational telemetry distinguishes blocked requests, actual notifications sent, and completed user recoveries.

This design treats automated abuse as a cross-cutting problem across the recovery flow: entry points, costs, side effects, and account-change authority must work together while keeping the account owner's path protected.
