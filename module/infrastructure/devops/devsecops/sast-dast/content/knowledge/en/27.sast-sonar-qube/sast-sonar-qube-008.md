# Integrating Analysis Status into CI Workflows

## 1. When the SonarScanner job is green yet the release decision is wrong

A DevSecOps team analyzes a Java/Spring Boot project using **SonarQube Server**. In CI, the SonarScanner step completes with exit code 0 and prints a report-uploaded message. The workflow immediately proceeds to deploy. Tens of seconds later, SonarQube Server finishes processing the report and sets **Quality Gate = Failed** due to a Security issue on new code. Yet the build has already been deployed.

Another team puts `continue-on-error: true` on the SonarScanner step so pipelines "stay less red". When a token expires, the scanner fails to upload the report; the job remains green, and the dashboard still shows **yesterday's commit results**. Both integration patterns create a **false sense of security**.

The core issue is not "how to show a green badge", but **which status governs merge/deploy decisions, which analysis that status belongs to, and how the pipeline handles missing evidence**.

This lesson belongs to the **SAST with SonarQube** chapter of module **DEVSECOPS_SAST_DAST**, where learners distinguish SAST from DAST, apply Semgrep, CodeQL, and ZAP, read and verify findings, separate false alarms, and integrate checks into CI/CD. Here, we focus specifically on **integrating SonarQube analysis status into CI workflows**, from scanner execution through Compute Engine (CE), Quality Gate, PR status, and release controls.

**Scope limits:** host URLs, project keys, file paths, job names, and results in this lesson are hypothetical examples. Principles were checked against SonarQube Server **2026.1 LTA**; feature/UI names, editions, permissions, and integrations may differ across SonarQube Community Build, Server, Cloud, or other releases. Illustrative configurations **have not been executed** in a live repository; verify versions and organizational permissions before adopting.

### Learning outcomes

After this lesson, learners can:

1. Describe **scanner success**, **CE processing success**, **Quality Gate passed**, **PR decoration completed**, and **security coverage ready** as distinct conclusions.
2. Use `sonar.qualitygate.wait=true` with suitable timeouts so CI receives gate status after server-side processing.
3. Read `report-task.txt` metadata, understand `ceTaskId`, and correlate results to the exact project/branch/PR/commit.
4. Design SonarQube integrations with **GitHub Actions, GitLab CI/CD, and Jenkins** without leaking tokens or disabling policies.
5. Explain webhooks/polling, timeouts, retries, and stale dashboard reports.
6. Distinguish **Quality Gate failed on quality conditions** from **scanner/CE/network/token errors**.
7. Build fail-closed decision tables fitting protected branches, PRs, releases, and approved exceptions.
8. Verify CI actually blocks when Quality Gate is red, passes when green, and blocks when status is unavailable.
9. Combine SonarQube SAST outcomes with **Semgrep, CodeQL, and ZAP** checks without claiming every vulnerability was found.

## 2. At least five status layers must be distinguished

| Layer | Observable signal | What is known | What is **not yet** proven |
|---|---|---|---|
| **Checkout/build** | `BUILD SUCCESS`, tests passed | Build/tests finished within job scope. | SonarQube received the report or analyzed all code. |
| **Scanner execution** | Scanner exit code 0, report uploaded | Client-side scanner finished and likely sent report. | CE finished processing and Quality Gate PASSED. |
| **Compute Engine** | CE task `SUCCESS` | Report was processed by the server. | Quality Gate is necessarily OK. |
| **Quality Gate** | `OK` or `ERROR` per API/UI | Evaluation outcome of gate conditions for one analysis. | All possible vulnerabilities found; DAST ran. |
| **DevOps/PR status** | GitHub check/GitLab MR/Jenkins stage | Status posted to platform. | Check belongs to latest commit unless correlation is verified. |

Beyond those five layers, include a **scope/coverage** layer: did the scanner actually analyze the required languages, source roots, classes/bytecode, test reports, and quality profiles?

### 2.1. Exit code 0 does not mean "security PASS"

If the scanner exits 0 before the server finishes its CE task, a release decision **does not exist yet**. If the server returns Quality Gate `OK` yet the job forgot `src/main/java` or the quality profile lacks target security rules, the outcome is **PASS within current config scope**, not guaranteeing "zero security bugs".

### 2.2. Never replace Quality Gate with alert counts

A project with 1,000 old issues and zero new issues may still meet a **new-code-focused quality gate** depending on configuration. Conversely, a project with 0 alerts in the uploaded report can still fail on coverage, duplication, security hotspot reviews, or other conditions. **Read actual gate conditions** rather than guessing from one findings column.

## 3. Asynchronous architecture: scanner, CE, and gate

SonarQube Server is not a CLI tool printing instant PASS/FAIL. The scanner analyzes inputs and uploads a report to the server; **Compute Engine processes the report asynchronously** and evaluates the Quality Gate.

```mermaid
sequenceDiagram
    autonumber
    participant CI as CI runner
    participant SC as SonarScanner
    participant SQ as SonarQube Server
    participant CE as Compute Engine
    participant QG as Quality Gate
    CI->>SC: Start scan (commit, project, branch/PR)
    SC->>SQ: Upload analysis report
    SQ-->>SC: CE task ID / submission accepted
    SC-->>CI: Scanner step completed
    SQ->>CE: Queue CE task
    CE->>CE: Process report, metrics, issues
    CE->>QG: Evaluate configured gate conditions
    QG-->>SQ: OK / ERROR (analysis-specific)
    SQ-->>CI: Poll result or send webhook/integration
    CI->>CI: Correlate task+commit and decide next step
```

Two timestamps to separate:

- **T1 – Scanner submitted:** client uploaded report and obtained CE task metadata.
- **T2 – Analysis processed:** CE task finished and Quality Gate holds a definitive status.

**The gap between T1 and T2** means non-waiting pipelines risk deploying against stale reports or no new report at all.

### 3.1. CE task lifecycle in principle

A CE task typically transitions through `PENDING`, `IN_PROGRESS`, and a terminal state such as `SUCCESS`, `FAILED`, or `CANCELED`. This is **report processing status**, not severity/vulnerability status. If the task is `SUCCESS`, read the **Quality Gate of its matching `analysisId`**; if the task failed/canceled, never query the project's latest Quality Gate pretending it belongs to that task.

## 4. Matrix: what should CI do for each outcome?

| Scanner | CE | Quality Gate | Suggested CI decision |
|---|---|---|---|
| Succeeded | Succeeded | `OK` | May proceed **if** coverage, build, and other policies also pass. |
| Succeeded | Succeeded | `ERROR` | **Fail/block** per quality gate policy; display violated conditions. |
| Succeeded | `PENDING/IN_PROGRESS` | Not yet available | **Wait** within allowed timeout, do not deploy. |
| Succeeded | `FAILED/CANCELED` | Untrusted | **Scan infrastructure/process error**; block or review, never pass. |
| Scanner failed | No CE task created | None | **Scanner failed**; fix token/network/build/config. |
| Succeeded | Status unreachable | Unknown | Timeout/integration error; **never** fall back to old results. |
| Succeeded | Succeeded | `OK` yet missing source | OK for narrow scope | **Coverage/configuration gap**; fails holistic policy. |
| Succeeded | Succeeded | `OK`, ZAP lacked auth | SAST gate OK | DAST `NOT_COVERED`; full security verification incomplete. |

Organizations may set different policies for advisory PRs vs blocking releases. Still, **once designated a blocking gate**, failing to determine status must never turn into PASS.

