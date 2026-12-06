# Monitoring Expiring Certificates, Domains, and Credentials

TLS certificates, domain registrations, and credentials often operate silently until they expire or get revoked. When that happens, APIs lose HTTPS connectivity, users cannot reach websites, services fail to call dependencies, pipelines fail to deploy, or workloads lose cloud access. This is a predictable risk category: expiration dates are usually known in advance, yet alerts are only useful if they identify the exact asset, the right owner, and fire early enough to renew, deploy, or rotate safely.

In `DEVOPS_ALERTING_STRATEGY`, infrastructure alerts must reflect service health and continued ability to serve users. Monitoring expiry therefore goes beyond reading `notAfter` or a registration expiration date. You must maintain an owned inventory, verify live status at endpoints and providers, monitor renewal/rotation workflows themselves, distinguish early warnings from active outages, and confirm after changes that systems are genuinely using the new certificate or credential.

## 1. Three Asset Groups and Three Expiry Models

These three asset groups have distinct management mechanisms:

| Group | Examples | What Expires? | Potential Consequences |
|---|---|---|---|
| Certificates | TLS server/client certificates, mTLS certificates, signing certificates | Certificate validity window, typically defined by `notBefore` and `notAfter` | TLS handshakes rejected, clients stop trusting servers, service-to-service auth fails, signatures become invalid |
| Domains | `example.com`, separately registered subdomains, API or website domains | Domain registration/renewal rights at the registrar or registry | Domain may stop resolving, enter hold/deletion, or be re-registered by someone else after expiration |
| Credentials | API keys, OAuth client secrets, cloud access keys, service account keys, SSH keys/certs, DB credentials | Validity enforced by the issuing system or internal policy; some keys have no automatic expiry | Requests rejected, workloads lose permissions, pipelines/integrations halt, or stale credentials linger too long |

Never confuse domain expiration dates with DNS TTL. TTL controls how long resolvers cache a DNS record; it is not when domain registration expires. Similarly, TLS certificate expiration differs from private key compromise or certificate revocation prior to expiry. Each risk needs dedicated signals and runbooks.

## 2. Building an Owned Inventory with Reliable Data Sources

You cannot alert effectively if you do not know which certificates, domains, and credentials you own. The inventory should store metadata pulled from certificate managers, cloud secret managers, registrars, DNS inventories, CMDBs, service catalogs, deployment platforms, and IAM systems.

Recommended fields:

| Field | Meaning |
|---|---|
| `asset_id` | Stable identifier containing no secrets |
| `asset_type` | `tls_certificate`, `domain`, `api_credential`, `oauth_client_secret`, `cloud_key`, etc. |
| `asset_ref` | Reference to the object in the management system, never the secret value |
| `service` / `environment` | Consuming service and environment |
| `owner_team` / `owner_contact` | Team responsible for renewal or rotation |
| `not_after` / `expires_at` | Expiration timestamp in UTC if the asset has an expiry |
| `issuer` / `provider` / `registrar` | Issuing authority or provider |
| `endpoint` / `hostname` / `consumer` | Where the asset is actively used |
| `renewal_method` | ACME, cert-manager, registrar auto-renew, secret manager rotation, or manual |
| `renewal_status` | Enabled, pending, failed, unknown, etc., per source |
| `last_verified_at` | Timestamp of the last live status check |
| `rotation_window` | Time needed to deploy and cut over |
| `criticality` | Importance of the service or dependency |

The inventory needs processes to discover new assets, update changing owners, and retire decommissioned assets. A record without an owner cannot generate an actionable alert. When an owner cannot be determined, route to a platform/asset-governance team to triage and assign ownership; never send it to an unmonitored catch-all mailbox.

### Choosing Data Sources by Asset Type

