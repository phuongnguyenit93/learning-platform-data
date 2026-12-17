# Removing Secrets from Code, Logs, and Output Packages

Secrets enter pipelines through many paths: committed configuration files, environment variables, command lines, debug output, test reports, caches, artifacts, container layers, or build metadata. Deleting a line from source is insufficient if a credential was already recorded in Git history, CI logs, image layers, or uploaded packages. Whenever a secret has appeared somewhere unauthorized parties could read it, it must be treated as compromised and evaluated for revocation/rotation—even after removing the visible copy.

This hands-on lab walks through removing secrets from source code and build outputs, shifting credential issuance to secret managers or workload identities, inspecting leakage paths, and verifying that logs/artifacts no longer retain sensitive values. The exercise uses canary secrets inside a sandbox rather than production credentials. Learners will inventory, remove, scan, rotate, test, and archive evidence for every step.

The goal is for source to hold only reference names or non-sensitive configs; for jobs to receive credentials just-in-time with narrow scopes; for logs, caches, test outputs, and artifacts to contain zero secrets; and for every access to be audited. Log masking is a supplementary mitigation layer, never a substitute for keeping secrets out of output.

## 1. Expected Outcomes

After completing this lab, learners can:

- Identify secrets across source, Git history, workflows, logs, and outputs.
- Classify credentials by owner, scope, lifetime, and sensitivity.
- Migrate secrets to secret managers or workload identities.
- Inject credentials only into the exact job/step requiring them.
- Avoid placing secrets in command lines, debug output, test reports, or build metadata.
- Prevent secrets from leaking into caches, artifacts, and container image layers.
- Scan source, history, logs, and packages prior to release.
- Rotate/revoke exposed credentials.
- Verify redaction and secret scanning using canaries.
- Collect audit evidence without recording secret values.

The lab passes only when secrets no longer appear across inspected surfaces, legacy credentials have been handled according to exposure severity, and the pipeline still accomplishes its tasks using the new authorization mechanism.

## 2. Setting Up the Sandbox and Canary Secrets

Create an isolated test environment:

- A sandbox repository with a test branch.
- A sandbox secret manager or vault.
- A canary secret with a synthetic value and zero production access.
- A CI workflow running on test runners.
- Test artifact store and cache namespace.
- A sandbox container registry if building images.
- An audited log sink.
- A unique test ID to correlate results.

The canary must resemble a credential format enough to exercise scanners and redaction, yet must be incapable of authenticating to any real system. Never use production passwords, API keys, signing keys, or cloud tokens as fixtures. Store the canary value in the test secret manager—never in source or terminal commands.

## 3. Inventorying Surfaces That May Contain Secrets

Before remediating, list locations where secrets can appear:

| Surface | Examples |
|---|---|
| Source working tree | Config files, scripts, test fixtures, sample env files |
| Git history | Old commits, tags, branches, and merge commits |
| Workflow | YAML, action inputs, environments, and commands |
| Runtime process | Environment variables, command arguments, process listings |
| Logs | stdout/stderr, debug traces, shell tracing, exceptions |
| Test output | JUnit/XML, coverage, snapshots, screenshots |
| Cache | Home directories, package configs, workspaces, compiler caches |
| Artifact | ZIPs, binaries, reports, SBOMs, deployment bundles |
| Container image | Build arguments, ENV, copied files, and intermediate layers |
| Build metadata | Provenance parameters, labels, annotations, and build logs |
| External systems | Tickets, chat, dashboards, pastes, monitoring events |

Record source, owner, access scope, retention, and inspection method. Do not search only for familiar filenames like `.env`; secrets can hide inside JSON, YAML, XML, shell scripts, notebooks, or test fixtures.

## 4. Classifying Secrets and Identifying Owners

For each credential, record:

- Secret ID or resource reference (never record the value).
- Responsible owner/team.
- Target system and permissions.
- Permitted environments.
- Permitted consumer jobs.
- Lifetime, rotation interval, and expiry.
- Revocation and recovery procedures.
- Audit source.
- Approved storage location.

