# Tracking Expiring Certificates, Licenses, and Credentials

Digital certificates, software licenses, and credentials all have expiration dates or lifecycles that must be managed. An expired TLS certificate can cause clients to reject connections; an expired license can lock a feature or violate terms of use; an expired API key or client secret can break integration authentication. These expirations often strike right when systems need to serve requests, run batches, release versions, or recover from an incident.

Tracking expiration dates is therefore a routine operational activity. The organization must know which assets are in use, which source provides the actual expiration date, who is accountable, how much lead time is needed for renewal or rotation, where alerts are routed, and how post-change verification is performed. A spreadsheet listing expiration dates without owners, discovery of new assets, or handling procedures still leaves significant risk.

In the DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS module, this activity supports pre-production readiness and post-go-live sustainability. Tracking must connect with service ownership, dependency maps, secret management, vendor support, change control, alerting, and runbooks. The goal is to resolve items before expiration causes disruption, while also being able to respond safely if renewal or rotation does not go as planned.

## 1. Distinguishing Certificates, Licenses, and Credentials

These three asset groups all have expiration dates, yet operate with different mechanisms and impacts.

- **Digital certificate:** binds an identity to a public key and is issued by a CA or PKI system. Examples: TLS server certificate, client certificate for mTLS, code-signing certificate, document-signing certificate, or federation certificate.
- **License/entitlement:** right to use software, features, subscriptions, or services per terms and duration. Examples: commercial software license, SaaS subscription, database support entitlement, license server token, or certificate/seat entitlement.
- **Credential:** data or mechanism proving identity to access a system. Examples: password, API key, OAuth client secret, service account key, SSH key, database credential, signing key, or token.
- **Secret:** a confidential value used in authentication, encryption, signing, or integration. A credential is typically a type of secret; not every secret is a credential.
- **Token:** information issued after or during authentication. Access tokens usually have short TTLs; refresh tokens, signing keys, or client secrets have different lifecycles and revocation methods.

Distinguish expiration dates from other milestones:

| Milestone | Meaning | Operational action |
|---|---|---|
| Not before / valid from | Time when a certificate becomes valid | Do not deploy before this time; check clock skew |
| Not after / certificate expiry | Time when a certificate expires | Renew and deploy replacement before the deadline |
| License/subscription end date | Time when usage or support rights end | Verify renewal, grace period, and expiry consequences |
| Credential expiry | Time when a credential is no longer accepted | Generate and distribute replacement per rotation plan |
| Token expiration | Time when a specific token’s TTL expires | Refresh or request a new token per protocol |
| Key rotation date | Policy milestone requiring key replacement | Execute overlap, migrate consumers, and retire old key |
| Contract renewal date | Milestone requiring contract renewal decision | Procurement/business owner acts before deadline |

Do not apply one generic process to all three groups. Certificates require checking chains, SANs, issuers, and trust stores; licenses require checking entitlements, terms, and billing status; credentials require controlling secret stores, consumers, rotation, and revocation.

## 2. Defining Asset Tracking Scope

Do not track only public website certificates or API keys self-reported by application teams. Assets can live in load balancers, ingress controllers, service meshes, databases, message brokers, VPNs, CI/CD, cloud accounts, vendor endpoints, devices, desktop apps, build agents, or legacy systems.

### Discovery sources

- Certificate inventories, CA/PKI portals, and certificate transparency/issuance records appropriate to organizational scope.
- DNS zones, domain registrars, CDNs, WAFs, load balancers, ingresses, and API gateways.
- Kubernetes Secret metadata, cert-manager, service meshes, and trust stores.
- Cloud certificate managers, KMS, secret managers, and identity providers.
- Repositories, deployment manifests, Terraform/state, Helm charts, and CI/CD variable references.
- Databases, brokers, LDAP, VPN, SSH bastions, and internal service endpoints.
- SaaS admin portals, license servers, procurement systems, and contract registers.
- Vendor support portals, subscription/billing accounts, and renewal notices.
- Service catalogs, CMDBs, dependency maps, runbooks, and incident histories.
- Security scanners, configuration scanners, and endpoint management.
- Application owners, platform teams, security, procurement, finance, and vendor management.

### Scope to cover

- Public-facing certificates and internal TLS certificates.
- mTLS client/server certificates and service-to-service trust certificates.
- Root/intermediate CAs, trust bundles, and certificate pinning dependencies.
- Code-signing, package-signing, document-signing, and federation certificates.
- Domains, DNSSEC, VPN, device, email signing, or other service-impacting certificates.
- Commercial licenses, subscriptions, support entitlements, feature entitlements, and license servers.
- API keys, OAuth client secrets, database passwords, service account keys, SSH keys, and vendor integration credentials.
- KMS/HSM keys and signing/encryption keys under rotation policies.
- Short-lived tokens or credentials where alerting mechanisms apply.

Not every short-lived access token needs its own pre-expiry alert. Monitor the root credential, refresh path, issuer health, and token acquisition failures; track individual token instances only when operationally required.

## 3. Establishing an Inventory with Owners and Dependencies

