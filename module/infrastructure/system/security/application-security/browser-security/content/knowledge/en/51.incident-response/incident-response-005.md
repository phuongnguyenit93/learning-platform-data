# DNS hijacking: detection, response, and recovery

## Learning objectives

After this lesson, learners will be able to:

1. Distinguish between DNS hijacking, DNS cache poisoning, resolver compromise, and registrar/domain takeover.
2. Explain how DNS changes can redirect users to unauthorized infrastructure.
3. Assess the impact on HTTPS, TLS certificates, HSTS, cookies, origins, and browser storage.
4. Recognize anomalous DNS indicators from browsers, endpoints, recursive resolvers, and authoritative DNS.
5. Collect DNS, TLS, HTTP, and browser evidence without losing investigative data.
6. Scope incidents by domain, record, resolver, network, device, and time window.
7. Coordinate containment with registrars, DNS providers, ISPs/resolvers, and operations teams.
8. Restore delegation, DNSSEC, certificates, sessions, and client data in a safe sequence.
9. Distinguish the roles and limitations of DNSSEC, DoH/DoT, TLS, HSTS, and Certificate Transparency.
10. Build runbooks, incident closure criteria, and DNS hijacking drills.

> **Context:** The Browser Security module analyzes security boundaries between the browser, origin, cookies, and web applications to understand Same-Origin Policy, CORS, and isolation mechanisms; while practicing defenses against XSS, CSRF, and clickjacking using CSP, Trusted Types, and security headers. DNS hijacking can cause users to connect to unexpected servers. When this happens, it is necessary to evaluate the entire name resolution chain, TLS validation, web content executed by the browser, and credentials/sessions that may be affected.

## 1. What is DNS hijacking?

DNS (Domain Name System) maps domain names such as app.example.test to IP addresses and other record types. Browsers typically rely on resolvers to find addresses before establishing server connections.

DNS hijacking is the act of altering or manipulating DNS resolution results or domain routing configurations so that users are directed to infrastructure not intended by the domain owner. Depending on the compromised point, an incident may affect only a single network, a resolver, a device, or all users of the domain.

Example of a normal flow:

    User opens https://app.example.test
              |
              v
       Browser / OS resolver
              |
              v
       Recursive DNS resolver
              |
              v
       Authoritative DNS
              |
              v
       Legitimate service IP
              |
              v
       TLS handshake and certificate verification
              |
              v
       Application HTTP response

If a DNS step is altered, the browser may receive a different IP address. However, resolving to a different IP does not automatically mean the attacker has bypassed TLS. Browsers still verify certificates against the hostname, unless a valid certificate was misissued, the trust store was tampered with, or the user bypassed warnings.

### DNS hijacking vs. DNS outage

A DNS outage prevents the domain from resolving or causes access failures. DNS hijacking may still return answers normally while pointing to the wrong address. As a result, users may see an active website instead of an obvious error.

### DNS hijacking vs. HTTP redirect

An HTTP redirect happens after the browser has already connected to a server and received a redirect response. DNS hijacking changes where the browser connects prior to the HTTP request. Investigation must determine whether redirection occurred at DNS, TLS, HTTP, or JavaScript.

## 2. Common forms of DNS hijacking

| Form | Compromised point | Typical scope |
| --- | --- | --- |
| Registrar/domain account takeover | Domain registration account or delegation controls | Can affect the entire domain |
| Authoritative DNS compromise | Authoritative DNS account or system | Records managed within the zone |
| DNS provider/API key compromise | DNS provider control plane or credentials | One or more zones |
| Recursive resolver compromise | Resolver used by clients | Users of that resolver or network |
| DNS cache poisoning | Resolver cache injected with false records | Clients using the poisoned cache |
| Router/DHCP DNS manipulation | DNS configuration on router or DHCP | Devices within the affected network |
| Endpoint malware/hosts file change | Local resolver or hosts file | A single device or endpoint group |
| Rogue Wi-Fi/captive network | DNS assigned on an untrusted network | Devices connected to that network |
| DNS-related BGP/route hijack | Routing paths toward resolvers/authoritative servers | A network region or provider |

BGP route hijacking is not a DNS record modification in the narrow sense. However, it can divert traffic destined for resolvers or authoritative servers along unintended routes, so it is often investigated as a routing incident impacting DNS.

### Registrar takeover

An attacker takes over the registrar account or domain support channel and alters nameservers, glue records, contacts, or domain lock settings. If delegation is changed, the new authoritative DNS can control every record in the zone.

### Authoritative DNS compromise

An attacker takes over the DNS provider account or zone administration privileges and modifies A, AAAA, CNAME, MX, TXT, CAA, or other records. The domain retains its old nameservers, yet returned data is altered.

### Recursive resolver compromise

Resolvers receive queries from clients and respond from cache or query authoritative servers. If a resolver is misconfigured, compromised, or cache-poisoned, a subset of users may receive wrong answers even while the authoritative zone remains accurate.

### Local network or endpoint manipulation

Routers have DNS altered, DHCP hands out malicious resolvers, VPNs push unexpected DNS settings, or malware edits the hosts file. The incident may appear on only one device or network while other users access the site normally.

## 3. Why DNS hijacking matters to browser security

Browsers use the hostname to determine the origin and validate TLS. DNS influences the connection IP address, but does not directly change origin rules.

### Origin remains based on URL

An origin is defined by scheme, host, and port. For example:

    https://app.example.test:443

If app.example.test resolves to a different IP while the URL retains the same hostname, the document's origin remains the origin above. If the rogue server holds a valid certificate for that hostname, content from that server can execute within the real origin and receive corresponding browser access privileges.

If the certificate is invalid, standard browsers display a TLS error and block access. Never instruct users to click past certificate warnings to proceed.

### DNS does not automatically issue certificates

