# Diagnostic Components Like pprof or zPages and Access Restrictions

## Learning Objectives

After this lesson, learners can:

- Distinguish `pprof` and `zPages` in the OpenTelemetry Collector.
- Explain that `pprof` profiles the Collector process written in Go, not the JVM of a Java application.
- Identify operational information that may appear in profiles and diagnostic pages.
- Enable scoped extensions in Collector configuration.
- Restrict diagnostic endpoints using loopback binding, network policies, authenticating proxies, and least privilege.
- Choose temporary access via port-forward or tunnels without exposing endpoints to the internet.
- Assess overhead when collecting CPU profiles, heap profiles, or runtime traces.
- Distinguish Collector diagnostic tools from Spring Boot Actuator, JFR, and Java profiling tools.
- Establish a safe workflow for enabling, collecting, storing, and disabling diagnostic tools.

## 1. Why Does the Collector Need Dedicated Diagnostic Endpoints?

The OpenTelemetry Collector ingests telemetry from applications, processes it through processors, and exports it to backends. When a pipeline misbehaves, standard metrics and logs are sometimes insufficient to explain the cause. Operators may need to inspect internal state or analyze CPU, heap, goroutines, or execution paths of the Collector process itself.

Two extensions commonly serve this purpose:

- **`pprof`:** provides HTTP endpoints for collecting runtime profiles of the Collector process. Because the Collector is written in Go, `pprof` observes the Collector's Go runtime.
- **`zPages`:** provides internal diagnostic pages to observe service, pipeline, and component processing state supported by the extension.

These endpoints are meant for operational investigation. They are not OTLP receivers, do not replace metrics/traces/logs backends, and must never be exposed as public APIs.

A diagnostic endpoint can reveal deployment structure, component names, stack/function names, pipeline status, and runtime details. If left open to everyone, attackers can use that data to map internal architecture or load the Collector with profiling requests.

## 2. Distinguishing pprof and zPages

| Tool | Purpose | Typical Data Observed | When to Use |
|---|---|---|---|
| `pprof` | Profiling the Collector process | CPU samples, heap/allocation profiles, goroutines, and runtime traces | High CPU, rising memory, abnormal goroutines, or runtime analysis |
| `zPages` | Inspecting internal Collector state | Service/pipeline/component state and version-supported diagnostic pages | Pipeline not behaving as expected, needing live internal state during incident |
| Collector self-telemetry | Monitoring the Collector over time | Receiver/exporter metrics, queues, CPU, memory, and errors | Dashboards, alerts, and continuous monitoring |
| Backend traces/metrics/logs | Investigating system behavior | Exported telemetry stored in the backend | Analyzing requests, latency, dependencies, and business errors |

`pprof` and `zPages` supplement self-telemetry. They do not replace dashboards and alerts. Use metrics and logs to detect and isolate issues first, then open diagnostic endpoints when deeper evidence is required.

## 3. pprof Profiles the Collector Process

The OpenTelemetry Collector runs as a Go process. The `pprof` extension exposes an HTTP server providing profiles supported by the Go runtime.

Common profiles:

- **CPU profile:** samples CPU activity over a window to identify CPU-intensive functions or call paths.
- **Heap profile:** shows memory allocations and allocation sites collected by the profiler.
- **Goroutine profile:** displays goroutine stacks to spot blocked, waiting, or leaking goroutines.
- **Block profile:** helps investigate synchronization wait times when enabled and configured.
- **Mutex profile:** helps spot mutex contention when enabled and configured.
- **Runtime trace:** records scheduler, goroutine, GC, and runtime events over a profiling interval.

Profiles typically contain function names, packages, stack traces, build info, and execution structure. A heap profile is not a full dump of all object values like a JVM heap dump, yet it still reveals architecture and allocation sites. Handle profile files as internal artifacts.

### 3.1. pprof Does Not Profile the JVM

This is a critical distinction when deploying OpenTelemetry for Java/Spring Boot:

- The `pprof` extension in the Collector profiles the Collector process, which runs on Go.
- The `pprof` endpoint does not collect CPU or heap data from the Spring Boot application.
- Analyzing the JVM requires Java-specific tools such as Java Flight Recorder (JFR), JMX, thread dumps, heap dumps, or a Java profiler.
- Even if the Collector and application share a Pod, Collector profiles still describe only the Collector process unless a separate Java tool is installed and configured in the JVM.

