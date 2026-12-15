# Cost for Registration: Choosing a Safe Work Factor That Sustains Load

During account registration, an application typically receives a new password, checks policy rules, and **computes a password hash before storing the credential**. This computation must be expensive enough to slow down **offline** password guessing if the hash table is exposed. Yet registration requests usually come from **unauthenticated** users, so an attacker can also send massive numbers of requests to force the server into repeatedly running expensive computations.

Therefore, the question **"Cost for Registration"** in the **Work factor** chapter has two inseparable sides:

1. **Data safety after hash exposure:** every password guess must consume CPU/time and, with an appropriate algorithm, substantial memory.
2. **Registration service availability:** concurrency, wait times, resource limits, and anti-abuse mechanisms must be measured and controlled.

This article belongs to the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module: one-way password storage and verification instead of decryptable encryption; comparing Argon2id, bcrypt, scrypt, and PBKDF2; using salts; tuning costs; and designing for hash upgrades and authentication-flow protection. **There is no single optimal work factor for every infrastructure.** The goal of this lesson is a methodology to select, implement, and verify cost on the **registration path**.

## 1. What Is the Work Factor During User Registration?

A **work factor** is the set of parameters controlling the amount of resources needed to compute or verify a password hash. Depending on the algorithm, it is expressed via iteration count, computation time, memory, or parallelism. Password hashing differs from direct SHA-256: SHA-256 is designed to hash fast, whereas a password KDF intentionally makes each password check pricier.

Typical flow:

~~~text
User-submitted password
       |
       v
Validate requirements and password policy
       |
       v
Generate unique random salt, run password KDF
       |                    ^
       |                    |
       |             current work factor
       v
Self-describing hash string (algorithm, salt, parameters, output)
       |
       v
Save account record
~~~

Creating a hash on the registration path must use the **same approved protection policy used for new passwords**. When a user changes or resets their password, the system must also create a new hash under the current policy. During login, the library must verify using the parameters attached to the **stored record**, and may upgrade the hash after a valid verification.

**Salt** and **work factor** solve two different problems:

| Component | Purpose | Notes during registration |
|---|---|---|
| Random salt | Prevents reusing computations across hashes; identical passwords typically yield different hashes | Library generates a fresh salt **for every hash creation**, which can be stored publicly alongside the hash |
| Work factor | Increases the cost of computing one candidate password | Must be measured against hardware, load, latency, and RAM/CPU budgets |
| Hard-to-guess password | Expands the candidate space an adversary must search | Check common/breached passwords; encourage long, unique passwords |
| Pepper (if used) | Adds an application-side secret to protect against certain database-only exposure scenarios | Managed separately; does not replace salt or a password KDF |
| Rate limit | Restricts online request sources | Reduces the risk of bulk account creation and resource exhaustion |

Even a 256-bit hash output **does not create 256 bits of entropy** for a user-chosen password. The work factor does not make a weak password random; it only makes each guess more expensive.

## 2. The Registration Path Is Particularly Sensitive to Abuse

Unlike login for an existing account, a registration endpoint usually lets unidentified visitors trigger new hash computations. Raising the work factor without concurrency limits allows an attacker to weaponize the security control itself to cause **denial of service (DoS)**.

| Scenario | Threat | Appropriate control |
|---|---|---|
| Sending thousands of fake registration requests | Every request forces CPU/RAM to run the KDF | Rate limiting, admission control, bounded queues, anti-bot policies |
| Submitting an extremely long password | String handling, memory, and preprocessing layers spike unexpectedly | Byte-length input caps, consistent Unicode handling, safe rejections |
| Creating many unverified-email accounts | Wastes hashing, database writes, and email sending | Pending-account lifecycle management, send limits, anti-spam, and bounded data cleanup |
| CPU/RAM saturated during peak hours | Registration, login, and password recovery all slow down | Shared KDF budget, concurrency limits, and prioritizing critical auth paths |
| Database exposed later | Adversary tests passwords without going through the API | Dedicated password KDF, unique salts, and benchmarked work factor |
| Pepper key leaked or unavailable in operations | Difficulty verifying hashes or loss of an added defense layer | Secret management, monitoring, and key rotation/recovery procedures |

