# Policy to Accept or Reject When Status Cannot Be Checked

When verifying a digital certificate, the recipient typically needs to know whether the certificate has been revoked by the CA. This information can be obtained from a Certificate Revocation List (CRL), Online Certificate Status Protocol (OCSP), a stapled OCSP response sent in the connection, or an organization-managed status source. However, the status service may be unreachable, the data may be too old, the responder may return `unknown`, or the response may fail signature verification.

In those situations, the system must decide whether to continue accepting the certificate or reject it. This decision is commonly described by two policies: **hard-fail** (reject when status cannot be verified as required) and **soft-fail** (may proceed in certain indeterminate or unreachable cases). This is a risk management decision, not an arbitrary interpretation of cryptographic results.

It is important to clearly distinguish a certificate confirmed to still be in an accepted status, a certificate that has been revoked, and a case where there is insufficient data to conclude. Network errors, stale responses, or `unknown` status cannot be turned into evidence that the certificate has not been revoked.

This lesson focuses on the policy to accept or reject when certificate status cannot be checked in general PKI, independent of programming language and deployment platform.

## 1. Why Is Certificate Status Checking Necessary?

An X.509 certificate has a `notBefore` and `notAfter` validity period, yet the CA may need to invalidate the certificate before its expiration date. For example, the private key is compromised, a device is lost, identity changes, the certificate was misissued, or the CA discovers an issue in the issuance process.

Certificate revocation updates the acceptance status of a credential. The verifying party needs a way to recognize that status to avoid continuing to trust a certificate that is no longer permitted for use.

Without status checking, a revoked certificate can still be accepted until expiration, depending on other checks. This risk is especially significant for high-privilege certificates, client authentication certificates, signing certificates, or credentials bound to devices with access to sensitive resources.

However, status checking also carries operational costs and dependencies:

- CRLs must be distributed and updated.
- OCSP responders must be available and answer on time.
- Offline devices may not be able to reach status sources.
- Cached responses may not yet reflect the latest revocation.
- DNS, routing, firewall, or PKI service incidents can disrupt queries.
- A hard-fail decision can impact service availability if the status source goes down.

Policy must balance the risk of accepting a revoked certificate against the risk of falsely rejecting a valid certificate. That balance must be determined in advance based on resource criticality and security requirements.

## 2. Distinguishing Status Outcomes

Before deciding hard-fail or soft-fail, it is necessary to classify the received outcome accurately. Not every situation lacking an answer is the same.

| Outcome | Meaning | Basic Handling Direction |
|---|---|---|
| `good` | OCSP source indicates no revocation information for the queried certificate within the response scope | Continue other certificate checks; do not treat this as concluding the entire certificate is valid |
| `revoked` | Certificate has been revoked | Reject per policy; do not soft-fail to bypass this outcome |
| `unknown` | Responder lacks sufficient information to answer about the certificate | Indeterminate status; apply explicit policy, typically reject when status verification is mandatory |
| Unreachable | Cannot connect to responder or CRL source | Indeterminate status due to availability or network error |
| Overly old response | Response received but no longer meets freshness requirements | Do not use as current status evidence |
| Invalid response | Bad signature, wrong responder, wrong identifier, or malformed structure | Reject response; do not treat as `good` status |
| No status source | No CRL/OCSP or configured source for the certificate | Apply policy for unable-to-check cases |

### `good` Does Not Mean All Conditions Pass

In OCSP, `good` means the responder has no record of the certificate being revoked per the information and scope it provides. This result does not independently verify:

- Whether the signature on the certificate is valid.
- Whether the certification path terminates at an accepted trust anchor.
- Whether the Subject Alternative Name matches the reference identity.
- Whether the certificate is still within its validity period.
- Whether Key Usage and Extended Key Usage are appropriate.
- Whether algorithms and parameters are accepted by policy.

Therefore, `good` status only completes one part of the verification process.

### `unknown` Is Not Like `good`

If the responder returns `unknown`, the verifying party lacks evidence that the certificate has not been revoked. The certificate may have been issued by another CA, the responder may not manage that serial number, or data may not yet be synchronized.