Never use a Collector profile to conclude that the Java application's CPU or heap has no issue. Inspect the actual process consuming resources.

## 4. Common pprof Endpoints

The `pprof` extension typically serves HTTP endpoints matching Go's `pprof` interface, such as:

| Endpoint | Purpose |
|---|---|
| `/debug/pprof/` | List of supported profiles |
| `/debug/pprof/profile` | Collect CPU profile over an interval |
| `/debug/pprof/heap` | Collect heap profile |
| `/debug/pprof/goroutine` | Collect goroutine stacks |
| `/debug/pprof/block` | View block profile if enabled |
| `/debug/pprof/mutex` | View mutex profile if enabled |
| `/debug/pprof/trace` | Collect runtime trace over an interval |

Available paths and profiles depend on the Go version and Collector distribution. Verify actual endpoints on your running release instead of assuming every build includes every profile.

Collecting a CPU profile or runtime trace takes a configured duration. During that time, the Collector performs extra profiling work and builds artifacts. Do not run multiple heavy profiling sessions concurrently on an already overloaded instance.

## 5. zPages Provides Internal Visibility

`zPages` is a set of HTTP pages for observing internal Collector state. Depending on version and components, pages may display service, pipeline, extension, feature, or trace diagnostics.

`zPages` is useful when:

- The Collector is running yet a pipeline is not processing data as expected.
- You need to confirm which components were initialized.
- You need live internal state at the moment of an incident.
- You need corroborating evidence alongside Collector logs and self-telemetry.

`zPages` is not a trace backend. Data shown there has implementation-defined scope and lifetime; never treat it as complete trace storage or long-term history.

Available pages and content vary across releases. Some pages may display recent activity or component status. Review documentation and behavior for your deployed extension before granting access.

## 6. Configuring pprof and zPages in the Collector

Example enabling both extensions:

~~~yaml
extensions:
  pprof:
    endpoint: 127.0.0.1:1777

  zpages:
    endpoint: 127.0.0.1:55679

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

exporters:
  otlp/backend:
    endpoint: backend.example:4317
    tls:
      insecure: false

service:
  extensions: [pprof, zpages]
  pipelines:
    traces:
      receivers: [otlp]
      exporters: [otlp/backend]
~~~

Key points to note:

- Extensions must be declared under `extensions` and enabled in `service.extensions`.
- `pprof` commonly defaults to localhost port 1777.
- `zPages` commonly defaults to localhost port 55679.
- The example binds to `127.0.0.1` so only processes inside the same network namespace can connect directly.
- `zPages` typically ships in Collector Contrib; confirm component availability in your deployed binary.
- Extension schemas and stability levels depend on version.

Do not copy this configuration into production without verifying Collector distribution, component availability, and version-specific schema. Leaving unnecessary extensions enabled expands the attack surface.

## 7. Do Not Bind Diagnostic Endpoints to All Interfaces by Default

A configuration like the following can expose endpoints on every container interface:

~~~yaml
extensions:
  pprof:
    endpoint: 0.0.0.0:1777
  zpages:
    endpoint: 0.0.0.0:55679
~~~

Endpoints may then be reachable from other Pods or hosts depending on network policies and networking setup. If a Service, Ingress, or LoadBalancer accidentally exposes these ports, unauthorized users outside operations can reach them.

Prefer loopback binding when access is only needed from inside the Pod or through a controlled tunnel. Bind to a Pod interface only when a designed management access path exists and is restricted by network policies or a secure proxy.

Changing the port to an obscure number never replaces authentication, authorization, or network isolation.

## 8. Loopback-Only Access Pattern

Within a Kubernetes Pod, containers typically share a network namespace. A diagnostic sidecar in the same Pod can access the Collector's loopback endpoints if container/namespace design permits.

Another approach is using `port-forward` to create temporary access from an operator's workstation:

~~~bash
kubectl -n observability port-forward pod/otel-collector-0 1777:1777 55679:55679
~~~

Once `port-forward` is active:

- Access `pprof` at `localhost` port 1777 on the operator workstation.
- Access `zPages` at `localhost` port 55679 on the operator workstation.
- Only users with matching Kubernetes RBAC permissions can initiate `port-forward`.
- Terminate the `port-forward` session immediately after collecting evidence.

