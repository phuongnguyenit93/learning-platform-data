# Distinguishing Grafana Server Connections from Browser-Direct Access

## 1. Objectives and Context

In the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, learners design Grafana dashboards to query and visualize metrics, logs, and traces from **Prometheus, Loki, Tempo**, or compatible sources; using Explore, panels, variables, transformations, and cross-signal links to analyze system incidents. For dashboards to work reliably, you must first understand **who actually sends the request to the data source, which network it traverses, and which component authenticates**.

This lesson in the **Data Sources** chapter focuses on a very common misconception: **"I can open the Prometheus URL in my browser, so why does Grafana say it cannot connect?"** Those two tests may originate from different machines or network zones, using different DNS, certificates, and credentials. Passing one test does not guarantee the other will pass.

After this lesson, learners will be able to:

- Trace the query path when Grafana uses **server-side proxy/backend data sources** versus when a frontend component accesses an API **directly from the browser**.
- Explain the implications of `localhost`, internal hostnames, ports, DNS, TLS, CORS, proxies, and firewalls in each model.
- Choose the right data source URL for Grafana running on bare metal, Docker Compose, or Kubernetes.
- Read error messages from **Save & test**, Explore, panels, and the browser to determine **which side** failed to connect.
- Understand the impact on **Grafana-managed alerting**, access permissions, authentication secrets, and provisioning.

> **Version note:** Some older Grafana versions provided an **Access: Server / Browser** option in data source settings. In many modern versions and plugins, queries go through the Grafana backend/proxy and no direct Browser toggle exists. Understand the **two connection models** first; do not look for a "Browser" button if your current UI does not support it.

## 2. Who Connects to Whom?

In the typical model for Prometheus, Loki, or Tempo data sources, the browser does **not** call the data source API directly. The browser sends requests to the **Grafana server**, the Grafana server calls the data source, and returns data to the frontend. Some specialized plugins or integrations may send frontend requests directly to external endpoints, though you should not assume every data source supports that.

```mermaid
flowchart TB
    U[User browser] -->|HTTPS: load UI and send queries| G[Grafana server / backend]
    G -->|"HTTP(S): proxy or backend query"| P[Prometheus / metrics]
    G -->|"HTTP(S): proxy or backend query"| L[Loki / logs]
    G -->|"HTTP(S): proxy or backend query"| T[Tempo / traces]
    U -.->|Only with integrations supporting direct access| X[External data source API]
```

Distinguish three network paths:

1. **User → Grafana:** The browser must reach Grafana's address, often through a reverse proxy, VPN, SSO, and HTTPS.
2. **Grafana → Data source:** The Grafana process or backend/plugin component must resolve the data source hostname, connect to the right port across firewalls/network policies, and authenticate to the data source.
3. **Browser → Data source (if applicable):** The browser must reach the endpoint directly and is subject to **same-origin policy, CORS, mixed content**, trusted certificates on the user's machine, and frontend authentication mechanisms.

Important point: **Grafana does not store metrics, logs, or traces by default** and does not scrape targets on its own. For example, Prometheus collects metrics according to its own scrape config; Grafana sends queries to the Prometheus query API. The **application → observability backend** data flow is separate from the **Grafana → observability backend** flow.

## 3. Comparing Server-Side vs. Browser-Direct

| Aspect | Grafana server/backend accesses data source | Browser directly accesses data source |
| --- | --- | --- |
| Where the request to the data source originates | Grafana process, backend plugin, or corresponding backend infrastructure | Each user's browser |
| Where the data source URL is resolved | On the Grafana host/container/pod | On the user's machine |
| Network path required | Grafana server → data source | User's machine → data source |
| Internal DNS like `prometheus.monitoring.svc.cluster.local` | Works if Grafana sits in the matching network/DNS | Typically unresolvable from the Internet or hosts outside the cluster |
| `localhost` | Refers to the Grafana process's host/network namespace | Refers to the user browser's host/network namespace |
| Data source CORS | Not applicable to server-to-server HTTP under browser CORS rules | Usually mandatory when calling a cross-origin API |
| TLS/trust store | Certificates trusted in Grafana's backend environment | Certificates trusted on user's OS and browser |
| Secrets/credentials | Can be stored in server-side secure config per plugin capability | Should never place shared secrets in JavaScript or the browser |
| Grafana-managed alerting | Needs a backend-executable query path and alerting-capable plugin | A browser-only path is insufficient for backend alert evaluation |
| Consistency | Depends on stable connections between server components | May vary with VPNs, proxies, DNS, and policies on each user's machine |

