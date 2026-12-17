# Deploying a Sample Application and Building an Endpoint and Role Inventory

## 1. Objective: Observing the Application Before Security Scanning

You have been assigned to lead security testing for an order management API. The team deploys a staging application and wants to use **Semgrep, CodeQL, and OWASP ZAP** in CI/CD. However, without knowing how many endpoints exist, which methods are supported, which data customers are allowed to view, and what permissions admins hold, a report showing `0 High alerts` says nothing about coverage.

This lab belongs to the **Hands-On Exercises** chapter of the **DEVSECOPS_SAST_DAST** module (distinguishing SAST from DAST; verifying vulnerabilities with Semgrep, CodeQL, OWASP ZAP, and CI/CD). The direct topic is **"Deploying a Sample Application and Building an Endpoint and Role Inventory."** We will stand up a small API, compare source code against the OpenAPI specification and live requests/responses, build an **operation × role × resource** matrix, and prepare data for SAST/DAST.

**Acceptance deliverables:**

1. Lab application running in Docker, exposed only via `127.0.0.1:8081` on the learner's machine.
2. Exact list of **8 method-path operations** across **7 path templates**.
3. Four simulated principals: guest, Alice, Bob, and admin; two tenants north/south.
4. GET/POST matrix with positive and negative controls for resource access.
5. OpenAPI matching source; reconciliation table of spec → traffic → permissions.
6. CSV inventory, test matrix, and run manifest with concrete evidence.
7. List of coverage gaps, safe ZAP scope, and identified SAST limitations.
8. Ready/not-ready criteria for subsequent CI/CD stages.

> **Safety boundary:** Use only on a machine/VM/container you own or are authorized to use; do not point scanners at production, third-party systems, real IdPs, or user data. Do not active-scan POST or state-changing endpoints without fixture reset capability. All hostnames, accounts, orders, projects, and results in this lesson are examples, not executed outputs.

## 2. Lab Diagram and Trust Boundaries

```mermaid
flowchart LR
    U["Learner / curl.exe / ZAP proxy"] --> H["127.0.0.1:8081"]
    H --> D["Docker port mapping"]
    D --> A["Python HTTP lab :8080"]
    A --> F["In-memory Orders / Projects / Tasks"]
    S["Semgrep / CodeQL"] --> SRC["Source app.py"]
    SPEC["openapi.yaml"] -.-> A
    A -. "HTTP evidence" .-> E["Endpoint + role ledger"]
```

The sample app uses a **header-based identity selector `X-Lab-User`** to focus on the permission matrix; the caller supplies the header, so this is **not secure authentication**. Never use this model in a real application. In production APIs, identity must be verified by a trusted server/gateway via session/OIDC/JWT or an equivalent standard mechanism; permissions are re-checked on the backend.

**Two permission layers to separate:**

- **Role/function-level:** guest only reads public routes; customer cannot call admin summary.
- **Object/tenant-level:** Alice only reads north-tenant orders/tasks, Bob south-tenant; admin reads both per lab policy.

POST only creates orders in RAM without a database, payment, email, or external callbacks. Restarting the container resets all fixtures.

## 3. Preparation and Scoping

| Requirement | Check | Condition |
|---|---|---|
| Docker Engine/Desktop | `docker version` | Working engine and build permissions. |
| Docker Compose V2 | `docker compose version` | Supports `compose up --build`. |
| Lab machine | Clear ownership/authorization | Do not use out-of-scope VPS/production. |
| Host port | `127.0.0.1:8081` unused | Do not publish to LAN. |
| HTTP client | PowerShell `curl.exe`/Invoke-RestMethod or other curl | Inspect status, headers, JSON. |
| SAST | Semgrep/CodeQL if installed separately | Not required to build the inventory. |
| DAST | OWASP ZAP with OpenAPI add-on if available | Use only within approved scope. |

In Windows PowerShell 5.1, invoke `curl.exe` instead of the `curl` alias which may point to `Invoke-WebRequest`. `docker compose` syntax can vary across versions; verify on the lab machine. Base Docker images must be pinned by digest in real CI.

## 4. Workspace Structure Created by the **Learner** Outside the Module

```text
api-inventory-lab/
  Dockerfile
  compose.yaml
  app.py
  openapi.yaml
  evidence/
    run-manifest.yaml
    endpoints.csv
    role-matrix.csv
    requests-redacted.txt
```

These files are **created by the learner in a separate lab**; this Markdown lesson is a guide and does not create those files inside the module repository. Do not push artifacts containing cookies, headers, or PII to public code repositories.

```yaml
# evidence/run-manifest.yaml: lab governance template, not a scanner config.
run_id: "API-INVENTORY-004"
environment: "local-container-only"
origin: "http://127.0.0.1:8081"
source_revision: "local-demo-v1"
expected_operations: 8
test_principals: ["guest", "alice", "bob", "admin"]
test_tenants: ["north", "south"]
identity_method: "SPOOFABLE_LAB_HEADER_ONLY"
active_scan_authorized: false
state: "PREPARING"
```

## 5. Dockerfile: Non-Root, Zero External Library Dependencies

Create `Dockerfile`:

```dockerfile
FROM python:3.12-slim

WORKDIR /srv
COPY app.py /srv/app.py

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

USER 10001:10001
EXPOSE 8080

CMD ["python", "-u", "/srv/app.py"]
```

The application uses only the Python standard library, avoiding Flask or database installations. The image tag `python:3.12-slim` is illustrative and **not strictly reproducible** since tags move; in CI, pick a reviewed image/architecture/version, pin its digest, and scan the base image.

## 6. Compose: Publish to Loopback Only

Create `compose.yaml`:

```yaml
name: api-inventory-lab

services:
  api:
    build:
      context: .
    image: api-inventory-lab:local
    init: true
    ports:
      - "127.0.0.1:8081:8080"
    read_only: true
    cap_drop: ["ALL"]
    security_opt:
      - no-new-privileges:true
    tmpfs:
      - /tmp:rw,nosuid,noexec,size=16m
    pids_limit: 64
    mem_limit: 256m
    environment:
      PYTHONDONTWRITEBYTECODE: "1"
      PYTHONUNBUFFERED: "1"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health', timeout=2).read()"
      interval: 5s
      timeout: 3s
      retries: 8
```

Explanation:

- Mapping `127.0.0.1:8081:8080` intentionally avoids publishing on all interfaces.
- `read_only`, `cap_drop`, and UID 10001 reduce unnecessary privileges.
- Small RAM/process budgets; the app does not need disk writes.
- Healthcheck calls only GET /health from inside the container.
- `init` manages process signals and does not replace cleanup commands.

**Check `docker compose port api 8080` before sending requests.** Docker Desktop/Engine and firewall behavior vary; if the environment inadvertently allows LAN connections, stop the lab. A Docker bridge may still permit outbound traffic, so do not treat loopback port mapping as an absolute egress block.


## 7. Complete Source Code: `app.py`

Create `app.py`. The code has **8 method/path operations**, two tenants, and calls no external network services. `X-Lab-User` is a **spoofable identity simulator**, strictly unfit for production.

