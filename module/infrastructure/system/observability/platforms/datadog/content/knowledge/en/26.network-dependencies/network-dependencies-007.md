# Network Map and Tracing Uninstrumented Dependencies

An application that already has APM may still call legacy services, partner endpoints, or uninstrumented databases. When requests slow down at that boundary, Network Map helps reveal where the caller is connecting and which network signals accompany that relationship. The map's value lies in extending the chain of evidence, not turning every edge into a full distributed trace.

This lesson guides using Datadog Cloud Network Monitoring (CNM) to identify dependencies, handle unresolved nodes, and pick the next observation step. The lab generates HTTP traffic to a server with no SDK installed in code, then verifies what is visible from the client versus what remains hidden inside the server.

## 1. "Uninstrumented" can refer to different gaps

Before hunting for dependencies, identify which layer you are missing:

| State | Still potentially visible | Not automatically present |
|---|---|---|
| Server lacks APM SDK yet host has CNM | Connections and network info per coverage | Granular spans inside handlers |
| Server lacks Agent, client has CNM | Client-side traffic to endpoint | Server internals and its downstream hops |
| Endpoint is a managed service | Client context, cloud integrations, or supported resolution | Ability to install an Agent on provider infrastructure |
| Both sides traced yet missing propagation | Separate traces on each side | Cross-hop parent-child relationship |
| IP has traffic yet lacks tags | Raw connection data | Reliable service name and owner |
| Metadata declared yet no traffic | Documented architectural intent | Proof the dependency operated in the window |

Do not lump every case under "no monitoring." A server without an SDK may still be observable through other signals; a service with a clean name on the map may still lack application processing visibility.

