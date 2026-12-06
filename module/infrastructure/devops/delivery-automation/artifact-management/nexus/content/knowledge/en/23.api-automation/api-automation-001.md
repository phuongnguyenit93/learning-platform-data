# Looking Up OpenAPI and Swagger for Your Exact Running Nexus Version

## 1. Objectives and Scope

Nexus Repository provides a REST API to manage repositories, query components/assets, control tasks, check status, and integrate with CI/CD. The API can change depending on version, edition, and deployment. Therefore, operators must look up the **OpenAPI/Swagger specification of the exact running instance** before writing automation.

This lesson belongs to the **API and Automation** chapter and focuses on **looking up OpenAPI and Swagger for the exact running Nexus version**. It covers identifying the version/build, downloading the OpenAPI spec from runtime, using Swagger UI, comparing against the online API Reference, reading operations/schemas/security, checking permissions, calling APIs safely, handling pagination/asynchronous tasks, and testing compatibility.

After this lesson, you will be able to identify the exact version/edition/deployment; open Swagger UI; download the runtime OpenAPI JSON; read paths, methods, parameters, request/response schemas, and security; distinguish new or unlicensed endpoints; determine required permissions before calling; use read-only curl commands; and handle pagination, timeouts, retries, and async tasks.

> **Documentation benchmark:** November 30, 2026. The online Sonatype API Reference may update faster than your organization's self-hosted Nexus deployment. The OpenAPI spec downloaded from the instance itself is the primary reference when coding against that instance.

## 2. Three API Documentation Sources and When to Use Them

