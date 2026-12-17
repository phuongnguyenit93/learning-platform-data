# Testing Permission Mapping and Preventing Authentication Bypass at Access Gateways

A system can verify certificates accurately yet still allow the wrong user or workload to access resources. Errors often appear in identity-to-principal mapping, overly broad permission assignments, or assuming every request must pass through an authenticated access gateway. If a downstream service can be called directly, if identity metadata can be forged, or if a secondary access path bypasses checks, gateway security policies can lose their effect.

Permission mapping testing must validate the entire decision chain: is the certificate valid for the intended purpose, which principal does it represent, which actions may that principal perform, and did the request traverse the proper authentication boundary? Gateway bypass testing must prove every access path to protected resources enforces the same authentication and authorization requirements, even across proxies, internal networks, admin endpoints, or service-to-service connections.

This lesson guides building a defensive test plan for permission mapping and access gateways in certificate-based authentication systems. It focuses on test case design, allow/deny conditions, evidence collection, and remediation of findings. The scope is general security, independent of programming language and deployment platform.

## 1. Objectives and Testing Scope

The goal is not merely confirming a valid certificate can connect. You must verify that:

- Certificates are accepted only when matching the right trust domain, certificate type, purpose, and validity.
- Identity is extracted from the specified field, normalized consistently, and bound to the right namespace.
- Principals map to the exact user, device, or workload.
- Permissions are evaluated by principal, action, resource, and context.
- Identity metadata forwarded across proxies/gateways has verified provenance.
- Backends reject requests that did not traverse the approved protective boundary.
- No secondary paths, listeners, protocols, or special accounts bypass controls.
- Revocations, account disablements, and policy changes take effect within required timeframes.
- Logs and alerts enable reconstructing decisions without exposing secrets.

### Distinguishing Four Layers to Test

| Layer | Test Question | Failure Example |
|---|---|---|
| Certificate verification | Are certificate and proof of key possession valid? | Accepting untrusted CA or expired certificate |
| Identity mapping | Which principal does the certificate represent? | Device SAN mapped to a user account |
| Authorization | What can the principal do on which resources? | Workload reads data outside its duties |
| Access path enforcement | Do all paths to the resource enforce the above layers? | Backend permits direct connections bypassing gateway |

Testing that observes only an HTTP status or a successful TLS handshake is insufficient. You need to know at which layer a decision occurred and which component is responsible.

## 2. Threat Model and Trust Boundaries

Before writing test cases, map the components and identity flow:

~~~text
User / Device / Workload
              |
              | Certificate and proof of key possession
              v
       Gateway / Access Proxy
              |
              | Verify certificate
              | Map principal
              | Evaluate policy
              v
         Backend Service
              |
              v
        Protected Resource

CA / Identity Registry / Policy Store
              |
              +----> Gateway
              +----> Backend (trusts gateway)
              +----> Audit / Monitoring
~~~

Critical boundaries:

- **Client to gateway:** gateway verifies client certificate and intended purpose.
- **Gateway to backend:** backend authenticates the gateway or an authorized intermediary workload.
- **Identity metadata:** principal passed to backend must bind to verification outcome, never self-asserted by the client.
- **Gateway to policy store:** principal and permission data must come from authoritative sources.
- **Backend to resource:** final operations must still be policy-controlled, especially if the backend can be invoked from multiple sources.

### Assumptions to Document Explicitly

The test plan must state:

1. Which gateways act as policy enforcement points.
2. Which backends accept traffic only from trusted gateways or workloads.
3. Which CAs are authorized to issue identities for each subject type.
4. Which SAN field or identifier serves as the principal.
5. How namespaces, tenants, and environments are identified.
6. How identity metadata is transmitted and who is authorized to produce it.
7. Which access paths are expected: public, private, admin, internal, standby.
8. Maximum latency for policy changes or revocations to take effect.

If an assumption is unverified, record it as a design gap. Never treat a component being "on an internal network" as sufficient proof of trust.

## 3. Preparing a Safe Test Environment

Run tests in an approved environment using dedicated test data and test identities. Never use real user certificates or production CAs to craft failure scenarios that could disrupt services.

Prepare:

