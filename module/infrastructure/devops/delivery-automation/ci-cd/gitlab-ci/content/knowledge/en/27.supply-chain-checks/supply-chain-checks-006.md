# Release Blocking Conditions and Managing Time-Bound Exceptions

A CI/CD pipeline requires a clear decision point before publishing or deploying an artifact. This checkpoint verifies whether the artifact satisfies the software supply chain policy: having an SBOM, trustworthy build provenance, a valid signature, no vulnerabilities exceeding thresholds, no leaked secrets, and no license or organizational policy violations. When a mandatory condition is not met, the pipeline must block release. If the organization accepts a specific risk for a limited duration, the exception must be approved, strictly scoped, and automatically expire.

In GitLab CI/CD, scan jobs produce check data; a policy gate aggregates results and decides `PASS`, `BLOCK`, or `WAIVED`; only when the decision permits it do publish/deploy jobs execute. Finding detection must be separated from risk acceptance: scanners still record findings, while a waiver only alters the release decision within an approved scope and timeframe.

## 1. What Is a Release Gate?

A release gate is the set of mandatory conditions an artifact must satisfy before moving to a release registry or target environment. The gate is evaluated against a **specific artifact** and its associated build metadata, not merely the overall branch status.

A release gate typically evaluates:

- **SBOM**: presence of a component inventory, versions, and dependency relationships for the exact artifact.
- **Vulnerability scan**: no findings exceeding defined severity/risk thresholds.
- **Secret detection**: no valid credentials detected in source or artifacts.
- **License compliance**: components and licenses meet usage and distribution policies.
- **Provenance**: knowing which source, builder, workflow, and parameters produced the artifact.
- **Signature/attestation**: verifiable signatures and attestations bound to the exact digest.
- **Policy/configuration checks**: images, packages, IaC, and deployment configs do not violate mandatory rules.

The gate should run after the artifact is built and all scan results are available, yet before the artifact is published to a release channel or deployed. When promoting across multiple environments, ensure all environments run the exact artifact digest that was evaluated.

## 2. Classifying Decision Outcomes

Use clear, meaningful statuses so pipelines and operators understand why a release was allowed or blocked.

| Decision | Meaning | Pipeline Behavior |
|---|---|---|
| `PASS` | All mandatory checks pass; no blocking findings remain. | Allow publish/deploy jobs to proceed. |
| `BLOCK` | Findings violate policy, mandatory evidence is missing, or check tools failed to run. | Policy job returns a non-zero exit code; release halts. |
| `WAIVED` | Specific findings have a valid, unexpired, properly scoped exception. | Allow continuation within approved limits; record waivers in the decision report. |
| `WARN` | Warnings exist below the current environment's blocking threshold. | Record for tracking; never use `WARN` in place of mandatory checks. |

`WAIVED` does not mean a finding disappeared or was fixed. Reports must retain the original finding, waiver ID, approver, and expiration timestamp. Once a waiver expires, the decision must revert to `BLOCK` if the finding persists without a new valid waiver.

## 3. Determining Which Conditions Must Block Release

Not every warning should be a blocker, yet conditions that can lead to compromise, legal violations, or unverifiable artifact origin must be enforced strictly.

Examples of conditions that commonly block release:

| Condition | Example Scenario | Default Action |
|---|---|---|
| Unidentifiable artifact origin | Missing commit SHA, pipeline ID, or required build provenance. | Block. |
| Digest mismatch | Scanned digest differs from the published/deployed digest. | Block. |
| Invalid signature/provenance | Bad signature, untrusted signer, or attestation mismatching subject digest. | Block. |
| Missing or broken SBOM | Failed to generate an SBOM for the release artifact, or SBOM fails parsing. | Block if SBOM is mandatory evidence. |
| Critical vulnerabilities | Critical/High findings exceed policy threshold or appear on exploited/known-bad lists. | Block per approved threshold. |
| Leaked secrets | Active private key, token, or credential detected. | Block; revoke/rotate secret and investigate. |
| Incompatible licenses | Prohibited license or missing distribution approval. | Block. |
| Scanner/policy engine malfunction | Scan job failed, report missing/stale, or policy engine returned indeterminate result. | Fail closed for releases requiring that check. |
| Artifact fails infrastructure policy | Image runs with dangerous configuration or IaC violates mandatory guardrails. | Block. |

