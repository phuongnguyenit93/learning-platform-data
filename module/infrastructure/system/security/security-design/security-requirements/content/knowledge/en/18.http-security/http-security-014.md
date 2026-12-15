# Proxy Trust Boundary

## 1. Objectives and scope

A proxy trust boundary defines what a component is trusted to assert about a request, under which connection and configuration conditions. In an HTTP system with reverse proxies, gateways, or load balancers, an application may receive info about clients, schemes, and hosts via forwarding headers. Those values hold security meaning only when their asserting source and transmission paths are controlled.

For example, `X-Forwarded-For` can help an application know the client address before the proxy. Yet if the application treats any value in this header as truth, a client can self-declare another address to influence counters, audits, or network-address-based decisions.

In security requirements design, saying "the application runs behind a trusted proxy" is insufficient. Which proxies, which fields they may set, how the backend verifies the source, how out-of-boundary data is handled, and behavior when forwarding chains are invalid must be explicitly specified.

After this lesson, learners can:

- Distinguish direct peers, inferred clients, and authenticated user identities.
- Model hops and each proxy's authority over metadata.
- Specify handling of `Forwarded`, `X-Forwarded-*` headers, and internal identity headers.
- Preserve trust boundaries across multiple entry paths, hop-count changes, or TLS termination.
- Write acceptance criteria for metadata spoofing, direct backend access, and conflicting data.

This lesson focuses on trust contracts between components. It does not replace product-specific configuration docs or independent requirements on authentication, authorization, TLS, and HTTP parsing.

## 2. Modeling paths and assertion sources

### 2.1. A request traverses multiple connections

Consider the illustrative model:

```text
Client C
    → Edge proxy E
    → Load balancer L
    → Application A
```

Application A connects directly with L. If TLS exists between A and L, that session authenticates and protects the A/L segment per its configuration; it does not prove all information C sent earlier is accurate.

Documentation addresses can be used to follow the example:

```text
C: 198.51.100.24
E: 192.0.2.10
L: 192.0.2.20
```

These are illustrative addresses, not network configuration of a real system. In this model, A needs to know its direct peer is L and accept metadata only per the contract of L, E, and defined ingress constraints.

### 2.2. Three types of identity that must not be conflated

| Information | Meaning | Does not prove on its own |
| --- | --- | --- |
| Direct peer | Party establishing the inbound connection to the receiving component | Who the end user is |
| Inferred client address | Address recovered via proxy chain and policy | Which business permissions the principal holds |
| Application identity | User or service identified via authentication mechanism | That all network metadata in the request is trustworthy |

A private address does not mean administrator. A request arriving from a permitted proxy also does not mean the end user may read all data. Those conclusions need independent rules.

### 2.3. Trust must bind to a specific assertion

An edge proxy may be trusted to confirm the client-facing connection's scheme and record the peer address it observed. It does not necessarily hold authority to determine business tenants or admin roles.

An authentication gateway may be allowed to send verified identities to the backend under a dedicated contract. Yet that authority requires conditions such as verified gateway identity, stripped caller headers, and no backend ingress bypassing the gateway.

Trust should be expressed as:

```text
Which component is authorized to assert which data field,
over which channel, and what conditions must the receiver check before using it?
```

## 3. Forwarding headers are sourced data, not self-proving evidence

### 3.1. Forwarded and X-Forwarded-*

