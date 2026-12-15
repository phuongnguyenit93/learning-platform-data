# Test account enumeration: testing account discovery risks across authentication flows

## 1. Why test for account enumeration?

In the **Security Testing** chapter, the **"Test account enumeration"** lesson covers verifying whether an unauthenticated caller can infer which accounts exist in a system through application responses.

**Account enumeration** is the collection or confirmation of valid account identifiers such as email addresses, usernames, phone numbers, or employee IDs. Attackers can use that list for targeted phishing, credential stuffing, password spraying, social engineering, or identifying high-privilege users.

A login endpoint can return the exact same HTTP status code yet still disclose accounts via:

- Different messages for "account not found" vs. "wrong password".
- Different response bodies, JSON payload lengths, or error codes.
- Different response times because only existing accounts execute the password KDF.
- Different headers, cookies, redirects, or MFA prompts.
- Different rate-limit, `Retry-After`, or lockout behavior.
- Password reset endpoints revealing whether an email is registered.

In the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module, learners study how to store and verify passwords securely against offline guessing threats, distinguish password hashing from standard encryption, compare **Argon2id, bcrypt, scrypt, and PBKDF2**, apply salts, tune computational costs, upgrade hashes, and protect login flows. Account enumeration testing connects directly to those concepts: if a non-existent username skips the KDF, it creates a timing side channel; if logs or responses expose hashes/profiles, the verifier itself can leak.

### Learning objectives

After this lesson, you will be able to:

1. Explain account enumeration and its impact on account security.
2. Identify leakage signals across status codes, bodies, headers, redirects, cookies, and timing.
3. Test login endpoints for existing vs. non-existent accounts using synthetic data.
4. Explain why the "user not found" path can run faster than the wrong-password path.
5. Use a dummy password hash to equalize KDF work on the account-not-found branch.
6. Detect leaks caused by legacy KDF profiles with differing costs.
7. Test password reset, signup, MFA enrollment, and lookup APIs.
8. Evaluate timing using multiple controlled samples instead of a single request.
9. Design rate limiting without introducing a new oracle or lockout denial-of-service.
10. Write integration/security regression tests and keep secrets out of telemetry.

**Testing scope:** test only against authorized systems and synthetic accounts. Never harvest real email lists, perform password spraying, or send high-volume traffic to production.

## 2. What is account enumeration?

A login endpoint accepts an identifier and a password. If its response differs depending on whether the identifier exists, the endpoint becomes an **oracle** that confirms account presence.

Example of an unsafe response:

~~~http
POST /auth/login
Content-Type: application/json

{"email":"unknown@example.test","password":"synthetic-password"}
~~~

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/json

{"error":"ACCOUNT_NOT_FOUND"}
~~~

Meanwhile, an existing identifier with a wrong password returns:

~~~http
HTTP/1.1 401 Unauthorized
Content-Type: application/json

{"error":"INVALID_PASSWORD"}
~~~

An attacker does not need to guess passwords to compile an account list. They only need to submit candidate identifiers and observe the response.

A more appropriate response for failed authentication cases is:

~~~http
HTTP/1.1 401 Unauthorized
Content-Type: application/json

{"error":"INVALID_CREDENTIALS","message":"Invalid email or password."}
~~~

Public responses should be standardized according to the threat model. Internal systems can still record distinct reason codes in access-controlled security audit logs.

### 2.1. Enumeration vs. brute force

| Technique | Objective | Requires guessing passwords? |
|---|---|---|
| Account enumeration | Confirm which identifiers exist | No |
| Credential stuffing | Test leaked credentials | Yes |
| Password spraying | Test a few common passwords across many accounts | Yes |
| Brute force | Test many passwords against one account | Yes |
| Password reset abuse | Discover accounts or abuse recovery flows | Not necessarily |

Account enumeration is often a reconnaissance step for subsequent attacks. Blocking enumeration does not replace MFA, strong KDFs, password policies, or rate limiting.

### 2.2. Why account existence is sensitive data