```python
import json
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Lock
from urllib.parse import urlsplit

USERS = {
    "alice": {"id": "alice", "role": "customer", "tenant": "north"},
    "bob": {"id": "bob", "role": "customer", "tenant": "south"},
    "admin": {"id": "admin", "role": "admin", "tenant": None},
}
ORDERS = {
    "A-101": {"id": "A-101", "tenant": "north",
              "owner": "alice", "item": "notebook"},
    "B-201": {"id": "B-201", "tenant": "south",
              "owner": "bob", "item": "pen"},
}
PROJECTS = {
    "PA": {"id": "PA", "tenant": "north"},
    "PB": {"id": "PB", "tenant": "south"},
}
TASKS = {
    "TA-1": {"id": "TA-1", "project": "PA", "title": "review A"},
    "TB-1": {"id": "TB-1", "project": "PB", "title": "review B"},
}
LOCK = Lock()
NEXT_ID = 1


class Handler(BaseHTTPRequestHandler):
    def send_json(self, status, payload, extra=None):
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(raw)))
        for key, value in (extra or {}).items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(raw)

    def require_user(self):
        # This header is NOT real authentication.
        actor = USERS.get(self.headers.get("X-Lab-User", "").strip())
        if actor is None:
            self.send_json(401, {"error": "lab_user_required"})
        return actor

    @staticmethod
    def can_read(actor, resource):
        return (
            actor["role"] == "admin"
            or actor["tenant"] == resource["tenant"]
        )

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/health":
            return self.send_json(200, {"status": "ok"})
        if path == "/api/v1/catalog":
            return self.send_json(200, {"items": ["notebook", "pen"]})

        if path == "/api/v1/me":
            actor = self.require_user()
            if actor is None:
                return
            return self.send_json(200, actor)

        if path == "/api/v1/orders":
            actor = self.require_user()
            if actor is None:
                return
            with LOCK:
                rows = [
                    row.copy() for row in ORDERS.values()
                    if self.can_read(actor, row)
                ]
            return self.send_json(200, {"orders": rows})

        match = re.fullmatch(r"/api/v1/orders/([^/]+)", path)
        if match:
            actor = self.require_user()
            if actor is None:
                return
            with LOCK:
                row = ORDERS.get(match.group(1))
                result = row.copy() if row else None
            if result is None or not self.can_read(actor, result):
                return self.send_json(404, {"error": "not_found"})
            return self.send_json(200, result)

        match = re.fullmatch(
            r"/api/v1/projects/([^/]+)/tasks/([^/]+)", path
        )
        if match:
            actor = self.require_user()
            if actor is None:
                return
            project = PROJECTS.get(match.group(1))
            task = TASKS.get(match.group(2))
            if (
                project is None or task is None
                or task["project"] != project["id"]
                or not self.can_read(actor, project)
            ):
                return self.send_json(404, {"error": "not_found"})
            return self.send_json(200, task)

        if path == "/api/v1/admin/summary":
            actor = self.require_user()
            if actor is None:
                return
            if actor["role"] != "admin":
                return self.send_json(403, {"error": "forbidden"})
            with LOCK:
                count = len(ORDERS)
            return self.send_json(200, {"orderCount": count})

        return self.send_json(404, {"error": "not_found"})

    def do_POST(self):
        global NEXT_ID
        path = urlsplit(self.path).path
        if path != "/api/v1/orders":
            return self.send_json(404, {"error": "not_found"})

        actor = self.require_user()
        if actor is None:
            return
        if actor["role"] != "customer":
            return self.send_json(403, {"error": "forbidden"})

        if not self.headers.get("Content-Type", "").startswith(
            "application/json"
        ):
            return self.send_json(415, {"error": "json_required"})

        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 1 <= size <= 2048:
                return self.send_json(413, {"error": "body_size"})
            payload = json.loads(self.rfile.read(size).decode("utf-8"))
            if not isinstance(payload, dict):
                return self.send_json(400, {"error": "object_required"})
            item = payload.get("item")
            if not isinstance(item, str) or not 1 <= len(item) <= 60:
                return self.send_json(400, {"error": "invalid_item"})
        except (ValueError, UnicodeDecodeError, json.JSONDecodeError):
            return self.send_json(400, {"error": "invalid_json"})

        with LOCK:
            order_id = f"LAB-{NEXT_ID:03d}"
            NEXT_ID += 1
            row = {
                "id": order_id,
                "tenant": actor["tenant"],
                "owner": actor["id"],
                "item": item,
            }
            ORDERS[order_id] = row
        return self.send_json(
            201, row, {"Location": f"/api/v1/orders/{order_id}"}
        )


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
```

### 7.1. Explaining the Code's Authorization Logic

- Public `/health` and `/catalog` require no identity.
- `/me` echoes the selected actor, useful for verifying lab roles.
- `/orders` and `/orders/{id}` filter data by tenant; admin sees all.
- Foreign orders return **404** so object existence is not disclosed to another tenant.
- Nested tasks check **task belongs to project** and **project belongs to tenant**.
- `/admin/summary` allows only admin; customers receive **403**.
- POST restricts to customer role, JSON body, and stores data in RAM under a `Lock`.

### 7.2. What the Application Lacks

There is no real authentication, TLS/production sessions, OIDC/JWT, CSRF, persistent DB, rate limiting, production observability, reverse proxy, or audit pipeline. Because a client can change `X-Lab-User: alice` to `admin`, this example is **not for testing anti-spoofing**; it only shows authorization decisions once an actor has been selected.

## 8. Starting and Checking the Container

Run inside `api-inventory-lab`:

```powershell
docker compose config
docker compose up --build -d
docker compose ps
docker compose port api 8080
docker compose logs --tail 30 api
```

Expect the container running/healthy and published port `127.0.0.1:8081`. If the port is taken, choose **another loopback port** and update all URLs consistently. Never switch to `0.0.0.0`.

```powershell
$Base = "http://127.0.0.1:8081"
curl.exe -sS -i "$Base/health"
curl.exe -sS -i "$Base/api/v1/catalog"
```

Health expects `200` with JSON `{"status":"ok"}`. Do not compare a fixed Content-Length header; the BaseHTTPRequestHandler demo may respond with HTTP/1.0. If responses fail, check `docker compose logs api` before proceeding.

## 9. Identities and Two Synthetic Tenants

| Principal | Role | Tenant | Simulated Permissions |
|---|---|---|---|
| guest | No identity selected | None | GET /health and /catalog. |
| alice | customer | north | Read/create north orders; read north projects/tasks. |
| bob | customer | south | Read/create south orders; read south projects/tasks. |
| admin | admin | No tenant bound | Read both tenants and admin summary; **cannot create orders**. |

```powershell
curl.exe -sS -i "$Base/api/v1/me"
curl.exe -sS -i "$Base/api/v1/me" -H "X-Lab-User: alice"
curl.exe -sS -i "$Base/api/v1/me" -H "X-Lab-User: bob"
curl.exe -sS -i "$Base/api/v1/me" -H "X-Lab-User: admin"
```

Guest returns **401**; Alice/Bob/admin return **200** with matching `id`, `role`, and `tenant`. This is a **positive control for the identity simulator**, not proof of real login.

## 10. Fixture Map: Knowing Who Owns Each Resource

| Type | ID | Tenant | Relationship |
|---|---|---|---|
| Order | `A-101` | north | Owner Alice. |
| Order | `B-201` | south | Owner Bob. |
| Project | `PA` | north | Parent A. |
| Project | `PB` | south | Parent B. |
| Task | `TA-1` | north | Belongs to project PA. |
| Task | `TB-1` | south | Belongs to project PB. |
| New order | `LAB-001` onward | By creating user | In RAM only; resets on restart. |

If Bob→A-101 returns 404 while Alice→A-101 also returns 404, that may be a **broken fixture**, not proof of good authorization. Always verify the positive owner control before the negative cross-tenant control.

## 11. Host, Path Template, and Operation

```text
Origin:         http://127.0.0.1:8081
API base path:  /api/v1
Path template:  /api/v1/orders/{orderId}
Concrete URLs:  /api/v1/orders/A-101
                /api/v1/orders/B-201
Operations:     GET /api/v1/orders
                POST /api/v1/orders
```

- **Route template** is the normalized path.
- **Operation** is `HTTP method × path template`.
- **Authorization test case** adds principal, owner/tenant, state, and expected assertion.

Two order IDs do not create two endpoints. However, GET and POST on the same path are **two distinct operations**.

## 12. Standard Inventory: 8 Operations and 7 Paths

| # | Method | Path Template | Purpose |
|---:|---|---|---|
| 1 | GET | `/health` | Public readiness. |
| 2 | GET | `/api/v1/catalog` | Public catalog. |
| 3 | GET | `/api/v1/me` | Identity probe. |
| 4 | GET | `/api/v1/orders` | Tenant list. |
| 5 | GET | `/api/v1/orders/{orderId}` | Object-level authorization. |
| 6 | POST | `/api/v1/orders` | Create order in-memory. |
| 7 | GET | `/api/v1/projects/{projectId}/tasks/{taskId}` | Nested object authorization. |
| 8 | GET | `/api/v1/admin/summary` | Admin function. |

This is the **expected inventory from source**, not a ZAP observation report. Distinguish between **declared**, **requested**, **reached backend**, and **permission-verified**.

## 13. Operation × Role Matrix

| Operation | Guest | Alice | Bob | Admin |
|---|---|---|---|---|
| GET `/health` | 200 | 200 | 200 | 200 |
| GET `/api/v1/catalog` | 200 | 200 | 200 | 200 |
| GET `/api/v1/me` | 401 | 200 | 200 | 200 |
| GET `/api/v1/orders` | 401 | 200 own | 200 own | 200 all |
| GET `/api/v1/orders/{id}` | 401 | 200 own / 404 foreign | 200 own / 404 foreign | 200 existing |
| POST `/api/v1/orders` | 401 | 201 | 201 | 403 |
| GET `/api/v1/projects/{p}/tasks/{t}` | 401 | 200 own / 404 foreign | 200 own / 404 foreign | 200 existing |
| GET `/api/v1/admin/summary` | 401 | 403 | 403 | 200 |

