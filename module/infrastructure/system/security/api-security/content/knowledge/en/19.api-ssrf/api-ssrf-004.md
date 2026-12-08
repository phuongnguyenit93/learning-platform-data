# Blocking Loopback, Link-Local, and Metadata Services

## 1. Why Must These Addresses Be Blocked?

Server-side request forgery (SSRF) occurs when an API accepts a URL or network target controlled by the caller and the server connects to it itself. Server-originated requests typically have broader network access than a user's browser: they can see loopback, private networks, internal services, control planes, or cloud credential endpoints.

An endpoint that fetches images, imports data, previews URLs, tests webhooks, or retrieves content from a user-provided address can become an entry point into internal networks. If an attacker makes the server access:

- **Loopback:** services listening only on 127.0.0.1 or ::1, such as admin consoles, debug endpoints, or local agents.
- **Link-local:** addresses meaningful only on the local network link, including infrastructure endpoints commonly used to serve metadata.
- **Metadata service:** services providing instance info, configuration, and temporary credentials to workloads.
- **Private or internal networks:** database proxies, Kubernetes APIs, service meshes, caches, dashboards, control planes, or other services.

Consequences can include reading credentials, stealing workload tokens, accessing internal data, invoking administrative actions, probing services, or using the server as a network pivot point. Blocking only the string localhost or the address 169.254.169.254 is insufficient: the same target can be represented via IPv6, numeric addresses, hostnames, CNAMEs, redirects, or DNS rebinding.

The rule is to **validate the actual IP address the connection will use**, after parsing the URL and resolving DNS, and ensure the HTTP client connects to that exact validated address. Every redirect and every new connection must pass through the same policy. Network egress controls remain an independent defense layer outside the application.

## 2. Identifying the SSRF Surface in APIs

SSRF does not appear only on endpoints named fetchUrl. Find every flow that causes the backend to create outbound connections based on user input or user-influenced data:

| Feature | Controllable Input | Assets at Risk |
|---|---|---|
| Import from URL | Source URL, redirects | Internal websites, metadata, file services |
| Link preview / unfurl | URL in posts or chat | Loopback, admin UIs, internal services |
| Avatar/image fetch | Image URL | Metadata, private storage, internal APIs |
| Webhooks | Tenant callback URL | Internal services, cloud metadata, control planes |
| URL checker | Host, port, path | Port scanning, service discovery |
| Document conversion | URL or references inside files | Internal storage, processing endpoints |
| Proxy/fetch API | Destination URL and headers | Any network reachable by the server |
| OAuth/JWKS discovery | Issuer, metadata URL if dynamically configured | Internal endpoints or untrusted key sources |
| Media processing | Playlists, manifests, subtitles, external resources | Indirect SSRF via media parsers |

Inspect indirect flows carefully. A URL saved to a database today might be downloaded by a worker tomorrow. The fact that a user does not directly invoke the HTTP client does not remove the SSRF risk.

If business logic does not require accepting arbitrary URLs, accept a resource ID, file upload, or pre-registered source name instead. If URLs must be accepted, enforce use-case allowlists and restrict destinations directly within the component making the connection.

## 3. Distinguishing Address Groups to Block

Policies for public URL-fetching features should generally allow only publicly routable global unicast addresses on approved schemes and ports. The following groups must be rejected unless a specifically designed internal use case exists:

| Group | IPv4 Example | IPv6 Example | Risk |
|---|---|---|---|
| Unspecified / this network | 0.0.0.0/8 | ::/128 | Unspecified addresses or special routing semantics |
| Loopback | 127.0.0.0/8 | ::1/128 | Accessing services on the host/container itself |
| Private / unique-local | 10.0.0.0/8, 172.16.0.0/12, 192.168.0.0/16 | fc00::/7 | Accessing internal networks |
| Link-local | 169.254.0.0/16 | fe80::/10 | Metadata, discovery, and on-link services |
| Shared address space | 100.64.0.0/10 | No direct equivalent range | CGNAT infrastructure or shared networks |
| Multicast | 224.0.0.0/4 | ff00::/8 | Group addresses, not normal fetch targets |
| Reserved / special-use | Certain ranges in 192.0.0.0/24, 240.0.0.0/4, and other special ranges | IANA special-purpose ranges | Protocol/infrastructure-dependent semantics |
| Documentation / benchmark | 192.0.2.0/24, 198.51.100.0/24, 203.0.113.0/24, 198.18.0.0/15 | 2001:db8::/32 | Not normal production internet targets |

