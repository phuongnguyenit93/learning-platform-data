# Identifying Network, Secret, and Access Control Boundaries to Hand Over

## Why Must Boundaries Be Defined Before Migrating an Application?

Moving an application to Kubernetes or another container platform is more than deploying an image to a new environment. The application still needs to communicate with users, internal services, databases, message brokers, authentication systems, storage repositories, and external APIs. It also needs identities to access those resources, along with secrets such as passwords, tokens, signing keys, and certificates.

In a legacy environment, permissions and network flows may have been granted by host IP, subnet, shared accounts, or firewall rules accumulated over many years. When workloads move to Pods or tasks with dynamic addresses, legacy assumptions may no longer hold. Simply copying firewall rules and credentials to the new environment might get the application running, but with overly broad access, weak traceability, or lingering dependencies on the old system.

Three handover boundaries must be clearly defined:

- **Network boundary:** which sources may connect to which destinations, over which protocols/ports, in which direction, and through which enforcement layers.
- **Secret boundary:** which credentials or keys the application requires, who owns them, the authoritative store, and how they are provisioned, rotated, and revoked.
- **Access control boundary:** what operators, pipelines, controllers, and workloads are permitted to do against the Kubernetes API, cloud APIs, and dependent systems.

These three boundaries are interconnected. A Pod may be allowed to reach a database at the NetworkPolicy layer yet still be rejected by the database due to a missing identity or credential. Conversely, a valid credential must not allow a workload to access a database if the network flow is outside the approved scope.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, learners need to map an application's network flows, secrets, and identities; design corresponding policies on the target platform; verify them before shifting traffic; and revoke legacy permissions and credentials once cutover stabilizes.

## Identifying the Scope and Owner of Each Connection

Before editing manifests or firewalls, build an inventory from the running application. Data sources can include deployment configs, connection logs, service registries, firewalls/security groups, DNS records, secret managers, IAM policies, and discussions with each dependency's owner.

Do not rely solely on port lists in outdated documentation. Some flows may be triggered dynamically, appear only during batch windows, or be called only during incidents. Cross-check configuration against telemetry and live testing.

A minimal inventory should answer:

- Which workload initiates the connection;
- Which service, database, API, or external endpoint is the destination;
- Connection direction and protocol/port;
- Relevant environment and namespace;
- Source IP or network identity seen by the destination;
- Authentication mechanism and credential type;
- Owners responsible for both source and destination;
- Criticality, connection lifetime, and availability requirements;
- What changes when the workload moves to the new platform.

Example flow table:

| Source | Destination | Direction/Protocol | Purpose | Identity/Authentication | Owner |
| --- | --- | --- | --- | --- | --- |
| order-api in commerce-prod | postgres.data.svc | TCP 5432 | Read/write orders | Dedicated DB role, TLS | Commerce + Data |
| order-api | identity.internal.example | HTTPS 443 | Verify tokens | OAuth client/mTLS | Identity |
| order-worker | broker.internal.example | TLS 5671 | Consume and ack messages | Workload identity or client certificate | Commerce + Messaging |
| ingress gateway | order-api Service | HTTP 8080 in cluster | Forward internal requests | mTLS or defined trust boundary | Platform |
| log agent | telemetry backend | OTLP/gRPC 4317 | Send telemetry | Agent credential and TLS | Platform |
| CI/CD runner | Kubernetes API | HTTPS 443 | Deploy workloads | OIDC identity and RBAC | Platform + Delivery |

Domains and workloads in the table are illustrative examples. Replace them with your organization's actual endpoints, owners, and authentication mechanisms.

### Distinguishing Ingress, Egress, and East-West Traffic

- **Ingress:** traffic entering the application from users, load balancers, gateways, or external systems.
- **Egress:** outbound traffic initiated by the application to databases, APIs, object storage, message brokers, or the internet.
- **East-west:** traffic between services inside the cluster or across internal networks.

Every flow must be defined on both sides. An ingress rule allowing a database to accept connections is insufficient if the source Pod is blocked by an egress policy. Likewise, opening egress from an application namespace does not mean the destination firewall, security group, or database ACL allows the connection.

