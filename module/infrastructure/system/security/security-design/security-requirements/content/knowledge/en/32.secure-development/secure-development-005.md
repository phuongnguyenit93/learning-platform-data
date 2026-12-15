# Dependency scanning

## 1. What is dependency scanning?

**Dependency scanning** is the process of identifying software components within a defined scope, matching them against relevant risk data, and producing results for evaluation and handling. In this lesson, the focus is scanning known vulnerabilities in libraries, packages, and components related to the product or the build process.

The process typically involves: accurately identifying components/versions, building dependency relationships, matching advisories, assessing actual impact, enforcing policies, and tracking remediation. Some products also provide license, provenance, or other signals; separately specify which capabilities are actually used and verified.

In the **Secure development** chapter of module `SECURITY_SECURITY_DESIGN_SECURITY_REQUIREMENTS`, the goal is to turn "the pipeline must run a dependency scanner" into measurable requirements: what gets scanned, using which data sources, when evidence is sufficient, which issues must block, who handles findings, and what evidence confirms remediation.

After this lesson, learners should know how to:

- Select scope across source, build, artifact, and deployment.
- Distinguish component presence, advisory match, and actual impactability.
- Specify completeness, freshness, provenance, and binding of reports.
- Design gates that do not confuse scan errors with zero findings.
- Manage triage, exceptions, upgrades, testing, and re-evaluation of running artifacts.

Package names, advisories, versions, schemas, and thresholds in this lesson are illustrative data; they do not represent real vulnerabilities or mandatory policies for every organization.

## 2. Which questions does a scanner answer?

| Evidence/activity | Primary question | Limits to keep clear |
| --- | --- | --- |
| Manifest and lock/resolution data | Which components does the build declare or select? | Does not automatically cover every file/native/OS package actually packaged |
| SBOM/inventory | Which components exist in the artifact/scope? | Does not prove all components were identified or are vulnerability-free |
| Dependency scan | Which components match the used risk dataset? | Does not detect unknown vulnerabilities or application logic flaws |
| SAST | What suspicious patterns/flows exist in analyzed code? | Does not replace inventory and full external dependency matching |
| Dynamic testing | What behavior/risk occurs under test conditions? | Does not prove every component/version is unaffected across all configs |
| Reachability/assessment | How can relevant code paths/conditions be exercised? | Missing or incomplete analysis does not equal unexploitable |
| Release gate | Given current evidence, does policy permit release? | A decision for one artifact/time does not hold forever across deployments |

A present dependency does not mean every advisory sharing its name applies. An advisory match also does not always prove exploitability in the application. Conversely, unproven reachability does not mean the component is guaranteed unaffected.

Distinguish at least three statements:

1. **No findings found within the scanned scope using this data.** This is a conditional result.
2. **Unable to evaluate or evaluation incomplete.** This is missing evidence, not a clean result.
3. **Findings exist but are assessed/exempted within proper scope.** Risks and decisions must still be retained for traceability.

## 3. Scan scope and checkpoints

### 3.1. Scanning the right target

Targets may be commits, resolved graphs, application archives, platform-specific images, build tools, or deployment artifact sets. For each decision, specify which target must be protected and which immutable identifier binds to the report.

| Scope | Content to inspect | Commonly missed items |
| --- | --- | --- |
| Source/manifest | Direct dependencies, vendored files, and declared profiles | Does not accurately reflect resolved dependencies or final artifacts |
| Build/resolution | Transitive dependencies, plugins, generators, in-scope toolchains | Pinning only direct versions or ignoring code executed in CI |
| Application artifact | Packaged components, shaded/repackaged code, native libraries | Manually copied libraries absent from manifests |
| Container/distribution | Application, runtime, and OS packages per image/platform | Scanning only a JAR then concluding the entire container has no findings |
| Runtime/deployment | Running artifacts, plugins, or items added via volumes/dynamic install | Current source is fixed while environments still run stale artifacts |

A build/test scope does not automatically mean low risk: plugins or test dependencies can run on workers with source read access and affect artifacts. Different policies may apply compared to runtime, but do not drop them via a scope label alone.

### 3.2. Lifecycle checkpoints

- When dependencies, manifests, profiles, repositories, or build tools change: detect graph changes and new findings early.
- When producing final artifacts: confirm inventory and results apply to the exact content to be released.
- Before promote/deploy: verify digest, scope, assessment data, and current policy.
- On a schedule or when new advisories/data arrive: re-evaluate supported/deployed artifacts.
- On rollback/restore or runtime/plugin changes: verify prior evidence still applies and current policy permits it.

There is no need to reinstall or rebuild an immutable artifact just to evaluate a new advisory if inventory is reliable and tooling supports that workflow. However, if prior inventory is found to miss components, fix the evidence and identify affected decisions.

### 3.3. Artifact identity and scan configuration

Filenames, tags, or branch names can be retargeted. Release-gating reports must bind to the immutable digest/identifier of the exact artifact, platform where applicable, scan profile, engine/ruleset version, data source, and policy revision.

If builds use different profiles, platforms, or package extra components, a report for the same Git commit may not accurately describe the final artifact. Verify linkage across source, resolution, artifact, and report instead of matching project names alone.

## 4. Threat model and invariants

### 4.1. Assets and assumptions