Each asset must have a stable ID, asset type, usage scope, expiration date from a reliable source, and accountable owner. The inventory must link assets to services, environments, dependencies, and renewal/rotation procedures.

### Minimum fields

| Field | Contents |
|---|---|
| Asset ID | Unique identifier; do not use the secret itself as the ID |
| Asset type | Certificate, license, credential, token, or key |
| Name/purpose | Human-readable name and purpose |
| Issuer/provider | CA, license publisher, identity provider, or secret issuer |
| Serial/fingerprint/reference | Certificate serial or fingerprint; license/contract reference; secret reference without raw value |
| Subject/SAN | Identity and hostnames covered by the certificate |
| Service/consumer | Services, applications, endpoints, or workloads using it |
| Environment/region | Production, staging, development, region, or tenant |
| Owner | One accountable owner and backup |
| Technical operator | Team authorized to deploy, rotate, or verify |
| Validity/expiry | Not-before, not-after, expiry, or contract end date |
| Renewal/rotation lead time | Time for preparation, approval, testing, and rollout |
| Source of truth | CA portal, secret manager, license portal, or contract system |
| Dependency/runbook | Link to dependency map and operating procedure |
| Alert route | Group receiving alerts and escalation |
| Last verified | Date, person, and source of last verification |
| Status | Active, pending renewal, rotated, revoked, retired, unknown |
| Evidence | Links to checks, change records, and verification results |

Never store private keys, passwords, API keys, client secrets, refresh tokens, or raw credential values in the inventory, tickets, or dashboards. Store only references to a secret manager or dedicated access-controlled system.

### Owner and backup

The owner must have authority to coordinate renewal or rotation, know the affected services, and mobilize relevant teams. For critical assets, define a backup owner and after-hours coverage. If the owner is a team, there must be a clear queue or role identifying who takes responsibility.

### Many-to-many relationships

One certificate may serve multiple endpoints; one service may depend on multiple certificates and credentials. One license may cover multiple instances or accounts. Inventory must capture this mapping rather than tying an asset to only a single service. When changing an asset, operators can query all affected consumers.

## 4. Defining Sources of Truth and Verifying Expiration Dates

Expiration dates must come from authoritative sources, not manual notes or dates estimated at deployment time.

Example sources:

- Certificate: certificate object from the endpoint, CA portal, certificate manager, or PKI inventory.
- License: license portal, verified license file, license server, or contract/order form.
- Credential: secret manager metadata, identity provider, credential registry, or API management portal.
- Domain/DNS: registrar and DNS provider.
- Contract/support: procurement/contract repository and vendor account portal.

Distinguish the date in inventory from what systems actually use. A portal may have issued a new certificate while the load balancer still serves the old one. A secret manager may have updated to a new version while workloads have not reloaded. A license may be renewed in the portal while an offline license server has not received the entitlement.

### Two-sided verification

1. Confirm the asset in the source of truth.
2. Inspect which asset endpoints, workloads, or consumers are actively using.
3. Compare serial/fingerprint/version/reference and expiry.
4. Confirm environment, hostname, account, and region.
5. Record timestamp, source, verifier, and discrepancies.
6. If mismatched, create a finding and determine which is currently serving production.

Do not mark an asset renewed solely because a new version was generated. Confirm consumers actually use the new version and no longer depend on the expiring one.

## 5. Calculating Pre-Expiration Lead Time

The expiration date is the final deadline, not the date to start work. Lead time is needed for detection, approval, purchasing, issuance, testing, deployment, propagation, and rollback.

### Renewal/rotation window

Determine for each asset type:

- Vendor/CA processing time.
- Procurement/Finance approval time.
- Subject, domain, or entitlement validation time.
- Staging test duration.
- Rollout time across all replicas/regions/consumers.
- Propagation or cache refresh waiting time.
- Overlap time for both old and new credentials to remain valid.
- Rollback and incident handling buffer.
- Buffers for holidays, freeze windows, and after-hours dependencies.

For example, a certificate expiring in 45 days may need renewal started earlier if domain validation, approvals, or multi-region rollout take several days. An enterprise license may need procurement lead time longer than technical renewal. Do not apply a single fixed day count to every asset type.

### Multi-stage alert thresholds

Milestones can be defined by percentage or days remaining, depending on asset type and lead time:

- **Early warning:** enough time for the owner to plan and open requests.
- **Action required:** requires a ticket, approver, renewal/rotation plan, and deployment schedule.
- **Urgent:** requires escalation to owner and manager; confirm execution plan before deadline.
- **Critical/expired:** asset has expired or lacks time for standard process; activate incident/runbook.

An illustrative example for a short-lead-time certificate: alerts at 30, 14, 7, and 2 days prior to expiry. Adjust thresholds to organizational criticality and workflows, not as a mandatory fixed standard.

## 6. Tracking Digital Certificates

Certificates can expire, be revoked, mismatch hostnames, miss intermediate chains, use deprecated algorithms, or fail consumer trust. Checking Not After alone is insufficient.

### Attributes to track

