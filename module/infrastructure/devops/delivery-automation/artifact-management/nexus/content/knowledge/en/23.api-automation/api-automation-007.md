# Creating or Updating Repositories via API After Inspecting Current State

## Lesson Objectives

A single Nexus Repository instance often hosts many repositories serving different teams and pipelines: Maven hosted for internal releases, Maven proxy for upstreams, npm group for consumers, Docker hosted for approved images, and Raw hosted for release bundles. When dev, staging, and production environments need identical configurations, manual repository creation easily causes drift in names, Blob Stores, remote URLs, member order, deployment policies, or cleanup policies.

Nexus Repository provides a REST API to read and manage repository configurations. Well-designed automation must **read the current state first**, compare it against the desired configuration, create or update only when needed, and verify again after changes. This reduces repetitive work, prevents duplicate repositories, and keeps changes auditable.

This lesson belongs to the **API and Automation** chapter in the module on operating Sonatype Nexus Repository to manage and distribute artifacts in build/release pipelines. After this lesson, you will be able to:

- Locate the exact OpenAPI/Swagger spec from a running Nexus instance.
- Distinguish endpoints for listing repositories, reading full configuration, creating, updating, and deleting.
- Build an idempotent `GET → compare → POST/PUT → GET verify` workflow.
- Create a Maven hosted repository via REST API and understand the difference between `POST` create and `PUT` update.
- Avoid overwriting configuration fields outside the scope managed by automation.
- Handle race conditions, HTTP statuses, timeouts, and ambiguous responses.
- Upload/download components through separate APIs and distinguish them from the repository configuration API.
- Paginate multi-page component/asset listings using `continuationToken`.
- Use health endpoints, audit evidence, and least-privilege service accounts in CI/CD.
- Test drift, rollbacks, and approved destructive operations.

> **Scope:** Nexus Repository 3.x Self-Hosted and current REST API. Endpoints, payloads, privileges, response codes, and features vary by version/edition. Always pull OpenAPI from the instance itself at `/service/rest/swagger.json` or the UI API tab; never copy one format's payload onto another format. Hostnames, repositories, and credentials in examples are fictional.

## 1. Desired State and Idempotency Mindset

Repository management automation should declare a **desired state**: which repositories must exist, format/type, online status, Blob Store, remote URL, member list, write policy, and required settings. The job reads the actual state before deciding what action to take.

An idempotent operation can run repeatedly without causing unintended side effects. If a repository already exists with matching configuration, re-running the job creates no new repository and sends no unnecessary updates. If a repository is missing, the job creates it. If a repository exists but drifts on a field within management scope, the job performs a controlled update and reads back to verify.

~~~mermaid
flowchart TD
    Start["CI / Automation starts"] --> Spec["Load desired repository spec"]
    Spec --> Discover["GET current repository"]
    Discover --> Exists{"Repository exists?"}
    Exists -->|No| Create["POST create"]
    Exists -->|Yes| Compare["Normalize and compare managed fields"]
    Compare --> Same{"Desired state matches?"}
    Same -->|Yes| Noop["No change: idempotent success"]
    Same -->|No| Approve{"Update allowed by policy?"}
    Approve -->|No| Drift["Report drift for review"]
    Approve -->|Yes| Update["PUT update"]
    Create --> Verify["GET full configuration"]
    Update --> Verify
    Verify --> Match{"Postcondition matches?"}
    Match -->|Yes| Done["Record audit evidence"]
    Match -->|No| Fail["Fail job and investigate"]
    Noop --> Done
~~~

### 1.1. Separating Three Kinds of State

| State | Example | How to Handle |
|---|---|---|
| **Desired state** | `maven-internal` must be hosted, online, Blob Store `default`, write policy `allow_once` | Stored in reviewed Git/IaC |
| **Actual state** | Existing repository returned by Nexus API | Read using an authorized identity |
| **Managed fields** | Fields automation is permitted to manage | Compared/updated strictly within scope |

Do not compare raw JSON directly if responses contain read-only fields, metadata, defaults, or fields omitted depending on version. Normalize JSON, select only managed fields, standardize types/casing per schema, and distinguish `null`, empty lists, and omitted fields.

### 1.2. `POST` and `PUT` Have Different Meanings

