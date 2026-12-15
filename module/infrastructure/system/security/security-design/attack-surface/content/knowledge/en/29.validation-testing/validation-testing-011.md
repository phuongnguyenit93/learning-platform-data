# Secret Scan

## Context

Secrets are authentication data or cryptographic material that allow a person or workload to access resources: passwords, API keys, access tokens, refresh tokens, private keys, certificates, webhook signing secrets, connection strings, and cloud credentials. If secrets appear in source code, Git history, config files, container images, build artifacts, CI/CD logs, or shared documents, anyone able to read those locations can claim the corresponding access.

Secret scanning is the systematic search for potential secrets across repositories, version history, and related storage locations. Its goal is to detect credentials accidentally placed in development or operational assets early, assess exposure, revoke or rotate secrets, and prevent recurrence.

In attack surface management, a secret links an identity to resources. An API key in a repository can create a path from a developer account to a cloud project; a private key inside an image can allow service impersonation; a token in logs can open access to data. Therefore, scan findings must be tied to owners, credential types, permission scopes, locations, and active status.

## Learning Outcomes

After this lesson, learners will be able to:

- Identify common secret types and exposure locations.
- Design secret scan scope covering source, Git history, configs, artifacts, and build environments.
- Choose detection rules and manage false positives under control.
- Evaluate risk by validity, privileges, exposure scope, and exploitability.
- Coordinate credential revocation or rotation, usage investigation, and handling of copies.
- Integrate secret scanning into development, CI/CD, and secret lifecycle management.

## 1. What is a secret and why scan for it?

A secret is a value that must stay confidential because it proves identity, grants permissions, or enables decryption. Common categories:

| Category | Examples | Impact if Exposed |
|---|---|---|
| Cloud credentials | Access keys, service account keys, workload tokens | Resource, data, or control plane access |
| Source control tokens | Personal access tokens, deploy tokens, CI tokens | Reading code, altering repositories, or running pipelines |
| API credentials | API keys, bearer tokens, client secrets | Calling APIs under the application's identity |
| Database credentials | Username/password, connection strings | Reading or modifying data |
| Private keys and certificates | SSH private keys, TLS private keys, signing keys | Impersonating services, decrypting, or signing data |
| Application secrets | Session signing keys, encryption keys, OAuth secrets | Forging sessions, decrypting data, or hijacking integrations |
| Webhook and integration secrets | Signing secrets, shared secrets | Forging events or calling integrated services |
| Recovery material | Recovery codes, MFA seeds, backup keys | Bypassing or recovering access |

Not every long string or high-entropy value is a secret. IDs, public hashes, checksums, and test fixtures can resemble credentials. Conversely, a secret can be short or structured in a recognizable way. Combine pattern matching, entropy, context, and verification with the credential issuer.

Secret scanning detects traces, but it does not replace secret managers, authorization policies, rotation, revocation, or access control. Nor does a clean scan prove an organization has never leaked a secret: tools can miss new formats, unscanned repositories, or credentials stored in out-of-scope locations.

## 2. Defining the surface to scan

Do not limit scans to the current source directory. Secrets can persist across many layers:

| Area | Example Contents | What to Check |
|---|---|---|
| Working tree | `.env`, YAML, JSON, XML, scripts, notebooks | Hardcoded sensitive values or values copied from environments |
| Git history | Old commits, branches, tags, merge requests | Secrets removed from current files but lingering in history |
| Repository metadata | Exported CI variables, issues, snippets, release notes | Tokens or credentials pasted into discussions and metadata |
| CI/CD | Job logs, caches, workspaces, build parameters | Secrets printed, saved in artifacts, or passed via command lines |
| Artifacts | Packages, binaries, source maps, images, archives | Config files or secrets bundled into builds |
| Containers and images | Layers, environment variables, build args, history | Secrets remaining in layers despite deletion in later layers |
| Infrastructure as Code | Terraform, Helm, Kubernetes manifests, templates | Credentials in default variables or manifests |
| Documentation | Runbooks, wiki exports, sample configs | Real secrets used in examples or guides |
| Logs and telemetry | Application logs, traces, crash dumps | Headers, query strings, or exceptions containing tokens |
| Storage and backups | Object storage, snapshots, backup archives | Older copies holding superseded credentials |

