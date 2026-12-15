# License and security review

## 1. Two decisions that must be specified separately

In the **Dependency and supply chain** chapter, license reviews and security reviews help organizations decide whether a component can enter a product for its intended usage.

Both activities use dependency information, yet answer different questions:

- **License review:** what evidence of usage rights exists, which conditions apply, and can the organization fulfill related obligations?
- **Security review:** what risks arise from using this exact component in this specific architecture, what controls are needed, and who accepts residual risk?

A dependency with an acceptable license can still contain malware or critical vulnerabilities. A dependency with zero security alerts can still lack distribution-rights evidence.

In the security requirements specification module, the goal goes beyond creating two checkboxes. Review outcomes must become enforceable and verifiable conditions:

**Component and evidence → usage manner → license requirements and security risks → per-dimension decisions → release conditions → change monitoring.**

After this lesson, learners can:

- Define review dossiers bound to versions, digests, and usage contexts.
- Distinguish declared licenses, tool-detected findings, and authoritative conclusions.
- Represent license expressions, license choices, and obligations needing fulfillment.
- Assess security beyond counting CVEs or reading a single score.
- Write requirements for reviews, exceptions, release gates, audits, and re-evaluation.
- Create test criteria proving decisions are enforced on actual artifacts.

Package names, statuses, deadlines, and schemas in this lesson belong to an illustrative scenario. They are neither conclusions on real products nor universally applicable legal policies.

## 2. Decision model: passing license does not substitute for passing security

### 2.1. Outputs must keep each dimension separate

A dossier can use the following internal statuses:

| Dimension | Illustrative status | Meaning |
|---|---|---|
| License | APPROVED | Rights and conditions confirmed for stated usage scope |
| License | APPROVED_WITH_CONDITIONS | Accepted per recorded conclusion, with conditions needing execution at specified milestones |
| License | NEEDS_CLARIFICATION | Missing or conflicting evidence to conclude |
| License | REJECTED_FOR_SCOPE | Proposed usage fails identified rights or conditions |
| Security | ACCEPTABLE | Meets baseline within evaluated context and time |
| Security | ACCEPTABLE_WITH_CONTROLS | Requires concrete controls and evidence they are effective |
| Security | NEEDS_ANALYSIS | Insufficient information on presence, impact, or component origin |
| Security | UNACCEPTABLE | Fails policy or holds risks not accepted under proper authority |

These names are statuses of an illustrative workflow, not standard SPDX enums or default outputs of any tool.

Combined status must still evaluate due conditions, valid evidence, and whether the released artifact matches the evaluated subject.

### 2.2. Combinations requiring handling

| License review | Security review | Result for release scope under consideration |
|---|---|---|
| Approved and due obligations completed | Meets baseline, mandatory controls present | May proceed if other gates also pass |
| Approved | Unaccepted risks or missing mandatory analysis | Hold release |
| Lacks usage-rights evidence | Zero known alerts in checked sources | Hold release; scanner output does not solve missing rights |
| Condition requires bundling notices, undone | Security passes | Hold distribution of that package |
| Approved for internal app | Passes in old context | Needs re-review when switching to customer distribution |

Do not use average scores to offset the two dimensions. A high security score never erases license obligations; a favorable license never reduces impact of an exploitable code execution path.

Authorities able to accept internal security risks also cannot self-create software usage rights not granted to the organization. If different rights are needed, obtain valid evidence of those rights or swap usage/components.

## 3. Defining scope and input dossiers

### 3.1. Review specific components, not merely project names

A minimal dossier requires:

| Info group | Contents to define |
|---|---|
| Identity | Ecosystem, namespace, name, version/revision, and variants |
| Content | Digest of reviewed artifact; download source and origin evidence |
| Relationships | Direct/transitive dependencies; parents; embedded or modified code |
| Usage location | Build, test, packaged, runtime, plugin, or agent |
| Product | Service, release, owner, and inventory links |
| Usage rights context | Internal, offered as a service, binary/source distribution, SDK, or customer bundle |
| Technical modifications | Code edits, linking, shading, codegen, repackaging, and handoffs |
| Data and privileges | Data accessed by component, execution rights, network, and tenant boundaries |
| License evidence | License text of exact release, notices, accompanying terms, or relevant agreements |
| Security evidence | Advisories, analysis outcomes, provenance/signatures if any, and active config |
| Evaluation version | Policy, tools, data sources, timestamp, and authoritative personnel |

