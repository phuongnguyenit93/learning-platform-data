# Troubleshooting TLS, Hostnames, Route Conditions, and Controller Configuration

In Kubernetes, an application with a `Running` Pod and an existing Service can still be unreachable via its domain name. A request from the Internet must pass through DNS, the connection entry point (load balancer or proxy address), TLS handshake, hostname/path routing rules, the Service, and finally Pod endpoints. A failure at any layer can appear externally as "cannot reach the website".

This lesson belongs to the **Infrastructure Troubleshooting** chapter of module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. The objective is to diagnose real incidents within Kubernetes **desired-state** orchestration: declaring resources is one step, the controller must accept them and program the data plane, and actual traffic must reach the workload. This approach applies when deploying, updating, monitoring, and safely troubleshooting clusters.

After this lesson, you will be able to:

- Distinguish failures across DNS resolution, TCP connectivity, TLS certificates, hostnames, routes, controllers, and backends.
- Read Gateway API `conditions`, inspect Ingress rules, and recognize `Admitted` in OpenShift Routes when using that platform.
- Verify whether a controller manages the right resources, has synced configuration, and has a working path to the Service/Pods.
- Execute an isolation workflow using `kubectl`, `curl`, `openssl`, and observable signals while avoiding unfounded configuration edits.

## 1. Request Path Model

```text
Client / browser
    |
    | DNS: app.example.com -> public address
    v
Load balancer / IP / firewall
    |
    | TCP 443 and TLS handshake (SNI = app.example.com)
    v
Ingress or Gateway data plane (proxy)
    |
    | HTTP Host / :authority, path, method, rules, filters
    v
Service: service port -> EndpointSlice
    |
    | ready endpoint, target port, network connectivity
    v
Pod / container / application
```

The **control plane** stores objects such as Ingress, Gateway, HTTPRoute, and Service; the **controller** watches them and translates them into live proxy or network infrastructure configuration; the **data plane** handles traffic. Therefore, `kubectl apply` succeeding only confirms the API server accepted the declaration—it **does not confirm the route was accepted by the controller or that users can reach the service**.

When TLS terminates at the proxy, certificate selection happens during the TLS handshake, before the proxy reads the HTTP request. **SNI** in TLS and `Host`/`:authority` in HTTP are two separate pieces of data. Sending only an HTTP `Host` header does not change SNI; this is a common reason hostname tests give misleading results.

Failure locations can be categorized in order:

| Layer | Question to Verify | Typical Evidence |
| --- | --- | --- |
| DNS | Does the domain point to the expected address? | `nslookup`, `dig`, A/AAAA/CNAME records |
| Network | Can the client reach TCP 80/443 at the entry point? | `curl -v`, LB listeners, firewalls, security groups |
| TLS | Is the certificate valid for SNI, validity period, and trust chain? | `openssl s_client`, TLS verification messages |
| Hostname/route | Do listener and rules match host, path, and namespace? | Ingress/Gateway/HTTPRoute spec and status |
| Controller | Did the controller accept the object and program the proxy? | class, `conditions`, events, controller logs |
| Backend | Does the Service have the right port, endpoints, and healthy Pods? | Service, EndpointSlice, readiness, Pod logs |

## 2. Identify the API and Controller in Use

Kubernetes supports multiple ways to serve HTTP(S) traffic; before editing configuration, determine **which resource actually controls the dataplane**:

| Mechanism | Primary Resources | How Controller Is Selected | Key Status Signals |
| --- | --- | --- | --- |
| Ingress (`networking.k8s.io/v1`) | `Ingress`, `IngressClass` | `spec.ingressClassName` and `IngressClass.spec.controller` | `status.loadBalancer`, events, controller logs; Ingress lacks standard `Accepted`/`ResolvedRefs` conditions like Gateway API |
| Gateway API (`gateway.networking.k8s.io/v1`) | `GatewayClass`, `Gateway`, `HTTPRoute` | `Gateway.spec.gatewayClassName` → `GatewayClass.spec.controllerName` | `Gateway.status.conditions`, `listeners[].conditions`, `HTTPRoute.status.parents[].conditions` |
| OpenShift Route (if using OpenShift) | `route.openshift.io/v1`, `Route` | OpenShift Router/IngressController | `Route.status.ingress[].conditions` with type `Admitted` |

