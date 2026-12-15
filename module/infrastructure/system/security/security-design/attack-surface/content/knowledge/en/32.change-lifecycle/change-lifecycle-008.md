# Decommission service

In the **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE** module, this lesson belongs to the **Change and lifecycle** chapter. It guides how to retire and remove an unneeded service without leaving behind access points, identities, data, cloud resources, or operational dependencies. Decommissioning is a risky change: merely stopping a process without revoking related components leaves the old service able to generate attack surface through DNS, accounts, API keys, buckets, endpoints, pipelines, or unowned resources.

## 1. What is service decommissioning?

**Decommission service** is the controlled process of taking a service out of operation, handling related dependencies and assets, revoking access permissions, preserving required data, and verifying that the service no longer creates risk or disruption for other systems.

Several states should be distinguished:

- **Stop:** temporarily halting a process or instance; configurations, data, and the ability to restart remain.
- **Disable:** preventing a service from receiving requests or auto-starting, though resources and configs may still be retained.
- **Retire:** ceasing to offer a function or product; a transition, support, and data retention period may still apply.
- **Decommission:** completing controlled removal of operational components, connections, identities, and resources no longer needed.

A service may be replaced, consolidated, end-of-life, unused, or no longer aligned with the architecture. The reason for retirement must be recorded to determine which data must be retained, which service replaces it, and who is accountable.

Decommissioning does not mean deleting all data immediately. Logs, audit trails, backups, transaction records, or data retained under contract or law may need preservation for a defined period. Retention must have a clear purpose, access controls, timeframe, and protective measures.

## 2. Why are unused services still a risk?

An unused service is often poorly patched and lightly monitored, yet listeners, public IPs, DNS records, credentials, or access permissions may still exist. Attackers look for forgotten assets because they frequently lack clear owners and run outdated configurations.

| Leftover component | Risk |
|---|---|
| Public endpoint or load balancer | Legacy service can still be scanned or exploited |
| DNS record pointing to deleted resource | Dangling DNS or subdomain takeover if target can be re-registered |
| Service account, API key, token, or certificate | Old credentials can still access systems |
| Firewall rule, security group, or route | Leaves purposeless connection paths and creates a pivot point |
| Bucket, database, snapshot, or volume | Sensitive data persists outside owner and retention processes |
| Webhook, queue subscription, or scheduled job | Legacy tasks continue sending or receiving data, causing side effects |
| CI/CD pipeline, deployment manifest, or image | Service can be unexpectedly redeployed or old artifacts persist |
| Monitoring agent and integrations | False alerts, telemetry exposure, or unneeded integration accounts |
| Vendor account or OAuth application | Third party retains access after service termination |

An asset with no traffic over a short period is not necessarily unneeded. A service might run monthly, quarterly, serve emergency workflows, or be invoked only in special situations. Confirm with owners and dependencies before shutting down.

## 3. Defining scope and ownership

Before making changes, identify the exact service, environment, version, cloud account, cluster, region, domain, and owner. Do not rely solely on display names or a single server; a logical service may span many distributed components.

Minimum inventory required:

| Group | Items to identify |
|---|---|
| Service identity | Service ID, name, environment, version, business owner, and technical owner |
| Compute | VMs, containers, pods, serverless functions, processes, autoscaling groups, and runners |
| Network | Listeners, public/private IPs, load balancers, firewalls, security groups, routes, and peering |
| Naming | DNS A/AAAA/CNAME, hostnames, certificates, service discovery, and secondary domains |
| Identity | Users, service accounts, IAM roles, OAuth clients, API keys, tokens, certificates, and trust relationships |
| Data | Databases, schemas, buckets, volumes, caches, queues, backups, snapshots, and logs |
| Integration | API clients, webhooks, event subscriptions, message topics, partner endpoints, and SaaS connectors |
| Delivery | Repositories, pipelines, deployment manifests, IaC modules, container images, and packages |
| Operations | Monitoring, alerts, dashboards, runbooks, on-call, backup jobs, and scheduled tasks |
| Compliance | Retention, legal hold, audits, contracts, privacy, and customer obligations |

Every asset must have an owner or confirmer. If an owner cannot be identified, do not automatically delete resources; escalate to an orphan-asset investigation workflow and obtain authorized decisions.

## 4. Mapping dependencies before retirement

A service may be called by many components absent from initial architecture diagrams. Identify dependencies in both inbound and outbound directions:

- Which clients, mobile apps, frontends, API gateways, and partners call the service?
- Which services call APIs or read data from the service being retired?
- Do any batch jobs, crons, queue consumers, webhooks, or reconciliation jobs depend on it?
- Do DNS, service discovery, certificate pinning, or client configs reference the endpoint?
- Do pipelines redeploy the service or recreate related resources?
- Are there shared databases, shared storage, shared accounts, or shared network rules?
- Do business processes, reports, backups, audits, or incident investigations need the service's data?

Combine inventories, flow logs, API gateway logs, DNS queries, tracing, message broker metrics, repository searches, and owner interviews. Observation data must span a sufficiently long business cycle; seeing no traffic for one day does not prove zero dependencies.

Example dependency diagram:

```mermaid
flowchart LR
    C[Web client / Partner] --> G[API gateway]
    G --> S[Service planned for retirement]
    S --> D[(Database)]
    S --> Q[(Message queue)]
    J[Scheduled job] --> S
    S --> H[Third-party webhook]
    N[Replacement service] -. migration target .-> D
```

Before shutting down, migrate clients and jobs to the replacement service or confirm functionality has ended. Databases and queues may be shared; never delete them solely because one service retires.

## 5. Approvals and decommission plan

Decommissioning requires a change record containing scope, rationale, risks, migration plan, timing, approvers, and rollback method. Stakeholders may include service owner, application owner, platform/SRE, security, data owner, compliance/privacy, finance, and vendors.

The plan must specify:

1. The service and all in-scope assets.
2. Reason for retirement and replacement service or confirmation of no ongoing need.
3. List of clients, integrations, data flows, and dependencies to migrate or terminate.
4. Communication plan for users, partners, and operations teams.
5. Handling of data, backups, legal holds, and retention.
6. Sequence of disable, drain, revoke, remove, and verify.
7. Change timing, maintenance window, and stop criteria.
8. Residual risks, compensating controls, and risk acceptor if needed.
9. Rollback conditions and duration for retaining recovery capability.
10. Evidence to collect to confirm completion.

Do not perform irreversible resource deletion before the data owner confirms retention, data export, and legal holds. If dependencies remain unclear, pause destructive steps and continue investigating.

## 6. Safe decommission sequence

A reference workflow includes the following phases.

### Phase 1: Preparation and migration

- Confirm replacement service or business end-of-life plan.
- Migrate clients, API routes, DNS consumers, scheduled jobs, and webhooks to the new target.
- Migrate required data, verify integrity, and reconcile results.
- Update documentation, runbooks, monitoring, and support processes.
- Notify users, partners, and operations teams per plan.

### Phase 2: Controlled disablement

- Stop accepting new traffic via gateway, routing, or service discovery.
- Stop creating new transactions or jobs where appropriate.
- Drain active requests, queues, and workers; handle unfinished messages.
- Monitor errors, retries, dead-letter queues, and remaining traffic to the old endpoint.
- Retain rollback capability for the approved window.

### Phase 3: Revoking access and connections

- Revoke unnecessary service accounts, IAM roles, API keys, OAuth grants, tokens, certificates, and trust relationships.
- Remove old webhook subscriptions, partner integrations, queue bindings, and scheduled tasks.
- Remove related firewall rules, security groups, routes, NAT mappings, and listeners.
- Update or delete DNS records in a safe order to avoid dangling records.
- Revoke related administrative rights and vendor accounts.

### Phase 4: Data and resource handling

- Export or move data needing retention to a location with an owner and proper controls.
- Apply approved retention, legal hold, and deletion workflows.
- Delete or archive eligible databases, buckets, volumes, snapshots, and backups.
- Remove unused compute, containers, serverless functions, load balancers, public IPs, and cloud resources.
- Remove unneeded artifacts, images, deployment manifests, or pipeline triggers; retain release evidence per policy.

### Phase 5: Verification and change closure

- Verify the service has no unexpected active listeners or endpoints.
- Verify credentials are revoked and old principals retain no permissions.
- Confirm DNS, routes, firewalls, and public exposure leave no access paths.
- Verify data was migrated, retained, or deleted per policy.
- Verify clients, jobs, and integrations migrated to the replacement or terminated.
- Update inventory, ownership, CMDB, architecture diagrams, runbooks, and risk register.
- Store evidence, retest results, confirmer, and completion timestamp.

## 7. Managing data, backups, and retention obligations

Before deleting databases or storage, classify data and identify owners. Check:

- Which data must move to the replacement service?
- Which data must be kept for contracts, tax, audit, investigation, or legal hold?
- Which data can be deleted immediately and which must wait for retention expiry?
- Where do backups, snapshots, replicas, exports, caches, and third-party copies reside?
- Who can access retained copies and for how long?
- Does deletion require provider confirmation or certificates of destruction?

