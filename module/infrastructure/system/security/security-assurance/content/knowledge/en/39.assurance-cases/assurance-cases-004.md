# Evidence in an Assurance Case: Turning Data into Verification Grounds for Security Claims

## 1. What Role Does Evidence Play in an Assurance Case?

An **assurance case** is an organized argumentative structure explaining **why it is reasonable to trust** that a system or operation meets a defined objective within stated scope, assumptions, and limitations. In **security assurance**, a claim cannot become a trustworthy conclusion merely because an organization owns many documents. It requires a sound **argument** and relevant, high-quality, traceable **evidence** sufficient to support each inferential step.

In the **Assurance case** chapter of the **SECURITY_SECURITY_ASSURANCE** module, *Evidence* is a foundational topic: connecting risks, security objectives, requirements, controls, testing, audits, and remediation into an argument others can verify. This lesson focuses on **evidence inside an argumentative structure**, as distinct from merely filing audit artifacts.

For example, suppose an organization wants to assert:

> "The SaaS platform's customer-data access APIs are protected so tenant A accounts cannot read tenant B data across evaluated production endpoints and versions."

Several items might be presented as evidence:

- Tenant-isolation design documentation and authorization definitions.
- Production IAM and policy configurations.
- Negative test results: tenant A token requesting tenant B resource is denied.
- End-to-end checks covering APIs, background jobs, and administrative access paths.
- Deployment records confirming the tested version is running.
- Audit logs and unauthorized-access monitoring results, paired with log-source coverage.
- Findings, exceptions, and remediation evidence when a path lacked controls.

Even so, **no single source automatically proves all access is always secure**. One test covers only one endpoint; docs go stale; logs lose sources; a scan rule misses bypasses. The assurance case must show **which claim each piece of evidence supports, which reasoning connects them, and which assumptions and counterevidence remain**.

### Learning Outcomes

After this lesson, learners can:

1. Distinguish evidence, observation, test result, claim, argument, assumption, context, justification, and rebuttal/defeater.
2. Use Goal Structuring Notation (GSN) or an equivalent model to link claims, subclaims, and evidence.
3. Evaluate relevance, sufficiency, accuracy, authenticity, integrity, freshness, and independence of evidence.
4. Build evidence requirements and traceability matrices from risks and requirements to security controls and tests.
5. Handle missing, stale, conflicting evidence, failed results, and test limitations in an auditable manner.
6. Design an evidence catalog, protect chain of custody, and track invalidation when the system changes.
7. Write security assurance conclusions that do not claim beyond verified scope.

## 2. Distinguishing Data, Evidence, and Conclusions

There is a logical gap between "I have data" and "I have grounds to trust the claim."

| Concept | Interpretation | Example |
| --- | --- | --- |
| **Raw data / record** | Original content recorded or collected | HTTP trace, IAM policy JSON, audit log event |
| **Observation** | What is observed in data under a given method | API returns HTTP 403 for tenant A token querying resource B |
| **Test result** | Observed outcome compared against expected behavior/criteria | Negative authorization test `T-AUTH-17` PASS |
| **Evidence artifact** | Object and metadata retained for assessment | Test run, redacted trace, artifact digest, timestamp, scope |
| **Evidence** | Artifact/observation treated as grounding for a specific claim | Test result supporting cross-tenant access denial subclaim |
| **Claim** | Assertion requiring evaluation | "All listed endpoints deny cross-tenant reads" |
| **Argument** | Rationale why subclaims and evidence suffice for the claim | All relevant paths are inventoried, enforced, tested, and monitored |
| **Assumption** | Provisionally accepted premise needing risk management | API inventory is actually complete for the evaluated version |
| **Conclusion** | Scoped claim evaluation with confidence and limits | "Supported for listed endpoints/build X, with issue Y open" |

A log showing `403` does not prove the caller lacks another access path or that data was not leaked in error bodies, caches, exports, or background jobs. **Evidence derives its value from the exact question it helps answer.**

### 2.1. Evidence Always Has a Target and Context

The exact same artifact can:

- Support the claim "deny-by-default is configured at time X."
- **Fail** to support the claim "all unauthorized access was blocked over the full quarter."
- Even become **counterevidence** if a bypassed resource or route is found.

Therefore, never store evidence as a detached `compliant=true` flag severed from `claim_id`, assessment period, environment, version, population, and collection method.

## 3. Claim–Argument–Evidence Structure

A widely used model for presenting assurance cases is **claim–argument–evidence (CAE)**:

1. **Claim:** what is asserted.
2. **Argument:** chain of reasoning showing the claim is supported if specific conditions hold.
3. **Evidence:** verifiable, trustworthy data, test results, and records supporting or refuting steps in the argument.

Example:

- **Top-level claim:** tenant data is isolated per approved requirements.
- **Argument:** all in-scope access paths rely on trustworthy tenant identity, check permissions server-side, pass negative tests, and monitor regressions.
- **Evidence:** reviewed endpoint inventory, deployed authorization policy, negative test results, audit logs, CI/CD coverage, and runtime drift checks.
- **Limitations:** new export product is out of scope and one sub-vendor remains unassessed.

If the argument says "because every endpoint enforces policy" yet evidence covers only one endpoint, there is an **inferential gap**. If docs describe policy yet runtime disables it, there is a **deployment gap**. If runtime passed once yet policy just changed, there is a **freshness gap**.

### 3.1. Evidence Does Not Replace Argument Logic

Conclusions must not be formed by arbitrary addition: "7 documents exist, so 7/7 passed." One critical finding—such as a successful cross-tenant read—can refute the top-level claim even if hundreds of other tests PASS.

Persuasiveness rests on **relevance, coverage, quality, and how evidence confronts alternative hypotheses**, not artifact count.

## 4. GSN and Representing Evidence

