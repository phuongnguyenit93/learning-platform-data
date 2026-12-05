# Risk Matrix

In the **Threat model** chapter of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, the **Risk Matrix** lesson teaches how to identify, score, prioritize, and verify security risks when building a system using **opaque access tokens in OAuth 2.0**. The focus is not only listing attacks, but also answering: **Which risks must be fixed first? Which controls actually reduce risk? Who accepts residual risk, and based on what evidence?**

In this architecture, the Authorization Server (AS) issues and manages token state; the OAuth client presents tokens to the Resource Server (RS); the RS typically uses **RFC 7662 Token Introspection** to verify validity, then checks **issuer, audience, scope, lifetime, revocation, and resource permissions**. Opaque tokens prevent decoding claims directly yet, when used as Bearer tokens, **copies of valid token strings remain credentials**.

A practical risk matrix must cover **token exposure, privilege abuse, broken verification logic, state lag, infrastructure dependencies, log data, client authentication, sender bindings, and operational incidents**. It must also account for cases where a defense hurts security or availability elsewhere, such as overlong introspection caching or rate limits blocking legitimate RSs.

**Learning outcomes:**

1. Identify assets, threat actors, assumptions, and trust boundaries of an opaque-token OAuth flow.
2. Turn threats into concrete **risk scenarios**: actor → precondition → event → affected asset → impact.
3. Use **STRIDE** as a threat-discovery aid without confusing STRIDE with a risk-scoring formula.
4. Define **Likelihood (L)** and **Impact (I)** scales, acceptance thresholds, and prioritization rules.
5. Build tables for **inherent risk** (pre-control) and **residual risk** (post-control) with owners, evidence, and deadlines.
6. Analyze core threats at minimum: bearer token leakage, wrong audience/scope, introspection fail-open, revoked caches, skipped sender bindings.
7. Link every risk to **mitigation, detection, tests, monitoring, and incident response**.
8. Understand limits of qualitative score multiplication and know when severe harm demands deeper review.

---

## 1. What Is a Risk Matrix — and What Is It Not?

A **risk matrix** is a tool for prioritizing **consequence-bearing scenarios** along two common axes:

- **Likelihood**: how plausible is a scenario within the current system context?
- **Impact**: if the scenario happens, how severe are confidentiality, integrity, availability, regulatory, and business consequences?

Using a 1–5 scale, a simple calculation is:

\[
R = L \times I
\]

For example: opaque access token leakage via logs with **L = 4**, **I = 5** gives an illustrative score of **20/25**, classified as *Critical* under the thresholds defined later.

**This is a qualitative prioritization model, not statistical probability.** A score of 20 does not mean an 80% chance of attack, nor is risk 10 necessarily “half” of risk 20 economically. The 1–5 scale is an organization-defined **ordinal scale**; multiplication helps teams discuss consistently rather than creating false precision.

### Three Mandatory Outputs

| Output | Question to Answer |
| --- | --- |
| **Risk register** | Which scenarios exist, who owns them, what scope, what evidence? |
| **Risk matrix** | Which scenarios fall into Low / Medium / High / Critical? |
| **Treatment plan** | Who does what, by when, how is effectiveness measured, who accepts residual risk? |

Merely coloring cells red **without owners, controls, and verification criteria** barely helps engineering teams reduce risk.

## 2. Defining System Scope Before Scoring

Let us use a running example system:

- **Authorization Server (AS)**: `https://auth.example.test`.
- **OAuth clients**: `inventory-worker-prod` and a user-authorized Web App.
- **Resource Servers**: Orders API, Billing API, Reports API.
- **Access tokens**: opaque, usually Bearer; mTLS/DPoP-bound tokens for sensitive workloads.
- **Introspection**: RS calls AS over TLS using registered credentials.
- **Token/grant store**: stores expiry, revoked state, issuer, client, subject, scope, audience.
- **Gateway, caches, logs, APM, SIEM**: supporting layers with distinct trust boundaries and access rights.

### 2.1. Data Flow and Trust Boundaries Diagram

```mermaid
flowchart LR
    CLIENT["OAuth Client / Workload"] -->|"1. Token request"| AS["Authorization Server"]
    AS -->|"2. Opaque token"| CLIENT
    CLIENT -->|"3. Access token"| GW["API Gateway / TLS Edge"]
    GW -->|"4. Trusted request context"| RS["Resource Server"]
    RS -->|"5. Introspection"| AS
    AS -->|"6. Token/grant state"| STORE[("Token / Grant Store")]
    AS -->|"7. active, scope, aud, exp, cnf"| RS
    RS -->|"8. Authorized operation"| DATA[("Business Data")]
    GW -. "Telemetry" .-> LOG[("Logs / Traces / SIEM")]
    RS -. "Telemetry" .-> LOG
    AS -. "Telemetry" .-> LOG
```

At every arrow, ask:

1. **Who can send data across this boundary?**
2. **What does the receiver verify before trusting?**
3. **If data is forged or lost, what is the impact?**
4. **If the component slows down or goes down, how does the system respond?**
5. **Are copies of credentials pushed to logs, queues, or third parties?**

### 2.2. What Is Out of Scope

Lesson examples focus primarily on **token security** and OAuth verification paths. Real systems still require separate threat models for SQL injection, supply chains, host compromise, secret management, phishing, and payment workflows. Whenever those alter token exposure likelihood or privilege abuse, bring them back into the matrix as **related attack paths**.

Never infer that “Opaque tokens protect all authentication concerns”. Opaque tokens solve token representation/verification; **they do not by themselves define full authorization, data protection, or intrusion detection**.

## 3. Assets to Protect

Every risk scenario must name **which asset is at risk**.

| ID | Asset | Why Is It Sensitive? | Typical Owner |
| --- | --- | --- | --- |
| A01 | Active opaque access token | Credential to access RS within granted rights | AS / OAuth client team |
| A02 | Refresh token and token family | Can mint fresh access tokens; separate lifetime | AS + client platform |
| A03 | OAuth client secret/private key | Can impersonate confidential client to request or manage tokens | Client platform / IAM |
| A04 | TLS private key / DPoP private key | Key possession proof for sender-constrained tokens | Workload / Device owner |
| A05 | RS introspection credential | Can call token status/metadata APIs | IAM / RS owner |
| A06 | Token and grant state store | Source determining active, expiry, revocation, client, subject | AS / Data platform |
| A07 | HMAC lookup keys, encryption keys, KMS | Protects lookup identifiers and stored data | Security / Key management |
| A08 | Scope, audience, issuer, subject, `cnf` | Claims/metadata used to check permissions and bindings | AS / RS |
| A09 | Orders/Billing/Reports data | Business assets tokens grant access to | Business data owner |
| A10 | Introspection availability | RS depends on AS on cache misses | SRE / IAM |
| A11 | Logs/traces/APM/SIEM | Can retain PII/credentials if poorly designed | Observability / Security |
| A12 | Audit results and incident evidence | Must be trustworthy for investigation, compliance, and response | Security Operations |

**Confidentiality, integrity, and availability are all assets.** A DoS'd introspection endpoint may leak zero tokens yet still knock critical APIs offline.

## 4. Threat Actors, Capabilities, and Assumptions

Likelihood cannot be scored meaningfully without knowing what attackers can do.

### 4.1. Example Actor Groups

| Actor | Practical Capabilities to Model |
| --- | --- |
| Unauthenticated Internet user | Sends requests, probes random tokens, creates load, alters headers/queries |
| Compromised OAuth client | Presents real tokens, mints new tokens within client rights |
| Holder of copied bearer token | Replays credential within active scope/audience |
| Holder of token **without** DPoP/mTLS key | Attempts downgrade or bypassing binding at gateway/RS |
| User with log read access | Extracts mis-logged tokens, metadata, or secrets |
| Over-privileged insider | Reads state store, alters policies, or forges audits if controls lack |
| Compromised internal service | Impersonates RS introspection caller or abuses internal trust |
| Unintentional fault sources | Misconfigured deploys, retry storms, replica lag, stale caches |
| Third-party telemetry/backups | Holds copies of data if exports are unbounded |

### 4.2. Testable Assumptions

Assumptions to write explicitly:

- **AS is configured from trusted sources**, never picking introspection URLs from user input.
- All token-carrying channels use TLS with proper peer verification.
- Access tokens are generated with high entropy from CSPRNGs, practically unpredictable.
- RS has a contract checking `active` and metadata; never infers grants from opaque strings.
- AS maintains authoritative revocation state and read paths meet published consistency.
- Service identities passed across gateways/service meshes **are authenticated**, never trusting public headers.
- Tokens in examples have finite lifetimes; refresh tokens follow distinct policies.

Every assumption needs an owner proving it through **configs, tests, or operational checks**. One wrong assumption can push many Likelihood scores up together.

## 5. How Does STRIDE Help Discover Threats?

**STRIDE** is a threat-category elicitation aid, not a risk-scoring formula.