Clearly specify in-scope repositories, organizations, projects, branches, tags, registries, artifacts, and environments. For vendor or third-party systems, scan only data the organization is authorized to access and process. Never extend scans to public repositories or other people's tenants without authorization.

## 3. Preparing data and scan permissions

Before running tools, identify:

1. Owners of repositories, pipelines, registries, and secret managers.
2. Scope of branches, tags, commit history, submodules, and repository mirrors.
3. File formats, size limits, binary files, and justified directory exclusions.
4. Report storage location, retention period, authorized readers, and redaction rules.
5. Procedures when high-privilege or externally exposed credentials are found.
6. How to test the scanner with dummy fixtures to confirm rules work.

Scanners require least-privilege read access to target content. Avoid granting organization-wide admin tokens when only one repository needs reading. If a tool needs credentials to read source control, store them in a secret manager or secure integration mechanism—never pass tokens via command history.

Prefer running on controlled clones or workspaces, limiting concurrency and resources so build systems are not impacted. Reports may contain locations and partial secret values; enable redaction options if available, restrict read access, and never attach raw reports to public tickets.

## 4. Detection techniques

A solid workflow combines multiple techniques:

### Patterns and signatures

Matches strings with known formats, such as API key prefixes, token structures, private key headers, or connection strings. Patterns generally have good precision for vendor-issued credentials, though they can miss custom formats or encoded secrets.

### Entropy

Evaluates string randomness to spot candidate tokens or keys. High entropy may simply be IDs, hashes, or compressed data; low entropy does not rule out weak passwords. Use entropy as a supporting signal, not a standalone verdict.

### Context and keywords

Searches for variable names like `password`, `secret`, `token`, `private_key`, `client_secret`, `connection_string`, or related config fields. Inspect surrounding lines, filenames, resource types, and usage. A variable named `secret_example` might hold a placeholder; a generic `value` field might hold a real credential.

### Issuer verification

Some platforms support checking credential status or recognizing secrets they issued. Use official verification mechanisms only within authorized scope, avoiding sending sensitive values to out-of-policy external services. Never attempt logins or API calls with suspected secrets just to "see if they work" without explicit process and authorization.

### History and artifact analysis

Scan commit history, tags, branches, and artifact layers. A secret removed from current files may still remain in older commits or image layers. Scanning source trees without scanning history and artifacts leaves significant blind spots.

## 5. Organizing a secret scan run

Sample workflow:

1. Gather in-scope repositories, artifacts, and owners.
2. Record scanner version, rule set, and exclusion config.
3. Create dummy fixtures representing target formats.
4. Run scans on authorized working trees and version history.
5. Scan configs, images, packages, logs, and artifacts per scope.
6. Normalize results by secret type, location, and repository.
7. Redact values, deduplicate, and evaluate false positives.
8. Link findings to owners, secret managers, and credential issuers.
9. Revoke or rotate risky credentials per playbook.
10. Re-scan and confirm old credentials are no longer accepted.
11. Update tickets, inventories, exceptions, and preventive rules.

```mermaid
flowchart TD
    A[Lock scope and owners] --> B[Prepare scanner and rules]
    B --> C[Test with dummy fixtures]
    C --> D[Scan source, history, and artifacts]
    D --> E[Normalize and redact results]
    E --> F{Real secret still at risk?}
    F -- No --> G[Record false positive or invalidated value]
    F -- Yes --> H[Identify owner and secret permissions]
    H --> I[Revoke or rotate]
    I --> J[Investigate usage and copies]
    J --> K[Re-scan and verify]
    G --> L[Update reports and controls]
    K --> L
```

## 6. Examples of running scanners in repositories

Secret scanning tools such as Gitleaks or TruffleHog can be used. Pin the tool version, read documentation matching that version, and configure output to avoid exposing values in reports.