Assets include the soundness of release decisions, CI data/credentials, deployed code and artifacts, advisory responsiveness, and residual-risk evidence.

Assume actors could introduce a risky dependency, alter low-privilege configs/exclusions, cause stale outputs to be reused, or supply reports for the wrong subject. Operational errors, incomplete identification data, and scanners lacking support for a packaging format can also cause missing evidence without an attack.

| Risk ID | Scenario | Consequence | Requirement direction |
| --- | --- | --- | --- |
| DSR-01 | Scanning only direct dependencies or wrong profile | Misses transitive/packaged dependencies | Clear scope and resolution/artifact reconciliation |
| DSR-02 | Scanner errors/times out yet pipeline reads an empty finding list | Fails open without evaluation | Separate technical status and gate never turns error into clean |
| DSR-03 | Old report for artifact A used for artifact B | Decision applies to wrong software | Subject digest, platform, and immutable binding |
| DSR-04 | Database is stale or sync failed | Misses known info or uses unqualified data | Freshness evidence, provenance, and stale-data policy |
| DSR-05 | Mismatched name, ecosystem, version, or variant | False reporting or missed risk | Normalized identity and triage of uncertainty |
| DSR-06 | Global suppressions, perpetual exceptions, or wrong-scope VEX | Lost findings and unauthorized bypasses | Owned, scoped, justified decisions with expiry/triggers |
| DSR-07 | Version bumped in source while artifact/deployment unchanged | Marked fixed while vulnerable build still runs | Verify new artifacts and actual deployments |
| DSR-08 | Relying solely on severity or insufficient reachability | Mis-prioritization or ungrounded not-affected claims | Risk, confidence, and applicability evaluation |
| DSR-09 | Scanner/resolver runs untrusted project code with broad credentials | CI compromise or source/token leakage | Least-privilege scan environment and execution/network controls |
| DSR-10 | Parser/report or input database tampered with | Gate trusts forged evidence or overloads | Source/schema verification and resource limits |
| DSR-11 | Transitive finding dropped via exclusion while still packaged | "Fixed" status mismatches inventory | Inspect actual contents and graph changes |
| DSR-12 | Scanned releases not re-evaluated when advisories change | Risk persists indefinitely in supported products | Deployment inventory and owned re-evaluation flow |

### 4.2. Security invariants

1. Only use qualified evidence bound to the right subject/scope for the corresponding release decision.
2. Failed scans, incomplete scope, unclear identity, and stale data never default to zero findings.
3. Exceptions/assessments never erase component presence or finding history.
4. Remediation closes only with evidence covering committed content and scope, not merely a manifest edit.
5. Scanning tools never receive excessive privileges or become an uncontrolled execution path for untrusted code.

## 5. Scan evidence contract

### 5.1. Required fields

| Group | Content to specify |
| --- | --- |
| Subject | Target type, digest, platform/profile, build/release linkage |
| Inventory | Package/ecosystem/namespace/version, variant when needed, component reference, and identification source |
| Graph/scope | Direct/transitive, runtime/build/test per contract, included/excluded, and coverage gaps |
| Execution run | Run ID, engine/version, ruleset, effective config, start/end timestamps |
| Source dataset | Approved sources, snapshot/version, dataset timestamp, and sync/verification outcome |
| Technical status | Complete/incomplete/error, which parts succeeded/failed, and tool limits |
| Finding | Advisory/alias, accurate component identity, range/match basis, severity/source, confidence |
| Assessment | Evidenced affected/not affected/unknown, conditions, authorized source, validity scope |
| Decision | Policy revision, block/allow/exception, reason code, owner, and remediation links |

This is an illustrative data contract, not mandatory field names of a specific scanner format. Adapters must map fully and detect missing critical fields when swapping tools or report versions.

### 5.2. Matching and normalizing findings

Display name alone is insufficient for matching. Reconcile ecosystem, namespace, version, and proper identification data; sometimes variants, downstream packages, or vendor backport patch data must be checked.

Do not compare versions lexicographically on a whim, and do not assume every ecosystem shares the same version/range rules. Never replace unknown versions with `0.0.0` or "latest" to inflate completion rates.

One advisory may have multiple aliases. Avoid counting the same issue as multiple findings simply due to alias IDs, while preserving aliases/sources for traceability. Conversely, do not merge two different packages or applicability conditions merely because they share an advisory label.

Finding tracking keys should combine normalized component identity and advisory within product scope, linking each observation to its corresponding artifact/version/deployment. Do not mint a fresh random ID on every scan, losing history or resetting remediation clocks.

### 5.3. Dataset freshness

Scanner execution time, database download time, and dataset snapshot time mean different things. Running today against a week-old database does not satisfy a policy requiring snapshots under 24 hours old.

Specify which timestamp measures data age, its trusted source, clock skew tolerance, and behavior when evidence is missing. Do not trust an unverified self-reported timestamp inside a report to prove freshness. Nor does fresh data mean every vulnerability is known or immediately processed upstream.

An immutable artifact's SBOM/inventory may remain valid while assessments need updates due to new advisories/rulesets. Never mint a new SBOM timestamp just to mask stale risk data.

## 6. Verifiable requirements

The thresholds below are illustrative acceptance contracts for a product group. They must be approved by owners based on risk and operational capacity, not treated as universal SLAs for all dependencies.

