# Building a Diagnostic Tree by Symptom and Service Layer

## 1. Learning Objectives

In the **CLOUD_PROVIDERS_ALIBABA** module, learners design and operate applications on Alibaba Cloud across accounts/RAM, VPC, ECS, OSS, ApsaraDB RDS, ACK, SAE, containers, serverless, events, and monitoring. This lesson belongs to the **Troubleshooting** chapter and focuses on one overarching skill: **from an observed user symptom, pinpointing the exact service layer causing the failure using evidence and controlled tests**.

After completing this lesson, learners can:

1. Build a **decision tree** based on symptoms such as application unreachable, 502/503/504, 403, high latency, Pod not running, or Java failing to connect to the database.
2. Distinguish failures at **client/DNS/TLS/WAF**, **ALB**, **VPC/security group/route**, **ECS/ACK/SAE**, **JVM/Spring Boot**, **RDS/cache/MQ/OSS**, and **RAM/KMS permissions**.
3. Collect traces using **CloudMonitor, Simple Log Service (SLS), Application Real-Time Monitoring Service (ARMS), ActionTrail**, access logs, trace IDs, and application logs.
4. Choose **low-impact** tests to distinguish hypotheses, rather than changing configurations, restarting, or opening firewalls before knowing the cause.
5. Write a runbook with entry conditions, diagnostic branches, PASS/FAIL signals, stop conditions, mitigation options, and final evidence.
6. Walk through real-world cases on ECS, ACK, SAE, RDS, and OSS, including multi-layer combined failures.
7. Rehearse a diagnostic tree in a sandbox, record the timeline, and verify that the incident is resolved from the user's perspective.

**Rule:** a **symptom is not a root cause**. HTTP 504 can involve a slow backend, network timeout, JDBC pool exhaustion, or RDS failover. Conclude only after obtaining evidence that distinguishes these causes.

## 2. First Step: Confirm the Incident, Scope, and Impact Level

Before running commands, answer at least six questions:

1. **Who is affected?** All users, a specific network region, a tenant, an account, or an application version?
2. **What is the impact?** Unreachable, functional error, slowness, stale data, or monitoring alert only?
3. **When did it start?** Exact UTC timestamp or defined timezone, compared against the latest deploy, RAM/security group change, secret rotation, maintenance/failover, or scaling event.
4. **Where?** Alibaba Cloud account, region, AZ, VPC, ALB listener, ACK cluster/namespace, SAE app, ECS ID, and related endpoints.
5. **How is it measured?** HTTP status codes, error rate, request ID, trace ID, latency, request volume, exception messages.
6. **Is there immediate danger?** Data loss, duplicate payment transactions, information disclosure, total backend unhealthiness, or only one machine in the pool?

| Reference Severity | Signs | Response |
| --- | --- | --- |
| SEV-1 | Many production users cannot complete core business operations; severe risk of data loss/security breach | Activate incident commander, prioritize safe recovery, freeze non-emergency changes |
| SEV-2 | Significant degradation of a subset of features/tenants/regions | Trace in parallel by layer, notify stakeholders, apply controlled mitigations |
| SEV-3 | Limited incident with acceptable workaround | Investigate on schedule, monitor until verification is complete |
| Alert without impact | Dashboard anomaly with no evidence of impact | Check telemetry quality, then confirm the cause |

Severity names and response SLAs are organizational policies; the table above is illustrative only. If the issue involves sensitive data, credentials, or a security event, follow the dedicated security incident response procedure.

### 2.1. Collect Evidence Before Making Changes

A good initial description:

~~~text
Incident ID: INC-EXAMPLE-2026-0402
Time window: 2026-11-29 03:05–03:25 UTC (illustrative)
Impact: 37% requests /api/orders return HTTP 504
Scope: production / ap-southeast-1 / orders-api
Entry: api.example.test -> ALB -> ACK -> RDS MySQL
Correlation ID: req-<redacted-example>
Recent change: new version at 03:00 UTC
ALB: client status=504; upstream_status value to inspect
ACK: replicas ready count and pod events to inspect
RDS: connection count / failover event to inspect
Action: block further rollout; do not modify security group yet
~~~

Do not record plaintext passwords, AccessKeys, tokens, session cookies, payment data, or full request bodies in tickets. If evidence must be shared, use redacted logs and appropriate permission scoping.

### 2.2. Priority Order When Production Is Failing

- First, **protect data and users**: pause rollouts/migrations, avoid retrying non-idempotent writes, and block new releases.
- Next, choose the **lowest-risk approved mitigation**: shift traffic away from failing backends, roll back to a compatible artifact, rate-limit requests, or isolate the change batch.
- In parallel, preserve failure evidence before logs are lost or state changes.
- Only after stability is restored should you conduct root-cause analysis; do not mix fast recovery goals with finding a perfect root cause.

**Rollback may be unsafe** if the database schema or transactions recently changed. Check compatibility and recovery plans before reverting a release.

## 3. From Service Layers to the Cause Tree

A typical HTTPS request in a Java system:

~~~mermaid
flowchart LR
    C["Client / Browser"] --> D["DNS + TLS / CDN / WAF"]
    D --> L["ALB Listener / Rule"]
    L --> N["VPC / vSwitch / Route / SG"]
    N --> R["ECS / ACK Service / SAE"]
    R --> J["Spring Boot / JVM"]
    J --> DB["RDS / Tair / MQ / OSS"]
    J -. "Logs + traces + metrics" .-> O["SLS / ARMS / CloudMonitor"]
    L -. "Access log + metrics" .-> O
    DB -. "Service metrics / events" .-> O
    X["CI/CD + RAM + Config"] -. "Can affect multiple layers" .-> J
    X -. "Audit" .-> A["ActionTrail"]
~~~

**Not every application traverses all layers.** ECS can be connected directly behind ALB; ACK adds Service/Ingress, Pods, and CNI; SAE has a different managed runtime model. OSS can be called directly by the client using a signed URL without passing through the Java backend.

### 3.1. Symptom-to-Suspect-Layer Routing Table

| Symptom | Layer to Inspect First | Distinguishing Evidence |
| --- | --- | --- |
| `NXDOMAIN` or hostname fails to resolve | DNS, domain/record, client resolver | `dig`, `nslookup`, authoritative/recursive answers |
| TLS handshake/certificate error | Client → TLS listener/CDN/WAF | Certificate chain, hostname/SNI, expiry, TLS version |
| HTTP 401/403 | AuthN/AuthZ, WAF, ALB rule, RAM, application, OSS | Response headers, request ID, access log, and provider error code |
| HTTP 404 | ALB route, API gateway, Spring mapping, OSS object key | URL/path, Host header, upstream status |
| HTTP 502 | ALB/backend gateway/application | ALB `status` and `upstream_status`, backend connection |
| HTTP 503 | ALB throttling/no valid backend/application overload | ALB metrics, access logs, healthy targets |
| HTTP 504 | ALB→backend or backend→dependency timeout | Access log timings, traces, JDBC/network metrics |
| SSH to ECS timeout | ECS state, EIP, security group, route, OS firewall | ECS self-diagnostics, Workbench, VNC |
| Pod `Pending` | ACK scheduler, node capacity, taints/affinity, quota | Pod events `FailedScheduling`, node allocatable |
| Pod `ImagePullBackOff` | ACR URI, auth, DNS, network, secret | `kubectl describe pod` and events |
| Pod `CrashLoopBackOff` | Container startup/exit, app config, OOM | `kubectl logs --previous`, exit reason |
| JDBC `Communications link failure` | DNS, route, RDS whitelist/failover, port, pool | Endpoint resolution, TCP test, RDS events, pool metrics |
| OSS `AccessDenied` | RAM/STS/bucket policy/ACL/KMS/signature or content block | OSS error code, request ID, bucket/key/region |
| Latency rises without 5xx increase | JVM, GC, pool, DB slow query, ALB, queue | p95/p99 per service hop, CPU, heap, DB |
| Duplicate transactions | MQ redelivery, retry, idempotency/transaction | Message ID, idempotency key, outbox/consumer logs |