Depending on the service, knowing someone holds an account can reveal:

- Employment, customer, or vendor relationships.
- Use of financial, medical, or support services.
- Membership in an organization or group.
- Identities of administrators or support staff.
- Participation in a sensitive program or service.

Not every application must hide account existence in every flow. However, exposing that fact should be a deliberate product/privacy decision, never an accidental side effect of error messages.

## 3. Threat model and test surface

An unauthenticated attacker can call public APIs from the internet, inspect status/body/headers, and measure response latency. The attacker may repeat requests slowly, distribute requests across sources, or compare multiple endpoints.

### 3.1. Assets and components involved

- **Account directory:** emails, usernames, phone numbers, tenant member IDs.
- **Credential records:** scheme, salt, cost, encoded password hash.
- **Authentication state:** enabled, locked, disabled, password expired, MFA enrolled.
- **Recovery state:** reset eligibility, verified email/phone, recovery factors.
- **Rate-limit state:** failed-attempt counters, lockout windows, challenge states.
- **Public interface:** HTTP responses, GraphQL errors, redirects, cookies, timing.
- **Telemetry:** access logs, application logs, traces, metrics, support events.

### 3.2. Data flow

~~~mermaid
flowchart LR
    A["Client / attacker"]
    B["Gateway / rate limiter"]
    C["Auth endpoint"]
    D["Account lookup"]
    E["Password KDF verify"]
    F["MFA / session service"]
    G["Response"]
    H["Logs / metrics / audit"]
    A --> B --> C --> D
    D --> E
    E --> F
    F --> G
    C -.-> H
    D -.-> H
    E -.-> H
    F -.-> H
~~~

If an account does not exist, the lookup may return early from D and skip E. If the account exists but the password is wrong, the server runs Argon2id/bcrypt/scrypt/PBKDF2. That difference can be measured over time.

### 3.3. Assumptions to document

Before testing, specify:

- Endpoints and API versions in scope.
- Existing synthetic account, non-existent synthetic account, and test tenant.
- Active KDF/profile used for fixtures.
- Rate-limit and lockout policies in the test environment.
- Background load, network path, and cache state.
- Which response fields/headers constitute the contract.
- Maximum allowed requests and who is authorized to halt the test.

Never use real account data to build fixtures. Never probe for valid emails by testing real address batches.

## 4. Channels that leak account existence

Comprehensive testing compares multiple observables, not just error strings.

| Channel | Leakage example | How to check |
|---|---|---|
| HTTP status | 404 for unknown, 401 for wrong password | Compare status codes |
| Response body | ACCOUNT_NOT_FOUND vs. INVALID_PASSWORD | Compare JSON schema, values, and length |
| Response headers | Different Retry-After, Set-Cookie, challenge | Compare allowlisted headers |
| Redirects | Unknown to login, existing to MFA | Compare Location/redirect chains |
| Cookies | Only existing accounts get a pre-auth cookie | Compare cookie names/attributes |
| Timing | Unknown skips KDF and responds faster | Measure latency distributions |
| Rate limit | Only existing accounts increment failure counters | Compare behavior in isolated tests |
| MFA | Response reveals enrolled factor | Test before and after authentication |
| Reset email | "Email not found" vs. "Sent" | Compare public responses |
| Registration | Reports "email already in use" | Check duplicate-account flow |
| GraphQL/API | Different error paths or object shapes | Compare errors/data/extensions |
| Cache | Hit/miss yields different latency or headers | Test cold/warm paths |

### 4.1. Matching bodies are not automatically safe

Two responses with identical message strings can still leak information if one is longer or includes extra fields, timestamps, account IDs, or MFA flags.

Compare canonicalized JSON after stripping permitted random metadata such as request correlation IDs. Never strip potential side-channel fields just to make a test pass.

### 4.2. Matching HTTP statuses are not automatically safe

Status 401 may be returned for both unknown accounts and wrong passwords while headers, cookies, redirects, or timings still differ. Tests must inspect **the full observable response**.

