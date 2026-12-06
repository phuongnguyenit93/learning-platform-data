# Verifying Business Flows Across Multiple Services Instead of Checking Containers Alone

A Docker Compose stack may report all three containers as `running` or `healthy`, yet users still cannot place an order. The reverse proxy might be running while routing the wrong path; the API might return `200` on a healthcheck endpoint while unable to connect to the database with the application account; or PostgreSQL might accept connections while the orders table lacks the expected schema, permissions, or seed data. **Individual container health does not mean a multi-tier business flow succeeds.**

This lesson belongs to the **Multi-tier Applications** chapter of the **DEVOPS_DOCKER_COMPOSE** module. Its focus is designing verification tests from the client's perspective, traversing all services, and checking actual effects in persistent storage—rather than stopping at `docker compose ps` or `curl /health`. You will build a three-service lab (**Nginx gateway → Python API → PostgreSQL**), place an order that decrements inventory, verify API responses and SQL state, test failure cases, and extract a reproducible integration testing workflow for stacks with networks, volumes, environment variables, secrets, healthchecks, and dependencies.

> **Scope note:** The lab uses test passwords, the Flask development server, and dummy data to teach cross-tier flow verification. Do not treat this configuration as a complete production template. STEP 4 is the lesson-authoring phase; the commands below are instructions for learners to execute themselves, not Docker outputs verified during authoring.

## 1. Distinguishing Container Liveness, Service Readiness, and Business Correctness

Suppose the system processes orders via this flow:

```text
User / curl on host
           │ HTTP POST /api/orders
           ▼
    gateway (Nginx :80)
           │ Reverse proxy via service name and container port
           ▼
      api (Python :8000)
           │ Validate SKU / quantity
           │ BEGIN transaction
           │ UPDATE products SET stock=stock-quantity
           │ INSERT orders(...)
           │ COMMIT
           ▼
      db (PostgreSQL :5432)
           │ Data stored in named volume
           ▼
    JSON result returns via API → gateway → client
```

A single-layer check observes only part of the system:

| Check layer | Example | What it proves | What it **does NOT prove** |
| --- | --- | --- | --- |
| Docker runtime | `docker compose ps` | Container exists, is running, and current health state | Client can call the URL or business logic works |
| Liveness | `GET /health/live` | App process responds to HTTP | Database is ready or schema/permissions are valid |
| Readiness | `GET /health/ready`, simple query check | Essential dependencies are reachable | Stock updates and order inserts behave accurately |
| Gateway routing | `GET /health` on proxy | Proxy listens on host port | Proxy routes `/api/*` to the right backend |
| Cross-tier integration | `GET /api/catalog/BOOK-01` via host port | Gateway → API → DB can read data | Transactional writes, error paths, and concurrency work |
| Business flow | `POST /api/orders` then `GET /api/orders/{id}` | Verifies API contract and business outcome | Persistence across recreate if not tested |
| Persistent data | `down`/`up`, query order and stock | Named volume preserves state across container lifecycle | Backups, restore, HA, or disk failure protection exist |

**Practical conclusion:** Multiple verification levels are necessary, yet **declaring a business request successful must rest on both the client response and corresponding backend state**. Healthchecks should only validate readiness conditions aligned with their purpose; never cram full business transactions into continuously running healthchecks.

### A "Business Flow" Needs Clear Invariants

For an order with SKU `BOOK-01` and quantity `2`, a successful request must satisfy:

1. The client sends the expected HTTP method, URL, body, and headers.
2. The gateway forwards the request to the API on the right path, without returning an HTML proxy error page in place of business JSON.
3. The API validates the payload, rejecting negative or zero quantities.
4. The database deducts stock only when sufficient inventory exists, never letting stock go negative.
5. A new order row is inserted with the matching SKU, quantity, and status.
6. The `201 Created` response returns an ID usable for retrieval.
7. After transaction commit, reading back inventory and the order shows consistent state.

If any of these conditions fails, seeing `running` or `healthy` is not enough to call the stack working.

## 2. Designing Lab Structure and Service Boundaries

We use three services to keep the exercise self-contained without external system dependencies:

| Service | Responsibility | Container port | Networks | Published to host? |
| --- | --- | --- | --- | --- |
| `gateway` | Nginx accepts HTTP, routes `/api/`, attaches request ID | `80` | `app_net` | **Yes**, `127.0.0.1:18080` only |
| `api` | Flask accepts requests, enforces business rules, runs SQL | `8000` | `app_net` + `data_net` | **No** |
| `db` | PostgreSQL holds catalog, orders, transactions | `5432` | `data_net` | **No** |

Two networks let `gateway` talk to `api` and `api` talk to `db`, while `gateway` **shares no network with `db`**. `data_net.internal: true` restricts external connectivity as supported by Docker; it is neither a comprehensive firewall nor SQL authorization.