Do not treat the second column as a universal switch: **direct access support and query modes depend on the specific data source plugin and Grafana version**. A dashboard can load fine in the browser while queries fail because the Grafana backend cannot reach the data source.

### 3.1. What Do Requests Seen in Developer Tools Mean?

In the browser DevTools **Network** tab, you may see requests sent to paths like `/api/ds/query` or a data source proxy endpoint on the **Grafana domain**. That proves the browser **is calling Grafana**, not that the browser is calling Prometheus/Loki/Tempo directly. Grafana may subsequently issue another request to the backend that browser DevTools cannot see.

Only when the **Request URL** actually points to the external data source's domain (and the plugin supports this mode) can you say the browser is calling directly. Check the exact **hostname and origin** of the request rather than assuming from a payload containing PromQL or an internal URL.

## 4. `localhost`: Same Word, Different Machine

`localhost`, `127.0.0.1`, and `::1` typically refer to **the execution environment initiating the connection**. With Docker/Kubernetes, each container/pod can have its own network namespace. This is the root cause of many data source configuration errors.

Suppose:

- A browser runs on an engineer's laptop.
- Grafana runs in a `grafana` container.
- Prometheus runs in a `prometheus` container on the same Docker Compose network.
- The Prometheus port is published to the host machine for debugging.

Then:

| URL | When entered from | Actual host/endpoint targeted |
| --- | --- | --- |
| `http://localhost:9090` | Browser on laptop running local Prometheus or host with published port 9090 | Port 9090 of the laptop/host where the browser runs |
| `http://localhost:9090` | Grafana container | Port 9090 **inside the Grafana container's network namespace**, not the Prometheus container |
| `http://prometheus:9090` | Grafana container on shared Compose network | Prometheus service/container resolved by Compose's internal DNS |
| `http://prometheus:9090` | Browser outside Compose network | Typically **cannot** resolve hostname `prometheus` |

**Practical takeaway:** if Grafana and Prometheus are two Compose services on the same network, the data source URL is normally **`http://prometheus:9090`** (service name and actual port), even if users visit Prometheus's UI on the host via `http://localhost:9090`.

If Grafana runs **directly on the host machine** and Prometheus publishes port 9090 on that host, `http://localhost:9090` can be right. If Grafana is in a container and the source is on the host, `host.docker.internal` may work on Docker Desktop and certain setups, **though not on all Linux setups**; verify routing and port binding specifically.

### 4.1. Docker Compose Example (for Reading Network Paths)

```yaml
services:
  grafana:
    image: grafana/grafana
    ports:
      - "3000:3000"
    # Shares default Compose network with prometheus.
  prometheus:
    image: prom/prometheus
    ports:
      - "9090:9090"  # Only needed if host must access Prometheus directly.
```

With this illustrative layout, the Prometheus data source in Grafana can use:

```text
http://prometheus:9090
```

`prometheus` is the **service name** in Compose network DNS. `9090` here is the port **inside** the service. An operational deployment still requires Prometheus config files, network permissions, volumes, lifecycle management, and proper endpoint protection; the Compose snippet only illustrates addressing, not a complete stack.

### 4.2. In Kubernetes

An in-cluster data source can be reached by Grafana via Service DNS, such as:

```text
http://prometheus.monitoring.svc.cluster.local:9090
```

This example assumes a Service named `prometheus` in the `monitoring` namespace on port 9090. **Do not guess Service names from Deployment/Pod names**: check the actual Service and port in the cluster. A Grafana running outside the cluster may not resolve or reach `svc.cluster.local` domains; in that case, another valid network path is required (private networking, gateway, managed tunnel, or controlled public service).

## 5. Why Can a URL Open in the Browser While Grafana Still Fails?

The two tests use **different starting points**:

- Entering the Prometheus/Loki URL into the **browser address bar** tests user machine → endpoint. That path may also traverse a VPN, corporate proxy, or an existing browser login session.
- Clicking **Save & test** on a data source, or running a query in **Explore** via the Grafana backend, tests Grafana → endpoint and the data source's API/credentials. Some plugins have dedicated health check endpoints; a passing test still does not guarantee every query and permission works.
- Successfully loading the **Grafana UI** only confirms browser → Grafana; it does not prove Grafana → Prometheus/Loki/Tempo works.

Concrete examples:

**Scenario A:** A browser on a laptop navigates to `http://localhost:9090` and sees the Prometheus UI. Grafana runs in a container; the data source is also set to `http://localhost:9090`. Grafana reports `connection refused` because no process inside the Grafana container listens on port 9090. Set the URL to **the Prometheus address reachable by the Grafana container**.

**Scenario B:** Grafana runs in Kubernetes, with the data source set to `http://prometheus.monitoring.svc.cluster.local:9090`. Dashboards work, yet an engineer typing that URL into a laptop browser cannot open it. This **does not prove the data source is broken**; internal cluster DNS names are not necessarily exposed to laptops.

**Scenario C:** A plugin/frontend attempts to call `https://metrics.example.internal` directly from the browser. The browser gets blocked by CORS or VPN/DNS, while the Grafana server can call the endpoint normally. Check whether the plugin supports backend proxy mode; avoid opening wildcard CORS broadly just to "fix" a misconfigured connection path.

## 6. DNS, Ports, Routing, and Firewalls: Isolating Errors by Layer

When Grafana cannot query a source, move systematically from **target address** to **API permissions** rather than changing URLs at random.

| Symptom from Grafana → data source connection | Possible cause | What to check |
| --- | --- | --- |
| `no such host` / name resolution failure | Grafana cannot resolve that DNS or hostname | Check hostname, Service/Compose network, DNS resolver **from Grafana** |
| `connection refused` | Target reached, yet no process listening on port, wrong port, or service unready | Check port, bind address, process status, and routes |
| `i/o timeout` / `context deadline exceeded` | Firewall/network policy, route, or overloaded backend | Check routing, proxy, egress, and latency from Grafana's environment |
| `401 Unauthorized` | Missing/invalid credentials, expired token | Check data source auth settings and backend permissions |
| `403 Forbidden` | Identity recognized yet lacks permission, blocked by policy, or gateway denial | Check scope/role, ACLs, and actual response |
| `404 Not Found` | Wrong API URL/path or reverse proxy missing/wrong prefix | Check base URL, reverse proxy rewrites, data source endpoint |
| `502/503/504` | Reverse proxy/gateway or upstream error, unready, or timeout | Read corresponding logs, distinguishing Grafana gateway from backend data source |
| `x509: certificate signed by unknown authority` | Grafana backend does not trust the CA signing the data source cert | Configure valid CA/trust store for backend; verify hostname and chain |
| Browser reports `CORS` or `Mixed Content` | Direct browser request blocked by browser security policy | Identify Request URL and direct path; check if backend proxy mode is usable |
| Query returns `No data` without network error | Query succeeded, yet no matching series/traces/logs | Check time range, labels, tenant, retention, scrapes, and permissions |

Error messages may be wrapped by plugins, gateways, or Grafana versions. Inspect the **HTTP response, query error, and relevant logs**, rather than relying on a single text string.

### 6.1. Testing from the Actual Request Origin

If Grafana runs in a container sharing a network with Prometheus, test readiness from **an environment sharing Grafana's network path**:

```bash
# Run in a shell/debug container on the matching network.
curl -fsS --connect-timeout 3 http://prometheus:9090/-/ready

# Check the actual Prometheus query API.
curl -fsS --get --data-urlencode 'query=up' http://prometheus:9090/api/v1/query
```

If both commands succeed on your **laptop** yet fail from Grafana's environment, troubleshoot DNS, ports, network policies, or routing **from Grafana**. The `/-/ready` path is an example for **Prometheus**; API/health endpoints for Loki, Tempo, or other data sources must be checked against their respective products and deployments.

In Kubernetes, inspect Services/ports first:

```bash
kubectl -n monitoring get svc
```

Then use appropriate permissions to run an HTTP/DNS tool inside a pod sharing Grafana's network conditions or an equivalent debug pod. Production Grafana containers may **lack curl, wget, or nslookup**; missing CLI tools do not prove the network is broken. Do not open public access or weaken firewalls just to test.

## 7. Which Side Do CORS, TLS, and Mixed Content Belong To?

### 7.1. CORS Is Strictly a Browser Rule

CORS (*Cross-Origin Resource Sharing*) governs whether the browser lets JavaScript read responses from another origin. For example, a UI at `https://grafana.example.com` calling `https://metrics.example.com` directly is **cross-origin**; the target API must return appropriate CORS headers if the plugin truly sends requests from the browser.

In the **browser → Grafana → data source** path, the browser communicates only with Grafana's origin; HTTP requests **from the Grafana backend to the data source** are not subject to browser CORS enforcement. **Adding `Access-Control-Allow-Origin: *` on Prometheus will not fix DNS failures or `connection refused` between Grafana and Prometheus.** Nor should wildcard CORS be enabled carelessly on authenticated APIs.

### 7.2. Mixed Content and HTTPS

If the Grafana web page is served over **HTTPS** and browser JavaScript tries to call an **HTTP** API directly, browsers normally block active mixed content. When requests pass through the Grafana backend, the browser sees only HTTPS to Grafana; whether the backend may use internal HTTP is a separate **internal network and security policy** decision. In production, prefer encrypting transport wherever required by security policy or crossing untrusted networks.

If a data source uses HTTPS with an internal CA certificate, the **Grafana server** must trust that CA when the backend opens connections; installing the CA on an employee's laptop will not fix trust for the Grafana backend. Conversely, when a browser opens Grafana over HTTPS, **the browser** must trust the certificate for Grafana's domain.

### 7.3. Reverse Proxies, URL Prefixes, and Corporate Proxies

A proxy/gateway may add a path prefix such as `/prometheus/`, issue redirects, require separate auth, or block certain HTTP methods. The UI URL visited in a browser **is not necessarily** the right API URL for Grafana to query. Verify the final API path and rewrite config with a sample query. If Grafana's network routes through a corporate HTTP proxy, evaluate proxy/no-proxy settings **where Grafana runs**, not from a laptop's proxy setup.

## 8. Authentication, Authorization, and Secret Storage Locations

There are at least two distinct authentication layers:

1. **User → Grafana:** Users sign in to Grafana via local accounts, SSO, or another method; dashboard/folder/data source permissions determine what they may view and query.
2. **Grafana → Data source:** The Grafana backend uses separate connection credentials such as Basic Auth, API tokens, OAuth/identity forwarding, or certificates, depending on the data source plugin and target system.

Signing in to Grafana **does not automatically** grant read permission across all Prometheus/Loki/Tempo data. Likewise, opening a data source UI in the browser via a personal cookie/VPN **does not automatically pass** that token to the Grafana server.

For backend data sources, sensitive credentials should be managed via Grafana's secrets/secure configuration mechanisms or an organization-approved secret manager. The browser may inspect **queries and returned data** via DevTools, which does not mean the browser can read configuration secrets stored server-side. For direct frontend access, **never embed admin tokens or shared keys** in JavaScript, URLs, variables, or public configs.

**Security question when choosing the access path:** Does each user need direct authorization on the data source, or does the system centralize access control at Grafana? The answer depends on the plugin, tenancy model, RBAC, and audit requirements. Do not treat proxying as complete data authorization if backend credentials are broadly shared; enforce proper access policies at each layer.

## 9. Configuring Data Sources and Provisioning Notes

In the Grafana UI, a data source administrator typically navigates to **Connections / Data sources** (menu names vary by version), selects Prometheus, Loki, Tempo, or the matching plugin, enters the URL **reachable by the Grafana backend**, sets auth/TLS, and runs **Save & test**.

For the hypothetical Docker Compose deployment in section 4, an example Prometheus data source provisioning config is:

```yaml
apiVersion: 1

datasources:
  - name: Prometheus
    type: prometheus
    uid: prometheus-main
    access: proxy
    url: http://prometheus:9090
    isDefault: true
    editable: false
```

