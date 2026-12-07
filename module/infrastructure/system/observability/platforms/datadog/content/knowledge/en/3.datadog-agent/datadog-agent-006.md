# Connecting Through Proxy, TLS, and Data Submission Endpoints

The Datadog Agent needs to send data from the operational environment to Datadog's intake endpoints. In many systems, this path must go through a proxy or egress policy; TLS connections also depend on DNS, certificates, system clocks, and trusted CA stores. An error at any stage can delay or drop data even while the Agent remains running.

This lesson builds a method for mapping connection paths, configuring a basic proxy, and verifying each layer. The focus is on proving that a data type has reached the right organization and site while keeping TLS validation working properly.

Examples use placeholders or lab addresses. Replace them with actual authorized parameters matching your site, Agent version, and enabled collection capabilities.

## 1. Map the Path Before Editing Configuration

There are two connection groups to distinguish:

```mermaid
flowchart LR
    A[Application or data source] --> L[Local receiver or collector]
    L --> G[Datadog Agent]
    G --> P[Proxy if required]
    P --> D[Datadog intake endpoint]
    G -. Direct path when design permits .-> D
```

### 1.1. Connection from Source to Agent

Sources can be log files, integration endpoints, applications sending DogStatsD, or tracing libraries. These connections occur within the host, container, cluster, or internal network depending on the design.

For example, DogStatsD typically has a UDP receiver on port 8125 and APM typically has a TCP receiver on port 8126 when the corresponding capabilities are configured. Actual ports, sockets, listening addresses, and enabled/disabled states must be verified on your deployment.

Opening an HTTPS path to Datadog does not automatically fix an application sending to the wrong Agent address. Similarly, a tracing library connecting to the Agent does not prove the Agent can forward traces out.

### 1.2. Connection from Agent to Platform

The Agent may use different endpoints for metrics, logs, traces, profiles, or other capabilities. The site defines the Datadog scope to connect to, but it does not mean every data type is sent to a single hostname.

Most common data ingestion pipelines use HTTPS. Details about hostnames, ports, protocols, or additional endpoints depend on the signals and enabled features. Network policies must rely on the deployment's appropriate endpoint list, not just the web UI domain.

### 1.3. A Minimal Connection Map

| Sending Component | Target | Purpose | Via Proxy? | How to Verify |
| --- | --- | --- | --- | --- |
| Application | Agent or local receiver | Send internal telemetry | Per internal network design | Receiver status, application-side errors |
| Agent | Integration source | Read data or run check | Per source scope | Check results and access permissions |
| Agent | Egress proxy | Establish outbound path | Yes if required by organization | Connectivity to proxy, proxy responses |
| Agent or proxy | Datadog endpoint | Send specific data type | Depends on route | Submission status and fresh data in Datadog |
| Component needing name resolution | DNS resolver | Resolve target address | Per infrastructure | Resolution results and DNS errors |

The map helps identify which component needs to know which hostname and where the path may be blocked.

## 2. Site, Organization, and Endpoints Have Distinct Roles

### 2.1. Site Must Match the Organization in Use

The Agent needs site configuration matching the receiving organization. General configuration example:

```yaml
site: "<DATADOG_SITE>"
env: lab
```

`<DATADOG_SITE>` is a placeholder, not an active value. Obtain the site value from your account details and chosen installation method.

Credentials must also match the target organization. Do not arbitrarily change the site just because another endpoint is easier to reach. Doing so can route data to the wrong scope or fail authentication.

### 2.2. Web UI and Intake Endpoints Do Not Serve the Same Purpose

Accessing the Datadog page in a browser only proves a specific web route works in the browser's environment. The Agent may run on another machine, go through a different proxy, use a different CA store, or need to connect to different intake hostnames.

Likewise, a firewall allowing the login page domain may not allow metrics, logs, or traces endpoints.

### 2.3. List Endpoints by Function

| Function Group | Streams of Interest |
| --- | --- |
| Metrics and related Agent data | Intake for metric data and corresponding submission activity |
| Logs | Configured log ingestion route |
| APM traces | Trace submission path from the Agent or active integration path |
| Profiles | Profile intake when the profiler and corresponding path are enabled |
| Process, container, or orchestrator | Endpoints needed for those observability features |
| Additional capabilities | Endpoints required by actual configuration and features |

