# Password policy governance: governing password policy from design to operations

## 1. What is password policy governance?

**Password policy governance** is the system of decision-making, responsibility assignment, approval, deployment, monitoring, and continuous improvement of **password-related rules** across the entire account lifecycle. It answers many more questions than a form prompt asking "What is the minimum number of characters a password must have?".

A governance program must define:

- **Scope of application**: account classes, applications, services, APIs, users, and environments.
- **Security objectives**: reducing guessable passwords, limiting reuse of exposed secrets, defending against offline guessing, and protecting online sign-in.
- **Technical rules**: new-password standards, denylist, Argon2id/bcrypt/scrypt/PBKDF2, salt, work factor, storage format, and hash upgrades.
- **Owners and approvers**: who decides, who implements, who tests, who monitors risk, and who has authority to approve exceptions.
- **Enforcement points**: registration, password change/reset, sign-in, session management, account recovery, and incident response.
- **Control evidence**: deployed configuration, test results, KDF benchmarks, security event logs, legacy record percentage, and exception reports.
- **Change lifecycle**: risk assessment, testing, staged release, safe rollback, and deprecation of obsolete mechanisms.

In the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module, the learning scope covers storing and verifying passwords safely against offline guessing, distinguishing password hashing from general-purpose encryption; comparing Argon2id, bcrypt, scrypt, and PBKDF2; using salts, tuning cost, upgrading hashes, and protecting sign-in flows. **Governance** ensures those principles become **enforceable, measurable, and consistently maintained** processes, rather than stopping at a code snippet or a checklist.

> **Core principle:** A sound policy must have **an owner, a scope, a version, server-side enforcement, verification evidence, and a change process**. A document stating "strong passwords" is not enough if another endpoint still stores `SHA256(password)`, allows bypassing the denylist, or accepts expired reset tokens.

## 2. Distinguishing policy, standard, procedure, and control

These terms are often used interchangeably, making auditing and ownership assignment difficult:

| Layer | Question answered | Example |
| --- | --- | --- |
| **Policy** | What does the organization **require** and why? | New passwords must not belong to common/breached password sets; never store plaintext |
| **Standard – internal technical standard** | Which specific choices are **accepted**? | Prefer Argon2id; standardized verifier format, parameter bounds; legacy algorithms permitted for verification |
| **Procedure** | Who does what, and in what order? | Process for approving cost changes, benchmarking, rollout, monitoring, and rollback |
| **Control** | How does the system **prevent or detect** violations? | API rejects passwords on the denylist and automated tests verify it |
| **Evidence** | How do we prove a control **actually works**? | Pipeline results, running policy revision statistics, audit records, error reports |
| **Exception** | Which cases are non-compliant, and who owns the risk until when? | A legacy application still on bcrypt has a migration deadline and compensating controls |

**Illustrative distinction:**

~~~text
Policy:
  "New passwords must be checked against an approved denylist."

Technical standard:
  "Use a versioned denylist source and a vetted lookup mechanism."

Procedure:
  "Update the source periodically, run tests, approve, deploy, and monitor."

Enforcement control:
  "Registration/change/reset paths reject passwords identified as blocked."

Evidence:
  "PASS test results, policy revision, source update timestamp, and error metrics."
~~~

A standard may specify fixed technical parameters, but **example values from a lesson must not be assumed to be mandatory rules**. Actual thresholds must be grounded in current guidance, system capacity, test data, and approval decisions.

## 3. Threat modeling must drive policy

Password rules should not be chosen simply because "everywhere else uses them" or because an existing UI template already has them.

| Threat | What can happen? | Policy controls needed |
| --- | --- | --- |
| **Hash database exposure** | Attacker performs offline guessing | Purpose-built password KDF, unique salt, benchmarked cost, ban fast hashing for password storage |
| **Credential stuffing** | Email/password pairs leaked elsewhere are tried against the app | Denylist, multi-dimensional rate limiting, MFA/passkeys, and monitoring |
| **Online guessing** | Repeated password attempts via API | Rate limiting before KDF, per-account/per-source quotas, responses that do not leak account state |
| **Account enumeration** | Response/timing/429 leaks account existence | Uniform error contract, timing and rate-limit behavior testing |
| **Session hijacking** | Attacker keeps using cookies/refresh tokens after a password change | Revoke sessions/tokens, auth version, re-verify authorization |
| **Reset token exposure** | Holder of the token can set a new password | CSPRNG token, TTL, single-use, purpose binding, and transactions |
| **Admin/high-privilege accounts** | Compromise causes severe impact | Enhanced controls, step-up authentication, and phishing-resistant MFA where appropriate |
| **Misconfiguration/drift** | One node still uses low cost or skips rules | Configuration governance, drift checks, rollout, and evidence |
| **KDF overload** | Bots force many Argon2id/scrypt operations concurrently | RAM/CPU budget, concurrency limits, bounded queues, and backpressure |

The policy must document explicit **assumptions**: whether users can use password managers, whether the system has machine-to-machine accounts, where the product uses SSO/passkeys, what regulatory constraints apply, and whether infrastructure has enough RAM for Argon2id under the planned configuration.

**Do not conflate** human-memorized passwords with **API keys, client secrets, reset tokens, or passkeys**. They require separate lifecycle policies, even when sharing general secret-management and revocation principles.

## 4. Policy scope and account classification

A unified policy must be able to explain why different account groups may require different controls:

| Group | Applicability | Governance guidance |
| --- | --- | --- |
| **Regular users** | Local password, registration/change/reset, risk-based MFA | Consistent policy across web/mobile/API, password manager support |
| **Administrators and high-privilege accounts** | Password or SSO, mandatory MFA based on risk level | Prefer phishing-resistant MFA, shorter sessions or step-up when needed |
| **Internal staff via SSO** | IdP may manage the password policy | Define the responsible party; do not assume downstream services re-enforce the IdP password policy |
| **Legacy accounts under migration** | Have bcrypt/PBKDF2/scrypt hashes or legacy formats | Verify with approved legacy schemes, rehash/reset, track deprecation deadlines |
| **Service / workload accounts** | Typically use tokens, keys, or machine identities instead of user passwords | Do not blindly apply human password rules; manage rotation and permissions separately |
| **Guest / temporary accounts** | Shorter lifecycle and narrower privileges | Expiration rules, data cleanup, do not skip secure login just because they are "temporary" |

### Minimum classification rules

Every in-scope system must declare: **identity type**, **authoritative authentication source**, **verifier storage format if local passwords exist**, **MFA requirements**, **session policy**, and **integration owner**.

Do not allow a microservice to create its own password table with a different algorithm simply because it does not share the central identity system. If local credentials are strictly required, it must still comply with the approved standard or hold a formal exception.

## 5. RACI: who decides, who executes?

An illustrative assignment (depending on organizational structure):

| Activity | Security/AppSec | Identity/Platform | Product | SRE/Operations | Risk/Compliance |
| --- | --- | --- | --- | --- | --- |
| Define threat model and control levels | **Lead** | Consulted | Consulted | Consulted | Review |
| Select KDF/salt/cost standard | **Security approval** | **Design & implement** | UX consultation | Benchmark/capacity | Map requirements |
| UX and recovery policy | Risk advisory | API design | **Owns user experience** | Monitoring | Review |
| Environment rollout/configuration | Verify control | **Technical execution** | Coordinate | **Operate** | Receive evidence |
| Investigate drift/violations | **Risk assessment** | Remediate code | Communicate impact | Monitoring/incidents | Record |
| Approve exceptions | Assess compensating controls | Propose plan | Accept product impact | Assess operations | **Approve per authority** |

In standard RACI, each task should clearly identify **Responsible**, **Accountable**, **Consulted**, and **Informed**. The table above illustrates roles and **does not by itself establish a valid decision-making structure** for every organization; a single accountable owner must be defined for each decision.

### Questions that must not be left unanswered

- Who **has authority to change** the password KDF algorithm and cost parameters?
- Who confirms infrastructure has enough RAM/CPU when changing them?
- Who maintains the denylist and handles lookup source unavailability?
- Who owns registration, change, reset, and login endpoints in each application?
- Who can approve exceptions? Do exceptions have an **expiration date**?
- Who receives alerts when legacy SHA-256 records remain or when hash verification tests fail?

**Never just write "Backend Team handles everything".** Without security approval, independent testing, and operational ownership, a policy easily becomes a document that is not consistently enforced.

## 6. Minimum controls required in a password policy

To be governable, each rule should have a **control ID**, a description, and a way to produce evidence.

| Illustrative Control ID | Requirement | Enforcement point | Evidence |
| --- | --- | --- | --- |
| `PW-01` | Never store plaintext passwords or reversible encryption as a verifier | Credential storage | Schema review, code scan, DB read test |
| `PW-02` | New passwords must pass length policy and blocklist/breached checks | Registration/change/reset | Rejection test cases, denylist version |
| `PW-03` | Use a purpose-built KDF, unique salt, and appropriate cost | Hash/verify library | Configuration, benchmarks, sample test hash format |
| `PW-04` | Verifier contains enough algorithm/version/cost/salt info for verification and migration | Database | Schema test, round-trip test |
| `PW-05` | Disallow bypassing into legacy algorithms after upgrade | Login compatibility layer | Migration and downgrade tests |
| `PW-06` | Rate limit before KDF, bound concurrency | Login/registration/reset API | Load tests, 429/queue/RAM telemetry |
| `PW-07` | Do not leak account state before sufficient authorization is verified | Login/forgot password | Status/body/timing/rate-limit tests |
| `PW-08` | High-entropy reset tokens, purpose-bound, TTL, and single-use | Password reset | Replay/concurrency tests |
| `PW-09` | Password change/reset revokes sessions and tokens per policy | Session store/gateway | Tests using old session/refresh tokens |
| `PW-10` | MFA/step-up for high-risk groups or actions | Authentication/session | MFA enforcement tests |
| `PW-11` | All policy changes are versioned and approved | Config/deployment | Pull requests, reviews, change records |
| `PW-12` | Exceptions have an owner, compensating controls, expiration date, and closure plan | Risk register | Exception record and expiry checks |

This is a **sample control catalog**, not a certification of compliance with NIST/ISO/PCI or any specific legal standard. Organizations must maintain a mapping between internal controls and the **actual version of applicable standards/regulations**.

## 7. New-password rules: avoiding counterproductive policies

Legacy rules such as "require one uppercase letter, one lowercase letter, one digit, one special character, and change every month" are **not sufficient** to prove a password is hard to guess. Users may create predictable variations or reuse them.

A design approach with clearer security rationale:

1. **Minimum length** based on the risk model, applicable standards, and product capabilities; it may differ depending on whether MFA is present.
2. **Support long passphrases**, password manager input, and pasting; avoid arbitrary maximum limits.
3. **Denylist** blocking common/breached passwords or those obviously tied to the service name or user identifier.
4. Do not silently truncate, lowercase, or trim passwords unless the application has an explicitly designed and documented canonicalization rule.
5. Support Unicode consistently; distinguish **character** length from **UTF-8 bytes** and bound input size to prevent DoS.
6. **Do not force purely scheduled password rotation** unless specifically required; prioritize changing passwords when there is evidence of risk, an incident, user request, or mandatory policy.
7. When a chosen password is rejected, provide **actionable feedback without leaking secrets**.
8. Assess impact on accessibility users, mobile keyboards, multilingual input, and password managers.

### Maximum policy vs. password truncation

Applications still need an **input size limit to protect resources**. However, if a password exceeds the limit, the server must **explicitly reject** it rather than silently hashing only the first few dozen bytes.

With **bcrypt**, many historical implementations have an input limit of around **72 bytes**. If the system needs to allow long Unicode passphrases, choosing Argon2id (where appropriate) avoids this specific constraint. Do not widen the DB column storing the hash and assume bcrypt's 72-byte limit has been solved—those are two separate issues.

## 8. Password hashing policy: algorithms and parameters

**Password hashing is not general-purpose encryption.** Applications do not need to decrypt passwords from verifiers; when a password is forgotten, use a **reset** flow rather than sending back the stored password.

| Algorithm | Role in governance | Key parameters |
| --- | --- | --- |
| **Argon2id** | Often the preferred choice for new systems when library support, RAM budget, and policy align | Memory `m`, iterations `t`, parallelism `p`, salt/hash lengths |
| **scrypt** | Memory-hard password KDF option when Argon2id is unsuitable/unavailable or compatibility is needed | `N, r, p`, output length, memory limit |
| **bcrypt** | Can be retained to verify legacy records or used in constrained systems | Logarithmic cost, variant/version, input byte limit |
| **PBKDF2-HMAC** | May fit when compatibility/regulatory requirements apply | Approved PRF, iteration count, salt and output length |
| **Direct SHA-1/SHA-256** | **Must not be used as a new password verifier** | Lacks a dedicated work factor and is too fast against offline guessing |

Technical standards must specify separately:

- **Preferred scheme for new passwords**.
- **Allowed verification schemes** for legacy records (with versions and deprecation deadlines).
- **Allowed cost bounds** when reading legacy hashes to prevent records with malicious parameters from forcing excessive RAM/CPU usage.
- **Cost configuration for new hashes**, updated when benchmarks show an increase is needed.
- **Storage format template**: Argon2id PHC, bcrypt modular crypt, or another self-describing format; must retain enough salt/params for verification.
- **Rehash rules** after valid password verification and **atomic update semantics**.

### Salt, pepper, and key management authority

**Salt** must be uniquely random per verifier, stored alongside the hash, and **does not need to be kept secret**. **Pepper** is an **optional** system secret managed separately from the DB, e.g., via a secret manager/HSM, with procedures for rotation, recovery, and incident handling.

Do not treat adding a pepper as an excuse to omit salt, lower the work factor, or drop a password KDF. If a pepper is used, the policy must document the **reviewed application method**, key storage location, access permissions, and how records are handled upon key rotation or loss. Never commit a pepper into source configuration or policy YAML inside a repository.

## 9. Work factor governance: benchmarking and resource budgets

There is no single default cost that fits every CPU, load profile, container quota, or account group. Changing Argon2id from `m=64 MiB` to `m=128 MiB` can increase resistance to guessing, but also increases RAM per verification and overload risk.

A calculation that aids capacity planning:

\[
M_{\text{KDF-core,total}}
\approx C_{\text{concurrent}}\times M_{\text{per-KDF}}.
\]

If **8 concurrent Argon2id operations** are allowed and each uses roughly **64 MiB** of configured memory, nominal KDF memory is about **512 MiB**, excluding overhead, web workers, DB drivers, runtime, or other components. This is a **resource estimate**, not a certification that a configuration is sufficiently secure.

| Benchmark metric | Used to decide |
| --- | --- |
| Hash generation and verification time | Impact on registration, login, and reset |
| End-to-end p50/p95/p99 | User latency under realistic load and bursts |
| CPU, memory peak, queue wait | Concurrency level and load capacity |
| Completed KDF throughput | Sustained serving capacity |
| Timeout rate, memory allocation errors | Detecting costs beyond execution capacity |
| Rehash rate during login | Additional cost during upgrades |
| KDF per scheme/cost | Tracking burden from legacy passwords |

**Cost change workflow:** risk assessment → identify candidate configuration → benchmark on representative infrastructure → compatibility review → approval → observable rollout → monitor results → decide to maintain/adjust.

**Do not handle high load by switching verifiers to direct SHA-256.** Instead, rate-limit requests before the KDF, bound concurrency, use bounded queues, and scale infrastructure.

## 10. Governance for the credential lifecycle

Policies must be enforced at the **right lifecycle points**, not only on the registration form.

| Stage | Governance requirement |
| --- | --- |
| **Registration** | Validate new password, denylist, hash with new scheme and salt, email state if required |
| **Login** | Verify using the record's scheme/params, rate limit before KDF, generic response, MFA/step-up |
| **Password change** | Re-auth/step-up when needed, validate new password, current KDF, conditional update, revoke sessions per policy |
| **Forgot/reset password** | Do not leak account state, random reset token + TTL + single-use, KDF on new password, revoke sessions |
| **Rehash to increase work factor** | Verify old record then rehash from the valid password just provided, store new salt; do not treat as a secret change |
| **Compromised credential detected** | Assess forced change/revocation, MFA/sessions, notification, and investigation |
| **Account lock/deletion** | Do not allow old tokens or sessions to bypass account state; enforce retention per policy/regulation |

