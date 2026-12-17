# Testing Revoked Certificates When Revocation Services Are Temporarily Unavailable

A relying party needs to know whether a certificate remains acceptable or has been revoked. This information can come from a Certificate Revocation List (CRL), Online Certificate Status Protocol (OCSP), stapled OCSP responses, or cached status data. In practice, a CA, OCSP responder, CRL distribution server, or network path can become temporarily unreachable. When that happens, the system must decide whether to continue authentication using cached data, reject the connection, or switch to a fallback workflow.

Testing this scenario confirms the system properly handles three distinct states: a certificate confirmed revoked, a certificate with valid status based on sufficiently fresh data, and an indeterminable status because data sources are unavailable or overly stale. Inability to query a revocation service must never be treated as proof that a certificate is good.

This lab uses language-independent PKI concepts and tools. Simulation operations must be executed solely inside organization-controlled test CAs, responders, and relying parties; never disrupt live revocation services or endpoints.

## Objectives and Testing Scope

After this lab, learners can:

- Distinguish `good`, `revoked`, `unknown`, and responder access failures.
- Explain the difference between fresh CRL, stale cached CRL, and expired CRL.
- Inspect `thisUpdate`, `nextUpdate`, `producedAt`, and `revocationTime` timestamps.
- Simulate an unavailable responder in an isolated environment.
- Test behavior with and without cached status data.
- Evaluate fail-open, fail-closed, and data-staleness limit policies.
- Confirm revoked certificates are rejected when valid revocation status is available.
- Measure latency from revocation until relying parties enforce the new status.
- Record test evidence, outcomes, and remediation decisions.

The scope focuses on revocation status verification. Certificates must still pass all other checks including trust chain, names, validity period, Key Usage, Extended Key Usage (EKU), signatures, and application policies. A good revocation status result never substitutes for those checks.

## States to Distinguish

| Status or Event | Meaning | Expected Outcome per Policy |
|---|---|---|
| `good` | Responder does not report the certificate as revoked per current data | May proceed with other verification steps if response is trustworthy and sufficiently fresh |
| `revoked` | Certificate is reported as revoked | Reject certificate per policy; never accept merely because responder later disconnects |
| `unknown` | Responder cannot provide status for the queried certificate | Never interpret as `good`; apply policy for unknown status |
| Responder timeout or unreachable | No status response received | Apply approved fail-open/closed or bounded cache data |
| Fresh CRL containing revoked serial | Verified list records the certificate as revoked | Reject certificate |
| Fresh CRL lacking serial | Current list does not list the certificate | May proceed if CRL is properly scoped and other checks pass; note revocation event may not yet be published |
| CRL past `nextUpdate` | List passed its expected update time | Never treat as fresh data; apply stale-data policy |

Key point: `unknown` differs from network errors; `revoked` differs from stale data; and `good` is meaningful only within the response's scope, source, timestamp, and verification policy. Testing must record the exact outcome category rather than lumping everything into "revocation check failed".

## Lab Model and Safety Conditions

Prepare an isolated test environment containing:

- A test CA and trust anchor used solely for the lab.
- A test leaf certificate, e.g., `client-lab.crt`, with its protected corresponding private key.
- Issuing CA certificate (issuer) and test CRL.
- A test OCSP responder or OCSP response fixtures generated in the lab.
- A test relying party configurable for CRL/OCSP checks and unavailability policy.
- Time-synchronized logs to record status generation, revocation, query, and decision timestamps.

```mermaid
flowchart LR
    CA[Test CA] -->|Certificate and revocation event| R[Lab CRL / OCSP responder]
    CA --> C[Lab client certificate]
    R -->|CRL or OCSP| V[Test relying party]
    C -->|Certificate to verify| V
    V --> L[Log outcome, timestamps, and policy]
```

Before starting:

1. Confirm all CAs, certificates, responders, and relying parties belong to the lab environment.
2. Record trust anchor, issuer, serial number, and fingerprint of the test certificate.
3. Confirm the certificate is unrevoked and initial status is queryable.
4. Record current cache configuration, TTL, timeouts, maximum staleness, and fail-open/closed settings.
5. Synchronize lab clocks against an approved source to avoid skewed results.
6. Prepare a plan to restore the responder and clear test fixtures/caches afterward.

