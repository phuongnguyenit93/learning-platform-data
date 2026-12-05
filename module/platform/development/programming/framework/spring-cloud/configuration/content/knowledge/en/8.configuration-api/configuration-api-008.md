# Verifying the API with `curl` Without Exposing Secret Values

Spring Cloud Config Server serves configuration to applications over an HTTP API. When verifying the API, operators need to confirm the right application, profile, label, HTTP status, and returned property sources. Responses can contain passwords, tokens, or internal information, so a convenient `curl` command that prints the entire response to a terminal, CI log, or ticket can leak sensitive data.

The goal of safe verification is to gather enough evidence to know whether the request succeeded and whether the configuration has the right structure, while keeping the response in protected storage and inspecting only what is necessary. You do not need to print secret values to prove that a key is present or that the API returns the right configuration set.

## 1. Identifying the Endpoint to Verify

The common Environment endpoint of Config Server has the form:

```text
/{application}/{profile}/{label}
```

Where:

- `application` is the application name, typically matching the Config Client's `spring.application.name`.
- `profile` is one or more profiles requested by the client, such as `staging` or `production`.
- `label` identifies the backend version, typically a branch, tag, or commit when using Git.

Example verifying production configuration of `order-service` at tag `config-release-2026.11.0`:

```text
https://config.example.internal/order-service/production/config-release-2026.11.0
```

The request must use the exact application, profile, and label of the environment being investigated. Calling the wrong profile or label can return a valid configuration set that is not the one production instances actually use.

Config Server can also expose file-format endpoints such as YAML or properties depending on version and configuration. For automated checks, the Environment JSON endpoint is usually more convenient because it includes `name`, `profiles`, `label`, `version`, and `propertySources`. Verify the endpoints and formats on your system's exact Spring Cloud Config version.

## 2. Preparing Authentication and TLS

Before calling the API, identify the authentication mechanism required by Config Server: HTTP Basic, Bearer token, client certificate, or a mechanism provided by a reverse proxy/API gateway. Use an identity that only has read permission for the configuration being verified.

With HTTP Basic, you can have `curl` prompt interactively for the password by passing only the username:

```bash
curl --user "$CONFIG_USER" \
  --url "https://config.example.internal/order-service/production/config-release-2026.11.0"
```

When the password part is omitted, `curl` can prompt for the password in an interactive terminal. Do not write `--user username:password` with a real password in the command because its contents can appear in shell history, process listings, or tool logs.

In non-interactive pipelines, use credentials supplied from a secret manager or an authentication configuration file with restricted permissions. With Basic Auth, a netrc file provisioned specifically for the job may look like:

```text
machine config.example.internal
login CONFIG_USER
password CONFIG_PASSWORD
```

The values above are placeholders only. The real file must be generated from a secret store outside the repository, readable only by the required job, and have permissions equivalent to `0600` on Unix-like systems. Pass the path with `--netrc-file "$CURL_NETRC"`; do not print the file contents and do not upload it as a CI artifact. With Bearer tokens, you can use `--config` containing a securely provisioned header.

Always verify the server's TLS certificate. If using an internal CA, provide the valid CA via `--cacert /path/to/internal-ca.pem`. Do not use `-k` or `--insecure` to bypass certificate verification in operational procedures; doing so disables endpoint verification and can send credentials to a spoofed server.

If the system uses mutual TLS, pass paths to the protected client certificate and private key via `--cert` and `--key`. Do not put private key contents into commands, documentation, or logs.

## 3. Calling the API and Printing Only the HTTP Status

To avoid printing the response body, use `--output` to write the body to a temporary file with private permissions and `--write-out` to print only the HTTP status code. The example below uses Bash:

```bash
set +x
umask 077
response_file="$(mktemp)"
trap 'rm -f "$response_file"' EXIT

url="https://config.example.internal/order-service/production/config-release-2026.11.0"

if http_status="$(curl \
  --silent \
  --show-error \
  --fail \
  --connect-timeout 5 \
  --max-time 15 \
  --netrc-file "$CURL_NETRC" \
  --header 'Accept: application/json' \
  --output "$response_file" \
  --write-out '%{http_code}' \
  "$url")"; then
  printf 'Config API request succeeded (HTTP %s)\n' "$http_status"
else
  printf 'Config API request failed (HTTP %s)\n' "$http_status" >&2
  exit 1
fi
```

Key points:

- `--silent --show-error` disables the progress meter while still displaying necessary connection errors.
- `--fail` causes `curl` to exit with an error code on HTTP 4xx/5xx; the response body is not printed to the terminal.
- `--output` keeps the response in a file instead of stdout.
- `--write-out '%{http_code}'` outputs only the status code.
- `umask 077` ensures the temporary file is created with restricted permissions on Unix-like systems.
- `trap` deletes the temporary file when the script exits normally or receives a handled signal.

The response file is still sensitive data. Use only protected temporary storage, do not place it in a shared directory, do not attach it to tickets, and do not save it as a CI artifact. Deleting a file does not guarantee physical overwriting on SSDs or snapshots; the processing environment must have appropriate storage policies.

