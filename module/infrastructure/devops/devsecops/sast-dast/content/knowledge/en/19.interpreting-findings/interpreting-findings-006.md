# Preserving Links Between Findings, Commits, Application Versions, and Environments

## 1. Why Can an Accurate Alert Still Lead to a Wrong Decision?

**SAST (Static Application Security Testing)** analyzes source code, intermediate representations, or program models at a **selected state**. **DAST (Dynamic Application Security Testing)** observes a **running application at a specific URL, time, and configuration**. When reading alerts, if the team fails to maintain the chain **finding ↔ commit ↔ build artifact ↔ deployment ↔ environment**, it easily attributes findings to the wrong version, treats a fixed bug as still present, or declares a release safe even though the scanner actually probed an older build.

For example, Semgrep flags a string-concatenated SQL query in commit `c1` on a pull request. The team fixes it in `c2` and re-runs Semgrep, yet the ZAP job still points to staging running a container built from `c1`. The ZAP report still showing the old alert does not mean the fix in `c2` failed; it only proves the application **actually scanned** still exhibits that behavior. Conversely, ZAP reporting zero alerts on staging running `c1` does not prove `c2` is safe.

In the **DEVSECOPS_SAST_DAST** module, learners must know how to read and verify results, handle false positives, and integrate Semgrep, CodeQL, and OWASP ZAP into CI/CD. Doing so reliably requires **independently verifiable provenance**, not just a “scan succeeded” badge.

**Learning Objectives:**

1. Distinguish the identities of **source commit**, **build artifact**, **deployment**, **environment**, **scan run**, and **finding**.
2. Design an **evidence chain** showing which code SAST analyzed and which application build DAST tested.
3. Record minimum metadata alongside Semgrep, CodeQL/SARIF, and ZAP outputs without leaking credentials or sensitive information.
4. Preserve finding identity across file renames, line shifts, code edits, baselining, and re-scans.
5. Classify **new, existing, fixed, reopened, not assessed, and blocked** based on evidence and scope.
6. Build **release gates** that reject reports from mismatched builds/environments, and define regression and reproduction procedures.

## 2. Six Entities to Distinguish in a Provenance Chain

| Entity | Example Identifier | Question Answered |
|---|---|---|
| **Source revision** | Full Git commit SHA `<COMMIT_SHA>` | Which source code, build rules, and documentation were selected? |
| **Build run** | `ci-run-1042` | Which job built the artifact, with which arguments and dependencies? |
| **Build artifact** | Image digest `sha256:<IMAGE_DIGEST>` | Which exact set of bytes was produced and published? |
| **Deployment** | `deploy-staging-1042` | Which artifact was actually deployed, and when? |
| **Environment/configuration** | `staging-a`, config revision `cfg-51` | Which config variables, feature flags, secret references, and infrastructure were active? |
| **Scan run/finding** | `scan-zap-1043` / `F-209` | Which tool tested what target and what did it observe? |

A **commit** identifies a revision inside a repository, **not a unique binary**. The same commit can be built multiple times with different dependencies, base images, build arguments, or generated assets. Conversely, a single image can bundle multiple repositories or packages outside the current Git repo.

An **image tag** such as `myapp:latest` or `myapp:staging` is a **mutable label**; use an immutable digest when proving which bytes ran. A **deployment ID** alone is also insufficient if a rolling update has multiple replicas running different image digests.

**Environment** is not merely a name like `staging` or `production`. It can alter **runtime configs, feature flags, database schemas, external integrations, reverse proxies, WAFs, identity providers, and network policies**. Identical builds with different configurations can expose different attack surfaces.

## 3. Linking Model from Source to Finding

```mermaid
flowchart LR
    C["Git commit SHA + source tree"] --> B["CI build run + dependencies"]
    B --> I["Artifact digest / SBOM / build record"]
    I --> D["Deployment ID + actual artifact"]
    D --> E["Environment + config + flags"]
    C --> S["SAST Semgrep/CodeQL run"]
    E --> Z["DAST ZAP/API scan run"]
    S --> FS["SAST finding + rule + location"]
    Z --> FZ["DAST finding + URL + evidence"]
    FS --> T["Triage record / correlation"]
    FZ --> T
    T --> R["Fix commit + retest run + release decision"]
```

SAST and DAST paths must meet at a **reconciliation point**:

- Which **source tree/commit** did SAST scan, including generated code and dependencies where applicable?
- From **which commit** was the deployed artifact actually built, backed by build manifests/links?
- Which **URL, environment, deployment, and replicas** did DAST hit, and during what time window?
- During DAST, were **config revisions** and relevant feature flags stable?

If you cannot answer those questions, you can still **log the finding usefully**, yet you should not claim it is tied accurately to a build or use it as a release gate.

## 4. Commit Identity: Necessary, Yet Not Everything

### 4.1. Use Commit SHA, Not Branch Names, as Immutable Identifiers

`main`, `develop`, feature branch names, and Git tags can point to different commits tomorrow. To reproduce a scan, record the **full SHA** of the checked-out revision.

```bash
# Illustrative commands inside a project's Git working tree.
git rev-parse HEAD
git status --porcelain
git log -1 --format='%H %cI %s'
```

If the working tree has **uncommitted changes**, `git rev-parse HEAD` does not describe all bytes read by the scanner. CI should perform a **clean checkout from a specific revision**, and record dirty state if genuinely needed; ideally disallow publishing “scanned commit X” proof when the source contains unrecorded edits.

### 4.2. Pull Request Commit Differs from Merge Commit

| Situation | Easy Mistake | Accurate Recording |
|---|---|---|
| Scan branch head | Development branch `HEAD` | Store the scanned branch head SHA |
| Scan synthetic PR merge commit | CI builds a temporary merge tree to test | Store checked-out merge commit/tree SHA plus PR head/base refs |
| Post-merge scan | `main` branch has a new commit | Attach to the SHA actually built, not the earlier PR head |
| Scan release tag | Tags can move in unprotected environments | Store both tag **and** commit SHA/digest |
| Monorepo | One commit spans multiple services | Store service/module path, artifact, and corresponding version |