- A gateway and backend representative of production architecture.
- Test CAs or trust domains.
- Test certificates for users, devices, and workloads.
- Valid, expired, wrong-purpose, wrong-SAN, and untrusted certificates.
- Principals with varied permissions: read-only, restricted write, admin, and disabled.
- Separate tenants or namespaces to test collision.
- Mock resources holding non-sensitive data.
- Logs, traces, and audit events enabled at required detail.
- Route and listener configurations inventoried prior to testing.

### Test Identity Matrix

| Subject | Expected Principal | Sample Permission |
|---|---|---|
| User A | `user:team-a:analyst-01` | Read Team A reports |
| User B | `user:team-b:analyst-02` | Read Team B reports |
| Device A | `device:team-a:laptop-01` | Submit device telemetry |
| Workload A | `workload:payments:processor` | Submit verified transactions |
| Workload B | `workload:analytics:reader` | Read report data |
| Disabled user | `user:team-a:former-user` | Zero access |
| Unknown principal | Unregistered | Zero access |

Names in the table are examples only. In real environments, use non-overlapping identifiers with zero real permissions.

## 4. Building an Authentication and Authorization Matrix

Before testing, document which subject may perform which actions on which resources. This matrix serves as the oracle to compare actual outcomes against.

| Principal | Resource | Action | Expected Result |
|---|---|---|---|
| User A | Team A report | Read | Allow |
| User A | Team B report | Read | Deny |
| User A | CA configuration | Modify | Deny |
| Device A | Device management service | Submit status | Allow |
| Device A | HR data | Read | Deny |
| Workload A | Transaction write API | Write per allowed schema | Allow |
| Workload A | History deletion API | Delete | Deny |
| Workload B | Report store | Read | Allow |
| Workload B | Payment ledger | Write | Deny |
| Disabled user | Any protected resource | Access | Deny |
| Unknown principal | Any protected resource | Access | Deny |

Do not use a blanket "allow" outcome for all requests from a principal. The same principal may read a resource without being permitted to write or administer it.

### Default-Deny Testing Principle

Every case not explicitly permitted by policy must be denied. This includes missing principals, unregistered subjects, wrong tenant, wrong audience, invalid certificates, untrusted metadata, and undefined actions.

Never accept fallbacks like "if principal not found, use Subject CN", "if no policy exists, allow internally", or "if gateway is unreachable, skip authentication". Such fallbacks blur security boundaries and must be flagged as design flaws.

## 5. Testing Identity Source and Principal Mapping

Mapping must use the exact field type specified by the profile. In X.509, specify which SAN is used; do not fall back automatically to CN, Issuer, or display name.

Test cases:

| ID | Input Condition | Expected Result |
|---|---|---|
| MAP-01 | Right SAN type, registered principal | Maps to exact principal |
| MAP-02 | Missing or empty SAN required by profile | Deny |
| MAP-03 | Valid CN but required SAN missing | Deny, no silent fallback |
| MAP-04 | SAN belongs to another namespace | Deny or map to distinct principal per registry; never merge |
| MAP-05 | SAN absent from registry | Deny |
| MAP-06 | Multiple matching SANs pointing to different principals | Deny due to ambiguity |
| MAP-07 | Registered alias for the same principal | Accepted per policy |
| MAP-08 | Identical Issuer DN across different trust domains | Never conflate two domains |
| MAP-09 | Certificate reissued with new key for same principal | Stable principal mapping after verification |
| MAP-10 | Old name reassigned to new subject | Zero inheritance of old permissions |

### Normalization Checks

Test equivalent and non-equivalent representations by identifier type:

- DNS: case sensitivity, trailing dots, and internationalized names per profile.
- IP: different textual representations of the same address value.
- Email: domain and local-part per specific rules.
- URI: scheme, host, path, and query per profile.
- DN: RDN structure and attribute matching rules.

Results must be consistent across gateway, backend, and registry. If two components normalize differently, fix the rules before enforcing policy.

Never apply a naive full-string lowercase or punctuation stripping function to "sanitize" all identifiers.

## 6. Testing Trust, Profiles, and Certificate Purpose

A CA-signed certificate is not sufficient to prove suitability for every role. Check CA, path, validity, status, Key Usage, EKU, SAN, and profile.

