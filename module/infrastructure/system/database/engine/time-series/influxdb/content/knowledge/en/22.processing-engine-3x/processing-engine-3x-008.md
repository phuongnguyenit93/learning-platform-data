# Testing Plugins, Managing Packages, and Pinning Dependencies

## Goal: Turn a Processing Engine Plugin into a Verifiable and Reproducible Component

InfluxDB 3 plugins are Python code running inside the embedded Processing Engine within the server. Plugins can be invoked when data is flushed to the WAL, on a schedule, or via HTTP requests. Because plugins run right inside the database environment, even a minor change in source code, libraries, or Python version can affect ingestion, queries, process node resources, and external systems called by the plugin.

A plugin is only ready for deployment when the operations team can answer four questions:

1. **Has the source code been tested?** Have pure logic, trigger function signatures, input data, outputs, and error cases been verified?
2. **Where do the libraries run?** Have packages been installed into the exact Python virtual environment used by the Processing Engine?
3. **Are versions reproducible?** Do the same plugin source and dependency lock create an equivalent environment in development, staging, and production?
4. **Are updates controlled?** Can you identify which plugin, packages, and versions are running, and can you roll back to a verified version?

This lesson belongs to the **Processing Engine (3.x)** chapter of the `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` module. It focuses on plugin testing, installing/managing Python packages, and pinning dependencies. Examples use InfluxDB 3 Core and Enterprise; Enterprise-only or version-dependent points are marked separately.

After this lesson, you will be able to:

- Distinguish unit tests, server-side plugin tests, and integration tests by trigger type.
- Use `influxdb3 test wal_plugin` and `influxdb3 test schedule_plugin` for their intended purposes.
- Understand the side-effect boundaries of plugin tests: queries still hit the target server, while writes are returned instead of committed to the database.
- Decouple business logic from the runtime API for easier testing.
- Install libraries into the exact embedded Python virtual environment.
- Use requirements files to pin direct packages and transitive dependencies.
- Configure package allowlists and hash mode in Enterprise.
- Distribute an identical plugin/dependency set across process nodes.
- Detect import errors, false-success package installs, dependency conflicts, and plugin source drift.

## 1. Runtime Scope and Components Requiring Control

### 1.1. Plugins Do Not Run on System Python

The Processing Engine is a Python VM embedded in InfluxDB 3. When the server is configured with `--plugin-dir` or `INFLUXDB3_PLUGIN_DIR`, the engine initializes and creates a Python virtual environment for plugins:

```text
<PLUGIN_DIR>/
├── .venv/                 # Processing Engine Python virtual environment
├── temperature_alert.py   # Single-file plugin
└── scheduled_rollup/      # Multi-file plugin example
    ├── __init__.py        # Required entry point
    ├── transforms.py
    └── settings.py
```

The default virtual environment resides at `<PLUGIN_DIR>/.venv`. Its location can be changed via `--virtual-env-location` or `VIRTUAL_ENV`. The Python bundled with InfluxDB 3 is the runtime that plugins must be compatible with.

Do not install packages into the system-wide Python and assume plugins will be able to import them. The following example does not configure the Processing Engine environment:

```bash
python -m pip install pandas
```

Instead, use the InfluxDB package management command:

```bash
influxdb3 install package pandas
```

If a custom virtual environment must be created, use the Python interpreter bundled with InfluxDB 3. Creating a venv with the system Python can lead to runtime errors or plugin import failures.

### 1.2. Plugins, Triggers, and Packages Are Three Separate Components

| Component | Contents to manage |
|---|---|
| Plugin source | `.py` files, multi-file plugin directories, helper modules, and version identifiers |
| Trigger | Database, trigger specification, arguments, enable/disable state, node placement, and error behavior |
| Package environment | Python runtime, direct packages, transitive packages, versions, and distribution sources |

Editing plugin source does not automatically change trigger configuration. Updating packages does not automatically verify that all plugins still import cleanly. Therefore, all three components must be tested together as a single release candidate.

### 1.3. Trigger Types Determine Testing Strategy

| Trigger type | Entry point | When it runs | Appropriate testing approach |
|---|---|---|---|
| WAL rows (`table:` or `all_tables`) | `process_writes(influxdb3_local, table_batches, args=None)` | When data is flushed to the WAL | Logic unit tests + `influxdb3 test wal_plugin` |
| Scheduled (`every:` or `cron:`) | `process_scheduled_call(influxdb3_local, call_time, args=None)` | On schedule | Logic unit tests + `influxdb3 test schedule_plugin` |
| HTTP request (`request:`) | `process_request(influxdb3_local, query_parameters, request_headers, request_body, args=None)` | When `/api/v3/engine/<path>` receives a request | Parser/handler unit tests + HTTP integration tests on staging |

WAL triggers typically fire when the server flushes the WAL, defaulting to roughly once per second. Scheduled triggers use a duration or cron expression. HTTP request triggers expose custom endpoints. Do not reuse the same test input across all three types because their entry points and inputs differ.

### 1.4. Core and Enterprise in a Cluster

Core runs the Processing Engine on a single node. In an Enterprise cluster, consider a standalone process node to isolate plugin CPU/RAM from ingestion and queries.

A process node does not store writes or serve queries directly; it calls query nodes and ingest nodes over the internode protocol. Packages are installed onto the node receiving the command. If a cluster has multiple process nodes, the same plugin source and dependency set must be deployed to every node.

Standalone process nodes support WAL triggers reading the WAL from other ingest nodes starting in InfluxDB 3 Enterprise 3.12.0. Prior to 3.12.0, triggers could be created, but WAL triggers on a standalone process node would not run because the node could not read WALs from other nodes. When testing clusters, always verify the version before debugging plugin failures.

## 2. Multi-Layer Testing Strategy

### 2.1. Layer 1 — Unit Testing Pure Logic

Most business logic does not need database access:

- Unit conversions.
- Alert threshold classification.
- Missing-data or bad-type checks.
- Rollup calculations.
- Device name normalization.
- Building webhook payloads.
- Determining retry or deduplication policies.

Extract such logic into pure Python functions. For example:

```python
# transforms.py

def classify_temperature(value_c, threshold_c):
    if value_c is None:
        return "unknown"
    if float(value_c) >= float(threshold_c):
        return "high"
    return "normal"


def normalize_sensor_id(value):
    if value is None:
        raise ValueError("sensor_id is required")
    normalized = str(value).strip().lower()
    if not normalized:
        raise ValueError("sensor_id is empty")
    return normalized
```

Write unit tests covering each branch:

```python
# test_transforms.py

import unittest

from transforms import classify_temperature, normalize_sensor_id


class TemperatureTests(unittest.TestCase):
    def test_value_below_threshold(self):
        self.assertEqual(classify_temperature(72.0, 80.0), "normal")

    def test_value_at_threshold(self):
        self.assertEqual(classify_temperature(80.0, 80.0), "high")

    def test_missing_value(self):
        self.assertEqual(classify_temperature(None, 80.0), "unknown")


class SensorIdTests(unittest.TestCase):
    def test_normalizes_whitespace_and_case(self):
        self.assertEqual(normalize_sensor_id(" Sensor-A "), "sensor-a")

    def test_rejects_empty_value(self):
        with self.assertRaises(ValueError):
            normalize_sensor_id("  ")


if __name__ == "__main__":
    unittest.main()
```

Unit tests can run in a standard development Python environment because they only test pure functions. Do not import or instantiate `influxdb3_local` in these tests; the runtime injects that object when calling the plugin.

### 2.2. Layer 2 — Testing Signatures and the Processing Engine Adapter

Entry points must have signatures compatible with triggers. Keep runtime API calls in a thin adapter layer:

Trigger arguments are passed as a string-to-string mapping; parse data types at the entry point and validate errors before processing batches.

```python
# temperature_alert.py

from transforms import classify_temperature, normalize_sensor_id


def process_writes(influxdb3_local, table_batches, args=None):
    args = args or {}
    threshold = float(args.get("threshold_c", "80"))

    for table_batch in table_batches:
        table_name = table_batch["table_name"]

        for row in table_batch["rows"]:
            sensor_raw = row.get("sensor_id")
            value_c = row.get("temperature_c")
            if sensor_raw is None or value_c is None:
                influxdb3_local.warn(
                    f"Skip incomplete row from table {table_name}"
                )
                continue

            sensor_id = normalize_sensor_id(sensor_raw)
            severity = classify_temperature(value_c, threshold)

            if severity != "high":
                continue

            line = LineBuilder("temperature_alerts")
            line.tag("sensor_id", sensor_id)
            line.tag("source_table", table_name)
            line.float64_field("temperature_c", float(value_c))
            line.string_field("severity", severity)
            influxdb3_local.write(line)

            influxdb3_local.info(
                f"High temperature detected for sensor {sensor_id}"
            )
```

`LineBuilder` is provided in plugins by the runtime; no import from a Python module is needed. `influxdb3_local` is likewise a runtime object passed to the entry point, not a package developers install themselves.

Test this adapter against edge cases:

- A batch containing multiple rows.
- Multiple table batches in a single invocation.
- Missing fields or null values.
- Invalid numeric values.
- Missing or wrongly typed trigger arguments.
- An empty batch.
- Receiving the same data multiple times.

If a plugin writes derived data back into a table monitored by `all_tables`, include rules to exclude target tables or identify sources to avoid self-triggering loops. Use `table:<TABLE_NAME>` triggers to narrow scope if only one source table is needed.

### 2.3. Layer 3 — Server-Side Plugin Tests

InfluxDB 3 provides `influxdb3 test` commands to run plugins inside the Processing Engine environment without creating live triggers:

- `influxdb3 test wal_plugin`: simulates Line Protocol input for `process_writes`.
- `influxdb3 test schedule_plugin`: simulates scheduled calls for `process_scheduled_call`.

During a plugin test:

- Queries executed by the plugin still run on the server specified by `--host`.
- Writes requested by the plugin are not committed to the database; write results are returned to the caller for inspection.
- Input arguments can be passed to simulate trigger configuration.
- You can edit plugin files and re-run tests for rapid iteration.

This is a strong environment for verifying outputs and runtime errors, but it is not a complete sandbox: queries still read real data on the target server, and HTTP/SDK calls to external systems will still produce real side effects if the plugin makes them.

In production, `influxdb3_local.write()` queues writes and flushes them when the plugin completes; `write_sync()` writes synchronously while the plugin executes. Use plugin tests to inspect output lines, then integration tests to confirm data is actually persisted to the database.

### 2.4. Layer 4 — Integration Testing for Request Triggers

Current CLI documentation provides test subcommands for WAL and scheduled plugins. For HTTP request plugins, unit-test pure handlers and then invoke the live endpoint in an InfluxDB 3 staging instance or test database.

Example request trigger:

```bash
influxdb3 create trigger \
  --database plugin_test \
  --path webhook_handler.py \
  --trigger-spec "request:temperature-check" \
  temperature_check
```

Call the endpoint:

```bash
curl --request POST \
  "http://localhost:8181/api/v3/engine/temperature-check" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --header "Content-Type: application/json" \
  --data '{"sensor_id":"sensor-01","temperature_c":86.2}'
```

Request trigger endpoints can write data or call external services per plugin logic. Run integration tests only against staging or mock services; never send test payloads to production endpoints without evaluating side effects.

## 3. Using `influxdb3 test wal_plugin`

### 3.1. Preparation

Ensure:

- The Processing Engine is enabled via `--plugin-dir` or `INFLUXDB3_PLUGIN_DIR`.
- The plugin file resides in the plugin directory used by the server.
- The test database exists.
- If the plugin queries a table, that table and required test data exist.
- The token has the permissions needed to query the test database.