Changing A/AAAA/CNAME records does not automatically produce a valid certificate. An attacker needs a certificate trusted by the browser for that hostname, or must compromise the endpoint trust store, exploit faulty verification logic, or rely on users bypassing warnings.

Some certificate issuance workflows use DNS challenges. If an attacker controls authoritative DNS, they may be able to prove domain control in certain ACME/CA flows. Therefore, inspecting Certificate Transparency and certificate issuance history is part of incident response.

### Cookies and sessions

Cookies are scoped by hostname/domain, path, the Secure attribute, and other cookie rules—not directly bound to the IP returned by DNS.

If a browser connects to another server yet validates TLS for the real hostname, requests can carry cookies matching that hostname. A rogue server can receive browser-sent credentials if TLS and routing have been overcome.

If the TLS handshake fails, the browser should not send HTTP requests or cookies over an unauthenticated connection. Users must never bypass certificate warnings.

### HttpOnly does not protect against a rogue server with valid TLS

HttpOnly stops page JavaScript from reading cookies via document.cookie. It does not prevent the browser from automatically sending cookies in HTTP requests to a valid hostname. If an attacker controls the destination server and completes valid TLS for that hostname, HttpOnly does not prevent the server from receiving cookies in requests.

### Web Storage and IndexedDB

localStorage, sessionStorage, and IndexedDB are tied to the origin/storage key, not the IP address. DNS hijacking alone does not allow a server on another origin to read storage.

However, if an attacker serves content under the real hostname with valid TLS, malicious scripts can run within that origin and access Web Storage/IndexedDB under browser rules. That is why DNS, TLS, and served content must all be evaluated.

### Service Workers and caches

Service Workers are registered by origin and scope. If an origin served malicious content with valid TLS, investigate whether scripts were distributed, service workers updated, and caches affected.

Do not assume flushing DNS clears HTTP caches, Cache Storage, or service workers. These are independent layers requiring separate checks.

## 4. Incident detection indicators

No single indicator suffices to prove DNS hijacking. Multiple sources must be correlated.

### User/browser indicators

- Some users see unexpected certificate warnings.
- Login pages display altered content or branding.
- Browsers redirect to unexpected hostnames/IPs.
- DNS resolution is slow, fails, or returns inconsistent results.
- Only users on a specific network/VPN/ISP are affected.
- Unexpected re-login or MFA prompts appear.
- Pages load scripts, iframes, or resources from unfamiliar domains.
- Behavior differs between browsers using Secure DNS and OS resolvers.

### DNS telemetry indicators

- A/AAAA/CNAME changed outside a change window.
- Nameservers or DS records modified.
- Unusual TTL changes.
- DNSSEC validation transitions from secure to bogus/indeterminate.
- Resolvers return differing answers across regions.
- Domain queries yield unexpected NXDOMAIN or SERVFAIL spikes.
- DNS queries diverted to unapproved resolvers.
- Unplanned changes to MX/TXT/CAA records.

### TLS/certificate indicators

- Unexpected changes to certificate subject/SAN, issuer, or fingerprint.
- New certificates appearing in Certificate Transparency logs.
- Certificates issued for the hostname by an unusual CA.
- Certificate validity windows misaligned with releases.
- TLS handshake failures on certain networks.
- HSTS or application certificate pinning policy errors.

Do not rely solely on issuer or fingerprint. Legitimate CDNs, load balancers, and certificate rotations also change certificates. Cross-reference with change records, CAs, CT logs, and infrastructure.

### Application indicators

- Login success drops or session resets spike.
- Increased API/CORS errors from requests hitting different endpoints.
- Sudden spike in Content-Security-Policy violations.
- Script or iframe sources absent from inventory.
- Increased redirects, form submissions, or requests to unfamiliar hosts.
- Users report seeing another session's data or content.

## 5. Differentiating incidents by layer

One of the most critical steps is pinpointing where the result was altered.

| Layer | Investigation question | Tools/sources |
| --- | --- | --- |
| URL/application | Did the app issue a redirect? | Browser address bar, Network panel |
| Browser cache/service worker | Is stale content or an old worker interfering? | DevTools Application panel |
| Endpoint hosts file | Was the hostname overridden locally? | Endpoint forensics, OS config |
| Local router/DHCP/VPN | Which resolver was assigned? | Network config, DHCP/VPN logs |
| Recursive resolver | Do resolvers return the same answer? | dig/nslookup, resolver logs |
| Authoritative DNS | Are zone data and delegation accurate? | DNS provider audit, authoritative queries |
| Registrar/registry | Were nameservers/DS/glue records altered? | Registrar audit, registry/WHOIS/RDAP |
| Routing | Is routing toward resolvers/authoritative servers anomalous? | Network telemetry, ISP/NOC |
| TLS/PKI | Is the certificate valid for the hostname? | Browser security panel, openssl, CT |

### HTTP redirects are not DNS hijacking

In the Network panel, if a 301/302/307/308 response from a legitimate server redirects to another domain, that is an HTTP-layer redirect. Inspect the Location header, application logic, and server logs.

If the browser connects to the wrong IP from the start while the URL stays unchanged, inspect DNS/resolvers/hosts/network.

### Browser cache is not DNS cache

DNS caches hold name resolution results for a duration. HTTP caches hold resource responses. Cache Storage holds responses managed by applications/service workers. Clearing one layer does not clear the others.

### Different resolvers returning different answers

Results can legitimately differ due to geo DNS, CDNs, split-horizon DNS, ECS, or propagation. Comparisons must record the resolver, timestamp, network, TTL, CNAME chain, and DNSSEC status. Never conclude hijacking merely because two resolvers return different IPs.

## 6. Incident response workflow

