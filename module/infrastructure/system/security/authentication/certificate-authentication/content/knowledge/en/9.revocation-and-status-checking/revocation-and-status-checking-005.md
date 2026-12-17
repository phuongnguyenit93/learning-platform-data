# Freshness of Status Information and the Risk of Replaying Old Responses

When verifying a digital certificate, the authenticating party typically needs to know whether the certificate has been revoked. This information can be provided via a Certificate Revocation List (CRL) or the Online Certificate Status Protocol (OCSP). However, a response with a valid signature does not necessarily reflect current status. The response may have been generated before the certificate was revoked, cached too long, or replayed by an adversary in a new authentication session.

Therefore, status verification must check both **authenticity** and **freshness** of the information. A digital signature proves the response originated from a source with an accepted signing key and the content has not been altered; timestamps, version numbers, nonces, and cache policies help determine whether the response is still suitable for the current authentication time. Checking only the signature while ignoring freshness may cause a system to continue accepting a revoked certificate.

This lesson presents general principles regarding status data freshness, replay risks, and how to construct appropriate checking policies. The content applies to PKI and certificate authentication across many environments, independent of programming language and deployment platform.

## 1. Why Is Freshness of Revocation Status Important?

A certificate can be revoked before its expiration date if the private key is compromised, the subject is no longer eligible, the certificate was misissued, or the CA discovers a security issue. Following a revocation decision, that information needs to reach authenticating parties. This process is not always instantaneous: the CA must update status data, publish the CRL or OCSP response, parties must fetch or receive the new data, and caches must be refreshed.

During the propagation window, an authenticating party may still be using old information indicating the certificate has not been revoked. If stale information is accepted as current state, a revoked certificate can still be used to establish sessions or perform actions.

Distinguish three properties:

- **Authenticity:** status data is signed or protected by an authoritative source and has not been modified.
- **Integrity:** received data matches the exact content published by the status source.
- **Freshness:** data is sufficiently recent to support a decision at the current authentication time.

A validly signed CRL from last week may have authenticity and integrity, yet be too old to reflect a revocation that just occurred. Similarly, an OCSP response with a valid signature but an old `thisUpdate` and past `nextUpdate` should not be treated as current status evidence if policy requires fresh responses.

### Example of a Stale "good" Response

Suppose a certificate is checked in the morning and the OCSP responder returns status `good`. Later, the subject's private key is discovered compromised and the CA revokes the certificate. If another authenticating party reuses the previously cached `good` response without checking timestamps and lifetimes, it may accept the certificate after revocation has taken effect.

A stale response is not necessarily forged. It may have been completely valid at the time it was generated. Risk arises when the recipient uses it for a decision at a point in time where the data no longer represents the latest status per policy.

## 2. Timestamps in Status Data

Status mechanisms use time fields to describe when data was created and until when it can be considered current. The authenticating party needs to understand the meaning of each field rather than merely checking the signature.

### CRL: `thisUpdate` and `nextUpdate`

A CRL is a list signed by a CA containing revoked certificates within the CRL's scope. Important time fields include:

- **`thisUpdate`:** the time when the current CRL was issued or begins to be considered effective.
- **`nextUpdate`:** the expected time for a new CRL version; this is typically the threshold for recipients to know the current CRL is no longer fresh according to the published schedule.

If the current time is before `thisUpdate`, the CRL may not yet be effective. If the current time has passed `nextUpdate`, the CRL is overdue according to published information. An overdue CRL should not automatically be treated as complete status for a new decision, unless policy explicitly specifies exception handling and time limits.

### OCSP: `producedAt`, `thisUpdate`, and `nextUpdate`

An OCSP response may contain the timestamps:

- **`producedAt`:** time the responder generated the response.
- **`thisUpdate`:** time from which the status confirmed in the response takes effect.
- **`nextUpdate`:** time after which the responder expects newer status information to be available; this field may be absent in some responses.

`producedAt` helps evaluate when the response was generated; `thisUpdate` indicates from when the status is asserted; `nextUpdate` sets the expected mark for the next update. These fields do not replace one another. A newly generated response may still rely on status data not recently updated; conversely, a response with a recent `thisUpdate` but invalid generation time and signature is also unacceptable.

