# Cluster-Internal Database Connectivity

Keycloak requires a stable, authenticated, and access-restricted database connection path. In Kubernetes, that path traverses DNS, a Service or external endpoint, CNI, NetworkPolicies, TLS, and database authentication. A fault at any layer can surface as Keycloak failing to start or unable to issue tokens.

An internal network is not automatically a trusted network. A `ClusterIP` Service does not replace firewalls, TLS, or database privileges. At the same time, an overly narrow policy can block DNS, cluster transport, or legitimate operational tasks and break the system in subtle ways.

This lesson in the **Kubernetes Deployment** chapter focuses on configuring and verifying database connectivity, inter-member Keycloak networking, and required dependencies. Content applies to a general identity platform, independent of integrated application language or framework.

## 1. Mapping the Connection Path Correctly

Two common topologies:

```mermaid
flowchart TB
    KC[Keycloak pod] --> DNS[Workload DNS]
    DNS --> INTERNAL[Internal database Service]
    INTERNAL --> DBIN[(In-cluster database)]
    DNS --> PRIVATE[External cluster DB endpoint]
    PRIVATE --> DBOUT[(Managed / dedicated infrastructure DB)]
    KC <--> PEER[Keycloak peer over dedicated cluster network]
```

Each topology must answer:

- Which DNS name serves as the stable endpoint?
- What selects the valid database primary during failover?
- Which addresses and ports may the Pod reach?
- How does the database authenticate the server and client?
- How are credentials provisioned and rotated?
- How does the pool handle dead connections and address changes?

Never hardcode a database Pod IP as a fixed endpoint in application configuration. Pods get replaced and old IPs cease belonging to the target.

## 2. A Service Does Not Provide Database HA by Itself

A Service provides a stable name/address and forwards to selected endpoints. It does not elect a primary, replicate data, or guarantee every selected database Pod accepts writes.

If a Service selects both primary and read replicas outside a supported topology, requests may hit a target that rejects writes or serves stale data. A database engine/operator/failover mechanism must select the proper serving endpoint.

Similarly, a database StatefulSet does not automatically provide backups, replication, and recovery simply because Pods have stable names.

For Keycloak, use a database topology supported by your Keycloak version and database engine. Never arbitrarily split requests across replicas or independent databases.

### External Databases

A managed database endpoint may be reached over private networking, peering, private endpoints, or an organization-selected route. Verify routes, firewalls/security groups, DNS, and source policies outside in-cluster NetworkPolicies.

Reachability from a node does not prove a Pod can reach it. Pods may use different source IPs or pass through distinct policies/NAT.

## 3. DNS and Namespaces

Example FQDN for a typical cluster domain:

```text
postgres.database.svc.cluster.local
```

Here `database` is the namespace. Actual cluster domains can differ; use your environment's exact setting.

A short name like `postgres` resolves relative to the Pod's namespace and search domains. It may resolve to the wrong target or fail if the workload moves namespaces.

Check:

- Which resolver the Pod actually uses in runtime config.
- Whether Service and namespace match.
- Whether the Service has valid EndpointSlices/backends.
- Whether DNS is permitted by NetworkPolicy.
- How NodeLocal DNS, if present, differs from Service-based DNS paths.
- Whether returned IPv4/IPv6 addresses have matching routes and policies.

### `ExternalName` Is Not a Database Proxy

An `ExternalName` Service primarily provides a DNS CNAME mapping. It does not create a proxy path, open firewalls, or fix TLS certificates on external endpoints.

If the app connects using an internal alias while the certificate covers only the managed database hostname, TLS verification can fail. Align connection names and certificates/trust rather than disabling hostname verification to mask mismatches.

## 4. Runtime Configuration Example with PostgreSQL

Assume the environment has a valid writer endpoint at `postgres.database.svc.cluster.local`, database `keycloak`, and a certificate covering the target name. Illustrative driver URL:

```text
jdbc:postgresql://postgres.database.svc.cluster.local:5432/keycloak?sslmode=verify-full&sslrootcert=/etc/db-tls/ca.crt
```

Verify this example against your deployment's driver and database versions. It expresses full encryption and server identity verification, not a verbatim template for every database engine.

Illustrative workload configuration excerpt:

```yaml
env:
  - name: KC_DB_URL
    valueFrom:
      secretKeyRef:
        name: keycloak-database
        key: url
  - name: KC_DB_USERNAME
    valueFrom:
      secretKeyRef:
        name: keycloak-database
        key: username
  - name: KC_DB_PASSWORD
    valueFrom:
      secretKeyRef:
        name: keycloak-database
        key: password

volumeMounts:
  - name: database-ca
    mountPath: /etc/db-tls
    readOnly: true
```

The volume can supply a public CA from a controlled configuration source. If client certificates/private keys are used, secret material needs dedicated sourcing and permissions.

Database vendor/build options, schemas, pools, and startup/migration settings must be prepared per version. Never treat those three runtime variables as the entire database configuration.

### CA Is Not Secret, Yet Integrity Matters

Anyone who can alter trust material can change which servers a workload trusts. Therefore, permissions to edit ConfigMaps/Secrets holding CAs must be controlled even though public CA certs are not private keys.

Never embed passwords inside connection URLs and then print full URLs in diagnostic logs. Secret redaction tools must inspect full connection strings, not just fields named `password`.

## 5. TLS and Database Authentication Are Distinct Layers

A TLS-encrypted connection may still omit proper server verification if configured to encrypt without validating endpoint identity as required.

Verify:

- Which CA is trusted.
- Which hostname must match the certificate.
- Whether client certificates or another authentication mechanism is used.
- Which privileges the database account holds.
- How certificates and credentials expire and rotate.

A NetworkPolicy allowing a Pod to reach the database port does not prove the server listening there is legitimate. Database authentication also does not protect data in transit if the transport channel lacks proper encryption.

Keycloak's database account should hold permissions matching the verified runtime/migration model—avoid using superuser accounts to work around startup errors.

## 6. Which Paths Does NetworkPolicy Restrict?

Standard NetworkPolicies operate on Pod/namespace selectors, IP blocks, and ports as enforced by the CNI. They do not replace authentication at the database or application tier.

Key points:

- Policies take effect only when the platform/CNI enforces the mechanism.
- Policies apply to selected Pods and declared ingress/egress types.
- Multiple allow policies are additive; a narrow policy does not override broader permissions from another policy.
- Service/NAT handling and external endpoints must be checked on the real CNI.
- Standard NetworkPolicy is not a generic external hostname allowlist; FQDN rules require platform extensions if supported.

Permissions to create/modify Pods and labels in a namespace also affect boundaries. If someone can launch a workload carrying trusted labels, selectors alone cannot tell whether that workload is legitimate.

## 7. Egress Policy Example with Explicit Assumptions

This example assumes:

- Keycloak runs in namespace `iam` with label `app: keycloak`.
- Internal PostgreSQL runs in namespace `database` with label `app: postgres` on port `5432`.
- DNS targets pods labeled `k8s-app: kube-dns` in `kube-system`.
- Cluster transport is confirmed on TCP `7800` between Keycloak pods in the same namespace.
- This test environment does not yet require LDAP, external IdP, SMTP, or network keystores.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: keycloak-required-egress
  namespace: iam
spec:
  podSelector:
    matchLabels:
      app: keycloak
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: database
          podSelector:
            matchLabels:
              app: postgres
      ports:
        - protocol: TCP
          port: 5432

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
        - podSelector:
            matchLabels:
              app: keycloak
      ports:
        - protocol: TCP
          port: 7800