Distinguish credentials for reading source, reading packages, publishing, signing, deploying, and runtime applications. Never share one broad token across multiple purposes. If a secret lacks an owner or its consumers are unknown, investigate before deleting or rotating to avoid unexpected service outages.

## 5. Replacing Hard-Coded Secrets with References

Source code should contain only configuration names or secret manager references. Never commit credential values.

Unsafe example:

~~~python
API_TOKEN = "REPLACE_WITH_REAL_SECRET"
client = ApiClient(token=API_TOKEN)
~~~

Runtime-injected environment variable approach:

~~~python
import os

api_token = os.environ["SERVICE_API_TOKEN"]
client = ApiClient(token=api_token)
~~~

In practice, `SERVICE_API_TOKEN` must be supplied from the secret manager strictly to the authorized job and only for the required duration. Never provide a dummy default like an empty string and continue running when credentials are missing; fail explicitly to prevent undefined behavior.

Never write secrets into committed configuration files. If an application requires a config file, create a temporary file inside a protected workspace, restrict permissions, exclude it from artifact uploads, and delete it after use.

## 6. Issuing Secrets Just-in-Time from a Secret Manager

Prefer retrieving credentials when the job executes rather than storing long-lived credentials in repositories or runners.

Design:

- Use workload identity/OIDC if the secret manager supports federation.
- Bind issuer, audience, repository, workflow, ref, and environment.
- Allow only the exact principal to read the specific secret resource.
- Enforce short TTLs and automatic expiration after the job.
- Never issue secrets to jobs executing code from forks or untrusted branches.
- Inject at the specific step needing the secret rather than across the entire workflow.
- Separate secrets by environment and function.
- Audit every read, denial, rotation, and revocation.

If static tokens are unavoidable, store them in the CI platform's secret manager, limit scope, set expiration, and enforce rotation. Never store tokens in ordinary repository variables when the platform distinguishes public variables from secrets.

## 7. Limiting Injection Scope Inside Workflows

A credential should exist only in the context of the step that needs it. Never expose secrets to an entire job if checkout, test, scan, or upload steps do not require access.

Conceptual structure example:

~~~yaml
jobs:
  deploy-test:
    permissions:
      id-token: write
    steps:
      - name: Verify release metadata
        run: ./ci/verify-release.sh

      - name: Deploy with scoped credential
        env:
          DEPLOY_TOKEN: SECRET_MANAGER_REFERENCE_FOR_SANDBOX
        run: ./ci/deploy-test.sh
~~~

`SECRET_MANAGER_REFERENCE_FOR_SANDBOX` is solely a placeholder illustrating the injection mechanism—not a secret value. The platform must resolve the reference via an approved secret manager or broker. Never pass secrets into metadata verification steps that do not need them.

In real workflows, use the platform's official secret reference syntax and verify effective permissions. Never print environment variables to logs to verify a secret was injected.

## 8. Avoiding Secrets in Command Lines and Process Metadata

Certain operating systems and tools expose command-line arguments in process listings, audits, or diagnostic outputs. Never pass secrets directly as CLI arguments when safer alternatives exist.

Avoid:

~~~sh
deploy-tool --token SECRET_VALUE --target sandbox
~~~

Prefer:

- Narrowly scoped injected environment variables.
- File descriptors or temporary secret files with restricted permissions if supported by the tool.
- Stdin via non-logged channels if safely supported by the tool.
- Workload identity allowing the tool to fetch short-lived tokens directly.
- Secret brokers supplying credentials directly to the client.

Verify whether tools dump command lines, environment variables, or configs on error. Environment variables can still be read by processes under the same user or captured in crash dumps; scope restriction and runner isolation remain mandatory.

## 9. Preventing Secrets from Appearing in Logs

Masking cannot guarantee every representation of a secret is hidden. Secrets can be encoded, split across chunks, written to stderr, embedded in exceptions, or copied under different variable names.

Practices:

- Never use `echo`, `print`, or `cat` to display secrets.
- Never dump the entire environment.
- Disable shell tracing while credentials are in scope.
- Never enable SDK/client debug modes without evaluating output.
- Never log HTTP `Authorization` headers, cookies, or sensitive request bodies.
- Redact at the source prior to emitting logs.
- Restrict read access to raw logs.
- Check stdout, stderr, and diagnostic logs alike.
- Test masking and detectors using canaries.
- Never include secrets in exception messages or test assertions.

Masking is a fallback mitigation. If a secret value was written to a log, treat it as exposed, determine who could read it, its retention, and downstream copies, then rotate/revoke per policy.

## 10. Handling Shell Tracing and Debug Modes

Shell tracing prints commands after environment variable expansion. Framework debug flags can similarly log requests, headers, or configs.

Before steps using credentials:

- Disable tracing or verbose mode.
- Confirm wrapper scripts do not re-enable tracing.
- Disable debug flags in production-like workflows.
- Never dump environment variables on failure.
- Configure traps/error handlers not to print commands containing secrets.
- Inspect logs emitted by third-party actions and plugins.
- Confirm diagnostic bundles exclude credentials.

For example, disable shell tracing before calling a sensitive tool:

~~~sh
set +x
./ci/deploy-test.sh
~~~

This controls only shell tracing; it does not prevent an application from logging secrets itself. Inspect actual tool and wrapper logs.

## 11. Keeping Secrets Out of Test Reports and Fixtures

Tests can inadvertently write environment variables, request headers, configs, or responses containing credentials into reports.

Controls:

- Never use real secrets in unit/integration test fixtures.
- Use mocks or zero-privilege canaries.
- Never capture environment dumps into JUnit/XML reports.
- Redact requests/responses before saving snapshots.
- Never place tokens in assertion failure messages.
- Never capture screenshots displaying credentials.
- Never enable HTTP wire logging with sensitive data.
- Scan reports and coverage outputs prior to upload.
- Restrict retention and access permissions for test artifacts.

If a test must verify secret injection, check only presence or send a request to a sandbox endpoint. Never print secret values to compare them.

## 12. Preventing Secrets from Entering Artifacts and Release Packages

Artifacts outlive jobs and are shared more broadly than source repositories.

Before uploading:

- Use an explicit allowlist of files/paths to package.
- Never archive the entire workspace unnecessarily.
- Exclude `.env` files, credential configs, private keys, token caches, and temporary files.
- Scan archives after creation.
- Inspect metadata, manifests, debug symbols, and embedded configs.
- Never include raw logs in release packages.
- Never upload temporary secret files.
- Compute digests and record scan results.
- Publish only after secret scans pass policy.

Do not scan filenames alone. Credentials can live inside source maps, binary strings, generated configs, test fixtures, or renamed files. Scan contents and review file lists prior to promotion.

## 13. Preventing Secrets from Entering Caches

Caches can retain credential files or configs generated during job execution. Subsequent jobs could restore the cache and read that data.

Practices:

- Never cache home directories or entire workspaces.
- Exclude secret files, credential helpers, and token-bearing package configs.
- Never cache directories holding cloud configs or kubeconfigs.
- Isolate caches by trust domain.
- Never let untrusted jobs restore caches from credentialed jobs.
- Inspect symlinks and file permissions.
- Test cache fixtures with canaries.
- When secrets are found in cache, quarantine entries and audit consumers that restored them.

Wiping a workspace does not clear caches. Inspect remote caches, runner-local caches, Docker layer caches, and package manager caches.

## 14. Protecting Secrets During Container Builds

Container images can retain secrets in earlier layers even when a later Dockerfile instruction deletes the file. Build arguments and `ENV` instructions also appear in image config, history, or build metadata.

Avoid:

~~~dockerfile
ARG PRIVATE_TOKEN
ENV PRIVATE_TOKEN=PRIVATE_TOKEN
COPY .env /app/.env
RUN install-private-dependency
~~~