Examine the full path through load balancers, ingress controllers, service meshes, NAT gateways, firewalls, private endpoints, and DNS. An application may call the same hostname before and after migration while its source IP, route, or TLS identity has changed.

### Separating Network Addresses from Application Identity

Pod IPs frequently change when Pods are recreated or rescheduled across nodes. Do not grant long-lived permissions to individual Pod IPs. Prefer stable identities tied to workload, namespace, service account, certificates, or an identity provider.

Some destination systems only support IP allowlisting. In those cases, establish stable egress source IPs such as a NAT gateway or egress gateway, and restrict outbound scope. Do not open the entire cluster IP range merely because Pod IPs are dynamic.

When calling services inside the cluster, use stable Service DNS instead of Pod IPs. When calling systems outside the cluster, identify the DNS, private connectivity, source NAT, and certificate trust required in the target environment.

## Designing Network Flows on the Target Platform

### DNS and Service Discovery

List all hostnames the application must resolve, including:
- Internal Kubernetes Service DNS;
- Database endpoints;
- Internal APIs;
- Message brokers;
- Object storage;
- Identity providers;
- Telemetry backends;
- Registries and endpoints used for image pulls.

Verify search domains, cluster DNS, private DNS zones, split-horizon DNS, and TTLs. If the same hostname must point to different endpoints per environment, verify that resolvers and DNS zones are configured correctly.

Do not treat successful DNS resolution as proof that a service is ready. DNS only confirms name mapping; TCP connectivity, TLS, authentication, and business queries still require separate verification.

### Ingress and Egress

On the ingress side, determine:
- Whether the load balancer is public or private;
- Hostnames, certificates, and where TLS termination occurs;
- Which gateways are allowed to call the Service;
- Whether load balancer health checks match application readiness;
- Request size limits, timeouts, and connection draining;
- What source IP the application actually sees behind proxies.

On the egress side, determine:
- Destination hostnames/IPs and ports;
- NAT gateways or egress gateways;
- Private endpoints or VPN/direct connect links;
- Mandatory proxies, if any;
- Firewall and security group rules;
- DNS and TLS trust;
- Rate limits and connection limits of dependencies.

If a destination relies on IP allowlisting, verify the actual egress IP from the target platform. Do not infer that IP from node or Pod addresses because NAT and routing can alter the source address.

### NetworkPolicy in Kubernetes

NetworkPolicy controls ingress and egress at the Pod level using selectors and rules. Actual enforcement depends on whether the CNI supports NetworkPolicy enforcement. The API server accepting a manifest does not prove traffic is blocked.

Example default-deny policy for both ingress and egress on Pods in the application namespace:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny
  namespace: commerce-prod
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
~~~

Then allow only DNS and required dependencies. Example allowing the API to reach PostgreSQL in the `data` namespace:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-order-api-to-postgres
  namespace: commerce-prod
spec:
  podSelector:
    matchLabels:
      app: order-api
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: data
          podSelector:
            matchLabels:
              app: postgres
      ports:
        - protocol: TCP
          port: 5432
~~~

In the `data` namespace, a matching ingress rule is needed to allow the exact source. If the goal is to permit only listed sources, the `data` namespace also needs a default-deny ingress policy applied to database Pods:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-ingress
  namespace: data
spec:
  podSelector: {}
  policyTypes:
    - Ingress
~~~

Then add the specific allow rule:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-commerce-order-api
  namespace: data
spec:
  podSelector:
    matchLabels:
      app: postgres
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: commerce-prod
          podSelector:
            matchLabels:
              app: order-api
      ports:
        - protocol: TCP
          port: 5432
~~~

Within a single peer entry, `namespaceSelector` and `podSelector` appearing together are combined with AND. The source Pod must be in namespace `commerce-prod` and carry label `app=order-api`. If the two selectors are placed as separate list elements, the meaning becomes OR; inspect YAML structure carefully.

If the `commerce-prod` namespace enables default-deny egress, you also need an egress rule for DNS pointing to the cluster's DNS service or NodeLocal DNSCache. DNS Pod labels vary by distribution; verify actual labels before using selectors. NetworkPolicies are additive, so evaluate all policies selecting a Pod rather than inspecting just one file.