For `wal_plugin`, provide the plugin filename within the plugin directory. Do not pass arbitrary absolute paths instead of the plugin name if the CLI version expects a filename.

### 3.2. Testing with Inline Line Protocol

Example testing the temperature alert plugin:

```bash
influxdb3 test wal_plugin \
  --host http://localhost:8181 \
  --database plugin_test \
  --token "$INFLUX_TOKEN" \
  --lp 'environment,sensor_id=sensor-01 temperature_c=86.2' \
  --input-arguments 'threshold_c=80' \
  temperature_alert.py
```

Checks to inspect:

- Was the plugin loaded and invoked at the right entry point?
- Do input rows have the expected column names and data types?
- Were trigger arguments parsed properly?
- Are there any import errors or exceptions?
- Do write outputs have the right measurements/tags/fields?
- Do query results match data on the test server?

### 3.3. Testing with a Line Protocol File

When multiple input cases are needed, store them in a file:

```text
environment,sensor_id=sensor-01 temperature_c=72.5
environment,sensor_id=sensor-02 temperature_c=86.2
environment,sensor_id=sensor-03 temperature_c=80.0
```

Run:

```bash
influxdb3 test wal_plugin \
  --host http://localhost:8181 \
  --database plugin_test \
  --token "$INFLUX_TOKEN" \
  --file ./fixtures/temperature-input.lp \
  --input-arguments 'threshold_c=80' \
  temperature_alert.py
```

A fixture file should cover these groups:

| Group | Data | Expected result |
|---|---|---|
| Below threshold | 72.5°C | No alert generated |
| At threshold | 80.0°C | Alert generated if rule uses `>=` |
| Above threshold | 86.2°C | Alert generated |
| Different sensor | sensor-02 | Preserves correct sensor tag |
| Missing field | Lacks `temperature_c` | Skipped or logged per policy |
| Invalid data type | Non-numeric value | Controlled error without crashing the whole batch if required by design |

### 3.4. Testing Multiple Trigger Arguments

Do not hardcode thresholds in source if the same plugin runs across multiple environments. Pass thresholds via trigger arguments:

```bash
influxdb3 test wal_plugin \
  --database plugin_test \
  --token "$INFLUX_TOKEN" \
  --lp 'environment,sensor_id=sensor-01 temperature_c=86.2' \
  --input-arguments 'threshold_c=85,alert_level=critical' \
  temperature_alert.py
```

Test additional cases:

- No arguments supplied.
- Empty values.
- Non-numeric values.
- Boundary values exactly equal to the threshold.
- Negative or very large thresholds if permitted by the domain.

Plugins should have explicit defaults and return clear errors on invalid arguments.

### 3.5. Safety Boundaries of WAL Plugin Tests

WAL plugin tests do not commit write outputs to the database. However:

- `influxdb3_local.query()` still queries the live server the CLI connects to.
- If the plugin calls `requests.post()` or external SDKs, requests are still sent for real.
- If the plugin reads shared cache/state, avoid production keys.
- If the plugin depends on pre-existing data, the test database must hold proper fixtures.

Therefore, use a staging host, test database, least-privilege token, and mock endpoints for external integrations.

## 4. Using `influxdb3 test schedule_plugin`

### 4.1. Testing the Scheduled Entry Point

Scheduled plugins use the signature:

```python
def process_scheduled_call(influxdb3_local, call_time, args=None):
    args = args or {}
    window = args.get("window", "15m")
    influxdb3_local.info(
        f"Scheduled run at {call_time}; window={window}"
    )
```

Test command:

```bash
influxdb3 test schedule_plugin \
  --host http://localhost:8181 \
  --database plugin_test \
  --token "$INFLUX_TOKEN" \
  --input-arguments 'window=15m' \
  --schedule "0 0 * * * ?" \
  ./plugins/scheduled_rollup.py
```

The `--schedule` option takes a six-field Quartz cron expression, unlike common five-field Unix cron. For example, `0 0 * * * ?` simulates the top of every hour. The CLI has a default schedule if `--schedule` is omitted.

### 4.2. Testing Time-Based Logic

Scheduled plugins commonly suffer from time-boundary bugs:

- Do two consecutive windows overlap or drop boundary points?
- Does the cron timezone match expectations?
- Is `call_time` used as the processing reference, or does the plugin call `now()` directly?
- Do retries after restarts create duplicate rollups?
- Has data for the current window finished arriving, or is late ingestion still occurring?

Separate window-calculation functions from the entry point:

```python
def window_bounds(call_time, window_seconds):
    end_time = call_time
    start_time = end_time - window_seconds
    return start_time, end_time
```

Use the `call_time` passed by the runtime instead of reading the system clock in multiple places; this keeps unit tests deterministic and prevents varying results across runs.

## 5. Testing Request Triggers and External Integrations

### 5.1. Separating Parsers from HTTP Communication

Request plugins receive query parameters, headers, request body, and trigger arguments. Extract JSON parsing/validation into pure functions:

```python
import json


def parse_temperature_request(request_body):
    if not request_body:
        raise ValueError("request body is required")

    payload = json.loads(request_body)
    sensor_id = str(payload["sensor_id"]).strip().lower()
    temperature_c = float(payload["temperature_c"])

    if not sensor_id:
        raise ValueError("sensor_id is required")

    return sensor_id, temperature_c
```

Unit-test the parser with valid JSON, missing keys, wrong types, empty bodies, and malformed JSON. No InfluxDB instance is needed to verify these cases.

`query_parameters` and `request_headers` carry request metadata; `request_body` holds the submitted payload for parsing according to the received content type.

The entry point can call the parser and return a JSON response:

```python
def process_request(
    influxdb3_local,
    query_parameters,
    request_headers,
    request_body,
    args=None,
):
    sensor_id, temperature_c = parse_temperature_request(request_body)
    line = LineBuilder("request_temperature_events")
    line.tag("sensor_id", sensor_id)
    line.float64_field("temperature_c", temperature_c)
    influxdb3_local.write(line)

    return {
        "status": "accepted",
        "sensor_id": sensor_id,
        "temperature_c": temperature_c,
    }
```

The return value is automatically converted into a JSON response. Verify both the HTTP response and the write output separately, as they are distinct outputs of the handler.

### 5.2. Integration Testing via HTTP Endpoint

Create a request trigger on staging using `request:<REQUEST_PATH>`, then send GET/POST to:

```text
/api/v3/engine/<REQUEST_PATH>
```

Check:

- HTTP status and JSON response.
- Authentication headers and content type.
- Large request bodies, missing fields, and invalid data.
- Timeouts when calling external services.
- Behavior when external endpoints return 429/5xx.
- Idempotency if callers resend the same request.

If the plugin calls webhooks or emits alerts, point it to a mock server or sandbox endpoint. Request tests do not automatically suppress external side effects the way `influxdb3 test wal_plugin` suppresses database writes.

In an Enterprise cluster, request endpoints are served by process nodes. Send requests to the process node that owns the trigger; query nodes or other ingest nodes may return HTTP 404/405 for that path.

### 5.3. Do Not Confuse Test CLI with Live Triggers

`influxdb3 test` runs plugins to inspect behavior without creating registered triggers. When creating a real trigger, trigger configuration, schedule, retries, node placement, and permissions come into play. After server-side tests, still perform a staging integration test with a live trigger before enabling in production.

## 6. Testing Multi-File Plugins

### 6.1. Plugin Layout

Multi-file plugins require `__init__.py` as the entry point:

```text
temperature_alert/
├── __init__.py
├── rules.py
└── formatting.py
```

Example:

```python
# temperature_alert/rules.py

def is_over_limit(value, limit):
    return value is not None and float(value) >= float(limit)
```

```python
# temperature_alert/formatting.py

def normalize_sensor_id(value):
    return str(value).strip().lower()
```

```python
# temperature_alert/__init__.py

from .rules import is_over_limit
from .formatting import normalize_sensor_id


def process_writes(influxdb3_local, table_batches, args=None):
    args = args or {}
    limit = float(args.get("limit", "80"))

    for table_batch in table_batches:
        for row in table_batch["rows"]:
            value = row.get("temperature_c")
            if not is_over_limit(value, limit):
                continue

            sensor_id = normalize_sensor_id(row["sensor_id"])
            line = LineBuilder("temperature_alerts")
            line.tag("sensor_id", sensor_id)
            line.float64_field("temperature_c", float(value))
            influxdb3_local.write(line)
```

### 6.2. Testing the Import Graph

Explicitly verify:

- `__init__.py` imports all helpers cleanly.
- No circular imports exist.
- Filenames/modules do not shadow Python standard library modules.
- No reliance on current working directory.
- No hardcoded absolute paths to files on a developer's machine.
- No assumption that packages installed in system Python exist in the Processing Engine `.venv`.

For multi-file plugins, upload the entire plugin directory; uploading only the entry point file will leave helper modules missing if they do not already exist on the server.

When developing locally, you can upload the whole directory at once:

```bash
influxdb3 create trigger \
  --trigger-spec "table:environment" \
  --path ./plugins/temperature_alert \
  --upload \
  --database plugin_test \
  temperature_alert
```

The `--upload` flag requires an admin token and is intended for development/CI workflows. In production, pre-deploy plugin directories into the plugin directory through a controlled file release process.

### 6.3. Remote Plugins and Version Constraints

Plugins using the `gh:` prefix are fetched from `--plugin-repo`. The default official repository points to the `main` branch, which can change over time.

- InfluxDB fetches remote plugins when creating triggers to validate them, and when triggers start (such as server startup or trigger re-enable).
- Updating a remote file does not automatically reload code in running triggers.
- Starting in InfluxDB 3.12.3, `influxdb3 update trigger --path` can be used with `gh:` paths to re-fetch source.
- On earlier versions, disable and re-enable the trigger to re-fetch source.
- The `gh:` prefix supports only single-file plugins; multi-file plugins must be uploaded locally.

In Enterprise, `--plugin-dir-only` restricts the server to accept only plugins already present in the plugin directory, blocking installs from other sources. This controls plugin source origin; it differs from `--plugin-package-allowlist`, which controls Python packages.

For reproducible releases, avoid pointing production at `main` or mutable URLs. Use versioned local artifacts or a custom repository hosting immutable release paths, e.g.:

```text
https://plugins.example.internal/releases/temperature-alert/1.4.2/temperature_alert.py
```

Record the URL/source revision and plugin checksum in the release manifest.

## 7. Managing Python Packages

### 7.1. Installing Packages via CLI

`influxdb3 install package` installs packages into the Processing Engine virtual environment on the node receiving the request:

```bash
influxdb3 install package \
  --host http://localhost:8181 \
  --token "$ADMIN_TOKEN" \
  requests pandas
```

In Docker:

```bash
docker exec -it influxdb3 \
  influxdb3 install package requests pandas
```

Package installation requires administrative privileges. Packages are installed into the plugin environment, not system-wide Python. The corresponding API is:

```http
POST /api/v3/configure/plugin_environment/install_packages
Content-Type: application/json
Authorization: Bearer <ADMIN_TOKEN>

{
  "packages": ["requests", "pandas", "numpy"]
}
```

The package install API is synchronous: the request blocks until installation completes or returns an error.

### 7.2. Installing from a Requirements File

For plugins with multiple dependencies, manage a requirements file rather than manually installing packages one by one:

```text
# requirements.txt — illustrative example; replace with tested versions
requests==2.32.4
pandas==2.2.3
```

Install:

```bash
influxdb3 install package \
  --host http://localhost:8181 \
  --token "$ADMIN_TOKEN" \
  --requirements ./requirements.txt
```

