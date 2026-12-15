# Outbound request allowlist

## 1. Objective of an allowed-destination list

**Outbound request allowlist** is a policy permitting a workload to send outbound requests only to approved destinations, operations, and contexts. Decisions must bind to the sender, business purpose, recipient, data, and actual enforcement point.

In the **Communication security** chapter, allowlists reduce the risk of:

- Servers being abused to send requests to internal services or management resources.
- Data and credentials being transmitted to unauthorized locations.
- An initially valid connection being redirected to another destination.
- Workers or libraries bypassing network enforcement gates.
- Revoked destinations continuing to receive requests from queued jobs or existing connections.

An allowlist is not merely a list of domain strings. A verifiable requirement must answer: **which workload may call which destination, over which protocol and operation, carrying what data, connecting to which actual address, and under what conditions it must be blocked**.

OWASP distinguishes cases where systems call only predetermined applications from cases requiring user-selected destinations. For predetermined destination sets, application- and network-layer allowlists are critical defenses against SSRF. [Source: OWASP SSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html).

After this lesson, learners can write requirements covering destination registration, URLs, DNS, connection addresses, redirects, credentials, logging, and testing to link risks to enforcement architecture.

**Domains, paths, and numeric thresholds below are illustrative specification examples, not default configurations.**

## 2. Running scenario: case-status webhook

A multi-tenant records-management platform sends processing notifications to partners. Tenant is an organizational boundary; tenant A must never use tenant B's configuration or credentials.

Instead of accepting an arbitrary URL in each job, workers receive a destination ID. A configuration service maps that ID to an approved endpoint.

Example:

```text
Destination ID: partner-a-status
Workload:       document-notification-worker
Tenant:         tenant-12
Purpose:        Send case-processing status
Scheme:         https
Host:           hooks.partner-a.example.test
Port:           443
Method:         POST
Path:           /v1/document-status
Credential:     Dedicated reference for this destination
Redirect:       Do not follow automatically
```

These fields require an authoritative management source. They do not become trustworthy merely by being placed in a config file or carried inside an internal message.

### 2.1. Threat model

| Scenario | Risk |
|---|---|
| Job contains URL to management service | Workload uses server network position to access out-of-purpose resources |
| URL merely embeds partner name in query or userinfo | String matching misidentifies host |
| DNS for allowed host points to forbidden address | Domain check alone fails to protect connection address |
| DNS changes after check yet before connect | Actual request goes to an unapproved destination |
| Endpoint returns redirect elsewhere | HTTP client automatically escapes initial destination restriction |
| Request forwards user `Authorization` or `Cookie` | Out-of-scope credential exposure |
| Proxy or SDK uses a different resolver | Actual connection bypasses designed checks |
| Destination revoked while job waits | Worker continues sending data under stale config |
| Oversized, slow, or heavily compressed response | Exhausts connections, memory, or workers |
| Valid partner receives overly broad data | Right destination allowlist still fails to stop business data leakage |

### 2.2. Sample traceability chain

| Element | Example |
|---|---|
| Risk | Worker sends case data to an endpoint outside tenant scope |
| Objective | Send only allowed fields to approved destinations for the exact tenant and purpose |
| Requirement | Destination ID checked against workload, tenant, endpoint, and payload profile at send time |
| Design | Versioned policy store, shared connector, egress enforcement |
| Evidence | Alter destination, tenant, redirects, and DNS in test environment; observe actual target and bytes sent |

## 3. Specifying an allowlist entry

### 3.1. Entries need multiple dimensions

| Field | Content to specify |
|---|---|
| Owner | Responsible business and engineering team |
| Workload | Which service identity may use this entry |
| Tenant or scope | Dedicated, shared, or restricted to an organization group |
| Purpose | Data type or action being sent |
| Origin | Scheme, canonical host, and effective port |
| Operation | Method, constrained path or template, permitted query |
| IP policy | Addresses or address groups eligible for connection |
| TLS | Endpoint identity to verify and trust profile |
| Credential | Type, retrieval source, and bound scope |
| Redirect | Forbidden or hop count, re-evaluation rules |
| Resources | Timeouts, byte limits, concurrency, and retries |
| Lifecycle | Status, review date, expiration, and revocation |
| Evidence | Approving person or service, version, and verification outcomes |

