# Unreachable Due to Localhost, DNS, TLS, Proxy, or NetworkPolicy

Connectivity errors can prevent applications from sending traces to Jaeger v2 or prevent the query component from reading data. Applications may export OTLP to the wrong address, containers may mistakenly call `localhost`, DNS may fail to resolve a Service, TLS may reject certificates, proxies may misroute internal traffic, or NetworkPolicies may drop packets. These situations often manifest as timeouts, connection refused errors, or export failures. You need to classify errors by network layer and test from the exact location originating the connection.

Jaeger v2 is based on the OpenTelemetry Collector. Trace pipelines receive data through receivers, process it with processors, and forward it via exporters to storage backends; the query component serves queries. In Kubernetes, components may run in separate Pods and communicate via Services. Addresses, ports, protocols, TLS, and network policies must match between sender and receiver. This article walks through diagnosing along the connection path, from `localhost` and DNS to TLS, proxies, and NetworkPolicies.

## 1. Identify the Exact Failing Connection

Before inspecting the network, identify the communicating component pair. A Jaeger deployment can have multiple connection paths:

| Source | Destination | Purpose | Common protocol |
|---|---|---|---|
| Application / OpenTelemetry SDK | Jaeger OTLP receiver or Collector gateway | Send spans | OTLP gRPC or OTLP HTTP |
| Collector agent | Collector gateway | Forward spans | OTLP gRPC or HTTP |
| Jaeger Query | Storage backend | Read traces and metadata | Backend-specific protocol |
| Collector exporter | Storage backend | Write spans | Backend-specific protocol |
| Pod in cluster | Kubernetes DNS | Resolve Services | DNS UDP/TCP 53 |

Do not assume every connection uses the same port or security mechanism. OTLP commonly uses gRPC port `4317` and HTTP `4318` by OpenTelemetry defaults, but actual ports depend on the receiver, Service, `targetPort`, ingress, or deployment configuration. Read the running configuration and compare it against Services before testing.

Collect the following details for a failing connection:

- Source Pod, namespace, and container originating the connection.
- Destination Service name or hostname, namespace, and port.
- Protocol: OTLP gRPC, OTLP HTTP, HTTP, HTTPS, or backend protocol.
- Bind address and address the client is using.
- Whether TLS/mTLS is enabled; expected CA, certificate, and hostname/SNI.
- Proxy environment variables in the container.
- NetworkPolicies applied to the source Pod and destination Pod.
- Error timestamp, full message, and recurrence frequency.

If the error occurs only in one application or namespace, compare its network configuration with a workload successfully sending traces. If no applications can connect, prioritize checking the Service, receiver, backend, and cluster-wide policies.

## 2. Read Symptoms to Narrow the Scope

Error messages often suggest which layer to check first:

| Symptom | Common meaning | Check first |
|---|---|---|
| `no such host` / `Name or service not known` | DNS cannot resolve hostname | Service name, namespace, DNS Pods |
| `connection refused` | Reached address but no listener on that port or connection rejected | Receiver bind, Service `targetPort`, Pod readiness |
| `i/o timeout` / `context deadline exceeded` | No response within deadline | NetworkPolicy, route, firewall, endpoint, and destination load |
| `x509: certificate signed by unknown authority` | Client does not trust the CA signing the certificate | CA bundle, trust store |
| `certificate is valid for ... not ...` | Hostname does not match certificate SAN | DNS name, SNI, certificate SAN |
| `tls: handshake failure` | TLS handshake failed | TLS version, cipher, mTLS, certificate |
| HTTP 404 or 405 | Reached an HTTP server but path or method is wrong | OTLP URL, route, and protocol |
| gRPC `UNAVAILABLE` | gRPC channel unusable or upstream unavailable | DNS, TCP, TLS, HTTP/2, proxy, and receiver |
| HTTP 407 Proxy Authentication Required | Proxy requires authentication | Proxy config or internal bypass |
| `proxyconnect tcp` | Client is connecting through a proxy but tunnel failed | Proxy endpoint, `NO_PROXY`, `CONNECT` |

