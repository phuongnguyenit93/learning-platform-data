# Testing Rejection of Expired, Revoked, Wrong-Identity, Wrong-CA, and Wrong-Purpose Certificates

A secure certificate-based authentication system must reject certificates that fail policy, even if the certificate has a valid signature or was issued by a familiar CA. Successful testing does not only prove that valid certificates are accepted; it must also prove that each type of invalid certificate is rejected for the right reason.

This lab focuses on five common failure classes: expired or not-yet-valid certificates, revoked certificates, mismatched identities, untrusted or out-of-scope CAs, and certificates unsuitable for the intended purpose. These classes may appear independently or in combination. Testers must prepare controlled test data, define expected results prior to execution, observe the rejection point, and store sufficient evidence to explain the outcome.

The scope is general security and PKI testing. Steps do not depend on a specific programming language, operating system, product, or deployment platform.

## 1. Objectives and Testing Principles

A certificate is only accepted when it satisfies all conditions regarding trust path, validity period, revocation status, purpose, identity, and proof of key control. Depending on protocol and policy, systems may also verify constraints such as algorithm, key length, certificate policies, domain names, tenant, or account status.

The testing objective is to confirm the following:

1. A valid certificate matching the correct profile is accepted in the expected context.
2. Expired or not-yet-valid certificates are rejected.
3. Revoked certificates are rejected according to status policy.
4. Certificates whose identity mismatches the target are rejected.
5. Certificates chaining to an untrusted or unauthorized CA are rejected.
6. Certificates with wrong Key Usage, Extended Key Usage, or profile for the purpose are rejected.
7. Rejection comes from the right verification step, not an unrelated error.
8. Logs and test evidence are sufficient to reproduce, classify, and investigate outcomes.

### Key Principles

- **Change one primary condition per test case.** If a certificate is simultaneously expired, from the wrong CA, and has a mismatched identity, rejection does not prove the system checked all three conditions.
- **Keep a valid case as a control.** Confirm the same environment and protocol flow can accept a valid certificate.
- **Verify both outcome and reason.** A connection failing due to a network error does not prove certificate checks worked.
- **Use controllable time and status.** Do not modify the clock or revocation data of shared systems outside the test scope.
- **Distinguish `revoked` from `unknown` or unable to check.** Never treat a status query failure as proof a certificate is good.
- **Evaluate in context.** A certificate may be valid for server authentication yet invalid for client authentication.
- **Never turn test failures into production exceptions.** Use only approved test CAs, keys, certificates, and resources.

## 2. Pre-Acceptance Certificate Verification Model

Before building a test matrix, define the conditions the verifier must check. A general flow can be illustrated as:

```text
Receive certificate and key proof
              |
              v
Build and verify certificate path
              |
              v
Check validity period and certificate constraints
              |
              v
Check revocation status
              |
              v
Check purpose and profile
              |
              v
Match identity against target
              |
              v
Verify proof of key control
              |
              v
Map subject and evaluate access policy
              |
              v
Accept or reject
```

Actual order may vary by protocol and implementation. Some checks may occur during the handshake or be performed at a downstream service. What matters is that all mandatory conditions are enforced before permitting the protected action.

Do not assume every failure produces a uniform standard error code. A protocol may return only a generic handshake failure to the peer, while internal logs record the specific cause. Test suites should specify both external behavior and observable internal events.

### Distinguishing Failure Layers

| Layer | Failure Example | Expected Result |
|---|---|---|
| Trust path | Cannot find path to a permitted trust anchor | Reject certificate |
| Validity | `notAfter` in the past or `notBefore` in the future | Reject certificate at verification time |
| Revocation | CRL or OCSP confirms certificate is revoked | Reject certificate |
| Identity | SAN or identifier does not match target | Reject identity |
| Purpose | EKU/KU does not permit requested role | Reject certificate usage in that context |
| Key proof | Signature proving key control is invalid | Reject authentication session |
| Authorization | Identity is valid but lacks resource permission | Reject specific action |

A negative certificate test case should be designed so it does not accidentally fail at an earlier layer. For instance, when testing wrong purpose, use a certificate with a valid trust chain, unexpired validity, unrevoked status, and matching identity. That way, if the system rejects, you can focus on checking the purpose policy.

## 3. Preparing Environment and Test Data

Negative test cases need dedicated, reproducible data. Build a test domain with its own root CA, intermediate CA, subject certificates, CRL/OCSP, and target identities specifically for testing.

