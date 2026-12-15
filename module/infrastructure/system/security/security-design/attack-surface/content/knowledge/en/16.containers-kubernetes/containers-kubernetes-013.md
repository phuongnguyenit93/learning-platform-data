# Kubernetes API

The Kubernetes API is the central control interface through which users, automation, controllers, and cluster components read or change resource state. The Kubernetes API server receives requests, authenticates identities, checks authorization, applies admission policies, validates objects against schemas, and persists state to a backing store such as etcd. Other components such as the scheduler, controller manager, kubelet, and deployment tools interact with the API according to their respective roles.

In the container and Kubernetes attack surface, the API server is a high-privilege asset. Anyone with appropriate access can create workloads, read Secrets, alter network configurations, grant permissions to service accounts, or control resources across a namespace or the entire cluster. A compromised workload can also use a service account token to call the API if the token is mounted and RBAC permits it.

Protecting the Kubernetes API requires managing network endpoints, identities, RBAC, admission, service accounts, Secrets, kubeconfigs, audits, etcd, and indirect access paths such as API aggregation, admission webhooks, kubelet, or proxies. The objective is to limit who can call the API, which resources they can manipulate, which objects may be created, and how anomalous changes are detected.

## 1. Role of the Kubernetes API server

The Kubernetes API server provides a REST API for objects such as `Pod`, `Deployment`, `Service`, `ConfigMap`, `Secret`, `Role`, `RoleBinding`, `Node`, `Namespace`, and Custom Resources. The API server is the main entry point of the control plane; clients typically access it over HTTPS via `kubectl`, client libraries, CI/CD, or controllers.

A typical request passes through these steps:

1. The client connects to the API server endpoint over TLS.
2. The API server authenticates the identity or handles anonymous requests per configuration.
3. Authorization decides whether the identity is permitted to execute the verb on the resource.
4. Admission controllers inspect or transform the object if the request enters an admission flow.
5. The API server validates schema, validation rules, and resource constraints.
6. State is persisted to etcd.
7. Watches or responses notify state so controllers and clients continue processing.

The API server enforces many controls, yet it is not the entire control plane. The scheduler, controller manager, kubelet, cloud controllers, and extension API servers have distinct connections and identities. The threat model must capture both direct requests and indirect control paths.

## 2. Inventorying endpoints and access paths

A cluster can have multiple endpoints and API entry paths:

- Public or private control-plane endpoints.
- Internal load balancers and node-facing endpoints.
- Cluster DNS names and API server IP addresses.
- Connections via VPN, bastion, or management networks.
- CI runners, GitOps controllers, and automation systems.
- API aggregation servers and extension APIs.
- Admission webhooks called by the API server.
- Kubelet API and related node management endpoints.

For each endpoint, inventory should record:

| Attribute | Details to record |
|---|---|
| Cluster ID | Cluster identifier and environment |
| API endpoint | DNS, IP, or load balancer |
| Exposure | Public, private, VPN-only, or restricted network |
| Port/protocol | Typically HTTPS; confirm live configuration |
| Network path | Source zones, routes, firewalls, and proxies |
| Authentication | OIDC, client certificates, tokens, or webhooks |
| Authorization | RBAC and enabled modes |
| Owner | Platform team and accountable person |
| Version | Kubernetes version and patch schedule |
| Audit | Policy, storage location, and log retention |
| Dependencies | etcd, identity providers, webhooks, and extension APIs |

Do not check only the control-plane endpoint shown in a cloud console. Verify DNS, load balancers, firewalls, VPNs, private endpoints, and access paths from every source network. Even a private API server can remain reachable from multiple VPCs/VNets, peerings, nodes, or workloads if routes and policies allow.

## 3. Restricting API server exposure

The API server should only be reachable from sources with administrative or operational needs. A public endpoint may be necessary in some models, but must have commensurate network and identity controls.

Measures:

- Prefer private endpoints when architecture permits.
- Restrict source CIDRs or network identities at firewalls/load balancers.
- Use VPNs, bastions, or strongly authenticated access proxies for administrative access.
- Separate control-plane access from application traffic access.
- Do not leave management endpoints open broadly to the Internet without clear justification.
- Inspect IPv4 and IPv6, DNS records, and legacy endpoints.
- Restrict egress to the API server from workloads that do not need cluster administration.
- Monitor changes to firewalls, endpoints, and allowlists.
- Review access paths from partner networks or other cloud accounts.