- Certificates served at endpoints: verify via TLS handshakes externally or from key network zones.
- Certificates in secret stores: read expiry metadata from the certificate manager or secret manager; never read private keys to emit metrics.
- Domains: retrieve expiry dates and auto-renew status from supported registrar/registry APIs; RDAP/WHOIS can supplement data but should not be the sole operational source.
- Credentials: read metadata from IAM/secret managers, including expiry, active status, rotation policy, and last-used timestamps if supported.
- Workloads using credentials: check authentication outcomes or rotation status on the consumers themselves to verify the new credential is actually in use.

Never assume an asset has been renewed just because an inventory record shows a new date. Confirm the provider issued it, the endpoint installed it, and consumers authenticate successfully with it.

## 3. Monitoring TLS Certificates

An X.509 certificate has a validity period defined by `notBefore` and `notAfter`. For TLS servers, clients validate the trust chain, hostname/SAN, validity window, algorithms, and other verification policies. Expiration is a common failure, though not the only one.

Key aspects to monitor:

- `notAfter` expiration date of the certificate actively presented by the endpoint.
- Expiration dates of intermediate certificates and related chain components.
- Whether the hostname matches SANs; whether the cert matches the intended endpoint/virtual host.
- Whether the chain connects to a trust anchor used by clients.
- Issuer, serial number, fingerprint, and issuance time to detect certificate updates.
- Issuance, deployment, reload/restart, and post-renewal verification status.
- Whether endpoints span multiple replicas/regions; an old node may still present an expiring cert.

Do not inspect certificates only inside secret stores. Probe endpoints along network paths representative of real clients. A new certificate may be issued yet never attached to an ingress, load balancer, API gateway, or pod; conversely, an endpoint may update while inventory lags behind.

### Distinguishing Expiry from Other TLS Failures

TLS handshakes can fail due to hostname mismatches, missing intermediate certs, untrusted CAs, skewed system clocks, incompatible protocols/ciphers, or revoked certificates. A `certificate expires soon` alert does not catch these issues. Maintain active TLS verification probes and separate alerts for `probe_success` or handshake errors.

## 4. Checking TLS Endpoints with Blackbox Exporter

Prometheus Blackbox Exporter can probe HTTPS endpoints and expose TLS certificate metrics, where `probe_ssl_earliest_cert_expiry` represents the earliest expiration timestamp in the probed certificate chain as a Unix timestamp.

Example scrape configuration:

```yaml
scrape_configs:
  - job_name: blackbox-https
    metrics_path: /probe
    params:
      module: [http_2xx]
    static_configs:
      - targets:
          - https://api.example.com/health
          - https://www.example.com/
    relabel_configs:
      - source_labels: [__address__]
        target_label: __param_target
      - source_labels: [__param_target]
        target_label: instance
      - target_label: __address__
        replacement: blackbox-exporter.monitoring.svc:9115
```

This is a structural example; configure appropriate Blackbox modules and verify TLS validation, timeouts, redirects, DNS, and network routes in your real environment. Keep test endpoints or unowned URLs out of production target lists.

### Calculating Remaining Time

Because `probe_ssl_earliest_cert_expiry` is a Unix timestamp in seconds, calculate remaining seconds as:

```promql
probe_ssl_earliest_cert_expiry - time()
```

Example alert for under 30 days remaining:

```promql
(
  probe_ssl_earliest_cert_expiry - time()
) < 30 * 24 * 60 * 60
```

And alert when endpoint probing fails:

```promql
probe_success == 0
```

In production, scope by job/environment and add `for` to filter transient flaps. Missing-metric alerts must also be handled; comparison expressions do not fire when a series disappears. Use `absent()` or a dedicated inventory/scrape health rule to catch targets no longer being scraped.

## 5. Domain Registration and DNS Are Separate Layers

Domain registration is managed by registrars and registries. DNS zones hold A/AAAA, CNAME, MX, TXT, NS, and other records. An expired domain can strip control over the domain; misconfigured DNS can break resolution even while the domain remains active.

