# User enumeration

User enumeration is the inference of whether an account, username, email address, or identity exists in a system based on application responses. A login feature may return different messages for a non-existent account versus a wrong password. A password recovery page may confirm a registered email. A user lookup API may expose identifiers or account statuses. Every such discrepancy helps outsiders compile a list of valid identities.

Account information is often the first step in multi-stage attacks. Adversaries can use verified lists to target phishing, credential stuffing, password spraying, support social engineering, or account recovery abuse. In multi-tenant environments, learning which tenant an email belongs to can also disclose customer, employee, or partner relationships.

In this lesson, learners will:

- Identify user enumeration across touchpoints of the identity surface.
- Distinguish account-leakage signals from authentication errors and other attack patterns.
- Perform controlled testing using test accounts, synthetic data, and approved scope.
- Assess impact based on identity sensitivity, scalability, and downstream attack paths.
- Design consistent responses, abuse limits, and monitoring for account-probing indicators.
- Document evidence, remediate, and retest without disrupting real users.

## 1. What is user enumeration?

User enumeration occurs when a party can distinguish valid from invalid identities through one or more observable signals. Signals can appear in response bodies, HTTP status codes, redirects, response times, cookies, headers, rate-limiting behavior, or side effects such as dispatched emails and SMS.

For example, a login form might display "Account not found" when an email is unregistered and "Incorrect password" when the email exists. Even if both return HTTP 200, differing text suffices to confirm account existence.

Enumeration can also surface outside endpoints named "login." Registration, member invitations, forgot password, MFA recovery, profile lookups, contact syncing, admin APIs, or federated login flows can all inadvertently disclose identity state.

| Concept | Meaning | Distinguishing point |
|---|---|---|
| User enumeration | Determining whether an identity exists | Does not require knowing a password |
| Credential stuffing | Trying username/password pairs leaked elsewhere | Goal is authenticating with known credentials |
| Password spraying | Trying a few common passwords across many accounts | May leverage an enumerated account list |
| Brute force | Trying many secret values against one account or target | Focuses on guessing credentials |
| Account takeover | Seizing control of an account | Often a multi-step outcome where enumeration is merely a supporting step |

Enumeration does not prove an account was compromised. However, an accurate account list lowers the cost of subsequent attacks and sharpens targeting.

## 2. Why is this an identity attack surface issue?

The identity surface encompasses every point where a system accepts, verifies, recovers, manages, or publishes info about users and service accounts. User enumeration emerges when any point on this surface reveals more info than functionally necessary.

Common identity types:

- Customer, employee, administrator, and vendor accounts.
- Accounts scoped by tenant, organization, team, or workspace.
- Federated identities via SSO, SAML, OpenID Connect, or OAuth.
- Service accounts, workload identities, and API clients.
- Locked, suspended, unactivated, or verification-pending accounts.
- Deleted accounts still carrying references in archives or integrations.

Not every account status needs disclosure to callers. For instance, a system may return a generic confirmation that a recovery request was received while dispatching emails solely to registered addresses. The sender does not need to know whether the address exists to complete the initial step.

Risk rises when identities hold high privileges, tie to sensitive data, span multiple services, or connect to support and recovery workflows. Confirming an admin email exists lets attackers focus phishing on high-privilege targets.

## 3. Points that commonly leak account existence

| Touchpoint | Common leakage signals | Aspects to examine |
|---|---|---|
| Login | "User does not exist" vs. "Wrong password" | Body content, status code, redirects, timing, and cookies |
| Forgot password | Indicating registered vs. unregistered email | Messaging, processing time, response codes, and mail dispatch |
| Registration | Reporting address already in use | Handling duplicate accounts, verified vs. pending addresses |
| Member invitation | Revealing email already belongs to another org | Existence state within tenant and org-relationship exposure |
| MFA recovery | Revealing whether MFA is enabled or which factor type is active | Messaging, recovery options, and device state |
| Profile lookup | Returning name, avatar, user ID, or account status | Profile read authorization, bulk search, and tenant isolation |
| API and GraphQL | Discrepancies between valid and invalid user IDs | Error codes, JSON structure, data fields, and object authorization |
| SSO/federation | Distinct errors depending on IdP identity presence | Error codes, error descriptions, redirects, and tenant info |
| Customer support | Lookup scripts confirming email or phone number | Call center, chat, ticket scripts, and requester verification |
| Contact sync | Revealing which contacts use the service | Contacts access permissions, batch sync, and per-item responses |
| Webhooks/invitations | Responses varying by recipient | Processing status, callbacks, and emitted events |

