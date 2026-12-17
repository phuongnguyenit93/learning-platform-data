# Load Balancing, Long-Lived gRPC Connections, and Actual Request Distribution

Jaeger v2 can run multiple replicas to ingest OTLP and write traces to shared storage. When scaling horizontally, simply adding Pods does not guarantee requests are distributed evenly. OTLP gRPC typically runs over HTTP/2 with long-lived channels and TCP connections. A TCP-layer load balancer usually selects a backend when the connection is opened; subsequent RPCs keep flowing over that same connection. As a result, a single application sending high trace volume over one channel can concentrate most of the load onto one Collector Pod, even when the Service has many healthy endpoints.

To distribute load properly, distinguish between **connection balancing**, **RPC balancing**, and **Trace-ID-based routing**. These three mechanisms solve different problems:

- Connection balancing distributes new TCP connections across backends.
- RPC balancing distributes individual gRPC calls across multiple backends even when clients hold long-lived channels.
- Trace-ID-based routing sends spans belonging to the same trace to the same backend when the pipeline must process a trace coherently, such as tail sampling.

This article focuses on selecting the right mechanism, measuring actual load distribution, and operating multiple Jaeger/Collector replicas in Kubernetes.

## The OTLP gRPC Path and Why Load Can Become Skewed

Applications instrumented with the OpenTelemetry SDK typically send spans to the OTLP receiver over gRPC port 4317 or HTTP/protobuf port 4318. With gRPC, a client usually creates one channel and reuses the HTTP/2 connection across many exports.

The standard OTLP Trace Export RPC is a unary RPC: one request carries one batch of spans and receives one response. However, many unary RPCs can be multiplexed over the same HTTP/2 connection. A TCP connection can stay alive for minutes or hours, so the backend picked when opening the connection continues receiving batches for a long time.

~~~mermaid
flowchart LR
    A["Application A<br/>gRPC channel 1"] --> LB["Kubernetes Service<br/>TCP load balancing"]
    B["Application B<br/>gRPC channel 2"] --> LB
    C["Application C<br/>gRPC channel 3"] --> LB
    LB --> P1["Collector Pod 1"]
    LB --> P2["Collector Pod 2"]
    LB --> P3["Collector Pod 3"]
~~~

The diagram only illustrates backend selection when connections are established. If Application A sends 70% of total spans over one channel, all traffic on that channel may concentrate on a single Pod. The other two Pods may still receive little traffic despite an equal number of endpoints.

### A Connection Is Not a Request

| Object | Meaning | What a load balancer can distribute |
| --- | --- | --- |
| TCP connection | Long-lived transport channel between client and server | L4 load balancers usually pick a backend when the connection opens |
| HTTP/2 stream | RPC stream inside an HTTP/2 connection | L4 does not inspect streams to re-pick a backend |
| gRPC RPC | One method invocation, such as OTLP Export | gRPC-aware L7 proxies can balance per RPC |
| Span batch | Telemetry payload in a single Export call | Spans/bytes per batch can vary |
| Trace | Group of spans sharing a trace ID | Trace-aware routing can preserve affinity by trace ID |

Do not use connection count as a proxy for data volume. An idle connection and a connection sending thousands of batches/second have vastly different load weights.

## Load Balancing at L4 and L7

### L4: TCP Load Balancing

An L4 load balancer operates at the TCP/IP layer. It selects a backend based on source/destination addresses, hashing, or connection distribution algorithms. Once a TCP connection is established, subsequent bytes go to the same backend.

A Kubernetes ClusterIP Service typically distributes connections to endpoints via kube-proxy or the CNI data plane. With gRPC channels holding long-lived TCP connections, Pod selection mostly happens when the client opens a new connection. Adding replicas does not automatically migrate existing connections to new Pods.

L4 works well when:

- Many independent clients exist and each opens its own connection.
- Each client generates relatively uniform load.
- You want a simpler network path without a gRPC-aware proxy.
- Periodic connection recreation or a sufficiently wide connection pool is in place.

L4 easily becomes skewed when only a few clients send heavy load, each client uses a single long-lived channel, or some connections carry far more spans/second than others.

### L7: gRPC-Aware Load Balancing

An L7 load balancer understands HTTP/2 and gRPC. The proxy terminates HTTP/2 from the client, reads RPC metadata, picks an upstream per RPC, and maintains HTTP/2 connections to backends. Consequently, multiple OTLP Export calls on one client channel can be spread across different upstreams.