Do not assume all three mechanisms exist in every cluster. Gateway API also requires CRDs and a compatible controller implementation; installing CRDs alone does not create a proxy. On OpenShift, `Route` is a distinct resource and is not synonymous with Gateway API's `HTTPRoute`.

```bash
kubectl config current-context
kubectl get ingressclass
kubectl get ingress -A
kubectl get gatewayclass
kubectl get gateway -A
kubectl get httproute -A
```

If `get gatewayclass`/`get httproute` returns "the server doesn't have a resource type", first check whether the cluster supports and has Gateway API installed; do not treat this as a fault in a workload served by Ingress. If the referenced `IngressClass`/`GatewayClass` is missing or its controller is down, the object may be valid YAML yet never reconciled.

## 3. Troubleshooting DNS and TLS Layer by Layer

### 3.1. Verify DNS and the entry-point address

Suppose clients report errors at `https://app.example.com`:

```bash
nslookup app.example.com
curl -vI https://app.example.com/
```

Compare the DNS address against the live address published by the controller/load balancer, such as `Ingress.status.loadBalancer.ingress` or `Gateway.status.addresses` **if the controller populates them**. Not every installation populates these fields; when empty, cross-check against a `LoadBalancer` Service, LB config, or real network details.

Note that an AAAA record can send clients over IPv6 while you only test IPv4. DNS caching and TTLs can also cause clients to see different addresses after an LB change. Use `curl -4` or `curl -6` to isolate address families when needed.

To test a specific IP while **preserving the exact SNI and HTTP Host**, use:

```bash
curl -v --resolve app.example.com:443:203.0.113.10 \
  https://app.example.com/health
```

`203.0.113.10` is a documentation example IP and must be replaced with the real IP. `--resolve` overrides name resolution only inside `curl`, without modifying real DNS. If `--resolve` succeeds while normal access fails, focus on DNS or network paths to the IP rather than editing routes right away.

### 3.2. Check the certificate by SNI

```bash
openssl s_client \
  -connect app.example.com:443 \
  -servername app.example.com \
  -verify_hostname app.example.com \
  -verify_return_error </dev/null
```

Inspect the certificate actually returned by the server, its validity dates, and its SANs:

```bash
openssl s_client -connect app.example.com:443 \
  -servername app.example.com </dev/null 2>/dev/null \
  | openssl x509 -noout -subject -issuer -dates -ext subjectAltName
```

Cases to distinguish:

- **Hostname mismatch:** SANs do not include `app.example.com`, or the proxy served a default certificate because SNI did not match a listener/TLS config. A `CN` alone does not replace SAN verification in modern hostname checks.
- **Expired/not yet valid:** `notAfter` has passed or `notBefore` is in the future; check client/server clocks and certificate renewal workflows.
- **Unknown CA/incomplete chain:** the client does not trust the CA, or the server omitted an intermediate chain certificate. Determine whether the fault lies in the trust store, certificate chain, or certificate issuance.
- **Handshake failure:** incompatible TLS versions/ciphers, listener, TLS policy, middlebox, or passthrough/termination mismatch. This is not necessarily a certificate error.
- **Wrong TLS termination point:** an external LB may terminate TLS before forwarding HTTP to the controller; in that topology, the certificate clients see belongs to the external LB, not necessarily the Secret referenced by Ingress/Gateway.

You may use `curl -vk ...` **strictly to separate certificate trust verification errors from routing errors**: `-k` skips certificate validation and is never an operational fix. After testing, re-verify using `curl -v` without `-k`.

For TLS termination using a Kubernetes Secret, verify the right namespace and Secret type:

```bash
kubectl -n demo get secret app-tls -o jsonpath='{.type}{"\n"}'
kubectl -n demo describe secret app-tls
```

TLS Secrets typically have `type: kubernetes.io/tls` with `tls.crt` and `tls.key` entries. Never paste private keys into logs, tickets, or public documents; avoid printing entire Secret payloads during troubleshooting. With Ingress, TLS Secrets are referenced in the Ingress's own namespace. With Gateway, `certificateRefs` also defaults to same-namespace resources; cross-namespace references require the appropriate Gateway API grant mechanism—typically `ReferenceGrant`—plus controller support.