Encrypt stored data and manage keys throughout the retention period. If deleting via crypto-erasure, verify key scope, replicas, and recovery impact. Do not delete encryption keys or backups before confirming no recovery or retention obligations remain.

Logs and audit trails may need retention for post-retirement investigations. Separate audit data from the retired service's operational permissions, restrict access, and enforce policy retention. Do not retain data indefinitely simply because storage is cheap.

## 8. Revoking identities, secrets, and certificates

Credentials of an old service can remain usable after compute is shut down. List all related principals and secrets:

- Service accounts, IAM roles, workload identities, and trust policies.
- API keys, client secrets, OAuth refresh tokens, and delegated consents.
- SSH keys, certificates, mTLS identities, and service-specific signing keys.
- Database users, message broker credentials, and storage access keys.
- Webhook signing secrets and partner credentials.
- Admin accounts, automation users, and vendor accounts.

Revoke or disable credentials after migrating workloads and confirming no valid dependencies remain. If a secret is shared, do not delete it blindly; identify other consumers, rotate the secret, and update remaining systems. Check audit logs to confirm old credentials are no longer accepted.

Remove secrets from secret managers or repositories per process, while retaining necessary audit metadata such as secret ID, owner, revocation timestamp, and rotation status. Never place secret values in change records.

## 9. DNS, endpoints, and dangling resource risks

DNS and endpoints require careful handling because a stale record may point to a deleted cloud service or external resource that can be re-registered. This creates subdomain takeover risk or routes traffic to an uncontrolled destination.

Before removing endpoints:

1. Identify all related A, AAAA, CNAME, SRV, TXT, and wildcard records.
2. Check whether records are used by clients, certificate validation, email, service discovery, or partners.
3. Migrate consumers to the new endpoint and confirm no valid traffic remains.
4. Remove mappings at the load balancer, CDN, API gateway, or platform provider in the right sequence.
5. Delete unneeded DNS records and verify authoritative DNS and resolver caches per TTL.
6. Verify old hostnames no longer point to resources claimable by third parties.

Never leave a CNAME dangling to a released SaaS or cloud resource. If a hostname must be held to prevent reuse, point it to a controlled destination or use an approved reservation process; do not maintain an unowned open endpoint.

## 10. Firewall, cloud, and orchestration changes

Decommissioning can leave behind unexpected resources and rules if only VMs or containers are deleted. Review the entire control plane:

- Security groups, firewall policies, network ACLs, route tables, peering, and private endpoints.
- Public IPs, NAT gateways, load balancers, target groups, ingresses, and service exposures.
- Kubernetes Deployments, StatefulSets, Services, Ingresses, CronJobs, Secrets, ConfigMaps, ServiceAccounts, and NetworkPolicies.
- Serverless functions, event triggers, queue subscriptions, API gateway routes, and scheduled events.
- Container registries, image tags, artifacts, autoscaling configurations, and deployment controllers.
- Monitoring agents, alerts, dashboards, log pipelines, and backup schedules.

Apply changes in the source of management—such as IaC, Helm charts, or configuration management—to prevent resources from being recreated. After deletion, check for drift and run inventory scans to detect orphaned resources. For shared resources, remove only the rules or components belonging to the retired service.

## 11. Example: decommissioning an internal API

An old API is replaced by a new service. The old API runs in containers within a cluster, with an internal hostname, OAuth client, service account, queue subscription, and dedicated database schema. A batch job still calls the API at month-end.

**Survey:** inspect access logs and tracing across a monthly cycle, confirming the batch job is the final consumer. The owner migrates the job to the new API, runs tests, and reconciles results. Data in the old schema has retention defined and an archival plan.

**Disable:** update the gateway to stop routing new requests to the old API after consumer migration. Stop the queue subscription, drain messages, and observe requests to the old hostname. Keep the deployment scaled to zero during the approved rollback window.

**Revoke:** revoke the old API's dedicated OAuth client and service account, delete related certificates and secrets, and remove NetworkPolicy rules serving only the old service. Verify the batch job and clients no longer use old credentials.

**Cleanup:** archive the schema per retention, delete the deployment and service, remove the DNS record after confirming no consumers remain, and delete images and pipeline triggers per policy. Do not delete the shared database cluster.

**Verification:** scan inventory and cluster to confirm no old pods, services, ingresses, accounts, or endpoints remain. Check audit logs showing rejected credentials, removed DNS records, and removed API gateway routes. Save results, obtain owner sign-off, and close the change record.

