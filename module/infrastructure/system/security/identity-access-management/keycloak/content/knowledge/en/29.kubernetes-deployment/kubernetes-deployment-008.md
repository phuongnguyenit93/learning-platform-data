# Network Policies for Admin, Cache, and Outbound Connections

## Objectives and Scope

A Keycloak Pod needs to receive traffic from proxies, communicate with cluster peers, reach its database, and potentially call external LDAP, SMTP, or IdPs. Allowing all directions to avoid errors gives a compromised neighboring workload broad access to the identity system. Blocking too aggressively can break clustering, probes, or federated logins.

This lesson in the **Kubernetes Deployment** chapter helps you:

- Build a source–destination–port matrix for Keycloak.
- Separate public, admin, management, and clustering networks within actual capabilities.
- Understand which layer standard NetworkPolicy restricts and how rules combine additively.
- Write sample policies for ingress, cluster traffic, DNS, and database access.
- Manage egress to external services, dynamic addresses, and Operator mechanisms.
- Test both permitted paths and paths that must be blocked.

Examples use namespace `identity-prod` and logical deployment `learning-sso`. Labels, namespaces, ports, and workload names in manifests are standardized illustrative assumptions rather than mandatory Operator defaults. Content focuses on general security infrastructure, independent of application language or framework.

## 1. NetworkPolicy Is a Connectivity Boundary, Not the Entire Permission Boundary

### 1.1. Network Layer Scope

Standard NetworkPolicies express connectivity by Pod/namespace/IP and port/protocol within supported CNI scope. They do not authenticate users, decrypt HTTPS, or distinguish `/admin` from OIDC endpoints sharing the same listener.

| Requirement | Appropriate Control Layer |
|---|---|
| Only proxies reach backend HTTPS port | NetworkPolicy and infrastructure networking |
| Only monitoring reaches metrics | NetworkPolicy, interface config, and auth if enabled |
| Only administrators use Admin API | Auth/MFA, roles, proxy/access policy, and admin network |
| Cache traffic stays within exact deployment | NetworkPolicy plus transport/peer protection |
| Call only approved IdP/database | Egress policy/gateway, endpoints, and TLS server verification |
| Block unauthorized cross-tenant access | Keycloak/app authorization, not network rules alone |

Do not treat a request from an allowed Pod as business-authorized. Do not treat opening port 443 to one IP as verifying the right IdP.

### 1.2. The CNI Must Enforce It

Creating a NetworkPolicy object does not guarantee traffic is blocked if the network plugin does not support or enforce that mechanism. Know your cluster's CNI capabilities, extensions, and host-networking/NAT behavior.

Standard semantics are documented in [Kubernetes: Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/). CNI-specific FQDN, HTTP path, or host firewall features must not be treated as portable standard fields across every cluster.

## 2. Build the Matrix Before Writing YAML

### 2.1. Typical Flows

| Source | Destination | Example Port | Purpose |
|---|---|---:|---|
| Managed public/private proxy | Keycloak server | TCP 8443 | OIDC/SAML, Account Console, and proxy-allowed paths |
| Managed admin gateway | Keycloak server | TCP 8443 | Admin Console/API per access policy |
| Monitoring | Management interface | TCP 9000 | Metrics/health per design |
| Keycloak in same deployment | Keycloak in same deployment | TCP 7800, 57800 | Clustering with illustrative stack |
| Keycloak | Database | TCP 5432 | PostgreSQL in example |
| Keycloak | DNS resolver | UDP/TCP 53 | Name resolution |
| Keycloak | External IdP | TCP 443 | HTTPS backchannel/metadata/tokens |
| Keycloak | LDAP | TCP 636 or configured STARTTLS port | Federation |
| Keycloak | SMTP | Agreed TLS/STARTTLS port | Sending emails |
| Secret provisioning component | External store / Kubernetes API | Per mechanism | Provisions credentials; not implicitly Keycloak Pod traffic |

Ports depend on actual configuration. If a Service uses 443 while the Pod listens on 8443, evaluate policy at the enforcement point and according to how the CNI handles Service/NAT.

### 2.2. Distinguish Keycloak Pods, Operator, and Other Controllers

