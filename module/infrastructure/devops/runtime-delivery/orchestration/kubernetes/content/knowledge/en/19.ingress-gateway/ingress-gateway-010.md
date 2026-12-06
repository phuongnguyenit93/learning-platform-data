# Reading Conditions to Verify Gateway or Route Acceptance and Readiness

## 1. The problem: valid YAML, yet access still does not work

A team deploys an API using Kubernetes Gateway API. After running `kubectl apply`, both `Gateway` and `HTTPRoute` are created cleanly. Yet running `curl` against the application hostname returns HTTP 404, 503, or times out. One team member sees `Accepted=True` and concludes networking works; another sees `Programmed=True` and assumes the backend is definitely ready.

Both conclusions are **unsubstantiated**. In Gateway API, **declarative state**, **controller acceptance**, **data-plane configuration**, and **real request handling** are separate steps.

The desired path can be described as:

```text
GatewayClass accepted by controller
  -> Gateway uses GatewayClass, has usable listeners
    -> HTTPRoute binds to right Gateway/listener and is accepted
      -> backendRefs valid, Service has endpoints
        -> controller programs data-plane config
          -> DNS/LB/network/TLS/Host/path reachable
            -> HTTP response from the right application
```

This is a lesson in the **Ingress and Gateway** chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module. It connects desired-state management with Pods, Deployments, Services, networking, storage, scheduling, RBAC, and safe workload operations on clusters.

After this lesson, you will be able to:

1. Locate the exact `conditions` arrays on `GatewayClass`, `Gateway`, **individual listeners**, and **individual parents of HTTPRoute**.
2. Interpret `type`, `status`, `reason`, `message`, `observedGeneration`, and `lastTransitionTime`.
3. Distinguish `Accepted`, `Programmed`, `ResolvedRefs`, and `Conflicted`; understand what `False`, `Unknown`, or absent conditions mean.
4. Compare `metadata.generation` against `observedGeneration` to catch stale status after editing specs.
5. Analyze `parentRefs`, `controllerName`, `allowedRoutes`, listener hostname/protocol, and `ReferenceGrant`.
6. Explain why `Accepted=True` does not guarantee **all rules/backends are valid** or end-to-end HTTP is ready.
7. Use `kubectl get -o yaml/jsonpath`, `kubectl describe`, and `jq` (if installed) to investigate systematically.
8. Practice inspecting status on an existing Gateway and, when permitted, creating a small HTTPRoute/backend Service to verify.
9. Design rollout verification and alerts based on **fresh status combined with HTTP synthetic tests**, never solely on `apply` returning zero.

> **Safety:** `*.example` addresses, controller names, and status outputs in this lesson are illustrative data. The lab **does not install Gateway API CRDs/controllers**, create cluster-wide GatewayClasses, edit listeners on shared Gateways, or provision public load balancers. Create resources in a dedicated namespace only when the platform team confirms an authorized test Gateway can accept that route.

## 2. Where conditions live in the Gateway API model

### 2.1. Four layers of responsibility

A common architecture:

```mermaid
flowchart TB
    GC["GatewayClass (cluster-scoped)"] -->|"spec.gatewayClassName"| GW["Gateway: HTTP/HTTPS listener"]
    GW -->|"spec.parentRefs"| ROUTE["HTTPRoute: hostname/path/rules"]
    ROUTE -->|"backendRefs"| SVC["Service: port + EndpointSlice"]
    SVC --> POD["Ready application Pod"]
    CTRL["Gateway API controller"] -. "reconcile GatewayClass/Gateway/Route" .-> GC
    CTRL -. "program" .-> DP["LB / proxy / data plane"]
    CLIENT["HTTP(S) Client"] --> DP
    DP --> SVC
```

**GatewayClass** identifies the implementation class via `spec.controllerName`. **Gateway** requests listeners and network endpoints. **HTTPRoute** declares attachment rules to Gateways/listeners and selects backend Services. The **Controller** watches resources within its scope to program the data plane.

Gateway API surfaces reconciliation results through `status`. This lets operators distinguish **whether config was accepted** from **whether live traffic flows**.

### 2.2. Not every object stores `status.conditions` at the same path

| Object | Path to read | Contents |
| --- | --- | --- |
| `GatewayClass` | `status.conditions[]` | Whether the controller class is accepted |
| `Gateway` | `status.conditions[]` | How far the Gateway is accepted and programmed into the data plane |
| `Gateway` | `status.listeners[].conditions[]` | Status **per individual listener**: port, protocol, hostname, refs |
| `Gateway` | `status.listeners[].attachedRoutes` | Count of attached routes per API semantics, **not** healthy HTTP endpoints |
| `Gateway` | `status.addresses[]` | Addresses recorded/bound by the controller, if any |
| `HTTPRoute` | `status.parents[].conditions[]` | Route status **per parent/controller** |
| `HTTPRoute` | `status.parents[].parentRef` and `controllerName` | Which parent and controller this condition group describes |

**Common mistake:** running `kubectl get httproute NAME -o jsonpath='{.status.conditions}'`, seeing empty output, and assuming the controller hasn't updated it. HTTPRoute does not place per-parent status at that path; you need `status.parents[]`.

### 2.3. A Route can have multiple parents

`HTTPRoute.spec.parentRefs` can reference multiple Gateways, or even multiple listeners via `sectionName`. A Route may be accepted on Gateway A yet rejected on Gateway B.

Therefore:

- Never grab an arbitrary first condition and apply it to **every** Gateway.
- Inspect `parentRef.name`, `parentRef.namespace`, `parentRef.sectionName` (if set), and `controllerName` alongside conditions.
- When `status.parents[]` has multiple entries, **evaluate each entry individually** for the exact parent clients traverse.
- If the route lacks a matching status entry, the controller may not have processed it yet or the parent is outside controller scope; **never** assume `Accepted=False` automatically.

## 3. Anatomy of a Kubernetes condition

A **mock** Gateway condition example:

```yaml
status:
  conditions:
    - type: Accepted
      status: "True"
      reason: Accepted
      message: "Gateway configuration accepted"
      observedGeneration: 3
      lastTransitionTime: "2026-11-29T01:00:00Z"
```

| Field | How to read | Pitfall to avoid |
| --- | --- | --- |
| `type` | Condition being evaluated, e.g. `Accepted` | Never treat every type as having the same polarity |
| `status` | String `"True"`, `"False"`, or `"Unknown"` | Never confuse `Unknown` with `False`; never assume absent means True |
| `reason` | Short programmatic reason code, e.g. `Accepted`, `Pending`, `BackendNotFound` | Never depend on a reason string absent in your specific implementation |
| `message` | Operator-facing description | Can change across controllers/versions; not a fixed API contract |
| `observedGeneration` | Generation of the **inspected object** observed when writing the condition | If lower than `metadata.generation`, the condition may reflect an old spec |
| `lastTransitionTime` | Timestamp when the condition status last flipped | Not the last controller reconcile time, and not HTTP latency |

### 3.1. `True`, `False`, `Unknown`, and absent conditions

| Result | Reasonable interpretation |
| --- | --- |
| `Accepted=True` | Controller accepted enough valid config to take effect; not necessarily all backends are valid |
| `Accepted=False` | Config was rejected in that scope; inspect `reason/message` |
| `Accepted=Unknown` | Controller cannot determine yet or status is pending; check scope/controller |
| Condition absent | Do not infer True/False; may not be updated yet, out of scope, or different API level |
| `ResolvedRefs=False` | At least one reference is invalid/unpermitted, even if the route still reports `Accepted=True` |
| `Conflicted=True` on listener | Listener conflict detected; opposite polarity from "success" conditions |

Positive-polarity conditions like `Accepted` expect `True`. Fault-polarity conditions like `Conflicted` expect `False` or absence of conflict depending on implementation/spec. Never write alerts expecting "every condition must be True."

### 3.2. `observedGeneration` is the key to avoiding stale status

`metadata.generation` increments whenever an object's `spec` changes. Controllers update `observedGeneration` inside conditions to report which generation they processed.

Example:

```yaml
metadata:
  generation: 5
status:
  conditions:
    - type: Accepted
      status: "True"
      observedGeneration: 4
```