Vulnerability thresholds should align with the organization's risk model. Factors can include severity, exploitability, runtime reachability, exposure, handled data sensitivity, and active exploitation status. Do not rely on CVSS scores alone while ignoring context, nor use context as an excuse to ignore findings without evidence.

### Sample Policy Matrix

| Severity | Example Production Policy | Handling |
|---|---|---|
| Critical, known exploited, or malicious package | Do not release while unresolved findings remain. | Block; exceptions only via senior break-glass process if organizational policy permits. |
| Critical with no known exploit | Block by default; consider very narrow exceptions with verified mitigations. | Block or time-bound waiver with high-level approval. |
| High | Block if reachable/exposed or past SLA; may allow based on specific risk assessment. | Block or waiver with owner and remediation ticket. |
| Medium/Low | Track and remediate per SLA or product threshold. | Warn or backlog; never silently ignore. |
| Prohibited license | Block all release environments governed by that policy. | Exceptions only with explicit legal/compliance approval. |

This matrix illustrates policy design rather than universal default thresholds. Legal regulations, data classification, industry requirements, and service criticality may demand stricter rules.

## 4. Fail Closed When Evidence Is Missing

A release gate must handle cases where a conclusion cannot be reached. If a scanner did not run, a report is missing, an SBOM belongs to another artifact, or the policy engine errored, the pipeline must never interpret that as "no findings."

Cases requiring `BLOCK`:

- Scan job was unexpectedly skipped or exited with an error.
- Report is empty, invalid schema, unparseable, or lacks a subject digest.
- SBOM is not bound to the commit/artifact being released.
- Signature or attestation cannot be verified due to missing key, identity, or trust root.
- Waiver file is unreadable, has invalid schema, or lacks an expiration timestamp.
- Policy engine failed to run, timed out, or returned an indeterminate status.
- Promotion cannot verify that the artifact matches what passed the gate.

Never set `allow_failure: true` on mandatory release policy gates. If scanners run in advisory mode on development branches, enforce a separate, stricter policy gate on protected branches/tags or production. Advisory mode must never accidentally become a release path.

## 5. What Is a Waiver and When Should It Be Used?

A waiver is a controlled risk acceptance for a specific finding or policy violation within a defined scope. A waiver does not delete a finding from scanner reports, fix the artifact, or replace a remediation plan.

Use a waiver only when:

- The finding has been verified with a documented real-world impact assessment.
- Immediate remediation is blocked by documented technical or business constraints.
- Feasible compensating controls mitigate risk during the exception window.
- A remediation owner and concrete expiration date are assigned.
- An authority independent from the requester approved it.

Never grant waivers just because a deadline is near, a release manager wants a green pipeline, or a scanner produces many alerts. First verify the finding, update scanner rules if it is a genuine false positive, and fix dependencies or configurations wherever possible.

## 6. Mandatory Fields of a Waiver

Waivers can be stored as YAML/JSON in a protected policy repository or a risk register system. Each exception should include at minimum:

| Field | Purpose |
|---|---|
| `id` | Unique waiver identifier for auditing and ticket cross-referencing. |
| `rule_id` | Rule or policy being waived. |
| `finding_id` | Specific CVE, GHSA, license finding, or finding identifier. |
| `subject` | Affected package/image/artifact, including version and digest when available. |
| `scope` | Permitted project, environment, release, or artifact. |
| `reason` | Explanation for why immediate remediation is not possible and impact assessment. |
| `compensating_controls` | Active risk-mitigation measures and how they are verified. |
| `owner` | Person accountable for resolving the finding. |
| `approver` | Authority authorized to accept the risk. |
| `approved_at` | Approval timestamp. |
| `expires_at` | Timestamp when the waiver automatically expires. |
| `remediation_ticket` | Ticket tracking permanent remediation. |

