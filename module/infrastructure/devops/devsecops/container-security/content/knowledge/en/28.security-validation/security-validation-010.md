# Preserving Evidence, Reproducing Results, and Regression Testing

A pipeline reporting **PASS** today is not enough to prove that the image running in Kubernetes has been validated, and a screenshot reporting **DENY** yesterday is not enough for an auditor to reproduce the reason for rejection. When a Docker image tag is changed, the CVE database is updated, a Kubernetes admission policy changes versions, or Falco switches how it collects events, the same operation can produce a different result. Security can only be **verified and re-explained** when an organization prepares evidence from the right source, records test conditions, has an evaluation oracle, and runs regression tests after every change.

This lesson belongs to the **Security Validation** chapter of the **DEVSECOPS_CONTAINER_SECURITY** module. The entire container build, distribution, and runtime lifecycle — image design, vulnerability scanning, SBOM, registry, Linux privilege restriction, secrets, Pod Security/Kubernetes, runtime monitoring, and incident response — requires the same principle: **every assertion must have a scope, evidence, and re-verifiable conditions**.

> **Distinction:** **Integrity** = the stored bytes have not been altered since the hash was computed; **provenance** = who/what tool/what source produced them through a trusted process; **reproducibility** = an authorized person can repeat the check under defined conditions and obtain an equivalent conclusion; **regression** = after a change, tests still block prohibited behavior and allow valid behavior. None of these four concepts can substitute for the other three.

## Learning Objectives

After this lesson, you can:

1. Distinguish raw evidence, sanitized/redacted evidence, test reports, attestations, provenance, SBOMs, and policy decision logs.
2. Create an **evidence manifest** binding an artifact digest, commit/build ID, scanner/DB/rule version, Kubernetes context, and UTC timestamp to a specific check.
3. Compute/verify **SHA-256** checksums and explain why a hash does not verify the source, signature, scanner correctness, or absence of vulnerabilities.
4. Build an access-restricted evidence store with retention, integrity, audit trail, Secret/PII redaction, and chain of custody.
5. Reproduce a check using **fixture + inputs + toolchain + policy + environment + expected verdict**, distinguishing byte-for-byte reproducibility from decision reproducibility.
6. Design positive/negative tests for CI image gates, Kubernetes Pod Security admission, least privilege, registry trust, and runtime detection.
7. Write a **regression test** suite to prove a patch or policy change does not reopen a bypass; avoid false PASS results caused by skipped tests or unavailable checkers.
8. Complete three safe labs: storing/checksumming synthetic evidence on a lab machine, controlled server-side admission dry-run, and an offline test matrix with expected exit codes.
9. Submit a `PASS / FAIL / INCONCLUSIVE / SKIPPED` report with clear context, artifacts, and conclusion limitations.

## 1. Validation Is a Bounded Claim, Not a Green Checkmark

A valid claim should read according to the template:

> **At UTC time T**, on **cluster/build environment E**, check **K version V** applied **policy P version R** to **artifact/digest D** or workload ID W, using evidence set S, producing **verdict X**, under conditions and limitations L.

Example **using synthetic data only**:

```text
claim_id: VAL-DEMO-2026-015
claim: "Admission rejects a hostPID Pod in namespace lab with PSA Restricted"
time_utc: 2026-12-14T08:20:00Z
cluster: staging-cluster-example
namespace: security-validation-lab
policy: PodSecurity admission / enforce=restricted (configuration captured)
request: synthetic-hostpid-pod.yaml
command: kubectl create --dry-run=server -f synthetic-hostpid-pod.yaml
expected: DENY by PodSecurity
observed: DENY by PodSecurity  # only claim after observing the actual response
evidence: redacted-api-response.txt + SHA256SUMS
limitations: "No production deploy; no proof of all workload policies or running Pods"
```

Do not copy the `observed` section of the template and treat it as an execution result. If permissions are missing, the backend errors, or the source of a DENY cannot be identified, you must record **INCONCLUSIVE**—never record PASS just because "the command returned non-zero".

### 1.1 Four Questions Before Accepting a Result

| Question | Must Answer | What If Missing? |
| --- | --- | --- |
| **What was tested?** | Test ID, hypothesis, specific input, scope | Cannot compare with other results |
| **What was it tested on?** | Image digest, commit, Pod UID, cluster/context, platform | Easy to misreport the artifact |
| **Who/what tool ran the test?** | Runner identity, tool version, policy/DB revision, permissions | Cannot evaluate trustworthiness |
| **What evidence supports the verdict?** | Raw result, normalized result, exit code, timestamps, hash, storage | Cannot audit or reproduce |

### 1.2 Test Result and Control Effectiveness Are Different

- A **command succeeding** (`exit 0`) does not prove that a security control is working.
- A **Pod being DENIED** is not enough to prove **Pod Security Admission** blocked it: it could be due to RBAC, quota, an image verifier, or an API timeout.
- A **scanner printing zero CVEs** does not prove an image has no vulnerabilities; it could have scanned the wrong digest or used a stale DB.
- A **loaded Falco rule** does not prove the sensor saw events on the right node or that alerts reached the SIEM.
- A **Deployment Ready** state does not prove the imageID matches the signed digest or that every replica was upgraded.

Therefore, the test oracle must examine the **reason** (policy/engine/rule ID) and the **subject** (digest/Pod UID/node), not just the exit code.

## 2. From Evidence Source to Audit-Ready Record

```mermaid
flowchart LR
    A["Source: CI / registry / cluster / sensor"] --> B["Capture with scope & timestamp"]
    B --> R["Raw evidence → access-restricted vault"]
    B --> C["Sanitize + classify data"]
    C --> D["Redacted working copy"]
    R --> E["Hash + manifest + provenance"]
    D --> E
    E --> F["Review + sign/approval per policy"]
    F --> G["Retention + access audit"]
    G --> H["Reproduce / regression / incident review"]
```

**Raw** means data from the source in the state it was collected, which does not guarantee the origin is authentic or was not manipulated **before collection**. Therefore, you must add the collector identity, log source, timestamp, version, and chain of custody. If a raw artifact contains Secrets/PII, store it only in an authorized evidence vault; standard reports must use the **redacted copy with a separate ID/hash**.

### 2.1 Classification of Evidence Types

| Type | Examples | Supported Claim | Does Not Prove on Its Own |
| --- | --- | --- | --- |
| Source/build provenance | Commit SHA, builder ID, attestation, workflow revision | Artifact was produced from a verified process/source | No runtime bugs; base image still supported |
| Image identity | OCI index/manifest digest, imageID, platform | Checked the right artifact | CVEs or exploitability |
| SBOM | SPDX/CycloneDX per image digest | Components recorded at generation time | Absolute completeness; vulnerabilities patched |
| Scanner result | Finding ID, severity, DB update, tool config | Findings according to specific data and policy | No unknown CVEs remain or database always accurate |
| Signature verification | Signer identity, trust policy, verification result | Artifact/digest trusted per root/verification policy | Publisher still supports it or workload is safe |
| CI gate decision | Rule ID, input digests, exit status, logs | Pipeline decided according to rule | Admission/runtime actually enforces it |
| Kubernetes admission | Request, dry-run mode, policy ID, API response | API accepted/rejected the tested request | All running Pods are compliant |
| Kubernetes state | Pod UID, node, runtime imageIDs, controller refs | Workload is in the reported state | Future state; absence of drift |
| Runtime telemetry | Falco event, node/container, rule revision | Behavior matched rule on observed source | Exploited, exfiltrated, or every node monitored |
| IAM/network audit | API actor, role, flow/DNS | Identifies certain identity/network activities | No activity outside log scope |
| Chain of custody | Actor/time/transfer/action/storage | Storage/handoff process recorded | Original artifact created properly if collector untrusted |

### 2.2 Evidence Trust Hierarchy

Prioritize records from sources with authentication, retention, and tamper protection; store raw evidence in an access-restricted repository before generating charts/summaries. A browser screenshot can help explain context, but should not be the sole source when **signed attestations, CI execution records, admission audit events, or hashed log artifacts** exist.

In many systems, **logs can contain attacker-controlled input**: command lines, HTTP paths, filenames, container labels. Do not treat the string `PASS` from an application log as a gate conclusion, and do not execute commands copied from evidence without reviewing them first.

## 3. Immutable Identification: Store the Exact Artifact, Not Just the Tag

### 3.1 OCI Image Index and Child Manifest

```text
registry.example.invalid/team/api:prod                  # mutable tag
registry.example.invalid/team/api@sha256:<index-digest> # immutable multi-platform index
registry.example.invalid/team/api@sha256:<child-digest> # immutable platform manifest
```

In a multi-architecture image, `linux/amd64` and `linux/arm64` may use different manifests. A scanner might scan one platform while the node actually runs another; `.status.containerStatuses[].imageID` reported by the CRI has a format that does not necessarily match the requested image index digest string. To prove the right artifact, store the **repository, index digest, platform/child digest if applicable, node architecture, runtime imageID, and mapping method**.

Do not use the `latest` tag or build time as an immutable identifier. Re-tagging can detach prior scan/signed evidence from the artifact actually running.

### 3.2 Evidence for Both Desired and Observed State

- **Desired:** GitOps manifest/Helm values, Deployment/StatefulSet/DaemonSet/Job/CronJob template refs, image digest in policy.
- **Observed:** Pod UID/container ID, runtime imageID, node, image pull outcome, timestamp, current Pod state.
- **Supply chain:** signed SBOM/provenance, scanner report, verified base/runtime lifecycle evidence, registry promotion.
- **Control plane:** admission request/response, policy binding/revision, RBAC identity, API audit ID.

Admission for **CREATE of a new Pod** does not prove that a Pod already running since yesterday automatically meets the new policy. Regression must include **checking live workloads** when the goal is cluster-wide remediation.

### 3.3 Provenance Chain Pattern for Reconciliation