## 5. Choosing an integration path: wait in scanner or wait in CI?

Three main patterns exist:

1. **Scanner waits for Quality Gate:** use `sonar.qualitygate.wait=true` and timeout. Simple when CI lacks dedicated plugins.
2. **CI plugin/action receives outcome:** Jenkins `waitForQualityGate`, SonarQube Quality Gate Check Action/Pipe, or equivalent integration per platform/version.
3. **Orchestrator checks API/webhook:** reads CE task ID, waits for processing, fetches exact analysis quality gate, checks correlation, and evaluates policy.

### 5.1. Trade-offs

| Option | Pros | Cons / checks needed |
|---|---|---|
| `sonar.qualitygate.wait=true` | Fewer components, scanner exits after gate. | Longer job runtime; relies on network/timeouts. |
| Jenkins webhook wait | Frees agent during wait; plugin resumes cleanly. | Webhook URL/secret and integration must be right. |
| GitHub/GitLab decoration | Displays status in PR/MR, convenient for review. | Needs DevOps integration/permissions; check may not be branch-protection enforced yet. |
| Custom polling API | Fine-grained correlation, alerting, retries, audit. | More ops code; must protect tokens and block stale results. |

Avoid adding **two independent waiting mechanisms** unnecessarily (scanner wait plus a custom poller) if they create duplicate timeouts or inspect mismatched tasks. Pick one authoritative decision path and test it.

## 6. Configuring `sonar.qualitygate.wait` and timeouts

Per SonarQube Server 2026.1, properties:

- `sonar.qualitygate.wait=true`: forces the scanner step to **poll** the server until Quality Gate reaches a status; fails the pipeline when the gate fails.
- `sonar.qualitygate.timeout`: wait timeout in **seconds**; documentation lists **300** as default. Size to fit CE capacity, queue depth, and CI duration policies.
- `sonar.qualitygate.wait=false` (default): scanner does not block waiting for gate; another integration is required for release decisions.

Example with SonarScanner CLI when project analysis config exists:

```bash
# Example; use only in authorized test environments.
# SONAR_HOST_URL and SONAR_TOKEN must come from CI secret store.
sonar-scanner \
  -Dsonar.projectKey=orders-api \
  -Dsonar.qualitygate.wait=true \
  -Dsonar.qualitygate.timeout=600
```

**Do not copy-run** without configuring source roots, language/build needs, host/certificates, and tokens. Never put secrets on command-line flags because commands/logs/process lists can be captured; prefer secure CI secret env bindings and disable sensitive logging.

### 6.1. Interpreting exit status

A failing scanner step with wait enabled can indicate:

- Analysis upload error.
- CE processing failure or timeout.
- Quality Gate `ERROR`.

**Never classify root cause from exit code alone.** Read logs and server task/quality gate conditions. Proper classification sets the right owner: developers fix code, whereas platform engineers fix timeouts/TLS/credentials.

### 6.2. Timeout does not mean "Gate Failed"

If the scanner times out waiting, the final Quality Gate outcome is unknown. Report `QUALITY_GATE_UNAVAILABLE_OR_TIMEOUT`, **never** recording `OK` or `ERROR` without data. Retry under bounded policies rather than polling forever or deploying.

## 7. `report-task.txt` metadata: the link between both sides

After uploading a report, SonarScanner can write metadata such as `report-task.txt` in the scanner working directory; exact paths vary by scanner/build plugin. SonarQube supports `sonar.scanner.metadataFilePath` to specify the metadata file path. This file contains **`ceTaskId`**, linking the CI job to the specific CE task.

Simulated example content:

```properties
projectKey=orders-api
serverUrl=https://sonar.example.test
serverVersion=<server-version>
dashboardUrl=https://sonar.example.test/dashboard?id=orders-api
ceTaskId=AY-demo-task-017
ceTaskUrl=https://sonar.example.test/api/ce/task?id=AY-demo-task-017
```

**Example data only**; not every scanner/version emits identical fields.

### 7.1. What can and cannot be concluded

- Having `ceTaskId`: proves a task was submitted; **does not** prove processed.
- Having `ceTaskUrl`: gives an endpoint to check processing; needs proper auth/permissions.
- Having `dashboardUrl`: links to the project; **not** proof status belongs to the latest commit.
- Missing `analysisId`: CE has not finished or metadata holds only task ID; never invent an analysis ID.

### 7.2. Securing and using metadata

Metadata can expose internal URLs, project identifiers, and task IDs; never allow untrusted PRs to dictate arbitrary server/host paths for custom polling. Parse the file strictly as **data**; validate URL/project key against an allowlist, and never run shell commands over unvalidated contents.

## 8. Correlation: verifying exact run, commit, branch, or PR

In repositories with frequent CI jobs, the same SonarQube project may be scanned concurrently. A dangerous bug is **fetching the project's latest Quality Gate status** instead of the status for the newly submitted analysis.

### 8.1. Correlation keys to persist

| Attribute | Example | Meaning |
|---|---|---|
| CI run ID | `github-run-017` | Specific CI execution. |
| Repository | `org/orders-api` | Prevents project mix-ups. |
| Commit SHA | `abc123...` | Which revision was scanned? |
| PR number / branch | `PR-47` / `feature/orders` | Quality Gate applies new code in exact context. |
| SonarQube project key | `orders-api` | Server project under processing. |
| CE task ID | `AY-demo-task-017` | Report-processing task. |
| Analysis ID | `analysis-demo-017` | Completed CE analysis. |
| Quality Gate status | `OK/ERROR` | Decision specific to that analysis. |
| Tool/config versions | Scanner, server, quality profile/gate | Explains result shifts after updates. |

### 8.2. Hypothetical race condition

```text
10:00 CI run A (commit A) -> scanner upload -> CE task A
10:01 CI run B (commit B) -> scanner upload -> CE task B
10:02 CE task A -> Gate ERROR
10:03 CE task B -> Gate OK
10:04 Run A asks "latest project status" -> OK

Wrong conclusion: Run A may deploy.
Right conclusion: Run A must bind to task A/analysis A -> ERROR.
```

Never use an **analysis-unbound** project dashboard status as the sole API for blocking policies under concurrency.

## 9. API/webhook: mechanism for pipelines needing strict correlation

When a CI platform lacks an appropriate official plugin, design a **read-only status resolver** step:

```mermaid
flowchart TD
    A["Scanner uploads report"] --> B["Read validated ceTaskId"]
    B --> C["Query CE task / wait with timeout"]
    C --> D{"CE terminal status?"}
    D -- "PENDING/IN_PROGRESS" --> C
    D -- "FAILED/CANCELED" --> E["BLOCK: PROCESSING_ERROR"]
    D -- "SUCCESS + analysisId" --> F["Fetch Gate for that analysisId"]
    F --> G{"Gate status"}
    G -- "OK" --> H["PASS if scope and health checks OK"]
    G -- "ERROR" --> I["BLOCK: QUALITY_GATE_FAILED"]
    G -- "unknown/timeout" --> J["BLOCK: STATUS_UNAVAILABLE"]
```

### 9.1. Reference API shape

Common SonarQube Web API endpoints:

- `/api/ce/task?id=<ceTaskId>` — CE task state and, when ready, `analysisId`.
- `/api/qualitygates/project_status?analysisId=<analysisId>` — Quality Gate for that analysis.