When `nextUpdate` is absent, the authenticating party must apply its own policy on maximum response age, rather than assuming the response is valid indefinitely. Policy must weigh responder update frequency, risk level, and availability requirements.

### Comparing Timestamps

| Field | Appears In | Primary Meaning | Question to Check |
|---|---|---|---|
| `thisUpdate` | CRL and OCSP | From when the status applies | Is it too old or in the future? |
| `nextUpdate` | CRL and usually in OCSP | When newer data is expected | Is it past due? Does policy impose a maximum age limit? |
| `producedAt` | OCSP | When the responder created the response | Is the response fresh and reasonable relative to receipt time? |
| Receipt time | Authenticating party side | When the data arrived at point of use | Was the data held back too long before receipt? |
| Authentication time | Authenticating party side | When the trust decision is made | Do the timestamps above fit this point in time? |

## 3. Verifying OCSP Responses and Freshness

OCSP lets the authenticating party query the status of a specific certificate. The responder returns a response signed by the CA or an authorized responder. Basic statuses include `good`, `revoked`, and `unknown`.

- **`good`:** the responder has no record of the certificate being revoked per the data and scope it provides. This status does not by itself prove all other aspects of the certificate are valid.
- **`revoked`:** the certificate has been revoked according to information provided by the responder; the authenticating party must reject the certificate per policy.
- **`unknown`:** the responder cannot determine the status for that certificate. This is not synonymous with `good`.

### Response Verification Steps

An authenticating party needs to check at minimum:

1. Whether the response has the proper format and is bound to the request for the right certificate.
2. Whether the response signature is valid.
3. Whether the signer is a responder authorized to answer for the certificate's issuing CA.
4. Whether the responder's certificate, if a delegated responder, has an appropriate trust chain and OCSP signing purpose.
5. Whether the status is `good`, `revoked`, or `unknown`.
6. Whether `producedAt`, `thisUpdate`, and `nextUpdate` are reasonable, sufficiently fresh, and within policy limits.
7. Whether the response is bound to the request's nonce if nonce is used.
8. Whether the authenticating party's clock is accurate enough to evaluate timestamps.

One must not check only that the "OCSP signature is valid" while ignoring responder identity and timestamps. A response signed by an unauthorized key or a response for a different certificate is not valid status evidence.

### Checking Response Age

The authenticating party can calculate response age from the current time relative to `thisUpdate` or `producedAt`, depending on policy and protocol semantics. It is necessary to define:

- Maximum permitted age of a response.
- Acceptable clock skew margin.
- How missing `nextUpdate` is handled.
- How timestamps unreasonably far in the future are handled.
- How late-arriving responses or responses cached from an earlier request are handled.

Age limits must be based on risk level and status update schedules. Limits should not be set overly wide just to avoid connection errors, as doing so extends the time a revoked certificate can still be accepted.

## 4. Risk of Replaying Old Responses

Replay occurs when an adversary saves a valid message or response and resends it in a new context. For status data, an adversary may intentionally replay a `good` response generated before the certificate was revoked.

A signed response retains a valid signature when replayed. The signature protects the content, yet if the protocol or recipient does not check freshness, it does not prove the response was just generated for the current authentication.

### Replay Scenario

```text
Time T1
  Certificate not yet revoked
  OCSP responder creates and signs GOOD response
          |
          v
  Adversary or intermediary saves the response

Time T2
  CA revokes certificate after discovering key compromise
          |
          v
  New status is now REVOKED

Time T3
  Authenticating party receives the old GOOD response again
          |
          v
  If checking only signature and ignoring freshness:
  certificate may be wrongly accepted
```

The adversary does not need to modify the response or forge a signature. They only need to cause the authenticating party to use data that was valid at an earlier time yet no longer suitable for the current decision.

### Replay Does Not Only Happen Over the Network

Stale responses can be reused from local caches, proxies, intermediate devices, repositories, or status data replicas. A legitimate caching system can inadvertently retain data too long if TTL is unbounded or `nextUpdate` is not respected. Therefore, replay protection must cover cache and timing policies, not just transport channel protection.

## 5. Nonce and Binding Responses to Requests

