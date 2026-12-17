# Tracking Dependency Vulnerabilities

## Learning Objectives

After this lesson, learners can:

1. Explain why **dependency security vulnerabilities** create risk even when application code written by the team contains no known flaws; distinguish direct, transitive, build-time, and runtime dependencies.
2. Establish an inventory of actual components and versions by combining dependency graphs, lockfiles, SBOMs, container images, and deployed workloads to identify affected products.
3. Monitor vulnerability advisories from trustworthy sources; understand **CVE, advisories, CVSS, EPSS, KEV**, affected versions, and limitations of automated scanners.
4. Prioritize remediation by **exposure, exploitability, reachability to vulnerable code, impact, and existing controls**, rather than relying solely on CVSS scores.
5. Design a workflow for detection → verification → remediation → testing → post-deploy confirmation; handle unavailable patches, time-bound exceptions, and monitoring pipeline failures.
6. Integrate dependency monitoring into secure architecture design: least privilege, secure defaults, defense in depth, trust-boundary controls, and attack-surface reduction.

## 1. The Problem: You Can Be Exploited Without Writing Buggy Code

A login service uses a token-parsing library, an HTTP framework, a logging library, and packages pulled transitively by those libraries. The engineering team carefully audits its own authorization logic yet never tracks the exact library versions inside production containers. When a new advisory discloses a flaw in a transitive package, the application is still impacted even though not a single line of application code changed.

**Dependencies** are source components, libraries, frameworks, plugins, runtimes, build tools, base images, or services used by a system to run or build a product. In this lesson, "tracking vulnerabilities" means **continuously knowing which components exist, which known vulnerabilities apply, how your system may be impacted, and where remediation stands**.

Tracking is not a single pre-release scan. Advisories emerge after software ships, dependencies can shift across rebuilds, fixes can be backported outside predictable version numbers, and systems can keep running old images long after repositories bumped versions.

Within the `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES` module, this falls under **Dependency trust**: every external component expands trust assumptions. Designing securely requires knowing what is trusted, which data/privileges it touches, which controls compensate for risk, and how to respond when vulnerabilities emerge.

### 1.1. Four Questions Engineering Teams Must Answer

- **What:** Which exact component, version, and origin entered the product?
- **Where:** Which repository, build artifact, container image, or live workload holds it; which environment and owner?
- **So what:** Does the vulnerability apply to how the system invokes or configures the component; what exploit path and impact exist?
- **Now what:** Who is accountable, what action is required, by when, how is it verified, and when does the ticket close?

Missing any one of these turns alerts into stale ticket queues without reducing real risk.

### 1.2. Dependency Types to Distinguish

| Type | Example | How Risk Typically Appears |
| --- | --- | --- |
| **Direct** | App declares an HTTP library | Vulnerable API called directly |
| **Transitive** | HTTP library pulls a parser or compression package | Flawed package sits deep in graph, hidden from manifest |
| **Runtime** | Libraries packaged into app/container, OS libraries | Exploitable while service handles requests |
| **Build-time / CI** | Compiler plugins, task runners, code generators | Executes code with source read or pipeline secret access |
| **Test / development** | Test frameworks, test helpers, local CLIs | Differs from production exposure, yet risky inside privileged CI |
| **Container / OS** | Base images, OS packages, image runtimes | Present even though absent from app dependency manifests |
| **Vendored / copied code** | Library source copied into repo or prebuilt binaries | Manifest-based scanners may miss them completely |
| **Third-party service / SDK** | Telemetry SDKs, payment libraries, identity plugins | Holds data access and crosses trust boundaries |

Build-only libraries are not risk-free: in CI they can run with artifact-upload, release-signing, or credential-access permissions. Conversely, never assume a package sitting in a build cache automatically ships inside production artifacts.

## 2. Dependency Inventory: Know What You Are Running

### 2.1. Do Not Rely on Manifests Alone

Dependency manifests express **intent**, whereas lockfiles, build artifacts, and deployed components reflect **what is actually used**. A manifest may allow `library >=2.1 <3.0` while the lockfile pins `2.4.0`; last week's build may still carry `2.3.8`, and production containers may run an entirely different digest.

An effective inventory reconciles:

1. **Repositories and lockfiles:** direct/transitive dependencies, constraints, source repositories, and package-manager lockfiles.
2. **Build artifacts:** packages actually bundled into binaries, archives, bundles, and images—varying by target architecture and feature flags.
3. **Image / OS inventories:** distribution packages and distro patch versions; image digests and base images used.
4. **Deployment inventories:** which artifact digests actually run in production/staging, which clusters/regions, and workload owners.
5. **Auxiliary components:** plugins, sidecars, scheduled jobs, maintenance tools, and assets outside primary build pipelines.