Monitor at minimum:

- Registration expiry date and domain status at the registrar.
- Whether auto-renew is enabled; whether payment methods or billing have issues.
- Whether the registrar account and contact emails remain accessible.
- Whether the domain is in `hold`, `pending delete`, `redemption`, or another restricted status.
- Whether nameserver delegation is correct; whether DNSSEC/DS records are valid if used.
- Whether key records resolve accurately from supported resolvers and regions.
- Whether the domain is used in certificate SANs, OAuth redirect URIs, webhook callbacks, or email routing.

### Independent DNS Checks

DNS probes should verify both returned answers and expected record types. Examples:

```bash
dig +noall +answer api.example.com A
dig +noall +answer example.com NS
dig +noall +answer example.com MX
```

These commands illustrate queries; compare outputs against expected configuration and test from multiple resolvers/regions where needed. A working DNS answer does not prove the domain registration is current or that traffic reaches a healthy endpoint.

RDAP/WHOIS data can suffer from caching, rate limits, or registry differences. Ideally fetch expiry and auto-renew status from your organization's registrar account/API, then cross-check registry data as needed. Alert on API failures or unreadable data because an `unknown` status does not mean the domain is valid.

## 6. Monitoring Credentials and Secret Expiry

Credentials take many forms with varying lifecycles:

- Service or vendor API keys.
- OAuth client secrets and signing keys.
- Cloud access keys/service account keys.
- Database passwords, broker credentials, and service-to-service tokens.
- SSH keys, SSH certificates, and client mTLS certificates.
- Tokens or credentials used in CI/CD, backups, monitoring, and automation.

Not every credential has a provider-enforced expiration date. For keys without built-in expiry, the inventory should still track `rotation_due_at` or `last_rotated_at` per internal policy. Never emit secret values into Prometheus labels, logs, annotations, dashboards, or tickets. Export only safe metadata such as opaque references, owners, credential types, expiry timestamps, and rotation state.

### Monitor Both Providers and Consumers

A credential may be newly generated in a secret manager while workloads still run on the old version due to missing reloads, caching, or skipped deploys. Check:

- Expiry metadata and active/disabled/revoked state at the provider.
- Whether the new secret version was generated and distributed.
- Whether all consumers received the new version; whether any old consumer remains active.
- Authentication success/error rates per consumer post-rotation.
- Whether the old credential was revoked after cutover verification.
- Whether last-used timestamps or audit events show the old key is still in use.

Do not revoke the old key the instant a new key is generated if consumers have not migrated yet. Conversely, do not leave both keys active indefinitely out of reluctance to finish rotation.

## 7. Safe Renewal and Rotation Workflows

Renewing certificates, domains, and credentials all require planning ahead of expiry, though their technical sequences differ.

### Certificate Renewal

1. Confirm issuer, SANs, key usage, chain, endpoints, and owner.
2. Verify ACME/cert-manager or the issuance workflow has permissions and quota.
3. Request a new certificate with proper SANs and validity period.
4. Deploy cert/key to secret stores, ingresses, load balancers, or services safely.
5. Reload/restart required components and verify endpoints present the new serial/fingerprint.
6. Probe TLS across representative network paths, checking chain and hostname.
7. Confirm every replica/region updated; retire the old cert per policy.

### Domain Renewal

1. Confirm registrar, registrant account, billing owner, and expiry date.
2. Verify auto-renew, payment method, and contact email.
3. Renew ahead of expiry; never wait for redemption/hold status.
4. Confirm the registrar displays the new expiry date and normal domain status.
5. Verify nameservers, DNSSEC, and resolution of critical records.
6. Verify dependent certificates, redirect URIs, and integrations.

### Credential Rotation

