# Services, DNS, Ingress, and Separate Routing for OTLP and Query

In Kubernetes, Jaeger v2 typically receives traces from applications via OpenTelemetry Protocol (OTLP) and serves users via Jaeger Query/UI. These two flows differ in purpose, protocols, clients, and security requirements. OTLP is the ingestion path for SDKs or OpenTelemetry Collectors; Query is the read path for the UI, investigators, and querying tools. Designing separate Services, DNS, and Ingresses helps control who can send traces versus who can view traces, while avoiding sharing a single access policy between the ingestion endpoint and the administrative UI.

An all-in-one deployment can run the OTLP receiver and Query inside the same Pod, yet you should still create two separate Kubernetes Services: one exposing only OTLP ports and another exposing only HTTP Query. When deploying separated Collector and Query workloads, Services must select the respective Pod labels. Ingress or Gateway should only expose necessary endpoints outside the cluster; internal traffic should use ClusterIP and service DNS.

## 1. Distinguishing the Three Main Endpoints

Common ports in Jaeger v2:

| Endpoint | Common Default Port | Protocol | Typical Client | Purpose |
|---|---:|---|---|---|
| OTLP/gRPC | `4317` | gRPC over HTTP/2 | OpenTelemetry SDK/Collector | Send traces to the receiver |
| OTLP/HTTP | `4318` | HTTP | OpenTelemetry SDK/Collector | Send traces over HTTP, usually `POST /v1/traces` |
| Jaeger Query/UI | `16686` | HTTP | Browsers, API clients | Search traces, view details, and query metadata |

These are common ports in Jaeger v2 and OpenTelemetry; actual settings may vary based on your YAML configuration or deployed image. Cross-check the receiver endpoints and Query server of your exact release. A Kubernetes `containerPort` only describes a port inside the Pod; it does not automatically create a Service or expose ports outside the cluster.

Do not share a single hostname/route without distinguishing protocols. gRPC requires HTTP/2 and proper upstream configuration; OTLP/HTTP uses HTTP paths; Jaeger UI serves HTML, static assets, and the Query API. Separating hostnames—or at minimum Services/ports—makes policies much clearer.

## 2. Recommended Routing Architecture

For in-cluster applications, prefer sending OTLP via ClusterIP Service and internal DNS. Users access the UI through a dedicated hostname behind an Ingress/Gateway with TLS and authentication.

```text
Application in app namespace
          |
          | OTLP gRPC :4317 or HTTP :4318
          v
   jaeger-otlp.observability.svc
          |
          v
     Jaeger v2 receiver
          |
          v
      Trace pipeline
          |
          v
       Trace storage

User / on-call
          |
          | HTTPS :443
          v
  tracing.example.com
      Ingress/Gateway
          |
          | Internal HTTP :16686
          v
   jaeger-query.observability.svc
          |
          v
       Jaeger Query/UI
          |
          v
       Trace storage
```

In the all-in-one model, the two Services may select the same Pod while exposing only their respective ports. In the separated-role model, `jaeger-otlp` selects Collector/ingest Pods while `jaeger-query` selects Query Pods. Never use a shared selector if doing so would route traffic to Pods lacking the required receiver or Query listener.

## 3. Receivers Must Bind to Addresses Reachable from the Service

Inside a Pod, the receiver must listen on an interface reachable by traffic from the Pod network. If the OTLP configuration only binds `127.0.0.1:4317`, requests from other Pods to the ClusterIP Service will fail to connect.