- Subject and Subject Alternative Name (SAN).
- Issuer and certificate chain.
- Serial number and fingerprint.
- Not Before and Not After.
- Key algorithm, key size, and signature algorithm per policy.
- Extended Key Usage and Key Usage.
- Hostname/endpoint or client identity represented by the certificate.
- Environment, region, listener, ingress, or workload.
- CA/root trust dependency.
- OCSP/CRL or revocation status mechanism if applicable.
- Renewal method and auto-renewal status.
- Consumer reload/restart behavior.
- Certificate pinning or trust bundle dependencies.
- Private key location and managing owner.

### Checking live endpoints

For TLS endpoints, check the certificate chain and hostname from an actual client perspective. Check across different regions, load balancers, ingresses, or replicas if multiple TLS termination points exist. One node may have updated while another still serves the old certificate.

For mTLS, check both server and client certificates, trust anchors, client identity mapping, and reload capability on both sides. Changing a client certificate may require updating an allowlist or trust store at a vendor.

### Certificate chains and trust stores

A new certificate may be valid at the CA yet still be rejected by clients due to a missing intermediate, untrusted root CA, or chain differing from policy. When a CA changes, check trust stores across runtimes, container base images, JVMs, proxies, agents, and relevant devices.

If certificate pinning is used, changing a certificate or public key can cause older clients to reject connections. Plan pin overlap and update clients before retiring old pins per design.

## 7. Safe Certificate Renewal and Deployment

Renewal involves issuing the new certificate, verifying its contents, deploying to all consumers, and verifying endpoints. Auto-issuance does not equal successful auto-deployment.

### Reference procedure

1. Identify the expiring certificate, owner, and all consumers.
2. Verify domain/identity validation, SAN, EKU, key algorithm, and policy.
3. Determine CA, issuance method, and required approvals.
4. Generate a key pair per policy; avoid reusing private keys if policy mandates a new key.
5. Submit CSR or use the approved issuance mechanism.
6. Verify certificate, chain, validity, hostname, and fingerprint.
7. Store the private key in a secret manager/HSM or managed location.
8. Deploy the new certificate per rollout plan and change window.
9. Reload/restart properly if consumers require it.
10. Verify live endpoints from multiple regions or appropriate clients.
11. Confirm all replicas and integrations use the new certificate.
12. Keep the old certificate during the overlap window if needed for rollback and permitted by policy.
13. Revoke or retire the old certificate after all consumers have migrated.
14. Update inventory, change record, new expiry, and evidence.

### Do not check only web browsers

Certificates may be used by service-to-service calls, database clients, brokers, webhook senders, agents, mobile applications, or batch integrations. Check critical consumers, not just the main website.

### Rollback

Rollback requires verifying the old certificate is still valid, its private key remains protected, and the CA has not revoked it. If the old certificate is expired or revoked, do not revert to it. You may need to issue a new certificate or shift to a backup endpoint per runbook.

## 8. Automating Certificate Discovery and Renewal

Automation reduces reliance on manual reminders but requires monitoring the automation itself.

Mechanisms may include:

- ACME clients and certificate automation.
- cert-manager or equivalent controllers in Kubernetes.
- Cloud certificate managers.
- Load balancer/API gateway certificate integrations.
- PKI enrollment agents.
- Endpoint- and network-scoped certificate discovery/scanning.
- CMDB/service catalog synchronization.
- Renewal pipelines with approval and deployment gates.

### What to monitor

- Certificate discovery coverage: which endpoints were scanned vs. unscanned.
- Renewal attempts, success/failure, and time to expiry.
- CA/API availability and rate limits.
- Domain validation challenges and DNS permissions.
- Secret writes and consumer reloads.
- Deployment success across each replica/region.
- Certificate mismatches between source of truth and endpoints.
- Automation credential and controller certificate expiry.
- Alert delivery and owner acknowledgment.

### Automation failures

If a renewal job fails, alert based on remaining time and provide a controlled manual fallback. If automation auto-issues a new certificate without reloading the service, the endpoint can still expire. If a pipeline deploys the wrong certificate or key, rollback and incident response are required.

Never let renewal automation run with non-expiring credentials or broad unreviewed admin permissions. Automation has its own owner, runbook, audit, and testing like a production component.

## 9. Tracking Licenses and Entitlements

Licenses may be governed by subscription, seat, instance, core, node, feature, usage volume, or support duration. Expiration can halt software, switch it to read-only, restrict features, remove update rights, or block opening support cases. Exact behavior depends on product and contract.

### Information to record

- Vendor, product, edition, and version.
- License type: subscription, perpetual with maintenance, node/core/seat-based, usage-based, or feature entitlement.
- Contract/order/tenant/account reference.
- License key reference or license server endpoint; do not store raw keys.
- Start date, expiry/renewal date, and grace period if confirmed by terms.
- Licensed vs. actively used seats/nodes/cores/instances.
- Dependent features or workloads.
- Production/staging scope and region.
- Support tier, maintenance entitlement, and upgrade rights.
- Renewal owner, Procurement/Finance contact, and budget reference.
- How the license is checked: online portal, license server, offline file, or signed entitlement.
- System behavior upon license expiration.
- Renewal, update, and verification procedures.

