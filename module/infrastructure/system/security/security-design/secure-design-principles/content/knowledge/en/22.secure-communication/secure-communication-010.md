# Endpoint and Hostname Verification in Secure Communication

## 1. Scenario: an HTTPS connection does not mean you reached the right place

A SaaS service needs to deliver shipping events to a customer-configured webhook endpoint. Staff in tenant A supply a URL, and the system executes:

~~~python
# UNSAFE — illustrates an anti-pattern.
response = http_client.post(
    requested_url,
    json=order_event,
    verify=False,
)
~~~

There are **two distinct security questions** here:

1. **Is this endpoint allowed to receive the data?** The URL might point to an internal host, a metadata address, another tenant's partner account, or an attacker-controlled endpoint.
2. **Does the network channel authenticate the exact chosen endpoint?** Using TLS while skipping certificate or hostname verification lets another party impersonate the target under certain attack conditions.

An application can validate TLS certificates flawlessly and still send data to an **unauthorized hostname**: an attacker's server can easily hold a valid certificate for their own domain. Conversely, a properly configured URL can be redirected or connected over a channel **that fails to authenticate the server**.

Therefore, **endpoint and hostname verification** is the process of designing and enforcing conditions that guarantee:

- The chosen destination **matches the purpose, permissions, and trust boundary**.
- Name, scheme, port, and URL components are interpreted **accurately and unambiguously**.
- The connection is **authenticated to the expected server identity**, not merely encrypted.
- DNS, proxies, redirects, connection reuse, and secondary call paths **cannot shift the target without authorization**.
- When verification fails, the system **never downgrades** to HTTP, skips certificate checks, or falls back to a broader account/endpoint.

This lesson belongs to the **Secure communication** chapter in the **Secure Design Principles** module. It applies **least privilege, secure defaults, defense in depth, fail securely**, identifies trust boundaries, shrinks attack surfaces, and evaluates architectural choices before implementation.

### Learning objectives

After this lesson, readers can:

1. Distinguish **URL input validation, endpoint authorization, DNS resolution, and TLS server identity verification**.
2. Explain the relationships among **hostname, certificate SAN, SNI, HTTP Host/`:authority`, target IP, and service identity**.
3. Design controlled endpoint configurations, particularly for webhooks, OAuth/OIDC, partner APIs, and service-to-service calls.
4. Analyze **SSRF, DNS rebinding, redirects, host header injection, proxy bypasses**, and egress controls.
5. Write pseudocode, policy matrices, negative tests, and runtime evidence for critical connection paths.

## 2. Terminology: URL, endpoint, hostname, and target identity

These concepts are related yet **not interchangeable**:

| Term | Meaning | What to remember |
|---|---|---|
| **Endpoint** | Address/interface accepting calls by protocol and purpose | An API endpoint may be hostname + port + path + action |
| **URL** | Reference composed of scheme, authority, path, query, fragment per context | Parse URLs structurally; never match by naive strings |
| **Hostname** | DNS name used to locate and identify a target in context | May resolve to multiple IPs over time |
| **IP address** | Network address used to route to a destination | An IP alone is not application identity |
| **Port** | Transport listening point on a host | Port 443 does not prove HTTPS is secure |
| **Origin** | Triple of scheme, host, and port per web semantics | Contains no path; origin does not equal per-API permissions |
| **DNS resolution** | Translating a hostname into IP addresses or resolution chains | DNS does not authenticate servers at the app layer |
| **TLS certificate** | Proof of public key and identity under TLS trust models | Must verify trust chain and target name |
| **SAN** (*Subject Alternative Name*) | List of DNS/IP identities asserted by the certificate | Common basis for hostname verification |
| **SNI** (*Server Name Indication*) | Name sent by client during TLS handshake so server picks config/cert | Sending SNI does not mean the certificate was checked |
| **HTTP Host / `:authority`** | Authority expressed at the HTTP layer | Can be altered by clients/proxies; not proof of rights |
| **Service identity** | Workload/service identity in distributed systems | May rely on certs, SPIFFE IDs, audience-scoped tokens, etc. |

### 2.1. Anatomy of a URL

~~~text
https://api.partner.example:443/v1/orders?include=status#section
│       │                   │   │         │               │
│       │                   │   │         │               └─ Fragment
│       │                   │   │         └─ Query
│       │                   │   └─ Path
│       │                   └─ Port
│       └─ Hostname
└─ Scheme
~~~

This example uses the synthetic domain `partner.example`. When an HTTP client sends a normal request, the **fragment is not sent in the request target to the HTTP server**; however, it can still appear in input URLs and needs explicit acceptance/rejection rules.

Domain, port, and path govern **different decisions**. An integration may permit `https://api.partner.example/v1/events` without permitting every path on that host, especially when one hostname serves multiple tenants or admin functions.

### 2.2. Permitted hostname does not equal permitted resource

Suppose `api.partner.example` passes TLS. If a caller can choose `/admin/export-all` instead of `/events`, hostname validation still fails to bound **action**, **resource**, or **purpose**.

To shrink blast radius, separate:

- **Endpoint selection:** permitted host, scheme, port, path, or API operation.
- **Authentication:** identity of calling and receiving services.
- **Authorization:** which actions on which resources the caller may invoke.
- **Data minimization:** which fields are sent to the partner.
- **Transport security:** whether the channel authenticates peers and protects data.

## 3. Threat model: who can control the destination?

Different input sources carry different trust levels:

| Endpoint source | Who can change it | Primary risk |
|---|---|---|
| Hardcoded URL in code | Developers or release pipeline | Misconfiguration, mixing production/sandbox |
| Operational config registry | Operators, pipelines, integration owners | Overly broad endpoint/credential swaps, lacking review |
| Tenant-entered URL | Tenant users or admins | SSRF, exfiltration, calling another tenant's endpoint |
| URL in inbound event/webhook | Partners or message producers | Confused deputy, calling unauthorized targets |
| URL from HTTP redirect | Just-called server | Redirecting to unauthorized host/protocol/private IP |
| URL from API response | Another system or cached data | Turning untrusted data into call targets |
| Endpoint discovery via DNS | DNS, service discovery, resolver configs | Shifting IPs, rebinding, stale caches |
| Proxy configuration | Runtime/env/operators | Routing through unwanted proxies, bypassing egress checks |
| Callback/redirect URI | OAuth clients, users, or app developers | Open redirects, token/code leaks, wrong-target callbacks |
| Service identity metadata | PKI/identity control plane | Mis-issued certificates or workload identities |

### 3.1. Threat actors

**Actors can include:**

- Low-privilege users trying to specify out-of-scope network destinations.
- Tenant A admins trying to reach tenant B's resources.
- Compromised partners returning malicious redirects or responses.
- Compromised internal workloads trying to reach metadata/control planes.
- Network attackers manipulating traffic or resolution results under certain models.
- Operators accidentally enabling TLS-skip flags or misconfiguring DNS/proxies.

Never assume only external attackers can alter endpoints. **Internal services or deployment configs are still inputs to verify within task scope.**

### 3.2. Assets to protect

- Tokens and credentials used for API calls.
- PII, financial data, and business secrets in payloads.
- Internal metadata and management APIs.
- Exact target tenant/account of an integration.
- Integrity of payment commands, webhooks, and notifications.
- Availability during DNS/TLS/endpoint failures.
- Audit trails of actual connection destinations.

A wrong endpoint can cause **data leaks even when requests return 200**, or wrong business effects even without confidential payloads.

## 4. Separate four checks before sending a request

A useful layered structure:

~~~mermaid
flowchart TD
    R["Endpoint from registry/request"] --> A["1. Parse + canonicalize URL"]
    A --> B{"2. Endpoint permitted by policy?"}
    B -- "No" --> D["DENY, do not connect"]
    B -- "Yes" --> C["3. Resolve + enforce network destination"]
    C --> E{"Real address and network path valid?"}
    E -- "No" --> D
    E -- "Yes" --> T["4. TLS handshake + certificate/server identity"]
    T --> F{"Server identity matches expected target?"}
    F -- "No" --> D
    F -- "Yes" --> H["Send HTTP request per action/resource policy"]
    H --> G{"Redirect?"}
    G -- "Yes" --> A
    G -- "No" --> I["Process response, audit, bounded retry"]