**Goal Structuring Notation (GSN)** is one way to express assurance arguments as nodes and links. GSN or another argumentation method may be used; preserving each element's semantic role is what matters.

| GSN element | Meaning | Illustration |
| --- | --- | --- |
| **Goal (G)** | Claim to prove | G1: Production APIs prevent cross-tenant access |
| **Strategy (S)** | How claim splits into subclaims | S1: demonstrate policy, coverage, tests, and operation |
| **Context (C)** | Definitions, scope, terminology, and criteria | C1: API inventory/build, tenant boundaries |
| **Assumption (A)** | Condition needing assumption as true | A1: identities from IdP cannot be forged |
| **Justification (J)** | Explains why strategy or split was chosen | J1: protects both preventive and detective controls |
| **Solution (Sn)** | Evidence/artifact supporting subclaims | Sn1: test results, Sn2: policy diff and audit |
| **Undeveloped goal** | Claim not yet expanded into argument/evidence | Gx: new export API not yet verified |

The figure below is a **Mermaid diagram simulating argument links**, not formal GSN notation:

```mermaid
flowchart TD
    G1["G1: Tenant isolation assured in scope X"] --> S1["S1: Split by enforcement, coverage, testing, operation"]
    S1 --> G2["G2: Server-side authz enforced"]
    S1 --> G3["G3: In-scope access paths inventoried"]
    S1 --> G4["G4: Tests and monitoring support effectiveness"]
    G2 --> E1["Sn1: Production policy/config + negative test"]
    G3 --> E2["Sn2: API inventory + route review"]
    G4 --> E3["Sn3: End-to-end test + audit coverage"]
    C1["C1: Scope, tenants, build, period"] -.-> G1
    A1["A1: IdP and asset inventory trustworthy"] -.-> G1
    U1["G5: New export API unverified"] -.-> G1
```

Dashed arrows to Context/Assumption here represent readability links only; **never treat them as proof links equivalent to Solution**. If G5 is undeveloped, either **exclude it from the overall claim with justification or leave the top claim as lacking sufficient evidence**. Never hide undeveloped nodes to keep a diagram looking neat.

### 4.1. How to Read an Assurance Case

Reviewers should trace:

- What exact system and timeframe does the top-level claim bind to?
- Does the decomposition strategy cover key risks and failure modes?
- Does each subclaim have explicit acceptance criteria?
- Which exact evidence supports which subclaim, from the right source and version?
- Were any assumptions, exceptions, contexts, or defeaters omitted?
- Which claims lack evidence and who is accountable?
- Does the higher-level conclusion claim more than the lower subclaims support?

Do not turn the diagram into a rigid "PASS certification tree." It is an **argument open to challenge and revision**.

## 5. Designing Claims for Verification

A vague claim like "the app is well secured" is nearly impossible to verify. Define boundaries and criteria.

| Claim component | Mandatory question |
| --- | --- |
| **Subject** | Which service, application, system, data, or function? |
| **Security objective** | Confidentiality, integrity, availability, or specific property? |
| **Threat/failure context** | Against which assumed behaviors or faults? |
| **Environment/version** | Production, staging, build digest, architecture revision? |
| **Population** | All endpoints, accounts, transaction types, or defined sample? |
| **Time** | Point-in-time, inspection window, or continuous monitoring until when? |
| **Acceptance criteria** | What conditions constitute PASS/FAIL? |
| **Assumptions** | Which assumptions about dependencies or attacker capability? |
| **Limitations** | What remains untested or inconclusive? |
| **Owner** | Who owns the claim and accepts risk if gaps exist? |

### 5.1. Improving Phrasing

**Weak claim:** "The system has no cross-tenant access vulnerabilities."

**More suitable claim:**

> "For customer-data read endpoints listed in inventory version I, production deployment build B at time T enforces server-side tenant authorization. Executed negative tests and configuration checks detected no cross-tenant access across the defined scenarios. This conclusion excludes the new export service and does not prove the absence of unidentified bypass paths."

The improved claim still must not be automatically marked `SUPPORTED` if tests found violations, inventory is incomplete, or evidence sources lack reliability. **Writing a crisp claim does not replace collecting evidence.**

## 6. Classifying Evidence by Conclusion Type

An assurance case usually blends multiple evidence types to address distinct risks.

| Evidence type | Examples | Supports which claim? | Limitations |
| --- | --- | --- | --- |
| **Requirements/design** | Policy, threat model, data-flow diagram | Controls designed to meet requirements | Does not prove deployment |
| **Implementation** | IaC state, IAM bindings, deployed artifact digest | Control enabled in scope at observation time | May change after snapshot |
| **Static analysis** | SAST, secret scan, policy-as-code | Errors within rule scope and scanned code | False negatives and limited coverage |
| **Dynamic/negative test** | Authz bypass test, API integration test | Actual behavior on tested inputs, actors, environment | Does not prove all inputs/paths |
| **Operational telemetry** | Audit events, alerts, source health, access-review records | Control or monitoring active during observation window | May drop events, sources, or retention |
| **Change/approval evidence** | Pull request, approval, deployment record | A change was approved/executed per workflow | Tickets do not prove runtime correctness |
| **Incident/failure evidence** | Post-incident report, root cause, remediation | Control behavior during deviation, lessons, fixes | May invalidate prior claims |
| **Independent review** | Audit report, red-team/pentest result | Assessment under stated scope and methodology | Covers only reported period, systems, methods |
| **Recovery evidence** | Restore test, DR drill, transaction reconciliation | Recovery capability in tested scenario | Does not guarantee all disasters |
| **Third-party evidence** | SOC 2 report, vendor attestation | Vendor-operated controls in assessed scope | Does not automatically cover customer side or new subprocessors |

For high-risk claims, a single configuration screenshot is rarely enough. **Combining complementary sources**—configuration, testing, and operational records—adds rigor, yet you must check whether they **rely on one shared faulty source**.

