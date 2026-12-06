# Bounding Permissions, Secrets, and Network Connectivity per Integration

An Internal Developer Platform (IDP) connects to Git providers, CI/CD, cloud control planes, Kubernetes, identity providers, artifact registries, observability tools, and ticketing systems. Each connection may read metadata, provision resources, update statuses, issue tokens, or trigger workflows. If all integrations share one credential, one network path, and one overly broad service account, a flaw in a single adapter can become an access path across the entire platform.

This lesson belongs to the **System Integration** chapter, module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**. This module designs an Internal Developer Platform as an internal product enabling developers to create services, provision resources, and deploy via standard golden paths. Consequently, integrations need explicit permission, secret, and network boundaries; platform teams must operate the lifecycle of provisioning, monitoring, revoking, and investigating access.

**Design principle:** each integration has its own identity, least-privilege permissions scoped by action and resource, short-lived credentials wherever possible, centrally managed secrets, network connectivity restricted to required destinations, and full auditability alongside emergency revocation paths. An integration must never pick another integration's tenant, credential, endpoint, or privileges based on payload data.

## 1. Why Does Every Integration Need Its Own Security Boundary?

Suppose a Git adapter only needs to read repository metadata, yet runs with an organization-wide admin token. If that token leaks into logs or the adapter is compromised, an attacker can alter branch protections, add deploy keys, read private repositories, and hijack webhooks. Likewise, a CI callback handler only needs to verify build status, yet runs inside a pod authorized to create cloud resources.

Each integration forms a trust boundary because it defines:
- One verified source system and identity.
- One set of permitted actions.
- One tenant/account/project/resource scope.
- One set of credentials or trust material.
- One network path and egress destination set.
- One owner, lifecycle, and revocation procedure.
- One dataset permitted for reading, writing, or emitting.

| When Shared | Consequence | Boundary Needed |
| --- | --- | --- |
| Single token across all Git organizations | One leaked token exposes multiple tenants | Dedicated credential per installation/account |
| Single cloud role across all workflows | Adapters read/write far too broadly | Scoped roles per workload, environment, and action |
| Single cluster-wide Kubernetes ServiceAccount | Lateral movement across namespaces | Namespace/resource-scoped ServiceAccounts and RBAC |
| Open egress to the entire Internet | SSRF and exfiltration | Egress policies, proxies, and allowlists |
| Secrets in shared env/config | Hard to trace which consumer accessed what | Isolated secret paths, identities, and audits |
| Single webhook endpoint handling all providers | Hard to enforce per-provider trust contracts | Integration bindings and per-provider verifiers |

Physical separation—separate processes, clusters, or networks for every single integration—is not always necessary. What must be separated are identity, authorization, secret access, network policies, and audit contexts; physical isolation follows risk tier and compliance needs.

## 2. Establish an Integration Security Contract Before Granting Access

Every integration should have a stored contract reviewed just like product configuration:

| Field | Contents |
| --- | --- |
| Integration ID | Immutable integration identifier |
| Provider/account | Git org, cloud account, cluster, IdP tenant |
| Owner | Team accountable for operations and review |
| Purpose | Use case and justification for connectivity |
| Inbound actions | Event types, callback endpoints, request origins |
| Outbound actions | Required API methods/resources |
| Resource scope | Repository, project, namespace, account, region |
| Identity | Workload identity, service principal, or credential |
| Secret references | Vault path/key ID—never secret values |
| Network policy | Egress host/port, ingress sources, private endpoints |
| Data classification | Data types read/written and retention |
| Expiry/review | Expiration date, owner review, renewal process |
| Incident contact | Person/team authorized to revoke and respond |

The contract answers three questions: what must the integration do, on which resources, and over which network paths? Whenever use cases or scopes change, review the contract before opening new permissions. Never grant privileges merely because an SDK asks for a broader scope without proven necessity.

## 3. Distinguishing Authentication, Authorization, and Network Reachability

These three layers are independent:

- **Authentication:** establishes who the workload, user, or provider is.
- **Authorization:** defines which actions that identity may run on which resources.
- **Network reachability:** governs whether the workload can open connections to the endpoint.

A pod might reach a cloud API over the network while its token lacks permission to create databases. A service principal might hold the right role while a network policy blocks the endpoint. A validly signed webhook still has no permission to request an owner change.

| Case | Authentication | Authorization | Network |
| --- | --- | --- | --- |
| Valid token, missing role | PASS | DENY | Possibly PASS |
| Right role, expired token | FAIL | Not reached | Possibly PASS |
| Valid identity and role, egress blocked | PASS | PASS | DENY |
| Validly signed webhook, wrong tenant binding | Provider authenticated | Scope DENY | PASS |

