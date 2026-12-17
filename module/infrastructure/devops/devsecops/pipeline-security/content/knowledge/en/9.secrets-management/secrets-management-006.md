# Log Masking and Its Limitations for Transformed or Split Data

Within the `DEVSECOPS_PIPELINE_SECURITY` module, CI/CD logs help teams understand what a workflow executed, why a security gate failed, and which artifacts were released. However, logs are also a channel that can leak tokens, passwords, API keys, temporary credentials, and other sensitive data. Log masking reduces the risk of a secret string appearing verbatim in logs, yet it is not a strong enough security boundary to protect every representation of data.

A secret can be transformed before being logged: Base64, URL encoding, hex, JSON escaping, prefix concatenation, or splitting into multiple segments. Masking mechanisms typically recognize registered values in specific ways; they may fail to recognize transformed formats or detached fragments. Therefore, pipelines must restrict logged data from the start, register required derived forms before they can appear, and test masking behavior against the exact CI/CD platform in use.

## 1. What Does Log Masking Protect?

Log masking replaces a recognized value in log output with a mask string, such as `***`. Some platforms automatically register values of secrets declared in workflows; some platforms allow registering additional dynamic values via commands or dedicated APIs.

The purpose is to reduce the chance of log readers seeing credentials or sensitive values directly. This is useful when a tool prints environment variables, error messages include input values, or a processing step accidentally logs a registered string.

Masking has limitations:

- It can only mask values the platform knows about or recognizes under its mechanism.
- Values that are encoded, serialized, normalized, truncated, or concatenated may no longer match the registered string.
- Data split into multiple parts or appearing across multiple lines/log events may not match a complete secret.
- Masking does not stop malicious code from reading secrets, exfiltrating secrets over the network, writing secrets to artifacts, or saving them to caches.
- Anyone with access to processes, runners, debug traces, or other log sources can still obtain the data before the masking layer processes it.
- A value masked in the log UI may still exist in raw data, storage systems, exports, or copies if the platform does not enforce masking across all layers.

Therefore, treat masking as a log-leakage reduction measure combined with least privilege, secret managers, short-lived credentials, runner controls, and log retention policies.

## 2. Data Forms That Can Evade Exact Matching

A secret value can be represented in many ways during processing. If only the raw form is registered, the platform may miss other forms.

| Data Form | Example Representation Change | Why Masking May Miss It |
|---|---|---|
| Base64 | Bytes/string encoded into Base64 | Output string differs completely from original value |
| URL encoding | Special characters turned into `%xx` or equivalent encoded forms | Characters are replaced with different representations |
| Hex | Each byte represented as hex digits | Original character sequence is gone |
| JSON escaping | Quotes, slashes, or control characters escaped | Serializers may alter strings and delimiters |
| Unicode normalization | Characters normalized or represented via combining code points | Two visually identical forms can differ in byte sequence |
| Prefix/suffix | Adding `Bearer `, variable names, labels, or metadata | Secret sits inside a longer string; matching depends on platform |
| Truncation | Printing only leading/trailing parts or a subset of characters | Full value is broken into non-matching segments |
| Chunking | Splitting a token/secret into parts and logging separately | No single piece contains the entire registered value |
| Multiline | Value contains newlines or is split across lines | Newline handling varies across platforms |
| Serialization | Converted into JSON, YAML, XML, or other escaped forms | Output representation no longer matches the initial string |

Not every transformation is reversible, yet derived data can still be sensitive. An encoded token remains usable once decoded. A leaked token fragment can help identify the credential or shrink the search space. A hash of a low-entropy secret can be guessed offline. Never assume transformed data is harmless.

## 3. Registering Derived Forms Before They Can Appear

If a task genuinely needs to create a derived form of a secret, register that form with the platform's masking mechanism before any step can write it to logs. Do this immediately after creating the derived form and before passing it to another tool.

A safe workflow should be:

1. Retrieve the secret from the secret manager or platform secret mechanism inside the job needing it.
2. Disable shell tracing/debugging that can print variables or arguments before handling the secret.
3. Create the derived form in memory or a restricted temporary area.
4. Register each necessary derived form with the platform's masking mechanism.
5. Only after registration invoke tools that might produce logs containing that form.
6. Remove variables or temporary files upon completion; do not put derived data into artifacts/caches.