### 6.1. Design vs. Operating Effectiveness Differ

A policy requiring "privileged changes need approval" is design evidence. An IAM workflow containing an approval ID field is implementation evidence. Logs matching role grants against approvals **timestamped before provisioning** support period operating effectiveness.

Presenting all three in an assurance case is far stronger than one "approval enabled" screenshot. Reviewers must clarify what each piece proves rather than elevating design proof to operational proof without a bridge.

## 7. Properties of Acceptable Evidence

Ask at least these questions of an artifact before relying on it for a claim.

| Criterion | Validation question | Supporting check evidence |
| --- | --- | --- |
| **Authenticity** | Who or which system actually generated the record? | Source identity, signature, API provenance |
| **Integrity** | Was the artifact altered unauthorizedly since creation/collection? | Versioning, checksum, access audit |
| **Relevance** | Does content directly address the subclaim? | Claim–test mapping, rationale |
| **Completeness** | Does it cover required population, subjects, sources, and period? | Inventory, source coverage, sample method |
| **Accuracy** | Do values/timestamps match the system and data semantics? | Reconciliation, schema validation, independent source |
| **Freshness** | Does it still represent the claim at evaluation time? | Observation time, age rule, change triggers |
| **Scope compatibility** | Right product, version, region, tenant, environment? | Build ID, environment and asset IDs |
| **Reproducibility** | Can others repeat the test/query? | Query/test version, inputs, expected result |
| **Independence** | Do multiple artifacts genuinely come from independent sources/methods? | Source dependency analysis, reviewer separation |
| **Security/privacy protection** | Is evidence collected/shared with proper permissions without exposing data? | Classification, redaction, access policy |
| **Uncertainty disclosure** | Are exceptions, assumptions, and unknowns stated? | Exception register, test limitations, open findings |

**A hash proves integrity within a boundary**, not source accuracy. If an attacker compromises a collector to emit false records before hashing, the digest remains valid. When assurance cases cover potentially compromised systems, provenance and **corroboration outside the same trust boundary** are crucial.

### 7.1. Risk of "Two Pieces of Evidence" Sharing One Source Fault

Example:

- Dashboard A queries the exact same API as dashboard B.
- A PDF audit report is exported directly from dashboard A.
- Two artifacts show identical results yet rely on the same collector that lost permissions for account C.

These are **not two independent confirmations**. The argument must note evidence dependencies; if upstream data is missing, all downstream reports must be reassessed.

## 8. From Risk Scenario to Evidence Requirements

Before running tests, design **which evidence is needed to answer which risk question**.

Example risk: an actor in tenant A uses an endpoint to read tenant B's invoices.

| Step | Concrete output |
| --- | --- |
| **Risk R-01** | Unauthorized cross-tenant read exposes invoice data |
| **Objective O-01** | Confidentiality of each tenant's data |
| **Requirement Q-01** | Invoice read paths must enforce server-side authorization by actor and tenant |
| **Control CT-01** | Middleware/API resource policy and data-layer permission checks |
| **Top-level claim G-01** | In-scope invoice read paths resist cross-tenant access per test criteria |
| **Subclaim G-01a** | Endpoint and data-path inventory verified complete for scope |
| **Subclaim G-01b** | Policy deployed in the exact build/environment |
| **Subclaim G-01c** | Negative tests check valid vs. mis-scoped actors/resources |
| **Subclaim G-01d** | Monitoring, change controls, and regression handling operate |
| **Evidence requirements** | API inventory, deployed digest, policy config, test runs/traces, coverage logs, change reviews |
| **Open defeater** | New export endpoint untested; service token may bypass middleware |

Never start with convenient existing evidence and reverse-engineer claims so everything passes. Artifacts may be reused, yet **claims are shaped by risks and security requirements**, not reporting convenience.

### 8.1. Each Subclaim Needs Its Own Acceptance Criteria

For instance, G-01c requires:

- Test with valid tenant A actor requesting tenant A data: succeeds per business rules.
- Same actor requesting tenant B resource: denied without leaking sensitive content in responses.
- Test IDOR/BOLA via altered IDs, batch lists, pagination, indirect lookups, and related in-scope endpoints.
- Test service-to-service identities and admin/support paths if in the threat model.
- Traces bind test ID, mock/protected actor/tenant/resource, build digest, and actual outcome.
- Unrun, failed, or skipped cases must appear in coverage rather than counting as PASS.

Checking HTTP status codes alone is insufficient: an endpoint might return `403` while logs or response bodies still leak unauthorized data. Compare **data outputs and side effects** against criteria.

## 9. Building a Traceability Graph: Claims, Evidence, and Risks

A clear traceability model helps auditors spot unsupported items.

```mermaid
flowchart TD
    R["R-01: Cross-tenant data exposure"] --> O["O-01: Tenant confidentiality"]
    O --> Q["Q-01: Server-side authorization"]
    Q --> G["G-01: Authorization supported in scope X"]
    G --> G1["G-01a: Inventory complete"]
    G --> G2["G-01b: Enforcement deployed"]
    G --> G3["G-01c: Negative tests pass"]
    G --> G4["G-01d: Monitoring/change active"]
    G1 --> E1["E-INV: API/data-flow inventory"]
    G2 --> E2["E-CFG: Runtime policy + build digest"]
    G3 --> E3["E-TST: Test run and protected traces"]
    G4 --> E4["E-OPS: Logs, drift, change-review"]
    E3 --> F["Finding: negative test fail or missing coverage"]
    F --> M["Remediation + re-test"]
    M --> G3
```

One piece of evidence may support multiple subclaims; one subclaim may require multiple artifacts. Thus the true structure is a **many-to-many graph**, not strictly a tree where each node has one child. The graph must record scope conditions and edge statuses such as `supports`, `contradicts`, `depends_on`, or `supersedes`.

