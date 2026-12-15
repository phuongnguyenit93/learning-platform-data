# Login Using bcrypt

This case study describes how a customer portal implements login using bcrypt, from when a user creates a password through verification, hash upgrades, and operational monitoring. The scenario focuses on common engineering decisions: selecting the cost factor, handling long passwords, preventing account enumeration, bounding verification load, and migrating legacy hashes.

Password hashing is a critical component of an authentication system. When a database is exposed, password hashes can be used for offline password guessing. bcrypt makes each guess more resource-intensive than a standard fast hash, yet the protection level still depends on the cost factor, password strength, how the library processes inputs, and whether the hashes themselves are kept confidential. Nor does bcrypt replace HTTPS, MFA, rate limiting, or session management.

After completing this case study, learners will be able to:

- Describe registration, login, and password verification flows using bcrypt.
- Select a cost factor based on benchmarks and resource budgets.
- Handle bcrypt's byte-based input limit and avoid silent password truncation.
- Reduce the risk of account enumeration and login endpoint abuse.
- Upgrade the cost factor after successful login and migrate legacy hashes.
- Build testing and monitoring for the authentication flow.

## 1. System Context

A customer portal allows users to register using an email address and password. The authentication service is built in Node.js using a maintained bcrypt library to create and verify hashes. The database stores policy-normalized email addresses, password hashes, and account metadata. The service enforces HTTPS, issues sessions upon successful login, and supports MFA for high-risk operations.

Initially, the system was deployed with a fixed cost factor. After several years, user counts and login traffic increased. A review revealed that the cost factor had not been re-benchmarked on current infrastructure; some older accounts had been created with a different library version; and the registration form did not clearly communicate bcrypt's input limits.

The engineering team sets out to redesign the login flow with the following requirements:

1. Passwords are hashed with bcrypt using a unique salt per account.
2. The cost factor is chosen from benchmarks on production-equivalent infrastructure.
3. Verification uses the library's API rather than custom algorithms or manual hash comparison.
4. Users cannot distinguish a nonexistent account from a wrong password via error messages.
5. Verification load is bounded so the login endpoint cannot exhaust CPU.
6. Legacy hashes can be verified during a transition period and upgraded in a controlled manner.
7. No user passwords or hashes appear in logs, analytics, or reports.

## 2. Architecture and Data Flow

Core components:

| Component | Responsibility |
| --- | --- |
| Web/mobile client | Collects email and password, sends over HTTPS |
| Authentication API | Validates input, enforces rate limits, orchestrates bcrypt verification |
| User database | Stores account identifier, password hash, and status |
| bcrypt library | Generates hashes and verifies passwords against the stored format |
| Session service | Creates, refreshes, and revokes sessions after authentication |
| Monitoring/SIEM | Tracks latency, errors, login behavior, and abuse signals |

Registration flow:

~~~mermaid
flowchart TD
    A[User enters email and password] --> B[Client sends over HTTPS]
    B --> C[API validates input and password policy]
    C --> D[Measure input length in bytes]
    D --> E[bcrypt generates salt and hashes with chosen cost]
    E --> F[Store hash and account metadata]
    F --> G[Return registration result]
~~~

Login flow:

~~~mermaid
flowchart TD
    A[User submits login credentials] --> B[HTTPS and rate limit]
    B --> C[Look up account]
    C --> D{Account exists and valid input?}
    D -->|Yes| E[bcrypt compare against stored hash]
    D -->|No| F[bcrypt compare against dummy hash]
    E --> G{Password matches?}
    F --> H[Return generic error]
    G -->|No| H
    G -->|Yes| I[Check MFA and account status]
    I --> J[Create session]
    J --> K[Check cost and upgrade hash if needed]
~~~

These diagrams illustrate logical flows. A real implementation must enforce processing order, concurrency limits, and handling for locked, disabled, or MFA-required accounts.

## 3. Password Creation and Storing bcrypt Hashes

When a user registers or changes a password, the application does not encrypt the password for storage. It calls the bcrypt library's hash function. The library generates a random salt and feeds both salt and password through the algorithm to produce a hash value. The salt is embedded in the hash format; there is no need to store a shared salt in a separate table.

A bcrypt string typically encodes the version, cost factor, salt, and hash output in a single format. The exact structure depends on the variant and library. During verification, the library parses this information to perform the corresponding computation. Do not manually slice strings, extract salts, or assemble fields in application code when the library provides standard APIs.

### Node.js Hash Creation Example

