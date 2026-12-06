# Checking Certificates, Credentials, and Related Contract Terms

A production service can depend on numerous vendors: payment APIs, email/SMS, identity providers, cloud platforms, DNS, certificate authorities, observability tools, CDNs, or data management platforms. Connections working today can fail abruptly when a certificate expires, an API key is revoked, an OAuth client secret becomes invalid, a webhook signing secret drifts, or a contract/support entitlement lapses. These events commonly surface as TLS handshake failures, HTTP 401/403 errors, webhook signature mismatches, locked quotas/features, or vendor support refusals during incidents.

**Checking certificates, credentials, and contract terms** means systematically managing the lifecycle of trust material and external service usage rights: knowing where they reside, who owns them, which integrations use them, when they expire or require renewal, how to rotate them safely, how to verify post-change health, and what to do if a vendor stops providing service. The goal is to detect risks before connectivity or support rights break, while keeping changes controlled and auditable.

Within **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, vendors and integrations form part of the dependency map and production operability posture. The module focuses on ownership, SLIs/SLOs, system capacity, alerting, runbooks, and incident response; accordingly, every integration needs technical and business owners, credential/certificate lifecycles, clear contracts and support paths, pre-expiry alerts, and test evidence. Operational Readiness Review (ORR) must confirm the service can continue operating, receiving support, and recovering when a vendor asset approaches expiration or terms change.

## 1. Scope to manage

Web TLS certificates are not the only assets with expiration dates. A service can rely on many distinct asset types and commitments.

| Category | Examples | Risk on expiration/lapse |
|---|---|---|
| TLS certificates | Server certificates, client certificates, mTLS certificates | Handshake failures; clients distrust endpoints |
| Trust material | CA bundles, intermediate certificates, trust stores | Unable to validate certificate chains |
| API credentials | API keys, access keys, service credentials | APIs return 401/403 or restricted permissions |
| OAuth/OIDC | Client secrets, signing keys, refresh tokens, client registrations | Token issuance/refresh fails; signature validation errors |
| Webhook security | Signing secrets, public keys, shared secrets | Unable to verify webhooks or accepting forged sources |
| Encryption/signing keys | KMS keys, HMAC keys, code-signing keys | Unable to encrypt/decrypt or verify signatures |
| Vendor entitlements | Licenses, subscriptions, support plans, quotas | Features locked, capacity capped, or loss of support |
| Contractual commitments | Master agreements, order forms, SLAs, DPAs, renewal terms | Usage rights, support, data handling, or service terms change |
| Domain/network services | Domain registrations, DNS zones, IP allocations, managed gateways | Endpoints stop resolving or get reclaimed |

Each category follows a different lifecycle. Certificates carry `notBefore`/`notAfter`; tokens may have short TTLs and refresh; API keys may never auto-expire yet still be revoked; contracts carry end dates, notice periods, and renewal clauses. Never collapse these into a generic `expiry_date` field without documenting exact semantics.

### 1.1. Distinguishing milestone dates

- **Credential expiration:** timestamp when a credential ceases to be accepted.
- **Certificate `notAfter`:** certificate expiration timestamp under X.509 standards.
- **Token expiry:** expiration of the active token; clients may need to refresh or re-request tokens.
- **Key rotation date:** scheduled cutover to a new key; not necessarily identical to the old key's expiration.
- **Contract end date:** expiration of the current contractual term.
- **Renewal/notice deadline:** cutoff to send notice or complete paperwork to renew or terminate per terms.
- **Support entitlement end:** timestamp when support plans or support access expire.
- **Grace period:** temporary extension explicitly confirmed by contract or vendor; never assume one exists.

A contract ending December 31 with a 90-day non-renewal notice requirement demands action long before December 31. Alerting solely on `end_date` is too late.

## 2. Building a vendor and integration inventory

You cannot control what is missing from the inventory. Start from authoritative sources and link each asset to its consuming services.

### 2.1. Required fields

| Field | Meaning |
|---|---|
| `integration_id` | Stable identifier for the connection |
| Vendor/service | Specific vendor and product |
| Internal service | Consuming service, workflow, or environment |
| Business purpose | Business reason requiring the integration |
| Technical owner | Team accountable for configuration, operations, and rotation |
| Business owner | Owner accountable for demand, budget, and continuation decisions |
| Vendor contact | Support portal, account team, and escalation path |
| Asset type | Certificate, API key, OAuth client, contract, license, etc. |
| Reference | Secret manager entry, certificate inventory, or contract repository reference |
| Validity/expiry | Effective milestone and its exact semantics |
| Renewal lead time | Time needed for preparation, approvals, provisioning, and rollout |
| Dependency criticality | Impact severity if the integration fails |
| Data/security scope | Data categories, permissions, and trust boundaries involved |
| Renewal/rotation method | Tested rotation/renewal procedure |
| Fallback/exit plan | Way to mitigate impact or switch providers |
| Last verified | Most recent check timestamp and evidence |