| ID | Requirement | Owner | Passing evidence |
| --- | --- | --- | --- |
| DSC-01 | Each product type must have approved scan scope, inventory sources, ecosystems/platforms, exclusions, and owner. | Product/security owner | Profile covering application, build/runtime/OS components per scope; unsupported gaps explicitly stated |
| DSC-02 | Inventory must reconcile against resolution and artifacts per contract, including transitive dependencies and non-manifest packaged items. | Build/platform | Direct/transitive, copy/shade/native, or image package fixtures expose matches/gaps without silent omissions |
| DSC-03 | Reports and decisions must bind to exact subject digest, platform, and scan config; tags/filenames are never sole proof. | Build/release | Changing artifact or platform invalidates prior evidence; stale output cannot cover new builds |
| DSC-04 | Sources/engines/reports/rulesets must be controlled and verified under the trust model; invalid schemas or untrusted sources cannot feed gates. | Supply-chain platform | Altered reports, unapproved sources/engines, or missing critical fields caught before decision |
| DSC-05 | Complete, incomplete, and error statuses must be independent of finding lists; missing output/timeout/coverage gaps never yield clean. | Platform/QA | Fault injection per stage, empty reports, and partial scans; gate properly classifies as unevaluated |
| DSC-06 | Example advisory data at gate must be at most 24 hours old per verified snapshot; anomalous timestamps or missing freshness proof are not accepted by default. | Vulnerability management | Age-boundary tests, stale snapshots, sync failures, and untrusted source timestamps |
| DSC-07 | Matches must preserve ecosystem/namespace/version identity and basis; unknown/alias/false matches are classified without mutating data to pass gates. | Vulnerability management | Same-name cross-package, differing version/range rules, advisory aliases, and unknown-version tests |
| DSC-08 | Gates must apply versioned policy for severity, applicability, confidence, scope, and exceptions; technical errors cannot be masked by finding exceptions. | Release/security | Positive/negative tests and decision tables; identical inputs/policy yield explainable decisions |
| DSC-09 | Triage must distinguish false matches, affected, evidenced not affected, and unknown; missing reachability never proves not affected. | App/security owner | Incomplete reachability preserves unknown; not affected carries verified rationale/scope/source |
| DSC-10 | Exceptions/VEX must bind to advisory/component, product/artifact or explicit scope, conditions, owner, approval authority, and expiry/re-eval triggers. | Risk/security owner | Expired, wrong-digest/config exceptions or overly broad suppressions fail to pass releases |
| DSC-11 | Remediation needs an owner and policy deadline; rescans or finding ID changes must not blindly reset risk age. | Product owner | Tracks first-seen/triage/deadline and chain of affected artifacts across scans |
| DSC-12 | Close as fixed only when the component or affected condition changed across right scope, new artifact is verified, and committed deployments/branches are handled. | Application/release | Changed declared version while old artifacts/deployments persist does not report fully fixed |
| DSC-13 | Scanners/resolvers must run with least privilege, bounded resources and network; never run untrusted project scripts/plugins with release credentials. | CI/platform | Malicious project/parser fixtures fail to read secrets, write repos/releases, or fetch out-of-scope resources |
| DSC-14 | Exclusion, suppression, and gate configs must have privilege/change controls; audits record actor, reason, and revision. | Platform/security | Low-privilege config edits cannot silently drop findings/scope or disable blocking checks |
| DSC-15 | Supported/deployed artifacts need inventory and re-evaluation workflows; e.g., initial candidate list within 4 hours of receiving an actionable advisory. | Response/operations | Drill locating exact releases/platforms/deployments with candidates/unknowns and owners |
| DSC-16 | Promote/rollback/restore must check current policy/assessments and keep evidence links; past decisions do not stay valid forever. | Release/operations | Restoring a valid artifact with stale assessment or expired exception is handled under current policy |
| DSC-17 | Logs/reports/metrics must trace subject, run, source, policy, and decision without leaking secrets/excess source or collapsing errors into clean. | Operations/security | Audit inspection across states, upload/debug channels, and data access scopes |
| DSC-18 | Engine, schema, ruleset, dataset source, or packaging changes require regression against known fixtures and verification of effective config. | Platform/QA | Tests catch match, coverage, alias, or exit/result semantics shifts prior to broad rollout |

## 7. Pipeline design and failure behavior

### 7.1. Flow from inventory to decision

```text
Source + resolution/profile + final artifact per platform
                         |
                         v
Collect/reconcile inventory per approved scope
                         |
                         v
Scanner in bounded worker, controlled data sources
                         |
                         v
Normalize report: technical status + coverage + findings + dataset info
                         |
                         v
Verify origin/subject/schema/freshness
                         |
                         v
Triage and scoped assessments/exceptions
                         |
                         v
Versioned policy gate → allow / block / approved exception
                         |
                         v
Remediation + artifact/deployment verification + re-evaluation
```

Never place "if report file is missing, use previous scan file" in normal flow. Workspaces/caches can hold outputs from different commits or artifacts. Create explicit run contexts and validate the subject of received outputs.

### 7.2. Adapters must not check exit codes alone

Tools distinguish findings and execution errors via different exit codes/schemas. Adapters must be specified and tested against the exact tool contract: never assume every non-zero exit code is the same error class, and never assume zero means zero findings or full coverage.