Example with a Gitleaks version supporting the `detect` command, run inside an authorized repository:

```bash
gitleaks detect \
  --source . \
  --redact \
  --report-format json \
  --report-path secret-scan-report.json
```

This is a configuration example; verify syntax against the organization-approved version before adding to pipelines. Reports may still hold paths, commits, rule IDs, and sensitive metadata, so store them in access-restricted locations.

Another example scans a filesystem with TruffleHog in an authorized workspace:

```bash
trufflehog filesystem . --json
```

JSON output may include sensitive details depending on settings and version. Never send raw output to chats, public build logs, or broadly readable artifacts. Verify redaction options and report storage before running on real repositories.

To test scanner configurations, create clear dummy fixtures, for example:

```text
EXAMPLE_API_KEY=TEST_ONLY_NOT_A_REAL_CREDENTIAL_123456
EXAMPLE_PASSWORD=placeholder-for-secret-scan-test
```

Fixtures must never contain real credentials or usable tokens. After testing rules, remove fixtures from production repositories or keep them inside intentionally excluded, documented test directories.

## 7. Scanning Git history

Secrets may be committed and removed in a later commit. Scanning only the current working tree is therefore insufficient. History scope should include branches, tags, and commits reachable by cloning or checking out per repository policy.

When scanning history, record:

- Repository and commit containing the trace.
- Branches or tags reaching that commit.
- Commit author and timestamp if needed for investigation.
- Secret type and issuing system managing it.
- Whether the commit was shared, forked, mirrored, or included in releases.

Never assume deleting a commit or rewriting history invalidates a credential. Clones, forks, caches, and artifacts may still retain the content. Prioritize revoking or rotating the credential first; then evaluate history cleanup per source control governance. History rewrites alter commit hashes and affect branches and pipelines, so they require coordination, backups, and owner approval.

## 8. Scanning containers, packages, and artifacts

Secrets can slip into images via Dockerfiles, build arguments, environment variables, config files, or intermediate layers. Deleting a file in a new layer does not remove data from earlier layers. Inspect:

- Image filesystems and individual layers per scanner capabilities.
- Image history, build metadata, and default environment variables.
- Packages, archives, binaries, source maps, and release artifacts.
- Build runner caches and workspace directories.
- Kubernetes manifests, Helm values, and pre-deployment rendered files.
- SBOMs or build metadata if sensitive references appear inappropriately.

Never pass secrets in Docker build arguments if the build mechanism persists values in metadata or history. Use platform-appropriate secret mounts. Never bake credentials into shared images; inject runtime secrets via identity and secret managers.

When a secret is found in a released artifact, identify registries, tags, deployed environments, and consumers. Revoke the credential, replace the artifact, update tags or digests per release procedure, and check cached or mirrored copies.

## 9. Scanning configurations, IaC, and CI/CD

`.env`, YAML, JSON, Terraform, Helm, Kubernetes manifests, and deployment scripts frequently hold sensitive configurations. Secret scanning should distinguish references to a secret manager from literal hardcoded secrets.

A better configuration pattern references the secret name:

```yaml
database:
  credentialRef:
    provider: secret-manager
    name: commerce/database/runtime
```

Actual values are retrieved at runtime by the workload using authorized identity from the secret manager. Never store real secrets in manifest files or commits.

In CI/CD, inspect places prone to leaking secrets:

- Shell commands printing environment variables or enabling debug mode.
- Failed tests logging request headers or connection strings.
- Artifacts bundling `.env`, config files, or credentials files.
- Caches and workspaces not purged per policy.
- Pipelines sharing secret read permissions across multiple projects.
- Pull requests from untrusted sources accessing pipeline secrets.

Log masking is only a secondary defense. If a secret is transformed, encoded, split, or printed in a different format, masking may miss it. Pipelines must restrict which secrets are issued to jobs, their lifetimes, and contextual access.

## 10. Triaging and classifying risk

Not every finding shares the same priority. Assess these factors:

1. **Authenticity:** is it a real credential or a placeholder, test fixture, or random string?
2. **Status:** active, expired, revoked, or unknown?
3. **Permissions:** can the credential read data, deploy code, administer tenants, or alter billing?
4. **Exposure scope:** public repository, private, internal, broad logs, released artifacts, or personal machines?
5. **Age and reachability:** recent or old commit, forks or copies present, signs of anomalous use?
6. **Dependencies:** which services use the secret and what disruption could rotation cause?
7. **Evidence:** detection source, rule, commit, path, and confidence level.

For example, an active private key in a public repository requires urgent action. An obvious placeholder inside a test directory may be a false positive. A revoked token lingering in Git history still warrants reviewing pre-revocation exposure, copies, and history cleanup requirements.

Record technical severity, environmental risk, and remediation priority separately. Never downgrade a finding simply because the secret was removed from the working tree; verify credential status and copies.

## 11. Handling exposed secrets

Once a real secret is confirmed potentially exposed, follow the playbook in coordination with the owner:

1. **Identify the credential:** type, owner, issuing system, permission scope, and expiration.
2. **Assess exposure:** repositories, commits, artifacts, logs, forks, mirrors, and potential readers.
3. **Revoke or rotate:** invalidate the old credential or replace it with a new one per provider procedure.
4. **Update consumers:** transition workloads to the new secret, verify functionality, and remove old references.
5. **Investigate usage:** inspect audit logs, API activity, logins, permission changes, and data access over the relevant timeframe.
6. **Clean up copies:** replace artifacts, purge logs or stored copies per policy, check forks and mirrors; rewrite history when approved.
7. **Re-scan:** verify the old credential is no longer accepted and in-scope traces are addressed.
8. **Document:** record owner, timestamps, decisions, evidence, impact, and preventive measures.

If the credential holds high privileges or shows signs of abuse, trigger the incident response process. Do not wait for an org-wide scan to revoke an actively abused secret. If immediate revocation could disrupt services, the incident commander and owner must sequence mitigations by impact, documenting timelines and compensating controls.

Never put secret values in tickets or reports. Use credential IDs, securely designed fingerprints, rule IDs, or secret manager references for communication.

## 12. False positives and exceptions

False positives can come from test keys, random strings, hashes, IDs, or documentation examples. Handling workflow:

- Inspect surrounding context and origin.
- Confirm the value was not issued by a provider and is not used as a credential by the application.
- Record justification, evidence, and verifier.
- Create a narrow allowlist scoped by rule, file, path, or non-sensitive fingerprint where supported by tools.
- Assign an owner and review date to the exception.

Never exclude entire configuration directories or file extensions simply because a scanner produces noise. An overly broad allowlist can hide a real credential in the next scan. Prefer fixing fixtures or tuning specific detection rules, then re-test with dummy data.

Expired or revoked secrets may still need handling if exposed publicly, if they can be reactivated, or if policy requires data removal. Record the invalidated state with evidence from the issuing system.

## 13. Preventing secrets from reappearing

Secret scanning works best when placed at multiple checkpoints across the development lifecycle:

- Pre-commit or pre-push hooks to warn before commits are shared.
- Pull requests to block merges introducing unhandled secrets.
- CI pipelines to scan source and history within scope.
- Build and release to scan images, packages, and artifacts.
- Registries and storage for periodic checks of released assets.
- Pipeline and application logs to catch printed secrets.
- Historical repositories to uncover old or forgotten credentials.

Merge blocking should provide an exception workflow for emergencies, requiring an owner, justification, and expiration. Never turn alerts into an automated gate that teams neither understand nor respect, leading to mass bypassing.

Additional design controls:

- Use secret managers or vaults instead of hardcoded values.
- Prefer workload identity and short-lived credentials.
- Apply least privilege, separating credentials per application and environment.
- Restrict secret read access by job, branch, repository, and user.
- Mask sensitive data in logs, traces, exceptions, and support bundles.
- Rotate periodically or on events and revoke unused credentials.
- Monitor secret manager access and alert on anomalous behavior.
- Train teams on using placeholders and secure configuration patterns.

## 14. Governance and metrics