`Forwarded` is the standardized header for proxies to pass info such as `for`, `proto`, and `host`. However, RFC 7239 explicitly states this data can be modified by nodes, including clients, so mere presence or valid syntax creates no trustworthiness. [RFC 7239, section 8.1](https://www.rfc-editor.org/rfc/rfc7239.html#section-8.1)

An illustrative value:

```http
Forwarded: for=198.51.100.24;proto=https;host=portal.example.test
```

Systems also use another header family, such as:

```http
X-Forwarded-For: 198.51.100.24
X-Forwarded-Proto: https
X-Forwarded-Host: portal.example.test
```

Do not assume both forms share identical grammar, chaining rules, or precedence across all libraries. The system must select a supported contract and control remaining forms so components do not draw differing conclusions.

### 3.2. Classifying metadata by impact level

| Data | Common uses | What to control |
| --- | --- | --- |
| Client address | Rate limiting, audits, anomaly detection | Address source and hop-determination algorithm |
| External scheme | Redirects, self-referencing URLs, session handling | Which proxy confirms upstream connection and which values are valid |
| Host/authority | App selection, absolute links, caching | Approved host catalog and route mappings |
| Original prefix/path | URL construction, post-rewrite routing | Permitted transformations and consistent semantics |
| Internal user/role/tenant | Backend auth and authorization | Identity source, protection channel, and delegation scope |
| Request/trace ID | Log correlation | Length, format, trust scope, and avoiding confusion with identity |

Not all metadata carries equal risk. A field used for diagnostics can be recorded as self-declared data, whereas a field used to bypass a security check requires stronger trustworthy grounding.

### 3.3. Example of client self-declared data

An external request may contain:

```http
GET /requirements HTTP/1.1
Host: portal.example.test
X-Forwarded-For: 127.0.0.1
X-Forwarded-Proto: https
X-User-Role: ADMIN
```

Secure design expects these self-declared fields neither turn the caller into localhost, nor prove the initial connection was HTTPS, nor grant admin roles. Boundary proxies must handle them per contract before generating metadata for downstream components.

## 4. Establishing the trust boundary

### 4.1. Verify peers using info not taken from the evaluated header itself

Before trusting forwarding headers, the receiving component must know the request came from a permitted peer. Grounds may include service identity authenticated via mTLS, network policies, and connection-observed source addresses per deployment model.

Never use a caller-sendable header like `X-Trusted-Proxy: true` to validate that same caller. If using client certificates, verify peer identities authorized to act as proxies, rather than just checking signatures from some CA.

A broad CIDR containing both proxies and unrelated workloads can over-expand boundaries. The trusted source list must reflect exact components authorized to set metadata under contract.

### 4.2. Preserve original peer before normalization

A real-IP module or filter may replace the request's address property with the inferred client address. Afterward, familiar field names like remote address may no longer be the original socket peer address.

Implementation requirements must state where the original peer is retained and where normalized results are stored. Never decide "whether to trust the proxy" using an address already recovered from the very header being checked.

### 4.3. Block paths bypassing the boundary

If the application is only meant to receive requests via L, that serving listener must be protected so out-of-contract sources cannot hit the backend directly and send spoofed metadata.

Entry paths typically needing inventory include direct instance addresses, admin listeners, internal endpoints, backup routes, and cross-region paths. "Public URL goes through gateway" does not prove every way of reaching the backend passes through the gateway.

If the system intentionally permits both direct and proxied access, two clear handling branches are required. Direct requests must not enjoy proxy metadata trust merely because headers are present.

### 4.4. Protect channels between trusted components

Edge-generated metadata can still be altered en route to the backend if those segments lack protection per the threat model. Integrity and peer authentication must be defined for every segment, not only client-to-edge.

A compromised trusted proxy can also make false assertions within its permitted scope. Boundary design does not eliminate responsibility to harden proxies, limit their authority, and provide investigative evidence.

## 5. Generating canonical metadata at entry points

### 5.1. Strip values from out-of-boundary sources

At the transition from untrusted sources to system-controlled chains, policy must specify which headers are stripped or reset. Spring documentation stresses handling both `Forwarded` and the `X-Forwarded-*` family at boundaries, avoiding leaving one form unstripped to be read by another component. [Spring Framework: Forwarded Headers](https://docs.spring.io/spring-framework/reference/web/webmvc/filters.html#filters-forwarded-headers)

Example policy for an edge directly receiving untrusted clients:

```text
1. Determine data from actual connection and listener.
2. Check authority against configured host and route catalog.
3. Strip client-sent forwarding metadata or internal identities.
4. Regenerate fields the edge is authorized to assert.
5. Forward request to downstream peer over protected channel.
```

This is an illustrative policy, not a mandatory config for every topology. If a trusted CDN sits in front of the edge, authenticate the CDN and define precisely which metadata it is accepted to provide. Do not strip needed info arbitrarily only to guess it back at the backend.

### 5.2. Do not retain a secondary header that creates contradictory conclusions

Suppose a proxy resets `X-Forwarded-Proto` yet leaves client-sent `Forwarded` intact, while the framework prioritizes `Forwarded`. Sanitizing one header fails to assure the scheme the application uses.

Policy must list metadata formats actually processed and rules for unsupported formats. If multiple equivalent sources are permitted, define reconciliation and conflict handling; never let individual libraries pick different sources.

Similarly, internal headers like user, role, or client certificate info carry meaning only within a dedicated contract. An infrastructure-sounding header name does not make itself trustworthy.

### 5.3. Host and scheme must satisfy independent contracts

`Host` or `:authority` participates in HTTP-layer routing, so it is not an approved identifier just because the request reached the server. RFC 9110 notes host/port manipulation risks for routing and caching. [RFC 9110, section 7.2](https://www.rfc-editor.org/rfc/rfc9110.html#section-7.2)

Systems need a public authority catalog or controlled tenant/host mapping. If a proxy rewrites host to an internal backend service name, document that rewrite; do not force hosts at every hop to match when the architecture intentionally transforms them.

External schemes confirmed by proxies may differ from backend-segment protections. A trustworthy `https` value for client/edge still does not prove edge/backend uses TLS.

### 5.4. Invalid data must not elevate trust levels

Headers may be missing, multi-valued, oversized, contain invalid tokens, or mismatch topology. Parsers matching the chosen format and processing resource bounds are required.

If mandatory info for a decision cannot be determined, follow specified failure behavior. Never pick a permissive value like localhost or internal to proceed with high-trust actions.

Some formats may be valid without providing a concrete IP address. Metadata usage must distinguish "address unknown" from "allowed to skip checks".

## 6. Client IP chains: algorithms must bind to topology

### 6.1. Example chain controlled by two proxies

In topology `C → E → L → A`, suppose E resets XFF to C's address as it observed and L appends peer E's address at the end. A receives:

```text
A's direct peer: 192.0.2.20

X-Forwarded-For: 198.51.100.24, 192.0.2.10
```

The desired result is client address `198.51.100.24`, based on the exact two-hop contract. The last address in XFF is E, not client; the socket address is L, also not client.

Never use a blanket rule "always pick first element" or "always pick last element" across all topologies. You must know which proxy wrote which element and whether requests actually traversed those proxies.

### 6.2. Walk backward from the known peer

An address-resolution model can start from the verified direct peer, inspect the chain from the side nearest the receiver, and step backward only through hops within trusted scope. Upon hitting an untrusted boundary, earlier parts must not be used as stronger evidence.

For instance, if a design retains client-declared prefixes, the chain might be:

```text
203.0.113.66, 198.51.100.24, 192.0.2.10
```

Here `203.0.113.66` is an illustrative client-declared value. The correct algorithm under the chosen model must stop at C's boundary, never attributing that prefix to the caller. Under E's reset policy in the earlier section, the self-declared prefix would be stripped at E.

Products express configurations differently. Envoy has mechanisms based on remote address, trusted hop count, or CIDR-based origin detection; these options cannot be understood by header name alone. [Envoy: X-Forwarded-For](https://www.envoyproxy.io/docs/envoy/latest/configuration/http/http_conn_man/headers#x-forwarded-for)

### 6.3. Fixed hop counts require fixed paths

A right-to-left N-hop counting policy works if all requests on that listener traverse the exact defined topology. If a shorter path exists or a route bypasses CDN, the same N can point into a caller-controlled slot.

Hence, topology changes must trigger re-evaluating the algorithm. Never merely increment hop counts until logs display an address that looks right in one request.

### 6.4. Real-IP configs do not authorize all sources automatically

For example, NGINX separates declaring trusted sources with `set_real_ip_from`, choosing the header with `real_ip_header`, and chain handling with `real_ip_recursive`. Read the combined meaning of these configs rather than just enabling a recursive option. [NGINX: ngx_http_realip_module](https://nginx.org/en/docs/http/ngx_http_realip_module.html)

The list of hops trusted when parsing chains and the list of peers allowed to enter a listener are related conditions that do not replace one another. A hop appearing validly in a chain does not mean it is allowed to bypass prior layers to connect directly.

## 7. Specifying verifiable security requirements

### 7.1. Baseline requirement

```text
REQ-PROXY-01 — Trust source of request context

The application may use forwarding metadata for security decisions only when
requests arrive from permitted peers, over approved entry paths, and metadata
satisfies contracts for format, assertion source, and topology.

Metadata from out-of-boundary callers must not alter identity, permission scope,
client origin, or connection properties in a privilege-escalating direction.

When mandatory grounds are missing, the system must follow specified error
branches rather than assigning a higher-trust context.
```

### 7.2. Per-boundary requirements

| ID | Requirement content | Acceptance evidence |
| --- | --- | --- |
| REQ-PROXY-02 | Backend listeners accept only peers permitted by deployment model; alternate ingress has independent policy | Network, peer identity, and backup path checks |
| REQ-PROXY-03 | Entry points strip or reset all out-of-boundary metadata forms components could consume | Before/after edge values and requests with multiple header families |
| REQ-PROXY-04 | Client IP is derived by a topology-bound algorithm; never arbitrarily pick chain elements | Spoofed prefix, missing hop, and multi-path cases |
| REQ-PROXY-05 | Scheme and authority are reconciled against approved listeners, routes, and origin catalogs | Redirects, self-referencing links, and conflicting values |
| REQ-PROXY-06 | Internal identity headers are accepted only from components authorized to assert identity under separate contracts | Spoofed role/user requests, wrong-identity peers, and object permission checks |
| REQ-PROXY-07 | Parsers and normalization order prevent components from making contradictory decisions on the same request | Outcomes across filters, frameworks, and business logic |
| REQ-PROXY-08 | Missing or invalid required info must not reach a default-trusted branch | Malformed metadata, peer auth error, and config error requests |
| REQ-PROXY-09 | Topology or real-IP config changes require re-evaluating contracts and evidence | Change records, effective configs, and post-deployment checks |

Each requirement needs an accountable team. For instance, blocking direct access may belong to infrastructure, whereas framework scheme restoration or app link construction belongs to other layers. One proxy config file does not prove the entire contract is right.

### 7.3. Define what is permitted when metadata is missing

A public API may keep processing when exact client IP is unknown if it uses other counters and controls per policy. An operation reserved for proxy-authenticated paths may need complete rejection.

Both behaviors must be specified. Never treat missing IP as a blanket reason to allow or deny without checking which decision depends on that IP.

If fallback values exist, record source and trust level. Observed peer addresses may be factual data about the current connection, yet must not be relabeled as end-user addresses without basis.

## 8. Integrating with Java applications

### 8.1. Normalize once before dependent components

An integration flow can be:

```text
Accept connection and preserve original peer info
    → confirm listener/peer belongs to contract
    → parse metadata in exact chosen format
    → apply topology algorithm and verify authority/scheme
    → build request context with provenance
    → run components needing verified context
    → check business permissions and process request
```

Context should separate directly observed fields from proxy-asserted fields and inferred fields. Never let individual filters or controllers read raw headers and recompute under differing rules.

In Spring, `ForwardedHeaderFilter` can restore request properties from headers, while `removeOnly` mode strips without using them. These features do not replace establishing trust boundaries in infrastructure and at entry points. Check the API and filter ordering of the deployed version. [Spring Framework: ForwardedHeaderFilter](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/filter/ForwardedHeaderFilter.html)

### 8.2. Reduce reliance on self-declared hosts when generating sensitive links

One way to reduce risk is building security links from a configured public origin, rather than using unverified `Host` or forwarded hosts.

The Java example below creates a security-requirement review link. It illustrates only origin sourcing, granting no resource access permissions to whoever opens the link:

```java
import java.net.URI;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.util.Objects;

public final class RequirementLinks {

    private static final URI PUBLIC_ORIGIN =
            URI.create("https://portal.example.test");

    private RequirementLinks() {
    }

    public static URI reviewLink(String requirementId) {
        String value = Objects.requireNonNull(requirementId, "requirementId");
        String encoded = URLEncoder.encode(value, StandardCharsets.UTF_8);

        return PUBLIC_ORIGIN.resolve("/requirements/review?id=" + encoded);
    }
}
```

The origin in the example is an illustrative constant from controlled configuration. Requests with a different forwarded host do not change the link destination. The ID value is placed into the query parameter slot using encoding suitable for that slot.

In multi-tenant systems with dedicated domains, origins can come from a managed registry mapped from a verified tenant. Never replace the registry with domain values callers arbitrarily send in the same request.

### 8.3. Keep other objectives independent

Links to the right origin still need authorization when the resource is opened. Accurate origin config also does not verify client IPs, protect all redirects, or prove backend segments use TLS.

For cookies or authentication callbacks, separate requirements are needed for targets, cookie attributes, and used scheme/host sources. Do not rely on a result like `isSecure()` without knowing whether the framework computed it from the real connection or proxy metadata.

## 9. Consistency across HTTP processing layers

### 9.1. Header trust is not the only boundary

Proxies and backends can disagree on paths, methods, rewrites, or request boundaries. When one layer enforces controls on one representation while the next executes on another, prior controls may fail to protect the final operation.

RFC 9112 describes request smuggling as a consequence of protocol parsing differences between receivers. This lesson does not detail crafting such requests, yet proxy/backend requirements must treat parsing consistency as part of the boundary. [RFC 9112, section 11.2](https://www.rfc-editor.org/rfc/rfc9112.html#section-11.2)

### 9.2. Specify valid transformations

If a proxy strips a public prefix or rewrites host to an internal service name, document the transformation and which components are authorized to apply it. Headers about original paths or prefixes must not become a way for callers to target another protected route.

Access conditions should align with the actions and resources the backend actually processes. A URL-string ACL at the gateway does not replace business permission checks on post-routing actions.

### 9.3. Control conflicts and parser resources

Contracts should define handling of duplicate headers, overly long strings, hop counts exceeding limits, IPv4/IPv6, and values uninterpretable as required data types. Limits need operational rationale and verification, not just stopping parsers from throwing exceptions.

Never write a naive string splitter and assume it supports all forms of `Forwarded`. Elements like quoted values, ports, or non-IP identifiers must be handled per chosen format.

For conflicting data affecting sensitive decisions, policy may mandate rejecting or discarding out-of-contract sources. Crucially, all dependent layers must see the same normalized result—never one layer trusting `Forwarded` while another trusts a contradicting value in `X-Forwarded-*`.

## 10. Acceptance matrix

### 10.1. Separate configuration, source, and impact checks

Evidence should have three parts: configuration showing who is trusted, observations confirming where actual requests traverse, and results proving security decisions are unaltered by self-declared metadata.

A log showing the right client IP in a normal request does not prove anti-spoofing. A firewall blocking direct access also does not prove the edge stripped client headers.

| Scenario | Expectation per sample contract | What to observe |
| --- | --- | --- |
| Request via exact E and L, valid metadata | Context restored accurately | Original peer, chain, scheme/host, and derived result |
| Client sends spoofed XFF before reaching E | Cannot control verified client IP | Value post-sanitization and corresponding rate limit/audit key |
| Client sends conflicting Forwarded and X-Forwarded-* | No two contradictory security contexts | Context across dependent components |
| Client self-sends internal user/role/tenant | Granted no permissions from those fields | Actual identity and authorization result |
| Unauthorized source calls backend directly | Blocked per ingress policy | Network or peer auth layer and zero business impact |
| Peer holds valid cert yet lacks proxy identity | Not treated as authoritative proxy | Certificate identity and listener decision |
| Required header missing or malformed | Follows specified error/fallback branch | No self-assigned localhost or internal privileges |
| Unlisted host or spoofed forwarded host | Alters no routes or sensitive origins out of contract | Redirects, links, and tenant/host mappings |
| Hop count changes or traverses shorter path | Never derives caller-controlled data as verified | Topology and algorithm outcome |
| Error request or async dispatch takes another handling path | Same trust source boundary remains active | Context and responses of corresponding handling paths |

If policy blocks at network or TLS layers, observing an HTTP status is not mandatory. Criteria must verify the exact layer designed to reject the request.

### 10.2. Address anti-spoofing scenario

```text
Given:
  Client C reaches the app via configured path E → L.
  Rate limit or audit uses client address from verified context.
  E directly observes C's source address under the test model.

When:
  C sends identical requests while varying self-declared X-Forwarded-For values.

Then:
  Self-declared values create no new verified client addresses.
  Requests remain under accurate counting or audit scope per policy.
  No request is treated as localhost merely from header contents.
  Evidence shows what E generated and what L transformed.
```

Scenarios must hold fixed the conditions being compared. If the real network source also changes, differing outcomes alone cannot prove headers controlled the address.

### 10.3. Link origin scenario

```text
Given:
  Absolute-link generator uses approved public origin.

When:
  Requests send Host or forwarded host differing from permitted origin.

Then:
  Request is rejected or handled per specified mapping.
  Links, callbacks, or Location carry no caller-chosen origin.
  No sensitive data is sent to an out-of-contract host.
```

Cases where proxies validly rewrite to internal backend hosts need controls. Without distinguishing intentional rewrites from spoofing, verification suites may reject valid requests or miss flawed mappings.

### 10.4. Verify all permitted entry paths

Cover listeners, IPv4/IPv6, deployment regions, CDN paths, and in-scope backup routes. Lists can be sampled by architecture, yet rationale is needed for what shares representative coverage.

Checking only the public hostname fails to detect an accidentally exposed backend address. Conversely, blocking backend access from the Internet fails to catch an unauthorized internal workload still sitting inside an overly broad trusted CIDR.

## 11. Operational observability and configuration lifecycle

### 11.1. Log provenance, not just final values

Audits may need direct peer or proxy identity, inferred client IP, policy/config version, and reason codes when metadata is rejected. Fields should carry clear provenance-reflecting names rather than labeling everything generically as client.

Never log raw secrets, tokens, or sensitive certificate data to prove proxy paths. Raw headers from untrusted sources also need length bounds and safe encoding to avoid corrupting log structures.

Proxy chain info can expose network topology and personal data. Never reflect full chains back in client responses without an approved need. [RFC 7239, sections 8.2–8.3](https://www.rfc-editor.org/rfc/rfc7239.html#section-8.2)

### 11.2. Topology changes are security changes

Adding a CDN, removing a load balancer, swapping TLS terminators, or moving to a mesh can alter hop counts, observable connection sources, and metadata produced on each segment.

Every change must update peer lists, data-field contracts, and acceptance criteria. A hop-count config that worked once does not stay right after rolling out to a different topology.

### 11.3. Rollbacks must not expand trust unboundedly

When configuration errors occur, roll back to an approved, verified state. Never hotfix by trusting all CIDRs, accepting all hosts, or accepting identity headers from all sources.

Temporary exceptions need scope and retirement paths. If mandatory conditions for sensitive operations cannot be preserved, follow finalized error branches instead of raising trust levels to restore traffic.

### 11.4. Assignment by enforcement boundary

| Component | Typical responsibility |
| --- | --- |
| Edge infrastructure team | Strip out-of-boundary metadata, check hosts, establish observed attributes |
| Network/platform team | Restrict entry paths and protect channels between proxies/backends |
| Application team | Normalize context in right order, control sources for URLs, audits, dependent decisions |
| Auth/authz team | Define forwarded identity contracts and keep business permissions independent |
| Verification team | Confirm spoofing alters no decisions while covering real topologies |

## 12. Mistakes to avoid

### 12.1. Trusting all private addresses

Private addresses describe network address types, not proving a peer is authorized to proxy or assert identity. Small, clear boundaries tied to delegated authority are needed.

### 12.2. Using headers to validate headers themselves

Self-declared fields like "internal", "trusted", or "admin" cannot generate proof. Grounds must come from connections, identities, or independently protected mechanisms.

### 12.3. Picking the first XFF element as the original address

Prefixes may be client-sent or come from unverified chain segments. A topology-bound algorithm is needed, not merely list display order.

### 12.4. Enabling forwarded handling in multiple layers without understanding order

Containers, internal proxies, and app filters can all alter request attributes. Results may be reprocessed or lose the original peer. Define one normalization flow and verify the context security layers actually consume.

### 12.5. Assuming gateway checks eliminate backend authorization

An accurate metadata boundary grants callers no object permissions. Backends must still protect actions and resources per identified principal.

### 12.6. Evaluating using one request with a right-looking displayed address

That proves only one normal path. Evidence needs spoofed requests, direct paths, missing-hop chains, and relevant conflicting cases.

## 13. Sample requirement record

A record for an application listener can be written as:

```text
Asset:
  Integrity of request context used for audits, rate limits, URLs, and permissions.

Topology:
  Client → E → L → A; all other routes have independent policies or are blocked.

Trusted sources:
  A accepts contract metadata only from verified L.
  E and L may assert only fields within delegated authority.
  User identities and business permissions have separate contracts.

Processing:
  E strips out-of-boundary self-declared metadata and generates permitted standard fields.
  L forwards or appends strictly per defined topology.
  A preserves original peer, verifies source, parses chain, and builds unified context.
  Host/scheme are reconciled against config mappings and usage purpose.

Error branch:
  Missing or malformed metadata must never yield internal privileges or localhost values.
  Unauthorized entry paths must not reach protected business actions.

Evidence:
  Peer/route configs, pre- and post-proxy requests, normalized context,
  spoofing tests, direct access, topology changes, and actual impact.
```

Proxy trust boundary meets its objective when applications trust assertions strictly within the scope where their source holds authority and has been verified. Security requirements must connect connection paths, metadata sources, normalization, and data-usage decisions, rather than granting trust to a header based solely on its name.