### Distinguishing license expiry from support expiry

A perpetual license may continue running while maintenance/support entitlement expires; a subscription may stop or restrict features upon expiration. Do not infer behavior from the license name. Read the terms and confirm with the vendor or contract owner.

### Grace periods

Record a grace period only when confirmed by contract or official documentation. Do not assume a license is still valid simply because the product keeps running. Grace periods may apply differently to renewals, offline activation, or license server outages.

### License servers

For products requiring a license server, monitor both license entitlement and connectivity to the server. A valid license with an unreachable server can cause applications to fail license checks. Check DNS, network, firewalls, clocks, certificates, and failover for the license service.

## 10. Safe License Renewal and Verification

License renewal requires coordinating technical teams, Procurement, Finance, Legal, and business owners where applicable. Do not wait until the expiration date to confirm budget or purchasing authority.

Procedure:

1. Check product, edition, scope, usage, and expiry from the portal/contract.
2. Identify dependent features and services; classify criticality.
3. Assess actual seat/node/core/usage and forecasted demand.
4. Confirm support/maintenance entitlement and renewal terms.
5. Open a renewal request early enough for Procurement/Finance processing.
6. Confirm quote, order form, legal terms, and approver.
7. Complete renewal through an organization-owned account.
8. Obtain new entitlement or update the license server/file per instructions.
9. Check license status from the application/portal/license server.
10. Test critical features, nodes/instances, and the support portal.
11. Record contract reference, new expiry, verifier, and evidence.
12. Track invoices, seat reconciliation, and unused licenses per policy.

Never put license keys into tickets or chat. If a license file must be updated, use approved distribution channels and secret/config management.

## 11. Tracking Expiring Credentials and Secrets

Credentials may expire by configuration, policy, or rotation schedule. Some credentials lack automatic expiration yet still require periodic replacement or rotation after a risk event.

### Credential types

- API keys and webhook secrets.
- OAuth client secrets, signing keys, and refresh tokens.
- Service account passwords or key pairs.
- Database user/password and connection credentials.
- SSH keys, deploy keys, and certificate-based identities.
- Cloud access keys or workload identity configurations.
- VPN/shared integration credentials.
- Vendor support accounts or machine-to-machine credentials.
- Encryption/signing keys and KMS/HSM key versions.

### Metadata to track

- Secret/credential reference and secret manager path.
- Principal, application, or integration using it.
- Owner, backup owner, and consumer list.
- Credential type and authentication flow.
- Created/activated date, expiry, and rotation due date.
- Last rotated and last used if supported by the system.
- Rotation policy, overlap window, and revocation method.
- Source of truth and distribution mechanism.
- Dependency/runbook and alert route.
- Last verification and audit reference.

Never record secret values, password hashes, private keys, or tokens in inventory. Never put secrets into logs, screenshots, command history, environment dumps, or incident reports.

### Expiry and rotation policies

A credential may have no hard expiry yet still require rotation by policy, after personnel departure, upon detected exposure, after trust boundary changes, or for compliance. Track both provider-enforced expirations and policy-driven rotation due dates.

## 12. Non-Disruptive Credential Rotation

Rotation requires coordinating the secret issuer, secret store, and every consumer. Updating the value in a secret manager does not guarantee workloads are using the new value.

### Overlap model

If the provider supports two concurrent credentials:

1. Create a new credential with minimal scope.
2. Store it in the secret manager under a new version.
3. Update consumers via canary or controlled rollout.
4. Verify requests succeed and audits record the new principal.
5. Monitor error rate, authentication failures, and consumer lag.
6. Migrate all remaining consumers.
7. Confirm zero remaining usage of the old credential.
8. Revoke the old credential.
9. Update inventory and next rotation date.

### When the provider allows only one credential

Assess a downtime window or use a provider-supported transition mechanism. You may create a new principal, update consumers, verify, and then revoke the old principal. If overlap is impossible, you need a change window, rollback/contingency plan, and dependency owner confirmation.

### Tokens and caches

Consumers may hold credentials in memory, connection pools, sidecars, or caches. Define the reload method: restart, signal, hot reload, token refresh, or reconnect. Track all replicas and background workers; infrequent jobs may still use old credentials hours after rollout.

### Revocation and verification

After rotation, confirm the old credential is revoked or invalidated per policy. If the old credential is still accepted, inventory must not mark rotation complete. Check usage/audit logs to catch missed consumers.

## 13. Managing Encryption and Signing Keys

KMS/HSM keys have their own lifecycle: creation, activation, rotation, disabling, revocation, archiving, and destruction. Do not equate key rotation with changing an API password.

Record:

- Key ID/version, algorithm, and purpose.
- KMS/HSM/provider and region.
- Key owner and workloads/consumers.
- Rotation policy and next rotation date.
- Encryption/signing dependencies.
- Key version used to encrypt data or sign artifacts.
- How consumers obtain new keys.
- Ability to decrypt/verify using old keys.
- Backup/escrow and recovery policies if permitted.
- Approval, audit, and destruction requirements.

### Encryption keys