Use **immutable identifiers** for artifacts, such as container image digests, to prevent false conclusions from repointed tags. Across multiple builds of the same commit, what is actually deployed defines immediate incident scope.

### 2.2. SBOMs and Dependency Graphs

A **Software Bill of Materials (SBOM)** catalogs software components of an artifact or product. A useful SBOM records package identifiers, versions, origins, dependency relationships, and links to the corresponding artifact. Common formats include **CycloneDX** and **SPDX**; depth varies by tooling and process.

- **Package URL (purl)** standardizes package identifiers by ecosystem, e.g., `pkg:maven/com.example/auth-core@2.4.0` (illustrative).
- **CPE** helps match advisories for software products/OSes, though CPE-to-package mappings can be imprecise.
- **Hashes/digests** of artifacts identify exact builds; `purl` or version strings alone do not prove integrity.
- **Dependency graphs** reveal what pulled a component in and the ripple effects of upgrading.

An SBOM can be **well-formed yet wrong** if generated from manifests while missing bundled libraries, or generated at a different point than the released artifact. Govern how SBOMs are generated, when, coverage scope, and binding to release digests.

### 2.3. Minimum Inventory Table Example

| Component | Version / Identifier | Relationship | Artifact and Environment | Owner |
| --- | --- | --- | --- | --- |
| `auth-core` | `2.4.0` | Direct | `identity-api@sha256:...`, production | Identity |
| `token-parser` | `1.8.2` | Transitive via `auth-core` | Same image | Identity |
| `libssl` (distro-packaged) | Specific distro package release | OS / container | Runtime image, production | Platform |
| `schema-generator` | `5.1.0` | Build-time | Release CI pipeline | Developer Platform |

Names and versions are **hypothetical**, implying no real vulnerabilities. In real deployments, bind each row to concrete evidence and digests; never merge multiple artifacts or environments under a single `affected=true` flag.

### 2.4. Inventory Coverage Is a Metric to Maintain

"100% of repositories have a scanner" does not prove 100% of production dependencies are visible. Track separately:

- Percentage of production artifacts with SBOMs bound to exact digests.
- Percentage of packaged items with sufficient origin/version info to match advisories.
- Percentage of live workloads and images mapped to owners and releases.
- Percentage of unknown-origin, manually vendored, or unversioned dependencies.
- Number of artifacts/build paths operating outside standard pipelines.

Where inventory is missing, mark **unknown coverage** explicitly and prioritize filling gaps. Never turn "no vulnerabilities scanned" into "no vulnerabilities exist."

## 3. Sourcing Vulnerability Intelligence Appropriately

No single feed covers every ecosystem, nor do all records update simultaneously.

| Source / Concept | Utility | Limitations to Understand |
| --- | --- | --- |
| **CVE** | Standard reference identifier for a disclosed vulnerability | A CVE ID does not prove your version is affected |
| **Maintainer/vendor security advisory** | Describes impact preconditions, affected versions, fixes, mitigations | Info may be revised, amended, or retracted |
| **GHSA / OSV** | Useful advisory databases across ecosystems with structured affected ranges | Coverage varies by ecosystem; requires exact package/ecosystem matching |
| **NVD and CVSS data** | Lookup, descriptions, and technical severity scoring | Data can lag or miss details; never replaces official advisories |
| **CISA KEV Catalog** | Catalog of vulnerabilities with recorded real-world exploitation per criteria | Absence from KEV does not mean unexploited |
| **EPSS** | Statistical probability estimate of exploitation over a time window | Model probabilities are not system-specific verdicts |
| **CERT/CSIRT and internal intel** | Sector-, region-, and threat-specific alerts | Verify origin, currency, and scope before acting |

These sources evolve over time. Monitoring systems should store **fetch timestamps, sources, record IDs/versions, and change history** to explain why an alert opened or shifted severity.

### 3.1. Distinguishing IDs, Severity, and Exploitation Evidence

- **CVE:** vulnerability identifier.
- **CVSS:** technical severity rating under defined metrics and assumptions; base scores typically omit direct exposure, asset value, or local compensating controls.
- **EPSS:** statistical likelihood of exploitation; does not describe impact if exploited.
- **KEV:** strong signal that real-world exploitation evidence exists per publishing criteria.
- **Local reachability and exploitability:** assessing whether vulnerable code sits on reachable paths under active configurations and environments.

A high-CVSS flaw in a library completely excluded from runtime may not be a production emergency. Conversely, a medium-CVSS authentication flaw on a public endpoint can be urgent in context.

### 3.2. Handling Overlapping Advisories

One CVE may appear across multiple advisories; one advisory may span multiple packages or fixes. Systems should record:

```text
finding = {
  vulnerability_id: "CVE-EXAMPLE-2026-0001",   # Illustrative ID, not a real CVE
  advisory_sources: ["vendor-advisory", "OSV"],
  package_identity: "pkg:maven/com.example/token-parser@1.8.2",
  artifact_digest: "sha256:EXAMPLE_DIGEST",
  deployment: "identity-api/prod",
  detected_at: "2026-12-03T03:00:00Z",
  status: "needs_triage"
}
```

Deduplicate by **vulnerability + component/version + artifact + deployment scope** as needed. Never collapse all findings sharing a CVE into one closed ticket while another vulnerable build remains deployed.

Records with distinct IDs can refer to the same underlying bug; normalization must retain source links so affected-range and fix details are not lost.

## 4. Continuous Monitoring Workflow from Detection to Confirmation

```mermaid
flowchart LR
    A["Manifest / lockfile / SBOM / deployed images"] --> B["Normalize component identity"]
    C["Advisory / CVE / vendor / KEV / EPSS"] --> D["Sync feeds and correlate"]
    B --> D
    D --> E["Findings by artifact + environment"]
    E --> F["Triage: exposure, reachability, impact, controls"]
    F --> G{"Action?"}
    G -->|"Patch / upgrade"| H["Build + test + deploy"]
    G -->|"Temporary mitigation"| I["Mitigation + deadline"]
    G -->|"Evidenced not affected"| J["Record rationale / VEX"]
    H --> K["Re-scan artifact + verify runtime"]
    I --> K
    J --> L["Monitor advisory updates"]
    K --> L
    L -. "New advisory or release" .-> D
```

Feedback loops are vital: yesterday's scan may show zero issues while today's advisory turns last month's production release into an urgent fix.

### 4.1. When Scans Should Trigger

1. **On pull requests:** catch new risks before merging into main branches.
2. **On artifact build:** scan resolved dependencies, bundled libraries, base images, and OS packages; emit digest-bound SBOMs.
3. **Prior to release:** enforce evidenced policy gates; avoid releasing uninventoried artifacts.
4. **Post-deployment:** reconcile running artifacts with scan results, including older images and rarely updated workloads.
5. **On advisory updates:** re-evaluate **all still-deployed artifacts**, not just recently committed repositories.
6. **On a recurring schedule:** detect advisory shifts, environment drift, and non-standard build components.
7. **On active exploitation news:** run fast queries to identify affected assets/owners and invoke incident runbooks.

Scanning too often without finding management overwhelms responders. Every alert needs an owner, priority, evidence, and expected action.

### 4.2. Data Model for an Actionable Finding

| Field | Meaning |
| --- | --- |
| `finding_id` | Stable ID tracking the same risk across scans |
| `vulnerability_id` and source | CVE/GHSA/advisory reference and update timestamp |
| `package_identity` and version | Ecosystem, package, exact version, or distro release |
| `dependency_path` | Which parent pulled the transitive dependency in |
| `artifact_digest`, `environment`, `deployment` | Pinpoints where the software actually runs |
| `affected_range`, `fixed_version` | Affected conditions and fix info from sourced advisories |
| `exposure`, `reachability` | Real call-path impact and reachability to flawed code |
| `severity_context` | CVSS, EPSS/KEV if present, asset value, privileges, compensating controls |
| `owner`, `due_at`, `status` | Assignee, policy-driven deadline, progress state |
| `evidence` | Scans, advisories, tests, PRs, fix digests, exception approvals |

Never embed secrets or sensitive data in scan logs, tickets, or dashboards. Control read access to dependency graphs and vulnerability lists too: they expose system topology and attack surface.

## 5. Matching Versions and Affected Conditions Accurately

### 5.1. "Package Name Matches" Does Not Confirm Affected Status

To confirm a finding applies, check simultaneously:

- **Exact ecosystem and package:** similar names across Maven, npm, PyPI, or distro packages may be unrelated software.
- **Exact version:** lockfile and actual artifact; apply ecosystem/distro version comparison rules rather than naive string matching.
- **Exact affected range:** flaws often affect only specific version branches.
- **Exact packaging form:** distributors may backport patches even when upstream version numbers look old.
- **Configuration and feature conditions:** vulnerabilities may trigger only under certain parser modes, features, modules, or endpoints.
- **Usage layer:** build tools, test-only tools, runtime packages, and OS libraries have distinct exploit paths and impacts.

For example, a scanner flags upstream version `2.4.0`, yet the image carries a distro-patched suffix. Never close the finding just assuming "the distro fixed it"; inspect the **specific distro's security advisory/patch metadata** and verify the artifact.

### 5.2. Flaws in Transitive Dependencies

