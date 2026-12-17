# Building a Read-Only Automated Investigation Tool Using Stable API Contracts

## Objectives and Context

When receiving a trace ID from logs, alerts, or incident tickets, operators often open the Jaeger UI, choose the right environment, paste the ID, read spans, and copy findings into a report. This manual workflow is error-prone across multiple clusters, time-consuming, and difficult to standardize across on-call shifts.

You can build a read-only automated investigation tool that fetches traces via a documented API, validates data structures, summarizes critical spans, and outputs structured results ready for tickets or runbooks. The tool should enforce explicit input/output contracts, restrict access scope, and never perform ingest, delete, sampling updates, or Jaeger configuration mutations.

In Jaeger v2, use Query API v3 for new integrations. The endpoint to retrieve a trace by ID is `GET /api/v3/traces/{trace-id}`; responses use OTLP JSON. Internal HTTP endpoints called by the Jaeger UI, such as legacy routes under `/api/traces`, are not stable integration contracts and may change across releases. Automation tools should rely on published APIs and the OTLP schema rather than scraping HTML or mimicking internal UI requests.

This lesson belongs to the **Query API** chapter of the `OBSERVABILITY_TRACING_TOOLING_JAEGER` module. The goal is to design and implement a safe, read-only trace query tool featuring data validation, timeouts, response limits, authentication, and error handling while storing investigation evidence without exposing sensitive payloads.

## Design Principles for a Read-Only Tool

A trustworthy investigation tool upholds these principles:

1. **Call read APIs only:** send HTTP `GET` to Query API v3; never call ingest endpoints, sampling APIs, admin endpoints, or storage write APIs.
2. **Use public contracts:** pin supported API versions and schemas; do not depend on internal UI endpoints.
3. **Controlled environment selection:** users pick `dev`, `test`, or `production`; URLs come from trusted configuration, never arbitrary URLs from user input.
4. **Authentication and encryption:** require HTTPS, tokens issued via a secret manager, and least-privilege query permissions.
5. **Input validation:** validate trace ID format before issuing requests.
6. **Resource limits:** enforce connect/read timeouts, response size limits, and span count caps in reports.
7. **Fail closed:** if schemas mismatch or span trace IDs in the response fail validation, abort and report an error instead of guessing formats.
8. **Minimize sensitive data:** emit only required fields; never dump full attributes, events, or exception payloads into default logs.
9. **Auditable:** record environment, trace ID, query timestamp, API version, and outcome, excluding tokens.

Read-only is an end-to-end property. Using `GET` alone is necessary but insufficient if the tool holds admin rights, accepts arbitrary URLs, or follows redirects to other hosts. Constrain endpoints, identities, and readable data scope together.

## Choosing an API with a Stable Contract

### Query API v3

Given a known trace ID, the tool can call:

```http
GET /api/v3/traces/4bf92f3577b34da6a3ce929d0e0e4736 HTTP/1.1
Host: jaeger-query.example.internal
Accept: application/json
Authorization: Bearer <token>
```

In Jaeger v2, Query API v3 returns trace data in OTLP JSON. The payload typically has this structure:

```text
resourceSpans[]
  resource.attributes[]
  scopeSpans[]
    scope
    spans[]
      traceId
      spanId
      parentSpanId
      name
      kind
      startTimeUnixNano
      endTimeUnixNano
      attributes[]
      events[]
      links[]
      status
```

OTLP JSON is the JSON mapping of Protocol Buffers. Bytes fields such as `traceId`, `spanId`, and `parentSpanId` are Base64-encoded; 64-bit timestamp fields are typically decimal strings. Do not assume trace IDs inside responses are always hexadecimal strings like in the UI.

### Why Avoid Internal UI Endpoints?

The UI may call endpoints built strictly for the frontend, including legacy routes or APIs without cross-release compatibility guarantees. If an automation tool depends on them:

- A Jaeger upgrade can break the tool even while trace querying still works.
- Responses may be tailored for UI rendering rather than serving as a stable data schema.
- The tool may accidentally couple to undocumented query parameters or fields.
- Determining compatibility ownership and when an API changed becomes difficult.

Choose the documented v3 API, record verified Jaeger versions, and run contract tests before upgrades. If a deployed version lacks a needed endpoint, check the compatibility matrix and upgrade or pick a compatible client; never silently fall back to internal endpoints.