~~~mermaid
flowchart TD
    A["Credential lifecycle event"] --> B{"Event type?"}
    B -->|"Create / change / reset"| C["Validate new password + denylist"]
    B -->|"Login"| D["Rate limit + verify existing hash"]
    B -->|"Cost upgrade"| E["Verify old credential first"]
    C --> F["Create new verifier with approved salt and cost"]
    D --> G{"Password valid + account authorized?"}
    E --> F
    F --> H["Conditional update + session control"]
    G -->|"Yes"| I["MFA / issue session after state checks"]
    G -->|"No"| J["Generic error + safe telemetry"]
    H --> K["Record policy revision and evidence"]
~~~

Never let a "change password via API" endpoint skip the denylist simply because the web UI already checks it. **Every client must go through the same server-side validation and policy logic.**

## 11. Policy-as-code: representing versioned policies

A useful strategy is keeping **non-secret policy parameters** as structured data, approved like code. This makes it easy to compare the same revision across services, detect drift, and generate tests.

**Illustrative** YAML example, not a standard or mandatory parameter recommendation:

~~~yaml
policy_id: password-credentials-default
revision: "example-2026-r1"
scope:
  account_classes: [consumer]
  enforcement: server_side

new_password:
  min_length_codepoints: 15         # Example, not a universal mandatory level
  max_utf8_bytes: 1024              # Illustrative resource limit
  allow_spaces: true
  allow_paste: true
  denylist_version: "approved-list-r1"
  breached_lookup_required: true

storage:
  preferred_scheme: argon2id
  argon2id:
    memory_kib: 65536              # 64 MiB, must be benchmarked
    time_cost: 3
    parallelism: 1
    salt_bytes: 16
    hash_bytes: 32
  encoded_hash_max_bytes: 1024

legacy_verification:
  allowed_schemes: [argon2id, scrypt, bcrypt, pbkdf2]
  unknown_scheme: reject
  verify_parameters_against_allowlist: true
  rehash_after_success: true

login:
  rate_limit_before_kdf: true
  max_parallel_kdf_per_instance: 8
  mfa_on_high_risk: true

credential_change:
  step_up_required: true
  increment_auth_version: true
  revoke_old_sessions_on_password_change: true
  revoke_old_sessions_on_password_reset: true
~~~

**How to read this configuration:**

- The numbers 15, 1024, 65536, 3, 1, and 8 are chosen **solely to illustrate structure and testing**, and should not be copied straight into a production policy.
- `new_password` applies to **new secrets**; `legacy_verification` applies to **stored records**. Separating the two enables raising the policy without accidentally locking out existing accounts.
- `allowed_schemes` does not mean every parameter of those schemes is safe. There must be a controlled version/cost allowlist, including upper bounds to prevent DoS.
- Never store peppers, session signing keys, API keys, or real passwords in YAML.
- A flag like `mfa_on_high_risk` is only useful if actual risk-evaluation logic exists and cannot be bypassed at the API.
- Configuration documents need an **owner, change record, review, and the ability to identify which revision is currently deployed**.

### Where to store the policy revision?

You can store `policy_revision_at_creation` in credential metadata or in audit events, depending on architecture. However, **never replace** required hash metadata: algorithm, cost, and salt must still be stored accurately to verify existing records.

Do not use the **current** policy revision to guess the cost of an old hash. A system may have generated hashes across multiple revisions, multiple cost increases, and different algorithms.

## 12. Python example: enforcing new-password policy on the server

The following snippet illustrates two **separate** responsibilities:

1. Validating a **proposed** password against a specific policy version.
2. If accepted, generating a password hash using an Argon2id library.

The example uses `argon2-cffi` and a **very small denylist to test logic**, not a real breached-passwords dataset. It involves no network calls, no real accounts, and **cannot replace a production service** with rate limiting, MFA, a database, monitoring, and an approved denylist policy.

~~~python
# Install if needed: python -m pip install argon2-cffi
from dataclasses import dataclass
from argon2 import PasswordHasher
from argon2.low_level import Type


@dataclass(frozen=True)
class NewPasswordPolicy:
    revision: str
    min_codepoints: int
    max_utf8_bytes: int
    denylist_version: str


# Structural illustration only, not standard parameters.
POLICY = NewPasswordPolicy(
    revision="example-2026-r1",
    min_codepoints=15,
    max_utf8_bytes=1024,
    denylist_version="approved-list-r1",
)

EXAMPLE_DENYLIST = {
    "password",
    "123456",
    "qwerty",
    "password12345",
    "matkhau12345678",
}

hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB; must benchmark on production.
    parallelism=1,
    salt_len=16,
    hash_len=32,
    type=Type.ID,
)


def validate_new_password(
    proposed: str, policy: NewPasswordPolicy
) -> list[str]:
    """Return error codes only, never return the password or digest."""
    if not isinstance(proposed, str):
        return ["invalid_type"]

    violations = []
    if len(proposed) < policy.min_codepoints:
        violations.append("too_short")

    try:
        encoded = proposed.encode("utf-8")
    except UnicodeEncodeError:
        return ["invalid_unicode"]

    if len(encoded) > policy.max_utf8_bytes:
        violations.append("too_large")

    # Use casefold for illustrative denylist lookup; DO NOT
    # lowercase the password before hashing.
    if proposed.casefold() in EXAMPLE_DENYLIST:
        violations.append("on_denylist")
    return violations


