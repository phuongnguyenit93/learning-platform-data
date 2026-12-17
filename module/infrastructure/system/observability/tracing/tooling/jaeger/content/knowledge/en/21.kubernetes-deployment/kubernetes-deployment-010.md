# NetworkPolicies, Workload Identity, and Backend Access Control

Jaeger v2 running on Kubernetes must connect to multiple components: applications or OpenTelemetry Collectors sending traces via OTLP, trace storage backends like OpenSearch/Elasticsearch, Kafka if buffering is used, and supporting services such as DNS and identity providers. Security configuration must answer three separate questions: which workloads may connect over the network, what identity does a workload authenticate with, and what actions is that identity permitted to perform on the backend?

NetworkPolicy controls network flows at the pod, namespace, protocol, and port levels. ServiceAccounts paired with workload identity mechanisms provide an identity to the process inside the pod. Backend authorization decides what that identity can read, write, or administer. These three layers complement one another; an allowed network connection does not imply the caller is authenticated or authorized to write traces.

## 1. Control Layers in the Jaeger Architecture

A deployment can involve the following primary flows:

~~~text
Applications / OpenTelemetry Collector
             |
             | OTLP gRPC/HTTP
             v
        Jaeger v2 pods
             |
             +------> OpenSearch / Elasticsearch
             |
             +------> Kafka (if buffering)
             |
             +------> Object storage / other services
             |
             +------> DNS and identity provider

Operator / Jaeger UI
             |
             v
        Query endpoint
~~~

Each arrow represents a connectivity relationship that must be mapped to your actual deployment. For instance, a Collector can send OTLP to Jaeger, and Jaeger opens outbound connections to storage. If Query and ingestion run as separate workloads, policies should also be separated according to actual pod labels and ports.

There are three control layers:

| Layer | Mechanism | Question Answered |
|---|---|---|
| Network | Kubernetes NetworkPolicy, CNI policy, firewalls | Which pods can connect to which pods/IPs/ports? |
| Workload identity | Kubernetes ServiceAccount, OIDC federation, cloud workload identity | Under what identity is the process running? |
| Backend authorization | IAM roles, database roles, index permissions, Kafka ACLs | What operations is that identity allowed to perform? |

TLS/mTLS adds in-transit encryption and can perform mutual endpoint authentication when certificates are verified properly. TLS does not replace backend authorization; NetworkPolicy does not authenticate callers either.

## 2. At What Scope Does NetworkPolicy Operate?

Kubernetes NetworkPolicies select pods via namespace and pod selectors, then define ingress, egress, or both. Policies take effect only when the cluster's CNI plugin enforces NetworkPolicies. If the CNI lacks support or policy enforcement is disabled, manifests may be accepted by the API server without enforcing any actual network restrictions.

Key rules:

- A policy applies only to pods matching `podSelector` within the policy's namespace.
- Once a pod is selected by an ingress policy, its ingress becomes isolated; only flows permitted by applicable ingress policies are allowed.
- Egress becomes isolated similarly when a pod is selected by an egress policy.
- Multiple NetworkPolicies selecting the same pod are additive: any flow permitted by at least one matching policy is allowed.
- Standard NetworkPolicies filter primarily at L3/L4 using addresses, namespace/pod selectors, protocols, and ports; they do not replace policies based on HTTP paths, hostnames, or user identities.
- Behavior regarding `hostNetwork`, node traffic, service meshes, and certain special paths may depend on the CNI.

Because policies are additive, adding an overly broad allow policy can defeat the restrictions of a default-deny policy. Manage the complete set of policies applied to a workload rather than evaluating a single manifest in isolation.

## 3. Starting with Scoped Default-Deny

A safe approach is selecting the target Jaeger pods, isolating ingress and egress, and then adding back required flows. The following example creates a default-deny egress policy for pods matching illustrative labels:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: jaeger-deny-egress-by-default
  namespace: observability
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: jaeger
  policyTypes:
    - Egress
~~~

To isolate ingress as well, create a similar policy with `policyTypes` listing `Ingress`. Only apply default-deny after inventorying all required flows and preparing validation tests; applying it immediately to live workloads can stop receivers from accepting OTLP or prevent storage exporters from writing data.

Labels in the example must match your actual Jaeger v2 pod labels. Do not assume Helm charts, Operators, or custom manifests use identical labels. Inspect live pod labels and namespace labels in your target cluster before applying.

## 4. Allowing OTLP from Authorized Trace Senders

If Jaeger receives OTLP gRPC and OTLP HTTP, allow only namespaces or pods designated to send telemetry. Example:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-otlp-from-collectors
  namespace: observability
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: jaeger
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: telemetry
          podSelector:
            matchLabels:
              app.kubernetes.io/name: opentelemetry-collector
      ports:
        - protocol: TCP
          port: 4317
        - protocol: TCP
          port: 4318
