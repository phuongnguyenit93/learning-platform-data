# OWASP ASVS — Application Security Verification Framework

## 1. Objective and Scope

The OWASP Application Security Verification Standard, commonly written as ASVS, provides a set of requirements used to guide the design, development, and verification of application security. In the context of web applications and related services, ASVS helps project teams clearly describe the controls needed and organize evidence to evaluate them.

The value of ASVS lies in its ability to turn goals such as "protect accounts," "isolate tenants," or "prevent data leakage" into requirements that can be reviewed and verified. Creating a checklist table does not prove that the system meets the standard; each conclusion requires appropriate scope, methodology, and evidence.

In the **Verification framework** chapter, this lesson connects information security objectives and threat models with specific requirements for authentication, authorization, data, logging, and recovery. The focus is on how to use ASVS across the development lifecycle, from selecting an applicable profile to architecture traceability, testing, and risk decisions.

After this lesson, learners will be able to:

- Distinguish ASVS from risk catalogs, scanning tools, and certifications.
- Select a version, verification level, and scope with proper justification.
- Assess applicability and execution responsibility.
- Translate standard requirements into measurable and verifiable project requirements.
- Manage evidence, assessment statuses, exceptions, and changes over time.

This lesson presents a methodology for using ASVS without prescribing a specific version. The control group names in the lesson are thematic interpretations, not the chapter catalog or requirement numbering of a specific version. During implementation, exact requirement wording and identifiers must be taken from the official version selected by the project.

## 2. What Questions Does ASVS Answer?

### 2.1. Distinguishing Different Types of Security Inputs

| Component | Primary Question | Useful Output |
| --- | --- | --- |
| Information security objectives | Which assets and properties need protection? | Security objectives and priorities |
| Threat model | Who can break the objectives and through which paths? | Scenarios and trust boundaries |
| ASVS | Which verification requirements need to be considered under the chosen profile? | Requirement baseline and references |
| Project requirements | How must the specific system behave? | Conditions, limits, enforcement points, and acceptance criteria |
| Testing, review, and deployment assessment | Is there evidence that the requirement is implemented? | Scoped verification results |
| Risk decision | Which gaps are remediated or accepted, and by whom? | Actions, accountability, and deadlines |

ASVS does not replace understanding the assets and business domain. A multi-tenant application still needs authorization requirements for its own objects, actions, and permission lifecycles.

### 2.2. ASVS and OWASP Top 10 Serve Different Roles

A risk catalog helps identify and communicate commonly emphasized problem areas. ASVS provides a set of requirements for organizing deeper verification.

One should not use the number of categories in a risk catalog as the denominator for ASVS verification. Nor is there an assumption that a finding or a requirement maps to exactly one risk category.

A team can use a risk catalog for communication, use threat modeling to identify system-specific scenarios, and use ASVS to build a verification baseline. These tools complement one another.

### 2.3. ASVS Is Not a Single Scan Command

Some requirements can be supported by automated testing, while others require design review, configuration inspection, code analysis, context-aware testing, or exercises.

For example:

- Checking permissions on an object requires knowing the subject, tenant, and policy.
- Key management requires evidence of origin, permissions, and lifecycle.
- Limiting logged data requires inspecting both the application and the observability pipeline.
- Ensuring recovery does not reopen permissions requires verifying behavior after restore.
- Change processes require evidence of accountability and execution authority.

A scanner reporting no findings only provides evidence within the scope it reached and checked. It does not automatically establish compliance with all ASVS requirements.

### 2.4. Compliance Assessment and Certification Are Two Different Concepts

An internal report may describe the degree to which an ASVS profile is met. It must state the assessor, methodology, scope, version, and limitations.

Do not extrapolate from filling out a checklist or completing a round of testing into an unsubstantiated certification claim. Any assurance statement must accurately match its issuing source, scope, and actual evidence.

## 3. Locking Down Version and Verification Level

### 3.1. Version Is Part of the Reference

