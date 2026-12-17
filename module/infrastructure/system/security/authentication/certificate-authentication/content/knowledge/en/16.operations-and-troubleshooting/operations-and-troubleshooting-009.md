# Classifying Network, Handshake, Verification, Mapping, and Authorization Errors

A connection using digital certificates can fail at several distinct layers. The client may fail to reach the server due to DNS or routing; the two parties may fail to negotiate TLS; the certificate may fail to build a trust path; the certificate identity may fail to map to a principal; or the authenticated principal may lack permission to perform the action. These failures sometimes occur together, yet must be classified separately to locate the true root cause and remediate the right layer.

In certificate authentication, a generic "connection failed" message is insufficient to conclude the certificate is invalid. A network fault may occur before the server ever sends a certificate. A handshake failure may stem from incompatible TLS versions or algorithms. A certificate may carry a valid signature yet have the wrong hostname or purpose. A principal may authenticate cleanly yet be denied because the account is locked or policy denies permission.

This lesson belongs to module SECURITY_AUTHENTICATION_CERTIFICATE_AUTHENTICATION, chapter Operations and Troubleshooting. It guides classification of network, handshake, verification, mapping, and authorization failures in PKI/TLS at a general security level, independent of programming language and deployment platform.

After this lesson, learners can:

- Distinguish network connectivity errors, TLS negotiation errors, certificate verification errors, identity mapping errors, and authorization errors.
- Identify the failing layer from timing, protocol messages, logs, and observed evidence.
- Distinguish server certificate errors from client certificate errors in mTLS.
- Check trust chains, hostnames, validity, purpose, revocation status, and proof of key possession.
- Detect missing, ambiguous, wrong-namespace mappings, or disabled principals.
- Analyze denial decisions by role, action, resource, and context.
- Collect evidence safely without exposing private keys, tokens, or sensitive data.
- Build a layered troubleshooting workflow and test matrix.

## 1. Layered Processing Model

A certificate-authenticated request typically traverses these layers. Exact sequencing can vary by architecture, yet this model helps localize failures.

~~~text
Application initiates connection request
          |
          v
1. DNS, routing, TCP, and firewall
          |
          v
2. TLS negotiation and message exchange
          |
          v
3. Certificate verification and key proof
          |
          v
4. Identity mapping to principal
          |
          v
5. Principal status check
          |
          v
6. Authorization by action/resource
          |
          v
Application processes request
~~~

| Layer | Diagnostic Question | Example Failures |
|---|---|---|
| Network | Can both ends establish connectivity to the right endpoint? | Wrong DNS, timeout, routing or firewall block |
| TLS Handshake | Can both sides negotiate a session and finish the handshake? | Incompatible version or cipher, wrong SNI, missing client certificate |
| Verification | Do the certificate and cryptographic proofs satisfy trust policy? | Untrusted CA, wrong name, expired, revoked, invalid signature |
| Mapping | Does the verified identity correspond uniquely to a managed principal? | Mapping not found, duplicate mapping, wrong namespace |
| Principal Status | Is the account or workload still allowed to operate? | Locked, disabled, suspended, terminated |
| Authorization | Does the principal have permission for the action on the resource in this context? | Missing role, wrong tenant, policy deny |

Do not use a blanket message like "certificate error" for all cases. Identify the first failing layer and evaluate downstream layers only after upstream layers succeed.

## 2. Distinguishing Network Errors from TLS Errors

### Network Errors

Network errors occur before both sides can exchange complete TLS messages. Common indicators:

- Hostname cannot be resolved.
- Connection to target IP or port is refused.
- Connection times out.
- Route does not exist or packets are dropped.
- Proxy, firewall, or load balancer fails to forward traffic.
- Endpoint is not listening on the expected address/port.

In these cases, you cannot yet determine whether the certificate is valid because certificate verification may never have started.

### TLS Errors

TLS errors occur when network connectivity reaches the peer, yet both sides fail to finish the handshake. Common causes:

- No mutually accepted TLS version.
- No compatible key exchange or signature group.
- Server selects an unsuitable certificate.
- Client certificate requested, yet peer sends none.
- One side sends a TLS alert and closes the connection.
- Middlebox alters or drops the handshake stream.

A network fault can externally resemble a TLS error—for example, a middlebox resetting a connection mid-handshake. Cross-check logs on both ends and inspect when the connection dropped.

### Minimum Evidence

To distinguish them, collect:

- Target name requested by the application.
- Actual target address and port.
- Error timestamp and elapsed duration before failure.
- DNS resolution outcome and TCP connection state.
- Endpoint or proxy that received the connection.
- TLS version and handshake stage if reached.
- Error codes or TLS alerts from each side.
- Request ID or connection ID to correlate logs.

Do not start by replacing certificates without evidence that the peer actually sent a certificate and verification ran.

## 3. Classifying Network Errors

### DNS and Target Names

A wrong target name or DNS returning an unexpected IP can send clients to the wrong endpoint. Check the name requested by the application, resolution outcomes per resolver, and split-horizon DNS configurations if applicable.

Successful DNS resolution does not prove the server is authentic. Clients must still verify the hostname in the certificate. Conversely, a properly named certificate cannot succeed if DNS or routing never reaches the endpoint.

### TCP, Ports, and Firewalls

If TCP fails to establish, check:

- Is the server listening on the exact address and port?
- Do firewalls on client, server, or intermediate networks permit the flow?
- Does the load balancer have active listeners and backend pools?
- Are connection limits, rate limits, or protective blocks dropping traffic?
- Is the endpoint restarting or overloaded?

Distinguish connection refused from timeout. Connection refused usually indicates the endpoint responded with no listener or active rejection; timeout can reflect packet filtering, broken routes, unresponsive endpoints, or overload. These are directional hints, not definitive proof on their own.

### Proxies and Multiple Hops

If traffic traverses a proxy, load balancer, or gateway, determine where TLS terminates. A client may open TCP to a proxy while the proxy fails to reach the backend. Here, the fault lies upstream even though the client-facing link succeeded.

Separately record status for:

- Client to proxy.
- Proxy to backend.
- Backend response to proxy.
- Proxy response to client.

Do not lump upstream faults into client-facing certificate errors.

## 4. Classifying TLS Handshake Errors

Once network connectivity succeeds, pinpoint which handshake stage failed and which peer sent the alert.

### Version or Algorithm Incompatibility

Client and server must share an overlapping set of versions, key exchange groups, and signature schemes allowed by policy. Errors occur when:

- Client allows only a version unsupported by server.
- Server allows only an older version prohibited by client.
- Certificate uses a key type or signature algorithm incompatible with negotiated schemes.
- Key or signature parameters violate policy.
- Cipher suite config is overly restricted or inconsistent across nodes.

Do not remediate by re-enabling weak algorithms or obsolete versions without risk evaluation. First inspect capabilities on both sides and which configuration is actually applied.

### SNI and Certificate Selection

Server Name Indication (SNI) helps the server choose the right certificate or virtual host. If the client sends the wrong SNI, the server may return a different hostname's certificate or fail to match a listener config.

Check:
- Target name requested by the application.
- Actual SNI sent in ClientHello if observable.
- Selected listener or virtual host.
- Actual certificate presented by the server.
- Handling rules when SNI is unsupported or unmatched.

SNI is routing/certificate-selection metadata; it does not replace client-side hostname verification.

### Client Certificates and mTLS

In mTLS, the server may require the client to present a certificate. Failures can arise when:

- Client lacks a matching certificate.
- Client sends no certificate despite server request.
- Client sends a certificate from a CA untrusted by server.
- Client certificate has wrong purpose or is expired.
- Server fails to build a path.
- Client cannot use its private key to produce handshake proof.

Clarify which side verifies whom. A client certificate failure at the server differs from a server certificate failure at the client.

### TLS Alerts and Logs

A TLS alert can show whether a peer rejected due to version, certificate, signature, auth requirement, or protocol error. However, alerts do not always reveal full root causes. Combine them with configuration logs, preceding messages, and failure timestamps.

Do not enable debug modes that dump sensitive data in production without review. Use the minimal log verbosity needed and time-bound collection.

## 5. Classifying Certificate Verification Errors

If the handshake reaches certificate verification, check each condition independently. A certificate may pass some checks while failing another.

### Path and Trust Anchors

Common causes:

- Issuer sits outside the accepted trust domain.
- Missing intermediate CA certificate.
- Certificate signature fails verification.
- Intermediate CA lacks proper Basic Constraints or Key Usage.
- Name Constraints or path length violated.
- Trust stores diverge across nodes or environments.
- Alternate cross-signed path terminates at an unpermitted trust anchor.

Inspect the full path and the trust anchor actually loaded by the application. Never add a new CA to the trust store solely to clear errors; adding a trust anchor alters the trust domain and requires approval.

### Hostname or Target Identity

