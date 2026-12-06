# Changing Network Policies or Identities Alongside Application Releases

A new application version may need to call an additional service, switch to a different API, or adopt a new workload identity. These changes frequently require updating NetworkPolicies, service accounts, RBAC rules, cloud IAM, or service-to-service authentication policies. Deploying code without preparing network and identity permissions can prevent the new version from reaching dependencies. Conversely, opening permissions too early or too broadly can leave workloads overprivileged for a prolonged window.

Application changes and permission changes must therefore be designed as a coordinated release. Teams must know which permissions old and new versions require, when each permission takes effect, how to verify before shifting traffic, and when old permissions can be revoked.

The core principle is **expand under control, transition versions, verify, then contract**. Create new identities and grant least-privilege permissions before the new version uses them; allow new network flows before code begins calling new dependencies. Only after all instances and jobs have migrated should old permissions or network paths be removed. During a security incident, this order may need to invert to revoke compromised privileges immediately; in that case, accept service impact and follow an approved recovery plan.

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, this lesson connects security with rolling deployments, canary releases, readiness, rollbacks, and post-release verification. A deployment finishes only when code, identities, network policies, and access permissions all reach the desired state.

## 1. Three layers to coordinate: version, identity, and network path

When an application calls another service, at least three independent questions apply:

1. **Which version is running?** Which endpoints does it call, over which protocol, and which business operations does it invoke?
2. **Which principal does the application represent?** By which service account, workload identity, certificate, or credential does the target identify the workload?
3. **Does the network path permit the connection?** Do ingress, egress, firewalls, security groups, NetworkPolicies, or service meshes allow that traffic flow?

A call succeeds only when every relevant layer allows it. A network policy might permit TCP traffic while the target still rejects the call for missing API authorization. Conversely, IAM permissions might be valid while packets fail to reach the endpoint due to an egress block.

Distinguish further:

- **Authentication:** identifying who the caller is.
- **Authorization:** deciding what the caller is permitted to do.
- **Network access control:** restricting which workloads can connect to which workloads or endpoints.
- **Application behavior:** whether actual code calls the expected dependencies, routes, and operations.

These layers reinforce one another. Network access does not replace authorization; a service reachable over the network must still verify caller principals and per-API permissions.

## 2. Workload identities and the principle of least privilege

A workload identity is assigned to a running application or process so it can authenticate to other services. In Kubernetes, workloads can use a Kubernetes ServiceAccount federated to a cloud identity. On other platforms, workloads use managed identities, service principals, certificates, or SPIFFE identities.

Each identity should represent one specific workload or trust boundary. Sharing a single broad credential across multiple applications prevents distinguishing callers and widens blast radius if one workload is compromised.

When designing an identity, define:

- Principal name and owning workload.
- Allowed namespaces, clusters, environments, or accounts.
- Token issuer and audience if token-based.
- Subject or claims used to map the principal.
- Token lifetime and renewal mechanism.
- Permissions granted on each resource.
- Rotation, revocation, and compromise response procedures.
- Who owns approval and operations for the identity.

**Least privilege** requires granting only permissions needed by that application version's behavior. If new code only reads select objects in a single bucket, do not grant admin rights over the entire storage account. If a service calls one specific API, do not grant admin rights over the entire target service.

Describe permissions by action and resource—for instance, reading a named secret, writing to a designated queue, or invoking a specific API method. Avoid broad wildcards wherever the platform supports finer granularity.

## 3. What do network policies control?

Network policies govern traffic flows between workloads or between workloads and external destinations. Depending on the platform, rules match labels, namespaces, IP ranges, ports, protocols, or security groups.

A policy typically defines:

- Connection source.
- Connection destination.
- Direction (ingress or egress).
- Protocol and port.
- Namespace, labels, or network identity.
- DNS and required auxiliary endpoints.
- Handling of external cluster traffic.
- Owner and justification for each rule.

In Kubernetes, standard NetworkPolicies regulate ingress and egress for selected Pods. Once a direction is isolated by policy, allow rules from applicable NetworkPolicies combine additively; a separate allow policy does not automatically override into a deny. Actual enforcement also depends on whether the CNI/plugin supports NetworkPolicy. Verify exact platform behavior before relying on policies as a security boundary.

NetworkPolicies typically operate at L3/L4. Service meshes or application gateways add L7 controls such as HTTP method, path, or service identity. Never assume an open TCP rule implies every application-layer request is authorized.

