# Distinguishing Expiration, Revocation, and Effective Status Time

When verifying a digital certificate, it is necessary to distinguish three frequently confused concepts: **expiration**, **revocation**, and **effective status time**. Expiration is the result of the validity period recorded in the certificate. Revocation is the action by an authorized entity announcing that the certificate is no longer accepted before or during its intended usage period. The effective status time helps the verifying party understand from when that status applies, whereas revocation information may be published and updated after the actual event occurred.

This distinction is important when evaluating a current certificate, investigating a key compromise incident, verifying signatures created in the past, or processing historical status data. This lesson presents general principles applicable to users, devices, servers, and services, independent of programming language and deployment platform.

After this lesson, you will be able to:

- Distinguish the `notBefore`/`notAfter` validity period from revocation status.
- Explain why a non-expired certificate can still be revoked and why an expired certificate does not automatically become a revoked certificate.
- Distinguish the incident occurrence time, the time revocation is recorded, and the time the status is published.
- Read key timestamps in CRLs and OCSP.
- Evaluate the freshness of status data and policies when status cannot be checked.
- Properly handle current verification and verification of historical signatures.

## 1. Three Concepts to Separate

| Concept | Meaning | Question to Answer |
|---|---|---|
| Expiration | The current time lies outside the validity period recorded in the certificate | Is the certificate still within its issued validity period? |
| Revocation | The CA or an authorized entity announces that the certificate is no longer accepted | Has the certificate been invalidated before expiration or under a revocation decision? |
| Effective status time | The timestamp associated with the revocation event or the time reflected by the status data | From when does the status apply, and what point in time does the verification data reflect? |

Expiration and revocation are two independent mechanisms. A certificate can be:

- Within its validity period and not revoked.
- Within its validity period but revoked.
- Expired and never previously revoked.
- Expired and also previously revoked during its usage period.

The term "expired" should not be used to describe every certificate that is no longer accepted. Distinguishing them helps determine the cause, responsibility, timing, and appropriate remediation actions.

## 2. Expiration: The Validity Period in the Certificate

An X.509 certificate has a `Validity` field with two timestamps:

- `notBefore`: the time when validity begins.
- `notAfter`: the time when validity ends.

When verifying for a specific point in time, the relying party needs to check that this time falls within the validity period according to the timing rules of the applicable standard and policy. If the verification time lies before `notBefore` or after `notAfter`, the certificate is temporally invalid.

### Example

A certificate has a validity period from March 1 through the end of August 31:

| Verification Time | Validity Result |
|---|---|
| February 15 | Before `notBefore`, not yet valid |
| May 15 | Within the validity period |
| September 1 | Past `notAfter`, expired |

Expiration occurs according to the timestamps recorded in the certificate; the CA does not need to issue a revocation notice for the certificate to lose validity upon expiration. Expiration also does not mean the private key has been compromised or that the subject engaged in misconduct.

### Expiration Is Not Revocation

When a certificate expires, the relying party rejects its use for purposes that require a certificate valid at that time. However, some applications may need to verify signatures or transactions created before the expiration date. In this case, the application can evaluate the certificate status at the signing time, provided there is a trusted timestamp and policy permits historical verification.

An old signature must not be automatically considered valid simply because it is claimed to have been created before the expiration date. There must be trusted evidence of the signing time, the certificate path, and the certificate status at the relevant time.

## 3. Revocation: A Certificate No Longer Accepted Before Expiration

Revocation is the action by a CA or an entity granted authority to announce that a certificate is no longer trusted. A revoked certificate may still fall within the `notBefore` to `notAfter` range, but the relying party must reject it according to the verification policy.

Common causes of revocation:

- The private key is compromised, copied, or suspected of unauthorized use.
- A user leaves the organization, an account is locked, or delegated authority ends.
- A device is lost, stolen, compromised, or decommissioned from management.
- A server or service is no longer under the control of the subject to which the certificate was issued.
- The certificate was issued with an incorrect identity, SAN, EKU, or purpose.
- The CA or CA key is compromised, or there is a serious error in the issuance process.
- Policy or agreement requires terminating the certificate early.

Revocation does not delete the certificate everywhere and does not automatically delete copies of the private key. It publishes the status so relying parties can check and reject the certificate. If the private key has been copied, an attacker can still produce mathematically valid signatures; the relying party must check certificate status and apply additional response measures.

### Revocation Differs from Key Deletion or Destruction