### 4.3. Do not try to hide differences after authentication

Once a user proves possession of valid credentials, the application can display MFA setup or appropriate account details. The goal is to prevent unauthenticated callers from inferring account state through public endpoints.

## 5. Testing login responses

Create two fixtures:

- **Existing account:** a synthetic account registered in the test tenant with a valid password hash.
- **Unknown account:** a syntactically valid identifier with no record in the test tenant.

Send the same synthetic candidate password for both requests. Run requests sequentially and compare:

1. HTTP status.
2. Response body and JSON fields.
3. `Content-Type` and `Content-Length` if present.
4. Redirect chain and `Location`.
5. Cookie names, flags, and expiration behavior.
6. Challenge and rate-limit headers.
7. Response time.

### 5.1. Example response contract

~~~json
{
  "error": "INVALID_CREDENTIALS",
  "message": "Invalid email or password."
}
~~~

Exclude from public responses:

- Account ID or canonical username.
- Password hash, scheme, salt, or KDF profile.
- "Account disabled" or "email unverified" if policy requires hiding state.
- MFA enrollment status before credential proof.
- Reset eligibility or recovery methods.
- DB lookup details, stack traces, or internal exceptions.

### 5.2. Keeping responses consistent yet helpful

A UI can display a generic message while giving guidance that does not expose account existence—for example: "If the details match an account, instructions will be sent to the registered address."

Once a user is authenticated or in a privileged session, the application can show more specific details per policy. Do not let generic public responses hide operational failures from internal audit logs.

## 6. Timing side channels from password KDFs

### 6.1. Two branches with unequal cost

Vulnerable flow:

~~~text
if account_not_found:
    return INVALID_CREDENTIALS

if verify_password(candidate, stored_hash):
    return SUCCESS

return INVALID_CREDENTIALS
~~~

The unknown-account branch terminates right after lookup. The existing-account branch runs the password KDF, which is intentionally slow and/or memory-intensive. Attackers can distinguish the two latency distributions.

Flow with baseline work equalization:

~~~text
record = lookup_account(identifier)

if record exists and account_is_eligible_for_password_check:
    matched = verify(candidate, record.encoded_hash)
else:
    verify(candidate, configured_dummy_hash)
    matched = false

if not record exists or not eligible or not matched:
    return generic_invalid_credentials
~~~

The dummy hash must be a synthetic record generated using a valid KDF/profile that executes full verification. Never substitute a fast digest or malformed placeholder string for real KDF work.

### 6.2. How a dummy hash works

- Generated once during provisioning/deployment or secure bootstrap.
- Uses the same algorithm and current profile as new credentials.
- Has a valid random salt.
- Stored in appropriate internal configuration; never returned to clients.
- Not tied to any real account and never used as a default password.
- Neither the encoded dummy hash nor its source secret is logged.
- Checked during startup/self-test and rotated per profile plans.

Every login miss runs verification against the dummy hash with the candidate password. The result is always discarded and must never grant authentication.

### 6.3. Never create a bypass path on KDF error

If dummy verification throws an error or KDF workers saturate, never return success and never skip checks. Return a policy-compliant temporary error, emit internal metrics/error codes, and ensure public responses do not expose account existence.

### 6.4. Dummy KDF is not a silver bullet

Dummy verification narrows the gap between unknown accounts and wrong passwords, but does not automatically equalize:

- Disabled/locked account states.
- Legacy hashes with differing costs.
- Database cache hits vs. misses.
- Accounts with vs. without MFA.
- Rate-limit state.
- Network/queue/worker contention.

Evaluate the entire response path and maintain a profile migration plan.

## 7. Heterogeneous KDF profiles can reveal accounts

A system mid-migration may contain:

- Account A using Argon2id with the new profile.
- Account B using an old bcrypt cost.
- Account C using a different PBKDF2 iteration count.
- Account D that has never logged in and has not been rehashed.

If unknown accounts always run dummy Argon2id while existing accounts run bcrypt or PBKDF2, latency can reveal record existence or account cohort.