This example uses the asynchronous API of a compatible bcrypt library. Package names and imports should be adjusted to match the project-approved library.

~~~javascript
const bcrypt = require("bcrypt");

const BCRYPT_COST = loadApprovedCostFromConfig();
const MAX_BCRYPT_INPUT_BYTES = 72;

async function createPasswordHash(password) {
  if (typeof password !== "string") {
    throw new Error("Invalid password input");
  }

  const byteLength = Buffer.byteLength(password, "utf8");
  if (byteLength > MAX_BCRYPT_INPUT_BYTES) {
    throw new Error("Password exceeds the supported length");
  }

  // bcrypt.hash generates a unique random salt for this invocation.
  return await bcrypt.hash(password, BCRYPT_COST);
}
~~~

Key invariants to maintain:

- The cost is loaded from an approved, benchmarked configuration—never accepted from a user request.
- Use the asynchronous API to avoid blocking the event loop during bcrypt computation.
- Never generate a static salt or reuse the same salt across multiple accounts.
- Never log passwords, salts, or hashes.
- Never truncate passwords that exceed the input limit.
- Never substitute fast hashes such as plain SHA-256 for bcrypt.

### The 72-Byte Limit

Traditional bcrypt implementations process at most 72 bytes of input. Some libraries reject longer inputs, while some older implementations silently truncate anything beyond that limit. This limit is measured in bytes, not characters. Unicode passwords can consume multiple bytes per character.

For example, two passwords sharing the same first 72 bytes but differing afterward can be treated as identical inputs if the library truncates the remainder. This reduces password uniqueness and can produce unexpected authentication behavior.

For new accounts, if using bcrypt directly, product policy should enforce the byte-length limit and reject inputs exceeding it with a clear message—never truncate and proceed with registration. If the product must support longer passphrases, consider an appropriate algorithm such as Argon2id or a bcrypt pre-hashing construction that has been designed, tested, and documented by a trusted library. Never arbitrarily combine SHA-256 with bcrypt on your own.

For legacy accounts created by a library that truncated inputs, do not enforce the new rejection rule without a compatibility assessment. Identify the affected cohort, review the library version documentation, and plan a password reset or safe migration. Never silently alter password interpretation in a way that locks legitimate users out of their accounts.

## 4. Selecting the Cost Factor via Benchmarks

bcrypt's cost factor controls the work iterations exponentially. Raising the cost substantially increases hash generation and verification time. This raises the cost per password guess for an attacker, while also increasing the cost per legitimate login.

No single cost factor fits every system. The team must benchmark on hardware and resource limits close to production under both isolated and concurrent load. Base target selection on:

- The login endpoint's latency budget.
- p50, p95, and p99 of the verify operation.
- Throughput under simultaneous logins.
- CPU utilization, CPU throttling, and queue depth.
- Timeout, error, and restart rates.
- Headroom for peak hours and concurrent login bursts.
- Required offline guessing resistance per security policy.

Cost selection procedure:

1. Measure the current configuration to establish a baseline.
2. Test cost factors permitted by the library and security policy.
3. Measure hash generation and verification separately.
4. Ramp up load to identify where p95/p99 exceeds the SLO.
5. Check capacity when an instance is lost or autoscaling lags behind.
6. Choose the highest cost that still satisfies security, latency, and capacity requirements with a safety margin.
7. Record library version, CPU model, core count, runtime, worker configuration, and measurement date.

Do not lower the cost solely to make the endpoint faster without root-cause analysis. Slow database queries, CPU throttling, thread pool limits, or unbounded queues can also cause high latency. Measure bcrypt duration separately to avoid misattributing all latency to the algorithm.

### Sample Benchmark Results Table

The following table is a template for recording results; cells must be populated with actual measurements from your environment rather than fixed recommended values.

| Cost Factor | Verify p50 | Verify p95 | Verify p99 | CPU/RAM Under Load | Assessment |
| --- | --- | --- | --- | --- | --- |
| Legacy | Record measurement | Record measurement | Record measurement | Record measurement | Baseline |
| Candidate A | Record measurement | Record measurement | Record measurement | Record measurement | Compare against SLO and policy |
| Candidate B | Record measurement | Record measurement | Record measurement | Record measurement | Compare against SLO and policy |
| Candidate C | Record measurement | Record measurement | Record measurement | Record measurement | Compare against SLO and policy |

The selected cost must be validated under peak load conditions, not merely on an idle benchmark machine. bcrypt is primarily CPU-bound; as concurrent verifications rise, CPU and workers can saturate. Concurrency caps and bounded queues prevent an abnormal login burst from exhausting resources.