A certificate may be signed by a trusted CA yet fail to represent the hostname or identity requested by the client.

Check:
- Target name supplied by the application.
- Corresponding SAN in the certificate.
- Proper GeneralName type, e.g., DNS name or IP address.
- Wildcard rules per profile.
- SNI name and verified target name.
- Expected backend name on the proxy-to-backend hop.

Never disable hostname verification to fix mismatches. Fix the target name, certificate selection config, or issue a certificate with the right identity.

### Validity Period and Clocks

Check `notBefore` and `notAfter` of all certificates along the path against trustworthy time. Clock skew can make valid certificates appear not yet valid or expired.

Cross-check clocks across client, server, proxy, and CA systems. Inspect time zones, time sync, and clock offset. Never extend acceptance periods merely to dodge clock bugs.

### Key Usage, EKU, and Profiles

Certificates must fit the current role:

- Server certificates must match server authentication profiles.
- Client certificates must match client authentication profiles when required.
- Key Usage must permit cryptographic operations.
- EKU must fit intended purpose.
- Certificate Policies and constraints must be enforced when required by policy.

A certificate with a valid signature but wrong EKU must not be accepted for the current role.

### Revocation Status

If CRL or OCSP reports revoked, reject the certificate per policy. If status is unknown or the status source is unreachable, this is an unknown-status or service availability issue; never rewrite it to `good`.

Check:
- Status source matching issuer and certificate.
- Update timestamps and freshness.
- CRL/OCSP signatures.
- Responder authorization.
- Cache and cache TTLs.
- Policy when responder is unavailable.

### Signatures and Proof of Key Possession

If a certificate signature or handshake signature fails verification, distinguish key, algorithm, signed payload, and certificate errors. Public certificates hold no private keys; peers must prove ability to use the corresponding private key during the session.

Never ask operators to send private keys for troubleshooting. Check key identifiers, cert-key binding configuration, and signing operation outcomes inside protected environments; never export key material.

## 6. Classifying Identity Mapping Errors

A certificate can verify cleanly yet fail to map to a principal managed by the application. This is an identity mapping failure, not a PKI error.

Common patterns:

**No mapping found.** SAN or identifier does not exist in the registry.

**Ambiguous mapping.** One identifier matches multiple principals. The system must never pick randomly or pick the highest-privilege record.

**Wrong namespace or trust domain.** Identifier matches textually, yet the issuer or governance domain differs.

**Wrong identifier type.** Application expects a workload URI while mapping uses a DNS name or incompatible Subject.

**Principal missing.** Record was deleted or not yet synchronized.

**Principal disabled.** Account locked, disabled, suspended, or terminated.

**Reused identifier.** Old email or display name reassigned to a new subject, risking old certificate mis-mapping.

### Safe Mapping Verification

Use structured mapping keys combining required components:

~~~text
trust-domain
issuer or issuance profile
identifier type
normalized identifier value
principal type
~~~

Avoid substring matching, broad wildcards, or bare display Subjects for privileged principals. Verify the registry holds exactly one matching record from an authoritative source.

When mapping fails, log clearly whether it was not found, duplicate, wrong domain, or disabled principal. Never auto-create accounts or auto-assign roles solely from certificate fields.

## 7. Classifying Principal Status and Authorization Errors

After mapping succeeds, the system must check whether the principal remains active and authorized for the current request.

### Principal Status Errors

Examples:
- Account locked or disabled.
- User left the organization.
- Device quarantined or unmanaged.
- Workload terminated or moved environments.
- Partner agreement expired.
- Principal flagged high-risk or blocked by policy.

An unexpired certificate does not re-enable a locked principal. If the status source is unavailable, enforce policy for indeterminate status, especially on privileged actions.

### Authorization Errors

An active principal can still be denied due to:
- Missing required role.
- Role lacks permission for action.
- Resource belongs to another tenant or scope.
- ABAC conditions unmet.
- Request outside permitted time or environment.
- Temporary privileges expired.
- Separation of duties or conflicting role constraints.

For example, a workload authenticated via mTLS and mapped to the right principal holds read-only report privileges. Calling a data-deletion API properly yields an authorization deny. Never modify certificates or trust stores to resolve missing permissions.

### Distinguishing Denies from Policy System Failures

A deny decision can be a valid policy outcome. Conversely, authorization service timeouts or failed policy loads are operational faults. Logs and metrics must distinguish:

- Policy evaluated and denied.
- Unable to evaluate due to missing attributes.
- Policy source unreachable.
- Principal nonexistent or locked.
- Internal error at enforcement point.

