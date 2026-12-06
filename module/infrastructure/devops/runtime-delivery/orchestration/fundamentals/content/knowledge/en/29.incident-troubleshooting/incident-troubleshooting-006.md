# External Cluster Access Fails Due to Routing, Ports, or Certificates

## 1. Objective and Scope

A Kubernetes application may operate normally inside the cluster while external users still cannot reach it. The cause may reside in DNS, the LoadBalancer address, firewalls, routing, port mapping, Ingress/Gateway, backend Services, or TLS certificates.

An effective approach is to trace a request's path from the client to the target Pod and verify each hop. Avoid changing DNS, Services, and certificates simultaneously, as doing so obscures the original cause.

This lesson focuses on traffic entering the cluster from outside (inbound). Key components include:

- **Public or internal DNS:** points the hostname to the ingress/load balancer address.
- **LoadBalancer, firewalls, and security groups:** receive traffic and forward it toward the cluster.
- **Ingress Controller or Gateway:** accepts connections and selects routes.
- **Service:** forwards traffic to workload endpoints.
- **Target Pod:** processes HTTP, HTTPS, gRPC, or application protocols.
- **TLS certificate:** authenticates hostname identity and secures the connection.

Incident troubleshooting objectives:

1. Pinpoint the exact layer dropping or rejecting requests.
2. Restore routing and port mapping according to design.
3. Restore TLS with the correct hostname, SNI, validity period, and trust chain.
4. Verify both external connectivity and the internal path to backends.
5. Preserve evidence, minimize change scope, and prevent recurrence.

## 2. Traffic Path Model from the Internet to the Cluster

A common model using a LoadBalancer and Ingress Controller:

```mermaid
flowchart LR
    U[External client] --> D[DNS A / AAAA]
    D --> L[Public LoadBalancer]
    L --> F[Firewall / Security Group]
    F --> I[Ingress Controller]
    I --> S[Kubernetes Service]
    S --> E[EndpointSlice]
    E --> P[Application Pod]
    P --> A[Application]
```

TLS may terminate at several points:

- **TLS termination at LoadBalancer:** the client encrypts to the LoadBalancer; the LoadBalancer decrypts and forwards HTTP or HTTPS into the cluster.
- **TLS termination at Ingress/Gateway:** the LoadBalancer forwards TCP/TLS to the controller; the controller selects the certificate and routes the request.
- **TLS passthrough:** front-end infrastructure forwards the TLS connection without decrypting; the backend or a dedicated controller terminates TLS.
- **TLS re-encryption:** the LoadBalancer or Ingress decrypts the incoming connection and establishes a new TLS connection to the backend.

Always identify which model is in use before inspecting certificates. If TLS terminates at the LoadBalancer, the certificate on the Ingress resource may not be the certificate the client actually receives.

## 3. Classify Symptoms Before Changing Configuration

Start with the symptom observed from the client:

| Symptom | First layer to inspect |
|---|---|
| Hostname does not resolve or returns an old IP | DNS records, zone, TTL, A/AAAA |
| DNS is accurate, but TCP times out | LoadBalancer, firewall, routes, listener, security group |
| TCP connection refused | No listener, wrong port, or active rejection by an appliance |
| TLS handshake failed | TLS listener, SNI, protocol/ciphers, certificate, and trust chain |
| Certificate mismatches hostname | SNI, certificate selection, SAN |
| HTTP 404 | Host/path route, Ingress/Gateway rule, or application route |
| HTTP 502/503 | Backend Service, EndpointSlice, Pod readiness, or upstream connection |
| HTTP 401/403 | Authentication/authorization at gateway or application |
| Only some clients see errors | DNS cache, IPv4/IPv6, proxy, trust store, or specific network path |
| Works internally, fails externally | DNS/LB/firewall/Ingress listener or public routing |
| Works by IP, fails by hostname | DNS, Host header, SNI, or certificate |

Status codes are clues rather than final diagnoses. For example, 502 usually indicates the proxy received the request but could not obtain a valid response from upstream; check controller and backend logs instead of inspecting only DNS.

## 4. Collecting Information and Preserving Current State

Before making changes, record:

