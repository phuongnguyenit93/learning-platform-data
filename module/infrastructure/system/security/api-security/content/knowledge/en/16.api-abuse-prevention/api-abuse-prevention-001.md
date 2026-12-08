# Credential Stuffing, Scraping, and Enumeration

An API can authenticate correctly and still be abused through protocol-valid requests. Attackers can use passwords leaked from other services for bulk login attempts (credential stuffing), automatically collect data (scraping), or probe which accounts, customer codes, orders, and endpoints exist (enumeration). These behaviors can lead to account takeover, data leakage, increased system load, and a foundation for subsequent attacks.

API protection must combine authentication controls, authorization, resource limits, automated behavior detection, and non-disclosing response design. A request with a valid token must still be subject to quotas, rate limits, and per-object permission checks. Conversely, not every automated client should be treated as malicious: mobile applications, partner integrations, search engines, and synchronization systems can generate legitimate automated traffic. Policies should be based on identity, permissions, scope, rate, and behavior rather than blocking solely by User-Agent.

## 1. Distinguishing the Three Types of Abuse

| Type | Goal | Common Mechanism | Consequences |
|---|---|---|---|
| Credential stuffing | Account takeover | Testing username/email and password pairs leaked from other services | Account takeover, fraud, unauthorized access to private data |
| Scraping | Large-scale data harvesting | Automatically calling APIs, paginating, or querying search endpoints | Data leakage, content duplication, increased load and costs |
| Enumeration | Determining existing accounts, objects, or functions | Probing emails, phone numbers, sequential IDs, order codes, tokens, or endpoints | Metadata exposure, facilitating phishing, BOLA, and credential attacks |

The three behaviors can chain together. An attacker can use enumeration to identify which emails have accounts, use credential stuffing to compromise some of those accounts, and then use scraping to harvest profiles or data accessible to those accounts.

### 1.1. Credential Stuffing vs. Brute Force

- **Brute force:** trying many different passwords for one account or a set of accounts.
- **Credential stuffing:** trying username/password pairs leaked elsewhere, typically trying only a few passwords per account.
- **Password spraying:** trying one or a small number of common passwords across many accounts.

Rate limiting by username alone may fail to detect distributed credential stuffing effectively; rate limiting by IP alone can be bypassed using multiple source addresses. Signals should be coordinated across account, IP/network, device, client, tenant, and time.

### 1.2. Scraping Does Not Mean All Automated Access Is Malicious

A partner may synchronize a catalog on a schedule; a mobile app may fetch multiple pages; a search engine may access public content. Behavior must be evaluated based on terms of use, data classification, permitted scope, rate, signs of limit evasion, and system impact.

Do not rely solely on User-Agent, IP, or robots.txt to protect an API. These values can be spoofed or do not apply to private APIs. Access permissions must be enforced on the server.

## 2. Threat Model and Attack Surface

Frequently abused endpoints include:

- Login, refresh token, logout, and MFA verification.
- Registration, email/phone verification, forgot password, and account recovery.
- Lookups for users, customers, invoices, orders, tickets, or reference codes.
- Search, autocomplete, filter, export, download, and pagination.
- Public endpoints with low quotas or commercially valuable data.
- APIs for operators, partners, and mobile applications.
- GraphQL, batch endpoints, legacy API versions, and internal endpoints exposed through the gateway.

When building a threat model, identify:

1. **Assets:** accounts, verification data, personal data, business data, tokens, quotas, and infrastructure resources.
2. **Threat actors:** botnets, proxy networks, automation users, competitors, malware on devices, or users with legitimate accounts.
3. **Observable points:** response codes, error messages, response sizes, response times, pagination, IDs in URLs, headers, and differences between account states.
4. **Trust boundaries:** client/API gateway, gateway/application, application/database, tenant/tenant, and partner systems.
5. **Impact:** account takeover, data harvesting, inference of private information, fraud, DoS, and increased costs.

### Common Attack Chain

~~~mermaid
flowchart TD
    A[Collect emails, usernames, or IDs] --> B[Account and object enumeration]
    B --> C[Test leaked credentials]
    C --> D{Login succeeded?}
    D -->|No| E[Try another source or account]
    D -->|Yes| F[Hijack session or obtain token]
    F --> G[Endpoint and permission enumeration]
    G --> H[Scraping or data manipulation]
    H --> I[Detect, limit, and revoke]