```text
evaluate_release(subject, scan_profile, policy):
    inventory = collect_and_reconcile_inventory(subject, scan_profile)
    require_inventory_scope_and_identifiers_sufficient(inventory)

    execution = run_scanner_in_bounded_worker(subject, inventory)
    report = normalize_using_supported_engine_contract(execution)
    require_report_present_and_schema_valid(report)
    verify_report_origin_and_approved_engine_configuration(report)
    require_subject_digest_platform_and_run_binding(report, subject)
    require_technical_status_complete_and_coverage_sufficient(report)
    require_approved_dataset_snapshot_and_time_evidence(report, policy)

    candidates = normalize_component_advisory_identity_and_aliases(report)
    findings = attach_current_verified_assessments_and_exceptions(
        candidates, subject, policy
    )
    decision = evaluate_all_findings_and_global_gate_conditions(findings, policy)
    persist_report_decision_owner_and_remediation_links()
    return decision
```

Self-declared report completeness from a tool is insufficient if the input inventory was already missing items. Reconcile scope upstream and preserve identification limits of both inventory and scanner.

### 7.3. Scanning in a least-privilege environment

Scanners and parsers process untrusted inputs. If a step resolves dependencies via build tools, consider that projects might run scripts, plugins, or code generators. Never run arbitrary code from untrusted branches with signing/release tokens or broad repo write privileges.

Workers need bounds on time, resources, readable/writable files, and networking per task. Credentials to fetch artifacts/advisories, if needed, must be tightly scoped and never dumped into reports/debug output. Verified pre-synced datasets can be supplied inside low-privilege scan environments instead of granting broad download/execution privileges to scanners.

Do not auto-resolve external references, fetch URLs, or decompress unbounded content from untrusted reports/SBOMs. When a job hits limits, return an incomplete/error technical status per contract rather than converting it into empty findings to meet a release deadline.

## 8. Illustrative gate policy

The following YAML is an **illustrative system-owned policy schema**, not flags or a config file to feed directly to a specific scanner.

```yaml
policyRevision: dependency-gate-demo-r3
subject:
  requireImmutableDigest: true
  requirePlatformBindingWhenApplicable: true
coverage:
  requireCompleteDeclaredScope: true
  requireTransitiveDependencies: true
  requireArtifactReconciliation: true
execution:
  maxWallTimeSeconds: 600
  maxReportBytes: 20971520
  maxConcurrentScansPerWorker: 2
  externalReferenceResolution: disabled
advisoryData:
  maxSnapshotAgeHours: 24
  maxFutureSkewSeconds: 300
  requireApprovedSource: true
technicalFailure:
  decision: block
  findingExceptionCannotOverride: true
findingPolicy:
  highOrCriticalAffectedOrUnknown: block
  unknownSeverityWithoutVerifiedDisposition: review-required
  mediumOrLowAffectedOrUnknown: allow-with-remediation-tracking
  verifiedNotAffectedInCurrentScope: allow-with-evidence
  verifiedCurrentFindingException: allow-by-exception
```

Worker count is just one factor in global limits; `maxConcurrentScansPerWorker: 2` does not automatically establish a service-wide cap of 2. Queueing, priority, and global budgets must be specified when many projects scan concurrently.

### 8.1. Policy evaluation order

1. Check global conditions: valid origin/report, matching subject, sufficient scope, complete scan, and fresh dataset.
2. Verify assessments/exceptions still apply to the exact finding and target.
3. Apply the per-finding decision table and aggregate release outcome.
4. Retain bypassed findings, rationales, owners, and deadlines; never delete them from reports.

Finding exceptions must not override report errors, subject mismatches, or partial scans. If an organization has an emergency release process accepting missing technical evidence, that must be a separate risk decision with matching authority/scope/evidence, not a side effect of an advisory suppression.

In the example policy, High/Critical findings that remain affected or unknown block. Allowing Medium/Low with tracking does not mean they are proven unaffected; owners and remediation deadlines remain mandatory. Unknown severity requires review rather than silently downgrading to Low.

Not-affected assessments apply only with verified source/rationale/scope. False package-identity matches must be fixed/classified with evidence rather than using blanket suppressions for similarly named packages.

### 8.2. Freshness and boundary testing

Suppose the gate uses trusted time `T` and verified advisory snapshot `S`. The example policy accepts data age up to 24 hours inclusive; future timestamps beyond 300 seconds fail qualification:

```text
age = T - S

-300 seconds <= age <= 24 hours
```

A snapshot at exactly 24 hours passes age checks; 24 hours plus 1 test-resolution unit fails. Future timestamps within skew only tolerate clock drift per policy, never proving real data was published in the future. Missing time sources or snapshot evidence still fail even if subtraction appears close.

Dataset freshness and finding age serve different purposes. Syncing a new database never resets remediation deadlines on known findings.

### 8.3. Java example classifying assessed findings

The JDK 17 snippet illustrates only the per-finding decision table. Assessments and exception booleans must be verified by the triage system for the exact subject/policy/gate timestamp, never taken directly from JSON submitted by a release requester.

