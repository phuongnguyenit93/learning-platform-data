# Testing Wrong SAN, Wrong EKU, Expired, and Not-Yet-Valid Certificates

Negative testing verifies that a system rejects a certificate when a mandatory security condition is not met. For certificate-based authentication, critical cases include mismatched Subject Alternative Name (SAN) identities, unsuitable Extended Key Usage (EKU), expired certificates, or verification times prior to `notBefore`. These tests catch overly permissive verification settings, such as verifying signatures while skipping identity or intended purpose checks.

A good test case must construct a certificate that chains up to a trusted test CA, then intentionally invalidate only the specific attribute under test. If the certificate simultaneously carries a bad signature, missing intermediate, or revocation, failure does not prove the system checked SAN, EKU, or validity. Therefore, maintain a valid control case, control verification time, hold other conditions constant, and confirm the specific rejection reason.

This lesson explains how to design and evaluate certificate tests at a general security level, independent of programming language and deployment platform.

## 1. Objectives of Negative Testing

Certificate verification has multiple layers. A system may successfully verify signatures and CA chains yet must still reject the certificate because it represents the wrong server, wrong user, wrong device, or wrong purpose.

Check categories to distinguish:

| Category | Question | Example to Reject |
| --- | --- | --- |
| Trust path | Does the certificate chain to an accepted trust anchor? | Untrusted CA or invalid signature. |
| Identity | Does the SAN represent the exact peer expected by the verifier? | Client connects to `api.example.org`, but certificate only carries SAN for `admin.example.org`. |
| Intended purpose | Do EKU and Key Usage permit the role being executed? | A `serverAuth`-only certificate used as a client certificate. |
| Validity period | Does verification time fall within the validity window of every certificate in the path? | Certificate is expired or before `notBefore`. |
| Status | Is the certificate revoked or status indeterminable per policy? | OCSP confirms `revoked`. |

In this lesson, the focus is on SAN, EKU, and validity periods. Path and status checks must still be kept stable across test cases so they do not confound results.

### 1.1. Distinguishing Path Validation from Purpose-Specific Verification

Path validation verifies the chain from the target certificate to a trust anchor, including signatures, validity periods, and CA constraints. Afterward, the application must still verify whether the certificate suits the expected purpose and identity.

For instance, a certificate can chain to a trusted CA with valid signatures, yet its SAN mismatches the hostname. In that case, path validation may pass while server identity verification fails. Do not lump all errors into "certificate invalid" in a test suite if the goal is proving each condition is enforced.

## 2. Test Suite Design Principles

For meaningful results, start from a valid control certificate and produce variants that break only one condition each.

### 2.1. Hold Other Conditions Constant

For each test, strive to keep unchanged:

- Issuing CA and trust anchor.
- Signatures, certificate structure, and intermediate path.
- Algorithms, key types, and key strength.
- Validity period, unless validity itself is the variable under test.
- Revocation status.
- Reference identity, unless testing SAN.
- Verifier's TLS config and policy.

For example, to test EKU, use a certificate signed by a trusted test CA, with matching SAN, active validity, and unrevoked status; change only the EKU so it omits the purpose under test. If the certificate is also expired, the system might reject on validity before evaluating EKU.

### 2.2. Keep a Positive Control Case

Each test group needs at least one valid certificate for the exact role. The positive control confirms test config, trust store, clock, and basic connectivity work.

If all cases fail, you cannot conclude the system rejected properly. The test CA might be untrusted, an intermediate missing, the target hostname misconfigured, or the test clock inaccurate.

### 2.3. Create Controlled Test Certificates

Use CAs and identities dedicated to the test environment. Negative certificates must be validly signed by the test CA so the test isolates the intended attribute. Never directly edit bytes of a signed certificate to alter SAN, EKU, or validity: modifying contents breaks the signature and triggers a different failure.

Each test certificate should record an ID, purpose, creation date, issuing CA, and the intentionally invalid attribute. Test private keys must be protected and never used as production identities.

### 2.4. Define Expected Results Ahead of Execution

Before running, document:

1. Condition under test.
2. Other conditions that must remain valid.
3. Expected outcome: accept or reject.
4. Expected rejection reason.
5. Evidence to collect to confirm the outcome.

Never alter policies after seeing unexpected outcomes just to make a test "pass". If a system accepts a certificate that should be rejected, that is a finding to record and remediate.

## 3. Testing SAN Mismatch

Subject Alternative Name is the extension carrying the identifiers a certificate represents. In TLS, the verifier must match the reference identity against the matching SAN type. Do not assume Subject Common Name (CN) can substitute for SAN in all scenarios.