**You cannot conclude** this `Accepted=True` describes the spec at generation 5. It is **stale status** relative to generation; wait for controller reconciliation or investigate why it hasn't updated.

Verification:

```text
metadata.generation == condition.observedGeneration
    -> condition was written for the current generation

metadata.generation > condition.observedGeneration
    -> condition does not yet reflect the current spec

condition missing observedGeneration / empty status
    -> insufficient evidence to confirm controller processed current spec
```

**Nuance:** Gateway, GatewayClass, and HTTPRoute are **three distinct objects**, each with its own `metadata.generation`. When inspecting `HTTPRoute.status.parents[].conditions[]`, compare against `HTTPRoute.metadata.generation`, **not** the Gateway's generation. When inspecting `Gateway.status.listeners[].conditions[]`, compare against `Gateway.metadata.generation`.

### 3.3. `lastTransitionTime` does not replace `observedGeneration`

If a controller reconciles repeatedly while a condition stays `True`, `lastTransitionTime` will **remain unchanged**. That is normal: it marks **when the status last transitioned**, not "last checked."

Never judge status as stale solely from an old `lastTransitionTime`, nor fresh solely from a recent timestamp. Always inspect:

1. The object's `metadata.generation`.
2. `observedGeneration` of the **exact condition**.
3. `status`, `reason`, `message`.
4. Recent controller/config changes if suspicious.
5. Real traffic and telemetry.

### 3.4. Status is observed asynchronously

`kubectl apply` succeeds at the API server before the controller reads the spec and updates status. During that window, `status.conditions` may be missing or show an old generation.

Never write pipelines assuming `apply` succeeding means the Gateway is instantly live. Poll with a bounded timeout aligned with SLOs, then run end-to-end smoke tests. Never poll infinitely or hammer the controller when the environment is broken.

## 4. Reading `GatewayClass.status.conditions`

### 4.1. GatewayClass must be accepted by an implementation

**Conceptual** example:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: GatewayClass
metadata:
  name: lab-gateway-class
spec:
  controllerName: example.com/gateway-controller
status:
  conditions:
    - type: Accepted
      status: "True"
      reason: Accepted
      observedGeneration: 1
      lastTransitionTime: "2026-11-29T01:00:00Z"
      message: "Managed by the configured Gateway controller"
```

This is a **spec + status snapshot for learning**, not a manifest to apply: users do not write `status` via `kubectl apply`; controllers manage the status subresource. `example.com/gateway-controller` is a fake identifier.

`GatewayClass Accepted=True` at the latest generation indicates the controller accepted that Gateway class within its scope. **It does not indicate whether any specific Gateway has listeners, addresses, or HTTPRoutes.**

### 4.2. The `supportedFeatures` field (if published by implementation)

Some versions/implementations expose `GatewayClass.status.supportedFeatures[]` listing capabilities such as `HTTPRoute` or specific extensions.

When relying on non-core routes/filters, inspect:

- Exact implementation/controller and version.
- `supportedFeatures` if present.
- Official conformance reports/documentation for the controller.
- Live `Accepted`/`ResolvedRefs` status when testing the config in a lab.

Never assume `GatewayClass` being accepted promises every Route kind or advanced filter is supported.

### 4.3. GatewayClass has no condition or `Accepted=False`

Possible causes:

- GatewayClass is waiting for a controller.
- `spec.controllerName` has no running implementation managing it.
- Controller is unhealthy or lacks permissions to update status.
- `spec.parametersRef` is invalid or unsupported.
- GatewayClass exceeds allowed scope/instance limits for the controller.

Read-only check:

```bash
kubectl --context=kind-lab-k8s get gatewayclasses
kubectl --context=kind-lab-k8s get gatewayclass lab-gateway-class -o yaml
```

Replace the class name with the **real name returned**; the second command returns `NotFound` if the cluster lacks the illustrative dummy class. Never create a GatewayClass to "fix" status; that cluster-scoped resource must be managed by the platform team.

## 5. Reading `Gateway.status.conditions` and `status.addresses`

### 5.1. `Accepted` vs. `Programmed`

Gateway typically carries two core conditions:

| Condition | What `True` tells you | What it does not prove |
| --- | --- | --- |
| `Accepted` | Gateway config was accepted by the implementation as valid | Individual listeners/TLS/backends and real traffic are working |
| `Programmed` | Controller pushed/programmed accepted config into the datapath to the extent reported | Public DNS, client reachability, HTTP 200, Ready backend Pods |
| `Ready` if present | Extra signal provided by some implementations/versions | Does not replace controller docs or synthetic traffic tests |
| Additional conditions | Details about addresses, listeners, or errors per API/implementation | No uniform set of extended conditions across every cluster |

Under the Gateway API model, **`Programmed=True` does not strictly guarantee the data plane is instantly ready to serve requests**; it marks that the controller programmed the config and traffic is expected to become ready shortly after. Thus it is **control-plane evidence**, not an application test.

### 5.2. Gateway example with an HTTP listener

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: edge-lab
  namespace: gateway-lab
spec:
  gatewayClassName: lab-gateway-class
  listeners:
    - name: http
      protocol: HTTP
      port: 80
      hostname: status.apps.example
      allowedRoutes:
        namespaces:
          from: Same
        kinds:
          - kind: HTTPRoute
```

**Never apply illustrative manifests to unapproved clusters.** Creating a Gateway can trigger the controller to provision real load balancers or cloud resources, incurring costs or public exposure.

`allowedRoutes.namespaces.from: Same` permits only routes in the **same namespace as the Gateway** to attach to this listener; if an HTTPRoute in another namespace sets `parentRefs.namespace` to the Gateway, that **is not enough** to be accepted.

### 5.3. Illustrative Gateway status example

```yaml
metadata:
  name: edge-lab
  namespace: gateway-lab
  generation: 2
status:
  addresses:
    - type: IPAddress
      value: 192.0.2.20
  conditions:
    - type: Accepted
      status: "True"
      reason: Accepted
      observedGeneration: 2
      lastTransitionTime: "2026-11-29T01:00:00Z"
      message: "Gateway accepted"
    - type: Programmed
      status: "True"
      reason: Programmed
      observedGeneration: 2
      lastTransitionTime: "2026-11-29T01:00:03Z"
      message: "Gateway configuration programmed"
  listeners:
    - name: http
      attachedRoutes: 1
      supportedKinds:
        - group: gateway.networking.k8s.io
          kind: HTTPRoute
      conditions:
        - type: Accepted
          status: "True"
          reason: Accepted
          observedGeneration: 2
          lastTransitionTime: "2026-11-29T01:00:00Z"
          message: "Listener accepted"
        - type: Programmed
          status: "True"
          reason: Programmed
          observedGeneration: 2
          lastTransitionTime: "2026-11-29T01:00:03Z"
          message: "Listener programmed"
        - type: ResolvedRefs
          status: "True"
          reason: ResolvedRefs
          observedGeneration: 2
          lastTransitionTime: "2026-11-29T01:00:03Z"
          message: "Listener references resolved"
```

This is a **synthesized status snippet**, not output from a specific live controller. Address `192.0.2.20` belongs to the documentation IP range, not a real lab Gateway public IP.

Valid conclusions:

- Gateway and listener are marked Accepted/Programmed for generation 2.
- The listener counts one attached Route in `attachedRoutes` as reported by API/implementation.
- Status reports one bound/published address.
- **You cannot conclude** from status alone that DNS points here, port 80 is reachable, HTTPRoute backends are ready, or `GET` to the hostname returns the right app.

### 5.4. `status.addresses` is not a network test

When `Gateway.status.addresses` lists an IP/hostname:

- It is the address reported as bound to the Gateway by the implementation.
- It may be **private**, reachable only from specific networks.
- Network ACLs, security groups, LB listeners, DNS, and TLS can still be misconfigured.
- Some controllers do not populate addresses as you might expect, or populate them slowly.
- Multi-listener/multi-port setups still need per-listener inspection rather than grabbing one address.

Having an address plus `Programmed=True` tells you **where to point your smoke test**, not a replacement for the smoke test.

## 6. Reading **per-listener** conditions: an easily missed spot

### 6.1. `Gateway.status.listeners[]`

A Gateway may define listeners `http:80` and `https:443`. Overall Gateway `Accepted=True` is not enough to prove **both** listeners are valid.