### 2.2. Store references, not secrets

The inventory must help operators locate assets without becoming a secret store. Never record API keys, private keys, client secrets, tokens, or webhook secrets in YAML files, spreadsheets, tickets, or dashboards. Store only references to RBAC-protected secret/certificate managers alongside non-sensitive metadata like owners, versions, purposes, and expiration dates.

For contracts, link to documents inside an access-controlled repository. Do not copy commercial terms, personal data, or sensitive clauses into general inventories accessible to users without clearance.

### 2.3. Defining the source of truth

Organizations often span multiple systems: secret managers, certificate managers, CMDBs/service catalogs, procurement systems, contract repositories, and vendor portals. Specify the authoritative source per data type:

- Certificate validity: certificate inventory or certificate manager, reconciled against live endpoints.
- Secret reference/version: secret manager.
- Integration owner and dependencies: service catalog/CMDB.
- Contract terms, notice periods, and renewals: contract repository/procurement system.
- Support entitlements and quotas: vendor portal or written vendor confirmation.

When two sources disagree, log a discrepancy and assign an owner to verify. Never arbitrarily pick the later date or more convenient status.

### 2.4. Discovering overlooked integrations

Cross-check the service dependency map against:

- Outbound DNS/TLS destinations and egress inventories.
- API gateways, webhook configurations, and OAuth client registries.
- Secret manager references and certificate stores.
- IaC/config repositories and deployment manifests.
- Vendor invoices, purchase orders, subscriptions, and contract lists.
- Authentication, TLS, and provider error alerts/logs.
- Backup, DR, CI/CD, monitoring, and security tooling.

Integrations used during incidents, backups, or break-glass scenarios are invoked infrequently yet are critical when needed. Inspect auxiliary operational paths, not just primary request paths.

## 3. Assessing criticality and blast radius

Not all vendors share the same priority. Base criticality on function, data sensitivity, substitutability, and tolerable downtime.

### 3.1. Assessment questions

- Does the integration sit on a critical user journey?
- If the vendor is unavailable, does the service have a degraded mode?
- How many services, regions, tenants, or workflows depend on it?
- Can we switch to another provider, and how long would that take?
- What read, write, signing, or admin permissions does the credential/certificate hold?
- What data types does the vendor process or store?
- Does the contract include support SLAs, incident notifications, or data export commitments?
- How long does it take to reissue credentials or execute a new contract?

### 3.2. Reference criticality matrix

| Level | Characteristics | Suggested controls |
|---|---|---|
| Critical | Loss halts core workflows or creates severe data/security risk | Primary and backup owners, multi-stage alerts, tested rotation/fallback, 24/7 vendor escalation if needed |
| High | Significant impact to an operation group or support capability | Clear renewal lead time, periodic testing, escalation, and workarounds |
| Medium | Pausable with limited impact | Expiry tracking, owner, and manual fallback |
| Low | Auxiliary tool, easily replaced, no critical runtime impact | Inventory, review, and timely decommission |

Criticality reflects more than uptime. A release artifact signing certificate or a backup decryption KMS key sits outside request paths yet is vital during deployments or restores.

### 3.3. Dependency map

Link vendors to the services and capabilities consuming them. For instance, an identity provider may serve user logins, service-to-service authentication, and operational console access. An expired API key may break one integration; a revoked root/intermediate CA can break many connections.

For each dependency, record:

- Dependent services/operations.
- Regions/environments in use.
- Failure modes when credentials or contracts lapse.
- Whether fallbacks are genuinely independent or share vendor/failure domains.
- Owners and escalation paths.

## 4. Managing certificate lifecycles

A certificate is a time-bounded assertion binding an identity and public key, verified via a chain of trust. Replacing certificates requires coordinating issuers, private keys, trust stores, clients/servers, and rollout windows.

### 4.1. Inspecting live served certificates

For TLS endpoints, verify:

- Subject/SAN matches the hostname or service identity.
- `notBefore` and `notAfter` are valid.
- Certificate chain is complete and properly ordered.
- Intermediate/root CAs are trusted by required clients.
- Key usage and extended key usage (EKU) are appropriate.
- Signature algorithm and key size comply with policy.
- TLS versions/ciphers and hostname verification work.
- OCSP/CRL/revocation behavior fits the environment.
- Live endpoints serve the expected certificate version.

Checking certificate files on disk is insufficient. Load balancers, ingresses, CDNs, or processes may still serve old certificates due to missed reloads or incomplete propagation.

### 4.2. `notAfter` and pre-expiry alerting

Configure alerts based on the lead time required to complete issuance and rollout. Illustrative checkpoints for a Critical certificate might be 60, 30, 14, 7, and 2 days before expiration; actual thresholds must reflect CA issuance time, change windows, and rollout speed.

Track:

- Days remaining until expiration.
- Expiring certificates by service/hostname/region.
- Which certificate each endpoint currently serves.
- Status of active renewal requests.
- Rollout progress across instances/regions.
- Certificate chain/trust validation errors.

Route alerts to the technical owner and backup owner; for shared certificates, notify owners of dependent services as well.

### 4.3. Certificate rotation procedure

A safe procedure typically includes:

1. Identify the certificate, issuer, owner, SANs, environments, and all consumers.
2. Confirm new validity period, CA policy, and key algorithm requirements.
3. Generate a new key pair in a protected system; private keys must not cross unauthorized trust boundaries.
4. Submit a CSR or run the approved issuance workflow.
5. Verify SANs, validity, chain, EKU, key usage, and issuer.
6. Install the new certificate in staging or a canary cohort.
7. Verify TLS handshakes, hostname checks, and client compatibility.
8. Roll out across instances/regions with post-checks.
9. Confirm all endpoints serve the new certificate.
10. Retain the old certificate during an overlap window if policy permits and rollback is needed.
11. Revoke or retire the old certificate per procedure.
12. Update the inventory, expiry monitors, and evidence.

Do not revoke an old certificate immediately after issuing a new one while consumers may still rely on it. Conversely, do not retain old certificates/private keys indefinitely once no longer needed.

### 4.4. mTLS and client certificates

With mutual TLS, both client and server may require certificates. Rotation requires two-sided coordination:

- Client trust stores accept the new CA/certificate.
- Servers validate the new client certificate.
- A defined overlap/dual-trust window is established.
- Client certificate mappings and authorization remain unchanged unexpectedly.
- Endpoints verify the proper certificate version per region.

Rotating both sides simultaneously without overlap can sever connections. Inspect both outbound and inbound mTLS, not just public HTTPS endpoints.

### 4.5. Trust stores and CA rollovers

When CAs or intermediates change, trust stores may need updates before endpoints switch to new certificates. The standard sequence distributes new trust anchors, confirms client trust, rolls out new certificates, and removes old trust anchors later if policy dictates. CA rollovers carry a large blast radius and require consumer inventories and rehearsals.

### 4.6. Private key handling

- Generate and store private keys in appropriate HSMs/KMS/secret managers.
- Restrict private key export and read permissions.
- Never commit keys to source control, container images, or logs.
- Record key versions/references and owners.
- Rotate upon expiration, suspected compromise, or per policy.
- Revoke access and dispose of old keys per retention/security policies.

## 5. Managing API keys, OAuth, and credentials

Credentials bind to identities and permissions. Expiration is only one trigger for rotation; credentials can also leak, be revoked, or hold excessive scope.

### 5.1. Credential classification

| Type | What to verify |
|---|---|
| API key | Owner, scope, environment, created/last-used dates, expiry/revocation, and quota |
| Cloud access key | Principal, IAM policy, last-used, rotation, and key deactivation |
| OAuth client secret | Client ID, grant type, secret version, expiry, and token issuance |
| Refresh token | TTL, rotation/reuse detection, and revocation behavior |
| Signing key | Key ID, algorithm, public key distribution, overlap, and verifier compatibility |
| Webhook secret | Signing algorithm, key version, replay protection, and consumer rollout |
| mTLS client credential | Certificate identity, chain, expiry, and trust mapping |

### 5.2. Least privilege and scope

Credentials should hold only permissions required for the integration:

- Separate sandbox/test from production.
- Separate read-only and write permissions.
- Restrict to specific resources, tenants, projects, or API operations.
- Never share one key across unrelated services.
- Prefer workload identity/federation over long-lived static secrets when supported.
- Monitor unused credentials and revoke per procedure.