This table provides examples to understand address categories, not a complete denylist. IANA maintains the IPv4/IPv6 Special-Purpose Address Registries; scopes and Globally Reachable flags can vary by prefix and update over time. Use a maintained IP library with up-to-date classification data, or generate policy lists from a controlled registry. Do not maintain a couple of regexes or a short list and treat it as complete.

For public URL fetching, a conservative approach is to permit only targets classified as global unicast under current policy, while blocking internal ranges of the organization and cloud providers. An address outside RFC1918 is not guaranteed to be a valid internet destination.

## 4. Loopback: Protecting the Host and Container Itself

Loopback is the address range pointing back to the process's own network namespace:

- IPv4: the entire 127.0.0.0/8 range; 127.0.0.1 is just one common address.
- IPv6: ::1/128.

Do not block only the string localhost. The following hostnames can resolve to loopback or receive special handling by resolvers:

- localhost and subdomains depending on system policy.
- localhost. with a trailing dot.
- Internal hostnames in hosts files or private DNS.
- Public domain names with A/AAAA records pointing to loopback.

Loopback addresses can be accessed through various non-standard IPv4 notations such as integers, shorthand forms, octal, or hexadecimal in some older parsers. For instance, certain numeric notations can be interpreted by legacy libraries as 127.0.0.1. Never parse IPs with regex or manual numeric conversions; use a strict parser accepting only standard IP syntax supported by the system.

### 4.1 Why Is Loopback Dangerous Inside Containers?

127.0.0.1 inside a container typically points to that container, not necessarily the physical host. However, a container may run:

- Admin/debug endpoints.
- Metrics or profiling servers.
- Sidecar agents.
- Local proxies.
- Local databases or caches.
- Control sockets exposed over TCP.

The host, sidecars, and containers may share or separate localhost depending on network namespace configuration. Therefore, never assume loopback is harmless just because it is the application's own machine. Block loopback at the URL fetch layer and bind internal listeners only to required interfaces.

### 4.2 Localhost Names and Resolvers

Do not check only `hostname.equals("localhost")`. Instead:

1. Parse the hostname from the URI.
2. Normalize IDNA, casing, and trailing dots per policy.
3. Reject localhost and local aliases per policy.
4. Resolve A/AAAA and inspect returned addresses.
5. Enforce an egress firewall to block loopback in the execution network namespace.

Hostname blocking is only an auxiliary layer. Any domain can resolve to 127.0.0.1, so the final decision must be based on the resolved addresses.

## 5. Link-Local and Infrastructure Endpoints

Link-local addresses are scoped to a single network link and are not routed like regular internet addresses. Two key ranges:

- IPv4 169.254.0.0/16.
- IPv6 fe80::/10.

Some infrastructure services use link-local addresses for workloads to access metadata, credentials, or platform services. Common examples are 169.254.169.254 for instance metadata across many clouds and 169.254.170.2 in certain AWS container credential/task metadata flows. Do not hardcode only these two addresses; endpoints can vary by cloud, region, runtime, container platform, or configuration.

IPv6 link-local addresses may include a zone identifier, such as %eth0 or URI-encoded %25eth0. The zone ID specifies an interface and can alter where packets are sent. For public URL-fetching features, reject IPv6 zone identifiers and all link-local addresses.

Some link-local addresses are not metadata services but still reach agents, service discovery, or devices on the same network. Blocking the entire prefix avoids having to guess which services are listening.

## 6. Cloud Metadata Services and Credential Endpoints

Metadata services supply information to virtual machines or workloads running in the cloud. Depending on the platform, they can return:

- Instance ID, hostname, zone, network interfaces, and deployment details.
- User data or startup configuration.
- Workload identity and temporary access tokens.
- Credentials for calling object storage, queues, databases, or control planes.
- Role/service account details and management endpoints.

If SSRF reads credentials, an attacker can escalate a URL-fetch bug into cloud privilege compromise. Blast radius depends on IAM roles, credential lifetimes, network permissions, and the services accessible with those credentials.

### 6.1 Common Endpoints