**Never blindly join SAST results from a branch head with DAST from a merge commit without confirming build equivalence.** Changes from the base branch can alter alerts.

### 4.3. Dependencies and Generated Content

When submodules, lockfiles, dependency resolvers, base images, code generation, migrations, or external templates exist, record appropriate **build input references**. Commit SHA remains essential, yet **binary reproducibility** exists only when inputs and build processes are controlled.

## 5. Artifact Digest: Proving What Was Built

For container images, a content-addressed digest like `sha256:...` identifies a specific artifact or manifest, whereas a tag is merely a pointer name.

```text
source_revision = <COMMIT_SHA>
build_run       = ci-run-1042
image_tag       = registry.example.test/shop:staging-1042
image_digest    = registry.example.test/shop@sha256:<IMAGE_DIGEST>
deploy_id       = deploy-staging-1042
```

**Note:** a digest proves artifact bytes, **not origin on its own**. Proving which commit SHA produced an image digest requires **build provenance/attestation, CI records**, and pipeline controls rejecting untrusted inputs. Image metadata labels can also be forged or stale; verify against a trusted build system and registry.

### 5.1. Why Can the Same Commit Produce Two Different Artifacts?

- Base image tag updated between two builds.
- Lockfile unused or dependency resolved a newer version.
- Different build arguments, environment variables, or code-generation flags.
- Static build-time assets fetched externally.
- Build system embeds timestamps or non-deterministic outputs.

To link security results, store **source SHA**, **artifact digest**, **build run ID**, **dependency manifest/SBOM reference**, and compiler/tool versions. Never assume two images sharing a tag or commit have identical contents.

## 6. Deployment: What Is DAST Actually Scanning at Runtime?

DAST does not read Git directly; it sends requests to a **running service**. Before running ZAP, the pipeline must confirm the **deployment finished and stabilized**.

```mermaid
sequenceDiagram
    participant CI as CI/CD
    participant REG as Registry
    participant DEP as Deployment controller
    participant APP as Staging app
    participant Z as ZAP / API tests
    CI->>REG: Publish image digest D
    CI->>DEP: Deploy digest D, config revision K
    DEP->>APP: Start/replace replicas
    APP-->>DEP: Ready + identity metadata
    DEP-->>CI: Rollout complete, replica digests verified
    CI->>APP: Preflight version / health + actor
    APP-->>CI: Deployment/version info confirmed
    CI->>Z: Scan target URL with deployment ID D/K
    Z-->>CI: Findings + scan manifest + evidence
```

### 6.1. Rolling Updates and Canaries

During a rolling update in staging, the same URL may route requests across **v1 and v2 replicas**. If ZAP sends 10,000 requests during rollout, a finding might come solely from an old replica. You cannot conclude “image digest v2 has a bug” without knowing **which request hit which version**.

Mitigations:

1. Wait for rollout completion so all target replicas run the expected digest, or expose a dedicated canary staging route.
2. Record **deployment ID, replica set, digests**, and the scan time window.
3. When multiple revisions are intentionally active, record them as **distinct scan targets**; do not merge into one record.
4. For findings requiring deep verification, record request correlation IDs to inspect version in access-restricted server logs.

### 6.2. Version Headers Are Not a Single Source of Truth

An endpoint or header such as `X-Build-Commit` helps quick checks, yet it can be cached by proxies, misconfigured, or served by another replica. **Cross-check** with CI manifests, the registry, and the deployment controller. Never expose secrets, tokens, or overly detailed infrastructure info on public endpoints.

## 7. Environment Is a Mutable Set of Configurations

Two environments running the exact same image digest are not automatically security-equivalent.

| Environment Property | Example Difference | Impact on SAST/DAST |
|---|---|---|
| **Feature flags** | Export feature enabled only in staging | DAST sees routes only when flags are on |
| **Auth/identity provider** | Staging OIDC differs from production | Cookies, redirects, MFA, and role mappings differ |
| **Proxy/CDN/WAF** | Different cache/CORS/header rules | Runtime findings appear only behind specific edges |
| **Database schema** | Migrations pending | Endpoints fail or permission checks behave differently |
| **API dependencies** | Mock payment gateway, different third-party services | Side effects and error paths differ |
| **Network policy** | Callbacks or webhooks blocked | DAST cannot reach real paths |
| **Secret references** | Staging keys/credentials differ from prod | Never store values; store **reference/version** under access control |
| **Environment variables** | Debug mode/logging enabled | May leak info in staging but not prod |
| **Replica mix** | Blue/green not yet settled | Requests hit multiple digests |
| **Tenant configuration** | Permission matrices differ per tenant | BOLA/BFLA tests must specify exact tenant |

**Never embed secret values inside a scan manifest.** Store **config names, revisions/hashes, and references** to authorized locations instead of dumping full environment variables. For feature flags, record **states relevant to tested routes/flows**, especially when scoped by user/tenant.

### 7.1. “Staging Matches Production” Must Be Proven for Relevant Factors

Do not claim two environments are equivalent merely because they run the same code. Reports should note differences relevant to findings—such as WAF enabled only in prod, differing CORS allowlists, differing cookie domains, or synthetic DB seeds. Staging results serve as evidence for **staging under its recorded config**, while release decisions must explicitly evaluate gaps against production.

## 8. Scan Run Is a Distinct Entity, Not Just a Result File

A scan run captures at least:

| Field | SAST | DAST |
|---|---|---|
| `scan_run_id` | `semgrep-pr-1042` | `zap-staging-1044` |
| `tool_name/version` | Semgrep, CodeQL, custom rules | ZAP/version, add-ons, API harness |
| `source_revision` | Checked-out SHA | SHA **verified** from build/deployment |
| `artifact_digest` | Optional link to matching build | **Essential** to know runtime app |
| `target` | Repo/module/language | Origin, context, scope, account role/tenant |
| `ruleset/config_version` | Rules, query packs, database | Scan policy, context, authentication, exclusions |
| `started_at/ended_at` | Scan window | Scan window and deployment stability |
| `scan_status` | completed/failed/partial | completed/blocked/partial/timed out |
| `coverage` | Paths/queries/files actually scanned | URLs/methods/roles/tenants/workflows |
| `report_digest` | Hash of SARIF/JSON | Hash of sanitized report/evidence |

**Never set `completed` solely on process exit 0 without minimum coverage checks.** ZAP can finish spidering having seen only `/login`, CodeQL can build a database missing key modules, and Semgrep can skip paths via configuration. Record **actual scope** and reasons.

## 9. Identifying Findings Across Multiple Scans

A finding model should separate:

- **Finding occurrence:** a concrete observation in scan X, with location/file/URL and point-in-time evidence.
- **Logical finding:** the same technical issue/root cause appearing across multiple scans/builds.
- **Issue/triage record:** the ticket teams use to track owner, severity, fix, exceptions, and retests.

```text
finding_occurrence_id: occ-semgrep-1042-17
logical_finding_id: F-209
issue_id: SEC-381
scan_run_id: semgrep-pr-1042
source_commit: <COMMIT_SHA>
rule_id: javascript.lang.security.audit.unsafe-innerhtml
location: src/ui/preview.js:58
triage: NEEDS_REVIEW
```

A tool-generated result ID may be **stable only within a single report**, not across time. `file:line` also shifts when lines are added or files renamed. You cannot rely solely on line numbers to merge or close issues.

### 9.1. Fingerprints: Stable Yet Semantic

A fingerprint can incorporate **rule ID, code structure/path, symbol location, source/sink, or route** plus other stable components. Some tools generate built-in fingerprints; never assume fingerprints from two different tools are directly comparable.

| Change Between Two Scans | Why Matching Is Hard | How to Handle |
|---|---|---|
| Added 20 lines above finding | Line numbers shift | Use fingerprint/symbol/context |
| Directory or file renamed | Path changes | Record rename mapping and code context |
| Function refactored | Data flow changes while bug may remain | Review source/sink and tests |
| Rule/query pack updated | Rule ID/severity/precision changes | Store versions and mappings |
| Multiple sources reach one sink | Easy to merge two bugs into one | Store source/sink pairs or traces |
| DAST URL contains dynamic IDs | Each run creates new resource IDs | Normalize route patterns safely and retain actor |
| Multi-tenant DAST | Same URL yet different permission boundaries | Bind tenant/role/owner and oracle |

**The goal is to support triage, not blindly merge every similar-looking alert.** If two different input paths reach the same sink, check whether they represent one root cause or two independent bugs. Multiple findings may share one fix, yet each occurrence must retain its own evidence and scope.

## 10. From SAST File/Line to DAST Route/Runtime

SAST reports `src/orders/OrderController.java:42` or a dataflow trace; DAST reports `POST /api/orders` with a response. To reconcile them:

1. Identify **route mapping** and HTTP method from source at the scanned commit.
2. Follow controller/middleware/service down to the suspected sink (SQL query, output render, authz check).
3. Confirm the build includes that route and the environment enables any relevant feature flag.
4. Confirm DAST actually called the **right method, payload, session, tenant, and business state**.
5. Verify response and side effects using synthetic fixtures, not status codes alone.

Example:

```java
@PostMapping("/api/orders")
ResponseEntity<OrderDto> create(
        @Valid @RequestBody CreateOrderRequest request,
        Authentication actor) {
    return ResponseEntity.status(201).body(
        orderService.create(request, actor));
}
```

A CodeQL/Semgrep finding in `orderService.create` connects to ZAP only if ZAP **actually invoked the valid endpoint, passed auth/validation, and reached the analyzed branch**. If ZAP only got `401` or `422`, that represents **insufficient coverage**, not proof the finding is a false positive.

## 11. SARIF: Standardized Data for Part of SAST Evidence

**SARIF (Static Analysis Results Interchange Format)** is a JSON format for exchanging static analysis results. Semgrep and CodeQL can emit SARIF depending on config/version. Key fields typically include `runs[].tool.driver.name/version`, `runs[].results[].ruleId`, `message`, `locations`, `partialFingerprints`, and related metadata. Exact structures depend on tool and version.

Minimal illustrative example:

```json
{
  "version": "2.1.0",
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "Semgrep",
          "version": "TOOL_VERSION",
          "rules": [
            {"id": "review-sql-builder"}
          ]
        }
      },
      "results": [
        {
          "ruleId": "review-sql-builder",
          "level": "warning",
          "message": {"text": "Review construction of SQL text."},
          "locations": [
            {
              "physicalLocation": {
                "artifactLocation": {"uri": "src/orders/OrderRepository.java"},
                "region": {"startLine": 42}
              }
            }
          ],
          "partialFingerprints": {
            "exampleStableId": "synthetic-fingerprint-01"
          }
        }
      ]
    }
  ]
}
```

*(Note: `$schema` may also be included alongside `version`, e.g., `https://json.schemastore.org/sarif-2.1.0.json`.)*

This is an **educational structure**, not a real tool-generated report. `version` and `$schema` illustrate SARIF 2.1.0; the fingerprint field here is **synthetic**, not meant to replace real fingerprint algorithms.

### 11.1. SARIF Does Not Carry Full Deployment Context by Default

A SARIF file containing only rules, locations, and messages does not state:

- From which exact commit the code came, or whether the tree was dirty?
- Which binary image digest was deployed?
- Whether DAST in staging reached the same branch?
- Whether configs/feature flags differ between staging and production?
- Which account/tenant was used for verification?

