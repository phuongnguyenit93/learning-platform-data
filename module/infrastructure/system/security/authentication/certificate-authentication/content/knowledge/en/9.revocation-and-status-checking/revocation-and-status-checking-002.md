# CRL, Delta CRL, and Caching

A digital certificate can lose trustworthiness before its expiration date: the private key is compromised, the device is lost, the subject is no longer authorized to use it, the CA misissued it, or identity information is no longer accurate. The verifying party therefore needs to check revocation status in addition to checking the signature, validity period, and certificate path.

A Certificate Revocation List (CRL) is a revocation list signed and published by a CA or an authorized entity. A Delta CRL contains changes since a complete CRL serving as a base. Caching helps the verifying party reuse already-checked status data instead of re-downloading it on every connection. These three components must be coordinated properly: the CRL must match the issuer and scope, the Delta CRL must be paired with a compatible base CRL, and the cache must respect signatures, version numbers, and validity periods.

This lesson presents the structure and lifecycle of CRLs, how to combine Delta CRLs, cache design, policies when data is stale or unreachable, and testing scenarios. The principles apply generally to PKI and certificate-based authentication, independent of programming language and deployment platform.

## 1. What Problem Does a CRL Solve?

A certificate has a validity period. During that period, an event may cause the CA or organization to no longer want parties to rely on the certificate:

- The corresponding private key is lost, copied, or suspected of being compromised.
- Control over the device or account issued the certificate is lost.
- A user leaves the organization or no longer holds sufficient authority.
- The certificate was issued with the wrong identity, wrong purpose, or wrong attributes.
- An intermediate CA or CA key is compromised.
- The subject requests termination or replacement of the certificate.
- A business or legal event requires early termination of validity.

The CA can revoke a certificate before its expiration date and publish the status for verifying parties to check. A CRL is a batch status distribution mechanism: the CA creates a signed list, and parties download and check it when verifying certificates.

A CRL answers the question of whether a certificate is in the revoked list belonging to that CRL's scope. It does not by itself prove that the certificate is valid. The verifying party still needs to check the trust path, signature, validity period, purpose, identity, and relevant policies.

## 2. Complete CRL

A complete CRL, often called a base CRL or complete CRL in the context of Delta CRLs, is a list of revocation statuses for a defined scope at the time of issuance. It typically contains revocation entries that are still active within that scope.

An X.509 CRL typically has the following components:

| Field / Extension | Meaning |
|---|---|
| Version | CRL structure version |
| Signature Algorithm | Algorithm used to sign the CRL |
| Issuer | Identity of the CA or CRL-issuing entity |
| This Update | Time when the CRL was issued or begins to take effect according to the data |
| Next Update | Expected time for the next CRL |
| Revoked Certificates | Revoked certificate entries |
| CRL Number | CRL version number managed by the issuer |
| Authority Key Identifier (AKI) | Assists in identifying the key that signed the CRL |
| Issuing Distribution Point (IDP) | Describes the CRL scope, such as certificate type or revocation reason |
| Delta CRL Indicator | Indicates the CRL is a delta and references the base CRL |
| Freshest CRL | May indicate where to obtain the Delta CRL |

Each revocation entry typically has the certificate's serial number and revocation time. Entry-level extensions may provide reason code, invalidity date, or issuer information in the case of an indirect CRL.

A CRL is digitally signed. The verifying party must check the signature using the key of an issuer authorized to sign CRLs, while verifying that the key is permitted for CRL signing according to policy, typically expressed via Key Usage `cRLSign`. A CRL must not be trusted simply because it was downloaded from a URL recorded in the certificate.

### A CRL Is Not a Global List

A CRL is only meaningful within the scope defined by the issuer and relevant extensions. Scope can be partitioned by issuing CA, certificate type, revocation reason, or distribution point.

For example, a CA might issue separate CRLs for user certificates and CA certificates. Another CRL might cover only a subset of revocation reasons. The verifying party must select the right CRL covering the certificate under check; not finding a serial number in an out-of-scope CRL does not mean the certificate has not been revoked.

## 3. Revocation Entries and Reason Codes

An entry in a CRL typically contains a serial number and a revocation date. The reasonCode extension can describe the cause, for example:

- `keyCompromise`: private key compromised.
- `cACompromise`: CA key compromised.
- `affiliationChanged`: relationship or affiliated unit has changed.
- `superseded`: certificate has been replaced.
- `cessationOfOperation`: related operation has ceased.
- `certificateHold`: certificate is temporarily placed on hold per policy.
- `privilegeWithdrawn`: right or privilege has been withdrawn.
- `unspecified`: reason not specified.

Reason codes assist investigations and operational workflows. A verifying party should not interpret a reason code as permission to automatically ignore revocation. If a certificate is in a valid CRL and the status applies to the purpose being checked, the accept or reject decision must follow the revocation policy.

Some reason codes can affect how Delta CRLs are processed. In particular, `removeFromCRL` is used in the Delta CRL context to remove an entry already present in the base CRL, typically related to a certificate previously placed in certificateHold status and later released per procedure. It is not a general signal that any revoked certificate can be restored.

### Invalidity Date

Invalidity Date can record the time at which the key or certificate is considered no longer valid, which may be earlier than when the CA published the revocation. This information is useful for investigation and event assessment, but does not replace the revocation date or the status decision policy.

## 4. CRL Distribution Point and CRL Scope

A certificate may contain the CRL Distribution Points (CDP) extension, indicating where the verifying party can find the appropriate CRL. This is location information, not proof of data authenticity.

When receiving a CRL from a distribution point, the verifying party needs to check:

1. Does the CRL have the expected issuer or an authorized issuer?
2. Is the CRL signature valid?
3. Is the signing key permitted to sign CRLs?
4. Does the AKI match the expected issuer key or certificate?
5. Do the IDP and CRL scope cover the type of certificate being checked?
6. Are the thisUpdate and nextUpdate times appropriate?
7. Is the CRL Number reasonable compared to stored data?
8. Are there any critical extensions that are not understood or cannot be processed?

A CRL can be partitioned. For example, IDP can specify that the CRL applies to user certificates, CA certificates, or certain reasons. If a CRL only covers CA certificates while the verifying party needs to check a user certificate, that CRL is insufficient to conclude user status.

### Indirect CRL

In some architectures, a CRL may be signed by an issuer different from the CA that issued the certificate, under an indirect CRL model. In that case, extensions such as issuingDistributionPoint and certificateIssuer in the entry assist in identifying the actual issuer of the revoked certificate.

The verifying party must properly support indirect CRL rules if policy and the PKI use them. One should not assume every serial number in a CRL belongs to the same CA based solely on a simple issuer.

## 5. CRL Number and Data Freshness

CRL Number is a version number issued by the issuer to help distinguish CRLs in sequence. Within the same CRL scope, this number typically increases across issuances. The verifying party can use it to detect stale data or replacement of a CRL by an earlier version.

Example:

| CRL | CRL Number | This Update | Role |
|---|---|---:|---|
| CRL A | 120 | 09:00 | Previous complete version |
| CRL B | 121 | 10:00 | Newer complete version |
| CRL C | 122 | 11:00 | Next complete version |

CRL numbers must be evaluated within the proper issuer and scope context. One must not compare CRL Numbers of two different CAs or two different CRL partitions as if they belong to the same sequence.

This Update indicates when the data was issued. Next Update indicates when new data is expected. If a CRL is past Next Update, it is considered stale under usage policy. If a CRL was issued in the future relative to the verifying party's clock, time skew or anomalous data must be checked.

Download time alone should not be relied upon to evaluate freshness. An old CRL might have just been downloaded from a cache or distribution server. The signature, CRL Number, and time fields inside the CRL must be checked.

## 6. What Is a Delta CRL?

When a CA manages a large number of certificates, the complete CRL can contain many entries and need frequent re-downloading. A Delta CRL reduces the amount of transmitted data by publishing changes since a complete CRL serving as a base.

A Delta CRL is not a standalone replacement for a complete CRL. It must be combined with a compatible base CRL to produce the effective revocation status.

Example:

```text
Base CRL #120
  - serial 1001: revoked
  - serial 1002: revoked
  - serial 1003: revoked

Delta CRL #124 (changes since the matching base)
  - serial 1004: revoked
  - serial 1002: removeFromCRL (if permitted by rules)

Combined status:
  - serial 1001: revoked
  - serial 1003: revoked
  - serial 1004: revoked
  - serial 1002: removed from list per removeFromCRL semantics
```