Two artifacts sharing names/versions yet differing digests must not automatically inherit identical decisions. Two usage modes of identical artifact bytes can also require different decisions due to differing rights scopes and risks.

### 3.2. Scope goes beyond direct dependencies

Reviews must cover transitive dependencies and components packaged alongside products: native libraries, copied code, embedded libraries, web assets, or OS packages in in-scope images.

Build and test tools can also handle sources, pipeline secrets, or generate outputs. Absence from production artifacts does not mean zero risk or zero need to examine usage terms.

Do not infer identical obligations for all components solely from build/runtime labels. Obligations depend on actual licenses, interaction mechanics, contents entering outputs, and how products are delivered.

OWASP SCVS treats both direct and transitive components as analysis targets; facets include vulnerabilities, version status, functionality, and licenses. [OWASP SCVS: Component Analysis](https://scvs.owasp.org/scvs/v5-component-analysis/)

### 3.3. Risks needing traceability

| Risk ID | Scenario | Consequence to prevent |
|---|---|---|
| R-LSR-01 | Trusting wrong license labels or missing actual release info | Using or distributing outside confirmed terms |
| R-LSR-02 | Accepting licenses while omitting packaging obligations | Release lacks mandatory documents or contents |
| R-LSR-03 | Reviewing one artifact, releasing another | Conclusions fail to apply to actual contents |
| R-LSR-04 | Treating zero CVEs as safety proof | Missing malware, altered sources, risky configs, or data gaps |
| R-LSR-05 | Failing to assess component privileges and data | Impact radius wider than expected |
| R-LSR-06 | Reusing approvals when changing delivery modes or architectures | Rights, obligations, and controls no longer fit |
| R-LSR-07 | Exceptions lacking scope, deadlines, or authority | Prolonged control bypasses or wrong-target application |
| R-LSR-08 | Decisions/evidence altered or history lost | Unable to investigate or re-evaluate |

## 4. License review: from detection data to evidenced obligations

### 4.1. Separating declarations, detections, and conclusions

A package might carry registry metadata stating license A, a LICENSE file stating A or B, and vendored code carrying separate notices. Never cherry-pick the most convenient snippet and ignore the rest.

Keep separate:

- What vendors or packages declare.
- Which texts/headers tools found and where.
- What authorized personnel conclude, and on what evidence.
- Which branch the organization selects when genuine choice exists.
- Which obligations translate into operational or release conditions.

SPDX 2.3.1 distinguishes declared licenses from licenses concluded by document creators. For related fields, NONE and NOASSERTION carry distinct specified meanings; never read them as permissive free-use licenses. [SPDX 2.3.1: Package information](https://spdx.github.io/spdx-spec/v2.3.1/package-information/)

When sufficient usage-rights evidence is missing, workflow status is needs clarification. Public repositories, free downloads, or filenames saying “open-source” create no conclusions by themselves.

Evidence must bind to exact releases/commits and artifacts. License texts on a project's current webpage must not be retroactively applied to all old versions. On conflicts, keep both sources and route to accountable personnel to confirm.

### 4.2. Parsing license expressions structurally

SPDX license expressions use operators representing relationships across license terms. Examples below illustrate syntax without asserting any concrete package is granted under these expressions. [SPDX 2.3.1: License expressions](https://spdx.github.io/spdx-spec/v2.3.1/SPDX-license-expressions/)

| Illustrative expression | What to keep in review dossiers |
|---|---|
| `MIT` | Identified license and applicability evidence |
| `MIT OR Apache-2.0` | Choice exists between branches; record chosen branch if choice is truly granted |
| `MIT AND Apache-2.0` | Terms apply simultaneously; never drop a branch on your own |
| `GPL-2.0-only WITH Classpath-exception-2.0` | License paired with exception; must evaluate applicable exception terms |
| `LicenseRef-Vendor-Terms` | Custom referenced terms; requires exact text and fitting conclusion |
| `(MIT OR Apache-2.0) AND LicenseRef-Asset-Terms` | Preserve grouping structure and supplemental terms |

Never combine two tool-detected licenses into OR without evidence that choice rights exist. They might govern separate files or require simultaneous compliance.

Never validate expressions via substring searches against allowlists. Parsers and policies must understand exact syntax per chosen format version; malformed strings or unresolved text references must never auto-approve.

When picking a branch inside OR, still preserve the original granted expression alongside confirmed rationale/selection. Never rewrite history to act as if only one license ever existed.

### 4.3. Turning conclusions into verifiable obligations

Reviews do not end at labels like “permissive” or “copyleft”. Outputs must state what the organization must do under the examined usage.

For instance, MIT carries conditions to retain copyright and permission notices in copies or substantial portions covered by the license. A technical requirement might mandate distributed bundles contain exact notices reconciled against included components. [OSI: The MIT License](https://opensource.org/license/mit)

Apache-2.0 includes conditions under Redistribution, covering providing license copies, marking modified files, and handling NOTICE attributions when applicable. Do not turn this example into an exhaustive checklist replacing reading actual terms and confirming against real distribution modes. [Apache License 2.0, section 4](https://www.apache.org/licenses/LICENSE-2.0)

Obligation records can use this structure:

| Obligation element | Internal requirement example |
|---|---|
| Content to provide | License copies, notices, or other documents per conclusion |
| Scope | Components, files, customer packages, and delivery formats |
| Timing | Prior to distribution or throughout provisioning per confirmed terms |
| Execution location | Third-party notices directory, bundled docs, or channels concluded permitted |
| Owner | Team accountable for generating and maintaining |
| Evidence | Final package digest/documents, content location, and check outcomes |
| Change triggers | Component edits, code modifications, delivery shifts, or updated conclusions |

For continuing obligations, maintain post-release controls rather than a single “completed” snapshot. If obligations require capability to furnish materials upon request, verify that capability and matching deadlines.

Do not conclude all network-delivered services are exempt from obligations, nor assume all linking forms produce identical results. Such cases require technical facts and conclusions over the exact applicable terms.

### 4.4. Compatibility applies to whole combinations and delivery modes

Individually policy-approved licenses do not prove every combination works together. Conclusions must consider co-packaged components, modified portions, combination mechanics, and terms the organization confirmed it can fulfill.

When relying on separate commercial agreements, store references to authoritative evidence, product scopes, versions, durations, and terms. Never treat “already bought” in a ticket as sufficient for all distribution modes.

## 5. Security review: assessing components in real architectures

### 5.1. Beyond checking CVEs

| Facet | Review questions | Appropriate evidence |
|---|---|---|
| Identity and origin | Right package, version, digest, and expected vendor? | Inventory, artifact origin, signatures/provenance verified per policy |
| Known vulnerabilities | Which advisories apply to these contents and platforms? | Timestamped advisory data, version/distro matching, and analysis outcomes |
| Impactability | Do flows handle attacker inputs or use affected features? | Data flows, configs, tests, and explicitly bounded analysis |
| Privileges | What secrets, tenant data, or command execution can the component reach? | Privilege architecture, runtime policies, and denial tests |
| Communication | Does it download code, emit telemetry, or send data outbound? | Egress configs, tested behavior, and data contracts |
| Support lifecycle | Are patch channels and upgrade/replacement paths available? | Support policies, remediation history, and maintenance plans |
| Integration | Do default configs, plugins, deserialization, or parsers expand attack surface? | Threat models and deployment configs |
| Build/install | Does third-party code run in environments holding pipeline credentials? | Job privileges, sandboxes, dependency fetch paths, and install controls |
| Operations | Can anomalies be detected and recovered from? | Filtered metrics/logs, isolation workflows, rollbacks, and recovery data |

Zero alerts means no alerts found within chosen source and method scopes—not a safety certification. Malware-injected components may lack CVEs; validly signed packages can still originate from compromised accounts.

Newer versions are not automatically better in every case. Reviews must confirm contents, compatibility, and change risks instead of picking “latest” labels.

### 5.2. Severity scores are inputs, not complete decisions

CVSS describes vulnerability characteristics and severity. FIRST notes adding Threat and Environmental metrics per usage to support contextual assessment. [FIRST: CVSS v4.0 specification](https://www.first.org/cvss/v4.0/specification-document)

Review policies may weigh exposure, affected data, privileges, exploitation evidence, compensating controls, patch status, and recoverability.

Never downgrade risks solely because static analysis finds no call paths. Dynamic loading, reflection, plugins, or config switches can lie outside that method's visibility.

If “not affected” conclusions permit releases, store rationale, evidence, scopes, and invalidation triggers. Never delete original findings to make reports look clean.

### 5.3. Compensating controls require measurable conditions

Suppose a parser carries risks handling untrusted inputs. Temporary allowance decisions may demand:

- Accepting only bounded formats and sizes.
- Running in isolated processes with least privilege.
- Zero paths to secrets or unneeded egress.
- Timeouts and resource bounds.
- Test evidence exercising actual deployment data flows.
- Owners, patch/replacement deadlines, and re-evaluation triggers.

These controls hold value only if architectures enforce them and match failure modes. Never slap on labels like “behind WAF” or “internal network” and consider all attack paths eliminated.

## 6. Turning reviews into concrete requirements

### 6.1. A complete requirement

**LSR-01 — Release only artifacts passing both review dimensions**

- **Risks:** R-LSR-01, R-LSR-02, R-LSR-03, and R-LSR-04.
- **Scope:** all customer-distributed artifacts of the document service in managed pipelines.
- **Condition:** after packaging completes, prior to promotion or distribution.
- **Requirement:** systems must confirm license and security decisions apply to the exact component, artifact, and delivery context.
- **Additional conditions:** due obligations and mandatory controls must show execution evidence; continuing conditions must hold accepted maintenance mechanisms.
- **When missing or invalid:** hold artifacts at gates; return reconcilable reason codes rather than lumping under “scanner error”.
- **Evidence:** subject digest, inventory revision, usage profile, per-dimension decisions, policy revision, and evidence references.
- **Acceptance criteria:** passing security while lacking mandatory notices still blocks; passing license while lacking mandatory security analysis also blocks.
- **Limitation:** this gate does not replace separate requirements on signatures, testing, or deployment privileges.

### 6.2. Additional requirements

| ID | Mandatory behavior in example | Primary acceptance criteria |
|---|---|---|
| LSR-02 | In-scope direct, transitive, and embedded components must hold review dossiers or managed gaps. | Transitive libraries or manually added files cannot be skipped while reporting full pass. |
| LSR-03 | Dossiers identify exact versions, digests, and origins; decisions never apply broadly by package name. | Two same-labeled artifacts with differing contents never auto-share approvals. |
| LSR-04 | Declared data, detected findings, and license conclusions stay separate with evidence. | Conflicting registry metadata and package files trigger clarification needed rather than silent picking. |
| LSR-05 | Expressions follow chosen syntax/versions; OR choices and AND/WITH terms stay intact. | OR never auto-spawns from two separate texts; AND never collapses to one allowed license. |
| LSR-06 | Each obligation carries scope, owner, milestone, and verifiable evidence. | Final packages missing mandatory content fail gates even if dossiers passed conditionally. |
| LSR-07 | Security reviews weigh identity, origin, alerts, privileges, data, configs, and lifecycles per risk. | Never use zero-CVE reports as the sole condition to accept high-privilege components. |
| LSR-08 | Not-affected or false-positive conclusions carry rationale, evidence, and re-evaluation triggers. | Findings keep history; relevant config changes trigger conclusion reviews. |
| LSR-09 | Approvals require roles authorized for that exact decision dimension; proposers cannot self-edit outcomes via inputs. | Security-only accounts cannot forge or set distribution-rights conclusions. |
| LSR-10 | Exceptions apply strictly per policy, scope, deadline, and recorded conditions. | Single-digest or deployment exceptions cover no other versions/environments; expirations never auto-renew. |
| LSR-11 | Changing components, delivery modes, license evidence, threat data, or relevant architectures triggers matching re-evaluation. | Switching from internal to customer packages never unconditionally inherits old approvals. |
| LSR-12 | Gates separate missing data, policy violations, and conditional approvals; zero fail-open fallbacks on tool errors. | Unrun scanners or stale sources never output “0 findings, approved”. |
| LSR-13 | Decisions, exceptions, and evidence carry versions, audits, access controls, and history. | Editing conclusions creates new revisions; never delete findings or swap evidence files keeping old results. |
| LSR-14 | Components/findings/obligations trace back to relevant releases, deployments, and owners. | During revocations, queries return exact running artifacts alongside unverified areas. |

LSR codes are lesson identifiers. Every project requirement needs links to risks, architectural components, test cases, and accountable owners.

## 7. Review dossiers and release-package evidence

### 7.1. Example record with incomplete condition

The schema below is custom-defined for this lesson. Package names and repeated digests are sample data; this is neither standard SPDX nor conclusions on real packages.

```yaml
reviewId: "review-documents-sdk-208"
revision: 1

component:
  purl: "pkg:maven/com.example/report-sdk@2.4.0"
  artifactSha256: "1111111111111111111111111111111111111111111111111111111111111111"

usage:
  profileId: customer-binary-distribution-v2
  product: documents-service
  modified: false
  packagedInCustomerDelivery: true

targetRelease:
  id: "documents-service-1.8.0"
  artifactSha256: "2222222222222222222222222222222222222222222222222222222222222222"
  inventoryRevision: "inventory-208-r1"

licenseReview:
  offeredExpression: "MIT OR Apache-2.0"
  selectedExpression: "Apache-2.0"
  evidenceRef: "license-evidence-sdk-240"
  decision: APPROVED_WITH_CONDITIONS
  decisionRef: "license-decision-77"
  obligations:
    - id: "obligation-delivery-notices"
      dueAt: before-customer-distribution
      ownerTeam: release-engineering
      status: PENDING
      evidenceRef: null

securityReview:
  decision: ACCEPTABLE_WITH_CONTROLS
  decisionRef: "security-decision-93"
  assessmentRef: "assessment-sdk-240-r3"
  requiredControls:
    - id: parser-isolation
      status: VERIFIED
      evidenceRef: "isolation-check-208"

releaseGate:
  result: BLOCKED
  reasonCodes:
    - LICENSE_OBLIGATION_PENDING

policyRevision: "dependency-review-policy-042"
```

The example assumes license choice rights carry evidence. Never fabricate `offeredExpression` merely because scanners spotted two license names.

Conditional decisions are not immediate green lights. Here, an obligation due prior to distribution lacks evidence so the release remains blocked, even though security controls passed verification.

### 7.2. Inspecting final packages rather than source files alone

Suppose developers added a notices folder to the repository, yet packaging configs omitted it from customer bundles. Source checks report the file exists; final artifact checks catch the unfulfilled obligation.

Suitable evidence may include:

- Subject digest of the distributed package.
- Inventory/SBOM carrying declared scope for that package.
- Obligation list per license conclusions.
- Locations and contents of documents actually sitting in packages or accepted channels.
- Digests of evidence contents and reconciliation results.
- Check results for remaining applicable security controls.

If adding notices alters package bytes, that creates a new release digest. Update bindings to the final package, re-run affected checks, and sign per chosen workflows.

Manual analysis need not repeat entirely when fixing a packaging condition. Applicable conclusion portions can be reused if proving inputs, usage modes, policies, and related evidence stay unchanged; bindings to the new artifact must still remain exact.

### 7.3. Which conditions need runtime re-verification?

Some obligations finish at distribution milestones. Others need ongoing maintenance, like staying within agreed usage scopes or keeping concluded required materials available.

Similarly, security controls like parser isolation, filesystem permissions, and egress must hold in real deployments. Staging passes fail to suffice if production configurations differ.

Dossiers must identify which conditions close at release, which continue, and who monitors them. Never treat VERIFIED status as permanent across all environments.

## 8. Automation workflows and human decision points

### 8.1. Lifecycle review workflow

```text
Propose adding dependency to product
    -> Define component and usage mode
    -> Collect license/security evidence and flag gaps
    -> Apply policy, classify needed review tier
    -> Conclude license and security separately
    -> Fulfill obligations and controls
    -> Package, reconcile inventory, and verify final bundle
    -> Gate decision for exact artifact
    -> Distribute/deploy and monitor continuing conditions
    -> Re-evaluate on changes
```

Cases with clear policies, trusted inputs, and fitting risk levels can use automated flows. Missing rights, custom terms, conflicting evidence, or sensitive execution rights must route to authorized roles.

Do not force identical meetings for every dependency, yet never let popular license labels skip security reviews.

### 8.2. Gate pseudocode

```text
evaluateRelease(candidate):
    subject = identifyImmutableArtifact(candidate)
    inventory = requireInventoryBoundTo(subject)
    usage = requireAuthorizedUsageProfile(candidate.product)

    for component in inventory.inScopeComponents:
        dossier = loadApplicableReview(component, usage)

        requireReviewIdentityMatches(dossier, component)
        requireTrustedLicenseConclusion(dossier)
        requireApplicableRightsForUsage(dossier, usage)
        requireDueObligationsSatisfied(dossier, subject)
        requireContinuingObligationsHaveApprovedEnforcement(dossier)

        requireSecurityEvidenceSufficientAndCurrent(dossier)
        requireSecurityDecisionPermitsUsage(dossier, usage)
        requireRequiredControlsVerified(dossier, candidate.deploymentContext)
        requireExceptionsApplicableAndUnexpired(dossier)

    requireInventoryGapsHandledAccordingToPolicy(inventory)
    persistDurableGateDecision(subject, usage, policyRevision)
    return permitFor(subject, usage)
```

Exception conditions apply only when valid policy-permitted exceptions exist. Dossiers needing no exceptions still pass normal checks.

Data like approved states, approvers, and `evidenceRef` must never be trusted merely because callers send them in requests. Gates fetch from authoritative decision sources and verify integrity/bindings.

### 8.3. Failure states must never turn into zero findings

Distinguish:

| Collection status | Interpretation |
|---|---|
| Complete, findings present | Data exists requiring evaluation per policy |
| Complete, zero findings in scope | Result bounded by sources, methods, and timestamps |
| Incomplete | Insufficient basis to interpret results as complete analysis |
| Source stale or unknown freshness | Fails data freshness requirements |
| Partially unanalyzable | Concrete gaps needing recording and handling |

A failing scanner leaving an existing report file on disk might serve previous runs' data. Bind execution IDs, subjects, timestamps, and completion states instead of reading arbitrary `report.json` files as current results.

Cached decisions apply strictly when still valid for exact inputs and policies. Losing fresh source connections does not refresh old data timestamps.

## 9. Authority, conditions, and exceptions

### 9.1. Defining who decides what

| Role | Illustrative responsibility |
|---|---|
| Product/dev teams | State needs, usage modes, modifications, and replacement options |
| License management or legal authority | Confirm rights/terms for reviewed contexts |
| Security team and risk owners | Assess risks, define controls, and exercise acceptance authority |
| Release team | Fulfill packaging obligations, verify artifacts, and keep evidence |
| Platform/ops teams | Enforce runtime controls and track deployment states |
| Policy owner | Manage criteria, automation scopes, and rule changes |

Smaller organizations may map one person to multiple roles. Policies must clarify when independence or multi-party sign-off is required; never use an “admin” label to grant all powers.

Pipeline accounts should read conclusions and write technical evidence within needed scopes. They must never flip `NEEDS_CLARIFICATION` to `APPROVED` to finish jobs.

### 9.2. Risk acceptance creates zero license rights

Distinguish three cases:

- **Unfulfilled technical conditions:** e.g., missing notices in bundles; must execute or obtain another valid conclusion on fulfillment.
- **Missing rights/unclear usage terms:** clarify, secure fitting agreements, alter usage, or swap components.
- **Residual security risks:** follow policy-defined risk acceptance processes under exact authority.

Never use security exceptions to bypass unproven distribution rights. Never label all license terms “waivable risks”.

Conversely, having a licensing agreement solves neither uncontrolled code downloads nor overly broad secret-read rights.

### 9.3. Exceptions must carry enforceable scope

Permitted security exceptions may need:

- Explicit subject/component and version/digest scope.
- Product, environment, and usage mode.
- Risk, evidence, compensating controls, and residual exposure.
- Approving authority alongside decision timestamp.
- Expiration, remediation plan, and owner.
- Early invalidation triggers.
- Gate and operational evidence truly confining enforcement to that scope.

Renewals are new decisions needing re-checks. Version bumps or added egress never inherit old exceptions automatically.

Substantiated false-positive analyses are not vulnerability-acceptance exceptions. Preserve that distinction for accurate metrics and re-evaluation.

## 10. Freshness, re-review triggers, and recovery

### 10.1. Re-evaluating upon relevant changes

| Change | What needs re-evaluation |
|---|---|
| Version, digest, or distribution source shifts | Identity, license/security evidence, and decision links |
| Adding transitive dependencies or vendored code | Inventory scope, usage rights, and new risks |
| Internal to customer packages/SDKs | Distribution rights, obligations, and final-bundle evidence |
| Modifying, shading, or combining components differently | Term applicability and integration risks |
| Expanding data, privileges, or networking | Threat models, controls, and impact conclusions |
| New advisories, compromise events, or origin intel | Security decisions and handling actions |
| Updated license evidence, agreements, or policies | Applicable conclusions and rights scopes |
| Compensating controls lapse or exceptions expire | Release/deployment rights and response options |

Never auto-rewrite historical release licenses merely because upstream websites changed text. Retain used evidence and evaluate new info in exact scopes.

For vulnerability data, static artifacts may need updated assessments. For rights and obligations conclusions, still-applicable portions can hold while evaluating shifts in usage or evidence.

### 10.2. Examples of measurable targets

Illustrative projects may select:

- Every in-scope customer release clears exact-digest gates prior to distribution.
- Advisory data snapshots used at gates are <=24 hours old from latest mandatory source sync success; scanner run times never reset that clock.
- Policy-defined urgent alerts receive initial triage within 4 hours of valid system intake.
- Temporary security exceptions cap at 14 days without new renewal decisions.
- All pre-distribution obligations hold fitting evidence; continuing obligations have owners and tracking mechanisms.
- On review revocations, affected releases/deployments retrieve within tested dataset scales and response times.

These numbers are operational choices, not mandates from cited licenses. Clarify wall-clock vs. business hours, start clocks, and overdue handling.

Coverage percentages must cite denominators. Never drop unanalyzable dependencies from in-scope totals to report 100% completed reviews.

### 10.3. When review services or data sources fail

Authenticated conclusions may continue serving if still matching scope, active, and meeting policy freshness. Never self-permit merely because releases are urgent.

When mandatory conditions go unproven, new candidates hold or reject by cause. That does not demand halting all running workloads; operational actions weigh real risk and separate plans.

When restoring dossier stores, recover decisions, revisions, evidence, exceptions, obligations, and subject bindings. Restoring only an approved flag fails to reconstruct applied rights and conditions.

Rollbacks must also evaluate current conclusions. Old builds might carry new findings or fail current distribution rules.

## 11. Actionable test plan for implementation teams

Ground-truth datasets should cover direct/transitive components, diverse license expressions, conflicting metadata, unfulfilled obligations, and config-dependent risks.

| Case | Setup or action | Acceptance result |
|---|---|---|
| T01 | Both dimensions approved, due obligations finished, subject matches | Release clears gate; decisions bind exact artifact and usage profile |
| T02 | License passes yet security lacks mandatory analysis | Blocked; reason reflects missing security data |
| T03 | Security passes yet distribution rights unclarified | Blocked; scanner outputs never substitute for license conclusions |
| T04 | Transitive component lacks dossier | Never reports full pass; handles gap per policy |
| T05 | Registry states one license, package contents show conflicting evidence | Preserves conflicting sources and demands proper confirmation |
| T06 | AND expression has one unaccepted branch | Never collapses to favorable branch for auto-approval |
| T07 | OR expression holds confirmed choice rights | Logs chosen branch with evidence; keeps original expression |
| T08 | Scanner finds two standalone licenses with unclear relation | Never auto-infers OR |
| T09 | LicenseRef lacks text or unresolved reference | Insufficient evidence, never auto-approved |
| T10 | Notices sit in repo yet miss accepted locations in final bundle | Distribution of that bundle blocked |
| T11 | Packaging obligations done yet parser-isolation control disabled in prod | Conditional security fails for that deployment |
| T12 | Scanner fails or returns report from old execution | Never outputs “0 findings”; checks execution/subject/freshness |
| T13 | Not-affected conclusion relied on old config, then affected feature enabled | Triggers re-evaluation without auto-inheriting old conclusion |
| T14 | Internal approval applied to customer distribution package | Never auto-passes; evaluates new scope and obligations |
| T15 | Same version yet artifact digest changed | Old approval never reused unconditionally; affected parts checked |
| T16 | Security-only user edits license status | Denied, history untouched, audited |
| T17 | Expired, wrong-environment, or wrong-digest exception | Inapplicable; renewals require new decisions |
| T18 | Adding obligations produces package with new digest | Re-checks final package and binds evidence to exact subject |
| T19 | Revoke a review shared across multiple releases/deployments | Traces all ground-truth objects, owners, and gaps |
| T20 | Restore store post-incident and try rolling back old artifact | Preserves revisions/evidence; rollbacks evaluated under current policy |

Schema and expression validations suit unit tests. Inventory links, approval permissions, scanners, and gates need integration tests. Packaging, runtime controls, rollbacks, and recovery need representative environments.

### 11.1. Given–When–Then example

```gherkin
Given an SDK received conditional license approval
And terms mandate notices in bundles prior to customer distribution
And security reviews alongside mandatory controls remain valid
When the pipeline packages artifact A yet omits mandatory notices
Then the gate blocks distributing A with code LICENSE_OBLIGATION_PENDING
And does not flip license decision to REJECTED merely over packaging errors
And does not use security approval to waive license conditions
And audit binds the outcome to digest A and the unfulfilled obligation
```

Positive control cases involve bundles properly fixed with new confirmed subjects and applicable reviews passing through. Testing only systems blocking everything fails to prove valid release flows operate.

## 12. Exercise: designing reviews for a report-export SDK

A team wants to add an SDK into customer-shipped software bundles. Facts about the SDK:

- Metadata declares two license names without clarifying whether optional choice or applying to separate portions.
- Contains a transitive parser ingesting user documents.
- Scanner prints zero CVEs, yet latest data sync missed policy freshness limits.
- Package contains a notice file omitted from customer deliveries by current packaging configs.
- Earlier internal test build held approval.
- SDK includes an option sending telemetry to external endpoints.

Write a specification containing:

1. Identity dossiers and evidence for the SDK, parser, and release bundle.
2. Handling unclear license relationships and who holds conclusion authority.
3. Identifying obligations, execution milestones, and final-bundle evidence.
4. Security review covering document inputs, parser rights, telemetry, and advisory sources.
5. Conditions for reusing still-applicable internal-approval portions.
6. Gates, permitted exceptions, audits, and negative/positive test cases.

One resolution direction keeps license status needing clarification until relationship evidence exists; refreshes security data per policy; evaluates parsers and egress; fulfills obligations per conclusions; inspects final bundles; and grants distribution rights strictly for exact subjects.

Sample traceability chain:

| Link | Content |
|---|---|
| Risk | R-LSR-02 and R-LSR-06: obligations lost moving from internal tests to distribution |
| Requirement | LSR-01, LSR-06, and LSR-11 |
| Architecture | Decision store, obligation tracker, packaging step, and release gate |
| Evidence | License evidence, usage profile, notices inside final bundle, and subject digest |
| Testing | T10, T14, and T18 |
| Operational tracking | Related releases, owners, and active continuing conditions |

The deliverable to achieve is a verifiable decision-making contract: what rights the organization holds, which conditions must be met, which security risks are accepted, and how to prove those conclusions hold true for the software actually released.
