# Production Configuration Verification for Password Hashing Systems

## 1. Why Is Production Configuration Verification a Dedicated Security Step?

An application can **use the right algorithm in source code** and still be insecure or fragile in deployment: production work factors end up lower than test settings, new instances cannot read the pepper, a reverse proxy logs full passwords, or concurrent Argon2id requests allocate so much RAM that the service crashes.

**Production configuration verification** is the practice of cross-checking **approved security policy**, **actual runtime settings across every component**, and **measured behavior of the system preparing to serve**. The goal is not merely spotting a correctly named environment variable, but proving that password creation, hash storage, verification, rehashing, login, password change, recovery, and operations **do not contradict one another**.

The lesson **"Production configuration verification"** belongs to the **Application Implementation** chapter in the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module. The module covers storing and verifying passwords safely against offline guessing, distinguishing password hashing from general encryption, comparing Argon2id, bcrypt, scrypt, and PBKDF2, and practicing salting, cost tuning, hash upgrades, and login protection. In production, those principles must translate into **testable, observable release gates**.

### Learning Outcomes

After this lesson, you will be able to:

- List configurations to verify across **the application, runtime, database, secret manager, gateway, IdP, and deployment infrastructure**.
- Evaluate algorithms, salts, work factors, hash formats, and legacy-record verification compatibility.
- Estimate CPU/RAM budgets, cap concurrent KDF calls, and run benchmarks prior to finalizing parameters.
- Design **startup validation** so missing, malformed, or weakened configs fail before serving traffic.
- Verify TLS, request bodies, rate limits, MFA, recovery, rehashing, sessions, and logging.
- Run canary/rollback workflows without breaking verification once new hashes have been written.

## 2. Distinguishing Four Configuration Layers

| Layer | What it holds | Who approves? | Risk on drift |
| --- | --- | --- | --- |
| **Security policy** | Allowed algorithms, assurance levels, failure handling, and password rules. | Product owner with security team. | Each service picks an inconsistent standard. |
| **Application configuration** | KDF writer profile, verifier allowlist, limits, feature flags, and login policies. | Engineering + security reviewer. | Weak hashes created, fallbacks, or policy bypasses. |
| **Runtime/infrastructure** | RAM/CPU limits, worker counts, autoscaling, TLS, logging, secrets, and DB grants. | Platform/SRE/DevSecOps. | KDF exhausts RAM, secrets leak, node drift. |
| **Stored credential records** | Algorithm/version, salt, cost, digest, password version, history, and metadata. | Identity service + data store owner. | Misread formats, failed verifications, or broken rollbacks. |

**Never assume repository config files match live runtime settings.** A Helm value or environment variable in Git can differ from what is running on pods, VMs, regions, or older rollout nodes. Verification needs a way to inspect **safe runtime metadata** without dumping full environments, secrets, or password hashes onto health endpoints.

### Release Principle

A release passes only when three conditions hold simultaneously:

1. **Correct:** no weak password creation or verification paths violate policy, and login/change/reset flows behave as designed.
2. **Resilient under load:** KDF parameters and concurrency are measured against real CPU, RAM, latency, request rates, and container limits.
3. **Recoverable:** rollbacks, KMS/DB outages, format upgrades, and legacy accounts have tested handling paths.

## 3. Pre-Deployment Configuration Verification Matrix

| Area | Mandatory check | Expected evidence |
| --- | --- | --- |
| **KDF writer** | Approved algorithm, version, cost, salt length, and output length. | Config validation + record-creation test. |
| **KDF reader** | Verifier accepts stored valid profiles and **rejects unknown/malicious profiles**. | Format, legacy, and tampered-cost tests. |
| **Randomness** | CSPRNG salts generated independently for every hash creation. | Code review + test creating multiple records from one password. |
| **Password input** | No auto-trim/truncate/lowercase; consistent byte length and Unicode rules. | Tests across input edge cases, NUL, Unicode, legacy bcrypt. |
| **Operational secrets** | Pepper/HMAC keys from secret manager, narrow ACLs, explicit versions and rotation. | Startup/key-ID/permission checks without printing secrets. |
| **Resources** | RAM/CPU/concurrency/rate limits sized for real KDF workload. | Benchmarks and load tests under infrastructure limits. |
| **Login** | No full session before MFA; public errors never disclose accounts. | API integration and security tests. |
| **Change/reset password** | CSRF/reauthentication/recovery checks, new policy, CAS/transactions. | Concurrency and recovery tests. |
| **Breached passwords** | Blocklist/breached lookup returns clear statuses and has upstream-failure policy. | `MATCH`/`NO_MATCH`/`UNAVAILABLE` tests. |
| **Observability** | Logs/traces/APM exclude passwords, full hashes, cookies, tokens, OTPs. | Canary tests and telemetry pipeline review. |
| **Rollout** | Old/new releases understand all credential formats present post-deploy. | Compatibility matrix, canary, and rollback drills. |
| **Backups/incidents** | Keys, hash data, backups, restores, and outage operations tested. | Controlled restore drills and runbooks. |

This matrix is an adaptable **release gate**. When delegating login to an external IdP, define boundaries: the app may not store password hashes, yet **must verify IdP settings, trust boundaries, and session/token validation** per assigned responsibility.