```text
                 Host: 127.0.0.1:18080
                           │
                           ▼
                        gateway
                           │
                   app_net │
                           ▼
                          api
                           │
                  data_net │  (internal)
                           ▼
                           db
                           │
                        db_data
```

Only `gateway` declares `ports`. Inside `gateway`, the upstream is `http://api:8000`, **not** `http://localhost:18080`. Inside `api`, the database host is `db` on port `5432`. These service names resolve over Docker Compose networks when containers share a network.

### Files to Prepare

```text
order-flow-lab/
├── compose.yaml
├── nginx/
│   └── default.conf
├── api/
│   ├── Dockerfile
│   ├── requirements.txt
│   └── app.py
├── db/
│   └── 001-schema.sql
└── secrets/
    └── db_password.txt
```

In Bash/Zsh/WSL2, create the folders from `order-flow-lab`:

```bash
mkdir -p nginx api db secrets
printf 'local-demo-password-only\n' > secrets/db_password.txt
```

In PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path '.\nginx', '.\api', '.\db', '.\secrets' | Out-Null
Set-Content -Path '.\secrets\db_password.txt' -Value 'local-demo-password-only'
```

This password file **is for lab use only**. In real projects, never commit secrets to Git; add secret paths to `.gitignore` when managing the repo and inject files securely via CI/secret stores. With local Compose, file-backed secrets rely on host filesystem protections and are not encrypted at rest by default.

## 3. `compose.yaml`: Three-Tier Configuration with Clear Dependencies

Save the following in the lab root:

```yaml
name: order-flow-lab

services:
  gateway:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:18080:80"
    volumes:
      - type: bind
        source: ./nginx/default.conf
        target: /etc/nginx/conf.d/default.conf
        read_only: true
        bind:
          create_host_path: false
    depends_on:
      api:
        condition: service_healthy
    networks:
      - app_net
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1/health || exit 1"]
      interval: 5s
      timeout: 3s
      retries: 10

  api:
    build:
      context: ./api
    environment:
      DB_HOST: db
      DB_PORT: "5432"
      DB_NAME: orders_demo
      DB_USER: demo
    secrets:
      - db_password
    depends_on:
      db:
        condition: service_healthy
    networks:
      - app_net
      - data_net
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health/ready', timeout=3).close()"
      interval: 5s
      timeout: 4s
      retries: 12
      start_period: 10s

  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: demo
      POSTGRES_DB: orders_demo
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
      - type: bind
        source: ./db/001-schema.sql
        target: /docker-entrypoint-initdb.d/001-schema.sql
        read_only: true
        bind:
          create_host_path: false
    networks:
      - data_net
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U demo -d orders_demo"]
      interval: 5s
      timeout: 3s
      retries: 15
      start_period: 15s

networks:
  app_net: {}
  data_net:
    internal: true

volumes:
  db_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

Key design decisions:

- **Only `gateway` publishes a port.** Binding `127.0.0.1` is for local testing on the Docker host, not an Internet-facing setup. Public deployments require explicit TLS, authentication, firewalls, and domains.
- **Layered networks.** `gateway` is not attached to `data_net`. Still, a compromised API can use its granted DB account; networks do not replace SQL permissions.
- **Secrets granted per service.** `db_password` goes to `db` and `api`, never to `gateway`. PostgreSQL bootstrap reads `POSTGRES_PASSWORD_FILE`; `api` reads `/run/secrets/db_password`.
- **Named volume `db_data`** keeps data across recreates and standard `docker compose down`; avoid `down --volumes` when preserving orders.
- **`depends_on`** orders `db healthy → api healthy → gateway start`. It improves startup ordering without replacing retries/reconnection if the database restarts later.
- **API healthcheck** runs a read query against the catalog table; that is deeper readiness than `GET /health/live`, yet **does not place orders**.
- **`create_host_path: false`** catches missing config/SQL files instead of silently creating empty directories on the host (requires Compose support).

**DB privileges note:** `POSTGRES_USER: demo` creates a role with administrative privileges on the cluster during official image bootstrap. That simplifies the lab, **not a least-privilege production model**. Real systems should create separate admin and application roles, grant only needed `SELECT/INSERT/UPDATE` permissions, and rotate secrets cleanly.

## 4. Database Schema and API Implementing the Order Flow

### Step 1 — Schema in `db/001-schema.sql`

