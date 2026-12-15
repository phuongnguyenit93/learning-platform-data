# Remove stale DNS

## Context

DNS is the layer that routes domain names to addresses or services. During development, deployment, migration, and system retirement, DNS records are often created quickly yet rarely reviewed when assets are replaced. An old hostname may keep pointing to a reassigned IP, a CNAME may point to a deleted cloud service, or a wildcard record may expand resolution scope unexpectedly.

Stale DNS refers to records that no longer serve a current purpose, lack an owner, or no longer match the asset lifecycle. A dangerous subset is dangling DNS: a record still pointing to a target resource no longer controlled by the owner. Attackers can register or recreate the target resource via provider mechanisms and serve content under the organization's legitimate hostname. This risk is commonly called subdomain takeover.

Removing old records shrinks the attack surface, avoids routing to unmanaged assets, and reduces hostname hijacking risk. However, deleting DNS can disrupt applications, email, domain verification, or partner integrations. Therefore, record state, owner, and dependencies must be verified before changing; after changes, verify results on authoritative DNS servers and monitor impact over a timeframe suited to the TTL.

## Learning outcomes

After this lesson, learners can:

- Identify stale, unowned DNS records and records pointing to uncontrolled resources.
- Distinguish stale DNS from dangling DNS and understand subdomain takeover risks.
- Collect evidence, identify dependencies, and assess impact before deletion.
- Sequence service shutdown, record removal, and safe resource release.
- Verify changes, account for DNS caching, and prevent stale records from reappearing.

## 1. How does DNS sit within the attack surface?

A domain name can lead to websites, APIs, management portals, VPNs, email systems, verification services, or vendor platforms. Every public record is part of the access map. Stale records can leak internal system names, create paths to unprotected resources, or send users to unintended destinations.

Common record types to review:

| Record type | Function | Risks when outdated |
|---|---|---|
| A / AAAA | Maps hostname to IPv4 / IPv6 address | Points to old IP, reassigned IP, or service no longer owned by the organization |
| CNAME | Alias pointing to another hostname | Cloud or SaaS target deleted while alias remains |
| NS | Specifies authoritative DNS servers for a zone or delegation | Old delegation can hand over control of a domain branch |
| MX | Specifies mail-receiving servers | Email may route to legacy systems or unmanaged providers |
| TXT | Stores verification data, SPF, DKIM, DMARC, and integration info | Old verification tokens or outdated email policies can linger |
| SRV | Publishes services and ports | Clients may keep seeking retired services |
| CAA | Restricts certificate authorities allowed to issue certificates | Old policy may no longer reflect authorized providers |
| PTR | Maps IP address back to hostname | Misaligned reverse DNS can affect checks and operations |

Not every stale record can be deleted immediately. A TXT record may prove ownership to a vendor; an MX record may support a forwarding mail flow; an NS record may delegate an active child zone. Determine purpose before making changes.

## 2. Distinguishing stale records and dangling records

A **stale record** is a record no longer needed or whose target info no longer matches the current design. For instance, `old-api.example.com` still points to a decommissioned server. If the server is retired and the IP returned to the pool, the record may route users to another party in the future.

A **dangling record** is a record referencing a target that no longer exists or is no longer controlled by the organization while the DNS record remains published. For example, a CNAME points to a SaaS platform app that was deleted. If the platform lets others register the same identifier, an attacker can claim the target and serve content under the organization's hostname.

**Subdomain takeover** occurs when an attacker claims the target resource of a dangling record and makes the organization's hostname point to attacker-controlled content. Depending on the application, consequences include phishing under a trusted domain, serving malicious content, harvesting credentials, abusing cookies, or bypassing hostname-based trust controls.

A record returning NXDOMAIN does not automatically prove the parent record is safe. Inspect the CNAME chain, delegations, wildcards, provider resource state, and whether another party can re-register the target. Conversely, a responding target does not prove it is under organizational control; reconcile owner and provider accounts.

## 3. Detecting records requiring review

Inventory sources should combine:

- Zone files and authoritative DNS configurations from each provider.
- Lists of registered domains, subdomains, and delegations.
- CMDB or inventories linking hostnames to apps, IPs, cloud resources, and owners.
- Cloud inventories, load balancer configs, storage, CDNs, container ingresses, and SaaS services.
- DNS query logs, resolver logs, web access logs, and application telemetry.
- Change records, deployment tickets, migration plans, and retirement records.
- Internet surface scan results and digital certificate data.

Compare records against current assets to find cases such as: missing owner, unresolvable target, target returning provider error pages, IP no longer belonging to the organization, CNAME pointing to deleted resources, NS pointing to unmanaged servers, or hostnames inactive for long periods.