Certificate revocation and private key destruction are two separate activities:

- Revocation changes the trust status of the certificate in the PKI system.
- Key destruction renders the key unusable according to key management procedures.

If a key has been copied, destroying the key copy on the original device does not delete the attacker's copy. When key compromise is suspected, it is necessary to revoke the certificate, replace the key, handle remaining copies, and evaluate signatures or sessions that may be affected.

## 4. Incident Occurrence Time and Revocation Time

An incident can occur before the CA receives the revocation request. For example, a private key is compromised in the morning, but the organization only detects it and submits a request in the afternoon. The CA may process and publish the revocation information afterward.

Therefore, it is necessary to distinguish:

1. **Incident time or suspected key compromise time:** when the actual event occurred or is believed to have occurred.
2. **CA revocation processing time:** when the CA records and executes the revocation decision per procedure.
3. **Status data generation time:** when the CRL or OCSP response is generated.
4. **Status data publication/receipt time:** when the relying party can retrieve that data.
5. **Relying party check time:** when the application evaluates the certificate for a specific session or object.

These timestamps may differ. If the verifying party only sees status data published after the incident, it may not yet know the exact time the key first became compromised. Some formats and procedures allow recording an additional suspected invalidity time to support historical evaluation.

## 5. Timestamps in CRL

A Certificate Revocation List (CRL) is a list signed by a CA or authorized entity listing certificates that have been revoked within the scope of the list. The relying party downloads the CRL, verifies the signature, and checks the serial number of the certificate being verified.

Important time fields:

- `thisUpdate`: the time the current CRL was issued or begins to be considered effective according to the CRL data.
- `nextUpdate`: the expected time by which a new CRL should be available; after this point, the CRL may be considered stale according to policy.
- `revocationDate` in a CRL entry: the revocation time recorded for that certificate.
- `invalidityDate` if present: an extension that can record the time the certificate is known or suspected to have become invalid, such as the time the private key was compromised.

`revocationDate` and `invalidityDate` are not necessarily identical. A CA may process a revocation request after the incident has already occurred. `invalidityDate` helps record when the incident is believed to have started, but the relying party needs to understand the policy and trustworthiness of that information.

### Stale or Outdated CRLs

If the current time has passed `nextUpdate`, the relying party must consider the CRL no longer fresh according to policy. A stale CRL does not prove that a certificate has not been revoked; it only reflects data at an earlier time. The application needs a clear policy: fetch fresh data, reject authentication, or apply bounded exceptions in certain low-risk situations.

A CRL can contain many certificates and be updated periodically. A Delta CRL can provide changes since a base CRL, but the relying party must combine the base CRL and delta correctly according to the corresponding rules. A standalone delta CRL must not be treated as the complete revocation status.

## 6. Timestamps in OCSP

Online Certificate Status Protocol (OCSP) allows a relying party to query the status of a specific certificate from a responder. The response typically contains one of the following statuses:

- `good`: the responder does not report the certificate as revoked within the scope of its data and response policy.
- `revoked`: the certificate has been revoked; the response may include the revocation time and reason.
- `unknown`: the responder does not have sufficient information to determine the certificate's status.

`good` must not be understood as a comprehensive guarantee that the certificate is completely safe or has passed all checks. The relying party must still check the trust chain, validity period, identity, purpose, and proof of private key possession. `good` is only revocation status information within the scope of the response.

Common OCSP timestamps:

| Field | Meaning |
|---|---|
| `thisUpdate` | The time at which the status is known to be accurate according to the response |
| `nextUpdate` | The expected time when new status information will be available; helps evaluate freshness |
| `producedAt` | The time the responder generated the response |
| `revocationTime` | The revocation time recorded in the response for a `revoked` status |

`producedAt` can be later than `thisUpdate` because the responder generates the response after the time the status was updated. The relying party must check the response signature, responder identity, authorization scope, validity period, and freshness of the data.

### Stale or Unknown OCSP Responses

A `good` response with an overly old `thisUpdate` or past `nextUpdate` should not be treated as current status if policy requires fresh data. An `unknown` status is also not equivalent to `good`; the system must handle it according to published policy rather than automatically converting it to acceptance.

## 7. Effective Status Time and Publication Delay

Revocation status may be recorded after an incident occurs and distributed to relying parties even later. Thus, there is a time gap between the incident, the revocation decision, publication, and when parties actually update their data.

Example:

| Timestamp | Illustrative Event |
|---|---|
| 09:00 | Private key shows signs of being copied |
| 10:15 | Organization detects and submits revocation request |
| 10:30 | CA processes and records revocation |
| 10:40 | New CRL is issued or OCSP status is updated |
| 10:55 | A relying party refreshes its status data |

During the interval from when the incident occurs until the relying party updates its data, a party may still be using an old CRL or OCSP response. This is status latency. Shorter CRL/OCSP lifetimes can reduce the window of using stale data, but increase availability and load requirements on the status system.

The organization needs to balance:

- The level of risk if a compromised certificate remains accepted for a period of time.
- The frequency of CRL issuance or OCSP updates.
- The accessibility of the responder and CRL distribution points.
- Caching mechanisms and retention duration of status data at the relying party.
- The required availability level when the status service is temporarily unreachable.

It must not be claimed that revocation takes effect instantaneously everywhere. Practical effectiveness depends on processing time, publication, caching, policy, and when each party performs checks.

## 8. Status Checking During Verification

A certificate verification process should perform the following appropriate steps:

1. Check the `notBefore` and `notAfter` validity period at the verification time or the historical time being evaluated.
2. Build the certificate path and verify CA signatures.
3. Check identity, KU, EKU, Basic Constraints, and algorithm policies.
4. Determine the status mechanism used: CRL, OCSP, or another accepted mechanism.
5. Verify the signature of the status data and the authority of the issuer/responder.
6. Check `thisUpdate`, `nextUpdate`, and related timestamps to evaluate freshness.
7. Handle `revoked`, `unknown`, stale data, or access errors according to policy.
8. Verify proof of private key control in the session when required by the protocol.
9. Record the result, timestamp, and status data used at a level sufficient for auditing.

Revocation status is only one part of certificate verification. A certificate may not be revoked yet still must be rejected due to expiration, wrong name, wrong purpose, or an algorithm no longer accepted.

## 9. Policy When Status Cannot Be Checked

A common situation is that CRL or OCSP is unreachable due to connectivity loss, responder outage, or misconfiguration. The system needs to define in advance how to handle this, rather than letting each application decide on its own.

Two commonly discussed approaches:

- **Fail closed / hard fail:** if status cannot be verified as required, reject the connection or transaction. This approach reduces the risk of accepting a revoked certificate but can impact availability.
- **Soft fail:** in certain situations, allow proceeding when status cannot be queried, based on risk assessment and compensating controls. This approach increases availability but creates a risk window if the certificate has actually been revoked.

There is no single choice suitable for every system. Policy should consider resource sensitivity, subject type, how fresh existing status data is, incident detection capability, and the consequences of accepting a revoked certificate.

If soft fail is applied, it must be bounded in scope, duration, and certificate type, and the reason must be logged. Soft fail must not be used to bypass CRL/OCSP signature verification failures, invalid responses, or clearly expired data.

## 10. Current Status Verification and Historical Verification

A certificate that is currently expired or revoked may still need to be evaluated in a past event. For example, a document signed several months ago may need to be verified as to whether the certificate was valid at the signing time.

For historical evaluation, it is necessary to distinguish:

- The time the signature or transaction was created.
- The trusted time proven by a timestamp or independent record.
- The validity period of the certificate.
- The recorded revocation time.
- The time the key was suspected or confirmed to be compromised, if information is available.
- The historical verification policy of the application or organization.

A trusted timestamp can help prove that a signature existed at a given time, but does not automatically resolve every issue of key compromise or misissued certificates. If `invalidityDate` indicates the key may have been compromised before the signing time, the application must evaluate the impact according to policy and additional evidence.

For long-term signatures, it is necessary to preserve sufficient certificates, CA chains, status data, and time evidence needed to re-verify later. One should not simply store the certificate and expect current status to always suffice for evaluating a historical signature.

## 11. Revocation Reasons and Impact Levels

A CRL may record a revocation reason, such as key compromise, superseded certificate, cessation of operation, or withdrawal of privilege. Reasons help systems and investigators understand context, but do not replace policy decisions.

Common reason groups in PKI:

- `keyCompromise`: private key compromised.
- `cACompromise`: CA key compromised.
- `affiliationChanged`: subject's relationship or organizational affiliation changed.
- `superseded`: certificate replaced by another certificate.
- `cessationOfOperation`: activity represented by the certificate has ceased.
- `privilegeWithdrawn`: rights or authority associated with the certificate have been withdrawn.
- `certificateHold`: temporary hold status according to applicable policy and rules.