Never collapse these failures into a generic "integration unavailable" error. Logs and metrics must separate authentication failures, policy denials, and network failures for proper triage.

## 4. Least Privilege: Scoped by Action, Resource, and Time

Least privilege goes beyond picking a role whose name sounds small. Constrain simultaneously across:
1. **Action:** get/list, create, update, delete, approve, rotate, execute.
2. **Resource:** a specific repository, project, namespace, account, or resource group.
3. **Condition:** environment, tags, owner, branch, network, approval, or time window.
4. **Duration:** suitably short-lived token/role sessions.
5. **Context:** workload identity, tenant binding, and operation ID.

Examples:
- Git catalog sync only needs to read repository, branch, and team metadata.
- CI status adapter only needs to read pipeline run/artifact metadata.
- Provisioner needs to create one resource family in a single account/region with owner tags.
- Deployment controller needs to update workloads inside managed namespaces.
- Identity sync only needs to read group memberships, never reset passwords or manage MFA.

Separate read-only sync from mutation workflows. If one adapter both reads inventory and holds delete rights, a parser bug or sync logic flaw can cause destructive actions. Write/delete privileges belong in separate workloads gated by explicit policy decisions and audits.

## 5. Designing Roles Around Integration Capabilities

Avoid a catch-all `PlatformAdmin` role across integrations. Design small, composable capabilities per use case:

| Capability | Example Permissions | Excluded |
| --- | --- | --- |
| `GitCatalogReader` | Read repo metadata, topics, teams | Pushing code, editing branch protection |
| `GitWebhookManager` | Create/read/rotate webhooks for scoped repos | Organization administration |
| `CIStatusReader` | Read workflow/run/artifact metadata | Rerunning or canceling pipelines |
| `ArtifactReader` | Read manifests, digests, provenance | Publishing/deleting artifacts |
| `CloudProvisioner` | Create approved resource class in account/region | IAM admin, billing admin |
| `ClusterDeployer` | Apply resources inside allowed namespaces | Cluster-admin, reading secrets across all namespaces |
| `IdentityGroupReader` | Read required groups and memberships | Resetting credentials, editing MFA |
| `AuditReader` | Read scoped audit events | Deleting or modifying audits |

Role mappings must match real provider capabilities. If a provider cannot natively enforce narrow scopes, place an intermediate broker/adapter in front to validate scope and restrict API operations before using broader credentials. Document this as residual risk with compensating controls.

## 6. Separating Privileges by Environment and Tenant

Development, staging, and production carry very different blast radii. Never reuse production credentials in dev or staging.

| Dimension | Separation Strategy |
| --- | --- |
| Environment | Dedicated principals/roles, secret paths, endpoints, and policies |
| Tenant | Integration bindings and authorization scopes isolated per tenant |
| Provider account | Explicit role/account mappings |
| Region/cluster | Distinct resource scopes and egress destinations |
| Operation | Separate read, provision, deploy, delete, and rotate capabilities |
| Data sensitivity | Dedicated access policies, retention, and audits |

A tenant ID in a request or webhook is untrusted input. The server must resolve the tenant from the authenticated principal and integration registry, then validate resource bindings. Never interpolate client-declared tenant strings into secret path names or cloud role ARNs.

For shared multi-tenant integrations, the adapter holds one provider installation identity, yet every request must still enforce tenant-resource mappings. Never let Tenant A guess Tenant B's repository/resource ID and access it through the shared integration.

## 7. Workload Identity: Prefer Native Workload Identities

Workload identity lets services prove who they are to clouds, vaults, or providers without baking static client secrets into images.

Common mechanisms:
- Short-lived, audience-bound Kubernetes ServiceAccount tokens.
- Cloud workload identity federation built on OIDC issuer/subject claims.
- Runtime-bound cloud instance/task identities.
- SPIFFE/SPIRE workload identities and X.509 SVIDs.
- OAuth 2.0 client credentials when providers mandate confidential clients.
- Managed identities/service principals with platform-managed rotation.

Bind identities tightly to specific workloads, namespaces, service accounts, deployments, and environments. Never share one identity across all pods merely for setup convenience.

## 8. Federation and Token Exchange

With workload federation, an IDP workload obtains a token from an internal identity provider and exchanges it for a cloud/provider token with restricted audience and scope.

