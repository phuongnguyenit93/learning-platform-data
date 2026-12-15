# Retire domain: safely retiring domains in the attack surface lifecycle

## 1. Learning objectives

After this lesson, you can:

- Explain domain retirement and distinguish stopping use of a domain from letting a domain expire or losing control.
- Inventory root domains, subdomains, DNS zones, certificates, services, identities, and dependent integrations.
- Identify risks of domain takeover, dangling DNS, subdomain takeover, email spoofing, and authentication-flow hijacking.
- Plan service shutdown, redirects, DNS record removal, and handling of external dependencies.
- Execute approval, implementation, verification, rollback, and evidence retention workflows.
- Monitor a domain after retirement to detect leftover references, reappearing configurations, or third-party registration risks.

## 2. What is retiring a domain?

**Retire domain (removing a domain from active use)** is the controlled process of ending the use of a domain name in the organization's operations while handling all services, DNS records, certificates, identities, integrations, and references that depend on that domain.

A domain may be a registered root domain, a delegated subdomain, or a domain dedicated to an application, email, API, campaign, or environment. Shutting down a website does not mean the domain is retired: the domain may still be used for email, SSO login, API callbacks, ownership verification, documentation links, or vendor services.

Retirement is not just deleting DNS records. A domain may continue to be referenced in application configs, identity systems, CDNs, cloud platforms, certificate authorities, SaaS apps, mobile apps, and partner systems. Deleting DNS or dropping registration before handling dependencies can cause outages or enable others to hijack the domain.

A safe retirement process must answer:

- Which domains and subdomains are in scope?
- Who owns the domain, registrar account, and DNS?
- Which services, users, partners, and data still depend on it?
- Should redirects, registration retention, or defensive domain holding be maintained?
- Which certificates, email configs, SSO, APIs, cookies, and callbacks need updating?
- Which records or services could become dangling and hijacked?
- What conditions permit stopping resolution, transferring registrar, or ending registration?
- What evidence proves the domain was safely retired?

### 2.1. Distinguishing domain states

| State | Meaning | Risks or requirements |
|---|---|---|
| Active | Currently used for services or business operations | Maintain control, DNS, certificates, and owner |
| Planned retirement | Retirement decided, but services still operate | Build inventory, dependency plan, cutover date, and rollback |
| Decommissioning | Migrating services and removing references | Change control, verify each dependency |
| Retired but retained | No longer serves business, but organization keeps registration | Protect registrar, DNS, and contacts; may redirect or hold empty zone under control |
| Released / expired | Organization no longer retains registration | Risk of another party registering and reusing the domain |
| Transferred | Domain management transferred to another entity | Verify recipient, scope, timing, and handover record |

**Retired but retained** is generally safer than letting a valuable domain expire immediately. Decisions to retain, transfer, or release a domain must rely on risk, legal requirements, contracts, and brand strategy.

### 2.2. Domain retirement and the attack surface

A domain is a public identifier linking many components: DNS, web, email, APIs, certificates, identity providers, cloud resources, and third parties. When a domain is unmanaged while references persist, the organization can lose part of its trust boundary.

Examples:

- A DNS CNAME points to a deleted SaaS service. Another party can re-register the target service and take over the subdomain.
- A domain expires while email addresses are still used for account recovery.
- Old OAuth redirect URIs or SAML endpoints remain trusted.
- Certificates or CDN configs continue serving a hostname with no owner.
- Documentation, mobile apps, or partners continue sending users to the old domain.

Therefore, retiring a domain is an attack surface change that must be managed as a decommissioning project, not an isolated DNS deletion.

## 3. Risks of improper retirement

### 3.1. Domain expiration and domain takeover

If an organization lets a domain expire, another party can re-register it after the grace or redemption/release cycle defined by the registrar and registry. The new registrant gains control of DNS and can use the domain for other purposes.

Impacts may include:

- Receiving misdirected emails sent to addresses at the old domain.
- Creating spoofed websites or phishing login pages.
- Receiving still-active account recovery or email verification links.
- Serving malicious content at old hostnames trusted by users.
- Receiving callbacks, webhooks, or redirects that applications still send.
- Exploiting domain reputation, legacy links, or partner trust configurations.