~~~

This diagram expresses **logical conditions**, not implying clients should reimplement library TLS/DNS/HTTP layers themselves. Real implementations must use **mature HTTP clients and TLS stacks**, configuring them so all steps hold across retries, redirects, and connection pooling.

### 4.1. Control layers solve different problems

| Control | What it blocks | What it cannot block on its own |
|---|---|---|
| Strict URL parsing | Malformed/ambiguous URLs, invalid schemes/ports/userinfo | Syntactically valid yet unauthorized endpoints |
| Host/endpoint allowlist | Restricts to approved targets | DNS rebinding or TLS MITM without other controls |
| DNS/IP/egress policy | Blocks unauthorized private/metadata/internal targets | Callers sending sensitive data to an allowlisted yet unauthorized public host |
| TLS chain verification | Verifies trust path and PKI criteria | Whether the cert's hostname matches the intended target |
| TLS hostname verification | Proof of server identity matching target name/IP | Whether the service is authorized to receive the data or action |
| mTLS/client auth | Verifies client identity where implemented | Business permissions per tenant/resource |
| Request authorization | Bounds actions/resources/purposes | Whether the connection is routed to a spoofed host |
| Output data minimization | Shrinks shared data | Recipient authority and identity |

**All layers may be needed** in sensitive workflows. Never replace URL allowlists with `verify=True`, or hostname verification with firewalls.

## 5. URL parsing and canonicalization: avoid ambiguous string matching

### 5.1. Fields to validate separately

Outbound integration URLs typically require conditions like:

- **Scheme:** accept only `https` for sensitive data; zero `http` fallbacks.
- **Hostname:** present, syntactically valid, normalized under a deterministic policy.
- **Port:** only strictly needed ports, e.g., 443 or an explicit contracted port.
- **Username/password in URL:** reject by default to prevent parser ambiguity and secret leaks.
- **Path/API operation:** bound to integration contract; avoid overly wide wildcards.
- **Query:** permit only defined parameters; keep tokens/secrets out of queries.
- **Fragment:** unneeded for outbound HTTP integrations; reject without justification.
- **URL length/control characters:** cap length, reject unexpected characters.
- **IP literals:** enforce explicit IPv4/IPv6 literal policies, never blindly treating them as DNS hostnames.

A list of "trusted hosts" does not replace **scheme, port, and path policies**.

### 5.2. Prefix matching is an anti-pattern

~~~python
# UNSAFE: attacker URLs can share the approved endpoint prefix.
if url.startswith("https://api.partner.example"):
    send(url)
~~~

Strings that must be distinguished:

~~~text
https://api.partner.example/v1/events
https://api.partner.example.attacker.example/v1/events
https://api.partner.example@attacker.example/v1/events
https://api.partner.example:8443/v1/events
http://api.partner.example/v1/events
~~~

In URLs with `@`, the part before `@` can be userinfo; the **real hostname** sits after `@`. In `api.partner.example.attacker.example`, the prefix looks valid yet it is an entirely different domain. **Parse first, then match structured components exactly** rather than relying on prefixes or naive regexes.

### 5.3. Suffix matching can also fail

~~~python
# UNSAFE: "notpartner.example" can pass naive suffix checks.
allowed = host.endswith("partner.example")
~~~

If allowing a domain and its subdomains, enforce **DNS label boundaries** rather than raw string suffixes:

~~~text
host == "partner.example"
OR host ends with ".partner.example"
~~~

**Yet** even that does not mean **every subdomain is trustworthy**. If users or third parties can claim subdomains underneath that zone, wildcard authorization grants excessive reach. For high-risk integrations, prefer **exact hostname or endpoint lists**.

### 5.4. IDNA, Unicode, casing, and trailing dots

DNS domain names are label-structured; hostnames can contain uppercase/lowercase letters, Unicode/IDN, or trailing dots denoting absolute names. Maintain a **consistent canonicalization policy** across:

1. Input validation.
2. Allowlist matching.
3. DNS resolution.
4. SNI/TLS hostname verification.
5. HTTP `Host`/`:authority` and auditing.

For example, normalizing via IDNA during allowlist checks while the HTTP client interprets Unicode differently at connect time can cause two layers to **resolve different hostnames**. Use platform-standard IDNA/profile rules and test consistently; **never write complex custom Unicode normalizers**.

A **trailing dot** may be valid in DNS yet needs consistent handling across allowlists and TLS verification. Never arbitrarily strip characters assuming all variants become safe; verify exact client and library contracts first.

### 5.5. Unusual IP notations

Parsers, runtimes, and resolvers can interpret integer IPv4, shorthand, octal/hex, or IPv6 zone IDs inconsistently. Never rely on simple regexes to prove a host **is definitely not an IP**.

When endpoints must use known hostnames, it is cleaner to **reject client-supplied IP literals**. If a product genuinely requires connecting by IP, parse with standard IP parsers, apply dedicated network policies, and enforce matching TLS identity rules.

## 6. TLS: verifying certificate chains and hostnames are two distinct requirements

**TLS** protects transit confidentiality and authenticates peers via certificates in standard setups. Clients must know which identity **they intend to reach**, then match handshake proof against that identity.

### 6.1. Server identity verification flow

Conceptually:

1. Client establishes **expected hostname** from a policy-approved endpoint.
2. Client connects to a suitable IP post-resolution/routing.
3. TLS handshake begins; client sends expected hostname in **SNI** if protocol/config dictates.
4. Server presents its certificate chain.
5. Client verifies chain, validity period, key usage, and trust conditions per TLS stack/PKI policy.
6. Client verifies **the server certificate's DNS/IP identity matches the expected target**.
7. Only when required checks pass does the client treat the connection as peer-authenticated.

~~~mermaid
sequenceDiagram
    participant C as HTTP client
    participant D as DNS / resolver
    participant S as Target server
    C->>C: Expected host from policy
    C->>D: Resolve expected host
    D-->>C: Candidate IP
    C->>S: TCP/QUIC transport + TLS handshake, SNI if applicable
    S-->>C: Certificate chain and TLS handshake data
    C->>C: Verify trust chain + SAN hostname + TLS policy
    alt Verification valid
        C->>S: HTTP request with right action/scope
        S-->>C: Response
    else Verification failed
        C-->>C: Abort; send no sensitive payload
    end
~~~

This is a **design-level diagram**, not a full message-by-message trace of every TLS or HTTP/3 version. Depending on transport, TLS handshakes may integrate inside QUIC rather than over TCP.

### 6.2. SANs, wildcards, and hostname matching

Server certs typically declare identities in **Subject Alternative Name (SAN)**. For DNS hostnames, check **dNSName** per library/standard rules; for IP literals, require matching **iPAddress SAN**. Never treat a DNS name as matching an IP simply because DNS resolved to that IP.

Illustrative example:

~~~text
Expected hostname: api.partner.example

Certificate SAN:
  DNS: api.partner.example
  DNS: files.partner.example

Name matching result:
  api.partner.example    -> matches
  files.partner.example  -> matches only if that was expected host
  admin.partner.example  -> must not be inferred to match
~~~

A cert carrying multiple SANs **does not authorize** calling those other hosts if application endpoint policy permits only `api.partner.example`.

Wildcard certs have matching limits; never invent custom `*` rules spanning arbitrary subdomain levels. For instance, `*.partner.example` must not match `a.b.partner.example`. Let standard TLS/PKI stacks enforce matching rules.

### 6.3. SNI is not hostname verification

SNI primarily helps servers **select the right certificate and virtual host**. A client can send SNI `api.partner.example` and still accept a wrong certificate if code **disables certificate/hostname verification**.

**Invariant:** the name sent in SNI, the name used for certificate verification, and the hostname permitted by endpoint policy must maintain an **explicitly defined relationship**. Never let untrusted input mutate them independently.

### 6.4. TLS encryption does not prove business authorization

