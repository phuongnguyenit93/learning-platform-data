# Security Control Mapping

An organization has enabled MFA, established an account provisioning workflow, and logs sign-ins. When asked which requirements those measures satisfy, the IAM team holds three disconnected lists: customer requirements, framework control names, and deployed configurations. Without clear links, the same evidence gets collected repeatedly while a critical requirement goes overlooked.

**Security control mapping** is the practice of identifying and documenting relationships among requirements, objectives, or controls from different sources. In IAM practice, this work must also connect to implementation details and assessment evidence so others can verify the basis for each conclusion.

NIST describes Online Informative References — OLIR — as a structured way to express relationships between concepts across security, privacy, and related documents. See [NIST IR 8278 Rev. 1](https://csrc.nist.gov/pubs/ir/8278/r1/final). However, having a reference relationship does not mean two requirements are equivalent or that a system satisfies the requirement.

## 1. Separating Five Information Layers

To avoid turning a mapping spreadsheet into a list of product names, separate these layers:

| Layer | Question to Answer | Self-Constructed IAM Example |
|---|---|---|
| Requirement or desired outcome | What must be achieved, and for what scope? | Former employees can no longer use the document portal |
| Control | What risk-management measure does the organization use? | Account and permission revocation workflow upon employment termination |
| Implementation | Where and how is the measure realized? | Receive HR event, disable IdP account, handle app permissions and sessions |
| Evidence | What data shows the implementation took place? | Input event, processing result, and access-check timestamp |
| Assessment result | Is the evidence sufficient and does behavior meet criteria? | Test case meets or misses internal SLA |

A policy describing a workflow does not prove the workflow runs. A configuration screenshot proves something at capture time, not that every in-scope account goes through it. An IdP account-disable log also does not prove applications stopped accepting existing sessions.

The running example throughout this lesson is a hypothetical organization's document portal. Internal control IDs, time limits, schemas, and illustrative conclusions are constructed for this lesson; they are not default requirements of any framework.

## 2. Lock Scope and Versions Before Linking Relationships

Every mapping row must be interpreted within a defined scope. For the document portal, the IAM team must specify whether it covers employees, contractors, administrators, or workload identities; production or test environments; which tenants; which login paths; and which assessment period.

If only SSO employee logins were examined, those results cannot justify conclusions about local admin accounts or background service accounts. If the app has emergency-access mechanisms, handle them within an appropriate scope rather than forgetting them due to infrequent use.

For source documents, record at least title, version, element ID, and where the text was obtained. Never record just `AC-2` without the catalog name: a control ID is only meaningful within its namespace and version.

NIST SP 800-53 Rev. 5 is a control catalog; CSF 2.0 describes high-level cybersecurity outcomes without prescribing a single way to achieve them. The two sources differ in granularity, so linking them requires considering purpose and scope. See [SP 800-53 Rev. 5](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final) and [NIST CSF 2.0](https://nvlpubs.nist.gov/nistpubs/CSWP/NIST.CSWP.29.pdf).

Beyond major revisions, catalogs can receive minor updates. The SP 800-53 publication page notes Release 5.2.0 in 2025. When building real mappings, pin the exact data release used and track changes; writing only "Rev. 5" may be insufficient to reproduce a comparison later. Source: [NIST SP 800-53 update details](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final).

## 3. Decomposing Broad Requirements into Testable Parts

A requirement like "manage access securely" is too broad to evaluate directly. In the document portal example, the project team splits it into concrete requirements:

| Internal ID | Illustrative Requirement | Subject of Inspection |
|---|---|---|
| `REQ-IAM-01` | New employee accounts receive permissions only after approval | Access requests, approvers, actual permissions |
| `REQ-IAM-02` | Admin logins must go through MFA per org policy | Admin login paths and exceptions |
| `REQ-IAM-03` | Document APIs restrict actions by permission and tenant scope | Authorization decisions per resource |
| `REQ-IAM-04` | Requesters of special privileges cannot self-approve requests | Requester and approver relationship |
| `REQ-IAM-05` | Offboarded employees' access is handled within the approved internal SLA | Accounts, permissions, sessions, and related paths |

These requirements can be decomposed further. For instance, `REQ-IAM-05` must define when the clock starts, the list of in-scope systems, and how blocked access is confirmed. Saying "disable within 15 minutes" stays ambiguous if HR and the IAM team use two different starting timestamps.

If the organization picks 15 minutes for this example, that is an internal parameter requiring approval under its risk context. Do not attribute that number to NIST or a framework merely because the requirement maps to a control in that framework.

## 4. Mapping Relationships Are Usually Many-to-Many

One internal control can support multiple requirements; one broad requirement may need multiple controls. The project team must record direction and meaning of relationships rather than dropping checkmarks into a large grid.

To illustrate, this lesson uses three internal labels:

| Label | Meaning in This Lesson |
|---|---|
| `SUPPORTS_PART` | Control supports part of the referenced text; gaps must be stated |
| `SUPPORTS` | Evidence shows the control supports the referenced objective within stated scope |
| `NO_RELEVANT_LINK` | Reviewed and found no relevant relationship within that scope |

These are not standard OLIR or OSCAL values. A `SUPPORTS` relationship in the example also does not mean "fully satisfies requirement" or "assessed as passing." Mapping and operational assessment are two distinct decisions.

NIST notes that crosswalks only indicate general relatedness between controls; equivalence must not be inferred solely from relationship tables, and mappings are not always one-to-one. Source: [SP 800-53 notes on mappings and crosswalks](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final).

For example, the control "disable IdP account upon receiving termination event" supports account lifecycle management. Yet if document-portal sessions remain valid for another hour, that control only partially supports the goal "stop access within 15 minutes." The team must document the session gap rather than renaming the control to match the requirement and calling it done.

Never infer transitive equivalence: A relates to B and B relates to C does not prove A satisfies C. A may relate to the account-management part of B, while C relates to a separate privilege-review part of B.

## 5. An Annotated IAM Mapping Table

The reference IDs below illustrate documentation structure: SP 800-53 Rev. 5 includes AC-2 for account management, AC-3 for access enforcement, AC-5 for separation of duties, and AC-6 for least privilege. IA-2(1) covers MFA for privileged accounts. Catalog details can be cross-checked via [NIST's SP 800-53 OSCAL tools and catalog sources](https://pages.nist.gov/oscal-tools/demos/csx/baseline-reviewer/).

In CSF 2.0, PR.AA-01 covers managing identities and credentials; PR.AA-03 covers authentication; PR.AA-05 covers defining, managing, enforcing, and reviewing permissions with least privilege and separation of duties. Source: [CSF 2.0, Appendix A](https://nvlpubs.nist.gov/nistpubs/CSWP/NIST.CSWP.29.pdf).

**The table below is an analytical proposal for a hypothetical system, not an official NIST crosswalk.** Every relationship still requires responsible reviewers to verify against source text and exact scope.

| Internal Control | References Considered | Supported Portion | Gaps Needing Follow-Up Assessment |
|---|---|---|---|
| `CTL-IAM-01`: approve, provision, and revoke employee accounts | AC-2; PR.AA-01 | Part of account and identity lifecycle | Contractor, emergency, and workload accounts need separate scope |
| `CTL-IAM-02`: MFA on admin login paths | IA-2(1); PR.AA-03 | Authentication for in-scope admin accounts | Must check local login paths and recovery mechanisms |
| `CTL-IAM-03`: API authorization policy by tenant and action | AC-3; AC-6; PR.AA-05 | App-level enforcement and action scoping | Does not prove permissions were reviewed or initially granted properly |
| `CTL-IAM-04`: block requesters from self-approving special privileges | AC-5; PR.AA-05 | One identified separation-of-duties conflict | Does not cover every conflicting duty pair across the org |
| `CTL-IAM-05`: periodic permission reviews for document portal | AC-2; AC-6; PR.AA-05 | Confirming permission need and handling excess access | Must prove revocation decisions were actually executed |

This example shows PR.AA-05 is not solved solely by API permission checks. The portal also needs to know how permissions are managed, reviewed, and adjusted. Conversely, a paper-based permission review campaign does not replace API-level enforcement.

In a real record, each reference cell may need splitting into separate rows to record source, rationale, and review outcomes. Avoid forcing all relationships of one control into one blanket conclusion when levels of support differ.

## 6. Keeping Records Traceable and Re-Verifiable

A record must let others locate source text, understand the rationale, identify owners, and see how far assessment has progressed. The YAML template below is an **illustrative internal schema**, not a valid OSCAL document by default:

```yaml
mappingId: MAP-IAM-005
mappingRevision: 2
internalRequirement: REQ-IAM-05
internalControl: CTL-IAM-01
scope:
  system: document-portal
  environment: production
  identityPopulation: employees
  accessPaths:
    - workforce-sso
  exclusions:
    - contractor-accounts
    - workload-identities
reference:
  document: NIST-SP-800-53
  revision: "5"
  element: AC-2
  source: https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final
relationship: SUPPORTS_PART
rationale: >
  Employee offboarding account handling workflow;
  ending access via active application sessions is not yet verified.
localParameters:
  accessTerminationTargetMinutes: 15
  timingStart: validated-termination-event-received
ownership:
  controlOwner: workforce-iam-team
  applicationOwner: document-portal-team
mappingReview:
  state: DRAFT
  requiredReviewer: security-controls-team
implementation:
  state: PARTIAL
assessment:
  state: NOT_ASSESSED
evidencePlan:
  - termination-event-reference
  - idp-account-disable-result
  - application-access-rejection-result
knownGap: Existing application sessions require additional verification.
```

Values such as system names and owners are synthetic data; the `source` field uses a real publication URL to illustrate source tracking. In operations, records should also include a specific catalog release ID or integrity hash to identify the exact text compared.

`mappingReview.state`, `implementation.state`, and `assessment.state` are intentionally separated. A mapping can be review-approved while implementation remains incomplete; implementation can finish before assessment occurs; a previously passing assessment may need re-running after significant changes.

Never use a single `compliant: true` field as the sole summary for all these states. If an aggregated reporting status is needed, the organization must define clear derivation rules and preserve traceability back to underlying facts.

## 7. Turning Mappings into an Assessment Plan

NIST SP 800-53A Rev. 5 provides assessment methods and procedures aligned with SP 800-53 Rev. 5. It helps organizations build assessment plans and analyze results rather than merely listing existing controls. Source: [SP 800-53A Rev. 5](https://csrc.nist.gov/pubs/sp/800/53/a/r5/final).

In the example, the team can combine examining artifacts, interviewing implementers, and testing system behavior. Each provides a distinct perspective:

| Illustrative Activity | What It Can Clarify | What Alone Is Insufficient to Conclude |
|---|---|---|
| Review offboarding workflow and integration config | Flow design, integration points, and ownership | Every real execution succeeded |
| Interview HR, IAM, and app teams | Event receipt, error handling, exception paths | Software behaves properly across all branches |
| Run a controlled offboarding test | Account-disable timestamp and post-action access | Entire account population in period is covered |
| Reconcile processing data for the period | Missing events, failures, or SLA breaches | Every success log reflects truly blocked access |

A solid plan defines population, sampling or full coverage, assessment period, pass criteria, and conclusion limits. One successful test case does not automatically represent every employee, every app, and every session type.

### Tracing an Offboarding Scenario

Suppose the organization sets an internal goal to stop access within 15 minutes of receiving a validated event. The assessment team collects:

```text
t0 = timestamp when system receives valid termination event
t1 = timestamp when IdP confirms account disabled
t2 = timestamp when document portal denies access on an active session
```

If `t1 - t0 = 2 minutes` yet `t2 - t0 = 47 minutes`, you cannot conclude the access-stop target was met from IdP logs alone. That result pinpoints where to investigate application sessions or access decisions.

If `t2` cannot be measured, the proper conclusion is insufficient evidence for that part. Never substitute `t1` for `t2`, as the two timestamps represent two different events.

The plan must also cover failure scenarios: unresponsive target apps, duplicate HR events, retried revocation jobs, or multi-tenant accounts. Chosen cases must reflect actual design and risks within the assessment scope.

## 8. Shared Controls and Party Responsibilities

In SSO environments, part of a control runs at the shared IdP, part at the application, and part in organizational processes. A vendor offering a feature does not mean the customer configured and uses it properly.

For example, for admin-login MFA, the project team can document responsibilities:

| Party | Share of Responsibility in Example | Evidence to Cross-Check |
|---|---|---|
| IdP operator | Provide and operate authentication mechanism | Service-scope docs and appropriate operational info |
| Organization IAM team | Configure policies applied to admin groups | Actual settings, targeted groups, exception list |
| Application team | Constrain admin login paths and consume auth outcomes | Tests of SSO, local login, and emergency access |
| Business owner | Determine who needs admin rights, approve exceptions | Access grant decisions and review results |

A vendor report can be referenced for the portion they operate, yet does not replace evidence covering the organization's own admin groups. If local accounts remain reachable without the configured policy, the mapping table must reflect that gap.

For workload identities, implementation questions differ completely from human accounts: who owns the workload, how credentials are issued, how resource permissions are scoped, and how access is revoked at workload end-of-life. Never cite "MFA enabled for employees" as evidence for workload controls.

## 9. Managing Evidence, Gaps, and Exceptions

An evidence reference needs scope and timestamp to show what it proves. For access-review results, this may require campaign ID, population list, reviewers, decisions, and execution results of revocations. A file merely saying "review completed" does not show excess privileges were handled.

IAM evidence can contain sensitive information. Mapping records should reference an access-controlled evidence repository rather than copying access tokens, secret keys, or full personal profiles into shared spreadsheets. Viewers of summary dashboards do not automatically gain permission to read all raw evidence.

When gaps are found, distinguish:

| Internal Status | Interpretation |
|---|---|
| Not implemented | Required measure is missing |
| Partially implemented | Partially present, yet misses scope or criteria |
| Insufficient evidence | Lacks basis to assess claimed portion |
| Assessed fail | Data shows behavior fails criteria |
| Not applicable | Reviewed and properly approved scope rationale exists |
| Approved exception | Risk-treatment decision exists for deviation within defined window |

An exception does not turn an unmet requirement into a satisfied one. For instance, temporarily accepting an emergency account outside MFA policy must preserve the deviation description, approver, usage bounds, and review date.

A "not applicable" conclusion also requires rationale. Currently lacking evidence or not yet finding an owner is not a reason to drop a requirement from scope.

## 10. Automation and Change Management

NIST's OSCAL provides machine-readable models to represent catalogs, control selection and tailoring, system implementation, and assessment plans and results. This structure supports linking across information layers. See [OSCAL — Layers and Models](https://pages.nist.gov/OSCAL/learn/concepts/layer/).

Automation can catch nonexistent control IDs, unsourced relationships, blank owners, or expired evidence per org rules. However, valid YAML with all fields populated does not prove the mapping rationale is substantively sound.

In the document portal example, the project team can enforce data checks:

- Every referenced requirement, control, and evidence ID must exist in its registry.
- Every relationship includes source document, version, scope, and rationale.
- `SUPPORTS_PART` relationships describe supported parts and remaining gaps.
- Passing assessment states link to results and evidence for the exact scope and period.
- Changes to policies, apps, user populations, or catalogs trigger reviews of affected relationships.

These rules are an illustrative registry design. When adopting OSCAL or other tools, adhere to the chosen format's schema and semantics; never call custom-field YAML "OSCAL" just because it contains NIST IDs.

Mappings also require history. If a control is split, merged, or reworded in a new catalog release, the team must review existing relationships. Never just bump a version field and assume all old conclusions remain valid.

When using external crosswalks, know who authored them, which version they target, when they were updated, and whether they passed internal review. NIST's FAQ notes that community catalog Informative References carry no warranty or implied endorsement by NIST; users must validate them for implementation decisions. Source: [NIST OLIR FAQs](https://csrc.nist.gov/projects/olir/faqs).

## 11. Reporting Progress Without Equating It to Security

Suppose the registry holds 20 in-scope IAM requirements. All 20 have mapping links, yet only 12 are fully implemented and 9 passed assessment with current evidence. Reporting "100% mapped" only describes completeness of the relationship table, not that 100% of requirements are met.

The team should separate metrics: requirements mapped, relationships reviewed, implementation status, assessment outcomes, gaps, and evidence age. When reporting percentages, publish the denominator, scope, and how N/A requirements are treated.

Row-count metrics can also distort priorities. One requirement on revoking admin privileges may outweigh many minor documentation items, yet counts as just one row. Gap-remediation decisions must weigh impact and risk, not optimize for the percentage of green rows.

## 12. Practice Exercises

### Scenario 1: Enabling MFA and Claiming Full IAM Compliance

A team provides a screenshot of IdP MFA settings and marks all provisioning, revocation, API authorization, and privilege-review requirements complete. Identify the conflated information layers and the evidence needed.

**Hint:** Authentication, account lifecycle, permission enforcement, and privilege review serve different goals. A config screenshot only supports conclusions within its specific scope.

### Scenario 2: Fast IdP Disable, Lingering App Session

Logs show the account disabled after two minutes. An existing session still reads documents 30 minutes later, against an internal target of 15 minutes from receiving a valid event. Write the conclusion and gap description without dismissing what worked well.

**Hint:** Separately record the IdP success and the failure to meet the app access-stop target. Never use one timestamp to stand in for another event.

### Scenario 3: Upgrading Framework Versions

A tool imports a new catalog and preserves all old mapping conclusions. Several source elements were merged or modified. Propose how to identify relationships needing review and preserve historical assessment results.

**Hint:** Pin versions per relationship and assessment run, diff content changes, record review decisions, and never silently rewrite history into the new version.

Security control mapping is valuable when it answers: which requirement is addressed by which control, within what scope, who owns it, how it is implemented, and what evidence supports the conclusion. A table packed with links is only useful when those questions remain verifiable.