The Operator may call the Kubernetes API and management endpoints for its role. Secret syncers may call external stores. Keycloak may only consume provisioned files/env vars without calling those APIs itself.

Do not grant every Pod egress to the API server or Internet simply because a controller in the same namespace needs it. Identify workload identities and true traffic origins.

### 2.3. Include Infrequent Flows

Account for new nodes, DB failovers, recovery emails, IdP callbacks/backchannels, cert/JWKS rotation, audit/tracing exporters, and import/update jobs if present. A policy can allow local logins to work while breaking low-frequency flows days later.

## 3. Understanding How Policies Combine

### 3.1. Ingress and Egress Are Independent Directions

A Pod not isolated in a direction is normally unrestricted in that direction by standard NetworkPolicy. When policies select a Pod and declare that direction, the union of allow rules across matching policies defines allowed traffic.

For Pod A → Pod B, if both sides are isolated, both A's egress and B's ingress must allow it. Return traffic for an allowed connection is handled by mechanism semantics without opening arbitrary ephemeral port ranges for responses.

### 3.2. Standard Policies Are Additive

Default-deny is not a high-priority rule that overrides allow-all. If another policy grants broad access for the same Pod/direction, that access still contributes to the allowed set.

Therefore, before adding policies, inventory policies created by the Operator, platform, or other apps. Never assess security from a single isolated YAML file.

### 3.3. AND vs. OR in Selectors

Inside a single peer entry:

```yaml
- namespaceSelector:
    matchLabels:
      kubernetes.io/metadata.name: edge
  podSelector:
    matchLabels:
      component: iam-proxy
```

This selects Pods matching the label **within the selected namespace**. Splitting `namespaceSelector` and `podSelector` into two separate list items creates an OR selection, potentially widening access beyond intent.

A standalone `podSelector` in a peer rule uses the policy's namespace per standard semantics. `namespaceSelector: {}` selects all namespaces, unlike specifying a single namespace. Review indentation and structure, not just label names.

## 4. Separating Admin Paths from Public Paths

### 4.1. Shared Ports Cannot Be Split by Path in Standard NetworkPolicy

Admin Console/API and protocol endpoints may share the same Keycloak listener. If the public proxy can reach 8443, NetworkPolicy cannot tell which requests target `/admin`.

A separate admin hostname alone also does not block Admin API over another path. Configure the proxy/gateway to filter routes/paths/hosts properly, restrict admin source networks, and enforce strong auth/authorization.