Do not conclude a domain has no security value merely because it is inactive or unreachable.

### 3.2. Dangling DNS and subdomain takeover

A DNS record can point to an external resource that has been deleted or is no longer controlled by the organization. This is a **dangling DNS reference**. If the target service allows others to recreate the corresponding resource, they can hijack content served under the organization's subdomain.

Common examples:

- CNAME to a deleted SaaS custom hostname.
- CNAME to a web host, storage bucket, or app service no longer owned.
- Records pointing to a removed CDN, load balancer, or cloud endpoint.
- Subdomain delegated to unmanaged nameservers or DNS providers.
- A/AAAA records pointing to IP addresses reassigned by a provider to other customers.

When retiring, delete or update DNS records before releasing target resources to others. The change sequence must be verified with the provider to avoid creating a dangling window.

### 3.3. Email spoofing and unauthorized email receipt

A domain may still be used in email addresses, mailers, or account recovery flows even after a website shuts down.

Issues to examine:

- MX records still pointing to mail providers.
- SPF still permitting legacy mail-sending platforms.
- DKIM selectors and signing keys still existing.
- DMARC policy not reflecting the final state.
- Email aliases, forwarding, and admin mailboxes still active.
- External accounts recoverable via emails at the old domain.

Do not abruptly delete MX or alter DMARC if users, partners, or systems still need to receive mail during a transition period. Migrate mailboxes, aliases, and recovery mechanisms before retiring the domain.

### 3.4. Identity, SSO, and authentication

A domain may serve as an organizational identifier or endpoint in:

- OpenID Connect issuers, redirect URIs, and logout URIs.
- SAML entity IDs, assertion consumer service URLs, and metadata.
- Email domain discovery and home realm discovery.
- SCIM provisioning, webhooks, and directory synchronization.
- OAuth application registrations and trusted origins.
- Account linking, password recovery, and domain verification.
- Cookie domain attributes or origin allowlists.

Retiring a domain before updating these configurations can lock users out or leave systems trusting an endpoint no longer under control.

### 3.5. Operational and legal risks

- Bookmarks, documentation, QR codes, and old email links break.
- API clients, partners, or webhooks fail.
- Certificates expire or are revoked out of order.
- Audit data and evidence become inaccessible.
- Domain reuse causes brand confusion.
- Contracts, retention rules, or notification obligations go unmet.

## 4. Inventorying domains and dependencies

### 4.1. Defining domain scope

Compile an accurate list of:

- Root domains and separately registered variants.
- Active subdomains and known subdomains.
- DNS zones and zone delegations.
- Authoritative nameservers and DNS providers.
- Domains used for web, email, APIs, identity, marketing, support, or test environments.
- Domains registered by subsidiaries, acquired units, or vendors.
- Domains used across development, staging, and production.

Do not rely solely on publicly discovered subdomain lists. Combine registrar inventories, DNS zone exports, CMDB, IaC configs, certificate inventories, cloud inventories, and owner confirmations.

### 4.2. Inventory attributes to record

| Field | Content |
|---|---|
| Domain ID | Stable internal identifier |
| FQDN | Full domain or hostname |
| Parent zone | Parent zone or root domain |
| Registrar | Domain registrar |
| Registrant / legal owner | Registered legal entity per records |
| Registrar account owner | Team managing account and access permissions |
| DNS provider | Authoritative DNS provider |
| Nameservers | Current nameserver list |
| DNSSEC | Zone signing and DS status at registrar |
| Renewal date | Renewal date and auto-renew status |
| Business purpose | Business purpose |
| Service owner | Service owner |
| Dependencies | Web, email, API, SSO, SaaS, cloud, partner |
| Exposure | Public, private, delegated, or unused |
| Data / identity impact | Related data, identities, or authentication flows |
| Retirement decision | Retain, transfer, redirect, or release |
| Evidence | Data source and inventory timestamp |

### 4.3. Discovering dependencies

Inspect the following sources:

- DNS A, AAAA, CNAME, MX, TXT, NS, SRV, CAA, and related records.
- Certificate inventories, certificate transparency, and TLS configurations.
- Web servers, reverse proxies, CDNs, WAFs, load balancers, and custom domains.
- OAuth/OIDC, SAML, SCIM, identity providers, and SaaS applications.
- Email gateways, mailboxes, aliases, SPF, DKIM, and DMARC.
- API gateways, webhooks, callbacks, CORS, and hostname allowlists.
- Mobile apps, desktop clients, packages, SDKs, and update configs.
- Documentation, help pages, campaign links, and QR codes.
- Contracts, partner integrations, DNS verifications, and support services.
- Cloud resources, storage, hosting, static sites, and certificate bindings.

Searching configs and logs must comply with access permissions and data protection policies. Do not collect or copy secrets just to prove a domain reference exists.

### 4.4. Domain dependency template

| Group | Verification questions | Owner to confirm |
|---|---|---|
| DNS | Which records are still needed, and which point to deleted resources? | DNS / Network |
| Web | Which hostnames still serve traffic, and which redirects must remain? | Application |
| Email | Which mailboxes, aliases, MX, and senders remain active? | Messaging / IT |
| Identity | Which redirect URIs, issuers, SAML, SCIM, or recovery flows remain in use? | IAM |
| Certificates | Which certificates bind to the domain and when can they be revoked? | PKI / Platform |
| Cloud / SaaS | Which custom domains or resource bindings remain? | Cloud / Service owner |
| Partner | Which partners must update endpoints or allowlists? | Integration owner |
| Legal / Brand | Are there domain retention, notification, or brand protection obligations? | Legal / Brand |

## 5. Prerequisites before approving retirement

### 5.1. Clear decision and owners

Before making changes, establish:

- Reason for retirement and domain scope.
- Approving authority.
- Business owner and technical owner.
- Service shutdown date and transition period.
- Decision to retain registration, transfer, or release the domain.
- Legal, contractual, brand, and data retention requirements.
- User and partner communication plan.

Do not arbitrarily retire a domain just because no traffic is seen over a short period. A domain may be used only for account recovery, periodic reporting, or infrequent workflows.

### 5.2. Checking usage levels

Combine:

- DNS query logs.
- Web, proxy, CDN, and WAF access logs.
- Email gateway and mail flows.
- API gateway, application tracing, and webhook logs.
- Identity provider sign-in and federation logs.
- Certificate issuance and renewal history.
- Tickets, deployment schedules, and owner confirmations.

Observe across a timeframe representative of the business cycle. A month-end report or quarterly job may not appear in a few days of data.

### 5.3. Assessing risk and impact

Determine the consequences if the domain stops resolving or is registered by someone else:

- Will users be locked out of services?
- Will recovery emails or notifications be lost?
- Will partners continue sending data to the old endpoint?
- Are any redirect URIs or trust relationships still active?
- Could domain takeover or misdirected email occur?
- Must data, audits, or evidence be retained?
- Within what timeframe and how can rollback be performed?

### 5.4. Replacement and communication plan

If the domain is replaced by a new domain:

- Define new hostnames for each service.
- Update documentation, applications, API clients, and integrations.
- Update DNS, certificates, and identity configurations.
- Notify users, partners, and vendors.
- Run both domains in parallel during transition when appropriate.
- Define the cutoff time for the old domain and handling of leftover requests.

Do not use wildcard redirects to forward all paths or query strings to the new domain without evaluating open redirects, token leakage, and URL compatibility.

## 6. Phased domain retirement process

### 6.1. Phase 1 — Open change and freeze scope

- Create a change record with exact domains, subdomains, and zones.
- Record owner, approver, purpose, and target date.
- Flag related assets in the inventory.
- Freeze creation of new integrations using the old domain.
- Identify parallel changes that could impact DNS or the registrar.
- Establish communication channels and stop criteria.

Scope must be explicit to avoid accidentally deleting domains shared across multiple applications or entities.

### 6.2. Phase 2 — Migrate services

- Deploy replacement hostnames or domains.
- Update application configs, APIs, clients, and documentation.
- Update OAuth/OIDC redirect URIs, SAML metadata, SCIM, and callbacks.
- Update email senders, MX, aliases, and recovery flows.
- Update custom domains in CDNs, cloud, and SaaS.
- Issue certificates for the new domain and verify TLS.
- Run end-to-end tests with representative user and partner groups.