`unknown` must not be mapped to `good` just so the connection continues. If the organization permits proceeding in certain cases, that decision must be recorded as a soft-fail exception with indeterminate status.

## 3. How Do CRL and OCSP Provide Information?

A CRL is a CA-signed list typically containing the serial numbers of revoked certificates along with related information. The verifying party downloads the CRL, verifies signature, Issuer, applicable scope, and update timestamps, then looks up the certificate to check.

OCSP enables querying the status of a single certificate from a responder. The response typically has one of three statuses: `good`, `revoked`, or `unknown`. The response also needs verification of signature, authorized responder, and freshness.

| Characteristic | CRL | OCSP |
|---|---|---|
| Method | Download list of revoked certificates | Query status of one certificate or a batch on demand |
| Data received | Signed list, may be complete CRL or Delta CRL | Signed status response |
| Caching | Cache list per validity period and update cycle | Cache response per certificate and time window |
| Dependencies | CRL distribution point and list download capability | Responder, transport path, and service availability |
| Limitations | List can be large and not continuously updated | Responder may not know the certificate or may be unavailable |

OCSP stapling allows a server to attach a signed OCSP response during connection establishment. This reduces the need for each client to query the responder independently, yet the stapled response must still be verified and must still be sufficiently fresh per policy.

An organization can use multiple status sources, such as OCSP first and CRL as a fallback source. In that case, ordering, failover conditions, and handling when sources yield inconsistent results must be specified.

## 4. Freshness and Validity of Status Responses

A response with a valid signature can still be too old. The signature protects integrity and issuing source, but does not guarantee the data reflects the latest status.

For OCSP, key time fields typically include:

- `thisUpdate`: time the status information is determined or effective per the response.
- `nextUpdate`: expected time of the next update, if provided.
- `producedAt`: time the responder generated the response.

For CRL, `thisUpdate` and `nextUpdate` indicate the issuance time and expected next update time. The verifying party needs to check them against the freshness policy.

Questions to evaluate:

1. Was the response signed by the CA or an authorized responder?
2. Does the response signature verify with the appropriate key?
3. Does the response identify the right Issuer and serial number of the certificate?
4. Is `thisUpdate` reasonable relative to the evaluation time?
5. If `nextUpdate` is present, is the response still within the accepted range?
6. If `nextUpdate` is absent, does policy bound the maximum age of the response?
7. Is the response being reused outside its permitted scope or context?

A stale (overly old) response must be treated as insufficient evidence of current status. It should not continue to be used indefinitely simply because the response's signature remains valid.

### OCSP Responses Without nextUpdate

A response without `nextUpdate` is not inherently invalid in all profiles. However, the verifying party needs a rule on the maximum duration the response is permitted to be used, based on policy and protocol profile. Without an age limit or another update source, the system could retain an old status for too long.

### Clock Skew

CRL/OCSP freshness evaluation depends on clocks. If a clock runs incorrectly, a fresh response may be seen as stale or a stale response seen as fresh. The system needs a trusted time source and a clearly defined clock skew policy.

## 5. Causes Preventing Status Checking

Inability to check status can stem from multiple layers. Accurately classifying the cause helps select the right recovery measure and acceptance decision.

| Cause Group | Example | What to Verify |
|---|---|---|
| Network | Connectivity loss, timeout, routing error | Can it retry or use a fallback source? |
| DNS | Unable to resolve responder address | Is the service name right and DNS available? |
| Firewall / network policy | Port or endpoint blocked | Is the network rule intentional or misconfigured? |
| Status service | OCSP responder down | Is there a backup responder or alternative CRL? |
| Data distribution | CRL not yet updated or distribution point failing | Is there another valid and fresh CRL? |
| PKI synchronization | Responder has not received new data from CA | How far has status synchronization progressed? |
| Certificate configuration | Missing required AIA or CRL Distribution Points | Is there an approved alternative status source? |
| Certificate identification | Responder does not recognize Issuer/serial number | Is the right CA and certificate being queried? |
| Cryptography | Invalid response signature or unauthorized responder | Can the response source be verified? |
| Time | Stale response or wrong system time | Are clocks and update timestamps trustworthy? |

