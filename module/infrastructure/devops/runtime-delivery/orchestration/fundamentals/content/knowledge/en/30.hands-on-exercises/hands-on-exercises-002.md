# Designing a Multi-Replica Service with a Stable Access Identity

In Kubernetes, a Pod is the unit that runs workloads, yet a Pod's lifecycle is ephemeral. When a Deployment scales, rolls out, or replaces a failed Pod, the new Pod may receive a different name and IP. Clients should not have to update addresses every time a Pod is recreated.

A Service solves the access problem by providing a stable identity. With a `ClusterIP` Service, clients use a DNS name and a virtual IP that remain stable as long as the Service object exists. Kubernetes updates EndpointSlices so the Service routes traffic to matching, ready Pods. The Deployment manages the replica count; the Service provides a shared access point for those replicas.

This hands-on exercise builds an HTTP service with three replicas. Each replica returns the name of the Pod handling the request so learners can observe the backends. Afterward, you will scale the Deployment and delete a Pod to verify that Pod addresses change while the Service identity stays the same.

## 1. Objectives and Prerequisites

After completing this exercise, learners will be able to:

- Explain why a Pod IP is unsuitable as a long-term access address for clients.
- Design a Deployment to maintain the desired number of replicas.
- Design a Service selector that matches the Pod template labels.
- Explain the relationship between a Service, ClusterIP, DNS, and EndpointSlice.
- Verify that a Service remains reachable when a Pod is replaced or the replica count changes.
- Distinguish between a ClusterIP Service, a headless Service, and the stable Pod identity of a StatefulSet.
- Determine how to expose a service outside the cluster using a LoadBalancer or Gateway/Ingress.

### Architecture Diagram

~~~mermaid
flowchart TB
    C[Client Pod] --> DNS[Cluster DNS: web]
    DNS --> VIP[Service ClusterIP]
    VIP --> DP[Service dataplane]
    ES[EndpointSlice] --> DP
    DP --> P1[Pod web replica 1]
    DP --> P2[Pod web replica 2]
    DP --> P3[Pod web replica 3]
    D[Deployment controller] --> RS[ReplicaSet controller]
    RS --> P1
    RS --> P2
    RS --> P3
~~~

The client only needs to know the Service name `web`. EndpointSlice holds the addresses of Pods matching the selector along with endpoint conditions. The Service dataplane on the node forwards connections to an endpoint capable of receiving traffic.

## 2. Distinguishing Pod Identity and Service Identity

| Component | Identity | Lifecycle |
| --- | --- | --- |
| Pod | Pod name and Pod IP | Pods created by a Deployment can be replaced; new Pods typically get new names and IPs |
| Deployment | Object name and selector | Object managing desired state, such as replica count |
| ClusterIP Service | Service name, DNS, and ClusterIP | Stable while the Service object exists; backing endpoints can change |
| EndpointSlice | Set of endpoint addresses and endpoint conditions | Updated when matching Pods are added, removed, or change readiness |
| Headless Service | Service DNS name, no virtual IP | DNS returns endpoint addresses instead of a single ClusterIP |
| StatefulSet Pod | Ordinal name and DNS tied to a headless Service | Pod identity can remain stable across recreations, even if the Pod IP changes |

ClusterIP is not the IP of a specific Pod. It is a virtual IP handled by the Service dataplane. DNS names typically take the following forms:

- Within the same namespace: `web`
- From another namespace: `web.stable-access-lab`
- Fully qualified domain name using the default cluster domain: `web.stable-access-lab.svc.cluster.local`

The cluster domain may be configured differently from `cluster.local`. The DNS name and ClusterIP remain stable while the Service object exists. If you delete and recreate the Service, a different ClusterIP may be allocated; do not treat this IP as a permanent address outside the object's lifecycle.

## 3. Preparing the Lab Environment

You will need:

- An active Kubernetes cluster.
- `kubectl` configured with the context pointing to the right cluster.
- Permissions to create Namespaces, Deployments, Services, Pods, and read EndpointSlices.
- At least one node with resources to run three replicas; multiple nodes allow better observation of distribution.

Verify your context and nodes:

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl version
~~~

Create a working directory and save the next manifest as `stable-web.yaml`. The images in this lab use specific tags for reproducibility; in production environments, pin images by digest and use approved registries.

## 4. Creating an HTTP Application That Returns the Pod Name

