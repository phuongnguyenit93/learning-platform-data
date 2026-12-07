# API tests for HTTP, DNS, TCP, SSL, and gRPC by support scope

An endpoint can accept a TCP connection yet return an application error. An API can return HTTP 200 while the content is wrong. A certificate can still be valid by expiration date while the domain points to an unexpected address. For synthetic testing to be useful, you must choose the right protocol layer and clearly express the success conditions.

This lesson belongs to the **Synthetic Testing** chapter and guides you through designing Datadog Synthetic API tests for HTTP, DNS, TCP, SSL/TLS, and gRPC according to the supported capabilities of each test type. The content combines assertions, execution locations, timeouts, alerting, and how to correlate evidence with logs, APM, and metrics for investigation. The service names, domains, addresses, contracts, and thresholds in this article are fabricated examples; they are not endpoints for sending test traffic. This article does not create or run tests on real systems.

## 1. A Synthetic API test verifies one contract from one location

Synthetic Monitoring generates simulated requests or actions to proactively check systems. Datadog provides several API test types, including the five types in this lesson; single API tests and multistep tests have different goals. See [Getting Started with API Tests](https://docs.datadoghq.com/getting_started/synthetics/api_test/).

A good test statement takes the form:

```text
From location L, on schedule F,
send request R to target D using test identity I;
consider the run passed if all conditions A are satisfied;
analyze or alert according to policy P.
```

This is an observation contract. A passing result only states that the selected request satisfied the conditions from that location at that point in time. It does not prove that all users, all DNS resolvers, all business workflows, or all application versions are working properly.

For example, a catalog read GET running every few minutes can detect an unresponsive endpoint when the website has no visitors yet. It cannot check full browser interactions such as buttons, JavaScript, layout, or real user login state.

Place Synthetic alongside RUM and APM: Synthetic provides an intentional measurement; RUM shows observed experience from users; APM explains the instrumented backend. The three signals complement each other's observation coverage.

## 2. Choose the test type based on the question to answer

| Test type | Direct question | Key inputs | Conclusion you should not infer from this test alone |
| --- | --- | --- | --- |
| HTTP | Does the endpoint return a response matching the contract and fast enough? | URL, method, headers, auth, body | The entire web UI works |
| DNS | Does the selected resolver return the expected records fast enough? | Domain, DNS server/port, record assertions | The API serves the right content |
| TCP | Can a connection be established to host:port? | Host, port, timeout | Application protocol and business logic are healthy |
| SSL | Do the TLS handshake and certificate meet conditions? | Host, port, server name, TLS/cert policy | Full TLS security audit is complete |
| gRPC | Does a supported unary RPC or health check pass? | Host:port, service/method, schema or health service | All RPCs and streaming work |

The types above are separate probes, not a hierarchy where one replaces another. While HTTP already includes fetching data over HTTPS, DNS/TCP/TLS tests can still be useful for isolating the failing layer; you do not necessarily need to create every type for every endpoint.

For example, prioritize HTTP to monitor the catalog read contract, SSL to track certificate expiration before an incident occurs, and a separate DNS test when record cutovers need to be observed per resolver. Choose based on detection needs and who can act on the results.

## 3. Write a design specification before configuring

The following template is a fabricated plan, not JSON/YAML to import directly into Datadog:

```text
Name: lab-catalog-http-read
Purpose: Read a synthetic item through the catalog API
Owner: Catalog team
Scope: env:lab, service:catalog-api, team:catalog
Target: GET /synthetic/catalog/items/synthetic-item-001
Identity: Lab account or token with only the required read permissions
Location: A location with network reachability to the lab endpoint
Request timeout: 5 seconds, response time threshold: 800 ms
Conditions: HTTP 200; JSON has expected item field; available matches expectation
Schedule: Every 5 minutes during the agreed lab window
Data: Only stable synthetic items
On completion: Pause the test or keep it per owner decision
```

The timeouts, thresholds, and schedules here are illustrative only, not Datadog defaults or universal recommendations. They must match the contract and network conditions of the learner's system.

The test name should indicate its goal, while stable tags help filter by environment, service, and team. Do not put tokens, customer emails, or per-run unique IDs into test names or tags to describe a test.

If you have not yet defined what action a failure requires, clarify the purpose and owner first. A test that produces results regularly without anyone knowing what it protects becomes difficult to operate as the number of tests grows.

## 4. Execution location is part of the contract

Managed locations are suitable for measurements targeting destinations reachable from those locations. Private locations allow running workers in a network with reachability to internal endpoints. The worker pulls configurations and sends results back to Datadog; reachability to the target still depends on network, DNS, and policies where the worker runs. See [Run Synthetic Tests from Private Locations](https://docs.datadoghq.com/synthetics/platform/private_locations/).

```mermaid
flowchart LR
    ML[Managed location] --> EDGE[Public or permitted edge target]
    PL[Private location in lab network] --> INT[Internal endpoint]
    DD[Datadog manages configuration] --> PL
    PL -->|Run results| DD
    ML -->|Run results| DD
```

Do not use a `localhost` URL from a learner's laptop and assume a managed location will call into that machine. Hostnames and addresses are resolved from the test execution environment; loopback on the worker is the worker's own loopback.

When choosing multiple locations, ask what network path they represent: external internet users, corporate network, a cloud region, or a network close to the backend. Two locations affected by the same egress proxy do not provide two completely independent pieces of evidence.

For internal endpoints, also verify the resolver and that the worker version supports the required features. Do not expose an internal endpoint publicly just for convenience in creating a test; choose an execution location with access appropriate for the lab architecture.

## 5. HTTP: verify content, status, and timing

HTTP tests support checking responses via status code, headers, body, and response time; body conditions can use JSONPath or JSON Schema as supported options. See [HTTP Testing](https://docs.datadoghq.com/synthetics/api_tests/http_tests/).

Suppose the lab item read API has an expected response defined by the team:

```json
{
  "itemId": "synthetic-item-001",
  "available": true,
  "source": "catalog"
}
```

Create the following logical assertion group in the assertions UI, selecting the corresponding operators and data types:

| Example condition | Purpose |
| --- | --- |
| Status code is 200 | Catch responses that do not match the expected success status |
| Header `content-type` contains `application/json` | Allow charset parameters while still checking content type |
| JSONPath `$.itemId` equals `synthetic-item-001` | Confirm the exact lab object |
| JSONPath `$.available` equals boolean `true` | Confirm an agreed business attribute |
| Response time is less than 800 ms | Detect slowness against the illustrative threshold |

This is an assertion set designed by the learner, not an observed result. Do not blindly take the current response as the baseline: an endpoint returning an HTTP 200 login page can still generate wrong assertions if that response is accepted as-is.

For dynamic data, check stable fields, data types, and meaningful relationships. Do not force every response's timestamp to equal the timestamp at test creation time. Do not hash the entire body if the payload contains fields that legitimately change on every call.

A health endpoint needs a clear contract: does it prove the process is alive, dependencies are ready, or data can be read? A body of `ok` does not automatically prove dependencies that the endpoint does not check.

## 6. HTTP: keep redirect, auth, and TLS policies explicit

HTTP tests have options such as follow redirects, timeout, headers, auth, and certificate checks. Assertions added from a preview response should be reviewed against the goal. See [HTTP test configuration](https://docs.datadoghq.com/synthetics/api_tests/http_tests/).

If the goal is an API returning JSON directly at a fixed URL, an unexpected redirect may be a signal to detect. If the goal allows redirects, explicitly define which final response is accepted. Following redirects to a login page and receiving 200 does not prove the API served an authorized caller.

A 401/403 error can mean the test credential expired, scopes are missing, or the authentication system has an issue. Document the identity and how credentials are provisioned to distinguish this from endpoint failures. Do not change expectations to accept any status just to turn the test green.

For HTTPS, keep certificate checks aligned with the target user base. Skipping certificate checks may be used in a separate, documented lab diagnostic, but that result must not be used as evidence that the endpoint has a valid certificate.

An HTTP API test is not a browser running JavaScript. Passing an HTTP probe does not prove a browser passes CORS, renders properly, or maintains login sessions correctly. Choose a Browser test for experience questions requiring a browser environment.

## 7. DNS: specify domain, resolver, and expected records

DNS tests support conditions for A, AAAA, CNAME, MX, NS, and TXT; you can require at least one record or every returned record to satisfy a condition. SOA is not supported in this test type according to [DNS Testing](https://docs.datadoghq.com/synthetics/api_tests/dns_tests/).

Specify the DNS server and port when the target depends on the resolver. Do not assume the test's default resolver value matches the DNS configuration on a laptop or application container. For internal DNS, both the location and resolver must be able to reach the appropriate DNS zone.

Keep these two questions separate:

- Does the internal resolver return the expected internal service name?
- Does the resolver used by public users see the expected public record?

A split-horizon domain can legitimately return different answers on the two sides. A test failing because it compares a public answer against an internal resolver is an expectation design error, not yet a DNS incident.

For CDNs, DNS can vary by location and time. Only pin IPs when the operational contract requires those exact IPs; if the infrastructure permits a set of addresses or target names, express the condition to match the allowed set.

## 8. DNS: "at least one valid answer" differs from "no answers outside the set"

Suppose a lab domain must return an A record within the set of two illustrative IPs `198.51.100.21` and `198.51.100.22`. These are documentation-reserved addresses, not targets for practicing live connections.

| Answer received | At least one IP in set | Every IP in set |
| --- | --- | --- |
| Only `.21` | Pass | Pass |
| `.21` and `.22` | Pass | Pass |
| `.21` and an out-of-set IP | Pass | Fail |
| Only an out-of-set IP | Fail | Fail |

The two conditions say different things. If the goal forbids out-of-set answers, requiring only "at least one" will miss mixed wrong answers. If you want to confirm the domain has a valid A record, explicitly verify the presence of the required answer; do not infer presence from a condition applied to an empty set.

When using regex to represent the address set in the example, the pattern needs to distinguish dots from wildcards and anchor the full value:

```text
^(198\.51\.100\.21|198\.51\.100\.22)$
```

This is only an expression for the fabricated scenario's IP set. Check the preview and how the operator handles actual values before using it in the lab; do not apply it to a CDN with a changing IP list.

If results change after a DNS cutover, check the resolver, cache, TTL, and change window. A single query does not describe the entire DNS propagation process, nor does it prove every resolver on the internet sees the same answer.

## 9. TCP: check connectivity while respecting boundaries

A TCP test takes a host and port and supports connection conditions such as `established`, `refused`, `timeout`, response time, and optional network hops tracking. See [TCP Testing](https://docs.datadoghq.com/synthetics/api_tests/tcp_tests/).

For example, a passing TCP test to port 443 only tells you that establishing a TCP connection succeeded under the test's conditions. It has not verified the TLS certificate, HTTP status, JSON data, or API authorization.

If TCP is `refused`, the destination or an element on the path actively rejected the connection. If it times out, you likely still need to distinguish routing, firewalling, an unresponsive destination, or resources at the test runner. Do not immediately equate timeout with "server down" without evidence at the next boundary.

TCP 53 is also not equivalent to a normal application DNS query. You need the DNS test type when the goal is records or resolution time, rather than simply asking whether the TCP port accepts connections.

If network hops are enabled, read them as information to aid path investigation. Hop count is not by itself a latency budget or proof of a safe route. Avoid confusing the TTL used in hop discovery with the DNS record cache TTL.

A TCP test is useful as supplementary evidence when an HTTP/gRPC check fails and you need to isolate connection establishment from the same measurement network.

## 10. SSL: certificates, server name, and TLS scope

Datadog names the test type **SSL**, while the checked connection is TLS. The test has options for host, port, Server Name, and conditions such as certificate expiration time, properties, response time, and minimum/maximum TLS version. See [SSL Testing](https://docs.datadoghq.com/synthetics/api_tests/ssl_tests/).

A lab plan might require:

```text
Target: Actual lab host and TLS port
Server Name: Expected certificate serving name on the endpoint
Certificate: Valid per the selected verification policy
Expiration: More than 21 days remaining, illustrative threshold
TLS: Version condition matching team policy
Location: Place representing the access path to observe
```

If multiple service names share the same IP:port, Server Name affects which certificate the server selects during the handshake. When substituting an IP for the host to diagnose, keep the server name matching the measurement target; do not assume the IP's default certificate is the certificate clients always receive by hostname.

Current documentation states that SSL tests connect using TLS 1.2 or 1.3 and do not test TLS 1.0/1.1. Therefore, the test's minimum TLS version assertion does not prove older versions are disabled. See [version limitations in SSL Testing](https://docs.datadoghq.com/synthetics/api_tests/ssl_tests/).

Not expired and valid are two different dimensions. A certificate may not have reached its expiration date yet have the wrong name or be missing a proper chain. Do not disable certificate validation and report a green test as proof of TLS verification.

If you need to fully assess cipher suites, all legacy versions, revocation policies, or multiple edge paths, use specialized methods and tools per team policy. A Synthetic SSL test protects the configured conditions within its supported scope.

## 11. gRPC: choose behavior check or health check

Datadog offers two approaches: **Behavior Check** calls a unary method, and **Health Check** uses the health checking protocol. Behavior check uses server reflection or a `.proto` file to select the service/method and request. Streaming methods are not yet supported in this test type according to [gRPC Testing](https://docs.datadoghq.com/synthetics/api_tests/grpc_tests/).

Therefore, identify the RPC type before configuring:

| Goal | Approach within this lesson's scope |
| --- | --- |
| A unary method returning synthetic item info | Behavior check and response assertions |
| Service self-reporting serving capability | Health check when the server implements the health service |
| Server/client/bidirectional streaming | Do not interpret unary tests as testing those streams |
| Only checking whether the gRPC port accepts TCP | Supplementary TCP test, does not replace a gRPC check |

Reflection is the server's capability to expose service descriptions, not something required to be publicly open. If the architecture does not enable reflection, prepare the appropriate schema via supported options rather than changing server policy for testing convenience.

Service/method names, auth metadata, TLS, and endpoint must match the real contract. A host with a listening port whose gateway does not route the gRPC method properly can still cause a behavior check to fail.

## 12. Unary gRPC example with a fabricated contract

The schema below was written for this lesson, not an existing live service:

```proto
syntax = "proto3";
package demo.catalog.v1;

service Catalog {
  rpc GetProduct(GetProductRequest) returns (GetProductResponse);
}

message GetProductRequest {
  string sku = 1;
}

message GetProductResponse {
  string sku = 1;
  bool available = 2;
}
```

When the lab implements this contract, select the `demo.catalog.v1.Catalog/GetProduct` method according to how the UI displays service/method. Illustrative request:

```json
{
  "sku": "synthetic-item-001"
}
```

Expected response defined by the lab:

```json
{
  "sku": "synthetic-item-001",
  "available": true
}
```

Set conditions for the response having the right SKU, `available` meeting expectations, and response time within the lab budget. If using JSONPath, select the exact response data provided by the preview; do not paste an HTTP test configuration payload directly into a gRPC test.

Per the gRPC contract, the RPC returns its own status, not just an HTTP status. Statuses such as `UNAVAILABLE`, `UNAUTHENTICATED`, `PERMISSION_DENIED`, and `DEADLINE_EXCEEDED` help categorize symptoms; they do not by themselves pinpoint root cause. See [gRPC Status Codes](https://grpc.io/docs/guides/status-codes/).

For TLS/mTLS or metadata, configure according to UI and worker version support. Keep lab credentials via appropriate variable/secret mechanisms; do not hard-code bearer tokens into `.proto`, test names, or request examples.

## 13. A gRPC health check does not replace business unary checks

The gRPC health checking standard has its own service and status updated by the application. `SERVING` indicates serving readiness as defined by the server's health logic; an empty service name can represent overall server health per the standard. See [gRPC Health Checking](https://grpc.io/docs/guides/health-checking/).

When configuring the test, ask whether the server implements the health service and which service name is advertised. Do not assume every gRPC server automatically has a health endpoint just because it uses a gRPC library.

If catalog health reports `SERVING` while a behavior check returns the wrong SKU, both results can be simultaneously accurate under two different contracts. Health may not verify catalog data, test identity permissions, or that method's downstream call path.

Conversely, a health check failing due to using the wrong service name does not prove the business method is broken. Verify the exact name and health policy before attributing blame.

Health status is a protocol state, not a duration. Keep the health assertion separate from response time and do not interpret numeric enum values as milliseconds.

For streaming services, a passing health check is still not evidence that long-lived stream transmission, reconnection, or backpressure works as intended.

## 14. Assertions and timeouts must serve the same goal

Timeout limits how long a request waits. A response time assertion is the pass/fail criterion of the measurement. For example, a 5-second timeout and a sub-800 ms requirement allow the test to receive a 1,200 ms response and report a performance failure; increasing the timeout does not automatically change the performance budget.

Units also differ by field: request timeout is usually entered in seconds, response time assertion uses ms, certificate expiration uses days, and hop count is a count. Read the unit at each control instead of copying the same number across test types.

Choose small but discriminating assertions. An overly broad condition creates false greens; a condition tied to unrelated fluctuating data creates false alarms.

For example, in the same lab HTTP run:

```text
Status 200                         -> meets expected status
JSON itemId correct                -> meets data identity
available = false, expected true   -> fails business contract
Response time 300 ms, threshold 800 ms -> meets time budget
Conclusion                         -> run still fails
```

A fast result does not compensate for a wrong response. Correct content that is slower than budget can also be an intentional failure. If a team only cares about availability in one test and latency in another, state that explicitly rather than leaving operators to guess the criteria.

## 15. Read failures by the layer reached

A test can fail before evaluating assertions against a response, such as DNS failure, connection refused, TLS handshake failure, or timeout. `INCORRECT_ASSERTION` differs from failing to receive a response to inspect. See [API Testing Errors](https://docs.datadoghq.com/synthetics/api_tests/errors/).

Use the first layer with failure evidence to guide direction:

| Evidence | Next question |
| --- | --- |
| No valid DNS answer | Are the domain, resolver, path to the DNS server, and expectations right? |
| TCP cannot be established | How are the port, listener, route, and firewall from that location? |
| TLS fails | Are the server name, chain, validity period, and trust appropriate? |
| HTTP 401/403 | Are the test identity, scopes, and auth still valid? |
| HTTP 200 but wrong body | Have the application contract, lab data, or routing changed? |
| gRPC status error | What evidence exists for method, auth, deadline, and dependencies? |
| No run results | Did the test execute and did the worker send results? |

Do not jump from "HTTP has no response" to editing JSONPath. If the request has not passed TLS, body assertions are not the point to adjust.

When comparing multiple tests, ensure they measure the same target and path. A passing TCP test from a private location and a failing HTTP test from a managed location do not prove HTTP is the broken layer; the two measurements may have different routes, resolved IPs, or access permissions.

## 16. Use the waterfall to isolate latency

API tests provide timings by protocol and scenario. For HTTP, you can inspect parts such as DNS, TCP, TLS, time to first byte, download, and redirect depending on available data. Datadog notes that network timings other than redirect time correspond to the final request when following redirects. See [Understand API Test Timings](https://docs.datadoghq.com/synthetics/guide/api_test_timing_variations/).

When a test is slow, separate these directions:

- DNS increases: check resolver and resolution path.
- Connect or TLS increases: check network path, edge, and handshake.
- Time to first byte increases: investigate the server along with intermediate hops; do not yet treat all of it as application processing time.
- Download increases: check response size and network throughput.
- Redirect increases: check routing changes or the path to the final destination.

A missing timing value does not necessarily equal 0. For example, when using an IP directly, name resolution may not occur. Do not take the total difference between two tools as "network latency" if their measurement boundaries differ.

Compare runs by location and configuration version. A reasonable threshold for a worker close to the API may not fit a distant location. The important signal is an explainable change for that exact measurement location and selected contract.

A scheduled Synthetic API test is not a load test. It does not determine maximum throughput, concurrency limits, or p99 under all load levels. To evaluate load, you need a separate method with a workload model and controlled resources.

## 17. Separate failed runs from alerting monitors

Synthetic tests have an associated monitor configured per test. A single run and a monitor state are two separate objects to read. See [Synthetic Monitors](https://docs.datadoghq.com/monitors/types/synthetic_monitoring/).

Conditions such as retries, the number of locations required to fail, and minimum failure duration determine when the alert state transitions. Fast retries can create additional runs; when using minimum duration, evaluation starts from the final retry result. See [Understanding Synthetic Monitor Alerting](https://docs.datadoghq.com/synthetics/guide/how-synthetics-monitors-trigger-alerts/).

An alerting plan should specify:

```text
Test frequency: Sampling frequency
Fast retries: Number of retries and interval
Location rule: Which location or how many locations must be affected
Minimum duration: How long the failure condition must persist
Owner and message: Who acts, which evidence to open, what to check first
```

Do not choose an "all locations fail together" rule if the goal is to detect a single user region experiencing an outage. Conversely, paging immediately on every brief blip can create noise the team cannot handle. Rules must match business impact, noise tolerance, and detection goals.

Retries help filter some transient errors but also shift alert timing and how post-retry availability is read. Keep the attempts to investigate flakiness; do not conclude the infrastructure never errored just because the final retry passed.

An `OK` monitor does not guarantee every run passed, while `No Data` requires checking schedule, test state, and workers. During lab testing, read the run type properly: CI/CD, manual, and scheduled runs can participate in monitor evaluation differently depending on test state.

## 18. Connect Synthetic with APM, logs, and metrics when evidence exists

Datadog supports APM linking for HTTP API tests alongside the test types listed in documentation when the backend endpoint is instrumented and supports distributed tracing. Do not extrapolate that DNS, TCP, SSL, or all gRPC tests automatically have server traces. See [Synthetics APM](https://docs.datadoghq.com/tracing/other_telemetry/synthetics/).

For example, catalog HTTP is slow from two locations. If the run has a corresponding trace, open the trace to verify the endpoint, service, duration, and downstream spans. When the trace shows a slow datastore call, proceed to check logs in that context and resource metrics in the same time window.

If the run fails right at DNS, there may be no HTTP request reaching the server and no corresponding application trace. Do not treat the absence of a trace as an APM failure in this situation.

Keep evidence levels distinct:

| Observation level | What conclusion can it support? |
| --- | --- |
| One test run and failed assertion | Which condition failed in that run |
| Multiple locations with the same symptom | Scope may be broader than a single measurement point |
| Trace of the exact request | How the backend processed the linked request |
| Logs in the same context | Event details during that processing |
| Infrastructure metrics in the same window | Resource state to test hypotheses |

Same timestamp is not enough to prove causation. High CPU when a test fails is a direction to check; you need the request path or additional evidence to conclude CPU caused that failure.

## 19. Credentials and test data need a lifecycle

Use dedicated identities for synthetic measurements, with permissions sufficient only for the selected endpoints and synthetic data that can be kept stable. For periodic tests, credential expiration is an operational state to plan for, not something handled only when a monitor alerts.

Datadog has global variables usable across test suites, with an option to obfuscate values. See [Synthetic Testing and Monitoring Settings](https://docs.datadoghq.com/synthetics/platform/settings/). Choose the appropriate secret/variable mechanism and restrict permissions to view, edit, or execute tests.

Read-only tests can still send auth and receive sensitive data. HTTP tests have an option not to save the response body; weigh investigation needs against actual data and team policies. See [Synthetic Monitoring Data Security](https://docs.datadoghq.com/data_security/synthetics/) and [HTTP Testing](https://docs.datadoghq.com/synthetics/api_tests/http_tests/).

Do not put credentials into query strings, test names, tags, or custom error messages. Obfuscation helps mask values on supported surfaces; it is no substitute for keeping secrets out of bodies/URLs or application responses.

If using write tests, you need dedicated data, repeatability, cleanup, and blast-radius limits. For this introductory lesson, prefer read-only checks and unary reads of synthetic items instead of placing orders, sending emails, or triggering real payments.

## 20. Calculate execution scale before expanding coverage

Baseline run counts scale with the number of tests, locations, and frequency. A fabricated estimate for an even schedule with no maintenance windows:

```text
Baseline runs/day
  = number of tests × locations per test × 1,440 / interval in minutes

Example:
  5 tests × 2 locations × 1,440 / 5 minutes = 2,880 baseline runs/day
```

The formula only counts the hypothetical schedule, excluding retries, manual runs, CI/CD, or per-test schedule differences. It is not a billing formula and does not determine pricing for your Datadog plan.

Choose cadence based on signal type. Critical endpoints may need frequent checks; certificate expiration decreasing by the day does not necessarily need the same cadence as an interactive API contract. Balance detection time, noise, endpoint load, and agreed usage.

In private locations, monitor worker health and capacity. Overloaded or non-reporting workers reduce measurement reliability even when endpoints are healthy. Do not turn execution gaps into a conclusion that the service is healthy because no failed runs are seen.

Periodically remove or pause tests that lack owners, target deprecated endpoints, or duplicate goals without adding new information. Maintain an inventory by service/env, owner, and rationale rather than increasing test count as a quality metric in itself.

## 21. Lab practice across five protocols

The steps below are for learners to execute on an environment where they have permission, synthetic data, and suitable workers/locations. These are not actual run results.

1. **Draft a table of five contracts.** Each row covers HTTP, DNS, TCP, SSL, or gRPC; record the question, target, location, expectation, threshold, and conclusion limits. If the lab lacks suitable gRPC or TLS, explicitly note the unexecuted portion rather than substituting another test and claiming equivalence.
2. **Create a small HTTP test.** Use an endpoint reading synthetic data, checking status, content type, one stable field, and timing. Compare the response preview against the defined contract.
3. **Create a DNS test with a specified resolver.** Choose a lab domain and a real record set managed by the team; verify the meaning of "at least one" and "every record" against allowed simulated answers.
4. **Create a TCP test.** Choose a lab host:port with a listener and expected connection behavior. Compare TCP conclusions against HTTP/gRPC to see scope differences.
5. **Create an SSL test if TLS is present.** Keep server name and certificate validation policy accurate. Observe remaining expiration and the noted TLS version check limits; do not tamper with clocks or shared service certificates to induce errors.
6. **Create a gRPC test if supported.** Use a unary method reading synthetic data via reflection or a prepared schema, or an implemented health service. Record which check type was chosen and what it actually protects.
7. **Observe a few runs.** Inspect locations, expected/actual values, errors by layer, and timings. Distinguish attempt results from monitors; avoid sending alerts to shared team channels during a lesson exercise.
8. **Tear down test configurations.** Pause tests not kept, handle lab credentials and test data as agreed, and store notes with sensitive data redacted.

You can create a negative case by changing an expected assertion in an isolated lab test to observe a controlled failure. There is no need to break DNS, stop listeners, or alter certificates on real systems just to learn how to read results.

Completion evidence includes which contract each test verifies, one pass, one fail or documented simulation, and accurate statements about limits. Do not mark unexecuted items as "passed."

## 22. Handover template for an API test

```text
Identity:
  Test name, service, env, owner:
  Protocol type and goal:

Contract:
  Host/URL/port or service/method:
  Location and resolver/server name where relevant:
  Test identity and where credentials are managed:
  Synthetic data used:

Conditions:
  Assertions and rationale:
  Timeout, units, and response budget:
  Redirect/TLS/auth behaviors to note:
  Support limits or untested parts:

Operations:
  Schedule, retries, location rule, minimum duration:
  Owner and investigation direction from a failed run:
  APM/logs/metrics linking capability if available:
  Run scale, stored data, and pause/teardown conditions:

Evidence:
  Run/location/time and inspected configuration:
  Expected/actual, relevant errors or timings:
  Actually executed or only designed/simulated:
  What can be concluded and what needs further verification:
```

Each test should maintain a clear observation contract throughout the service lifecycle. When endpoints, DNS, certificates, auth, or schemas change, update expectations per approved changes and retain evidence explaining why. A suite of API tests is operationally useful when results lead to specific actions while preserving the exact protocol and location scope they measured.