### 5.3. Rotation with overlap

If the provider supports two concurrent credentials, use an overlap workflow:

1. Create a new credential with equivalent or narrower scope.
2. Store the new secret as a new version in the secret manager.
3. Update one consumer/canary and verify authentication/authorization.
4. Roll out to remaining consumers.
5. Verify zero remaining requests use the old credential.
6. Revoke the old credential.
7. Monitor 401/403 errors and audit post-rotation.

If the provider allows only one active credential, coordinate maintenance windows, rollback options, and propagation delays. Never assume generating a new key automatically invalidates the old one, or vice versa.

### 5.4. OAuth/OIDC client secrets and signing keys

Distinguish client secrets (authenticating clients) from signing keys (signing tokens). When rotating signing keys, verifiers typically must fetch the new public key via JWKS or trust configuration before the issuer signs with it. Maintain overlap matching token TTLs and policy so tokens signed with the old key validate until expiry.

Verify:

- `kid` and key selection behavior.
- JWKS cache/refresh intervals.
- Token TTLs and clock skew tolerances.
- Client secret expirations and active versions.
- Revocation/introspection behavior.
- Whether consumers cache metadata longer than the rotation window.

### 5.5. Webhook signing secrets

Webhook secrets verify sender authenticity and prevent replays by design. Rotation requires:

- Consumers accept the new key before senders switch, if the provider supports overlap.
- Key ID/version or validation logic identifying valid keys.
- Timestamp/signature checks and replay windows.
- Monitoring signature mismatches per provider/endpoint.
- Revoking old keys once all senders/consumers have migrated.

Never disable signature verification to work around rotation errors. If a temporary fallback is unavoidable, use a time-bound plan approved by the security owner.

### 5.6. Suspected credential compromise

Scheduled expiration differs from compromise. When credential exposure is suspected:

1. Trigger the incident/security response process per policy.
2. Identify the principal, scope, last-used timestamp, and reachable resources.
3. Provision replacement credentials via a trusted channel if service continuity is required.
4. Revoke/disable the suspected credential per authorized decision.
5. Inspect audit logs, anomalous access, and data exfiltration indicators.
6. Rotate related credentials if they share the trust boundary.
7. Confirm consumers use the new credential and zero calls use the old one.
8. Record evidence and update impact scope.

Never paste suspected secrets into tickets or chat to "verify" them. Record only masked secret references/versions and metadata.

## 6. Checking contract terms and service usage rights

Contracts and subscriptions govern continued service usage, support access, and data processing. Technical owners must coordinate with business/procurement/legal owners rather than interpreting legal clauses independently.

### 6.1. Milestones to track

- Start date and current term end date.
- Auto-renewal conditions.
- Notice period and non-renewal notice deadline.
- Renewal options and lead time to exercise them.
- Price/commitment changes or minimum spends.
- Support entitlement end and support tier.
- License/subscription expiration and confirmed grace periods.
- Data export/return/deletion windows upon termination.
- Transition assistance and termination assistance.
- SLA/service credit and incident notification commitments.

Contract end dates can differ from license, tenant, or support portal expiration dates. Record each milestone with its confirming source.

### 6.2. Reviewing operationally relevant terms

For critical integrations, partner with contract owners to review:

- Service scope, quotas, rate limits, and feature entitlements.
- Support hours, severity definitions, response targets, and escalation channels.
- Availability/service level commitments and reporting.
- Incident and security breach notification obligations.
- Data location, retention, deletion, and export rights.
- Key subprocessors or upstream vendor dependencies.
- Backup/continuity statements and recovery responsibilities.
- Audit rights, access controls, and security requirements.
- Change notices, deprecations, and API version support.
- Renewal, termination, transition, and exit assistance.

Actual terms depend on the executed contract and governing law. Business/procurement/legal owners confirm terms and risks; technical owners supply dependencies, data flows, and required replacement timelines.

### 6.3. Renewal lead time

Never wait until expiration day to start renewing. Calculate lead time across:

- Continuation decision and budget approval.
- Terms, security/privacy, and procurement reviews.
- Pricing, quota, or support tier negotiations.
- Contract/purchase order execution.
- Vendor entitlement/license provisioning.
- Post-renewal verification of access, quotas, and support portals.

Schedule reviews well ahead of notice deadlines to finish all steps. For critical vendors or lengthy procurement cycles, start months earlier according to realistic lead times.