**Rate limiting does not stop offline guessing after an adversary copies hashes.** Conversely, a high work factor alone cannot stop an adversary from sending endless online registration requests. Both measures must be designed together.

The design must distinguish between **requests accepted for processing** and **successfully created accounts**. A request rejected early for exceeding quotas must not consume a KDF slot. A valid request that fails while writing to the database must not leave behind a half-created credential state either.

## 3. Choosing an Algorithm and Understanding Cost Parameters

| Algorithm | Typical parameters | Primary effect | Key considerations |
|---|---|---|---|
| **Argon2id** | `m` (memory), `t` (passes), `p` (parallelism) | Increases compute and memory resources, curbing advantages of many guessing hardware types | Preferred in many new designs; must bound RAM under concurrent requests |
| **scrypt** | `N`, `r`, `p` | Uses substantial memory and computational work | Core memory is usually roughly `128 × N × r` bytes, excluding overhead; must measure empirically |
| **bcrypt** | Cost factor, often denoted `cost` | Computational cost grows steeply with cost | Raising cost by one step roughly doubles work; many libraries cap input at 72 **bytes** |
| **PBKDF2-HMAC** | PRF/HMAC and iteration count | Increases operation count, primarily consuming CPU | Fits certain platform/compliance mandates; evaluate adversary hardware-acceleration advantage |

All of these algorithms can verify passwords after storing a hash, yet they do not necessarily offer the same guessing difficulty at identical latency. For example, **200 ms of Argon2id with large memory** and **200 ms of PBKDF2 on an application CPU** do not imply identical cost for an adversary's hardware.

Never use response time on one host as "proof of uncrackability": an adversary can use GPUs/ASICs, parallelism, optimized tools, and a different budget. Server-side measurements are only **one input** into security decisions alongside algorithm specifications and the threat model.

### Example Argon2id Policy

~~~text
algorithm     = Argon2id
memory_cost   = 65536 KiB    # 64 MiB for one hash
time_cost     = 3            # number of passes
parallelism   = 1
salt_length   = 16 bytes
output_length = 32 bytes
~~~

This is an **example for calculation and benchmarking**, not a mandatory threshold for every system. Parameters must fit execution capacity and approved recommendations at deployment time. Do not arbitrarily lower `m` or `t` just to avoid overload errors before analyzing traffic and concurrency controls.

The salt is generated by the library via a CSPRNG and stored alongside the hash. In Argon2id's PHC format, an illustrative record looks like:

~~~text
$argon2id$v=19$m=65536,t=3,p=1$<salt_base64>$<derived_base64>
~~~

The angle-bracketed segments are placeholders, **not real hash values**. The verifier reads the version and parameters from the stored string; parameter data must be validated within permitted bounds so corrupted or maliciously altered records cannot cause overload.

## 4. Defining a Latency Budget Before Choosing a Work Factor

Do not rely on the gut feeling that "the slower the hash, the safer it is" as the sole criterion. Development and operations teams should agree on measurable quantities:

- **Registration latency:** p50, p95, p99 percentiles for the full valid request, and separately for the password KDF execution time.
- **CPU budget:** actual usable cores, baseline load, growth headroom, and container/pod limits.
- **RAM budget:** KDF memory per task, concurrent task count, heap/runtime, and reserve headroom.
- **Traffic:** average, peak, burst, and blocked registration volume—especially during campaign launches or open registration windows.
- **Cross-impact:** does registration delay login or password resets on the same cluster?
- **Security requirements:** permitted algorithms, minimum parameters, offline hash exposure, plan to raise work factors, and record upgrades.

**KDF latency and request latency are two different metrics.** An Argon2id call may take 180 ms in a single-task benchmark, yet a registration request can stretch to multiple seconds if waiting in queues, querying the database, sending email, or contending for resources.

### Example Request Budget Breakdown

Suppose the team sets an **illustrative internal target**, not a universal standard:

| Stage | Target measured in test lab |
|---|---:|
| Input, policy, and admission checks | 20 ms |
| Password KDF | 200 ms |
| Transactional credential write | 30 ms |
| Communication and miscellaneous headroom | 100 ms |
| **Estimated total budget** | **350 ms** |

The sum above only assists planning when steps run sequentially and excludes wait time from resource contention. For asynchronous email flows, measure queuing and delivery separately. In real systems, **p95/p99 thresholds** are more meaningful than summing averages.

## 5. Calculating KDF Concurrency and Memory

From **Little's Law**, in steady state, if hashes start at a rate of \(\lambda\) tasks/second and each task stays in the KDF stage for an average time of \(W\) seconds, the average number of concurrently executing KDF operations is approximately:

\[
L=\lambda W.
\]

This is an **average value under steady-state assumptions**, not a peak level or a mandatory queue size. If the endpoint receives 100 requests/second but only 30 valid requests reach the KDF, use **30 KDFs/second**, not 100.

With each hash using about \(M\) MiB of configured memory, memory for concurrent KDF tasks is initially estimated as:

\[
RAM_{\mathrm{KDF}}\approx L \times M.
\]

In real systems, add runtime memory, library allocation overhead, buffers, stacks, other processes, OS memory, and safety headroom. Argon2id's `p` parameter is internal parallelism, **not an automatic straight multiplier of `m` by `p`**: its meaning and total memory must be understood from the specification/implementation and confirmed by real measurements.

### Example A: Steady Registration Load

Suppose:

- After filtering steps, the system runs \(\lambda=50\) hashes/second.
- Each Argon2id calculation averages \(W=0.2\) seconds.
- Each operation is configured to use \(M=64\) MiB.

Then:

\[
L=50\times0.2=10\text{ concurrent KDF tasks (average).}
\]

\[
RAM_{\mathrm{KDF}}\approx10\times64=640\text{ MiB}.
\]

**640 MiB is only the configured KDF memory**, not the host's total RAM. Additionally, 50 KDFs/second at 200 ms each represents substantial compute demand; inspect actual CPU and core counts before concluding the system can sustain this throughput.

### Example B: Peak Traffic

If average duration remains 0.2 seconds while the rate rises to **150 KDFs/second**, average concurrency is roughly:

\[
L=150\times0.2=30.
\]

\[
RAM_{\mathrm{KDF}}\approx30\times64=1920\text{ MiB}\approx1.875\text{ GiB}.
\]

This is still not an upper bound. If CPU contention pushes each hash from 0.2 to 0.5 seconds, waiting/running tasks can keep climbing if inputs are unbounded. Request arrivals outpacing processing capacity lead to **long queues, timeouts, and RAM exhaustion**, even before the database reaches maximum capacity.

### From Estimates to Resource Allocation Limits

If an instance allocates at most 512 MiB **specifically for KDF work**, and each task uses nearly 64 MiB, you only have **8 slots by theoretical division**. In practice, choose a lower number or rely on measurements to leave headroom; CPU may also become the bottleneck before RAM. With multiple instances, calculate aggregate throughput and load on shared components rather than mechanically multiplying slots by pod count.

Therefore, the design should define a **maximum number of active hashing tasks** and **maximum waiting requests**, rejecting excess load per policy. Never let queues holding plaintext passwords grow unboundedly: unbounded queues both increase DoS risk and keep sensitive data in memory longer.

## 6. Benchmarking and Parameter Selection Workflow for Registration

A practical workflow can proceed through these steps:

### Step 1 — Choose Algorithm and Library Version

Prefer Argon2id when the ecosystem and deployment requirements allow. If using scrypt, bcrypt, or PBKDF2-HMAC, document the rationale, version, limits, and approved parameters. Choose a vetted password hashing library providing APIs to hash, verify, and detect when a record needs rehashing.

Never hand-roll Argon2id or PBKDF2 from SHA loops. Never replace password hashing with decryptable symmetric encryption: password verification **does not require** recovering the original password.