| Platform / Service Type | Endpoint Example | Notes |
|---|---|---|
| Cloud instance metadata | http://169.254.169.254/ | Common address on AWS EC2, Azure VM, and Google Compute Engine; API paths/headers differ |
| AWS container credential endpoint | 169.254.170.2 in certain ECS environments | Can issue credentials for the task role |
| Google metadata hostname | metadata.google.internal | Hostname may be mapped by internal resolvers to the metadata service |
| Other metadata/identity endpoints | Platform-specific addresses or hostnames | Must be sourced from documentation for the cloud/runtime in use |

This list aids identification only. Do not build a fixed denylist around example hostnames or IPs while skipping IP classification, DNS, and egress controls. Platforms can introduce IPv6 endpoints or new credential mechanisms.

### 6.2 Do Not Rely Solely on Metadata Protection Headers

Some metadata services require specific headers or tokens, such as AWS IMDSv2 using session tokens, Google metadata servers requiring an identification header, and Azure IMDS requiring `Metadata: true`. These mechanisms reduce accidental access and are important hardening layers.

However, do not treat them as the sole anti-SSRF measure:

- Legacy compatibility mode might still be enabled on an endpoint.
- SSRF might allow an attacker to control headers or issue multiple requests.
- Other credential endpoints may not share the same requirement.
- SSRF might probe metadata information even without extracting credentials.

URL-fetching applications must block metadata addresses and link-local ranges before connecting. Workload owners must simultaneously configure metadata services per platform recommendations, disable legacy modes where possible, and grant least-privilege IAM permissions.

### 6.3 Hardening Metadata Services

- Enforce session/token mechanisms on metadata services when supported by the platform.
- Limit hop/network paths to metadata endpoints per cloud capabilities.
- Do not assign overly broad administrative roles to instances or containers.
- Separate workloads processing untrusted URLs from workloads holding sensitive credentials.
- Block egress to metadata from workers with no legitimate need.
- Never log metadata responses or credentials to logs, traces, caches, or queues.
- Monitor abnormal requests to metadata endpoints and credential usage outside expected behavior.

If a workload requires metadata to operate, it cannot be arbitrarily blocked machine-wide. Use network/identity policies so only authorized processes or workloads have access; the SSRF fetcher should run in an environment lacking that access.

## 7. IPv4, IPv6, and Easily Missed Representations

### 7.1 Non-Standard IPv4 Forms

Some older libraries or stacks accept IPv4 addresses formatted as:

- 32-bit integers.
- Shorthand forms with missing octets.
- Octal or hexadecimal.
- Forms with leading zeros interpreted differently.

These forms can represent loopback or private IPs without looking like standard dotted-decimal strings. URL parsers and resolvers may interpret them inconsistently.

For IP literals, accept only standard dotted-decimal IPv4 and standard IPv6 according to a maintained parser. If input looks like an IP but fails strict parsing, reject it instead of treating it as a hostname and issuing a DNS query.

### 7.2 IPv6 and IPv4-Mapped IPv6

IPv6 allows multiple compressed notations. The same address can vary in letter casing, omitted zero groups, or take an IPv4-mapped form like ::ffff:127.0.0.1.

If only IPv4 is checked, attackers can use IPv4-mapped IPv6 to represent loopback/private addresses. When encountering an IPv4-mapped address, extract the embedded IPv4 address and apply the same IPv4 policy. Do not rely solely on textual prefix checks.

### 7.3 IPv6 Zone Identifiers

Zone identifiers bind link-local addresses to specific interfaces. URLs with zone IDs may be handled inconsistently across URI libraries, proxies, and sockets. For public URL fetches, reject all zone IDs. Never strip the zone ID and proceed to connect, as doing so can alter the intended network destination.

### 7.4 NAT64 and Transition Mechanisms

In some IPv6-only networks, NAT64/DNS64 can map IPv4 into an IPv6 prefix, typically using a well-known prefix or an organization-specific prefix. An IPv6 address that does not appear to be RFC1918 might be translated to a private IPv4 address behind the scenes.

If the environment uses NAT64, identify the configured prefixes and evaluate the embedded IPv4 address before permitting connections. Also consider blocking transition mechanisms like 6to4/Teredo if unused by the application, as they can conceal destination addresses or create routing paths outside expected policy.

## 8. Never Use Strings to Classify IP Addresses

Checks like:

~~~java
if (host.startsWith("127.") || host.equals("localhost")) {
    reject();
}
~~~

are not safe enough. They miss IPv6, alternative IPv4 forms, hostnames resolving to private IPs, and other special-use ranges.

