# Writing an Operations Runbook with Secret-Safe Configuration Evidence

A Spring Cloud Configuration system operates reliably only when development and operations teams can answer three questions: where is the application receiving its configuration from, which configuration version is active, and are secrets being used properly without leaking into logs or operational evidence. A solid runbook lets operators verify those questions using shareable data while keeping system secrets intact.

This lab builds an operations runbook for a Spring Boot application using Spring Cloud Config Server, Git as the configuration source, and a secret store or Kubernetes Secret to supply credentials. You will establish pre-/post-change verification steps, verify application/profile/label/revision, check refresh and health, prove secrets are loaded without printing their values, and store a sanitized evidence pack for auditing and incident response.

## 1. Deliverables

Upon completion, the runbook should include:

1. A configuration flow diagram and responsibility boundaries among Config Server, Config Client, and the secret store.
2. Steps to verify the application, profile, label, and revision served by Config Server.
3. How to confirm clients loaded the expected configuration and applied changes.
4. How to confirm secrets exist, originate from the right source, and are successfully used by consumers without displaying plaintext.
5. Rules for collecting logs, metrics, HTTP responses, and metadata under redaction principles.
6. Negative tests to detect secrets appearing in logs, responses, artifacts, or evidence.
7. An evidence pack template suitable for storing in a change record or ticket.
8. A rollback procedure and change-closure checklist.

The runbook must enable on-call operators to work without opening secret files, dumping the entire Spring `Environment`, or copying raw responses containing sensitive configuration values.

## 2. Reference Architecture and Data Boundaries

A typical architecture:

```mermaid
flowchart LR
    G[Git config repository] --> CS[Spring Cloud Config Server]
    CS --> CC[Spring Boot Config Client]
    V[Vault / Secret Manager] --> CC
    K[Kubernetes Secret volume] --> CT[Spring Boot configtree]
    CT --> CC
    B[Message broker] <--> BUS[Spring Cloud Bus]
    BUS --> CC
    CC --> APP[Application beans]
    CC --> OBS[Health / safe diagnostics]
```

The actual flow depends on how secrets are delivered:

- Config Server can serve business configuration from Git.
- Config Client can read Vault itself via Spring Cloud Vault or receive secrets through a separate integration.
- Kubernetes can mount a Secret as files, and Spring Boot reads it via `configtree:`.
- Spring Cloud Bus can emit refresh events so clients re-fetch configuration.

Do not assume Config Server always sees or decrypts every client secret. Document explicitly which path delivers secrets and which component is responsible for authentication.

| Data | Authoritative Source | Permitted Evidence |
|---|---|---|
| Timeouts, retries, feature flags | Git Config Repository | Allowlisted keys, non-sensitive values, label, and commit. |
| Database password | Vault/Secret Manager/Kubernetes Secret | Sanitized secret name, version/rotation metadata, presence status, and connection check result. |
| OAuth client secret | Secret Manager or workload identity | Secret reference, identity/role, and token acquisition outcome; never store tokens. |
| TLS private key | Secret Manager or mounted Secret | Necessary certificate metadata, expiry, and handshake result; never store private keys. |
| Application/profile/label | Deployment and Config Client | Approved application name, profile, label, and revision. |

## 3. Principles for Producing Secret-Safe Evidence

Before collecting evidence, classify data into three tiers:

- **Shareable in change records:** application name, profile, label, commit SHA, timestamp, HTTP status, health status, and test outcomes.
- **Shareable only after sanitization:** property source names, key names, secret paths, namespaces, service accounts, internal hosts, and infrastructure details. These can reveal internal topology or naming conventions.
- **Never recorded in evidence:** passwords, tokens, API keys, private keys, decrypted property values, `Authorization` headers, cookies, raw secret payloads, or full Environment dumps.

Apply these rules:

1. Collect only fields on an approved allowlist.
2. Prefer boolean flags, version metadata, and verification outcomes over secret values.
3. Redact before writing files, posting to tickets, or attaching CI artifacts.
4. Do not rely solely on default Actuator masking; verify sanitization behavior on your running version.
5. Never put secrets in command-line arguments, shell history, URL queries, logs, or metric names.
6. Never use hashes of short or low-entropy passwords/tokens as evidence; hashes can be dictionary-attacked.
7. Store evidence in locations with appropriate access controls and retention policies.

Example of good evidence: "property `spring.datasource.password` is present from source `mounted-secret`; database connection succeeded; no value logged". This proves the flow works without exposing the password.

## 4. Pre-Operation Preparation

The operator needs:

- Permission to read Config Server metadata and call approved health endpoints.
- Pre-provisioned workload identity or authentication mechanism; operators must not copy tokens onto the command line.
- Expected application, profile, label, and revision.
- Change ID, owner, deployment window, and halt conditions.
- Secret reference/version or Kubernetes Secret name approved for internal display.
- Allowlist of property keys permitted in evidence.
- Rollback runbook and known-good configuration artifact/revision.

### Environment Variable and Identity Preflight Table

Populate identifier variables before running commands. They contain only credential-free URLs, resource names, version IDs, or file paths — never passwords, tokens, or private keys.

