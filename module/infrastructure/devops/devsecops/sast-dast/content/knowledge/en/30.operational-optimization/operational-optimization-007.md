# Handling Hung Scanners, Resource Limits, and Missing Reports

## 1. A "Red" or "Green" Pipeline Can Hide True Scanner State

A DevSecOps team runs three checks on the Orders monorepo: **Semgrep** for fast SAST rules, **CodeQL** for database creation and dataflow queries, and **OWASP ZAP** to test staging APIs. Jobs run in CI, yet occasionally:

- Semgrep stalls on a massive file for minutes, then skips the file after several rule timeouts.
- CodeQL exhausts runner RAM, gets killed by the OS/container, and produces no SARIF.
- ZAP crawls the API, yet the session expires, active scanning hits repeated `401`s, and the passive scan queue still holds messages when the pipeline times out.
- GitHub Actions cancels a job, the upload step never runs, and the dashboard still displays a report from an older commit.
- A team "fixes" it with `|| true`, ignores the error, and ships because of "0 High alerts."

**Scanner operational optimization** is not "make the job green at all costs"; it is preserving the truth about **run health**, **coverage**, and **security findings** within approved time and resource budgets.

This lesson belongs to the **Operational Optimization** chapter of module **DEVSECOPS_SAST_DAST**, targeting SAST/DAST differentiation, reading and verifying findings, and integrating **Semgrep, CodeQL, and OWASP ZAP** in CI/CD. The specific topic is **handling hung scanners, resource limits, and missing reports**. Burp Suite DAST may appear as a supporting case, while the three tools above serve as primary operational examples.

> **Safety scope:** Commands illustrate lab projects or owned/authorized environments only. Never run active scans directly against production; never escalate CI privileges or disable TLS, egress limits, or WAFs just to push scans through. Never put real accounts/tokens into public logs or reports. Always check `--help` on your pinned tool version before applying flags.

### Learning Outcomes

After this lesson, learners will be able to:

1. Distinguish **slow scans**, **stalled scans**, **deadlocks**, **OOM kills**, **network waits**, **queue backlogs**, **hard timeouts**, and **reporting failures**.
2. Design **multi-tier time budgets**: scanner, phase, wrapper/job, backend/queue, and export timeouts.
3. Investigate CPU, RSS/memory, disk, I/O, threads, network, and target health with proper evidence without over-privileging runners.
4. Diagnose **Semgrep's `--timeout`/`--jobs`/`--max-memory`** options with accurate semantics.
5. Separate **CodeQL database creation** from **query evaluation**; size RAM/threads/query timeouts and spot incomplete DBs/queries.
6. Diagnose **ZAP Automation Framework**: plan duration, active scan, passive scan queue, auth/session, job exit status, and scope.
7. Preserve logs/evidence via safe cancellation flows and understand why hard kills can lose reports.
8. Verify SARIF/JSON/HTML/XML structural validity, commit match, scanner identity, and coverage; never treat 0-byte or stale reports as PASS.
9. Design **fail-closed** CI/CD with separate collector/reporting stages, artifact ACLs, and bounded retries.
10. Build runbooks, operational KPIs, case studies, hands-on exercises, and regressions to prevent recurrence.

## 2. Scanner Completion and Security Gate Passage Are Different Questions

A trustworthy scanning system requires at least four axes:

| Axis | Question | Evidence |
|---|---|---|
| **Execution health** | Did the tool initialize, run, and finish cleanly? | Exit status, timestamps, heartbeats, error logs. |
| **Scope/coverage** | Were all intended files, databases, URLs, roles, and states processed? | Expected inventory vs observed evidence. |
| **Artifact/report integrity** | Does the report exist, validate, match the run, and publish cleanly? | JSON/SARIF schema, file hash/size, run ID, upload receipt. |
| **Security findings** | Are there issues needing triage or policy blockers? | Rules, alerts, severities, exceptions, verification. |

`0 findings` can happen when:

- Rules failed to load.
- The scanner checked 10 out of 1,000 files.
- The CodeQL database is empty.
- ZAP requests returned `401`.
- The new report failed and the dashboard shows an old report.
- The tool worked properly and genuinely found zero issues within evaluated scope.

**The number "0" alone cannot distinguish these cases.**

### 2.1. Status Notation Principle

```text
EXECUTION: COMPLETED | FAILED | TIMEOUT | CANCELED | UNKNOWN
COVERAGE: COMPLETE_WITHIN_SCOPE | PARTIAL | NOT_EVALUATED
REPORT: VALID | MISSING | EMPTY | MALFORMED | STALE | NOT_UPLOADED
FINDINGS: VERIFIED_BLOCKER | TRIAGE_REQUIRED | NO_BLOCKER_FOUND | NOT_EVALUATED
DECISION: PASS_WITHIN_SCOPE | BLOCK | REVIEW_REQUIRED
```

This is an **illustrative internal schema**, not official enums from Semgrep, CodeQL, or ZAP.

## 3. Read Symptoms Accurately Before Clicking "Retry"

| Symptom | Primary Hypothesis | First Diagnostic Step |
|---|---|---|
| CPU ~100%, logs show progress | Heavy rule/query still running | Split phases, per-rule/query timing, CPU quota |
| CPU near 0, waiting on I/O or network | Registry/DB/API/CE/worker queue/network | Socket timeouts, DNS/TLS, dependency/server logs |
| RSS climbs to limit then process vanishes | OOM kill or runtime memory failure | Container termination reason, cgroup counters, authorized kernel logs |
| Free disk near 0 | Database/cache/logs/artifacts filled volume | `df -h`, quotas, inodes, run directory sizes |
| Many processes on same cores, all slow | Oversubscription / thrashing | Concurrency, CPU throttling, load, memory pressure |
| ZAP active scan running yet only 401/302 | Lost session/auth; queue keeps sending | `/me` auth probe, HTTP history, token TTL |
| Scanner exits 0 yet no report exists | Wrong output path, skipped report step, format error | Export logs, file existence/size/schema |
| HTML/SARIF shows yesterday's report | Stale artifact cache/dashboard | Commit SHA / run ID, file timestamps/hashes/category |
| Job canceled by hard timeout | CI controller killed process | Job timeout, last heartbeat, skipped cleanup steps |
| Scan succeeds, upload returns 403 | IAM/permissions or report backend service | Upload response, token scope, destination ACL |

**Never blindly rerun the full scan** before knowing whether the issue is resource starvation, a backend outage, or pathological code/rules. Retries can repeat the failure and add load.

## 4. Comprehensive Diagnostic Tree

```mermaid
flowchart TD
    A["Scanner missing timely result"] --> B{"Process still running?"}
    B -- "No" --> C["Exit code, OOM/kill/timeout/cancel"]
    B -- "Yes" --> D{"Progress + right target?"}
    D -- "No" --> E["Check CPU/RSS/disk/threads/network/queue"]
    D -- "Yes" --> F["Compare stage budget, coverage, latency"]
    C --> G{"Valid fresh report exists?"}
    E --> H["Distinguish waiting vs busy vs deadlock"]
    F --> I["Trim work safely or add resources"]
    H --> I
    I --> G
    G -- "No" --> J["REPORT_MISSING/INVALID/STALE"]
    G -- "Yes" --> K{"Right revision + full coverage?"}
    K -- "No" --> L["PARTIAL/NOT_COVERED"]
    K -- "Yes" --> M["Triage findings + policy"]
    J --> N["BLOCK/REVIEW, preserve evidence"]
    L --> N
    M --> O["PASS or BLOCK per findings"]
```

Crucial point: **"hung scanner" is a symptom, not a root cause**. Before adjusting timeouts, identify whether it stalled downloading dependencies, parsing, finalizing DBs, running queries, crawling, authenticating, or uploading.

## 5. Defining Slowdown Modes to Avoid Wrong Fixes