Each finding should store ID, repository or artifact, location, commit, rule, secret type, owner, verification status, credential status, priority, detection date, revocation date, re-scan result, and related exceptions. Reports must be redacted and access-controlled.

Useful metrics:

- Verified secrets by type and detection location.
- Percentage of repositories, branches, tags, and artifacts within scan scope.
- Time from detection to credential revocation or rotation.
- Percentage of real secrets resolved within SLA.
- Number of active credentials appearing in repositories or artifacts.
- False positive rate and overdue exceptions.
- Percentage of pipelines running secret scans and enforcing policy merge blocks.
- Number of recurrences after remediation.
- Number of long-lived credentials replaced by workload identities or short-lived credentials.

Do not measure success solely by falling finding counts. A scan may show fewer findings because rules were loosened or scope narrowed. Always track coverage, rule quality, credential status, and verification evidence.

## 15. Common mistakes

**Scanning only the working tree.** Secrets can linger in Git history, image layers, artifacts, logs, and backups.

**Deleting a secret without revoking it.** Copies may survive in forks, clones, or caches. Credentials remain usable until invalidated.

**Printing values in reports.** Reports become a new secret store. Enable redaction and restrict access.

**Relying solely on entropy.** Random strings may be IDs; real secrets may not have high entropy. Combine patterns and context.

**Overly broad allowlists.** Ignoring entire files or directories can hide real credentials. Exceptions must be narrow, owned, and reviewed.

**Sharing one credential across many workloads.** Compromising one secret impacts multiple systems and blocks independent rotation.

**Ignoring CI/CD logs.** Secrets protected in source can still be printed during build or test steps.

## 16. Secret scan checklist

- [ ] Scope covering repositories, history, artifacts, images, logs, and storage is defined.
- [ ] Owners, scan permissions, scanner version, and rule set are documented.
- [ ] Scanner is tested using dummy fixtures containing no real credentials.
- [ ] Reports are redacted and stored in access-controlled locations.
- [ ] Relevant branches, tags, commit history, and artifacts are covered.
- [ ] Findings are verified by context, credential status, and permissions.
- [ ] Risky real secrets are revoked or rotated per playbook.
- [ ] Audit logs and credential activity are investigated where needed.
- [ ] Copies, forks, mirrors, caches, and artifacts are accounted for.
- [ ] False positives and allowlists have rationale, owners, and review dates.
- [ ] Re-scanning confirms old secrets are invalid and traces are handled.
- [ ] Secret scanning is integrated into pre-commit, CI/CD, and releases.

## 17. Applied exercise

An organization observes four secret scan findings:

| Finding | Location | Context |
|---|---|---|
| F-01 | Git history of a public repository | String formatted like a cloud access key, committed three months ago |
| F-02 | Test fixture file | Value prefixed `TEST_ONLY`, created for unit tests |
| F-03 | Production pipeline CI log | Authorization header appeared in job log readable by many users |
| F-04 | Old container image | Private key found in build layer, image previously deployed to staging |

Create a remediation plan:

1. Specify evidence to gather to verify each finding without printing secret values.
2. Classify real secrets, false positives, and expired secrets; identify missing data.
3. Prioritize by validity, privileges, exposure scope, and locations of copies.
4. Choose revocation or rotation actions for F-01, F-03, and F-04; explain how to keep services running during credential swaps.
5. Specify how to handle Git history, CI logs, and image layers after credentials are invalidated.
6. Design a narrow rule or allowlist for F-02 and how to re-verify.
7. Propose scan integration points to prevent recurrence and tracking metrics.

Deliverables must include a finding table, owner, verification status, priority, actions, deadlines, and closure evidence. Never copy real secrets into submissions; use finding IDs or dummy values.

## Conclusion

Secret scanning uncovers credentials introduced into source, history, configurations, pipelines, and artifacts before they become lasting access paths. Define comprehensive scope, combine patterns with context, protect reports, verify credential states, and revoke or rotate promptly. Embed scanning at lifecycle checkpoints while managing secrets through secret managers, workload identities, and least privilege to curb recurrence.