```text
identity-api
  └─ auth-core 2.4.0      (direct dependency)
       └─ token-parser 1.8.2  (transitive dependency)
            └─ byte-decoder 0.9.1
```

Suppose an advisory says `token-parser 1.8.2` is affected and `1.8.4` fixes it. You cannot just edit direct manifests because `token-parser` isn't listed there. Instead:

1. Find the **dependency path(s)** pulling `token-parser` in.
2. Check whether a newer `auth-core` pulls the fixed version.
3. If using direct overrides/resolutions, verify compatibility, lock versions, bound override scope, and watch for conflicts.
4. Rebuild the artifact, reconcile lockfile/SBOM, and test authentication workflows.
5. Verify **production runs the new digest**, not merely that a PR merged.

Never treat these illustrative versions as real vulnerability claims; always consult real advisories at operational time.

### 5.3. False Positives, False Negatives, and VEX

**False positives** arise when tools mismatch CPEs, confuse distro packages with upstream, misparse ranges, or miss backports. **False negatives** happen when inventories miss libraries, advisories lag, or scanners lack ecosystem support.

**VEX (Vulnerability Exploitability eXchange)** communicates a product's exploitability status—such as `affected`, `not_affected`, `fixed`, or `under_investigation` per format. A `not_affected` statement requires evidence: flawed code is absent from the artifact, unreachable under proven operational settings, or patched differently.

VEX is **not a permanent waiver**. Re-evaluate whenever configs, feature flags, components, or advisories change. When uncertain, keep status under investigation rather than quietly dismissing findings.

## 6. Risk-Based Triage

### 6.1. Five Criterion Groups

1. **Exposure:** Internet-facing endpoint, internal service, build-only, untrusted inputs?
2. **Exploit maturity and real-world signals:** public exploit code, observed exploitation, KEV presence, or relevant threat indicators?
3. **Reachability and config:** is flawed code present in the artifact, invoked on current flows, with preconditions met? How reliable is reachability evidence?
4. **Impact:** data theft, privilege escalation, tampering, DoS; process privileges and asset value?
5. **Existing controls:** network isolation, sandboxing, validation, rate limiting, least privilege, monitoring, secret hygiene, and patch velocity?

Reachability analysis has limits: seeing no call in traces or static call graphs **does not prove** code cannot execute. Reflection, dynamic loading, plugins, rare branches, or attacker-crafted inputs can bypass static analysis.

### 6.2. Illustrative Prioritization Matrix

| Scenario | Signals | Reference Priority | Action Direction |
| --- | --- | --- | --- |
| Parser RCE on public endpoint accepting untrusted data with active exploitation | High exposure, critical impact | **Urgent** | Trigger response, cut exposure, patch/upgrade, verify production |
| Auth flaw library in internal API holding sensitive data | Reachable call path, high privileges | **High** | Scope impact, deploy prioritized fix, review access boundaries |
| Build-time package with command injection on external PR inputs | CI runs with privileges/secrets | **High** even outside runtime | Lock down CI privileges, isolate builds, update |
| High-CVSS component absent from production artifacts | No production exposure path | **Investigate / verify** | Fix inventory and save evidence; check other environments |
| DoS-flawed library only on undeployed test route | No observed production reachability | **Monitor with evidence** | Confirm build/deploy exclusion; patch within normal cadence |
| Distro-backported package with verified distro advisory | Scanner misflags upstream version | **Evidenced not affected** | Store evidence; recheck if source or image changes |

Levels above teach decision-making and are **not organizational SLAs or policies**. Signs of active compromise require incident response immediately, even before scanners emit CVE alerts.

### 6.3. From Scores to Decisions

Avoid simplistic formulas like `priority = CVSS * exposure` treated as truth. Build an **explainable decision matrix**:

```text
Prioritize(finding):
    if confirmed_exploitation_in_our_environment:
        return INCIDENT_RESPONSE
    if known_exploited_or_credible_active_exploit and
       exposed_and_affected:
        return URGENT_REMEDIATION
    if critical_business_asset and reachable_high_impact_path:
        return HIGH_PRIORITY
    if evidence_proves_not_affected:
        return DOCUMENT_AND_RECHECK
    if inventory_or_impact_uncertain:
        return INVESTIGATE_WITH_DEADLINE
    return SCHEDULED_REMEDIATION
```

Variables like `credible_active_exploit`, `affected`, and `exposed` must have source-backed, verifiable definitions. When evidence conflicts, record uncertainties, decision-makers, and verification deadlines—never downgrade priority just to pass CI gates.

## 7. Remediation: Fix in the Right Place, Verify the Right Artifact

### 7.1. Order of Remediation Options