**You must consult the Web API Explorer of your deployed SonarQube Server version**, as auth, parameters, and response schemas can change. Never hard-code assumed JSON shapes into release pipelines.

### 9.2. Orchestration pseudocode

```text
metadata = read trusted report-task.txt
assert allowed_server(metadata.serverUrl)
assert expected_project(metadata.projectKey)

deadline = trusted_clock_now + configured_timeout

loop until deadline:
    ce = get_ce_task(metadata.ceTaskId)
    if ce.status == PENDING or ce.status == IN_PROGRESS:
        sleep bounded interval
        continue
    if ce.status != SUCCESS:
        return BLOCK_PROCESSING_ERROR
    if not valid(ce.analysisId):
        return BLOCK_MISSING_ANALYSIS_ID

    gate = get_quality_gate(analysisId = ce.analysisId)
    if gate.status == OK:
        return PASS_QG_FOR_THIS_ANALYSIS
    if gate.status == ERROR:
        return BLOCK_QG_FAILED
    return BLOCK_UNKNOWN_GATE_STATUS

return BLOCK_GATE_TIMEOUT
```

This is **pseudocode**, not production-tested code. Add authorization, TLS validation, rate limits, exponential backoff with jitter, redacted logging, retries, and state persistence across CI restarts.

## 10. GitHub Actions: a SonarScanner → Gate flow

A straightforward workflow can use `sonar.qualitygate.wait=true` in the scanner step. This sample illustrates **ordering and permissions** only; lacking real action SHAs/hosts, it is **not copy-run ready**.

```yaml
# GitHub Actions demo: pin reviewed action SHAs for real use.
name: Static analysis with SonarQube
on:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  sonar:
    runs-on: ubuntu-latest
    timeout-minutes: 30
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0
          persist-credentials: false

      - name: Set up JDK
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"

      - name: Build and test
        run: ./mvnw -B verify

      - name: SonarQube analysis and wait for quality gate
        env:
          SONAR_TOKEN: ${{ secrets.SONAR_TOKEN }}
          SONAR_HOST_URL: ${{ vars.SONAR_HOST_URL }}
        run: |
          ./mvnw -B org.sonarsource.scanner.maven:sonar-maven-plugin:sonar \
            -Dsonar.qualitygate.wait=true \
            -Dsonar.qualitygate.timeout=600
```

### 10.1. Watch implicit assumptions

- Project needs Maven Wrapper, scanner Maven plugin, and valid project/host/token config; pin a tested plugin version.
- JDK 21 is **an assumption**; match project and runner compatibility.
- `fetch-depth: 0` helps Git metadata/blame and new-code analysis; does not prove coverage passed.
- Use HTTPS hosts and standard CA trust; never pass `-k` or disable TLS checks.
- GitHub-hosted runners must reach SonarQube Server; private on-prem SonarQube may need self-hosted runners/networking.
- `vars.SONAR_HOST_URL` is illustrative config; keep secret tokens out of logs.
- Maven goals/CLI flags differ for Gradle/.NET/JS; verify matching scanner docs.
- If running on untrusted PRs, build scripts/plugins can execute unreviewed code: never supply extra production secrets.
- Quality Gate is SonarQube's decision, not validating dependency health or staging DAST.

### 10.2. Where should job status be enforced?

Set the SonarQube job as a **required check** in repository branch protection or rulesets per policy. A red job that is **not required** will not stop merges. Never let untrusted workflows rename/skip jobs to satisfy weakly configured checks.

## 11. Using a dedicated Quality Gate Check Action

GitHub Actions can separate **scan** and **quality gate check** using a SonarSource-provided action or vendor-guided workflow reading submitted analysis metadata.

### 11.1. What to verify before splitting

- Which action version matches your SonarQube Server/runner?
- Where does `report-task.txt` live for Maven/Gradle/CLI/.NET scanners?
- Does the check action read metadata from **this run's scan step**, not another run's artifact?
- Do token and host URL have permission to read results?
- Are timeouts/retries handled, failing if no task is found?
- Are **two waiting mechanisms** running simultaneously and wasting time?
- Does branch protection require the governed **quality gate check** or status?
- Do logs/artifacts expose project keys/URLs or source data requiring restriction?

Logical order pattern:

```text
checkout exact commit
  -> compile/test
  -> sonar-scanner (no wait)
  -> validate report-task.txt exists and belongs to this run
  -> supported quality-gate-check action
  -> consume verified result
  -> deploy only if all required checks pass
```

**Never write an unpinned `uses: ...@latest` or invent version-specific input names.** Follow official examples for your **chosen action release** and check action inputs against actual scanner `report-task.txt` outputs.

## 12. GitLab CI/CD: waiting for gate inside pipeline jobs

GitLab CI/CD can run matching scanners or SonarScanner CLI with `sonar.qualitygate.wait=true` so the job fails when the gate is red.

```yaml
# .gitlab-ci.yml — learning structure; real image and secrets required.
stages:
  - test
  - sonar
  - deploy

sonar_quality_gate:
  stage: sonar
  image: registry.example.test/ci/sonar-java:<approved-digest>
  variables:
    GIT_DEPTH: "0"
  script:
    - ./mvnw -B verify
    - >
      ./mvnw -B org.sonarsource.scanner.maven:sonar-maven-plugin:sonar
      -Dsonar.qualitygate.wait=true
      -Dsonar.qualitygate.timeout=600
  # SONAR_TOKEN should come from protected/masked CI secrets or secret manager.
  # Never store tokens in repository/YAML.

deploy_staging:
  stage: deploy
  needs: ["sonar_quality_gate"]
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
  script:
    - echo "Run separately approved staging deployment here"
```

### 12.1. Why the sample does not prove safety by itself

- Image URL/digest is a placeholder and cannot run verbatim.
- Workflow must ensure the scanner receives `SONAR_TOKEN` and `SONAR_HOST_URL` from GitLab CI variables/secret stores.
- `needs` models dependencies yet **check semantics around skipped, optional, manual, `allow_failure`, or cross-source pipelines**.
- `GIT_DEPTH: "0"` aids full Git blame/refs; verify GitLab runner config.
- Never set `allow_failure: true` on a release-blocking quality job.
- `deploy_staging` should run only from protected revisions/environments per policy.
- MR/branch scanning and decoration depend on edition/integration, not a stage named `sonar`.

### 12.2. When status fails to update on merge requests

Distinguish: **pipeline job result** (CI), **SonarQube Quality Gate result** (Server), and **MR decoration** (DevOps integration). If SonarQube computed gate OK yet the MR shows no comment, project binding/API permissions may be misconfigured; that **differs from** a scanner failure. Conversely, an old MR comment does not prove the current commit PASSED.

## 13. Jenkins: using `waitForQualityGate` with webhooks

Jenkins provides dedicated SonarQube integration. Per SonarQube Server docs:

1. Configure Jenkins SonarQube installation and credentials.
2. Wrap the scanner step in `withSonarQubeEnv` so **`ceTaskId` attaches to pipeline context**.
3. Configure a SonarQube webhook pointing to `<jenkins-base>/sonarqube-webhook/` (**trailing slash `/` matters** in docs).
4. Post-analysis, call `waitForQualityGate` inside a timeout; use `abortPipeline: true` or inspect `qg.status` per policy.
5. If supported, configure a webhook secret to verify payloads.

Simulated Jenkins Declarative Pipeline example:

```groovy
// Demo: requires SonarQube Jenkins plugin, Maven and registered installation.
pipeline {
  agent any
  stages {
    stage('Build + Sonar analysis') {
      steps {
        withSonarQubeEnv('sonarqube-staging') {
          sh './mvnw -B verify org.sonarsource.scanner.maven:sonar-maven-plugin:sonar'
        }
      }
    }
    stage('Quality Gate') {
      steps {
        timeout(time: 20, unit: 'MINUTES') {
          waitForQualityGate abortPipeline: true
        }
      }
    }
  }
}
```

### 13.1. Webhooks avoid continuous CI polling

Per docs, Jenkins `waitForQualityGate` pauses without holding an executor/node merely to poll. It also checks status on start/resume to prevent race conditions. **Webhooks are a documented integration requirement**, so verify SonarQube→Jenkins network, HTTPS, base URL, and delivery logs.

### 13.2. When running multiple analyses in one pipeline

If running Java and JavaScript or multiple projects, execute **analysis 1 → wait gate 1 → analysis 2 → wait gate 2** per Jenkins docs so `taskId` contexts do not collide. Never run parallel analyses followed by one `waitForQualityGate` lacking proper correlation.

### 13.3. Webhook secrets and replay

Where infrastructure permits, validate webhook secrets; never accept unauthenticated POSTs from arbitrary hosts as deploy triggers. Even with a valid webhook, pipelines must ensure outcomes belong to **the job's exact CE task**; an `OK` from another project must never open the gate.

## 14. Prerequisites for PR decoration and branch analysis

SonarQube Server, SonarQube Community Build, and SonarQube Cloud differ in edition/feature entitlements, versions, and DevOps integrations. Verify:

- Does the actual edition support requested branch/PR analysis and decoration?
- Is the repository **bound** to GitHub/GitLab/Bitbucket/Azure DevOps?
- Does the token/App integration hold permissions to read repos and post checks/comments/summaries?
- Does the scanner accurately pick up `pullrequest.key`, branch/ref, or CI metadata?
- Are main, feature branch, and merge request contexts separated?
- Is sufficient SCM history present to compare new code/PR diffs?
- Does branch protection require the matching status check and prevent bypass?

### 14.1. PR decoration is not the server status oracle

Statuses posted to GitHub/GitLab can arrive late. On commits with rapid pushes, check the **check's SHA** and analysis timestamp. For trustworthy release gates, never rely on a "Quality Gate passed" comment from an older run.

### 14.2. MR status in GitLab

SonarQube Server docs note GitLab integration can post a **quality gate/analysis summary** on MRs; certain inline annotations are unsupported in that integration path. Design workflows where devs click **SonarQube issue details** for deep inspection instead of expecting every issue inline on the diff.

## 15. New code and overall code: what conditions can a gate have?

SonarQube Server supports Quality Gate conditions on **new code** or **overall code**. Per 2026.1 docs:

- For **pull request** analysis, only **new-code** conditions are evaluated.
- New code on PRs represents changes relative to target branch.
- Branch new-code definitions can rely on version, days, specific analysis, or reference branch.
- Built-in `Sonar way` emphasizes maintaining new-code quality.

### 15.1. Why can a Quality Gate be OK while old issues remain?

Example:

```text
Old code: 15 known issues, remediation backlog
New PR: 0 new issues, required reviews and coverage conditions met
Project quality gate: configured for new code
=> QG can be OK even while legacy technical debt remains.
```

This is not necessarily a policy flaw. Yet release owners must know **under which conditions Quality Gate is OK**, and enforce separate policies if critical old issues must block deployments.

### 15.2. Never treat example thresholds as universal standards

Docs describe built-in Sonar way including conditions such as no new issues, reviewing new Security Hotspots, and new-code coverage/duplication thresholds. **Actual project configs may use custom gates or different editions/modes**, so inspect **Projects → Quality Gate** instead of hard-coding one threshold set into every CI.

## 16. Standard Experience vs MQR Mode: reading Security criteria accurately

SonarQube Server offers distinct quality modes:

- **Standard Experience:** `Bug`, `Vulnerability`, and `Code Smell` types; severities may be `Blocker/Critical/Major/Minor/Info`.
- **Multi-Quality Rule (MQR) Mode:** `Reliability`, `Security`, `Maintainability`; impacts may be `Blocker/High/Medium/Low/Info`.
- In MQR, one rule can impact multiple qualities, altering counts/metrics and custom gates compared to Standard.

That explains why dashboards after upgrades/mode switches can show **different metrics, severities, and gate statuses** even with unchanged source.

### 16.1. Rules when consuming metrics programmatically

Before reading metrics via API or exporting reports:

1. Record the running SonarQube Server mode.
2. Check metric keys and condition definitions on the instance.
3. Never map "Critical" to "High" by personal guesswork.
4. Record quality profile/gate versions and change dates.
5. Run gate regressions after server/rule upgrades or mode switches.

Never confuse **one issue's Severity** with **the whole analysis's Quality Gate status**.

## 17. Security Hotspots and Quality Gate review

SonarQube emits two key security signal types:

- **Security issue/Vulnerability:** tool-detected security flaw needing triage/fix.
- **Security Hotspot:** marks **sensitive code needing human assessment**; does not guarantee a vulnerability exists.

In SonarQube Server 2026.1, hotspots can sit in `To review`, `Acknowledged`, `Fixed`, or `Safe`. Docs explain review priorities and hotspot-reviewed indicators measure triage progress; marking `Safe` requires rationale and evidence, not merely turning gates green.

### 17.1. Scenario

A UI `theme` cookie is read by JavaScript so it lacks `HttpOnly`. A login session cookie must carry proper flags. SonarQube may report a cookie-flag hotspot.

Right handling:

- Identify **which cookie** was flagged and which origin serves it.
- Verify whether the cookie holds session/auth/PII or just UI preference.
- Read the hotspot's risk and secure coding guidance.
- If genuinely safe per policy, review `Safe` and record evidence.
- If missing protection, fix the response/cookie and retest; never blindly mark Safe.
- Quality Gates may require **all new-code hotspots reviewed**, depending on gate config.

### 17.2. A reviewed Hotspot is not a patch

`Acknowledged` means reviewed with work still pending; `Fixed` and `Safe` carry distinct semantics. **Never equate "hotspots reviewed = 100%" with "all risks eliminated"**.

## 18. Issue lifecycle: false positive, accepted, and fixed

A SAST issue in SonarQube carries its own management status:

- `Open`: still needs action.
- `Accepted`: known issue the org chose to defer/not fix; **not a false positive**.
- `False positive`: evidence shows the analyzer erred in that context.
- `Fixed`: detected as resolved/no longer present per analysis results and current lifecycle.

### 18.1. Consequences on Quality Gate

SonarQube Server docs note `Accepted` and `False positive` issues may **be excluded** from corresponding quality ratings/reports. Thus changing status alters gate metrics, not merely UI tags. Before permitting `Accepted` transitions, require **an organizational risk-approval workflow with scope and TTL** if policy mandates.

### 18.2. Avoid UI-action bypasses

Never bulk-switch High Security issues to `Accepted` due to release deadlines. Temporary exceptions require issue ID, owner, approval, impact, mitigation, expiry, and audit. The issue stays in code; changing status never replaces root-cause fixes and regressions.

## 19. Distinguishing scanner configuration errors from vulnerabilities

SonarQube is an SAST/analyzer platform yet can still **fail to analyze full source** if misconfigured. Common pitfalls:

- `sonar.sources` points to the wrong directory or omits new modules.
- `sonar.exclusions`/coverage exclusions hide critical code.
- Quality profile lacks expected security rules.
- Java bytecode was not supplied to the analyzer when required.
- Build pipeline skipped test/coverage generation, leaving missing coverage measures.
- JS/TS or polyglot sources fell outside scanner scope.
- Scanner plugin/version is incompatible with server/toolchain.
- CI scans old main instead of the PR commit being merged.

### 19.1. Quality Gate OK does not replace a scan health gate

A DevSecOps design should require **SCANNER_HEALTH_PASS** and **SCOPE_COVERAGE_PASS** independently before interpreting `QUALITY_GATE_OK`. Never turn analysis/coverage failures into clean code claims.

## 20. A strong CI decision flow for releases

```mermaid
flowchart TD
    A["Checkout/build exact revision"] --> B{"Build + tests + scope ready?"}
    B -- "No" --> X["BLOCK_BUILD_OR_SCOPE_ERROR"]
    B -- "Yes" --> C["Run SonarScanner"]
    C --> D{"Scanner submitted successfully?"}
    D -- "No" --> Y["BLOCK_SCANNER_ERROR"]
    D -- "Yes" --> E["Wait for exact CE task/analysis"]
    E --> F{"CE status"}
    F -- "Timeout/failed/canceled" --> Z["BLOCK_PROCESSING_ERROR"]
    F -- "SUCCESS" --> G{"Quality Gate"}
    G -- "ERROR" --> H["BLOCK_QG_FAILED + conditions"]
    G -- "OK" --> I{"Required security coverage + other checks?"}
    I -- "No" --> J["BLOCK_NOT_COVERED_OR_REVIEW"]
    I -- "Yes" --> K["ALLOW next protected stage"]
```

**Never deploy before receiving full evidence.** If a team selects advisory-only for experimental branches, name it `NON_BLOCKING_ADVISORY` transparently rather than presenting it as a release gate.

## 21. CI failure classification: who must act?

| Symptom | Error category | Typical owner | First step |
|---|---|---|---|
| Build/tests fail | Build quality | Developer/CI owner | Fix build/tests. |
| Scanner `401` | Secret/permission | CI platform/Sonar admin | Check token TTL/scope. |
| Scanner `403` | Authorization | Sonar admin/project admin | Project permissions/token type. |
| Scanner TLS failure | Network/CA | Platform/network | Fix certificate chain/proxy, never disable TLS. |
| CE task `FAILED` | Processing/server | SonarQube admin | CE logs, queue/resources, analysis errors. |
| CE pending too long | Queue/load | SonarQube operator | CE capacity, timeout, bottlenecks. |
| Quality Gate `ERROR` | Quality policy | Developer/service owner | Inspect conditions and findings. |
| Missing project in dashboard | Project key/binding | Sonar admin/dev | Compare URL/key/permissions. |
| PR lacks status | DevOps integration | Platform/Sonar admin | App permissions, binding, event/ref. |
| Stale dashboard | Correlation | CI author | Compare `ceTaskId`/`analysisId`/commit. |
| Scanner reports 0 issues yet wrong scope | Analysis coverage | AppSec/CI | Check sources/profiles/tests. |
| DAST ZAP bulk 401s | Runtime auth test | AppSec/QA | Fix credentials/dedicated test harness. |

Turning every error into "Security finding" hurts triage efficiency; turning every error into "Quality Gate passed" is far more dangerous.

## 22. Protecting secrets and gate integrity

### 22.1. Sonar token

Scanners need appropriate credentials to upload analyses. Store tokens in secrets managers/CI secret stores with least scope, expiry/rotation, and no raw log printing. Read-only tokens for **querying CE task/gate** in split jobs need only matching permissions; never use instance-admin tokens.

### 22.2. Untrusted PRs

A fork build script can execute unreviewed code. Never expose production tokens or repository admin rights to runners executing PR code. For SonarQube scans needing tokens and private servers, design workflow trust models, event triggers, protected branches/environments, and limited untrusted PR scanning. **Never use privileged events to check out and run fork code.**

### 22.3. Network, TLS, and host URL

- Scanner needs TLS connectivity to SonarQube Server via approved host/proxy/CA.
- Jenkins webhooks need connectivity from SonarQube Server to Jenkins.
- GitHub/GitLab hosted runners may not reach private SonarQube; plan suitable network architecture.
- Block sending tokens to non-allowlisted hosts; never read `SONAR_HOST_URL` from untrusted PR inputs.
- Avoid prolonged verbose/debug flags that risk printing secrets/paths.
- Protect `report-task.txt` and outputs, even though they typically lack access tokens.

### 22.4. Gate policy edit permissions

Never let PR contributors freely modify quality gates, quality profiles, source exclusions, plugin versions, or gate workflow logic without review. **Policy-editing rights** can matter just as much as dashboard access.

## 23. Timeouts and retries: designing without hiding failures

### 23.1. Three separate clocks

| Clock | Start point | Meaning |
|---|---|---|
| Scanner timeout | Start of analysis/upload | Network/build/analyzer must finish. |
| Quality Gate wait timeout | After task submission | CE + gate must produce a status. |
| CI job/stage timeout | Start of job/stage | Caps total resources/duration. |

Never set job timeout **shorter than build + scan + gate wait** and get surprised when CI kills the job while CE is still processing. Equally, never allow infinite timeouts, as server outages can hang entire queues of pipelines.

### 23.2. When to retry?

- Transient `5xx` errors or busy CE queues: bounded retry/backoff.
- Quality Gate `ERROR` from flaws/rule violations: **never retry hoping it turns green**; fix code or inspect policy data.
- Auth `401/403`: fix token/permissions first, do not retry blindly.
- Prolonged timeouts: open incident, never deploy off stale reports.
- Missing webhook: check delivery logs/secret/network; Jenkins checks initial status to curb races, yet proper webhook setup remains essential.

### 23.3. Define explicit deadlines

Log `started_at`, `deadline_at`, `ceTaskId`, `last_status`, `retry_count`, and stop reason. Never leave developers waiting without a deadline or status visibility.

## 24. Red Quality Gate: show failed conditions, not just an icon

When `Quality Gate = ERROR`, surface:

1. Project/branch/PR/commit under evaluation.
2. Analysis ID and dashboard link (with verified correlation).
3. **Specific failed conditions**: new issues, security rating, hotspot reviews, coverage, duplication, custom metrics.
4. Which baseline defines "New code".
5. Whether source folders/languages and test reports were present in the scan.
6. Owner per violation group: developer, reviewer, CI/tooling.
7. How to open SonarQube issue details: `Where is the issue?`, `Why is this an issue?`, `How can I fix it?`.
8. Regression criteria and CI command/run to re-verify.
9. If excepted, approved risk decision per policy and expiry.

**Never paste full source code or tokens into chat notifications**; send permission-scoped links and redacted summaries.

## 25. PR decoration differs from merge-blocking enforcement

### 25.1. Three distinct settings

- **SonarQube project** imported/bound to DevOps repository.
- **Quality Gate status** posted back to PR/MR via integration.
- **Branch protection/merge rules** on GitHub/GitLab actually requiring that check.

Missing item three lets developers **merge PRs with failing checks** depending on platform permissions/policies. Missing item two may still fail CI via scanner wait, yet leaves PRs lacking inline visibility.

### 25.2. Merge queues and force pushes

Multi-commit PRs or merge queues generate changing SHAs. Required checks must bind to **the exact revision** merging. After a force-push, an old SHA's status must never unlock a new SHA. For non-push/PR triggers (manual, schedule), verify branch/ref rather than trusting job names.