### Avoiding CIDR Overlaps During Network Transition

If source and target networks use overlapping IP ranges, connectivity between environments may misroute or fail to establish. This often occurs when migrating from a data center to a VPC/VNet, connecting two clusters, or running a parallel phase.

Before cutover, check:
- Cluster Pod CIDR and Service CIDR;
- VPC/VNet CIDRs and subnets;
- Data center IP ranges;
- VPN, peering, and private endpoint ranges;
- Route tables, NAT, and firewalls;
- Prefixes advertised via BGP, if applicable.

Do not work around overlaps by adding ad-hoc routes without verifying forward and return paths. If CIDRs cannot be changed, design NAT or proxies at the network boundary and verify return-path routing.

## Inventorying and Handing Over Secrets

### Building a Secret Inventory Before Migration

Secrets are not just passwords. The inventory should cover:

| Secret Type | Examples | Consumers | Verification Needed on Migration |
| --- | --- | --- | --- |
| Database credential | Username/password, client certificate | API, worker, migration Job | DB role, scope, TLS, rotation |
| API token | Token for payment or identity provider | Backend service | Audience, scope, expiry, source allowlist |
| TLS certificate/key | Ingress, mTLS, client certificate | Gateway, service, dependency | SAN, CA chain, expiry, private key handling |
| Cloud credential | Access key, service principal | Workload accessing object storage | Replace with workload identity if supported |
| Registry credential | Image pull secret | Kubelet/container runtime | Pull permission on exact repo, rotation |
| Signing/encryption key | JWT signing, data encryption | Auth service, application | Key version, rotation, backward compatibility |
| Webhook secret | Callback signature | API endpoint | Secret rotation and overlap acceptance window |

For each secret, document owner, authoritative source system, consumers, namespace, expiration, permissions, rotation mechanism, sensitivity level, and revocation plan. Do not put secret values into the inventory; store only reference identifiers or safe metadata.

### Do Not Copy Legacy Credentials Blindly

Moving workloads to a new platform is a good opportunity to issue dedicated identities and credentials. If multiple applications share one database password or cloud access key, split them by workload and restrict privileges.

Prefer:
- Workload identity/OIDC or short-lived identity mechanisms instead of long-lived access keys;
- Dedicated database roles per service;
- Tokens with minimal audience and scope;
- Individual client certificates for workloads requiring mTLS;
- A secret manager as the authoritative source;
- Scheduled rotation and clean revocation capability.

If legacy credentials must remain during migration, set an explicit expiration date and post-cutover rotation procedure. Do not leave old secrets active indefinitely after rollback windows close while old privileges still exist.

### Kubernetes Secrets Do Not Encrypt Content via Base64

Kubernetes Secrets are represented in the API as base64 strings under the `data` field; base64 is an encoding format, not security encryption. Configure encryption at rest for Secret data in the cluster datastore and restrict RBAC read access to Secrets. Anyone permitted to create Pods in a namespace may also indirectly access Secrets that Pods can mount, so workload creation permissions must be reviewed alongside Secret read permissions.

Never place secrets in:
- ConfigMaps;
- `values.yaml` or production values in Git;
- Chart packages;
- Image layers or Dockerfiles;
- Command-line arguments exposed via process lists;
- Logs, events, or pipeline outputs;
- Annotations or labels.

Use an organization-approved secret manager or secret injection mechanism. Options include External Secrets Operator, Secrets Store CSI Driver, or platform workload identity integration. These tools differ in sync, caching, refresh, and mount semantics; test how the application picks up new secret versions.

### Choosing How to Inject Secrets into Containers

Two common methods are environment variables and mounted files.

| Delivery Method | Advantages | Considerations |
| --- | --- | --- |
| Environment variable | Easy to integrate with existing apps and libraries | Values may leak via environment dumps, crash reports, or diagnostics; changes usually require container restart to reload |
| Mounted file | Reduces exposure via environment; supports certificate/key files | App must read files and handle updates; requires managing file permissions and symlink/rotation semantics |
| Workload identity | Avoids storing long-lived credentials in Pods | Requires trust configuration between cluster and cloud/identity provider, audience, and IAM policies |