- **Upgrade to a fixed version** per official advisories and test compatibility.
- **Upgrade parent dependencies** to drop vulnerable transitive versions.
- **Apply verified patches/backports** from distros/vendors with matching artifact evidence.
- **Remove unnecessary dependencies or features** to shrink attack surface.
- **Temporary mitigations:** block vulnerable entry points, restrict features or input formats, drop process privileges, segment networks, apply WAF/rate limits as suited to the bug class.
- **Replace the library/design** if unmaintained or lacking trustworthy patch paths.

Mitigations only reduce risk within tested bounds—they do not turn vulnerabilities into "fixed." For complex input-driven RCEs, WAFs rarely suffice as complete elimination; verify preconditions and layered controls.

### 7.2. Never Patch by Compromising Source Authenticity

Patches downloaded from unverified URLs can be worse than the existing vulnerability. Use trusted release sources, properly configured repositories, checksum/signature/provenance checks where supported, and least-privilege registry mirrors and tokens.

Never patch packages manually inside live running containers and call it fixed. That breaks reproducibility and desynchronizes the artifact from SBOMs and lockfiles. Update declared sources and lockfiles, rebuild, sign/verify artifacts per policy, and deploy the new digest.

### 7.3. Post-Patch Testing

For authentication services, upgrading libraries can subtly alter token parsing, expiration checks, or signature handling. Test:

1. **Positive:** legitimate requests succeed properly.
2. **Negative:** bad-signature, wrong-audience/issuer, expired, disallowed-algorithm, and boundary-case tokens are rejected per policy.
3. **Regression:** business flows, latency, retries, producer/consumer compatibility, and error recovery.
4. **Security regression:** simulated exploit inputs or advisory test cases no longer trigger vulnerable behavior.
5. **Artifact verification:** new image SBOMs and scans confirm the component updated or backported cleanly.
6. **Deployment verification:** live running versions/digests match the tested artifact; no stale pods or background jobs still run old versions.

Merging a dependency-bump PR **does not mean production is safe**. Monitor rollouts, canaries, instance restarts, and infrequently executed jobs.

## 8. Integrating Monitoring into CI/CD and Operations

### 8.1. Practical, Verifiable Gate Policies

A policy may require:

- PRs adding new dependencies satisfy origin, license/policy checks, and risk-tiered scans.
- Release builds produce or attach SBOMs bound to exact artifact digests.
- **Newly introduced** urgent/high findings must be remediated or hold approved exceptions.
- Already-released builds are continuously re-evaluated when advisories update.
- Scanner errors or missing data evaluate to **unable to assess**, never auto-passing.

You need not block every PR over pre-existing debt on untouched branches, yet baseline/exception rules must be transparent, measurable, and owned. Changes increasing exposure of existing dependencies require re-evaluation even when package versions stay static.

### 8.2. Logical Pipeline Example

```yaml
# Vendor-neutral illustrative config, not syntax for a specific CI tool.
pipeline:
  stages:
    - resolve_locked_dependencies
    - build_artifact
    - generate_sbom_from_artifact
    - scan_dependencies_and_os_packages
    - correlate_with_deployed_inventory
    - risk_policy_check
    - security_regression_test
    - sign_and_publish_artifact
  rules:
    on_scan_unavailable: block_release_or_require_approved_exception
    on_unknown_inventory: investigate_before_release
    on_new_urgent_finding: block_until_remediated_or_authorized
  outputs:
    - artifact_digest
    - sbom_reference
    - signed_scan_result_reference
    - finding_ids_and_owners
```

This config expresses **control intent**. Exact implementation varies by CI, ecosystem, and risk; ensure SBOMs and scans examine the real artifact, pipelines avoid overprivileged tokens, and results cannot be tampered with to bypass gates.

### 8.3. Post-Deploy Production Monitoring

Maintain a clear path to answer: **"Which running images are affected by this newly disclosed CVE?"** This requires linking dependency inventories to deployment inventories and owners.

Conceptual query example:

```text
SELECT workload, environment, region, image_digest, owner
FROM deployed_artifacts
WHERE image_digest IN (
    SELECT artifact_digest
    FROM vulnerability_findings
    WHERE vulnerability_id = 'CVE-EXAMPLE-2026-0001'
      AND affected = TRUE
);
```

Table names, sample IDs, and syntax are purely explanatory; real systems may use graph DBs, scanner APIs, and platform inventories. What matters is returning **actual live workloads and accountable owners**, not just repository names.

## 9. Protecting Scanning Systems and Advisory Feeds

Scanners themselves are part of the supply chain and touch source code, manifests, SBOMs, registries, artifacts, and topology data. Threat-model the scanning pipeline too.

### 9.1. Trust Boundaries