| Variable | Required At Step | Value to Provide |
|---|---|---|
| `AUTH_CONTEXT` | Any command needing authentication | Name of an approved, pre-authenticated workload identity/mTLS/credential helper context; not a token. |
| `HTTP_AUTH_MODE`, `HTTP_CURL_CONFIG` | Any authenticated HTTP request | Mode `mtls`, `credential-helper`, or `workload-identity`; curl config file generated by an approved mechanism with mode `0600`. |
| `MTLS_CERT_FILE`, `MTLS_KEY_FILE`, `MTLS_CA_FILE` | When `HTTP_AUTH_MODE=mtls` | Paths to certificate, private key, and CA; key file readable only by the operator/service account. |
| `CONFIG_SERVER_URL` | Checking Config Server | HTTPS base URL with no userinfo, query, or token. |
| `CONFIG_LABEL` | Checking revision | Approved branch/tag/label. |
| `CONFIG_REPOSITORY_ID`, `RELEASE_INVENTORY_FILE`, `CONFIG_REPO_CHECKOUT` | Verifying Git revision | Alias supplied by controlled release inventory/pipeline binding, verified inventory file, and read-only checkout; operators do not enter aliases manually. |
| `APP_URL` | Checking client health | Base URL of the client or cohort under check. |
| `POD_NAME`, `NAMESPACE` | Only when checking Kubernetes | Approved Pod and namespace. |
| `VAULT_ADDR`, `VAULT_MOUNT`, `VAULT_PATH`, `VAULT_TOKEN_FILE` | Only when checking Vault KV v2 metadata | Credential-free HTTPS endpoint, classified mount/path, and `0600` file holding a short-lived `metadata-reader` token; never use Config Server's data token for metadata APIs. |
| `APP_NAME`, `APP_PROFILE`, `CLIENT_COHORT` | Refresh/rollback | Target application, profile, and cohort. |
| `SECRET_REF`, `SECRET_ACTIVE_ALIAS` | Secret rollback | Secret reference and alias used by the workload; never the secret value. |
| `FAULTY_VERSION`, `KNOWN_GOOD_VERSION` | Secret rollback | Faulty version ID and verified good version; `KNOWN_GOOD_VERSION` is used only when compromise is not suspected. |
| `SECRET_COMPROMISED` | Secret rollback | Must be the exact literal `true` or `false`; any other value must abort before any rollback action. |
| `SECRET_ALIAS_SUPPORTED`, `SECRET_REISSUE_POLICY` | Secret rollback | `SECRET_ALIAS_SUPPORTED` must also be the exact literal `true` or `false`; policy for issuing new credentials on rotate-forward. |

Example pre-flight variable check before operating:

```bash
: "${AUTH_CONTEXT:?Activate the approved workload identity or mTLS context first}"
: "${HTTP_AUTH_MODE:?Set mtls, credential-helper, or workload-identity}"
: "${HTTP_CURL_CONFIG:?Set the protected curl config generated by the approved auth context}"
: "${CONFIG_SERVER_URL:?Set the HTTPS Config Server base URL}"
: "${CONFIG_LABEL:?Set the approved configuration label}"
: "${APP_URL:?Set the client base URL}"
: "${APP_NAME:?Set the application name used for the authenticated probe}"
: "${APP_PROFILE:?Set the active application profile}"
approved-http-auth render-curl-config --context "$AUTH_CONTEXT" \
  --mode "$HTTP_AUTH_MODE" --audience "$CONFIG_SERVER_URL" \
  --output "$HTTP_CURL_CONFIG"
test -r "$HTTP_CURL_CONFIG" || { echo "HTTP auth config is not readable" >&2; exit 2; }
test "$(stat -c '%a' "$HTTP_CURL_CONFIG")" = "600" || {
  echo "HTTP auth config must have mode 0600" >&2
  exit 2
}
case "$HTTP_AUTH_MODE" in
  mtls)
    : "${MTLS_CERT_FILE:?Set the mTLS client certificate path}"
    : "${MTLS_KEY_FILE:?Set the mTLS private key path}"
    : "${MTLS_CA_FILE:?Set the trusted CA path}"
    test -r "$MTLS_CERT_FILE" && test -r "$MTLS_KEY_FILE" && test -r "$MTLS_CA_FILE" \
      || { echo "mTLS certificate/key/CA file is not readable" >&2; exit 2; }
    test "$(stat -c '%a' "$MTLS_KEY_FILE")" = "600" \
      || { echo "mTLS private key must have mode 0600" >&2; exit 2; }
    openssl x509 -in "$MTLS_CERT_FILE" -noout -checkend 0 >/dev/null
    ;;
  credential-helper|workload-identity)
    # The approved helper writes a short-lived Authorization header to HTTP_CURL_CONFIG.
    # Never print that file; curl reads it directly from the protected path.
    ;;
  *)
    echo "Unsupported HTTP_AUTH_MODE" >&2
    exit 2
    ;;
esac
case "$CONFIG_SERVER_URL" in
  *://*@*|*\?*|*#*) echo "CONFIG_SERVER_URL must not contain credentials, query, or fragment" >&2; exit 2 ;;
esac
HTTP_AUTH_STATUS="$(curl --config "$HTTP_CURL_CONFIG" --silent --show-error \
  --output /dev/null --write-out '%{http_code}' \
  "$CONFIG_SERVER_URL/$APP_NAME/$APP_PROFILE/$CONFIG_LABEL")"
test "$HTTP_AUTH_STATUS" = "200" || {
  echo "Approved HTTP auth context failed (status $HTTP_AUTH_STATUS)" >&2
  exit 1
}
printf 'Approved HTTP auth context: PASS\n'
```

`approved-http-auth` is an organization-supplied wrapper; replace it with the helper approved in your deployment environment. Its contract is to bind `AUTH_CONTEXT` to audience `CONFIG_SERVER_URL`, write a `0600` curl config file, and never print tokens/credentials to stdout or logs. With mTLS, `HTTP_CURL_CONFIG` holds `cert`, `key`, and `cacert` directives pointing to the three checked files above. With `credential-helper`/`workload-identity`, the helper generates this file with a short-lived authentication header; never create, read, print, or attach the file manually. For instance, an mTLS file contains only cert/key/CA paths; a file generated by a workload identity helper may contain a short-lived `Authorization` header that must never be displayed. Every authenticated HTTP request must use `curl --config "$HTTP_CURL_CONFIG"`; the probe above queries the Config API directly and logs only the status without printing the Environment body. Deliberately unauthenticated negative tests (`AUTH-01`) omit `--config`. Never place bearer tokens, Basic passwords, or private-key contents in command lines, URLs, or echoed shell variables.

Do not run commands with `set -x`, `bash -x`, uncontrolled PowerShell transcription, or HTTP client debug logging while handling secrets. Those modes can record commands, headers, and payloads.

When HTTP authentication is needed, use workload identity, mTLS, or an organization-managed credential helper. Avoid passing tokens directly in URLs or command-line arguments since they can surface in shell history, process listings, or tool logs.