- **Slow but progressing:** processed files, query stages, HTTP requests, or queues advance steadily.
- **Starved:** process wants to run yet is throttled by CPU quota, RAM pressure, disk I/O, or network bandwidth.
- **Waiting:** process awaits an external dependency (registry, DB, API, browser, IdP).
- **Deadlock/livelock:** goroutines/threads/processes make zero forward progress; confirm via thread dumps / runtime diagnostics.
- **Infinite retry:** endlessly repeating the same failing request, logging activity without advancing state.
- **Stalled reporting:** scan finished, yet exporter/uploader hung.
- **Orphaned job:** CI controller canceled the job while child processes/containers kept running.
- **Partial completion:** some files/rules/routes finished before budget ran out.

### 5.1. Tool-Specific Progress Signals

| Tool | Good Signal | False Signal |
|---|---|---|
| Semgrep | Target/rule batches starting/finishing, file counts, timings | Wrapper printing heartbeats while parser hangs silently |
| CodeQL | Build/extraction steps or query stages/counters advancing | Database dir growing from cache while extraction missed source |
| ZAP | Spider discovery, active progress, passive queue draining, valid auth requests | Rising HTTP 401s counted as scan coverage |
| CI reporter | Upload acknowledged with matching artifact ID/size | `echo "report ready"` with no file |

## 6. Run IDs and Timestamps: Foundation of Every Investigation

Record:

```yaml
# Illustrative run manifest, not official scanner config.
scan_run:
  run_id: "DEVSECOPS-OPT-007"
  repository: "example/orders"
  revision: "<full-commit-sha>"
  environment: "isolated-ci-or-authorized-staging"
  scanner: "semgrep|codeql|zap"
  scanner_version: "<pinned>"
  policy_version: "<rule-pack-or-plan-digest>"
  input_scope_hash: "<sha256-of-approved-inventory>"
  started_at_utc: "<timestamp>"
  last_progress_at_utc: "<timestamp>"
  phase: "scanning"
  process_exit_code: "UNKNOWN"
  expected_artifacts: ["<scanner-output>", "<health-summary>"]
  status: "RUNNING"
```

Unique CI `jobId`, commit SHA, and artifact names prevent grabbing stale or cross-branch results. **Never rely solely on file modification times or upload dates to infer source revision**, as caches/mirrors can shift timestamps.

## 7. Multi-Tier Time Budgets

One structured allocation:

```text
CI job maximum (e.g. 40 minutes)
  checkout + setup             3 minutes
  dependency restore           4 minutes
  scanner preflight            2 minutes
  scanner create/scan/query   20 minutes
  report validation/upload     4 minutes
  safe cleanup/diagnostics     3 minutes
  buffer                       4 minutes
```

Durations are **exercise examples**, not universal defaults for every repo. Measure P50/P95 baselines and size to repo scale, rule packs, network, and runners.

### 7.1. Four Timeout Types That Do Not Substitute for Each Other

| Type | Behavior | Keep in Mind |
|---|---|---|
| Per-operation/rule | Caps one rule, query component, or HTTP request | Can time out partially while the job continues |
| Scanner phase | Caps extraction/crawl/active scan/reporting | Must handle incomplete state |
| Wrapper/stage | Controlled cancellation preserving logs and error reports | Must reserve budget for cleanup |
| CI hard job | CI runner/controller kills everything | **No guarantee** cleanup/artifact upload runs when killed |

**Avoid setting scanner timeouts longer than hard job timeouts.** When the controller kills a job before the scanner writes its report, missing reports are guaranteed.

### 7.2. Timeouts Are Safe Only When Status Is Tracked

If a Semgrep rule times out, a CodeQL query times out, or ZAP active scan hits its limit, that is a **coverage/analysis completeness issue** requiring explicit recording—never "all checks PASSED."

## 8. Estimating CPU/RAM Costs and Concurrency

You cannot raise `--jobs` or `--threads` indefinitely.

Suppose a runner has 4 vCPUs / 8 GiB RAM:

- Semgrep runs 4 workers, each holding AST/dataflow structures.
- CodeQL needs 4 threads plus memory-mapped files/caches.
- ZAP runs Java heap + browser inside the same pod.
- Maven/Gradle builds spawn daemons and test processes.

Running all three inside an **8 GiB** pod risks breaching the limit and hitting OOM/cgroup kills. Rough estimate:

\[
M_{\mathrm{peak}} \approx M_{\mathrm{runtime}} + M_{\mathrm{scanner}} +
M_{\mathrm{build}} + M_{\mathrm{browser}} + M_{\mathrm{cache}} + M_{\mathrm{overhead}}
\]

Do not sum peaks of phases that **do not overlap**, yet measure actual concurrent peaks. Leave **headroom** for the OS, filesystem cache, JVM heap/non-heap, sidecars, and concurrency.

### 8.1. Do Not Equate `--ram` with Container Memory Limits

CLI flags are often **soft budgets** or scoped to a single component, not guaranteed caps on total RSS. `--ram=4096` does not ensure a 4 GiB container survives alongside JDK/compilers/add-ons/browsers.

## 9. Preparing Isolated Environments for Evidence Collection

In an authorized **Linux lab runner**, safe inspection commands include:

```bash
# Status diagnostics only; makes no application changes.
date -u
uname -a
nproc
free -m
df -h
df -i
ps -eo pid,ppid,stat,etime,%cpu,%mem,rss,args --sort=-rss | head -n 25
```

Commands apply to Linux images providing those utilities; on Windows PowerShell/macOS use equivalents. **Never dump environment variables**, as they often contain secrets.

### 9.1. Containers and Cgroups

Where authorized, inspect Kubernetes Pod `OOMKilled` status, container exit reasons, limits/requests, CPU throttling, memory working set, and cgroup memory events. Read-only access on the run's namespace suffices—no `cluster-admin` needed just for logs.

### 9.2. Data Never to Collect Indiscriminately

- Heap dumps holding source code and credentials/tokens.
- Core dumps and Java thread dumps exposing class names, stacks, or request payloads.
- ZAP HTTP History carrying cookies, auth headers, and PII.
- Verbose scanner logs exposing registry URLs, internal paths, and source snippets.

Enable these artifacts **only when necessary**, behind ACLs/retention, encryption, and pre-share redaction.

## 10. Four Resource Layers to Inspect Separately

| Layer | How It Blocks Scanners | What to Observe |
|---|---|---|
| **Runner host/VM** | CPU contention, disk full, noisy neighbors | Host utilization, job concurrency |
| **Container/cgroup** | Hard memory limit, CPU quota, ephemeral storage | OOM events, throttling, restarts |
| **Runtime/VM** | Java heap/GC, OCaml/Go runtime, Node/browser memory | GC logs/heap only when needed |
| **Tool application** | Query caches, rule complexity, extractors, scan policies | Per-phase timings, skipped files, warnings |

A container marked `OOMKilled` does not automatically identify which query caused it; correlate **timestamps** with phase timings. A scanner burning "100% CPU" may be progressing healthily; distinguish real work from CPU throttling.

## 11. Disk, Inodes, and Artifacts Are Resources Too

CodeQL databases, pack caches, temporary BQRS, SARIF, ZAP sessions, and HTTP History consume substantial space. On disk exhaustion:

- `df -h` checks bytes, `df -i` checks inodes.
- CI mounts can have distinct quotas; never assume host total disk applies.
- Report exporters can fail mid-write even after scanning succeeded.
- Check whether the output path sits inside a workspace wiped by `clean`.
- Container ephemeral storage can differ from mounted volumes.
- Oversized logs can hit job limits or break artifact uploads.
- Colliding artifact names overwrite or drop fresh results.
- Multi-language CodeQL databases need space per language.

**Never delete another job's directory to free space.** Clean only verified paths belonging to the current run; never run recursive deletes against unvalidated path variables.

## 12. Analyzing Network Waits and Dependencies

Common cases:

- Semgrep waiting to fetch rules from a registry.
- CodeQL waiting on packs or Maven/Gradle dependencies.
- ZAP waiting on staging responses or IdP logins.
- CI waiting to upload SARIF to a report API.
- Broken proxies/TLS/CAs or DNS timeouts.