- `POST /repositories/{format}/{type}` creates a new repository. It is not idempotent; re-running may fail with a conflict because the name already exists.
- `PUT /repositories/{format}/{type}/{repositoryName}` updates an existing repository's configuration. Run `GET` before `PUT` to retrieve the full configuration per schema and preserve out-of-scope fields.
- `GET` reads state without side effects.
- `DELETE` deletes a repository; this is a destructive operation requiring dependency checks and explicit approval.

Sonatype provides generic endpoints alongside format/type-specific endpoints for create/get/update; exact fields differ by format and repository type. (https://help.sonatype.com/en/repositories-api.html)

## 2. Discovering the Exact Nexus Instance's API

### 2.1. OpenAPI Is the Authoritative Schema Source

Nexus publishes its OpenAPI document at:

~~~text
https://nexus.example.org/service/rest/swagger.json
~~~

Swagger UI can be opened from the API tab in Nexus One UI or **Settings → System → API** in Classic UI. Official docs note the API uses the OpenAPI Specification (OAS). Certain APIs work only when the identity holds corresponding privileges. (Sonatype: https://help.sonatype.com/en/automation.html; https://help.sonatype.com/en/api-reference.html)

Before writing automation:

1. Record Nexus version/build and edition.
2. Open the instance's own Swagger/OpenAPI spec.
3. Find endpoints by format and type.
4. Read request schemas, required fields, enums, response codes, and privileges.
5. Test a read request with an appropriate service account.
6. Save the schema/version as a pipeline reference.
7. Never assume endpoints in the latest online docs exist on older Nexus builds.

### 2.2. URL Conventions

API endpoints typically share the prefix:

~~~text
https://nexus.example.org/service/rest/v1/
~~~

| Purpose | Endpoint |
|---|---|
| List repositories user can browse | `GET /service/rest/v1/repositories` |
| Get limited details by name | `GET /service/rest/v1/repositories/{repositoryName}` |
| Get full config by format/type/name | `GET /service/rest/v1/repositories/{format}/{type}/{repositoryName}` |
| Create Maven hosted | `POST /service/rest/v1/repositories/maven/hosted` |
| Read full Maven hosted | `GET /service/rest/v1/repositories/maven/hosted/{repositoryName}` |
| Update Maven hosted | `PUT /service/rest/v1/repositories/maven/hosted/{repositoryName}` |
| Delete repository | `DELETE /service/rest/v1/repositories/{repositoryName}` |

Other formats/types have their own endpoints. For instance, the Maven API uses the `maven` path family, whereas list responses may return the format label `maven2`. Use the exact paths from Swagger rather than synthesizing endpoints by concatenating strings from format labels. (Sonatype: https://help.sonatype.com/en/repositories-api.html)

### 2.3. Listing Repositories Is Not Reading Full Configuration

`GET /service/rest/v1/repositories` returns only repositories the authenticated user has browse permission for; results are unpaginated and format-specific fields are limited. `GET /service/rest/v1/repositorySettings` returns detailed settings for multiple repositories; format/type-specific endpoints return full configuration for a single repository. API scripts must check whether fields exist before accessing them, as proxies have `remoteUrl`, groups have member lists, and format-dependent fields may be absent. (Sonatype: https://help.sonatype.com/en/repositories-api.html)

This impacts idempotency: if a repository does not appear in the generic list, the identity may lack browse permissions or the repository name may be wrong. Never trigger `POST` create automatically just because `GET` list omitted it; use the detail endpoint with the right identity/permissions or handle access errors first.

## 3. Authentication and Permissions for Automation

### 3.1. Use a Dedicated Service Account

Create a service identity for repository management jobs, e.g., `ci-nexus-configurator`. Grant only permissions needed for its duties:

- Read lists/configurations of managed repositories.
- Create repositories of permitted formats/types.
- Update specific repositories per policy.
- Do not grant content upload/delete permissions if the job manages configuration only.
- Do not grant `nx-all` or Security Admin permissions to routine automation.

Separate configuration management identities from artifact publishing identities. If a configuration token leaks, blast radius is smaller when it cannot delete data or publish packages.

### 3.2. Basic Authentication and Tokens

The REST API is protected by your Nexus instance's authentication mechanism. Many Sonatype examples show HTTP Basic; deployments may use user tokens/service credentials or configured auth schemes. Obtain exact details from your instance administrator or security policy.

`curl` example with credentials from a secret store:

~~~bash
export NEXUS_URL="https://nexus.example.org"
export NEXUS_API_USER="ci-nexus-configurator"
export NEXUS_API_TOKEN="INJECT_FROM_CI_SECRET_STORE"

curl --fail --silent --show-error \
  --user "$NEXUS_API_USER:$NEXUS_API_TOKEN" \
  -H "Accept: application/json" \
  "$NEXUS_URL/service/rest/v1/repositories"
~~~

Environment variables are used here for illustration; production pipelines must ensure credentials never enter shell history, process inspection, trace logs, or debug output. Use CI secret stores, masking, and ephemeral runners; never commit tokens to Git or place tokens in URLs/query strings.

### 3.3. Interpreting HTTP Statuses Correctly

| Status | Common Meaning | Action |
|---|---|---|
| `200 OK` | `GET` or `PUT` succeeded with response body | Parse body, verify schema |
| `201 Created` | `POST` resource creation succeeded (endpoint-dependent) | `GET` resource again |
| `204 No Content` | Operation succeeded with no body; common on some upload/delete/update APIs | Verify postcondition via `GET` |
| `400 Bad Request` | Invalid JSON, enum, or field | Compare request schema with Swagger |
| `401 Unauthorized` | Missing/wrong/expired credentials | Check auth/secret |
| `403 Forbidden` | Identity lacks privilege | Check roles and actions |
| `404 Not Found` | Nonexistent resource/route or bad URL | Check endpoint/version/name/encoding |
| `409 Conflict` | Resource already exists or conflicting state | Re-`GET` and compare with desired state |
| `5xx` | Nexus/proxy/server error | Save request ID/logs, controlled retry |

Exact response codes vary by endpoint and version; verify via your instance OpenAPI spec. Do not treat every `409` as a fatal failure: another job may have created the repository concurrently. Ignore the conflict only after re-`GET`ting and confirming the configuration matches.

## 4. Idempotent Workflow: `GET → compare → POST/PUT → verify`

### 4.1. Pre-Creation Preflight

Example Maven hosted desired state:

~~~text
format:       maven
type:         hosted
repository:   maven-internal
blob store:   default
online:       true
write policy: ALLOW_ONCE
layout:       STRICT
version:      MIXED
~~~

This is only a sample desired state. Blob Stores, policies, and format settings must fit your instance and environment.

Verify Nexus is reachable, the API version supports the endpoint, the service account can read config, the Blob Store/policies already exist, the repository name follows conventions, the config is reviewed, and the request body conforms to Swagger.

### 4.2. `GET` by Format/Type/Name

For Maven hosted named `maven-internal`:

~~~bash
curl --silent --show-error \
  --user "$NEXUS_API_USER:$NEXUS_API_TOKEN" \
  -H "Accept: application/json" \
  "$NEXUS_URL/service/rest/v1/repositories/maven/hosted/maven-internal"
~~~

This returns full config matching the Maven hosted schema. If the repository does not exist, the endpoint may return `404`. However, `404` can also result from a wrong path, unsupported route on that version, or reverse proxy rewrite misconfiguration; verify the route in Swagger and permissions before treating `404` as absent.

### 4.3. Absent: `POST` Create

Example Maven hosted request body per Sonatype documentation schema:

~~~json
{
  "name": "maven-internal",
  "online": true,
  "storage": {
    "blobStoreName": "default",
    "strictContentTypeValidation": true,
    "writePolicy": "allow_once"
  },
  "cleanup": {
    "policyNames": []
  },
  "component": {
    "proprietaryComponents": true
  },
  "maven": {
    "versionPolicy": "MIXED",
    "layoutPolicy": "STRICT",
    "contentDisposition": "ATTACHMENT"
  }
}
~~~

Call the endpoint:

~~~bash
curl --fail --show-error \
  --user "$NEXUS_API_USER:$NEXUS_API_TOKEN" \
  -H "Accept: application/json" \
  -H "Content-Type: application/json" \
  -X POST \
  --data-binary @maven-hosted.json \
  "$NEXUS_URL/service/rest/v1/repositories/maven/hosted"
~~~

The Maven hosted payload is illustrative. Each format/type has its own required fields, enums, and nested settings; creating npm/Docker/Raw repositories requires their respective schemas. `writePolicy` accepts case variations in documented examples, while other enums must match the exact values returned by the API. (Sonatype: https://help.sonatype.com/en/repositories-api.html)

### 4.4. Exists and Matches: NO-OP

If the existing repository has all managed fields equal to the desired state, the job logs NO-OP and exits successfully. Do not send a `PUT` on every run.

This reduces side effects, avoids resetting version-specific server-managed/default fields, keeps changelogs focused on meaningful changes, and allows pipelines to run frequently for drift detection.

### 4.5. Exists but Drifted: `PUT` Update

Maven hosted endpoint:

~~~text
PUT /service/rest/v1/repositories/maven/hosted/maven-internal
~~~

Before `PUT`:

1. `GET` current full configuration.
2. Preserve all fields required by the schema.
3. Update only the managed fields inside the object.
4. Strip response metadata/read-only fields if not accepted by the schema.
5. Inspect the normalized JSON diff.
6. Require review/approval if the change affects storage, write policy, online status, or client compatibility.
7. `PUT`, then `GET` again to verify.

`curl` example:

~~~bash
curl --fail --show-error \
  --user "$NEXUS_API_USER:$NEXUS_API_TOKEN" \
  -H "Accept: application/json" \
  -H "Content-Type: application/json" \
  -X PUT \
  --data-binary @maven-hosted-updated.json \
  "$NEXUS_URL/service/rest/v1/repositories/maven/hosted/maven-internal"
~~~

Do not assume `PUT` patches only fields present in the body. Check the endpoint contract. When `PUT` requires full configuration, send the full object merged with current state; if the schema specifies different semantics, follow your version's OpenAPI spec.

### 4.6. Race Conditions When Multiple Jobs Run Concurrently

Two pipelines may both `GET` and observe the repository does not exist. Pipeline A's `POST` succeeds; Pipeline B's `POST` shortly thereafter receives a conflict. Handling:

1. B receives conflict.
2. B re-`GET`s the detailed repository config.
3. B normalizes and compares managed fields with desired state.
4. If matching, B treats it as success/no-op.
5. If different, B reports drift/conflict and stops for review; never blindly overwrite A's changes.

A pipeline concurrency lock keyed by repository name can reduce races, though locks do not replace re-`GET`ting after a conflict.

## 5. Avoiding Overwriting Out-of-Scope Configuration

Repository configs contain many fields: storage, component, format-specific, proxy, group member list, cleanup, and policies. Automation that owns only `online` and `remoteUrl` must not arbitrarily reset unrelated settings.

### 5.1. Managed-Fields Allowlist

~~~yaml
repository: maven-central-proxy
format: maven
type: proxy
managedFields:
  - online
  - proxy.remoteUrl
  - proxy.contentMaxAge
  - proxy.metadataMaxAge
owner: platform-artifact-team
~~~

This is an illustrative internal desired-state file, not a Nexus API payload. The allowlist must be approved by the owner. If nested fields are absent in a response, scripts should distinguish unconfigured values from fields omitted in that version/format.

### 5.2. JSON Merge in Code

~~~text
current = GET repository configuration
desired = load reviewed desired state

for each path in managedFields:
    currentValue = readPath(current, path)
    desiredValue = readPath(desired, path)
    compare using schema-aware normalization

if no managed field differs:
    return NO_OP

updated = deepCopy(current)
for each path in managedFields:
    setPath(updated, path, desired[path])

validate updated against instance OpenAPI schema
show/review diff
PUT updated
verify = GET repository configuration
assert all managed fields == desired
~~~

Never serialize a `GET` response and resend it verbatim if it contains redacted passwords, read-only fields, or structures rejected by `PUT`. Build normalization/merge logic against the pinned endpoint/schema and test on staging.

### 5.3. Drift: Auto-Remediate or Alert Only?

| Drifted Field | Recommended Behavior |
|---|---|
| `online` disabled outside a change | Alert owner; auto-restore only if policy permits |
| Proxy `remoteUrl` changed | Require review because artifact source changed |
| Group `memberNames` differ | Review ordering and permissions before updating |
| `blobStoreName` differs | Stop and involve operator; may impact stored data |
| `writePolicy` widened from immutable to redeploy | Block or require approval |
| `cleanup.policyNames` differs | Review because it can delete artifacts |
| New UI default field after upgrade | Check schema/version; never blindly reset |

## 6. Creating Proxy and Group Repositories

### 6.1. Proxy Repositories

Proxy repositories require a remote URL and format-dependent fields. Maven proxy example:

~~~text
POST /service/rest/v1/repositories/maven/proxy
GET  /service/rest/v1/repositories/maven/proxy/maven-central-proxy
PUT  /service/rest/v1/repositories/maven/proxy/maven-central-proxy
~~~

Maven proxy payloads include `storage`, `proxy`, `negativeCache`, `httpClient`, and Maven format settings per schema. Never use the Maven hosted payload above to create a proxy.

After create/update, re-`GET` and verify `name`, `online`, format/type, `remoteUrl`, Blob Store, cache settings, authentication/TLS, and proxy status where supported.

### 6.2. Group Repositories

Groups hold an ordered list of members. Example:

~~~text
POST /service/rest/v1/repositories/maven/group
GET  /service/rest/v1/repositories/maven/group/maven-public
PUT  /service/rest/v1/repositories/maven/group/maven-public
~~~

When updating `memberNames`, ordering can affect resolution of overlapping coordinates. Before `PUT`, read the current config, identify members to add/remove, and preserve intentional ordering. Never alphabetically sort a member list that encodes priority.

Groups must reference existing members. Automation should create in dependency order:

~~~text
1. Create hosted/proxy members
2. GET and verify each member
3. Create/update group
4. GET group and verify member order
5. Run consumer smoke test through group URL
~~~

### 6.3. Docker Repositories

Docker hosted/proxy/group repositories add connector/HTTP port, repository connector, or routing-specific settings depending on deployment mode and version. Use your instance's Swagger schema; do not apply Maven payloads. API documentation notes Docker repository names must be lowercase when using path-based routing. After creation, verify connector/port, reverse proxy routing, TLS, and Docker client login/pull/push. (Sonatype: https://help.sonatype.com/en/repositories-api.html)

## 7. Uploading Components Is a Different API from Repository Management

The Repository API creates/updates configuration. The Component API uploads package content. Never confuse these two responsibilities.

### 7.1. Component Upload

Generic endpoint:

~~~text
POST /service/rest/v1/components?repository=<repositoryName>
~~~

Requests are typically `multipart/form-data`, with fields depending on repository format. Multi-asset Maven upload example:

~~~bash
curl --fail --show-error \
  --user "$NEXUS_PUBLISH_USER:$NEXUS_PUBLISH_TOKEN" \
  -X POST \
  -F "maven2.groupId=com.example" \
  -F "maven2.artifactId=sample-lib" \
  -F "maven2.version=1.4.0" \
  -F "maven2.asset1=@./target/sample-lib-1.4.0.jar" \
  -F "maven2.asset1.extension=jar" \
  -F "maven2.asset2=@./target/sample-lib-1.4.0.pom" \
  -F "maven2.asset2.extension=pom" \
  "$NEXUS_URL/service/rest/v1/components?repository=maven-releases"
~~~

Sonatype documentation notes the endpoint may return `204 No Content` on success; required fields differ by format. Some formats do not support component uploads this way or use dedicated CLIs/protocols. Verify the Components API and your instance's schema. (https://help.sonatype.com/en/components-api.html)

### 7.2. Raw Uploads and Format-Specific Packages

Raw file uploads can use HTTP `PUT` to the repository path instead of a Maven multipart component form. Each format has its own upload flow—for example, PyPI uses Twine and Cargo uses `cargo publish`. Choose the client/API matching the deployed format.

### 7.3. Idempotency for Artifact Uploads

Component uploads create content and must not be blindly retried after timeouts. Before retrying:

1. Search for the component by repository/coordinates/version.
2. Read asset paths/checksums.
3. Compare against the local artifact.
4. If present with matching checksum, record the upload as successful.
5. If present with a different checksum, block and investigate; never overwrite a release.
6. If absent, retry within bounds and backoff.

Do not assume component uploads are idempotent merely because repository creation automation is idempotent.

## 8. Listing Components/Assets and Pagination

### 8.1. Listing Components

Example endpoint:

~~~text
GET /service/rest/v1/components?repository=maven-central
~~~

Responses include `items` and potentially `continuationToken`. Sonatype documentation states that as of Nexus 3.74.0, the assets/components APIs have a default non-configurable page size of 50. When the token is non-null, send the exact initial query plus `continuationToken`; loop until the token is null. (https://help.sonatype.com/en/pagination.html)

~~~mermaid
flowchart TD
    First["GET list endpoint + original filters"] --> Parse["Parse items and continuationToken"]
    Parse --> Save["Process/store current page"]
    Save --> More{"continuationToken non-null?"}
    More -->|Yes| Next["GET same filters + token"]
    Next --> Parse
    More -->|No| Complete["Pagination complete"]
~~~

### 8.2. Shell Pagination Example

Illustrative pseudocode using `jq` to parse JSON:

~~~bash
next=""
while :; do
  if [ -n "$next" ]; then
    response="$(curl --fail --silent --show-error \
      --user "$NEXUS_API_USER:$NEXUS_API_TOKEN" \
      --get \
      --data-urlencode "repository=maven-central" \
      --data-urlencode "continuationToken=$next" \
      "$NEXUS_URL/service/rest/v1/components")"
  else
    response="$(curl --fail --silent --show-error \
      --user "$NEXUS_API_USER:$NEXUS_API_TOKEN" \
      --get \
      --data-urlencode "repository=maven-central" \
      "$NEXUS_URL/service/rest/v1/components")"
  fi

  printf '%s' "$response" | jq -c '.items[]'
  next="$(printf '%s' "$response" | jq -r '.continuationToken // empty')"
  [ -n "$next" ] || break
done
~~~

This is a shell example. In production jobs, write items to a file/database instead of stdout only; protect tokens, handle `curl`/`jq` errors, and preserve all filters across subsequent pages. The token is an opaque cursor; never fabricate or modify it.

### 8.3. Distinguishing Paginated vs. Non-Paginated Endpoints

Not all endpoints use `continuationToken`. The generic repository list endpoint is documented by Sonatype as unpaginated; assets/components/search APIs paginate depending on the API. Read the exact endpoint's response schema rather than assuming every array requires a token.

## 9. Verifying State After Changes

### 9.1. Re-`GET`ting Repository Configuration

After `POST`/`PUT`, read back the full configuration by exact format/type/name. Compare managed fields against desired state; also check critical fields to ensure nothing changed unintentionally.

Minimum postconditions:

- Repository name/format/type match.
- `online` matches desired status.
- Blob Store matches.
- Hosted write policy matches.
- Proxy remote URL and cache settings match.
- Group member order matches.
- Format-specific settings match.
- No out-of-scope fields were lost or altered.

### 9.2. Health Endpoints

The current Nexus API Reference lists:

~~~text
GET /service/rest/v1/status
GET /service/rest/v1/status/writable
GET /service/rest/v1/status/check
~~~

- `/status`: checks whether the server responds to read requests.
- `/status/writable`: checks whether the server responds to read and write requests.
- `/status/check`: returns system status check results.

Use the endpoint matching your purpose; a writable check does not replace testing a repository endpoint. Passing a general health check does not prove proxy upstreams or publisher roles work. (Sonatype: https://help.sonatype.com/en/api-reference.html)

### 9.3. Consumer Smoke Test

Finally, use a separate consumer identity:

- Maven: resolve a coordinate through the group.
- npm: run `npm view` or install a test package through the registry URL.
- PyPI: run `pip index versions` or install a test package.
- Docker: pull an image by tag/digest.
- Raw: `GET` a file path and verify its checksum.

Reading back with a publisher/admin identity does not prove consumer roles work. Use safe test artifacts/coordinates; avoid uploading or deleting production releases solely for testing.

## 10. URL Handling, Encoding, and Version Changes

Nexus Repository 3.81.0 migrated to Jetty 12 with stricter URL parsing rules; non-compliant requests may receive `404` even if accepted by earlier versions. Sonatype highlights RFC 3986: double quotes in query parameters must be percent-encoded as `%22`; normally send unquoted values, e.g., `repository=maven-releases`. (https://help.sonatype.com/en/automation.html)

Rules:

- URL-encode query/path segments per RFC 3986.
- Do not add unnecessary quotes around parameters.
- Use `--data-urlencode` in `curl` for query data.
- Never concatenate raw user input into URLs.
- Identify the base URL and context path if Nexus sits behind a reverse proxy.
- Do not assume extra slashes or uniform ingress rewrites in API paths.

A `404` after an upgrade may stem from URL encoding/routing rather than repository deletion. Check Swagger, access logs, and the actual request URL.

## 11. Deletes and Destructive Operations

The repository management API has a `DELETE` repository endpoint; the Component API has `DELETE` component ID; repository browse includes folder-tree deletion in the API reference. These are data-impacting operations, not routine drift synchronization mechanisms.

Permit automated deletion only when resources are explicitly declared for retirement/decommissioning, owners confirm no consumers/dependencies remain, a change ticket/approval exists, a backup/recovery plan exists, scripts verify target environment and repository name, dry-run diffs are reviewed, and audit records are saved.

Never apply a rule such as "if a repository is absent from the desired file, delete it immediately." Config files can omit entries due to wrong branches, merge mistakes, or partial scopes.

## 12. IaC Pipeline Design and Change Control

### 12.1. Recommended Workflow

~~~mermaid
flowchart TD
    Git["Reviewed desired state in Git"] --> Validate["Schema and naming validation"]
    Validate --> Plan["Read Nexus current state"]
    Plan --> Diff["Generate normalized diff"]
    Diff --> Review{"Approval required?"}
    Review -->|Yes| Approve["Approved change"]
    Review -->|No| Apply["Apply POST/PUT"]
    Approve --> Apply
    Apply --> Verify["GET and postcondition checks"]
    Verify --> Smoke["Consumer smoke test"]
    Smoke --> Audit["Store plan, diff, API status and evidence"]
    Verify -->|Fail| Stop["Stop and rollback/reconcile"]
    Smoke -->|Fail| Stop
~~~

### 12.2. Plan Before Apply

Automation should run in two phases:

- **Plan:** `GET` actual state, normalize, compare managed fields, display create/update/no-op/drift/destructive changes. No mutations.
- **Apply:** execute only reviewed/approved changes, re-`GET` afterward, and retain evidence.

Plan output should show repository name, format/type, before/after fields, API endpoint/method, owner, environment, and consumer impact.

### 12.3. Controlled Retries

- Retry `GET` with exponential backoff on transient network errors.
- `POST` create timeout: `GET` resource before deciding to `POST` again.
- `PUT` timeout: `GET` full config and compare against desired state before retrying.
- `401`/`403`/`400`: do not retry indefinitely; fix credentials/schema/permissions.
- `409`: re-`GET` to distinguish concurrent creation from true conflicts.
- `5xx`: save request/time/correlation ID, retry within bounds after checking state.

Never blindly retry `POST`/`PUT` without knowing whether the server already committed the change.

## 13. Common Errors and Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `GET` list omits repository | User lacks browse permission or endpoint returns only browsable repos | Check identity/privileges; `GET` by format/type/name |
| `GET` full config returns `404` | Wrong format/type/name, unsupported endpoint, or bad URL encoding | Check instance Swagger and actual URL |
| `POST` create returns `400` | Missing field/bad enum/version schema mismatch | Use Swagger and current schema |
| `POST` create returns `409` | Repository with same name exists or another job just created it | Re-`GET` and compare desired state |
| `PUT` update returns `400` | Missing required fields or read-only/invalid fields sent | `GET` config, merge managed fields, validate schema |
| `PUT` succeeds, but settings reset | `PUT` body omitted out-of-scope fields | Restore config snapshot, fix merge logic |
| `401` | Missing/invalid/expired credentials or wrong scheme | Check secret and auth mechanism |
| `403` | Missing create/read/update/content upload privilege | Assign proper role; separate config admin and publisher |
| Component upload returns `400` | Wrong multipart fields for format or missing asset metadata | Check format's Components API schema |
| Upload times out, outcome unknown | Server may have already received component | Search/list component and compare checksum before retrying |
| `GET` components returns only 50 items | `continuationToken` pagination unhandled | Loop until token is null |
| API query returns `404` after upgrade | URL violates RFC 3986/quote encoding | Use `--data-urlencode`, omit quotes or encode properly |
| Proxy online, but smoke test fails | Routing/remote auth/egress or consumer permissions | Check repo status, outbound logs, consumer identity |
| Wrong repository deleted | Missing allowlist/approval | Halt deletion, recover; add dry-run/approval gates |

### 13.1. Step-by-Step Debugging Order

1. Verify exact method, URL, and query.
2. Check HTTP status and response body.
3. Check Nexus version and Swagger.
4. Check authentication and privileges.
5. Inspect JSON/multipart request payload.
6. `GET` actual state to verify whether mutation committed.
7. Check Nexus logs and audit records.
8. Retry only after confirming the operation is safe.

## 14. Practice Exercises

### Exercise 1 — Idempotent Maven Hosted Creation

Using Nexus staging:

1. `GET maven/hosted/maven-internal`.
2. If `404` on a valid route, `POST` the reviewed payload.
3. If it already exists, compare `name`, `online`, Blob Store, write policy, and Maven format settings.
4. If matching, return NO-OP.
5. If managed fields drifted, merge and `PUT`.
6. Re-`GET` to verify.

Run the pipeline a second time. Expected outcome is NO-OP, with no `POST` sent and no out-of-scope fields modified.

### Exercise 2 — Concurrent Creation Race Condition

Simulate two concurrent jobs creating `maven-internal`. The job receiving a conflict must re-`GET`; if actual state matches, treat as success; if different, halt and report drift.

### Exercise 3 — Group Member Ordering

Create a Maven group combining internal hosted and proxy repos. Add a new member via `PUT` while preserving approved ordering. Verify consumers resolve dependencies through the group and the job does not sort the member list.

### Exercise 4 — Component Pagination

List all components of a repository containing over 50 results. Follow `continuationToken` page by page, record component ID/path/checksum, and confirm no skipped or duplicated pages.

### Exercise 5 — Component Upload Timeout

Upload a test Maven component via the Components API and simulate a dropped connection after the request. Before retrying, look up coordinates/version and compare asset checksums. Classify whether the upload succeeded, is absent, or needs conflict review.

### Exercise 6 — Plan/Apply and Delete Guard

Write a desired state containing create/update/no-op repositories. Add a repository marked for retirement, defaulting to plan-only. Require explicit approval before `DELETE`; demonstrate that removing a repository from the desired-state file does not automatically trigger deletion.

## 15. Acceptance Checklist

- [ ] Recorded Nexus version/edition and used the exact instance's Swagger/OpenAPI.
- [ ] API URL, context path, and reverse proxy rewrites verified.
- [ ] Dedicated service account with least privilege; no `nx-all`/admin for routine pipelines.
- [ ] Secrets pulled from vault/CI secret store, never saved in Git/logs/URLs.
- [ ] Desired state, managed fields, owner, and environment reviewed.
- [ ] `GET` full config before `POST`/`PUT`; never rely solely on generic list.
- [ ] Generic repository list shows only browsable repositories and is unpaginated.
- [ ] `POST` runs only after confirming resource absence; `409` triggers re-`GET`.
- [ ] `PUT` merges full schema/current fields without dropping out-of-scope fields.
- [ ] Read-back verifies postconditions after every mutation.
- [ ] Proxy/group/hosted use dedicated endpoints and schemas.
- [ ] Component uploads use format-appropriate Components API/clients, separate from Repository API.
- [ ] Upload timeouts verify actual component/checksum before retrying.
- [ ] Pagination follows `continuationToken` until `null` with constant filters.
- [ ] URL queries/paths follow RFC 3986 encoding; accounting for Nexus 3.81.0/Jetty 12.
- [ ] Health endpoints used appropriately with consumer smoke tests.
- [ ] `DELETE` guarded by dry-run, owner, approval, and recovery plan.
- [ ] CI stores desired-state commit, normalized diff, API status, read-back, and audit evidence.
- [ ] Negative tests cover `401`/`403`/`400`/`409`/timeouts/drift and pagination.

## Official References

1. [Sonatype — Automation](https://help.sonatype.com/en/automation.html): REST API/OpenAPI, Swagger UI, and URL parsing after Nexus 3.81.0.
2. [Sonatype — Nexus Repository API Reference](https://help.sonatype.com/en/api-reference.html): currently available API endpoints, schemas, and functions.
3. [Sonatype — Repositories API](https://help.sonatype.com/en/repositories-api.html): generic list, full format/type config, creating/getting/updating repositories.
4. [Sonatype — Components API](https://help.sonatype.com/en/components-api.html): listing/getting/uploading/deleting components and format-specific multipart fields.
5. [Sonatype — Pagination](https://help.sonatype.com/en/pagination.html): `continuationToken` and assets/components page size starting in Nexus 3.74.0.