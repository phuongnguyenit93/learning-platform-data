# Testing Missing Certificates, Wrong CAs, and Missing Intermediate Certificates

Certificate-based authentication testing requires more than a single passing connection case. A system must properly reject when a mandatory certificate is omitted, when a certificate was issued by a CA outside the trust domain, or when a full path cannot be built due to a missing intermediate certificate. These negative tests confirm mTLS settings and verification policies are genuinely enforced rather than working only on the happy path.

This lesson guides designing and running tests in a controlled environment, defining expected outcomes, gathering evidence, and distinguishing TLS-layer errors from application-layer errors. Content belongs to general information security, independent of programming language, operating system, and deployment platform.

After this lesson, you can:

- Design tests when a client omits a certificate in mTLS.
- Distinguish behavior when client certificate authentication is mandatory versus optional.
- Verify the system rejects certificates chaining to untrusted CAs.
- Construct and test missing intermediate CA cases without caches or AIA inadvertently masking them.
- Pinpoint the failure point: TLS handshake, path building, status verification, or authorization.
- Collect evidence and establish acceptance criteria for each scenario.

## 1. Objectives and Testing Scope

In certificate authentication, the verifier must inspect the certificate, build a path to an accepted trust anchor, and verify the subject's authority to use the corresponding private key. With mTLS, both client and server authenticate each other. Therefore, clarify whether you are testing the server certificate or the client certificate.

Three failure groups in this lesson:

1. **Missing certificate:** the party required to authenticate omits a certificate, or an endpoint lacks a mandatory certificate.
2. **Wrong CA:** the certificate may be cryptographically well-signed, yet the path terminates at a CA outside the permitted trust domain.
3. **Missing intermediate certificate:** the leaf certificate is presented, yet insufficient intermediate CAs are available to build a path to the trust anchor.

Tests must answer three questions:

- Does the system accurately detect the invalid condition?
- Does the system reject at the right layer without continuing to assign identity or permissions?
- Do logs and evidence explain the cause without exposing secrets?

## 2. Preparing a Safe Test Environment

Run tests only on organization-managed systems or systems authorized for testing. Use development, test, or staging environments with test data and accounts lacking sensitive privileges. Never insert test CAs, test keys, or intentionally invalid certificates into production trust stores.

### Test Components

A simple setup can include:

```text
             Permitted Trust Anchor
                       |
                 Intermediate CA A
                       |
                Valid Certificate
                       |
                 Client / Server

             Test CA B (untrusted)
                       |
               Wrong-CA Certificate
```

Prepare separately:

- A test trust anchor explicitly configured on the verifier.
- A valid intermediate CA and matching leaf certificate.
- Another CA absent from the verifier's trust store.
- A leaf certificate issued by the untrusted CA.
- A certificate set with and without intermediates to test path building.
- An mTLS service with an explicitly defined client authentication policy.
- Synchronized clocks, logs at both ends, and connection identifiers if available.

Never share private keys across environments or use production CA keys to generate test suites. Use clear identifiers like `test-client-a`, `untrusted-client-b`, and `test-intermediate-a` to avoid mixing up certificates in logs.

### Recording Baseline Configuration

Before running, record:

- Server certificate and server certificate chain being presented.
- Trust anchors and intermediate CAs accepted by the server for client authentication.
- Client certificate requirement mode: mandatory or optional.
- EKU, Key Usage, algorithm, and revocation status policies.
- AIA retrieval, issuer cache, and CRL/OCSP configs if any.
- Role of any proxy or load balancer in TLS termination.

Without recording baseline config, an unexpected pass could result from the environment trusting broader CAs than expected or holding cached intermediates.

## 3. Testing Missing Client Certificates

In mTLS, the server can ask the client to present a certificate. This test confirms mandatory or optional policies are enforced accurately.

### Case A: Client Certificate Is Mandatory

Configure the server to require a client certificate. Open a test connection from a client lacking a matching certificate or configured not to present one.

Expected results:

- The server actually sends a certificate request during the handshake.
- The client supplies no certificate.
- The handshake is rejected per TLS version behavior and server policy.
- No authenticated principal is created and no application permissions are granted.
- Logs indicate missing certificate or no accepted certificate.

Exact protocol alerts vary by TLS version and implementation. The critical criterion is that the connection is never treated as certificate-authenticated.

### Case B: Client Certificate Is Optional

Configure the server to request a certificate yet permit the handshake to continue if the client omits one. After connecting, attempt to access a resource requiring an authenticated identity.

Expected results:

- TLS handshake may complete without a client certificate.
- The session must be marked unauthenticated by client certificate.
- Resources requiring mTLS must deny access or require another approved authentication method.
- No default principal is assigned, nor is a successful TLS connection treated as proof of client identity.