- The exact failing hostname and full URL.
- Start time, affected client locations/segments, and frequency.
- DNS A/AAAA query results and expected IP addresses.
- Port and protocol used by the client.
- TLS termination model.
- Ingress/Gateway name, namespace, `ingressClass` or `GatewayClass`.
- Backend Service, port, `targetPort`, and endpoints.
- Certificate issuer, SAN, serial number, `notBefore`/`notAfter`, and where the certificate is stored.
- Recent changes: DNS, LoadBalancer, firewalls, routes, controllers, Services, policies, or certificate renewals.

Never expose private keys, bearer tokens, or Secret contents in tickets or logs. When inspecting Secrets, check only metadata or public certificate fingerprints/data through authorized procedures.

## 5. Checking DNS and Hostnames

DNS is the first step in inbound traffic. The hostname must point to the public or internal endpoint users are expected to access.

### 5.1. Checking A and AAAA Records

```bash
dig +short A app.example.com
dig +short AAAA app.example.com
nslookup app.example.com
```

Compare results against the published LoadBalancer or endpoint address. Check both `A` and `AAAA`. A correct `A` record alongside a stale `AAAA` record can cause clients that prefer IPv6 to connect to the wrong destination.

On Windows you can use:

```powershell
Resolve-DnsName app.example.com
```

If DNS returns multiple IPs, test each IP individually because a single LoadBalancer zone or endpoint may be unhealthy.

### 5.2. Checking DNS Across Multiple Resolvers

DNS caching can cause different clients to see different answers. Compare the default resolver against appropriate authoritative/public resolvers:

```bash
dig app.example.com
dig @1.1.1.1 app.example.com
dig @8.8.8.8 app.example.com
```

The public resolvers in this example apply only to publicly queryable hostnames. For private DNS zones, query resolvers inside the authorized network.

Check:

- Do `A`/`AAAA` records point to the latest address?
- Does any `CNAME` chain terminate properly?
- Could TTL still cause clients to retain old records?
- Are duplicate or wildcard records routing elsewhere?
- Does split-horizon DNS return different answers for internal vs. external clients?
- Has the DNS provider finished propagating zone updates and nameserver delegations?

Do not assume DNS has converged simply because one workstation resolves properly. Test from actual user vantage points.

### 5.3. Bypassing DNS to Test an Endpoint

Use `curl` with `--resolve` to connect to a specific IP while preserving the hostname in the URL, `Host` header, and TLS SNI:

```bash
curl -v --connect-timeout 5 \
  --resolve app.example.com:443:203.0.113.20 \
  https://app.example.com/health
```

`203.0.113.20` is an example; substitute your actual endpoint IP.

Interpretation:

- If `--resolve` succeeds while normal hostname access fails, focus on DNS or caching.
- If both fail identically, continue inspecting listeners, routes, firewalls, TLS, and backends.
- If different IPs return different results, inspect each LoadBalancer endpoint, health check, and zone configuration.

## 6. Checking LoadBalancers, Listeners, and Firewalls

### 6.1. Inspecting Service Address and Status

If the Ingress Controller is exposed via a `LoadBalancer` Service:

```bash
kubectl get services -A -o wide
kubectl get service <controller-service> -n <controller-namespace> -o yaml
kubectl describe service <controller-service> -n <controller-namespace>
```

Check:

- Does the Service have `type: LoadBalancer`?
- Is `status.loadBalancer.ingress` populated with an IP or hostname?
- Are ports 80/443 configured properly?
- Does `targetPort` point to the port the controller actually listens on?
- Does the Service selector match the controller Pods?
- Does the controller Service's EndpointSlice have Ready endpoints?
- Do annotations/provider settings affect health checks or backend protocols?

If the external IP stays `Pending`, inspect cloud controller/provider integration, quotas, subnets, IP allocation, and Service events.

### 6.2. Verifying Listeners and Port Mapping

A typical HTTPS flow:

| Hop | Example port | Meaning |
|---|---:|---|
| External client | TCP 443 | Client connects over HTTPS |
| Public LoadBalancer | 443 | Public listener |
| Controller Service | 443 | Port exposed inside the cluster |
| Controller Pod | 8443 or 443 | Port the process actually listens on, depending on deployment |
| Backend Service | 8080 | Service port used for the application |
| Application Pod | 8080 | Container port receiving requests |