Use the build engine's secret mount feature or fetch dependencies in a separate preliminary step with narrowly scoped credentials. Ensure secrets are never persisted to layers, image configs, build logs, or caches. Multi-stage builds reduce final image contents but do not automatically guarantee secrets are absent from intermediate layers/caches.

Inspect:

- Image history and config.
- Intermediate build stages.
- Exported build caches.
- Build logs.
- Final filesystem.
- Registry metadata.
- SBOM and provenance parameters.

If a secret was ever baked into an image layer, deleting the tag is insufficient; layers may persist in the registry or cache. Handle both the credential and the artifact per incident procedures.

## 15. Scanning Secrets in Working Trees and Git History

Secret scanners must run at multiple stages:

- Pre-commit/pre-push for early feedback.
- Pull requests to block newly introduced secrets.
- Default branches and release branches.
- Scheduled repository scans.
- Git history to uncover legacy credentials.
- Artifacts, test reports, and packages before publishing.

If a secret is found in the working tree, remove the value, replace it with a reference, and verify no copies remain. If a secret was committed, deleting it from the current file does not erase past commits. Treat the credential as compromised and revoke/rotate first; rewriting history only reduces future exposure and requires coordination across repository users.

Do not rely solely on fixed regexes. Use entropy detection, provider-specific patterns, and tailored custom detectors. Review false positives properly and avoid broad suppressions.

## 16. Handling Secrets Committed to Git History

When a secret appears in a commit:

1. Identify secret type, owner, resource, and permissions.
2. Record commit SHA, file/path, branch/tag, and discovery timestamp.
3. Revoke or rotate the credential immediately per incident policy.
4. Check audit logs for unauthorized usage.
5. Replace source values with secret references or non-sensitive configs.
6. Scan full history, tags, and branches for duplicates.
7. If approved, rewrite history per repository procedures.
8. Notify contributors regarding required rebases/fresh clones.
9. Check forks, mirrors, artifacts, and caches for stale copies.
10. Re-run secret scans and preserve evidence.

Never delay rotation while waiting to rewrite history. Never force-push shared repository history without coordination and approval. Rewriting history cannot revoke already fetched clones or forks.

## 17. Configuring Secret Scanning and Policy Gates

Secret scanning must be enforced in layers:

- Local developer tooling.
- Pull request/status checks.
- Server-side push protection if supported by the platform.
- Default-branch scheduled scans.
- CI artifact/package scans.
- Container image scans.
- Git history scans.
- Log and report scanning where appropriate.

Gates must fail when potentially active credentials are detected without a valid exception. Exceptions must carry an owner, scope, rationale, expiry, and evidence. Never allow contributors to suppress findings in their own pull requests without review.

If the scanner is unavailable or returns an incomplete report, enforce fail-closed behavior for releases. Never treat a skipped scan as secret-free.

## 18. Testing Masking with Canaries

Use sandbox canary secrets to verify whether the system prevents data leakage.

Procedure:

1. Create a canary in the sandbox secret manager.
2. Inject it into a properly scoped test step.
3. Run a test application using safe logging.
4. Verify log sinks, job outputs, reports, and artifacts do not contain the canary value.
5. Run negative tests confirming out-of-scope principals cannot read the canary.
6. Verify secret scanners and log detectors detect the fixture when intentionally placed in a test file.
7. Record decisions and event IDs without recording the canary value in reports.
8. Revoke/delete the canary per sandbox retention.

Separate redaction tests from detection tests. Redaction tests prove secrets do not leak into output logs; detection tests prove scanners flag the canary when present in a test fixture. Never use production values.

## 19. Rotation and Revocation After Exposure

If a credential appeared in source, logs, caches, or artifacts readable by unauthorized parties, treat it as compromised.

Procedure:

- Identify the credential ID and target system.
- Assess scope, permissions, and exposure window.
- Immediately revoke revocable tokens/sessions.
- Rotate keys/passwords/API tokens per procedure.
- Update the secret manager and consumers.
- Verify the old credential is rejected.
- Inspect usage audits over the exposure window.
- Search for copies across logs, artifacts, caches, images, and Git history.
- Delete/quarantine copies per retention and incident policies.
- Monitor consumers to verify the legacy credential is no longer used.

For signing keys or supply-chain-affecting credentials, assess all signed artifacts and deployed releases. You may need to revoke trust, re-sign, or re-release per policy.

## 20. Ensuring Secrets Do Not Appear in Build Metadata

Some tools record inputs into build metadata, provenance, labels, annotations, or diagnostic output. Secrets can leak into metadata if passed via CLI arguments or build parameters.

Inspect:

- Build arguments and parameters.
- Provenance invocation metadata.
- OCI image labels/annotations.
- Package metadata.
- SBOM fields.
- Build scan reports.
- CI job summaries.
- Deployment manifests.
- Tool debug outputs.

Never pass secret values as build parameters. Use secret mounts or identity federation so tools fetch credentials outside metadata. Before publishing attestations or SBOMs, scan fields capable of holding sensitive inputs and confirm no tokens/passwords exist.

## 21. Checking Secrets in Action and Plugin Outputs

Actions, plugins, or reusable workflows may write their own logs, create files, or emit telemetry. Evaluate:

- Revisions are pinned and source is reviewed.
- Whether inputs contain secrets.
- Whether the action logs full inputs.
- Whether outputs echo tokens or response headers.
- Whether temporary files get uploaded/cached.
- Whether the action passes secrets to unnecessary subprocesses.
- Which endpoints telemetry targets.
- Whether error handlers dump requests/responses.

Grant secrets only to actions that genuinely require them. If untrusted or if credential handling cannot be verified, replace with managed tooling or execute in a more narrowly scoped job.

## 22. Allow/Deny and Scan Test Matrix

| Case | Desired Outcome |
|---|---|
| Source contains canary secret in PR test fixture | Scanner detects and gate enforces policy |
| Source contains only secret reference | Allowed if policy passes |
| In-scope job reads canary from sandbox vault | Allowed and audited |
| Out-of-scope job reads canary | Denied and audited |
| Logs contain canary value | Redaction/detection test fails |
| Test report contains canary | Artifact blocked or sanitized per policy |
| Cache contains canary | Quarantined and credential rotated |
| Artifact archive contains credential | Publishing blocked |
| Image layer contains secret | Image quarantined; credential rotated |
| Git history contains revoked credential | Finding still recorded and history addressed |
| Secret scanner unavailable | Release gate does not report pass |
| Legacy credential after rotation | Authentication rejected |
| Expired/unresolvable secret reference | Job fails explicitly with zero hard-coded fallback |

Each test must record test ID, source, principal, resource, decision, scanner version, policy version, and evidence reference. Never store canary values in results.

## 23. Example Pre-Packaging Verification Pipeline

Conceptual workflow:

~~~text
Checkout source
    |
    v
Secret scan working tree and diff
    |
    v
Build with scoped secret-manager access only if required
    |
    v
Run tests without printing environment or credentials
    |
    v
Create artifact from an explicit file allowlist
    |
    v
Scan artifact, reports and image layers
    |
    v
Verify no secret finding remains
    |
    v
Publish candidate with digest and provenance
~~~

Secret scanning should run both before and after build because build tools can generate new files. Artifact scanning must cover archives and image layers as appropriate. If the scanner reports incomplete, block promotion per policy.

## 24. Evidence to Retain for This Lab

Evidence records should contain:

- Test ID and repository/commit.
- Workflow revision, run ID, and job name.
- Secret ID/reference (never the value).
- Principal and permission scope.
- Secret manager policy version.
- Scan tool/version, rule set, and result.
- Scanned surfaces: working tree, history, logs, cache, artifacts, images.
- Expected vs. actual decision.
- Audit event ID and correlation ID.
- Credential rotation/revocation record.
- Artifact digest and quarantine/publish result.
- Cleanup status and timestamp.
- Reviewer and control owner.