## 4. Why network and identity permissions must ship alongside application versions

Suppose `orders-api` v4.2 calls only `inventory-service`. Version 4.3 moves part of its logic to `pricing-service` and adopts a new workload identity to call the pricing API.

The new version requires:

- A new principal or updated identity binding.
- Authorization at the target service to call the pricing API.
- Egress from `orders-api` to `pricing-service`.
- Ingress at `pricing-service` for the corresponding principal or workload.
- Updated DNS, TLS trust, and service discovery if changed.
- Application resilience when policies or tokens are not yet ready.

If v4.3 code deploys before required permissions exist, the canary may fail immediately on calls to `pricing-service`. If new permissions are granted broadly across an entire namespace or account, unrelated workloads gain access to the new path.

If old permissions are revoked before all instances leave v4.2, old instances can lose connectivity to `inventory-service`. During rolling deployments, both versions run concurrently, so policies must support coexistence.

## 5. Version-to-permission compatibility matrix

Before rollout, build a matrix mapping each version to its required identities and network flows.

| Version | Identity | Network flow | Required support state |
|---|---|---|---|
| 4.2 | `orders-api-old` | `orders-api` → `inventory-service` | Maintain during transition |
| 4.3 | `orders-api-new` | `orders-api` → `pricing-service` | Prepare before canary |
| 4.2 and 4.3 running concurrently | `old` and `new` | Both flows active simultaneously | Do not revoke old permissions prematurely |
| Only 4.3 remaining | `orders-api-new` | `pricing-service` | Consider contracting old permissions |

The matrix must cover workers, cron jobs, consumers, migration jobs, and admin tools. An API Deployment may have migrated completely to the new identity while a batch worker still runs under the old identity.

Plan for rollbacks too: if reverting to 4.2, do the old version's identity and network rules remain valid? Timing for revoking old permissions must account for the rollback window and running job lifespans.

## 6. Safe rollout order: expand, transition, contract

A suitable sequence for compatible changes is typically:

1. **Prepare policies:** define identities, permissions, and network flows required by the new version.
2. **Create new identity:** provision the principal or binding with minimal scope.
3. **Grant target permissions:** allow the new principal to perform only required operations.
4. **Open network path:** permit the new connection from the right workload to the right destination and port.
5. **Pre-rollout checks:** verify tokens, DNS, TLS, network path, and authorization.
6. **Deploy compatible code:** roll out a canary or subset of instances.
7. **Verify behavior:** monitor connections, access denied errors, policy denials, and business metrics.
8. **Shift remaining workloads:** confirm no instances or jobs still use old identities or flows.
9. **Revoke old permissions:** remove unneeded rules, role bindings, or credentials.
10. **Verify final state:** confirm new permissions suffice and old permissions truly no longer work.

~~~mermaid
flowchart TD
    A["Build version, identity, and network flow matrix"] --> B["Create new identity with minimal scope"]
    B --> C["Grant permissions on target service"]
    C --> D["Open scoped new network flow"]
    D --> E["Verify tokens, DNS, TLS, and authorization"]
    E --> F["Canary new application version"]
    F --> G{"Metrics and business checks pass?"}
    G -->|No| H["Halt rollout, preserve rollback capability"]
    H --> I["Investigate or revert to stable version"]
    G -->|Yes| J["Expand rollout"]
    J --> K["Confirm all workloads migrated"]
    K --> L["Revoke old identity and flows"]
    L --> M["Verify final permissions and audit"]
~~~

This is a reference sequence for routine changes. If an old credential is found compromised, do not keep it alive solely for rollback safety. Revoke it immediately, roll out the new identity, and accept that the old version may stop working.

## 7. Creating new identities before code uses them

Creating identities and permissions ahead of time prevents a window where new code runs without a valid principal. However, an unused identity is still a security object requiring governance.

When creating a new identity:

- Bind the identity strictly to a specific workload.
- Constrain permitted subjects, namespaces, clusters, or environments.
- Grant only roles required by the new version.
- Set expirations or revocation workflows if created for a one-off migration.
- Never distribute static credentials via manifests or images.
- Record creator, purpose, ticket, and timestamp.
- Verify other workloads cannot unexpectedly assume the identity.

For federated workload identities, confirm issuer, subject, and audience match the cloud provider's trust configuration exactly. An overly broad wildcard subject can let multiple workloads in a namespace or cluster share the same privilege.