Therefore, store a **scan manifest** or external record linked by `scan_run_id` and report hash. SARIF's `properties`/`invocations` fields can carry metadata if used consistently per schema and tooling; never rely on every viewer rendering custom properties.

### 11.2. Example Export Commands (Reference Only, Not Executed)

```bash
# Semgrep: ruleset config approved by the project.
semgrep scan --config rules/security.yml \
  --sarif --output semgrep.sarif .

# CodeQL: assumes database was built from the exact source/build.
codeql database analyze ./codeql-db \
  ./queries/security.qls --format=sarif-latest \
  --output=codeql.sarif
```

Option names and pack/query suite support depend on CLI version. **Never substitute examples for real tool documentation and configs**; pin tool/rule versions, record source revisions, and verify the database actually contains the target code.

## 12. ZAP/DAST Reports and Default Provenance Limitations

ZAP can produce JSON/HTML/XML/SARIF reports via version-appropriate mechanisms and add-ons. An alert typically carries URL, method/parameter (if applicable), rule/plugin ID, risk/confidence, and evidence. **Never assume the report carries the Git SHA or artifact digest** — ZAP tests endpoints and does not know which pipeline built the server.

### 12.1. Reading a DAST Finding in Proper Context

```text
scan_run_id          = zap-staging-1044
target_origin        = https://staging.example.test
deployment_id        = deploy-staging-1042
image_digest         = sha256:<IMAGE_DIGEST>
environment_revision = cfg-51
actor                = synthetic-customer-a
tenant               = tenant-blue
method               = GET
route_pattern        = /api/orders/{id}
request_path         = /api/orders/order-a-synthetic
alert_rule_id        = <ZAP_RULE_ID>
risk                 = Medium (tool's provisional label)
evidence_ref         = sanitized-evidence-17
```

**A scanner's risk label is a starting point for triage, not a substitute for business policy.** If an alert warns of cross-user data reads, verify using **two accounts/tenants with fixtures and an oracle**. A `200` on the owner's own order may be completely valid, whereas a `200` returning another user's order is a BOLA flaw.

### 12.2. DAST May Hit Multiple Versions During One Run

If canaries, blue/green deployments, or auto-deploys shift mid-scan, attaching **a single digest to the entire report** is inaccurate. Either:

- Pin deployment/routing before scanning, or
- Capture request-level deployment identity and split findings by version.

When versions cannot be separated, assign **`TARGET_VERSION_UNVERIFIED`** and refuse to use the result to block or approve a specific artifact with certainty.

## 13. Creating a Manifest Linking Results: JSON Example

A manifest can be emitted by CI alongside reports. The following is **only an illustrative internal schema**, not a universal standard across Semgrep/CodeQL/ZAP:

```json
{
  "schemaVersion": "1.0",
  "service": "DEVSECOPS_SAST_DAST",
  "source": {
    "repository": "git.example.test/training/orders-api",
    "commit": "<FULL_GIT_COMMIT_SHA>",
    "treeState": "clean",
    "module": "services/orders-api"
  },
  "build": {
    "runId": "ci-run-1042",
    "artifactType": "oci-image",
    "artifactDigest": "sha256:<IMAGE_DIGEST>",
    "provenanceRef": "attestations/ci-run-1042"
  },
  "deployment": {
    "id": "deploy-staging-1042",
    "environment": "staging-isolated",
    "configRevision": "cfg-51",
    "artifactDigest": "sha256:<IMAGE_DIGEST>",
    "rolloutVerified": true
  },
  "scan": {
    "id": "zap-staging-1044",
    "tool": "OWASP ZAP",
    "toolVersion": "<ZAP_VERSION>",
    "targetOrigin": "https://staging.example.test",
    "startedAt": "2026-11-10T08:00:00Z",
    "endedAt": "2026-11-10T08:15:00Z",
    "scopeRevision": "scope-07",
    "actorFixtureVersion": "fixtures-12",
    "status": "completed",
    "reportPath": "reports/zap.json",
    "reportSha256": "<REPORT_SHA256>"
  }
}
```

Timestamps and IDs are **hypothetical**. `artifactDigest` ties build to deployment; `reportSha256` detects post-manifest tampering with the report. **Hashes do not replace digital signatures, access controls, or attestation** if an attacker can modify both the manifest and the report.

### 13.1. Never Embed Secrets

Manifests **must not** contain JWTs, cookies, passwords, refresh tokens, database URLs with passwords, private customer data, or full sensitive request bodies. Store only references to secret/config versions when needed, and protect reports/evidence with access controls and retention policies.

## 14. Principles for Reconciling Reports and Manifests

An internal ingestion tool should validate before importing:

1. Supported **manifest schema version** and matching service/module.
2. **Report hash** matches the exact bytes of the read report.
3. **Source commit** matches the checked-out commit or provenance record.
4. **Build/deployment artifact digests** match and remain resolvable.
5. **Deployment state** remained stable throughout DAST (for DAST scans).
6. **Tool/ruleset and scope** satisfy policy gate requirements.
7. **Start/end timestamps** align reasonably with the deployment window.
8. **Scan status and coverage** meet minimum thresholds.

If a check cannot be verified, **never guess it into a match**: route to `NEEDS_REVIEW` or `BLOCKED` based on impact and decision type.

### 14.1. Pseudocode for Manifest Validation

```python
# Pseudocode: build_record and deployed_state come from appropriately
# trusted systems; file_hash is computed from actual report bytes.
def validate_scan_binding(manifest, build_record, deployed_state, file_hash):
    source = manifest["source"]
    build = manifest["build"]
    deployment = manifest["deployment"]
    scan = manifest["scan"]

    if source["commit"] != build_record["sourceCommit"]:
        raise ValueError("BLOCKED: source commit mismatch")
    if source["treeState"] != "clean":
        raise ValueError("BLOCKED: source tree is not reproducible")
    if build["artifactDigest"] != build_record["artifactDigest"]:
        raise ValueError("BLOCKED: build artifact mismatch")
    if deployment["artifactDigest"] != deployed_state["artifactDigest"]:
        raise ValueError("BLOCKED: deployed digest mismatch")
    if not deployment["rolloutVerified"]:
        raise ValueError("BLOCKED: rollout not verified")
    if scan["reportSha256"] != file_hash:
        raise ValueError("BLOCKED: report integrity mismatch")
    if scan["status"] != "completed":
        raise ValueError("BLOCKED: scan not completed")

    return True
```

