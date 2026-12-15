# SSRF via Client Addresses or External Providers

Keycloak does not only receive requests from users and applications. It also initiates outbound calls to fetch public keys, exchange tokens with identity providers, send backchannel notifications, or load metadata depending on active features. When a target address is influenced by an untrusted party, Keycloak's network-calling capability can be leveraged to access unintended destinations.

That is the context of **SSRF — Server-Side Request Forgery**: an attacker causes the server to issue a request disallowed by system policy. In the **Production Hardening** chapter, this lesson focuses on URL sources in clients and external providers, protective layers within Keycloak, and infrastructure egress restrictions. The content applies to identity management generally, without requiring Java or Spring programming.

## 1. Learning Objectives

After this lesson, learners will be able to:

- Identify configuration fields or metadata that can trigger requests from Keycloak.
- Distinguish SSRF from browser redirects, CORS, and JWT signature verification.
- Build destination allowlists by feature, realm, and environment.
- Apply client policies appropriately without assuming they cover all identity providers.
- Explain risks of redirects, DNS changes, and string-only URL checks.
- Verify input controls and network controls using managed test endpoints.

Checked URL scopes, executors, and HTTP client behavior may vary across Keycloak versions. When deploying, use proper patches and documentation for the exact version; never assume enabling one policy automatically covers every network call path.

## 2. Threat Model: Who Decides Where Keycloak Calls?

An SSRF chain can be described as follows:

```text
Unauthorized party picks an arbitrary network target
    → writes or influences URL / metadata
    → a legitimate operation triggers the feature
    → Keycloak issues the request from the server's network
    → out-of-scope destination is accessed
```

The party influencing the URL need not be an anonymous user. It could be a compromised client-admin account, self-registering client, tenant operator, configuration import tool, or compromised metadata provider.

Even a realm administrator authorized to manage a realm should not implicitly gain permission to probe every system reachable from the Keycloak server. In multi-tenant platforms, permission to edit an identity configuration must be separated from permission to use arbitrary infrastructure networking.

### Potential Impacts

| Impact | Explanation |
|---|---|
| Network probing | Inferring reachable hosts/ports via timing, errors, or responses |
| Calling internal services | Reaching non-public endpoints that trust internal network sources |
| Data disclosure | Extracting data if the feature returns content or sends data to a third-party-controlled target |
| Integration credential exposure | Misconfigured token endpoints or services receiving integration credentials |
| Causing side effects | Requests to internal services mutating state if those services lack proper protection |
| Resource exhaustion | Slow targets, huge responses, or repeated key fetches pressuring HTTP pools and resources |

**Blind SSRF** does not return the full response body to the triggering party, yet still generates requests and leaks indirect signals. Thus, a "failed to parse JWKS" error does not prove Keycloak never connected to that target.

## 3. Inventory the Exact Addresses That Trigger Requests

Not every URL field is fetched by Keycloak using an HTTP client. Identify the direction of each connection.

| Address or feature | Typical party initiating connection | What to review |
|---|---|---|
| Client JWKS URI | Keycloak fetches keys to verify client assertions when matching config is used | Who may set URL; when re-fetched; allowed destinations |
| Identity provider JWKS URL | Keycloak fetches IdP public keys | Metadata, endpoints, DNS, and cache lifecycle |
| IdP Token/UserInfo endpoint | Keycloak calls per matching broker flow | Which target receives codes, tokens, or integration credentials |
| Backchannel logout or notification endpoint | Keycloak calls notification receiver when triggered | Permissions to configure target, method, and payload |
| Supported metadata URL or request URI | May trigger server-side fetch per protocol and version | Fetch timing, secondary URLs, and redirects |
| SAML artifact resolution | Server-side request when corresponding binding/feature is used | Endpoints and dedicated egress policy |
| Application Redirect URI | Usually browser is redirected to application | Needs redirect controls; does not mean Keycloak issues a request |
| IdP Authorization endpoint | Usually browser is redirected to IdP during login step | Distinguish from server-called token endpoint |

