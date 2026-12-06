# Service Has No Endpoints Due to Misconfigured Selector, Readiness, or Ports

## Objectives

In Kubernetes, a **Service** provides a stable access address for a group of Pods, while **EndpointSlice** describes the backends that the Service can use. When an application accessing a Service times out, receives `Connection refused`, or the dashboard shows `Endpoints: <none>`, you need to determine clearly where the error comes from before changing configuration.

This lesson belongs to the **Infrastructure Troubleshooting** chapter, tied to the objectives of deploying, monitoring, and troubleshooting Kubernetes workloads according to desired-state principles and safe operations. After this lesson, you will be able to:

- Trace **Service → selector → Pod → readiness → EndpointSlice → application port**.
- Distinguish between a Service not selecting any Pods, Pods being selected but not Ready, and a Service selecting the right Pods but forwarding to the wrong port.
- Use `kubectl get`, `describe`, `jsonpath`, logs, and in-cluster connectivity tests to verify each hypothesis.
- Read EndpointSlice `ready`, `serving`, and `terminating` fields rather than looking only at a single `ENDPOINTS` column.
- Fix the issue at the appropriate source manifest/controller, verify the actual traffic path, and minimize risky changes.

## 1. How Do Service, EndpointSlice, and Pod Relate to Each Other?

For a Service with `spec.selector`, Kubernetes finds **Pods in the same namespace** whose labels match the selector, and then the EndpointSlice controller creates/updates the Service's EndpointSlices. Readiness status and port configuration affect the published endpoints and routing to them.

```mermaid
flowchart LR
    U["In-cluster client"] --> S["Service: demo-svc<br/>ClusterIP:8080"]
    S --> E["EndpointSlice<br/>addresses, ports, conditions"]
    E --> P1["Pod A<br/>app=demo, Ready=True"]
    E -. "not ready: does not serve normal traffic" .-> P2["Pod B<br/>app=demo, Ready=False"]
    P1 --> C1["Container / process<br/>listening on port 80"]
```

You need to distinguish between these components:

| Component | Responsibility | Fields to Inspect |
| --- | --- | --- |
| Service | Stable access address and port; selects Pods when a selector is present | `spec.selector`, `spec.ports`, `spec.type` |
| Pod | Carries labels and workload readiness status | `metadata.labels`, `status.conditions`, `status.containerStatuses` |
| EndpointSlice | Represents backend endpoints and ports for the Service | `metadata.labels["kubernetes.io/service-name"]`, `endpoints[].addresses`, `endpoints[].conditions`, `ports[]` |
| Container | Runs the application and declares named ports (if used) | `spec.containers[].ports`, readiness probe, logs |
| Application | Actually opens a socket/listens and responds to requests | Bind address, port, HTTP path, logs, health check |

**Common pitfall:** a wrong `targetPort` number usually **does not make Pods disappear from EndpointSlice**. A Service can still have a Ready endpoint address while forwarding traffic to a port where no application is listening, causing connection errors. If you use a **named targetPort** that does not match the port name declared on the Pod, port resolution may fail to produce a valid backend port for the Service. Therefore, you must check **EndpointSlice addresses, conditions, and ports** instead of lumping every symptom under "no endpoints".

Several exceptions to recognize:

- A Service **without a selector** does not automatically create EndpointSlices from Pods; endpoints may be managed manually or by another controller.
- A Service with `type: ExternalName` returns a DNS CNAME for an external name and does not behave like a standard Pod-selecting Service.
- A Headless Service (`clusterIP: None`) has no ClusterIP virtual IP, but can still use EndpointSlice to publish backend addresses.
- An EndpointSlice can contain endpoints with `ready=false`. That **does not mean** the Service has a backend ready to serve normal traffic.

## 2. Isolate Symptoms Before Fixing

Different messages are often conflated in practice:

| Symptom | Evidence to Collect | Initial Hypothesis |
| --- | --- | --- |
| `kubectl describe service` shows `Endpoints: <none>` | Check selector, Pod labels, readiness, EndpointSlice | No matching Pods or no endpoints considered ready |
| No EndpointSlice exists for the Service | Check Service type, selector, and namespace | No Pods selected, Service has no selector, or controller has not converged yet |
| EndpointSlice has addresses but `ready=false` | Pod conditions, probes, container state | Pod is selected but not yet ready |
| EndpointSlice has `ready=true` but HTTP fails | `Service.port/targetPort`, EndpointSlice ports, application socket | Wrong port, wrong protocol, or application/network error |
| DNS does not resolve Service name | DNS, namespace/FQDN, whether Service exists | Wrong name, wrong namespace, or CoreDNS issue |
| Only some clients/Nodes fail to connect | NetworkPolicy, traffic policy, dataplane | Routing, policy, or Node-scoped restriction |

First confirm the context and namespace:

```bash
kubectl config current-context
kubectl cluster-info
kubectl get namespace
kubectl get service -n shop
kubectl get pods -n shop -o wide
```

In the examples, `shop` is an illustrative namespace; `orders-svc` is the Service and `app=orders` is an assumed label. Replace them with your system's actual names and selectors.

### A minimal diagnostic command sequence

```bash
# 1. Does the Service exist? What are its selector and ports?
kubectl get service orders-svc -n shop -o yaml
kubectl describe service orders-svc -n shop

# 2. What is in the EndpointSlices attached to the Service?
kubectl get endpointslices -n shop \
  -l kubernetes.io/service-name=orders-svc -o wide

# 3. Which Pods match the selector?
kubectl get pods -n shop -l app=orders --show-labels -o wide

# 4. Why is the Pod not Ready?
kubectl describe pod <pod-name> -n shop
```

**Do not assume the label `app=orders` by default.** Check the actual `.spec.selector` from the Service; a selector can contain multiple key/value pairs. In a multi-namespace environment, a Service selects Pods **within the Service's own namespace**—it will not select Pods in another namespace just because the labels match.

When reading data via `kubectl`, RBAC permissions may allow viewing only certain resources. Check access permissions if you encounter `Forbidden`:

```bash
kubectl auth can-i get services -n shop
kubectl auth can-i list pods -n shop
kubectl auth can-i list endpointslices.discovery.k8s.io -n shop
```

## 3. Branch A — Service Selector Does Not Match Pod Labels

### 3.1. Verify labels on both sides

Example Service:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-svc
  namespace: shop
spec:
  selector:
    app: orders-api
    tier: backend
  ports:
    - name: http
      port: 80
      targetPort: http
```

Running Pod has labels:

```yaml
metadata:
  labels:
    app: orders
    tier: backend
```

The Service requires **both** `app=orders-api` and `tier=backend`, whereas the Pod carries `app=orders`. No Pod satisfies the condition, so the Service has no backend selected from this Pod.

Inspect selector and labels:

```bash
kubectl get service orders-svc -n shop \
  -o jsonpath='{.spec.selector}{"\n"}'

kubectl get pods -n shop --show-labels

# For the example selector above
kubectl get pods -n shop -l app=orders-api,tier=backend -o wide
```

If the selector does not match, the Pod filtering command returns an empty list, while `kubectl get pods -n shop` may still show Pods running normally.

### 3.2. Check the label owner before fixing

Pod labels are created from `spec.template.metadata.labels` of a Deployment/StatefulSet/DaemonSet/Job. If a controller creates the Pods, modifying a Pod directly may not persist.

```bash
kubectl get deployments -n shop --show-labels
kubectl get deployment <deployment-name> -n shop -o yaml
kubectl get pod <pod-name> -n shop \
  -o jsonpath='{range .metadata.ownerReferences[*]}{.kind}{"/"}{.name}{"\n"}{end}'
```

Choose a deliberate fix: update the Service selector to point to the intended group of Pods, or fix the controller's Pod template/labels if the workload labels themselves are wrong. Always confirm that changing the selector does not accidentally include Pods from another workload into the Service.

**Note:** A Service selector cannot select Pods across namespaces. If an application needs to call a Service in another namespace, use the target Service's fully qualified DNS name (if permitted), e.g., `orders-svc.shop.svc.cluster.local`, rather than trying to create a cross-namespace selector.

## 4. Branch B — Pod Is Selected but Not Ready

Once the selector matches, a Pod may still be published in an EndpointSlice with `conditions.ready=false`; a standard Service should not send traffic to an endpoint that is not ready.

### 4.1. Check Pod readiness

```bash
kubectl get pods -n shop -l app=orders-api -o wide
kubectl describe pod <pod-name> -n shop