~~~mermaid
sequenceDiagram
    participant W as IDP workload
    participant O as Internal OIDC issuer
    participant STS as Cloud STS / token exchange
    participant API as Provider API

    W->>O: Request short-lived workload token
    O-->>W: Signed token (subject, audience, expiry)
    W->>STS: Exchange token for scoped role session
    STS-->>W: Short-lived provider token
    W->>API: Authorized API call
    API-->>W: Response
~~~

Claims to validate:
- `iss`: trusted issuer.
- `sub`: exact workload/service account subject.
- `aud`: exact token exchange/provider audience.
- `exp, nbf, iat`: validity windows and clock skew.
- `azp`/client identity if used by the protocol.
- Namespace, cluster, environment, or workload attributes per trust policy.

Never accept a token solely because its signature verifies. Trust policies must bind specific issuers, subjects, and audiences. A token issued with an audience for Vault must never be accepted directly by a cloud API.

## 9. Token Audience, TTL, and Scope

Short-lived tokens shrink exposure windows if leaked, yet overly short TTLs risk failures when providers slow down or workflows take longer. Tune TTLs to operations and provider contracts.

- Tokens targeting an API must carry that specific API's audience.
- Scopes cover only necessary actions.
- Access tokens remain short-lived; refresh tokens, if used, require tight protection and rotation/revocation.
- Never use ID tokens as access tokens unless explicitly specified by protocol.
- Never pass tokens in query strings or URLs.
- Never persist tokens inside database operation records or event payloads.
- Never log `Authorization` headers.
- Never cache tokens past expiry or across tenant/environment boundaries.

For long-running workflows, workers fetch fresh tokens when needed rather than storing long-lived access tokens inside job queues. Operation records store identity references and credential references only—never secret values.

## 10. Secret Managers: Controlled Secret Storage

Static credentials persist where providers do not yet support federation. Store secrets in a secret manager/KMS-backed vault; keep them out of:
- Source code, repositories, Docker images, or build artifacts.
- Repo YAML/JSON files, plaintext ConfigMaps, or Helm values.
- CI logs, shell history, crash dumps, or tracing baggage.
- Tickets, chats, screenshots, or sample payloads.
- Environment dumps or debug endpoints.

Every secret needs metadata:
- Secret ID/path and integration owner.
- Provider/account/environment scope.
- Credential type, key ID/version, and `createdAt`.
- Expiry/rotation deadlines.
- Consumers/identities authorized to read.
- `lastAccessed`/`lastRotated`/`revokedAt`.
- Incident reference if emergency-revoked.

Secret paths alone are not authorization boundaries; vault policies must authenticate workload identities and enforce read permissions. Never allow every integration pod to read the entire secret tree.

## 11. Dynamic Credentials and Credential Brokers

Where providers support them, issue dynamic credentials per request:
- Workload authenticates using a short-lived identity.
- Credential broker checks integration bindings, tenant, action, and resource scope.
- Broker requests a scoped token/role session from provider STS.
- Returns the short-lived credential or executes the API call on the workload's behalf.
- Audits the request, policy decision, token metadata, and operation ID.
- Credentials expire naturally or are revoked when needed.

A broker may hold higher-privilege root credentials to mint narrowly scoped sessions. Consequently, the broker is a security-critical service requiring isolation, hardening, rate limiting, auditing, high availability, and policy review. Never turn a broker into an arbitrary request-signing endpoint that skips resource/action validation.

## 12. Secret Rotation and Expiry

Rotation must run as a stateful workflow, not just swapping a string in a vault.

~~~text
ACTIVE_OLD
   |
   v
CREATE_NEW -> DISTRIBUTE_NEW -> VERIFY_NEW_USAGE
   |                         |
   |                         v
   +--------------------> REVOKE_OLD
                             |
                             v
                         CONFIRMED
~~~

Steps:
1. Provision new credential at the provider.
2. Store new version in the secret manager.
3. Roll consumers onto the new version or enable dual-version overlap.
4. Verify API calls succeed using the new credential.
5. Monitor traffic to confirm zero consumers still use the old credential.
6. Revoke the old credential at the provider.
7. Verify the old credential is rejected.
8. Update rotation timestamps and audits.

Configure alerts well ahead of expiration. If a provider disallows overlap, plan coordinated cutovers with rollbacks. Rollbacks must never restore a credential confirmed compromised.

## 13. Revocation and Handling Compromised Secrets