Never use user certificates, production CAs, public OCSP responders, or live CRLs to simulate outages. Never alter host-wide trust stores or disable revocation checks on shared environments just to make tests pass.

## Step 1: Record Baseline Status

Before revoking, verify the test certificate and save baseline status evidence. Record attributes:

- Subject/SAN, issuer, serial number, and fingerprint.
- `Not Before` and `Not After`.
- Issuing CA and CRL Distribution Points if present.
- OCSP responder URL if included in the certificate.
- Certificate purpose and relying party under test.
- Query timestamp, result, response validity, and data source.

For CRL, read timing and issuer details:

```bash
openssl crl -in issuer.crl -noout -issuer -lastupdate -nextupdate
```

Read serial list and revocation attributes:

```bash
openssl crl -in issuer.crl -noout -text
```

For OCSP, query the test certificate while the responder is running:

```bash
openssl ocsp -issuer issuer.crt -cert client-lab.crt -url http://127.0.0.1:8080 -CAfile root-ca.crt -resp_text -timeout 3
```

In this example, the responder listens only on the lab host's loopback. Replace file paths and ports with your test environment details. Responses must be verified for signature, issuer/CertID, responder authority, and timestamps. Save the initial `good` result as evidence; never edit contents or timestamps of signed responses.

If using a delegated responder, ensure the responder's certificate chain and OCSP Signing authority are verified per standard. Simply receiving an HTTP response is insufficient to trust status.

## Step 2: Revoke the Test Certificate

Use the lab CA's administrative workflow to revoke `client-lab.crt`. Select a revocation reason matching the test scenario and record the timestamp when the CA accepts the decision. Never manually edit a signed CRL or forge an OCSP `revoked` response by editing files.

After CA update:

1. Confirm the revocation record is stored at the CA.
2. Publish a new CRL or confirm the OCSP responder reflects `revoked` status.
3. Save the new CRL/OCSP response with its generation timestamp.
4. Verify signature and scope of the status data.
5. Re-query the certificate to confirm the updated status.

If CRLs are published on a schedule, the status may not immediately appear in the current CRL. Record the elapsed time from CA revocation recording until the new CRL contains the serial. Never treat a CRL lacking the serial immediately post-revocation as proof the CA failed to record the decision.

## Step 3: Check the Certificate When Revocation Status Is Available

### Checking via OCSP

Query OCSP after the responder updates:

```bash
openssl ocsp -issuer issuer.crt -cert client-lab.crt -url http://127.0.0.1:8080 -CAfile root-ca.crt -resp_text -timeout 3
```

For a revoked certificate, expected result is `revoked`, including timestamp and reason if supplied by the responder. The tool must also verify the response. If returned status remains `good`, check which data source the responder reads, whether it synced with the CA, and whether the query used the exact issuer/serial.

### Checking via CRL

Confirm the new CRL contains the test certificate's serial:

```bash
openssl crl -in current-issuer.crl -noout -text
```

Then instruct OpenSSL to check the certificate with the downloaded CRL:

```bash
openssl verify -CAfile root-ca.crt -untrusted issuer.crt -CRLfile current-issuer.crl -crl_check client-lab.crt
```

With multi-tier CA hierarchies, supply all required intermediates and matching CRLs. `-crl_check` checks end-entity certificate status; `-crl_check_all` requires CRL checks across the chain and needs corresponding CRLs. `openssl verify` uses locally supplied CRLs; it does not simulate network CRL fetching or every application's caching behavior.

Expected result when a valid CRL contains the revoked serial is verification failure stating the certificate is revoked. Save verbatim output and the CRL version used in the test.

## Step 4: Simulate Status Service Unavailability

After obtaining fresh `revoked` status, simulate a temporary responder outage in the lab. You can stop the responder process, sever the lab network route, or target an unbound loopback port. Never cause outages on shared systems.

Query OCSP with a short timeout:

```bash
openssl ocsp -issuer issuer.crt -cert client-lab.crt -url http://127.0.0.1:8080 -CAfile root-ca.crt -resp_text -timeout 3
```

Expected result is a connection error or timeout, not `good` or `revoked`, because no fresh status response was received. Record:

- Query start time and timeout duration.
- Error code/reason returned by tool or application.
- Presence or absence of prior cached OCSP data.
- Age of cached data and `nextUpdate`.
- Relying party policy when fresh status is unavailable.
- Final decision: accept, reject, or route to exception handling.

Responder unavailability does not alter certificate status at the CA. It merely prevents relying parties from fetching fresh status over that path. Never log a query timeout as `unknown` if the protocol did not return an OCSP `unknown` response; it is an access error, not a responder-confirmed status.

## Step 5: Test Different Cache Scenarios

Outcomes during responder disconnection depend on cached data. Test at least the following cases:

| Case | Data at Relying Party | Responder | Result to Confirm |
|---|---|---|---|
| A. Cached `revoked` status | Valid response/CRL reporting revoked within validity | Unavailable | Reject certificate based on verified revoked status |
| B. Fresh cached `good`, created prior to revocation | Validly signed `good` response within freshness limit | Unavailable | Behavior matches policy; note stale-good risk because revocation occurred after response timestamp |
| C. Cached `good` past `nextUpdate` or max TTL | Stale status data | Unavailable | Never silently treat stale data as fresh; fail-closed or bounded exception per policy |
| D. No cache | Zero status data | Unavailable | Apply approved fail-open/closed; never assume certificate is `good` |
| E. Cached CRL with revoked serial | Verified CRL, right issuer/scope, and fresh | Unavailable | Reject certificate without needing new network query |
| F. Cached CRL published prior to revocation | CRL within expected window yet omitting serial | Unavailable | Note unpropagated event window; behavior per freshness and publication policy |
| G. Status returned as `unknown` | Valid OCSP response with status unknown | Responds | Never convert unknown to good; apply dedicated unknown handling rules |

Cases B and F are crucial. A `good` response or CRL omitting a serial may still lie inside its valid publication window yet predate CA revocation. Relying parties cannot know of the new event until data sources reflect it. This is a freshness and propagation latency limit, not necessarily a signature or cache bug.

### Checking Timestamps of Cached CRL and OCSP

For cached CRL:

```bash
openssl crl -in cached-issuer.crl -noout -issuer -lastupdate -nextupdate
```

For OCSP responses saved in DER format, inspect and verify the cached response using:

```bash
openssl ocsp -respin cached-response.der -CAfile root-ca.crt -resp_text
```

Check `producedAt`, `thisUpdate`, `nextUpdate`, status, and certificate identity inside the response. An old response can still carry a valid signature; valid signature does not mean data is fresh enough to use. Never alter timestamps inside a CRL or OCSP response to fake desired outcomes, as that breaks the signature and fails to simulate real caching.

## Step 6: Test Fail-Open and Fail-Closed

Fail-open permits proceeding under certain conditions when fresh status cannot be fetched. Fail-closed rejects or halts authentication when mandatory status checks cannot complete. Some systems use a hybrid policy: accept cached data within a maximum age limit, then reject or require exception handling.

There is no uniform default across all libraries, appliances, and applications. Identify the actual policy at each relying party and test it.

| Setting | When Responder Unavailable and No Fresh Cache Exists | Risk and Impact |
|---|---|---|
| Fail-closed | Reject authentication or report unverifiable status | Reduces risk of accepting revoked certificates; may affect availability |
| Fail-open | Proceed with authentication if other checks pass | Increases availability yet risks accepting revoked certificates |
| Bounded cache | Use cached data within maximum staleness; reject or escalate past threshold | Balances freshness and availability; requires measuring and monitoring data age |
| Approved exception | Authorized role makes temporary decision per incident process | Requires clear scope, expiration, rationale, monitoring, and approval |

For high-privilege certificates or sensitive transactions, organizations often choose fail-closed or very tight stale-data limits. For certain low-risk services, policy may permit bounded fail-open to preserve availability. Decisions must be documented in policy with an accountable owner.

Never turn fail-open into an indefinite default. When exceptions exist, specify expiration time, covered services, certificate types, approver, heightened monitoring, and criteria to restore normal status checking.

## Step 7: Verify the Relying Party Actually Enforces Policy