Network restrictions reduce reachability surface, not replace authentication and authorization. When a source is permitted to connect, the API server must still verify the client and permissions on every request.

## 4. TLS and protecting the control channel

The Kubernetes API server must use TLS to protect data, credentials, and request integrity. Clients must verify the certificate chain and endpoint hostname. Never disable certificate verification or use insecure mode in production to bypass configuration errors.

Manage:

- API server serving certificates.
- CAs and trust bundles used by clients for verification.
- Client certificates if certificate-based authentication is used.
- Certificates between the API server and etcd.
- Certificates for kubelet and control-plane components.
- Certificates for admission webhooks and aggregated API servers.
- Rotation, expiration, revocation, and compromised-key response workflows.

Kubernetes clusters typically maintain multiple certificates serving different flows. Do not share private keys broadly or copy admin credentials onto every node and pipeline. Track expiration dates and run automated checks ahead of expiry.

TLS protects the transport channel, but does not prove a client is authorized to act. After TLS succeeds, authentication and authorization must still be enforced.

## 5. Authentication: verifying caller identity

Authentication determines who is sending a request to the API server. Kubernetes supports multiple mechanisms depending on configuration and environment, commonly including:

- **X.509 client certificates:** the API server verifies the certificate and maps subjects to users/groups.
- **OIDC:** integrates an identity provider to verify tokens and claims.
- **Bearer tokens:** tokens issued by a trusted system.
- **Webhook authentication:** the API server queries an external authentication service.
- **Service account tokens:** in-cluster workload identities.
- **Anonymous authentication:** requests lacking credentials may map to an anonymous identity if enabled; invalid credentials should generally be rejected by the corresponding authenticator.

Identify which mechanisms are enabled, which issuers or CAs are trusted, which claims map to groups, and token audiences and lifetimes. Avoid overlapping mechanisms without understanding evaluation order or identity mapping results.

Successful authentication does not mean a request is allowed. A signed-in user may still lack permission to read Secrets or create Pods. Authorization must be configured independently and tested per identity.

## 6. OIDC, tokens, and group mapping

OIDC is widely used to integrate Kubernetes with an organization's identity provider. The API server validates tokens against configured issuer, audience, signatures, and claims; claims can map to usernames and groups.

Controls needed:

- Issuer URL must point to an approved identity provider.
- Audience must match the expected client or API server.
- Tokens must have reasonable lifetimes and signature verification.
- Username and group claims must have clear namespacing.
- Group mappings must not inadvertently grant overly broad privileges.
- Offboarding processes must remove group memberships and revoke sessions per IdP capabilities.
- Kubeconfigs must not store long-lived tokens or unnecessary refresh credentials.
- MFA and conditional access apply to administrative accounts per organizational policy.

If the IdP alters group claims or group names, RBAC may inadvertently grant or break privileges. Test mappings and review all identity provider changes affecting clusters.

Do not rely solely on mutable emails or display names as unique identifiers when stable subject IDs are available. Understand how the API server maps claims so audit logs record the right principal.

## 7. Authorization and RBAC

Authorization decides which actions an authenticated identity may execute on which resources. Kubernetes supports multiple authorization modes; RBAC is the standard model assigning permissions via `Role`, `ClusterRole`, `RoleBinding`, and `ClusterRoleBinding`.

Components:

- **Role:** permission set within one namespace.
- **ClusterRole:** cluster-scoped permission set, or bindable within a namespace.
- **RoleBinding:** binds a `Role` or `ClusterRole` to users, groups, or service accounts within one namespace.
- **ClusterRoleBinding:** binds a `ClusterRole` to subjects cluster-wide.

RBAC is primarily an allow model: permissions are granted by applicable rules; there is no deny rule to override another allow rule. Therefore, avoid granting broad permissions expecting another rule to carve out exceptions.

Design from concrete functional requirements. A controller needing to read and update Deployments does not inherently need privileges to administer Nodes, Secrets, or Roles. Separate roles by service, namespace, and task to shrink blast radius.