The example above illustrates how merging works, not a rule permitting arbitrary removal of a revocation. Processing `removeFromCRL` is only performed according to the semantics and conditions of the standard, typically applying to cases where a certificateHold is lifted.

### Delta CRL Indicator

A Delta CRL contains the Delta CRL Indicator extension, referencing the CRL Number of the base CRL on which the delta is based. This extension helps the verifying party identify the complete version required for combining.

To combine safely, the base CRL and delta CRL must be compatible in issuer and scope, including attributes such as AKI, IDP, and standard conditions. The base's CRL Number must stand in a valid relationship with the value indicated by the Delta CRL Indicator and the delta's number. The verifying party must apply the exact rules of RFC 5280 or the profile in use, rather than merging two CRLs just because they were downloaded from the same address.

### A Delta CRL Is Not an Arbitrary Patch

A Delta CRL is signed and has a standard structure. One must not manually create or edit entries in a cache and treat them as CA-signed data. The combined version is the verifying party's processing result from authenticated CRLs; provenance, version, and timestamps of each component must be preserved.

## 7. How to Combine Base CRL and Delta CRL

General procedure:

1. Obtain a complete base CRL matching the issuer and scope.
2. Verify signature, timestamps, CRL Number, AKI, IDP, and extensions.
3. Obtain a Delta CRL whose Delta CRL Indicator references a compatible base CRL.
4. Verify the signature and similar conditions for the delta.
5. Check that the delta and base share the same issuer, same scope, and satisfy the version number relationship according to the standard.
6. Construct the effective status by applying the delta's changes onto the base.
7. Store metadata about the base, delta, verification time, and usage lifetime of the combined result.
8. When a new base is issued, switch to the new base and only combine deltas compatible with that new base.

This can be visualized as:

```text
Verified Base CRL
       |
       v
Initial set of revocation entries
       |
       + <--- Verified Delta CRL
       |       - add revocation entries
       |       - apply valid removeFromCRL
       v
Combined CRL status
       |
       v
Look up serial number of certificate to check
```

Without a matching base, a delta is insufficient to determine the complete status. The verifying party must obtain a matching base CRL or use another status mechanism accepted by policy. A delta must not be treated as a complete list, concluding that a serial not appearing in the delta has not been revoked.

If the Delta CRL has a signature error, is expired, has the wrong issuer, wrong IDP, or does not match the base, it must not be applied. The base CRL may continue to be used if the base is still valid per policy, but the combined status must not be considered updated to the delta's time.

## 8. When Is a Delta CRL Useful?

A Delta CRL is suitable when:

- The number of certificates is large and the complete CRL has significant size.
- Status changes occur frequently.
- Bandwidth or CRL distribution cost is a factor to optimize.
- Verifying parties can store the base CRL and apply deltas per standard.
- Distribution and cache infrastructure clearly supports versioning, scope, and lifetimes.

A Delta CRL can reduce the data volume to download between base CRL issuances. However, it increases complexity on the verifying party: needing to retain the base, download deltas, authenticate both, and manage cases where deltas are missing or incompatible.

For a small PKI, a simple complete CRL may be easier to operate and less error-prone. Delta CRL should not be enabled just because it is available; CRL size, change frequency, client compatibility, and operational overhead must be weighed.

## 9. CRL Cache Design

Caching reduces CRL downloads and speeds up verification. However, a revocation status cache is a security component: if stale, wrong-issuer, or wrong-scope data is used, the verifying party may accept a revoked certificate or reject a valid certificate.

### Cache Identifier Keys

A CRL should not be stored under a cache key based solely on URL. At least attributes aligned with the profile should be distinguished:

- CRL Issuer.
- Authority Key Identifier or signing key identifier.
- Issuing Distribution Point and scope.
- Distribution Point or distribution source.
- CRL type: base or delta.
- CRL Number and Delta CRL Indicator where applicable.

These attributes help avoid mistakenly using a CRL from another CA or another partition. If a single URL distributes data for multiple scopes or content changes over time, the cache must store metadata to identify the exact version.

### Cache Contents and Metadata

Can store:

| Data | Purpose |
|---|---|
| Verified raw CRL | Preserve CA-signed evidence |
| Issuer, AKI, IDP | Identify source and scope |
| CRL Number | Detect stale versions or rollback |
| This Update / Next Update | Evaluate freshness |
| Download and verification timestamps | Track cache operation |
| Referenced Base CRL | Combine Delta CRL |
| Corresponding Delta CRL | Apply new changes |
| Combined status | Fast lookup after authenticating components |
| Signature verification result | Avoid using unverified data |

The cache can store the raw CRL and a lookup structure built from the CRL. If storing combined status, it must be possible to reconstruct or verify provenance from the authenticated base and delta. One should not store merely a set of serial numbers without issuer and scope metadata.

## 10. Safe Cache Update Procedure

An update procedure should separate downloading data from placing data into the active serving cache:

1. Download the CRL from the permitted distribution point or source.
2. Parse the structure and validate format.
3. Verify the signature using a key authorized to sign CRLs.
4. Check issuer, AKI, IDP, scope, and critical extensions.
5. Check This Update, Next Update, and CRL Number.
6. If it is a delta, locate a matching base and verify Delta CRL Indicator.
7. Build the combined status in a staging area.
8. Publish the new cache entry only after all checks succeed.
9. Retain the previous version for the duration and scope permitted by policy to support controlled recovery.
10. Record results, errors, and update timestamps.

Atomic updates help prevent half-old, half-new cache states, such as the base changing while an old delta is still applied. When any step fails, the system must not overwrite a good cache with unverified data.

### Rollback Prevention

If the cache has already received a newer CRL Number and later receives a CRL with a smaller number within the same issuer and scope, this must be treated as a sign of stale data or an anomaly. Do not automatically overwrite the newer version with an older version.

Note that version number comparison is only meaningful within the proper issuer and scope context. Changing a CA, changing a CA key, or changing a partition can start a different CRL sequence; the transition must be explicitly managed rather than comparing numbers across different domains.

## 11. Expiration and Stale Data Policy

The cache must respect the CRL's validity period. This Update and Next Update are the basis for evaluating whether data is still suitable or stale. A CRL past Next Update must not be considered fresh data simply because it remains in the cache.

Questions to determine:

- How far before Next Update is the CRL refreshed?
- Within what limits is clock skew allowed?
- When fetching a new CRL fails, to what extent can the old cache entry be used?
- Is fresher revocation status required for high-risk transactions?
- Is the cache shared across processes or deployment regions?
- When the CA issues a new CRL that has not yet propagated to all points, how is the discrepancy handled?

CRL validity must not be arbitrarily extended by modifying Next Update or assigning a new timestamp in the cache. If a stale-if-error mechanism is needed, limits must be specified in policy and risk-assessed; original CRL metadata must still be preserved.

### Freshness and Risk Window

A CRL is not an instantaneous notification. There is an interval from when the incident occurs, the CA receives and verifies the revocation request, issues a new CRL, distributes it to cache points, and the verifying party refreshes its cache. During that interval, a party may not yet know the certificate has been revoked.

This delay depends on issuance schedule, CA procedures, distribution time, and caching. Issuance and refresh schedules should be set commensurate with the risk level. For sensitive actions, fresher status checks or supplemental mechanisms may be needed.

## 12. When a New CRL Cannot Be Obtained

Network, DNS, proxy, distribution server, or CA errors can prevent the verifying party from obtaining a new CRL. This is a case of undetermined current status, not equivalent to the certificate not being revoked.

Two main approaches:

- **Fail closed:** reject or pause operations requiring revocation status when sufficiently fresh data is unavailable. Suitable for high-risk activities or strict assurance requirements.
- **Bounded soft-fail:** allow using cached data still within an approved grace period, or apply a reduced-privilege policy while the status source is unavailable. Only suitable when risk assessment permits and clear limits exist.

There is no single choice for every system. Policy must be determined by certificate type, action, resource, risk level, and availability requirements. The same soft-fail rule must not be applied to both routine access and administrative operations or critical transactions.

If a CRL has expired and no replacement data exists, the system must not record the result as "not revoked". The accurate status is indeterminate under current freshness requirements; the application must handle it according to policy.

## 13. Cache Invalidation, CA Changes, and Scope Changes

