# Secret Scanning in Code Changes and Build Inputs

CI/CD pipelines process many types of data that can contain credentials: source code, Git history, configuration files, environment variables, dependencies, build scripts, container build contexts, caches, artifacts, logs, and test reports. A token or private key appearing in any of these areas may be committed, packaged, cached, baked into an image, or passed to another job. Therefore, secret scanning must cover both code changes and the actual inputs and outputs of the build process.

Secret scanning is the process of detecting values capable of granting access or authentication, then verifying findings, blocking leak paths, and remediating credentials if exposure occurred. Tools may use known patterns, entropy, syntactic context, internal checksums, or direct verification with providers. No single method detects all secrets; effectiveness depends on scan scope, how data is transformed, and controlling data paths.

In the DEVSECOPS_PIPELINE_SECURITY module, secret scanning serves as a security gate protecting source, workflows, runners, dependencies, artifacts, and release steps. The goal is to catch secrets before they leave controlled boundaries, restrict access during builds, and enforce revoke/rotate procedures when credentials are exposed.

## 1. Identifying Secrets and Sensitive Data to Detect

A secret is data that can be used to authenticate, authorize, or decrypt. Passwords are not the only items requiring scanning.

| Category | Examples | Impact if Exposed |
|---|---|---|
| Access tokens | Personal access token, API token, access token | Access to APIs, repositories, cloud, or services |
| Private keys | SSH private key, signing key, client key | Impersonation, system access, or artifact signing |
| User/service credentials | Username/password, service account credential | Logging in or executing actions under another identity |
| Cloud credentials | Access key, service account key, static workload credential | Access to cloud resources |
| Certificates and key material | Private key, password-protected PFX/P12, key store | Service impersonation or data decryption |
| Connection strings | Database URI, message broker credential | Access to internal data and systems |
| Webhook/signing secrets | HMAC secret, webhook token | Forging events or requests |
| Recovery material | Backup code, recovery token, technical seed phrase | Bypassing normal access recovery workflows |
| Build system secrets | Registry token, deploy token, package publish token | Tampering with dependencies, packages, or releases |

Distinguish secrets from sensitive data that does not directly grant access, such as personal information, customer data, or internal configurations. Those may require separate DLP or data classification scanners. Secret scanning does not replace data protection and privacy controls.

Do not store lists of real secret values inside policies or guidance documents. Use credential types, secret IDs, fingerprints, or protected patterns. When reporting findings, display only redacted portions and the location requiring remediation.

## 2. Scan Surface: Code Changes and Full History

Scanning pull request diffs detects new secrets before merge, but diff-only scanning is insufficient. Secrets may already reside in commit history, other branches, tags, files deleted from the working tree, or cherry-picked commits.

Minimum scope should include:

- Files added, modified, renamed, or deleted in pull requests.
- Contents of new commits and commit ranges introduced into the target branch.
- Configuration files, workflows, scripts, manifests, and lockfiles.
- Git history when a credential is found to have been committed previously.
- Tags and release source archives.
- Submodules, vendored code, and generated source committed to the repository.
- Binary files or archives supported for analysis by the scanner.
- Branches and repository mirrors that may hold copies.

When a secret is deleted in a new commit, the value may still remain in older commits. Deleting a file from the working tree does not remove Git objects or existing clones. If a real credential was ever committed, assume it may have been exposed and perform revocation/rotation; rewriting history only reduces copies and does not replace credential revocation.

Scanning full history can generate many legacy findings. Classify them by credential status, age, accessibility, and remediation evidence. Never ignore history simply because a finding is not in the current diff.

## 3. Scanning Build Inputs

Source code is only one of many build inputs. Secrets can enter the pipeline via downloaded files, dependencies, caches, build arguments, environments, mounted volumes, or code generation tools.

| Data Area | Examples | Risk |
|---|---|---|
| Build context | Files sent to Docker/BuildKit or builders | Secrets COPYed into layers or sent to remote builders |
| Workspace | Checked-out files, generated configs, test fixtures | Secrets packaged or uploaded |
| Dependencies | Package archives, source bundles, plugins | Packages containing embedded credentials or configuration data |
| Build scripts | Shell, Makefile, Gradle, npm scripts | Scripts printing or copying the environment |
| Environment | Job and child-process variables | Secrets inherited, dumped, or logged |
| Cache | Package cache, compiler cache, workspace cache | Secrets persisting long-term or restored by other jobs |
| Artifacts | Binaries, archives, images, packages | Secrets released to users or registries |
| Test output | Reports, snapshots, fixtures, stack traces | Request headers or sensitive configs recorded |
| Logs/diagnostics | Debug output, shell trace, crash dumps | Credentials persisted in logging systems |
| Deployment bundles | Manifests, Helm values, Terraform plans | Secrets embedded into deployment packages |

