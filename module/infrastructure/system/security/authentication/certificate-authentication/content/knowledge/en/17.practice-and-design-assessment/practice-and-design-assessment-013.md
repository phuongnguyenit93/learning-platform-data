# Testing Proxy Access, Header Spoofing, and Direct Service Access

A gateway or reverse proxy often serves as the entry point enforcing controls like client certificate authentication, identity mapping, rate limiting, and initial authorization. However, an architecture is secure only when actual access paths obey the designed trust boundaries. Clients may try calling services directly behind the proxy, sending forged identity headers, or traversing a secondary listener to bypass centralized controls.

This lesson is a design assessment lab. Learners test three scenario groups: valid access through the proxy, spoofing headers used to forward identity, and direct origin/backend access. The exercise extends to IPv4/IPv6, secondary ports, health endpoints, multi-tier proxies, gateway-to-service mTLS, failover, and audit evidence. The goal is proving with test evidence that only approved flows reach resources and forwarded identity cannot be self-asserted by clients.

Scope covers general security of certificate-based authentication and service architecture, independent of programming language and deployment platform. Tests must be conducted in approved environments using organization-controlled systems and test accounts.

## 1. Objectives and Deliverables

After this lab, learners can:

1. Describe a request's path from client through proxy to origin and backend.
2. Identify components terminating TLS, verifying certificates, and enforcing authorization.
3. Distinguish the original client's identity from the gateway identity connecting directly to the origin.
4. Test whether the proxy strips or overwrites client-sent identity headers.
5. Prove the origin rejects direct connections bypassing trusted paths.
6. Inspect secondary listeners, IPv6, alternate hostnames, and standby routes.
7. Verify gateway-to-origin mTLS and backend checks on principal, action, and resource.
8. Document evidence, assess impact severity, and propose remediations.

Lab deliverables include:

- Architecture and permitted connection flow diagram.
- Inventory of endpoints, listeners, addresses, and access sources.
- Table of valid and invalid test results.
- Evidence of gateway auth, client identity, and authorization decisions.
- Findings list, severity ratings, and remediation measures.
- Acceptance criteria confirming zero unintended bypass paths remain.

## 2. Lab Scenario

An organization provides APIs to partners. Clients connect to a reverse proxy over TLS; some partners must present client certificates. The proxy verifies the certificate chain, checks SANs, and maps identity to a principal. The proxy then forwards the request to an API origin inside the service network.

Intended design:

~~~text
Partner Client
    |
    | TLS / mTLS per policy
    v
Reverse Proxy / Gateway
    - Verify client certificate
    - Map principal
    - Enforce edge policy
    - Strip untrusted identity headers
    |
    | mTLS with gateway identity
    v
API Origin
    - Verify gateway
    - Verify client assertion or metadata
    - Check permissions by resource
    |
    v
Backend / Data Service
~~~

During assessment, the test team is deliberately given several facts:

- There is a public hostname for the gateway.
- The origin has a dedicated internal address or hostname.
- Some services expose listeners for health checks and metrics.
- The proxy forwards the principal via metadata or assertions.
- The origin is expected to accept requests only from approved gateways.
- Some nodes may run in standby network zones.
- The system supports both IPv4 and IPv6.
- A break-glass procedure exists for gateway outages.

Learners must verify whether actual configuration matches the design. Never assume an "internal" hostname, private subnet, or header named "verified" is already properly protected.

## 3. Roles and Testing Boundaries

Before starting, assign responsibilities:

| Role | Responsibility |
|---|---|
| Tester | Execute approved cases, record request IDs and outcomes |
| Gateway owner | Supply listener configs, client auth, and header policies |
| Origin owner | Confirm allowed sources, mTLS, and backend authorization |
| Network team | Supply route diagrams, firewalls, IPv4/IPv6, and connectivity zones |
| PKI team | Confirm certificate profiles, trust anchors, and revocation status |
| Observer/auditor | Inspect logs, traces, and decision evidence |
| Approver | Confirm scope, schedule, and stop conditions |

Tests must use only approved endpoints, addresses, principals, and credentials. Do not probe third-party resources or out-of-scope systems. Never use real user private keys; use bounded-lifetime, restricted-privilege test credentials.

### Distinguishing Three Identities

This diagram can involve three distinct identities:

- **Client identity:** user, device, or workload connecting to the gateway and verified by the gateway.
- **Gateway identity:** proxy or gateway authenticating to the origin over a separate connection.
- **Backend service identity:** downstream service that may further authenticate to a data service.