Each `status.listeners[]` entry maps to a listener `name` and can contain:

- `conditions[]`: `Accepted`, `Programmed`, `ResolvedRefs`, `Conflicted`, or other conditions per API/implementation.
- `attachedRoutes`: count of routes considered attached to this listener.
- `supportedKinds[]`: Route kinds supported on this listener per implementation.
- Listener `name` matching `spec.listeners[].name`.

Example:

```yaml
status:
  listeners:
    - name: http
      attachedRoutes: 1
      conditions:
        - type: Accepted
          status: "True"
          reason: Accepted
          observedGeneration: 4
          lastTransitionTime: "2026-11-29T02:00:00Z"
    - name: https
      attachedRoutes: 0
      conditions:
        - type: Accepted
          status: "False"
          reason: Invalid
          observedGeneration: 4
          lastTransitionTime: "2026-11-29T02:00:01Z"
          message: "Listener configuration is not valid"
```

When debugging HTTPS, inspect the `https` listener. Healthy Gateway-level status or a working `http` listener **does not rule out** an invalid `https` listener.

### 6.2. `Conflicted` when listeners cannot be distinguished

Two listeners with conflicting port/protocol/hostname combinations per Gateway API rules can be marked **`Conflicted=True`** by the implementation. Conflict resolution follows spec/version and listener mode; there is not always a single "winning" listener when duplicates exist in one Gateway.

Checklist:

1. Inspect all `spec.listeners[]` (`name`, `protocol`, `port`, `hostname`, `tls`).
2. Inspect `status.listeners[].conditions[]` by `name`.
3. Look for `Conflicted=True`, `Accepted=False`, `ResolvedRefs=False`, or `Programmed=False/Unknown`.
4. If listener extensions exist, check related resources per installed API.
5. Update listener design in a controlled way; never modify shared production listeners just to experiment.

**`Conflicted=True` is a fault signal**, not a success signal.

### 6.3. `ResolvedRefs=False` on a listener

For HTTPS listeners, bad `certificateRefs` (missing Secret, wrong namespace, or disallowed by policy/API) can keep references from resolving. When this happens:

- Inspect `spec.listeners[].tls.certificateRefs[]`.
- Verify the TLS Secret exists with the right type/keys and namespace per reference rules.
- For cross-namespace references, verify proper authorization mechanisms per spec/controller if supported.
- Never print `Secret.data` or private keys into terminals/tickets.
- Inspect `reason/message` and the latest condition generation.

A listener may still report Accepted to some degree while one reference fails, since the API can support **partially valid configs**. Never let one condition substitute for checking all of them.

### 6.4. `attachedRoutes` does not equal Ready Pod count

`attachedRoutes: 2` means the controller reports two Routes attached under Gateway API/implementation criteria. It **does not** directly measure:

- Number of backend Services.
- Number of `EndpointSlice`s.
- Number of Ready Pods.
- Successful HTTP requests.
- Hostnames published in DNS.

An attached Route can still point to a nonexistent backend or empty endpoints. Always inspect **HTTPRoute parent conditions** and check Service/Pods independently.

## 7. HTTPRoute: status lives inside `parents[]`, not at root

### 7.1. A valid HTTPRoute pointing to a Gateway

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: orders-route
  namespace: orders
spec:
  parentRefs:
    - group: gateway.networking.k8s.io
      kind: Gateway
      name: shared-gateway
      namespace: ingress-platform
      sectionName: http
  hostnames:
    - orders.apps.example
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /
      backendRefs:
        - group: ""
          kind: Service
          name: orders-service
          port: 8080
```

Explanation:

- `parentRefs` states the Route **wants to attach** to Gateway `ingress-platform/shared-gateway`, listener `http`.
- `hostnames[]` must intersect with the listener hostname per Gateway API rules.
- `backendRefs` selects Service `orders/orders-service` on Service port 8080. `group: ""` denotes the core API group, and `kind: Service` may be omitted per defaults.
- A backend Service in the Route's own namespace needs no `ReferenceGrant`, though attaching to a Gateway in another namespace still requires listener `allowedRoutes` to permit the Route's namespace.
- A schema-valid manifest **does not prove** `shared-gateway` exists, the listener is valid, or the controller picked it up.

### 7.2. Illustrative `HTTPRoute.status.parents[]` example

```yaml
metadata:
  name: orders-route
  namespace: orders
  generation: 3
status:
  parents:
    - parentRef:
        group: gateway.networking.k8s.io
        kind: Gateway
        name: shared-gateway
        namespace: ingress-platform
        sectionName: http
      controllerName: example.com/gateway-controller
      conditions:
        - type: Accepted
          status: "True"
          reason: Accepted
          observedGeneration: 3
          lastTransitionTime: "2026-11-29T03:00:00Z"
          message: "Route accepted by the parent"
        - type: ResolvedRefs
          status: "True"
          reason: ResolvedRefs
          observedGeneration: 3
          lastTransitionTime: "2026-11-29T03:00:00Z"
          message: "Backend references resolved"
```

This is an **illustrative status snippet**. Implementations may also report `Programmed` on Routes or other conditions. When only `Accepted` and `ResolvedRefs` appear, do not assume `Programmed=True` on the Route; read actual status and controller docs.

From the status above:

- The Route is marked accepted by the controller named in `controllerName`.
- References are recorded as valid by the controller.
- `observedGeneration: 3` matches Route `metadata.generation: 3`.
- **Still unknown:** whether backend Pods are Ready, the HTTP data plane loaded the route, or DNS/TLS and end-to-end requests succeed.

### 7.3. `parentRef` must match the **parent under investigation**

Do not compare Gateway name alone:

- `group` and `kind` are normally `gateway.networking.k8s.io` / `Gateway`.
- `name`: Gateway name.
- `namespace`: if omitted in spec, defaults to the Route's namespace; in status it may be populated explicitly or follow API defaults.
- `sectionName`: if specified, binds to a specific listener by name.
- `port`: if used, selects listeners by port; check combined semantics with `sectionName`.
- `controllerName`: identifier of the controller reporting status for this entry.

A Route with multiple `parentRefs` can have one entry `Accepted=True` and another `Accepted=False`. Never read `status.parents[0].conditions[0]` and treat it as "route accepted everywhere."

### 7.4. `Accepted=True` does not mean **every backend is valid**

Suppose a Route lists one existing backend and one misspelled Service name. A controller following Gateway API semantics can report:

```yaml
conditions:
  - type: Accepted
    status: "True"
    reason: Accepted
    observedGeneration: 2
    lastTransitionTime: "2026-11-29T04:00:00Z"
  - type: ResolvedRefs
    status: "False"
    reason: BackendNotFound
    observedGeneration: 2
    lastTransitionTime: "2026-11-29T04:00:00Z"
    message: "One backend Service cannot be found"
```

Why? **Part of the rules can still be programmed**, while another reference is invalid. For an HTTPRoute, an invalid backend can cause requests directed to that backend to fail HTTP while other valid backends continue serving.

Thus the check requires **`Accepted=True` *and* `ResolvedRefs=True` for the exact parent/generation**, plus `Programmed` if reported by the implementation, followed by live request tests. Even clean conditions do not guarantee data-plane SLOs.

### 7.5. What does missing `status.parents[]` mean?

Common causes:

1. Controller hasn't reconciled the Route yet or is failing.
2. `parentRefs` points to a nonexistent Gateway or wrong namespace/name.
3. GatewayClass is not managed by any active controller; the Route is **out of scope**.
4. Controller lacks permissions to watch Routes/parents or does not support the Route kind.
5. Newly created Route whose status hasn't updated yet.
6. Controller/CRD/version compatibility mismatch.

**Important:** Gateway API specifies that controllers do not write status for resources outside their managed scope. If `parentRef` does not target an in-scope Gateway, there may be **no status entry reporting an error**. In that case, compare `spec.parentRefs` against actual Gateways and verify controller/class rather than waiting indefinitely for `Accepted=False`.

## 8. Configurations that cause Route rejection or invalid references

### 8.1. `allowedRoutes`: Gateway decides who attaches

A listener can restrict Route kinds and namespaces:

```yaml
listeners:
  - name: http
    protocol: HTTP
    port: 80
    allowedRoutes:
      namespaces:
        from: Same
      kinds:
        - kind: HTTPRoute