When a credential leaks:
1. Identify secret version, integration, tenant, provider account, and consumers.
2. Revoke/disable the credential at the provider or identity issuer.
3. Disable the workload or policy binding if needed to halt new tokens.
4. Purge secrets from caches/runtimes where possible; restart workloads holding secrets in memory.
5. Inspect audit logs, unusual API calls, resource changes, and data access.
6. Rotate related credentials and check whether the leaked credential was reused elsewhere.
7. Reconcile provider state to spot unauthorized resources or permission grants.
8. Restore the integration with a fresh identity and least privilege, verifying operation.
9. Document incident timeline, blast radius, and lessons learned.

Never delete a secret from Vault and assume the incident is over. The credential may remain active at the provider, in pod memory, in logs, or in caches. Revoke at the authority and verify rejection.

## 14. Secret Access Requires Policies and Audits

Vault policies should bind:
- Specific workload identity/subject.
- Specific secret path.
- Necessary read/list/renew permissions only.
- Environment and tenant scope.
- TTL/lease and max renewal bounds.
- Network identity or namespace where supported.

Avoid granting list rights over the entire vault if a workload only reads one secret path. Never let an app write secrets into another integration's path. Audit events must capture principal, secret reference/version, action, decision, timestamp, and request/correlation ID—never secret values.

## 15. Network Segmentation: Separating Ingress, Egress, and Control Plane

An IDP typically separates workload tiers:
- Webhook ingress: receives and verifies notifications, writes inbox.
- Sync workers: read Git/CI/identity APIs.
- Provisioners: call cloud APIs to create resources.
- Deployers: access Kubernetes APIs or deployment controllers.
- Credential brokers: issue tokens/role sessions.
- Portal/API: serves developer requests.
- Reconciliation workers: read inventories and compare projections.

Not every workload needs network paths to every endpoint. Segment network zones or policies by function; ingress does not need connectivity to production databases or cloud management APIs if it only writes the inbox. Provisioners need no access to webhook ingress. Portals should never directly hold cloud admin credentials.

~~~mermaid
flowchart LR
    EXT["External providers"] --> EDGE["Ingress gateway"]
    EDGE --> WH["Webhook verifier"]
    WH --> INBOX[("Inbox store")]
    SYNC["Sync workers"] -->|approved egress| PROXY["Egress gateway"]
    PROV["Provisioner"] -->|scoped egress| PROXY
    DEP["Deployer"] -->|private API path| KAPI["Kubernetes API"]
    PROXY --> EXT
    INBOX --> WORK["Async workers"]
    WORK --> DB[("IDP data stores")]
    BROKER["Credential broker"] --> VAULT["Secret manager / STS"]
    SYNC --> BROKER
    PROV --> BROKER
~~~

Network diagrams must show trust boundaries, credential paths, data paths, and admin paths. Private subnets alone are insufficient if security groups or network policies stay wide open.

## 16. Egress Allowlists and Destination Controls

Outbound connections pose major risks because integrations call APIs outside the cluster. Egress policies should govern:
- Allowed FQDNs/hostnames or private endpoints.
- Ports and protocols (typically HTTPS).
- DNS resolvers and how DNS changes are handled.
- Redirect policies and post-redirect destinations.
- Proxy identity and TLS verification.
- Response sizes, timeouts, and connection limits.
- Region/account-dependent provider API hostnames.
- Certificate pinning only when lifecycle/rotation and provider support are clear.

IP-only allowlists break frequently with CDNs and dynamic IPs; hostname-only allowlists fail if attackers control DNS/redirects or proxies skip actual destination checks. Use egress gateways/proxies enforcing DNS resolution, destination checks, and logging.

Never let integrations set arbitrary base URLs from requests. Endpoints must come from admin-reviewed integration registries/configs.

## 17. Preventing SSRF and DNS Rebinding

If payloads or developer inputs contain URLs, workers could be tricked into calling:
- Loopback/localhost.
- Link-local or cloud metadata services.
- Private networks/internal admin endpoints.
- Kubernetes APIs or service discovery endpoints.
- Hosts resolving via DNS to internal IPs.
- Public hosts redirecting to private IPs.

Countermeasures:
1. Prefer provider IDs/immutable resource IDs over payload-supplied URLs.
2. Resolve endpoints from trusted integration registries.
3. Parse URLs with standard libraries; allow only approved schemes/hosts/ports.
4. Resolve DNS and check every A/AAAA result against policy.
5. Block loopback, link-local, multicast, metadata, and private ranges unless explicitly configured for private endpoints.
6. Re-validate destinations across redirects; disable redirects by default or restrict to same-origin.
7. Never forward `Authorization` headers across differing origins.
8. Enforce network egress policies as defense-in-depth.
9. Cap response sizes, timeouts, and content types.

DNS rebinding allows a valid hostname to switch IPs over time. Proxies should resolve and connect using the same validated result, rather than validating DNS once and letting the HTTP client re-resolve later.