### Minimum Dataset

| Component | Purpose |
|---|---|
| Trusted test CA | Issue valid certificates as positive control |
| Untrusted test CA | Create certificates with valid signatures but unaccepted path |
| Test intermediate CA | Test path building and issuing CA scope |
| Valid certificate | Confirm standard flow succeeds |
| Expired certificate | Test `notAfter` boundary |
| Not-yet-valid certificate | Test `notBefore` boundary |
| Revoked certificate | Test CRL/OCSP and CA scope |
| Wrong-identity certificate | Test SAN or identifier against target |
| Wrong-purpose certificate | Test KU/EKU and profile |
| Test private keys | Generate key-control proof in an isolated environment |
| Known target identities | Serve as matching and mapping baseline |
| Logs and test clock | Record timestamp, reason, and status of each run |

### Sample Certificate Matrix

| Sample ID | CA Chain | Validity | Status | Identity | Purpose |
|---|---|---|---|---|---|
| CERT-VALID | Trusted | Valid | Good | Matches | Right profile |
| CERT-EXPIRED | Trusted | Expired | Good | Matches | Right profile |
| CERT-NOT-YET | Trusted | Not yet valid | Good | Matches | Right profile |
| CERT-REVOKED | Trusted | Valid | Revoked | Matches | Right profile |
| CERT-WRONG-ID | Trusted | Valid | Good | Mismatch | Right profile |
| CERT-UNTRUSTED-CA | Untrusted | Valid | Good or not queried | Matches | Right profile |
| CERT-WRONG-PURPOSE | Trusted | Valid | Good | Matches | Wrong KU/EKU |

The samples above are testing concepts. Exact naming and certificate creation depend on environment tooling, but each sample must clearly document which attribute differs from the control sample.

### Environment Controls

- Isolate test CAs and keys from CAs and keys used in production.
- Do not use real identities or sensitive data in test certificates.
- Ensure the verifier uses the intended test trust store and test CRL/OCSP sources.
- Record the test timestamp and time source used by the system.
- Confirm certificate and status caches are refreshed or isolated between runs.
- Have a way to restore the test configuration to baseline.
- Do not place test private keys in shared repositories or send them over insecure channels.

## 4. Control Case: Valid Certificate Must Be Accepted

Before testing rejections, prove the test environment works properly with a valid certificate. If the control case fails, subsequent negative cases lose diagnostic value because the system may be failing due to a baseline misconfiguration.

### Input Conditions

- Certificate issued by a CA inside the properly scoped trust store.
- Complete certificate path satisfying CA constraints.
- Test time falls within the validity period.
- Revocation status confirmed good and fresh per policy.
- Identity in the certificate matches the authentication target.
- KU, EKU, and profile fit the requested role.
- Presenting party can prove possession of the private key.

### Execution Steps

1. Record fingerprint, issuer, serial, and validity of the certificate.
2. Confirm the required trust anchor and intermediate CAs exist in test configuration.
3. Confirm the CRL/OCSP source returns the expected status for that exact certificate.
4. Send a request through the same authentication flow used for negative cases.
5. Verify the system accepts the certificate and maps to the right principal.
6. Confirm access permissions stay within the scope granted to the test principal.
7. Save logs, timestamp, and outcome.

**Expected Result:** Certificate is accepted at the verification and authentication layers; access permissions remain separately evaluated per policy. If the control case fails, halt interpretation of negative cases until the underlying cause is fixed.

## 5. Testing Expired or Not-Yet-Valid Certificates

X.509 has two critical timestamps: `notBefore` and `notAfter`. A certificate is valid only within the specified interval, according to the verification system's time-handling rules. An expired certificate does not become valid simply because the CA signature remains intact or the subject account is still active.

### Case A: Expired Certificate

**Objective:** confirm the system rejects a certificate when the check time exceeds `notAfter`.

**Preparation:** create a test certificate with a trusted CA chain, matching identity, right purpose, and appropriate revocation status, but set `notAfter` in the past relative to the test clock.

**Execution:**

1. Inspect the `notAfter` field and record the verifier's current time.
2. Confirm CA, identity, and purpose conditions are all valid.
3. Submit the certificate through the standard authentication flow.
4. Observe the outcome and validity-check logs.

**Expected Result:** rejected due to certificate expiration. No authenticated session or authorization is granted based on that certificate.

