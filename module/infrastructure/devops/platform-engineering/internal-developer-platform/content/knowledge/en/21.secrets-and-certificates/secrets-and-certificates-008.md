# Revoking Credentials When a Service or Environment Is Deleted

## 1. Deleting a Service Must End Its Identities and Access

In **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, an **Internal Developer Platform (IDP)** helps developers self-create services, provision resources, and deploy along standardized paths (*golden paths*). The service catalog tracks owners and dependencies; software templates standardize configurations; the self-service API orchestrates provisioning, secret bindings, certificates, and runtime identities. When a service or environment is retired, the platform must terminate every access grant and identity issued across that lifecycle.

An **orders-api** service may have accumulated database credentials, partner API keys, workload identities, mTLS certificates, secret read permissions, KMS key access, CI deploy tokens, and cloud resource permissions. Merely deleting its Deployment or repository leaves those credentials alive. Legacy jobs, backups, or developer machines can keep using credentials long after the service was supposedly deleted.

**Safe decommissioning** is the controlled retirement of a service/environment: discovering dependencies, draining traffic, revoking identities and credentials, closing leases/sessions, deleting or retaining resources per policy, updating inventory/catalog, and preserving evidence. The goal is guaranteeing **no principal or consumer retains unintended access**, without destroying data required for operational, legal, or audit obligations.

Deleting one service does not mean deleting every shared resource. A database, CA, KMS key, service account, or API credential may serve multiple services. Before revoking or deleting, verify **actual ownership and dependencies** to avoid breaking active workloads.

### Learning Objectives

After this lesson, learners can:

1. Distinguish service deletion, environment teardown, deprovisioning, credential revocation, and data retention.
2. Inventory dependent identities, secrets, certificates, keys, leases, tokens, and consumers.
3. Order teardown phases to safely halt traffic, workloads, credentials, and resources.
4. Revoke database accounts, API keys, cloud access, workload identities, certificates, and KMS permissions.
5. Separate private credentials from shared credentials to avoid accidental revocation.
6. Handle scheduled jobs, CI/CD, backups, DR, external partners, and unowned consumers.
7. Automate decommissioning with state machines, idempotency, reconciliation, and approvals.
8. Retain tombstone/audit evidence, honor data retention, and prove access is denied.

## 2. Distinguishing Concepts When Retiring a Service

Operations casually lumped under "delete" carry very different meanings and impacts.

| Concept | Meaning | Example |
| --- | --- | --- |
| **Disable** | Temporarily block an identity or resource | Disable deploy pipeline during investigation |
| **Revoke** | Invalidate a credential/token/certificate | Revoke API token or certificate |
| **Deprovision** | Reclaim provisioned infrastructure | Delete database instance or cloud resource |
| **Decommission** | End-to-end controlled service/environment shutdown | Drain traffic, revoke identities, deprovision, store audits |
| **Delete** | Remove an object/record per system semantics | Delete repository or catalog entry |
| **Retire** | Mark asset inactive while preserving metadata/artifacts per policy | Retire certificate version |
| **Archive** | Move data to low-access retention storage | Archive audit records |
| **Transfer ownership** | Hand over accountability and management to a new owner | Reassign service to another team |

A service may be disabled first, transfer ownership, archive data, and only later decommission. Simply deleting a catalog entry leaves off-catalog credentials active.

### 2.1. Service Deletion vs. Environment Teardown

- **Service deletion:** the service no longer exists in any environment, or was replaced. All service identities, credentials, resources, domains, and consumers must be handled.
- **Environment deletion:** only one environment (preview, staging, production) ends; the service continues in other environments.
- **Deployment deletion:** one version/replica is replaced while the service and identities persist.
- **Repository deletion:** source control project is deleted or archived; runtime credentials and cloud resources may still live on.
- **Team/owner deletion:** accountability shifts; never automatically means deleting the service.

The IDP must capture scope unambiguously so deleting staging never revokes production identities.

### 2.2. Decommissioning Is Not Incident Response

Routine decommissioning drains traffic and migrates consumers on schedule. When credentials are compromised, containment comes first—even before discovering every dependency. Both flows share inventory and automation yet differ in order, approvals, and downtime tolerance.

### 2.3. Deleting a Service Does Not Mean Deleting Audits

Even after a service shuts down, retain:

- Who created, changed, and deleted the service.
- Which principals ever held access.
- Which credentials/certificates were issued and revoked.
- Policy/approval and change references.
- Decommission timestamps and verification evidence.
- Data retention/legal holds and accountable owners.

Audits/tombstones must never store plaintext secrets. Retain metadata and verifiable proof—never stash credentials "just in case."

## 3. Defining Scope and Request Authorization

A decommissioning request must pin down the exact target and blast radius before executing destructive or revoking actions.

### 3.1. Required Information

- Stable service ID or environment ID.
- Current owner and requester.
- Affected environment/account/cluster/region.
- Reason and change/incident reference.
- Target retirement window.
- Consumer, domain, database, and partner impacts.
- Archive/retention/legal hold requirements.
- Approvers matching criticality tier.
- Owner and operations contacts during transition.

Never use display names as sole identifiers. Display names can collide or change; stable IDs and environment scopes prevent deleting the wrong target.

### 3.2. Requester Authorization

The self-service API must verify:

- Requester is an owner or authorized principal.
- Service/environment falls within their managed scope.
- Requester holds decommissioning permission per policy and criticality.
- Required approvals are complete.
- Request does not conflict with active incidents, legal holds, or change freezes.
- Resources map to the right tenant/account/region.

Never accept a request just because the caller knows a service ID. Never let callers pass arbitrary lists of secret IDs to revoke.

### 3.3. Risk-Tiered Approvals

| Target | Approvals Typically Considered |
| --- | --- |
| Personal preview environment | Owner or TTL automation |
| Staging service with dedicated resources | Service owner and platform policy |
| Production service | Service owner, app owner, and operations/change approver |
| Shared database/identity/KMS key | All affected resource owners plus platform/security |
| CA/trust anchor/signing root | PKI/security authority with dual control |
| Legal hold / data archive | Data owner, compliance/legal per policy |
| Emergency compromise | Incident commander / security authority via break-glass |

Reference matrix only; organizations tune to their risk model. A minor production service can still use a shared credential with wide blast radius.

### 3.4. Never Delete Ambiguous Requests

If owners, dependencies, environments, or retention obligations are unclear, transition the request to `needs_review` or `blocked`. Never guess from folder names, repo names, or display names. Assign a temporary owner to investigate with a deadline.

## 4. Inventorying Before Revocation

Safe revocation is impossible without knowing what the service received and who still uses it. Decommissioning builds a **dependency graph** across services, identities, credentials, resources, consumers, and owners.

### 4.1. Asset Categories to Discover

| Category | Examples |
| --- | --- |
| Workload identities | Kubernetes ServiceAccounts, cloud workload identities, SPIFFE IDs |
| User/service accounts | Database logins, provider service principals, robot accounts |
| Static secrets | Passwords, API keys, webhook secrets, SSH keys |
| Tokens and sessions | Access tokens, refresh tokens, sessions, OAuth grants |
| Certificates and keys | TLS/mTLS certificates, private keys, signing/encryption keys |
| Dynamic credentials | Database leases, cloud sessions, short-lived tokens |
| Secret bindings | Bindings to secret managers, KMS, certificate stores |
| IAM permissions | Role bindings, policy attachments, trust policies, group memberships |
| CI/CD identities | Deploy keys, runner tokens, OIDC trusts, environment secrets |
| Network identities | DNS, IP allowlists, firewall rules, mTLS peer mappings |
| Data/resources | Databases, buckets, queues, topics, volumes, snapshots |
| External integrations | Partner accounts, webhooks, SaaS apps, API consumers |