```mermaid
flowchart LR
    SRC["Repo + lockfile"] --> CI["Restricted-privilege CI build"]
    CI --> ART["Artifact + digest-bound SBOM"]
    ART --> SCAN["Scanner / matching engine"]
    FEED["Advisory feeds"] --> SCAN
    SCAN --> F["Finding store"]
    DEP["Deployed inventory"] --> F
    F --> TRIAGE["Owner / Security triage"]
    TRIAGE --> ACTION["PR, mitigation, rollout"]
    ACTION -. "re-scan + verify" .-> SCAN
```

Risks arise not just from scanned packages, but from how scanners execute:

- If scanners run install scripts or untrusted PR code alongside CI secrets, attackers can steal credentials.
- If scans require registry auth, tokens need minimal read scope and must never print to logs.
- If advisory feeds are spoofed or scan outputs unauthenticated, teams may miss critical findings or apply bad patches.
- If any contributor can mark findings `not_affected`, policy gates can be bypassed.
- If an SBOM binds to the wrong artifact, a "clean" report may reflect an entirely different build.

### 9.2. Defensive Layers

1. **Isolate untrusted workloads:** scan/unpack artifacts in constrained environments without executing untrusted code needlessly.
2. **Authenticate feeds:** fetch advisories over trusted channels; log feed provenance and timestamps; check consistency.
3. **Least privilege:** read-only tokens, separated from build/release secrets; never grant publish or deploy rights to inventory-only jobs.
4. **Evidence integrity:** bind scan results to commits/artifact digests; audit status edits and exceptions.
5. **Pipeline observability:** alert on stale feeds, scan errors, coverage drops, missing SBOMs, unowned findings, or broken webhooks.
6. **Fail-safe missing data:** emit explicit `UNKNOWN` / `SCAN_FAILED` states rather than interpreting missing scans as `NO_VULNERABILITIES`.

## 10. End-to-End Example: New Advisory for a Token Library

### 10.1. Hypothetical Context

Service `identity-api` exposes a public API containing `auth-core 2.4.0`, which depends on `token-parser 1.8.2`. A hypothetical advisory announces `token-parser` versions `1.8.0` up to `<1.8.4` have a token verification flaw under a specific config mode, fixed in `1.8.4`.

Versions and scenario are **strictly illustrative**, not a real advisory.

### 10.2. Response Timeline

| Milestone | Evidence / Assessment | Action |
| --- | --- | --- |
| **T0: Advisory drops** | Source specifies affected range, config conditions, and fix | Sync feed, create finding, avoid guessing urgency blindly |
| **T1: Match inventory** | Production image SBOM lists `token-parser 1.8.2` via `auth-core` | Identify owner, deployment, region, instance count |
| **T2: Triage** | Public endpoint; token parser runs during auth; config likely matches flawed mode | Raise priority; check exploitation indicators and isolation options |
| **T3: Mitigate** | Input/mode limits or blocking risky flow possible per advisory | Reduce exposure with tests; never turn off authentication |
| **T4: Fix** | Parent upgraded to fixed version or controlled override applied | Open PR, update lockfile, review, and build |
| **T5: Verify** | Unit/security tests pass; new image SBOM shows fixed version | Canary, verify auth outcomes and safe rollback |
| **T6: Close** | All in-scope workloads run the new digest; zero old vulnerable images left | Attach evidence, close finding, keep monitoring advisory |

**Common mistake:** seeing the fixed parser in the lockfile and closing the ticket at T4. Staging may have updated while production still runs the old image—or an uninventoried cron job still runs the old version.

### 10.3. When Dependencies Cannot Yet Be Upgraded

If no patch exists or upgrades cause severe incompatibility, create a **time-bound mitigation** documenting:

- Exact affected call path or feature and why patching is temporarily blocked.
- Config changes disabling the hazardous feature per advisory, or bounded input filtering backed by tests.
- Compensating controls: least privilege, network limits, rate limits, anomaly monitoring—never treating one control as absolute.
- Owner, risk approver, expiration date, re-evaluation date, and emergency escalation triggers.
- Exit criteria to return to full remediation, test evidence, and monitoring plan.

Never apply `allow all`, disable token signature checks, or bypass auth just to stay running when patching breaks. Availability dilemmas must stay within **proven safe states**.

## 11. Finding States, Exceptions, and Closure Evidence

### 11.1. Proposed Lifecycle

```mermaid
stateDiagram-v2
    [*] --> Detected
    Detected --> Investigating: Owner assigned
    Investigating --> Affected: Impact confirmed
    Investigating --> NotAffected: Evidence shows unaffected
    Investigating --> Mitigated: Temporary mitigation active
    Affected --> FixInProgress: Patch planned
    Mitigated --> FixInProgress: Continuing remediation
    FixInProgress --> Verification: Fixed artifact built
    Verification --> Resolved: Production verified complete
    Verification --> FixInProgress: Test/rollout failed
    NotAffected --> Monitored: Rationale logged, watch advisory
    Resolved --> Monitored: Watch for reappearance
```