### 3.1. Testing DNS SAN

Suppose a client connects to `api.example.org`. A valid server certificate requires a DNS SAN matching that name under protocol and policy matching rules.

Test cases:

| Reference Identity | DNS SAN in Certificate | Expected Result |
| --- | --- | --- |
| `api.example.org` | `api.example.org` | Accept if all other checks pass. |
| `api.example.org` | `admin.example.org` | Reject due to name mismatch. |
| `api.example.org` | `api.other.example` | Reject due to different domain. |
| `api.example.org` | CN `api.example.org` only, no DNS SAN | Handle per applicable policy and standard; must not silently fall back to CN if policy requires SAN. |
| `api.example.org` | No matching SAN | Reject. |

Testing must confirm the system uses the exact hostname the client intends to connect to as the reference identity. If the system connects via IP address yet verifies against a logical hostname, document that hostname in configuration and test consistently.

### 3.2. Testing DNS Wildcards

Wildcard SANs can cover a defined scope of names, but must not be interpreted more broadly than standard rules or policy. In standard TLS matching, a wildcard appears in the leftmost label and represents exactly one DNS label.

Test examples:

| DNS SAN | Reference Identity | Expected Result |
| --- | --- | --- |
| `*.example.org` | `api.example.org` | May match per supported wildcard rules. |
| `*.example.org` | `a.b.example.org` | Does not match if wildcard represents a single label. |
| `*.example.org` | `example.org` | Does not match. |
| `api*.example.org` | `api.example.org` | Should not be accepted if policy allows full-label wildcards only. |
| `*.example.org` | `api.other.org` | Does not match. |

Never write loose custom wildcard rules such as string suffix matching. Check DNS label boundaries, normalize names per applicable rules, and bound wildcards strictly to scope.

### 3.3. Testing IP SAN

When connecting to an IP address and verifying by IP, the certificate must carry an `iPAddress` SAN with the matching address value. A text string resembling an IP address inside a DNS SAN is not equivalent to an IP SAN.

| Reference Identity | SAN | Expected Result |
| --- | --- | --- |
| `192.0.2.10` | IP SAN `192.0.2.10` | Accept if other checks pass. |
| `192.0.2.10` | IP SAN `192.0.2.11` | Reject. |
| `192.0.2.10` | DNS SAN `192.0.2.10` | Reject when verifying IP identity. |
| `192.0.2.10` | No IP SAN | Reject. |

Include test cases for both IPv4 and IPv6 addresses if supported. Address comparison must rely on canonical address representation, not arbitrary strings.

### 3.4. Testing URI SAN and Client Identifiers

In some systems, URI SANs represent workloads, devices, or principals. Verifiers must match according to application identity rules, covering scheme, trust domain, path, and meaningful components.

For example, if the expected principal is `spiffe://org-a.example/services/payments`, a certificate carrying URI SAN `spiffe://org-b.example/services/payments` must never map to the same principal simply because paths match. Test wrong trust domain, wrong namespace, wrong service name, and malformed URIs.

Never normalize URIs by lowercasing or stripping components arbitrarily. Comparison rules must follow identifier type and published profiles.

### 3.5. Testing Multiple SANs

A certificate can hold multiple SANs. The system must define acceptance rules clearly: whether any matching SAN suffices or a specific primary identifier is required per profile. Never accidentally pick the first SAN or merge multiple identities into broader permissions.

Test cases should include:

- One matching SAN alongside another unrelated SAN.
- No matching SANs.
- Multiple SANs belonging to different tenants or namespaces.
- Duplicate or profile-invalid SANs.
- Syntactically valid SAN lacking a matching principal record.

Outcomes must obey defined mapping policy, independent of SAN ordering inside the certificate.

## 4. Testing Wrong-Purpose EKU

Extended Key Usage restricts the purposes for which a certificate may be used. The EKU extension may hold one or more object identifiers (OIDs) indicating purposes, such as:

| Purpose | OID |
| --- | --- |
| TLS Web Server Authentication (`serverAuth`) | `1.3.6.1.5.5.7.3.1` |
| TLS Web Client Authentication (`clientAuth`) | `1.3.6.1.5.5.7.3.2` |

When EKU is present, the verifier must check whether the requested purpose is permitted by the extension per applicable standard and profile. A `serverAuth`-only certificate must not serve as a client certificate when policy requires `clientAuth`, and vice versa.

### 4.1. Basic EKU Matrix