## 5. Verifying Passwords at Login

When a user submits an email and password, the API looks up the account and invokes the bcrypt library's compare function. The compare function accepts the submitted password and stored hash, reads the salt and cost from the hash format, and computes the check. The application does not generate a new salt during login.

Logic example:

~~~javascript
const bcrypt = require("bcrypt");

async function verifyLogin(email, password) {
  if (typeof password !== "string") {
    return { authenticated: false };
  }

  const user = await users.findByNormalizedEmail(normalizeEmail(email));
  const byteLength = Buffer.byteLength(password, "utf8");
  const withinBcryptLimit = byteLength <= 72;

  // DUMMY_HASH is a precomputed test hash with an equivalent cost.
  // Do not generate a new dummy hash per request.
  const hashToCheck =
    user && withinBcryptLimit ? user.passwordHash : DUMMY_HASH;

  const matches = await bcrypt.compare(password, hashToCheck);

  if (!user || !withinBcryptLimit || !matches) {
    return { authenticated: false };
  }

  if (!user.isActive) {
    return { authenticated: false };
  }

  return { authenticated: true, userId: user.id };
}
~~~

This pseudocode illustrates a system whose policy from the outset restricts bcrypt passwords to at most 72 bytes. `DUMMY_HASH` must have a valid format and a cost matching the active hash cohort. For systems with multiple legacy costs, consider an appropriate dummy hash strategy and evaluate timing via testing; avoid using a low-cost dummy hash that exposes an obvious difference.

For legacy systems that previously accepted passwords exceeding bcrypt's limit, build a dedicated compatibility flow before enforcing the length check above. Never alter active verification rules without identifying affected accounts. Password resets may be necessary for cohorts whose inputs were truncated.

### Preventing Account Enumeration

Login responses should return the exact same message for a nonexistent email, a wrong password, or an account disallowed from logging in—for example, "Invalid email or password." Never return "Email not registered" in one case and "Wrong password" in another if doing so lets outsiders enumerate accounts.

An additional technique is using a precomputed dummy hash to execute a comparable-cost compare operation when the account does not exist. This reduces observable timing discrepancies, though it does not guarantee identical timing. Measure in practice, keep messages generic, and enforce rate limits.

Never run a synchronous bcrypt operation inside a request handler where it blocks the event loop. Use the asynchronous API and bound active verifications. An attacker could intentionally send many requests to exhaust CPU even without knowing any valid accounts.

## 6. Protecting the Login Endpoint

Slow KDFs increase verification cost. Consequently, the endpoint must be protected against excessive invocation. Combined controls include:

- Rate limiting by account, source, and risk signals; do not rely solely on IP because many users share networks.
- Bounding concurrency and using finite-sized queues.
- Enforcing timeouts and controlled rejection when overloaded.
- Monitoring for credential stuffing, brute force, repeated failures, and multi-account probing.
- Avoiding permanent account lockouts based solely on failed attempts, which attackers can exploit to cause denial of service.
- Requiring MFA or step-up verification for sensitive actions and high-risk signals.
- Not disclosing account existence via messages, error codes, or easily measurable timing differences.
- Limiting request body size and input types to avoid unexpected resource consumption.

Rate limiting protects the online verification flow. It does not restrict offline guessing if an attacker obtains the hash database. Once the database is exposed, password strength, cost factor, unique salts, and attacker computation time determine resistance.

### Post-Authentication Sessions

After `bcrypt.compare` succeeds, the application must complete account status checks and MFA before issuing an authenticated session. Session IDs must be unpredictable, protected via HTTPS, appropriately scoped in lifetime, and revocable. Password changes or detected account compromises must trigger appropriate session and token revocation policies.

Never place password hashes inside sessions, cookies, or tokens. Sessions should hold only identifiers and references needed for authentication state; permissions and sensitive attributes must be checked server-side.

## 7. Upgrading the Cost Factor After Successful Login

The cost factor may need to be raised as hardware improves or security policy evolves. A bcrypt hash embeds the cost used at creation. After `compare` succeeds, the application can read the cost from the hash via the library API. If the cost is below the target configuration, the application hashes the newly verified password at the target cost and updates the database.

Example:

~~~javascript
const bcrypt = require("bcrypt");

