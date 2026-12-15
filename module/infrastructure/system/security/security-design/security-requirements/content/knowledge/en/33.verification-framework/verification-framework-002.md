# Objectives of ASVS

## 1. What Problem Does ASVS Solve?

**ASVS — Application Security Verification Standard** is OWASP's application security requirements standard, used for designing, developing, and verifying web applications and web services. It provides a shared foundation for defining required security controls and evaluating them with justification. [Source: OWASP ASVS Overview](https://asvs.owasp.org/).

A requirement like "the system must be secure" does not tell developers what behavior to build, testers what to observe, or acceptors what evidence justifies sign-off. ASVS helps establish a common requirements language so stakeholders can move from broad wishes to verifiable targets.

In the **Verification framework** chapter of the security requirements module, the goal of learning ASVS is to know how to use the standard as a basis for specification and verification. Teams still must add product-specific context around data, permissions, architecture, business flows, and operational conditions. Attaching an ASVS ID to a ticket does not automatically make that ticket a complete requirement.

For example: a report export service must prevent callers from controlling OS commands, enforce permission to read only authorized reports, and prevent leaking other tenants' data. ASVS helps identify general control objectives; the product team must lock down which reports can be exported, who is permitted, which execution path generates files, and what evidence demonstrates those conditions hold.

### Version Scope in This Lesson