### 9.1. When Evidence Refutes a Claim

If test `T-AUTH-17` returns tenant B data for token A, the **FAIL result is critical evidence**, not a "bad" file to delete. It invalidates G-01c, requiring the overall claim to be revised or retracted. Sound practice preserves the counterevidence, notifies owners, tracks remediation, and records retest outcomes—never overwriting the old FAIL with a new PASS.

## 10. Sample Claim–Evidence Matrix

Illustrative table for a multi-tenant SaaS system. Identifiers below are **hypothetical for learning**.

| Subclaim | Acceptance criteria | Expected evidence | Quality checks | Illustrative status |
| --- | --- | --- | --- | --- |
| **G-01a: scope complete** | Inventory covers in-scope data read paths | `E-INV-01` from API catalog + route scan | Reconcile deployments, gateway, and workers | `UNDER_REVIEW` due to new export API |
| **G-01b: authz deployed** | Correct policy enabled in production build | `E-CFG-03`, `E-DEP-02` | Compare runtime config, digest, and tenant context | `SUPPORTED` in inspected scope |
| **G-01c: cross-tenant deny** | Negative tests per matrix prevent wrong access | `E-TST-17`, trace/DB checks | Actual outcomes, retries, test coverage | `UNSUPPORTED` if any test FAILS |
| **G-01d: privileged path** | Admin/support/service paths carry commensurate controls | `E-IAM-09`, `E-TST-19` | Privilege approvals, negative tests, audit | `PENDING` if service token untested |
| **G-01e: detection** | In-scope unauthorized attempts are logged/detected | `E-LOG-11`, `E-DET-04` | Events reach collector, rule replay, missing data | `PARTIAL` if an account drops logs |
| **G-01f: changes** | Policy/route changes trigger review and tests | `E-CICD-08`, deployment audit | Version, coverage, and bypass paths | `SUPPORTED` after specific checks |

Important note: when the overall claim specifies "all in-scope access paths," **one material `PENDING` or `UNSUPPORTED` subclaim prevents full confirmation of the top claim**. Never average statuses to turn a critical gap into PASS.

### 10.1. What Should an Evidence Requirement Record?

An evidence request form typically includes:

- `evidence_requirement_id`, `claim_id`, `risk_id`, and `control_id`.
- Evaluation question, acceptance criteria, and selected test.
- Environment, asset/tenant, build, population, and timeframe.
- Expected source, collection method, minimum outputs, and data protection needs.
- Producer owner, independent reviewer, deadline, and refresh triggers.
- Failure handling: missing, stale, invalid, unsupported, contradiction.
- Anticipated limitations (e.g., sample instead of full population).

## 11. Argument Quality: Warrant, Assumption, and Defeater

A **Warrant** is the rationale linking an observation/evidence to a claim. Example: "If a server-side authorization test uses real identities, endpoints, build, and isolated tenant data, PASS/FAIL results inform enforcement along that path."

If actors are mocked via arbitrary client headers while production relies on IdP identities, the test warrant is weak or inapplicable. If tests run in staging while claims cover production, supplemental evidence of environment and build equivalence is required.

### 11.1. Assumptions

An assurance case cannot verify everything from first principles. Assumptions might include:

- The IdP supplies authenticated tenant/subject identities per policy.
- Asset inventory and source data include all in-scope API endpoints.
- Clocks and event ordering are accurate enough for correlation.
- Deployment mechanisms ensure the tested artifact matches production.
- Log sources are not compromised or silently dropping data.

Assumptions need an **owner, rationale for acceptance, verification evidence where possible, and re-evaluation triggers**. Never place "the system is certainly uncompromised" as an assumption to conclude security.

### 11.2. Defeaters / Rebuttals

A **Defeater** is a condition, fact, or argument capable of weakening or refuting a claim. Examples:

- An export endpoint absent from inventory can read data.
- A tenant-wide service account bypasses middleware.
- Tests use mock authorization instead of production enforcement.
- Source logs go silent after the collector loses permissions.
- A schema change bypasses a resource-ownership check.
- A pen test uncovers an exploitable IDOR path.

Organizations should proactively ask: **"What could make the top-level claim false even if all current evidence PASSES?"** This guards against confirmation bias and strengthens threat modeling.

### 11.3. Resolving vs. Hiding Defeaters

If a bypass is found, do not delete it from the argument or rename the claim to polish results. Log the finding, owner, risk, containment, corrective action, and retest. After fixing, keep both the discovery evidence and retest evidence; the new conclusion takes effect **from verification time forward**, without retroactively rewriting past periods.

## 12. How Much Evidence Is "Enough"?

There is no formula like "three artifacts suffice." **Sufficiency** depends on the claim, failure modes, desired assurance level, source trustworthiness, and cost of error.

Ask these questions:

1. Are all required branches of the top claim developed and supported?
2. Does evidence match the claim type: design, implementation, or operating effectiveness?
3. Are population and scope complete across the assessment period?
4. Are preventive, detective, and corrective controls combined for key risks?
5. Do testing methods exercise negative cases, abuse cases, source faults, and bypass paths?
6. Are there unresolved counterevidence or exceptions?
7. Are sources sufficiently independent and trustworthy, or routed through one shared pipeline?
8. Are there gaps from missing logs, environment/version mismatches, or post-test changes?
9. Has a competent authority evaluated residual risk and limitations?
10. Is the final conclusion stronger than what the evidence actually supports?

### 12.1. Limits of Passing Test Counts

Suppose 50 independent negative tests across 50 distinct scenarios all PASS. That supports that **those 50 scenarios** resisted bypass under tested conditions. It **does not prove** all attack types fail, because unknown paths, logic flaws, and other conditions remain.