The workflow should be coordinated by an incident commander or designated authority. The steps below can run in parallel when teams and evidence allow.

    Detect
      |
      v
    Declare / assign owner
      |
      v
    Preserve evidence
      |
      v
    Scope affected domain, resolver, network and users
      |
      v
    Contain registrar / DNS / resolver / endpoint
      |
      v
    Restore trusted DNS and validate TLS
      |
      v
    Revoke exposed sessions and rotate credentials
      |
      v
    Verify browser state and application integrity
      |
      v
    Monitor, communicate and close

Do not make sweeping DNS changes before recording existing records, delegation, audit logs, and observation timestamps unless delay increases harm. In active leakage or account-takeover scenarios, urgent containment may take priority; document who made the decision and what data can still be preserved.

## 7. Step 1 — Declare the incident and establish coordination

### Confirm initial signals

Collect:

- Suspected affected domain and subdomains.
- Full URL with query/fragment redacted.
- Detection timestamp and timezone.
- Browser, version, and OS.
- Network/VPN/ISP and active resolver.
- Observed certificate warnings or fingerprints.
- DNS answers and TTLs.
- Affected user groups.
- Actions users took after noticing anomalies.

### Classify severity

Severity depends on domain, data, and scope:

| Level | Example |
| --- | --- |
| Critical | Login/payment domain hijacked; evidence of credential/session harvesting |
| High | Authoritative DNS or registrar compromised; large numbers of users redirected |
| Medium | Single resolver or internal network returning wrong answers; no widespread compromise observed |
| Low | Single endpoint with misconfigured hosts file/router; isolated with no signs of spread |

These are classification examples and do not replace an organization's severity model.

### Assign roles

- Incident commander coordinates decisions and timeline.
- DNS/domain owner contacts the registrar and DNS provider.
- Network team inspects resolvers, DHCP, VPN, and routing.
- Security team analyzes TLS, endpoints, sessions, and telemetry.
- Application team evaluates browser behavior and served content.
- Legal/privacy/comms engage if user data or customers are impacted.

### Maintain a timeline

Record all actions with UTC timestamps:

- Who detected it.
- DNS records/delegation before and after.
- When providers were contacted.
- When credentials were revoked.
- When DNS was restored.
- When certificates/sessions were handled.
- When regions confirmed normal access.

## 8. Step 2 — Preserve evidence

Before flushing caches, resetting routers, changing nameservers, or deleting browser profiles, collect volatile evidence. If the incident is active and causing damage, containment may take precedence, provided the trade-off is documented.

### DNS evidence

- DNS answers for A, AAAA, CNAME, NS, SOA, MX, TXT, CAA, and DS/DNSKEY where relevant.
- TTLs and query timestamps.
- Queried resolvers.
- DNSSEC validation status.
- Nameserver delegation and glue records.
- Zone exports or snapshots from the DNS provider.
- Audit logs of record/API key/user changes.
- Registrar account audits, nameserver/DS change histories.

### TLS/HTTP evidence

- Certificate chain, SANs, issuer, validity, and fingerprint.
- TLS version/ciphers if needed.
- HTTP status, Location header, and response headers.
- Screenshots with personal data masked.
- Redacted network logs or HARs.
- CSP violations and security telemetry.
- Server/CDN/load balancer logs.

### Endpoint/network evidence

- DNS server list from the OS.
- DHCP leases and router configurations.
- VPN client configurations.
- Hosts file and file metadata.
- Endpoint security alerts/processes.
- Resolver logs, firewall logs, and packet captures if authorized.
- BGP/route telemetry from network providers if route hijacking is suspected.

### Browser evidence

- URL/origin, browser version, and timestamp.
- Certificate details from the browser security UI.
- DevTools Network and Console outputs.
- Service worker registration/scope/state.
- Cache Storage and HTTP cache state.
- Extension list if an extension could be causing redirects.
- Secure DNS settings and resolver mode.

Do not collect browser profiles or personal storage beyond necessary scope. Cookies, Authorization headers, localStorage tokens, form bodies, and URL queries may contain credentials/PII; redact before sharing.

### Preserve integrity

- Record source, collector, and timestamp.
- Store originals in an access-restricted location.
- Compute hashes for evidence files when required by procedure.
- Work on copies during analysis.
- Log every action that altered system state.
- Synchronize log sources to UTC.

## 9. Step 3 — Isolate DNS and resolver layers

The objective is to find the first point returning a wrong answer.

### Compare multiple resolvers

On authorized systems, read-only DNS query tools can be used:

    nslookup app.example.test

Or:

    dig app.example.test A
    dig app.example.test AAAA
    dig app.example.test CNAME
    dig app.example.test NS
    dig app.example.test SOA

Query a specific resolver:

    dig @RESOLVER_IP app.example.test A

Replace RESOLVER_IP with an organization-approved resolver. Never query infrastructure outside testing scope.

### Compare authoritative answers

Obtain authoritative nameservers from verified delegation and query them directly for comparison. Record:

- Queried server.
- Answer and additional sections.
- TTL.
- Authority section.
- DNSSEC flags if displayed by the tool.
- Timestamp and source network.

If authoritative answers are already wrong, investigate the zone/provider/registrar. If authoritative answers are correct while a recursive resolver returns a different answer, focus on resolver cache, forwarding, policies, or poisoning.

### Inspect delegation

Check NS records at the parent zone, nameservers at the child zone, glue records, and DS records. Delegation changes can render record fixes at the old DNS provider ineffective because resolvers are querying different nameservers.

### Check caching and TTL

TTL indicates how long resolvers may cache a record under DNS rules. Some resolvers may serve stale data under specific mechanisms when authoritative servers fail to respond. Negative caching can also preserve NXDOMAIN/NODATA.

Do not expect all users to see new records immediately after updating authoritative DNS. Record old TTLs, new TTLs, and estimated cache expiration times; verify from multiple resolvers and networks.

### Selective cache flushing