### 4.2. Discovery Data Sources

The IDP can aggregate from:

- Service catalog and resource bindings.
- Secret manager access/audit logs.
- Cloud IAM, KMS/HSM, and certificate manager inventories.
- Kubernetes workloads, RBAC, Secrets, ingress, and service meshes.
- CI/CD projects, runners, variables, and deploy environments.
- Database users, grants, connection audits, and scheduled jobs.
- DNS, gateways, load balancers, firewalls, and network policies.
- Cloud resources, tags, owner labels, and billing metadata.
- Partner integration records and contract owners.
- Backups, archives, and disaster recovery inventories.

No single source is complete. Manifests miss off-cluster jobs; audit logs miss dormant consumers; catalogs go stale. Cross-check multiple sources and record confidence.

### 4.3. Consumer Inventory

For each credential/binding, capture:

- Credential/binding reference.
- Principal or provider account.
- Consumer service/job/instance.
- Environment, region, and resource scope.
- Owner and criticality.
- Delivery mode and refresh behavior.
- Last seen / last successful use.
- Revocation mechanism.
- Shared vs. dedicated status.
- Retention/backup dependencies.
- Current state and evidence source.

Never place secret values in inventory. Version references, principal IDs, key handles, or certificate serials suffice under access control.

### 4.4. Separate Shared Resources from Dedicated Resources

Suppose a database cluster serves `orders-api`, `billing-api`, and `reporting`. Deleting `orders-api` must not drop the cluster or revoke a shared database admin identity. Instead:

1. Identify principals/bindings dedicated to `orders-api`.
2. Verify whether other services use those principals.
3. Revoke dedicated bindings and drop dedicated grants.
4. Deprovision shared resources only when every owner confirms.
5. Record remaining dependencies and continuing owners.

If a credential cannot be safely split while shared, issue dedicated credentials for surviving consumers before revoking the shared one.

## 5. Safe Decommissioning Sequence

Decommissioning must follow dependency order. Deleting the secret store before workloads stop breaks cleanup jobs. Revoking identities before draining traffic drops live requests. Deleting databases before archiving destroys required data.

### 5.1. Recommended Phases

~~~mermaid
flowchart TD
    A[Request and authorization] --> B[Discover dependencies and data obligations]
    B --> C[Freeze changes and announce window]
    C --> D[Drain traffic and stop new work]
    D --> E[Stop jobs, workloads and integrations]
    E --> F[Revoke identities, credentials and permissions]
    F --> G[Deprovision dedicated resources]
    G --> H[Archive or dispose data by policy]
    H --> I[Verify access denied and no active consumers]
    I --> J[Write tombstone and close catalog entry]
~~~

Reference routine order. Resource specifics may vary, yet cleanup credentials must outlive the cleanup jobs needing them. Under active compromise, containment may precede traffic draining.

### 5.2. Phase 1 — Request, Scope, and Approval

- Authenticate requester and owner.
- Pin down exact service/environment/account/region.
- Verify legal holds, retention, backups, and data owners.
- Identify shared resources and external dependencies.
- Pick a maintenance/decommission window.
- Record operation ID, change reference, and approvals.

### 5.3. Phase 2 — Freeze and Announce

- Block creating new resources/credentials in the retiring scope.
- Freeze config changes outside the decommission operation.
- Notify affected owners, consumers, partners, and on-call teams.
- Set exact cutoffs for traffic and job schedules.
- Create policy-required snapshots/backups with verified restore readiness.
- Retain minimal cleanup permissions for the controller until finished.

Freezing does not mean locking out owners or wiping all admin access. Keep enough operational principal authority to finish teardown and auditing.

### 5.4. Phase 3 — Drain Traffic and Halt New Work

- Remove service from routing, load balancers, and service discovery.
- Stop accepting new requests or cut traffic to replacement.
- Drain connections and finish in-flight requests/transactions.
- Pause queue consumers and scheduled triggers.
- Disable incoming events/webhooks when service stops handling them.
- Monitor actual traffic drop-off and drain duration.

Never delete DNS/routes before checking client caches, TTLs, and partner behavior. Some clients keep hitting old endpoints even after records vanish.

### 5.5. Phase 4 — Stop Workloads and Automation

- Scale workloads to zero or delete scoped runtime objects.
- Stop cron jobs, batch jobs, serverless triggers, and workers.
- Disable CI/CD deploy triggers and scheduled pipelines.
- Deregister runners/agents.
- Halt service mesh identity renewals for retired workloads.
- Confirm running processes/VMs/Pods stopped and autoscalers cannot recreate them.

Keep evidence of stopped instances. A deleted Deployment object does not prove off-cluster processes stopped.

### 5.6. Phase 5 — Revoke Identities and Credentials

Once consumers stop or migrate, revoke credentials, tokens, certificates, leases, and IAM grants. For shared resources, revoke only service-specific bindings/principals. Check provider state and verify old access fails.

### 5.7. Phase 6 — Deprovision, Archive, and Close

- Delete dedicated infrastructure once dependencies are removed.
- Retain or archive data per retention and legal hold policies.
- Govern backups/snapshots per policy.
- Confirm zero unintended remaining access.
- Write tombstone and audit evidence.
- Close catalog entry or mark `retired`.

## 6. Stopping Traffic and Consumers Before Revoking

Credentials often anchor active connections or transactions. Routine teardown halts incoming work and lets consumers finish cleanly before revoking.

### 6.1. Draining by Workload Type

| Consumer | Action |
| --- | --- |
| HTTP service | Remove from load balancer, fail readiness, drain requests |
| Worker/queue consumer | Pause subscriptions, stop pulling new messages, finish or requeue in-flight |
| Cron/scheduled job | Disable schedule, confirm zero active executions |
| Batch pipeline | Wait for completion or stop cleanly at checkpoints |
| Serverless | Disable triggers/event sources, confirm active invocations end |
| Webhooks | Remove endpoints / disable provider subscriptions |
| Database client | Stop new connections, drain pools and transactions |
| Service mesh workload | Remove endpoints, stop proxy/agent renewal |
| CI/CD runner | Disable project/environment triggers, drain active jobs |

### 6.2. Handling In-Flight Queues and Messages

A service may have buffered messages. Decide:

- Will a replacement service process them or should they be requeued?
- Can they be safely/idempotently replayed?
- Is the queue/topic dedicated or shared?
- Which credentials must survive temporarily to read/ack during drain?
- Must consumer groups/offsets be archived?
- When is it safe to revoke queue access?

Never delete queues or revoke access before resolving message ownership and data retention.

### 6.3. Sessions, Connections, and Caches

Halting new traffic does not close existing sessions. Inspect:

- HTTP keep-alive and connection pools.
- Database transactions and idle sessions.
- TLS session resumption.
- OAuth access/refresh tokens.
- WebSocket/streaming connections.
- Cache entries and local credential caches.