```

Namespace and pod selectors within the same `to` item combine (AND) to match pods satisfying both. Do not split them into two separate list items when intending to restrict to database pods in that exact namespace, as doing so broadens scope beyond intent.

This example defines only Keycloak's egress policy. It does not restrict inbound traffic to Keycloak or inbound traffic to the database. Inspect policies on both ends plus any external firewalls.

### Do Not Treat Sample Ports or Labels as Immutable Defaults

Cluster ports, DNS labels, and resolver paths vary. With NodeLocal DNS, pods may send queries to an address not covered by the sample DNS selector. Inspect real platform config and adapt to your CNI/platform.

LDAP, IdP, SMTP, or key providers require explicit allowed egress if enabled. Never open the entire Internet as a generic fix after a flow fails.

## 8. Policies at the Database and External Endpoints

Internal databases must also restrict connection sources per design. Legitimate sources can include Keycloak runtime, migrations, backups, restores, or monitoring, each with distinct ports and identities as needed.

Do not permit only Keycloak and accidentally block backup jobs or failover workflows; nor open all namespaces just to let arbitrary jobs run.

For external databases, Pod selectors cannot select external servers like in-cluster pods. Use managed IP/routing/firewall controls or platform FQDN policies if available.

If an endpoint can change IPs during failover, static IP allowlists need an update workflow or a properly designed stable path. Never hardcode a current IP and claim failover works just because the database hostname supports it.

## 9. Cluster Networking Does Not Go Through Public Ingress

Keycloak instances may require node-to-node communication per supported cache/transport stacks. Discovery and transport are distinct concerns:

- Discovery locates candidate cluster member addresses.
- Transport exchanges state between members over actual addresses/ports.

Database-based discovery does not mean transport goes through the database. Allowing `5432` while blocking all peer paths can let nodes find each other without forming a healthy cluster.

Verify bind/advertised addresses, Pod IP routability between peers, and bidirectional policies. Never use public ingress or an arbitrary load balancer as the shared advertised address for peers.

### Headless Services and Bootstrap

A topology may use a headless Service/DNS for node discovery per supported stacks. Understand `publishNotReadyAddresses` and bootstrap ordering.

If discovery only observes ready nodes while readiness waits on cluster formation, a circular dependency can occur. Do not toggle Service options by habit; verify against version docs and the real discovery mechanism.

## 10. Database Failover and Connection Pools

An endpoint can switch backends/IPs while Keycloak holds pooled connections to the old primary. Understand:

- How the pool detects and evicts dead connections.
- Which name/address new connections use and when DNS refreshes.
- Whether NetworkPolicies/firewalls allow the new endpoint.
- Whether the new target's TLS certificate matches expected identity.
- Whether in-flight transactions or requests may have partially completed.

Do not configure blanket retries for all operations solely for database failover. Authorization code/refresh tokens and writes have strict semantics that must be preserved.

Calculate total pool demand across all replicas, temporary surge nodes during rollouts, and operational tasks. Scaling out can prevent rapid database recovery if all nodes reopen excessive connections simultaneously.

## 11. Credential Rotation in Kubernetes

Updating a Secret does not guarantee processes use the new credential. For environment variables, workloads generally require an appropriate rollout/restart. For file mounts, confirm whether the server actually reloads that setting.

Existing connections in a pool can keep working after credentials change. Force verification of new connections with the new value rather than checking only health on old Pods.

Workflow should include:

1. Preparing credential transition per database/platform capabilities.
2. Distributing the new secret to the exact workloads and jobs.
3. Executing a controlled reload/rollout.
4. Verifying new connections succeed and total pools stay within budget.
5. Disabling the old credential on schedule.
6. Terminating stale database sessions if needed, especially after credential exposure.

Disabling new logins does not always close existing authenticated database sessions. Verify exact behavior for your database engine.

## 12. Layered Troubleshooting

A structured order avoids granting unrelated privileges:

| Layer | Question |
|---|---|
| Target configuration | Are environment, hostname, port, and database/schema correct? |
| DNS | Can the Pod resolve the hostname accurately? |
| Endpoint/route | Is there a valid backend and route from the Pod? |
| Policy/firewall | Are egress, ingress, and post-NAT sources permitted? |
| TCP | Can a connection establish to the listener? |
| TLS | Are CA, hostname, validity period, and handshake valid? |
| Authentication | Are credentials/auth method accepted? |
| Authorization/schema | Does the role have required privileges and matching schema version? |
| Runtime | Are pools, timeouts, locks, or resources bottlenecked? |

A successful TCP connection does not prove TLS or authentication succeeded. Password errors should never be fixed by opening network policies, and DNS failures should never be fixed by granting superuser.

### Inspecting Kubernetes Resources

Read-only inspection examples within authorized scope:

```bash
kubectl get service postgres -n database

kubectl get endpointslice -n database \
  -l kubernetes.io/service-name=postgres

kubectl get networkpolicy -n iam