The application uses BusyBox `httpd`. Kubernetes Downward API injects the Pod name into the `POD_NAME` variable; when the container starts, a shell command writes that name into the default page. Each replica therefore returns a distinct value.

Complete manifest:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: stable-access-lab
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: stable-web
  namespace: stable-access-lab
spec:
  replicas: 3
  minReadySeconds: 3
  selector:
    matchLabels:
      app: stable-web
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    metadata:
      labels:
        app: stable-web
    spec:
      terminationGracePeriodSeconds: 10
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: kubernetes.io/hostname
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: stable-web
      containers:
        - name: web
          image: busybox:1.36.1
          command:
            - /bin/sh
            - -c
          args:
            - |
              mkdir -p /www
              printf 'pod=%s\n' "$POD_NAME" > /www/index.html
              exec httpd -f -p 8080 -h /www
          env:
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
          ports:
            - name: http
              containerPort: 8080
              protocol: TCP
          resources:
            requests:
              cpu: 25m
              memory: 16Mi
            limits:
              cpu: 200m
              memory: 64Mi
          startupProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 2
            failureThreshold: 15
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 3
            timeoutSeconds: 1
          livenessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: stable-access-lab
spec:
  type: ClusterIP
  selector:
    app: stable-web
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http
~~~

Key points to note:

- Both the Deployment selector and Pod template labels use `app: stable-web`.
- The Service selector uses the same label to discover backend Pods.
- The Service receives traffic on port 80 and forwards it to the container's named port `http`, which is 8080.
- The readiness probe determines whether a Pod is eligible to receive traffic.
- The startup probe gives the application time to initialize before the liveness probe begins checking.
- Topology spread constraints encourage distributing replicas across nodes; `ScheduleAnyway` allows scheduling to proceed even if ideal distribution cannot be achieved.
- `maxUnavailable: 0` instructs the Deployment to keep the desired number of Pods available during a rollout if the cluster has sufficient capacity for surge Pods.

Apply the manifest:

~~~bash
kubectl apply -f stable-web.yaml
kubectl rollout status deployment/stable-web -n stable-access-lab --timeout=120s
~~~

Check the Deployment, Pods, and Service:

~~~bash
kubectl get deployment stable-web -n stable-access-lab
kubectl get pods -n stable-access-lab -l app=stable-web -o wide
kubectl get service web -n stable-access-lab -o wide
~~~

Expected result: The Deployment shows three desired/ready/available replicas; three Pods are in Ready state; the Service has a ClusterIP and port 80.

## 5. Creating an In-Cluster Client and Calling via Service Name

Create a client Pod with curl:

~~~bash
kubectl run curl-client \
  -n stable-access-lab \
  --image=curlimages/curl:8.10.1 \
  --restart=Never \
  --command -- sleep 3600
~~~

Wait for the client to be Ready:

~~~bash
kubectl wait --for=condition=Ready pod/curl-client \
  -n stable-access-lab --timeout=90s
~~~

Call the Service using its short name:

~~~bash
kubectl exec -n stable-access-lab curl-client -- curl -sS http://web
~~~

The output looks like `pod=stable-web-...`. The client does not need to know any Pod IP or Pod name. DNS resolves `web` to the Service address in the current namespace, and the Service dataplane forwards the connection to a backend.

You can issue multiple requests to observe different backends:

~~~bash
kubectl exec -n stable-access-lab curl-client -- sh -c '
i=0
while [ "$i" -lt 12 ]; do
  curl -sS -H "Connection: close" http://web
  i=$((i + 1))
done'
~~~

If the responses return multiple distinct Pod names, you can see traffic reaching multiple replicas. However, there is no guarantee that each replica will be chosen an exact equal number of times. Service routing generally distributes per connection/flow depending on the dataplane; request count, connection reuse, topology, and endpoint state can result in uneven distribution. Do not use counts from a short curl loop to conclude that load balancing is broken.

## 6. Observing ClusterIP and EndpointSlice

Record the Service's ClusterIP:

~~~bash
kubectl get service web -n stable-access-lab \
  -o jsonpath='{.spec.clusterIP}{"\n"}'
~~~

Inspect the EndpointSlice created by Kubernetes for the Service:

~~~bash
kubectl get endpointslices \
  -n stable-access-lab \
  -l kubernetes.io/service-name=web -o wide

kubectl get endpointslices \
  -n stable-access-lab \
  -l kubernetes.io/service-name=web -o yaml
~~~

Compare the three layers:

1. The Pod list shows each replica's name, IP, and node.
2. The Service shows the ClusterIP, selector, and port mapping.
3. The EndpointSlice shows the backend addresses along with endpoint conditions.

EndpointSlice typically includes a `ready` condition indicating whether an endpoint is ready to receive traffic. An unready endpoint may still appear in the object with its corresponding condition; do not just count address lines without checking conditions. A failing readiness probe prevents the Pod from being treated as a Ready backend for a standard Service.

## 7. Verifying Service Identity When a Pod Is Replaced

Before inducing a failure, record:

~~~bash
kubectl get service web -n stable-access-lab -o wide
kubectl get pods -n stable-access-lab -l app=stable-web -o wide
kubectl get endpointslices -n stable-access-lab \
  -l kubernetes.io/service-name=web -o wide
~~~

Choose a Pod and delete it:

~~~bash
kubectl delete pod <pod-name> -n stable-access-lab
~~~

The Deployment controller detects that the replica count is below the desired state and creates a replacement Pod. Watch the process:

~~~bash
kubectl get pods -n stable-access-lab -l app=stable-web -o wide --watch
~~~

Once the replacement Pod is Ready, check again:

~~~bash
kubectl rollout status deployment/stable-web -n stable-access-lab --timeout=120s
kubectl get service web -n stable-access-lab -o wide
kubectl get endpointslices -n stable-access-lab \
  -l kubernetes.io/service-name=web -o wide
kubectl exec -n stable-access-lab curl-client -- curl -sS http://web
~~~

Results to confirm:

- The old Pod disappears and the new Pod has a different name/IP.
- The Deployment returns to three Ready replicas.
- EndpointSlice is updated to reflect the current backends.
- The Service's ClusterIP and DNS name remain unchanged because the Service object still exists.
- The client continues calling `http://web` without changing its configuration.

This is the core purpose of a Service: keeping the access identity stable while the backend set changes.

## 8. Scaling Replicas Without Changing the Client

Scale the Deployment from three up to five replicas:

~~~bash
kubectl scale deployment/stable-web \
  --replicas=5 -n stable-access-lab

kubectl rollout status deployment/stable-web \
  -n stable-access-lab --timeout=120s
~~~

Check:

~~~bash
kubectl get deployment stable-web -n stable-access-lab
kubectl get pods -n stable-access-lab -l app=stable-web -o wide
kubectl get endpointslices -n stable-access-lab \
  -l kubernetes.io/service-name=web -o wide
kubectl exec -n stable-access-lab curl-client -- curl -sS http://web
~~~

The Service selector has not changed, the ClusterIP has not changed, and the client still uses the name `web`. EndpointSlice is updated to add the Ready backends. Scale down to two replicas:

~~~bash
kubectl scale deployment/stable-web \
  --replicas=2 -n stable-access-lab

kubectl rollout status deployment/stable-web \
  -n stable-access-lab --timeout=120s
~~~

After scaling, confirm that EndpointSlice only retains matching, Ready backends. When replicas are reduced, Pods are terminated according to the Deployment's policy; applications should handle SIGTERM and finish in-flight requests within the grace period.

## 9. Checking How Selectors and Readiness Affect Endpoints

A Service does not locate Pods by Deployment name. It matches Pods using a label selector. If the Pod template labels do not match the Service selector, the Service will have no backends.

Inspect the selector:

~~~bash
kubectl describe service web -n stable-access-lab
kubectl get pods -n stable-access-lab --show-labels
kubectl get endpointslices -n stable-access-lab \
  -l kubernetes.io/service-name=web
~~~

If the selector is wrong, you may observe:

- Pods remain Running and Ready.
- The Service still has a ClusterIP.
- EndpointSlice has no matching Ready endpoints.
- Client calls to the Service time out or fail to connect to any backend.

Readiness is an independent condition from whether a container has a running process. If the readiness probe fails, the Pod may remain Running, but its endpoint is excluded from the Ready backend set. This is desired behavior when the application cannot yet serve traffic.

In a lab environment, you can create a copy of the manifest with a wrong readiness path to observe the endpoint transition to NotReady, then restore the `/` path. Do not edit the original manifest before saving a copy, and do not test this in a production namespace.

## 10. Distinguishing ClusterIP, Headless Service, and StatefulSet

Not every workload requires the same type of identity.

### ClusterIP for General Service Access

ClusterIP is suitable when clients only need to call a single shared address and do not need to select a specific Pod. The Service selects Pods by label selector; the dataplane distributes connections to matching endpoints.