After preserving evidence and identifying the cached layer, DNS caches at endpoints/resolvers can be flushed per administrative runbooks. Commands and required privileges vary by OS/browser.

Flushing DNS cache does not:

- Clear HTTP cache.
- Clear Cache Storage.
- Unregister service workers.
- Clear cookies or Web Storage.
- Fix delegation or authoritative records.

Never use cache flushing as the sole proof that an incident is over.

## 10. Step 4 — Inspect registrar and authoritative DNS

If nameservers, DS, glue, or zone records were modified without authorization, regain control of the control plane rather than merely fixing a single record.

### Inspect the registrar

Verify:

- Account owner and contact email/phone.
- Login history and MFA events.
- Nameserver delegation.
- DS/DNSSEC settings.
- Domain lock/registry lock.
- Transfer status and authorization changes.
- API keys or delegated access.
- Billing/support contact changes.

### Registrar account containment

- Use a clean device and verified access channel.
- Revoke suspected compromised sessions and API credentials.
- Set a strong new password and enable phishing-resistant MFA if supported.
- Enable registrar/registry lock where available.
- Revoke unnecessary delegated users.
- Contact support via independently verified official channels.
- Request a transfer or change freeze if the registrar provides emergency procedures.

Never use phone numbers or links sent in suspicious emails; verify contacts from contracts or official portals.

### Inspect the DNS provider

- Zone audit logs.
- Record history/versions.
- Users, roles, and API tokens.
- Automation/CI credentials.
- DNSSEC signing status.
- Nameserver assignments.
- Provider account recovery events.
- Change requests and tickets around the incident time.

### Restore records

Compare against an approved source of truth such as signed zone exports, infrastructure-as-code, or change records. Restore required records:

- A/AAAA/CNAME for web/API.
- NS/SOA and delegation.
- MX and email records.
- TXT for SPF, DKIM, DMARC, and domain verification.
- CAA.
- DS/DNSKEY if using DNSSEC.
- ACME challenge records if certificate workflows require them.

Never blindly copy an entire zone from an unverified backup; doing so can reintroduce malicious records or outdated configurations. Review every change and owner.

### Protect APIs and automation

If DNS is managed via Terraform/CI/CD:

- Rotate potentially exposed API tokens and secrets.
- Audit pipelines, runners, and service accounts.
- Review commits, deployments, and audit events.
- Scope tokens strictly by zone and record permissions.
- Require approvals for delegation/DS/CAA changes.
- Check for drift between code and provider state.

## 11. Step 5 — Handle recursive resolvers, routers, and endpoints

If authoritative DNS remains intact, investigate where clients received wrong answers.

### Recursive resolvers

- Identify whether the resolver came from DHCP, VPN, browser Secure DNS, or manual configuration.
- Inspect forwarding and upstreams.
- Review query/response logs.
- Check cache entries and DNSSEC validation.
- Check policy rewrite or block page configurations.
- Isolate compromised resolvers from clients.
- Switch to trusted resolvers per network procedures.

Do not swap DNS servers en masse to an unapproved public resolver; doing so can break split DNS, internal policies, or logging.

### Routers and DHCP

- Verify firmware and admin accounts.
- Check DNS servers handed out via DHCP.
- Check WAN/LAN DNS configurations.
- Audit remote management and UPnP per policy.
- Rotate admin passwords and cloud management credentials.
- Update firmware from official vendors.
- Replace the router if trust cannot be restored.

### Endpoints

- Inspect the hosts file and modification metadata.
- Check DNS client configuration.
- Check VPN/agent profiles.
- Scan for malware/EDR alerts and suspicious processes.
- Check browser extensions or local proxies.
- Isolate endpoints if signs of compromise extend beyond DNS.
- Reimage from a clean image when needed.

Do not simply delete one line from a hosts file and close the incident without identifying which process or malware edited it.

## 12. Step 6 — TLS, certificates, and HSTS

Correct DNS alone is insufficient. Confirm browsers receive the valid certificate and intended content.

### Inspect certificates

For each affected hostname:

- Does the Subject Alternative Name include the hostname?
- Is the chain accepted by browser trust stores?
- Is the issuer valid according to PKI and change records?
- Are Not Before/Not After dates consistent?
- Did unexpected new certificates appear in CT logs?
- Were any unusual certificates issued during the incident window?
- Could the private key have been exposed?

A valid certificate alone does not prove a server is the intended infrastructure. If an attacker controlled DNS and domain validation, a certificate can be PKI-valid while belonging to an unauthorized deployment.

### Certificate Transparency

CT logs help detect publicly issued certificates for a domain. Check newly issued certificates, unexpected SANs, issuers, and timestamps. CT is a detection source, not a certificate revocation mechanism, and does not prove private key compromise.

### Revoke or replace certificates

If a certificate/private key is compromised or misissued:

1. Identify the CA and certificate serial number.
2. Contact the CA per incident procedures.
3. Request revocation when justified.
4. Generate a new key pair on clean infrastructure.
5. Issue a new certificate once domain control is restored.
6. Deploy the new chain and verify all edges/regions.
7. Monitor OCSP/CRL/browser behavior per CA and browser support.

Never replace only the certificate while keeping a suspected compromised private key.

### HSTS

HTTP Strict Transport Security instructs browsers to enforce HTTPS for hosts with a recorded policy. HSTS helps prevent HTTP downgrades and reduces opportunities for users to bypass certain insecure connection errors.

HSTS does not verify whether a DNS answer points to the right server. If an attacker holds a browser-trusted certificate for the hostname, HSTS still connects over HTTPS to that server.

The preload list can protect first visits for preloaded domains, though not all domains are preloaded. Verify `includeSubDomains` and `preload` before making changes because misconfiguration can break subdomains lacking HTTPS support.

### Never bypass TLS warnings