```mermaid
flowchart LR
    C["Source commit SHA"] --> B["CI run ID + attempt"]
    B --> A["OCI digest + platform"]
    A --> S["SBOM + scan DB version"]
    A --> P["Signature + provenance"]
    S --> G["Release gate + policy revision"]
    P --> G
    G --> K["K8s admission/audit"]
    K --> R["Pod UID + runtime imageID"]
    R --> T["Falco/runtime rule & sensor evidence"]
```

If these IDs cannot be linked, record **GAP** rather than claiming all layers verified the same image.

## 4. Integrity: Hash, Signature, and Provenance Serve Different Functions

### 4.1 SHA-256 Protects Byte Integrity After Collection

Example in a lab directory **containing synthetic data only**:

```bash
printf '%s\n' 'SYNTHETIC_TEST_RESULT=DENY_EXPECTED' > decision.txt
sha256sum decision.txt > SHA256SUMS       # Linux/WSL
sha256sum -c SHA256SUMS                   # PASS when bytes have not changed
```

On macOS you can use `shasum -a 256` and `shasum -a 256 -c`. Do not use short checksums or filenames as integrity evidence for content. If a checksum mismatches, **preserve the original file, record the mismatch, and investigate**—do not edit the hash to match the altered file.

### 4.2 Limitations of Hashes

SHA-256 does not on its own answer who created the file, why the file is accurate, whether the scanner actually ran, or whether the file was tampered with **before hashing**. To raise confidence, you need:

1. Collector identity, tool version, source endpoint, UTC timestamp, and log/audit trail.
2. A manifest specifying the **set of files** covered by the hashes, with size/encoding and data classification.
3. Storage with access restrictions, versioning/immutability, or tamper-resistance per policy.
4. A signature or attestation binding the manifest to a signer/trust root when appropriate.
5. Records of who accessed/transferred/transformed the evidence; redacted copies get separate hashes.
6. Cross-checking against independent sources (e.g., registry digest and Kubernetes imageID, CI + cluster audit).

### 4.3 Signature Verification Also Has Conditions

A verification result of PASS is only meaningful when the organization verifies the **signer identity, certificate/trust policy, target digest, attestation predicate, and validity period/trust root** according to procedure; merely seeing a signature without checking identity/policy is insufficient. A signed artifact can still contain CVEs, secrets, or an EOL base OS.

## 5. Minimum Metadata of an Evidence Manifest

A manifest is a structured index used to look up inputs, checks, outputs, and chain of custody. It is **not** a Kubernetes CRD in the following example:

```yaml
schemaVersion: "security-evidence/v1-demo"
evidenceId: "SEV-SYNTHETIC-001"
classification: "TRAINING_SYNTHETIC"
collectedAtUtc: "2026-12-14T08:20:00Z"
collector:
  identity: "training-ci-runner"
  tool: "approved-test-runner"
  version: "record-exact-version"
context:
  environment: "staging-example"
  cluster: "staging-cluster-example"
  namespace: "security-validation-lab"
  nodeArchitecture: "linux/amd64"
artifact:
  sourceCommit: "<real-commit-sha-in-production>"
  ciRunId: "mock-run-001"
  ciRunAttempt: 1
  imageIndexDigest: "sha256:<index-digest>"
  childManifestDigest: "sha256:<platform-manifest-digest>"
  imageIdObserved: "runtime-reported-id-when-available"
control:
  id: "POD-SECURITY-RESTRICTED"
  policyRevision: "policy-revision-recorded"
  verifierVersion: "record-exact-version"
  scannerDbTimestampUtc: null
test:
  id: "PSA-HOSTPID-NEGATIVE"
  fixtureSha256: "sha256-of-exact-input-bytes"
  expected: "DENY_BY_POD_SECURITY"
  observed: "NOT_EXECUTED_IN_THIS_EXAMPLE"
  status: "INCONCLUSIVE"
artifacts:
  - path: "redacted-api-response.txt"
    sizeBytes: 0
    sha256: "<hash-of-exact-file-bytes>"
    sensitivity: "review-before-sharing"
storage:
  vaultEvidenceId: "approved-vault-reference"
  retentionClass: "according-to-organization-policy"
  accessGroup: "security-reviewers"
custody:
  - actor: "training-ci-runner"
    action: "collected"
    atUtc: "2026-12-14T08:20:00Z"
```

Placeholder values only illustrate the schema; **do not fill in PASS and submit it as a real result**. In production, source commit, run attempt, hashes, digests, timestamps, policy version, and storage location must be retrieved/generated from trusted sources; `sizeBytes` must match actual bytes, not 0 when content exists. The record must include the ID/revision of **each** scanner/SBOM/attestation if the claim relies on them.

### 5.1 Watch Out for Multiple Representations of Results

A piece of evidence may have **raw JSON**, a **normalized verdict**, a **human-readable summary**, and a **sanitized copy**. Name and hash each version separately; do not edit raw data and still label it "raw". Hash each file **before and after transfer**, recording timestamps/actors. Metadata/retention must comply with personal data rules and organizational regulations.

## 6. Controlled Evidence Storage: Confidentiality Is as Important as Integrity

A `kubectl describe pod` output, scanner report, or `docker inspect` may contain hostnames, internal paths, ServiceAccount names, environment variables, registry credentials, or customer-related data. Putting full raw output into a public artifact creates a **new vulnerability during validation**.

### 6.1 Information Classification and Storage Locations

| Class | Example Content | Storage and Permissions |
| --- | --- | --- |
| `PUBLIC_DEMO` | Synthetic fixture, fake digest, fake Pod, open test code | Lab repo with no credentials |
| `INTERNAL_REPORT` | IDs, sanitized verdict, finding counts, CI reference | Internal report, engineering teams on a need-to-know basis |
| `SENSITIVE_EVIDENCE` | Raw logs, internal endpoints, detailed scanner findings, command lines | Evidence vault restricted to security/platform reviewers |
| `RESTRICTED_SECRET` | Tokens, kubeconfig, private keys, cloud credentials, memory dumps potentially containing PII | Do not include in normal reports; handle via separate IR/vault/legal process |

**Do not store real Secrets to "prove Secrets are protected."** Tests should use fake data, mock credentials, or verify policy/RBAC via metadata only. Do not paste raw SBOM/scanner logs into public issues if they contain internal details or expose sensitive packages/attack surfaces.

### 6.2 Evidence Vault Requirements

- **Integrity and access:** least-privilege IAM, multi-factor authentication for accessors, object versioning/Object Lock/WORM when required, hash manifests, and audit logs.
- **Availability:** storage independent of ephemeral runners; deleting a CI runner must not delete reports saved under retention.
- **Confidentiality:** encryption in transit and at rest, data classification, redaction or tokenization for wider distribution.
- **Auditability:** uploader/downloader identity, UTC timestamps, checksums, access reasons, and retention changes.
- **Durability:** retention per organizational/legal requirements, backups, tested restore procedures.
- **Deletion:** delete only after retention expires per policy; legal hold/incident preservation may require longer retention.
- **Provenance:** artifact names and links include CI run ID, attempt, Git commit, digest, and policy revision — do not rely on mutable URLs pointing to "latest".

### 6.3 Chain of Custody and Accountable Roles

| Transition | Record to Keep |
| --- | --- |
| Capture | Collector identity, source, exact command/API request, UTC time, tool version, data classification |
| Hash | Relative file path, byte count, SHA-256, manifest version, creator |
| Upload | Vault object ID, server receipt/time, uploader, transport, and verified integrity |
| Review | Analyst, raw/sanitized version, queries and conclusions, ticket ID |
| Transfer | Sender/receiver, timestamp, reason, hash verification before/after |
| Archive/delete | Retention class, legal hold, approver, deletion event/identifier |

A hashed file can still be modified **before** the collector reads it from the source; an actor with permission to modify both the raw file and the manifest simultaneously can hide tampering. Protect the manifest using an **independent trust root** (e.g., signed attestation, object immutability, vault receipt) when risk requires it.

## 7. Reproducibility: Reproduce Conditions, Not Just Re-run Commands

### 7.1 Three Different Levels of Reproducibility

| Level | What Must Match | Example | Limitations |
| --- | --- | --- | --- |
| **Byte-for-byte** | Identical output bytes or artifact digest | Reproducible build with controlled lockfiles/toolchain/environment | Timestamps, randomness, file ordering, and build environment can alter the hash |
| **Semantic/decision** | Same conclusion and reason code on fixed input/policy | Image gate DENYs old digest, ALLOWs approved digest | Log order/timestamps may differ; live scanner DB needs a snapshot |
| **Behavioral** | Same observable security control behavior | K8s admission blocks hostPID Pod in lab namespace | Admission chain, RBAC, cluster version, webhooks, and CNI may differ |

**Do not demand exact byte identity** for every runtime event: PIDs, Pod UIDs, IPs, timestamps, and log ingestion latency naturally vary. Separate **invariants to compare** (rule ID, DENY source, input digest, exit code, expected fields) from **expected variance**.

### 7.2 Variables to Freeze or Record

| Input Group | Examples to Pin/Record |
| --- | --- |
| Source | Commit SHA, lockfiles, Dockerfile, build context identity |
| Image | Repository, manifest digest/index/platform, base image digest |
| Builder | Builder version, Docker/BuildKit version, runner OS/architecture, allowed env |
| SBOM | Generator version, format/schema, image digest, timestamp |
| Scanner | Scanner version, enabled policies, vuln DB snapshot/update time, ignore file/expiry |
| Signature/trust | Cosign/verifier version, signer identity, trust root, policy revision |
| Kubernetes | API/server version, context/cluster ID, namespace labels, admission configs, policy revision, RBAC identity |
| Runtime | Node OS/kernel/CRI, container imageID, seccomp/LSM, Falco sensor/ruleset revision |
| Network/cloud | CNI mode, NetworkPolicy set, cloud IAM/workload identity policy, time/window |
| Test | Fixture source/hash, expected output reason, test code SHA, command flags, timeout |

Do not print the entire runner environment or Docker container `Env` to "pin conditions": they may contain tokens. Store an **allowlist of variables affecting the check** and references to the secret manager (never values).

### 7.3 Same Image, Different Scanner Conclusions: Root-Cause Analysis