When mounting a Kubernetes Secret as a volume, kubelet updates volume contents with eventual consistency. The application must re-read files or reload safely; mounts using `subPath` do not receive automatic updates like normal volume mounts. With environment variables, Pods must be recreated to receive new values. Rotation designs must account for this behavior.

## Handing Over Access Control and Identities

### Separating Human, Pipeline, and Workload Identities

Do not use a single shared account for all activities. Separate at least three identity groups:

1. **Humans:** developers, operators, security reviewers, and incident responders. Authenticate via an identity provider and map groups to Kubernetes RBAC and cloud IAM.
2. **Pipelines/automation:** CI/CD runners or GitOps controllers. Use dedicated identities restricted to deploying only into required namespaces and resources.
3. **Workloads:** applications, Jobs, operators, or agents. Each workload uses its own ServiceAccount or workload identity when accessing Kubernetes or cloud APIs.

Workload identities must never inherit deployer permissions. A pipeline having permission to update a Deployment does not mean the application container needs permission to update Deployments.

### Human Permissions with RBAC

A `Role` scopes permissions to a namespace; a `RoleBinding` binds those permissions to users, groups, or ServiceAccounts in that namespace. `ClusterRole` and `ClusterRoleBinding` have broader scope and should be used only with clear justification.

Example `Role` for a release team in namespace `commerce-prod`:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: commerce-release-operator
  namespace: commerce-prod