~~~

A system may block individual requests yet still fail if it does not detect behavioral sequences across multiple endpoints. For example, repeated calls to forgot password, email status lookup, and login can constitute a linked enumeration/credential stuffing campaign.

## 3. Preventing Credential Stuffing

### 3.1. Protecting Passwords and Authentication Flows

- Store passwords using dedicated password hashing algorithms such as Argon2id, scrypt, or bcrypt with unique salts and appropriate parameters.
- Do not store or log plaintext passwords; do not transmit passwords in URLs or error messages.
- Support MFA, prioritizing phishing-resistant methods for high-risk accounts.
- Encourage passkeys/WebAuthn or phishing-resistant authentication mechanisms where appropriate.
- Check new passwords against lists of common or breached passwords; do not automatically send user passwords to third-party services without an appropriate privacy-preserving design.
- Use password reset flows with random, single-use, short-lived tokens and revoke sessions/tokens according to policy.
- Do not allow login endpoints to disclose excessive information about account status.

MFA reduces the risk of account takeover when a password is leaked, but does not eliminate all risks. Phishing proxies, session theft, MFA fatigue, and weak recovery flows can still be exploited. Post-login sessions must also be protected.

### 3.2. Multi-Dimensional Rate Limiting

Do not use a single rate limit key. Coordinate multiple dimensions:

| Dimension | Example Limit | Purpose |
|---|---|---|
| Normalized account/username | Number of failed authentications within a time window | Identify targeting of a specific account |
| IP or network prefix | Login, reset, OTP requests over a short period | Mitigate concentrated attacks from a single source |
| Device/session | Frequency and number of accounts attempted from a single device | Identify a single client attempting multiple identities |
| Client/application | Traffic per API client or app identity | Protect integrations and registered clients |
| Tenant | Login, reset, and overall API traffic | Prevent one tenant from impacting a shared system |
| Global | Total system-wide load | Protect capacity during distributed attacks |

Use a sliding window or token bucket/leaky bucket depending on the goal. Limits must account for NAT, mobile networks, and offices sharing IPs to avoid mistakenly locking out legitimate users.

Do not permanently lock accounts solely due to repeated failed logins: attackers can intentionally lock out victim accounts (denial of service). Progressive delays, step-up challenges, temporary login flow restrictions, account owner alerts, or risk-based measures can be used. If temporary lockouts are used, the duration and unlock mechanism must be clearly designed.

### 3.3. Detecting Distributed Credential Stuffing

Signals may include:

- Many different accounts attempted from the same IP, ASN, device fingerprint, or network range.
- A single account receiving login requests from multiple sources within a short period.
- Numerous failures with common passwords or unusual user-agent patterns.
- Sudden spike in failed login rate compared to baseline.
- Multiple accounts logging in successfully after a series of failed attempts.
- After login, the principal begins accessing endpoints or data that differ from normal behavior.
- Refresh tokens/sessions used from unusual devices or network locations.

Do not treat an unfamiliar IP or a single failed login as sufficient evidence to block an account. Combine multiple signals, risk level, and decision impact. For high-risk events, require re-authentication, MFA, or confirmation from a registered device.

### 3.4. Protecting Password Reset and OTP

Forgot password and OTP sending endpoints are frequently abused for enumeration, spam, and inflating SMS/email costs.

- Return a generic message, for example "If the information matches an account, instructions will be sent."
- Keep response times relatively consistent between existing and non-existing accounts; avoid creating noticeable differences via status, body, or response size.
- Rate limit by normalized account, source address, device, and total sending cost.
- Enforce cooldown/resend windows and limit incorrect OTP attempts.
- Tokens/OTPs must have sufficient entropy, short lifetimes, single-use enforcement, and binding to the exact intended purpose.
- Do not allow an OTP from one flow to verify a different flow.
- Do not expose OTPs in logs, analytics, tickets, or insecure notifications.
- Monitor costs and send volumes to detect SMS pumping or email bombing.

Do not use an error code that discloses "email does not exist" in password reset while login returns "wrong password" in a way that lets attackers identify accounts. Notifications to users after they prove control over the contact channel can provide additional appropriate information.

## 4. Preventing Account and Data Enumeration