You do not need to register an infinite list of transformations. If a process continually generates multiple representations of the same secret, review the design to avoid creating or logging those forms. Better yet, pass the secret over a secure channel to the tool needing it and ensure the tool does not log it.

### Illustrative Example with GitHub Actions

GitHub Actions supports the `add-mask` workflow command to register an additional value for masking. The example below illustrates registering a Base64 form before invoking a step that may produce logs. The secret name is illustrative; never substitute real values in source code.

```yaml
jobs:
  publish:
    runs-on: ubuntu-24.04
    permissions:
      contents: read
    steps:
      - name: Prepare derived credential safely
        env:
          API_TOKEN: ${{ secrets.API_TOKEN }}
        shell: bash
        run: |
          set +x
          encoded_token="$(printf '%s' "$API_TOKEN" | base64 | tr -d '\n')"
          printf '::add-mask::%s\n' "$encoded_token"
          printf '%s' "$encoded_token" | ./ci/publish-using-derived-token.sh
          unset encoded_token API_TOKEN
```

Key points to note:

- `set +x` disables shell tracing before processing the credential; do not re-enable it in the secret-handling section.
- The secret is passed via `env`, avoiding direct interpolation into the shell script body.
- The Base64 value is registered with `add-mask` before passing to the next script.
- The example passes data via standard input rather than command-line arguments; the receiving script reads the token from standard input and must not log that value.
- The invoked script must still avoid printing arguments, environment variables, or request headers containing the token.
- Do not write secret values or derived forms into artifacts, caches, or log files.

This is an illustrative example for GitHub Actions; workflow command syntax and processing timing depend on the platform. On other platforms, use the corresponding masking API and check official documentation. If shell tracing is enabled in an outer calling layer or the runner has debug logging that captures arguments, disabling tracing inside a child script may not suffice; disable tracing at the right layer before the secret enters commands.

## 4. Limitations with Split or Reassembled Data

Masking is typically designed to recognize a specific value. When a secret is split apart, individual pieces may no longer match the registered value. For example, a token cut into three segments and printed across separate log events may go unmasked if the platform only knows the full token.

Common scenarios:

- A program prints a prefix to identify a token, then prints a suffix in another message.
- A token is split into separate variables or arguments before reassembly.
- A multiline value is logged across multiple log lines.
- A library logs byte-by-byte or chunk-by-chunk during data transmission.
- Exceptions or debug logs print part of a header, cookie, or connection string.
- Data is passed across multiple job outputs or artifacts and reassembled in a later step.

Do not solve this merely by registering each fragment and continuing to log them. Fragments can still be sensitive, and readers can reassemble the parts. Better practice is logging no portion of a secret at all. If a tool offers redaction options, disable logging of sensitive fields or use safe logging modes. For diagnostics, log status, rounded length, error codes, or correlation IDs instead of content.

Appropriate log example:

```text
credential_exchange=success
credential_type=registry_token
credential_scope=payments-api/releases
credential_expires_in=short
request_id=build-4821
```

Inappropriate log example:

```text
authorization_header=Bearer <token-prefix>...<token-suffix>
token_part_1=<first-chunk>
token_part_2=<second-chunk>
```

Even partially masked prefixes/suffixes can reveal format, issuer, or aid credential correlation across logs. Avoid logging token content in any form unless there is an approved investigative need and an appropriate handling channel.

## 5. Multiline Secrets and Structured Data

Multiline secrets commonly appear as private keys, certificates, connection configs, or credential files. How masking platforms handle newlines, carriage returns, Unicode, and empty strings can vary. Some systems split values by line; others impose size limits or specific registration rules. Do not assume registering an entire multiline string will mask every form produced by serializers.

Prefer storing multiline secrets in a secret manager or restricted file mount, avoiding printing contents to logs. If a platform requires converting to a single-line string for transmission, register the used form as well per platform guidance and never log that value. When converting, account for line-ending variants (`LF`/`CRLF`), padding, and encoding; avoid creating unnecessary extra copies.