A nonce is a one-time value generated for a request. In OCSP, the requester can send a nonce and expect the responder to include that value in the response. The recipient compares the nonce in the response with the current request's nonce. An old response from a prior request will not have the right nonce, and thus can be detected.

### Flow with Nonce

```text
Authenticating Party                 OCSP responder
--------------------                 --------------
Generate fresh random nonce
Send request + nonce -------------->
                                     Determine status
                                     Create response with nonce
Receive response + nonce <----------
Verify signature and nonce
Verify timestamps
Evaluate status
```

A nonce must be sufficiently unpredictable and not reused in a way that defeats its purpose. The authenticating party must verify that the response value matches the current request, not merely check that the response contains any nonce.

### Limitations of Nonces

- Not every responder supports nonces in every deployment.
- Nonces can reduce cache sharing since each request carries a unique value.
- A nonce does not replace signature, responder checks, validity period, or revocation status.
- If the authenticating party does not verify the nonce, sending a nonce in the request provides no protection.
- A nonce does not prevent an adversary who has compromised the responder or a valid signing key from generating false responses.

Hence, a nonce is a way to bind responses to requests, but must be weighed alongside compatibility and cache architecture. If not using a nonce, the authenticating party must rely on timestamps, age limits, controlled cache data, and policies for when status cannot be verified.

## 6. Status Caching: Performance and Risk

Querying online status for every certificate on every connection can increase latency, responder load, and network dependency. Caching allows reusing results for a period of time, but cache duration also creates a window where new status changes are not yet reflected.

### TTL and Expiration Time

TTL (Time To Live) is the duration a cached result can be used. TTL must be bounded by the source data's validity timestamps and the authenticating party's policy. TTL should not be set longer than `nextUpdate` or exceed the maximum permitted age. If the source data lacks `nextUpdate`, an approved local limit must be used.

For example, an OCSP response has a `nextUpdate` of a few hours. If the local cache keeps the response longer than this threshold, the system may use expired status. Conversely, if TTL is too short, every connection may generate a new query, increasing load and making the system more sensitive to responder incidents.

### Cache Rules Should Be Clearly Defined

- Key the cache by exact certificate identifier and status source, avoiding applying one certificate's result to another certificate.
- Store the status along with the signature or authentication evidence and necessary timestamps.
- Do not refresh TTL simply because the data is read again; TTL must remain bound to source timestamps and limits.
- Do not use an expired response as current `good`.
- Handle `revoked` with priority policy and do not overwrite it with an older `good` response.
- Have rules to clear or refresh cache entries upon receiving emergency revocation events.
- Bound data age when `nextUpdate` is missing.
- Record source, receipt time, expiration time, and cache eviction reason.

### Status Cache Differs from Certificate Cache

A certificate cache stores certificate data to assist path building. A status cache stores results on whether a certificate has been revoked. Both caches have different purposes and lifetimes. A certificate may remain stored in the cache while its revocation status changes. Having a certificate in the cache does not prove the certificate is still accepted.

## 7. CRL and Revocation List Freshness

A CRL is a snapshot of revocation status issued and signed by a CA. The authenticating party downloads the CRL, verifies signature and scope, and then looks up the certificate's serial number in the list. If the serial number appears with a corresponding revocation reason, the certificate is revoked. If it does not appear, the result is meaningful only within the CRL's scope and the time the data was published.

### A CRL Is a Point-in-Time Snapshot

A CRL generated at `thisUpdate` reflects revocation events already included in the list at that time. If a certificate is revoked immediately after the CRL is issued, the old CRL cannot contain the new event. Therefore, CRLs typically have an issuance schedule and `nextUpdate` so recipients know when fresh data is needed.

"Serial number absent from CRL" must not be interpreted as "certificate is definitely not revoked at the current time" if the CRL is overdue or does not cover the right CA, certificate type, or scope to check.

### Complete CRL and Delta CRL

A complete CRL contains the revocation status within the list's scope at issuance time. A Delta CRL contains only changes since a designated base CRL. Delta CRLs reduce data requiring distribution, yet the authenticating party must combine them with a matching base CRL and verify identifiers, version numbers, scope, and timestamps.

