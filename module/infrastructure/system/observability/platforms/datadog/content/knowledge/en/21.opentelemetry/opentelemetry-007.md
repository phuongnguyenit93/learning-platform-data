# Distinguishing Endpoint, Protocol, and Authentication per Delivery Path

A telemetry configuration can have the right hostname but the wrong protocol, the right protocol but the wrong path, or send final-hop credentials to an internal receiver that does not use that credential type. In those cases, rotating the API key repeatedly will not fix the underlying failure.

This lesson walks through reading each delivery path into Datadog using four facts: who sends to whom, which endpoint, which protocol, and where authentication happens. Examples focus on OpenTelemetry traces, metrics, and logs; service names, internal URLs, and placeholders are illustrative.

## 1. Describe each hop with a connection contract

Do not write a generic "Datadog endpoint" for every address. For each hop, record:

```text
Sender:
Receiver:
Signal:
Protocol/encoding:
Scheme, host, port, path:
Required credentials/identity:
Source of effective configuration:
Evidence of successful send/receive:
```

Example:

```text
Sender: OTel SDK in orders-api
Receiver: OTLP HTTP receiver of same-host Agent
Signal: traces
Protocol: http/protobuf
Base endpoint: http://127.0.0.1:4318
Hop credentials: per designed local receiver
Datadog credentials: managed by Agent on the next hop
```

This contract separates an app failing to reach a receiver from a receiver failing to reach the backend. With a Collector gateway, there may be three or more hops; each hop must be read individually.

## 2. Map of common delivery paths

| Delivery path | Direct receiver | Typical protocol | Where Datadog backend auth lives |
| --- | --- | --- | --- |
| Datadog SDK via traditional Agent model | Datadog trace Agent | Corresponding SDK/Agent protocol, typically HTTP or supported socket | Agent |
| Upstream OTel SDK to Agent OTLP endpoint | Agent OTLP receiver | Supported OTLP/gRPC or OTLP/HTTP | Agent |
| OTel SDK to internal Collector | Collector OTLP receiver | OTLP per enabled receiver | Collector/exporter or designed final tier |
| Collector using Datadog Exporter | Datadog intake handled by component | Protocol implemented by Datadog Exporter | Datadog Exporter config |
| SDK/Collector using OTLP HTTP to Datadog | Site/signal Datadog OTLP intake | OTLP HTTP per supported endpoint | Sender on the direct-to-intake hop |

This table does not imply every variant shares identical feature support or deployment requirements. An SDK may support the OTel API without exporting OTLP under its running configuration. A receiver may listen for traces/metrics without logs enabled.

First identify the actual receiver, then choose environment variable names. Do not substitute a familiar Datadog tracer variable for upstream OTel exporter configuration.

## 3. Datadog SDK to trace Agent is not OTLP by default

In the traditional Datadog Java tracer model, an endpoint like:

```text
DD_TRACE_AGENT_URL=http://127.0.0.1:8126
```

specifies where the tracer sends to the trace Agent per the SDK's native capability. It does not declare port 8126 to be an OTLP HTTP receiver.

Meanwhile, an upstream OTel exporter may require:

```text
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://127.0.0.1:4318
```

These two configurations are not interchangeable merely because both contain HTTP URLs. Payloads and receiver endpoints differ.