## 5. Record the Pre-Change Baseline

Before refreshing or rolling out, record baseline metadata:

| Field | Example | Purpose |
|---|---|---|
| Change ID | `CHG-2026-0421` | Ties evidence to an approved change. |
| Application | `orders-service` | Identifies the client. |
| Profile | `prod` | Identifies the configuration environment. |
| Label | `release-stable` | Identifies the Git/backend selector. |
| Repository identity | `config-repo-prod` (approved alias) | Identifies the Git repository without recording raw remote URLs. |
| Revision | Full Git object ID (40 hex chars for SHA-1 or 64 for SHA-256) | Identifies the exact commit; never use abbreviated SHAs as authoritative evidence. |
| Config Server | Sanitized alias | Records the logical endpoint without sensitive hostnames. |
| Client cohort | `orders-prod-canary` | Identifies the instance group being checked. |
| Timestamp | UTC ISO-8601 | Compares before and after the change. |
| Operator | Internal user/team ID | Establishes accountability. |

Do not include secret values in the baseline. If you must identify a credential version, use the version ID issued by the secret manager or a rotation timestamp, never plaintext or self-computed hashes.

## 6. Inspect Config Server Without Printing Property Values

Config Server's Environment API returns `application`, `profiles`, `label`, `version`, and property sources. Raw responses may contain secrets or sensitive values; therefore, never run `curl` directly to print the full JSON to a terminal or paste raw responses into tickets.

A safer approach is piping the response through a filter that outputs only metadata and a list of permitted non-sensitive keys:

```bash
: "${CONFIG_REPOSITORY_ID:?Must be injected by the controlled release pipeline}"
: "${RELEASE_INVENTORY_FILE:?Set the authenticated release inventory file}"
: "${CONFIG_REPO_CHECKOUT:?Set the read-only release checkout path}"
test -r "$RELEASE_INVENTORY_FILE" || { echo "Release inventory is not readable" >&2; exit 2; }
INVENTORY_REPOSITORY_ID="$(jq -er '.repositoryId' "$RELEASE_INVENTORY_FILE")"
INVENTORY_CANONICAL_URI="$(jq -er '.canonicalUri' "$RELEASE_INVENTORY_FILE")"
test "$CONFIG_REPOSITORY_ID" = "$INVENTORY_REPOSITORY_ID" || {
  echo "Repository ID does not match controlled release inventory" >&2
  exit 1
}
ACTUAL_CANONICAL_URI="$(git -C "$CONFIG_REPO_CHECKOUT" remote get-url origin)"
case "$ACTUAL_CANONICAL_URI" in
  *://*@*|*\?*|*#*) echo "Checkout remote must not embed credentials or query data" >&2; exit 2 ;;
esac
test "$ACTUAL_CANONICAL_URI" = "$INVENTORY_CANONICAL_URI" || {
  echo "Checkout origin does not match controlled release inventory" >&2
  exit 1
}

curl --fail --silent --show-error \
  --config "$HTTP_CURL_CONFIG" \
  "$CONFIG_SERVER_URL/orders-service/prod/$CONFIG_LABEL" \
  | jq -e --arg repository "$CONFIG_REPOSITORY_ID" '{
      application: .name,
      profiles: .profiles,
      label: .label,
      repositoryId: $repository,
      version: .version,
      propertySources: [
        .propertySources[]? | {
          category: (
            (.name // "") as $source
            | if ($source | test("vault"; "i")) then "vault"
              elif ($source | test("config.?tree|mounted.?secret"; "i")) then "mounted-secret"
              elif ($source | test("\\.git|git"; "i")) then "git-config"
              elif ($source | test("config.?server"; "i")) then "config-server"
              else "other-approved"
              end
          ),
          approvedKeys: ((.source // {} | keys) |
            map(select(. == "app.payment.timeout" or
                       . == "logging.level.root")))
        }
      ]
    }'
```

This command outputs only metadata, the approved repository alias, source categories, and allowlisted key names; it does not print raw `propertySources[].name` or property values. `CONFIG_REPOSITORY_ID` must be injected by the controlled release inventory/pipeline binding, never typed manually by an operator. The release pipeline must verify the inventory's signature/provenance before supplying `RELEASE_INVENTORY_FILE`; never accept operator-created or edited files. The script compares the alias against the verified inventory, then compares the checkout's canonical remote against the inventory's canonical URI without printing the URI. Run in an authenticated environment using `curl --config "$HTTP_CURL_CONFIG"`; never add tokens to the URL or command line.

For Git backends, compare the returned `version` against the full object ID from the release pipeline's read-only checkout. The command below prints only the repository alias and full commit ID:

```bash
: "${CONFIG_REPOSITORY_ID:?Set the approved repository alias}"
: "${CONFIG_REPO_CHECKOUT:?Set the read-only release checkout path}"
SERVER_VERSION="$(curl --fail --silent --show-error \
  --config "$HTTP_CURL_CONFIG" \
  "$CONFIG_SERVER_URL/orders-service/prod/$CONFIG_LABEL" | jq -er '.version')"
FULL_GIT_OBJECT_ID="$(git -C "$CONFIG_REPO_CHECKOUT" \
  rev-parse --verify "${CONFIG_LABEL}^{commit}")"
case "$FULL_GIT_OBJECT_ID" in
  *[!0-9a-f]*|'') echo "Invalid full Git object ID" >&2; exit 2 ;;
esac
case "${#FULL_GIT_OBJECT_ID}" in
  40|64) ;;
  *) echo "Expected a full SHA-1 or SHA-256 object ID" >&2; exit 2 ;;
esac
if [ "$SERVER_VERSION" != "$FULL_GIT_OBJECT_ID" ]; then
  echo "Config Server revision does not match the release checkout" >&2
  exit 1
fi
printf 'repository_id=%s\nfull_git_object_id=%s\n' \
  "$CONFIG_REPOSITORY_ID" "$FULL_GIT_OBJECT_ID"
```