| Source | Location | Used For |
|---|---|---|
| **Instance runtime OpenAPI** | /service/rest/swagger.json on the public Nexus URL | Viewing operations/schemas actually exposed by the instance build |
| **Built-in Swagger UI** | Nexus UI → API (One UI) or Settings → System → API (Classic UI) | Browsing endpoints, inspecting schemas, and testing interactive requests |
| **Online Sonatype API Reference** | [help.sonatype.com/en/api-reference.html](https://help.sonatype.com/en/api-reference.html) | General lookup, API descriptions, and new endpoints |

Sonatype confirms that the official REST API uses the **OpenAPI Specification (OAS)**. The spec file can be downloaded from any Nexus instance at `/service/rest/swagger.json` and does not require any privilege. Swagger UI is bundled with Nexus; the `nx-settings-read` privilege is required to access the API page. All APIs may appear on the page, but only operations that the principal has permission to run can actually be executed. [Sonatype Automation](https://help.sonatype.com/en/automation.html)

### 2.1. Why Not Rely Solely on Online Documentation?

The online API Reference page typically describes the latest version—for example, content currently displayed for Nexus Repository 3.96.3-01. An enterprise instance may run an older build, a different edition, or may not have been upgraded yet. In that case, new endpoints might not exist yet, schemas might lack fields or use different field names, request/response models may differ, or endpoints may only be available under licensed entitlements or differ by deployment permissions.

Use the runtime spec to see what the instance actually exposes; use the API Reference/release notes to understand semantics and migration details. Never copy a latest endpoint into production automation without verifying it against the target instance.

### 2.2. API Reference, Swagger, and OpenAPI

- **OpenAPI** is the API description format: paths, operations, parameters, schemas, responses, and security.
- **Swagger** is the name of the tooling/ecosystem; Swagger UI is the interactive interface that reads OpenAPI and sends requests.
- **API Reference** is human-readable documentation presenting operations and schemas.

## 3. Identifying the Exact Nexus Version, Edition, and Deployment

Before looking up APIs, record the full version/build from About/System Information, edition/license or Cloud subscription, deployment model (self-hosted single node, HA, or Cloud), public Base URL/context path/backend node, and the authentication mechanism permitted for automation.

Example inventory:

| Field | Sample Value |
|---|---|
| Version/build | Nexus Repository 3.96.x-01 |
| Edition | Pro |
| Deployment | Self-hosted HA |
| Public URL | https://repo.example.com/nexus/ |
| Context path | /nexus |
| Spec URL | https://repo.example.com/nexus/service/rest/swagger.json |
| Auth | Service account + issued credential/token |

Do not treat this sample table as your actual system version. Each environment (dev/staging/prod) needs its own inventory; even with the same hostname, different context paths or reverse proxy rewrites can result in different Spec URLs.

## 4. Opening Swagger UI in Nexus

### 4.1. Nexus One UI

According to Sonatype documentation, Swagger UI is opened from the **API** tab in the main navigation of Nexus One UI.

### 4.2. Classic UI

Path:

~~~text
Settings → System → API
~~~

The `nx-settings-read` privilege is required to access the page. This privilege grants read access to multiple UI views; current documentation notes there is no separate setting that allows viewing only the API view without opening the other corresponding views. Therefore, do not grant `nx-settings-read` indiscriminately to developers who only want to read a single endpoint.

### 4.3. Why Does Swagger UI Display Endpoints While "Try it out" Fails?

Swagger UI can list APIs and sample requests, but a request only executes when the current user is authorized to use that endpoint. This illustrates the distinction between **API discovery** and **authorization**:

- Seeing an operation does not mean having permission to call it.
- The public spec does not carry credentials.
- Swagger UI sends requests using the browser/session security context.
- `401` usually relates to authentication; `403` usually relates to privileges; some endpoints may return `404` when the path/build does not match.

## 5. Downloading the OpenAPI Spec from the Instance Itself

Standard path according to the Automation documentation:

~~~text
https://<nexus-public-host>[:port][/context-path]/service/rest/swagger.json
~~~

The spec download endpoint does not require privileges according to Sonatype documentation. If a reverse proxy alters the context path, use the public context path that clients actually call.

### 5.1. Downloading with curl

~~~bash
curl --fail --silent --show-error --dump-header nexus-openapi.headers --output nexus-openapi.json "https://repo.example.com/service/rest/swagger.json"
~~~

If Nexus is hosted under `/nexus`, update the URL to:

~~~bash
curl --fail --silent --show-error --output nexus-openapi.json "https://repo.example.com/nexus/service/rest/swagger.json"
~~~

### 5.2. Downloading the Spec with Verification

~~~bash
curl --fail --silent --show-error --retry 2 --connect-timeout 10 --max-time 60 --output nexus-openapi.json "https://repo.example.com/service/rest/swagger.json"
jq -e 'has("openapi") or has("swagger")' nexus-openapi.json
~~~

The `jq` command only verifies that the file contains a spec-identifying field; this is not yet full schema validation. If the command environment lacks `jq`, use an OpenAPI validator in the pipeline or an appropriate viewer.

### 5.3. Recording Checksum and Provenance

When saving the spec as input for a generator or code review, record the instance URL/context path (without secrets), version/build/edition, download timestamp, SHA-256 checksum, the person/job that downloaded it, and the purpose.

~~~bash
sha256sum nexus-openapi.json
~~~

While the spec does not contain sensitive credential data, it can still expose the API surface and internal endpoints depending on configuration. Store it according to organizational policy; do not automatically publish this file to a public repository.

## 6. Reading the OpenAPI Structure

An OpenAPI document typically contains these main sections:

| Component | Meaning | What to Inspect |
|---|---|---|
| openapi | OpenAPI Specification version | OAS 3.x or Swagger 2.0 |
| info | Title/version/description | API document version |
| servers | Described Base URL | Whether it reflects the public URL or a placeholder |
| paths | API paths and HTTP methods | Actual endpoints |
| parameters | Path/query/header/cookie inputs | Name, type, required, encoding |
| requestBody | Outgoing payload | Content-Type, schema |
| responses | Status codes and response bodies | Success/error contract |
| components.schemas | Reusable data models | Required fields, enums, nested objects |
| components.securitySchemes | Described auth mechanisms | Basic/Bearer/other depending on build |
| tags | Operation groups | Repository, security, task, status… |

### 6.1. Path and HTTP Method

The same path can have multiple methods with very different impacts. For example:

~~~text
GET    /service/rest/v1/repositories
POST   /service/rest/v1/repositories/maven/hosted
GET    /service/rest/v1/repositories/{repositoryName}
PUT    /service/rest/v1/repositories/{repositoryName}
DELETE /service/rest/v1/repositories/{repositoryName}
~~~

Never infer the method solely from the resource name. Read the operation description and responses. `DELETE` repository has a major impact; `GET` repository is read-only. A `POST` endpoint can create resources, trigger tasks, or upload files, so never assume `POST` is safe by default.

### 6.2. Path, Query, and Header Parameters

- **Path parameter:** identifies a resource in the URL, e.g., `repositoryName`.
- **Query parameter:** filters, sorting, continuation tokens, or options.
- **Header parameter:** content negotiation, conditional requests, or custom behavior.
- **Required:** marks mandatory inputs; omitting them can cause `400` or `404`.

Avoid concatenating query strings manually if values contain spaces, quotes, slashes, plus signs, or Unicode. Use the HTTP library's URL encoder to encode exactly once.

### 6.3. Request Body and Content-Type

Carefully inspect `requestBody.content`:

- `application/json`: JSON payload matching the schema.
- `multipart/form-data`: upload fields and binary files.
- `application/octet-stream`: raw bytes if declared by the endpoint.
- `application/x-www-form-urlencoded`: form fields if supported.

Do not copy a payload from a similar endpoint and guess fields. Use the exact operation schema from the runtime spec and check examples in Swagger UI.

### 6.4. Responses and Error Contract

Inspect responses for at least:

- `2xx`: success; may return an object, page, task ID, or empty body.
- `400`: invalid request/schema/parameter.
- `401`: missing or invalid credentials.
- `403`: principal lacks sufficient permissions.
- `404`: path/resource does not exist or the server does not expose the endpoint.
- `409`: conflicting resource state if defined by the operation.
- `5xx`: server/upstream error; inspect logs and retry policy.

Do not assume every endpoint uses all of the statuses above. The instance's OpenAPI spec is the concrete contract.

## 7. Browsing Endpoints by Functional Group

The API Reference typically groups endpoints by tags. Common groups in Nexus Repository 3 include:

| Group | Example Tasks |
|---|---|
| Status | Health checks, writable/readiness checks |
| Repositories | List/get/create/update/delete, invalidate cache |
| Components | List/get/upload/delete component |
| Assets | List/get/download/delete asset |
| Search | Search components/assets/versions |
| Tasks | List/get/create/run/stop task |
| Security | Users, roles, privileges, realms, LDAP/SAML/OIDC depending on build |
| Blob stores | List/get/create/update/quota |
| Cleanup policies | List/create/update/delete policy |
| Content selectors | List/create/update/delete selector |
| Routing rules | List/create/update/delete rules |
| Configuration | Export/import instance configuration depending on API/edition |

These are reference groups, not a guarantee that every endpoint exists in every version/edition. Check `paths` in the `swagger.json` downloaded from the target instance.

### 7.1. Status Endpoints

The current API Reference lists the following health endpoints:

~~~text
GET /service/rest/v1/status
GET /service/rest/v1/status/writable
GET /service/rest/v1/status/check
GET /service/rest/beta/status/check/cluster
GET /service/rest/beta/status/check/{nodeId}
~~~

Meanings:

- `status`: checks whether the server responds to read requests.
- `status/writable`: checks whether the server responds to read and write requests.
- `status/check`: returns system status check results.
- `beta/status/check/cluster`: checks cluster status in supported deployments.

Use the endpoint appropriate for your liveness/readiness purpose and build; do not configure a load balancer to continuously hit the write check endpoint unnecessarily.

## 8. Determining Permissions and Authentication per Operation

Swagger UI does not replace Nexus RBAC. Before building automation, create a table:

| Operation | Principal | Minimum Permission | Impact |
|---|---|---|---|
| GET status | Monitoring account | Corresponding read status | Low |
| GET repositories | Auditor/operator | Repository/system read per endpoint | Low |
| GET components/assets | Consumer/auditor | Read/browse repository scope | Low |
| POST upload component | CI publisher | Add/write on specific Hosted repo | Creates artifacts |
| POST run task | Task operator | Protected task/action permission | Can modify large amounts of data |
| DELETE component | Artifact operator | Delete on repository/component scope | Destructive |
| PUT security roles | Security administrator | Role/security administration | Very high |
| DELETE repository | Nexus administrator | Repository administration/delete | Very high |

Do not grant `nx-admin` just to make a single API call work. Create a service account with the minimum required role; test denied operations to ensure the scope is no broader than necessary.

### 8.1. Authentication

Depending on the instance/format, the REST API may use Basic authentication, user tokens, or another configured method. Check `securitySchemes` in the spec and the Authentication/User Tokens documentation; do not guess Bearer/Basic headers.

Example using Basic credentials from environment variables:

~~~bash
curl --fail --silent --show-error --user "$NEXUS_API_USER:$NEXUS_API_PASSWORD" -H "Accept: application/json" "https://repo.example.com/service/rest/v1/repositories"
~~~

If using tokens, follow the exact credential format required by Nexus and the client. Never place secrets in source code, URL queries, shell script literals, or logs. On CI, mask secrets and restrict which jobs/environments can access them.

### 8.2. Authorization

An operation appearing in the spec can still return `403`. Check the actual principal, authentication realm/token, direct and group/external-mapped roles, repository/application privileges, content selectors, and resource scope.

On `401`, check credentials/authentication first. On `403`, check effective permissions. Never alter roles/realms to work around URL or schema errors.

## 9. Read-Only API Call Examples

### 9.1. Listing Repositories

~~~bash
curl --fail --silent --show-error --user "$NEXUS_READ_USER:$NEXUS_READ_PASSWORD" -H "Accept: application/json" "https://repo.example.com/service/rest/v1/repositories"
~~~

Check `name`, `format`, `type`, `online`, and `URL` against the runtime response schema. Do not assume every field is present in every version.

### 9.2. Checking Status

~~~bash
curl --fail --silent --show-error -H "Accept: application/json" "https://repo.example.com/service/rest/v1/status"
~~~

Even if an endpoint does not require auth in a deployment, still consider WAF/proxy policies. Do not enable broad anonymous access just for monitoring.

### 9.3. Searching Assets/Components

The Search API has multiple endpoints and filters. Read the operation in the spec before constructing queries; query parameter names, pagination, and response schemas can vary across endpoints/versions.

Example of a properly encoded URL query:

~~~bash
curl --get --fail --silent --show-error --user "$NEXUS_READ_USER:$NEXUS_READ_PASSWORD" --data-urlencode "repository=maven-releases" --data-urlencode "group=com.acme" --data-urlencode "name=service-api" "https://repo.example.com/service/rest/v1/search"
~~~

Do not add quotes around values unless required by the API. Use `--data-urlencode` to avoid special-character issues.

## 10. Pagination and Continuation Tokens

Many collection APIs use page/continuation tokens. Never fetch a single page and assume the list is complete.

~~~mermaid
flowchart TD
    A["Call API with filter and page size"] --> B["Receive items + continuationToken"]
    B --> C["Save/process current page"]
    C --> D{"Does token still exist?"}
    D -->|Yes| E["Call next page with token"]
    E --> B
    D -->|No| F["Finish and record count"]
~~~

Pseudocode example:

~~~python
token = None
while True:
    page = get_page(continuation_token=token)
    process(page["items"])
    token = page.get("continuationToken")
    if not token:
        break
~~~

This is a conceptual pattern, not a field name universal to every API. Some endpoints use `continuationToken`, while others use a different paging model. Check the response schema of the exact operation.

When iterating pages, keep filters/sorting constant; do not modify or decode tokens; save checkpoints to resume; deduplicate by asset/component ID; cap page count/duration and log progress; and handle expired tokens according to the API's documented behavior.

## 11. Task API and Asynchronous Operations

Some operations do not complete immediately within the HTTP response; they create or schedule a task. Current task management APIs include:

~~~text
GET  /service/rest/v1/tasks
GET  /service/rest/v1/tasks/{id}
POST /service/rest/v1/tasks
POST /service/rest/v1/tasks/{id}/run
POST /service/rest/v1/tasks/{id}/stop
PUT  /service/rest/v1/tasks/{taskId}
DELETE /service/rest/v1/tasks/{id}
GET  /service/rest/v1/tasks/templates
GET  /service/rest/v1/tasks/templates/{typeId}
~~~

These paths are examples from the API Reference; the runtime spec determines which operations are available on an instance. Creating a task and running a task are two separate steps in certain workflows.

### 11.1. Polling Tasks

1. Send the request to create/run the task.
2. Save the task ID from the response.
3. `GET` task details by ID.
4. Check status and `lastRun`/result.
5. Poll with backoff intervals.
6. Set a bounded timeout; report an error if the task fails or hangs.

Do not call `run` repeatedly every few milliseconds; this creates load and can trigger duplicate task executions. Read the task status schema in the runtime OpenAPI spec.

### 11.2. Safe Retries

- Retrying `GET` is generally safer than retrying mutations, though timeouts and rate limits still apply.
- For `POST`/`PUT`/`DELETE`, determine idempotency and server state before retrying.
- If a client times out after `POST` create, the resource may already have been created; query/list first before sending another `POST`.
- For deletes, verify the resource and owner before retrying.
- Never blindly retry `401`/`403`/`400`; fix credentials, privileges, or the request.

## 12. URL Compatibility and Parser Changes

Starting with Nexus Repository **3.81.0**, the runtime switched to Jetty 12, applying stricter URL parsing. Sonatype notes that malformed requests may receive `404` even if they worked in older versions.

Per RFC 3986:

- Double quotes in query parameters must be percent-encoded as `%22`.
- If the value is `repository=maven-releases`, do not add quotes.
- If quotes are needed, send `%22maven-releases%22`.
- Use the client's URL encoder instead of manual query string concatenation.

Examples:

~~~text
?repository=maven-releases
?repository=%22maven-releases%22
~~~

Do not double-encode `%` into `%25` by encoding twice. Check raw requests in client logs if `404` errors appear after an upgrade.

## 13. Beta Endpoints, Staging API, and Tagging API

### 13.1. Beta Endpoints

Sonatype currently states explicitly that APIs under `beta` paths are **fully supported and safe for production use**. Some compatible newer versions provide aliases for new functionality without changing published endpoints. Even so, only use a beta endpoint when it exists in the runtime spec; read the schema and migration notes; test version compatibility; and do not assume "beta" means unsupported or that every beta endpoint exists in every build.

### 13.2. Staging API

The Staging API moves artifacts between repositories using API calls from CI/CD after quality checks. You can build a workflow of build → scan → approve → stage/promote so unverified artifacts are not exposed to consumers.

Before using it, verify the staging feature/edition, endpoints, source/target repository compatibility, and operator permissions. Staging operations can change artifact location and visibility; test in a canary environment.

### 13.3. Tagging API

The Tagging API attaches descriptive metadata to components to track artifact groups across development, testing, deployment, and cleanup. Tags can store JSON custom attributes as supported by the API.

Use tags to attach release IDs, build IDs, owners, or lifecycle states under a consistent convention. Tag metadata does not replace checksums, signatures, provenance, or immutable versions.

## 14. Script API and Groovy

Nexus provides a Script API for custom tasks written in Groovy when the REST API/UI does not cover a use case. However, Sonatype notes that the **Groovy scripting engine is disabled by default** to improve security.

Do not enable the scripting engine simply to avoid reading OpenAPI or to perform actions that already have a REST endpoint. Before enabling it, define the use case; review the code and execution permissions; use short scripts with input validation; restrict who can upload/update/run scripts; test on staging; and audit usage.

Prefer REST APIs with explicit contracts to reduce custom code and attack surface.

## 15. Generating Client Code from OpenAPI

OpenAPI can serve as input to a client generator, though you do not always want to generate a client for the entire Nexus API.

Workflow:

1. Download the spec from the exact target instance.
2. Record version/build/edition and checksum.
3. Filter the required operations or generate the full client and expose an internal wrapper.
4. Review naming, nullability, enums, and the pagination model.
5. Verify auth support and TLS verification in the generated client.
6. Write an adapter/wrapper to stabilize the behavior your application needs.
7. Test against a staging instance on the same version.
8. When upgrading Nexus, download the new spec, diff the contract, and run regression tests.

Generated code does not bypass authorization; the client still uses an authorized principal/role. Never embed credentials in generated source code.

### 15.1. Diffing Specs Between Two Versions

Store snapshots:

~~~text
openapi/
  nexus-3.95.0-pro.json
  nexus-3.96.0-pro.json
  CHANGELOG.md
~~~

When upgrading, compare added or removed paths/HTTP methods, parameter required/optional/type/enum/default changes, request bodies, response/status codes, security schemes, and deprecation notes.

Classify changes as **breaking**, **additive**, or **behavioral**. Adding optional fields is usually lower risk than changing required fields or semantics. Still test in practice because OpenAPI cannot describe all runtime behavior or authorization rules.

## 16. API Automation Security and Operational Guardrails

- Use HTTPS; keep certificate verification enabled.
- Use dedicated service accounts for each automation purpose.
- Grant privileges scoped to the exact repository/operation.
- Retrieve secrets from a CI secret manager; never log `Authorization` headers.
- Set connect/read timeouts and response size limits.
- Implement retry/backoff for transient errors; never blindly retry mutations.
- Record correlation IDs/request timestamps if supported by the server/proxy.
- Separate read-only monitoring from mutation/admin workflows.
- Include dry-run or preflight checks for destructive operations.
- Define rate limits/concurrency caps to avoid overloading Nexus.
- Log audit details, owner, release/build ID, and outcome.

### 16.1. Read-Only Smoke Tests

Before issuing mutations, run read-only `GET` checks:

~~~bash
curl --fail --silent --show-error --user "$NEXUS_AUDIT_USER:$NEXUS_AUDIT_PASSWORD" "https://repo.example.com/service/rest/v1/status"
curl --fail --silent --show-error --user "$NEXUS_AUDIT_USER:$NEXUS_AUDIT_PASSWORD" "https://repo.example.com/service/rest/v1/repositories"
~~~

If read-only requests fail, do not proceed with `POST`/`PUT`/`DELETE`. Verify endpoint, network, auth, and privileges first.

## 17. Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Swagger UI does not appear | Wrong UI/menu, context path, or missing `nx-settings-read` | Use the right One/Classic UI menu; check privileges |
| `/service/rest/swagger.json` returns 404 | Wrong host/context path/rewrite or request does not reach Nexus | Verify public Base URL, proxy mapping, runtime URL |
| Swagger JSON downloads, but operations fail | User lacks privilege or auth is not used by UI | Verify session/principal and roles/privileges |
| Online API Reference has endpoint missing on instance | Latest docs are newer than runtime build/edition | Use runtime spec; check upgrade/release notes |
| 401 | Missing, incorrect, or expired credential/token | Check auth scheme, token lifecycle, realm |
| 403 | Missing permission | Check role, privilege, content selector |
| 404 after upgrading to 3.81+ | Malformed URL or legacy query encoding | Follow RFC 3986, encode quotes once |
| 400 | Body/query/header does not match schema | Check operation `requestBody`/`parameters` and `Content-Type` |
| 405 Method Not Allowed | Wrong HTTP method used | Check allowed methods for the path in runtime spec |
| 415 Unsupported Media Type | Incorrect `Content-Type` | Send the media type expected by `requestBody` |
| 429 or gateway throttling | Calling too fast or concurrency too high | Back off, reduce page rate/concurrency, follow proxy policy |
| 5xx | Nexus/upstream/DB/blob store/internal error | Check Nexus/proxy logs, health checks, and task state |
| Client generator builds wrong models | Different spec version, unhandled schema optionality | Download runtime spec and pin generator/version |
| Task create succeeds, but work is incomplete | Operation runs asynchronously | Poll task ID per schema and timeout |
| Script API unavailable | Groovy engine disabled | Prefer REST; only consider enabling with security approval |

### 17.1. Step-by-Step Debugging Order

1. Confirm version/build/edition and target environment.
2. Re-download the runtime OpenAPI spec and verify the path.
3. Check the public URL/context path and reverse proxy.
4. Check method, parameters, `Content-Type`, and schema.
5. Check authentication and principal.
6. Check effective privileges.
7. Inspect response body, task state, and server logs.
8. Evaluate retry/idempotency before resending the request.

## 18. Lab: Writing Automation Compatible with the Exact Nexus Build

**Scenario:** An organization runs Nexus Staging and Production. Staging runs Nexus Repository 3.95 Pro; Production runs 3.93 Pro. CI needs to list repositories, check status, search components, and execute a release workflow via the task API.

### Task A — Collect Contracts

1. Record the version/build/edition of both instances.
2. Download `service/rest/swagger.json` from each instance.
3. Compute SHA-256 and save each spec named by version.
4. Open Swagger UI and compare the relevant operations.
5. List endpoints present on both, only on staging, or with schema differences.

### Task B — Design Permissions

1. Create an auditor principal with read-only access to the required status/repository/search endpoints.
2. Create a publisher principal authorized for assigned upload/promote actions.
3. Create an operator principal for tasks or destructive actions requiring approval.
4. Verify whether endpoints visible in the spec return `403` for principals lacking permission.
5. Do not use a shared admin account in CI.

### Task C — Implement Read-Only Client

1. `GET` the status endpoint.
2. `GET` repositories and save the JSON.
3. Call the search API with URL-encoded queries.
4. Handle pagination according to the exact endpoint schema.
5. Log request ID/time, result count, and elapsed time; mask credentials.

### Task D — Task Workflow

1. Use the exact task template/schema from the runtime spec.
2. Create or select a task following the approved workflow.
3. Save the task ID.
4. Poll task details with backoff and timeout.
5. Verify task result and repository state after completion.
6. Do not retry `POST` create unless you have verified whether the prior request created the resource.

### Expected Results

| Check | Expected Result |
|---|---|
| Staging/prod spec download | Two specs tagged with version/build |
| Swagger UI | Accessible with an account holding `nx-settings-read` |
| Runtime path comparison | Endpoint/schema differences detected if present |
| Read-only API | Status/repositories/search succeed |
| Unauthorized test | Underprivileged user receives `403`/denied per endpoint |
| Task workflow | Polled to terminal state without duplicate runs |
| Secret handling | No credentials in source code/logs |
| Upgrade compatibility | Automation uses only shared contract or versioned adapters |

**Pass criteria:** The learner uses runtime OpenAPI as the contract; distinguishes Swagger UI from REST endpoints; understands principal permissions; handles encoding/pagination/tasks; and proves automation compatibility across both builds.

## 19. Pre-Automation API Lookup Checklist

- [ ] Recorded full Nexus version/build/edition/deployment.
- [ ] Opened the API tab in Nexus One UI or Settings → System → API in Classic UI.
- [ ] Confirmed Swagger UI requires `nx-settings-read`.
- [ ] Downloaded runtime spec from `/service/rest/swagger.json`.
- [ ] Verified exact public URL/context path behind reverse proxy.
- [ ] Distinguished runtime spec from latest API Reference.
- [ ] Checked HTTP method, parameters, required fields, and `Content-Type`.
- [ ] Reviewed request/response schemas and error codes.
- [ ] Identified authentication scheme and service principal.
- [ ] Checked effective privileges before calling.
- [ ] Handled URL encoding per RFC 3986.
- [ ] Handled pagination and continuation tokens per exact operation.
- [ ] Configured timeout, retry/backoff, and idempotency policy.
- [ ] Implemented polling for async tasks where needed.
- [ ] Tested read-only calls before mutations.
- [ ] Saved spec checksum/version and diffed on upgrade.
- [ ] Credentials excluded from source/logs/URLs.
- [ ] Destructive/admin APIs have approval, audit, and rollback.

## 20. Official References

1. [Sonatype — Automation](https://help.sonatype.com/en/automation.html): OpenAPI runtime URL, Swagger UI, `nx-settings-read` privilege, beta endpoints, Staging API, Tagging API, and Script API.
2. [Sonatype — Nexus Repository API Reference](https://help.sonatype.com/en/api-reference.html): API operations, parameters, request/response schemas, and endpoint groups.
3. [Sonatype — Security Management API](https://help.sonatype.com/en/security-management-api.html): users, roles, privileges, realms, and security endpoints.
4. [Sonatype — Staging](https://help.sonatype.com/en/staging.html): artifact staging/promotion workflows via API.
5. [Sonatype — Tasks](https://help.sonatype.com/en/tasks.html): task types and task operations.
6. [OpenAPI Specification](https://spec.openapis.org/oas/latest.html): OpenAPI structure and schema semantics.
7. [RFC 3986 — Uniform Resource Identifier](https://www.rfc-editor.org/rfc/rfc3986): percent-encoding and URI syntax.

**Takeaway:** The OpenAPI spec downloaded from **your exact Nexus instance** at `/service/rest/swagger.json` is the source of truth contract for that build. Swagger UI resides in the API section (One UI) or Settings → System → API (Classic UI) and requires `nx-settings-read`; seeing an endpoint does not mean having permission to execute it. Verify methods/schemas/auth/privileges, URL encoding, pagination, and async tasks before automating. Version and archive specs, diff them on upgrades, and use least-privilege service accounts.