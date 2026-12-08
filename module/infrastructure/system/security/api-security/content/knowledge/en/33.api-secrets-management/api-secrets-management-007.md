# Scanning for Secrets in Source, Images, and Artifacts

Secrets such as API keys, access tokens, private keys, database passwords, OAuth client secrets, and webhook signing keys routinely surface during software development, builds, and releases. A secret may be committed to Git, packaged in a JAR, left inside an old container image layer, emitted in a source map, or printed to a build log. Deleting the line containing a secret from current source does not erase it from Git history, image layers, caches, or already-published artifacts.

Secret scanning is the process of finding credentials and sensitive authentication data across storage sources and build outputs, assessing exposure severity, and remediating by revoking/replacing credentials and eliminating distribution paths. Scanning must cover the entire lifecycle: **source repositories, Git history, pull requests, build contexts, container images, image layers, packages, and release artifacts**.

Secret scanning is not merely searching for strings that look like API keys. An effective program combines pattern detection, entropy/context, controlled provider verification, false-positive triage, exception governance, rotation workflows, and post-remediation verification. Never let scanner reports leak the very secrets they detect.

## 1. Objectives and Scanning Scope

A secret scanning program must answer:

- Which secrets exist in source, Git history, images, or artifacts?
- What type, provider/service, and environment does each secret belong to?
- Which file, layer, package, or build metadata contains the secret?
- Has it been committed, pushed, published, or deployed?
- Is the credential still valid, what permissions does it carry, and what resources can it access?
- Who is the owner responsible for revoking and replacing it?
- Which builds, image digests, releases, or registries contain the secret?
- After remediation, do copies still linger in caches, history, forks, mirrors, or older artifacts?

Minimum scope should include:

| Area | What to Scan |
|---|---|
| Source working tree | Tracked files, new files, configs, test fixtures, and scripts |
| Git repository | Branches, tags, commit history, merge/pull requests, and other refs |
| Build context | Files sent into Docker/build systems, generated configs, and dependency bundles |
| Container image | Image config, metadata, filesystem, and all inspectable layers |
| Package | JAR, WAR, EAR, ZIP, TAR, wheels, npm packages, binaries, and nested archives |
| Release artifact | Static bundles, source maps, debug symbols, installers, charts, and manifests |
| Artifact/Container registry | Published artifacts, older versions, and deployed digests |
| CI/CD output | Build logs, test reports, caches, workspace snapshots, and exported environments |

Scanning only the current source directory misses secrets in history, older image layers, and release packages. Scanning only the final container filesystem can likewise miss data deleted in a top layer yet still present in an underlying layer.

## 2. Which Secrets Must Be Detected?

Secrets are not limited to passwords. Common types:

| Type | Examples | Risk |
|---|---|---|
| API key | Payment, email, maps, or SaaS API keys | Call APIs on the organization's behalf, consume quotas, or read data |
| OAuth credential | Client secrets, refresh tokens, access tokens | Impersonate clients/users or access resource servers |
| Signing key | JWT HMAC secrets, RSA/EC private keys | Forge tokens or assertions |
| Encryption key | KEKs/DEKs, application encryption keys | Decrypt data or break data confidentiality |
| Database credential | Usernames/passwords, connection strings | Access, modify, or delete data |
| Cloud credential | Access keys, service account keys, workload tokens | Access cloud resources and control planes |
| Webhook secret | HMAC signing secrets | Spoof webhooks or forge callback verification |
| SSH/TLS key | Private keys, client certificate keys | Impersonate hosts, workloads, or operators |
| Personal access token | Git hosting, package registry, CI tokens | Read repositories, publish packages, or alter pipelines |
| Session/bearer token | Cookies, bearer tokens, temporary credentials | Hijack sessions or invoke APIs with another party's rights |

A random-looking string is not necessarily a secret; conversely, a secret may have low entropy or live in an ordinary-looking filename. Use multiple signals rather than relying solely on regex or entropy.

## 3. Commonly Overlooked Secret Locations in Source

Secrets can appear in:

- Config files such as YAML, JSON, TOML, XML, properties, and dotenv.
- Source code, comments, tests, samples, fixtures, mocks, and notebooks.
- Shell scripts, PowerShell, SQL migrations, and automation.
- Dockerfiles, compose files, build scripts, and pipeline YAML.
- Helm charts, Kubernetes manifests, Terraform/Pulumi configurations, and plans/states.
- READMEs, internal docs, code snippets, and generated documentation.
- Frontend JavaScript bundles, source maps, and static configuration.
- Certificate/private key files, keystores, PEM, P12/PFX, and JKS.
- Binaries, archives, backups, dumps, and export files.