A system might mask details on the login page yet leak account state through the recovery API or member invitation page. Assessments must therefore cover all workflows sharing the same identities and account store.

## 4. Types of enumeration signals

### 4.1. Response content and structure

Obvious differences include message wording, page titles, app error codes, JSON fields, content length, help links, and next-step names. Changing error prose while leaving a field like `user_exists: true` still leaks.

Example of two insecure responses:

```http
HTTP/1.1 404 Not Found
Content-Type: application/json

{"error":"account_not_found"}
```

```http
HTTP/1.1 401 Unauthorized
Content-Type: application/json

{"error":"invalid_password"}
```

Callers can differentiate account status without guessing passwords. On web UIs, the same issue surfaces via messages, button states, forms, or destination paths.

### 4.2. Status codes, redirects, and headers

Responses may share identical visible text yet differ in status codes, redirects, `Location`, `Set-Cookie`, custom headers, or cache behavior. For instance, an existing account redirects to an MFA prompt while a non-existing one returns to the login page. That redirect difference already discloses state.

When testing, inspect the entire response and redirect chain, not just the final rendered browser view. Check response headers, cookies, and cache controls. Identity info must not be cached publicly or shared across sessions.

### 4.3. Response timing

A system may return identical messages yet execute different code paths. For existing accounts, it may query the datastore, check status, hash passwords, or build sessions; for non-existing accounts, it returns immediately. Reproducible timing gaps become an observable signal.

Measure timing cautiously because network jitter, system load, caching, and test location inject noise. Never conclude from a single sample. In authorized test environments, compare a small set of samples under identical conditions and network paths; evaluate medians and distributions rather than just single averages.

### 4.4. Side effects and out-of-band notifications

A request may return identical responses yet trigger different side effects. For instance, an email is sent only when the account exists; a webhook fires only for valid users; or an audit record is created only in one branch. Testers can observe these side effects if they have access to test mailboxes or logs.

In live environments, probing can send emails/SMS to uninvolved real users, causing confusion or disclosing they hold accounts. Use organization-controlled test mailboxes and phone numbers, disable external delivery where possible, and document all permitted side effects.

## 5. Threat model and impact

A typical attack path may unfold as follows:

1. Attacker gathers a set of emails or usernames from public sources.
2. A login or recovery touchpoint reveals which accounts exist.
3. The list is cleaned and grouped by organization, role, or email domain.
4. The list fuels phishing, credential stuffing, password spraying, or support scams.
5. If an account is compromised, its privileges and dependencies unlock other data or systems.

Enumeration impact depends on the richness of leaked data and feasible follow-on steps. Factors to assess:

- Whether identities are customer, employee, admin, or service accounts.
- Whether leakage reveals existence alone or also tenant, status, role, and MFA method.
- Whether probing scales massively or faces auth, rate, and anti-bot limits.
- Whether data correlates with PII, public info, or prior breach data.
- Whether accounts access critical systems, sensitive data, or recovery functions for other accounts.
- Whether attackers can repeat probes across multiple IPs, devices, tenants, or APIs.

| Reference tier | Typical conditions | Remediation priority |
|---|---|---|
| Critical | Bulk confirmation of privileged or employee accounts; leaked info supports takeover paths for critical accounts; signs of active exploitation | Urgent remediation, high-priority identity protection, investigate follow-on activity, and assess data impact |
| High | Large-scale enumeration on customer/employee accounts; exposes tenant, status, or recovery factors | Fix leaking flows, curb abuse, review targeted identities, and elevate monitoring |
| Medium | Response differences exist under constrained conditions or specific access levels | Remediate per SLA, audit similar endpoints, and retest |
| Low | Signal appears only in restricted environments, test data, or to authenticated users with proper permissions | Document, confirm design intent, and monitor changes |

