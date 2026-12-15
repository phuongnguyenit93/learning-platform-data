# Virtual host review: reviewing virtual server configurations

## Lesson objectives

After completing this lesson, learners can:

- Explain how virtual hosts map domain names and network ports to underlying websites or services.
- Build a virtual host inventory from DNS, TLS certificates, reverse proxies, web servers, load balancers, and container platforms.
- Test how systems handle `Host`, SNI, default domain names, aliases, wildcards, and unmatched requests.
- Detect stale configurations, ownerless hosts, unintentionally exposed backends, and tenant isolation errors.
- Record evidence, prioritize risks, remediate, and re-verify within authorized scope.

## 1. Virtual hosts and their role in the attack surface

A virtual host is a configuration that allows a single server or IP address to serve multiple websites or services based on hostnames, ports, or TLS information. For example, `portal.example.test` and `api.example.test` can both point to one IP address yet route to two different backends.

Virtual hosts are commonly configured at:

- Web servers such as Nginx or Apache HTTP Server.
- Reverse proxies, API gateways, ingress controllers, or service mesh gateways.
- Cloud load balancers or network appliances.
- Hosting platforms, container platforms, or managed web services.

Virtual hosts form part of the attack surface because misconfigurations can expose testing websites, administrative pages, default content, internal backends, or applications belonging to other tenants. A legacy domain with lingering DNS records may still lead to an unmanaged service; an overly broad wildcard may route unexpected hostnames into the same application; an overly permissive default virtual host may serve content for any unrecognized Host.

Reviewing virtual hosts answers four questions: which hostnames the system serves; where each hostname routes; how each host is protected with authentication and TLS; and how the system responds to invalid or unmanaged hostnames.

## 2. Distinguishing DNS, Host header, and SNI

These three concepts are related but handle different steps:

| Component | Role | Review questions |
|---|---|---|
| DNS | Resolves a hostname to an IP address or alias | Which address does the hostname point to? Is the record still needed and owned? |
| HTTP `Host` | Tells the HTTP server which hostname the client is requesting | Which hostname is selected to route the request? Are invalid Hosts rejected? |
| TLS SNI | Tells the TLS server which hostname the client wants to connect to during the TLS handshake | Which certificate is presented? Are mismatched SNIs handled safely? |

With HTTPS, the client typically sends SNI during the TLS handshake before sending the HTTP request containing `Host`. A reverse proxy may use both values to choose the certificate and backend. If the two values disagree, the outcome depends on each layer's configuration. This must be tested because checking DNS alone or merely opening the page in a browser does not reveal full routing behavior.

For example, DNS for `portal.example.test` points to a load balancer. The load balancer selects a certificate based on SNI, then forwards the request to a reverse proxy. The reverse proxy reads HTTP `Host` to choose the virtual host and backend. The application itself may also use the hostname to generate absolute links in emails or redirects. A flaw at any layer can create an unintended access path.

## 3. Common risks

| Risk | Scenario | Potential impact |
|---|---|---|
| Default vhost exposing content | Unknown Hosts receive a default page, file directory, or internal app | Information disclosure, exposed admin interface, or leaked unadvertised services |
| Stale virtual host | Hostname remains active after the application or project is retired | Access to outdated resources, weak configs, or ownerless backends |
| Dangling DNS/CNAME | DNS points to a deleted external service or deprovisioned cloud resource | Risk of hostname takeover if the provider allows re-registering that resource |
| Overly broad wildcard | Arbitrary hostnames are all routed to one application | Crossed tenant boundaries, misidentified hosts, or unintended access paths |
| Uncontrolled aliases | `ServerAlias`, secondary hostnames, or extra routes lack inventory | Missed test hosts, legacy hosts, or administrative hosts |
| Host and SNI mismatch | Certificate is selected by one name while the app routes by another | Misrouting, tenant isolation flaws, or inconsistent authentication behavior |
| Trusting the Host header | Application uses client-supplied Host to build URLs, redirects, or password reset links | Host header injection, malicious links, or cache poisoning in suitable configs |
| Direct backend access | Backend IP/port remains publicly open, bypassing the reverse proxy | Bypassing TLS, WAF, authentication, or proxy access restrictions |
| Inconsistent TLS config | Host lacks a matching certificate, uses a default cert, or enables weak protocols | Certificate warnings, reduced transport protection, or hostname leakage via cert metadata |
| Exposed test resources | Dev, staging, preview, or debug pages mapped to reachable hosts | Exposure of test data, configs, internal endpoints, or unfinished features |

Not every secondary hostname is a flaw. Risk depends on owner, purpose, data, access permissions, backend, and lifespan. Review results must distinguish approved hosts from unidentified or unneeded ones.

## 4. Scope and data sources to reconcile

