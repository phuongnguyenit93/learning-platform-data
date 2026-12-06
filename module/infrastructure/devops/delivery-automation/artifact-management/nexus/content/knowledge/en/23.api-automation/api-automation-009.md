# Distinguishing Supported REST APIs from Restricted Groovy Scripting

> **Chapter:** API and Automation  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS  
> **Scope:** Choosing the right automation mechanism for Sonatype Nexus Repository: documented public REST APIs, per-instance OpenAPI/Swagger, supported beta endpoints, and legacy Groovy scripting with security/lifecycle restrictions.

## 1. Learning Objectives

After this lesson, you will be able to:
1. Distinguish the Nexus REST API from the Script API used to manage/run Groovy scripts.
2. Locate the OpenAPI contract for your exact Nexus instance/version.
3. Identify endpoints, HTTP methods, request/response schemas, required permissions, and pagination.
4. Write idempotent automation with error checking, retries, and auditing.
5. Recognize version-dependent API changes, beta endpoints, and compatibility constraints.
6. Explain why Groovy scripting is restricted and the risks of calling internal APIs.
7. Plan migrations replacing legacy scripts with supported REST APIs or UI/task features.
8. Test, monitor, and operate automation safely.

**Key takeaway:** Prioritize documented public REST APIs on your exact instance. Groovy scripting is a legacy mechanism capable of executing code inside the Nexus process, is disabled by default for security reasons, and is reaching end of life. The REST endpoints that manage scripts do not make the script engine itself a recommended automation API.

## 2. Distinguishing Three API Concepts

Nexus exposes several HTTP surfaces often loosely called "API," which must be kept distinct:

| Concept | Purpose | How It Works | Priority Level |
| --- | --- | --- | --- |
| **Public Nexus REST API** | Manage repositories, components, assets, users, roles, status, and published features | Call HTTP method/path per instance OpenAPI | Preferred for new automation |
| **Beta REST endpoints** | Endpoints labeled `beta` in API docs | Use per endpoint contract and compatibility notes | Sonatype currently states Nexus API beta endpoints are fully supported; still verify version/changes |
| **Groovy Script API** | Upload/manage/run scripts inside the Nexus application server | Store Groovy source and execute inside Nexus | Legacy, disabled by default, requires migration |

The Script API exposes REST endpoints to list/create/read/update/delete/run scripts. Those endpoints only control the script engine. They are not equivalent to documented domain-level REST APIs such as repositories, components, or roles APIs.

### 2.1. The REST API Is an HTTP Contract

A REST operation typically defines:

- Method: `GET`, `POST`, `PUT`, `PATCH`, or `DELETE`;
- Path: published endpoint;
- Authentication: configured credentials/realms;
- Authorization: required privileges/permissions;
- Request schema: query parameters, headers, or body;
- Response schema: status codes, JSON, and pagination;
- Version behavior: release introduced and backward compatibility.

Contract-based automation runs from CI runners or external systems without injecting arbitrary code into the Nexus process.

### 2.2. Groovy Scripting Is In-Application Execution

Groovy scripts run server-side inside the Nexus runtime and can access internal objects/services. This makes them powerful, yet introduces risks:

- Scripts can access or mutate broad internals across the process;
- Undocumented internal APIs may change across releases;
- Logic bugs can corrupt data, degrade performance, or hurt availability;
- Script source and execution permissions become a critical attack surface;
- Harder to test, review, and version than an independent client API.

Sonatype recommends using the UI and REST APIs for supported tasks, warning that scripts relying on unpublished internal objects can break when internals change.

## 3. Finding the Exact API Contract on Your Instance

### 3.1. Per-Instance OpenAPI JSON

Nexus serves its OpenAPI specification directly at:

```text
https://<nexus-host>/service/rest/swagger.json
```

Downloading this specification requires no privileges per Sonatype's Automation documentation. Always use the URL from your exact instance because APIs vary by version, edition, plugins, and deployed capabilities.

Example:

```bash
curl --fail --silent --show-error \
  https://nexus.example.internal/service/rest/swagger.json \
  -o nexus-openapi.json
```