Some CLI tools inspect only specified CRL files; some apps fetch CRLs automatically; some query OCSP; some rely on stapling or internal caches. Never infer application behavior purely from a single OpenSSL command result.

For the test relying party, verify:

1. Configured status sources: CRL, OCSP, stapling, or multiple sources.
2. Exact matching of issuer, serial, and CRL/OCSP scope.
3. Timeouts and retry counts when sources fail to respond.
4. TTL, maximum staleness, and cache refresh conditions.
5. Behavior on `revoked`, `unknown`, timeouts, and invalid response signatures.
6. Behavior when CRL/OCSP is expired or carries invalid timestamps.
7. Fail-open/closed enforcement at the actual verifying component.
8. Whether logs clearly distinguish revoked, unknown, timeout, stale, and signature verification failures.
9. Whether decisions apply consistently across nodes, regions, and config versions.
10. Whether behavior changes when certificates are used in TLS, mTLS, or another signing flow.

If using OCSP stapling, test both server-sent stapled responses and client handling when responses are absent or expired. Stapling reduces direct client queries, but does not turn stale data into fresh status. Clients must still verify signature, responder authority, and timestamps.

### Distinguishing Revocation Failures from Other Verification Errors

When a connection is rejected, logs must identify the primary cause. A certificate could be rejected for expiration, wrong SAN, incomplete chain, unsuitable EKU, bad signature, or unverifiable revocation status. If all failures print a generic "certificate invalid", operators cannot tell whether a responder is down or a certificate was revoked.

A useful operational log entry should include:

- Fingerprint or serial of the checked certificate.
- Issuer and status checking method.
- Query timestamp and cached data age.
- CRL number or relevant OCSP timestamps.
- Status result or access error category.
- Applied fail-open/closed policy.
- Final decision and correlation ID for tracing.

Never log private keys, PINs, session secrets, or reusable authentication credentials.

## Step 8: Measure Latency and Confirm Recovery

Record UTC timestamps to measure propagation delay from CA revocation to relying party rejection. A test table can use milestones:

| Milestone | Event |
|---|---|
| T0 | CA accepts revocation decision |
| T1 | CA status database reflects revoked |
| T2 | New CRL published or OCSP responder returns revoked |
| T3 | Cache/proxy/gateway receives new data |
| T4 | Test relying party rejects certificate |
| T5 | All nodes in scope confirm rejection |
| T6 | Responder restored and all components back to normal policy |

Intervals to compute include:

- `T1 - T0`: CA update latency.
- `T2 - T1`: status publication latency.
- `T3 - T2`: distribution and cache refresh latency.
- `T5 - T2`: enforcement latency across all relying parties in scope.
- `T6 - T0`: total scenario handling and recovery time.

After bringing the responder back online:

1. Confirm the service responds and supplies fresh status data.
2. Verify signature, issuer, CertID/scope, and timestamps of responses.
3. Refresh caches per designed mechanism; never retain error caches indefinitely.
4. Re-test the revoked certificate and confirm it stays rejected.
5. Test another valid certificate to confirm normal traffic is not falsely rejected.
6. Confirm all nodes and regions use fresh status.
7. Restore baseline fail-open/closed policy if a temporary exception was applied.
8. Close the incident after owner confirmation and archive evidence.

Never close testing simply because the responder port opened or the process started. Confirm relying parties actually received and enforced the accurate status.

## Expected Results Matrix

Use the following matrix as acceptance criteria for the lab:

| ID | Actual Certificate Status | Data at Verifier | Status Service | Policy | Expected Result |
|---|---|---|---|---|---|
| TC-01 | Revoked | Fresh CRL/OCSP reports revoked | Operational | Any standard policy | Reject |
| TC-02 | Revoked | Valid cached revoked | Unavailable | Use bounded cache | Reject |
| TC-03 | Revoked after `good` response timestamp | Cached good within TTL | Unavailable | Cache allows bounded stale | Behavior per policy; note risk window and cache expiry time |
| TC-04 | Revoked | No cache | Unavailable | Fail-closed | Reject because status cannot be verified |
| TC-05 | Possibly revoked | No cache | Unavailable | Fail-open | May continue per approved exception; must log and time-bound |
| TC-06 | Valid | Fresh CRL omits serial or fresh OCSP good | Operational | Normal checking | Continue to remaining verification steps |
| TC-07 | Valid yet unknown to responder | OCSP unknown | Operational | Unknown never treated as good | Reject or handle per approved unknown rules |
| TC-08 | Revoked | CRL past nextUpdate | Unavailable | Fail-closed or stale-data limit | Never treat stale CRL as fresh status |
| TC-09 | Revoked | Valid cached revoked yet app still accepts | Unavailable | Policy mandates rejecting revoked | Test fails; investigate enforcement or cache key bug |
| TC-10 | Valid | Valid status data | Restored | Standard policy | Accept if all other cert checks and authorization pass |

