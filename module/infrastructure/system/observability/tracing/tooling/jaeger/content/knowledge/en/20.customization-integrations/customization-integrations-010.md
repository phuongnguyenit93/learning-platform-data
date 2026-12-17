# Verifying Data Accessibility When Opening Links from Other Systems

A link from logs, a metrics dashboard, an alert, or an incident management system can take an operator straight to a trace in Jaeger. That link is useful only when the recipient can open the right Jaeger instance, is authenticated, holds permission to view the data, and the trace is still within its retention window. A browser loading the Jaeger page does not prove the trace is accessible; the page may load while queries are rejected, point to the wrong environment, or fail to find the trace.

With Jaeger v2, you must verify the entire path from the source system to the query UI: the trace ID is recorded accurately, the deep link URL matches the UI version, the reverse proxy preserves the base path, the user has access to the Query service, and the backend still retains the trace. This article outlines a procedure for verifying those conditions when integrating Jaeger with external systems.

## 1. How Does a Link to a Trace Work?

The source system typically stores the trace ID inside a log record, metric exemplar, or incident details. When a user clicks the link, the browser navigates to Jaeger UI with the trace ID. The UI reads the ID from the URL and calls the Query service to retrieve the trace from storage.

~~~text
Logs / Metrics / Alert / Incident portal
                |
                | trace_id
                v
        Link template / deep link
                |
                | browser navigation
                v
          Jaeger UI (Jaeger v2)
                |
                | authenticated query
                v
           Query service
                |
                v
           Trace storage
                |
                v
      Trace spans and timeline
~~~

Each step can fail independently:

- The source system fails to record the trace ID or writes it to the wrong field.
- The link template inserts the wrong ID, environment, or base URL.
- The reverse proxy strips the path prefix or routes to the wrong endpoint.
- The user is not signed in or lacks access to the tenant.
- The trace was not ingested, was dropped by sampling, or exceeded retention.
- The Query service cannot reach storage.
- The UI and Query service are incompatible with the deployment configuration.

Therefore, deep link testing must verify both navigation and data accessibility.

## 2. Distinguishing UI Reachability from Trace Readability

There are at least four distinct outcomes:

1. **Cannot open Jaeger:** DNS, TLS, ingress, reverse proxy, or network failure.
2. **Opens Jaeger but prompts for login:** the UI may be reachable, but the auth session is not ready.
3. **Signed in but unauthorized:** the Query request is denied by authorization or tenant policy.
4. **Authorized but trace not found:** invalid trace ID, trace not yet ingested, dropped by sampling/filtering, past retention, or querying the wrong backend.

A check that only asserts HTTP 200 on the landing page misses the latter three failure classes. The final verification target is that an authorized user sees the exact expected trace ID and spans.

## 3. Verifying the Trace ID in the Source System

The Trace ID is the primary join key between logs/metrics/alerts and traces. Under the W3C Trace Context format, a trace ID is 16 bytes, typically represented as 32 hexadecimal characters. An all-zero trace ID is invalid. A span ID is 8 bytes, typically represented as 16 hexadecimal characters.

Example log record:

~~~json
{
  "timestamp": "2026-12-08T10:15:30.125Z",
  "severity": "ERROR",
  "service.name": "checkout-api",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "message": "Payment authorization timed out"
}
~~~

This is illustrative data. Field names may vary by logging pipeline, but the value must be preserved intact without truncation, case corruption, or replacement by a request ID.

Before creating links, verify:

- The Trace ID is exactly 32 hexadecimal characters if using W3C format.
- The value is neither empty nor all zeros.
- The ID belongs to the exact request under investigation.
- The Span ID, if stored, is properly formatted and belongs to that trace ID.
- The log pipeline does not cast the ID to a number, strip leading zeros, or truncate the string.
- The field is indexed/searchable as a string/keyword type rather than numeric.

Do not pull a trace ID from an arbitrary header if the application has not validated context propagation. Untrusted inputs can carry spoofed IDs or generate misleading links.

## 4. Building Deep Links Matching the Jaeger UI URL

Jaeger UI typically provides a direct path to the trace page. A common URL pattern in Jaeger builds is:

~~~text
https://jaeger.example.com/trace/{trace_id}
~~~

The path above is only an example. Exact routes, base paths, and UI behavior can vary by version, reverse proxy, or deployment setup. The safest approach is to open a sample trace in your running Jaeger UI, copy the URL generated by the UI, and use it as the integration template.

Example link template configuration in a log system:

~~~text
https://jaeger.example.com/trace/{trace_id}
~~~

Placeholder syntax depends on the source product. One system may use custom template syntax, while another uses field mappings or different expressions. Never copy placeholders verbatim if the source platform does not support them.