An `UNAVAILABLE` or timeout message alone does not prove NetworkPolicy is the culprit. Check DNS, TCP, TLS, and the application step by step. Record the first error in the chain; an application-layer error is sometimes just a consequence of an earlier DNS or TLS failure.

## 3. Check Localhost and Bind Addresses

### 3.1. Why `localhost` Often Causes Confusion

`localhost`, `127.0.0.1`, and `::1` point to the loopback interface of the current network namespace. In Kubernetes, containers inside the same Pod share a network namespace, so they can communicate over `localhost` if the process listens on loopback or an appropriate address. A separate Pod has its own `localhost`.

For example, an application running in Pod `checkout` configures its OTLP endpoint as `localhost:4318`. If Jaeger runs in Pod `jaeger-collector`, requests go to the `checkout` Pod's loopback and are never automatically forwarded to the Jaeger Pod. The result is typically `connection refused` or a timeout.

A Service address is usually more appropriate for Pod-to-Pod communication:

```text
jaeger-collector.observability.svc.cluster.local:4317
```

The full name includes the Service, namespace, and cluster domain. Short names may work via the Pod's DNS search path, but an FQDN eliminates namespace confusion and DNS configuration differences.

### 3.2. Check the Receiver's Bind Address

The receiver must listen on an address reachable by clients. If the receiver binds only to `127.0.0.1:4317`, connections from another Pod to the Pod IP will not reach that socket. In Collector configuration, endpoints usually need to bind to the Pod IP or `0.0.0.0` to accept connections from the Pod network; the specific choice depends on security requirements and configuration.

Illustrative configuration example for an OTLP receiver:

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
      exporters: [jaeger_storage]
```

This is a pipeline structure example. Exporter names, components, and storage configuration must match your deployed Jaeger v2 version. Do not copy illustrative snippets directly into production without verifying the components exist in your distribution.

Inspect Pods, ports, and Services:

```bash
kubectl get pods -n observability -o wide
kubectl get svc -n observability
kubectl describe svc jaeger-collector -n observability
kubectl get endpointslice -n observability \
  -l kubernetes.io/service-name=jaeger-collector
```

Verify these points:

1. The Service selector matches the Jaeger Pod's labels.
2. Service `port` and `targetPort` point to the right receiver ports.
3. The EndpointSlice has Pod addresses and destination ports.
4. Pods are Ready and the receiver actually started.
5. The container is not listening solely on loopback when clients come from other Pods.

If the Service has no endpoints, check selectors, labels, readiness probes, and Pod state before investigating TLS or proxies.

### 3.3. Distinguish Service Port and Container Port

In Kubernetes, a Service's `port` is the port clients connect to; `targetPort` is the port where the Pod receives traffic. They can differ. For instance, a Service accepts port `4317` and forwards to container port `14317`. Clients must use the Service port; the receiver must listen on `targetPort`.

Do not assume a port is open solely from `containerPort` in the Pod spec. That field is primarily descriptive; it does not create a listener or guarantee the application is listening.

## 4. Diagnose DNS in Kubernetes

### 4.1. Verify Hostname and Namespace

Standard Service DNS has the form:

```text
<service>.<namespace>.svc.<cluster-domain>
```

For example, Service `jaeger-collector` in namespace `observability` typically has the FQDN:

```text
jaeger-collector.observability.svc.cluster.local
```

`cluster.local` is a common default domain but can be changed when creating the cluster. If the default FQDN does not resolve, check the actual cluster domain and `/etc/resolv.conf` inside the Pod.

Run checks from the exact source Pod:

```bash
kubectl exec -n app deploy/checkout -- cat /etc/resolv.conf
kubectl exec -n app deploy/checkout -- nslookup jaeger-collector.observability.svc.cluster.local
```

If the application image lacks `nslookup`, `dig`, or `getent`, use a debug Pod in the same namespace with comparable network settings. A debug Pod in another namespace or with different labels may be subject to different NetworkPolicies, so its results are only indicative.

### 4.2. Inspect DNS Services and EndpointSlices

From cluster administration:

```bash
kubectl get svc jaeger-collector -n observability -o yaml
kubectl get endpointslice -n observability \
  -l kubernetes.io/service-name=jaeger-collector -o wide