An L7 proxy must be configured properly for gRPC:

- Support HTTP/2 on both client and upstream sides.
- Forward gRPC paths and headers accurately.
- Use health checks suitable for gRPC services or endpoint status.
- Configure timeouts long enough for batch exports and backend responses.
- Configure idle timeouts, keepalives, and connection draining properly.
- Enforce controlled retry policies to avoid duplicates or retry storms.

L7 does not split a single in-flight RPC across multiple backends. It chooses an upstream for each new RPC. If a single RPC carries a massive batch, the entire batch still goes to one backend.

### Quick Comparison

| Mechanism | Unit of distribution | Strengths | Limitations |
| --- | --- | --- | --- |
| L4 TCP | Connection | Lightweight, simple, minimal payload processing | Long-lived HTTP/2 connections can pin load to one Pod |
| L7 gRPC proxy | RPC | Distributes multiple RPCs over a single channel | Requires an HTTP/2/gRPC-capable proxy with proper timeouts/draining |
| Client-side round robin | RPC or subchannel depending on client implementation | No central proxy needed to select per RPC | Depends on resolver, policy, and SDK configuration support |
| Trace-ID routing | Trace key | Routes spans of the same trace to one backend | Does not necessarily balance per RPC; can skew if keys are unevenly distributed |

## Client-Side Load Balancing with Multiple Addresses

Another option is making the gRPC client aware of multiple Collector addresses and selecting subchannels using a policy such as `round_robin`. When a resolver returns multiple endpoints, the client can distribute new RPCs across connections to those addresses.

In Kubernetes, a Headless Service (`clusterIP: None`) publishes Pod addresses instead of a single ClusterIP. This supplies the endpoint list to a client-side resolver; a Headless Service by itself does not perform round robin for every gRPC library.

Example Service:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: jaeger-otlp-headless
  namespace: observability
spec:
  clusterIP: None
  publishNotReadyAddresses: false
  selector:
    app: jaeger-ingest
  ports:
    - name: otlp-grpc
      port: 4317
      targetPort: 4317
      protocol: TCP
~~~

The client needs a resolver capable of reading multiple DNS addresses and configuring the appropriate policy. For example, a JSON gRPC service config can specify `round_robin`:

~~~json
{
  "loadBalancingConfig": [
    { "round_robin": {} }
  ]
}
~~~

This is a gRPC-layer service config example, not a universal OTLP environment variable. How service config and resolvers are passed depends on language, gRPC version, and exporter SDK. Some clients default to `pick_first` or another policy; check the actual implementation.

### When Using Client-Side Balancing

- Verify the resolver actually receives multiple Pod IPs.
- Verify the client is actively using `round_robin` or the intended policy.
- Measure RPCs, bytes, and spans per backend.
- Check whether the client re-resolves DNS when Pods are added or removed.
- Ensure certificate SANs are valid for the name the client verifies.
- Test behavior when an endpoint becomes unhealthy or is removed.

A Headless Service can return multiple DNS addresses, yet not all clients refresh addresses or distribute requests identically. Do not assume DNS round robin equals RPC round robin.

## Trace-Aware Routing and Trace Coherence

In some pipelines, even RPC distribution is not enough. If batches from the same trace land on different Collectors, processors that need to observe the full trace may not work properly. For instance, tail sampling needs to receive related spans of a trace to decide whether to keep or drop it based on errors, latency, or attributes appearing on different spans.

OpenTelemetry Collector Contrib includes a `loadbalancing` exporter that routes by trace ID using consistent hashing. A gateway receives OTLP and sends spans belonging to the same trace to the same backend Collector.

~~~mermaid
flowchart LR
    A["OTLP clients"] --> G["Collector gateway"]
    G --> H["Trace-ID hash"]
    H --> B1["Backend Collector 1"]
    H --> B2["Backend Collector 2"]
    H --> B3["Backend Collector 3"]
    B1 --> T["Tail sampling / processing"]
    B2 --> T
    B3 --> T
    T --> S[("Jaeger storage")]
~~~

In the diagram, spans with the same trace ID are routed to the same backend Collector. This helps when downstream processors must group spans by trace. It can also create uneven load distribution if certain traces are huge or one tenant generates heavy traffic.

Skeleton configuration example for a Collector Contrib gateway:

~~~yaml
exporters:
  loadbalancing:
    routing_key: traceID
    protocol:
      otlp:
        timeout: 5s
        tls:
          ca_file: /etc/otel/certs/backend-ca.crt
    resolver:
      dns:
        hostname: jaeger-ingest-headless.observability.svc.cluster.local
        port: 4317

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [loadbalancing]
~~~

This is an illustrative configuration for OpenTelemetry Collector Contrib with the `loadbalancing` exporter and DNS resolver. Merge it into a full configuration, verify version-accurate schemas, configure TLS/client identity, and ensure backend Collectors expose matching OTLP receivers. This component is not automatically bundled in every Jaeger v2 binary; a separate Collector Contrib gateway may be required.

### When Is Trace Affinity Needed?

| Downstream pipeline | Must same trace hit one backend? | Reason |
| --- | --- | --- |
| Tail sampling | Yes | Processor must observe the trace's spans before deciding |
| Stateful per-trace processing | Yes | State is held locally per trace ID |
| Batching then writing to shared storage | Usually not required | Storage can reassemble spans by trace ID |
| Query Service reading shared storage | No | Query reads already-stored data |
| Pure distribution to scale ingest | Depends on architecture | Must review processor and storage semantics |

Do not enable trace-ID routing solely to load-balance traffic. If one trace is enormous or hash keys skew, one backend can run hotter than others. Monitor per-backend load and verify whether stateful processing is truly required.

## Long-Lived gRPC Connections, Keepalive, and Connection Lifecycle

HTTP/2 is designed to reuse connections and multiplex many streams. This cuts handshake overhead and improves efficiency, but keeps connections alive longer than a single request lifecycle.

Settings to review:

- **Keepalive**: checks whether the peer is still alive when connections have low traffic or network paths break.
- **Idle timeout**: how long a proxy/load balancer permits an inactive connection to stay open.
- **Maximum connection age**: caps connection lifetime if supported by the proxy/server.
- **Connection draining**: allows existing connections to finish gracefully before a Pod stops.
- **Graceful shutdown**: stops accepting new RPCs, finishes active RPCs, and flushes buffered data before the process exits.

Do not set keepalive pings too aggressively. Excessively frequent pings can increase control traffic or be rejected by servers/proxies under policy limits. Client, server, and proxy keepalive parameters must be compatible.

### Pod Scale-Down and Connection Draining

When Kubernetes deletes a Pod, `EndpointSlice` updates endpoint status to stop sending new connections to that Pod. However, existing TCP connections do not automatically migrate to other Pods. If the Pod stops immediately, clients may receive gRPC errors and have to reconnect.

A safe shutdown sequence:

1. Mark the Pod ineligible for new traffic via readiness or draining mechanisms.
2. Update endpoints so load balancers stop selecting the Pod for new connections.
3. Give proxies/clients time to detect endpoint changes or close old connections.
4. Have the server send `GOAWAY` or execute graceful shutdown if supported by the stack.
5. Complete in-flight RPCs, flush batches, and process queued data.
6. Terminate the process only after the configured drain period.

Kubernetes `terminationGracePeriodSeconds` must be long enough for draining and shutdown. A `preStop` hook can coordinate with proxies or the application to start draining, but does not replace the gRPC server's graceful shutdown mechanism.

### Retries and Duplicates on Broken Connections

If a connection drops mid-Export RPC, the client may not know whether the server processed the request. Retries can resend the same batch. Therefore, the system must tolerate at-least-once semantics at some boundaries and verify how storage handles duplicate span writes.

Do not retry infinitely or all at once after an outage. Use backoff, jitter, time limits, and bounded queue capacity. Monitor failed exports, retries, queue utilization, and duplicate behavior.

## Deploying Multiple Jaeger/Collector Replicas on Kubernetes

A ClusterIP Service is commonly used for a simple ingest endpoint:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: jaeger-ingest
  namespace: observability
spec:
  type: ClusterIP
  selector:
    app: jaeger-ingest
  ports:
    - name: otlp-grpc
      port: 4317
      targetPort: 4317
      protocol: TCP
    - name: otlp-http
      port: 4318
      targetPort: 4318
      protocol: TCP
~~~

This Service gives applications a stable endpoint. It balances connections across matching Pods; with long-lived gRPC channels, RPC distribution can still skew. If per-RPC distribution is required, consider an L7 gRPC proxy or client-side balancing.