An allowed host does not mean every path, method, and payload on that host is allowed. For example, permission to send status updates does not implicitly cover calling that partner's admin APIs.

### 3.2. Prefer logical identifiers when destinations are fixed

In the example, business requests select only a destination ID they are authorized to use. The server builds the URL itself from configuration and validated parameters.

This avoids accepting arbitrary URL syntax on every request. However, destination IDs still need authorization; never let clients guess another tenant's ID and use its credentials.

If the product supports self-registered webhooks, define an endpoint evaluation and registration-permission workflow. Domain-control verification helps confirm the recipient, yet does not prove the network address is always safe or that all data may be sent there.

A list where users can add any URL and activate it immediately provides security protection only to the extent registration conditions are genuinely enforced. Never claim it is a trusted-partner list without corresponding backing.

### 3.3. Internal destinations must be a separate case

Some workloads legitimately need to call internal services. Never apply a blanket "all private addresses forbidden" rule across every business flow without considering architecture.

Separate internal-connector profiles from public-webhook profiles. Only authorized workloads, service identities, and specific internal targets may be used. Never expose internal-call privileges as an option on user-supplied URL features.

## 4. URL parsing and normalization

### 4.1. Never use `contains` or `startsWith` on raw URLs

URLs contain distinct components such as scheme, authority, host, port, path, and query. RFC 3986 specifies URI syntax and processing rules; security comparisons must operate on components parsed per profile, not substrings that look like domains. [Source: RFC 3986, Section 3](https://www.rfc-editor.org/rfc/rfc3986.html#section-3).

If the actual host is elsewhere while the partner's name appears in userinfo, path, or query, that does not satisfy a host allowlist.

In the example webhook profile:

- Accept only absolute URLs using `https`.
- Host must exactly match the registered entry after defined normalization.
- Effective port must be 443.
- Reject userinfo or fragments.
- Reject IP literals supplied by business requests.
- Reject control characters or ambiguous representations outside contract.
- Never fall back to another scheme on parsing errors.

These restrictions are profile choices; a system with different needs must specify and test separately.

### 4.2. Hostnames and domain scope

Specify handling of letter case, trailing dots on hostnames, and internationalized domain names. In the example, configurations store canonical ASCII hostnames; IDNs, if supported, pass through conversion and evaluation at registration.

Never use suffix checks without label boundaries. A name containing an allowed domain string is not automatically a valid subdomain of that domain.

Wildcards need explicit scope and ownership. Allowing all subdomains is appropriate only when the organization genuinely controls and accepts every child target, including multi-tenant services or forgotten records.

### 4.3. Paths and queries can also change semantics

If the profile permits only `POST /v1/document-status`, never let clients swap the path to another endpoint.

Path parameters are validated against schemas and component-encoded rather than arbitrarily string-concatenated. When joining with a base URL, never allow a parameter to become an absolute URL or alter authority.

Query parameters need explicit allowlists and value domains. Never let parameters steer a downstream forwarding target if that expands data scope outside policy.

Application policy controls only where it sends directly; an authorized partner still needs contractual commitments and controls governing how they handle data after receipt.

## 5. DNS, actual addresses, and connection time

### 5.1. An allowed name is not enough

An allowed hostname can return multiple addresses or change answers over time. Control both the destination name and the address the actual connection uses.

The public-webhook profile in the example rejects disallowed destination classes such as:

- Loopback, link-local, and addresses unsuitable for public outbound connections per policy.
- Private networks or internal organizational networks.
- Multicast, unspecified addresses, and unsuitable special-purpose ranges.
- Metadata, management, or control-plane endpoints in the protection catalog.

Maintain classification catalogs for IPv4, IPv6, and infrastructure routing reality. Never block a single address or familiar IPv4 range and assume full coverage.

A public address does not automatically become valid either: it must still belong to a request to an allowlisted host and purpose.

### 5.2. Evaluate full resolution results

Inspect all candidate addresses the HTTP client might pick, including A, AAAA, and final results across alias chains per the resolver used.

In the example, if the result set contains any profile-forbidden address, reject the request rather than letting the client try another address uncontrolled. A system may adopt another strategy, yet must prove every real address attempted is valid.

The host compared against the allowlist is the registered endpoint name. A resolution alias does not automatically become a new target URL the application is authorized to call.

Representations such as IPv4-mapped IPv6 must be interpreted properly before classification. If infrastructure translates or rewrites addresses, policy must protect the actual reachable endpoint rather than just pre-translation strings.

### 5.3. Bind checks to the actual connection

A common bug:

```text
Resolve to check -> valid result
HTTP client resolves again independently -> different result
Connects to unchecked address
```

This is a time-of-check to time-of-use gap, linked to DNS rebinding or normal DNS changes.

Design requires one of these provable mechanisms:

- The connector dials the exact checked address set without opening another resolution path.
- An egress proxy or network layer performs resolution, classification, and enforcement at connection creation.
- An equivalent mechanism binding the decision to the real final destination.

Merely lowering DNS TTLs or checking at registration time is insufficient for subsequent connections.

### 5.4. Preserve exact TLS identity

When connecting to a checked address, TLS must still verify the registered hostname identity. SNI and authority must never be changed arbitrarily by input.

Never disable hostname verification merely because the client opens the socket using an approved IP. A network-valid IP does not prove the remote party is the intended peer.

When certificates are invalid or identity cannot be verified, send no HTTP credentials or business payloads. The example profile disallows TLS early data for requests carrying sensitive data.

### 5.5. Retries, pools, and alternate connections

Every new connection attempt or fallback address must remain under control. Never let library fallback mechanisms select an unevaluated destination.

New requests over connection pools must still check current destination policy. An existing connection created prior to revocation must not permit sending further out-of-policy requests.

If using connection coalescing or alternate routes, prove authority and destination address for each request remain compliant with the profile. Never treat a TLS connection capable of serving multiple hostnames as grounds to skip per-request checks.

## 6. Redirects and secondary requests

### 6.1. Redirects are new destination decisions

A valid endpoint can return a `Location` pointing elsewhere. If the HTTP client follows redirects automatically, the initial allowlist no longer governs the next request.

In the example webhook profile, automatic redirect following is disabled. 3xx responses record as undelivered; workers never re-send payloads or credentials to `Location`.

If a product genuinely requires redirects, re-evaluate every hop for URL, DNS, IP, TLS, method, data, and credentials; cap hop counts and forbid downgrading to HTTP.

Redirect status codes differ in preserving or changing methods and bodies. Never rely on library defaults for sensitive operations. [Source: RFC 9110, Section 15.4](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.4).

### 6.2. Do not forward credentials by inertia

Even where redirects are permitted, attach credentials only if the new destination belongs to the exact accepted scope. Never carry `Authorization`, `Cookie`, or the initial target's secret to another origin.

Changing URLs is not merely changing where responses are read; it can leak data the moment the follow-up request leaves.

### 6.3. Dependencies generating additional requests

An HTML parser, PDF renderer, document processor, or SDK can fetch additional resources on its own. Those secondary requests also fall under policy scope.

If a feature only sends webhooks, do not enable response-content URL fetching. If another need exists, bring request-issuing components into the inventory and enforcement points.

## 7. Credentials, headers, and outbound data

### 7.1. Credentials bound to destination and purpose

Credentials must come from a managed source scoped by destination, tenant, and API scope. Never share one broad token across all endpoints for convenience.

Workers fetch and attach credentials only after the destination passes profile checks. Never use workload credentials to answer authentication challenges from an arbitrary target.

Tenant A's credentials must never be used when a job declares tenant B. Registered destinations for another purpose must not automatically receive the same payload either.

### 7.2. Headers are not arbitrarily client-controlled

Define an explicit list of permitted headers. In the example:

- `Host` or authority constructed from the approved endpoint.
- `Authorization` pulled from the destination's credential profile.
- `Content-Type` chosen by the connector per schema.
- Delivery ID generated per stable operation.
- Never forward raw headers from user requests.

Session cookies, `Proxy-Authorization`, proxy-control headers, or destination-altering headers must never come arbitrarily from business inputs.

Payload signing or mTLS can supplement message and caller authentication, yet do not replace recipient control.

### 7.3. Bound data fields

Webhook payloads include only fields approved for the notification purpose. Never send full case records simply because the partner sits on the allowlist.

Specify what data is sent, for which tenant, when, and whether permissions or current state must be checked prior to sending.

Putting tokens or sensitive data in URLs increases log-exposure risk. Use designed authentication mechanisms and log-redaction rules rather than arbitrarily appending secrets to queries.

## 8. Egress at application and infrastructure layers

### 8.1. Layers hold distinct responsibilities

| Layer | What it can enforce |
|---|---|
| Application or connector | Tenant, purpose, method, path, payload, and credentials |
| Resolver or socket-opening connector | Address sets, real targets, and resolution binding |
| Egress proxy | Workload identity and destinations per real protocol visibility |
| Network policy | Egress paths, addresses, ports, and blocking direct connections |
| TLS | Endpoint identity and channel protection per trust profile |

A proxy simply tunneling `CONNECT` without seeing HTTP inside TLS cannot inspect every path, method, or data field. Never assign it responsibilities it lacks visibility to enforce.

If a proxy terminates TLS to inspect content, it becomes an endpoint able to view sensitive data. Evaluate trust relationships and protect the proxy-to-partner segment.

### 8.2. Prevent bypass paths

Workloads in the example exit only through the designed connector or egress service; direct connections outside permitted network scope must be blocked.

Proxy configs, resolvers, and exceptions must not be controlled by user input. Secondary libraries, background jobs, admin tools, and new workers must all pass through appropriate controls.

If the application sees only the proxy's address, checking socket peer at the application does not prove the final partner address. The proxy layer must enforce resolution and final destination checks with auditable evidence.

### 8.3. Metadata and management services

Metadata or control-plane endpoints must be protected per deployment environment. In cloud environments, inspect both IPv4, IPv6, and service configurations.

For instance, AWS docs describe IMDS along with IMDSv2 session enforcement and access addresses in supported environments. Platform controls complement egress policies without replacing application allowlists. [Source: Amazon EC2 — Instance Metadata Service](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/configuring-instance-metadata-service.html).

Never merely block one familiar metadata URL while allowing all other targets. The core of an allowlist remains opening only genuinely needed flows.

## 9. Resources, errors, and policy lifecycle

### 9.1. Bound valid requests

Even an authorized destination can be slow or return oversized responses. The example profile specifies:

| Component | Illustrative threshold |
|---|---|
| Outbound payload | Max 64 KiB serialized |
| Response body before HTTP decompression | Max 256 KiB |
| Response body after decompression if supported | Max 1 MiB |
| Per-attempt time | Max ten seconds including DNS, connect, TLS, send, and receive |
| Retries | Max three attempts total |
| Delivery deadline | Max 60 seconds from job intake per profile |
| Automatic redirects | Disallowed |

Sub-timeouts must not exceed remaining attempt time and overall deadline. Never grant a fresh full timeout per phase and overrun the total cap.

Retries apply only to eligible errors, use backoff, and never swap destinations to find something "reachable". Before each attempt, re-evaluate destination and current policy.

For `POST` requests capable of creating partner-side effects, timeouts do not prove non-receipt. Require stable delivery IDs, idempotency, or reconciliation per contract rather than just increasing attempt counts.

### 9.2. Evaluate at execution time, not only job creation

Jobs should carry destination IDs and reconciliation metadata rather than storing a permanently authoritative URL.

If a destination is altered, paused, or revoked while a job waits, workers must apply current rules. Never send old data to a new endpoint with a different owner merely because the ID stayed the same.

Changing partners or purposes must pass through authorized configuration workflows with explicit decisions for queued jobs.

### 9.3. Policy failures must not open send paths

If destination, address, or sufficiently fresh policy cannot be verified, send no requests containing business data under an allow-by-assumption fallback.

Queue jobs boundedly or return explicit errors per contract. Never switch to direct egress or disable TLS verification when proxies fail.

When emergency exceptions are needed, exceptions require owner, purpose, workload, destination, expiration, and audit. Never create unexpired wildcards to patch an integration fault.

## 10. Verifiable sample requirement set

### OA-001 — Destination catalog and usage permissions

Every outbound flow in scope must have a destination profile with workload, tenant, purpose, origin, method, path, payload profile, credentials, limits, and owner.

Status-sending workers accept only tenant-authorized destination IDs; never accept arbitrary URLs substituting endpoints per job. Default is deny when no matching entry exists.

Internal APIs, SDKs, workers, and secondary requests belong in the catalog; never exempt checks merely for running on the internal network.

### OA-002 — Parsing and normalization

The webhook profile allows only `https`, exact registered hostname, and effective port 443. Reject userinfo, fragments, IP literals from business requests, other schemes, or out-of-contract ambiguous forms.

Paths and queries build from templates, parameter catalogs, and validated inputs. Never use `contains`, `startsWith`, or generic URL regexes as the sole control.

Hostname canonicalization, IDNs, and trailing-dot rules are managed consistently across registration, connectors, and proxies.

### OA-003 — DNS and connection addresses

Every candidate address the system may try must satisfy the destination profile's IP policy. In the public profile, forbid loopback, link-local, private, management networks, and prohibited special ranges, including IPv6 equivalents.

If the resolution set contains a forbidden address, reject before opening connections to the target in the illustrative profile.

Connection establishment must use the enforced addresses, or delegate to an egress layer capable of real enforcement. Never check via one resolution and let clients re-resolve uncontrolled.

### OA-004 — TLS, authority, and credentials

Before sending HTTP payloads or credentials, verify certificates and registered hostname identity per trust profile. Never disable hostname checks when dialing a selected IP.

Authority, SNI, credentials, and authoritative headers cannot be overwritten by users. Credentials bind to exact destination, tenant, and purpose.

Disallow early data for sensitive requests in this profile. Never forward user `Authorization`, `Cookie`, or proxy headers to uncataloged partners.

### OA-005 — Redirects and derived destinations

Automatic redirect following is disabled. Any 3xx response must not cause workers to issue follow-up requests or forward credentials to `Location`.

If another profile permits redirects, enforce hop limits and re-run full destination, IP, TLS, method, data, and credential evaluations at every hop.

Content-processing libraries must not issue secondary requests outside workload policy.

### OA-006 — Egress cannot be bypassed

Workloads have only designed egress paths. Direct connections or alternate out-of-catalog proxy paths are blocked at infrastructure, not merely by coding conventions.

Proxies must enforce real targets if they resolve or open sockets. Applications remain responsible for tenant, method, path, and data invisible to proxies.

Resolver, proxy, and exception configurations come from authoritative management sources, never untrusted requests or messages.

### OA-007 — Time, bytes, and retries

Enforce thresholds in Section 9, measured on actual paths including proxies and decompression if any. Stop reading when responses exceed budgets; never buffer fully before checking.

Every retry re-checks current profiles and remaining deadlines. Reuse the same delivery ID for the same intent; never mint a new operation to sidestep unknown outcomes.

Jobs exceeding deadlines or violating policy terminate in explicit states without switching to unapproved endpoints.

### OA-008 — Changes and revocation

The target to stop emitting new business requests to a revoked destination is within 60 seconds from decision publication at the authoritative policy source.

Policy stores, caches, workers, proxies, and connection pools must coordinate to meet this bound. New requests on existing connections remain in scope; data sent prior to the decision cannot be recalled via config changes.

If required policy freshness cannot be preserved, stop new sends per profile. Restores or rollbacks must not revive revoked destinations without valid new decisions.

### OA-009 — Data and observability

Send only fields permitted by payload profiles. Never transmit full case records, internal secrets, or other tenants' data just because an endpoint sits on the allowlist.

Audits record workload, authorized tenant, destination ID, policy version, method, route template, decision, actual target address at authoritative layer, and appropriate error codes.

Never log tokens, sensitive payloads, or URLs containing full secrets. Untrusted input data is length-bounded and sanitized before logging; metric labels stay finite-cardinality.

### OA-010 — Pre-activation evidence

Prior to activating a destination or modifying connectors, run tests for valid, out-of-policy, shifting DNS, redirects, bad TLS, and egress-bypass paths in authorized environments.

Never conclude compliance merely because a library returns "valid URL" or one partner request succeeded. Evidence must show forbidden requests never reached targets and transmitted no credentials.

## 11. Reference architecture and execution logic

```mermaid
flowchart TD
    J[Job with destination ID] --> A[Check workload, tenant, and purpose]
    P[Versioned policy store] --> A
    A --> U[Build and parse endpoint per profile]
    U --> D[Resolver and address-set control]
    D --> E[Egress enforcement at connection open]
    E --> T[TLS with exact hostname and trust profile]
    T --> H[Attach allowed headers, credentials, payload]
    H --> R[Send with deadline, byte limits, no redirects]
    R --> O[Outcome, bounded retries, or reconciliation]
    A -->|Fail| X[Reject or bounded hold]
    D -->|Fail| X
    T -->|Fail| X
    E -.-> L[Audit actual target and metrics]
    R -.-> L
```

Conceptual logic:

```text
profile = load_current_authorized_destination(workload, tenant, purpose)
verify_profile_active_and_fresh()
endpoint = build_endpoint_from_profile_and_validated_parameters()
verify_scheme_host_port_path_and_query(endpoint)

connection_plan = resolve_and_enforce_destination(profile, endpoint)
open_only_through_approved_egress(connection_plan)
verify_tls_identity_for_registered_host()

recheck_policy_before_starting_new_http_request()
attach_destination_scoped_credentials_and_allowed_headers()
send_bounded_payload_with_deadline()
read_bounded_response_without_automatic_redirect()

record_result_or_schedule_allowed_retry()
```

This states invariants, not directly runnable code. If an egress proxy handles resolution and connection opening, relevant steps live at the proxy; never assume the application verified the final peer solely from proxy address.

Ordering and coordination protocols must ensure no data leaves before corresponding conditions complete. On TLS errors, a network socket may exist for handshaking, yet zero business payloads or credentials may be sent.

## 12. Testing and acceptance evidence

Tests use DNS, proxies, endpoints, and data managed or authorized by the test team. Never hit real metadata or real internal services to prove blocking rules.

| ID | Requirement | Scenario | Outcome to prove |
|---|---|---|---|
| T-01 | OA-001 | Valid destination with wrong workload, wrong tenant, and wrong purpose | Only right flow sends; no out-of-scope credentials fetched |
| T-02 | OA-002 | Host mismatch while partner name appears elsewhere in URL | Not fooled by substring matching |
| T-03 | OA-002 | Scheme, port, userinfo, fragment, IDNs, and non-contract forms | Consistent parsing and decisions |
| T-04 | OA-002 | Path parameters or base URLs able to alter authority | Cannot change origin or out-of-profile operation |
| T-05 | OA-003 | DNS returns loopback, private, link-local, or forbidden IPv6 forms | No connection opened to forbidden addresses |
| T-06 | OA-003 | Multiple A/AAAA including forbidden address; alias chains | All real candidates governed by same policy |
| T-07 | OA-003 | DNS answer changes between check and connect | Real socket never reaches unenforced target |
| T-08 | OA-004 | Allowed IP with wrong-hostname or untrusted certificate | Zero HTTP payload or credentials sent |
| T-09 | OA-005 | Endpoint returns same-origin, cross-origin, or scheme-downgrade redirect | Redirect-forbidden profile issues no follow-up request |
| T-10 | OA-004, OA-005 | Input supplies arbitrary `Authorization`, `Cookie`, `Host`, or proxy headers | Never forwarded or overwritten out of catalog |
| T-11 | OA-006 | Bypass connector, swap proxy, or dial directly from worker | Infrastructure blocks bypass; actual-target evidence captured |
| T-12 | OA-007 | Slow response, oversized, heavily compressed, or error after partner receipt | Deadlines and byte caps enforce; retries create no out-of-contract duplicate effects |
| T-13 | OA-008 | Revoke while job queues or connection pool stays open | New requests blocked within 60-second bound |
| T-14 | OA-008 | Policy source fails, stale cache, restore pre-revocation config | Never opens send paths or revives destinations |
| T-15 | OA-009 | Payload with out-of-profile fields and logs with secrets | Data neither sent nor logged out of policy |

### Evidence to retain

An acceptance record must capture:

- Destination profile and policy version.
- Tested workload identity, tenant, and purpose.
- Connector, resolver, proxy, and network-policy configurations.
- Resolved address sets, actual connected address, or block reason.
- TLS outcome, method, route, and protected sent/received byte counts.
- Attempt count, deadlines, redirects, and retry decisions.
- Revocation timestamp alongside last allowed request and first blocked new request.

If a forbidden endpoint still observes connections or bodies even though the application ultimately returned an error, pinpoint the exact breach. A client-side "blocked" message does not prove no data left.

Conversely, a connection to an approved proxy is not itself an address violation; observe the exact layer opening the final socket.

## 13. Common mistakes and maintaining policy

| Insufficient practice | Consequence | What to add |
|---|---|---|
| Checking only that URL contains partner name | Misidentifies host from other components | Component parsing and origin match |
| Blocking only one metadata IP | Misses internal, IPv6, and other targets | Allowlist plus complete address policy |
| Checking DNS once at registration | Addresses can change later | Enforcement at actual connection |
| Client follows redirects automatically | Follow-up requests escape approved targets | Forbid or re-evaluate every hop |
| Disabling hostname verification when using IP | Fails to prove right partner | Preserve TLS hostname identity |
| Letting users set arbitrary headers | Credential leakage or authority swap | Header catalog and per-destination credentials |
| Proxy doing only `CONNECT` treated as path check | Proxy cannot see HTTP inside TLS | Assign duties per observable data |
| Jobs carry URLs with permanent validity | Pending configs cannot be revoked | Check current profile at send time |
| Allowing direct egress on proxy errors | Outage becomes bypass | Keep blocking and recover under control |
| Valid destination means send any data | Business data leakage still occurs | Payload profiles and tenant scope |

During analysis, determine which workloads genuinely need outbound calls, what data moves, and recipient permissions. Distinguish fixed targets, self-registered webhooks, and internal connectors.

During design, lock down destination schemas, URL rules, resolvers, connection targets, TLS, proxies, and enforcement points. Inventory every library or worker able to make requests, including secondary ones.

During implementation, use versioned connectors and configs; never let inputs pick proxies, resolvers, credentials, or authorities out of contract. Network policies must uphold boundaries even under application bugs.

During testing, link each requirement to shifts in URLs, DNS, redirects, actual peers, TLS faults, and revocation. Observe traffic and bytes at the right layer, not merely library responses.

During operations, monitor unused destinations, domain changes, resolution errors, IP denials, redirects, and credentials. Exceptions need deadlines and re-reviews; partner or infrastructure changes require fresh evidence.

A verifiable outbound request allowlist must connect **risk → workload and data → allowed destination and operation → URL and real address → TLS and credentials → non-bypassable egress → lifecycle, observability, and test evidence**. This turns outbound request control into a concrete security requirement in system design.
