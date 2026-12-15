# ASVS as a Security Baseline

## 1. What Is a Security Baseline Used For?

A security baseline is the minimum set of requirements selected, managed, and verified for a product scope. It provides a shared reference point so developers know what they must satisfy, testers know what evidence is needed, and release deciders know what residual risk remains.

OWASP ASVS, full name Application Security Verification Standard, provides security verification requirements for web applications and web services. It can be used as a foundation to build a product's baseline. [ASVS project page](https://asvs.owasp.org/)

A useful baseline must answer:

- Which standard version is used?
- Which application scope and components are examined?
- What is the target level?
- Which requirements are applicable, not applicable, or fulfilled by another component?
- Where are product-specific decisions recorded?
- Who is accountable for implementation and verification?
- Which conditions block release?
- When the architecture or standard changes, how is the baseline updated?

Putting an ASVS list into a document merely creates an input. It must be turned into system requirements, acceptance criteria, and evidence for the exact release candidate.

This lesson uses a multi-tenant order management service as an example. Internal IDs, deadlines, and operational decisions are organizational illustrations, not all mandated by ASVS.

## 2. Pinning the Version Before Selecting Requirements

This lesson uses release **ASVS 5.0.0**, with source tag `v5.0.0_release`. When building a real baseline, record the version and source tag; avoid taking content from a continuously changing development branch and treating it as a fixed standard. [Official releases](https://github.com/OWASP/ASVS/releases)

ASVS uses requirement IDs containing chapter, section, and requirement components. When citing, include the version, such as `v5.0.0-1.2.4`, to avoid confusion with content in other versions. [Project requirement ID convention](https://github.com/OWASP/ASVS#how-to-reference-asvs-requirements)

### 2.1. Version Information to Store

| Attribute | Example | Purpose |
| --- | --- | --- |
| Standard | OWASP ASVS | Identify requirement source |
| Standard version | 5.0.0 | Pin the referenced content |
| Source tag | v5.0.0_release | Avoid mixing with mutable branch content |
| Internal baseline | orders-security-baseline | Identify organizational profile |
| Baseline revision | 1.0.0 | Track selection and addition of requirements |
| Target | L2 | Distinguish goal to achieve from current results |
| Scope | API, admin UI, worker, and related configuration | Identify where evidence must be supplied |

The ASVS version and internal baseline revision are two different things. An organization can keep ASVS 5.0.0 while updating the baseline due to adding an upload feature or changing authentication mechanisms.

Do not write "per latest ASVS" in a decision that needs re-inspection later. Readers must know exactly which content was used at assessment time.

### 2.2. Separating Standard Content from Interpretation

A record should separate:

- Source requirement ID and text.
- Organizational applicability decision.
- Local specification.
- Implementation guidance.
- Verification criteria.
- Results and evidence.

Do not slightly alter a requirement's meaning while keeping the ASVS ID as if the content remained intact. If the organization adds or modifies expectations, document the differences and manage them under an appropriate internal ID.

## 3. Choosing a Level by Risk and Keeping Exact Meaning

ASVS 5.0.0 has three levels. L1 is a starting point with high-priority foundational requirements; L2 adds L2 requirements on top of L1; L3 covers L3 additions as well. Some conditions within requirements vary by level. L1 may also require documentation or source code for verification. [How levels are organized in 5.0.0](https://raw.githubusercontent.com/OWASP/ASVS/v5.0.0_release/5.0/en/0x03-What-is-the-ASVS.md)

The target level must be chosen based on the product's data, privileges, exposure, and consequences. An organization may bring a higher-level requirement in early due to specific risks. [Target level selection guidance](https://raw.githubusercontent.com/OWASP/ASVS/v5.0.0_release/5.0/en/0x03-What-is-the-ASVS.md)

### 3.1. Questions to Guide Decisions

- What data types does the product process?
- Are there multiple tenants or multiple privilege domains?
- Are there privileged, admin, or bulk data export functions?
- What is the impact of unauthorized access?
- Are there identity integrations, tokens, partner APIs, or workers acting on behalf of users?
- Which requirements can the architecture and team currently implement, operate, and evidence?
- Are there contractual obligations or internal policies that must be added?

For the orders example, the team selects L2 as the target for the defined scope while additionally evaluating several risks in privileged and asynchronous flows.

This is an example design decision. Labels like "internal," "API," or "startup" do not dictate the level on their own.

### 3.2. Target, Supplementary Selections, and Achieved Results

Distinguish:

| Statement | Meaning |
| --- | --- |
| Target L2 | The team aims to satisfy the applicable requirement set for that target |
| Internal baseline based on L2 | A selected and managed profile exists; inspect modifications |
| L2 plus select L3 requirements | Explicit additions exist; not synonymous with achieving full L3 |
| Verified select requirements | Evidence exists only for the stated subset |
| Meets level within report scope | Must prove full applicability conditions and declared scope |

Do not use average percentages or one strong control group to substitute for missing requirements. An unverified authorization area remains a gap even if all cryptographic checks pass.

## 4. Defining Application Scope and Control Enforcement Locations

A baseline needs an adequate diagram and inventory:

```mermaid
flowchart LR
    U[User] --> G[Gateway]
    G --> A[Orders API]
    A --> D[(Database)]
    A --> Q[Queue]
    Q --> W[Worker]
    W --> O[(Object storage)]
    A --> I[Identity service]
    A --> L[Audit system]
    W --> L
```

For each component, know:

- Input and output data.
- Identities used.
- Granted permissions.
- Security-relevant configuration.
- Owning team.
- Which controls depend on that component.

ASVS has requirements for security decisions to be documented alongside corresponding implementations. These two types of evidence must be separated. [Role of security decisions in ASVS](https://raw.githubusercontent.com/OWASP/ASVS/v5.0.0_release/5.0/en/0x03-What-is-the-ASVS.md)

### 4.1. Controls Enforced Outside Application Code

For example, TLS terminated at a gateway or authentication handled by an identity service. Determine:

- Which part of the requirement does that component fulfill?
- What must the application still do?
- Which configurations and integration contracts affect the outcome?
- Who supplies the evidence?
- Which paths could bypass that component?

"Handled by the identity service" is insufficient to conclude all authentication, session, or token requirements are not applicable to the application.

A gateway authenticating callers also does not prove the API checked permissions on individual orders or that the worker preserves the right user context.

### 4.2. Baseline Scope and System-Wide Risk Management

A product baseline may need additional requirements on pipelines, dependency sources, operations, backup, and recovery. When adding them, mark the internal source or external standard source.

Do not force every infrastructure or process requirement onto an ASVS ID just to make the table look complete. Preserving exact provenance helps readers know what is an application requirement versus supplementary governance or operational obligations.

## 5. Tailoring: Traceable Customization

Tailoring is determining how the catalog applies to the product context. To avoid losing information, the following decision categories can be used:

| Decision | Meaning | Required Evidence or Data |
| --- | --- | --- |
| Directly applicable | The product must satisfy the requirement | Specification, enforcement points, and verification plan |
| Applicable via shared component | Partially fulfilled by platform or provider | Control contract, configuration, and integration evidence |
| Not applicable | Related condition or feature does not exist in scope | Technical rationale and re-evaluation triggers |
| Unmet | Requirement applies but currently has gaps | Owner, plan, and risk decision |
| Internal addition | Extra condition required by product risk | Internal ID, rationale, and dedicated criteria |

### 5.1. Not Applicable Must Have Technical Rationale

For instance, a requirement targeting a protocol genuinely unsupported by the product may be considered not applicable.

Check actual scope, including features hidden behind APIs, partner integrations, or auxiliary modules. Lacking an upload button in the UI does not prove the product rejects files via API.

The following reasons are not technical grounds to mark not applicable:

- Not enough time.
- No tests yet.
- Tools do not support it.
- Owned by another team.
- Unsure how to implement.
- Existed since the previous release.

Those cases are implementation, verification, or governance gaps.

### 5.2. Re-evaluation Conditions

A not-applicable decision needs triggers such as:

- Adding a protocol or feature.
- Changing the authentication mechanism.
- Adding a frontend or changing file upload paths.
- Enabling multi-tenancy.
- Adding workers or intermediary services.
- Changing the deployment model.

Do not keep old assessments unchanged simply because the requirement ID did not change.

### 5.3. Exceptions Do Not Alter Technical Facts

If a requirement applies but is unmet, a policy-compliant risk acceptance decision may exist. Technical results must still record the unmet portion.

Do not change status to not applicable or pass just to allow release. Keep the risk decision, approving authority, and expiration separate.

## 6. From Catalog to Executable Baseline

A reference workflow:

1. Pin the source release and standardize reference IDs.
2. Define product scope and target level.
3. Assess applicability of each requirement in the target set.
4. Record product-specific security decisions.
5. Link requirements to risks and enforcement points.
6. Write acceptance criteria and select verification methods.
7. Assign implementation and verification owners.
8. Collect evidence bound to the release candidate.
9. Make decisions, track gaps and exceptions.
10. Re-evaluate when the product or standard source changes.

### 6.1. Questions to Answer on Each Row

```text
Which property does this requirement protect?
Where in the architecture does it apply?
What is the product-specific decision?
Which component enforces it?
Checked via which docs, source, config, or behavior?
When do we conclude pass, fail, or insufficient evidence?
Who is accountable?
What invalidates the conclusion and triggers re-evaluation?
```

A row containing only an ASVS ID and a tool name is usually insufficient for developers to implement.

### 6.2. Implementation Guidance Should Stay Separate from Requirements

Approved libraries, API patterns, or organizational standard configs can be attached. That part needs maintenance because platforms evolve.

Requirements state the property to achieve; guidance states the recommended or mandated way to achieve it. When mechanisms change, criteria must still verify the needed security outcome.

## 7. Example of Accurate ID Mapping: Orders Authorization

The table below takes several requirements from the authorization chapter of 5.0.0, briefly paraphrased to illustrate mapping. This is only an excerpt, not the full L2 requirement set. [Authorization requirements source](https://raw.githubusercontent.com/OWASP/ASVS/v5.0.0_release/5.0/en/0x17-V8-Authorization.md)

| ASVS ID | Level | Short Summary | Illustrative Internal Spec ID |
| --- | --- | --- | --- |
| v5.0.0-8.1.1 | L1 | Document functional and data authorization rules | SEC-ORD-AUTHZ-DOC |
| v5.0.0-8.1.2 | L2 | Document field-level read and write permissions | SEC-ORD-FIELD-DOC |
| v5.0.0-8.2.1 | L1 | Enforce function-level authorization | SEC-ORD-FUNCTION |
| v5.0.0-8.2.2 | L1 | Enforce data/object-level authorization | SEC-ORD-OBJECT |
| v5.0.0-8.2.3 | L2 | Enforce field-level authorization | SEC-ORD-FIELD |
| v5.0.0-8.3.1 | L1 | Enforce at a trusted service layer | SEC-ORD-SERVICE |
| v5.0.0-8.4.1 | L2 | Control cross-tenant operations | SEC-ORD-TENANT |

Internal IDs do not replace ASVS IDs. They describe context and create links to product architecture, tests, and decisions.

### 7.1. Local Decisions to Write Explicitly

For example, the product chooses:

- Tenant is derived from the verified authorization context.
- Users view only orders belonging to their granted tenant and data scope.
- Permission to change order status is separate from read permission.
- Internal note fields are never returned to customer roles.
- Clients cannot self-grant roles or switch tenants via payload.
- Direct APIs and workers must uphold the same data invariants.

This is domain-specific content that a generic standard ID cannot decide on behalf of the product team.

### 7.2. Documentation and Implementation Must Align

If documentation states customers cannot read internal notes, check detail APIs, list APIs, exports, and related paths.

An approved policy document does not prove the serializer or query enforces it. Conversely, a test blocking one URL does not prove all authorization rules are clearly specified.

## 8. Turning Mappings into Acceptance Criteria

### 8.1. Object and Tenant Criteria

```text
Given:
  Principal P-A is only permitted to access tenant A.
  Order O-B belongs to tenant B.
  P-A knows the ID of O-B.

When:
  P-A invokes in-scope APIs to read or update O-B.

Then:
  The system rejects per API contract.
  No data of O-B is returned.
  No state changes or business side effects occur for O-B.
  Denial is audited with permitted data only.
```

These criteria serve internal requirements on objects, tenants, and enforcement layers. Test against all inventoried access paths, not only the UI.

### 8.2. Field-Level Permission Criteria

```text
Given:
  Customer role is permitted to view a public field set of an order.
  Field internalNote is restricted to authorized internal roles.

When:
  Customer reads an order or submits a payload containing internalNote.

Then:
  Response contains no restricted field values.
  Payload does not alter fields the customer is not allowed to write.
  Rejection or field-ignoring behavior follows the published contract.
  No alternate update path bypasses the same rule.
```

The product must define behavior for non-writable fields. Do not let each endpoint choose ad hoc between ignoring and rejecting without specification.

### 8.3. Another Requirement Example: Query Protection

In ASVS 5.0.0, `v5.0.0-1.2.4` covers protecting queries and data selection operations from injection. [Data handling requirements source](https://raw.githubusercontent.com/OWASP/ASVS/v5.0.0_release/5.0/en/0x10-V1-Encoding-and-Sanitization.md)

Local specifications may require query values to use binding mechanisms while dynamic structural components use allowlisted mappings. Verification plans can combine query-construction review, static analysis, and related API testing.

Do not infer sufficiency merely from seeing an ORM or standard API name. Evidence must examine how the product actually uses that mechanism.

These examples are lesson verification designs, not exhaustive test lists for each ASVS requirement.

## 9. Baseline Model and Requirement Record

The following YAML is a self-defined management model. It is not an official ASVS schema and shows only part of an illustrative profile.

```yaml
baselineId: orders-security-baseline
baselineRevision: 1.0.0

sourceStandard:
  name: OWASP ASVS
  version: 5.0.0
  releaseRef: v5.0.0_release

scope:
  product: orders
  components:
    - api
    - admin-ui
    - worker
    - integration-configuration

targetLevel: L2
fullLevelAchievement: not-established

requirementExcerpt:
  - sourceId: v5.0.0-8.4.1
    applicability: applicable
    localSpecification: SEC-ORD-TENANT
    enforcementPoints:
      - api-service-layer
      - worker-data-access
    implementationOwner: orders-team
    verificationOwner: security-test-role
    acceptanceCriteria:
      - AC-ORD-CROSS-TENANT-READ
      - AC-ORD-CROSS-TENANT-WRITE
    verificationStatus: not-tested
    evidenceRefs: []

organizationAdditions:
  - id: ORG-ORD-BASELINE-CHANGE
    purpose: Reevaluate the profile when tenant or data paths change
```

A complete profile must contain or link to the entire evaluated set, not just the illustrative rows.

### 9.1. Statuses Should Separate by Meaning

Distinguish:

```text
applicability:
  APPLICABLE | NOT_APPLICABLE | NEEDS_REVIEW

implementation:
  PLANNED | IMPLEMENTED | GAP

verification:
  NOT_TESTED | INCONCLUSIVE | PASS | FAIL

releaseDisposition:
  NORMAL | APPROVED_EXCEPTION | BLOCKED
```

An `IMPLEMENTED` requirement may still be unverified. A `FAIL` requirement may have a policy exception, yet technical status remains `FAIL`.

Requirements fulfilled via a shared platform remain `APPLICABLE` when in scope. Record where it is fulfilled and integration obligations instead of turning it into not applicable.

### 9.2. Sources and Supplementary IDs

Internal requirements should have their own namespace. If a supplementary requirement tightens a source requirement, link both IDs and record the added conditions.

If only a partial mapping exists or no matching ID is found, state that explicitly. Do not fabricate ASVS IDs or attach a similarly named ID with a different meaning.

## 10. Selecting Verification Methods and Evidence

ASVS assessment guidance notes combining multiple methods and internal data; running a single automated tool is insufficient to prove full scope. [5.0.0 assessment guidance](https://raw.githubusercontent.com/OWASP/ASVS/v5.0.0_release/5.0/en/0x04-Assessment_and_Certification.md)

A product verification plan may include:

| Evidence Type | Questions Supported | Example in Orders |
| --- | --- | --- |
| Document review | Are decisions clear and appropriate? | Role, object, and field matrix |
| Source review | How are enforcement points implemented? | Queries, policy service, and mappers |
| Configuration check | Does effective config match the contract? | Gateway, token validation, and storage |
| API testing | What behavior do callers observe? | Denying unauthorized reads, writes, and exports |
| Integration testing | Do components preserve constraints? | Tenant context flowing across queue and worker |
| Fault and state testing | Do failures or privilege changes open gaps? | Permission cache, policy service failure, and pending jobs |

### 10.1. Evidence Sufficient for Conclusions

Each requirement needs an inspectable basis for conclusion, for example:

- Evaluated release candidate and configuration.
- Tested case set.
- Observed results and boundary conditions.
- Missing paths or components.
- Verifier and timestamp.
- Remaining limitations or assumptions.

A screenshot lacking environment or candidate identifiers may be insufficient for re-verification. A report listing only bugs does not show whether other requirements were verified.

### 10.2. Checking Prohibited Side Effects

For a denied request, examine:

- Was any sensitive data returned?
- Was any state mutated?
- Was any job or business event accepted?
- Is there any direct path bypassing the checkpoint?
- Is auditing sufficient without leaking prohibited data?

Do not use status code alone as evidence for all of those properties.

### 10.3. Binding to the Release Build

Evidence must tie to the source, artifact, and configuration in conclusion scope.

If a post-test change adds an endpoint or alters field-mapping logic, re-evaluate affected parts. Do not reuse old reports merely because the displayed version name remained the same.

## 11. Verifiable Baseline Governance Requirements

| Internal ID | Requirement | Acceptance Criteria |
| --- | --- | --- |
| SEC-BL-01 | Every baseline must pin standard source and internal revision | Reject vague references like "latest ASVS" |
| SEC-BL-02 | Target requirement set must be reviewed for applicability | Each requirement has a decision, owner, and rationale |
| SEC-BL-03 | Reference IDs must exist in the exact pinned source | Wrong-version or nonexistent catalog IDs are detected |
| SEC-BL-04 | Not applicable must have technical rationale and re-evaluation triggers | Missing tests or budget do not create not-applicable status |
| SEC-BL-05 | Shared controls must have evidence matching integration scope | Do not mark pass based solely on provider or service name |
| SEC-BL-06 | Every applicable requirement must have adequate spec and verification method | Has enforcement point, criteria, and evidence or recorded gap |
| SEC-BL-07 | Results must distinguish pass, fail, and missing evidence | NOT_TESTED or INCONCLUSIVE are never counted as PASS |
| SEC-BL-08 | Exceptions must have approval authority, scope, and expiration | Expired or mismatched-candidate exceptions do not pass gate |
| SEC-BL-09 | Architecture or standard changes must trigger impact assessment | Produces list of requirements and evidence needing review |
| SEC-BL-10 | Reports must accurately describe scope and proven level | Never claim full level when only an excerpt was checked |

Illustrative operational milestones can be chosen:

- 100% of target-set requirements classified before design completion.
- Every gap assigned an owner before a candidate enters release consideration.
- Overdue exceptions detected at release decision time.
- Changes affecting tenant or data permissions re-evaluated prior to releasing those changes.
- Evidence retained per internal retention and sensitivity classification.

These are governance requirements of the example. Do not assign those numbers as mandatory ASVS thresholds.

## 12. Gates, Exceptions, and Honest Reporting

An illustrative policy may decide:

| Condition | Decision |
| --- | --- |
| In-scope applicable set fully verified with zero blocking violations | Eligible to allow per release policy |
| Mandatory requirement FAILS | Block or handle exception if waiver conditions allow |
| Mandatory part lacks sufficient evidence | Insufficient basis for normal approval |
| Valid exception exists | Display decision with exception; keep technical result |
| Approved not-applicable rationale exists | Exclude from applicable set with rationale and re-evaluation triggers |

### 12.1. Do Not Add Scores to Mask Severe Gaps

A high PASS rate does not prove the level or profile is met. Examine which requirements are missing, what risks exist, and whether applicability conditions are valid.

Reports should show separately:

- Total target set.
- Applicable set.
- Not-applicable set with rationale.
- PASS, FAIL, NOT_TESTED, and INCONCLUSIVE.
- Active exceptions.
- Internal supplementary requirements.
- Scope and data limitations.

If using percentages, denominators must be clear. Do not polish percentages by converting an unbuilt requirement into not applicable.

### 12.2. Scoped Claim Template

```text
Source: OWASP ASVS 5.0.0, tag v5.0.0_release.
Profile: orders-security-baseline, revision 1.0.0.
Target: L2.
Scope: components and candidate identified in report.
Results: per requirement with attached evidence.
Gaps, exceptions, and unverified parts: listed separately.
Claim of full level achievement: made only when sufficiently substantiated.
```

Do not replace this template with "scanned ASVS so application is secure."

### 12.3. Distinguishing Assessments from OWASP Certification

OWASP does not certify software, assessors, or vendors under ASVS. Third-party assessment services must accurately describe their own scope and authority. [Official stance on certifications](https://raw.githubusercontent.com/OWASP/ASVS/v5.0.0_release/5.0/en/0x04-Assessment_and_Certification.md)

In internal reports or contracts, state who assessed, against which version, over which scope, and using which methods. A certification label does not replace that data.

## 13. Updating the Baseline and Upgrading Standard Versions

When upgrading ASVS versions, do not merely replace the version field.

Examine each relationship between old and new sources:

| Change Type | Action |
| --- | --- |
| ID kept, content changed | Re-read conditions and check whether old evidence suffices |
| ID or chapter moved | Update link while keeping history |
| One requirement split into many | Allocate specifications and evidence to each part |
| Multiple requirements merged | Verify no critical conditions are lost |
| New requirement | Assess applicability, design, and verification plan |
| Level changed | Re-examine mandatory set and target conditions |
| Requirement removed | Decide whether to keep as internal requirement due to specific risk |

This is how baseline change management works. Conclusions must rest on actual content of both versions, not guesses from similar-looking IDs.

### 13.1. Preserving Assessment History

Do not overwrite all historical records with the new version. One must know which requirements a historical report used at a given time.

Mappings between versions can be maintained, but mapping only helps locate relationships. An old ID having a new counterpart does not automatically prove old evidence still satisfies it.

### 13.2. Product Changes Matter as Much as Standard Changes

If adding an admin UI or file-receiving feature, old not-applicable conclusions may become invalid.

If moving controls from the application to a gateway, assess configuration permissions, bypass paths, and post-change application duties.

If changing workers or token mechanisms, re-examine how original identity, tenant, and permission check timing are preserved per product requirements.

## 14. Testing the Baseline Management Process Itself

| Scenario | Expected Outcome |
| --- | --- |
| Requirement ID does not exist in pinned source | Invalid reference data detected |
| Same ID number used from another version | Not auto-treated as the same requirement |
| Target requirement lacks applicability decision | Gap reported; review not treated as complete |
| Marked not applicable because no tests exist | Rationale rejected as non-technical |
| Shared platform provides control without integration evidence | Do not conclude PASS |
| Authorization doc exists but API violates it | Record FAIL for corresponding implementation |
| API has passing test without mandatory authorization spec | Do not use that test to substitute for all doc obligations |
| Only a scanner report with zero findings | Do not auto-confirm entire profile |
| Criterion tests UI while direct API remains unexamined | Record clear access-path gap |
| Expired or wrong-environment exception | Cannot be used to allow release |
| FAIL requirement switched to N/A to boost percentages | Caught via history and approval rules |
| Added feature alters not-applicable basis | Requires re-evaluation prior to release |
| Version upgraded while skipping new conditions | Old results do not auto-carry to PASS |
| Candidate changes source or config after checks | Re-evaluate affected evidence |
| Only an excerpt of L2 requirements checked | Report exact excerpt; do not claim full L2 |
| Report claims "OWASP certified" without proper authority | Correct claim to match actual basis |

### Given/When/Then Example for Tailoring

```text
Given:
  Baseline records a group of requirements as not applicable
  because the product has no file-ingestion path in scope.
  A new change adds a file-upload API.

When:
  The candidate containing the change is evaluated for release.

Then:
  Old not-applicable decisions must be re-evaluated.
  Related requirements are classified for the new functionality.
  Clear specs, enforcement points, and evidence or gaps exist.
  Historical conclusions are not used to bypass scope changes.
```

Testing this process prevents the baseline from becoming a forgotten status spreadsheet after the initial assessment.

## 15. Embedding the Baseline in the Development Lifecycle

A reference traceability chain:

```mermaid
flowchart LR
    S[Version-pinned ASVS] --> B[Scoped baseline]
    R[Threat model] --> B
    B --> Q[Internal security specification]
    Q --> A[Design and acceptance criteria]
    A --> V[Verification and evidence]
    V --> D[Release decision]
    D --> M[Change and risk monitoring]
    M --> B
```

In the requirements phase, use the baseline to surface missing questions and identify decisions needing documentation. In design, allocate enforcement points and obligations across application, platform, and providers. During development, tie work items to requirements and criteria. Before release, evaluate evidence against the exact candidate. Afterward, maintain history, exceptions, and re-evaluation conditions.

A baseline provides a shared language across teams, yet still needs its own threat model. Domain-specific business or architectural risks may need additional requirements that the standard set does not express sufficiently for the product.

When using ASVS as a security baseline, the result should be a requirement system with clear provenance, clear scope, and clear evidence. Every row must help answer which requirement applies, where the control lives, what has been proven, and what risk still requires handling.