These are examples only. Never assume a controller always listens on 443 or a backend always uses 8080. Inspect the live Service and Pod specs.

Distinguish:

- `port`: port clients call on the Service.
- `targetPort`: port on the endpoint/container receiving traffic.
- `nodePort`: port on nodes used by certain Service types.
- `containerPort`: metadata in the Pod spec; does not create a listener or open firewalls.

A single mismatched mapping can cause `connection refused` or 502 even when DNS and certificates are valid.

### 6.3. Checking Firewalls, Security Groups, and Routes

Verify all required flows:

- Client to public LoadBalancer on TCP 80/443.
- LoadBalancer to node or controller backend port.
- Node/LoadBalancer health checker to health-check port.
- Ingress Controller to backend Service/Pod port.
- Control plane or cloud controller to any required APIs/hooks if the architecture demands it.

Check:

- Do firewall rules restrict source IPs?
- Do security groups allow the exact destination ports?
- Do Network ACLs or route tables provide a valid return path?
- Does NAT or an egress gateway alter source IPs?
- Does the LoadBalancer health check use the right protocol/path/port?
- Does the backend pool have healthy nodes/endpoints?

Test ports from a client:

```bash
nc -vz -w 5 app.example.com 443
nc -vz -w 5 app.example.com 80
```

If TCP times out, check routing/firewalls/LB before modifying Ingress paths. If TCP is refused, check listeners and port mappings.

### 6.4. externalTrafficPolicy and Endpoint Locality

The controller's Service may use `externalTrafficPolicy: Local` or `Cluster`.

- `Local` can preserve client source IPs at the node/service layer, but traffic is forwarded only to local endpoints on the receiving node. Health checks and LB target distribution must align with endpoint locality.
- `Cluster` allows forwarding to endpoints on other nodes via the cluster dataplane; source IPs may be SNATed depending on implementation.

When using `Local`, if the LoadBalancer sends traffic to a node lacking a local controller Pod, health checks or requests can fail. Inspect controller replica counts, node placement, topology, and health checks before changing the policy.

## 7. Checking the Ingress Controller or Gateway

Ingress is an API describing HTTP/HTTPS routing. An Ingress resource does not process traffic by itself; a running Ingress Controller configured for the right `IngressClass` is required.

### 7.1. Checking IngressClass and Controller

```bash
kubectl get ingressclass
kubectl get ingress -A
kubectl get pods -A -o wide
kubectl get services -A
```

Check:

- Does the Ingress specify the right `spec.ingressClassName`?
- Is a matching controller active for that IngressClass?
- Are controller Pods Ready and not restarting repeatedly?
- Does the controller Service expose the right ports?
- Has the controller accepted and reconciled the Ingress resource?
- Do logs report invalid annotations, missing Secrets, invalid backends, or rejected configs?

Not all clusters use identical namespaces or controller names. Names like `ingress-nginx` in the examples below are illustrative only.

### 7.2. Checking Host/Path Rules and Backend Services

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: orders-web
  namespace: production
spec:
  ingressClassName: nginx
  tls:
    - hosts:
        - app.example.com
      secretName: app-example-com-tls
  rules:
    - host: app.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: orders-web
                port:
                  number: 80
```

An Ingress backend targets the **Service port** in the Service spec, not the container's `targetPort`.

Cross-check:

```bash
kubectl describe ingress orders-web -n production
kubectl get ingress orders-web -n production -o yaml
kubectl get service orders-web -n production -o yaml
kubectl get endpointslices -n production \
  -l kubernetes.io/service-name=orders-web -o wide
```

Check:

- Does the host rule match the hostname sent by the client?
- Are `path` and `pathType` correct?
- Do the backend Service name and Service port exist?
- Does the Service selector match Pod labels?
- Do EndpointSlices have valid addresses and ports?
- Is Pod readiness excluding all endpoints from traffic?
- Do rewrite or redirect annotations alter the path?

If an Ingress rule omits `host`, it may match more broadly than intended. If the host does not match, the controller may serve a default backend or return 404.

### 7.3. Inspecting Controller Logs

```bash
kubectl logs deployment/ingress-nginx-controller \
  -n ingress-nginx --since=15m