async function upgradeHashIfNeeded(user, password) {
  const currentCost = bcrypt.getRounds(user.passwordHash);
  const targetCost = loadApprovedCostFromConfig();

  if (currentCost >= targetCost) {
    return;
  }

  const upgradedHash = await bcrypt.hash(password, targetCost);

  // Conditional update to avoid overwriting a concurrent password change.
  await users.updatePasswordHashIfUnchanged({
    userId: user.id,
    expectedOldHash: user.passwordHash,
    newHash: upgradedHash
  });
}
~~~

Critical conditions:

- Upgrade only after the password has been verified successfully.
- Generate a fresh salt through the bcrypt library.
- Never persist plaintext passwords for deferred upgrades.
- Update conditionally against the old hash to avoid overwriting a concurrent password change.
- Log upgrade outcomes using non-sensitive metadata without recording the hash or password.
- If hash parsing fails or the cost falls outside the supported range, do not run an unbounded computation; route through error handling and inspect the data.

Rehashing upon successful login only upgrades how the password is stored. If the old hash was exposed and the password may have been cracked, rehashing that same password does not make it new. Users in the affected risk scope must be required to set a new password and have related sessions and tokens revoked.

## 8. Migrating Hashes from Legacy Systems

Suppose the system holds three account groups:

| Group | Current Storage | Handling Approach |
| --- | --- | --- |
| A | bcrypt meeting target cost | Continue verifying; no rehash needed while configuration remains approved |
| B | bcrypt below target cost | Rehash upon next successful login |
| C | Legacy fast hash or unacceptable format | Verify via controlled compatibility flow, then rehash or require password reset |

Before migrating, inventory hash formats, costs, library versions, and account cohorts. Never guess algorithms from string length alone. Determine which library created the hashes, how Unicode was handled, and what input limits applied in each version.

### Migration Plan

1. Deploy code capable of identifying and verifying existing valid formats.
2. Standardize account creation and password change flows on the target bcrypt configuration.
3. For accounts using lower-cost bcrypt, upgrade hashes after successful login.
4. For accounts using fast hashes or insecure formats, set a transition deadline and decide whether immediate resets are required.
5. Track the count of accounts still on legacy formats without emitting hash values in metrics.
6. After the deadline, handle inactive accounts per policy: require reset, lock via workflow, or retain under an approved exception.
7. Remove legacy verification code after confirming no accounts require it and recovery plans are in place.

Legacy hashes cannot be batch-rehashed into bcrypt without the original passwords. Hashes are one-way; the system can only upgrade when a user supplies a valid password during login or sets a new password. Never attempt to decrypt, crack, or send legacy hashes to external services to recover passwords.

## 9. Incident Response If the bcrypt Database Is Exposed

If a database containing bcrypt hashes is accessed without authorization, the response team must determine what data was actually read or exfiltrated, the timeframe, account count, and other fields present in the copy. bcrypt slows offline guessing but does not eliminate the risk, particularly when users chose weak passwords or the cost factor was low.

Key steps:

1. Preserve audit logs, IAM records, network flows, backup metadata, and access evidence.
2. Identify which databases, replicas, snapshots, and export files may have been exposed.
3. Inventory algorithms, costs, formats, and affected account cohorts in scope.
4. Verify whether a pepper or supplementary secret exists and whether it was accessed.
5. Revoke potentially exposed sessions/tokens; rotate API keys and service secrets if present in affected data.
6. Require users to set new passwords based on risk assessment, prioritizing weak hashes or accounts showing guessing activity.
7. Monitor for unusual logins, credential stuffing, and signs of password reuse.
8. Issue notifications per applicable legal, privacy, and contractual requirements.

bcrypt salts are not secret and do not require separate rotation like a cryptographic key. Creating new hashes automatically generates fresh salts. If the system uses an additional pepper, evaluate that key separately and manage it through a secret manager/HSM under a compatibility plan.

## 10. Testing and Monitoring

Testing should cover correctness, security, and performance.

### Functional Testing

- Registration creates a new bcrypt hash and different salts for two accounts with the same password.
- Login with the correct password succeeds.
- Login with a wrong password fails with a generic message.
- Nonexistent accounts receive a response revealing no difference.
- Hashes with older costs verify and upgrade properly after successful login.
- Invalid hashes or unsupported formats are handled safely.
- Password changes generate new hashes and invalidate or prevent reuse as designed without leaking old passwords.
- Conditional hash updates do not overwrite concurrent password changes.

### Input Limit Testing

- ASCII passwords within limits are processed intact.
- Unicode passwords are measured in UTF-8 bytes.
- Passwords exceeding the limit are rejected per policy, never silently truncated.
- Legacy accounts with historical input behavior are handled per the migration plan.
- No unexpected trimming, lowercasing, or character normalization occurs outside published policy.