def create_verifier(
    proposed: str, policy: NewPasswordPolicy
) -> tuple[str, str]:
    issues = validate_new_password(proposed, policy)
    if issues:
        raise ValueError("Password does not satisfy policy.")
    # Argon2id generates a salt automatically; PHC hash contains algorithm/cost/salt.
    return hasher.hash(proposed), policy.revision


assert "too_short" in validate_new_password("abc", POLICY)
assert "on_denylist" in validate_new_password(
    "password12345", POLICY
)

demo_password = "passphrase-thu-nghiem-khong-dung-that"
encoded_hash, policy_revision = create_verifier(
    demo_password, POLICY
)
assert policy_revision == "example-2026-r1"
assert hasher.verify(encoded_hash, demo_password)
~~~

**What the code demonstrates properly:** validating type and bounds before the KDF, tracking revision, separating denylist logic from hashing, returning errors without plaintext, and using an Argon2id library instead of rolling custom algorithms.

**What is still missing for production:** a sufficiently broad breached-passwords source, stale/timeout list handling, approved Unicode normalization, user-context checks if needed, DB write race checks, transactions, rate limiting before the KDF, login/MFA/session controls, parameter selection per current standards, and real measurements.

### How to avoid unsafe logging?

An audit event can be logged as:

~~~json
{
  "event": "password_policy_rejected",
  "policy_revision": "example-2026-r1",
  "reason_code": "on_denylist",
  "request_id": "test-event-001"
}
~~~

**Never log the password, a hash of the proposed password, or raw reset tokens** to analyze failure reasons. Even a SHA-256 digest of a password can be dictionary-tested if leaked alongside user details.

## 13. Designing the source of truth and controlling drift

Policies may exist in multiple places: UI pages, mobile apps, API gateways, backends, identity providers, registration systems, and reset services. If each keeps a different copy, users can experience:

- Creating a password on mobile only to have it rejected on web login.
- Changing a password via a legacy API that skips the denylist.
- Being allowed legacy SHA-256 on one endpoint while another uses Argon2id.
- Receiving low cost on one cluster and high cost on another.
- Failing to reset because a DB/ORM column is too short for the new hash string.

### Separation of enforcement responsibilities

| Layer | What should it do? | What must it not replace? |
| --- | --- | --- |
| **Frontend** | Display hints, assist UX, and run preliminary checks | Must not be the sole policy enforcement point |
| **API Gateway** | Traffic limits, request size limits, edge protection | Must not independently decide all password KDF rules |
| **Identity backend** | **Enforce** password policy, KDF, verification, versioning, and session revocation | Must not trust a client-sent `password_valid=true` flag |
| **Database** | Store verifiers and metadata intact, uniqueness/transactions/constraints | Must not infer algorithms or hash plaintext via custom triggers |
| **Configuration service** | Distribute approved policies, versions, and rollbacks | Must not store pepper/session keys publicly |
| **Telemetry/audit** | Record aggregate events, revisions, control outcomes | Must not log plaintext passwords/tokens/peppers |

**A single policy source of truth is required** with drift detection: nodes must know which revision they are running, alert on stale revisions, and reject invalid configurations. Do not check config only at CI time and forget the live runtime environment.

## 14. Controlled policy change process

An example change: the organization wants to raise the Argon2id work factor because new hardware provides more RAM.

~~~mermaid
flowchart TD
    A["Propose policy or standard change"] --> B["Analyze risk, compliance, and UX"]
    B --> C["KDF benchmark + capacity check"]
    C --> D["Code/config review and RACI approval"]
    D --> E["Automated tests + staging load test"]
    E --> F["Canary rollout and observation"]
    F --> G{"SLOs, security, and compatibility met?"}
    G -->|"Yes"| H["Expand rollout + record evidence"]
    G -->|"No"| I["Safely halt/rollback new deployment"]
    H --> J["Monitor legacy/rehash/exceptions"]
    I --> B
~~~

A change record should include:

1. **Request ID**, owner, rationale for change, and risk if not performed.
2. **Scope**: which account groups, services, and regions.
3. **Before/after versions** of policy, KDF config, denylist, schema, and code.
4. **Benchmark/test results**: p50/p95/p99 latency, peak RAM, KDF concurrency, error rate, login, and reset.
5. **Legacy data plan**: how old records are verified, when they are rehashed, and scheme deprecation deadline.
6. **Rollout/rollback plan**: who triggers deployment, stop conditions, and how to avoid rendering newly written records unverifiable.
7. **Post-release responsibilities**: monitoring, investigation, communication, and change closure.

### Bounded rollback in password hashing

Suppose a group of users has already changed passwords and had Argon2id hashes stored with new parameters/formats. If code is rolled back to a version that **does not understand the new hash**, those users could be locked out.

Therefore, rollouts should deploy a **backward-compatible reader first**, and only then enable the writer producing the new format (*expand–migrate–contract*). An ideal rollback **stops creating the new format** while still verifying newly issued records. Never "roll back" by lowering the cost of every hash or reverting users to old passwords.

## 15. Migrating legacy algorithms as a governance program

Long-lived systems may store low-cost bcrypt, old-iteration PBKDF2, outdated scrypt configs, or worse, direct SHA-256. Migration must be governed around **real data and users**, not just flipping an env var.