Where immediate cutover is vital, revoke tokens/credentials and drop active sessions if the provider supports it. Routine drains allow a grace window; compromise incidents often cannot.

### 6.4. Preventing Workload Self-Recreation

Deleting a Pod while its Deployment, autoscaler, GitOps controller, or scheduler survives brings the workload right back. Stop desired-state sources:

- GitOps applications/repository paths.
- Deployments/StatefulSets/DaemonSets.
- HPA/KEDA/autoscaling policies.
- CronJobs/EventBridge/Cloud Schedulers.
- Serverless triggers.
- Terraform/infra pipelines or operator custom resources.

Never delete runtime objects alone; stop the controllers capable of recreating them.

## 7. Revoking Workload Identities and Service Accounts

Identities underpin broad access. When retiring a service/environment, ensure workloads can no longer mint tokens/certificates and issued identities are rejected by policy.

### 7.1. Kubernetes ServiceAccounts

Inspect and clean up:

- Workloads referencing the ServiceAccount.
- RoleBindings/ClusterRoleBindings granting rights.
- Token projections and bound service account tokens.
- Legacy token Secrets if present.
- Admission policies or operators auto-creating workloads.
- Active Pods/Jobs and node caches.

Deleting a ServiceAccount does not instantly revoke all previously issued tokens in every cluster setup. Understand token validation, expiry, issuer, audience, and revocation semantics.

### 7.2. Cloud Workload Identity Federation

Cloud roles often trust OIDC issuers and workload subjects/audiences. When deleting a service/environment:

1. Remove service-specific trust bindings or subject conditions.
2. Revoke role/policy attachments used solely by that service.
3. Check already-issued tokens/sessions and their lifetimes.
4. Disable any lingering static access keys.
5. Monitor cloud audits past the cutoff timestamp.
6. Verify the principal cannot mint new credentials or call protected APIs.

Never delete shared OIDC providers or trust roots when retiring a single service.

### 7.3. SPIFFE/SPIRE or Certificate-Based Workload Identities

- Delete workload-specific registration entries/selectors.
- Prevent agents from minting new SVIDs for retired identities.
- Revoke trust/authorization mappings per policy.
- Check remaining certificate lifetimes and peer revocation behavior.
- Confirm peers reject the retired identity.
- Preserve trust domains/CAs still serving active workloads.

Short-lived SVIDs expire quickly, yet never wait passively for expiry if the identity was compromised or immediate blocking is required.

### 7.4. Service Principals and Robot Accounts

For provider service principals:

- Disable the principal if dedicated to this service.
- Delete credentials, federated identities, or client secrets bound to it.
- Remove role assignments and group memberships.
- Revoke grants/sessions per provider semantics.
- Inspect app registrations, webhook subscriptions, and automation.
- Confirm no active tokens/permissions survive.

If the principal is shared, migrate surviving consumers onto dedicated principals before disabling.

## 8. Revoking Static Secrets, Tokens, and Dynamic Leases

Deleting bindings in a secret manager leaves provider-side credentials active. Revoke at the authenticating authority, not merely by removing references in the IDP.

### 8.1. Static Passwords and API Keys

For passwords/API keys:

- Identify provider accounts and credential IDs.
- Disable/revoke credentials at the provider.
- Delete or retire secret versions per retention policy.
- Remove bindings/consumer permissions from the secret manager.
- Check provider audits and test old credentials fail.
- Handle copies in CI variables, local files, config stores, and backups per policy.

Never log or print credentials to prove revocation. Rely on provider status, credential IDs, and safe negative tests.

### 8.2. OAuth Access Tokens, Refresh Tokens, and Grants

Deleting a client secret does not necessarily invalidate already-minted access tokens. Check:

- Client/application registrations.
- Access token TTLs and resource audiences.
- Refresh tokens/sessions/grants.
- Introspection/revocation semantics.
- Resource server caches and session states.
- Tokens held in browsers/mobile/external clients outside direct control.

Disable clients or revoke grants/sessions as supported by the issuer. Verify old tokens fail or expire per policy. Never delete a secret from vault and assume tokens died with it.

### 8.3. Dynamic Secrets and Leases

- Revoke database leases and disable dynamic users.
- Revoke cloud sessions/tokens at the provider.
- Halt lease renewals.
- Delete consumer registrations.
- Close open connections/sessions holding leases.
- Confirm expired/revoked leases no longer authenticate.

Even when leases expire naturally, verify provider-side account cleanup and zero lingering grants.

### 8.4. Secret Manager Policies and Bindings

Remove:

- Service/environment-specific bindings.
- Read permissions and workload access policies.
- Secret sync/controller mappings.
- Rotation/renewal schedules.
- Event subscriptions and automation.

Retain metadata/audits per retention rules. Never delete shared secret manager namespaces or mounts used by other consumers.

## 9. Revoking Certificates, Private Keys, and Trust Mappings

Peers may trust certificates up until `NotAfter` or until revocation takes effect. Deleting files from workloads never invalidates certificates on verifying peers.

### 9.1. Certificate Lifecycle During Decommissioning

- Record serials/fingerprints, issuers, SANs, profiles, and consumers.
- Stop issuing new certificates to retired identities.
- Revoke leaf certificates if policy requires or compromise risk exists.
- Remove certificates from ingress/proxies/keystores/runtime.
- Verify endpoints stopped serving old certificates.
- Check peer CRL/OCSP/short-lived semantics.
- Retain certificate metadata and audits per retention.

For routine service retirements, already-expired or un-served certificates might not need explicit revocation depending on policy. For compromise or mis-issuance, revoke/distrust via incident procedures.

### 9.2. Private Keys and KMS/HSM

- Disable key operations or key versions when zero consumers remain.
- Remove IAM permissions for the service principal.
- Purge runtime key files/volumes/copies per policy.
- Check backups/snapshots and artifacts potentially holding keys.
- Watch HSM/KMS audits for post-cutoff operations.
- Destroy keys only after clearing dependency and retention checks.

Never destroy encryption keys while retained data still needs decryption or sits under legal hold. Archive keys under tight controls or re-encrypt data onto new keys first.

### 9.3. Signing Keys vs. Encryption Keys

If a retired service issued JWTs, artifacts, or signatures:

- Verifiers may still need the public key to validate older valid items.
- Private signing keys can be disabled as soon as producers stop.
- Public verification keys stay until token/artifact retention expires.
- If a private key was compromised, evaluate signed items and enforce rejection policies.

For data encryption keys, never delete them until re-encryption/rewrap or archival strategies finish.

### 9.4. Shared CAs and Trust Bundles

Never revoke intermediate CAs, root CAs, or delete shared trust bundles when retiring one service. Remove only:

- The service's leaf certificates.
- Dedicated workload registrations/identity mappings.
- Dedicated bindings and permissions.
- Peer-specific trust mappings/authorization policies.

CA/trust anchor changes require PKI/platform-level change or incident processes, never routine service deletion.

## 10. Revoking Database and Data Permissions

Databases layer identities: logins, roles, schema grants, replication, backup access, connection proxies, and app credentials. Dropping an instance without clearing users/grants can leave privileges intact on other databases.

### 10.1. Revoking Database Principals

For dedicated service logins:

1. Map logins, role memberships, grants, object ownership, and active sessions.
2. Stop workloads/connection pools and scheduled jobs.
3. Transfer ownership of retained objects to appropriate owners.
4. Revoke grants and disable/drop logins per policy.
5. Terminate active sessions if necessary.
6. Verify old logins fail to connect.
7. Check audits and catalog.