### Step 2 — Measure a Single Task on a Near-Production Environment

Measure multiple times with representative inputs in a warmed-up state, recording p50/p95 along with peak RAM and CPU. Measure under **real container limits, CPU quotas, machine types, and operating systems**, because laptop benchmarks can differ sharply from production.

Example minimum test suite:

~~~text
Scenario 1: one hash task on one instance
Scenario 2: 2, 4, 8, ... concurrent tasks within allowed limits
Scenario 3: full registration request with DB and email queue
Scenario 4: concurrent registration + login + password reset
Scenario 5: CPU/RAM limits configured near thresholds
Scenario 6: Unicode inputs and maximum accepted length
~~~

Different inputs should not drastically change KDF cost once normalized into valid form, yet you must still measure Unicode handling, password checks, data lookups, and input byte-length limits prior to hashing.

### Step 3 — Tune Parameters in a Controlled Way

For Argon2id, choose memory and time according to offline risk and load limits, then refine `m`, `t`, `p` by measurement. For bcrypt, step `cost` in small increments and re-measure because work grows exponentially. For PBKDF2-HMAC, iteration count is a direct lever for compute work; for scrypt, evaluate memory, CPU, and `N/r/p` together.

The output should not just be "hashing takes 200 ms" but a **versioned policy**, for example:

~~~yaml
# Illustrative configuration, not a mandatory default
passwordHashPolicy:
  algorithm: argon2id
  memoryKiB: 65536
  iterations: 3
  parallelism: 1
  saltBytes: 16
  digestBytes: 32
  maxConcurrentHashesPerInstance: 6
  maxWaitingRegistrationsPerInstance: 12
  benchmarkEnvironment: "production-equivalent"
  reviewWhen: "hardware, traffic, or security requirements change"
~~~

The `maxConcurrentHashesPerInstance` and `maxWaitingRegistrationsPerInstance` keys in the example are **application orchestration rules**, not cryptographic parameters of Argon2id. The values 6/12 merely illustrate policy notation and must be benchmarked independently.

### Step 4 — Test Under Load and Abuse Scenarios

Test the legitimate registration flow under rising load, then test early-rejected requests and requests concurrent with logins. Verify overload behavior: no OOMs, no unbounded memory growth, no accounts granted when transactions do not commit, and no automatic lowering of the work factor just because queues are long.

### Step 5 — Finalize Thresholds and Review Schedule

Document the algorithm, parameters, library, infrastructure, measurement results, resource limits, review date, and approver. Re-evaluate when hardware gets faster, threat models shift, registration rates grow, or older configurations are found inadequate.

## 7. Structuring the Registration Flow to Avoid Wasted KDF Work

Check ordering helps cut down KDF runs on invalid requests, while still protecting user data and avoiding leaking account existence.

~~~mermaid
flowchart TD
    A["Registration request over HTTPS"] --> B["Bound payload size & data format"]
    B --> C["Check quotas, abuse, and system health"]
    C --> D{"Allowed to proceed?"}
    D -->|No| E["Respond per policy, skip KDF"]
    D -->|Yes| F["Check email, password policy, registration eligibility"]
    F --> G{"Input valid?"}
    G -->|No| H["Return appropriate input validation message"]
    G -->|Yes| I["Acquire a bounded KDF permit"]
    I --> J{"Permit available within wait limit?"}
    J -->|No| E
    J -->|Yes| K["Hash with fresh salt & approved work factor"]
    K --> L["Transactionally store credential and account state"]
    L --> M["Enqueue email verification notification"]
    M --> N["Return registration response"]
~~~

Cheap checks that can run before the KDF include email syntax, byte-length limits, basic password policy, anti-abuse state, and validity of completed session/verification steps. **Never store plaintext passwords to "hash later when resources free up"** in databases, message queues, or telemetry. If policy requires email verification before setting a password, complete verification first and **ask the user to enter their password in the subsequent step**, rather than holding plaintext while waiting on email.

