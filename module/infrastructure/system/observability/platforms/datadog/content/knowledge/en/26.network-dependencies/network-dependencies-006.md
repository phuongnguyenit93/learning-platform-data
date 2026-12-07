# DNS Monitoring and Distinguishing Timeouts from Resolution Errors

An application reporting "timeout" is not enough to conclude DNS is broken. A request could be waiting on name resolution, TCP connection setup, TLS completion, or application response. Conversely, DNS may immediately return an error code, leaving the application with no address to connect to even though no DNS-layer timeout occurred.

This lesson belongs to the **Network and Dependencies** chapter, using Datadog DNS Monitoring alongside logs, traces, and controlled checks to isolate the failing stage. Examples focus on applications running on hosts or Kubernetes with supported CNM. Domain names, addresses, figures, and scenarios in this lesson are illustrative; commands were not executed during authoring.

## 1. Placing DNS on the request timeline

```mermaid
flowchart LR
    A[App needs to call service name] --> B[Local resolver and cache]
    B --> C[DNS server if query needed]
    C --> D[Name and address result]
    D --> E[Connect to destination]
    E --> F[TLS if used]
    F --> G[Send request and wait for app]
```

The diagram shows stages to check, not an assertion that every request issues a fresh DNS query. Caching or connection reuse may bypass steps. Libraries may also run multiple queries or connection attempts in parallel.

When failures occur, record the last stage confirmed to succeed. "Received the right A record yet TCP failed to connect" differs from "no DNS response received within the observation window." An HTTP 504 can also stem from a gateway timing out while waiting upstream; check what the gateway was waiting on.

Each layer has its own deadline. An overall SDK limit can expire while DNS is still being processed by the resolver. Never use a timeout configured at one layer to infer timeout values for every other layer.

## 2. Distinguishing name resolution from a single DNS exchange

Applications typically invoke name resolution APIs from the runtime or OS. That path may use hosts files, caches, search suffixes, a local stub, an internal resolver, or library-specific mechanisms. One name resolution call can produce zero DNS packets or multiple exchanges.

Example query path on a cache miss:

```text
App -> local stub -> internal DNS -> upstream/authoritative
```

If internal DNS hits cache, the upstream leg never runs. If a short name is not found, search lists may issue extra queries before the resolver tries an absolute name. Therefore, DNS request count does not automatically equal HTTP request count.

Isolate the **segment** under observation: `app→stub`, `pod→CoreDNS`, or `recursive resolver→upstream`. One healthy segment does not prove the entire resolution path is healthy. An Agent in one location may also observe only one part.

Resolution results may also mismatch client needs despite a valid reply—such as receiving an address unreachable from the current network. In that case, separate record correctness from reachability.

## 3. Understand DNS outcomes before reading error labels

| Observation | Basic meaning | Do not infer immediately |
|---|---|---|
| `NOERROR` with required data | Exchange reported no error, relevant answer returned | Target application is healthy |
| `NXDOMAIN` | Queried name does not exist per the answer | DNS server is unresponsive |
| `SERVFAIL` | Server failed to complete query due to resolution issues | Query packet was completely lost |
| `REFUSED` | Server rejected operation due to policy | Name does not exist |
| NODATA | Name exists yet lacks the queried record type | There is a dedicated RCODE named NODATA |
| No timely response | Exchange got no answer within measurement boundary | Fault definitely lies on the server |