Filenames such as **.env.example**, **application-test.yml**, or **config.sample.json** are not automatically safe. Developers may copy real secrets into examples and forget to replace them with placeholders. Test credentials can also get reused in staging/production.

Do not scan only familiar file extensions. Files can be renamed, or secrets embedded inside binaries or archives. Scanners should detect file types by content/magic bytes where appropriate, while enforcing size, extraction depth, and timeout limits to guard against archive bombs.

## 4. Scanning Git Working Trees and Pull Requests

Scanning the working tree catches secrets before commit. Scanning pull requests blocks new secrets before merging into main branches.

Control points:

1. Developers run scanners in pre-commit or pre-push hooks for early feedback.
2. CI scans pull request diffs, covering added, modified, and renamed files.
3. Branch protection requires secret scans to pass before merge.
4. Scanners inspect both tracked files and files included in build contexts.
5. Reports contain only path, line, rule ID, fingerprint, and masked portions of values.
6. Bypasses require an owner, justification, expiration, and audit.

Pre-commit hooks are an assistive layer, not a trust boundary: hooks can be bypassed, developer machines may lack the scanner, or commits may come from other automation. Server-side CI must be the mandatory control.

Do not scan only diff lines when a secret could be assembled across parts or introduced via a generated build step. Choose scanning modes appropriately: diff scans for fast feedback, full repository scans on schedule and whenever scanner configuration changes.

## 5. Scanning Full Git History

Deleting a secret from a current file does not remove old commits. Git stores snapshots across commits; secrets can remain in:

- Older commits and unmerged branches.
- Tags/releases and abandoned branches.
- Merge commits, reflogs, or un-garbage-collected objects.
- Forks, mirrors, developer clones, and CI workspaces.
- Pull request diffs, review comments, or saved patches.
- Git LFS objects or submodule repositories.

Full-history scans uncover secrets predating CI scanner adoption. Scan all accessible refs, not just the default branch. For Git LFS and submodules, scan contents in the respective repositories within granted permissions.

If a secret is detected in history:

1. Treat the secret as exposed; prioritize revoking or rotating immediately.
2. Identify the commit, branch, tag, push timestamp, and who could have cloned it.
3. Check provider audit logs to assess usage.
4. Only after the credential is invalidated, consider rewriting history to limit further spread.
5. Coordinate across developers, CI, mirrors, forks, and downstream consumers to sync clean history.
6. Re-scan all relevant refs and artifacts.

History rewriting does not revoke credentials and cannot erase already-cloned or cached copies. Rotation/revocation is what neutralizes an exposed secret. Never require rewriting history first before handling the credential, as that delays containment.

## 6. Secret Detection: Patterns, Entropy, and Context

Scanners typically combine multiple techniques:

| Technique | How It Works | Weaknesses |
|---|---|---|
| Pattern/regex | Matches provider prefixes, structures, or field names | Can miss custom secrets or flag placeholders |
| Entropy | Finds high-randomness strings | Hashes, IDs, checksums, and other random data cause false positives |
| Context | Inspects variable names, keys, file paths, and positions like `api_key`, `Authorization` | Secrets may use generic variable names or encoding |
| Provider-specific detector | Recognizes a specific service's token/key format | Does not cover custom credentials and new formats |
| Validation/check | Queries provider to check if credential is still valid | Can generate audit events, hit rate limits, cause lockouts, or trigger side effects |
| Custom rule | Patterns tailored to internal secrets | Requires maintenance and false-positive tuning |

No single technique detects every secret. For example, private keys have clear markers; API tokens may carry prefixes; passwords can be short strings inside URLs; internal credentials may follow no public format.

### Controlled Secret Verification

Some scanners support verifying credentials against providers. Enable this only under an approved process where the scanner uses a secure channel. Consider:

- Whether credentials are sent to a third party and how data is stored.
- Whether checking the credential emits audit events or triggers alerts.
- Whether the provider enforces rate limits, account lockouts, or side effects.
- Whether read-only endpoints or metadata introspection can be used.
- Whether results log or store raw tokens in reports.

If safe verification is not possible, mark status as unverified and triage based on exposure/risk. Never arbitrarily probe production APIs with suspected credentials.