The packages above represent only direct dependencies. A production environment must also lock transitive dependencies pulled in by the resolver, not just two lines of direct packages.

### 7.3. Choosing Minimal Packages

Every dependency increases:

- Installation and environment startup time.
- Virtual environment disk footprint.
- Number of packages needing CVE monitoring and updates.
- Risk of version or binary wheel conflicts.
- Number of nodes that must stay synchronized.

Prefer the standard library whenever sufficient. Add `pandas`, `numpy`, HTTP clients, or forecasting libraries only when plugins genuinely require them. Avoid installing utility packages just to use one function easily written in standard Python.

### 7.4. Choosing Packages with Compatible Wheels

The Processing Engine uses the Python bundled with InfluxDB 3. Packages with native extensions need wheels compatible with:

- The Python version and ABI bundled with that InfluxDB build.
- The node's operating system and CPU architecture.
- The libc/runtime used by the image or host.

A package installing successfully on a Windows laptop does not prove it installs inside a production Linux container. Install and test on the exact image/OS/architecture targeted for deployment.

### 7.5. Version-Dependent Package Manager Behavior

| Environment | Behavior described in current docs |
|---|---|
| InfluxDB 3 Core | Defaults to `discover` to detect `uv` or `pip`; `uv`, `pip`, or `disabled` can be selected depending on version and config |
| Enterprise prior to 3.10 | Package manager could be selected per version config |
| Enterprise 3.10 and later | `--package-manager` is deprecated; Python and `pip` are bundled, `pip` is always used; `disabled` still blocks installs for compatibility |

Because package manager behavior varies by edition/version, do not copy flags from another server without checking the exact release. On Enterprise 3.10+, remove legacy `--package-manager uv` configs and use the release-supported package management mechanism.

### 7.6. Verifying Packages Actually Import

Do not treat a successful install command as sole proof. A package can be downloaded yet fail to import due to missing transitive dependencies, ABI/OS wheel mismatches, or version conflicts. After installation, run a test plugin that imports the package:

```python
def process_scheduled_call(influxdb3_local, call_time, args=None):
    import pandas
    influxdb3_local.info(
        f"pandas version: {pandas.__version__}"
    )
```

Run `influxdb3 test schedule_plugin` with this plugin to confirm the import and version. Enterprise release notes document fixes for false-success reporting when `pip install` failed; always verify imports because the environment may lack wheels or OS libraries.

## 8. Pinning Dependencies for Environment Reproducibility

### 8.1. Pin Direct Versions

Do not leave unpinned dependencies in production manifests:

```text
# Unpinned — may pull a different version on the next install
requests
pandas

# Direct versions pinned
requests==2.32.4
pandas==2.2.3
```

Version pinning prevents direct packages from silently upgrading when the environment is rebuilt. However, pinning only direct packages does not lock the entire dependency graph.

### 8.2. Lock Transitive Dependencies Too

For instance, `pandas` pulls in other packages. If transitive dependencies remain unpinned, two installs at different times can produce different graphs even when the direct requirements file has not changed.

A complete lock manifest should record:

- Normalized package names.
- Exact versions.
- Every transitive dependency.
- Python runtime version.
- Relevant OS/architecture or platform markers.
- Allowed package index or wheelhouse.
- Artifact hashes if strict supply-chain controls are required.

Do not take a lockfile generated on a different Python/OS and assume it matches the Python runtime bundled in InfluxDB.

### 8.3. Using the Enterprise Package Allowlist

InfluxDB 3 Enterprise supports `--plugin-package-allowlist` to restrict which packages `influxdb3 install package` or the package install API may add to the plugin environment.

Example allowlist file in version-range mode:

```text
--index-url https://pypi.org/simple
requests==2.32.4
urllib3==2.5.0
certifi==2025.11.12
charset-normalizer==3.4.4
idna==3.11
```

The versions above illustrate formatting only. Real files must contain the exact tested package graph, including transitive dependencies.

Start the server with an allowlist:

```bash
influxdb3 serve \
  --node-id process-01 \
  --object-store s3 \
  --plugin-dir /var/lib/influxdb3/plugins \
  --plugin-package-allowlist /etc/influxdb3/plugin-packages.txt
```

The allowlist does not install packages by itself; it restricts what install requests can add. Distribute the allowlist file to every node running the Processing Engine.

Allowlist rules:

- Must specify a package source with `--index-url`, or `--no-index` with `--find-links`.
- Each entry can be a package name with a version range; a bare package name allows any version.
- The file must not use `-r`, `-c`, `-e`, URLs, or paths in entries.
- The server also checks transitive dependencies pulled in by requested packages.
- Each process node reads its copy of the allowlist once at startup; modifying the file requires restarting nodes to take effect.
- Current documentation requires `pip` in the virtual environment to be at least version 26.1 for allowlist mode.
- Do not combine the allowlist with `--package-manager disabled` or `--disable-package-management`; the node will refuse to start.

### 8.4. Hash Mode for the Dependency Graph

When the allowlist file includes `--require-hashes` or an entry has `--hash`, the server enters hash mode. Then:

- Every entry must use `name==version`.
- Each package must have at least one hash.
- Every package that installation may pull in must be listed, including transitive dependencies.

Structural template:

```text
--index-url https://pypi.org/simple
--require-hashes
package-a==1.4.2 --hash=sha256:<APPROVED_ARTIFACT_HASH>
dependency-b==3.8.1 --hash=sha256:<APPROVED_ARTIFACT_HASH>
dependency-c==0.9.0 --hash=sha256:<APPROVED_ARTIFACT_HASH>
```

Replace placeholders with hashes obtained from approved artifacts. Never copy example hashes from documentation or invent fake hashes. Hash mode fits environments requiring exact verification of installed artifacts.

### 8.5. Common Allowlist Errors