Enumeration is inferring whether an object exists from API responses. The object may be an email, username, phone number, customer ID, invoice ID, API key, token, tenant, or endpoint.

### 4.1. Avoiding Existence-Disclosing Responses

Unsafe example:

~~~http
POST /api/password/forgot
Content-Type: application/json

{"email":"person@example.test"}
~~~

When the email exists, the API returns 200 with the body "Email sent". When it does not exist, the API returns 404 with the body "Account not found". This difference enables attackers to probe email lists.

A less disclosing response:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json

{
  "message": "If the information matches an account, instructions will be sent."
}
~~~

Status and response structure should be identical for both cases. Identical absolute execution time cannot be guaranteed, but noticeable and predictable differences must be avoided.

### 4.2. Normalizing Errors and Responses

Check dimensions that can create side channels:

- HTTP status codes.
- Error codes and messages.
- Body size and number of fields.
- Response latency.
- Headers such as Location, Retry-After, or custom headers.
- Result counts, pagination metadata, and total count.
- Differences between 404, 403, and 200 with an empty body.

Not every endpoint must return the exact same status code for every error. Choose a policy aligned with the endpoint's purpose and avoid letting differences leak sensitive data. For objects whose existence the principal is not authorized to know, returning a consistent 404 instead of 403 may be appropriate depending on the API contract.

### 4.3. Sequential IDs and Reference Codes

Sequential IDs like 10001, 10002, 10003 allow attackers to easily iterate across a range of objects. UUIDs or random IDs make guessing harder but do not replace authorization.

Example endpoint:

~~~http
GET /api/invoices/INV-10001
Authorization: Bearer <access-token>
~~~

Even if the ID is a hard-to-guess UUID, the server must still verify:

1. The principal is authenticated.
2. Functional permissions allow `invoice:read`.
3. The invoice belongs to a tenant the principal is permitted to access.
4. The principal has rights to the specific invoice based on owner/assignment/delegation.
5. Returned data has fields restricted according to policy.

Do not rely solely on hard-to-guess IDs or returning 404 when not found. Every detail, update, delete, export, and bulk endpoint must apply similar checks.

### 4.4. Endpoint and API Version Enumeration

Attackers can probe endpoints using wordlists, HTTP methods, GraphQL introspection, or legacy documentation. Do not rely on endpoints being hard to guess or absent from the UI.

- Disable debug endpoints and public API documentation in production if not needed.
- Protect OpenAPI/Swagger UI and internal schemas with authorization.
- Remove legacy routes or deprecate them with clear timelines; legacy routes must still enforce authorization.
- Validate both HTTP methods and action endpoints.
- For GraphQL, restrict introspection by environment/policy, depth, complexity, aliases, and resolver count; introspection does not replace authorization in resolvers.
- Prevent error messages from returning stack traces or internal route lists.

## 5. Limiting Scraping and Large-Scale Data Harvesting

### 5.1. Defining Permitted Data Access

Classify data by sensitivity level:

- **Public:** accessible without login, but still subject to quotas and rate limits.
- **Authenticated:** accessible only to authenticated users.
- **Tenant-scoped:** accessible only to principals with membership and permissions in the tenant.
- **Sensitive:** requires specific permissions, field restrictions, and auditing.
- **Bulk/export restricted:** requires dedicated permissions, quotas, approval, or time-bound jobs.

Do not treat an endpoint returning data to a user as permission to download the entire dataset. Read permission on one object does not automatically include permission to export millions of objects.

### 5.2. Limiting Pagination, Search, and Export

- Set default and maximum page sizes; restrict deep offsets.
- Prefer cursor/keyset pagination with stable ordering for large datasets.
- Limit filter count, query length, sort fields, and search time ranges.
- Allow only published fields; do not return internal fields or unnecessary sensitive data.
- Limit exported record counts, file sizes, concurrent running jobs, and result retention periods.
- Require dedicated permissions for bulk exports; audit who initiates exports, their scope, and record counts.
- Pre-signed download URLs must have short expirations and be scoped to the exact object; URLs are bearer capabilities, so do not log or widely share them.
- For public APIs, consider per-client quotas and data usage policies.

### 5.3. Detecting Scraping Behavior

Some signals:

- Clients sequentially iterating through IDs or cursors at high speed.
- Repeated requests across many pages, filters, or categories with a regular pattern.
- A principal reading large numbers of objects without corresponding business actions.
- High data download volume, with search/export endpoints called continuously.
- Multiple accounts sharing the same fingerprint or identical access pattern.
- Clients frequently rotating IPs/User-Agents while maintaining the same query pattern.
- Sudden spikes in response bytes or returned record counts.

Use multiple signals to classify risk. A legitimate sync partner may exhibit steady, high traffic; assign a dedicated client identity, clear scope, agreed quota, and auditing. Do not block an entire IP range just because one client within it behaves abnormally.

### 5.4. Minimizing Returned Data

- Use purpose-built response DTOs instead of serializing internal entities.
- Return only fields the client needs; support allowlist-based field selection if needed.
- Mask or omit personal information, emails, phone numbers, addresses, and sensitive metadata.
- Avoid returning exact total counts if doing so discloses unauthorized data scale.
- Do not return internal relationships, linked IDs, or unnecessary debug information.
- Enforce pagination and export limits; do not provide "dump all" endpoints gated solely by a standard token.

## 6. Multi-Layered Rate Limiting and Bot Mitigation

Rate limiting is one layer of control, not the sole solution. Coordinate:

| Layer | Control Examples |
|---|---|
| Edge/API gateway | Request rate, connections, header/body size, IP reputation, bot signals |
| Authentication | Login attempts, OTP, reset, refresh tokens by account/device/network |
| Application | Rate limits by principal, permission, endpoint, and tenant |
| Business | Transaction limits, export counts, number of objects read or created |
| Data layer | Query timeouts, row limits, concurrency, and connection pools |
| Detection | Baselines, anomaly detection, alerting, and cross-endpoint correlation |

### 6.1. Token Bucket and Sliding Window

Token bucket allows small bursts while capping the average rate. Sliding window counts requests within the most recent time interval. Choose the algorithm based on the behavior to control; concurrency must be handled and state stored distributedly if the API runs across multiple instances.

Illustrative policy examples:

| Endpoint | Example Limit | Notes |
|---|---:|---|
| Login | 5 failures/10 minutes/account, plus IP/device limits | Do not permanently lock account |
| Send OTP | 3 times/15 minutes/destination, plus source quota | Include cooldown and cost alert |
| Public search | 60 requests/minute/client | Enforce maximum page size |
| Tenant data read | 300 requests/minute/principal and tenant quota | Object authorization still mandatory |
| Bulk export | 2 concurrent jobs/tenant | Enforce permissions and audit |

These numbers are illustrative only; measure legitimate traffic, capacity, and business requirements before applying. If limits are too low, real users and legitimate integrations will be impacted.

### 6.2. Rate Limiting by Verified Identity

Do not use a client-submitted tenant ID as a quota key. For authenticated requests, use the server-verified principal/client/tenant context. For unauthenticated requests, combine IP/network, device signals, and normalized temporary keys.

If rate limiting is solely by IP, proxies or NAT can force many users to share one bucket. If solely by account, botnets can distribute across many accounts. If solely by API key, a leaked key can generate heavy load within its quota. Combining dimensions reduces bypass potential.

### 6.3. Risk-Based CAPTCHA and Challenges

CAPTCHAs or challenges can raise automation costs on sensitive flows such as login, registration, or password reset. Apply them based on risk signals rather than forcing every request to solve a CAPTCHA.

CAPTCHA is not identity authentication and does not protect an API if endpoints can be called directly without going through the challenge flow. The server must verify the challenge token, hostname/action/expiry with the provider, and bind the result to the appropriate request/session. Do not trust a client-sent `captchaSolved=true` flag.

### 6.4. Client Identity and API Keys

For partner integrations, issue dedicated client identities and credentials with lifecycles, scopes, quotas, owners, and revocation capability. Do not embed shared secrets in frontends or mobile binaries. API keys only identify the client; data permissions still require access tokens, workload identities, or appropriate policies. A valid key does not grant permission to scrape all data.

## 7. Control Examples in Spring

### 7.1. Avoiding Account Disclosure in Password Reset

Example controller always returning the same response after receiving a valid request:

~~~java
@PostMapping("/api/password/forgot")
ResponseEntity<GenericMessage> forgotPassword(
        @Valid @RequestBody ForgotPasswordRequest request) {

    passwordResetService.requestIfAccountExists(request.email());

    return ResponseEntity.accepted()
            .body(new GenericMessage(
                    "If the information matches an account, instructions will be sent."));
}
~~~