## 4. Choosing Production KDF Algorithms and Profiles

Password hashing differs from **two-way encryption** and **fast digests**. In most password-verification flows, the server only needs to check whether the submitted password **matches** the stored hash; it never needs decryption to recover plaintext.

| Algorithm | Attributes to configure | Production considerations |
| --- | --- | --- |
| **Argon2id** | `m` (memory cost), `t` (time cost), `p` (parallelism), version, salt/tag length. | Peak RAM under concurrent verifications, CPU, compatible Argon2id/version profiles. |
| **scrypt** | `N`, `r`, `p`, salt, and output length. | Memory allocation, CPU cost, and appropriate library bounds on `N,r,p`. |
| **bcrypt** | Prefix/variant, cost, salt, and input encoding. | **72-byte input limit in many implementations**, legacy library behavior, prefix compatibility. |
| **PBKDF2-HMAC** | PRF (`SHA-256`, `SHA-512`...), iterations, salt, derived-key length. | CPU cost, compliance standards, and sufficient strength for new hashes. |

**No single cost fits every system.** An environment with a few memory-constrained workers differs from high-memory nodes. Parameters should follow organization-approved current guidance, **real benchmarks**, load capacity, and an upgrade roadmap.

### Illustrative Profile, Not a Mandatory Standard

Suppose an organization selects this current profile:

```text
scheme          = argon2id
argon2_version  = 19
memory_cost     = 65536 KiB   # 64 MiB per KDF call per configuration
time_cost       = 3
parallelism     = 1
salt_length     = 16 bytes
hash_length     = 32 bytes
```

This is an **input to capacity evaluation**, not a claim that every system must use these exact values. Argon2id can be tuned stronger or lighter per requirements. When configuring, carefully distinguish **KiB** from **bytes/MiB**, as unit mistakes can weaken profiles unexpectedly or exhaust RAM.

### Never Let Config Flexibility Become a Downgrade

Mistakes to block at startup or deployment:

- `PASSWORD_HASH_ALGORITHM=sha256` or `md5` accepted for new passwords.
- `ARGON2_MEMORY_COST=1024` accidentally copied from dev config to production.
- `ARGON2_TIME_COST=0` or invalid `p` values.
- Profile values accepted from a user-controllable header or request field.
- Automatic **fallback to a fast hash** when the new algorithm fails so signup stays up.
- Storing a static salt in config shared across all accounts.

**Config validation** must read live values, verify types and constraints, and **refuse to start** if policy is violated. Never silently substitute weak defaults for missing values "for convenience."

## 5. Illustrative Config: Separating Writer, Verifier, and Load Limits

The snippet below is a **hypothetical config example**, not a framework schema. Every figure must be approved and measured on your real system:

```yaml
environment: production

password_hash:
  writer_scheme: argon2id
  argon2_version: 19
  writer_profile:
    memory_cost_kib: 65536
    time_cost: 3
    parallelism: 1
    salt_length_bytes: 16
    tag_length_bytes: 32

  # Verifier reads existing formats; does not authorize writing new ones.
  legacy_verifier_profiles:
    - "argon2id-v19-previous-approved"
    - "bcrypt-existing-only"

limits:
  max_password_input_bytes: 1024
  max_simultaneous_kdf_jobs_per_instance: 4
  reserved_kdf_memory_mib: 320
  request_body_max_bytes: 16384

security:
  require_tls: true
  log_request_body_on_auth_routes: false
  require_reauthentication_for_password_change: true
  enable_breached_password_screening: true
  enforce_registered_mfa: true
```

**These values only illustrate how to verify relationships between settings**—do not copy them verbatim into production. `legacy_verifier_profiles` must map to **concrete profiles with metadata and sunset dates**, not a blanket flag permitting every bcrypt/Argon2id variant.

With `max_simultaneous_kdf_jobs_per_instance=4`, if each Argon2id call uses 64 MiB of primary working memory, four concurrent calls already approach **256 MiB**. Setting `320 MiB` as an **illustrative budget** does not prove adequacy once library, worker, runtime, GC, and spike overhead are added. Measure peak RSS and node/container limits directly.

## 6. Verifying Configuration in Code at Startup

Good rule: **each process validates config before accepting traffic**, rather than letting the first login request discover invalid KDF or secret settings.

This Python snippet illustrates startup validation for an **Argon2id writer**. It does not read the YAML above; values come from required environment variables to show how silent defaults are avoided. Thresholds are **example policy** for one hypothetical deployment, not universal NIST/OWASP rules.