This is an **example Grafana data source provisioning config**, not a Prometheus configuration. `access: proxy` indicates Grafana server-side access in configurations that support this field; many modern data sources use the backend by default and may not show a corresponding UI toggle. `url` must be replaced with the **actual** hostname/port from Grafana's runtime environment. `editable: false` prevents UI edits in supported configs; updates flow through the provisioning source and sync/restart per operational procedures.

For Loki and Tempo, the same principle of **addresses visible to the Grafana server** applies, though ports, URL prefixes, auth, tenant headers, and APIs differ from Prometheus. Common illustrative addresses in a Compose network are `http://loki:3100` and `http://tempo:3200`; do not use them when service names or deployment ports differ.

**Provisioning does not fix network paths:** a syntactically valid YAML with a hostname that only exists on a laptop or different network will still fail to connect. Conversely, being able to reach the data source UI does not guarantee Grafana's configured account/token has permission to query the API.

## 10. Impact on Explore, Panels, Variables, and Alerting

The same data source can be used across multiple features:

| Feature | Query or action | Connection path implication |
| --- | --- | --- |
| **Explore** | Test PromQL, LogQL, TraceQL, or inspect source data | Requests normally go through Grafana/backend plugin; inspect query errors per data source |
| **Panel** | Render time series, logs, tables, traces, or other visualizations | Panels can be empty when backend queries fail even if dashboard UI loads |
| **Dashboard variables** | Query lists of labels/jobs/services or filter values | Variable queries still require network reachability and API read permissions |
| **Transformations** | Transform results after querying | Cannot fix DNS, timeout, or 401 errors at the data source |
| **Data links/trace correlations** | Jump from metrics to logs/traces while keeping time and context | Links may open UI, yet target queries still need network permissions and existing data |
| **Grafana-managed alerting** | Evaluate expressions on the backend on schedule, even with no open dashboard | Needs backend alert evaluation support and reachable data source; a browser-only path is insufficient |

Note: a data source working in Explore **does not automatically prove** all alerting modes are supported. Some plugins/query types and alerting features have distinct limitations; check the specific data source's backend query and alert support.

Four practical cases to avoid confusion:

- **Panel shows "No data":** this may be a query returning nothing for the time range/labels, not necessarily a network error. Test a concise query in Explore and read specific messages.
- **Empty variables:** if a variable query fails with 403 or lacks permission to read label metadata, dependent panels may appear empty. Check both the variable and the panels.
- **Changing visualization:** switching from Time series to Stat does not make a connection error disappear; fix the query source first.
- **Alerts fail to evaluate:** if a plugin only queries from the browser or the backend lacks a route to the data source, Grafana-managed alerting cannot rely on a user opening the UI to complete scheduled evaluations.

## 11. Step-by-Step Troubleshooting Workflow

Apply this workflow whenever **Data source test**, Explore, or panels report connection errors.

```mermaid
flowchart TD
    A[Explore/panel or Save & test error] --> B[Check Request URL and error type]
    B --> C{Direct browser request to data source?}
    C -->|Yes| D[Check browser-side DNS/VPN/CORS/TLS and plugin capability]
    C -->|No, via Grafana| E[Check URL and network from Grafana backend]
    E --> F{DNS and TCP to port working?}
    F -->|No| G[Fix hostname/port/routing/firewall]
    F -->|Yes| H[Check TLS, auth, API path, permissions, and query]
    D --> I[Retry query in Explore]
    G --> I
    H --> I
    I --> J{Query returns expected data?}
    J -->|No| K[Check time range, labels, tenant, retention, and instrumentation]
    J -->|Yes| L[Check panels, variables, and alerts]
```

### Step 1. Identify Where It Fails

Record the data source, non-secret URL, where the error occurs (Save & test/Explore/panel/alert), timestamp, and HTTP status/error type. Avoid sharing tokens, cookies, authorization headers, or URLs containing passwords in tickets and screenshots.

### Step 2. Identify the Request Path

Inspect browser Network tools: does the request go to the **Grafana origin** or the data source domain? If to Grafana, inspect backend logs and connectivity from Grafana's runtime next. Do not run `curl` on a laptop and conclude the Grafana container can connect.