### 7.1. Mitigation strategy

1. Define a single target profile for new credentials.
2. Use verify-then-rehash on valid passwords to upgrade legacy records.
3. Prioritize controlled resets/migrations for high-risk accounts or excessively weak profiles.
4. Use the current dummy hash/profile for the unknown branch.
5. Measure timing across profile cohorts in an authorized test environment.
6. If needed, design work normalization grounded in benchmarks and the threat model.
7. Never lower the cost of new credentials merely to match faster legacy responses.

### 7.2. One dummy hash cannot match every legacy profile perfectly

An Argon2id dummy hash may not match the timing of low-cost bcrypt or old PBKDF2 profiles. Faster migration, tailored response timing policies, or bounded supplemental work on certain branches may be needed. Benchmark any added work because extra KDF execution increases DoS exposure.

Do not build a lookup table of dummy hashes per account state and let client-controlled input select the profile—that can introduce a new oracle.

### 7.3. Timing floors and jitter

Some systems add a minimum response floor or random jitter to mask timing signals. These are supplementary at best:

- Random jitter does not eliminate differences if an attacker collects enough samples.
- Sleeping increases worker occupancy and DoS exposure.
- A floor lower than the slowest KDF branch fails to equalize timing.
- An overly high floor penalizes latency for all users.

Prioritize real work equalization, profile migration, and bounded resource limits. If floors or jitter are used, benchmark and load-test them first.

## 8. Other endpoints to test

### 8.1. Password reset / forgot password

Do not return "email does not exist" for unknown accounts and "email sent" for existing ones if protecting account existence is a goal.

A public response can say: "If this address is eligible, recovery instructions will be sent." Perform lookups and email dispatch via an asynchronous job queue to minimize timing discrepancies. Never send emails for unknown accounts, while keeping HTTP responses consistent.

Never place reset tokens in responses, URL logs, analytics, or telemetry. Reset tokens must be random, single-use, time-limited, and stored/verified securely.

### 8.2. Registration and duplicate accounts

Returning "email already in use" discloses account existence. Depending on product requirements, return a generic response and notify the registered address privately, or require email ownership verification before revealing status.

Never allow an attacker to register a spoofed account to hijack an existing address. Generic responses do not replace uniqueness constraints, ownership checks, and safe database transactions.

### 8.3. MFA enrollment and recovery

Never disclose prior to authentication whether an email has TOTP, passkeys, security keys, or recovery codes enrolled. Only after password verification succeeds should the application proceed to the corresponding MFA step.

MFA resets and authenticator replacements must require appropriate recovery assurances. Never let a "check whether MFA is enabled" endpoint act as a user directory API.

### 8.4. Username availability and invitations

A username availability checker may be an intentional public product feature, yet still poses enumeration risk. Consider scoping, rate limiting, requiring invite tokens, or checking availability only after registration begins.

Invitation endpoints should respond consistently whether an email already has an account, does not yet have one, or already has a pending invite; record exact status in internal audit logs.

### 8.5. APIs, GraphQL, and multi-tenancy

Inspect differences between 403/404, null vs. permission errors, GraphQL `extensions`, pagination counts, and response shapes. For resource IDs, never let unauthenticated callers probe user IDs to determine tenant membership.

Authorization must enforce tenant/resource scope server-side. Generic responses never replace access control.

## 9. Rate limiting must not become an account oracle

Rate limiting is essential against credential stuffing, password spraying, and enumeration, yet poor design can leak account state or enable victim lockouts.

- Limiting strictly by username lets attackers deliberately lock out accounts.
- Limiting strictly by IP is easily bypassed via distributed sources.
- Limiting strictly by device cookie is defeated by deleting or forging cookies.
- Returning HTTP 429 only for existing accounts reveals record existence.
- Differing `Retry-After` values can expose internal counters.

Combine multiple dimensions: canonicalized candidate identity, IP/network, device/risk signals, and tenant. Candidate buckets should be tracked whether or not the account exists. Never put raw account identifiers in metric labels.