## 8. Least privilege for verbs and resources

An RBAC rule typically combines `apiGroups`, `resources`, `verbs`, and sometimes `resourceNames`. Common verbs include `get`, `list`, `watch`, `create`, `update`, `patch`, and `delete`. Subresources such as `pods/exec`, `pods/attach`, `pods/portforward`, `deployments/scale`, and `certificatesigningrequests/approval` carry distinct impacts.

Principles:

- Grant only required verbs; avoid `*` unless clearly justified.
- Scope `apiGroups` and `resources` to the function.
- Distinguish reading a single object from listing/watching an entire resource type.
- Review subresources capable of opening shells, forwarding ports, or altering privileges.
- Restrict permissions on cluster-scoped resources such as `Node`, `Namespace`, and `PersistentVolume`.
- Use namespace-scoped `Role` and `RoleBinding` wherever possible.
- Review `impersonate`, `bind`, and `escalate` permissions because they can enable privilege escalation.
- Periodically audit effective permissions of users, groups, and service accounts.

`create Pod` permissions can carry wider impact than they appear. Anyone permitted to create workloads in a namespace can choose images, mount Secrets readable by Pods, assign privileged service accounts, or request host-level access unless blocked by admission policies. Assess workload creation permissions alongside Pod Security, namespace policies, and Secret access.

## 9. Dangerous RBAC and privilege escalation paths

Certain permissions allow callers to expand their own privileges or impact the entire cluster:

- Creating or modifying `Role` and `ClusterRole`.
- Creating `RoleBinding` or `ClusterRoleBinding`.
- Using the `bind` verb to attach high-privilege roles.
- Using the `escalate` verb to create roles exceeding existing permissions under checked conditions.
- Using `impersonate` to act as another user, group, or service account.
- Reading Secrets containing credentials or tokens.
- Creating Pods using privileged service accounts.
- Accessing `pods/exec`, `nodes/proxy`, or sensitive subresources.
- Approving CSRs or issuing certificates out of policy.
- Modifying admission policies, webhooks, or other protective resources.

Use RBAC review tools to trace escalation paths across the privilege graph. Do not look only for `ClusterRoleBinding`s to `cluster-admin`; a chain of smaller permissions across Roles, Secrets, Pods, and service accounts can still reach high privileges.

Manage break-glass or `cluster-admin` accounts separately with MFA, auditing, expirations, and emergency procedures. Never attach `cluster-admin` to standard application service accounts.

## 10. Service accounts and workload identity

Service accounts provide identities for workloads calling the Kubernetes API. Each Pod can run with a service account declared in its Pod spec; if omitted, Pods typically use the namespace's default service account.

Measures:

- Create dedicated service accounts per application or controller needing API identity.
- Do not use the `default` service account for workloads needing special privileges.
- Grant minimal `RoleBinding`s scoped by namespace and function.
- Disable `automountServiceAccountToken` for Pods that do not call the API.
- Use time-bound, audience-scoped projected service account tokens.
- Avoid storing long-lived tokens in Secrets when the platform supports token projection.
- Audit service account privileges before assigning them to workloads.
- Prevent Pods from arbitrarily selecting high-privilege service accounts.
- Tag service accounts with owners and purposes.

Example Pod disabling automatic token mounting when Kubernetes API calls are unnecessary:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: frontend
  namespace: app
spec:
  automountServiceAccountToken: false
  containers:
    - name: frontend
      image: registry.example.test/app/frontend@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
~~~

Adjust the illustrative image reference and namespace for your environment. If a container needs to call the API, provide a dedicated service account with least privilege rather than enabling default tokens across all workloads.

## 11. Secrets and sensitive data via the Kubernetes API

Kubernetes Secrets are API resources storing sensitive data such as passwords, tokens, certificates, or keys. By default, Secret values are base64-represented in manifests/APIs; base64 is not encryption.

Protect:

- RBAC `get`, `list`, and `watch` permissions on Secrets.
- Permissions to create Pods or workloads able to mount Secrets.
- Secret read access via controllers, backups, or GitOps.
- Encryption at rest in etcd.
- KMS providers or envelope encryption where used.
- Direct network/filesystem access to etcd.
- etcd backups and snapshots.
- Logs, events, manifests, and CI artifacts that could hold Secrets.
- Credential rotation and revocation procedures.