Trace the path of secrets from provisioning through job completion. If a tool receives a secret via environment variables and writes it to a file, pre-build source scanning will miss it. If a secret is added to a container image at build or runtime, inspect image configs and layers. If secrets appear only in logs, control pipeline logging and log storage systems.

## 4. Scanning Pre-Commit, in Pull Requests, and Server-Side

Multiple scan layers complement each other:

- **Pre-commit hooks:** fast feedback on developer machines, preventing accidental secret additions before creating commits.
- **Commit/push scanning:** inspects content pushed to the server.
- **Pull request gates:** scans diffs and commit ranges before merge.
- **Scheduled scans:** finds existing secrets in history, older branches, and long-lived repositories.
- **Post-build scans:** inspects generated workspaces, artifacts, images, and reports.
- **Registry scans:** inspects stored packages, images, or artifacts.
- **Runtime/configuration scans:** checks for secrets written into deployment systems or operational configurations where appropriate.

Pre-commit hooks can be bypassed or left uninstalled on some machines. Therefore, server-side and CI controls must act as the mandatory enforcement layer. Pull request gates must not rely solely on contributor-submitted results; trusted pipelines must execute approved scanner versions and configurations themselves.

Scheduled scans help uncover legacy secrets or long-unscanned history. Assign clear ownership and triage workflows to handle findings so alerts do not pile up unaddressed.

## 5. Detection Techniques: Patterns, Entropy, and Context

Secret scanners typically combine multiple techniques:

**Pattern matching:** identifies known token structures, key headers, connection strings, or credential formats. Its advantage is explainability; its limitation is that custom secrets or new formats may not match.

**Entropy analysis:** detects strings with high randomness. This can catch unstructured secrets, but tends to trigger false positives on hashes, UUIDs, binary encodings, and valid random data.

**Context-aware detection:** leverages variable names, filenames, syntax, keywords such as token/password/private key, and usage location to improve accuracy.

**Provider verification:** when supported, the scanner verifies credentials with the provider to determine whether they remain active. Verification must be performed safely, avoiding sending sensitive values to unapproved services or generating extra logs containing secrets.

**Custom rules:** organizations can define patterns for internal tokens, hostnames, key formats, or naming conventions. Rules must be reviewed to avoid being overly broad or exposing internal security structures.

Do not rely on a single technique. Patterns miss custom secrets; entropy creates false positives; provider verification is unavailable for all credential types and may hit rate limits. Combine multiple signals with an owner verification workflow.

## 6. Choosing Scanners and Managing Configuration

Scanners should be selected based on data scope, ecosystem, CI integration capability, and data protection requirements.

Evaluation criteria:

- Support for Git diffs, history, branches, and repositories.
- Support for text files, binaries, archives, and container images as needed.
- Built-in rules for common providers plus custom pattern support.
- Redaction mechanisms for secrets in output.
- Baseline support and distinguishing new findings from legacy findings.
- Machine-readable outputs to build security gates.
- Ability to run offline or inside controlled networks for sensitive data.
- Verified versioning, checksums/signatures, and release sources.
- Rule update mechanisms and change tracking.
- APIs or integrations for managing findings and remediation states.

Scanner configuration is part of security controls. Protect rule files, allowlists, baselines, and scanner-invoking workflows using code reviews and restricted write permissions. Never allow untrusted pull requests to modify rules to bypass detections within the same run.

Pin scanner versions or images using verified identifiers. Record tool version, ruleset version, scan scope, and policy version so results are reproducible.

## 7. Designing Security Gates by Confidence Level

A secret scanner provides protective value only if findings translate into action. Gates must define which finding types block merge, publish, or deploy.

| Finding Level | Recommended Action |
|---|---|
| Real credential, active or unknown status | Block merge/publish; require owner verification and remediation |
| Private key or signing material | Block immediately; trigger incident response and revoke/rotate |
| Confirmed revoked credential | Record remediation; check copies and history |
| Suspicious pattern not yet verified | Require time-bound review; do not print values |
| Test fixture or fake secret with evidence | Can narrowly allowlist with owner and periodic review |
| Secret in release artifact | Block publish/deploy and handle generated artifacts |
| Legacy history finding | Create owned finding; prioritize by status and scope |