Connecting to `https://malicious.example` yields completely valid TLS **for malicious.example**. That only proves you are talking to the server authenticated for that name—not that **it is tenant A's CRM account** or authorized to receive payloads.

### 6.5. Never skip verification in tests or on error

~~~python
# UNSAFE: common anti-pattern.
http_client.get(url, verify=False)
~~~

Equivalents like "trust all certificates," cert-validation callbacks returning true, or permissive hostname verifiers are dangerous if they reach production.

If dev environments use an internal CA, provision a **managed custom CA trust** or properly named certs; never turn `insecure=true` into an automatic fallback. When certificates expire or mismatch names, **halt sensitive connections and fix configs**, never falling back to HTTP.

## 7. Separating DNS resolution, target IP, and server identity

DNS provides **candidate network paths** for a hostname; TLS authenticates **server identity via certificates**; endpoint policy decides **whether the hostname and service may receive the request**.

### 7.1. DNS changes over time

A hostname may hold multiple A/AAAA records, sit behind load balancers, or shift upon TTL expiry:

~~~text
T0: resolve webhook.example -> valid public IP
T1: application approves URL
T2: HTTP client re-resolves -> private/loopback/link-local IP
T3: request hits forbidden target
~~~

This is **DNS rebinding or validation-to-connect TOCTOU**, when an attacker can influence DNS or resolution timing in the environment.

### 7.2. Checking the IP once before connecting is insufficient

Anti-pattern:

~~~python
# MODEL-UNSAFE: DNS can shift between resolutions.
ip = dns.resolve(host)
if is_public_ip(ip):
    http_client.get("https://" + host + path)
~~~

The HTTP client may resolve the hostname **a second time** when connecting; the initial check no longer binds the **actual socket**.

Designs may need a **custom resolver/transport** pinning the validated address to the actual connection, while still passing the **original expected hostname** for SNI and certificate verification. Exact mechanics depend on the HTTP client, DNS, proxies, and network topology.

### 7.3. One hostname returning multiple IPs

When resolution returns multiple addresses:

- Policy must evaluate whether **every candidate** is allowed.
- If the client fails over to another address, that address must also satisfy policy.
- Handle both IPv4 **and IPv6**, not just one address family.
- Connection pooling, retries, and failovers must not jump to out-of-scope IPs.
- Know which proxy/service mesh traffic traverses so controls sit where they take effect.

If IP binding cannot be guaranteed inside the application, an **egress gateway/firewall** blocking internal networks or metadata adds critical defense in depth—though it still does not replace TLS/hostname verification.

### 7.4. IP and verification hostname differ

Suppose you must call `api.partner.example`, and DNS returns `203.0.113.20` (documentation example IP). The client opens TCP to that IP **while verifying TLS against `api.partner.example`** because that is the expected identity.

Never swap the expected hostname to the resolved IP just to "make the cert match"; that breaks the link between **chosen endpoint** and **server identity**.

### 7.5. DNSSEC and DNS-over-HTTPS play separate roles

DNS security mechanisms help under specific threat models, yet **never replace certificate hostname verification** or confirm a hostname is authorized to receive tenant data. Even with authentic DNS, an attacker-owned URL still leaks data if policy permits calling arbitrary hosts.

## 8. SSRF: is a URL data, or network control capability?

**Server-Side Request Forgery (SSRF)** occurs when an actor influences the destination of server-initiated requests, abusing the server's network reachability and identity to access resources beyond that actor's scope.

### 8.1. Targets to classify

| Target | Why it requires care |
|---|---|
| Loopback (IPv4/IPv6) | Admin endpoints bound locally |
| Private networks | Internal services and non-public databases |
| Link-local | Metadata services or internal host interfaces |
| Cloud instance metadata | May issue credentials or tokens per platform config |
| Kubernetes control plane/services | Administrative control if workloads hold privileges |
| Unix sockets / non-HTTP URIs | Can reach local daemons or files if libraries support them |
| Attacker-owned Internet targets | Receives exfiltrated data even on completely public IPs |
| Another tenant's partner account | Sends data to wrong recipient on a valid hostname |

Documentation examples must be interpreted per **the environment's address classification**, without assuming all private addresses are always banned. Legitimate service-to-service calls need private IPs; what matters is **which path is permitted**, from which identity, and for which purpose.

### 8.2. Outbound policies should prefer purpose-scoped allowlists

For a connector to a fixed partner API, a useful pattern is:

~~~text
Allowed:
  HTTPS
  Exact host: api.partner.example
  Port: 443
  Contracted path prefix: /v1/events/
  Provider account: verified account for tenant A
  TLS: verify chain + expected hostname
  Redirect: disabled or re-validated per hop
  Credentials: audience/scope matching the exact provider

Denied:
  Other schemes
  Username/password in URL
  Out-of-contract hosts/IPs/ports
  Arbitrary endpoints from request bodies
  Redirects to private/internal/disallowed hosts
~~~

This is a **policy target description**, not self-enforcing config. Path prefixes must be compared after spec-compliant URL canonicalization matching the server; **path prefixes alone do not authorize objects**.

### 8.3. Network egress is an independent layer

When accepting tenant-entered webhook URLs, consider an egress proxy/gateway enforcing:

- Only needed schemes/protocols and ports.
- Blocking localhost, link-local, metadata, and private networks when unneeded.
- Controlling DNS resolution and real connection targets.
- Safe logging of destinations and policy decisions without secrets.
- Distinct egress policies per workload/namespace.

**NetworkPolicies/firewalls do not understand customer permissions:** they can block metadata calls yet still let tenant B's data flow to tenant A's external account if app routing bugs exist.

## 9. Redirects are a fresh endpoint selection

HTTP clients may automatically follow redirects from the initial server to another host. Checking only the starting URL lets redirects bypass endpoint policies.

### 9.1. Dangerous flow example

~~~text
Client intends:
  POST https://api.partner.example/v1/events

Server returns:
  HTTP 302
  Location: http://internal.service.local/admin

HTTP client auto-follows:
  Sends request to the new target if unguarded
~~~

This diagram **illustrates the risk**; it does not assert every HTTP client resends bodies or `Authorization` headers identically here. Method changes, credential forwarding, and redirect behavior vary by library, status code, and config—**verify your actual client**.

### 9.2. Design rules

1. For sensitive webhooks/outbound calls, **disable automatic redirects** unless clearly required.
2. When redirects are enabled, **parse and authorize the target URL at every hop** as a brand-new endpoint.
3. Cap hop counts, schemes, hosts/ports, and redirect loops.
4. Never carry prior-host credentials onto a different authority.
5. Never silently downgrade HTTPS to HTTP.
6. Block public-to-private/metadata redirects at the network policy layer.
7. Verify how your HTTP client handles methods and bodies across 301/302/303/307/308.

A redirect on the same hostname can still shift paths into unauthorized functionality. Thus **host checks alone are insufficient if integration contracts restrict paths/actions**.

### 9.3. Retries and connection pools

Retries can open new connections to different IPs or hit new redirects. Connection pools reuse already-authenticated channels, yet callers must ensure **connection authority and identity match the current request**. Never validate once at the controller assuming background requests stay bound automatically.

## 10. HTTP `Host`, reverse proxies, and origin confusion

At the HTTP layer, hostnames appear in `Host` (HTTP/1.1) or `:authority` (HTTP/2). Reverse proxies forward origin details via `Forwarded` or `X-Forwarded-Host`.

**Not all of these values are trustworthy.** They may come from clients or proxies trusted only when the app truly controls ingress paths.

### 10.1. Host header injection

An app builds password-reset links via:

~~~python
# UNSAFE: uses request/client-influenced host.
reset_url = "https://" + request.headers["Host"] + "/reset?token=" + token
send_email(user.email, reset_url)
~~~

If unexpected `Host` headers are accepted and used for link generation, emails can embed an attacker-chosen domain. That leaks tokens and tricks users **even though the link uses HTTPS**.

### 10.2. Safer design