This is **not a standalone runnable script**: it omits record authentication, clock checks, signatures, multi-replica handling, scan coverage, and deployment API queries. Its goal is to illustrate **fail-closed logic on mismatch**, never generating a “PASS” from self-asserted manifest strings.

## 15. Fingerprints and Baselines: Distinguishing New, Existing, and Fixed Bugs

When comparing two reports, comparing raw finding counts alone is error-prone. A SAST run on a new commit may:

- Shift a finding to another file after refactoring.
- Start scanning a previously excluded package.
- Upgrade a rule pack, yielding new detections even though code stayed unchanged.
- Change severity or confidence ratings.
- Miss code due to an incomplete build database.

| Analysis Status | Required Condition | Must Not Be Inferred From |
|---|---|---|
| **NEW** | Newly appearing within the same scope/ruleset or verified new per baseline policy | Just seeing a new line number |
| **EXISTING** | Same root cause across comparable scans | Just sharing the same rule ID |
| **FIXED** | Code fixed and retested on the fixed build with adequate coverage | Finding merely disappearing from report |
| **REOPENED** | Reappears and is verified after a prior verified fix | Just seeing a similarly named alert |
| **NOT_ASSESSED** | File/endpoint/actor left scope or scan lacked coverage | “No alert seen” |
| **BLOCKED** | Missing environment/build/session/complete scan to conclude | Pipeline artifact created successfully |
| **ACCEPTED_RISK** | Approved exception with scope and expiration date | Unreviewed “ignore” tag |

**Valid comparison criteria:** shared source/build lineage, comparable tool/ruleset, similar scope, and same policy/actor for DAST. If a new rule was enabled, the finding may be **newly detected** rather than **newly introduced**. Keep those two concepts separate on dashboards.

### 15.1. Baselines Need Metadata

```yaml
# Example internal baseline model, not a specific tool config.
baseline:
  scan_id: sast-main-1030
  source_commit: "<BASELINE_COMMIT>"
  ruleset_revision: security-rules-17
  scope_revision: src-scope-4
  tool_version: "<SEMGREP_VERSION>"
comparison:
  scan_id: sast-pr-1042
  source_commit: "<PR_COMMIT>"
  ruleset_revision: security-rules-17
  scope_revision: src-scope-4
  tool_version: "<SEMGREP_VERSION>"
```

`<SEMGREP_VERSION>` is an illustrative placeholder; real configs must capture exact versions automatically in CI. If baseline and current scans differ in ruleset or scope, dashboards must flag that the comparison is **not strictly equivalent**.

## 16. Do Not Merge Findings Just Because Two Tools Name the Same Vulnerability

Semgrep/CodeQL and ZAP may both report SQL Injection or XSS in the same area, yet they measure **different evidence**.

| Attribute | SAST | DAST |
|---|---|---|
| Target | Source/code representation | Runtime endpoint/HTTP/browser |
| Evidence | Pattern/dataflow/taint, file/line/symbol | Request/response/behavior, URL/parameter |
| Version | Commit/source DB | Image/build/deployment + config |
| Coverage | Paths/files/queries | URLs/methods/roles/states |
| False positive | Rule misses guard/sanitizer/path | Scanner misses business semantics, misleading responses |
| False negative | Unmodeled library/flow | Unreached route, wrong payload/fixture, failed auth |

### 16.1. Result Correlation Matrix

| SAST | DAST | Sound Conclusion |
|---|---|---|
| Alert present | Faulty behavior on same build | Strong corroborating evidence for triaging a real bug |
| Alert present | Not reproduced; runtime is a different commit | **Cannot** conclude SAST false positive |
| Alert present | Not reproduced; right build, route uncovered | **Coverage gap**; redesign tests |
| Alert present | Valid DAST request hits guard blocking flaw | Inspect code guard and context; possible false positive |
| No alert | DAST verifies bug | Real runtime flaw; audit SAST models/rules/coverage |
| No alert | No alert, both ran full scope | No findings in tested scope; **never proves absolute safety** |

Never use `SAST alert ID == DAST alert ID`. Correlate via **source–sink/route/parameter, build identity, actor/tenant, and evidence**, requiring review for ambiguous cases.

## 17. Timeline Example: Why Commit, Build, and Deployment Must All Be Tracked

Hypothetical case:

| Time | Event | Record to Capture |
|---|---|---|
| T1 | Developer pushes commit `c1` with concatenated SQL query | SAST `s1` scans `c1`, creates finding `F-209` |
| T2 | CI builds image `digest-d1` from `c1` | Build run `b1` |
| T3 | Staging deploys `digest-d1` | Deployment `deploy-d1` |
| T4 | ZAP scans staging, verifies bug on fixture | Scan `z1` bound to `digest-d1` |
| T5 | Developer fixes bug in commit `c2` | SAST `s2` scans `c2` |
| T6 | Image `digest-d2` built, yet staging still runs `d1` | DAST running now **does not prove** `d2` |
| T7 | Staging deploys `digest-d2`, rollout verified | Deployment `deploy-d2` |
| T8 | ZAP `z2` retests same scenario on `d2` | Verifies fix or catches remaining flaw |

**Common mistake:** at T6, if a reviewer sees “ZAP still reports the finding” and reopens the `c2` bug without checking deployment state, they have **attributed `d1`'s evidence to `d2`**. Conversely, at T5 if SAST is clean while ZAP has not retested `d2`, do not close issues requiring DAST verification.