| Phase | Work | Completion criteria |
| --- | --- | --- |
| **Inventory** | Identify schemes/versions/costs and record counts by group | Catalog and owner exist, without accessing plaintext |
| **Stop new debt** | Stop creating hashes with obsolete algorithms | All new-password endpoints use the approved writer |
| **Compatible reads** | Verify old records via a cost-bounded allowlist | No invalid format/algorithm fallbacks |
| **Opportunistic upgrade** | After successful login, rehash from the entered password with a new salt | CAS does not overwrite a credential from another reset |
| **Recovery for dormant accounts** | Securely reset passwords per policy when needed | No need to keep legacy verifiers indefinitely |
| **Deprecate legacy** | Disable old verifiers once data, sessions, and apps are ready | Zero records still needing the old path, no dependent nodes remaining |

**Old hashes cannot be decrypted to obtain plaintext**, because password hashing is not reversible encryption. Computing `Argon2id(old_sha256_hash)` is also **not** `Argon2id(password)` in the normal sense. To create a verifier for the current password, you need the valid password the user just entered or a reset flow.

If the **password has been exposed**, rehashing the same password only changes the storage format and **does not invalidate the secret the attacker already knows**. You must require a password change/reset and consider revoking sessions/refresh tokens.

## 16. Exception management: preventing "temporary" from becoming permanent

An exception may arise when a legacy system cannot yet upgrade its runtime or must satisfy specific technical constraints. Governance must turn exceptions into **visible, time-bounded risks**, rather than silently dropping rules.

Minimum exception record:

| Field | Required content |
| --- | --- |
| **Exception ID and scope** | Service, environment, account group, non-compliant control |
| **Reason** | Practical constraints, evidence of why implementation is blocked |
| **Risk impact** | Likelihood and impact, especially if DB/hashes leak or login is abused |
| **Risk owner** | Person accountable for remediation and reporting |
| **Compensating controls** | MFA/step-up, access restrictions, monitoring, use-case limits, or privilege reduction |
| **Approval** | Authorized approver per RACI, date, and evidence |
| **Expiration date** | Review/renewal date, never left open-ended |
| **Remediation plan** | Runtime/library/schema upgrade milestones and closure conditions |

**An exception is not "SHA-256 password storage is fine because we have rate limiting".** Rate limiting only affects online guessing, whereas direct SHA-256 remains very fast if the database is copied. For severe risks, consider blocking new credential creation, forcing resets, or isolating the system rather than accepting prolonged exposure.

## 17. Governance for login and session protection

Password policy must cover authentication flows **after the hash has been created**:

### Login

- Rate limit **before the password KDF** across multiple dimensions: trusted IP, identifier, pair, tenant/global.
- Do not allow 429s, HTTP status codes, messages, and timing to inadvertently confirm account existence.
- If using a dummy hash for non-existent accounts to reduce timing skew, bound CPU/RAM and recognize it does not make the whole endpoint constant-time.
- After password match, require MFA/step-up by risk group; do not issue full sessions before additional factors succeed.
- Manage locked/disabled account states; do not treat a valid password as sufficient to grant access.

### Password change and reset

- For **authenticated password change**: re-verify authorization appropriately, validate the new password, update the hash, and revoke sessions/tokens per policy.
- For **password reset**: high-entropy random token, expiration, purpose-bound, and single-use; do not leak account state on public pages.
- Revoke sessions only upon an **authorized credential change**, not when a stranger merely submits a "forgot password" request, to avoid DoS.
- If using JWTs, define a revocation mechanism before expiry: token version/introspection/denylist or an accepted validity window.
- Refresh tokens, "Remember me", WebSockets, and API keys may need separate handling; do not promise full sign-out if any credential type remains unrevoked.

### Sessions after changes

If policy retains the current session after a password change, **rotate the session ID/token**, bind the new version, prevent session fixation, and re-check account state right before issuing the session. If session hijacking is suspected, prefer revoking all old sessions and requiring re-authentication.

## 18. Evidence, audit, and measuring policy effectiveness

Governance is only credible when the system can answer: **which rules are running, where, and how do we know?**

| Metric/evidence | Meaning |
| --- | --- |
| **Policy revision per service/region** | Detects un-updated nodes or configuration drift |
| **Credential counts by scheme/cost** | Tracks migration progress and legacy risk |
| **Denylist source age** | Shows freshness and lookup failure rate |
| **Password change rejection rate by reason code** | Identifies confusing UX or overly strict rules; never log passwords |
| **KDF p50/p95/p99, CPU/RAM, queue wait** | Confirms work factor is operable and does not cause DoS |
| **Login 401/429, MFA failures, refresh replay** | Detects abuse and account takeover risk |
| **Reset token replay/expired rate** | Validates TTL/single-use enforcement and spots issues |
| **Session revoke propagation** | Measures how quickly old tokens are rejected after change/reset |
| **Expiring / overdue exceptions** | Ensures risks are not accepted indefinitely |
| **CI/CD security tests and change approvals** | Proves controls are verified before release |

### Examples of verifiable operational criteria

Avoid vague statements like "all passwords must be well protected". Replace them with testable statements:

- "**100%** of endpoints creating new passwords invoke the server-side policy validator before hashing" — requires tests and an endpoint inventory.
- "**100%** of new passwords use a writer with an approved scheme" — requires configuration and verification of newly written data formats.
- "Every password change increments **auth_version** and old tokens are rejected within the policy-defined window" — requires testing old tokens through real APIs.
- "Zero applications have **overdue** exceptions without remediation/escalation" — requires risk register reporting.

**A 100% target** is a principled benchmark; verification across multi-node environments must state measurement limits and data access controls.

Do not turn audit logs into a warehouse of passwords, password hashes, tokens, or peppers. Events can store **policy revision, control ID, reason code, timestamp, service, and request ID** under data-protection policies; use identifiers only as needed with proper authorization and retention.