CNM aggregates connection data at the IP, port, and process levels into relationships between entities like services or containers. It is a different data source from SDK-generated application tracing. [Cloud Network Monitoring](https://docs.datadoghq.com/network_monitoring/cloud_network_monitoring/).

Frame questions around what can be proven: "Which endpoints did client `orders-api` talk to during the incident?" is a suitable network question. "Which line of code slowed down the legacy handler?" needs a deeper observation layer.

## 2. Reading the map as a conditional view

A Network Map must be understood alongside four choices:

```text
Data sources and coverage
+ time window
+ filters
+ node grouping and edge metric selection
```

Nodes can represent services, hosts, pods, or tag-value groups. Edges aggregate relationships and metrics within the chosen scope. Changing grouping does not change the system's physical topology; it changes the granularity of your question.

Datadog Network Map lets you choose tags as nodes, metrics as edges, and filter traffic including unresolved traffic. Large maps can also be clustered for readability. [Network Map](https://docs.datadoghq.com/network_monitoring/cloud_network_monitoring/network_map/).

For example, a service-grouped map shows one node `orders-api` calling `legacy`. Switching to host may reveal three client hosts calling two server endpoints. Both views can be accurate, yet the service view alone does not show which backend is failing.

Do not interpret edge thickness or color before checking the selected metric. High throughput, high RTT, and heavy retransmits are distinct quantities. An edge prominent by bytes is not automatically the dependency causing most request latency.

The map depicts client–server relationships from connection data. Responses on the same connection do not require a separate reverse dependency edge. Identify who opens connections and avoid confusing byte transfer direction with connection role.

### A missing edge on the map does not prove no path exists

Causes to rule out include:

- No traffic occurred in the window, e.g., a nightly batch job.
- Workload or platform sits outside collector coverage.
- Filters, traffic display settings, or groups hide the endpoint.
- Metadata is absent at the current grouping level.
- A proxy or NAT alters endpoints seen at the observation point.
- Collection/shipping is failing or has not reached the backend yet.

Document observation scope before using a map to decommission a dependency or alter network policies.

## 3. Building a coverage matrix for the expected path

Suppose the logical flow is:

```mermaid
flowchart LR
    A[orders-api] --> P[Internal proxy]
    P --> B[Legacy billing]
    B --> D[(Managed database)]
```

If Agent/CNM only runs on host A, direct evidence may stop at `A → P`. A business URL referencing billing does not mean the client opens TCP directly to B. The map cannot see through proxies to discover `B → database`.

A simple matrix:

| Component | CNM/Agent | APM or application signals | What to cross-check |
|---|---|---|---|
| orders-api | Yes | Has SDK and client spans | Actual endpoint and affected requests |
| Proxy | Deployment-dependent | Access logs or metrics | Upstream target for exact request/window |
| Legacy billing | No SDK; check coverage | Local logs if present | Owner, listener, outbound dependencies |
| Managed database | No Agent on server | DBM/cloud integration if enabled | Instance, engine, and related workloads |

Each arrow requires its own evidence source. A proxy config pointing to B is config evidence; traffic `P → B` is activity evidence; linked requests/traces are stronger evidence for a single execution.

Keep these evidence types separate. Temporal proximity of edges `A → B` and `B → C` is insufficient to prove the same request traversed both.

## 4. Start from a known service, then widen scope gradually

In Network Map, select the environment and window under investigation. Start by service, focusing on the known client node and its related connections; use Inspect or equivalent UI actions to narrow the readable region.

Illustrative CNM query when tags exist:

```text
client_env:prod client_service:orders-api
```

When server names are still unknown, do not add `server_service:<guessed name>` upfront. You could accidentally exclude the target endpoint. Filter specific targets only after gathering evidence.

Investigation progression across views:

| View level | Goal |
|---|---|
| Service → service | List overall application relationships |
| Host/pod → host/IP | Identify specific sources and destinations |
| Service → domain | Match external or managed endpoints when data exists |
| Flow details in Analytics | Protocol, port, timing, and metrics of the relationship |
| Related logs/processes/traces | Confirm which app generates traffic and what impact occurs |

Client/server tags let you filter both ends and infrastructure levels like host, pod, environment, or region. Use real facets and values to avoid querying untagged fields. [CNM tags reference](https://docs.datadoghq.com/network_monitoring/cloud_network_monitoring/tags_reference/).

If the map clusters many nodes, expand relevant clusters or narrow scope to read. Changing grouping is an analytical operation; there is no need to rewrite service tags en masse just to simplify a map.

## 5. Tracing from an unnamed endpoint to a verifiable identity

`N/A` or unresolved usually indicates missing metadata at the active grouping level. It does not by itself describe a dead server or suspicious traffic. [Network Analytics: unresolved traffic](https://docs.datadoghq.com/network_monitoring/cloud_network_monitoring/network_analytics/#unresolved-traffic).

Record at minimum:

```text
Client service / host / process:
Observed server IP and port:
Protocol:
Time range with traffic:
Related domain or cloud resource if known:
Observation point and active filters:
```

Next, check authorized operational sources: application endpoint configs, service discovery, cloud/cluster inventories, proxy targets, and workload owners. Do not rely on a port alone as sole evidence: `5432` commonly suggests PostgreSQL, yet the actual process or resource must be verified.

IPs can be reassigned after rollouts. Reconcile inventories from the time traffic occurred, not only current state. Hostnames can point to multiple addresses; one IP can serve multiple names or tenants.

Classify identification progress:

| Identification level | Example properly scoped conclusion |
|---|---|
| Unidentified | Client called IP X, TCP port Y in window T |
| Hypothesized | Current config suggests X is the billing proxy |
| Resource-matched | Inventory and target logs both confirm instance B |
| Owner-confirmed | Team owning B confirms its role and observation points |
| App-observable | Health metrics/logs/traces fit the operational question |

Relabeling an endpoint by guesswork does not raise evidence quality. Update identity/ownership only with backing evidence and preserve uncertainties in the investigation record.

## 6. Domains, managed services, and proxies require separate cross-checks

CNM supports identifying many managed cloud endpoints and enriching metadata from cloud resources when configured appropriately. For endpoints where no Agent can be installed, domain or managed service identity can help narrow down. These features have support boundaries and do not turn every IP into a precisely identified service. [CNM cloud service autodetection](https://docs.datadoghq.com/network_monitoring/cloud_network_monitoring/network_analytics/#cloud-service-autodetection).

For example, a client opens TLS to a partner API IP. You may learn the configured domain, actual IP, and client-side connection quality. You still lack evidence of databases or internal services behind the partner's API.

DNS provides partial name–address context. During investigation, record resolver, DNS query, and timestamps if available. Cached DNS or multiple addresses per name can complicate reconciliation. [DNS Monitoring](https://docs.datadoghq.com/network_monitoring/dns/).

Do not treat reverse lookup or certificate names as sole ownership proof. Shared hosting, CDNs, and load balancers can serve many workloads. Confirm via application config, inventory, and target resources.

### Proxies and NAT alter observed endpoints

A reverse proxy terminating client connections and calling backends creates at least two distinct transport hops. Client CNM may only see the proxy. To trace onward to the backend, use appropriate coverage/proxy logs/configurations rather than drawing an unverified edge.

NAT can translate addresses/ports between observation points. When client and server logs disagree on source IP, check topology before concluding they are different requests. The `X-Forwarded-For` header is application-layer context; it does not change the socket address observed by the kernel.

Maintain two diagrams if needed: the logical business flow and the observed connection segments. Mark where edges still rely on configs or hypotheses so recipients do not mistake them for verified end-to-end tracing.

## 7. Preparing a lab to find a server dependency without an SDK

The lab uses two separate machines/workloads:

```mermaid
flowchart LR
    C[Lab client with CNM] -->|HTTP TCP 18090| L[Legacy lab server without SDK]
    C --> D[Datadog receives CNM data]
```

Initially, only the client needs active CNM. The server is a lab resource you control so you can inspect local logs and real identity after discovery. Do not assume an SDK-less server always appears as an `N/A` node: cloud metadata or other mechanisms may still identify it.

Preparation:

1. Client can run `curl` and has platform-appropriate Agent/CNM.
2. Server has Node.js to run a synthetic HTTP endpoint.
3. Choose a private interface and allow only the lab source to TCP 18090.
4. Record environment, host/IP, region, or namespace if applicable.
5. Verify no auto-instrumentation alters the test target, or document it if present.

CNM requires OS/container-appropriate components and collection privileges; an Agent collecting basic metrics does not prove CNM is enabled. Follow the environment's setup guide and verify fresh data. [CNM setup](https://docs.datadoghq.com/network_monitoring/cloud_network_monitoring/setup/).

Assign stable tags to the client, such as `env:lab`, `service:map-client`. On the server, retain out-of-band identification initially for cross-checking. Never lump every unknown IP into a single `legacy-service` merely to clear unresolved nodes from the map.

## 8. Creating the server and synthetic traffic

The server below uses the built-in `http` module without importing any Datadog SDK in code:

```javascript
// legacy-map-lab.js
const http = require('node:http');

const bindAddress = process.env.LAB_BIND_IP || '127.0.0.1';

const server = http.createServer((req, res) => {
  const path = new URL(req.url, 'http://lab.invalid').pathname;
  const body = JSON.stringify({ ok: true, component: 'legacy-map-lab' });

  console.log(JSON.stringify({
    stage: 'legacy_request_received',
    path,
    lab_run: req.headers['x-lab-run'] || 'none',
    peer_address: req.socket.remoteAddress,
    peer_port: req.socket.remotePort,
    local_address: req.socket.localAddress,
    local_port: req.socket.localPort,
  }));

  res.writeHead(200, {
    'Content-Type': 'application/json',
    'Content-Length': Buffer.byteLength(body),
  });
  res.end(body);
});

server.listen(18090, bindAddress, () => {
  console.log(JSON.stringify({
    stage: 'legacy_listener_ready',
    address: bindAddress,
    port: 18090,
  }));
});
```

Set `LAB_BIND_IP` to the server's private IP/interface so a remote client can reach it. Loopback defaults suit only corresponding local sources. Keep the endpoint inside the lab network and use only synthetic marker headers. Node.js provides the socket endpoints and request/response APIs for this verification. [Node.js HTTP API](https://nodejs.org/api/http.html).

PowerShell client example using a synthetic run ID and 20 bounded requests:

```powershell
$labUrl = 'http://<LEGACY_PRIVATE_IP>:18090/probe'
$labRunId = [guid]::NewGuid().ToString()

foreach ($probeIndex in 1..20) {
    curl.exe --http1.1 --connect-timeout 2 --max-time 5 `
        --silent --show-error --output NUL `
        --header "X-Lab-Run: $labRunId" `
        --write-out "probe=$probeIndex remote=%{remote_ip}:%{remote_port} code=%{http_code} total=%{time_total}\n" `
        $labUrl
    $labExitCode = $LASTEXITCODE
    if ($labExitCode -ne 0) { break }
    Start-Sleep -Milliseconds 200
}
```

Replace the placeholder with a pre-selected lab target; never widen into IP/port scanning. If an environment proxy is active, `remote_ip` may be the proxy. Record that in results and pick a connection path matching lab goals rather than assuming the URL equals the target socket.

Write-out fields record actual endpoints and call timings. These are client-side facts that must be cross-checked against server logs or other sources to verify the far side. [curl write-out](https://curl.se/docs/manpage.html#-w).

The server code has no SDK, so it creates no server spans itself. A run marker appearing in client/server logs also does not automatically become distributed trace context. It is a synthetic request-correlation marker across log sources.

## 9. From map to lab endpoint, then confirming identity

After testing, select the active traffic window in Network Map. Filter the lab client and start by grouping by service. Enable unresolved traffic if hidden by settings; then switch to host/IP as needed to locate the exact target.

Do not add a server service filter at the start. The goal of the test is navigating from a known client to the endpoint even when server metadata is absent.

Document step by step:

| Step | Minimum evidence |
|---|---|
| Locate client | Host/process or tags matching lab source |
| Locate outbound edge | Endpoint IP/port/protocol and matching timestamp |
| Cross-check curl | Remote endpoint matches or proxy/NAT explains difference |
| Cross-check server | Listener and logs show synthetic run marker and path |
| Confirm owner | This is the prepared lab server, not just a similarly named IP |
| Record limits | No server SDK spans or internal details yet |

If the node already carries a name from metadata, verify that name against inventory. If unnamed, endpoints and logs still identify the resource. Both outcomes serve the lesson; there is no need to intentionally strip tags to force an anonymous node.

Next, open the relationship in Network Analytics to view flow details. Select the exact protocol/port and host/IP pair rather than looking only at an aggregated service edge. A single edge may contain traffic beyond the 20 test requests.

If a short test shows no flows yet, check collector, time window, and filters first. Missing telemetry does not prove the server missed requests, since you already have positive controls from `curl` and server logs.

## 10. Using metrics to form hypotheses within proper limits

Once the dependency is located, inspect traffic alongside TCP signals in that scope. For example:

| Observation | Verification direction | What remains unproven |
|---|---|---|
| High throughput | Payloads/batching/frequency or retries | Many successful business requests |
| TCP RTT above baseline | Host/zone/path pair and endpoint conditions | Which internal handler step is slow |
| Rising retransmits | Traffic scale and transport conditions | Which device definitely drops packets |
| Many new connections | Pooling/keep-alive/client lifecycle | One connection equals one request |
| Traffic exists yet client times out | Server logs, proxy, and deadline budgets | Server never executed the work |

An active TCP connection does not prove HTTP always returns 200. Lab server logs and `curl` can confirm test outcomes, yet CNM connection metadata alone does not replace application outcomes.

If an unknown high-load outbound dependency surfaces, prioritize investigating it and tying it to real workloads. Avoid blaming an edge solely because it is the largest on the map. Slow requests may hinge on a small synchronous call, while a thick edge may be an off-critical-path backup.

## 11. When evidence stops at a boundary

Suppose `A` calling `legacy B` is confirmed, yet `B` is suspected of calling `C`. Without coverage on `B` or appropriate logs/configs, flow `A → B` cannot be used to infer `B → C`.

Pick supplementary sources by question:

| Next question | Signal to look for |
|---|---|
| Which endpoints does B connect to? | CNM on supported B environment or appropriate network telemetry |
| Which backends does a proxy forward to? | Proxy target configs, access logs, and connection data |
| How long does B take to process requests? | Service health metrics, timed logs, or tracing |
| Which step in B's handler is slow? | SDK tracing, profiling, or appropriate instrumentation |
| What workload is database C handling? | DBM/database metrics, cloud integrations, and query evidence |
| Who owns B/C? | Inventory, ownership metadata, and owning team confirmation |

When adding an Agent on `B` within authorized scope, verify a new outbound flow from `B` with a known workload. Adding coverage does not automatically stitch earlier edges into one end-to-end request.

### Universal Service Monitoring adds application-layer health data

Datadog USM can provide service health metrics for workloads without an in-code SDK via a properly configured Agent. It has requirements for platform, deployment, protocols, and encryption; verify current support before choosing. [Universal Service Monitoring](https://docs.datadoghq.com/universal_service_monitoring/).

USM and CNM are capabilities to verify separately. Enabling CNM does not prove USM captures HTTP outcomes. Service health data via USM also does not equate to custom spans showing business logic steps like deep instrumentation provides.

When naming services for USM, variables such as `DD_SERVICE` and `DD_ENV` must be supplied in a discoverable way, typically before process launch. Do not assume values set only inside runtime code are read externally by the Agent like an SDK. [USM setup and service naming](https://docs.datadoghq.com/universal_service_monitoring/setup/#how-usm-detects-service-names).

### APM can infer dependencies from an instrumented caller

If the client has an APM SDK, outbound spans help Datadog infer databases, queues, or external APIs even when targets lack instrumentation. Those identities and metrics derive from collected outbound calls, not server spans at the destination. [Inferred services](https://docs.datadoghq.com/tracing/services/inferred_services/).

This is a strong cross-check against Network Map: what endpoint/operation does the client span report, which connections does CNM see, and what resource does inventory confirm? If they mismatch, check proxies, aliases, peer attributes, and timing before renaming services to force both pictures to match.

## 12. Prioritizing new observability by impact

You do not need to instrument every newly discovered node at once. Prioritize dependencies critical to user experience or driving the highest investigation uncertainty.

Prioritize using these questions:

- Is it on the synchronous critical path of key requests?
- If the dependency fails, does impact fan out widely?
- Are owner and exact endpoint currently known?
- Do existing logs/metrics already distinguish network faults from processing faults?
- Is there a supported Agent/USM/SDK or integration option?
- What are deployment cost, telemetry volume, and resource overhead?

Example selections:

| Gap | Appropriate first step | What to verify post-change |
|---|---|---|
| Legacy host lacking resource/network data | Agent and CNM in supported environment | Right process/endpoint, fresh data, and overhead |
| HTTP service lacking health metrics | USM if combination is supported | Right service identity and HTTP outcomes |
| Need per-step business timing | Targeted APM SDK/instrumentation | Meaningful spans and cross-hop propagation |
| Managed database | Appropriate DBM/cloud integration | Exact instance and workload, not mistaking replicas |
| Partner API without instrumentation access | Client spans, logs, metrics, and provider reconciliation | Client scope and required correlation IDs |

A node with a clear owner yet sparse processing data differs from an unowned node. Adding ownership may be the first action to unlock remediation, though metadata alone produces no metrics or traces.

Keep tags within a stable value set like service, environment, team, region. Never use request IDs, full URLs with sensitive query strings, or ephemeral local ports as service identities. Group finely only during investigation to prevent overly fragmented maps.

For cost, use network volume and location as screening signals for cross-zone/egress traffic. Estimating currency costs requires measurement definitions, billing boundaries, and billing data; a thick CNM edge is not an exact invoice.

## 13. An investigation scenario combining multiple evidence types

Suppose `checkout-api` slows down after a rollout. APM shows client calls to `billing.internal`, yet no server traces exist. Network Map shows an edge to a node lacking a service tag.

Investigate in sequence:

1. Preserve timestamps, version, client host, and actual request endpoints.
2. Inspect the unknown node by IP/port; confirm traffic aligns with client scope.
3. Reconcile `billing.internal` against inventory at rollout time.
4. Discover that the IP belongs to an internal proxy, not the billing process.
5. Use proxy targets/logs to confirm legacy backend B.
6. Check coverage on B; if absent, document this as a gap.
7. Cross-check request outcomes and timings before blaming network or B.

Result table could read:

| Relationship | Evidence status | Limitation |
|---|---|---|
| Checkout → proxy | Matching flows and client calls | No server trace |
| Proxy → legacy B | Upstream target config and logs | Limited to reconciled requests/logs |
| Legacy B → database C | Stated in architecture design | No activity proof within window |

Do not promote the last row to "confirmed" merely because the database sits beside B on an architecture diagram. If B actually calls C via an asynchronous job, inspect that job and its timing rather than assuming a link from checkout's synchronous traces.

Suppose CNM RTT for `checkout–proxy` is steady while proxy logs show rising upstream response time. That directs investigation to the next hop. It does not yet determine whether B is slow due to a database or queue; add evidence on B or B's dependencies.

## 14. Map interpretations that easily mislead

| Interpretation | Why insufficient | Better verification |
|---|---|---|
| No edge means no dependency | Filters, window, or coverage may miss it | Positive control and time-matched inventory |
| N/A means dead server | Might simply lack tags | Inspect IP/port and raw traffic |
| Port 443 means specific API X | Many services share the port | Hostname, process, target, and resources |
| Thickest edge caused slow requests | Edge metric may be throughput | Scope requests, traces, and target-appropriate metrics |
| Adding tags means instrumented | Metadata creates no execution telemetry | Check actual metric/span sources |
| Two edges in same hour are one transaction | Aggregated traffic lacks per-request causality | Context, markers, or appropriate correlation data |
| Server lacks SDK so nothing is visible | CNM, USM, logs, or inference may exist | Build a layered coverage matrix |
| Managed service name shows provider internals | Endpoint identity differs from internal observability | Define provided data boundaries |

Network Map is an exploration and investigation tool. Context added from configs, catalogs, or designs remains valuable, provided it is distinguished from relationships observed in live traffic.

## 15. Practice exercise and dependency record

Complete the lab with a record covering both confirmed results and unobserved segments:

```text
Environment and time window:
Client service / host / process:
CNM Agent version and platform:
Map query / grouping / edge metric:
Target endpoint: IP, port, protocol:
Name shown on map and metadata source if known:
Related domain/managed resource/proxy:
Client-side traffic evidence:
Server log/target/inventory evidence:
Confirmed owner:
Status of SDK / CNM / USM / logs / integrations:
Visible hops and segments lacking evidence:
Request or operational impact:
Prioritized supplementary signal:
Post-change verification probe:
```

Perform these comparisons:

1. View by service then by host/IP; explain why node/edge counts differ.
2. Show unresolved traffic and identify the lab endpoint using raw data.
3. Reconcile the run marker with server logs while clarifying why this is not trace propagation.
4. Plan how to discover the server's outbound dependencies if needed later, noting required coverage or data sources.
5. Pick one deeper need and explain whether logs, USM, APM SDK, or integrations address it.

After the lab, cleanly stop the test server, revert temporary settings, and remove unused lab sources/network rules per ownership scope. Keep summary evidence and the record template for real dependencies.

You have met the goal when you can trace from an unknown node to a verified endpoint and owner while articulating what was observed versus what remains a hypothesis. From there, adding instrumentation has a clear purpose: closing the exact gap blocking error, latency, or resource investigations.