## 7. Scanning Container Images: Final Filesystem Is Not Enough

Container images consist of immutable layers. Example:

~~~dockerfile
FROM eclipse-temurin:21-jre
COPY application.jar /app/application.jar
RUN echo "temporary credential" > /tmp/build-token
RUN rm -f /tmp/build-token
ENTRYPOINT ["java", "-jar", "/app/application.jar"]
~~~

Deleting a file in a later layer does not necessarily remove the file's bytes from the earlier layer. When the image is distributed, earlier layers still carry the old data. Consequently, scanning only the final merged filesystem can miss the deleted file, whereas anyone holding the image can still extract its contents from the layer.

Image scanning should examine:

- The unpacked filesystem.
- Individual layers and whiteout/deletion metadata.
- Image configuration, history, labels, and environment metadata.
- Entrypoint/CMD and build arguments persisted or rendered into config.
- Files copied into images during build stages and deleted later.
- Multi-stage builds and intermediate images if persisted in caches/registries.
- Old image tags, old digests, and currently deployed images.

Scanning the final image is necessary, yet it does not replace scanning build contexts, layers, and build caches. If a secret ever resided in a published layer, handle the credential and release a clean new image; deleting a tag alone does not guarantee all copies are gone.

## 8. How Secrets Leak into Docker Builds

Common patterns:

~~~dockerfile
# Insecure: secret is stored in image layer/config.
ARG API_TOKEN
ENV API_TOKEN=$API_TOKEN

# Insecure: secret is copied into the image.
COPY .env /app/.env

# Insecure: secret can persist in layer or build logs.
RUN curl -H "Authorization: Bearer $API_TOKEN" https://service.example/
~~~

`ARG` and `ENV` are not secret stores. Build arguments can appear in metadata, build history, or logs depending on builder and usage; `ENV` is commonly saved in image configuration. Never pass secrets via command lines or bake them into layers.

Measures:

- Keep secrets outside the build context; verify `.dockerignore`, though never treat it as the sole control.
- Use BuildKit secret mounts or equivalent builder secret mount mechanisms.
- Never echo secrets, enable shell tracing, or print environments during build steps.
- Never use secrets to generate credentialed config files inside the final image if runtime can inject them.
- Use multi-stage builds to exclude tools and temporary files, while still scanning intermediate layers/caches.
- Purge build caches containing secrets after rotating credentials and per builder procedures.
- Use workload identities/short-lived credentials instead of long-lived keys where possible.

BuildKit secret mount example:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.20 AS build
RUN --mount=type=secret,id=repo_token \
    TOKEN="$(cat /run/secrets/repo_token)" && \
    fetch-private-dependency --token "$TOKEN"
~~~

Secret mounts avoid baking secrets into normal layers, yet commands can still leak tokens via process arguments, output, crash dumps, or tool-generated files. Invoked tools must support secure credential ingestion; never print tokens to logs.

## 9. Scanning Packages and Build Artifacts

Artifacts can bundle source, config, metadata, or documentation. Areas of concern:

- Java: JAR, WAR, EAR, executable archives, and nested JARs.
- JavaScript: npm tarballs, browser bundles, source maps, and static assets.
- Python: wheels, sdists, virtual environments, and bytecode packages.
- .NET: assemblies, publish directories, NuGet packages, and config transforms.
- Native: executables, shared libraries, debug symbols, and installers.
- Archives: ZIP, TAR, GZIP, 7z, and nested archives.
- Deployment: Helm charts, Kubernetes manifests, Terraform plans/states, and generated YAML.
- Releases: CLI bundles, desktop/mobile packages, backups, and exports.

Post-build artifact scanning catches secrets introduced by templates, resource filtering, code generation, or packaging. Scan the exact final artifact uploaded/published, not only pre-build source.

### Safely Inspecting Nested Archives

Artifacts may contain nested archives. Scanners must:

- Cap total file count, nesting depth, and total extracted size.
- Block path traversal and symlinks pointing outside the workspace.
- Never execute files or scripts inside artifacts to find secrets.
- Identify file types by content where appropriate.
- Avoid unbounded extraction or following arbitrary symlinks.
- Record files skipped due to limits or unsupported formats.

A `passed` scan result means only that scanned areas had no findings under current rules. If part of an artifact was skipped due to size or unsupported format, status must reflect `partial`/`incomplete`, never reporting an absolute pass.