This test is especially important because "TLS handshake succeeded" and "client authenticated" are distinct outcomes.

### Case C: Server Does Not Request a Certificate

If the design mandates mTLS yet the server omits the certificate request, that may indicate a misconfiguration. Inspect listener configs, proxies, and service routes to identify where client authentication was skipped. Never conclude a missing-certificate test passed merely because a certificate-less connection succeeded.

### Testing Missing Server Certificates

In server authentication, a TLS server must present a certificate per protocol. Without a valid server certificate, the client cannot verify endpoint identity and must reject the connection. This differs from missing client certificates: here the client is the verifier and the server is required to prove identity.

## 4. Testing Certificates Issued by the Wrong CA

"Wrong CA" in testing means the certificate does not chain to a trust anchor accepted by the verifier for the current purpose. The certificate may still hold a valid signature from a CA of another environment or another organization.

### Setup

1. Configure the verifier to trust only trust anchor A for the test.
2. Create or use an independent test CA B absent from the allowed trust store.
3. Issue a leaf certificate from CA B with seemingly appropriate identity and purpose.
4. Present the CA B certificate in a test connection.
5. Record the path the verifier attempts to build and the selected trust anchor.

### Expected Results

- The verifier may parse the certificate and verify the issuer's signature.
- The path fails to terminate at a permitted trust anchor.
- The certificate is rejected because issuer/chain lies outside the trust domain.
- No internal principal mapping or permission grant occurs.
- Logs distinguish trust/path errors from format, expiration, or wrong-purpose errors.

### Additional Checks

- Was CA B accidentally added to the system trust store or an application-specific trust store?
- Are broader trust anchors inherited from the environment or appliance?
- Does a proxy use a different trust store than the backend server?
- Did a cached intermediate allow a path to CA B to be accepted?
- Does any configuration allow self-signed certificates or ignore issuer errors in a processing branch?

Certificate B having a valid signature does not make it trustworthy. Trust must originate from trust anchors and policies accepted by the verifier.

## 5. Testing Missing Intermediate CA Certificates

Leaf certificates are typically signed by an intermediate CA, which is signed by a higher-level CA. Clients or servers need sufficient certificates to build a path to the trust anchor.

### Setting Up a Missing Intermediate Case

1. Create a test chain comprising trust anchor, intermediate, and leaf certificate.
2. Configure the verifier with the trust anchor, without placing the intermediate in its store or cache.
3. Present the leaf certificate without sending the required intermediate.
4. Disable or control AIA retrieval to determine clearly whether the system auto-downloads intermediates.
5. Run in a clean environment to avoid caches from prior verifications.

### Expected Results Without Supplementary Mechanisms

- The verifier cannot build a complete path.
- The certificate is rejected due to missing required intermediate issuer.
- Never auto-trust the leaf solely because the root trust anchor sits in the store.
- Never create principals or grant permissions from an unverified path.
- Logs indicate missing issuer/intermediate or path building failure.

### When AIA Retrieval Is Enabled

Some systems can fetch intermediates from an AIA URI. In that case, omitting the intermediate in the sent bundle might not fail verification. If AIA retrieval succeeds and the intermediate verifies fully to an accepted trust anchor, the path can be valid.

Therefore, execute two separate tests:

- **AIA disabled or unreachable:** confirm the system rejects when no intermediate exists in any allowed source.
- **AIA enabled:** confirm the system fetches only from policy-permitted sources, verifies signatures and CA role, and never promotes the intermediate into a trust anchor.

Do not rely on AIA as the sole intermediate distribution mechanism for critical systems if operations require high predictability and availability. Certificate bundles and chain configs should be explicitly managed.

## 6. Distinguishing Missing Intermediate from Wrong CA

Both errors can emit similar path-building messages yet stem from different root causes.

| Criterion | Missing Intermediate | Wrong CA |
|---|---|---|
| Required issuer certificate | Unavailable or cannot be fetched | May all be present |
| Final trust anchor | Could be a permitted trust anchor | Outside permitted trust anchors |
| Signatures | May verify once intermediate is found | May verify up to an untrusted CA |
| Result | Cannot build complete path | Path terminates outside trust domain |
| Remediation | Supply proper intermediate or fix distribution source | Use approved CA or update trust policy via governance |

Never resolve a missing intermediate error by adding arbitrary leaf or intermediate certificates to the trust store. Likewise, never add CA B to the trust store just to make a wrong-CA test pass.

## 7. Negative Test Matrix and Expected Results

The following matrix can serve as a baseline suite. Execute each row individually to isolate exact root causes.