## 18. Ingress Controls for Webhooks and Callbacks

Ingress needs a dedicated, tightly bounded path:
- Public edge exposes only required endpoints.
- Clear TLS termination and certificate lifecycles.
- Request body size, header size, timeout, and connection caps.
- Provider signature/mTLS/OAuth validation per contract.
- Per-integration/source rate limits.
- WAF/API gateway rules tuned for webhook payloads.
- No direct ingress access to cloud admin APIs.
- Durable inbox persistence prior to ACK.
- Separate callback paths per integration or hard-to-guess binding IDs paired with cryptographic verification.

Never treat IP allowlists as authentication. Providers change IPs or use shared infrastructure. IP allowlists are supplemental only; sender identity/signatures and tenant bindings must still be verified.

## 19. TLS, mTLS, and Certificate Lifecycles

TLS ensures confidentiality/integrity in transit and authenticates server certificates. mTLS adds client certificates to authenticate peer clients. For integrations:
- Enforce organizational baseline TLS versions/ciphers.
- Verify hostnames and certificate chains.
- Never disable certificate validation to bypass connection errors.
- Maintain private CA/trust bundles with rotation plans if required by providers.
- Map client certificate identities to integration IDs.
- Monitor certificate expiry and renew ahead of deadlines.
- Revoke certificates on compromise or integration decommissioning.
- If TLS terminates at a proxy, protect forwarded identity headers from proxy to backend and trust only authenticated proxies.

mTLS does not replace authorization. A valid client certificate authenticates only the peer; the API still authorizes scopes, actions, and resources.

## 20. Kubernetes: ServiceAccounts, RBAC, and NetworkPolicies

In Kubernetes, every integration workload should run with its own ServiceAccount:
- Disable automounting service account tokens if the workload doesn't call the Kubernetes API.
- Where needed, use projected tokens with strict audience and expiry.
- Restrict `Role`/`RoleBinding` to specific namespaces, verbs, and resources.
- Never grant `cluster-admin` `ClusterRoleBinding`s to adapters.
- Never mount unrelated Kubernetes Secrets.
- Apply `NetworkPolicy`/CNI policies restricting ingress/egress.
- Run non-root, read-only root filesystems, and drop Linux capabilities per baseline.
- Separate namespaces by trust tier when stronger isolation is needed.

Example `Role` permitting only reading Deployments and Pods in namespace `team-a`:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: deployment-observer
  namespace: team-a
rules:
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
~~~

Read-only example. Deployers need write verbs, yet only on the exact resources/actions required by workflows. Never grant observers Secret read access merely to inspect environment variables.

## 21. Cloud IAM: Scoped Role Assumption per Workload

Cloud integrations should use workload federation/STS for short-lived role assumption. Trust policies bind issuer, subject, audience, and environment. Permission policies restrict actions, resources, and conditions.

Capability examples:
- Catalog sync: read-only list/describe within account/region.
- Provisioner: create/update one resource family with required tags and approved network profiles.
- Deletion worker: delete only IDP-managed resources carrying ownership tags and approvals.
- Audit collector: read audit streams; cannot modify IAM.
- Runtime deployer: update target workloads; cannot create new IAM roles.

Avoid wildcards on resources/actions unless mandated by the provider API. When APIs force wildcards for certain actions, document which actions, why, and compensating controls (conditions, permission boundaries, isolated accounts, brokers).

## 22. Git and CI Integrations: Narrow Token Scopes

Git providers:
- Prefer Git App/installation tokens or workload federation over long-lived personal access tokens.
- Separate read metadata, webhook management, and repository write capabilities.
- Install apps only onto managed organizations/repositories.
- Never request contents write if only syncing the catalog.
- Rotate webhook secrets/private keys regularly.
- Audit installation grants and repository selections.

CI providers:
- Use dedicated service principals/workload identities per adapter.
- Read-only status integrations must not rerun/cancel pipelines.
- Production deploy pipelines enforce environment approvals and scoped deployment identities.
- Never let untrusted fork/PR jobs access production secrets.
- Mask secrets in logs without treating masking as a substitute for never printing secrets.
- Pin action/plugin dependencies and restrict default job token permissions.

## 23. Identity Provider and Directory Integrations

Directory sync typically needs read access to users/groups/memberships. It must never hold rights to:
- Reset passwords or MFA.
- Disable users outside approved workflows.
- Create admin groups.
- Edit federation/trust configurations.
- Read sensitive attributes unnecessary for the catalog.

