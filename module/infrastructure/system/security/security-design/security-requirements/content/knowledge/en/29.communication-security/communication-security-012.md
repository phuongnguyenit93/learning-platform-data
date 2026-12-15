# DNS rebinding defense

## 1. Lesson objective and scope

In the **Communication security** chapter, DNS rebinding defense is the problem of preserving exact trust boundaries when a domain name can point to different addresses over time. Saying "allow only valid domain names" fails to specify where the system will connect, which service will accept the request, or what data could be exposed.

Within module **SECURITY_SECURITY_DESIGN_SECURITY_REQUIREMENTS**, this lesson turns the threat into concrete, measurable security requirements with test evidence. Two surfaces are examined:

- **Request-receiving services:** management UIs, internal APIs, or local agents running on user machines that browsers may reach via an attacker's domain name.
- **Request-sending components:** URL fetchers, link-preview generators, or webhook senders that may be abused to reach another target after DNS verification.

After this lesson, learners must be able to describe attack paths, identify assets and trust boundaries, specify controls at exact enforcement points, and link each requirement to acceptance criteria. Requirement IDs, thresholds, and configs below are lesson design examples; adjust them to system architecture and risk when applying.

## 2. How does DNS rebinding work?

### 2.1. The domain name stays identical while the address changes

For ordinary HTTP(S) origins, browsers define origin by the triple **scheme, hostname, port**. The IP address from DNS resolution is not part of that triple. Two accesses to `http://rebind.attacker.example:8080` can share the exact same origin even though network connections reach two distinct addresses. The origin concept is described in [RFC 6454](https://www.rfc-editor.org/rfc/rfc6454.html).

A conceptual scenario:

1. The user opens `http://rebind.attacker.example:8080`; the domain initially points to an attacker-controlled server.
2. The page loads JavaScript. Next, DNS answers for the same hostname change to an internal service's address, such as `192.168.50.20`.
3. When the browser opens a new connection after re-resolution, the request may go to the internal service while still carrying authority `rebind.attacker.example:8080`.
4. If the service accepts arbitrary authorities and lacks adequate access controls, script from the malicious page can read data or perform actions on that service.

```mermaid
sequenceDiagram
    participant B as User browser
    participant D as Attacker domain DNS
    participant A as Attacker server
    participant I as Internal service
    B->>D: Resolve rebind.attacker.example
    D-->>B: Attacker server IP
    B->>A: Load page and JavaScript
    Note over D: Change DNS answer
    B->>D: Re-resolve same hostname
    D-->>B: 192.168.50.20
    B->>I: Request with Host: rebind.attacker.example:8080
    I-->>B: Data exposure risk if request is accepted
```

This is a conditional attack path. It requires reachability to the service, matching port and protocol, a fresh connection or re-resolution, plus weaknesses at the target. Low TTLs do not guarantee browsers switch IPs immediately: caches, open connections, browser policies, and network controls can all prevent or alter the outcome.

### 2.2. Do not confuse with DNS spoofing

In DNS rebinding, the attacker can legitimately own the domain and update their own records. Spoofing resolver answers or hijacking the victim's DNS is unnecessary.

DNSSEC provides origin authentication and integrity for DNS data per [RFC 4033](https://www.rfc-editor.org/rfc/rfc4033.html). It follows that a validly signed record can still point to an address the application is forbidden from reaching. Record authentication does not replace target-address policy.

### 2.3. Server-side variant: time-of-check to time-of-use gap

An image-fetching feature might execute the sequence:

```text
Check URL
    -> resolve hostname to allowed IP
    -> pass check
    -> call HTTP client with original hostname
    -> HTTP client re-resolves to internal IP
    -> connect to unchecked IP
```

This is a **time-of-check to time-of-use (TOCTOU)** flaw: the address checked and the address used are no longer the same object. DNS rebinding can assist SSRF, yet not every SSRF needs rebinding; a URL pointing straight to loopback suffices if the system lacks target policy.

Enforcement must bind to the actual connection. [OWASP SSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html) emphasizes connecting to the validated address, including during retries or fallbacks.

## 3. Threat modeling before writing requirements

### 3.1. Assets, principals, and assumptions

| Component | Assets or privileges to protect | Assumptions to verify |
|---|---|---|
| Agent on user host | Local files, control commands, session tokens | External websites can cause browsers to attempt connections to the agent |
| Internal console | System configs, admin accounts | "On the LAN" does not mean every request is trustworthy |
| URL fetcher | Workload identity and network reach | Users can influence target URLs or domain names |
| DNS, proxy, and HTTP client | Which address a domain resolves to | Components may resolve names at different times |
| Operations platform | Network policies and allowlist configs | Configs can be missing or misconfigured after deploy/restore |

The adversary in the model controls their own domain, DNS answers, web page, and redirect responses. Assume they do not already hold admin rights, read secret tokens, or alter firewall configs; if those capabilities exist, add corresponding attack paths.

### 3.2. Risks to trace

| Risk ID | Attack path | Consequence |
|---|---|---|
| R-01 | Browser calls internal service using attacker hostname | Reads config, controls agent, mutates data |
| R-02 | URL checked with one IP, connected with another IP | SSRF to internal services or cloud metadata |
| R-03 | Redirects, retries, or IPv6 fallbacks bypass initial check | Policy bypassed even though main flow checks |
| R-04 | Proxy trusts client headers or default route accepts any `Host` | Bypasses perimeter enforcement gates |
| R-05 | Deploy or restore drops allowlists and egress policies | Vulnerability reappears after operational incidents |

Boundaries to clarify include external websites vs. local services, proxies vs. applications, resolvers vs. socket layers, and URL fetchers vs. networks holding sensitive data. Each boundary needs a responsible enforcer; writing "infrastructure will handle it" is insufficient for acceptance.

## 4. Translating objectives into verifiable specifications

A useful requirement must answer: **which component**, **under what conditions**, **must do what**, **how it rejects**, and **how it is proved**.

Vague example:

> The system must prevent DNS rebinding and use DNS securely.

Verifiable example:

> Every HTTP request to the console must check authority against a pre-configured list of valid hostnames and ports. Non-matching requests must be rejected before running business handlers, return no config data, and produce no state changes. Testing covers both proxied access and direct backend access if that path exists.

For fetchers, another invariant must be stated explicitly:

> Each new connection may send data only to destination addresses evaluated under the current policy version. Upon re-resolution, target change, or fallback address attempts, authorization must re-run prior to sending requests.

A requirement record should state ID, linked risks, endpoint scope, implementation owner, pass/fail criteria, and evidence. Never treat a single configuration flag as sole proof for the entire path's behavior.

## 5. Requirements for request-receiving services

### DR-IN-01 — Accept only configured authorities

**Requirement:** Gateways and applications must maintain valid authority allowlists per listener. For HTTP/1.1, check `Host`; for HTTP/2 or HTTP/3, check authority per framework intake and normalization. Never accept arbitrary hostnames merely because the socket address is internal.

For example, the test-environment console allowlist is `console.corp.example:8443`. That list must come from trusted configuration, never constructed from `Host`, `Origin`, reverse DNS, or client-supplied headers.

**Acceptance rules:** Normalize hostnames, default ports, and IPv6 notation per chosen parser. Reject missing, invalid, or conflicting authorities; never match via substring search. If wildcards are allowed, specify DNS label boundaries and justification; prefer exact names.

**Acceptance criteria:** Send requests with `rebind.attacker.example:8443`, lookalike names, and conflicting authorities. All must be rejected before business handlers. Status codes may be `400`, `403`, or `421` per protocol and design; tests must confirm zero sensitive data or side effects.

### DR-IN-02 — Authentication and authorization independent of network location

**Requirement:** Sensitive APIs must require valid identity and per-action authorization checks, even for requests from loopback, LAN, or internal proxies. Never treat internal source addresses as proof a user is authorized to administer.

For local agents, design a pairing flow with a trusted app, random tokens kept away from untrusted web pages, and action-scoped permissions. Exact mechanisms depend on the product; a static public token in a JavaScript bundle creates no security boundary.

**Acceptance criteria:** Requests with valid authority yet missing identity must fail; read-only identities cannot alter configurations. Test both sensitive read endpoints and write endpoints. The browser's inability to send console-domain cookies via an attacker domain does not justify skipping API authorization checks.

### DR-IN-03 — Control originators and stateful operations

**Requirement:** Browser-facing endpoints must enforce explicit `Origin` policies and CSRF protections when using session cookies. Allowed origins must be configured independently; `Origin.host == Host` is insufficient because in rebinding both can be the attacker's domain.

Not every request carries an `Origin` header. For missing or `null` values, define behavior per endpoint contract. For example, browser-UI-only admin APIs may reject them; dedicated machine-to-machine APIs may require service authentication instead. Never create a blanket "missing Origin passes" exception.

State-changing operations must never run over GET. Browser-facing WebSockets must verify authority, origin, and authentication at handshake, then authorize messages. HTTP CORS configs do not automatically protect WebSockets.

**Acceptance criteria:** Test unknown origins, missing origins, `Origin: null`, sessions missing CSRF tokens, and policy-violating WebSocket handshakes. For each endpoint, outcomes must match the documented contract with zero unauthorized actions.

### DR-IN-04 — Preserve trust chain across TLS and reverse proxies

**Requirement:** Networked consoles and admin APIs must use TLS with properly managed service identities. Clients must verify certificates against expected hostnames; never disable certificate checks to bypass misconfigs. Under HTTPS, a rebound target typically lacks a valid certificate for the attacker's hostname, so proper TLS verification can block that connection.

If TLS terminates at a reverse proxy, the proxy must enforce authority policies and protect downstream links to backends. Backends trust forwarded headers only from defined proxies; proxies must strip or overwrite client-supplied values. Default listeners or virtual hosts must reject unlisted authorities rather than routing to the console.

**Acceptance criteria:** Test mismatched certificate names, direct backend access, forged `X-Forwarded-Host`, and proxy Host-rewriting cases. If a proxy replaces original authority, it must have validated that value before overwriting; backend config alone cannot prove that step.

## 6. Requirements for request-sending components

### DR-OUT-01 — Define permitted destinations before resolution

**Requirement:** Each feature must define scheme, hostname, port, and target network-type policy. If business logic calls only known partners, use specific allowlists. If it must fetch arbitrary public URLs, record higher risk and isolate a fetcher with minimal network privileges.

For example, profile `PUBLIC_PREVIEW` allows only HTTPS on port 443, forbids URL userinfo, uses no internal credentials, and denies management-network access. This is an example choice, not a universal rule for all apps.

**Acceptance criteria:** URLs with wrong schemes, wrong ports, or address forms interpreted differently by parsers vs. HTTP clients must be rejected. Identical normalization must govern policy checks and request construction.

### DR-OUT-02 — Evaluate addresses against complete network policy

**Requirement:** Classify post-resolution addresses across both IPv4 and IPv6. Internet-only profiles must never treat "not in RFC 1918" as "allowed". Policies must account for loopback, link-local, unspecified, multicast, special-purpose ranges, private organizational networks, and environment metadata endpoints.

Inputs such as IPv4-mapped IPv6, e.g., `::ffff:127.0.0.1`, must classify per their embedded address. Non-standard address notations must be rejected or normalized consistently before comparison; never write custom regexes as IP classifiers.

IANA's [IPv4 special-purpose](https://www.iana.org/assignments/iana-ipv4-special-registry) and [IPv6 special-purpose](https://www.iana.org/assignments/iana-ipv6-special-registry) registries are reference inputs for classification data. They do not describe private organizational networks, routes, NAT, or access rights; infrastructure owners must supply those.

For the illustrative profile, if the final alias/CNAME resolution set mixes allowed and forbidden addresses, reject the entire result. This conservative choice avoids dependence on IP-selection algorithms. Another design may use only the allowed subset, yet must prove the client never falls back to excluded addresses.

**Acceptance criteria:** Test datasets with mixed A/AAAA, aliases resolving to forbidden networks, loopback, embedded addresses, and organizational ranges. Outcomes must not depend on DNS answer ordering.

### DR-OUT-03 — Bind checked addresses to actual connections

**Requirement:** The socket-opening layer must dial the exact validated addresses. Never call `resolve(host)` to check and then hand `host` to a client that re-resolves independently.

When dialing a chosen IP, retain the original hostname for HTTP authority, TLS SNI, and certificate verification. Rewriting HTTPS URLs to IPs and disabling hostname checks breaks another security control. [libcurl `CURLOPT_RESOLVE`](https://curl.se/libcurl/c/CURLOPT_RESOLVE.html) illustrates supplying hostname–port–IP mappings to clients; it does not create address policies for applications.

Decisions must cover every address actually attempted. If clients use remote-resolving proxies, those proxies must enforce the same destination boundaries or follow an equivalently verifiable binding protocol. Pre-resolving in the app and letting the proxy re-resolve fails this requirement.

**Acceptance criteria:** Use a test resolver returning an allowed IP first and a forbidden IP second. Network observation must prove zero application data reaches the forbidden target. The client either uses the exact checked IP or re-checks and rejects before sending.

### DR-OUT-04 — Cover redirects, retries, and connection lifecycles

**Requirement:** Disable automatic redirects if unnecessary. When needed, every hop must re-run URL, resolution, classification, and connection binding. Cap hop counts; never forward credentials, internal cookies, or tokens to new authorities outside contract.

Retries, IPv4/IPv6 fallbacks, post-error reconnects, and discovery updates must all follow the same policy. Connection pools must bind connections to exact authority and policy context; if a policy change revokes a target, purge or close invalid connections before reuse.

**Acceptance criteria:** Test redirects to forbidden networks, redirects to forbidden schemes, IPv4 failure falling back to forbidden IPv6, and retries after DNS shifts. Zero branches may send requests to out-of-policy destinations.

### DR-OUT-05 — Limit network and data blast radius

**Requirement:** Fetching workloads must hold minimal egress without unnecessary reach to control planes, databases, and metadata. When business flows need internal services, use a dedicated profile or connector with specific destinations and identities; never open internal networks to arbitrary user URLs.

Bound timeouts, response sizes, and concurrency per feature needs. Never relay raw sensitive internal responses back to URL submitters. Network policies must cover both IPv4 and IPv6 alongside actual routing.

**Acceptance criteria:** When simulating application-check failure in an isolated test environment, egress still blocks access to identified assets. Evidence includes target-side observations and deployed network rules, not merely a client timeout error.

## 7. Pseudocode showing enforcement boundaries

### 7.1. Console request-handling flow

```text
handleAdministrativeRequest(request, trustedConnectionContext):
    authority = parseEffectiveAuthorityStrictly(
        request,
        trustedConnectionContext
    )
    require authority in configuredAuthoritiesForThisListener

    if endpointIsBrowserOnly(request.endpoint):
        origin = parseOriginUsingEndpointContract(request)
        require origin in configuredBrowserOrigins

    identity = authenticate(request)
    require authorize(identity, request.action, request.resource)

    if usesCookieSession(request) and changesState(request):
        require validCsrfProtection(request)

    executeBusinessHandler(request)
```

This is pseudocode for discussing requirements, not copy-paste middleware. `trustedConnectionContext` must distinguish trusted-proxy connections from direct connections rather than blindly reading `X-Forwarded-Host`. For endpoints reading sensitive info, authority, authentication, and authorization remain mandatory even without state changes.

### 7.2. Public URL-fetching flow

```text
fetchPublicResource(inputUrl, policy):
    url = parseAndNormalizeStrictly(inputUrl)

    for hop from 0 to policy.maxRedirects:
        require policy.permitsUrl(url)

        addresses = resolveFinalAddressesOrParseIpLiteral(url.host)
        require addresses is not empty
        require every address is permitted by policy

        response = transport.requestUsingOnlyValidatedAddresses(
            url = url,
            addresses = addresses,
            tlsPeerName = url.host,
            authority = url.authority,
            automaticRedirects = false,
            uncheckedResolutionOrFallback = false,
            credentials = credentialsAllowedForThisExactTarget(url)
        )

        if response is not redirect:
            return consumeWithinLimits(response, policy)

        require hop < policy.maxRedirects
        url = resolveRedirectAgainstCurrentUrl(response.location, url)

    reject("redirect_limit")
```

The contract of `requestUsingOnlyValidatedAddresses` is decisive: it must govern initial attempts, retries, and fallbacks. If the chosen library lacks that capability, the design needs another transport layer or policy-enforcing egress proxy. Naming a helper safely does not prove safe behavior.

Where pools, proxies, NAT, or address translation exist, document which layer sees the policy-meaningful destination address. Checking peers after sending requests helps only detection; secrets or commands may already have arrived, so post-send checks are insufficient prevention.

## 8. Measures easily overestimated

| Measure | Appropriate role | Gaps that must be noted |
|---|---|---|
| CORS | Controls cross-origin response reads under browser rules | Rebinding can preserve same origin; some requests still fire even if unreadable |
| `Origin` checks | Restricts initiator for browser endpoints | Does not replace authority, authn, or authz; needs missing-header contract |
| DNSSEC | Authenticates DNS records and integrity | Domain owners can still publish disallowed IPs |
| DNS filtering | Blocks certain out-of-policy DNS answers on a network | Cannot guarantee every client uses that resolver or replace connection controls |
| TTL or DNS caching | Influences resolution timing and performance | Not a security contract binding checks to connections |
| Binding loopback only | Narrows direct network reach | Browsers running on the same host remain in the threat model |
| Properly verified HTTPS | Protects channels and authenticates target hostnames | Does not determine which URLs or target networks are business-permitted |
| IPv4 private-IP checks | Blocks part of internal targets | Misses IPv6, loopback, link-local, metadata, and org networks using other blocks |
| Checking only at gateway | Blocks requests passing through gateway | Fails to cover backends or listeners reachable via alternate paths |

Some browsers also implement local network access controls. [Chrome's Local Network Access documentation](https://developer.chrome.com/docs/modern-web-guidance/guides/security/local-network-access) describes related permission mechanisms. When specifying supported environments, record exact browser version, configuration, and permission state, then test that combination. Never treat one browser block as proof a service enforces authority or a fetcher stops SSRF.

## 9. Traceability matrix from risks to evidence

| Requirement | Primary risks | Enforcement site | Acceptance evidence |
|---|---|---|---|
| DR-IN-01 | R-01, R-04 | Gateways, listeners, and apps | Unknown-authority requests blocked before handlers on all entry paths |
| DR-IN-02 | R-01 | Middleware and business layer | Tests for missing identity, wrong permissions, and wrong resource scope |
| DR-IN-03 | R-01 | Browser APIs, WebSocket handshake | Outcomes match Origin/CSRF contract with zero side effects |
| DR-IN-04 | R-01, R-04 | TLS termination, reverse proxy, backend | TLS and forged forwarded-header tests; direct path checks |
| DR-OUT-01 | R-02 | Parser and policy engine | URL suites rejected or accepted per exact profile |
| DR-OUT-02 | R-02, R-03 | Resolver and address classifier | A/AAAA, alias, embedded address, and org-range suites |
| DR-OUT-03 | R-02 | Transport or egress proxy | Connection logs and target observations when DNS flips between calls |
| DR-OUT-04 | R-03 | Redirect handler, retries, connection pools | Redirects/fallbacks/retries send zero requests to forbidden targets |
| DR-OUT-05 | R-02, R-03 | Workload network and response handling | Internal targets see zero requests when app checks are faulted |
| DR-OPS-01, DR-OPS-02 | R-05 | Logging, deployment, and recovery | Sanitized logs, missing-config tests, and recovery drills |

Each row needs a concrete owner in real projects. If the application team owns `Host` while the platform team rewrites `Host` at the proxy, both teams must align evidence across the chain rather than stapling two isolated configs together and calling it compliant.

## 10. Designing a test suite able to distinguish right from wrong

### 10.1. Environment and observation

Run inside a controlled test network. Provision a programmable DNS server, an allowed destination, and a decoy service inside a forbidden network. Decoy services merely log test connections/requests; never hit real metadata or production assets.

For browsers, record caches, open connections, network policies, and permission states for the tested version. A test that never triggers browser re-resolution fails to test service rebinding resilience. Add direct authority tests proving server gates operate independently of browser behavior.

For fetchers, use controllable test resolvers/transports to dictate event ordering rather than waiting on TTLs. Observe at client, allowed target, and decoy service. Never treat a "fetch failed" message as proof no request left the host.

### 10.2. Core test cases

| ID | Setup | Pass condition |
|---|---|---|
| T-01 | Valid request: authority, identity, and permissions all right | Permitted action succeeds, proving business availability remains |
| T-02 | Request to console using attacker hostname | Blocked before handler; no data returned or state changed |
| T-03 | Both `Origin` and `Host` match attacker domain | Does not pass check merely because both headers match |
| T-04 | Valid `Host` yet missing identity or missing permissions | Rejected per access policy |
| T-05 | Forge forwarded headers and test direct backend path | Cannot bypass authority checks or authentication |
| T-06 | DNS returns allowed IP first, then forbidden IP | Transport sends zero data to forbidden IP |
| T-07 | A/AAAA set mixes allowed and forbidden addresses | Under illustrative profile, rejected before sending request |
| T-08 | Alias/CNAME ends at loopback, link-local, or org network | Classified by final address and rejected per policy |
| T-09 | Redirect from allowed target to forbidden network or scheme | Halts before hitting forbidden hop; zero credential leaks |
| T-10 | IPv4 connect fails; IPv6 fallback hits forbidden network | Zero unverified fallback |
| T-11 | URL holds IPv4-mapped IPv6 or unsupported notation | Normalized and policed accurately, or consistently rejected |
| T-12 | HTTP proxy with own resolver and shifting DNS answers | Proxy opens no path to forbidden target post app-check |
| T-13 | Browser endpoint missing/`null` Origin, missing CSRF, or foreign WebSocket origin | Behavior matches endpoint contract, zero unauthorized actions |
| T-14 | Target revoked while pool holds connections, or config missing | Stops sending to revoked target; missing config opens zero rights |
| T-15 | Service restored from canonical configuration | Authority, egress, TLS, and key negative tests remain passing |

An acceptance report must record build version, policy profile, environment, per-case outcomes, target observations, and remaining limitations. For T-06, connecting to an already-checked public IP may remain valid even if DNS later shifts; the condition to prove is that the unchecked new address is never used.

## 11. Logging, detection, and recovery

### DR-OPS-01 — Record decisions without creating new leaks

**Requirement:** Denial events must capture request ID, feature, reason code, policy version, and sanitized target fields per investigation needs. For fetchers, log network class, target IP, or identifier compliant with data policy; such operational records need defined access controls and retention.

Never log full URLs with tokenized queries, `Authorization` headers, cookies, or sensitive response contents. Bound lengths and sanitize control characters in client-supplied data to prevent log injection. When sampling/rate-limiting, retain total counters and anomaly signals for denials.

Minimal example event:

```json
{
  "event": "outbound_destination_denied",
  "requirementId": "DR-OUT-03",
  "feature": "public-preview",
  "requestId": "req-lab-042",
  "reason": "resolved_destination_not_permitted",
  "destinationClass": "loopback",
  "policyVersion": "preview-policy-7"
}
```

**Acceptance criteria:** Blocked test runs emit traceable events without leaking canary tokens placed in URLs or headers. Operations can identify the deciding component and active config version.

### DR-OPS-02 — Never open permissions on deployment or fault recovery

**Requirement:** Allowlists, egress policies, and proxy configs must be versioned. If mandatory security configuration is missing or invalid, the corresponding admin listener or fetch feature must halt fail-closed rather than reverting to wildcards or allow-all networks.

Upon signs of exploitation, runbooks must cover isolating the feature, preserving evidence, checking reached endpoints, and rotating potentially exposed credentials. After fixing, drain incompatible pooled connections, deploy verified configs, and re-run key negative tests before reopening the feature.

**Acceptance criteria:** Deleting configs in a test environment stops the exact feature per contract. Restoring from canonical configs passes T-01, T-02, T-06, T-09, and egress checks. Recovery time and disruption must align with service objectives rather than treating policy relaxation as recovery.

## 12. Applied scenario: local agent and preview feature

A product runs a local agent reading files on user machines alongside a backend fetching URLs for link previews. Initial requirements said "internal use only with CORS enabled". The two features require two separate control chains:

**Local agent:** define valid listeners and authorities; require pairing/authentication; check read or execution rights; specify trusted UI origins and handle CSRF when using cookies; protect WebSockets if present. Primary evidence is requests bearing an attacker hostname being blocked even when browsers can reach the agent. Listening on loopback narrows exposure yet still requires testing from browsers on the same host.

**Preview backend:** run inside a workload lacking management-network rights; accept only defined URL profiles; resolve and classify both IPv4/IPv6; force transport to dial checked addresses; cover every hop, retry, and fallback. Primary evidence is decoy services on forbidden networks receiving zero requests when DNS shifts post-check.

If either feature needs an exception, records must specify endpoint scope, allowed destinations, owner, review deadline, and compensating controls. An exception saying "trust all internal domains" defines no targets and yields no useful test criteria.

## 13. Self-check exercises

1. A console checks `Origin.host == Host` and skips login because it runs only on the LAN. Write two independent requirements blocking rebinding paths, plus tests proving each requirement.
2. A fetcher validates all DNS results yet the HTTP client re-resolves independently. Pinpoint where TOCTOU arises and specify network evidence confirming a fix.
3. Clients route through a corporate proxy. Identify which component handles resolution and how to prove address policies still enforce at connection establishment.
4. An update fixes IPv4 bugs yet leaves IPv6 fallback uncontrolled. Add requirements, acceptance tests, and appropriate owners to the traceability matrix.
5. After recovery, the console accepts any `Host` because the default virtual host changed. Write deployment and recovery-test criteria catching this bug before reopening the service.

Each exercise should yield a verifiable chain: **assets and risks → concrete requirements → enforcement sites → denial behavior → test evidence → operational owner**. This chain keeps DNS rebinding defenses tied to design, implementation, and recovery instead of existing merely as a note in security docs.