```

With `from: Same`, only HTTPRoutes in the **same namespace as the Gateway** may attach to this listener. If an HTTPRoute in another namespace points to the Gateway, it may be rejected with `Accepted=False` and a reason like `NotAllowedByListeners` (if the controller watches it and writes status).

For cross-namespace patterns, a listener can use `from: Selector` with `selector.matchLabels` on Namespaces, or `from: All` if allowed by policy. Never relax `allowedRoutes` on a shared public Gateway just to bypass a lab error.

### 8.2. `ReferenceGrant` vs. `allowedRoutes`

The two authorization directions are distinct:

| Reference | Who permits it? | Example |
| --- | --- | --- |
| **Cross-namespace HTTPRoute attaches to Gateway** | `Gateway.spec.listeners[].allowedRoutes` | `orders/route` attaches to `ingress-platform/shared-gateway` |
| **HTTPRoute references cross-namespace backend Service** | `ReferenceGrant` in **target namespace holding the Service**, when required by API | `orders/route` sends traffic to `catalog/catalog-service` |
| **Listener uses cross-namespace TLS Secret** | Matching Gateway API/controller reference rules, potentially needing `ReferenceGrant` | Gateway uses cert in another namespace if supported |

`ReferenceGrant` is **not** how you let an HTTPRoute attach to a Gateway in another namespace; use `allowedRoutes` for that. Conversely, `allowedRoutes` **does not** replace `ReferenceGrant` when a Route targets a cross-namespace Service.

### 8.3. `ReferenceGrant` example (for study only)

```yaml
apiVersion: gateway.networking.k8s.io/v1beta1
kind: ReferenceGrant
metadata:
  name: allow-orders-to-catalog
  namespace: catalog
spec:
  from:
    - group: gateway.networking.k8s.io
      kind: HTTPRoute
      namespace: orders
  to:
    - group: ""
      kind: Service
      name: catalog-service
```

This permits HTTPRoutes in `orders` to reference Service `catalog-service` in `catalog` within grant bounds. This is a security resource governed **in the target namespace**; do not apply blindly to production.

When `backendRef` targets `catalog/catalog-service` without a matching Grant, the route may report `Accepted=True` yet `ResolvedRefs=False` with a reason like `RefNotPermitted`. Check namespace, name, kind, and port; `ReferenceGrant` does not prove the Service has Ready Pods.

**Compatibility:** Different Gateway API CRD/implementation versions may serve different `ReferenceGrant` versions; check `kubectl api-resources` and exact schemas before applying. The main lab **does not** need ReferenceGrant.

### 8.4. Listener hostname and Route hostnames do not intersect

If the listener sets `hostname: shop.apps.example` while the Route sets `hostnames: [api.apps.example]`, the controller has no shared hostname to attach that route onto the listener's traffic. When in scope, Route status may report `Accepted=False` with a hostname/listener reason such as `NoMatchingListenerHostname`.

Similarly, `sectionName: https` matching no listener named `https` can yield `Accepted=False` or no status entry depending on scope/implementation. Always check the real listener's **name, protocol, port, hostname, and `allowedRoutes`**.

### 8.5. `ResolvedRefs=False` on backends

Common reasons:

- `BackendNotFound`: target Service does not exist in the referenced namespace.
- `RefNotPermitted`: cross-namespace reference lacks a matching `ReferenceGrant`.
- `InvalidKind`: referenced kind is invalid/unsupported in that position.
- `UnsupportedProtocol`: backend protocol is unsupported by the implementation in this config.
- Other API/controller-defined reasons.

Never infer exact reasons solely from lesson wording: read the actual condition `message`, controller name, API version, and logs/Events when needed. When one backend is broken, **do not delete the Route** if other backends are serving production traffic; fix the source of truth under a safe change plan.

## 9. Interpreting conditions as a decision workflow

### 9.1. Do not use a single "healthy boolean" across all Gateway API objects

Systematic reading workflow:

```mermaid
flowchart TD
    A["Start: specific object and parent"] --> G{"Does observedGeneration match metadata.generation?"}
    G -->|No or missing| WAIT["No latest status yet; check controller/scope"]
    G -->|Yes| ACC{"Accepted=True?"}
    ACC -->|False/Unknown/absent| REASON["Inspect reason/message, class/parent/listener"]
    ACC -->|Yes| REF{"ResolvedRefs for scope in question?"}
    REF -->|False| FIX["Fix backend/Secret/Grant; do not assume full route validity"]
    REF -->|True or N/A| PROG{"Is Programmed reported for scope?"}
    PROG -->|False/Unknown| DP["Inspect controller and dataplane programming"]
    PROG -->|True or unreported| TEST["Verify address, listener, endpoints, real HTTP(S)"]
    TEST --> GOOD{"Expected backend response, SLO met?"}
    GOOD -->|Yes| DONE["Verified working at measurement time"]
    GOOD -->|No| NET["Inspect DNS/TLS/LB/Service/NetworkPolicy/app"]
```

This diagram is a reasoning framework; **not every condition applies at every tier**. For instance, `GatewayClass` focuses on `Accepted`; HTTPRoute focuses on per-parent `Accepted` and `ResolvedRefs`; `Gateway` typically reports `Accepted` and `Programmed`.

### 9.2. Conclusion matrix

| Signal | Valid conclusion | Next step |
| --- | --- | --- |
| `Accepted=True`, generation matches | Config accepted by controller in that scope | Inspect references, listener, and data plane |
| `Accepted=True`, `ResolvedRefs=False` | Partial config valid, at least one ref invalid | Read `reason/message`, Service/Grant/Secret |
| `Accepted=False`, `NotAllowedByListeners` | Route disallowed from attaching to listener | Verify namespace/kind/`allowedRoutes` |
| `Accepted=False`, non-intersecting hostname | Route incompatible with chosen listener | Fix `hostnames`/`sectionName` per owner |
| `Programmed=False/Unknown` on Gateway | No confirmation dataplane programming succeeded | Inspect controller, LB, listener, Events |
| `Programmed=True` on Gateway | Controller reports config programmed | Test network and HTTP from client vantage point |
| Stale generation in status | No status yet for current spec | Wait with timeout; check controller/scope/RBAC |
| Missing `status.parents[]` on Route | No evidence parent controller processed Route | Check `parentRef`, class, controller health |
| `attachedRoutes=1` | Listener reports one Route attached | Check Route refs, Service endpoints, and requests |
| `addresses[]` shows IP | Gateway reports bound address | Test LB reachability, firewall, DNS, listener |
| All statuses look good, HTTP 503 | Issue likely upstream/data plane | EndpointSlice, readiness, proxy logs, network |
| HTTP 200 yet stale status | Serving path works, yet latest state unverified | Check spec/`observedGeneration`, verify traffic hits right revision |

**Do not equate "config accepted" with "route safe for public exposure."** Security policies, TLS, and authentication still require independent verification.

## 10. `kubectl` commands to read status at the right level

### 10.1. Identify API/controller first

Read-only commands requiring appropriate permissions:

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s api-resources --api-group=gateway.networking.k8s.io
kubectl --context=kind-lab-k8s get gatewayclasses
kubectl --context=kind-lab-k8s get gateways -A
kubectl --context=kind-lab-k8s get httproutes -A
```

If CRDs are absent, `kubectl get gatewayclasses` reports that Kubernetes does not recognize the resource type. **Never self-install Gateway API CRDs or controllers on shared clusters**; that is a platform team operation requiring a compatibility matrix.

### 10.2. Read GatewayClass

Replace `APPROVED_CLASS` with a real name:

```bash
kubectl --context=kind-lab-k8s \
  get gatewayclass APPROVED_CLASS -o yaml

kubectl --context=kind-lab-k8s \
  get gatewayclass APPROVED_CLASS \
  -o jsonpath='{.metadata.generation}{"\n"}{range .status.conditions[*]}{.type}{"\t"}{.status}{"\t"}{.reason}{"\t"}{.observedGeneration}{"\n"}{end}'
```

The first line prints the object's generation; each following line prints `type status reason observedGeneration`. This raw check **does not auto-compare generations by machine**, yet gives operators clear side-by-side numbers.