`list`/`watch` permissions on Secrets in a namespace can expose many credentials at once. Grant `get` scoped by `resourceName` where appropriate, and evaluate indirect paths like creating Pods to mount Secrets or reading data through privileged controllers.

Never place real Secrets in source repositories, tickets, logs, or command lines likely to be retained. Use external secret managers or managed synchronization workflows where appropriate.

## 12. Admission control: checking objects before persistence

Admission control lets the API server inspect or modify requests after authentication and authorization and before persisting objects. This is a critical control point for stopping dangerous configurations at the API boundary.

Mechanisms include:

- **Built-in admission controllers:** Kubernetes built-in controls.
- **Pod Security Admission:** enforces Pod Security Standards per namespace.
- **`ValidatingAdmissionPolicy`:** CEL-based policy validation in supported versions.
- **Mutating admission webhooks:** transform objects per policy.
- **Validating admission webhooks:** allow or deny objects per external logic.

Admission can require:

- Images from approved registries pinned by digest.
- No privileged containers without exceptions.
- No `hostPath` or `hostNetwork` unless required.
- Enforced `runAsNonRoot`, seccomp, and appropriate capabilities.
- Restricted service account selection.
- Mandatory `owner`, `environment`, and `data-classification` labels.
- Blocking `hostPort`, unsafe sysctls, or dangerous configurations.
- Signature/provenance requirements when supported by verification systems.

Test admission policies in `audit` or `warn` mode before enforcing. Exceptions must have owners, justifications, expirations, and narrow scope. Overly broad policies or broken webhooks can block deployments cluster-wide.

## 13. Admission webhooks and API aggregation

Admission webhooks and aggregated API servers extend the API server's trust surface. The API server calls webhooks or extensions to handle requests; if compromised or misconfigured, they can impact object creation or introduce new APIs.

Control:

- Service endpoints and network paths used by the API server to reach webhooks.
- TLS certificates, CA bundles, and hostname verification.
- Timeouts, retries, and behavior when webhooks are unavailable.
- `failurePolicy`: `Fail` or `Ignore` matched to risk level.
- `matchPolicy`, `namespaceSelector`, `objectSelector`, and rule scope.
- RBAC permissions of extension service accounts.
- Webhook auditing and logging.
- Webhook versions, image provenance, and network policies.
- Configuration update and rollback procedures.

Webhooks with `failurePolicy: Ignore` can let uninspected objects pass during failures; `Fail` can block API writes if the webhook is unavailable. Base the choice on control criticality and operational maturity. Do not hook all resources if only a narrow scope requires checking.

Aggregated API servers must be authenticated, network-restricted, and given dedicated minimal privileges. Never trust an extension merely because it is registered in an `APIService` object.

## 14. Kubeconfigs and operator credentials

A kubeconfig holds cluster details, users, contexts, and client authentication methods. It may contain client certificates, tokens, exec plugins, or paths to external credentials.

Protect:

- Store kubeconfigs in locations with strict filesystem permissions.
- Never commit kubeconfigs or certificate private keys to Git.
- Never transmit files over unencrypted chat or email.
- Use distinct context and cluster names to avoid acting on the wrong environment.
- Separate kubeconfigs by role or cluster when needed.
- Use exec plugins/SSO and short-lived tokens when supported by the platform.
- Delete or revoke credentials when personnel leave teams.
- Restrict file read access and inspect backups/cloud syncs.
- Never share one admin kubeconfig across multiple operators.

A kubeconfig does not itself grant permissions; effective privileges depend on authenticated credentials and cluster RBAC. However, losing a kubeconfig can mean losing API access credentials, so treat it as sensitive material.

## 15. etcd and control-plane data

etcd stores cluster state, including workload configurations, Secrets, and sensitive metadata. If an attacker reaches etcd directly or steals its backups, they can read or modify cluster state bypassing API controls.

Measures:

- Allow only the API server and approved components to access etcd.
- Enforce TLS and client authentication between the API server and etcd.
- Encrypt sensitive data at rest using an appropriate encryption provider.
- Manage encryption keys in a KMS or key-protection system.
- Restrict access to etcd nodes, processes, and filesystems.
- Protect snapshots, backups, and off-cluster copies.
- Test restores and key rotation workflows.
- Audit access and configuration changes to etcd.
- Never expose etcd endpoints to user or workload networks.

Encryption at rest does not replace access control. If both keys and backups are exposed, data can still be decrypted. Separate data administration, key management, and cluster operations duties.

## 16. Audit logging for the Kubernetes API

Kubernetes audit logs record requests sent to the API server, helping investigate who performed what action, on which resource, and with what outcome. Audit policies tune logging depth by user/group, namespace, resource, and verb.

Capture sufficient metadata for critical operations:

- Authentication and authorization failures.
- Reads of sensitive Secrets and ConfigMaps.
- Creates, updates, and deletes of Pods, Deployments, Jobs, and DaemonSets.
- Changes to `Role`, `ClusterRole`, `RoleBinding`, and `ClusterRoleBinding`.
- Changes to service accounts and token-related resources.
- Changes to admission policies, webhooks, and `APIService`s.
- Operations on `Node`, `Namespace`, CSRs, and cluster-scoped resources.
- Usage of `pods/exec`, `attach`, `portforward`, and `proxy` subresources.
- Changes to control-plane configurations or network-related resources.

Not every request needs full request/response body logging. `RequestResponse` logging can leak Secrets and sensitive data. Pick appropriate levels, apply redaction where supported, restrict log read access, and enforce retention. Ship audit logs to storage independent of the cluster to prevent deletion alongside a control-plane compromise.

## 17. Rate limiting, availability, and API abuse

The API server is a shared control-plane resource. Excessive or heavy requests can spike CPU, memory, and etcd latency, degrading cluster control.

Common sources of abnormal load:

- Clients polling repeatedly instead of watching.
- Buggy controllers stuck in tight update loops.
- Cluster-wide `list` calls on large resources.
- High concurrency of `create`/`update` requests.
- Users or workloads abusing API discovery or watches.
- Slow or unresponsive admission webhooks.
- API requests carrying massive payloads or spawning excessive objects.
- Stolen credentials executing bulk operations.

Use API Priority and Fairness (APF) and configure request concurrency per supported version/platform. Scope `list`/`watch` permissions, optimize controllers, use pagination/efficient watches, and monitor latency, throttling, inflight requests, and etcd performance.

Do not simply raise API server limits to mask a misbehaving controller. Identify the request source, user agent, principal, and targeted resource before adjusting capacity.

## 18. Kubelet and indirect management paths

The Kubelet API is distinct from the Kubernetes API server, yet can provide access to nodes and containers. Certain API server permissions can also trigger actions on kubelet or workloads.

Review:

- Kubelet authentication and authorization.
- Read-only port if present in the version/configuration.
- Kubelet TLS and certificates.
- Network paths from the control plane and other sources to kubelet.
- `nodes/proxy` permissions and related subresources.
- `pods/exec`, `attach`, and `portforward` permissions.
- `NodeRestriction` admission plugin and node identity privileges.
- SSH or management endpoints on nodes.

Never expose kubelet endpoints broadly on the network. Allow access only from the control plane and approved components; enable authentication/authorization; disable unnecessary ports; and monitor sensitive requests. Node-level access typically carries far greater impact than controlling a single workload.

## 19. Custom Resource Definitions and controllers

CRDs extend the Kubernetes API with new resource types. Controllers or operators watch those objects and execute actions inside the cluster or on external systems.

CRDs and controllers expand the attack surface:

- Schema validation may lack bounds or permit unexpected structures.
- Controllers often hold broader RBAC rights than custom-resource creators.
- A custom resource can trigger changes to cloud resources or secrets.
- Conversion webhooks and admission webhooks process caller-supplied data.
- Controllers may call external APIs using privileged credentials.
- CRD upgrades can alter semantics or cause data loss.

Review schemas, validation, defaulting, conversion, webhooks, and controller service account permissions. Scope controller rights by resource and namespace; treat custom resource creation permissions as actions capable of triggering privileged automation.

Never assume a custom resource is harmless merely because it is not a built-in object. Assess all side effects executed by its controller when objects are created or edited.