This table indicates the **investigation starting point**; each symptom can have multiple causes.

### 3.2. Signal Matrix Across Layers

| Layer | Key Metrics or Logs | Objects to Inspect |
| --- | --- | --- |
| Client/DNS | DNS response, timeout, SNI/certificate | Domain, resolver, DNS record |
| CDN/WAF/ALB | Request status, upstream status, request_time, target health, throttle | Listener, forwarding rule, server group |
| VPC | VPC ID, vSwitch, route, SG, NACL, DNS, NAT | ENI, security group, egress path |
| ECS | Instance status, agent, port, systemd, CPU/mem/disk | ECS instance and process |
| ACK | Pod phase, events, nodes, Service endpoints, NetworkPolicy | Cluster, namespace, workloads |
| SAE | Application/change order, deployed image, startup/health, logs | Region, namespace, app |
| Java | Stack trace, trace ID, heap, GC, thread state, Hikari pool | JVM/container |
| RDS | Connection count, CPU, slow SQL, whitelist, failover events | Instance/endpoint |
| OSS | HTTP code, OSS error code, request ID, bucket/key | Bucket, RAM role, policy |
| MQ/Tair | Backlog, throughput, timeout, redelivery, cache errors | Topic/queue, consumer group, cache |
| Control plane | RAM errors, API quota, ActionTrail event | Role, policy, API calls |

## 4. High-Level Diagnostic Tree from Symptoms

The tree below is designed to start from **one reproduced sample request** and select tests that can bisect hypotheses.

~~~mermaid
flowchart TD
    A["User reports error / red synthetic probe"] --> B{"Did request reach<br/>HTTP endpoint?"}
    B -->|"No: DNS/TCP/TLS"| C["DNS → TLS → EIP/ALB → VPC/Security group"]
    B -->|"HTTP response received"| D{"HTTP status or latency?"}
    D -->|"401/403/404"| E["Auth/WAF/Route/App/OSS: capture request ID + access log"]
    D -->|"502/503/504"| F["ALB status vs upstream_status + target health"]
    D -->|"200 but slow"| G["Break down latency per hop with ARMS/trace"]
    D -->|"App reports 5xx"| H["Java logs/stack trace + downstream metrics"]
    F --> I{"Backend healthy and listening?"}
    I -->|"No"| J["ECS/ACK/SAE status → port → readiness"]
    I -->|"Yes"| K["Trace downstream: RDS/OSS/Tair/MQ, CPU/pool"]
    H --> K
    G --> K
    E --> L["Layer-specific test, compare healthy/broken"]
    C --> L
    J --> L
    K --> L
    L --> M{"Hypothesis supported by evidence?"}
    M -->|"Not yet"| N["Measure one more distinguishing signal, avoid guessing fixes"]
    N --> L
    M -->|"Yes"| O["Approved mitigation + verify from client"]
~~~

**Some branches can run in parallel:** during a SEV-1, one person inspects ALB access logs, another checks ACK events, and another checks RDS events. However, maintain a shared incident timeline, trace ID, and account/region so you do not investigate the wrong environment.

### 4.1. Fault Bisection Rule

When `https://api.example.test/orders` returns 504, structure the tests:

1. **Does the domain resolve?** If not, isolate DNS.
2. **Does TLS to ALB succeed?** If not, isolate listener/certificate/network.
3. **Does ALB record the request?** If not, check client/CDN/WAF/rule path.
4. **Did ALB select a backend, and did the backend receive the request?** Cross-check `upstream_status`, backend logs, and trace ID.
5. **Does calling readiness directly from an allowed backend network succeed?** If not, check port/process/Pod.
6. **The app receives the request, but where is it slow?** Trace time in controller, JDBC, Redis, OSS, MQ.
7. **Is one replica failing or all replicas?** If one replica, check node/config; if all, prioritize shared dependencies/config changes.
8. **Did the error appear only after a release?** Compare version/digest, feature flags, secrets, and migrations; avoid jumping to "cloud outage".

Each test must record the **expected result if the hypothesis is true** and the **actual result**, preventing confirmation bias where you only collect logs supporting your initial guess.

## 5. Branch A: Application Unreachable from Client

### 5.1. Hostname Fails to Resolve

Symptoms: `Could not resolve host`, `NXDOMAIN`, or browser reports a DNS error.

**Inspection path:**

1. Verify the domain name is accurate, valid, and has no extraneous characters.
2. Run from the affected client and an independent test vantage point.
3. Check DNS A/AAAA/CNAME records, TTL, and whether any DNS change occurred near the incident time.
4. If using an ALB/CDN CNAME, verify the endpoint against the console and avoid pinning IPs that can change.
5. If only one network fails, check that network's resolver/cache, split-horizon DNS, or VPN.

~~~bash
# Run from a host with appropriate tools.
dig +short api.example.test
dig api.example.test CNAME
# If dig is unavailable: nslookup api.example.test
~~~

DNS returning an IP does not prove TCP/HTTPS works. If resolution is normal, move to the TCP/TLS branch.

### 5.2. DNS Works but TCP Times Out

Check:

- Does the client have a route to the endpoint, and is a firewall/proxy/egress policy blocking it?
- Is the endpoint an **Internet-facing ALB** or **internal ALB**? An internal ALB is not meant for public Internet access.
- Is the listener open on the right port, and did security group/WAF/CDN/routing change?
- Check VPC/vSwitch/route tables and EIP/NAT at required points; avoid confusing inbound and outbound paths.
- Compare a request from the client network with a request from an ECS inside the VPC to isolate the path.

~~~bash
# Example reading connection details; sends no write payload to the application.
curl -v --connect-timeout 3 --max-time 10 \
  https://api.example.test/actuator/health/readiness

# Test TCP port only; does not verify HTTP/TLS:
nc -vz -w 3 api.example.test 443
~~~

**Do not use `curl -k` as a long-term workaround** for certificate errors. If you need to isolate a TLS issue in a lab, explicitly document which test skips validation and do not use that result to certify a secure connection.

### 5.3. TLS Handshake or Certificate Failure

Separate:

- Expired certificate, missing chain, or hostname not matching SAN.
- Wrong SNI because the client calls the IP directly instead of the hostname.
- Listener TLS version/cipher suite incompatible with the client.
- Multi-tier WAF/CDN/ALB TLS termination where one tier binds the wrong certificate.
- Endpoint unreachable due to network issues, misdiagnosed as TLS.

~~~bash
# Inspect certificate/handshake only; sends no write request.
openssl s_client -connect api.example.test:443 \
  -servername api.example.test -showcerts </dev/null
~~~

Do not paste private keys or certificate bundles containing secrets into incident logs. A successful TLS handshake does not prove the application behind ALB is healthy.

### 5.4. HTTP 401/403/404: Know Who Generates the Response

HTTP 401/403 can originate from a Java JWT/auth filter, WAF, API gateway, ALB rule, OSS, or RAM. HTTP 404 can result from a wrong app URL, wrong listener route path, backend virtual host, or nonexistent object key.

**Distinguishing tests:**

- Capture status, response headers, and request ID; inspect access logs of the layer closest to the client.
- For WAF, inspect the rule ID/block event and client IP in a controlled manner.
- For the Java backend, inspect Spring Security and redacted authentication/authorization logs.
- For 404, check **Host header**, path prefix, HTTP method, and target service.
- If OSS returns an XML error, record the **OSS ErrorCode / RequestId** rather than interpreting it as a generic HTTP 403.

