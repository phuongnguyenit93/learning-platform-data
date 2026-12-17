# Using Resource APIs Compatible with Your Grafana Version

> **Chapter:** Dashboards as Code  
> **Module:** `OBSERVABILITY_VISUALIZATION_GRAFANA`  
> **Scope:** Designing Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. Learners use Explore, panels, variables, transformations, signal linking, permissions, and provisioning to investigate system incidents.

An operations team uses GitOps to update Grafana dashboards. Their legacy pipeline calls `POST /api/dashboards/db`, sending JSON with `dashboard` and `overwrite`; on a newer system, the team reads docs about `/apis/dashboard.grafana.app/v1` and swaps the URL without changing the body. Result: HTTP 400/422, missing panels, or dashboards created in the wrong location. Another team uses `metadata.uid` to construct URLs, while the new API identifies resources by `metadata.name`. These failures do not stem from PromQL—they stem from **confusing API generations, API versions, and dashboard schemas**.

To manage dashboards reliably as code, pick the right **API resource + version + namespace + payload schema + update method + concurrency condition**. This lesson focuses on the **Dashboard HTTP API** and related resources like Folders and Resource History; never treat an endpoint name in an old blog post as proof that it matches your running Grafana.

**Learning outcomes:** after this lesson, learners can distinguish legacy `/api` from newer `/apis`; pick `dashboard.grafana.app/v1` for classic JSON or `v2` for dashboard schema v2; determine namespaces across OSS/Cloud; distinguish `metadata.name` from `metadata.uid`; read/list/create/update resources; enforce `resourceVersion` to prevent overwrites; recognize conversion errors, permissions, and HTTP status codes; manage UIDs/folders, data sources, alerting/provisioning; and design upgrade tests with rollbacks.

## 1. The Versioning Problem: More Than One Version Number

In Grafana, "version" can mean many things:

| Version Type | Example | Role | Common Mistake |
|---|---|---|---|
| **Grafana server version** | 11.x, 12.x, 13.x | Determines which APIs exist, feature flags, UI/plugin compatibility | Calling a Grafana 12+ endpoint on Grafana 11 |
| **API group/version** | `dashboard.grafana.app/v1` or `v2` | Selects HTTP contract and `spec` shape | Sending classic JSON to a v2 endpoint |
| **Dashboard schema** | Classic `panels` / v2 `elements` | Structure of dashboard content | Thinking schema v2 means Grafana 2.x |
| **Classic dashboard `schemaVersion`** | Number like `41` in docs | Internal Classic JSON structure level | Arbitrarily changing it to `1`/`2` to match API URL |
| **Resource `metadata.resourceVersion`** | Server-issued string | Optimistic concurrency/resource version | Hardcoding numbers or ignoring conflicts |
| **Resource `metadata.generation`** | Increments when `spec` changes | Tracks desired state changes | Using instead of `resourceVersion` in compare-and-swap |
| **Dashboard history version** | Dashboard save history version | Tracks saves and content restores | Treating as equal to `metadata.resourceVersion` |
| **Data source/plugin query version** | Prometheus/Loki/Tempo plugin query model | Panel rendering and query capability | API request succeeds yet plugin rejects config |

**Rule:** Read the Grafana version and API contract first; format dashboards per the chosen endpoint's schema; let the server manage revision fields. `apiVersion` in payloads is **not** server version, and `schemaVersion` is **not** the API route version.

## 2. Two Coexisting API Generations

Current Grafana documentation distinguishes:

- **Legacy HTTP API (`/api`):** long-standing endpoints such as `GET /api/dashboards/uid/:uid` and `POST /api/dashboards/db`.
- **New-generation Resource HTTP APIs (`/apis`):** Kubernetes-style APIs with group/version/namespace/resource; introduced starting in **Grafana 12.0**.
- Starting in **Grafana 13**, legacy endpoints are marked **deprecated**. They are **not disabled immediately**, yet docs advise using the newer APIs; some legacy endpoints do not yet have 1:1 equivalents.

### Guidance Table

| Deployment | Support Level | Sensible Decision |
|---|---|---|
| Grafana 11 or older | No new `/apis` Dashboard Resource API per docs | Use legacy APIs supported by the running version; plan upgrade |
| Grafana 12.x | `/apis` available; legacy routes may still exist | Prefer resource API matching schema; verify endpoints on live instance |
| Grafana 13.x | `/apis` preferred; legacy `/api` deprecated | Pick stable `v1` or `v2`; avoid building new legacy dependencies |
| Grafana Cloud | Depends on stack version/plan and stack namespace | Use the same resource API with `stacks-...` namespace; verify stack Swagger |

**Do not guess:** the name Grafana alone does not guarantee identical API groups/versions across feature flags, proxies, custom builds, or un-upgraded instances. Check the server version and `/swagger` on **the exact target instance**.

## 3. Parts of the New Resource API Path

Pattern:

~~~text
/apis/<GROUP>/<VERSION>/namespaces/<NAMESPACE>/<RESOURCE>[/<NAME>]
~~~

For classic dashboards:

~~~text
/apis/dashboard.grafana.app/v1/namespaces/default/dashboards
/apis/dashboard.grafana.app/v1/namespaces/default/dashboards/checkout-red
~~~

For schema v2:

~~~text
/apis/dashboard.grafana.app/v2/namespaces/default/dashboards
/apis/dashboard.grafana.app/v2/namespaces/default/dashboards/checkout-red
~~~

| Segment | Role | Example |
|---|---|---|
| `dashboard.grafana.app` | API group | Dashboard resource |
| `v1` / `v2` | API version and `spec` schema | `v1` classic, `v2` dashboard schema v2 |
| `namespaces/default` | Resource scope inside Grafana org/stack | `default` |
| `dashboards` | Collection resource | Dashboard list |
| `checkout-red` | Resource `metadata.name` | Target dashboard for Get/Put/Delete |

APIs like `folder.grafana.app/v1` follow the same path pattern yet have a **different group and resource**—you cannot simply swap `dashboards` for `folders` while keeping the same group.

### Collection vs. Single Object

- `POST` create uses the **collection**: `/dashboards`.
- `GET` list uses the **collection**: `/dashboards?limit=...`.
- `GET/PUT/DELETE` a single dashboard uses the **object identifier**: `/dashboards/{metadata.name}`.
- Certain sub-endpoints append `/dto` or special parameters; inspect Swagger.

## 4. Exact Namespace for Grafana OSS, On-Premises, and Cloud

Per current API structure docs:

| Deployment Type | Namespace | Example |
|---|---|---|
| Self-managed OSS/Enterprise, org ID 1 | `default` | `/namespaces/default/` |
| Self-managed, other organization | `org-<ORG_ID>` | `/namespaces/org-2/` |
| Grafana Cloud stack | `stacks-<STACK_ID>` | `/namespaces/stacks-123456/` |

Namespace is the **organization/stack scope identifier in Grafana's Resource API**, not an application's Kubernetes namespace and not a Loki/Tempo tenant.

### Finding Your Namespace

1. Record deployment type and actual Grafana org/stack ID.
2. On Cloud, open Cloud portal → stack → Grafana instance Details to read the instance ID.
3. Open `/swagger` on the Grafana instance to inspect pre-filled/suggested namespaces.
4. Test with an authorized read-only `GET`.
5. If you get 401/403, inspect credentials/RBAC rather than guessing namespaces.

### Never Mix Scopes

~~~text
Grafana namespace: org-2        (dashboard resource scope)
Kubernetes namespace: checkout (infrastructure label/attribute)
Loki tenant: tenant-checkout    (logs backend scope)
Tempo tenant: traces-checkout  (traces backend scope)
~~~

These identifiers serve separate purposes. Placing a dashboard in Grafana `org-2` does not restrict data source queries to Kubernetes namespace `checkout`.

## 5. Stable API Versions: v1 and v2, Do Not Pick Beta Out of Habit

New Dashboard API docs list two stable versions:

| API URL Version | Dashboard Spec | Characteristics |
|---|---|---|
| `dashboard.grafana.app/v1` | **Classic JSON** | `spec.panels`, `spec.templating`, `spec.time`, `spec.schemaVersion` |
| `dashboard.grafana.app/v2` | **Dashboard schema v2** | `spec.elements`, `spec.layout`, `spec.variables`, `spec.timeSettings` |

Both versions share the **same** resource, primary endpoints, permission model, and HTTP statuses. The main difference is **`spec` structure**.

### Why Avoid v1beta1/v2beta1 for New Projects?

Older blogs or docs may show:

~~~text
/apis/dashboard.grafana.app/v1beta1/namespaces/default/dashboards
/apis/dashboard.grafana.app/v2beta1/namespaces/default/dashboards
~~~

Grafana may still serve legacy `v0alpha1`, `v1beta1`, `v2alpha1`, `v2beta1`, yet **official guidance recommends `v1` or `v2`** for dashboards. Do not assume beta endpoints remain fully supported across every release or feature toggle. Use beta/alpha only for specific needs after checking Swagger, stability, and migration plans.

### Reading Across Versions

Grafana converts representations when **reading** a dashboard via v1 or v2 even if stored in the other schema. However, conversion can fail; thus, **never treat "GET returned HTTP 200" as proof `spec` is valid**. Check `status.conversion.failed`.

## 6. Classic Dashboard Schema: Familiar from Legacy JSON Exports

A classic dashboard may contain:

~~~json
{
  "uid": "checkout-red",
  "title": "Checkout | Service | RED overview",
  "schemaVersion": 41,
  "tags": ["team:checkout", "intent:overview"],
  "panels": [],
  "templating": {"list": []},
  "time": {"from": "now-1h", "to": "now"},
  "timezone": "browser"
}
~~~

This is an **abbreviated classic dashboard structure illustration**, not a complete JSON file exported by a specific Grafana version. In practice, pull specs via compatible GET/export and preserve valid fields like data source refs, layouts, annotations, plugins, and transformations.

### Resource API v1 Wraps Classic JSON Inside `spec`

~~~json
{
  "apiVersion": "dashboard.grafana.app/v1",
  "kind": "Dashboard",
  "metadata": {
    "name": "checkout-red",
    "annotations": {
      "grafana.app/folder": "checkout-team"
    }
  },
  "spec": {
    "uid": "checkout-red",
    "title": "Checkout | Service | RED overview",
    "schemaVersion": 41,
    "panels": [],
    "templating": {"list": []},
    "time": {"from": "now-1h", "to": "now"}
  }
}
~~~

This is likewise a **minimal academic payload**, requiring validation against your target version's OpenAPI spec before POSTing. Servers may require/normalize extra fields; never copy minimal examples straight to production expecting automatic schema compliance.

### Never Send the Legacy Wrapper to the New URL

`POST /api/dashboards/db` expects a body with `dashboard`, `folderUid`, `overwrite`. `POST /apis/dashboard.grafana.app/v1/.../dashboards` expects the `metadata`/`spec` resource envelope. Sending:

~~~json
{
  "dashboard": {"title": "Checkout", "panels": []},
  "folderUid": "checkout-team",
  "overwrite": true
}
~~~

to the new `/apis` API **violates the contract**, even though the inner fields look familiar.

## 7. Schema v2: Elements, Layout, and Variables

Dashboard schema v2 restructures fields:

| Classic v1 | Schema v2 |
|---|---|
| `spec.panels[]` | `spec.elements` (map of elements) |
| Grid coordinates inside panels | `spec.layout` referencing elements |
| `spec.templating.list[]` | `spec.variables[]` |
| `spec.time` + `timezone` | `spec.timeSettings` |
| `targets[]` directly inside panel | QueryGroup/PanelQuery/DataQuery with plugin-specific specs |

### Abbreviated Schema v2 Reading Sample

~~~json
{
  "apiVersion": "dashboard.grafana.app/v2",
  "kind": "Dashboard",
  "metadata": {
    "name": "checkout-red",
    "annotations": {"grafana.app/folder": "checkout-team"}
  },
  "spec": {
    "title": "Checkout | Service | RED overview",
    "variables": [],
    "timeSettings": {
      "from": "now-1h",
      "to": "now",
      "timezone": "browser"
    },
    "elements": {},
    "layout": {
      "kind": "GridLayout",
      "spec": {"items": []}
    }
  }
}
~~~

**Note:** illustrates `spec` layout only, not a full schema exported from Grafana's v2 editor. For dashboards with panels, `elements` must hold element specs and `layout` must reference valid element names. QueryGroup, VizConfig, and plugin-version structures vary by build.

### When to Choose v2?

- New projects managing schema v2 dashboards with matching toolchains/plugins.
- Wanting to leverage the newer layout/elements organization.
- Validation for v2 specs and dashboard rendering tests are already in place.

**You do not need to upgrade all classic dashboards to v2 just to call `/apis`.** Using `/apis/dashboard.grafana.app/v1` with classic JSON is a lower-risk path.

## 8. Metadata: `name`, `uid`, `resourceVersion`, and `generation`

A returned resource looks like:

~~~json
{
  "kind": "Dashboard",
  "apiVersion": "dashboard.grafana.app/v1",
  "metadata": {
    "name": "checkout-red",
    "namespace": "default",
    "uid": "INTERNAL-RESOURCE-IDENTIFIER",
    "resourceVersion": "14",
    "generation": 8,
    "annotations": {
      "grafana.app/folder": "checkout-team"
    }
  },
  "spec": {
    "uid": "checkout-red",
    "title": "Checkout | Service | RED overview",
    "schemaVersion": 41,
    "panels": []
  }
}
~~~

In this example, `INTERNAL-RESOURCE-IDENTIFIER` is a placeholder label for reading structure, not a real UID.

### Key Rules

- **`metadata.name`:** identifier used at the end of the API URL. Per resource docs, this is the **Grafana dashboard UID**.
- **`metadata.uid`:** server-assigned internal resource identifier—**not** the Grafana dashboard UID; never pass it as `/dashboards/{name}`.
- **`metadata.resourceVersion`:** changes on every resource modification; used for optimistic concurrency.
- **`metadata.generation`:** increments when `spec` changes; never substitute it for `resourceVersion` to guard against overwriting newer versions.
- **`metadata.namespace`:** tied to organization/stack; does not shift when editing a dashboard.
- **`spec.uid` in classic:** dashboard UID may appear inside classic JSON; keep it aligned with resource name on creates/edits.

### Client Implementation Trap

If a client reads `metadata.uid` and calls:

~~~text
GET /apis/dashboard.grafana.app/v1/namespaces/default/dashboards/INTERNAL-RESOURCE-IDENTIFIER
~~~

it gets 404 even though the dashboard exists. Always use `metadata.name`—here, `checkout-red`.

## 9. Folder Lives in Metadata Annotation, Not Legacy `folderUid`

In the new resource API, folders attach via:

~~~json
{
  "metadata": {
    "name": "checkout-red",
    "annotations": {
      "grafana.app/folder": "checkout-team"
    }
  }
}
~~~

`checkout-team` must be the **actual folder UID**, not the folder title and not a filesystem path. If the folder does not exist, Create/Update Dashboard can return **404 folder not found**.

### Folder Resource API

To create/read folders via the resource API:

~~~text
GET  /apis/folder.grafana.app/v1/namespaces/default/folders
GET  /apis/folder.grafana.app/v1/namespaces/default/folders/checkout-team
POST /apis/folder.grafana.app/v1/namespaces/default/folders
PUT  /apis/folder.grafana.app/v1/namespaces/default/folders/checkout-team
~~~

Folder resources use `metadata.name` for UID and `spec.title` for display name. Parent folders use the matching `grafana.app/folder` annotation when nested folders are supported/enabled.

### Deployment Order

1. Create or confirm the folder UID exists.
2. Confirm the service account can create dashboards inside that folder.
3. Create/update the dashboard with the matching `grafana.app/folder`.
4. Read back the dashboard to confirm the folder annotation.
5. Check inherited Viewer/Editor permissions after moving folders.

**Dashboard and data source permissions remain separate**: moving a dashboard to another folder alters who can view/edit the page, without automatically changing Query permissions or Prometheus/Loki/Tempo tenant scopes.

## 10. Setting Up the API Client: URLs and Authentication

Before calling the API, prepare:

| Input | Example | Notes |
|---|---|---|
| `GRAFANA_URL` | `https://grafana.example.org` | Instance URL without trailing slash |
| `GRAFANA_TOKEN` | Loaded from secret manager | Never copy tokens into docs/Git |
| `GRAFANA_NAMESPACE` | `default` | Matches org/stack |
| `GRAFANA_API_VERSION` | `v1` | Chosen by dashboard schema |
| `DASHBOARD_UID` | `checkout-red` | Matches `metadata.name` |
| `FOLDER_UID` | `checkout-team` | Existing folder with permissions |

### Illustrative Bash Setup

~~~bash
export GRAFANA_URL="https://grafana.example.org"
export GRAFANA_NAMESPACE="default"
export GRAFANA_API_VERSION="v1"
export DASHBOARD_UID="checkout-red"
# GRAFANA_TOKEN must come from a secret manager in the session.
# Never write real token values into shell history, repos, or documentation.
~~~

### Confirming Server Version

Check the version in Grafana's UI (About/Help) or query the health endpoint if permitted by deployment policy:

~~~bash
curl -sS -i "$GRAFANA_URL/api/health"
~~~

`/api/health` is a legacy endpoint commonly used to check health/version; proxies or auth policies may restrict it on some deployments. Rely on the reported version and the instance's `https://.../swagger` page rather than guessing from your laptop.

### Read-Only GET Check

~~~bash
curl -sS -i \
  -H "Authorization: Bearer $GRAFANA_TOKEN" \
  -H "Accept: application/json" \
  "$GRAFANA_URL/apis/dashboard.grafana.app/$GRAFANA_API_VERSION/namespaces/$GRAFANA_NAMESPACE/dashboards?limit=1"
~~~

This is a Linux/macOS shell snippet; PowerShell uses different variable/quoting syntax. A `200` confirms the endpoint is live and the token has read access. `401/403` **does not** prove the endpoint is missing. On Grafana 11, `/apis/dashboard.grafana.app/v1` is unavailable per current version scope.

## 11. New CRUD API: Methods and Main Responses

| Action | Method | Trailing Path | Typical Outcome |
|---|---|---|---|
| List | GET | `/dashboards` | `DashboardList.items[]` and pagination |
| Read | GET | `/dashboards/{name}` | `Dashboard` resource |
| Read access DTO | GET | `/dashboards/{name}/dto` | Resource + `access` |
| Create | POST | `/dashboards` | `201 Created` |
| Update | PUT | `/dashboards/{name}` | `200 OK`; may return `201` if absent and `resourceVersion` omitted |
| Delete | DELETE | `/dashboards/{name}` | `200 OK` if permitted |