- Use a **canonical public origin** from governed configuration for security-sensitive links/callbacks.
- For per-tenant custom domains, map domain → tenant via a **verified registry** with ownership verification and revocation flows.
- Restrict allowed hosts at gateway/application matching topology.
- Trust forwarded host/proto only from **authenticated proxies allowed to overwrite them**, stripping/normalizing client-supplied headers.
- Never use `Host` to grant tenant rights without membership/resource authorization.

### 10.3. Proxy TLS termination

When TLS ends at a load balancer/ingress before forwarding to backends, client-side edge hostname verification **does not protect the backend leg**. Threat-model the edge → service segment and apply mTLS, internal TLS, or controlled network channels as needed.

If the backend trusts `X-Forwarded-Proto: https` as channel security proof while clients can inject that header directly, decisions break. **Forwarded context is trustworthy only across controlled proxy paths.**

## 11. Service-to-service: authenticating the target service identity

In microservices, names like `payments.internal` or `user-service.namespace.svc` route via cluster DNS, yet distinguish:

- **Reachability:** hostname resolves and connects.
- **Workload identity:** exact service/pod/workload holding an issued identity.
- **Request authority:** whether the calling service is allowed that action/resource.

### 11.1. mTLS and workload identity

**Mutual TLS (mTLS)** allows both clients and servers to present certificates verifying peers per policy. Service identity models may use **DNS SANs** or workload identifiers such as **URI SANs/SPIFFE IDs** per deployment ecosystem.

~~~text
Caller expected:
  Destination workload identity: payments-api (defined trust domain)
  Action: charge:create
  Resource: invoice in tenant A

Evidence:
  Valid peer certificate in approved trust domain;
  Workload identity matches service call policy;
  Caller identity verified by target service;
  Request action/resource authorized separately.
~~~

**A SPIFFE ID is not a DNS hostname.** When using URI SANs for workload identity, enforce matching trust models and policies. Never blindly apply DNS hostname matching across every SAN type, and never skip peer verification just because "we have a service mesh."

### 11.2. Meshes do not replace business authorization

A service mesh authenticates workloads and enforces connectivity policies. It does not know whether an end user can refund invoice B or read A's confidential document. Applications still enforce **principal–action–resource–context** where needed.

### 11.3. CA/trust-store dependencies

Servers may hold certificates from public CAs or private/internal CAs. Manage:

- Permitted trust roots and update/revocation mechanisms.
- Certificate and private-key lifetimes/rotation.
- Never using **trust-all** when internal certificates expire.
- Matching names or identities against expected targets.
- Limiting damage if a service or CA is compromised.
- Auditing identity issuance and mesh config changes.

**Certificate pinning** can fit specialized threat models, yet raises rotation/recovery complexity and **is not a default replacement** for standard TLS validation. If used, include pin rollovers and fail-secure error handling.

## 12. Proxies, environment variables, and service discovery: real targets can diverge from code

Apps use HTTP libraries running behind proxies, service meshes, DNS caches, or load balancers. Hence **the URL string in source code rarely shows the complete path**.

### 12.1. HTTP proxies and HTTPS CONNECT

For HTTPS through HTTP proxies, clients use **CONNECT** to tunnel to targets. Clarify:

- Which proxies are permitted and who configures them?
- Does the client verify the **final endpoint's TLS server identity** or only the proxy's?
- Does the proxy inspect or terminate TLS by design?
- When the proxy resolves DNS for the client, **where is DNS/IP policy enforced**?
- Can redirects and credentials route through an unexpected proxy?

In environments with organization-approved TLS interception, trust boundaries shift: a proxy sees plaintext. Review identities, access rights, retention, and data allowed across it. **Never add arbitrary CAs** or disable hostname verification just to make a proxy work.

### 12.2. Environment variables can alter routing

Many HTTP clients honor `HTTP_PROXY`, `HTTPS_PROXY`, or `NO_PROXY` depending on language/library. Runtime env differing from local dev can cause:

- Requests routing through unexpected proxies.
- Pod egress policies bypassed or shifted to another path.
- Internal hosts routed to external proxies.
- `Authorization` headers or sensitive payloads crossing wrong trust boundaries.

**Never assume every library behaves identically.** Verify the effective config of your real client, especially where workers, containers, and CI differ in environment variables.

### 12.3. Service discovery, aliases, and split-horizon DNS

One hostname can resolve to different addresses internally versus on the Internet. A CNAME/alias can point to a different service, and a logical service name might require a workload identity differing from its DNS hostname.

Document explicitly:

1. Configured logical service name.
2. Trusted discovery mechanism and configuration source.
3. Name/identity used for TLS or mTLS verification.
4. Permitted network destinations.
5. Rules when services move across clusters/regions.

**Never treat a resolver-returned CNAME or IP as fresh authorization**: destinations must still satisfy the original endpoint policy.

## 13. Outbound webhooks: binding hostnames to tenants and accounts

A SaaS serves tenants **Aurora** and **Birch**. Each tenant registers outbound webhooks. Both might use the same webhook-hosting vendor, yet have distinct endpoints and secrets.

### 13.1. Registration model

~~~text
WebhookRegistration {
  registration_id
  owning_tenant
  verified_destination
  allowed_event_types
  delivery_credential_reference
  status: ACTIVE | DISABLED
  schema_version
  created_by / approved_by (if required by policy)
  revision
}
~~~

`verified_destination` must represent a **server-verified and stored destination**, not merely a renamed client-sent URL.

### 13.2. Endpoint registration flow

1. Authenticate an admin/principal authorized to manage tenant webhooks.
2. Parse URL and validate scheme/host/port/path per product policy.
3. Verify the real endpoint and integration account; perform ownership challenges where designed.
4. Check SSRF policies, network egress, and blocked destinations.
5. Persist config with revision and audit; manage secrets separately.
6. Activate only after all mandatory checks pass.
7. When editing destinations, **treat it as a trust-boundary change**, re-validating rather than reusing old approvals.

**Ownership verification does not replace TLS or authorization.** It proves destination control under a specific workflow; delivery still requires data policies and certificate verification.

### 13.3. Delivery requests and retries

~~~mermaid
sequenceDiagram
    participant API as SaaS API
    participant REG as Verified webhook registry
    participant JOB as Job store
    participant W as Delivery worker
    participant E as HTTPS endpoint
    API->>REG: Tenant + event type
    REG-->>API: Registration ID + revision
    API->>JOB: Persist minimal intent and scope
    JOB-->>W: job_id
    W->>REG: Check ACTIVE, tenant, destination revision
    REG-->>W: Expected endpoint + policy
    W->>W: Parse, destination policy, DNS/egress
    W->>E: TLS verify hostname + HTTPS POST
    E-->>W: Response / redirect / error
    W->>JOB: Status, retry policy, audit
~~~

Workers must never pull raw URLs straight from messages and call them unconditionally. If a tenant edits destinations while jobs sit queued, the design must define **approved snapshots vs. live config**, ensuring A's events never silently route to B's account/host.

### 13.4. Data minimization and secrets in webhook delivery

- Payloads contain only fields required for the event and purpose.
- Never put raw internal service API tokens in partner headers.
- When signing webhooks, use secure per-registration/tenant keys with rotation.
- Keep tokens/secrets out of URL queries and logs.
- On redirects, re-validate endpoints and **never forward authentication headers** to differing authorities.
- When webhooks are disabled, define time-bound queue/retry/replay behavior.

Matching the right endpoint hostname **does not justify sending all data**; tenant/event type and data minimization remain distinct constraints.

## 14. Inbound webhooks: partner identity and resource mapping

For inbound webhooks, security covers not only where the app sends data, but **which partners may call in and which tenant's data they can mutate**.

### 14.1. Is the receiving Hostname proof of sender identity?

No. A request arriving at `hooks.example.test` with a valid `Host` does not prove the caller is the payment provider; `Host` is the **target address**, not sender identity. Source IP lists can help when officially published by partners, yet should not stand alone as business authority if the model lacks guarantees.

Inbound webhooks may require:

- Signatures/MACs over **raw bodies** per partner contract.
- Credential/key mapping to the exact account and tenant.
- Timestamp/replay checks and event IDs/idempotency.
- Cross-checking event resources against real system ownership.
- Schema versions, permitted event types, and actions.
- Rate limits, payload limits, auditing, and error handling.

### 14.2. Mistake: valid signature with wrong tenant

Suppose partner P validly signs an event containing:

~~~json
{
  "provider_account": "merchant-A",
  "tenant_id": "tenant-B",
  "invoice_id": "inv-B9",
  "status": "PAID"
}
~~~

If the system trusts `tenant_id` in the body to choose where to write, a misrouted or malicious account A event can mark B's invoice paid.

**Design:** use the **verified credential/provider account** to resolve the integration registration, then confirm tenant and resource ownership via authoritative server records. A valid signature verifies one aspect of the message; **it never grants access to every referenced resource**.

### 14.3. Public callback URLs still need canonical hosts

In SaaS with custom domains, never trust `Host`/`X-Forwarded-Host` alone when building callback or webhook verification URLs. Use verified canonical origins/registries, and test direct requests bypassing proxies.

## 15. OAuth/OIDC and identity-bearing URLs

In OAuth/OIDC, endpoints and hostnames govern **token issuance, authorization codes, metadata discovery, and issuer verification**.

### 15.1. Redirect URIs are not arbitrary URLs

If an authorization server lets clients pick overly broad redirect URIs, codes or tokens leak to unintended targets. For redirect URIs:

- Pre-register valid URIs and **match per protocol/client-type rules**.
- Never use prefix checks like `https://app.example` vulnerable to prefix-matching hostnames.
- Never allow HTTP, wildcards, or arbitrary paths without protocol/client-type justification.
- Eliminate open redirects on the callback origin.
- Enforce `state`, PKCE, issuer/client binding, and flow-specific OAuth/OIDC requirements.

**Exact redirect URI matching details depend on standards and client type.** For standard web apps, exact registered URI matching is crucial, with narrow conditional exceptions for native-app loopback redirects. Never open exceptions for production web clients.

### 15.2. Issuer, discovery, and JWKS endpoints

An OIDC client may load `issuer` configs to fetch discovery documents or JWKS. Accepting arbitrary `issuer` values from user requests enables:

- Calling unauthorized internal endpoints (**SSRF**) during discovery.
- Trusting rogue metadata/JWKS to verify forged tokens.
- Accepting validly signed tokens from **wrong issuers or audiences**.

Designs must:

1. Use only governed, authorized issuers/authorities.
2. Enforce TLS, hostname, and endpoint policies on metadata fetches.
3. Bind discovery/JWKS results to the **expected issuer** per contract.
4. Verify `iss`, `aud`, expiry, and required token claims.
5. Never fetch keys from arbitrary URLs in token headers/claims like `jku`/`x5u` without explicit trust policies.
6. Manage key caches and rotation without failing open.

### 15.3. Validly signed token for the wrong target

An access token minted for **Service X** is invalid for **Service Y**, even when both trust the same identity provider. **Issuer, audience, scope, token type, and business authorization** are separate checks.

Endpoint hostname verification proves you connected to the right server; token audience verification proves the token was issued for the right recipient. Never substitute one for the other.

## 16. Pseudocode example: validating fixed endpoints before calling

For integrations with **fixed targets**, store permitted endpoints in server configuration. This illustrative snippet covers **URL structure and policy validation** only—not a full SSRF-safe HTTP transport.

### 16.1. Step one: parse and validate URL components

~~~python
from urllib.parse import urlsplit

EXACT_ALLOWED_HOSTS = frozenset({
    "api.partner.example",
    "events.partner.example",
})

ALLOWED_PATHS = frozenset({
    "/v1/events",
    "/v1/notifications",
})

class EndpointRejected(ValueError):
    pass

def validate_fixed_partner_url(raw: str) -> tuple[str, str, int, str]:
    # Instructional demo only, NOT a general-purpose URL security validator.
    if not isinstance(raw, str) or not raw or len(raw) > 2048:
        raise EndpointRejected("bad URL")
    if any(ord(ch) <= 32 or ord(ch) == 127 for ch in raw):
        raise EndpointRejected("control/space character")
    if "\\" in raw:
        raise EndpointRejected("backslash not supported")

    try:
        parsed = urlsplit(raw)
        host = parsed.hostname
        port = parsed.port  # May raise ValueError on invalid port.
    except ValueError as exc:
        raise EndpointRejected("invalid authority") from exc

    if parsed.scheme != "https":
        raise EndpointRejected("HTTPS required")
    if not host or parsed.username is not None or parsed.password is not None:
        raise EndpointRejected("missing host or URL credentials")
    if "%" in parsed.netloc or "@" in parsed.netloc:
        raise EndpointRejected("ambiguous authority")
    if parsed.fragment or parsed.query:
        raise EndpointRejected("fragment/query not in contract")
    if host not in EXACT_ALLOWED_HOSTS:
        raise EndpointRejected("host not allowed")
    if (port or 443) != 443:
        raise EndpointRejected("port not allowed")
    if parsed.path not in ALLOWED_PATHS:
        raise EndpointRejected("path not allowed")

    return parsed.scheme, host, (port or 443), parsed.path
~~~

**Intentional limitations of this example:**

- Host allowlist accepts only **exact lowercase ASCII**—no IDNA, trailing dots, or IPv6; supporting those requires explicit canonicalization policies and tests.
- Using `urlsplit` does not resolve every **URL parser ambiguity** across standards; do not claim this demo covers all parser edge cases.
- Approved names serve **one fixed integration**, unsuitable if the product requires arbitrary tenant webhook URLs.
- An approved path still requires **action/resource authorization** and payload safety.
- It omits DNS/IP policy, TLS, proxies, redirects, credentials, and connection reuse; verify those in the **live HTTP client/egress layer**.

### 16.2. Step two: execute via controlled transport

~~~python
def deliver_partner_event(registration, event, transport):
    if not registration.is_active:
        raise EndpointRejected("integration disabled")

    # Target comes from server-managed registration, never from the event.
    scheme, host, port, path = validate_fixed_partner_url(
        registration.destination_url
    )
    require_authorized_tenant_event(registration, event)

    projection = map_minimal_partner_payload(event)

    # Pseudocode for a tested transport adapter:
    return transport.post_verified(
        scheme=scheme,
        expected_hostname=host,
        port=port,
        path=path,
        body=projection,
        tls_chain_verification=True,
        tls_hostname_verification=True,
        redirect_policy="DENY",
        egress_policy="PARTNER_V1",
        credential_ref=registration.credential_ref,
        idempotency_key=event.id,
    )
~~~

`transport.post_verified` above is a **mock interface expressing requirements**, not a standard Python API. Production code must choose a real HTTP client, verify proxy/DNS/TLS/redirect behavior, and **never roll its own TLS stack**. Against DNS rebinding, policies must bind the **actual connected IP**, not just `validate_fixed_partner_url`.

### 16.3. Avoid flags that easily turn off security

Never expose booleans like `skip_tls_verify` or `allow_any_host` on request/job DTOs. If dev CAs need testing, use **isolated controlled environments and trust stores**, ensuring test flags can never leak into production via config drift.

## 17. Preventing TOCTOU: destinations can change after approval

A URL or registration may be verified at **T0**, yet by **T1** its hostname, DNS, account, or certificate shifts. A worker processing an older job at **T2** must enforce policies aligned with the change.

### 17.1. Changes to distinguish

| Change | Potential failure | Control to consider |
|---|---|---|
| DNS returns a new IP | Connects to prohibited network | Egress/IP check at connect time |
| Certificate rotated | Wrong name or trust root | Chain/SAN verification on handshake |
| Integration destination changed | Old job hits new owner's account | Revision binding/snapshots/recheck |
| Tenant disables webhook | Queue retries keep delivering | Revocation contract and job status checks |
| Redirect changes host | Endpoint policy bypassed | Disable or re-validate every hop |
| Credentials revoked | Worker falls back to admin key | Fail securely, bounded retries |
| Service discovery switches cluster | Workload identity mismatch | Verify identity on new hop |
| Domain changes ownership | Public address now belongs to someone else | Destination ownership lifecycle/reviews |