```mermaid
timeline
    title One Bug Across Source, Build, and Deployment
    T1 : SAST s1 on c1 detects F-209
    T2 : Build d1 from c1
    T3 : Deploy d1 to staging
    T4 : DAST z1 verifies on d1
    T5 : Fix commit c2 and SAST s2
    T6 : Staging still runs d1, fix not retested
    T7 : Deploy d2 from c2
    T8 : DAST z2 retests on d2
```

**Closing a finding:** only when policy requirements are met (code fix + matching build + DAST retest if required), with clear evidence and no remaining exploit path in verified scope. If deployment for retesting is unavailable, status may be **FIXED_IN_SOURCE / AWAITING_DEPLOYMENT_VERIFICATION**, never “runtime verified fixed.”

## 18. File Locations Shift: Preserving Investigation History

A finding at `src/auth/LoginController.java:88` in commit `c1` may move to `src/security/AuthService.java:121` in `c2`. Relying solely on `file:line` may create a brand-new finding and close the old one even though **the root cause remains intact**.

Recommended approach:

1. Preserve the **original scan's occurrence** unmodified.
2. Compare scanner-supplied fingerprints and code context.
3. Use Git diff/rename metadata to track moved symbols.
4. Trace dataflow to the surviving sink/guard.
5. Update **`logical_finding_id`** once a reviewer confirms equivalence; never rewrite occurrence history.
6. When it is genuinely a different issue, create a separate finding and record `related_to` or `same_root_cause`.

### 18.1. DAST URLs with Dynamic IDs

`GET /api/orders/order-a-001` and `GET /api/orders/order-b-321` share route pattern `/api/orders/{id}` yet differ in **actor and owner**. Never strip role/tenant context during normalization and conclude all instances are identical. For BOLA/IDOR, the **actor–resource relationship** is the core of the evidence.

### 18.2. SARIF Fingerprints Are Not a Sole Universal Standard

Tools produce `partialFingerprints` differently, and upgrades can alter algorithms. Triage systems must record **tool/ruleset versions** and accept that some matches require expert human review. Never delete historical issues just because a fingerprint stopped matching.

## 19. False Positive Triage Rules and Time-Bound Suppressions

**False positive** must be tied to **a specific technical assumption proven false** within **a bounded scope**. For example, Semgrep flags missing authorization in the controller while policy is enforced in a service/filter before the sink; cite the exact code path and tests.

**Avoid broad, indefinite suppressions** because they hide new bugs introduced during refactors. A suppression record can store:

```yaml
# Example internal triage decision, not tool suppression syntax.
logical_finding_id: F-209
decision: FALSE_POSITIVE
reason: Service guard verifies owner and tenant before repository call.
reviewed_source_commit: "<REVIEWED_COMMIT>"
affected_scope:
  route: "GET /api/orders/{id}"
  module: "services/orders-api"
reviewer: "appsec-reviewer"
evidence_ref: "reviews/F-209-synthetic-evidence"
expires_on: "2027-01-31"
recheck_triggers:
  - guard_changed
  - ruleset_changed
  - dataflow_model_updated
```

For **accepted risk**, require an authorized owner, business justification, compensating controls, expiration date, and links to finding/source/build. An unapproved `ignore` tag **does not make a bug safe**.

### 19.1. Distinguishing Retest Scope

- If `c2` fixed code yet staging has not deployed, runtime suppressions **must not** automatically carry forward to `d2`.
- If a rule changes ID, review the mapping; never “reset” historical risk.
- If tenants/roles change or feature flags toggle, test affected variants.
- If a finding disappears because the endpoint was excluded, that is **NOT_ASSESSED**, not FIXED.

## 20. Provenance Data Requires Integrity and Access Control

To make records trustworthy for release decisions:

| Control | Purpose |
|---|---|
| **Immutable build artifact/digest** | Know exact bytes released |
| **CI provenance/attestation** | Link artifact to revision, workflow, and builder |
| **Report checksum** | Detect unintended report alteration |
| **Restricted storage access** | Prevent unauthorized edits or hiding findings |
| **Append-only audit trail** | Track changes to severity, owner, suppressions, and decisions |
| **Timezone-aware timestamps** | Align scan windows with rollouts and config changes |
| **Retention policy** | Keep audit proof while limiting sensitive data lifetime |
| **Data minimization/redaction** | Keep credentials/PII out of reports |

**A hash does not equal a digital signature or authenticity.** Anyone with write access to both the report and manifest can recompute the hash. When high assurance is required, use signed attestations and policy-enforced build/report permissions. Do not invent custom security formats if your organization already operates a trusted provenance platform.

### 20.1. Data Safe to Store

Store rule IDs, lines/symbols, URL route patterns, **synthetic markers**, response statuses, policy decisions, artifact digests, config revisions, and reference IDs. Never store bearer tokens, cookies, live signed download URLs, real user response bodies, secrets, or unnecessary internal details.

For DAST HTTP evidence, replace `Authorization`/`Cookie` with placeholders and strip sensitive body fields. If raw evidence must be retained for investigations per policy, place it in an access-restricted store with an explicit TTL; public CI artifacts hold only sanitized outputs.

## 21. Designing a Version-Bound CI/CD Pipeline

A CI/CD pipeline should generate and verify manifests at key evidence checkpoints:

```mermaid
flowchart TD
    A["Clean commit checkout + source SHA"] --> B["SAST Semgrep/CodeQL"]
    A --> C["Build + publish immutable image digest"]
    B --> D["Bind SAST report to source SHA and ruleset"]
    C --> E["Record build provenance"]
    E --> F["Deploy digest to isolated staging"]
    F --> G{"Rollout and config revision verified?"}
    G -- "No" --> X["BLOCKED: do not run/accept DAST gate"]
    G -- "Yes" --> H["DAST ZAP + API tests with synthetic fixtures"]
    H --> I["Record scan manifest + report digest"]
    D --> J["Correlate SAST/DAST across commit-digest-deploy"]
    I --> J
    J --> K{"Coverage, identity, security gate met?"}
    K -- "No" --> L["FAIL/NEEDS_REVIEW/BLOCKED, owner + evidence"]
    K -- "Yes" --> M["Release decision + immutable audit trail"]
```