### URL Components to Verify

| Component | Verification Question |
|---|---|
| Scheme | Does it use HTTPS with a valid certificate? |
| Host | Is it the exact Jaeger instance for the target environment? |
| Base path | Is there a path prefix added by ingress or reverse proxy? |
| Route | Does it match the trace route of the running UI release? |
| Trace ID | Is the ID accurate and safely URL-encoded? |
| Query parameters | Are supported tenant, view, or context filters needed? |
| Redirects | Do SSO or gateway redirects preserve the destination URL? |

Never put passwords, bearer tokens, session cookies, or API keys into query strings. URLs routinely surface in browser history, proxy access logs, analytics, and tickets; credentials in URLs can leak through all of them.

## 5. Base Path and Reverse Proxies

Jaeger UI can be served at a root domain or under a path prefix. For example:

~~~text
https://observability.example.com/jaeger/
~~~

If the reverse proxy strips the prefix or forwards the wrong path, the home page may load while static assets or trace routes return 404. Some proxy setups also alter paths before forwarding to Jaeger Query/UI.

Verify:

- Ingress rules have the right host and path.
- The proxy preserves or strips the prefix consistently with Jaeger UI config.
- The UI knows the public URL/base path to use for internal links.
- HTTP-to-HTTPS or SSO redirects preserve the path and trace ID.
- Static assets, API requests, and trace routes all pass through the gateway properly.
- URLs generated by the UI match the public URL used by the source system.

Do not guess a path prefix from Kubernetes service names. Use the actual public URL and test opening traces through the real ingress rather than calling ClusterIP from inside the cluster.

## 6. Authentication and Access Permissions

Jaeger UI and the Query service may sit behind a reverse proxy, identity-aware proxy, or platform authentication layer. Users opening a link from another system need a valid identity in Jaeger.

Common scenarios:

- Existing SSO session in the same browser: the link opens the trace directly.
- Not signed in: the user is redirected to the IdP, then returned to Jaeger.
- Expired session: re-authentication is required.
- Authenticated identity lacking role: the UI opens, but queries fail with 403.
- Source system and Jaeger use separate identity domains: users must sign in or be properly federated.

Check both the UI and Query API. Some deployments protect the UI at ingress while exposing the Query API on a separate route or service; inconsistent protection can let the UI load while queries fail, or inadvertently expose data through an unprotected endpoint.

Never share a single URL embedding a shared token for the whole team. Use SSO or individual access grants, enforce role-based access, and audit per organizational policy.

## 7. Multi-Tenancy and Environments

A platform may have multiple tenants, namespaces, or environments such as development, staging, and production. While Trace IDs are globally unique with very high probability, access controls and storage backends may still be partitioned by tenant or environment.

When constructing links, confirm:

- Whether the link targets the exact Jaeger instance.
- Whether the user is in the right tenant/context.
- Whether tenant identity is derived from authentication, the gateway, or another trusted mechanism.
- Whether the trace belongs to production, staging, or another environment.
- Whether the recipient's permissions cover that data.

Never treat a user-editable tenant query parameter as authorization. Tenant boundaries must be validated at the gateway, identity layer, or Query service. If a trace ID could exist across environments, hosts or contexts must distinguish them clearly.

Example environment-specific links:

~~~text
Production: https://jaeger-prod.example.com/trace/{trace_id}
Staging:    https://jaeger-stg.example.com/trace/{trace_id}
Development:https://jaeger-dev.example.com/trace/{trace_id}
~~~

Do not let production alerts generate links to staging simply because two environments share a default template.

## 8. Traces Must Exist and Remain Within Retention

A valid deep link still fails to show data if the trace was never stored. Verify these conditions:

- The SDK created spans and exported them successfully.
- The Collector received spans via OTLP.
- Sampling policies retained the trace.
- Processors did not filter or drop spans.
- Exporters wrote to the storage backend.
- Storage has not expired retention or dropped the relevant index/partition.
- The Query service is querying the matching backend.

Sampling is an easily overlooked cause. If a head sampler drops a trace before sending, Jaeger cannot return that trace. If tail sampling keeps only errors or high-latency traces, normal requests may have no trace data even though logs carry a trace ID.

Retention also affects older links. An incident ticket may remain open for months while traces are kept for only a few days. When users open links past retention, Jaeger may return a trace-not-found page. That is not necessarily a URL bug.

If long-term investigation is required, establish appropriate archival or retention policies. Do not extend retention merely to keep every historical link alive without evaluating storage volume, cost, and sensitive data exposure.

## 9. Links from Logs