Do not download a spec from one instance and assume the endpoints exist in production. Archive the spec with retrieval date/version in internal engineering records if policy allows; do not treat an old file as permanently current.

### 3.2. Swagger UI in Nexus

In Classic UI, the API view is typically at **Settings → System → API**; in Nexus One UI, navigation placement may differ. The API page lets you:

- Browse endpoints and sample requests;
- Read schemas, query/path parameters, and responses;
- Identify required permissions;
- Test requests directly if your identity holds permissions;
- Confirm which endpoints/operations are exposed on the instance.

Sonatype notes the `nx-settings-read` privilege is required to access the API view in the UI. This privilege opens multiple UI views and currently has no setting to expose only the API view; do not grant it to users who do not need it or where policy forbids it.

### 3.3. Read the Spec Before Coding

For each operation, record:

1. Operation ID and summary;
2. Method/path;
3. API version or beta marker;
4. Required permissions;
5. Query/path parameters;
6. Request body schema and content type;
7. Response schema/statuses;
8. Pagination/continuation token;
9. Idempotency and side effects;
10. Version/deprecation notes.

Never guess request bodies from endpoint names or blog examples. The instance's API contract is the reference before writing automation.

## 4. Public APIs, Beta APIs, and Experimental APIs

### 4.1. Public REST Endpoints

This is the default choice when documented endpoints satisfy the use case. Common API groups in Nexus include:

| Group | Example Purpose |
| --- | --- |
| Status | Health/readiness/writability checks |
| Repositories | List, read, or manage repositories per permissions |
| Components/assets | Search, list, download, or delete per policy |
| Search | Find components/versions/assets |
| Security | User, role, and privilege management |
| Tasks | Manage product-supported tasks |
| Webhooks | Receive events when feature is configured |

Not every operation is available to every edition or every user. Authorization is checked per operation.

### 4.2. Beta Endpoints

Sonatype's Automation page currently states that APIs under Nexus Repository's beta endpoints are **fully supported** and safe for production use. Even so, you should:

- Read the endpoint's description/compatibility notes;
- Verify availability on the actual Nexus build;
- Pin client behavior to the API contract;
- Monitor release notes during upgrades;
- Maintain regression tests for critical requests/responses.

"Fully supported" does not mean an endpoint will never evolve or exists on all older releases.

### 4.3. Do Not Confuse with IQ Server's Experimental APIs

Sonatype offers multiple products and API references. **IQ Server** REST API documentation distinguishes Public and Experimental APIs; that classification applies to IQ Server. Never apply IQ API Public/Experimental labels to the Nexus Repository API unless Nexus documentation explicitly says so.

Always select the right API reference: Nexus Repository, IQ Server/Lifecycle, or another product.

## 5. Designing Safe REST Automation

### 5.1. Start with Native Features

Before calling an API, check whether the Nexus UI/tasks already offer a native capability for the use case. Sonatype recommends against using the REST API when built-in features do the job better. For example, cleanup policies are generally preferable to scripting component scans and bulk delete API calls.

Order of preference:

1. Native repository feature/policy/task in the UI;
2. Documented public REST API;
3. Official integration/CLI or webhook;
4. Supported beta endpoint after reviewing the contract;
5. Feature request if no supported API/UI exists yet.

Avoid Groovy merely to duplicate an existing native operation.

### 5.2. Authentication and Permissions

Automation should use a dedicated service identity rather than a shared admin account. Grant only the privileges needed for the operation.

| Automation | Recommended Permissions |
| --- | --- |
| Health monitor | Appropriate status/read |
| Inventory/report | Read/search/browse |
| Repository provisioning | Approved repository management |
| User/role provisioning | Narrowly scoped security administration |
| Component cleanup | Native cleanup policy/task or controlled delete privilege |
| Webhook receiver | No Nexus admin needed; secure the receiving endpoint separately |

Never infer safety from HTTP methods alone. `GET` can still return sensitive metadata; `POST`/`PUT`/`DELETE` typically have side effects requiring approval and auditing.

### 5.3. Idempotency

Automation must be safe to retry or re-run:

- Check whether the object already exists before creating;
- If it exists, compare actual config against desired state;
- Update only intentional fields;
- Never delete/recreate a repository merely to force state convergence;
- Use stable names/IDs;
- Log before/after diffs and results.

Provisioning logic example:

```text
desired = load_repository_definition()
current = GET repository by name

if current does not exist:
    POST create using version-specific schema
else if current matches desired:
    report no change
else:
    review diff
    PUT/PATCH only supported fields after approval

GET again and verify the resulting configuration
```

This is pseudocode, not an API schema. Read your instance's OpenAPI spec for exact paths, bodies, and methods.

### 5.4. Retries and Error Handling

Error classification:

| HTTP/Response | Handling Approach |
| --- | --- |
| `400` | Invalid request schema/parameters; fix request, do not blindly retry |
| `401` | Credentials/authentication; check secret, realm, expiry |
| `403` | Identity lacks privilege; review permissions, do not immediately grant admin |
| `404` | Path/ID/resource or endpoint absent on version; cross-check spec |
| `409` | Conflict with current state; re-read resource before retrying |
| `429` | Rate limit if enforced; back off and reduce concurrency |
| `5xx` | Server/proxy error; bounded retry and inspect side effects before retrying writes |

For write requests, a timeout does not mean the server failed to execute. After a timeout, re-`GET` the resource to check for side effects before resending `POST`/`DELETE`.

### 5.5. Pagination

List endpoints may use continuation tokens or cursors. Clients should:

1. Send page sizes within API-allowed limits;
2. Read the next token from the response;
3. Stop when the token is absent;
4. Never calculate offsets manually when the API uses opaque cursors;
5. Tolerate duplicate/shifting items if repositories mutate during paging;
6. Avoid loading entire inventories into memory on large repositories.

Never guess pagination field names. Inspect the operation's response schema.

## 6. Practical REST API Examples

The examples below illustrate common HTTP patterns. Verify exact methods/paths, authentication, and schemas on your instance before running.

### 6.1. Health Check

Nexus publishes status endpoints in its API reference, e.g.:

```bash
export NEXUS_URL='https://nexus.example.internal'

curl --fail --silent --show-error \
  "$NEXUS_URL/service/rest/v1/status"

curl --fail --silent --show-error \
  "$NEXUS_URL/service/rest/v1/status/writable"
```

`/status` checks read-request readiness; `/status/writable` checks read/write readiness per API docs. Avoid hitting writable health checks frequently from every client if it creates load or requires elevated permissions; choose health endpoints matching your monitoring design.

### 6.2. Listing Repositories

Common endpoint in the Nexus REST API:

```bash
curl --fail --silent --show-error \
  "$NEXUS_URL/service/rest/v1/repositories"
```

Responses and permissions depend on the instance. If an identity lacks list permission, do not work around it with an admin token in normal pipelines; request the proper read permission.

### 6.3. Fetching OpenAPI and Checking Operations

```bash
curl --fail --silent --show-error \
  "$NEXUS_URL/service/rest/swagger.json" \
  -o nexus-openapi.json
```

Use Swagger UI or OpenAPI tooling to locate required operations. When generating clients, inspect generated models, nullable fields, pagination, and custom schemas before production integration.

### 6.4. Authentication

Nexus supports multiple authentication mechanisms. Some endpoints use HTTP Basic with user credentials; other setups provide tokens or integration-specific mechanisms. Never assume every instance accepts Bearer tokens.

Lab Basic auth example:

```bash
curl --fail --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  "$NEXUS_URL/service/rest/v1/repositories"
```

In CI, inject secrets from a credential store, mask variables, and disable shell tracing. Some shell/process monitors can observe command arguments; for sensitive workloads, use credential helpers, restricted-permission secret files, or organization-supported auth mechanisms. Never hardcode secrets in scripts.

### 6.5. Deleting a Component — Operation with Side Effects

The API reference may expose a component-deletion endpoint by ID. Use delete only after verifying policy, retention, and impact. Sonatype recommends cleanup policies for large-scale periodic cleanup; do not write custom scripts to scan and delete entire repositories if native cleanup suffices.

Before deleting:

1. Identify repository and component ID from an API response.
2. Check version/asset references and release policy.
3. Run a dry-run/report.
4. Obtain approval if impacting releases/production.
5. Record an audit/change entry.
6. Delete via the documented endpoint and verify resulting state.

Never place a copy-pasted `DELETE` request into an uncontrolled pipeline.

## 7. OpenAPI and Client Generation

OpenAPI helps clients match schemas more reliably than raw HTTP construction. Still, specs do not guarantee every generated client is flawless.

### 7.1. Workflow

1. Download `swagger.json` from your exact Nexus instance.
2. Record Nexus version/build and export timestamp.
3. Review operation IDs, tags, schemas, required fields, and response types.
4. Generate the client using an organization-approved toolchain.
5. Write a thin adapter for auth, retries, pagination, and error mapping.
6. Test the contract against a Nexus test instance on the same version.
7. Run regression tests before upgrading Nexus or the client.

### 7.2. Do Not Pin Exclusively to Latest Online Docs

The online API reference may reflect a release newer than your running server. For production, archive spec snapshots from the instance and diff them on upgrades. If an operation exists only in newer versions, clients need feature detection or minimum version checks.

### 7.3. URL Encoding and Request Parsing

Sonatype notes Nexus Repository 3.81.0 migrated to Jetty 12 with stricter URL parsing. Malformed requests may return `404` even if previously accepted. Per guidance:

- Follow RFC 3986;
- Encode special characters in query parameters, e.g., double quotes as `%22` when literally part of data;
- Avoid sending extraneous quotes in repository parameters;
- Never concatenate unencoded URL strings containing special characters.

For example, valid repository values are usually `repository=maven-releases`, without wrapping quotes. If a parameter genuinely contains quotes, encode per contract.

## 8. Groovy Scripting: Why Is It Restricted?

### 8.1. Disabled by Default

Sonatype announced that starting in Nexus Repository 3.21.2, the Groovy scripting engine is disabled by default as a security measure. This affects Groovy scripts invoked via REST API and scheduled tasks.

Script execution inside the Nexus process can perform actions far broader than a single API operation. If an attacker gains permission to create/edit/run scripts, the impact far exceeds typical consumer permissions.

### 8.2. The Script API Is Not the Public Repository API

Script endpoints typically exist to:

- List stored scripts;
- Create/upload Groovy source;
- Read or update scripts;
- Delete scripts;
- Run scripts.

They are a control surface for code execution. Never choose the Script API merely because an endpoint seems more convenient than documented domain-level REST endpoints.

### 8.3. Internal APIs Are Unstable

Groovy scripts commonly call internal Nexus objects/services. Sonatype warns these internal APIs are not fully documented and can change, breaking scripts on upgrades. Scripts can also cause performance problems or corrupt server/data state if misused.

Therefore:

- Never use internal objects to replace public endpoints;
- Never copy Groovy scripts from blogs/forums without thorough review;
- Never test unfamiliar scripts in production;
- Never grant script execution privileges to developers or CI consumers;
- Never keep recurring scripts when native cleanup/tasks can replace them.

### 8.4. Groovy Scripting Lifecycle Status

Current Sonatype documentation contains timelines that must be read carefully:

- The **Script API** and **Managing and Running Scripts** pages state Groovy scripting support is scheduled to reach end of life in **December 2026**.
- The **Nexus Repository 3 Feature Status** page currently lists Groovy scripting as **Sunset**, scheduled for **March 2027**.

Two official pages currently use different phrasing/dates. As of this writing (November 30, 2026), treat this as an end-of-support feature and prioritize migration immediately; confirm exact effective dates for your subscription/release with Sonatype. Do not design new automation on Groovy.

## 9. Security Changes in Nexus 3.98

Release notes for Nexus Repository 3.98.0–3.98.3 describe separate controls for creating and running Groovy scripts:

| Property | Controls | Documented Default |
| --- | --- | --- |
| `nexus.scripts.allowCreation` | Creating/updating script source | Disabled by default |
| `nexus.scripts.allowExecution` | Executing scripts | `false` |