A Delta CRL must not be applied onto an incompatible base CRL or when base data is missing. If combined improperly, the authenticating party may miss a revocation entry or produce inconsistent status.

### CRL Distribution Point and Scope

A certificate can indicate where to obtain CRLs and list scope via relevant extensions. The authenticating party must verify that the CRL applies to the CA and certificate type under consideration. A CRL with a valid signature that does not cover the target certificate is insufficient to conclude the status of that certificate.

## 8. OCSP Stapling and Attached Status Data

In some protocols, a server can fetch a signed OCSP response and attach it during the handshake. This approach is commonly called OCSP stapling. It helps the caller avoid having to query the responder directly on every connection and reduces direct dependency on the responder at handshake time.

However, stapling does not eliminate freshness checking requirements. The caller must still verify the signature, responder authority, the certificate referenced by the response, and timestamps. A server might accidentally or intentionally resend an old response. If the caller accepts an overdue response, status protection benefits are diminished.

### What the Recipient Needs to Check

- Response is bound to the exact server certificate and issuing CA.
- Signature and responder authority are valid.
- Status is not `revoked` or `unknown` per policy.
- `thisUpdate`, `nextUpdate`, and `producedAt` meet freshness limits.
- Clock skew is within bounds.
- Response is not used outside the timeframe permitted by the recipient.

OCSP stapling improves performance and query privacy in some situations, but does not turn an old response into fresh data. The authenticating party must independently decide the maximum acceptable age.

## 9. Clocks, Time Skew, and Future-Dated Data

Freshness evaluation depends on the authenticating party's clock. If the clock runs slow, an old response may be seen as fresher than reality. If the clock runs fast, valid data may be rejected prematurely. If the clock is controlled by an adversary, time checks can lose meaning.

### Situations to Handle

- `thisUpdate` lies farther in the future than the permitted skew margin.
- `producedAt` is unreasonably greater than the current time.
- `nextUpdate` has passed.
- The interval between `thisUpdate` and `nextUpdate` exceeds policy limits.
- Local clock is unsynchronized or shows signs of tampering.
- Data was validly generated yet arrived at the recipient after a long delay.

### Clock Skew

Clock skew is the offset between the clocks of systems. A small error margin may be allowed to handle reasonable clock differences, but this margin must be bounded and documented. If tolerance is too large, it extends the acceptance window for stale data. If there is no tolerance, the system may reject valid data due to minor offsets.

Clocks must be synchronized from a trusted source and protected against unauthorized changes. For distributed systems, skew should be monitored and alerted when thresholds are exceeded. Tolerance should not be automatically widened upon encountering time errors without a risk assessment.

## 10. When Fresh Status Cannot Be Obtained

A responder may be unreachable due to network errors, overload, maintenance, or incidents. A new CRL may fail to download. This is an availability issue of the status source, yet the decision to proceed or reject is a security decision.

| Policy | Behavior | Benefit | Risk |
|---|---|---|---|
| Fail closed | Reject when sufficiently fresh status is unavailable per requirement | Limits accepting potentially revoked certificates | May disrupt service when responder or network fails |
| Fail open | Proceed with remaining checks | Maintains availability | May accept revoked certificates |
| Bounded cache | Use most recent verified result within a maximum age window | Balances availability and freshness | Carries risk window equal to permitted cache duration |
| Controlled exception | Allow only narrow scope, short duration, and logged | Supports essential operations during incidents | Requires strict approval and monitoring controls |

There is no single choice for every system. Services processing sensitive data or high privileges usually require more cautious policies. If using stale caches in emergencies, maximum age, certificate types, permitted resources, and exception termination conditions must be clearly stated.

### Distinguishing `unknown` from Unreachable Errors

`unknown` is the status returned by a responder when it cannot determine status within its data scope. Network errors or timeouts are when the authenticating party receives no response. The two cases have different causes, yet neither is evidence of `good`.

Policy must specify how each case is handled. One should not turn `unknown` into `good` or treat a timeout as a not-revoked result. If the authenticating party cannot verify mandatory status, the decision must follow fail closed, caching, or approved exception policies.

## 11. Determining the Risk Window Upon Revocation