### Kubernetes ServiceAccount example

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-api-v2
  namespace: commerce
~~~

This declares only the ServiceAccount resource. For workloads to obtain cloud identities, you must also configure platform-specific federation or annotations alongside cloud IAM role assignments. Never assume creating a ServiceAccount automatically grants cloud access.

## 8. Granting target permissions aligned with code behavior

An identity only identifies the caller. The target service still requires policies specifying which operations that caller may invoke.

For instance, `pricing-service` may grant `orders-api-new` rights to:

- Call the quote-retrieval endpoint.
- Read pricing tables for authorized tenants.
- Never modify pricing policies.
- Never access administrative data.
- Never invoke unrelated internal APIs.

Attach permissions to the new principal for the exact resources and actions. If the target uses RBAC, add Role/RoleBindings or equivalents. If using cloud IAM, scope role assignments tightly to the target resource.

Distinguish runtime permissions from deployment permissions. CI/CD deployers need rights to update workloads or policies; runtime applications should hold only business-required rights. Never run applications under pipeline identities or grant pipelines full runtime privileges.

### Additive and replacement permissions

During migration, old and new permissions may coexist. Bound the overlap window, record expiration dates, and alert if old permissions remain unrevoked post-rollout.

If the new version retains the old principal and merely calls a new API, updating roles may suffice. If switching to a new identity, manage both principals during transition and track clearly which version uses which principal.

## 9. Opening new network flows with minimal scope

Before code invokes new dependencies, confirm required network paths are opened tightly.

A rule should constrain:

- Source workload using stable labels or security identities.
- Specific destination workload or endpoint.
- Appropriate namespace or network segment.
- Required protocol and port.
- Required DNS resolvers or discovery services.
- Egress through proxies or gateways where required by environment policy.

Never open egress to `0.0.0.0/0` or entire namespaces merely to make a canary pass. When calling external services, use egress gateways, firewall rules, or FQDN policies supported by your platform.

### NetworkPolicy example

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-to-pricing
  namespace: commerce
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              name: pricing
          podSelector:
            matchLabels:
              app: pricing-api
      ports:
        - protocol: TCP
          port: 8443
~~~

This illustrates an egress rule restricted to Pods matching labels in a chosen namespace on TCP port 8443. Real selectors must match governed labels; confirm the CNI enforces NetworkPolicy, and note this is neither an ingress rule nor HTTP-layer authorization.

When egress is isolated on a Pod, also permit DNS queries to the appropriate resolver. Without DNS egress, workloads fail to resolve service names even when Pod-to-Pod rules are correct. Depending on your cluster, DNS may run in `kube-system`, a node-local cache, or a dedicated resolver.

## 10. Network policies and identity policies protect different boundaries

Network policies answer "which workload can open a connection where?" Identity policies answer "which operations may an authenticated caller perform?"

For example:

- NetworkPolicy allows `orders-api` to open TCP connections to `pricing-service`.
- TLS authenticates the server and optionally authenticates the client via mTLS.
- `pricing-service` maps the certificate or token to principal `orders-api-new`.
- Authorization policy permits that principal to call `GET /quotes`.
- The application validates tenant and business data per request.

With network rules alone, another workload reaching that network path could attempt API calls. With IAM alone, a caller might fail to connect or unintended network paths could persist. Verify both layers.

In service meshes, separate mTLS authentication, mesh authorization policies, and NetworkPolicies. mTLS proves connection identity; authorization policies enforce mesh-level permissions; NetworkPolicies constrain L3/L4 flows. Enabling mTLS alone does not satisfy authorization requirements.

## 11. Coexistence when old and new versions run concurrently

Rolling deployments create a window where both versions run side by side. Permission policies must support valid traffic from both versions throughout this overlap.

Check:

- Do old Pods still call old dependencies?
- Do new Pods call new dependencies immediately at startup or only after receiving traffic?
- Are old workers still draining queued messages?
- Do long-running jobs hold old tokens or connections?
- Do old and new versions share a service account?
- Can network policy selectors distinguish the workload groups?
- Does readiness accurately reflect mandatory dependencies for each version?
- Can traffic route back to the old version during rollback?

If both versions share labels, a single NetworkPolicy covers both. When distinct permissions are needed, use stable, Git-managed labels or identity selectors independent of ephemeral Pod names.