The cache needs to be invalidated or rebuilt when changes break compatibility:

- CA key change or CA certificate change.
- Trust anchor change.
- CRL Distribution Point change.
- IDP or CRL scope change.
- New base CRL replacing an old base.
- Revocation policy change.
- Cache corruption or rollback signs detected.
- CRL-signing CA certificate revoked or no longer trusted.

When a new base CRL arrives, Delta CRLs tied to the old base are not automatically compatible with the new base. A delta with a matching reference must be fetched or a newly issued delta awaited. Do not attach an old delta to a new base simply because the issuer is the same.

When a CA rotates its key, the new CRL may be signed with a different key. The verifying party must verify the trust chain of the CRL signing key per policy, update cache metadata, and handle old CRLs within the proper scope.

Do not arbitrarily clear the entire cache if doing so prevents the system from verifying status while the distribution source is failing. An atomic transition plan and recovery procedure should be in place.

## 14. Distinguishing CRL from OCSP

CRL and Online Certificate Status Protocol (OCSP) are two common ways to provide certificate status information.

| Criterion | CRL | OCSP |
|---|---|---|
| Model | Batch status list | Status query for a specific certificate |
| Downloaded data | May contain many entries | Usually a response for one or a batch of queries |
| Caching | Cache CRL and Delta CRL by issuer/scope | Cache responses by certificate, responder, and lifetime |
| Update frequency | Per CRL and delta issuance schedule | Per response and responder policy |
| Data scale | Complete CRL can be large | Can reduce data when only a single status is needed |
| Network dependency | Can be pre-fetched and cached within limits | Usually requires querying responder, unless cached or stapled |
| Privacy scope | Downloading a CRL may reveal less than querying individual certificates | Querying may reveal which certificate the verifying party is interested in to the responder |

OCSP does not make CRL obsolete in every architecture. Organizations can use CRL, Delta CRL, OCSP, or a combination according to policy. Whichever mechanism is chosen, the verifying party must still authenticate the status source and handle cases where fresh data is unavailable.

## 15. Operational Example of CRL and Delta CRL

Suppose a CA issues complete CRL number 500 at 08:00. This version has three revoked certificates. Afterward, two more revocation events occur and one certificate in certificateHold status is released per procedure.

The CA issues Delta CRL number 503, referencing matching base number 500. The verifying party performs:

1. Base CRL 500 is already in the cache and its signature is still valid within its timeframe.
2. Download Delta CRL 503 from the designated source.
3. Verify signature, issuer, AKI, IDP, timestamps, and CRL Number relationship.
4. Apply the two new revocation entries.
5. Process the removeFromCRL entry per rules for the certificate released from certificateHold.
6. Build the combined status and publish the new cache entry.
7. When needing to check a certificate, look up the serial in the combined status for the matching issuer and scope.

Later, the CA issues base CRL 510. The verifying party must not continue using Delta CRL 503 as if it were a delta of base 510. It must verify the new base and fetch a delta matching the new base if available.

If Delta CRL 503 has a signature error or is expired, the verifying party does not apply the delta. If base 500 is still valid, the base can be used according to policy, but it must be recognized that the status does not yet include changes published in the delta. For operations requiring high freshness, fresh data must be fetched or the request rejected per policy.

## 16. CRL, Delta CRL, and Cache Test Matrix

Testing should cover structure, signatures, scope, freshness, and failure behavior.