With sampling, if an unrepresentative sample is picked or unlogged events are skipped, the PASS rate cannot validly generalize system-wide. Repeating one route 50 times with the same actor does not equal 50-path coverage.

When applying statistics to samples, specify sampling method, independence assumptions, population, confidence intervals, and error risks; **do not invent "99% secure" figures just because no failures appeared**.

### 12.2. Commensurate Evidence by Consequence

A summary report may suffice for a low-risk sandbox change; a claim on tenant isolation of production financial data may demand end-to-end tests, independent reconciliation, source monitoring, scoped pentesting, and post-deployment checks.

This does not mandate "high risk requires tool X," rather **justifying verification depth commensurate with the consequence of a wrong conclusion**.

## 13. Conflicting Evidence and Synthesizing Conclusions

An assurance case may encounter inconsistent findings:

- Config snapshot shows deny-by-default enabled; live tests still read cross-tenant data.
- CI pipeline PASSES; production runs a different image digest.
- Vendor states backups exist; restore drill cannot decrypt data.
- Access review marks "approved"; IAM audit shows grants preceded approvals.

When evidence conflicts, **never pick the most comforting artifact**. Analyze:

1. Do both sources refer to the same asset, version, environment, and period?
2. Do they test the same control or different layers (design vs. operation)?
3. Which source holds higher reliability in this context?
4. Can the test be reproduced or an independent source consulted to explain?
5. Is the current state safe to continue or does it require containment?
6. Until resolved, should the claim be `DISPUTED`/`INCONCLUSIVE` instead of PASS?

**Failed real-world test evidence** carries immense weight against universal claims like "no cross-tenant access exists on this endpoint"; it cannot be overridden by passing design docs. Context, reproducibility, and test accuracy must still be checked.

## 14. Freshness, Validity, and Invalidation in an Assurance Case

Assurance cases have lifecycles. Once-reliable evidence turns into **historical evidence** after deployments, policy edits, new tenants, KMS changes, key rotations, or vendor switches.

| Change type | Affected claims/evidence | Action to consider |
| --- | --- | --- |
| Add export endpoint or batch API | Inventory, negative tests, and tenant-isolation top claim | Update scope, threat model, and test cases |
| Replace middleware/authentication provider | Design and runtime authorization evidence | Review identity flow, regression/negative tests |
| Grant new admin role | Access control and privileged review claims | Check policy, approval, and audit |
| Deploy new build | SAST/DAST, artifact provenance, integration tests | Bind results to running digest |
| Modify logging pipeline | Operating evidence and detection coverage | End-to-end tests, source health, and backfill |
| Change region, cloud account, or subprocessor | Scope, third-party, and data residency evidence | Review impact and contracts as applicable |
| Edit encryption/key policy | Data protection and DR/restore claims | Test key usage, decryption, access denial, and restore |
| Discover major security incident | Assumptions and evidence trustworthiness | Investigate, reassess case, and preserve artifacts |

### 14.1. Timestamps to Track Separately

- `event_time`: when the system event occurred.
- `observed_at`: when the state was observed.
- `collected_at`: when the collector received the evidence.
- `test_run_at`: when the test executed.
- `period_start/end`: interval the evidence is intended to cover.
- `reviewed_at`: when the analyst evaluated it.
- `freshness_due_at`: re-verification deadline per policy.
- `superseded_at`: when an artifact was replaced for a newer claim.

**File upload date** does not replace **observation time**. A newly issued SOC 2 report may cover a period ending months ago; last month's pentest may target an older build. For claims about the current system, check **material changes since the evidence timestamp**.

### 14.2. Preserving History to Explain Decisions

Never modify prior-period artifacts to mimic the current state. Store new versions, `supersedes` links, scopes, reviews, and updated conclusions. Historical evidence remains vital for audits, forensics, root cause, and explaining why decision-makers judged risks as they did.

## 15. Provenance, Integrity, and Chain of Custody

In security assurance, evidence may contain account names, network configs, vulnerabilities, user IDs, customer records, and access keys. Evidence handling must protect **both trustworthiness and confidentiality**.

### 15.1. Provenance Chain

A valuable artifact generally answers:

- **Source:** which system, account, environment, region, and API produced the data?
- **Collector:** which agent/job collected it, with what permissions, and could it be compromised?
- **Transformation:** how was it filtered, anonymized, normalized, deduplicated, or aggregated, and by which query/algorithm version?
- **Time:** event time, observation, collection, verification, and period coverage?
- **Storage:** where is the raw original stored, who has access, and what versioning/retention applies?
- **Review:** who checked scope, expected outcomes, exceptions, and conclusions?
- **Link:** which claim/test/risk ID does the artifact support, and are there corroborating sources?

### 15.2. Chain of Custody for Sensitive Cases

For incidents, legal proceedings, or strict internal investigations, manage collection, transfer, storage, permissions, and handling per applicable policy. Store hashes/checksums at key milestones, identities of handlers/processes, timestamps, reasons, and integrity checks.

Never paste raw packet captures containing tokens, personal data, or secrets into broadly accessible tickets. Use an access-controlled evidence vault, reference IDs, and redacted extracts. If redaction strips details needed for re-verification, retain the **protected raw original** and document redaction rules.

### 15.3. Do Not Equate Hashes with Authenticity

A hash detects byte changes relative to a known-good initial digest; it does not attest that the data was truthful or its creator trustworthy. Digital signatures also require verifying keys, trust chains, signing authority, and expiration; signed artifacts from a compromised source still require contextual scrutiny.

## 16. Evidence Catalog and Structured Traceability Graph

When an assurance case reaches hundreds of nodes, pasting doc links into slides fails. An **evidence catalog** with stable IDs links claims, risks, tests, and artifacts.

The YAML below is an **illustrative schema**, not real results for any system. Values are deliberately left in review-pending states; never use them to assert production compliance.