Distinguish **unreachable** from **reachable but returning unknown**. The former is a data retrieval failure; the latter means the responder answered yet lacked sufficient information to determine status. The two cases may have different remediation steps and must be logged separately.

## 6. What Is Hard-Fail?

Hard-fail is a policy that rejects the certificate or transaction if the system cannot verify revocation status as required. If status is indeterminate, the data source is unavailable, or the response is stale or invalid, the system does not proceed merely on the assumption that the certificate has not been revoked.

Hard-fail is appropriate when the risk of accepting a revoked credential outweighs the risk of service disruption. Examples:

- Access to administrative systems or especially sensitive resources.
- Authentication of devices with control over critical infrastructure.
- Certificates used for code signing, release signing, or authenticating high-value transactions.
- Signs of key compromise or an ongoing security incident.
- Policy or compliance requirements mandating status verification before acceptance.

### Advantages

- Reduces the risk of accepting a certificate that has been revoked but not yet noticed.
- Produces consistent behavior when sufficient status evidence is lacking.
- Encourages redundant and well-monitored CRL/OCSP infrastructure.
- Easy to audit because the principle of rejecting when unverifiable is predetermined.

### Limitations

- Service may be disrupted when the responder or network encounters an incident.
- Offline devices or segmented networks may not complete verification.
- Operational errors in the status system can affect many legitimate transactions.
- If reliant on a single source, that source can become a single point of failure.

Hard-fail does not mean all errors must end with a generic message. The system should classify errors, try approved fallback sources within bounds, and record the rejection reason. Retries must have timeouts and bounded attempt counts to avoid extending transactions indefinitely.

## 7. What Is Soft-Fail?

Soft-fail is a policy that permits proceeding in certain cases when the system cannot verify status, even without complete evidence that the certificate has not been revoked. This is an intentional exception to maintain availability.

Soft-fail can be considered when:

- The resource has a low risk level and granted privileges are very limited.
- The system must maintain operation briefly while the status source experiences an incident.
- Compensating controls exist, such as short-lived tokens, tight monitoring, or restricted operations.
- Devices operate in offline environments with pre-downloaded status data still within permitted timeframes.
- Organizational policy permits specific exceptions and has an accountable owner.

### Advantages

- Reduces the risk of widespread disruption when the status service is temporarily unavailable.
- Supports environments with unstable connectivity or offline operation.
- Can sustain essential functions while operations restore PKI infrastructure.

### Risks

- Revoked certificates can continue to be accepted during the unchecked period.
- Attackers may intentionally disrupt OCSP/CRL to trigger fail-open behavior.
- Exceptions may be prolonged or become the default configuration.
- Difficult to prove credential status at the time of the transaction.
- Without privilege limits, soft-fail can escalate an infrastructure error into an access incident.

Soft-fail must not be applied to a `revoked` result, a response with an invalid signature, or a response determined to be untrustworthy. Those cases provide evidence that the credential is unacceptable or the response source is invalid. Bypassing them is not availability incident handling—it is ignoring a security signal.

## 8. Hard-Fail vs. Soft-Fail: Policy Comparison

| Criterion | Hard-fail | Soft-fail |
|---|---|---|
| Responder unreachable | Reject | May proceed if exception is permitted |
| OCSP returns unknown | Typically reject when definite status is needed | Proceed only if policy explicitly states cases and limits |
| Stale response | Reject or fetch new source; do not use overly old data | May use very bounded exception if clear risk assessment exists |
| Invalid response signature | Reject | Reject |
| Revoked status | Reject | Reject |
| Assurance level | Higher against bypassing indeterminate status | Lower during the period when checking fails |
| Availability | May drop when status source fails | Can maintain operation when status source fails |
| Required controls | Redundant status infrastructure and recovery | Exception scope, duration, monitoring, and compensating measures |

No single policy suits every certificate type and service. An organization might use hard-fail for administrative privileges and bounded soft-fail for certain low-risk services. However, policy must be consistent within the same authentication context and clearly published to operators.