Logs are the most frequent entry point for opening traces. Each request-related log event should carry trace ID and span ID when context is available. Log systems can render hyperlinks from the trace ID field.

Verification workflow:

1. Pick a log event from a known request.
2. Verify the trace ID in the log.
3. Open the URL generated by the field mapping.
4. Confirm the trace ID in Jaeger UI matches the log identically.
5. Check the corresponding span if the log includes a span ID.
6. Confirm users in the same tenant and environment have permission to view the trace.

If logs record a trace ID that Jaeger cannot find, check whether the log was emitted before export, sampling policies, exporter errors, and retention. Do not assume a trace is lost based on a single search with an overly narrow time range.

## 10. Links from Metrics and Exemplars

Metrics aggregate many requests and thus lack a single trace ID. Exemplars attach a sample trace ID to a metric observation, letting operators pivot from a latency or error-rate chart to a concrete trace.

Typical flow:

~~~text
Metric dashboard
       |
       | select exemplar
       v
   trace_id
       |
       v
Jaeger deep link
       |
       v
Specific trace
~~~

For the link to work:

- The metrics backend must store and serve exemplars.
- Instrumentation/collectors must emit exemplars carrying trace context.
- Dashboards must support rendering exemplars.
- The link template must point to the Jaeger UI of the matching environment.
- The trace must still reside in storage and the user must have view permissions.

Not every metric data point includes an exemplar. Missing exemplars do not mean traces are missing; they simply mean that measurement point carries no trace reference under the current setup.

## 11. Links from Alerts and Incident Systems

Alerts can fire from metrics, logs, or aggregation rules. Because an alert often represents multiple requests, links should pass helpful context:

- A sample Trace ID or selected exemplar.
- Service and environment.
- Alert start/end timestamps.
- Related incident ID or dashboard URL.

If an alert has no trace ID, it can link to the Jaeger UI with service/time range if your deployed UI and query routes support opening with those parameters. Never invent unverified query parameters.

When alerts travel via email or chat, clients may automatically shorten, encode, or rewrite URLs. Test links after delivery through the full notification channel rather than inspecting only the raw template inside the alert rule.

## 12. URL Encoding and Data Protection

Hexadecimal Trace IDs normally contain only URL-safe characters, whereas other query parameters like service names, operations, or tag values can include spaces, plus signs, slashes, or special characters.

Principles:

- Encode each parameter per URL encoding rules.
- Never concatenate user input directly into paths or queries.
- Never double-encode trace IDs or path prefixes.
- Never place raw queries, SQL, user identifiers, or sensitive baggage in URLs.
- Never place credentials in URLs.
- Verify redirects do not drop or alter parameters.

For example, a service parameter containing spaces must be properly URL-encoded rather than appended raw into a query. Prefer your language or platform's URL builder library over ad-hoc character replacements.

If links are constructed from user-influenced data, validate trace IDs against expected formats and allowlist Jaeger hosts. This mitigates open redirects and links pointing to malicious hosts.

## 13. Is CORS Required?

When a user clicks a link and the browser performs a full-page navigation to Jaeger UI, that is standard navigation; CORS is not required to open a URL. CORS mainly applies when JavaScript on another origin calls the Query API via `fetch`/XHR or accesses cross-origin resources.

Distinguish:

- **Top-level navigation:** browser opens the Jaeger URL; requires proper DNS, TLS, routing, and authentication.
- **Cross-origin fetch:** source app calls Query API via JavaScript; requires proper CORS policy, credentials handling, and authorization.
- **Server-to-server request:** source backend calls Jaeger Query; CORS does not apply, though network access and service authentication are required.

Never loosen CORS broadly just to make a hyperlink work. If an integration uses `fetch`, restrict allowed origins, methods, and headers strictly as needed; never combine wildcard origins with credentials.

## 14. Testing from the End User's Perspective

Test using the same network and browser session an actual operator uses. A link may succeed from an admin host inside the cluster while failing for users over VPN or corporate networks.

Test matrix:

| Check | Expected Result |
|---|---|
| Open Jaeger host | Valid DNS and TLS |
| Open deep link URL | UI displays trace page or prompts for login |
| SSO redirect | Returns to exact trace URL after login |
| Authorized user | Query returns the right trace |
| Unauthorized user | Access denied without leaking spans |
| Invalid trace ID | UI clearly shows not found or empty result |
| Trace past retention | Reports no data, distinguishable from network errors |
| Another environment | Link never points to the wrong instance |
| Base path via proxy | Both static assets and trace routes work |
| Opened from email/chat | URL is not truncated or mis-encoded |

Test with at least one regular user and one privileged admin user. Testing only with high-privilege accounts can mask authorization bugs.