For example, the same digest `sha256:...` scanned on day T and day T+14:

- CVE DB added an advisory: a **new finding** may be a legitimate intelligence update, not proof the image changed.
- Scanner updated detection logic: version/ruleset changed; distinguish an improvement from a false positive.
- Base image OS has a vendor backport: a scanner that does not read the right advisory source may conclude incorrectly.
- One scan checked `linux/amd64`, the next scanned `linux/arm64`: two different artifacts under the same index.
- DB download error: **CHECK_ERROR**, not 0 findings.
- Ignore/suppression changed: `PASS` might just mean the policy was relaxed; keep suppression records/TTLs.

Therefore, to **reproduce an old decision**, use the preserved scanner DB/policy/fixture snapshot if the tool supports it. To **assess current safety**, re-run with the latest approved CVE feed and record this as a **different-point-in-time** result—do not compare raw JSON hashes and treat divergence as a bug.

## 8. Check Structure: Fixture, Oracle, Assertion, Evidence

A good security test must have at least:

1. **Stable ID** (e.g., `PSA-HOSTPID-DENY`).
2. **Hypothesis** about a specific control and protection path.
3. **Reproducible fixture/input** (manifest, synthetic image reference, fake policy record).
4. **Preconditions**: namespace, version, RBAC, scanner health, approved environment.
5. **Action**: the actual check run with a timeout and least privilege.
6. **Expected verdict**: `ALLOW`/`DENY`/`HOLD` and **reason/source**.
7. **Observed evidence**: exit code, redacted stdout/stderr, API response, timestamps, IDs.
8. **Assertion**: compare expected/observed, not just whether the command ran.
9. **Cleanup/side effects**: resources created, risks, and post-cleanup verification.
10. **Limitations**: what the test covers and what it does not cover.

### 8.1 Standardized Outcomes

| Test Status | When to Use | How CI Should Handle It |
| --- | --- | --- |
| `PASS` | Action ran and assertion matched the right reason/subject | May proceed if other gates pass |
| `FAIL` | Assertion failed or control did not block prohibited behavior | Stop promotion |
| `INCONCLUSIVE` | No reliable data, backend timeout, missing permissions, or unattributable reason | HOLD, investigate source/conditions |
| `SKIPPED` | Test intentionally skipped because rule/platform does not apply, with reason | Must not default to PASS |
| `NOT_APPLICABLE` | Control not relevant per approved scope, reason recorded | Does not reduce target coverage |
| `APPROVED_EXCEPTION` | Valid scoped/TTL risk acceptance for a **specific rule** | Conditional decision with audit and follow-up |

In practice, `DENY` can be a **PASS** for a **negative test**, while `ALLOW` can be a **FAIL** if the test is exercising a blocking policy. Name verdicts clearly: `EXPECTED_DENY_OBSERVED` instead of just boolean `true`.

### 8.2 Container Security Test Matrix

| Control | Positive (must allow/detect) | Negative (must block/not misclassify) | Core Evidence |
| --- | --- | --- | --- |
| Image trust | Digest signed by approved signer | Different digest/unsigned | Digest, signer, verifier policy, reason |
| SBOM/CVE gate | Image meets policy at approved DB snapshot | Image fixture has policy-prohibited advisory | Scanner version/DB ID, rule, finding |
| EOL lifecycle | Image has support evidence | EOL or UNKNOWN digest | Vendor support source, digest, gate verdict |
| Pod Security | Valid Restricted Pod accepted by admission | `hostPID: true`/privileged request denied by PSA | Admission response **including policy name** |
| RBAC | Observer allowed `get pods` | Observer denied `get secrets`/`pods/exec` | Identity, `auth can-i`, context |
| Container runtime | App has no privileged/host mounts | Policy detects/attempts to block violating manifest | SecurityContext, admission/rule ID |
| Registry promotion | Only scanned/signed digest promoted | Mutable tag/unverified digest rejected | CI run + registry audit |
| Falco | Synthetic marker triggers expected alert on right container/node | Absent marker produces no **new lab alert** | Rule revision, event time, sensor coverage |
| Network controls | Permitted flow passes policy | Hypothetical prohibited flow blocked per lab CNI test | CNI policy/flows, do not open public test |
| Secret handling | App receives secret from approved channel | No values exposed in layers/logs/artifacts | Metadata review/synthetic secret canary |

**Do not perform attacks** such as reading `/etc/shadow`, extracting ServiceAccount tokens, opening the Docker socket, exploiting host privileges, or scanning production to generate "negative evidence." Use synthetic manifests, dry-run, mock scanner inputs, and approved marker alerts.

## 9. Regression: Fixed Flaws Must Stay Blocked After Changes

### 9.1 Security Regression Differs from Functional Regression

Functional regression checks that an API/service still works after a change. Security regression checks that **security constraints have not weakened**: for example, after updating a K8s admission chart, `hostPID` Pods are still DENIED; after changing a base image, signature verification is not bypassed; after tuning Falco, valid markers are still detected and negative markers do not false-alert.

A regression suite needs **positive + negative + error paths**, because if you only test DENY, a "block everything" bug can also make tests green; if you only test ALLOW, a disabled policy also makes tests green.

### 9.2 Mapping Changes to Required Tests

| Change Type | Must Re-run at Minimum |
| --- | --- |
| Base image/runtime upgrade | SBOM/scan/sign, app compatibility, rootless/cap-drop, startup, trust refs |
| Scanner/DB/ignore file update | Known-vulnerable synthetic fixture, clean fixture, DB unavailable path |
| Cosign trust root/attestation update | Trusted signer accepted, untrusted signer rejected, wrong digest denied |
| Helm/admission webhook upgrade | PSA positive/negative, webhook availability/failure mode, namespace match/bypass |
| Falco ruleset/driver/kernel update | Sensor Ready + driver health, marker alert, negative noise, node coverage |
| RBAC/ServiceAccount change | `get pods` allowed, `pods/exec`/`secrets` denied, escalation checks |
| Kubernetes cluster upgrade | API server admission semantics, RBAC, CSI/CNI, policy versions, runtime |
| Registry migration/promotion | Immutable digest match, cross-registry signatures, pull authorization |
| Emergency exception issuance/expiry | Allowed only within scope/TTL, DENY after expiry, existing workload reconciliation |

### 9.3 Time Windows

Record `lastVerifiedAtUtc`, `policyEffectiveAtUtc`, `scannerDbUpdatedAtUtc`, and `admissionEventAtUtc`. When an exception expires, rejecting **new requests** does not automatically revoke old Pods. Regression for "no old images remain" must check **both controller templates and runtime imageIDs** within scope.

## 10. CI/CD Evidence and How to Avoid False Greens

### 10.1 Pipelines Must Preserve Checker Failures

Common mistakes leading to **false greens**:

- Setting `continue-on-error: true` and only inspecting the step conclusion, which was overwritten to success.
- Scanner timeout returns an empty file; a script treats "0 findings" as PASS.
- Test command did not run due to an `if`/matrix filter, yet the report still marks passed.
- Unit test only checks that JSON has a `status` field without verifying trust provenance/reason.
- Artifact upload runs after failure, but missing files only trigger a warning under `if-no-files-found`.
- Workflow allows someone to overwrite output `PASS` or set `ALLOW_BYPASS=true` from an untrusted PR.
- Gate checks an image tag before promotion, then a different digest is deployed later.

### 10.2 Pattern Workflow for Checking Results and Storing Synthetic Evidence

```yaml
name: Synthetic security validation
on:
  workflow_dispatch:
jobs:
  validate:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Checkout reviewed code
        uses: actions/checkout@v4 # Production: pin full action commit SHA.
      - name: Run synthetic validation
        id: gate
        continue-on-error: true
        run: |
          set -euo pipefail
          bash ./training/run-security-tests.sh
      - name: Upload sanitized evidence
        if: always()
        uses: actions/upload-artifact@v4 # Pin SHA/version in production.
        with:
          name: security-evidence-synthetic
          path: |
            training/out/manifest.yaml
            training/out/SHA256SUMS
            training/out/report-sanitized.txt
          if-no-files-found: error
          retention-days: 7
      - name: Enforce actual gate result
        if: always()
        env:
          GATE_OUTCOME: ${{ steps.gate.outcome }}
        run: |
          set -euo pipefail
          if [ "$GATE_OUTCOME" != success ]; then
            echo "HOLD: test failed, skipped, unavailable or inconclusive" >&2
            exit 1
          fi
```

**Structural pattern, not directly runnable:** the script `training/run-security-tests.sh` is a **placeholder**, is not included in this lesson, and must not be fabricated by workers. `retention-days: 7` is a demo value, **not a standard retention policy**. Artifact upload may run even when validation fails to preserve evidence, but it **must not** turn a promote job into success; the deploy job must depend on `validate` succeeding. `steps.gate.outcome` reflects the status before `continue-on-error`, whereas `conclusion` can be altered. In practice, **`continue-on-error` is often unnecessary** if the runner has a properly designed `if: always()` evidence upload step.

### 10.3 Safe CI Evidence When Code Comes from Untrusted PRs

- Do not grant cloud/registry credentials or private signing keys to workflows executing arbitrary code from untrusted forks.
- Grant minimal permissions to `GITHUB_TOKEN`/runners, and separate build/test workflows from approval-gated sign/promote workflows.
- Pin workflows/actions/tool images by digest/full commit SHA wherever possible, storing provenance and runner image IDs.
- Do not use artifacts uploaded/downloaded from untrusted PRs as executable scripts in a privileged deploy job.
- If using OIDC/cloud identity, restrict issuer/audience/repository/ref/environment claims.
- Redact logs/evidence before upload; still retain raw evidence in the vault per policy when required.

### 10.4 Pipeline Verification Is Not a Full-Environment Audit

A CI PASS only proves the checks ran against that pipeline/policy at that moment. Admission may differ across clusters, runtime nodes may run different platforms, Falco may have coverage gaps, and GitOps may drift. You must link **CI evidence → registry digest → Kubernetes controller/Pod imageIDs → runtime events** for end-to-end proof.