These paths share the prefix:

~~~text
/apis/dashboard.grafana.app/<v1-or-v2>/namespaces/<namespace>
~~~

**Never enable DELETE inside a reconciliation pipeline without an explicit deletion policy and review.** API Delete impacts dashboards used by links/runbooks/alerts; for file-provisioned dashboards, Delete may be rejected.

## 12. Reading a Dashboard: What Data Must Be Extracted?

~~~bash
curl -sS \
  -H "Authorization: Bearer $GRAFANA_TOKEN" \
  -H "Accept: application/json" \
  "$GRAFANA_URL/apis/dashboard.grafana.app/v1/namespaces/$GRAFANA_NAMESPACE/dashboards/$DASHBOARD_UID"
~~~

A response may look like:

~~~json
{
  "kind": "Dashboard",
  "apiVersion": "dashboard.grafana.app/v1",
  "metadata": {
    "name": "checkout-red",
    "namespace": "default",
    "resourceVersion": "17",
    "generation": 12
  },
  "spec": {
    "uid": "checkout-red",
    "title": "Checkout | Service | RED overview",
    "panels": []
  },
  "status": {}
}
~~~

**This response is abbreviated** to show structure only. When preparing an Update, save/compare the full `spec` and real `resourceVersion` from GET; never replace a full payload with a partial set of fields and PUT onto an existing dashboard.

### Post-GET Checks

- HTTP 200?
- `apiVersion` matches the called group/version?
- `metadata.name` matches dashboard UID?
- `metadata.namespace` matches target org?
- `metadata.annotations["grafana.app/folder"]` matches target folder?
- `metadata.resourceVersion` present?
- Is `status.conversion.failed` equal to `true`?
- Does `spec` match v1 or v2 schema?
- Are data source UIDs, variables, panel links, and plugin types intact?

**Do not use GET `/dto` directly as your PUT payload source**: DTO wraps extra access metadata distinct from desired state. Update only allowed `spec`/metadata fields per schema; avoid round-tripping server-owned fields.

## 13. Paginated Dashboard Listing: Never Miss a Dashboard

~~~bash
curl -sS \
  -H "Authorization: Bearer $GRAFANA_TOKEN" \
  -H "Accept: application/json" \
  "$GRAFANA_URL/apis/dashboard.grafana.app/v1/namespaces/$GRAFANA_NAMESPACE/dashboards?limit=50"
~~~

Response shape:

~~~json
{
  "kind": "DashboardList",
  "metadata": {
    "continue": "OPAQUE_NEXT_PAGE_TOKEN"
  },
  "items": [
    {"metadata": {"name": "checkout-red"}},
    {"metadata": {"name": "payments-red"}}
  ]
}
~~~

Whenever `metadata.continue` is present, request the next page using query parameter `continue` until **no token remains**. The token is opaque: do not edit it, do not treat it as a numeric offset, and URL-encode it properly.

### Why Pagination Matters

With hundreds of dashboards, a single List call with `limit` does not return everything. An audit/migration script inspecting only the first 50 dashboards misses older ones and risks accidental UID collisions or overlooking dashboards in other namespaces.

### Listing Rules

1. Target the right namespace.
2. Hold sufficient permissions to list target resources.
3. Fetch all pages.
4. Deduplicate by `metadata.name` within a namespace/resource type.
5. Fetch full `spec` via individual GET when reviewing/migrating.
6. Never merge multiple Grafana organizations or Cloud stacks into one unkeyed list.

## 14. Create: POST to Collection, Handle UID Conflicts

Create a new dashboard via:

~~~http
POST /apis/dashboard.grafana.app/v1/namespaces/default/dashboards
Authorization: Bearer <SERVICE_ACCOUNT_TOKEN>
Content-Type: application/json
Accept: application/json
~~~

Resource-structured body:

~~~json
{
  "metadata": {
    "name": "checkout-red",
    "annotations": {
      "grafana.app/folder": "checkout-team"
    }
  },
  "spec": {
    "uid": "checkout-red",
    "title": "Checkout | Service | RED overview",
    "schemaVersion": 41,
    "panels": [],
    "templating": {"list": []},
    "time": {"from": "now-1h", "to": "now"}
  }
}
~~~

Payload is **abbreviated to show mapping**; validate against target Swagger/version and source from a real lab dashboard export. Never hardcode `schemaVersion=41` across all Grafana releases: it is an illustrative API doc value, not a universal runtime requirement.

### Illustrative curl with Prepared Payload

~~~bash
curl -sS -i \
  -X POST \
  -H "Authorization: Bearer $GRAFANA_TOKEN" \
  -H "Content-Type: application/json" \
  -H "Accept: application/json" \
  --data-binary @dashboard-resource-v1.json \
  "$GRAFANA_URL/apis/dashboard.grafana.app/v1/namespaces/$GRAFANA_NAMESPACE/dashboards"
~~~

`dashboard-resource-v1.json` is a **learner-prepared lab file**, not generated by this lesson. Use distinct names if tracked in Git. Ensure the body holds no secrets, credentials, or personal data.

### Interpreting Outcomes

- **201 Created:** resource created.
- **409 Conflict:** a dashboard with that UID already exists; **never** mutate the UID to create a duplicate if the intent was an update.
- **403 Forbidden:** likely missing folder create rights, quota limit, or RBAC restriction.
- **404:** specified folder UID does not exist.
- **400/422:** inspect request shape/schema rather than blaming data source health.

**Control gate:** Create clients should run **read-before-create** (check UID existence first) or handle conflicts per policy. Reconciliation pipelines must never blindly append numeric suffixes to UIDs on 409.

## 15. Update: PUT Differs from POST and Has an Upsert Trap

Update a resource:

~~~http
PUT /apis/dashboard.grafana.app/v1/namespaces/default/dashboards/checkout-red
Authorization: Bearer <SERVICE_ACCOUNT_TOKEN>
Content-Type: application/json
Accept: application/json
~~~

The body requires `metadata.name`, schema-valid `spec`, and allowed metadata/annotations. Include `metadata.resourceVersion` from GET to prevent overwriting newer changes.

### Crucial Behavior of PUT

Per current Dashboard HTTP API docs, **PUT Update can create a new dashboard and return 201 if the UID does not exist and `metadata.resourceVersion` is omitted**. Consequently, an update pipeline that skips reading first can accidentally create dashboards due to a typo in UID or namespace.

### Safe Update Procedure

1. GET dashboard by fixed `metadata.name`.
2. Confirm HTTP 200, `metadata.namespace`, UID, and folder.
3. Check `status.conversion.failed` before trusting `spec`.
4. Keep `metadata.resourceVersion` from the response.
5. Modify **only the intended `spec` fields** (and allowed annotations).
6. PUT with matching `metadata.name`, `resourceVersion` from GET, and validated desired `spec`.
7. Expect **200 OK** when modifying an existing resource.
8. If 201 returns when business logic required update-only, treat it as an **unexpected create**; halt rollout and inspect UID/namespace/policy.
9. GET again and compare `spec`, `resourceVersion`, and `generation`.
10. Open the dashboard as a Viewer in Grafana to test queries/panels/links.

### Example Update Body with Version

~~~json
{
  "metadata": {
    "name": "checkout-red",
    "resourceVersion": "17",
    "annotations": {
      "grafana.app/folder": "checkout-team",
      "grafana.app/message": "Adjust checkout error ratio"
    }
  },
  "spec": {
    "uid": "checkout-red",
    "title": "Checkout | Service | RED overview",
    "schemaVersion": 41,
    "panels": [],
    "templating": {"list": []},
    "time": {"from": "now-1h", "to": "now"}
  }
}
~~~

**Warning:** `spec` above is abbreviated. PUT can act as a **full desired-spec replacement**; sending only partial fields can strip existing panels or options. In production, load the full `spec` from GET/Git, patch intended fields, and validate beforehand. Never copy this snippet directly to update a live dashboard.

## 16. Preventing Overwrites with `resourceVersion`

Suppose two pipelines edit the Checkout dashboard concurrently:

~~~text
Time T1:
  Pipeline A GET → resourceVersion = 17
  Pipeline B GET → resourceVersion = 17

Time T2:
  Pipeline B PUT with resourceVersion = 17 → 200, server increments version

Time T3:
  Pipeline A PUT with resourceVersion = 17 → 409 Conflict (stale)
~~~

### Never Handle 409 with Blind Retries

When PUT returns `409`:

1. Halt updates for that dashboard.
2. GET the latest resource.
3. Diff **desired state**, **current server state**, and **initial snapshot**.
4. Check for concurrent edits from Grafana UI, Git Sync, Terraform, or another pipeline.
5. If changes do not conflict and owners approve, rebase desired spec onto the fresh `resourceVersion`.
6. If unsafe to auto-merge, flag the conflict for human review.
7. Never drop `metadata.resourceVersion` to "bypass" conflicts or force overwrites.

### `resourceVersion` vs. `generation`

| Field | When Does It Change? | Use as Stale-PUT Guard? |
|---|---|---|
| `metadata.resourceVersion` | Any resource mutation, including metadata/status | **Yes** |
| `metadata.generation` | Changes to `spec` | Does not replace `resourceVersion` |
| Classic `spec.version` | Dashboard history/version model | Do not substitute for Resource API `resourceVersion` |

**Rule:** treat `resourceVersion` as a server-issued opaque string; never increment it by 1, reuse across environments, or treat it as dashboard UID.