```java
import java.util.Objects;

public final class DependencyFindingPolicy {
    public enum Severity { CRITICAL, HIGH, MEDIUM, LOW, UNKNOWN }
    public enum Applicability { AFFECTED, NOT_AFFECTED, UNKNOWN }
    public enum Decision {
        BLOCK,
        REVIEW_REQUIRED,
        ALLOW_WITH_REMEDIATION_TRACKING,
        ALLOW_WITH_NOT_AFFECTED_EVIDENCE,
        ALLOW_BY_VERIFIED_EXCEPTION
    }

    public record AssessedFinding(
            Severity severity,
            Applicability applicability,
            boolean currentScopedExceptionVerified) {
        public AssessedFinding {
            Objects.requireNonNull(severity);
            Objects.requireNonNull(applicability);
        }
    }

    public static Decision classify(AssessedFinding finding) {
        Objects.requireNonNull(finding);
        if (finding.applicability() == Applicability.NOT_AFFECTED) {
            return Decision.ALLOW_WITH_NOT_AFFECTED_EVIDENCE;
        }
        if (finding.currentScopedExceptionVerified()) {
            return Decision.ALLOW_BY_VERIFIED_EXCEPTION;
        }
        return switch (finding.severity()) {
            case CRITICAL, HIGH -> Decision.BLOCK;
            case UNKNOWN -> Decision.REVIEW_REQUIRED;
            case MEDIUM, LOW -> Decision.ALLOW_WITH_REMEDIATION_TRACKING;
        };
    }
}
```

Record or field names do not create roots of trust. Before calling this method, verify origin, approval authority, rationale, scope, and validity of assessments/exceptions. An unverified NOT_AFFECTED status must never enter the record as if evidenced.

The function does not check report origin, completeness, coverage, subject digest, database age, or exception expiry. Those steps sit upstream in the global gate and assessment service. An allow outcome for one finding must never override global conditions or other blocking findings.

Never return a single generic `secure=true` boolean for all allow decisions. Passing via exception, passing with not-affected evidence, and passing with remediation obligations carry distinct meanings and duties.

## 9. End-to-end example: transitive dependency and remediation verification

Suppose application `demo-orders` uses `demo-client@1.5.0`, which pulls in `example.demo/demo-parser@2.3.0`. Both the resolved graph and artifact A contents confirm the parser is present.

Synthetic advisory `ADVISORY-DEMO-002` specifies an affected range for this test package from 2.0.0 up to before 2.4.0 and assigns High severity in the fixture. This is not a real advisory. No valid not-affected evidence or exception exists for the application.

```text
artifact A
  └─ demo-orders
       └─ demo-client@1.5.0
            └─ demo-parser@2.3.0
                 └─ ADVISORY-DEMO-002: candidate/affected per fixture
```

Under the example policy, the gate blocks because the High finding remains affected/unknown. Reports must preserve the dependency path so owners know where the parser comes from, rather than merely telling the app team to "remove the parser from the list."

| Change/evaluation | Expected outcome |
| --- | --- |
| Scan only direct dependencies | Coverage fails scope; missing-parser list cannot conclude clean |
| Add exclusion in scanner while artifact A still bundles parser | Not treated as fixed; exclusion changes require policy control and evidence |
| Edit parser declaration while lock/resolution still picks 2.3.0 | Actual artifact still evaluated against present components; manifest diff insufficient |
| Build artifact B bundling parser 2.4.1 per fixture range | Bind report accurately to B and rescan; this test advisory no longer applies by range, while checking other findings |
| Report for B used when deploying A | Subject mismatch; A does not pass using B's results |
| B passes gate while production still runs A | Deployment remediation incomplete within committed scope |
| Database gains a new advisory after B is deployed | Re-evaluate inventory B; prior result is not permanent certification |

Upgrading a transitive dependency may require updating parent dependencies, constraints/resolutions, or packaging. Choices must be tested for compatibility and application behavior; never assume a version override is always safe or sufficient.

Issue fixed status must tie to committed branches/releases/deployments. If A remains in a supported environment, record remaining instances and handling decisions rather than closing the entire issue solely because main uses B.

## 10. Triage, prioritization, and exception management

### 10.1. Separating conclusion types

| Conclusion | Meaning | Required evidence |
| --- | --- | --- |
| False match | Component/advisory linked with wrong identity or version condition | Identification data, range source, packaging details, and match-correction rationale |
| Affected | Basis that advisory applies within evaluated scope | Subject/component, conditions, and advisory/assessment data |
| Not affected | Basis of no impact within exact evaluated scope/conditions | Technical rationale, authoritative source, relevant config/code paths, and review triggers |
| Unknown/under investigation | Insufficient basis to conclude | Missing evidence, owner, and investigation deadline |
| Accepted risk | Authorized party accepts conditional risk | Scope, residual impact, compensating controls, expiry, and approval decision |
| Fixed/mitigated | Component/condition changed with scoped evidence | Verified artifact, tests, deployment, or mitigating conditions |

Accepted risk never turns a finding into a false positive. Absence of a call path found by a reachability tool does not prove unreachability at runtime; evaluate reflection, dynamic loading, configuration, or relevant analysis limits when present in the design.

If risk is reduced by disabling a feature or limiting exposure, the component may remain present. Inventory must preserve that fact; assessments and mitigations explain why policy permits operation under current conditions.

### 10.2. Ownership, deadlines, and risk age

Each finding requires a product/component owner, artifact/release links, first-seen, latest observation, triage state, deadline, and remediation task. Separate detection time, confirmation time, and deployment time so waits between steps are not hidden.