## Input and Output Contracts

A focused tool can accept:

| Field | Required | Rules |
|---|---|---|
| `environment` | Yes | Accepts only one value from configured environments, e.g., `dev`, `test`, `production`. |
| `trace_id` | Yes | 128-bit Trace ID of 32 hexadecimal characters; rejects full `traceparent` headers or Span IDs. |
| `requester` | Per audit policy | Identity of the human or job invoking the tool, never secrets. |

Output should be a stable JSON summary, for example:

```json
{
  "api_version": "jaeger-query-v3",
  "environment": "production",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "queried_at": "2026-12-08T10:15:30Z",
  "span_count": 12,
  "services": ["api-gateway", "checkout-service", "payment-service"],
  "error_span_count": 1,
  "slowest_spans": [
    {
      "service": "payment-service",
      "operation": "POST /authorize",
      "duration_ms": 842.4,
      "status": "STATUS_CODE_ERROR"
    }
  ]
}
```

This is a tool-generated summary, not Jaeger's raw API response. Maintain a clear boundary between raw API responses and redacted reports. If raw traces must be saved for deep analysis, store them in an evidence store with proper access controls and retention; never dump raw payloads into default logs.

## Execution Flow

```mermaid
flowchart TD
    I[Input: environment + trace ID] --> V[Validate input]
    V --> C[Resolve trusted Jaeger URL and credentials]
    C --> R[GET Query API v3]
    R --> H[Check HTTP status, content type and size]
    H --> J[Parse OTLP JSON]
    J --> S[Validate trace/span IDs and schema]
    S --> A[Build redacted summary]
    A --> O[Print JSON result]
    H --> E[Structured error]
    J --> E
    S --> E
```

Intentional steps:

1. Validate input before making any network calls.
2. Map environment to a managed URL; never construct hosts from user input.
3. Read tokens from injected environment variables or a secret manager.
4. Send exactly one `GET` request to the trace-by-ID endpoint.
5. Disable redirects; reject non-JSON responses or responses exceeding size limits.
6. Parse OTLP JSON and verify the trace ID on every span.
7. Build a summary containing allowlisted fields only.
8. Return structured errors with codes and context sufficient for operations, without leaking tokens or sensitive payloads.

## Read-Only Python Tool Example

The example below uses `requests`. The tool performs only `GET` against Query API v3, writes no files, and prints only the summary to stdout. Install dependencies in the tool environment via your organization's package management workflow:

```bash
python -m pip install requests
```

Define per-environment URLs via deployment configuration, such as `JAEGER_QUERY_URL_DEV`, `JAEGER_QUERY_URL_TEST`, and `JAEGER_QUERY_URL_PRODUCTION`. Permitted hostnames live in `JAEGER_ALLOWED_HOSTS`. Matching tokens are injected via `JAEGER_BEARER_TOKEN_DEV`, `JAEGER_BEARER_TOKEN_TEST`, or `JAEGER_BEARER_TOKEN_PRODUCTION`.