Rate limiting needs safe unlock/recovery policies. Never rely on indefinite hard lockouts alone; attackers can cause denial-of-service against privileged users.

## 10. Controlled timing testing

Timing tests require multiple samples because latency fluctuates with network, scheduler, cache, KDF worker, and background load.

Recommended workflow:

1. Use staging or a controlled test environment.
2. Create one synthetic existing account and one non-existent synthetic identifier.
3. Use identical routes, payload shapes, and candidate passwords.
4. Warm up the system before measuring.
5. Interleave request order: existing, unknown, unknown, existing.
6. Collect many samples within approved rate limits.
7. Record client-observed latency and, if permitted, server-side phase durations.
8. Compare medians, p90/p95, distributions, and effect sizes.
9. Repeat under varying load and cache conditions.
10. Store aggregate results only; never store passwords or encoded hashes.

### 10.1. Why interleave requests?

Measuring all existing requests first and all unknown requests second introduces temporal bias as background load or caches shift. Randomizing/interleaving order reduces time-based skew.

### 10.2. Never conclude from a single request

One slow request can be network jitter; one fast request can be a cache hit. Compare distributions and confidence intervals rather than single numbers.

### 10.3. Check both client and server

Client-observed latency reflects the signal an attacker actually sees. Server-side spans pinpoint lookup/KDF/queue bottlenecks without replacing external measurement. Never attach raw traces containing accounts or passwords to test reports.

### 10.4. Do not set a universal timing threshold

No single millisecond threshold fits all systems. KDF profiles, hardware, networks, concurrency, and SLOs vary. Establish environment-specific baselines and tolerances; focus on detecting repeatable, distinguishable differences.

## 11. Python example: response equivalence test

The example below illustrates a contract test using two synthetic fixtures. URL, client, and fixture names are hypothetical; adapt them to your application's test harness.

~~~python
def test_login_does_not_reveal_account_existence(client, synthetic_accounts):
    existing = synthetic_accounts.existing_email
    unknown = synthetic_accounts.unused_email
    candidate = "synthetic-wrong-password"

    existing_response = client.post(
        "/auth/login",
        json={"email": existing, "password": candidate},
    )
    unknown_response = client.post(
        "/auth/login",
        json={"email": unknown, "password": candidate},
    )

    assert existing_response.status_code == unknown_response.status_code
    assert existing_response.json() == unknown_response.json()

    # Compare stable public contract headers.
    for header in ("content-type", "cache-control"):
        assert existing_response.headers.get(header) == unknown_response.headers.get(header)

    # Never log response bodies/identifiers in test reports if sensitive.
~~~

This test verifies the response contract; it does not prove timing safety. Add dedicated tests for headers/cookies/redirects and integration paths.

### 11.1. Normalizing legitimate random fields

If responses include a random request ID, parse the JSON and strip only that specific field before comparing. Remove only verified random metadata; never strip error codes, account states, or MFA flags from assertions.

## 12. Python example: timing test

The following example uses a test client to measure request timing. Run only with synthetic fixtures in authorized environments. Cap sample counts and request rates; never use this to probe real accounts.

~~~python
import random
import statistics
import time

def measure_login(client, email, password):
    start = time.perf_counter_ns()
    response = client.post(
        "/auth/login",
        json={"email": email, "password": password},
    )
    elapsed_ms = (time.perf_counter_ns() - start) / 1_000_000
    return elapsed_ms, response.status_code

def collect_samples(client, existing_email, unknown_email, password, rounds=40):
    cases = (
        [("existing", existing_email)] * rounds
        + [("unknown", unknown_email)] * rounds
    )
    random.shuffle(cases)

    samples = {"existing": [], "unknown": []}
    for label, email in cases:
        elapsed_ms, _ = measure_login(client, email, password)
        samples[label].append(elapsed_ms)

    return samples