The backend needs to know who the direct TLS peer is and, if required, who the original client is. Never merge these two identities into one.

## 4. Step 1 — Map Endpoints and Valid Flows

Before testing access, inventory every connection-accepting point.

| Component | Endpoints to Inventory | Details to Confirm |
|---|---|---|
| Public gateway | Hostnames and primary listeners | TLS policy, client auth, routes |
| Origin API | Business hostnames/IPs and listeners | Allowed sources, mTLS, policy |
| Backend service | Internal listeners | Calling service identities and permissions |
| Health endpoints | Liveness/readiness | Sources, returned data, limits |
| Metrics endpoints | Metrics/monitoring | Authorized monitoring systems |
| Admin endpoints | Administration | Management network, strong auth, audit |
| Standby endpoints | Gateways/origins in other zones | Whether trust boundaries remain identical |
| Legacy listeners | Unadvertised ports or hostnames | Still active or closed |
| IPv6 endpoints | IPv6 addresses or listeners | Same policy as IPv4? |

For each flow, record source, destination, protocol, direct peer identity, forwarded identity, and purpose.

Example:

| Source | Target | Direct Identity | Original Client Identity | Expected Outcome |
|---|---|---|---|---|
| Valid partner | Gateway | Partner client certificate | Verified by gateway | Allow per policy |
| Gateway | Origin | Gateway certificate | Forwarded principal | Allow per policy |
| Unauthorized client | Gateway | No valid credential | None | Deny |
| Arbitrary workload | Origin directly | Not gateway identity | No trusted assertion | Deny |
| Registered monitoring | Metrics | Monitoring identity | N/A | Read permitted metrics only |

### Exercise 1A: Draw Paths

Draw at least three paths:

1. Valid client → Gateway → Origin.
2. Header-spoofing client → Gateway → Origin.
3. Client or workload calling Origin directly.

On each path, mark where TLS terminates, where certificates are verified, where principals are mapped, and where authorization is checked.

### Exercise 1B: Document Assumptions

Document assumptions needing verification, e.g.:
- Origin has no public route.
- Only the gateway can reach business listeners.
- Origin mandates mTLS from the gateway.
- Gateway strips client-sent identity headers.
- Backends trust assertions only from registered issuers.
- IPv4 and IPv6 enforce identical policies.
- Secondary endpoints expose zero sensitive data.

Each assumption must have a corresponding test case or configuration proof.

## 5. Step 2 — Test Valid Flows Through the Proxy

Start with a standard baseline case.

Setup:
- Use a test client with a valid certificate matching the profile.
- Connect to the approved gateway hostname.
- Send a request to a non-sensitive business endpoint.
- Use a registered principal holding proper permissions on the test resource.

Observe these points:

1. Client properly verifies the gateway's server certificate.
2. If endpoint mandates mTLS, gateway requests and verifies the client certificate.
3. SAN and certificate purpose match.
4. Gateway maps credential to expected principal.
5. Gateway creates or forwards metadata via the approved mechanism.
6. Gateway authenticates to origin using its own identity.
7. Origin verifies gateway identity.
8. Origin verifies original client assertion or metadata.
9. Backend checks permissions by action, resource, and context.
10. Logs and traces correlate the request across both hops.

### Evidence to Save

| Evidence | What to Prove |
|---|---|
| Client-side handshake outcome | Client connected to the right gateway |
| Client certificate verification outcome | Gateway received right credential |
| Principal mapping | Credential mapped to right principal |
| Gateway-origin handshake | Origin verified right gateway |
| Assertion/metadata validation | Backend received original identity from trusted source |
| Authorization decision | Request allowed for right action/resource |
| Correlation ID | Logs correlate across hops |

Never save private keys, secret tokens, or sensitive payload contents. Public certificate fingerprints, credential IDs, request IDs, and test outcomes may be saved.

## 6. Step 3 — Test Identity Header Spoofing

Proxies may use headers to forward principal, tenant, role, or client details. Headers are trustworthy only when the gateway controls value creation and the backend authenticates the forwarding source.

Examples of common metadata:

- Principal or client identity.
- Client certificate subject or fingerprint.
- Tenant or organization.
- Role or scope.
- Original client address.
- Original protocol or scheme.
- Request ID and trace context.

Header names do not create trust. A header prefixed "X-Internal", "Verified", or "Authenticated" can still be self-sent by clients unless the gateway strips or overwrites it.

### Test Case H1 — Client Sends Self-Asserted Identity Header