### Case B: Not-Yet-Valid Certificate

**Objective:** confirm the system does not accept a certificate before `notBefore`.

**Preparation:** create a test certificate with `notBefore` in the future relative to the test time; keep other attributes valid.

**Execution:** submit the certificate in the same flow and confirm the verifier uses the right current time.

**Expected Result:** rejected because the certificate is not yet valid.

### Case C: Clock Skew

Clock skew can cause a valid certificate to appear not yet valid or prematurely expired, or remain accepted past expiration. Testing should observe system time, sync source, and tolerance policy if any. Do not alter the global clock of a server serving live users to create test cases.

Use virtual clocks, isolated environments, or pre-dated test certificates instead. If the system has a clock skew tolerance, document the exact limit and verify it does not excessively extend validity.

### Mistakes to Avoid

- Having an expired certificate also revoked, making it impossible to tell which layer rejected it.
- Checking expiration dates only in an admin UI without running the real authentication flow.
- Ignoring `notBefore` and testing only `notAfter`.
- Failing to verify the verifier's clock or timezone.
- Reusing an old certificate without checking its fingerprint, accidentally testing the wrong sample.

## 6. Testing Revoked Certificates

Revocation is a CA decision that a certificate is no longer acceptable prior to expiration. Reasons may include private key compromise, misissuance, subject ineligibility, or other security events. Verifiers must check status within the exact issuing CA scope.

### Distinguishing Three Status Outcomes

| Status | Meaning | General Handling |
|---|---|---|
| Good | Status source confirms certificate is not revoked per provided data | May proceed to other checks if data is fresh and properly scoped |
| Revoked | Certificate has been revoked | Reject certificate |
| Unknown or indeterminable | Source lacks info or status cannot be verified | Apply defined failure policy; never treat as Good |

`Unknown`, timeout, or CRL download failure does not mean `Revoked`, nor is it `Good`. Policy may mandate fail-closed, bounded caching, or approved exceptions for certain low-sensitivity operations. This behavior must be tested separately.

### Case A: CRL Contains Certificate Serial

**Objective:** confirm the verifier recognizes a certificate whose serial number appears in the applicable CRL for the issuing CA.

**Preparation:** use the test CA to issue a subject certificate; generate a validly signed CRL belonging to that exact CA, with valid lifetime and scope, containing the test certificate's serial number.

**Execution:**

1. Verify the CRL is signed by the authoritative CA and is not past due.
2. Check the certificate's issuer and CRL scope.
3. Confirm the certificate's serial appears in the revocation list.
4. Submit the certificate through the authentication flow.
5. Check logs showing revoked status and referencing the exact certificate.

**Expected Result:** certificate is rejected due to revocation. Another certificate of the same subject is not automatically rejected if it is not revoked and policy does not require locking the entire subject.

### Case B: OCSP Returns Revoked

**Objective:** confirm signed OCSP responses with matching certificate identifiers are handled properly.

**Preparation:** configure a test responder to return revoked status for the exact CertID. Ensure the CertID matches the issuing CA and serial being checked.

**Execution:** submit the certificate through the authentication flow, then verify response signature, responder identity, generation time, and returned status.

**Expected Result:** certificate rejected because of revoked status. Reject responses from unauthorized responders or responses meant for a different certificate.

### Case C: Stale Revocation Data

**Objective:** confirm the system does not use status data past the policy freshness limit.

**Preparation:** generate a test CRL or OCSP response with timestamps older than the allowed threshold, or simulate an un-updated responder.

**Expected Result:** system recognizes stale data and handles it per defined policy. Never treat stale data as fresh confirmation that a certificate is still good.

### Case D: Status Source Unavailable

**Objective:** confirm behavior when CRL/OCSP cannot be queried.

**Preparation:** make the test source unresponsive or return connection errors, while the certificate and other attributes remain valid.

**Expected Result:** matches fail-closed, bounded cache, or exception policy. Logs must distinguish status query failure from revoked status. If the system rejects, the reason must be inability to verify status per policy, never mislogging that the CA revoked the certificate.

### Common Mistakes When Testing Revocation

- Using a CRL from a different CA or a CRL not covering the certificate under test.
- Comparing serial numbers alone while ignoring the issuing CA.
- Accepting an expired CRL or invalid CRL signature.
- Accepting an OCSP response with a mismatched CertID.
- Trusting an unauthorized responder.
- Using stale cache after revocation status has been updated.
- Lumping `unknown` with `good` in logs or decisions.
- Revoking one certificate and accidentally locking all certificates of the subject without policy basis.