`port-forward` does not replace endpoint authorization by itself. Port-forward permissions must be scoped with Kubernetes RBAC, and the operator workstation must remain secured. Never share localhost URLs or profile files with unauthorized parties.

## 9. Access Through a Diagnostic Proxy

In environments requiring centralized support, you can place an administrative proxy in front of diagnostic endpoints. The proxy should enforce:

- TLS, preferably mTLS where aligned with the identity model.
- Authentication using approved administrative identities.
- Authorization by role or operations group.
- Auditing of who accessed which endpoint and when.
- Session timeouts and request rate limits.
- Routing strictly to authorized Collector instances under investigation.

Never assume Collector extensions include built-in authentication just because they use HTTP. When an extension provides no authentication, enforce network isolation or a secure proxy in front of it.

Never place `pprof`/`zPages` behind a public ingress protected only by an obscure URL or a shared query-string token.

## 10. Restricting Sources with NetworkPolicy

If endpoints must listen on a Pod interface for a diagnostic proxy to reach them, restrict ingress using Kubernetes `NetworkPolicy`.

Example allowing only proxy Pods in the `ops` namespace to access the two diagnostic ports:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: restrict-collector-diagnostics
  namespace: observability
spec:
  podSelector:
    matchLabels:
      app: otel-collector
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: ops
          podSelector:
            matchLabels:
              app: diagnostic-proxy
      ports:
        - protocol: TCP
          port: 1777
        - protocol: TCP
          port: 55679
~~~

This example assumes:

- Collector Pod labels match `podSelector`.
- The proxy runs in namespace `ops` with matching labels.
- The cluster CNI supports `NetworkPolicy`.
- Endpoints listen on an interface able to receive traffic from the proxy.

The `NetworkPolicy` above is unnecessary for endpoints bound strictly to `127.0.0.1` that cannot be reached over the Pod interface. If proxy access is required, bind to the right interface and constrain network paths with policies. Review other policies and egress traffic before deploying.

## 11. Limiting Access with Kubernetes RBAC

For the `port-forward` pattern, users need permission to port-forward to Pods. Never grant broad roles like `cluster-admin` simply to inspect profiles.

RBAC design should:

- Grant `get`/`list`/`watch` on Pods only within required operational namespaces.
- Grant `create` on subresource `pods/portforward` only when truly necessary.
- Avoid granting permissions to edit Deployments or ConfigMaps alongside diagnostic read permissions unless required by the role.
- Use dedicated groups or roles for on-call operators.
- Revoke temporary permissions after investigation ends.
- Audit access sessions via cluster audit logging.

RBAC governs who can establish tunnels through the Kubernetes API. It does not authenticate arbitrary HTTP requests if endpoints are exposed through another Service.

## 12. Bounding Profiling Resources and Duration

Profiling consumes CPU, memory, disk, and processing time. Specifically:

- CPU profiling samples over an interval and adds runtime overhead.
- Runtime traces can generate large artifacts if captured too long.
- Heap profiling gathers runtime data and can increase load.
- Goroutine profiles grow large when many goroutines exist.
- Concurrent profiling sessions can noticeably slow the Collector.

Safe procedure:

1. Start with the shortest profile that answers your question.
2. Capture on one representative instance rather than all replicas simultaneously.
3. Record timestamp, duration, and Collector load during capture.
4. Never run continuous CPU profiling like a dashboard.
5. Monitor CPU/memory before, during, and after profiling.
6. Stop profiling once sufficient evidence is gathered.
7. Store artifacts in access-restricted locations with short retention.

If the Collector is already near its memory limit or queues are full, heavy profiling can worsen the incident. In that situation, rely on self-telemetry and logs to isolate first.

## 13. Reading Profiles to Find Bottlenecks

When using `pprof`, start with a clear question:

| Symptom | Profile to Inspect | What to Look For |
|---|---|---|
| High Collector CPU | CPU profile | CPU-heavy functions, encode/decode, processors, or exporters |
| Steadily growing memory | Heap profile | Allocation sites, long-lived objects, and trend over time |
| Many waiting goroutines | Goroutine profile | Repeated stacks, channel waits, network waits, or locks |
| Lock contention | Mutex/block profile if enabled | Synchronization hotspots causing waits |
| Abnormal scheduler/GC | Runtime trace | Scheduling, GC pauses, and runtime activity over time |