### 6.4. Verifying entitlements post-renewal

A signed contract does not guarantee the portal has updated. After renewal, confirm:

- Subscription/tenant shows active status.
- Licenses/features/quotas match purchased tiers.
- Support plans and contacts remain valid.
- Invoice/order references match the new term.
- APIs/consoles show no expiration warnings.
- Obtain vendor portal screenshots or written confirmation as evidence.

## 7. Designing expiry and renewal alerts

Alerts must fire early enough for owners to complete rotation or renewal, not merely warn of imminent cutoff.

### 7.1. Determining lead time by process

For each asset, estimate:

- Vendor issuance or approval duration.
- Internal approval/procurement duration.
- Change window and rollout duration.
- Overlap window for consumer migration.
- Error handling and rollback time.
- Buffers for holidays, timezones, and vendor support hours.

Alert thresholds should exceed total required lead time plus buffer. Illustratively, certificates might alert at 30/14/7/2 days; contracts might need 180/120/90/60 days, though exact numbers are examples only. Use actual deadlines and notice periods per asset.

### 7.2. Severity tiering

| Status | Recommended action |
|---|---|
| Approaching review milestone | Create owner task; verify source and plan |
| Inside renewal/rotation window | Remind owner and approvers; track progress |
| No plan near deadline | Escalate to service/business owner |
| Overdue or entitlement impacted | Incident/change per impact; trigger fallback if needed |
| Suspected credential compromise | Immediate security incident per policy; do not wait for expiry threshold |

Never combine expiry alerts with compromise alerts. Both differ in urgency, evidence, and response workflows.

### 7.3. Alert metadata

Alerts should include:

- Asset/integration ID and asset type.
- Vendor/service and internal service owner.
- Environment/region/endpoint if applicable.
- Expiration date and days remaining.
- Masked source of truth/reference.
- Renewal/rotation ticket and deadline.
- Runbook link and escalation contact.
- Dependency criticality and fallback status.

Never embed credentials, private keys, or sensitive contract text in alert payloads.

### 7.4. Tracking coverage and stale inventories

Measure the percentage of critical assets with owners, expiry/notice dates, source references, and alerts. Track unverified inventory records, endpoints diverging from certificate records, and contracts missing renewal owners. Even well-tuned alerting fails when the underlying inventory is incomplete.

## 8. Expiry handling procedures by asset type

### 8.1. Expiring certificate

1. Identify affected endpoints/consumers and the live served certificate.
2. Confirm owner, issuer, SANs, chain, and expiration date.
3. Provision the new certificate and verify its trust chain.
4. Roll out trust material if the CA changed.
5. Deploy the new certificate via canary/staged rollout.
6. Verify live endpoints across all regions.
7. Retain overlap if needed, then retire/revoke the old certificate.
8. Update the inventory and close the ticket once evidence is verified.

### 8.2. Expiring API key/client secret

1. Identify the principal, consumers, scope, and key version.
2. Confirm whether the provider supports overlap or requires a cutover window.
3. Generate the new credential with least privilege.
4. Save to the secret manager and update a test/canary consumer.
5. Verify authentication and authorization against the live API.
6. Roll out to all consumers while monitoring 401/403 errors and old-key usage.
7. Revoke the old key once zero valid usage remains.
8. Audit and update the inventory.

### 8.3. Expiring contract/support entitlement

1. Confirm end date, notice deadline, renewal options, and support end date.
2. Confirm business owner, technical owner, and procurement/legal contacts.
3. Assess criticality, usage, cost, quotas, and alternatives.
4. Decide whether to renew, renegotiate, replace, or exit under proper authority.
5. Complete approvals/execution ahead of the deadline.
6. Verify vendor portal, entitlements, quotas, and support access.
7. Update dependency maps, contract references, and renewal alerts.

If opting not to renew, execute an exit plan covering data export, credential revocation, integration shutdown, customer notifications, and migration prior to rights termination.

## 9. Fallbacks and vendor exit plans

Fallbacks are useful only if designed and tested. A secondary provider URL in config does not prove safe failover.

### 9.1. Fallback patterns

- **Alternate provider:** route to another vendor with ready APIs/contracts/data paths.
- **Degraded mode:** pause non-critical capabilities while preserving core workflows.
- **Queue and retry:** durably store requests for deferred processing with retention and idempotency.
- **Manual operation:** operators execute runbooks when volume is low and bounded.
- **Graceful disable:** turn off the integration cleanly and communicate impact.
- **Restore/export:** retrieve data from vendor exports or backups to migrate elsewhere.

