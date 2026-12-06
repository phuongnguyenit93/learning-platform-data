# Validating External Data Before Passing It into Scripts

## Objectives

After this lesson, you will be able to accept parameters from pipeline schedules, triggers, pipeline operators, or external APIs while keeping data validated before scripts use it. You will learn how to check types, formats, ranges, and access rights; parse JSON from external services; pass values safely via environment variables or artifacts; and prevent input data from becoming unintended shell commands.

This lesson belongs to the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module, where you practice designing GitLab CI/CD pipelines with `.gitlab-ci.yml`, from jobs, stages, and runners to building, testing, packaging, and deploying. Pipelines can receive data from schedules, trigger tokens, APIs, user-entered variables, previous job artifacts, or external services. All such values must be treated as untrusted data until validated at the boundary where they are used.

## Common external data sources

A pipeline can receive data from many sources:

- **Pipeline schedule:** variables configured by schedule maintainers, such as target environment, version to verify, or sync scope.
- **Trigger/API:** another system launches the pipeline and passes variables such as release version, ticket ID, or component name.
- **Run pipeline from UI:** a user enters parameters when creating the pipeline.
- **Upstream pipelines and dotenv artifacts:** earlier jobs pass metadata or processing results to later jobs.
- **External services:** APIs returning JSON/XML, registries providing metadata, or release management systems returning statuses or package lists.
- **Webhooks or downloaded files:** data arriving from events, manifests, reports, or files saved as artifacts.

A data source does not automatically guarantee trustworthiness. A trigger called with a valid token can still carry malformed or out-of-range values. A variable declared in a schedule can be altered by anyone with permission to edit the schedule. Identify who can supply or modify data, then validate values before using them.

## Validating across multiple layers

Do not check just a single pattern and treat data as safe. An input should be evaluated across layers:

1. **Presence and type:** does the value exist, is it non-empty, and is it the expected type?
2. **Syntax:** does the string match the allowed format, length, and character set?
3. **Semantics:** is the value in the valid list of environments, versions, numeric ranges, or resources?
4. **Scope:** is the caller permitted to request actions on that project, environment, or resource?
5. **Integrity:** if data describes an artifact, do the checksum or digest match the actual product?

For example, `DEPLOY_ENV=production` may be syntactically valid and in the allowlist, but that does not mean the caller is allowed to deploy to production. Deploy permissions must still be enforced by protected branches, protected environments, approvals, and user permissions.

## Prefer allowlists over trying to block every dangerous value

For parameters with a finite set of values, declare an allowed list. For example, if deploy environments are only `staging` and `production`:

```sh
case "${DEPLOY_ENV:-}" in
  staging|production)
    ;;
  *)
    printf '%s\n' "Invalid DEPLOY_ENV" >&2
    exit 1
    ;;
esac
```

This rejects any value not in the list, including empty strings and values containing control characters. There is no need to build a long denylist of strings that look dangerous.

For simple SemVer-style versions, validate with a regular expression:

```sh
if ! printf '%s' "${RELEASE_VERSION:-}" | grep -Eq '^v[0-9]+\.[0-9]+\.[0-9]+$'; then
  printf '%s\n' "Invalid RELEASE_VERSION" >&2
  exit 1
fi
```

This expression accepts only `vMAJOR.MINOR.PATCH`, such as `v2.4.1`. If the system permits pre-releases or build metadata like `v2.4.1-rc.1`, extend the rule to match the exact versioning standard your project uses.

For integers, validate both format and allowed range. For example:

```sh
if ! printf '%s' "${RETRY_LIMIT:-}" | grep -Eq '^[0-9]{1,2}$'; then
  printf '%s\n' "RETRY_LIMIT must be an integer" >&2
  exit 1
fi

if [ "$RETRY_LIMIT" -lt 1 ] || [ "$RETRY_LIMIT" -gt 10 ]; then
  printf '%s\n' "RETRY_LIMIT must be between 1 and 10" >&2
  exit 1
fi
```

Limiting length before processing prevents abnormal inputs from raising cost or causing failures in downstream tools. Never use `eval` to convert strings to numbers or interpret values.

## Using CI/CD inputs when appropriate

For parameters chosen by the pipeline initiator, you can use CI/CD inputs if your GitLab instance version supports them. Inputs allow declaring types, default values, choice lists, or validation patterns to constrain values at pipeline creation time.

Example:

```yaml
spec:
  inputs:
    deploy_environment:
      type: string
      options:
        - staging
        - production
      default: staging
    release_version:
      type: string
      regex: '^v[0-9]+\.[0-9]+\.[0-9]+$'
---

deploy:
  stage: deploy
  script:
    - ./ci/deploy.sh "$[[ inputs.deploy_environment ]]" "$[[ inputs.release_version ]]"
```

In this example, GitLab checks input values against the declaration before creating the pipeline. `options` constrains the environment; `regex` constrains the version format. Pipeline-level inputs syntax and availability depend on the GitLab version; verify instance support.

Inputs are useful for parameters predefined in configuration. They do not replace validating data downloaded from APIs, files, or artifacts while a job runs. Such data still needs runtime validation before being passed to scripts.