For GET by ID, a cell marked "own/foreign" represents **two or more test cases**, so 8×4=32 basic cells are not enough to claim complete object-logic coverage.

## 14. Verifying Public Endpoints and Role Probes

```powershell
curl.exe -sS -i "$Base/health"
curl.exe -sS -i "$Base/api/v1/catalog"
curl.exe -sS -i "$Base/api/v1/me" -H "X-Lab-User: alice"
curl.exe -sS -i "$Base/api/v1/me" -H "X-Lab-User: bob"
curl.exe -sS -i "$Base/api/v1/me" -H "X-Lab-User: admin"
curl.exe -sS -i "$Base/api/v1/me"
```

For each case, record `status`, `Content-Type`, JSON fields, and principal. In an API with real authentication, probes must use valid tokens/sessions; this demo reflects header mapping only.

## 15. Verifying List Ownership by Response Body

```powershell
curl.exe -sS -i "$Base/api/v1/orders" -H "X-Lab-User: alice"
curl.exe -sS -i "$Base/api/v1/orders" -H "X-Lab-User: bob"
curl.exe -sS -i "$Base/api/v1/orders" -H "X-Lab-User: admin"
curl.exe -sS -i "$Base/api/v1/orders"
```

Alice gets 200 with `A-101` and **not** `B-201`. Bob gets the reverse. Admin sees both; guest gets 401. **Status 200 alone is insufficient**: check that the response contains no cross-tenant records.

## 16. Verifying BOLA Across Two Orders

```powershell
curl.exe -sS -i "$Base/api/v1/orders/A-101" -H "X-Lab-User: alice"
curl.exe -sS -i "$Base/api/v1/orders/B-201" -H "X-Lab-User: alice"

curl.exe -sS -i "$Base/api/v1/orders/B-201" -H "X-Lab-User: bob"
curl.exe -sS -i "$Base/api/v1/orders/A-101" -H "X-Lab-User: bob"

curl.exe -sS -i "$Base/api/v1/orders/A-101" -H "X-Lab-User: admin"
curl.exe -sS -i "$Base/api/v1/orders/B-201" -H "X-Lab-User: admin"
```

| Actor | A-101 | B-201 |
|---|---|---|
| Alice | 200 own | 404 foreign |
| Bob | 404 foreign | 200 own |
| Admin | 200 | 200 |
| Guest | 401 | 401 |

404 is the **lab's** policy of "not disclosing foreign resources"; other APIs may intentionally return 403. Always grade against actual policy and confirm the object exists via a positive control.


## 17. Nested Resources: Parent-Child Relations and Tenant Permissions

```powershell
curl.exe -sS -i "$Base/api/v1/projects/PA/tasks/TA-1" -H "X-Lab-User: alice"
curl.exe -sS -i "$Base/api/v1/projects/PA/tasks/TA-1" -H "X-Lab-User: bob"
curl.exe -sS -i "$Base/api/v1/projects/PB/tasks/TB-1" -H "X-Lab-User: bob"
curl.exe -sS -i "$Base/api/v1/projects/PB/tasks/TB-1" -H "X-Lab-User: alice"
curl.exe -sS -i "$Base/api/v1/projects/PB/tasks/TA-1" -H "X-Lab-User: admin"
```

Two positive own cases expect **200**; two cross-tenant cases expect **404**; parent mismatch `PB/TA-1` expects **404 even for admin**. The rule has three checks: task exists, task belongs to the right project, and actor is allowed to view the tenant (or is admin). Do not conflate **parent-child integrity** with **tenant ownership**.

## 18. Function-Level Authorization: Admin Route

```powershell
curl.exe -sS -i "$Base/api/v1/admin/summary"
curl.exe -sS -i "$Base/api/v1/admin/summary" -H "X-Lab-User: alice"
curl.exe -sS -i "$Base/api/v1/admin/summary" -H "X-Lab-User: bob"
curl.exe -sS -i "$Base/api/v1/admin/summary" -H "X-Lab-User: admin"
```

Guest expects **401**, Alice/Bob **403**, admin **200** with `orderCount`. **BFLA** (Broken Function Level Authorization) differs from **BOLA** (Broken Object Level Authorization): customers cannot invoke admin functions, whereas customers can call GET order yet cannot read another tenant's objects. OWASP API Top 10 2023 separates these two categories.

## 19. State-Changing POST: Synthetic Data Only

`POST /api/v1/orders` creates an order in RAM. Send a single manual request; **do not run unrestricted active scans** on this route:

```powershell
$Body = '{"item":"lab-only-note"}'
Invoke-RestMethod `
  -Uri "$Base/api/v1/orders" `
  -Method Post `
  -ContentType "application/json" `
  -Headers @{ "X-Lab-User" = "alice" } `
  -Body $Body
```

Expect `201 Created`, body containing owner Alice, tenant north, and ID `LAB-001` if no new order existed in the container yet. **Always read the actual ID from the response**, because repeated POSTs increment the sequence. Negative controls:

```powershell
curl.exe -sS -i -X POST "$Base/api/v1/orders" -H "X-Lab-User: admin"
curl.exe -sS -i -X POST "$Base/api/v1/orders"
```

Admin receives **403**, guest receives **401**. In this code, the role check happens before JSON parsing, so these two requests need no body to hit the policy check; real systems may order validation differently.

To reset fixtures:

```powershell
docker compose restart api
curl.exe -sS "$Base/api/v1/orders" -H "X-Lab-User: admin"
```

After restart, only `A-101` and `B-201` remain. This is cleanup for an in-memory lab; **never treat restarts as data deletion in production**.

## 20. HTTP Status Codes and Mini-Server Limitations

| Status | Meaning in Lab | Do Not Infer |
|---|---|---|
| 200 | GET succeeded, valid JSON. | Production anti-spoofing is solid. |
| 201 | Order created in RAM. | Persisted to database. |
| 400 | Invalid JSON/item. | All validation is complete. |
| 401 | Missing valid demo actor. | Real authentication was tested. |
| 403 | Actor present, role cannot call function. | Foreign object does not exist. |
| 404 | Route/ID absent or foreign object hidden. | Valid denial without verifying owner fixture. |
| 413/415 | Body length/content type rejected. | All resource limits are secure. |
| 405/501 | Unsupported or unimplemented method. | All frameworks return identical statuses. |

**Limitation:** `BaseHTTPRequestHandler` may return **501** for unimplemented PUT/DELETE, while `do_POST` returns **404** when the path is not `/api/v1/orders`, rather than 405. Do not use this mini-app to evaluate full HTTP method hardening; only inventory the 8 GET/POST operations.


## 21. Writing an OpenAPI Contract to Cross-Check Source and Runtime

Create `openapi.yaml`. It describes the exact **8 operations** in the code. `x-lab-roles` is a **lesson-defined vendor extension**, not an authorization rule automatically understood by ZAP.

```yaml
openapi: 3.0.3
info:
  title: Orders Inventory Lab API
  version: "1.0.0-lab"
  description: "Only for local endpoint and role inventory training."
servers:
  - url: http://127.0.0.1:8081
paths:
  /health:
    get:
      operationId: getHealth
      x-lab-roles: [guest, customer, admin]
      responses:
        "200": {description: "Health JSON"}
  /api/v1/catalog:
    get:
      operationId: listCatalog
      x-lab-roles: [guest, customer, admin]
      responses:
        "200": {description: "Public catalog"}
  /api/v1/me:
    get:
      operationId: getLabActor
      x-lab-roles: [customer, admin]
      parameters:
        - $ref: "#/components/parameters/LabUser"
      responses:
        "200": {description: "Selected lab actor"}
        "401": {description: "No recognized actor"}
  /api/v1/orders:
    parameters:
      - $ref: "#/components/parameters/LabUser"
    get:
      operationId: listOrders
      x-lab-roles: [customer, admin]
      responses:
        "200": {description: "Tenant-visible orders"}
        "401": {description: "No recognized actor"}
    post:
      operationId: createOrder
      x-lab-roles: [customer]
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [item]
              properties:
                item: {type: string, minLength: 1, maxLength: 60}
      responses:
        "201": {description: "Created only in lab RAM"}
        "401": {description: "No recognized actor"}
        "403": {description: "Actor cannot create order"}
  /api/v1/orders/{orderId}:
    get:
      operationId: getOrder
      x-lab-roles: [customer, admin]
      parameters:
        - $ref: "#/components/parameters/LabUser"
        - name: orderId
          in: path
          required: true
          schema: {type: string}
          example: A-101
      responses:
        "200": {description: "Visible order"}
        "401": {description: "No recognized actor"}
        "404": {description: "Absent or foreign"}
  /api/v1/projects/{projectId}/tasks/{taskId}:
    get:
      operationId: getProjectTask
      x-lab-roles: [customer, admin]
      parameters:
        - $ref: "#/components/parameters/LabUser"
        - name: projectId
          in: path
          required: true
          schema: {type: string}
          example: PA
        - name: taskId
          in: path
          required: true
          schema: {type: string}
          example: TA-1
      responses:
        "200": {description: "Visible child task"}
        "401": {description: "No recognized actor"}
        "404": {description: "Absent/foreign/parent mismatch"}
  /api/v1/admin/summary:
    get:
      operationId: getAdminSummary
      x-lab-roles: [admin]
      parameters:
        - $ref: "#/components/parameters/LabUser"
      responses:
        "200": {description: "Admin summary"}
        "401": {description: "No recognized actor"}
        "403": {description: "Customer forbidden"}