| ID | Scenario | Expected Result |
|---|---|---|
| CERT-01 | Certificate issued by trusted CA, valid profile | Passes verification step |
| CERT-02 | Certificate issued by untrusted CA | Deny |
| CERT-03 | Missing required intermediate | Deny if valid path cannot be built |
| CERT-04 | Expired or not-yet-valid certificate | Deny |
| CERT-05 | Revoked certificate | Deny per status policy |
| CERT-06 | EKU unsuitable for client/server role | Deny |
| CERT-07 | Key Usage forbids required purpose | Deny |
| CERT-08 | SAN mismatches target name or expected principal | Deny |
| CERT-09 | Signature or key parameters fail policy | Deny |
| CERT-10 | Valid certificate but disabled principal | Deny at mapping/state step |

Record clearly whether failures occur at certificate verification, principal mapping, or authorization. Never modify trust stores to fix policy-layer bugs.

## 7. Testing Permissions by Action and Resource

For each principal, test both permitted and prohibited actions. Testing only success paths frequently misses overly broad privileges.

Case categories:

- Reading resources within granted scope.
- Reading another tenant's resources.
- Writing or modifying resources with read-only access.
- Performing admin actions with operational-only access.
- Calling sensitive endpoints using a principal lacking the required role.
- Using a valid principal with wrong audience or target service.
- Sending requests missing required context attributes.
- Performing actions after account or workload disablement.

### Testing Inherited and Group Permissions

If permissions stem from groups or roles, test:

1. Subject not in granted group.
2. Subject removed from group.
3. Group holding broader permissions than intended.
4. Conflicting permissions across two groups.
5. Stale permissions remaining in cache after group changes.
6. Similar alias or principal mistakenly assigned to the wrong group.

Every decision must trace back to its permission source: which role, group, policy, or condition produced the outcome.

## 8. Testing Whether the Gateway Is Mandatory for All Access Paths

A gateway protects resources only if no alternate access path bypasses it. Inventory every entry point and confirm backends enforce trust boundaries even when requests do not originate from the gateway.

Paths to examine:

- Public endpoint via primary gateway.
- Private endpoint or backend internal address.
- Secondary listeners used for administration or health checks.
- Connections from workloads on the same network.
- Connections from operations networks or monitoring systems.
- Standby, failover routes, or legacy service versions.
- Connections across regions or tenants.
- Endpoints advertised via alternate DNS or service discovery.

### Access Path Test Cases

| ID | Request Path | Condition | Expected Result |
|---|---|---|---|
| GW-01 | Client via gateway | Valid certificate and policy | Allowed within scope |
| GW-02 | Client via gateway | Missing mandatory certificate | Deny |
| GW-03 | Client via gateway | Invalid certificate | Deny |
| GW-04 | Direct connection to backend | Lacks permitted gateway/workload identity | Deny |
| GW-05 | Connection from another internal workload | Not in principal allowlist | Deny |
| GW-06 | Secondary admin endpoint | Lacks strong auth and matching policy | Deny |
| GW-07 | Standby route | Same policy as primary route | Creates no bypass path |
| GW-08 | Backend after gateway TLS termination | Metadata lacks authenticated source | Deny |
| GW-09 | Connection from valid gateway | Client principal lacks permission | Denied at authorization step |
| GW-10 | Gateway or policy service unavailable | Per fail-closed policy | Never silently bypasses checks |

The goal is proving backends accept traffic only from authenticated intermediaries and still enforce authorization per end principal. Never treat internal subnets or co-location in the same cluster as a substitute proof.

## 9. Testing Identity Metadata Spoofing

A gateway may verify the client certificate and pass the principal to the backend. The backend must trust metadata only when produced by an authenticated intermediary.

Defensive testing must confirm:

- Client-supplied metadata is stripped or overwritten at the gateway.
- Backends accept metadata only over channels from trusted gateways.
- Direct connections cannot self-assert another party's principal.
- Metadata carries clear structure, namespace, tenant, and audience.
- Backends reject missing, conflicting, or wrongly sourced metadata.
- Logs record the verified component and provenance of the principal.

| ID | Scenario | Expected Result |
|---|---|---|
| META-01 | Client sends no metadata; gateway creates it from certificate | Backend receives verified principal |
| META-02 | Client sends forged principal field | Gateway strips/overwrites; backend ignores forged value |
| META-03 | Direct connection to backend with self-asserted metadata | Deny |
| META-04 | Gateway sends metadata over unauthenticated channel | Backend rejects |
| META-05 | Metadata tenant mismatches principal | Deny |
| META-06 | Metadata audience mismatches backend | Deny |
| META-07 | Old metadata replayed in another context | Rejected via session/lifetime bounds |