An internal policy might set:

| Tier within policy scope | Max triage | Approved remediation or mitigation |
| --- | --- | --- |
| Critical | 24 hours | 72 hours |
| High | 2 days | 14 days |
| Medium | 5 days | 30 days |
| Low | Scheduled per approval, max 30 days | 90 days |

These are illustrative thresholds measured in calendar time from the qualified first-seen anchor defined and persisted by policy. They are not universal recommendations for acceptable risk. Exposure risk, credible exploitation intel, or business impact may require faster priority.

If no patch is available yet, owners must still evaluate mitigations, component replacement, or authorized risk acceptance; do not pause the clock automatically. When severity, conditions, or scope change, policy must define deadline recalculation and keep history. Rescans, alias changes, or ticket recreation must never reset first-seen to today.

### 10.3. Exceptions and suppressions

An exception record should include:

- Specific finding/advisory/alias and component identifier.
- Explicitly described product, artifact/release, or target set; applicable environment/config where relevant.
- Justification, technical basis, residual impact, and verifiable compensating controls.
- Owner, approver, expiration date, and re-evaluation triggers.
- Remediation link and re-blocking conditions.

A suppression inside a scanner file is only an implementation mechanism for a decision, never an approval authority on its own. Control who can edit that file and how it reconciles against the active decision registry. Never use overly broad patterns to hide all findings across an ecosystem or all transitive dependencies.

Expired exceptions must be re-evaluated. If mitigation conditions no longer hold or artifact/scope changes, do not auto-inherit approval. Reports and dashboards must still display exempted findings with rationale; never delete them to deflate finding counts.

## 11. Remediation and fix verification

### 11.1. Evidenced remediation flow

```text
Finding and owner identified
  → choose appropriate upgrade/replacement/mitigation
  → update parent dependency, constraint/resolution, or packaging
  → build new artifact and reconcile actual inventory
  → scan exact artifact with qualified dataset
  → test compatibility and affected security/business flows
  → deploy per process, verify digest/runtime inventory
  → close addressed scope, track remaining instances
```

Removing a dependency from a manifest is insufficient if another dependency still pulls it in or it remains inside the archive/image. Likewise, a scanner stopping reporting an advisory may stem from suppressions, matching errors, or upstream dataset edits; verify the cause before concluding fixed.

Closure evidence must fit the fix method. For version bumps, check actual version/variant and advisory range. For library swaps, verify the old component is absent from scope. For mitigations, verify control conditions and re-evaluation triggers while keeping accurate state instead of pretending the component vanished.

### 11.2. Compatibility and rollback

Upgrading dependencies can alter APIs, data formats, configuration defaults, or security behaviors. Testing must focus on actual usage and relevant invariants, not just whether the app boots.

If B fixed an issue yet rolls back to A, A's risk re-enters deployment scope. Rollback gates/procedures must check current policy and risk decisions for A; never assume an older release is always permitted.

When multiple supported branches or environments exist, record how each is handled. An artifact may be fixed while not yet deployed, or one scope may run under an exception. Never collapse those statuses into "fixed system-wide."

### 11.3. Changing tools and data sources

Maintain known fixtures to test new engines/rulesets/schemas: direct/transitive dependencies, unknown versions, cross-ecosystem same-name packages, advisory aliases, excluded scopes, partial reports, and assessed findings.

Compare match/coverage/decision shifts, not just finding counts. Fewer findings after upgrading a scanner may mean fewer false positives or lost coverage; require evidence to distinguish them. More findings may reflect fresh data, range updates, or better detection rather than a tool bug.

## 12. Logging, metrics, and re-evaluating running products

Audits should link subject digest, platform, run ID, engine/config/ruleset, dataset snapshot, policy revision, technical status, coverage, findings/assessments, and decisions. Capture enough to explain why an artifact passed at that time, even if data changes later.

Never upload source code, repo tokens, URLs with credentials, or full process environments solely for scanning convenience. When using external scanning services, specify which data is sent, identities/access rights, and protection policies. Inventory/vulnerability reports also require classification and access control as they reveal detailed product internals.

Useful metrics include complete/incomplete/error scans, coverage gaps, stale data, triage/remediation duration, findings by status, and expiring exceptions. Do not report only "new findings count" since scan failures can zero out that number. Avoid unbounded-cardinality tokens, full URLs, or IDs as labels on aggregate metrics.

When a new actionable advisory arrives, query component/alias across active artifacts/releases/platforms and deployments. Retain both candidates and unknowns needing investigation. The example's 4-hour initial list target is a traceability goal, not a commitment to remediate every risk in 4 hours.

Datasets, advisories, and deployment states change independently. Know which artifacts still run even when source branches are fixed, which unsupported artifacts still exist, and who owns handling them. Index restores must recover these links, not just report files.

## 13. Acceptance testing matrix

Use synthetic packages/advisories, test artifacts, and controlled timestamps. Never rely on the current finding count of a real project as an oracle for gate logic, since advisory datasets shift.