Numbering, wording, organization, and requirement allocation can change between versions. A requirement ID without a version can cause misunderstandings.

> **AV-PROFILE-01:** The applicability profile must clearly record the ASVS version, target verification level, system scope, and project profile revision. Requirement references must identify the exact content of the selected version.

Do not take an old checklist and simply rename the version. When upgrading versions, evaluate changes in semantics and scope rather than only changing identifiers.

An internal reference format can be:

```text
ASVS@<standard-version>:<requirement-id-from-that-version>
```

This is an illustrative project convention, not an assertion of ASVS's official identifier syntax.

### 3.2. Understanding Levels L1, L2, and L3

ASVS is used with verification levels L1, L2, and L3. At a high level:

| Level | Selection Guidance | Pitfalls to Avoid |
| --- | --- | --- |
| L1 | An initial verification baseline for the controls specified by this level | Assuming only running tools is needed or design knowledge is unnecessary |
| L2 | Deeper verification scope for applications with significant protection needs | Assuming the level name alone proves safety for sensitive data |
| L3 | Higher assurance level when impact and risk demand stricter verification | Assuming it means absolute guarantee or replaces all business requirements |

Exact definitions and the requirement set for each level must be taken from the locked version. When using the cumulative nature of levels, applicable requirements from lower levels within scope must be addressed, not only the incremental ones.

Do not treat L1, L2, and L3 as names of three scanner products or three organizational maturity levels. They serve to determine the application verification level.

### 3.3. Selecting Level by Risk and Boundaries

Consider:

- Data types, scale, and consequences if exposed or modified.
- Value of accounts and operations.
- Accessibility from untrusted sources.
- Tenant model, third parties, and integrations.
- Availability impact and recoverability.
- Established contractual or internal requirements.

Do not pick a level solely because "the project is small" or "it's only an API." A service with few endpoints can still hold critical data or privileges.

If only a subset of requirements is selected for checking, it must be described as the corresponding assessment profile or scope. Do not claim full achievement of a level if applicable requirements of that level are skipped or lack evidence.

## 4. Building an Applicability Profile

### 4.1. Scope Must Identify the Target

A profile should describe:

- Covered services, interfaces, and components.
- Environment, artifact, or configuration revision.
- Tenants, roles, and critical business flows.
- Relevant providers or shared components.
- Excluded parts and their rationale.
- Included ASVS requirements along with additional domain-specific requirements.
- Owners, assessors, and re-review conditions.

An application may include a frontend, API, worker, queue, storage, and admin portal. Assessing only the frontend does not automatically cover the remaining components.

### 4.2. Applicability and Verification Results Must Be Separated

Each requirement needs an applicability decision:

- Directly applicable.
- Applicable, with shared responsibility or delegated to another component.
- Not applicable with specific justification.
- Insufficient information to determine.

Only after that are verification results evaluated for the applicable portion.

> **AV-APPLY-01:** A requirement must not be marked not applicable merely because it is not yet implemented, tools cannot check it, or another party is responsible. A not-applicable decision must have rationale, evidence, and confirmation from an accountable person.

For example, the system lacking mandatory auditing is a control gap, not evidence that audit requirements do not apply.

### 4.3. Shared Responsibility Does Not Erase Requirements

| Situation | Responsibility to Clarify | False Conclusion to Avoid |
| --- | --- | --- |
| Using an identity provider | Account lifecycle, login flow, tokens, and verification at the application | All authentication requirements are not applicable |
| TLS terminated at gateway | Peer configuration, hop to backend, and bypass paths | All downstream connections are protected |
| Logs sent to observability service | Data emitted by app, filtering, read permissions, and retention | Provider automatically prevents any secret from being logged |
| Using a secret manager | Workload permissions, secret source, rotation, and how the app uses them | No need to check credentials in code or logs |
| Platform-managed storage | Object permissions, download path, lifecycle, and backup | Files cannot be accessed unauthorizedly |

Provider evidence can support the corresponding share of responsibility. It does not automatically prove that the application's configuration and integration are correct.