| HTTP status | Common cause | Resolution |
|---|---|---|
| `400 Bad Request` | Request contains a URL, path, or disallowed pip option | Supply valid package names and version specifiers matching the allowlist |
| `403 Forbidden` | Package/version or dependency not present in allowlist | Add approved dependency, distribute updated allowlist, and restart nodes |
| `409 Conflict` | Install request would replace an already-installed package | Uninstall the package first, then reinstall per procedure |
| `500 Internal Server Error` | Resolver cannot find a package/version within allowlist constraints | Read pip output; verify index, version ranges, and dependency graph |

The allowlist does not restrict uninstalls. When changing an already-installed package, uninstall it first and then install the new version.

### 8.6. Uninstalling or Upgrading Packages

In InfluxDB 3 Enterprise 3.12.3 and later, this command is available:

```bash
influxdb3 uninstall package \
  --host http://localhost:8181 \
  --token "$ADMIN_TOKEN" \
  pandas
```

This command:

- Accepts only package names; version specifiers are ignored.
- Ignores packages that are not installed.
- Does not automatically remove transitive dependencies of the package.
- Refuses to uninstall `pip`, `setuptools`, or `wheel`.
- Requires an admin token.

To change a package version in Enterprise, uninstall the package and reinstall from the approved lock/allowlist. Afterward, re-run plugin tests for every plugin using that package.

## 9. Managing Dependencies Across Multi-Process-Node Clusters

### 9.1. Packages Install Only on the Receiving Node

In an Enterprise cluster, `influxdb3 install package` installs into the virtual environment of the node receiving the request. Packages do not automatically synchronize across other process nodes.

If there are two process nodes:

```text
process-01: pandas 2.2.3, requests 2.32.4
process-02: pandas 2.2.3, requests 2.32.4
```

Both nodes must have the exact same dependency graph and plugin source. Installing only on `process-01` can cause triggers running on `process-02` to fail with `ModuleNotFoundError` or behave differently due to mismatched versions.

### 9.2. Deploying from a Shared Manifest

Recommended workflow:

1. Store plugin source by release ID.
2. Store requirements/lock files alongside the release.
3. Store the allowlist or hash manifest if using Enterprise policies.
4. Install packages on each process node.
5. Verify imports/versions on each node with a plugin test.
6. Copy/upload the exact plugin source to each node.
7. Create or update triggers per planned node placement.
8. Enable triggers only after all nodes match the manifest.

By default, `--node-spec all` selects every process node. With multiple process nodes, WAL and scheduled triggers can execute more than once for the same event. When single execution is desired, specify a node via `--node-spec nodes:<PROCESS_NODE_ID>`; when distributed execution is desired, design plugins idempotently with stable deduplication keys.

Triggers can use `log`, `retry`, or `disable` error behavior. `retry` re-runs immediately after errors; the default maximum attempts is 5. External APIs, derived writes, and notification steps need idempotency keys so retries or recoveries do not produce duplicate side effects.

In a cluster, `--trigger-work-silence-timeout` defaults to 60 seconds. If a node fails to report progress within that window, work may be picked up by another node; hence plugins with side effects outside InfluxDB must tolerate repeated execution. Keep timeout values consistent across process nodes and lower them only after measuring actual processing times.

### 9.3. Versions Prior to 3.12.0

For Enterprise standalone process nodes, WAL triggers require the ability to read WALs of other ingest nodes. Documentation specifies this capability starts in 3.12.0. On older versions, triggers may be accepted yet logs report `Ingest mode not configured; processing engine will not run wal flush triggers`. This cannot be fixed by installing Python packages; upgrade to a supported version or adjust the process architecture.

## 10. Pinning Plugin Source and Trigger Configuration

### 10.1. Release Manifest

Each plugin release should include a manifest:

```yaml
release: temperature-alert-1.4.2
influxdb:
  edition: enterprise
  minimum_version: 3.12.3
plugin:
  name: temperature_alert
  source: releases/temperature-alert/1.4.2/
  entrypoint: __init__.py
  trigger_type: wal
dependencies:
  requirements_file: requirements.txt
  lock_file: requirements.lock
  python_runtime: bundled-with-influxdb3
tests:
  unit: passed
  wal_plugin: passed
  staging_trigger: passed
```

This is an organizational management manifest template for your repository, not a required InfluxDB configuration file.

### 10.2. Recording Trigger Arguments

Trigger arguments can change behavior without modifying plugin source. For reproducible tests/releases, record:

- Database.
- Trigger specification.
- Plugin path and source version.
- Trigger arguments.
- Error behavior and retry settings.
- Node placement.
- Enablement timestamp.

Do not record merely “plugin version 1.4.2” when the same version can run with two different threshold configurations.

### 10.3. Updating a Plugin Without Recreating Triggers

For local plugins, `influxdb3 update trigger` can swap the plugin file referenced by a trigger while keeping trigger configuration. Uploading a new file does not automatically refresh triggers using a `gh:` path. For remote plugins, refresh paths per your InfluxDB version.

Before updating:

- Test the new source on staging.
- Verify package lock compatibility.
- Back up old source and the current manifest.
- Confirm rollback steps if the new plugin fails to import.
- Perform updates within a defined change window.

### 10.4. Avoiding Source Drift

Do not use mutable URLs like `main/latest` in production when reproducibility matters. If using a custom plugin repository, structure paths by release version and never overwrite released artifacts. If plugins are uploaded locally, store checksums of the uploaded file or archive.

For multi-file plugins, checksums should cover the entire release directory, not just `__init__.py`.

## 11. Reference CI/CD Workflow

A pipeline can be structured into stages:

```mermaid
flowchart TD
    A["Commit plugin source + dependency manifest"] --> B["Lint and syntax checks"]
    B --> C["Unit tests for pure logic"]
    C --> D["Resolve and lock dependency graph"]
    D --> E["Build release artifact"]
    E --> F["Install on InfluxDB staging process node"]
    F --> G["Test WAL / schedule plugins"]
    G --> H["HTTP integration tests if request trigger exists"]
    H --> I["Check logs, outputs, and package imports"]
    I --> J["Package manifest + checksum"]
    J --> K["Deploy source and dependencies to process nodes"]
    K --> L["Smoke test and enable trigger"]
```