### 3.3. Separate TLS, hostname, and path

A `curl` test that passes TLS and returns `404` proves connectivity and the TLS handshake succeeded beyond initial setup; **it does not prove the backend application received the request**. A `404` can come from a proxy default rule or from the application itself. Compare response bodies/headers and access logs on the proxy and Pod to distinguish them. When receiving `502`/`503`, check whether the proxy selected a backend, whether ready endpoints exist, connection/timeout errors, or upstream error responses.

## 4. Troubleshooting Hostnames and Routes in Gateway API

An `HTTPRoute` takes effect only when all conditions are satisfied simultaneously: `parentRefs` targets the right Gateway/listener, the listener permits the route kind, the namespace is allowed to attach, the route's hostnames **intersect** the listener's hostname, references are valid, and the controller programs the data plane.

Minimal example configuration to read and test in namespace `demo` (assuming Service `webapp` on port **8080**, TLS Secret `app-tls`, a valid GatewayClass, and DNS pointing to the entry point):

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: web-gateway
  namespace: demo
spec:
  gatewayClassName: replace-with-installed-class
  listeners:
    - name: https
      hostname: app.example.com
      port: 443
      protocol: HTTPS
      tls:
        mode: Terminate
        certificateRefs:
          - kind: Secret
            name: app-tls
---
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: web-route
  namespace: demo
spec:
  parentRefs:
    - name: web-gateway
      sectionName: https
  hostnames:
    - app.example.com
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /
      backendRefs:
        - name: webapp
          port: 8080
```

`replace-with-installed-class` must be replaced with a GatewayClass name **actively managed by a controller**. `backendRefs.port` is the **Service port**, not an arbitrary value copied from `containerPort`. In this example, Gateway and HTTPRoute share a namespace so attachment works under default listener rules; when separating namespaces, verify `allowedRoutes.namespaces`.

Inspect the spec and live status:

```bash
kubectl get gatewayclass
kubectl -n demo get gateway web-gateway -o yaml
kubectl -n demo get httproute web-route -o yaml
kubectl -n demo describe httproute web-route
kubectl -n demo get events --sort-by=.lastTimestamp
```

### 4.1. Reading `conditions` in context

Do not just search for a `True` string in the output. For HTTPRoute, read **the entry matching the specific controller and parent** under `status.parents[]`; for Gateway, read `status.conditions` and `status.listeners[]`:

| Where to Look | Common Condition | Meaning and Limitations |
| --- | --- | --- |
| `HTTPRoute.status.parents[].conditions` | `Accepted=True` | Controller accepted the route for that parent; does not verify requests reach the app |
| `HTTPRoute.status.parents[].conditions` | `ResolvedRefs=True` | Route references resolved validly by the controller; does not prove Pods are healthy or TLS is valid to clients |
| `Gateway.status.conditions` | `Accepted=True` | Controller accepted the Gateway configuration per GatewayClass |
| `Gateway.status.conditions` | `Programmed=True` | Controller reports the Gateway config is programmed into the data plane; live traffic must still be tested |
| `Gateway.status.listeners[].conditions` | `Accepted`, `ResolvedRefs`, `Programmed`, sometimes `Conflicted` | Per-listener state: config acceptance, TLS reference resolution, conflicts, and programming depending on controller/version |

Not every controller emits every condition at all times. Read `status`, `reason`, `message`, `lastTransitionTime`, and `observedGeneration` (when present). Compare `observedGeneration` against `metadata.generation`: if the controller has not observed the latest generation yet, an old `True` condition **does not reflect your recent edit**.

For example, when `HTTPRoute` shows `Accepted=False`, look for causes in parent/listener, hostname intersection, route kind, and `allowedRoutes`. When `ResolvedRefs=False`, check Service name, namespace, port, reference kind, and cross-namespace grants. When `Gateway Programmed=False` or conditions stop updating, check the controller, GatewayClass, proxy health, and reconciliation errors; an isolated `Gateway.status.addresses` entry does not guarantee listeners are receiving traffic.

### 4.2. Common matching errors

- Gateway listener expects `shop.example.com`, while HTTPRoute declares `api.example.com`: no hostname intersection to attach to that listener.
- `parentRefs.sectionName` points to listener `http`, while Gateway declares only `https`: wrong target listener.
- HTTPRoute is in namespace `team-a` and Gateway is in `edge`: route must declare `parentRefs.namespace: edge` and the listener must allow namespace `team-a` via `allowedRoutes`; do not assume permission just because both objects sit in the same cluster.
- Route references a backend Service in another namespace: beyond listener attachment permission, cross-namespace backend references require a `ReferenceGrant` in the **target namespace** per Gateway API rules.
- `backendRefs.port: 8080` while Service declares only `port: 80`: the controller cannot resolve the reference properly; even if Pods listen on 8080, the route must reference `Service.port`.
- Gateway has an `HTTP` listener on port 80 while users connect over HTTPS port 443: no TLS listener exists to serve that connection.

When multiple HTTPRoutes, broad/narrow hostnames, or overlapping paths exist, check precedence rules and controller behavior for your Gateway API implementation, then verify with live requests. Do not infer routing purely from resource names.

## 5. Troubleshooting Ingress and OpenShift Route

### 5.1. With Ingress

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: web-ingress
  namespace: demo
spec:
  ingressClassName: replace-with-installed-ingress-class
  tls:
    - hosts:
        - app.example.com
      secretName: app-tls
  rules:
    - host: app.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: webapp
                port:
                  number: 8080
```