## 9. Do Not Soft-Fail When Revocation Evidence Exists

A clear boundary must be drawn between **not knowing status** and **knowing the certificate has been revoked**.

- If OCSP returns `revoked`, reject.
- If a valid CRL lists the certificate's serial number, reject.
- If a response has an invalid signature, do not trust the response and do not treat it as `good`.
- If the responder is unauthorized, do not use the response as evidence.
- If the response has the wrong Issuer or serial number, do not apply it to the certificate being verified.
- If the status source returns `unknown`, this is indeterminate status; apply the separate unknown policy.
- If the status source is unreachable, this is unavailable status; apply the separate availability failure policy.

Soft-fail can only be considered for cases lacking sufficient data due to evaluated incidents or constraints. It must not be used to bypass a definite revocation result.

A useful operational rule is: **never downgrade the trust impact of a verified negative result merely because the system wants to keep connections alive**.

## 10. Building a Status-Based Decision Matrix

Before deployment, the organization should define the expected outcome for each situation rather than letting each application infer on its own.

| Situation | Safe Default Outcome | Can Exceptions Exist? |
|---|---|---|
| OCSP returns revoked | Reject | Do not bypass revoked status |
| Valid CRL lists the certificate | Reject | No |
| OCSP returns good and response is fresh | Continue other verification checks | No exception needed |
| OCSP returns unknown | Reject if definite status is needed | Only when policy clearly states, bounds, and risk-assesses |
| OCSP timeout or responder unavailable | Hard-fail if status is mandatory | May soft-fail within approved scope |
| CRL fails to download | No fresh status evidence | May use still-fresh cache or fallback source |
| CRL/OCSP stale | Do not use as current status | Only clear exception regarding max age and risk |
| Response has bad signature or wrong responder | Reject response | Do not soft-fail to accept that response |
| No status distribution point | Cannot check via this source | Needs profile/policy defining how to handle |
| Untrusted clock | Cannot evaluate freshness reliably | Restore time before sensitive transactions |

This matrix is a starting framework. Organizations must adapt it to protocol standards, compliance requirements, certificate types, and threat models. If a standard or profile mandates status checking, application policy must not arbitrarily disable that requirement.

## 11. Risk-Based Policies

Status policies should be based on the consequences of accepting a revoked credential. Services can be classified by risk level with corresponding requirements.

| Risk Level | Example | Suggested Policy |
|---|---|---|
| Very High | Infrastructure administration, release code signing, access to especially sensitive data | Hard-fail; use redundant status sources; response must be fresh and valid |
| High | mTLS between critical services, access to broad-privilege internal systems | Prefer hard-fail; exceptions require approval and very short duration |
| Medium | Business services with supplemental controls | May have bounded soft-fail when infrastructure failure is confirmed |
| Low | Low-sensitivity resources or isolated test environments | May accept policy exceptions, yet still record indeterminate status |

This is an illustrative classification, not a mandatory standard. A service considered low risk in one organization may be critical in another. Consider the privileges granted by the certificate, data accessed, ability to detect abuse, and consequences if the credential is compromised.

### Do Not Classify Solely by Certificate Type

The same client certificate type may be used for many purposes. A certificate used to read public data may carry lower risk than a certificate used to approve transactions. Policy should consider identity, role, resource, and permitted actions.

## 12. Time and Scope Limits of Soft-Fail

If soft-fail is allowed, bounded exceptions must be specified. An unbounded exception easily becomes the permanent operating state and defeats the purpose of revocation checking.

Limits to define:

- **Scope:** which applications, certificate groups, subject types, or resources does it apply to?
- **Cause:** does it apply only when network or status service errors are confirmed, or also when the responder returns unknown?
- **Duration:** what is the maximum length the exception remains active?
- **Count:** is there a limit on transactions or attempts within a window?
- **Privileges:** which operations are prohibited during soft-fail?
- **Monitoring:** who receives alerts and tracks the incident?
- **Approval:** who has authority to enable and extend the exception?
- **Recovery:** when the status source resumes operating, which credentials or sessions does the system re-check?

