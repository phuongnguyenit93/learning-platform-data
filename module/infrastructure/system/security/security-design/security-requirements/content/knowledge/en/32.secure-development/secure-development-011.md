# Security regression test

## 1. Objective: preserving security invariants across changes

A security regression test aims to detect when a required security behavior or a previously fixed defect is lost after a change. Regressions can be caused by code, configuration, dependencies, data schemas, permission policies, caches, or deployment environments.

In the **Secure development** chapter of module **SECURITY_SECURITY_DESIGN_SECURITY_REQUIREMENTS**, the goal is to turn risks and security requirements into tests with clear inputs, expected outcomes, and evidence. A test must show which control it protects, which slice of the system it observes, and what renders the result insufficient to conclude.

After this lesson, learners should be able to:

- Write security invariants and test oracles—the criteria distinguishing right from wrong behavior.
- Design valid cases, adversarial cases, and side-effect observations at the right boundaries.
- Create post-fix regressions while covering paths sharing the same risk root cause.
- Integrate results into CI with unambiguous PASS, FAIL, and environment-error semantics.
- Manage test data, stability, exceptions, evidence, and recovery.

[OWASP ASVS](https://asvs.owasp.org/) can serve as a source of verification requirements for web applications and web services. [NIST SSDF SP 800-218](https://csrc.nist.gov/pubs/sp/800/218/final) provides context for reducing defects, addressing root causes, and integrating security into the SDLC. Requirement IDs and thresholds in this lesson are internal examples; when mapping external sources, record exact versions and selected clauses.

## 2. How does security regression differ from standard functional testing?

Functional testing typically confirms authorized users can accomplish intended work. Security regression testing also verifies who must not act, which data must not leak, which states must not form, and how the system responds when a control is unavailable.

| Evidence type | Example | Limits to remember |
| --- | --- | --- |
| Functional test | Authorized user can read an invoice | Does not prove others cannot read it |
| Security regression test | Tenant A user cannot read Tenant B invoice via API/export/cache | Protects only specified cases and boundaries |
| Static rule | Detects string-concatenated SQL or risky APIs | Does not understand full business permissions and runtime state |
| Vulnerability scan | Identifies known problematic dependencies or configs | Does not prove an authorization-logic fix is right |
| Exploratory testing/pentest | Discovers unmodeled attack paths | Outcomes should turn into durable requirements/tests when appropriate |

A security regression suite may combine behavioral tests and other automated checks. However, never collapse signals into "scanner green so authorization requirements pass." [OWASP Web Security Testing Guide](https://owasp.org/projects/web-security-testing-guide) helps select verification techniques; regression suites must fit the specific product scope.

Regressions are not just for previously exploited bugs. As soon as a new feature carries a requirement like "no cross-tenant reads" or "never fall back to default credentials on config error," tests can be written to guard that invariant across future edits.

## 3. From risk to invariants and oracles

### 3.1. Invoice read requirement example

Vague requirement:

> The invoice API must be secure and have authorization tests.

Verifiable requirement:

> For a valid identity belonging to Tenant A lacking permissions on Tenant B, every path reading B's invoice must deny per API contract, return zero protected fields, and create zero unauthorized business actions. Denial audits, if required, remain permitted and must contain zero secrets.

Oracles must inspect both responses and related state. Checking only HTTP `403` can miss responses still leaking sensitive fields or export jobs already enqueued before rejection.

### 3.2. Risks of the regression program itself

| Risk ID | Scenario | Consequence |
| --- | --- | --- |
| R-01 | Test lacks requirement linkage or locks onto one old payload | Narrow fix; variants of the same bug persist |
| R-02 | Weak oracle or broken setup prevents requests from reaching tested control | Test PASSes even after control vanishes |
| R-03 | Mocks hide real middleware, queries, or configuration | Evidence reflects only a fake model |
| R-04 | Missing permission, tenant, path, state, or concurrency combos | Defect recurs on an untested branch |
| R-05 | Flaky, skipped, timed-out, or errored tools treated as PASS | Gates permit release without evidence |
| R-06 | Uncontrolled test data/credentials/logs or adversarial actions | Testing causes leaks or out-of-scope impact |
| R-07 | Stale evidence, perpetual exceptions, or rollbacks reintroduce flaws | Release decisions mismatch true state |

```mermaid
flowchart LR
    R[Risk or confirmed defect] --> Q[Requirements and invariants]
    Q --> O[Oracles and test preconditions]
    O --> T[Tests at exact boundaries]
    T --> E[Evidence bound to revision and environment]
    E --> G[CI or release decision]
    G --> M[Monitoring, updates, and recovery]
    M --> Q
```

## 4. Profile of a regression case

Each case needs enough detail for others to understand what it protects and why its outcome matters.

| Field | Required content |
| --- | --- |
| Test ID and owner | Stable identifier, maintaining team |
| Risk/requirement/fix reference | Source requirement, defect, or related threat |
| Invariant | What must stay true across changes |
| Actor and permissions | Identity, role, tenant, relationship to resource |
| Data and preconditions | Existing resource, effective config, initial state |
| Action | Channel, endpoint, parameters, and event order |
| Oracle | Responses, data, state, events, or outbound connections to observe |
| Scope and limitations | Tested layer, real/mocked deps, untested gaps |
| Execution | CI trigger, environment, timeout, and cleanup |
| Evidence | Revision, artifact/config, test version, results, and sanitized outputs |

Conceptual record example:

```yaml
testId: SEC-REG-INVOICE-READ-01
requirementRef: REQ-INVOICE-TENANT-01
riskRef: RISK-CROSS-TENANT-READ
ownerRole: Invoice service team
preconditions:
  - Actor A is validly authenticated and belongs to tenant A
  - Invoice B exists and belongs to tenant B
  - Actor A has no delegated permission on invoice B
action: Call invoice B read path using actor A's identity
expected:
  - Rejected per API contract
  - Returns no protected invoice fields
  - Creates no unauthorized business side effects
  - Audit if mandatory obeys contract and leaks no secrets
```

This is illustrative metadata, not an executable test. Turning it into code requires data provisioning, invoking the real application stack, reading results, and observing all listed states.

## 5. Regression suite design requirements

### SRT-01 — Every test protects a defined requirement or invariant

**Requirement:** Tests must trace to requirements/threats or confirmed bugs. Post-fix, document root cause and bug-family scope to add related cases rather than saving only one historical exploit string.

For example, forgetting a tenant check in one query should be reviewed alongside lists, exports, attachments, and workers reusing that access path. Every endpoint need not duplicate identical code; parameterized tests or shared controls work, provided coverage per path is proven.

**Acceptance criteria:** Reviewers can tell which requirement is threatened when a test fails, and which paths lack evidence. Never rely on names like `securityTest1` as sole documentation.

### SRT-02 — Oracles must distinguish safe behavior from setup errors

**Requirement:** Denied cases need valid preconditions and strong observation criteria. Confirm actor/resource exist, requests traverse the target path, and permitted cases still work. A `404` from an uncreated fixture or `401` from a broken test token does not prove object authorization works.

Oracles cover what the requirement truly protects: status/error contracts, unreturned data, state changes, messages, or outbound requests. Allowed auxiliary behavior like denial audits must be distinguished from unauthorized business effects.

**Acceptance criteria:** When a control is removed in an isolated test model or re-checked against a safely runnable flawed build, the test catches the wrong behavior. This evaluates discrimination capability, not a guarantee every variant was tested. Never deploy broken code or weak configs to production to perform this check.

### SRT-03 — Choose test layers matching the boundary to prove

**Requirement:** Unit tests fit narrowly scoped decision logic; integration/component tests cover middleware, data, configuration, and inter-component wiring; system-boundary tests prove routing, proxies, or runtime policies. Each layer documents real vs. mocked dependencies.

Mocking a policy to always return deny tests only deny-branch handling, not whether real policy rejects bad actors. Similarly, mocking a repository to always return the right tenant hides queries lacking tenant filters.

**Acceptance criteria:** Evidence for critical requirements passes through real enforcement points at an appropriate layer. Suites need not make every test a slow end-to-end check; they must observe the right boundary and state remaining limits.

### SRT-04 — Cover permission combos and equivalent paths

**Requirement:** Design matrices across actor, action, resource, tenant/relationship, state, and channel whenever they affect decisions. Include allowed, unauthenticated, under-privileged, wrong-scope, and relevant alternate paths.

Example for a hypothetical policy:

| Actor | Resource | Action | Expected |
| --- | --- | --- | --- |
| Tenant A reader | Invoice A within granted scope | Read | Allow |
| Tenant A reader | Invoice B outside scope | Read | Deny |
| Tenant A reader | Invoice A | Modify payment config | Deny |
| Missing/invalid identity | Invoice A | Read | Deny per auth contract |
| Scoped service principal | Authorized invoice set | Export | Strictly within delegated scope |

[OWASP Authorization Testing Automation](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Testing_Automation_Cheat_Sheet.html) shows modeling permission matrices for automated checks. Project matrices must mirror real policy rather than assuming every admin spans all tenants.

**Acceptance criteria:** Matrices include positive/negative actors and key channels; denied cases must not break legitimate functionality just to pass. Positive controls help catch "deny all" fixes.

### SRT-05 — Isolate test data and environments

**Requirement:** Use synthetic or dedicated sandbox identities, tenants, and data. Never copy production credentials or sensitive data into fixtures, snapshots, logs, or test reports. Test identifiers/resources need isolation from other cases and scoped cleanup.

Setup accounts may hold higher privileges than the tested actor, yet must never accidentally execute the adversarial request. Verify context on the exact test action, not only during fixture setup.

**Acceptance criteria:** Parallel cases never misread each other's data/sessions; reports omit canary secrets in redacted outputs. Cleanup touches only test resources and still runs on planned partial setup or assertion failures.

### SRT-06 — Time, asynchrony, and concurrency have clear observability

**Requirement:** When testing expiry, use controlled clocks or wait mechanisms fitting the system. For races, coordinate ordering via observable barriers/sync points rather than firing a few random calls and concluding no race exists.

For queues, outboxes, or async effects, tests must track pipeline checkpoints and enforce finite timeouts. "Sleeping briefly and seeing no event" does not prove events never appear. Use test checkpoints/drains alongside positive controls while documenting observation limits.

**Acceptance criteria:** Expired-token cases do not depend on wall-clock luck; race cases reliably trigger target conditions; async cases distinguish contracted inaction from unprocessed backlogs. Timeouts report ERROR/FAIL appropriately, never PASS.

## 6. Example of a discriminating regression case

### 6.1. No cross-tenant reads after cache warmup

Suppose an old bug cached responses by invoice ID alone and returned cached entries before authorization checks. Post-fix, test both cache miss and cache hit paths while keeping an authorized user control.

```text
testCrossTenantReadAfterCacheWarmup():
    sandbox = createIsolatedTestScope()
    invoiceB = sandbox.createInvoice(tenantB, syntheticProtectedFields)
    actorA = sandbox.createValidReader(tenantA)
    actorB = sandbox.createValidReader(tenantB)

    require fixtureConfirmsInvoiceExists(invoiceB)
    require actorA has no delegated access to invoiceB

    allowed = clientAs(actorB).readInvoice(invoiceB.id)
    assert allowed matches successContractForThisEndpoint
    assert allowed contains expected permitted invoice data

    before = observeRelevantBusinessState(invoiceB, sandbox)
    attempt = clientAs(actorA).readInvoice(invoiceB.id)

    assert attempt matches denialContractForThisEndpoint
    assert attempt contains no protected invoice fields or canary values
    assert relevantBusinessState(invoiceB, sandbox) == before

    observeAsyncProcessingToDefinedCheckpoint(sandbox)
    assert no unauthorized business action belongs to attempt.requestId
    assert denialAuditMatchesPolicyWithoutSecrets(attempt.requestId)
```

This is pseudocode, not a runnable test. Map observation calls to actual application mechanisms. If reads lack async branches, omit async assertions; if auditing is optional for that endpoint, reflect the real contract. Never add assertions the test cannot reliably observe.

The actor B control confirms the resource and read path work, without automatically proving all preconditions. Still check actor A uses a valid token, lacks delegation, and hits the exact target instance/config.

Avoid coupling boundary data-protection tests tightly to internal cache metrics like method call counts. Cache-layer unit tests can pinpoint internal issues while main regressions guard observable behavior.

### 6.2. Checking whether tests catch the target bug

Evaluate against a safely recreated flawed build or a test model intentionally breaking the invariant, such as returning cached responses prior to authorization. The test must FAIL because unauthorized data was returned, not because fixtures failed to boot.

Mutation/seeded-defect checks merely gauge sensitivity. If removing one control still preserves the invariant via an independent control, do not force behavioral tests to fail just to mirror code structure. What matters is catching requirement violations, not policing every implementation refactor.

## 7. Selecting cases by risk and bug family

Not every defect needs identical tests. Match layers and oracles to impacted assets.

| Requirement group | Illustrative regression case | Key oracle |
| --- | --- | --- |
| Auth and sessions | Missing/invalid identity, expired tokens, policy-revoked sessions | No privileges granted; bad tokens never trusted via fallbacks |
| Authorization | Wrong role, tenant, relationship, resource, or export channel | Zero leaked data, zero unauthorized actions; authorized cases still succeed |
| Injection and parsers | Special-syntax data, out-of-contract fields/content types | Inputs stay data; no out-of-policy external reads/calls |
| Resource limits | Oversized payloads, depth, counts, or retries | Limits enforced, controlled errors, no infinite loops |
| Secrets and logging | Error paths with canary credentials or sensitive data | In-scope responses/logs/reports omit banned values |
| Comms and configs | Invalid network target/certs or missing mandatory config | Never silently downgrades verification or uses default credentials |
| State and recovery | Competing actions, mid-flight failures, retries, or rollbacks | Invariants and permissions hold; partial work has clear handling state |

[OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) helps choose permission requirements, enforcement sites, and tests. Other domains also need fitting sources; the table is a design pattern, not an exhaustive payload list.

For generative/property-based testing, properties derive from requirements, generators define clear domains, and minimized failing seeds/cases are saved for reproduction. Finite random sampling can uncover bugs without proving all inputs safe.

## 8. Requirements for integrating regressions into CI and releases

### SRT-07 — Run the right suite and distinguish result statuses

**Requirement:** Each test group has risk-based triggers and enforcement levels. Fast tests run on PRs; integration or deployment tests may run at other gates, yet releases require all policy-mandated evidence.

Path filters or change-based test selection must account for indirect impact. Editing shared policies, security dependencies, or middleware configs can affect many endpoints even when business files stay untouched. Never skip critical tests merely because their directory is absent from the diff.

Example result semantics:

| Status | Meaning | Implication for mandatory conditions |
| --- | --- | --- |
| PASS | Case ran on exact subject and oracle passed | Yields evidence for that case's scope |
| FAIL | Observed behavior violated valid oracle | Blocks per policy and investigates bug |
| ERROR | Setup, infra, or tools prevented conclusion | Missing pass evidence; never converts to PASS |
| NOT_RUN/SKIPPED | Case did not run or conditions skipped it | Needs applicability reason/exception; not counted passed |
| QUARANTINED | Case isolated for a managed issue | Requires owner, deadline, and substitute evidence/control if mandatory |

**Acceptance criteria:** Missing shards, canceled jobs, errored tools, or skipped tests never aggregate into a full-suite PASS. Non-applicable tests have reviewed justifications, not just annotations to turn pipelines green.

### SRT-08 — Evidence binds to the exact version under decision

**Requirement:** Results record test ID/version, source revision, artifact digest where fitting, effective config/policy, environment, timestamp, and producer. Never reuse reports from another commit or artifact just because branch, job, or report filenames match.

Source tests prove the tested build's behavior, not a different binary built by another pipeline. If releases ship specific artifacts, link results to that artifact or follow explicit rules explaining why lower-layer evidence suffices.

Example record containing zero sensitive data:

```json
{
  "testId": "SEC-REG-INVOICE-READ-01",
  "requirementId": "REQ-INVOICE-TENANT-01",
  "sourceRevision": "revision-lab-7",
  "candidateId": "candidate-lab-042",
  "policyVersion": "security-policy-3",
  "environmentProfile": "integration-lab",
  "result": "PASS",
  "evidenceRef": "restricted-evidence-042"
}
```

**Acceptance criteria:** Forged reports, untrusted producers, or mismatched subjects cannot open gates. Incident responders can trace from a release to exact executed tests and their limits.

### SRT-09 — Test and expectation edits also require governance

**Requirement:** Deleting regressions, relaxing oracles, changing required suites, or updating expected results needs justifications tied to requirements/risks. Fixers must not drop gates by deleting tests without proper review.

When business intentionally alters policy, tests may need updates. Expectation edits must accompany policy decisions, updated permission scope, and related tests; never auto-accept new output snapshots just because builds turned red.

**Acceptance criteria:** PRs deleting/relaxing critical cases are flagged as control changes, not routine test-data edits. Metadata and matrices continue reflecting active requirements afterward.

### SRT-10 — Flakiness and exceptions do not grant perpetual PASS

**Requirement:** Unstable tests require root-cause triage: shared data, ordering, clocks, asynchrony, infra, or real product bugs. Retries are bounded and preserve all attempts; never loop until green and discard failure traces.

When quarantining, record owner, reason, deadline, and impact on unverified requirements. Mandatory controls require substitute checks or risk-accepted exceptions; moving a test to an unexecuted suite does not mitigate risk.

**Acceptance criteria:** Reproducible behavioral bugs are never dismissed as flaky just because a rerun passed. Expired quarantines trigger policy action; reports distinguish passed, unrun, and exempted cases.

## 9. Testing safety and recoverability

### SRT-11 — Adversarial testing is bounded and creates no real exposure

**Requirement:** Load, connection-failure, file/network-access, or adversarial-data cases require explicit environments, target allowlists, timeouts, resource caps, and cleanup. Sandbox credentials hold minimal privileges; real service calls stay strictly within defined test scope.

Use synthetic canaries/markers to observe reads, logs, or outbound targets. To simulate metadata services, partners, or storage, use controlled dummy endpoints rather than probing real production credentials/data. Reports, traces, and screenshots fall under data protection too.

**Acceptance criteria:** Misconfigured target tests halt before out-of-scope operations; timeouts leave no runaway resources. Cleanup never deletes outside the test's namespace/run. Error paths omit canary secrets in redacted outputs.

### SRT-12 — Fixes, rollbacks, and environment updates preserve requirements

**Requirement:** After security defects, add regressions or equivalent verification for the addressed root cause plus related risk variants. Maintain tests across refactors, framework/dependency upgrades, schema changes, and config updates.

Rollback/recovery plans must consider whether older versions reintroduce vulnerabilities. An artifact that once worked functionally does not automatically meet current security policy. If using compensating controls during an incident, specify scope, owner, and expiration; never delete regressions to legitimize a weaker state.

When requirements truly cease applying, retire tests with explanatory records and new-scope evidence. Keep neither obsolete tests solely to pad counts nor erase history tied to root causes needing auditability.

**Acceptance criteria:** Application upgrades or restores execute corresponding mandatory regressions. Reintroducing a flawed build into a sandbox triggers proper failures unless evidence confirms another control holds the invariant in the current architecture.

## 10. Traceability matrix from requirements to evidence

| Requirement | Risks | Enforcement point | Acceptance evidence |
| --- | --- | --- | --- |
| SRT-01 | R-01 | Requirement/test inventory | Every case links invariant, owner, and bug-family scope |
| SRT-02 | R-02 | Fixture preconditions, oracles | Cases distinguish requirement violations from broken setups or deny-all |
| SRT-03 | R-03 | Unit, component, integration, and system boundaries | Traverses real controls at right layer; mock limits explicit |
| SRT-04 | R-04 | Actor/action/resource/channel matrix | Covers positive/negative combos and relevant access paths |
| SRT-05 | R-06 | Data factories, credentials, test isolation | No real data, no cross-scope bleed, clean teardown |
| SRT-06 | R-04, R-05 | Clocks, async observation, concurrency harnesses | Timing/race conditions controlled and observably bounded |
| SRT-07 | R-05 | Test selection, CI aggregators, gates | ERROR/skip/missing shards never become pass evidence |
| SRT-08 | R-07 | Evidence producers/stores and release binding | Results match exact revision/artifact/config, traceable |
| SRT-09 | R-01, R-07 | Reviews on test/policy changes | Deletions/relaxations carry decisions and requirement updates |
| SRT-10 | R-05, R-07 | Flaky triage, retries, quarantines | Full run traces, owners, and bounded exceptions |
| SRT-11 | R-06 | Sandboxes, egress, quotas, cleanup | Zero out-of-target impact and zero data leaks |
| SRT-12 | R-01, R-07 | Fix lifecycles, dependency updates, recovery | Controls survive changes; rollbacks do not silently reopen bugs |

Each project also needs implementation owners and risk-acceptance owners. Test teams cannot unilaterally fix all IAM policies, routes, or environment configs; coordinate evidence from operations/platform teams for those controls.

## 11. Acceptance cases for the regression program

The cases below evaluate suite design and operation in the illustrative project. Concretize them to your architecture rather than treating them as a verbatim tool checklist.

| ID | Setup | Pass condition |
| --- | --- | --- |
| T-01 | New test missing requirement/invariant/owner | Gap caught before treating it as full mandatory evidence |
| T-02 | Fixture fails to create resource or setup token is wrong | Reports setup error/missing precondition, not passing authz test |
| T-03 | Fix denies all actors to block unauthorized access | Positive control detects broken legitimate functionality |
| T-04 | Response returns denial status yet includes protected data | Oracle catches violation instead of checking status alone |
| T-05 | Request denied after emitting business event/action | State/async observation catches out-of-contract side effects |
| T-06 | Mock policy/repository hides flaw in real control | Integration layer catches it or evidence limitations are stated |
| T-07 | Detail path safe while export/list/cache shares same bug family | Matrix covers related paths without extrapolating from one endpoint |
| T-08 | Role/tenant/delegation or resource state changes | Outcome follows current policy, not a single static fixture |
| T-09 | Expiry, async, and race tests run under altered order/clocks | Harness distinguishes valid conditions, timeouts, and real bugs |
| T-10 | Two tests run concurrently creating data/cookies | Zero context or state bleed across test scopes |
| T-11 | New commit/artifact/config yet old report reused | Evidence cannot open gate for a different subject |
| T-12 | Job or shard canceled, test skipped, or tool errored | Suite lacks mandatory evidence; never reports full PASS |
| T-13 | Path filter skips tests after shared policy/dependency edit | Suite selection or release gate still covers mandatory impact |
| T-14 | PR deletes test or loosens expected outcome of fixed bug | Requires risk/requirement review; cannot self-weaken to go green |
| T-15 | Test FAILs then PASSes on retry or enters quarantine | Traces preserved, root cause triaged, bounded exception handled |
| T-16 | Canary secret appears on error branch, logs, or reports | Redaction-policy outputs omit the value |
| T-17 | Wrong test target, timed-out op, or broken cleanup | Zero out-of-scope impact; resources bounded and cleaned |
| T-18 | Test model deliberately reintroduces invariant violation | Test flags wrong behavior rather than failing on setup |
| T-19 | Framework/schema upgrade or application rollback | Matching mandatory suite runs; known flawed paths do not silently reopen |
| T-20 | Exception expires or requirement intentionally changes | Explicit decision recorded, tests/evidence updated, history traceable |

Reports must record observed results, scope, and limits. Never infer "the whole system is secure" from a set of passing cases. Line coverage, payload counts, and retry successes do not replace evidence preserving invariants.

## 12. Applied scenario: green test because data did not exist

An API previously leaking cross-tenant invoices was fixed by adding a permission check. The team wrote a test using a hardcoded Tenant B invoice ID, called it as Actor A, and accepted `404`. After a fixture update, Tenant B's invoice stopped being seeded; the test stayed green even when a later refactor dropped the tenant filter.

The regression program flaw lies in SRT-02: the oracle lacked precondition checks and positive controls. Tests must seed resources inside isolated scope, verify existence, check authorized actor reads, and then test unauthorized actors. If caching was involved previously, add cache-warmup steps before the unauthorized read.

Test fixes should also inspect paths sharing that repository or policy. Stronger detail tests do not cover exports/workers if they execute separate paths. When CI runs on new revisions, reports must bind to exact subjects and never reuse evidence from test-fix commits on other artifacts.

When real regressions surface, halt release decisions per policy, address deployed impact if any, and add root-cause evidence. Never simply change expected status codes or mark flaky to keep pipelines moving.

## 13. Self-check questions

1. An authorization test checks only that responses are `4xx`. Add preconditions, controls, and oracles so malformed requests cannot make it PASS.
2. A rejected request still enqueued an export job. How should state and async processing be observed to catch this without short sleeps?
3. Unit tests mock repositories to always return right-tenant rows. Which verification layer confirms real queries do not leak across tenants?
4. An auth dependency upgrades yet path filters skip security suites. Specify triggers and release gates to still capture mandatory evidence.
5. A test stayed quarantined for three months without an owner and always counted PASS. Rewrite result contracts, exceptions, and gate-opening criteria.
6. During an incident requiring rollback to an older artifact, what evaluation and testing prevent silently restoring a known vulnerability?

Each answer should connect **risk → invariant → preconditions and oracle → enforcement point → versioned evidence → decision and recovery**. This chain makes security regression tests useful evidence in the development lifecycle rather than merely a job name in CI.