This table describes functional groups, not a hostname list to paste directly into a firewall. When deploying, obtain the official list matching your site and active version/capabilities, then cross-check against Agent configuration and status.

Do not guess hostnames by altering part of a domain name from memory. Custom submission configuration can also make actual routes differ from defaults.

### 2.4. URL Overrides Usually Have Separate Scope

The Agent and its components can have destination override options for supported forwarding architectures. An override option for metrics should not be assumed to change logs, traces, and all other data.

When a URL override exists, document:

- Which component or signal it belongs to.
- Whether that target is Datadog, a proxy, or a dedicated forwarder.
- Authentication and TLS mechanisms at each hop.
- How to prove data ultimately reaches the right organization.

## 3. Understanding How a Proxy Participates in HTTPS Connections

### 3.1. Forward Proxy vs. Direct Path

If the system requires egress via a proxy, the Agent must connect to the proxy first. The proxy then handles connecting to the target endpoint per network policy.

```text
Agent → proxy → Datadog endpoint
```

A direct path looks like:

```text
Agent → Datadog endpoint
```

The two paths can differ in DNS resolution, firewall rules, authentication, and observed certificates. A successful direct test does not prove the proxy path works, and vice versa.

### 3.2. HTTP CONNECT for HTTPS Destinations

With an HTTP proxy supporting CONNECT, the Agent asks the proxy to open a tunnel to the HTTPS destination. Once the proxy accepts, the TLS session to the target can run inside that tunnel.

Therefore, configuring a proxy URL starting with `http://` for HTTPS destination traffic does not automatically mean payloads sent to Datadog are transmitted as unencrypted HTTP. Distinguish the protocol used to connect to the proxy from the destination protocol inside the tunnel.

Protection at each hop depends on the actual design, including whether the proxy requires its own encrypted channel or performs TLS inspection.

### 3.3. TLS-Inspecting Proxies

Some enterprise proxies terminate TLS from the Agent and establish a new TLS connection to the destination. The Agent may then see certificates signed by an internal CA instead of the origin destination's certificate chain.

This design requires the Agent to trust the right internal CA via a supported method. It also changes where telemetry content and credentials are visible along the path. Understand and follow the exact architecture chosen by your organization.

Do not resolve certificate errors by disabling TLS validation for all targets. Find the true cause: missing CA, hostname mismatch, expired certificate, wrong clock, or the proxy returning unexpected content.

## 4. Basic Proxy Configuration for the Agent

Example snippet of `datadog.yaml` for a lab environment:

```yaml
site: "<DATADOG_SITE>"
env: lab

proxy:
  http: http://proxy.lab.internal:3128
  https: http://proxy.lab.internal:3128
  no_proxy:
    - localhost
    - 127.0.0.1
```

`proxy.lab.internal` and port `3128` are examples; replace with an authorized proxy. Apply only entries required for your actual deployment path.

In this example, the `https` value specifies the proxy for HTTPS connections; it does not assert that the proxy uses TLS on the initial hop. How proxies are supported and per-component exceptions must be checked against your deployed Agent version and features.

### 4.1. Meaning of `no_proxy`

`no_proxy` describes destinations that bypass the proxy according to how the corresponding mechanism processes the list. It is useful for local or internal connections that need to go directly.

Do not treat `no_proxy` as a firewall permission. Bypassing the proxy only changes the client's route; the direct path must still be permitted by the network.

Also do not add all Datadog endpoints to exclusions when policy requires routing via proxy. Doing so can push the Agent onto a non-working or non-compliant path.

How hostnames, domains, and addresses match in the exclusion list may depend on component and configuration. Use clear values, verify the actual route, and avoid assuming all wildcard forms or notations are interpreted identically.

### 4.2. Authenticated Proxies

If the proxy requires authentication, use a method supported by both the Agent and the proxy. Supply these credentials via an appropriate secret mechanism rather than placing them in public examples or source control history.

Credentials embedded in URLs can appear in configuration files, environments, error messages, or diagnostic commands. Choose provisioning methods and diagnostic output sharing practices matching your environment's secrets management design.

A proxy returning an authentication error does not mean the Datadog API key is wrong. The two authentication layers serve two different destinations.