During parallel operation, keep the old domain protected and monitored. Do not remove DNS or registrar controls before confirming dependencies have migrated.

### 6.3. Phase 3 — Observe and handle remaining traffic

Monitor requests and queries still arriving at the old domain:

- DNS queries by hostname and source.
- HTTP requests, status codes, paths, and user agents.
- Emails to old mailboxes or MX.
- API calls, webhooks, and callbacks.
- OAuth/SAML requests and sign-in failures.
- Certificate requests or TLS handshakes.
- Traffic from un-updated partners or applications.

Classify valid requests, bots, public scans, and unknown-source traffic. Contact owners before cutting flows that could impact business operations.

### 6.4. Phase 4 — Remove dependencies and DNS records

Once service migration is confirmed complete:

- Remove unneeded A/AAAA/CNAME records.
- Remove or update MX, SPF, DKIM, and DMARC per the email plan.
- Delete unused TXT verification records and validation tokens.
- Remove SRV, NS delegations, and records serving legacy services.
- Check CAA, DNSSEC, and DS records before modifying zones or nameservers.
- Remove custom domain bindings in CDNs, cloud, SaaS, and hosting.
- Remove hostnames from reverse proxies, WAFs, load balancers, and API gateways.
- Verify no CNAMEs still point to released resources.

DNS involves caching and TTLs. Record changes do not take effect simultaneously across all resolvers. Document TTLs, change timestamps, verification resolvers, and wait times before releasing target resources.

### 6.5. Phase 5 — Handle certificates and TLS

- List certificates containing the domain and related SANs.
- Determine whether certificates still serve other hostnames.
- Issue and test replacement certificates before shutting down old services.
- Revoke unneeded certificates per PKI policy.
- Remove certificate bindings from load balancers, CDNs, ingresses, and secret stores.
- Inspect CAA, ACME challenge records, and auto-renewal processes.
- Retain issuance, revocation, and termination date evidence.

Do not revoke a shared certificate if valid hostnames still depend on it. Multi-SAN certificates must be evaluated per name before revocation.

### 6.6. Phase 6 — Handle identity and email

For identity:

- Remove old redirect URIs, logout URIs, and trusted origins after confirming migration.
- Update issuers, entity IDs, ACS URLs, and SAML metadata where needed.
- Update SCIM endpoints, provisioning, and webhooks.
- Review email domain discovery, account recovery, and domain verification.
- Check cookie Domain attributes, CORS allowlists, and session scopes.
- Revoke unneeded legacy trusts or integrations.

For email:

- Migrate mailboxes, aliases, groups, and forwarding.
- Update sender domains and mail-sending services.
- Verify SPF, DKIM, and DMARC for the replacement domain.
- Switch account recovery and system notification addresses.
- Confirm no admin or recovery mailboxes still depend on the old domain.
- Maintain domain control throughout the transition period.

Never let the old domain lose control while password resets, email verifications, or account recovery flows still send to that domain.

### 6.7. Phase 7 — Decide to retain, transfer, or release

Three primary options:

| Option | When appropriate | Required controls |
|---|---|---|
| Retain | Domain has brand, security, legal value, or requires redirects | Renewal, MFA, registrar lock, minimal DNS, and owner |
| Transfer | Domain handed over to another organization or entity by agreement | Recipient verification, contract, authorization code, timing, and handover record |
| Release | Domain no longer needed and reuse risk is accepted | Risk approval, all dependencies handled, notifications, and evidence retained |

If retaining the domain, continue protecting the registrar account, DNS provider, contact email, and recovery methods. A domain without a website remains a valuable asset requiring management.

If releasing the domain, assess the risk of others using the domain for phishing, receiving email, or impersonating services. For high-value domains, the organization may need to retain registration or apply brand protection measures per authorized decision.

### 6.8. Phase 8 — Close change and retain evidence

Close the change only when:

- Owners confirm services have migrated or shut down.
- DNS, email, identity, certificate, cloud, and partner dependencies are handled.
- No known dangling DNS records remain.
- Retain/transfer/release decision is approved.
- Post-change tests pass criteria.
- Rollback window has ended or residual risk is accepted.
- Inventory, CMDB, documentation, and runbooks are updated.
- Evidence and approvers are recorded.