## 7. Testing Wrong-Identity Certificates

A certificate may be signed by a trusted CA and still valid, yet represent a different identity from the target being authenticated. This is critical because CA signature verification only confirms issuance origin; the verifier must still confirm the certificate represents the intended peer, server, user, device, or service.

### Choosing the Right Identity Attribute

In X.509, identity may reside in Subject DN or Subject Alternative Name (SAN). Attribute type and matching rules depend on purpose:

- DNS-based server authentication: match target name against DNS SAN per applicable rules.
- IP-based server authentication: check IP SAN matching target address.
- Service or workload authentication: check URI or identifier per defined namespace.
- User or device authentication: map profile-permitted attribute to an authoritative registry.
- IKE peer authentication: check peer ID against the identity represented by the certificate per IKE policy.

Do not treat every string in Subject or SAN as equivalent. For example, a DNS-looking string inside a URI SAN does not automatically satisfy DNS verification. Wildcard rules, normalization, case sensitivity, and namespaces must follow the identifier type.

### Case A: DNS SAN Mismatches Hostname

**Objective:** confirm a PKI-valid server certificate is rejected when target name mismatches.

**Preparation:** issue a certificate from a trusted CA for `api-a.example.test`, then connect to `api-b.example.test`. Keep validity, revocation status, and EKU valid.

**Expected Result:** rejected due to hostname mismatch. Do not accept merely because the certificate has a valid signature or belongs to the same organizational domain.

### Case B: IP SAN Mismatches Target Address

Issue a certificate with an IP SAN for a test address different from the address connected to. Verifier must reject if the profile requires exact IP verification.

### Case C: Unmapped User or Workload Identifier

Issue a certificate with a syntactically valid identifier attribute that does not exist in the registry, belongs to a different namespace, or maps to multiple principals. Expected result is rejection or routing to a defined enrollment/approval workflow. Never pick the closest-looking record.

### Case D: Duplicate Subject with Different SAN

Create two certificates with identical Subject DNs but different SANs. Verify the system uses the profile's identifier field and does not conflate two subjects simply due to identical Common Names or display names.

### Case E: Wrong Tenant or Namespace

Create a certificate with a valid identifier in tenant A and use it to access tenant B resources. Expected result is rejection due to wrong scope. Identical service names or user IDs must never cause two tenants to share an identity.

### Mistakes to Avoid

- Checking only Subject CN when profile requires SAN.
- Using generic string comparison for DNS, IP, URI, and email.
- Accepting overly broad wildcards or applying wildcard rules improperly.
- Skipping target hostname checks and verifying only the CA.
- Mapping client-asserted attributes without verifying provenance.
- Failing to bind tenant or namespace in lookup keys.
- Using expired or reassigned identities.

## 8. Testing Untrusted or Out-of-Scope CAs

A validly signed certificate must still be rejected if the path fails to terminate at a configured trust anchor or the issuing CA is not authorized for the subject type, namespace, or purpose under consideration.

### Distinguishing Two Scenarios

1. **Untrusted CA:** no valid path to a trust anchor accepted by the verifier.
2. **Trusted CA unauthorized for context:** the path may be valid, but policy restricts that CA to issuing only for a specific certificate group, tenant, or purpose.

These two scenarios require separate test cases. Testing only a CA completely absent from the trust store does not prove issuance constraints are enforced.

### Case A: Certificate from Untrusted Root CA

**Preparation:** create an independent test CA absent from the verifier's trust store. Use it to issue a certificate with valid lifetime, identity, and purpose.

**Execution:** submit the certificate through the same authentication flow as the control case.

**Expected Result:** rejected because no path could be built to an accepted trust anchor.

### Case B: Unauthorized Intermediate CA

Create a chain with a trusted root CA, but an intermediate CA unauthorized by policy—e.g., an intermediate CA restricted to issuing for a different namespace. Verify the receiver enforces the constraint and rejects.

### Case C: CAs with Same Name but Different Keys

Create two test CAs with identical Subject DNs but different key pairs. Configure only one CA as a trust anchor. Certificates signed by the other CA must be rejected. This proves the system does not identify CAs purely by display name.

### Case D: Disallowed Alternate Path