When rotating an encryption key, ensure old data can still be decrypted. Many systems use envelope encryption: data encryption keys are protected by a key encryption key. Define rewrapping, re-encryption, key version metadata, and retention duration for old keys.

### Signing keys

When rotating a signing key, verifiers must trust the new public key before signers begin issuing new signatures. Maintain key overlap or a JWKS key set per protocol; retain the old public key long enough to verify valid existing artifacts/tokens. Do not delete the old key before the verification window ends and policy allows.

### Destruction

Key destruction can be irreversible and permanently remove the ability to decrypt data or verify signatures. Execute only after approvals, dependency checks, retention/legal reviews, and evidence that the key is no longer needed.

## 14. Designing Expiration Alerts

Alerts must reach the right owner early enough to act. An alert stating only “certificate expires soon” without endpoint, owner, environment, or runbook is hard to act on.

### Alert contents

- Asset ID and asset type.
- Affected name/service/component/consumer.
- Environment, region, hostname, or account reference.
- Expiry/rotation due date and remaining time.
- Source of truth and last verified.
- Owner and backup.
- Criticality and impact statement.
- Renewal/rotation ticket or change reference.
- Runbook and escalation path.
- Current automation/renewal status.
- Required action and next checkpoint.

Never include secret values, private keys, license keys, or sensitive data in alerts.

### Reference alert levels

| Level | Illustrative condition | Action |
|---|---|---|
| Info / Early | Sufficient time remaining per lead time | Create/review plan, confirm owner and source |
| Warning | Reached milestone to begin renewal or rotation | Open ticket, confirm approver and schedule |
| High | No plan or unconfirmed renewal near deadline | Escalate to owner/manager, lock change window |
| Critical | Expiring within emergency window, renewal/rotation failed, or expired | Trigger runbook/incident per impact |

Configure day thresholds separately for certificates, licenses, credentials, and keys. Do not fire high-severity alerts based solely on day counts if the asset is retired or has no consumers; however, decommission evidence is required before removing from monitoring.

### Preventing alert fatigue

- Group alerts by asset and owner.
- Do not create a new alert on every scan if state has not changed.
- Use time-bound suppression while a ticket/change is in progress, without deleting the underlying expiry signal.
- Send separate reminders for overdue actions.
- Re-alert when renewal fails, expiry crosses a severity tier, or the owner does not acknowledge.
- Monitor notification pipeline delivery failures.
- Route to backup when the owner is absent.
- Provide an overview dashboard for multiple assets sharing a service.

## 15. Building Dashboards and Operational Metrics

Dashboards should help owners see which assets are expiring, where impact lies, and whether actions are progressing.

Metrics to track:

- Active asset count by type and criticality.
- Certificates/licenses/credentials expiring within 7/14/30/60/90 days per policy.
- Percentage of assets with owner and backup.
- Percentage of assets with verified expiry/source.
- Count of assets undetected by inventory scans.
- Renewal/rotation success rate.
- Number of automated renewal failures.
- Endpoints serving a different certificate than inventory.
- Consumers still using old credentials after rotation.
- License seats/nodes exceeding or nearing entitlement.
- Overdue actions count and days overdue.
- Incidents related to certificate, license, or authentication expiry.
- Percentage of alerts acknowledged within SLA.
- Percentage of critical assets with runbooks and tested recovery paths.

### Dimensions and cardinality

Use controlled-value dimensions such as asset type, service, environment, region, owner team, and severity. Avoid putting secret values, tokens, or unique fingerprints into metric labels if cardinality can grow unbounded. Fingerprints/references belong in logs or dashboard details.

### Metrics not to use in isolation

A high asset renewal rate does not prove no assets were missed. Measure coverage across multiple discovery sources and compare live endpoints with inventory. A green dashboard may reflect only assets that were registered.

## 16. Routine Operational Cadence

Tracking activities should have a clear cadence tied to service ownership.

### Daily or per scan schedule

- Check new expiry alerts and renewal/rotation failures.
- Review critical assets inside the emergency window.
- Check alert delivery and owner acknowledgment.
- Check endpoint certificate mismatches or abnormal authentication failures.
- Identify blocked or nearly overdue actions.
- Escalate production-impacting assets lacking a plan.

### Weekly

- Review assets entering the renewal window.
- Confirm owners, backups, tickets, and approvers.
- Check contract/license renewals awaiting Procurement.
- Review certificate/credential discovery coverage.
- Check assets with zero consumers or stale records.
- Track overdue actions and cross-team dependencies.

### Monthly or per policy cadence

- Reconcile inventory with CAs, secret managers, cloud accounts, license portals, and service catalogs.
- Review credential/key rotation due dates.
- Check support entitlements, license usage, and renewal forecasts.
- Review certificate authorities, trust stores, and algorithm policies.
- Audit access permissions to secret/certificate/license repositories.
- Verify owners and contacts after personnel changes.
- Review expiry-related incidents and near misses.
- Update runbooks, thresholds, and escalation paths.

### Trigger-based