### 10.3. Read Gateway and listeners

Replace `GATEWAY_NAMESPACE`/`GATEWAY_NAME`:

```bash
kubectl --context=kind-lab-k8s -n GATEWAY_NAMESPACE \
  get gateway GATEWAY_NAME -o yaml

kubectl --context=kind-lab-k8s -n GATEWAY_NAMESPACE \
  get gateway GATEWAY_NAME \
  -o jsonpath='{.metadata.generation}{"\n"}{range .status.conditions[*]}{.type}{"\t"}{.status}{"\t"}{.reason}{"\t"}{.observedGeneration}{"\n"}{end}'

kubectl --context=kind-lab-k8s -n GATEWAY_NAMESPACE \
  get gateway GATEWAY_NAME \
  -o jsonpath='{range .status.listeners[*]}LISTENER={.name} ATTACHED={.attachedRoutes}{"\n"}{range .conditions[*]}  {.type}{"\t"}{.status}{"\t"}{.reason}{"\t"}{.observedGeneration}{"\n"}{end}{end}'
```

If listener statuses haven't appeared, never assume they succeeded. Check GatewayClass, Gateway-level status, and controller health/permissions.

### 10.4. Read each parent of HTTPRoute

Replace `ROUTE_NAMESPACE`/`ROUTE_NAME`:

```bash
kubectl --context=kind-lab-k8s -n ROUTE_NAMESPACE \
  get httproute ROUTE_NAME -o yaml

kubectl --context=kind-lab-k8s -n ROUTE_NAMESPACE \
  get httproute ROUTE_NAME \
  -o jsonpath='{.metadata.generation}{"\n"}{range .status.parents[*]}PARENT={.parentRef.name} NS={.parentRef.namespace} SECTION={.parentRef.sectionName} CONTROLLER={.controllerName}{"\n"}{range .conditions[*]}  {.type}{"\t"}{.status}{"\t"}{.reason}{"\t"}{.observedGeneration}{"\n"}{end}{end}'
```

Optional fields such as `parentRef.namespace` or `sectionName` may print empty; understand API defaults and compare against `spec.parentRefs` rather than treating blank fields as errors automatically.

### 10.5. Using `jq` for structured analysis (optional)

If `jq` is installed on your admin machine, inspect route conditions alongside parents:

```bash
kubectl --context=kind-lab-k8s -n ROUTE_NAMESPACE \
  get httproute ROUTE_NAME -o json |
jq -r '
  "route_generation=" + (.metadata.generation|tostring),
  (.status.parents[]? |
    "parent=" + (.parentRef.namespace // "<same-namespace>") + "/" + .parentRef.name +
    " controller=" + .controllerName,
    (.conditions[]? |
      "  " + .type + "=" + .status +
      " reason=" + .reason +
      " observed=" + (.observedGeneration|tostring) +
      " message=" + (.message // "")
    )
  )
'
```

This is **read-only**, needing no cluster write rights. `jq` is an external tool outside Kubernetes; if unavailable, use `kubectl get -o yaml` or the JSONPath commands above.

**Limitation:** Script output prints conditions only. It does not check controller health, verify your intended parent entry is present, or prove HTTP requests succeed. Never use this output as the sole gate to send production traffic.

### 10.6. `kubectl describe` and `gwctl`

`kubectl describe gateway ...` or `kubectl describe httproute ...` can display conditions, reasons, and Events readably, though CustomResources sometimes omit nested details. `kubectl get -o yaml/json` remains the clearest verification path.

The Gateway API project offers `gwctl` to explore relationships and status across resources. If provided by your organization, use it per guidance/capabilities; this lesson does not assume `gwctl` is installed or allowed against your cluster.

## 11. From status to **end-to-end HTTP** evidence

### 11.1. Verification levels by layer

```mermaid
flowchart LR
    API["API object created"] --> ACC["Conditions Accepted / ResolvedRefs"]
    ACC --> PROG["Controller Programmed"]
    PROG --> LISTEN["Address + listener accept connections"]
    LISTEN --> RT["Host/path match HTTPRoute"]
    RT --> EP["Service has Ready endpoints"]
    EP --> APP["HTTP(S) response returns right content"]
```

An earlier step can succeed while a later step fails. **Concluding "it works" must rely on live client-path testing** and matching controller/app state, never on a single condition.

### 11.2. Check backends before blaming Gateway

A backend Service can exist without Ready endpoints:

```bash
kubectl --context=kind-lab-k8s -n APP_NAMESPACE \
  get service APP_SERVICE -o yaml
kubectl --context=kind-lab-k8s -n APP_NAMESPACE \
  get endpointslices -l kubernetes.io/service-name=APP_SERVICE
kubectl --context=kind-lab-k8s -n APP_NAMESPACE \
  get pods -o wide
```

Replace all placeholders. If Service selector/port is wrong or Pods are in `ImagePullBackOff`/`CrashLoopBackOff`, `HTTPRoute ResolvedRefs=True` can still be reported as long as the Service reference **exists validly**. It is not an application health check.

### 11.3. Test Host headers on an authorized HTTP listener

Once you have a **gateway address reachable from your test machine** and a lab-only HTTP Route:

```bash
curl --connect-timeout 5 -m 15 -v \
  -H 'Host: status-demo.apps.example' \
  http://APPROVED_GATEWAY_IP/
```

Replace `APPROVED_GATEWAY_IP` with the verified real IP and hostname with a host permitted by Gateway/listener/Route. If there is no HTTP listener on port 80, **do not** run this test against an HTTPS listener. Some Gateways use private addresses or other ports; target the exact entry point.

Verify:

- TCP connects to the right address/port.
- HTTP Host matches `HTTPRoute.spec.hostnames` and Gateway listener.
- Response code/body/headers match the **expected backend**, not just a generic proxy `200`.
- Gateway access/error logs and application logs if permitted.
- Latency, availability, and repeated failures across the observation window.

### 11.4. For HTTPS, verify certificate/SNI

If the listener is HTTPS with a valid hostname and certificate:

```bash
curl --connect-timeout 5 -m 15 -v \
  --resolve status-demo.apps.example:443:APPROVED_GATEWAY_IP \
  https://status-demo.apps.example/
```

`--resolve` keeps the hostname in the URL and TLS SNI while connecting to the specified IP. Never use `curl -k` to hide certificate errors when validating production readiness. If certificate/hostname are invalid or the TLS Secret isn't ready, fix the certificate and listener via proper workflows instead of skipping TLS verification.

### 11.5. What a smoke test still does not guarantee

One HTTP 200 from a client **does not guarantee**:

- All zones/nodes/replicas serve identically.
- Every Route host/path/filter has been tested.
- Load balancer health/rollout is completely stable.
- Certificates aren't about to expire.
- Upstreams won't throw sporadic 5xx under load.

For production, run synthetic checks across failure domains plus real traffic metrics (error rate, latency, volume) paired with fresh status.

## 12. Lab A — Inspect existing GatewayClass, Gateway, and Routes (read-only)

Lab A can run whenever the lab cluster has Gateway API CRDs installed and you have read permissions. **Requires creating zero resources.**

### 12.1. Initial conditions

- Use an approved **dev/lab** cluster, never production.
- Examples use context `kind-lab-k8s`; swap in your real context name.
- If `get gatewayclasses` or `get gateways -A` is denied by RBAC, ask the platform team for the permitted list; **never grant yourself `cluster-admin`**.

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context=kind-lab-k8s cluster-info
kubectl --context=kind-lab-k8s \
  api-resources --api-group=gateway.networking.k8s.io
kubectl --context=kind-lab-k8s get gatewayclasses
kubectl --context=kind-lab-k8s get gateways -A
kubectl --context=kind-lab-k8s get httproutes -A
```

If Gateway API CRDs/controllers are absent, **stop at the sample status analysis sections** rather than installing new networking components onto a shared cluster.

### 12.2. Identify a GatewayClass with an actual controller

Pick an existing class you can read:

```bash
kubectl --context=kind-lab-k8s \
  get gatewayclass APPROVED_CLASS -o yaml