Multi-replica Deployment:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: jaeger-ingest
  namespace: observability
spec:
  replicas: 3
  selector:
    matchLabels:
      app: jaeger-ingest
  template:
    metadata:
      labels:
        app: jaeger-ingest
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: jaeger
          image: jaegertracing/jaeger:<pinned-version>
          ports:
            - name: otlp-grpc
              containerPort: 4317
            - name: otlp-http
              containerPort: 4318
          readinessProbe:
            tcpSocket:
              port: otlp-grpc
            periodSeconds: 5
          resources:
            requests:
              cpu: 500m
              memory: 512Mi
            limits:
              cpu: "2"
              memory: 2Gi
~~~

This is an illustrative skeleton, not a complete production manifest. You need to configure the Jaeger v2 pipeline, shared storage backend, security, proper probes, graceful shutdown, and a pinned image version. A TCP readiness probe only confirms the port is open; it does not prove the receiver, exporter, and storage are healthy.

When using a role-separated Jaeger v2 binary, deploy ingest and query using the component config appropriate for that version. Do not let each replica write to its own isolated in-memory storage if Query Service is expected to see all traces. Production usually requires a shared storage backend or a supported storage topology.

## Measuring Actual Request Distribution

You cannot evaluate load balancing solely by Pod count or connection count. Measure at least four groups:

1. Export RPC/request count per Pod.
2. Spans and bytes received per Pod.
3. CPU, memory, queues, and exporter latency per Pod.
4. Errors, retries, refused/dropped spans, and health status.

Useful Collector metrics often include receiver accepted/refused spans, exporter sent/failed spans, and request duration. Metric names, labels, and availability vary by Collector/Jaeger version and telemetry configuration; inspect the metrics endpoint of the actual binary before building dashboards.

### Comparing Accepted Spans Across Pods

If the receiver accepted spans metric exposes `pod` and `receiver` labels, an illustrative PromQL query is:

~~~promql
sum by (pod) (
  rate(otelcol_receiver_accepted_spans{receiver="otlp"}[5m])
)
~~~

To compare the highest Pod's span rate against the average:

~~~promql
max(
  sum by (pod) (
    rate(otelcol_receiver_accepted_spans{receiver="otlp"}[5m])
  )
)
/
avg(
  sum by (pod) (
    rate(otelcol_receiver_accepted_spans{receiver="otlp"}[5m])
  )
)
~~~

This is a simple skew metric. Values near 1 indicate relatively even span/second distribution across Pods; high values indicate one Pod receives far more spans than average. Do not rely on this ratio alone when Pods are starting up, traffic is very low, or metrics lack labels.

### Measuring Bytes and Processing Cost

Two Pods with equal span counts can still consume different resources if span payloads differ in size or complexity. Compare:

- Bytes received/exported per second.
- Average and percentile batch sizes.
- CPU usage and CPU throttling.
- Heap/RSS and GC CPU.
- Queue utilization and exporter latency.
- Concurrent RPCs and processing duration.

A Pod receiving fewer spans with huge payloads can consume more CPU/memory than a Pod receiving many small spans.

### Confirming gRPC Connection Pinning

In a staging test:

1. Run a single client with one gRPC channel.
2. Send steady traffic for several minutes through a ClusterIP Service.
3. Observe accepted spans/second on each Collector Pod.
4. Repeat with multiple independent client processes.
5. Test an L7 gRPC proxy or client-side round robin.
6. Compare skew, latency, CPU, and connection counts.

If one client/channel sends mostly to a single Pod while multiple clients spread wider, connection-level balancing is dominating the distribution.

## Choosing a Strategy by Workload

| Condition | Strategy to try first | Notes |
| --- | --- | --- |
| Many independent apps, fairly uniform load | Kubernetes ClusterIP/L4 | Measure skew before adding a proxy |
| Few clients sending heavy load over long-lived channels | L7 gRPC proxy or client-side round robin | Measure distribution by RPC/span, not connection |
| Clients can control endpoint list and gRPC policy | Client-side round robin | DNS resolver and service config must work properly |
| Tail sampling needs complete spans per trace | Trace-ID-aware load balancing | Use a gateway and consistent hashing |
| One backend Pod overloaded due to large payloads | L7/client-side balancing combined with batch limits | Balance bytes and processing cost |
| Pods frequently scale up/down | Graceful draining and resolver/health updates | Avoid pinning old connections to terminating Pods |