| Test ID | Test condition | Expected outcome | Traceability |
| --- | --- | --- | --- |
| T-DSC-01 | Artifact with direct, transitive, manually packaged items, and differing build/runtime scopes | Identifies/reports gaps accurately; does not drop transitives or CI-executed code merely because not shipped | DSC-01, 02 |
| T-DSC-02 | Report valid for A; alter one byte/platform/profile to produce B or reuse stale workspace output | Mismatched subject/scope blocked; does not infer from filename/tag or shared commit | DSC-03 |
| T-DSC-03 | Tampered report, unapproved source/engine, schema missing fields, or unsupported version | Report rejected for decisions; error classified and audited | DSC-04, 18 |
| T-DSC-04 | Scanner timeout/crash, missing output, partial scan, or empty finding list with error status | Never returns clean/PASS; separates technical error from findings and does not fall back to prior report | DSC-05, 08 |
| T-DSC-05 | Snapshot at exactly 24h, past 24h by one test unit; future within/beyond 300s; untrusted timestamp | Enforces policy age/skew boundaries; rejects unverified data even if calculation looks close | DSC-06 |
| T-DSC-06 | Same-name package across ecosystems/namespaces, differing version/range rules, unknown version | Evidenced match/unknown; never guesses versions or compares strings arbitrarily to reduce findings | DSC-07 |
| T-DSC-07 | Advisory with multiple aliases; rescan same issue yielding new output ID | Does not double-count or blindly close/reopen tickets; preserves history, first-seen, and observation links | DSC-07, 11 |
| T-DSC-08 | High/Critical affected or unknown, unknown severity, and Medium/Low per example policy | Decision follows table: block/review/tracking; never auto-downgrades unknown to Low | DSC-08, 09 |
| T-DSC-09 | Incomplete reachability analysis; another run has scoped not-affected evidence | Unclear items stay unknown; only verified evidence applies not affected | DSC-09 |
| T-DSC-10 | Expired exception/VEX, wrong subject/config, or used to mask scan error | No out-of-scope exemption; finding exceptions do not override global technical gates | DSC-08, 10 |
| T-DSC-11 | Manifest edited while lock/artifact keeps affected version; exclusion hides finding from report | Not closed fixed merely from manifest diff or finding disappearing via suppression | DSC-02, 12, 14 |
| T-DSC-12 | Artifact B verified fixed while production/supported branch still runs A | Records scoped closure; remaining A retains owner/decision without reporting system-wide fix | DSC-11, 12, 15 |
| T-DSC-13 | Project attempts running script/plugin; oversized report input or external ref requests URL fetch | Worker leaks no credentials/unauthorized releases; resource and network/parse limits hold | DSC-13 |
| T-DSC-14 | Low-privilege edit to exclusions/gate; wildcard suppression across whole component group | Change fails to auto-apply; audit identifies origin/actor/revision and required approval scope | DSC-10, 14 |
| T-DSC-15 | New advisory matches multiple releases/platforms/deployments, some unknown versions; later inventory restore | Generates initial list within 4h per contract, including gaps and owners; restore recovers links | DSC-15, 16 |
| T-DSC-16 | Promote/rollback of previously passed artifact when database is stale or assessment/exception expired | Evaluated against current policy/assessment; prior pass is not a perpetual permit | DSC-06, 10, 16 |
| T-DSC-17 | Enable debug/upload and trigger scan errors, coverage gaps, approved exceptions | No excess source/secret leakage; dashboards/audits never collapse statuses into clean | DSC-17 |
| T-DSC-18 | Matching subject, sufficient scope, complete scan, fresh dataset, no blockers; repeat on new engine/adapter | Positive test passes with evidenced decision; regression detects engine/config/result semantics shifts | DSC-04, 08, 18 |

### 13.1. Given–When–Then acceptance criteria

**AC-01 — Valid scan and exact artifact.** Given immutable artifact A, sufficient inventory scope, report from approved source/engine, and qualified dataset. When evaluated under policy with zero blocking findings. Then A passes with audit tied to run/subject/policy. When A is replaced by B differing in bytes or uncovered platform. Then A's decision cannot be reused for B.

**AC-02 — No output does not mean no findings.** Given scanner error/timeout or report with incomplete/error technical status. When the pipeline aggregates. Then status reflects incomplete evaluation and the gate blocks per policy; empty finding lists or old reports cannot mark clean. Advisory exceptions do not alter this technical outcome.

**AC-03 — Transitive findings and unknowns.** Given graph `demo-orders → demo-client → demo-parser@2.3.0` with synthetic High advisory. When scanner/adapter creates a candidate without verified not-affected assessment or valid exception. Then the finding still blocks per policy even though not directly declared; lacking reachability analysis does not erase it.

**AC-04 — Scoped and active exceptions.** Given a finding approved by the risk owner within a time-bound scope. When the gate verifies matching subject/conditions and all technical checks pass. Then outcome records allow-by-exception while retaining finding/owner/deadline. When exception expires, subject/conditions mismatch, or report errors. Then old approval is not applied.

**AC-05 — Remediation verified through deployment.** Given source updated the dependency and built B. When resolution/artifact/rescan confirm the fix in scope and compatibility tests pass. Then mark B verified. Only once committed deployments/supported branches are handled or separately decided may corresponding scope close; running A is not hidden by B's results.

**AC-06 — Risk age and re-evaluation.** Given a finding with first-seen/deadline and inventory-linked supported releases. When rescanned, alias-changed, scanner-swapped, or hit by a new advisory. Then preserve history and recalculate status per explicit policy without zeroing finding age; affected deployments and uncertainties remain queryable.