kubectl get pods -n observability --show-labels
```

If the Service exists yet the hostname does not resolve:

- Check whether the Service name and namespace are spelled accurately.
- Check whether the source Pod uses an appropriate `dnsPolicy`.
- Check whether CoreDNS or the cluster DNS service is Ready.
- Check whether egress NetworkPolicies allow UDP and TCP port `53` to the DNS resolver.
- Check custom DNS configs, `dnsConfig`, `hostNetwork`, and `dnsPolicy`.
- Check cluster domain and search suffixes in `resolv.conf`.

If DNS resolves to an IP yet TCP connections fail, move on to checking Service endpoints, routing, and NetworkPolicies. Successful DNS only confirms name resolution, not that the destination port is open.

### 4.3. Headless Services

A headless Service does not allocate a standard ClusterIP; DNS may return the IPs of target Pods. When using a headless Service, verify all returned addresses are reachable and target Pods are ready. A client caching DNS for too long may keep using the IP of a Pod that changed or was removed from endpoints.

## 5. Check TCP, HTTP, and gRPC

Once DNS resolves properly, test opening a connection to the port. Run commands from the source Pod or a debug Pod sharing the same namespace, labels, and network policies.

### 5.1. Check TCP

```bash
nc -vz jaeger-collector.observability.svc.cluster.local 4317
nc -vz jaeger-collector.observability.svc.cluster.local 4318
```

Interpretation:

- Success: the TCP handshake completed; continue checking TLS, HTTP/2, or the application protocol.
- Connection refused: the destination likely responded with TCP RST due to no listener or wrong port/service mapping.
- Timeout: packets may be dropped by a NetworkPolicy, firewall, route, or an unresponsive destination.

Some images lack `nc`. Use an available debug tool while keeping the same namespace and network conditions so results remain meaningful.

### 5.2. Check OTLP HTTP

For OTLP HTTP, clients typically send traces to `/v1/traces` on the configured HTTP receiver port. Verify hostname, scheme, port, and path in the SDK/exporter config. Often a base endpoint is used by the SDK to construct signal paths; some configs require the full endpoint URL. Read the docs for your SDK to avoid appending paths twice.

You can check basic HTTP connectivity with:

```bash
curl -v http://jaeger-collector.observability.svc.cluster.local:4318/
```

The server may return `404` for `/` because it is not an OTLP endpoint. Receiving an HTTP response still indicates DNS, TCP, and the HTTP server are likely up; then test the exact route and method with a real OTLP client. Do not treat an HTTP 404 at root as proof the receiver is unreachable.

### 5.3. Check OTLP gRPC

OTLP gRPC uses HTTP/2 over gRPC connections. If using `grpcurl`, you can try:

```bash
# Receiver using plaintext in a test environment
grpcurl -plaintext -vv \
  jaeger-collector.observability.svc.cluster.local:4317 list

# Receiver using TLS with a trusted system CA
grpcurl -vv \
  jaeger-collector.observability.svc.cluster.local:4317 list
```

The `list` command requires gRPC reflection enabled on the server. If reflection is disabled, failing to list services does not mean the gRPC port is broken. Use proto files and the specific method, or test with an actual OTLP exporter to verify deeper.

Do not use plaintext against an endpoint requiring TLS. Conversely, a client using TLS against a plaintext listener will report handshake or protocol errors. Scheme and transport security must match across SDK, receiver, proxy, and Service.

## 6. Diagnose TLS and mTLS

### 6.1. Verify Trust Chain and Hostname

When TLS is enabled, the client validates the server certificate, validity period, CA chain, and hostname. The certificate must contain the DNS name the client connects to inside Subject Alternative Name (SAN). For example, if a client calls `jaeger-collector.observability.svc` while the certificate only has a SAN for `jaeger.example.internal`, hostname verification fails even if the CA is trusted.

Inspect the handshake and certificate:

```bash
openssl s_client \
  -connect jaeger-collector.observability.svc.cluster.local:4317 \
  -servername jaeger-collector.observability.svc.cluster.local \
  -alpn h2 -showcerts