Checking whether an email already exists requires care. If the endpoint returns visibly different responses or timing for existing versus non-existing emails, an attacker can **enumerate accounts**. Use neutral responses, asynchronous handling, or an email-ownership verification flow; test the approach carefully, because skipping the KDF for duplicate accounts can create a timing difference. Conversely, unconditionally running the KDF for every duplicate email just to mask timing can make DoS easier. This is an architectural trade-off balancing anti-enumeration against resource budgets.

### Multi-Layer Load Controls

- **At the edge/API gateway:** rate-limit by source, ephemeral identity, bot signals, and aggregate traffic; avoid relying solely on IP since many users share NAT.
- **In the application:** bound KDF permits and queue sizes; reject or throttle requests exceeding limits instead of waiting forever.
- **At the account layer:** cap registration/verification starts on the same email or domain per risk; prevent bulk email harassment.
- **At the resource layer:** monitor CPU, RAM, queue time, KDF operation count, and timeout rate; have separate resource scheduling if logins are impacted.
- **At the data layer:** enforce unique account constraints, consistent transactions, and cleanup TTLs for unverified accounts; avoid retaining unnecessary hashes.

CAPTCHA or interactive verification steps can reduce abuse in some situations, but **they are not the sole safeguard** and provide no defense against offline guessing.

## 8. Implementation Pseudocode: Quota First, Then Hash

The snippet below describes a **behavioral contract**, not real API calls in a specific language. It uses `withKdfPermit` to cap active hashes and guarantee permit release even on errors.

~~~text
function register(request, context):
    requireHttps(request)
    rejectOversizedBody(request)
    enforceRegistrationRateLimits(context)

    email = normalizeAccountIdentifier(request.email)
    validateEmailAndRegistrationPolicy(email)
    validatePasswordPolicy(request.password)
    ensureEligibilityWithoutLeakingAccountExistence(email)

    # Do not place plaintext passwords into durable queues.
    # The wait queue for a KDF permit must be short and bounded.
    withKdfPermit(timeout = configuredShortAdmissionTimeout):
        passwordBytes = encodePasswordWithDocumentedPolicy(request.password)
        encodedHash = passwordHasher.hash(
            passwordBytes,
            currentPolicy
        )
        # Library generates a fresh salt and encodes salt/cost into the hash.

    begin transaction
        createAccountInPendingOrActiveState(email)
        storePasswordHash(encodedHash)
        recordCredentialVersionAndTimestamps()
        enqueueEmailVerificationEventIfNeeded()
    commit transaction

    return registrationResponseAccordingToPrivacyPolicy()

function verifyPasswordAfterRegistration(account, submittedPassword):
    validateStoredHashFormatAndResourceBounds(account.passwordHash)
    valid = passwordHasher.verify(
        account.passwordHash,
        encodePasswordWithDocumentedPolicy(submittedPassword)
    )
    if not valid:
        return genericAuthenticationFailure()
    requireAccountStatusAndMFA(account)
    return issueSessionAfterAuthentication()
~~~

In real production code, do not keep passwords in variable scope longer than necessary, never log plaintext or hashes, and do not rely on "zeroing strings in memory" as an absolute guarantee in garbage-collected runtimes. When supporting multiple algorithms for legacy records, **new registrations must use the current algorithm/cost**, while verification chooses an allowed verifier based on the record.

### Transaction Ordering and Uniqueness Constraints

Suppose two requests register the same email concurrently. Both may pass the "email does not exist yet" check and both spend KDF work, yet only one transaction is accepted by the **database uniqueness constraint**. The application must handle the conflict without logging passwords, creating duplicate accounts, or returning detailed internal errors to the user. Pre-KDF filters only optimize load; the **database remains the final enforcer of consistency**.

If email verification is mandatory, two valid patterns exist: (a) create a *pending* account with a protected hash and require verification, or (b) verify channel ownership first before collecting and hashing the password. Pattern (b) can cut down hashes for unverified emails, provided verification codes are time-limited, unguessable, and cannot be abused as privilege-bypass proof. Choose based on UX, risk, and cost; **never store raw passwords waiting for email verification**.