Fetch only attributes needed for team/owner mapping and access policies. Store source object IDs, last sync times, and authoritative sources; avoid using emails as immutable identities since emails change or get reused.

If the IDP must create groups/roles, separate that into an approved command workflow with its own identity distinct from the read-only sync adapter.

## 24. Data Minimization and Secret/Data Handling

Not all metadata is secret, yet many payloads hold PII, internal hostnames, repository URLs, artifact locations, or security findings. Enforce:
- Persist only fields required for catalog/workflows.
- Redact tokens, passwords, private keys, authorization headers, and secret-like values.
- Encrypt at rest and TLS in transit.
- Restrict read access to raw payloads/audits.
- Enforce retention limits and deletion policies.
- Never place secrets in events, trace baggage, metric labels, or error messages.
- Pass secure references to secret managers instead of serializing credentials.
- Control exports/downloads and backup access.

Masking curbs accidental display; it is not secure storage. Raw webhooks require dedicated retention and access policies.

## 25. Audits, Access Reviews, and Ownership

Every integration needs a clear owner and permission review cadence:
- Owner team owns business purpose and provider relationship.
- Platform security reviews roles, scopes, and network policies.
- Service owners confirm resource mappings/tenant scopes.
- Operations monitors health, expiration, and failures.
- Reviewers periodically re-certify that permissions remain necessary.

Audits must record which principal/identity accessed a credential reference, assumed a role, invoked which API action, on which resource scope, with what policy decision, and which operation/correlation ID—never credential values.

Trigger access reviews on use-case changes, team ownership transfers, incidents, and periodic schedules. When retiring an integration, decommission provider app installations, OAuth clients, role trusts, secrets, certificates, DNS/endpoints, firewall rules, webhook subscriptions, and stored data per retention policy.

## 26. Break-Glass and Elevated Access

Some incidents require elevated privileges, yet break-glass access must never turn into standing credentials.

Procedure:
1. Authorized responder opens an incident/change ticket with reason and scope.
2. Independent approver confirms if conditions permit.
3. Grant a short-lived role with MFA/strong auth and session recording where available.
4. Scope strictly by account/resource/action with a short TTL.
5. Alert when the session begins and ends.
6. Revoke immediately upon completion or expiry.
7. Audit all API actions afterward and verify zero lingering privileges remain.

If an emergency forces self-approval, mandate independent post-hoc review with written justification. Never share break-glass passwords in chat or save them inside runbooks.

## 27. Network Egress Proxies and Credential Brokers

Egress proxies and credential brokers solve two separate problems:
- Proxies enforce *where* workloads can connect.
- Credential brokers enforce *which* identity/credential a workload may use and with *what* scope.

Combine them to enforce policy end-to-end:
1. Workload authenticates to broker.
2. Broker verifies identity, integration contract, and action.
3. Broker issues a short-lived token or signs a bounded request.
4. Workload sends request through egress proxy.
5. Proxy enforces destination, DNS, TLS, and request metadata.
6. Audit links identity, destination, operation, and provider response.

Never let proxies mint cloud privileges or let brokers allow arbitrary URLs. Both layers keep distinct policy boundaries and audits.

## 28. Decommissioning Integrations Safely

When retiring an integration:
1. Stop accepting new requests or disable subscriptions.
2. Drain inboxes/queues and resolve/cancel pending operations.
3. Revoke provider tokens, app installations, client secrets, role trusts, and certificates.
4. Remove vault access policies and secret versions per retention/incident rules.
5. Remove unneeded egress allowlists, private endpoints, DNS records, and firewall rules.
6. Delete dedicated ServiceAccount/RBAC/NetworkPolicy bindings.
7. Archive audits and mapping metadata per retention.
8. Verify old credentials fail when tested.
9. Mark the integration `DECOMMISSIONED` with owner sign-off.

Never delete data before checking whether active workflows or resources still need reconciliation. Decommissioning must clean up both privileges and network paths, not just scale down a pod.

## 29. Runbook: Integration Suddenly Hits 401/403

1. Identify integration ID, workload identity, provider account, and request ID.
2. Distinguish expired/invalid token (401) from permission/scope denial (403) per provider contract.
3. Check issuer, subject, audience, expiry, clock skew, and federation trust policies.
4. Check role bindings, resource scopes, environment, and tenant mappings.
5. Check recent secret/certificate rotations or provider grant changes.
6. Never widen roles globally just to "make it work."
7. If needed, grant a minimal test permission in a sandbox scope and revoke right after checking.
8. Update the integration contract and audit the decision.
9. Check whether pending operations need retries/reconciliation.