Read the Ingress and its specified IngressClass:

```bash
kubectl get ingressclass -o yaml
kubectl -n demo describe ingress web-ingress
kubectl -n demo get ingress web-ingress -o yaml
```

Inspect `spec.rules[].host`, paths and `pathType`, Service port, `spec.tls[].hosts`, `secretName`, and confirm Ingress and Secret share the same namespace. `ingressClassName` must reference the class watched by the intended controller. Annotations for rewrites, HTTP→HTTPS redirects, backend protocols, timeouts, or TLS can be **controller-specific**: only draw conclusions after reading the docs and logs of your installed controller. Some controllers support a default IngressClass or accept Ingresses without a class; never assume all controllers behave identically.

Ingress lacks standardized route conditions like HTTPRoute; an `ADDRESS` shown in `kubectl get ingress` also does not prove certificates, paths, or endpoints work. Gather evidence from events, controller logs, and test requests.

### 5.2. With OpenShift Route, if used by the cluster

```bash
oc -n demo get route
oc -n demo describe route web
oc -n demo get route web -o yaml
```

Under `status.ingress[]`, `Admitted=True` indicates the corresponding router accepted the route. For `Admitted=False`, read `reason/message` and look for hostname collisions, router policies, or IngressController config issues. `Admitted=True` also **does not replace** certificate and backend checks.

Notably, OpenShift Routes support TLS termination modes such as `edge`, `reencrypt`, and `passthrough`. `edge` terminates TLS at the router; `reencrypt` opens a new TLS connection to the backend, requiring backend certificate verification checks; `passthrough` passes TLS untouched to the backend, so the router cannot route based on decrypted HTTP paths. Do not apply a "TLS terminates at the controller" assumption to every Route type.

## 6. Controller Not Reconciling: Where to Check?

The controller bridges desired state and live configuration. When routes or certificates are missing from the proxy, trace **class → controller process → listener/data plane configuration**:

1. **Select the right controller:** check `IngressClass.spec.controller` or `GatewayClass.spec.controllerName`, along with the class field on Ingress/Gateway.
2. **Is the controller running and authorized?** inspect controller Deployment/Pods in its installation namespace, RBAC warnings, and Secret/Route/Gateway read errors in logs.
3. **Was the configuration accepted?** read `conditions`, events, reconciliation logs, conflicting config errors, occupied ports, or invalid TLS Secrets.
4. **Is the proxy or public Service receiving traffic?** inspect the LB Service, port 443 listener, public address, target health checks, and firewalls/network policies as applicable.
5. **Are you looking at the right generation and cluster?** verify context/namespace, `metadata.generation` vs. `observedGeneration`, and rollout config version.

Baseline inspection commands once you have **confirmed the controller's exact namespace and Deployment name**:

```bash
kubectl -n <controller-namespace> get deploy,pods,svc
kubectl -n <controller-namespace> logs deploy/<controller-deployment> --since=15m
kubectl -n <controller-namespace> describe deploy <controller-deployment>
```

In these commands, `<...>` are placeholders to replace before running. Do not assume the controller lives in `kube-system`, is named `nginx`, or logs identically across products. If the controller runs multiple replicas, compare logs from the relevant replica and inspect the live proxy state.

**Common failure patterns:**

| Symptom | Where to Check First |
| --- | --- |
| No new conditions, stale `observedGeneration` | Controller not running, wrong class, resource not watched, or reconcile/RBAC error |
| `Gateway Accepted=False` | GatewayClass, Gateway config, policy, or controller feature support |
| Listener `ResolvedRefs=False` | TLS Secret or missing/disallowed reference |
| Route `Accepted=False` | Parent/listener, `allowedRoutes`, hostname, route kind |
| Route `ResolvedRefs=False` | Service/port/backendRef, cross-namespace permissions, ReferenceGrant |
| `Programmed=True` yet unreachable | DNS, LB, firewalls, TLS, live dataplane, or backend; conditions are not end-to-end tests |

## 7. Service and Pod: When the Route Looks Right but Errors Persist

Once TLS, listener, and route are valid, verify internal networking:

```bash
kubectl -n demo get svc webapp -o yaml
kubectl -n demo get endpointslice \
  -l kubernetes.io/service-name=webapp -o wide
kubectl -n demo get pods -o wide
kubectl -n demo describe svc webapp
```

Check `Service.spec.ports[].port` (the port the route targets), `targetPort` (the port forwarded to the Pod), selectors, and endpoint addresses. An empty EndpointSlice or unready endpoints usually result in no healthy backends. Verify label selectors match Pods, readiness probes pass, the application listens on the right address/port, and check restarts/CrashLoops, NetworkPolicies, and pod-to-pod connectivity. For Services without selectors, endpoints may be managed manually; inspect the live configuration.

When you need to verify directly that the application responds through the Service without traversing ingress, you can open a diagnostic port-forward session:

```bash
kubectl -n demo port-forward svc/webapp 18080:80
# In another terminal:
curl -v http://127.0.0.1:18080/health
```

This test **bypasses** public DNS, proxy TLS, and Ingress/Gateway rules. If port-forward succeeds while the public URL fails, focus on layers in front of the Service. Conversely, a failing port-forward does not automatically prove Gateway failure; inspect Service ports, Pods, and the application first.

## 8. Quick Symptom Lookup Table

| Client-Side Symptom | Likely Cause | Check to Confirm |
| --- | --- | --- |
| `NXDOMAIN` / fails to resolve | Missing/wrong DNS record, different resolver | `nslookup`, DNS zone, A/AAAA/CNAME |
| TCP timeout or connection refused | Wrong address, LB/listener, firewall, network path | `curl -v`, actual IP, LB targets, port 443 |
| Certificate issued for wrong domain | Wrong SNI or TLS Secret/listener, LB using a different cert | `openssl -servername`, SANs, TLS termination point |
| Certificate expired / untrusted CA | Renewal/chain/trust store issue | `notBefore/notAfter`, issuer, verification output |
| TLS OK yet HTTP `404` | Host/path mismatch or app returns `404` itself | Route spec, request URL, proxy/app access logs |
| HTTP `421` | Potential authority/SNI mismatch or proxy host routing rule | SNI, `Host`, proxy config and logs |
| HTTP `502`/`503` | Upstream connection error, missing/unhealthy endpoints, timeout | Controller/proxy logs, Service, EndpointSlice, readiness |
| Only some clients fail | DNS caching, IPv4/IPv6, CA store, or multi-node load balancing | Compare resolvers, `curl -4/-6`, IPs, and certs across entry points |
| `HTTPRoute Accepted=False` | Invalid parent/listener/hostname/namespace | `status.parents[]` `reason/message`, listener spec |
| `HTTPRoute ResolvedRefs=False` | Invalid backendRef/ReferenceGrant/service port | `backendRefs`, Service port, reference permissions |

HTTP status codes are **directional** signals, not absolute rules identifying the root cause: different controllers and applications return different codes. Always combine Kubernetes status with observations along the request path.