Example: a frontend calls `http://web` and does not need to know which replica handles the request.

### Headless Service for Per-Endpoint Discovery

A headless Service sets `clusterIP: None`. It does not allocate a virtual IP for the dataplane to balance connections. DNS returns the addresses of matching endpoints, which is typically used when clients need to discover individual instances.

Example:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: web-headless
  namespace: stable-access-lab
spec:
  clusterIP: None
  selector:
    app: stable-web
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

The client queries the headless Service DNS and handles the list of addresses, health checking, retries, and load balancing itself. Because DNS may return multiple addresses, clients must support multiple endpoints and handle changing addresses.

### StatefulSet for Per-Pod Identity

A StatefulSet typically pairs `serviceName` with a headless Service to provide stable DNS for each Pod ordinal. For example, a Pod can be reached at a name like:

`database-0.database-headless.data.svc.cluster.local`

When Pod `database-0` is recreated, its ordinal name can remain the same while its Pod IP changes. This is useful for database clusters or systems that require per-instance membership. StatefulSet does not automatically provide replication, quorum, backups, or consistency; the stateful application itself must implement those mechanisms.

| Requirement | Suitable Model |
| --- | --- |
| Single shared address for multiple stateless replicas | Deployment + ClusterIP Service |
| Client needs per-endpoint discovery and handles its own balancing | Headless Service |
| Each instance needs a stable ordinal and network identity | StatefulSet + headless Service |
| Exposing HTTP/HTTPS outside the cluster | Gateway API or Ingress controller, usually pointing to a Service |
| Infrastructure-provisioned external address | Service type LoadBalancer if supported by the environment |

## 11. Exposing the Service Outside the Cluster

ClusterIP is generally only reachable from inside the cluster under standard network configurations. If external clients need access, an additional entry point must be designed.

- **LoadBalancer Service:** requires a cloud provider or load balancer implementation to allocate an external address. The external IP/hostname depends on the provider and the Service lifecycle.
- **Ingress:** routes HTTP/HTTPS by host/path through an Ingress controller. An Ingress resource alone does not create a dataplane; a controller must be installed and running.
- **Gateway API:** a newer gateway/route model requiring a supporting Gateway controller.
- **NodePort:** opens a port on the nodes. Clients must know node addresses and have appropriate network access; NodePort does not itself provide stable DNS or health-aware external load balancing.

If a stable domain name is needed, a DNS record is typically created pointing to the external load balancer or gateway endpoint. When the external address changes, a DNS update mechanism or provider-managed endpoint abstraction is required. Do not expose Pod IPs directly to external clients.

## 12. Sessions, Load Balancing, and Long-Lived Connections

A Service provides a shared entry point, but it does not guarantee even per-request distribution. The dataplane typically selects a backend when establishing a connection or flow; HTTP keep-alive, gRPC channels, or long-lived TCP connections may send many requests over the same backend.

`sessionAffinity: ClientIP` can pin connections from a client IP to the same endpoint for a configured timeout. This is not a durable session store and does not guarantee preserving state if a Pod is replaced.

For web applications, store sessions in a shared location such as a database or distributed cache if state must be shared across replicas. Do not rely on a single Pod's local memory when a Service may route connections to another Pod.

When a Pod terminates, the application should handle SIGTERM, stop accepting new requests, and finish in-flight requests within `terminationGracePeriodSeconds`. Readiness, EndpointSlice, and the termination process coordinate to reduce new traffic to stopping Pods; already open connections still need to be handled properly by the application and client.

## 13. Troubleshooting

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Service has a ClusterIP but is unreachable | No Ready endpoints, wrong selector, or app not listening on the expected port | `kubectl describe svc`, EndpointSlice, Pod labels, and container logs |
| DNS name does not resolve | Wrong namespace/name, CoreDNS issue, or DNS policy/network issue | Call FQDN, check CoreDNS, and test from a client Pod |
| EndpointSlice is empty | Service selector does not match Pod labels or no matching Pods exist | `kubectl get pods --show-labels`, `kubectl describe svc` |
| Endpoints exist but requests time out | Wrong targetPort, process not listening, NetworkPolicy, or CNI issue | `kubectl describe svc`, logs, probes, NetworkPolicy, and direct in-cluster connectivity |
| Pod is Running but receives no traffic | Readiness probe failing or endpoint condition not Ready | `kubectl describe pod`, probe events, and EndpointSlice conditions |
| Only one Pod frequently receives requests | Connection reuse, flow-based balancing, session affinity, or small sample size | Test new connections, inspect dataplane, and measure under representative load |
| Client fails when Pod IP changes | Client is caching Pod IP instead of calling Service DNS | Update client to use Service name and refresh DNS by design |
| Service IP changes after an operation | Service object was deleted/recreated or ClusterIP was reconfigured | Check deployment history and Service UID/ClusterIP |
| Rollout fails to complete | New Pods not Ready, insufficient capacity, quota, or image pull errors | `kubectl rollout status`, Deployment events, Pod conditions |