def summarize(samples):
    return {
        label: {
            "count": len(values),
            "median_ms": statistics.median(values),
            "min_ms": min(values),
            "max_ms": max(values),
        }
        for label, values in samples.items()
    }
~~~

This is a minimal harness. In real testing, keep raw timings in a controlled test environment, report aggregates, and apply appropriate statistical analysis. Do not treat close medians as absolute proof of safety, nor treat a minor single-run gap as a confirmed vulnerability.

## 13. Statistical testing and interpreting results

A timing test can compare:

- Medians and quantiles such as p50, p90, p95.
- Histogram/distribution plots.
- Bootstrap confidence intervals of median differences.
- Effect size or classifier separability between groups.
- Results across multiple runs, cache states, and load levels.

The objective is to evaluate whether an attacker can distinguish the two groups within realistic sample sizes and request budgets.

### 13.1. Avoid relying on p-values alone

With large samples, a statistical test can flag a tiny difference as "significant" even when it is unexploitable. Conversely, small tests can miss real side channels. Combine effect sizes, distributions, threat models, and sampling feasibility.

### 13.2. Never train classifiers on real user data

If evaluating latency classification accuracy, use synthetic fixtures only. Never collect real emails/accounts to build a dataset. Reports should contain aggregates and environment descriptions, never identifiers or credentials.

### 13.3. Noise does not equal safety

High network jitter can mask signals in one test run, yet an attacker can repeat requests or measure from closer infrastructure. Do not declare an endpoint safe merely because two boxplots partially overlap.

## 14. Testing account states and consistent responses

Beyond existing vs. unknown, verify:

- Wrong password.
- Account disabled.
- Account locked or throttled.
- Password expired / reset required.
- Email unverified.
- MFA enrolled vs. unenrolled.
- Soft-deleted account.
- Non-existent tenant or cross-tenant account.
- Malformed credential record.
- Legacy KDF profile.
- Temporarily unavailable KDF service/database.

States do not all require identical responses once a user has authenticated. Before ownership is proven, however, assess what information could leak.

### 14.1. Disabled and locked accounts

If a disabled account returns "account disabled" while an unknown account returns "not found", enumeration remains possible. Public responses can be generic while internal audit logs record disabled/locked with distinct reason codes.

Timing paths also matter: a disabled account might return early while an active account runs the KDF. A design may run dummy verification for ineligible accounts to narrow the gap, depending on the threat model and resource budget.

### 14.2. Accounts with MFA

Never reveal MFA status prior to password verification. Once the password is valid, issuing an MFA challenge is a required authentication step, part of a flow where the first credential factor has already been proven.

## 15. Testing identifier normalization and canonicalization

Emails and usernames may be normalized prior to lookup. Inconsistent branches can cause enumeration or account confusion.

Check:

- Case folding according to policy.
- Unicode normalization if supported.
- Leading/trailing whitespace.
- Domain normalization/IDNA if applicable.
- Username aliases and email aliases.
- Tenant scoping.
- Null bytes and control characters.
- Invalid encodings or oversized inputs.

Do not lowercase arbitrary parts of an email or normalize Unicode unless the system defines those semantics. Tests must match the identity store's contract. Two identifiers treated as equivalent must exhibit identical lookup and response behavior.

### 15.1. Invalid syntax vs. unknown account

A syntactically invalid identifier may be rejected before lookup. That is not necessarily enumeration because it does not reflect whether a record exists. Still, validation responses must not leak parser or database details; enforce length and format bounds before touching the KDF to prevent resource abuse.

## 16. Testing rate limiting, lockout, and concurrency

Test in an authorized environment with small quotas:

- Requests below threshold.
- Requests at threshold.
- Requests exceeding threshold.
- Two distinct synthetic identifiers.
- Concurrent requests targeting one fixture.
- Rate limits by IP, device, candidate account, and tenant.
- Counter resets after the window elapses.
- Controlled recovery/unlock flows.

Verify that unknown and existing accounts do not yield different responses or headers due to internal counters. If the rate limiter tracks buckets per normalized candidate, buckets must exist for every valid candidate, not only existing accounts.