Do not "fix" 403 by making a bucket public, disabling the entire WAF, granting RAM administrator privileges, or disabling authentication for all requests. Identify **which layer rejected the request** first, then make the minimal change.

## 6. Branch B: ALB Returns 502, 503, or 504

### 6.1. Read Access Logs Before Deciding

For **Application Load Balancer (ALB)**, useful fields include `status` (code returned to client), `upstream_status` (backend code), upstream timing, and corresponding routing/target details if access logging is enabled. ALB documentation notes that the same HTTP code can be generated by ALB or **forwarded from the backend**.

| Symptom | Common Meaning | First Test |
| --- | --- | --- |
| `502 Bad Gateway` | ALB did not receive a valid response from backend or forwarded a backend 502 | Compare `status` and `upstream_status`, check connection/reverse proxy |
| `503 Service Unavailable` | Backend app returned 503; or ALB lacks valid backends/matching rule or is throttling | Access log, server group, QPS, and throttling indicators |
| `504 Gateway Timeout` | Backend took too long or ALB timed out connecting/waiting for upstream | `upstream_response_time`, traces, app/database timeouts |
| ALB target `Unhealthy` | Health check failed due to path, port, Host, SG/firewall, or backend overload | Health check configuration and backend probe |
| ALB target `Healthy` yet requests 5xx | Health endpoint is lighter than business logic or error is route-specific | Trace business requests and backend logs |