Never drop roles owning retained objects or used by other services without transferring ownership/dependencies first.

### 10.2. Shared Database Users

When services share a database user, retiring one service cannot drop that user. Instead:

- Map every consumer.
- Create dedicated logins for surviving consumers.
- Migrate surviving consumers and verify.
- Revoke old grants or logins only after zero dependencies remain.
- Separate shared admin accounts from app accounts.

Shared credentials are architectural debt: they inflate blast radius and make clean decommissioning hard to prove.

### 10.3. Data Retention and Legal Holds

Before deleting databases/schemas/buckets:

- Confirm data owners and classifications.
- Check retention periods and legal holds.
- Map backups, snapshots, replicas, and exports.
- Define archive/restore requirements.
- Encrypt archives and restrict access tightly.
- Record retention expiration dates and disposal steps.
- Verify data handling complies with policy.

Decommissioning a service never authorizes deleting customer records, audits, or regulated data prematurely.

### 10.4. Backups, Snapshots, and Disaster Recovery

Credentials can linger inside:

- Database snapshots and backup images.
- Volume snapshots.
- Object storage exports.
- DR replicas and warm standbys.
- Test restore environments.
- Backup catalogs and recovery automation.

Retaining backups for compliance is fine, provided backup access is locked down, embedded credentials are revoked/invalidated, and data is disposed of when retention ends.

## 11. Revoking Cloud IAM, KMS, and Resource Permissions

Cloud permissions outlive compute resources. Deleting VMs/clusters never automatically deletes IAM roles, trust policies, access keys, service principals, or KMS grants.

### 11.1. IAM Cleanup

Inspect:

- Dedicated roles/service principals.
- Trust relationships and OIDC federation subjects.
- Policy attachments and inline policies.
- Group memberships and permission sets.
- Access keys, client secrets, and certificates.
- Session tokens and role assumptions.
- Resource, bucket, queue, and topic policies.
- Cross-account grants and partner access.

Revoke dedicated access first; keep shared roles/providers/trust roots serving active services.

### 11.2. KMS Grants and Key Access

- Delete principal-specific grants.
- Remove service statements from key policies.
- Disable or retire keys used solely by this service once data dependencies clear.
- Retain keys needed to decrypt retained archives/backups.
- Watch post-cutoff audits for anomalous crypto operations.

Never delete shared KEKs while ciphertexts/data keys remain readable. Revoke the retiring principal's access while preserving the key for legitimate data owners.

### 11.3. Cloud Resources and Dependencies

Before deleting infrastructure:

- Check load balancers, target groups, IPs, DNS, and firewalls.
- Check storage, snapshots, encryption keys, and replication.
- Check queues/topics/event subscriptions.
- Check IAM roles/instance profiles/workload identities.
- Check managed DB users and parameter/secret bindings.
- Check autoscaling, schedulers, and deploy automation.

Delete resources following the dependency graph; never wipe shared networks, KMS keys, registries, or logging accounts just because the last service in a folder retired while other owners still depend on them.

### 11.4. Cloud Audits Post-Revocation

Pick a cutoff timestamp and verify:

- Access key IDs/principals generate zero successful requests.
- IAM roles hold no valid sessions/assumptions per semantics.
- KMS keys record zero operations from retired principals.
- Resource policies hold zero allow entries for the retired identity.
- No automation recreates roles or policies.

Audit logs can lag or aggregate; combine provider state with runtime checks.

## 12. CI/CD, Source Control, and Build Infrastructure

Deleting a repository does not revoke deploy tokens or runner identities. Pipelines may keep triggering from schedules, forks, reusable workflows, or sibling projects.

### 12.1. Source Control

- Archive/delete repositories per retention and legal holds.
- Revoke deploy keys, repository tokens, app installations, and webhooks.
- Remove obsolete branch-protection bypasses/service accounts.
- Check forks, mirrors, package registries, and release artifacts.
- Check org/project/environment-scoped secrets.
- Transfer ownership or retain source archives per policy.

### 12.2. CI/CD Identities

- Disable pipeline triggers and scheduled workflows.
- Deregister runners/agents and revoke runner tokens.
- Remove service-specific OIDC trust conditions and cloud role bindings.
- Revoke deploy tokens, SSH keys, and package publishing credentials.
- Clean up environment secrets/variables per policy.
- Stop deployment approvals and automation.
- Verify active jobs finish before deleting runners/projects.

### 12.3. Build Artifacts and Image Registries

Images/artifacts can hold:

- Secrets copied into image layers.
- Certificates/private keys from build contexts.
- Config files or debug bundles.
- Metadata/labels with endpoints or tokens.

Inspect image layers, packages, caches, and release bundles. Delete artifacts per retention, never assuming deleting a tag removes blobs or mirrors. If real credentials entered an artifact, treat it as a leak and revoke them.

### 12.4. GitOps and Infrastructure-as-Code

GitOps controllers or Terraform pipelines can recreate deleted infrastructure. Ensure you:

- Remove desired state or archive modules properly.
- Disable pipelines/schedulers.
- Handle state backends and locks.
- Retain state/audits per retention.
- Remove dedicated provider credentials and backend access.
- Confirm no operators/custom resources recreate workloads.

Never delete state files or workspaces before mapping and deprovisioning every managed resource inside them.

## 13. Network, DNS, and External Integrations

Even when compute stops, DNS records, firewall allowlists, webhooks, and partner credentials linger. These are common forgotten access paths.

### 13.1. Network Cleanup

- Remove dedicated ingress/egress rules.
- Revoke IP allowlists and security group references.
- Remove load balancers/backend endpoints.
- Deregister service discovery records.
- Delete private DNS records after checking caches/TTLs.
- Remove mTLS peer mappings and gateway routes.
- Check network policies/mesh authorization.

Never remove shared subnets, NAT gateways, firewalls, or gateways serving other workloads.

### 13.2. DNS and Domain Ownership

Before releasing hostnames:

- Map records, CNAMEs, wildcards, and certificate SANs.
- Check client caches and TTLs.
- Remove routes/load balancers beforehand or per cutover plan.
- Confirm hostnames stop resolving to retired endpoints.
- Check for domain/subdomain takeover risk if DNS points to deleted cloud resources.
- Keep ownership/renewal metadata if the domain stays organizational.

A dangling DNS record pointing at a deleted cloud resource lets outsiders claim the resource and intercept traffic.

### 13.3. Partners, SaaS, and Webhooks

- Revoke partner API keys/client certificates.
- Disable webhook subscriptions and callback URLs.
- Revoke OAuth grants/app installations.
- Notify partners of retirement dates and credential invalidation.
- Check shared integration accounts and surviving consumers.
- Revoke IP allowlists, mTLS trust mappings, and dedicated service accounts.
- Retain contracts/audits per retention.

External partners need lead time to update. Document contacts on both sides, deadlines, confirmations, and handling if partner traffic continues arriving.

## 14. Ephemeral Environments and Auto-Expiration

Preview, feature-branch, and temporary test environments spin up rapidly from templates. Without TTLs and cleanup controllers, they leave behind database users, API tokens, cloud roles, certificates, and resources long after branches close.

### 14.1. Metadata Attached at Environment Creation