Never use tests to lock out production accounts. Never send thousands of concurrent requests to test DoS; evaluate capacity via separately approved performance tests.

## 17. GraphQL, mobile, and secondary surfaces

Account enumeration is not limited to REST login endpoints.

### 17.1. GraphQL

Inspect:

- Error messages and error codes in `extensions`.
- Null objects vs. permission errors.
- Resolver timing.
- Pagination totals and search suggestions.
- Field-level authorization.

Never return a full `User` object merely because a client knows an ID. Resolvers must enforce server-side authorization per resource.

### 17.2. Mobile

Inspect response mappings, deep links, push notifications, and local caches. A mobile app might display a generic UI error while the underlying API response still leaks account state. Crash breadcrumbs and analytics must also omit unnecessary emails or reset tokens.

### 17.3. Support and admin APIs

Support endpoints may legitimately check whether an account exists, but must require authenticated staff with appropriate roles and auditing. Never allow an internal endpoint to act as an unauthenticated directory search simply because it is "not public."

## 18. Logging and telemetry during testing

Keep two goals separate:

- **Public responses:** never reveal account existence or credential state outside policy.
- **Internal security audits:** distinguish unknown account, wrong password, locked account, KDF failure, and rate limiting to detect abuse.

Telemetry should contain only event codes, phases, profile buckets, and independent correlation IDs. Never log candidate passwords, full encoded hashes, salts/digests, reset tokens, OTPs, or raw session cookies.

When timing-testing, save aggregate results like median/p95 and synthetic cohort labels. Never attach request bodies or full credential traces to bug tickets.

## 19. Case study: login leaks accounts by skipping the KDF

A hypothetical service has:

- Argon2id for new passwords.
- Login endpoint looks up the email first.
- If no account is found, the server returns 401 immediately.
- If found, the server runs Argon2id verification and returns 401 on wrong password.
- Response bodies match, but unknown-account latency is markedly lower.
- Forgot-password endpoint returns 404 for non-existent emails.
- APM logs raw URLs from the reset flow.

### 19.1. Impact

An attacker can:

1. Harvest existing email addresses via login timing.
2. Confirm additional accounts via forgot-password responses.
3. Use the list for phishing or credential stuffing.
4. Exploit reset token URLs if telemetry captures tokens in some flows.

Password hashes may be properly computed with Argon2id, yet the public auth flow and telemetry expose sensitive data elsewhere.

### 19.2. Remediation

- Add dummy Argon2id verification for unknown/disabled paths per policy.
- Standardize status codes, bodies, headers, cookies, and reset responses.
- Move reset email dispatch to an asynchronous queue.
- Migrate legacy profiles and measure timing across cohorts.
- Enforce multi-dimensional rate limiting while avoiding lockout DoS.
- Strip query tokens, bodies, and sensitive headers from gateways and APM.
- Add integration tests for response equivalence and timing regressions.
- Use internal audits with distinct reason codes without logging secrets.

### 19.3. Expected outcome

An unauthenticated client cannot distinguish existing accounts via response contracts or a stable timing signal within the tested threat model. Legitimate users still log in, complete MFA, and recover accounts smoothly; operations retains necessary audit trails.

## 20. Account enumeration test matrix

| Test case | Existing account | Unknown account | Expected outcome |
|---|---|---|---|
| Login response | Wrong password | Identical candidate password | Equivalent public response |
| Login timing | Real KDF verification | Dummy KDF verification | Distributions hard to distinguish under test conditions |
| Disabled account | Disabled account | Unknown | Status not disclosed in public response |
| Password reset | Reset requested | Unknown identifier | Equivalent message/status |
| Signup duplicate | Email already used | Fresh email | Does not disclose outside policy |
| MFA state | Factor enrolled | No factor | Hidden until password succeeds |
| Rate limit | Candidate has record | Candidate has no record | Policy response does not reveal record |
| Legacy KDF | Legacy profile | Current dummy profile | Cohort timing evaluated with migration plan |
| Tenant scope | Account in tenant A | Absent in tenant B | Membership not disclosed without authorization |
| GraphQL lookup | Valid ID | Non-existent ID | Error/data shape complies with policy |
| Telemetry | Existing event | Unknown event | Distinct internal reason codes, zero secrets |
| Malformed record | Corrupt hash | Unknown | No fail-open, no data leak |