Before testing, confirm the scope of domains, IPs, environments, cloud accounts, and systems authorized for review. Clarify whether internal hostnames, staging, preview, wildcards, IPv6, and ports other than 80/443 are included. Only run queries or active tests on assets within authorized scope.

No single inventory source is always complete. Cross-reference multiple sources:

1. **DNS:** zone files, A/AAAA/CNAME/ALIAS records, wildcards, TTLs, and change history.
2. **TLS certificates:** issued certificate lists, SANs, hostnames, expiration dates, issuers, and deployment locations.
3. **Web servers and reverse proxies:** `server_name`, `ServerName`, `ServerAlias`, listeners, default servers, routes, and upstreams.
4. **Load balancers/API gateways:** listeners, host/path rules, certificate mappings, backend pools, and health checks.
5. **Containers/Kubernetes:** Ingress, Gateway API, Services, ingress classes, annotations, and owning namespaces.
6. **Cloud and hosting:** public resources, custom domains, managed endpoints, CDNs, object storage websites, and resource statuses.
7. **CMDB and operations teams:** owners, business purposes, data classifications, environments, and planned retirement dates.
8. **Access logs:** hostnames actually receiving requests, status codes, traffic sources, and handling backends.

A certificate containing a hostname in its SAN does not prove the hostname is active; a DNS record likewise does not prove the backend is still managed. The inventory must record the source, collection timestamp, and confidence level of each finding.

## 5. Virtual host review workflow

### Step 1 — Confirm scope and ownership

Specify root domains, hostnames, IP ranges, environments, ports, platforms, and approvers. Confirm testing limits, execution windows, allowed source networks, and incident reporting procedures if sensitive data is discovered. Do not automatically expand to third-party domains merely because they appear in certificates or reference records.

### Step 2 — Build a hostname inventory

Collect hostnames from DNS, certificates, server/proxy configurations, load balancers, Ingress, and CMDB. Normalize domain names (lowercase, trailing dot if applicable, wildcards, and aliases), deduplicating records while preserving provenance. For each hostname, record at minimum:

- Full hostname and related aliases/wildcards.
- DNS records, IPv4/IPv6 addresses, CNAME targets, and TTLs.
- Ports, protocols, TLS certificates, and certificate expiration.
- Virtual host or routing rule, backend/upstream, and environment.
- Technical owner, business owner, purpose, and data classification.
- Status: active, testing, slated for retirement, retired, or undetermined.

Compare sources to find hostnames appearing in only one source—for example, having DNS without an owner, a certificate without an active config, or a vhost without published DNS records. These discrepancies are investigation leads, not yet conclusions of defects.

### Step 3 — Verify DNS resolution and targets

Verify hostnames point to expected addresses and inspect A, AAAA, and CNAME records when in scope. For CNAMEs pointing to external providers, confirm the target resource still exists and belongs to a managed account. Check whether wildcards are necessary and whether they cover unintended names.

Example DNS queries for an approved hostname:

```bash
dig +short portal.example.test A
dig +short portal.example.test AAAA
dig +short portal.example.test CNAME
```

If a CNAME points to a deleted resource, do not register or claim that resource yourself as a test. Document the record, provider, and resource state, and hand off to the DNS/cloud owner per process. Remove or update the record after verifying dependencies and business impact.

### Step 4 — Test responses by Host and SNI

Perform checks at a depth appropriate to scope. For each hostname, confirm the certificate, status code, redirects, response headers, page content, and expected backend. Test whether nonexistent hostnames are rejected or return a safe page rather than being routed to another website.

Example connecting to an approved IP while keeping a valid hostname:

```bash
curl --resolve portal.example.test:443:192.0.2.10 -i https://portal.example.test/
```

Example keeping SNI as `portal.example.test` while sending a different HTTP Host to observe routing rules:

```bash
curl --resolve portal.example.test:443:192.0.2.10 -H "Host: unknown.example.test" -i https://portal.example.test/
```

The address `192.0.2.10` belongs to the documentation range; replace with an approved test IP. Use the second command only in controlled testing. Interpret results alongside proxy logs and configurations, as CDNs or gateways may alter Host before forwarding.

You can inspect the certificate presented for a specific SNI using:

```bash
openssl s_client -connect 192.0.2.10:443 -servername portal.example.test -brief
```

Do not disable certificate verification to turn a failed connection into a pass. If testing SNI/Host mismatch cases is required, record exact values for each field and verify via logs at the TLS, proxy, and application layers.

### Step 5 — Review server and proxy configuration

Check the following items:

- Each hostname has an explicit `server_name`, `ServerName`, or host rule; aliases include only approved names.
- The default virtual host has safe rejection behavior, avoiding exposing default pages, directories, or internal apps.
- Wildcards are scoped to necessity; arbitrary hostnames are not routed to sensitive tenants or backends.
- HTTP redirects to HTTPS per policy; certificates and TLS settings match each hostname.
- Backends accept traffic only from trusted proxies/gateways if required by design; admin and internal ports are not publicly exposed.
- Forwarding headers such as `X-Forwarded-Host`, `X-Forwarded-Proto`, and `Forwarded` are trusted only when originating from authenticated proxies.
- Applications validate Host against an allowlist and use configured public origins when generating sensitive URLs.
- Routes to admin, debug, health, metrics, and internal endpoints have appropriate authentication or network restrictions.
- Directory listings, verbose error pages, server status pages, or unnecessary informational banners are disabled.
- Configurations do not still reference expired hostnames, upstreams, certificates, or secrets.

For Nginx, you can inspect the effective server blocks and listeners via the active configuration. `nginx -T` dumps the entire configuration, so run it only with appropriate privileges and store/display output in a controlled location; redact secrets before sharing.

```bash
nginx -T
```

For Apache HTTP Server, `apachectl -S` displays how virtual hosts map by address and port:

```bash
apachectl -S
```

Example Nginx configuration illustrating a default vhost rejecting unrecognized hostnames:

```nginx
server {
    listen 80 default_server;
    server_name _;
    return 444;
}

server {
    listen 443 ssl default_server;
    server_name _;
    ssl_certificate     /etc/nginx/tls/default.crt;
    ssl_certificate_key /etc/nginx/tls/default.key;
    return 444;
}

server {
    listen 443 ssl;
    server_name portal.example.test;
    # Approved TLS configuration and proxy to backend
}
```

`444` is an Nginx-specific response code that closes the connection. Organizations may choose another response suited to their architecture, provided invalid hostnames are not served sensitive content. The default TLS vhost still requires a certificate aligned with deployment policy.

For Apache, identify the default virtual host for each address/port pair; declaration order can affect which host is selected when no name matches. An illustrative default vhost can deny access:

```apache
<VirtualHost *:443>
    ServerName default.invalid
    SSLEngine on
    SSLCertificateFile /etc/ssl/certs/default.crt
    SSLCertificateKeyFile /etc/ssl/private/default.key
    <Location "/">
        Require all denied
    </Location>
</VirtualHost>
```

This is a structural example that must be adapted to the Apache version, certificate management approach, and existing configuration. Do not copy directly to production without review and testing.

### Step 6 — Check application and tenant boundaries

If multiple hostnames serve one application, verify each host maps to the correct tenant, data, and permissions. Test with authorized test accounts to ensure altering Host does not expose another tenant's data. Check flows that construct absolute URLs, redirects, verification emails, password reset links, and caches.

Applications should not take arbitrary hostnames from requests to generate security-sensitive links. Use configured public hostnames per environment; if fronted by a proxy, accept forwarded headers only from trusted proxies. Caches must include host/tenant in cache keys when content depends on the hostname.

### Step 7 — Evaluate legacy hosts and ownerless resources

Cross-check DNS modification dates, certificate expiration dates, access logs, backend states, and owner info. For hostnames with no traffic, still check dependencies on scheduled jobs, webhooks, partners, or legacy clients before removal. For deleted cloud resources, follow provider procedures to prevent dangling DNS.

Assign each host a status and action: keep, restrict access, redirect, remove config, delete DNS, or investigate further. Any removal operation requires owner confirmation and a rollback plan.

### Step 8 — Remediate and re-verify

Prioritize by exposure level, data sensitivity, public reachability, and evidence certainty. Remediation may include removing unneeded hosts, narrowing aliases, fixing DNS, closing public backends, setting safe default vhosts, fixing TLS rules, restricting admin routes, or fixing how applications trust Host.

After changes, repeat the exact checks that uncovered the issue: valid hostnames must reach the right backend; unknown hostnames must be rejected; certificates match SNI; unauthorized Hosts cannot access other tenants or content; backends cannot be accessed bypassing the proxy. Check logs and monitoring post-deployment to confirm no side effects.

## 6. Example scenario

An organization has `portal.example.test` and `admin.example.test` both pointing to one load balancer. `portal` is exposed to customers; `admin` is restricted to employees over VPN. During a review, the team discovers `old-admin.example.test` in an older certificate and still present as an alias in the reverse proxy configuration. The old host routes to the same administrative backend, yet the network restriction rule applies only to `admin.example.test`.

The team verifies the finding in these steps:

1. Cross-check DNS, certificates, proxy config, and CMDB; confirm `old-admin` no longer has a business owner.
2. Inspect logs for recent requests to determine whether clients or internal integrations use the old host.
3. Inspect access rules per hostname; confirm the legacy alias bypasses the VPN restriction.
4. Notify the application owner and plan alias removal and DNS update after checking dependencies.
5. Deploy changes, re-verify the legacy host is rejected, the valid admin host still requires VPN, and the public portal still operates.
6. Update inventory, certificates, and host retirement procedures so legacy aliases are not left behind.