A single profile is a snapshot over one interval. Comparing multiple profiles under comparable load can be more informative, while avoiding overly frequent capture or retaining excessive artifacts.

Never diagnose a memory leak from a single large heap profile. Inspect trends across multiple captures, comparable workloads, and allocation/retention data.

## 14. Reading zPages Alongside Self-Telemetry

When a pipeline malfunctions, combine multiple sources:

1. Receiver metrics show whether the Collector is receiving data.
2. Processor and exporter metrics show whether data is processed, failing to send, or queuing.
3. Collector logs explain initialization, retry, or configuration errors.
4. `zPages` offers live internal status views supported by the version.
5. `pprof` pinpoints runtime bottlenecks when CPU, memory, or goroutines look abnormal.

For example, if queues grow and exporter send failures climb, `zPages` can help confirm active component/pipeline state while `pprof` shows where the Collector spends CPU. However, diagnosing why the backend is unavailable still requires checking endpoints, DNS, TLS, credentials, and quotas.

Never use `zPages` as a historical metric store. Use a metrics backend for trends, alerts, and historical comparisons.

## 15. Distinguishing Collector pprof from JVM Tools

A Java/Spring Boot + Collector architecture involves at least two distinct processes:

~~~text
Java / Spring Boot JVM
  - JFR
  - JMX
  - thread dump
  - heap dump
  - Java profiler
          |
          | OTLP
          v
OpenTelemetry Collector (Go)
  - pprof extension
  - zPages extension
  - Collector self-telemetry
          |
          v
Telemetry backend
~~~

If JVM CPU is high while the Collector looks normal, Collector `pprof` will not explain bottlenecks in Java code. Run JFR or a Java profiler on the target JVM.

If Collector CPU is high while the JVM sends normal telemetry volume, `pprof` can help pinpoint CPU-heavy processors, exporters, or serialization paths.

When both spike together, gather separate evidence from each process and align timestamps to correlate.

## 16. Protecting Profiles and Diagnostic Pages

Diagnostic outputs must be protected as sensitive internal operational data:

- Profiles can disclose function names, packages, stacks, and processing logic.
- `zPages` can disclose service names, pipelines, components, and recent activity details.
- URLs, ports, and extension names can reveal deployment topology.
- Profile files may end up on operator workstations or in support bundles.

Controls to apply:

- Never expose `pprof`/`zPages` via public Ingress or LoadBalancers.
- Restrict network access via loopback, `NetworkPolicy`, or administrative proxies.
- Authenticate and authorize callers.
- Enforce TLS/mTLS over network transport.
- Audit sessions and profile downloads.
- Apply retention limits to artifacts and delete them once no longer needed.
- Never attach profiles to public tickets.
- Review profiles before sharing outside the organization.

If an endpoint was accidentally exposed publicly, close the access path immediately, review access logs if available, determine the exposure window, and assess whether artifacts were accessed.

## 17. Do Not Use Diagnostic Endpoints as Health Checks

`pprof` and `zPages` do not replace the Health Check extension or Kubernetes probes.

| Component | Purpose |
|---|---|
| Liveness probe | Determines whether the process needs restarting |
| Readiness probe | Determines whether the Pod should receive new traffic |
| Health Check extension | Reports health status per Collector version contract |
| `pprof` | Captures runtime profiles |
| `zPages` | Inspects internal diagnostic info |
| Self-telemetry | Tracks throughput, queues, errors, and resources over time |

Never poll `pprof` endpoints continuously for liveness. Generating profiles is expensive and does not directly measure telemetry ingest or export health.

## 18. Controlled Procedure to Enable Diagnostics

When investigating the Collector:

1. Document exact symptoms and the question to answer.
2. Inspect existing self-telemetry and logs first.
3. Decide whether `pprof` or `zPages` is needed; avoid enabling both if one suffices.
4. Confirm the extension exists in your distribution and matches your version's schema.
5. Enable the endpoint strictly on loopback or a restricted management path.
6. Confirm RBAC, `NetworkPolicy`, or proxy restricts access to authorized personnel.
7. Capture short profiles on an appropriate single instance.
8. Record timestamp, load, replica, and config during capture.
9. Analyze artifacts in a protected environment.
10. Disable temporary extensions or close temporary access tunnels when done.
11. Delete unnecessary artifacts according to retention policy.
12. Document findings and turn them into dashboards, alerts, or permanent config fixes where appropriate.