- Environment ID and service ID.
- Creating owner/principal.
- Environment class: `preview`, `test`, `staging`, or `production`.
- `created_at` and `expires_at`.
- Resource/secret/certificate bindings.
- Cleanup policy and grace period.
- Data retention and snapshot policy.
- Shared dependencies and owners.
- Last activity and extension approvals.

### 14.2. TTL Controllers

A TTL controller can:

1. Detect environments nearing expiration.
2. Notify owners and allow bounded extensions.
3. Freeze new credential/resource creation past cutoff.
4. Drain traffic and stop scheduled jobs.
5. Revoke dedicated identities/credentials.
6. Deprovision resources in dependency order.
7. Archive/delete data per policy.
8. Verify and write tombstones.

Never merely delete the Kubernetes namespace when TTL expires. Out-of-cluster credentials and cloud resources often live outside the namespace.

### 14.3. Grace Periods and Extensions

Preview environments can auto-expire; staging may require approval; production must never auto-delete solely on a default TTL. Extensions require owners, reasons, new deadlines, and audits—never infinite unreviewed extensions.

### 14.4. Branch Deletion and Preview Cleanup

When a branch or pull request closes/merges:

- Confirm whether the environment belongs solely to that branch.
- Verify no other consumers use preview resources.
- Remove webhooks, deploy keys, and ephemeral identities.
- Revoke preview-only database/API credentials.
- Delete namespaces/stacks after draining.
- Clean DNS/preview URLs and certificates.
- Retain build/test artifacts per policy.

A deleted branch might leave a preview environment under active review by someone else; enforce ownership checks and confirmation.

## 15. State Machine for Decommissioning

Service teardown spans multiple steps, providers, and potentially hours or days. A state machine lets controllers resume across timeouts, surface partial states, and avoid closing prematurely.

### 15.1. Suggested Lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> requested
    requested --> authorized
    authorized --> inventorying
    inventorying --> blocked
    inventorying --> approved
    approved --> frozen
    frozen --> draining
    draining --> workloads_stopped
    workloads_stopped --> credentials_revoking
    credentials_revoking --> access_verifying
    access_verifying --> resources_deprovisioning
    resources_deprovisioning --> data_archiving
    data_archiving --> final_verification
    final_verification --> completed
    final_verification --> partial
    partial --> reconciling
    reconciling --> final_verification
    blocked --> needs_review
    needs_review --> approved
    approved --> cancelled
    completed --> [*]
    cancelled --> [*]
~~~

Reference model. Production may need `legal_hold`, `emergency_containment`, `retention_pending`, `external_confirmation_pending`, or `manual_cleanup_required`.

### 15.2. Transition Conditions

| Transition | Minimum Condition |
| --- | --- |
| `requested` → `authorized` | Caller and target scope authenticated/authorized |
| `authorized` → `inventorying` | Request has owner, reason, and operation ID |
| `inventorying` → `approved` | Dependencies, shared resources, data obligations assessed |
| `approved` → `frozen` | Approvals and teardown window recorded |
| `frozen` → `draining` | New work and credential creation blocked |
| `draining` → `workloads_stopped` | Traffic, jobs, and workloads stopped in scope |
| `workloads_stopped` → `credentials_revoking` | Consumer inventory and cleanup credentials ready |
| `credentials_revoking` → `access_verifying` | Providers executed revocations/disables |
| `access_verifying` → `resources_deprovisioning` | No needed access remains outside retention/exceptions |
| `resources_deprovisioning` → `data_archiving` | Dedicated resources handled; shared resources intact |
| `data_archiving` → `final_verification` | Data retention/archive/disposal meets policy |
| `final_verification` → `completed` | Zero out-of-scope identities/credentials/resources remain; audits complete |

### 15.3. Partial and Blocked Are Real States

If database users are revoked yet a partner API key awaits confirmation, the operation is `partial`. If a legal hold blocks database deletion, the operation may enter `retention_pending` while service identities are already revoked. Track each workstream independently instead of one boolean `deleted`.

The catalog should display:

- Overall phase and individual workstreams.
- Processed vs. pending resources/credentials.
- Owners/approvers for exceptions.
- Deadlines and block reasons.
- Evidence/correlation IDs.

## 16. Orchestration, Idempotency, and Reconciliation

Decommissioning invokes multiple provider APIs. Calls can time out after a provider already revoked credentials or deleted resources. Blind retries risk deleting newly recreated resources or revoking a new owner's credentials.

### 16.1. Operation IDs and Immutable Targets

Every operation needs:

- Decommission operation ID.
- Service/environment ID and generation/version.
- Snapshot of the dependency graph at approval time.
- Provider resource references and owners.
- Idempotency keys per action.
- Approval/policy version.
- Correlation ID and timestamps.

Targets need immutable resource IDs or generations to avoid hitting a freshly recreated service sharing the same display name.

### 16.2. Timeout Does Not Mean the Provider Did Nothing

If a revoke API call times out:

1. Mark the action `unknown`/`reconciling`.
2. Query provider-side state by resource/operation ID.
3. Inspect audits/events or current credential status.
4. Determine whether the action succeeded, failed, or remains unclear.
5. Resume from actual state; never blindly recreate or mis-revoke.

If a provider lacks idempotency, build adapters with reconciliation and explicit pre-checks.

### 16.3. Illustrative Pseudocode

~~~typescript
async function decommission(target, operationId) {
  const state = await loadOperation(operationId);
  if (state.phase === "completed") return state;

  await assertTargetGeneration(target.id, target.generation);
  const inventory = await loadApprovedInventory(operationId);

  for (const item of inventory.privateCredentials) {
    const actual = await inspectProviderCredential(item.providerRef);
    if (actual.state !== "revoked") {
      await revokeCredential({
        providerRef: item.providerRef,
        idempotencyKey: item.actionId
      });
    }
    await recordCredentialState(operationId, item.id, "revoked");
  }

  return await continueDecommission(operationId);
}
~~~

Pseudocode only. Real adapters verify shared ownership, authorization, and provider semantics before every action. Workflow state retains only references/statuses, never secret values.

### 16.4. Concurrency with Deployments, Transfers, or Recreation

Mid-teardown, a new deployment or ownership transfer might trigger. Enforce:

- Freeze creation/deployments for that exact service/environment generation.
- Distributed locks or compare-and-swap state updates.
- Abort operations if owner or resource generation changed.
- Handle cancellations prior to irreversible steps.
- Never revoke resources belonging to a newer generation.
- Audit automation and operator actions.

If a service is recreated under the same name, its new ID/generation must stay distinct from the old tombstone.

### 16.5. Compensating Actions

Not every step is reversible. Recovery options include:

- Re-enabling routes before deleting DNS.
- Restoring workloads from surviving artifacts.
- Issuing fresh credentials if old ones were revoked.
- Restoring data from backups if policy permits.
- Recreating resources and binding fresh identities.

Never restore revoked or potentially exposed credentials just to roll back quickly. Recovery typically **creates new resources/credentials**, rather than reversing everything.

## 17. Verifying Credentials and Access Are Revoked

Decommissioning completes only with proof from enforcement points, not solely from the catalog or secret manager.

### 17.1. Verification Matrix