kubectl get pod <pod-name> -n shop \
  -o jsonpath='{range .status.conditions[*]}{.type}{"="}{.status}{" "}{.reason}{" "}{.message}{"\n"}{end}'
```

A `Running` Pod is **not necessarily** `Ready=True`. Key conditions to inspect include `Ready`, `ContainersReady`, `Initialized`, and `PodScheduled`. When `Ready=False`, inspect the reason/message and events in `describe pod`.

Common causes:

| Scenario | Signs | Next Check |
| --- | --- | --- |
| Readiness probe uses wrong path/port | `Unhealthy` event, probe failure | `readinessProbe.httpGet` or `tcpSocket`, application port |
| Application has not finished initializing | Pod running but `Ready=False` initially | Startup time, dependencies, application logs |
| Container restarting repeatedly | `CrashLoopBackOff`, increasing `Restart Count` | `kubectl logs --previous`, `Last State`, exit code |
| Missing configuration or Secret | `CreateContainerConfigError`, startup error | ConfigMap/Secret refs, env/volume, Events |
| Custom readiness gate not satisfied | `Ready=False` even though container may be ready | `spec.readinessGates` and Pod conditions |
| Pod is terminating | EndpointSlice may show `terminating=true`, `ready=false` | Deletion timestamp, rollout, `serving` |

Fetch logs for a specific container when needed:

```bash
kubectl logs <pod-name> -n shop -c app --tail=100 --timestamps=true

# When the container has restarted and logs from the previous run are still available
kubectl logs <pod-name> -n shop -c app \
  --previous --tail=100 --timestamps=true
```

If the Pod has sidecars, use `-c` to select the right container; application logs and proxy logs can reflect different causes.

### 4.2. How does EndpointSlice represent readiness?

EndpointSlices are filtered by the `kubernetes.io/service-name` label. You can view the full output:

```bash
kubectl get endpointslices -n shop \
  -l kubernetes.io/service-name=orders-svc -o yaml
```

Abbreviated example:

```yaml
apiVersion: discovery.k8s.io/v1
kind: EndpointSlice
metadata:
  labels:
    kubernetes.io/service-name: orders-svc
addressType: IPv4
ports:
  - name: http
    protocol: TCP
    port: 8080
endpoints:
  - addresses:
      - 10.42.1.19
    conditions:
      ready: false
      serving: false
      terminating: false
```

In this example, the backend address **does exist**, but the Pod is not ready yet. Do not assume non-empty `addresses` means connections will succeed.

Common meanings of EndpointSlice conditions:

- `ready`: whether the endpoint is ready to receive normal traffic. This value can be affected by terminating state and certain Service options.
- `serving`: helps express readiness to serve even while an endpoint is terminating; especially useful when evaluating traffic draining.
- `terminating`: whether the endpoint belongs to a Pod currently in termination.

Condition fields may not be populated in every object/version; omitted values carry default API semantics. When a Service enables `spec.publishNotReadyAddresses`, readiness on EndpointSlice is interpreted specially and endpoints may be published as ready even when Pods fail their readiness probes. Do not enable this option as a "quick fix" for failing probes; it can send traffic to an application that is genuinely not ready.

To quickly inspect endpoints, ports, and conditions without reading the full YAML:

```bash
kubectl get endpointslices -n shop \
  -l kubernetes.io/service-name=orders-svc \
  -o jsonpath='{range .items[*]}{"SLICE "}{.metadata.name}{"\n"}{range .ports[*]}{"  port="}{.port}{" name="}{.name}{" protocol="}{.protocol}{"\n"}{end}{range .endpoints[*]}{"  addresses="}{.addresses}{" ready="}{.conditions.ready}{" serving="}{.conditions.serving}{" terminating="}{.conditions.terminating}{"\n"}{end}{end}'