## 20. Versioning, API lifecycle, and secure configuration

Kubernetes APIs and control planes evolve across versions. Deprecated or beta APIs may be removed; security fixes and admission/RBAC behaviors change across releases.

Manage:

- Control-plane and node versions.
- Security patches and upgrade schedules.
- Deprecated or beta APIs still in use.
- Feature gates and API server flags.
- Authentication/authorization modes.
- Enabled admission controllers.
- Audit policies and encryption providers.
- Anonymous authentication configuration.
- API endpoint access controls.
- Extension API and webhook compatibility.

Never copy flags blindly from another cluster without understanding version and provider differences. Managed Kubernetes manages parts of the control plane, yet the organization remains responsible for endpoint exposure, RBAC, workload identity, admission, kubeconfigs, and deployment policies.

## 21. Kubernetes API security testing

Testing must verify endpoints, identities, permissions, and admission behavior. Perform tests within approved clusters and scopes; avoid destructive operations in production.

Test categories:

1. **Endpoint exposure:** verify only authorized source networks can connect to the API server.
2. **TLS:** verify certificates, hostnames, and client validation.
3. **Authentication:** invalid, expired, wrong-issuer, or revoked identities must be rejected.
4. **Anonymous access:** verify unauthenticated requests receive no out-of-policy access.
5. **RBAC:** verify expected allow and deny outcomes per user/group/service account.
6. **Privilege escalation:** review `bind`, `escalate`, `impersonate`, `create Pod`, and Secret read paths.
7. **Service accounts:** verify token projection, audience, expiry, and automount policies.
8. **Admission:** test objects violating Pod Security, image allowlists, and mandatory policies.
9. **Webhooks:** verify TLS, timeouts, failure behavior, and service account permissions.
10. **Auditing:** verify sensitive requests appear in logs without leaking Secrets.
11. **etcd:** verify network isolation, encryption, and backup access.
12. **Kubelet:** verify endpoints are unreachable from out-of-design sources.
13. **CRDs/controllers:** verify permissions and custom resource side effects.
14. **Availability:** test throttling, APF, and behavior when webhooks are slow.
15. **Versions/configuration:** check deprecated APIs, flags, and patches.

RBAC audit tools, Kubernetes security benchmarks, or policy scanners can assist. Verify automated findings against actual cluster architecture and version; never treat a passing scan alone as complete proof.

## 22. Handling compromised credentials or APIs

When administrative credentials, service account tokens, or API endpoints are abused, identify affected principals, resources, and actions.

Reference procedure:

1. Identify cluster, endpoint, principal, source IP, user agent, and timestamps.
2. Preserve audit logs, identity provider logs, control-plane logs, and network flows.
3. Revoke or invalidate exposed credentials, certificates, tokens, or kubeconfigs via corresponding mechanisms.
4. Temporarily restrict abused endpoints or permissions.
5. Review modified `RoleBinding`, `ClusterRoleBinding`, service accounts, and admission policies.
6. Search for anomalously created workloads, Pods, Jobs, DaemonSets, Secrets, or CRDs.
7. Inspect nodes, kubelet, etcd, and related extensions.
8. Check image digests and runtime behavior of suspected workloads.
9. Restore configurations from trusted controlled sources and rotate related secrets.
10. Re-verify RBAC, admission, endpoint access, and auditing before resuming normal operations.

Never just delete a suspicious Pod or `RoleBinding` and consider the incident closed. Attackers may have minted new credentials, altered webhooks, modified workloads, or accessed data earlier. Assess full impact scope and follow the incident response process.

## 23. Kubernetes API management metrics

Metrics to track:

- **Percentage of clusters with restricted API endpoints:** by public/private exposure and allowed sources.
- **Percentage of admin identities using SSO/MFA:** measures authentication strength.
- **Count of `cluster-admin` bindings:** broken down by users, groups, and service accounts.
- **Percentage of service accounts with least privilege:** including disabled automount when unneeded.
- **Count of sensitive privileges:** `bind`, `escalate`, `impersonate`, `secrets` `list`/`watch`, `pods/exec`, and `nodes/proxy`.
- **Percentage of namespaces with Pod Security/admission policies:** measures pre-persistence object control.
- **Percentage of workloads using image digests and approved registries:** links to supply chain.
- **Percentage of critical audit events captured:** checks coverage and retention.
- **Percentage of Secrets protected by encryption at rest:** by cluster and key provider.
- **Count of ownerless webhooks or extensions:** tracks extension surface.
- **Time to revoke exposed credentials:** measures response speed.
- **API server latency and throttling:** detects abuse or misbehaving controllers.