For structured data like JSON or YAML, do not treat an entire object as a single secret and expect masking to catch every field. A serializer may reorder fields, alter whitespace, change escapes, or format numbers differently. Classify each sensitive field and avoid logging them. Log non-sensitive metadata via an allowlist rather than logging an entire object and trying to redact afterward.

For example, instead of logging an entire connection configuration:

```json
{
  "host": "db.internal",
  "username": "service-account",
  "password": "REDACTED_VALUE",
  "database": "payments"
}
```

log only the non-secret fields needed for operations:

```json
{
  "connection_target": "db.internal",
  "database": "payments",
  "connection_result": "failed",
  "error_code": "AUTH_REJECTED",
  "request_id": "deploy-4821"
}
```

Do not log real passwords or tokens relying on placeholders afterward. The first example merely illustrates a redacted structure; in real pipelines, omit secret fields from the record before serialization.

## 6. Disabling Log Sources That Can Automatically Expose Secrets

A secret can be exposed before the masking mechanism has a chance to run. Review these indirect log sources:

- Shell tracing such as `set -x`, debug modes, or verbose command lines.
- Full environment dumps (`env`, `printenv`) or process configuration dumps.
- HTTP client debug logs containing Authorization headers, cookies, query strings, or request bodies.
- Exceptions containing connection URLs, connection strings, headers, or arguments.
- Package managers, cloud CLIs, container tools, or deploy tools running in verbose mode.
- Test reports, snapshots, crash dumps, core dumps, and temporary files uploaded as artifacts.
- External actions/plugins automatically logging inputs, outputs, or environments.
- Logs produced by the application during testing/building, not just logs generated by the CI runner.

Risk mitigation measures:

1. Disable debug/trace in secret-handling steps and related child processes.
2. Use HTTP client options to disable request/response body logging or redact headers.
3. Configure tools to show only error codes and request IDs, never credentials.
4. Avoid passing secrets via command-line arguments since they can appear in process lists or diagnostic dumps.
5. Never dump all environment variables or runtime configs.
6. Review outputs of third-party actions/plugins and dependencies before introducing them into release pipelines.
7. Control uploaded artifacts/reports; scan and remove files that may contain secrets.

Masking is the last line of defense for certain log paths, not a reason to enable full debugging in credential-bearing jobs.

## 7. Safe Log Design: Allowlist Instead of Log Everything and Mask

Useful logs generally need to show which step ran, its outcome, and how to trace it. They rarely need credential values. Allowlist-based log design reduces reliance on secret detection.

Should log:

- Job/step names and success/failure status.
- Stable error codes, operation types, and rounded durations.
- Repository, commit SHA, run ID, and artifact digest when non-sensitive.
- Secret reference name or credential type, without logging the value.
- Role or resource scope at an appropriate metadata level.
- Correlation ID/request ID to cross-reference with target systems.
- Human or workload identity performing the operation per audit data.

Avoid logging:

- Tokens, passwords, private keys, cookies, session IDs, or authorization headers.
- URLs containing userinfo, sensitive query parameters, or still-valid signed URLs.
- Entire environments, request bodies, response bodies, or configuration objects.
- Prefixes/suffixes, token fragments, encoded values, or hashes of low-entropy secrets.
- Contents of credential files, multiline secrets, or data from secret managers.

If you need to verify whether two runs used the same credential, do not compute an unkeyed hash of the secret and log it. For low-entropy values, hashes can be guessed; for tokens, creating fingerprints can produce sensitive identifying data. Use credential IDs provided by the secret manager or issuing system, or separate correlation IDs not derived from the secret.

## 8. Testing Masking Effectiveness Without Using Real Secrets

Do not verify masking by deliberately printing production secrets. Use test values with zero access privileges, representative formatting, and clear marking as test data.

A test suite should cover:

1. The raw test value.
2. Base64, URL-encoded, hex, or JSON-escaped forms if the pipeline actually produces those forms.
3. Values with prefixes/suffixes or serialized by loggers.
4. Multiline data with platform-supported line endings.
5. Values split into multiple segments and logged across multiple log events.
6. Debug/trace, exception, and verbose tool cases that could log data.
7. Exported/downloaded logs and artifacts to verify data does not appear in secondary storage.