## 9. Repeatable Troubleshooting Workflow

Apply the following sequence for a specific hostname and timestamp. Record context, namespace, URL, time, outcome, and any request ID provided by the system for log correlation.

1. **Controlled reproduction:** run `curl -vI https://<hostname>/...`; record DNS IP, TLS error, or HTTP status; if `HEAD` is unsupported by the application, test with `GET`.
2. **Isolate DNS from proxy:** test `curl --resolve` against a verified entry-point IP; compare results and consider IPv4/IPv6.
3. **Isolate TLS from HTTP:** check SNI, chain, SANs, expiry, and termination point with `openssl s_client`; do not leave `-k` in final verification tests.
4. **Cross-check declarations:** confirm Ingress vs. Gateway/HTTPRoute vs. OpenShift Route; inspect hosts, paths, listeners, TLS Secrets, namespaces, and classes.
5. **Read controller feedback:** inspect conditions for the exact parent/listener, `reason/message`, generation, events, and logs to confirm controller acceptance/programming.
6. **Check backend:** match Service port, targetPort, endpoint readiness, Pods, and network policies; use port-forward where appropriate to isolate the application.
7. **Minimal edit and end-to-end verification:** fix the managed configuration source, wait for reconciliation, re-read conditions/status, and retest both TLS and HTTP along the original client path.

### Sample Scenario A: Route accepted yet backend fails to resolve

Suppose an operator observes `HTTPRoute.status.parents[]` showing `Accepted=True`, `ResolvedRefs=False`. `reason/message` states the backend port was not found. The route declares:

```yaml
backendRefs:
  - name: webapp
    port: 8080
```

However, `kubectl -n demo get svc webapp -o yaml` shows:

```yaml
spec:
  ports:
    - port: 80
      targetPort: 8080
```

Here `HTTPRoute.backendRefs.port` must be **80** because that is the Service port; `targetPort: 8080` is handled by the Service. Change `backendRefs.port: 80` in the source manifest, apply via your system's workflow, and confirm `ResolvedRefs` turns `True` on the new generation and live requests succeed. No change to the container port is needed if the application already listens on 8080.

### Sample Scenario B: TLS reports wrong certificate even though route is `Accepted=True`

Clients call `https://app.example.com`, and the returned certificate contains only SAN `old.example.com`. Running `openssl s_client -servername app.example.com` confirms the proxy is serving the wrong certificate. `HTTPRoute` `Accepted=True` only indicates the route was accepted—**it does not validate the certificate seen by clients**. Determine whether TLS terminates at the Gateway/Ingress or an upstream LB, then inspect listener hostnames, the referenced Secret, and certificate mapping at the actual termination point. Once corrected, re-verify using both `openssl -verify_hostname` and `curl` without `-k`.

## 10. Safe Operational Principles and Self-Practice

Prefer `get`, `describe`, `logs`, request checks, and state comparisons before making edits. In GitOps environments, update manifests in the managed source repository and let the controller reconcile; editing live cluster resources directly may be overwritten by sync tools. Scope tests by namespace/hostname and record baseline config before changing anything; avoid deleting/restarting controllers, disabling TLS verification, or opening `allowedRoutes` to all namespaces just to "test faster". Keep manifest rollback ready in case a change affects other hostnames sharing the listener.

Test yourself with these three questions:

1. Why are a successful `kubectl apply` and `Gateway Programmed=True` still insufficient to conclude a website is working? List at least four layers outside the Gateway that must be verified.
2. An `HTTPRoute` in namespace `team-a` references Gateway `edge/public` and Service `payments` in `team-b`. Which two authorization mechanisms may need inspection, and on which sides?
3. Why can `curl -H 'Host: app.example.com' https://203.0.113.10` produce a different result from `curl --resolve app.example.com:443:203.0.113.10 https://app.example.com`?

**Diagnosis completion criteria:** confirm DNS resolves correctly, connectivity and TLS validate against the hostname, listener/route are programmed by the controller at the current generation, the backend has healthy endpoints, and live client requests receive the expected response. This evidence chain is required to close a Kubernetes infrastructure incident rather than stopping at a `Running` Pod.