### 21.1. Pipeline Pseudocode (Not Directly Runnable CI Config)

```yaml
# Illustrative workflow contract, not YAML for a specific CI provider.
workflow: security-evidence
source:
  checkout: exact_commit
  require_clean_tree: true
stages:
  - name: sast
    tools: [Semgrep, CodeQL]
    emit: [source_sha, ruleset_version, sast_report, sast_report_sha256]
  - name: build
    emit: [build_run_id, source_sha, artifact_digest, provenance_reference]
  - name: deploy_staging
    input: artifact_digest
    require_rollout_verified: true
    emit: [deployment_id, image_digest, config_revision]
  - name: dast
    tools: [OWASP_ZAP, authorization_api_tests]
    target: approved_isolated_staging
    require_exact_deployed_digest: true
    fixtures: synthetic_only
    emit: [dast_report, report_sha256, scan_run_id, coverage]
  - name: correlate
    require_source_and_artifact_binding: true
    require_report_integrity: true
    gate_policy: security-policy-rev-12
```

Translate this pseudocode workflow to GitHub Actions, GitLab CI, Jenkins, or your internal platform. **Do not treat YAML step names as runnable commands.** In production, pin approved tool/action versions and fetch test credentials strictly from a secret manager; never embed tokens in repos.

### 21.2. Boundary Between Pipeline and Live Environment

CI can receive a build digest and produce a deployment manifest, yet without runtime verification you still risk **deploy request succeeded while the service kept running the old build**. Therefore, DAST gates require **runtime preflight** backed by deployment controller/registry records, not merely environment variables passed from an earlier step.

## 22. Security Gates: Right Target First, Right Risk Second

A release gate should evaluate in sequence:

1. **Identity gate:** are source SHA, build digest, deployed digest, and scan target reliably linked?
2. **Environment gate:** is the deployment stable? Are configs/flags, URL, and actor/tenant accurate?
3. **Coverage gate:** which modules/rules did SAST analyze; which routes/workflows did DAST reach?
4. **Evidence gate:** is the report untampered, scan complete, findings complete, and false positives approved?
5. **Risk gate:** are there verified blocking issues neither fixed nor covered by active accepted risk?

| Status | When to Use | Example |
|---|---|---|
| **PASS** | Right build, right env, sufficient tests, no blocking bugs per policy | SAST/DAST match digests, coverage satisfied |
| **FAIL** | Real bug or mandatory policy violation proven | DAST cross-tenant leakage on target digest |
| **NEEDS_REVIEW** | Alert/correlation lacks context or confidence | Two findings may share root cause, unclear yet |
| **BLOCKED** | Cannot verify target, preconditions, or scan results | Deployed digest mismatch, ZAP scanned old build |
| **NOT_ASSESSED** | Scope untested in this run | Admin-only API unauthenticated |
| **ACCEPTED_RISK** | Approved exception with expiry per policy | Specific finding tracked until review date |

These labels are an **illustrative organizational taxonomy**, not default states in every tool. A gate must never assign **PASS** simply for “no new alerts” without verifying source, config, and scan window.

## 23. When May a Finding Be Closed?

A finding may progress through:

```text
DETECTED
  → TRIAGED
    → CONFIRMED
      → FIX_IN_SOURCE (commit c2)
        → BUILT (digest d2)
          → DEPLOYED (staging deployment k2)
            → RETESTED (SAST/DAST per policy)
              → FIXED_VERIFIED
```

These states need not be strictly linear: a finding can become `FALSE_POSITIVE` after review, `ACCEPTED_RISK` with approval, `BLOCKED` if un-retestable, or `REOPENED` on recurrence. **Preserve state transition history** rather than overwriting a single untracked `status` field.

### 23.1. “Fixed in Source” Differs from “Fixed in Environment”

- **FIX_IN_SOURCE:** reviewed commit contains expected change; deployment usage not yet proven.
- **VERIFIED_SAST_FIXED:** static tool no longer flags the issue at the new commit with equivalent coverage and proper review.
- **VERIFIED_RUNTIME_FIXED:** DAST/API test on the **artifact containing the fix** and matching environment no longer reproduces under the same oracle.
- **RELEASE_APPROVED:** quality/security/ops criteria satisfied per release policy.

Never assume one state automatically implies all the others.

## 24. Practical Exercise: Finding Flaws in an Evidence Chain

A team has the following aggregated records:

```text
R1 Semgrep:
   source_commit = c111
   rule = sql-string-concat
   finding = F-209
   status = alert

R2 Build:
   source_commit = c222
   image_digest = digest-d222
   build_run_id = b222

R3 Staging deployment:
   image_digest = digest-d111
   config_revision = cfg-09
   rollout = complete

R4 ZAP:
   target = https://staging.example.test
   scan_id = z104
   claimed_image_digest = digest-d222
   source_commit_from_ci = c222
   result = 0 matching alerts

R5 Security ticket:
   F-209 marked FIXED
   evidence = R4
```

### 24.1. Tasks

1. Point out at least **two contradictions** in R1–R5.
2. Does R4 prove `c222`/`d222` was tested by DAST? Why?
3. What must you query from the deployment controller/registry and runtime before trusting the ZAP report?
4. If F-209 from `c111` disappears from Semgrep when scanning `c222`, what conclusion is established and what is still missing?
5. Propose statuses for R4 and ticket F-209 until retest completes.
6. Write the steps to deploy `digest-d222` to isolated staging, verify rollout, and emit an accurate scan manifest.
7. Design a regression test with synthetic fixtures and a clear oracle.
8. Describe how to prevent the pipeline from repeating this linkage error.

### 24.2. Solution Guide