In 3.98, execution is controlled separately. If an instance depends on legacy scripts or scheduled `Admin - Execute script` tasks, read the release guidance and evaluate these properties before upgrading. Setting `allowExecution=true` merely to keep legacy scripts alive does not reduce risk or extend lifecycle support.

Never enable script execution in production simply because an old task stopped running. First find UI/REST API replacements and build a migration plan.

## 10. Strategy for Replacing Groovy with REST API/UI

### 10.1. Inventory Existing Scripts

For each script/task, record:

| Field | Content |
| --- | --- |
| Script/task name | Current name |
| Trigger | Manual/scheduled/REST invocation |
| Purpose | Business task |
| Internal API used | Dependent objects/services or JARs |
| Side effects | Repositories, blobs, users, roles, database |
| Frequency/runtime | Schedule and execution duration |
| Owner | Responsible team |
| Failure impact | Impact on failure |
| Replacement | UI task/REST endpoint/webhook/native feature |

Do not perform a naive one-to-one port of Groovy source to another client. Decompose the business task and identify supported public APIs for each part.

### 10.2. Sample Mapping

| Legacy Groovy Task | Preferred Replacement |
| --- | --- |
| List repositories | Repository REST API `GET` |
| Read components/assets | Search/components/assets REST API |
| Health checks | Status endpoints/monitoring |
| Create/update repositories | UI or version-supported repository REST operations |
| Create/update users/roles | Security REST API and approval workflows |
| Bulk artifact cleanup | Native cleanup policies and scheduled cleanup tasks |
| Trigger native maintenance | Published Task API/UI if available; otherwise supported operations |
| Internal actions with no API | Feature request or alternative supported process; avoid unpublished internals |

Mappings must be verified against your instance's API spec. Not every operation once scripted in Groovy has a direct REST endpoint equivalent.

### 10.3. Migration Plan

1. Inventory running scripts and tasks.
2. Classify by business outcome, side effects, and criticality.
3. Locate supported native UI/task/API alternatives.
4. Verify endpoints/schemas/permissions in `swagger.json`.
5. Write an idempotent REST client with dry-run support.
6. Test on a clone/QA instance on the same version.
7. Run in shadow mode to compare output against the current script.
8. Cut over task by task, disabling old script schedules.
9. Monitor errors, duration, and audit logs.
10. Delete legacy scripts once callers are gone and retention rules are satisfied.

### 10.4. When No Replacement API Exists

Sonatype recommends submitting feature requests via the Ideas Portal when use cases lack UI or REST API support. For critical operational needs, evaluate official options with Sonatype Support; never bypass into Java/Groovy internals or edit the database directly.

## 11. Testing REST Automation

### 11.1. Test Matrix

| Test | Objective | Expected Result |
| --- | --- | --- |
| Connectivity/TLS | Correct host and certificate | Valid handshake |
| Authentication | Valid/invalid credentials | Authenticated or `401` |
| Authorization | Read identity calls read/write operations | Read allowed; write denied |
| Schema validation | Valid bodies/parameters | Responses match contract |
| Pagination | Multi-page lists | All items read, no infinite loop |
| Idempotency | Run automation twice | Second run causes no extra side effects |
| Retry | Timeout/`5xx` | Bounded retry and state verification |
| Version compatibility | Spec/client on target version | Operations exist and behave as expected |
| Audit | Repository/security changes | Actor and timestamp recorded |

### 11.2. Test on Non-Production Instances

Sonatype recommends testing scripts on test/backup environments rather than production. This rule is doubly important for write/delete APIs:

- Use a similarly configured Nexus QA/staging instance;
- Use dedicated test artifacts/repositories;
- Back up before side-effecting experiments;
- Never test deletes on production components;
- Retain audit logs and request IDs;
- Maintain a rollback plan.

### 11.3. Observability and Operations

Automation logs should record:

- Run ID and correlation/request ID;
- Nexus base URL/version;
- Operation ID, method, and redacted path;
- Identity/service account name;
- HTTP status, duration, retry count;
- Resource ID and before/after summary;
- Final verdict and incident/change reference.

Never log `Authorization` headers, passwords, tokens, cookies, private keys, or sensitive component payloads.