Pull request gates can block new secrets in the diff. Release gates must also inspect artifacts and build outputs. Never globally exempt a finding across the entire organization just because one repository confirmed a false positive.

For critical systems, policy should fail closed when the scanner fails to run, cannot load required rules, or returns incomplete results. Where emergency overrides exist, exceptions must be approved, time-bound, and audited.

## 8. Distinguishing Real Secrets from False Positives

Scanners can flag hashes, UUIDs, test fixtures, public keys, sample tokens, or random non-credential strings. False positives must be verified with evidence, not simply marked ignored so the pipeline proceeds.

Verification workflow:

1. Identify the rule type and finding location.
2. Inspect usage context without displaying the full value.
3. Determine the issuer/provider and credential type.
4. Where safe and permitted, use provider verification mechanisms.
5. Check whether the secret exists in a secret manager or inventory.
6. Determine whether the value is a test fixture, placeholder, public identifier, or real credential.
7. Record the decision and evidence without copying the secret value into tickets.
8. If it is a false positive, create a narrow suppression scoped by fingerprint, path, and rule.
9. Set an owner, rationale, and review date on the suppression.
10. Verify the suppression does not hide other findings or new secrets in the same file.

Do not use broad directory allowlists such as ignoring entire config or test folders if those areas could hold real credentials. Never allow suppressions containing plaintext secret values, as they can leak inside configs. Prefer irreversible fingerprints or scanner finding IDs.

## 9. Scanning Configuration Files, Workflows, and Scripts

Configuration files often contain endpoints, tokens, credentials, or paths to secrets. Scan appropriate formats and locations:

- YAML/JSON/TOML and application config files.
- Environment files such as `.env` and per-environment copies.
- CI workflows, reusable workflows, and pipeline templates.
- Dockerfiles, Compose files, and build definitions.
- Terraform, Helm charts, and Kubernetes manifests.
- Shell, PowerShell, Makefiles, and build scripts.
- Package manifests, lockfiles, and registry config files.
- Test fixtures, mock responses, and snapshots.
- IDE or local developer tooling configs if committed.

Not every string named password is a secret; some are variable names or placeholders. Scanners should analyze context and return locations, rules, and redacted fingerprints. Reviewers must never ask contributors to paste secrets into pull requests to prove a finding is a false positive.

Also inspect how workflows pass secrets. A YAML file might contain no literal secret values yet map secrets into untrusted jobs or print the environment to logs. Secret scanning must coordinate with workflow security reviews and permission policies.

## 10. Scanning Container Build Contexts, Images, and Layers

Container builds have multiple places where secrets can appear:

- Files inside the build context.
- `COPY` or `ADD` instructions.
- `ARG`/`ENV` in Dockerfiles.
- Build logs and caches.
- Image configurations or layers.
- Files created during build stages.
- Files copied from builder to runtime stages.
- Container metadata and labels.

Do not scan only the final image. Secrets may persist in earlier layers even if deleted in a subsequent layer. A delete command in a later stage does not remove bytes from earlier layers.

Controls:

- Use `.dockerignore` to exclude secret files and unnecessary data from the build context.
- Use builder secret mounts instead of `ARG`/`ENV` for credentials.
- Never `COPY` environment files, keys, or credentials into images.
- Scan the build context before sending it to remote builders.
- Scan image configs and individual layers as supported by the scanner.
- Inspect build caches and temporary artifacts.
- Use multi-stage builds to restrict runtime image contents.
- Scan images post-build and pre-publish.

Secret mounts reduce the risk of secrets persisting in layers, but do not stop build scripts from reading and printing or copying them. Restrict processes granted secret access and inspect build step outputs.

## 11. Scanning Dependencies and Downloaded Inputs

Dependencies may contain embedded credentials due to packaging mistakes, test config files, or malicious code attempting to harvest secrets from runners. Scanners should inspect downloaded inputs within appropriate scope.

Sources:

- Package archives and source distributions.
- Git submodules and vendored dependencies.
- Build plugins, actions, and reusable workflows.
- Container base images and tool images.
- Binaries/toolchains downloaded during builds.
- Bootstrap scripts and installers.
- Files from artifact repositories or external URLs.

Controls:

- Download only from approved registries and sources.
- Pin versions/digests and verify integrity.
- Scan packages/images per policy.
- Review executable lifecycle scripts and plugins.
- Do not supply production secrets to dependency installation steps.
- Restrict network egress and filesystem permissions.
- Record dependency graphs, sources, and digests in build evidence.