```python
from dataclasses import dataclass
import os


@dataclass(frozen=True)
class PasswordHashConfig:
    scheme: str
    memory_cost_kib: int
    time_cost: int
    parallelism: int
    salt_length: int
    tag_length: int
    max_kdf_jobs: int
    reserved_kdf_memory_mib: int

    def validate_for_example_deployment(self) -> None:
        if self.scheme != "argon2id":
            raise ValueError("writer_scheme_not_approved")
        if self.memory_cost_kib != 65536:
            raise ValueError("unexpected_writer_memory_profile")
        if self.time_cost != 3 or self.parallelism != 1:
            raise ValueError("unexpected_writer_cpu_profile")
        if self.salt_length != 16 or self.tag_length != 32:
            raise ValueError("unexpected_record_lengths")
        if not 1 <= self.max_kdf_jobs <= 16:
            raise ValueError("invalid_kdf_parallelism_limit")
        if self.reserved_kdf_memory_mib <= 0:
            raise ValueError("invalid_kdf_memory_budget")
        estimate_kib = self.max_kdf_jobs * self.memory_cost_kib
        budget_kib = self.reserved_kdf_memory_mib * 1024
        if estimate_kib >= budget_kib:
            raise ValueError("kdf_budget_has_no_headroom")


def required_int(name: str) -> int:
    # Missing/malformed => startup failure, no fallback default.
    value = os.environ[name]
    if not value.isascii() or not value.isdecimal():
        raise ValueError(f"invalid_configuration_field:{name}")
    return int(value)


def load_password_hash_config() -> PasswordHashConfig:
    cfg = PasswordHashConfig(
        scheme=os.environ["PASSWORD_HASH_WRITER_SCHEME"],
        memory_cost_kib=required_int("ARGON2_MEMORY_COST_KIB"),
        time_cost=required_int("ARGON2_TIME_COST"),
        parallelism=required_int("ARGON2_PARALLELISM"),
        salt_length=required_int("ARGON2_SALT_LENGTH"),
        tag_length=required_int("ARGON2_TAG_LENGTH"),
        max_kdf_jobs=required_int("MAX_KDF_JOBS_PER_INSTANCE"),
        reserved_kdf_memory_mib=required_int("RESERVED_KDF_MEMORY_MIB"),
    )
    cfg.validate_for_example_deployment()
    return cfg
```

### What Cannot Be Inferred from Config Validation Code Alone

- The function checks only **8 hypothetical fields**; it does not know how much RAM the real container has, whether workers share a distributed semaphore, or whether the Argon2id library itself is configured accurately.
- `max_jobs × memory_cost` only **estimates primary working memory**; it does not guarantee RSS stays under limits.
- In production, **instantiate the KDF object directly from validated `cfg`**, avoiding any hidden endpoint defaults.
- Verify library versions/packages, PRNG health, and algorithm support at startup, while never logging full environments or secrets.
- The `65536/3/1/16/32` thresholds assume an **approved example profile**. Other organizations must substitute their own tested policy.
- Verify **live values on every running instance**; pre-deploy pipeline checks alone cannot catch post-deploy config drift.

Unit tests on the validator verify missing vars → failure, bad scheme → failure, insufficient headroom → failure. Yet validator tests **never substitute for load tests** of the real KDF.

## 7. Resource Limits: Balancing Offline Security and Availability

Password KDFs are **intentionally resource-intensive**. When hash databases are stolen, this cost slows offline guessing. Yet the same cost applies whenever users log in, change passwords, or register.

### 7.1. Memory Budgeting

With Argon2id `memory_cost=65536 KiB` and up to **8** concurrent KDF jobs:

\[
8\times 64\ \mathrm{MiB}=512\ \mathrm{MiB}.
\]

This is strictly the **profile's working memory**, before application heap, caches, thread stacks, TLS, native overhead, memory fragmentation, OS, and other workloads. Running 8 concurrent calls inside a 512 MiB container practically invites an **OOM kill**.

When multiple endpoints invoke the KDF, the limiter must govern **total instance-wide KDF jobs**, not just `/login`. Other KDF-invoking paths include:

- Valid or failed logins.
- Registration, password change, and password reset.
- Password history checks, which may verify **multiple past hashes**.
- Rehash-on-login or algorithm migration.
- Multiple legacy verifiers during transitions (when permitted by policy).

### 7.2. Benchmarking in the Right Environment

A practical measurement process:

1. Pick candidate KDF profiles that passed security review.
2. Measure verification and new hashing on **real machine/container classes**, under real CPU quotas and RAM caps.
3. Measure p50/p95/p99 latency, peak RSS, CPU, and throughput under concurrent requests.
4. Load-test **wrong passwords, right passwords, legacy records**, and password change/reset paths.
5. Observe effects on DB pools, queues, GC, and autoscaling as KDF volume climbs.
6. Set **concurrent KDF limits**, bounded-timeout queues, rate limits, and approved load shedding.
7. Re-verify whenever changing instance types, libraries, runtimes, profiles, or traffic mix.

Never pick work factors from **unloaded single-verify timings** on a developer laptop. And never reflexively cut costs when things slow down without analyzing rate limits, autoscaling, and architecture.

### 7.3. Never Trust Stored DB Costs Unboundedly

A hash record carries KDF parameters from creation time. Verifiers must use **stored** parameters for accuracy, yet never pass unbounded values into the algorithm. Before verifying:

- Check format, version, salt/tag lengths, and KDF parameters.
- Accept only **current or approved legacy profiles**.
- Reject corrupted records or out-of-policy costs (too high or too low).
- Never fall back to easier algorithms or "skip verify" on library errors.
- Emit internal alerts to monitoring; return generic responses to clients.

## 8. Verifying Password Hash Records and Upgrade Paths