~~~

Within a single peer rule, placing `namespaceSelector` and `podSelector` inside the same `from` list item means pods must satisfy both conditions. Placing them as two separate `from` items results in allowing pods matching the namespace selector OR pods matching the pod selector, which is usually broader than intended.

Ports `4317` and `4318` are standard OTLP gRPC/HTTP ports, not a guarantee that every Jaeger v2 deployment listens on them. Cross-check your receiver configuration and container ports. If Collectors run across multiple namespaces, add explicit namespace/pod selectors rather than opening the entire cluster CIDR.

If applications send OTLP directly, the policy should target the exact source workloads and open only the required receiver ports. Avoid opening receivers to an entire namespace just to get a connectivity test passing.

## 5. Allowing Jaeger to Access the Trace Storage Backend

Jaeger typically requires outbound access to trace storage. With OpenSearch/Elasticsearch inside Kubernetes, you can restrict egress by namespace and pod labels:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: jaeger-to-search-storage
  namespace: observability
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: jaeger
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: data
          podSelector:
            matchLabels:
              app.kubernetes.io/name: opensearch
      ports:
        - protocol: TCP
          port: 9200
~~~

Port `9200` is a common example for the OpenSearch/Elasticsearch HTTP API. If the cluster uses another port, an HTTPS listener, a service proxy, or a managed endpoint outside Kubernetes, adapt to your actual topology. Standard NetworkPolicy selectors match in-cluster pods only; they do not automatically resolve DNS names of managed services.

For Kafka, create dedicated policies targeting broker pods and actual listener ports. For external object storage or managed databases outside the cluster, consider egress gateways, private endpoints, firewalls, or CNI policy extensions where supported. Never open egress to `0.0.0.0/0` as a default fix before identifying destination endpoints.

## 6. Do Not Forget DNS and Supporting Services

Once default-deny egress is applied, Jaeger may fail to resolve storage hostnames or identity provider endpoints. Allow DNS to the appropriate CoreDNS pods or DNS service as supported by the CNI.

Illustrative DNS policy:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: jaeger-allow-cluster-dns
  namespace: observability
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: jaeger
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
~~~

CoreDNS labels can differ across clusters; inspect the live labels on DNS pods. Some CNIs handle egress to ClusterIPs versus post-NAT endpoints differently, so always test DNS resolution after applying the policy.

Beyond DNS, workloads may need access to identity token endpoints, proxies, certificate services, or telemetry backends. Allow only destinations identified in configurations and connection logs; avoid broad allow rules solely to silence timeout errors.

## 7. Kubernetes ServiceAccount as Workload Identity

Every pod can run under a Kubernetes `ServiceAccount` specified in the pod spec. A ServiceAccount establishes in-cluster identity and can authenticate to the Kubernetes API or act as input for workload identity federation.

Example:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: jaeger
  namespace: observability
automountServiceAccountToken: false
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: jaeger
  namespace: observability
spec:
  replicas: 2
  selector:
    matchLabels:
      app.kubernetes.io/name: jaeger
  template:
    metadata:
      labels:
        app.kubernetes.io/name: jaeger
    spec:
      serviceAccountName: jaeger
      containers:
        - name: jaeger
          image: example.invalid/jaeger-v2:replace-with-approved-version
~~~

This illustrates Kubernetes structure; image, commands, ports, and deployment fields must come from your actual deployment manifest. `automountServiceAccountToken: false` fits when the process does not need the default Kubernetes API token. If cloud workload identity or an integration requires a projected token, configure token projection and audience per that mechanism; do not disable tokens mechanically.

Avoid using the `default` ServiceAccount for every workload. Create distinct identities for Jaeger Query/Collector or separated components when they require different backend permissions. This limits permissions if a single component is compromised.

## 8. Workload Identity for External Backends

When storage is a managed service, avoid embedding long-lived access keys into images or manifests. Cloud platforms generally support binding Kubernetes ServiceAccounts to cloud identities via OIDC federation or equivalent mechanisms.

Common patterns:

- Amazon EKS can use IAM Roles for Service Accounts (IRSA) or EKS Pod Identity depending on cluster configuration.
- Google Kubernetes Engine can bind a Kubernetes ServiceAccount to a Google service account via Workload Identity Federation for GKE.
- Azure Kubernetes Service can use Microsoft Entra Workload ID with federated identity credentials.
- Other platforms may use OIDC federation, SPIFFE/SPIRE, or secret brokers.