### 9.2. Verifying failure domain independence

A backup provider may share the same cloud, DNS, certificate authority, payment network, or identity provider as the primary. When a shared dependency fails, both fail together. Dependency maps must highlight shared failure domains.

### 9.3. Exit plan

An exit plan for critical vendors should cover:

- Data inventory, formats, and export capabilities.
- Data access window following termination.
- Methods to verify export completeness/integrity.
- Mapping to the new data model/provider.
- Credential, webhook, DNS, and endpoint cutover.
- Customer/workflow impact and migration windows.
- Vendor-side data/credential deletion per policy with confirmation.
- Owners, budgets, timelines, and approvals.

Do not wait for a vendor sunset notice to investigate export capabilities. Verify export terms and technical feasibility during ORR.

## 10. Vendor support and escalation readiness

Contracts include support tiers, yet teams still must know how to open cases and supply evidence.

Verify:

- Support portal/login works and at least two individuals/roles hold access.
- Support plan and entitlements are active.
- Internal severity maps cleanly to vendor severity.
- Response targets, support hours, and timezones are documented.
- Case escalation paths and account manager contacts are current.
- Required case details are known: tenant/account ID, region, request IDs, timestamps, impact summary.
- Secure evidence sharing and redaction policies are clear.
- Vendor status page and incident notifications are subscribed.

Never put secrets, raw personal data, or sensitive payloads in support tickets. Use request IDs, sanitized traces/logs, and approved secure transfer channels.

## 11. Runbook for expired credentials/certificates or rejected integrations

### 11.1. Confirm symptoms

1. Gather alert/incident ID, endpoint, service, region, and timestamp.
2. Inspect TLS errors, 401/403 codes, signature mismatches, or entitlement errors.
3. Verify telemetry freshness and compare across instances.
4. Inspect the active certificate/credential version in use.
5. Reconcile validity/expiry against the source of truth.
6. Check vendor status, quotas, and contract/support standing.

### 11.2. Determine scope

- Which integrations and consumers are impacted?
- One region/environment or all?
- Read-only requests or writes/transactions?
- Did any requests commit before the response failed?
- Was a new credential partially rolled out?
- Do other services share the same certificate/key/vendor account?

### 11.3. Recover

1. If caused by scheduled expiration, execute the rotation/renewal runbook.
2. If caused by compromise, trigger security incident response and revoke under authorized policy.
3. If vendor entitlement expired, contact procurement/business owners and vendor support; never bypass licensing controls.
4. If caused by vendor outage, activate the approved fallback.
5. Verify authentication, TLS, API operations, and business workflows.
6. Reconcile transactions/queues for any requests in unknown states.
7. Monitor SLIs and error rates post-recovery.
8. Record evidence, owners, and preventive action items.

### 11.4. Stop conditions

Halt and escalate if:

- The active credential/certificate cannot be determined.
- Lacking authority or approval to revoke/rotate.
- Private keys or secrets are suspected exposed.
- Certificate chains or identity mappings fail verification.
- Rotation breaks authentication across all consumers.
- Transactions exist in unknown states at the provider.
- Contract/entitlement status is disputed or unconfirmed.
- Fallbacks are non-independent or untested.

## 12. Observability for expiry and vendor dependencies

Monitor both asset states and live connection health.

| Category | Metrics/indicators | Purpose |
|---|---|---|
| Certificate | Days to expiry, endpoint certificate serial/fingerprint, chain validation | Detect upcoming expirations and inconsistent rollouts |
| Credential | Days to expiry, active version, last-used, auth failure rate | Track rotations and consumers still using old keys |
| OAuth | Token issuance/refresh failures, invalid signatures, JWKS refresh errors | Detect client secret/signing key issues |
| Webhook | Signature mismatches, delivery failures, replay rejections | Verify sender/consumer key alignment |
| Vendor API | Availability, latency, 401/403/429/5xx, quotas | Assess integration quality |
| Contract | Days to notice deadline/end date, renewal state, entitlement state | Prevent loss of usage/support rights |
| Support | Case response times, open critical cases, portal access | Verify escalation readiness |
| Inventory | Owner coverage, stale records, missing expiry/references | Assess governance completeness |
| Fallback | Readiness, last exercise, switchover duration | Know whether alternatives are usable |

Alerts need dedicated owners and routes. Do not emit a generic "vendor expiring soon" alert across hundreds of integrations without identifying the asset, deadline, and accountable owner.