```sql
CREATE TABLE IF NOT EXISTS products (
    sku TEXT PRIMARY KEY,
    stock INTEGER NOT NULL CHECK (stock >= 0)
);

INSERT INTO products (sku, stock)
VALUES ('BOOK-01', 5)
ON CONFLICT (sku) DO NOTHING;

CREATE TABLE IF NOT EXISTS orders (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sku TEXT NOT NULL REFERENCES products(sku),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    status TEXT NOT NULL DEFAULT 'accepted',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

Product `BOOK-01` starts with stock **5**. Placing an order for quantity **2** must reduce stock to **3** and insert one row into `orders`.

`CHECK (stock >= 0)` protects data against negative inventory even if application bugs occur. The API must also perform a conditional stock update to avoid race conditions under concurrent orders. `/docker-entrypoint-initdb.d/001-schema.sql` is executed by the PostgreSQL image **only when the cluster on the volume initializes for the first time**. If you ran the lab previously with the same volume, editing the SQL file will not recreate tables or reset stock; use migrations when evolving existing schemas.

### Step 2 — API Dependencies in `api/requirements.txt`

```text
Flask==3.1.0
psycopg[binary]==3.2.3
```

The lab uses Flask for HTTP and Psycopg 3 for PostgreSQL transactions. The first build downloads Python packages from the configured package index and pulls the base image; offline or restricted environments need an appropriate image/package mirror. Pinning versions reduces drift across builds; real projects need vulnerability scanning, updates, and pinned digests per policy.

### Step 3 — Dockerfile in `api/Dockerfile`

```dockerfile
FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py .

USER 10001
EXPOSE 8000
CMD ["python", "-u", "app.py"]
```

The API process runs under a non-root UID; application code and installed packages must have appropriate read permissions. `EXPOSE 8000` documents the container port and **does not publish a host port**. `python -u` flushes logs unbuffered for easier observation. The Flask dev server below is strictly for lab practice; production should run a proper WSGI server with tuned workers, timeouts, signal handling, and resource limits.

### Step 4 — API in `api/app.py`

```python
import logging
import os

import psycopg
from psycopg.rows import dict_row
from flask import Flask, g, jsonify, request

app = Flask(__name__)
logging.basicConfig(level=logging.INFO)


def connect_db():
    with open("/run/secrets/db_password", encoding="utf-8") as fh:
        password = fh.read().strip()

    return psycopg.connect(
        host=os.environ["DB_HOST"],
        port=int(os.environ["DB_PORT"]),
        dbname=os.environ["DB_NAME"],
        user=os.environ["DB_USER"],
        password=password,
        connect_timeout=3,
        row_factory=dict_row,
    )


@app.before_request
def log_request():
    g.request_id = request.headers.get("X-Request-ID", "direct")
    if request.path.startswith("/api/"):
        app.logger.info(
            "request_id=%s method=%s path=%s",
            g.request_id, request.method, request.path
        )


@app.after_request
def set_request_id(response):
    response.headers["X-Request-ID"] = g.get("request_id", "unknown")
    return response


@app.get("/health/live")
def liveness():
    return jsonify(status="alive")


@app.get("/health/ready")
def readiness():
    try:
        with connect_db() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT stock FROM products WHERE sku = %s", ("BOOK-01",))
                row = cur.fetchone()
        if row is None:
            return jsonify(ready=False, reason="catalog_missing"), 503
        return jsonify(ready=True)
    except (psycopg.Error, OSError):
        app.logger.exception("readiness failed")
        return jsonify(ready=False), 503


@app.get("/api/catalog/<sku>")
def get_product(sku):
    try:
        with connect_db() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT sku, stock FROM products WHERE sku = %s", (sku,))
                product = cur.fetchone()
        if product is None:
            return jsonify(error="unknown_sku"), 404
        return jsonify(product)
    except (psycopg.Error, OSError):
        app.logger.exception("catalog lookup failed")
        return jsonify(error="database_unavailable"), 503