## 10. Frontend Bundles, Source Maps, and Public Configurations

Anything bundled into a browser bundle can be downloaded and read by users. Never put private API keys, OAuth client secrets, signing keys, database passwords, or service tokens into frontend JavaScript.

Easy-to-miss locations:

- `.env.production` files injected into bundles by build tools.
- Source maps containing original source and comments with credentials.
- Static JSON configs copied verbatim into build output.
- Public runtime configs containing internal fields rendered by templates.
- Debug endpoints or publicly exposed release source maps.

Some keys designed to be public (such as domain/API-restricted publishable keys) are not equivalent to secrets. Confirm provider semantics and actual permissions. Never label every API key as safe to publish just because it is called a client key.

Scan final output directories, source maps, manifests, and minified assets. Also verify domain allowlists, quotas, and restrictions on public keys. If a credential can perform privileged operations or read sensitive data, it must never reside in a browser bundle.

## 11. Scanning Terraform, Helm, and Deployment Artifacts

Deployment artifacts can contain secrets even when application source does not:

- Terraform state/plan files store resource argument values, sometimes including passwords or tokens.
- Helm values and rendered manifests can contain `Secret` data or inline credentials.
- Kubernetes manifests can contain base64-encoded `Secret`s; Base64 is not encryption.
- Cloud-init/user-data and startup scripts may contain credentials.
- CI-generated configs may write secrets to files and publish them with artifacts.

Scanners should decode supported encodings within safe bounds to uncover secrets obscured via Base64 or escaping. Never treat encoding as protection.

For Kubernetes Secrets, inspect the source of truth, rendered manifests, and published artifacts. Avoid storing raw secrets in charts or Git. Use external secret controllers, workload identities, or appropriate secret store integrations. Terraform state requires an encrypted, access-controlled backend with appropriate retention; secrets must still be rotated if state is exposed.

## 12. Organizing the Secret Scanning Pipeline

A multi-layered pipeline catches issues early and covers final outputs:

~~~mermaid
flowchart TD
    A[Developer workspace] --> B[Pre-commit scan]
    B --> C[Pull request diff scan]
    C --> D[Full repository/history scan]
    D --> E[Build with secret-safe mounts]
    E --> F[Scan build output and packages]
    F --> G[Build container image]
    G --> H[Scan image config and layers]
    H --> I[Publish to artifact registry]
    I --> J[Registry rescan and deployment gate]
    J --> K[Periodic inventory and incident response]
    C --> X[Finding triage]
    F --> X
    H --> X
    J --> X
    X --> R[Revoke, rotate, rebuild and verify]
~~~

Each layer plays a distinct role:

| Scan Point | Objective | Suggested Gate Condition |
|---|---|---|
| Developer/pre-commit | Fast feedback before commit | Warn and guide remediation |
| Pull request | Block new secrets prior to merge | Block high-confidence findings unless an approved exception applies |
| Scheduled full-history | Find legacy secrets and overlooked refs | Create findings by severity/owner |
| Build output | Find secrets introduced by build/codegen/packaging | Do not publish artifacts with critical secrets |
| Container image | Scan layers/config/history | Do not deploy images with high-risk credentials |
| Registry | Re-scan published images/artifacts | Quarantine digests with new findings |
| Periodic inventory | Track long-lived artifacts and new scanner rules | Re-open findings if new secrets are detected |

Never reuse an old scan result across different digests. Identify each scan by immutable digest, scanner version, ruleset version, scan timestamp, and coverage status.

## 13. Example Tools and Usage

Common tools address different portions:

| Tool/Group | Common Usage |
|---|---|
| Gitleaks | Scan secrets in Git repositories and commit history |
| TruffleHog | Detect secrets in repositories and other data sources; supports configurable detectors/verification |
| detect-secrets | Baseline and detect secrets in files/repositories |
| GitHub/GitLab secret scanning | Platform-native scanning on repositories, pull requests, or pushes |
| Trivy | Scan images/filesystems; includes secret scanning alongside other scan types |
| Cloud/provider scanners | Detect provider credentials and assist revocation workflows |

Illustrative commands; pin versions and verify syntax for the deployed tool:

~~~bash
# Scan a Git repository; require the scanner not to print raw secret values.
gitleaks detect --source . --redact

# Scan an image with a secret scanner; use immutable digests in pipelines.
trivy image --scanners secret registry.example.com/team/api@sha256:...
~~~