```yaml
assurance_case:
  id: CASE-TENANT-ISOLATION-01
  subject: invoice-api
  environment: production
  claim_id: G-01
  claim: "Tenant A cannot read tenant B data via scoped invoice endpoints"
  scope:
    api_inventory_version: "inv-api-v4"
    build_digest: "example-build-digest"
    regions: ["region-a"]
    assessment_period: "2026-11-01/2026-11-28"
  status: UNDER_REVIEW
  assumptions:
    - id: A-01
      description: "Source identities are correctly validated by the IdP"
      owner: identity_team
      validation_status: pending
  subclaims:
    - id: G-01a
      statement: "Scoped endpoint inventory is complete"
      evidence_refs: ["E-INV-01"]
      status: UNDER_REVIEW
    - id: G-01b
      statement: "Authorization checks are deployed"
      evidence_refs: ["E-CFG-03", "E-DEP-02"]
      status: PENDING_EVIDENCE
    - id: G-01c
      statement: "Cross-tenant negative tests pass"
      evidence_refs: ["E-TST-17"]
      status: PENDING_TEST
  defeaters:
    - id: D-01
      description: "New export endpoint is not in inventory"
      disposition: OPEN
      owner: api_team
  evidence:
    - evidence_id: E-TST-17
      test_id: T-AUTH-17
      producer: security_test_pipeline
      artifact_ref: controlled-evidence-store://test/T-AUTH-17
      artifact_digest: "illustrative-digest-not-verified"
      observed_at: "2026-11-28T09:00:00Z"
      collected_at: "2026-11-28T09:02:00Z"
      build_digest: "example-build-digest"
      population: "Defined cross-tenant negative test matrix"
      result: pending
      reviewer: security_assurance_team
      limitations:
        - "Export endpoint not tested"
  review:
    accountable_owner: service_security_owner
    status: NOT_APPROVED
```

To operate in production, schemas must be versioned and validated: do `evidence_refs` exist, do referenced tests match the deployed build, are artifacts retrievable under proper permissions, and are there open defeaters requiring resolution?

### 16.1. Fields That Should Not Be Over-Condensed

| Field | Why it matters |
| --- | --- |
| `claim_id` and `claim_version` | Distinguishes claim text and meaning changes |
| `subclaim_id`, `supports`, `contradicts` | Captures argument links rather than flat link lists |
| `risk_id` and `requirement_id` | Shows which objective the claim addresses |
| `scope`, `asset/population`, `build/version` | Prevents reusing evidence out of scope |
| `source`, `query/test_version`, `artifact_ref` | Enables traceability and reproducibility |
| `observed_at`, `period_end`, `reviewed_at` | Verifies freshness and conclusion period |
| `result`, `exception`, `limitation` | Prevents hiding failed tests or gaps |
| `reviewer`, `approval`, `finding_id` | Accountability, auditing, and remediation |
| `assumption`, `defeater`, `invalidation_trigger` | Ensures reasoning holds under changing conditions |

Never turn an evidence catalog into a store for raw tokens or customer data. Keep only references and minimal metadata needed for traceability.

## 17. Evidence in a Continuous Assurance Program

An assurance case updated only at quarter-end quickly goes stale as code, IAM, logging, and vendors change constantly. **Continuous assurance** does not mean every claim is proven at every instant; it means the program continuously ingests events, evaluates impact on claims, and surfaces gaps when needed.

```mermaid
flowchart LR
    A["Risk / requirement / claim graph"] --> V["Evidence evaluator"]
    B["CI/CD + IaC + tests"] --> C["Provenance + normalized results"]
    D["Cloud, IAM, logging, DR, vendor"] --> C
    E["Change events + source health"] --> V
    C --> V
    V --> F["Justified case status and confidence"]
    V --> G["Finding / exception / retest request"]
    F --> H["Human reviewer + risk owner"]
    G --> B
    H --> I["Versioned assurance case + audit history"]
```

### 17.1. All Automation Must Check Both Data and Metadata

At minimum, an evaluator should:

1. Locate exact versioned `claim_id` and evidence requirements.
2. Verify artifact source, integrity, scope, timestamps, and completeness.
3. Match test outcomes against acceptance criteria; distinguish PASS, FAIL, SKIP, ERROR.
4. Check whether post-test change events make results stale.
5. Assess missing coverage, contradictions, and open defeaters.
6. Assign subclaim status per approved rules.
7. Never auto-set top claim `SUPPORTED` when a material subclaim is FAIL/UNKNOWN.
8. Generate findings/retest requests with owners and deadlines on gaps.
9. Record decision rationale, policy version, evidence sources, and assessment time.
10. Route risk decisions or exception approvals to competent authority.

Pseudocode illustrates **evidence-status checking** only; it never replaces human reviewer judgment on logic:

```text
function reviewSubclaim(subclaim, evidenceSet, scope, asOfTime):
    required = getRequiredEvidence(subclaim)

    if anyUnresolvedCriticalDefeater(subclaim):
        return "DISPUTED_OR_UNSUPPORTED"

    if not coversScopeAndPeriod(required, evidenceSet, scope, asOfTime):
        return "INSUFFICIENT_EVIDENCE"

    if anyInvalidSourceOrStaleEvidence(required, evidenceSet):
        return "NEEDS_REVALIDATION"

    if anyVerifiedFailureContradictsAcceptanceCriteria(required, evidenceSet):
        return "UNSUPPORTED"

    if not validateWarrantAndAssumptions(subclaim, evidenceSet):
        return "REVIEW_REQUIRED"

    return "EVIDENCE_SUFFICIENT_FOR_REVIEW"
```

`EVIDENCE_SUFFICIENT_FOR_REVIEW` does not mean "absolute security assured"; it only states the evidence set passed predefined checks, leaving final argument validation to competent review.