Status freshness directly affects the timeframe during which a revoked certificate can still be accepted. This window can include:

- Time from when the CA decides to revoke until status data is updated.
- Time to publish the new CRL or OCSP response.
- Time to distribute data to authenticating parties.
- Time stale cache entries remain permitted for use.
- Time existing sessions continue operating after status changes.

For example, if the CA publishes CRLs periodically, the responder updates slowly, and the authenticating party allows caching for an additional long period, the total acceptance window for stale status can be larger than expected. Therefore, assessment should not examine CRL issuance schedule or individual TTLs in isolation, but calculate total end-to-end latency.

### Measures to Reduce the Window

- Increase status update frequency when required by risk.
- Bound maximum age of responses and caches.
- Use nonces or request-response binding mechanisms where appropriate.
- Maintain an emergency revocation notification channel to invalidate caches or sessions.
- Reduce session lifetimes and support session termination when a certificate is revoked.
- Track latency from revocation until all authenticating parties enforce it.
- Use short-lived certificates as a lifetime-limiting layer, not as a complete replacement for status policies when risk demands early revocation.

### Do Short-Lived Certificates Solve the Problem?

Short-lived certificates reduce the period a certificate can be used if revocation is not propagated in time. However, they do not solve every situation: a key can be compromised right after certificate issuance; an already-established session can continue past certificate expiration; and a short-lived certificate can still be accepted within its validity period if parties bypass necessary revocation status checks.

Thus, short lifetimes are a supplemental measure in lifecycle design, requiring combination with status checks, session management, and response procedures.

## 12. Designing a Freshness Policy

A good policy should specifically describe how status data is evaluated rather than merely stating "check OCSP/CRL". Elements to specify include:

1. Permitted status sources for each certificate type.
2. How signatures, responder identity, and data scope are verified.
3. Maximum age of CRLs and OCSP responses.
4. How `thisUpdate`, `nextUpdate`, and `producedAt` are interpreted.
5. Clock tolerance and how unreasonable timestamps are detected.
6. Cache TTL, refresh conditions, and data eviction conditions.
7. Whether nonces are used and how nonces are checked.
8. How `good`, `revoked`, `unknown`, timeouts, and expired data are handled.
9. How complete CRLs, Delta CRLs, and distribution scopes are handled.
10. Policy when the responder or CRL source is unavailable.
11. How caches and sessions are invalidated upon emergency revocation.
12. Logging, alerting, and auditing requirements.

### Sample Policy Matrix

| Resource Type | Required Freshness | When Status Is Unavailable | Cache | Reaction on Revocation |
|---|---|---|---|---|
| High-privilege service | Very strict, within short approved limits | Typically reject if sufficiently fresh data is absent | Short TTL and can be invalidated urgently | Revoke sessions and block new connections |
| Standard internal service | Per risk level and availability capability | Bounded cache or reject per policy | Clear limits | Update status and track propagation |
| Isolated test environment | May use documented separate policy | Exceptions only within isolated scope | Do not share cache with production environment | Prevent exceptions from leaking to production |

This is a classification approach for policy design, not fixed timeframes. Organizations must choose values based on responder capabilities, sensitivity levels, consequences of accepting a revoked certificate, and availability requirements.

## 13. Monitoring and Operating Freshness

A policy is only effective if operations can detect when status data becomes stale or out of sync. Both issuing sources and authenticating parties need to be monitored.

### Metrics to Monitor

- Average and maximum age of CRLs in use.
- Age of OCSP responses at the time of acceptance.
- Number of times responses exceeded `nextUpdate` or maximum age.
- Rates of `unknown`, timeouts, and signature verification errors.
- Time from CA revocation until the last authenticating party applies the new status.
- Number of sessions terminated due to revocation.
- Number of times cached data was used under exceptions.
- Clock skew of critical components.
- Errors combining base CRL and Delta CRL.

### Alerting and Investigation

Alerts should trigger when CRLs are not updated on schedule, responders return anomalous timestamps, timeout rates spike, caches exceed limits, or old responses are sent repeatedly. Logs need to record receipt time, timestamps in the data, source, involved certificate, and decision reason.

