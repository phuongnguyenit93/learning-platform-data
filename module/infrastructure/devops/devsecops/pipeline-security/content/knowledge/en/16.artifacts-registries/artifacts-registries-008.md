# Limiting Sensitive Data in Reports and Result Bundles

CI/CD pipelines produce many outputs beyond release binaries: logs, test reports, SAST/SCA results, SARIF files, SBOMs, coverage reports, crash dumps, caches, and investigation archives. These outputs can contain source code, internal paths, user data, URLs with tokens, environment variables, accidentally printed secrets, or data from production systems. Packaging an entire workspace into an artifact and sharing it broadly can leak sensitive information even when the main release package contains no secrets.

In the **Artifacts and Registries** section of the `DEVSECOPS_PIPELINE_SECURITY` module, this lesson focuses on **limiting sensitive data in reports and result bundles**. The goal is to define what data may leave a job, strip or redact sensitive details before storage, restrict who and which workflows can download artifacts, and preserve sufficient evidence for auditing. Useful security and operational reports should follow data minimization: containing only the information needed by the intended recipient and purpose.

## 1. Why Can Reports and Result Bundles Leak Data?

Reports are often treated as auxiliary data, yet they can reveal information just as sensitive as—or more sensitive than—the package itself. For example:

- Package install logs may print registry URLs containing usernames/tokens or authentication parameters.
- Test failures may dump raw requests/responses, customer data, cookies, or access tokens.
- Crash dumps and core dumps may capture memory contents, including secrets loaded into the process.
- SARIF files may embed source code snippets, absolute paths, internal repository names, and vulnerability details.
- Coverage reports may expose filenames, directory structures, and sensitive logic branches.
- SBOMs may expose internal packages, library versions, service names, and unreleased components.
- Build archives may accidentally bundle `.env` files, configs, SSH keys, credential helpers, `.git` directories, or caches.
- Action/plugin debug logs may print request headers, environment variables, or input payloads.
- Artifacts from forked pull requests may contain contributor-controlled contents that later flow into privileged workflows.

The risk is not limited to leaked passwords. Internal hostnames, endpoints, account IDs, source paths, security branch names, unreleased dependencies, and network topologies also help outsiders map architecture or prepare attacks.

Treat every job output as potentially containing sensitive data until classified and inspected. Never assume a file under `reports/` or with a `.json` extension is safe to share.

## 2. Classifying Data Before Creating Artifacts

Before uploading a report or archive, identify the data classification, intended use, and authorized audience.

| Data Class | Examples | Handling |
|---|---|---|
| Public | Published build status, announced version info | May be shared per release policy |
| Internal | Routine build logs, workflow metadata, internal package names | Share only with authorized repositories/teams |
| Sensitive | Unreleased source code, SARIF with snippets, internal SBOMs, system paths | Restrict read permissions, retention, and download scope |
| Authentication secrets | Passwords, tokens, private keys, cookies, sessions, registry credentials | Never include in reports/artifacts; if leaked, revoke |
| Personal/production data | Emails, user identifiers, request bodies, transaction data | Strip or anonymize; retain only with explicit purpose and authorization |

Classification must reflect actual content, not just filenames. A coverage report can contain source paths; a JSON file can hold a token inside a URL field; an archive can include hidden files omitted by an upload glob.

For each artifact type, specify:

- Purpose and intended recipients.
- Required data fields.
- Fields that must be stripped or redacted.
- Repositories, workflows, and roles authorized to read.
- Retention lifetime and deletion method.
- Whether encryption, approval, or separate auditing is required.

If neither recipient nor purpose is defined, do not upload that data into a shared store.

## 3. Common Leak Paths in CI/CD

### Command Logs and Output

Secrets can surface when enabling shell tracing, debug mode, verbose HTTP output, or dumping the full environment. A failing command sometimes prints URLs with embedded credentials, request headers, or config file contents.

Avoid patterns such as:

- Printing the entire environment via `env`, `printenv`, or equivalents in jobs holding secrets.
- Enabling `set -x` around commands receiving tokens or passwords.
- Printing command lines containing tokens or URLs with userinfo.
- Dumping request/response bodies without filtering sensitive fields.
- Enabling action/plugin debug tracing in jobs holding production permissions.

Print only necessary metadata such as versions, exit codes, run IDs, and digests. When debugging is required, use synthetic data or an environment without secrets; avoid enabling tracing during sensitive steps.

### Test and Scanner Reports

Test frameworks may write payloads, headers, or fixtures into XML/HTML outputs. Scanners may include code snippets, secret matches, source paths, or internal URLs in SARIF files. Inspect each tool's output configuration, enable redaction modes where available, and limit exported fields.