TC-03 cannot simply be marked "pass" if the system keeps accepting a revoked certificate. Evaluate against the approved stale-data policy, quantify the risk window, and check whether the system rejects past the threshold. If security requirements mandate immediate rejection when unverifiable, accepting is a failure.

## Common Testing Mistakes

| Mistake | Why It Is Wrong | Fix |
|---|---|---|
| Treating timeout as `good` | No response confirmed certificate validity | Log access error separately and apply approved fail-open/closed |
| Treating `unknown` as `revoked` universally | Unknown means responder cannot conclude, not confirmed revoked | Handle via dedicated unknown policy, never conflate with revoked |
| Using old CRL without checking `nextUpdate` | May rely on expired data | Check issuer, signature, thisUpdate/nextUpdate, and maximum staleness |
| Stopping OCSP responder without confirming client queries it | App might use stapling, cache, or alternate CRL | Observe actual status path at the relying party |
| Testing only one node | Other nodes may hold different caches or configs | Test every node/region in scope |
| Editing response time or signature to fake stale data | Breaks authenticity and misrepresents caching | Use validly signed fixtures generated prior to revocation |
| Treating CRL omitting serial as proof unrevoked | Event may not yet be published in current CRL | Compare CA recording time against CRL issuance time |
| Using `openssl verify` with local CRL to claim app handles outages | Command does not test app CRL fetching or cache policy | Test directly on the actual relying party |
| Disabling revocation checks to keep service up | Loses ability to detect revoked certificates | Fix status source or apply time-bounded approved exception |
| Failing to restore config post-lab | Risks leaving fail-open or test responders active | Follow teardown checklist and verify baseline config |

## Test Records and Review Criteria

Every test run should archive a reproducible record containing:

- Objectives, scope, approver, and environment.
- Fingerprint/serial, issuer, and purpose of test certificates.
- CRL/OCSP response version, signature, `thisUpdate`, `nextUpdate`, and `producedAt`.
- Cache, TTL, timeout, retry, maximum staleness, and fail-open/closed settings.
- UTC timestamps T0–T6 and any clock skew.
- Query logs, network errors, verifier decisions, and application state.
- Results per test case, expected, actual, and discrepancies.
- Remediation actions, owner, deadline, and re-test evidence.

During design review, confirm:

1. System distinguishes revoked, good, unknown, timeout, and stale data.
2. Status data is verified for signature, issuer, scope/CertID, and timestamps.
3. Caches have age bounds, clear refresh, and invalidation mechanisms.
4. Fail-open/closed policy is approved based on service risk level.
5. Zero silent paths turn timeout or unknown into good.
6. Responder outages have timeouts, retries, and monitoring to prevent indefinite auth hangs.
7. Cached revoked status stays enforced during status source disconnections.
8. Distributed nodes, gateways, and regions apply consistent policy.
9. Long-lived connections, issued tokens, and sessions are addressed separately if incidents require immediate invalidation.
10. Procedures exist for responder recovery, cache refresh, and post-recovery verification.

## Conclusion

When revocation services are temporarily unavailable, relying parties cannot assume a certificate is valid by default. Outcomes depend on verified cached status, data age, `nextUpdate`, fail-open/closed policies, and application enforcement. A confirmed `revoked` status must continue to be rejected; an old `good` response may miss recent revocations; `unknown` and timeouts are not `good`. Testing must simulate outages in the lab, test fresh/stale/empty caches, verify directly at the relying party, measure latency, and confirm configs are restored. The goal is balancing availability against the risk of accepting revoked certificates through an explicit, testable policy.
