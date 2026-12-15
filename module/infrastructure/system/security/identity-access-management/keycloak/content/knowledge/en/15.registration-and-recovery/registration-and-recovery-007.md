# Preventing Account Enumeration, Mail Spam, and Automated Abuse

A Forgot Password form can verify tokens properly yet still become a tool for sending thousands of emails to a victim. A registration page with CAPTCHA can still disclose which employees hold accounts. A system with strict login lockouts can still be flooded with bot-created new accounts.

In the Keycloak centralized identity management platform, protecting registration and recovery requires controlling what information the system discloses, how often actions can execute, and the cost incurred at each step. This lesson explains how to design those protective layers for realms, clients, and email-sending flows, independent of application language or framework.

## 1. Three abuse categories to distinguish

| Category | What does the attacker want to achieve? | Example in registration and recovery |
|---|---|---|
| Account enumeration | Learn whether an identifier exists or what state it is in | Comparing messages when entering a registered email vs. a non-existent email |
| Mail abuse | Harass recipients, inflate costs, or damage sender reputation | Resending verification emails hundreds of times to the same mailbox |
| Automated abuse | Perform high volumes of actions at low cost | Bulk account creation, distributing recovery requests across many IPs |

All three can combine. A bot first discovers existing emails, then floods those users with recovery emails. Another botnet uses distinct addresses to bypass per-recipient limits while exhausting the entire realm's SMTP quota.

No single toggle solves all of these. You must know precisely which layer controls public disclosure, which limits mail sending, and which protects service availability.

### Assets to protect

For the Registration and Recovery chapter, consider at minimum:

- Privacy of the account directory and account states.
- Access for legitimate users, including those who forgot their passwords.
- Recipient mailboxes, sending domain reputation, and email provider quotas.
- Keycloak resources: CPU, connections, authentication sessions, and database.
- Downstream application resources: licenses, promotions, storage, or data granted upon registration.
- Per-tenant availability when one tenant is under attack.

Email verification proves mail receipt capability at verification time per the workflow. It does not prove one account per person, eliminate bots, or by itself govern eligibility for business promotions.

## 2. Account enumeration across multiple channels

### 2.1. Messages visible on the UI

These two responses create a direct oracle:

```text
Email A: Account not found.
Email B: Recovery email sent.
```

For a public recovery request, use a conditional message:

> If the information matches an eligible account, the system will send recovery instructions. Please check your inbox and spam folder.

This message does not confirm whether the account exists, is active, uses a local password, or is linked to an external identity provider.

Consistency must cover locked accounts, disabled accounts, unverified emails, and accounts with no password recoverable in Keycloak. Do not turn every internal state into a distinct public message.

### 2.2. HTTP, redirects, and hidden data

Even when two pages share identical wording, an attacker can still compare:

- HTTP status codes, target URLs, and redirect chains.
- Error codes or fields in JSON payloads.
- HTML content, hidden elements, response sizes, and cookies set.
- Response latency and behavior under repeated calls.
- Messages in another language or on another application sharing the realm.