Never fail open to permit requests when the policy service is unreachable unless explicitly bound by an approved fallback policy.

## 8. Symptom and Inspection Lookup Table

| Observed Symptom | Likely Layer | Evidence to Check |
|---|---|---|
| Cannot resolve hostname | DNS/Network | Resolver outputs, DNS config, target name |
| Connection refused | TCP/Listener | Listener, port, firewall, endpoint status |
| Timeout before TLS alert | Network or endpoint | Routing, firewall, load balancer, system load |
| TCP succeeds, handshake lacks common version | TLS negotiation | ClientHello, ServerHello, versions, and policy |
| Server presents wrong hostname cert | Cert selection or identity check | SNI, virtual host, SAN, and target name |
| Client certificate required | mTLS handshake | Whether server requests client cert, whether client sends it |
| Unknown CA or unable to build chain | Path validation | Trust store, intermediates, issuer, and path |
| Hostname mismatch | Identity verification | Requested application name and SAN |
| Certificate expired/not yet valid | Validity/time | `notBefore`, `notAfter`, system clocks |
| Revoked or OCSP status unknown | Revocation | CRL/OCSP, CertID, freshness, responder signature |
| Signature verification failed | Signature/key | Algorithms, public key, key pair, and transcript |
| TLS succeeds, principal not found | Mapping | SAN, namespace, registry, and issuer |
| One cert matches multiple principals | Mapping | Normalization rules, duplicate records |
| Principal locked/disabled | Account status | Authoritative identity source and update timestamp |
| 403 or policy deny | Authorization | Principal, role, action, resource, scope, and policy version |
| Authorization service timeout | Policy infrastructure | Service health, cache, and fail behavior policy |
| One node passes, another fails | Config drift | Certificates, trust bundles, clocks, and policy per node |

HTTP codes or application messages are only indicators. For example, 401 and 403 carry differing semantics across applications; never diagnose the failing layer from status codes alone without checking auth and policy logs.

## 9. Ordered Diagnostic Workflow

Apply a consistent workflow to new incidents:

1. **Record the failing request.** Capture timestamp, request ID, client, hostname, port, environment, and action.
2. **Verify the endpoint.** Check DNS, target IP, listeners, and intermediate proxies/hops.
3. **Check network connectivity.** Confirm TCP establishes and identify which hop times out or resets.
4. **Identify TLS stage.** Check whether handshake starts, whether peer sends a certificate, and which alert fires.
5. **Verify certificate.** Check chain, trust anchor, hostname, validity, purpose, algorithms, and revocation status.
6. **Verify key proof.** Confirm peer can use its private key and handshake signatures pass.
7. **Check mapping.** Normalize identifier and confirm unique mapping to a principal.
8. **Check principal status.** Confirm active/locked/disabled from authoritative sources.
9. **Check authorization.** Verify role, action, resource, tenant, context, and policy version.
10. **Compare enforcement points.** Compare gateways, proxies, backends, and peer nodes for config drift.
11. **Apply fix at the right layer.** Minimal change, approved if touching trust or permissions.
12. **Run regression tests.** Confirm failing case is fixed and security controls still enforce.

Once a layer fails, record that failure before moving onward. Do not alter downstream layers to mask an upstream failure.

## 10. Evidence Collection and Safe Logging

Effective troubleshooting correlates events across client, proxy, CA, identity registry, and backend. Data must support tracing without exposing secrets.

### Useful Log Fields

- Synchronized timestamp and time zone.
- Request ID, trace ID, or connection ID.
- Client and server identities in normalized form.
- TLS version and handshake outcome.
- Certificate issuer, serial number, or fingerprint.
- Validation results for chain, hostname, EKU, and revocation status.
- Mapped Principal ID, if available.
- Principal status at decision time.
- Policy version, action, resource, and scope.
- Allow/deny decision and reason code.
- Enforcement point and handling node.

### Data Not to Log

- Private keys or keystore copies holding private keys.
- TLS session secrets.
- Passwords, raw tokens, refresh tokens, or session cookies.
- Full request/response bodies containing personal data or business secrets.
- Reusable authentication credentials.

For certificate investigations, fingerprint, issuer, and serial number usually identify the certificate cleanly without exporting private keys. When handshake captures are required, use approved tools and modes; protect capture files as sensitive data and purge per retention rules.

### Time Correlation