The Datadog Agent has a separate OTLP endpoint that must be enabled per protocol and signal. The Agent OTLP path also carries topology requirements, including running the Agent on the host generating data in the supported model. Do not use an Agent on an arbitrary host as an OTLP gateway just by changing a URL. [Datadog Agent OTLP Endpoint documentation](https://docs.datadoghq.com/opentelemetry/setup/otlp_ingest_in_the_agent/).

If an SDK supports Unix domain sockets or another transport, the socket URI/path also belongs to its own protocol contract. A socket existing does not allow every client to send arbitrary payload types over it.

## 4. An endpoint consists of independently meaningful parts

Example:

```text
https://otel-gateway.internal.example:8443/v1/traces
```

| Part | Example | What to check |
| --- | --- | --- |
| Scheme | `https` | Is TLS enabled at the receiver/terminating proxy? |
| Host | `otel-gateway.internal.example` | Does DNS resolve accurately from where the sender runs? |
| Port | `8443` | Which port is the listener actually bound to? |
| Path | `/v1/traces` | Do proxy/receiver accept the right signal path? |
| Protocol/encoding | OTLP HTTP Protobuf | Do sender and receiver use the same decoding? |

Port alone does not determine protocol. An organization may terminate HTTPS on 443 and proxy to a receiver; a lab may use 4318 directly. Read the actual configuration.

Hostnames for the Datadog UI, management API, and telemetry intake must also not be assumed to share the same endpoint. The address you open in a browser for dashboards is not where exporters send spans.

For Datadog sites, obtain the right intake URL from site configuration/documentation. Do not construct a hostname by tweaking parts of a familiar URL and testing with the same credentials.

## 5. OTLP/gRPC and OTLP/HTTP route differently

| Aspect | OTLP/gRPC | OTLP/HTTP |
| --- | --- | --- |
| Invocation | gRPC service/method per OTLP | HTTP request to signal path |
| Common internal port | 4317 | 4318 |
| `/v1/traces` path | Not used as an HTTP signal path | Typically the traces path |
| Encoding | Protobuf over gRPC | Protobuf or JSON per support |
| Must match in config | gRPC exporter and receiver | HTTP exporter, path, content type/encoding |

Putting `http://` in a gRPC target does not turn the exporter into OTLP HTTP. Scheme indicates transport connection behavior per implementation; protocol remains an explicit configuration setting.

Against a receiver supporting only HTTP/protobuf, switching the exporter to HTTP/JSON can still fail even with the same port and path. Protocol support must be verified at both the SDK/exporter and the per-signal receiver.

The OTLP exporter specification separates protocol, endpoint, and TLS/headers options. When SDK defaults differ, declaring protocol explicitly keeps tests reproducible. [OTLP Exporter specification](https://opentelemetry.io/docs/specs/otel/protocol/exporter/).

## 6. Base endpoint and signal-specific endpoint

For exporters following OTLP/HTTP configuration:

```text
OTEL_EXPORTER_OTLP_ENDPOINT=http://127.0.0.1:4318
```

is a base URL for building per-signal paths. Whereas:

```text
OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://127.0.0.1:4318/v1/traces
```

is a traces-specific URL used per signal-specific rules.

Example mapping:

| Signal | Final URL when using the local base above |
| --- | --- |
| Traces | `http://127.0.0.1:4318/v1/traces` |
| Metrics | `http://127.0.0.1:4318/v1/metrics` |
| Logs | `http://127.0.0.1:4318/v1/logs` |

Do not copy `/v1/traces` into the base URL for all signals and expect the exporter to infer your intent. Nor should you set a trace-specific URL to just the root if the implementation uses it verbatim.

Signal-specific configuration can override base/general configuration. When changing endpoints, check whether old traces/metrics/logs variables remain in deployments, service wrappers, or runtime configs. One signal might keep sending to the old target while the other two switched.

SDKs initialized in code do not necessarily read every env var. Verify the configuration mechanism of the exporter in use. [OTLP Exporter Configuration documentation](https://opentelemetry.io/docs/languages/sdk-configuration/otlp-exporter/).

## 7. App to local Agent: at which hop is Datadog authentication?

In the typical local Agent model:

```text
Application
  sends telemetry to configured local receiver
       ↓
Agent
  uses Agent's API key/site to send to backend
       ↓
Datadog
```

The application does not need to inject the Datadog API key into every local request header just for the Agent to forward data. The local receiver should be restricted according to the chosen topology and protections, rather than treating "no Datadog API key in the app" as a reason to leave ports wide open.

Example config separation:

```text
Application:
  OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
  OTEL_EXPORTER_OTLP_ENDPOINT=http://127.0.0.1:4318

Agent:
  OTLP HTTP receiver enabled at 127.0.0.1:4318
  Datadog API key pulled from managed secret source
  Datadog site matching account
```

This is the example's local contract, not a guarantee that every internal receiver/proxy is unauthenticated. If the organization places a proxy/auth layer in front of the receiver, the app must satisfy that mechanism; proxy credentials remain distinct from Datadog credentials.

## 8. App to Collector: authenticate per the designed receiver

OTLP does not mandate that every Collector automatically requires a Datadog API key. A Collector can ingest from internal sources, using TLS/mTLS or an authentication extension as configured.

Distinguish:

| Mechanism | What does it prove? |
| --- | --- |
| TLS server certificate | Client verifies server identity and encrypts transit per trust config |
| mTLS | Both sides verify each other's certificates per config |
| Token/OIDC or other authenticator | Receiver authenticates sender per enabled mechanism |
| Datadog API key on final exporter | Datadog intake authenticates the backend-delivery hop |

A Collector authentication extension must exist in the distribution, be declared, enabled in service, and referenced properly by the receiver/exporter. Declaring an extension without attaching it to the hop being protected does not activate it. [Collector Authentication and TLS documentation](https://opentelemetry.io/docs/collector/configuration/#authentication).

Do not send the Datadog API key to a Collector just because it receives OTLP. If the receiver validates an organizational bearer token, a Datadog key will not satisfy that check. Conversely, a valid internal token does not automatically get the final exporter accepted by Datadog.

## 9. Collector to Datadog via Datadog Exporter

A Collector distribution containing the Datadog Exporter can configure credentials/site on that component:

```yaml
exporters:
  datadog/backend:
    api:
      site: ${env:DD_SITE}
      key: ${env:DD_API_KEY}
```

This is an illustrative component snippet, not a complete pipeline. The exporter must exist in the binary and be referenced in `service.pipelines`. Secret values come from the deployment source; never write literal keys into examples.

The Datadog Exporter handles its corresponding protocol/intake. Do not assign an OTLP `/v1/traces` URL into `api.site`; site is a regional identifier understood by the component, not an arbitrary signal endpoint.

Datadog still supports the Datadog Exporter/Connector while also offering newer guidance for pipelines using the OTLP HTTP exporter. Match config to the actual component rather than mixing schemas of two exporters. [Configure the Datadog Exporter and Connector documentation](https://docs.datadoghq.com/opentelemetry/setup/collector_exporter/datadog_exporter/).

If an app sends OTLP to the Collector while the Collector uses the Datadog Exporter outbound, the two hops use two separate contracts. The app does not need to know the internal intake URL used by the Datadog Exporter.

## 10. Sending OTLP HTTP directly to Datadog

This path can be an SDK sending directly or a Collector using an OTLP HTTP exporter to Datadog intake. Retrieve endpoints by site, signal, and source type, as managed platforms or serverless have separate guidance.

Logical configuration for traces:

```text
Protocol: http/protobuf
Trace endpoint: <SITE_APPROPRIATE_OTLP_TRACES_URL_FROM_DOCS>
Auth header: dd-api-key=<secret supplied for this hop>
```

Template env example, needing URL substitution and secret injection via deployment mechanism:

```text
OTEL_EXPORTER_OTLP_TRACES_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=<SITE_APPROPRIATE_OTLP_TRACES_URL>
OTEL_EXPORTER_OTLP_TRACES_HEADERS=dd-api-key=<DATADOG_API_KEY>
```

Placeholders cannot be run verbatim. Never copy real secrets into source, URLs, or diagnostic logs.

Datadog OTLP traces intake requires an HTTP exporter and appropriate headers; trace metrics also have separate configuration prerequisites and must not be inferred from successful authentication alone. [OTLP Traces Intake documentation](https://docs.datadoghq.com/opentelemetry/setup/otlp_ingest/traces/).

The direct path does not automatically replace metadata enrichment, processing/routing, and features provided by an Agent/Collector. Review the rationale for choosing that path alongside compatibility before migrating a running workload.

## 11. Each signal may have requirements beyond authentication

| Signal | Common OTLP intake HTTP path | Other checks required |
| --- | --- | --- |
| Traces | `/v1/traces` | Span mapping, sampling, and trace metrics source |
| Metrics | `/v1/metrics` | Temporality, metric type, and unit |
| Logs | `/v1/logs` | Record body, parsing, indexing/retention |

A valid API key only satisfies part of the requirements. Payloads can still be rejected for unsupported signals, schemas, sizes, or semantics.

For instance, Datadog's direct OTLP metrics intake currently requires delta metrics; sending cumulative does not become valid just because authentication passed. This is a requirement of that specific intake path, not something to apply blindly to every internal OTLP receiver or every Agent/Collector pipeline. [OTLP Metrics Intake documentation](https://docs.datadoghq.com/opentelemetry/setup/otlp_ingest/metrics/).

Logs also have dedicated body handling and mapping. Seeing traces succeed is not enough to apply the exact same config for logs without verifying record source, exporter, and storage path. [OTLP Logs Intake documentation](https://docs.datadoghq.com/opentelemetry/setup/otlp_ingest/logs/).

## 12. When splitting signals to multiple destinations, separate headers deliberately

Example architecture:

```text
Traces → internal Collector
Metrics → Datadog direct OTLP intake
Logs → local Agent
```

A shared header containing the Datadog API key can accidentally be sent to internal destinations if the SDK applies global headers to all signals. Conversely, an old trace-specific header can stop traces from picking up newly updated global credentials.

Before configuring, fill out a table:

| Signal | Endpoint | Protocol | Specific headers/auth | Where secret is kept |
| --- | --- | --- | --- | --- |
| Traces | Selected Collector | Per receiver | Token/mTLS if designed | App config source |
| Metrics | Site intake | Per intake | Matching Datadog header | Secret source for exporter |
| Logs | Local Agent | Per receiver | Per local contract | Agent holds backend key |

Read the SDK's override rules rather than assuming headers merge as desired. When changing delivery paths, remove unused config from deployment sources; do not merely tweak one variable in a test shell and consider manifests/services clean.

Never print the entire environment or request headers to prove a key is populated. Verify secret presence/source with proper management tools and sanitize auth errors when reporting.

## 13. TLS, credentials, and reachability are three distinct layers

A connection can progress through:

```text
DNS resolution succeeds
    ↓
TCP connection succeeds
    ↓
TLS handshake succeeds
    ↓
Authentication/authorization accepted
    ↓
Payload decoded and processed
    ↓
Data stored/searchable per backend pipeline
```

Passing one layer does not prove subsequent layers. A valid server certificate does not substitute for an API key; a valid API key does not fix a trust chain error; an open port does not fix protocol or signal path.

If a certificate is invalid, check hostname, trust store, CA, and TLS proxies in the actual environment. Disabling certificate verification may let a test pass temporarily, yet fails to enforce the server identity contract.

With proxies, distinguish proxy credentials from intake credentials. HTTP 407, 401, and 403 from different layers require identifying which component responded. A proxy returning an HTML error page to an exporter can trigger decode errors even when the configured hostname looks right.

Proxy/no-proxy variables and how exporters read them depend on the implementation. Test from the process/container sending data, not only from a browser or terminal with a different environment.

## 14. Addresses viewed from containers or Kubernetes

`localhost` is loopback inside the sender's network namespace. It is not automatically the node, Agent container, or another Collector.

Examples:

| Sender/receiver | Address requiring explanation |
| --- | --- |
| App and receiver in compatible shared namespace | Loopback may be valid |
| Two containers on a shared private network | Container DNS/service can resolve and connect |
| App pod to Node Agent | Same-node Agent endpoint per supported model |
| App to Collector gateway | Service/DNS plus TLS/auth designed for gateway |
| Collector to Datadog | Site-appropriate intake and Collector egress |

Do not put a backend hostname into `DD_AGENT_HOST` and consider an upstream OTel exporter configured. Do not place the API key on the app container if the component actually sending to the backend is a Collector lacking that secret.

Map the network path hop by hop before modifying firewalls or credentials. If the receiver only binds loopback inside container A, container B will not reach it via DNS A simply by knowing the right port.

## 15. Diagnostics by error and layer

| Symptom | Cause group to inspect |
| --- | --- |
| DNS lookup failure | Hostname, DNS scope, network namespace |
| Connection refused | No listener, wrong bind/port, or process down |
| Timeout | Network route/policy, proxy, overload, or unreachable target |
| TLS handshake/certificate error | Scheme, hostname, CA/trust, and TLS proxy |
| HTTP 404 | Path, reverse proxy route, wrong endpoint/receiver |
| HTTP 415 or decode error | Content type/encoding/protocol mismatch |
| gRPC UNIMPLEMENTED | Wrong service/receiver or gRPC hitting target lacking needed method |
| HTTP 401/403 or gRPC auth error | Credentials/permissions/site or upstream proxy/auth layer |
| HTTP 413 | Oversized payload, check intake batch/limits |
| HTTP 429 | Rate/ingestion limits and retry policy |
| Success yet data missing | Partial success, mapping, filtering, sampling, retention, or query scope |

Do not rotate keys to cure 404 or 415. Do not infinitely retry configuration/authentication errors hoping they resolve themselves. Isolate the exact layer and gather sanitized details: endpoint without secrets, protocol, status, sender/receiver versions, and timestamp.

OTLP responses can also report partial success. A transport-level success response does not guarantee all records were accepted and became searchable immediately. Inspect rejected record counts or messages if the exporter surfaces them.

## 16. A reproducible verification plan

Use a lab environment or chosen scope, emitting synthetic telemetry with distinct identity and clear timestamps:

1. Lock down one signal and one delivery path.
2. Document the endpoint/protocol/auth contract for each hop.
3. Verify effective receiver and exporter configs.
4. Emit a valid request/measurement/log event via the supported SDK.
5. Compare sender-side and receiver-side diagnostics in the same window.
6. Search final data by service/env/version, inspecting content and metadata.
7. Expand one signal at a time, checking overrides and avoiding duplicate delivery paths.

Controlled failure cases can be used for learning:

| Lab case | Expected takeaway |
| --- | --- |
| HTTP exporter pointing to gRPC port | Recognize protocol mismatch |
| Trace-specific URL missing signal path | Distinguish base vs. exact endpoint |
| Collector receiver requires token but client lacks it | Internal hop auth differs from backend |
| Final exporter lacks Datadog secret | Backend auth fails even when receiver ingested |

Do not use `curl GET /` as proof an exporter sends valid OTLP. A listener check without a valid payload only tests part of the path. Likewise, never emit logs containing keys to test correlation.

## 17. Per-hop configuration documentation template

Analytical template, not an API schema or Collector config:

```yaml
hop:
  sender: orders-api-otel-sdk
  receiver: local-agent-otlp-http
  signal: traces
  protocol: http/protobuf
  endpoint_kind: base-url
  endpoint: http://127.0.0.1:4318
  backend_credentials_owner: datadog-agent
  sender_secret_reference: none-for-this-lab-hop
  evidence:
    receiver_config: verified
    sdk_export: pending-verification
    backend_search: pending-verification
```

If a Collector is present, create another record for the Collector → backend hop. If mTLS or tokens are used, record secret/certificate references and owners without recording secret material.

This template helps review endpoint changes without accidentally bundling protocol or credential changes. It also clarifies what is already proven versus merely intended configuration.

## 18. Common misconceptions and hands-on exercise

| Misconception | Accurate understanding |
| --- | --- |
| Every HTTP URL accepts the same telemetry | Payload/protocol/path must match the receiver |
| 8126 is default OTLP | Agent OTLP has its own configured receiver |
| Having OTel API means using OTLP | API and transport are two separate choices |
| API key must be placed on every app | It belongs on the backend-sending component per chosen path |
| Collector token replaces Datadog key | Two mechanisms for two different hops |
| HTTPS means ingest authentication is handled | TLS and intake credentials carry different responsibilities |
| Site is a signal URL | Component `site` and specific endpoints have different semantics |
| Changing base endpoint changes every signal | Signal-specific overrides may still be active |
| Success at receiver means backend indexed everything | Forwarding, mapping, partial success, and retention still apply |
| Switching gRPC to HTTP only needs a port change | Protocol/encoding/path must change accordingly |

Hands-on exercise: pick a test service and write contracts for two paths, such as app → Agent → Datadog and app → Collector → Datadog. Deploy only the path suited to the environment, using synthetic data to verify one signal first. Then explain where credentials live, how a base URL differs from a signal URL, and how to classify a network error, a protocol error, and an authentication error.

The exercise is complete when you can point to each hop's receiver, which config sets endpoint/protocol, who owns credentials, and what evidence confirms data traversed the entire delivery path.