## 17. Legacy Dashboard API: Still Needed on Older Releases

For Grafana versions prior to Resource API support, the familiar flow is:

~~~text
GET  /api/dashboards/uid/checkout-red
POST /api/dashboards/db
~~~

Legacy save body:

~~~json
{
  "dashboard": {
    "id": null,
    "uid": "checkout-red",
    "title": "Checkout | Service | RED overview",
    "schemaVersion": 41,
    "panels": [],
    "templating": {"list": []},
    "time": {"from": "now-1h", "to": "now"}
  },
  "folderUid": "checkout-team",
  "overwrite": false,
  "message": "Initial dashboard import"
}
~~~

`id: null` is typically passed when creating; `overwrite: false` prevents overwriting an existing dashboard. Legacy APIs have distinct `id`, `uid`, `version`, and conflict semantics; **never apply new Resource API status codes or concurrency contracts directly** to legacy APIs.

### Legacy → Resource Mapping

| Legacy `/api` | Resource `/apis` | Notes |
|---|---|---|
| `GET /api/dashboards/uid/{uid}` | `GET .../v1/.../dashboards/{metadata.name}` | Response shape differs |
| `POST /api/dashboards/db` | `POST .../v1/.../dashboards` to Create | Body differs |
| Same `POST .../db` to update | `PUT .../v1/.../dashboards/{name}` | Method changes |
| `dashboard` object | Classic `spec` object | Strip legacy wrapper |
| `folderUid` | `metadata.annotations["grafana.app/folder"]` | Value is folder UID |
| `overwrite` boolean | `resourceVersion` and create/update semantics | No 1:1 mapping |
| Legacy history endpoints | Resource History HTTP API | Different version identifiers |

### Do Not Conflate Error Codes

A legacy save can return `412 Precondition Failed` on dashboard version/name/plugin mismatch. Under the new Resource API, Dashboard API docs specify `409 Conflict` for stale updates or duplicate UIDs on create. Clients must **branch by API generation**, never using one handler like "retry immediately on 412 or 409."

### When to Keep Using Legacy?

- Server has not upgraded to Grafana 12.
- A feature lacks a resource API equivalent or migration is underway.
- Tooling is validated and pinned to an older build.

However, from Grafana 13 onward, new projects should favor `/apis` with its stable contract rather than growing dependencies on deprecated `/api`.

## 18. API Compatibility Is a Decision Table, Not URL Guessing

~~~mermaid
flowchart TD
    START["Pipeline chooses API"] --> V{"Grafana server >= 12?"}
    V -->|"No"| OLD["Use legacy API for current server version"]
    V -->|"Yes"| SC{"Source dashboard format?"}
    SC -->|"Classic JSON"| NEW1["Resource Dashboard API v1"]
    SC -->|"Schema v2"| NEW2["Resource Dashboard API v2"]
    NEW1 --> S["Verify /swagger + namespace + permissions"]
    NEW2 --> S
    S --> GET["Read-only GET/List"]
    GET --> VALID{"Conversion error or shape mismatch?"}
    VALID -->|"Yes"| STOP["Stop to fix schema or select storedVersion"]
    VALID -->|"No"| READY["Plan create/update with resourceVersion"]
    OLD --> LEGACY["Use legacy body; plan migration"]
~~~

### Selection Examples

| Case | Server | Source JSON | Appropriate API |
|---|---|---|---|
| A | Grafana 11.x | Classic `dashboard` | Legacy |
| B | Grafana 12.x | Classic export | `/apis/dashboard.grafana.app/v1` |
| C | Grafana 13.x | Classic export | `/apis/dashboard.grafana.app/v1` |
| D | Grafana 13.x | Schema v2 | `/apis/dashboard.grafana.app/v2` |
| E | Grafana Cloud stack | Schema v2 | `v2` with stack's `stacks-<ID>` namespace |
| F | Blog shows `v1beta1` | Classic JSON | Prefer stable `v1` after checking server |
| G | Classic JSON wanting v2 | Unconverted/unvalidated | Never send raw classic into v2 `spec` |

**Subtle pitfall:** having API v1 on Grafana 13 does not mean the dashboard only supports Grafana v1. API v1 simply denotes the classic schema **served on a modern server**.

## 19. Cross-Reading v1/v2 and Checking Conversion Errors

Grafana can serve the same dashboard across both endpoints:

~~~text
GET /apis/dashboard.grafana.app/v1/namespaces/default/dashboards/checkout-red
GET /apis/dashboard.grafana.app/v2/namespaces/default/dashboards/checkout-red
~~~

If stored in classic and requested via v2, Grafana converts on read. Not every plugin or option converts cleanly.

### Illustrative Conversion Failure Response

~~~json
{
  "kind": "Dashboard",
  "apiVersion": "dashboard.grafana.app/v2",
  "metadata": {"name": "checkout-red"},
  "spec": {},
  "status": {
    "conversion": {
      "failed": true,
      "storedVersion": "v1",
      "error": "CONVERSION_ERROR_DETAILS"
    }
  }
}
~~~

This illustrates the shape; exact error text/metadata vary. When `status.conversion.failed = true`, **the returned `spec` is invalid for updates**. Re-read using the version named in `storedVersion` (e.g., `v1`), save evidence, and examine which plugins/options failed conversion.

### Safe Schema Migration Workflow

1. Back up the resource at its **stored version** via GET.
2. Audit panel plugin types, data source query models, variables, transformations, and annotations.
3. Test GET with the target version and check `status.conversion`.
4. If conversion succeeds, compare rendering/query results in a lab dashboard.
5. If conversion fails, never PUT the empty `spec` back or drop panels.
6. Document unsupported diffs/metrics and keep classic `v1` if needed.
7. Promote to production only with owner sign-off and a rollback plan.

**Do not assume:** successful JSON schema conversion does not prove Prometheus queries, Loki log panels, or Tempo trace links render and query identically. Run functional tests.

## 20. Reading HTTP Status Codes Accurately

### New Dashboard Resource API Table

| HTTP | Meaning per Docs | Recommended Action |
|---|---|---|
| `200 OK` | GET/List/Update/Delete succeeded | Parse response, verify contents |
| `201 Created` | Create succeeded; PUT update may create new | For update-only, check UID/namespace |
| `400 Bad Request` | Missing/malformed JSON field, or deleting file-provisioned dashboard | Check body/ownership |
| `401 Unauthorized` | Invalid/missing authentication | Check token, host, auth scheme |
| `403 Forbidden` | Missing permission, folder access, or quota per endpoint | Check service account role, RBAC, folder |
| `404 Not Found` | Missing dashboard/folder depending on action | Check resource name, namespace, folder UID |
| `409 Conflict` | Duplicate POST UID; concurrent PUT edit | Re-GET, inspect diff; never blind-overwrite |
| `422 Unprocessable Entity` | Dashboard schema mismatch | Check v1/v2 and `spec` structure |

These are the core documented statuses; proxies/deployments may also return 429/5xx or others. Never infer that 403 proves a resource exists or that 404 always means an API is unsupported—inspect both path and response body.

### Handling 429 and 5xx

- `429`: respect rate limits / `Retry-After` with bounded backoff.
- `500/502/503`: isolate Grafana vs. proxy vs. backend outages; retry only if operations are **idempotent** and state is verified afterward.
- Timeouts: on POST/PUT, the server may have succeeded despite connection loss. **GET by UID before retrying** to avoid unintended mutations.
- If the API call succeeds yet dashboard panels show No data: that is likely a data source UID/permission/schema issue, not an HTTP API failure.

## 21. Use the Instance's Swagger Instead of Copying Old Examples

On Grafana 12+:

1. Open the target Grafana instance and verify server version.
2. Visit `<GRAFANA_URL>/swagger` per granted access.
3. Select the matching `dashboard.grafana.app/v1` or `v2` group.
4. Inspect `GET/POST/PUT/DELETE` endpoints, path params, namespaces, and schemas.
5. For folders, inspect `folder.grafana.app/v1`.
6. Compare request body schemas against your JSON artifact.
7. Run read-only requests first; run POST/PUT in a lab only with owner approval.
8. Record the exact docs version/URL referenced in the change ticket.

### Alpha/Beta and Feature Flags

Grafana API structure classifies endpoints as:

- **Alpha:** may change or be dropped; disabled by default, suited only for experimentation.
- **Beta:** steadier than alpha, yet behavior may still change.
- **GA:** stable endpoints; enabled by default.

Seeing a beta endpoint respond to `GET` today does not promise it will remain unchanged after an upgrade. If forced to use beta, document pinned versions and test plans.

### When Swagger Is Unavailable

If `/swagger` is blocked by proxy/policy, consult docs for the exact minor version, internally approved API docs, and read-only GETs against expected endpoints. Never probe sensitive endpoints or test POST/DELETE blindly "to see if it works."

## 22. Grafana API Permissions Differ from Data Query Permissions

The API accepts service account Bearer tokens (or other supported auth). Dashboard Resource API docs cite actions like `dashboards:read`, `dashboards:create`, `dashboards:write`, `dashboards:delete`, along with folder/dashboard scopes.

| CI/CD Task | Permissions to Inspect | Not Required by Default |
|---|---|---|
| GET/List dashboards | `dashboards:read` | Data source Edit/Admin |
| POST dashboard to folder | `dashboards:create` and target folder rights | Query access to all data sources |
| PUT dashboard | `dashboards:write`, resource/folder rights | Global Org Admin |
| DELETE dashboard | `dashboards:delete` in scope | Edit access across all folders |
| Test panel queries | Data source Query and backend auth | Data source Edit |
| Create folder | `folders:create` per supported API/RBAC | Data source Admin |