```

Record:

```text
class name:
spec.controllerName:
metadata.generation:
status.conditions[type=Accepted]:
condition.observedGeneration:
controller version / scope (confirmed by platform team):
```

If `Accepted=False/Unknown` or `observedGeneration` is stale, **do not** assume the class works. Check controller health/parameters and status origin.

### 12.3. Inspect a specific Gateway

Pick a Gateway the platform team permits reading:

```bash
kubectl --context=kind-lab-k8s -n GATEWAY_NAMESPACE \
  get gateway GATEWAY_NAME -o yaml
```

Fill in:

| Fact | Value observed from cluster |
| --- | --- |
| `spec.gatewayClassName` | ... |
| `metadata.generation` | ... |
| `status.conditions[Accepted]` | ... |
| `status.conditions[Programmed]` | ... |
| `status.addresses[]` | ... |
| Each listener's name, port, protocol | ... |
| `status.listeners[].conditions[]` | ... |
| Listener `allowedRoutes` | ... |
| `attachedRoutes` per listener | ... |

Evaluate the intended listener, **not** only the overall Gateway. If the listener shows `Conflicted=True` or `ResolvedRefs=False`, contact the Gateway owner; never edit shared controllers/listeners to test.

### 12.4. Inspect an authorized Route

If an HTTPRoute exists in a lab namespace you can view:

```bash
kubectl --context=kind-lab-k8s -n ROUTE_NAMESPACE \
  get httproute ROUTE_NAME -o yaml
```

Cross-check:

1. Does `spec.parentRefs` point to the right Gateway/listener?
2. Does `status.parents[]` have a matching entry?
3. Does `controllerName` match the GatewayClass owner controller?
4. Are `Accepted=True` and `ResolvedRefs=True` for that parent/generation?
5. If `Programmed` is present, what is its value?
6. Does the backend Service exist with Ready endpoints?
7. Is there a client HTTP(S) test path approved by the platform team?

**Lab A completion criterion:** state conclusions per layer, e.g., "route accepted/references resolved, external cluster access not yet proven," rather than a single unsubstantiated word `healthy`.

## 13. Lab B (optional) — Create a small HTTPRoute on an approved lab Gateway

Run Lab B only when **all conditions** below are confirmed:

- Gateway API CRDs and controller **are already installed and healthy**.
- The platform team provides an **existing lab Gateway** permitting HTTPRoutes from a dedicated namespace, with known listener/hostname/port.
- You have permission to create Namespace, ConfigMap, Deployment, Service, HTTPRoute in the lab namespace.
- The Route/hostname will not expose unauthorized backends or conflict with active routes.
- Cluster can pull `nginx:stable-alpine` and has minimal spare capacity.
- The Gateway/entrypoint permits learner testing, or the lab stops at status inspection.

**Do not create a new Gateway solely for this exercise:** creating a Gateway can provision a real public LB or incur cloud costs. If no suitable lab Gateway exists, skip Lab B and study the status examples in Sections 5–9.

### 13.1. Verify `allowedRoutes` and hostname before writing

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s -n GATEWAY_NAMESPACE \
  get gateway GATEWAY_NAME -o yaml
kubectl --context=kind-lab-k8s \
  get gatewayclass APPROVED_CLASS -o yaml
```

Confirm:

- Gateway listener `name`, `protocol`, `port`, and `hostname`.
- Whether listener `allowedRoutes.namespaces` allows the namespace you will create.
- Listener `allowedRoutes.kinds` accepts `HTTPRoute`.
- Lab hostname is approved and intersects the listener.
- No other route claims the same hostname/path.
- HTTP(S) access address/path is permitted for the lab.

Examples below assume an HTTP listener named `http` permitting the new namespace; **if your cluster differs, adjust your manifest to match**—never edit shared listeners.

### 13.2. Dedicated namespace and self-contained backend

Create a dedicated namespace:

```bash
kubectl --context=kind-lab-k8s create namespace gateway-status-lab
kubectl --context=kind-lab-k8s -n gateway-status-lab \
  auth can-i create httproutes.gateway.networking.k8s.io
```

If the namespace already exists, stop and check owner/resources before using it; never overwrite someone else's namespace.

Save `gateway-status-backend.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: status-html
  namespace: gateway-status-lab
data:
  index.html: |
    <html><body>GATEWAY STATUS LAB OK</body></html>
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: status-web
  namespace: gateway-status-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: status-web
  template:
    metadata:
      labels:
        app: status-web
    spec:
      containers:
        - name: nginx
          image: nginx:stable-alpine
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
          resources:
            requests:
              cpu: "20m"
              memory: "32Mi"
            limits:
              cpu: "100m"
              memory: "128Mi"
          volumeMounts:
            - name: html
              mountPath: /usr/share/nginx/html
              readOnly: true
      volumes:
        - name: html
          configMap:
            name: status-html
---
apiVersion: v1
kind: Service
metadata:
  name: status-web
  namespace: gateway-status-lab
spec:
  type: ClusterIP
  selector:
    app: status-web
  ports:
    - name: http
      port: 80
      targetPort: http
```

Apply once context/namespace are confirmed:

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server \
  -f gateway-status-backend.yaml
kubectl --context=kind-lab-k8s apply \
  -f gateway-status-backend.yaml
kubectl --context=kind-lab-k8s -n gateway-status-lab \
  rollout status deployment/status-web --timeout=180s
kubectl --context=kind-lab-k8s -n gateway-status-lab \
  get pods,services,configmaps -o wide
kubectl --context=kind-lab-k8s -n gateway-status-lab \
  get endpointslices -l kubernetes.io/service-name=status-web
```

If the Service lacks Ready endpoints, fix the backend **before** testing the Gateway. Deployment Ready proves the basic app works inside the Pod; it does not prove the controller can reach it.

### 13.3. HTTPRoute attaching to the **existing** lab Gateway

Save `gateway-status-route.yaml`, replacing **all placeholders** per the approved Gateway:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: status-demo
  namespace: gateway-status-lab
spec:
  parentRefs:
    - name: REPLACE_WITH_GATEWAY_NAME
      namespace: REPLACE_WITH_GATEWAY_NAMESPACE
      sectionName: REPLACE_WITH_APPROVED_LISTENER
  hostnames:
    - status-demo.apps.example
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /
      backendRefs:
        - name: status-web
          port: 80
```

**Never apply the version with placeholders.** Substitute the real Gateway name/namespace, listener name, and lab hostname matching `allowedRoutes` and the listener. If the listener serves only a specific hostname or requires TLS, use compatible hostname/protocol. Never edit a shared Gateway to force it to accept an unpermitted route.

Use server dry-run before writing:

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server \
  -f gateway-status-route.yaml
kubectl --context=kind-lab-k8s apply \
  -f gateway-status-route.yaml
kubectl --context=kind-lab-k8s -n gateway-status-lab \
  get httproute status-demo -o yaml
```

Server dry-run validates schema/admission **rather than proving controller `Accepted`**. After `apply`, the controller needs time to reconcile asynchronously.

### 13.4. Inspect status and compare generations

```bash
kubectl --context=kind-lab-k8s -n gateway-status-lab \
  get httproute status-demo \
  -o jsonpath='{.metadata.generation}{"\n"}{range .status.parents[*]}PARENT={.parentRef.name} NS={.parentRef.namespace}{"\n"}{range .conditions[*]}  {.type}{"\t"}{.status}{"\t"}{.reason}{"\t"}{.observedGeneration}{"\n"}{end}{end}'

kubectl --context=kind-lab-k8s -n GATEWAY_NAMESPACE \
  get gateway GATEWAY_NAME -o yaml
```

Replace `GATEWAY_NAMESPACE` and `GATEWAY_NAME` with the real parent. When the route is accepted, expect:

- A `status.parents[]` entry pointing to the right Gateway/controller.
- `Accepted=True` for that parent.
- `ResolvedRefs=True` if the same-namespace backend Service exists and refs are valid.
- `observedGeneration` in conditions equals Route `metadata.generation`.
- Gateway and matching listener show up-to-date conditions; `attachedRoutes` may increment with attached Routes.
- `Programmed` may appear per level/implementation and must be interpreted accurately.

If `Accepted=False`, inspect `reason/message` before editing; most likely the namespace is blocked by `allowedRoutes` or hostname/`sectionName` mismatches. Never relax shared listeners or create unnecessary `ReferenceGrant` objects just to complete the lab.

### 13.5. Verify traffic if an endpoint is permitted

Only when a lab Gateway endpoint exists and the listener is HTTP:

```bash
curl --connect-timeout 5 -m 15 -v \
  -H 'Host: status-demo.apps.example' \
  http://APPROVED_GATEWAY_IP/
