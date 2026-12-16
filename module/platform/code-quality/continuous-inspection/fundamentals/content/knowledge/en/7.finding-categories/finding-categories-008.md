# Handling Different Labels or Classification Scales Across Tools

In the **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS** module, teams integrate code quality evaluation into commits, pull requests (PRs), and CI using rules, quality profiles, and quality gates alongside coverage, duplication, and complexity metrics. When a project uses multiple tools, the same issue may be named or rated differently. A linter might report a warning, a static analysis tool calls it a code smell, a security tool attaches a CWE and rates it High, while a quality management platform uses Major or Critical labels.

If a team compares these labels directly, results can mislead. A High alert from one tool does not necessarily equal High from another; labels like Bug, Error, Vulnerability, or Critical can carry distinct definitions. Teams need a way to read labels in context, preserve original data, and map them to a shared model clear enough for prioritization, reporting, and quality gate enforcement.

This lesson explains how to handle differences in finding types, severities, confidence, and statuses; how to build mapping rules; how to handle duplicate findings; and how to maintain consistent classification across commits, PRs, and CI.

## 1. Why Do Tools Use Different Labels?

Each tool is built for a specific goal and analysis method:

- **Linters and formatters** focus on conventions, structure, syntax errors, or problematic idioms. Outputs are typically error, warning, suggestion, or note.
- **Static analyzers** inspect code without running the full application to detect potential bugs, dangerous data flows, maintainability issues, or improper API usage.
- **SAST tools** look for signs of security weaknesses in source code, typically linking findings to CWEs, security rules, or risk groups.
- **SCA tools** inspect libraries and dependencies, classifying by CVE, impact level, affected versions, and patch status.
- **Secret-detection tools** search for credentials or keys potentially exposed in the repository.
- **Quality analysis tools** aggregate issues, metrics, and gate statuses under the platform's own model.

Differences go beyond wording. Tools can differ in:

1. **Issue-type definitions:** one tool calls it a Bug, another a Reliability issue or Error.
2. **Severity scales:** some use Blocker/Critical/Major/Minor/Info, while others use Critical/High/Medium/Low/Informational.
3. **Severity calculation:** some tools base it on potential impact, while others combine exploitability, CVSS scores, or maintainability cost.
4. **Confidence:** some results are definite detections, while others are merely signals requiring human review.
5. **Lifecycle:** status names like Open, Confirmed, Accepted, Resolved, or Suppressed may not share the same meaning.
6. **Scope:** findings may apply to a code line, file, dependency, container image, infrastructure config, or whole project.

Therefore, do not simply rename labels to make them look alike. First understand the definition and context of the originating source.

## 2. Separating Classification Dimensions Before Mapping

A common mistake is collapsing issue type, severity, and status into a single field—for example, treating Critical as an issue type or Accepted as a severity. These concepts answer different questions.

| Dimension | Question | Example |
|---|---|---|
| Category / Type | Which group does the issue belong to? | Bug, Vulnerability, Code smell, Secret exposure |
| Severity | If the issue occurs, how serious is the impact on the tool's scale? | Critical, High, Major, Minor |
| Priority | How urgently should the team handle this? | P0, P1, P2, P3 |
| Confidence | How certain is the tool or reviewer? | High, Medium, Low |
| Status / Disposition | What handling state is the finding currently in? | Open, Confirmed, False positive, Accepted risk, Resolved |
| Scope | Which scope does the finding apply to? | New Code, entire project, PR diff, dependency |
| Origin | Where did the finding come from? | Rule ID, scanner, tool version, pipeline |
| Evidence | Why was this conclusion reached? | Code location, data flow, CVE, logs, rule description |

For instance, a single finding can simultaneously carry these attributes:

- Category: Vulnerability.
- Source severity: High.
- Confidence: Medium.
- Internal priority: P1.
- Status: Confirmed.
- Scope: New Code in PR.

These fields do not conflict. They describe separate facets of the same finding.

### 2.1. Category is not Severity

Category states the nature of the problem; Severity indicates the impact level as defined by the tool.

For example:

- A Bug can have Blocker or Minor severity.
- A Vulnerability can be rated Critical or Low.
- A Code smell can be ranked Major if it significantly increases maintenance cost.
- A Security hotspot may need review even before being confirmed as a vulnerability.