## 9. Preserving Security Under Overload or Infrastructure Failures

Failures must be specified upfront so overload handling never breaks policy:

| Failure or condition | Safe behavior |
|---|---|
| No KDF permits left / queue limit exceeded | Throttle or temporarily reject; never create unhashed accounts or silently pick a weaker KDF |
| KDF library error or out of RAM | Return a controlled error, monitor service health, never store empty or plaintext credentials |
| Hash computed successfully but DB write fails | Do not confirm registration success; allow retry with a fresh hash and salt workflow |
| Account created then verification email fails | Use a retryable queue/outbox; do not leak passwords or corrupt committed credential state |
| Misconfigured cost parameters or library version change | Use approved configurations and compatibility tests; block anomalous values before admission |
| Deprecating legacy hashes | Plan rehashing after valid login or password reset; do not break existing verification unexpectedly |
| Pepper configured but KMS unreachable | Fail closed; never silently drop the pepper to write a weaker hash |

Do not dynamically adjust the work factor per request by lowering cost during traffic surges. Doing so can produce **weaker hashes right when an attacker is actively driving load**, leaving many accounts needing upgrades later. Operational parameter updates must be approved policy changes with monitoring and a rehash strategy.

Systems should also consider **prioritizing resources for legitimate logins** and critical recovery actions. An open registration endpoint must not be allowed to monopolize the password KDF pool to the point where all existing users cannot log in.

## 10. Hash Outputs Must Be Self-Describing for Long-Term Upgrades

Registration is when the initial hash is created; do not treat that choice as immutable. For example, if a user registers under Argon2id config A, and a year later hardware supports raising cost to B:

1. New registrations use B immediately once policy B is approved.
2. Existing users still verify using the algorithm, salt, and cost info from hash A.
3. After a successful login, if the library reports `needsRehash`, the system computes hash B from the **just-entered password** with a fresh salt and performs a conditional update.
4. Long-inactive users need a transition or password-reset policy; you cannot derive the original password from hash A to "bulk-convert" it to B.

A self-describing format like Argon2id's PHC string simplifies this. No plaintext storage, no hash decryption, and no re-hashing the old hash string as if it were the original password. If using a pepper, records also need a **pepper version** and dedicated key-management policy.

Every work factor increase must be benchmarked on **both creation and verification**: raising registration cost means logins for new accounts will pay the new cost too. Operational sizing must check combined load from registration, login, password change, and password reset.

## 11. Calculation and Design Review Exercises

### Scenario A — Does Raising the Work Factor Increase Registration Latency?

A team raises bcrypt `cost=11` to `cost=12`. Without major differences in infrastructure or measurement conditions, bcrypt's core work typically **roughly doubles**.

**Analysis:** Average KDF time may also roughly double, while total request duration also depends on queuing, DB, and CPU contention. The team must benchmark realistically and inspect legitimate traffic and total login cost once the policy takes effect. Do not equate this to "doubling security" in the sense of password-guessing probability; it increases the **cost per guess** in that specific model.

### Scenario B — 100 Requests/Second Steadily Reaching Argon2id

Suppose each hash takes 0.25 seconds and is configured for 64 MiB memory. If 100 hashes/second genuinely start in steady state:

\[
L=100\times0.25=25,
\]

\[
RAM_{\mathrm{KDF}}\approx25\times64=1600\text{ MiB}.
\]

**Analysis:** The 1,600 MiB figure excludes other resources. If the instance lacks CPU/RAM, processing slows down, enlarging concurrency and queues. Cap KDF permits, block abusive requests, and consider load distribution. Adding RAM alone does not solve unbounded traffic.

### Scenario C — Saving Compute by Hashing Passwords After Sending Email

An app accepts the password, saves plaintext into a `pending_registration` table, sends a verification email, and only hashes after the user clicks the link.

**Analysis:** This design **fails**, because plaintext passwords sit in the database, backups, and potentially logs. To verify email before KDF, verify email **before asking the user to enter a password**. Or hash immediately when creating the pending record, accepting the cost and applying anti-abuse measures.