## 26. Multiple analyses in monorepos

A monorepo holds a Java API, Kotlin worker, and TypeScript frontend. You may use:

- One SonarQube project scanning multiple languages under one root; or
- Multiple SonarQube projects/jobs per service/module with independent Quality Gates.

### 26.1. Failure mode

```text
Run A: api-service -> CE task A -> gate ERROR
Run B: frontend    -> CE task B -> gate OK

CI incorrectly reads last global "gate OK".
=> API release is allowed despite failed API gate.
```

### 26.2. How to design

1. Define **expected analyses** per service/project.
2. Bind `projectKey`, `ceTaskId`, and `analysisId` to each run.
3. Wait for each task to reach terminal state; never mix results.
4. Combine gates per policy: e.g., **ALL_REQUIRED_PROJECTS_OK**.
5. Emit an artifact matrix with outcomes, URLs, commits, scopes, and warnings.
6. If any required project lacks a report, overall status is **INCOMPLETE/BLOCK**, never skipped by default.
7. Update expected inventory whenever new modules enter the monorepo.
8. With parallel scans on one project, verify project branch/PR contexts to avoid overwrites/unintended latest analyses.

## 27. Avoiding stale dashboard results and CI caches

Conditions causing **stale results**:

- Latest scanner failed yet job stayed green via `|| true`.
- Project key pointed to the wrong server/project.
- CI loaded `report-task` metadata from a prior run.
- Webhook event mismatched task or arrived after pipeline finished.
- Shared cache/workspace across runs/trust domains.
- Dashboard viewed on main while CI scanned a PR branch.
- Commit metadata broken by shallow clones.
- Concurrent jobs across two branches polling `project_latest`.

### 27.1. Countermeasures

- Give every run isolated metadata/artifact paths; never read untrusted caches.
- Reconcile SHA, project, branch/PR, and CE task.
- Verify `serverUrl`/host allowlists.
- Never share `report-task.txt` from another job as proof.
- Before deploying, verify analysis timestamp matches revision.
- Run race tests: fire two back-to-back commits with one FAIL and one PASS gate to verify correlation.

## 28. Placing Quality Gates alongside other SAST and DAST

SonarQube is not the only tool in module **DEVSECOPS_SAST_DAST**:

| Check | Scope | Signal to wait for |
|---|---|---|
| **Semgrep SAST** | Source rules/patterns/taint per plan and config. | Scanner completed + parse/rules/coverage + findings gate. |
| **CodeQL SAST** | Databases/source/dataflow per language/build extraction. | Database/extractor coverage + query run + SARIF/report status. |
| **SonarQube SAST** | Static analysis, code quality/security, hotspots/gate. | Scanner uploaded + CE processed + **exact analysis QG**. |
| **ZAP DAST** | HTTP/runtime on staging target, auth/roles/operations. | Auth smoke + safe scan completed + evidence/coverage. |
| **API authorization tests** | BOLA/BFLA/ownership using test identities/fixtures. | Positive/negative assertions + cleanup, not 0 alerts. |

A release policy can require **all mandatory signals complete and passing**. Never treat SonarQube Quality Gate `OK` as proof ZAP reached authenticated APIs or CodeQL extracted Kotlin.

## 29. Forwarding status to notification/ticketing tools

Never send alerts saying merely "build green". Useful notifications include:

```text
Service: orders-api
Revision: <full-commit-sha>
SonarQube project: orders-api
CI run: github-run-017
Scanner upload: COMPLETED
CE task: SUCCESS
Analysis ID: <verified-analysis-id>
Quality Gate: ERROR
Failed conditions: new security issues > allowed threshold
Missing coverage: none reported by separate scope check
Owner: team-orders
Next action: open protected SonarQube issue link
```

All values are **samples**, not real SonarQube instance outputs. For sensitive findings, send ACL-protected links rather than raw source snippets/HTTP evidence.

### 29.1. Prevent spam and duplicate notifications

When CE queues or webhooks repeat, notification processors need idempotency keyed on `ceTaskId`/`analysisId`. Never spawn 50 identical tickets from polling. Transitions from `PENDING` to `SUCCESS` should log as **state transitions**, not create new security issues.

## 30. Machine-readable status template for internal integration

```yaml
# Illustrative internal schema, NOT official SonarQube JSON API.
sonar_analysis:
  ci_run_id: "github-run-017"
  repository: "org/orders-api"
  revision: "<full-commit-sha>"
  project_key: "orders-api"
  branch_or_pr: "main"
  scanner:
    state: "UPLOAD_COMPLETE"
    version: "<pinned-version>"
    token_exposed: false
  compute_engine:
    ce_task_id: "AY-demo-task-017"
    state: "SUCCESS"
    analysis_id: "<verified-analysis-id>"
  quality_gate:
    state: "ERROR"
    policy: "sonar-way-or-custom-gate"
    failed_conditions:
      - "new_security_issues"
  scope:
    code_and_profiles_checked: true
    no_required_module_skipped: true
  release_decision: "BLOCK_QUALITY_GATE_FAILED"
  evidence:
    link: "<authorized-sonar-url>"
    retrieved_at_utc: "<timestamp>"
```

### 30.1. Never trust booleans written by PRs

Values like `code_and_profiles_checked: true` or `compute_engine.state: SUCCESS` must be verified by a **trusted collector step**; never accept contributor-submitted YAML as real CI verdicts. Status retrieval must enforce valid tokens, TLS, and anti-tampering.

## 31. Fail-closed policies and time-boxed exceptions

A security pipeline must handle both **tool errors** and **code flaws**. Suggestions:

- `QUALITY_GATE_OK`: may proceed when other preconditions pass.
- `QUALITY_GATE_ERROR`: block and prioritize remediation/triage.
- `SCANNER_ERROR`, `CE_FAILED`, `TIMEOUT`: block or require manual emergency review, **never** mark security PASS.
- `COVERAGE_NOT_READY`: block if missing parts belong to required scope.
- `APPROVED_TIME_BOUND_EXCEPTION`: permits waiving one specific condition/finding per risk policy, owner, approver, scope, and TTL; still surfaces remaining risk.

### 31.1. Exceptions are not `allow_failure: true`

`allow_failure: true` or `continue-on-error: true` may be used deliberately on non-blocking telemetry jobs, yet **must never be the default path for release gates**. Emergency releases require independent approval and audit, never altering scanner scripts to always return 0.

## 32. Minimum integration tests before enabling for releases

| Test ID | Scenario | Expected |
|---|---|---|
| T01 | Clean commit, scanner/CE/Gate finish, scope met. | CI PASS. |
| T02 | Test commit introduces gate-violating issue. | CI BLOCK with condition and issue link. |
| T03 | Scanner uses wrong/expired token. | SCANNER_ERROR/BLOCK, never PASS. |
| T04 | SonarQube CE processing exceeds timeout. | Timeout/BLOCK, never use stale result. |
| T05 | CE task failed/canceled. | PROCESSING_ERROR/BLOCK. |
| T06 | Two close CI runs A/B with opposite gates. | Each job gets its matching gate via CE task/`analysisId`. |
| T07 | PR force-pushed, SHA changes. | Old check never unlocks new SHA. |
| T08 | Quality Gate OK yet scanner dropped required module. | SCOPE/HEALTH_GAP; no total security PASS. |
| T09 | GitHub check not required in branch protection. | Governance check catches enforcement gap. |
| T10 | Jenkins webhook blocked/wrong secret. | Wait fails/times out, no auto-deploy. |
| T11 | GitLab `allow_failure: true` accidentally enabled. | Policy lint/test detects and blocks release definition. |
| T12 | ZAP loses auth on staging. | DAST NOT_COVERED, independent of SonarQube QG. |