## 19. Testing policy governance from unit to organization

| Test level | Scenario | Expected outcome |
| --- | --- | --- |
| **Unit – password validation** | Short, oversized, denylisted passwords, Unicode passphrases | Accepted/rejected per revision; no silent truncation |
| **Unit – KDF** | Create new hash, verify match/mismatch, distinct salt, correct cost | Intact hash, no direct fast digests |
| **Compatibility** | Verify bcrypt/scrypt/PBKDF2/Argon2id per stored format | No scheme guessing or fallback when new hash fails |
| **Migration** | Verify legacy, rehash on success, CAS under race | Does not overwrite recently changed/reset password |
| **API integration** | Registration/change/reset across web/mobile/API | No path bypasses denylist or work factor |
| **Rate limit** | Multiple IPs, non-existent accounts, NAT, distributed bots | Fair throttling before KDF, reduced enumeration |
| **Session** | Change/reset then use old cookie/refresh/JWT | Properly rejected within published scope and timeframe |
| **Data storage** | Read back PHC/modular hashes longer than 60-char bcrypt | No truncation or lowercasing of hashes |
| **Load/performance** | Argon2id/scrypt bursts, post-login rehash | RAM/CPU, queue, p95/p99 within budget |
| **Configuration** | A node receives an old/invalid revision | Drift detected, invalid config rejected or alerted |
| **Exception** | Expired/unapproved exception | Alert raised and handled per procedure |
| **Incident rehearsal** | Exposed hash DB, leaked reset token, or stuffing | Playbook executed and revoke/recovery measured |

**Do not test only on the frontend.** Attackers can call APIs directly, bypass JavaScript password checks, and target older service versions. Critical controls must be enforced and tested on the backend.

### Retaining bounded evidence

Reports should retain **test results, config versions, environment, timestamps, approvers, and change IDs**, without keeping real user credentials. For password tests, use dummy strings, safe test sources, and test accounts controlled by the testing team.

## 20. Incident response and policy updates

An incident may force rapid governance updates, but risk must still be controlled:

| Incident | Priority action | Resulting policy change |
| --- | --- | --- |
| **Hash database exposure** | Identify scheme/cost/salt and scope, stop access, evaluate resets and notify | Raise cost, remove legacy, strengthen backup controls |
| **Plaintext passwords leaked elsewhere** | Assess reuse risk, monitor stuffing, advise change/force reset if evidenced | Expand denylist, MFA/passkeys, risk detection |
| **Surge in credential stuffing** | Rate limit before KDF, enable risk-based defenses, investigate anomalies | Adjust multi-dimensional rate limits, telemetry, and alerts |
| **Pepper key exposure** | Determine scope, protect new key, assess rotation and credentials | Key governance procedures and migration plan |
| **Reset token exposure** | Revoke active challenges/tokens, investigate, protect URLs/logs/outbox | Adjust TTL, single-use, redaction, and delivery method |
| **App stores truncated hashes or too-low cost** | Isolate affected data and releases, fix schema/configuration | Add round-trip tests, CI/CD guardrails |
| **Sessions remain valid after reset** | Revoke active tokens, fix gateway/cache, investigate access | Define revoke SLOs and multi-node testing |

### Do not confuse upgrading hashes with changing secrets

If a user's password **is already known to an attacker**, generating a new Argon2id hash **from that same old password** does not make the password secret again. You must **change/reset the password** and handle at-risk sessions. Increasing cost protects stored data for the future; it cannot recall already-exposed information.

## 21. Practical scenario: upgrading from bcrypt to Argon2id

Suppose a product has three services: web, mobile API, and admin. Web uses old-cost bcrypt, mobile API still has a reset endpoint writing direct SHA-256 hashes, while admin already uses Argon2id.

**If you only publish a document:** the team might switch bcrypt to Argon2id on web and forget mobile reset; then the policy exists on paper while controls are missing across part of the scope.

The governance program should execute:

1. **Inventory:** list every password creation/verification/reset endpoint, DB format, algorithm, work factor, and owner. Prioritize fixing the direct SHA-256 hash path immediately.
2. **Decision:** approve Argon2id as the scheme for new passwords, define the legacy verification allowlist, and set criteria to remove it.
3. **Design:** widen verifier columns if needed, use PHC or another self-describing format, and choose salt and cost via benchmarks.
4. **Compatibility:** deploy code capable of reading both bcrypt and Argon2id across all nodes before writing Argon2id hashes, with no arbitrary fallbacks.
5. **Enforcement:** all registration/change/reset paths share the same policy validator and password hash writer; never validate solely in UI.
6. **Migration:** upon successful bcrypt login, rehash with Argon2id via conditional update; for dormant accounts, provide a secure reset process.
7. **Protection:** rate-limit login before KDF, enforce MFA for high privilege, and revoke sessions on change/reset.
8. **Evidence:** CI tests, benchmarks, legacy record ratio, exception reports, drift alerts, and API tests of old tokens.
9. **Closeout:** remove the bcrypt verifier only after legacy data is handled and no node still requires that verification path.

### Pre-agreed rollback decisions

If a canary writes new Argon2id hashes and login p95 degrades, rollback **must not accidentally lose the ability to verify** the new hashes. You can pause the new writer, reduce canary traffic, or add capacity, while serving nodes must still understand the newly issued formats.

## 22. Common governance mistakes

**"Having a password regex in the frontend means we have a policy."** False. Users can call APIs directly; other endpoints can also bypass the regex.

**"Raising minimum length is enough to stop credential stuffing."** No. Leaked password pairs can succeed on the very first try; you need MFA/passkeys, a denylist, rate limiting, and monitoring.