### 4.4. Condensed Profile Example

```yaml
profileId: customer-export-security-profile
profileRevision: "3"
standard:
  name: OWASP ASVS
  version: "<selected-official-version>"
  targetLevel: L2
scope:
  application: customer-platform
  environment: pre-production
  components:
    - api
    - export-worker
    - download-gateway
    - storage-integration
requirements:
  - standardReference: "<exact-reference-from-selected-version>"
    projectRequirements:
      - SR-EXPORT-AUTHZ-01
      - SR-EXPORT-DOWNLOAD-01
    applicability: APPLICABLE
    owner: customer-platform-team
```

The `version` and `standardReference` fields are placeholders and must be populated from the actual version. The schema is a profile management example, not a mandatory ASVS format.

## 5. Translating Standard Requirements into Project Specifications

### 5.1. Preserve Original Meaning, Add Context

Do not replace a standard requirement with a shortened sentence that drops critical conditions. Retain the original reference, then supplement it with:

1. Application objects and subjects.
2. Applicable scenarios.
3. Mandatory behavior and behavior that must be denied.
4. Measurable limits.
5. Enforcement points.
6. Verification methods and evidence.
7. Owners and change conditions.

One standard requirement can lead to multiple project requirements. One project requirement can also support multiple references if justified. Do not force a one-to-one mapping just to make the table shorter.

### 5.2. Multi-Tenant and Data Export Example

Suppose a customer platform has an API to create data export jobs, a worker that generates files, and a download gateway. Threat modeling identifies risks of cross-tenant access, privilege loss while a job is queued, and download URLs outliving permissions.

The IDs below are **illustrative internal IDs**, not ASVS numbering:

> **SR-EXPORT-AUTHZ-01:** Every operation to create, view, cancel, or rerun a job must verify the subject's permission on the exact tenant and object. Tenant values from the request must not establish the authorization context on their own.

> **SR-EXPORT-DOWNLOAD-01:** Every decision to open a new download session must authenticate the caller and check permission against the job and data scope. Permission revocation must take effect within at most 60 seconds from the time confirmed by the authoritative permission source.

> **SR-EXPORT-LOG-01:** Audit records must identify the subject, operation, job, outcome, and correlation ID without containing file contents, credentials, or fields outside the allowlist.

The 60-second threshold is a project example requirement, not an assertion that ASVS mandates the same threshold for every application.

Handling of already-started download streams must be defined separately. Bytes already received by the user cannot be revoked merely by blocking new sessions.

### 5.3. From Requirements to Architecture

```mermaid
flowchart LR
    O["Objectives and assets"] --> T["Threat model"]
    S["ASVS by selected version and level"] --> P["Applicability profile"]
    T --> P
    P --> R["Project requirements with criteria"]
    R --> A["Enforcement points in architecture"]
    A --> E["Reviews, testing, and deployment evidence"]
    E --> V["Scoped results"]
    V --> D["Gap remediation and risk decisions"]
    D --> P
```

In the example, the API checks permissions when creating a job, the worker resolves context from controlled records, and the download gateway checks current permissions. If the system also has direct URLs or operational tools, those paths must be evaluated as well.

Merely noting "uses an authorization framework" does not identify where each requirement is enforced.

### 5.4. Adding Domain-Specific Requirements

ASVS is a baseline, not an exhaustive catalog of every business rule. A project may need to add:

- Creators cannot self-approve transactions.
- Approvals are bound to the exact content version.
- Duplicate messages do not produce additional side effects.
- Job cancellation cannot be overwritten by a stale worker.
- Expired files cannot become accessible again after restore.
- Third-party integrations do not send fields outside the data contract.

Additional requirements must be traced and verified like other requirements, not omitted from reports merely because they lack a direct mapping.

## 6. Planning Verification by Evidence Type

### 6.1. Choosing Methods for Questions