Keycloak notes JWKS URI as an SSRF risk area among client fields causing server-side requests. Documentation also notes Keycloak fetches IdP public keys when **Use JWKS URL** is enabled. [Keycloak Server Administration — Mitigating SSRF and identity providers](https://www.keycloak.org/docs/latest/server_admin/).

Beyond HTTP paths, Keycloak maintains database, LDAP, SMTP, or custom integration connections. These need protocol-appropriate target controls; do not assume a client URL filter covers all such connections.

## 4. Distinguish Commonly Confused Controls

| Control | What is it useful for? | What does it NOT prove? |
|---|---|---|
| Redirect URI allowlist | Restricts where the browser receives flow results | Does not restrict JWKS URI or token endpoint |
| CORS | Browser response-access policy | Does not prevent Keycloak server from opening outbound connections |
| TLS certificate validation | Verifies TLS target and protects channel | Does not decide whether that target is business-authorized |
| JWT signature validation | Verifies data against trusted key | The key-fetching request may already have occurred before signature verification |
| Inbound reverse proxy/WAF | Controls requests entering Keycloak | Does not block egress connections from Keycloak |
| Client authentication | Identifies client in flow | An authenticated client still may not pick arbitrary network targets |
| Realm SSL requirement | Requires incoming realm connections per configured mode | Not an allowlist for all targets the realm calls outbound |

HTTPS and authentication are both essential in their contexts, yet neither replaces network destination policy. A completely valid HTTPS URL can still belong to an unauthorized system.

## 5. Build Destination Policies by Feature

For each outbound call path, explicitly document at minimum:

```text
Configuration source
    → who may modify it
    → triggering feature
    → allowed scheme, hostname, port, path
    → allowed actual network addresses
    → outbound data sent
    → timeouts and refresh conditions
```

An illustrative policy can distinguish:

| Feature | Illustrative target | Rule |
|---|---|---|
| Partner A client keys | `https://keys.partner-a.example.net/oidc/jwks.json` | Approved host, port, and path only |
| Enterprise IdP brokering | Endpoints managed by identity team | Endpoint changes reviewed as a full configuration set |
| Internal app backchannel logout | Specific app logout endpoint | Registered networks/services only |
| LDAP | Organization LDAP server | Dedicated host/port allowance; do not substitute HTTP rules |
| Database | Keycloak database cluster | Exact required target and protocol only |

Do not mechanically block all private networks if the system requires internal databases or internal IdPs. Instead, carve out legitimate internal connections as narrow exceptions; remaining private destinations must not be permitted by default.

In multi-tenant models, decide whether tenants may specify custom IdP/JWKS domains or must select from an approved catalog. If dynamic domains are permitted, enforce ownership verification workflows and matching network policies.

## 6. Use Keycloak Client Policies Within Their Proper Scope

Keycloak provides executors to validate client URIs. **Secure Client URIs** enforces baseline security requirements; **Secure Client URIs Pattern Executor** validates URI fields against a list of permitted patterns. Depending on configuration, client creation/update is rejected if URIs do not match. [Keycloak Server Administration — Secure Client URIs Pattern Executor](https://www.keycloak.org/docs/latest/server_admin/#_ssrf).

Design workflow example:

1. Inventory fields to protect, such as `jwksUri` or `adminUrl` per version catalog.
2. Create a client profile containing the appropriate executor and configure patterns.
3. Create a client policy with conditions matching the right client set.
4. Enable the policy and test both creation and updates across active admin paths.
5. Audit existing clients rather than assuming the policy retroactively fixed old URLs.

Placing an executor in a profile without an active policy applying that profile provides no intended protection. Overly narrow conditions can also miss a group of clients or request types.

### Illustrative Pattern for a Fixed JWKS Endpoint

```text
^https://keys\.partner-a\.example\.net(?::443)?/oidc/jwks\.json$
```

This pattern illustrates only a narrow allowlist for a known URI. It disallows query strings, other ports, userinfo, or other paths. Verify regex syntax and escaping in the exact UI or configuration format used; do not treat it as a general-purpose URL parser.

| Input value | Expected result under illustrative pattern |
|---|---|
| `https://keys.partner-a.example.net/oidc/jwks.json` | Allowed |
| `https://keys.partner-a.example.net:443/oidc/jwks.json` | Allowed |
| `http://keys.partner-a.example.net/oidc/jwks.json` | Rejected |
| `https://keys.partner-a.example.net.untrusted.invalid/oidc/jwks.json` | Rejected |
| `https://keys.partner-a.example.net/another-path` | Rejected |

Never treat "string contains allowed domain" as a host check. Dots, start/end anchors, and URI structure matter; a hostname with an extra suffix is a different host.

### Pattern Limitations

Patterns validate configured strings, not whether the hostname resolves to an allowed network address on every connection. They also do not inspect all secondary URLs inside metadata or destinations following HTTP redirects.

Client policies apply to client URIs within supported scope. Do not assume the same executor covers **Identity Providers**, SMTP, LDAP, extensions, or every HTTP request made by the server.

## 7. Control Client Registration and Admin Permissions

Dynamic Client Registration is an entry path for client metadata into Keycloak outside direct Admin Console actions. Token types and registration policies determine who may register and update clients. Token-protecting the endpoint must be paired with validating submitted client contents. [Keycloak — Client registration service](https://www.keycloak.org/securing-apps/client-registration).

Determine:

- Whether anonymous registration is needed at all.
- Who receives initial access tokens and their usage limits.
- Which configurations registration access tokens may update.
- Which registration policies and client policies apply to each path.
- Which automation tools hold permissions to create/edit clients or identity providers.
- Which URL changes require review before activation.

If your version includes the **Trusted Hosts** registration policy, verify all options and inspected URI scopes, not merely caller domain names. A registration policy configuration does not necessarily enforce at the same point as a client policy on the Admin REST API.

Restricting client and identity provider admin rights reduces who can introduce request sources. However, authorization does not replace egress policies: valid accounts can still be compromised, or someone permitted to edit one client may try to exceed network access boundaries.

## 8. External Providers Must Be Inspected as a Set of Endpoints

For OIDC identity providers, inspect more than just the issuer or authorization URL. Check the token endpoint, UserInfo endpoint, JWKS URL, and any other endpoints active features call server-side.

For instance, a discovery document from an approved source might contain a token endpoint pointing to an out-of-scope host. Checking only the discovery fetch URL still allows subsequent requests to hit other targets.

Key questions:

| Question | Significance |
|---|---|
| Who controls publishing or editing metadata? | Determines trust source and tampering risk |
| Which endpoints run server-side? | Identifies SSRF paths or outbound data |
| Do hostnames vary across endpoints? | Evaluate every host rather than just the issuer |
| Where are credentials sent? | Avoid sending client secrets or tokens to wrong targets |
| Are URLs periodically re-fetched or cached? | Changes can occur after initial configuration |
| Is internal access required? | Needs narrow, governed egress exceptions |

Do not treat a TLS-authenticated provider as authorized to point Keycloak at arbitrary internal network destinations. Provider identity and network destination authorization are separate decisions.

When moving between environments, re-verify endpoints. Importing a production realm into a test environment can retain internal URLs and secrets, causing test instances to call real infrastructure unexpectedly.

## 9. URLs, DNS, and Redirects Must Be Evaluated Together

### 9.1. Parse URLs Before Deciding

URL protection must parse scheme, hostname, port, userinfo, and path structurally. Never check using only prefixes or substrings. Different representations can be interpreted differently by proxies, URL libraries, DNS resolvers, and HTTP clients.

For integrations with fixed endpoints, permitting only HTTPS and the exact required host/port/path is usually easier to govern than allowing arbitrary URLs. Define explicit rules for IP literals, IPv6, short names, loopback, link-local, and internal network addresses.

### 9.2. DNS Can Change After Configuration Is Saved

A hostname approved today may resolve differently on the next key fetch. Account for A, AAAA, and CNAME records as well as the actual address used when connecting.

A single DNS check at save time does not guarantee subsequent connections reach the same destination. Checking and then re-resolving can also introduce a time-of-check-to-time-of-use gap. Enforcement layers at the HTTP client or egress gateway must address this; do not expect configuration regexes to handle it.

### 9.3. Redirects Can Change Destinations

If HTTP clients follow redirects, validating the initial URL against an allowlist is insufficient. Each hop can change host, port, scheme, or network address. Keep redirect-following disabled when unneeded; if strictly required, re-validate every target and cap hop counts.

OWASP recommends combining application-level validation with network controls while accounting for redirects and DNS in SSRF defense. [OWASP — Server-Side Request Forgery Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html).

In current HTTP client documentation, Keycloak recommends against enabling redirect following due to SSRF risks; related compatibility options may be removed in future versions. Check the behavior of the exact HTTP client and extensions in use. [Keycloak — Outgoing HTTP requests](https://www.keycloak.org/server/outgoinghttp).

Never disable certificate verification to resolve an endpoint error after adding URL restrictions. Doing so weakens another protective layer without proving the reached target is right.

## 10. Restrict Egress to Limit Impact If a Filter Layer Is Bypassed

One model could look like:

```text
Keycloak
    ├─ approved database / LDAP / SMTP via dedicated rules
    └─ HTTP(S) through policy-enforcing egress gateway
            ├─ approved IdPs and JWKS
            └─ block out-of-scope targets
```

Design requirements should include:

- Default deny for targets outside inventoried needs.
- Block unintended access to loopback, link-local, cloud metadata, and management services.
- Narrow exceptions for legitimate private services.
- Control both IPv4 and IPv6 per actual environment.
- Restrict DNS resolvers and log required resolutions.
- Prevent direct connections bypassing the egress proxy if the proxy is the policy enforcement point.

NetworkPolicies or network-layer firewalls typically cannot inspect HTTPS paths. Opening all of Internet port `443` does not prevent SSRF to out-of-scope external hosts. Using only an HTTP CONNECT proxy also differs in TLS path-inspection capability from a managed TLS-decrypting proxy.

### Proxy Mappings Are Not Automatically an Allowlist

Keycloak supports HTTP proxy configuration for outbound requests. Check mapping order, fallback behavior, and `NO_PROXY`: unmatched or bypassed hosts may still connect directly depending on configuration. Thus "proxy configured" does not prove all HTTP requests are controlled. [Keycloak — Proxy mappings for outgoing requests](https://www.keycloak.org/server/outgoinghttp#_proxy_mappings_for_outgoing_http_requests).

Custom HTTP clients inside extensions may also behave independently. When inventorying controls, document which mechanisms actually traverse managed clients and gateways.

### Permitted DNS and Domains Still Need Lifecycle Management

If an allowlisted domain belongs to a former partner, expires, or has unmanaged subdomains, access can be misused. Tie every exception to an owner, purpose, review date, and revocation procedure.

Never widen allowlists permanently just to work around a temporary connectivity error. Distinguish DNS, TLS, routing, and policy errors so the real cause is fixed.

## 11. Timeouts and Resource Limits Protect Availability

Even permitted targets can be slow or return abnormal payloads. Configure limits for connecting, HTTP pool wait, response reads, response sizes, and retries per processing path capabilities.

Example of documented Keycloak HTTP client options:

```bash
bin/kc.sh start \
  --spi-connections-http-client--default--establish-connection-timeout-millis=3000 \
  --spi-connections-http-client--default--connection-request-timeout-millis=1000 \
  --spi-connections-http-client--default--socket-timeout-millis=5000
```

This is an illustrative snippet, not defaults or a complete anti-SSRF configuration. Socket timeout governs connection inactivity, not necessarily the total duration of the entire operation. Understand each timeout's semantics before using it to size time budgets. [Keycloak — Outgoing HTTP client configuration](https://www.keycloak.org/server/outgoinghttp).

Timeouts do not decide which URLs are allowed. They only bound part of the cost after a request is initiated. Also avoid unlimited retries when a target is policy-blocked; doing so turns a configuration error into repeated load.

For JWKS, check caching behavior and key-refresh rate limits upon encountering unknown key IDs. A valid URL config can still trigger excessive requests if every invalid token causes unbounded key re-fetches.

## 12. Verify Using Controlled Test Endpoints

Testing aims to prove paths and blocking layers, not probe real networks. Use dedicated lab realms, clients, credentials, and listeners. Never send test requests toward cloud metadata or production management services.

Preparation:

- An allowed endpoint with request logging and appropriate test responses.
- An out-of-allowlist endpoint managed by the same test team.
- An endpoint able to return a redirect to the second test endpoint.
- Logs/audits at Keycloak, DNS, and egress gateway within authorized scope.
- Ability to reset configuration so test URLs are not left behind after testing.

### Test Matrix

| Scenario | Observed outcome required |
|---|---|
| Valid URI for policy-covered client | Valid creation/update; necessary requests reach exact endpoint |
| URI with wrong scheme, host, port, or path | Rejected at the corresponding check point |
| Same bad URI via Admin API and registration | No configuration write path outside policy scope |
| Client already holding URL before policy enabled | Inventoried and remediated; not assumed retroactively converted |
| Allowed endpoint returning out-of-scope redirect | Redirect not followed or next hop blocked per design |
| Lab domain DNS changed to forbidden test network | Connection prevented at designated enforcement layer |
| Provider metadata containing out-of-scope secondary endpoint | Not invoked or request blocked |
| Slow endpoint | Finite timeout; does not exhaust HTTP pool or trigger prolonged retries |
| Other workloads / instances | Same policy enforced across all nodes |

A URL rejected upon saving is evidence of validation at that point. A request blocked by a firewall is evidence of network control. The two forms of evidence do not substitute for one another.

If Keycloak returns a JWKS parse error yet the listener log shows a request arrived, the outbound network call still happened. Evaluate SSRF using connection logs and enforcement layers, not solely error messages seen by callers.

## 13. Observability, Auditing, and Response

Changes requiring attention include edits to JWKS URIs, admin/backchannel URLs, discovery metadata, token/UserInfo endpoints, client policies, registration policies, or egress exceptions.

Record who changed what, which client/realm, field type, timestamp, and reason. Do not log client secrets, access tokens, authorization codes, or full URLs if query strings carry sensitive data. Treat URLs with embedded credentials as sensitive data and eliminate such configurations per policy.

Useful monitoring signals:

| Signal | Investigation question |
|---|---|
| Repeated URI rejections | Misconfiguration, legacy tooling, or attempts to bypass policy? |
| Egress to unregistered hosts | Is there an HTTP path missing from inventory? |
| DNS returning out-of-scope addresses | Did domain change or is connection-time validation missing? |
| Rising timeouts / pool waits | Slow target, rising cache misses, or abnormal traffic? |
| Endpoint changes right before errors | Was configuration altered or metadata swapped? |

When SSRF is suspected, restrict affected configuration sources or features, block out-of-scope destinations, and preserve evidence. Determine the HTTP method, data sent, receiving destination, and potentially exposed credentials. If a request sent client secrets or tokens to an unauthorized target, rotate/revoke affected credentials per incident response rather than merely reverting the URL.

Assess all instances and environments sharing configuration. Updating a URI once in a realm does not guarantee caches, already-fetched metadata, or in-flight tasks across every node updated immediately.

## 14. Conclusions to Avoid

| Premature conclusion | What still must be verified |
|---|---|
| "Only admins can edit it, so there is no SSRF" | Admin/tenant privilege scope and impact if account is compromised |
| "HTTPS is mandatory" | Whether the HTTPS target is within business scope and permitted networks |
| "Client policy is enabled" | Whether fields, conditions, write paths, and existing clients are covered |
| "URL is in allowlist, so DNS is safe" | Actual resolved IP at connection time and DNS-change behavior |
| "There is a WAF in front" | Whether Keycloak's own egress is separately restricted |
| "Response is not returned, so there is no impact" | Blind SSRF, side effects, and outbound data sent |
| "Proxy is configured" | Whether requests can bypass via mappings, `NO_PROXY`, or other HTTP clients |

## 15. Design Acceptance Criteria

An SSRF control design should have evidence that:

- Client, IdP, and server-side-request-triggering addresses are inventoried.
- Users permitted to edit URLs have clear privilege scope and audited changes.
- Validation checks the right fields across the right creation/update paths.
- Initial URLs, secondary metadata, redirects, and DNS have explicit policies.
- Egress reaches only needed destinations and protocols, with narrow internal exceptions.
- HTTP clients still verify TLS and enforce appropriate resource limits.
- Testing covers valid paths, rejected paths, and identified bypass routes.
- Policies are maintained when adding partners, changing DNS, upgrading Keycloak, or enabling extensions.

Preventing SSRF in Keycloak requires combining configuration permissions, URI validation, and real connection controls. When each feature can call only targets with clear purpose, a URL influenced by a client or external provider becomes much harder to turn into arbitrary access across the identity platform's network.