Never swap selectors atomically in a way that cuts off old Pods before new Pods are ready. Add the new rule first, migrate workloads, and contract the old rule afterward.

## 12. Canary checks must verify permissions before shifting traffic

A canary checks more than process startup. It must prove the new version uses the right identity, network path, and permissions.

Before opening production traffic, verify:

- Pods attach the expected ServiceAccount or workload identity.
- Tokens carry valid issuer, audience, and subject claims.
- Tokens refresh cleanly before expiration.
- TLS handshakes succeed and certificates verify.
- DNS resolves target endpoints accurately.
- Network policies permit required flows.
- Target services recognize the expected principal.
- Authorization policies permit expected actions.
- Unauthorized principals or actions are rejected.
- No excess privileges exist from overly broad role bindings.

During canary, monitor rates of `401`, `403`, connection timeouts, TLS errors, DNS errors, and policy denials. Distinguish signals:

- `401` typically points to authentication or credential issues.
- `403` typically points to authorization or policy denials.
- Timeouts may indicate network paths, endpoints, or slow dependencies.
- TLS errors point to trust chains, hostnames, or mTLS identities.
- DNS errors point to resolvers or DNS egress blocks.

Error codes are diagnostic signals, not final root-cause conclusions.

## 13. Readiness and startup when permissions are not yet ready

A workload can boot cleanly yet remain unable to serve requests because its identity has not been provisioned or dependencies are unreachable.

Identify which dependencies are mandatory before accepting traffic. Readiness probes should reflect serving capability without overloading external services or letting an optional dependency take down the entire service.

For example:

- If `orders-api` cannot authenticate to `pricing-service` and every checkout needs pricing, the new version should fail readiness.
- If pricing powers only optional recommendations, the app can serve core checkout while degrading recommendations gracefully.
- If tokens are provisioned asynchronously, startup should wait within bounded limits or report unready status.
- IAM errors must not cause liveness probes to fail repeatedly and trigger crash loops.

Readiness probes need sensible timeouts and clear observability. Prior to rollout, confirm identity bindings are active in the target environment—not merely that resource manifests exist.

## 14. Rotating credentials and certificates during the same release

Identity changes may involve rotating certificates or migrating from static secrets to workload identity. This carries outage risk if old and new versions do not share trust or cannot authenticate concurrently.

A certificate transition workflow may follow:

1. Issue the new certificate and add the new trust chain on the server side.
2. Keep the old certificate valid during a controlled overlap period.
3. Roll out workloads using the new certificate.
4. Verify mTLS from every new instance.
5. Monitor handshakes, principal mappings, and auth errors.
6. Confirm zero clients still present the old certificate.
7. Revoke the old certificate and prune obsolete trust anchors.

If an old credential was compromised, shorten overlap and revoke immediately per incident response. Never keep compromised credentials active just to preserve rollback; move workloads onto safe identities promptly.

Keep private keys, tokens, and secrets out of Git, images, logs, and diffs. Manifests should reference secret managers or dynamic credential providers.

## 15. Kubernetes and cloud RBAC permissions

Applications may need permissions to call Kubernetes APIs or cloud APIs. Keep these strictly separate from CI/CD deployment permissions.

In Kubernetes:

- Use namespace-scoped `Role` when access stays within one namespace.
- Use `ClusterRole` only when cluster scope is genuinely needed.
- Bind strictly to the target `ServiceAccount`.
- Grant only necessary `verbs` and `resources`.
- Avoid wildcard `resources` or `verbs` without justification.
- Never grant `cluster-admin` to runtime workloads.
- Disable service account token automounting if the workload does not call the Kubernetes API and the platform allows it.

In the cloud:

- Prefer workload federation or managed identities wherever possible.
- Restrict scope to specific resources or projects.
- Separate deployer roles from application roles.
- Use short-lived tokens instead of static long-lived keys.
- Audit inherited permissions from groups or parent scopes.
- Verify effective policies, not just newly authored policy documents.

### Minimal Role example

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-config
  namespace: commerce
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["pricing-settings"]
    verbs: ["get"]
~~~

This allows only reading the `pricing-settings` ConfigMap in the `commerce` namespace. Confirm the application genuinely needs Kubernetes API access rather than mounting configuration via files or volumes. Granting `get` on a named resource does not grant access to other ConfigMaps in the namespace.