Do not assume a package manager cache is already scanned merely because packages were downloaded earlier. Caches can be modified or contain files outside the original package. Scan and verify restored content before execution.

## 12. Inspecting Environments, Processes, and Secret Passing

Secrets may be provisioned from a secret manager without appearing in the repository. Even so, how they are passed into processes can expose values.

Review:

- Whether secrets are declared workflow-wide or only on required jobs/steps.
- Whether child processes inherit the environment.
- Whether shell tracing or debug prints commands after variable expansion.
- Whether CLIs accept secrets via argv, exposing them in process listings.
- Whether scripts write environment variables or configs to logs.
- Whether crash dumps, telemetry, or test reports capture memory/configs.
- Whether temporary files are created in the workspace or upload directories.
- Whether untrusted jobs can read another job's environment on shared runners.

Prefer workload identity or short-lived credentials. When secrets must be passed, use tool-supported mechanisms and limit scope. File-based secret scanning does not replace environment and process controls; combine it with runner policies and script reviews.

Never enable global debug mode in jobs holding secrets. For diagnostics, use dummy data and controlled logs. Never print real values to test masking.

## 13. Scanning Artifacts, Packages, Reports, and Output Data

A build can output artifacts containing secrets even when source code is clean. For instance, tests writing request headers to reports, build scripts bundling config files, or binaries embedding credentials from environment variables.

Outputs requiring inspection:

- Binaries, archives, and packages.
- Container images and layers.
- Frontend bundles, source maps, and static assets.
- Test reports, coverage, snapshots, and debug bundles.
- SBOMs, provenance metadata, and deployment manifests.
- Build logs, test logs, and diagnostic files.
- Intermediate artifacts passed between jobs.
- Release notes or generated documentation if they contain config data.

Place secret scanning post-build and pre-publish. If an artifact is built in one job and transferred to another, verify its digest and scan its contents before granting publish permissions. Artifacts must not enter official registries unless scanning completes per policy.

Some binary or archive formats require unpacking inside a sandbox. Limit size, extraction depth, file count, and scan duration to prevent archive bombs or uncontrolled resource exhaustion. Never execute suspicious files during scanning.

## 14. Finding Management and Remediation

Every finding needs an identifier, severity, location, owner, and status. Never manage findings by copying secrets into tickets.

| Field | Content |
|---|---|
| Finding ID | Scanner identifier |
| Repository/commit | Detection source |
| File/path/line | Location, excluding raw value |
| Rule/type | Secret type or pattern |
| Fingerprint | Safe fingerprint for deduplication |
| Confidence/severity | Confidence and impact level |
| Credential owner | Responsible team or service |
| Status | New, triage, confirmed, revoked, remediated, false positive |
| Due date | Remediation deadline per policy |
| Evidence | Run ID, scan version, redacted verification result |

Remediation must remove the secret from source or unnecessary data, replace the credential provisioning method, and prevent recurrence. If a real credential was committed, priority order is to revoke/rotate and assess unauthorized use. Only then address copies in Git history, artifacts, caches, and logs according to retention policies.

Do not merely edit a file so the finding disappears. The credential may still be valid and copies may already have been cloned or downloaded. Confirm the old credential is rejected and consumers have transitioned to the new credential.

## 15. Responding When a Secret Is Detected in Code Changes

When a scanner detects a new secret in a pull request or commit:

1. Block merge or publish per policy.
2. Do not display raw secrets in logs, comments, or finding UIs.
3. Identify the credential type, owner, and issuer.
4. Verify whether it is a real secret or a fake fixture.
5. If it is a real credential or cannot be ruled out, revoke/rotate immediately per procedure.
6. Check target service audit logs for anomalous activity.
7. Remove the value from source and replace it with a secret reference or workload identity.
8. Assess Git history, forks, mirrors, caches, artifacts, and logs that held copies.
9. Update the finding with evidence that the old credential is no longer valid.
10. Re-run the scanner on the diff and required scope.
11. Allow merge only when gates pass or an approved valid exception exists.

Never ask contributors to send real credentials to reviewers or incident channels. When verification is needed, use secret manager inventory, provider status APIs, or protected fingerprints.

## 16. Handling Secrets in Published Artifacts

If a secret appears in a published package, image, or artifact, the incident extends beyond the source repository.

Steps:

- Block promotion/deployment of the affected artifact.
- Identify the digest, version, registry, and all related releases.
- Revoke/rotate credentials that may have been embedded.
- Check registry download/access logs if available.
- Assess deployed environments and users that may have downloaded the artifact.
- Publish a replacement artifact after removing the secret and verifying a clean build.
- Revoke or mark the old artifact as unapproved.
- Handle copies according to retention, backup, and incident response policies.
- Verify SBOM/provenance and scan results for the replacement artifact.
- Document decisions regarding old versions and revocation timestamps.

Deleting a tag or release entry does not guarantee all copies disappear. Packages may have been mirrored, cached, or downloaded. A credential must be treated as exposed if the artifact was accessible to principals outside its intended scope.

## 17. Controlled Suppressions and Exceptions

Some findings may be false positives or intentional test data. Suppressions must be narrow enough not to hide new secrets.

Each suppression should include:

- Specific finding fingerprint or rule ID.
- Exact repository and path.
- Technical rationale and evidence.
- Responsible owner.
- Expiration date or review date.
- Environment and workflow scope.
- Revocation conditions if data changes.

Avoid these practices:

- Disabling a rule globally because of one finding.
- Ignoring entire config or test directories.
- Allowing any string sharing a token-like prefix.
- Storing plaintext secret values inside suppression files.
- Allowing contributors to add suppressions without review.
- Using an old baseline to hide new findings.

Suppressions must not be used for active real credentials. If secret-shaped test fixtures must be retained, use non-privileged fake values with documented confirmation. Scanner test modes or synthetic canaries may be used per vendor guidance.

## 18. Protecting the Scanner and Result Integrity

Secret scanners are also pipeline components and must be protected. If an attacker replaces the scanner, rules, or results, security gates can report false clean states.

Controls:

- Pin scanner versions or image digests.
- Verify binary signatures/checksums.
- Manage rulesets in a protected repository.
- Restrict permissions to edit workflows and scanner configurations.
- Run scanners in jobs with minimal read permissions.
- Prevent pull request code from modifying policies to disable scans.
- Store machine-readable results alongside run ID, commit SHA, and tool version.
- Protect logs/findings from modification by contributor jobs.
- Verify the scanner does not upload source or secrets to out-of-scope services.
- Monitor rule updates and behavioral changes.

If a scanner fails to run or results are missing, status must be inconclusive/fail per policy—never interpreted as no secrets. Gates must distinguish no findings from scan failed, partial scan, and unsupported file.

## 19. Example Pull Request and Artifact Scanning Workflow

Conceptual example:

~~~yaml
name: Secret checks

on:
  pull_request:

permissions:
  contents: read

jobs:
  scan-changes:
    runs-on: isolated-runner
    steps:
      - name: Checkout reviewed range
        uses: vendor/checkout@FULL_REVIEWED_COMMIT_SHA
      - name: Scan source and history range
        run: secret-scanner scan --diff-base BASE_COMMIT --redact --format sarif
      - name: Build without release credentials
        run: ./scripts/build.sh
      - name: Scan build outputs
        run: secret-scanner scan-artifacts ./dist --redact
~~~

This example illustrates structure only, not a copy-pasteable configuration. Action placeholders must be replaced with verified commit SHAs, a trusted base commit must be configured, and the scanner must be verified to inspect the exact diff/history. For pull requests from forks, never grant release secrets. Output artifacts should be uploaded only after scans pass policy.

In release pipelines, add scans for images/packages and deployment bundles pre-publish. Scan results must bind to the artifact digest so results from a different artifact cannot be reused.

## 20. Testing Secret Scanning Effectiveness

Test both detection capabilities and non-leakage of secrets during scanning itself.

| Test Case | Expected Result |
|---|---|
| Fake secret matching known pattern in diff | Scanner detects and gate blocks |
| Fake secret located only in older commits | History scan detects |
| Fake secret in new config file | Scanner pinpoints path and rule, redacts value |
| Fake secret in build output | Artifact scan detects pre-publish |
| Fake secret in older container layer | Image/layer scan detects if supported by scanner |
| Revoked real credential | Finding handled by status without deleting evidence |
| Non-credential UUID/hash | Narrow false-positive handling workflow exists |
| Scanner fails to run | Gate reports failed/inconclusive, does not pass |
| Unsupported file format | Explicitly reports unscanned scope |
| Expired suppression | Finding is re-evaluated |
| Pull request from fork | Does not receive release secrets |
| Scanner output contains raw value | Test fails; fix redaction before rollout |
| Artifact altered after scan | Digest mismatch, requiring re-scan |