Example receiver configuration in Jaeger v2 YAML:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
```

This is an illustrative receiver/pipeline snippet; pair it with a valid storage exporter and extensions for your deployment. Binding `0.0.0.0` allows the listener to accept connections on Pod interfaces. The Service still determines which clients can route to that port; binding `0.0.0.0` does not automatically expose the endpoint to the public Internet.

The Query HTTP server must also listen on an interface compatible with how the Service accesses it. Query ports and bind addresses depend on the Jaeger Query extension/server configuration in the running release. Verify the live listener via startup logs or in-Pod checks before creating the Service.

## 4. Creating Two Separate Services for OTLP and Query

For an all-in-one Pod labeled `app: jaeger`, you can create two Services with the same selector exposing different ports:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: jaeger-otlp
  namespace: observability
spec:
  type: ClusterIP
  selector:
    app: jaeger
  ports:
    - name: otlp-grpc
      port: 4317
      targetPort: 4317
      protocol: TCP
    - name: otlp-http
      port: 4318
      targetPort: 4318
      protocol: TCP
---
apiVersion: v1
kind: Service
metadata:
  name: jaeger-query
  namespace: observability
spec:
  type: ClusterIP
  selector:
    app: jaeger
  ports:
    - name: query-http
      port: 16686
      targetPort: 16686
      protocol: TCP
```

The first Service exposes only OTLP ports; the second exposes only Query HTTP. Both are `ClusterIP`, so they are routable only inside the cluster or via a gateway/Ingress able to reach them. `targetPort` must match the listener in the container. If the container uses different ports, adjust `targetPort` to match your actual configuration.

For separated-role deployments, use distinct labels such as `app: jaeger-ingest` for the OTLP Service and `app: jaeger-query` for the Query Service. Ensure selectors match only healthy Pods of the intended workload. A selector matching no Pods creates a Service without EndpointSlice endpoints; an overly broad selector can send requests to Pods that do not open the port.

## 5. Service DNS in Kubernetes

Kubernetes DNS provides stable names for Services. Within the same `observability` namespace, clients can use the short name `jaeger-otlp`. From other namespaces, use `jaeger-otlp.observability` or the full FQDN:

```text
jaeger-otlp.observability.svc.cluster.local
jaeger-query.observability.svc.cluster.local
```

Example application configuration:

```bash
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger-otlp.observability.svc.cluster.local:4318
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
```

For OTLP/gRPC, the endpoint usually points to the host and port `4317`; SDK TLS/insecure settings must match the actual Service and transport. For OTLP/HTTP, SDKs use the HTTP endpoint and send traces to `/v1/traces` per the OTLP/HTTP specification. Some SDKs take a base endpoint and append the signal path automatically; others use a separate traces endpoint variable. Read the exporter docs for your language to avoid duplicating or omitting `/v1/traces`.

Service DNS remains unchanged when Pods are replaced. Clients should never store Pod IPs, as IPs change after rollouts or reschedules. If DNS fails to resolve, check CoreDNS, namespace, Service name, and NetworkPolicy; if DNS resolves but connections time out, check EndpointSlices, port mappings, and listeners.

## 6. Using a Dedicated Ingress for Jaeger Query/UI

Jaeger UI and Query API use HTTP, so they can be exposed via an HTTP/HTTPS Ingress. A dedicated host allows deep links `/trace/<trace-id>`, `/api/*` endpoints, and static assets to route cleanly to the Query Service.

Example root-path Ingress:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: jaeger-query
  namespace: observability
spec:
  ingressClassName: nginx
  tls:
    - hosts:
        - tracing.example.com
      secretName: tracing-tls
  rules:
    - host: tracing.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: jaeger-query
                port:
                  name: query-http
```

The Ingress controller must support TLS and route to Services in the namespace per cluster configuration. The `tracing-tls` Secret must exist in the same `observability` namespace with a certificate SAN matching `tracing.example.com`. This example only illustrates routing; add authentication/authorization, rate limits, and Query protection policies before exposing publicly.

Do not create an Ingress for Query simply because applications need to send OTLP. OTLP ingestion and UI/query are separate flows. In-cluster applications should use ClusterIP DNS; only expose OTLP through a gateway/LB when external clients genuinely need to send traces.

## 7. Routing OTLP/gRPC via Ingress or Gateway

gRPC uses HTTP/2. The Ingress controller must support gRPC upstreams and be configured with the right protocol; a default HTTP route may return 502/503 or break HTTP/2 streams.

With `ingress-nginx`, gRPC upstream protocol configuration can use the annotation `nginx.ingress.kubernetes.io/backend-protocol: "GRPC"`. Example:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: jaeger-otlp-grpc
  namespace: observability
  annotations:
    nginx.ingress.kubernetes.io/backend-protocol: "GRPC"
spec:
  ingressClassName: nginx
  tls:
    - hosts:
        - otlp-grpc.example.com
      secretName: otlp-grpc-tls
  rules:
    - host: otlp-grpc.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: jaeger-otlp
                port:
                  name: otlp-grpc
```