Short lifetimes can be applied to tokens or sessions created during soft-fail. The system can also restrict to read-only privileges, limit transactions, or require additional authentication. These are risk-reduction measures, not replacements for verifying status once the source recovers.

A soft-fail exception must not stay enabled forever automatically after the first failure. Auto-expiration, alerting, and re-verification mechanisms are required.

## 13. Status Caching and Fallback Sources

Caching can improve availability when CRL or OCSP is temporarily unreachable. However, caching is only useful if the data is still fresh and properly verified.

### Rules for Using Cache

- Store only CRLs or OCSP responses with verified signatures and issuing sources.
- Bind cached data to Issuer, serial number, scope, and update time.
- Respect `nextUpdate` if present.
- If `nextUpdate` is absent, apply an approved maximum age limit.
- Do not use stale cache indefinitely just because a fresh source is unavailable.
- Upon receiving a new revoked status, update the cache and propagate blocking events per policy.
- Track cached data age and alert before exceeding limits.

### Fallback Sources

A design may use OCSP as the primary source and CRL as a fallback source, or vice versa. The fallback source must be independently verified for signature, Issuer, scope, and freshness. One should not switch to an endpoint not configured as trusted simply because the primary endpoint failed.

If two sources yield conflicting results, clear rules are needed. For example, a valid OCSP revoked response must not be ignored simply because an old CRL cache has not yet listed the certificate. A verified negative status must take priority; the system should investigate the cause of discrepancy.

## 14. OCSP Stapling and Pre-Supplied Responses

OCSP stapling allows a server to send an OCSP response during the TLS handshake. The client can verify the attached response without needing to query the responder directly on every connection.

This approach reduces responder load and avoids having the client reveal to a third party which certificate it is checking. Yet stapling does not eliminate verification requirements:

- Is the response signed by a valid responder?
- Is the responder authorized by the CA to answer for this certificate?
- Does the response have the right Issuer and serial number?
- Are the response timestamps still fresh?
- Is the status good, revoked, or unknown?
- If no staple is present, what does the client's policy specify?

A server not sending a staple may be due to configuration, compatibility, or response fetching errors. Absence of a staple does not by itself prove the certificate is revoked, nor does it prove the certificate is in good standing. The client needs to apply its hard-fail/soft-fail policy for missing responses.

A stale or bad-signature staple must not be accepted as a valid response. If policy allows proceeding when a staple is missing due to availability errors, it must be logged as soft-fail with bounded exceptions.

## 15. Offline Environments and Segmented Networks

Some devices or systems operate in networks without Internet connectivity or with only intermittent connectivity. They may not be able to query OCSP directly on every verification.

Design approaches can include:

- Distributing signed CRLs via a controlled administrative channel.
- Synchronizing status data periodically with maximum lifetimes.
- Storing multiple CRL versions to support updates and recovery.
- Using an internal status service synchronized from the CA.
- Limiting offline operational duration before mandatory status updates.
- Reducing device privileges when status data approaches its maximum permitted age.

It must be defined what happens when a device stays offline longer than the status data lifetime. If policy requires fresh checks, the device must reject or transition to restricted mode when unable to update. If the organization permits longer offline operation, it must explicitly accept the risk that a new revocation may not yet be known.

Pre-downloaded status data must be integrity-protected and signature-verified. A CRL must not be distributed over an unauthenticated channel and trusted simply because the file has the right name.

## 16. Handling Multiple Status Sources Simultaneously

A certificate may have multiple CRL Distribution Points or OCSP access entries. Distribution points may serve different scopes, such as CRLs by CA, by reason, or by partition.

The verifying party must understand each source's scope:

- Does the CRL apply to the right Issuer and certificate type?
- Is this a complete CRL or a Delta CRL?
- Does it require combining the Delta CRL with a base CRL?
- Does the distribution point restrict reason codes?
- Is the OCSP responder authorized for the CA and certificate under consideration?
- Do the sources share the same update time and status basis?

A CRL not listing a serial number cannot be treated as definite evidence that the certificate is not revoked if that CRL does not cover the scope to check. Similarly, a responder not managing the certificate may return unknown.