## 15. Troubleshooting by Error Code and Symptom

| Symptom | Possible Cause | Investigation Direction |
|---|---|---|
| DNS error or TLS warning | Wrong host, DNS, or certificate | Check public hostname, certificate chain, and DNS |
| 404 on trace route | Wrong UI route, base path, or trace ID | Copy link from same-release UI and check proxy rewrites |
| 401 | Not signed in or expired token/session | Check SSO flow and cookie scope |
| 403 | User lacks permission or wrong tenant | Check identity, roles, and tenant policy |
| 502/503 | Ingress or Query service unavailable | Check upstream health and service routing |
| UI opens but trace empty | Trace not saved, sampled out, expired, or wrong backend | Search trace ID directly and check ingest/storage |
| Link works in UI but fails from email | Email client altered URL or link scanner redirected | Inspect actual URL after delivery |
| Link opens wrong environment | Template fell back to default base URL | Check environment-to-host mapping |
| Log has ID but trace lacks matching span | Wrong Span ID, log-context mismatch, or span dropped | Cross-check trace ID/span ID and pipeline |
| JavaScript fetch blocked by CORS | Misconfigured origin or CORS policy | Applies to `fetch` only; check preflight and allowed origins |

During investigation, capture timestamp, public URL, Jaeger version, policy-masked trace ID, status code, and request correlation ID. Never paste cookies, tokens, or full trace payloads into tickets.

## 16. Deep Link Verification Workflow

Follow these steps in order to isolate faults:

1. **Check the source:** do logs/metrics/alerts contain a valid trace ID?
2. **Check the template:** do placeholders read the right field and environment?
3. **Check the URL:** do host, scheme, base path, and route match URLs produced by Jaeger UI?
4. **Check networking:** can users reach the host, resolve DNS, and validate TLS?
5. **Check login:** does SSO return to the original URL?
6. **Check permissions:** does the user have access to the tenant/service?
7. **Check existence:** was the trace ingested, retained by sampling, and within retention?
8. **Check Query:** is the Query service reading the right storage backend?
9. **Check data:** do the trace ID and span ID in the UI match the source?
10. **Check integration path:** was the link altered by dashboards, email, chat, or incident portals?

Record findings at each step to separate link-generation bugs, network faults, identity issues, and data issues. Do not rewrite URL templates when the root cause is that the trace was never stored.

## 17. Automated Link Checks

You can add periodic checks against the Jaeger host and a dedicated synthetic trace in test environments. Health checks should verify:

- Public endpoint serves valid TLS and returns expected status.
- UI page and static assets load cleanly.
- SSO or service identity behaves as tested.
- Query service retrieves the test trace by ID.
- The test trace has not exceeded retention.
- Links generated from source systems match the canonical URL.

Avoid using real user production traces for permanent health checks when a dedicated synthetic trace can be generated. Never test by putting personal tokens in URLs. For login-protected endpoints, use a service account or securely managed test mechanism.

A health check proves only one path and one identity work; it does not prove all users and tenants have proper permissions. Supplement with role- and tenant-based authorization tests during releases.

## 18. Integration Checklist

Before releasing links from other systems to Jaeger:

- Source systems store trace IDs and span IDs in valid formats.
- Field mappings do not truncate, retype, or strip leading zeros.
- Template URLs are copied from Jaeger UI of the exact release.
- Host, scheme, and base path match the target environment.
- Reverse proxies preserve routes and redirects properly.
- SSO returns to the trace URL after authentication.
- Authorization is tested with both authorized and unauthorized users.
- Tenant boundaries do not rely on user-editable query parameters.
- Sampling, ingestion, and retention cover the desired investigation window.
- Links from logs, metric exemplars, alerts, and incident portals are verified.
- URL encoding is safe and contains no credentials or sensitive data.
- CORS is configured only when cross-origin `fetch` is used, not for plain navigation.
- Health checks exist with a synthetic trace and alerts fire on Query/storage failures.
- Runbooks exist distinguishing 401, 403, 404, 502, and missing traces.

## 19. Conclusion

Links from external systems to Jaeger have value only when the trace ID is accurate, the URL and environment match, users are authenticated and authorized, and the trace remains in storage. Opening the Jaeger UI confirms navigation only; you must verify the Query service returns the exact trace and spans matching the source data.

With Jaeger v2, capture sample deep links from your running UI, verify base path and reverse proxy behavior, keep trace IDs intact, enforce SSO and tenant boundaries at the security layer, and test from the end user's perspective. Combine checks across ingestion, sampling, retention, and Query backends to separate link errors from data errors. A step-by-step verification process makes links in logs, metrics, alerts, and incident portals reliable entry points into traces.