This finding is a hostname-based policy separation flaw. Deleting DNS alone would be insufficient if the alias remained in the proxy or backend; the entire routing chain must be reviewed.

## 7. Documenting results and prioritizing risk

| Priority | Example | Handling direction |
|---|---|---|
| Critical | Public host can access sensitive admin/backend or other tenant data | Restrict access immediately, coordinate with owner, preserve logs, and assess potential data exposure |
| High | Default vhost or legacy hostname exposes internal app; backend bypasses protective proxy | Block access path, fix routes/firewalls, and re-verify from relevant network vantage points |
| Medium | Ownerless DNS/CNAME, uninventoried alias, or mismatched certificate | Verify dependencies, assign owner, and remove/fix per controlled plan |
| Low | Metadata or banner discloses non-sensitive info without creating extra access paths | Place in hardening backlog and track remediation SLA |

Each finding should include hostname, address/port, evidence source, timestamp, sanitized sample requests, relevant configurations, impact, confidence level, owner, recommendations, and retest results. Do not include cookies, tokens, personal data, or secret content in reports.

## 8. Controls to maintain security

- Maintain a hostname inventory with owners and last review dates.
- Synchronize DNS, certificate, load balancer, reverse proxy, and Ingress changes with change management.
- Configure a safe-deny default vhost on every listener; do not rely on vendor default content.
- Restrict wildcards and aliases; require approval for new hostnames and expiration dates for preview/staging.
- Periodically check for dangling DNS, CNAMEs pointing to deleted resources, and ownerless hostnames.
- Automatically reconcile DNS, certificates, proxy configs, and CMDB; alert when new hosts appear or disappear from managed sources.
- Trust Host/forwarded headers only from authenticated proxies; use a hostname allowlist in applications.
- Restrict direct backend access; force traffic through designed protective layers.
- Re-review virtual hosts after domain changes, cloud migrations, load balancer replacements, tenant splits, or service retirements.

## 9. Review checklist

- [ ] Scope of domains, IPs, ports, environments, and testing authorization is confirmed.
- [ ] Hostname inventory is reconciled across DNS, certificates, proxies, load balancers, Ingress, and CMDB.
- [ ] Each hostname has an owner, purpose, backend, and lifecycle status.
- [ ] A, AAAA, CNAME, wildcards, and target resources are verified.
- [ ] Default vhost rejects invalid hostnames and exposes no content.
- [ ] Host and SNI are tested separately; certificates match expected hostnames.
- [ ] Aliases, wildcards, and routes do not create unintended access paths.
- [ ] Backends, administrative ports, debug, and metrics are appropriately restricted.
- [ ] Applications trust Host/forwarded headers only from valid sources.
- [ ] Tenant flows, redirects, sensitive URLs, and caches are checked.
- [ ] Legacy hosts/dangling DNS have assigned remediation owners and safe removal plans.
- [ ] Findings are remediated, retested, and reflected in the inventory.

## 10. Mistakes to avoid

**Checking only DNS.** DNS does not fully reveal virtual hosts, aliases, default servers, or backends. Cross-check proxy configurations and HTTP/TLS responses.

**Only opening the main hostname in a browser.** This misses secondary hosts, wildcards, unknown hostnames, and Host/SNI mismatch scenarios. Test each route type within authorized scope.

**Assuming a zero-traffic hostname can be deleted immediately.** It may be used by webhooks, scheduled jobs, or partner integrations. Verify dependencies and owners before removal.

**Deleting only the DNS record.** Aliases or routes may remain in load balancers, proxies, and backends; target resources may also not yet be safely released. Review the entire routing chain.

**Trusting every Host header or forwarded header.** Clients can control Host; forwarded headers are trustworthy only when written by an authenticated proxy and client-supplied headers are properly handled.

**Using a default vhost to serve all requests.** This can leak content or route requests to the wrong application. Default vhosts need explicit rejection behavior.

## 11. Self-check

1. At which step of the connection process do DNS, HTTP Host, and TLS SNI differ?
2. Why does a virtual host inventory need to combine DNS, certificates, proxy configurations, and CMDB?
3. How should a hostname with no remaining traffic that still points to a deleted cloud resource be handled?
4. How do you verify the Host header cannot route requests into unintended backends or tenants?
5. Which checks must be repeated after fixing a default vhost or removing a legacy alias?

## Conclusion

Virtual hosts determine which hostnames are served, which certificates are presented, and which backends receive requests. Effective review requires reconciling DNS, TLS, and routing inventories; testing Host, SNI, default vhosts, aliases, wildcards, backends, and tenant boundaries; and remediating and retesting all related access paths. Maintaining ownership for every hostname helps reduce legacy services, unintended routes, and gaps in attack surface management.