| Category | Question for Opaque Tokens | Example Scenario |
| --- | --- | --- |
| **S — Spoofing** | Who can impersonate client/RS/issuer or token holder? | Exposed RS credential calls introspection unauthorized |
| **T — Tampering** | Which state can be altered or overwritten? | Revoked token resurrected via store rollback |
| **R — Repudiation** | Who can deny actions lacking reliable audits? | Logs lack request ID and actor, unable to prove revocation |
| **I — Information Disclosure** | Where can credentials/metadata leak? | Access token in `Authorization` header logged verbatim |
| **D — Denial of Service** | Can token verification be halted? | Token spraying causes cache misses, overloading AS |
| **E — Elevation of Privilege** | Can ungranted privileges be exceeded? | RS skips audience, scope, or object-level policies |

**A single scenario can span multiple STRIDE categories.** For example, attacking with a bearer token stolen from logs falls under *Information Disclosure* at exposure and *Spoofing/Elevation* at use. Risk registers should capture the **consequence chain** instead of duplicating risks needlessly.

## 6. Writing Well-Structured Risk Scenarios

A strong scenario follows:

```text
[Threat actor / nguồn lỗi]
  lợi dụng [điểm yếu + trust boundary]
  để thực hiện [sự kiện cụ thể]
  ảnh hưởng [tài sản + điều kiện]
  dẫn tới [tác động được mô tả rõ].
```

Weak example:

> Tokens can get hacked.

Sufficiently specific example:

> A log reader unauthorized to call Reports API notices the logger records full `Authorization: Bearer ...`. They copy an active opaque access token and present it to Reports API within its remaining lifetime, risking unauthorized reading of reports.

The second example clarifies:

- **Actor:** log reader outside API permissions.
- **Vulnerability:** raw bearer tokens in logs.
- **Boundary:** from RS protected request to centralized logs.
- **Asset:** access token and Reports data.
- **Precondition:** token is active, bearer, and holds permissions.
- **Consequence:** unauthorized access, potential data breach.
- **Mitigation:** log allowlist, revocation, narrow audience/scope, sender constraint when needed.
- **Evidence:** synthetic marker test stays out of logs, log RBAC, measured revocation propagation.

### 6.1. Distinguishing Vulnerability, Threat Event, and Risk

| Term | Example |
| --- | --- |
| **Vulnerability** | Logger serializes all request headers |
| **Threat event** | Active token exported into log store |
| **Risk scenario** | Log reader harvests token and uses it to call API |
| **Impact** | Data breach, business losses, and investigation costs |
| **Control** | Never log raw credentials; detect secret leaks; revoke |
| **Residual risk** | Token may still leak via client compromise or out-of-scope support artifacts |

Do not equate **a single logged secret line** with **all data stolen**. Likelihood and Impact must describe contextual consequences; even so, credential exposure still triggers incident response per policy.

## 7. Likelihood 1–5 Scale for OAuth Systems

This is an **illustrative rubric for team alignment**; calibrate by assets, industry, and review horizon. Never interpret it as absolute probability.

| L Score | Label | Reference Criteria |
| ---: | --- | --- |
| **1** | Very rare | Needs multiple unlikely conditions simultaneously; controls tested with steady evidence |
| **2** | Unlikely | Attack path exists yet requires relatively hard position/privileges/preconditions |
| **3** | Possible | Weakness matches architecture; some controls remain unverified |
| **4** | Likely | Clear exposure, many clients/components, history of bugs/incidents, or weak controls |
| **5** | Very frequent | Attack conditions are easily repeatable and ongoing or systemically observed |

### 7.1. Evidence Used to Score L

- Does the service have public ingress or sit on isolated networks?
- Does the actor need raw tokens, client secrets, or database admin privileges?
- Do tokens have strong entropy or predictable patterns?
- Are verification mechanisms **tested end-to-end** or unit-tested only?
- Have logs ever recorded credentials? What did recent secret scanners find?
- What is the measured cache revocation lag?
- Do AS/RS run multiple replicas with unproven consistency?
- Are there gateway bypass paths to RSs or header spoofing?
- Has this scenario caused incidents or near-misses here before?

**Never assign L=1 merely because “we use OAuth” or “opaque tokens are hard to read”.** Misconfigured RS validation can be quite likely even when tokens use a strong CSPRNG.

## 8. Impact 1–5 Scale and Harm Dimensions

Assess impact assuming **a successful attack scenario**, not based on whether an exception shows up in logs.

| I Score | Label | Illustrative Consequences |
| ---: | --- | --- |
| **1** | Negligible | Isolated test-environment glitch, no sensitive data or notable disruption |
| **2** | Minor | Non-critical feature degraded, few users, easy recovery |
| **3** | Moderate | Limited metadata leak or single-service outage affecting customers |
| **4** | Major | Sensitive data access, multi-system outage, or high remediation cost |
| **5** | Critical | Widespread privilege escalation, crown-jewel data breach, unauthorized financial actions, or large-scale auth compromise |

### 8.1. Do Not Look Only at Readable Data

Evaluate axes:

- **Confidentiality:** user/tenant data, tokens, private keys.
- **Integrity:** altering/deleting orders, payments, policies, grants, or revocation state.
- **Availability:** AS introspection outage preventing dependent APIs from verifying tokens.
- **Privacy/compliance:** PII exported to logs/vendors or improper retention.
- **Operational/reputation:** incident response, mass token revocation, trust loss, SLAs.

Organizations can take the **highest Impact across axes** or a risk-policy-defined formula, applied consistently.

### 8.2. Note on Catastrophic Yet Rare Impact

For example, **L=1, I=5 => score 5 (Medium)** under multiplication. Yet if the harm is accessing all payment data or compromising critical signing keys/secrets, teams need an explicit **escalation rule**: Impact 5 risks still require security owner review even when R is outside the red zone.

**Never let scores automatically hide catastrophic tail risks.**

## 9. Defining Risk Classification Thresholds

Choose thresholds upfront to avoid adjusting them for desired outcomes. Example:

| `L × I` Score | Band | Illustrative Minimum Action |
| ---: | --- | --- |
| **1–4** | Low | Owner monitors, retains evidence, reviews periodically |
| **5–9** | Medium | Add to mitigation backlog with owner/due date per policy |
| **10–16** | High | Prioritize remediation; require security review pre-release |
| **17–25** | Critical | Recommend blocking release/risk path; urgent fix or executive exception approval |

These thresholds **are not mandatory OAuth RFC, ISO, or NIST standards**. They are a **training model** for decision workflows. Organizations must define their own risk appetite, deadlines, authorities, and exception rules.

### 9.1. 5×5 Matrix

Columns are **Likelihood**, rows are **Impact**; cells show `score / band`.

| Impact ↓ / Likelihood → | **1** Very Rare | **2** Unlikely | **3** Possible | **4** Likely | **5** Very Frequent |
| --- | --- | --- | --- | --- | --- |
| **5 — Critical** | 5 / Medium | 10 / High | 15 / High | 20 / Critical | 25 / Critical |
| **4 — Major** | 4 / Low | 8 / Medium | 12 / High | 16 / High | 20 / Critical |
| **3 — Moderate** | 3 / Low | 6 / Medium | 9 / Medium | 12 / High | 15 / High |
| **2 — Minor** | 2 / Low | 4 / Low | 6 / Medium | 8 / Medium | 10 / High |
| **1 — Negligible** | 1 / Low | 2 / Low | 3 / Low | 4 / Low | 5 / Medium |

### 9.2. Formulas Are Not Evidence

Avoid making matrices “look safe” by:

- Lowering Likelihood **without tests, architectural changes, or deployment evidence**.
- Lowering Impact simply because alerts fire faster, even though data can leak immediately.
- Marking every outage Low merely because no tokens leaked directly.
- Scoring groups inconsistently without documenting rationale.
- Using low scores to rubber-stamp unreviewed Impact 5 flaws.

## 10. Inherent Risk vs. Residual Risk

**Inherent risk**: risk level before crediting proposed mitigations or in the described baseline state.

**Residual risk**: remaining risk **after concrete controls are deployed and verified**.

Between them sits the **treatment plan**:

```mermaid
flowchart LR
    S["Risk scenario có actor và hậu quả"] --> IN["Chấm L/I ban đầu"]
    IN --> CT["Chọn kiểm soát + owner + deadline"]
    CT --> EV["Triển khai, test, vận hành, evidence"]
    EV --> RE["Chấm lại L/I còn lại"]
    RE --> DEC{"Trong risk appetite?"}
    DEC -->|Có| MON["Theo dõi + review định kỳ"]
    DEC -->|Không| ACT["Giảm thêm / tránh / chuyển giao / quyết định ngoại lệ"]
    ACT --> CT
```

**Never score residual risk based on controls still sitting in the backlog.** If mTLS binding or fail-closed is not enabled in production, Likelihood cannot drop just because a ticket says “planned”.

### 10.1. Two-State Example

**Risk R07 — RS fails open on AS introspection timeout:**

- Baseline: middleware `catch` calls `next()`, passing requests to the handler.
- Inherent: `L=4, I=5, R=20` (**Critical**).
- Mitigation: return `503` on verification errors, bounded timeouts/circuit breakers, use cache only when unexpired, test AS outages.
- Evidence: CI tests, staging chaos runs, production config audits, and `verification_unavailable` monitoring.
- Assumed residual after verification: `L=1, I=5, R=5` (**Medium**, still requires Impact 5 review).

If only one instance is fixed while another gateway route still fails open, **you must not** drop the system-wide risk to L=1.