## 16. Contracting and revoking old permissions

Once the new version stabilizes, prove no valid workloads still depend on old identities or network paths.

Evidence can include:

- Zero remaining Pods or workers on the old version.
- Zero cron jobs or batch jobs using the old service account.
- Zero message consumers processing via old code.
- Audit logs showing zero requests from the old principal over an adequate observation window.
- Zero long-lived connection pools or sessions holding old credentials.
- Stable canary and production metrics under the new identity.
- Rollback window elapsed, or a rollback plan compatible with the new identity.
- External clients migrated to new endpoints or certificates if applicable.

Then:

1. Remove old role bindings or role assignments.
2. Delete old network allow rules.
3. Revoke old certificates or credentials.
4. Delete old identities if unused by any workload.
5. Verify effective permissions and live network paths.
6. Save audit records linked to the release.

Never delete old identities based solely on running Pod counts. Long-running jobs, queued messages, or external callers may still rely on that principal. Check complete workload inventories and job lifetimes.

## 17. Rollback when a new version requires new permissions

If a canary fails, rolling back code shifts traffic back to the old version. Old permissions must still be active unless a security incident required immediate revocation.

A rollback workflow may:

- Stop the rollout and freeze further traffic shifting.
- Route traffic back to the old version per strategy.
- Confirm the old version still holds its required identity and network flows.
- Keep new permissions restricted during investigation, or remove them if unused.
- Inspect requests or jobs executed under the new identity.
- Verify no unreconciled data mutations or side effects occurred.
- Revoke old permissions only after the rollback window closes and consumers migrate.

If rollback stems from a compromised old credential, reverting code does not mean restoring the compromised credential. Re-release the old code updated for the new identity, or keep the service restricted until patched.

Application rollbacks and policy rollbacks must be coordinated. Never blindly revert every IAM or NetworkPolicy change simply because the deployment controller reports rollout failure; some new policies may be protective controls that must stay in place.

## 18. Handling emergency permission changes

When a security or operational incident demands direct permission edits, follow a break-glass process.

Minimum workflow:

1. Identify the incident, accountable owner, and emergency objective.
2. Select minimal principal, resource, action, source, and destination.
3. Grant time-bound permissions or temporary rules if supported by the platform.
4. Record before/after values, actor, and timestamp.
5. Verify connectivity and permissions with controlled checks.
6. Monitor audits, traffic, and errors.
7. Commit valid changes into Git or revert once the incident concludes.
8. Revoke temporary permissions and verify they no longer apply.
9. Conduct a root-cause review and update standard policies.

During a credential compromise, stopping unauthorized access comes first—revoke immediately even if it causes disruption. For a missing egress rule, open a narrow, time-bound rule to restore service. Both scenarios warrant different approval levels and actions.

## 19. Policy as code and pre-deployment checks

Manage network policies, RBAC, and IAM as code for versioning, review, and automated validation.

Pipelines can verify:

- Manifests are valid and render cleanly per environment.
- ServiceAccounts and identity bindings exist.
- Roles grant only necessary actions and resources.
- No broad wildcards exist outside approved policy.
- Network flows specify exact source, destination, protocol, and port.
- No rules open all egress or ingress outside approved exceptions.
- Selectors match actual workload labels.
- No two controllers fight over field ownership.
- Policy changes preserve health checks, DNS, telemetry, and control-plane paths.
- Both old and new versions operate cleanly during overlap.
- Rollback paths retain required permissions.

Static policy checks do not prove live connectivity works. Add integration or smoke tests in an equivalent environment to validate networking, token exchange, TLS, and authorization end to end.

## 20. Connectivity tests and negative tests

Good tests verify both what is permitted and what is denied.

Positive tests:

- The new workload resolves target hostnames cleanly.
- TCP connections succeed on expected ports.
- TLS certificates and hostnames validate.
- The workload obtains tokens with the right audience.
- Target services authenticate the expected principal.
- Required API actions succeed.

Negative tests:

- Other workloads cannot assume the new identity.
- The new principal cannot invoke administrative APIs.
- Connections to unlisted ports or destinations are blocked.
- Wrong-audience or expired tokens are rejected.
- Revoked old principals lose access.
- Requests targeting out-of-scope tenants or resources fail.

Negative tests catch overprivileged configs. Testing only "requests succeed" lets overly permissive policies slip into production unnoticed.