Examples reference **ASVS 5.0.0**. This is the officially released documentation used as the baseline reference for this lesson; when applied, the selected version must be recorded and changes managed rather than silently shifting to development branch content. [Source: OWASP ASVS repository](https://github.com/OWASP/ASVS).

### Learning Objectives

After this lesson, learners will be able to:

1. Explain the objectives of ASVS for development, assessment, and acceptance.
2. Distinguish standard requirements, product specifications, verification methods, and evidence.
3. Select scope, version, and verification level based on risk.
4. Trace from reference requirements to architecture, tests, and release conclusions.
5. Read an ASVS report without mistaking unverified items or exceptions for passes.

## 2. Three Core Usage Objectives

OWASP describes ASVS as a yardstick to assess trust in an application, a guide for building controls that meet requirements, and a basis for specifying verification requirements during software procurement. [Source: OWASP ASVS Overview](https://asvs.owasp.org/).

### 2.1. Creating an Explainable Assessment Basis

Instead of receiving only a conclusion like "the application is fairly secure," assessors and owners can ask: which requirements were reviewed, which parts they apply to, what the evidence looks like, and what gaps remain. The utility lies in the ability to inspect the conclusion, not merely the count of checked boxes.

Two reports both stating "no vulnerabilities found" can differ vastly: one only scanned an unauthenticated endpoint; the other checked APIs, workers, permission configurations, and data flows. A profile with clear scope lets readers see that difference.

### 2.2. Guiding Control Construction from the Specification Stage

Development teams can use reference requirements to ask questions before coding: where permissions are checked, who can receive output data, whether callers can choose credentials, and whether errors cause out-of-policy fallbacks. These decisions need to appear in design documents and feature acceptance criteria.

This reduces situations where a requirement discovered late in the project demands an architectural overhaul. However, using ASVS does not automatically pick libraries, IAM mechanisms, or every timeout value for a product; those choices must be decided and verified in real context.

### 2.3. Creating Acceptance Language with Vendors

Instead of saying "the vendor must comply with OWASP," a profile can specify version, target level, in-scope systems, handling of not-applicable items, evidence types, verifying parties, and acceptance conditions. This illustrates how to organize requirements, not a legal contract template.

A product with multiple modules or integrations must specify which parts were verified. Evidence for a portal does not automatically apply to a worker, a new API, or an environment with different permission configurations. Results must support the buyer's practical decision, not just a marketing claim.

## 3. ASVS Defines Control Objectives; Products Must Clarify Application

### 3.1. Four Artifacts That Should Not Be Conflated

| Artifact | Question Answered | Example in Reporting Service |
|---|---|---|
| Reference requirement | What security outcome must be met? | Prevent input from leading to unauthorized command execution |
| Product specification | Who, which data, which actions, and which constraints? | Callers send only report ID and allowed format, not command/path |
| Design/implementation | Where is the control enforced and by what mechanism? | Authorization in service; exporter uses in-process library and server-assigned path |
| Method/evidence | How is the result observed? | Sink review, negative input tests, and observing no out-of-contract OS actions |

Rows must link together without substituting for one another. Having a test named "ASVS check" does not prove the requirement was understood properly. Having an approved library does not prove every call path uses that library.

### 3.2. Standard Scope and Product Risk Scope

ASVS focuses on application security outcomes; version 5.0 is not a specification for CI/CD processes or full infrastructure governance. A proxy that the application relies upon to enforce controls may still need to be examined for that function. [Source: ASVS 5.0.0 — What is the ASVS?](https://raw.githubusercontent.com/OWASP/ASVS/v5.0.0/5.0/en/0x03-What-is-the-ASVS.md).

In the product profile, teams must distinguish "out of ASVS scope" from "no risk." Backups, host admin permissions, release pipelines, or recovery can still be mandatory system security requirements even though they need separate reference sources and methods.

For example: passing API authorization tests does not prove backups cannot be read unauthorizedly. If the application relies on a gateway to block network destinations, testing only application code without verifying relevant gateway configuration is also insufficient to conclude on that control.

### 3.3. Do Not Use the Standard to Replace Threat Modeling

A threat model states assets, adversaries, entry points, boundaries, and specific scenarios. A generic catalog does not automatically know report-sharing rules, data value, or operations team permissions within the organization.

Therefore, a strong profile works in both directions: checking the catalog so major control classes are not missed, while feeding business risks back into additional requirements. An added requirement without an ASVS ID can still be a mandatory release condition if the product needs it.

## 4. Verification Levels Serve Risk-Based Selection

ASVS 5.0 has L1, L2, and L3, expanding the requirement set and defense depth. L1 is the minimum starting point; L2 is the target for most applications; L3 aims for the highest protection level. L2 includes applicable L1 requirements; L3 includes all three levels. Level selection must be based on risk; L1 does not automatically require only black-box testing. [Source: ASVS 5.0.0 — Verification Levels](https://raw.githubusercontent.com/OWASP/ASVS/v5.0.0/5.0/en/0x03-What-is-the-ASVS.md).

### 4.1. Selecting a Level and Creating an Applicability Profile

For a service holding sensitive reports, teams should consider data sensitivity, user base, impact of privilege escalation, external integrations, and user expectations before locking a target. Do not select a low level just to fit a budget and then describe it as adequate for all risks.

An internal profile should record version, target level, applicable sections, supplementary requirements, and classification rationale. This is an organizational risk management decision; a level on paper does not raise implementation quality without evidence.

### 4.2. Do Not Equate a Few Advanced Controls with a Higher Full Level

A product with MFA, strong key protection, or an advanced test does not automatically satisfy all applicable requirements of a level. Conversely, a specific risk might demand a control beyond the chosen baseline; teams should not drop it just because it sits outside the minimal plan.

If tailoring the catalog into a custom profile, keep links to original requirements and state scope honestly. Cutting an applicable requirement and marking "fully achieves Level X" misleads readers. An ASVS-based profile and a claim of meeting an ASVS level are two distinct statements that must be clearly separated.

## 5. Versions and Requirement IDs Are Conditions for Traceability

### 5.1. IDs Need Versions

OWASP recommends referencing in the form `v<version>-<chapter>.<section>.<requirement>` because content and numbering can change across versions. For example, the official `v5.0.0-1.2.5` relates to protection against OS command injection. [Source: OWASP ASVS — How to Reference Requirements](https://github.com/OWASP/ASVS#how-to-reference-asvs-requirements).

Do not take the meaning of an ID from an old version and attach it to a new version without cross-checking. Reports or tests stating only "ASVS 1.2.5" without a version will be hard to interpret consistently when the standard changes.

### 5.2. Distinguishing Standard IDs from Product IDs

One standard requirement may need multiple specific conditions to apply to a product. Conversely, one shared mechanism may contribute to satisfying multiple requirements. Mapping relationships are not required to be one-to-one.

```text
Versioned ASVS reference
    ↓ clarify in context of assets and risks
Product requirement with its own ID
    ↓ identify enforcement locations
Design, code, and configuration
    ↓ observe with appropriate methods
Tests/reviews and release-bound evidence
    ↓ scoped decision
Results, findings, and remaining remediation
```

In this lesson, `EXP-*`, `ADOPT-*`, and `AC-*` are illustrative IDs invented by the lesson, not OWASP requirement numbers. They demonstrate how to organize profiles and acceptance criteria. When mapping an additional item from the standard, practitioners must read the exact content/version before concluding the relationship.

## 6. Example: From ASVS Objective to Report Export Requirements

### 6.1. Context and Risks

Consider endpoint `POST /v1/reports/{report_id}/export`, which returns a JSON export. The caller is an authenticated user within a tenant. Risks include unauthorized command execution if inputs control export tools, reading out-of-scope reports, and data exposure via errors/logs.

In this example, `v5.0.0-1.2.5` is used for the goal of preventing OS command injection. The authorization, data, and audit requirements below are supplementary specifications of the example; the lesson does not assign unverified ASVS IDs to them.

| Product ID | Illustrative Requirement | Enforcement Point | Required Evidence |
|---|---|---|---|
| EXP-01 | Only principals permitted to read the exact report of the authoritative tenant may export it. | Authorization service and data query | Valid, same-tenant unauthorized, and cross-tenant cases; no reading/providing report data outside permission |
| EXP-02 | Caller-supplied data must not become a command or expand OS operations; the sample flow uses an in-process exporter. | Exporter and related sinks | Review all in-scope exporter/job call paths and negative input tests with side-effect observation |
| EXP-03 | Accept only report ID and JSON format per contract; storage path and credentials are server-managed. | Schema, service, and storage adapter | Callers cannot choose path/command/credential; out-of-contract fields do not alter destination or permissions |
| EXP-04 | Exports are capped at 1 MiB UTF-8 in the example profile; exceeding the limit must stop cleanly without publishing partial files. | Exporter/writer with byte counter and state | Tests below/at/above threshold, cleanup, and publication state |
| EXP-05 | Actions must be audited with appropriate identifiers without logging report payloads, secrets, or privileged URLs. | API/worker/audit sink | Reconcile outcomes and check sensitive fixture markers across relevant outputs |

The 1 MiB limit and JSON contract are illustrative product decisions, not universal numbers or format requirements mandated by ASVS. `1 MiB = 1,048,576 bytes`.

### 6.2. Reference Implementation Flow

```text
export_report(request):
    context = verified_identity_and_authorized_tenant(request)
    validate_report_id_and_fixed_export_schema(request)
    report = authorize_and_load_exact_report(context, request.report_id)
    content = in_process_json_exporter.stream(report, max_utf8_bytes=1MiB)
    result = store_with_server_owned_target_and_partial_state_policy(content)
    audit_by_report_id_without_sensitive_payload(context, result)
    return authorized_export_result(result)
```

These functions describe responsibilities, not ready-made security APIs. An in-process exporter is only the example's approach; one must verify that libraries, wrappers, or jobs do not silently invoke external tools using caller data. Also verify access permissions on the export after creation; granting export permission does not mean everyone can read the file.

### 6.3. Mapping One Endpoint Is Insufficient for Whole-Application Conclusions

`EXP-02` supports evaluating the reference requirement on the report export flow, yet another file-conversion feature might still invoke OS commands. Evidence must state the exact code/config area and checked paths.

Do not use a special-input test rejected at the API as sole proof that no unauthorized action occurred: the action might have executed before returning the error. Observe the relevant sink, process, or fixture in an isolated environment containing no production data or credentials.

## 7. Verifying with Multiple Evidence Types

### 7.1. Choosing Methods by Requirement

ASVS does not prescribe step-by-step test procedures. Verification may require documentation, code, configuration, accounts, and discussions with developers; running one automated tool is insufficient for all requirements. Reports must state scope, checked items, and gaps. [Source: ASVS 5.0.0 — Assessment and Certification](https://raw.githubusercontent.com/OWASP/ASVS/v5.0.0/5.0/en/0x04-Assessment_and_Certification.md).

For the illustrative profile, evidence can be organized as follows:

| Question to Verify | Appropriate Method | Limitations to Record |
|---|---|---|
| Are report permission rules defined? | Review specification, permission model, and business decisions | Existing documentation does not prove code enforces correctly |
| Do API and worker enforce the same permissions? | Code/config review and integration tests with different principals | One passing HTTP path does not represent all jobs |
| Can callers control commands/export destinations? | Data-flow analysis to sinks and negative tests with observation fixtures | Zero scanner findings does not prove every sink was inspected |
| Are partial files published when exceeding limits? | Boundary tests, fault injection, and storage state observation | Checking response codes alone does not show how content was stored |
| Which release do results apply to? | Reconcile commit, artifact digest, configuration, and environment | Tests on different artifacts/configs require scope re-evaluation |

Methods complement one another. One conclusion may need multiple pieces of evidence, and one automated test can support multiple requirements if observed properties are stated clearly. Do not count the number of tools as the number of verified controls.

### 7.2. Security Decisions and Implementations Must Be Checked Separately

ASVS 5.0 includes requirements to document security decisions and corresponding implementation requirements; verifying a decision is documented and verifying the actual control are two separate tasks. [Source: ASVS 5.0.0 — Documented Security Decisions](https://raw.githubusercontent.com/OWASP/ASVS/v5.0.0/5.0/en/0x03-What-is-the-ASVS.md).

In the example, documentation says tenant comes from the authoritative identity, yet the worker trusts `tenant_id` in the queue payload. Documentation may suffice to know the intended design, while implementation still violates the specification. Do not turn a document review result into PASS for all execution paths.

Conversely, if code currently has a timeout but the team has not defined when it starts, which data it applies to, or expiration behavior, verifiers cannot easily tell whether that value meets the goal. Clarify the decision rather than treating an arbitrary parameter as the acceptance benchmark.

### 7.3. Evidence Records Need Context

A useful record includes: versioned requirement, product requirement, scope, method, fixture data/principal, expected/actual, evidence source, commit/artifact/configuration, timestamp, executor, and related findings. For controls executed by a gateway/provider, record the exact configuration and responsibility at that component.

Do not place secrets, customer data, or privileged URLs in reports just to prove testing occurred. Use synthetic data and redacted outputs per policy; evidence must still suffice for authorized parties to reproduce or re-evaluate the conclusion.

## 8. Statuses, Not-Applicable Items, and Measuring Progress

### 8.1. Profile Statuses Are Not All Passing Conclusions

The table below is a management model proposed by this lesson, not a mandatory ASVS status list:

| Internal Status | Interpretation | Use When Reporting Compliance |
|---|---|---|
| PASS | Sufficient evidence exists for the requirement within stated scope | Counted as met for that scope/version |
| FAIL | Condition violates the requirement | Retain finding and remediation; not counted as met |
| NOT_VERIFIED | Not yet executed or insufficient evidence | No conclusion yet; not treated as clean |
| BLOCKED | Cannot verify due to missing permissions, environment, or dependencies | Record cause and resolution owner; not counted as met |
| NOT_APPLICABLE | Applicability condition genuinely absent, with confirmed rationale | Record rationale and scope; do not use to mask missing implementation |
| RISK_ACCEPTED | Accountable authority accepts residual risk per profile | Separate operational decision; does not auto-convert FAIL to PASS |

A requirement may only be marked PASS for the evidenced portion. If one in-scope path still violates it, do not use another endpoint's result to mark the whole requirement passed. Splitting sub-scopes can aid tracking, but overall reporting must reflect remaining gaps.

### 8.2. Not Applicable Must Differ from Not Done

For example: a protocol genuinely unused by the product may lead to a conditionally not-applicable group of requirements after confirming scope and integration paths. Lack of control implementation, missing test accounts, or lack of source access are not equivalent reasons.

Using an external provider does not automatically eliminate risk. Identify which controls the provider is responsible for, what the application relies upon, and what evidence supports those conditions. Do not assume all authentication items can be excluded because "an identity provider is used."

Not-applicable justifications must be revisited when adding features, changing protocols, opening client channels, or altering architecture. An N/A record from an older release is not a permanent exemption.

### 8.3. Separating Evaluation Rate from Compliance Rate

Suppose a test profile has 100 reference rows: 10 confirmed not applicable, 70 PASS, 5 FAIL, and 15 not verified/blocked. These are invented numbers to illustrate measurement, not the requirement count of an actual ASVS level.

```text
Applicable count = 100 - 10 = 90
Concluded PASS/FAIL = 70 + 5 = 75

Evaluation coverage = 75 / 90 ≈ 83.3%
Compliance rate within applicable scope = 70 / 90 ≈ 77.8%
```

If 2 of the 5 FAILs have risk accepted, the PASS count remains 70. If the 15 rows lacking evidence are dropped from the denominator, the ratio misleads readers into thinking the profile is more complete than reality.

Even a high percentage does not show whether residual risk is acceptable. One FAIL regarding tenant data read permissions can outweigh many other PASS items. Release decisions must consider mandatory requirements, impact, and acceptance authority; do not use percentages to offset severe violations.

## 9. Using ASVS Across the Development Lifecycle and Acceptance

### 9.1. A Reviewable Adoption Flow

```text
Assets + threat model + product obligations
                    ↓
ASVS version + target level + justified scope
                    ↓
Map source requirements → product requirements → owners
                    ↓
Control design + documented decisions
                    ↓
Code/config + tests/reviews per acceptance criteria
                    ↓
Evidence matching exact artifact and environment
                    ↓
Report PASS/FAIL/unknowns/N/A + remediation
                    ↓
Release decision and re-evaluation when conditions change
```

This is a workflow suggested by this lesson for applying the standard within the security requirements module; it is not a CI/CD pipeline mandated by ASVS. Teams may use another workflow as long as scope, requirement semantics, and conclusion reliability are preserved.

### 9.2. Acceptance Clauses Must Be Specific Enough

Weak requests are "passes OWASP" or "zero high scanner bugs." A more concrete profile can state: which application and supporting control-enforcing components are in scope; which version/level is used; what assessors have access to; which applicable rows and evidence the report covers; and how violations/N/A/exceptions are handled.

For the reporting service, specify the API, export worker, storage adapter, gateway if it enforces relevant controls, and acceptance environment configuration. Do not use a single-tenant report as sufficient evidence for a new multi-tenant release if assumptions have changed.

Distinguish "having an ASVS assessment report" from "being certified by OWASP." OWASP does not certify vendors, verifiers, or software; third-party assurance claims are not official certifications endorsed by OWASP. [Source: ASVS 5.0.0 — OWASP's Stance on Certifications](https://raw.githubusercontent.com/OWASP/ASVS/v5.0.0/5.0/en/0x04-Assessment_and_Certification.md).

### 9.3. Re-evaluating Upon Change

When changing standard versions, do not just swap labels in reports: inspect which mappings and contents changed. When changing code, features, providers, permission configs, or topology, determine which evidence became invalid and re-verify affected parts.

Rollback is also a decision regarding the active artifact and policy. A previously assessed release may no longer be acceptable when new risks emerge or configurations have changed. The profile must state validity conditions rather than treating an old PASS mark as a lasting waiver.

## 10. Requirements for a Quality ASVS Adoption Profile

The `ADOPT-*` IDs below are illustrative profile management requirements from this lesson. They are not new OWASP requirements or levels and do not replace the chosen catalog.

| ID | Illustrative Profile Requirement | Verification Evidence |
|---|---|---|
| ADOPT-01 | Must record version, target level, system/environment, and dependent components enforcing controls. | AC-01: readers know exact conclusion scope and standard source. |
| ADOPT-02 | ASVS IDs must include version and preserve semantics; product requirements have separate IDs, not masquerading as standard IDs. | AC-02: verified references reconcile with corresponding product content. |
| ADOPT-03 | Security decisions and implementations must have separate evidence, tied to owners and enforcement points. | AC-03: accurate docs with a mis-authorized worker still yield an implementation FAIL. |
| ADOPT-04 | Methods must fit requirements; scanners or single-endpoint tests do not automatically represent all in-scope controls/paths. | AC-04: valid cases, negative cases, and relevant sinks/side effects are observed. |
| ADOPT-05 | N/A must have confirmed justification; not verified, blocked, and risk accepted must not count as PASS. | AC-05: difficult statuses do not turn into clean results. |
| ADOPT-06 | Evidence must be bound to revision/artifact/configuration/environment and method; relevant changes must trigger re-evaluation. | AC-06: stale reports or differing configurations are not auto-reused. |
| ADOPT-07 | Reports must show denominators, unknowns, findings, and claim limits; do not describe third-party assessments as OWASP-certified. | AC-07: illustrative metrics calculate accurately and claims match evidence sources. |
| ADOPT-08 | Acceptance must specify accountable parties, agreed scope, residual remediation, and verifiable acceptance conditions. | AC-08: vendor and recipient understand the same outputs and boundaries. |

## 11. Test and Acceptance Criteria Examples

### 11.1. Scope of Illustrative Cases

The cases below check how the profile is organized and certain requirements of the report export flow. They are not a complete ASVS test suite and are insufficient to claim an application meets a level. Use fixture docs/builds, synthetic data, and authorized observation tools.

**AC-01 — Lock version and scope, traces to ADOPT-01.**

Given a profile stating only "ASVS level 2"; when reviewing the plan; then version, system, environment, and related components must be added before using it for acceptance. Test adding a control-bearing worker/gateway to the architecture; the profile must state where they are verified instead of assuming the API report covers them.

**AC-02 — Reference IDs and semantics, traces to ADOPT-02.**

Cross-check `v5.0.0-1.2.5` against the standard source, then check what contribution `EXP-02` describes toward that goal. Test a record using an unversioned ID or copied meaning from another version; unverified records must not be treated as complete mappings. `EXP-01–05` must be recognized as product IDs, not extra OWASP items invented by the lesson.

**AC-03 — Documentation and execution, traces to ADOPT-03.**

Given a specification stating tenant comes from context while a fixture worker trusts tenant in the payload. Document review may confirm the decision is stated, while cross-tenant tests must show implementation fails. After fixing, test both API and worker with valid/unauthorized principals; do not treat updating documentation as proof of code fixes.

**AC-04 — Verifying at points of impact, traces to ADOPT-04.**

For `EXP-02/03`, send fixture inputs with special characters and out-of-contract format/path/command values, observing the exporter/sink in a sandbox. No unauthorized operations may occur before or after error responses. Also test valid JSON cases and exports below/at/above 1 MiB for `EXP-04`; returning an error only after publishing a partial file fails. Results of this case must state the exact tested flow and not represent other OS-invoking features in the application.

**AC-05 — Statuses and N/A, traces to ADOPT-05.**

Create records lacking environment access, missing tests, and a FAIL with an accepted risk decision. No record may be turned into PASS or N/A just to complete the table. A valid N/A must have the non-applicable condition, confirmer, and scope; when a new feature changes the condition, the record must be re-evaluated.

**AC-06 — Evidence and change, traces to ADOPT-06.**

Assess artifact A then attempt to reuse the same report for artifact B or an environment with different gateway/permission configs. The profile management system must detect differences and identify parts requiring re-verification. When changing ASVS versions, mappings must be reconciled rather than merely replacing version strings; retained evidence must be explained by scope.

**AC-07 — Metrics and claim limits, traces to ADOPT-07.**

Use the 100-row dataset from section 8: must calculate 90 applicable, 75 concluded, ~83.3% coverage, and ~77.8% compliance rate. Accepting risk on 2 FAILs must not increase the PASS count. The report must display the 15 inconclusive rows and the FAILs, without claiming full achievement of the target level or "OWASP certification" from these numbers.

**AC-08 — Acceptance outputs, traces to ADOPT-08.**

Both parties use the same version/scope profile, evidence conditions, owners, and finding-handling rules. Test a report that only lists bugs without stating checked requirements, or a report failing to identify artifact/environment; that output is insufficient under the illustrative contract. The complete version must let recipients see what passed, failed, remains unknown, and who owns remediation.

### 11.2. Acceptance Conditions of the Example

Records `ADOPT-01–08` need corresponding evidence; `EXP-01–05` need verification within the stated feature scope. Concluding for the whole application or target ASVS level still requires assessing all applicable requirements of that standard profile, rather than extrapolating from these eight illustrative cases.

These cases are acceptance specifications for implementers to execute. The lesson does not claim to have run them on a specific product, completed an assessment, or achieved an ASVS level.

## 12. Boundaries to Keep Clear and Reference Sources

ASVS helps establish a foundation of requirements and verification, yet it does not automatically choose all business policies, perform the entire threat model, execute tests, or make decisions for risk owners. Additional activities and guidance sources are needed to implement, operate, protect infrastructure, and respond to incidents per system scope.

Useful evidence must connect a control objective with product specification, enforcement point, method, and tested artifact. A PASS list lacking scope or a certificate failing to cite the assessment basis does not replace that chain.

Official sources used for standard statements in this lesson:

- [OWASP ASVS Overview](https://asvs.owasp.org/): objectives and context for using the standard.
- [OWASP ASVS repository](https://github.com/OWASP/ASVS): releases and how to reference versioned IDs.
- [ASVS 5.0.0 — What is the ASVS?](https://raw.githubusercontent.com/OWASP/ASVS/v5.0.0/5.0/en/0x03-What-is-the-ASVS.md): scope, verification levels, and documented security decisions.
- [ASVS 5.0.0 — Assessment and Certification](https://raw.githubusercontent.com/OWASP/ASVS/v5.0.0/5.0/en/0x04-Assessment_and_Certification.md): verification mechanisms, reporting, and certification claim limits.

The status models, numbers, EXP/ADOPT requirements, and AC tests are illustrative designs of this lesson. They help translate ASVS goals into concrete, reviewable work while keeping clear what is standard content and what is a decision requiring organizational accountability.