During an incident, never instruct users to click past interstitial certificate warnings, install unfamiliar certificates, or disable TLS checks. Use clean devices/networks and verify hostnames/certificates before logging in.

## 13. Step 7 — DNSSEC, DoH, and DoT: roles and limitations

These mechanisms protect different parts of the DNS chain.

### DNSSEC

DNSSEC enables resolvers to validate data integrity and origin via signature chains from trust anchors down to the zone. When validation is active, data modified in transit or cache can be detected via invalid signatures.

DNSSEC does not encrypt DNS queries and does not hide queried domains. Nor does it stop a compromised authoritative administrator or registrar from generating validly signed rogue records.

### DS/DNSKEY chain

When DNSSEC is deployed, the parent zone holds DS records linking to child zone keys. If DS and DNSKEY mismatch after changes, validating resolvers may return SERVFAIL. During recovery, coordinate the update sequence for DS, DNSKEY, and signers per provider runbooks.

Do not hastily delete DS records merely to make a domain resolve again. Doing so disables validation and masks root causes. Follow the DNSSEC runbook and verify with the registrar/provider.

### DoH and DoT

DNS over HTTPS (DoH) and DNS over TLS (DoT) encrypt connections between clients and resolvers. They reduce the ability of intermediate networks to read or alter queries/responses in transit.

DoH/DoT do not verify whether a resolver returns accurate authoritative data. If a resolver is compromised or intentionally returns false answers, transport encryption does not solve that issue. DNSSEC validation and resolver trust remain essential.

### Browser Secure DNS

Browsers may use their own Secure DNS rather than OS/VPN-supplied resolvers. Consequently:

- Browser A may resolve accurately while other apps are affected.
- Browsers may bypass internal split DNS if misconfigured.
- Enterprise policies can enforce resolvers or disable Secure DNS.
- Secure DNS providers may vary across profiles/browsers.

During investigation, record the actual resolver used by both the browser and the OS. Never check only the network adapter's DNS server settings.

## 14. Step 8 — Assessing impact on browsers and applications

After bounding the timeframe of wrong DNS answers, list hostnames and browser flows that may have been impacted.

### Identify hosts and functions

Example:

| Host | Function | Data to evaluate |
| --- | --- | --- |
| app.example.test | Web application | Sessions, forms, user data |
| login.example.test | Identity/login | Passwords, MFA flows, authorization codes |
| api.example.test | API | Request bodies, tokens, response data |
| static.example.test | JavaScript/CSS | Code loaded and executed by browsers |
| files.example.test | Download/upload | Files, metadata, content |
| mail.example.test | Webmail | Emails and sessions |

The actual list must come from asset inventory and DNS zones rather than guessing from hostnames.

### Assess sessions and credentials

If browsers could have connected to a rogue server with accepted TLS:

- Identify cookies/sessions that may have been transmitted.
- Identify login or MFA forms that may have been spoofed.
- Identify access/refresh tokens that may have been entered or transmitted.
- Identify API requests and response data that may have been observed.
- Identify OAuth/OIDC redirects and authorization codes that may have been leaked.
- Identify which subdomains broad cookie Domains affect.

Do not conclude credentials were leaked solely from a wrong DNS record. Correlate DNS, TLS, HTTP, endpoint, and user telemetry timelines.

### Assess cookies

Inspect:

- Host-only vs. Domain cookies.
- Whether Domain covers other subdomains.
- Secure, HttpOnly, and SameSite.
- Lifetimes and Max-Age.
- Whether session cookies are rotated/revoked.
- Whether Partitioned cookies are used in third-party contexts.

If cookies could have been sent to uncontrolled infrastructure, revoke sessions server-side and rotate session identifiers per procedure.

### Assess OAuth/OIDC

Check redirect URIs, issuers, authorization endpoints, token endpoints, state, nonce, and PKCE. DNS hijacking on login/identity hostnames can impact login and callback flows. Revoke authorization grants or tokens when the threat model warrants it.

### Assess client-side data

Inspect:

- localStorage/sessionStorage.
- IndexedDB.
- Cache Storage.
- Service workers.
- HTTP caches.
- Downloaded files.
- Browser autofill/password manager interactions.

Do not wipe all storage immediately at the start of an investigation. Preserve necessary evidence, then clean scoped to affected users/hosts.

## 15. Step 9 — Containment

Containment depends on the compromised control point. Multiple actions may be needed concurrently.

### Domain/registrar

- Lock domain changes/transfers where supported.
- Revoke compromised sessions/API keys.
- Enable MFA and registrar lock.
- Restore verified nameservers, DS, and glue records.
- Contact registrar/registry through official channels.

### Authoritative DNS/provider

- Revoke credentials and tokens.
- Lock unauthorized users.
- Restore records from trusted source of truth.
- Enable change approvals and auditing.
- Audit the entire zone, not just the website's A record.
- Pause automation capable of overwriting the zone.

### Recursive resolver/network

- Isolate compromised resolvers.
- Switch clients to verified resolvers.
- Block access to malicious resolvers per policy.
- Restore DHCP/VPN/router configurations.
- Coordinate with ISPs or network providers if route hijacking occurred.

### Endpoints

- Isolate malware-infected devices.
- Remove malicious proxy/VPN profiles.
- Restore hosts files and resolver configurations from trusted baselines.
- Reimage devices if integrity cannot be confirmed.

### Browser/application

- Pause logins or sensitive transactions on unverified hosts if necessary.
- Warn users against entering credentials when certificate anomalies appear.
- Revoke suspected exposed sessions/tokens.
- Rotate OAuth client secrets/API keys if exposure evidence exists.
- Temporarily disable redirected flows if needed to protect users.

Do not mass-wipe browser data or force users to install new certificates before verifying root cause and scope.

## 16. Step 10 — DNS recovery and verification

Recovery means more than seeing a website load. Delegation, records, DNSSEC, TLS, content, and business flows must all be verified.