Additional fields such as `status`, `evidence`, `reviewed_at`, `policy_version`, and `created_by` may be included. Never store secrets, tokens, or credentials inside waivers.

## 7. Scoping Waivers Strictly to Findings and Artifacts

The broader a waiver, the easier it is to abuse. Restrict scope to the smallest possible unit:

- One specific finding rather than an entire CVE class or scanner rule.
- One specific package/version or image digest rather than all versions of a package.
- One specific project and environment rather than an entire group.
- One specific release or time window rather than an indefinite exemption.
- One specific action such as publishing to staging; never grant production access by default.

For example, if image digest `sha256:abc...` contains `lib-example@2.1.4` with an assessed CVE, the waiver should apply strictly to that package, version, finding, and digest. When a new image is built with a different digest, policy must re-evaluate. Never inherit waivers automatically solely because package names match.

## 8. Time-Bound Waiver Example

Illustrative YAML showing an exception for a specific finding:

```yaml
waivers:
  - id: WAIVER-2026-0042
    status: approved
    rule_id: vulnerability.high
    finding_id: CVE-2026-12345
    subject:
      package_url: pkg:maven/com.example/lib-example@2.1.4
      version: 2.1.4
      artifact_digest: sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
    scope:
      project_id: "24680"
      environment: staging
      release_ref: v2.7.0
    reason: "Upstream patch is incompatible with current runtime; verified call path is restricted."
    compensating_controls:
      - "Endpoint using this component is exposed only on the internal network."
      - "WAF rule blocks requests matching known exploit patterns."
      - "Monitoring alerts enabled for related processes and endpoints."
    owner: app-team-lead
    approver: security-risk-approver
    approved_at: "2026-12-01T09:00:00Z"
    expires_at: "2026-12-15T09:00:00Z"
    remediation_ticket: SEC-4821
```

IDs, packages, and digests here are illustrative. `expires_at` uses UTC in ISO 8601 format to prevent timezone ambiguity. This example waiver applies only to `staging` and grants no permission for `production`. If a release needs production deployment, it requires scope and approval matching production policy.

The policy evaluator must validate current time, `approved` status, valid approver, finding ID, package/version, artifact digest, project, environment, and release ref. If any condition fails to match, the waiver must not apply.

## 9. Waiver Proposal, Approval, and Expiration Workflow

```mermaid
flowchart TD
    A["Scanner detects finding"] --> B["Verify finding and assess risk"]
    B --> C{"Can it be fixed before release?"}
    C -->|"Yes"| D["Fix dependency/config and rescan"]
    D --> E["Policy gate re-evaluates"]
    C -->|"Not yet"| F["Create waiver request with scope and expiry"]
    F --> G["Owner + evidence + remediation ticket"]
    G --> H["Independent approver reviews"]
    H --> I{"Approved?"}
    I -->|"No"| J["BLOCK release"]
    I -->|"Yes"| K["Waiver approved and unexpired"]
    K --> L["Policy gate verifies exact finding/artifact/scope"]
    L --> M{"Still valid?"}
    M -->|"Yes"| N["WAIVED: allowed within scope"]
    M -->|"No"| J
    N --> O["Track remediation and expiry"]
    O --> P["Expired: BLOCK if finding remains"]
```

The workflow must record who requested the waiver, who approved it, what evidence was reviewed, and which artifact the decision covers. Requesters should never self-approve their own waivers, especially for production, critical findings, or license risks.

## 10. Managing Deadlines and Automatic Expiration

Expiration is a mandatory component of a waiver, not an optional reminder. Policy gates must compare `expires_at` against current UTC time on every run.

Rules to enforce:

1. Unapproved waivers: invalid and ineffective.
2. Expired waivers: ineffective; findings revert to blocking status per policy.
3. Not-yet-active waivers (if `starts_at` is set): not yet effective.
4. Malformed dates or missing expiration: invalid and ignored.
5. Revoked waivers: ineffective even if `expires_at` is in the future.
6. Expiring soon: notify owner and approver to fix the finding or request new approval beforehand.
7. Renewals: require a new review and approval with updated evidence; never auto-extend old expiration dates.

Never set infinite expirations or dummy dates like `2099-12-31` to bypass reviews. If the organization permits emergency exceptions, establish a separate break-glass procedure with full auditing and short lifetimes per published policy.

## 11. Integrating the Release Gate into GitLab CI/CD

Pipelines can be structured in steps:

1. Build the artifact and record its commit SHA and digest.
2. Generate SBOMs, run dependency/container/secret/license scans, and verify provenance/signatures.
3. Store reports alongside artifacts with subject metadata.
4. Policy gate downloads all reports and waiver manifests, validating schemas, scopes, and expirations.
5. Policy gate writes a decision report and exits with a code matching the decision.
6. Publish/deploy runs only when the policy gate succeeds.

Abbreviated configuration example:

```yaml
stages:
  - build
  - scan
  - policy
  - release

build_image:
  stage: build
  script:
    - ./ci/build-image.sh
    - ./ci/write-image-metadata.sh > image.env
  artifacts:
    paths:
      - image.env
      - image-metadata.json
    expire_in: 30 days

supply_chain_scan:
  stage: scan
  needs:
    - job: build_image
      artifacts: true
  script:
    - ./ci/generate-sbom.sh
    - ./ci/scan-dependencies.sh
    - ./ci/scan-container.sh
    - ./ci/scan-secrets.sh
    - ./ci/check-license-policy.sh
    - ./ci/verify-provenance.sh
  artifacts:
    when: always
    paths:
      - reports/sbom.cdx.json
      - reports/vulnerability-report.json
      - reports/license-report.json
      - reports/secret-report.json
      - reports/provenance-verification.json
    expire_in: 30 days

release_policy_gate:
  stage: policy
  needs:
    - job: build_image
      artifacts: true
    - job: supply_chain_scan
      artifacts: true
  rules:
    - if: '$CI_COMMIT_REF_PROTECTED == "true"'
    - when: never
  allow_failure: false
  script:
    - mkdir -p reports
    - >-
      ./ci/evaluate-release-policy.sh
      --image-metadata image-metadata.json
      --sbom reports/sbom.cdx.json
      --vulnerabilities reports/vulnerability-report.json
      --licenses reports/license-report.json
      --secrets reports/secret-report.json
      --provenance reports/provenance-verification.json
      --waivers policy/waivers.yml
      --environment production
      --decision-out reports/release-decision.json
  artifacts:
    when: always
    paths:
      - reports/release-decision.json
    expire_in: 1 year

publish_release:
  stage: release
  needs:
    - job: release_policy_gate
      artifacts: true
    - job: build_image
      artifacts: true
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
    - when: never
  script:
    - ./ci/publish-image-by-digest.sh image-metadata.json
```

This example assumes `ci/` scripts produce reports matching the schema expected by the policy evaluator and record metadata for the exact image digest. These are custom project jobs, not built-in GitLab commands. Verify that every report carries a matching `subject` digest; if any file is missing, invalid, or a scan failed, the evaluator must return a blocking status.

`allow_failure: false` makes the policy gate mandatory. The publish job depends on the gate, preventing release if the gate fails. Adjust `rules` for actual pipeline types, such as releasing only on protected tags. Never allow pipelines from forks or untrusted refs to consume production waivers or credentials.

## 12. Policy Evaluator Logic Example

The policy evaluator can be an internal script, OPA/Conftest, a platform policy engine, or a decision service. Regardless of tooling, logic must verify both findings and waivers before permitting release.

Pseudocode:

```text
load artifact metadata
require artifact digest and source revision

for each required report:
    require report exists
    require report schema is valid
    require report subject digest == artifact digest

findings = normalize all scanner findings
for each finding:
    if finding violates release policy:
        waiver = find exact waiver for finding + artifact + project + environment
        if waiver is absent:
            decision = BLOCK
        else if waiver is not approved or is expired or revoked:
            decision = BLOCK
        else if owner, independent approver, controls, ticket or expiry is missing:
            decision = BLOCK
        else if approver == requester or approved_at is in the future:
            decision = BLOCK
        else:
            record finding as WAIVED with waiver ID

if required evidence is missing or policy evaluation failed:
    decision = BLOCK

write signed/auditable decision report
exit 0 only for PASS or valid WAIVED
```

Waiver lookup must perform structured field matching rather than free-text substring searches in notes. For instance, a waiver for CVE A must never match CVE B; a staging waiver must never apply to production; a waiver for an old digest must never cover a new image.

## 13. Contents of a Decision Report

Every policy gate run should emit a machine-readable report to trace the decision.

Abbreviated JSON example:

```json
{
  "decision": "WAIVED",
  "project_id": "24680",
  "pipeline_id": "98765",
  "commit_sha": "abc123...",
  "subject": {
    "name": "registry.example.com/team/api",
    "digest": "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  },
  "environment": "staging",
  "policy_version": "2026.12",
  "evaluated_at": "2026-12-01T10:00:00Z",
  "findings": [
    {
      "id": "CVE-2026-12345",
      "severity": "HIGH",
      "decision": "WAIVED",
      "waiver_id": "WAIVER-2026-0042",
      "expires_at": "2026-12-15T09:00:00Z"
    }
  ]
}
```

Decision reports should record the artifact digest, commit, pipeline, policy version, evaluation timestamp, findings, waiver IDs, and expiration timestamps. Reports can be signed or stored in an immutable audit system if compliance requires proving historical decisions.

Never emit only `passed: true` or `waived: true` while omitting finding details. Reviewers and auditors must see exactly which exceptions were applied, by whom, and until when.

## 14. Separating Proposal and Approval Roles

Requesters are typically developers or service owners, remediation accountability belongs to the component owner, and approvers must hold risk-acceptance authority under organizational policy.

| Role | Responsibility |
|---|---|
| Developer/service owner | Verifies findings, proposes rationale, scope, and compensating controls. |
| Security/AppSec | Evaluates risk level, evidence validity, and waiver conditions. |
| Compliance/Legal | Approves exceptions involving licenses, data handling, or legal obligations as needed. |
| Release manager | Confirms waivers are active and match the exact release/environment. |
| Remediation owner | Tracks tickets and completes remediation before expiration. |

Do not permit the same person to both request and approve high-risk exceptions. For production, critical vulnerabilities, known exploited vulnerabilities, or prohibited licenses, policy may require two-tier approval or prohibit waivers entirely.

## 15. Monitoring Expiring Waivers

Beyond release-time checks, run scheduled jobs to review waivers:

- Waivers expiring within 7 days: remind owner and approver.
- Expired waivers: mark expired and block subsequent releases containing the corresponding finding.
- Overdue remediation tickets: escalate status and notify security/release owners.
- Waivers rendered obsolete because packages were upgraded: close the waiver and archive history.
- Waivers revoked due to new disclosures: invalidate immediately without waiting for expiry.

Reminder jobs do not replace expiry enforcement inside the release gate. Even if email or chat notifications fail, the policy evaluator must still block expired waivers.

## 16. Managing Emergency Exceptions (Break-Glass)

Some organizations require emergency releases during active outages. Break-glass must never be implemented as a pipeline variable like `SKIP_SECURITY=true` that any pipeline runner can toggle.

If policy permits break-glass, enforce:

1. Clearly defined qualifying incident types and authorized triggers.
2. Independent approval or an on-call escalation mechanism.
3. Strict scoping to the specific release, artifact digest, environment, and short validity window.
4. Recording rationale, evidence, decision-maker, and incident ticket.
5. Maintaining compensating controls and heightened monitoring.
6. Automatic expiration after a short duration with no auto-renewal.
7. Post-incident review and completion of remediation.