## 30. Runbook: Suspected Credential or Network Compromise

1. Identify credential version, principal, workload, provider account, and suspected timeframe.
2. Revoke the credential/trust binding at the provider; disable workloads if necessary.
3. Block egress to abused endpoints and isolate the integration scope.
4. Inspect audit logs, DNS/proxy logs, cloud API calls, resource creations, and data access.
5. Search logs, traces, artifacts, crash dumps, and backups for leaked tokens/secrets.
6. Rotate related credentials and check for reuse.
7. Reconcile altered resources/policies; roll back under change control.
8. Restore the integration using a fresh identity and least privilege.
9. Test access-denied behavior for old credentials and non-allowlisted endpoints.
10. Write an incident report and strengthen detections.

## 31. Threat Model: Common Abuse Paths

| Threat | Attack Vector | Control |
| --- | --- | --- |
| Credential theft | Logs, images, repos, env dumps | Vault, workload identity, redaction, short TTLs |
| Confused deputy | Payloads trick workers into calling arbitrary URLs/resources | Server-side bindings, brokers, destination allowlists |
| Cross-tenant access | Swapping tenant/resource IDs in requests | Tenant bindings and resource authorization |
| Lateral movement | Compromised pod accesses sibling services | NetworkPolicies, dedicated identities, namespace isolation |
| Privilege escalation | Wildcard roles or shared service accounts | Least privilege, scoped roles, access reviews |
| Secret exfiltration | Egress to attacker hosts | Egress proxies, DNS controls, data minimization |
| Token replay | Stolen token reused elsewhere | Short TTLs, audiences, sender constraints where supported |
| Supply-chain compromise | Malicious dependencies/actions | Pin versions, provenance, restricted job tokens |
| Admin path abuse | Integration calls metadata/admin endpoints | Egress segmentation, SSRF controls |
| Persistence | Unauthorized webhook/app grants or role trusts added | Audits, drift detection, periodic policy reviews |

Anchor threat models to real use cases and provider capabilities; not every integration needs identical controls, yet every exception needs an owner and expiration date.

## 32. Permission, Secret, and Network Test Matrix

| Test | Expected Outcome |
| --- | --- |
| Git reader calls contents write | 403/denied |
| CI status reader reruns pipeline | Denied |
| Tenant A supplies Tenant B resource ID | Denied and audited |
| Dev workload attempts production role assumption | Federation trust rejects |
| Token carries wrong audience | Rejected |
| Expired token | Rejected; worker fetches fresh token per flow |
| Workload reads another integration's secret path | Vault denies |
| Post-rotation consumer still uses old version | Alert/rotation gate detects |
| Old credential after revocation | Provider rejects |
| Egress to non-allowlisted host | Network denies |
| URL resolves to metadata IP | Blocked |
| Redirect from public host to private IP | Blocked |
| DNS answer shifts to private address | Blocked by egress policy |
| TLS certificate hostname mismatch | Connection fails |
| Expired mTLS client certificate | Handshake fails |
| Observer pod reads namespace Secrets | RBAC denies |
| Webhook ingress calls cloud admin API | Network denies |
| Provisioner calls webhook ingress admin route | Network denies |
| 403 during full reconciliation | Scope `UNKNOWN/PARTIAL`; zero resource deletions |
| Expired break-glass session | Role/session revoked |
| Decommissioned integration | Tokens, roles, secrets, and network paths unusable |

Test both positive and negative paths. Confirming an integration works does not prove it is properly bounded; verify out-of-scope actions, resources, and destinations are genuinely denied.

## 33. Scenario Exercises

### Exercise 1 — One Token Shared by Git Catalog and Deployment

Catalog sync only reads metadata, yet its token holds code push and webhook admin rights. How should permissions be split?

**Hint:** separate `GitCatalogReader` and webhook management; deployment identities belong to CI/deployers. Split app installations, token scopes, and secret paths by capability.

### Exercise 2 — Workload Calling Cloud APIs

A provisioner uses static access keys in environment variables. What can replace them?

**Hint:** short-lived workload identity federation/STS role sessions, trust policies pinned to subject/audience, and resource-scoped permissions. If unsupported, store keys in Vault with verified rotation.

### Exercise 3 — Webhook Contains Callback URL

A payload asks a worker to fetch a URL to download an artifact; the URL could point to a metadata endpoint.

**Hint:** never trust payload URLs. Use artifact IDs/digests and registry endpoints; egress proxies validate DNS, IPs, redirects, TLS, and response limits.

### Exercise 4 — Tampered Tenant ID