| Question Group | Appropriate Method | Limitations to State |
| --- | --- | --- |
| Where does the architecture maintain boundaries? | Design and data-flow review | Does not prove the running build is correct |
| On which code paths is policy applied? | Code review and context-aware testing | Must examine configuration, bypass paths, and versions |
| Can an unauthorized actor cause side effects? | Integration or dynamic testing with multiple identities | Depends on reached data and flows |
| How are network and TLS enforced? | Deployment checks from appropriate vantage points | Conclusion applies only to tested environments and paths |
| How are secrets, keys, and permissions managed? | Configuration, identity, and lifecycle assessment | One successful connection does not prove least privilege |
| Does restore reopen data or permissions? | Recovery drills and reconciliation | Must consider queues, storage, caches, and external systems |
| Are changes controlled? | Process and privilege evidence | Process documentation does not prove consistent execution |

A single requirement may need multiple types of evidence. Do not mark it passed solely because a unit test shares the requirement's name.

### 6.2. Locking Criteria Before Collection

> **AV-PLAN-01:** Every applicable requirement must have a defined method, scope, acceptance criteria, and evidence source. Method gaps or unreliable sources must be recorded before drawing conclusions.

For example, with `SR-EXPORT-AUTHZ-01`, test data needs at minimum identities with valid permissions, wrong functional roles, and different tenants, along with checks for zero unauthorized side effects.

A 403 response is insufficient if the job was already created before returning the error. Criteria must inspect persistent state or corresponding evidence.

### 6.3. Coverage Has Multiple Dimensions

It may be necessary to examine combinations of:

```text
Requirement + component + operation + identity/tenant + business state + environment
```

It is not always necessary to test every imaginable combination. Prioritize by risk and explain uncovered areas.

A route having been invoked does not mean every permission was tested. A completed checklist does not mean every clause of each requirement has evidence.

## 7. Managing Auditable Evidence

### 7.1. A Conclusion Must Know What It Relies On

Evidence should be linkable to:

- The requirement and criteria being evaluated.
- Application artifact, configuration revision, and relevant policies.
- Environment, component, and access path.
- Logical identity, role, tenant, and data state.
- Method, tool, or scenario with version.
- Timestamp, executor, and reviewer where required.
- Observed results, limitations, and unconfirmed areas.

> **AV-EVID-01:** Verification results must reference evidence with defined scope, source, and timestamp. Evidence not tied to the right target or insufficient to evaluate criteria must not be used to conclude a pass.

A dashboard screenshot saying "healthy" does not prove authorization policy. A code snippet with TLS configuration does not prove peers are being verified in the runtime environment.

### 7.2. Sample Verification Record

```yaml
verificationId: VER-EXPORT-017
projectRequirement: SR-EXPORT-AUTHZ-01
standardReference: "<exact-reference-from-selected-version>"
profileRevision: "3"
subject:
  applicationBuild: "<artifact-identity>"
  configurationRevision: "<configuration-revision>"
  environment: pre-production
method:
  type: integration-test
  scenarioSet: export-authorization
coverage:
  operations:
    - create-job
    - read-job-status
    - cancel-job
  identities:
    - authorized-user
    - read-only-user
    - other-tenant-user
result: PASS
evidence:
  reference: "<access-controlled-evidence-location>"
limitations:
  - production-network-policy-not-evaluated-by-this-test
```

This illustrative record shows the scope of the PASS. It does not claim all authorization requirements across the entire application have passed.

### 7.3. Freshness Is Not Just Number of Days

Evidence may no longer be valid when:

- Code or execution paths change.
- Policies, roles, or the tenant model change.
- Configuration, proxies, or deployment identities change.
- Tools or test assumptions no longer apply.
- The standard version or project profile changes.
- Trust sources are revoked or new limitations are discovered.

Conversely, it is not always necessary to regenerate all evidence merely due to unrelated changes. Reuse is possible when the target, assumptions, and scope are confirmed to still hold, accompanied by an explicit review decision.