## 13. Testing rotation and renewal

Test in staging or test tenants against vendor sandboxes where available. If testing production paths is necessary, use canaries within approved change windows.

### 13.1. Certificate tests

- New certificate has accurate SANs, chain, validity, and usage.
- Client/server trust stores accept the new certificate.
- All ingresses/regions/instances serve the new version.
- mTLS client/server rotation introduces no trust gaps.
- Old certificates retire/revoke on schedule.
- Expiry alerts reset/update after rotation.

### 13.2. Credential tests

- New credential carries correct scope and environment.
- Consumers fetch the new secret version.
- Authentication and authorization succeed.
- Overlap rotation or single-key cutover adheres to policy.
- Old keys show zero residual usage after cutover.
- Revocation/rollback behavior is verified.

### 13.3. Contract/entitlement tests

- Vendor portal reflects accurate terms and entitlements.
- Designated roles can open support cases.
- Actual quotas/features/licenses match the purchased tier.
- Renewal reminders reach owners/approvers.
- Exit/data export paths are testable or verified via evidence.

### 13.4. Failure drills

- Expired certificate or missing chain in sandbox.
- Credential revoked before all consumers migrate.
- OAuth signing key rotated while old tokens remain valid.
- Webhook sender/consumer holding mismatched key versions.
- Vendor API rate limits or outages.
- Primary account locked out of support portal.
- Renewal approval delayed past the notice deadline.
- Provider retiring an API version or changing quotas.

## 14. Change management and periodic reviews

Events requiring inventory updates and reassessment:

- Onboarding a new vendor, API, or data flow.
- Changing scopes/permissions or credential owners.
- Certificate issuer, CA, algorithm, or trust store rollovers.
- Rotating/revoking API keys, OAuth secrets, signing keys, or webhook secrets.
- Changing hostnames, regions, endpoints, quotas, or API versions.
- Renewing, renegotiating, or terminating contracts.
- Changing support tiers, SLAs, subprocessors, or data residency.
- Changing service owners, teams, or criticality.
- Vendor deprecation notices, security advisories, or incidents.

Periodic reviews should reconcile the inventory against live sources: endpoint scans, secret manager metadata, vendor portals, and contract repositories. Confirm owners remain valid and retired assets/credentials are properly decommissioned and revoked.

## 15. Vendor/integration inventory template

```yaml
integration:
  id: payment-provider-primary
  vendor: "[vendor name]"
  product: "[API/service name]"
  purpose: "Authorize and reconcile payment transactions"
  services:
    - checkout-api
    - payment-reconciliation-worker
  environments: [production, staging]
  criticality: critical
  owners:
    technical: payment-platform
    business: "[business owner role]"
    backup: "[backup owner/team]"
  support:
    portal_reference: "[approved support portal reference]"
    entitlement_reference: "[contract repository/vendor account reference]"
    support_tier: "[verified tier]"
    escalation_path: "[internal/vendor contact reference]"
  assets:
    - type: api_credential
      secret_reference: "[secret manager path/version; no secret value]"
      owner: payment-platform
      expiry_at: "[UTC timestamp or provider-defined date]"
      rotation_method: overlapping_keys
      last_verified_at: "[UTC timestamp]"
    - type: contract
      contract_reference: "[restricted repository reference]"
      term_end_at: "[verified date]"
      notice_deadline_at: "[verified date]"
      renewal_owner: "[procurement/business role]"
  dependency:
    failure_mode: "Payment authorization unavailable or uncertain"
    fallback: "[approved degraded/manual/alternate-provider plan]"
  monitoring:
    expiry_alerts: ["[alert IDs] "]
    dashboard: "[dashboard reference]"
    runbook: "[runbook reference]"
  review:
    last_verified_at: "[UTC timestamp]"
    next_review_at: "[UTC timestamp]"
```

This is a metadata template, not a store for secrets or contracts. Field names and timestamps must follow your internal inventory schema; contract references must enforce proper RBAC.

## 16. Renewal/rotation plan template

| Field | Content |
|---|---|
| Asset/integration ID | Asset needing renewal/rotation |
| Owner/backup | Accountable owner and alternate |
| Expiry/notice deadline | Verified date from source of truth |
| Lead time | Issuance, approvals, procurement, and rollout |
| Consumers | Services/regions/tenants using the asset |
| New version | New reference/version without secrets |
| Approval/change | Ticket, approvers, and maintenance window |
| Rollout sequence | Canary, cohorts, regions, and consumer order |
| Verification | TLS/auth/API/business workflow checks |
| Old asset retirement | Criteria and timing for revocation/retirement |
| Fallback | How to halt, roll back, or switch providers |
| Evidence | Logs, test results, endpoint scans, and vendor confirmations |