### DNS recovery checklist

1. Registrar account and contacts secured.
2. Nameserver delegation matches approved configuration.
3. Glue records verified if applicable.
4. DS/DNSKEY chain valid if using DNSSEC.
5. A/AAAA/CNAME and application records reviewed.
6. MX/TXT/CAA and related records also checked.
7. TTLs and cache propagation monitored.
8. Multiple independent resolvers return matching results.
9. Authoritative queries match the approved zone.
10. Audit logs show no ongoing unauthorized changes.

### TLS recovery checklist

- Certificates list correct SANs.
- Chains trusted by browsers.
- New private keys generated if old keys suspected exposed.
- Anomalous certificates investigated/revoked.
- All CDN/edge/region nodes serve proper certificates.
- HSTS policy not downgraded.
- Users never instructed to bypass warnings.

### Browser recovery checklist

- URLs retain proper hostnames.
- No unexpected redirects remain.
- DevTools Network confirms proper endpoints.
- CSP/security headers accurate.
- No unfamiliar scripts or iframes.
- Service worker script URLs and scopes accurate.
- Cache Storage free of malicious responses.
- Old cookies/sessions revoked where required.

### Verify content and code

Restored DNS/TLS does not guarantee the origin never served malicious content. Compare static assets, build hashes, deployment artifacts, CSP headers, and application code against trusted releases. Investigate whether scripts or service workers were modified during the incident.

## 17. Cleaning browser state and sessions

Execute after preserving evidence and establishing scope.

### Session invalidation

- Revoke server-side sessions.
- Rotate session identifiers.
- Revoke refresh tokens and access tokens as needed.
- Revoke at-risk authorization grants.
- Enforce re-authentication from clean devices/networks.
- Monitor for login anomalies and MFA fatigue.

### Cookie cleanup

Expire relevant cookies matching host/domain/path after server-side sessions are revoked. Deleting cookies client-side without server-side revocation fails to invalidate copied credentials.

### Web Storage and IndexedDB

If an origin may have served malicious JavaScript, evaluate client-stored data. Clear or reset storage per affected application namespace/host; ensure required offline data is synced and needed evidence preserved.

### Service workers and Cache Storage

1. Identify registrations by origin/scope.
2. Inspect script URLs and versions.
3. Unregister suspected compromised workers per runbook.
4. Delete relevant Cache Storage entries after preserving evidence.
5. Reload from the verified origin.
6. Verify the new worker installs from a trusted build.

Unregistering a service worker does not automatically clear Cache Storage. Clearing caches does not guarantee open tabs stopped using an old worker/controller; inspect active clients.

### Browser profiles

Reset profiles only when necessary after weighing impacts on password managers, certificates, extensions, evidence, and user data. In some endpoint incidents, reimaging the device is more reliable than manually deleting individual browser items.

## 18. Communicating with users and partners

Messaging must be accurate about what is known and what remains under investigation.

### User guidance during the incident

- Never bypass certificate warnings.
- Never re-enter passwords or MFA on pages showing anomalies.
- Never install unverified certificates/profiles or extensions.
- Pause sensitive transactions if domain safety is unconfirmed.
- Report URLs, timestamps, and browsers through official support channels.
- Never send raw cookies/tokens or unredacted HAR files.

### Notifications when credentials may be impacted

If evidence shows credentials/sessions may have been sent to untrusted infrastructure, communicate concrete actions: session revocation, changing passwords from clean devices, resetting MFA/recovery factors if needed, and checking for unauthorized transactions.

Do not mandate mass password resets solely because one resolver returned a wrong answer before assessing credential exposure likelihood. Conversely, do not delay revocation when evidence shows sessions were harvested.

### Registrars/DNS providers/CAs/ISPs

Prepare:

- Domain and zone ID.
- Related accounts/tenants.
- UTC timeline.
- Before-and-after records/delegation.
- Redacted evidence.
- Specific support requests: freeze, restore, audit logs, token revocation, DNSSEC validation, or certificate actions.

Use only support contacts from verified portals/contracts/channels.

## 19. Post-recovery monitoring

Monitor over a duration aligned with TTLs, session lifetimes, impact severity, and business cycles.

### DNS monitoring

- A/AAAA/CNAME/NS/DS/CAA/MX/TXT drift.
- Nameserver/delegation changes.
- DNSSEC validation status.
- Resolver diversity and regional answers.
- Unusual TTLs.
- NXDOMAIN/SERVFAIL spikes.
- Queries to unapproved resolvers.

### TLS monitoring

- New certificate issuance in CT logs.
- SAN/issuer/validity changes.
- TLS handshake failures.
- HSTS behavior and HTTPS downgrade attempts.
- Certificate deployment consistency across CDN/edges.

### Browser/application monitoring

- Login and MFA anomalies.
- Session creation/revocation.
- Anomalous redirects and referrers.
- CSP violations and new script sources.
- API endpoint drift.
- Service worker versions.
- User reports and support cases.

### Alerts with owners

Each alert needs:

- Severity.
- Responsible person/team.
- Runbook.
- Thresholds and suppression rules.
- Escalation channel.
- Alert closure conditions.

Never send URLs containing tokens or raw cookies into dashboards/chats.

## 20. Root cause analysis and improvements

After containment, identify root causes:

- Phishing or credential reuse.
- Weak MFA.
- Overly broad API tokens.
- Registrar lock disabled.
- DNS provider accounts lacking least privilege.
- Exposed CI/CD secrets.
- Outdated resolver/router firmware.
- Endpoint malware.
- DNSSEC undeployed or misconfigured.
- Monitoring failing to detect record/delegation drift.
- Change approval workflows lacking controls.

### Preventive improvements