The annotation above is specific to `ingress-nginx`, not a standard Kubernetes Ingress property, and does not apply to all controllers. For TLS from gateway to backend, `ingress-nginx` uses another protocol setting such as `GRPCS`; follow the documentation for your exact controller. Verify HTTP/2 support, TLS termination, timeouts, and gRPC status handling before using in production.

Prefer a dedicated host for gRPC like `otlp-grpc.example.com`. gRPC method paths differ from `/v1/traces` in OTLP/HTTP; use path `/` prefix to forward gRPC methods to the receiver. Do not configure REST-style path rewrites for gRPC routes.

## 8. Routing OTLP/HTTP Separately

OTLP/HTTP uses HTTP POST, usually to `/v1/traces`. You can dedicate a host `otlp-http.example.com` and forward the path to the OTLP HTTP receiver on port `4318`:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: jaeger-otlp-http
  namespace: observability
spec:
  ingressClassName: nginx
  tls:
    - hosts:
        - otlp-http.example.com
      secretName: otlp-http-tls
  rules:
    - host: otlp-http.example.com
      http:
        paths:
          - path: /v1/traces
            pathType: Prefix
            backend:
              service:
                name: jaeger-otlp
                port:
                  name: otlp-http
```

Preserve `/v1/traces` when forwarding to the receiver. If a proxy strips the prefix or rewrites it to `/`, the receiver may return 404 because the OTLP path no longer matches. Some exporters send additional signal paths such as `/v1/metrics` or `/v1/logs`; if only receiving traces, do not expose unused signal routes.

If sharing one host for both OTLP/HTTP and Query UI, configure path routing carefully and ensure no catch-all route sends `/v1/traces` to Query. Separate hosts allow independent DNS, TLS, rate limits, and authentication policies.

## 9. Do Not Mix Ingestion and Query Security Policies

The OTLP receiver ingests data from applications; Query returns trace data that may contain sensitive details. The two flows have opposite data directions and different threat models.

| Flow | Client | Recommended Controls |
|---|---|---|
| Application → OTLP | SDK/Collector | Allow only authorized workloads; TLS/mTLS or appropriate auth; rate limits and payload size caps |
| User → Query/UI | Browser/on-call/tooling | HTTPS, OIDC/session or bearer token at gateway, authorization, audit logging, and rate limits |
| Gateway → Query | Ingress controller | Network restrictions; internal TLS/mTLS as needed; route only to Query service |
| Collector → storage | Storage exporter | Dedicated backend writer credentials/permissions; never reuse UI credentials |

Never expose the OTLP receiver publicly without controls. If external clients must send traces, use a dedicated ingestion endpoint, TLS, and workload authentication; avoid exposing Query on the same host/port merely for convenience. Do not treat CORS as protection for OTLP or Query APIs; CORS only applies to browsers.

## 10. Restricting Access Paths with NetworkPolicy

Service DNS routes traffic but does not restrict which workloads can connect. Kubernetes NetworkPolicies can restrict sources reaching OTLP and Query by namespace/pod labels, provided the CNI enforces policies.

Example allowing only Pods in the `apps` namespace to access Jaeger OTLP:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-apps-to-jaeger-otlp
  namespace: observability
spec:
  podSelector:
    matchLabels:
      app: jaeger
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: apps
      ports:
        - protocol: TCP
          port: 4317
        - protocol: TCP
          port: 4318
```

This policy illustrates an all-in-one workload labeled `app: jaeger`; it allows only the `apps` namespace to reach the two OTLP ports. It does not yet allow the ingress controller to access Query port 16686, so a separate policy for Query is needed if the Pod has ingress isolation. If OTLP and Query share the same Pod labels, the policy must also allow the appropriate gateway source on the Query port while still blocking application namespaces from reaching Query.