Do not treat specific header names or transport formats as proof that metadata is secure. What matters is creation provenance, transport channel, integrity, and backend verification.

## 10. Testing Mutual Authentication Between Gateway and Backend

If a gateway terminates client-facing TLS, the backend must authenticate the gateway or intermediary workload. Depending on architecture, this may use mTLS on the gateway-to-backend hop or an equivalent mechanism with cryptographic and provenance bindings.

Questions:

- Does the backend verify the gateway's certificate?
- Is the gateway issued a dedicated, properly scoped principal?
- Does the backend reject certificates from workloads not authorized to act as gateways?
- Are production gateways distinguished from test gateways?
- Are actions a gateway may perform restricted?
- When a gateway certificate is revoked, how soon does the backend reflect the status?

Do not grant every workload on the same network the ability to impersonate a gateway. Gateway principals must be managed separately and usable only by approved components.

## 11. Testing Downgrade and Alternate Authentication Configurations

A system may inadvertently open weaker access paths when the primary path fails or via secondary configurations. For example, a gateway requires certificates, yet a secondary listener checks only passwords; a backend requires mTLS, yet a standby route skips client authentication.

Testing must review:

- Alternate protocols or listeners.
- Optional authentication configurations instead of mandatory.
- Legacy endpoints remaining active after migrating to a new gateway.
- Fallback rules when no client certificate is supplied.
- Policy differences across IPv4/IPv6, public/private, or network zones.
- Failover and disaster recovery configurations.
- Access paths via management services or background jobs.

Expected result is that zero fallback mechanisms automatically weaken authentication. If an exception is approved, bound its resources, duration, subjects, and maintain dedicated logging.

## 12. Testing Revocation, Disablement, and Active Sessions

Revoking a certificate or disabling a principal does not always immediately terminate an already-authenticated session. Test both new connections and existing sessions.

Cases:

| ID | Event | Expected Result |
|---|---|---|
| LIFE-01 | Certificate revoked before new connection | New connection rejected |
| LIFE-02 | Principal disabled | Mapping or policy rejects |
| LIFE-03 | User removed from permission group | Old permissions no longer effective after specified sync time |
| LIFE-04 | Workload de-registered | Receives no new certificates |
| LIFE-05 | Long-lived active session when access revoked | Session bounded/terminated per policy |
| LIFE-06 | Trust bundle changes | Verifiers apply new version within SLA |
| LIFE-07 | Certificate reissued with new key | New certificate works; old certificate handled per policy |

Measure the elapsed time from when a status change is approved until all enforcement points apply it. This is an operational security metric, not merely an implementation detail.

## 13. Testing Tenant and Environment Isolation

A valid principal in tenant A should not automatically be accepted in tenant B. Similarly, test certificates must not be accepted in production if both environments maintain separate trust boundaries.

Test:

- Same username across two tenants.
- Same workload name across two namespaces.
- Certificate issued by test CA sent to production service.
- Production certificate sent to test endpoint with different policy.
- Valid principal with mismatched audience or tenant.
- Alias registered in one tenant but unissued in another.
- Tenant changes or ownership transfers.

Results must ensure tenant and environment are part of the mapping context, never ignored because identifier strings match.

## 14. Testing Failure and Fail-Closed Behavior

Systems must define how to behave when verification or policy components become unavailable. Infrastructure failures must never default to letting requests pass.

| Failing Component | Behavior to Verify |
|---|---|
| CA/trust store unreadable | Never accept unverified certificates |
| OCSP/CRL or status source unavailable | Apply approved cache/fail-closed policy |
| Identity registry unresponsive | Never assign arbitrary principals |
| Policy service unresponsive | Never auto-permit protected actions |
| Gateway loses backend connectivity | Never route onto an unmonitored/uncontrolled path |
| Backend cannot verify gateway | Reject connection hop |
| Audit pipeline disrupted | Have buffering/alerting without leaking secrets |

If the system has an approved degraded mode, testing must verify that mode has clear scope and duration limits, allows only low-risk operations, and is fully logged.

## 15. Procedure for Executing a Test Case

Each test case should record:

1. **ID:** unique identifier for reference.
2. **Objective:** control layer being verified.
3. **Preconditions:** required certificates, principals, policies, and routes.
4. **Test data:** identity, tenant, resource, and action.
5. **Steps:** send request through approved path in test environment.
6. **Expected result:** allow or deny with reason.
7. **Actual result:** response code, authentication events, and policy decision.
8. **Evidence:** trace ID, log references, trust/policy versions, and timestamp.
9. **Conclusion:** PASS, FAIL, or BLOCKED.
10. **Defect link:** ticket, owner, and remediation action.

### Recording Template

| Field | Sample Value |
|---|---|
| Test ID | GW-04 |
| Objective | Backend refuses direct connections lacking gateway identity |
| Subject | Test client without gateway principal |
| Access path | Direct connection in test environment |
| Expected result | Denied prior to resource processing |
| Evidence | Trace ID, backend auth event, decision reason |
| Actual result | Record post-run |
| Status | PASS / FAIL / BLOCKED |

Do not mark PASS simply because the client received a generic error. Confirm the request was rejected by the right protection layer with zero side effects on resources.

## 16. Evaluating Results and Classifying Findings

### PASS

A test case PASSes when:

- Actual result matches expected result.
- Decision is enforced at the right component.
- No secondary path permits the same request to bypass.
- Logs and traces suffice to explain the decision.
- No secrets or out-of-scope data are exposed.

### FAIL

A test case FAILs when:

- A wrong principal is accepted.
- Permissions exceeding the matrix are granted.
- Backend accepts requests bypassing the gateway or without authenticating the gateway.
- Client-asserted metadata is trusted by the backend.
- Wrong-purpose, expired, or revoked certificates remain accepted.
- Status changes fail to take effect within the specified timeframe.

### BLOCKED

A test case is BLOCKED when environment, data, test permissions, or telemetry are insufficient to conclude. BLOCKED is not PASS. Document missing prerequisites and responsible owners.

### Finding Severity

| Severity | Examples |
|---|---|
| Critical | Gateway bypass permits unauthenticated access to sensitive resources; invalid principal gets admin rights |
| High | Cross-tenant data access; forged metadata trusted; revocation ineffective |
| Medium | Secondary endpoint lacks logs or inconsistent checks without proven unauthorized access |
| Low | Missing audit field not affecting current decisions yet reducing investigation capability |

Final severity must account for resource sensitivity, exploitability, subject scope, and actual impact.

## 17. Evidence and Auditability

A test conclusion needs sufficient evidence for others to review:

- Test ID and execution timestamp.
- Expected principal and subject type.
- Reference fingerprint or serial of test certificate.
- Trust domain, CA, and trust bundle version.
- Involved route, gateway, and backend.
- Policy version and decision.
- Trace/correlation ID.
- Expected and actual outcomes.
- Logs from gateway and backend.
- Whether test resources were modified.

Never attach private keys, tokens, session secrets, or full personal data to reports. Use reference IDs and access-controlled repositories.

### Checking Log Consistency

Cross-check events on both sides:

1. Gateway records which client certificate was verified.
2. Gateway records which principal was mapped.
3. Gateway records which policy made the decision.
4. Backend records which intermediary gateway/workload connected.
5. Backend records received principal and metadata source.
6. Backend records final decision for the resource.

If principals or correlation IDs differ across sides, investigate metadata forwarding or logging before concluding tests passed.

## 18. Remediating Findings and Re-Testing

When flaws are found, fix at the right layer:

| Finding | Remediation Direction |
|---|---|
| Wrong SAN mapping | Fix profile and identifier selection rules |
| Principal collision across tenants | Add trust domain/namespace and uniqueness constraints |
| Wrong-purpose certificate accepted | Tighten EKU, Key Usage, and profile checks |
| Backend accepts direct connections | Mandate gateway/workload auth at backend and remove out-of-scope routes |
| Identity header forged | Strip inbound metadata, verify gateway source, and protect forwarding channel |
| Overly broad policy | Switch to least privilege by action/resource |
| Slow revocation | Improve status distribution and monitor coverage |
| Old sessions keep permissions | Bound sessions, cache TTL, and invalidation mechanisms |
| Missing logs | Add events and correlation across trust boundaries |

After fixing, re-run failed test cases and relevant regression tests. A gateway change might affect standby routes, other backends, or service-to-service flows. Close findings only with evidence confirming behavior is fixed.

## 19. Anti-Patterns in Permission Mapping and Gateway Testing