**Run negative tests only on authorized repos/demos/staging.** Never try crashing production SonarQube servers or breaking CI networks just to test timeouts.

## 33. Runbook when SonarQube Quality Gate fails to update

### 33.1. Ask the right questions in order

1. Did the CI scanner step run, and on which commit?
2. Did the scanner exit 0? Was upload/`report-task.txt` reported?
3. Does `ceTaskId` exist and belong to an authorized project/host?
4. Is the CE task `PENDING`/`IN_PROGRESS` or `FAILED`/`SUCCESS`?
5. If CE is `SUCCESS`, do `analysisId` and Quality Gate status exist?
6. Which conditions failed? Are they on new code or overall code?
7. If QG is OK on server yet CI is red, did polling/action/webhook/token/timeouts fail?
8. If CI is green yet dashboard is red, did the job actually wait for the gate?
9. If PR lacks checks, are project binding/App permissions/branch detection right?
10. Were source scope and builds accurate?
11. Were reports from another commit mixed up or cached metadata reused?
12. Were incident/ticket, owner, and repro steps logged?

### 33.2. Symptom – cause – action table

| Symptom | Possibility | Diagnosis |
|---|---|---|
| Scanner 0, gate red after deploy | Did not wait for CE/Gate. | Enable scanner wait or gate action/trusted resolver. |
| `sonar.qualitygate.wait` timeout | CE queue, network, slow server. | CE task, server status, timeout policy. |
| Scanner `401` | Expired/wrong token. | Secret scope/rotation, never log token. |
| Scanner `403` | Missing project/permissions. | Verify project permissions, token type. |
| Server gate OK, Jenkins hangs | Webhook endpoint/secret/network. | SonarQube webhook deliveries and Jenkins logs. |
| Server gate OK, GitHub PR lacks status | Project binding/App rights/status mapping. | Integration config and SHA. |
| GitLab MR lacks summary | Branch/MR analysis config or edition. | Version/entitlement, scanner logs. |
| PR gate PASS yet main gate fails | New code vs overall conditions differ. | Inspect Quality Gate config and branch context. |
| Security issues drop after upgrade | Quality profile/mode/analysis scope. | Compare versions, rule activations, exclusions. |
| Missing coverage fails gate | Test report paths or scanner scope. | CI tests/reports/sonar properties. |
| Report from old commit | Wrong task correlation. | CE task + analysisId + commit. |
| SonarQube OK, ZAP 401 | Separate DAST authentication. | Fix DAST auth, keep both gates independent. |

## 34. Incident: Quality Gate ERROR yet team wants an urgent merge

A pull request hits SonarQube Quality Gate `ERROR` due to a new security issue. The team proposes changing CI to:

```yaml
# ANTI-PATTERN: never use to bypass release gates.
quality_check:
  allow_failure: true
  script:
    - sonar-scanner -Dsonar.qualitygate.wait=false
```

This is not remediation: the pipeline strips away the core purpose of the quality gate.

### 34.1. Right handling path

1. Open exact issue/condition, inspect source path and rule.
2. Verify finding via code context and safe tests.
3. If false positive, triage with evidence and proper permissions.
4. If real finding, fix code and run regressions.
5. If temporarily unfixable, use **approved risk acceptance with TTL**, never suppressing the whole scanner.
6. Re-verify Quality Gate on the fixed commit.
7. Keep scanner/CE/coverage health gates intact.
8. Update PR checks and release decisions from trusted sources.

## 35. Incident: CE task succeeded yet PR decoration is missing

Suppose project analysis succeeded, CE has an `analysisId` and Quality Gate `OK`, yet the GitHub PR shows no status.

At least three investigation paths:

- **SonarQube project integration:** is repository bound, does App/token have check/comment permissions, right DevOps platform instance?
- **Analysis context:** did the scanner detect exact PR number, source/target branches, and commit SHA?
- **GitHub ruleset:** is the check posted under a different name from the required check, or waiting on another workflow?

**Never "fix" by rerunning scans blindly until status appears** without inspecting logs; that loads CE queues and creates hard-to-correlate analyses.

## 36. Incident: two runs race on project status

A repository receives two commits:

```text
A: scanner sent -> task A -> QG ERROR
B: scanner sent -> task B -> QG OK

Incorrect custom integration:
  get current project status -> OK
  grant deployment of A

Correct integration:
  task A -> analysis A -> ERROR -> block A
  task B -> analysis B -> OK    -> evaluate other gates for B
```

### 36.1. Lesson

To prevent stale/race bugs, **treat Quality Gate as a property of one analysis**, never a global "project is green" flag detached from builds. Even when dashboards show the latest state accurately, release pipelines require proof tied to the exact revision being released.

## 37. Practice exercise A — status classification

Given five cases:

| ID | Scenario | Task |
|---|---|---|
| A01 | Scanner upload done, CE still `PENDING`. | Should we deploy? |
| A02 | CE `SUCCESS`, Gate `ERROR` due to new issue. | Who acts? |
| A03 | Gate `OK`, old PR check belongs to pre-force-push SHA. | Is current check valid? |
| A04 | Jenkins `waitForQualityGate` times out due to blocked webhook. | Is this a security finding? |
| A05 | SonarQube Gate `OK`, ZAP hits 401 on all protected APIs. | Overall DevSecOps conclusion? |

### 37.1. Suggested solutions

- A01: **Do not deploy yet**, wait for terminal task and gate within timeout.
- A02: **Block release**, inspect failed condition/issue, fix or get policy-compliant approved exception.
- A03: **No**, must run/receive checks for the new SHA.
- A04: **CI/integration failure**, fix webhook/network/secrets; do not report SAST passed.
- A05: SonarQube SAST may be OK yet DAST is `NOT_COVERED`, fix auth and enforce coverage policies.

## 38. Practice exercise B — designing a status policy

### 38.1. Problem statement

A Java project uses SonarQube Server, GitHub Actions, and a staging ZAP job. The release owner requires:

- SonarQube Quality Gate passes on exact main commit.
- Scanner and CE report zero errors.
- Source coverage covers critical modules.
- ZAP auth smoke / negative authorization tests pass on staging.
- One legacy issue holds a time-boxed risk-policy acceptance.
- Developers cannot bypass required checks themselves.

### 38.2. Suggested solution

```yaml
# Illustrative policy — NOT a default CI/SonarQube schema.
release_gate:
  revision: "<full-sha>"
  require:
    build_tests: PASS
    sonar_scanner: UPLOAD_COMPLETE
    sonar_ce: SUCCESS
    sonar_quality_gate_for_exact_analysis: OK
    sonar_required_scope: PASS
    zap_auth_smoke: PASS
    zap_required_coverage: PASS
    api_authz_negative_cases: PASS
  exceptions:
    allow_only: "approved-specific-finding-with-TTL"
    deny:
      - "scanner-error"
      - "ce-processing-error"
      - "unverified-commit"
      - "missing-required-coverage"
  on_unknown: BLOCK
```

### 38.3. What must be tested