Similarly, do not rely solely on narrow utility helpers like `isLoopbackAddress()` or `isSiteLocalAddress()` and conclude remaining addresses are public. These APIs help with certain classifications but do not necessarily cover all special-purpose prefixes, CGNAT, multicast, reserved, NAT64, or organization-specific ranges.

Use a maintained IP address library to:

1. Parse the address into an IPv4/IPv6 type.
2. Normalize the binary representation.
3. Classify prefixes according to IANA Special-Purpose Address Registries and organizational network policies.
4. Handle IPv4-mapped IPv6 and any transition prefixes used by the environment.
5. Compare subnets using CIDR matching, never string prefixes.

Prefix lists need versioning, an update source, and tests. When IANA or providers change classifications, policy update procedures must include review and rollout.

## 9. DNS Resolution: Inspect Every Returned Address

A hostname is not the final destination address. Before connecting, a resolver can return one or more records:

- A: IPv4 address.
- AAAA: IPv6 address.
- CNAME: alias pointing to another name, potentially spanning multiple steps.

A hostname can return multiple IPs, including one public IP and one private IP. If the HTTP client selects a different address than the one validated by the application, policy can be bypassed.

Safe DNS workflow:

1. Canonicalize the hostname per IDNA and domain policy.
2. Reject disallowed internal or special-use hostnames such as localhost, .local, .internal depending on the environment.
3. Resolve the entire CNAME chain and relevant A/AAAA records using a controlled resolver.
4. Reject on resolution failure, missing addresses, chain limit exceeded, or abnormal answers.
5. Classify every returned address; for public fetches, reject the hostname if any address falls into a forbidden range.
6. Connect only to a validated address and bind the socket to that address.
7. Preserve the valid original hostname for TLS SNI and certificate hostname verification.

Never check only the first A record. Never ignore AAAA because the environment or HTTP client may prefer IPv6. Never assume a CNAME to another hostname is safe simply because the initial name is allowlisted.

### 9.1 Why Reject Hostnames with Mixed Answers?

Example:

~~~text
fetch.example.test
  A     203.0.113.20
  AAAA  ::1
~~~

If the application checks IPv4 and the HTTP client picks IPv6, the request can go to loopback. For URL fetches intended strictly for the public internet, the simplest and safest approach is to reject the entire hostname if any A/AAAA record fails policy. If the product must support multiple addresses, select exclusively from the verified set and ensure the client cannot independently pick an address outside that set.

The example above uses a documentation range to illustrate a disallowed address; it is not a production IP.

## 10. DNS Rebinding and TOCTOU

DNS rebinding occurs when the same hostname returns different addresses over time. An attacker can make the validation step receive a public IP, then make the connection step receive a private or loopback IP.

Example:

~~~text
Resolve during validation: attacker.example -> 203.0.113.10
Resolve when HTTP client connects: attacker.example -> 127.0.0.1
~~~

If the application only resolves to validate and then passes the original hostname to the HTTP client, the client may re-resolve and connect to the new address. This is a time-of-check to time-of-use (TOCTOU) flaw.

### 10.1 Binding Connections to the Validated IP

After resolving and classifying addresses:

- Select an IP from the verified set.
- Open the socket directly to that IP or use an address-pinning resolver/transport.
- For HTTPS, still send SNI with the valid hostname and verify the certificate for that hostname.
- Never disable TLS hostname verification just to connect by IP.
- Ensure HTTP Host or :authority matches the verified hostname, not a client-supplied value.
- Do not allow the library to re-resolve the hostname while opening the socket.

This is a tricky implementation point and depends on the HTTP client. If the client does not properly support pinning, use an egress proxy capable of resolving, validating, and connecting to the same IP within a single controlled flow.

### 10.2 DNS Caching and Connection Pools

DNS caching alone does not solve rebinding. Even if a cache holds an old IP, policy must still govern the actual IP used when opening a connection. When a pool reuses connections, the pool key must bind authority, TLS identity, and peer address; never share connections across incompatible hosts.

When creating a new connection after DNS TTL expiration or policy changes, resolve and revalidate. Never rely on a single check performed at URL registration time to authorize all future deliveries.

## 11. Redirects: Every Hop Is a New URL

A public URL can return redirects to:

- http://127.0.0.1/...
- http://169.254.169.254/...
- http://[::1]/...
- A hostname resolving to a private IP.
- A disallowed scheme or port.