Review immediately upon:
- New services, endpoints, domains, accounts, or integrations.
- Changes to vendors, CAs, identity providers, or licensing models.
- Deployment/architecture migrations.
- Security incidents or credential exposures.
- Owner team departures or role changes.
- API, certificate chain, or trust store deprecations.
- Contract renewals, support tier changes, or vendor notices.
- Change freezes or planned maintenance overlapping renewal windows.

## 17. Runbook for Handling Expiring Assets

The runbook must guide on-call staff from alert to verified completion.

1. Open the alert and confirm Asset ID, asset type, service, environment, and expiry.
2. Check the source of truth and last verified; do not trust the alert date if mismatched.
3. Identify owner, backup, criticality, and consumer list.
4. Check existing tickets/changes to avoid duplicate actions.
5. Confirm renewal/rotation procedure and required approvals.
6. Evaluate remaining time against lead time, change freezes, and rollout scope.
7. Execute renewal/rotation per asset type and policy.
8. Verify the new version before deployment: identity, scope, validity, entitlement, or permissions.
9. Roll out via canary/region/consumer where appropriate.
10. Verify all consumers actually use the new version.
11. Monitor service health, authentication failures, handshake errors, and business transactions.
12. Revoke the old version when safe and permitted by policy.
13. Update inventory, new expiry, last rotated, owner, and evidence.
14. Close the action once acceptance criteria pass; if failed, open an incident/escalation.

### Stop conditions

Stop and escalate if:
- Target asset/consumer or environment cannot be confirmed.
- Proper permissions/approvals are lacking.
- New certificate fails SAN, chain, or trust policy.
- License scope/entitlement does not match workload.
- New credential fails for some consumers.
- Rotation risks losing decrypt/verify capability.
- Old version is already revoked or cannot be rolled back.
- Signs of credential compromise or unauthorized access appear.

Never perform emergency changes using shared accounts or pass secrets via chat.

## 18. Handling Expired or Service-Disrupting Assets

When a certificate, license, or credential expires and impacts production, follow the service’s incident process.

### Response sequence

1. Identify asset type and confirm expiration timestamp from a reliable source.
2. Identify affected services, endpoints, consumers, tenants, and regions.
3. Assess impact, severity, data integrity, and security implications.
4. Engage owner/on-call and incident command if severity warrants.
5. Check replacement status, renewal state, and why it was not deployed.
6. Select safe mitigation: renew/reissue, update trust, rotate credential, restore entitlement, or fallback.
7. Execute changes under proper permissions and approvals; document decisions.
8. Verify endpoint/auth/license checks and business transactions.
9. Monitor error rates, latency, retries, queue backlog, and slow-reloading consumers.
10. Check whether the old credential was exposed or revoked due to a security event.
11. Update users/support per incident communication policy.
12. Record timeline, root cause, missed alerts, ownership, and corrective actions.

### Expired certificates

Do not disable TLS validation or bypass hostname/chain verification as a temporary workaround. Issue or deploy a valid certificate, verify chain/trust, and validate all endpoints. If pinning or mTLS is involved, coordinate both sides.

### Expired credentials

Use the secure re-issuance and distribution process. Never restore an old credential if it was revoked due to compromise. Check consumers, caches, connection pools, and background jobs that have not picked up the new secret.

### Expired licenses

Verify entitlements, billing, accounts, and terms. Do not assume a grace period or alter system clocks/license files to bypass expiration. Work with the contract owner/vendor per approved processes and evaluate restricted features.

## 19. Change Management, Approvals, and Evidence

Renewal/rotation can alter trust, access, or runtime behavior and therefore needs a change record commensurate with risk.

A change record should document:

- Asset ID and affected services.
- Renewal/rotation reason and expiry deadline.
- Current version/reference and target version/reference.
- Owner, implementer, and approver.
- Consumer list and deployment scope.
- Pre-checks, validation, and rollback/contingency plan.
- Change window and communication plan.
- Canary and rollout results.
- Post-checks, monitoring window, and acceptance criteria.
- Time of revoking/retiring the old asset.
- Evidence links and inventory update.

Never record private keys, secret values, license keys, or raw tokens in the change record. Record secret versions/references and audit event IDs.

### Separation of duties

For high-impact operations, requester, approver, and implementer may need separation per policy. JIT access or break-glass must have time limits, auditing, and post-use reviews. An expiry alert does not automatically authorize bypassing change control.

## 20. Testing Tracking and Rotation Procedures

Test not only the renewal action itself, but also discovery, alert routing, and verification across all consumers.

| Scenario | What to verify |
|---|---|
| Expiring certificate | Discovery locates the exact asset and alerts the owner |
| Endpoint serving old certificate | Mismatch is detected even when portal shows a new certificate |
| Certificate wrong SAN/chain | Validation blocks the rollout |
| Intermediate CA change | Trust stores and client compatibility are checked |
| mTLS client certificate expiry | Both client and server paths have owners/runbooks |
| Renewal automation failure | Alert fires, bounded retry runs, and fallback exists |
| New secret manager version | Consumers actually reload the new credential |
| One replica retains old credential | Dashboards/telemetry detect unmigrated consumers |
| Provider lacks overlap support | Cutover and contingency are rehearsed |
| Expiring license | Owner/Procurement receive alerts and entitlement is verified |
| License server unreachable | Network outage is distinguished from license expiry |
| Revoked credential | Consumers fail safely with an incident path |
| Encryption key rotation | Old data remains decryptable per policy |
| Signing key rotation | Verifiers trust the new key and still validate existing artifacts |
| Owner fails to acknowledge alert | Backup/escalation activates |
| Retired asset | Discovery produces no false alerts and has decommission evidence |