### 11.1. Pre-Staging Gates

- Python syntax/import checks.
- Unit tests covering all pure logic.
- Input format and schema validation.
- Verify package lock has no open version ranges if reproducibility is required.
- Scan dependencies per organizational security policy.
- Verify no tokens, passwords, or private keys were committed.

### 11.2. Staging Gates

- Install dependencies into the exact Processing Engine venv.
- Confirm packages import cleanly inside the plugin runtime.
- Run WAL plugin tests with representative fixtures.
- Run schedule plugin tests covering cron/time boundaries.
- Run HTTP request tests against a sandbox endpoint.
- Confirm write outputs and query results.
- Verify logs show no exceptions or import warnings.
- Perform a plugin/node restart to verify dependencies persist across restarts.

### 11.3. Production Gates

- Identical InfluxDB version/edition and OS/architecture as staging.
- Matching plugin source checksum.
- Matching dependency lock/allowlist.
- Approved trigger arguments.
- Every process node has the exact package graph installed.
- Release manifest and rollback artifact ready.
- Designated owner monitoring logs after enablement.

## 12. Observing Plugins and Diagnosing Dependencies

### 12.1. Inspecting Plugin Files

Query the system table in the `_internal` database:

```sql
SELECT *
FROM system.plugin_files
ORDER BY plugin_name;
```

Run the query against `_internal`, for example:

```bash
influxdb3 query \
  --database _internal \
  "SELECT * FROM system.plugin_files ORDER BY plugin_name" \
  --token "$ADMIN_TOKEN"
```

`system.plugin_files` exposes file details such as plugin name, filename, path, size, and modification time. This table helps detect stale source files or mismatched releases.

Some releases have bugs where querying `system.plugin_files` on a process node returns a table-not-found error. When encountering this, inspect the plugin directory directly on that node; do not conclude plugins were deleted based solely on an empty system table query.

### 12.2. Inspecting Processing Engine Logs

Plugins can log `info`, `warn`, and `error` via `influxdb3_local`. Logs are recorded in Processing Engine system data.

Example:

```sql
SELECT *
FROM system.processing_engine_logs
ORDER BY time DESC
LIMIT 100;
```

Logs are written to the trigger's database and aggregated in `_internal`. Use this query to view logs across all triggers:

```bash
influxdb3 query \
  --database _internal \
  "SELECT *
   FROM system.processing_engine_logs
   ORDER BY time DESC
   LIMIT 50" \
  --token "$ADMIN_TOKEN"
```

In older releases, the timestamp column may appear as `event_time`; newer releases use `time`. When debugging errors, correlate timestamps, trigger names, node IDs, and messages against the release manifest. Do not inspect only generic server logs if the cluster has multiple process nodes.

### 12.3. Common Failure Matrix

| Symptom | Possible cause | Troubleshooting step |
|---|---|---|
| `ModuleNotFoundError` | Package not installed in plugin venv or installed on another node | Install on the target process node and test import |
| Import works on laptop but fails on server | Used system Python or wheel incompatible with runtime/OS | Use bundled Python and test on matching image/architecture |
| Install reports success but import fails | Core 3.12 can report success when pip install failed | Run a plugin test importing the package and check server logs |
| Different package versions across process nodes | Package installed on only one node | Apply lockfile across all process nodes |
| `403 Forbidden` on install | Package manager disabled or allowlist rejected package/version | Check security settings and allowlist |
| `409 Conflict` with allowlist | Install would replace an installed package | Uninstall package first, then install approved version |
| `500` on install with allowlist | Resolver cannot find version/dependency within permitted bounds | Check index, version ranges, and transitive dependencies |
| Process node fails to start | Allowlist unparseable, missing suitable pip, or conflicting flags | Inspect allowlist file, pip version, and startup logs |
| WAL trigger does not run on process node | Enterprise prior to 3.12.0 cannot read other nodes' WAL | Verify version and node architecture |
| Plugin file updated but old code runs | Remote `gh:` plugin unrefreshed or trigger not restarted | Use `update trigger` path in 3.12.3+ or disable/enable in older builds |
| Multi-file plugin missing modules | Uploaded only entrypoint, missing helper directory | Upload complete plugin directory containing `__init__.py` |
| Schedule test passes but production does not run | Trigger disabled, different cron, wrong node placement, or missing permissions | Inspect trigger config, status, and node |
| Request test writes unexpected data | Test calls live endpoint and plugin has side effects | Use staging database and sandbox services |
| Trigger retries produce duplicate output | Plugin not idempotent or lacks deduplication key | Design idempotency keys and test retries |
| Plugin does not see package changes after restart | Dependency installed into wrong venv or manifest not applied | Verify `PLUGIN_DIR`, venv location, and target install node |

## 13. Practice Exercises and Answers

### Exercise A — Distinguishing Safe Tests

A WAL plugin calls `influxdb3_local.query()` and then `influxdb3_local.write()`. When running `influxdb3 test wal_plugin`, how are the query and write handled?

**Answer:** The query still executes against the server the CLI connects to. The write output is not committed to the database; it is returned to the caller. If the plugin calls an external HTTP service, that request can still produce side effects.

### Exercise B — Testing a Scheduled Plugin

A plugin needs to run at the top of every hour and receive `window=1h`. Which test command is appropriate?

```bash
influxdb3 test schedule_plugin \
  --database plugin_test \
  --token "$INFLUX_TOKEN" \
  --input-arguments 'window=1h' \
  --schedule "0 0 * * * ?" \
  ./plugins/hourly_rollup.py
```

**Answer:** Use `schedule_plugin`, passing database/token, input arguments, and six-field Quartz cron. Then verify time boundaries in unit tests and logs.