kubectl get events -n production --sort-by=.lastTimestamp
```

Replace Deployment name and namespace with your actual setup. Look for:

- Backends with no endpoints.
- Non-existent Service or port.
- Missing or malformed TLS Secret.
- Certificate reload failures.
- Host/path mismatches.
- Upstream connect timeouts or connection refused errors.
- Configurations rejected by the controller.

Access logs show whether requests actually reached the controller. If no access logs appear while clients time out, inspect the layers in front of the controller such as DNS, LoadBalancer, and firewalls.

### 7.4. If the Cluster Uses Gateway API

With Gateway API, inspect the corresponding resources:

```bash
kubectl get gatewayclass
kubectl get gateways -A
kubectl get httproutes -A
kubectl describe gateway <gateway-name> -n <namespace>
kubectl describe httproute <route-name> -n <namespace>
```

Check conditions such as `Accepted`, `Programmed`, and `ResolvedRefs`. A route can exist without being accepted by the Gateway, have mismatched listener hostnames, or fail to resolve backend/Secret references.

Gateway API and Ingress have different configuration models; do not copy annotations from an Ingress Controller onto a Gateway implementation without checking that controller's documentation.

## 8. Checking the Service and Backend Pods

If requests reach the controller yet return 502/503, inspect the path from controller to backend.

### 8.1. Checking Service Selector and Ports

```bash
kubectl get service orders-web -n production -o yaml
kubectl get pods -n production -l app=orders-web -o wide --show-labels
kubectl get endpointslices -n production \
  -l kubernetes.io/service-name=orders-web -o yaml
```

Cross-check selector, Pod labels, Service port, `targetPort`, and endpoint port. A Service can exist with zero endpoints if the selector is wrong or Pods are not Ready.

### 8.2. Checking Pods and Application

```bash
kubectl get pods -n production -l app=orders-web
kubectl describe pod <pod-name> -n production
kubectl logs <pod-name> -n production --since=15m
```

Check:

- Are containers `Running`?
- Do readiness probes succeed?
- Is the application listening on the right port and bound to an address reachable over the Pod network?
- Are processes crashing, `OOMKilled`, or CPU throttled?
- Is the application waiting on a database or dependency?
- Does a TLS backend require a specific certificate or protocol?

### 8.3. Testing Connectivity from the Controller to the Service

Use an approved debug Pod in the same network context or an organization-approved ephemeral debugging tool. Test Service DNS, ClusterIP, and Pod IP/port.

```bash
curl -v --connect-timeout 3 \
  http://orders-web.production.svc.cluster.local/health
nc -vz -w 3 orders-web.production.svc.cluster.local 80
```

If the controller namespace enforces egress NetworkPolicy isolation, policies must allow the controller to call the backend. The backend namespace also needs ingress allow rules for the appropriate source Pods/namespaces. CNI and NetworkPolicy implementations can affect how source traffic is matched; inspect CNI logs/policies when needed.

## 9. Checking TLS, SNI, and Certificates

TLS issues commonly surface as handshake failures, hostname mismatches, expired certificates, or unknown CAs. Inspect the certificate actually presented to clients on the wire, not just what is stored in a Secret.

### 9.1. Hostname, SNI, and SAN

- **Hostname:** name the client accesses, e.g., `app.example.com`.
- **SNI (Server Name Indication):** hostname sent by the client in the TLS ClientHello so the server chooses the matching certificate.
- **SAN (Subject Alternative Name):** list of DNS/IP identities for which the certificate is valid.
- **CN:** legacy Common Name; modern hostname verification should not rely on CN instead of SAN.

The certificate must include a SAN matching the hostname. If a LoadBalancer/Ingress serves multiple domains, SNI selects the right certificate for each hostname.

Inspect the certificate returned by an endpoint:

```bash
openssl s_client \
  -connect 203.0.113.20:443 \
  -servername app.example.com \
  -showcerts
```

Replace the example IP with your actual endpoint. `-servername` is critical when testing HTTPS virtual hosts.

With a supporting OpenSSL version, you can verify the chain and hostname:

```bash
openssl s_client \
  -connect 203.0.113.20:443 \
  -servername app.example.com \
  -verify_return_error \
  -verify_hostname app.example.com