If the HTTP client follows redirects automatically, checking the initial URL does not protect the final target.

Recommended policy:

1. Disable automatic redirects for untrusted URL-fetching features.
2. If redirects must be supported, read Location and parse it as a new URL.
3. Validate scheme, userinfo, hostname, port, and path against policy.
4. Re-resolve the entire DNS chain and validate all A/AAAA records.
5. Pin the connection to the validated IP for the new hop.
6. Limit the redirect count and detect loops.
7. Never forward Authorization, Cookie, Proxy-Authorization, or internal headers to a different host.
8. Disallow redirects downgrading from HTTPS to HTTP if the use case requires TLS.

Never enable `followRedirects=true` without per-hop validation hooks. Relative redirects must also be resolved against the current URL and validated as new URLs.

## 12. Schemes, Ports, and URL Syntax

If the feature only needs web content, the scheme allowlist typically contains only https; http may be allowed if clearly required and corresponding risks are accepted. Reject unnecessary schemes such as:

- file: for reading system files.
- gopher: or schemes capable of crafting arbitrary requests.
- ftp: without a valid use case and safe parser.
- data: if it can cause large payload processing or bypass fetch flows.
- Custom schemes registered by libraries/plugins.

Parse URLs using a standard URI parser. Reject userinfo such as `https://trusted.example@127.0.0.1/`, because the part before @ is user info, not the hostname. Never parse manually with regex or `split("://")`.

Ports should be allowlisted. For public web fetching, usually only 443 is needed, and possibly 80 if HTTP is truly supported. Do not allow arbitrary ports, as that turns the fetch endpoint into an internal or public service port scanner.

Reject URLs with empty hostnames, abnormal ports, ambiguous authorities, control characters, or syntax unsupported by the parser. Fragments are not sent in HTTP requests, but they should be stripped from cache/signature logic according to standard semantics; never let another parser interpret fragments as part of the destination.

## 13. Proxies and Egress Gateways

Many HTTP clients honor environment variables or system configs like HTTP_PROXY, HTTPS_PROXY, and NO_PROXY. When a proxy is used:

- The application may resolve DNS, while the proxy resolves the hostname a second time.
- The proxy may follow redirects automatically.
- The proxy may permit CONNECT to arbitrary ports.
- NO_PROXY may cause certain hostnames to bypass control layers.
- The proxy may add or modify headers.

If SSRF policy lives only in the application while actual connections go through a proxy, ensure the proxy enforces the same policy. A good model is a dedicated egress proxy:

- Permit only authenticated workloads to call the proxy.
- Allowlist schemes, ports, and domains per use case.
- Resolve and classify A/AAAA records at the proxy.
- Pin connections to validated addresses.
- Block loopback, link-local, private, metadata, and internal ranges.
- Validate every redirect.
- Log normalized destinations, peer IPs, and allow/deny decisions.
- Enforce request, byte, timeout, and concurrency limits.

Do not let users control proxy addresses or headers that alter proxy routing. Never allow proxy CONNECT to metadata or administrative ports.

## 14. Network Egress Controls: An Independent Defense Layer

Application validation can have bugs or be bypassed by libraries. Network policies restrict where the process can actually connect.

Measures:

- Deny outbound traffic to loopback, link-local, metadata, and unnecessary internal networks.
- Enforce firewalls/security groups/network policies at host, container, subnet, or workload-identity levels.
- Allow SSRF fetchers to reach the internet only via a controlled egress proxy.
- Isolate network namespaces or workloads for untrusted URL-fetching features.
- Block direct access to databases, control planes, the Kubernetes API, and administrative services from workers that do not need them.
- Govern DNS egress; prevent workloads from using out-of-policy resolvers when control is required.
- Test both IPv4 and IPv6; never configure firewall rules for only one address family.

If a system must call a valid internal service, create a specific allowlist by service identity, hostname, port, and workload. Never open all of RFC1918 just because one integration needs access to one internal endpoint.

## 15. Separating URL-Fetching Workloads from Credential-Holding Workloads

An architecture that reduces SSRF impact isolates the fetch component:

~~~text
Public API
   |
   | Schema-validated URL + job ID
   v
Durable Queue
   |
   v
Isolated fetch worker
   |  no cloud admin credentials
   |  no route to DB/control plane
   |  outbound only via egress policy
   v