Never optimize purely on permission counts or alert counts. Assess effective privileges, escalation paths, audit coverage, availability, and recoverability.

## 24. Common mistakes

- **Assuming a private API server is secure enough:** ignores routes, peerings, VPNs, and workload access.
- **Conflating authentication with authorization:** authenticated users can still hold excessive permissions.
- **Using `cluster-admin` for automation:** widens pipeline or controller blast radius.
- **Granting wildcard verbs/resources:** creates excess rights and hinders auditing.
- **Overlooking `create Pod` permissions:** can enable Secret mounts or privileged service account usage.
- **Letting every Pod mount service account tokens:** increases stealable credentials.
- **Treating base64 as Secret encryption:** contents remain readable once the object is fetched.
- **Not protecting kubeconfigs:** admin credentials leak via files or backups.
- **Not encrypting etcd or backups:** exposes control-plane data.
- **Using fail-open webhooks without risk evaluation:** uninspected objects still get persisted.
- **Enabling admission without testing:** policies can be bypassed or trigger outages.
- **Not auditing Secret reads:** misses credential harvesting activity.
- **Ignoring kubelet and aggregated APIs:** leaves administrative paths outside the main API server.
- **Not reviewing CRDs/controllers:** custom resources can trigger privileged actions.
- **Not patching the control plane:** retains flaws already fixed in newer versions.

## 25. Practical checklist

When designing or reviewing the Kubernetes API, verify:

- [ ] Are API endpoints, DNS, ports, load balancers, and network paths inventoried?
- [ ] Are endpoints open only to required administrative sources and workloads?
- [ ] Are TLS certificates, CAs, hostname validation, and rotation managed?
- [ ] Are authentication modes, OIDC issuers/audiences, and group mappings controlled?
- [ ] Is anonymous authentication intentionally configured and tested?
- [ ] Does RBAC use namespace-scoped `Role`/`RoleBinding` wherever possible?
- [ ] Are wildcard, `cluster-admin`, `bind`, `escalate`, and `impersonate` permissions reviewed?
- [ ] Are `create Pod`, `pods/exec`, `nodes/proxy`, and Secret `get`/`list`/`watch` permissions evaluated?
- [ ] Are dedicated service accounts used for workloads calling the API?
- [ ] Is `automountServiceAccountToken` disabled when workloads do not need tokens?
- [ ] Do projected tokens have appropriate audiences and lifetimes?
- [ ] Are Secrets protected via RBAC, encryption at rest, and rotation procedures?
- [ ] Do admission policies control `privileged`, `hostPath`, images, service accounts, and dangerous configs?
- [ ] Do admission webhooks and aggregated APIs have proper TLS, timeouts, owners, and failure policies?
- [ ] Are kubeconfigs and operator credentials stored, issued, and revoked securely?
- [ ] Are etcd, backups, and encryption keys accessible only to authorized components?
- [ ] Do audit policies capture sensitive operations with logs shipped off-cluster?
- [ ] Are API Priority and Fairness, latency, and throttling monitored?
- [ ] Are kubelet, CRDs, controllers, and extension APIs inventoried alongside access paths?
- [ ] Are Kubernetes versions, deprecated APIs, and security patches managed?
- [ ] Are authentication, authorization, admission, endpoints, and privilege escalation tested?
- [ ] Are credential revocation, audit investigation, and recovery procedures in place for API compromise?

The Kubernetes API is the cluster's control center, so a single over-privileged credential or RBAC permission can impact numerous workloads and datasets. When endpoints are restricted, identities verified, permissions follow least privilege, admission validates objects, service accounts and Secrets are protected, etcd and audit logs are governed, and indirect paths are inventoried, organizations reduce control-plane takeover risk and contain impact when any component is compromised.