Execute tests using appropriate test principals and environments, avoiding unintended side effects on production data when verifying permissions.

## 21. Post-release observability

After rollout, monitor both application health and policy enforcement.

Key signals:

- `401` and `403` rates segmented by dependency, principal, and version.
- Token exchange, token refresh, or certificate rotation errors.
- TLS handshake failures and mTLS identity mismatches.
- DNS lookup failures.
- NetworkPolicy or firewall deny logs.
- Connection timeouts and resets.
- Request volume from old vs. new identities.
- Usage counts of sensitive permissions.
- Business workflow success rates.
- Active workload versions and policy revisions.

Log principal ID, service name, destination, action, and correlation ID where appropriate; never log tokens, private keys, or secrets. Keep high-cardinality values like user IDs out of metric labels.

Dashboards should filter by release version and identity. When `403` errors spike, teams must immediately see which version is calling, which principal it presents, and which policy revision is active.

## 22. Example: migrating orders-api to a new workload identity

Suppose v4.2 uses a static credential to call `inventory-service`. Version 4.3 moves to a workload identity and calls `pricing-service` during checkout.

Coordinated workflow:

**Prepare**

- Provision identity `orders-api-v2` bound to the workload in the right namespace.
- Configure trust across issuer, subject, and audience.
- Grant minimally scoped permission to call the pricing quote API.
- Open egress from `orders-api` to `pricing-service` on TCP 8443.
- Allow corresponding ingress at `pricing-service`.
- Keep old identity and flows active for v4.2 during overlap.

**Canary**

- Deploy a small slice of v4.3.
- Verify token exchange and principal recognition at `pricing-service`.
- Validate DNS, TLS, and network flows.
- Run positive and negative tests.
- Monitor `401`, `403`, timeouts, policy denials, and checkout success.

**Expand**

- Gradually scale up v4.3 instances.
- Verify workers, cron jobs, and consumers also migrated.
- Confirm zero incoming requests from the old identity.
- Wait out the policy-defined rollback window.

**Contract**

- Revoke old permissions on `inventory-service` if no callers remain.
- Remove obsolete egress/ingress rules.
- Revoke static credentials.
- Inspect effective permissions and audit logs.
- Record final release and policy revisions.

If the canary fails because the new identity lacks authorization, halt the rollout and fix the policy or roll back the code. Never grant broad administrative permissions just to silence errors.

~~~mermaid
sequenceDiagram
    participant Git as Git / CI pipeline
    participant IAM as Identity and IAM
    participant Net as Network policy
    participant App as orders-api
    participant Price as pricing-service
    Git->>IAM: Create workload identity and least privilege
    Git->>Net: Open scoped new flow
    Git->>App: Deploy v4.3 canary
    App->>IAM: Obtain token via workload identity
    IAM-->>App: Token with expected subject/audience
    App->>Price: Call pricing API over TLS
    Price-->>App: Authenticate principal and authorize
    App-->>Git: Canary metrics and business outcomes
    Git->>App: Expand rollout after passing thresholds
    Git->>IAM: Revoke old permissions after verification
    Git->>Net: Remove old flows when no longer needed
~~~

## 23. Common troubleshooting patterns

| Symptom | Possible cause | Remediation |
|---|---|---|
| New Pod runs but API returns 403 | Identity authenticated yet missing action/resource permission | Check principal and authorization policy on target service |
| Pod fails to obtain token | Wrong issuer, subject, audience, or trust binding | Match identity binding against actual claims |
| Connection timeouts despite valid IAM | Egress/ingress policy, firewall, or route blocking traffic | Inspect flow logs, DNS, and network path |
| Old version breaks after policy update | Flow or identity revoked before rollout finished | Restore compatible policy or complete controlled version migration |
| Canary passes yet workers fail | Workers/cron jobs use a different identity or labels | Inventory all workloads, not only Deployments |
| HPA or controller breaks policy selectors | Unexpected label or ownership changes | Use stable Git-managed labels for selectors |
| Code rolled back yet service still errors | New policy already revoked old code's permissions | Coordinate code and policy rollback; keep old rights during rollback window |
| Old permissions still used post-release | Long-running jobs, connections, or consumers still active | Check audits, job inventories, and session lifetimes before revoking |
| Overly broad network rule | Large CIDR or selector added for quick fix | Narrow source/destination/port and run negative tests |
| Rotation breaks TLS | Insufficient trust bundle or certificate overlap | Deploy new trust first, migrate clients, then revoke old certs |