### 4.3. Environment Variables and Running Services

Deployments may supply proxy settings via Agent-supported environment variables instead of static files. Check which variables apply to which components and inspect the effective configuration.

Setting a variable in a terminal does not automatically change the environment of an Agent running under a service manager or in another container. Updates must go through the Agent's startup configuration source and be applied per deployment procedures.

If both a config file and environment variables specify values, verify the effective value. Do not diagnose solely from a `datadog.yaml` copy in a repository.

## 5. TLS: What Must Be Verified

### 5.1. Four Basic Verification Groups

| Group | Question |
| --- | --- |
| Target identity | Does the certificate match the hostname the client is connecting to? |
| Trust chain | Can the client build a certificate chain to a trusted CA? |
| Validity period | Is the certificate valid according to the client's clock? |
| Compatibility and negotiation | Can the client, proxy, and target establish a TLS session as configured? |

TLS failures occur before or during establishment of the secure channel, which differs from the target receiving an HTTP request and rejecting the API key.

### 5.2. SNI and Hostnames

Infrastructure may serve multiple hostnames behind the same address. Clients must use the appropriate target hostname for negotiation and certificate validation.

Connecting directly to an IP address and skipping hostname verification does not accurately simulate a submission session to a hostname. Nor should you hardcode an IP for a hostname that changes with infrastructure without a supported mechanism.

When designing firewall rules, use hostname/range lists per system guidance rather than treating a single point-in-time IP lookup as a permanent assumption.

### 5.3. The Agent's CA Store May Differ from Diagnostic Tools

Browsers, CLI tools, the Agent, and containers can use different certificate stores. Thus, a browser trusting an internal CA does not prove the Agent trusts that CA.

If adding a CA is necessary, use a method supported by the component and confirm the right bundle or trust location and how configuration is applied. An incomplete custom bundle can break other connections that previously worked.

Check both the hop to the proxy (if using an HTTPS proxy) and the hop to the target or the leg inspected by the proxy. Errors can arise from different trust relationships.

### 5.4. Incorrect Clocks Can Cause TLS Failures

If the host or environment clock is severely skewed, certificates may be treated as not yet valid or expired. Skewed clocks also corrupt telemetry timestamps, causing trouble even after connectivity works.

When encountering unusual certificate validity errors, compare system time against infrastructure time sources before altering trust policies.

### 5.5. Keep TLS Validation Enabled During Troubleshooting

An option that skips certificate verification may make the symptom vanish while discarding verification of the target's identity. It does not confirm that the CA or hostname was fixed properly.

The proper approach is to fix the root cause and re-run with full validation. Final output must prove the right endpoint, right path, and valid trust chain.

## 6. Layer-by-Layer Connectivity Diagnosis

Run diagnostics from an environment as close to the Agent as possible: the same host, container, or appropriate network namespace. External tools only provide evidence for where those tools execute.

### Step 1: Identify Configuration and Expected Route

Record:

- Target site and organization.
- Type of missing data.
- Relevant endpoint or endpoint group per configuration.
- Whether a proxy is required.
- Which exclusions apply.
- Where the Agent and sending components run.
- Whether URL overrides or intermediate forwarders exist.

Do not test a convenient endpoint that is not part of the failing route.

### Step 2: Check DNS from the Right Location

Example on Windows:

```powershell
Resolve-DnsName '<INGESTION_HOST>'
```

Replace the placeholder with the exact identified hostname. With a proxy route, the proxy may participate in resolving the target per its mechanism; the Agent host still needs to resolve the proxy hostname if using a name.

DNS results only prove resolution at that location. They do not prove TCP, TLS, or submission authorization.

### Step 3: Check Connectivity to the Next Hop

If the Agent must traverse a proxy, the next hop to check is the proxy:

```powershell
Test-NetConnection -ComputerName '<PROXY_HOST>' -Port 3128
```

Substitute the port matching the actual proxy. If going direct, test the hostname and port of the appropriate endpoint.

TCP reachability does not prove the proxy allows CONNECT to Datadog or that TLS will validate. If TCP fails, check routing, firewall, listening address, and proxy status first.

### Step 4: Check the HTTP/TLS Path Through the Right Proxy