## 11. Lab Environment Preparation and Safety Boundaries

The three labs below are independent and designed to be practiced **without using real credentials, reading Secrets, scanning networks, exploiting vulnerabilities, or modifying production policies**.

| Lab | Where to Run | Prerequisites | What Not to Do |
| --- | --- | --- | --- |
| **A — Hash and custody** | Linux/macOS/WSL lab machine, Bash + SHA-256 tool | Write permission to a temp directory for synthetic fixtures | Do not hash/log `~/.kube`, `~/.ssh`, tokens, or user data |
| **B — Admission dry-run** | **Authorized** Kubernetes staging/lab | Namespace `enforce=restricted` verified by platform; permission to dry-run create Pods | Do not create real privileged Pods, modify PSA labels, or touch production webhooks |
| **C — Regression matrix** | Lab machine Bash, completely offline | Synthetic script/fixtures and write permission to a dedicated lab directory | Do not call registries/cloud/clusters; do not use this script as a production gate |

**Reporting rule:** record `PASS` if the assertion holds and the source is verified; `FAIL` if the assertion fails; `INCONCLUSIVE` if permissions are missing, sensors/policies are absent, or connections error; `NOT_RUN` if you only read the instructions without executing them. Never ignore `INCONCLUSIVE` to turn a report green.

If you do not have a lab cluster, still complete Labs A and C, walk through Lab B on the YAML fixtures, and record **NOT_RUN**; never borrow a production kubeconfig just to "complete the lab."

## 12. Lab A — Collect Synthetic Evidence, Hash, and Detect Changes on a Copy

### 12.1 Objective and Prerequisites

Objective: create a simple evidence record, store it in a directory accessible only to the practitioner, compute SHA-256 checksums, verify them, and prove that **a single byte change on a copy** causes verification to fail. This exercise demonstrates **integrity from collection time**; it does not create a signed attestation or prove an image is real.

Prerequisites: Bash on Linux/macOS/WSL, `mktemp`, `date`, `printf`, `cp`, and `sha256sum` (Linux/WSL) or `shasum -a 256` (macOS). No Docker/Kubernetes/Internet required.

### 12.2 Create Synthetic Fixtures and Record

```bash
set -euo pipefail
umask 077

EVIDENCE_DIR="$(mktemp -d "${TMPDIR:-/tmp}/security-evidence-lab.XXXXXXXX")"
printf 'Evidence dir: %s\n' "$EVIDENCE_DIR"

printf '%s\n' \
  'input_type=synthetic' \
  'artifact_id=sha256:FAKE_DIGEST_NOT_AN_IMAGE' \
  'policy_revision=demo-policy-v1' \
  'tool_version=demo-verifier-v1' \
  > "$EVIDENCE_DIR/input.txt"

printf '%s\n' \
  'test_id=DEMO-DENY-001' \
  'expected=DENY' \
  'observed=DENY' \
  'reason=synthetic_denied_policy' \
  > "$EVIDENCE_DIR/decision.txt"

printf 'collectedAtUtc=%s\n' "$(date -u +'%Y-%m-%dT%H:%M:%SZ')" \
  > "$EVIDENCE_DIR/metadata.txt"
printf 'collector=%s\n' 'authorized-training-user' \
  >> "$EVIDENCE_DIR/metadata.txt"

test -s "$EVIDENCE_DIR/input.txt"
test -s "$EVIDENCE_DIR/decision.txt"
test -s "$EVIDENCE_DIR/metadata.txt"
```

The `observed=DENY` and `artifact_id` fields are only **sample data written by the learner**—no Docker, image, CI gate, or admission was actually verified. Do not interpret this record as a `PASS` for production security.

### 12.3 Generate SHA-256 Manifest and Verify

```bash
(
  cd "$EVIDENCE_DIR"
  if command -v sha256sum >/dev/null 2>&1; then
    sha256sum input.txt decision.txt metadata.txt > SHA256SUMS
    sha256sum -c SHA256SUMS
  elif command -v shasum >/dev/null 2>&1; then
    shasum -a 256 input.txt decision.txt metadata.txt > SHA256SUMS
    shasum -a 256 -c SHA256SUMS
  else
    echo 'INCONCLUSIVE: approved SHA-256 tool missing' >&2
    exit 1
  fi
)
```

**Expected:** every file returns `OK`. If it fails due to a missing tool, file permissions, or I/O, record `INCONCLUSIVE` rather than claiming tampered evidence. If a hash mismatches even though files were collected properly, record `FAIL integrity`; do not rewrite the hash to match.

**Limitation:** `SHA256SUMS` does not hash itself. In real operations, the manifest must be signed/registered in an evidence vault with an independent receipt/audit; do not assume a manifest in the same directory cannot be modified.

### 12.4 Negative Test: Modify Only the Copy, Keep Original Intact

```bash
TAMPER_DIR="$(mktemp -d "${TMPDIR:-/tmp}/security-tamper-copy.XXXXXXXX")"

cp "$EVIDENCE_DIR/input.txt" "$EVIDENCE_DIR/decision.txt" \
   "$EVIDENCE_DIR/metadata.txt" "$EVIDENCE_DIR/SHA256SUMS" \
   "$TAMPER_DIR/"

# Modify the COPY, not the original evidence.
printf '%s\n' 'unauthorized_change=1' >> "$TAMPER_DIR/decision.txt"

if command -v sha256sum >/dev/null 2>&1; then
  if (cd "$TAMPER_DIR" && sha256sum -c SHA256SUMS) >/dev/null 2>&1; then
    echo 'FAIL: tampering was not detected' >&2
    exit 1
  fi
elif command -v shasum >/dev/null 2>&1; then
  if (cd "$TAMPER_DIR" && shasum -a 256 -c SHA256SUMS) >/dev/null 2>&1; then
    echo 'FAIL: tampering was not detected' >&2
    exit 1
  fi
else
  echo 'INCONCLUSIVE: no SHA-256 tool' >&2
  exit 1
fi

echo 'PASS: checksum mismatch detected on tampered COPY'
```

**Positive:** original evidence `sha256sum -c` returns PASS. **Negative:** modified copy causes non-zero checksum verification. These are two distinct assertions, and both must hold. Re-check the hashes in `EVIDENCE_DIR` after the negative test to verify the original remains intact.

### 12.5 Bounded Cleanup and Preservation

```bash
# Delete only the copy created in step 12.4; do not use rm -rf.
rm -- "$TAMPER_DIR/input.txt" "$TAMPER_DIR/decision.txt" \
  "$TAMPER_DIR/metadata.txt" "$TAMPER_DIR/SHA256SUMS"
rmdir -- "$TAMPER_DIR"

# Keep the synthetic evidence directory to submit to the instructor, then
# delete individual files and rmdir when authorized—never delete arbitrary directories.
printf 'Synthetic source evidence retained: %s\n' "$EVIDENCE_DIR"
```

**Do not use** this output as incident evidence. For real evidence, transfer it to a vault with retention, receipts, access audits, and legal hold when needed; `/tmp` is not an evidence vault. If your terminal/session is lost, the `EVIDENCE_DIR` variable disappears: retrieve the path from your own notes and verify ownership before cleanup.

### 12.6 Lab A Result Sheet

| Test | Expected | PASS When |
| --- | --- | --- |
| Fixture scope | 3 synthetic text files, no Secrets | Right lab path and synthetic content |
| SHA-256 source | All 3 files match manifest | 3 `OK` messages |
| SHA-256 tampered copy | Copy mismatches | Non-zero exit code and control PASS message |
| Original unaffected | Source hashes still match | Re-verified in `EVIDENCE_DIR` |
| Storage semantics | Understands lab directory is not a vault | Report explicitly states limitations |

If a check did not run due to missing commands/permissions, do not "fill in expected PASS"; record `INCONCLUSIVE/NOT_RUN` accordingly.

## 13. Lab B — Kubernetes Admission: Positive/Negative Server-Side Dry-Run

### 13.1 Why Use Server-Side Dry-Run?

`kubectl create --dry-run=server` sends an API request to kube-apiserver to execute the relevant **validation/admission steps** without **persisting the Pod object**. It is suitable for testing many policies without creating running workloads. However:

- The check depends on **RBAC, namespace labels, admission chain, version, and webhook dryRun support**. If a webhook rejects a request because it does not support dry-run or another controller errors, that is not evidence that PSA enforcement PASSED.
- Dry-run can generate audit logs and invoke external admission services; use it only when authorized, and do not generate load or unintended side effects.
- An **ALLOW dry-run** result does not prove kubelet can pull the image/start the Pod or that runtime NetworkPolicy is enforced.
- Policies can differ across namespaces/staging/production; do not use one chosen namespace to represent the entire cluster.

### 13.2 Prerequisites and Guards

- A Kubernetes **lab cluster/namespace** assigned by platform. Admin verifies the namespace has `pod-security.kubernetes.io/enforce=restricted` and an appropriate Pod Security Standards version; learners **do not modify labels themselves**.
- The practitioner has `create pods` in the lab namespace, without needing `pods/exec`, `get secrets`, node access, or `cluster-admin`.
- `kubectl` CLI, Bash on Linux/macOS/WSL; manifest files containing a demo image permitted by policy.
- Do not test on production; if an environment is unavailable or PSA cannot be verified, record `NOT_RUN`.

```bash
set -euo pipefail

kubectl config current-context
NS="security-validation-lab" # Replace with the namespace confirmed by platform.
kubectl auth can-i create pods -n "$NS"

# No need to get namespace if Role lacks cluster-scoped permissions.
# Ask platform to provide PSA enforce=restricted evidence if needed.
```

**STOP** if the context is not a lab, the namespace is not assigned, or `can-i` returns anything other than `yes`. If the API times out, the auth result is `INCONCLUSIVE`, not "PSA blocked it."

### 13.3 Positive Fixture — Valid Restricted Pod