### 13.2. Test evidence

Store inventory/artifact fixtures, measured digests, scan configs/profiles, engine/ruleset, sourced dataset snapshots, raw and normalized reports, test assessments/exceptions, policy revisions, expected vs. actual statuses, and gate/deployment effects.

For false matches or aliases, retain identification basis explaining why issues merged/corrected. For remediation, preserve graphs and artifact/deployment contents rather than scanner screenshots alone. For CI failures, inspect missing outputs, stale caches, and log/upload channels.

Unit tests of policy logic do not replace adapter/engine integration tests. Valid JSON reports do not prove accurate matching; successful source scans do not prove deployed artifacts were scanned in scope.

## 14. Traceability across the development lifecycle

```text
Objective: control dependency risk with qualified evidence
  → DSR-xx: omissions, wrong match/subject, stale data, error-as-clean, invalid exceptions
  → DSC-xx: scope + pass criteria + owner + failure behavior
  → Inventory/resolution/artifact + bounded worker scan + adapter + policy/triage registry
  → T-DSC-xx and AC-xx
  → Remediation, deployment inventory, advisory response, and recovery
```

| Objective | Requirements | Typical verification |
| --- | --- | --- |
| Sufficient scope and exact artifact | DSC-01, 02, 03 | T-DSC-01, 02, 11; AC-01, 03 |
| Valid source evidence and technical status | DSC-04, 05, 06 | T-DSC-03, 04, 05; AC-02 |
| Grounded matching/assessments/exceptions | DSC-07, 08, 09, 10 | T-DSC-06, 07, 08, 09, 10; AC-03, 04 |
| Scoped tracking and remediation | DSC-11, 12 | T-DSC-07, 11, 12; AC-05, 06 |
| Tools/configs do not open attack paths | DSC-13, 14, 18 | T-DSC-13, 14, 18 |
| Observability and re-evaluation of running products | DSC-15, 16, 17 | T-DSC-15, 16, 17; AC-06 |

Changing advisory sources, matchers, report schemas, severity rules, scopes/exclusions, packaging, or exception registries can alter decisions. Assign owners and regressions rather than just ticking "scanner ran."

## 15. Common pitfalls and applied exercise

| Practice | Why insufficient | How to improve |
| --- | --- | --- |
| "Pipeline has a scanner so requirement is met." | Unclear scope, subject, data, and error semantics | Evidence contracts, gates, and verifiable tests |
| "Exit zero or empty report means clean." | May miss scope, use stale data, or have broken adapters | Technical status, coverage, and dataset checks independent of finding list |
| "Not directly declared so irrelevant." | Components may enter transitively or via manual packaging | Build graphs and reconcile artifacts |
| "Same library name means advisory applies." | May differ in ecosystem/namespace/variant | Match on full identity and accurate version basis |
| "Reachability found nothing so not affected." | Analysis has limits and may lack data | Preserve unknown; supply scoped assessments |
| "Suppression equals accepted risk." | Config files carry no inherent approval authority | Decision registry, owner, expiry, and change audits |
| "Bumped version in source means fixed." | Lock/artifact/deployment may remain unchanged | Verify resolution, contents, and deployment scope |
| "Just downloaded database so data is fresh." | Download bundle may hold stale snapshots or unverified origin | Track origin/snapshot and verify freshness per contract |
| "Rescan resets the deadline." | Hides pre-existing risk age | Stable tracking keys, first-seen, and observation history |
| "Rollback build passed gate once so always allowed." | Advisories, policies, and exceptions may have shifted | Re-evaluate decisions against current state |

A team scans only direct manifests. When the scanner times out, a shell script proceeds to deploy because an empty report was generated. A developer-added wildcard suppression drops dashboard findings to zero. Main bumped the dependency while production still runs an old image. The advisory database was copied from cache while the pipeline logs only today's file download timestamp.

Perform the following:

1. Identify at least six violated risks and invariants.
2. Define scope, subject, platform, and inventory/report sources for the project.
3. Write six requirements with IDs, owners, pass conditions, failure behaviors, and evidence.
4. Design a decision table distinguishing scan errors, coverage gaps, High unknown, not affected, and valid exceptions.
5. Specify tests catching transitive dependencies, stale reports, stale snapshots, and out-of-scope suppressions.
6. Design finding-age tracking and fix verification across committed deployments.
7. Outline re-evaluation workflows for new advisories or scanner/ruleset updates.

Before accepting the specification, check:

- Are target and scan scope clear, covering transitive/build/runtime/OS responsibilities?
- Do reports match exact artifact/platform/profile and approved sources/engines?
- Are technical status, coverage, and finding lists cleanly separated?
- Do timestamps/snapshots/rulesets qualify with trusted evidence?
- Are matches, aliases, unknown versions, and incomplete reachability handled properly?
- Do gates have versioned policies and positive/negative tests?
- Do exceptions/suppressions enforce authority, scope, expiration, and re-evaluation triggers?
- Does remediation maintain owners, deadlines, history, and artifact/deployment evidence?
- Are scan workers, logs/uploads, and configs protected from untrusted inputs/excessive privileges?
- Do new advisories, rollbacks, and restores preserve links and handling accountability?

Dependency scanning supports secure development when its results qualify for specific decisions and connect to remediation actions, rather than existing merely as a step in a pipeline.