The service only issues a token when the account exists and satisfies policy. Email delivery should run through a mechanism with quotas/cooldowns. Do not let the controller return differences based on whether an account was found. Consider timing and side effects to avoid measurable differences.

### 7.2. Checking Object Access Before Returning Data

~~~java
public CustomerSummary getCustomer(
        AuthenticatedPrincipal principal,
        UUID customerId) {

    Customer customer = customerRepository
            .findByIdAndTenantId(customerId, principal.tenantId())
            .orElseThrow(NotFoundException::new);

    authorizationService.requirePermission(
            principal, "customer:read", customer);

    return CustomerSummary.from(customer);
}
~~~

This example illustrates tenant and object-level permission checks. `principal.tenantId()` must come from the verified token/context, not from query parameters or request body. The response DTO contains only permitted fields. If a user may only view assigned customers, the policy must check the specific assignment.

### 7.3. Rate Limiting Does Not Replace Authorization

A rate limiter can run at the gateway or application level and reject requests exceeding thresholds with `429 Too Many Requests`. Even when a request is below the threshold, the application must still authenticate the principal, verify permissions, tenant, and object access. Never grant access simply because the client has remaining quota.

In multi-instance systems, rate limiting by account/client/tenant must use shared state or a gateway capable of distributed enforcement. If each instance counts independently, a client can multiply its effective rate by distributing requests across instances.

## 8. HTTP Responses and Avoiding Side Channels

| Status | Appropriate Use | Security Notes |
|---|---|---|
| 200 OK / 202 Accepted | Valid request or task accepted | For sensitive resets/lookups, body should be neutral and not disclose existence |
| 400 Bad Request | Malformed syntax or parameters | Do not reflect sensitive data in errors |
| 401 Unauthorized | Missing or invalid credentials | Messages should not distinguish between existing username and wrong password |
| 403 Forbidden | Principal lacks permission | Consider 404 if object existence must be hidden |
| 404 Not Found | Object does not exist or is hidden by policy | Maintain consistent behavior for out-of-scope objects |
| 409 Conflict | Business state conflict | Do not disclose unnecessary sensitive state |
| 429 Too Many Requests | Rate limit/quota exceeded | May return Retry-After; do not leak other users' buckets |
| 503 Service Unavailable | System temporarily overloaded | May return Retry-After; do not expose internal infrastructure |

Not every endpoint needs to hide every distinction. For example, a public catalog lookup API can return 404 when an object does not exist. However, login, password reset, email verification, or personal information lookup endpoints must be evaluated for whether responses allow identity inference.

## 9. Monitoring, Correlation, and Incident Response

### 9.1. Metrics and Events to Track

- Failed/successful login rates by account, IP/network, device, and client.
- Number of distinct accounts attempted from a single source within a short period.
- Number of distinct sources targeting the same account.
- Frequency of password resets, OTP sends, resends, and failed OTP verifications.
- Number of objects read, pages fetched, bytes returned, and ID/cursor traversal speed.
- Rates of 401, 403, 404, 429, and abnormal changes in response times.
- Number of exports/jobs, file sizes, and record counts downloaded.
- New logins following failure streaks, password changes, MFA changes, or contact info changes.
- Token/session refreshes from unusual sources and sensitive post-login actions.

Do not log passwords, OTPs, raw access tokens, refresh tokens, cookies, or API keys. Use request IDs, sanitized principal/client IDs, key IDs, outcomes, endpoints, timestamps, and appropriate network metadata for investigation.

### 9.2. Cross-Endpoint Correlation

A campaign can be distributed across login, forgot password, OTP, profile lookup, and data export. Events must be correlated by account, device, client, tenant, IP/network, and time window. Do not rely solely on independent alerts per endpoint.

### 9.3. Response Workflow

1. **Confirm scope:** endpoints, data types, number of affected principals/objects, sources, and timeframe.
2. **Slow down the attack:** adjust rate limits/challenges based on risk signals, block clearly malicious sources, and protect capacity.
3. **Protect accounts:** require step-up, revoke suspicious sessions/tokens, reset credentials when compromise is evidenced, and notify via trusted channels.
4. **Stop ongoing leakage:** reduce scopes/fields, pause abused exports or endpoints as needed, and audit object authorization.
5. **Investigate:** determine what data was returned, which sessions were hijacked, which requests succeeded, and which downstreams were impacted.
6. **Recover:** reopen legitimate flows, monitor false positives, restore quotas, and verify user experience.
7. **Remediate root cause:** update policies, add tests, improve detection, and review similar endpoints.