**Important:** a pipeline authorized to write dashboard JSON does not automatically hold rights to query Prometheus/Loki/Tempo across all tenants. Conversely, users able to query data sources cannot automatically PUT dashboard resources. Test both during smoke checks.

### Service Account Tokens

- Create a dedicated service account for dashboards-as-code workflows.
- Restrict permissions by folder/dashboard resource where possible.
- Store tokens in secret managers/protected CI variables, never in repos.
- Never pass tokens in URL query parameters or logs.
- Never hand a Grafana Admin token to a job updating one lab dashboard.
- In multi-organization deployments, verify the token belongs to the intended org/namespace.

## 23. Managed Resources and Source of Truth

Grafana resources may be managed by:

- **File provisioning:** JSON/files on disk per provider; server syncs from files.
- **Terraform or IaC tools:** resource definitions tracked in state/configs.
- **Git Sync / as-code:** Git repositories and associated sync metadata.
- **Direct Resource API:** HTTP clients creating/reading/updating directly.

Managed dashboards can carry annotations like `grafana.app/managedBy`, `grafana.app/managerId`, `grafana.app/sourcePath`, `sourceChecksum`, and `sourceTimestamp`. Grafana generates or derives several management annotations itself; **never inject arbitrary server-managed annotations into payloads** to impersonate a manager.

### Ownership Flow Example

~~~mermaid
flowchart LR
    G["Git repository"] --> CI["CI / Terraform / Git Sync"]
    CI --> API["Grafana Resource API"]
    API --> DB["Dashboard UID checkout-red"]
    DB --> R["Grafana renders panels"]
    DB --> MET["Prometheus"]
    DB --> LOG["Loki"]
    DB --> TRA["Tempo"]
~~~

### Choosing the Change Owner

| Situation | Handling |
|---|---|
| File-provisioned dashboard | Edit file/provider source; never edit on server and let next sync overwrite |
| Terraform-managed dashboard | Edit Terraform config, review plan, and apply with matching state |
| Git-Sync-managed dashboard | Edit Git source through approved workflow |
| API-job-managed dashboard | Enforce idempotent GET/compare/PUT with `resourceVersion` |
| Manually UI-edited dashboard | Enforce policy allowing/disallowing UI edits with explicit reconciliation |

### Never Let Multiple Controllers Write the Same Resource

If Git Sync, Terraform, and an API script all PUT to the same `metadata.name`, they overwrite each other or trigger `409`s. Establish **one primary managing source per dashboard UID**; record and reconcile any emergency exceptions back to that source.

## 24. File Provisioning Does Not Share the Resource API Contract

Grafana file provisioning uses provider YAML like:

~~~yaml
apiVersion: 1
providers:
  - name: app-dashboards
    orgId: 1
    folder: Application Dashboards
    type: file
    disableDeletion: false
    allowUiUpdates: false
    updateIntervalSeconds: 30
    options:
      path: /var/lib/grafana/dashboards
~~~

**Do not confuse `apiVersion: 1` in provider YAML with `dashboard.grafana.app/v1`.** They are **schemas of two completely different mechanisms**. Provider YAML cannot be POSTed straight to the Dashboard Resource API.

### Three Configuration Layers

| Artifact | Contents | Mechanism |
|---|---|---|
| File provider YAML | `apiVersion: 1`, providers, folder, path | Grafana file provisioning |
| Classic dashboard JSON | `uid`, `title`, `panels`, `templating` | File provisioning or Resource API v1 `spec` |
| Resource Dashboard JSON | `kind`, `apiVersion`, `metadata`, `spec` | HTTP `/apis/dashboard.grafana.app/v1/v2` |

For file-provisioned dashboards, API edits may be blocked or overwritten back to disk state by the provider. For Delete, Dashboard Resource API docs note it can return 400 on file-provisioned dashboards.

### Never Send Provider YAML Bodies as API Requests

~~~json
{
  "apiVersion": 1,
  "providers": [{"name": "app-dashboards"}]
}
~~~

That is neither Resource Dashboard JSON nor a classic dashboard spec. Keep tooling and formats cleanly separated from repository design onward.

## 25. Controlled Update Script Pattern (Bash + jq, for Lab Use)

The snippet below illustrates **reading the existing resource, keeping the full `spec` and `resourceVersion`, and updating only the title**, rather than sending an abbreviated payload. Requires `curl` and `jq` in the lab. **Never run on production without approval; do not use this script to create new dashboards.**

~~~bash
# Lab-supplied inputs; token comes from secret manager, never hardcoded.
set -euo pipefail
export GRAFANA_URL="https://grafana.example.org"
export GRAFANA_NAMESPACE="default"
export DASHBOARD_UID="checkout-red"
# GRAFANA_TOKEN already loaded in a secure shell environment.
: "${GRAFANA_TOKEN:?Missing GRAFANA_TOKEN from secret manager}"

BASE="$GRAFANA_URL/apis/dashboard.grafana.app/v1/namespaces/$GRAFANA_NAMESPACE/dashboards"

# Read-only; fails if dashboard missing or token unauthorized.
curl -fsS \
  -H "Authorization: Bearer $GRAFANA_TOKEN" \
  -H "Accept: application/json" \
  "$BASE/$DASHBOARD_UID" > current.json

# Verify UID and conversion status.
jq -e --arg uid "$DASHBOARD_UID" \
  '.metadata.name == $uid and (.metadata.namespace == env.GRAFANA_NAMESPACE) and (.metadata.resourceVersion != null) and (.status.conversion.failed != true)' \
  current.json

# Build fresh PUT body from full GET spec while preserving resourceVersion.
# Do not round-trip status, internal metadata.uid, generation, or managedFields.
jq --arg title "Checkout | Service | RED overview (reviewed)" '
  {
    metadata: {
      name: .metadata.name,
      resourceVersion: .metadata.resourceVersion,
      annotations: {
        "grafana.app/folder": .metadata.annotations["grafana.app/folder"],
        "grafana.app/message": "Review dashboard title"
      }
    },
    spec: (.spec | .title = $title)
  }
' current.json > update.json

# Write operation: run only after diff approval.
# For update-only, accept only 200; 201 indicates unexpected create.
HTTP_CODE=$(curl -sS -o response.json -w '%{http_code}' \
  -X PUT \
  -H "Authorization: Bearer $GRAFANA_TOKEN" \
  -H "Content-Type: application/json" \
  -H "Accept: application/json" \
  --data-binary @update.json \
  "$BASE/$DASHBOARD_UID")
if [ "$HTTP_CODE" != "200" ]; then
  echo "PUT returned HTTP $HTTP_CODE; stop and investigate."
  exit 1
fi
echo "Update succeeded (HTTP 200); perform GET readback."
~~~

### Notes on the Example

- `current.json` and `update.json` are **lab files generated by the sample script**, not workspace curriculum files.
- The script aborts if PUT status is not 200—including 201 unexpected upserts and 409 conflicts—yet it **does not auto-revert** already committed edits or evaluate diffs for approval. Production pipelines need diff checks, redacted logging, error handling, concurrency controls, and stricter rollbacks.
- If the dashboard lacks a folder annotation, handle nulls per schema/version; never pass literal `"null"` as a folder UID.
- Never expect `jq` to convert classic → v2 schemas; it only edits JSON.
- `curl -fsS` may suppress detailed error bodies depending on version; capture HTTP status/body safely without leaking tokens when debugging.
- The sample assumes GET returns a valid classic `spec` and `resourceVersion`; halt if `status.conversion.failed` is true.

### Post-PUT Verification Step

~~~bash
curl -fsS \
  -H "Authorization: Bearer $GRAFANA_TOKEN" \
  -H "Accept: application/json" \
  "$BASE/$DASHBOARD_UID" \
  | jq '{name: .metadata.name, resourceVersion: .metadata.resourceVersion, generation: .metadata.generation, title: .spec.title, conversion: .status.conversion}'
~~~

In testing, `resourceVersion` normally updates after a successful PUT, while `generation` increments only when `spec` changes. Expect the saved title to match and the dashboard to render cleanly.

## 26. Idempotency, Retries, and 200/201/409 Differences

**Idempotent reconciliation** means rerunning the pipeline with identical desired state creates no duplicate dashboards, makes no gratuitous UID/folder changes, and never overwrites unapproved concurrent changes.

### Pseudocode

~~~text
target = (Grafana_URL, namespace, dashboard_name, api_version)
desired_spec = verified dashboard JSON in chosen schema

GET target
  if 200:
    if status.conversion.failed: STOP
    diff current.spec against desired_spec, ignoring server-owned fields
    if no diff: REPORT NOOP
    if diff exists:
      review/approve
      PUT with current.metadata.resourceVersion
      if 200: re-GET and VERIFY
      if 409: re-GET, review conflict, no blind retry
      if 201: REPORT UNEXPECTED CREATE and STOP
  if 404:
    only if policy permits CREATE:
      POST to collection with matching metadata.name
      if 201: re-GET VERIFY
      if 409: check race/conflict
    if update-only: STOP
  if 401/403: STOP + check auth/RBAC
  if 5xx/timeout: verify state via GET before retrying
~~~

### Expected Behavior Across Runs