### 17.2. Testing Failure Modes of the Assurance Pipeline Itself

- Collector lacks permissions in one cloud account yet dashboard stays green.
- CI/CD tests only feature flags enabled in staging while production uses different config.
- Automation reads only PASS tests, ignoring SKIP/ERROR.
- Retest PASS overwrites initial FAIL evidence.
- Pipeline failure yields zero source events, interpreted as "zero violations."
- New vendor certificate uploaded whose period/scope excludes a newly acquired product.

The program needs health/coverage checks on the assurance pipeline itself to prevent **false assurance confidence**.

## 18. Review Workflow, Acceptance, and Handling Under-Evidenced Claims

Assurance cases need a clear lifecycle, avoiding unowned `PASS` labels.

| Status | Meaning |
| --- | --- |
| `DRAFT` | Claims and arguments under construction; evidence requirements incomplete |
| `UNDER_REVIEW` | Reviewer checking logic, sources, scope, and quality |
| `SUPPORTED_WITH_LIMITATIONS` | Evidence meets approved methodology within disclosed boundaries |
| `PARTIALLY_SUPPORTED` | Some branches supported, others missing or constrained |
| `INSUFFICIENT_EVIDENCE` | Not enough evidence for the claim within scope |
| `UNSUPPORTED` | Current evidence fails to support or strongly refutes the claim |
| `DISPUTED` | Conflicting evidence or unresolved defeaters exist |
| `NEEDS_REVALIDATION` | Changes or elapsed time make old case unrepresentative of current state |
| `SUPERSEDED` | Newer claim/case version replaces old version |
| `CLOSED_HISTORICAL` | Assessment period closed; retained for traceability |

Labels are internal suggestions. To track `ACCEPTED_RISK`, store it in **a separate risk-decision field** rather than conflating it with `SUPPORTED`. An authorized risk owner may allow deployment despite an unmet case, yet that does not turn missing evidence into valid evidence.

### 18.1. What a Reviewer Decision Should Capture

- Case ID, scope, claim text/version, and evaluation timestamp.
- Supported vs. unsupported subclaims and rationale.
- Source evidence IDs, period, test suites, and actual results.
- Assumptions and defeaters; how resolved or why left open.
- Conclusion, confidence/limits, and residual risk.
- Reviewer, approver/risk owner, and reassessment schedule.
- Findings, due dates, re-test evidence, and incident links if any.

Separate control designers/operators from independent reviewers on high-consequence claims where organizationally feasible. One person must not self-approve severe exceptions simply because they own the implementation.

## 19. Assurance Case and Evidence Engine Test Matrix

The objective is testing **argument logic, evidence quality, and system behavior under discrepancy**, not merely running existing security tests.

| Test ID | Scenario | Expectation |
| --- | --- | --- |
| **ACE-01** | Clear scope, all subclaims adequately evidenced and reviewed | May conclude `SUPPORTED_WITH_LIMITATIONS` within scope |
| **ACE-02** | One inventoried endpoint lacks negative testing | `INSUFFICIENT_EVIDENCE`; do not generalize from other endpoints |
| **ACE-03** | Negative authorization test returns another tenant's data | `UNSUPPORTED` plus consequence-driven finding/incident triage |
| **ACE-04** | Newly collected artifact carries old `observed_at` | Check freshness against observation timestamp, not upload time |
| **ACE-05** | CI PASSES while production runs a different build digest | Cannot use prior build's results to prove deployment |
| **ACE-06** | Open critical defeater involving bypass path | Top-level claim cannot be auto-approved |
| **ACE-07** | IAM change occurs after snapshot within allowed age | `NEEDS_REVALIDATION` per change trigger |
| **ACE-08** | Log collector drops one cloud account | Evidence/coverage gap; do not auto-report "no unauthorized access" |
| **ACE-09** | Test FAILS then PASSES after fix | Retain both FAIL history and retest; new conclusion carries new effective timestamp |
| **ACE-10** | Fresh vendor report covers wrong product or audit period | Out-of-scope/insufficient for affected claim |
| **ACE-11** | Two reports come from one faulty collector | Do not count as two independent sources |
| **ACE-12** | Evidence hash mismatches stored manifest | Invalid/quarantine and provenance review |
| **ACE-13** | Reviewer attempts to use staging evidence for production | Scope mismatch; ineligible |
| **ACE-14** | Tests show SKIP status while dashboard counts only executed PASS | Coverage must include SKIP/NOT_RUN and reasons |
| **ACE-15** | Risk owner accepts untested exception | Risk decision logged separately; case does not auto-mark SUPPORTED |
| **ACE-16** | API route altered without updating inventory and case | Change trigger invalidates coverage |
| **ACE-17** | Negative test returns right HTTP code yet leaks sensitive body | FAIL under full acceptance criteria |
| **ACE-18** | Incident refutes an IdP assumption | Re-open claim and reassess trust model |
| **ACE-19** | Audit request asks for historical period | Select period-matching evidence/policy versions, not current |
| **ACE-20** | Auditor lacks clearance for raw evidence containing PII | Provide redacted copy or secure review workflow; do not leak data |

### 19.1. Reverse-Auditability Test

An independent reviewer picks any case conclusion at random and executes:

1. Read claim along with scope and period.
2. Trace to subclaims, argument, and acceptance criteria.
3. Open evidence refs, verify sources and artifacts.
4. Check inputs, expected/actual, test version, and environment.
5. Inspect freshness, completeness, and source dependencies.
6. Look for exceptions, open findings, defeaters, and latest changes.
7. Compare conclusion to evidence, noting any non-reproducible points.

If the trail breaks, that is an **assurance case verifiability defect**, not necessarily proof that the control failed. Classify both defect types separately.

## 20. Common Pitfalls When Using Evidence