Keep raw evidence in controlled storage. If redacted reports are generated, link them to raw records by digest. Never paste secret values into tickets, chats, or reports.

## 25. Post-Lab Cleanup and Verification

After testing:

- Revoke canaries and test tokens.
- Delete temporary files containing secrets if any exist.
- Delete test cache fixtures and artifacts per retention.
- Delete test images or quarantine them per procedure.
- Clean temporary workspaces and runners.
- Verify logs and reports contain no canaries.
- Confirm legacy credentials are rejected if rotated.
- Verify no lingering environment variables or processes hold secrets.
- Retain required audit evidence.
- Record cleanup owner and outcome.

Never delete evidence needed for incidents or audits. If testing reveals secrets in output, preserve metadata and protected evidence before cleanup.

## 26. Common Mistakes

- **Deleting secrets only from current files:** Git history and forks may still hold old values.
- **Relying solely on log masking:** secrets can still leak into artifacts, caches, or process metadata.
- **Injecting secrets at workflow scope:** steps that do not need them can read them.
- **Using CLI arguments:** credentials appear in process listings or audits.
- **Enabling shell tracing:** command expansion logs secrets.
- **Archiving the entire workspace:** temporary files and credential configs slip into packages.
- **Using Docker ARG/ENV:** secrets persist in image layers or metadata.
- **Scanning only source:** misses Git history, logs, reports, caches, and images.
- **Failing to rotate committed credentials:** deleting a file does not revoke exposed privileges.
- **Blindly trusting third-party actions:** actions can log or forward inputs.
- **Ignoring caches:** secrets outlive workspace cleanup.
- **Treating scanner unavailable as pass:** lacks proof that source/outputs are clean.

## 27. Completion Criteria

The lab passes when:

1. Secret inventory specifies owner, scope, consumers, and rotation paths.
2. Zero hard-coded active credentials remain in the working tree.
3. Legacy committed secrets have been evaluated and revoked/rotated where needed.
4. Workflows inject secrets strictly into jobs/steps requiring them.
5. Fork/untrusted jobs cannot read sensitive secrets.
6. OIDC/workload identities are bound to repository, workflow, and environment.
7. Command lines, debug traces, and exceptions log zero secrets.
8. Logs, test reports, and job summaries contain no canaries.
9. Caches and workspaces retain no credentials.
10. Artifact archives and image layers contain zero secrets.
11. Build metadata, SBOMs, and provenance expose no credentials.
12. Secret scanning covers source, history, and required outputs.
13. Unavailable or incomplete scanners are never treated as passing.
14. Rotation/revocation is verified at target services.
15. Audits log access/deny and rotation events.
16. Cleanup is complete and evidence is protected.
17. Regression tests prevent secrets from re-entering source or outputs.

If a secret appears on any surface readable by an out-of-scope actor, treat it as a finding. Never mark complete solely because a value was removed from source or masked by a log UI.

## 28. Frameworks and Reference Documents

The following documents support secret management in pipelines:

- **OWASP Secrets Management Cheat Sheet:** storage, access, rotation, and secret handling.
- **OWASP CI/CD Security Cheat Sheet:** protecting credentials across workflows, runners, and artifacts.
- **GitHub Actions Security Hardening:** managing secrets, token permissions, and untrusted inputs.
- **GitLab CI/CD variables documentation:** protected/masked variables and scoping.
- **Docker BuildKit documentation:** secret mounts and keeping secrets out of image layers.
- **NIST SP 800-57:** cryptographic key management and credential lifecycles.
- **NIST SP 800-53 Rev. 5:** access control, authenticator management, and auditing.
- **NIST SP 800-218, SSDF:** securing build and release processes.

Secret injection, masking, and scanning mechanics vary by platform and version. Verify actual behavior using sandbox canaries, inspect service-side audits, and scan all retained outputs. The goal is ensuring credentials exist strictly inside their intended execution context while source, logs, caches, artifacts, and released images remain secret-free.