```

Check:

- The certificate is unexpired and has a SAN matching the hostname the client calls.
- The certificate chain is complete and the issuing CA is in the client's trust store.
- The client sends the right SNI when the server serves multiple certificates or virtual hosts.
- The server supports TLS versions and ALPN compatible with HTTP/2 when using gRPC.
- System time inside containers/nodes is accurate.

If using a private CA, configure the SDK or client to load the right CA bundle. Simply mounting a certificate file into a Pod does not automatically make the application trust that CA; configure the trust store or SDK TLS options.

### 6.2. Check mTLS

In mTLS, both client and server validate each other's certificates. Beyond the server's CA, the client needs a valid certificate and private key; the server must trust the CA that signed the client certificate.

Check:

1. The client certificate is unexpired and has appropriate key usages.
2. The private key matches the certificate and is mounted with proper read permissions.
3. The server trust bundle includes the CA that issued the client certificate.
4. The client actually sends a certificate when requested by the server.
5. Subject/SAN or identity is accepted by the service mesh/gateway policy.
6. Certificate rotation updated secrets, volumes, and applications alike.

Errors like `bad certificate`, `unknown ca`, `certificate required`, or `handshake failure` typically appear when trust chains, client certificates, or authentication policies mismatch. Check TLS logs on both ends to see which side rejected the connection.

Never disable certificate verification as a permanent fix. Flags that bypass checks such as `grpcurl -insecure` should only be used to isolate causes in controlled test environments; restore verification and configure CA/SAN properly before operating.

### 6.3. TLS Errors Behind Proxies or Ingresses

A proxy may terminate TLS and initiate a new upstream connection. Determine where TLS terminates and whether the backend hop uses HTTP, HTTPS, or plaintext gRPC. For gRPC, the proxy must support HTTP/2 and gRPC forwarding; a route supporting only HTTP/1.1 can fail requests even when TCP/TLS succeeds.

Compare certificates on the client-facing endpoint and upstream. Check SNI, `Host`/`:authority`, ALPN, and the gateway's upstream protocol settings. If a service mesh enforces automatic mTLS, avoid adding inconsistent application-level TLS settings that conflict with sidecar policy.

## 7. Check Proxies and Environment Variables

### 7.1. Why Proxies Break Internal Connections

Containers may inherit `HTTP_PROXY`, `HTTPS_PROXY`, or similar variables from a Deployment, Helm chart, or runtime environment. When a client calls an internal hostname, requests may route through the proxy if that hostname is absent from `NO_PROXY`. The proxy may fail to resolve internal Service names, fail to route to ClusterIPs, or lack gRPC HTTP/2 support as required.

Inspect environment variables inside the container:

```bash
kubectl exec -n app deploy/checkout -- printenv | grep -i proxy
```

Common variables:

- `HTTP_PROXY` and `http_proxy`
- `HTTPS_PROXY` and `https_proxy`
- `NO_PROXY` and `no_proxy`

Do not print or share credentials embedded in proxy URLs. If variables contain usernames/passwords or tokens, mask sensitive values when collecting logs.

### 7.2. Configure Bypass for Internal Networks

`NO_PROXY` must include internal hostnames or domains that clients should call directly. Depending on the library, support for wildcards, suffixes, CIDRs, and leading dots varies. Verify the behavior of the HTTP/gRPC library used by your SDK rather than assuming all runtimes parse identically.

An illustrative list may include:

```text
localhost,127.0.0.1,::1,.svc,.cluster.local,jaeger-collector.observability.svc
```

If a client calls a specific FQDN, add that exact hostname to the bypass list when the library does not handle suffixes as expected. If calling by IP or custom domain, check how the library matches those addresses. After updating the Deployment, verify environment variables in the new Pod and confirm connections actually go directly to the Service.

### 7.3. Does the Proxy Support gRPC?

gRPC typically requires HTTP/2 and the proxy must support compatible tunneling or forwarding. If OTLP HTTP works while OTLP gRPC fails, compare proxy paths, protocol negotiation, `CONNECT`, and HTTP/2. Check proxy logs to see whether requests hit the proxy and which upstream is selected.

In Kubernetes environments, internal Service traffic should generally bypass proxies if network architecture permits. If organizational policy mandates routing all traffic through a proxy, the proxy must have routes and support for the required protocols; you cannot simply set a proxy URL and skip upstream configuration.

## 8. Check NetworkPolicies

### 8.1. How NetworkPolicies Affect Connectivity

NetworkPolicies control ingress and egress traffic for Pods based on selectors, namespaces, IP blocks, and ports. When a default-deny ingress or egress policy exists, only explicitly allowed connections pass. For traffic from an application to Jaeger, check all of the following:

- Application Pod egress permits sending to Jaeger Pods on the receiver port.
- Jaeger Pod ingress permits receiving from Application Pods.
- Application Pod DNS egress permits querying the DNS resolver if Service resolution is needed.
- Whether other policies apply to the same Pods.

Policies within the same namespace are additive: traffic is permitted if allowed by at least one applicable policy. However, if the source Pod has egress isolation and the destination Pod has ingress isolation, the connection must be allowed on both sides. NetworkPolicies take effect only when the cluster CNI enforces them; actual enforcement must be verified against your platform.

### 8.2. Identify Applicable Policies

List policies and Pod labels:

```bash
kubectl get networkpolicy -A
kubectl get pods -n app --show-labels
kubectl get pods -n observability --show-labels
kubectl describe networkpolicy -n app
kubectl describe networkpolicy -n observability
```

Inspect each policy:

1. Does `podSelector` select the source Pod or destination Pod?
2. Does `policyTypes` include `Ingress`, `Egress`, or both?
3. Do `namespaceSelector` and `podSelector` inside rules target the right namespaces/labels?
4. Do `ports` match the exact receiver ports the Pod actually listens on?
5. Does egress permit DNS UDP/TCP `53` to DNS Pods?
6. Are other policies imposing default isolation on the Pods?

Do not infer behavior from policy names. Read the actual selectors and rules; a policy named `allow-jaeger` can still select the wrong label or namespace.

### 8.3. Example Policy Allowing OTLP

The following example illustrates an ingress policy in namespace `observability` allowing application Pods labeled `app: checkout` in namespace `app` to connect to the Jaeger receiver labeled `app: jaeger-collector` on both OTLP ports. Replace labels and ports with your cluster's actual values.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-otlp-from-checkout
  namespace: observability
spec:
  podSelector:
    matchLabels:
      app: jaeger-collector
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: app
          podSelector:
            matchLabels:
              app: checkout
      ports:
        - protocol: TCP
          port: 4317
        - protocol: TCP
          port: 4318
```