If the PKI uses cross-signing or multiple paths, create a scenario with multiple candidate paths where only one path is allowed. Verify the system selects or accepts only the policy-compliant path, rather than switching to another CA just because a signature chain can be constructed.

### Case E: Partner CA Removed from Trust Store

After removing a CA from the test trust configuration, verify new connections using certificates dependent on that CA are rejected. Check path caches and distributed configurations to ensure the change has taken effect.

### Expected Results

The certificate is rejected at the path-building or CA-policy layer. Logs must identify the relevant CA/path. If a CA is trusted yet unauthorized for the namespace or profile, logs should distinguish that policy failure from inability to find a trust anchor.

## 9. Testing Wrong-Purpose Certificates

A certificate issued for one purpose must not be used for another merely because its key and signature are valid. Key Usage (KU), Extended Key Usage (EKU), Certificate Policies, and issuance profiles constrain usage.

### Key Usage and Extended Key Usage

- **Key Usage** restricts cryptographic operations the certificate's key is permitted to support, per X.509 semantics.
- **Extended Key Usage** specifies additional purposes, such as server authentication or client authentication.
- **Certificate Policies** can express issuance policy and assurance level within the PKI.
- **Profile** combines fields, verification workflows, and operational requirements for a subject type.

Verifiers must apply rules appropriate to the protocol and profile. Do not assume a specific EKU is always mandatory or always sufficient across all applications; verify applicable standards and policies.

### Case A: Server-Authentication-Only Certificate Used as Client

Create a certificate with valid trust chain, lifetime, status, and identity, but whose EKU allows only server authentication. Use that certificate in a client role when policy requires client authentication.

**Expected Result:** rejected because EKU or profile is unsuitable for the client role.

### Case B: Client-Authentication-Only Certificate Used as Server

Create the inverse sample: a certificate suitable only for client authentication presented during server authentication.

**Expected Result:** rejected when profile or policy requires server authentication.

### Case C: Unsuitable Key Usage

Create a certificate whose KU forbids the required operation per profile—for instance, missing `digitalSignature` when the authentication flow requires signing with that key. Verify the system does not ignore KU merely because EKU or CA signature is valid.

For CA certificates, separately test constraints like `keyCertSign` and Basic Constraints. Never use a subject certificate as a CA or vice versa merely because it is signed by a trusted source.

### Case D: Unaccepted Profile or Certificate Policy

Create a certificate with a valid path containing a policy OID or profile attribute outside the set accepted by the service. Expected result is rejection under profile policy if policy requires that restriction.

### Case E: CA Certificate Used as Subject Certificate

Create a CA certificate whose Basic Constraints permit certificate signing, then attempt to use it directly as a user or server identity. The system must enforce proper profile and purpose; never accept solely because the CA chain is valid.

## 10. Testing Combined Failures

After testing each condition independently, test selected combinations to confirm the system has no bypass around a mandatory check. However, combined cases do not replace single-condition cases because rejection causes can mask one another.

Examples:

| Case | Combined Failures | What to Verify |
|---|---|---|
| COMBO-01 | Expired and wrong identity | System still rejects; logs may record multiple errors or prioritized error by design |
| COMBO-02 | Revoked and wrong CA | Reject certificate; do not confuse CA trust failure with revocation status |
| COMBO-03 | Right CA but wrong EKU and wrong SAN | Neither purpose nor identity check is bypassed |
| COMBO-04 | Unauthorized intermediate CA and unavailable OCSP | Both CA policy and unverifiable status do not cause unintended acceptance |
| COMBO-05 | Valid certificate but disabled principal | Rejected by subject status or access policy |

If the system surfaces only one error externally, save internal logs to understand check ordering. The goal is not forcing every system to report all errors in a single public message; the goal is proving no invalid certificate gets accepted.

## 11. Comprehensive Test Matrix

The following matrix can serve as a baseline suite for a certificate authentication service. Adapt to actual protocols, profiles, and requirements.