Synchronize clocks across client, server, proxy, CA, OCSP responder, directory, and authorization service. Skewed clocks obscure expired certs, revocation states, account lockouts, and cache refresh timing.

## 11. Diagnosing Multi-Hop TLS or Proxied Flows

A single request can traverse multiple TLS sessions. For instance, a client connects to an edge proxy, the proxy connects to an API gateway, and the gateway connects to a backend. Downstream faults may return to the client as generic errors.

For each hop, record:

| Hop | TLS Client | TLS Server | Must Verify |
|---|---|---|---|
| Client -> Edge | Client | Edge proxy | Edge certificate, hostname, and trust chain |
| Edge -> Gateway | Edge proxy | API gateway | Gateway certificate; possibly mTLS |
| Gateway -> Backend | API gateway | Backend service | Backend certificate, hostname, and possibly mTLS |
| Backend -> dependency | Backend | Dependent service | Trust domain and matching peer identity |

Do not assume the client authenticated the backend merely because client-side TLS succeeded. Likewise, do not mistake proxy-to-backend mTLS for end-user authentication.

If a proxy terminates and re-encrypts TLS, check logs from both sessions. If passthrough, the proxy cannot see certificates or internal TLS errors. Identify actual proxy mode before interpreting logs.

## 12. Fixing Errors Without Weakening Security

Quick workarounds can silence errors while expanding trust domains or bypassing auth. Avoid these shortcuts:

- Disabling certificate or hostname verification.
- Trusting all CAs or adding unapproved CAs.
- Ignoring expiration or revocation errors.
- Falling back from TLS to plaintext when upstream fails.
- Accepting arbitrary client certificates in mTLS.
- Mapping principals by substrings or unstable emails.
- Assigning broad default roles when mapping fails.
- Permitting all requests when authorization services time out.
- Extending active status caches indefinitely.
- Logging private keys or tokens for debugging convenience.

Instead, remediate the actual root cause:

- Wrong DNS or routing: fix names, records, or routes.
- Wrong listener: fix endpoint config and check every node.
- Incompatible TLS: adjust versions and algorithms within accepted policy.
- Missing intermediate: deploy proper certificate chain.
- Hostname mismatch: issue/select cert with proper SAN or fix target name.
- Wrong EKU: reissue certificate under proper profile.
- Revoked: replace certificate and handle keys per procedure.
- Wrong mapping: update registry from authoritative source.
- Principal locked: remediate account state per governance; do not skip checks.
- Policy deny: request proper permission approval rather than self-granting access.

Every change to trust anchors, CAs, profiles, roles, or policies requires an owner, rationale, scope, duration, and audit trail.

## 13. Practical Scenarios

### Scenario A: App Reports Certificate Error When Root Cause Is DNS

A client accesses an old hostname. DNS resolves to a different system lacking a matching TLS listener. The app shows a generic secure connection failure.

Analysis: check DNS and endpoint first. If no certificate was even presented, there is no basis to blame the trust chain. Fix the target name or DNS per managed configuration.

### Scenario B: Edge TLS Handshake Succeeds, Backend Fails

The client validates the edge certificate cleanly. The edge decrypts and opens TLS to the backend, yet the backend presents a certificate mismatching the upstream hostname.

Analysis: the fault lies in backend certificate verification on the edge-to-backend hop. Preserve hostname validation; fix the backend certificate or upstream identity config.

### Scenario C: Valid Certificate, Principal Not Found

A workload presents a certificate with a new URI SAN. PKI validation succeeds, yet the registry lacks a mapping record for that URI.

Analysis: this is a mapping error, not a CA error. Check workload registration workflows and authoritative sources. Never auto-create principals or grant roles from unverified requests.

### Scenario D: mTLS Succeeds, Yet Account Is Locked

A client certificate verifies cleanly and maps to a locked account. A service checking only the certificate still admits the connection.

Analysis: add principal status checks and synchronize account locking with certificate, token, and session revocation per policy. Never equate mTLS success with authorization success.

### Scenario E: Active Principal Denied Request

An active workload with role `reader` calls a `write` operation on a resource belonging to another tenant.

Analysis: this is a legitimate policy deny. Verify action, resource, scope, and tenant; do not alter certificates or trust stores. Grant permissions only for approved business needs.

### Scenario F: Only One Cluster Node Fails

Some nodes hold the new trust bundle while another keeps the old CA. Clients hit nodes randomly, causing intermittent errors.

Analysis: compare trust bundles, certificates, clocks, and policy versions across nodes. Roll out uniformly and verify the entire cluster rather than loosening trust on all nodes.