### Scenario D — Lowering Cost Whenever CPU Exceeds 80%

An app automatically switches Argon2id from a strong configuration to a very light one whenever CPU exceeds a threshold.

**Analysis:** An attacker can deliberately drive up load and cause many new accounts to be stored with weak hashes. The right approach is capping KDF requests, throttling, and returning controlled overload errors. Hash policy must change through an approved process with an upgrade plan, not based on instantaneous CPU thresholds.

### Scenario E — Using Identical Parameters Across All Infrastructure

A team benchmarks Argon2id on a laptop and deploys the exact settings onto a container with a fractional CPU core and tight RAM.

**Analysis:** The benchmark does not reflect the real environment; under rising load, latency and memory failures can differ dramatically. Measure on production-equivalent specs under both valid and anomalous loads, and check impact on logins.

## 12. Acceptance Test Suite

| Test case | Expected outcome |
|---|---|
| Two registrations or hash creations with the same password | Fresh salt each time, hashes typically differ, both verify properly when checked |
| Correct and wrong password after registration | Correct verifies successfully; wrong is rejected without issuing a valid session |
| Common/breached, too-short, or non-compliant passwords | Rejected per policy before running unnecessary KDF work |
| Unicode inputs and large lengths | Byte limits and consistent encoding rules enforced; no silent truncation |
| Concurrent registrations with the same email | No duplicate accounts created; transaction conflicts handled safely |
| Rate-limited request or no KDF permit available | No out-of-budget hashing executed, no weak hashes or plaintext credentials created |
| Traffic ramping from low to high | Observed p50/p95/p99, peak CPU/RAM, queues, and errors stay within acceptable bounds |
| Concurrent registration and login traffic | Registration does not starve resources and stall login service |
| KDF library error or DB write failure | No half-created accounts; error responses and logs contain no passwords |
| Hash policy changes from A to B | New registrations use B; A records still verify and have a safe upgrade path |
| Unverified-email account, email delivery failure | Pending and resend policies work without storing plaintext passwords |
| Inspect logs, metrics, queues, backups, crash reports | No plaintext passwords or peppers found; hashes protected with access controls |

Do not write tests merely to assert a configured constant was declared. Verify **system behavior**: under rising load, hashes remain strong; on failure, passwords do not leak; on algorithm changes, the application still verifies and upgrades.

## 13. Pre-Production Checklist for Registration

- [ ] New registrations use a dedicated password KDF, with documented choice of Argon2id/bcrypt/scrypt/PBKDF2 and library version.
- [ ] Every hash has a unique salt generated by a CSPRNG; records store algorithm, salt, and parameters for future verification.
- [ ] Work factor parameters were benchmarked on near-production environments with recorded p50/p95/p99, CPU, and RAM.
- [ ] Capacity calculated in KDF ops/sec, concurrent tasks, and allocated memory, with burst headroom.
- [ ] Request limits, concurrent KDF caps, finite queues, and overload handling do not lower the work factor.
- [ ] Rules exist for duplicate/unverified emails, and tests verify no account-existence leakage via the API.
- [ ] Input/byte-length, Unicode, and password policy checks occur before KDF where possible, without silent truncation.
- [ ] No plaintext passwords stored in any registration state, email queue, log, backup, or telemetry.
- [ ] Account creation transactions enforce uniqueness, safe errors, and appropriate notification dispatch.
- [ ] Registration load cannot exhaust the login verification budget; metrics, alerts, and incident procedures are in place.
- [ ] Policy covers changing work factors, rehashing after valid verification, and supporting records with legacy algorithms/costs.

**Conclusion:** Password hashing cost for registration must be chosen so **every offline guessing attempt becomes expensive**, while the application still **controls the number of hashes triggered by unauthenticated users**. A sound design pairs a suitable password KDF, a fresh salt per hash, benchmarked parameters, explicit CPU/RAM budgets, admission control, and a mechanism to update hashes over time. Raising the work factor only works when the system retains enough capacity to handle registration and protect logins reliably.