The revocation reason must be chosen accurately. For example, a CA key compromise can have a broader impact than a single user key. A certificate on hold may have a procedure to unhold or transition to permanent revocation depending on the standard and policy; one must not assume every hold status can be restored.

## 12. Testing Timing and Status Cases

When building or evaluating a verification process, test at least:

- Certificate before `notBefore`.
- Certificate within validity period and not revoked.
- Certificate past `notAfter`.
- Certificate within validity period but revoked.
- Certificate with `revocationDate` before the verification time.
- Certificate with `invalidityDate` earlier than the CA revocation processing time.
- Fresh CRL, CRL past `nextUpdate`, CRL with invalid signature, or CRL with wrong issuer.
- OCSP returning `good`, `revoked`, `unknown`, expired response, or invalid responder signature.
- New status data not yet updated in the relying party cache.
- Unreachable CRL distribution point or OCSP responder.
- Historical signature with a timestamp before or after the revocation timestamp.
- System clock skewed or unsynchronized.

Testing must confirm both the accept/reject outcome and the reason and timing data used. Do not test only a single "revoked" response; test stale or unknown data cases to ensure the system does not misinterpret them.

## 13. Revocation and Status Checking Operations Checklist

### Validity Period and Status

- [ ] Check `notBefore` and `notAfter` against the appropriate verification time.
- [ ] Do not confuse expiration with revocation.
- [ ] Have a revocation procedure when a key is compromised or the subject is no longer authorized to use it.
- [ ] Record revocation reasons and timestamps accurately.

### CRL and OCSP

- [ ] Verify CRL/OCSP signatures and issuer/responder authority.
- [ ] Check `thisUpdate`, `nextUpdate`, `producedAt`, and `revocationTime` where applicable.
- [ ] Do not treat stale status data as current status.
- [ ] Distinguish `good`, `revoked`, and `unknown`.
- [ ] Have a policy when CRL/OCSP is unavailable or data is not fresh.

### History and Incident Response

- [ ] Have a mechanism to evaluate historical signatures when required by the application.
- [ ] Consider `invalidityDate` and evidence of the incident occurrence time.
- [ ] Have procedures for key replacement, revocation, notification, and handling key copies upon compromise.
- [ ] Logs record the time, reason, actor, and status data used.
- [ ] System clocks are synchronized and time skew controls are in place.

## 14. Self-Assessment Scenarios

**Scenario 1: A certificate is valid until next month, but its private key was compromised today.** Should the certificate still be accepted?

It should not continue to be accepted after the certificate has been revoked according to policy. Revocation must be requested, status data updated, the key replaced, and potentially affected sessions or signatures evaluated.

**Scenario 2: A certificate expired today, but there is no revocation record.** Can we conclude the certificate was never revoked?

No. Expiration only indicates that the validity period has ended. To conclude revocation history, it is necessary to inspect the status data and corresponding records for the time period being evaluated.

**Scenario 3: A CRL's `nextUpdate` has passed, but the certificate does not appear in the list.** Can we conclude the certificate is good?

No. A stale CRL is insufficient to assert current status. Fresh data must be fetched or the policy for when status cannot be checked must be applied.

**Scenario 4: OCSP returns `good`.** Does that prove the certificate has the correct hostname and uses the right EKU?

No. `good` is only the revocation status according to the response. The verifying party must still check identity, purpose, path, validity period, and proof of key possession.

**Scenario 5: A key was compromised at 09:00, and the CA processed the revocation at 10:30.** Do the two timestamps have the same meaning?

No. 09:00 is the incident time identified in the example; 10:30 is when the CA recorded revocation processing. Status data being published and updated by relying parties may occur even later.

## 15. Conclusion

Expiration is the time limit recorded in the certificate; revocation is the status decision rendering the certificate no longer accepted; effective status time and data publication time help determine which event the status reflects and whether it is still fresh. The three concepts must be evaluated separately yet combined within the verification process.

The relying party needs to check the validity period, CRL/OCSP data, signature and authority of the status source, data freshness, and policy when queries fail. When performing historical verification, consider the signing time, revocation time, incident time, and trusted time evidence. Properly distinguishing these milestones helps systems avoid accepting revoked certificates, avoid falsely rejecting historical evidence, and support more accurate incident investigations.