If multiple sources exist, policy must clearly state:
1. Which source is primary.
2. When fallback sources may be used.
3. How freshness is evaluated.
4. How conflicting results are resolved.
5. Which conditions leave status indeterminate.

## 17. Can Skipping Status Checks Ever Be Acceptable?

There are environments that do not perform online revocation checking. This is not necessarily always wrong, yet it must be an intentional decision based on risk modeling and applicable requirements.

Before permitting skipping status checks, answer:

- Is the credential short-lived enough that exposure risk is bounded?
- Is there another revocation mechanism, such as an internal denylist or key blocking at a gateway?
- Is the resource sensitive or are certificate privileges broad?
- Can compromised credentials be detected and responded to via other monitoring?
- Can the environment receive emergency revocation info via administrative channels?
- Do standards, contracts, or regulations require status checking?

Without status checking and without compensating controls, the system can continue accepting a revoked certificate until expiration. This risk must be documented and approved by an authorized party.

The term `good` must not be used to describe cases where checking was not performed. The accurate status must be "not checked" or "unknown by policy" in logs and reports, to avoid misleadingly indicating the status source confirmed the certificate.

## 18. Incident Handling When Status Sources Are Unavailable

When an OCSP responder or CRL distribution point fails, operations must restore the service and reduce risk during the outage.

A handling procedure may include:

1. Identify the failing status source and the scope of affected applications.
2. Distinguish DNS, network, endpoint, signature, responder, stale data, or misconfiguration errors.
3. Check approved fallback sources.
4. Assess the risk level of the certificate and requested operation.
5. Apply hard-fail or policy-compliant soft-fail exceptions.
6. If soft-fail is enabled, set an auto-expiration time and restrict privileges.
7. Alert responsible PKI, security, and operations teams.
8. Restore the responder or distribute fresh CRLs.
9. Refresh caches and re-verify status.
10. Review transactions accepted during the indeterminate status period.
11. Disable the exception and confirm normal policy has been restored.

Sending a request must be distinguished from a valid result. For example, "attempted OCSP query" does not mean status was verified; "downloaded CRL" does not mean the CRL is fresh and applies to that certificate.

## 19. Impact on Already-Established Sessions and Connections

Status checking typically occurs during certificate verification, yet subsequent revocation does not automatically close every active connection. A TLS, mTLS, VPN, or application session may continue until the system actively re-authenticates or terminates it.

Status policy needs to determine whether the system will:
- Check status only when establishing new connections.
- Re-check periodically.
- Re-check before sensitive operations.
- Receive revocation events to close sessions.
- Invalidate tokens or sessions created from the certificate.
- Block session resumption or related tickets when a credential is revoked.

For services with long-lived sessions, sessions must be linked to the authenticated identity and credential so the right connections can be located when status changes. If checking the certificate only on the initial handshake, a hard-fail policy on new setups does not resolve sessions opened prior to revocation.

## 20. Risks When Soft-Fail Is Misconfigured

Soft-fail can become a bypass path for attackers if deployed without bounds.

Dangerous situations include:

- Attackers intentionally blocking OCSP or CRL to cause the system to skip checks.
- Applications silently switching to soft-fail on timeout without logging.
- All verification errors, including bad signatures, being treated as ignorable network errors.
- Stale responses cached indefinitely.
- Soft-fail exceptions lacking time limits or approvers.
- Different applications within the same organization using conflicting policies without governance.
- No alerts when the system continuously soft-fails.
- After the status source recovers, the system not re-checking credentials accepted during the failure period.

To reduce risk:
- Allow soft-fail only for clearly defined error categories.
- Never soft-fail on revoked status or invalid responses.
- Bound duration, counts, and scope of exceptions.
- Log unknown/unavailable statuses separately.
- Monitor soft-fail rates and alert when thresholds are exceeded.
- Have a mechanism to auto-disable exceptions.
- Re-check after the status source operates again.
- Test scenarios where an adversary actively disrupts the status source.

## 21. Testing Hard-Fail and Soft-Fail Policies

