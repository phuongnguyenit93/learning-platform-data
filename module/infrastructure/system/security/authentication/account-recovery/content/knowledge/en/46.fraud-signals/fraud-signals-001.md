# Impossible travel signal

## 1. What does impossible travel detect?

**Impossible travel signal** is a signal indicating that activities associated with the same account appear in geographically distant locations within a time span too short to be explained by normal human travel.

In account recovery, this signal may appear when an authenticated session was just active in Vietnam, while a password reset or MFA replacement request arrives from a network endpoint geolocated in Europe only a few minutes later. This is a reason to inspect the request, network source, and verification evidence further.

Microsoft describes impossible travel through two activities in distant locations within an implausible travel time, while also noting the reduction of false alerts from VPNs and commonly used network locations. [Microsoft Learn: Anomaly detection policies](https://learn.microsoft.com/en-us/defender-cloud-apps/anomaly-detection-policy).

The signal reflects **an anomaly across observations**, not proof that one person actually appeared in two places. Location derived from an IP address is usually an estimated location of the network egress point to the Internet. Therefore:

- Having the signal does not by itself prove that the account has been compromised.
- Not having the signal does not prove that the recovery request is legitimate.
- A familiar location is not proof of account ownership.
- Authority to reset a password, MFA, or passkey must still be based on an appropriate verification flow.

The goal of this article is to build an explainable signal that represents missing data and helps select an appropriate recovery handling step.

## 2. Input data and trust boundaries

A comparison requires two events that can be attributed to the same internal account and have sufficient information about time, network source, and observation quality.

| Field | Role | What to watch out for |
| --- | --- | --- |
| `eventId` | Identify and deduplicate events | Do not generate duplicate alerts when a consumer reprocesses an event |
| `tenantId`, `accountId` | Group the correct principal | Do not link accounts merely because they share the same email string |
| `eventType` | Distinguish sign-in, session usage, evidence submission, and recovery initiation | Different event types carry different levels of trust |
| `authenticationContext` | Indicate what was verified at the event | An anonymous request is not equivalent to a successful authentication |
| `observedAt` | Observation time from a trusted server source | Do not use a browser-submitted clock as the authoritative source |
| `ingestedAt` | Time the pipeline received the event | Used to detect lag and operate the pipeline |
| `sourceIp` | Network address extracted according to edge configuration | Do not trust client-asserted IP headers |
| `networkContext` | ASN, mobile network, VPN, or corporate egress if known | Supporting data only; may be missing or stale |
| `geoEstimate` | Coordinates, accuracy radius, source, and dataset version | Do not assume coordinates represent an exact physical location |
| `sessionReference` | Reference to a session without storing the session token | An active session does not guarantee it has not been stolen |

### 2.1. Extracting IP addresses through proxies properly

When an application sits behind a load balancer, CDN, or reverse proxy, the IP of the direct connection may be the proxy's IP. Finding the source address must follow the trusted proxy chain configuration.

If a client can set `X-Forwarded-For` itself and the application always takes the first element, an attacker can self-assert an IP at any desired location. An illustrative design will:

1. Accept forwarding information only from configured and verified proxies.
2. Explicitly specify which proxy strips or rewrites client-sent headers.
3. Parse the address chain according to the exact deployment model rather than picking an arbitrary position.
4. Record the source and quality of IP extraction.
5. Represent an undetermined state when the address cannot be attributed to a trusted source.

The resolved address may still be a VPN egress or corporate network egress. Proper proxy handling helps identify the observation source; it does not turn an IP into the user's GPS.

### 2.2. Using timestamps from an appropriate source

Normalize timestamps to UTC instants. Display times in Hanoi or Paris may differ by time zone, yet two instants can still be compared directly.

Event time and ingest time must be kept separate. An event that occurred at 09:00 but arrived at the system at 09:20 is not a new activity at 09:20. If ingest time is used for travel calculations, queue delays can create or hide anomalies.

Server clocks can also drift. If the time gap is too small relative to the allowed clock skew, the result should be insufficient data rather than infinite speed.

## 3. Selecting event pairs to avoid corrupting the baseline

In a recovery system, not every request that enters an email address should be treated as a location event of the account owner.

Suppose an attacker abroad repeatedly calls "forgot password" for An's account. If those requests overwrite `lastKnownLocation`, the baseline will gradually reflect the attacker's location. When An uses the real account, the system could end up flagging An.

A tiered design can use:

| Event group | Usage in the example |
| --- | --- |
| Successful authentication with clear verification context | Baseline candidate, taking session compromise signs into account |
| Activity on an existing session | Additional context; consider session freshness and quality |
| Successful recovery evidence submission | Observation in the case record, recording the evidence type |
| Unverified recovery initiation | Risk observation of the request; do not auto-promote to a trusted location |
| Requests generated by link scanners or server tasks | Classified separately; do not infer human travel |
| Service account or automated machine activity | Handled under a separate model; do not apply single-person travel assumptions |

Opening an email link may come from a security scanning service. Without appropriate interaction and verification, the location of that request should not become evidence that the account owner is there.

### 3.1. Do not compare only against the most recently received event

Within a time span, a user may have multiple sessions. For example:

- 09:00: authenticated session at point A.
- 09:01: request via VPN at point B.
- 09:02: another activity at point A.

Mechanically comparing every consecutive pair can fire multiple alerts for a single network cause. Keeping only one last location can also miss an anomalous concurrent session.

An event window can be maintained by occurrence time, distinguishing source groups and selecting pairs by policy. The window must have size bounds, retention duration, and deduplication rules. Do not sum the number of flagged pairs as an independent count of fraud evidence.

## 4. Estimating distance and elapsed time

One illustrative approach is to calculate the great-circle distance between two coordinates and divide by the elapsed time.

### 4.1. The Haversine formula

With latitudes `φ1, φ2` and longitudes `λ1, λ2` in radians:

```text
Δφ = φ2 − φ1
Δλ = λ2 − λ1

a = sin²(Δφ / 2) + cos(φ1) × cos(φ2) × sin²(Δλ / 2)
c = 2 × atan2(√a, √(1 − a))
d = R × c

R ≈ 6371 km
```

This distance is a spherical approximation. It does not include travel to an airport, waiting time, actual routes, or border entry time. The calculation only provides a feature to support policy.

If the positive elapsed time is `Δt` hours:

```text
requiredSpeedKmH = distanceKm / elapsedHours
```

There is no single speed threshold suitable for every product and every case. Thresholds must be configured, evaluated against operational data, and tied to source quality.

### 4.2. Accounting for location uncertainty

Suppose two estimates have accuracy radii `r1`, `r2`. An uncertainty-reduced distance feature can be computed:

```text
adjustedDistanceKm = max(0, distanceKm − r1 − r2)
adjustedSpeedKmH = adjustedDistanceKm / elapsedHours
```

If the true locations of both observations lie within their respective uncertainty circles, this subtraction yields a lower bound on the distance between the two regions in the model. However, provider-supplied radii typically represent an estimation range; they do not guarantee the true location always lies inside the circle. Therefore, do not call `adjustedDistanceKm` the user's guaranteed minimum distance.

MaxMind explains that IP geolocation accuracy varies by network and region and provides an accuracy radius for city-level data. The provider also notes that the IP location of a VPN may be the VPN server's location rather than the user's. [MaxMind: Geolocation accuracy](https://support.maxmind.com/knowledge-base/articles/maxmind-geolocation-accuracy).

When no radius is available or only a country centroid is present, record the corresponding quality. Do not replace missing values with `0 km`, as doing so fabricates false precision.

### 4.3. Numerical example

The numbers below are hypothetical data for illustrating the calculation:

```text
Distance between two estimates: 1,200 km
First accuracy radius:            100 km
Second accuracy radius:           100 km
Elapsed time:                     10 minutes = 1/6 hour

Uncertainty-adjusted distance = 1,200 − 100 − 100 = 1,000 km
Corresponding speed           = 1,000 / (1/6) = 6,000 km/h
```

This is a numerically clear anomaly candidate. The next step must still check the network source, timestamp quality, and meaning of the two events.

If the two observations are 24 hours apart, the same uncertainty-adjusted distance gives a speed of about 41.7 km/h. The calculation does not flag impossible travel, yet it still does not tell whether the requester is authorized to replace MFA.

## 5. Causes of false alerts and detection limits

| Cause | What is observed | How handled in the illustrative model |
| --- | --- | --- |
| VPN, proxy, or privacy relay | IP changes region even while the user stays still | Label the network source; reduce interpretation as physical travel |
| Corporate egress | Employees in many places exit through the same egress | Maintain an egress list with owners and review dates |
| Mobile network | IP address is geolocated to a broad region or distant network PoP | Check accuracy radius and network type |
| Switching between Wi-Fi and mobile data | Two IP sources have different locations | Correlate session and authenticator context; do not conclude from IP alone |
| Geolocation database updates | The same IP returns a new location | Store dataset versions and detect bulk shifts |
| Late events or clock skew | Ordering and time intervals are misread | Use event time, check skew, and handle lateness |
| Link scanners | Recovery requests originate from scanning infrastructure | Classify as machine activity; do not treat as verified human behavior |
| Two people sharing an account | Distant activities may both be real | Evaluate account-model violation; do not treat sharing as valid by default |

Once egress is identified, suppressing a travel alert only means IP location does not reflect user movement well. It does not exempt that network source from verification.

The signal can also miss fraud. An attacker can operate from a network source near the victim, use a stolen session, or control the victim's own device. Hence, impossible travel must be combined with other signals and evidence rather than serving as the sole security gate.

## 6. Producing a result with status and reasons

A detector should return a clearer result than a boolean flag:

| Result | Meaning | What must not be inferred |
| --- | --- | --- |
| `CANDIDATE` | Observation pair meets the model's anomaly condition | It is proven that the requester is an attacker |
| `NOT_OBSERVED` | Pair has sufficient data and does not meet the condition | The account or request is definitely safe |
| `INCONCLUSIVE` | Missing data, unusable timestamps, or insufficient source quality | There is no risk |
| `SUPPRESSED_KNOWN_EGRESS` | Do not use this pair as travel evidence due to matching egress context | Exempted from verification or other controls |

In the example, an assessment may contain:

```text
TravelAssessment
  assessmentId
  tenantId
  accountId
  recoveryCaseId
  eventAId
  eventBId
  status
  reasonCodes
  distanceKm
  adjustedDistanceKm
  elapsedSeconds
  requiredSpeedKmH
  eventQuality
  geoSourceVersion
  egressClassificationVersion
  detectorVersion
  evaluatedAt
  validUntil
```

Numeric values that cannot be computed should be omitted or represented with optional types. Do not use `speed=0` to stand in for missing coordinates.

Reason codes may include `INSUFFICIENT_EVENT_QUALITY`, `GEO_UNAVAILABLE`, `CLOCK_UNCERTAINTY`, `KNOWN_CORPORATE_EGRESS`, or `DISTANCE_TIME_MISMATCH`. Internal codes aid investigation and tuning; public interfaces only need to explain the next verification step at an appropriate level.

### Illustrative processing flow

```mermaid
flowchart TD
    A[New recovery case event] --> B[Check source, event type, and deduplicate]
    B --> C[Select eligible prior observation]
    C --> D{Sufficient time and quality location?}
    D -->|No| E[INCONCLUSIVE]
    D -->|Yes| F[Read network and egress context]
    F --> G{Location dominated by known egress?}
    G -->|Yes| H[SUPPRESSED_KNOWN_EGRESS]
    G -->|No or unknown| I[Compute distance and elapsed time]
    I --> J{Meets anomaly condition?}
    J -->|Yes| K[CANDIDATE]
    J -->|No| L[NOT_OBSERVED]
    E --> M[Recovery policy combines other evidence]
    H --> M
    K --> M
    L --> M
```

Knowing that a source is a VPN does not require every system to skip the calculation. Some systems retain candidates at low confidence for investigation. What must remain clear are the reason, impact on the decision, and limits of interpretation.

## 7. Java example for distance calculation

The following Java snippet only illustrates spherical distance calculation. It does not extract IPs, call a geolocation service, or decide whether to permit recovery.

```java
public final class TravelMath {
    private static final double EARTH_RADIUS_KM = 6371.0;

    private TravelMath() {
    }

    public static double greatCircleKm(
            double latitudeA,
            double longitudeA,
            double latitudeB,
            double longitudeB) {

        requireCoordinate(latitudeA, longitudeA);
        requireCoordinate(latitudeB, longitudeB);

        double phiA = Math.toRadians(latitudeA);
        double phiB = Math.toRadians(latitudeB);
        double deltaPhi = phiB - phiA;
        double deltaLambda = Math.toRadians(longitudeB - longitudeA);

        double sinHalfPhi = Math.sin(deltaPhi / 2.0);
        double sinHalfLambda = Math.sin(deltaLambda / 2.0);

        double a = sinHalfPhi * sinHalfPhi
                + Math.cos(phiA) * Math.cos(phiB)
                * sinHalfLambda * sinHalfLambda;

        // Floating-point error can push a slightly outside [0, 1].
        double boundedA = Math.max(0.0, Math.min(1.0, a));
        double angle = 2.0 * Math.atan2(
                Math.sqrt(boundedA),
                Math.sqrt(1.0 - boundedA));

        return EARTH_RADIUS_KM * angle;
    }

    private static void requireCoordinate(
            double latitude,
            double longitude) {

        if (!Double.isFinite(latitude)
                || !Double.isFinite(longitude)
                || latitude < -90.0
                || latitude > 90.0
                || longitude < -180.0
                || longitude > 180.0) {
            throw new IllegalArgumentException("Invalid coordinate");
        }
    }
}
```

Latitude and longitude must be in the right order. Do not substitute `(0, 0)` for missing coordinates: that is a real location on the map, not a marker for "unknown".

The orchestration layer can use rules in pseudocode form:

```text
if no event pair of sufficient quality exists:
    return INCONCLUSIVE

if timestamps are unreliable or too close to clock skew tolerance:
    return INCONCLUSIVE

if location data is missing, stale, or lacks suitable resolution:
    return INCONCLUSIVE

if egress context makes travel inference inappropriate:
    return status with corresponding reason code

compute distance, elapsed time, and uncertainty-adjusted features

if distance is sufficiently large AND speed exceeds configured threshold:
    return CANDIDATE
else:
    return NOT_OBSERVED
```

Requiring a sufficiently large distance helps prevent a small location error from being amplified by a very short time interval. It still needs to be paired with timestamp quality checks rather than handling division by near-zero by clamping to an arbitrary duration.

If clock skew is modeled, the largest plausible elapsed time within the skew bound can be considered to avoid inflating speed. That assumption and the source providing the skew bound must be documented explicitly.

## 8. Incorporating the signal into account recovery decisions

Impossible travel is a policy input. Credential-changing APIs should not decide solely from a field like `impossibleTravel=true` sent by a client or an unauthenticated service.

| Available signals and evidence | Illustrative policy action |
| --- | --- |
| No anomaly detected, insufficient recovery evidence | Continue requesting evidence; do not allow changes yet |
| Anomaly candidate present, user still has a bound authenticator | Require additional verification appropriate to the operation |
| Anomaly candidate present with stolen-session alert | Escalate to compromise handling; restrict changes in the case per policy |
| Unable to evaluate due to geolocation service failure | Keep undetermined status; use alternative verification path or wait per policy |
| Pair suppressed due to corporate egress | Continue remaining checks; grant no additional privilege |
| Many distant anonymous requests targeting one account | Apply abuse controls; do not revoke the victim's sessions from these requests alone |

Specific actions depend on the impact of the operation:

- **Password reset:** require completing the product-approved verification path.
- **Replacing or removing MFA:** consider the risk of post-recovery downgrade; do not grant permission solely because an email was received.
- **Replacing a lost passkey:** verify via the process and register a new credential; location signals do not recover the old private key.
- **Changing recovery channel:** check the origin of the new channel and recent changes; avoid adding a channel and immediately using it to self-verify.
- **Issuing a post-recovery session:** bind privileges to the actual verification level achieved rather than treating an open case as a successful login.

If policy applies a waiting period, the passage of time neither makes the signal vanish nor creates identity evidence. The system still re-evaluates before the final change.

### 8.1. Combining signals without double counting

A new IP, new country, new ASN, and impossible travel can all originate from a single VPN switch. Adding four risk scores as if they were four independent pieces of evidence will exaggerate the conclusion.

A model can group them into network context and store individual reasons. Authenticator verification evidence, revoked session data, and recent channel changes are weighed by their nature, not merely by the count of alert fields.

### 8.2. Re-evaluating before the final operation

When a user completes recovery, the assessment result must still match:

- The correct account, tenant, and case.
- The exact requested operation.
- The events used as the basis.
- The relevant security configuration and policy versions.
- The decision's validity window.
- Any new events that occurred since the previous evaluation.

Do not trust a `riskPassed=true` field stored in the browser or an expired result. If evaluation occurs before the credential-change transaction, the decision must be bound to data versions and rechecked in a short transaction to detect changes between steps.

## 9. Three hypothetical real-world scenarios

### 9.1. Switching on a VPN during password reset

Lan uses her account from her home network at 08:00. At 08:03, Lan turns on a VPN and continues the recovery case. The VPN exit point is geolocated thousands of kilometers away from the previous location.

The calculation produces an impossible travel candidate. The system identifies network context consistent with VPN egress, records a reason reducing confidence in travel inference, and continues with the prescribed verification path.

The system neither concludes that Lan traveled abroad in three minutes nor skips verification just because a VPN label is present.

### 9.2. Active session and MFA replacement request from another source

Minh just authenticated on a device at point A. A few minutes later, an MFA replacement case appears from a very distant point B on an unknown device. That case lacks the remaining verification method and has multiple incorrect code submissions.

Impossible travel, the new device source, and the evidence submission behavior together increase the need for scrutiny. Under the hypothetical policy, the system halts the case's MFA replacement step, rate-limits attempts, and routes to an appropriate review flow.

A notification about the suspicious request can be sent to an established channel. Revoking an active session requires proper grounds and a separate incident-handling policy; anonymous requests at point B do not automatically gain the power to terminate all of Minh's sessions.

### 9.3. Late-arriving events causing wrong ordering

An event occurs at A at 10:00 but is ingested at 10:25. An event at B occurs at 10:20 and is ingested at 10:21.

If the system sorts by ingest time, it may infer B then A in four minutes. Sorting by event time shows A then B in twenty minutes. The two calculations yield very different contexts.

The pipeline retains both timestamps and handles ordering and lateness according to policy. If a new assessment must be produced, it is linked to the event IDs and detector version. Previously issued historical decisions are not silently rewritten simply because data arrived late.

## 10. Protecting the detector from being abused to cause disruption

A risk detector can also become a target for abuse.

### 10.1. Preventing baseline poisoning

Do not update trusted locations from unverified requests. When a new observation enters the baseline, store the reason, verification context, and the ability to revoke trust if signs of session compromise appear.

Repeated history does not automatically turn a malicious source into a legitimate one. An attacker active for long enough should not be assumed by default to be the account owner.

### 10.2. Not turning alerts into an account-lockout tool

An attacker can send requests from multiple regions to try to trigger an impossible travel chain. If the system locks the entire account on every signal, an outsider only needs to know an identifier to cause disruption.

Mitigations can be scoped to the case or the offending source: rate-limiting requests, requiring additional verification, or routing to review. Account-wide actions need appropriate grounds and a recovery path for real users.

### 10.3. Managing scoped egress exceptions

Egress lists should have tenant scope, an owner, a rationale, and a review expiration. Do not let an account self-declare its own IP ranges as trusted to evade detection.

Do not ignore all activity from a cloud provider or all VPNs. Shared infrastructure can host both legitimate users and attackers. Exceptions should only adjust the signal that the context actually explains.

### 10.4. Handling load and delayed data

Limit the number of event pairs evaluated per account within a window. Deduplicate before computing and use appropriate processing locks so two consumers do not emit duplicate effective assessments.

If enrichment fails or queues lag too far behind, record a degraded quality state. Do not emit waves of fraud alerts just because an auxiliary service lost data, nor silently return "safe".

## 11. Explainability, data retention, and operational metrics

An investigation record can retain the assessment ID, both event IDs, timestamps, estimated distance, elapsed time, geolocation quality, network context, and reason codes.

Information should be differentiated across three audiences:

| Audience | Appropriate information in the example |
| --- | --- |
| Recovering user | Next verification step, case status, and support guidance |
| Authorized support staff | Case progression and reasons at a level supporting resolution |
| Authorized investigators | Event data, source versions, and detailed assessment basis |

Do not include full IPs, session tokens, recovery tokens, or one-time codes in public notices. In logs, use reference identifiers instead of secrets. Network and location data need access scoping and retention periods suited to their purpose.

Metrics that help evaluate the usefulness of the signal include:

- Rate of alerts confirmed as unauthorized activity.
- Rate of legitimate users required to perform extra verification due to the signal.
- `INCONCLUSIVE` rate by geolocation source and network type.
- Rate of alerts caused by egress, late events, or dataset updates.
- Increase in recovery duration and abandonment rate.
- Latency from event occurrence to decision.
- Number of disruptive requests blocked before affecting accounts.

Confirmed alert rates must be based on adjudicated cases while understanding sampling limits. Looking solely at a drop in alert volume does not tell whether detection capability has improved.

In a new rollout, detector outputs can be observed before giving them strong influence over recovery privileges. When changing thresholds or geolocation sources, retain configuration versions so behavior changes remain explainable.

## 12. Principles to uphold

Impossible travel is valuable when it helps detect contradictions across account activities. To use it properly for password, MFA, passkey, or authenticator recovery, designs should maintain these boundaries:

1. IP observations are network-source estimates with uncertainty and egress context.
2. Unverified events do not automatically become trusted locations of the account owner.
3. Distance calculations require valid timestamps, coordinates, and data quality.
4. Missing data means undetermined; it does not mean no risk.
5. Anomalous results must be combined with verification evidence and operation impact.
6. Network exceptions only explain a signal; they do not grant credential-change authority.
7. Final decisions must still be valid and bound to the exact case.
8. Controls must avoid giving outsiders the ability to lock a victim's account.

A good signal helps the system ask the right next verification question while preserving the basis to explain why a recovery request was allowed to proceed, paused, or routed for review.