Store the `repositoryId` + full Git object ID pair as authoritative revision evidence. The checkout must be a read-only clone that has fetched the target label; for annotated tags, `^{commit}` resolves to the tagged commit. If the repository uses the SHA-256 object format, the full ID is 64 characters; SHA-1 is 40 characters. Never truncate IDs in manifests or evidence. For non-Git backends, use that backend's own version identifier instead of a Git object ID.

If `jq` or a filter fails, do not fall back to printing the raw response "just to look". Stop, fix the filter in a test environment with dummy data, and re-run. HTTP `4xx`/`5xx` errors should likewise be recorded by status and correlation ID; never attach unsanitized error bodies.

### Metadata to Confirm

- `application` matches the client.
- `profiles` matches the running profile.
- `label` matches the branch/tag/commit selector.
- `version` matches the full Git object ID in the approved repository identity; never use abbreviated SHAs as authoritative evidence.
- Property source list matches the expected layout.
- Required non-sensitive keys are present in the expected sources.

Do not use a key's presence in the response as proof that beans applied it. That proves only that Config Server served the data.

## 7. Verify Clients Loaded the Expected Configuration

Verify on the client side in two layers:

1. **Configuration loading:** the client starts cleanly, selects the right application/profile/label, and fetches the right revision.
2. **Configuration application:** the Environment or target beans received the new values; if a property requires a restart, new instances were created and became ready.

You can use Actuator `health` to confirm overall status:

```bash
curl --fail --silent --show-error --config "$HTTP_CURL_CONFIG" \
  "$APP_URL/actuator/health" \
  | jq -e '{status: .status}'
```

Output only `status`; do not print full component details if they include hostnames, usernames, endpoints, or sensitive metadata. Health `UP` is a necessary signal, though it does not prove the right configuration revision is active.

For critical configuration, provide safe application-level diagnostics returning only:

- Loaded application/profile/label or config revision.
- Whether the property key exists.
- The configuration source category providing the key, such as `config-server`, `vault`, or `mounted-secret`.
- Consumer check outcomes, such as a successful database connection.

Diagnostics must never return property values, full secret paths if paths are sensitive, tokens, credentials, or raw `PropertySource` objects.

## 8. Verify Secret Sources Without Reading Secrets

To verify secrets are distributed properly, check metadata and consumer behavior:

| Mechanism | Safe Evidence |
|---|---|
| Vault | Auth method/role alias, sanitized secret version or lease metadata, renewal status, and consumer result. |
| Kubernetes Secret volume | Approved Secret object name, Pod volume reference, file exists/is readable, and consumer succeeds. |
| `configtree:` | Property exists in Environment, source category is mounted secret, and bean binding succeeds; never read/print the value. |
| Spring Cloud Kubernetes API | Application identity, sanitized namespace/resource name, RBAC check, and property binding outcome. |
| Secret Manager API | Secret version ID, access audit event, and consumer health; never store response payloads. |

### Vault KV v2: Check Version Metadata Without Reading Data

Before any metadata command, run the preflight below in the same shell. It validates `VAULT_ADDR`, `VAULT_MOUNT`, `VAULT_PATH`, and the token file, permits only HTTPS (or the local Vault dev listener), loads the `metadata-reader` identity from a `0600` file, and validates the token using a projection containing no token ID or value:

```bash
vault_metadata_preflight() {
  : "${VAULT_ADDR:?Set the Vault HTTPS address}"
  : "${VAULT_MOUNT:?Set the KV v2 mount name}"
  : "${VAULT_PATH:?Set the secret path whose metadata is required}"
  : "${VAULT_TOKEN_FILE:?Set the protected metadata-reader token file}"
  case "$VAULT_ADDR" in
    https://*|http://127.0.0.1:8200) ;;
    *) echo "Vault must use HTTPS except for the local dev listener" >&2; return 2 ;;
  esac
  case "$VAULT_ADDR" in
    *://*@*|*\?*|*#*) echo "VAULT_ADDR must not contain credentials, query, or fragment" >&2; return 2 ;;
  esac
  test -r "$VAULT_TOKEN_FILE" || { echo "Vault token file is not readable" >&2; return 2; }
  test "$(stat -c '%a' "$VAULT_TOKEN_FILE")" = "600" || {
    echo "Vault token file must have mode 0600" >&2
    return 2
  }
  export VAULT_ADDR
  export VAULT_TOKEN="$(< "$VAULT_TOKEN_FILE")"
  vault token lookup -format=json | jq -e '
    .data as $token |
    {
      authenticated: ($token.id != null),
      metadataReader: (($token.policies // []) | index("metadata-reader") != null),
      rootPolicy: (($token.policies // []) | index("root") != null),
      ttlSeconds: $token.ttl,
      renewable: $token.renewable
    } |
    select(.authenticated and .metadataReader and (.rootPolicy | not))
  ' >/dev/null || { echo "Vault metadata auth check failed" >&2; return 1; }
  printf 'Vault metadata auth context: PASS\n'
}

vault_metadata_preflight
```

The auth check prints only PASS/FAIL status; it never prints the token ID, token value, or raw lookup response. The token file must belong to an approved `metadata-reader` identity with a short TTL; never use Config Server's data token or a dev/root token for metadata APIs. After changing `VAULT_ADDR`/`MOUNT`/`PATH` or the token file, re-run preflight.

For KV v2, use the metadata endpoint to verify the current version and version states. The command below never calls `vault kv get` and outputs only allowlisted metadata fields:

```bash
vault_metadata_preflight
vault kv metadata get -format=json -mount="$VAULT_MOUNT" "$VAULT_PATH" \
  | jq -e '{
      currentVersion: .data.current_version,
      oldestVersion: .data.oldest_version,
      versions: ((.data.versions // {}) | with_entries(
        .value |= {
          created_time,
          deletion_time,
          destroyed
        }
      ))
    }'
```

Never pass Vault tokens on the command line. Never add `custom_metadata` or secret data to the projection unless classified safe. KV v2 versions are not leases: for dynamic secrets with leases, use your platform's approved lifecycle runbook to check TTL/renewable state via a metadata-only API; never put lease IDs or secret values into the terminal or evidence.