Evidence age thresholds should be based on control type and risk. A design assessment and a report on rapidly changing risk information do not necessarily share the same expiration policy.

### 7.4. Protecting the Evidence Store

Evidence can contain internal structures, test data, requests, and vulnerability indicators. Appropriate classification, read/write permissions, retention, and auditing are required.

Do not store full tokens, cookies, or unnecessary real data just to make a report look convincing. Reproducible requests should use placeholders or controlled credential providers.

Signed evidence helps verify origin and content according to established trust. It does not automatically prove the tool was right or the author's conclusion was accurate.

## 8. Assessment Statuses, Exceptions, and Compliance Conclusions

### 8.1. Using Separate Status Axes

A clear management model separates three axes:

| Axis | Example Statuses | Meaning |
| --- | --- | --- |
| Applicability | APPLICABLE, NOT_APPLICABLE, UNDETERMINED | Whether the requirement falls within scope and responsibility |
| Verification Result | PASS, FAIL, NOT_VERIFIED, INCONCLUSIVE | What the evidence shows for the applicable portion |
| Risk Disposition | OPEN, REMEDIATION_PLANNED, ACCEPTED_UNTIL | How the project decides to handle gaps |

Status names may vary across tools. Semantics and state transition rules must remain consistent.

Do not use "risk accepted" to turn a FAIL into a PASS. Do not use NOT_APPLICABLE in place of NOT_VERIFIED.

### 8.2. Criteria for PASS

> **AV-RESULT-01:** Conclude PASS only when applicable parts of the requirement have sufficient evidence meeting criteria within the declared scope. Unclear conditions, failing evidence, or critical untested parts must be surfaced separately.

If a requirement has multiple conditions, testing one condition is insufficient for the whole requirement. It can be split into sub-checks for management, but the overall conclusion must preserve the original requirement's meaning.

A positive test result also requires checking whether it took the intended path. For instance, a request rejected due to an invalid session does not prove cross-tenant controls work under a valid session.

### 8.3. Handling Not Applicable

A not-applicable decision needs:

- Functional and architectural rationale.
- Scope evidence.
- Responsible component or provider if relevant.
- Decision reviewer.
- Conditions triggering re-evaluation.

For example, an application that does not directly receive or store passwords may alter how certain password-handling requirements apply. It still needs assessment of identity linking, token verification, sessions, and authorization within the application's responsibility.

Having no UI does not make all web application security requirements disappear; APIs still have identities, data, and permissions to protect.

### 8.4. Exceptions and Risk Acceptance

> **AV-EXC-01:** Every exception must specify the requirement, target, environment, risk, approving authority, compensating controls, and expiration. Upon expiration, it must be re-evaluated rather than auto-renewed.

Compensating controls need evidence and boundaries. "Having a firewall" does not automatically compensate for an object-level authorization flaw if legitimate external requests still reach the function.

An exception can help an accountable person make a release decision under specific conditions. It does not alter the technical fact that a requirement remains unmet.

### 8.5. Scope of Claims Must Be Accurate

A useful conclusion can describe:

- Which profile was assessed, under which version and target level.
- Which components and environments were covered.
- Applicable requirements that passed, failed, or lack sufficient evidence.
- Exceptions, exclusions, and residual risk.
- Assessment date, artifact, and re-review conditions.

Do not state "the application passes ASVS" while omitting version, level, and scope. If only a subset of requirements was reviewed, state that exact subset.

## 9. Traceability Matrix from Risk to Verification

### 9.1. Three Identifier Layers

Manage separately:

1. **Standard reference:** verbatim ID with version.
2. **Project requirement:** specific system behavior.
3. **Evidence or check:** what was executed to evaluate.

Additionally, risks, architectural decisions, and findings can be linked. Do not use a test name in place of a requirement identifier.

### 9.2. Thematic Matrix Example

The topic column below is for illustration only. In implementation, exact ASVS references from the selected version must be added; the table does not assign fabricated standard identifiers.