@app.post("/api/orders")
def create_order():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify(error="json_object_required"), 400

    sku = payload.get("sku")
    quantity = payload.get("quantity")
    if not isinstance(sku, str) or not sku.strip():
        return jsonify(error="sku_required"), 400
    if type(quantity) is not int or quantity <= 0:
        return jsonify(error="positive_integer_quantity_required"), 400

    try:
        with connect_db() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE products
                       SET stock = stock - %s
                     WHERE sku = %s AND stock >= %s
                     RETURNING stock
                    """,
                    (quantity, sku, quantity),
                )
                changed = cur.fetchone()
                if changed is None:
                    cur.execute("SELECT stock FROM products WHERE sku = %s", (sku,))
                    existing = cur.fetchone()
                    if existing is None:
                        return jsonify(error="unknown_sku"), 404
                    return jsonify(error="insufficient_stock"), 409

                remaining = changed["stock"]
                cur.execute(
                    "INSERT INTO orders (sku, quantity) VALUES (%s, %s) RETURNING id",
                    (sku, quantity),
                )
                order_id = cur.fetchone()["id"]

        return jsonify(
            order_id=order_id,
            sku=sku,
            quantity=quantity,
            status="accepted",
            remaining_stock=remaining,
        ), 201
    except (psycopg.Error, OSError):
        app.logger.exception("order creation failed")
        return jsonify(error="database_unavailable"), 503


@app.get("/api/orders/<int:order_id>")
def get_order(order_id):
    try:
        with connect_db() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT id, sku, quantity, status FROM orders WHERE id = %s",
                    (order_id,),
                )
                order = cur.fetchone()
        if order is None:
            return jsonify(error="order_not_found"), 404
        return jsonify(order)
    except (psycopg.Error, OSError):
        app.logger.exception("order lookup failed")
        return jsonify(error="database_unavailable"), 503


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000, debug=False)
```

Key details live in `POST /api/orders`:

- Input is validated before opening a transaction. `quantity` must be a **positive integer**; Python's `True` is rejected thanks to `type(quantity) is int`.
- `UPDATE ... WHERE stock >= quantity RETURNING stock` updates inventory **atomically** in PostgreSQL. Under concurrent requests for the same SKU, PostgreSQL manages row locks and the condition so two requests cannot both deduct from the same stale stock count.
- `INSERT orders` shares **the same transaction** as `UPDATE products`. If `INSERT` fails before commit, Psycopg's context manager rolls back the transaction, preventing stock from being deducted without an order record.
- `404` for unknown SKU, `409` for insufficient stock, `400` for invalid payload, `201` for created order. Never treat every non-`500` HTTP status as business success.
- `connect_db` reads the secret file rather than embedding passwords in SQL. The example still uses the lab's broad bootstrap role; real systems require a low-privilege app role and connection pooling.
- Request IDs correlate gateway and API logs. Logs avoid printing full payloads or passwords—good practice whenever payloads carry sensitive data.

This check **has no idempotency key yet**: if a client retries the same `POST` twice unguarded, it can create **two orders** while stock lasts. Note this boundary explicitly during real business testing; adding idempotency keys/unique constraints is a product extension and must not be assumed automatically present.

## 5. Nginx Gateway Configuration: Single Entry, Right Path, and Request ID

Save `nginx/default.conf`:

```nginx
server {
    listen 80;
    server_name _;

    location = /health {
        access_log off;
        default_type text/plain;
        return 200 "gateway-ok\n";
    }

    location /api/ {
        proxy_pass http://api:8000;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Request-ID $request_id;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_connect_timeout 3s;
        proxy_read_timeout 10s;
    }

    location / {
        return 404;
    }
}
```

Note `proxy_pass http://api:8000;` has **no trailing `/` after the port**. With this standard prefix location, `/api/orders` is forwarded to the backend as `/api/orders`, matching Flask's declared routes. Writing `proxy_pass http://api:8000/;` would strip `/api/` to `/`, causing the API to receive `/orders` and return `404` even though gateway, API, and database are all healthy.

Variables like `$host` and `$request_id` live inside a **directly bind-mounted Nginx file**, not YAML interpolated by Compose. Therefore **do not** escape `$request_id` as `$$request_id` here. The gateway generates and passes `X-Request-ID` to the API, which echoes it back in the response for log correlation. In production behind multiple proxies, define trusted proxy policies and sanitize forwarded headers so clients cannot spoof authorization metadata.

`GET /health` returning `200` from the gateway only confirms Nginx is listening. It does not prove `POST /api/orders` works, which is why cross-tier tests are required.

## 6. Running the Lab and Verifying the Real Order Flow

### Step 1 — Preflight and Starting the Stack

Inside `order-flow-lab` containing all created files:

```bash
docker context show
docker compose version
docker compose -p order-flow-lab -f compose.yaml config --quiet
docker compose -p order-flow-lab -f compose.yaml build api
docker compose -p order-flow-lab -f compose.yaml up -d
docker compose -p order-flow-lab -f compose.yaml ps -a
```

Because `name: order-flow-lab` is in the file and `-p order-flow-lab` is passed on the CLI, the project name stays consistent. Using another `-p` name changes volume/network namespaces; stick to one name throughout. The first run pulls images and installs Python dependencies. Never run on a daemon holding production databases.

Observe logs:

```bash
docker compose -p order-flow-lab -f compose.yaml logs --tail=60 db
docker compose -p order-flow-lab -f compose.yaml logs --tail=60 api
docker compose -p order-flow-lab -f compose.yaml logs --tail=60 gateway
```

Expect `db` to initialize the cluster and execute the SQL file in the fresh volume; `api` becomes ready after reading the catalog; `gateway` starts once `api` is healthy. However, `up -d` exiting `0` **does not mean `POST` orders work**. It only confirms containers initialized per the model.

### Step 2 — Distinguishing Health Endpoints from Real Data Reads

From the **host machine running Docker**:

```bash
curl -i http://127.0.0.1:18080/health
curl -i http://127.0.0.1:18080/api/catalog/BOOK-01
```

Expected:

```text
GET /health                  → HTTP 200; gateway-ok
GET /api/catalog/BOOK-01     → HTTP 200; {"sku":"BOOK-01","stock":5}
```

The first hits Nginx only; the second traverses **gateway → API → PostgreSQL** and back. If `GET` catalog returns `200` with stock other than `5`, you may be reusing a named volume from an earlier run; **do not delete the volume immediately**—inspect the data and project name first.

On Windows PowerShell, `curl` may alias another cmdlet depending on version; use `curl.exe` for curl flags, or use `Invoke-RestMethod` with PowerShell syntax.

### Step 3 — Sending an Order Creation Request from a Real Client

```bash
curl -i -X POST http://127.0.0.1:18080/api/orders \
  -H 'Content-Type: application/json' \
  -d '{"sku":"BOOK-01","quantity":2}'
```

On a fresh volume, expect **`201 Created`** and JSON like:

```json
{
  "order_id": 1,
  "sku": "BOOK-01",
  "quantity": 2,
  "status": "accepted",
  "remaining_stock": 3
}
```

Note `order_id=1` applies only if the table started fresh with no prior orders; on an existing volume or repeated calls, IDs increment. In automated tests, **parse the ID from the response** instead of hardcoding `1`. The `X-Request-ID` response header also appears and can be matched in API logs.

Asserting status `201` alone is insufficient; verify `sku`, `quantity`, `status`, and `remaining_stock`. Also avoid blindly retrying `POST` if a response drops: the server may have committed the order even though the client missed the response, creating a duplicate order.

### Step 4 — Reading Back via API and Cross-Checking DB State

Assuming the returned `order_id` is `1`:

```bash
curl -i http://127.0.0.1:18080/api/orders/1
curl -i http://127.0.0.1:18080/api/catalog/BOOK-01
```

Expect the order to show `sku=BOOK-01`, `quantity=2`, `status=accepted`, and catalog to show `stock=3`. If the ID differs, substitute the real ID from `POST`.

Inspect the database from inside `db`:

```bash
docker compose -p order-flow-lab -f compose.yaml exec -T db \
  psql -U demo -d orders_demo \
  -c 'SELECT sku, stock FROM products ORDER BY sku;'

docker compose -p order-flow-lab -f compose.yaml exec -T db \
  psql -U demo -d orders_demo \
  -c 'SELECT id, sku, quantity, status FROM orders ORDER BY id;'
```

SQL results must match what the API reported. Querying SQL alone does not replace E2E tests: valid DB data behind a misrouted gateway still fails users. Conversely, valid JSON from an endpoint does not prove a transaction committed without readback or persistence checks.

### Step 5 — Recording the Evidence Chain

```text
1. POST /api/orders
   └─ HTTP 201 + order_id + remaining_stock=3 + X-Request-ID

2. GET /api/orders/{order_id}
   └─ HTTP 200 + sku/quantity/status match POST

3. GET /api/catalog/BOOK-01
   └─ HTTP 200 + stock=3

4. SELECT in PostgreSQL
   └─ New order exists and products.stock=3
```

This provides **two-sided proof**: the client observes the result, and the database persists the exact state. When an asynchronous queue/worker sits behind the API, Step 4 requires polling with a deadline rather than immediate readback; this lesson uses synchronous transactions, so committed data is visible right after `201`.

## 7. Testing Failure Cases and Data Invariants

Well-verified business flows do not stop at happy paths. Send these requests **after creating the quantity-2 order on a fresh volume**, when remaining stock is `3`:

| Request | Expected outcome | Invariant to confirm |
| --- | --- | --- |
| `POST {"sku":"BOOK-01","quantity":0}` | HTTP `400` | No new order, stock stays `3` |
| `POST {"sku":"BOOK-01","quantity":-1}` | HTTP `400` | Stock unchanged |
| `POST {"sku":"BOOK-01","quantity":4}` | HTTP `409` | No new order due to insufficient stock, stock stays `3` |
| `POST {"sku":"UNKNOWN","quantity":1}` | HTTP `404` | No product or order added |
| `POST` with malformed JSON | HTTP `400` | Transaction untouched |
| `GET /api/orders/999999` | HTTP `404` | No new data created |
| `GET /api/catalog/BOOK-01` | HTTP `200`, stock `3` | Unchanged after failed requests |

Example invalid-quantity request:

```bash
curl -i -X POST http://127.0.0.1:18080/api/orders \
  -H 'Content-Type: application/json' \
  -d '{"sku":"BOOK-01","quantity":0}'
```

Example out-of-stock request:

```bash
curl -i -X POST http://127.0.0.1:18080/api/orders \
  -H 'Content-Type: application/json' \
  -d '{"sku":"BOOK-01","quantity":4}'
```

Then re-verify both API and SQL:

```bash
curl -i http://127.0.0.1:18080/api/catalog/BOOK-01

docker compose -p order-flow-lab -f compose.yaml exec -T db \
  psql -U demo -d orders_demo \
  -c 'SELECT count(*) FROM orders;'
```

On a fresh volume after one valid order, `count(*)` must remain **1**; rejected requests must never create orders. This is a **negative path + no-side-effect** assertion—much stronger than checking HTTP `400/404/409` alone.

### Testing Inventory Contention

To test concurrency, set stock to a known value in an **isolated test database**, then fire two concurrent orders whose sum exceeds available stock. For example, with `3` left and two requests each ordering `2`, only **one** may succeed while the other gets insufficient stock. The API relies on `UPDATE ... WHERE stock >= quantity` inside one transaction to prevent overselling at the database layer.

You do not need load-testing tools for this lesson, though CI pipelines can add a concurrency test against a **controlled** dataset reset before each run. Never use `down --volumes` on a real stack to reset test conditions; use isolated project/volumes, transactional rollback fixtures where suitable, or idempotent seeding.

## 8. Verifying Persistence Across Restart, Recreate, and Down/Up

Containers are ephemeral compute; orders and stock live in `db_data`. After placing an order and verifying data:

```bash
docker compose -p order-flow-lab -f compose.yaml down
docker volume inspect order-flow-lab_db_data
docker compose -p order-flow-lab -f compose.yaml up -d
docker compose -p order-flow-lab -f compose.yaml ps -a
```

Then query again:

```bash
curl -i http://127.0.0.1:18080/api/catalog/BOOK-01
curl -i http://127.0.0.1:18080/api/orders/1

docker compose -p order-flow-lab -f compose.yaml exec -T db \
  psql -U demo -d orders_demo \
  -c 'SELECT sku, stock FROM products;'
```

With a fresh volume and first order ID `1`, stock remains `3` and the order persists. Named volumes **are not deleted by standard `down`**. On the next `up`, the SQL init script **does not re-run** to reset stock back to `5`; that is expected PostgreSQL behavior when a cluster already exists in the data directory.

**Never run `docker compose down --volumes`, `docker volume rm`, or `docker volume prune` just to work around failing tests.** Those commands can wipe PostgreSQL data. To test from clean data, start an **isolated test project/volume** or explicitly reset the test database once you confirm old data is unwanted.

### When a Recreated Service Keeps Valid DNS Yet Upstream Fails

If only `api` is recreated, its container IP can change. In the lab, Nginx with `proxy_pass http://api:8000;` normally resolves the upstream name at config load time; depending on Nginx version/config, it can cache the old IP and return `502` after `api` is recreated. This is a textbook example of **all containers healthy while the gateway flow fails**. In the lab, once `api` is healthy, test and reload Nginx:

```bash
docker compose -p order-flow-lab -f compose.yaml exec -T gateway nginx -t
docker compose -p order-flow-lab -f compose.yaml exec -T gateway nginx -s reload
```

In production, configure proxies to re-resolve DNS dynamically, use service discovery, or refresh upstreams per your proxy version—do not rely on manual reloads for HA. During recreates, never rely on `depends_on` to keep downstream connections alive continuously.

## 9. Inspecting Logs and Pinpointing the Exact Failing Tier

### Tracing One Request Through Gateway and API

The gateway generates `X-Request-ID`, and the API logs:

```text
request_id=<request-id> method=POST path=/api/orders
```

After sending a `POST`, inspect:

```bash
docker compose -p order-flow-lab -f compose.yaml logs --tail=80 gateway
docker compose -p order-flow-lab -f compose.yaml logs --tail=80 api
docker compose -p order-flow-lab -f compose.yaml logs --tail=80 db
```

Default Nginx access logs show method/path/status, yet **do not include request IDs** unless `log_format` is customized. In real projects, include `$request_id` in gateway logs and use structured logging in the API to correlate end-to-end; in the lab, the response `X-Request-ID` header and API `request_id` log provide an initial link.

Capture at minimum: timestamp, service name, request ID, method, path, status, latency, backend error code, and transaction outcome where relevant. **Never log passwords, secret files, personal data, or sensitive raw request bodies** when debugging.

### Symptom → Tier to Inspect Matrix

| Symptom | Suspected tier | Next check |
| --- | --- | --- |
| `curl: Connection refused` at `127.0.0.1:18080` | Host port / gateway | `compose ps`, `port gateway 80`, gateway logs, host port conflict |
| `GET /health` returns `200` yet `/api/catalog` returns `502` | Gateway → API | `api` DNS, upstream IP, API port `8000`, reload Nginx after recreate |
| `/api/orders` returns Nginx HTML `404` | Routing | Check `location /api/`, `proxy_pass`, and `/api/` prefix |
| `/api/orders` returns JSON `404` `unknown_sku` | API/data rules | Verify SKU exists in DB |
| `/api/orders` returns `400` | Payload | `Content-Type`, JSON syntax, quantity type/range |
| `/api/orders` returns `409` | Business rule | Insufficient stock; query `products` |
| `/api/orders` returns `503` and API logs DB error | API → PostgreSQL | `db` DNS, port `5432`, secret/auth, schema, logs |
| API live `200` yet ready `503` | Database/schema dependency | Check `products`, DB health, grants, volume |
| `POST` `201` yet `GET` order mismatches | API/DB correctness | Query SQL directly, check transaction/serialization/ID |
| Data "lost" after `down/up` | Volume/project/DB selection | Check `-p`, `db_data`, mount target, Docker context, and DB URL |
| Two orders created from one client action | Retries / idempotency | Check `POST` retries, request IDs, idempotency-key design |

Walk layer by layer: **host → published port → gateway routing → API listener → DB DNS/TCP → schema/credentials → transaction → state readback**. Never publish the database port to the host to fix a proxy `404`; never delete a volume because a healthcheck turned `unhealthy`.

## 10. Reproducible Testing in CI and Integration Environments

Turning a manual check into a **reliable test**—not a one-off lucky click—requires controlling inputs and pass/fail criteria:

1. Use a **unique Compose project name per CI job** to avoid sharing containers, ports, and named volumes inadvertently.
2. Pin reproducible images, dependencies, and test secret files; never rely on host directories or databases living only on an author's laptop.
3. Start the stack and wait for readiness with a bounded timeout instead of firing requests immediately after `up -d`.
4. Send requests through the **gateway like a real client**; never bypass ingress to call the Flask API directly.
5. Assert HTTP statuses, JSON fields, transaction state, and **negative paths**.
6. Test persistence or recreates when required by the system; keep slower lifecycle tests separate from fast unit suites.
7. Collect per-service logs on failure with secrets redacted, then clean up only that test project/volumes per policy.

### Minimum Assertions to Verify

| ID | Test | Pass condition |
| --- | --- | --- |
| E2E-01 | `GET /api/catalog/BOOK-01` before ordering | HTTP `200` and stock `5` on fresh test data |
| E2E-02 | `POST /api/orders` with qty `2` | HTTP `201`, order ID returned, `remaining_stock` `3` |
| E2E-03 | `GET /api/orders/{id}` | HTTP `200`, SKU/qty/status match `POST` |
| E2E-04 | `GET` catalog and SQL query | Both show stock `3` |
| E2E-05 | `POST` qty `0` | HTTP `400`, stock and order count unchanged |
| E2E-06 | `POST` qty `4` with `3` remaining | HTTP `409`, stock and order count unchanged |
| E2E-07 | `down/up` same project and volume | Order persists, stock does not reset |

Starter checks in a supporting shell:

```bash
docker compose -p order-flow-lab -f compose.yaml config --quiet
docker compose -p order-flow-lab -f compose.yaml up -d --build
docker compose -p order-flow-lab -f compose.yaml ps -a

# Test request from the host matching the published port
curl -fsS http://127.0.0.1:18080/api/catalog/BOOK-01
curl -i -X POST http://127.0.0.1:18080/api/orders \
  -H 'Content-Type: application/json' \
  -d '{"sku":"BOOK-01","quantity":2}'
```

These commands are a **smoke workflow**, not a full assertion runner. `curl -fsS` fails on many HTTP errors yet does not compare stock or order counts; `curl -i` only prints responses. A dependable pipeline parses JSON, asserts expected values, checks exit codes, captures logs on failure, and enforces a bounded readiness wait.

**Avoiding host-port collisions in parallel CI:** unique project names do not remap `127.0.0.1:18080`. If multiple CI jobs share a Docker daemon/host, they collide on the host port. Assign a distinct port per job or run the test client inside the Compose network without publishing host ports—making sure tests still hit the **gateway** rather than bypassing ingress. For host-based E2E tests like this lab, coordinating host ports is mandatory for reproducibility.

### Test Data and Run Independence

Running the same `POST` script twice on the same named volume causes the second run to return `201` with `remaining_stock` `1` instead of `3`; assertions expecting initial stock `5` fail even though the system works. That is an **unisolated test precondition**. Pick an appropriate isolation method:

- Each job uses its own project/volume, initialized from controlled seed data.
- Test setup resets data to a known state **in an isolated test database**, never touching real data.
- Tests create unique SKUs/orders with cleanup or transactional rollback where applicable.

Never run `down --volumes` or prune global volumes as a "reset trick" in environments holding non-test data. For ephemeral CI-owned projects, policy may delete the test volume after capturing logs/artifacts; keep that strictly separate from real stack operations.

## 11. Scenarios Beyond the Lab's Happy Path

### Reconnecting When DB or API Restarts

`depends_on.condition: service_healthy` only coordinates startup per the Compose model. If PostgreSQL restarts later, the running API can hit connection errors or return `503`. Real applications need timeouts, backoff retries for recoverable errors, and connection pool management. Never unconditionally retry mutating requests, especially `POST` without idempotency.

### Asynchronous Tasks and Eventual Consistency

When a workflow adds a `worker` service consuming events from a queue, `202 Accepted` only means the request was accepted for processing; it does **not** prove the worker finished, emails sent, or the database updated. Tests must track the job ID to a terminal state using bounded polling and verify outcomes, rather than adding `sleep 5` and guessing success.

### Privileges and Secrets

The minimal lab uses the bootstrap role to avoid complex SQL grants. In real deployments, the API needs a dedicated least-privilege role; Nginx should never receive DB secrets; the database should not publish `5432`; networks and firewalls must be reviewed. Production E2E tests must cover auth/authorization rather than treating an unauthenticated lab as security proof. Protect secret files, responses, and logs—especially when archiving `docker compose config` or `docker inspect` output as CI artifacts.

### Healthchecks and Monitoring

Healthchecks should never place orders, deduct inventory, or send notifications every few seconds. **Write-heavy** checks belong in controlled synthetic transactions/E2E suites using isolated test data. Keep liveness light, readiness focused on essential dependencies, and business tests focused on user outcomes. Separating these layers prevents monitoring from corrupting business data.

## 12. Checklist Before Calling a Multi-Tier Stack "Verified"

- [ ] Clearly documented which endpoint clients call, through which services, to which DB/queue.
- [ ] Never use `docker compose ps` or `GET /health` alone as business completion criteria.
- [ ] Publish only the gateway to the host when needed; API/DB talk via service DNS and container ports.
- [ ] Per-tier healthcheck/readiness probes with bounded startup wait timeouts.
- [ ] Deterministic test data with isolated projects/volumes, not leftover state.
- [ ] Verify both HTTP status **and** JSON payload—not merely checking for `"ok"` in the body.
- [ ] After a successful `POST`, read back the order/catalog and query the DB to confirm commit.
- [ ] For invalid or out-of-stock requests, confirm **zero side effects**.
- [ ] Under concurrent transactions, verify invariants such as non-negative stock.
- [ ] With async workers, poll job completion with a deadline instead of checking only worker `running` state.
- [ ] Request IDs and per-service logs trace errors without leaking passwords or sensitive payloads.
- [ ] Verify persistence across recreate and `down`/`up` with the named volume; never wipe data casually to reset.
- [ ] Verify Nginx path rewriting, stale upstream DNS handling, and connection recovery when services restart.
- [ ] CI enforces real assertions, timeouts, log collection, and project-scoped cleanup.

### Self-Check Questions

**Question 1:** Both `gateway` and `api` are healthy, yet `POST /api/orders` returns `404`. Can you conclude the database failed? **No.** Check whether the status/body came from Nginx or Flask, inspect `proxy_pass`, `/api/orders` routing, and the SKU; PostgreSQL may be completely fine.

**Question 2:** `POST` returned `201` with `remaining_stock=3`. Is verification complete? **Not yet.** Read back the order/catalog via `GET` and, where appropriate, query SQL to confirm the DB committed the transaction.

**Question 3:** `pg_isready` succeeds yet the API cannot read the `products` table. What is missing? **Check schema, grants, database name, and the actual secret**, because the DB healthcheck only checks connection acceptance.

**Question 4:** Ordering quantity `4` with `3` remaining returns `409`. What is the next critical assertion? **No new order was created and stock remains `3`.** Negative tests must verify no side effects occurred.

**Question 5:** After `down`/`up` on the same project, stock remains `3` instead of resetting to `5`. Is that a bug? **No.** The named volume preserved the PostgreSQL cluster; init scripts only run on fresh bootstrap.

**Question 6:** Two CI jobs use different `-p` names yet both publish `127.0.0.1:18080` on one daemon. Can they run concurrently? **Usually no**, because they contend for the same host IP/protocol/port. Assign unique host ports or run test clients inside the Docker network through the gateway.

**Question 7:** A `POST` request times out after being sent by the client. Is it safe to retry immediately without checking? **Not by default.** The server may already have committed the order. Use idempotency keys, transaction status checks, or reconciliation before retrying writes.

**Conclusion:** A multi-tier Docker Compose stack is only properly verified when **real requests traverse the entire serving path** and business effects hold: the gateway routes accurately, the API honors its contract, PostgreSQL commits valid state, and clients read back consistent results. `ps`, healthchecks, and readiness are necessary steps, not sufficient on their own. Designing tests around business invariants—covering happy paths, negative paths, persistence, and service restarts—makes dev and integration-testing stacks reproducible and trustworthy.