If you also want to verify the content type, you can add `%{content_type}` to `--write-out`, but print only necessary metadata. Avoid printing full response headers unnecessarily because headers can also contain cookies or authentication details.

## 4. Inspecting JSON Without Printing Values

The Environment response typically has a condensed form like:

```json
{
  "name": "order-service",
  "profiles": ["production"],
  "label": "config-release-2026.11.0",
  "version": "a1b2c3d4",
  "propertySources": [
    {
      "name": ".../order-service-production.yml",
      "source": {
        "checkout.timeout": "2s",
        "spring.datasource.password": "REDACTED"
      }
    }
  ]
}
```

Actual responses may contain many property sources and many other fields. Do not use `jq .`, `cat`, `type`, or `Get-Content` to print the entire response when it may contain secrets.

You can use `jq` to validate structure and emit only boolean results:

```bash
# Confirm at least one property source exists
jq -e '(.propertySources | type == "array") and (.propertySources | length > 0)' \
  "$response_file" >/dev/null

# Confirm the required key exists without reading/printing the key's value
if jq -e 'any(.propertySources[]?.source?; has("checkout.timeout"))' \
  "$response_file" >/dev/null; then
  echo "checkout.timeout is present"
else
  echo "checkout.timeout is missing" >&2
  exit 1
fi

# Check only the presence of a secret key, without outputting the secret value
jq -e 'any(.propertySources[]?.source?; has("spring.datasource.password"))' \
  "$response_file" >/dev/null
```

The final check only confirms the key is present. It does not prove the secret has a valid value, is unexpired, or can authenticate. To verify connectivity, use a controlled health check or smoke test without printing or logging credentials.

If you need to check application, profile, and label, compare the non-sensitive metadata fields:

```bash
jq -e '
  .name == "order-service" and
  (.profiles | index("production") != null) and
  .label == "config-release-2026.11.0"
' "$response_file" >/dev/null
```

This snippet returns only an exit code. The pipeline can report whether request metadata is right or wrong without printing property source contents.

## 5. Checking a Non-Sensitive Value Against an Allowlist

Sometimes you need to verify a specific configuration value, such as a feature flag or timeout. Read only keys predefined as non-sensitive and permitted for display.

Example:

```bash
jq -r '
  .propertySources[]?.source? |
  select(has("checkout.timeout")) |
  .["checkout.timeout"]
' "$response_file" | head -n 1
```

Use this only when `checkout.timeout` has been classified as safe to display. Do not apply generic value extraction to arbitrary keys, do not print the entire `source` object, and do not put passwords, tokens, private keys, or personal data in an allowlist.

For automated checks, it is even better to compare against an expected value without printing the actual value:

```bash
if jq -e 'any(.propertySources[]?.source?; .["checkout.timeout"] == "2s")' \
  "$response_file" >/dev/null; then
  echo "checkout.timeout matches expected value"
else
  echo "checkout.timeout differs from expected value" >&2
  exit 1
fi
```

If a value can be represented in multiple JSON types, such as boolean or number, check the exact data type Config Server actually returns. Do not coerce everything to strings if doing so hides schema errors.

## 6. Understanding Responses and HTTP Status Codes

| Status | Common Meaning | Investigation Direction |
|---|---|---|
| `200` | Config Server processed the request successfully | Verify metadata and required property sources |
| `400` | Invalid request or unaccepted parameters | Check URL, application, profile, label, and format |
| `401` | Unauthenticated or invalid credentials | Check identity and authentication mechanism |
| `403` | Authenticated but lacking permission | Check authorization, ACLs, or policies |
| `404` | Resource/configuration not found for request | Check application name, profile, label, and backend path |
| `5xx` | Error on Config Server or dependent backend | Check protected server logs, Git/secret backend, and health |
| Timeout/connection error | Unable to connect or server responded too slowly | Check DNS, network, TLS, timeouts, and availability |

Do not assume `200` means the application is using the right configuration. `200` only tells you the API returned a successful response. Check metadata, property sources, and then verify the client if investigating final runtime values.

Health endpoints like `/actuator/health` can indicate Config Server's status, but do not confirm that a request for a specific application/profile/label will return the right configuration. Check both health and the configuration endpoint when troubleshooting incidents.

## 7. Distinguishing Config Server Responses from Final Client Values

The response from Config Server shows the property sources supplied by the server. At startup, the Config Client can also receive other configuration sources such as local files, environment variables, system properties, and command-line arguments. The final precedence order depends on the Config Data mechanism and active override options.

Therefore, when Config Server returns `checkout.timeout=2s` yet the application behaves as if the timeout were `5s`, inspect the final Environment on the client. An environment variable or launch argument might hold higher precedence than the remote source. Do not solve this by printing all of `/actuator/env`; query narrowly, secure the endpoint, and inspect only necessary metadata or non-sensitive keys.