Useful inspection commands:

~~~bash
kubectl get svc web -n stable-access-lab -o yaml
kubectl describe svc web -n stable-access-lab
kubectl get pods -n stable-access-lab -l app=stable-web -o wide --show-labels
kubectl get endpointslices -n stable-access-lab \
  -l kubernetes.io/service-name=web -o yaml
kubectl get events -n stable-access-lab \
  --sort-by=.metadata.creationTimestamp
kubectl logs deployment/stable-web -n stable-access-lab
~~~

## 14. Completion Criteria

Mark the lab complete when you have the following evidence:

- [ ] The Deployment maintains three Ready replicas.
- [ ] Service `web` has a ClusterIP and port mapping 80 → 8080.
- [ ] A client in the namespace can reach `http://web`.
- [ ] Responses show the name of the Pod handling the request.
- [ ] EndpointSlice reflects Ready backends matching the current replicas.
- [ ] After deleting a Pod, the Deployment creates a replacement Pod.
- [ ] Pod IP or Pod name changes, while the Service ClusterIP and DNS name remain unchanged.
- [ ] After scaling up to five and down to two replicas, the client continues using the same Service name.
- [ ] You can explain the difference between a ClusterIP Service and a headless Service.
- [ ] You can describe how to provide external access and the required components.

### Evidence to Record in Your Report

| Evidence | Before Replacing Pod | After Replacing Pod |
| --- | --- | --- |
| Service ClusterIP | Record value | Record value and confirm unchanged |
| Service DNS | `web.stable-access-lab.svc.cluster.local` | Confirm client continues reaching it |
| Pod names/IPs | Record the initial three Pods | Record new Pod and new address |
| EndpointSlice | Record Ready endpoints | Confirm old endpoint was replaced by new endpoint |
| HTTP response | Record returned Pod name | Confirm response still comes from a current replica |

## 15. Extension Questions

1. If a Service selector accidentally selects Pods from another application, what could happen? How should labels be designed to avoid overly broad selectors?
2. If the readiness probe fails on one replica while the other two remain healthy, how should the Service behave?
3. Why should `sessionAffinity: ClientIP` not be used as a substitute for a shared session store?
4. For a three-member StatefulSet requiring quorum, why can a headless Service and stable Pod DNS be more useful than a single ClusterIP?
5. When stable external DNS is needed, which component owns the external address and which component updates the DNS record?
6. If a client holds a long-lived HTTP/2 connection to one Pod, does scaling from three to five replicas immediately shift requests on that connection to the new Pods?

Suggested answers:

1. The Service may include unintended Pods in its backends if labels match. Use distinct labels, narrow selectors, and consistent labeling conventions.
2. EndpointSlice reflects readiness; unready endpoints should not receive normal traffic. The remaining two Ready replicas continue serving.
3. ClientIP affinity only routes by client IP for a limited duration; it does not store durable sessions and does not guarantee session survival when Pods are replaced.
4. StatefulSet provides ordinal identity; headless DNS allows members to discover individual peers rather than reaching only a single shared virtual IP.
5. The load balancer or gateway/provider owns the external endpoint; DNS automation or operators update the record pointing to that endpoint.
6. Usually no. Existing connections may remain bound to the already selected backend; new replicas primarily receive new connections/flows depending on the dataplane.

## 16. Cleaning Up the Lab Environment

After saving your evidence, delete the client and namespace:

~~~bash
kubectl delete pod curl-client -n stable-access-lab --ignore-not-found
kubectl delete namespace stable-access-lab
~~~

Deleting the Namespace removes the Deployment, Service, Pods, and namespaced objects in the lab. Do not run this command if you have used the namespace for other resources.

The exercise is complete when clients only need to know one stable Service identity, while Kubernetes can replace Pods, update EndpointSlices, and adjust replica counts behind the scenes without forcing clients to track individual Pod IPs.