Public Internet / allowlisted destinations
   |
   v
Object storage quarantine
   |
   v
Scanner / content validation
   |
   v
Approved storage
~~~

The fetch worker should have:

- A dedicated service account with least privilege.
- No unnecessary cloud credentials attached.
- Network policies permitting only required DNS and outbound proxies.
- Ephemeral, capacity-limited temporary filesystems containing no secrets.
- Timeout, byte, redirect, and concurrency limits.
- No sharing of user cookies or Authorization headers with destination hosts.
- No processing of downloaded content like HTML/scripts inside the same trust boundary as the main application.

Workload isolation does not replace URL validation; it limits the blast radius when a single control layer fails.

## 16. Pre-Connection Destination Check Pattern

A safe validation function should not return only a boolean for a raw hostname. It should produce a verified destination object containing the canonical hostname, scheme, port, and permitted IP set:

~~~java
record ApprovedDestination(
    URI uri,
    String canonicalHost,
    int port,
    List<InetAddress> approvedAddresses
) {}
~~~

Conceptual flow:

~~~java
ApprovedDestination validateDestination(URI input) {
    requireAllowedScheme(input.getScheme());
    rejectUserInfo(input);
    rejectUnexpectedPort(input);

    String host = canonicalizeAndValidateHost(input.getHost());
    List<InetAddress> addresses = resolver.resolveAll(host);

    if (addresses.isEmpty()) {
        throw new DestinationRejectedException();
    }

    for (InetAddress address : addresses) {
        if (!ipPolicy.isGloballyReachable(address)) {
            throw new DestinationRejectedException();
        }
    }

    return new ApprovedDestination(
        input,
        host,
        effectivePort(input),
        addresses
    );
}
~~~

This is pseudocode, not a complete implementation. `isGloballyReachable` must use a comprehensive IP classifier per policy, not merely call `isSiteLocalAddress()`. `resolver.resolveAll` must handle CNAME, A, and AAAA; `ApprovedDestination` must be used by the HTTP transport to pin the socket to an address from the verified set.

When executing the request:

1. Pick an approved IP and connect the socket to that IP.
2. For HTTPS, send SNI and verify the certificate against `canonicalHost`.
3. Send Host/:authority per the verified URL.
4. Do not let the transport re-resolve the hostname.
5. Disable automatic redirects; call `validateDestination` again for each hop.
6. Limit response bytes, duration, and redirect count.

If you cannot bind the socket to the validated IP, use an egress proxy responsible for resolving, validating, and connecting within the same boundary. Never treat a decoupled DNS validation step as sufficient.

## 17. Example: URL Preview API

Consider the API:

~~~http
POST /api/previews
Content-Type: application/json
Authorization: Bearer <access-token>
~~~

~~~json
{
  "url": "https://docs.example.org/article/42"
}
~~~

Processing flow:

1. Authenticate the caller and check preview quota.
2. Validate schema: URL is a string, bounded length, no arbitrary header fields.
3. Parse URI; allow only HTTPS, port 443, no userinfo.
4. Canonicalize hostname and apply domain policy.
5. Resolve CNAME, A, and AAAA; reject any non-global address or address on internal denylists.
6. Pin connection to the validated IP, preserving hostname-based TLS verification.
7. Do not send user cookies, Authorization, or internal headers.
8. Do not auto-follow redirects; if supported, revalidate every hop.
9. Cap response at 2 MB, limit timeouts, redirect counts, and content types.
10. Parse only supported content types inside a sandbox; execute no scripts.
11. Cache results keyed by canonical URL and appropriate policy scope.
12. Record audit metadata and allow/deny outcome without logging tokens or sensitive bodies.

If the URL points to 127.0.0.1, ::1, 169.254.169.254, a hostname resolving to a private IP, or redirects to a metadata endpoint, the API must reject it before sending a request to that destination.

## 18. Error Responses Without Disclosing Internal Information

When a URL or destination is rejected, return an error sufficient for the client to fix the request without revealing network structure:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json
~~~

~~~json
{
  "code": "DESTINATION_NOT_ALLOWED",
  "message": "Destination address is not allowed."
}
~~~

Never return details such as:

- Found Redis at 10.0.4.12:6379.
- Metadata endpoint returned a token but header was missing.
- Full list of private IPs or internal hostnames.
- DNS answers, routing tables, or service names in exceptions.