Example Argon2id record in PHC format:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt_b64>$<hash_b64>
```

`<...>` segments are **placeholders**, not valid salts/hashes. The PHC string holds **information needed to verify**: algorithm, version, cost, salt, and digest. Never strip salts and drop version/cost, and never edit `m,t,p` in place on old records and call that an "upgrade."

### Three Checks on Real Data

**Check 1 — Writer creates current records.** Create two records from one synthetic password in a test environment:

- Independent random salts, so PHC strings must differ.
- Both verify against the sample password.
- Format, version, cost, and lengths match the writer profile.

**Check 2 — Reader handles historical profiles.** Using approved legacy test fixtures, verify with the **record's own** algorithm/PRF/cost/salt, never the current writer's defaults.

**Check 3 — Upgrades lose no data.** When rehashing is needed, derive the new hash only from the **freshly verified plaintext password**, with a fresh salt. Use `password_version` or CAS so concurrent password changes are never overwritten.

```mermaid
flowchart TD
    A["Credential record with stored scheme/version"] --> B["Validate format + cost allowlist"]
    B --> C{"Record valid and allowed?"}
    C -- "No" --> X["Fail closed; handle legacy/recovery"]
    C -- "Yes" --> D["Verify password with exact KDF profile"]
    D --> E{"Match?"}
    E -- "No" --> F["Generic auth failure, rate limit"]
    E -- "Yes" --> G["Complete MFA/account policies"]
    G --> H{"Record needs rehash?"}
    H -- "No" --> I["Issue session per policy"]
    H -- "Yes" --> J["Hash verified plaintext with fresh salt/profile"]
    J --> K["CAS on password_version and old hash"]
    K --> L["On conflict: do not overwrite"]
    K --> I