No single strategy fits every system. Choose based on client count, connection longevity, trace affinity needs, backend capacity, and operational ability to run a proxy.

## Diagnosing Uneven Load Distribution

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| One Pod receives most spans | Few long-lived gRPC connections or L4 pinning | Compare connection count against accepted spans/second |
| Adding replicas does not increase throughput | Existing connections do not migrate, client uses one endpoint, or storage is the bottleneck | Check RPC distribution, CPU, and exporter latency |
| Multiple Pods have connections but only one carries load | One connection carries most RPCs | Measure RPCs/bytes per Pod |
| L7 proxy balances evenly but latency rises | Upstream pool, timeouts, or proxy CPU bottleneck | Check proxy stats and upstream latency |
| Client round robin still skews load | Resolver returns one IP, policy is not applied, or DNS cache is stale | Check resolver output and gRPC channel state |
| Tail sampling misses spans | Spans of the same trace go to multiple backends | Check trace-ID routing before tail sampling |
| New Pods receive no traffic | Failing readiness, un-updated endpoints, or stale resolver cache | Check `EndpointSlice`, health, and DNS |
| Old Pods keep receiving RPCs during scale-down | Existing HTTP/2 connections not drained | Check `GOAWAY`, connection age, and termination |
| Duplicate traces after reconnect | Retries after server processed request whose response was lost | Compare trace/span IDs and storage write semantics |
| One Pod has high CPU despite similar span rate | Large payloads, different batching, or GC differences | Compare byte rate, batch size, heap, and CPU profiles |

## Deployment and Verification Workflow

A controlled rollout can follow these steps:

1. Measure baseline: accepted spans, bytes, RPC count, latency, and CPU per Pod.
2. Verify shared storage and that Query Service reads the right backend.
3. Deploy multiple replicas with readiness/liveness probes and suitable resources.
4. Route applications through the existing Service and measure skew under L4.
5. If skew is significant, test an L7 gRPC proxy or client-side round robin in staging.
6. If using tail sampling, place trace-ID routing before the tail sampling processor.
7. Verify TLS/HTTP2, health checks, timeouts, retries, and graceful draining.
8. Generate load with one heavy client and many small clients to mimic production.
9. Scale Pods up/down while traffic is running; confirm no unacceptable data loss gaps.
10. Compare latency, error rates, accepted/exported spans, queues, and backend writes before/after.

Record resolver configuration, load balancing policy, proxy version, replica count, and measurement results so experiments are repeatable.

## Best Practices

- Distinguish connection balancing from RPC balancing when using gRPC/HTTP2.
- Do not expect an L4 Service to move RPCs on an existing long-lived connection to another Pod.
- Measure accepted spans, byte rate, and RPC latency per Pod.
- Use a gRPC-aware L7 proxy or client-side round robin when connection counts are low and load pins.
- Verify the resolver, DNS caching, and actual SDK policy instead of assuming round robin is active.
- Use trace-ID-aware routing when processors need a complete trace, especially tail sampling.
- Do not use trace-ID routing as a default load-balancing scheme unless affinity is required.
- Ensure HTTP/2/gRPC is supported on both sides of any proxy.
- Coordinate keepalive, idle timeout, max connection age, and connection draining settings.
- Give Pods enough graceful shutdown time to complete RPCs and flush data.
- Bound retries with backoff/jitter and monitor duplicates.
- Use shared storage or a supported storage topology across Jaeger replicas.
- Evaluate CPU, memory, queues, and storage latency alongside request distribution.
- Test scale up/down, endpoint failures, proxy restarts, and network interruptions in staging.

## References

- [Jaeger v2 – Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2 – Deployment](https://www.jaegertracing.io/docs/2.23/deployment/)
- [OpenTelemetry Collector Contrib – Load balancing exporter](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/exporter/loadbalancingexporter)
- [gRPC – Load Balancing](https://grpc.io/docs/guides/custom-load-balancing/)
- [gRPC – Keepalive](https://grpc.io/docs/guides/keepalive/)
- [Kubernetes – Services](https://kubernetes.io/docs/concepts/services-networking/service/)
- [Kubernetes – Headless Services](https://kubernetes.io/docs/concepts/services-networking/service/#headless-services)
- [Kubernetes – Pod termination](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/#pod-termination)