| ID | Test Condition | Expected TLS Result | Expected Application Result |
|---|---|---|---|
| T01 | Omit cert when client certificate is mandatory | Handshake rejected | No principal; no resource access |
| T02 | Omit cert when client certificate is optional | Handshake may complete | mTLS-protected resources deny or require alternate auth |
| T03 | Server fails to request cert despite mTLS policy | Misconfiguration detected | Never treat connection as client-certificate authenticated |
| T04 | Certificate issued by untrusted CA | Path rejected | No principal mapping, no permissions |
| T05 | Leaf cert missing intermediate without AIA/cache | Cannot build path | No principal mapping, no permissions |
| T06 | Missing intermediate yet AIA fetches valid intermediate | May succeed if all checks pass | Grant access only per valid principal and policy |
| T07 | Intermediate fetched via AIA has wrong signature/CA constraints | Intermediate/path rejected | No principal mapping |
| T08 | Intermediate cached from earlier run | Outcome depends on valid cache and policy | Must record intermediate source and still verify path |
| T09 | CA B inadvertently added to trust store | T04 unexpectedly passes | Treat as trust config flaw requiring investigation |
| T10 | Valid certificate with unsuitable EKU/KU | Rejected per policy | No permissions granted |

When a negative test succeeds unexpectedly, never alter expectations to match the result. Treat it as a signal to inspect configs, trust stores, caches, proxies, or fallbacks.

## 8. Distinguishing Handshake Errors from Authorization Errors

A system can reject across multiple layers:

- **Network layer:** cannot reach listener or proxy.
- **TLS layer:** missing mandatory certificate or handshake protocol failure.
- **Path layer:** wrong CA, missing intermediate, or invalid CA signature.
- **Certificate policy layer:** wrong EKU/KU, expired, disallowed algorithm, or revoked.
- **Identity layer:** valid certificate fails to map to a unique principal.
- **Authorization layer:** valid principal lacks permission for the resource.

If a certificate is rejected at the TLS layer, there should normally be no authenticated principal. If TLS succeeds yet the application returns access denied, inspect mapping and authorization before blaming the certificate.

### Diagnostic Symptoms

| Symptom | What to Verify |
|---|---|
| Server logs no client certificate | Client omitted it, proxy did not forward, or server did not request |
| Client presents cert, server rejects issuer | Trust anchor, chain, and trust store at the actual verification point |
| `unable to build path` or equivalent | Missing intermediate, wrong issuer, cache, or AIA retrieval |
| TLS succeeds yet 401/403 | Principal mapping, account state, and authorization |
| Only one proxy fails | Trust store, TLS mode, and upstream config of that proxy |
| First run fails, second succeeds | Intermediate cache, status cache, or config change between runs |

Exact error names depend on TLS version and product. Record verbatim messages, emitting component, and context rather than inferring from generic codes alone.

## 9. Collecting Evidence for Each Test

Every test run needs a test ID, timestamp, configuration, and expected outcome. Minimum evidence includes:

- Test case ID and objective.
- Participating client, listener, proxy, and backend.
- TLS mode: passthrough, termination, or re-encryption.
- Presented certificate or omitted-certificate state.
- Fingerprint, issuer, serial number, and validity window if a certificate was sent.
- Sent certificate chain and intermediates available on each side.
- Actual trust anchors and trust stores used.
- Status of AIA retrieval, issuer cache, and CRL/OCSP cache.
- Handshake, path building, identity mapping, and authorization outcomes.
- Logs from client, proxy, and server with connection/request IDs.
- Actual result, expected result, and PASS/FAIL conclusion.

Do not collect private keys or keystore passwords to prove failures. Fingerprints and certificate identifying fields suffice for most cross-checks.

## 10. Procedure for Executing a Test Cycle

1. Pick one matrix row and record the exact condition to vary.
2. Confirm environment, accounts, and certificates are all test resources.
3. Save baseline configuration, trust stores, and relevant cache state.
4. Execute a test connection with a unique correlation ID.
5. Collect logs from client, proxy, and server.
6. Identify at which step failure occurred and which component decided.
7. Compare actual outcome against expected outcome.
8. If outcomes diverge, check fallbacks, trust stores, caches, AIA, and proxy routing before altering configs.
9. Restore environment state or delete temporary test artifacts per procedure.
10. Record conclusion, evidence, impact, and remediation actions.

Change only one primary variable per run. Simultaneously changing CA, intermediate, trust store, and mTLS mode obscures which factor altered the outcome.

## 11. PASS/FAIL Criteria

A test PASSes only when actual outcome aligns with defined policy and is backed by evidence.

### PASS for Negative Cases

- Certificate is rejected at the right layer per policy.
- No authenticated principal exists when a mandatory certificate is omitted or path is invalid.
- No application permissions are granted after certificate verification fails.
- Rejection reason is logged sufficiently for investigation.
- No fallback or unexpected trust store allows the connection to pass.