```

### Protecting Multi-Instance Migrations

Never deploy a new writer producing Argon2id while **a group of production readers still only understands bcrypt** and can receive traffic for the same accounts. Standard rollout sequence:

1. Release **new readers supporting both old and new formats**, still writing old formats during the compatibility window.
2. Confirm every instance runs the new reader and no legacy consumers still read credentials.
3. Enable the **new writer profile** via controlled canary/feature flags.
4. Monitor hash creation, verification errors, migrations, latency, and session compatibility.
5. Retire legacy readers once no supported records remain or safe reset paths exist.

**Code-only rollbacks are insufficient**: once a new writer creates records that older code cannot read, rolling back binaries can **lock users out of their accounts**. Rollback builds must retain readers compatible with written records, or rely on pre-tested emergency compatibility releases.

## 9. Salt, Pepper, and Secret Managers in Production

### Salt

Salts must be generated freshly via CSPRNG **for every new password hash** (including changes and rehashes). Salts are typically **non-secret** and stored with the record. Never put a single shared `PASSWORD_SALT` variable across the whole system.

### Pepper

If the application uses a pepper or HMAC key to add protection to verifiers, it is a **service secret** and must not sit alongside the password hash database. Verify:

- Key source: secret manager/KMS/HSM or approved secret store.
- Key-read permissions scoped by **service account** and environment; CI pipelines must not print keys.
- Version/`key_id` for rotation if multiple keys overlap during transitions.
- Behavior when the secret manager fails or keys are missing: **fail closed**, never disabling pepper to verify weakly.
- Rotation/revocation playbooks, since **new verifiers cannot be recomputed from old hashes** without original passwords unless a specialized evaluated scheme supports it.
- Key TTL/caching in RAM, process privileges, and crash-dump protection.

**Not every application needs a pepper.** If used, it must meaningfully improve the threat model without creating catastrophic unrecoverable-key risks. Never "enable pepper" via unreviewed string concatenation lacking explicit formatting/versioning and migration rules.

### Controlling Secrets Elsewhere

- Per-record salts may be public; passwords, peppers, recovery codes, OTP seeds, and session tokens are **never public**.
- Never print secrets in startup logs, CLI arguments, crash reports, support tickets, or container metadata.
- Protect dev/staging: **never copy production peppers/keys** into test environments.
- Database backups and secret manager backups require separate lifecycles and ACLs; run isolated restore drills.

## 10. Input Policies and Endpoints Under Verification

Applications have multiple password creation paths: registration, password change, email reset, admin-created accounts, and migrations. **All writer paths** must enforce current policy unless an approved exception applies.

| Endpoint / flow | Pre-KDF checks | Post-KDF / commit checks |
| --- | --- | --- |
| **Registration** | Policy length/structure, input size, breach/common-password checks, rate limits. | CSPRNG salt, KDF profile, unique account constraint, no password logging. |
| **Login** | TLS, body limit, lookup/rate limits, hash-profile allowlist, anti-enumeration. | Verification, pending MFA if required, session at right assurance level. |
| **Password change** | Reauthentication/step-up, CSRF if cookie-auth, history and breach checks. | New hash, transaction/CAS, session handling, and notifications. |
| **Forgot/reset password** | High-entropy recovery token, scope, TTL, single-use, attempt limits. | New policy-compliant hash, atomic token consumption, session revocation as needed. |
| **Temporary password** | Admin/workflow auth, CSPRNG, restricted scope. | Never send plaintext over insecure channels; enforce forced change. |
| **Rehash/upgrade** | Valid record, freshly verified password, appropriate authorization state. | Fresh salt/profile and CAS; never overwrite concurrent password changes. |

### Input Normalization Must Not Break Compatibility

Never `trim()`, lowercase, strip characters, or truncate passwords before verification unless creation applied identical rules. For Unicode, define exact byte-conversion rules and keep them consistent. For legacy bcrypt, respect the **byte input limit** of the library version.

A byte limit defending against giant requests **must not silently truncate passwords**. Reject oversized inputs cleanly per policy instead of silently hashing prefixes.

### Breached-Password Screening

During registration/change/reset, candidates may be screened against common or breached password lists. When using SHA-1 prefix range APIs, never transmit plaintext passwords or full account-linked SHA-1 digests externally. When lookup sources fail:

- `MATCH`: found in source → reject candidate.
- `NO_MATCH`: lookup succeeded cleanly with no match → proceed with remaining checks.
- `UNAVAILABLE`: timeout/429/parse error/stale source → **never** treat as `NO_MATCH`; apply an approved fallback or temporary rejection policy.

## 11. Production Login Protection: MFA, Throttling, and Sessions

**Strong password hashing does not replace online guessing defenses.** Rate limiters must operate **before** queuing requests into expensive KDFs, enforcing limits by account, source, and global concurrency.

### End-to-End Checks

1. **TLS:** clients submit passwords over HTTPS; TLS termination at gateways must be configured cleanly without body logging.
2. **No account enumeration:** public responses disclose neither email/username existence nor hash schemes.
3. **No KDF bypass:** database errors, hash parser faults, missing peppers, or timeouts never count as successful logins.
4. **No premature full sessions:** valid password requiring MFA → minimal-privilege pending-MFA state.
5. **MFA verifiers:** OTP/cryptographic assertions verify server-side; short TOTPs enforce rate limits and anti-replay; WebAuthn checks origin/challenge/RP ID/signature per spec.
6. **Sessions:** rotate identifiers when stepping from pre-auth to authenticated; apply `Secure`/`HttpOnly`/`SameSite` cookies, CSRF, timeouts, and risk-based revocation.
7. **Reauthentication/step-up:** changing passwords, emails, recovery factors, or removing MFA requires stronger verification than ordinary page views.

### Account Lockouts Must Not Become DoS Tools

Submitting a victim's username with wrong passwords **must not permanently lock them out**. Combine throttling, progressive delays, alerts, and risk-based verification steps. If temporary lockouts are used, manage distributed state and safe unlock/recovery, never letting DB/KDF failures increment "wrong password" counters.

### Anti-Enumeration and KDF Cost

Returning the same text for "account not found" and "wrong password" **does not guarantee equal timing**. Dummy verification can narrow timing differences in some designs, yet **every dummy KDF consumes CPU/RAM** and can be abused for DoS. Measure latency and budgets alongside rate limits; never claim whole-endpoint constant time based solely on generic text.

## 12. Logging, Tracing, and Monitoring Configuration

**Never collect secrets to prove the system works.** Valid logs in password hashing describe **events**, never authentication secrets.

| Event / metric | Keep | Never include |
| --- | --- | --- |
| `password_hash_created` | Scheme/profile, duration, outcome, safe request ID. | Plaintext, full PHC/MCF hash record, user-linked salt. |
| `password_verify_result` | `MATCH`/`MISMATCH`/`ERROR` category, latency, KDF profile. | Password input, pepper, raw DB row. |
| `kdf_inflight` / `kdf_peak_rss` | Active job count, RAM/CPU, queue delay. | Password, payload, hash digest. |
| `password_rehash_completed` | Old-to-new profile, CAS result, aggregate counts. | Old/new full hash records and plaintext. |
| `mfa_challenge_result` | Factor type, status, aggregate limiter counters. | OTPs, seeds, recovery codes, cookies. |
| `auth_error` | Infra code, service version, trace ID. | Request bodies, `Authorization` headers, secret-manager responses. |
| `production_config_profile` | Profile ID/hash of **non-secret config** and deploy version. | Full environment variable dumps or key files. |

External leak vectors outside application code to audit:

- Reverse proxies, load balancers, API gateways, or WAFs logging request/response bodies.
- Frameworks auto-logging DTOs, validation errors, or exception `repr`s.
- APM/error trackers capturing local variables, headers, breadcrumbs, or session replays.
- HTTP clients logging full URLs containing reset tokens.
- Job queues, dead-letter queues, caches, and event messages carrying plaintext passwords.
- CI/CD pipelines printing environment variables during debugging or shell tracing.

**Canary testing:** send clearly marked synthetic canary passwords/tokens in an isolated test environment across normal and error flows, then audit authorized log/trace sinks. Never search production logs for real user passwords as a "QA check."

## 13. Environment-Specific Configuration and Preventing Drift

### How Dev, Staging, and Production Differ

Dev environments may use lighter KDF profiles for rapid tests and synthetic data; those settings **must never reach production**. Staging should include a **production-like** environment specifically to benchmark real profiles before release.

| Environment | Purpose | Constraints |
| --- | --- | --- |
| **Unit test/dev** | Fast, repeatable logic tests. | May use test fixtures/params but kept strictly separate, never production defaults. |
| **Staging/performance** | Load, cost, memory, migration, KMS/DB failover testing. | Production-like KDF profile and resources; synthetic/approved data only. |
| **Production** | Real credential handling. | Approved profiles only, environment-scoped secrets, safe logging, monitoring, and rollback. |

Never let flags like `DISABLE_MFA=true`, `SKIP_PASSWORD_VERIFY=true`, or `USE_FAST_HASH_FOR_TESTS=true` affect production via misconfiguration. Dangerous test flags should **not exist on production paths**, or must be blocked by startup validation and deployment gates.

### Change Control

- Configs are reviewed and versioned; altering KDF policies, secret sources, password constraints, or MFA is a security change requiring approval.
- Restrict who can edit production secrets/policies via least privilege and auditing.
- Never commit `.env` files containing real peppers into repositories or attach them to tickets.
- Pin/verify KDF library, runtime, and image versions; monitor advisories and library behavior changes.
- Separate permissions for **reading secrets**, **deploying code**, **changing policies**, and **accessing credential DBs** where architecture allows.
- Running configs should expose a non-secret version identifier to detect drift across regions/nodes.

## 14. Canaries, Rollback, and Configuration Incident Response

A safe release strategy verifies **behavior before expanding**:

```mermaid
flowchart TD
    A["Policy + config review"] --> B["Startup validation + unit tests"]
    B --> C["Prod-like integration and load tests"]
    C --> D{"Passed functional/security/load?"}
    D -- "No" --> X["Block release, fix config"]
    D -- "Yes" --> E["Small canary deploy"]
    E --> F["Measure KDF latency/RSS, auth failures, rehash, MFA"]
    F --> G{"Canary healthy?"}
    G -- "No" --> H["Credential-format-aware rollback"]
    G -- "Yes" --> I["Gradual rollout expansion"]
    I --> J["Monitor drift, errors, and migration status"]