```

Expect body containing `GATEWAY STATUS LAB OK`. If the route uses HTTPS, verify SNI/certificate via the method in Section 11; never downgrade to HTTP solely for convenience.

Distinguishing outcomes:

| Observation | Conclusion |
| --- | --- |
| `Accepted=True`, `ResolvedRefs=True`; `curl` succeeds | Route accepted and **that specific test path** works |
| `Accepted=True`, `ResolvedRefs=True`; `curl` times out | Inspect Gateway address, LB/firewall, listener, DNS, dataplane |
| `Accepted=True`, `ResolvedRefs=False` | Fix ref/backend per `reason/message` before drawing conclusions |
| `Accepted=False` | Fix attachment/listener/host/rule per reason; never edit shared Gateway |
| No `status.parents[]` | Inspect `parentRef`/class/controller scope and reconciliation lag |
| `curl` returns 404 yet status looks healthy | Host/path mismatch, controller hasn't synced, or app/proxy returned 404 |
| `curl` returns 503 | Backend endpoints/proxy dataplane/health need debugging; never guess solely from status code |

### 13.6. Do not intentionally induce errors on production Gateways

To study negative conditions, **read the status examples in Sections 7–9** rather than applying a deliberately broken Route onto a live Gateway. If a **dedicated** fault-injection Gateway exists and is approved, advanced practice can simulate `BackendNotFound`/`NotAllowedByListeners`. That is outside this basic lab's requirements.

## 14. Layered condition troubleshooting table

### 14.1. Sequential investigation runbook

1. **Right context/namespace and object?** Record name, UID, `metadata.generation`, last edit time.
2. **Do Gateway API/controller exist?** Check CRDs, GatewayClass `Accepted`, and owner `spec.controllerName`.
3. **Is Gateway accepted and programmed?** Inspect `status.conditions[]`, addresses, and `observedGeneration`.
4. **Is the target listener valid?** Inspect name/protocol/port/hostname/`allowedRoutes` plus `status.listeners[]`.
5. **Did parent controller accept HTTPRoute?** Cross-check `spec.parentRefs` with `status.parents[]`, `Accepted`, `ResolvedRefs`, and generation.
6. **Are references valid?** Inspect Service, backend port, ReferenceGrant if cross-namespace backend exists, TLS Secret if listener uses it.
7. **Is the application ready?** Service selector, EndpointSlice, Pod readiness/logs, NetworkPolicy.
8. **Are data plane/entry point working?** LB address, routes, firewalls, DNS, TLS, HTTP Host/path, proxy logs.
9. **Fix in the source of truth:** manifest/GitOps/controller policy per permissions; avoid ad-hoc live patches.
10. **Verify after fix:** conditions at new generation + right backend response from a real client path; monitor errors and roll back if needed.

### 14.2. Typical symptom matrix

| Symptom | What to inspect | Remediation direction |
| --- | --- | --- |
| GatewayClass not found | CRDs/API not installed, missing RBAC, wrong name | Platform team confirms API/controller and permissions |
| GatewayClass `Accepted=False` | Controller/`parametersRef`/identifier | Read `reason/message`, controller owner |
| Gateway `Accepted=Unknown` persistently | Controller not reconciling, RBAC, or scope | Controller health/events, generation |
| Gateway `Programmed=False` | LB/proxy/listener programming incomplete | Dataplane/controller logs, provider quotas |
| Gateway `Programmed=True` yet no traffic | Address/reachability/DNS/firewall/TLS/app | Synthetic HTTP to exact listener/path |
| Gateway listener `Conflicted=True` | Conflicting port/protocol/hostname/listener rules | Inspect all listeners and policy |
| Listener `ResolvedRefs=False` | Invalid TLS Secret/kind/reference | Fix refs without printing secret data |
| Listener `attachedRoutes=0` | Route unattached, `parentRefs`/`allowedRoutes`/hostname | Read Route parent conditions and listener spec |
| Route lacks `status.parents[]` | Wrong `parentRef`, out-of-scope controller, or unreconciled | Check Gateway existence, class/controller |
| Route `Accepted=False` `NotAllowedByListeners` | Gateway disallows namespace/kind attachment | Check `allowedRoutes`; never relax public gateway arbitrarily |
| Route `Accepted=False` `NoMatchingListenerHostname` | Hostname/`sectionName` incompatible | Compare route host with listener hostname |
| Route `Accepted=True`, `ResolvedRefs=False` | Missing backend or missing ReferenceGrant | Read `BackendNotFound`/`RefNotPermitted` |
| Route `Accepted=True`, HTTP 404 | Route not programmed yet, Host/path mismatch, proxy/app 404 | Compare hostname, listener, fresh status, and logs |
| Route status healthy, HTTP 503 | Service likely lacks Ready backends | Inspect EndpointSlice, readiness, proxy logs |
| HTTP 200 yet stale condition generation | Controller hasn't confirmed new spec | Check revision/test path; wait for reconcile |
| One parent works, another fails | Each `status.parents[]` is independent | Analyze the exact parent/controller |
| TLS handshake failure | Certificate/SNI/listener/TLS mode | Verify hostname, cert SAN, and Secret |
| Route post-rollout still hits old backend | Stale generation/controller cache, Service refs, GitOps race | Compare current spec, status, endpoints, dataplane |

### 14.3. Meaning of overview `kubectl get` tables

`kubectl get gateways` or `kubectl get httproutes` tables summarize `ADDRESS`, hostnames, or conditions via CRD-defined columns. Summary columns rarely **display every condition across every parent/listener**.

Therefore during incidents:

- Use summary tables to **pick objects**.
- Use `get -o yaml/json` to **read full status**.
- Use `describe`/Events and controller logs when status is insufficient.
- Use HTTP(S) synthetic tests to **verify the dataplane**.

Never treat a summary "Accepted" column as sole proof for the entire system.

## 15. Automation, monitoring, and rollout criteria

### 15.1. "Configuration reconciled" checks should be explicit

For a specific Gateway, configuration verification can require:

- `GatewayClass Accepted=True` at current `observedGeneration`.
- `Gateway Accepted=True` and `Programmed=True` at current generation (per implementation conditions).
- Target HTTP/HTTPS listeners showing `Accepted=True`, `Programmed=True` if reported, and no `Conflicted=True`.
- HTTPRoute has a `status.parents[]` entry **for the right parent/controller** with `Accepted=True` and `ResolvedRefs=True` at the Route's current generation.
- No error conditions on route/backend/listener required by SLOs.

**This covers configuration only**, not the full workflow. Live request verification must still follow.

### 15.2. "Traffic ready" checks should include independent evidence

For production:

1. Valid client network path to the Gateway listener.
2. TLS chain/hostname and redirects/auth if required.
3. HTTP status/body/headers from the **expected backend** on concrete hosts/paths.
4. Service EndpointSlice has Ready backends and healthy app metrics.
5. Error rates/latency below SLO thresholds over an observation window.
6. Multi-zone/multi-node health checks representing critical locations.
7. Rollback plan and assigned owners if control plane and data plane diverge.

**Never label a route "Healthy" solely because `Programmed=True`** if HTTP(S) probes from key clients are failing.

### 15.3. Monitor status by condition type, not by counting True conditions

An alerting system should:

- Query each condition **by type** and scope (GatewayClass/Gateway/listener/Route parent).
- Alert when generation updates lag abnormally after a change.
- Distinguish `False`, `Unknown`, absent status, and negative-polarity errors.
- Tag alerts with owner/controller, namespace, Gateway, listener, and Route.
- Combine controller error metrics, proxy 5xx, DNS/TLS failures, and endpoint health.
- Reduce false positives using reasonable reconciliation grace windows rather than firing instantly on every `apply`.
- Keep Secret values, tokens/cookies, and sensitive data out of logs/traces.

### 15.4. Permissions and scope governance

In multi-team environments:

- Platform manages GatewayClass, shared Gateways/listeners, and controllers.
- App teams manage HTTPRoutes/Services/Deployments in permitted namespaces.
- `allowedRoutes` restricts which namespaces may attach to listeners.
- `ReferenceGrant` is managed by **target** namespaces when approving cross-namespace backend refs.
- RBAC/admission and security policies govern who can expose Services via public gateways.
- Never spin up public Gateways/Listeners or hijack another app's hostname just to test conditions.

Reading status rarely requires write rights; never reach for `cluster-admin` when `get/list/describe` on Gateways/Routes and Services suffice.

## 16. Lab cleanup and safety notes

If you ran Lab B, verify before cleanup that only test resources from this lesson exist:

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s -n gateway-status-lab \
  get httproutes,deployments,services,configmaps,pods
kubectl --context=kind-lab-k8s get namespace gateway-status-lab
```