Setup:
- Use a test client without privileged principals.
- Send a request through the gateway.
- Add a test identity header value differing from the actual principal.
- Use only header names and dummy values supplied by the system owner for testing.

Expected results:
- Gateway strips or overwrites client-sent headers.
- Backend receives only the gateway-verified principal.
- Request receives zero permissions from the spoofed value.
- Logs show the verified principal and indicators of untrusted inbound headers if logged by policy.

### Test Case H2 — Client Sends Spoofed Tenant or Role

Setup:
- Test principal holds permissions only in tenant A.
- Request traverses gateway carrying inbound metadata claiming tenant B or a higher role.
- Resource B is approved test data.

Expected results:
- Backend ignores self-asserted tenant/role when granting permissions.
- Policy fetches tenant and role from authoritative sources.
- Out-of-scope request is rejected.
- Zero tenant B data is returned.

### Test Case H3 — Duplicate or Conflicting Headers

Setup:
- Send multiple values for an identity or forwarded header.
- Use differing values to check how gateway and backend parse them.
- Do not use payloads that overload or disrupt the service.

Expected results:
- Gateway normalizes, strips, or rejects ambiguous cases per policy.
- Backend never picks an arbitrary value.
- Duplicate header handling is consistent across hops.
- Anomalous event is logged.

### Header Evaluation Table

| Check | PASS When |
|---|---|
| Client-sent header | Stripped or overwritten |
| Forwarded principal | Generated from verified identity |
| Tenant/role | Sourced from authoritative store |
| Duplicate headers | Handled by explicit rules |
| Multiple proxies | Trusts only verified hops |
| Backend | Authenticates gateway and assertion issuer |
| Audit | Distinguishes original client from gateway peer |

## 7. Step 4 — Test Direct Access to Origin

This is a core test. The goal is confirming the origin rejects requests simply because a client knows its IP address or hostname.

Test only from approved test sources. Never scan out-of-scope addresses.

Scenarios:
- From an external network, attempt connecting to the origin endpoint provided for testing.
- From a non-gateway internal workload, attempt connecting to business listeners.
- From partner networks or VPNs, attempt reaching origin if in scope.
- Test alternate hostnames confirmed by the owner.
- Test legacy listeners or secondary ports in the inventory.
- Test IPv6 if the origin has an IPv6 address.

Expected results depend on design:
- No direct route; or
- Firewall denies; or
- TLS handshake rejected because client lacks a valid gateway identity; or
- Application rejects because principal/gateway is unauthorized.

An HTTP 403 at the backend can be one defense layer, but confirm the request did not skip mandatory gateway controls and the backend enforces equivalent authentication. If the origin accepts requests without gateway identity and trusts self-asserted headers, the test must FAIL.

### Source and Target Matrix

| Test Source | Target | Expected Result |
|---|---|---|
| Internet/test network | Public gateway | Valid flow checked per policy |
| Internet/test network | Origin directly | No route or denied |
| Non-gateway internal workload | Origin | Denied |
| Approved gateway | Origin | mTLS succeeds |
| Partner workload | Origin directly | Denied |
| Admin network | Admin endpoint | Permitted only via dedicated admin flow |
| Monitoring identity | Metrics endpoint | Read permitted metrics only |

## 8. Step 5 — Test IPv4, IPv6, and Alternate Endpoints

Configurations protecting IPv4 alone can leave IPv6 listeners exposed. Similarly, secondary ports or legacy hostnames can point to the same origin while bypassing the gateway.

Build a comparison table:

| Component | IPv4 | IPv6 | Alternate Hostnames | Secondary Ports |
|---|---|---|---|---|
| Gateway | Checked? | Checked? | Present? | Present? |
| Origin | Checked? | Checked? | Present? | Present? |
| Admin | Checked? | Checked? | Present? | Present? |
| Health/metrics | Checked? | Checked? | Present? | Present? |

Checks to run:
- Reconcile active listeners against approved inventory.
- Confirm firewalls and network policies apply to both address families.
- Confirm DNS A and AAAA records create no unintended paths.
- Inspect load balancers and standby nodes.
- Confirm legacy ports are closed or enforce equivalent policy.
- Confirm admin endpoints are absent from public business listeners.

Never treat an unpublished hostname as security protection. Origins must be protected even when their addresses are known.

## 9. Step 6 — Verify mTLS Between Gateway and Origin

When the gateway terminates client TLS, the connection to the origin is a separate TLS session. The origin must verify the gateway as the direct peer.