| Area | Improvement |
| --- | --- |
| Registrar | Phishing-resistant MFA, registry lock, contact verification |
| DNS provider | RBAC, scoped API tokens, audit logs, delegation approvals |
| DNSSEC | Signing/rollover runbooks, DS/DNSKEY validation monitoring |
| Resolver | Trusted resolvers, DNSSEC validation, logging, and patching |
| Router/DHCP | Firmware updates, admin MFA, controlled DNS config |
| Endpoint | EDR, hosts file monitoring, restrict local admin |
| TLS | Certificate monitoring, private key protection, CT alerts |
| Browser | HSTS, CSP, extension restrictions, secure updates |
| Application | Session rotation, token scope/lifetime, anti-phishing UX |
| Operations | Change management, tabletop exercises, and contact trees |

### DNSSEC does not replace registrar security

DNSSEC can detect DNS data modified without valid signatures. If an attacker compromises the zone signing key or control plane capable of signing new records, forged data remains DNSSEC-valid. Protecting registrar/provider credentials remains essential.

### HSTS does not replace DNS integrity

HSTS enforces HTTPS, but does not verify which server is the legitimate one. Combining DNSSEC, TLS validation, certificate monitoring, and domain governance provides layered controls.

## 21. Rapid response runbook

### 0–15 minutes: verify and coordinate

- [ ] Record domain/hostname, redacted URL, and UTC timestamp.
- [ ] Identify affected users, browsers, OSes, networks, and resolvers.
- [ ] Inspect certificate warnings/fingerprints.
- [ ] Open incident and assign incident commander.
- [ ] Instruct users not to bypass TLS warnings.
- [ ] Preserve initial DNS answers, headers, and logs.

### 15–60 minutes: isolate and contain

- [ ] Compare resolvers, authoritative answers, and delegation.
- [ ] Audit registrar/DNS provider logs.
- [ ] Check DHCP/router/VPN/hosts files if scope is local.
- [ ] Revoke compromised credentials/API tokens.
- [ ] Freeze domain changes/transfers if necessary.
- [ ] Isolate compromised resolvers/endpoints.
- [ ] Identify potentially affected hostnames and users.

### 1–4 hours: restore trust

- [ ] Restore delegation and zones from source of truth.
- [ ] Verify DS/DNSKEY if using DNSSEC.
- [ ] Verify certificates and rotate keys if exposure suspected.
- [ ] Monitor TTL/propagation across multiple resolvers.
- [ ] Verify response headers, redirects, and asset integrity.
- [ ] Revoke sessions/tokens based on exposure evidence.

### Post-recovery

- [ ] Clean service workers/caches/storage within scope.
- [ ] Confirm users can sign in safely from clean devices.
- [ ] Monitor DNS/TLS/login/CSP telemetry.
- [ ] Finalize evidence and timeline.
- [ ] Notify users/partners proportionate to impact.
- [ ] Write post-incident review and assign improvement owners.

Timelines are reference frameworks only; prioritize severity, evidence, and organizational incident response procedures.

## 22. Testing and drill matrix

Execute only in labs, staging, or organization-controlled domains. Never attempt poisoning or modifying third-party DNS.

| Test case | Safe drill method | Expected outcome |
| --- | --- | --- |
| Record drift | Modify record in lab zone via approved change | Monitoring detects drift and alerts owner |
| Resolver mismatch | Configure lab resolver to intentionally return differing answer | Runbook identifies faulty resolver |
| Authoritative mismatch | Use test zone with incorrect record | Recursive vs. authoritative comparison pinpoints layer |
| Delegation change | Simulate within lab domain | Registrar/delegation alert triggers |
| DNSSEC bogus | Use lab zone with mismatched DS/DNSKEY | Validating resolver reports expected error |
| DoH difference | Compare OS resolver and browser Secure DNS in lab | Actual resolver recorded per context |
| TLS mismatch | Use test certificate with wrong hostname | Browser blocks and users do not bypass |
| CT monitoring | Issue test certificate for lab domain | CT alert detects new certificate |
| HSTS | Check test host carrying policy | Browser upgrades requests per policy |
| Cookie/session | Use dummy account in staging | Sessions can be revoked and rotated |
| Storage cleanup | Populate dummy data in Web Storage/IDB/cache | Runbook clears targeted test data |
| Service worker | Deploy new test worker in staging | Version/scope verified and cache cleaned |
| Hosts file | Modify entry on lab endpoint | EDR/config monitoring detects change |
| DHCP/router | Change resolver on lab network | Network monitoring detects rogue DNS server |
| Incident communication | Drill certificate warning advisory | Users do not enter credentials/bypass |
| Recovery | Restore signed zone snapshot | Multiple resolvers and browsers confirm accuracy |

### Drill completion criteria

- Change detected within target timeframe.
- Faulty layer accurately identified.
- Evidence saved with timestamps and sources.
- Registrar/DNS provider contacts verified operational.
- DNS/TLS restored following runbook.
- Sessions and tokens handled according to threat model.
- Browser state inspected without losing evidence.
- Clear user communications delivered.
- Action items assigned owners and deadlines.

## 23. Common mistakes