### Pass/fail criteria

- Inventory has coverage and owners for critical assets.
- Expiry is pulled from the source of truth and reconciled against live consumers.
- Alerts reach the right owner/backup before lead time.
- Renewal/rotation has approval, runbook, and rollback/contingency.
- New version is tested before rollout.
- All critical consumers use the new version post-rollout.
- Old version is retired/revoked at the right time.
- No secrets are exposed in logs, tickets, dashboards, or evidence.
- Alerts, automation, and audits are inspectable.
- Runbook has clear stop conditions and escalation.

## 21. Example: Expiring API Gateway Certificate

A production service’s API gateway serves multiple clients. Inventory shows the certificate expires in 21 days. The initial alert goes to the Platform owner, but verification discovers the gateway spans three regions and one internal endpoint uses a different certificate than the portal shows.

### Investigation and remediation

1. Owner opens inventory, identifying asset ID, SAN, issuer, expiry, and consumer map.
2. Checks each region via TLS handshake and compares serial/fingerprint.
3. Identifies one region serving the old certificate; the internal endpoint has a separate trust bundle.
4. Opens a change record, assigning Platform owner, Security reviewer, and application owner.
5. Generates a new certificate per PKI policy, verifying SAN, chain, validity, and key handling.
6. Updates the trust bundle first if CA/intermediate changes exist.
7. Deploys canary in one region, checking TLS handshake, mTLS if applicable, and synthetic requests.
8. Rolls out to the remaining two regions, verifying every endpoint and replica.
9. Confirms the internal endpoint also uses the new certificate.
10. Monitors handshake failures, 4xx/5xx, latency, and client errors during the monitoring window.
11. Revokes/retires the old certificate after confirming zero remaining consumers.
12. Updates inventory, expiry, fingerprint/reference, last verified, and evidence.

### Operational takeaway

The initial alert was accurate, but inventory missed an internal endpoint. The long-term action is adding discovery for that endpoint, assigning an owner, and adding periodic certificate mismatch checks. Do not close the finding solely because the primary certificate was renewed.

## 22. Example: Expiring Integration Credential

A service uses an OAuth client secret to call a vendor API. The secret manager holds a new version, but a background worker reads the secret only at startup. If rollout updates only API pods, old workers continue using the expiring secret.

Procedure:

1. Credential inventory maps the client ID reference to both the API service and background worker.
2. Alert creates a ticket ahead of the rotation window; owner checks whether the provider supports dual-secret overlap.
3. Generates a new secret and stores it in the secret manager under a new version.
4. Updates API pods and workers per rollout plan; verifies reload/restart.
5. Runs a token acquisition test and a representative business request.
6. Monitors authentication failures, token endpoint responses, and vendor request results.
7. Confirms no workers remain on the old secret via audit/usage telemetry.
8. Revokes the old secret after the overlap window ends.
9. Updates inventory and next rotation date.

If the provider does not allow overlap, a controlled cutover and contingency plan are needed. Never revoke the old secret before consumers migrate, unless the credential was compromised and security response mandates immediate revocation.

## 23. Common Mistakes

- **Tracking expiry only in a spreadsheet:** lacking owners, sources of truth, consumer maps, or alerts.
- **Tracking only public certificates:** missing mTLS, internal CAs, databases, VPNs, and signing certificates.
- **Assuming portal renewal means production is updated:** endpoints may still serve the old version.
- **Not checking every replica/region:** an old node can still cause intermittent errors.
- **Using one alert threshold for all assets:** licenses and certificates have different lead times.
- **Waiting until the expiry date to open renewal:** leaving no time for approval and rollout.
- **Treating response target as resolution time:** vendor acknowledgment does not equal service recovery.
- **Assuming licenses have a grace period:** features or support may stop immediately upon expiration.
- **Rotating secrets without knowing consumers:** legacy workers or integrations keep using old credentials.
- **Revoking before rollout finishes:** causing widespread authentication failures.
- **Not maintaining overlap when needed:** cutover cannot safely roll back.
- **Skipping trust store and pinning checks:** new certificate is valid yet clients reject it.
- **Ignoring token caches/connection pools:** some consumers fail to pick up the new credential.
- **Storing secret values in inventory or tickets:** creating extra leak surfaces.
- **Failing to retire old credentials:** rotation finishes on paper while the old credential still works.
- **Not monitoring automation:** renewal jobs fail silently until near expiration.
- **Removing assets from monitoring due to zero visible traffic:** it may simply be an infrequently scheduled workload.
- **Closing the action upon deployment:** failing to prove all consumers migrated and the service stays healthy.