Use synthetic tokens or canaries without real permissions per scanner documentation. Never generate or commit production credentials for testing. Record expected/actual results, tool version, ruleset version, and commit SHA.

## 21. Operational Metrics and SLAs

Metrics help evaluate control quality:

- Percentage of repositories scanned on pull requests and pushes.
- Percentage of branches/repositories scanned for history.
- Percentage of build artifacts and container images scanned pre-publish.
- Ratio of fully completed scans versus failed/partial scans.
- Number of new secrets blocked pre-merge.
- Time from detection to revocation/rotation.
- Percentage of findings with owner and deadline.
- Number of active, expiring, and overdue suppressions.
- Percentage of confirmed false positives backed by evidence.
- Number of published artifacts requiring recall due to secret exposure.
- Percentage of scanners/rulesets kept updated per policy.
- Synthetic secret test pass rate.

Do not optimize by reducing finding counts via loosening rules or expanding suppressions. Track detection quality, scan scope, remediation time, and actual credential exposure incidents.

## 22. Common Mistakes

- **Scanning only the current diff:** misses secrets in history or other branches.
- **Scanning only source:** misses secrets introduced in builds, reports, or artifacts.
- **Trusting pre-commit hooks:** hooks can be skipped or left uninstalled.
- **Relying solely on entropy:** creates high false positives and misses low-entropy structured secrets.
- **Printing raw findings for debugging:** the scanner creates additional copies of secrets in logs.
- **Deleting secrets without revoking:** old credentials remain usable.
- **Disabling rules too broadly:** hides new findings and real secrets.
- **Not scanning container layers:** secrets persist in layers even when deleted in later layers.
- **Granting secrets to untrusted code jobs:** code can read and exfiltrate credentials before scanners finish.
- **Treating zero-finding scans as pass despite scan errors:** creates false assurance.
- **Failing to check caches and intermediate artifacts:** secrets persist after source is cleaned.
- **Not binding scan results to digests:** results can be misapplied to different artifacts.

## 23. Completion Criteria for a Secret Scanning Cycle

A pipeline can be considered to perform controlled secret scanning when:

1. Secret types and protected data are defined.
2. Pull requests, commits, history, and relevant branches are scanned per policy.
3. Configuration files, workflows, scripts, and manifests are in scope.
4. Build contexts, dependencies, caches, and workspaces are evaluated.
5. Artifacts, images, reports, and deployment bundles are scanned pre-publish/deploy.
6. Scanners and rulesets are pinned, verified, and protected from unauthorized changes.
7. Outputs are redacted and do not create extra copies of secrets.
8. Gates distinguish no finding, finding, scan failure, and partial coverage.
9. Findings have owners, severities, statuses, and SLAs.
10. False positives/suppressions have fingerprints, rationales, owners, and review dates.
11. Exposed real credentials are revoked/rotated and checked for anomalous use.
12. Published artifacts containing secrets are blocked, assessed, and replaced.
13. Synthetic secret testing covers source, history, build outputs, and images.
14. Scan results link to commits, runs, tool versions, and artifact digests.
15. Audits and coverage reports identify unscanned areas.

If a data type is unsupported by the scanner, document the gap and apply compensating controls such as sandboxed extraction, custom patterns, DLP, or specialized review. Never mark the entire pipeline safe when only part of the source was scanned.

## 24. Frameworks and References

The following resources support secret scanning implementation in CI/CD:

- **OWASP Secrets Management Cheat Sheet:** secret lifecycle, provisioning, storage, and revocation.
- **OWASP CI/CD Security Cheat Sheet:** pipeline, runner, workflow, and credential risks.
- **GitHub secret scanning documentation:** repository secret detection, push protection, and custom patterns.
- **GitLab Secret Detection documentation:** repository and pipeline secret scanning.
- **Gitleaks documentation:** Git repository secret detection and rule configuration.
- **TruffleHog documentation:** secret detection and verification across supported sources.
- **NIST SP 800-61:** security incident handling procedures.
- **NIST SP 800-218, Secure Software Development Framework (SSDF):** securing development and build workflows.

Capabilities, recognized credential types, and verification methods vary across tools and versions. Check current documentation, protect scan data, and test with synthetic credentials. The objective is to detect secrets in code changes as well as critical build inputs and outputs, prevent credentials from being released, and prove through audits that findings were remediated.