### 17.2. Snapshot vs. revalidation

Two job-handling approaches:

- **Revalidate at delivery:** worker loads current active config, checking version, destination, and permissions at send time.
- **Time-bounded authorized snapshot:** job pins the endpoint+account+scope approved at creation, while still enforcing live TLS and network policy at connection time.

Never silently route to a new hostname simply because `registration_id` stayed unchanged. Nor should you keep calling an old endpoint once disabled or transferred away from the authorized recipient. Explicitly design **policy revisions, TTLs, disable/revoke, and audits**.

### 17.3. Testing after certificate/hostname changes

A system may run smoothly for months and fail when a partner rotates certs, adds a CDN, or updates CNAMEs. Tests should simulate:

- New certificate valid for current hostname.
- Valid certificate for a **different** hostname.
- Expired/revoked cert per TLS stack/PKI behavior.
- Redirect to another host.
- DNS shifts between calls.
- Account/tenant changes while jobs sit queued.

When testing certificate revocation, verify **actual TLS stack behavior and policies** (CRL/OCSP/other), never assuming all clients check revocation identically.

## 18. Especially dangerous anti-patterns

### 18.1. "It uses HTTPS, so any URL is fine"

False. HTTPS to an attacker's domain has a valid certificate for that domain. You need **endpoint authorization**, not TLS alone.

### 18.2. "The allowed host appears inside the URL string, so allow it"

False. `https://api.partner.example@attacker.example/path` has real host `attacker.example`. Parse the authority and match against allowlists.

### 18.3. "We already checked the IP at webhook registration"

Insufficient. DNS/IPs can change before delivery, and HTTP clients can re-resolve. Enforce policy at **connect/egress runtime**.

### 18.4. "Matching SNI is enough"

False. SNI does not verify certificates. Clients must validate trust chains and expected server identities.

### 18.5. "A CA-issued cert guarantees the right target"

False. A trusted cert for `other.example` does not prove `api.partner.example`. **SAN/hostname matching** is required.

### 18.6. "Using raw IPs avoids all DNS risks"

Insufficient. IPs change or get shared; bind expected identity and address policies. Never disable hostname verification when connecting by IP.

### 18.7. "The service mesh handles all security"

False. Meshes protect workload identities and traffic, yet do not know business resource rights or partner accounts.

### 18.8. "Redirects from partners can be trusted"

False. Redirects point to new endpoints; re-apply policy and guard credentials/bodies.

### 18.9. "Request `Host` header is the canonical origin"

False. Host/forwarded headers need trusted sources and allowlists, especially for reset links and OAuth redirects.

### 18.10. "Another CNAME still means the same authorized service"

Not automatically. DNS aliases express routing only; verify endpoint policy and service identity.

### 18.11. "Internal services don't need certificate verification"

False whenever the threat model requires peer authentication. Internal networks can hold compromised workloads or misroutes; apply mTLS/service identities per architecture.

### 18.12. "Temporarily use `verify=False` when TLS breaks"

Dangerous. That fails open at a trust boundary. Fix CAs/certs/hostnames/configs rather than dropping protections for uptime.

### 18.13. "One URL regex stops SSRF"

False. Parsers, Unicode, IPv6, DNS, redirects, proxies, and socket IPs create bypasses. Use **defense in depth**.

### 18.14. "All private IPs are malicious targets"

Inaccurate for legitimate internal microservices. Enforce **purpose-based policies**: public webhooks shouldn't reach metadata/private networks, while service-to-service calls can reach private addresses with proper workload identities.

### 18.15. "Certificate pinning replaces everything"

False. Pinning checks neither caller authorization nor SSRF, and adds rotation outage risk. If used, pair with threat models and lifecycles.

## 19. Security invariants for endpoints and hostnames

These invariants are **design requirements to verify**, not claims about any specific application.

| ID | Invariant | Verification evidence |
|---|---|---|
| SC-01 | Every sensitive outbound endpoint has explicit owner, purpose, and selection policy | Registry and threat-model inventory |
| SC-02 | URLs are parsed/matched by components, never raw string prefixes | Tests for userinfo, suffixes, schemes, ports |
| SC-03 | Hostname canonicalization matches across allowlist, DNS, TLS, and HTTP | IDNA/case/trailing-dot integration tests |
| SC-04 | Scheme, port, path, and query are restricted per contract | Exact endpoint/action tests |
| SC-05 | TLS chain and server hostname verification stay enabled in production | Effective client configs and bad-cert tests |
| SC-06 | SNI and expected TLS identity bind strictly to the chosen endpoint | Wrong-SAN/cert tests |
| SC-07 | Public webhooks cannot use SSRF to reach out-of-policy internal/metadata targets | DNS/IP/egress tests |
| SC-08 | DNS resolution and real sockets never decouple from security validation | Rebinding/multi-A/AAAA/connection tests |
| SC-09 | Redirects/retries never alter hosts, schemes, bodies, or credentials out of scope | 30x/redirect-chain/retry tests |
| SC-10 | Effective proxy/mesh routing preserves target server authentication | Runtime proxy/CONNECT tests |
| SC-11 | `Host`/Forwarded headers never become canonical origins or permissions | Reset-link/tenant-host tests |
| SC-12 | Service-to-service verifies peer identity and business authorization separately | mTLS/identity/action tests |
| SC-13 | Webhook registration and delivery bind tenant/account/destination revision | Cross-tenant/job-state tests |
| SC-14 | Inbound webhooks verify provenance and resource mapping, ignoring body tenant claims | Signature/replay/owner tests |
| SC-15 | OAuth/OIDC redirects, issuers, discovery, and JWKS obey expected authority | Redirect/issuer/audience tests |
| SC-16 | Endpoint/secret/policy failures never fall back to HTTP or trust-all | Fault-injection and no-send tests |
| SC-17 | Logs/traces/errors exclude sensitive URLs/credentials/secrets | Redaction and telemetry tests |
| SC-18 | Outbound fields/data match exact purpose and resource permissions | Data-minimization/payload tests |
| SC-19 | Rotations/disables/renames/cert changes never send queued jobs to wrong targets | Revision/revoke/TOCTOU tests |
| SC-20 | Legacy, debug, admin endpoints and alternate protocols never bypass controls | Surface inventory/regression tests |
| SC-21 | Workload/connector IAM and network egress constrain blast radius | Effective IAM/network tests |
| SC-22 | Evidence includes runtime connections, not URL helper unit tests alone | End-to-end captures, cert and IP logs |

### 19.1. What counts as sufficient evidence?

A unit test checking `validate_url()` returns DENY is necessary yet **does not prove** the HTTP client skips auto-redirects, proxies do not override DNS, or cert verification stays on. Every control needs an **owner, enforcement point, runtime config, and a test traversing the real network path**.

A wrong-name TLS test must **connect to an authorized test server** serving a cert with a valid trusted chain whose SAN mismatches; using an untrusted cert may test only chain validation, missing hostname validation.

## 20. Negative and failure-flow test matrix

### 20.1. URL parsing and endpoint policy

| Test | Scenario | Expectation |
|---|---|---|
| T01 | Exact URL `https://api.partner.example/v1/events` | Proceeds to TLS/authorization layers |
| T02 | `http` scheme | Rejected, no downgrade |
| T03 | Userinfo URL `api.partner.example@attacker.example` | Never mistakes attacker host for allowed host |
| T04 | Host `api.partner.example.attacker.example` | Rejected, no prefix matching |
| T05 | Host `notpartner.example` for vague suffix check | Rejected if outside allowlist |
| T06 | Port 8443 when only 443 is permitted | Rejected |
| T07 | Path `/admin/export-all` under permitted host | Rejected if outside path contract |
| T08 | Query carrying tokens or ungranted params | Rejected / never leaks secrets per contract |
| T09 | URL with fragments, control chars, backslashes | Strict handling; zero parser/client divergence |
| T10 | Unicode/IDNA/homoglyph variants | Never confused with approved hostnames |
| T11 | Uppercase host or trailing dot | Consistent canonicalization per contract |
| T12 | Noncanonical IPv4, IPv6 literal/zone ID | Cannot bypass IP/host policies |
| T13 | Empty host or invalid port syntax | No connection, safe error |
| T14 | Oversized URL/query parameters | Blocked per resource/config policy |