kubectl get networkpolicy -n database
```

These commands do not simulate the process's actual network path. Correlate with evidence from the same network context and database configuration.

Never paste secret-bearing output into tickets. Avoid dumping entire environments or reading password files just to confirm existence.

## 13. Diagnostic Tools Must Not Mutate Production Images

Minimal images may omit shells, DNS tools, or database clients operators are used to. Never install ad-hoc tools into running containers to debug a network issue.

Use an approved diagnostic workload/container with proper scope. If inspecting the same network namespace or policy, clarify context; a debug pod in another namespace may hit different network rules.

Never grant `privileged`, host mounts, or copy database credentials into an unmanaged tool for convenience. If granting temporary access, ensure auditing, time bounds, and cleanup afterward.

Test queries should use accounts/scopes sufficient only to verify connectivity—not to read Keycloak credential tables.

## 14. Verification Matrix

| Scenario | Expected Result |
|---|---|
| New Pod startup | Correct DNS resolution, TLS/auth, and schema startup succeed |
| Keycloak calls target database | Permitted from exact authorized workload |
| Out-of-scope workload calls database | Blocked across designed layers |
| Wrong CA or certificate hostname | Error is not bypassed to continue |
| Database switches primary | New connections recover within target; policy and TLS stay valid |
| Pod/database endpoint changes IP | No unintended reliance on old IPs |
| Brief DNS outage | Bounded timeouts/recovery without infinite retries |
| Keycloak nodes join/leave cluster | Discovery and transport follow topology |
| Database Secret changes | All workloads/jobs pick up new credential; new connections verified |
| Policy changes | Login/tokens plus active LDAP/IdP/SMTP are not inadvertently blocked |
| Rollout temporarily increases replicas | Total pools/quotas do not exceed capacity |
| Monitoring/backups | Operational paths stay scoped rather than open to all sources |

Test both denied and allowed paths. "Keycloak works" does not prove the database cannot be reached from an unrelated namespace.

## 15. Common Configuration Pitfalls

### Allowing Database Only, Forgetting DNS

Pods fail to resolve hostnames even though the database port is open. Inspect actual resolvers and DNS policies, including NodeLocal DNS if enabled.

### Splitting Namespace and Pod Selectors into Two Rules

Policies can accidentally allow all pods in a namespace or all pods matching a label in unintended scopes. Review selector structure and test from unauthorized sources.

### Service Selects Read Replicas by Mistake

Connections succeed while writes or startup fail. Services must point to endpoints aligned with database topology rather than any pod sharing an app label.

### Certificate Does Not Match Service Alias Name

Network connectivity works while TLS verification fails. Align connection names, certificates, and trust rather than disabling server verification.

### Policy Blocks Cluster Transport

Pods read the same database yet membership/caching fails. Allow peer paths per actual topology without exposing cluster listeners publicly.

### Database Failover Shifts IP Outside Allowlist

DNS updates while firewalls/policies still block the new target. Design stable paths or automated updates backed by supported mechanisms.

### Health Passes While New Pods Fail to Connect

Old Pods may still hold authenticated pools. Inspect new connections, secret versions, DNS, and policies on new Pods.

## 16. Learning Platform Example

A cluster runs Keycloak in namespace `iam`, PostgreSQL in namespace `database`, and platform DNS. The team uses a stable writer Service, hostname-verifying TLS, and dedicated runtime credentials.

Initially, the egress policy allowed only the database. New Pods failed to start because name resolution failed. The team added the exact resolver path after checking pod configuration instead of swapping the URL for a database Pod IP.

Next, multi-instance testing revealed blocked peer transport. Database discovery still listed addresses, making initial logs misleading. The team added the exact cluster paths and verified both directions.

During a database failover drill, the new endpoint had a valid certificate, yet an out-of-cluster rule allowed only the old IP. End-to-end testing uncovered that dependency before declaring recovery objectives met.

## 17. Completion Criteria

Database connectivity and cluster-internal networking have sufficient operational basis when there is evidence that:

- A stable endpoint routes to the proper database role per topology.
- DNS, Service/EndpointSlice, routes, and policies are verified from the workload.
- TLS authenticates the server and credentials follow least privilege.
- Secret rotation covers processes, pools, and dependent jobs.
- Database, DNS, cluster transport, and external dependencies have clear separate paths.
- Unauthorized sources are blocked, not only legitimate sources permitted.
- Failover, IP changes, and rollouts do not invalidate policies or trust.
- Diagnostic tools and operator privileges do not introduce new secret-read paths.

A sound network path both reaches the right destination and proves that destination is authentic while permitting only legitimate sources. Database and cluster communications must be tested as linked parts of the same identity path.