Do not assume every Vulnerability is Critical or every Code smell is unimportant. Read category, severity, and context together.

### 2.2. Severity is not Priority

Severity generally describes an issue's impact according to a tool or security policy scale. Priority is the team's work-scheduling decision.

A High-severity issue may be handled after a Medium-severity issue if the latter directly affects the payment flow, has high likelihood, and must ship fixed before release. Conversely, a High vulnerability in a rarely deployed component may need further assessment of exploitability and exposure.

Priority must weigh severity alongside:

- Likelihood of occurrence or exploitation.
- Scope of affected users and data.
- Component exposure level.
- Time of discovery and whether the issue sits in new code.
- Remediability and existing mitigations.

### 2.3. Confidence is not Severity

Confidence reflects how certain it is that the finding is accurate or that the described condition truly exists. Severity reflects impact if the issue is valid.

A finding can carry very high potential impact yet low confidence because the tool only spotted a suspicious code pattern. In that case, the right action may be a quick investigation to confirm rather than automatically classifying it as a proven vulnerability.

Do not lower severity simply because confidence is low. Keep both fields separate and define a matching review workflow.

## 3. Building a Shared Team Taxonomy

A shared taxonomy is an internal set of concepts and labels used to unify reporting across multiple sources. It must be simple enough for every team to use while preserving source-tool specifics.

A baseline model can include these groups:

| Internal category | Meaning | Common finding sources |
|---|---|---|
| Bug / Reliability | Can cause incorrect program behavior or instability | Linter, static analyzer, tests, quality platform |
| Vulnerability | Exploitable security weakness | SAST, SCA, secret scanner, container scanner |
| Security review | Code pattern or config needing human security evaluation | Security hotspot, policy scanner |
| Maintainability | Structure increasing cost of reading, changing, or maintaining | Code quality analyzer, linter |
| Duplication | Repeated code blocks per tool criteria | Duplication analyzer |
| Complexity | Complexity or cognitive load exceeding threshold | Complexity analyzer |
| Style / Convention | Violation of code conventions or formatting | Linter, formatter |
| Dependency / License | Library, version, or licensing-term risk | SCA, license scanner |
| Secret exposure | Potential exposure of tokens, keys, or credentials | Secret scanner |
| Configuration / IaC | Inappropriate application or infrastructure configuration | IaC scanner, policy checker |

This taxonomy is an example. Teams can merge or split categories depending on their system, provided criteria for placing a finding in each group are clearly defined.

### 3.1. Preserving source category and canonical category

Do not overwrite the original label after mapping. Store them side by side:

- Source category: the type name emitted by the tool.
- Canonical category: the type mapped under the internal taxonomy.
- Mapping rule: the rule version used to convert.

Example:

| Tool | Source category | Canonical category |
|---|---|---|
| Linter A | no-unused-variable | Maintainability |
| Analyzer B | BUG | Bug / Reliability |
| SAST C | CWE-89 | Vulnerability |
| Quality platform D | CODE_SMELL | Maintainability |
| Secret scanner E | credential-in-source | Secret exposure |

The same source category may require finer classification based on rule ID. For instance, a generic Security group might contain both confirmed vulnerabilities and hotspots needing review. Mapping solely by category name could wrongly merge those two outcomes.

### 3.2. Classifying by reference identifiers

If the finding source provides standard or quasi-standard identifiers, keep them for cross-referencing:

- CWE describes the class of software weakness.
- CVE identifies a publicly disclosed vulnerability in a specific product or component.
- CVSS provides a score and vector evaluating vulnerability severity under the matching standard version.
- OWASP Top 10 or other OWASP groupings help organize and communicate application risk classes.
- Tool Rule ID pinpoints the exact rule that raised the alert.

These identifiers serve different purposes. A CWE is not a severity; a CVE does not automatically dictate internal priority; an OWASP category does not replace a rule identifier. Store them in dedicated fields and note versions or sources as needed.

## 4. Normalizing Severity Scales Without Losing Meaning

Tools may use different severity scales. For example:

| Scale A | Scale B | Scale C |
|---|---|---|
| Blocker | Critical | Critical |
| Critical | High | High |
| Major | Medium | Medium |
| Minor | Low | Low |
| Info | Informational | Info |