## 12. Sample Client Skeleton with Error Checking

The Python example below is a generic HTTP client template with no dedicated SDK dependency. It requires `requests`, runner secret injection, and substituting paths/queries matching your real API spec. For worker module tasks, this is an educational example only; never run unvetted scripts in production.

```python
import os
import sys
import requests
from requests.auth import HTTPBasicAuth

base_url = os.environ["NEXUS_URL"].rstrip("/")
username = os.environ["NEXUS_USER"]
password = os.environ["NEXUS_PASSWORD"]

session = requests.Session()
session.auth = HTTPBasicAuth(username, password)
session.headers.update({"Accept": "application/json"})

def get_json(path: str) -> object:
    url = f"{base_url}{path}"
    response = session.get(url, timeout=(5, 30))
    if response.status_code == 401:
        raise RuntimeError("Nexus authentication failed")
    if response.status_code == 403:
        raise RuntimeError("Nexus identity lacks permission")
    response.raise_for_status()
    return response.json()

try:
    status = get_json("/service/rest/v1/status")
    print({"nexus_status": status})
except (requests.RequestException, RuntimeError, KeyError) as exc:
    print(f"Nexus API check failed: {exc}", file=sys.stderr)
    raise SystemExit(1)
finally:
    session.close()
```

This example only demonstrates a `GET` health check. Extending it into a write client requires schema validation, pagination, retry policies, idempotency, and auditing. Never print response bodies if they might contain sensitive data.

## 13. Common Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| API docs do not open in UI | Missing `nx-settings-read` or different UI version | Verify privilege and API view location |
| `/service/rest/swagger.json` returns `404` | Wrong context path/host, reverse proxy rewrite, or version | Check base URL, path, and request logs |
| Request returns `404` after upgrade | Stricter URL encoding in Jetty 12/Nexus 3.81+ | Check RFC 3986 and percent-encoding |
| `401` | Wrong/expired credentials or different realm | Verify auth method, secret, and realm |
| `403` | Missing operation privilege | Read required permissions in OpenAPI |
| `400` | Invalid body/schema/parameter | Compare request against OpenAPI schema |
| `409` | Conflict with current state | `GET` resource and handle idempotently |
| `5xx`/timeout after `POST` | Server may have applied side effect | Re-`GET` resource before retrying |
| Script can be listed, but run fails | Execution disabled or version property | Check 3.98 script properties and lifecycle status |
| Scheduled script stops after 3.98 upgrade | `nexus.scripts.allowExecution` defaults to `false` | Migrate to UI/REST rather than blindly re-enabling |
| Script worked previously, fails after upgrade | Internal APIs/JARs changed | Replace with public REST endpoints |
| Automation misses components | Ignored continuation token | Follow endpoint pagination schema |

## 14. Lab: Replacing a Groovy Operation with the REST API

### Prerequisites

- Lab or staging Nexus Repository instance;
- Permission to read the API spec and a read-only service identity;
- Reachable `/service/rest/swagger.json`;
- Python/HTTP client on the lab machine;
- No need to enable Groovy script execution.

### Step A — Fetch the API Spec

1. Access the instance's OpenAPI JSON.
2. Record Nexus version and download timestamp.
3. Open Swagger UI or an OpenAPI tool.
4. Locate health/status or repository list operations.

### Step B — Design the API Client

1. Choose a read-only `GET` operation.
2. Identify required permissions and auth method.
3. Write a client with timeouts and `401`/`403` handling.
4. Invoke from the lab runner using the service identity.
5. Save status, duration, and redacted response.

### Step C — Review a Legacy Script

Select an existing lab Groovy script and document its purpose, trigger, internal APIs, side effects, and owner. You do not need to enable execution just to read/review source if policy allows.

### Step D — Map to REST/UI

Find a supported UI/task/API achieving the same business outcome. If no endpoint exists, flag the gap and prepare a feature request; never call internal services.

### Step E — Compare Results