```

When a Service has multiple EndpointSlices, you must inspect **all** of its Slices. Do not assume there is only one EndpointSlice or one endpoint.

## 5. Branch C — Wrong Service Port or Application Port

Even when the selector matches and the Pod is Ready, requests can still fail if the port configuration does not match the socket the application is listening on.

### 5.1. Distinguish port types

Example:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-svc
  namespace: shop
spec:
  selector:
    app: orders-api
  ports:
    - name: http
      port: 80
      targetPort: web
      protocol: TCP
```

Selected Pod:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: orders-example
  namespace: shop
  labels:
    app: orders-api
spec:
  containers:
    - name: app
      image: nginx:stable-alpine
      ports:
        - name: web
          containerPort: 80
          protocol: TCP
```

| Field | Meaning |
| --- | --- |
| `Service.spec.ports[].port` | Port clients use on the Service address, e.g., `orders-svc:80` |
| `Service.spec.ports[].targetPort` | Target port on the Pod; can be a **number** (`8080`) or a **name** (`web`) |
| `Pod.spec.containers[].ports[].name` | Port name used for resolving a named `targetPort` |
| `Pod.spec.containers[].ports[].containerPort` | Declares the container port number; does not open a socket by itself |
| `Service.spec.ports[].nodePort` | Port on the Node for applicable Service types; does not replace `targetPort` |

With `targetPort: web`, the name `web` must be declared properly on the selected Pod. With a **numeric** `targetPort: 8080`, Kubernetes does not require `containerPort: 8080` to be declared in the Pod spec; however, **the application must still actually listen on 8080**.

### 5.2. Check all three port layers

```bash
# Service port, protocol, targetPort
kubectl get service orders-svc -n shop -o yaml

# Container ports declared in the Pod
kubectl get pod <pod-name> -n shop \
  -o jsonpath='{range .spec.containers[*]}{.name}{"\n"}{range .ports[*]}{"  "}{.name}{":"}{.containerPort}{"/"}{.protocol}{"\n"}{end}{end}'

# Actual backend ports published by EndpointSlice
kubectl get endpointslices -n shop \
  -l kubernetes.io/service-name=orders-svc -o yaml
```

When `targetPort` is a misspelled name, the EndpointSlice controller may fail to resolve the corresponding backend port from the Pod; inspect the EndpointSlice `ports` field and actual endpoint state. When `targetPort` is a wrong number, EndpointSlice may still show a `ready=true` address with the wrong port; connections will fail if the application is not listening there.

Verify the application via logs or direct testing to the Pod where permitted, then compare with accessing through the Service. Note that connection errors can also stem from HTTP/HTTPS protocol mismatch, the application binding only to `127.0.0.1` inside the container, NetworkPolicy, sidecar proxy, or dataplane; do not blame everything on `targetPort` without sufficient evidence.

**Distinction examples:**

| Observed Data | Meaning |
| --- | --- |
| Service `port: 80`, `targetPort: 8081`; Pod Ready, process listening on `8080` | Endpoint may still be ready; connecting to `service:80` forwards to `pod:8081` and fails |
| Service `targetPort: http`; Pod declares only port named `web` | Name mismatch; named `targetPort` resolution has an issue |
| Service `port: 8080`, `targetPort: web`; Pod declares `web:80` and nginx listens on `80` | Valid configuration: client uses Service port `8080` to reach Pod port `80` |

## 6. Step-by-Step Investigation Workflow

```mermaid
flowchart TD
    A["Service returns error / reports no endpoints"] --> B["Confirm context, namespace,<br/>Service type, selector, ports"]
    B --> C{"Does Service have a selector?"}
    C -- "No" --> C0["Check ExternalName or<br/>EndpointSlice managed by another system"]
    C -- "Yes" --> D{"Do Pods match<br/>all labels?"}
    D -- "No" --> E["Fix selector / Pod template<br/>for the right workload"]
    D -- "Yes" --> F{"Is Pod Ready<br/>and not terminating?"}
    F -- "No" --> G["Check conditions,<br/>probes, Events, logs"]
    F -- "Yes" --> H["Check EndpointSlice<br/>addresses / ports / conditions"]
    H --> I{"Do target port and protocol<br/>match application?"}
    I -- "No" --> J["Fix targetPort, port name,<br/>or application config"]
    I -- "Yes" --> K["Check DNS, in-cluster test,<br/>NetworkPolicy, dataplane"]
    E --> V["Observe convergence then retest"]
    G --> V
    J --> V
    K --> V