This is a reference framework. Final ratings must align with the organization's risk classification policy, data scope, and real-world exploitability.

## 6. Preparing for safe testing

User enumeration requires controlled testing because even a single login or recovery request can affect real users. Before starting, confirm:

- Explicit testing approval and clear endpoint, tenant, and environment scope.
- At least one valid test account and one guaranteed non-existent test identifier.
- Both identifiers are controlled by the test team; never use uninvolved real users' emails or phone numbers.
- Test accounts reflect needed states, such as active, locked, or pending, if testing per state.
- Mailboxes/SMS receivers belong to the test environment; all external dispatches are controlled.
- Defined caps on attempts, rate, duration, and an emergency stop contact.
- A method to record responses, headers, timing, and side effects without storing real passwords or tokens.

Build a test identifier matrix covering: active existing account; non-existing account; pending-activation account; temporarily locked account; disabled account; account in another tenant; and identifiers with varying casing or normalization if supported by the system.

Never probe using real email lists. Never test common or breached passwords to "confirm" accounts. The objective is checking whether responses distinguish status, not authenticating into others' accounts.

## 7. User enumeration testing process

### Step 1: Map touchpoints

List flows accepting or looking up identifiers: login, registration, forgot password, invitations, MFA recovery, profile search, APIs, SSO, and customer support. For each flow, note URL/route, HTTP method, identifier field, auth requirements, tenant context, and authorized user groups.

### Step 2: Select a test identifier pair

Pick one existing test identifier and one non-existing test identifier. Hold all other conditions constant: endpoint, method, payload, headers, session, tenant, device, and test timing. Vary only the identifier field being evaluated.

### Step 3: Capture responses

Record status codes, bodies, body lengths, headers, redirects, cookies, response times, and any out-of-band messages. If the system enforces CAPTCHA or rate limiting, note their state and do not attempt to bypass them. Stop increasing request volume once clear proof or unintended effects appear.

### Step 4: Controlled comparison

Compare responses for both identifiers. Normalize dynamic values like request IDs, timestamps, nonces, and CSRF tokens before comparing bodies. Pinpoint meaningful differences regarding account, tenant, MFA, activation state, or subsequent workflow steps.

### Step 5: Check reproducibility

If only timing signals or minor differences appear, repeat a bounded number of times under equivalent conditions. Evaluate stability and noise from caches, server load, network links, or anti-bot layers. Do not generate heavy load just to boost statistical confidence.

### Step 6: Assess blast radius

Check other flows sharing the identity service or API gateway. Determine whether one endpoint masks info while another leaks it. Expand testing strictly within approved scope using appropriate test identities.

### Step 7: Document and hand over

Store redacted requests/responses, timing evidence, comparison results, test conditions, and remediation recommendations. Assign confidence levels and clearly separate direct observations from exploitability inferences.

## 8. Testing specific channels

### 8.1. Login

Test how the app responds to identical login requests with valid vs. invalid test identifiers. Use the same dummy, non-loginable password for both cases. Never test real passwords.

Observe:

- Do messages differ between "account not found" and "wrong password"?
- Do status codes, redirects, headers, or cookies differ?
- Does an existing account advance to an MFA or secondary verification step?
- Do response times differ consistently after accounting for noise?
- Do rate limits apply uniformly per policy across cases?

Secure designs typically return generic messages like "Invalid login credentials." Internally, systems log exact reasons in access-controlled security logs for investigation.

### 8.2. Forgot password and account recovery

This is a common leak point because the service decides whether to send a recovery link or code. Public responses should confirm receipt of the request without disclosing whether the recipient holds an account.

Example appropriate message: "If this address is associated with an account, recovery instructions will be sent via the registered method." Answers should remain consistent for existing, non-existing, locked, or unactivated identifiers unless business and privacy reviews dictate otherwise.

Also check:

- Do status codes, bodies, redirects, or response times differ?
- Do response codes contain `user_id`, status, or non-delivery reasons?
- Can callers infer accounts by email/SMS dispatch presence?
- Do token-check endpoints disclose account status before verifying the user?
- Are recovery links expiring, single-use, and bound to the right account?

### 8.3. Registration and member invitations

Signup forms can expose existing emails. Invitation flows can reveal an address already belongs to a tenant or another org. Check responses for new addresses, registered addresses, verification-pending addresses, and already-invited addresses.

A design may return a generic message: "If an invitation can be sent, the recipient will receive instructions." Server-side, the system handles duplicates and tenant permissions while offering safe paths to log in or contact support when appropriate.

Never weaken account uniqueness rules, email ownership, or tenant checks solely to produce generic responses. Neutral messaging must pair with accurate server-side business logic.

### 8.4. MFA and factor recovery

Recovery flows can expose whether an account uses MFA, relies on SMS or authenticator apps, has a registered phone number, or uses security keys. This aids attackers in tailoring phishing campaigns.

Prior to identity verification, interfaces should minimize disclosure of enrolled factors. Once the user proves account control per workflow, partially masked recovery options aligned with policy can be shown. Every MFA change needs extra verification, security notifications, and audit logging.

### 8.5. APIs, GraphQL, and profile lookups

APIs can leak user existence via error codes, JSON fields, or processing times. For instance, `GET /users/{id}` might return 404 for non-existent IDs yet 403 for existing IDs the caller lacks rights to view. This creates an ID-probing oracle.

Evaluate:

- Whether the API needs to expose differences between non-existent and unauthorized.
- Whether authorization checks apply at object, tenant, and field levels.
- Whether search endpoints enforce result caps, pagination, rate limits, and field filtering.
- Whether GraphQL queries or errors confirm users, memberships, or emails.
- Whether APIs respond uniformly when targets sit outside the caller's tenant.

Error messages should help legitimate users without creating an account-lookup oracle for unauthorized callers. Admin endpoints may return detailed status to properly authenticated and authorized personnel.

### 8.6. SSO, federation, and tenant discovery

Identity provider selection screens, tenant discovery, and federation endpoints can reveal which organizations or email domains use a service. OIDC/SAML errors or IdP messages can also confirm whether an identity is provisioned.

Check `error`, `error_description`, redirect URIs, login hints, and tenant info in responses. Avoid exposing internal reasons or sensitive provisioning states to unauthenticated callers. SSO flows must preserve validation of issuer, audience, signatures, state, nonce, and account-linking policies; anti-enumeration measures must never weaken protocol validations.

### 8.7. Customer support and out-of-band channels

Support staff may accidentally confirm accounts via email, phone, tickets, chat, or questions like "is this address registered?" Establish consistent support scripts, verify requester identity before disclosing status, and scope visibility by role.

Assess internal docs, CRM tools, and staff search privileges. Profile-access logs must support tracing abnormal lookups. Do not display full user lists or broad search results to roles handling single support cases.

## 9. Designing anti-enumeration responses

The goal is reducing what unauthorized callers can infer while preserving usability and operational support.

### 9.1. Consistent public responses

For account statuses that should stay hidden, use identical message text, body structure, status codes, and navigation flows. Never let one branch return `404`, another `200`, or include a JSON field only when the account exists.

Consistency extends beyond wording. Check headers, cookies, redirects, response sizes, metadata, caching, and out-of-band notifications.

### 9.2. Careful timing handling

Design execution paths with comparable cost for existing and non-existing accounts. For example, run a dummy hash of equivalent cost when an account does not exist, or hand requests off to an asynchronous workflow with a uniform initial response.

Do not rely solely on fixed artificial delays. Fixed delays can be averaged out, degrade performance, or be bypassed with large sample counts. Inspect timing across the entire path, including caches, database queries, and external services.

### 9.3. Separating public responses from internal details

Public caller responses should stay neutral; internal logs can record specific causes like `unknown_principal`, `invalid_secret`, `account_locked`, or `mfa_required`. Logs require restricted access, proper retention, and exclusion of passwords, tokens, or recovery codes.

Never return internal error codes or auth-library messages directly to users. Map errors through an application layer to govern public disclosures.