- Does `Quality Gate ERROR` actually fail the workflow?
- Does timeout/CE failure skip the deploy stage?
- Does a PR with changed SHA require re-checking?
- Are untrusted PRs blocked from editing workflows?
- Does an exception apply only to the approved finding without erasing scan status?
- Do ZAP test accounts hold valid fixture permissions without using production tokens?

## 39. Practice exercise C — comparing two CI designs

**Design X:**

```text
checkout -> build -> scanner upload -> deploy -> view dashboard later
```

**Design Y:**

```text
checkout exact SHA
 -> build/tests
 -> scanner upload
 -> validate CE task for same analysis
 -> wait Quality Gate OK
 -> validate scope/coverage
 -> DAST approved staging checks
 -> protected deploy
```

### Questions

1. Which design prevents deploying before CE finishes?
2. Why is scanner exit 0 insufficient?
3. If CE takes too long, what should Design Y do?
4. Does Quality Gate OK prove ZAP authz tests ran?
5. How do we prevent CI from reading an older SHA's result?
6. When switching MQR mode/quality profile, who owns re-verifying the gate?
7. Does an `Accepted` issue need audit/approval?
8. If Jenkins webhooks fail to arrive, can QG default to OK?

**Answer:** Y provides stronger correlation and fail-closed behavior. Errors/limitations must report by layer; never create blanket exceptions for missing data.

## 40. SonarQube CI acceptance checklist before enabling release blocking

| Group | Verification question |
|---|---|
| **Ownership** | Are workers/services/projects and quality gate owners clearly assigned? |
| **Analysis scope** | Are source roots/languages/modules and exclusions accurate? |
| **Build context** | Are JDK/.NET/Gradle/Maven/test reports compatible? |
| **Revision** | Are full commit SHA and branch/PR contexts verified? |
| **Scanner** | Are exit codes/report uploads/hosts/tokens verified? |
| **CE task** | Do `ceTaskId` and accurate terminal states exist? |
| **Analysis ID** | Is the gate fetched from the exact task's `analysisId`? |
| **Gate state** | Does only `OK` proceed while `ERROR` blocks? |
| **Timeout** | Missing statuses block rather than reading `project_latest`? |
| **Retries** | Are retries bounded and never retried on code issues hoping red flips green? |
| **PR decoration** | Project bound, App permissions valid, checks match exact SHA? |
| **Branch protection** | Is the status genuinely required to merge? |
| **New code** | Do PR/branch/overall conditions fit context? |
| **MQR/Standard** | Do metrics and severity mappings match server mode? |
| **Hotspots** | Are required reviews complete with evidence? |
| **Accepted issues** | Do accepts/FPs enforce permissions/approvals and risk governance? |
| **Jenkins** | Does webhook include trailing slash, secret, and suitable timeouts? |
| **GitHub/GitLab** | Are security jobs free of out-of-policy `continue-on-error`/`allow_failure`? |
| **Monorepo** | Does every required project have its own gate aggregated properly? |
| **Secrets** | Are `SONAR_TOKEN`, hosts, and `report-task` metadata handled securely? |
| **Infra errors** | Are scanner/CE/TLS/permission failures separated from code findings? |
| **DAST complement** | Are ZAP auth/scope/coverage verified independently? |
| **Audit** | Are CI run IDs, task IDs, analysis IDs, results, and failed conditions traceable? |
| **Rollout** | Tested PASS, FAIL, timeout, race, force-push, and webhook errors? |
| **Regression** | Policy re-verified after scanner/server/profile upgrades? |

## 41. Official sources to consult by version

| Document | Content |
|---|---|
| [SonarQube Server 2026.1 — Analysis parameters not settable in UI](https://docs.sonarsource.com/sonarqube-server/2026.1/analyzing-source-code/analysis-parameters/parameters-not-settable-in-ui) | `sonar.qualitygate.wait`, `sonar.qualitygate.timeout`, `sonar.scanner.metadataFilePath`. |
| [SonarQube Server 2026.1 — Quality Gates](https://docs.sonarsource.com/sonarqube-server/2026.1/quality-standards-administration/managing-quality-gates/introduction-to-quality-gates) | Quality Gate conditions, new code, PR semantics, and metric modes. |
| [SonarQube Server 2026.1 — Jenkins pipeline pause](https://docs.sonarsource.com/sonarqube-server/2026.1/analyzing-source-code/ci-integration/jenkins-integration/pipeline-pause) | `withSonarQubeEnv`, `waitForQualityGate`, webhooks/secrets, and handling multiple analyses. |
| [SonarQube Server 2026.1 — Project analysis setup](https://docs.sonarsource.com/sonarqube-server/analyzing-source-code/overview) | Build-appropriate scanners, Git/SCM history, and CI integration. |
| [SonarQube Server 2026.1 — Quality standards and new code](https://docs.sonarsource.com/sonarqube-server/2026.1/user-guide/about-new-code) | New-code definitions, PR diffs, and quality gate new-code focus. |
| [SonarQube Server 2026.1 — Managing Security Hotspots](https://docs.sonarsource.com/sonarqube-server/2026.1/user-guide/security-hotspots) | Review priority/status, risk assessment, and hotspot fixes. |
| [SonarQube Server 2026.1 — Managing issues](https://docs.sonarsource.com/sonarqube-server/2026.1/user-guide/issues/managing) | Accepted/False positive and metric impact. |
| [SonarQube Server 2026.1 — GitLab issues in DevOps](https://docs.sonarsource.com/sonarqube-server/2026.1/user-guide/issues/in-devops-platform/gitlab) | MR decoration, analysis summaries, inline annotation limits. |
| [SonarQube Community Build — CI integration overview](https://docs.sonarsource.com/sonarqube-community-build/analyzing-source-code/ci-integration/overview) | Scanner wait and quality gate checks on CI platforms. |
| [SonarQube Server 2026.1 — Networking requirements](https://docs.sonarsource.com/sonarqube-server/2026.1/server-installation/networking-requirements) | CI/DevOps/webhooks, proxies/TLS, and base URLs. |

Sources are official documentation pages; **they do not replace checking your actual server's UI/Web API Explorer and plugins**. GitHub/GitLab/Jenkins examples here must be tested in authorized lab repositories, replacing placeholders/digests and safeguarding secrets per policy.

## 42. Summary

**Integrating SonarQube into CI does not end at invoking the scanner.** SonarScanner can upload successfully while **Compute Engine is still processing**, and only after CE completes does an **analysis-specific Quality Gate** exist. Thus release pipelines must **wait for and verify the exact task/analysis/commit**, via `sonar.qualitygate.wait=true`, Jenkins `waitForQualityGate` with webhooks, or verified action/API mechanisms.

In real deployments, always keep **scanner upload**, **CE task**, **Quality Gate**, **PR decoration**, and **scan health/coverage** as distinct statuses. Gate `OK` only proves configured conditions held within scan scope; it neither removes old technical debt, nor proves excluded modules safe, nor replaces ZAP runtime verification.

For **DEVSECOPS_SAST_DAST**, a reliable CI/CD chain pairs **SonarQube** with **Semgrep/CodeQL** for rule/dataflow source analysis, and **ZAP/API tests** to test authenticated runtime behavior. **Quality Gate ERROR, scanner/CE errors, timeouts, missing required coverage, or stale analyses** must be reported accurately and blocked or routed through controlled review; never silently turned into "zero vulnerabilities". Only when CI enforces **run correlation, explicit timeouts, least privilege, fail-closed policies, and PASS/FAIL/race tests** does SonarQube status become trustworthy evidence for merge/deploy decisions.