Commands, flags, and defaults can vary across versions. Run scanners in CI with redacted output, and never pass registry/provider tokens in command lines or reports. A Git scanner does not replace a layer-aware image scanner; an image scanner does not replace a full Git history scan.

## 14. Managing Findings and False Positives

Scanners may detect:

- Active real credentials.
- Expired or revoked credentials persisting in history.
- Test tokens used only in isolated environments.
- Placeholders/documentation samples.
- Misidentified random IDs, hashes, or checksums.

Each finding should capture metadata:

| Field | Purpose |
|---|---|
| Finding ID | Secret-free identifier |
| Detector/rule ID | Identifies which rule triggered |
| Repository/artifact digest | Identifies source |
| File path/layer/package | Identifies location |
| Line/range or layer index | Aids remediation |
| Secret type/provider | Classifies credential |
| Fingerprint | Deduplicates findings without storing raw secrets |
| Confidence/status | Confirmed, likely, unverified, false positive |
| Exposure | Local, committed, pushed, published, deployed |
| Owner/severity/deadline | Coordinates remediation |
| First seen/last seen | Tracks persistence duration |

### Controlled Allowlists

Do not disable rules or ignore entire files merely because of false positives. Exceptions should:

- Bind to a specific fingerprint and rule ID.
- Restrict to the necessary path/repository/artifact.
- Carry an owner, justification, and expiration date.
- Be reviewed when secret types or detectors change.
- Never include raw secrets in exception configurations.
- Audit creator, approver, and renewals.

Never apply broad allowlists such as `**/*.yml` or `test/**` if real credentials could still appear there. Test fixtures should use dummy values that cannot authenticate against any provider.

## 15. Assessing Severity

Not all findings carry equal risk. Evaluate by:

- **Credential type:** production signing/encryption keys, cloud admin keys, or production tokens generally carry high impact.
- **Privilege:** read-only, write, admin, publish, impersonation, or key management.
- **Environment:** production, staging, development, or local.
- **Exposure:** local only, unpushed commit, pushed, public repository, published artifact, or deployed image.
- **Validity:** active, expired, revoked, or unverified.
- **Scope:** single resource, single tenant, or entire organization.
- **Age:** duration of exposure and likelihood of copying.
- **Evidence of use:** whether provider audit logs show anomalous credential activity.

A production private signing key pushed to a public repository requires top priority even without evidence of misuse. A test placeholder in a fixture may be a false positive if proven not to be a credential and unusable.

Never downgrade severity simply because a secret was removed from current source. As long as the credential remains active or older artifacts remain distributed, risk persists.

## 16. Responding to Detected Secrets

Follow a prioritized response order:

1. **Confirm finding safely:** inspect detector, fingerprint, location, and masked context; never copy secrets into tickets/chats.
2. **Identify owner/provider:** locate the service owner and credential issuer.
3. **Contain credential:** revoke, disable, or rotate per provider capability; for signing keys, prepare key rollover and address related tokens/certificates.
4. **Assess exposure:** local/committed/pushed/public/artifact/deployed; identify branches, image digests, releases, and who could have downloaded them.
5. **Audit activity:** inspect provider audit logs, API usage, source IPs, scopes, and usage timestamps.
6. **Replace safely:** migrate to secret managers, workload identities, or short-lived credentials; update consumers.
7. **Eliminate distribution sources:** fix source/config, rebuild artifacts/images, and pull releases containing secrets.
8. **Handle copies:** registries, caches, mirrors, forks, package CDNs, CI workspaces, and backups per retention policies.
9. **Re-scan:** source, Git history, artifacts, new image digests, and registries.
10. **Close finding:** close only once the credential is invalidated/replaced, risky artifacts are handled, and evidence is recorded.

Never treat deleting a file, rotating a scanner baseline, or adding an ignore rule as complete remediation. If a secret was ever public, assume attackers may have copied it.

## 17. Handling Secrets in Git History and Copies

After the credential has been revoked/rotated, consider rewriting history to reduce continued exposure in future clones:

- Align on rewrite timing and notify contributors/CI.
- Rewrite affected branches/tags using appropriate tooling.
- Force-push under an approved procedure while handling branch protections.
- Require developers to re-clone/fetch clean history; avoid merging old commits back in.
- Clean mirrors, forks, and automation caches within organizational control.
- Check pull requests, issues, comments, CI logs, and published packages.
- Run a full-history scan after rewriting.