Annotation names, labels, audiences, and setup steps vary by platform. Follow your cluster/provider documentation and verify token projection, issuer, subject, and audience. Never copy EKS annotations onto GKE or AKS.

Workload identity helps only when the backend or an identity-aware proxy accepts that identity. For example, managed OpenSearch may support IAM-based authentication depending on the service, whereas self-managed OpenSearch may require client certificates, basic authentication, or a dedicated security plugin. Kafka may use mTLS, SASL/SCRAM, or OAuth depending on listeners. Match the mechanism supported by your backend.

## 9. Distinguishing NetworkPolicy, RBAC, and Backend Authorization

These mechanisms govern different domains:

| Mechanism | Scope | Example Permission |
|---|---|---|
| NetworkPolicy | Network connectivity between pods/endpoints | Jaeger pod can open TCP connections to OpenSearch port |
| Kubernetes RBAC | Operations against the Kubernetes API | ServiceAccount can read specific ConfigMaps or Secrets |
| Cloud IAM / workload identity | Identity and permissions on cloud resources | Jaeger is authorized to write to a managed endpoint |
| Backend authorization | Resources and operations inside the backend | Write to specific trace indices; produce to a designated Kafka topic |
| TLS/mTLS | Encryption and peer connection authentication | Verify server certificate or client certificate |

A policy allowing TCP 9200 does not grant document indexing rights. An IAM role permitting storage writes does not automatically open network paths to the endpoint. A ServiceAccount needing no Kubernetes API access should not receive broad ClusterRoles simply because Jaeger writes traces to a backend.

## 10. Least Privilege on OpenSearch/Elasticsearch

The Jaeger storage exporter generally needs trace write permissions and may need metadata read or template/index management permissions depending on the adapter and bootstrap setup. The Query component needs read access to trace data and relevant indices. Never grant cluster-admin or full OpenSearch administrative privileges merely to bypass permission errors.

Separate:

- Permissions to initialize indices/templates/mappings during provisioning.
- Document write permissions for the storage exporter at runtime.
- Trace search/read permissions for the Query service.
- Index administration, snapshot, and lifecycle permissions for operators.

If the exporter and Query run in the same process or share backend credentials, permission separation may be constrained by the deployment architecture. When stricter least privilege is needed, consider separating workloads or using backend roles scoped to appropriate indices and actions.

With self-managed Elasticsearch/OpenSearch, authentication may rely on username/password, client certificates, or a security plugin. Store credentials in Kubernetes Secrets encrypted at rest per cluster configuration, an external secret manager, or a secret CSI driver. Never commit passwords into Git or pass credentials as command-line arguments visible in process lists or logs.

## 11. Permissions for Kafka and Other Backends

If Jaeger or Collectors use Kafka for buffering, control both the network path and Kafka ACLs:

- Producers may write only to required topics.
- Consumers may read only assigned topics and use designated consumer groups.
- Do not grant topic creation/deletion permissions if unnecessary at runtime.
- Use TLS listeners and SASL/mTLS/OAuth per cluster policy.
- Manage credentials via Secrets or workload identity if supported by brokers.
- Monitor authorization failures, authentication failures, and consumer lag.

For object storage, scope permissions by bucket/prefix and required operations such as `put`/`get`/`list` where truly needed. For databases, grant roles covering only the operations used by the storage adapter. Never assume all Jaeger storage backends share identical permission models.

## 12. TLS and Mutual Authentication

When Jaeger connects to backends over the network, TLS protects data from eavesdropping or tampering in transit and authenticates the server if the client verifies the certificate chain and hostname. mTLS adds client certificates so the server authenticates the calling workload.

Verify:

- The CA bundle Jaeger uses to trust the backend.
- Whether the SAN/hostname the client connects to matches the certificate.
- Certificates and private keys are mounted from securely managed sources.
- Certificate rotation mechanisms and reload timing.
- Whether the backend requires client certificates.
- TLS version/cipher policies matching platform standards.

Never disable certificate verification to work around hostname or CA errors. Fix the trust bundle, endpoint DNS, or certificate SAN properly. If using service mesh mTLS, clarify which hops the mesh encrypts and whether connections from sidecars to backends still require end-to-end TLS.

## 13. Role-Based Policy Model

When Jaeger is split into multiple workloads, policies can restrict each role to distinct destinations:

| Workload | Required Ingress | Required Egress |
|---|---|---|
| OTLP receiver/Collector | From applications or upstream Collectors | Kafka or storage exporter depending on pipeline |
| Query service | From UI, operators, or authorized clients | Trace storage and dependency queries |
| Storage writer | Receives data only from internal pipeline if separated | Trace backend |
| Kafka broker | From authorized producers/consumers | Replication/controller traffic per Kafka config |
| OpenSearch | From Jaeger writers/queries and necessary operators | Cluster communication, snapshot endpoints if used |