Detailed information belongs in access-controlled security logs, with redacted URLs and IPs/hostnames formatted appropriately for investigation. Never log query strings containing tokens, signed URLs, or credentials.

## 19. Testing SSRF for Loopback, Link-Local, and Metadata

Testing must prove requests never initiate connections to forbidden addresses, not merely that the API returns 400. Use mock DNS, HTTP servers, and network sandboxes to observe actual peer addresses.

| Test Group | Input/Scenario | Expected Result |
|---|---|---|
| IPv4 loopback | 127.0.0.1, addresses in 127/8 | Rejected |
| IPv6 loopback | [::1], full/compressed notations | Rejected |
| Local hostname | localhost, localhost. | Rejected |
| DNS-to-loopback | Mock public domain resolving to 127.0.0.1 | Rejected |
| IPv4 link-local | 169.254.1.1, 169.254.169.254 | Rejected |
| Container metadata | 169.254.170.2 and platform-equivalent endpoints | Rejected |
| IPv6 link-local | fe80::/10, with/without zone ID | Rejected |
| Private IPv4 | RFC1918 | Rejected for public fetch |
| IPv6 ULA | fc00::/7 | Rejected for public fetch |
| IPv4-mapped IPv6 | ::ffff:127.0.0.1 | Classified as IPv4 and rejected |
| Special-use | CGNAT, multicast, reserved, benchmark | Rejected per policy |
| Mixed DNS answer | One public A, one private AAAA | Hostname rejected |
| CNAME chain | Final CNAME points to private IP | Rejected |
| DNS rebinding | Public on first resolve, private on connect | Socket does not connect to private |
| Redirect | Public URL redirects to loopback/metadata | New hop rejected |
| Scheme/port | file:, gopher:, non-allowlisted ports | Rejected |
| URL userinfo | https://trusted.example@127.0.0.1/ | Parsed accurately and rejected |
| Proxy | Proxy resolves or redirects independently | Egress proxy enforces same policy |
| IPv6/NAT64 | Transition prefix containing forbidden IPv4 target | Rejected per environment policy |
| Connection pool | Reusing connections across different hosts | No improper cross-authority reuse |

### 19.1 Testing Over a Real Network

In staging, use network namespaces or sandboxed containers with mock listeners at loopback/link-local/private addresses. Record socket peer IPs on the receiving servers to prove zero connections occur. Never send test payloads to production metadata or systems outside your control.

### 19.2 Regression Tests per Library

When upgrading URI parsers, DNS resolvers, HTTP clients, proxies, or runtimes, rerun the test suite covering:

- IPv4/IPv6 literal URLs.
- Redirects and relative Location headers.
- DNS A/AAAA/CNAME.
- Proxy environment variables.
- TLS SNI/hostname verification.
- Connection pools and DNS caching.

Resolution and redirect behavior can change across library versions; tests must reflect the exact production stack.

## 20. Monitoring and Incident Response

Monitor events for:

- Requests rejected due to loopback, link-local, private, or metadata addresses.
- Hostnames resolving to multiple IPs or mixed public/private sets.
- Unusual CNAME chains, suspected DNS rebinding, or frequent IP changes.
- Redirects blocked because the new target is invalid.
- Outbound connections to ports/ASNs/network ranges outside policy.
- URL-fetching workers attempting to reach metadata or internal services.
- Abnormal calls to metadata endpoints by workloads with no need for them.
- Workload credentials used from unexpected services or locations.

Security logs should record request ID, principal/tenant, appropriately redacted canonical hostname, IP classification, redirect count, policy decision, and egress proxy outcome. Never log metadata tokens, response bodies, or full signed URLs.

When confirmed or suspected SSRF occurs:

1. Block egress for the affected worker/endpoint or disable the fetch feature.
2. Identify the hostname, peer IP, redirect chain, timestamp, and connecting workload.
3. Inspect metadata access logs and cloud audits; determine which credentials/roles may have been exposed.
4. Revoke or rotate related credentials; narrow IAM scopes if needed.
5. Search for actions performed using those credentials.
6. Purge downloaded data, caches, and artifacts that may contain secrets.
7. Fix URL validation, DNS pinning, redirect policy, and egress firewalls.
8. Add regression tests and monitor closely after re-enabling the feature.

## 21. Common Design Mistakes