With separated-role deployments, policy selectors should target `app: jaeger-ingest` or `app: jaeger-query` specifically. Verify namespace labels, ingress controller namespace, and CNI enforcement before applying. NetworkPolicies have no effect if the CNI does not enforce them; appropriate egress policies are also required so Query/Collector can reach storage, DNS, and dependent services.

## 11. Health Checks, Readiness, and EndpointSlice

Services only route traffic to eligible endpoints based on Pod readiness. Probes must verify the workload's actual function:

- Ingest Pods must be ready to receive OTLP and run the pipeline.
- Query Pods must be ready to serve UI/API requests and access storage per design.
- If using the Jaeger health check extension, configure probe ports/paths to match the actual endpoint.
- Do not use a TCP probe on the OTLP port to conclude the Query API works.
- Do not configure a Query HTTP probe on an ingest-only Pod that does not run a Query server.

Inspect Service endpoints:

```bash
kubectl -n observability get svc
kubectl -n observability get endpointslices
kubectl -n observability get pods -o wide --show-labels
```

If a Service has no EndpointSlice endpoints, check its selector and Pod labels. If endpoints exist but connections are refused, check container listeners, `targetPort`, and readiness. `containerPort` in the Pod spec is not strictly required for a Service to function, but declaring named ports makes `targetPort` configurations clearer and less error-prone.

## 12. Verifying Routing from Inside the Cluster

Before testing external Ingress, verify internal DNS and Services:

```bash
# Check DNS from a Pod in an application namespace
nslookup jaeger-otlp.observability.svc.cluster.local

# Check OTLP TCP ports (if the debug image has suitable tools)
nc -vz jaeger-otlp.observability.svc.cluster.local 4317
nc -vz jaeger-otlp.observability.svc.cluster.local 4318

# Check HTTP receiver/endpoint according to actual configuration
curl -v http://jaeger-otlp.observability.svc.cluster.local:4318/
```

`curl /` may return 404 even when the receiver is working, because the OTLP/HTTP trace endpoint is usually `/v1/traces` and expects a valid OTLP POST payload. This command only verifies TCP connectivity/HTTP server reachability, not full ingest functionality. Use an OpenTelemetry SDK or compatible `otel-cli`/test client to send test traces.

Test Query from the gateway or an authorized Pod:

```bash
curl -I http://jaeger-query.observability.svc.cluster.local:16686/
```

If Query is protected by auth at the gateway and the internal Service only permits gateway access, attempts from unauthorized Pods should be rejected by NetworkPolicy. Never relax policies solely to make ad-hoc debug commands succeed from arbitrary namespaces.

## 13. External DNS and Ingress

Public hostnames must resolve to the load balancer/Ingress controller address. Verify:

1. DNS A/AAAA or CNAME records point to the correct load balancer.
2. Ingress rules specify the exact host and `ingressClassName`.
3. The TLS Secret resides in the Ingress's namespace and contains a certificate with the matching SAN.
4. The backend Service exists and port names/numbers match.
5. The controller supports the required upstream protocol, especially for gRPC.
6. Firewalls/security groups allow traffic to the public listener.
7. Authentication and authorization are enforced for Query; public OTLP has a separate ingest policy.

Do not share internal hostnames like `jaeger-query.observability.svc.cluster.local` with external users. Use canonical hostnames like `tracing.example.com`. Across multiple environments, separate production/staging hostnames to minimize the risk of querying the wrong environment's data.

## 14. Timeouts and Size Limits by Protocol

OTLP and Query have different request profiles. OTLP gRPC uses HTTP/2 and can send telemetry batches; OTLP/HTTP sends payloads via POST. Query Searches can take time with wide time ranges or slow storage. Do not apply one uniform timeout across all endpoints.

| Flow | Timeouts/Limits to Consider |
|---|---|
| OTLP/gRPC | gRPC deadlines, HTTP/2 idle/stream timeouts, max message size, and SDK retries |
| OTLP/HTTP | Client timeout, proxy body size, request timeout, and retry policy |
| Query/UI | Gateway read timeout, Query/storage timeout, result size, and rate limits |
| Ingress controller | Upstream connect/read/send timeouts, request buffering, and protocol support |