Example using `curl` in an environment where that tool is available:

```bash
curl \
  --proxy "http://<PROXY_HOST>:3128" \
  --connect-timeout 5 \
  --max-time 10 \
  --head "https://<INGESTION_HOST>/"
```

On Windows, invoke `curl.exe` to avoid confusion with shell aliases. Placeholders must be replaced with identified targets. Do not add real keys to the command just to test a TLS handshake.

A HEAD request to the root path may receive an application-layer failure response because it is not a valid ingest operation. If TLS validates and an HTTP response comes back from the right hop, that result is useful for network/TLS verification, though it does not prove Datadog payloads are accepted.

If proxy variables or exclusions exist in the tool's environment, know how they affect the route. Diagnostic tools and the Agent can still use different libraries or CA stores.

### Step 5: Check Direct TLS When Policy Permits

In an environment with OpenSSL where direct connection is permitted, you can inspect hostname and trust chain:

```bash
openssl s_client \
  -connect "<INGESTION_HOST>:443" \
  -servername "<INGESTION_HOST>" \
  -verify_return_error </dev/null
```

This command illustrates a direct connection; it does not replace a test through the proxy when the actual path requires a proxy. Results also depend on the CA store OpenSSL uses.

Focus on reading hostname, certificate issuer, validity period, and verification result. Do not import an arbitrary certificate into the trust store just because it appeared during a failing session.

### Step 6: Check Agent Status and Submission Path

On common Linux installations:

```bash
sudo datadog-agent status
```

Locate sections related to the data type under review: forwarder status, logs, tracing, or enabled components. Check submission errors, retries, target responses, and whether fresh data is being processed.

Command names and invocation differ by OS or packaging. Output can contain configuration and infrastructure info; review scope before sharing.

### Step 7: Verify End-to-End Data

Generate a non-sensitive test data point along the path under inspection, then search for it in the right organization and time window.

- For logs, use a record with an identifier in an appropriate detail field.
- For metrics, use a test with a stable metric name and tag set, avoiding per-request tags.
- For traces, generate an instrumented request and check sampling or retention policies when searching.

Only when fresh data appears with the right context do you have evidence of an end-to-end submission path. A good TLS response or a successful send counter is evidence for only one stage.

## 7. Interpreting Errors by Origin

| Symptom | Investigation Direction | What Not to Conclude Yet |
| --- | --- | --- |
| Name resolution failure | DNS, hostname, resolver location | Wrong API key |
| Connection refused | Target/port, listening service, network policy | Data reached intake and was dropped |
| Connection timeout | Route, firewall, proxy, slow or unresponsive target | A single cause solely from the word timeout |
| Proxy authentication required (often 407) | Proxy auth and how Agent supplies credentials | Datadog API key rejected |
| CONNECT disallowed | Proxy policy, target hostname/port | Source integration YAML must be wrong |
| Certificate verify failed | CA, hostname, system time, TLS-inspecting proxy | TLS validation needs to be turned off |
| HTTP 403 | Identify responder: proxy, gateway, or intake; check permissions and policies | Definitely Datadog's fault or definitely wrong API key |
| HTTP 404/405 from test HEAD | Unsuitable path or method | No network/TLS connectivity |
| HTTP 429 | Rate limits at responding hop, send rate, and retries | All data has been lost |
| HTTP 5xx | Originating hop, transient errors, and retry behavior | Restarting Agent alone fixes the root cause |

Messages must be interpreted in context. A proxy can return an HTML error page instead of an expected endpoint response; the observed HTTP status does not always originate from the target system.

## 8. One Healthy Signal Does Not Prove All Are Healthy

Suppose host metrics keep updating yet logs do not arrive. This can happen because:

- Logs are not enabled or sources are unreadable.
- The logs stream uses a different endpoint or configuration.
- Proxy/firewall does not permit that route yet.
- Processing or retention policies prevent data from appearing in queries.
- Service, environment, or time filters are incorrect.

Similarly, an Agent receiving traces locally yet failing to send them out is a different error from a tracing library failing to connect to the Agent.

Track results per stream:

| Stream | Received at Agent | Sent Outbound | Queryable |
| --- | --- | --- | --- |
| Host metrics | Yes/No/Unknown | Yes/No/Unknown | Yes/No/Unknown |
| Application logs | Yes/No/Unknown | Yes/No/Unknown | Yes/No/Unknown |
| APM traces | Yes/No/Unknown | Yes/No/Unknown | Yes/No/Unknown |
| Profiles (if enabled) | Yes/No/Unknown | Yes/No/Unknown | Yes/No/Unknown |

Writing “Unknown” when evidence is lacking is better than using overall Agent status to mark “Yes” on every row.

## 9. Latency, Buffering, and Retries Under Unstable Networks

Slow proxies or transient network errors can cause data to queue, retry, or drop when limits are exceeded. Exact behavior depends on data type, component, and configuration.

Do not assume the Agent durably stores all telemetry until connectivity recovers. Know or observe:

- Whether queues are growing or shrinking.
- Retry counts and error responses.
- Dropped data due to limits if the component exposes that info.
- Latency from occurrence to queryability.
- CPU, memory, or disk usage of the sending component.

When the network recovers, old data may arrive late. Dashboards and monitors must be read with event timestamps and evaluation windows in mind. Evaluation delays can help when data regularly arrives late, but cannot recover dropped data.

## 10. Applying Network and Certificate Changes with Verification

A proxy, CA, or endpoint change can affect multiple data types at once. Maintain a small test scope and clear verification criteria.

Illustrative workflow:

1. Record source config, site, proxy path, and currently active signals.
2. Prepare the change at the right management layer: file, service environment, container, or deployment tool.
3. Identify the application method supported by the Agent and related components.
4. Test on one Agent or a small group if the system allows.
5. Check DNS, proxy/TCP hop, TLS, and submission status per stream.
6. Generate new data for critical signals.
7. Confirm data reaches the right organization with accurate timestamps and tags.
8. Expand once criteria are met; if failed, roll back configuration per procedure.

When changing CAs or proxies, plan for certificate expiration and the next rotation. A configuration that only works with an old bundle and has no owner easily turns into an outage at renewal time.

Configuration sources such as repositories, charts, or machine management tools must be updated alongside the change. Editing a file directly inside a running container can be lost when the workload is recreated.

## 11. Investigation Example: Metrics Present, Traces Missing

Suppose an Agent runs on a lab host, host metrics keep updating, yet new traces do not appear after the network switches to a mandatory proxy.

### Initial Observations

- The application has instrumentation enabled.
- The Agent's local receiver shows signs of receiving tracing data.
- Metrics continue appearing in Datadog.
- The tracing sender reports connection errors or responses from the proxy.

### Narrowing Hypotheses

Working metrics prove one specific submission path still works. They do not prove the tracing endpoint is also permitted.

The team checks the actual tracing endpoint per site and configuration, then compares it against proxy policy. If the proxy does not yet allow that target, fix the exact scope. If the error is a certificate failure, inspect the CA and TLS path of the tracing component rather than only adjusting metrics settings.

### Verification After Fixing

Generate a new test request, noting timestamp and `service`/`env`/`version`. Verify the tracing component clears related errors, then look up the trace in line with active data policies.

If the trace still does not appear, continue checking sampling, retention, queries, and time windows. Restored network connectivity is valuable progress, yet you still need to prove specific data completed the route.

## 12. Practice Exercise: Mapping and Testing Egress

In an authorized learning environment:

1. Identify the site, organization, and Agent location.
2. Pick two enabled signals, such as host metrics and application logs.
3. List required endpoints per actual deployment, without using guessed hostnames.
4. Sketch direct or proxy routes for each signal.
5. Check where proxy settings, exclusions, and credentials are supplied.
6. Identify which CA store or trust mechanism the Agent uses; if TLS inspection exists, note the relevant leg.
7. Run appropriate network/TLS checks without disabling certificate validation.
8. Generate non-sensitive data and confirm end-to-end for each signal.
9. Describe one hypothetical failure scenario and the first boundary to inspect.
10. Describe how to roll back configuration if changes cause data loss.

The output is a connection map with evidence for each hop: the Agent reaches the next hop, TLS validates cleanly, and fresh data appears in Datadog. Mastering this check lets learners isolate proxy, certificate, and endpoint issues to specific scopes rather than relying on whether a web page loads or a process is still running.