```

Practical sequence:

1. **Identify:** record Service, namespace, cluster context, address/port used by the client, and failure timestamp.
2. **Check selector:** list Pods matching the selector; compare labels on the Pod/controller.
3. **Check readiness:** if matching Pods exist, inspect `Ready`, Events, probes, container state, and logs.
4. **Check EndpointSlice:** filter by `kubernetes.io/service-name`; inspect addresses, `ready`/`serving`/`terminating`, and `ports`.
5. **Check ports:** cross-check `port`, `targetPort`, container port name, protocol, and the port the application is actually listening on.
6. **Check connectivity:** compare calling the Pod directly (when appropriate) with calling the Service; isolate application, Service/dataplane, and DNS.
7. **Fix at the source:** update the manifest/controller or the configuration source managed by your organization; wait for the controller to update EndpointSlice.
8. **Verify:** Pod is Ready, EndpointSlice has appropriate backends, and client requests succeed; continue monitoring after the fix.

When investigating in production, prefer read-only commands; record outputs before making changes. Do not use `publishNotReadyAddresses` or open all NetworkPolicies just to make symptoms disappear.

## 7. Hands-On Lab: Reproducing All Three Scenarios

This lab creates an Nginx Deployment and two Services in the `service-debug-lab` namespace. It reproduces **wrong selector**, **Pod not Ready**, and **wrong targetPort** in independently testable steps. Run this only on a learning cluster where you are authorized to create resources.

### 7.1. Create resources

```bash
kubectl create namespace service-debug-lab
```

Save the following content as `service-debug-lab.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: demo-web
  namespace: service-debug-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: demo-web
  template:
    metadata:
      labels:
        app: demo-web
    spec:
      containers:
        - name: nginx
          image: nginx:stable-alpine
          ports:
            - name: http
              containerPort: 80
              protocol: TCP
          env:
            - name: READY
              value: "no"
          readinessProbe:
            exec:
              command:
                - /bin/sh
                - -c
                - 'test "$READY" = "yes"'
            initialDelaySeconds: 2
            periodSeconds: 3
---
apiVersion: v1
kind: Service
metadata:
  name: demo-svc
  namespace: service-debug-lab
spec:
  selector:
    app: does-not-match
  ports:
    - name: http
      port: 8080
      targetPort: http
      protocol: TCP
---
apiVersion: v1
kind: Service
metadata:
  name: demo-svc-bad-port
  namespace: service-debug-lab
spec:
  selector:
    app: demo-web
  ports:
    - name: http
      port: 8080
      targetPort: 8081
      protocol: TCP
```

`demo-svc` initially has a wrong selector, while `demo-svc-bad-port` selects the right Pod but configures the wrong target port. The `READY=no` variable causes the readiness probe to fail even though the Nginx process is running.

```bash
kubectl apply -f service-debug-lab.yaml

kubectl get deployment -n service-debug-lab
kubectl get pods -n service-debug-lab --show-labels
kubectl get service -n service-debug-lab
```

### 7.2. Scenario 1 — No Pods match the selector

```bash
kubectl describe service demo-svc -n service-debug-lab

kubectl get pods -n service-debug-lab \
  -l app=does-not-match

kubectl get endpointslices -n service-debug-lab \
  -l kubernetes.io/service-name=demo-svc -o yaml
```

Expected: filtering with `app=does-not-match` returns no Pods, and `demo-svc` has no selected backends. Fix **only inside the lab namespace**:

```bash
kubectl set selector service/demo-svc \
  -n service-debug-lab app=demo-web