- **R1** is SAST on `c111`, whereas **R2** built `c222`; you cannot assume the `c111` alert still exists or disappeared in `c222` without SAST results for `c222`.
- **R3** shows staging actually runs `digest-d111`; R4 self-asserts `digest-d222` from a CI variable without **runtime verification**. Because of this contradiction, R4 **does not prove `d222` was scanned**.
- R5 marking FIXED solely because R4 showed no alerts is invalid: **wrong target**, plus possible insufficient ZAP coverage. Move the ticket back to `AWAITING_RUNTIME_RETEST`/`BLOCKED` per process.
- To verify the fix: deploy `digest-d222` backed by build provenance tied to `c222`, wait until all replicas run the same digest, check config/feature flags, run properly authorized API fixtures, re-run SAST/DAST per policy, and store the report hash.
- The release gate must **reject reports** whenever claimed digests mismatch the deployment controller, scans run mid-rollout, or target proof is absent.

## 25. Gherkin for Key Provenance Conditions

```gherkin
Feature: Binding findings to the exact commit and deployment

  Scenario: Accept DAST scan only on the actually deployed artifact
    Given CI built image digest d222 from commit c222
    And the staging deployment controller confirms image digest d222
    And rollout completed across all target replicas
    When the pipeline starts DAST against staging
    Then the scan manifest records d222, c222, deployment ID, and config revision
    And the scan report checksum matches the manifest

  Scenario: Do not close finding when DAST scans the wrong build
    Given finding F-209 was fixed in commit c222
    And staging is still running image digest d111
    When the ZAP staging scan detects no old error
    Then the pipeline marks runtime verification as BLOCKED
    And ticket F-209 is not closed as FIXED_VERIFIED

  Scenario: Do not treat findings disappearing due to missing coverage as fixed
    Given the baseline previously tested route POST /api/orders
    And the current DAST run crawled only the login page
    When the report shows no alerts for that route
    Then the route is recorded as NOT_ASSESSED
    And the release gate does not automatically mark the finding FIXED

  Scenario: Reject reports modified outside the manifest
    Given the manifest recorded the hash of the SARIF report
    When the import job reads a report with a different checksum
    Then the import is BLOCKED
    And an audit event is logged for investigation

  Scenario: Merge findings only after confirming shared root cause
    Given a SAST finding points to a code sink at commit c222
    And a DAST finding points to an endpoint on image digest d222
    When the triager confirms matching route, source-sink, and authorization conditions
    Then both occurrences may link to one logical finding
    And each scan's separate evidence remains preserved
```

Acceptance criteria require a test harness tailored to your project's CI/deployment provider. Text like `source_commit=c222` in a self-declared file cannot authenticate provenance on its own.

## 26. Implementation and Report-Reading Checklist

- [ ] Stored **full Git SHA**; branches/tags used only as supplementary metadata.
- [ ] Clean source checkout, recording submodules/generated/dependency inputs as needed.
- [ ] Each build has **`build_run_id`** and an **immutable artifact digest**.
- [ ] Provenance record links source commit to artifact, not just image labels/tags.
- [ ] Deployment ID and digest **verified via live runtime/registry/controller state**, never trusting CI variables alone.
- [ ] Rollouts/canaries/blue-green controlled; when multiple digests run, scans separated accordingly.
- [ ] Relevant environment config revisions, feature flags, and schema versions recorded.
- [ ] SAST scans record tool/rule/query versions, scanned files/modules, commit, and report hash.
- [ ] CodeQL database/source built on exact version without unintentionally skipping critical files.
- [ ] Semgrep ruleset and exclusions versioned; rule changes never mistaken for code changes.
- [ ] DAST scans record origin, timestamps, scope/context, user/role/tenant fixtures, and target deployment.
- [ ] ZAP reports bound to runtime identity via manifest/attestation, not URL alone.
- [ ] Findings carry **occurrence ID** and **logical ID**; `file:line` is never the sole fingerprint.
- [ ] DAST URLs with dynamic IDs store route patterns **without stripping authorization context**.
- [ ] SAST/DAST correlated by route, source–sink, build, and evidence, not alert name alone.
- [ ] Baselines include source/ruleset/scope versions and distinguish “newly detected” from “newly introduced”.
- [ ] Findings absent due to missing scan coverage marked **NOT_ASSESSED/BLOCKED**, never FIXED.
- [ ] False-positive/suppression records include scope, approver, rationale, and review expiration.
- [ ] Distinguished **FIX_IN_SOURCE**, **DEPLOYED**, and **VERIFIED_RUNTIME_FIXED**.
- [ ] Report checksums, access controls, audit trails, and retention applied as required.
- [ ] No secrets, cookies, bearer tokens, raw PII, or active signed URLs stored in reports.
- [ ] CI verifies source SHA–artifact digest–deployment–scan run **before risk gates**.
- [ ] Retests use synthetic fixtures, matching actor/tenant, and before–after oracles.
- [ ] Every PASS/FAIL/NEEDS_REVIEW/BLOCKED decision records an owner and stored evidence.

## 27. Summary

**Preserving the link between findings, commits, application versions, and environments** ensures SAST/DAST results remain **trustworthy, reproducible, and fit for release decisions**. A finding may be valid yet attributed to the wrong build; a bug may vanish due to missing coverage rather than a fix; a DAST scan may still target an old deployment after CI built a new image.

In **DEVSECOPS_SAST_DAST**, use **Semgrep/CodeQL** to retain provenance of source revisions, rules/query packs, and code paths; use **OWASP ZAP alongside API/browser tests** to capture runtime evidence on the **exact artifact, deployment, and config revision**. Bind reports to scan manifests, rely on digests and provenance, separate occurrences from logical findings, compare baselines within matched scopes, retest fixes on verified environments, and enforce **identity/coverage gates before security severity gates**. **Close an issue only with proof on the exact fixed build and verified behavior—never simply because an alert vanished.**