components:
  parameters:
    LabUser:
      name: X-Lab-User
      in: header
      required: false
      description: "Spoofable lab identity simulator only."
      schema:
        type: string
        enum: [alice, bob, admin]
```

Never declare `X-Lab-User` as a production authentication mechanism. `x-lab-roles` is only metadata for learners/CSVs, not something a SAST/DAST tool automatically enforces. The OpenAPI spec here also simplifies response schemas; real APIs should define full response bodies, trustworthy auth securitySchemes, and complete error states.

## 22. Three Verification Sources: Code, OpenAPI, Traffic

| Source | What It Tells You | What It Does Not Prove |
|---|---|---|
| Source `do_GET`/`do_POST` | Routes/methods and where role guards sit. | Exact build actually deployed. |
| OpenAPI `operationId` | Contract and parameter examples. | Every operation was called, has fixtures, and enforces roles. |
| Curl/ZAP HTTP History | A request was sent and got a response. | Every role/object policy was tested. |
| Positive/negative controls | Assertions by tenant/object and principal. | System-wide security outside that scope. |

If source has 8 operations while OpenAPI has only 7, record `SPEC_GAP`. If spec has 8 while traffic has only 6, record `OBSERVATION_GAP`. Never delete the two missing operations from the denominator just to report 100% coverage.

## 23. Endpoint Inventory CSV

Sample `evidence/endpoints.csv`; each row is a **method + path template**, not yet empirical test results:

```csv
service,method,path_template,public,allowed_roles,object_policy,fixture,operation_id,source_ref,observed,state
orders-lab,GET,/health,true,guest|customer|admin,none,none,getHealth,do_GET,,PENDING
orders-lab,GET,/api/v1/catalog,true,guest|customer|admin,none,none,listCatalog,do_GET,,PENDING
orders-lab,GET,/api/v1/me,false,customer|admin,actor_probe,alice|bob|admin,getLabActor,do_GET,,PENDING
orders-lab,GET,/api/v1/orders,false,customer|admin,tenant_filter,A-101|B-201,listOrders,do_GET,,PENDING
orders-lab,GET,/api/v1/orders/{orderId},false,customer|admin,object_tenant,A-101|B-201,getOrder,do_GET,,PENDING
orders-lab,POST,/api/v1/orders,false,customer,create_in_own_tenant,in-memory,createOrder,do_POST,,PENDING
orders-lab,GET,/api/v1/projects/{projectId}/tasks/{taskId},false,customer|admin,parent_and_tenant,PA/TA-1|PB/TB-1,getProjectTask,do_GET,,PENDING
orders-lab,GET,/api/v1/admin/summary,false,admin,function_role,none,getAdminSummary,do_GET,,PENDING
```

**CSV quality checks:** column count on every row equals the header, no duplicate operations, every `operation_id` exists in `openapi.yaml`, and every `source_ref` exists in code. Only switch `observed=YES` when HTTP evidence exists and build/target match.

For real systems, add `scheme, host, port, api_version, build_digest, principal, tenant, authn_mechanism, content_type, request/response_shape, policy_owner, last_verified_at`.

## 24. Separating the Test-Case CSV from the Endpoint CSV

Example `evidence/role-matrix.csv`:

```csv
case_id,method,path,principal,fixture,expected_status,expected_property,actual_status,evidence_ref,state
R01,GET,/api/v1/orders/A-101,alice,A-101,200,owner=alice,,,PENDING
R02,GET,/api/v1/orders/A-101,bob,A-101,404,no_north_data,,,PENDING
R03,GET,/api/v1/orders/B-201,bob,B-201,200,owner=bob,,,PENDING
R04,GET,/api/v1/orders/B-201,alice,B-201,404,no_south_data,,,PENDING
R05,GET,/api/v1/admin/summary,alice,none,403,admin_denied,,,PENDING
R06,GET,/api/v1/admin/summary,admin,none,200,orderCount_present,,,PENDING
R07,GET,/api/v1/projects/PA/tasks/TA-1,alice,PA/TA-1,200,task_project_PA,,,PENDING
R08,GET,/api/v1/projects/PB/tasks/TA-1,admin,PB/TA-1,404,parent_mismatch,,,PENDING
```

A test case is marked `PASS` only after proving the right host/build, principal, existing ID/fixture, expected status, body property, and no unauthorized data. `R02` is only meaningful if `R01` succeeded.

## 25. Evidence Schema for a Single HTTP Transaction

```yaml
transaction:
  run_id: "API-INVENTORY-004"
  case_id: "R02"
  method: "GET"
  path_template: "/api/v1/orders/{orderId}"
  concrete_path: "/api/v1/orders/A-101"
  selected_principal: "bob"
  selected_tenant: "south"
  fixture_owner: "alice"
  expected_status: 404
  actual_status: "<fill-after-test>"
  expected_body: "not_found; no north tenant data"
  source_ref: "Handler.do_GET order matcher"
  openapi_operation_id: "getOrder"
  evidence_ref: "<restricted-local-file>"
  result: "PENDING"
```

Never copy `expected` fields into `actual` before sending the request. In real APIs, HTTP History may contain secrets/cookies/PII and must be redacted before storage, with ACLs and retention applied.

## 26. Measuring Coverage with Denominators

Suggested internal statuses:

```text
EXPECTED_NOT_OBSERVED
DISCOVERED_IN_SPEC
REQUEST_SENT
BACKEND_REACHED
IDENTITY_VERIFIED
AUTHORIZATION_ASSERTION_PASSED
AUTHORIZATION_ASSERTION_FAILED
NOT_COVERED
SCAN_ERROR
OUT_OF_SCOPE_APPROVED
```

This is **not an official ZAP enum**. An operation in the Sites Tree only confirms discovery; it does not ensure user B was tested against object A.

\[
Coverage_{operation} =
\frac{\text{Number of required method/paths observed and verified}}
{\text{Total required method/paths}}
\]

\[
Coverage_{authz} =
\frac{\text{Number of role/object assertions with valid evidence}}
{\text{Total required role/object assertions}}
\]

For example, 6/8 operations sent validly and 11/20 role/object assertions verified: **75% operation coverage** but only **55% authorization coverage**. The denominator 20 in the example is the approved test case list, not derived from 8×4 while forgetting own/foreign branches.

## 27. Using ZAP OpenAPI Support Within Lab Scope Only

ZAP has an OpenAPI Support add-on to import specs from a file/URL; users can override **Target URL**. Importing can send requests or follow redirects depending on add-on/config, so do not treat it as completely passive.

1. Confirm `docker compose ps` is healthy and `/health` returns JSON.
2. Open ZAP in a test profile/project.
3. Choose **Import → Import an OpenAPI definition**, load `openapi.yaml`.
4. Specify Target URL `http://127.0.0.1:8081` if ZAP GUI runs on the same host.
5. Create a narrow Context/Scope; verify include/exclude URLs.
6. Do not enable Active Scan for POST or state-changing endpoints.
7. Inspect Sites Tree and HTTP History, distinguishing imported routes from actual HTTP requests.
8. Send additional approved GETs via Repeater/curl/proxy if needed.
9. Reconcile methods/paths, roles/tenants, and statuses against the two CSVs.
10. Record `NOT_COVERED` if requests or suitable users/fixtures are missing.