| Run | State | Right Action |
|---|---|---|
| First run, absent | Create approved | POST → 201, GET verify |
| Rerun with no edits | Same desired spec | NOOP, skip pointless PUT |
| Approved changes exist | Resource exists | GET, diff, PUT with version, GET verify |
| Two jobs run concurrently | Stale `resourceVersion` | 409, require reconciliation |
| Network drop after POST | Server may have created | GET before re-POSTing |
| Wrong namespace selected | Old resource unseen | STOP; never duplicate into another namespace |

Never inject fresh timestamps or random IDs per run to evade conflicts. That turns reconciliation into perpetual recreation, breaking links and dashboard history.

## 27. Resource History API and Rollback

With the stable resource API, Grafana provides the **Resource history HTTP API**, replacing the legacy Dashboard Versions API.

### Version Identifier Differences

| Legacy Dashboard Versions | Resource History |
|---|---|
| `/api/dashboards/uid/{uid}/versions` | List history via collection endpoint and selectors |
| Dashboard `version` | `metadata.generation` typically maps to legacy version numbers |
| Read version by number | Read historical resource by `resourceVersion` |

### Query Forms Cited in Official Docs

~~~text
GET /apis/dashboard.grafana.app/v1/namespaces/default/dashboards?labelSelector=grafana.app/get-history=true&fieldSelector=metadata.name=checkout-red

GET /apis/dashboard.grafana.app/v1/namespaces/default/dashboards/checkout-red?resourceVersion=RESOURCE_VERSION
~~~

Query strings are **illustrative patterns** requiring proper URL encoding from clients. Each historical snapshot carries its own `resourceVersion`; never pass dashboard `generation` into the `resourceVersion` query parameter.

### Rollback After a Bad PUT

1. Pause all other writers targeting that dashboard UID.
2. Read the **current version** and grab the latest `resourceVersion`.
3. Fetch the older good `spec` from Resource History or an approved Git commit.
4. Compare the older version against live state—especially folders, permissions, and data source UIDs.
5. Construct the **rollback desired spec** using the current `resourceVersion` in PUT to avoid blind overwrites.
6. GET verify, check `status.conversion`, and render the dashboard.
7. Smoke test Prometheus/Loki/Tempo panels, links, variables, and annotations.
8. Record rollback reason and update the source of truth.

**Never** resubmit a raw historical response containing `metadata.uid`, `managedFields`, `status`, `generation`, and an old `resourceVersion`: those are stale server-owned metadata. Extract only the intended `spec` into a valid PUT body holding the current `resourceVersion`.

### History Does Not Restore Metrics/Logs/Traces

Dashboard rollback restores only panel/query configurations. If Prometheus/Loki/Tempo retention expired, sampling dropped traces, or data source tokens lost access, rolling back the dashboard will not bring data back.

## 28. Upgrading from Grafana 11 to 12/13: Migration Workflow

### Phase A — Inventory

1. Verify Grafana server versions in dev/staging/prod.
2. Inventory jobs calling `/api/dashboards/db`, `/api/dashboards/uid/...`.
3. Record owners, data source UIDs, folder UIDs, and dashboard UIDs.
4. Inventory dashboard JSON schemas (classic vs. v2).
5. Record plugins/transformations and query data source versions.
6. Back up definitions and inspect history/permissions.

### Phase B — Read-Only Verification on New API (Grafana 12+)

7. Open `/swagger` on each Grafana instance.
8. Pick `dashboard.grafana.app/v1` for existing classic JSON.
9. Identify namespaces for each organization/Cloud stack.
10. Run read-only GET/List and verify UID/folder/tags.
11. Check `status.conversion.failed` when sampling v2.
12. Make zero production updates during this phase.

### Phase C — Migrate Request Contracts

13. Drop legacy `dashboard`/`folderUid`/`overwrite` wrappers.
14. Place the classic object under `spec`, and folder under `metadata.annotations["grafana.app/folder"]`.
15. Set `metadata.name` equal to the desired dashboard UID.
16. Move Create to POST collection; Update to PUT resource URL.
17. Add GET/`resourceVersion` concurrency guards.
18. Update HTTP error handling for 409/422 from the new API.
19. Never force classic JSON into schema v2 without migration tooling and validation.

### Phase D — Testing

20. Stand up candidate dashboards in a lab namespace/folder.
21. Test POST/GET/PUT, paginated list, 409, and 422 (using lab payloads).
22. Test dashboards using Multi/All variables, data links, library panels, and annotations.
23. Verify Prometheus/Loki/Tempo queries in the UI.
24. Test RBAC/folder inheritance, data source Query rights, and tenant access.
25. Compare before–after dashboard screenshots and query outputs.

### Phase E — Rollout

26. Review diffs, archive original payloads, and finalize rollback plans.
27. Allow only one writer per UID at a time.
28. Roll out per dashboard or in small batches.
29. Confirm expected 200/201 codes and run GET readbacks.
30. Monitor query errors and on-call feedback.
31. Retain legacy clients as a transitional rollback option if policy permits.
32. Retire legacy clients only after verifying the new API on live workloads.

## 29. Impact on Metrics/Logs/Traces After Successful API Writes

A 200 PUT confirms only that Grafana accepted the dashboard resource. It **does not guarantee panels execute valid queries**.

| Dashboard Part | Post-Import/Migration Check | Error Symptoms |
|---|---|---|
| Prometheus panels | Metric name, data source UID, PromQL, `$__rate_interval` | No data, wrong service, parse error |
| Loki logs | LogQL selectors, JSON parsers, data source UID | No logs or out-of-scope logs exposed |
| Tempo traces | TraceQL/links, data source UID, trace IDs | Trace missing, wrong tenant, broken links |
| Variables | Names, queries, All/Multi, dependencies | Empty dropdowns, broken query filters |
| Transformations | Field names, joins, calculations, Reduce | Missing columns, skewed error ratios |
| Data links | Target dashboard UID, values, time range | Navigates to wrong dashboard |
| Library panels | References and permissions | Panel missing or unreadable |
| Annotations | Data source and time range | Missing deploy/incident markers |
| Grafana Alerting | Separate rules/evaluations | Never assume dashboard updates updated alerts |
| Permissions | Folder Dashboard access, data source Query | 403 in UI or panels |

### PromQL with Variables Example

~~~promql
sum by (service_name) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      service_name=~"${service:regex}"
    }[$__rate_interval]
  )
)
~~~

If migration altered `templating.list` into `variables` improperly, panels may send literal uninterpolated variable strings or wrong queries. That is a **schema/variable migration bug**, not a Prometheus server failure.

### Checking Trace Correlation

- Do Prometheus exemplars still extract the right trace ID?
- Do Loki derived fields still match regex and target Tempo properly?
- Do data links preserve time range and `service` variable?
- Do Tempo sampling/retention windows explain any unqueryable traces?

Never write "API migration lost traces" simply because a trace lookup fails; check data sources and retention independently.

## 30. Resource API Troubleshooting: Pinpoint the Fault Before Fixing

| Symptom | Possible Cause | Check / Resolution |
|---|---|---|
| `/apis` returns 404 on Grafana 11 | Server lacks new API | Check version; use compatible legacy API |
| GET collection `/apis` 401 | Missing/bad token, proxy auth | Check service account and auth headers |
| GET collection `/apis` 403 | Missing `dashboards:read` or scope | Check RBAC/org/folder |
| POST returns 422 | Classic JSON sent to v2 or invalid schema | Pick v1/classic API or convert to v2 properly |
| POST returns 400 | Missing `metadata`/`spec` or invalid JSON | Validate body against Swagger |
| POST returns 409 | Duplicate UID | GET existing resource; switch to update if intended |
| PUT returns 409 | Concurrent edit since GET | Fetch fresh `resourceVersion` and diff |
| PUT returns unexpected 201 | UID absent and `resourceVersion` omitted | Stop update-only pipeline; check namespace/UID |
| PUT returns 404 | Folder annotation points to missing UID | GET Folder API, fix folder UID |
| GET resource 404 | Wrong namespace or passed `metadata.uid` | Pass `metadata.name` and right namespace |
| GET v2 200 yet strange `spec` | `status.conversion.failed` | Read via `storedVersion` |
| Panels vanish after PUT | Sent abbreviated `spec` instead of full `spec` | Restore from backup/Git/history and retest |
| Dashboard lands in wrong folder | Wrong `grafana.app/folder` | Verify folder UID annotation and permissions |
| PUT returns 403 | Service account lacks write/folder rights | Check scopes and ownership |
| DELETE returns 400 file-provisioned | Dashboard managed by file provider | Edit source of truth instead of forcing deletes |
| Some dashboards missing from List | Unpaginated or missing permissions | Loop `metadata.continue` and check RBAC |
| Pipeline updates on every run | Diff includes server-owned metadata/timestamps | Diff only desired `spec` and managed annotations |
| Pipeline creates duplicates after rename | Generates UID from title each run | Keep `metadata.name` stable |
| Wrong org's dashboard modified | Wrong namespace/org token | Verify org ID, namespace, and token scope |
| Swagger differs from blog snippet | Different Grafana version/API stability | Trust instance Swagger + matching docs |
| Dashboards lose edits after Git Sync | Two writers on same resource or reconcile | Single source of truth; check managed annotations |
| Valid JSON yet Time series No data | Query/data source UID/variable mismatch | Inspect/Explore and test telemetry |
| Tempo link opens wrong target | Data link target UID/variable or tenant mismatch | Compare query params, data source, scope |
| Resource PUT 200 yet Viewer 403 | Folder/dashboard permissions | Test Viewer and folder inheritance |
| Resource PUT 200 yet panel Query 403 | Data source Query/backend permission | Test Prometheus/Loki/Tempo permissions separately |
| Update timed out; retry makes mess | Didn't check state after timeout | GET by UID before retrying |
| History restores inaccurately | Misused `resourceVersion`/`generation` | Use Resource History; PUT old `spec` with current `resourceVersion` |
| API v2 misreads plugin panel | Incompatible query/plugin schema | Stay on v1 or fix in lab after conversion review |
| API lacks a legacy action | No 1:1 replacement yet | Check migration guide; use legacy where unreplaced |