**"Policy must force monthly password changes for everyone to be safe."** Not a good default. Base rotation on risk/applicable standards; overly frequent changes encourage predictable variations.

**"Argon2id alone is enough, no governance needed."** False. Argon2id requires proper cost, resource protection, metadata, upgrade plans, login throttling, and lifecycle management.

**"Salt must be kept secret."** No. Salt must be random and unique per hash and can be stored with the verifier; pepper is the optional secret requiring key management.

**"One KDF config works for all infrastructure."** No. RAM/CPU, load, libraries, and compliance requirements vary; benchmark and approve per system.

**"Putting `auth_version` in a JWT already revokes the token."** Not if APIs do not check against the current version or caches still accept older versions.

**"Changing the password hash automatically invalidates all sessions."** False. Sessions, refresh tokens, and API keys need dedicated revocation mechanisms.

**"Enabling a new policy strengthens all existing hashes."** False. Legacy records must be verified in their old format and rehashed from valid passwords or reset.

**"Exceptions don't need an expiry date because legacy systems are hard to fix."** False. Without an owner and deadline, security debt persists indefinitely.

**"Passing CI tests proves production is running the new config."** No. Deployment drift, library versions, runtime configs, and multi-node differences still exist.

**"Rollback just means deploying old code."** Dangerous. Old code may not understand new verifier formats already written to the DB.

**"Having a login error dashboard is enough compliance evidence."** No. You need control mappings, versions, tests, hash formats, exceptions, and session revocation proof.

## 23. Password policy governance implementation checklist

- [ ] Define the threat model, application/account scope, and applicable legal or internal standards.
- [ ] Assign owners, final approvers, operators, and testers; document a clear RACI.
- [ ] Separate policy/standard/procedure/control/evidence/exception in governance documentation.
- [ ] Enforce new-password rules in server-side validation across registration, change, and reset.
- [ ] Support passphrases, password managers, and consistent Unicode handling; avoid truncating passwords.
- [ ] Use a common/breached password denylist with a defined source, version, and outage handling.
- [ ] Prohibit plaintext or direct SHA-256 as password verifiers; use a password KDF with unique salt and benchmarked cost.
- [ ] Specify the preferred scheme, allowed legacy schemes, cost allowlist, and verification resource limits.
- [ ] Store algorithm, salt, cost, and version sufficient to verify old records and upgrade safely.
- [ ] Manage pepper (if used) outside the DB/repository, with key and rotation policies.
- [ ] Rate limit before the KDF, bound KDF concurrency, and protect responses against account enumeration.
- [ ] Enforce MFA/passkeys and step-up policies for high-risk groups or actions.
- [ ] Ensure reset tokens have high entropy, purpose binding, TTL, single-use, and no account-state leakage.
- [ ] On change/reset, perform conditional updates and revoke sessions/refresh tokens per policy.
- [ ] Maintain versioned policy-as-code, change approvals, staged releases, and compatible rollbacks.
- [ ] Monitor drift, legacy ratio, benchmark results, denylist age, login errors, and exceptions.
- [ ] Ensure every exception has an owner, risk statement, compensating controls, approver, and deadline.
- [ ] Test APIs, database readback, concurrency, multi-node/session revocation, and load resilience.
- [ ] Retain sufficient audit evidence without logging passwords, password hashes, reset tokens, session secrets, or peppers.
- [ ] Maintain playbooks for incident response, cost increases, algorithm migration, and compromised accounts.

## 24. Self-check questions

1. **How does password policy governance differ from a password-validation regex?** Governance covers ownership, approvals, enforcement, evidence, change control, exceptions, and monitoring across multiple systems.
2. **What roles do policy, standard, and control play?** Policy states the requirement; standard specifies the approved technical solution; control enforces or detects violations.
3. **Why record the policy revision?** To identify which rule version applied, detect drift, trace changes, and support migrations.
4. **Why separate preferred schemes from legacy verification schemes?** To prevent creating weak new hashes while still safely verifying existing records during a transition period.
5. **Can an exposed password become safe merely by raising Argon2id cost?** No. The secret known to the attacker must be changed or revoked.
6. **How do salt and pepper differ in governance?** Salt is unique and random without needing secrecy; pepper is an optional secret key requiring protection and lifecycle management.
7. **Why must cost parameters be benchmarked?** Because they consume CPU/RAM for both the server and the attacker; offline risk must be balanced against real login load.
8. **Why is testing only the frontend insufficient?** Other APIs or crafted requests can bypass UI-level checks.
9. **Why can changing KDF writer configuration cause rollback failures?** Because records in the new format may already exist that older code cannot read or verify.
10. **What does a good exception require?** Scope, risk assessment, owner, compensating controls, approval, expiration date, and a remediation plan.
11. **If an old JWT is still accepted by an API right after a password change, what control is missing?** A token version/revocation check mechanism, or a policy ambiguity over the remaining validity window that must be resolved.
12. **Which metrics indicate a paper policy is not enforced across all nodes?** Differences in policy revision, hash schemes/costs across services, drift alerts, and inconsistent endpoint test results.

**Key takeaway:** **Password policy governance** turns secure-password principles into a **system of controls with owners, versions, approvals, enforcement, testing, and evidence**. It connects **non-exposed password selection**, **password KDFs with appropriate salts/costs**, **protected logins**, **session revocation**, **hash upgrades**, and **incident response**. A policy is only truly effective when endpoints and environments enforce it consistently, exceptions are managed, and every change can be verified.