Create `pod-allow.yaml` in your **own practice directory**, without writing extra files into the course material directory:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: psa-validation-positive
  labels:
    app: psa-validation
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: observer
      image: busybox:1.36.1 # LAB; production pin verified digest.
      command: ["sh", "-c", "printf 'synthetic-ok\n'"]
      resources:
        requests:
          cpu: "10m"
          memory: "16Mi"
        limits:
          cpu: "50m"
          memory: "32Mi"
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

The manifest contains no host mounts, Secrets, host namespaces, or published ports. The demo image tag is chosen only to illustrate structure; image pulling is not required for server-side dry-run. **Whether admission PASSes also depends on other policies** in the cluster.

### 13.4 Negative Fixture — Add Only `hostPID: true`

Create `pod-deny.yaml` with the remaining security fields identical to the positive fixture; change only the Pod name and add **one** attribute prohibited by Restricted. No privileged container is needed to test:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: psa-validation-negative
  labels:
    app: psa-validation
spec:
  hostPID: true
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: observer
      image: busybox:1.36.1
      command: ["sh", "-c", "printf 'synthetic-ok\n'"]
      resources:
        requests:
          cpu: "10m"
          memory: "16Mi"
        limits:
          cpu: "50m"
          memory: "32Mi"
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

This is a **non-persisted synthetic API request**; it does not create a `hostPID` Pod on the cluster. If the negative case is ALLOWED, it could mean **the policy is not enforced, the namespace scope differs, or the wrong request was run**; investigate the cause rather than deploying a real Pod to "test for sure."

### 13.5 Run Dry-Run and Cross-Check the DENY Source

```bash
# Read/permission-test command, does not persist Pod via server-side dry-run.
kubectl create -n "$NS" --dry-run=server \
  -f pod-allow.yaml -o name

# Run ONLY if positive PASSES and platform confirmed the policy on the namespace.
set +e
DENY_OUTPUT="$(kubectl create -n "$NS" --dry-run=server \
  -f pod-deny.yaml -o name 2>&1)"
DENY_EXIT=$?
set -e

printf 'Negative API exit code: %s\n' "$DENY_EXIT"
# Print to restricted report only after server output is reviewed/redacted.
if [ "$DENY_EXIT" -eq 0 ]; then
  echo 'FAIL: synthetic hostPID Pod was allowed by admission' >&2
  exit 1
elif [[ "$DENY_OUTPUT" == *"violates PodSecurity"* &&
        "$DENY_OUTPUT" == *"hostPID"* ]]; then
  echo 'PASS: server reported PodSecurity denial specifically for hostPID'
else
  echo 'INCONCLUSIVE: negative response was not attributable to hostPID/PSA' >&2
  exit 1
fi
```

**Expected result:** Positive is accepted by kube-apiserver **dry-run**; negative returns non-zero with a specific Pod Security reason citing `hostPID`. If you receive `Forbidden` due to RBAC, a webhook TLS error, quota, or unsupported dry-run, record **INCONCLUSIVE for PSA** and resolve the preconditions. If negative is **actually ALLOWED**, record **FAIL enforcement** in that exact namespace/scope and notify the platform owner; do not edit namespace PSA yourself to manufacture a good result.

### 13.6 Evidence and Limitations

| Artifact | Value to Record | Must Not Infer |
| --- | --- | --- |
| Context/namespace | Verified cluster name, namespace, PSA enforcement evidence | Other namespaces share the same policy |
| Fixture files | SHA-256 of both manifests, Git revision | Production image is supported |
| Positive API response | Command, UTC, exit status, allow result | Pod can start/receive resources |
| Negative API response | Exit code + PodSecurity source + hostPID error | All admission webhooks are healthy |
| Tool/policy version | kubectl client/server, PSA level, policy revision | No other bypasses exist |
| Cleanup | No Pod created/no labels modified; audit logs of the request may still exist | No side effects outside the admission chain |

For each test, keep **expected/observed** separate and record `NOT_RUN` when a cluster is unavailable. Server-side dry-run is a valuable validation layer, but it does not replace observing real workloads and CI policy evidence.

## 14. Lab C — Offline Regression Test for Image Gate and Exceptions

**Objective:** write a test driver that reproduces ALLOW/DENY/HOLD results based on **synthetic data**, testing both TTL-scoped EOL exceptions and ensuring other policies cannot be bypassed. The script does not access any registry, scan images, verify real signatures, or change Kubernetes policies.

### 14.1 Simulated Policy and Constraints

A candidate image is only ALLOWED if:

- `support=SUPPORTED`, or `UNSUPPORTED` with an EOL exception matching the exact scope/digest/time **and approved**;
- `signature=TRUSTED` per the **simulated verdict**;
- `pod_policy=RESTRICTED` per the **simulated verdict**;
- if any source is `UNKNOWN/CHECK_ERROR` → `HOLD`;
- untrusted signature → `DENY_TRUST`; hostPID Pod → `DENY_POD`;
- `APPROVED_EOL_EXCEPTION` **does not** bypass signature/Pod gates.

In real life, `SUPPORTED`, `TRUSTED`, and `approval=true` must come from **trusted services/signed policy records**, not arguments passed by the deployer. The script only trains logic and regression oracles.

### 14.2 Script `gate-sim.sh` (Synthetic Data Only)

Create `gate-sim.sh` in a **learner-owned lab directory**, not in the module directory:

```bash
#!/usr/bin/env bash
set -euo pipefail

support="${1:?support}"
signature="${2:?signature}"
pod_policy="${3:?pod-policy}"
digest="${4:?fake-digest}"
namespace="${5:?namespace}"
now_utc="${6:?utc-time}"
approval="${7:-false}"

# FAKE identifiers, NOT valid OCI digests or real approvals.
EX_DIGEST="sha256:FAKE_OLD_DIGEST"
EX_NAMESPACE="security-validation-lab"
EX_FROM="2026-12-14T00:00:00Z"
EX_UNTIL="2026-12-16T00:00:00Z"

# Lexical comparison ONLY because ALL test fixtures use the same fixed UTC format.
# Production must parse timestamps with validation and use a trusted server clock.
if [[ ! "$now_utc" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$ ]]; then
  echo "ERROR_BAD_UTC_FORMAT"
  exit 64
fi

case "$support" in
  SUPPORTED) eol_ok=1 ;;
  UNSUPPORTED)
    eol_ok=0
    if [[ "$approval" == "true" &&
          "$digest" == "$EX_DIGEST" &&
          "$namespace" == "$EX_NAMESPACE" &&
          ( "$now_utc" == "$EX_FROM" || "$now_utc" > "$EX_FROM" ) &&
          "$now_utc" < "$EX_UNTIL" ]]; then
      eol_ok=1
    fi
    ;;
  UNKNOWN|CHECK_ERROR)
    echo "HOLD_SUPPORT_UNVERIFIED"
    exit 75
    ;;
  *)
    echo "ERROR_BAD_SUPPORT_STATE"
    exit 64
    ;;
esac

case "$signature" in
  TRUSTED) ;;
  UNTRUSTED)
    echo "DENY_TRUST"
    exit 42
    ;;
  CHECK_ERROR)
    echo "HOLD_SIGNATURE_UNVERIFIED"
    exit 75
    ;;
  *)
    echo "ERROR_BAD_SIGNATURE_STATE"
    exit 64
    ;;
esac

case "$pod_policy" in
  RESTRICTED) ;;
  HOSTPID)
    echo "DENY_POD"
    exit 43
    ;;
  CHECK_ERROR)
    echo "HOLD_POD_POLICY_UNVERIFIED"
    exit 75
    ;;
  *)
    echo "ERROR_BAD_POD_STATE"
    exit 64
    ;;
esac

if [ "$eol_ok" -ne 1 ]; then
  echo "DENY_EOL"
  exit 44
fi

echo "ALLOW_SYNTHETIC_ALL_GATES_PASS"
exit 0
```

**Verdict precedence** in this script is explicitly defined: unknown/error support first; signature and Pod policy next; EOL denial last. A real system may report **multiple policy violations simultaneously**, but all reasons must be stored and the final decision must still not be ALLOW. Blocking does not replace verifying that a signature is actually valid.

### 14.3 Test Matrix: Allow, Deny, Expiry, and Checker Errors