## 7. Key technical controls

### 7.1. DNS and DNSSEC

DNS is a critical enforcement point in domain retirement. Ensure you:

- Export the zone before making changes.
- Record TTLs and critical records.
- Verify authoritative nameservers and registrar delegations.
- Inspect DNSSEC signing and DS records.
- Never leave DS records at the registrar pointing to keys of a deleted or out-of-order modified zone.
- Verify CNAME, A, AAAA, and NS delegations no longer point to uncontrolled resources.
- Query multiple resolvers to verify post-change state.
- Monitor logs and queries to old hostnames.

Out-of-order DNSSEC changes can break domain resolution for validating resolvers. Follow the DNS provider's procedure and check DS/DNSKEY before removing or moving a zone.

### 7.2. Preventing dangling DNS and subdomain takeover

- Reconcile every CNAME against target resource state.
- Confirm target resources are removed or custom domain bindings deleted before releasing hostnames.
- Delete records pointing to IPs or endpoints no longer under organizational control.
- Review NS delegations and child zones.
- Do not leave wildcard records expanding hostname scope unnecessarily.
- Periodically scan for orphaned records and custom domain bindings.
- Maintain domain control while waiting for providers to confirm binding deletion.

Do not rely solely on a hostname returning an HTTP error or NXDOMAIN to conclude it is safe. Some services can be claimed only after the target resource is recreated. Verify ownership status on the provider side.

### 7.3. HTTP redirects and HSTS

If retaining the old domain for redirects:

- Redirect only defined hostnames and paths.
- Use HTTPS targets controlled by the organization.
- Avoid forwarding query strings containing tokens, reset codes, or personal data.
- Block open redirects and disallow user-supplied target URLs.
- Check canonical URLs, caches, CDNs, and redirect chains.
- Maintain valid TLS certificates throughout the redirect period.
- Account for HSTS preload and browser cache durations before stopping HTTPS.

Redirects are not a substitute for updating clients and documentation. If an old domain is kept solely for redirects, continue protecting its registrar and DNS like a production asset.

### 7.4. Cookies, CORS, and browser trust

- Review cookies with broad Domain attributes covering the old domain.
- Narrow cookie domains so sessions are not shared beyond necessary scope.
- Remove old origins from CORS allowlists once clients migrate.
- Inspect Content Security Policy, trusted origins, and postMessage targets.
- Update service workers, manifests, OAuth callbacks, and browser storage.
- Check that caches and old links do not retain sensitive data.

Leftover cookie or origin trust can amplify impact if the old domain is re-registered.

### 7.5. Registrar and control protection

If the domain is retained or transferred:

- Enable strong MFA on registrar accounts.
- Use an administrative email on an independent, protected domain.
- Enable registrar lock or transfer lock as appropriate.
- Restrict who can change nameservers, registrant, and transfers.
- Enable change and renewal notifications.
- Verify recovery contacts do not depend on the domain being retired.
- Use dual-person approval for critical changes where appropriate.
- Retain registration records and handover documentation.

Avoid using a mailbox on the retiring domain itself as the sole recovery channel for the registrar account.

## 8. Post-retirement testing and verification

### 8.1. Functional testing

- Access the new domain and verify TLS, redirects, content, and functionality.
- Test login, logout, recovery, and federation.
- Test APIs, webhooks, callbacks, and partner integrations.
- Test sending and receiving email during the transition period.
- Test mobile apps, desktop clients, and documentation.
- Check old links and responses against defined policy.
- Verify no data or tokens are forwarded unexpectedly.

### 8.2. DNS and resource testing

- Query all record types before and after changes.
- Confirm NS delegations and DNSSEC.
- Verify CNAME targets remain under organizational control.
- Verify target IPs still belong to managed assets.
- Confirm custom domain bindings are deleted in SaaS, CDNs, and cloud.
- Check no wildcards or legacy records unexpectedly expose hostnames.

### 8.3. Post-change monitoring

During post-deployment monitoring:

- Monitor DNS queries and requests to the old domain.
- Monitor login failures, email bounces, and API callbacks.
- Watch alerts from certificate transparency and certificate issuance.
- Track changes to registrar, nameservers, and DNS records.
- Search permitted logs or configs for old domain references.
- Monitor the new domain for errors or impersonation.
- Record remaining exceptions and next review dates.

### 8.4. Success criteria

A domain is marked retired only when criteria matching the decision are satisfied:

- No business services depend on the old domain, or remaining dependencies are approved.
- No known dangling records remain.
- No unhandled identity or email recovery flows remain.
- Certificates and bindings are handled per SAN scope.
- The domain is retained, transferred, or released per the recorded decision.
- Post-change testing and monitoring meet criteria.
- Inventory and documentation are updated.

## 9. Rollback and incident handling

### 9.1. Rollback conditions

Rollback must be prepared in advance if:

- Users cannot log in or recover accounts.
- Critical business emails or notifications are disrupted.
- APIs, webhooks, or partners cannot connect.
- Redirects are incorrect or cause loops.
- DNSSEC or DNS delegation breaks domain resolution.
- The new service is unready or certificates are invalid.
- Undiscovered critical dependencies emerge.

### 9.2. Rollback principles

- Restore only saved records and configs; do not create broad wildcards.
- Preserve registrar control and domain registration throughout the rollback window.
- Restore certificate bindings and endpoints per tested plan.
- Verify DNS propagation, TLS, identity, and email after rollback.
- Notify affected owners and users.
- Record cause, timestamp, and decision.
- Never release the domain or target resources while rollback might still be needed.

DNS rollback is not always instantaneous because resolvers may cache old records. Plans must account for TTL and propagation time.

### 9.3. If takeover or dangling resources are discovered

If a hostname may be claimable or claimed by another party:

1. Do not attempt to register or create the target resource outside the incident response process.
2. Identify the related DNS record, provider, and resource.
3. Preserve DNS responses, timestamps, certificates, and logs.
4. Block or remove the dangerous record per approval.
5. Contact the provider to verify ownership and address the resource.
6. Inspect served content and potentially exposed data.
7. Assess related cookies, tokens, OAuth callbacks, emails, and trust relationships.
8. Escalate to incident response if phishing, credential theft, or data access is indicated.
9. Update inventory, playbooks, and preventive controls.

## 10. Practical example: retiring an old domain after rebranding

An organization migrates services from an old domain to a new domain. The main website has moved, yet the old domain is still used by support email, a CNAME to a SaaS platform, OAuth redirect URIs, and a CDN certificate.

If the organization merely deletes DNS and lets the domain expire, the following could happen:

- The old CNAME becomes dangling and gets hijacked.
- Emails sent to the old support domain are received by someone else after re-registration.
- Applications still redirect users to the old OAuth callback.
- Users visiting old bookmarks see third-party controlled content.

Action plan:

1. Open a change record specifying the old domain, subdomains, owner, and retirement date.
2. Inventory DNS, mail flows, identity provider, CDN, SaaS, certificates, and partners.
3. Migrate support and recovery mailboxes to the new domain.
4. Update OAuth redirect URIs and test login/logout.
5. Deploy scoped HTTPS redirects for the old website during the transition period.
6. Verify and delete custom domain bindings at the SaaS before removing the CNAME.
7. Remove unneeded certificate bindings while keeping shared certificates for active hostnames.
8. Monitor requests, emails, and callbacks still reaching the old domain.
9. Retain old domain registration for brand protection, enable registrar lock, and keep minimal DNS.
10. Close the change after owner confirmation, passing tests, and stored evidence.

The expected outcome is that the new service operates properly, old dependencies are resolved, and the old domain is not abandoned to become an attack path.

## 11. Change records and evidence

### 11.1. Change record contents

A change record should include:

- Change ID, rationale, and domain scope.
- List of domains, subdomains, and DNS zones.
- Business owner, technical owner, and approver.
- Dependency inventory and confirmation sources.
- Decision to retain, transfer, redirect, or release.
- Migration and communication plan.
- Sequence of DNS, certificate, email, identity, and cloud changes.
- Execution timing, rollback window, and stop criteria.
- Testing and monitoring results.
- Remaining exceptions, risk acceptor, and review date.