This ingress policy only allows inbound traffic into Jaeger Pods. If the `app` namespace enforces egress isolation, add a corresponding egress rule for the application Pods. If DNS is blocked, add a rule allowing application Pods to reach the DNS resolver. Review existing policies before applying changes to avoid unintentionally opening broader access than intended.

### 8.4. Check DNS When Egress Is Isolated

When default-deny egress is enabled, DNS queries can also be blocked. Identify the actual DNS Pods, namespace, and labels in your cluster. Many clusters run CoreDNS in `kube-system`, though you should not hard-code selectors if your cluster uses a different setup.

A DNS rule typically needs to allow both UDP and TCP port `53` to the resolver. UDP is usually tried first; TCP may be needed for large responses or fallback. After adding rules, test FQDN resolution from the exact source Pod before testing OTLP.

## 9. Isolate Errors at Each Layer with a Diagnostic Workflow

Follow this order to avoid changing multiple components simultaneously:

1. **Confirm the client endpoint.** Read SDK config: hostname, port, scheme, path, protocol, TLS, and timeout.
2. **Confirm the receiver.** Inspect Jaeger v2 config, traces pipeline, verify the receiver is declared and started, and check listener bind address.
3. **Confirm the Kubernetes Service.** Align selector, `port`, `targetPort`, EndpointSlice, and readiness.
4. **Check DNS from the source Pod.** Resolve the FQDN and confirm the returned IP belongs to the expected endpoint.
5. **Check TCP.** Attempt connecting to the right port from the same Pod/namespace; note whether refused or timed out.
6. **Check TLS.** Verify CA, SAN, SNI, ALPN, certificates, and mTLS.
7. **Check proxies.** Review env vars, internal bypasses, proxy logs, and gRPC support.
8. **Check NetworkPolicies.** Confirm both ingress/egress sides and DNS egress.
9. **Check the application protocol.** Use a real OTLP HTTP/gRPC client and check receiver and exporter logs.
10. **Verify end-to-end tracing.** Send a test trace with a known trace ID, look it up in Jaeger Query, and correlate logs/metrics.

