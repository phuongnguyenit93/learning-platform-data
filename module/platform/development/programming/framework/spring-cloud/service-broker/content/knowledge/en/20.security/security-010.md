# Controlling dashboard_url, route_service_url, and Input Addresses

A service broker frequently exchanges URLs and network addresses with the cloud platform. When provisioning a service instance, the broker may return `dashboard_url` so users can open the service management console. When creating a route binding, the broker may return `route_service_url` so the platform routes requests through a route service. Requests from the platform or consumers may also carry hostnames, routes, endpoints, or IP addresses as configuration parameters.

These values directly affect network boundaries. A caller-controlled URL can cause the broker to access internal services, cloud metadata endpoints, or unintended hosts (SSRF). A URL returned by the broker that was assembled from untrusted input can create an open redirect, send users to a spoofed domain, or leak tokens. Therefore, the `SPRING_CLOUD_SERVICE_BROKER` module must control data sources, canonicalization, allow policies, outbound connections, and response contents.

## 1. Distinguishing Output URLs from Input Addresses

Not every URL field in OSB shares the same origin or purpose:

| Value | Data Direction | Purpose | Primary Risk |
|---|---|---|---|
| `dashboard_url` | Broker returns to platform in provision response | Opens the service instance management dashboard | Open redirect, spoofed host, token or tenant information leak |
| `route_service_url` | Broker returns in route service binding response per contract | Tells the platform/router the route service endpoint | Spoofed endpoint, unreachable endpoint, broken TLS/auth, SSRF if broker probes URLs |
| `bind_resource.route` | Platform sends in route binding request | Route the platform wants bound to the route service | Spoofed route, invalid host/port, cross-tenant data |
| Endpoint/hostname in parameters | Consumer or platform sends in request | Configures target that the service broker or backend may connect to | SSRF, internal network access, DNS rebinding |
| Broker-configured URL | Trusted deployment configuration | Base URL for dashboard or route service | Misconfiguration, domain takeover, invalid certificate |

`dashboard_url` and `route_service_url` are URLs published by the broker. They must never be taken verbatim from an arbitrary field in the request. Conversely, a route or endpoint sent by the platform/consumer is input data; it must be verified before being used as a connection target or placed into backend configuration.

Merely parsing a URL does not mean it is safe. A syntactically valid URL can still point to loopback, a private network, link-local, a metadata service, another tenant's host, or a spoofed domain.

## 2. Risks When Handling URLs and Addresses

### Server-Side Request Forgery (SSRF)

SSRF occurs when the broker or a backend component takes a caller-controlled address and actively sends an HTTP request or opens a connection to that address. Attackers may attempt:

- `http://127.0.0.1:8080/admin` to reach services listening only on loopback.
- Link-local addresses of cloud metadata services.
- Private addresses inside a VPC or Kubernetes network reachable by the broker.
- A public hostname whose DNS record changes after the broker validates it.
- A URL redirecting from an allowed host to an internal host.

Simply receiving a hostname does not by itself create SSRF. The risk arises when the broker or a component controlled by the broker connects to that hostname. Still, the address needs validation whenever it is stored, passed to a worker, written into backend configuration, or returned to the platform.

### Open Redirects and Spoofed URLs

If `dashboard_url` is assembled from caller-supplied parameters, an attacker can make the platform display a link leading to a fake domain. Users may believe they are opening the broker dashboard while actually being sent to a phishing website.

A common mistake is reading `returnUrl`, `redirect`, `host`, or `domain` from the request and placing it directly into the response URL. Simply checking that a string starts with `https://` is insufficient; the domain may still not belong to the broker.

### Information Leakage via URLs

URLs can be recorded in access logs, browser history, reverse proxies, traces, or referrers. Never place passwords, API keys, access tokens, or secrets in the query string or fragment of `dashboard_url`/`route_service_url`. If dashboard access requires a token, prefer a dedicated authentication flow or a tightly scoped, short-lived signed link per policy.

### DNS Rebinding and Redirect Chains

A hostname may resolve to a public IP during validation and then resolve to an internal IP when the client actually connects. This is DNS rebinding. Likewise, a URL initially pointing to an allowed host may return a redirect to a forbidden host. Checking only the initial hostname is insufficient if the broker follows redirects or re-resolves DNS when connecting.

## 3. Policy for dashboard_url

`dashboard_url` is the path users or platforms use to open the dashboard UI for a service instance. The broker should construct the URL from trusted configuration:

- Base URL configured by the operator, e.g., `https://console.example.com`.
- Path built from fixed application routes.
- Instance identifier encoded as a single path segment.
- Tenant context taken from verified state, not an arbitrary query string.
- No credentials or long-lived tokens embedded in the URL.

Example URL construction:

~~~java
URI dashboardUri = UriComponentsBuilder
        .fromUriString(dashboardBaseUrl)
        .pathSegment("instances", instanceId, "overview")
        .build()
        .encode()
        .toUri();
~~~

`dashboardBaseUrl` must come from controlled deployment configuration, not from the provision request. `instanceId` must be format-validated and properly encoded as a path segment; never concatenate strings manually because characters like `/`, `?`, `#`, or control characters can alter URL structure.

Before returning the URL, verify:

1. Scheme is `https` in production, except in internal deployments with an explicit policy.
2. Host belongs to the configured dashboard domain allowlist.
3. No user-info (`user:password@host`) is present.
4. Port is an allowed port.
5. Path lies within the expected dashboard namespace.
6. Query contains only controlled, non-sensitive parameters.
7. No caller-supplied fragment or redirect parameter is present.

If the dashboard uses per-tenant custom domains, the tenant-to-domain mapping must come from a trusted registry/configuration. Never take `tenantDomain` from `parameters` to construct the host. If custom domains exist, verify ownership and domain status before returning them in responses.

Never use URL shorteners or public redirectors as an intermediary for the dashboard. If the dashboard must redirect to another page, determine the destination server-side from instance/tenant state and apply the allowlist.

## 4. Policy for route_service_url

`route_service_url` is the route service endpoint advertised by the broker in the corresponding binding response so the platform/router knows where to forward requests. It must point to a broker-managed route service or an operator-approved endpoint.

Key requirements:

- Host and port come from trusted deployment configuration or service registry.
- The endpoint is reachable by the platform/router per the designed network topology.
- Use HTTPS/TLS; the certificate must be valid for the hostname the platform connects to.
- Authenticate between router/platform and route service with a supported mechanism rather than relying on a secret URL alone.
- Never put long-lived tokens, passwords, or private keys in query strings.
- Never return loopback addresses or hostnames resolvable only inside the broker container if the router cannot reach them.
- Never take a URL from consumer-supplied parameters or headers and echo it directly into the response.

The route service often lives in a different network or namespace from the broker. An endpoint valid from the broker process's perspective may be unreachable from the router; conversely, an endpoint reachable from the router should not necessarily be called directly by the broker. Clearly identify which component is the client of the URL and verify reachability along that exact network path.

If the route service runs multiple replicas or sits behind a dedicated ingress, advertise a stable service endpoint/load balancer rather than a pod IP or ephemeral address. Never return a single pod's internal IP when the platform needs a stable endpoint.

## 5. Validating Input Addresses

Input addresses may be hostnames, IPs, URIs, or routes depending on the service plan. Before using them, the broker must know the exact expected data type. Avoid a single generic `endpoint` field that sometimes holds a URL, sometimes a hostname, and sometimes `host:port`.

A clean schema can separate them:

| Field | Type | Example | Validation |
|---|---|---|---|
| `endpointHost` | Hostname or IP | `db.customer.example` | Host syntax, domain policy, IP/CIDR policy |
| `endpointPort` | Integer | `5432` | Valid port range and allowlist |
| `endpointScheme` | Enum | `https` | Accept only supported schemes |
| `route` | Contract route/hostname | `orders.apps.example.net` | Validate domain and route ownership |
| `callbackUrl` | Absolute URI | `https://hooks.example.net/events` | URI policy, host allowlist, and SSRF protection |

Never auto-convert an ambiguous string into a URL by prepending `https://`. Doing so can turn a schema-invalid input into an unintended valid connection target.

### Validating Hostnames

Hostnames should be canonicalized before comparison:

- Strip trailing dots if policy treats FQDNs with and without trailing dots as identical.
- Convert IDNs to ASCII using consistent IDNA normalization before allowlist matching.
- Compare hostnames using case-insensitive DNS rules.
- Never rely on naive `endsWith("example.com")` checks; `evil-example.com` or `example.com.attacker.test` can bypass flawed logic.
- If subdomains are allowed, check label boundaries—for example, hostname equals `example.com` or ends with `.example.com`.
- Reject wildcards or control characters if the schema does not support them.

### Validating IPs and Ports

If inputs permit IP literals:

- Parse IPv4 and IPv6 using a standard parser, not simple regexes.
- Check CIDR blocks against service/tenant policy.
- Handle IPv4-mapped IPv6 and alternative IPv6 representations.
- Reject IPv6 zone identifiers unless an approved use case requires them.
- Check ports against the service allowlist; do not permit every port merely because it lies in 1–65535.
- Account for loopback, unspecified, link-local, multicast, broadcast, reserved, and private ranges per topology.

Never rely solely on `InetAddress.isSiteLocalAddress()` as SSRF defense. Full IP/CIDR policies and network-layer egress controls are required. Private IPs are not always wrong: a service broker may legitimately connect to an internal VPC database. Allow specific private ranges only when authorized for the service/tenant; never open all private ranges by default.

## 6. Preventing SSRF When the Broker Must Connect to Input Addresses

If the broker performs health checks, webhook validation, imports, proxying, or connects to caller-provided endpoints, apply defense in depth:

1. **Schema validation:** Accept only the address format required by the use case; reject URLs with user-info or unsupported schemes.
2. **Allowlist:** Prefer domains, ports, or CIDRs registered and verified by the operator/tenant.
3. **DNS validation:** Resolve the hostname and check every returned address; reject any hostname with even one address violating policy.
4. **Connection pinning:** Ensure the client connects to the validated IP or use an egress proxy enforcing policy; avoid validating one IP and letting the client re-resolve a different IP.
5. **Redirect policy:** Disable automatic redirect following, or re-verify scheme/host/IP/port on every hop.
6. **Network egress:** Block access to metadata endpoints, control planes, loopback, and unnecessary management networks via firewalls, security groups, or an egress gateway.
7. **Timeouts and limits:** Bound connect/read timeouts, response size, redirect count, retry count, and total duration.
8. **Auditing:** Log the normalized host, policy decision, and correlation ID; never log credentials or full URLs containing secrets.

Perform DNS validation close to connection time. If the client re-resolves the hostname after broker validation, DNS rebinding can still occur. A stronger approach is using an HTTP client or egress proxy that controls DNS resolution and the actual destination IP. Do not write custom socket clients or DNS parsers when proven libraries and network controls exist.

If a URL is merely stored and forwarded to another backend, that backend must also enforce the policy. Validation inside the broker is insufficient if a worker or provider adapter resolves the hostname later.

## 7. Preventing Open Redirects and Host Header Injection

Never use `Host`, `X-Forwarded-Host`, or `Forwarded` directly from requests to build `dashboard_url` or `route_service_url`, unless a trusted reverse proxy has validated and normalized them under explicit configuration.

Key principles:

- Configure trusted proxies and the list of proxies permitted to send forwarded headers.
- Never trust `X-Forwarded-Host` directly from Internet clients.
- Construct absolute URLs from configured base URLs rather than arbitrary `Host` headers.
- If redirect parameters are supported, accept only relative paths within the internal namespace or allowlisted hosts.
- Reject URLs such as `//attacker.example`, anomalous backslashes, or scheme-relative references.
- Validate after canonicalization to prevent bypasses via percent-encoding, dots, or Unicode characters.

Example of unsafe logic:

~~~java
String dashboardUrl =
        "https://" + request.getHeader("Host")
                + "/instances/" + instanceId;
~~~

The `Host` header can be caller-controlled if requests pass through an untrusted proxy. Obtain `dashboardBaseUrl` from application configuration or a verified service registry.

## 8. Canonicalization and URI Parsing

Never validate URLs with a single regex. A URI parser separates scheme, authority, host, port, path, query, and fragment so policy can inspect each component.

Basic validation example:

~~~java
public URI validateDashboardUrl(URI uri, Set<String> allowedHosts) {
    if (!"https".equalsIgnoreCase(uri.getScheme())) {
        throw new InvalidEndpointException("HTTPS is required");
    }
    if (uri.getHost() == null || uri.getUserInfo() != null) {
        throw new InvalidEndpointException("Invalid URL authority");
    }

    String host = IDN.toASCII(uri.getHost()).toLowerCase(Locale.ROOT);
    if (!allowedHosts.contains(host)) {
        throw new InvalidEndpointException("Host is not allowed");
    }

    if (uri.getPort() != -1 && uri.getPort() != 443) {
        throw new InvalidEndpointException("Port is not allowed");
    }
    if (uri.getFragment() != null) {
        throw new InvalidEndpointException("Fragments are not allowed");
    }

    return uri;
}
~~~