| Pitfall | Why insufficient? | Handling |
| --- | --- | --- |
| Counting documents instead of argument quality | Many mismatched artifacts add zero value | Claim–argument–evidence mapping |
| Turning every GSN node green upon file attachment | File may not actually prove the corresponding node | Acceptance criteria and substantive review |
| Using policy as proof of operating effectiveness | Policy describes intent only | Config, runtime, and period tests |
| Using one PASS test to certify the whole system | Scope/coverage too narrow | Inventories, negative tests, and limitations |
| Deleting or overwriting FAIL evidence after remediation | Destroys history and analysis capability | Versioning, findings, and linked retests |
| Omitting `assumption` and `defeater` from the case | Conclusions break silently when dependencies fail | Explicit assumptions + challenge reviews |
| Mixing evidence across different builds/regions | Breaks traceability to exact subject | Digest, environment, timestamp, and scope |
| Treating vendor reports/certificates as guarantees | Reports carry periods, scopes, and exceptions | Inspect entity, subservices, exclusions |
| Counting two dashboards sharing data as independent | Common collector failure mode | Source dependency graph and reconciliation |
| Dropping missing/skip/collector-fail from denominator | Dashboards create false compliance impressions | Population, statuses, and reason codes |
| Treating risk acceptance as control PASS | Masks residual risk | Separate risk approval from evidence conclusions |
| Omitting warrant or decomposition logic | Fails to prove why evidence suffices | Argument review and rationale |
| Skipping updates after architecture/security changes | Evidence turns historical | Invalidation rules + versioned cases |
| Storing raw PII/secrets in evidence catalogs | Creates new exposure risks | Data minimization and access-controlled refs |
| Reviewer is also sole approver of major exceptions | Weakens independence and oversight | Proper segregation of duties |
| Claiming "zero vulnerabilities" from pentest results | Tests carry methodological and temporal bounds | Scoped claims and uncertainty |

## 21. Practice Exercise

You are a security assurance specialist for a multi-tenant SaaS platform processing invoice data. The system comprises `invoice-api`, `export-worker`, IAM/IdP, database, message queue, and a vendor-provided reporting tool. The business wants an assurance case for the claim:

> "Customers cannot read invoice data of another tenant through production services within the invoice-processing scope."

Collected information (exercise assumptions):

1. API inventory v4 lists 12 invoice-read endpoints, yet a new export endpoint has not been added.
2. CI has 40 negative tests PASSING in staging on build `b-17`; production runs `b-18`.
3. Production IAM policy snapshot is two hours old; an unreviewed service-role change occurred afterward.
4. Runtime audit logs exist for `invoice-api`, yet `export-worker`'s collector stopped sending for 90 minutes.
5. A vendor pentest verified 8 endpoints on an older version without testing the export flow.
6. Manual testing just revealed a service token can view some metadata of another tenant via an internal API; whether invoice content is exposed remains unknown.
7. The business owner proposed a temporary exception for the export feature, lacking risk assessment and approval.

### Tasks

1. **Rewrite the top-level claim** with scope, build, time, and security objective; explain why the original claim is too broad.
2. **Decompose via GSN/CAE** into subclaims for inventory completeness, server-side authorization, runtime deployment, negative tests, privileged/service identity, logs, and changes.
3. Build an **evidence requirement matrix** for at least six subclaims, recording source, test criteria, scope, owner, freshness, and viable conclusion.
4. Identify *design evidence*, *implementation evidence*, and *operating evidence* in the list.
5. State **assumptions/warrants** for CI outcomes and audit sources; explain why 40 staging PASSES do not prove `b-18` production.
6. List at least three **defeaters**, including the uninventoried endpoint, out-of-policy service token, and collector outage.
7. Classify each branch as `SUPPORTED`, `INSUFFICIENT_EVIDENCE`, `UNSUPPORTED`, `DISPUTED`, or `NEEDS_REVALIDATION` with justification.
8. Design two new negative tests for the export endpoint, one service-token test, and one pipeline/collector-loss test.
9. Propose how to preserve evidence and investigate the cross-tenant metadata finding without prematurely declaring a data breach.
10. Write the **assurance conclusion** as of right now, highlighting what is proven, gaps, and prerequisites before the top claim can be approved.
11. Specify who may review claims, who owns remediation, who decides exceptions, and when the case must be re-evaluated.

### Self-Check Guide

A strong response will demonstrate:

- **Top claim cannot yet be fully confirmed**, due to incomplete inventory, build mismatch, log outage, and cross-tenant metadata behavior needing investigation.
- CI tests are evidence for the tested build and environment; they carry to production claims only via reliable deployment lineage and commensurate verification.
- The IAM snapshot is recent yet subsequent role edits force revalidation.
- A cross-tenant metadata signal is **major counterevidence against metadata-related claims in scope**, yet insufficient by itself to declare invoice content leakage.
- Unapproved exception proposals do not alter evidence status.
- Conclusions retain `UNKNOWN` statuses and open findings; never let passing test counts drown out an observed bypass path.

**Evaluation criteria:** an independent reviewer can trace from **risk → objective → top claim → subclaims/argument → tests → evidence → findings → remediation/retest**, seeing exact source scopes and conditions that alter conclusions.

## 22. Key Takeaways

**Evidence in an assurance case is not an appendix attached to illustrate a pre-decided conclusion.** It is the verifiable part of an argument—carrying source, scope, timestamp, collection method, and limitations—capable of supporting **or refuting** a claim. A credible case combines clear claims, tight arguments, question-matched evidence, explicit assumptions and defeaters, traceability, post-change revalidation, and accountability for finding remediation. For **SECURITY_SECURITY_ASSURANCE**, the chain **risk → security objective → control → argument → evidence → bounded conclusion → remediation** forms the bedrock of continuous security assurance across development and operations.