**Note on fail-open:** ALB documentation describes a scenario where if **all backends in a server group fail health checks**, ALB may still distribute requests to them according to the scheduling algorithm instead of dropping all traffic. Therefore, do not assume Unhealthy targets guarantee ALB sends zero requests in every state; inspect actual ALB behavior and logs. [Source: ALB health checks](https://www.alibabacloud.com/help/en/slb/application-load-balancer/alb-health-check).

### 6.2. ALB Diagnostic Tree

~~~mermaid
flowchart TD
    A["HTTP 502 / 503 / 504 at client"] --> B["Find request in ALB access log"]
    B --> C{"Has upstream_status<br/>and backend processed it?"}
    C -->|"Backend returned error"| D["Focus on Java/Nginx/Ingress and downstream"]
    C -->|"Did not reach backend / ALB timeout"| E["Listener rule, server group, health, TCP, quotas"]
    E --> F{"Target health?"}
    F -->|"Unhealthy"| G["Port, path, Host header, SG/route, load"]
    F -->|"Healthy"| H["Latency, throttling, wrong rule, intermittent connection"]
    D --> I["Trace ID → application logs → RDS/OSS/cache"]
    G --> I
    H --> I
    I --> J["Correlate with deploy time and metrics"]
~~~

Do not "blame ALB" solely because the client sees 502. You must know whether the response was generated at ALB or the backend.

### 6.3. Specific Health Check Inspection

In **ALB Console → Server Groups**, verify:

- Does the server group contain the right running ECS/IP/port?
- Does the health check use HTTP/HTTPS/TCP matching the backend listener?
- Does `Health Check Path` exist, e.g., `/actuator/health/readiness`?
- If the backend uses virtual hosts requiring a specific `Host`, does Health Check Domain match?
- Are 200/3xx responses configured as healthy?
- Do security groups and firewalls allow ALB-to-backend traffic from the **actual source addresses of the ALB instance**?
- Is the backend saturated on CPU, memory, disk I/O, or excessive `CLOSE_WAIT` sockets?

**Current note:** Upgraded ALBs can use **private Local IPs in ALB's vSwitch** as the source of backend traffic, while legacy mechanisms may use the `100.64.0.0/10` range. Do not hardcode a CIDR to open firewalls without verifying the ALB version, vSwitch, and active path. [Source: ALB health check troubleshooting](https://www.alibabacloud.com/help/en/slb/application-load-balancer/support/how-do-i-troubleshoot-health-check-errors).

To test the backend from an **allowed network source**:

~~~bash
# Test from a network able to reach backend private IP.
curl -v --connect-timeout 3 --max-time 5 \
  -H 'Host: api.example.test' \
  http://10.20.10.15:8080/actuator/health/readiness

# Check whether service is listening on app port (run on ECS).
ss -lntp | grep ':8080'
~~~

If the direct backend test FAILS, investigate app/port/network first. If the direct test PASSES yet ALB remains Unhealthy, suspect health check domain/path/method, source IP, and server group rules/ports.

Do not add HTTP 5xx to the "healthy" range to mask readiness failures. Doing so lets ALB keep sending traffic to broken instances.

### 6.4. Distinguishing 503 Caused by Throttling

A 503 can come from ALB or the application. Check `upstream_status`, QPS, response headers, and access logs. Alibaba Cloud documentation notes the `ALB-QPS-Limited:Limited` header may appear when ALB throttles traffic. If no request appears in backend logs, do not rush to tune JDBC. If upstream returns 503, inspect process/app/queue/circuit breaker rather than immediately raising ALB quotas. [Source: ALB status codes](https://www.alibabacloud.com/help/en/slb/application-load-balancer/support/alb-exception-status-code-description).

### 6.5. 504 and Time Budgets

Find **per-hop latency**:

~~~text
Client deadline
  -> DNS/TLS + ALB
  -> request to backend
  -> Java controller/service
  -> JDBC pool wait + SQL
  -> Redis/OSS/MQ or external API
  -> response back through ALB
~~~

Suppose `upstream_response_time` is near ALB's timeout, and a Java trace shows 8 seconds waiting to acquire a JDBC connection and 40 ms for the query. Then the **first suspect is pool starvation**, not slow SQL. Conversely, if the backend never received the request, check route/port/security group. Do not raise timeouts across the board before identifying the bottleneck, as that holds threads and connections longer.

## 7. Branch C: ECS Unreachable or Service Not Listening on Port

### 7.1. SSH Timeout Differs from Permission Denied

| Symptom | Cause Group | Check |
| --- | --- | --- |
| `Connection timed out` | Wrong IP/EIP, missing network path, SG, firewall, host down, SSH not listening | ECS state, self-diagnostics, security group, route |
| `Connection refused` | TCP reaches target but no listener or actively rejected | `ss -lntp`, systemd sshd, host firewall |
| `Permission denied (publickey)` | Key/user/sshd authentication | Correct account, attached keypair, key permissions, and sshd logs |
| `Host key verification failed` | Host key changed after rebuild, DNS/IP points elsewhere, MITM | Verify fingerprint from trusted source before updating known_hosts |
| ECS `Running` yet web app down | Process or app not ready; host resources exhausted | systemd, journalctl, logs, CPU/mem/disk |

Alibaba Cloud recommends **ECS Self-service Troubleshooting** and **Workbench**; when SSH cannot connect, **VNC** can be used under authorized permissions and procedures to inspect machine state. [Source: ECS SSH troubleshooting](https://www.alibabacloud.com/help/en/ecs/troubleshooting-guidelines-when-you-cannot-remotely-log-on-to-a-linux-instance-through-ssh).

### 7.2. Safe Checks from Linux ECS

~~~bash
# Run after authorized login in a lab or permitted host.
date -Is
hostname
uptime
free -h
df -h
df -i
ip route
ss -lntp
systemctl status orders-api --no-pager
journalctl -u orders-api --since '15 minutes ago' --no-pager
~~~

Note: `journalctl` may contain PII, connection strings, or internal data; do not paste it verbatim into tickets. The commands above are mostly read-only but can output sensitive details; control scope and line count.

If the service is not running, check `ExecStart`, JDK version, environment variables, secret read permissions, files/certificates, port conflicts, OOM, and startup exceptions. Do not assume a restart fixes the problem: restarting can erase in-memory evidence or cause additional downtime.

### 7.3. Network Path ECS → RDS or Internal Endpoints

A Java service may **receive HTTP requests normally yet fail to connect to RDS**. Never open port 3306 to the Internet to test. Instead, test from the authorized ECS/Pod inside the VPC.

~~~bash
# Replace values with valid endpoints in your account/lab.
getent hosts rds-example.mysql.rds.aliyuncs.com
nc -vz -w 3 rds-example.mysql.rds.aliyuncs.com 3306
ip route get 10.20.20.5
~~~

A successful `nc` proves only **TCP port reachability**, not DB user, TLS, schema, or query success. If `nc` is not installed, use an approved equivalent tool; do not install packages directly in production without a change record.

On timeout, check cross-VPC differences, route/CEN, Network ACL, SG, RDS whitelist, DNS, and endpoint (private/public). If an authentication error occurs after TCP connect, move to the database credentials/permissions branch instead of changing routes.

### 7.4. Cloud Assistant When SSH Is Unavailable

Cloud Assistant uses an agent on ECS to execute commands via console/API, useful in some cases without SSH. It is **not** always available if the host loses network connectivity, the agent is offline, or ECS fails to boot.

- Check Cloud Assistant status (Normal/Not installed/abnormal) in the console.
- Check invocation status and exit code after sending a command; request acceptance does not mean script completion.
- Run only read-only diagnostic commands with timeouts and bounded output; do not grant arbitrary root permissions to everyone.
- If the agent is unresponsive, switch to Workbench/VNC/diagnostics and approved recovery procedures.

Source: [Cloud Assistant troubleshooting](https://www.alibabacloud.com/help/en/ecs/user-guide/check-execution-results-and-troubleshoot-common-issues).

## 8. Branch D: ACK or SAE Reports Abnormal Workloads

### 8.1. ACK: Start with Pod Events

For ACK, use the **correct namespace/cluster**; prefer read-only commands and do not print Secrets:

~~~bash
kubectl -n orders-prod get deployment,pods,svc -o wide
kubectl -n orders-prod describe pod orders-api-pod-name
kubectl -n orders-prod get events --sort-by=.lastTimestamp
kubectl -n orders-prod logs orders-api-pod-name --tail=100
kubectl -n orders-prod logs orders-api-pod-name --previous --tail=100
~~~

In production, restrict RBAC to namespace read access and verify log redaction. `logs --previous` is useful when a container crashed/restarted; not every Pod has a previous container.

| Pod/Workload Symptom | Priority Signal | Cause Branch |
| --- | --- | --- |
| `Pending / FailedScheduling` | Pod Events, `describe`, node allocatable | CPU/memory, taints, node affinity, PVC, quota, pod IP |
| `ErrImagePull / ImagePullBackOff` | Events showing `denied`, DNS, registry timeout | Image URI/tag/digest, ACR auth, imagePullSecrets, network |
| `CrashLoopBackOff` | Exit code, previous logs, OOMKilled, probe | Java startup, config, secret, memory, liveness |
| `Running` yet `NotReady` | Readiness probe, logs, dependency | App not ready, RDS failover, wrong path/port |
| Pod `Ready` yet service fails | Service selectors, Endpoints/EndpointSlices, Ingress | Missing valid endpoints, route/path, port mismatch |
| Pod fails to access OSS/RDS | DNS, egress, NetworkPolicy, VPC, RAM/workload identity | Follow dependency branch by error code |
| Only one AZ fails | Node distribution, vSwitch/pod IP, AZ capacity | Node pool, topology spread, routing |

Source: [ACK Pod troubleshooting](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/pod-troubleshooting-1).

### 8.2. Tree for Non-Running Pods

~~~mermaid
flowchart TD
    A["ACK Pod not serving"] --> B{"Pod phase?"}
    B -->|"Pending"| C["Events: FailedScheduling → node/taint/quota/PVC/IP"]
    B -->|"ImagePullBackOff"| D["Events: registry DNS/TCP, ACR URI/auth/secret"]
    B -->|"CrashLoopBackOff"| E["previous logs + exit reason: JVM, OOM, probe"]
    B -->|"Running NotReady"| F["Readiness path, port, downstream"]
    B -->|"Ready yet API fails"| G["Service selector/Endpoints → Ingress/ALB → App"]
    C --> H["Controlled fix then verify"]
    D --> H
    E --> H
    F --> H
    G --> H
~~~

**Common ACR issue:** CI pushing an image successfully does not mean the Pod has permission and a network path to pull it. If events show `denied`, check `imagePullSecret` or the credential helper supported by ACK/ACR; if `no such host`, check registry hostname and DNS; if timeout, inspect route/egress. Do not make an ACR repository public just to avoid configuring credentials.

### 8.3. ACK: Service Ready Yet Client Still Fails

Four questions:

1. Does the Service `selector` match the Pod's labels?
2. Does the Service have actual `EndpointSlice`/endpoints and the right `targetPort`?
3. Has the Ingress/ALB controller reconciled the right rules/listeners/server groups?
4. Do NetworkPolicy, SG, VPC CNI, and DNS allow connections from the respective source?

~~~bash
kubectl -n orders-prod get svc orders-api -o yaml
kubectl -n orders-prod get endpointslices -l kubernetes.io/service-name=orders-api
kubectl -n orders-prod describe ingress orders-api
kubectl -n orders-prod get pods -l app=orders-api -o wide
~~~

`get svc -o yaml` may display internal metadata, endpoints, or annotations; share results carefully. Never grant `cluster-admin` to CI just because a Pod fails to connect.

### 8.4. SAE: Verify Application and Change Order

SAE is a managed application platform; do not diagnose it like an ACK cluster with full Kubernetes API access. Check:

- Exact region/namespace and application ID.
- **Change order/deployment status**: was the publish request merely accepted, or has it actually completed?
- Artifact/image URL/digest and runtime ability to pull from ACR.
- Start command/JDK/runtime/version, port/listener, env vars/secret mounts.
- Application health, instance count, logs, autoscaling, and quotas.
- VPC/vSwitch/security group connectivity to RDS/OSS/other endpoints.

**A publish API returning success does not mean the application is Ready.** Wait for deployment completion and run a smoke test through the user-facing endpoint. When using `Kubectl SAE Publish`, do not assume SAE is an ACK cluster supporting every Helm/Kubernetes operation.

## 9. Branch E: Java Fails to Connect to ApsaraDB RDS

### 9.1. Classify JDBC Errors by Stage

A "database connection failed" message can occur at DNS, TCP, TLS, authentication, or inside the connection pool. Distinguish these stages before modifying RDS whitelists or passwords.

| Signal | Suspect Stage | Distinguishing Test |
| --- | --- | --- |
| `UnknownHostException`, `Name or service not known` | Wrong DNS endpoint or resolver failure | Resolve RDS hostname from the ECS/Pod itself |
| `Connect timed out` / MySQL 2003 | TCP reachability, VPC/route/whitelist, RDS state | TCP test, VPC/private endpoint, and instance status |
| `Connection refused` | Host/port refused or wrong endpoint | RDS console, port, endpoint, and route |
| `Access denied for user` / MySQL 1045 | User, password, host grant, auth plugin | Credential version, account status, DB grants |
| Error `ip not in whitelist` | RDS whitelist or source IP mismatch | Private source IP/VPC whitelist type |
| `SSLHandshakeException` | TLS certificate/driver/SSL flags | Trust chain, JDBC TLS config, clock |
| `Communications link failure` after failover | Stale connection dropped or primary switched | RDS event, DNS, Hikari connection recreation |
| `HikariPool - Connection is not available` | Pool exhausted/leak/DB slowdown | Active/idle/pending, thread dump, RDS connections |
| Very slow SQL | Query/index/lock, DB CPU/I/O | Slow query, RDS metrics, authorized query plan |
| `Too many connections` | Max connections, app autoscale, pool leak | DB connections/max_connections, Hikari sizing |

**Do not treat every JDBC exception as proof that RDS is down.** A botched secret rotation or a Pod in a different VPC can produce symptoms resembling a backend failure.

### 9.2. RDS Connectivity Tree

~~~mermaid
flowchart TD
    A["Java JDBC failed"] --> B{"DNS resolves RDS endpoint?"}
    B -->|No| C["DNS / hostname / app config"]
    B -->|Yes| D{"TCP port to RDS reachable?"}
    D -->|No| E["VPC, route, SG, whitelist, RDS status"]
    D -->|Yes| F{"TLS/auth succeeds?"}
    F -->|No| G["Credential, user grants, TLS, secret version"]
    F -->|Yes| H{"Simple read query succeeds?"}
    H -->|No| I["DB state, locks, privileges, resource limits"]
    H -->|Yes| J["Hikari pool, concurrency, SQL, and recent deploy"]
    C --> K["Collect evidence + re-verify"]
    E --> K
    G --> K
    I --> K
    J --> K
~~~

Before acting, identify the **RDS private endpoint**, VPC/region, and account type. For private connections, ECS and RDS need a valid VPC path; two different VPCs require proper private connectivity (CEN or a service-supported option). Do not switch the application to a public RDS endpoint without security approval.

Alibaba Cloud documentation classifies connection failures by network type, VPC, whitelist, DNS, and instance state: [RDS MySQL connection troubleshooting](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/troubleshoot-failures-in-connecting-to-an-apsaradb-rds-for-mysql-instance).

### 9.3. Whitelist, Endpoint, and Secret

- Check the **actual source IP** of the ECS/Pod along the connection path, noting that NAT/proxies can alter the address.
- When using enhanced whitelists, verify the **whitelist type** matches VPC/classic network and endpoint.
- A default whitelist containing only `127.0.0.1` will block connections from other hosts.
- **Never add `0.0.0.0/0` as a quick fix in production**; grant only required CIDRs/IPs with auditability.
- **Do not pin resolved IPs** of RDS into the JDBC URL. IPs can change after migration/failover; use the managed endpoint.
- After credential rotation, verify secret version, pool connection lifetime, and DB account without logging passwords.

### 9.4. When RDS Is Normal but HikariCP Is Exhausted

Example signals:

~~~text
RDS connection count: within threshold
Hikari maximumPoolSize: 20
Hikari active: 20
Hikari idle: 0
Hikari pending: 140
Application p95: sharp spike
SQL execution: mostly under 30 ms
~~~

These figures suggest **connections held too long** or insufficient capacity for the concurrency, without yet proving a leak. Check thread dumps, transaction duration, DB lock waits, and code failing to release resources. Raising pool size immediately can exhaust RDS `max_connections` when multiple Pods scale together.

You can capture a thread dump via approved diagnostic tools; do not take large heap dumps on nearly full disks or publish dumps since they may contain sensitive data.

### 9.5. After RDS Failover

1. Check RDS events to confirm primary/secondary switchover timing and status.
2. Check DNS and endpoint from ECS/Pod; do not pin IPs.
3. Monitor JDBC exceptions, Hikari active/pending, and new connection counts.
4. Test one **read** query and one **idempotent write operation on test data**.
5. For write transactions that timed out, check whether the previous operation committed before retrying.
6. Measure SLI recovery time and client-side error counts.

**Database HA does not mean TCP/JDBC sessions remain unbroken.** Failover mechanisms can incur noticeable reconnection time.

## 10. Branch F: OSS Returns 403, 404, or Upload/Download Failures

### 10.1. Always Capture OSS ErrorCode and RequestId

HTTP status is only the outer layer. Specific OSS error codes narrow the scope:

| Signal | Suspect Branch | Check |
| --- | --- | --- |
| `AccessDenied` | RAM/STS, bucket policy, ACL, KMS, or object restriction | Principal, action, bucket/key, policy, request ID |
| `SignatureDoesNotMatch` | Signing, credential/region/headers/canonical request | SDK, signing algorithm, token, clock |
| STS token expired | Credential lifecycle | Expiration and refresh mechanism |
| `NoSuchKey` | Wrong/un-uploaded key or version | Bucket, case-sensitive key, prefix, version |
| `NoSuchBucket` | Wrong bucket, different endpoint/region | Bucket name, region, and DNS |
| `InvalidAccessKeyId` | Invalid credential ID | RAM role/STS, secret version |
| CORS browser error | Preflight Origin/Method/Header | Browser DevTools, bucket CORS |
| Upload timeout | Network, egress, multipart retry | Endpoint, client route, per-part errors |
| `5xx` | Provider/transient/network | Request ID, status page, bounded retry/backoff |

**Do not conclude every OSS 403 is missing RAM permissions.** Some `AccessDenied` responses stem from restricted objects or other factors; inspect ErrorMessage/RequestId and product documentation.

### 10.2. OSS Diagnostic Tree

~~~mermaid
flowchart TD
    A["OSS request failed"] --> B{"HTTP status + OSS ErrorCode?"}
    B -->|"403 AccessDenied"| C["Principal / RAM / bucket ACL / KMS / restriction"]
    B -->|"403 Signature..."| D["SDK signing / region / token / clock"]
    B -->|"404 NoSuchKey"| E["Bucket / key / case / object version"]
    B -->|"Browser CORS"| F["OPTIONS preflight / Origin / headers"]
    B -->|"Timeout / 5xx"| G["Network / DNS / retries / multipart"]
    C --> H["Save RequestId + time, verify identity"]
    D --> H
    E --> H
    F --> H
    G --> H
~~~

Before editing policies, identify **who sends the request**: browser downloading a presigned URL, ECS using a RAM role, ACK workload, SAE runtime, or CI/CD using STS. The entity generating a signed URL and the entity downloading the object may rely on different authentication paths.

- Endpoint/region must be right; use HTTPS.
- Object keys are case-sensitive; consider URL encoding and versioning.
- Never enable bucket `public-read` just to confirm an image loads.
- If the bucket uses SSE-KMS encryption, verify corresponding KMS permissions.
- CORS may fail only in browsers without reproducing via `curl GET`; inspect OPTIONS preflight.
- For presigned URLs, check expiry, HTTP method, and whether signed headers were altered by client/proxy.

### 10.3. Minimum OSS Evidence Bundle

~~~text
Timestamp UTC
HTTP status + OSS ErrorCode + RequestId
Bucket alias / region
PII-masked object key
Principal / role alias
SDK version / GetObject, PutObject, ListObjects...
Request source: ECS / Pod / browser
Recent RAM / bucket policy / secret / release changes
~~~

Never paste **raw presigned URLs** or Authorization headers into issue trackers because they grant temporary access to objects.

## 11. Branch G: Latency Spikes, Java Timeouts, or Duplicate Messages

### 11.1. Diagnose Latency Along the Critical Path, Not Just CPU

When p95 rises while CPU stays low, causes may include:

- Waiting on JDBC pool or query locks.
- Waiting on downstream HTTP, Redis, OSS, or MQ.
- Executor queues, disk I/O, and network retransmissions.
- GC pauses, thread contention, or memory pressure not obvious in average CPU.
- Rate limits/quotas at ALB/API or a cloud service.

Track **traffic, errors, latency, saturation** together, broken down by endpoint/tenant/zone.

| Sign | Hypothesis | Test |
| --- | --- | --- |
| High p99, low CPU, high Hikari pending | Pool wait/leak/DB | Pool metrics, thread dump, DB slow query |
| High CPU, heap near max, long GC | JVM memory | GC logs, heap/CPU metrics |
| 5xx jumps right after release | Wrong config/secret or regression | Change timeline, logs, version |
| Latency on only one external API | External dependency/egress | Span duration, network timing |
| Latency rises in a single AZ | Per-zone node/route/capacity | Per-AZ metrics, ALB target distribution |
| Queue backlog growing | Slow consumer, retries, under-scaling | Consumer lag, DLQ, throughput |
| One message creates multiple transactions | Redelivery + missing idempotency | Message ID, unique key/outbox |

### 11.2. Low-Impact Java Tools

~~~bash
# Observe process/host without altering runtime:
ps -eo pid,etime,%cpu,%mem,cmd | grep '[j]ava'
free -h
df -h
ss -s

# When JDK provides jcmd and approved:
jcmd <JAVA_PID> VM.version
# Thread dump requires impact and permission assessment:
# jcmd <JAVA_PID> Thread.print
~~~

`jcmd` may require process permissions and adds load when collecting large outputs. Never take heap dumps on hosts low on disk or publish dumps publicly: heaps can contain secrets/PII.

With Spring Boot + Micrometer/Actuator, monitor HTTP error/latency, JVM GC, thread states, Hikari active/idle/pending, thread/executor queues, downstream latency, and SQL duration.

### 11.3. Retry Storms and Non-Idempotent Transactions

If a dependency is down, aggressive retries without backoff can **multiply load on the failing service itself**. Use end-to-end deadlines, bounded retry counts, exponential backoff + jitter, circuit breakers, and bulkheads.

For **order creation or payment** requests, the database may have already committed even though the client timed out. Retry safely only with an idempotency key/unique constraint and an outcome verification mechanism. MQ often performs redelivery; consumers must handle duplicate messages. Never purge a DLQ or replay all production messages without checking side effects.

## 12. Correlation with CloudMonitor, SLS, ARMS, and ActionTrail

### 12.1. CloudMonitor: Infrastructure Layer Health

- ALB request count, error rate, latency, healthy backends, throttling.
- ECS CPU/memory/disk/network, instance state (some metrics require an agent).
- ACK Pod Ready, node/pod saturation, restarts, and autoscaler capacity.
- RDS CPU, connections, slow SQL, failover/maintenance events.
- OSS error/latency, Tair/MQ backlog, or respective service metrics.

Minute-averaged metric granularity can hide bursts lasting a few seconds; inspect access logs/traces when exact timestamps are needed.

### 12.2. SLS: Logging with `trace_id` and Indexes

An illustrative JSON application log:

~~~json
{
  "timestamp": "2026-11-29T03:12:41Z",
  "level": "ERROR",
  "service": "orders-api",
  "environment": "prod",
  "trace_id": "trace-example",
  "request_id": "request-example",
  "http_status": 504,
  "route": "/api/orders",
  "error_code": "DOWNSTREAM_TIMEOUT",
  "duration_ms": 10123
}
~~~

This format is **application-defined**, not a default Alibaba Cloud format. Never log tokens, Cookies, credentials, or sensitive request bodies.

SLS requires appropriate **indexes** for full-text/field/SQL queries. Newly created indexes typically apply only to **newly ingested logs**; historical data may require reindexing. If a query returns 0 results, verify **time range, project/Logstore, ingestion, index, and permissions** before concluding logs do not exist. [Source: SLS indexing](https://www.alibabacloud.com/help/en/sls/create-indexes).

Example SLS-style query on a Logstore with appropriate field indexes:

~~~sql
-- Conceptual example; field names depend on schema.
* | SELECT http_status, count(*) AS requests
    GROUP BY http_status
    ORDER BY requests DESC
~~~

### 12.3. ARMS/APM Breaking Down Time by Spans

A trace might look like:

~~~text
trace_id=example
ALB request:  10.4 s
  orders-api HTTP handler: 10.1 s
    validation: 50 ms
    Hikari pool acquire: 9.6 s
    SQL query: 20 ms
    serialization: 12 ms
~~~

This example demonstrates **pool wait**, not slow SQL. If trace sampling misses requests or a dependency is uninstrumented, combine logs, JDBC metrics, and controlled profiling.

### 12.4. ActionTrail and Change Correlation

When an incident appears near a change, check API/console events for security groups, ALB listeners, ECS restarts, RDS whitelists, OSS policies, RAM roles, and deployments. Correlate **timestamp + account + region + resource ID** against metrics.

An ActionTrail event near the failure time is only **correlation**, not proof of cause; confirm with config diffs and independent tests. ActionTrail does not replace application logs or traces.

### 12.5. Time Normalization

Use UTC or state timezones explicitly. Check NTP and clocks across hosts/collectors. Clock skew can cause STS expiry, signature failures, and mismatched traces/logs. Compare over identical windows with sufficient sample granularity.

## 13. Writing a Runbook with Decision Branches

A runbook should not just say "check logs and restart." It needs **entry conditions, hypotheses, tests, expected results, stop conditions, mitigation, and verification steps**. Another on-call engineer must be able to execute the same runbook and collect comparable evidence.

### 13.1. Runbook Template

~~~yaml
# PSEUDOCODE DESCRIBING WORKFLOW, NOT AN EXECUTABLE OOS TEMPLATE
name: diagnose-orders-api-504
entry_condition:
  - "HTTP 504 rate above alert threshold"
scope:
  environment: prod
  service: orders-api
  region: ap-southeast-1
safety:
  - "read-only checks first"
  - "do not print credentials or request body"
  - "no RAM/SG/whitelist changes without approval"
evidence:
  - "UTC window, request ID, trace ID, release version"
  - "ALB status, upstream_status, upstream timing"
  - "backend health, Pod events, Java logs, RDS metrics"
branches:
  - if: "request did not reach ALB"
    then: "DNS/TLS/WAF/client network tree"
  - if: "ALB could not reach backend"
    then: "listener/server group/route/security group tree"
  - if: "backend slow"
    then: "ARMS trace/Hikari/RDS dependency tree"
mitigation:
  - "approved rollback or traffic shift only after impact check"
verify:
  - "synthetic user request passes"
  - "5xx and latency return to baseline"
  - "dependency and data checks pass"
exit:
  - "incident timeline, root cause, owner, follow-up"
~~~

### 13.2. Which Actions Are Permitted During an Incident?

| Action Type | Examples | Principle |
| --- | --- | --- |
| **Read-only** | `get`, `describe`, reading logs/metrics, DNS lookup, health GET | Use read-only role; avoid collecting excessive sensitive data |
| **Low-impact diagnostics** | Controlled log increase, bounded thread dump, synthetic probe | Assess cost, performance, and retention |
| **Controlled mitigation** | Compatible artifact rollback, traffic shift, rate limit, capacity addition | Follow runbook and incident commander |
| **High-risk changes** | Modify RAM/SG/ACL, restore DB, reboot host, delete node/Pod/message | Require data assessment, rollback plan, and approval |

**Read-only does not mean zero-impact:** a huge log query can incur cost, and taking dumps can add load. Bound concurrency, timeouts, and collection volume.

### 13.3. Stop / Handoff Conditions

Stop a diagnostic branch when:

- A test **disproves** the hypothesis: switch to the right branch instead of trying to force-prove it.
- The failing layer is identified, but fixing it requires another owner's permissions or expertise.
- The next test requires an unapproved high-risk change.
- The safe time window expires; prioritize restoring service and document unknowns.
- Risk of data loss or secret exposure emerges; escalate to the specialized incident process.

Record the handoff recipient, timestamps, evidence, and tests already executed so the next team does not repeat risky experiments.

## 14. Five Cross-Layer Diagnostic Cases

### 14.1. Case A — Post-Deploy ALB 503 While Pods Remain Ready

**Symptom:** after a new deployment, `/api/orders` returns 503; Kubernetes shows three Pods `Running/Ready`.

**Reasoning tree:**

1. ALB access log contains the request, ruling out several DNS issues.
2. Inspect ALB path rule/server group; a new route might not match the URL.
3. Check whether the Service has Endpoints/EndpointSlices.
4. Compare the Service `selector` with Pod labels.
5. If endpoints are empty, there is no need to touch RDS whitelists or open Internet ports.
6. Diff before/after manifest revisions from GitOps/CI.

**Illustrative cause:** the Service selector changed to `app=orders` while Pod labels remained `app=orders-api`, leaving the Service with no endpoints. Fix via the authorized manifest/pipeline; verify EndpointSlice, healthy backends, and external requests.

### 14.2. Case B — ALB 504 While RDS Queries Are Very Fast

**Symptom:** API p95 spikes to 10 seconds with intermittent 504s, yet RDS slow query logs show almost no slow SQL.

~~~text
ALB upstream duration: high
Spring service duration: high
SQL execution: low when query runs
Hikari active: equals maximumPoolSize
Hikari pending: rising sharply
~~~

**Hypothesis:** requests are **waiting to acquire a connection from the pool** rather than experiencing slow SQL execution. Check thread dumps, transaction duration, connection leaks, Pod count, and DB max connections. Increase pool size only after proving RDS still has capacity and evaluating the impact.

### 14.3. Case C — ACK ImagePullBackOff After Green CI

CI builds and pushes to ACR successfully, yet new Pods do not start. Events report `Failed to pull image ... denied` or `lookup registry ... no such host`.

- Does the image tag/digest exist?
- `denied` points toward pull permissions/secret/credential helper.
- `no such host` points toward hostname/DNS.
- `i/o timeout` points toward route/egress.
- Are Enterprise/Personal Edition repo and pull mechanism compatible with ACK?

Fix the image URI or pull permissions within the sandbox scope; **never make the ACR repository public**. After fixing, verify Pod Ready and traffic through Service/Ingress.

### 14.4. Case D — RDS Errors After Credential Rotation

A group of new Pods returns authentication errors while old Pods continue working.

1. DNS and TCP succeed on both groups, making a general network outage unlikely.
2. The SQL error is authentication failure, not TCP timeout.
3. Compare secret versions, refresh behavior, and injection methods between new and old Pods without printing plaintext.
4. Verify DB user/privileges and whether Hikari pools are holding old connections.
5. Check the rotation mode; avoid rolling back passwords if other services already use the new secret.

Fix secret refresh/restart mechanics per runbook, test login/queries in sandbox, and monitor error rates. Do not grant DB admin rights to the app to "test."

### 14.5. Case E — OSS 403 After Updating a RAM Policy

The Java API generates a presigned URL, yet browser GET object requests receive HTTP 403.

1. Capture the OSS error code and RequestId; avoid guessing from 403 alone.
2. Identify the actors performing **PutObject**, **GetObject**, and the principal signing the URL.
3. Inspect HTTP method, URL expiry, header signing, bucket/key/region.
4. Check bucket policy, RAM, KMS, or restrictions; correlate changes via audit logs.
5. If the browser reports CORS rather than a true HTTP access error, inspect OPTIONS preflight and Origin.

Apply only the minimal approved policy/URL generator fix; never enable `public-read` ACL.

## 15. Hands-On Lab: Designing and Executing a Diagnostic Tree

### 15.1. Lab Environment

Use a **sandbox** containing no production data:

- A test ALB or HTTP endpoint routing to a Spring Boot demo on ECS/ACK depending on available resources.
- Application exposing `/actuator/health/readiness`, `/version`, and a simple read API `/api/items`.
- SLS or a logging system with `trace_id`, `request_id`, `status`, `duration_ms` fields.
- Read-only permissions for logs/metrics; config edit permissions used strictly in lab.
- Dashboard tracking success rate, p95 latency, and healthy backends.

If budget is unavailable for ACK/RDS/OSS, simulated scenarios and sample logs may be used; **explicitly document which parts were not verified on live cloud resources**.

### 15.2. Scenario 1 — Misconfigured Health Check

1. Record baseline: ALB backends healthy, `/version` and readiness return expected responses.
2. On the **lab** ALB, change the health check path to a nonexistent route; record the change ID.
3. Observe health check failures/request errors and timestamps.
4. Following Tree B: port is still listening and direct backend readiness is OK, yet ALB probe gets 404.
5. Conclude the fault is in health check configuration, not the JVM.
6. Restore the correct path, wait for health status to update, and retest from client.

Never test on a production ALB. If all backends become unhealthy, remember ALB fail-open behavior when evaluating request routing.

### 15.3. Scenario 2 — Pod Fails to Pull Image

1. In the sandbox namespace, create a demo workload using a nonexistent image tag.
2. Run `kubectl describe pod`, read Events and error codes.
3. Follow the ACK branch: image URL/tag, ACR, DNS/credentials/egress.
4. Switch back to a valid image, verify Ready and EndpointSlice.
5. Verify end-to-end if Service/Ingress is present.

Never disable production credential helpers or NetworkPolicies to induce faults.

### 15.4. Scenario 3 — Java Timeout or DB Auth Error

1. Use a sandbox DB or dependency simulating delay; never block production RDS.
2. Capture trace/request ID; inspect connection acquisition time versus SQL execution time.
3. Trigger an auth error using an invalid **test** credential without rotating real passwords.
4. Use the RDS tree to distinguish DNS/TCP issues from auth errors.
5. Restore configuration, verify health, read query, and error rate.

### 15.5. Evidence Recording Table

| Step | Hypothesis | Low-Impact Test | Expected If True | Actual Observation | Decision |
| --- | --- | --- | --- | --- | --- |
| 1 | DNS error | `dig` from client | NXDOMAIN | ... | Keep/Reject |
| 2 | ALB not reaching app | Access log + health | Empty/unhealthy upstream | ... | Keep/Reject |
| 3 | Java not ready | Internal `curl` + logs | Readiness fails | ... | Keep/Reject |
| 4 | RDS timeout | TCP + RDS event | Network/failover issue | ... | Keep/Reject |
| 5 | Fix recovered service | Synthetic GET + SLI | 2xx and p95 pass | ... | Accept |

Require **at least one hypothesis disproven by a test** to demonstrate diagnostic rigor rather than lucky guessing.

### 15.6. Acceptance Criteria

- [ ] Scope, environment, account/region/namespace, and owner are documented.
- [ ] Decision tree covers at least five layers from client to dependencies.
- [ ] Every branch specifies clear tests and PASS/FAIL criteria.
- [ ] Logs/traces/request IDs and timelines exist for each scenario.
- [ ] RAM/SG/RDS whitelists/OSS ACLs were not broadly loosened.
- [ ] Fault injection stayed strictly in sandbox, and configurations were restored afterward.
- [ ] Verified from client endpoints, not solely local processes.
- [ ] Error rate, latency, app state, and data impact were captured.
- [ ] Report includes root cause, contributing factors, and runbook improvements.
- [ ] Evidence is redacted of secrets/PII.

## 16. Mistakes That Prolong Troubleshooting

| Mistake | Why It Is Dangerous | Correct Action |
| --- | --- | --- |
| Treating a symptom as a cause | "504 means ALB is broken" | Compare upstream status and downstream traces |
| Restarting all Pods/ECS before collecting logs | Destroys evidence, increases downtime | Capture evidence first; apply intentional mitigation |
| Opening RDS whitelist to the whole Internet | Expands attack surface | Verify source IP, grant least privilege |
| Enabling OSS public ACL to fix 403 | Can expose private objects | Check ErrorCode/RequestId/principal |
| Using `curl -k` and concluding HTTPS is safe | Skips certificate validation | Fix TLS chain/SNI properly |
| Checking only average CPU | Misses pool wait, locks, GC | Inspect traces and saturation metrics |
| Ignoring ALB client vs upstream status | Investigates wrong layer | Read correlated access logs |
| Assuming Pod Running equals Ready | Ignores probes and Service endpoints | Check readiness + synthetic requests |
| Concluding logs are missing after a 0-result SLS query | Misses index/time issues | Check Logstore, ingestion, indexes |
| Immediately blaming the latest deploy | Correlation is not always causation | Run falsification tests, compare healthy vs broken |
| Increasing timeouts indefinitely | Holds threads/connections longer | Measure critical path, enforce end-to-end deadlines |
| Retrying every POST after timeout | Can create duplicate writes | Use idempotency and verify prior outcome |
| Testing APIs with an admin role | Masks permission failures and creates risk | Test with the actual runtime identity |
| Closing after localhost tests pass | DNS/ALB/client path can still fail | Run synthetic tests + verify SLOs |
| Lack of layer ownership | Causes ping-pong handoffs | Define ownership boundaries and incident timeline |

## 17. On-Call Checklist

- [ ] Incident ID, impact, SEV, UTC timestamp, and scope are accurate.
- [ ] Request ID/trace ID, app release, and recent changes are recorded.
- [ ] Reproduced from the client and an independent vantage point.
- [ ] DNS/TLS/connection issues separated from HTTP responses.
- [ ] For ALB 502/503/504, `status`, `upstream_status`, and timings compared.
- [ ] Listener/rule/server group/health path/Host/port verified.
- [ ] VPC/security group/route/RDS whitelist checked along the actual path.
- [ ] ECS/ACK/SAE instance/Pod/agent/deploy/readiness evidence gathered.
- [ ] Java logs/ARMS identify where exceptions or latency originate.
- [ ] RDS/OSS/Tair/MQ checked using exact error codes and principals.
- [ ] CloudMonitor/SLS/ActionTrail checked where relevant, with normalized timestamps.
- [ ] Hypotheses and confirming/disproving tests documented.
- [ ] No unassessed changes to permissions, networking, or data.
- [ ] Mitigation and rollback compatible with current data/schema.
- [ ] End-to-end path, error rate, latency, and business functions verified post-fix.
- [ ] Incident report includes root cause, contributing factors, and action owners.

## 18. Self-Check Questions

1. Why is HTTP 504 insufficient to conclude ALB is at fault?
2. `dig` resolves DNS, yet `curl` times out—which layers should you inspect?
3. Distinguish `status` from `upstream_status` in ALB access logs.
4. Why does backend Unhealthy not guarantee ALB sends zero requests when all backends are Unhealthy?
5. How do Pod `Pending` and `ImagePullBackOff` differ in their diagnostic branches?
6. Pod is Ready, yet the Service has no EndpointSlice: what should you inspect?
7. When ECS SSH times out, why should you not open port 22 from `0.0.0.0/0`?
8. Does a successful TCP connect to RDS prove JDBC user, TLS, and SQL work?
9. What do high Hikari pending counts with fast SQL execution suggest?
10. Why should you not pin resolved RDS IPs instead of using the endpoint?
11. What evidence besides HTTP status is needed for OSS 403?
12. Does a browser CORS error always reproduce with `curl GET`?
13. What are possible causes when an SLS query returns 0 results?
14. Why is retrying an order-creation request after a timeout without an idempotency key dangerous?
15. During a SEV-1, do you prioritize safe mitigation or finding the perfect root cause?
16. What two different types of information do ActionTrail and ARMS provide?
17. SAE publish succeeded, yet the app is not Ready: what statuses must you inspect?
18. Is a successful `curl localhost` enough to close an incident?

**Hints:** (1) 504 can come from slow app/downstream. (2) TCP/TLS/route/firewall. (3) Client response vs backend response. (4) ALB has conditional fail-open behavior. (5) Scheduling vs image pull. (6) Selector/labels/targetPort. (7) Expands attack surface; use Workbench/diagnostics and IP restrictions. (8) No. (9) Pool wait/leak/concurrency. (10) Failover changes IPs. (11) OSS ErrorCode/RequestId/role/policy/KMS/key. (12) No, inspect OPTIONS/Origin. (13) Time range/project/Logstore/index/ingestion. (14) Transaction may have already committed. (15) Safe mitigation while preserving evidence in parallel. (16) API audit events vs application traces. (17) Application/change order/health. (18) No; need client path, metrics, and smoke tests.

## 19. References

The official sources below serve as references for **products, error codes, and diagnostic paths**. APIs, features, regions, and console layouts can change, so always verify against your operating environment.

1. [ALB — Troubleshoot health check failures](https://www.alibabacloud.com/help/en/slb/application-load-balancer/support/how-do-i-troubleshoot-health-check-errors) — path, port, SG, route, and backend load.
2. [ALB — Error status codes](https://www.alibabacloud.com/help/en/slb/application-load-balancer/support/alb-exception-status-code-description) — 502/503/504, `status`, and `upstream_status`.
3. [ALB — Configure and manage health checks](https://www.alibabacloud.com/help/en/slb/application-load-balancer/alb-health-check) — thresholds, states, and fail-open.
4. [ECS — Troubleshoot SSH connection failures](https://www.alibabacloud.com/help/en/ecs/troubleshooting-guidelines-when-you-cannot-remotely-log-on-to-a-linux-instance-through-ssh) — Workbench, security group, and VNC.
5. [ECS — Cloud Assistant execution results](https://www.alibabacloud.com/help/en/ecs/user-guide/check-execution-results-and-troubleshoot-common-issues) — Agent, invocation, and errors.
6. [ACK — Troubleshoot pod issues](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/pod-troubleshooting-1) — Pending, ImagePullBackOff, and CrashLoopBackOff.
7. [ACK — Pod troubleshooting SOP](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/support/pod-troubleshooting) — Events and diagnostic branches.
8. [RDS MySQL — Troubleshoot connection failures](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/troubleshoot-failures-in-connecting-to-an-apsaradb-rds-for-mysql-instance) — VPC, whitelist, DNS.
9. [RDS — Troubleshoot instance connection issues](https://www.alibabacloud.com/help/en/rds/support/what-do-i-do-if-i-fail-to-connect-to-an-apsaradb-rds-instance) — MySQL errors and connectivity.
10. [RDS — Diagnose connection issues](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/use-the-self-service-diagnostics-feature-for-an-apsaradb-rds-for-mysql-instance) — self-service connectivity.
11. [OSS — Product documentation](https://www.alibabacloud.com/help/en/oss/) — ErrorCode, RAM/bucket policy, signature, and RequestId.
12. [SLS — Create indexes](https://www.alibabacloud.com/help/en/sls/create-indexes) — indexes and historical data.
13. [SLS — Query and analysis quick start](https://www.alibabacloud.com/help/en/sls/quick-guide-to-query-and-analysis) — index and log search.
14. [CloudMonitor](https://www.alibabacloud.com/help/en/cms/) — metrics and alerts.
15. [ARMS](https://www.alibabacloud.com/help/en/arms/) — application tracing.
16. [ActionTrail](https://www.alibabacloud.com/help/en/actiontrail/) — audit API/config changes.
17. [Kubernetes — Debug running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/) — logs/events and diagnostics.
18. [Spring Boot — Actuator endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html) — readiness, liveness, and health checks.