```

### Rollback Preconditions to Verify Beforehand

1. **Reader compatibility:** can the rollback build verify newly written hashes?
2. **Credential state:** do migrations/rehashes/password changes use versioning/CAS to avoid overwriting newer data?
3. **Secret versions:** must both old and new peppers/keys remain available during the transition window?
4. **Storage format:** are schema changes backward-compatible; could rollback lose salt/cost metadata?
5. **Rate limits/sessions:** do existing distributed states remain valid and safely processed?
6. **Breach/MFA sources:** does fallback accidentally skip checks?

**Never blindly roll back** from a release writing new Argon2id hashes to an older release supporting only bcrypt and assume "recovery succeeded." Roll back **traffic or the writer feature flag** while keeping the newer compatible reader active for existing hashes.

### Runbook for Production KDF Errors

| Symptom | Hypothesis to verify | Priority response |
| --- | --- | --- |
| **OOM kills rising** | Memory cost × concurrency exceeds available RAM. | Reduce in-flight KDFs per approved procedure, adjust capacity; do not hastily weaken cost/scheme. |
| **Post-deploy login failures** | Reader rejects new/legacy records, missing pepper key, or parser change. | Halt rollout, keep metadata logs, check compatible verifier and KMS; never fall back to skipping verify. |
| **Sharp p99 latency spike** | KDF queue, CPU throttling, DB pool, password history, or new cost. | Safe benchmarking/tracing, add capacity or cap concurrency cleanly. |
| **Rehash conflicts** | Concurrent password changes, resets, multiple logins. | Enforce CAS, never overwrite, re-check state after conflict. |
| **Secret manager unavailable** | KMS outage, missing permissions, wrong key version. | Fail closed and resolve outage; never use dummy keys or disable pepper. |
| **Passwords appearing in logs** | Middleware, body capture, APM, or traces capturing secrets. | Stop collection immediately, restrict access, assess exposure, and rotate/revoke per incident process. |

## 15. Production Readiness Test Matrix

| Scenario | Expected outcome |
| --- | --- |
| Current writer hashes same password twice | Two distinct salts/records, both verify cleanly. |
| Writer scheme config altered to `sha256` | Startup/deploy blocked; no fast password hashes created. |
| `ARGON2_MEMORY_COST_KIB` missing/malformed | Startup validation fails, no weak default substituted. |
| PHC record tampered with extreme `m` | Rejected by validator/allowlist before KDF, no OOM. |
| Permitted legacy bcrypt/PBKDF2 record | Verified with right algorithm, salt, cost; still enforces rate limits/MFA. |
| Record missing salt or unknown scheme | Fails closed with internal error; login denied. |
| Password with Unicode, spaces, policy-valid NUL | Consistent encoding, no silent truncation/trimming. |
| Password exceeding byte limit | Controlled rejection, no truncation or heavy KDF load. |
| Concurrent wrong logins and password changes | KDF concurrency budget and rate limits hold RAM/CPU within bounds. |
| Correct password but missing MFA | No full session; pending challenge has TTL and rate limit. |
| Two requests submit same recovery token | At most one consumes successfully; atomic transaction. |
| Concurrent password change and rehash | CAS prevents overwriting new password. |
| New password on breached blocklist | Rejected per policy, no new hash saved. |
| Breach lookup returns timeout/429 | `UNAVAILABLE`, never treated as `NO_MATCH`. |
| DB/KMS error during verification | No password/pepper bypass; safe response and metrics emitted. |
| Canary creates new hash, then rollback needed | Rollback release reader still verifies new record. |
| Synthetic canary password hits logs/APM/proxy | No secret captured on success, failure, or exception. |
| Restoring hash record backups | Verifiers and salt/cost metadata still function in isolated test. |
| Two instances drift outside policy | Caught via non-secret profile/version metadata and drift alert. |
| Deployment disables MFA or enables fast test hash | Blocked by config policy and release gate. |

### Illustrative Python Configuration Tests

```python
from dataclasses import replace
import pytest