| Asset | Required Evidence |
| --- | --- |
| Database login | Login disabled/dropped; connections with old credential fail |
| API key | Provider reports revoked/disabled; old requests rejected |
| OAuth client/grant | Client disabled; grants/sessions/tokens handled per semantics |
| Cloud access key | Key inactive; provider audits show zero successful requests |
| Workload identity | Registration/trust binding removed; new tokens cannot be minted |
| Certificate | Leaf revoked/retired; endpoints stopped serving cert; peers reject per policy |
| KMS permission | Grants/policies removed; principal blocked from crypto ops |
| Dynamic lease | Lease revoked/expired and provider account/grants cleaned |
| CI/CD token | Runner/project/environment tokens disabled; scheduled jobs halted |
| DNS/network | Routes/allowlists/firewalls removed; endpoints receive no traffic |

### 17.2. Testing Access Denied Safely

Never paste old credentials into terminals, tickets, or logs to test them. Use:

- Provider statuses/credential IDs.
- Test harnesses holding scoped secret references via secure paths.
- Negative authentication tests inside controlled environments.
- Audit events showing the principal/credential denied.
- IAM policy simulation or authorization checks.

Never return plaintext credentials to operators. Harnesses must avoid echoing commands, request headers, or exception bodies.

### 17.3. Checking Already-Issued Tokens/Sessions

Some tokens cannot be revoked individually, or resource servers cache validity. Document:

- Which tokens were revoked.
- Which tokens will expire naturally and when.
- Whether resource servers inspect introspection/caches.
- Whether refresh grants/sessions are disabled.
- Whether open connections/sessions must be terminated.
- Risk acceptance and owners for residual validity windows.

Never claim all access ended if provider semantics do not support verifying that.

### 17.4. Post-Cutoff Monitoring

Monitor over an appropriate window:

- Authentication attempts from retired principals.
- Requests from old key IDs or certificate serials.
- KMS/HSM calls from the old service identity.
- Secret manager reads past cutoff.
- DNS/HTTP traffic hitting old endpoints.
- Any scheduled jobs or runners still firing.

One quiet window with zero traffic does not prove revocation. Require provider state and negative tests.

## 18. Tombstones, Audits, and Retained Data

After a service is deleted, keep a minimal record proving it existed, how it was retired, and who is accountable if legacy access attempts surface.

### 18.1. Tombstone Metadata

Tombstones can hold:

- Service/environment ID and generation.
- Retired display name.
- Last owner and requester.
- Decommission operation ID.
- Requested/approved/completed timestamps.
- Handled credential/resource references.
- Retention/archive status.
- Exceptions and risk acceptances.
- Verification evidence/correlation IDs.
- Tombstone retention expiry or review date.

Never retain secret values, private keys, tokens, or raw provider responses.

### 18.2. Audit Evidence

Audits should answer:

- Who requested and who approved?
- Which scope was verified?
- Which actions ran on which providers?
- Which credentials/identities were revoked?
- What evidence proves access denied or inactive?
- Which resources/data remain and why?
- Which exceptions remain open, with owners and deadlines?

Audit records need integrity protection and tight access control. Never edit history to make an operation look `completed`.

### 18.3. Retention and Legal Holds

Data owners must define:

- Which business data must be preserved.
- How long audit/security logs stay retained.
- When backups/snapshots become eligible for deletion.
- Whether legal holds block purging.
- Who can access archives.
- Which encryption keys must be retained to decrypt retained data.
- How disposal is verified upon retention expiry.

Service identities can be revoked immediately even when data archives last years. Separate read-only archive permissions from runtime permissions so retired services keep zero data access.

## 19. Handling Exceptions, Legal Holds, and Partial Teardown

Not every service deletes cleanly in one pass. Some resources stay, partners lag confirming, or backups outlive revocations per retention.

### 19.1. Classifying Exceptions

| Exception | Handling |
| --- | --- |
| Shared database has surviving consumers | Keep database, revoke dedicated principal, confirm remaining owners |
| Legal hold | Retain data/archives, revoke unneeded runtime identities |
| Partner unconfirmed | Disable local access if safe; keep `external_confirmation_pending` |
| Backups within retention | Keep archives per policy, lock down access, protect encryption keys |
| Un-revocable tokens | Record expiry, resource server semantics, risk owner, mitigations |
| Unknown consumer | Investigate owner/usage, assess criticality, set deadline |
| Provider outage | Hold `unknown`/`reconciling`, retry and reconcile provider state |
| Undeletable resource | Disable access, quarantine, assign owner and remediation deadline |

### 19.2. Legal Holds Do Not Freeze All Credentials

Legal holds generally apply to specific data or evidence. They do not automatically justify keeping running services, workload identities, or production credentials alive. Separate:

- Data preservation.
- Audit preservation.
- Runtime access.
- Administrative access.
- Encryption/decryption capabilities.

Archive data read-only, revoke workload credentials, and restrict decryption keys solely to authorized data custodians.

### 19.3. Never Let Exceptions Become Permanent

Every exception needs:

- Explicit justification and scope.
- Accountable owner.
- Risk acceptance/approval.
- Expiration or review date.
- Closure conditions.
- Pre-deadline alerts.

If a deadline passes unresolved, escalate per policy. Never keep credentials alive simply because a ticket sat untouched.

### 19.4. Separating Technical Completion from Data Completion

Runtime identities, traffic, and secret bindings can terminate long before archives/retention finish. Catalogs should show distinct statuses, such as:

- Runtime decommissioned.
- Credentials revoked.
- Resources deprovisioned.
- Data retention pending.
- Final audit pending.

Never collapse everything into `deleted` while obligations remain open.

## 20. Incident Response When Credentials Survive Deletion

If a supposedly decommissioned service leaves active credentials behind, treat it as a security finding requiring full assessment, not a minor cleanup bug.

### 20.1. Response Steps

1. Identify the credential/principal and authenticating provider.
2. Identify the service/environment generation and last owner.
3. Check for shared consumers before revoking to prevent collateral outages.
4. Review activity since decommissioning.
5. If no valid dependency exists, disable/revoke the credential per incident policy.
6. Inspect issued tokens/sessions/leases and copies.
7. Clean up leftover policies/bindings/identities.
8. Verify provider audits and test access denied.
9. Update tombstones, incident records, and inventories.
10. Fix decommission automation and add regression tests.

### 20.2. When Compromise Is Suspected

If unauthorized access appears:

- Prioritize containment; skip routine decommission windows.
- Revoke tokens/credentials or disable principals within authority.
- Revoke sessions/grants and terminate connections if supported.
- Audit accessed resources, KMS operations, and data exports.
- Rotate potentially exposed credentials on any active surviving consumers.
- Preserve metadata/audit evidence; never copy plaintext into incident tickets.
- Notify owners/security/partners per incident policy.

### 20.3. Assessing Post-Cutoff Activity

Pick a sharp cutoff timestamp and query:

- Successful logins past cutoff.
- Token issuances or refreshes from retired clients.
- KMS/HSM calls by the old principal.
- Fresh database sessions/connections.
- API calls under old key IDs.
- Old certificate serials presented or accepted.
- Unexpected CI jobs/deployments.

Provider logs may lag or lack source attribution. Document evidence limits explicitly and never declare zero usage from a single dashboard.

### 20.4. Post-Incident Review

Pinpoint root cause:

- Inventory missed consumers.
- Shared credentials were never separated.
- Secret manager deletion was mistaken for provider revocation.
- Workload identity trust bindings persisted.
- GitOps/automation recreated resources.
- Token/session TTLs or revocation semantics were misunderstood.
- Decommission state machine marked `completed` too early.
- Race conditions with ownership transfers or service recreation.

Add automated checks across templates, policies, controllers, and acceptance tests.

## 21. Common Mistakes When Deleting Services/Environments

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Deleting only Deployments/namespaces | Out-of-cluster credentials stay active | Use system-wide dependency inventory |
| Deleting catalog entries upfront | Loses owners/references needed for cleanup | Keep catalog tombstones until finished |
| Deleting secrets from vault and assuming revoked | Provider-side credentials stay valid | Revoke at issuer/provider |
| Revoking shared credentials | Outages for surviving services | Split consumers onto dedicated credentials |
| Deleting shared DBs/KMS/CAs | Data loss or broken trust for other services | Verify ownership and consumer graphs |
| Leaving GitOps/schedulers active | Workloads automatically recreated | Remove desired state and triggers |
| Missing cron/DR/batch jobs | Credentials keep running periodically | Inventory by schedule and region |
| Ignoring OAuth grants/tokens | Old access tokens keep working | Revoke grants/sessions and check TTLs/caches |
| Deleting ServiceAccount while tokens remain valid | Identities may remain accepted | Verify token validation/revocation semantics |
| Deleting certificate files only | Peers still trust old certificates | Revoke leaves or remove matching trust mappings |
| Destroying KMS keys with retained archives | Retained data becomes unreadable | Review data retention and key dependencies |
| Deleting DNS before checking resource ownership | Domain takeover or misrouted traffic | Remove routes, check TTLs and dangling DNS |
| Deleting repos while keeping deploy keys | Legacy automation keeps permissions | Revoke deploy keys/webhooks/app installs |
| Deleting cloud compute while keeping IAM roles | Principals retain permissions | Remove trusts, roles, access keys, policies |
| Trusting one quiet traffic query | Infrequent jobs simply haven't run | Check provider states, schedules, negative tests |
| Blindly retrying deletes after timeouts | Deletes recreated resources | Idempotency and reconciliation |
| Revoking before cleanup finishes | Breaks archive/drain jobs | Order dependencies and keep minimal cleanup principals |
| Keeping credentials "for recovery" | Old credentials remain an attack path | Recover by issuing fresh credentials |
| Deleting audits with the service | Destroys evidence and accountability | Keep tombstones/audits per retention |
| Marking `deleted` with open exceptions | Catalog misstates reality | Use `partial`/`blocked`/`retention_pending` |

## 22. Scenario A: TTL-Based Preview Environment Teardown

### 22.1. Context

A developer spun up a preview environment for a pull request. The template created a namespace, database schema, workload identity, certificate, DNS record, and secret binding. The PR merged and the preview TTL expired.

### 22.2. Dependency Inventory

| Asset | Owner / Scope | Action |
| --- | --- | --- |
| Namespace and workloads | Preview environment | Drain and delete after stopping controllers |
| Database schema/user | Preview-only | Revoke login; archive/drop schema per policy |
| Workload identity | Preview principal | Remove registration/trust binding |
| TLS certificate | Preview hostname SAN | Retire/revoke per policy |
| Secret binding | Preview DB/API | Revoke access and remove binding |
| DNS record | Preview hostname | Remove after stopping routes; check dangling records |
| CI preview job | Pull request | Disable triggers and revoke tokens |
| Test artifacts | Build/test retention | Retain or delete per policy |

### 22.3. Sequence

1. Check TTL, owner, and pull request state.
2. Freeze preview provisioning.
3. Drain routes and disable webhooks/triggers.
4. Stop workloads and autoscalers.
5. Revoke preview identity, DB user, and API credentials.
6. Confirm providers verify access denied.
7. Deprovision preview-only schemas/namespaces/resources.
8. Clean up DNS and certificate mappings.
9. Archive/delete artifacts per retention.
10. Write tombstone and update catalog.

### 22.4. Completion Criteria

Zero preview workloads or triggers remain; identity cannot mint tokens; database/API credentials fail; DNS points nowhere deleted; shared databases and platform issuers keep serving other services cleanly.

## 23. Scenario B: Deleting Staging While Preserving Production

### 23.1. Context

`orders-api` runs in development, staging, and production. Staging is no longer needed post-migration. Environments share one catalog service entry yet hold distinct identities, databases, API keys, and certificates.

### 23.2. Scope Principle

Operation targets must bind to the staging environment ID/generation. Policy must block any action against production resources. Never share one secret alias across all three environments if separation is feasible.

### 23.3. Actions

- Stop staging deployments, jobs, and ingress.
- Revoke staging workload identities and token grants.
- Revoke staging database users and API keys.
- Revoke/retire staging certificates.
- Remove staging IAM roles, KMS grants, and secret bindings.
- Delete staging-only resources.
- Preserve production service, identities, certificates, secrets, and traffic.
- Update catalog environment state and audits.

### 23.4. Guardrail Test

Build tests sharing the same service ID across environments. A staging deletion request must leave production credentials/resources untouched. Diff resource IDs before/after and inspect audit records to prove isolation.

## 24. Scenario C: Deleting a Production Service with a Shared Database

### 24.1. Context

Production `orders-api` is retiring. Its database cluster still serves `billing-api` and `reporting`. Due to legacy architecture, all three share one database login.

### 24.2. Risks

Dropping the shared login disconnects `billing-api` and `reporting`. Simply deleting `orders-api` deployments leaves the credential usable by old copies or automation. Dropping the database cluster destroys the surviving services' data.

### 24.3. Plan

1. Identify all consumers and owners of the shared login.
2. Create dedicated least-privilege logins for `billing-api` and `reporting`.
3. Migrate both active services and verify new connections.
4. Create a temporary scoped login for `orders-api` if controlled cleanup needs one; then stop workloads.
5. Drain connections and revoke `orders-api` logins/grants.
6. Inspect database audits and verify old `orders` credentials fail.
7. Retain cluster/schemas/data owned by `billing`/`reporting`.
8. Transfer ownership of remaining database resources and update catalog.

### 24.4. Completion Criteria

`orders-api` holds zero identities or database access; `billing-api`/`reporting` connect via dedicated principals; the shared cluster has clear owners; no shared credential was mistakenly revoked prematurely.

## 25. Scenario D: Deleting a Service with Certificates and Partner mTLS

### 25.1. Context

Production `partner-connector` is retiring. It holds a client certificate, keystore private key, partner trust mapping, and API account. The partner retains the public key and may still send traffic.

### 25.2. Coordination

- Record certificate serial, issuer, SAN, expiry, and key reference.
- Check whether the partner keeps active consumers or allowlists.
- Notify partner of retirement schedule and confirm receipt.
- Stop outbound traffic/client jobs and webhooks.
- Revoke client certificate or remove mapping per policy.
- Disable partner API account/tokens.
- Purge local private key copies and runtime keystores per policy.
- Remove DNS/routes/IP allowlists and service-specific trust policies.
- Verify handshakes/API calls fail.
- Retain audit/contract records per retention.

### 25.3. When the Partner Does Not Respond

Mark `external_confirmation_pending`, assign an owner and deadline. Block local outbound traffic and revoke internal credentials when unneeded; monitor partner-side allowlists/records until confirmed. Never delete shared trust roots or CAs.