A Tenant A caller sends a request specifying Tenant B while hitting a shared integration.

**Hint:** resolve tenant from authenticated principal/integration bindings; validate resource mappings server-side rather than trusting request body fields.

### Exercise 5 — Secret Rotation Disrupts Workflows

A provider permits only one active client secret at a time.

**Hint:** coordinate cutover windows, update Vault, run test operations to verify health, monitor traffic, revoke old secrets per provider semantics, and prepare safe rollbacks.

### Exercise 6 — Compromised Pod

An attacker obtains a shell inside a webhook ingress pod. How is blast radius contained?

**Hint:** ingress holds zero cloud credentials, minimal ServiceAccount, egress limited to inbox/verification dependencies, read-only root filesystem, non-root, NetworkPolicies, and audits.

### Exercise 7 — mTLS Enabled Yet API Called Out of Scope

Integration A's valid certificate is used to query Integration B's resources.

**Hint:** map certificate identity to Integration A and authorize actions/resources; mTLS handles authentication only, not authorization.

### Exercise 8 — Full Scans Exhaust Quotas

Background reconciliation drains provider quotas, causing foreground deploys to hit 429s.

**Hint:** global quotas, reserved foreground capacity, tenant fairness, scan budgets, adaptive concurrency, and backpressure.

### Exercise 9 — Decommissioning a Provider App

An integration is retired, yet its app installation, OAuth client, and egress rules remain active.

**Hint:** revoke grants/role trusts/secrets/certificates, disable subscriptions, drain jobs, remove network policies, and verify old credentials fail.

### Exercise 10 — Lingering Break-Glass Access

An incident role was granted for 24 hours even though remediation took 15 minutes.

**Hint:** issue short-TTL JIT roles scoped by resource/action with approval, alerts, and post-hoc audits; revoke immediately upon completion.

## 34. Integration Hardening Checklist

1. Maintain an integration ID, owner, purpose, and reviewed security contract.
2. Assign distinct identities per workload/capability/environment as appropriate.
3. Prefer workload federation/managed identities over static secrets where supported.
4. Bind trust policies strictly by issuer, subject, audience, and environment.
5. Constrain roles by action, resource, condition, and duration.
6. Separate read-only sync from provision/deploy/delete mutations.
7. Resolve tenant/account/project/resource scopes server-side.
8. Never trust client-declared tenants, endpoints, secret references, or role names.
9. Enforce accurate token audiences, short TTLs, and exclusion from logs/queues/URLs.
10. Store static secrets in vaults with isolated access policies and expiry/owner metadata.
11. Run rotation overlaps/cutovers, verify new usage, and revoke old credentials.
12. Maintain emergency revocation flows and verify old credentials fail.
13. Enforce appropriate network policies across ingress, sync, provisioner, deployer, and broker tiers.
14. Allowlist egress destinations/ports/protocols and validate DNS/redirects.
15. Guard against SSRF, DNS rebinding, metadata endpoints, and credential forwarding.
16. Enforce TLS hostname verification; manage mTLS/certificate lifecycles where required.
17. Avoid over-privileged Kubernetes ServiceAccounts/RBAC/NetworkPolicies.
18. Avoid arbitrary wildcards in Cloud IAM trust and permission policies.
19. Limit Git/CI/IdP grants strictly to required capabilities.
20. Enforce data minimization, encryption, redaction, and retention policies.
21. Audit principal, action, resource, decision, and operation references.
22. Run access reviews, owner renewals, and expiration alerts.
23. Enforce scoped JIT break-glass access with short TTLs, approvals/alerts, and post-hoc audits.
24. Decommission credentials, trusts, subscriptions, roles, and network paths together.
25. Maintain runbooks for 401/403s, secret compromises, and network compromises.
26. Write negative tests for out-of-scope actions, tenants, secret paths, endpoints, and environments.
27. Monitor drift across roles, secret policies, network rules, and provider grants.

## Key Takeaways

**Every integration is an independent permission and connectivity boundary.** Identity authenticates the workload; authorization restricts actions and resources; secret managers guard credentials; short-lived tokens and federation limit leak impact; network segmentation and egress policies constrain reachable destinations; audits, access reviews, revocations, and decommissioning keep those privileges governed throughout their lifecycle.

For an Internal Developer Platform, **define integration contracts → assign dedicated workload identities → bound roles by action/resource/tenant → fetch short-lived credentials from brokers/vaults → open only necessary network paths → audit and detect drift → review/rotate/revoke by lifecycle**. That lets Git, CI, cloud, Kubernetes, and identity integrations power self-service without turning a single connection into platform-wide access.