```python
#!/usr/bin/env python3
import argparse
import base64
import json
import os
import re
import sys
from datetime import datetime, timezone
from urllib.parse import urlparse

import requests

API_VERSION = "jaeger-query-v3"
MAX_RESPONSE_BYTES = 10 * 1024 * 1024
TRACE_ID_RE = re.compile(r"^[0-9a-fA-F]{32}$")


class InvestigationError(Exception):
    pass


def resolve_environment(environment):
    suffix = environment.upper()
    base_url = os.environ.get(f"JAEGER_QUERY_URL_{suffix}", "").rstrip("/")
    if not base_url:
        raise InvestigationError("JAEGER_QUERY_URL is not configured for environment")

    parsed = urlparse(base_url)
    if parsed.scheme not in ("https", "http") or not parsed.hostname:
        raise InvestigationError("Configured Jaeger URL is invalid")
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise InvestigationError("Jaeger URL must not contain credentials or query parameters")

    allowed_hosts = {
        host.strip().lower()
        for host in os.environ.get("JAEGER_ALLOWED_HOSTS", "").split(",")
        if host.strip()
    }
    hostname = parsed.hostname.lower()
    local_http = parsed.scheme == "http" and hostname in ("localhost", "127.0.0.1", "::1")
    if hostname not in allowed_hosts and not local_http:
        raise InvestigationError("Configured Jaeger host is not in JAEGER_ALLOWED_HOSTS")
    if parsed.scheme != "https" and not local_http:
        raise InvestigationError("HTTPS is required outside local development")

    token = os.environ.get(f"JAEGER_BEARER_TOKEN_{suffix}", "")
    ca_bundle = os.environ.get("JAEGER_CA_BUNDLE") or True
    return base_url, token, ca_bundle


def validate_trace_id(trace_id):
    if not TRACE_ID_RE.fullmatch(trace_id):
        raise InvestigationError("trace_id must contain exactly 32 hexadecimal characters")
    if int(trace_id, 16) == 0:
        raise InvestigationError("trace_id must not be all zero")
    return trace_id.lower()


def decode_otlp_id(value, expected_bytes, field_name):
    if not value:
        return ""
    try:
        raw = base64.b64decode(value, validate=True)
    except Exception as exc:
        raise InvestigationError(f"Invalid Base64 in {field_name}") from exc
    if len(raw) != expected_bytes:
        raise InvestigationError(f"Unexpected byte length in {field_name}")
    return raw.hex()


def get_string_attribute(attributes, key):
    for item in attributes or []:
        if item.get("key") != key:
            continue
        value = item.get("value") or {}
        if "stringValue" in value:
            return value["stringValue"]
    return "unknown"


def fetch_trace(base_url, token, ca_bundle, trace_id):
    url = f"{base_url}/api/v3/traces/{trace_id}"
    headers = {"Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    try:
        with requests.get(
            url,
            headers=headers,
            timeout=(3.0, 10.0),
            allow_redirects=False,
            verify=ca_bundle,
            stream=True,
        ) as response:
            if 300 <= response.status_code < 400:
                raise InvestigationError("Jaeger Query API returned a redirect; refusing to follow it")
            if response.status_code == 404:
                raise InvestigationError("Trace not found in the selected Jaeger environment")
            if response.status_code in (401, 403):
                raise InvestigationError("Jaeger Query API authorization failed")
            if response.status_code == 429:
                raise InvestigationError("Jaeger Query API rate limit reached")
            if response.status_code >= 500:
                raise InvestigationError(f"Jaeger Query API server error: HTTP {response.status_code}")
            if response.status_code != 200:
                raise InvestigationError(f"Unexpected Query API status: HTTP {response.status_code}")

            content_type = response.headers.get("Content-Type", "").lower()
            if "application/json" not in content_type and "+json" not in content_type:
                raise InvestigationError("Query API response is not JSON")

            declared_size = response.headers.get("Content-Length")
            if declared_size and int(declared_size) > MAX_RESPONSE_BYTES:
                raise InvestigationError("Trace response exceeds configured size limit")

            body = bytearray()
            for chunk in response.iter_content(chunk_size=65536):
                body.extend(chunk)
                if len(body) > MAX_RESPONSE_BYTES:
                    raise InvestigationError("Trace response exceeds configured size limit")

    except requests.Timeout as exc:
        raise InvestigationError("Query API timed out") from exc
    except requests.RequestException as exc:
        raise InvestigationError("Could not connect to Jaeger Query API") from exc

    try:
        return json.loads(body)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise InvestigationError("Query API returned invalid JSON") from exc


def summarize_trace(payload, requested_trace_id):
    resource_spans = payload.get("resourceSpans")
    if not isinstance(resource_spans, list) or not resource_spans:
        raise InvestigationError("OTLP JSON response has no resourceSpans")

    spans_out = []
    services = set()
    error_count = 0

    for resource_group in resource_spans:
        resource = resource_group.get("resource") or {}
        service_name = get_string_attribute(resource.get("attributes"), "service.name")
        services.add(service_name)

        for scope_group in resource_group.get("scopeSpans") or []:
            spans = scope_group.get("spans") or []
            for span in spans:
                actual_trace_id = decode_otlp_id(span.get("traceId"), 16, "traceId")
                if actual_trace_id != requested_trace_id:
                    raise InvestigationError("Response contains a span for a different trace ID")

                span_id = decode_otlp_id(span.get("spanId"), 8, "spanId")
                parent_id = decode_otlp_id(span.get("parentSpanId"), 8, "parentSpanId")
                try:
                    start_ns = int(span["startTimeUnixNano"])
                    end_ns = int(span["endTimeUnixNano"])
                except (KeyError, TypeError, ValueError) as exc:
                    raise InvestigationError("Span has invalid start/end timestamp") from exc
                if end_ns < start_ns:
                    raise InvestigationError("Span end timestamp precedes start timestamp")

                status = (span.get("status") or {}).get("code", "STATUS_CODE_UNSET")
                if status == "STATUS_CODE_ERROR":
                    error_count += 1

                spans_out.append({
                    "service": service_name,
                    "operation": span.get("name", "unknown"),
                    "span_id": span_id,
                    "parent_span_id": parent_id or None,
                    "kind": span.get("kind", "SPAN_KIND_UNSPECIFIED"),
                    "duration_ms": round((end_ns - start_ns) / 1_000_000, 3),
                    "status": status,
                })

    if not spans_out:
        raise InvestigationError("OTLP JSON response contains no spans")

    spans_out.sort(key=lambda item: item["duration_ms"], reverse=True)
    return {
        "api_version": API_VERSION,
        "trace_id": requested_trace_id,
        "queried_at": datetime.now(timezone.utc).isoformat(),
        "span_count": len(spans_out),
        "services": sorted(services),
        "error_span_count": error_count,
        "slowest_spans": spans_out[:10],
    }


def main():
    parser = argparse.ArgumentParser(description="Read-only Jaeger trace investigator")
    parser.add_argument("--environment", required=True, choices=("dev", "test", "production"))
    parser.add_argument("--trace-id", required=True)
    args = parser.parse_args()

    try:
        trace_id = validate_trace_id(args.trace_id)
        base_url, token, ca_bundle = resolve_environment(args.environment)
        payload = fetch_trace(base_url, token, ca_bundle, trace_id)
        result = summarize_trace(payload, trace_id)
        result["environment"] = args.environment
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except InvestigationError as exc:
        print(json.dumps({"error": str(exc), "environment": args.environment}, ensure_ascii=False), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

Example invocation:

```bash
python jaeger_investigate.py \
  --environment production \
  --trace-id 4bf92f3577b34da6a3ce929d0e0e4736