## 11. Reference Risk Matrix — Credential and Metadata Group

The table below is an **illustrative risk register** using the rubric in Sections 7–9. It **is not measurements from any real organization**. **Post-control** scores apply only once controls are deployed with passing evidence.

Abbreviations: **L/I/R** = Likelihood / Impact / Risk score. Each scenario has a stable ID linking issues, tests, and dashboards.

| ID | Risk Scenario | Pre-Control | Key Controls | Assumed Post-Control |
| --- | --- | --- | --- | --- |
| **R01** | Bearer access token logged in raw Authorization, log reader reuses it | 4/5/**20 Critical** | Logging allowlists, redaction, log RBAC, incident revocation | 2/5/**10 High** |
| **R02** | Access token in URL/query stored in proxy logs or browser history | 3/4/**12 High** | Accept `Authorization` header only, sanitize URLs, ingress tests | 1/4/**4 Low** |
| **R03** | Predictable access token due to weak RNG/entropy | 2/5/**10 High** | CSPRNG, code review, regression tests, revoke weak tokens | 1/5/**5 Medium** |
| **R04** | Refresh token leaked, attacker requests fresh access tokens | 4/5/**20 Critical** | Client storage, rotation/reuse detection, sender constraints per profile, revocation | 2/5/**10 High** |
| **R05** | Client secret/private key leaked in CI/APM/support bundle | 4/5/**20 Critical** | Secret manager, redaction, rotation, least privilege, access audits | 2/5/**10 High** |
| **R06** | RS introspection credential leaked, token metadata queried unauthorized | 3/4/**12 High** | Strong RS caller auth, introspection authz, rate limits, data minimization | 1/4/**4 Low** |
| **R07** | AS returns excessive PII introspection metadata to under-privileged caller | 4/4/**16 High** | Per-caller metadata policy, minimization, contract tests | 2/3/**6 Medium** |
| **R08** | Token state/backup stores raw bearer tokens read by unauthorized party | 3/5/**15 High** | HMAC lookup IDs, encryption, RBAC, backup access controls | 1/5/**5 Medium** |

### Interpreting R01: Why Is Residual Still High?

Even with solid redaction, leaks can occur via crash dumps, HARs, browser extensions, or third-party services. If a token leaks, **Impact can still be 5**, so controls curb Likelihood without erasing Impact. Sender-constrained tokens, short TTLs, narrow audiences, and object authorization can push risk lower.

### Interpreting R03: Weak Entropy Is Not Fixed by Caching

If an AS previously issued predictable tokens, adding rate limits only slows guessing attempts. **Stop minting weak tokens, revoke or expire them on schedule, and reissue with strong randomness**. Never treat “looks random” as proof of entropy.

## 12. Reference Risk Matrix — Verification and Authorization Group

| ID | Risk Scenario | Pre-Control | Key Controls | Assumed Post-Control |
| --- | --- | --- | --- | --- |
| **R09** | RS treats HTTP 200 introspection as valid token, ignoring `active:false` | 3/5/**15 High** | Schema validation, enforce `active===true`, negative tests | 1/5/**5 Medium** |
| **R10** | RS fails open on AS timeout/5xx or expired cache | 4/5/**20 Critical** | Fail closed, bounded cache, circuit breakers, chaos tests | 1/5/**5 Medium** |
| **R11** | RS skips audience, Billing token accepted at Orders | 3/5/**15 High** | Per-RS audience/resource checks, issuer binding | 1/5/**5 Medium** |
| **R12** | RS checks scope by substring, granting unissued `write` | 3/5/**15 High** | Exact token-list scope parsing, route policy tests | 1/5/**5 Medium** |
| **R13** | BOLA/IDOR: token has read scope yet reads another tenant's object | 4/5/**20 Critical** | Object/tenant authorization in handlers/queries, contract tests | 2/4/**8 Medium** |
| **R14** | Client spoofs `sub/client_id/issuer` headers, RS builds wrong principal | 3/5/**15 High** | Build principals strictly from trusted AS results, gateway sanitization | 1/5/**5 Medium** |
| **R15** | RS accepts attacker-supplied introspection URL and leaks token externally | 3/5/**15 High** | Trusted issuer config, TLS peer validation, SSRF controls | 1/5/**5 Medium** |
| **R16** | Active token yet RS skips expiry/`nbf` checks or misuses units | 3/5/**15 High** | Boundary tests, Unix seconds vs. ms, cache TTL bounded by `exp` | 1/5/**5 Medium** |

### Distinguishing R11, R12, and R13

- **Audience**: for **which Resource Server** was the token issued?
- **Scope**: **which operation classes** is the token granted?
- **Object/tenant authorization**: does the principal hold rights over **this specific business record**?

A token with `aud=orders-api`, `scope=orders:read` still does not let User A read User B's order. **Never collapse these three checks into one “authorization OK” box** without testing each separately.

### R15 Is More Than Ordinary SSRF

If an RS pulls the introspection URL from a token, untrusted `iss`, or client header, an attacker can force the RS to **send raw opaque tokens and caller credentials** to an attacker endpoint. That is both SSRF and **credential exfiltration**. Select endpoints solely from authoritative config rather than trying to “introspect all issuers” to see which accepts a token.

## 13. Reference Risk Matrix — State, Cache, and Rotation Group

| ID | Risk Scenario | Pre-Control | Key Controls | Assumed Post-Control |
| --- | --- | --- | --- | --- |
| **R17** | RS holds cached `active:true` past `exp` or policy limit | 3/5/**15 High** | TTL ≤ remaining lifetime; never use stale expired caches | 1/5/**5 Medium** |
| **R18** | Revoked token remains accepted by RS until positive cache expires | 4/4/**16 High** | Short TTL, invalidation, measure end-to-end revoke lag | 2/4/**8 Medium** |
| **R19** | AS replica returns `active:true` for primary-revoked token | 3/5/**15 High** | Read consistency, version/tombstone, propagation monitoring | 2/5/**10 High** |
| **R20** | Newly issued token returns `active:false` from read-after-write lag | 3/3/**9 Medium** | Issuance commit barrier, read-your-writes, bounded negative cache | 1/3/**3 Low** |
| **R21** | Token store rollback using old snapshot resurrects revoked tokens | 3/5/**15 High** | Writer fencing, CDC barriers, state versions, failback rules | 1/5/**5 Medium** |
| **R22** | Rotate HMAC lookup key and retire old key while tokens stay unexpired | 3/3/**9 Medium** | Dual-read keyring, account for refresh lifetime, rollback tests | 1/3/**3 Low** |
| **R23** | Refresh token revoked yet AS/RS leave same-grant access tokens active off-policy | 3/4/**12 High** | Cascade contracts, RFC 7009 tests, cache invalidation | 2/4/**8 Medium** |
| **R24** | Token record cleanup used as “expiry check”; lingering rows stay active past expiry | 3/5/**15 High** | Evaluate `expires_at` on every read, test pre-cleanup | 1/5/**5 Medium** |

### R18 and R19 Must Be Evaluated Separately

Revocation lag can span multiple layers:

```text
AS commit revoke
   -> AS replica / AS internal cache
   -> RS introspection cache
   -> API request enforcement
```

Cutting RS cache TTL from 30 seconds to 5 seconds will not hit targets if **AS replicas stay stale for 2 minutes**. Verify convergence across all state sources rather than guessing from one cache knob.

### R22: Availability Risk Differs from Privilege Escalation

Retiring an old HMAC lookup key too early causes unexpired tokens to become **false inactive**—primarily an **availability** impact. Do not misclassify it as guaranteed data leakage. Conversely, **falling back to an old state store** to rescue availability can trigger R21, resurrecting revoked tokens with severe **integrity/confidentiality** impact.

## 14. Reference Risk Matrix — Sender Binding and Anti-Replay Group

| ID | Risk Scenario | Pre-Control | Key Controls | Assumed Post-Control |
| --- | --- | --- | --- | --- |
| **R25** | Gateway trusts client-declared `X-Client-Cert`, skipping mTLS peer verification | 3/5/**15 High** | Trusted TLS terminator, sanitize headers, block direct backend | 1/5/**5 Medium** |
| **R26** | RS passes DPoP/mTLS-bound token as Bearer when `cnf` or proof is absent | 3/5/**15 High** | Strict sender-bound route policy, contract + downgrade tests | 1/5/**5 Medium** |
| **R27** | DPoP proof replayed due to missing/non-atomic `jti` cache across RS nodes | 3/5/**15 High** | `jti` replay checks, atomic store, nonce/window, concurrency tests | 1/5/**5 Medium** |
| **R28** | Validly signed DPoP proof with wrong `ath`/`htm`/`htu` is accepted | 3/5/**15 High** | Verify signature + claims + access-token hash + trusted URI | 1/5/**5 Medium** |
| **R29** | Sender private key exposed alongside access token; attacker satisfies binding | 2/5/**10 High** | Protected key storage, rapid revoke/rotation, scope/aud controls | 1/5/**5 Medium** |
| **R30** | Side-effecting API re-executes even though every DPoP proof is freshly valid | 3/4/**12 High** | Idempotency keys/transaction semantics, business replay tests | 1/4/**4 Low** |

### Special Note on R26

If an endpoint mandates bound tokens yet implementation writes:

```typescript
// SAI: cnf thiếu thì cho qua như bearer.
if (introspection.cnf) {
  verifySenderBinding();
}
return businessHandler();
```

all proof-of-possession anti-replay value is neutralized. Better:

```text
if endpoint.requires_sender_bound_token:
    require introspection active=true
    require correct binding metadata
    require verified proof/certificate for THIS request
    otherwise DENY
```

### R27 Cannot Be Fixed by Rate Limiting Alone

An attacker replaying the same DPoP proof **twice** easily stays below a 100 req/min quota. Stopping replay requires checking **`jti` has not been seen within the right time domain**, atomically across instances. Rate limiting cuts volume; **it never replaces proof replay detection**.

## 15. Reference Risk Matrix — Availability and Operations Group

| ID | Risk Scenario | Pre-Control | Key Controls | Assumed Post-Control |
| --- | --- | --- | --- | --- |
| **R31** | Token spraying makes every request an introspection cache miss, exhausting AS | 5/4/**20 Critical** | Pre-auth budgets, per-RS fair share, concurrency caps, cache/single-flight | 3/3/**9 Medium** |
| **R32** | Retry storm when AS slows disrupts Billing/Orders/Reports verification | 4/4/**16 High** | Bounded retries/backoff, circuit breakers, capacity isolation | 2/3/**6 Medium** |
| **R33** | Per-junk-token negative cache grows unboundedly, exhausting RS/Redis RAM | 4/4/**16 High** | Size bounds, short TTL/eviction, pre-auth throttling | 2/3/**6 Medium** |
| **R34** | Telemetry vendor receives tokens/PII outside permitted data zones | 3/4/**12 High** | Source allowlists, collector redaction, vendor DPA/RBAC/retention | 2/3/**6 Medium** |
| **R35** | Revocation endpoint lets caller A revoke client B's tokens | 3/4/**12 High** | Client authentication **and** revocation authorization | 1/4/**4 Low** |
| **R36** | Audits omit actor/checkpoint/decision, unable to prove revocation timing | 3/3/**9 Medium** | Structured audits, protected event pipelines, correlation IDs | 1/3/**3 Low** |

Tables R01–R36 illustrate **36 typical scenarios**, not an exhaustive checklist for every OAuth deployment. Priorities and scores must be **re-scored on the live system** once exposure, grants, business assets, sender-constrained profiles, outage tolerance, and control evidence are known.

## 16. Choosing Controls by Type: Preventive, Detective, Corrective

Never treat all controls as having identical effects.

| Type | Example in Opaque Tokens | Primary Effect |
| --- | --- | --- |
| **Preventive** | Scope/audience validation, fail-closed introspection, gateway TLS auth | Reduces likelihood of scenario succeeding |
| **Detective** | Secret log scanning, `invalid_token` metrics, DPoP replay alerts | Detects indicators or incidents |
| **Corrective** | Revoke access/refresh tokens, rotate client credentials, invalidate caches | Stops/limits post-incident impact |
| **Compensating** | Short TTLs, route isolation, narrow token audiences during remediation | Limits blast radius while primary controls are incomplete |
| **Resilience** | HA AS, timeouts, circuit breakers, fair-share quotas | Reduces availability impact without opening access |
| **Governance** | Risk owners, reviews, exception expiries, audit trails | Ensures controls stay maintained and decisions accountable |

### 16.1. Defense in Depth for Bearer Token Exposure

```mermaid
flowchart TD
    A["Bearer token bị lộ"] --> B{"Token còn active?"}
    B -->|Không| STOP["RS từ chối"]
    B -->|Có| C{"Đúng issuer/audience?"}
    C -->|Không| STOP
    C -->|Có| D{"Scope đủ?"}
    D -->|Không| STOP
    D -->|Có| E{"Sender proof nếu profile yêu cầu?"}
    E -->|Không| STOP
    E -->|Có| F{"Quyền object/tenant?"}
    F -->|Không| STOP
    F -->|Có| G["Có thể xảy ra truy cập trong quyền token"]
```

These checks **do not erase the token exposure**; they bound its abuse paths. If the token is plain Bearer, the sender-proof branch **adds no requirement**, letting an attacker holding the token proceed if remaining checks pass.

### 16.2. Distinguishing “Installed” vs. “Effective” Controls

If a gateway configures `strip Authorization from logs` while the downstream APM still captures `req.headers`, **control R01 is incomplete**.

If an RS holds a 10-second cache TTL while AS introspection reads a 90-second stale replica, **revocation lag control fails**.

If pods keep per-pod DPoP `jti` caches without cross-pod sync, **multi-replica replay protection is unproven**.

## 17. Assigning Owners, Deadlines, and Treatment Options

A matrix gains value only when each risk scenario has an **accountable owner** and treatment decision.

### 17.1. Roles to Distinguish

- **Risk owner:** accountable for outcomes and deciding risk status.
- **Control owner:** team implementing one or more controls (IAM, RS, Gateway, SRE, Security).
- **Business/data owner:** evaluates data and business impact.
- **Security reviewer:** validates threat assumptions, tests, and exceptions.
- **Incident commander/SOC:** handles incidents once triggered.

One risk owner may coordinate several control owners. Never let risks drop “between teams” with no owner.

### 17.2. Four Treatment Strategies

| Strategy | Meaning | Example |
| --- | --- | --- |
| **Mitigate** | Add controls to reduce Likelihood/Impact | Add fail-closed introspection and tests |
| **Avoid** | Remove the risky feature/attack vector | Stop passing access tokens in URL queries |
| **Transfer/share** | Contractually shift portion of loss/responsibility | Managed service with SLA or appropriate insurance |
| **Accept** | Authorized level accepts bounded residual risk | Temporarily accept measured revocation lag on low-risk routes |

**Transferring does not make threats disappear**, and vendor contracts do not replace technical verification. **Accepting** is not “forgetting”: it needs an expiry, approver, evidence, and review triggers.

### 17.3. Illustrative Escalation Rules

- **Critical:** block shipping new risk paths by default; risk owner and security leadership decide.
- **High:** requires mitigation and documented review/exception prior to rollout.
- **Medium:** manage through time-bound backlog and track effectiveness.
- **Low:** responsibly accept and review periodically.
- **Impact 5:** requires review even if total score lands in Medium.

SLAs like “within 24 hours” or “within one sprint” are not OAuth standards. When organizations set deadlines, factor in **both risk severity and realistic engineering capacity**.

## 18. Reusable Project Risk Register Template

A complete record might look like:

```yaml
risk_id: R10
title: "Introspection fail-open khi AS unavailable"
system: "Orders Resource Server"
asset_ids: ["A01", "A09", "A10"]
threat_actor: "Internet attacker hoặc lỗi hạ tầng"
trust_boundary: "Resource Server -> Authorization Server"
scenario: >-
  RS không nhận được trạng thái token từ AS và middleware
  vẫn cho request vào business handler.
preconditions:
  - "Đường xử lý exception trả next()/allow khi timeout"
  - "Không có introspection cache còn hạn"
impact_description: >-
  Request không được xác minh có thể được xử lý,
  dẫn tới truy cập trái phép hoặc sửa dữ liệu.
inherent:
  likelihood: 4
  impact: 5
  score: 20
  band: "Rất cao"
treatment:
  strategy: "mitigate"
  controls:
    - "Không cấp quyền khi verification unavailable"
    - "Cache chỉ dùng trong TTL/exp được phép"
    - "Timeout + circuit breaker + bounded retry"
    - "Fault-injection tests với AS outage"
  control_owner: "Orders API team"
  due_date: "YYYY-MM-DD"
evidence:
  - "CI test ID THREAT-R10-FAIL-CLOSED"
  - "Staging chaos experiment run ID"
residual_target:
  likelihood: 1
  impact: 5
  score: 5
  band: "Trung bình"
status: "verification_pending"
risk_owner: "Orders service owner"
security_reviewer: "Security Engineering"
last_reviewed: "YYYY-MM-DD"
review_trigger:
  - "AS failover/routing thay đổi"
  - "Introspection cache policy thay đổi"
  - "Lỗi fail-open/incident mới"
```

**This is example content inside Markdown**, neither a mandatory schema nor a lesson metadata YAML file. Dates/owners/evidence must be replaced with real records when used.

### 18.1. Why `residual_target` Instead of `residual_actual`?

Before tests pass, you can only state a **residual target**. Only after implementation and verification can you set `residual_actual` backed by evidence.

A field such as `status: verification_pending` keeps dashboards from prematurely treating targets as production-reduced risk.

## 19. Process for Building a Matrix from an Architecture Diagram

### Step A — Lock Down Context and Assets

Identify issuers, token types, OAuth flows, RS audiences, AS/RS endpoints, trust zones, data classes, logging sinks, storage dependencies, and operational accounts.

### Step B — Map Flows and Trust Boundaries

Draw more than boxes for servers; draw **credential-carrying data**:

- `Authorization: Bearer ...` from client to RS.
- `token=...` in introspection form body from RS to AS.
- RS client authentication secret/mTLS/private-key assertion at AS.
- `active, aud, scope, exp, cnf` from AS back to RS.
- Token/grant state and revoke events across stores/replicas/caches.
- Logs, traces, APM, backups, and support artifacts.

### Step C — Use STRIDE and OAuth Checklists to Generate Scenarios

Every boundary gets at least one question on **spoofing, tampering, disclosure, denial of service, or elevation of privilege**.

### Step D — Assign L/I with Rationale and Confidence

Record:

- Evidence supporting Likelihood.
- Conditions increasing or decreasing Impact.
- Unknowns: “Haven't checked whether CDN WAF logs capture Authorization”.
- Owner tasked with gathering evidence.

Never score L low simply due to missing information. If evidence is lacking, mark **low confidence** and assign a verification task; prioritize by Impact first.

### Step E — Attach Controls, Tests, and Signals

For example: R26 “RS downgrades DPoP token” → strict route profile + E2E request sending `Bearer` instead of DPoP + monitoring `missing_binding`.

### Step F — Score Residual After Proving Controls

Recompute Likelihood/Impact, record evidence and review date. If residual remains outside appetite, add controls or escalate an exception.

### Step G — Track System Changes

Never freeze the threat model when adding RSs, changing issuers, swapping gateways, altering TTLs, or opening new telemetry exports.

## 20. Control Matrix Mapped Directly to Tests

Every risk ID should tie to **at least one automated test or validation procedure** and suitable monitoring.

| Risk ID | Control to Prove | Executable Test | Monitoring |
| --- | --- | --- | --- |
| R01 | No credential logging | Pass synthetic token marker across RS/proxy/APM and scan for copies | Secret leak detection, export audits |
| R03 | Unpredictable tokens | RNG code review + entropy contract check and safe sampling | Token issuance anomalies |
| R06 | Introspection callers restricted | Unauthorized caller receives no token metadata | Invalid caller/403 counters |
| R09 | Enforce `active===true` | HTTP 200 + `{"active":false}` must reject | Invalid-token/active-false rate |
| R10 | No fail-open | Fault-inject AS timeout, cache expired; assert business handler skipped | Verification unavailable, 503 |
| R11 | Right audience | Token with `aud=billing-api` sent to Orders | Wrong-audience reason |
| R12 | Exact scope | `orders:reader` cannot act as `orders:read` | Insufficient-scope |
| R13 | Object/tenant policy | Tenant A user/client requests Tenant B object | Authorization denied |
| R15 | Trusted introspection endpoint | Send user-controlled URL/`iss` and prove RS makes no call | Unexpected egress, SSRF alerts |
| R17 | Cache TTL ≤ `exp` | Token has 3s left, cache max 30s; assert TTL ≤ 3s | Cache TTL/expiry violations |
| R18 | Bounded revoke lag | Revoke test token, measure until final accepted request | Revocation enforcement lag |
| R19 | Consistent AS replica state | Revoke on primary, introspect across all regions | Replica stale responses |
| R21 | Rollback does not resurrect | Revoke post-snapshot, test failback, assert inactive | State-version mismatches |
| R25 | Gateway ignores fake cert headers | Client cert B + `X-Client-Cert=A` | TLS binding mismatches |
| R26 | No DPoP/mTLS downgrade | `active:true` lacking `cnf`/proof must reject | Missing-binding |
| R27 | DPoP proof replay blocked | Same `jti` concurrently on two replicas | Replay rejected / store errors |
| R28 | Exact `ath/htu/htm` | Validly signed proof for wrong token/URL/method | Proof-claim mismatches |
| R31 | AS protected on cache misses | Load-test junk tokens with quotas/concurrency | Introspection p99, 429, inflight |
| R35 | Cannot revoke others' tokens | Auth client A sends client B token to revocation | Authorization denied/anomalies |

**Tests failing for the wrong reason prove nothing.** To test wrong audience, keep the token active with valid scope and binding; if the test fails because the token expired, audience validation remains unproven.

## 21. How to Verify Risk R10: Introspection Fail-Open

This risk is severe because it can nullify all RS-side OAuth checks.

### 21.1. Valid HTTP Exchange

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <RESOURCE_SERVER_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<FORM_ENCODED_OPAQUE_TOKEN>&token_type_hint=access_token
```

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1893456900
}
```

The RS proceeds only when the response came from a trusted AS, `active` is strict boolean, policy metadata is valid, and cache has not expired.

### 21.2. Introspection Error Matrix

| Scenario | Token State Conclusion | RS Behavior |
| --- | --- | --- |
| `active:true`, authorized, fresh cache/response | Verified active | Proceed to object/tenant checks |
| `active:false` | Verified inactive | Reject, typically 401 |
| HTTP 200 missing `active` | Invalid protocol evidence | Deny access |
| String `active:"true"` | Invalid protocol evidence | Deny access |
| AS timeout, cache expired | Unknown/unavailable | Deny access; possibly 503 |
| AS HTTP 429 | Throttled, no token conclusion | Deny access; bound retries |
| AS HTTP 5xx | Unavailable | Deny access |
| Cached active with past `exp` | Expired evidence | Deny access |
| AS returns active token with wrong issuer/aud | Wrong context | Deny access |
| Bad DPoP proof despite active token | Binding failed | Deny access |

**Never treat introspection HTTP 200 as token active**, and never fake `active:true` when the AS connection fails.

### 21.3. Verification via Pseudocode

```typescript
type IntrospectionResult =
  | { kind: "active"; audience: string[]; scope: string[]; exp?: number }
  | { kind: "inactive" }
  | { kind: "unavailable"; reason: "timeout" | "http_5xx" | "throttled" }
  | { kind: "invalid_response" };

function canProceedToAuthorization(result: IntrospectionResult): boolean {
  // Đây mới là điều kiện cần, chưa phải quyền gọi API hoàn chỉnh.
  return result.kind === "active";
}
```

For `kind==="active"`, the RS must still verify issuer context, audience, scope, expiry, sender binding, and object/tenant permissions. **This pseudocode is not production middleware.**

### 21.4. Evidence Needed to Lower Residual

- Unit tests for `active:false`, missing or wrong-typed `active`.
- Integration tests for AS timeout/HTTP 429/5xx.
- Tests for expired cache and expired tokens.
- Tests proving gateway routes cannot drop authentication middleware.
- Staging chaos tests hitting production-like paths.
- Production dashboards separating `invalid_token` from `verification_unavailable`.

## 22. How to Verify Risks R18–R19: Revocation and Stale State

Suppose opaque token `T` is issued at 10:00, expiring at 10:15. RS caches `active:true` for 20 seconds; AS reads a replica for introspection.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant RS as Resource Server
    participant AS as Authorization Server
    participant P as Token primary
    participant R as State replica

    C->>RS: Request token T
    RS->>AS: Introspection T
    AS->>R: Read token state
    R-->>AS: active=true
    AS-->>RS: active=true
    Note over RS: Cache active theo TTL
    C->>AS: Revoke T theo quyền
    AS->>P: Commit revoked=true
    P-->>AS: Commit OK
    AS-->>C: 200 OK
    Note over P,R: Replica cần hội tụ
    C->>RS: Request lại với T
    Note over RS: Có thể còn cache active
    RS->>AS: Introspect khi cache hết hạn
    AS->>R: Read token state
    R-->>AS: Revocation có thể chưa tới
    AS-->>RS: Rủi ro trả stale active
```

### 22.1. Measuring the Right Quantity

**Revocation enforcement lag** should be defined as the interval between:

1. **The authoritative moment** the AS commits revocation; and
2. **The moment all tested request paths stop accepting the token**.

Merely timing “`POST /revoke` returned 200 in 40 ms” **does not prove** RSs stop accepting the token in 40 ms.

### 22.2. Mandatory Test Scenarios

- Revoke on primary, introspect across every AS region.
- Cache active before revoke; verify exact TTL expiry timing.
- Cache TTL never exceeds `exp` when supplied by AS.
- Dropped or reordered invalidation events.
- Failover to an old replica must never resurrect revoked tokens.
- AS outage post-revocation: RS never uses expired cache entries.
- Grant revoked: related access tokens handled per contract.
- Refresh token revoked: RFC 7009 cascade policy tested in practice.

### 22.3. When Residual Remains High

If measurements show AS replicas can lag beyond the threshold required for Billing API, **do not drop L based solely on RS cache TTL**. Remediation may include primary/quorum reads, guaranteed invalidation, grant-epoch markers, or bypassing stale caches on sensitive routes; measure latency and availability for every option.

## 23. Verifying R25–R28: Sender Constraints and Replay

If a token is **plain Bearer**, a copy of the token string usually suffices to attempt presentation at the RS. When impact of token exposure must be reduced, **sender-constrained access tokens** can be used.

### 23.1. mTLS Certificate-Bound Tokens — RFC 8705

The AS may return:

```json
{
  "active": true,
  "aud": ["billing-api"],
  "scope": "payments:read",
  "cnf": {
    "x5t#S256": "BASE64URL_SHA256_OF_DER_CLIENT_CERT"
  }
}
```

The RS must verify `x5t#S256` matches the mTLS-authenticated client's **DER X.509 leaf certificate**. Never trust `X-Client-Cert` sent by public clients.

Tests:

1. Token bound to cert A, request with cert A → passes binding.
2. Token bound to cert A, request with cert B → rejected.
3. Token bound to cert A, no cert → rejected.
4. Spoofed header cert A with TLS peer B → rejected.
5. AS uses mTLS only for client authentication while token **lacks** binding metadata → binding-required route must reject.

**mTLS client authentication at the AS does not automatically make tokens certificate-bound at the RS.**

### 23.2. DPoP-Bound Tokens — RFC 9449

The AS may return `cnf.jkt`, an **RFC 7638 JWK thumbprint**. The RS checks:

- DPoP proof signature using the public JWK.
- `cnf.jkt` matches the key's thumbprint.
- `htm`, `htu` match HTTP method/URI.
- `iat` falls within the accepted time window.
- `jti` has not been reused within the anti-replay domain.
- `ath` matches the access token presented at the resource endpoint.
- Nonce if required.

An easily missed test: **the same DPoP proof sent concurrently to two RS replicas**. If each instance maintains an unsynchronized per-pod `jti` cache, both may accept the proof. Atomicity or equivalent replay detection contracts are required.

### 23.3. Never Assume Sender Constraints Eliminate All Risks

If attackers steal **both the access token and private key**, sender constraints alone no longer stop them. Expiry, revocation, audience, scope, and object permissions must still be enforced.

## 24. Availability Risks: Bounding Verification Load Without Opening Access

Opaque tokens keep authoritative control at the AS yet create an introspection dependency on cache misses.

### 24.1. One External Request Can Trigger Heavy Internal Work

```text
HTTP request (token ngẫu nhiên)
  -> Gateway parse request
  -> RS introspection cache miss
  -> AS client auth / authorization
  -> Token store lookup
  -> Grant/policy lookup
  -> Introspection response
```

If an attacker rotates random tokens on every request, cache hit rates collapse and the AS can be DoS'd without guessing a single valid token.

### 24.2. Control Layers

| Layer | Mechanism | Limitation |
| --- | --- | --- |
| Gateway | Pre-auth rate limits, header size bounds, WAF signals | IP-based limits risk false positives |
| RS | Validation budgets, concurrency caps, single-flight | Single-flight does not help distinct random tokens |
| AS | Caller authentication, per-RS-caller quotas, fair-share | Overly tight quotas can block valid clients |
| Token store | Indexed/HMAC lookups, DB pool bounds, HA | Stale replicas can affect correctness |
| Client | Bounded retries, exponential backoff/jitter | Must never retry infinitely |
| Cache | Appropriate introspection TTL, bounded negative cache | Stale data delays revocation |

**If the AS is throttled or times out, the RS must never “temporarily allow through to protect SLOs”.** Failing closed can cause business outages, yet is a security trade-off that must be evaluated explicitly. Any degraded mode must preserve full validation from unexpired caches and policies.

## 25. Log, PII, and Telemetry Access Risks

Token copies travel further than API paths:

```text
Application logs
  -> agent / collector
  -> SIEM / APM / searchable index
  -> dashboard / support export
  -> archive / backups / vendor
```

### 25.1. Minimum Controls

- **Structured logging allowlists at the source**; never serialize `req.headers`, `req.body`, or full HTTP error objects.
- Never log `Authorization`, `access_token`, `refresh_token`, `client_secret`, raw introspection `token`, or private keys.
- Log route templates instead of URLs/queries that could hold credentials.
- Configure redaction at gateways and collectors as a **second safety net**.
- Log RBAC, export/retention controls, protect backups and third-party APMs.
- Use synthetic token marker tests to catch data leaking through pipelines.
- On token leaks, **revoke/rotate credentials and scrub log copies** as two independent streams.

### 25.2. Safe Audits

```json
{
  "event": "oauth.validation_denied",
  "request_id": "req-214",
  "service": "orders-api",
  "route": "GET /v1/orders/{id}",
  "reason": "wrong_audience",
  "status_code": 401
}
```

Never put raw tokens or HMAC token fingerprints into high-cardinality metric labels. If token correlation is required for investigations, use restricted-access audit IDs or separately keyed HMAC fingerprints with bounded retention.

## 26. How Does a Risk Matrix Differ from a Vulnerability Scan?

A vulnerability scanner can spot:

- Dependencies with published CVEs.
- Outdated container images.
- Misconfigured HTTP headers or TLS.
- Secrets committed to repositories.

Yet key OAuth risks are **logic flaws**, such as:

- RS treating `active:false` as valid because introspection returned HTTP 200.
- RS skipping audience checks.
- Resource handlers checking scope while skipping object/tenant policies.
- Gateways trusting spoofed certificate headers.
- AS revoking while replicas keep returning active and RS caches prolong it.
- RS failing open on introspection timeouts.

These defects require **threat modeling, contract tests, and integration/chaos tests**; vulnerability scanners cannot reliably catch them.

**Threat modeling does not replace pentesting; pentesting does not replace continuous risk management.** They complement each other and produce different kinds of evidence.

## 27. Illustrative TypeScript Scoring Example

If an organization wants to classify reviewer-entered ratings automatically, it can use a pure function:

```typescript
type Score = 1 | 2 | 3 | 4 | 5;
type Band = "low" | "medium" | "high" | "critical";

type RiskAssessment = {
  likelihood: Score;
  impact: Score;
  score: number;
  band: Band;
  requiresImpactEscalation: boolean;
};

function classifyRisk(likelihood: Score, impact: Score): RiskAssessment {
  const valid = (n: number): n is Score =>
    Number.isInteger(n) && n >= 1 && n <= 5;

  if (!valid(likelihood) || !valid(impact)) {
    throw new Error("Risk scale must be an integer from 1 to 5");
  }

  const score = likelihood * impact;
  const band: Band =
    score >= 17 ? "critical" :
    score >= 10 ? "high" :
    score >= 5 ? "medium" : "low";

  return {
    likelihood,
    impact,
    score,
    band,
    // Policy minh họa: mọi Impact 5 đều cần security review.
    requiresImpactEscalation: impact === 5
  };
}
```

Using it with R10:

```typescript
const before = classifyRisk(4, 5);
// {likelihood:4, impact:5, score:20, band:"critical", ...}

const afterTarget = classifyRisk(1, 5);
// {likelihood:1, impact:5, score:5, band:"medium",
//  requiresImpactEscalation:true}
```

The function **does not determine Likelihood or Impact itself**, run security tests, or confirm residual risk. It computes solely per the **team-approved rubric**. Store reviewer, methodology, rubric version, and evidence in the risk register.

### 27.1. Testing Rubric Consistency

```typescript
import { describe, expect, it } from "vitest";

describe("qualitative risk matrix", () => {
  it("marks a 4x5 scenario critical", () => {
    expect(classifyRisk(4, 5).band).toBe("critical");
  });

  it("marks 3x5 high", () => {
    expect(classifyRisk(3, 5).score).toBe(15);
    expect(classifyRisk(3, 5).band).toBe("high");
  });

  it("escalates impact 5 even when product is medium", () => {
    const r = classifyRisk(1, 5);
    expect(r.band).toBe("medium");
    expect(r.requiresImpactEscalation).toBe(true);
  });

  it("rejects an input outside the agreed range at runtime", () => {
    expect(() => classifyRisk(0 as Score, 5)).toThrow();
  });
});
```

This snippet is a standalone example; do not adopt it in any project without confirming that project's risk-assessment policy.

## 28. Tracking Confidence and Uncertainty Instead of Faking Precision

Two risks scoring 15 can differ sharply in evidence reliability:

| Risk | Score | Confidence | Example Evidence |
| --- | ---: | --- | --- |
| R09: misreading `active` | 15 | High | Unit/integration tests caught broken code |
| R19: stale replica post-revocation | 15 | Medium | Measured only single-region staging, no multi-region chaos |
| R08: raw tokens in backups | 15 | Low | Backup/vendor export procedures not yet audited |

Add tracking fields:

```yaml
assessment_confidence: "low"
unverified_assumptions:
  - "Chưa kiểm tra APM có bắt Authorization header không"
  - "Chưa đo propagation lag khi primary failover"
next_evidence:
  owner: "SRE / Security Engineering"
  method: "Staging probe và configuration review"
  due_date: "YYYY-MM-DD"
```

When confidence is low and Impact is high, prioritize **gathering evidence** rather than lowering scores. If a boundary's safety is unknown, **unknown does not mean safe**.

## 29. Turning the Matrix into a Weekly/Sprint Action Plan

A concise treatment plan table:

| Risk | Priority | Verifiable Work | Illustrative Owner | Done Criteria |
| --- | --- | --- | --- | --- |
| R10 | Critical | Fix fail-open + fault-injection tests | Orders API team | AS timeout never reaches handler |
| R01 | Critical | Remove raw header logs, audit APM & log archives | Observability/IAM | Synthetic marker token absent from logs |
| R13 | Critical | Object/tenant checks on query APIs | Business API team | Cross-tenant tests all reject |
| R19 | High | Improve replica consistency for revocation | AS/Data/SRE | Meets multi-region revoke lag contract |
| R26 | High | Enforce sender-bound policy, block downgrades | IAM/RS | Missing `cnf`/proof never accepted |
| R31 | Critical | Pre-auth limits + per-RS fairness | Gateway/AS SRE | Flooding one RS does not starve others |
| R18 | High | Invalidation or tighten cache TTL | AS/RS | Measured revoke lag within threshold |
| R34 | High | DLP/redaction prior to vendor telemetry | Security/Observability | Audited exports contain zero secrets |
| R22 | Medium | Dual-read lookup keys + retirement plan | AS Storage | Unexpired old tokens verify cleanly |

**“Done” must describe testable outcomes**, never merely “merged PR”. Reducing production risk requires verifying rollout in target services/regions and confirming telemetry reflects the fix.

### 29.1. Do Not Treat Every Risk ID as Isolated Work

One control can mitigate multiple risks:

- **Trusted issuer configuration** mitigates introspection SSRF, issuer confusion, and cross-tenant caches.
- **Strict principal construction** mitigates metadata spoofing, scope/audience bypass, and wrong authorization.
- **Structured logging allowlists** mitigate bearer exposure, client secret exposure, and PII leakage.
- **Read consistency** mitigates stale revocations and post-issuance false inactives.
- **Sender constraints** mitigate abuse of standalone copied tokens.

Still, do not mechanically add up “risk-reduction points” across rows because risks interact.

## 30. Case Study: Prioritizing for a Three-API System

**Illustrative system:**

- Orders API handles per-tenant order data.
- Billing API runs financial operations, Critical impact.
- Reports API serves internal aggregated data.
- AS issues opaque access tokens with 15-minute TTL.
- RS caches introspection up to 30 seconds.
- AS runs two regions, one with a read replica.
- Gateway terminates TLS and forwards requests.
- Cloud APM currently captures request metadata.

### 30.1. Findings After Architecture Review

1. Billing API has middleware `catch (e) { return next(); }` when introspection times out.
2. Reports API logs full `req.headers` when in `DEBUG`.
3. Orders API checks `scope=orders:read` yet skips `order_id` owner checks.
4. AS sends async revoke events to the standby region.
5. Billing's gateway accepts client-sent `X-Client-Cert` without stripping/overwriting before backend.

### 30.2. Write Concrete Risk Scenarios, Not “Generic Bugs”

| Risk | Likelihood | Impact | Score | Rationale |
| --- | ---: | ---: | ---: | --- |
| Billing introspection fail-open (R10) | 4 | 5 | **20 Critical** | Active bypass code path, financial API |
| Reports raw token logging (R01) | 4 | 5 | **20 Critical** | Central logs have broad read permissions |
| Orders BOLA (R13) | 4 | 5 | **20 Critical** | Cross-tenant data exposure risk |
| AS stale revocation replica (R19) | 3 | 5 | **15 High** | Propagation lag unmeasured |
| Gateway cert header spoof (R25) | 3 | 5 | **15 High** | Sender-constraint bypass feasible |

**These are case-study assumptions**, not scan findings from any real system.

### 30.3. Prioritization Decisions

Instead of fixing by “easiest file first”:

1. **Block Billing fail-open** and test outage behavior.
2. **Halt raw token logging in Reports**, scope exposed tokens, revoke credentials if needed.
3. **Fix Orders object-level authorization** and add cross-tenant tests.
4. **Close header spoofing** at gateway/backend with real TLS tests.
5. **Measure and bound multi-region revocation lag** before signing off.

In-progress remediations do not count as completed. For unmitigated Impact 5 risks with live attack paths, security owners should evaluate blocking release, disabling routes temporarily, or restricting rights during remediation.

### 30.4. What Could Change the Scores?

- If Billing runs strictly in a sandbox with synthetic data, Impact could be lower.
- If Reports tokens are all sender-bound and logs never hold keys/proofs, token-only replay feasibility drops, though credential leaks still need handling.
- If AS revocation read paths use strong quorum with good end-to-end measurements, stale-state Likelihood drops.
- If Orders handlers enforce reliable database row-level policies backed by tests, R13 drops.

**Only concrete evidence can change scores**, never subjective feelings that “the team is aware of it”.

## 31. End-to-End Threat Model Verification Matrix

This table helps review controls post-deployment:

| Scenario | Security Assertion to Pass |
| --- | --- |
| Access token expires at deadline | RS rejects at or after `exp` per contract |
| Token revoked and RS cache expired | Fresh introspection gives `active:false`, API rejects |
| AS timeout with no valid cache | Never enters business handler |
| Introspection HTTP 200 + `active:false` | Not treated as active token |
| Introspection body wrong-typed `active` | Access denied |
| Wrong token issuer/audience | RS rejects cross-issuer/resource |
| Token scope similar to required string | Never confuses `read:all` with `read` |
| Right scope, wrong tenant | Cannot read/alter out-of-scope objects |
| Client spoofs `X-Client-ID` or `sub` | RS distrusts unverified metadata |
| Client supplies arbitrary introspection URL | RS never sends credentials off trust list |
| Token in Authorization header passes logs/APM | Zero raw tokens in sinks |
| Token in query even when API rejects it | Credential-bearing raw URLs never logged |
| Client secret in HTTP exception | Error logs redacted |
| OAuth client A queries introspection off-policy | AS refuses metadata |
| OAuth client A tries revoking B's token | AS does not revoke B's token |
| Revoke while AS replica/RS cache lags | End-to-end lag measured and bounded |
| Old snapshot applied to newer store | Revoked tokens never resurrect |
| HMAC lookup key rotation K1→K2 | Unexpired tokens still verify within keyring |
| DPoP-bound token presented as Bearer | RS rejects downgrade |
| DPoP proof wrong `ath` or `htu` | RS rejects |
| Same DPoP `jti` hits two replicas concurrently | Replay policy blocks dual acceptance |
| mTLS token A uses cert B | Rejected |
| Client spoofs `X-Client-Cert=A` | Gateway never promotes to verified peer |
| Token spraying triggers endless cache misses | Quotas/concurrency shield AS |
| AS returns HTTP 429 | RS converts neither to `active:false` nor `active:true` |
| Redis quota store fails | Token validation never skipped |
| Billing API POST retried | Idempotency policy prevents double side effect |
| Token leaked + attacker stays under quota | Risk model never claims rate limits stop replay |
| Logging vendor exports archive files | Sensitive data controlled/export audited |
| Production rollout changes introspection cache TTL | Risk owner re-reviews revoke lag and expiry guarantees |

### Sample Given–When–Then

```gherkin
Feature: Ma trận rủi ro cho opaque token

  Scenario: Không hạ điểm residual khi fail-closed chưa được xác minh
    Given rủi ro R10 có inherent score là 20
    And kế hoạch sửa middleware đã được tạo nhưng chưa triển khai
    When risk register được cập nhật
    Then residual actual không được mặc định là 5
    And trạng thái phải thể hiện verification_pending

  Scenario: Không chấp nhận token khi AS không thể xác minh
    Given RS không có introspection cache còn hiệu lực
    And AS introspection không sẵn sàng
    When client gửi opaque bearer token
    Then RS không cấp quyền cho protected resource
    And RS phát sự kiện verification_unavailable không chứa raw token

  Scenario: Dùng một token của Billing tại Orders
    Given token active có audience billing-api
    And token có scope billing:read
    When client gửi token đó tới Orders API
    Then Orders API từ chối request
    And response không tiết lộ token state ngoài mức cần thiết

  Scenario: Token revoked không hồi sinh khi store rollback
    Given token T bị revoke tại authoritative store
    And bản snapshot cũ vẫn chứa T active
    When một thao tác rollback được thử nghiệm
    Then system từ chối failback không nhất quán
    And mọi read path hợp lệ đều không kết luận T active

  Scenario: Sender-bound token không được hạ cấp
    Given access token DPoP-bound có cnf.jkt đã xác minh
    When request trình bày D như bearer token không có proof
    Then RS từ chối binding
    And token active không thay đổi kết luận đó
```

Scenarios illustrate behavior only; real tests need fixtures, test issuer/RS setups, token generation, isolation, and side-effect assertions.

## 32. Risk Review When the System Changes

Treat the risk matrix as a **living artifact**. Triggers demanding review:

- Adding a new Resource Server, audience, or scope.
- Switching from opaque to JWT or vice versa.
- Changing AS issuer/tenant mappings, introspection endpoints, or caller authentication.
- Changing access/refresh token TTLs or introspection cache policies.
- Enabling/modifying mTLS/DPoP sender constraints or gateway termination.
- Migrating/rotating token stores, lookup keys, certificates, or secrets.
- Enabling new logging, APM, WAF captures, or vendor exports.
- Adding regions, failover modes, or replica consistency models.
- Incidents, audit findings, exposed tokens, or DPoP replay events.
- Changes in data sensitivity or compliance/retention mandates.

### 32.1. Reviews Are More Than Updating the “Last Checked Date”

For every trigger, ask:

1. Which attack surface or trust boundary changed?
2. Are existing Risk IDs sufficient or is a new scenario needed?
3. Does control evidence still hold along the new deployment path?
4. How did Likelihood/Impact shift?
5. Is there new residual risk outside appetite?
6. Are owners and deadlines still appropriate?
7. Must CI tests, alerts, runbooks, and incident playbooks be updated?

## 33. Common Mistakes When Building a Risk Matrix

| Mistake | Why It Causes Harm | Remediation |
| --- | --- | --- |
| Scoring before mapping trust boundaries | Misses gateways, AS replicas, and logs | Map credential/state flows first |
| Writing “OAuth has risks” instead of scenarios | Cannot derive concrete controls/tests | Actor + weakness + event + impact |
| Considering only Internet hackers | Ignores insiders, compromised RSs, ops errors | Model humans, workloads, and failures |
| Thinking unreadable opaque tokens lower exposure risk | Bearer strings remain usable credentials | Assess replay within token lifetime |
| Treating HTTP introspection 200 as active | Causes privilege bypass | Check boolean `active` |
| Equating authentication with authorization | Skips audience/scope/object checks | Separate each verification step |
| Treating AS revoke success as instant RS stop | Cache/replica lag still exists | Measure enforcement end-to-end |
| Using configured cache TTL as proof of revoke SLA | AS replicas can lag much longer | Measure every read path |
| Lowering residual because a ticket exists | Unimplemented fixes reduce no risk | Lower only with verified evidence |
| Lowering Impact because alerts exist | Data leaks can happen before alerts | Score damage assuming scenario succeeds |
| Letting Impact 5 / L 1 drop off automatically | Tail risks get overlooked | Dedicated escalation rule |
| Treating L×I multiplication as probability | Creates false precision | State ordinal qualitative scale explicitly |
| Scoring only confidentiality | Ignores DoS, integrity, revocation | Evaluate multi-dimensional impact |
| Assigning one owner to all risk IDs | Nobody feels accountable | Separate risk owners and control owners |
| Omitting assumptions/confidence | Scores look like hard facts | Record evidence/uncertainty/next checks |
| Using “rate limit” for every replay risk | Fails against slow use of stolen tokens | Sender constraints/revocation/authz |
| Accepting bound tokens when `cnf` is missing | Downgrades to Bearer | Strict binding profile |
| Saving raw tokens in risk evidence | Creates fresh credential exposure | Use synthetic fixtures and safe IDs |
| Pentesting only a single instance | Misses replay races/replica lag | Multi-instance concurrency/chaos |
| Not updating matrix after migrations | Residual ratings go stale | Review on change triggers |

## 34. Checklist to Finalize an Actionable Matrix

### Scope and Data

- [ ] Identified issuers, OAuth clients, AS, RS, audiences, and token types.
- [ ] Mapped raw token, introspection, revocation, log flows, and trust boundaries.
- [ ] Inventoried assets including tokens, client secrets, state stores, metadata, business data, and availability.
- [ ] Defined actors, capabilities, and testable assumptions.
- [ ] Included scenarios for token leakage, refresh token theft, and client credential compromise.

### Evaluation and Prioritization

- [ ] Agreed Likelihood/Impact rubric with version and reviewers.
- [ ] Every scenario names actor, weakness, event, asset, and impact.
- [ ] Recorded inherent scores and supporting evidence/rationale.
- [ ] Assigned risk owners, control owners, treatments, deadlines, and statuses.
- [ ] Separated residual **target** from residual **actual**.
- [ ] Escalation rules exist for Impact 5 risks.
- [ ] Unknown/low-confidence items flagged explicitly rather than assumed safe.

### OAuth-Specific Controls

- [ ] RS verifies `active`, issuer, audience, scope, expiry/revocation, and object policy.
- [ ] AS introspection enforces appropriate caller authentication/authorization.
- [ ] RS denies when introspection is unavailable and caches are expired.
- [ ] Cache TTL never exceeds `exp`; multi-region revocation lag measured.
- [ ] Never logs raw access/refresh tokens or introspection form bodies.
- [ ] Revocation endpoint blocks client A from revoking client B's tokens unauthorized.
- [ ] Sender-bound tokens verify proofs on every request without downgrading.
- [ ] DPoP `jti` replay checked atomically per profile.
- [ ] Gateway/service mesh distrusts self-declared public identity headers.
- [ ] Token store rollbacks/rotations never resurrect revoked tokens.
- [ ] Rate limits/concurrency protect AS without opening access.

### Evidence and Operations

- [ ] Negative tests verify **the right rejection reason**, not generic HTTP 401 assertions.
- [ ] Staging/chaos tests cover AS outages, replica lag, and revoked caches.
- [ ] Metrics separate 401/403/429/503 and error classifications accurately.
- [ ] Production evidence captured from configs, rollouts, dashboards, and audits.
- [ ] Token-leak incident playbooks cover revoke/rotate, redaction, and checking log copies.
- [ ] Risk review triggers exist when adding APIs, changing token profiles, or changing infra.
- [ ] Authorized leadership reviewed and recorded decisions for residual risks outside appetite.

## 35. Self-Check Questions

1. How does a risk matrix differ from a risk register and a treatment plan?
2. Why is an opaque token still a dangerous credential if written to logs?
3. Which trust boundaries must appear in an OAuth + introspection diagram?
4. STRIDE helps uncover scenarios, so why does it not automatically assign L/I scores?
5. What elements form a well-structured risk scenario?
6. On the proposed scale, which band is `L=4, I=5`? Does it mean an 80% probability?
7. Why does `L=1, I=5` still require security review under certain policies?
8. At what points in time and with what evidence do inherent and residual risk differ?
9. Why must residual risk not be lowered while new code sits un-deployed in a PR?
10. Which three distinct questions do audience, scope, and object authorization answer?
11. How do you distinguish `active:false` from an AS introspection timeout?
12. Why can rolling back a token store turn revoked tokens active again?
13. Does cutting RS cache from 30s to 5s guarantee revocation lag ≤5s?
14. When can negative caching cause a newly issued token to become false inactive?
15. Do DPoP/mTLS completely eliminate bearer token leakage risks? Why or why not?
16. Why might a per-instance DPoP `jti` cache fail to stop replay across a cluster?
17. Can rate limiting stop an attacker using a stolen token once per hour?
18. What must an R15 test prove the RS **does not do** with client-supplied URLs?
19. Is a secret-leak alert enough to reduce R01's Impact from 5 down to 2?
20. How must the matrix update when adding a financial-operations Billing API?
21. Can the risk owner and mitigation owner be different teams?
22. How do you tell a test rejected a token for the right reason rather than because it expired?
23. Which data can audits capture without leaking raw tokens?
24. When is accepting residual risk appropriate, and what must be documented?
25. Which architectural/operational events trigger mandatory matrix reviews?

## 36. Key Takeaways

**A risk matrix is a decision-making tool**, not a formula replacing system understanding. For **OAuth 2.0 opaque access tokens**, start from **assets, token flows, trust boundaries, actors, and concrete consequence scenarios**, then score **Likelihood × Impact** with a consistent rubric while explicitly stating evidence confidence.

**Major risks typically sit in verification and authorization paths**, not only the token string: RS skipping `active`, issuer/audience/scope; failing open on introspection faults; stale post-revocation caches; bearer tokens leaking into logs; token store rollbacks resurrecting revoked state; gateways/RSs dropping mTLS/DPoP bindings; or APIs missing object-level authorization.

**Never credit a control with lowering risk before it is verified on production-equivalent paths.** Separate inherent score, residual target, and residual actual; tie each risk ID to owners, tests, monitoring, incident response, and review cadences. Whenever impacts are catastrophic, enforce security escalation even if the L×I product falls outside the red band.

A strong matrix connects **threat model → prioritization → engineering action → testing → operations → risk re-review**. That is the practical value of a “Risk Matrix” for a secure token system.

### Standards References

**OAuth and Token Validation Standards:**

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): clients, grants, scopes, token endpoints, and access/refresh tokens.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer credentials, replay/exposure, and `invalid_token` errors.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, metadata, opaque token verification, and caching.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): credential revocation and impact on related tokens.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): scoping tokens to target resources/audiences.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS authentication and `cnf.x5t#S256`.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained tokens, proofs, and replay detection.
- [RFC 7638 — JSON Web Key (JWK) Thumbprint](https://www.rfc-editor.org/rfc/rfc7638): public key thumbprints for DPoP.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): modern OAuth security recommendations.

**Threat/Risk Modeling Reference Frameworks:**

- [OWASP Threat Modeling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Threat_Modeling_Cheat_Sheet.html): identifying assets, data flows, trust boundaries, threats, and mitigations.
- [OWASP API Security Top 10 (2023)](https://owasp.org/API-Security/editions/2023/en/0x11-t10/): API risk examples such as Broken Object Level Authorization.
- [NIST SP 800-30 Rev. 1 — Guide for Conducting Risk Assessments](https://csrc.nist.gov/pubs/sp/800/30/r1/final): risk assessment framework based on threats, vulnerabilities, likelihood, and impact.
- [NIST SP 800-53 Rev. 5 — Security and Privacy Controls](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final): security and privacy controls catalog for cross-reference.
- [Microsoft STRIDE threat modeling](https://learn.microsoft.com/en-us/azure/security/develop/threat-modeling-tool-threats): Spoofing, Tampering, Repudiation, Information Disclosure, Denial of Service, and Elevation of Privilege classification.

*The 1–5 L/I scales, 1–4/5–9/10–16/17–25 bands, R01–R36 table, timestamps, and risk treatments in this lesson are **training examples**, not quantitative standards or actual risk assessments for a specific system. In practice, use your organization's real assets, evidence, risk appetite, and accountable authorities.*