| Criterion | Legacy Groovy | REST/UI Replacement |
| --- | --- | --- |
| Business outcome | Record | Record |
| Required permissions | Script creation/execution | Endpoint-level privileges |
| API stability | Internal objects may change | Versioned published contract |
| Failure handling | Depends on script author | Clear HTTP status/schema/retry |
| Audit | Script/task execution evidence | API actor/request/change evidence |
| Security exposure | Code runs inside server process | Client calls authorized operation |
| Migration status | Retire per plan | Clear owner and version support |

### Pass Criteria

- Downloaded OpenAPI spec from the exact instance;
- Identified exact endpoint, method, body, and permissions;
- REST client runs with an appropriate read-only/service identity;
- Handles `401`/`403`/timeouts without logging secrets;
- Legacy task has a replacement mapping or documented gap;
- Completed the lab without enabling Groovy execution.

## 15. Production Checklist

- [ ] Checked native UI/tasks before writing API automation.
- [ ] API contract pulled from exact Nexus instance/version.
- [ ] Operations, methods, and request/response schemas reviewed.
- [ ] Beta endpoints verified in API docs/release notes.
- [ ] Nexus API not confused with IQ Server API.
- [ ] Service identity holds least-privilege permissions.
- [ ] Credentials pulled from secret manager and masked.
- [ ] Client implements timeouts, error mapping, and bounded retries.
- [ ] Write operations implement idempotency and dry-run/approval where needed.
- [ ] Pagination follows schema continuation tokens/cursors.
- [ ] Version compatibility verified in upgrade pipelines.
- [ ] API responses and generated models validated.
- [ ] No calls to internal Nexus objects via Groovy in new automation.
- [ ] Existing Groovy scripts/tasks inventoried with migration owners.
- [ ] `nexus.scripts.allowExecution` not enabled without an approved exception.
- [ ] Cleanup uses native cleanup policies/tasks where appropriate.
- [ ] Audit logs capture actor, operation, resource, and request ID.
- [ ] Write/delete tested on staging/backup, never explored in production.
- [ ] Rollback, monitoring, and runbook exist for automation.

## 16. References

Cross-reference Sonatype documentation for your deployed Nexus release:

1. [Sonatype — Automation](https://help.sonatype.com/en/automation.html): REST API, OpenAPI JSON endpoint, Swagger UI, and beta endpoint support.
2. [Sonatype — Nexus Repository API Reference](https://help.sonatype.com/en/api-reference.html): endpoints, methods, requests/responses, and permissions.
3. [Sonatype — Script API](https://help.sonatype.com/en/script-api.html): Groovy script API, disabled-by-default, and lifecycle notice.
4. [Sonatype — Managing and Running Scripts](https://help.sonatype.com/en/managing-and-running-scripts.html): storing/running scripts via UI/task/API and EOL notice.
5. [Sonatype — Writing Scripts](https://help.sonatype.com/en/writing-scripts.html): Groovy scripting environment and lifecycle warning.
6. [Sonatype — Nexus Repository 3 Feature Status](https://help.sonatype.com/en/sonatype-nexus-repository-3-feature-status.html): scripting status/sunset.
7. [Sonatype — Nexus Repository 3.94.0–3.94.4 Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-94-0-release-notes.html): Groovy scripting lifecycle announcement.
8. [Sonatype — Nexus Repository 3.98.0–3.98.3 Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-98-0-release-notes.html): properties separating script creation and execution permissions.
9. [Sonatype — Administration Best Practices](https://help.sonatype.com/en/administration-best-practices.html): using Swagger, avoiding Groovy internals, and non-production testing.

## 17. Summary

The public REST API and the Groovy Script API solve two different needs. The REST API provides an HTTP/OpenAPI contract verifiable against your exact Nexus instance, permissions, and version. Groovy scripts execute code inside the Nexus process, often depend on undocumented internal APIs, are disabled by default, and introduce security, performance, data, and compatibility risks.

For new automation, look for native UI/tasks or public REST endpoints first; download OpenAPI from `/service/rest/swagger.json`, verify permissions, schemas, pagination, and version behavior, and build idempotent clients with secret management, retries, and auditing. Groovy scripting is nearing end of life—Sonatype pages currently list EOL December 2026 and sunset March 2027—so inventory and migrate now while confirming the exact schedule applicable to your organization with Sonatype.