### 9.4. Keeping recovery workflows safe

Generic messages must not block legitimate users from recovering accounts. Provide clear instructions on wait times, checking spam folders, support options, and verifying identity when email access is lost. Protect support flows with extra verification to avoid turning call centers into enumeration or takeover channels.

## 10. Abuse rate limiting and service protection

Rate limiting is an essential mitigation layer requiring multi-dimensional design. IP-only limits fail against distributed traffic; account-only limits can be abused to lock out victims.

Signals to apply appropriate controls:

- Request counts by IP, subnet, device, session, tenant, and endpoint.
- Unique identifiers probed within a time window.
- High ratios of non-existent identifiers or abnormal recovery requests.
- Distributed behavior: multiple sources probing one account set or one source probing multiple tenants.
- Rates of account creation, invitations, email/SMS requests, or profile lookups.
- Automation indicators and device or session risk scores.

Controls may include quotas, progressive throttling, adaptive CAPTCHA, step-up verification, search result caps, bot detection, and risk-based temporary blocks. CAPTCHA should never be the sole control because it impacts accessibility and fails to stop all automation.

Avoid immediate account lockouts after a few wrong logins as the sole defense. Attackers can deliberately lock out others' accounts. Combine multi-dimensional attempt caps, backoff, step-up checks, and owner alerts on risk detection.

## 11. Monitoring and detecting enumeration behavior

Monitoring should focus on behavior and cross-endpoint correlation. A single request to a login page rarely proves anything. A sequence probing multiple identifiers followed by password reset or SSO is far more telling.

Indicators to track:

- Single source sending requests with many distinct usernames/emails in a short span.
- Multiple distributed sources probing a shared set of identifiers.
- High ratio of non-existent accounts relative to total requests.
- Systematic sequences calling login, registration, password reset, or MFA recovery.
- Unusual spikes or volumes of email/SMS requests per tenant.
- User search or profile API queries iterating sequential IDs.
- Abrupt shifts in user-agent, device, ASN, or network origin compared to baseline.
- Numerous auth failures preceding one successful login or MFA factor change.

Security logs should capture endpoint, timestamp, high-level outcome, request source, request ID, and risk signals. Exclude passwords, bearer tokens, OTPs, recovery codes, and secret payloads. For usernames/emails, apply masking, keyed hashing, or tokenization aligned with investigation needs and retention rules.

Analyze per tenant and account class to avoid confusing legitimate support traffic with enumeration. Alerts need thresholds, context, and verification steps to minimize false positives.

## 12. Example neutral API response design

A recovery endpoint receives an email address. An insecure design directly returns account status:

```json
{
  "status": "account_not_found",
  "message": "Email is not registered"
}
```

A neutral response may look like:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Cache-Control: no-store

{
  "message": "If this address is associated with an account, instructions will be sent via the registered method."
}
```

Server-side processing follows a separate workflow:

```text
receive recovery request
validate request shape and abuse limits
enqueue recovery task
return the same public response

worker:
    locate account using canonical identity rules
    if account is eligible:
        create single-use, short-lived recovery token
        deliver through the verified channel
    record a protected audit event