You cannot guarantee deletion of every external clone, fork, or archive. Therefore, treat the credential as compromised and make rotation mandatory based on risk. History rewriting primarily reduces re-exposure and prevents copying the secret again.

## 18. Cleaning Container Images and Registries

If a secret appears in an image:

1. Revoke/rotate the credential first.
2. Identify the digest, tag, layer, and pipeline that produced the image.
3. Fix the Dockerfile/build script/build context so secrets never enter layers/configs.
4. Build a fresh image from clean base and dependencies without reusing potentially tainted caches.
5. Scan the new image, including layers and metadata.
6. Publish the new image and sign/attest the digest per release process.
7. Update deployments to reference the new digest.
8. Delete/retire old tags and unneeded images per registry policy.
9. Check node caches, mirrors, and registry replication.

Deleting a tag does not necessarily delete manifests/layers referenced by other digests or caches. Registry garbage collection and retention follow platform mechanics. If the old image was already pulled, those copies cannot be recalled; the credential must be invalidated.

## 19. Protecting Scanners and Scan Results

Scanners themselves can leak secrets if misconfigured:

- Never print raw matches to CI consoles or pull request comments.
- Use redaction mode; store only fingerprints, secret types, paths, and line numbers.
- Restrict access to reports/SARIF files and finding artifacts.
- Never send entire repositories/artifacts to external services without evaluating data handling.
- Give scanner credentials minimal read-only permissions and short lifetimes.
- Do not grant scanner credentials publish, merge, or revoke permissions if unnecessary.
- Never allow untrusted pull requests to read pipeline secrets.
- Avoid placing secrets in command-line arguments, environment dumps, or debug traces.
- Pin scanner versions and govern rule updates.
- Record scan coverage, scanner version, ruleset, and exit status.

For pull requests from forks, pipelines should not expose production secrets just to run scanners. Use credential-free scan modes, sandboxes, or appropriately scoped repository read-only tokens.

## 20. Managing Scan Coverage and Status

Do not store only pass/fail. Indicate what the scanner actually inspected:

| Status | Meaning |
|---|---|
| passed | Entire required scope scanned, zero blocking findings |
| findings | One or more secret findings requiring triage |
| partial | Some files/layers/archives skipped or hit limits |
| failed | Scanner errored, timed out, or could not read source |
| not_scanned | No valid scan executed yet |
| suppressed | Specific finding covered by controlled exception; requires expiry/review |

Metadata to persist:

- Source commit/ref or artifact/image digest.
- Scanner name/version and ruleset version.
- Start/end timestamps and pipeline run ID.
- Scope: branch/history/layer/package/path.
- Skipped files/layers, reasons, and applied limits.
- Finding counts by severity/confidence/type.
- Exception/allowlist outcomes.

Never mark a release as clean if the scanner failed to run, scanned only the final filesystem while skipping layers, or failed to unpack archives. Release gates can mandate minimum coverage thresholds per artifact type.

## 21. Preventing Secrets from Reappearing

Prevention is more effective than repeatedly removing secrets after detection:

- Use secret managers or platform secret stores instead of hardcoding.
- Prefer workload identities, federated identities, and short-lived credentials.
- Use build secret mounts; never pass secrets via Docker `ARG`/`ENV` or image layers.
- Keep secrets out of repositories and build contexts; `.gitignore`/`.dockerignore` are aids, not secret stores.
- Create dedicated, low-privilege, auto-expiring test credentials; never reuse production secrets.
- Use explicit placeholder templates like `REPLACE_WITH_TEST_VALUE`, never real revoked credentials.
- Enable secret scanning on pull requests and registries.
- Maintain custom detectors for internal formats.
- Train developers on how to respond if they accidentally commit a secret.
- Maintain drilled revoke/rotate playbooks.

Never create long-lived pipeline credentials when OIDC/workload federation is available. If a token is unavoidable, constrain repository, environment, actions, and lifetime; never grant admin permissions just to run builds.

## 22. Metrics and Alerts for Secret Scanning Programs

Track:

- New findings by source, image, artifact, and environment.
- Confirmed active, expired, revoked, or unverified secrets.
- Time from first seen to revoke/rotate.
- Remediation time by severity.
- Deployed artifact/image digests carrying active findings.
- Percentage of repositories/branches/tags/registries scanned.
- Rate of `partial`/`failed` scans and skipped files/layers.
- Active, expiring-soon, and overdue-review exceptions.
- Secrets reappearing post-remediation.
- Credentials showing anomalous provider audit events after detection.