```

Example environment variables:

```bash
JAEGER_QUERY_URL_PRODUCTION=https://jaeger-query.prod.internal
JAEGER_ALLOWED_HOSTS=jaeger-query.prod.internal,jaeger-query.test.internal
JAEGER_BEARER_TOKEN_PRODUCTION=<inject-from-secret-manager>
JAEGER_CA_BUNDLE=/etc/ssl/certs/internal-ca.pem
```

Secret variables must be injected via runtime environment or a secret manager; never place real tokens in shell history, source code, command-line arguments, or repositories. Production requires HTTPS and certificate validation. Allow only registered hosts; never accept an arbitrary `--base-url` from users because that could turn the tool into an SSRF proxy.

## Explaining Validation Layers in the Tool

### Trace ID Validation

The example restricts the tool to 128-bit trace IDs of 32 hexadecimal characters, matching standard OpenTelemetry trace context. All-zero trace IDs are invalid. Reject:

- 16-character Span IDs.
- Full `traceparent` headers.
- Business request IDs not confirmed to be trace IDs.
- Strings containing hyphens, `0x`, spaces, or custom prefixes.

If a system still holds legacy 64-bit Jaeger data, explicitly verify that release/backend's contract and add a separately tested compatibility mode. Never silently truncate or zero-pad invalid IDs to make them pass.

### Response Caps

A single trace can grow huge when carrying thousands of spans or large attributes/events. The tool must cap response size to avoid exhausting RAM. The example caps at 10 MiB; real limits should reflect P99 trace sizes and query service limits. If a trace exceeds the cap, return an actionable error directing operators to open the Jaeger UI or use an approved export workflow.

Never silently truncate JSON mid-payload. A truncated payload is no longer valid OTLP JSON and can break span relationships. To handle huge traces, use documented API/pagination mechanisms where supported by the version or raise limits deliberately.

### Schema and ID Validation in Responses

OTLP JSON encodes `bytes` fields as Base64. The tool decodes:

- `traceId`: 16 bytes.
- `spanId`: 8 bytes.
- `parentSpanId`: 8 bytes when present.

After decoding, the tool compares every span's trace ID against the requested ID. If any span mismatches, abort processing and raise a schema/data error. Never merge spans from different traces into one report.

`startTimeUnixNano` and `endTimeUnixNano` are 64-bit integers serialized as strings in JSON mapping. Parse them with arbitrary-precision integers; never convert to floating point before computing duration. Check that end is not earlier than start to catch invalid data.

### Summaries and Redaction

The default report includes only service, operation, span ID, parent span ID, kind, duration, and status. It omits full attributes because they may contain:

- URLs or query parameters holding tokens.
- User IDs, emails, or personal data.
- SQL statements and schema metadata.
- Exception messages potentially holding payloads.
- HTTP headers or message bodies.

If an investigation needs a specific attribute, add an explicit field-name allowlist paired with approved redaction rules. Never provide a "dump all" mode on the default production path.

## Handling HTTP Status Codes and Operational Errors

| HTTP Status | Common Meaning | Tool Action |
|---|---|---|
| `200` | Query succeeded | Parse OTLP JSON, validate trace IDs, and build summary. |
| `400` | Invalid Trace ID or request path | Check input and API contract; never alter IDs automatically. |
| `401` | Missing or invalid authentication | Check token injection, issuer, expiry, and proxy auth. |
| `403` | Authenticated but lacks read permission | Check role/authorization for environment and tenant. |
| `404` | Trace not found in queried backend | Check environment, trace ID, sampling, retention, and storage. |
| `429` | Rate limit or query concurrency exceeded | Back off at orchestration layer; do not retry continuously. |
| `3xx` | Endpoint redirects | Tool rejects redirects to avoid forwarding tokens to another host. |
| `5xx` | Query service or backend error | Check Jaeger Query, storage health, and retry per policy. |
| Timeout | Connection or query timed out | Check network, backend latency, and trace size. |

`404` does not prove a trace never existed. The trace may not have been sampled, an exporter may have failed, retention may have expired, or the tool may be querying the wrong environment. Keep error messages neutral and provide an investigation checklist rather than guessing root cause.

## Authentication, Authorization, and Network Safety

The Query API should sit behind authentication/authorization suited to the environment. The tool should use a dedicated identity restricted to reading traces within its needed scope.

- Use bearer tokens or an auth mechanism supported by the organization's gateway.
- Inject tokens from a secret manager; never write them into URLs or logs.
- Enforce TLS and CA verification; never set `verify=False` in production.
- Disable automatic redirect following; endpoints must match an allowlisted host.
- Restrict egress from the tool host strictly to designated Jaeger Query hosts/ports.
- Separate tokens for dev/test/production and never reuse admin credentials.
- Enforce RBAC/tenant authorization at the query gateway and storage.
- Never expose the Query API directly to the Internet just for tool convenience.

A trace ID is not a credential. However, anyone authorized to query traces can view sensitive operational data. Govern Jaeger read access on par with production log read access.

## Load Control and Avoiding Impact on Jaeger

Automated investigation tools can generate heavy load if invoked in bulk by alerts or periodic jobs. To avoid overloading the query backend:

1. Query by trace ID only when a concrete ID is available.
2. Cap concurrency and requests per user/tenant.
3. Enforce explicit connect/read timeouts.
4. Bound response bytes and span counts in summaries.
5. Never retry infinitely; on 429/5xx, apply bounded backoff in the orchestration layer.
6. Cache results briefly if multiple callers request the same trace, respecting retention and access permissions.
7. Never scan all of trace storage via the trace-by-ID API.
8. Monitor query latency, error rates, and request rates generated by the tool.

When searching traces by service, operation, or time range is needed, use the documented search API of the deployed version and enforce time/result bounds. Never write queries hitting Elasticsearch/OpenSearch directly, bypassing Jaeger's contract and authorization.

## Contract Testing and Jaeger Upgrades

Even a documented API needs contract tests in staging. The goal is catching schema or behavior changes before promoting tools to production.

Test suite coverage should include:

- Valid single-span trace.
- Multi-service, multi-span trace with parent-child links.
- Trace with error spans and status messages.
- Trace with events and links.
- Trace with resource attributes and instrumentation scopes.
- Invalid or all-zero Trace IDs.
- Non-existent trace (404).
- Missing/expired token (401) and insufficient permissions (403).
- Response exceeding byte limit.
- Non-OTLP JSON response or missing `resourceSpans`.
- Span with invalid Base64 ID length or mismatched trace ID.
- Query timeouts, 429, and 5xx responses.

When upgrading Jaeger:

1. Read release notes and API documentation for the target version.
2. Confirm the Query API v3 endpoint and response schema remain supported.
3. Run contract tests in staging against known trace fixtures.
4. Compare summaries before/after upgrade, especially IDs, timestamps, kinds, and statuses.
5. Verify authentication, TLS, rate limits, and latency.
6. Promote the tool to production only after contract tests pass.

Do not treat a working Jaeger UI as proof that API-integrated tools remain compatible. The UI may call different endpoints than the tool uses.

## Operations and Auditing

Each investigation should produce a minimal audit record:

| Audit Field | Purpose |
|---|---|
| `queried_at` | Timestamp when the tool called the API. |
| `requester` or job identity | Person or process executing the query. |
| `environment` | Distinguish dev, test, and production. |
| `trace_id` | Identifier of data read. |
| `api_version` | API contract used. |
| `result` | Success, not found, forbidden, timeout, or schema error. |
| `duration_ms` | Track query latency. |

Never write bearer tokens, cookies, raw response bodies, or sensitive attributes into audit logs. If policy mandates saving raw evidence, store it separately in a system with access control, encryption, and retention; default summaries must continue holding allowlisted fields only.

## Tool Implementation Checklist

- [ ] Uses only documented Query API v3, without relying on internal UI endpoints.
- [ ] URLs are resolved from trusted environment configuration, rejecting arbitrary hosts.
- [ ] Sends only HTTP `GET` to `/api/v3/traces/{trace-id}`.
- [ ] Trace IDs are validated prior to calling the API.
- [ ] HTTPS/TLS and CA verification are enabled outside local development.
- [ ] Tokens are injected from a secret manager and never appear in logs.
- [ ] Redirects are refused; hosts are allowlisted.
- [ ] Connect/read timeouts and response size caps are enforced.
- [ ] Content-Type and OTLP JSON schemas are validated.
- [ ] Base64 trace/span IDs are decoded and cross-checked.
- [ ] Timestamps are parsed accurately and durations validated.
- [ ] Summaries emit allowlisted fields only; sensitive attributes are redacted.
- [ ] Handles 400, 401, 403, 404, 429, 5xx, and timeouts.
- [ ] Concurrency/rate limits prevent overloading the Query service.
- [ ] Contract tests run ahead of Jaeger upgrades.
- [ ] Audit records environment, trace ID, requester, API version, and result without secrets.

## Key Takeaways

A read-only automated investigation tool should use a published Query API v3 contract such as `GET /api/v3/traces/{trace-id}` and parse responses as OTLP JSON. Never depend on internal Jaeger UI endpoints. The tool must validate trace IDs, bound timeouts/responses, verify Base64 IDs and timestamps, emit only allowlisted summaries, and handle statuses/errors cleanly.

Read-only guarantees must be enforced across layers: `GET`-only requests, allowlisted URLs, no redirects, HTTPS, query-only tokens, per-environment/per-tenant permissions, and restricted egress. A `404` alone does not prove a trace never existed; check sampling, ingest, retention, and environment. Contract testing in staging is mandatory before upgrading Jaeger or modifying the tool.

## References

- [Jaeger v2.23 – APIs](https://www.jaegertracing.io/docs/2.23/architecture/apis/): Query API v3, trace query endpoints, and documented APIs.
- [Jaeger v2.23 – Getting Started](https://www.jaegertracing.io/docs/2.23/getting-started/): Jaeger Query/UI and trace retrieval.
- [OpenTelemetry Protocol – OTLP JSON](https://opentelemetry.io/docs/specs/otlp/): JSON mapping, bytes/Base64, and Export/trace data schema.
- [OpenTelemetry Trace API](https://opentelemetry.io/docs/specs/otel/trace/api/): TraceId, SpanId, SpanContext, span kind, events, and links.
- [OpenTelemetry – Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/): trace identification and context propagation across services.
- [Requests – Advanced Usage](https://requests.readthedocs.io/en/latest/user/advanced/): TLS verification, timeouts, streaming responses, and session behavior.