This is only an example for a dashboard URL with an exact host allowlist. Production applications must handle malformed URIs, IDNs, trailing dots, IPv6 literals, path policies, query policies, encoded separators, and default ports before comparing. For caller-supplied endpoints that the broker connects to, also add the DNS/IP/redirect/egress checks covered earlier; the snippet above is not a complete SSRF defense.

Apply canonicalization consistently across validation, storage, allowlist matching, and connection establishment. Never validate a decoded string and then pass the raw string to another client that parses it under different rules. Avoid repeated decoding or manual path segment encoding that causes double-decoding.

## 9. Building Safe Response URLs in Spring

A factory can receive the base URL from configuration and verified instance state:

~~~java
@Component
public class DashboardUrlFactory {

    private final URI dashboardBaseUri;

    public DashboardUrlFactory(URI dashboardBaseUri) {
        this.dashboardBaseUri = validateConfiguredBase(dashboardBaseUri);
    }

    public URI create(String instanceId) {
        return UriComponentsBuilder.fromUri(dashboardBaseUri)
                .pathSegment("instances", instanceId, "overview")
                .build()
                .encode()
                .toUri();
    }
}
~~~

`dashboardBaseUri` is bound from application configuration. `validateConfiguredBase` is a configuration validator implemented according to the allowlist and scheme policy. Validate configuration at startup so URL errors do not surface mid-provision.

The response mapper receives only the URI created by the factory:

~~~java
return CreateServiceInstanceResponse.builder()
        .dashboardUrl(dashboardUrlFactory.create(instance.id()).toString())
        .build();
~~~

This illustrates the Spring Cloud Open Service Broker builder style; model signatures must match your dependency version. Never let the response mapper accept an arbitrary URL from `parameters` and judge its trustworthiness ad hoc.

## 10. Protecting Platform-Supplied Routes and Addresses

For route bindings, the platform can send `route` inside `bind_resource`. The broker should validate routes against the integration platform's contract:

- The route must be validly formatted and belong to a domain/zone managed by the platform.
- If the route is associated with an application or tenant, verify the caller is authorized to bind that route.
- Reject routes containing schemes, user-info, paths, or ports if the schema permits only hostnames.
- Reject routes belonging to another tenant or unregistered domains.
- Never probe the route for liveness without an SSRF policy in place.
- Persist the normalized route linked to the binding ID for accurate unbinding/reconciliation.

Cloud Foundry, Kubernetes ingress, and other platforms use different route/host models. Do not apply a single generic hostname regex to all platforms. Place validation behind a platform-specific adapter: the adapter converts the platform request into an internal `ValidatedRoute`; domain services accept only that verified type.

If the service broker accepts external endpoints as parameters, define per-service-plan policies. For example, one plan may allow only database endpoints within the tenant's private CIDR; another plan may allow only hostnames registered in an endpoint registry. Never let every plan freely connect to arbitrary hosts.

## 11. Separating Validation, Authorization, and Network Policy

These three steps answer different questions:

| Layer | Question | Example |
|---|---|---|
| Syntax/schema validation | Is the value properly formatted? | Valid hostname, integer port |
| Authorization/policy | Is the caller allowed to use this address? | Tenant may use only registered endpoints |
| Network enforcement | Where can actual connections reach? | Egress firewall blocks metadata and control-plane networks |

A URL may be syntactically valid yet unauthorized for the caller. A policy-approved URL can still lead to an unsafe IP via DNS rebinding or redirects. Even a correct policy in code still needs network egress controls to limit blast radius if code has a bug.

Never treat validation as a substitute for authorization. Never treat authorization as a substitute for an egress firewall. The layers must reinforce one another.

## 12. Managing Secrets and Sensitive Data in URLs

URLs regularly appear in logs, traces, metrics, error reports, browser histories, and monitoring tools. Therefore:

- Never put passwords, access tokens, API keys, or private keys in URLs.
- Never log full callback URLs if query parameters may contain tokens.
- Redact sensitive query parameters before logging, though keeping secrets out of URLs entirely is best.
- Never put signed dashboard URLs into metric labels or long-term audit events.
- If signed links are unavoidable, enforce short TTLs, tight instance/tenant scope, explicit audience, and revocation support.
- Never use an instance ID alone as a secret granting dashboard access.
- Never return internal URLs revealing topology details or service account names.