def example_config() -> PasswordHashConfig:
    return PasswordHashConfig(
        scheme="argon2id",
        memory_cost_kib=65536,
        time_cost=3,
        parallelism=1,
        salt_length=16,
        tag_length=32,
        max_kdf_jobs=4,
        reserved_kdf_memory_mib=320,
    )


def test_writer_policy_accepts_approved_profile():
    example_config().validate_for_example_deployment()


def test_writer_policy_rejects_fast_hash():
    with pytest.raises(ValueError):
        replace(example_config(), scheme="sha256").validate_for_example_deployment()


def test_writer_policy_rejects_no_memory_headroom():
    with pytest.raises(ValueError):
        replace(
            example_config(), max_kdf_jobs=5,
            reserved_kdf_memory_mib=320
        ).validate_for_example_deployment()
```

This sample references `PasswordHashConfig` from earlier and uses `pytest`; it is not a complete production test suite. The most critical tests still verify **real KDFs under real runtime configs**, endpoints, distributed state, rate limiters, and rollback compatibility.

## 16. Common Production Configuration Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Copying `fast_hash_for_tests` from dev. | New passwords get weak cost or fast hashing. | Production validation blocks unapproved schemes/flags. |
| Picking Argon2id `m,t,p` without measuring concurrent RAM. | OOMs, latency spikes, and DoS risk. | Benchmarks, concurrency budgets, load shedding, scaling. |
| Using one configured salt across all accounts. | Identical passwords share hashes, easing multi-account guessing. | Unique CSPRNG salt per new record. |
| Storing `SHA256(password)` because MFA is enabled. | Fast offline cracking if DB leaks. | Proper password KDF and salts; MFA is an additional layer. |
| Passing DB record costs straight to KDF unchecked. | Corrupted/malicious records exhaust resources. | Schema/version/profile allowlists before KDF. |
| Enabling a new writer profile unreadable by old readers. | Rollbacks or mixed traffic break logins. | Reader-first rollouts and compatibility tests. |
| Post-login rehash updating without version checks. | Overwrites concurrent password changes/resets. | CAS/transactions and conflict handling. |
| Disabling pepper during KMS errors. | Verification silently downgrades, masking security risk. | Fail closed and follow KMS outage runbook. |
| Error messages revealing accounts or hash schemes. | Account enumeration and internal exposure. | Generic responses; details belong only in safe logs. |
| Skipping KDF rate limits because MFA is enabled. | Wrong-password floods still exhaust CPU/RAM. | Pre-KDF rate limits plus separate MFA limiters. |
| Health endpoints dumping all env vars to inspect config. | Exposes peppers/keys/tokens into monitoring. | Expose only non-secret policy version and status. |
| Reverse proxies/APM logging plaintext passwords despite clean app logs. | Secrets leak in external log stores. | Audit every TLS termination, body capture, and telemetry point. |
| Enabling `DISABLE_MFA` temporarily to save a release. | Drops protection mid-incident and can linger indefinitely. | Use proper recovery and rollbacks with formal risk sign-off. |
| Treating `git diff` config as live runtime state. | Pod/region drift goes unnoticed. | Non-secret runtime metadata, policy checks, and drift alerts. |
| Backing up hash DBs without testing key versions/restores. | Passwords unverifiable after disaster recovery. | Restore drills and pepper/secret version management. |

## 17. Practical Scenarios

**Scenario A — Right Argon2id algorithm, wrong unit.** A developer intends 64 MiB, but the library expects KiB; the configured value is `64`.

*Analysis:* the parameter no longer reflects the chosen security profile. Use explicit `memory_cost_kib` naming, strict profile validation, and PHC generation tests before deployment.

**Scenario B — Concurrent KDFs OOM the container.** Profile uses 64 MiB, and one worker runs 16 concurrent verifications inside a memory-constrained container.

*Analysis:* primary KDF memory alone nears **1 GiB**, before overhead. Bound in-flight KDFs, benchmark, and scale capacity; never immediately drop algorithms/costs before evaluating alternatives.

**Scenario C — New writer, old reader.** One instance begins writing Argon2id PHC strings while another instance runs the prior release supporting only bcrypt.

*Analysis:* users can log in on new instances and fail on old ones. Enforce reader-first rollouts, test mixed-version clusters, and verify rollback compatibility.

**Scenario D — Secret manager unreachable.** Service uses pepper, yet on KMS timeout the code verifies without pepper to "preserve uptime."

*Analysis:* that is a downgrade bug. Fail closed, return appropriate errors, alert operations, and restore KMS; never strip pepper automatically.

**Scenario E — Password right, MFA bypassed.** The API creates a full session at the password step while the frontend merely opens an OTP modal.

*Analysis:* MFA is only UI theater. The backend must hold a minimal-privilege pending state and issue full sessions only after verifying the MFA proof.

**Scenario F — Password change races with rehash.** One login request upgrades an old hash while another request completes a password reset.

*Analysis:* without a version condition on `UPDATE`, rehashing can overwrite the user's new password. Use CAS/hash versioning and never retry blindly on conflict.

**Scenario G — Logger records request body on 500 errors.** Password change includes `old_password` and `new_password`; APM captures the payload on KDF timeout.

*Analysis:* despite Argon2id, the app is leaking plaintext. Disable body capture, scrub before telemetry, run canary fault tests, and remediate captured logs per incident procedure.

**Scenario H — Operations rolls back binaries without rolling back credential formats.** After canary, some accounts have Argon2id records; the older binary lacks that verifier.

*Analysis:* rollback locks those accounts out. Keep compatible readers, establish writer rollback rules, rehearse rollbacks, and never rewrite prefixes/algorithms on stored hashes.

**Scenario I — Production configs diverge across two regions.** Region A uses `m=65536,t=3`, while Region B uses `m=8192,t=1` to lower latency.

*Analysis:* new accounts get inconsistent protection and Region B violates policy. Use reviewed central configuration, startup validation, **non-secret** writer profile metrics, drift alerts, and safe remediation.

## 18. Release Sign-Off Checklist

- [ ] **Approved security policy** exists with clear configuration change ownership.
- [ ] Production writers use only approved KDFs/versions; no MD5/SHA-1/SHA-256 password-storage fallbacks exist.
- [ ] Argon2id/scrypt/bcrypt/PBKDF2 configured with benchmarked profiles; cost units and compatibility verified.
- [ ] Salts generated independently per new hash via CSPRNG; PHC/MCF or schema preserves algorithm, version, params, salt, and digest.
- [ ] Verifier enforces allowlists for current/legacy records; checks size/cost before KDF; abnormal inputs fail closed.
- [ ] Tested Unicode, whitespace, length bounds, and bcrypt byte limits; no silent trimming or truncation.
- [ ] KDF concurrency, CPU, RAM, and rate limits load-tested on production-like containers and nodes.
- [ ] Peppers/keys (if used) managed via KMS/secret manager with ACLs and key versioning; key-read failures never bypass.
- [ ] Registration, change, reset, and all credential writers enforce new-password policies and appropriate breach screening.
- [ ] Login prevents account enumeration, enforces throttling, and issues no full session before required MFA.
- [ ] Recovery tokens, reset tokens, and backup codes have proper entropy, scope, TTL/single-use, and rate limits.
- [ ] Password changes, rehashes, and history updates use CAS/transactions and passed race-condition tests.
- [ ] TLS, cookies, CSRF, session rotation/revocation, and step-up tested end-to-end.
- [ ] Logs, APM, gateways, and CI capture no passwords, full hashes, peppers, OTPs, recovery codes, session tokens, or full reset URLs.
- [ ] Runtime validation blocks missing/invalid/weak configs; production disables all test bypass flags.
- [ ] **Secret-free** configuration metadata tracks drift and active profiles across instances and regions.
- [ ] Format upgrades roll out reader-first, use monitored canaries, and passed rollback testing with newly written hashes.
- [ ] Backup, restore, key rotation, KMS outage, DB outage, and leak-response drills completed.
- [ ] Release report records **pass/fail** status, residual risks, owners, and post-release follow-ups.

## 19. Key Takeaways

**Production configuration verification does not stop at seeing "Argon2id enabled."** Verify live profiles, salts, legacy verifiers, CPU/RAM budgets, atomic updates, MFA/recovery defenses, secrets, logs, multi-instance state, and rollback safety. A single weak setting can undermine well-written code.

The central rule is **never silently trade security for availability**: when the KDF, KMS, hash data, or breach service fails, the system must transition to explicit states and policies—never waiving passwords, lowering costs, or disabling MFA. Only verifiable, load-tested, and recoverable deployments turn strong password hashing into **real-world operational security**.

### References

- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — choosing Argon2id/bcrypt/scrypt/PBKDF2, salts, work factors, peppers, and migration.
- OWASP, [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — login throttling, reauthentication, error messages, and login flow protection.
- OWASP, [Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html) — MFA completion, enrollment, and recovery.
- OWASP, [Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html) — reset tokens, rate limits, and protecting recovery flows.
- OWASP, [Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html) — managing secrets/keys and lifecycles.
- OWASP, [Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — keeping sensitive data out of logs.
- NIST, [SP 800-63B: Digital Identity Guidelines](https://pages.nist.gov/800-63-4/sp800-63b.html) — authenticator secret policies and assurance levels.
- RFC 9106, [Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — Argon2 algorithm, parameters, and structure.
- [argon2-cffi documentation](https://argon2-cffi.readthedocs.io/) — hash/verify operations and checking rehash needs.