| Mistake | Consequence | Proper handling |
| --- | --- | --- |
| Concluding hijacking from one different IP | CDNs/geo DNS legitimately return varied IPs | Compare resolvers, CNAMEs, TTLs, regions, and change records |
| Fixing only the A record | Delegation or nameservers remain hijacked | Inspect registrar, NS, DS, glue, and full zone |
| Only flushing DNS cache | HTTP cache, service workers, and sessions persist | Check every browser/OS/resolver layer |
| Bypassing certificate warnings | Credentials may be sent to untrusted servers | Halt access and verify TLS |
| Assuming HSTS stops all DNS hijacking | Servers with valid certs still receive connections | Combine DNSSEC, PKI, and monitoring |
| Assuming DoH proves answers are accurate | Encrypted resolvers can still return wrong answers | Evaluate resolver trust and DNSSEC |
| Assuming DNSSEC stops registrar takeover | Attackers owning signing/control plane can sign rogue data | Secure registrar, keys, and provider accounts |
| Assuming HttpOnly stops rogue servers receiving cookies | Browsers send cookies if TLS is valid for host | Revoke sessions and remediate certificates/DNS |
| Only replacing the certificate | Old private key or DNS control plane remains exposed | Rotate keys, revoke cert, and restore domain control |
| Wiping all browser storage immediately | Loses evidence and offline data | Preserve evidence, then perform scoped cleanup |
| Failing to check MX/TXT/CAA | Email and certificate validation remain impacted | Review entire zone record set |
| Treating CT logs as absolute proof of compromise | Issuance may be legitimate | Correlate CA, owner, deployment, and timestamps |
| Failing to inspect Service Workers | Stale content/caches continue affecting users | Check registrations, script URLs, and Cache Storage |
| Arbitrarily using public resolvers | May break split DNS and internal policies | Use approved resolvers |
| Closing incident once DNS resolves properly | Credentials, TLS, or browser state remain at risk | Verify end-to-end and monitor post-recovery |

## 24. Reinforcement questions

**Question 1.** How does DNS hijacking differ from an HTTP redirect?

**Answer:** DNS hijacking alters how a hostname resolves before connection; an HTTP redirect is a server response after the browser connects and sends a request.

**Question 2.** Does DNS returning a different IP mean an attacker can read HTTPS traffic?

**Answer:** No. Browsers verify certificates for the hostname. An attacker must complete browser-trusted TLS or compromise trust/endpoints; certificate warnings must never be bypassed.

**Question 3.** What does DNSSEC protect?

**Answer:** Validates DNS data integrity and origin via signature chains. It does not encrypt queries and does not prevent compromised zone administrators from signing false records.

**Question 4.** Do DoH/DoT replace DNSSEC?

**Answer:** No. DoH/DoT encrypt transport to the resolver; DNSSEC authenticates DNS data. Both mechanisms protect different layers.

**Question 5.** Does HSTS prevent DNS hijacking?

**Answer:** No. HSTS enforces HTTPS for hosts with recorded policies, yet cannot verify whether the target server is legitimate infrastructure if its certificate is valid.

**Question 6.** Why is HttpOnly insufficient during a DNS hijacking incident?

**Answer:** HttpOnly stops JavaScript from reading cookies, yet browsers still send cookies per host/path/policy. A rogue server with valid TLS for the hostname can still receive cookie-bearing requests.

**Question 7.** Why must Service Workers be checked after an incident?

**Answer:** Service workers and Cache Storage have independent lifecycles; malicious content or caches can persist after DNS is restored.

**Question 8.** When must sessions be revoked?

**Answer:** When evidence shows or the threat model establishes that cookies/tokens could have been sent to untrusted infrastructure. Revoke server-side, not merely by clearing client cookies.

**Question 9.** Why must MX, TXT, and CAA records be checked?

**Answer:** DNS hijacking can affect email routing, domain verification, certificate issuance, and services beyond the website.

**Question 10.** What conditions allow closing the incident?

**Answer:** DNS/delegation/DNSSEC and TLS are verified, credentials/sessions are handled, browser state is checked, monitoring is stable, and action items have owners.

## 25. Summary

DNS hijacking can originate from the registrar, authoritative DNS, recursive resolvers, routers/DHCP, endpoints, or routing paths. Effective response identifies the earliest point returning bad data, preserves evidence, and restores the corresponding control plane. Never jump to conclusions from a single differing IP or single query; compare resolvers, authoritative answers, delegation, TTLs, DNSSEC, and network regions.

In browser security, DNS is part of the trust chain. Origins are defined by URL, TLS verifies hostnames and certificates, cookies are transmitted by host/policy, and Web Storage and service workers bind to origin/storage keys. If an attacker serves content under the real hostname with a trusted certificate, scripts can run in that origin. HttpOnly, HSTS, DoH, and DNSSEC all help, yet each has distinct limitations.

Runbooks must coordinate registrars, DNS providers, network teams, endpoints, CAs, and application teams. After restoring records and certificates, evaluate sessions/tokens, cookies, Web Storage, IndexedDB, Cache Storage, and service workers within scope. Close the incident only once DNS/TLS/browser behavior is stable, credential exposure is addressed, and monitoring can catch recurring changes.

## References

1. [ICANN — Domain Name Registration Data Lookup (RDAP)](https://lookup.icann.org/): public domain registration data lookup.
2. [ICANN — DNSSEC](https://www.icann.org/resources/pages/dnssec-2012-02-25-en): DNSSEC overview and validation chain.
3. [IETF RFC 4033 — DNS Security Introduction and Requirements](https://www.rfc-editor.org/rfc/rfc4033): DNSSEC architecture and requirements.
4. [IETF RFC 7858 — DNS over TLS](https://www.rfc-editor.org/rfc/rfc7858): securing DNS transport with TLS.
5. [IETF RFC 8484 — DNS Queries over HTTPS](https://www.rfc-editor.org/rfc/rfc8484): DNS over HTTPS.
6. [IETF RFC 6797 — HTTP Strict Transport Security](https://www.rfc-editor.org/rfc/rfc6797): HSTS and browser behavior.
7. [CA/Browser Forum — Baseline Requirements](https://cabforum.org/working-groups/server/baseline-requirements/): TLS certificate issuance and management requirements.
8. [Certificate Transparency](https://certificate.transparency.dev/): public monitoring of certificate issuance.
9. [CISA — DNS Infrastructure Tampering](https://www.cisa.gov/news-events/alerts): guidance and advisories on DNS infrastructure risks.
10. [OWASP — Transport Layer Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transport_Layer_Security_Cheat_Sheet.html): TLS configuration and connection validation.