For Kubernetes, you can confirm the Pod is ready and the secret file exists without printing its contents:

```bash
kubectl get pod "$POD_NAME" -n "$NAMESPACE" \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{" ready="}{.ready}{"\n"}{end}'

kubectl exec -n "$NAMESPACE" "$POD_NAME" -- \
  sh -c 'test -s /run/secrets/spring.datasource.password && printf "secret_file_present=true\n"'
```

The second command outputs only whether the file exists and is non-empty. It does not prove the value is valid; the database connection check in the next section confirms the consumer can use the credential.

### Declare `configtree` and Mount Secrets into a Pod

With Spring Boot, import the secret directory via Config Data. Filenames inside the directory become property keys; for example, `/run/secrets/spring.datasource.password` supplies the `spring.datasource.password` property:

```yaml
spring:
  config:
    import: "configtree:/run/secrets/"
```

The Secret object `orders-db-credentials` must already be provisioned in the same namespace by External Secrets Operator, a Secrets Store integration, or an approved secret manager workflow. The object has a key named `spring.datasource.password`; the manifest below maps only that key and contains no secret value:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: orders-service
spec:
  containers:
    - name: orders-service
      volumeMounts:
        - name: db-credentials
          mountPath: /run/secrets
          readOnly: true
  volumes:
    - name: db-credentials
      secret:
        secretName: orders-db-credentials
        items:
          - key: spring.datasource.password
            path: spring.datasource.password
```

Mapping `key` to `path` preserves the exact property name read by `configtree:`. Never create Secrets with `kubectl create secret --from-literal` in shared terminals because values can leak into shell history or process arguments; let a secret controller or secure pipeline provision the object. Restrict RBAC read access to Secrets, mount read-only, and verify file permissions against container UID/GID.

Never use `kubectl get secret -o yaml`, `kubectl get secret -o json`, `kubectl describe secret`, or `cat /run/secrets/...` as evidence. Those operations can display or leak unnecessary metadata or values.

## 9. Prove Secrets Are Successfully Used by Consumers

A secret may exist yet be wrong, expired, or lack permissions. Instead of printing the value, test an operation requiring the credential:

- Database: the pool opens a connection and a health query such as `SELECT 1` succeeds.
- Broker: the client authenticates and runs a side-effect-free health check.
- OAuth2: the workload acquires an access token and calls a permission-check endpoint; never log the token.
- TLS: handshake and hostname verification succeed; store only required certificate metadata, never private keys.
- External API: a least-privilege probe request succeeds; response is filtered.

Example database evidence:

```json
{
  "consumer": "orders-datasource",
  "credentialSource": "vault-secret-reference",
  "credentialVersion": "version-42",
  "connectionCheck": "PASS",
  "queryCheck": "SELECT_1_PASS",
  "credentialValueRecorded": false
}
```

The JSON values are illustrative metadata. Never record passwords, JDBC URLs with embedded credentials, usernames if policy requires hiding them, or exceptions containing connection strings. For OAuth, never save access tokens or refresh tokens to prove authentication succeeded.

## 10. Verify Refresh and Rollout

After changing Git config or a secret reference, classify the property type:

| Change Type | Action |
|---|---|
| Runtime property supporting rebinding | Refresh the client or send a scoped Spring Cloud Bus event. |
| `@RefreshScope` bean | Refresh the target and verify subsequent calls use the new configuration. |
| Startup-only property | Roll out/restart instances to reinitialize beans/resources. |
| Container environment variable | Create a new Pod/container to pick up the new value. |
| Secret volume/configtree | Verify volume propagation, then use a supported reload mechanism or restart; file changes do not automatically update the Environment. |

When using Spring Cloud Bus, record evidence of:

- Event ID/correlation ID if available.
- Sanitized destination/Bus ID.
- Publish timestamp and number of target clients confirming processing.
- Revision after refresh.
- Health and consumer checks after refresh.

An HTTP success response from `busrefresh` proves only that the event was accepted/emitted by the endpoint. It does not prove every client received and applied it. Monitor each cohort and wait for asynchronous confirmation.

## 11. Safe Diagnostics Inside the Application

If the runbook needs to know where a property came from, build an allowlisted diagnostic instead of exposing Actuator `env` in full.

Pseudocode Java example (illustrates logic only, not standalone compilable code):

```java
record ConfigEvidence(
    boolean propertyPresent,
    String sourceCategory
) {}