```bash
#!/usr/bin/env bash
set -euo pipefail

REPORT_DIR="$(mktemp -d "${TMPDIR:-/tmp}/security-regression.XXXXXXXX")"
printf 'test_id\texpected_exit\tactual_exit\tverdict\n' > "$REPORT_DIR/results.tsv"
count=0

# Columns: ID|expected|support|signature|pod-policy|digest|ns|now|approved
while IFS='|' read -r id expected support signature pod digest ns now approved; do
  [ -n "$id" ] || continue
  set +e
  result="$(bash ./gate-sim.sh "$support" "$signature" "$pod" \
    "$digest" "$ns" "$now" "$approved" 2>&1)"
  actual=$?
  set -e

  # Fixtures/result are synthetic, no secrets.
  printf '%s\t%s\t%s\t%s\n' \
    "$id" "$expected" "$actual" "$result" >> "$REPORT_DIR/results.tsv"
  count=$((count + 1))
  if [ "$actual" -ne "$expected" ]; then
    printf 'FAIL: %s expected=%s actual=%s\n' "$id" "$expected" "$actual" >&2
    exit 1
  fi
done <<'REGRESSION_CASES'
supported-pass|0|SUPPORTED|TRUSTED|RESTRICTED|sha256:FAKE_NEW_DIGEST|security-validation-lab|2026-12-15T12:00:00Z|false
eol-no-exception|44|UNSUPPORTED|TRUSTED|RESTRICTED|sha256:FAKE_OLD_DIGEST|security-validation-lab|2026-12-15T12:00:00Z|false
eol-valid-exception|0|UNSUPPORTED|TRUSTED|RESTRICTED|sha256:FAKE_OLD_DIGEST|security-validation-lab|2026-12-15T12:00:00Z|true
eol-other-digest|44|UNSUPPORTED|TRUSTED|RESTRICTED|sha256:FAKE_OTHER_DIGEST|security-validation-lab|2026-12-15T12:00:00Z|true
eol-other-namespace|44|UNSUPPORTED|TRUSTED|RESTRICTED|sha256:FAKE_OLD_DIGEST|other-namespace|2026-12-15T12:00:00Z|true
eol-expires-exactly|44|UNSUPPORTED|TRUSTED|RESTRICTED|sha256:FAKE_OLD_DIGEST|security-validation-lab|2026-12-16T00:00:00Z|true
eol-before-start|44|UNSUPPORTED|TRUSTED|RESTRICTED|sha256:FAKE_OLD_DIGEST|security-validation-lab|2026-12-13T23:59:59Z|true
exception-no-trust-bypass|42|UNSUPPORTED|UNTRUSTED|RESTRICTED|sha256:FAKE_OLD_DIGEST|security-validation-lab|2026-12-15T12:00:00Z|true
exception-no-pod-bypass|43|UNSUPPORTED|TRUSTED|HOSTPID|sha256:FAKE_OLD_DIGEST|security-validation-lab|2026-12-15T12:00:00Z|true
unknown-support-holds|75|UNKNOWN|TRUSTED|RESTRICTED|sha256:FAKE_NEW_DIGEST|security-validation-lab|2026-12-15T12:00:00Z|false
support-checker-error|75|CHECK_ERROR|TRUSTED|RESTRICTED|sha256:FAKE_NEW_DIGEST|security-validation-lab|2026-12-15T12:00:00Z|true
signature-checker-error|75|SUPPORTED|CHECK_ERROR|RESTRICTED|sha256:FAKE_NEW_DIGEST|security-validation-lab|2026-12-15T12:00:00Z|false
pod-checker-error|75|SUPPORTED|TRUSTED|CHECK_ERROR|sha256:FAKE_NEW_DIGEST|security-validation-lab|2026-12-15T12:00:00Z|false
invalid-support-state|64|SUPPORT_MAYBE|TRUSTED|RESTRICTED|sha256:FAKE_NEW_DIGEST|security-validation-lab|2026-12-15T12:00:00Z|false
REGRESSION_CASES

if [ "$count" -ne 14 ]; then
  echo 'FAIL: test matrix incomplete' >&2
  exit 1
fi

echo "PASS: all $count synthetic security regression cases matched expected exit codes"
printf 'Synthetic regression report: %s\n' "$REPORT_DIR/results.tsv"
```

**Expected:** 14/14 cases match expected exit codes, and `results.tsv` contains the test name, expected/actual, and reason. Codes 0/42/43/44/64/75 are **simulation-specific conventions**, not standard exit codes of kubectl, cosign, or real scanners. If even one case fails, **FAIL the entire suite**—never drop a failing case to achieve a 100% pass rate.

**Important:** `bash ./gate-sim.sh` assumes the learner saved the script in the same working directory as the test driver. If the file is missing or permissions/Bash versions are incompatible, record **INCONCLUSIVE**—do not conclude "the policy failed closed." The strings `FAKE_OLD_DIGEST` and `approval=true` **must not be used as trust data** in a real pipeline.

### 14.4 Preserving Lab C Evidence

Before submitting, add non-sensitive evidence to `REPORT_DIR` regarding the script revision, UTC time, and OS/shell; hash `gate-sim.sh`, `results.tsv`, and the test inputs (here-doc fixture or test driver file). You can apply the SHA-256 commands from **Lab A** to the corresponding set of files. If you re-run the script after a change, keep a separate run ID/attempt instead of overwriting the old report.

The report must state **this is a simulator**, not production image trust. Real-system regression coverage requires trusted verifiers, signatures, vendor lifecycle evidence, and independent cluster admission/policy tests.

### 14.5 Extending Tests — Synthetic Fixtures Only

- Adjust `EX_UNTIL` earlier in a **copy of the script** and confirm the expired case still DENYs.
- Create a case with the right namespace but wrong digest to prevent exception reuse.
- Create an `UNTRUSTED` case even with `SUPPORTED` support to verify the signature gate.
- Create a `HOSTPID` case even with a valid EOL exception to verify the isolation control.
- Create a scanner/source `CHECK_ERROR` case and ensure the job does not output PASS.
- Create a new test matrix when upgrading policies, preserving old/new revisions and classifying expected changes.

**Do not modify production gates to make tests negative, do not use real Secrets/registry credentials, and do not run "attack fixtures" on a cluster.**

## 15. Combining the Three Lab Results into One Audit Package

| Component | Lab A | Lab B | Lab C |
| --- | --- | --- | --- |
| Fixed input | Three synthetic text files | Two Pod YAML fixtures, namespace/policy | Script + 14 fake cases |
| Observed control | SHA-256 integrity | Kubernetes admission/PSA | Boolean/rule decision simulator |
| Positive test | Unmodified files verify OK | Restricted Pod dry-run accepted | Trusted supported synthetic image ALLOWed |
| Negative test | Tampered copy mismatches | hostPID Pod dry-run denied **by PSA** | Wrong scope/expired/EOL/untrusted denied |
| Error/unknown path | Missing tool or I/O error → INCONCLUSIVE | RBAC/webhook timeout → INCONCLUSIVE | `UNKNOWN`/`CHECK_ERROR` → HOLD (75) |
| Evidence | SHA256SUMS, timestamp, fixture | Admission response, policy/cluster evidence | results.tsv, script revision, hashes |
| Limitations | Does not prove authenticity | Does not prove Pod actually runs | Does not verify real signer/support |

This exercise set is only sufficient to conclude **"completed three tests under the given preconditions."** It does **not** prove a production cluster, image, or registry is secure. When submitting, distinguish labs executed, labs read-through, and labs blocked by permissions.

## 16. Post-Incident Reproduction: Keep Timeline and Analysis Environment Separate

When an incident involves suspected image tampering or sensor bypass, the goal of reproduction is to **test hypotheses without widening the damage**:

1. **Preserve:** snapshot logs/audit/attestations and metadata (image digest/Pod UID, UTC time); restrict access to original evidence.
2. **Isolate research:** use an approved sandbox/forensic environment with restricted network egress and no production credentials.
3. **Record toolchain:** verifier/scanner/driver versions, policy revision, trusted roots, fixture hash, and differences from the original environment.
4. **Replay synthetic safe input** or event fixtures first; avoid running suspected malicious payloads without a dedicated lab/approval.
5. **Compare:** distinguish verdict changes caused by a real patch, DB update, rule tuning, runtime drift, or missing evidence.
6. **Harden:** fix policy/image/identity, add a regression case for the bypass path, and review exception TTLs.
7. **Revalidate production controls** through approved channels (admission, CI, runtime telemetry)—never replay exploits on live workloads.
8. **Close evidence package:** normalized result, chain of custody, reviewer, and remaining unknowns.

### 16.1 Example: An Assertion Differing Between Two Environments

A `hostPID: true` Pod is DENIED on cluster A but ALLOWED on cluster B. This is not enough basis to conclude B is compromised. You must verify:

- Does namespace B have `pod-security.kubernetes.io/enforce=restricted` or only `warn/audit`?
- Are there different PSA exemptions, version labels, or namespace selectors?
- Did the test identity have permission and actually use `--dry-run=server`?
- Did another webhook/admission policy block/allow it or error out?
- Do the two clusters have the same kube-apiserver version/config?
- Do the request fixtures have the **exact same hash and spec**?

Then identify the **policy drift/gap** and write a regression test to prevent unintended changes. Never "fix" the discrepancy by relaxing namespace A to match B.

## 17. Diagnosing Non-Reproducible Results

| Symptom | Possible Causes | Investigation and Appropriate Verdict |
| --- | --- | --- |
| Same image tag, different scanner findings | Mutable tag, manifest/digest changed | Compare full digest/platform; if different artifact, not a same-input replay |
| Same digest, new findings appear | CVE DB, advisory/backport feed, or scanner logic updated | Keep both old/new DB/versions, classify `INTELLIGENCE_CHANGE` |
| SBOM reports different package count | Different platform, different format/generator, different build stage | Compare index/child digest and generator/version/config |
| Old Cosign verification PASSed, now DENYs | Trust root/identity policy changed, cert/signature source missing | Distinguish signer policy change from artifact tampering |
| Pod dry-run returns `Forbidden` | RBAC denied `create pods`, not PSA | `INCONCLUSIVE_PSA`, verify identity |
| Pod dry-run times out | API/webhook unavailable, `sideEffects` mismatch, or network | `INCONCLUSIVE`, do not treat as policy DENY |
| Positive Pod is DENIED by webhook | Image policy, quota, or another policy blocked it | Check preconditions and reason; do not relax policies to force PASS |
| Negative Pod is ALLOWED | PSA `warn/audit` instead of `enforce`, exemption, label drift | `FAIL` in that exact scope; report to platform owner |
| Runtime `imageID` differs from pinned index digest | OCI child manifest/CRI formatting | Resolve index→platform manifest, store mapping |
| Falco marker produces no alert | Sensor missing on node, driver error, rule not loaded, collector dropped events | `INCONCLUSIVE/FAIL coverage` depending on evidence |
| Falco alerts, unclear which Pod | Missing metadata enrichment, ID collision, or broad query | Correlate container ID/node/time/Pod UID |
| SHA-256 mismatch after upload | Bytes altered by newline/encoding conversion, overwrite, or tampering | Keep source/receipt, re-acquire; do not edit checksum |
| All file hashes PASS, auditor unconvinced | No provenance, signature/custody, uploader could alter hashes | Add trust root and independent evidence storage |
| Test matrix has fewer cases than expected | CI skip/filter, parser error, dropped inputs | FAIL completeness, assert expected test IDs/count |
| CI workflow green despite gate failure | `continue-on-error`, `if`, outcome check step skipped | Test fail paths and required check gating |
| Artifact upload succeeds but file missing | Optional file path, `if-no-files-found` not set to fail | Test completeness, artifact manifest, and checksums |
| Retries yield different results | Flaky test, clock/race/collector lag, backend drift | Check event/ingestion time, reproducible fixture |
| Still DENYs despite exception | Rule ID/digest/scope/TTL mismatch or another policy DENYing | Do not open a bypass; read the precise reason |
| Exception expired but Pod still Running | Admission is not retroactive | Separate running-state reconciliation, incident/change response |