rules:
  - apiGroups: ["apps"]
    resources: ["deployments", "replicasets"]
    verbs: ["get", "list", "watch", "create", "update", "patch"]
  - apiGroups: [""]
    resources: ["services", "configmaps", "pods", "events"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: commerce-release-team
  namespace: commerce-prod
subjects:
  - kind: Group
    name: team-commerce-release
    apiGroup: rbac.authorization.k8s.io
roleRef:
  kind: Role
  name: commerce-release-operator
  apiGroup: rbac.authorization.k8s.io
~~~

This is an illustrative example. If a pipeline needs to create Jobs, update HPAs, or manage Ingresses, grant the exact corresponding resources and verbs. Do not grant permission to read Secrets or edit RoleBindings unless the task requires it.

Effective permissions are the union of permissions granted across all bindings. A narrow `RoleBinding` cannot revoke broad permissions granted by another `ClusterRoleBinding`. Audit group memberships, `RoleBindings`, and `ClusterRoleBindings` before handover.

### Dedicated ServiceAccounts for Workloads

Example `ServiceAccount` for `order-api`:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: order-api
  namespace: commerce-prod
automountServiceAccountToken: false
~~~

If the application does not call the Kubernetes API, disabling automatic token mounting reduces unnecessary credentials inside the Pod. If the application needs API access or uses projected-token workload identity, enable and configure tokens with the appropriate audience, lifetime, and permissions per platform guidance.

When using cloud workload identity, map the `ServiceAccount` to a cloud identity using the provider's mechanism. Do not bind one broad cloud role to all Pods in a namespace. Each service should have resource-specific access—for instance, reading only one bucket or publishing to one specific queue.

### Pipeline and GitOps Identities

Deployment pipelines should:
- Authenticate via OIDC or short-lived tokens whenever possible;
- Access only assigned clusters/environments;
- Update only required resources;
- Avoid reading all Secrets in a namespace unless necessary;
- Never use `cluster-admin` as a default credential;
- Maintain audit trails and revocation procedures if a runner or repository is compromised.

With GitOps, controllers typically need permission to reconcile declared resources. Separate projects/repositories and namespace scopes, control who can edit the source of truth, and avoid granting application teams permission to create `ClusterRoleBindings` or `Namespaces`.

### Break-Glass Permissions

Some incidents require higher privileges than routine operations. Break-glass access must have:
- Individual identities, never shared accounts;
- MFA or strong authentication steps;
- Short grant durations;
- Justification and ticket/incident reference;
- Complete audit logging;
- Post-incident revocation and review procedures.

Do not let emergency privileges become a routine deployment path. Test activation procedures ahead of time and verify on-call responders can gain access if the primary identity system fails.

## Boundary Handover Matrix

The table below can be used during migration reviews. Each row requires a source owner, target owner, and test evidence.

| Item | Current Source | New Target | Owners to Confirm | Evidence |
| --- | --- | --- | --- | --- |
| Ingress hostname/certificate | DNS, load balancer, TLS termination | New Ingress/Gateway | Network + Platform | TLS handshake and health check |
| Egress to database | Firewall source IP, DB ACL | Egress/NAT, NetworkPolicy, DB ACL | Network + Data | Connectivity and test query |
| East-west service calls | IP/subnet or service registry | Kubernetes Service/DNS, NetworkPolicy | App teams + Platform | Test from source Pod |
| Private API access | VPN/peering/private route | New route, endpoint, DNS, and firewall | Network + API owner | TLS/authenticated request |
| Database secret | Legacy vault/secret store | New secret manager/identity | Data + Security | Authentication and rotation test |
| TLS/mTLS key | Legacy PKI/certificate store | New PKI/cert manager | Security + Platform | Chain, SAN, expiry, mutual auth |
| Cloud permissions | VM role/service principal | Workload identity/ServiceAccount mapping | Cloud IAM + App owner | Policy simulation and API call |
| CI/CD access | Legacy runner credential | New OIDC identity and RBAC | Delivery + Platform | Deploy to target namespace |
| Registry access | Legacy node credential | New image pull identity/secret | Platform + Registry owner | Image pull on target node |
| Observability access | Legacy agent/backend credential | New agent identity and backend policy | Observability + Security | Logs/metrics/traces ingested with proper authz |

The matrix must include both the owner implementing the change and the owner verifying it. Do not mark a flow complete simply because a firewall rule was created; test from the real workload using its real identity and credentials in the target environment.

## Phased Handover Process

### Phase 1: Discovery and Classification

1. List workloads, namespaces, service accounts, and dependencies.
2. Gather network flows from configs, firewalls, DNS, telemetry, and logs.
3. Build a secret inventory containing metadata only—never copy secret values into docs.
4. Build an access matrix for humans, pipelines, controllers, and workloads.
5. Assign owners, criticality, environment, and expiration to each flow, permission, and secret.
6. Classify flows as mandatory, optional, administrative, or observability.

### Phase 2: Preparing the Target Platform

1. Create namespaces, RBAC, ServiceAccounts, and workload identities.
2. Configure NetworkPolicies, firewalls, routes, DNS, and private endpoints.
3. Configure secret managers, encryption at rest, and credential-issuance mechanisms.
4. Issue new certificates or appropriate trust chains.
5. Configure image registry access and pipeline identities.
6. Set up logging, metrics, tracing, and auditing before onboarding workloads.

Create deny-by-default policies where architecture permits, then open only approved flows. Validate policies in staging with test workloads before broad rollout.

### Phase 3: Trial Deployment and Connectivity Testing

1. Deploy a single replica or canary workload on the target platform.
2. Verify DNS, routing, TCP, TLS, and authentication for each dependency.
3. Test data reads/writes under granted least-privilege permissions.
4. Verify secret mounting/refresh and certificate rotation.
5. Confirm pipelines can deploy only within their permitted scope.
6. Confirm workloads cannot reach dependencies outside the allowlist.
7. Verify logs, events, and audit trails contain enough metadata for investigation.

Testing negative paths is just as important as positive paths. For example, `order-api` must reach the right PostgreSQL instance, yet must fail to reach another team's database or unrelated administrative endpoints.

### Phase 4: Controlled Cutover

Before cutover:
- Confirm DNS TTLs and record-change plans;
- Confirm load balancers, ingress, and certificates;
- Confirm new credentials work;
- Confirm DB schema and data are synchronized;
- Confirm target network flows and access permissions;
- Define rollback windows and decision makers.

You can shift a portion of traffic via canary or weighted routing. Monitor error rate, latency, authentication failures, connection counts, queue backlogs, and business success rates. Do not shift full traffic solely because Pods report Ready.

If the application must connect to the same database from both source and target during transition, clearly define write ownership. Avoid letting both environments write the same data without proper consistency and fencing mechanisms.

### Phase 5: Revoking Legacy Access

After cutover stabilizes and the rollback window closes:
1. Revoke unused credentials in the source environment.
2. Rotate passwords, tokens, certificates, or signing keys that may have been copied.
3. Remove obsolete firewall rules, IP allowlists, and routes.
4. Revoke old IAM roles, service principals, runner credentials, and user access.
5. Delete old secrets per retention and audit procedures.
6. Inspect access logs to detect workloads still calling legacy endpoints.
7. Update inventories, owners, runbooks, and network diagrams.

Do not revoke old credentials before confirming the target application works and rollback no longer depends on them. Conversely, do not leave old privileges around post-migration simply because nobody owns cleanup.

## Testing and Acceptance Criteria

A migration boundary is accepted only when both allowed paths and denied paths have been tested.

| Category | Allow Test | Deny Test | Pass Condition |
| --- | --- | --- | --- |
| DNS/network | Workload calls valid Service and dependencies | Workload calls non-allowlisted endpoint | Valid connections succeed; unauthorized ones are blocked |
| TLS | Valid certificate, matching hostname/SAN | Expired cert or untrusted CA | Handshake and identity verification behave properly |
| Database | New credential queries target schema | Wrong role or other DB | Least privilege satisfies functionality |
| Secret | Workload reads required secret | Other workload cannot read secret | No values leaked via logs, env dumps, or manifests |
| Kubernetes RBAC | Pipeline deploys to assigned namespace | Pipeline cannot edit other namespaces or resources | `auth can-i` and live operations match policy |
| Cloud IAM | Workload accesses target bucket/queue | Workload accesses out-of-scope resource | Policy restricts exact principal and resource |
| Rotation | Application picks up new credential/cert | Old credential rejected after revocation | No disruption beyond acceptable threshold |
| Audit | Changes and accesses are logged | No anonymous/unattributed access | Actor, timestamp, and resource are traceable |

Commands to verify Kubernetes permissions:

~~~bash
kubectl auth can-i create deployments -n commerce-prod
kubectl auth can-i get secrets -n commerce-prod
kubectl auth can-i create namespaces
kubectl get rolebindings -n commerce-prod
kubectl get clusterrolebindings
~~~

`auth can-i` checks the current identity. When verifying pipelines or other groups, use authorized context/impersonation and verify effective permissions across all relevant RoleBindings and ClusterRoleBindings.

Commands to test connectivity from a Pod:

~~~bash
kubectl exec -n commerce-prod <pod-name> -- nslookup postgres.data.svc.cluster.local
kubectl exec -n commerce-prod <pod-name> -- nc -vz postgres.data.svc.cluster.local 5432
~~~

Production images may lack `nslookup` or `nc`. You can use an approved debug Pod within the exact same network policy scope; test results are valid only when run from the real workload's namespace, labels, service account, and egress path.

## Diagnosing Post-Handover Failures

| Symptom | Possible Cause | How to Investigate |
| --- | --- | --- |
| DNS resolution fails | Cluster DNS, private zone, search domain, or DNS egress | Check resolver from Pod, CoreDNS, and NetworkPolicies |
| Connection timeout | Route, firewall, NetworkPolicy, NAT, or return path | Trace bidirectional network path and inspect flow logs |
| Connection refused | Service has no endpoints, wrong port, or process not listening | Check Service, EndpointSlice, targetPort, and container port |
| TLS handshake failure | CA, SAN, hostname, expiry, or mTLS identity | Check certificate chain, trust bundle, and system clock |
| 401/403 from dependency | Expired token, wrong audience/scope, or missing IAM mapping | Check principal, token claims, and policy |
| Database login failed | Wrong secret, missing role, or out-of-sync rotation | Check secret version, DB role, and rotation timing |
| ImagePullBackOff | Wrong registry credential or network path to registry | Check imagePullSecret, workload identity, and node egress |
| Pipeline Forbidden | Missing OIDC mapping, Group, or RBAC | Check subject claims, RoleBindings, and ClusterRoleBindings |
| Pod reaches unexpected service | CNI not enforcing NetworkPolicy or wrong policy selector | Check CNI, policy selectors, and flow logs |
| Requests still hit legacy endpoint post-cutover | DNS cache, stale config, or incomplete workload rollout | Check TTL, process config, Pod version, and egress logs |

During investigation, align timestamps and service/version/Pod identifiers across application logs, Kubernetes Events, network flow logs, identity audits, and backend dependency logs. Avoid changing DNS, firewalls, credentials, and RBAC simultaneously, as that makes it hard to tell which change actually fixed the issue.

## Practice: Moving an API and Worker to a New Namespace

Suppose `order-api` and `order-worker` currently run on a legacy platform. Both depend on PostgreSQL, a message broker, an identity provider, and a telemetry backend. The goal is to deploy them on Kubernetes in namespace `commerce-prod`.

Proceed in sequence:

1. Create a network flow matrix for ingress, egress, and east-west traffic of both workloads.
2. Identify DNS, source IP, NAT, firewalls, private routes, and certificates required by each dependency.
3. Build a secret inventory for DB credentials, broker credentials, OAuth clients, TLS certificates, and telemetry tokens.
4. Build an access matrix for developers, pipelines, ServiceAccounts, and workload identities.
5. Create dedicated namespace, labels, RoleBindings, and ServiceAccounts.
6. Apply default-deny NetworkPolicies, then add rules for DNS, ingress gateway, PostgreSQL, broker, and telemetry backend.
7. Provision new secrets via a secret manager or approved mechanism; never commit values to Git.
8. Deploy canary and test DNS, TCP, TLS, authentication, authorization, and business queries.
9. Test negative paths: connecting to out-of-scope databases and reading unauthorized Secrets must fail.
10. Shift partial traffic and monitor errors, latency, queues, and audit logs.
11. Once stable, shift full traffic and verify no legitimate requests still hit legacy endpoints.
12. Rotate or revoke legacy credentials, firewall rules, and IAM access after the rollback window closes.

Completion criteria:

- Every required network flow has a source, destination, protocol, port, and owner.
- Traffic outside the allowlist is blocked at the appropriate enforcement layer.
- DNS, TLS, and service discovery function on the target platform.
- Each workload has its own least-privilege identity and credentials.
- Secrets are issued from an authoritative source, support rotation, and never appear in Git/logs.
- Pipelines and humans hold permissions strictly within their assigned scope.
- Accesses and changes are traceable through audit logs.
- Cutover and rollback have clear conditions.
- Legacy credentials, routes, and policies are revoked upon completion.

## Operational Principles

- Inventory network flows, secrets, and access rights before changing platforms.
- Identify owners for sources, destinations, and every dependency.
- Distinguish ingress, egress, and east-west; verify both forward and return paths.
- Use DNS/service identities instead of relying on dynamic Pod IPs.
- Verify CIDRs, routes, NAT, firewalls, CNI, and NetworkPolicies in the target environment.
- Do not treat base64 as encryption; enable encryption at rest and restrict Secret reads.
- Use secret managers, workload identity, and short-lived credentials wherever possible.
- Separate human, pipeline, controller, and workload identities.
- Grant RBAC/IAM following least privilege; avoid shared `cluster-admin`.
- Test both permitted flows and flows that must be denied.
- Cut over incrementally, maintain a rollback plan, and prevent uncontrolled dual writes across environments.
- Revoke legacy credentials, firewall rules, routes, and permissions after the rollback window ends.
- Update inventories, runbooks, and audit evidence after handover.

Migrating an application safely requires designing target network, secret, and access boundaries around real identities and dependencies. Network policies define communication paths; secret management issues credentials with proper lifecycles; RBAC and workload identity bound human and process actions. When inventories have owners, both allow and deny paths are tested, cutover is observed, and legacy privileges are revoked on schedule, applications can transition platforms without carrying over overly broad permissions and obsolete dependencies.