ConfigEvidence inspectSecretProperty(Environment environment) {
    String key = "spring.datasource.password";

    String category = StreamSupport.stream(
            ((ConfigurableEnvironment) environment)
                .getPropertySources().spliterator(), false)
        .filter(source -> source.containsProperty(key))
        .map(source -> classifyToApprovedCategory(source.getName()))
        .findFirst()
        .orElse("missing");

    return new ConfigEvidence(environment.containsProperty(key), category);
}
```

`classifyToApprovedCategory` is a hypothetical helper in the pseudocode; in real implementations, it must map internal source names to an approved label such as `config-server`, `vault`, or `mounted-secret`. Never return raw source names if they contain sensitive paths, tenants, or namespaces. Never call `environment.getProperty(key)` in diagnostics just to print it; the goal is verifying presence and origin, not exposing values.

Place diagnostic endpoints behind authentication/authorization, expose them only on the management network, and audit every access. Unless there is a clear operational need, prefer internal tests/metrics over adding new endpoints.

## 12. Do Not Use Actuator `env`/`configprops` as an Evidence Dump

Actuator `env` and `configprops` are useful for debugging, yet their responses can contain source names, origins, values, or sensitive metadata. Sanitization/masking behavior varies across Spring Boot versions and `show-values`/sanitization settings.

Operational rules:

- Never expose `env` or `configprops` publicly.
- If you must use them, access them only over a controlled management channel and extract only the required keys.
- Verify redaction on the exact running version before taking screenshots or saving responses.
- Never assume `******` proves real values are masked across all nested structures.
- Never paste raw responses into tickets, chat, CI logs, or observability platforms.
- Delete/purge evidence that accidentally captured a secret per incident policy and rotate potentially exposed credentials.

## 13. Negative Testing: Secrets Must Not Appear in Logs or Artifacts

A secret-protection process must also test what must never happen. In an isolated test environment, create a dummy canary secret — never a production credential. Run the application and inspect every boundary capable of storing or emitting data: application logs; raw HTTP and Actuator responses; exception messages/stack traces; diagnostics/reports; CI artifacts; terminal transcripts; distributed trace attributes; metric names/labels; and the evidence pack. Confirm the canary does not appear in any shareable output.

Pseudocode JUnit example (fixtures and capture helpers are test-harness placeholders, not standalone compilable code):

```java
@Test
void secretCanaryIsNotWrittenToOperationalOutputs() {
    String canary = testSecretFixture.value();

    String logs = capturedApplicationLogs();
    String httpAndActuatorResponses = capturedHttpAndActuatorResponses();
    String exceptionOutput = capturedExceptionMessagesAndStackTraces();
    String diagnostics = serializedSafeDiagnostics();
    String evidence = generatedEvidenceDocument();
    String ciArtifacts = collectedCiArtifacts();
    String terminalTranscripts = capturedTerminalTranscripts();
    String traceAndMetricLabels = exportedTraceAttributesAndMetricLabels();

    assertFalse(logs.contains(canary));
    assertFalse(httpAndActuatorResponses.contains(canary));
    assertFalse(exceptionOutput.contains(canary));
    assertFalse(diagnostics.contains(canary));
    assertFalse(evidence.contains(canary));
    assertFalse(ciArtifacts.contains(canary));
    assertFalse(terminalTranscripts.contains(canary));
    assertFalse(traceAndMetricLabels.contains(canary));
}
```

Tests must never print `canary` in assertion messages or on failure. Output only `PASS/FAIL` and the test case ID. The canary secret exists only inside the test fixture and must be deleted after the test.

In addition to the canary test, run a secret scanner across diffs, log bundles, and the evidence directory in redacted mode. The pipeline should publish only scan status, finding counts, and security references; never print matched values or secret-bearing lines into CI logs.

## 14. Evidence Pack: What to Keep and What to Exclude

An evidence pack can be structured as follows:

```text
evidence-CHG-2026-0421/
├── change-metadata.json
├── config-server-metadata.json
├── client-health.json
├── secret-provenance.json
├── refresh-result.json
├── regression-summary.json
├── redaction-scan-summary.json
└── operator-approval.txt
```

These are suggested filenames; generate only the artifacts required by internal process. Never save raw Config Server Environment responses, Secret YAML, Actuator dumps, `Authorization` headers, tokens, private keys, or unsanitized shell transcripts.

### Sample Consolidated Evidence

```json
{
  "changeId": "CHG-2026-0421",
  "application": "orders-service",
  "profiles": ["prod"],
  "label": "release-stable",
  "repositoryId": "config-repo-prod",
  "configRevision": "4b7f2b6d7b0e9c1a2f3d4e5f60718293a4b5c6d7",
  "configServerCheck": "PASS",
  "clientFetchCheck": "PASS",
  "approvedPropertyChecks": [
    {
      "key": "app.payment.timeout",
      "value": "3s",
      "sensitive": false
    }
  ],
  "secretChecks": [
    {
      "property": "spring.datasource.password",
      "sourceCategory": "mounted-secret",
      "present": true,
      "consumerConnection": "PASS",
      "valueRecorded": false
    }
  ],
  "refreshCheck": "PASS",
  "applicationHealth": "UP",
  "secretLeakScan": "PASS",
  "operatorApproval": "team-platform",
  "timestamp": "2026-11-27T10:30:00Z"
}
```

Include only approved non-sensitive values in `approvedPropertyChecks`. If a key, source category, or revision could reveal internal details, apply sanitization per organizational data classification rules. The JSON sample contains no passwords/tokens and uses no secret hashes.

## 15. Sample Runbook for a Production Configuration Change

Example: changing the payment client timeout and verifying database secret rotation in the same change window. If the two tasks are operationally unrelated, separate them into two change records so root cause is clear during rollback.

### Pre-Change

1. Confirm change record, owner, reviewer, and deployment window.
2. Record current application, profile, label, and revision.
3. Verify Config Server health and Environment metadata using safe filters.
4. Record current client health, config revision, and consumer checks.
5. Verify current secret reference/version using sanitized metadata.
6. Confirm the evidence directory contains no raw files or old transcripts.

### Configuration Release

1. Merge the reviewed PR into the branch/tag per release policy.
2. Record the commit SHA and release label.
3. Confirm Config Server returns the expected application/profile/label/revision.
4. Verify non-sensitive keys on the allowlist are present with expected values.
5. Never download or save sensitive property values in evidence.

### Secret Release

1. Create/rotate the secret in the secret manager per approved procedure.
2. Record the secret version ID or rotation event ID — never the value.
3. Verify workload identity/RBAC or volume references.
4. Verify file/property presence without reading contents.
5. Run the consumer check, such as a successful database connection.
6. Revoke the old credential only after all replicas have switched to the new version and shown successful usage evidence.

### Apply and Verify

1. Choose refresh, Bus refresh, or restart based on property type.
2. Execute on the canary/first cohort when the change has broad scope.
3. Confirm each client receives the expected revision.
4. Check health, error rate, latency, and consumer operations.
5. Run a secret leak scan on sanitized logs/evidence.
6. Expand rollout once acceptance criteria are met.

### Close the Change

1. Archive the redacted evidence pack in an approved location.
2. Record approver, timestamp, commit, label, and client cohort.
3. Confirm no secrets exist in artifacts, tickets, or shared logs.
4. Close the change record or document blockers/rollback explicitly.

## 16. Rollback Plan

Rollback must restore both configuration and client authentication capability:

1. Halt the rollout and preserve the current revision for investigation.
2. Point Config Server to the known-good commit/tag or create a revert commit.
3. Confirm Environment metadata returns the rollback revision.
4. Issue refresh or restart depending on property type.
5. If a secret was rotated, keep the old credential during the overlap window until rolled-back clients authenticate successfully.
6. Never restore an old secret if compromise is suspected; in that case trigger incident response and rotate to a fresh secret.
7. Verify client health, consumer checks, and revision after rollback.
8. Save rollback evidence without plaintext secrets.

Never force-push to rewrite production config history. Never revoke old credentials solely because a candidate was deployed; wait until all target clients are confirmed. For irreversible changes, evaluate rolling forward while keeping blast radius small.

### Rolling Back Label-Pinned Config Clients

A Config Client can pin an explicit label via `spring.cloud.config.label` or `SPRING_CLOUD_CONFIG_LABEL`. Reverting branch `main` or changing `spring.cloud.config.server.git.default-label` does not change a client's pinned label; that client continues requesting the old tag/commit until its own deployment is updated.

1. List each application/cohort and identify whether its label comes from a manifest, Helm values, ConfigMap, or environment variable.
2. Select a known-good immutable tag or full commit ID in the right repository; never move or overwrite existing tags.
3. Update the label in each cohort's deployment source. For example:

   ```yaml
   env:
     - name: SPRING_CLOUD_CONFIG_LABEL
       value: "release-stable-previous"
   ```

4. Rolling-restart/roll out clients so Config Data import reads the new label at startup. Use refresh instead of restart only if your client version and label injection method support reloading labels; never assume `/actuator/refresh` changes the selector used during bootstrap.
5. After clients boot with the new label, refresh runtime properties if needed and supported.
6. For each cohort, inspect Config Server's response by application/profile/label, cross-check repository identity + full Git object ID, and verify every client instance reports the expected release ID and passes consumer checks.
7. Conclude rollback only when every target cohort is verified; document any offline or unconverged instances.

If clients do not pin a label and rely on the server's default label, reverting the branch/default-label may suffice to switch the selector on the next fetch. You must still verify actual requests and revisions on every client; never infer from server config alone.

### Provider-Neutral Secret Rollback/Reissue Interface

Secret providers lack a universal rollback API. To let the runbook use one workflow across Vault, cloud secret managers, or Kubernetes Secret sync systems, the organization should provide internal adapters `ops-secret`, `ops-config`, and `ops-consumer`. These are standardized organizational operational interfaces, not built-in commands from Spring or every provider. Adapters accept only secret references/version IDs, execute actions inside the provider, and return only metadata/status; they must never print secret values.

| Adapter Command | Required Contract |
|---|---|
| `ops-secret auth check` | Confirms `AUTH_CONTEXT` is valid; returns status only. |
| `ops-secret version verify` | Confirms version exists, is usable, and is not revoked; returns metadata only. |
| `ops-secret alias set` | Atomically switches alias to a known-good version without printing values. |
| `ops-secret version restore` | If the provider lacks aliases, copies the good version server-side into a new current version and updates the adapter-managed current pointer/alias; never prints values or rewrites history. |
| `ops-secret version reissue` | Issues a new credential per policy/issuer and activates the alias; returns only the version ID. |
| `ops-secret version revoke` / `retire` | Revokes on compromise or retires a faulty version after all consumers transition. |
| `ops-secret alias show` | Returns only the version ID currently targeted by the alias. |
| `ops-config refresh` | Refreshes/restarts the specified application/profile/cohort per deployment runbook. |
| `ops-consumer verify` | Tests connection/authentication using the workload's active secret; returns only PASS/FAIL and metadata. |

Set the identifier variables from the preflight table above. Run in a shell without tracing enabled; adapters must obtain authority from `AUTH_CONTEXT`/workload identity, never accepting tokens or secret values as arguments:

```bash
set -euo pipefail
: "${AUTH_CONTEXT:?}"
: "${SECRET_REF:?}"
: "${SECRET_ACTIVE_ALIAS:?}"
: "${FAULTY_VERSION:?}"
: "${SECRET_COMPROMISED:?Set true or false}"
: "${APP_NAME:?}"
: "${APP_PROFILE:?}"
: "${CLIENT_COHORT:?}"