## Passing variables into the shell safely

In scripts, double-quote variables to keep each value as a single argument and prevent word splitting or glob expansion:

```yaml
deploy:
  script:
    - ./ci/deploy.sh "$DEPLOY_ENV" "$RELEASE_VERSION"
```

Do not write:

```sh
./ci/deploy.sh $DEPLOY_ENV $RELEASE_VERSION
eval "./ci/deploy.sh $DEPLOY_ENV $RELEASE_VERSION"
sh -c "$DEPLOY_COMMAND"
```

Unquoted values can be split by the shell into multiple arguments or expanded as wildcards. `eval` and `sh -c` are even more dangerous because they interpret data as command code. Never concatenate strings supplied by users or external services into a shell command.

Quoting variables is necessary but not sufficient. A value like `--force` can still be parsed by the target program as an option flag. Where supported by the tool, place the `--` separator before data arguments, or pass values via named options after allowlist validation:

```sh
case "${TARGET_NAME:-}" in
  api|web|worker)
    ;;
  *)
    printf '%s\n' "Invalid target" >&2
    exit 1
    ;;
esac

./ci/build-target.sh -- "$TARGET_NAME"
```

Do not allow external data to select executable names, script paths, or privileged flags. The script must decide which command executes; inputs should only supply validated values.

## Validating JSON from external APIs

When receiving JSON, use a JSON parser rather than `grep`, `sed`, or manual string splitting. Example job fetching release metadata from an organization-trusted endpoint:

```yaml
fetch_release_metadata:
  stage: prepare
  image: alpine:3.21
  script:
    - apk add --no-cache curl jq
    - |
      set -eu
      case "${METADATA_URL:-}" in
        https://metadata.example.com/*) ;;
        *) echo "Unapproved metadata endpoint" >&2; exit 1 ;;
      esac
      curl --fail --silent --show-error --max-time 15 --max-filesize 1048576 \
        "$METADATA_URL" --output metadata.json
      test -s metadata.json
      jq -e 'type == "object" and (.version | type == "string" and test("^v[0-9]+\\.[0-9]+\\.[0-9]+$")) and (.sha256 | type == "string" and test("^[0-9a-fA-F]{64}$")) and (.channel | type == "string" and (. == "staging" or . == "production"))' metadata.json >/dev/null
      VERSION="$(jq -r '.version' metadata.json)"
      SHA256="$(jq -r '.sha256' metadata.json)"
      CHANNEL="$(jq -r '.channel' metadata.json)"
      printf 'RELEASE_VERSION=%s\nARTIFACT_SHA256=%s\nDEPLOY_CHANNEL=%s\n' \
        "$VERSION" "$SHA256" "$CHANNEL" > release.env
  artifacts:
    reports:
      dotenv: release.env
    expire_in: 1 day
```

The example validates the required fields:

- The JSON must be an object.
- `version` must be a string matching the permitted version format.
- `sha256` must be a string of exactly 64 hexadecimal characters.
- `channel` must be only `staging` or `production`.
- Download size is bounded and the request has a timeout.

`METADATA_URL` must be configured from a controlled source and checked against a host allowlist. Never accept an arbitrary URL from a pipeline caller and fetch it directly: doing so can open paths for SSRF or internal endpoint access. This example disables following redirects; if redirects are required, validate the destination against the allowlist at every hop.

In real environments, use an organization-vetted tool image pinned by version/digest instead of installing tools dynamically each run. If the API requires a token, store it in a CI/CD variable or secret manager; never write tokens to artifact files, dotenv, logs, or debug output.

## Being careful when writing data to dotenv

Dotenv reports use a line-based `KEY=VALUE` format. If an external value contains a newline, it can inject unexpected additional variable lines. Therefore, write to dotenv only values strictly validated for type, length, and character set.

In the example above, `version`, `sha256`, and `channel` accept only characters permitted by the allowlist/regex, so they cannot contain newlines or equals signs to inject extra variables. Never write raw JSON responses or free-form description fields into dotenv.

Dotenv artifacts are not suitable for passing secrets. Artifacts can be downloaded by users with appropriate access, and dotenv variables can be exposed to subsequent jobs. Pass only non-sensitive metadata with a short expiration and scoped only to jobs that need it.

## Re-validating in the job that consumes the data

The metadata-producing job may have validated the data, but the consuming job should still verify critical conditions before taking action. This is especially important if artifacts could be replaced, produced by another pipeline, or stored across a permission boundary.

```yaml
deploy_release:
  stage: deploy
  needs:
    - job: fetch_release_metadata
      artifacts: true
  script:
    - |
      set -eu
      case "${DEPLOY_CHANNEL:-}" in
        staging) ;;
        production) ;;
        *) echo "Invalid deploy channel" >&2; exit 1 ;;
      esac
      printf '%s' "${RELEASE_VERSION:-}" | grep -Eq '^v[0-9]+\.[0-9]+\.[0-9]+$'
      printf '%s' "${ARTIFACT_SHA256:-}" | grep -Eq '^[0-9a-fA-F]{64}$'
      ./ci/deploy-release.sh --channel "$DEPLOY_CHANNEL" \
        --version "$RELEASE_VERSION" --sha256 "$ARTIFACT_SHA256"
```