## 17. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| No inventory | Overlooking auxiliary certificates/credentials/contracts | Reconcile service maps, secret stores, endpoints, and procurement records |
| Storing only expiration dates | Unclear who must act or where to renew | Attach owners, sources, lead times, runbooks, and tickets |
| Storing secrets in the inventory | Creates extra credential leak vectors | Store only secret manager references/versions |
| Checking only certificate files | Live endpoints still serve old certificates | Probe actual endpoints across all regions/instances |
| Rotating keys without overlap | Existing consumers hit 401/403 | Staged rollouts and overlap where supported |
| Revoking old keys too early | Unmigrated consumers suffer outages | Verify zero usage and consumer coverage before revoking |
| Not checking JWKS/caches | New tokens fail validation or old tokens fail early | Account for TTLs, refresh intervals, and overlap windows |
| Alerting contracts on end date | Missing notice deadlines and procurement lead times | Track notice deadlines and renewal milestones |
| Assuming signed contract means active entitlement | APIs/licenses/support remain locked | Verify vendor portals and live entitlements |
| Fallback shares dependencies | Backup provider fails alongside primary | Analyze failure domains and rehearse |
| No backup owner | Expiry tickets stalled when owner is away | Assign backup owners and escalation |
| Not testing support paths | Unable to open cases during incidents | Rehearse logins and support case submissions |

## 18. ORR checklist for vendors and integrations

Reviewers must verify:

1. Vendor/integration inventory links to services, operations, and environments.
2. Every critical integration has a technical owner, business owner, and backup owner.
3. Certificates, trust material, API credentials, OAuth, signing keys, and webhook secrets have secure references and clear lifecycles.
4. No secrets/private keys reside in inventories, tickets, logs, or source control.
5. Endpoint certificates are verified for validity, SANs, chains, EKUs, and live rollout.
6. Credentials enforce least privilege, separated environments, and rotation/revocation procedures.
7. OAuth/JWKS/webhook rotations have proper overlap, TTL/cache alignment, and compatibility tests.
8. Expiry alerts use realistic lead times, route to owners/backups, and include runbooks.
9. Contract end dates, notice deadlines, renewal options, licenses, and support entitlements are verified.
10. Business/procurement/legal owners confirm terms and renewal decisions.
11. Vendor support portals, severity mappings, escalation contacts, and evidence-sharing paths are tested.
12. Critical vendors have fallback/degraded modes/exit plans with assessed failure domains.
13. Rotations/renewals have been rehearsed or tested in appropriate environments.
14. Dashboards/metrics track expirations, auth failures, TLS errors, quotas, entitlements, and inventory coverage.
15. Runbooks cover expiration, compromise, provider outages, and contract/entitlement lapses.
16. Procedures exist for decommissioning, credential revocation, and data export/deletion upon vendor exit.

Release-blocking gaps include: unowned critical integrations; certificates/credentials able to expire without warning; insecurely stored secrets; inability to rotate without downtime; unverified support entitlements or notice deadlines; or lacking fallbacks for vendor dependencies unreplaceable within RTO. Exceptions require an authorized risk acceptor, mitigations, and an expiration date.

## 19. Completion criteria

Certificate, credential, and contract management is production-ready when the team can answer and prove:

- Which vendors/integrations support critical services and workflows?
- Who holds technical and business ownership, and who backs them up?
- Which certificates/credentials are active, at what version, and when do they expire?
- Which systems store and govern private keys/secrets?
- In what order does rotation occur, does it overlap, and how is it verified?
- Where are contract end dates, notice deadlines, renewal owners, and support entitlements confirmed?
- Do alerts fire early enough and reach the right responders?
- When credentials are compromised or a vendor ends support, who decides and which runbook triggers?
- Is the fallback independent of the primary provider's failure domain?
- What evidence proves live endpoints, authentication, entitlements, and support paths work?

When inventories have owners and sources of truth, expirations alert by lead time, rotations/renewals are tested, and exit/fallback plans are ready, teams sustain stable integrations and handle changes before they become incidents. This forms critical evidence for ORR to certify that external dependencies are production-ready.