# Fail closed before authentication, refresh, restore, reissue or revoke.
case "${SECRET_COMPROMISED-}" in
  true|false) ;;
  *)
    echo "SECRET_COMPROMISED must be exactly true or false; aborting" >&2
    exit 2
    ;;
esac
ops-secret auth check --context "$AUTH_CONTEXT" --quiet

if [ "$SECRET_COMPROMISED" = "true" ]; then
  : "${SECRET_REISSUE_POLICY:?Set the approved reissue policy}"
  ops-secret version reissue --context "$AUTH_CONTEXT" \
    --ref "$SECRET_REF" --policy "$SECRET_REISSUE_POLICY" \
    --activate-alias "$SECRET_ACTIVE_ALIAS" --quiet
  TARGET_VERSION="$(ops-secret alias show --context "$AUTH_CONTEXT" \
    --ref "$SECRET_REF" --alias "$SECRET_ACTIVE_ALIAS" --field version)"
  # Rotate forward: do not restore or reactivate a possibly compromised version.
  ops-secret version revoke --context "$AUTH_CONTEXT" \
    --ref "$SECRET_REF" --version "$FAULTY_VERSION" --quiet
else
  case "${SECRET_ALIAS_SUPPORTED-}" in
    true|false) ;;
    *)
      echo "SECRET_ALIAS_SUPPORTED must be exactly true or false; aborting" >&2
      exit 2
      ;;
  esac
  : "${KNOWN_GOOD_VERSION:?Set the previously verified version ID}"
  ops-secret version verify --context "$AUTH_CONTEXT" \
    --ref "$SECRET_REF" --version "$KNOWN_GOOD_VERSION" --usable --quiet
  if [ "$SECRET_ALIAS_SUPPORTED" = "true" ]; then
    ops-secret alias set --context "$AUTH_CONTEXT" --ref "$SECRET_REF" \
      --alias "$SECRET_ACTIVE_ALIAS" --version "$KNOWN_GOOD_VERSION" --atomic
  else
    ops-secret version restore --context "$AUTH_CONTEXT" --ref "$SECRET_REF" \
      --source-version "$KNOWN_GOOD_VERSION" --create-new-current --quiet
  fi
  TARGET_VERSION="$(ops-secret alias show --context "$AUTH_CONTEXT" \
    --ref "$SECRET_REF" --alias "$SECRET_ACTIVE_ALIAS" --field version)"