```

Older OpenSSL builds may not support identical flags; use a compatible version or standardized TLS inspection tooling.

### 9.2. Checking Certificate Validity and Details

Save the public certificate to a file using safe procedures and inspect it:

```bash
openssl x509 -in tls.crt -noout \
  -subject -issuer -dates -ext subjectAltName
```

Check:

- Has `notBefore` already passed?
- Has `notAfter` expired?
- Does SAN contain the hostname clients access?
- Is the issuer the expected CA?
- Does the certificate belong to the right environment/domain?
- Is there significant clock skew between client and server?

Clock skew can make a certificate appear not yet valid or prematurely expired. Check time synchronization across involved components.

### 9.3. Checking Certificate Chain and Trust

The server must send the leaf certificate along with any intermediate certificates needed for clients to build a chain to a trusted CA. Some clients can fetch or rely on cached intermediates; others fail if the server omits them from the chain.

Distinguish:

- Expired or not-yet-valid certificate.
- SAN does not match hostname.
- Issuer/CA is absent from the client's trust store.
- Missing or misordered intermediate certificate.
- Revoked certificate or rejected by client policy.
- Incompatible TLS version/cipher/ALPN.

Never tell users to disable certificate verification to restore service. `curl -k` can temporarily check whether requests proceed when bypassing TLS checks, but it is not proof TLS is fixed and is not a production remediation.

### 9.4. Checking Kubernetes TLS Secrets

Ingress TLS Secrets usually reside in the same namespace as the Ingress:

```bash
kubectl get secret app-example-com-tls -n production
kubectl describe secret app-example-com-tls -n production
```

The Secret type is typically `kubernetes.io/tls` with keys `tls.crt` and `tls.key`. Never print or share the contents of `tls.key`.

You can export only the public certificate to inspect metadata, subject to organizational access policies. When verifying key-pair matching, use public-key fingerprint checks that do not expose the private key.

If the Secret is managed by cert-manager, inspect the related `Certificate` and `Order`/`Challenge` resources:

```bash
kubectl get certificates -A
kubectl describe certificate app-example-com -n production
kubectl get certificaterequests -n production
```

Check `Ready` status, renewal time, issuer, challenges, and events. A Certificate Secret may be updated before the controller reloads it; always verify the live wire certificate with `openssl s_client` after renewal.

## 10. Distinguishing Client-Facing TLS Termination from Backend TLS

A single request may involve two independent TLS sessions:

1. Client → LoadBalancer/Ingress.
2. Ingress/Gateway → backend Pod.

If TLS terminates at Ingress, the public certificate is selected at Ingress. The backend may use HTTP or HTTPS depending on upstream configuration.

If Ingress connects to the backend over HTTPS, also verify:

- Backend Service port and protocol.
- Backend certificate trust chain.
- Hostname/SNI the proxy uses for upstream connections.
- CA bundle or upstream TLS policy.
- Whether the backend certificate's SAN matches the hostname verified by the proxy.
- Whether the backend requires mutual TLS / client certificates.

Do not confuse a client-facing certificate error with an upstream TLS error. A client can complete TLS to Ingress and still receive 502 because Ingress failed to establish TLS with the backend.

## 11. Checking Ports and Protocols at Every Layer

Build an actual port-mapping table for the incident:

| Layer | Port/protocol | Configuration source |
|---|---|---|
| Client → LoadBalancer | TCP 443/HTTPS | URL and DNS |
| LoadBalancer listener | TCP 443 | Provider/LB configuration |
| LoadBalancer → node/controller | TCP NodePort or target port | LB target group and Service |
| Controller Service | TCP 443 | Service spec |
| Controller container | Actual TCP port | Deployment/Pod spec |
| Controller → backend Service | TCP Service port | Ingress/Gateway backend |
| Backend Service → Pod | TCP `targetPort` | Service spec |
| Application | Port process listens on | App config/runtime |

If one layer speaks HTTP while the upstream/downstream layer expects HTTPS, protocol mismatch or 400/502 errors occur. Likewise, TLS passthrough requires the backend to accept TLS; sending plain HTTP to a TLS listener will fail.

Inspect listeners using approved tools on organization-managed appliances/nodes. Never install packages or edit firewalls directly on production nodes outside change-management processes.

## 12. Isolation Decision Tree

```mermaid
flowchart TD
    A[External request fails] --> B{DNS resolves to expected IP?}
    B -->|No| C[Fix DNS A/AAAA/CNAME and TTL]
    B -->|Yes| D{TCP port reachable?}
    D -->|No| E[Check LB listener, route, firewall and health check]
    D -->|Yes| F{TLS handshake and hostname valid?}
    F -->|No| G[Check SNI, SAN, expiry, chain and TLS listener]
    F -->|Yes| H{Ingress or Gateway route matches?}
    H -->|No| I[Check class, listener, host, path and route status]
    H -->|Yes| J{Backend endpoints healthy?}
    J -->|No| K[Check Service selector, port, EndpointSlice and readiness]
    J -->|Yes| L[Check application response and dependencies]