[Keycloak: Configuring a reverse proxy](https://www.keycloak.org/server/reverseproxy) distinguishes server and management ports and details limits of TLS termination vs. passthrough. With passthrough, the proxy does not decrypt HTTP, so path-filtering capabilities differ from a TLS-terminating proxy.

### 4.2. Block Backend Bypass Paths

Permit only managed proxies/gateways to reach the listener per design. Never leave extra NodePorts, LoadBalancers, or ungoverned direct routes open while assuming public ingress policies suffice.

Verify forwarded headers and real source addresses behind proxy/NAT. NetworkPolicies, trusted proxy settings, and header sanitization solve distinct problems and must work together.

### 4.3. Management Interface

Metrics and health usually have restricted consumers. Never put the management port on public ingress. Allow monitoring and management components genuinely required by design.

Probes may originate from the node/kubelet and follow platform-specific host-traffic rules/exceptions. Do not block and then blindly allow the whole node CIDR; test the exact probe path and check CNI/host policies.

## 5. Sample Policies for a Defined Pod Set

The following examples describe the **Keycloak side** when self-managing policies. Assume server Pods carry two labels:

```yaml
app.kubernetes.io/name: keycloak
app.kubernetes.io/instance: learning-sso
```

Replace with actual deployment labels. If using the Operator, read the dedicated section on auto-generated policies first; an existing broad allow rule can alter effective results.

### 5.1. Isolate Both Directions for the Target Pod Set

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: keycloak-default-deny
  namespace: identity-prod
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: keycloak
      app.kubernetes.io/instance: learning-sso
  policyTypes:
    - Ingress
    - Egress
  ingress: []
  egress: []
```

This is a starting baseline inside a complete policy set, not a change to apply alone to live production. Pair it with proper allow rules and a controlled rollout.

### 5.2. Allow Proxy and Admin Gateway to HTTPS

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: keycloak-https-from-gateways
  namespace: identity-prod
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: keycloak
      app.kubernetes.io/instance: learning-sso
  policyTypes: [Ingress]
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: edge
          podSelector:
            matchLabels:
              component: iam-proxy
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: operations
          podSelector:
            matchLabels:
              component: iam-admin-gateway
      ports:
        - protocol: TCP
          port: 8443
```

Both sources reach the server port in this policy. Ensuring the public gateway does not forward admin paths must be enforced at the upper proxy layer. Gateway egress, if isolated, must also permit connecting to Keycloak.

### 5.3. Allow Monitoring to Management

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: keycloak-management-from-monitoring
  namespace: identity-prod
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: keycloak
      app.kubernetes.io/instance: learning-sso
  policyTypes: [Ingress]
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: monitoring
          podSelector:
            matchLabels:
              component: prometheus
      ports:
        - protocol: TCP
          port: 9000
```

Apply ports/labels matching actual configuration. If another management client needs access, add a narrowly scoped peer for its purpose rather than opening all Pods across all namespaces.

## 6. Cache/Cluster Traffic Must Be Scoped to the Exact Deployment

### 6.1. Discovery Does Not Mean Transport Works

In the `jdbc-ping` stack described in current documentation, the database handles discovery while TCP between instances handles data replication and failure detection. Documented default ports are **7800** for data transport and **57800** for failure detection. See [Keycloak: Configuring distributed caches — Network Ports](https://www.keycloak.org/server/caching).

If ports/stacks were customized or a different topology is used, update the matrix accordingly. Do not open 7800 alone and assume all clustering functions work.

### 6.2. Sample Allow Rule Between Peers in the Same Set

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: keycloak-cluster-peers
  namespace: identity-prod
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: keycloak
      app.kubernetes.io/instance: learning-sso
  policyTypes: [Ingress, Egress]
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app.kubernetes.io/name: keycloak
              app.kubernetes.io/instance: learning-sso
      ports:
        - protocol: TCP
          port: 7800
        - protocol: TCP
          port: 57800
  egress:
    - to:
        - podSelector:
            matchLabels:
              app.kubernetes.io/name: keycloak
              app.kubernetes.io/instance: learning-sso
      ports:
        - protocol: TCP
          port: 7800
        - protocol: TCP
          port: 57800
```

Peers use only `podSelector` within the same namespace in this example, specifying both app name and instance labels to avoid matching another Keycloak deployment.

### 6.3. Policy Does Not Replace Encryption or Peer Authentication

Keep transport security per supported configuration. A Pod with matching labels could be created by anyone authorized to modify workloads/labels, so labels are not cryptographic identity.

If running a service mesh, review mTLS interactions and cluster traffic per Keycloak guidance. Never disable TLS or open an entire namespace to bypass an undiagnosed handshake error.

## 7. Minimal Egress: DNS and Database First

### 7.1. Example for In-Cluster DNS and DB

Assume DNS runs as `k8s-app: kube-dns` Pods in `kube-system`, and the DB is managed Pods in namespace `data`. Verify these assumptions; NodeLocal DNS or host-networking setups may use different paths.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: keycloak-egress-dns-db
  namespace: identity-prod
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: keycloak
      app.kubernetes.io/instance: learning-sso
  policyTypes: [Egress]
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
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: data
          podSelector:
            matchLabels:
              component: postgres
              database-cluster: identity-prod
      ports:
        - protocol: TCP
          port: 5432
```

Evaluate both UDP and TCP DNS per actual resolver behavior; do not test one short query and omit TCP. The DB side also needs an ingress policy allowing legitimate sources if isolated.

### 7.2. External Databases

For external DBs, use managed IP/CIDR blocks or platform-appropriate egress mechanisms. Account for writer endpoints, failovers, IPv4/IPv6, and changing addresses.

Do not take a single currently resolved IP and hardcode it permanently without an update workflow. Nor use `0.0.0.0/0` to the DB port as a substitute for inventorying endpoints.

`ipBlock` and Service/NAT may be evaluated at different points depending on CNI/infrastructure. Use flow evidence to verify actual addresses at the policy enforcement point rather than inferring from one side's IP view.

## 8. Egress to IdP, LDAP, SMTP, and Supporting Systems

### 8.1. Opening 443 Alone Is Not Enough

External IdPs may use discovery, JWKS, token/userinfo, and other endpoints. Token-based SMTP auth may require additional HTTPS calls to a token provider. LDAP failover may span multiple servers.

Inventory targets by enabled features, exact hosts/ports, and endpoint lifecycles. If tracing, event listeners, or external secret APIs exist, identify which exact workload initiates connections.

### 8.2. Standard NetworkPolicy Has No FQDN Selector

Do not invent fields like `toHostnames` in standard policies. If the CNI supports FQDNs or an egress gateway is used, those are solution-specific capabilities that must be installed, configured, and tested per vendor docs.

For services behind dynamic IPs or CDNs, establish an owned mechanism to keep policies synchronized. One IP can host many hostnames; allowing IP/443 does not replace TLS hostname verification or restricting which URLs Keycloak is permitted to call.

### 8.3. DNS Allow Does Not Restrict All Destinations

Allowing a Pod to query DNS lets it resolve names, but does not ensure egress only goes to intended names. Destination policies still require separate restrictions.

If a compromised workload can alter endpoint configs or send data to another host on an allowed range, DNS controls alone will not stop it. Restrict config privileges, verify TLS, and layer egress controls.

### 8.4. Kubernetes API and Metadata Endpoints

Permit Keycloak Pods to call the Kubernetes API or cloud identity/metadata services only when required and supported. Operator/controller needs are no reason to grant the same path to every Pod.

Standard network policies have platform-specific limits around host/node traffic. If blocking metadata endpoints or protecting nodes is required, identify appropriate CNI, host firewall, or cloud policies instead of assuming one Pod rule covers all cases.

## 9. When the Operator Generates NetworkPolicies

### 9.1. Inspect Effective Policies, Not Only the Source CR

Current Keycloak Operator releases can generate policies and configure endpoint sources via `spec.networkPolicy`. Docs note that by default some HTTP(S)/management endpoints may allow traffic from all sources. See [Keycloak Operator: Advanced configuration — Network Policies](https://www.keycloak.org/operator/advanced-configuration).

Because standard policies are additive, manually adding a default-deny will not narrow an existing allow-all selecting the same Pods. Change broad policies at the owning controller rather than piling on extra YAML.

### 9.2. Choose One Clear Ownership Model

You can use Operator capabilities to manage ingress policies via supported fields and add complementary rules per architecture, or self-manage the full policy set where tooling/versions allow by handling Operator-generated policies through supported settings.

Never manually delete objects only for the Operator to recreate them. Never edit generated resources expecting changes to remain versioned. Document who owns each policy and inspect combined allow rules after reconciliation.

Egress usually requires separate analysis; do not infer from the Operator's NetworkPolicy feature name that all outbound dependencies are tightly restricted.

## 10. Pre- and Post-Deployment Verification

### 10.1. Checking Selectors and Source Paths

Useful read-only commands:

```bash
kubectl -n identity-prod get pods -o wide --show-labels
kubectl -n identity-prod get networkpolicy
kubectl -n identity-prod describe networkpolicy
```

These show declared objects/intent, not proof that the CNI blocks traffic accurately. Check namespace labels, source Pods, Service `targetPort`, proxy/NAT behavior, and infrastructure flow logs where available.

Do not use a debug Pod with unrelated labels to conclude Keycloak egress works. Test sources must match policy scope while never receiving unneeded production secrets.

### 10.2. Positive and Negative Matrix

| Source/Test Action | Expected Result |
|---|---|
| Legitimate public proxy → HTTPS | Connection and allowed flows succeed |
| Arbitrary Pod in another namespace → backend HTTPS | Blocked per design |
| Public access to admin paths | Blocked/restricted at proxy and auth layers, not just L4 policy |
| Legitimate admin gateway | Reaches backend and still enforces auth/authorization |
| Legitimate monitoring → management | Allowed |
| Non-monitoring Pod → management | Blocked per design |
| Peers in same deployment → cluster ports | Membership and state sync work |
| Peers in different deployment → cluster ports | Blocked |
| Keycloak → legitimate DNS/DB | Queries and new connections succeed with valid TLS |
| Keycloak → unlisted destination | Blocked |
| Legitimate IdP/LDAP/SMTP and failover | New flows succeed |
| Bypass attempts via Service/NodePort/Pod IP | Cannot cross designed boundaries |
| New Pods/reconcile/rollout | Policies select properly; not only old Pods work |

Measure both network-level blocks and TLS/auth rejections. HTTP 401 does not prove the network blocked it; a TCP timeout also does not prove a policy drop if DNS, routing, or listeners are misconfigured.

### 10.3. Test New Connections

Existing connections may behave differently when policies update depending on implementation. Open new connections and test newly created Pods to validate current boundaries.

For DB or HTTP pools, succeeding on an existing socket is not enough. For clustering, initial membership does not prove failure detection and rejoin still work after policy changes.

## 11. Release and Troubleshooting

### 11.1. Deploy with a Recovery Path

Prepare the allow matrix upfront, test in a representative environment, and confirm rollback via a working management channel. Never deploy default-deny alone and then open everything up when logins fail.

If tooling supports policy observability or shadow mode, use it to discover dependencies—understanding those are tool-specific extensions outside the standard API. Review observed flows carefully to avoid legitimizing abusive existing connections.

### 11.2. Failure Classification

| Symptom | Where to Check |
|---|---|
| Keycloak fails to start | DNS, DB egress/ingress, secret sources, and applied policies |
| Local login works, external IdP fails | Outbound HTTPS path, DNS, egress gateway, and TLS |
| Cluster sees only one node | DB discovery, data port, failure-detection port, labels, and advertised addresses |
| Metrics missing | Monitoring source, port/interface, TLS/mTLS, and bidirectional policy |
| Only new Pods fail | Labels, IP/zone/route, config/secrets, and new connections |
| Deny rule has no effect | CNI support, another allow policy, host traffic, or selector mismatch |
| Admin still reachable publicly | Missing HTTP path/host controls or backend bypass path |

Never fix network failures by disabling TLS verification, altering issuers, or stripping authentication. Never open the entire Internet and forget to tighten it. If emergency exceptions are needed, set explicit scope, owner, and expiration in change management.

## 12. Applied Exercise

A team adds a default-deny policy to Keycloak Pods yet observes other Pods still reaching HTTPS. They also see unstable clustering and failing recovery emails. Current setup:

- The Operator still generates a policy allowing HTTPS from all sources.
- Only cluster port 7800 is open, omitting the active stack's failure-detection port.
- DNS was tested using only one short UDP query.
- SMTP relies on an uninventoried HTTPS token endpoint.
- They assume a separate admin hostname blocks `/admin` through the public proxy.

**Task:** Explain the gaps and build a remediation plan.

**Analysis Outline:**

1. Policies are additive, so default-deny does not negate the Operator's broad allow rule. Fix the owning source and re-verify effective combined policies.
2. Check stack/release/actual ports; allow exact peers and all required ports rather than opening the entire namespace just to get clustering up.
3. Verify actual resolvers, TCP/UDP, and NodeLocal paths if present; successful DNS does not prove egress to target services.
4. Add the SMTP token endpoint dependency, restrict destination scope, and keep TLS verification intact.
5. Configure proxy/access policies for admin paths, block backend bypasses, and test from unauthorized sources. Standard NetworkPolicy does not filter `/admin` on 8443.
6. Test new connections, new Pods, cluster rejoin, and email recovery flows before closing the change.

Policy dossier template:

```text
Release, Operator/CNI, and topology:
Applicable Pod/namespace labels:
Source-destination-port-protocol-purpose matrix:
Controller-managed policies and effective combined allows:
Public/admin/management route controls:
Cluster/discovery/failure-detection paths:
DNS, DB, IdP, LDAP, SMTP, and auxiliary dependencies:
Dynamic addresses/FQDN/egress gateway and owner:
Positive/negative tests and CNI evidence:
Rollout/reconcile/failover/new Pods:
Exceptions, rollback, and review date:
```

Well-designed network policies establish verifiable connectivity boundaries while preserving paths for administration, clustering, and legitimate dependencies. They work effectively alongside TLS, trusted proxy sources, workload permissions, and protocol controls; an isolated deny manifest never replaces understanding the entire network path.