Never fix permission errors by adding blanket privileges or opening entire networks. Pinpoint which layer denied the request and grant the exact permission to the exact principal.

## 24. Runbook when rollout hits network or identity permission errors

When a new version cannot reach a dependency, on-call responders can step through:

1. Identify release version, affected Pods/workers, and error onset time.
2. Inspect readiness, application logs, and target destination being called.
3. Identify the active principal from safe token/certificate metadata.
4. Check issuer, subject, audience, and credential expiration.
5. Check target service policy: does the principal hold the required action/resource?
6. Check DNS, routes, firewalls, NetworkPolicies, and service mesh policies.
7. Compare active policy revision with application revision.
8. Determine whether failures affect only canary or also the old version.
9. Halt rollout expansion if critical functionality is degraded.
10. Choose narrow policy fix, code rollback, or traffic shift per runbook.
11. Run positive and negative verification tests.
12. Once stable, revoke temporary overrides and reconcile into Git.

If credential compromise is suspected, prioritize revocation and migration to a new identity per incident response. Never restore compromised credentials merely to simplify rollback.

## 25. Common misconceptions

**"Network allow means the API is authorized."** Network policies only permit connectivity at the layer they govern. Authentication and authorization remain mandatory.

**"Creating the new identity means the app can use it."** Trust bindings, matching token claims, role assignments, and target service policies are all required.

**"Only the Deployment needs updating."** Workers, cron jobs, consumers, and migration jobs may also rely on old identities or network flows.

**"Old permissions can be revoked as soon as canary succeeds."** Canary validates only a small slice. Migrate all workloads, verify long jobs, and honor the rollback window.

**"Opening all egress is the fastest way to fix timeouts."** It masks root causes and expands blast radius. Specify exact destinations, ports, and protocols.

**"mTLS replaces authorization."** mTLS authenticates connection identity; authorization still governs what the principal may do.

**"Rolling back code automatically restores policies."** Policies have an independent lifecycle. Coordinate identity, network, and code states on rollback.

**"Permissions no longer visible in Deployments are no longer used."** Long-running jobs, consumers, and open connections may continue using old identities. Check audits and inventories.

**"Old permissions must stay forever for rollbacks."** Retain old permissions only for a reasonable rollback window. If compromised, revoke immediately per incident response.

## 26. Pre-release checklist for identity and network changes

Before rollout, confirm:

- [ ] A matrix maps version, principal, action, resource, and network flow.
- [ ] New identities bind strictly to the target workload and environment.
- [ ] Issuer, subject, and audience match.
- [ ] Tokens or certificates have appropriate lifetimes and rotation.
- [ ] Runtime permissions are separated from CI/CD deployer permissions.
- [ ] IAM/RBAC grants only required actions and resources.
- [ ] Network rules constrain source, destination, protocol, and port.
- [ ] DNS, TLS, health checks, telemetry, and control-plane paths are accounted for.
- [ ] CNI or network platform enforces policies as assumed.
- [ ] Service mesh authentication and authorization are properly separated.
- [ ] Old and new versions coexist smoothly during rolling deployment.
- [ ] Workers, cron jobs, consumers, and long jobs are inventoried.
- [ ] Canary includes both positive and negative tests.
- [ ] Readiness reflects true mandatory dependencies.
- [ ] Dashboards filter by application version and principal.
- [ ] Rollback code retains required identities and network paths.
- [ ] Criteria and timing exist for revoking old permissions.
- [ ] Auditing and runbooks cover break-glass and credential compromise.

## 27. Connecting permission changes to the deployment lifecycle

Network policy and identity updates carry their own lifecycles yet directly impact application releases. Pipelines must therefore orchestrate them as integral parts of the same release: prepare least-privilege identities and permissions, open required network paths, verify connectivity and authorization, then roll out application code via canary or staged waves.

While old and new versions coexist, policies must sustain both legitimate traffic flows. Once all workloads have migrated and the rollback window closes, contract and revoke obsolete permissions. During security incidents, emergency revocation takes precedence over backward compatibility—backed by incident response procedures and a safe path onto new identities.

A well-governed release proves more than that an application boots cleanly. It proves the right workload holds the right identity, traverses the right network path, exercises only necessary privileges, and leaves zero stale permissions behind after transition.