This checks data syntax and scope in the deploy job. Permission to execute the deployment must still be enforced by GitLab via protected environments, protected refs, approvals, and user permissions. Never treat `DEPLOY_CHANNEL=production` as proof that the caller has production permissions.

## Validating paths and URLs

External paths or URLs can lead to path traversal, unintended resource access, or SSRF.

For paths:

- Prefer accepting an identifier such as `api` or `web` and mapping it to a fixed path inside the script.
- If you must accept a path, canonicalize it and verify the result remains inside the permitted root directory.
- Reject `..`, absolute paths, or unsupported path separators when unnecessary.
- Check symlinks if the environment lets others create or modify files in the workspace.

For URLs:

- Allow only the required scheme, typically HTTPS.
- Match the hostname against an allowlist rather than merely checking whether the string contains a trusted domain.
- Disallow URLs pointing to loopback, link-local, or internal network addresses unless explicitly required.
- Control redirects and DNS resolution if endpoints can be influenced by external parties.
- Enforce timeouts, response size limits, and content-type checks.

Do not use a naive regex such as `https://.*example.com` to validate hostnames; a spoofed string can embed the trusted domain inside another hostname. Use a proper URL parser when dynamic URLs must be handled.

## Valid data does not mean an allowed action

Validation answers “is this value properly formatted and within range?”. Authorization answers “does this user or pipeline have permission to perform that action?”. The two steps must remain separate.

For example, `DEPLOY_ENV=production` may pass an allowlist yet still must be rejected if:

- The pipeline runs from an unprotected branch.
- The initiator lacks production deploy permissions.
- A required protected-environment approval has not been granted.
- Production secrets are not exposed to that ref or job.
- The release has not passed required checks or release policy.

Keep access control in GitLab and the target systems. Never write logic like `if DEPLOY_ENV=production then grant admin` based on caller-supplied data.

## Do not trust content solely because it came from an upstream job

Artifacts, dotenv reports, and upstream pipeline outputs also cross trust boundaries. If an upstream job can be modified by contributors or another project, its outputs may be untrusted.

When consuming artifacts from another job or pipeline:

- Identify the producing project, pipeline, commit, and job.
- Restrict permissions to create and download artifacts.
- Check format, size, filename, and schema before use.
- Verify checksums or signatures if the artifact has release significance.
- Do not execute downloaded scripts or binaries merely because the artifact came from an upstream job.
- For critical data, re-verify in the consumer instead of trusting validation status in the producer.

## Troubleshooting common issues

| Symptom | Possible cause | Check and resolution |
| --- | --- | --- |
| Job stops due to invalid value | Variable is empty, fails regex, or is outside the allowlist. | Check variable name and config source; do not print secrets or sensitive data. |
| Script runs wrong command when input has spaces | Variable is unquoted or concatenated into a command string. | Quote each argument; remove `eval` and `sh -c` for external data. |
| JSON parsing succeeds but fields are missing | Only JSON syntax was checked, not the schema. | Use `jq -e` to verify object type, field types, and required keys. |
| Dotenv contains unexpected variables | Value has newlines or raw free-form data was written directly. | Export only strictly regex-validated fields; never put raw JSON into dotenv. |
| Metadata fetch hits an unexpected host | Caller-controlled URL or unchecked redirect. | Use a fixed endpoint/allowlist, control redirects, and enforce timeouts. |
| Value is valid but deploy is rejected | Missing protected ref, environment permission, or approval. | Check authorization separately from validation. |
| Downstream job receives unexpected values | Variable precedence, dotenv artifact, or pipeline variable override. | Trace variable source and validate at consumer; avoid generic names easily overridden. |
| Upstream artifact is untrusted | Producer or source pipeline is not controlled. | Verify provenance, commit, checksum, access rights, and schema before use. |

When investigating, record the source name, variable/field name, validation rule, and pass/fail result. Log actual values only if they are non-sensitive and needed for diagnostics.

## Hands-on exercise

1. Create a pipeline accepting `DEPLOY_ENV` from a schedule or trigger; allow only `staging` and `production`.
2. Test an empty value, `prod`, `production; echo hacked`, and a string with a newline; confirm the job rejects values outside the allowlist.
3. Accept `RELEASE_VERSION` and validate format via regex; test invalid versions and overly long strings.
4. Fetch a sample JSON from a test endpoint; use `jq -e` to validate type, required fields, version, and digest.
5. Export only validated values to a dotenv report; verify input data cannot inject extra variables.
6. Create a downstream job receiving the dotenv report and re-validating before calling a test deploy script.
7. Test an out-of-allowlist URL and a redirect; confirm the request is rejected or does not follow unapproved targets.
8. Separate validation from authorization: test a valid `production` value from an unprotected ref and confirm GitLab still blocks deployment.

Once complete, you can accept data from schedules, triggers, APIs, and artifacts without letting data turn into command code. Validate at the ingestion boundary and before critical actions, while letting GitLab and target systems enforce access control independently of input values.