```

After fixing, the Service begins selecting the `demo-web` Pod. However, the Pod is still not Ready, so do not conclude traffic has recovered yet. In declarative management systems such as GitOps, synchronize this fix back to the source manifest; re-applying the original lab file would bring the wrong selector back.

### 7.3. Scenario 2 — Correct selector but failing readiness

```bash
kubectl get pods -n service-debug-lab \
  -l app=demo-web -o wide

kubectl describe deployment demo-web -n service-debug-lab

kubectl get endpointslices -n service-debug-lab \
  -l kubernetes.io/service-name=demo-svc -o yaml
```

Expected: the Pod has matching labels and the Nginx container is running, but the Pod shows `Ready=False` because the readiness probe checks the `READY` variable. EndpointSlice may contain the Pod's address with `ready=false`; some dashboards display the list of ready backends as empty.

Fix the root cause in the **Deployment template**:

```bash
kubectl set env deployment/demo-web \
  -n service-debug-lab READY=yes

kubectl rollout status deployment/demo-web \
  -n service-debug-lab --timeout=180s

kubectl get pods -n service-debug-lab -l app=demo-web

kubectl get endpointslices -n service-debug-lab \
  -l kubernetes.io/service-name=demo-svc -o yaml
```

Once the new Deployment becomes ready, `demo-svc`'s EndpointSlice will reflect the ready endpoint (wait for controller convergence if just updated). Nginx listens on port 80, and Service `demo-svc` forwards from port 8080 to the named targetPort `http`, i.e., container port 80.

### 7.4. Scenario 3 — Ready endpoint but Service points to wrong targetPort

Once the Pod is Ready, inspect the second Service:

```bash
kubectl get service demo-svc-bad-port \
  -n service-debug-lab -o yaml

kubectl get endpointslices -n service-debug-lab \
  -l kubernetes.io/service-name=demo-svc-bad-port -o yaml
```

Expected: Service `demo-svc-bad-port` has the right selector and a Ready endpoint, but `targetPort: 8081` while Nginx listens on port `80`. EndpointSlice may display port `8081`. This demonstrates that **a non-empty endpoint does not guarantee connectivity will succeed**.

Test from a temporary client Pod in the same namespace using BusyBox with `wget`:

```bash
# Correct path: Service 8080 -> Pod 80
kubectl run netcheck-ok -n service-debug-lab \
  --rm -i --restart=Never --image=busybox:1.36 -- \
  wget -qO- -T 5 http://demo-svc:8080/

# Broken path: Service 8080 -> Pod 8081
# This command is expected to fail with a connection error
kubectl run netcheck-bad -n service-debug-lab \
  --rm -i --restart=Never --image=busybox:1.36 -- \
  wget -qO- -T 5 http://demo-svc-bad-port:8080/
```

If cluster DNS behaves unusually or the command needs to pull an uncached image, inspect the client Pod and Events before concluding the error is on the Service. Do not infer a port error from the failure of a diagnostic Pod that hasn't even started running.

To fix the misconfigured Service, update `demo-svc-bad-port`'s declarative manifest to:

```yaml
spec:
  ports:
    - name: http
      port: 8080
      targetPort: http
      protocol: TCP
```

For the lab, you can edit the Service directly with:

```bash
kubectl edit service demo-svc-bad-port -n service-debug-lab
```

Change only `targetPort: 8081` to `targetPort: http`, save, then inspect EndpointSlice and rerun the client test. In GitOps/Helm environments, edit the **managed configuration source** to avoid reconciliation reverting the bad value.

### 7.5. Verification and cleanup

```bash
kubectl get pods -n service-debug-lab -o wide
kubectl get service -n service-debug-lab

kubectl get endpointslices -n service-debug-lab \
  -l kubernetes.io/service-name=demo-svc

kubectl get endpointslices -n service-debug-lab \
  -l kubernetes.io/service-name=demo-svc-bad-port