| Role Under Verification | EKU in Certificate | Expected Result per Matching Profile |
| --- | --- | --- |
| TLS server | `serverAuth` only | Accept if other conditions pass. |
| TLS server | `clientAuth` only | Reject due to wrong purpose. |
| TLS client | `clientAuth` only | Accept if other conditions pass. |
| TLS client | `serverAuth` only | Reject due to wrong purpose. |
| TLS server | EKU includes `serverAuth` and other allowed purpose | Accept if profile permits those purposes. |
| TLS client | EKU includes `clientAuth` and other allowed purpose | Accept if profile permits those purposes. |

### 4.2. Absent EKU

Do not assume every certificate lacking an EKU is automatically valid or automatically invalid. The meaning of an absent extension depends on PKI rules, applicable standards, and the organization's certificate profile.

If the profile mandates a specific EKU, create a test case omitting EKU and expect rejection. If the profile permits missing EKU under defined rules, test that exact behavior. What matters is an explicit, consistent policy between issuing CA and verifier.

### 4.3. Any Extended Key Usage

The `anyExtendedKeyUsage` OID must not be interpreted as bypassing every restriction in every application. Handling depends on standard, profile, and verifier policy. If an organization mandates specialized EKUs, test a certificate carrying only `anyExtendedKeyUsage` to confirm the system enforces specialized requirements.

### 4.4. Distinguishing EKU and Key Usage

EKU states application purposes; Key Usage (KU) states permitted key operations. Both extensions complement one another and must be evaluated together when present or mandated by profile.

For example, signature-based TLS authentication typically requires an appropriate signing operation such as `digitalSignature`. A certificate with EKU `clientAuth` whose KU forbids the required operation can still be rejected. Legacy key exchange types or other profiles may have different KU requirements; never apply one generic KU set to every certificate type.

Test cases should isolate:

- Right EKU, wrong KU.
- Wrong EKU, right KU.
- Both EKU and KU right.
- Missing EKU or KU when explicitly required by profile.

## 5. Testing Expired Certificates

The `notAfter` field defines when a certificate's validity ends. If verification time exceeds this bound, the certificate is no longer valid under applicable time rules.

To test, create a test certificate with `notAfter` in the past relative to verification time. Keep SAN, EKU, signature, and path valid so the system must reject due to expiration.

### 5.1. Cases to Test

| Case | Verification Time | Expected Result |
| --- | --- | --- |
| Active certificate | Between `notBefore` and `notAfter` | Accept if other checks pass. |
| Newly expired certificate | After `notAfter` | Reject. |
| Long-expired certificate | Far past `notAfter` | Reject. |
| Valid leaf but expired intermediate | Intermediate outside validity | Reject path per verification rules. |
| Expired leaf but valid CA | Leaf outside validity | Reject. |

Do not check only the leaf. Every certificate in the path must be evaluated against verification time and applicable rules. An expired intermediate can break many leaf certificates simultaneously.

### 5.2. Boundary Time Testing

To uncover time-handling bugs, include cases at and around the `notAfter` boundary:

- Immediately before the boundary.
- Exactly at the representable boundary.
- Immediately after the boundary.

Outcomes must align with certificate format time rules, timestamp precision, and published policy. Never add arbitrary grace periods after certificate expiration.

## 6. Testing Not-Yet-Valid Certificates

The `notBefore` field defines when validity begins. If verification time precedes `notBefore`, the certificate is not yet valid and must be handled per verification rules.

Test cases:

| Case | Verification Time | Expected Result |
| --- | --- | --- |
| Certificate has reached validity | Within validity interval | Accept if other checks pass. |
| Before `notBefore` | Prior to `notBefore` | Reject. |
| Seconds before `notBefore` | Immediately prior to boundary | Reject per time rules. |
| Valid leaf but not-yet-valid intermediate | Intermediate before `notBefore` | Reject path. |
| Valid intermediate but not-yet-valid leaf | Leaf before `notBefore` | Reject. |

### 6.1. System Clocks and Clock Skew

Clock skew can cause valid certificates to appear not yet valid or expired. Systems must synchronize time from trustworthy sources and monitor drift.

If policy permits a clock skew tolerance, that limit must be defined, documented, and tested. Never widen tolerance merely to keep connections working. Testing must distinguish clock errors from genuine certificate errors.

### 6.2. Using Controlled Test Verification Times

To test not-yet-valid or expired certificates, use a test environment with controllable verification time as supported by the verifier component. Avoid altering the system clock on shared machines or production systems, as that can disrupt authentication, logs, tokens, transactions, and other services.

Document the evaluation timestamp, timezone, precision, and time source used. If a test harness accepts a validation time parameter, confirm all verification steps use that same timestamp.

## 7. Combined Test Matrix

After testing each condition individually, run combined tests to verify ordering and error reporting. However, combined cases never replace isolated cases.