### Five-Layer Debugging Workflow

1. **Transport/auth:** URL/host, TLS, token, HTTP 401/403.
2. **API compatibility:** server version, group/version, namespace, Swagger.
3. **Resource identity/shape:** `metadata.name`, folder UID, v1/v2 `spec`, `resourceVersion`.
4. **Ownership/concurrency:** file provisioning, Git Sync, Terraform, 409 conflicts.
5. **Runtime/telemetry:** panel queries, data source permissions, variables, retention, rendering.

Never try fixing a Layer 2 fault by editing PromQL, and never blame Layer 1 tokens/routes if GET/PUT already succeed while Layer 5 panels fail.

## 31. Version and Operation Compatibility Test Matrix

| ID | Scenario | Expected / PASS Criterion |
|---|---|---|
| V01 | Grafana 11 + `/apis/dashboard.grafana.app/v1` | Do not depend on unsupported API; select legacy |
| V02 | Grafana 12 + classic JSON | Select v1 resource schema |
| V03 | Grafana 13 + classic JSON | Select `/apis` v1 rather than adding `/api` dependencies |
| V04 | Grafana 13 + schema v2 | Select `/apis` v2 and validate `elements`/`layout` |
| V05 | Beta API seen in a blog | Never assume beta is a production contract |
| V06 | Self-managed org ID 1 | Namespace `default` |
| V07 | Self-managed org ID 3 | Namespace `org-3` |
| V08 | Grafana Cloud stack | Stack's `stacks-<ID>` namespace |
| V09 | GET using `metadata.name` | Locates exact resource |
| V10 | GET using internal `metadata.uid` | Never use this identifier in URLs |
| V11 | POST new dashboard | 201; GET verifies exact UID/folder |
| V12 | POST existing UID | 409; never auto-clone |
| V13 | PUT with current `resourceVersion` | 200; `spec` updates accurately |
| V14 | PUT with stale `resourceVersion` | 409; halt and review diff |
| V15 | PUT without RV to absent UID | May 201; update-only pipelines must block |
| V16 | Classic spec sent to v2 | Verify 422/schema error and zero writes |
| V17 | Cross-version conversion read | Check `status.conversion.failed`; fall back to `storedVersion` |
| V18 | List exceeding `limit` | Paginate `continue` across all pages |
| V19 | Missing Folder UID | Never pick another folder silently; handle 404 |
| V20 | File-provisioned resource | Never override/delete source of truth via ad-hoc API |
| V21 | Two concurrent writers | Only one valid update lands; 409 handled safely |
| V22 | Roll back `spec` from history | PUT uses current `resourceVersion`; GET verifies |
| V23 | Viewer opens migrated dashboard | Has View rights and valid data source Query access |
| V24 | Prometheus variables/metrics | Queries right environment/service without missing series |
| V25 | Loki LogQL/derived fields | Logs and trace links target right data source/tenant |
| V26 | Tempo TraceQL/links | Returns expected trace when within retention |
| V27 | Dashboard/panel links | Destination UID, variables, and time range preserved |
| V28 | Rerun unchanged pipeline | NOOP; no needless version bumps |
| V29 | Expired token | 401 classified as auth error; no infinite PUT retries |
| V30 | API request timeout | GET state before retrying Create/Update |

### Definition of PASS

A test PASSES only when **HTTP status matches**, **resource metadata/spec match**, **dashboards render**, and **permissions/data sources behave as expected**. For negative error tests, PASS means the client catches it cleanly and **causes zero unintended overwrites**.

## 32. Lab: Resource API for Grafana Dashboards Across Two Schemas

**Lab environment:** Grafana 12+ (preferably a tested recent release), a service account scoped to a lab folder, a Prometheus data source (Loki/Tempo optional). `curl` and `jq` installed on the lab machine. Use non-sensitive data only. Never run destructive DELETE/PUT calls on production dashboards.

### Phase A — Verify Server, Namespace, and Permissions

1. Record lab Grafana version, edition, and base URL.
2. Open `/swagger` on that instance; verify Dashboard API v1/v2 availability.
3. Determine namespace: `default`, `org-<ID>`, or `stacks-<ID>`.
4. Obtain a service account token from secret management without copying it into documents.
5. Run a read-only GET on the Dashboard collection with `limit=1`.
6. Record HTTP status and check for `DashboardList.items`.
7. If 401/403 occurs, fix token/RBAC before altering URLs.

### Phase B — Create Folder with Explicit UID

8. Use Folder API v1 or lab UI to create folder `API Practice`.
9. Record **folder UID** and distinguish it from title.
10. Confirm dashboard create/write permissions inside the folder.
11. Confirm the folder sits inside the right namespace.
12. Avoid creating duplicate folders across orgs/stacks.

### Phase C — Prepare Classic Dashboard

13. In lab Grafana UI, create a minimal dashboard with one Prometheus `up` panel or demo metric.
14. Add a `service` variable if lab metrics carry that label.
15. Export or GET the full classic JSON of the sample dashboard.
16. Inspect `panels`, `templating.list`, `time`, and `schemaVersion`.
17. Choose a fresh UID `api-lab-classic` for practice.
18. Build a Resource API v1 body: `metadata.name`, `grafana.app/folder`, and full classic `spec`.
19. Validate JSON syntax; verify no secrets/data source credentials appear.

### Phase D — Create and Readback

20. POST `/apis/dashboard.grafana.app/v1/namespaces/{namespace}/dashboards`.
21. Confirm `201 Created`; on `409`, halt and inspect the colliding UID.
22. GET `/dashboards/api-lab-classic`.
23. Verify `metadata.name` matches your UID—never use `metadata.uid`.
24. Verify folder annotation, tags, title, and panels.
25. Record `metadata.resourceVersion` and `metadata.generation`.
26. Open the dashboard in the UI and inspect live panels.

### Phase E — Overwrite-Safe Update

27. GET the full resource and save current `resourceVersion`.
28. Intentionally modify one title or tag while keeping the remaining full `spec` intact.
29. PUT with the matching `metadata.resourceVersion`.
30. Expect `200 OK` on the existing dashboard.
31. Re-GET to verify updated content and bumped `resourceVersion`.
32. Simulate a concurrent update using the stale version in the lab.
33. Expect `409 Conflict`; do not omit `resourceVersion` to force an overwrite.
34. Re-GET, compare diff, and record merge/halt decision.

### Phase F — Compare v1 and v2

35. GET `api-lab-classic` via both v1 and v2.
36. Check `status.conversion.failed` if present.
37. Compare corresponding fields: `panels`/`elements`, `templating`/`variables`, `time`/`timeSettings`.
38. If conversion failed, re-read via `storedVersion` and log details.
39. Never PUT unvalidated v2 specs onto production resources.
40. If the lab supports creating schema v2, create a **separate candidate UID** with a valid v2 spec from Grafana or compatible tooling.
41. Compare rendering, query outputs, variables, and links between both.

### Phase G — Pagination, Errors, Rollback

42. Create extra lab dashboards if approved to test List with a small `limit`.
43. Follow `continue` through the full list; count unique UIDs.
44. Inspect Resource History or Git commits prior to rollback.
45. Roll back a title change using the old `spec` **with the current `resourceVersion`**.
46. Re-GET and verify dashboard rendering.
47. To test 422 or 404, use invalid payloads/UIDs in an **isolated lab**, never targeting production.
48. Do not run DELETE without approval and a restore plan.

### Phase H — Handover and Documentation

49. Run matrix V01–V30 marking PASS/FAIL/NOT APPLICABLE.
50. Record Grafana server version, API group/version, namespace, dashboard UID, folder UID.
51. Archive redacted requests/responses (tokens stripped) and GET readback output.
52. Record Swagger/docs URL and version used in deployment.
53. Write runbooks for 409 stale updates, 422 schema mismatches, and 403 permissions.
54. Establish one single source of truth for the dashboard UID.
55. Hand over rollback plan, approvers, and remaining constraints.

### Evidence Deliverables

| Item | Criterion |
|---|---|
| Server/API compatibility | Accurate Grafana version recorded; v1/v2 matched to schema |
| Namespace | Right org/stack; zero cross-tenant data mixing |
| UID mapping | Uses `metadata.name`, not `metadata.uid` |
| Folder | Uses annotation with valid folder UID |
| Auth | Least-privilege service account; zero token leaks |
| Classic/v2 schema | Each body validated against matching version |
| Create/Update | 201 and 200 match intended semantics |
| ResourceVersion | 409 tested and handled safely |
| Conversion | `status.conversion.failed` checked |
| Pagination | `continue` tokens never skipped |
| Query behavior | Prometheus/Loki/Tempo work post-import |
| Rollback | Reverts via old desired `spec` and current `resourceVersion` |
| GitOps ownership | Clear single source of truth; no multi-writer contention |
| Handover | Redacted evidence, test matrix, and runbook delivered |