### FAIL for Negative Cases

- Connection is treated as authenticated despite omitting a mandatory certificate.
- Certificate from an out-of-domain CA is accepted.
- Certificate missing an intermediate is accepted without a policy-valid issuer source.
- Downloaded intermediate is automatically promoted to a trust anchor.
- Application assigns a default principal or grants access after verification failure.
- Logs fail to show which component verified the certificate or which path was used.

### INCONCLUSIVE Outcome

Mark inconclusive if actual configuration is unknown, caches were uncontrolled, logs lack correlation IDs, or a proxy may have verified instead of the backend without evidence. Never treat INCONCLUSIVE as PASS.

## 12. Cleanup After Testing

After completing tests, you must:

- Remove test certificates and keys from temporary stores per procedure.
- Remove any test CA from trust stores if added temporarily for a specific test.
- Clear or invalidate test caches verifiably.
- Restore mTLS policies and listener configs to approved state.
- Confirm zero test certificates are accepted in production.
- Retain logs and test results per retention policy, without keeping unnecessary key secrets.
- Re-verify one valid connection and one key negative connection after restoration.

Do not delete evidence needed for investigations or audits. Cleaning up the test environment and archiving test records are separate tasks.

## 13. Test Suite Design Checklist

### Setup

- [ ] Clarify whether testing client or server certificates.
- [ ] Specify mandatory vs. optional mTLS.
- [ ] Keep valid trust anchors and untrusted CAs isolated.
- [ ] Prepare complete certificate chains and intermediate-missing sets.
- [ ] Record trust store, proxy, AIA, and cache configs before running.

### Execution

- [ ] Each test case alters only one primary condition.
- [ ] Missing certificates tested in both mandatory and optional modes if supported.
- [ ] Wrong-CA certificates rejected even when that CA's signature is valid.
- [ ] Missing intermediates tested when AIA/cache cannot mask them.
- [ ] AIA retrieval tested separately if permitted by policy.
- [ ] Zero principals or permissions granted after verification fails.

### Evidence and Closure

- [ ] Logs include timestamps, connection IDs, and certificate fingerprints.
- [ ] Exact component executing TLS and certificate validation identified.
- [ ] PASS/FAIL/INCONCLUSIVE results backed by rationale.
- [ ] Test configs and caches restored.
- [ ] Zero test CAs and keys left in out-of-scope environments.

## 14. Self-Assessment Scenarios

**Scenario 1: A server is configured for mandatory mTLS, yet a certificate-less connection succeeds and accesses the API.** Is this a passing result?

No. Check whether the server actually sends a certificate request, whether a proxy terminates TLS, and whether the backend bypasses authentication. Under mandatory mTLS, requests without certificates must receive no principal or permissions.

**Scenario 2: A certificate issued by CA B has a valid signature, yet the system is configured to trust only CA A.** Should certificate B be accepted?

No. A valid signature only confirms CA B signed the certificate. CA B lies outside the approved trust domain, so the path must be rejected.

**Scenario 3: A leaf certificate lacks its intermediate, yet the second verification attempt succeeds.** Can we conclude the system does not need intermediates?

No. The first attempt may have fetched the intermediate via AIA or cached it. Control caches and AIA sources to identify where the path was built from.

**Scenario 4: An intermediate was successfully fetched via AIA.** Can we add it as a trust anchor to avoid future errors?

No. Intermediates must be verified along a path to an accepted trust anchor. Successful retrieval does not confer trust anchor status.

**Scenario 5: A server permits optional mTLS and a certificate-less connection completes.** Is this a security flaw?

Not necessarily. Check application policy: resources requiring mTLS must deny or require another authentication method. If the system treats a certificate-less session as authenticated, that is a flaw.

**Scenario 6: A missing-intermediate test case is marked PASS because the certificate was rejected, yet logs do not state the cause.** Is that sufficient evidence?

Not yet. The failure could stem from wrong CA, expiration, or disallowed algorithms. Confirm path building failed specifically due to the missing intermediate while all other conditions remained valid.

## 15. Conclusion

Testing missing certificates, wrong CAs, and missing intermediate certificates validates critical boundaries of certificate-based authentication. Missing certificates must be handled per published mandatory or optional modes; certificates from CAs outside the trust domain must be rejected; and paths missing intermediates must fail when no policy-permitted supplementary source exists.

Outcomes must be evaluated at both the TLS and application layers. A completed TLS connection does not mean a client is authenticated, and an application access failure is not necessarily a certificate error. Controlling trust stores, AIA, and caches, collecting correlated logs, pinpointing the verification point, and restoring environments post-test enable test suites to yield clear, reproducible evidence without weakening live systems.