## 24. Evidence Required in the Operational Readiness Review

The ORR needs to confirm the organization can detect, renew/rotate, and recover when certificates, licenses, or credentials come due.

| Evidence group | Contents | Review questions |
|---|---|---|
| Asset inventory | ID, type, owner, consumer, environment, and expiry | Do we know which assets production actively uses? |
| Discovery coverage | CA/PKI, endpoint scans, secret managers, license portals, and reconciliation | Are assets outside inventory detected? |
| Source of truth | Expiry source, last verified, and consumer discrepancies | Does expiry match what is actually running? |
| Ownership | Owner, backup, technical operator, and approver | Who is accountable for resolution and who is backup? |
| Renewal/rotation policy | Lead time, thresholds, overlap, and approval | Is there sufficient time and process to act before expiry? |
| Certificate evidence | SAN, chain, issuer, endpoint checks, and rollout results | Do all endpoints/consumers use valid certificates? |
| License evidence | Contracts, entitlements, support tiers, usage, and renewals | Are licenses/support valid for required workloads? |
| Credential evidence | Secret references, consumer lists, last rotation, and revoke status | Have new credentials reached all consumers and are old ones handled? |
| Alerting | Thresholds, routing, acknowledgment, backup, and escalation | Do alerts reach the right person early enough? |
| Automation | Renewal/rotation jobs, failure alerts, and fallbacks | Is automation monitored with a manual fallback? |
| Runbook/change | Pre-checks, approval, rollout, rollback, and post-checks | Can on-call execute safely? |
| Security controls | Secret storage, access, audit, and key lifecycle | Are secrets/private keys protected across their entire lifecycle? |
| Exercise/retest | Expiry simulation, consumer reload, negative tests, and evidence | Has the process been tested under representative conditions? |
| Open risk | Gaps, owners, due dates, and risk acceptance | Are residual risks managed under proper authority? |

Evidence can include asset registers, CA/secret/license portal references, endpoint scans, alert tests, renewal/rotation change records, IAM audits, runbooks, dashboards, exercise reports, and retest results. Never include secrets, private keys, or license keys in ORR evidence.

### Pre-go-live review questions

- Are production certificates, licenses, and credentials discovered from appropriate sources?
- Does each critical asset have an owner, backup, consumer list, and source of truth?
- Are expiry dates reconciled between portals/secret managers and live endpoints?
- Does lead time include approval, vendor processing, rollout, and rollback?
- Do alert thresholds fit the asset type and criticality?
- Do alerts have an owner, backup, runbook, and escalation path?
- Does certificate validation check SAN, chain, trust stores, mTLS, and all regions?
- Are license entitlements, support tiers, grace periods, and expiry behavior verified?
- Does credential rotation include overlap, reload, consumer verification, and revocation?
- Does KMS/signing key rotation preserve decrypt/verify capability per policy?
- Does renewal automation have an owner, audit, failure alerts, and fallback?
- Is inventory periodically reconciled to catch unregistered assets?
- Do runbooks cover stop conditions and incident handling when an asset has already expired?
- Have alert routing, renewal failures, unmigrated consumers, and credential revocation been tested?
- Do Critical/High gaps have owners, deadlines, acceptance criteria, and risk decisions?

## 25. Checklist for Tracking Expiring Assets

1. Is the asset type identified: certificate, license, credential, token, or cryptographic key?
2. Does the asset have an ID, purpose, source of truth, owner, and backup?
3. Are all using services, endpoints, regions, workloads, and consumers known?
4. Is the expiry/rotation date taken from a reliable source and verified against live consumers?
5. Does renewal lead time account for approval, vendor processing, rollout, propagation, and rollback?
6. Are early warning, action required, urgent, and critical thresholds tailored per asset type?
7. Do alerts contain asset ID, service, environment, expiry, owner, runbook, and action?
8. Have alert delivery, acknowledgment, backup routing, and escalation been tested?
9. Do certificates verify SAN, chain, issuer, trust store, mTLS, and endpoint coverage?
10. Do licenses have clear entitlements, usage, support tier, contract terms, and expiry behavior?
11. Do credentials have secret references, consumer lists, rotation policies, overlap, and revocation methods?
12. Do encryption/signing keys have procedures to retain decrypt/verify capability and control destruction?
13. Does renewal automation have monitoring, failure alerts, audits, and fallbacks?
14. Do change records include pre-checks, approver, rollout, rollback, and post-checks?
15. Is it verified that every replica/region/worker uses the new version and the old one is retired/revoked at the right time?
16. Does inventory have review cadences, trigger updates, and discovery reconciliation?
17. Are secrets/private keys/license keys excluded from logs, tickets, dashboards, and evidence?
18. Do remaining gaps have owners, deadlines, acceptance criteria, and risk approvers?

Tracking expiring certificates, licenses, and credentials enables the organization to address risk before it becomes a production incident. When inventory has clear owners and consumers, expiries are verified against the source of truth, alerts reach the right people, renewals/rotations are tested, and all consumers are confirmed post-change, operations teams can sustain service continuity and demonstrate asset lifecycle control in the ORR.