## 14. Layered Error Classification Test Matrix

| Test Case | Setup | Layer to Identify | Expected Outcome |
|---|---|---|---|
| Unresolvable DNS | Target name has no valid record | Network/DNS | Resolution error; no cert error reported |
| TCP timeout | Firewall or route drops traffic | Network | Classified as pre-TLS timeout |
| Closed listener | Endpoint not listening on port | Network/TCP | Distinguish refused from TLS alert |
| No common TLS version | Client/server policies lack overlap | Handshake | Handshake fails with negotiation reason |
| Wrong SNI | Server selects different virtual host or cert | Handshake/cert selection | Detect name and listener mismatch |
| Missing client cert | Server requires mTLS, client sends none | Handshake/client auth | Handshake rejected |
| Untrusted CA | Chain ends outside trust store | Verification | Path rejected |
| Missing intermediate | Cannot build chain | Verification | Distinguish missing issuer from untrusted CA |
| Hostname mismatch | SAN mismatches target name | Identity verification | Reject; do not disable hostname checks |
| Expired cert | `notAfter` passed | Validity verification | Reject |
| Clock skew | Client/server times differ | Validity verification | Detect skew and fix sync |
| Wrong EKU | Cert disallows requested purpose | Purpose verification | Reject |
| Revoked cert | CRL/OCSP reports revoked | Status verification | Reject |
| OCSP unknown | Responder cannot confirm status | Revocation status | Never treat `unknown` as `good` |
| Wrong handshake signature | Peer fails proof of matching key | Handshake/key proof | Handshake fails |
| Missing mapping | Identifier absent from registry | Mapping | Reject mapping |
| Duplicate mapping | Identifier matches multiple principals | Mapping | Reject ambiguity and alert |
| Principal locked | Mapping valid, account locked | Principal status | Deny access |
| Active principal, missing role | No role for action | Authorization | Policy deny |
| Wrong tenant | Valid role, out-of-scope resource | Authorization | Reject |
| Policy service timeout | Cannot evaluate privileges | Authorization infra | Enforce approved fail behavior |
| Stale cache | Node retains old status or roles | Mapping/status/authz | Bounded invalidation or expiration |
| Node drift | Divergent trust bundle or policy version | Operations/config | Detect and standardize config |
| Backend TLS error | Edge TLS passes, upstream TLS fails | Downstream TLS hop | Record exact failing hop |
| Proxy bypass | Direct connection to backend | Architecture/policy | Backend still enforces auth and authz |

Tests must validate both external error codes and internal root causes. Do not test merely that connections fail; confirm the system classifies the right layer and avoids security-weakening fallbacks.

## 15. Operations and Troubleshooting Checklist

When handling a certificate incident, answer:

1. At which endpoint and hop did the request fail?
2. Did DNS return the expected address?
3. Did TCP establish?
4. Did the TLS handshake start and at which stage did it stop?
5. Are TLS version, algorithms, and SNI appropriate?
6. Which peer sent the certificate and which side verified?
7. Does the trust chain terminate at an authorized trust anchor?
8. Do hostname, SAN, validity, EKU, and Key Usage pass?
9. Is revocation status fresh and verified?
10. Is proof of key possession valid?
11. Does the certificate map to exactly one principal?
12. Is the principal active and authorized to use certificates?
13. Do role, action, resource, tenant, and context satisfy policy?
14. Are stale caches, tokens, or resumed sessions retaining prior state?
15. Do any proxies or nodes have divergent configurations?
16. Do logs include request ID, timestamp, and policy version without secrets?
17. Do fixes preserve certificate verification and default-deny behavior?
18. Were regression tests run across relevant layers post-fix?

## Conclusion

Errors in certificate-based authentication must be classified by layer: network, TLS handshake, certificate verification, identity mapping, principal status, and authorization. Network errors occur before certificates are exchanged; handshake errors concern protocol negotiation or peer auth requirements; verification errors concern trust chains, hostnames, validity, purpose, status, and key proofs; mapping errors concern resolving principals; authorization errors concern permissions on actions and resources.

Effective diagnosis starts from endpoints and connectivity, identifies the TLS stage, inspects the certificate, and only then evaluates mapping, account status, and policy. Logs must link hops and decisions without exposing private keys, tokens, or sensitive data. Fixing the right layer, preserving full verification, defaulting to deny when evidence is lacking, and running regression tests restore service without expanding trust boundaries unintentionally.