Principles for uniform responses and avoiding distinguishable differences between existing and non-existing accounts are covered in the [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#authentication-and-error-messages).

Changing wording in a theme does not prove the entire flow resists account enumeration. Server-side processing layers and application endpoints must be checked simultaneously.

### 2.3. Timing differences

For example, a lookup branch finding no account returns immediately, while an existing-account branch waits on SMTP. Across repeated probes, that difference becomes a signal even with identical text.

Reduce exploitable differences without aiming for every request to take the exact same millisecond. In a custom orchestration architecture, asynchronous mail dispatch can decouple public response times from SMTP. However, that requires deliberate design and queue bounding; it is not claiming Keycloak natively ships such an email queue out of the box.

Adding a random sleep does not fix every timing side channel. When the existing-account branch remains consistently slower, an attacker can average multiple samples to filter out noise. Long waits also tie up connections and server resources.

### 2.4. Registration is a harder product decision

A **Username already taken** message helps users pick a new name while also revealing that the name exists. An auto-login flow right after account creation can also distinguish new accounts from existing ones, even if initial wording changes.

If the account list carries strict privacy requirements, you can design a workflow starting with email that returns the same public acknowledgment and sends appropriate instructions solely via the mailbox. This requires designing the full registration lifecycle, existing-account handling, verification, permissions, and mail delivery. It cannot be achieved merely by editing one Keycloak message string.

If the product still needs duplicate-name feedback, document what information is exposed and limit large-scale harvesting. Do not claim full anti-enumeration protection while keeping that distinguishing channel open.

## 3. Scope of built-in Keycloak mechanisms

### 3.1. Brute Force Detection protects credential guessing

In the Admin Console, check **Realm settings → Security defenses → Brute force detection**. Depending on version and configuration, Keycloak can apply temporary or permanent lockouts after failed authentication attempts exceed a threshold. Documentation also notes the risk of attackers intentionally triggering lockouts for denial of service. Refer to [Server Administration Guide: Brute force attacks](https://www.keycloak.org/docs/26.6.4/server_admin/#_brute_force_attacks).

This mechanism is not proof that all registration actions, recovery requests, or email resends have proper rate limits. Test every actual operation path.

Specifically, never lock an account simply because someone submits many Forgot Password requests for it. Anyone knowing a victim's email can trigger those requests; tying them to login lockouts gives attackers another way to block legitimate users.

### 3.2. CAPTCHA in the registration flow

Keycloak integrates reCAPTCHA for the registration flow. When using it, verify the flow bound to the realm, the corresponding execution, key configuration, domains, and actual theme. Supported options depend on version; instructions are in [Server Administration Guide: Enabling reCAPTCHA](https://www.keycloak.org/docs/latest/server_admin/#_recaptcha).

A CAPTCHA enabled at registration does not automatically protect Forgot Password, resend buttons, or custom APIs. Each path must be evaluated separately. Where a flow needs CAPTCHA and the platform lacks a built-in component for that spot, build proper server-side integration rather than merely injecting an HTML widget.

### 3.3. Other supporting settings

Review realm and application policies:

| Component | Role | Limitation to remember |
|---|---|---|
| Enable/disable self-registration | Decides whether users may self-create accounts | Disable only when business requirements allow |
| Email verification | Requires proving mail receipt before relevant permissions | Bots can still own many mailboxes |
| Required actions | Forces completion of needed steps before continuing | Does not replace limits on email issuance frequency |
| Default roles and groups assigned at creation | Limits privileges granted to new accounts | Low-trust accounts must not get broad privileges |
| Admin privileges and mail-sending services | Restricts who can create users or trigger emails | A leaked admin API can bypass public flows |
| Events and logs | Provides investigation evidence | Logging alone does not block abusive requests |

Never rely on hiding UI buttons as the sole safeguard. The underlying server path must still enforce policy.

## 4. Place limits at the right layer

A defensive architecture can include these layers:

```mermaid
flowchart TD
    A[Browser or application] --> B[Gateway or reverse proxy]
    B --> C[Keycloak flow and appropriate orchestration component]
    C --> D[Decision to issue and send mail]
    D --> E[SMTP or email provider]
    B --> F[Traffic and quota monitoring]
    C --> F
    E --> F
```

Gateways typically suit coarse traffic rate limiting, request sizes, and connection limits. Flow-aware layers suit limits by identifier and action type. The mail-sending layer must govern actual outbound email counts.

Not every Keycloak deployment has an orchestration service in the middle. If using native Keycloak flows, identify where each control can be enforced via supported configurations, gateways, or properly designed extensions. Never craft direct requests to internal action URLs to bypass Keycloak's authentication session and validation checks.

### 4.1. Why IP-only limiting is insufficient

A single IP can represent an entire school or enterprise behind NAT. Thresholds set too low block legitimate users from registering. Conversely, distributed bots can send a few requests per IP and still generate massive outbound mail.

Combine multiple dimensions:

| Limiting dimension | Protects against | Risk to manage |
|---|---|---|
| Access source | One source flooding requests | NAT, shared proxies, IP rotation |
| Submitted identifier | Many sources targeting one mailbox | Wrong identifier normalization or state leaks via responses |
| Internally resolved account | Email and username pointing to the same account | Apply internally only; never leak account existence via error codes |
| Realm or tenant | One tenant generating excessive actions | Large tenants have higher legitimate traffic |
| Action type | Spamming one feature like verification resend | Equivalent operation paths might be missed |
| Global outbound mail budget | Protects provider and system-wide deliverability | Needs prioritization and isolation to prevent cascading impact |

Limiting by email domain can help detect anomalies but requires caution: one large corporate domain does not equal one user.

### 4.2. Illustrative thresholds

Sample policy for operations teams to discuss:

```text
Same identifier, same email type: 60-second cooldown
Same identifier: maximum 5 emails per hour
By access source: dedicated quotas per action type and risk level
By realm: email issuance budget within a time window
System-wide: concurrency limits, queue depth, and send rate
```

This is an illustrative policy, not default Keycloak configuration keys. Units, windows, and thresholds must be selected from real traffic and load testing.

Enforce quotas server-side. Disabling a Resend button for 60 seconds in the browser is only a UI helper; an HTTP client can ignore it.

### 4.3. Non-existent identifiers must also be handled consistently

If only existing emails hit rate limits and return `429`, attackers can enumerate accounts through repeated requests. Separate two decisions:

- Public limits by source and input identifier, evaluated uniformly before disclosing any account lookup result.
- Internal mail-sending limits after determining account eligibility, with a public outcome that never reveals whether mail was sent, coalesced, or suppressed per account.

Not every overload notice must be hidden. You can return a source-based rate-limit response across all identifiers under the same policy. What must be avoided is letting rate-limit differences disclose whether an account exists.

## 5. Identify access sources and identifiers accurately

### 5.1. IPs must come from a trusted proxy chain

If Keycloak sees only the load balancer's IP, IP-based limits may inadvertently apply to all users at once. If the system trusts any `X-Forwarded-For` sent from the Internet, bots can spoof a fresh IP on every request.

Define the trusted proxy chain, block paths bypassing the protective layer, and configure header overriding/handling accurately for the topology. Official documentation details forwarded header constraints and trusted proxies in [Configuring a reverse proxy](https://www.keycloak.org/server/reverseproxy).

Do not blindly copy header settings between TLS termination and TLS passthrough. Those two topologies differ in what they can observe and modify on requests.

### 5.2. Normalize according to the system's identity rules

A user may vary letter case or whitespace to evade naive counters. However, arbitrary normalization can merge two distinct identifiers.

Limit-key generation must align with the realm's lookup rules. Never automatically strip all dots or `+` suffixes across every email address; alias rules differ across providers and domains.

If both username and email can start recovery, consider sharing an internal counter once the account is resolved server-side. Otherwise, each identifier form gets its own quota and total outbound mail increases.

### 5.3. Counter keys are also data to protect

One design option is deriving keys from normalized identifiers using HMAC with a server-side secret key:

```text
identifier_key = HMAC(secret, realm || action || normalized_identifier)
```

This is an illustrative formula. In implementation, use unambiguous encoding of components rather than naive string concatenation. The HMAC key must be protected and rotated on a schedule aligned with counter lifetimes.

Plain unsalted hashes of emails can still be matched against common email lists. HMAC reduces offline matching if someone reads the counter store without the key. It does not make counters public data or remove the need for access controls.

## 6. Stop mail abuse at issuance time

OWASP recommends protecting forgot-password requests from excessive automated submissions while not modifying account state before the user presents valid proof. See [Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#forgot-password-request).

For Keycloak, include all outbound mail triggers in scope:

- Forgot Password requests.
- Registration verification emails and resend operations.
- Required-action emails issued by administrators or services.
- Support portals, sync jobs, or application APIs authorized to invoke corresponding admin operations.

A rate limit on the public page will not stop an abused backend from invoking mail sending with admin credentials.

### 6.1. Coalesce clicks and prevent duplicate processing

Within a short window, multiple clicks for the same action can be coalesced into one send request. Protect both layers:

1. Check cooldown and issuance budget before creating side effects.
2. Use synchronization or atomic operations so two concurrent requests cannot both slip past.

Across multiple instances, in-memory counters inside each instance do not enforce a cluster-wide quota. Shared state stores or distributed rate-limiting mechanisms must have proper semantics.

When using queues, account for workers retrying after errors and providers returning ambiguous delivery outcomes. Never claim exactly-once email delivery if retries can produce duplicates. Limit duplicates using task IDs, outcome tracking, and bounded retry policies.

### 6.2. Control retries and overload

A failing SMTP server should not lead to unbounded retries that burst thousands of stale emails when service recovers. Define retry counts, backoff intervals, maximum task age, and recovery budgets.

For messages carrying action tokens, queuing delays also eat into the user's usable link window. When using a separate dispatch coordinator, consider when to ask Keycloak to generate the email so tokens are not minted and left sitting idle too long. Never alter signed token contents to extend lifespan.

When the rate-limit store or CAPTCHA service fails, decide upfront per action whether to fail closed or degrade gracefully. Bounded emergency local budgets, degraded modes, or temporary notices can be used. Never let an anti-abuse failure silently open unlimited outbound mail.

### 6.3. Email content can also be abused

Never insert arbitrary user-supplied input into email subjects or bodies. Uncontrolled display names, organization descriptions, or URLs can turn legitimate system emails into phishing vehicles.

Keep email purposes clear, build URLs from allowed hostname and client settings, and safely encode dynamic data for its rendering context. Never expose a public API letting callers pick arbitrary recipients, realms, and message content to send under the organization's domain reputation.

## 7. CAPTCHA and risk signals

CAPTCHA raises automation cost but can be bypassed, solved by click farms, or hinder legitimate users. Place it alongside rate limits and observability.

Implementation criteria include:

- Results verified server-side before the protected side effect occurs.
- Active registration flow genuinely contains the required execution step.
- Custom themes still support verification challenges and error handling.
- A policy exists for when the provider is unreachable or returns errors.
- Accessibility, devices, networks, and user regions are evaluated.
- Never treat loading JavaScript or submitting a form field as proof the challenge passed.

When using risk scoring, combine signals such as frequency, source dispersion, distinct identifier counts, and action outcomes. User-Agent headers and isolated browser fingerprints are easily spoofed.

Verification requirements can step up on high-risk requests. However, trigger rules should not differ solely by whether an account exists, since challenge appearance itself creates another enumeration oracle.

## 8. Limit the blast radius of bulk registration

Blocking bots at the front door and restricting post-registration privileges complement each other. If newly created accounts immediately receive costly resources, even a few bots slipping through cause damage.

In Keycloak and applications, clearly define:

- Which default roles/groups are assigned at account creation.
- Which conditions must be satisfied before real access is granted.
- Which permissions require separate approval or business checks.
- Which one-time resources are granted and based on what trusted signals.
- How long incomplete accounts or registrations are retained and under what cleanup policy.

Applications must enforce these conditions using trusted data and permissions. Simply hiding UI buttons when email is unverified does not protect business APIs.

In multi-tenant realms, quotas need proper isolation. One abused tenant should not exhaust another tenant's email budget. Also maintain an aggregate cap so creating many tenants does not infinitely multiply outbound mail capacity.

In identity-linking flows, never merge accounts just because a bot supplied the same email string. Linking decisions must rest on provider trust level and account verification workflows; anti-bulk-registration defenses must never weaken identity linking.

## 9. An illustrative coordination algorithm

The pseudocode below outlines logic for a request-semantics-aware component. It is neither built-in configuration nor Keycloak internal source code.

```text
handle_public_recovery(request):
    context = resolve_trusted_realm_and_action(request)
    validate_request_shape_and_flow_state(request)

    source = resolve_source_from_trusted_proxy_chain(request)
    identifier = normalize_using_realm_policy(request.identifier)
    input_key = protected_key(context, identifier)

    apply_source_and_input_limits_consistently(source, input_key)
    verify_required_anti_automation_controls(request)

    decision = evaluate_eligibility_privately(identifier, context)

    if decision.eligible:
        if reserve_send_budget_atomically(decision.account, context):
            issue_through_authorized_keycloak_flow(context, decision)
        else:
            record_internal_suppression_without_public_account_details()

    return_generic_public_outcome()
```

Key properties of the algorithm:

1. Realm, action, and access source are resolved from trusted context, never accepted arbitrarily from payloads to exercise admin privileges.
2. Public rate limits apply uniformly before any account lookup outcome can leak.
3. Budget checks and send reservations remain atomic under concurrent requests.
4. Mail issuance flows through authorized paths and preserves Keycloak's validation checks.
5. Internal outcomes retain enough detail for investigation while public outcomes never confirm account existence.

Having permission to call the Admin REST API does not mean a service may bypass recovery policy. That permission must be bounded by purpose, realm, and organization-authorized workflows.

## 10. Observability without creating new sensitive data stores

Useful metrics include:

| Metric | Question it helps answer |
|---|---|
| Requests by action and realm | Which feature or tenant is spiking unusually? |
| Distinct identifiers per source | Are there signs of account-list scanning? |
| Distinct sources targeting one identifier | Is there a mail-bombing campaign against one victim? |
| Requests, coalesced counts, and actual emails sent | Are limits actually reducing real side effects? |
| CAPTCHA outcomes by traffic slice | Are there abuse signals or false-positive blocks? |
| SMTP errors, latency, and backlog depth | Are legitimate users receiving usable emails on time? |
| Registration/recovery completion rate | Are new defenses causing legitimate users to drop off? |

Never log passwords, action tokens, access tokens, full URLs containing secrets, or SMTP credentials. Identifying data should be minimized, masked, or protected per investigative need; log stores require access controls and appropriate retention. See [OWASP Logging Cheat Sheet: Data to exclude](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#data-to-exclude).

For metrics, avoid using email, username, or IP as unbounded cardinality labels. Use aggregate metrics and store needed details in a separately protected event store.

Example organization-designed event schema:

```text
realm: workforce
operation: password-recovery-request
source_class: public-web
identifier_key: <HMAC_VALUE>
public_outcome: generic-accepted
internal_outcome: suppressed-by-recipient-budget
policy_version: recovery-2026-11
correlation_id: req-example-001
```

These field names and values are not default Keycloak events. During integration, verify actual event types and logs emitted by your deployed version rather than assuming every email emits a single prebuilt event with all desired fields.

An accepted `public_outcome` only describes what was returned to the browser. It does not assert mail was sent or that the user completed the workflow.

## 11. Adversarial scenario testing

Execute using test realms, team-controlled accounts, and an email sink or test domain. Never blast bulk mail to real user mailboxes to test rate limits.

### 11.1. Account enumeration testing

Prepare a set of identifiers covering existing, non-existing, disabled, unverified-email, and external-IdP accounts. Using identical request patterns:

- Compare public text, HTTP codes, redirects, and returned payloads.
- Check all supported languages and themes.
- Measure multiple timing samples under comparable conditions; do not conclude from a single request pair.
- Probe across cooldowns and quotas to verify rate-limit responses do not create an oracle.
- Check whether other APIs or support portals inadvertently return more detailed state.

The goal is catching exploitable differences. Do not force every flow onto one HTTP code if doing so breaks protocol contracts or hides real system failures; instead, design consistent public outputs per valid scenario group.

### 11.2. Mail abuse and automation testing

| Scenario | Result to verify |
|---|---|
| One source sending bursts | Rate-limited before resources exhaust |
| Many sources targeting one mailbox | Actual emails sent remain capped per recipient/account |
| One source probing many identifiers | Scanning detected and appropriately throttled |
| Users behind shared NAT registering | Not mass-blocked solely for sharing an IP |
| Case changes, whitespace, identifier variations | Counters align with lookup normalization rules |
| Username and email pointing to one account | Does not unintentionally multiply actual send quotas |
| Concurrent requests across multiple instances | Cluster-wide quotas hold |
| Bypassing UI and calling backend paths directly | Mandatory controls still apply |
| Spoofing forwarded headers | Does not alter trusted access source |
| SMTP or quota store failure | Degrades per policy rather than sending unboundedly |
| Worker reprocessing same task | Duplicates controlled with no retry loops |
| One tenant exhausts quota | Other tenants retain availability per design |
| Bot solves CAPTCHA | Post-registration privileges and side effects remain bounded |

Measure both blocked requests and actual emails dispatched. Systems can report many blocked attempts yet still send duplicates due to concurrency races or an unprotected secondary issuance path.

## 12. Rollout and abuse incident response

Operationalize the policy in steps:

1. **Map actions.** List registration, forgot password, verification resends, admin operations, and application APIs causing equivalent side effects.
2. **Baseline legitimate traffic.** Identify NAT cohorts, peak periods, and normal outbound volume per tenant.
3. **Verify sources and identifiers.** Fix proxy chains, normalization rules, and enforcement points before relying on counters.
4. **Apply by scope.** Set thresholds, cooldowns, and degradation policies; use observe-only mode if available to assess impact before broad enforcement.
5. **Test bypass paths.** Verify actions cannot be circumvented via other clients, equivalent endpoints, or excessive admin scopes.
6. **Track user outcomes.** Evaluate completion rates, actual outbound mail, false positives, and support tickets; tune based on evidence.

During an active mail-bombing campaign, lower budgets for the affected action or tenant, tighten challenges appropriately, and block confirmed abusive sources. Preserve recovery paths for legitimate users per organizational policy. Never lock out all targeted accounts simply because they receive many recovery requests.

Post-incident, audit email issuance sources, service permissions, tenant isolation, and sender reputation impact. Blocking only today's attacking IPs without per-recipient limits and aggregate budgets allows the same abuse to return from new sources.

Effective defense shows in three measurable outcomes: public responses cannot be turned into an unauthorized account directory lookup; outbound mail and side effects stay bounded even under distributed bots; and legitimate users retain reliable registration and recovery paths.