Alert immediately when production signing keys, cloud admin credentials, or data-access credentials are detected in public sources/artifacts. Alert separately when scanners fail to run or coverage drops; a silent pipeline caused by a scanner outage is not a safe state.

Never use raw secrets or reversible fingerprints as metric labels. Use detector type, severity, repository/service, environment, and status with controlled cardinality.

## 23. Testing the Secret Scanning Program

Tests must cover detection capability, non-leakage of secrets, and remediation workflows:

| Test Group | Scenario | Expected Outcome |
|---|---|---|
| Source | Dummy test credential in code/config file | Scanner flags exact rule/path |
| Git history | Secret deleted in an older commit | Full-history scan still detects it |
| Pull request | New secret in diff | CI gate blocks merge per policy |
| Branch/tag | Secret present only on non-default branch/tag | Full-ref scan detects it |
| Archive | Secret inside nested ZIP/JAR archive | Scanner detects within safe limits |
| Image layer | Secret created in one layer and deleted in a later layer | Layer-aware scan detects it |
| Image config | Secret inside ENV/label/history | Image metadata scan detects it |
| Build output | Secret emitted by template/codegen | Artifact scan detects prior to publish |
| Frontend | Secret in bundle/source map | Release scan detects it |
| IaC | Base64 Secret/Terraform state holding credential | Scanner decodes/parses and detects |
| False positive | Placeholder or random hash | Can be triaged/allowlisted by fingerprint |
| Redaction | CI reports and console output | No raw secrets present |
| Scanner failure | Timeout, oversized file, unsupported format | Status is `partial`/`failed`, never reports pass |
| Exception expiry | Expired allowlist | Finding re-opens or gate warns |
| Rotation | Exposed credential revoked/replaced | Old credential no longer works |
| Re-scan | Source/image/artifact post-remediation | Zero active findings within scanned scope |
| Registry | Older image digest still stored/deployed | Finding tied to exact digest and deployment |

Use organization-generated canary/test secrets that cannot access real resources and can be revoked. Never use production secrets to test scanners. Integration tests must confirm reports are redacted before logging or uploading.

## 24. Checklist for Scanning Secrets in Source, Images, and Artifacts

- [ ] Secret types and custom detectors suited to the system are defined.
- [ ] Working trees, pull requests, and all managed Git history/refs are scanned.
- [ ] Branches, tags, forks/mirrors, submodules, and Git LFS are included where permitted.
- [ ] Build contexts, generated configs, test fixtures, and pipeline outputs are scanned.
- [ ] Image filesystems, configs, history, and individual layers are scanned—not just the final filesystem.
- [ ] Nested packages/archives, frontend bundles, source maps, and deployment artifacts are scanned.
- [ ] Safe limits exist for extraction, file size, nesting depth, and symlinks.
- [ ] Findings record fingerprint, path/layer, artifact digest, owner, and exposure.
- [ ] Raw secrets are never printed to CI logs, PR comments, tickets, or scanner reports.
- [ ] False-positive triage and narrow allowlists exist with owner/expiry/audit.
- [ ] Revocation/rotation takes priority before rewriting Git history or deleting artifacts.
- [ ] Clean images/artifacts are rebuilt and deployments updated to new digests.
- [ ] Forks, mirrors, caches, registries, CDNs, and published copies are addressed.
- [ ] Post-remediation re-scans run and confirm old credentials no longer work.
- [ ] Scanner coverage, versions, rulesets, and `partial`/`failed` statuses are tracked.
- [ ] Secret managers/workload identities and short-lived credentials prevent recurrence.
- [ ] Alerts fire on critical production secrets and failing scanner pipelines.

## Conclusion

Secret scanning must span the entire software supply chain: source and Git history, build contexts, container images/layers, packages, release artifacts, and registries. Patterns, entropy, context, and provider-specific detectors complement one another; results must be triaged without exposing raw credentials. When a secret is detected, revoke or rotate it first, assess exposure, migrate to secret managers/workload identities, rebuild clean artifacts, and re-scan all relevant digests. Periodic scanning combined with CI/CD gates, explicit coverage tracking, time-bounded exceptions, and remediation audits minimizes the chance of secrets reaching production or lingering in legacy releases.