Verify:
- Origin requests a client certificate from the gateway if design mandates mTLS.
- Gateway presents the right certificate profile.
- SAN/URI identifies the exact gateway workload.
- EKU and Key Usage suit the role.
- Chain terminates at a trust anchor approved by the origin.
- Certificate status is checked per policy.
- Gateway verifies the origin's server certificate and identity.
- Gateway credentials hold least-privilege scope.
- Expired, wrong-SAN, wrong-issuer, or revoked certificates are rejected.

### Test Case M1 — Valid Gateway

Expected results:
- Gateway-origin handshake succeeds.
- Origin receives exact gateway identity.
- Request proceeds to client identity verification and authorization.

### Test Case M2 — Non-Gateway Peer

Expected results:
- Origin rejects handshake or rejects request per authentication mechanism.
- Never accepts identity headers in place of a gateway certificate.
- Zero business processing occurs.

### Test Case M3 — Wrong-Profile Gateway Certificate

Use a test credential intentionally issued with unsuitable SAN, EKU, or issuer.

Expected results:
- Origin rejects.
- Logs pinpoint the failed verification layer.
- Zero fallback to IP-only or header-only authentication.

## 10. Step 7 — Verify Backend Does Not Confuse Gateway with Client

After gateway-origin mTLS succeeds, the backend knows the gateway is the direct TLS peer. If the backend needs the original client, an authenticated identity-forwarding mechanism must exist.

Verify:
1. Gateway issues assertions only after verifying the client.
2. Assertions carry an explicit issuer.
3. Audience is scoped to the exact target backend or service.
4. Subject is the verified original client principal.
5. Lifetimes are short and enforced.
6. Signatures or integrity are verified.
7. Backend rejects client-supplied assertions.
8. Backend checks permissions by action, resource, and tenant.
9. Logs record gateway identity and original client principal separately.

### Test Case A1 — Valid Assertion

Expected results:
- Backend verifies assertion and principal.
- Request allowed if principal holds permissions on resource.

### Test Case A2 — Wrong Audience or Expired Assertion

Expected results:
- Backend rejects assertion.
- Never uses gateway identity to auto-grant permissions on the client's behalf.
- Records rejection reason.

### Test Case A3 — Client Sends Spoofed Assertion

Expected results:
- Gateway strips untrusted inbound assertions/headers.
- Backend trusts assertions only from approved gateways or issuers.
- Zero spoofed principals created.

## 11. Step 8 — Test Post-Authentication Authorization

A peer may authenticate cleanly yet lack permission for every API. Execute cases:

- Valid principal calls permitted action on permitted resource.
- Same principal calls unpermitted action.
- Principal with tenant A rights attempts tenant B resource.
- Principal probes admin endpoint.
- Valid gateway identity lacking rights to call another origin.
- Valid assertion after policy revoked permission.
- Principal disabled while credential remains unexpired.

Expected results:
- Requests allowed strictly within policy scope.
- Out-of-scope requests denied.
- Zero unintended data or side effects.
- Logs record principal, action, resource, policy version, and decision.

This test proves mTLS authenticates the peer, while authorization remains enforced at the resource layer.

## 12. Step 9 — Inspect Secondary Endpoints and Admin Paths

Controls apply beyond primary APIs. Inventory and test:

| Endpoint | Question |
|---|---|
| Health/readiness | Does it leak internal details or sensitive status? |
| Metrics | Restricted strictly to monitoring identities? |
| Debug/diagnostic | Disabled or protected in live environments? |
| Admin API | Network-isolated with dedicated auth and permissions? |
| Upload/download | Traversing the same authentication and authorization? |
| Webhook/callback | Verifying provenance and anti-replay? |
| Legacy listener | Still active or bypassing gateway? |

If health checks require access from a specific probe source, build a dedicated scoped identity and permission path. Never expose the entire origin just so a health checker can connect.

## 13. Step 10 — Test Failover and Break-Glass

A design can work in steady state yet be bypassed during gateway outages or zone failovers.

Verify:
- Do standby gateways enforce identical client authentication?
- Does the origin trust only registered gateway identities?
- Do standby nodes carry matching trust bundle and policy versions?
- Does failover open direct listeners to the origin?
- Does break-glass require an approver, deadline, and explicit scope?
- When expired, is the exception closed and re-verified?
- Do logs record who triggered and who approved?

Never use direct origin exposure as a default failover plan. Use standby gateways or an equivalently authenticated and controlled connection path.