Never enable diagnostic endpoints across the entire Collector fleet just to investigate one replica. Target an instance exhibiting symptoms that yields representative evidence.

## 19. Testing Access Restrictions

Before promoting configuration to production, verify:

| Test | Expected Result |
|---|---|
| Access from same Pod or authorized management path | Connection succeeds |
| Access from a regular application Pod | Blocked unless explicitly permitted |
| Access from an unauthorized namespace | Denied by `NetworkPolicy` or proxy |
| Access from Internet/public ingress | No route to endpoint |
| User lacking `port-forward` permission | Denied by Kubernetes API |
| User lacking proxy permission | Denied by proxy and logged to audit |
| Short profile capture | Artifact created and analyzable |
| End of diagnostic session | Tunnel/proxy session closed, temporary endpoint disabled if no longer needed |

Test both allowed and denied paths. An endpoint working from an operator workstation does not prove access is properly restricted.

## 20. Common Pitfalls

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Cannot reach `pprof` | Extension not enabled or wrong port | Check `extensions` and `service.extensions` |
| `zPages` missing in binary | Distribution lacks component | Use a distribution containing the component or custom build |
| `pprof` shows high Collector CPU yet JVM is normal | Bottleneck is in Collector | Inspect CPU profile and pipeline components |
| JVM CPU is high yet Collector `pprof` is normal | Profiling the wrong process | Use JFR or a Java profiler on the JVM |
| Endpoint reachable from external network | Bound to all interfaces or Service/Ingress exposes port | Close route, bind loopback, or restrict via policy/proxy |
| Profiling slows Collector further | Profile too long or too many concurrent sessions | Shorten duration and capture on one replica only |
| Profile lacks useful data | Capture too brief or wrong profile type | Select profile per hypothesis and recapture carefully |
| `zPages` lacks expected details | Version differences or component does not emit state | Check documentation and component support |
| Profiles shared out of bounds | Artifacts lack retention/access controls | Restrict storage, auditing, and sharing workflow |
| `NetworkPolicy` fails to block traffic | CNI does not enforce policies or wrong selectors | Verify CNI support, labels, and effective policies |

## 21. Principles for Java/Spring Boot Deployments

`pprof` and `zPages` serve Collector process and pipeline diagnostics. `pprof` analyzes the Collector's Go runtime, while `zPages` provides internal views supported by the extension. They do not profile the Java application's JVM; use JFR, JMX, thread/heap dumps, or an appropriate Java profiler for the JVM.

Keep diagnostic endpoints on loopback whenever possible. When remote access is required, use `port-forward` or a diagnostic proxy enforcing TLS, authentication, authorization, and auditing; constrain sources via `NetworkPolicy` and never expose through public Ingress. Take brief profiles on the right instance, store them securely, and close access paths upon completion.

## References

- [OpenTelemetry Collector — pprof Extension](https://github.com/open-telemetry/opentelemetry-collector/tree/main/extension/pprofextension)
- [OpenTelemetry Collector Contrib — zPages Extension](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/extension/zpagesextension)
- [Go — net/http/pprof](https://pkg.go.dev/net/http/pprof)
- [Go — runtime/pprof](https://pkg.go.dev/runtime/pprof)
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/)
- [Kubernetes — RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
- [Kubernetes — Port Forwarding](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_port-forward/)
- [OpenJDK — Java Flight Recorder](https://docs.oracle.com/en/java/javase/21/jfapi/flight-recorder-api-programmers-guide.pdf)

## Conclusion

`pprof` and `zPages` are internal diagnostic tools for the OpenTelemetry Collector. `pprof` captures Go runtime profiles of the Collector, while `zPages` provides service and pipeline inspection pages depending on release capabilities. They do not replace self-telemetry, health checks, or JVM profiling tools. Enable only needed extensions, bind to loopback whenever possible, restrict remote access with RBAC, `NetworkPolicy`, or authenticating proxies, capture short profiles, and protect artifacts. Diagnostic endpoints should remain open only within the scope and timeframe required for a specific investigation.