Testing must confirm the system reacts properly to each status and does not confuse indeterminate errors with valid certificates.

| Test Scenario | Expected Outcome in Hard-Fail | Outcome Potentially Permitted in Soft-Fail |
|---|---|---|
| OCSP returns good, valid and fresh response | Continue other checks | Same |
| OCSP returns revoked | Reject | Reject |
| OCSP returns unknown | Reject if definite status needed | Exception only if explicitly stated in policy |
| OCSP timeout | Reject after bounded retries | May proceed within approved scope and duration |
| OCSP response has invalid signature | Reject | Reject |
| Unauthorized responder | Reject response | Reject response |
| Stale OCSP response | Fetch new response or reject | Do not use stale indefinitely; exception must have age limit |
| CRL fails to download | Use valid fallback source or reject | May use still-fresh cache per policy |
| Expired CRL | Do not use as current evidence | Exception only if policy specifies max age |
| Responder DNS failure | Reject after retries/fallback | May soft-fail within approved scope |
| Wrong clock | Do not decide based on untrusted freshness | Restore clock; exception only per policy |
| No status distribution point | Reject if profile requires checking | Proceed only if approved risk decision exists |

In addition to the cases above, test:
- Behavior with multiple status sources.
- Conflicting results between CRL and OCSP.
- Cache before and after receiving a new revocation status.
- Missing or overly old stapled responses.
- Devices operating offline past the limit.
- Auto-expiration of soft-fail exceptions.
- System reverting to hard-fail after service recovery.
- Logs clearly recording reason and final status.

## 22. Logging and Auditing Decisions

A soft-fail or hard-fail decision can impact both security and availability. Therefore, the system needs to retain enough information to reconstruct why a certificate was accepted or rejected.

Useful fields:

- Certificate identity or identifier.
- Issuer and serial number.
- Status source used: OCSP, CRL, staple, cache, or internal source.
- Query timestamp and response timestamp.
- Received status: good, revoked, unknown, unavailable, stale, or invalid.
- Signature and responder verification results.
- Age of status data and cache lifetime.
- Applied hard-fail/soft-fail policy.
- Exception reason, scope, approving person or system.
- Exception start and end times.
- Final decision and permitted or rejected operation.

Do not record private keys, secret tokens, or unnecessary sensitive data in logs. Logs require access control, time synchronization, and integrity protection. If clocks are untrusted, event ordering and timestamps in logs themselves may be unreliable.

Operational metrics to monitor:
- OCSP/CRL success rates.
- Rates of unknown, timeout, stale, and invalid.
- Average and maximum cache age.
- Soft-fail transaction rate.
- Responder recovery time.
- Number of open exceptions and remaining time.
- Number of times the system accepted credentials while status was indeterminate.

## 23. Policy Design Checklist

Before putting status checking into operation, answer:

- Which certificate types require mandatory revocation checking?
- What are the primary and fallback status sources?
- Does the CRL or OCSP scope cover the right Issuer and certificate?
- Are responses verified for signature, responder, and identifier?
- How is maximum CRL/OCSP freshness specified?
- How are unknown cases handled separately?
- Do unreachable cases hard-fail or soft-fail?
- Are stale or invalid responses rejected?
- Are network errors distinguished from revoked evidence?
- Does policy differ by risk level and certificate privileges?
- Does soft-fail have scope, duration, approval, and auto-expiration?
- Are safe caching and refresh rules in place?
- How long are offline devices allowed to use old status data?
- Are open connections and sessions handled when a credential is revoked?
- Are monitoring, alerting, auditing, and status source failure tests in place?
- When the source recovers, does the system re-check and disable exceptions?

## 24. Practice Scenarios

**Scenario 1: OCSP timeout in an administrative system**

An administrator connects to a critical administrative system. The certificate has a valid signature and is not expired, yet the OCSP responder times out. System policy requires revocation status to be verified. Should it proceed?

No. This is a hard-fail case under the established policy. A valid signature and validity period do not replace mandatory status checking. The system can try an approved fallback source, but if status still cannot be verified, it must reject.