```

This is an illustrative pattern, not complete production code. Real systems must prevent duplicate dispatches, protect queues, rate limit, secure tokens, handle provider errors, and ensure processing times or task statuses do not reintroduce side channels.

## 13. Identifier canonicalization and avoiding unintended disparities

Emails, usernames, and phone numbers may follow differing normalization rules. If login treats emails case-insensitively while recovery is case-sensitive, users get differing results that leak enumeration signals.

Aspects to align:

- Case sensitivity and Unicode normalization.
- Leading/trailing whitespace, invalid characters, and delimiter handling.
- Internationalized email domains and IDN conversion.
- Provider-supported email aliasing; never assume `+` signs or dots are universally equivalent.
- Phone number normalization with country codes and E.164 formatting.
- Legacy usernames, aliases, and federated identities.
- Duplicate, merged, or tenant-migrated account states.

Canonicalization rules must stay consistent across registration, login, recovery, provisioning, and APIs. Never abruptly alter production normalization rules, as doing so can merge distinct accounts or lock out users. Design, migrate, and test normalization changes under formal change management.

## 14. Practical scenario: recovery endpoint leaking emails

A SaaS application provides a "Forgot password" page. The test team is assigned two test addresses: one belonging to an active lab account and one synthetic unregistered email. Scope permits testing UI and API in staging; all emails route to the team's mail sink.

### Step 1: Record initial responses

For the registered email, the endpoint returns HTTP 200 and "Instructions sent." For the non-existent email, it returns HTTP 404 and "Account not found." The body also includes two distinct error codes. This is direct evidence of user enumeration.

### Step 2: Inspect side effects

The mail sink receives mail exclusively for the registered address. The team documents this within staging scope without probing real employee or customer addresses. They also inspect headers and response times; timing variations are noisy and omitted as primary proof.

### Step 3: Identify related scope

The team audits login, registration, and MFA recovery endpoints in the same app. Login already returns generic messages, but registration returns "Email already in use." MFA recovery also exposes active factor types before the user proves account control. The team logs three issues, separating impact levels and owners.

### Step 4: Remediation

Developers standardize public recovery responses to HTTP 202 with uniform body structure and `Cache-Control: no-store`. Mail dispatch moves to an asynchronous worker. Registration displays neutral guidance offering login/recovery links. MFA recovery shows masked options only after the user passes appropriate verification.

The team adds multi-dimensional rate limiting across IP, session, and tenant, detecting bursts targeting multiple identifiers. They verify limits do not lock out victims simply because someone else triggered recovery requests.

### Step 5: Retesting

The team re-runs the exact pair of test identifiers on the exact endpoints and conditions. Status codes, bodies, headers, and public navigation flows match identically. The mail sink receives mail solely for valid accounts while callers receive identical responses. Internal logs capture detailed outcomes without storing tokens or recovery codes.

Findings are marked remediated for test scenarios. The team monitors staging alerts and schedules post-release verification.

## 15. Evaluating evidence and writing findings

A strong finding tells readers what was observed, what can be inferred, and what remains unconfirmed. Documentation should include:

- Application name, environment, tenant, and endpoint.
- Tested version or build, timestamp, and timezone.
- Rules of engagement and test accounts used.
- Both test identifiers using synthetic or controlled data.
- Secret-redacted requests/responses, status codes, bodies, headers, and redirects.
- Timing measurements with conditions and sample counts if timing is cited as a signal.
- Controlled side effects such as emails/SMS or emitted events.
- Minimal reproduction steps and repeatability results.
- Impact, exploitation conditions, limitations, and confidence level.
- Remediation recommendations and retest criteria.

Never include real emails, OTPs, recovery tokens, session cookies, or personal data in unprotected reports. Use test aliases and redact identifiers in screenshots or shared logs.

Example finding summary:

> The staging password recovery endpoint returns HTTP 200 with `account_exists` for a registered test identifier and HTTP 404 with `account_not_found` for a non-existent test identifier. Both responses directly distinguish account status. Testing used two team-controlled addresses with no requests sent to real users. Recommend returning consistent public responses, processing mail asynchronously, and monitoring anomalous recovery requests.

## 16. Remediation and retesting

Remediation must address root causes and all affected touchpoints. Fixing login while leaving registration or APIs leaking status leaves the risk exposed.

A remediation plan may include:

1. Standardizing public responses across login, registration, recovery, invitations, and MFA recovery.
2. Stripping fields, error codes, redirects, or headers that disclose account status.
3. Equalizing processing path costs and checking for timing side channels.
4. Moving email or SMS dispatch to asynchronous processing with quotas and deduplication.
5. Enforcing multi-dimensional rate limits and distributed probing detection.
6. Auditing APIs, GraphQL, SSO, tenant discovery, CRM, and support tools.
7. Aligning identifier canonicalization consistently across flows with safe migration plans.
8. Updating logs, alerts, runbooks, and customer support guidelines.

Retesting must use the exact identifier pair plus relevant test account states. Verify bodies, status codes, headers, redirects, cookies, response times, and out-of-band effects. Test both unauthenticated callers and authenticated users across roles. Confirm legitimate users can still log in and recover accounts.

## 17. Tracking metrics

Metrics help evaluate control quality:

| Metric | Meaning | Usage |
|---|---|---|
| Percentage of endpoints with neutral responses | Coverage of anti-enumeration controls | Track per identity flow and app |
| Count of endpoints still distinguishing state | Remaining remediation backlog | Triage by sensitivity and exploitability |
| Rate of requests with non-existent identifiers | Anomaly signal or behavior shift | Analyze by IP, tenant, endpoint, and time |
| Distinct identifiers per source | Detects multi-account probing | Correlate with frequency and endpoint type |
| Rate of anomalous recovery requests | Detects recovery flow abuse | Track across email/SMS, tenant, and device |
| Time to detect and mitigate | Effectiveness of monitoring and response | Benchmark against internal SLAs |
| Alert false-positive rate | Detection quality | Tune thresholds and context |

Never apply a single global threshold to every tenant and account class. Understand baseline traffic, seasonality, onboarding campaigns, and support workflows before declaring an attack.

## 18. Common mistakes

- **Changing only message text:** status codes, headers, redirects, or JSON fields still disclose accounts. Compare full responses.
- **Ignoring timing side channels:** identical responses can still exhibit stable timing gaps. Inspect execution paths and controlled measurements.
- **Testing only the login page:** recovery, registration, MFA, APIs, SSO, and support can create alternate oracles. Map the full identity flow.
- **Probing real emails:** disturbs real users or leaks their membership. Use test data and mail sinks.
- **Locking accounts to stop probing:** enables denial-of-service against victims. Enforce multi-dimensional throttling and risk-based verification.
- **Over-logging:** logs storing emails, tokens, or recovery codes become new leak vectors. Minimize, mask, and restrict access.
- **Making responses generic while neglecting UX:** legitimate users struggle to recover accounts. Offer safe guidance and identity-verified support.
- **Overlooking tenants:** responses may leak which org a user belongs to. Audit authorization and membership exposure.
- **Fixing one endpoint and stopping:** sibling flows sharing the same identity store may respond differently. Retest every touchpoint.
- **Treating enumeration as proof of account takeover:** findings prove state leakage only. Separate observed facts from follow-on attack hypotheses.

## 19. Testing and defense checklist

### Scope and preparation

- [ ] Approval and clear endpoint, tenant, and environment scope are confirmed.
- [ ] Existing test account and guaranteed non-existent test identifier are ready.
- [ ] Test data is team-controlled; email/SMS route to test receivers.
- [ ] Caps on attempts, rate, duration, and stop procedures are established.

### Testing

- [ ] Login, registration, recovery, MFA, invitations, APIs, SSO, and support are mapped.
- [ ] Body, status code, headers, redirects, cookies, and response times are compared.
- [ ] Side effects and out-of-band notifications are inspected in test environments.
- [ ] Discrepancies across tenants, account states, and identifier canonicalization are checked.
- [ ] Direct evidence is separated from downstream attack hypotheses.

### Remediation and operations

- [ ] Public responses are consistent across all related flows.
- [ ] Detailed errors stay inside access-controlled internal logs.
- [ ] Timing and side channels are evaluated.
- [ ] Multi-dimensional rate limiting and anti-abuse controls are configured.
- [ ] Support, recovery, and MFA workflows disclose no info prior to verification.
- [ ] Logs exclude passwords, tokens, OTPs, and recovery codes.
- [ ] Retesting with the exact identifier pair and relevant states passes.
- [ ] Residual risks have owners, deadlines, and tracking metrics.

## 20. Conclusion

User enumeration leaks identity information through subtle differences in application responses. Thorough assessment spans the entire identity surface: login, registration, recovery, MFA, invitations, APIs, SSO, and customer support. Test using controlled test identifiers, compare both payloads and side signals, and remediate with consistent responses, safe processing, abuse throttling, and tailored monitoring. Ensure legitimate users retain usable access and recovery without disclosing account states to unauthorized parties.