## 21. Implementation and review checklist

### 21.1. Response contract

- [ ] Login unknown and wrong-password return consistent status/body/schema per policy.
- [ ] Headers, redirects, and cookies do not leak account state.
- [ ] Reset requests return generic responses.
- [ ] Signup duplicates do not accidentally create a directory oracle beyond product requirements.
- [ ] MFA enrollment/state is never revealed before authentication.
- [ ] API/GraphQL never discloses resource existence before authorization.

### 21.2. Timing and KDF

- [ ] Unknown accounts execute dummy verification using an approved KDF/profile.
- [ ] Dummy hash has a valid random salt and is tied to no real account.
- [ ] KDF errors/overload never fail open.
- [ ] Legacy profiles are inventoried, migrated, and timing-reviewed.
- [ ] Costs are never lowered just to make responses faster.
- [ ] Timing tests use multiple samples, interleaved order, and documented load conditions.
- [ ] KDF concurrency/queues are bounded against DoS.

### 21.3. Rate limiting, privacy, and operations

- [ ] Rate limits do not apply only to existing accounts.
- [ ] Lockouts do not let attackers easily lock out victims.
- [ ] Identifier normalization has an explicit contract.
- [ ] Logs/audits distinguish internal reasons without storing passwords/hashes/tokens.
- [ ] Synthetic fixtures are used for testing.
- [ ] CI never probes real emails or credentials.
- [ ] Alerts exist for enumeration patterns and recovery abuse.
- [ ] Regression tests run whenever KDF libraries/profiles, middleware, or gateways change.
- [ ] A runbook exists if account directory harvesting is detected.

## 22. Self-check questions

1. What is account enumeration, and how does it differ from credential stuffing?
2. Why can account existence be sensitive information?
3. Which channels besides HTTP status can disclose accounts?
4. Why can identical response bodies still differ in timing?
5. Why do unknown accounts often respond faster than wrong passwords?
6. How does a dummy password hash mitigate timing side channels?
7. Why must a dummy hash use a valid KDF/profile and its own salt?
8. How should an application respond if KDF workers are overloaded?
9. How can legacy bcrypt/PBKDF2 costs leak account cohorts?
10. Why can a single dummy hash not match every legacy profile perfectly?
11. What are the limitations of timing floors and jitter?
12. What response contract should a password reset endpoint use?
13. How can duplicate-account signup responses become a directory oracle?
14. When is it safe to reveal an MFA challenge without leaking accounts prior to authentication?
15. How can username-only rate limiting be abused to cause lockouts?
16. Why should rate-limit buckets exist even for non-existent identifiers?
17. How should timing tests interleave requests?
18. Why should you never draw conclusions from one or two measurements?
19. What do median, p95, effect size, and confidence intervals tell you?
20. Why does a p-value alone not prove exploitability?
21. What bugs can inconsistent identifier normalization cause?
22. How can GraphQL errors and pagination disclose accounts?
23. How can internal audits record distinct reason codes while keeping public responses generic?
24. Which data must never be saved in timing test reports?
25. How can you test account enumeration safely using synthetic accounts?

**Key takeaway:** **Account enumeration must be tested across every client-observable part of a response: status, body, headers, cookies, redirects, rate-limit behavior, and timing.** On password login, the account-not-found branch often skips the KDF; dummy verification with a valid profile reduces the gap, while legacy costs, account states, caches, and queues still require assessment. Combine response-equivalence tests, multi-sample timing tests, multi-dimensional rate limiting, safe recovery flows, and secret-free internal audits. Test exclusively with synthetic accounts in authorized environments; never harvest real account lists.