Risk-acceptance exceptions deserve their own explicit state rather than folding into `Resolved`. A mitigated finding may still **harbor the vulnerability**; keep status and residual risk visible accurately.

### 11.2. What Should an Exception Record Contain?

| Field | Content |
| --- | --- |
| Finding and artifact | Vulnerability ID, package, version, digest, deployment |
| Rationale | Why on-time remediation is blocked; whether actually affected |
| Residual risk | Exposure, impact, exploit signals, and assumptions |
| Compensating controls | Restrictive configs, isolation, monitoring, effectiveness tests |
| Owner / approver | Remediation owner and authorized risk acceptor |
| Expiration | Re-review date and actions due beforehand |
| Re-open triggers | Advisory changes, active exploitation, config or deployment shifts |
| Evidence | Links to scans, tests, tickets, ADRs, or threat models |

"No time to fix" does not convert an affected finding into unaffected. Exceptions must not auto-extend indefinitely just because scanners keep flagging old alerts.

### 11.3. When Should Findings Close?

Specify the exact **resolution type**:

- **Fixed:** artifact incorporates the fix/patch and production deployed and passed verification.
- **Not affected:** solid evidence proves artifact/usage/config is unaffected; scope and review timestamp bound.
- **Mitigated, pending fix:** compensating controls deployed yet residual risk remains; do not mark fixed.
- **Risk accepted:** valid approved exception active; expires automatically or re-evaluates on trigger changes.
- **False positive:** scanner mismatched package/version/distro; preserve evidence and re-verification steps.

Track state per artifact and scope. A version fixed in environment A does not close findings in environment B still running an older build.

## 12. Measuring Program Effectiveness

| Metric | Purpose | Pitfall to Avoid |
| --- | --- | --- |
| **Inventory/SBOM coverage** | Percentage of artifacts matchable to advisories | Counting repos instead of production artifacts |
| **Mean time to detect** | Time from advisory availability to locating affected systems | Feeds differ in disclosure timestamps |
| **Mean time to triage** | Speed to assign owners and verify applicability | Tickets assigned without real analysis |
| **Mean time to remediate** | Time from finding until production is no longer affected | Closing tickets on PR merge |
| **Overdue findings by risk** | Highlights backlog weighted by exposure | Sorting solely by CVSS ignoring context |
| **Exception age and count** | Tracks time-bound waivers and forgotten risks | Bulk auto-renewals |
| **Scanner/feed freshness** | Detects blind pipelines or sync failures | Celebrating zero findings when feeds stopped syncing |
| **Reopen rate** | Catches flaws reappearing via rollbacks/rebuilds/old branches | Merging all artifacts into one closed finding |

Avoid arbitrary universal SLA day counts. Teams should set deadlines per risk tier, operational context, and requirements, then track **reaching verified safe states**. Signs of active exploitation demand immediate incident action prior to routine triage completion.

## 13. Common Mistakes and Fixes

| Symptom | Why Dangerous | Fix |
| --- | --- | --- |
| "No CVEs, so package is safe" | Undisclosed or unscanned flaws still exist | Maintain threat models, updates, impact controls, runtime monitoring |
| Scanning manifests only | Misses transitives, vendored code, OS packages, stale artifacts | Scan lockfiles, artifacts, SBOMs, deployment inventories |
| Treating all high-CVSS findings identically | Ignores exposure, reachability, and real impact | Evidence-based risk triage |
| Fixing on branch without deploying | Production still runs old binaries/images | Reconcile digests and re-scan post-deploy |
| "WAF means fixed" | Blocking one vector doesn't remove the flaw | Mark mitigated, test scope, schedule root fix |
| Disabling scanners due to alert noise | Blind to new advisories | Deduplicate, risk-prioritize, govern baselines/exceptions |
| Failed scan still passes pipeline | Operators mistake `unknown` for `clean` | Distinguish unavailable scans from clean results |
| Lockfile updated yet image version unchanged | Build cache, packaging issue, or stale deploy | Bind scans to digests and check runtime |
| Upgrading auth libraries without testing deny paths | May widen access or break validation | Run security regression and invariant tests |
| Exceptions lacking expiration dates | Risk never gets revisited | Require owner, scope, review date, triggers, evidence |
| Exposing SBOMs/findings publicly | Leaks topology and exploitable versions | Restrict read/export access and retention |
| Scanner holds production publish rights | Compromised scanner can leak secrets or alter releases | Isolate, minimal read tokens, protect provenance |