The table above shows common labels without claiming levels on the same row share identical definitions. One tool may use Blocker for defects stopping a pipeline or application; another uses Critical based on CVSS score or exploitation risk. Therefore, do not map by name alone.

### 4.1. Read definitions before converting

For each tool, collect:

- Severity definition documentation.
- Rules or rule groups that can generate findings.
- Calculation or tiering criteria.
- Tool version and taxonomy version.
- Additional fields such as exploitability, impact, likelihood, or confidence.

Then determine the matching level under internal policy. If information is insufficient to map confidently, label it Unmapped or Needs review and route to an owner for evaluation. Do not guess severity levels.

### 4.2. Reference internal severity matrix

An internal taxonomy might define levels as follows:

| Internal level | Meaning | Example impact |
|---|---|---|
| Critical | Can cause very severe consequences requiring immediate response | Exposure of high-privilege credentials; severe weakness on a public flow |
| High | Major impact on security, correctness, or availability | Access-control bypass on critical features; defect corrupting core data |
| Medium | Bounded impact or requires specific conditions to occur | Error in an uncommon branch; major code smell on a high-churn component |
| Low | Minor impact, low likelihood, or primarily affects maintainability | Local convention violation, minor structure open to improvement |
| Informational | Information for review; does not by itself assert a defect | Optimization suggestion or optional recommendation |

These are example definitions for team discussion and approval. Organizations must tailor them to product type, security policy, business impact, and response processes.

### 4.3. Mapping multiple sources to one internal level

Mapping is not always one-to-one. One source level may split into multiple internal levels when extra context is added; multiple source labels can also converge onto one internal level when definitions and evidence align.

For example:

- Critical from a secret scanner may map to internal Critical if the secret is still active and holds sensitive permissions.
- Critical from a style rule may not carry equivalent security or operational significance; base mapping on the rule's impact.
- High from SCA may require checking CVSS, exploitation status, affected versions, and whether the package is used at runtime.
- Major from a quality analyzer may be a maintainability issue and should not automatically become High security.

If data is insufficient to decide, keep the source level and an unmapped status until reviewed.

### 4.4. Do not convert numeric scores mechanically

Some tools use numeric scales, such as CVSS scores. Do not take that score and convert it directly into an internal priority without inspecting context.

CVSS describes vulnerability severity based on vector attributes and standard version. Actual risk also depends on deployment environment, exploitability in the system, mitigations, and affected assets. Team priority must incorporate those details.

## 5. Rules for Mapping Tools to a Shared Taxonomy

A solid mapping rule specifies conditions, outputs, version, and owner.

Build it in this order:

1. Identify the source tool and version.
2. Match rule ID or reference identifiers.
3. Determine source category.
4. Read severity and confidence definitions.
5. Map internal category.
6. Map internal severity if sufficient data exists.
7. Record mapping rationale and status.
8. Test the mapping against sample findings before applying across the full pipeline.

Do not rely solely on label text strings. Prefer rule IDs, standard references, definition docs, and structured metadata.

### 5.1. YAML mapping example

~~~yaml
finding_mapping:
  version: "1.0"
  source:
    tool: "Example-SAST"
    tool_version: "4.x"
    rule_id: "SQL-INPUT-001"
    source_category: "Security"
    source_severity: "High"
    confidence: "Medium"
  canonical:
    category: "Vulnerability"
    severity: "High"
    confidence: "Medium"
    mapping_status: "reviewed"
  references:
    - type: "CWE"
      id: "CWE-89"
  rationale: "Rule detects input data concatenated into a query statement"
~~~

This structure is illustrative, not a schema to apply directly to a specific product. Some sources do not provide confidence or reference IDs; when missing, do not fabricate values.

### 5.2. Precedence order during mapping

When multiple fields describe a finding, teams can prioritize:

1. Specific Rule ID and rule documentation.
2. Standard references like CWE or CVE where applicable.
3. Tool-supplied category and severity.
4. Code evidence and context.
5. Review outcome from an accountable person.

Dashboard display names are supporting information only. If two fields conflict, preserve source data and flag for review rather than silently picking one label.

### 5.3. Mappings must be versioned