Documentation: [ZAP OpenAPI Support](https://www.zaproxy.org/docs/desktop/addons/openapi-support/), [OpenAPI Automation Job](https://www.zaproxy.org/docs/desktop/addons/openapi-support/automation/).

## 28. ZAP on Host vs ZAP in Container

| ZAP Location | Target Address | Note |
|---|---|---|
| GUI on learner machine | `http://127.0.0.1:8081` | Published host loopback. |
| Separate container | Service alias `http://api:8080` on controlled Docker network | ZAP container's loopback is not the API. |
| Remote CI runner | Approved staging/runner network | Cannot arbitrarily call laptop localhost from CI. |

Do not change the lab's port publishing to `0.0.0.0:8081` just so a ZAP container can connect. You can connect both containers on **a private Compose network** using the `api` service alias, after checking permissions/network and scope first.

## 29. Caution When Importing OpenAPI Containing POST

The spec includes `POST /api/v1/orders`, which can create data when requested. Therefore:

- Record fixture state before/after import.
- Do not import production specs with charge/delete/send-mail without approval and reset.
- Do not enable active rules by default.
- If import creates extra `LAB-...` entries, reset the lab and log it in the manifest.
- `maxMessages` in the add-on is a soft limit; redirects can push actual request counts higher.
- Do not let the scanner escape to external hosts via redirects.
- Do not treat successful spec import as passing authorization tests.
- Cross-check actual requests, not just tree nodes.

## 30. From HTTP History to a Verifiable Inventory

A sound audit flow:

```mermaid
flowchart TD
  SRC["Source routes"] --> INV["Expected method/path inventory"]
  SPEC["OpenAPI"] --> INV
  INV --> T["Test matrix principal+resource"]
  T --> HTTP["Curl / ZAP HTTP requests"]
  HTTP --> V{"Status + body + principal + fixture right?"}
  V -- "Yes" --> PASS["Verified test case"]
  V -- "No" --> GAP["Gap or defect with evidence"]
  PASS --> COV["Coverage report"]
  GAP --> COV
```

Always distinguish **discovered**, **requested**, **reached handler**, **identity valid**, and **authorization assertion passed**. An HTTP 200 HTML login fallback is not a verified 200 JSON API.

## 31. Runbook When Inventory Diverges from Runtime Results

If 8 operations are expected but only 6 observed:

1. Was the spec only imported without actually sending requests?
2. Are there paths/methods unauthorized for testing (e.g., POST)?
3. Is the port/URL wrong, or is the scanner running in a different namespace?
4. Does the Context regex fail to match all API routes?
5. Did a synthetic ID return 404, making the tester think the route does not exist?
6. Is the demo `X-Lab-User` header or real auth token missing?
7. Is a gateway rewriting, redirecting to login, WAF-blocking, or rate-limiting?
8. Does the content type differ from the JSON contract?
9. Did the scanner time out or is the report queue unfinished?
10. Do source/spec diverge because an old build is deployed?
11. Is there an undocumented route or unretired old API version?
12. Are role/object cases still `PENDING` even though the operation was observed?

Record **6/8**, list the exact two missing operations with owners and next actions, and never change the denominator to 6.

## 32. When Moving to a Real App, Replace the Identity Simulator

For real systems:

- Identify IdP, access tokens/sessions, expiry, refresh, issuer, and audience.
- Use **authorized test accounts**, never real user credentials.
- Verify principal from a read-only endpoint like `/me` for each role.
- Separate login failures (401) from role-based denials (403/404).
- Check object ownership and tenant on the backend, not only frontend.
- Test positive A→A, B→B before negative B→A, A→B.
- Never copy raw tokens, cookies, or refresh tokens into CSVs/logs.
- Tie permission policies to owners, revisions, audits, and regression tests.

**Bob being logged out and getting 403/404 does not prove authorization blocked Bob from Alice's resource.** Bob's session must be verified valid at the time of the test.


## 33. Automating GET Assertions with Python Standard Library

If Python 3.12 is installed on the lab machine, you can create `test_cases.py` outside the module to run read-only checks. Do not automate POST here; mutation cases still need separate fixture/cleanup control.

```python
import json
from urllib.request import Request, urlopen
from urllib.error import HTTPError

BASE = "http://127.0.0.1:8081"


def get(path, lab_user=None):
    headers = {}
    if lab_user:
        headers["X-Lab-User"] = lab_user
    request = Request(BASE + path, headers=headers, method="GET")
    try:
        with urlopen(request, timeout=3) as response:
            return response.status, json.loads(response.read().decode())
    except HTTPError as error:
        return error.code, json.loads(error.read().decode())


CASES = [
    ("PUB-01", "/health", None, 200),
    ("PUB-02", "/api/v1/catalog", None, 200),
    ("AUTH-01", "/api/v1/me", None, 401),
    ("AUTH-02", "/api/v1/me", "alice", 200),
    ("AUTH-03", "/api/v1/me", "bob", 200),
    ("OBJ-01", "/api/v1/orders/A-101", "alice", 200),
    ("OBJ-02", "/api/v1/orders/A-101", "bob", 404),
    ("OBJ-03", "/api/v1/orders/B-201", "bob", 200),
    ("OBJ-04", "/api/v1/orders/B-201", "alice", 404),
    ("OBJ-05", "/api/v1/orders/A-101", "admin", 200),
    ("NEST-01", "/api/v1/projects/PA/tasks/TA-1", "alice", 200),
    ("NEST-02", "/api/v1/projects/PA/tasks/TA-1", "bob", 404),
    ("NEST-03", "/api/v1/projects/PB/tasks/TA-1", "admin", 404),
    ("ADM-01", "/api/v1/admin/summary", None, 401),
    ("ADM-02", "/api/v1/admin/summary", "alice", 403),
    ("ADM-03", "/api/v1/admin/summary", "admin", 200),
]

for case_id, path, user, expected in CASES:
    actual, body = get(path, user)
    assert actual == expected, (
        f"{case_id}: expected {expected}, got {actual}, body={body}"
    )
    if case_id == "AUTH-02":
        assert body["id"] == "alice" and body["tenant"] == "north"
    if case_id == "AUTH-03":
        assert body["id"] == "bob" and body["tenant"] == "south"
    if case_id == "OBJ-01":
        assert body["owner"] == "alice"
    if case_id == "OBJ-03":
        assert body["owner"] == "bob"
    if case_id == "NEST-01":
        assert body["project"] == "PA"
    if case_id == "ADM-03":
        assert body["orderCount"] >= 2

print("Read-only lab cases passed:", len(CASES))
```

Run after Compose is healthy:

```powershell
python .\test_cases.py
```

**Do not treat just these 16 GET cases as completing the entire inventory**, as they omit POST positive/negative cases, list permutations, admin role on task B, and many data-shape assertions. The test intentionally avoids fuzzing or dangerous inputs.

### 33.1. Why Do Code Tests Need Assertions Beyond Status?

A BOLA flaw might return `200` to Alice while the JSON contains Bob's order; comparing status alone against expected 200 misses it. Similarly, a 404 from a non-existent ID does not prove permission protection. Therefore the script checks several body fields; advanced tests need full **positive/negative data ownership assertions**.

## 34. Using List Responses to Verify Tenant Isolation

Extend `test_cases.py` with a read-only helper:

```python
status_a, body_a = get("/api/v1/orders", "alice")
status_b, body_b = get("/api/v1/orders", "bob")
status_admin, body_admin = get("/api/v1/orders", "admin")

assert status_a == status_b == status_admin == 200

alice_ids = {row["id"] for row in body_a["orders"]}
bob_ids = {row["id"] for row in body_b["orders"]}
admin_ids = {row["id"] for row in body_admin["orders"]}

assert "A-101" in alice_ids and "B-201" not in alice_ids
assert "B-201" in bob_ids and "A-101" not in bob_ids
assert {"A-101", "B-201"} <= admin_ids

print("Tenant isolation controls passed")
```

Checking `orderCount` alone is insufficient, because cross-tenant data could match a count while leaking wrong rows. These assertions assume fixtures A-101/B-201 exist and are unaltered; if state was modified, reset the lab and re-test.

## 35. Do Not Conflate Inventory Discovery with Vulnerability Scanning

| Activity | Main Question | Output |
|---|---|---|
| Reading route source | What paths exist in code? | Expected method/path list. |
| OpenAPI import | What operations does the spec describe? | Contract inventory. |
| Curl / proxy traffic | Does the route serve requests? | Observed method/status/body. |
| Positive/negative tests | Which actor may do what? | Role/object evidence. |
| Semgrep | Do rules flag patterns in source? | SAST findings, scope, and skip reasons. |
| CodeQL | Do queries find flows needing review? | Database/query evidence + findings. |
| ZAP passive scan | Are there issues in observed responses? | Alerts on real traffic. |
| ZAP active scan | How do authorized inputs behave deeper? | Findings given approval and safety limits. |

An operation with `risk=none observed` has not necessarily been tested for authorization. A SAST alert on `require_user` likewise does not replace Alice/Bob cross-tenant tests.

## 36. Optional Semgrep: Detecting the Identity Header Anti-Pattern

In a real application, trusting a caller-supplied header directly is a **critical authentication flaw**. In the lab, this behavior is intentional and restricted to loopback so learners can study permissions. You can try a Semgrep rule **specifically for the lab code itself**; create `lab-rule.yml` in the lab workspace:

```yaml
rules:
  - id: lab-spoofable-identity-header
    languages: [python]
    severity: WARNING
    message: "Lab uses caller-controlled identity header; never use in production."
    pattern: self.headers.get("X-Lab-User", "")
```

Run once Semgrep is installed with compatible version/ruleset:

```powershell
semgrep scan --config .\lab-rule.yml .\app.py
```

Expect **one match in require_user** if the engine recognizes the written pattern; this is a **positive control for the learning rule**, not proof an auto-scanner catches all authz flaws. If it does not match, check parser, targeting, version, and rule syntax instead of assuming the app is safe.

### 36.1. Why Keep Ruleset/Version in Evidence?

If updating Semgrep rules increases finding counts, it may reflect **coverage/ruleset changes** rather than newly introduced vulnerabilities. Record scan profile, source SHA, ruleset digest, and skips/timeouts. Never disable security rules just to demo `0 alerts`.

## 37. Optional CodeQL: Creating a Python Database Before Querying

If the learner has CodeQL CLI and valid authorization, a Python lab can be analyzed with version-appropriate commands, for example:

```powershell
# Run only in an authorized lab workspace.
codeql database create .\db-python --language=python --source-root=.
codeql database analyze .\db-python codeql/python-queries --format=sarif-latest --output=.\codeql-lab.sarif
```

Commands illustrate workflow only. Verify `codeql database create --help`, `database analyze --help`, query packs, and fresh database selection on your installed CLI version. Never reuse a stale database from a prior run; never report `0 findings` if the extractor missed source or the query pack errored.

### 37.1. CodeQL Does Not Automatically Know Full BOLA Tests

CodeQL can assist reading dataflow from input to query/sink when rules/models exist, but **cannot automatically infer every business rule** such as Alice owning order A-101 or tasks belonging to project PA. The role matrix and test fixtures supply the business specification, not data derivable from a SARIF result alone.

## 38. Mapping SAST/DAST onto the Route Inventory

| Route / Property | How SAST Helps | What Runtime DAST Needs |
|---|---|---|
| `/api/v1/me` | Sees `require_user` reads caller-controlled header. | Test guest/Alice/Bob/admin; real auth in real apps. |
| `/orders` list | Sees `can_read` and tenant filter. | Verify JSON contains only allowed orders. |
| `/orders/{id}` | Sees ID read path and authorization guard. | Positive own and negative foreign IDs. |
| `/projects/{p}/tasks/{t}` | Sees task→project and tenant checks. | Parent mismatch + cross-tenant tests. |
| `/admin/summary` | Sees admin role check. | Customer 403, admin 200. |
| POST `/orders` | Sees role guard and JSON validation. | Safe request with fixture/reset; no reckless fuzzing. |

**SAST and DAST complement each other**; neither column replaces the other. Results must be tied to exact build, role, scope, and version.

## 39. Choosing a Fourth Inventory Source: Gateway and Access Logs

In real-world systems, source and OpenAPI may miss parts of the attack surface:

- API gateways with legacy routes or rewrites.
- Feature flags enabling endpoints only on staging/canary.
- Background workers invoking callbacks, WebSockets, GraphQL, or methods missing from the spec.
- Authentication proxies returning 302/401 before requests reach the service.
- An app serving multiple API versions (`/v1` and `/v2`).
- Logs showing methods/paths that are absent from the source repository being read.
- Runtime routes registered via external plugins/configs.
- Deprecated routes still public and receiving traffic.

In a single-container lab, the 8 operations are exhaustively inspectable. In real systems, add a `discovery_source` column (code/spec/gateway/logs/proxy) to prioritize **shadow/legacy APIs**.

## 40. Mapping Exposure and Trust Boundaries

```mermaid
flowchart TD
    CLIENT["Approved client"] --> GW["Host loopback port"]
    GW --> API["Python API handler"]
    API --> ID["Demo actor selector"]
    ID --> AUTHZ["Role + tenant + parent checks"]
    AUTHZ --> DATA["RAM fixtures"]
    SAST["Semgrep / CodeQL"] -. "source evidence" .-> API
    DAST["ZAP / curl"] -. "runtime evidence" .-> GW
```

Trust boundary table:

| Boundary | Controlling Subject | Risk If Misunderstood |
|---|---|---|
| Host/port | Docker Compose + host firewall | Accidentally exposing lab to LAN. |
| Identity | Client-sent simulated header | Admin spoofing if used in production. |
| Role | Python handler check | Customer invoking admin function. |
| Tenant | `can_read` | Cross-tenant order leak. |
| Parent-child | Project/task matcher | Accessing task via wrong parent. |
| State mutation | RAM POST | Altered test data skewing coverage. |

## 41. Machine-Readable Scan/Readiness Result Manifest

```yaml
# Illustrative internal record only, not scanner output.
lab_result:
  run_id: "API-INVENTORY-004"
  build: "local-demo-v1"
  expected_operations: 8
  observed_operations: "<fill-from-evidence>"
  expected_role_cases: "<approved-matrix-count>"
  verified_role_cases: "<fill-after-test>"
  status_by_stage:
    container_health: "PENDING"
    openapi_match: "PENDING"
    fixture_positive_controls: "PENDING"
    negative_authorization_controls: "PENDING"
    passive_dast_coverage: "NOT_RUN"
    sast_coverage: "NOT_RUN"
  limitations:
    - "Lab header is spoofable, not production authentication"
    - "Stateful POST only manually tested with reset"
  release_decision: "NOT_EVALUATED"
```

A trustworthy reporter fills `actual` fields from CI/test outputs, rather than letting a contributor hand-edit `verified_role_cases: 20` and claim empirical proof.

## 42. A Practical Quality Gate with Clear Ordering

```mermaid
flowchart TD
    A["Build lab and read-only health"] --> B{"Container healthy / loopback?"}
    B -- "No" --> X["BLOCK_ENVIRONMENT"]
    B -- "Yes" --> C["Validate 8 method/path inventory"]
    C --> D{"Spec/source/runtime match?"}
    D -- "No" --> Y["INVENTORY_GAP"]
    D -- "Yes" --> E["Run positive and negative role cases"]
    E --> F{"Required assertions pass?"}
    F -- "No" --> Z["AUTHZ_DEFECT_OR_COVERAGE_GAP"]
    F -- "Yes" --> G["Optional SAST and scoped ZAP"]
    G --> H{"Scanner health + required scope valid?"}
    H -- "No" --> W["NOT_EVALUATED"]
    H -- "Yes" --> I["Review findings and approve next stage"]
```

This is a **training** flow, not a universal company policy. Never let a pipeline jump straight from "ZAP 0 alerts" to "PASS" before inventory/role tests finish.

## 43. Sample CI/CD: Keeping Lab Health and Evidence Independent

A workflow on a Docker-capable runner should follow:

```text
checkout exact revision
 -> docker compose config
 -> docker compose up --build -d
 -> wait for /health with bounded timeout
 -> run read-only test_cases.py
 -> compare OpenAPI 8 operations against expected manifest
 -> store sanitized HTTP case results
 -> optional Semgrep/CodeQL and approved ZAP
 -> evaluate health + coverage + findings separately
 -> cleanup Compose resources even on ordinary test failure
```

Set timeouts on both runner and scanners, with cleanup before hard timeouts. **Do not promise `always()` or shell traps still run on host crash/OOM/SIGKILL.** Real CI must govern runner permissions, artifact ACLs/retention, secrets, and branch trust models.

## 44. Zero Findings Does Not Mean Full Testing

Hypothetical lab example:

```text
OpenAPI operations:        8
Actual observed operations: 8
Positive owner cases:       3 / 3
Negative cross-tenant cases:1 / 4
Admin function cases:       4 / 4
ZAP High alerts:            0
```

Correct conclusion: **Operation coverage 8/8**, but negative authorization coverage **1/4**. You cannot conclude overall tenant authorization is safe. To satisfy gate policy, complete the missing negative cases; never delete them from the inventory because the scanner emitted no alerts.


## 45. Exercise A — Detecting an Endpoint Missing from the Spec

**Prompt:** Suppose source adds `GET /api/v1/reports` for admin, but the spec author forgot to add the path. Do not run automatic active scans.

Tasks:

1. Identify which operation the source diff added.
2. Record method, normalized path, and admin role.
3. Classify the route as function-level or object-level.
4. Add expected guest/customer/admin statuses.
5. Investigate why OpenAPI lacked the new route.
6. Add a new `operationId` to the contract.
7. Send a read-only curl in the lab after the route is implemented.
8. Verify status and body match the spec.
9. Add the operation to the inventory, increasing expected count to 9.
10. Distinguish 8/9 coverage from the old 8/8 coverage.

**Suggested solution:** Before updating the spec or sending traffic, the result should be **SOURCE_ROUTE_DISCOVERED / SPEC_GAP / RUNTIME_NOT_YET_VERIFIED**. Once added to the spec but before runtime deployment, still do not mark `verified`.

## 46. Exercise B — Evaluating BOLA with an A/B Pair

**Prompt:** Alice owns order A-101; Bob owns B-201. A request Bob→A-101 returns 404.

Questions:

1. Is 404 enough to say BOLA is blocked?
2. Which positive control is needed first?
3. If Alice→A-101 also returns 404, what cause do you suspect?
4. If Bob→B-201 returns 401, should Bob→A-101 count as an authorization denial?
5. When admin→A-101 returns 200, is this a bug or policy?
6. Which body fields must be checked to detect data leakage?
7. If tenant B sees order A in a list response, which category does that belong to?
8. Why must tests run against the exact build/fixture version?
9. How many cases should be counted for two principals and two objects?
10. Can 0 ZAP alerts be taken as proof that BOLA is fully tested?

**Guided solution:** Need A→A 200, B→B 200, B→A deny, and A→B deny; four key cases alongside guest/admin per policy. If the test principal is invalid, mark `AUTH_NOT_READY`; if the object does not exist, `FIXTURE_ERROR`, never mark PASS.

## 47. Exercise C — Testing Resource Nesting and Admin Permissions

**Prompt:** Nested route `/projects/{projectId}/tasks/{taskId}` lets admin read across tenants, yet must preserve parent-child integrity.

Cases:

| Case | Principal | URL | Expected |
|---|---|---|---|
| C01 | Alice | `/projects/PA/tasks/TA-1` | 200. |
| C02 | Alice | `/projects/PB/tasks/TB-1` | 404. |
| C03 | Bob | `/projects/PB/tasks/TB-1` | 200. |
| C04 | Bob | `/projects/PA/tasks/TA-1` | 404. |
| C05 | Admin | `/projects/PA/tasks/TA-1` | 200. |
| C06 | Admin | `/projects/PB/tasks/TA-1` | 404 due to wrong parent relation. |

**Explain:** Why does case C06 not become 200 simply because of the admin role? If code removed the `task["project"] != project["id"]` check, would checking tenant alone suffice? Record the parent-child check in source, request evidence, and regression assertion.

## 48. Exercise D — Calculating Coverage for an Incomplete Run

Suppose the inventory confirms **8 method/path operations**; HTTP History has requests for 7 operations. The role matrix requires **24 cases**; 15 cases have valid evidence, 4 return 401 due to wrong test identity, 3 were never sent, and 2 used non-existent object IDs.

\[
OperationCoverage = 7/8 = 87.5\%
\]

\[
VerifiedAuthzCoverage = 15/24 = 62.5\%
\]

Unexpected 401s, unsent cases, and wrong-fixture cases are **not** counted as verified authorization.

**Task:** Build a table categorizing the 9 missing cells, assign owners (lab configuration, fixture, auth, test-runner), write a rerun plan, and do not shrink the denominator 24. If one of the 7 operations hit the wrong host, lower operation coverage accordingly.

## 49. Exercise E — Writing Minimal Inventory Automation

Without deploying a full scanner suite, design a small tool reading `endpoints.csv` and `role-matrix.csv` to verify:

1. Valid file/format and matching column counts.
2. Unique key `method + path_template`.
3. Every `operation_id` exists in OpenAPI.
4. `allowed_roles` contains no roles outside the inventory.
5. Every protected route has a guest-denied test or policy exception.
6. Every object route has positive own and negative foreign fixtures.
7. `observed=yes` requires an evidence_ref.
8. `PASS` requires expected status/body assertions to succeed.
9. Run ID and application build digest match.
10. Missing coverage is never converted into `0 alerts`.

### 49.1. Suggested Validator Statuses

```text
if inventory_invalid:
    BLOCK_SCHEMA
elif application_health_failed:
    BLOCK_ENVIRONMENT
elif unexpected_method_or_route:
    REVIEW_INVENTORY_MISMATCH
elif required_cases_missing:
    BLOCK_REQUIRED_COVERAGE
elif verified_authorization_failures:
    BLOCK_AUTHZ_FINDINGS
else:
    PASS_WITHIN_DEFINED_LAB_SCOPE
```

This is policy pseudocode; **not a default ZAP quality gate**.

## 50. Case Study — ZAP Sees the API but Not Protected Data

A team runs ZAP with OpenAPI without sending identity headers or configuring an authentication Context. Sites Tree shows every endpoint; HTTP History is mostly `401`. The dashboard reports `0 High`.

**Analysis:**

- Discovery may be nearly complete.
- Authenticated business logic remains untested.
- List and object routes lack positive controls.
- Cross-tenant negative controls are invalid if users are unauthenticated.
- For the mini-app, you can add the demo header in the **lab** to test the matrix; never use that instead of real auth.
- For production systems, configure ZAP Context/Auth/Session/Verification/Users and test accounts.
- Report status: **DISCOVERY_PARTIAL_OR_COMPLETE; AUTHORIZATION_NOT_COVERED**.

**Takeaway:** Many URLs and zero alerts do not mean role/tenant authorization is safe.

## 51. Case Study — Same Endpoint Name, Wrong Target Origin

The lab app publishes `127.0.0.1:8081`, but a ZAP scanner running inside a separate container targets `http://127.0.0.1:8081`. ZAP reports connection refused.

**Cause:** the ZAP container's loopback is that container itself, not the host or app container. Authorized resolution:

1. Confirm the app is actually running/healthy.
2. Compare exact scheme/host/port.
3. Use service DNS `http://api:8080` when both containers share an appropriate private Docker network.
4. Do not open ports to the public LAN.
5. Revalidate scope regexes, source/contract targetUrl, and HTTP responses.
6. Record `SCAN_TARGET_UNREACHABLE`, **never** 0 findings.

## 52. Case Study — Bob's Request Reads Alice's Order

In a **hypothetical buggy** version of the lab after a change, Bob calls `GET /orders/A-101` and gets `200` with `owner=alice`.

**Safe verification and remediation workflow:**

1. Confirm the target is your controlled lab.
2. Send positive controls A→A and B→B.
3. Verify Bob is truly selected as test principal; on real apps, verify token/session.
4. Repeat Bob→A **only on synthetic object A-101**.
5. Check source: is the authorization guard `can_read` called before returning the resource?
6. Add ownership/tenant checks on the backend (not just UI).
7. Re-run the matrix, ensuring Bob→A returns 404 and Alice→A returns 200.
8. Document the issue root cause, regression test, and fixed commit/build.

The right conclusion is an **object-level access violation per lab policy**; you never need to read another person's real resources to verify it.

## 53. Exercise Success Metrics and Evidence Quality

| Metric | Calculation | What to Know |
|---|---|---|
| Inventory completeness | 8 expected operations with source/spec mapping | Proves completeness of demo code only. |
| Runtime operation coverage | Verified operations / 8 | Requires valid requests and responses. |
| Role assertion coverage | Verified cases / approved required cases | Denominator includes own/foreign cases. |
| Positive control rate | Valid own/authorized cases / required positives | Do not use 404 from wrong fixtures. |
| Negative control rate | Valid denied cases / required negatives | Ensure valid principal at request time. |
| Spec mismatch count | Source-only + spec-only + wrong method/status | Every mismatch needs an owner. |
| Security findings | Verified root causes per policy | Separate from raw tool alerts. |
| Scan error count | Timeout/auth/target/proxy/report errors | Never merge into 0 findings. |

Avoid gaming ratios by shrinking the denominator or excluding admin routes without approval.

## 54. Grading Rubric (100 Points)

| Category | Max Points | Pass Criterion |
|---|---:|---|
| Container setup and isolation | 15 | Valid Compose config; loopback host bind, health 200, cleanup. |
| Source route discovery | 15 | All 8 operations/7 path templates, distinguishing methods from URL instances. |
| Valid OpenAPI matching source | 15 | 8 operation IDs, parameter fixtures, right target URL. |
| Role/tenant matrix | 20 | Guest/Alice/Bob/Admin and accurate expected 401/403/404/2xx. |
| Positive/negative control evidence | 15 | Own, foreign, nested relation, admin denial, and response bodies. |
| Coverage ledger and gaps | 10 | Do not mark PENDING/wrong 401 as PASS; transparent denominators. |
| SAST/DAST correlation and limits | 5 | Do not equate alert count with authz proof; no reckless active POST. |
| Artifact safety and handoff | 5 | Run ID, redaction, reset, references, and limitations. |
| **Total** | **100** | Complete evidence within defined scope. |

### 54.1. Non-Compensable Failure Conditions

Do not mark the exercise as **safely passed** if the application was inadvertently exposed to the Internet/unauthorized LAN, the tester scanned third-party targets, real secrets/PII entered artifacts, or cross-tenant denial was intentionally skipped. Stop and fix scope first.

## 55. Required Learner Handoff Package

```text
evidence/
  run-manifest.yaml
  endpoints.csv             (8 rows; source/spec/observed status)
  role-matrix.csv           (cases + expected/actual + evidence)
  requests-redacted.txt    (selected HTTP examples)
  environment-notes.md     (Docker/network/version limitations)
  coverage-summary.md      (counts + gaps + owner)
  cleanup-confirmation.txt
```

`environment-notes.md` must state that the demo identity header is **not auth**, the app lacks TLS because it is a loopback-only local lab, and the exercise did not test authorization on a real product. `coverage-summary.md` is not a "security certificate"; it is evidence of the cases actually executed.

## 56. Stopping and Cleaning Up the Environment

When done, on the learner machine:

```powershell
docker compose ps
docker compose down --remove-orphans
docker compose ps
```

No need to delete images or Docker resources belonging to other apps. `docker compose down` stops the project's containers and network; with this in-memory app, test orders disappear with the process. Never run system-wide volume or container deletion patterns.

Before handoff, verify port 8081 is no longer published by the lab, synthetic data is reset, evidence files contain no real tokens, reports were not uploaded publicly, and any unexecuted `PENDING` statuses remain preserved.

## 57. Common Errors and Troubleshooting

| Symptom | Likely Cause | Action |
|---|---|---|
| `docker compose up` fails | Bad Compose config, missing Docker Engine/image. | `docker compose config`, check logs/build. |
| Container runs but health 404 | Wrong URL path/port. | Request exact `/health` on 8081. |
| Browser reaches app but ZAP container cannot | Different loopback namespaces. | Connect private Compose network, use service alias. |
| All protected requests return 401 | Missing lab header or unrecognized actor. | Check `/me` and lab header. |
| Alice sees Bob's order in list | Tenant filter bug. | Read `can_read`, fix, add regression. |
| Bob→A 404, Alice→A also 404 | Missing fixture or wrong ID. | Reset data and positive control. |
| Admin→PB/TA-1 200 | Missing parent-child constraint. | Check `task.project == project.id`. |
| API returned 200 with HTML body | Proxy/router/login fallback. | Inspect Content-Type, body, and backend logs. |
| OpenAPI importer has 8 nodes but History only 5 | Discovery only; missing requests/auth/fixtures. | Record 5/8 observed, run permitted cases. |
| POST creates many unwanted orders | Importer/dynamic scan hit mutating method. | Stop scan, reset lab, fix scan policy. |
| Semgrep misses demo rule | Rule targeting/syntax/version issue. | Check config, `--help`, and source line. |
| Empty CodeQL database | Source root/tracing/version issue. | Check extraction; never treat 0 alerts as PASS. |
| Port 8081 exposed to LAN | Wrong Compose bind/host firewall. | Stop lab immediately and fix loopback bind. |

## 58. Final Acceptance Checklist

| Check | Expected Status |
|---|---|
| Lab permission confirmed and target restricted to loopback. | Verified. |
| Compose publishes only `127.0.0.1:8081`. | Checked. |
| `/health` and `/catalog` return public 200. | Evidenced. |
| `/me` returns exact principal/tenant for simulated header. | Evidenced. |
| 8 method/path operations, 7 path templates present. | Matches source and OpenAPI. |
| 2 tenants and fixtures A-101/B-201, PA/PB exist. | Existence verified. |
| Alice→A and Bob→B serve as positive controls. | 200/valid body. |
| Alice→B and Bob→A serve as negative controls. | 404/no data. |
| Admin summary denies customer/allows admin. | 403/200. |
| Nested parent mismatch denied even for admin. | 404. |
| POST run only with control and cleanup. | Recorded. |
| HTTP History normalized by method/path. | URL instances not counted as routes. |
| Spec ↔ source ↔ runtime reconciled. | No unexplained gaps. |
| No out-of-scope ZAP Active Scan invoked. | Confirmed. |
| SAST results do not replace authorization tests. | Limitations noted. |
| Evidence includes run ID, build, timestamp, expected, and actual. | Provenance present. |
| Missing coverage never marked `PASS`. | Checked. |
| No secrets, real cookies, or PII in artifacts. | Redacted. |
| Compose stopped and port closed. | Cleanup confirmed. |

## 59. Authoritative References

| Source | Area Used |
|---|---|
| [Docker Compose reference](https://docs.docker.com/compose/compose-file/) | Compose services, ports, healthcheck, and resource limits. |
| [Docker publishing ports](https://docs.docker.com/engine/network/port-publishing/) | Loopback bind vs network exposure. |
| [Python http.server](https://docs.python.org/3/library/http.server.html) | BaseHTTPRequestHandler and mini-app security limits. |
| [OpenAPI Specification 3.0.3](https://spec.openapis.org/oas/v3.0.3) | Method/path, parameters, and operationId. |
| [OWASP API Security Top 10 2023](https://api-security.owasp.org/editions/2023/en/0x00-header/) | Broken Object/Function Level Authorization and API inventory. |
| [ZAP OpenAPI Support](https://www.zaproxy.org/docs/desktop/addons/openapi-support/) | Spec import and Target URL. |
| [ZAP OpenAPI Automation](https://www.zaproxy.org/docs/desktop/addons/openapi-support/automation/) | openapi job, targetUrl, and maxMessages soft limit. |
| [ZAP Contexts and Scope](https://www.zaproxy.org/docs/desktop/start/features/contexts/) | Include/exclude patterns and target boundaries. |
| [Semgrep CLI reference](https://semgrep.dev/docs/cli-reference) | Local rule scans and target files. |
| [CodeQL CLI database create](https://docs.github.com/en/code-security/reference/code-scanning/codeql/codeql-cli-manual/database-create) | Source extraction for Python. |
| [CodeQL CLI database analyze](https://docs.github.com/en/code-security/reference/code-scanning/codeql/codeql-cli-manual/database-analyze) | Query runs, SARIF, and completeness checks. |

These documents vary by version. This lesson provides **instructional examples**, not a claim of having executed commands in the current environment. Verify versions/entitlements and practice only on authorized lab machines.

## 60. Summary

**Deploying a sample application is only step one; the real deliverable of this exercise is an evidence-backed endpoint and permission inventory.** With an 8-operation lab API, learners identify host, routes, methods, guest/customer/admin roles, and two tenants, then verify own/foreign and parent-child checks using synthetic data rather than status codes alone.

Three principles to carry into real projects:

1. **Reconcile three sources:** source code, OpenAPI contract, and traffic/runtime, since any one source may be incomplete or stale.
2. **Roles alone are insufficient—include objects:** build a `method × path × principal × tenant × fixture × expected status/body` matrix; positive controls must prove object existence before negative denials count as PASS.
3. **Coverage differs from findings:** Semgrep/CodeQL inspect source and ZAP observes runtime, yet `0 alerts` never replaces role/authorization assertions or scan-health evidence.

Keep the lab strictly on loopback, use only synthetic identities/data, never active-scan side-effecting methods without permission, and **never copy the spoofable header mechanism to production**. Only with a complete endpoint inventory, role matrix, and evidence ledger does CI/CD SAST/DAST integration gain a responsible foundation for measuring progress and verifying vulnerabilities.