## 14. Practice Exercise: Transitive Dependency in an API Service

**Hypothetical Context:** An online learning app runs a grade-submission API, a grading worker, and a monthly reporting job. Production API runs `grade-api@sha256:old`; the repository already bumped the parent dependency, yet the new image hasn't rolled out. A new advisory hits a transitive package for a data-parsing bug with an available fix. Another scanner flags an OS package flaw potentially backported by the distro.

**Tasks:**

1. Identify three minimum evidence sources to determine which of the API, worker, and monthly job carry the affected package.
2. Rank remediation priority among the public API, internal-message worker, and monthly reporting job; note missing data needed to finalize.
3. Propose steps to remediate the transitive dependency and verify post-rollout.
4. Distinguish a real finding, a backported fix, and a scanner false positive.
5. Design handling when the advisory scanner stops syncing right as a new disclosure hits.

### 14.1. Reference Guidance

**Step 1 — Scope:** combine repo/lockfile inventories and dependency graphs, digest-bound SBOMs per artifact, and live deployment tables proving what actually runs. Monthly jobs may be idle at inspection time yet still invoke stale artifacts—audit schedulers and job images too.

**Step 2 — Triage:** the public API ingests untrusted data with high exposure, yet verify whether the parser path and exploit conditions apply. Internal workers still ingest API-relayed data; internal boundaries do not erase risk. Monthly jobs may hold broad privileges or touch sensitive data—never auto-deprioritize purely on low frequency.

**Step 3 — Remediate:** trace dependency paths, bump the parent library or apply controlled resolution; update lockfile, rebuild, emit fresh SBOM. Test simulated malicious inputs, grading logic, authorization, and reporting data. Roll out by cohort, verify live running image digests, and re-scan.

**Step 4 — Distro backports:** verify exact package name, OS release, package revision, and distro security advisory. If the distro integrated the patch, record evidence and matching status rather than closing on unverified forum chatter.

**Step 5 — Scanner outage:** raise a "feed stale / scan failed" alert, maintain current inventories, consult secondary approved advisory sources, and start manual owner-bound triage with deadlines. Never mark "zero vulnerabilities" when data is missing.

### 14.2. Extension Question

Suppose a library holds a real vulnerability on a code path rarely reached from normal requests. The product team wants to mark it `not affected` permanently to cut ticket volume. What evidence must you demand?

Hint: pinpoint package and artifact; analyze code paths across configs, feature flags, reflection, plugins, and untrusted data; run tests covering relevant conditions; record scope and evaluation timestamp. Re-evaluate whenever packages upgrade, new features toggle on, or advisories change.

## 15. Operational Checklist for Dependency Vulnerability Tracking

- [ ] Owners and inventories exist for deployed artifacts, covering runtime, build-time, OS packages, and transitives.
- [ ] Lockfiles and SBOMs bind to exact build digests; vendored or unidentified components are surfaced.
- [ ] Advisories pull from multiple appropriate sources, store sync times, and update findings when sources change.
- [ ] Matching verifies exact package, ecosystem, affected range, distro patches, and configuration conditions.
- [ ] CVSS, EPSS, and KEV inform decisions properly alongside exposure, reachability, impact, and privileges.
- [ ] States distinguish `affected`, `not_affected`, `mitigated`, `fixed`, and `under_investigation` with concrete evidence.
- [ ] CI checks dependency changes while production continuously re-evaluates post-release advisories.
- [ ] Scanning pipelines run with least privilege, isolation, provenance protection, and zero secret logging.
- [ ] Every finding has an owner, risk-aligned deadline, status, advisory link, and remediation plan.
- [ ] Mitigations are tested, scoped, and tracked until patched rather than marked fixed.
- [ ] Upgrades pair with security regressions, behavior checks, and confirmation on live workloads/images.
- [ ] Exceptions record approvals, expirations, reopen triggers, and residual risks clearly.
- [ ] Scanner errors, stale feeds, and incomplete SBOMs surface as visible blind spots requiring action.
- [ ] Incident response triggers independently on exploitation evidence even outside scheduled scans.
- [ ] Coverage, MTTD/MTTR, overdue findings, and post-deploy reopen rates are measured.

## Conclusion

**Tracking dependency vulnerabilities** is a continuous process governing trust in the components a system relies upon. Its value lies in connecting **actual components and versions → advisories → applicability conditions → environmental risk → actions → remediation evidence**. When inventories, SBOMs, continuous scanning, contextual triage, fix verification, and production monitoring align with trust boundaries, teams fix vulnerabilities promptly without trading away real security for a "clean" dashboard. This operationalizes least privilege, secure defaults, defense in depth, and fail-secure handling in system design.