### 12.1. Network Checklist

1. Which endpoint/phase do tool logs show waiting?
2. Do DNS resolution and TLS chains validate?
3. Are `HTTP_PROXY`/`HTTPS_PROXY`/`NO_PROXY` set for the **right environment**?
4. Is network egress allowlisted by domain and port?
5. Are registries/services hitting outages or rate limits?
6. Are retry counts and backoffs bounded?
7. Can rule/query packs be cached/pinned to reduce network calls?
8. HTTP 401/403 indicates auth/permission failure—never solved by infinite retries.
9. Is staging instability causing active scans to pile up load?
10. Is there a hard deadline and path to finish `INCONCLUSIVE`?

Never disable TLS verification, downgrade to plain HTTP, or use admin tokens just to keep scanners running.

## 13. Semgrep: Long Scans vs Per-Rule Timeouts

From Semgrep CLI Reference:

- `--timeout`: **max time per rule per file**, in seconds—not total wall-clock scan timeout.
- `--timeout-threshold`: number of rule timeouts on a single file before Semgrep skips that file, creating a **coverage gap**.
- `--max-memory`: memory budget in MiB for phases like interfile preprocessing or single-file rule execution—**does not** cap total CI container RSS.
- `--jobs`: parallelism level; higher values aren't always faster and raise CPU/RAM pressure.
- `--max-target-bytes`: skips files above threshold, cutting cost while potentially **missing critical source**.
- `--interfile-timeout`: separate cap for interfile analysis; check your edition and engine.