## 26. Workshop: Designing Evidence-Based Decommissioning

### 26.1. Context

An IDP manages three targets:

**A. Preview environment:** PR-created with TTL, database schema, secret binding, and certificate.

**B. Staging environment:** part of a service still running in production, with dedicated identity and database.

**C. Production service:** retiring, yet uses a shared database, partner API, and signing key potentially shared by other services.

Currently "delete" only removes workloads and catalog entries. Security audits found active API keys and cloud roles surviving service deletion.

### 26.2. Task A — Dependency Graphs

For each target, list:

- Service/environment ID and generation.
- Workloads, jobs, CI/CD, DR, and external consumers.
- Identities, secrets, certificates, keys, leases, and IAM grants.
- Dedicated vs. shared resources.
- Data owners, retention, archives, and legal holds.
- Owners, approvers, and provider revocation methods.

### 26.3. Task B — Teardown Plan

Define order:

1. Freeze and announce.
2. Drain traffic/queues/sessions.
3. Stop workloads/schedulers/GitOps.
4. Revoke dedicated identities and credentials.
5. Verify access denied.
6. Deprovision dedicated resources.
7. Archive/dispose data.
8. Verify, write tombstone, close catalog.

Specify which steps shift order on compromise or legal hold.

### 26.4. Task C — Approvals and Exceptions

Design approvals for:

- Auto-expiring previews.
- Staging environments.
- Production services.
- Shared databases/KMS keys.
- Partner mTLS integrations.
- Data legal holds.

Every exception needs an owner, deadline, risk acceptance, and closure rule.

### 26.5. Task D — Verification Tests

Create at least these tests:

1. Unauthorized requester cannot delete a service.
2. Deleting staging leaves production untouched.
3. Shared database principals remain active for other consumers.
4. Old API keys are rejected by providers.
5. Workload identities cannot mint new tokens post-decommission.
6. Old certificates are rejected per policy.
7. Dedicated KMS grants removed while shared keys keep working.
8. GitOps/schedulers do not recreate workloads.
9. DNS no longer points to deleted resources.
10. Legal holds retain data without preserving runtime identities.
11. Retries after timeouts never delete newer-generation resources.
12. Tombstones/audits contain zero secret values.

### 26.6. Decision Record Example

~~~yaml
# Workshop template, not a production config.
decommission:
  operation_id: decomm-orders-staging-2026-11
  target:
    service_id: orders-api
    environment_id: staging
    generation: 7
  requester: orders-team
  approver: platform-operations
  mode: routine
  dependencies:
    shared_resources:
      - shared-observability
    dedicated_resources:
      - orders-staging-db-user
      - orders-staging-workload-identity
      - orders-staging-api-binding
  teardown:
    freeze: approved
    traffic_drain: required
    workloads_stop: required
    credentials_revoke: required
    provider_access_verification: required
    data_retention_review: complete
  evidence:
    tombstone_required: true
    audit_reference: change-4812
status: planned
~~~

### 26.7. Self-Check Questions

1. Why does deleting a Deployment not revoke credentials?
2. How does service deletion differ from environment teardown?
3. How do you uncover forgotten consumers?
4. Why must you never revoke a shared database login when deleting one service?
5. Does deleting a secret from vault revoke an API key?
6. Can issued access tokens remain valid after deleting an OAuth client?
7. Why must GitOps and schedulers be stopped before deleting workloads?
8. Can peers still trust a certificate after its file is deleted?
9. When must a KMS key remain retained after service deletion?
10. What risk do dangling DNS records create?
11. How should timeouts on revoke API calls be handled?
12. How do legal holds affect data retention versus runtime identities?
13. What metadata must tombstones keep, and what must they strictly exclude?
14. How do you verify old credentials are no longer accepted?
15. What changes during emergency decommissioning on credential compromise?

## 27. Decommissioning Acceptance Checklist

### 27.1. Scope, Ownership, and Approvals

- [ ] Service/environment ID and generation accurately pinned.
- [ ] Requester and owner authenticated/verified.
- [ ] Criticality-matched approvals complete.
- [ ] Shared resources/consumers identified.
- [ ] Data retention, archives, backups, and legal holds reviewed.
- [ ] Change/incident references and operation IDs logged.
- [ ] No unresolved deploy/transfer/recreation races.

### 27.2. Discovery and Dependencies

- [ ] Inventory covers identities, secrets, certificates, keys, leases, and IAM grants.
- [ ] Consumer graph covers workloads, batch jobs, CI/CD, DR, and external partners.
- [ ] Shared vs. dedicated resources classified.
- [ ] Secret manager, cloud IAM, KMS/HSM, databases, Kubernetes, and provider records reconciled.
- [ ] Unknown consumers have owners and deadlines.
- [ ] Backup/snapshot/artifact and archive dependencies mapped.

### 27.3. Drain and Revocation

- [ ] New work and credential issuance frozen.
- [ ] Traffic, queues, sessions, and connections drained per policy.
- [ ] Workloads, autoscalers, schedulers, and GitOps sources stopped.
- [ ] Dedicated workload identities/service accounts/trust bindings revoked.
- [ ] Static secrets, API keys, OAuth grants/sessions, and dynamic leases handled at providers.
- [ ] Certificates/key permissions/KMS grants handled within scope.
- [ ] Database users/grants and CI/CD identities revoked.
- [ ] DNS, firewalls, gateways, webhooks, and partner access cleaned up.
- [ ] Surviving shared resources unaffected.

### 27.4. Data, Audits, and Verification

- [ ] Dedicated resources deprovisioned after dependencies cleared.
- [ ] Data archiving/disposal honors retention and legal holds.
- [ ] Backups/snapshots have owners, access policies, and expirations.
- [ ] Provider-side state confirms credentials disabled/revoked.
- [ ] Negative tests or audits prove old access is denied.
- [ ] No workloads/jobs/automation recreate resources.
- [ ] Zero anomalous traffic/access past cutoff.
- [ ] Tombstones and audits complete without plaintext secrets.

### 27.5. Automation and Final State

- [ ] State machine tracks individual workstreams plus `partial`/`blocked` states.
- [ ] Idempotency, locking/fencing, and reconciliation implemented.
- [ ] Retries never revoke resources of newer generations.
- [ ] Exceptions have owners, deadlines, and risk acceptances.
- [ ] Catalog closes or retires properly while keeping tombstones searchable.
- [ ] Decommission marks `completed` only after all required conditions pass.
- [ ] Runbooks and regression tests cover discovered failure modes.

## 28. Applied Conclusion

In **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, deleting a service or environment means ending **all of its access rights and dependencies**, not merely removing workloads or catalog entries. The IDP must inventory across the service catalog, secret manager, cloud IAM/KMS, Kubernetes, CI/CD, databases, networks, and partner records; then drain traffic, halt automation, revoke identities/credentials at providers, deprovision dedicated resources, retain data per policy, and verify access is denied.

A sound workflow separates dedicated from shared resources, runtime identities from archive access, and routine decommissioning from emergency containment. State machines, idempotency, reconciliation, tombstones, and verification evidence let controllers handle timeouts, partial cleanups, legal holds, and service recreations without deleting new infrastructure or leaving old credentials alive.

**A service is truly decommissioned only when its dedicated identities and credentials have ended, surviving dependencies have owners, data obeys retention policy, and audits prove the final state.**