Do not rely solely on "no recent queries observed" to conclude a record is unneeded. An emergency service, seasonal system, or rarely used integration may generate zero traffic during the observation window. Combine operational data with owner confirmation.

## 4. Verification and impact assessment

For each candidate record, gather:

1. Full name, record type, value, TTL, zone, and authoritative DNS servers.
2. Technical owner, application, environment, and business purpose.
3. Target resource and the cloud account or provider owning that resource.
4. Resource state: active, stopped, deleted, expired, or unknown.
5. Traffic and dependent clients, including internal clients, partners, and automated jobs.
6. Relationships to TLS certificates, email, SSO, domain verification, and related records.
7. Evidence of whether the target can be re-registered or controlled by another party.

Query authoritative DNS servers to distinguish source data from resolver caches. Trace CNAMEs to the final target, identify the provider, and check resource state through organization-authorized management channels. Never attempt to register or claim third-party resources to "verify" takeover; use configuration evidence, account status, and provider-approved verification processes.

Assess impact by domain scope, service type, user volume, data, and hostname trust level. A record pointing to a login portal or API may carry higher impact than an unused test hostname. An MX or NS record may affect more systems than a single A record.

## 5. Planning safe removal

Before deleting, confirm service owner approval and migration plans for dependent clients. For scheduled service retirements, define a clear change sequence:

1. Identify clients, integrations, certificates, redirects, email, and automation using the hostname.
2. Communicate the change window and provide replacement hostnames if needed.
3. Migrate clients to the new target or halt access per plan.
4. Verify traffic to the old hostname has dropped to acceptable levels with no critical dependencies remaining.
5. Delete the old DNS record from the authoritative zone.
6. Verify DNS answers and monitor post-change errors.
7. Release target resources only after removing DNS references that could allow others to reclaim the hostname.

The sequence may differ for confirmed dangling records. If a CNAME points to an uncontrolled external resource posing takeover risk, prioritize removing the DNS reference via emergency change procedures, then complete investigation and record updates. Do not delay removing a confirmed takeover path merely to wait for a standard maintenance window.

For active records undergoing migration, lower the TTL before cutover to shorten how long caches hold old values. Lower the TTL early enough for resolvers to pick up the new TTL before changing the record. A low TTL does not clear caches already stored under the prior TTL and does not guarantee every client obeys DNS standards.

## 6. Executing changes and access control

Changes must go through MFA-protected DNS admin accounts with least privilege and proper approval workflows. Record the zone, record set, old value, new value, requester, approver, timestamp, and rationale. For automated changes, retain configuration versions or commits for traceability.

Before deletion, export or back up current records using the organization's configuration management mechanism. Define a rollback plan if missed dependencies emerge. Never restore a dangling CNAME pointing to a resource claimable by another party; in that case, rollback must use a verified target under organizational control.

If deleting many records, group them by zone, application, or owner. Execute in batches, verify after each batch, and retain stop capability on errors. NS, MX, domain-verification TXT, and CAA records often carry broad impact; require deeper review before modifying.

## 7. Post-deletion verification

After the change, verify at least:

- Authoritative DNS servers no longer return the deleted record.
- Key resolvers return expected results after caches expire.
- CNAME chains or delegations no longer point to uncontrolled resources.
- Applications, APIs, email, domain verifications, and dependent integrations operate as designed.
- No replacement hostnames or automated records are unexpectedly recreated.
- Application, DNS, and monitoring logs show no abnormal error spikes.

Note that deleting a record from a zone does not immediately invalidate all caches. Resolvers may retain old answers until TTL expiry; some clients cache longer or use private DNS. Monitor for a period suited to the pre-/post-change TTL, service criticality, and client behavior.

If disruption occurs, determine root cause before restoring. You may need to restore a valid record, update clients, or fix application configs. Never restore a dangling reference just to make a service respond temporarily.

## 8. Preventing stale DNS from reappearing

DNS must be managed alongside the asset lifecycle. When creating a hostname, require metadata including owner, application, environment, purpose, target resource, and review date. When creating or deleting cloud resources, pipelines should check dependent records. When retiring a service, the decommission checklist must cover DNS, certificates, redirects, secrets, and inventory.

Useful preventive measures:

- Manage zones as versioned configurations under change control.
- Automatically detect records mismatched with cloud inventories or provider accounts.
- Tag temporary hostnames with owners and review deadlines.
- Periodically check for dangling CNAMEs and delegations.
- Restrict permissions to create, modify, and delete records; enable audit logging.
- Integrate DNS into resource provisioning and decommissioning workflows.
- Review wildcard records and domain-verification records.
- Alert when a record's target is deleted or changes ownership.