Example execution checklist:

```text
service: legacy-internal-api
replacement: api-v2
change: CHG-2026-0184

preconditions:
  - all_consumers_migrated: verified
  - monthly_batch_job: migrated_and_tested
  - data_retention: approved
  - rollback_window: approved

disable:
  - stop_new_requests: complete
  - drain_queue: complete
  - observe_old_endpoint: no_valid_traffic

revoke:
  - oauth_client: revoked
  - service_account: disabled
  - certificate: revoked
  - obsolete_network_rules: removed

cleanup:
  - deployment_and_service: removed
  - dns_record: removed_after_consumer_check
  - old_schema: archived_per_retention

verification:
  - inventory_scan: no_orphaned_service_assets
  - endpoint_test: old_endpoint_unavailable
  - replacement_test: passed
  - owner_signoff: recorded
```

This is an illustrative example. Actual sequence and status must be confirmed in the deployment environment; never treat a checklist as automated evidence without test results.

## 12. Rollback and handling incidents during retirement

Rollback is viable only when recovery conditions are defined and necessary components are retained for the approved window. Before deleting data or irreversibly revoking credentials, define the point of no return and require owner confirmation.

Stop or rollback conditions may include:

- Critical consumers still call the old endpoint.
- Migrated data is incomplete or fails reconciliation.
- Replacement service fails availability or correctness criteria.
- Queues still hold unprocessed messages or incomplete transactions.
- Out-of-scope change impacts are detected.
- Audit or monitoring systems are insufficient to verify state.

If unauthorized use of old credentials or access to orphaned resources is detected, switch to the incident response process. Preserve logs, determine data scope, revoke credentials, isolate endpoints, and assess potential compromise. Do not destroy evidence during cleanup.

## 13. Testing and verification after decommissioning

Close the change only with verification evidence from the live environment. Checks should include:

1. Scan inventory to confirm compute, listeners, endpoints, and public IPs belonging to the service are removed or transferred to a new owner.
2. Attempt to access the old endpoint from permitted zones; the endpoint must no longer serve unplanned functionality.
3. Inspect DNS and certificates to confirm old hostnames no longer point to claimable resources.
4. Verify old service accounts, API keys, OAuth clients, tokens, and certificates are revoked.
5. Check firewalls, security groups, routes, ingress, and egress rules retain no unnecessary broad permissions.
6. Confirm queues, webhooks, scheduled jobs, event triggers, and partner integrations are migrated or disabled.
7. Reconcile migrated, archived, or deleted data; verify retention and legal holds.
8. Confirm backups, snapshots, replicas, and logs are handled per policy.
9. Verify IaC, pipelines, and deployment controllers cannot unexpectedly recreate the service.
10. Verify replacement service, monitoring, and runbooks operate normally.
11. Review cloud resources, registries, and vendor accounts for orphaned assets.
12. Collect owner sign-off, change evidence, and retest results.

## 14. Decommission service checklist

- [ ] Retirement reason, service owner, technical owner, and change approval exist.
- [ ] Compute, network, DNS, identity, data, integrations, and delivery pipelines are inventoried.
- [ ] Consumers, dependencies, and business cycles are mapped.
- [ ] Replacement or business termination is confirmed and tested.
- [ ] Data, backups, retention, and legal holds have data owner decisions.
- [ ] Disable, drain, revoke, cleanup, and verification plan exists.
- [ ] Consumers and jobs are migrated; no valid traffic reaches the old endpoint.
- [ ] Credentials, certificates, roles, OAuth grants, and vendor access are revoked.
- [ ] DNS, public endpoints, firewalls, routes, and cloud resources are safely handled.
- [ ] Queues, webhooks, event triggers, and scheduled tasks are migrated or disabled.
- [ ] IaC, pipelines, images, and deployment controllers will not unintentionally recreate the service.
- [ ] Logs and evidence required for retention are preserved per policy.
- [ ] Rollback window and stop conditions are defined prior to the change.
- [ ] Inventory, CMDB, diagrams, runbooks, and monitoring are updated.
- [ ] Retesting confirms no remaining access points or orphaned resources.
- [ ] Owner sign-off and completion evidence are stored in the change record.

## Conclusion

Decommissioning a service removes both functionality and its associated operational traces and access permissions. Inventory and map dependencies before shutting down, migrate consumers, handle data per retention, revoke credentials, clean up endpoints and infrastructure, and verify no orphaned resources or unexpected access paths remain. Following a change plan with rollback and evidence reduces the attack surface without disrupting other services.