NODATA requires inspecting response contents, not merely the `NOERROR` header. An empty answer must also be distinguished from a referral or alias chain that has not yet yielded final data. [RFC 9499: DNS Terminology](https://www.rfc-editor.org/rfc/rfc9499.html).

SERVFAIL is **a response carrying an error code**. It may relate to upstream, delegation, DNSSEC validation, or other processing issues depending on evidence. Do not interpret SERVFAIL as "no response packet" just because a short description uses the words "server failure."

## 4. A timeout is an observation of time and vantage point

A timeout requires an explicit subject and boundary:

```text
Client X queries resolver Y for name/type Z.
At observation point P, no needed result arrives
before deadline D of measurement mechanism M.
```

The application may exhaust its budget before the resolver, a probe may hit its threshold before a reply, or a query/response-matching tool may miss the reply due to collection scope. These outcomes are related yet do not necessarily match in count.

A query can also reach a resolver, have the resolver retry upstream multiple times, and return `SERVFAIL`. On the `app→resolver` leg there is one error response; on the `resolver→upstream` leg there are missing replies. Do not merge both segments into one event type.

To investigate, gather start/end timestamps, query name, QTYPE, resolver, protocol, and observation point. Saying only "5-second DNS timeout" lacks the facts others need to reproduce the situation.

## 5. What does DNS Monitoring in CNM show?

Datadog DNS Monitoring within CNM gives visibility into `client→DNS server`, helping find which workload groups emit queries and track request rates, response times, and collected error types. Start with Agent/CNM prerequisites per current guidance, then verify with a sample exchange. [Datadog: DNS Monitoring](https://docs.datadoghq.com/network_monitoring/dns/).

Documentation notes that CNM's DNS timeout metric is computed internally and may not match timeouts reported by clients or servers. Always reconcile source, window, and definition before concluding metrics contradict each other. [Datadog: DNS metrics](https://docs.datadoghq.com/network_monitoring/dns/#metrics).

Do not treat the DNS UI as a full log of every application resolver API call. Cache hits, names from other sources, alternate resolution paths, or partial collection coverage can hide expected observations.

In reports, label numbers by source: "CNM-recorded timeout," "resolver query timeout," or "SDK deadline exceeded." Avoid pooling them under one generic label as independent error sets.

## 6. Verifying collection scope and protocols

Ensure the network collector operates on the right host/namespace and supported platform. If DNS runs on a non-standard port, check the corresponding setting; Datadog provides version-dependent options for non-standard DNS ports. [Datadog: CNM Setup](https://docs.datadoghq.com/network_monitoring/cloud_network_monitoring/setup/).

Conceptual example for authorized lab ports:

```yaml
network_config:
  enabled: true
  dns_monitoring_ports:
    - 53
    - 5353
```

This snippet omits Agent installation, privileges, runtime, or config application steps. Only add ports serving DNS compatible with the supported mechanism; adding `443` to the list does not turn HTTPS into decryptable DNS data.

DNS over HTTPS carries queries/responses inside HTTPS. With encrypted DNS such as DoH or DoT, do not assume network packet observation will see QNAME/RCODE. Verify capabilities of your source or supplement with resolver logs/metrics, instrumentation, or appropriate probes. [RFC 8484: DNS Queries over HTTPS](https://www.rfc-editor.org/rfc/rfc8484.html).

## 7. Narrow down by client, then by resolver

Select an absolute time window and environment. Filter the affected service/pod/host first, then see which resolver receives queries. Example client search in CNM:

```text
client_service:orders-api
```

This is a CNM UI search example, not syntax to paste verbatim into every metric monitor. Service values and fields used to group resolvers must be verified against live data/facets.

A useful drilldown sequence:

1. Which service sees elevated resolution errors or duration in the app?
2. Which resolvers are those pods/hosts querying?
3. Does that resolver fail for all clients or only one group?
4. Which query names/types are involved, and did anything change after a deploy?
5. Is the anomaly confined to one zone/node or widespread?

Keep unresolved metadata in a separate group. Do not filter solely for nicely tagged resolvers and overlook local stubs, managed resolvers, or endpoints shown by IP.

## 8. Reading requests, response time, and failures together

An increased error percentage requires accompanying query counts and types. Two errors out of two queries have a very different context than two thousand errors out of one million queries. Average response time of observed replies may also misrepresent the non-responding group.

Hypothetical example:

| Phase | Observed response time | Observed timeouts | Interpretation |
|---|---|---|---|
| Normal | 5ms | Low | Baseline for this scope |
| Incident | 4ms | Sharp increase | Answered queries stay fast; does not prove DNS is healthy |
| Recovery | 6ms | Declining | Still need to verify the application recovered |

Check tooltips/rate definitions in your source, especially denominators and aggregation intervals. Never sum percentages across groups or across two measurement sources into a system-wide rate.

Check query rate too. Client retries or rising cache misses can overload a resolver; a slowing resolver in turn triggers more client retries. Timelines and call volumes help spot this feedback loop instead of merely bumping timeouts.

## 9. NXDOMAIN can be a valid outcome

`NXDOMAIN` indicates the queried name does not exist per the reply. It can arise from misconfigured hostnames, deleted resources, typos, or suffixes appended during search. Applications or health checks may also deliberately query names expected not to exist.

When `NXDOMAIN` spikes, inspect the actual queried names rather than only reading hostnames in app config files. Resolvers may have tried multiple variants. Confirm which domains/private zones the workload may access and when records changed.

A high `NXDOMAIN` rate does not prove the resolver is broken. If every invalid-name query gets a fast, accurate reply, the resolver may be functioning properly while the fault lies in what the client asks for. Conversely, a mandatory business name receiving `NXDOMAIN` can be a critical outage even if cluster-wide error rates stay low.

Do not "fix" it with wildcards or ad-hoc records just to lower error rates. Changes must preserve naming contracts and service access rules.

## 10. NOERROR and NODATA must be read with the exact QTYPE

A hostname having an `A` record without an `AAAA` record can be a valid IPv4 setup. Querying `AAAA` and getting no data does not mean the hostname completely fails to resolve. Dual-stack clients also apply their own address selection and connection fallback policies.

Also inspect `CNAME`/alias chains and the final result needed by the client. Seeing a `CNAME` does not prove a final connectable address was returned. For `SRV` or other record types, applications may perform additional protocol steps.

In tests, record the exact name, type, and class. A successful `A` query does not answer why an app fails when querying `SRV`, or when receiving `AAAA` and hitting an IPv6 network issue.

Do not lump every empty answer into timeouts. Valid answers, error responses, and missing responses are three distinct categories of evidence; keep them separate in charts and investigation decisions.

## 11. SERVFAIL and REFUSED point in different directions

For `SERVFAIL`, check whether the resolver has sufficient info to answer or is failing at upstream/zone/validation. Pull resolver logs or extended errors if supported to narrow down. A generic code alone cannot distinguish a DNS config database fault from a network path fault.

For `REFUSED`, check whether the client sits inside the allowed recursion/query scope, hit the right resolver, and whether policies changed recently. A resolver rejecting unauthorized sources may be intended behavior.

Compare clients sharing the same permissions and path. An admin laptop over VPN might be authorized to query a private zone while a lab pod lacks that policy. "Works on my machine" does not rule out a failure for the workload group.

Do not disable DNSSEC validation or open wide recursion just to make a test pass. Investigation findings should pinpoint the failure mechanism before broad config changes.

## 12. Search suffixes and ndots in Kubernetes

Short names or names not treated as absolute may be tried with search domains. In Kubernetes, inspect `/etc/resolv.conf`, `dnsPolicy`, `dnsConfig`, namespace, and the pod's DNS service. Kubernetes guidance recommends starting from client config and then checking related DNS components. [Kubernetes: Debugging DNS Resolution](https://kubernetes.io/docs/tasks/administer-cluster/dns-debugging-resolution/).

For instance, `inventory` in the current namespace is not the same query as `inventory.team-b.svc.cluster.local.`. Cluster domains are not always `cluster.local`; use the actual value.

If a search list spawns multiple non-existent queries before the final successful query, CNM may show `NXDOMAIN` even though the app receives an address. Read the full sequence over time rather than treating an intermediate negative reply as the request's final error.

A trailing dot helps test absolute DNS names with CLI tools, yet should not be blindly injected into all URLs/app configs. Runtimes, HTTP `Host`, and TLS have rules to respect. When tuning `ndots`/search, test impact on both internal and external names in a controlled scope.

## 13. Caching makes before and after states differ

Caches can live in the runtime, OS, local resolver, and recursive resolver. Caches can answer without emitting queries on the observed leg; error or negative-answer caching can prevent record updates from taking effect immediately for every client.

TTLs and cache policies govern validity periods. RFCs specify negative caching and caching of resolution failures; not only successful answers are retained. [RFC 9520: Negative Caching of DNS Resolution Failures](https://www.rfc-editor.org/rfc/rfc9520.html).

When one client recovers while another lags, document cache layers, query timestamps, answers/TTLs, and how the runtime consumes results. Avoid blaming "DNS propagation" broadly without identifying which layer still serves stale data.

Do not flush entire production caches merely to reproduce an issue. A test query can warm caches, shift resolver load, or mask an earlier failure. In labs, log run order and known cache state; when unknown, bound conclusions accordingly.

## 14. UDP, TCP, and large responses

Traditional DNS uses both UDP and TCP. A response flagged truncated can prompt the client to retry over TCP per supported fallback; succeeding on small queries does not validate the path for large responses.

When suspecting size/protocol issues, compare the same query over UDP and TCP in an authorized environment and inspect flags/status. TCP succeeding while UDP fails is a clue to check UDP paths, payload sizes, fragmentation/MTU, or policies; it does not immediately name the faulty device.

Conversely, UDP responding while TCP fails to connect can break queries needing fallback. Do not check "port 53 open" with a single protocol and declare DNS fully functional.

Missing responses at a capture point can also stem from vantage point or capture filters. If packet capture is needed, define scope, timeframe, and allowed data; avoid broad payload capture as a default first step in every DNS incident.

## 15. Running tests from the right vantage point

Test from the same host/pod/network namespace or a confirmed representative location. Keep resolver, policies, search list, and network path faithful to reproduction. A fresh diagnostic pod may differ in runtime, image, or permissions from the real app; record any differences.

On Linux, `getent ahosts` tests system-policy name resolution, though it may not mirror a runtime's custom resolver. `dig` tests direct DNS exchanges without covering NSS, hosts files, or app-level caches.

Example read commands in an authorized lab environment:

```bash
getent ahosts api.lab.example

dig @192.0.2.53 api.lab.example. A +time=2 +tries=1
dig @192.0.2.53 api.lab.example. AAAA +time=2 +tries=1
dig @192.0.2.53 api.lab.example. A +tcp +time=2 +tries=1
```

`192.0.2.53` is illustrative and must be replaced with an authorized lab resolver. These commands send live traffic if executed. `+time` and `+tries` bound `dig`'s test probe; they do not reflect application defaults. [BIND: dig manual](https://bind9.readthedocs.io/en/v9.20.22/manpages.html#dig-dns-lookup-utility).

Keep queries minimal and planned; never run tight loops or random names against real resolvers to force timeouts/`NXDOMAIN`.

## 16. Reading test output beyond the IP address line

Record at least status/RCODE, answer, record type, queried server, protocol, timing, relevant flags, and tool errors. A bare IP line does not show which aliases were traversed or whether the intended resolver answered.

Do not equate a tool's exit code with DNS RCODE. Some tools complete the exchange cleanly even when the server returns `NXDOMAIN`; others fail due to receiving no reply. Read both message content and exit/error codes per tool docs.

`dig @resolver` succeeding while the app still fails can mean the app uses a different path, cache, or fails at a subsequent step. Reconcile timestamps and actual app queries rather than using a post-incident manual probe as proof of past health.

Never send private names or customer data to public resolvers just for a "control check." An external resolver may lack split-horizon records or permissions, making results both incomparable and an internal naming leak.

## 17. Reconciling connection timing without double counting

Once DNS returns the right address, move to the connection path. Appropriate client/tracer timings can help. Curl example for a read-only lab endpoint:

```bash
curl --connect-timeout 3 --max-time 8 \
  --silent --show-error --output /dev/null \
  --write-out 'dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} first_byte=%{time_starttransfer} total=%{time_total}\n' \
  https://api.lab.example/health
```

Verify the URL is safe to call and replace illustrative names with lab targets. Do not use `--insecure` to make the TLS step "succeed." Never assume `/health` on an arbitrary service has zero side effects.

These timings are cumulative milestones from the start, not five independent durations to add. Proxies, redirects, connection reuse, and protocols change interpretation; `time_connect` may reflect connecting to a proxy. [curl: write-out timing](https://curl.se/docs/manpage.html).

One fast `curl` does not prove the app runtime is trouble-free. It is a supplementary probe from a specific vantage point, resolver, and behavior that must be documented.

## 18. Correlating with application logs and traces

Locate error/trace records with matching timestamps and request identifiers. Distinguish resolve, connect, TLS, read, and total deadline errors according to the runtime's APIs. Labels like `UnknownHostException`, `EAI_AGAIN`, or `context deadline exceeded` must be read in stack/context rather than mapped one-to-one to an immutable DNS RCODE.

A self-designed log structure for diagnosis might record:

```json
{
  "message": "outbound_call_failed",
  "service": "orders-api",
  "env": "staging",
  "stage": "name_resolution",
  "target_class": "inventory_internal",
  "elapsed_ms": 1200,
  "attempt": 1,
  "error_class": "temporary_resolution_failure"
}
```

This schema is not a mandatory Datadog field list. `stage` must come from actual instrumentation, not guessed by grepping the word timeout. Never log tokens, URLs with credentials, or user data inside hostnames to aid search.

A long HTTP span can encompass multiple steps and retries. If no dedicated DNS span exists, note that the segment is unobserved rather than attributing the entire uninstrumented gap to the resolver.

## 19. Selecting hypotheses from blast radius

| Observation | Hypothesis direction | Additional evidence needed |
|---|---|---|
| One service gets NXDOMAIN after deploy | Name/config/search path changed | Actual queries, version, and effective config |
| Many clients querying one resolver are slow | Resolver or shared path | Resources, logs, upstream, and network |
| Only pods on one node hit timeouts | Client/node or path to resolver | Node comparison, policy, collector coverage |
| One domain returns SERVFAIL across internal resolvers | Relevant zone/upstream/validation | Authorized resolver logs and resolution chain |
| DNS succeeds, connect times out | Post-resolution stage | Returned address, route, policy, and listener |
| DNS QPS jumps alongside app load | Cache/retry/search or workload changed | Business requests, resolver config, and attempts |

This table only guides next steps. One anomalous node does not prove a kernel bug; a busy resolver does not prove more replicas are needed. Separate real demand, bad query names, retries, and collector issues.

Test falsifying evidence. If the same client resolves other names normally while only one internal zone fails, the hypothesis that the client's entire network is broken weakens. If all domains fail even against a lab resolver on the same path, the scope is broader.

## 20. Scenario: application times out yet DNS replies rapidly

After a rollout, `orders-api` reports many request timeouts. In DNS Monitoring, the `inventory` name replies quickly with no corresponding spike in collected errors. App logs show the IP resolved, yet connect runs until deadline.

A grounded conclusion is that observed DNS exchanges do not explain the error cluster; the connect step needs investigation. Verify whether the returned address is valid and reachable, plus network policies, routes, port listeners, proxies, and endpoint changes. DNS quickly returning a wrong or unreachable address still requires fixing, so do not rely on response time alone.

If telemetry misses some failing pods or the app keeps its own cache, preserve that limitation. Never declare "DNS is completely fine" from an average chart. Pick a specific request and link confirmed milestones.

Raising DNS timeouts when connects are failing fails to address the cause. Changes must target the failing stage and mechanism, followed by re-measuring latency, errors, and business outcomes.

## 21. Scenario: NXDOMAIN rises yet requests still succeed

After an image change, a service issues many queries with a non-existent internal suffix before querying the valid external domain. CNM sees `NXDOMAIN` increase; most app requests still succeed, though query counts and latency may climb.

Inspect actual query names, QTYPE, search lists, and runtime resolvers before/after. Determine whether negative replies are intermediate or final outcomes. Compare queries per unit of work under similar workload types to tell whether efficiency changed or traffic merely grew.

If adjusting naming or search config, test in staging with both internal and external names. Preserve valid answers and TLS/HTTP behavior. Never optimize an `NXDOMAIN` ratio simply by changing measurement rules or excluding unfavorable queries from charts.

If a critical name actually receives a final `NXDOMAIN`, prioritize that impact separately; a high service-wide success rate does not erase the outage for affected requests.

## 22. Dashboards and monitors must keep measurement sources clear

A useful investigation view includes: client/resolver, query rate, response time, error/timeout types by source; beside them, app latency/errors and change markers. Add resolver, upstream, or network resources aligned by time when needed.

Scope monitors to critical domains/resolvers or workload groups with minimum data conditions. Response-code errors differ from timeouts and from missing telemetry. Do not turn empty queries into "zero errors" if the collection pipeline lost data.

Analyze percentages alongside counts, avoiding blanket thresholds across mandatory queries and queries expected to receive negative answers. For active resolution checks, Synthetic DNS tests can probe from selected managed/private locations; probe placement determines which private names are meaningful. [Datadog: DNS Testing](https://docs.datadoghq.com/synthetics/api_tests/dns_tests/).

A passing active test does not cover every live client; passive data only reflects traffic that occurred. Both sources complement each other when scope, resolver, record type, and alert conditions are stated explicitly.

## 23. Controlled practice exercise

Prepare a lab client, an authorized resolver, one name with a valid record, and one negative name inside a zone you manage. Enforce query caps, test duration, and rollback readiness. Never overload production resolvers or block DNS for user-facing workloads to stage an example.

### Step 1: Establish baseline

Record client/runtime, resolver, search policy, query/type, and known caches. Confirm CNM captures expected exchanges with accurate timestamps and tags.

### Step 2: Compare positive and negative responses

Query a real record, the prepared non-existent name, and a type lacking data if the lab supports it. Record status, answer, and how the app reacts. Do not label all three as timeouts.

### Step 3: Induce a timeout only in an isolated lab

Use a test endpoint/resolver with a controlled non-responding mechanism, or sample data if no suitable lab exists. Compare tool deadlines, app deadlines, and CNM observations. Do not expect the three numbers to match identically.

### Step 4: Separate post-DNS steps

Let the lab name resolve cleanly, then target a lab service with a controlled connection state. Document DNS success alongside differing connect/read outcomes. Call only safe endpoints with bounded counts.

### Step 5: Read dashboards and write conclusions

Filter client, resolver, domain/type, and time; reconcile logs/traces. State confirmed findings, unobserved segments, and next hypotheses. Never infer past health from a manual query run afterward.

### Step 6: Wrap up

Restore lab configurations, stop query generators, disable extra debug, and verify no out-of-scope DNS changes remain. If retaining logs, minimize sensitive data and retention time per environment policy.

## 24. Template for documenting a resolution incident

```text
Impact:
  Service/version, client/pod/host, time, and affected requests:
  Measured failure stage, deadline, and attempt count:

Resolution path:
  Runtime/OS, cache, search policy, and resolver:
  QNAME/QTYPE, protocol, observation vantage point:

Results:
  Response code/answer or no timely response observed:
  CNM data and metric definitions:
  Tool/app outputs, timestamps, and environment differences:

Post-DNS stage:
  Address received, connect/TLS/read if checked:

Conclusion:
  Confirmed findings, limitations, and hypotheses to test:
  Trial change, scope, owner, and stop conditions:
```

Accurately distinguishing resolution errors from timeouts requires keeping the measurement subject, segment, query/type, and request stage explicit. DNS Monitoring helps isolate clients/resolvers and error patterns; logs, traces, and properly positioned probes determine whether the application received what it needed or failed at another step. Conclusions should follow that evidence along with remaining observation gaps.