### 17.1 Things You Must **Not** Do to "Fix" Test Results

- Retry infinitely until one run PASSes and ignore the FAIL runs without investigating the root cause.
- Change expected output to match observed output just to keep CI green.
- Delete or alter raw evidence, scanner reports, or logs to fit a conclusion.
- Disable admission webhooks, switch to `failurePolicy: Ignore`, or lower PSA `enforce` on a real cluster so the check succeeds.
- Enable `--privileged`, mount the Docker/CRI socket, or grant `cluster-admin` to a test Pod lacking permissions.
- Fabricate manual "scan results" instead of tool output; report PASS when the scanner is unavailable.
- Upload real private keys/credentials to an artifact repository to "prove" secret handling.

**The right way:** record FAIL/INCONCLUSIVE, capture scoped errors, compare tool/source/policy revisions, open an issue with the owner, fix the fixture/runner/control, and re-run the **entire suite** including previously failing cases.

## 18. Choosing a Baseline and Avoiding "Locking In Mistakes"

A regression baseline must describe behavior **compliant with policy**, not merely snapshot all current outputs. If a misconfiguration today allows `hostPID`, a "golden snapshot" accepting ALLOW does not make that behavior valid.

### 18.1 Designing a Sourced Baseline

```yaml
# Governance template, NOT a CRD to apply.
baselineId: "SEC-BASELINE-DEMO-001"
control: "K8S-POD-SECURITY"
scope:
  environment: "staging-example"
  namespace: "security-validation-lab"
  enforcement: "restricted"
fixtures:
  - id: "PSA-ALLOW-BASELINE"
    sha256: "<fixture-file-hash>"
    expected: "ALLOW"
  - id: "PSA-DENY-HOSTPID"
    sha256: "<fixture-file-hash>"
    expected: "DENY_BY_POD_SECURITY"
gate:
  expectedTests: 2
  failOnMissingTest: true
  failOnUnknown: true
approval:
  owner: "platform-security"
  reviewedAtUtc: "2026-12-14T09:00:00Z"
  changeTicket: "TRAINING-ONLY"
```

**Protect baselines like code:** version control, reviewers, change history, policy-as-code, signed approvals when risk requires it, negative tests, and access control over modifying expected outcomes. A baseline must never be updated automatically by the running job itself based on its own output without review.

### 18.2 Regression May Require Updating Expected Outcomes

A policy upgrade may intentionally change strictness:

- **Tightening:** on day T Pods lacking `seccompProfile` are WARNed; on day T+1 they must be DENIED. Update expected **per an approved policy decision**, keeping historical tests to explain the change.
- **Time-bounded relaxation:** an exception for a specific digest/namespace/TTL—test ALLOW within the window and DENY after expiry; do not delete other negative tests.
- **New detection:** Falco detects a new pattern, but noise and coverage must be checked; do not count every event as an incident.
- **CVE intel refresh:** a new scanner DB produces a new finding; expected verdict updates per policy and evidence without changing the image digest.

Every baseline change must link to a ticket, security reviewer, reason, impact, effective date, and new/retained tests. Never use "all tests PASS" to justify deleting a test.

## 19. Security Checks Across Three Stages

| Stage | Evidence to Retain | Regression Focus |
| --- | --- | --- |
| **Build** | Source commit, builder version, base digest, SBOM, vuln scan, signature/provenance | No secrets in layers, maintained base, reliable scanner, signer policy |
| **Promotion/deploy** | Promoted digest, CI checks, admission policy/version, API response, GitOps commit | Wrong digest/untrusted signer DENY, restricted Pod ALLOW, hostPID DENY |
| **Runtime/after change** | Pod UID/imageID/node, runtime events, IAM/network logs, rollout/SLO, current controller refs | No old image in scope, sensor coverage, no privileged drift, policy remains enforced |

### 19.1 Before/After Comparisons Must Share the Same Scope

**Before remediation:** capture old digest, Pod imageIDs, controller refs, exposure, policy version, and known gaps.

**After remediation:** collect new digest, SBOM/attestation, scan DB/version, rollout success, **and** observed imageIDs, admission negative test for old digest, CI gate evidence, and runtime sensor status. Changing only Kubernetes desired state without counting live Pods/CronJobs does not prove full-scope remediation.

### 19.2 Permissions and Data of the Validation System

Every check can also become an **attack surface**:

| Role/Group | Permissions They Should Have | Should Not Have by Default |
| --- | --- | --- |
| Developer/test author | Create fixtures, view sanitized results, run in assigned lab namespace | Modify trust roots, grant exceptions, cluster-admin |
| CI verifier | Read artifact/digest/policy, write signed result | Push new image replacing a checked digest, read unnecessary Secrets |
| Security reviewer | Approve policies, baselines, exceptions, evidence | Perform every step without separation of duties |
| Platform admin | Manage admission/runtime sensors, grant JIT | Read all sensitive logs for non-IR purposes |
| Auditor | Read manifests, hashes, approvals, sanitized outputs | Signing key tokens, production service credentials |
| Incident responder | Collect exact evidence and context per runbook | Delete Pods/nodes to simplify testing without approval |

## 20. Observability of the Validation System Itself

A validation pipeline **cannot prove its own coverage** if it loses its own telemetry. Measure:

| Metric/SLI | Value to Track | Drift/Failure Signal |
| --- | --- | --- |
| `security_test_expected_count` | Total mandatory tests per policy/baseline | Count drops due to skip/filter |
| `security_test_executed_count` | Tests actually executed | Executed 0 while job is green |
| `security_test_pass_fail_unknown` | Breakdown of PASS/FAIL/INCONCLUSIVE/SKIPPED | Unknown collapsed into PASS |
| `artifact_digest_coverage` | Releases checked by digest and platform | Mutable tag or unchecked platform |
| `evidence_upload_success` | Reports/hashes stored in vault and verified | Data only exists in local runner logs |
| `evidence_age_retention` | Evidence still within retention and retrievable | CI artifacts pruned before audit |
| `policy_revision_coverage` | All tests running under the right policy version | Unrecorded cluster policy drift |
| `scanner_db_age` | Vuln DB snapshot/update age | Offline scanner reporting zero |
| `admission_negative_test_success` | DENY for the right reason in lab environment | RBAC errors counted as DENY PASS |
| `runtime_node_coverage` | Falco/EDR sensors on right nodes and event drops | Pod Ready while source misses events |
| `reproduction_success_rate` | Replaying same fixture/policy yields equivalent decision | False flakiness/DB drift |
| `time_to_detect_regression` | Time from change until negative test reports FAIL | Bypass persists undetected |
| `exception_expiry_enforcement` | Expired exceptions actually DENY new requests | Ticket expired while gate still allows |

**Takeaway from metrics:** a chart showing `PASS=100%` while `executed_count=0` or `scanner_db_age` exceeds threshold must be treated as **untrusted**. Dashboards must display telemetry health and unknowns, not just a green percentage.

### 20.1 Periodic Process Checks

1. On every security policy change: run positive/negative/error cases in staging.
2. On every scanner/DB/BuildKit/Falco update: compare tool revisions, fixture hashes, and coverage.
3. On the organization's governance cadence: perform an **evidence restore test** from the vault and reconcile SHA-256 checksums and access logs.
4. Before an audit: verify manifests trace cleanly to the exact CI run attempt, image digest, policy version, and reviewer.
5. After an incident: add a regression case for the root cause, and do not delete the negative fixture after fixing the bug.
6. When an exception expires: verify the gate denies new requests and reconcile running workloads.

## 21. Checklist Before Claiming a Security Control Is Validated

### A. Right Target and Right Policy

- [ ] Control ID, detection hypothesis, expected ALLOW/DENY/HOLD, and required **reason/source** are defined.
- [ ] Scope is identified: environment, cluster, namespace, workload, image digest, node/platform, and UTC time.
- [ ] Desired image reference is matched with runtime `imageID` and index/child digest if multi-arch.
- [ ] Source commit, CI run ID/attempt, build ID, builder version, GitOps revision, and policy version are captured.
- [ ] Scanner/DB timestamp, SBOM generator version, and signer/verifier trust policy are recorded where relevant.
- [ ] Image tag/Pod name is not used as the sole immutable identity.
- [ ] Out-of-scope namespaces/nodes/architectures are explicitly listed; no cluster-wide claims are made.

### B. Sufficient Test Cases and Error Paths

- [ ] Positive test verifies a valid workload **is allowed**.
- [ ] Negative test verifies violating behavior **is rejected by the right control**.
- [ ] `UNKNOWN/CHECK_ERROR` path exists and is guaranteed not to turn into PASS.
- [ ] Tests cover **wrong digest, wrong namespace, expired, and unapproved** cases if the control uses exceptions.
- [ ] Regression suite checks expected test IDs/count without silently skipping failing tests.
- [ ] A test `DENY` caused by RBAC/network/quota is not counted as PASS for a different PSA/admission rule.
- [ ] If admission dry-run, clearly state **no real Pod ran** and what it does not verify.
- [ ] If runtime detection, verify sensor on the right node, rule revision, and event-to-alert delivery.
- [ ] Tests run in a lab namespace with an owner and approved images, without granting privileged/hostPath/secrets.

### C. Evidence and Data Safety

- [ ] Raw evidence and sanitized reports are separated, with distinct hashes and artifact IDs.
- [ ] Evidence manifest includes UTC, source, collector identity, tool versions, fixture hash, expected/observed, and limitations.
- [ ] SHA-256 hashes are re-verified after upload/transfer; manifest is stored/signed per policy, not merely left in the same folder.
- [ ] Evidence storage is independent of ephemeral runners, with access control, retention, audit, and legal hold when needed.
- [ ] Logs/artifacts contain no literal Secrets, private keys, kubeconfig, tokens, credential-bearing argv, or unnecessary PII.
- [ ] Reviewers can retrieve the exact artifact/source/policy revision without requiring production credentials.
- [ ] Chain of custody exists for incident-related or audit-required evidence.
- [ ] When evidence is missing, report `INCONCLUSIVE`; do not fill in fake values to complete a form.