This table represents a logical authorization model. A single Jaeger v2 binary can run receiver, query, and exporter within one pod; in that case, a NetworkPolicy selecting that pod governs all its flows. If strict network separation is needed, separate the deployments/processes or use CNI policies with finer granularity where supported.

## 14. Testing Policies Before and After Enforcement

Before enabling default-deny, map out connections from configurations and runtime observation. Record:

- Namespace/pod labels of Jaeger and Collectors.
- Actual receiver ports and query ports.
- Storage endpoints, protocols, ports, and DNS names.
- Kafka brokers/topics if buffering is enabled.
- DNS pods/services and identity endpoints requiring access.
- Backend authentication modes and credential sources.
- Health check, metrics scrape, and service mesh flows if present.

After applying policies, verify each hop from the actual pod:

1. DNS resolves backend hostnames.
2. TCP connections to backend ports succeed.
3. TLS handshake and hostname verification succeed.
4. Authentication succeeds.
5. Backend authorization permits intended operations.
6. Jaeger writes traces and Query reads them back.
7. Disallowed flows are actually blocked.

A successful TCP check only proves network reachability, not backend authorization. Likewise, HTTP 403 from the backend proves DNS, routing, and TLS succeeded while authorization failed.

## 15. Diagnosing Backend Access Failures

| Symptom | Layer to Inspect | Common Cause |
|---|---|---|
| DNS lookup fails | Egress/DNS | Default-deny lacks DNS allow rule or wrong selector |
| Connection timeout | NetworkPolicy/CNI/routing | Missing egress allow, wrong port, or unreachable endpoint |
| Connection refused | Listener/backend | Service not listening on port or wrong `targetPort` |
| TLS handshake error | TLS/certificate | Wrong CA, SAN, expiry, or client certificate |
| HTTP 401 | Authentication | Missing, wrong, or expired credentials |
| HTTP 403 | Backend authorization | Authenticated identity lacks permissions |
| Kafka authorization failure | Kafka ACL | Missing topic or consumer group permissions |
| Jaeger accepts OTLP but storage lacks traces | Egress/storage exporter | Queue, retry, or backend write failure |
| Query reads fine while writer cannot write | Backend role separation | Query role has read but writer role lacks write/index permissions |
| Policy appears ineffective | CNI enforcement | CNI lacks support, wrong policy selector, or another allow policy overrides |
| Cloud identity token rejected | Federation | Mismatched subject, issuer, audience, or ServiceAccount mapping |

Investigating layer by layer prevents overly broad policy changes. For example, if the backend returns 403, opening NetworkPolicy rules will not fix it since traffic already reached the backend; check roles/ACLs instead. If DNS fails to resolve, changing credentials will not help.

## 16. Best Practices

- Use dedicated ServiceAccounts for Jaeger workloads and grant Kubernetes RBAC only when Kubernetes API calls are actually needed.
- Use workload identity/OIDC federation for managed backends when supported by the platform; avoid long-lived keys in images.
- Apply default-deny per workload after mapping all legitimate flows.
- Allow OTLP only from namespaces/pods authorized to send telemetry.
- Restrict egress to the exact storage, Kafka, DNS, and identity endpoints required.
- Verify policy selectors, CNI enforcement, and the additive effect of multiple NetworkPolicies.
- Separate network reachability from backend authentication and authorization.
- Grant least-privilege index/topic/bucket permissions split by writer and reader roles.
- Use TLS/mTLS, verify CA/hostnames, and establish certificate rotation plans.
- Manage passwords, tokens, and private keys via Secrets or a secret manager.
- Never use allow-all egress or administrative backend roles as quick fixes.
- Test both permitted flows and blocked flows; confirm via end-to-end trace write and read.
- Monitor NetworkPolicy drops, DNS failures, TLS errors, 401/403 responses, exporter retries, and backend health.

## 17. Summary

NetworkPolicies restrict which workloads can connect to Jaeger and backends by namespace, pod, protocol, and port. Kubernetes ServiceAccounts and workload identity define process identity; backend IAM, roles, or ACLs dictate what that identity can read or write. TLS/mTLS encrypts and authenticates connections. These layers must align without substituting for one another.

For Jaeger v2, map OTLP ingress and storage egress flows before enforcing default-deny. Allow DNS and required auxiliary endpoints, assign dedicated workload identities, grant minimal backend permissions, and confirm CNI NetworkPolicy enforcement. When troubleshooting, distinguish network timeouts, TLS errors, HTTP 401 authentication errors, and HTTP 403 authorization errors. A sound configuration permits exact required ingest/query/storage flows while blocking unjustified connections.