Do not record secrets or unnecessary personal data in logs. Logs must be protected from tampering and have restricted access. When detecting an old response, determine whether it is merely a cache error or signs of intentional replay; both cases require handling so expired data is no longer used.

## 14. Common Errors

| Error | Consequence | Control |
|---|---|---|
| Checking only response signature | Old responses can still be accepted | Check timestamps, maximum age, and nonce if used |
| Ignoring `nextUpdate` | Overdue data is treated as current | Reject or handle under bounded exception |
| Treating `good` as a permanent status | Certificates revoked afterward continue to be accepted | Tie result to timestamp and cache limits |
| Treating `unknown` as `good` | Certificates with no status basis are still accepted | Handle `unknown` per separate policy |
| Using an OCSP response for a different certificate | Wrong status applied to unrelated object | Verify CertID and response context |
| Trusting an unauthorized responder | Attackers can supply fake statuses | Verify responder signature and authority |
| Cache TTL longer than data validity | Cache continues supplying overly old status | Cap TTL by `nextUpdate` and maximum age |
| Refreshing TTL on cache read | Old data can live indefinitely | Base TTL on controlled issuance/receipt time |
| Incorrect or unprotected clock | Freshness evaluation unreliable | Synchronize and monitor clocks |
| Combining Delta CRL with wrong base CRL | Missed or misinterpreted revocation entries | Verify version numbers, scope, and compatible base CRL |
| Using stapling without checking timestamps | Server can send old responses | Verify freshness on the receiving side |
| Unbounded fail open | Revoked certificates can continue being accepted | Risk-based policy, exception duration, and monitoring |

## 15. Procedure for Evaluating a Status Response

When receiving a CRL or OCSP response, the authenticating party can apply the following sequence:

1. **Identify target:** check that status data applies to the right CA, certificate, and scope.
2. **Verify source:** check signature, trust chain, and authority of the signer or responder.
3. **Check content:** determine `good`, `revoked`, or `unknown` status, along with relevant fields.
4. **Check timestamps:** evaluate `thisUpdate`, `nextUpdate`, `producedAt`, and receipt time.
5. **Check request binding:** if using a nonce, verify the response nonce matches the current request.
6. **Evaluate cache:** determine whether the data is within TTL, within age limits, and not superseded by newer status.
7. **Apply error policy:** handle timeouts, `unknown`, missing `nextUpdate`, future-dated data, or unavailable sources.
8. **Make decision:** accept only when status and freshness meet policy; otherwise, reject or apply an approved exception.
9. **Record:** store source, timestamp, status, data age, and accept/reject reason.

If multiple responses with differing timestamps or statuses are received, one should not pick the `good` response simply because it is convenient. It is necessary to determine which response is newer, authoritative, within the right scope, and compliant with policy. A verified `revoked` status must be processed per revocation procedures; do not overwrite it with an older `good` response.

## 16. Freshness and Replay Test Matrix

Testing must prove that the authenticating party rejects data that is no longer fresh, detects responses not bound to the current request, and applies the proper policy when status sources are unavailable.

| Case | Data Received | Expected Result |
|---|---|---|
| Fresh response, valid signature, `good` status | Timestamps within limits | May proceed with other certificate checks |
| Fresh response, `revoked` status | Valid signature and source | Reject certificate per policy |
| `good` response past `nextUpdate` | Signature still valid | Do not accept as current status |
| `thisUpdate` too old | Data exceeds maximum age | Reject or apply defined exception, do not default to `good` |
| `producedAt` far in the future | Unreasonable timestamp | Reject and log time error |
| Response with mismatched nonce | Response may belong to prior request | Reject response |
| Response missing nonce in nonce-required mode | Not bound to current request | Reject |
| Response signed by unauthorized responder | Signature may be mathematically valid | Reject because source lacks authority |
| OCSP returns `unknown` | Status cannot be determined | Apply `unknown` policy, do not treat as `good` |
| Responder timeout | No fresh response | Apply fail closed, bounded cache, or approved exception |
| Overdue CRL | No new CRL available | Do not treat old CRL as current status indefinitely |
| Delta CRL mismatches base CRL | Cannot combine right scope | Reject dataset or re-download matching complete CRL |
| Old `good` response after newer `revoked` | Two time-conflicting pieces of data | Do not let old response overwrite new revocation status |
| Local clock skewed beyond limit | Timestamps unreliable | Report clock error and apply safe policy |
| Cache past TTL | Old data still stored | Refresh or reject per policy |