If successful credential stuffing is detected, do not just block the source IP. Assess account takeover, revoke tokens/sessions, check for email/MFA/payment info changes, and audit post-login behavior.

## 10. Security Testing

Testing should simulate distributed behavior, varying rates, and multiple identities. Use test accounts/data; never test with other people's real credentials.

| Category | Test Scenario | Expected Result |
|---|---|---|
| Credential stuffing | Multiple accounts attempted from one source | Rate limiting/detection triggers per policy |
| Distributed attempts | One account attempted from multiple sources | Correlated risk signals are detected |
| Password spraying | One password tried across multiple accounts | Detected by account set and source |
| Account lockout abuse | Attacker intentionally triggers failures on victim account | No permanent lockout vulnerable to DoS; appropriate delays/challenges applied |
| MFA | Correct password but missing second factor | Full session is not issued |
| Password reset | Existing and non-existing emails | Responses do not disclose existence via obvious status/body differences |
| OTP abuse | Continuous resends or wrong OTP attempts | Cooldowns, quotas, and attempt limits work |
| User enumeration | Probing different usernames/emails/phones | Responses and timing do not create an obvious oracle |
| Object enumeration | Probing sequential IDs or another tenant's UUIDs | Authorization blocks; out-of-scope objects are not disclosed |
| Scraping | Traversing many pages and IDs in a pattern | Quotas/detection trigger per policy |
| Bulk export | Creating many exports or downloading excessive records | Permissions, quotas, and auditing are enforced |
| API key abuse | Using another client's key or a revoked key | Rejected; key does not grant data permissions beyond scope |
| Header/metadata | Spoofing User-Agent, IP, or headers to evade limits | Does not rely solely on a single easily spoofed signal |
| Response side channel | Comparing status, body size, and latency for existing/non-existing accounts | No obvious information-disclosing differences |
| Multi-instance rate limit | Distributing requests across multiple instances | Total limit is still accurately enforced |
| False positive | Legitimate users behind NAT, switching networks, or logging in while traveling | Challenge/recovery mechanisms do not cause widespread false lockouts |

Load and abuse testing must stay within authorized scope, use synthetic data, and cap load to avoid impacting production environments. Evaluate both detection capability and recovery after limits are triggered.

## 11. Pre-Release Design Checklist

- [ ] Endpoints and data classified as public, authenticated, tenant-scoped, sensitive, and bulk/export.
- [ ] Login has multi-dimensional rate limiting and credential stuffing/password spraying detection.
- [ ] MFA or step-up is enforced for high-risk actions/accounts.
- [ ] Accounts are not permanently locked solely based on failed login counts.
- [ ] Password reset, OTP, and email verification do not disclose account existence.
- [ ] Reset tokens/OTPs are short-lived, single-use, and bound to their intended purpose.
- [ ] All detail/search/export endpoints enforce function, object, and tenant authorization.
- [ ] Pagination, filters, cursors, response fields, and exports have enforced limits.
- [ ] Rate limits/quotas are applied by principal, client, tenant, and global capacity.
- [ ] CAPTCHA/challenges are verified server-side and used only as supplementary signals.
- [ ] API keys/client identities have scopes, owners, quotas, rotation, and revocation.
- [ ] Detection/correlation spans login, reset, OTP, lookup, and export.
- [ ] Logs exclude passwords, OTPs, tokens, cookies, and raw API keys.
- [ ] Tests cover distributed attempts, enumeration, scraping, side channels, and false positives.
- [ ] Incident response procedures exist for account takeover and data scraping.

Credential stuffing leverages leaked passwords; scraping exploits large-scale data access capabilities; enumeration exploits response differences to infer account or object existence. Effective defense requires combining strong authentication, endpoint/object/tenant authorization, consistent responses, multi-dimensional limits, response data minimization, and behavioral monitoring across multiple APIs. When these layers work together, an individually valid-looking request is not enough for an attacker to freely probe accounts, enumerate data, or harvest the entire system.