Avoid uploading an entire scanner output directory if it contains raw requests, database caches, or temporary files. Select only the required reports and produce a sanitized version for consumers.

### Workspaces and Archives

Archive commands like `zip -r result.zip .` or globs like `**/*` can sweep hidden files, credential helpers, caches, and metadata folders into artifacts. Use an explicit allowlist of files and explicitly exclude sensitive files. Inspect archive contents prior to upload.

### Caches and Intermediate Artifacts

Caches can persist across multiple jobs or branches. If an untrusted job writes to a cache later consumed by a privileged job, the data may be tampered with or carry malicious payloads. Never share caches between pull requests/forks and publish/deploy jobs. Never cache secrets, config files with credentials, or outputs containing production data.

## 4. Preventing Secrets from Appearing in Logs and Reports

Prioritize stopping sensitive data from entering outputs at the source:

- Never pass secrets via command-line arguments where they can appear in process lists or logs.
- Use platform-supported secret stores and injection mechanisms; scope secrets strictly to the steps that require them.
- Never write tokens to files inside the workspace unless a tool mandates it; when required, use temporary files with minimal permissions and delete them immediately after use.
- Disable shell tracing and verbose logging in sensitive steps.
- Never dump environments, request headers, or complete configurations.
- Use synthetic/anonymized data in tests and reports.
- Configure scanners not to emit full secret values; store only finding type, truncated location, and fingerprint when needed.
- Restrict exception messages and stack traces if they may contain user data.

Platform log masking is only a secondary safeguard. GitHub Actions can mask certain registered secret values in logs, but masking does not protect encoded variants, substrings, transformed values, or data written into artifacts. Never rely on masking as an excuse to print secrets. No automated mechanism guarantees detection of all confidential data.

If a secret was printed to logs or packaged into an artifact, treat it as a credential exposure incident: revoke/rotate the secret and assess where the artifact was downloaded.

## 5. Sanitizing Reports Before Storage or Sharing

Sanitization must match the report's format and schema. Removing sensitive fields is preferable to masking with strings when those fields are unneeded. Where structure must be preserved for downstream tools, replace values with irreversible placeholders.

Examples:

- URLs: strip usernames, passwords, query parameters, and fragments that may carry tokens.
- HTTP: strip `Authorization`, `Cookie`, `Set-Cookie`, and internal headers.
- JSON/XML: remove `token`, `password`, `secret`, `private_key`, `session`, `email`, or identifying fields per schema.
- SARIF: drop source snippets or absolute paths if recipients do not need them; retain rule ID, severity, relative location, and fingerprint.
- JUnit: remove request/response bodies and fixture data containing personal info from failure messages.
- SBOM: evaluate internal packages, repository URLs, supplier metadata, and unreleased details; share only with authorized groups.
- Coverage: use relative paths, strip workspace/usernames, and omit source context unless required.

Never rely on a single simple regular expression as the sole filter across all formats. Regexes can miss encodings, nested structures, unexpected keys, or secrets embedded in free-form text. Prefer schema-aware exporters/sanitizers, followed by secret scanning after sanitization.

### Example: Filtering JSON by Field List

The Python snippet below illustrates redacting sensitive keys in nested JSON. This is a baseline filter; real schemas may use different field names or embed secrets in free-form strings, so additional review and scanning are required.

```python
import json
from pathlib import Path

SENSITIVE_KEYS = {
    "password", "token", "access_token", "refresh_token",
    "authorization", "cookie", "private_key", "client_secret"
}

def redact(value):
    if isinstance(value, dict):
        return {
            key: "[REDACTED]" if key.lower() in SENSITIVE_KEYS else redact(item)
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [redact(item) for item in value]
    return value

source = Path("reports/raw.json")
target = Path("reports/sanitized.json")

data = json.loads(source.read_text(encoding="utf-8"))
target.write_text(
    json.dumps(redact(data), ensure_ascii=False, indent=2),
    encoding="utf-8"
)
```

This filter does not catch secrets stored under other key names, free-form text, URLs, base64, or binary payloads. Do not treat running this function as proof that an artifact is clean. After sanitization, re-scan outputs, manually inspect high-risk fields, and keep raw reports solely in restricted storage if still needed for investigation.

## 6. Allowlist Packaging and Archive Inspection

Create a dedicated staging directory containing only approved files. Never compress the entire workspace directly.

Bash example:

```bash
set -euo pipefail

mkdir -p artifact-staging/reports

cp reports/sanitized-junit.xml artifact-staging/reports/
cp reports/sanitized-sarif.json artifact-staging/reports/
cp reports/sbom.cdx.json artifact-staging/reports/
cp dist/service.tar.gz artifact-staging/

find artifact-staging -type f -print
tar -czf result-bundle.tar.gz -C artifact-staging .

tar -tzf result-bundle.tar.gz
```

This example assumes a fresh, controlled staging directory within an isolated workspace. In real pipelines, never run recursive deletions against paths supplied by untrusted inputs. Prior to upload, inspect the file list, path names, sizes, and file types. Reject symlinks pointing outside staging, unexpected hidden files, and nested archives containing credentials.

Additional checks:

- Limit file count and total size.
- Block executables or binaries when the artifact should contain reports only.
- Check for path traversal such as `../` and absolute paths.
- Exclude `.git`, `.ssh`, `.aws`, `.npmrc`, `.pypirc`, `.env`, credential helpers, and cache directories.
- Inspect tool-generated files that might hold raw data.
- Compute the bundle digest after sanitization and packaging complete.

Allowlists prevent accidentally uploading newly created files in the workspace. Denylists remain useful as defense in depth, but they are rarely exhaustive since credential filenames and locations vary.

## 7. Scanning Artifacts After Packaging

Scanning source code before building does not prove the result bundle is clean. Secrets can enter during testing, building, packaging, or report generation. Therefore, scan the final artifact after packaging.

A verification gate should include:

1. Secret scanning across files and archive contents.
2. Checks for hidden files, anomalous paths, and disallowed file types.
3. Malware or unexpected binary scanning where appropriate.
4. Checks for PII and production data per policy.
5. Verification of size, file count, and MIME/file types.
6. Verification that the manifest lists only approved artifacts.
7. Computing the final digest and linking to provenance.

Scanners should run using pinned, reviewed tools. Scan results themselves can contain sensitive data; restrict read access to raw reports and release only sanitized summaries.

Never ignore a secret finding simply because it appears inside a test fixture or sample file. If the value is a real or potentially usable credential, validate and handle it as a secret. If it is a false positive, record the justification and fingerprint through a formal suppression workflow without pasting the sensitive value into exception comments.

## 8. Restricting Access and Artifact Retention Lifetimes

Even sanitized reports can still expose source details, architecture, or undisclosed vulnerabilities. Read permissions must match purpose:

- Grant access only to necessary repositories/teams or security groups.
- Separate raw diagnostic bundles from reports approved for broader sharing.
- Prevent pull requests/forks from downloading artifacts of privileged workflows if those artifacts contain internal details.
- Never use public URLs or overly long-lived signed URLs for sensitive data.
- Encrypt in transit and at rest according to artifact store/registry capabilities.
- Set retention matched to investigative needs and storage obligations; never retain raw data indefinitely.
- Govern delete, download, and retention-admin permissions.
- Audit who uploaded, downloaded, deleted, or modified metadata.

In GitHub Actions, `retention-days` limits how long workflow run artifacts are kept within repository/organization limits. This does not replace access control; anyone with read access to the run can still download the artifact while it exists. For artifacts containing sensitive data, use the shortest retention meeting the purpose and consider moving to a store with finer-grained ACLs.

## 9. Workflow Example: Produce Sanitized Reports Before Uploading

The example below illustrates execution order. Actions use reviewed full SHA placeholders. Sanitization scripts and scanners must be validated against your project's report schemas.

```yaml
name: test-and-report

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  test:
    runs-on: ubuntu-24.04
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@<40_HEX_COMMIT_SHA>
        with:
          persist-credentials: false

      - name: Run tests without production secrets
        run: ./ci/test-with-synthetic-data.sh

      - name: Generate raw reports
        if: always()
        run: ./ci/export-reports.sh

      - name: Sanitize reports
        if: always()
        run: ./ci/sanitize-reports.sh reports/raw reports/sanitized

      - name: Scan sanitized bundle
        if: always()
        run: ./ci/scan-artifact-for-secrets.sh reports/sanitized

      - name: Upload approved reports
        if: always()
        uses: actions/upload-artifact@<40_HEX_COMMIT_SHA>
        with:
          name: sanitized-reports
          path: |
            reports/sanitized/junit.xml
            reports/sanitized/results.sarif
            reports/sanitized/sbom.cdx.json
          if-no-files-found: warn
          retention-days: 5
```

Review points:

1. The test job receives no production secrets and uses synthetic data. If tests require credentials, issue narrowly scoped test credentials strictly to the necessary steps.
2. Raw reports and sanitized reports live in separate directories. Never upload the raw directory via globs.
3. The sanitizer must handle actual schemas and be tested with mock-secret fixtures to prove sensitive fields are stripped.
4. Secret scanning runs against the final output before upload. If the scanner detects a secret, upload must be blocked or raw evidence routed solely to a restricted store per incident procedures.
5. The upload action is SHA-pinned; the artifact includes only allowlisted files with short retention.
6. `if: always()` collects reports when tests fail, but it must never bypass sanitizer or secret-scan failures. In production workflows, capture gate status and upload sanitized reports only when verification steps succeed.
7. For forked pull requests, check artifact read access and potential exposure of internal source/reports; never grant secrets or privileged runners to the job.

This example illustrates task ordering, not a complete sanitizer. Gates must fail closed: if the sanitizer or scanner fails to run or produces an indeterminate result, the artifact must not be released.

## 10. Handling Raw Reports and Data Needed for Investigation

Security teams occasionally need raw reports for deep investigation. That does not mean raw reports belong in routine pipeline artifacts.

Split into two streams:

- **Sanitized reports:** for developers/teams remediating issues; containing only findings, severity, relative locations, fingerprints, and remediation guidance.
- **Raw evidence:** solely for authorized incident/security teams; stored in a restricted, encrypted zone with access auditing and defined retention.

When raw reports must be kept:

- Store in a security evidence store with separate ACLs; never attach to PR comments or build summaries.
- Tag with incident/run ID, owner, purpose, and expiration timestamp.
- Never send over chat, email, or public issues.
- Restrict who can generate download links; links must be short-lived and authenticated.
- Purge per retention policy once investigations conclude.
- Log every access and export.

Do not duplicate raw reports across multiple locations for viewing convenience. Every copy increases the surfaces that must be controlled and purged on expiration.

## 11. Responding When Sensitive Data Is Found in an Artifact

If secrets, tokens, or production data appear in a report/bundle:

1. Halt publishing or sharing the artifact and revoke download links if any.
2. Identify artifact ID, run ID, digest, store, upload timestamp, and who holds read access.
3. Revoke/rotate exposed credentials; never merely delete strings from the report.
4. Check audit logs to identify everyone who downloaded or accessed the artifact.
5. Delete or quarantine copies per policy; inspect caches, mirrors, retention stores, and existing downloads.
6. Produce a newly sanitized report, rescan, and generate a new digest/provenance.
7. Identify the leak origin: command output, test fixture, scanner, sanitizer, archive glob, or action.
8. Fix the pipeline, add sanitizer regression tests, and update policies.
9. Document impact scope, notification decisions, and remediation evidence per organizational procedures.

If an artifact contained a private key or token, treat the credential as compromised even without evidence of abuse. Deleting the artifact without revoking the credential leaves downloaded copies usable.

## 12. Pre-Upload Auditing and Checklist

An audit record should capture:

- Repository, workflow revision, run ID, and source commit.
- Artifact name, file list, digest, size, and classification.
- Sanitizer/scanner version and gate outcome.
- Approver or approving policy, target store/registry, and retention.
- Authorized reader ACLs/roles, download events, and deletion events.
- Links to provenance and incident ID if applicable.

Checklist:

- **Classification:** Is every report/bundle classified with explicit recipients?
- **Logs:** Are tracing and environment/credential dumps disabled during sensitive steps?
- **Reports:** Have SARIF, JUnit, coverage, SBOM, and scanner outputs stripped unnecessary fields?
- **PII:** Is production data stripped or anonymized per policy?
- **Archives:** Is an allowlist used, and were hidden files, symlinks, path traversal, and sizes checked?
- **Secret scan:** Was the final packaged artifact scanned?
- **Sanitizer:** Do sanitizer or scanner errors block the upload?
- **Access:** Can only required teams/workflows read the artifact?
- **Retention:** Is the retention period appropriate, and is raw evidence separated and protected?
- **Transfer:** Are digests and provenance recorded and verified after download?
- **Audit:** Are upload/download/delete logs and remediation owners established?
- **Incidents:** Can you revoke credentials, quarantine artifacts, and identify affected consumers?

Security gates must block uploads if an artifact contains real secrets, out-of-scope personal data, non-allowlisted files, sanitizer failures, or recipient permissions broader than policy allows. Never allow a job to self-mark a finding safe without recorded review.

## Conclusion

Reports and result bundles form part of the pipeline's attack surface because they can contain credentials, source code, production data, and internal details. Classify data, prevent secrets from entering logs, sanitize reports per schema, package via allowlists, scan final artifacts, and restrict read permissions and retention. Isolate raw evidence in an audited store when genuinely needed for investigation. When artifacts contain only necessary data and are verified prior to sharing, pipelines deliver operational evidence while minimizing information leakage risks.