Actuator `env` and `configprops` endpoints can disclose sensitive configuration. In production, restrict exposure, authentication, and authorization, configure proper masking, and avoid writing their responses to logs or public observability systems.

## 8. Commands and Habits to Avoid

| Habit | Risk | Alternative |
|---|---|---|
| `curl -v` or `--trace` | Can write headers, credentials, and exchanged data into logs | Print only status/content type with `--write-out` |
| `curl -i` | Prints response headers along with body to terminal | Use `--output` for body and output only required metadata |
| `curl ... | tee response.json` | Copies sensitive response to terminal and log files | Write body to a temporary file with restricted permissions |
| `jq . response.json` | Prints all property values | Use `jq -e` for boolean checks or metadata allowlists |
| `curl -u user:password` | Leaks credentials in history or process arguments | Prompt interactively or use a protected credential file |
| Putting tokens in URL/query string | URLs can appear in proxy logs, history, and telemetry | Use Authorization header via a secure credential mechanism |
| `curl -k` | Skips server identity verification | Use a trusted CA via `--cacert` |
| Enabling `set -x` in scripts | Commands after variable expansion can be logged | Disable shell tracing when handling credentials and sensitive responses |
| Uploading response as a CI artifact | Anyone able to download artifacts can read secrets | Keep temp file only within the job and delete after checking |

Do not include tokens, passwords, or response contents in filenames, commit messages, issues, chat, or screenshots. When reporting errors, include only the sanitized endpoint, application/profile/label, HTTP status, and request correlation ID if available.

## 9. Complete Safe Verification Script Example

The following Bash example verifies an application's JSON response. The script prints only status and boolean check results; the response body is kept in a temporary file with restricted permissions and deleted on exit.

```bash
#!/usr/bin/env bash
set -euo pipefail
set +x
umask 077

application="order-service"
profile="production"
label="config-release-2026.11.0"
base_url="https://config.example.internal"
response_file="$(mktemp)"
trap 'rm -f "$response_file"' EXIT

url="${base_url}/${application}/${profile}/${label}"

if http_status="$(curl \
  --silent \
  --show-error \
  --fail \
  --connect-timeout 5 \
  --max-time 15 \
  --netrc-file "$CURL_NETRC" \
  --header 'Accept: application/json' \
  --output "$response_file" \
  --write-out '%{http_code}' \
  "$url")"; then
  printf 'HTTP %s\n' "$http_status"
else
  printf 'Config API request failed (HTTP %s)\n' "$http_status" >&2
  exit 1
fi

jq -e '
  (.propertySources | type == "array") and
  (.propertySources | length > 0) and
  (.name == "order-service") and
  (.profiles | index("production") != null) and
  (.label == "config-release-2026.11.0") and
  any(.propertySources[]?.source?; has("checkout.timeout"))
' "$response_file" >/dev/null

printf 'Config metadata and required property checks passed\n'
```

In CI, `CURL_NETRC` must point to a netrc file provisioned from a secret store and readable only by that job. If using a Bearer token, supply the header through a protected curl config file or the runner's secure credential mechanism. Do not write tokens directly into scripts or command variables that get printed to logs.

The script only proves the API returns JSON with property sources, the right metadata, and the `checkout.timeout` key. It does not check whether the timeout value is business-valid or whether the client applied it. Those checks require separate steps and may only display allowlisted values.

## 10. Checklist Before Sharing Verification Results

Before sending logs or reports to another team, confirm:

- [ ] URLs contain no passwords, tokens, or secret query parameters.
- [ ] HTTPS is used and certificates are verified.
- [ ] Credentials are pulled from protected sources, not written directly into commands.
- [ ] Verbose/trace flags or shell tracing are disabled when handling sensitive data.
- [ ] Response bodies are not printed to the terminal, CI logs, or chat.
- [ ] Temporary response files have restricted access permissions and are cleaned up after verification.
- [ ] Only metadata, key presence, or allowlisted values are checked.
- [ ] Config Server responses are distinguished from the final Client Environment.
- [ ] Actuator endpoints and logs are protected if client-side inspection is needed.

## 11. Learning Outcomes After This Lesson

After this lesson, learners should be able to:

- Identify the right Config Server endpoint by application, profile, and label.
- Call the API with `curl` using appropriate authentication and TLS.
- Output only HTTP status codes and metadata while keeping the response body in protected temporary storage.
- Use `jq` to validate structure, metadata, and key presence without printing secret values.
- Distinguish HTTP errors, authentication errors, authorization errors, backend errors, and timeouts.
- Explain why a Config Server response can differ from the final Environment on the Config Client.
- Recognize risky flags and commands such as `-v`, `-i`, `tee`, `jq .`, `-k`, and `set -x` when handling sensitive configuration.

**Self-Check:** Config Server returns `200` for `order-service/production/config-release-2026.11.0`, yet the team needs to confirm `spring.datasource.password` is present without exposing its value. Propose how to store the response, the command to verify key presence, what information may be written to CI logs, and what additional steps to check if the application still fails to connect to the database.