| Risk | Reference Topic | Project Requirement | Enforcement Point | Evidence |
| --- | --- | --- | --- | --- |
| Cross-tenant job access | Access control | SR-EXPORT-AUTHZ-01 | API and business layer | Multiple identities, tenants, and operations; zero unauthorized side effects |
| Improper credential use | Authentication and identity | SR-IDENTITY-01 | Identity verifier | Wrong issuer, audience, or credential state rejected per credential type |
| URL outlives permissions | Session and data access rights | SR-EXPORT-DOWNLOAD-01 | Download gateway and permission cache | Permission revocation takes effect for new download sessions within deadline |
| Logs leak data | Data protection and logging | SR-EXPORT-LOG-01 | App, proxy, and tracing | Sensitive test data does not appear outside the contract |
| Connection destination swapped | Communications protection | SR-COMM-01 | Client and network | Unauthorized peers or destinations are rejected |
| Old secrets keep working | Secret and key management | SR-SECRET-01 | Secret manager and workload | Rotation, revocation, and permission checks take effect |
| Expired files reappear after restore | Domain-specific recovery requirement | SR-RESTORE-01 | Runbook, storage, and download gate | Restored data does not exceed current permissions or retention |

Requirements such as `SR-IDENTITY-01` or `SR-COMM-01` must be written out in full in the project. Passing cannot be concluded from their names alone.

Some domain-specific requirements may lack a direct mapping in the ASVS profile in use. They must still be kept in the project baseline and reported appropriately.

### 9.3. The Matrix Must Expose Gaps

Questions to answer:

- Is there any significant risk that has not led to a requirement?
- Is there any requirement without an enforcement point?
- Is there any enforcement point without appropriate evidence?
- Is there any test whose purpose of proof is unclear?
- Is there any component with an unclear owner?
- Has any change invalidated older evidence?

> **AV-TRACE-01:** The verification profile must maintain links from standard references and risks to project requirements, enforcement points, results, and gaps. A change to one link in the chain must trigger an impact assessment on related links.

A large table that is never updated after changes provides no real traceability.

## 10. Integrating ASVS into Release Decisions

### 10.1. Define Conditions Before Assessment

Release conditions should distinguish:

- Profile and scope are validly defined.
- Applicability is resolved for mandatory items.
- Verification has been performed with appropriate evidence.
- Whether unmet requirements violate the release policy.
- Whether exceptions have proper authority, scope, and expiration.
- Whether critical domain-specific requirements outside the standard have been addressed.

Do not count only green cells. One failed critical authorization requirement can determine the risk even if many other requirements pass.

### 10.2. Example of Reading Metrics Correctly

Suppose a condensed profile has **20 illustrative items**, not the requirement count of ASVS:

- 12 applicable items.
- 5 not applicable with justification.
- 3 items with undetermined applicability.

Among the 12 applicable items:

- 8 PASS.
- 2 FAIL.
- 1 NOT_VERIFIED.
- 1 INCONCLUSIVE.

One can state that 10/12 applicable items have conclusive PASS or FAIL results, and 8/12 passed within the assessment scope. At the same time, the 3 items with undetermined applicability must be surfaced.

Do not add the 5 not-applicable items into the PASS count to inflate results. Nor omit the 3 undetermined items from the report without explanation.

Percentages support progress tracking; they are not an overall safety score or proof of achieving an ASVS level.

### 10.3. Conditions on Evidence and Change

> **AV-RELEASE-01:** Release decisions must use results tied to the appropriate artifact, configuration, and scope, while disclosing gaps and residual risks. Evidence collection failures or unrun tests must not be treated as passing.

If the artifact or policy changes after assessment, perform an impact analysis before reusing conclusions. Unrelated changes may not require full re-testing, but must have justification.

An older unfixed finding does not automatically become exempt just because it did not appear in the recent change. It must still be evaluated against current policy.

### 10.4. Using in Vendor Requirements

A requirement like "the vendor must meet ASVS" lacks necessary information. Specify:

- Version, target level, and scope.
- How applicability is determined.
- Evidence types and appropriate review rights.
- Shared-responsibility components.
- Handling of findings, exceptions, and re-testing.
- Re-assessment triggers upon product changes.

Do not assume a general platform report proves correct integration configuration on the consumer's side. Vendor responsibilities must be connected to application responsibilities.

## 11. Maintaining the Profile Across the Development Lifecycle

### 11.1. Requirements and Design Phase

Select version and level based on risk. From the threat model, add domain-specific requirements and map enforcement points.

Design for verifiability from the start: synthetic data, test roles, auditing, correlation IDs, and minimal observability interfaces. Do not expose secrets or broad admin endpoints merely for assessment convenience.

### 11.2. Development and Testing Phase

Embed requirements into implementation work items with acceptance criteria. Automate stable, repeatable checks; retain context-aware reviews or testing for parts requiring business understanding.

Do not write tests that only check configuration existence while ignoring behavior. For example, prove that an unauthorized request produces no side effects rather than only confirming a security filter is declared.

When findings arise, link them to the requirement and root cause. Retesting needs both the original scenario and paths sharing the root cause within appropriate scope.

### 11.3. Deployment and Operations

Checks on effective network, identity, permissions, and configuration complement application evidence. Operational procedures must preserve the conditions upon which assessment conclusions rely.

Monitor drift, credential lifecycles, exceptions, and observability data. A pre-release pass does not prove the state remains valid after operational changes.

Changes to tenants, roles, APIs, providers, caches, storage, or recovery may require re-evaluating related requirements.

### 11.4. Upgrading ASVS Versions

> **AV-MIGRATE-01:** When changing standard versions, the project must evaluate requirement content and mappings, and update applicability, plans, and evidence. Do not automatically carry over old PASS statuses to new identifiers.

The process may include:

1. Locking the target version and effective date.
2. Comparing new, modified, split, merged, or removed requirements.
3. Reading semantics rather than only matching IDs.
4. Assessing impact on project requirements and architecture.
5. Identifying reusable evidence and gaps requiring new checks.
6. Handling risks, exceptions, and updating reports.

A requirement no longer appearing in the same place does not mean the associated business risk vanished. The project baseline must still protect established invariants.

### 11.5. Common Adoption Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using a checklist with unknown version | Ambiguous references and conclusions | Lock source, version, and profile |
| Marking unbuilt items not applicable | Masks implementation gaps | Separate applicability from results |
| Trusting one scanner for full coverage | Lacks design, authorization, and operational evidence | Choose methods per requirement |
| Inventing ASVS-like numbering | Mis-traces standard content | Use distinct project IDs and verbatim references |
| Treating exceptions as PASS | Misreports technical status | Separate risk decisions |
| Assessing only before release | Misses drift or permission changes | Maintain impact assessment and monitoring |
| Using pass rate as sole conclusion | Ignores high-impact requirements | Consider risk, gaps, and scope |

## 12. Applied Exercise

A platform has federated login via an identity provider, a multi-tenant API, a report export worker, and storage. The project team wants to use ASVS as a baseline and proposes marking all authentication items not applicable because login is outsourced.

Build:

1. A profile including selected version, target level, scope, and owners.
2. A list of assumptions and responsibilities across the application, platform, and provider.
3. How applicability is determined with rationale and evidence.
4. Eight project requirements with distinct IDs, including object authorization, log data, and recovery.
5. Mappings to exact references from the selected ASVS version.
6. A plan of methods, data, identities, and verification criteria.
7. An evidence template bound to artifact, configuration, and environment.
8. A report distinguishing PASS, FAIL, not verified, inconclusive, and exceptions.
9. A standard version upgrade scenario with how evidence is re-evaluated.

The outcome must answer which standard is applied, what the requirements mean in the application, who enforces them, and what evidence suffices for conclusions. When those answers have clear scope, measurable behavior, and traceability, OWASP ASVS becomes a practical framework for managing security requirements throughout the development lifecycle.