**Only if** namespace `gateway-status-lab` was created solely for this exercise, holds no other users' data/workloads, and you have deletion rights:

```bash
kubectl --context=kind-lab-k8s delete namespace gateway-status-lab
```

Deleting a namespace deletes **all namespaced resources** inside it. If using a shared namespace, do not delete the namespace; delete only the lab HTTPRoute/Service/Deployment/ConfigMap whose ownership you verified.

**Never delete** GatewayClass, shared Gateways, controllers, TLS Secrets, another team's `ReferenceGrant`, or cloud load balancers to "clean up a lab." Those resources were not created by this lesson.

## 17. Exercises and verification scenarios

### Exercise 1 — `observedGeneration` and stale status

`Gateway.metadata.generation=7`. `status.conditions[Accepted]` has `status=True`, `observedGeneration=6`, while `Programmed=True`, `observedGeneration=7`. Can you state that the current Gateway is fully accepted and programmed? What else must be verified?

### Exercise 2 — Route with two parents

An HTTPRoute attaches to Gateways A and B. Entry A has `Accepted=True`/`ResolvedRefs=True`; entry B has `Accepted=False` with reason `NotAllowedByListeners`. How should you report status structurally? Does HTTP succeeding at endpoint A prove endpoint B works?

### Exercise 3 — `Accepted=True` yet broken backend

A Route has two equal-weight `backendRefs`, and the second Service does not exist. Parent conditions show `Accepted=True`, `ResolvedRefs=False`, `reason=BackendNotFound`. Why isn't this a contradiction? Describe the traffic risk and how to fix it safely.

### Exercise 4 — Missing `status.parents[]`

You create an HTTPRoute referencing `ingress-platform/unknown-gateway`, yet Route status is empty. Can you reliably wait for `Accepted=False` to appear? Which `parentRefs`, GatewayClass/controller scope, and namespace must be checked?

### Exercise 5 — Listener conflict

A Gateway has two listeners with identical port/protocol/hostname so the API considers them indistinguishable. One listener reports `Conflicted=True`. Why can't `status.addresses[]` having an IP serve as proof that both listeners work?

### Exercise 6 — `allowedRoutes` and `ReferenceGrant`

An HTTPRoute in namespace `orders` attaches to a Gateway in namespace `edge` and targets a backend Service in namespace `catalog`. Point out the **two separate reference permissions** involved: where does `allowedRoutes` live, and which namespace issues `ReferenceGrant`? Why is creating only one of them insufficient?

### Exercise 7 — Gateway Programmed yet HTTP times out

Gateway reports `Accepted=True`, `Programmed=True`, `addresses[0]=IP`; HTTPRoute reports `Accepted=True`, `ResolvedRefs=True`. `curl` to the IP from your laptop times out. List how to check private/public address, firewalls, LB listener, Route Host, Service endpoints, and DNS.

### Exercise 8 — HTTP 503 after backend rollout

Gateway and Route conditions remain green, yet the backend Deployment just rolled out and temporarily has zero Ready Pods. Why does `ResolvedRefs=True` not substitute for readiness? Which Service/EndpointSlice/Pod fields must you inspect?

### Exercise 9 — Correctness of a CI script

A CI pipeline checks `.status.parents[0].conditions[0].status=="True"` and declares the route healthy. Identify at least five design flaws and propose better criteria using scope, condition type, generation, and HTTP probes.

### Exercise 10 — Reading illustrative status data

Given status:

```yaml
metadata:
  generation: 4
status:
  parents:
    - parentRef:
        name: edge-gw
      controllerName: example.com/gateway-controller
      conditions:
        - type: Accepted
          status: "True"
          observedGeneration: 4
          reason: Accepted
          lastTransitionTime: "2026-11-29T03:00:00Z"
        - type: ResolvedRefs
          status: "False"
          observedGeneration: 4
          reason: RefNotPermitted
          lastTransitionTime: "2026-11-29T03:00:00Z"
```

Write a **two-sentence** conclusion distinguishing what was accepted from the reference permission error. Provide three read-only commands/sources to inspect the Gateway listener, backend namespace, and ReferenceGrant. Do not use the fake `example.com/gateway-controller` name to query a real cluster.

### Exercise 11 — A status record unchanged for a long time

`lastTransitionTime` for `Accepted=True` is 30 days old, `metadata.generation=2` and `observedGeneration=2`, and the controller is healthy. Is the status definitely stale? Why doesn't this timestamp mean "last checked by controller"?

### Exercise 12 — Writing a production rollout verification runbook

Write a two-phase runbook: (1) **control plane/configuration** — GatewayClass, Gateway, listener, HTTPRoute parent conditions/generation; (2) **data plane/application** — DNS/TLS, HTTP(S) request, right backend, error rate/latency, and rollback. State what evidence should be saved for on-call and the stop-rollout criteria when tests fail.

## 18. Key takeaways and references

- **There is no single "Gateway healthy" field.** Inspect each tier: GatewayClass, Gateway, listener, and per-parent HTTPRoute.
- **`Accepted=True` means configuration is valid enough to process**, not that all backends are valid, the data plane is serving, or clients can connect.
- **`Programmed=True` marks that the controller programmed the dataplane**, not proof of HTTP 200 or valid TLS/public DNS.
- **`ResolvedRefs=True` means references are valid**, not that backend Pods are Ready. `ResolvedRefs=False` requires reading `reason/message`; the Route may still show `Accepted=True`.
- **`Conflicted=True` on a listener is a fault signal**, opposite in polarity to Accepted/Programmed.
- **`observedGeneration` must be compared against `metadata.generation` of the exact same object**, including listener/parent statuses; stale status does not verify a new spec.
- **`HTTPRoute.status.parents[]` can contain multiple entries**, one per parent/controller. Never generalize from the first element.
- **Missing route parent status** can stem from a wrong `parentRef` or being outside controller scope, not necessarily `Accepted=False`.
- **`allowedRoutes` permits Route → Gateway attachment**, whereas **`ReferenceGrant`** authorizes cross-namespace references such as Route → backend Service.
- **Safe operations:** read status first, verify controller and backend, then test end-to-end HTTP(S). Never create public Gateways/LBs or alter shared Gateways just to run a lab.

### Official documentation and references

- [Gateway API — Troubleshooting and Status](https://gateway-api.sigs.k8s.io/docs/concepts/troubleshooting/)
- [Gateway API — GatewayClass](https://gateway-api.sigs.k8s.io/reference/api-types/gatewayclass/)
- [Gateway API — Gateway](https://gateway-api.sigs.k8s.io/reference/api-types/gateway/)
- [Gateway API — HTTPRoute](https://gateway-api.sigs.k8s.io/reference/api-types/httproute/)
- [Gateway API — Implementer's Guide: Status Conditions](https://gateway-api.sigs.k8s.io/guides/implementers-guide/)
- [Gateway API — API Specification](https://gateway-api.sigs.k8s.io/reference/api-spec/)
- [Gateway API — ReferenceGrant](https://gateway-api.sigs.k8s.io/reference/spec/#gateway.networking.k8s.io/v1beta1.ReferenceGrant)
- [Gateway API — Cross-Namespace Routing](https://gateway-api.sigs.k8s.io/guides/multiple-ns/)
- [Kubernetes — Service](https://kubernetes.io/docs/concepts/services-networking/service/)
- [Kubernetes — EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/)
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/)
- [Kubernetes — RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