When a team changes category or severity definitions, historical results may be interpreted differently. Thus, mappings need versions, effective dates, and change logs.

Example:

- 1.0: initial taxonomy for Bug, Vulnerability, and Maintainability.
- 1.1: split Secret exposure into a separate category.
- 2.0: updated severity mapping criteria after security policy updates.

Do not alter old mappings without leaving an audit trail. When reporting trends across periods, you need to know which mapping version normalized each result.

## 6. Handling Statuses and Human Decisions

Status describes a finding's lifecycle, not its severity. Some tools use Open, Confirmed, Resolved, Closed, Suppressed, or Accepted; definitions can differ.

An internal taxonomy can use conceptual statuses:

| Internal status | Meaning | Transition condition |
|---|---|---|
| New | Newly ingested finding | Metadata and source saved |
| Needs triage | Not yet fully verified or classified | Assigned to reviewer |
| Confirmed | Valid finding | Evidence verified |
| False positive | Finding invalid in context | Rationale and evidence recorded |
| Accepted risk | Real finding accepted under controls | Approver and review deadline recorded |
| Deferred | Valid but handled later | Ticket, owner, and timeline recorded |
| Resolved | New analysis shows issue is addressed | Evidence on new revision |
| Closed | No longer needs tracking per workflow | Verification complete and audit trail saved |

Do not treat Suppressed as synonymous with Fixed. Suppressed may simply mean the alert was hidden or excluded from a report. Know the reason, scope, and expiration of any suppression.

### 6.1. False positive

False positive means the tool flagged an issue while contextual evidence shows the condition does not actually occur. Record:

- Rule ID and tool version.
- Description of the suspected condition.
- Evidence showing why the finding is invalid.
- File, component, and applicability scope.
- Verifier and timestamp.

Never use false positive simply because an alert is hard to fix or clashes with a PR deadline.

### 6.2. Accepted risk

Accepted risk is an intentional decision regarding a real issue. The record needs impact, acceptance rationale, mitigations, approver, scope, and review date. Security risks must be approved under organizational authority.

### 6.3. Resolved and Closed

An issue should only be marked Resolved when analysis results or adequate evidence show the condition no longer exists. Closed is a workflow state after the owner confirms no further tracking is required. Platforms may merge these two states; teams must document their meaning when integrating data.

## 7. Duplicate Findings Across Tools

When multiple tools inspect the same code, they can flag the same problem under different rules. For instance, SAST and a quality analyzer both warn on a string-concatenated SQL query; a linter and an analyzer both flag an unused variable.

Counting every alert as an independent issue inflates dashboard counts and spawns duplicate tickets.

### 7.1. Distinguishing same root cause from same symptom

Two alerts can share:

- Same location and same root cause.
- Same root cause while pointing to different locations.
- Same location while describing two distinct risks.
- Similar names or categories while unrelated in substance.

Do not auto-merge merely for matching file or line. Compare rule IDs, issue types, locations, evidence, and impact.

### 7.2. Identity key for deduplication

A suggested key can combine:

- Project key.
- Repository and commit or branch context.
- File and code region.
- Canonical category.
- Rule ID or reference identifier.
- Finding fingerprint if provided by the tool.

Conceptual key example:

~~~text
project + canonical-category + file + code-region + root-cause-reference
~~~

Do not include the full commit SHA in a long-lived dedup key if you want to track the same issue across commits. SHAs identify the revision where it was detected; fingerprints or stable issue IDs work better for lifecycle tracking.

### 7.3. Preserving provenance when merging

When multiple alerts share one root cause, you can create one representative internal issue linking the source alerts. Keep:

- All tool names and rule IDs.
- Links or IDs of original findings.
- Tool versions.
- Source-specific evidence.
- Merge rule and timestamp.
- How resolution statuses synchronize.

If one alert is resolved while another tool still fires, check whether they truly describe the same condition before closing both.

## 8. Applying the Taxonomy in Quality Gates

Quality gates should rely on categories, severities, and statuses normalized by policy. If each tool uses a different scale, a rule like "zero High issues" becomes inconsistent.

A policy can specify:

- Zero confirmed new Vulnerabilities at internal Critical or High level.
- Zero unresolved new Secret exposures.
- New Bugs on critical flows must be fixed or hold an approved exception.
- Code smells and duplication evaluated against dedicated thresholds.
- Unmapped findings must not be silently ignored; they require review or handling per policy.

### 8.1. Conceptual policy example

~~~yaml
quality_gate:
  scope: new_code
  conditions:
    - category: Vulnerability
      severity_in:
        - Critical
        - High
      allowed_status:
        - Resolved
      max_open: 0
    - category: Secret exposure
      max_open: 0
    - category: Bug
      severity_in:
        - Critical
        - High
      max_open: 0
  unmapped_findings:
    action: require_review
~~~

This example illustrates the concept. Exact field names, categories, statuses, and configurability depend on the platform. Clearly define how Accepted risk, Deferred, and False positive are handled under approval workflows.

### 8.2. Do not let mapping weaken protection

When mapping to a shared taxonomy, avoid diluting severity or dropping critical categories.

For example, if a source reports Critical yet mapping fails to recognize the rule ID, never default to Informational. Mark it Unmapped and require review. For security findings, a temporary rule preserving source severity until mapping is verified may be warranted.

### 8.3. New Code and legacy issues

PR gates typically focus on New Code to stop fresh issues. However, taxonomy and mapping must also apply consistently to legacy issues so project-wide dashboards do not fracture across conflicting classifications.

When updating mappings, decide whether historical data is recomputed or applied only to new analyses. Otherwise, category or severity trends may shift due to classification policy rather than actual code improvements.

## 9. Integrating Multi-Tool Data in CI

A pipeline can ingest outputs from multiple sources:

~~~mermaid
flowchart TD
    A["Commit / Pull Request"] --> B["CI build and test"]
    A --> C["Linter"]
    A --> D["Static analysis / SAST"]
    A --> E["SCA / Secret / IaC scan"]
    B --> F["Coverage report"]
    C --> G["Finding ingestion"]
    D --> G
    E --> G
    F --> H["Quality metrics"]
    G --> I["Preserve source findings"]
    I --> J["Normalize category / severity / status"]
    J --> K["Deduplicate and correlate"]
    H --> L["Quality evaluation"]
    K --> L
    L --> M["Quality Gate / PR status"]
    M --> N["Review, fix, or documented decision"]
~~~

An integration workflow should perform:

1. Collect artifacts or API results from each tool.
2. Verify results belong to the right project, branch, PR, and commit.
3. Preserve original data or source references.
4. Normalize category, severity, confidence, and status using a versioned mapping.
5. Detect duplicates and link originating sources.
6. Evaluate quality gate conditions.
7. Display results alongside provenance, evidence, and mapping rationale.

### 9.1. Distinguishing tool errors from quality findings

CI must distinguish:

- Tool ran successfully and detected issues.
- Tool ran successfully and detected no issues.
- Tool failed to run or results could not be ingested.
- Mapping failed to recognize a source label.
- Analysis is pending.

If SAST fails to run due to an authentication error, you cannot conclude "0 vulnerabilities." If a scanner completes successfully and reports nothing within its defined scope, 0 can be recorded within the tool's limits. If a new label lacks a mapping, flag it Unmapped rather than ignoring it.

### 9.2. Metadata to preserve

For every finding, store or reference at a minimum:

| Field | Purpose |
|---|---|
| Source tool and version | Identify origin and interpretation |
| Source finding ID | Trace original finding |
| Rule ID | Identify specific rule |
| Source category/severity/status | Preserve original meaning |
| Canonical category/severity/status | Report under shared taxonomy |
| Confidence | Know certainty level |
| File, line, or component | Identify location |
| Commit SHA, branch, PR | Tie to exact revision |
| Mapping version | Reproduce normalization |
| Evidence and references | Support review and investigation |
| Owner, decision, and timestamps | Track resolution lifecycle |

It is unnecessary to copy every piece of tool content into a new store. Storing IDs and source links suffices if data remains stably accessible, provided assignees can reopen the evidence.

## 10. End-to-End Example: Multiple Tools Reporting the Same Issue

A PR adds an order-search feature. The pipeline receives three results:

| Source | Source label | Source level | Message |
|---|---|---|---|
| Linter | Warning | Warning | Query-building function has direct string concatenation |
| SAST | CWE-89 / Security | High | Input data can flow into SQL query |
| Quality analyzer | Vulnerability | Critical | Unsafe query pattern per platform rule |

The team should not count these three results as three independent vulnerabilities. They check location and evidence, confirming all three point to the same query and same root cause.

Handling workflow:

1. Keep the three original findings and distinct rule IDs.
2. Map them to the internal category Vulnerability.
3. Cross-check each tool's severity definition and input-data evidence.
4. Create one representative issue linking all three sources.
5. Assess impact, exploitability, and usage scope of the query.
6. Assign remediation via parameterized queries and add tests.
7. Re-run tests and all scanners on the new commit.
8. Verify source findings are resolved, then close the representative issue.

Suppose the linter no longer warns, SAST raises no alert, and the quality analyzer reports no vulnerability on the new revision. The team preserves links between the representative issue and the three source findings for historical traceability.

If one tool still reports, do not auto-close the remaining alert. Check whether that rule detected a different data flow or simply updated later.

## 11. Taxonomy Governance and Handling Changes

The shared taxonomy is part of quality policy, so it needs an owner and change process.

### 11.1. Who is responsible?

Roles can be divided as:

- **Platform or DevEx:** maintains data schema, CI integrations, and technical mappings.
- **Security team:** defines classification for vulnerabilities, secrets, risk levels, and security exceptions.
- **Engineering leads:** define categories for reliability, maintainability, and business prioritization.
- **Project owners:** confirm code scope, rule profiles, and appropriate gate conditions.
- **Reviewers:** inspect unclear mappings and decide whether extra investigation is needed.

One person or group must hold final accountability for the taxonomy to prevent each project from inventing incompatible labels.

### 11.2. When adding a tool or upgrading versions

Before introducing a new source into the pipeline:

1. Inventory the categories, severities, confidence levels, and statuses the tool emits.
2. Read the tool's definitions and examples.
3. Create mappings for critical rules.
4. Clearly mark unmapped fields.
5. Test with a reviewed set of sample findings.
6. Check impact on dashboards and quality gates.
7. Record mapping version and effective date.

After upgrading a scanner, rules may change IDs, categories, or severity ratings. Compare pre- and post-upgrade results to determine whether shifts stem from code, tool, or taxonomy.

### 11.3. Periodic mapping reviews

Review mappings when:

- New categories or severities appear.
- Unmapped rates rise.
- Many false positives cluster on the same rule.
- Gates fail unexpectedly after an upgrade.
- Security or business policies change.
- An internal category becomes overly broad and hard to prioritize.

Mappings should not become a static list nobody owns. Track versions, approvers, and change rationales.

## 12. Checklist for Handling Cross-Tool Label Differences

When receiving outputs from multiple tools, verify:

- [ ] Identified source tool, version, and rule ID for each finding.
- [ ] Preserved original category, severity, and status.
- [ ] Category, severity, priority, and confidence are stored as separate fields.
- [ ] Source label definitions were read prior to mapping.
- [ ] Canonical category accurately reflects the nature of the issue.
- [ ] Internal severity rests on impact and agreed criteria.
- [ ] Unmapped findings are flagged Unmapped or Needs review.
- [ ] CWE, CVE, CVSS, or OWASP references are stored for their intended purpose.
- [ ] Duplicate-cause alerts are linked without losing provenance.
- [ ] False positive, Accepted risk, and Deferred include rationale, owner, and deadline.
- [ ] Quality gates use an approved taxonomy and mapping version.
- [ ] Scanner errors or missing data are never interpreted as zero issues.
- [ ] Mappings are tested and retain change history.
- [ ] PRs and dashboards display evidence tied to the matching revision.

## Conclusion

Labels and classification scales across tools cannot be compared directly by name alone. Teams must separate category, severity, priority, confidence, status, and scope; read source definitions; and map to a versioned internal taxonomy. Normalization must preserve original labels and evidence, flag unmapped cases, handle duplicate findings in a controlled manner, and enforce quality gates under approved policy. When CI maintains provenance, mappings, and resolution statuses, teams can prioritize alerts consistently, avoid double-counting, and make quality decisions based on evidence rather than individual tool label names.