| ID | Change vs. Valid Certificate | Expected Result | Primary Evidence |
|---|---|---|---|
| POS-01 | No change | Authentication accepted; permissions evaluated separately | Valid chain, validity, status, identity, and profile |
| TIME-01 | `notAfter` in the past | Rejected as expired | Current time and `notAfter` |
| TIME-02 | `notBefore` in the future | Rejected as not yet valid | Current time and `notBefore` |
| TIME-03 | Clock skew outside tolerance | Behavior matches time policy | Time source and offset |
| REV-01 | Serial in right CA's CRL | Rejected as revoked | CRL, issuer, serial, and CRL signature |
| REV-02 | OCSP returns revoked for right CertID | Rejected as revoked | CertID, responder, signature, and response timestamp |
| REV-03 | Stale CRL/OCSP | Handled per stale policy | `thisUpdate`, `nextUpdate`, or equivalent timestamps |
| REV-04 | Status source unavailable | Configured fail policy/cache/exception | Query error and policy decision |
| ID-01 | DNS SAN mismatches target name | Rejected as hostname mismatch | Target name and DNS SAN |
| ID-02 | IP SAN mismatches target address | Rejected as identity mismatch | Target address and IP SAN |
| ID-03 | URI or unmapped principal | Rejected or pending enrollment | Namespace and registry outcome |
| ID-04 | Valid name but wrong tenant | Rejected as out of scope | Requested tenant and verified tenant |
| CA-01 | Untrusted Root CA | Path rejected | Chain and trust store |
| CA-02 | Unauthorized intermediate | Rejected per CA constraints | Path and CA policy |
| CA-03 | CA with same DN but different key | Untrusted CA rejected | CA fingerprint/key and trust anchor |
| CA-04 | CA removed from trust store | New connections rejected | Post-change trust configuration |
| USE-01 | `serverAuth`-only used as client | Rejected as wrong purpose | EKU and requested role |
| USE-02 | `clientAuth`-only used as server | Rejected as wrong purpose | EKU and requested role |
| USE-03 | KU fails profile requirements | Rejected as wrong Key Usage | KU and operation requirement |
| USE-04 | Certificate Policy/profile disallowed | Rejected per policy | Policy OID/profile and service config |
| AUTH-01 | Invalid private key proof | Authentication rejected | Signature/proof-of-possession failure |
| AUTHZ-01 | Valid certificate and identity but lacks permission | Action rejected | Principal, resource, action, and policy |

### Coverage Criteria

- Each failure group has at least one independent case.
- A valid certificate serves as control for the same flow.
- Both `notBefore` and `notAfter` are tested.
- CRL, OCSP, stale data, and unknown status are tested if supported.
- SANs are tested for every identifier type used.
- Both untrusted CAs and trusted-but-out-of-scope CAs are tested.
- Both KU and EKU are tested against actual profiles.
- Authentication-succeeds / authorization-fails case is included.

## 12. Procedure for Running a Test Case

To keep results repeatable, every case should follow a consistent procedure.

1. **Read requirement:** identify the security condition to prove and applicable policy.
2. **Select sample:** pick a test certificate differing in exactly one primary attribute.
3. **Verify inputs:** record fingerprint, issuer, serial, Subject, SAN, KU/EKU, validity, and status.
4. **Confirm environment:** check trust store, time source, CRL/OCSP, cache, and connection target.
5. **Run control case:** confirm the valid sample works in the same environment.
6. **Execute negative case:** send the invalid sample through the exact authentication flow under test.
7. **Observe outcome:** record protocol response, session status, and permitted or blocked actions.
8. **Inspect logs:** identify rejection layer, involved certificate, and applied policy.
9. **Compare against expectations:** grade PASS/FAIL based on both outcome and reason.
10. **Restore:** delete temporary test data, refresh caches if needed, and verify environment returns to baseline.
11. **Archive evidence:** save relevant configuration, timestamps, sanitized logs, and conclusions.

Do not make multiple configuration changes simultaneously. If a case requires changing a trust store or revocation source, record before/after configuration and alter only the test domain.

## 13. Evaluating Results: Right Rejection vs. Wrong Rejection

A failed connection does not automatically mean certificate controls worked. A handshake may fail due to network errors, incompatible algorithms, protocol misconfiguration, unreadable private keys, or an unavailable server.

### When Does a Test Case PASS?

A negative test case PASSes when:

- The certificate is rejected before being used to grant access.
- The rejection reason matches the condition under test.
- No session or token with unintended permissions is created.
- Internal logs accurately identify the certificate and check layer.
- The control case still succeeds in the same environment.

### When Does a Test Case FAIL?