1. Identify every consumer, current permissions, and owner.
2. Create a new credential with least privilege and store it in the secret manager.
3. Update consumers using an overlap strategy; if the provider supports two simultaneous keys, keep the old key briefly during a defined transition window.
4. Verify authentication and business functionality on each consumer.
5. Shift traffic/workloads fully to the new credential.
6. Revoke the old credential, confirm no consumer still depends on it, and record an audit log.

If the provider does not support overlap, schedule a maintenance window or design a dedicated cutover procedure with rollback. Never revoke automatically before verifying the new credential works.

## 8. Setting Lead Time by Remediation Time

Alerting just one day before expiry is often too late when approvals, procurement, DNS propagation, certificate issuance, or multi-consumer coordination are needed. Calculate lead time from real work:

\[
\text{Required lead time} = \text{approval} + \text{issuance/renewal} + \text{deployment} + \text{verification} + \text{buffer}
\]

Example starting policy:

| Time Remaining | Suggested Action | Route |
|---|---|---|
| 90 days | Confirm owner, renewal method, and plan; verify auto-renew | Planning ticket |
| 60 days | If no renewal job or approval exists, create priority task | Owner team |
| 30 days | High-priority alert if no proof of successful renewal/rotation | Service owner/platform |
| 14 days | No confirmed rollout plan or renewal failing | Page/urgent ticket by criticality |
| 7 days | Urgent action, daily tracking, and fallback preparation | On-call/platform owner |
| 72 hours or expired | Treat as immediate risk or active incident if services are impacted | Impact-based page |

These thresholds are illustrative. An automated certificate renewal with a proven pipeline may use a different lead time from a manually renewed domain. Credentials for payment systems or production control planes may need longer lead times than test-environment keys.

Do not page on every asset at the 90-day mark. The goal is to open tickets early enough to finish work cleanly, then escalate urgency if progress stalls, renewals fail, or remaining time falls below required lead time.

## 9. Monitoring Auto-Renew and Rotation Jobs

An expiry date alone does not tell you whether renewal is working. Track each step of automation:

- Are renewal/rotation jobs scheduled and running on time?
- Do jobs fail due to permissions, quotas, ACME challenges, DNS, provider APIs, or billing?
- Was the new certificate/credential generated?
- Was the new secret version distributed to every consumer?
- Have endpoints/consumers confirmed using the new version?
- Were old credentials/certificates revoked or retired per policy?
- Does the alert resolve only after live checks pass?

Emit metrics for last run time, last success time, consecutive failure count, time until next retry, and rollout status. Never treat a job exit code of 0 as end-to-end proof if deployment or reload steps can still fail afterward.

### Never Let Monitoring Go Silent When Inventory Drops Out

If an exporter stops running, expiry metrics can vanish and a `< 30 days` alert has no series to evaluate. Maintain separate alerts for scrape failures, exporter health, inventory freshness, and observed asset counts. A monitoring system that no longer sees a certificate cannot assume that certificate is safe.

## 10. Example Metrics and Prometheus Alert Rules

For endpoint certificates, use `probe_ssl_earliest_cert_expiry`. For domains and credentials, an internal exporter can emit timestamp metadata from registrars/secret managers without exposing secret values.

Example custom metrics:

```text
platform_domain_expiry_timestamp_seconds{
  domain="example.com",
  owner_team="platform",
  environment="production"
} 1798761600

platform_credential_expiry_timestamp_seconds{
  credential_ref="payments-api-key-primary",
  owner_team="payments",
  environment="production"
} 1796173200
```

Labels must contain only non-sensitive metadata with controlled cardinality. Never put keys, tokens, secret values, personal emails, or auth payloads into metrics. Timestamps are illustrative; real metrics must come from authoritative sources and clearly state seconds as the unit.

Example certificate alert rules under 30 and 7 days:

```yaml
groups:
  - name: certificate-expiry
    rules:
      - alert: TLSCertificateExpiresSoon
        expr: (probe_ssl_earliest_cert_expiry - time()) < 30 * 24 * 3600
        for: 15m
        labels:
          severity: warning
          urgency: normal
          team: platform
        annotations:
          summary: "TLS certificate expires soon: {{ $labels.instance }}"
          description: "Certificate has less than 30 days remaining. Verify owner, chain, and renewal status."
          runbook_url: "https://runbooks.example/certificate-renewal"

      - alert: TLSCertificateExpiresCriticalSoon
        expr: (probe_ssl_earliest_cert_expiry - time()) < 7 * 24 * 3600
        for: 10m
        labels:
          severity: critical
          urgency: high
          team: platform
        annotations:
          summary: "TLS certificate expires in under 7 days: {{ $labels.instance }}"
          description: "Immediately verify re-issuance, deployment, and endpoint probing."
          runbook_url: "https://runbooks.example/certificate-renewal"
```

Example domain/credential rules:

```yaml
      - alert: DomainRegistrationExpiresSoon
        expr: (platform_domain_expiry_timestamp_seconds - time()) < 30 * 24 * 3600
        for: 1h
        labels:
          severity: warning
          urgency: normal
          team: platform
        annotations:
          summary: "Domain expires soon: {{ $labels.domain }}"
          description: "Check registrar, auto-renew, billing, and DNS delegation."

      - alert: ProductionCredentialExpiresSoon
        expr: (platform_credential_expiry_timestamp_seconds{environment="production"} - time()) < 14 * 24 * 3600
        for: 30m
        labels:
          severity: warning
          urgency: high
          team: platform
        annotations:
          summary: "Production credential expires soon"
          description: "Check consumers, rotation plan, and post-cutover verification."
```

These rules illustrate structure, not universal organizational thresholds. Ensure timestamps come from trusted sources, metrics contain no secrets, owner labels route accurately, and missing/stale data has dedicated alerts. Across multiple lead-time tiers, avoid firing multiple independent pages for the same asset; open tickets at distant milestones and page only as deadlines near or renewals fail.

## 11. Distinguishing Expiry Warnings from Active Auth Failures

These two alert classes must route differently:

| Situation | Meaning | Response |
|---|---|---|
| Certificate has 60 days left, auto-renew disabled | Proactive addressable risk | Ticket to owner |
| Certificate has 14 days left, renewal job repeatedly failing | High risk, early intervention needed | Page/urgent ticket per criticality and lead time |
| TLS probe fails due to expired cert | Active endpoint impact | Page owning service/platform team |
| Domain has 30 days left, auto-renew confirmed and registrar billing healthy | Controlled risk needing verification | Tracking ticket, no repeat pages |
| Domain enters redemption/hold or DNS delegation fails | Risk of losing domain resolution/control | Page per scope of affected services |
| Credential has 7 days left, consumers migrated, old key unrevoked | Incomplete rotation | Priority ticket reminding owner to revoke |
| Credential unexpectedly revoked, auth failures climbing | Active incident | Page owning service/IAM team |

Upcoming expiry is typically planned maintenance; handshake or authentication failures impacting users are active incidents. Do not assign the same severity to both just because both involve certificates or credentials.

## 12. Validating Inventory Accuracy and Avoiding False Alerts

Data sources can become inaccurate or stop representing live assets. Verify:

- Does the domain match the right registrar and registrant account; do aliases or subdomains have separate expiries?
- Does the inventory certificate match the serial/fingerprint actually presented at the endpoint?
- Does the endpoint span multiple VIPs, regions, load balancers, or replicas; do probes cover all key paths?
- Does the certificate chain have an intermediate expiring sooner than the leaf certificate?
- Was the credential rotated or revoked prior to expiry; did metadata update afterward?
- Which consumers still use the old credential; does the secret store serve stale versions or caches?
- Do timestamps use the right timezone and units; were seconds and milliseconds confused?
- Is the exporter scraping stale values after an asset was deleted or replaced?
- Is auto-renew genuinely enabled at the provider or only in local config?