### 11.2. Sample retirement record

~~~yaml
domain_retirement:
  change_id: CHG-2026-009
  domain: example.org
  scope:
    subdomains:
      - www.example.org
      - support.example.org
      - auth.example.org
    dns_zone: example.org
  ownership:
    business_owner: web-platform
    technical_owner: dns-operations
    approver: security-change-board
  decision:
    disposition: retain
    reason: brand-protection
    review_date: 2027-11-28
  dependencies:
    web: migrated
    email: migrated
    identity: verified
    certificates: reviewed
    cloud_bindings: removed
    partner_callbacks: confirmed
  validation:
    dangling_dns: none_known
    rollback_test: passed
    post_change_monitoring: active
  status: pending_final_approval
~~~

This is an illustrative schema example. Values, fields, and statuses must be tailored to the organization's change management process. Never place login credentials, authorization codes, or private keys in change records.

### 11.3. Evidence to retain

- Pre- and post-change DNS zone exports.
- Registrar and nameserver state.
- Dependency list and owner confirmations.
- Certificate inventory and revocation status.
- Web, email, identity, and API test results.
- Post-change monitoring logs.
- Transfer record or retain/release decision.
- Approvals, rollback plan, and exceptions.
- Updated inventory and documentation.

## 12. Domain retirement checklist

- [ ] Domain, subdomains, zone, and registrar owner are identified.
- [ ] Change record, approver, business owner, and technical owner exist.
- [ ] Usage has been checked via DNS, web, email, identity, and API logs.
- [ ] Cloud, SaaS, CDN, certificate, and partner dependencies are inventoried.
- [ ] Replacement domain or retain/transfer/release decision is defined.
- [ ] Users, partners, and vendors are notified where needed.
- [ ] Email, mailboxes, aliases, and recovery flows are handled.
- [ ] OAuth, OIDC, SAML, SCIM, callbacks, and trusted origins are updated.
- [ ] CNAME, A/AAAA, NS delegations, and records pointing to released resources are reviewed.
- [ ] DNSSEC and DS records are changed in the proper order.
- [ ] Certificates and bindings are handled per SAN scope.
- [ ] Redirects, HSTS, cookies, and CORS are evaluated.
- [ ] Registrar account has MFA, lock, and an independent recovery contact.
- [ ] Retain, transfer, or release decision is approved.
- [ ] Post-change tests and rollback pass criteria.
- [ ] No known dangling DNS remains.
- [ ] Inventory, documentation, evidence, and review schedule are updated.
- [ ] Post-retirement monitoring has a clear owner and duration.

## 13. Self-check exercises

**Exercise 1 — CNAME to a retired SaaS**

A subdomain has a CNAME pointing to a SaaS service the organization deleted. Determine the handling sequence to prevent subdomain takeover.

**Hint:** verify hostname and resource owner, check custom domain status at the provider, remove the binding or resource per process, then delete the CNAME and verify from multiple resolvers. Never leave records pointing to resources that others can recreate.

**Exercise 2 — Old domain still used for account recovery**

The website migrated domains, yet account recovery emails still send to the old domain. List the steps required before releasing the domain.

**Hint:** migrate mailboxes and recovery addresses, verify users, update the identity provider and mail-sending services, monitor bounces, test the recovery workflow, and only then evaluate releasing the domain.

**Exercise 3 — Deciding retain vs. release**

A campaign domain is no longer active yet still has many public links and appears in old documentation. Build criteria for deciding to retain, redirect, transfer, or release.

**Hint:** evaluate brand, phishing, remaining traffic, email, certificates, legal retention, maintenance cost, re-registration risk, and safe redirect feasibility. Record owner, approver, and review date.

## 14. Conclusion

Retiring a domain is the controlled termination of an Internet identifier—not simply deleting DNS or letting a domain expire. Organizations must inventory the domain and all dependencies, migrate services, handle email and identity, remove dangling DNS, manage certificates, protect the registrar, and make explicit retain, transfer, or release decisions. Testing, rollback, post-change monitoring, and complete evidence prevent business disruption, domain takeover, and lingering attack paths.