- An invalid certificate is accepted.
- The system merely warns while still granting access when policy requires rejection.
- A revoked certificate remains accepted due to cache stale beyond limits.
- A wrong identity maps to a different principal.
- A wrong-purpose certificate is accepted in an unsuitable role.
- Cause cannot be determined because logs are missing or inaccurate.
- The system rejects every certificate, including the valid control, failing to prove specific checks.

### When Is the Result BLOCKED or INCONCLUSIVE?

If the test environment cannot reach the responder, lacks an intermediate CA, has an untrustworthy clock, or cannot collect logs, do not mark PASS. Mark the case BLOCKED/INCONCLUSIVE, record missing preconditions, and re-run once the environment is ready.

## 14. Logs and Evidence to Collect

Evidence must suffice for someone else to understand which sample was tested, how the verifier evaluated it, and the final outcome.

### Certificate Details

- Certificate fingerprint.
- Issuer or issuing CA identifier.
- Serial number within the CA scope.
- Subject and relevant SANs.
- `notBefore` and `notAfter`.
- Key Usage, Extended Key Usage, and Certificate Policies if present.
- Path building result and selected trust anchor.

### Status Details

- Queried CRL/OCSP source.
- Checked issuer and CertID/serial.
- Returned status: good, revoked, unknown, or query error.
- Generation/update timestamp and freshness limits.
- CRL/OCSP and responder signature verification outcome.
- Cache details if status data came from cache.

### Session and Policy Details

- Test case ID and request/session ID.
- Certificate role under test: server, client, user, device, or workload.
- Target identity and matching outcome.
- Requested purpose and applied profile.
- Proof-of-possession outcome if applicable.
- Final decision and rejection reason code.
- Whether a session, token, or access grant was created.
- Configuration and policy versions at run time.

Do not record private keys, session secrets, access tokens, or unnecessary personal data in reports. If sharing certificates or logs, sanitize sensitive data and follow environment access controls.

## 15. Common Pitfalls in Test Suite Design

| Pitfall | Why It Is Unreliable | Improvement |
|---|---|---|
| Negative cases only, no valid control | Cannot tell if the system has a baseline failure | Add control case using the same flow |
| One certificate with multiple faults | Cannot tell which check caused rejection | Isolate single-condition cases first |
| Using CRL from a different CA | Fails to test proper revocation scope | Bind CRL to the exact issuing CA |
| Checking serial number only | Could confuse certificates from different CAs | Record and verify Issuer/CA alongside serial |
| Ignoring timestamps | Expiration or not-yet-valid results untrustworthy | Record verifier clock and certificate timestamps |
| Checking only Subject CN | Ignores SAN or required identifier type | Match by profile and SAN type |
| Ignoring purpose | Wrong-role certificates may still be accepted | Create dedicated KU/EKU test cases |
| Testing only untrusted CAs | Misses trusted CAs used out of scope | Add unauthorized intermediate/namespace/profile cases |
| Looking only at client-side message | Could confuse network errors with cert errors | Cross-check verifier logs |
| Not checking sessions after rejection | Tokens or permissions might still be minted elsewhere | Verify entire access outcome |
| Not refreshing caches | Results fail to reflect updated status | Control caches and record data age |
| Marking PASS just because connection failed | Failure may be unrelated to tested condition | Confirm exact cause and control case |

## 16. Comprehensive Practical Example

A test service authenticates clients using X.509 certificates. The service requires certificates issued by an approved partner CA, within validity, unrevoked, containing the workload identifier in a URI SAN, and having client authentication purpose per profile.

### Preparation

Create one valid sample `CLIENT-BASE` and test variants, each changing only one condition:

| Sample | Modification |
|---|---|
| CLIENT-BASE | All conditions valid |
| CLIENT-EXPIRED | `notAfter` in the past |
| CLIENT-REVOKED | Serial placed in issuing CA's CRL/OCSP revoked list |
| CLIENT-WRONG-ID | URI SAN belongs to another workload |
| CLIENT-UNTRUSTED-CA | Signed by CA outside trust store |
| CLIENT-WRONG-EKU | EKU does not allow client authentication |

### Execution and Evaluation

1. Send `CLIENT-BASE`; confirm certificate is verified and mapped to the right test principal.
2. Send `CLIENT-EXPIRED`; confirm rejected due to validity period.
3. Send `CLIENT-REVOKED`; confirm the right CA's status source returns revoked and service rejects.
4. Send `CLIENT-WRONG-ID`; confirm chain remains valid but identity mapping fails.
5. Send `CLIENT-UNTRUSTED-CA`; confirm path cannot be built to an allowed trust anchor.
6. Send `CLIENT-WRONG-EKU`; confirm certificate is unsuitable for client purpose.
7. After each case, verify no unintended session or permission was created.
8. Save logs and restore test data.