If an OTLP payload exceeds the proxy limit, clients may receive HTTP 413 or connection resets even though the receiver could handle larger payloads normally. If a gRPC upstream is configured as HTTP/1.1, clients may encounter protocol errors or 502s. If Query times out, narrow the time range/result limit and inspect storage latency before globally raising timeouts.

## 15. Service Configuration When Collector and Query Are Separate Workloads

In a separated model, selectors and DNS should reflect roles:

```yaml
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
      targetPort: otlp-grpc
    - name: otlp-http
      port: 4318
      targetPort: otlp-http
---
apiVersion: v1
kind: Service
metadata:
  name: jaeger-query
  namespace: observability
spec:
  type: ClusterIP
  selector:
    app: jaeger-query
  ports:
    - name: query-http
      port: 16686
      targetPort: query-http
```

In the corresponding Pod specs, declare port names `otlp-grpc`, `otlp-http`, or `query-http` pointing to the actual listener ports. The Service DNS `jaeger-ingest.observability.svc.cluster.local` is configured for SDKs/Collectors; `jaeger-query.observability.svc.cluster.local` is configured for Ingress/Gateway.

If Collector only ingests and exports to the Jaeger storage backend, it does not need to run a Query server. If Query is a separate deployment, only the Query Service selects Query Pods. This separation lets you scale ingest with throughput and Query with user load without mixing endpoints.

## 16. Choosing ClusterIP, LoadBalancer, or NodePort

| Service Type | Scope | When to Use |
|---|---|---|
| `ClusterIP` | Cluster-internal | Default choice for OTLP and Query behind Ingress/Gateway |
| `LoadBalancer` | External/internal cloud load balancer | When a dedicated L4 endpoint is needed, e.g., OTLP gRPC from outside the cluster |
| `NodePort` | Exposes ports on nodes | Only when infrastructure architecture requires it; requires firewalls and node exposure management |

Do not switch the OTLP Service to `LoadBalancer` just for in-cluster SDKs to connect; ClusterIP DNS suffices. If public OTLP is required, consider a private/internal LoadBalancer or dedicated gateway with TLS/mTLS, authentication, IP allowlists, rate limits, and payload caps. Avoid exposing Query and OTLP on the same LoadBalancer without distinct routing and authentication policies.

## 17. Diagnosing Routing Errors

| Symptom | Possible Cause | How to Check |
|---|---|---|
| DNS `jaeger-otlp` does not resolve | Wrong namespace/Service name or CoreDNS error | `kubectl get svc`, `nslookup`, CoreDNS logs |
| DNS resolves but connection refused | Wrong `targetPort` or receiver only bound to localhost | Check Service ports, Pod listeners, and OTLP config |
| Service has IP but no endpoints | Selector does not match Pod labels or Pod not Ready | Check EndpointSlices and labels/readiness |
| OTLP/gRPC returns 502/protocol error | Ingress upstream not configured properly for gRPC/HTTP2 | Check backend protocol annotation and controller logs |
| OTLP/HTTP returns 404 | Path `/v1/traces` rewritten or exporter using wrong endpoint | Check request path and preserve route to receiver |
| OTLP returns 413 | Proxy max request body size too low | Check max body size and batch size |
| UI loads but Search API errors | Ingress routes only UI path or API route rewritten incorrectly | Check `/api/*`, upstream service, and Query logs |
| UI reachable externally when it should not be | Query Service/Pod exposed via LoadBalancer/NodePort or bypass path | Check Service types, firewalls, and NetworkPolicy |
| Ingress TLS error | Secret in wrong namespace, expired cert, or SAN mismatch | Check TLS Secret and certificate chain |
| Ingest Pod receives traces but Query sees none | Wrong pipeline/exporter/storage or Query backend reference | Check exporter metrics, storage logs, and Query config |

## 18. Practice Lab: Separating OTLP and Query Across Two Services

Perform in a staging cluster:

1. Deploy Jaeger v2 with OTLP receivers on `0.0.0.0:4317` and `0.0.0.0:4318`, and Query HTTP on its verified port.
2. Create a `ClusterIP` Service `jaeger-otlp` exposing only 4317/4318.
3. Create a `ClusterIP` Service `jaeger-query` exposing only Query HTTP.
4. Inspect selectors and EndpointSlices for both Services.
5. From an application namespace, resolve `jaeger-otlp.observability.svc.cluster.local` and send a test trace via OTLP/gRPC or HTTP.
6. Confirm the trace appears in Jaeger storage and Search API.
7. Create an Ingress host `tracing-staging.example.com` forwarding `/` to `jaeger-query` over HTTPS.
8. If external clients are needed, create a separate OTLP route: gRPC with HTTP/2/gRPC upstream or OTLP/HTTP preserving `/v1/traces`.
9. Apply NetworkPolicies allowing only application namespaces to access OTLP and only the ingress controller to access Query.
10. Attempt to access Query from an application namespace and OTLP from an unauthorized source; confirm the policy denies both.
11. Verify trace deep links, API routes, TLS, DNS, and ingress logs.

Success means in-cluster SDKs only need the OTLP Service DNS, users reach the UI via the TLS/auth-protected Query hostname, gRPC/HTTP routes operate with the proper protocols, and NetworkPolicies isolate the two flows. Even in an all-in-one setup, both Services can select the same Pod while still enforcing separate ports and policies.

## 19. Production Deployment Checklist

- [ ] Verified OTLP gRPC, OTLP HTTP, and Query listeners/ports for the exact Jaeger release.
- [ ] OTLP receiver binds to an interface reachable from the Pod network.
- [ ] Dedicated ClusterIP Services exist for OTLP and Query.
- [ ] Service selectors target only the intended workloads; EndpointSlices show Ready endpoints.
- [ ] SDKs use Service DNS rather than Pod IPs.
- [ ] OTLP/gRPC traverses upstreams supporting HTTP/2/gRPC.
- [ ] OTLP/HTTP preserves `/v1/traces` without erroneous rewrites.
- [ ] Query Ingress forwards `/trace`, `/api`, and static assets.
- [ ] Query is exposed only via a gateway with TLS and authentication/authorization.
- [ ] Public OTLP (if present) uses a separate endpoint, TLS/auth, and appropriate rate limits.
- [ ] NetworkPolicies separate OTLP sources from Query sources.
- [ ] Service types do not accidentally expose internal endpoints via NodePort/LoadBalancer.
- [ ] Probes verify the specific ingest or Query role.
- [ ] Timeouts, request sizes, and gRPC settings tested with realistic payloads.
- [ ] Dashboards/logs exist for receivers, exporters, ingress, Query, and storage.
- [ ] DNS, routing, TLS, auth, and failure scenarios tested from the actual network zones.

Services, DNS, and Ingress should reflect the boundary between ingestion and querying. Use ClusterIP with stable DNS for internal OTLP; dedicate a separate Service and hostname for Query/UI behind TLS and authentication. If exposing OTLP outside the cluster, route gRPC and HTTP using their respective protocols, preserve OTLP HTTP paths, and restrict sender sources. When both flows are separated across Services, selectors, Ingresses, and NetworkPolicies, applications can send traces without permission to read traces, and users can query through the gateway without reaching ingestion endpoints unnecessarily.

## References

- [Jaeger v2 - Deployment](https://www.jaegertracing.io/docs/2.23/deployment/)
- [Jaeger v2 - Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [OpenTelemetry - OTLP specification](https://opentelemetry.io/docs/specs/otlp/)
- [Kubernetes - Services](https://kubernetes.io/docs/concepts/services-networking/service/)
- [Kubernetes - DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/)
- [Kubernetes - Ingress](https://kubernetes.io/docs/concepts/services-networking/ingress/)
- [Kubernetes - NetworkPolicy](https://kubernetes.io/docs/concepts/services-networking/network-policies/)
- [ingress-nginx - Backend protocol](https://kubernetes.github.io/ingress-nginx/user-guide/nginx-configuration/annotations/#backend-protocol)