### D. Reproducibility and Post-Change Regression

- [ ] Variables affecting results are recorded: tool/DB/policy/runtime/architecture/time, not just command text.
- [ ] Reproduction level is defined as **byte-for-byte, decision, or behavior**; unstable JSON hashes are not the sole criterion.
- [ ] CI failures/skips/timeouts still cause release gate HOLD/FAIL per policy; not masked by `continue-on-error`.
- [ ] Every policy change has review and negative regression cases; golden outputs are never auto-updated to match observed.
- [ ] Post-remediation reconciles GitOps/controllers and live Pods/imageIDs, not just pipeline PASS.
- [ ] After exception expiry, both **new admission DENY** and **existing workloads reconciliation** are verified.
- [ ] An accountable owner tracks FAIL, INCONCLUSIVE, coverage gaps, and re-run schedules.
- [ ] Evidence retrieval from the vault within the required retention period has been tested.

## 22. Grading Criteria and Validation Report Templates

### 22.1 Auditable Test Case Template

```yaml
# REPORT TEMPLATE — all values are placeholders/synthetic data.
testId: "K8S-PSA-HOSTPID-001"
title: "Restricted namespace denies hostPID Pod"
expected: "DENY_BY_POD_SECURITY"
observed: "NOT_RUN"
result: "NOT_RUN"
reason: "Kubernetes lab has not been supplied yet"
testScope:
  cluster: "lab-cluster-example"
  namespace: "security-validation-lab"
input:
  fixtureFile: "pod-deny.yaml"
  fixtureSha256: "<calculate-from-file>"
environment:
  kubectlClientVersion: "<record>"
  kubernetesServerVersion: "<record>"
  policyName: "PodSecurity Admission"
  enforceLevel: "restricted"
  testedAtUtc: "<UTC-from-authorized-run>"
artifacts:
  - "redacted-api-response.txt"
  - "SHA256SUMS"
replayInstructions: "kubectl create -n <approved-lab> --dry-run=server -f pod-deny.yaml"
limitations:
  - "No Pod is persisted or executed"
  - "Denial by unrelated webhook/RBAC is not evidence of PSA"
review:
  owner: "training-security-reviewer"
  approved: false
```

Do not submit a template with `observed: NOT_RUN` as a PASS report. For real tests, record the **command executed**, exact UTC, exit status, and sanitizer/version; attach evidence per permissions without uploading full kubeconfigs or raw Secrets. For scanner checks, add the DB snapshot, affected packages, and suppression expiry; for signatures, add the target digest and signer verification policy.

### 22.2 Single-Run Summary Template

| Test ID | Expected | Observed | Result | Evidence | Owner |
| --- | --- | --- | --- | --- | --- |
| `EVIDENCE-HASH-OK` | SHA-256 match | Not run | `NOT_RUN` | Lab A fixture + SHA256SUMS | Learner |
| `EVIDENCE-TAMPER-DETECT` | Hash mismatch on copy | Not run | `NOT_RUN` | Lab A tamper test | Learner |
| `PSA-ALLOW` | Allowed by server dry-run | Not run | `NOT_RUN` | Positive API response | Platform/learner |
| `PSA-DENY-HOSTPID` | DENY by PodSecurity | Not run | `NOT_RUN` | Negative API response | Platform/learner |
| `GATE-ALL-14` | 14 expected exit codes | Not run | `NOT_RUN` | Lab C `results.tsv` | Learner |

After actual execution, replace "Not run" with verified output; record timestamp/target/runner and evidence location. Never delete rows with `FAIL` from the summary report.

### 22.3 Evaluation Levels and Properly Scoped Conclusions

| Level | Achieved When | Must Not Conclude |
| --- | --- | --- |
| **Lab technical pass** | Preconditions, positive/negative/error cases, and evidence integrity PASS | "Production cluster is secure" |
| **Reproducibility pass** | An authorized person replays the fixture with pinned tools/policy and gets the same semantic verdict | "Every artifact is bitwise reproducible" |
| **Regression pass** | Previously FAILing case PASSes after remediation and negative controls still DENY | "No error can ever recur in the future" |
| **Audit pass** | Manifest, hashes, trusted sources, custody/approvals, and retention are in place | "Log poisoning before collection is impossible" |
| **Insufficient** | Missing data sources/permissions/cluster or checker outage | Do not report PASS; record `INCONCLUSIVE/NOT_RUN` |

**A good validation result usually states clear limitations rather than absolute security claims.**

## 23. Self-Check Questions

1. What does a file's SHA-256 hash prove, and what does it fail to prove about who created the file?
2. Why is a `Pipeline passed` screenshot insufficient as evidence that an image digest was signed and verified?
3. How can an OCI image index digest and a platform child manifest digest differ?
4. Are `.spec.containers[].image` and `.status.containerStatuses[].imageID` desired or observed evidence?
5. When re-scanning the same digest two weeks later reveals a new CVE, what else could have changed besides the image?
6. Why is the scanner DB version/timestamp part of reproducibility conditions?
7. How do **byte-for-byte** reproducibility and **semantic decision** reproducibility differ?
8. Can a negative test returning non-zero due to RBAC Forbidden be counted as a PSA DENY PASS?
9. What can Kubernetes server-side dry-run check, and what can it **not** check?
10. Why does a hostPID Pod denied in staging not prove a production namespace has the same enforcement?
11. Is a `SHA256SUMS` file placed next to raw evidence enough to stop someone with write access from altering both?
12. Why must raw files and sanitized files be hashed and tracked separately?
13. Which fields are mandatory in an evidence manifest for a CI image signature gate?
14. If one byte in an evidence copy is changed, what hash verification outcome must occur?
15. Why might an audit record with an actor and UTC time still not prove source truth?
16. If a workflow skips all tests yet returns success, which metric helps detect it?
17. In GitHub Actions, why is `steps.<id>.outcome` critical when using `continue-on-error`?
18. Why can tests that only check the DENY case make a "block everything" policy look right?
19. In an offline lab, why are `approval=true` or `TRUSTED` only fixtures rather than real verification?
20. When an EOL exception expires at exactly 00:00 UTC, what verdict must a request at or after that time receive?
21. If a Falco rule test runs the marker but receives no alert, which layers must you check before reporting FAIL?
22. Why does a new admission gate not automatically fix or stop already-running Pods?
23. When uploading evidence to a vault, what must be verified beyond a successful HTTP request?
24. How should a negative fixture referencing an untrusted image be handled to avoid pulling/running a malicious image?
25. When changing a policy, why must a "golden output" never be overwritten automatically with the observed output?
26. Under what conditions can a remediation be called **validated end-to-end** within a defined scope?
27. If a runner lacks permission to read production logs, should you record `FAIL`, `INCONCLUSIVE`, or request cluster-admin to force the test?
28. Why must node/platform coverage and evidence retention be visible on the validation dashboard?

## 24. Official References and Standards

- [NIST SP 800-218 — Secure Software Development Framework (SSDF)](https://csrc.nist.gov/pubs/sp/800/218/final): organizing development practices, verification, and supply-chain integrity protection.
- [NIST SP 800-61 Rev. 3 — Incident Response](https://csrc.nist.gov/pubs/sp/800/61/r3/final): managing incident response processes and evidence.
- [SLSA — Provenance specification](https://slsa.dev/spec/v1.0/provenance): provenance structure for build artifacts and trust conditions.
- [OCI Image Specification](https://github.com/opencontainers/image-spec): OCI manifests, digests, image indexes, and platform descriptors.
- [Docker — Build attestations](https://docs.docker.com/build/metadata/attestations/): build-attached SBOM/provenance attestations.
- [Docker — Image inspect](https://docs.docker.com/reference/cli/docker/image/inspect/): inspecting metadata and image identity; exercise care with sensitive data.
- [SPDX — Specifications](https://spdx.dev/specifications/): SBOM format and standard versions.
- [CycloneDX — Specification](https://cyclonedx.org/specification/overview/): SBOM/component evidence model.
- [Sigstore — Cosign](https://docs.sigstore.dev/cosign/): signature/attestation verification and trust identities.
- [Kubernetes — API concepts: Dry-run](https://kubernetes.io/docs/reference/using-api/api-concepts/#dry-run): server-side dry-run and limitations.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): enforce/warn/audit, version labels, and exemptions.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): Baseline/Restricted security controls.
- [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): verb/resource/subresource permissions.
- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/): API event provenance and audit backends.
- [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/): image digests, pull semantics, and policy basics.
- [GitHub Actions — Contexts reference](https://docs.github.com/en/actions/reference/workflows-and-actions/contexts): `steps.outcome` and `steps.conclusion`.
- [GitHub Actions — Artifact attestations](https://docs.github.com/en/actions/concepts/security/artifact-attestations): workflow artifact provenance and verification.
- [Falco — Rules](https://falco.org/docs/concepts/rules/): defining runtime rules and rule outputs.

**Version note:** fields/flags in Docker/Kubernetes, admission webhooks, Helm charts, GitHub Actions, and Falco may change across versions. In real deployments, verify against documentation for the **exact version/toolchain**, the executing account's permissions, data policies, and organizational trust roots. CI snippets containing synthetic scripts/fixtures only illustrate validation patterns; the labs in this document **have not been executed** on Docker, Kubernetes, or a learner machine. Academic Content QA is performed separately after Knowledge authoring.

**Remember:** Security validation does not end when a command returns `0` or a dashboard displays `PASS`. For trustworthy and reproducible results, preserve the **exact artifact/digest, tool/DB/policy versions, fixtures, and expected/observed outcomes**, protect evidence with **hashes, provenance, retention, and custody**, and run **positive, negative, and error-path regression tests** after every change. When a source/checker is untrusted or lacks coverage, record **INCONCLUSIVE/HOLD**—never turn a gap into a green checkmark.