Verify both criteria: sensitive values do not appear in logs, and pipelines still provide enough metadata for diagnosis. If a derived form goes unmasked, fix the design to suppress logging or register that form before generation; do not rely on readers not viewing logs.

Do not place test values permanently in repositories if they could be mistaken for real credentials. Never use real tokens or privileged credentials in masking tests.

## 9. Responding When Secrets Are Found in Logs

If a secret appears in logs, treat it as a credential exposure incident even if logs are visible only to an internal team. Logs may already have been saved, downloaded, shipped to observability systems, or attached to tickets.

Response procedure:

1. Identify the credential type, owner, resources, and permissions it represents.
2. Revoke or disable the credential; for static credentials, rotate and update usage sites.
3. Identify workflow runs, log streams, artifacts, caches, test reports, and exports containing the data.
4. Restrict access and delete/mark copies according to organizational retention, investigative, and legal policies.
5. Review target service audit logs to determine whether the credential was used.
6. Fix the log source, disable trace/debug, or add redaction at the right layer.
7. Re-test with dummy values and verify both live logs and exports.
8. Document blast radius, revocation timestamp, handlers, and corrective actions.

Do not merely delete the visible log line in the UI and consider the incident closed. Locate copies and secondary storage, and confirm the old credential is no longer usable. If the platform prohibits deleting immutable logs, restrict access and follow organizational incident response procedures.

## 10. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Registering only the raw secret | Encoded/serialized forms can appear in plaintext | Register needed derived forms before use or avoid logging those forms |
| Assuming masking handles all fragments | Prefixes, suffixes, or chunks may not match the full secret | Never log partial credentials |
| Enabling `set -x` in secret-bearing steps | Shell traces can print expanded commands and values | Disable tracing before fetching/handling secrets |
| Dumping the entire environment | Secrets and sensitive metadata print together | Use an allowlist of non-sensitive variables |
| Logging full HTTP requests/responses | Headers, cookies, or bodies can contain credentials | Disable body/header logging or redact in the HTTP client |
| Relying on masking for multiline secrets | Newline handling differs across platforms | Do not log contents; test per platform and standardize transport |
| Logging a JSON object with a password and masking afterward | Serializers can alter formatting and break matching | Strip secret fields before serialization |
| Passing secrets in command-line arguments | Exposed via process lists and diagnostics | Use secret stores, file mounts, or secure tool inputs |
| Checking only the UI log view | Exports, artifacts, or secondary logs may retain data | Test stored logs and copies as well |
| Failing to revoke after exposure | Credentials can continue to be used | Revoke/rotate and review target service audits |

## 11. Checklist for Log Masking and Limiting Data in Logs

- [ ] Logs are allowlist-designed and do not record credentials by default.
- [ ] Secrets are retrieved in the exact job/environment needing them with minimal scope.
- [ ] Shell tracing, debug modes, and verbose logging are disabled before handling secrets.
- [ ] HTTP clients do not log `Authorization` headers, cookies, signed URLs, or sensitive request/response bodies.
- [ ] Required derived forms are registered for masking before they can appear in logs.
- [ ] Prefixes/suffixes, token fragments, or split secret data are not logged.
- [ ] Multiline and structured data are handled via platform-tested mechanisms.
- [ ] Secrets do not enter command-line arguments, artifacts, caches, outputs, or crash dumps.
- [ ] Third-party actions/plugins and tools do not automatically log inputs/secrets.
- [ ] Masking is tested with dummy values in raw, transformed, and split forms.
- [ ] Exports, artifacts, test reports, and archived logs are inspected alongside live logs.
- [ ] Revoke/rotate and log-copy handling procedures are defined when exposure is detected.
- [ ] Audit logs capture sufficient metadata for traceability without logging secret values or guessable fingerprints.

Masking helps reduce the likelihood of secrets appearing verbatim in logs, yet does not guarantee masking every representation or copy of data. Secure pipelines must avoid logging secrets from the outset, control derived forms and split data, restrict log access permissions, and test masking mechanisms against the actual platform. When logs contain only necessary metadata, teams can troubleshoot pipelines without turning logs into a secondary credential store.