Source: [Semgrep CLI reference](https://semgrep.dev/docs/cli-reference).

### 13.1. Resource-Bounded Semgrep Job Example

```bash
# Linux lab example; .semgrep/rules.yml must exist and be reviewed.
# Create a dedicated output folder; never share paths across runs.
mkdir -p artifacts

semgrep scan \
  --config .semgrep/rules.yml \
  --jobs 2 \
  --timeout 10 \
  --timeout-threshold 3 \
  --max-memory 3072 \
  --sarif-output artifacts/semgrep.sarif \
  .
```

**Do not copy these numbers as universal defaults.** `3072` is a MiB scanner option budget, and `10` is seconds per rule per file—not a 10-second total scan timeout. Measure P95, inspect skipped files/rules, and check version/engine behavior via `semgrep scan --help` on your installed release.

### 13.2. Semgrep `scan` Differs from `ci`

Per Semgrep docs, `semgrep scan` by default **does not necessarily exit non-zero on findings**, whereas `semgrep ci` integrates with CI policies/context and uses different exit semantics. `--error` on `semgrep scan` fails on findings; separate **scanner runtime errors** from **finding policies**.

Never swap `semgrep ci` for `semgrep scan` just to make a job green if policy requires diff-aware scans, org rulesets, licenses/engines, or uploads; verify command differences per your organization.

## 14. Semgrep: Common Causes of "Hung" Scans

| Symptom | Likely Cause | Safe Isolation |
|---|---|---|
| One huge file takes forever | File size / AST / dataflow complexity | Check target list/timings, test isolated file in lab |
| Multiple rule timeouts on a file | Complex pattern/taint rules | Identify rule IDs, test corpus, tune rule |
| Sudden RAM spike | Concurrency / interfile memory | Lower `--jobs`, monitor RSS and scan durations |
| Config unreachable | Registry/network/permissions | Pin reviewed local rule pack |
| "Scan complete" with few files | Ignore rules, `max-target-bytes` | Diff expected file manifest vs scanned files |
| One subproject scans slowly | Targeting, monorepo layout | Scope explicitly, split jobs per service |
| SARIF output missing | Process kill, output path, serialization error | Inspect exit status, directory, file size/schema |
| Findings drop to 0 after ignore edit | Coverage narrowed | Diff policy/ignore files and baseline controls |

### 14.1. Never Fix Long Runtimes with Broad Ignores

If `src/payment/**` slows scanning, adding it to `.semgrepignore` speeds up CI at the price of **blinding coverage on security-critical code**. Diagnose root causes and require an owner-approved, TTL-bound exception with compensating controls if PR budgets genuinely cannot fit it.

## 15. Semgrep Target Inventories and Skip Reasons

Suppose a run reports:

```text
Expected primary source files: 800
Observed by Semgrep scanning stage: 710
Skipped because target too large: 20
Skipped because file/rule timeouts: 15
Excluded by policy/ignore and other reasons: 55
Detected High alerts: 0
```

Simplified file coverage, **provided file sets are non-overlapping and counts verified**, is:

\[
Coverage_{\text{file}} = 710/800 = 88.75\%.
\]

**"0 High alerts" says nothing about the missing 90 files.** Specifically inspect critical files like auth middleware, payment handlers, RBAC validators, serializers, and API gateways. Missing even 1 critical file can fail a gate despite ~99% file coverage.

### 15.1. How to Optimize Safely

- Trim duplicate, generated, or vendored files strictly under **approved policy**.
- Pin rules and run only language-applicable rules.
- Split fast PR scans from main/nightly full scans, **declaring distinct scopes**.
- Simplify rules lacking need for heavy lookahead/taint if precision holds.
- Benchmark worker-count changes across multiple runs rather than once.
- Never suppress warnings/timeouts to claim "full coverage."

## 16. CodeQL: Separate Database Creation from Query Execution

CodeQL stages:

```mermaid
flowchart LR
    A["Checkout + toolchain"] --> B["Build/extractor"]
    B --> C[("CodeQL database")]
    C --> D["Pack resolution / query compile"]
    D --> E["Query evaluation"]
    E --> F["SARIF interpretation/export"]
    F --> G["Upload/report"]
```

**A slow step in B** cannot be cured by lowering query timeouts in E. **An incomplete database** cannot be cured by raising query `--threads`. A clean CLI exit with missing SARIF may live in F/G, not B.

### 16.1. Phase-by-Phase Diagnostics

| Phase | Signals | What to Check |
|---|---|---|
| Checkout/SDK | Downloads, build tool version, source paths | Network, auth registry, disk, JDK/toolchain |
| Build/extract | Compiler invocations, tasks, observed code files | Cache, remote/container tracing, source roots |
| DB finalize | DB size, import logs | Disk, I/O, RAM, source extraction errors |
| Query pack | Pack resolve/download/version | Pack source/license/network |
| Query evaluation | Query names, cache, evaluator progress | Threads/RAM, expensive rules, per-query timeouts |
| SARIF/report | Output file, version/schema/category | Paths, permissions, export errors / upload IAM |

## 17. CodeQL: Understanding `--ram`, `--threads`, and `--timeout`

Per the CodeQL CLI manual:

- `database analyze --threads=<num>`: query execution threads; default is typically 1, while `0` spawns one per available core. Oversubscription strains RAM/GC/I/O.
- `--ram=<MB>`: **best-effort** memory budget for the query evaluator. Memory-mapped data and co-located processes can still push total RSS/cgroup past limits.
- `database analyze --timeout=<seconds>`: timeout for **individual evaluation components inside the query evaluator**, **not a wall-clock deadline for the whole scan/job**.
- `--max-disk-cache=<MB>`: disk budget for intermediate caches; tuning affects I/O and disk usage.
- `--logdir=<dir>` and `--verbosity`: aid version-appropriate troubleshooting; secure logs carefully.

Source: [CodeQL CLI — database analyze](https://docs.github.com/en/code-security/reference/code-scanning/codeql/codeql-cli-manual/database-analyze).

### 17.1. Lab-Bounded Example

```bash
# CodeQL database created/finalized previously; output dir must exist.
mkdir -p artifacts/codeql

codeql database analyze ./codeql-dbs/java \
  codeql/java-queries \
  --format=sarif-latest \
  --output=artifacts/codeql/java.sarif \
  --threads=2 \
  --ram=4096 \
  --timeout=120 \
  --sarif-category=java
```

This command is **illustrative**; `codeql/java-queries` must resolve and CLI licensing/entitlements must apply. `120` seconds **does not** cap the whole job at 2 minutes. Enforce separate CI job timeouts for total runtime control.

## 18. CodeQL: When Database Creation Hangs or Misses Code

Common culprits:

- Gradle/Maven dependency resolution stalled.
- Compilers ran outside CodeQL tracing (remote builds/Docker).
- Wrong source root, missing modules, or Kotlin dropped under Java `none` mode.
- Build caches prevented compilers from executing.
- Disk filled up during DB creation/finalization.
- Generated code didn't run or build targets were skipped.
- Incompatible toolchain / CodeQL version.
- Multiple databases collided on a shared temp folder/path.
- CI canceled between extraction and finalization.

### 18.1. What Never to Do

- Never assume "DB directory exists" equals complete extraction.
- Never call an empty database "no vulnerabilities."
- Never disable compiled-language extraction just to get a green run.
- Never substitute a prior commit's database for the current revision.
- Never use `--skip-empty` or error suppression to hide missing code.

### 18.2. Proper Retesting

Create a **fresh DB at a nonexistent path** on a clean checkout/runner, run the proper build under tracing, verify module/source coverage, and only then run queries. Databases and queries can expose sensitive source—store them as restricted artifacts.

## 19. CodeQL: Why Do Queries Run Slowly?

Possible causes:

- Large repo-wide dataflow across many method boundaries.
- A query or custom model with explosive path counts.
- Unpinned query pack versions shifting behavior.
- Databases cluttered with unnecessary generated/vendor code.
- Query disk cache starved, causing I/O bottlenecks.
- Low RAM causing swapping, or high RSS triggering container OOMs.
- Too many threads under tight cgroup CPU quotas.
- Evaluator still compiling/downloading packs rather than running queries.
- Partial query timeouts leaving pipelines struggling to interpret results.

### 19.1. Controlled Debugging

1. Record query pack/version and DB metadata/commit.
2. Enable `--verbosity=progress++` in the lab when needed.
3. Identify which queries dominate wall time/CPU/RAM.
4. Compare against baseline and a minimal pack (**never used to certify releases**).
5. Raise RAM/cache only when hardware capacity and policy allow.
6. Lower threads under CPU quota or memory pressure.
7. Split analysis by language/service if critical cross-paths remain intact.
8. Confirm complete SARIF generation with zero query errors.
9. Run regression corpora after every rule/config edit.
10. Never swap a tiny query suite for the full suite while claiming "full security scan."

## 20. Multi-Language CodeQL: Reports Can Overwrite Each Other

Suppose a repository has Java/Kotlin and JS/TS. Uploading two SARIF files for the same commit **without distinct categories** can cause code-scanning backends to treat them as the same analysis and **overwrite/supersede** one another.

GitHub Docs advise setting `--sarif-category` when running multiple CodeQL databases on the same codebase/revision:

```bash
# Illustrative category usage; requires matching packs/DBs.
codeql database analyze ./db/java codeql/java-queries \
  --format=sarif-latest \
  --output=artifacts/codeql/java.sarif \
  --sarif-category=java

codeql database analyze ./db/js codeql/javascript-queries \
  --format=sarif-latest \
  --output=artifacts/codeql/javascript.sarif \
  --sarif-category=javascript
```

**Do not assume a report is missing simply because one dashboard tab looks empty.** Inspect local output, upload responses, platform deduplication/categories, commit SHAs, and viewing permissions separately.

Source: [CodeQL analysis and SARIF category](https://docs.github.com/en/code-security/tutorials/customize-code-scanning/analyze-code).

## 21. ZAP: Slow Crawls vs Slow Active Scans vs Passive Queues

Because ZAP is DAST, most runtime often sits **in the application and network**, not scanner CPU:

- Traditional/Client Spider traversing many pages/JS states.
- Browser workers loading heavy assets slowly.
- Overly broad Context regex wandering into unintended paths.
- Active Scan spraying payloads across many parameters/rules.
- WAFs/rate limiters returning 429s or introducing delays.
- Expired auth sessions producing floods of 401/302/login HTML.
- Passive Scanner queues growing faster than messages drain.
- API imports lacking valid parameter values causing 404/retry loops.
- Huge reports embedding entire HTTP message payloads.
- Browser/Java processes hitting memory or ephemeral disk limits.

### 21.1. Healthy Progress Signals

| Phase | Healthy Progress | Red Flag |
|---|---|---|
| Import/discovery | API operations/templates match spec | 10,000 out-of-scope URLs added |
| Auth smoke | `/me` returns exact user/role; negative denied | All APIs 401 or 200 HTML login |
| Spider | Relevant new endpoints found; crawl bounded | Infinite query-param loops |
| Active Scan | Rule/percentage progress, target healthy | Overload causing sustained 429/5xx |
| Passive Scan | Queue drains to 0 before reporting | Report generated with large backlog |
| Reporting | JSON/HTML written and verified | Empty file or zero alerts from aborted scan |

## 22. ZAP Automation Framework Uses Different Time Units

Per ZAP documentation:

| Option | Unit | Meaning |
|---|---|---|
| `env.parameters.maxDuration` | **Seconds** | Overall automation plan budget, default 0 (unlimited). |
| `passiveScan-wait.parameters.maxDuration` | **Minutes** | Passive queue wait budget, default 0 (unlimited). |
| `activeScan.parameters.maxScanDurationInMins` | **Minutes** | Active scan cap, default 0. |
| `activeScan.parameters.maxRuleDurationInMins` | **Minutes** | Single active rule cap, default 0. |
| `activeScan.parameters.delayInMs` | **Milliseconds** | Inter-request delay reducing target load. |
| `CI job timeout-minutes` | **Minutes** | Runner/controller deadline, independent of ZAP plan. |

**Common operational mistake:** writing `maxDuration: 600` inside `passiveScan-wait` thinking it is 600 seconds when it means **600 minutes**. Or setting global `maxDuration: 30` expecting 30 minutes when it stops at 30 seconds.

Sources: [ZAP Automation Framework Environment](https://www.zaproxy.org/docs/desktop/addons/automation-framework/environment/), [passiveScan-wait](https://www.zaproxy.org/docs/desktop/addons/automation-framework/job-pscanwait/), [activeScan](https://www.zaproxy.org/docs/desktop/addons/automation-framework/job-ascan/).

## 23. Example Time-Bounded and Scoped ZAP Plan

Below is a **learning template** targeting an authorized, public, read-only endpoint; **no active scan**:

```yaml
env:
  contexts:
    - name: "authorized-staging"
      urls:
        - "https://staging.example.test"
      includePaths:
        - "https://staging\\.example\\.test/api/health.*"
  parameters:
    failOnError: true
    failOnWarning: false
    continueOnFailure: false
    progressToStdout: true
    maxDuration: 1200  # seconds: overall plan 20-minute budget

jobs:
  - type: passiveScan-config
    parameters:
      scanOnlyInScope: true

  - type: requestor
    requests:
      - name: "Health read-only check"
        url: "https://staging.example.test/api/health"
        method: "GET"
        responseCode: 200

  - type: passiveScan-wait
    parameters:
      maxDuration: 5    # minutes, not seconds

  - type: exitStatus
    parameters:
      errorLevel: High
      warnLevel: Medium
```

**There is no report job yet**, so this YAML does not emit HTML/JSON reports on its own. It illustrates deadlines, structure, and exit statuses. Validate YAML with `-autocheck` against your ZAP/Automation add-on version and run only against authorized hosts.

### 23.1. A Crucial Caveat

`env.parameters.maxDuration=1200` does not guarantee the scanner finishes exporting reports at 1,200 seconds. When a plan halts or cancels, downstream jobs may skip or emit no files. Add an **external report/health validator** and resilient evidence storage rather than trusting exit codes alone.

## 24. ZAP Active Scan: Controlling Impact and Timeouts

If the system owner **approved active scanning in a sandbox**, constrain settings explicitly:

```yaml
# Illustrative fragment; DO NOT paste into the plan above and run blindly.
jobs:
  - type: activeScan
    parameters:
      context: "authorized-staging"
      user: "authorized-test-user"
      url: "https://staging.example.test/api/fixtures/"
      maxRuleDurationInMins: 2
      maxScanDurationInMins: 10
      delayInMs: 200
```

- `user` must exist in the Context with verified auth, test fixtures, and cleanup.
- `url` must belong to the reviewed allowlist/Context.
- Rule/scan duration caps can leave the scan **partial**.
- Setting `delayInMs` slows scanning while cutting target impact; track rates and 429/5xxs.
- Active scans send payloads risking side effects; exclude payment/email/delete endpoints absent explicit approval.
- Never alter WAF/DoS rate limits just to force more requests through.

## 25. ZAP Passive Queue: Why Reports Exist Yet Lack Alerts

Passive scanning runs asynchronously over ZAP-captured messages. A pipeline ordered:

```text
spider -> requestor -> report -> passiveScan-wait
```

has the wrong sequence: the report exports **before** the passive queue finishes. Proper ordering:

```text
import/crawl/requestor -> passiveScan-wait -> evaluate -> report -> exitStatus
```

If additional traffic arrives after passive wait, the queue fills again; wait again before finalizing reports. Because `passiveScan-wait` can time out before draining to 0, gates must verify **both job outcome and queue evidence**.

Sources: [ZAP passive scanner](https://www.zaproxy.org/docs/desktop/addons/passive-scanner/), [ZAP passiveScan-wait](https://www.zaproxy.org/docs/desktop/addons/automation-framework/job-pscanwait/).

## 26. ZAP Job Exit Status Is Not Report Completeness

Running ZAP Automation Framework with `-cmd -autorun` typically exits:

- `0`: plan had no configured errors/warnings.
- `1`: errors occurred.
- `2`: warnings occurred.

The `exitStatus` job can customize exit codes and alert thresholds. **Never hardcode "exit 2 = Medium vulnerability"** without reading the `exitStatus` configuration.

Sources: [ZAP Automation Framework](https://www.zaproxy.org/docs/desktop/addons/automation-framework/), [exitStatus job](https://www.zaproxy.org/docs/desktop/addons/automation-framework/job-exitstatus/).

### 26.1. A Zero-Alert Report Can Still Lack Coverage

Example:

```text
Expected authenticated API operation-role cases: 40
Observed valid authenticated responses: 11
Unexpected 401 or login-HTML: 24
Missing/not requested: 5
ZAP High alerts: 0
```

Only `11/40=27.5%` cases verified in this example. Status must be `AUTH_NOT_READY + REQUIRED_COVERAGE_MISSING`, never DAST PASS.

## 27. Do Not Confuse a Hung ZAP Browser with a Hung Server

A Client Spider can stall due to:

- Browser process OOM.
- Headless Chrome/WebDriver version mismatch.
- CSP/SSO/redirect loops.
- JS apps running infinite animations/loading spinners.
- Untrusted browser proxy certificates.
- WebSocket/realtime traffic confusing idle detection.
- Uncleaned browser tabs/contexts.
- Unreachable IdP/callback or asset URLs.

### 27.1. Lightweight Triage First

- Check browser/container logs and versions.
- Probe the staging API directly with an authorized test identity.
- Inspect status codes, Content-Types, redirect chains, and ZAP History.
- Lower browser concurrency, enforce navigation timeouts, tighten crawl scope.
- Fix login fixtures/verification rather than bumping sleeps blindly.
- On browser OOMs, separate browser workers from the ZAP Java process or add controlled memory.

## 28. ZAP Optimization Must Treat Target Health as a Constraint

DAST sends traffic to a live application. Slow scans can result from:

1. Overloaded scanner.
2. Slow staging API.
3. Gateway/WAF throttling.
4. Flaky network/IdP.
5. Active scan breaking the target and growing queues.

If `429`, `503`, and API latency climb right as scanning starts, **never raise threads to finish faster**. Cut concurrency, halt jobs breaching approved caps, alert on-call, and protect the target. When blocked by a WAF, report `NOT_COVERED/EDGE_BLOCKED`, never "no vulnerability."

## 29. Diagnostic Sequence for "Missing Reports"

```mermaid
flowchart TD
    A["Report expected but absent"] --> B{"Scan process completed?"}
    B -- "No" --> C["TIMEOUT/OOM/CANCEL/CRASH"]
    B -- "Yes" --> D{"Report export executed?"}
    D -- "No" --> E["Skipped job/condition/plan order"]
    D -- "Yes" --> F{"File exists and nonempty?"}
    F -- "No" --> G["Wrong path/disk/permission/export failure"]
    F -- "Yes" --> H{"Format/schema and run identity valid?"}
    H -- "No" --> I["MALFORMED/STALE/WRONG_RUN"]
    H -- "Yes" --> J{"Upload acknowledged?"}
    J -- "No" --> K["UPLOAD_FAILED/IAM/network"]
    J -- "Yes" --> L["VALID_REPORT; verify coverage"]
```

**Never fabricate an empty report just to clear a pipeline gate.** If reports are missing, record the missing state and preserve run logs/manifests.

## 30. Distinguishing Types of "Missing Report"

| Status | Example | Action |
|---|---|---|
| `MISSING` | No file at expected path | Check exporter/path/timeout |
| `ZERO_BYTE` | File created yet never finished writing | Do not parse; check disk/kills |
| `MALFORMED` | Truncated JSON/SARIF | Never upload as valid result |
| `WRONG_FORMAT` | HTML renamed `.sarif` | Validate content schema |
| `STALE` | File from an earlier commit | Check run ID, SHA, artifact source |
| `PARTIAL` | Some languages/jobs unfinished | Record missing coverage; never auto-PASS |
| `VALID_LOCAL_UPLOAD_FAILED` | File valid, server returned 403 | Fix IAM/reporting; preserve findings |
| `VALID_UPLOADED_WRONG_CATEGORY` | CodeQL Java superseded JS | Fix category/correlation |
| `VALID_ZERO_FINDINGS` | Schema-valid file, full scope, `results: []` | Likely clean within evaluated scope |

A **valid JSON/SARIF with 0 findings** is completely different from a **missing or zero-byte file**.

## 31. Report Files Need Explicit Commit/Publish Semantics

Designing a *trusted reporting wrapper*:

```text
1. Allocate unique run directory.
2. Write scan logs and temp report.
3. Confirm scanner exited and phase completed.
4. Validate temp report schema + required metadata.
5. Compare source revision, tool version and scope.
6. Atomically rename temp report to final (same filesystem).
7. Hash and write immutable run manifest.
8. Upload final report with restricted access.
9. Verify upload receipt/artifact id.
10. Decide release policy only after required checks.
```

### 31.1. Why Use Temp Files and Atomic Renames?

If a scanner/runner is killed mid-write to `results.sarif`, downstream consumers can read a **half-written** file. Writing `results.sarif.partial` and renaming only once validation passes prevents partial reads. Atomic renames hold per filesystem semantics—they do not protect uploads/publishing and **cannot** save files if a hard kill hits before finalization.

## 32. Verifying Minimum SARIF Structure

SARIF 2.1.0 typically includes `version`, `runs`, `tool.driver`, and `results` per run. If `results: []` in a valid run, that indicates **0 findings**—which still doesn't prove coverage on its own.

Example:

```json
{
  "version": "2.1.0",
  "runs": [
    {
      "tool": {
        "driver": { "name": "Semgrep", "version": "pinned-version" }
      },
      "results": []
    }
  ]
}
```

This is an **illustrative schema fragment**, not a complete SARIF file; production validators should check against the full SARIF schema and uploader/platform requirements. Never trust a `.sarif` file merely because it contains the string `results`.

### 32.1. Non-Schema Attributes to Verify

- Matching run ID, commit SHA, and repo.
- Tool name/version and rule/query pack digests.
- Expected languages/modules/paths.
- Passing stage execution/coverage.
- Matching SARIF category when multiple runs exist.
- Not a stale artifact pulled from cache.
- Zero suppressed errors from scanner steps.

## 33. HTML Reports Help Humans, Not Machine Gates

HTML/PDF reports read nicely yet are hard to verify reliably:

- Did template rendering crash midway?
- Only the header rendered, missing the findings table?
- External asset links blocked offline?
- Credentials/HTTP evidence needing redaction?
- Template version altered formatting?
- HTML generated before the passive queue finished?

**Feed machine-readable SARIF/JSON/XML plus health manifests** to policy evaluators; keep HTML for human triage. Never write gates that `grep` HTML for `"No High"`.

## 34. Recovering Logs/Artifacts When Steps Fail

Two opposing pitfalls:

1. **Uploading only on PASS:** loses logs right when debugging is needed.
2. **Always uploading raw artifacts uncontrolled:** leaks source code, access tokens, and ZAP cookies.

Solution: build a **redacted diagnostic bundle** recording run ID, tool version, scan phase, exit codes, resource telemetry, report status, and last progress, behind strict ACLs, short retention, and checksums.

### 34.1. GitHub Actions

`if: always()` lets an upload step run **after a prior step fails** in the job, yet **does not guarantee execution on hard timeouts/cancellations, host crashes, or process kills**. With `actions/upload-artifact@v4`, `if-no-files-found: error` catches missing files when the upload step runs.

### 34.2. GitLab CI/CD

Per GitLab Docs, `artifacts:when: always` uploads artifacts on job failure, **yet is not guaranteed when jobs time out**. Report artifacts follow separate rules under `artifacts:reports`. Never assume artifact upload succeeded merely because the scan job ended.

Sources: [GitLab CI YAML](https://docs.gitlab.com/ci/yaml/), [Job artifacts](https://docs.gitlab.com/ci/jobs/job_artifacts/).

## 35. GitHub Actions Pattern: Preserve Logs Without Hiding Failures

This sample runs a **Semgrep scan on lab code** while separating machine reports from exit status. Action tags are illustrative; production should pin reviewed commit SHAs and image/CLI versions. The repo needs reviewed rule files; do not copy-paste blindly into arbitrary environments.

```yaml
name: Semgrep health and results
on:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  semgrep:
    runs-on: ubuntu-latest
    timeout-minutes: 30
    steps:
      - uses: actions/checkout@v4

      - name: Set up isolated scanner
        run: |
          # Pin/install Semgrep version in approved environment.
          semgrep --version
          mkdir -p artifacts

      - name: Run Semgrep with bounded scan options
        id: scan
        shell: bash
        run: |
          set +e
          semgrep scan \
            --config .semgrep/rules.yml \
            --jobs 2 --timeout 10 --timeout-threshold 3 \
            --max-memory 3072 \
            --sarif-output artifacts/semgrep.sarif .
          rc=$?
          printf '%s\n' "$rc" > artifacts/semgrep.exit-code
          exit "$rc"

      - name: Upload sanitized diagnostics
        if: ${{ always() }}
        uses: actions/upload-artifact@v4
        with:
          name: semgrep-diagnostics-${{ github.run_id }}
          path: |
            artifacts/semgrep.exit-code
            artifacts/semgrep.sarif
          if-no-files-found: error
          retention-days: 3
```

### 35.1. Pattern Limitations

- `set +e` captures the exit code while `exit "$rc"` **preserves the failure**.
- If the scanner is killed or the step times out, `semgrep.exit-code` might never be written.
- `always()` cannot guarantee rescue on hard job kills.
- SARIF can carry source snippets; **never upload publicly**; enforce private repo/artifact ACLs.
- No schema/correlation/coverage evaluator is wired here; production release gates need an independent validator stage.
- Semgrep isn't installed in this snippet; supply an approved pinned image/environment.
- Exits solely by Semgrep CLI semantics; enforce finding policies and skip/warning checks separately.
- `upload-artifact` succeeding does not turn a failed scan into PASS; conversely, upload failures may require their own reporting gate.

### 35.2. Never Mask Gates with Fake Exits

```bash
# ANTI-PATTERN: throws away failure state.
semgrep scan --config .semgrep/rules.yml . || true
echo "No alerts, passed"
```

Distinguish "collecting artifacts after failure" from "forcing failures to exit 0."

## 36. GitLab CI/CD: Preserving Evidence on Job Failure

Educational fragment:

```yaml
semgrep_sast:
  stage: security
  image: registry.example.test/scanners/semgrep:<approved-digest>
  timeout: 25 minutes
  script:
    - mkdir -p artifacts
    - semgrep scan --config .semgrep/rules.yml --sarif-output artifacts/semgrep.sarif .
  artifacts:
    when: always
    paths:
      - artifacts/
    expire_in: 3 days
  allow_failure: false
```

**Note:** image URL is a placeholder and must be replaced; GitLab runners/configs may enforce different timeout caps. `when: always` helps collect artifacts on job failure under certain conditions, **yet cannot rescue unflushed files on hard timeouts**. For those cases, use authorized CI log streaming/monitoring and emit diagnostics per phase.

## 37. Safely Stopping a Hung Scanner

Not all tools expose identical cancellation APIs. General procedure:

1. Verify the exact **run ID and PID/container/job** belonging to the stalled scanner.
2. Check for active network/target side effects in flight.
3. If the tool supports a **graceful stop** or Automation Framework stop plan, use the official API.
4. Wait briefly within bounds for logs/reports to flush and requests to cease.
5. Record `CANCELED/INCOMPLETE`, never PASS.
6. If force killing, terminate **only the exact run's process group/container** via the CI controller; never kill another job's scanner.
7. Gather available logs and redacted diagnostics.
8. Clean up provisioned test fixtures/credentials/network rules.
9. Check target health and any remaining background queues.
10. Open an incident and check retry policy.

### 37.1. SIGTERM vs Hard Kill

Applications can trap `SIGTERM` to clean up, whereas `SIGKILL`/OOM kills **skip** `finally`/`atexit`/`trap`. Never assume shell wrapper traps save artifacts after hard kills. Implement **periodic/streaming evidence** or backend recorders per policy if post-hard-kill forensics are essential.

## 38. Bounded Retries—Never Retry Until "Green"

| Error Class | Retryable? | Rationale |
|---|---|---|
| Transient registry timeout / HTTP 503 | Yes, with backoff/jitter and cap | Temporary infra glitch |
| Invalid TLS certificate | Never infinitely | Trust chain needs fixing |
| IAM 401/403 | Usually no; fix permissions/credentials | Not transient by default |
| Repeated Semgrep rule timeout | Needs isolation/tuning | Identical retries repeat the timeout |
| CodeQL OOM kill | Only after adjusting resources/threads/DB plan | Same config will OOM again |
| ZAP target 429 | Stop/throttle, obey rate limits | Immediate retries pile pressure onto target |
| ZAP session expired | Re-login/verify test user then retry missed scope | Retrying with stale token fails |
| Report upload 5xx | Bounded retry on valid artifact | No need to rerun scanner if file/commit match |
| Quality policy High finding | Never retry to erase findings | Requires triage/remediation/waiver |
| Server quota exceeded | Inspect quota/concurrency; avoid scan floods | Protects shared services |

## 39. Budgets and Fairness When Teams Share Runners

When 20 repositories run full CodeQL + DAST nightly simultaneously:

- Memory spikes cause random job OOMs.
- Shared disk caches balloon unchecked.
- ZAP staging targets get hit concurrently → 429/503s.
- Simultaneous registry/query pack downloads choke networks.
- Huge projects monopolize runners, starving small PRs.
- Mass simultaneous retries after an outage create a **thundering herd**.

Mitigations: per-team/target concurrency caps, queue prioritization, staggered schedules, pinned caches with trust boundaries, per-scan budgets, canceling superseded PR runs (without breaking audits), pairing differential scans with scheduled full scans, and dashboards displaying `NOT_COVERED` whenever checks didn't run.

## 40. Operational KPIs: What to Measure for Responsible Optimization

| KPI | Formula / Source | Meaning |
|---|---|---|
| Scan success rate | Completed / attempted with expected health | Never count skipped/partial as completed |
| P50/P95 duration | Tracked per scanner and phase | Exposes tail latency, not just averages |
| OOM incidents | OOM kills / scan attempts | Segmented by language/tool/runner |
| Timeout rate | Timeouts / runs, split per-rule/query/job | Avoid lumping all timeouts together |
| Required source coverage | Verified files/modules / expected inventory | SAST, emphasizing critical code |
| Required API coverage | Verified operation-role cases / expected | DAST, requiring valid auth |
| Report availability | Valid fresh reports / required runs | Separates missing/stale/upload failures |
| Time to diagnose | Incident opened → root cause verified | Measures runbook/evidence quality |
| Resource cost | vCPU-minutes, GiB-minutes, storage/network | Weighed against benefit/coverage |
| Retry amplification | Total attempts per logical scan | Spots wasteful retry loops |

### 40.1. KPI Calculation Example

A week has 100 required scan runs:

```text
82 complete + valid report + coverage met
8 OOM/timeout
5 report missing or upload failure
5 incomplete coverage despite process completed
```

**Trusted completion rate = 82/100 = 82%.** Counting the 5 incomplete-coverage runs as "pass" inflates KPIs artificially. Track infrastructure errors, scope gaps, and findings separately.

## 41. Case Study A — Semgrep "Stalls" on Large Files and Heavy Rules

### 41.1. Hypothetical Log

```text
Run: SEMGREP-007A
Time: 00:00 rule loading complete
Time: 00:02 scanning 700 targets
Time: 00:10 target generated/schema.generated.ts very large
Time: 00:14 multiple rule timeouts on the same file
Time: 00:15 file skipped after timeout threshold
Result: 0 High alerts, exit 0
```

### 41.2. Investigation

1. Compare expected source inventory against skipped files.
2. Check `--timeout`/`--timeout-threshold` and engine version.
3. Determine whether the generated file holds security logic or pure boilerplate.
4. Benchmark suspect rules on a small corpus to spot backtracking/taint explosions.
5. Lower concurrency if memory pressure contributed.
6. Exclude files only with approval and compensating coverage.
7. Run known-positive tests on the same file class.
8. Report `PARTIAL_COVERAGE` if critical files were skipped.

**Lesson:** Process exit code 0 never proves every rule and file ran completely.

## 42. Case Study B — CodeQL Creates DB Yet Queries OOM

```text
Run: CODEQL-007B
DB creation: completed; expected Java files seen
Query start: 10:00
Memory grows: 3.2 GiB -> 5.8 GiB
Container memory limit: 6 GiB
10:21: container OOMKilled
SARIF: missing
Dashboard: old results from prior commit
```

### 42.1. Remediation

- Verify `OOMKilled` from container status, not exit code alone.
- Compare query pack/version, DB size, and disk cache.
- Lower `--threads` and size `--ram` leaving headroom for runtime/memory maps.
- If more RAM is truly needed, move to a larger runner while tracking cost.
- Splitting analysis per language/service can cut peak RAM **without dropping source**.
- Remember `--timeout` scopes query evaluation components, not overall job runtime.
- Upload SARIF only once validators confirm it matches the fresh run.
- Never let stale dashboard results certify pending releases.

## 43. Case Study C — ZAP Scans for an Hour Yet Only Hits 401s

```text
Run: ZAP-007C
API expected operations: 60
Observed HTTP requests: 800
Expected valid authenticated cases: 60
Verified cases: 12
Unexpected 401/302/HTML login fallbacks: 48
Passive queue: 900 messages
Job hard timeout: reached
HTML report: not created
```

### 43.1. Investigation

1. Check the auth verification endpoint / test user.
2. Pinpoint when the token expired and login dropped.
3. Inspect ZAP Context/session management and refresh/re-login setup.
4. Inspect spider scope, active jobs/rates, and target health.
5. Wait on the passive queue in **minutes**, not seconds.
6. Partition scans into auth-valid phases/fixtures.
7. Never count 800 raw requests as 800 valid security checks.
8. Record `AUTH_NOT_READY + COVERAGE_MISSING + TIMEOUT + REPORT_MISSING`.

## 44. Case Study D — GitLab Reports "Job Failed" and Artifacts Never Arrive

A scanner runs nearly to the job timeout. The CI controller kills the job, stopping the container before the report flushes. GitLab `artifacts:when: always` was configured, yet no files uploaded.

**Explanation:** `when: always` does not guarantee artifact uploads when a job **times out**. Next time:

- Lower scanner deadlines to leave buffer for export and cleanup.
- Stream logs and run health to an authorized system before hard deadlines.
- Emit safe phase checkpoints/markers—**without** treating partial reports as final.
- Monitor OOM/CPU/disk to separate root causes.
- Cap log volume and enforce redaction.
- Build rescue steps/jobs while execution still lives rather than expecting data rescue post-hard-kill.

## 45. Exercise A — Classifying Symptoms

| ID | Signal | Identify Failure Layer and Gate |
|---|---|---|
| A01 | Semgrep times out 3 rules on one critical file | Partial coverage; review/block |
| A02 | CodeQL DB complete, SARIF upload gets 403 | Reporting IAM failure; retain findings |
| A03 | CodeQL `--timeout=120` yet query runs >5 minutes | Per-component timeout, not wall-clock |
| A04 | ZAP passive queue has 400 items yet report exported | Incomplete passive scan |
| A05 | ZAP gets 401 for user logged in at scan start | Auth/session failure; API uncovered |
| A06 | GitLab job times out; `when: always` artifacts missing | Hard timeout; upload not guaranteed |
| A07 | Valid Semgrep SARIF, 0 results, all required files verified | Likely clean within declared scope |
| A08 | Fresh report is 0 bytes; old dashboard shows 2 alerts | Missing/malformed current report, stale UI |
| A09 | Scanner hits registry 5xx, retries 50 times unbounded | Network/backoff failure; stop and classify |
| A10 | ZAP hits sustained 429s after raising threads | Target load/rate limit; throttle/halt scan |

### 45.1. Hint

Check all four axes—**execution/coverage/report/findings**—for every case. Consider PASS only when the first three hold and finding policy shows no blockers.

## 46. Exercise B — Computing Resource Budgets

Suppose a runner has 8 GiB RAM and 4 vCPUs; estimated peaks:

```text
JVM/ZAP/browser peak:     4.2 GiB
CodeQL query peak:       3.5 GiB
Semgrep peak:            2.0 GiB
Sidecars/OS/cache:       1.0 GiB
```

**Tasks:**

1. Calculate peak RAM **if all three run concurrently**.
2. Determine whether it breaches the 8 GiB limit.
3. Propose job/runner separation or sequencing.
4. Explain why `--ram=4096` does not fully protect a 4 GiB container.
5. What must you measure when increasing Semgrep `--jobs`?
6. What buffer is needed for artifact writing and JVM heap/native overhead?
7. During an OOM, what happens to SARIF?
8. Give an example of setting scanner deadlines inside job timeouts.
9. How do you cut memory usage without sacrificing coverage?
10. Design KPIs tracking P95 and OOM rates.

### 46.1. Guided Answer

\[
M_{\mathrm{concurrent}} = 4.2+3.5+2.0+1.0=10.7\ \mathrm{GiB}.
\]

Concurrent peaks exceed 8 GiB by roughly **2.7 GiB**, before transient spikes. Separate jobs/runners or avoid overlapping runs, and measure actual peaks rather than dropping security-critical scope.

## 47. Exercise C — Real vs Fake Zero-Finding Reports

Three artifacts:

```text
Report X:
  size: 0 bytes
  job: OOMKilled
  dashboard: "0 alerts" from older commit

Report Y:
  SARIF valid with results []
  scanner: exit 0
  required source inventory: only 40/100 files observed

Report Z:
  SARIF valid with results []
  scanner: exit 0
  critical source coverage: verified 100/100
  known-positive/negative controls: passed
  uploaded: new commit/category verified
```

Classifications:

- X: `MISSING_OR_INVALID_REPORT + EXECUTION_FAILED + STALE_DASHBOARD`.
- Y: `VALID_REPORT_BUT_PARTIAL_COVERAGE`, not full PASS.
- Z: eligible for `NO_FINDINGS_WITHIN_VERIFIED_SCOPE` if policy/ruleset verified; still **never** claims zero possible vulnerabilities anywhere.

## 48. Exercise D — Writing a Post-Timeout Recovery Runbook

A team runs fast Semgrep PR scans, CodeQL on `main`, and nightly staging ZAP. Specify:

1. Time bands and timeouts for setup, scan, export, and upload.
2. Resource requests/limits and concurrency per scanner.
3. Health probes for registries, CodeQL pack DBs, and ZAP targets/IdPs.
4. Unique output directories per run/commit.
5. Artifact schema/size/hash validation.
6. Log collection paths on non-zero exits.
7. Conditions where hard kills make artifacts unrecoverable.
8. Per-error-class retry policies.
9. Separate coverage gates for Semgrep/CodeQL/ZAP.
10. Audits and exceptions with owners/TTLs.
11. Credential/fixture cleanup checklists.
12. Regression tests simulating OOM, timeout, stale reports, and invalid SARIF.

**Evaluation:** A strong runbook explains **when PASS must be withheld**, not just "add RAM and bump timeouts."

## 49. Operational Checklist Before Accepting Results

| Area | Acceptance Question |
|---|---|
| **Authorization** | Are ZAP staging targets, rules, and active scope approved? |
| **Revision** | Did tools scan the exact commit/build rather than stale artifacts? |
| **Versions** | Are Semgrep/CodeQL/ZAP and packs/add-ons pinned? |
| **Timeout layers** | Do per-rule/query, phase, wrapper, and hard job timeouts align cleanly? |
| **Resource envelope** | Do vCPU, RSS, JVM/native, disk/cache/browser have headroom? |
| **Concurrency** | Are runners and staging targets protected from oversubscription? |
| **Semgrep targets** | Were critical files preserved from ignore/timeout/size skips? |
| **Semgrep CLI** | Are `scan`/`ci` semantics and warnings verified? |
| **CodeQL create** | Did DB finalization and file/module coverage succeed? |
| **CodeQL queries** | Zero failed/timed-out/OOM queries; valid SARIF? |
| **ZAP auth** | Did identity checks hold valid throughout the scan? |
| **ZAP queue** | Did passive scanning drain before report export? |
| **ZAP active safety** | Request rates, side effects, and emergency stops within bounds? |
| **Report existence** | File at expected path, non-zero size, not `.partial`? |
| **Schema** | Valid SARIF/JSON/XML with right tool identity? |
| **Correlation** | Run ID, SHA, category, version, environment aligned? |
| **Upload** | Artifact ID / API receipt confirmed, not just log echo? |
| **Privacy** | Logs/HTTP history/source snippets redacted with ACLs/retention? |
| **Error classes** | Scanner/coverage/report/finding statuses kept distinct? |
| **Retries** | Bounded with backoff, causing no scan floods? |
| **Cleanup** | Exact job stopped, fixtures reset, test tokens revoked? |
| **Quality gate** | Tool failures never converted to 0-finding PASS? |
| **Observability** | Progress timestamps, CPU/RSS/disk, and phase durations evidenced? |
| **Regression** | Controls/coverage re-verified after tuning resources/engines? |
| **Ownership** | Incident owner, deadlines, and remediation clear? |

## 50. Official Sources and Version Notes

| Source | What to Verify |
|---|---|
| [Semgrep CLI reference](https://semgrep.dev/docs/cli-reference) | `--timeout` per rule×file, `--timeout-threshold`, `--jobs`, `--max-memory`, `--max-target-bytes`, SARIF. |
| [Semgrep Community Edition](https://semgrep.dev/products/community-edition/) | Differences across CE/CI/Pro features and environment capabilities. |
| [Semgrep multicore performance](https://semgrep.dev/blog/2025/boosting-security-scan-performance-for-monorepos-with-multicore-parallel-processing/) | Shared-memory workers, oversubscription, performance benchmarking. |
| [CodeQL CLI database create](https://docs.github.com/en/code-security/reference/code-scanning/codeql/codeql-cli-manual/database-create) | Extraction/build commands, RAM/threads, source roots. |
| [CodeQL CLI database analyze](https://docs.github.com/en/code-security/reference/code-scanning/codeql/codeql-cli-manual/database-analyze) | Query threads/RAM/cache/timeout and SARIF output. |
| [CodeQL — analyzing your code](https://docs.github.com/en/code-security/tutorials/customize-code-scanning/analyze-code) | Query packs, multi-language SARIF categories. |
| [ZAP Automation Framework](https://www.zaproxy.org/docs/desktop/addons/automation-framework/) | Job ordering, CLI `-autorun`, exit values. |
| [ZAP Automation environment](https://www.zaproxy.org/docs/desktop/addons/automation-framework/environment/) | `maxDuration` in **seconds**, `failOnError`/`continueOnFailure`. |
| [ZAP passiveScan-wait](https://www.zaproxy.org/docs/desktop/addons/automation-framework/job-pscanwait/) | `maxDuration` in **minutes** and passive queue. |
| [ZAP activeScan job](https://www.zaproxy.org/docs/desktop/addons/automation-framework/job-ascan/) | `maxScanDurationInMins`, `maxRuleDurationInMins`, `delayInMs`. |
| [ZAP exitStatus job](https://www.zaproxy.org/docs/desktop/addons/automation-framework/job-exitstatus/) | Exit codes and alert thresholds. |
| [GitHub Actions workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax) | Job/step `timeout-minutes` and conditions. |
| [GitHub Actions workflow artifacts](https://docs.github.com/en/actions/concepts/workflows-and-actions/workflow-artifacts) | Report artifacts vs caching; upload/download. |
| [GitLab CI YAML](https://docs.gitlab.com/ci/yaml/) | Job timeouts, artifact policies, `when: always`. |
| [GitLab job artifacts](https://docs.gitlab.com/ci/jobs/job_artifacts/) | Upload on failure and timeout limitations. |

Vendor pages do not replace checking `--help`, exact versions, licenses/entitlements, or PoCs on authorized repos. **Never apply one timeout or memory number across all languages, targets, and scanners.**

## 51. Summary

**A hung scanner, resource exhaustion, or missing report is a security signal reliability problem**, not just an annoying CI failure. Before retrying, identify whether the scanner is **actively computing, waiting on network, throttled by CPU quota, OOMing, out of disk, unauthenticated, or finished yet failed to upload**. Timeouts across Semgrep, CodeQL, and ZAP have **different meanings and units**; pair them with CI hard deadlines, export/cleanup buffers, and dedicated monitoring.

Three rules to remember: **(1)** separate **execution health**, **coverage**, **report integrity**, and **findings**; **(2)** cut costs without dropping security-critical code, DAST endpoints/roles, or required rules; **(3)** report files must be **fresh, valid, bound to the exact commit, full-scope, and evidenced as published**—never substituting exit code 0 or stale dashboards.

In module **DEVSECOPS_SAST_DAST**, pair **Semgrep and CodeQL** for source analysis with **ZAP** for runtime checks on authorized staging. Whenever scans fail or run partially, reports are missing/malformed/stale, auth expires, or artifact uploads break, **record the exact state, block or review per policy, and safeguard evidence**—never silently turn it into "0 High = release approved." Successful operational optimization means **faster, steadier scans with measurable trustworthiness**, not merely fewer error messages.