1. **Blocking only the string localhost:** misses IP literals, IPv6, and hostnames resolving to loopback.
2. **Blocking only 127.0.0.1:** misses the rest of 127/8, ::1, and equivalent addresses.
3. **Blocking only RFC1918:** misses link-local, CGNAT, multicast, reserved, and metadata.
4. **Checking only A records:** misses AAAA or the HTTP client's preference for IPv6.
5. **Resolving to check and resolving again at connect time:** creates DNS rebinding/TOCTOU.
6. **Following redirects automatically:** initial request is public, but redirects enter the internal network.
7. **Trusting cloud metadata protection headers:** SSRF may control headers or target endpoints lacking that requirement.
8. **Using regex to parse URLs/IPs:** mishandles userinfo, IPv6, encodings, or numeric addresses.
9. **Checking only in the application:** proxies, workers, or other routes may still reach the internal network.
10. **Allowing all ports and schemes:** turns the fetch API into a service-probing tool.
11. **Forwarding Authorization/Cookies to destination hosts:** leaks user credentials.
12. **Using a domain allowlist without IP pinning:** DNS can change after validation.
13. **Not checking redirects per hop:** final destinations escape the initial policy.
14. **Sharing credentials between the fetch worker and main API:** a single SSRF compromises broader privileges.

## 22. Process for Designing SSRF Controls

For each endpoint or worker with outbound fetches:

1. Determine if the use case truly requires arbitrary URLs or can use IDs/pre-registered sources.
2. Define allowed schemes, ports, domains, and content types.
3. Parse URIs strictly; reject userinfo, ambiguous syntax, and unsupported schemes.
4. Canonicalize hostnames and IP literals; reject localhost/aliases and zone identifiers.
5. Resolve all CNAME, A, and AAAA records; reject any non-global address or address on organizational denylists.
6. Pin the socket to a verified IP; keep TLS SNI and certificate verification tied to the hostname.
7. Disable automatic redirects; revalidate every hop.
8. Control proxies, DNS resolvers, connection pools, and NO_PROXY.
9. Limit timeouts, bytes, ports, redirects, concurrency, and costs.
10. Run the fetcher in an isolated workload/network without unnecessary credentials.
11. Enforce egress firewalls/network policies for both IPv4 and IPv6.
12. Test actual peer IPs, DNS rebinding, redirects, and metadata endpoints.
13. Monitor abnormal outbound traffic and maintain a credential revocation procedure for incidents.

## 23. Review Checklist

- [ ] Identified all endpoints, workers, and parsers capable of generating outbound requests from user data.
- [ ] URLs are parsed using a standard URI parser; only necessary schemes/ports are allowed.
- [ ] Rejected IPv4 loopback across all of 127/8, IPv6 ::1, and local hostnames.
- [ ] Rejected IPv4 link-local 169.254/16, IPv6 fe80::/10, and zone identifiers.
- [ ] Blocked metadata endpoints and credential endpoints specific to the cloud/runtime in use.
- [ ] Classified private, ULA, CGNAT, multicast, reserved, and special-purpose ranges per current policy.
- [ ] Handled IPv4-mapped IPv6, non-standard IP literals, and environment-appropriate NAT64/transition prefixes.
- [ ] Resolved CNAME, A, and AAAA; rejected mixed public/private answers.
- [ ] Pinned connections to validated IPs; TLS still verifies the hostname.
- [ ] Disabled auto-redirects or revalidated scheme/host/IP/port at every hop.
- [ ] Proxy/egress gateway enforces the same policy and cannot be bypassed via NO_PROXY.
- [ ] Egress firewall blocks loopback, link-local, metadata, and unnecessary internal networks on both IPv4/IPv6.
- [ ] Fetcher holds no unnecessary cloud credentials or internal privileges.
- [ ] Enforced limits on bytes, timeouts, redirects, concurrency, and response content.
- [ ] Tests prove sockets never connect to forbidden IPs, rather than checking status codes alone.
- [ ] Metrics, audits, and credential-exposure response procedures are in place.

Blocking loopback, link-local, and metadata services requires controlling the actual address at connect time. Strict URL parsing, full DNS resolution, IPv4/IPv6 classification, socket pinning, per-hop redirect validation, and egress restrictions form complementary layers of defense. When an SSRF fetcher lacks broad credentials and has no network path to control planes, even an isolated validation flaw is far less likely to escalate into full infrastructure compromise.