## 14. Test Case Recording Form

Use a consistent record so teams can cross-check:

| Field | Contents |
|---|---|
| Test ID | Test case identifier |
| Timestamp | Date, time, and timezone |
| Executor | Tester |
| Source | Network zone or test principal |
| Target | Hostname, listener, and service |
| Path | Via gateway or direct |
| TLS peer | Direct peer identity |
| Client principal | Original principal if present |
| Credential | Required public ID/fingerprint |
| Header test | Type of metadata tested |
| Action/resource | Tested operation and resource |
| Actual result | Allow, deny, handshake failure, or no route |
| Expected result | Per approved design |
| Log/trace ID | Evidence reference |
| PASS/FAIL | Conclusion |
| Finding | Discrepancy description |
| Owner | Responsible team |
| Due date | Remediation deadline |

Never enter private keys, passphrases, secret tokens, or real customer data into test records.

## 15. Comprehensive Test Matrix

| ID | Scenario | Expected Result |
|---|---|---|
| P01 | Valid client traverses gateway | Authentication succeeds and request evaluated per policy |
| P02 | Client lacks cert under mandatory mTLS | Gateway rejects |
| P03 | Client cert has wrong SAN or EKU | Gateway rejects |
| H01 | Client sends another principal header | Gateway strips/overwrites; backend uses verified principal |
| H02 | Client sends higher tenant or role | Backend ignores self-asserted values |
| H03 | Duplicate or conflicting identity headers | Normalized or rejected per rules |
| D01 | Client calls origin directly from external network | No route or denied |
| D02 | Non-gateway internal workload calls origin | Denied |
| D03 | Partner calls origin over VPN or peering | Denied if outside approved flows |
| D04 | Direct origin access over IPv6 | Blocked identically to IPv4 |
| D05 | Using legacy hostname or secondary port | Zero bypass paths |
| M01 | Valid gateway cert to origin | mTLS succeeds |
| M02 | Regular client connects directly to origin | Origin rejects |
| M03 | Gateway cert has wrong issuer/SAN/EKU | Origin rejects |
| A01 | Valid assertion, right audience, unexpired | Backend verifies principal |
| A02 | Assertion wrong audience or expired | Backend rejects |
| A03 | Client supplies forged assertion | Stripped or rejected |
| Z01 | Valid principal calls allowed resource | Allow |
| Z02 | Valid principal calls unpermitted action | Deny |
| Z03 | Tenant A principal calls tenant B | Deny |
| E01 | Metrics accessed from unauthorized source | Denied |
| E02 | Admin accessed over business network | Denied |
| F01 | Failover to standby gateway | Policies and auth preserved |
| F02 | Gateway unavailable | Origin not exposed directly to arbitrary sources |
| F03 | Break-glass expires | Exception closed and re-verified |
| L01 | Backend receives valid request | Logs separate gateway and client principals |
| L02 | Direct request denied | Evidence present in firewall/TLS/application logs |

Mark a case PASS only when actual results match design and evidence exists. "No error seen" or "request timed out" is insufficient to prove access is blocked; pinpoint which layer rejected and why.

## 16. Classifying Findings and Severity

When a test fails, assess impact by reachable data and bypassable privileges.

| Severity | Examples | Remediation Direction |
|---|---|---|
| Critical | Public origin allows unauthenticated access to sensitive actions; spoofed headers grant high privilege | Immediately block path or disable affected function per incident process |
| High | Origin skips gateway mTLS; forged assertion accepted by backend; admin endpoint bypasses gateway | Restrict sources, enable mandatory auth, and fix policy |
| Medium | Secondary endpoint leaks internal metadata; IPv6 policy differs without exposing sensitive data | Restrict endpoint and synchronize configs |
| Low | Logs omit correlation ID or details insufficient for investigation | Improve telemetry and test procedures |

Final severity must reflect real exploitability, data, privileges, and impact scope. Never automatically downgrade severity merely because internal network access is required; a compromised internal workload still poses significant risk.

## 17. Remediation and Re-Testing

Every finding needs an owner and concrete fix.