### End-to-End Revocation Scenario Testing

A useful test simulates the entire lifecycle:

1. Create a test certificate that is not yet revoked.
2. Obtain a `good` status response and save it in the test cache.
3. Perform certificate revocation via a controlled procedure.
4. Wait for or trigger publication of the new status per the test mechanism.
5. Resend the old `good` response to the authenticating party.
6. Confirm the authenticating party checks timestamps, nonce, or cache limits and does not accept stale data outside policy.
7. Fetch the new status and confirm the certificate is rejected.
8. Verify logs clearly record the stale response, new status, and decision reason.

Tests must run in an isolated environment with test certificates and keys. Never test replaying responses or revocation operations on certificates in use for live services.

## 17. Operational Example: Responder Outage During a Key Incident

An organization discovers that a service's private key may have been compromised and requests the CA to revoke the certificate. The OCSP responder is overloaded so some authenticating parties cannot fetch fresh status. These parties still hold a cached `good` response from before the incident.

If policy relies solely on response signatures, parties may continue accepting the revoked certificate. A controlled design will:

- Check response age and `nextUpdate` before using the cache.
- Not refresh TTL simply because the response was read again.
- Apply fail closed for high-privilege resources when sufficiently fresh data is absent.
- If essential operations must be maintained, use bounded-duration, limited-scope, approved exceptions.
- Broadcast an emergency revocation notice to authenticating parties and invalidate relevant caches.
- Terminate active sessions that may depend on the affected certificate.
- Track the time from revocation until each party applies the new status.
- Issue a new key pair and certificate after addressing the root cause of key compromise.

When the responder recovers, authenticating parties fetch fresh status data, verify signatures and timestamps, and confirm the old certificate is rejected. The incident is only considered closed once status data, caches, and related sessions have all been handled per policy.

## 18. Deployment Checklist

Before putting certificate status checking into operation, confirm:

1. CRL/OCSP sources are identified and authoritative for the issuing CA.
2. Signatures, scope, and responder identity are verified.
3. `thisUpdate`, `nextUpdate`, `producedAt`, and receipt time are checked per policy.
4. A maximum age exists when `nextUpdate` is absent.
5. Clocks are synchronized and skew is monitored.
6. Nonces are used and verified properly if required by policy.
7. Cache TTL does not exceed source data limits or maximum age.
8. Caches can be invalidated during emergency revocations.
9. `good`, `revoked`, `unknown`, timeouts, and expired data have distinct handling.
10. Complete CRLs and Delta CRLs are combined per exact scope and version.
11. Fail open/fail closed policies and exceptions are documented by risk level.
12. Revocation latency from CA to authenticating parties is monitored.
13. Existing sessions can be terminated when certificate status changes.
14. Tests for replay, stale cache, bad nonce, and clock skew pass.
15. Logs record sufficient data age and decision reason without leaking secrets.

## 19. Key Takeaways

A status response with a valid signature does not by itself prove the data is still fresh. Both CRL and OCSP contain timestamps for authenticating parties to evaluate age and validity intervals. `thisUpdate` describes when the status applies; `nextUpdate` sets the expected limit for newer data; `producedAt` indicates when the responder generated the response. When timestamps are unreasonable, past due, or exceed maximum age, the authenticating party should not treat the data as current status.

Replaying an old `good` response can cause a revoked certificate to continue being accepted. Nonces help bind responses to current requests when supported and properly verified. Caching improves performance, yet must have bounded TTL, respect source expirations, and have an invalidation mechanism during emergency revocations. Complete CRLs, Delta CRLs, and OCSP stapling must all be checked for proper scope and freshness.

Ultimately, freshness is a policy decision balancing security and availability. The system must define how to handle `unknown` data, timeouts, unavailable sources, and inaccurate clocks, while monitoring latency from revocation until all authenticating parties enforce it. By checking source, content, timing, and request context, the system reduces the risk of reusing old responses to accept a certificate that is no longer trusted.