### Exercise C — Pinning Packages

A plugin uses `requests` and `pandas`. Why is listing just those two package names in `requirements.txt` insufficient for reproducibility?

**Answer:** The resolver can pick newer versions of both packages and transitive dependencies on subsequent installs. Pin exact versions of both direct and transitive dependencies, record the Python runtime/platform, and preferably verify artifacts with hashes.

### Exercise D — Two Process Nodes

A cluster has `process-01` and `process-02`. Packages were installed on `process-01`, yet a trigger running on `process-02` fails with `ModuleNotFoundError`. What is the cause?

**Answer:** Package installation affects only the node receiving the command. Install the same lock across all process nodes and verify imports on each node.

### Exercise E — Enterprise Allowlist

An install request receives `403` even though the direct package is listed in the allowlist. What should you check?

**Answer:** A transitive dependency pulled in by the package may be missing from the allowlist. In hash mode, every dependency must have an exact version and hash. Check the index, full dependency graph, and ensure the allowlist is distributed to all process nodes.

### Exercise F — Remote Plugin Modified

A trigger uses `gh:org/plugin.py`. The file in the repository was updated, but the trigger still runs old source code.

**Answer:** Remote source is fetched when creating and starting triggers, not auto-reloaded when files change. From 3.12.3, use `influxdb3 update trigger --path` to refresh; in older versions, disable and re-enable the trigger. Production should use immutable release artifact URLs.

## 14. Checklist Before Enabling Production Triggers

- [ ] Verified InfluxDB edition and version.
- [ ] Processing Engine enabled on the right nodes.
- [ ] Plugin entry point signature matches trigger type.
- [ ] Pure logic has unit tests covering success and error branches.
- [ ] WAL plugins tested with `influxdb3 test wal_plugin`.
- [ ] Scheduled plugins tested with `influxdb3 test schedule_plugin`.
- [ ] Request plugins integration-tested on staging.
- [ ] Understood that queries in plugin tests still access the target server.
- [ ] Verified external side effects using mocks/sandboxes.
- [ ] Plugin source has versions/checksums and avoids mutable URLs in production.
- [ ] Multi-file plugins contain `__init__.py` and were uploaded in full.
- [ ] Packages installed into the exact Processing Engine venv.
- [ ] Used Python bundled with InfluxDB 3 if creating a custom venv.
- [ ] Requirements file pins both direct packages and transitive dependencies.
- [ ] Enterprise allowlist/hash mode verified if applicable.
- [ ] All process nodes hold identical plugin source and dependency graphs.
- [ ] Confirmed package imports succeed via plugin test.
- [ ] Verified trigger arguments, retries, and idempotency.
- [ ] Checked logs and plugin files on the appropriate nodes.
- [ ] Release manifest, rollback artifact, and post-enablement monitor assigned.

## 15. Official References for Verification

1. [InfluxDB 3 Core — Process data](https://docs.influxdata.com/influxdb3/core/get-started/process/) — plugins, trigger types, `influxdb3 test`, WAL plugins, and schedule plugins.
2. [InfluxDB 3 Enterprise — Processing engine and Python plugins](https://docs.influxdata.com/influxdb3/enterprise/plugins/) — creating plugins, upload/update, dependency installation, source repositories, and plugin security.
3. [InfluxDB 3 Core — `influxdb3 test wal_plugin`](https://docs.influxdata.com/influxdb3/core/reference/cli/influxdb3/test/wal_plugin/) — Line Protocol input, file fixtures, and trigger arguments.
4. [InfluxDB 3 Core — `influxdb3 test schedule_plugin`](https://docs.influxdata.com/influxdb3/core/reference/cli/influxdb3/test/schedule_plugin/) — cron simulation, input arguments, and database.
5. [InfluxDB 3 Core — `influxdb3 install package`](https://docs.influxdata.com/influxdb3/core/reference/cli/influxdb3/install/package/) — requirements files, virtual environment, and package manager.
6. [InfluxDB 3 Enterprise — Configuration options](https://docs.influxdata.com/influxdb3/enterprise/reference/config-options/) — `plugin-package-allowlist`, hash mode, package manager, and plugin directory.
7. [InfluxDB 3 Enterprise — Standalone process node](https://docs.influxdata.com/influxdb3/enterprise/admin/processing-engine/) — process nodes, package installation on the receiving node, and version 3.12.0 requirement for WAL triggers on standalone nodes.
8. [InfluxDB 3 Enterprise — `influxdb3 uninstall package`](https://docs.influxdata.com/influxdb3/enterprise/reference/cli/influxdb3/uninstall/package/) — uninstalling packages from 3.12.3.
9. [InfluxDB 3 Core — Release notes](https://docs.influxdata.com/influxdb3/core/release-notes/) — version-specific notes on package installation, Processing Engine, and package managers.
10. [InfluxDB 3 Enterprise — Release notes](https://docs.influxdata.com/influxdb3/enterprise/release-notes/) — dependency allowlist changes, package uninstall, and Processing Engine bug fixes.
11. [InfluxDB 3 Enterprise — Query system data](https://docs.influxdata.com/influxdb3/enterprise/admin/query-system-data/) — schemas of `system.plugin_files`, `system.processing_engine_logs`, and querying in `_internal`.
12. [InfluxDB 3 Enterprise — Trigger configuration](https://docs.influxdata.com/influxdb3/enterprise/reference/config-options/) — node placement, package policies, retries, and Processing Engine configurations.

**Remember:** Plugin testing must cover pure logic, server-side tests, and integration tests matching the trigger type. `influxdb3 test wal_plugin` and `schedule_plugin` do not commit write outputs to the database, yet queries still execute on the target server. Packages must be installed into the embedded Python environment of the right process nodes. Pin both direct versions and transitive dependencies; in Enterprise, allowlists and hash mode can control the package graph. Pin plugin source, trigger configuration, and dependency manifests together so every release is reproducible and verifiable.