| ID | SAN | EKU | Validity | Expected Result |
| --- | --- | --- | --- | --- |
| T01 | Right | Right | Active | Accept (positive control). |
| T02 | Wrong | Right | Active | Reject due to SAN. |
| T03 | Right | Wrong | Active | Reject due to EKU. |
| T04 | Right | Right | Expired | Reject due to `notAfter`. |
| T05 | Right | Right | Not yet valid | Reject due to `notBefore`. |
| T06 | Wrong | Wrong | Active | Reject; record precedence/first-error rule consistently. |
| T07 | Wrong | Right | Expired | Reject; do not substitute for T02 or T04. |
| T08 | Right | Wrong | Not yet valid | Reject; do not substitute for T03 or T05. |
| T09 | Multiple SANs, none matching | Right | Active | Reject due to identity mismatch. |
| T10 | Right | Absent EKU | Active | Per pre-defined profile. |
| T11 | Right | Right | Valid leaf, expired intermediate | Reject path. |
| T12 | Right | Right | Active, but verifier clock wrong | Outcome must reflect actual verification time; detect clock error. |

When multiple faults occur simultaneously, a library may report the first error encountered in processing order. The test suite should check that the certificate is rejected, while relying only on isolated cases to assert a specific check ran and emitted its exact error.

## 8. Designing Fixture Sets and Test Case Records

Every certificate fixture should have a descriptive record, not just a certificate file. Records help operations know which variant is tested and why.

Information to record:

| Field | Contents |
| --- | --- |
| Test ID | Unique test case identifier. |
| Certificate fingerprint | Test certificate fingerprint. |
| Issuer / test CA | Issuing test CA. |
| Intended role | TLS server, TLS client, or other role. |
| Reference identity | Expected hostname, IP, or principal. |
| SAN profile | Included SANs and SAN types. |
| EKU / KU | Permitted purposes and key operations. |
| Validity | `notBefore`, `notAfter`, and verification timestamp. |
| Other conditions | Chain, revocation, and algorithms must be valid. |
| Expected result | Accept or reject. |
| Expected reason | SAN mismatch, EKU mismatch, expired, or not yet valid. |
| Observed result | Actual outcome and error code. |

Never store private keys or unlock secrets in test records. Reference only controlled test storage locations if cases must be regenerated.

## 9. Evidence to Collect During Test Execution

Test results should be explainable and reproducible. Depending on the environment, collect:

- Test ID and certificate fingerprint.
- Role under verification and reference identity.
- Path validation outcome and selected trust anchor.
- Matched SANs and SAN types.
- Evaluated EKU/KU.
- Verification timestamp, `notBefore`, `notAfter`, and clock source.
- Revocation status and freshness if checked.
- Expected result and actual result.
- Error code, failure stage, and correlation ID.

Do not log private keys, passphrases, session secrets, or sensitive authentication data. Logs must distinguish SAN, EKU, validity, chain, and revocation failures so fixing one flaw does not weaken another check.

## 10. Avoiding Misleading Test Results

Several test suite design flaws commonly produce inaccurate conclusions:

| Flaw | Why It Misleads | Fix |
| --- | --- | --- |
| Wrong-SAN certificate that is also expired | System may reject for expiration before checking SAN. | Build dedicated case breaking SAN only. |
| Directly editing a signed certificate | Breaks signature, no longer testing intended attribute. | Issue fresh fixture from test CA. |
| Using only certs not chaining to trusted CA | Does not prove EKU or SAN was checked. | Use valid chain and break only one attribute. |
| No positive control | Unknown whether test environment is configured correctly. | Run valid certificate beforehand or alongside. |
| Checking only text error strings | Messages vary across libraries and versions. | Check structured reason codes, stage, and results. |
| Using CN instead of SAN in DNS cases | Fails to test desired SAN behavior. | Issue cert with explicit SAN and separate CN if needed. |
| Using DNS SAN holding an IP to test IP identity | Wrong GeneralName type misses target check. | Use `iPAddress` SAN for IP tests. |
| Assuming absent EKU is always rejected | Ignores profile and applicable rules. | Define EKU requirement before setting expected result. |
| Altering shared system clocks | Impacts systems outside test scope. | Use controlled validation time in an isolated environment. |
| Testing leaf only, skipping intermediates | Misses validity bugs on intermediate CAs. | Test validity at every link in the chain. |
| Not restoring configuration post-test | Leaves stray trust anchors, policies, or clocks behind. | Use isolated fixtures and tested cleanup steps. |

## 11. Procedure for Running a Test Cycle

A procedure applicable to each SAN, EKU, or validity group:

1. Define authentication purpose: server or client, plus reference identity.
2. Confirm test CA and trust store are configured accurately.
3. Generate or select a positive control with valid SAN, EKU/KU, and validity.
4. Confirm positive control is accepted.
5. Create a negative fixture invalidating only the attribute under test.
6. Hold other conditions constant and record fixture metadata.
7. Execute through the exact authentication path used in operations.
8. Confirm the system rejects and logs the right cause category.
9. Verify no fallback skips verification or continues the session.
10. Repeat for required variants and time boundaries.
11. Restore test configuration and confirm zero unintended changes remain.
12. Archive results, evidence, and findings needing remediation.

If a negative case is accepted, treat it as a security control failure. Identify the verifying component, active config, trust store, reference identity, and policy version before fixing. Never remediate by dumping all CAs into trust stores or disabling SAN/EKU/validity checks.

## 12. Example Test Suite for a TLS Service

Suppose a service has hostname `payments.example.org` and requires a server certificate. The test CA is installed in the test client's trust store. Fixtures include:

| Fixture | SAN | EKU | Validity | Expected |
| --- | --- | --- | --- | --- |
| `server-valid` | DNS `payments.example.org` | `serverAuth` | Active | Accept |
| `server-wrong-name` | DNS `admin.example.org` | `serverAuth` | Active | Reject: identity mismatch |
| `server-client-eku` | DNS `payments.example.org` | `clientAuth` only | Active | Reject: purpose mismatch |
| `server-expired` | DNS `payments.example.org` | `serverAuth` | `notAfter` in past | Reject: expired |
| `server-future` | DNS `payments.example.org` | `serverAuth` | `notBefore` in future | Reject: not yet valid |

Each fixture is signed by the test CA and has a valid path. When running, the test client uses the same reference hostname, trust store, and TLS configuration. Thus, differences in outcome stem primarily from the intentionally altered attribute.

For client authentication, build an analogous set changing the expected role to `clientAuth`, the reference identity to the client's principal or URI SAN, and configuring the server to require a client certificate. Never infer from server certificate test results that client certificate validation also works properly.

## 13. Evaluating Result Quality

A test group is considered high quality when:

- Positive controls exist for each authentication role.
- Each case isolates one primary attribute.
- Test certificates carry valid signatures and trusted chains, unless testing chain failures.
- Reference identity is explicitly recorded and invariant across cases in the group.
- EKU/KU are evaluated against explicit profiles.
- Verification time and clock source are reproducible.
- Both leaf and intermediates are checked.
- Results carry reason codes or sufficient evidence to distinguish causes.
- Boundary and combined cases are tested.
- Production environments or production secrets are never used for negative fixtures.
- Cleanup workflows exist for test CAs, certificates, keys, and configs.

Do not evaluate solely by connection pass rate. For negative tests, accurate rejection is a security control pass; accepting an invalid certificate is a failed finding requiring remediation.

## 14. Final Checklist

Before concluding the system has thoroughly tested SAN, EKU, and validity periods, confirm:

1. Valid positive controls exist for each supported server/client role.
2. DNS SAN is tested with reference hostnames and accurate wildcard rules.
3. IP identity is tested with IP SANs, never confused with DNS SANs.
4. URI SANs and workload identifiers match per namespace and profile.
5. Multiple SANs, mismatched SANs, and ambiguous SANs have clear expected results.
6. `serverAuth` and `clientAuth` EKUs are tested for their exact roles.
7. Absent EKU and `anyExtendedKeyUsage` are evaluated per published profile.
8. KU is tested independently and together with EKU.
9. Expired and not-yet-valid certificates are both rejected.
10. Intermediate validity is tested, not just leaf validity.
11. `notBefore` and `notAfter` boundaries are tested using controlled verification times.
12. Clocks are synchronized; clock skew tolerance, if any, is specified and tested.
13. Negative cases invalidate only one attribute to confirm the exact check.
14. Test certificates are validly signed by a test CA; never byte-edit signed certs.
15. Logs distinguish SAN, EKU, validity, and other chain/revocation errors.
16. Zero fallbacks disable verification or accept certificates on error.
17. Test fixtures, keys, and test CAs are governed, revoked, and cleaned up after use.

Testing SAN, EKU, expired, and not-yet-valid certificates proves the system does not merely verify signatures, but accurately enforces identity, purpose, and valid usage windows. The reliable method uses a test CA, keeps a positive control, creates single-fault variants, and records rejection reasons. By testing both leaf and intermediates, time boundaries, and distinct SAN types, organizations uncover overly permissive verification configs without weakening live trust stores or production policies.