```

Expected state after fixes: Services select the right Pods, Pods are Ready, and both Services have valid backend ports. HTTP tests from the client Pod should succeed.

Clean up the lab resources you created:

```bash
kubectl delete deployment demo-web -n service-debug-lab
kubectl delete service demo-svc demo-svc-bad-port -n service-debug-lab
kubectl delete namespace service-debug-lab
```

Only delete the namespace if you created it specifically for this lab and it contains no resources that need to be kept.

## 8. Further Diagnosis When Endpoints Look Right but the App Still Fails

If the selector matches, Pod is `Ready=True`, and EndpointSlice has valid ports, inspect layer by layer to narrow down hypotheses:

| Observation | Investigation Direction |
| --- | --- |
| Service name does not resolve | Check namespace, FQDN, and CoreDNS; `<svc>.<ns>.svc.cluster.local` |
| Client resolves IP but times out | NetworkPolicy, CNI, kube-proxy/dataplane, routes, firewall, app bind address |
| Client receives `Connection refused` | Check application socket, port/protocol, listening process, sidecar |
| HTTP `404` or `503` | App route, reverse proxy, Ingress/Gateway, endpoint health, upstream |
| Only traffic from outside the cluster fails | Ingress/Gateway/LoadBalancer/NodePort, TLS, external routes |
| Only one Node experiences errors | Local traffic policy, node dataplane, CNI, endpoint distribution |
| UI shows `Endpoints` empty while EndpointSlice has data | Check readiness, how the UI aggregates data, and controller state; prefer the EndpointSlice API |

You can compare direct Pod access vs. Service access using `kubectl port-forward` when authorized, but remember that **port-forward can bypass part of the normal Service network path**:

```bash
# Run in a separate terminal, replacing with actual Pod name and port
kubectl port-forward -n shop pod/<pod-name> 18080:80
```

Access `http://127.0.0.1:18080/` from the machine running the command to test the app. If port-forward succeeds while the Service fails, focus on Service/EndpointSlice, DNS, NetworkPolicy, and the dataplane. This result alone does not prove which exact component is broken.

### Operational details often overlooked

- A Service can have **multiple EndpointSlices**, especially when there are many Pods, multiple ports, or multiple address families. Do not rely on a single Slice.
- Events can be aggregated or expire; seeing no warning Events does not mean the entire configuration is valid.
- Both a misconfigured probe and an actually broken application can result in `Ready=False`. Check the health endpoint/port, dependencies, and logs before relaxing probes.
- Distinguish `Ready` on the Pod from `ready` in EndpointSlice, especially for terminating endpoints and Services with `publishNotReadyAddresses`.
- With `externalTrafficPolicy: Local` or `internalTrafficPolicy: Local`, traffic serving capability may depend on ready endpoints **per Node**, even when the Service still has ready endpoints elsewhere.
- Before changing a selector, compare labels across **all** Pods in the namespace to avoid accidentally routing another workload into production traffic.

## 9. Checklist and Command Summary

| Question | Command |
| --- | --- |
| Which Pods does the Service select? | `kubectl get svc <svc> -n <ns> -o yaml` |
| Which Pods match the labels? | `kubectl get pods -n <ns> -l key=value --show-labels` |
| Why is the Pod not Ready? | `kubectl describe pod <pod> -n <ns>` |
| Which addresses, conditions, and ports are in EndpointSlice? | `kubectl get endpointslices -n <ns> -l kubernetes.io/service-name=<svc> -o yaml` |
| What errors is the container reporting? | `kubectl logs <pod> -n <ns> -c <container> --tail=100` |
| Were there errors in the previous container run? | `kubectl logs <pod> -n <ns> -c <container> --previous` |
| Has the controller converged? | `kubectl rollout status deployment/<name> -n <ns>` |
| Testing network failure when app is Ready? | Try an in-cluster request; cross-check Service, DNS, NetworkPolicy, and dataplane |

In real-world investigations, your conclusion should state **specific evidence**: "Service selector matches no Pods", "Pod is selected but `Ready=False` because the HTTP readiness probe returns 503", or "EndpointSlice is ready but Service `targetPort` points to 8081 while the application listens on 80". Writing the exact cause enables fixing the right configuration and verifying the result.

### Official Kubernetes documentation

- [Service](https://kubernetes.io/docs/concepts/services-networking/service/)
- [EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/)
- [Pod lifecycle and conditions](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/)
- [Configure liveness, readiness and startup probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/)
- [Debug Services](https://kubernetes.io/docs/tasks/debug/debug-application/debug-service/)