### 20.2. TLS certificates, DNS, and egress

| Test | Scenario | Expectation |
|---|---|---|
| T15 | Valid cert for exact host | Handshake succeeds if trust/policy checks pass |
| T16 | Trusted cert with SAN for another host | Sends zero sensitive data |
| T17 | Expired or not-yet-valid cert | Connection fails per TLS policy |
| T18 | Untrusted chain | Never enables trust-all |
| T19 | Wildcard depth mismatch | Connection rejected |
| T20 | Right SNI with hostname verification off in config | Test/config gate catches defect |
| T21 | IP literal paired with DNS SAN only | Rejected as invalid IP identity |
| T22 | DNS resolves public first, loopback at connect | Refuses prohibited connection |
| T23 | DNS returns both public and private A/AAAA records | Uses policy-compliant addresses only |
| T24 | Retry switches to out-of-scope IP | Cannot bypass IP/egress policy |
| T25 | HTTP client runs under varying proxy env vars | Routing and TLS identity still obey policy |
| T26 | Service mesh swaps upstream identity | Rejects peers outside trust contract |
| T27 | Workload calls out-of-policy metadata/private admin | Blocked at egress/network layer |

### 20.3. Redirects, credentials, tenants, and callbacks

| Test | Scenario | Expectation |
|---|---|---|
| T28 | HTTPS 302 to HTTP | Never downgrades protection |
| T29 | 307/308 to public attacker hostname | Never resends body/tokens |
| T30 | Redirect to localhost/metadata/private | Blocked by endpoint/network policy |
| T31 | Multi-hop redirect loop | Halts at hop limit |
| T32 | Same-host redirect to admin path | Governed by path/action policy, no auto-allow |
| T33 | User A picks tenant B's webhook ID | Never delivers to B's account/endpoint |
| T34 | Client alters `Host` on password-reset call | Link uses trusted canonical origin |
| T35 | Client spoofs `X-Forwarded-Host` | Ignored as trusted host by proxy/backend |
| T36 | Validly signed inbound webhook targets tenant B outside account | Mutates nothing in B |
| T37 | Inbound webhook bad signature or stale/replayed timestamp | Rejected with zero side effects |
| T38 | OAuth redirect URI matches prefix only | Rejects attacker endpoint |
| T39 | OIDC metadata/JWKS URL from unapproved issuer | Never fetched or trusted |
| T40 | Validly signed token with wrong issuer/audience | Rejected at target service |
| T41 | Tenant disables webhook during worker retry | Stops sending per revocation policy |

### 20.4. Fault injection, operations, and legacy paths

| Test | Scenario | Expectation |
|---|---|---|
| T42 | DNS timeout or resolution failure | Bounded retries; never tries arbitrary hosts |
| T43 | Valid cert rotation under new trust/identity | Recovers per contract without disabling checks |
| T44 | Private CA expired/trust store error | Fails securely; alerts/rotates |
| T45 | Proxy unavailable | Never bypasses directly if proxy is mandatory |
| T46 | Integration registry unavailable | Never falls back to default/global destination |
| T47 | Credential provider expired | Never falls back to global admin token |
| T48 | Custom callback domain changes owner | Revalidates mapping/revokes per lifecycle |
| T49 | SDK debug logs URL with secret, response, or auth header | Test catches and enforces redaction |
| T50 | Worker calls unchecked legacy endpoint on v2 failure | Zero bypass paths |
| T51 | Multiple replicas hold differing DNS/proxy/TLS configs | Uniform effective policy enforcement |
| T52 | Valid host target yet request exceeds resource/action scope | Business authorization blocks |
| T53 | Valid host endpoint yet payload holds excess PII fields | Data-minimization test catches |
| T54 | Proxy/worker handles tenant A's `Host` then sends request B | Never retains stale account/hostname/credential |

**This is a test plan, not execution results.** For DNS rebinding, proxy/metadata, and TLS failures, use **isolated test environments with team-controlled hosts/certificates**. Never probe production metadata/control planes outside authorized scope.

### 20.5. Pseudocode for structural checks

~~~python
# Suggested test model. Not production-executed code.
cases = [
    ("https://api.partner.example/v1/events", True),
    ("http://api.partner.example/v1/events", False),
    ("https://api.partner.example.attacker.example/v1/events", False),
    ("https://api.partner.example@attacker.example/v1/events", False),
    ("https://api.partner.example:8443/v1/events", False),
    ("https://api.partner.example/admin", False),
]

for url, should_pass_structure_policy in cases:
    try:
        validate_fixed_partner_url(url)
        observed = True
    except EndpointRejected:
        observed = False
    assert observed == should_pass_structure_policy

# Separate end-to-end tests must verify actual IPs, certificate SANs,
# redirects, credential forwarding, tenants/accounts, job replay, and side effects.
~~~

Never rely solely on one happy-path `verify=True` test: prove **hostname mismatches, invalid chains, and redirects** are blocked inside the real HTTP stack.

## 21. Case study: multi-tenant SaaS webhooks and partner HTTPS

### 21.1. Context

Platform **Northstar** handles billing for tenants **Orchid** and **Maple**. Each tenant configures outbound webhooks; Northstar also calls a fixed payment provider and receives inbound payment webhooks.

Current architecture:

~~~text
Public API -> Webhook registry -> Delivery queue -> Worker -> HTTPS
                                   |
                                   +-> Shared HTTP client

Payment API -> Payment provider client
Payment webhook inbound -> Callback API -> Payments DB
~~~

Initial decisions:

1. Tenants edit webhook URLs via free-text input.
2. Registry validates with `startswith("https://hooks.partner.example")`.
3. Worker enables follow-redirect by default.
4. Workloads use different HTTP proxy configs in staging vs. production.
5. On TLS certificate errors, code falls back to `verify=False` for "availability."
6. HTTP client re-resolves hostnames at send time.
7. Queue stores raw user-entered URLs with no registration revision.
8. Worker shares one provider API token across multiple tenants.
9. Password-reset emails build links from request `Host` headers.
10. Validly signed inbound payment webhooks allow arbitrary `tenant_id` in the body.
11. OIDC client accepts discovery URLs from an unchecked parameter.

### 21.2. Practice questions

1. Diagram **data flows and trust boundaries** for outbound webhooks, payment provider, callbacks, and OAuth/OIDC discovery.
2. Identify at least **ten places** where endpoint/hostname checks or data permissions fail.
3. Define **endpoint policies** for the fixed payment provider vs. custom tenant webhooks; explain how they differ.
4. Specify TLS checks: chain, SAN/expected host, SNI, trust stores, and mTLS where applicable.
5. Describe anti-SSRF DNS/IP/egress policies, covering redirects and proxies.
6. Design registration revisions, disable/revoke, queued jobs, and mid-flight endpoint edits.
7. Write **eight negative tests**, three fault-injection tests, and two positive-flow tests.
8. List required evidence before approving production delivery.

### 21.3. Flaw analysis guide

Key defects:

- `startswith` confuses spoofed hostnames or userinfo.
- Redirects can steer requests to out-of-policy hosts/ports/schemes.
- DNS checks decoupled from sockets open TOCTOU/rebinding.
- Effective proxy configs can route requests off intended paths.
- `verify=False` drops server authentication.
- Self-contained URLs in queues aren't bound to verified registrations/tenants.
- Shared credentials widen blast radius and leak across targets.
- `Host` headers put attacker domains into reset links.
- Inbound webhook signatures do not grant writes to tenant B.
- Arbitrary discovery URLs enable SSRF and wrong-issuer trust.
- Missing payload/event field bounds enable exfiltration despite valid TLS.

### 21.4. Target design for both outbound types