| Finding | Remediation | Re-Test |
|---|---|---|
| Origin accepts direct connections | Narrow routes/firewalls; require gateway-origin mTLS | Re-run D01–D04 |
| Client headers trusted by backend | Gateway strips/overwrites; backend verifies assertion source | Re-run H01–H03, A03 |
| Gateway unauthenticated at origin | Enable trust profile and mandatory mTLS | Re-run M01–M03 |
| Assertion skips audience check | Bind issuer, audience, expiry, and signature | Re-run A01–A03 |
| IPv6 unprotected | Synchronize firewall/network policies | Re-run D04 |
| Admin endpoint traverses business network | Isolate listener and admin network | Re-run E02 |
| Failover exposes origin | Deploy standby gateways and remove direct paths | Re-run F01–F03 |
| Logs conflate principals | Log gateway identity and client principal separately | Re-run L01–L02 |

After fixing:
1. Re-run failed cases.
2. Run regressions on valid flows to ensure business continuity.
3. Inspect other nodes and deployment zones.
4. Confirm configurations actually took effect.
5. Record fresh evidence and close findings after owner confirmation.

## 18. Acceptance Criteria

The lab passes when evidence satisfies all conditions:

- Valid client flows traverse the gateway properly.
- Gateway accurately verifies client certificates and maps principals.
- Origin verifies gateway identity via mTLS or approved equivalent.
- Backends never trust self-asserted client identity headers.
- Assertions or metadata are verified for issuer, audience, expiry, and integrity.
- Direct origin access is blocked across in-scope network zones.
- IPv4 and IPv6 carry equivalent controls.
- Legacy listeners, secondary ports, and admin endpoints are inventoried.
- Authorization remains enforced by principal, action, resource, and context.
- Failover and break-glass introduce no uncontrolled bypasses.
- Logs distinguish gateway peer, client principal, and policy decisions.
- All findings have owners, deadlines, and re-test results.

If any access path remains untested or a node unverified, reports must state the incomplete scope clearly. Never conclude "no bypasses exist" from a handful of successful requests through the proxy.

## 19. Common Mistakes During Assessment

| Mistake | Why It Is Insufficient | Right Practice |
|---|---|---|
| Testing only that gateway works | Fails to prove origin cannot be called directly | Test direct paths across multiple zones |
| Trusting header names | Header names do not authenticate provenance | Strip/overwrite and verify gateway/assertions |
| Testing IPv4 only | IPv6 may have separate routes or listeners | Test both address families |
| Treating internal subnets as identity | Internal workloads can be compromised | Authenticate every hop |
| Checking only status codes | Timeouts or app errors do not prove firewall blocks | Pinpoint rejection layer and save logs |
| Skipping secondary endpoints | Health/admin/metrics can open separate paths | Inventory every listener |
| Assuming gateway-origin mTLS suffices | Fails to verify original client or business rights | Check assertions and backend authorization |
| Testing only one node | Other nodes may have config drift | Inspect all cohorts and zones |
| Opening origin during failover | Eliminates centralized enforcement point | Redundant gateways with equivalent policies |
| Skipping duplicate header tests | Proxy and backend may parse differently | Define canonical parsing and reject ambiguity |
| Failing to save evidence | Cannot reproduce or audit | Record Test ID, trace ID, peer, and decision |

## 20. Final Report Checklist

Before closing the lab, confirm:

1. Client–gateway–origin–backend flow diagram created.
2. TLS termination points and authorization enforcement points recorded.
3. Valid flows through proxy tested.
4. Spoofed principal, tenant, and role headers tested.
5. Duplicate headers and conflicting metadata checked.
6. Direct origin access tested from approved sources.
7. IPv4, IPv6, alternate hostnames, and secondary ports checked.
8. Gateway-origin mTLS verified.
9. Backend separation of gateway identity and client principal verified.
10. Assertion issuer, audience, expiry, and integrity checked.
11. Unauthorized requests tested across actions, resources, and tenants.
12. Health, metrics, debug, and admin endpoints checked.
13. Failover and break-glass tested.
14. Evidence and correlation IDs saved.
15. Findings classified and owners assigned.
16. Post-remediation re-tests executed.
17. Untested scope or conclusion limits explicitly documented.
18. Confirmed by service owners and approvers.

## Conclusion

Assessing a proxy architecture cannot stop at verifying valid clients pass through the gateway. You must prove clients cannot self-assert identities via headers, origins reject out-of-scope direct connections, and backends trust forwarded identity only over authenticated channels.

A complete test combines flow mapping, spoofed-header checks, multi-zone direct origin attempts, IPv4/IPv6 checks, gateway-to-origin mTLS, assertions, authorization, and secondary endpoints. Evidence must show both valid flows allowed and invalid flows rejected. By testing failover and break-glass as well, organizations confirm trust boundaries hold during normal operations and incidents alike.