```

This tree helps choose the next layer to examine; a single incident can have multiple simultaneous faults, such as stale DNS pointing to a new endpoint whose certificate has not yet been updated.

## 13. Symptom and Resolution Matrix

| Symptom | Primary check | Evidence to collect |
|---|---|---|
| `NXDOMAIN` | DNS zone, records, delegation | `dig`/`nslookup` across multiple resolvers |
| Stale IP | TTL, stale cache, A/AAAA/CNAME | DNS answers and TTLs |
| TCP timeout | LB, firewall, routes, health check | `nc`/`curl`, LB target health, firewall flow logs |
| TCP refused | Listener and port mapping | Service spec, listener config, controller logs |
| TLS hostname mismatch | SNI, SAN, certificate selection | `openssl s_client`, SAN |
| Certificate expired | Renewal, cert-manager, Secret reload | `notAfter`, Certificate condition, wire certificate |
| Unknown CA | Intermediate chain, trust store | `showcerts`, issuer/chain |
| 404 | Host/path, `ingressClass`, route | Ingress/Gateway YAML, controller access logs |
| 502 | Upstream port/protocol/TLS | Controller error logs, direct backend test |
| 503 | No healthy endpoints or backend unavailable | EndpointSlice, readiness, controller logs |
| 401/403 | Authn/authz at gateway or app | Response headers/body, auth policies, and app logs |
| Only IPv6 fails | `AAAA`, IPv6 routing/firewalls/LB listener | `dig AAAA`, IPv6 connectivity test |
| Works internally, fails externally | Public DNS, LB, firewalls, ingress exposure | External vantage test and LB health |
| Controller receives request, backend times out | NetworkPolicy, CNI, Service/Pod routing | Controller-to-backend test and CNI logs |

## 14. Sequential Incident Runbook

### Step 1: Confirm Impact Scope

- Identify hostname, path, port, protocol, and client location.
- Check whether one or multiple hostnames are failing.
- Compare from multiple networks/vantage points.
- Identify whether errors began after a DNS, LB, firewall, route, controller, or certificate change.
- Check whether the service can fail over to a backup endpoint.

### Step 2: Check DNS

- Query `A`/`AAAA`/`CNAME`.
- Compare against the published endpoint.
- Check TTL and split-horizon behavior.
- Use `curl --resolve` to test the endpoint independently of DNS.
- Update records only after confirming the target IP is valid and the endpoint is healthy.

### Step 3: Check TCP and LoadBalancer

- Confirm the LoadBalancer has an IP/hostname.
- Confirm listeners on 80/443.
- Inspect target health and health checks.
- Inspect firewalls/security groups, route tables, and source ranges.
- Verify port mappings to the controller Service/Pod.

### Step 4: Check Ingress/Gateway

- Confirm controller/Gateway Pods are Ready.
- Check `IngressClass`/`GatewayClass`.
- Check host/path/listeners and route conditions.
- Cross-check the backend Service port.
- Inspect controller logs and events.

### Step 5: Check Service and Pods

- Check selector/labels.
- Check EndpointSlices and readiness.
- Check `targetPort` and process listener.
- Test from the controller's network context to the Service/Pod.
- Check NetworkPolicy and CNI if upstream connections are blocked.

### Step 6: Check TLS

- Determine where TLS terminates.
- Specify the exact SNI and hostname.
- Inspect the certificate actually presented on the wire.
- Verify SAN, `notBefore`/`notAfter`, issuer, and intermediate chain.
- Check backend TLS if re-encryption is used.
- Confirm the controller reloaded the updated certificate.

### Step 7: Controlled Recovery

- Fix only the failing layer.
- Apply changes incrementally so impact can be verified.
- If changing DNS, keep TTLs reasonable and prepare a rollback plan.
- If changing firewalls, open only the required source/destination/port tuples.
- If replacing certificates, verify key pair and chain before reloading.
- If modifying routes, verify host/path and backend ports in staging or canary when possible.

### Step 8: Verify and Close

- Test from an external client using the real hostname, without `-k`.
- Confirm DNS `A`/`AAAA` are correct.
- Confirm TCP and TLS succeed.
- Confirm HTTP status/body are valid.
- Confirm backends are healthy without rising error rates.
- Monitor logs, latency, 4xx/5xx, and LB health during stabilization.
- Record timeline, root cause, impact, and preventive measures.

## 15. Practical Example: Hostname Resolves Correctly, Yet HTTPS Returns 502

Users access `app.example.com`. DNS returns the expected LoadBalancer IP. TCP 443 opens and TLS completes with a valid certificate. However, the HTTP response is 502.

Analysis:

1. DNS is not the primary cause because the hostname resolves accurately.
2. Client-side TCP/TLS succeeded, so the public listener and front-end certificate appear functional.
3. 502 points to checking Ingress/Gateway and upstream backends.
4. Check whether the Ingress rule points to the right Service name and Service port.
5. Check whether EndpointSlices have Ready endpoints.
6. Check `targetPort` and whether the application is listening on that port.
7. Read controller logs to determine whether upstream saw connection refused, timeout, or TLS verification failure.
8. If the controller connects to the backend over HTTPS, check CA, SNI, and the backend certificate.
9. Test from the controller's network context to the Service.
10. Fix the mismatched mapping or backend protocol, then re-verify from an external client.

Do not swap the public certificate when the client-facing TLS handshake already succeeded and evidence points upstream.

## 16. Practical Example: Certificate Mismatches Hostname After Replacing LoadBalancer

After migrating a LoadBalancer, users accessing `api.example.com` receive a certificate for `default.example.net`.

Analysis:

- DNS may already point to the new endpoint.
- The new endpoint may be serving a default certificate because the SNI host is unconfigured or the Ingress/Gateway has not reconciled yet.
- The TLS Secret may be missing, in the wrong namespace, or unreadable by the controller.
- The listener may point to a different certificate.

Steps:

1. Run `openssl s_client` with `-servername api.example.com` to see what certificate the server actually returns.
2. Inspect SAN, issuer, and serial to identify which certificate is being served.
3. Inspect Ingress TLS `hosts` and `secretName`, or Gateway listener hostname/TLS reference.
4. Confirm the Secret exists in the right namespace and holds `tls.crt` and `tls.key`.
5. Check controller/Gateway conditions and reload logs.
6. Verify DNS does not still return old endpoints or multiple endpoints with mismatched certificates.
7. After fixing, verify each endpoint IP with the exact SNI, then re-test via normal DNS.

## 17. Mistakes to Avoid

- Checking only DNS without verifying TCP, TLS, and backends.
- Connecting directly by IP while forgetting the `Host` header/SNI, hitting the wrong virtual host.
- Assuming an open port 443 proves certificates and routes are valid.
- Using `curl -k` as TLS acceptance criteria.
- Confusing the Ingress resource with the Ingress Controller.
- Confusing the Ingress backend port with the Pod `targetPort`.
- Changing firewalls to allow-all as a quick test.
- Restarting all controllers before reading logs or identifying errors.
- Deleting Secrets/certificates without saving metadata and a rollback path.
- Ignoring `AAAA` records when clients may prefer IPv6.
- Assuming a LoadBalancer is healthy simply because it has an external IP.
- Failing to distinguish client-facing TLS termination from backend TLS.
- Changing multiple layers simultaneously, making root cause identification impossible.
- Exposing private keys, tokens, or sensitive data in logs/tickets.

## 18. Recurrence Prevention Checklist

- DNS `A`/`AAAA`/`CNAME` records have clear owners, TTLs, and change procedures.
- LoadBalancer health checks and 80/443 listeners are monitored.
- Firewalls/security groups permit only required sources, destinations, and ports.
- Controllers/Gateways have adequate replicas and PodDisruptionBudgets.
- `IngressClass`/`GatewayClass` and route ownership are clearly defined.
- Service selectors, ports, `targetPort`s, and EndpointSlices are monitored.
- Certificates have expiration alerts configured ahead of expiry.
- Certificate SANs, issuers, and chains are validated automatically.
- Renewal workflows verify the wire certificate after controller reload.
- TLS termination and upstream TLS architecture are documented.
- Synthetic checks run from outside the cluster for critical hostnames.
- Alerts distinguish DNS failures, TCP failures, TLS failures, 4xx/5xx, and backend health.
- Runbooks record diagnostic commands, stop conditions, rollbacks, and owners.
- Drill IP/LB migrations, certificate renewals, and backend endpoint failures in safe environments.

## 19. Self-Check

1. Why is it necessary to trace the full path from DNS to Pod when troubleshooting external cluster access failures?
2. How can `A` and `AAAA` records produce different failure modes?
3. Which errors does `curl --resolve` separate from one another?
4. Distinguish Service `port`, `targetPort`, `nodePort`, and `containerPort`.
5. Does an Ingress resource process traffic by itself? What component is required?
6. Which port of a Service does an Ingress backend port reference?
7. Why can a Service exist yet Ingress still return 503?
8. How does a TCP timeout differ from connection refused?
9. What roles do SNI and SAN play in TLS?
10. Why can the certificate in a Secret be valid while clients still receive a different certificate?
11. Distinguish TLS termination at the LoadBalancer vs. at Ingress.
12. When Ingress returns 502, what should be checked at the backend?
13. How can `externalTrafficPolicy: Local` impact health checks and traffic distribution?
14. Why is `curl -k` not proof that TLS has been fixed?
15. After replacing a certificate, what should be verified on the wire?

**Answer Guide:**

1. Requests traverse multiple layers; DNS, LB, firewalls, controllers, Services, endpoints, or Pods can each cause failures.
2. `A` points to IPv4, `AAAA` points to IPv6. A stale `AAAA` or broken IPv6 route can fail for some clients even when `A` is accurate.
3. `--resolve` bypasses DNS lookup for the given hostname/port while preserving the hostname in the URL, `Host` header, and SNI.
4. Service `port` is called by clients; `targetPort` is the endpoint port; `nodePort` is the node port for `NodePort`/`LoadBalancer` Services; `containerPort` is metadata in the Pod spec.
5. No. A deployed Ingress Controller matching the `IngressClass` is required.
6. The Ingress backend references the Service `port`, which the Service then maps to `targetPort`.
7. The Service may have no Ready endpoints, a wrong selector, a wrong `targetPort`, or backends unable to accept traffic.
8. Timeout usually means no response arrived before the wait elapsed; refused indicates an active rejection or no listener at the destination.
9. SNI tells the server which hostname the client wants so it can pick the right certificate; SAN lists the hostnames/IPs for which the certificate is valid.
10. The controller may not have reloaded, SNI/host rules may mismatch, an endpoint may hold multiple certificates, or TLS may terminate at a different LoadBalancer.
11. TLS termination at LoadBalancer decrypts at the LB; at Ingress it decrypts at the controller. The termination point determines where client-facing certificates must be installed and inspected.
12. Service/EndpointSlices, readiness, `targetPort`, process listeners, NetworkPolicy, controller logs, and upstream TLS if configured.
13. `Local` forwards only to local endpoints on the receiving node; health checks and target placement must align. `Cluster` can forward across nodes, though source IP may change depending on the dataplane.
14. `-k` skips certificate verification; it hides trust/hostname/expiry errors rather than fixing them.
15. The actual certificate presented by the server, SNI, SAN, chain, validity dates, issuer, and verification results from an external client.