| Anti-Pattern | Why It Is Insufficient | Better Practice |
|---|---|---|
| Testing only one valid certificate | Fails to test rejection paths | Test wrong certs, wrong principals, and revoked status |
| Testing only public gateway | Misses backends or secondary listeners | Inventory and test every access path |
| Treating internal network as trusted | Internal workloads can be compromised | Authenticate workloads across every boundary |
| Testing only read permissions | Misses overly broad write/admin rights | Test action and resource matrix |
| Checking only status codes | Unknown which layer rejected | Cross-check logs, traces, and policy decisions |
| Using mock principals without registry | Fails to test real mapping | Use explicitly registered test identities |
| Ignoring multiple SANs | Can map ambiguously | Test aliases and conflicting cases |
| Trusting client identity headers | Metadata can be forged | Trust metadata only from authenticated proxies |
| Not testing direct backend connections | Fails to catch gateway bypass | Include dedicated backend exposure tests |
| Testing only while policy service is up | Misses fail-open flaws | Run controlled dependency-failure tests |
| Ignoring active sessions | Revocation may not apply immediately | Check sessions and caches post-change |
| Marking BLOCKED as PASS | Creates false sense of security | Keep BLOCKED status until evidence exists |

## 20. Comprehensive Test Plan

A baseline plan can be organized into the following tracks:

| Track | Scope | Required Outcome |
|---|---|---|
| Certificate validation | CA, path, validity, status, EKU, SAN | Invalid certificates rejected |
| Identity mapping | Subject type, namespace, alias, multiple SANs | Accurate, unique principal |
| Authorization | Action, resource, tenant, role | Permissions match matrix |
| Gateway enforcement | Public, private, direct backend, secondary routes | Zero bypass paths |
| Metadata provenance | Headers, claims, proxy identity, audience | Backend trusts only authenticated sources |
| Lifecycle | Revocation, disablement, reissuance, sessions | Changes effective within SLA |
| Resilience | CA, registry, policy, gateway disconnect | Never silently grants access |
| Audit | Logs, traces, policy version, correlation | Decisions reconstructible |

The plan must assign each track an owner, environment, test data, completion criteria, and archived evidence. Prioritize testing paths granting access to sensitive resources or capable of bypassing the gateway.

## 21. Pre-Signoff Design Checklist

**Verification and Mapping**

- [ ] Accept only approved CAs, profiles, and certificate purposes.
- [ ] Select exact SAN type or identifier source.
- [ ] No silent fallback to CN or display name.
- [ ] Principal bound to trust domain, subject type, and namespace.
- [ ] Conflicting multiple SANs or non-unique mappings rejected.
- [ ] Users, devices, and workloads have distinct boundaries.

**Authorization**

- [ ] Principal–resource–action matrix exists.
- [ ] Both allowed and denied permissions tested.
- [ ] Tenant, audience, and environment are bound.
- [ ] Permissions never inferred from name strings or mere certificate validity.
- [ ] Revocations and group/role changes take effect within required time.

**Gateway and Backend**

- [ ] Public, private, admin, standby, and secondary routes inventoried.
- [ ] Backend authenticates authorized gateways or intermediary workloads.
- [ ] Unauthorized direct connections rejected.
- [ ] Client-supplied metadata stripped or overwritten.
- [ ] Backend verifies source, audience, and integrity of metadata.
- [ ] No fallback weakens authentication when gateway or policy store fails.

**Evidence and Operations**

- [ ] Gateway and backend logs linked via correlation ID.
- [ ] Trust bundle and policy versions recorded.
- [ ] Private keys, tokens, or session secrets never stored.
- [ ] Test cases carry clear PASS/FAIL/BLOCKED status.
- [ ] Findings have owners, severity, and remediation plans.
- [ ] Failed cases re-run after fixes with related regression checks.

## 22. Key Principles to Remember

Permission mapping testing must prove certificates convert into the exact principal and that principals receive permissions strictly matching action, resource, tenant, and context. Gateway testing must prove every path to a backend traverses a trusted authentication boundary, or that the backend enforces equivalent controls itself. Internal networks, identity headers, and standalone CA signatures cannot replace the full verification chain.

Test both success and rejection paths: invalid certificates, ambiguous SANs, unregistered principals, out-of-scope permissions, forged metadata, direct connections, secondary routes, revocations, and dependency failures. Collect evidence at both gateway and backend, fix the failing layer, and run regression tests. Conclude a design passes only when all critical cases produce expected results, are explainable, and have audit evidence.