Do not auto-delete records based solely on record age or absence of query logs. Automation should surface candidates, gather evidence, and require confirmation per policy. Auto-delete only when the organization has clear rules, narrow scope, safe rollback, and tested handling for that record type.

## 9. Example: CNAME to a retired service

A product team created `preview.example.com` as a CNAME pointing to a preview app on a SaaS platform. When the project ended, the team deleted the app at the provider but forgot to remove the CNAME. The DNS zone still published the alias. Another party could create a new resource with that identifier if the provider allowed re-registration.

The security team detected the target returning an unconfigured state. They checked inventory, confirmed the project owner, and checked the SaaS account to confirm the app was deleted. Because the hostname had no remaining purpose and posed a takeover risk, the DNS team removed the CNAME under an emergency workflow, verified authoritative answers, and checked key resolvers. They then updated inventory, closed the ticket with evidence, and added dangling-CNAME checks to the decommission process.

If the hostname were still used by another team, responders would need to verify dependencies and move the service to a controlled target before completing the change. Never treat a project team shutting down as proof that a hostname has no remaining users.

## 10. Evidence and operational metrics

For each processed record, retain: record name and type, zone, before/after values, TTL, target resource, owner, discovery source, target state evidence, impact assessment, approval, change timestamp, authoritative lookup results, and post-change monitoring results.

Track these metrics:

- Number of records without an owner or unlinked to an inventory asset.
- Number of dangling CNAMEs, delegations, or records pointing to deleted resources.
- Time from detection to confirmation and removal of dangling records.
- Percentage of DNS changes with owner, approval, and post-change evidence.
- Number of outages caused by accidental record deletion and recovery time.
- Percentage of temporary records reviewed or expired on schedule.
- Number of cloud resources released while DNS references still exist.

Metrics should not incentivize deleting as many records as possible. The goal is reducing unneeded records without breaking legitimate services. Track both stale record reduction and change-induced incidents to assess quality.

## 11. Common mistakes

**Deleting by record age.** Long-standing records may still serve critical systems. Confirm owner, dependencies, and traffic.

**Checking only DNS resolution.** A CNAME may resolve while its target is controlled by someone else. Verify resource ownership at the provider.

**Releasing resources before removing DNS.** If a hostname still points to a released cloud or SaaS resource, someone else can re-register the target and hijack the hostname.

**Assuming TTL equals exact propagation time.** Resolvers and clients cache differently. Verify across multiple resolvers and monitor applications.

**Not managing automated records.** Pipelines may recreate records after manual deletion by operations. Fix the configuration source or provisioning workflow.

## 12. Removal checklist

- [ ] Record reconciled against authoritative zone and inventory.
- [ ] Hostname owner, purpose, and dependencies verified.
- [ ] Target resource and provider control verified.
- [ ] Risk of dangling DNS or subdomain takeover assessed.
- [ ] Dependent clients and integrations have migration or shutdown plans.
- [ ] Change has approval, saved prior values, and safe rollback plan.
- [ ] Record deleted before releasing resources that could be reclaimed.
- [ ] Authoritative DNS and key resolvers verified post-change.
- [ ] Related applications, email, certificates, and integrations monitored.
- [ ] Inventory, documentation, and decommission process updated.

## 13. Applied exercise

An organization reviews its public zone and finds three records: `old-api.example.com` is an A record pointing to a cloud IP returned to the pool; `files.example.com` is a CNAME to a deleted SaaS storage service; `mail.example.com` is an MX record with no query logs in 45 days. None of the three records has a clear owner in the inventory.

Create an action plan:

1. Identify data sources to check for each record and how to verify target control.
2. Analyze risks if the IP is reassigned or the SaaS resource can be re-registered.
3. Determine information needed before deciding on the MX record.
4. Order the handling steps, accountable owners, communications, and rollback plan.
5. Write post-deletion verification steps and how to update the decommission process.

Do not conclude the MX record is stale solely due to zero query logs. Seek confirmation from the email owner, provider, and mail flow configs before changing. For the two records pointing to uncontrolled resources, prioritize verifying and removing references posing takeover risk.

## Conclusion

Removing stale DNS is part of asset lifecycle management and attack surface reduction. Inventory records from authoritative sources, verify targets and dependencies, address dangling records promptly, coordinate DNS removal order with resource release, and verify post-change outcomes. Embed ownership and DNS checks into provisioning, migration, and decommissioning workflows to keep stale references from returning.