### Step 3. Check the URL by Deployment

- **Grafana on host:** use an address reachable from the host, which may be loopback if the data source truly resides on the same host.
- **Grafana in Docker Compose:** use service DNS and container ports on the shared network.
- **Grafana in Kubernetes:** use the right Service, namespace, port, and network policies; verify from Grafana's runtime.
- **Grafana Cloud/hosted:** private data sources need a service-supported private connection option or proper gateway/network route; do not assume internal laptop/cluster hostnames are automatically reachable from the cloud.

### Step 4. Verify API and Authentication

Once DNS/TCP succeed, verify TLS, base path, HTTP method, token/tenant headers, and query permissions. Distinguish successfully reaching an HTML web page from successfully calling the **query API**. For Prometheus, check `/api/v1/query` and `up` if appropriate; for Loki/Tempo, use their corresponding query APIs.

### Step 5. Verify Data Semantics

Even when requests succeed, data may be absent due to time range selection, wrong labels, unscraped targets, log retention, trace sampling, different tenants, or overly narrow queries. Return to Explore to compare a minimal query against the panel query.

### Step 6. Verify Across the Full Chain

After fixing the root cause, run **Save & test** if available, query in **Explore**, observe panels over an appropriate window, check dependent variables, and verify alerting workflows if present. Avoid marking "fixed" after merely opening the Grafana UI or a readiness endpoint on a laptop.

## 12. Case Study: Prometheus Connection Issue in Docker

A development team runs a Grafana dashboard at `http://localhost:3000` on their host machine. Within the same Compose project, Grafana and Prometheus are separate services. An engineer opens `http://localhost:9090` from the browser and sees Prometheus working fine. Yet in Grafana, the Prometheus data source is also set to `http://localhost:9090`, and panels report connection errors.

**Request-path analysis:**

1. Browser → `localhost:3000`: connects to Grafana's published port on the host—succeeds.
2. Browser → `localhost:9090`: connects to Prometheus's published port on the host—succeeds.
3. Grafana container → `localhost:9090`: points to **the Grafana container itself**, not the Prometheus service; fails if nothing listens on that port inside the container.
4. Grafana container → `prometheus:9090`: uses Compose DNS and the Prometheus service's internal port; this is the right target **if both services share a network**.

Change the data source URL to `http://prometheus:9090`, verify DNS and API reachability from Grafana's network, then test `up` in Explore. If the query returns data, check the dashboard and variables. You **do not** need the hostname `prometheus` to resolve in the laptop browser for the dashboard to work via the backend path.

Conversely, if the team moves Grafana to another host outside the Compose network, `prometheus:9090` may no longer be valid: a new connection must be designed based on the network between both systems. A valid data source URL is **the address reachable from where the requester runs**, not the most convenient URL to type on a user's machine.

## 13. Self-Check Exercise

Build a table for the deployment you are studying, filling in **where the browser runs, Grafana server, data source, query URL, DNS, and access policy**. Then answer the following:

1. If the browser reaches `http://localhost:9090` while Grafana in a container cannot, which namespace/hostname should you inspect first?
2. In DevTools, a request goes to `https://grafana.example.com/api/ds/query`. Can you conclude the browser calls Prometheus directly? Why?
3. The dashboard opens, yet a panel says `x509: certificate signed by unknown authority`. Where must the trust store be inspected if queries go through the Grafana backend?
4. A browser gets a CORS error when directly calling a cross-origin API. Will enabling CORS on the data source fix `connection refused` between the Grafana server and the data source?
5. Why might a data source reachable only via browser JavaScript be unsuitable for Grafana-managed alerting?
6. After fixing connectivity, what steps verify that the data source not only has network reachability but also returns valid data for panels?

**Completion checklist:** draw the browser → Grafana → data source diagram, explain the two distinct meanings of `localhost`, pinpoint where at least one DNS/TCP/TLS/CORS/auth error arises, verify a real query in Explore, and distinguish connection errors from **No data**. Once you can perform these steps, you have a solid foundation for configuring Prometheus, Loki, and Tempo data sources safely and troubleshooting dashboards methodically.