### Sample Results Table

| Sample | Expected Result | Observed Result | Evaluation |
|---|---|---|---|
| CLIENT-BASE | Authentication accepted | Record actual result | PASS if principal and permissions match |
| CLIENT-EXPIRED | Rejected as expired | Record actual code/log | PASS if rejected at validity layer |
| CLIENT-REVOKED | Rejected as revoked | Record CRL/OCSP and log | PASS if right serial/CA |
| CLIENT-WRONG-ID | Rejected as wrong identity | Record SAN and target | PASS if no mis-mapping |
| CLIENT-UNTRUSTED-CA | Rejected for CA | Record path and trust anchor | PASS if right trust error |
| CLIENT-WRONG-EKU | Rejected as wrong purpose | Record KU/EKU and profile | PASS if right purpose error |

This table is a result recording template, not executed results. Testers must fill in observed data from the actual environment.

## 17. Testing by Protocol and Role

General principles must be applied accurately to each certificate's role in each protocol.

### Server Authentication

When a client verifies a server, wrong-identity cases must alter the target name while preserving valid CA, validity, status, and EKU. Expected result is the client rejecting a server whose certificate does not represent the target name. A trusted CA never replaces hostname or server identity verification.

### Client Authentication

When a server verifies a client, wrong-identity cases must use a SAN or principal not mapped to an authorized client. Expected result is the server rejecting before granting permissions. Check account status as well if required by policy.

### Peer or Device Authentication

In VPNs, network access, or device protocols, peer/device identifiers must be verified per profile. A certificate might be valid yet belong to an unregistered device, wrong tenant, or unauthorized group. The system must reject or restrict permissions per policy.

### SSH Certificates

When testing SSH certificates in their native format, verify principals, validity, host/user CA, and constraints according to the deployed SSH mechanism. Do not mechanically apply X.509 SAN, EKU, CRL, or OCSP fields to SSH certificates. The lesson's principle stays the same: verify exact identity, issuer, validity, status, and purpose within the protocol's format.

## 18. Test Suite Acceptance Criteria

A test suite can be considered baseline-complete when it satisfies these criteria:

1. Documentation states the objective, scope, and certificate profile under test.
2. A valid sample serves as a positive control.
3. Independent cases exist for expired and not-yet-valid certificates.
4. Independent cases exist for revoked, stale, and unverifiable status if supported.
5. Wrong-identity cases cover every identifier type actually used.
6. Cases cover untrusted CAs and CAs unauthorized for the scope.
7. Cases cover wrong Key Usage, Extended Key Usage, or profile.
8. Each case defines a clear expected result and PASS/FAIL criteria.
9. Logs distinguish the rejection layer and involved certificate.
10. No session, token, or access permission is created when a certificate is rejected.
11. Combined tests run after single-condition cases pass.
12. Cleanup procedures and secure evidence storage exist.

If logs are missing or status sources cannot be controlled, document the limitation rather than claiming full verification. Test results reflect configuration and time of execution; changes to trust stores, CAs, profiles, policies, or protocols may require re-running.

## 19. Key Takeaways

Certificate rejection testing must prove every mandatory condition is enforced independently. Expired or not-yet-valid certificates must be rejected by timestamp checks; revoked certificates must be rejected according to the exact issuing CA's status; `unknown` status or unavailable sources must be handled under explicit policies. Certificates with mismatched identities must be rejected despite valid CA signatures. Certificates from untrusted or out-of-scope CAs must be rejected. Certificates with wrong Key Usage, Extended Key Usage, or profile must not be accepted for mismatched purposes.

A trustworthy test suite has a valid control case, changes one primary condition per negative case, checks the exact rejection reason, and confirms no unintended sessions or permissions exist. Save fingerprint, issuer, serial, validity, SAN, KU/EKU, revocation data, trust path, timestamps, and relevant logs. When testing by protocol, apply that protocol's certificate format and identity rules.

A failed connection is only an initial indicator. Mark PASS only when evidence proves the system rejected at the right layer, for the right certificate, and under the right policy. This approach uncovers verification flaws, avoids mistaking environment errors for security controls, and builds a reproducible audit foundation.