**Scenario 2: Low-risk service encounters a brief network error**

A low-sensitivity internal service cannot reach OCSP briefly. The organization approved soft-fail for at most a short duration, with restricted privileges and logging. Can it proceed?

Yes, provided the error falls into the permitted category, the exception has not expired, there is no revoked result or invalid response, and compensating controls are active. The system must log status as unavailable/soft-fail, not good.

**Scenario 3: OCSP returns unknown**

The responder answers successfully, yet status is unknown. The application automatically treats unknown as good to avoid disruption. Is this handling appropriate?

No. Unknown means the responder lacks sufficient information to conclude. The application needs to apply its separate unknown policy, typically rejecting when status checking is mandatory. If an exception exists, it must be explicit and bounded.

**Scenario 4: CRL cache has a valid signature yet is expired**

An offline device has a properly signed CRL, but `nextUpdate` has passed. The device cannot download a new CRL. Can it continue using the old CRL as if it were fresh?

No. A valid signature only protects the data; it does not make data fresh. The device must act per offline policy: reject, switch to restricted mode, or apply an approved bounded exception. It must not silently extend cache lifetime.

**Scenario 5: OCSP responds revoked but CRL cache does not list it yet**

The OCSP responder returns revoked with a valid signature and right serial number. The client's CRL cache is still fresh by time, yet does not contain that serial. Should it accept because the CRL does not list it?

No. A valid revoked response is evidence that the certificate has been revoked. The discrepancy between the two sources must be investigated, yet a verified revoked status must not be ignored to accept the certificate.

**Scenario 6: OCSP response has an invalid signature while the responder experiences an outage**

The application receives an OCSP response, yet the signature fails verification. Operations suspects the responder is faulty and wants to enable soft-fail. Should soft-fail be applied to this response?

A bad-signature response must not be treated as an ordinary availability error. Untrustworthy responses must be discarded. If the organization has an exception policy for inability to obtain a valid response, that exception must be separately assessed and approved—never accept the bad-signature response itself.

**Scenario 7: No CRL distribution point in the certificate**

A certificate has no CRL Distribution Points and provides no AIA for OCSP. The application does not know where to fetch status. Can the certificate be recorded as good?

No. This is a case of no status source indicated in the certificate. The organization needs to determine whether an internal status source or approved alternative policy exists. If not, status must be recorded as unable to check, not good.

**Scenario 8: Soft-fail exception does not auto-disable**

An OCSP incident was resolved, yet the soft-fail configuration remained enabled for days afterward. What must be done?

Restore normal policy, re-check credentials and sessions accepted during the exception, confirm the new status source is working, and review why auto-expiration or operational procedures failed to close the exception.

## 25. Decision-Making Procedure

When certificate status cannot be checked, follow this sequence:

1. **Identify certificate:** determine Issuer, serial number, credential type, and usage purpose.
2. **Fetch status source:** check CRL, OCSP, staple, cache, or approved internal source.
3. **Verify source:** check signature, authorized responder, scope, and certificate identifier.
4. **Evaluate freshness:** check thisUpdate, nextUpdate, producedAt, and data age limits.
5. **Classify outcome:** good, revoked, unknown, unavailable, stale, invalid, or no source.
6. **Apply policy:** revoked and invalid responses must be rejected; indeterminate cases are handled per approved hard-fail/soft-fail.
7. **Bound exceptions:** if soft-fail is permitted, limit duration, scope, privileges, and count; record the reason.
8. **Apply compensating controls:** use short-lived tokens, restrict actions, monitor, or re-authenticate where appropriate.
9. **Recover status:** retry fallback sources, refresh caches, and re-check once the service operates.
10. **Audit:** store outcome, applied policy, and transactions occurring during the indeterminate status period.

Hard-fail and soft-fail policies are ways to manage risk when sufficient revocation data is unavailable. Hard-fail prioritizes avoiding acceptance of unverified credentials; soft-fail can sustain operations within controlled exception bounds. In both cases, the system must clearly distinguish revoked, good, and unknown statuses, verify response freshness and source, and never turn an access failure into evidence that the certificate has not been revoked.