| Scenario | Setup | Expected Result |
|---|---|---|
| Valid CRL | Valid signature, matching issuer and scope, within validity period | Usable for the published scope |
| Serial present in CRL | Certificate appears in a revocation entry | Mark revoked per policy |
| Serial absent from in-scope CRL | Complete and matching CRL | No revocation entry found in that data; continue other checks |
| Invalid CRL signature | Tampered data or wrong signing key | Reject CRL |
| Wrong CRL issuer | CRL belongs to another CA | Do not use for the certificate being checked |
| Wrong CRL IDP | CRL does not cover the required certificate type or reason | Do not conclude status from that CRL |
| CRL past Next Update | Data is stale | Handle per freshness policy; do not treat as fresh status |
| Decreasing CRL Number | Cache receives an older version within the same scope | Detect rollback and do not overwrite newer version |
| Delta without base | Only Delta CRL present | Do not use delta as a complete CRL |
| Delta references incompatible base | Issuer, IDP, or version number relationship does not match | Reject combination |
| Valid Delta | Base and delta compatible, signatures and timeframes pass | Construct combined status |
| Valid removeFromCRL | Prior entry was certificateHold and delta has matching directive | Apply according to standard rules |
| Expired Delta | Base valid but delta stale | Do not apply delta; evaluate base per policy |
| New base issued | Cache still holds delta of old base | Clear old delta relationship and fetch matching delta |
| Unreachable CRL | Distribution source loses connectivity | Apply fail-closed or bounded soft-fail |
| CA or signing key rotation | New CRL has different issuer/AKI per transition | Update trust and cache per plan |
| Indirect CRL | Entry has matching certificateIssuer | Identify correct issuer of each entry |
| Corrupted cache | Metadata or combined data inconsistent | Discard faulty cache, rebuild from verified CRL |

In addition to the cases above, test multiple verifying parties using separate caches, clock skew, slow CRL sources, large CRLs, and concurrent updates. Test results must record issuer, scope, CRL Number, thisUpdate, nextUpdate, base/delta used, and the final decision.

## 17. Common Mistakes

| Mistake | Consequence | Control |
|---|---|---|
| Treating Delta CRL as a complete list | May miss entries still present in the base | Always merge with a compatible base CRL |
| Merging a delta with any base of the same issuer | Produces wrong status due to scope or version mismatch | Check IDP, AKI, Delta CRL Indicator, and number relationship |
| Caching solely by URL | May use wrong issuer or partition | Cache by issuer, key, scope, and CRL type |
| Not checking CRL signature | Forged or tampered data can affect decisions | Verify signature and CRL signing authority |
| Checking only download time | An old CRL may be re-downloaded from an intermediate cache | Check thisUpdate, nextUpdate, and CRL Number |
| Using an expired CRL indefinitely during network outage | May accept revoked certificates | Define freshness and stale policies |
| Treating absence of an entry as certainty of non-revocation | CRL may be wrong scope or incomplete | Verify the CRL covers the certificate |
| Overwriting a good cache before verifying the new version | Cache can enter an inconsistent state | Verify in staging area and update atomically |
| Not handling CA or base changes | Old delta gets applied mistakenly | Manage versions and base/delta relationships |
| Treating CRL fetch failure as good status | Ignores indeterminate status | Distinguish good, revoked, and unknown/unavailable in policy |

## 18. Design and Operations Checklist

Before putting CRL, Delta CRL, and caching into production, confirm:

1. Issuer and CRL scope to check are identified for each certificate type.
2. CRLs are fetched from appropriate sources and signatures are verified with keys authorized to sign CRLs.
3. AKI, IDP, CRL Number, and critical extensions are checked.
4. This Update and Next Update are used to evaluate freshness.
5. Cache entries are keyed by issuer, signing key, scope, and CRL type.
6. Delta CRLs are always combined with compatible base CRLs.
7. Delta CRL Indicator and version number relationships are checked per standard.
8. removeFromCRL is processed only according to its exact semantics and applicable conditions.
9. Cache is updated atomically after verification succeeds.
10. Mechanisms exist to detect rollback and stale data.
11. Policies for when a new CRL cannot be fetched are defined according to risk level.
12. CA changes, key rotations, or base CRL changes trigger cache update procedures.
13. Refresh times, distribution errors, and version discrepancies are monitored.
14. Testing covers bad signatures, wrong scopes, deltas missing a base, stale caches, and unavailable sources.
15. Records and logs do not contain private keys, access secrets, or unnecessary sensitive data.

## Conclusion

CRLs provide a signed revocation list for a defined issuer and scope. Delta CRLs reduce transmitted data volume by describing changes since a base CRL, but cannot be used standalone as a complete list. Caching improves performance and availability, yet is only safe when data is verified, bound to the right issuer and scope, version-tracked, and compliant with expiration times.

A reliable design must combine verification of signatures, issuer, AKI, IDP, CRL Number, thisUpdate, and nextUpdate; pair bases with compatible deltas; update caches atomically; and clearly define behavior when data is stale or sources are unavailable. Thereby, revocation status decisions can remain both efficient and within necessary trust boundaries.