When decommissioning an asset, confirm no consumers, endpoints, or integrations still rely on it before removing it from inventory. Dropping an asset simply because a probe stopped seeing it can hide an endpoint that is temporarily unreachable.

## 13. Dashboards and Actionable Notifications

Expiry dashboards should give operators an actionable work queue, not just a chart of days remaining. Useful columns:

- Asset type and safe name/hostname/ref.
- Service, environment, owner team, and contact.
- Expiry date and days remaining.
- Provider/issuer/registrar and auto-renew status.
- Renewal/rotation status, last run, and latest error.
- Whether endpoints/consumers have verified the new version.
- Active ticket/change/incident link.
- Runbook and next step.

Notifications should state asset ref, owner, time remaining, expiry source, renewal state, affected services, and the first action. Never send private keys, API tokens, or secret contents in alerts. If an asset lacks an owner, route notifications to the ownership triage group rather than simply displaying "unknown."

### Example Notification

```text
[TICKET][HIGH] Payments API credential has 14 days remaining

Asset: payments-api-key-primary
Service/environment: payments / production
Owner: payments-platform
Expiry: 2026-12-15 00:00 UTC
Source: secret manager metadata
Rotation status: no consumer has verified the new key yet

First actions:
1. Confirm list of consumers and owner.
2. Generate new credential with least privilege.
3. Deploy with overlap and verify authentication.
4. Revoke old key only after confirming all consumers cut over.

Runbook: https://runbooks.example/credential-rotation
```

This payload is illustrative; in production, timestamps, owners, status, and URLs must come from live sources.

## 14. Runbook for Expiring Certificates

A certificate runbook should answer:

1. Which endpoints present the certificate and which services depend on it?
2. What are the current issuer, serial, SANs, chain, and `notAfter`?
3. Who owns the certificate, CA account, and issuance workflow?
4. Is renewal automated or manual; is the latest error in ACME challenge, permissions, or quota?
5. How will the new cert be deployed to secret stores, ingresses, load balancers, or workloads?
6. Is a reload/restart needed; how will open connections be affected?
7. How do you verify every region/replica presents the new cert?
8. How do you roll back if the new cert has wrong SANs, chain, or key pair?
9. When can the old cert be revoked or deleted?
10. What are the criteria to close the ticket/alert and update inventory?

Illustrative OpenSSL verification commands:

```bash
openssl s_client -connect api.example.com:443 -servername api.example.com </dev/null
```

```bash
openssl s_client -connect api.example.com:443 -servername api.example.com </dev/null 2>/dev/null \
  | openssl x509 -noout -subject -issuer -serial -dates -ext subjectAltName
```

Never pass private keys on the command line or print them to logs. When checking chains, use the exact SNI and trust store matching clients. A certificate returned by `openssl s_client` does not by itself prove all clients trust it; verify chain/hostname and probe from real client environments.

## 15. Runbook for Expiring Domains

A domain runbook should include:

- Registrar, account owner, and emergency access procedures.
- Registrant contact, recovery email, and payment method verified per security policy.
- Expiry date per registrar/registry and auto-renew status.
- Grace/redemption windows and consequences if missed.
- Current nameservers, DNSSEC/DS records, DNS provider, and zone owner.
- Dependent services, certificates, redirect URIs, email, and webhooks.
- Ticket/change reference, approver, and proof of renewal.
- Post-renewal steps to verify DNS delegation and website/API reachability.

Never store registrar passwords or recovery codes inside runbooks. Link to access-controlled password/secret managers. After renewing a domain, verify status at the registrar and test DNS resolution across multiple resolvers; do not rely solely on a billing receipt email.

## 16. Runbook for Rotating Credentials

A credential runbook must map consumers before changing anything:

1. Locate all workloads, jobs, CI pipelines, integrations, and operators using the credential.
2. Verify current permissions, scope, and expiry of the old key.
3. Generate the new key in the secret manager with least privilege and expiry metadata.
4. Update one canary consumer first; verify auth success and business transactions.
5. Roll out sequentially to remaining consumers; watch auth failures, rate limits, and dependency errors.
6. Confirm zero remaining usage of the old key via audit/last-used data where available.
7. Revoke the old key; confirm no legitimate requests still rely on it.
8. Update inventory, new expiry, owner, rotation timestamp, and ticket.

If credential compromise is suspected, treat it as a security incident under separate procedures: restrict permissions, revoke/rotate immediately, and audit access and usage scope. Never wait for an expiry threshold to act.

## 17. Testing Expiry Alerts and Renewal Workflows

A system that only checks timestamps does not prove renewals work. Test the full lifecycle:

1. **Expiring certificate:** set test certs to 60/30/14/7-day marks; verify alerts fire and route to the right owner.
2. **Certificate chain:** test a valid leaf with an earlier-expiring intermediate; confirm probes detect the earliest expiry or chain error.
3. **Hostname mismatch:** use a cert lacking matching SANs; verify TLS health alerts fire independently of expiry alerts.
4. **One un-updated replica:** deploy a new cert to part of an endpoint pool; verify probes detect the node/region still serving the old cert.
5. **Failed renewal job:** simulate permission, DNS challenge, or provider API failures; confirm job failure alerts and expiry warnings stay intact.
6. **Domain auto-renew:** test registrar metadata, payment failure, and expiry timestamps; verify unknown status triggers alerts.
7. **DNS delegation:** simulate broken NS/DNSSEC in staging; verify DNS probes fail even while the domain is unexpired.
8. **Credential rotation overlap:** generate a new key, cut over canary, cut over all consumers, and revoke the old key; confirm events at each stage.
9. **Consumer still on old key:** leave one test consumer on the old version; verify rotation checks block ticket closure.
10. **Exporter data loss:** stop the exporter or registrar API; confirm freshness/scrape alerts detect lost visibility.
11. **Missing owner:** strip owner from a test record; confirm routing to the inventory governance queue.
12. **Wrong timestamp/unit:** emit millisecond timestamps instead of seconds or ambiguous timezones; confirm validation prevents bogus alerts.
13. **Resolution post-renewal:** issue and deploy the new cert/key; confirm alerts resolve only after live endpoints/consumers are verified.
14. **No secret leakage:** inspect metrics, logs, notifications, and tickets; confirm zero private keys, tokens, or secret values appear.

Track percentage of assets with owners, percentage of expiries backed by fresh data, failed renewals, assets renewed ahead of lead time, expiry-caused incidents, endpoints still presenting old certs, and consumers still using old credentials. These metrics measure inventory and rotation health, not just alert volume.

## 18. Expiry Monitoring Specification Template

```text
Asset ID / asset type:
Service / environment / criticality:
Hostname/domain/credential reference (no secrets):
Owner team and escalation contact:
Provider / issuer / registrar / secret manager:
Expiry timestamp and timezone:
Authoritative data source:
Last verified at / inventory freshness:
Active endpoints/consumers:
Certificate SANs/chain or credential scope:
Auto-renew/rotation method:
Renewal job status and last success:
Required lead time:
Warning/ticket thresholds:
Urgent/page threshold:
Fallback if renewal fails:
Runbook/dashboard:
Ticket/change reference:
Post-renewal verification criteria:
Old-asset revocation/cleanup criteria:
Test scenarios:
Approver and review date:
```

Before enabling production alerts, confirm assets exist in an owned inventory; expiry dates come from authoritative sources; live endpoints or consumers are verified; lead times cover approval, renewal, deployment, and verification; early warnings open tickets to the right group; imminent expiries or failed renewals escalate by impact; and after renewal, all endpoints/consumers use the new asset before closing work. Monitoring both expiry and rotation status lets operations handle risks predictably before they become service outages.