Do not change DNS, TLS, proxies, and NetworkPolicies all in one attempt. Changing one layer at a time reveals exactly what fixed the error and avoids opening unintended network gaps.

## 10. Common Scenario Table

| Scenario | Possible cause | Resolution |
|---|---|---|
| App inside Pod calls `localhost:4317` | `localhost` points to the app Pod itself | Use Jaeger Service DNS or architecture-appropriate sidecar endpoint |
| Service DNS fails to resolve | Wrong namespace/name, DNS, or egress 53 blocked | Verify FQDN, CoreDNS, and DNS NetworkPolicy |
| DNS works but TCP times out | Ingress/egress blocked, route, or firewall | Check policies on both sides, endpoints, and network path |
| TCP connection refused | Receiver not listening, bound to loopback, wrong `targetPort` | Check listener, Jaeger config, and Service mapping |
| TLS reports unknown authority | Missing CA or wrong trust store | Install proper CA bundle and configure client |
| TLS hostname mismatch | SAN does not match hostname client calls | Issue certificate with right SAN or use matching DNS name |
| mTLS reports certificate required | Client does not send cert or secret not loaded | Check client cert/key and mTLS config |
| OTLP HTTP works but gRPC fails | Proxy/ingress lacks HTTP/2 or client uses wrong transport | Check ALPN, gRPC routes, and proxy bypass |
| Only one namespace fails to send traces | Namespace-specific NetworkPolicy or DNS config | Compare labels, policies, and DNS from the source Pod |
| Fails right after a new rollout | Secret, certificate, proxy env, Service selector, or Pod labels changed | Compare ReplicaSet, Pod spec, and policies before/after rollout |

## 11. Gather Evidence and Verify After Fixing

A diagnosis can be handed off cleanly if you record the following evidence:

- Full error message from the SDK/exporter and timestamp of occurrence.
- Actual endpoint after expanding environment variables or config.
- DNS lookup result from the source Pod.
- TCP connect result to the exact port.
- Certificate chain, SAN, SNI, and TLS handshake outcome if TLS is used.
- Proxy settings with credentials masked and `NO_PROXY` list.
- Relevant NetworkPolicies, Pod labels, Services, and EndpointSlices.
- Jaeger v2 receiver logs and proxy/service mesh logs if present.
- Results of sending a test trace and querying by trace ID.

After fixing, verify at both ends. The application must send OTLP successfully; the receiver must record spans; the exporter must write to the backend; Jaeger Query must find the trace. If you only verify TCP succeeded, you have only proved the network channel opens—not that the trace pipeline works.

If certificates or NetworkPolicies had to be changed, verify again after the next restart/rollout to ensure configuration is durably managed through deployment. Document the root cause, applied changes, and verification tests so future incidents can be resolved faster.

## 12. Preventive Principles

- Use namespace-qualified Service DNS for Pod-to-Pod communication; avoid configuring `localhost` unless the endpoint genuinely lives in the same Pod or network namespace.
- Declare `port`, `targetPort`, and receiver endpoints consistently; check effective endpoints after deployment.
- Manage certificates, CAs, SANs, and rotation through verifiable workflows.
- Configure proxy bypasses for internal endpoints matching actual client library behavior; confirm gRPC/HTTP2 support when traversing proxies.
- Write NetworkPolicies using minimal required labels and ports; verify ingress, egress, and DNS.
- Maintain dashboards for OTLP errors, receiver accepted/refused counts, exporter failures, and end-to-end synthetic trace checks.
- Re-run connectivity checks from source Pods after changes to namespaces, labels, Services, CNI, mesh, proxies, or certificates.

When errors are categorized by `localhost`, DNS, TCP, TLS, proxy, and NetworkPolicy, troubleshooting Jaeger v2 becomes systematic. Each step must be verified from the exact connection source and target endpoint. The final outcome must prove spans travel all the way from the application through the OTLP receiver, get written to the backend, and are queryable via Jaeger Query.