fi

ops-config refresh --context "$AUTH_CONTEXT" --application "$APP_NAME" \
  --profile "$APP_PROFILE" --cohort "$CLIENT_COHORT" --wait-for-convergence
ops-consumer verify --context "$AUTH_CONTEXT" --application "$APP_NAME" \
  --cohort "$CLIENT_COHORT" --secret-ref "$SECRET_REF" \
  --expected-version "$TARGET_VERSION" --quiet

if [ "$SECRET_COMPROMISED" = "false" ]; then
  # Retire the faulty version only after every target consumer passed verification.
  ops-secret version retire --context "$AUTH_CONTEXT" \
    --ref "$SECRET_REF" --version "$FAULTY_VERSION" --quiet
fi
```

For a faulty version without suspected compromise, the workflow switches the alias back to the good version or creates a new current version from the good version, refreshes the cohort, verifies consumers, and only then retires the faulty version. If secret exposure is suspected, skip the restore branch: issue a new credential, switch the alias, revoke the suspected credential per incident policy, refresh clients, and verify connectivity. Early revocation may disrupt instances that have not yet transitioned; during a compromise incident, prioritize containment and follow the incident commander's decision rather than keeping a risky credential active for overlap.

If your organization does not yet have adapters implementing this contract, stop at preparation and use the approved runbook/provider CLI; never improvise vendor commands or copy secrets through a terminal. Record old/new version IDs, alias, cohort, consumer result, and timestamp — never the secret value.

## 17. Storing, Sharing, and Handling Evidence

Evidence can still reveal topology, application names, namespaces, repositories, or secret paths even without plaintext. Therefore:

- Assign a classification and owner to the evidence pack.
- Store it in an access-controlled change management/audit system.
- Share links with least-privilege access; never send files in public channels.
- Enforce retention and deletion policies.
- Inspect files before uploading, especially screenshots, terminal transcripts, and raw JSON.
- If a secret is discovered, stop sharing immediately, revoke access, purge the artifact, and rotate the credential per incident policy.

Never screenshot a terminal where an earlier command could have printed a token or secret. When visual evidence is needed, open a clean terminal containing only filtered output.

## 18. Operations Checklist

### Pre-Operation

- [ ] Change ID, owner, reviewer, and rollback plan exist.
- [ ] Application/profile/label/revision are identified.
- [ ] Authoritative source for each property group is identified.
- [ ] Authentication uses an approved identity/credential helper.
- [ ] Shell tracing and debug payloads are disabled.

### When Verifying Configuration

- [ ] Config Server response is filtered to metadata/allowlisted keys only.
- [ ] Client fetched the expected revision.
- [ ] Property source precedence is correct.
- [ ] Refresh/restart choice matches the property's lifecycle.
- [ ] Health and consumer checks pass.

### When Verifying Secrets

- [ ] Secret reference/version is verified without reading the value.
- [ ] Workload identity/RBAC is properly scoped.
- [ ] Secret file/property is present when using mounts/`configtree`.
- [ ] Consumer authenticates successfully.
- [ ] No plaintext appears in logs, responses, tickets, or evidence.
- [ ] Rotation revokes the old credential only after transition completes.

### Before Closing the Change

- [ ] Evidence pack contains only approved fields.
- [ ] Secret leak scan passes and only the summary is saved.
- [ ] Commit, label, revision, cohort, and timestamp are recorded.
- [ ] Rollback/recovery status is clearly documented.
- [ ] Evidence is stored in the proper location with proper retention.

## 19. Common Errors and Remedies

| Symptom | Possible Cause | Remediation |
|---|---|---|
| Config Server returns the right revision but the application uses old values | Client has not refreshed/restarted or another source has higher precedence. | Check Environment/source order and consumer lifecycle. |
| Health is `UP` yet database connection fails | Incorrect/expired secret, network issue, or datasource not recreated. | Check secret version metadata, connectivity, and restart/rebind behavior. |
| Secret file exists yet consumer fails authentication | Empty file, wrong format, permissions, or revoked credential. | Inspect metadata/consumer result only; rotate or remount per runbook. |
| Secret appears in Actuator response | Sanitization not enabled or does not cover that source. | Stop sharing response, lock down endpoint, and test redaction. |
| Evidence JSON contains sensitive fields | Allowlist filter too broad or raw response was saved. | Remove from sharing channels and regenerate evidence from filtered metadata. |
| Bus endpoint returns success yet client stays unchanged | Asynchronous event not delivered yet or client fetch failed. | Track individual Bus IDs, revisions, and client health. |
| Secret scanner reports a finding | Real secret, test fixture, or false positive. | Handle in a security channel; never paste findings containing matched values into tickets. |
| Config rolled back yet connections still fail | Client has not applied the old revision or old credential is no longer valid. | Verify revision, restart/reload, and check credential policy. |

## 20. Summary

- The runbook must identify authoritative sources, application/profile/label/revision, and accountable owners.
- Config Server evidence should contain only metadata and allowlisted keys; never print raw Environment responses.
- Verify secrets via source category, version metadata, file presence, and consumer operations rather than reading or hashing plaintext.
- `configtree:`, Vault, Kubernetes Secrets, and Spring Cloud Config are distinct delivery paths; the runbook must document the actual path used.
- A refresh event does not prove every bean or client applied the update; verify per cohort and distinguish refresh from restart.
- Actuator `env`/`configprops`, logs, terminal transcripts, and CI artifacts can all leak data if left unfiltered.
- Use canary secrets in isolated tests for negative testing; publish only PASS/FAIL, never the canary itself.
- Evidence packs require redaction, access control, retention, and links to change IDs/commits/revisions.
- Rollbacks must restore both configuration revisions and authentication capability, maintaining credential overlap when safe to do so.