If `dashboard_url` simply navigates to a login page, let the dashboard authenticate users via SSO/OIDC or the platform mechanism. If a tokenized deep link is necessary, the token must be short-lived and least-privileged; never reuse broker API credentials.

## 13. Error Handling and Safe Responses

When an address is invalid or disallowed, return validation/policy errors mapped per OSB and framework conventions. Never return internal network details or full DNS resolution results to the caller.

| Situation | Behavior |
|---|---|
| Malformed URL or unsupported scheme | Reject at validation |
| Host not on allowlist | Reject by policy without connecting |
| Host resolves to forbidden IP | Reject by SSRF policy |
| DNS fails to resolve | Reject or return appropriate dependency error; never fall back to an arbitrary address |
| Redirect to another host | Stop or re-verify the entire policy before every hop |
| Invalid TLS certificate | Never bypass certificate verification |
| Misconfigured dashboard base URL | Fail fast at startup or omit advertising dashboard URL |
| Route service endpoint unreachable from router | Do not advertise an unready endpoint; fix topology/health first |

Never return detailed internal errors such as which firewall rule blocked an internal IP to the caller. Return concise public messages and record policy decision details in access-controlled internal logs.

## 14. Testing URL Policies and SSRF Controls

Testing must cover parsers, policies, and real outbound connection paths:

| Group | Input/Scenario | Expected Result |
|---|---|---|
| Scheme | `http://host` when only HTTPS is allowed | Rejected |
| Authority | URL containing `user:pass@host` | Rejected |
| Host allowlist | `console.example.com` | Accepted if permitted by configuration |
| Spoofed host | `console.example.com.attacker.test` | Rejected |
| Suffix bypass | `evil-example.com` | Rejected |
| Local addresses | Loopback, link-local, metadata IP | Rejected unless covered by an explicitly approved policy |
| Private endpoints | Private CIDR registered for tenant | Accepted only when matching plan/tenant policy |
| IPv6 | IPv6 literals, IPv4-mapped IPv6, zone IDs | Canonicalized and checked against CIDR policy |
| DNS rebinding | DNS flips from public to private | Connection still blocked by pinning/egress policy |
| Redirect | Allowlisted host returns 302 to forbidden host | Not followed or new hop rejected |
| Encoded paths | `%2f`, `%5c`, `%2e%2e`, and double encoding | Cannot escape path namespace |
| Host header | Spoofed `Host` or forwarded header from client | Does not alter dashboard base URL |
| Secret leakage | Token in query, logs, or errors | Secret is not leaked |
| Route ownership | Route owned by another tenant | Rejected by authorization |
| Reachability | Router cannot reach `route_service_url` | Misconfigured topology endpoint not advertised |

Unit tests for URI parsers alone do not prove SSRF protection. Include integration tests with simulated DNS, redirecting HTTP servers, IPv4/IPv6 test networks, and deployment-level egress policies. Never hit real metadata endpoints in tests; simulate addresses with test fixtures or network sandboxes.

## 15. Common Mistakes

- Taking `dashboard_url` from request parameters or the `Host` header.
- Returning `route_service_url` from a consumer-provided URL.
- Checking only whether a string starts with `https://`.
- Using simple regexes instead of URI parsers and domain boundary checks.
- Allowing all private IPs or ports simply because the service broker connects to internal networks.
- Validating DNS once and letting the HTTP client re-resolve it later.
- Automatically following redirects without validating the new host/IP.
- Ignoring TLS certificate errors just to make connections succeed.
- Putting tokens or passwords into query strings.
- Checking only route syntax without checking tenant ownership.
- Using one generic hostname policy across Cloud Foundry, Kubernetes, and every service plan.
- Assuming validation inside the broker replaces an egress firewall.

## Conclusion

`dashboard_url` and `route_service_url` are broker-published URLs, so they must be built from trusted configuration or a service registry and checked for scheme, host, port, path, and sensitive data before being returned. Routes, hostnames, and endpoints sent by platforms or consumers are untrusted inputs; they must be parsed, canonicalized, authorized, and subjected to network policy before the broker or workers connect to them. SSRF prevention requires allowlists, DNS/IP checks, redirect controls, connection pinning, and egress firewalls; open redirect prevention requires never trusting `Host` headers or caller-supplied URLs. Combining per-platform validation, tenant authorization, TLS, and tests covering DNS/redirect edge cases enables a Spring Cloud service broker to publish stable endpoints without opening access to internal networks or exposing customer data.