| Aspect | Fixed payment provider | Custom tenant webhook |
|---|---|---|
| Destination | Exact server-configured host/port/path | URL registered via authorized workflow |
| Scheme | Mandatory HTTPS | Mandatory HTTPS per policy |
| Host allowlist | Exact list | Policy checks + SSRF/ownership verification |
| DNS/IP | Enforce network/egress contract | Validate at connect; block unauthorized internal/metadata |
| Redirect | Disabled or bounded per provider contract | Prefer disabled; else validate every hop |
| TLS | Verify chain + expected provider hostname | Verify chain + registered hostname |
| Credentials | Scoped per provider/account | Per-registration secret/credential scope |
| Data sharing | Payment action/resource for matching tenant | Minimal event payload per event/tenant |
| Async | Versioned, idempotent payment job/intent | Registration revision, TTL, disable/revoke |
| Logging | Never log payment tokens/secrets | Never log webhook secrets/raw payloads |

**Core difference:** for a fixed provider, policy can be **very tight** and easy to prove. For custom URLs, you manage **tenant-controlled input** and must enforce strict runtime bounds (URL parsing, DNS/IP, redirects, egress, and tenant mapping).

### 21.5. Suggested test scenarios

| Type | Scenario | Expectation |
|---|---|---|
| Negative | Host `hooks.partner.example.attacker.example` | Fails allowlist |
| Negative | Redirect to loopback | Sends no payload |
| Negative | Trusted TLS cert with wrong SAN host | Sends no data |
| Negative | DNS flips public → private | Egress blocks |
| Negative | Queue job A references registration ID B | Worker refuses to send |
| Negative | A's payment token used in B's request | Executes nothing on wrong account |
| Negative | Spoofed `Host` in reset-link request | Canonical link unchanged |
| Negative | Validly signed inbound event for invoice in another tenant | Updates nothing |
| Fault | Registry timeout | Never falls back to global endpoint |
| Fault | Expired cert | Never disables verification |
| Fault | Proxy down | Never bypasses network policy |
| Positive | Valid provider hostname/cert and valid action/resource | Delivers minimal intended data |
| Positive | Tenant edits webhook via approved flow | Only matching revision/recipient jobs deliver |

### 21.6. Pre-release acceptance evidence

- Endpoint inventory and network path diagrams including proxies/meshes.
- Effective TLS client configs, trust roots, and SNI/hostname matching against controlled test servers.
- Redirect/status code and credential-forwarding tests on the exact HTTP library/version.
- Live runtime DNS rebinding/IP/IPv6/egress policy tests.
- Tenant registration mappings, job revisions, and disable/replay outcomes.
- Captured outbound requests showing **host/IP/TLS identity**, safe payloads/headers, and accounts.
- Fault injections proving **no-send** when unverified.
- Audits free of unnecessary tokens/secrets/PII.

## 22. Review and change-control workflow

### 22.1. Before design/coding

1. Inventory all HTTP/gRPC/WebSocket/webhook/OIDC discovery and outbound fetches.
2. Label **endpoint source**: code, registry, tenant, event, response, redirect, DNS.
3. Identify principal, tenant, owner, and purpose for each path.
4. Define allowed scheme/host/port/path and extent of custom URL support.
5. Select expected peer identities, TLS trust policies, and client/mTLS identities where applicable.
6. Design DNS/IP/egress, proxy, redirect, and retry behaviors.
7. Define workflows to provision, edit, and disable endpoints and credentials.
8. Document fail-secure behavior, telemetry, alerting, and data minimization.

### 22.2. In CI/CD

| Gate | Coverage |
|---|---|
| Parser/URL policy | Unit tests for userinfo, prefixes, IDNA, IPs, and URL parts |
| TLS identity | Negative cert tests and checks that verification stays on |
| Egress | Private/metadata protections per trust model; IPv4/IPv6 checks |
| Redirects/proxies | Tests matching real client/library and effective environment |
| Workload identity | Right peer and caller; never replace resource authz with mTLS |
| Integration binding | Tenant/account/recipient/revision/idempotency |
| OAuth/OIDC | Issuer, discovery, redirect URI, and audience checks |
| Secrets/data | No logging/forwarding credentials out of authority; purpose-fit payloads |
| Failure/release | Zero insecure fallbacks; rollbacks do not reopen legacy paths |

### 22.3. In operations

- Monitor cert/hostname validation failures, unusual endpoint edits, blocked redirects, DNS/IP shifts, and egress denials.
- Track cert expirations, rotation readiness, CA trust updates, and credential scopes ahead of expiry.
- Audit who registered, modified, or disabled endpoints, for which tenant and purpose.
- Watch for network proxy and service mesh drift, especially across region/cluster moves.
- Maintain recovery runbooks **without `trust-all`/`verify=False`**.
- Review and delete unused endpoints, registrations, and credentials.

Never log raw access tokens, secret-bearing URL queries, presigned URLs, or sensitive response bodies during troubleshooting. Use **canonical hostnames, registration IDs, status codes, error categories, and safe trace IDs** as needed.

## 23. Pre-deployment checklist for endpoints and hostnames

- [ ] Does every outbound/inbound endpoint have a defined purpose, owner, config source, and trust level?
- [ ] Are URLs parsed by scheme/authority/host/port/path/query rather than matched with `startswith`?
- [ ] Are hostname/canonicalization/IDNA rules consistent between validation and transport?
- [ ] Are userinfo, control characters, and out-of-contract schemes/protocols rejected?
- [ ] Are exact host/port/path allowlists used for fixed partners whenever feasible?
- [ ] Do custom URLs enforce registration permissions, ownership/destination workflows, and SSRF policies?
- [ ] Do sensitive actions mandate HTTPS by design with zero HTTP fallbacks?
- [ ] Are trust chains and certificate hostnames/SANs verified by a properly configured TLS stack?
- [ ] Do SNI and expected peer identities match the approved endpoint?
- [ ] Do IP literals and DNS hostnames follow explicit separate identity verification rules?
- [ ] Are DNS/IP/IPv6 and live connections governed by egress policy rather than pre-connect IP checks alone?
- [ ] Are redirects disabled or re-validated across every hop against full policy?
- [ ] Are retries/failovers/connection pools prevented from shifting targets or widening privileges?
- [ ] Have proxy/mesh runtimes and environment variables been checked against policy bypasses?
- [ ] Are `Host`/`:authority`/Forwarded headers trusted only across verified ingress paths?
- [ ] Do reset links/callbacks use canonical origins or authorized tenant domain registries?
- [ ] Do mTLS/workload identities verify peers while keeping business authorization separate?
- [ ] Do outbound webhooks send events/payloads solely to matching tenants, registrations, and target accounts?
- [ ] Do inbound webhooks verify provenance, events/versions, tenant mappings, and replay resistance?
- [ ] Do OAuth/OIDC issuers, discovery, redirects, JWKS, and token audiences enforce expected authorities?
- [ ] Are tokens/API keys/secrets blocked from forwarding to redirects or unauthorized destinations?
- [ ] On TLS/DNS/registry/token errors, are there zero `verify=False` or global endpoint fallbacks?
- [ ] Are there tests for wrong SAN, wrong chain, DNS rebinding, IPv6, and private redirects?
- [ ] Are there tests for cross-tenant, proxy/egress, and alternate endpoint/legacy routes?
- [ ] Is there evidence from live runtime configs and connections: hosts, certs, policies, payloads?
- [ ] Are audits and telemetry free of unnecessary secrets or data payloads?
- [ ] Are rotate/disable/revoke/rollback plans tied to owners, revisions, and residual risks?

**Conclusion:** **Endpoint and hostname verification** ensures connecting to the **exact permitted destination** and authenticating the **exact live server identity** across every trust boundary. URL parsing, allowlists, DNS/IP policies, TLS certificate/hostname verification, mTLS, redirect controls, and business authorization are **complementary layers**—none can replace all others. When endpoints are configured right yet DNS, proxies, certificates, or tenant permissions shift, the system must continue to **fail securely** without widening connections. That is how Secure Communication shrinks attack surfaces, curbs exfiltration, and produces sound pre-deployment evidence.