### Security and Performance Testing

- Verify rate limits and concurrency caps.
- Send controlled concurrent load to confirm p95/p99 latency, CPU, and queue depth stay within thresholds.
- Verify the endpoint does not disclose account existence via messages or obvious timing differences.
- Confirm passwords, hashes, salts, and tokens never appear in logs, traces, analytics, or crash reports.
- Verify sessions can be revoked after a password change or incident.
- Confirm libraries and runtimes are patched per dependency management processes.

### Operational Metrics

| Metric | Purpose |
| --- | --- |
| Login success/failure rate | Detect shifts in authentication behavior |
| bcrypt verify latency p50/p95/p99 | Track user experience and KDF cost |
| bcrypt operations in flight | Monitor concurrency |
| CPU utilization/throttling | Detect CPU saturation |
| Queue depth and timeouts | Detect queued or dropped requests |
| Account ratio by cost group | Track upgrade progress without exposing hashes |
| Hash format error count | Detect malformed data or incompatible changes |
| Rate-limit events | Identify endpoint abuse |

Metrics must not contain full emails unless strictly necessary, nor passwords, hashes, salts, session tokens, or API keys. Use minimized identifiers or aggregate counts appropriate for operational use.

## 11. Common Mistakes

- **Picking a cost factor from an internet example.** Hardware and traffic differ across systems; benchmark and apply an approved policy.
- **Placing plain SHA-256 in front of bcrypt.** Do not add an undesigned, untested preprocessing layer; it can cause compatibility bugs or flawed security properties.
- **Generating a fixed salt.** Every password requires a unique salt; use the standard hash API so the library manages salts.
- **Truncating passwords at 72 bytes.** Two different passwords can collapse to the same input; reject oversized inputs or choose an algorithm suited to long passphrases.
- **Comparing hashes with string equality operators.** Use the bcrypt library's compare API.
- **Running bcrypt synchronously inside request handlers.** This can block the event loop and degrade the entire service.
- **Leaving concurrent verifications unbounded.** A traffic burst can exhaust CPU.
- **Returning distinct errors for nonexistent emails.** This leaks the account list.
- **Raising the cost without supporting old hashes.** Inactive accounts can get locked out.
- **Rehashing old passwords after a breach and treating it as remediated.** If passwords may have been cracked, users must set new passwords.
- **Logging hashes for debugging.** Logs become a copy of the credential database and open another leak path.

## 12. Case Conclusion and Discussion Questions

In this case study, the engineering team implements a bcrypt login flow with library-generated unique salts, a cost factor benchmarked on real infrastructure, asynchronous APIs, and concurrency limits. The endpoint enforces generic error messages, rate limits, MFA checks, and session management. Inputs are validated by byte length to prevent unintended truncation; legacy cohorts are handled with compatibility plans and password resets where needed.

Older low-cost bcrypt hashes are upgraded after successful login by verifying first and then generating a new hash. Weak or potentially compromised hash cohorts are required to change passwords based on incident scope. Dashboards track latency, CPU, queues, errors, and migration progress without storing passwords or hashes in metrics.

Discussion questions:

1. Why must the cost factor be chosen from benchmarks on the system itself?
2. What can happen if a bcrypt library truncates passwords longer than 72 bytes?
3. How does a dummy hash help reduce account enumeration risk, and what does it fail to solve?
4. Why can't upgrading the cost after a successful login replace a password reset following a database leak?
5. Which metrics should be monitored to tell whether bcrypt is slowing down the endpoint or causing overload?

**Suggested Answers:** The cost factor directly governs verification time and load capacity, so it must be measured under real hardware and traffic. The 72-byte limit can cause passwords sharing the same prefix to collide if the library truncates input. A dummy hash ensures nonexistent-account checks still execute a comparable-cost bcrypt operation, yet it does not guarantee identical timing and does not replace rate limiting. Raising the cost only changes the storage cost of the same password; if the old password was guessed, the user still needs a new password. Monitor p95/p99 latency, throughput, CPU, concurrency, queue depth, timeouts, and error rates to evaluate operations.

Secure bcrypt login is the result of coordinated engineering decisions: hashing with a standard library, unique salts, benchmarked cost, proper input-limit handling, load-controlled verification, session protection, and planned migration. When each decision is tested and monitored, the system improves resistance against offline guessing while maintaining a reliable login experience.