Break-glass must be audited as a high-risk exception. Do not apply it to known malware, exposed credentials, or non-waivable legal conditions if prohibited by organizational policy.

## 17. Avoiding Dangerous Waiver Anti-Patterns

| Unsafe Pattern | Problem | Better Alternative |
|---|---|---|
| `allow_failure: true` on all scan jobs | Broken scanners still let releases proceed. | Use a mandatory policy gate verifying reports exist and are valid. |
| `SKIP_SCAN=true` variable | Callers can bypass all checks. | Use per-finding/per-artifact waivers with approvers and expirations. |
| Waiving all CVEs for a package | Scope is too broad and silently covers new findings. | Bind waivers to specific finding IDs, package versions, and digests. |
| Waivers without expiration | Risk persists indefinitely. | Require `expires_at` and automatically block upon expiry. |
| Owners self-approving waivers | Lacks independent oversight. | Require an appropriately authorized, separate approver. |
| Editing scanner reports to remove findings | Destroys detection trails and decision history. | Keep original reports intact; store waivers and decision reports separately. |
| Storing waivers on unprotected branches | Unauthorized users can alter policy. | Store policies/waivers in repositories or systems with code review and audit trails. |
| Checking tags instead of digests | Tags can shift to another artifact after the gate. | Pin and match digests across scan, decision, publish, and deploy. |

## 18. Handling a Blocked Release

When the gate returns `BLOCK`, operators should follow this sequence:

1. Open the decision report to identify the blocking rule and finding.
2. Verify the finding belongs to the right artifact digest and commit.
3. If valid, upgrade/replace the dependency, fix configuration, or remove the secret.
4. If suspected to be a false positive, provide technical evidence and update rules/scanners through a reviewed workflow; never delete findings manually.
5. If immediate fixes are blocked, create a waiver with scope, owner, approver, controls, ticket, and expiry.
6. Re-run the pipeline so scanners and the policy gate evaluate the new artifact.
7. Confirm the published artifact matches the exact digest that passed the gate.

Never reuse an old decision report for a new digest. Every artifact must be evaluated against the current policy version and its own scan results.

## 19. Pre-Enablement Checklist for Release Gates

- Mandatory checks are defined by environment and risk level.
- SBOMs, scan reports, provenance, and signatures bind to the exact artifact digest.
- Missing reports, scanner errors, or indeterminate policy engine outputs block release.
- The policy gate sets `allow_failure: false` and is a required dependency for publish/deploy.
- Vulnerability, license, and secret thresholds are reviewed and versioned.
- Waivers specify finding ID, subject, digest, scope, reason, controls, owner, approver, ticket, and expiry.
- Requesters and approvers are separated based on risk level.
- Expirations are enforced automatically in UTC on every release.
- Expired or revoked waivers return findings to blocking status.
- No global bypass variables like `SKIP_SCAN` exist to skip policy.
- Decision reports record artifact digest, commit, pipeline, policy version, and waiver IDs.
- Published/deployed artifacts match the exact artifact that passed the gate.
- Processes exist to track expiring waivers and remediation tickets.
- Audit trails and dedicated break-glass procedures exist if permitted by the organization.

## 20. Key Takeaways

A release gate consolidates SBOM, vulnerability, secret, license, provenance, signature, and policy checks to decide whether an artifact can be released. When mandatory evidence is missing or unverifiable, the gate must fail closed. Waivers only accept specific risks within narrow scope, complete with rationale, compensating controls, owner, independent approver, remediation ticket, and UTC expiration. Original scanner findings remain untouched; the policy evaluator marks `WAIVED` only when a waiver is active and matches the exact finding, artifact digest, project, and environment. Once a waiver expires or is revoked, releases must be blocked until the finding is resolved or a new exception is approved. In GitLab CI/CD, place mandatory policy gates ahead of publish/deploy jobs and retain decision reports so every release decision can be inspected, traced, and audited.