## 33. Case Study: Pipeline Migrates Directly to New API and Creates Wrong Dashboard

**Hypothetical context:** A company runs Grafana 11 in staging and Grafana 13 in production. CI uses legacy `/api/dashboards/db` with classic payloads. During an upgrade, an engineer changes the URL path to `/apis/dashboard.grafana.app/v1/namespaces/default/dashboards` while leaving body and retry logic untouched.

### Step 1 — Identify the Error

Legacy request:

~~~http
POST /api/dashboards/db
Content-Type: application/json

{"dashboard":{"uid":"checkout-red","title":"Checkout RED"},"folderUid":"checkout-team","overwrite":true}
~~~

Misconfigured Resource API request:

~~~http
POST /apis/dashboard.grafana.app/v1/namespaces/default/dashboards
Content-Type: application/json

{"dashboard":{"uid":"checkout-red","title":"Checkout RED"},"folderUid":"checkout-team","overwrite":true}
~~~

**Cause:** Resource API expects `metadata` and `spec`, rejecting the legacy wrapper contract.

### Step 2 — One Fix Is Not Enough

The engineer wraps JSON into `spec`, yet their PUT script ends the URL with internal `metadata.uid`. The existing resource is not found. Because the script omits `resourceVersion`, a PUT to a mismatched UID URL can create a duplicate resource (201) instead of updating the intended one.

### Step 3 — Proper Remediation

1. Read server version and the organization's exact namespace.
2. Pick `dashboard.grafana.app/v1` because source data is classic.
3. GET the existing dashboard by **`metadata.name`/Grafana UID**.
4. Build request with `metadata.name`, `resourceVersion`, `annotations["grafana.app/folder"]`, and full `spec`.
5. PUT to the URL matching `metadata.name`, requiring status 200 for update-only.
6. On 409, review concurrent edits; on 201, treat as unexpected create.
7. GET after PUT to confirm folder UID/panels/tags/variables and permissions.
8. Run smoke tests on Prometheus/Loki/Tempo panels.

### Lesson Learned

You cannot "migrate APIs" by **swapping hostnames or URLs alone**. You must migrate HTTP methods, body schemas, resource identifiers, concurrency semantics, error handling, and verification workflows together.

## 34. Self-Assessment Questions

1. Why are Grafana version, API version, and dashboard `schemaVersion` three distinct concepts?
2. Can Grafana 11 use Dashboard Resource API v1 per current documentation?
3. Starting in Grafana 13, what is the status of legacy `/api`? Is it disabled immediately?
4. When should you pick `dashboard.grafana.app/v1`?
5. Which `spec` fields differ between `dashboard.grafana.app/v2` and v1?
6. Why shouldn't you use `v1beta1` just because a blog post did?
7. Which deployments use namespaces `default`, `org-<ID>`, and `stacks-<ID>`?
8. Is a Grafana namespace the same as a Kubernetes namespace or a Loki tenant?
9. Which field belongs at the end of a resource API URL: `metadata.name` or `metadata.uid`?
10. What is `metadata.uid` used for? Why is it not the dashboard UID?
11. How does `metadata.resourceVersion` differ from `metadata.generation`?
12. Can classic dashboard `spec.version` replace `resourceVersion`?
13. How does API v1's request body differ from legacy `/api/dashboards/db`?
14. How is legacy `folderUid` represented in the Resource API?
15. Why must folders be created/verified before POSTing a Dashboard?
16. When do you use POST collection vs. PUT object?
17. Why must PUT without `resourceVersion` check for status 201?
18. If POST returns 409, what should a pipeline do instead of appending suffixes to UIDs?
19. If PUT returns 409, why must you never blindly retry?
20. Why does GET v2 returning HTTP 200 not guarantee `spec` is usable?
21. When is `status.conversion.storedVersion` used?
22. What does `metadata.continue` mean in Dashboard List responses?
23. Why must audit scripts never read only the first page?
24. Should file-provisioned dashboards be mutated via direct API calls?
25. Why is having two controllers write the same UID risky?
26. How do Resource History and legacy Dashboard Versions differ in version identifiers?
27. How do you roll back a historical `spec` without sending a stale `resourceVersion`?
28. Why doesn't a `dashboards:write` token automatically allow querying Loki?
29. Why does PUT 200 not prove Prometheus/Loki/Tempo panels work?
30. When an API request times out, why must you GET by UID before retrying?
31. When is keeping classic schema on Grafana 13 preferable to migrating to v2?
32. What information must be recorded in change records to trace API compatibility?

## 35. Pre-Release Checklist for API-Managed Dashboards

1. **Know the Grafana server version:** do not rely on newer docs when targeting Grafana 11.
2. **Pick the right API generation:** legacy `/api` vs. resource `/apis`.
3. **Prefer stable APIs:** `v1` classic or `v2` new schema on supporting Grafana releases.
4. **Match payload schemas:** never send legacy `dashboard` wrappers to `/apis`.
5. **Exact namespace:** `default`, `org-<ID>`, or `stacks-<ID>`.
6. **Use `metadata.name`:** never pass internal `metadata.uid` in API URLs.
7. **Keep dashboard UIDs stable:** prevent broken links/runbooks and accidental duplicates.
8. **Verify folder UID:** `grafana.app/folder` annotation and folder permissions match.
9. **Use a scoped service account:** tokens stored in a secret store.
10. **GET before PUT:** confirm existence and capture `resourceVersion`.
11. **Diff before writing:** PUT only when intended `spec`/annotations changed.
12. **Do not round-trip server-owned fields:** omit `status`, `managedFields`, `metadata.uid`, `generation`.
13. **Never drop panels:** send a complete valid `spec`, never abbreviated sample JSON to production.
14. **Check conversion:** inspect `status.conversion.failed` before using cross-version specs.
15. **Handle 409 cleanly:** re-GET, review conflict, never blind-overwrite.
16. **Distinguish 200 and 201:** update-only flows must reject silent upserts.
17. **Distinguish 400/422:** inspect JSON shape vs. dashboard schema.
18. **Distinguish 401/403/404:** auth, RBAC, folder, namespace, and UID.
19. **Paginate full lists:** follow `metadata.continue`.
20. **Single writer:** assign one source of truth per UID.
21. **Check managed resources:** inspect file provisioning, Terraform, or Git Sync before direct PUTs.
22. **Keep versioned backups:** Resource History / Git commits ready for rollback.
23. **No reckless deletes:** DELETE requires owner approval and restore plans.
24. **UI smoke test:** rendering, variables, and layout accurate.
25. **Telemetry smoke test:** Prometheus/Loki/Tempo point to right data sources/tenants.
26. **Link smoke test:** data links/exemplars/logs-to-traces preserve UID/time/variables.
27. **Check permissions:** Viewer Dashboard View and Data Source Query checked independently.
28. **Check performance:** refresh/query loads and time ranges checked after schema/plugin shifts.
29. **Update docs:** record version/namespace/API path/schema/UID/source-of-truth.
30. **Test pre-production:** lab/staging positive and negative tests plus approved rollback.

**Key takeaway:** Grafana resource APIs bind tightly to **server version and dashboard format**. On Grafana 12+, use `dashboard.grafana.app/v1` for classic JSON and `v2` for the newer schema; Grafana 13 deprecates legacy `/api` without disabling it overnight. Resources are addressed by **`metadata.name`**, not `metadata.uid`; folders live in annotations; `resourceVersion` guards against concurrent overwrites. Verify live contracts via Swagger, halt when conversion fails, separate Create from Update, and verify dashboards alongside Prometheus/Loki/Tempo data after every deploy.

### Official References

- [Grafana — HTTP API reference](https://grafana.com/docs/grafana/latest/developer-resources/api-reference/http-api/).
- [Grafana — New HTTP API structure, namespaces and metadata](https://grafana.com/docs/grafana/latest/developer-resources/api-reference/http-api/apis/).
- [Grafana — Dashboard HTTP API: v1, v2, create, update, list and errors](https://grafana.com/docs/grafana/latest/developer-resources/api-reference/http-api/dashboard/).
- [Grafana — Folder HTTP API](https://grafana.com/docs/grafana/latest/developer-resources/api-reference/http-api/folder/).
- [Grafana — Migrate to the new Grafana APIs](https://grafana.com/docs/grafana/latest/developer-resources/api-reference/http-api/apis-migration/).
- [Grafana — Resource History HTTP API](https://grafana.com/docs/grafana/latest/developer-resources/api-reference/http-api/resource-history/).
- [Grafana — API example: service accounts and dashboards](https://grafana.com/docs/grafana/latest/developer-resources/api-reference/http-api/examples/create-api-tokens-for-org/).
- [Grafana — Dashboard provisioning](https://grafana.com/docs/grafana/latest/administration/provisioning/).
- [Grafana — Dashboard JSON model](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/view-dashboard-json-model/).
- [Grafana — Datasources and dashboard queries](https://grafana.com/docs/grafana/latest/datasources/).
- [Grafana — Role-based access control](https://grafana.com/docs/grafana/latest/administration/roles-and-permissions/access-control/).
- [Grafana Loki — LogQL](https://grafana.com/docs/loki/latest/query/log_queries/).
- [Grafana Tempo — TraceQL](https://grafana.com/docs/tempo/latest/traceql/).
