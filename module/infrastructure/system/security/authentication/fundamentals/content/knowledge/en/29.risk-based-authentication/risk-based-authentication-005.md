# Impossible Travel — Detecting Sign-Ins from Physically Implausible Locations

> **Chapter:** Risk-based authentication  
> **Topic:** Impossible travel

**Impossible travel** is a risk-detection signal in context-based authentication. The system compares login or authentication events for the same identity at different points in time. If two locations inferred from IP addresses are too far apart given the elapsed time between events, the system flags the possibility that credentials or sessions are being used by multiple parties, have been stolen, or are passing through unusual intermediate network infrastructure.

For example, an account successfully signs in from Hanoi and only a few minutes later has another successful sign-in geolocated in a country thousands of kilometers away. This is worth investigating. However, IP-derived locations are usually only estimates: VPNs, proxies, mobile networks, corporate gateways, and geolocation databases can make the apparent location differ drastically from where the user actually is. Therefore, **impossible travel is a risk signal, not definitive proof that an account has been compromised**.

This lesson belongs to **SECURITY_AUTHENTICATION_FUNDAMENTALS**, focusing on how to detect, evaluate, and handle impossible travel signals in risk-based authentication. Learners need to understand location data sources, how to compare time and distance, the limitations of IP geolocation, how to combine multiple signals, and how to choose proportional actions without wrongly locking legitimate accounts.

## 1. Learning Outcomes

After this lesson, learners can:

1. Explain impossible travel and distinguish it from concurrent sessions, token replay, and sign-ins from a new device.
2. Describe how systems infer approximate location from IP and common sources of error.
3. Normalize authentication events, timestamps, IP addresses, and device context before comparison.
4. Estimate distance, travel time, and anomaly severity without treating geographic results as absolute.
5. Design confidence, risk scores, and policies for handling false positives.
6. Combine impossible travel with MFA results, device posture, session history, and other compromise signals.
7. Choose among allow, monitor, step-up, deny, or revoke based on risk and data trustworthiness.
8. Protect privacy, prevent risk engine abuse, and build an audit/test plan.

## 2. What is impossible travel?

The system observes events tied to a principal, such as two successful sign-ins:

- Event A: at 08:00 UTC, IP geolocated near Ho Chi Minh City;
- Event B: at 08:20 UTC, IP geolocated near a city thousands of kilometers away.

If both events truly represented the same person directly operating two devices, the distance and elapsed time would be implausible. The system can flag Event B to require additional verification.

### 2.1. Meaning of the signal

Impossible travel may indicate:

- A leaked password being used from another location;
- A stolen session cookie or refresh token;
- An attacker using a proxy/VPN to mask their location;
- An account shared among multiple people;
- A bot or automated tool using credentials;
- A legitimate sign-in traversing a network egress located elsewhere from the user.

This signal helps surface anomalies in an activity sequence. It does not by itself identify who the attacker is, which credential was exposed, or whether the user actually traveled.

### 2.2. Why is it called "impossible"?

The name describes a simple comparison: the inferred distance between two events exceeds the distance a person could travel within the observed interval. In real deployments, the system only has **estimated locations and timestamps with margins of error**. Consequently, the result should be interpreted as "travel appears implausible given available data" rather than asserting a physical journey is literally impossible.

## 3. How impossible travel differs from other signals

| Signal | What is observed | Key difference |
| --- | --- | --- |
| **Impossible travel** | Two events for the same identity at distant IP locations within a short span | Evaluates plausibility of distance/time |
| **Concurrent session** | Multiple sessions active simultaneously | Does not necessarily involve anomalous locations |
| **New device** | Previously unseen device or browser context | A new device can be in the same location |
| **Token replay** | Token/nonce/credential reused against rules | Can occur from the exact same IP |
| **Credential stuffing** | Many credential attempts across many accounts | May have zero successful logins |
| **Unfamiliar network** | Previously unseen or risky IP/ASN/network | Does not require two locations to compare |
| **Impossible session overlap** | Two activities on the same session/token occurring concurrently in different contexts | Can indicate session cloning |

A sound system can combine these signals, but should not count the same root cause multiple times as independent evidence. For instance, "new IP", "new country", and "impossible travel" can all stem from a single VPN egress switch.

## 4. Location sources and IP geolocation limitations

Most impossible travel systems use IP geolocation to infer the approximate location of observed IP addresses. Databases can provide country, region, city, estimated coordinates, ASN, or network type.

### 4.1. IP is not GPS

An IP address typically identifies a network egress point or provider registration region, not the exact device or person. City-level coordinates can be off significantly; some IPs only carry country- or region-level data.

Do not:

- Display IP coordinates as exact GPS locations;
- Conclude a user is physically at a specific street address;
- Use IP geolocation as the sole evidence to lock an account;
- Collect device GPS locations if only login anomaly evaluation is needed.

### 4.2. VPN, proxy, and Tor

VPNs/proxies can make an IP address appear in a different country from where the user actually is. Someone working from Vietnam might use a corporate VPN with egress in Singapore or the United States. Tor exit nodes can be located anywhere else entirely.

VPN/proxy detection can be a supplementary signal, but does not prove malicious intent. Many organizations mandate VPN usage for internal access; policy must recognize organization-approved network egresses.

### 4.3. Mobile networks and CGNAT

Mobile carriers may change IPs when a device switches cells, transitions between Wi-Fi and mobile data, or roams. Carrier-grade NAT (CGNAT) causes many subscribers to share the same public IP address. Geolocation of a carrier IP may point to a network core hub in a different city.

Thus, a new IP does not necessarily mean a new device, and a new location does not necessarily mean the user moved.

### 4.4. Corporate and cloud IP addresses

Centralized gateways, secure web gateways, cloud egresses, and remote desktops can cause many employees to appear from the same IP or geographic region. A new cloud/datacenter IP can also indicate automation, so workload types and organizational architecture must be factored in.

### 4.5. Geographic data quality

Each geolocation result should carry its source, data version, accuracy, or confidence if provided. Data can be outdated, missing, or inconsistent across vendors. If only country-level location is available, do not compute travel speed using assumed city coordinates.

## 5. Selecting the right events to compare

Impossible travel requires meaningful events with reliable timestamps. Not every HTTP request represents the user physically being at that location.

### 5.1. Suitable events

You can use:

- Successful interactive sign-ins;
- Completed MFA or re-authentication;
- New session creation;
- Successful IdP/SSO sign-ins;
- Strong authentication events clearly tied to a principal.

### 5.2. Events requiring caution

- Automatic access token refreshes;
- Background syncs;
- API requests from backends or mobile push services;
- WebSocket reconnects;
- Requests passing through proxies or service meshes;
- Delayed event ingestion or queue replays.

A refresh token may be used from a backend or different egress without the user traveling. Do not treat every token refresh as a new sign-in.

### 5.3. Prioritize event time

Every event should include:

- **`event_time`:** when the authentication activity actually occurred;
- **`ingested_at`:** when the system received the event;
- **`source_time_quality`:** clock trustworthiness of the source;
- **`correlation_id`:** transaction identifier;
- **`principal_id`:** verified subject;
- **`session_id`/reference:** related session if any.

Compare using UTC-normalized `event_time`, not queue arrival time which may be delayed. If timestamps are invalid, in the future, or excessively skewed, lower confidence or skip the calculation.

## 6. IP normalization and trust boundaries

Before geolocating an IP, establish which address genuinely represents the client.

### 6.1. Reverse proxies and forwarded headers

Applications behind a load balancer may receive:

- The proxy's socket address;
- Forwarded headers added by the proxy;
- Headers sent directly by an external client.

Trust forwarded headers only from proxies/load balancers listed in the trust configuration. Trusted proxies must strip or overwrite client-supplied headers before appending their own values. Never blindly grab the first element of `X-Forwarded-For`.

### 6.2. Address normalization

- Parse IPv4/IPv6 using standard libraries;
- Normalize IPv4-mapped IPv6 if specified by system convention;
- Discard malformed values;
- Identify private, loopback, link-local, and reserved addresses;
- Do not geolocate private IPs as public Internet addresses;
- Record IP source and proxy chain per data protection policy.

### 6.3. Do not confuse IP with device identity

An IP is a network attribute that can be shared or rotated. Never use IP as the sole key for a device or principal. Combine session, credential, device registration, and other signals from trusted sources.

## 7. Calculating distance and time

A basic calculation compares the geographic distance between two estimated coordinates with the elapsed time between events.

### 7.1. Great-circle distance

The Haversine formula can estimate distance across Earth's surface between two latitude/longitude points:

~~~text
function haversine_km(lat1, lon1, lat2, lon2):
    R = 6371.0
    phi1 = radians(lat1)
    phi2 = radians(lat2)
    d_phi = radians(lat2 - lat1)
    d_lambda = radians(lon2 - lon1)

    a = sin(d_phi / 2)^2
      + cos(phi1) * cos(phi2) * sin(d_lambda / 2)^2
    c = 2 * atan2(sqrt(a), sqrt(1 - a))
    return R * c
~~~

This is straight-line great-circle distance, not actual travel routes or travel time. If both locations are known only at the country level, do not invent city coordinates to produce false precision.

### 7.2. Time interval

Let:

- \(t_1\): event time of the earlier authentication;
- \(t_2\): event time of the later authentication;
- \(\Delta t = t_2 - t_1\): elapsed time in hours;
- \(d\): estimated distance in kilometers.

The minimum average great-circle speed is:

\[
v = \frac{d}{\Delta t}
\]

If \(\Delta t\) is non-positive or timestamps are untrustworthy, do not compute speed. Two nearly simultaneous events may indicate concurrent sessions or token reuse; evaluate those with a separate detector.

### 7.3. Accounting for location uncertainty

If the provider supplies uncertainty radii \(r_1\) and \(r_2\), you can estimate the minimum plausible distance:

\[
d_{\min} = \max(0,\ d-r_1-r_2)
\]

Then calculate the minimum speed \(v_{\min}=d_{\min}/\Delta t\). This approach is more conservative than treating coordinates as exact. If reliable accuracy metadata is unavailable, lower confidence rather than inventing an arbitrary radius.

### 7.4. There is no universal speed threshold

No single number fits every account type, network, and geographic region. A user might fly by airplane, or an IP might reflect a VPN rather than a destination; distance between two cities also does not reveal the mode of transport.

Thresholds should be calibrated based on:

- Geolocation accuracy;
- Event timing and clock skew;
- Network/ASN type and known VPNs;
- Principal type (human, service account, workload);
- Legitimate behavioral history;
- Sensitivity of the subsequent action.

## 8. Basic detection model

A simple detector can compare a new authentication event against one or more recent events for the same principal.

~~~mermaid
flowchart TD
    A["Receive authentication event"] --> B["Verify principal and event type"]
    B --> C["Extract client IP from trust boundary"]
    C --> D["Normalize IP and lookup geolocation"]
    D --> E["Validate timestamp/location quality"]
    E --> F["Fetch prior events for principal"]
    F --> G["Compare time, distance, and context"]
    G --> H{"Credible anomaly?"}
    H -->|"No"| I["Update baseline / allow"]
    H -->|"Yes"| J["Emit impossible-travel signal"]
    J --> K["Combine with other risk signals"]
    K --> L["Policy: allow / monitor / step-up / deny"]
    L --> M["Audit, notify, or incident workflow"]
~~~

### 8.1. Which event pairs should be compared?

Compare only events belonging to the same verified principal with compatible event types. Prioritized pairs include:

- Two successful logins;
- A new login with the most recent authentication event;
- Two new sessions sharing the same subject;
- A new login with a strong re-authentication event.

Do not compare events across two accounts merely because they share a display email. For federated accounts, subjects must be identified by issuer + subject or a verified identity mapping.

### 8.2. Observation window

Compare events only within an appropriate window to avoid linking logins that are too far apart in time. The window should be wide enough to detect anomalies without retaining location history longer than necessary. You can prioritize a few recent events instead of storing full history.

### 8.3. Multiple events and baselines

A single event can be an outlier. Multiple consecutive events from the same VPN egress can indicate a legitimate network pattern. A detector can maintain high-level country/ASN/device baselines, but must not let the baseline automatically learn a sequence of malicious activity as normal.

Baselines need:

- Lifetimes and expiration mechanisms;
- High-quality data sources;
- Exclusion of events flagged as high risk from self-learning;
- Ability to reset after compromise/recovery;
- Never turning location into a permanent identity attribute.

## 9. Confidence and evidence quality

Not every impossible travel result carries equal confidence. The risk engine should separate **anomaly severity** from **evidence confidence**.

### 9.1. Factors that increase confidence

- Both events are successful interactive logins;
- Timestamps come from trustworthy, synchronized clocks;
- Public IPs are observed directly at a trusted edge;
- Geolocation has good accuracy and a fresh dataset;
- Even the minimum adjusted distance remains very large relative to elapsed time;
- Two sessions show overlapping activity;
- Device context differs significantly;
- Additional signals of credential compromise or MFA anomalies are present.

### 9.2. Factors that decrease confidence

- One event is merely a token refresh or background job;
- The IP belongs to a known VPN/proxy/corporate egress;
- The IP belongs to a mobile network or CGNAT;
- Only country-level geolocation is available;
- Timestamps arrived late or are unreliable;
- Both events share the same device/session while only egress changed;
- Geolocation provider has low accuracy;
- The system recently changed proxy/network architecture.

### 9.3. Separating anomaly score from confidence

A design can store:

- **`anomaly_score`:** severity of the anomaly for the event pair;
- **`evidence_confidence`:** trustworthiness of location and timing data;
- **`corroborating_signals`:** independent supporting signals;
- **`decision`:** policy outcome.

Do not sum correlated signals such as "new country", "new ASN", and "new IP" as three independent pieces of evidence if all originated from a single VPN switch.

## 10. False positives and legitimate scenarios

False positives cannot be completely eliminated because IP location has inherent error. Recognize common scenarios:

| Scenario | Why it triggers a signal | Handling |
| --- | --- | --- |
| Personal VPN | Egress IP in another country | Combine VPN signal, session/device, and history |
| Corporate VPN | Egress centralized in one region | Maintain list of organization-verified networks |
| Mobile roaming | IP changes across networks/countries | Lower confidence if event/context matches |
| Carrier NAT | Many users share an IP | Do not infer identity from IP |
| Cloud browser/VDI | Client egress resides in a datacenter | Use registered device/workspace context |
| Secure web gateway | Multiple sites exit through one gateway | Recognize gateway per tenant/network policy |
| Inaccurate GeoIP DB | Misassigned coordinates or city | Compare providers/accuracy; do not hard-block |
| Delayed event ingestion | Receipt time differs from event time | Use `event_time` and check timestamp quality |
| Wrong device clock | Inaccurate event time | Use appropriate server-side timestamps |
| User actually travels | User flies or crosses a border | Consider timing, context, and additional auth |

### 10.1. Controlled network allowlists

Organizations can register verified VPN egresses or secure gateways. Allowlists need an owner, tenant scope, expiration date, and audit trail. Do not allowlist an entire ASN or country simply because some legitimate users use that network.

### 10.2. Users who are traveling

If users report travel in advance, the system can record travel context for a bounded period after verifying the account. Users should never be allowed to permanently disable all risk detection. Travel context only adjusts signal interpretation; it does not exempt MFA, session checks, or authorization.

## 11. Combining with other risk signals

Impossible travel is stronger when corroborated by independent signals.

Examples:

- Unseen and unmanaged device;
- Repeatedly denied MFA prompts or push fatigue;
- Recently reset password from an unusual source;
- Refresh token reuse or parallel session cookie usage;
- High-risk ASN/datacenter/proxy;
- Multiple accounts signing in from the same IP in a bot pattern;
- Anomalous post-login actions;
- Recent recovery channel change or authenticator addition on the account.

### 11.1. Combination example

A sign-in from a distant location has low confidence because the IP belongs to a corporate VPN. If the device is registered, passkey verification succeeds, and the network is in the allowlist, the system can allow access while logging context.

Conversely, if the distant location has high confidence, the device is new, login used password-only, and a large data export request follows, policy can require phishing-resistant step-up or block the transaction.

### 11.2. Avoiding double-counting evidence

The risk engine should group signals by root cause:

- Network/location;
- Credential/authentication;
- Device/session;
- Behavior/resource;
- Account lifecycle.

This reduces the chance that one VPN change inflates the score excessively because multiple correlated fields changed at once.

## 12. Selecting actions by risk level

Impossible travel should not always result in locking the account. Actions depend on confidence, anomaly severity, request sensitivity, and ability to perform additional verification.

| Assessment level | Example | Applicable action |
| --- | --- | --- |
| **Weak indicator** | New IP, imprecise geolocation | Log without interrupting user |
| **Moderate anomaly** | Distant locations, but explainable by VPN/network | Monitor, increase logging, or step-up on sensitive actions |
| **High risk** | Distant login with high confidence, new device, weak credential | Require appropriate MFA/passkey, restrict sensitive actions |
| **Very high risk** | Impossible travel plus refresh-token reuse or session hijack indicators | Deny request, revoke related sessions/tokens, and require recovery if needed |

### 12.1. Allow

Allow the request when signals are weak or have credible explanations, while logging per retention policy. Allow does not mean deleting history or disabling the detector.

### 12.2. Monitor

Log events, heighten monitoring, or raise internal alerts without prompting the user. Appropriate when confidence is low or the action carries low risk.

### 12.3. Step-up

Require a method suited to the risk level: passkey/WebAuthn with user verification, security key, or policy-approved MFA. Do not assume SMS OTP is sufficient for every situation. Step-up results must bind to the specific session and action.

### 12.4. Deny or revoke

If multiple independent pieces of compromise evidence exist, deny the action and revoke related sessions/tokens. Do not necessarily lock the entire account permanently; require recovery or support verification. Avoid making it easy for attackers to deliberately trigger the detector to lock out victims.

## 13. Workflow when impossible travel is detected

A processing flow can work as follows:

1. Receive new authentication event and verify principal.
2. Normalize IP from the trust boundary.
3. Look up location and geolocation quality.
4. Compare against a compatible prior event.
5. Compute anomaly score and confidence.
6. Combine device, network, MFA, session, and behavior signals.
7. Evaluate policy for the current action.
8. Allow, monitor, step-up, or deny.
9. Write data-minimized audit events.
10. Notify the user when needed and provide a path to respond if they do not recognize the activity.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Authentication service
    participant R as Risk engine
    participant G as GeoIP provider
    participant P as Policy engine
    participant U as User
    C->>A: Successful login
    A->>R: Send auth event and context
    R->>G: Lookup IP geolocation
    G-->>R: Estimated location + confidence
    R->>R: Compare with prior principal event
    R->>P: Impossible-travel signal + other signals
    P-->>A: ALLOW / MONITOR / STEP_UP / DENY
    alt Step-up
        A->>U: Request appropriate auth method
        U->>A: Authentication evidence
        A->>P: Step-up result and action context
    else Deny
        A->>U: Reject and guide account protection
    end
~~~

## 14. Protecting users and avoiding DoS opportunities

If anyone can send requests from another IP to trigger impossible travel, automatic account-locking policies can be abused to cause denial of service.

### 14.1. Do not lock accounts from a single IP pair

A single signal should generally lead to `monitor` or `step-up`, unless special policy and strong evidence apply. Account locks must rely on multiple signals, attempt limits, and safe unlocking mechanisms.

### 14.2. Safe user notifications

User notifications should state:

- Unusual sign-in activity was detected;
- Approximate time and device/network at an appropriate level of detail;
- What action was taken (e.g., re-authentication required);
- How to report if they do not recognize the activity;
- How to rotate credentials/revoke sessions through official channels.

Do not send raw IPs, exact coordinates, or excessive location data. Do not include phishable login links; instruct users to open the app or official domain themselves.

### 14.3. Helpdesk and recovery

Support staff must not bypass risk flags simply because a caller knows a name, email, or a few public facts. Recovery requires independent verification, auditing, and revoking sessions/credentials if compromise is indicated.

## 15. Privacy and location data governance

IP and location data can reveal workplaces, habits, and user movements. The risk engine must collect only the minimum needed to detect risk.

### 15.1. Data minimization

- Use IP and geolocation only for disclosed security purposes;
- Prefer storing country/region or approximate area instead of exact coordinates when sufficient;
- Separate detailed investigation data from general application logs;
- Do not retain location history indefinitely;
- Restrict access to risk events and audit logs;
- Maintain clear retention, deletion, and access review policies.

### 15.2. Pseudonymization

Use internal subject references or pseudonyms instead of emails/names in the risk pipeline. Only necessary services should map back to real identities. Do not expose raw IPs and subjects broadly on general dashboards unnecessarily.

### 15.3. Transparency and control

Organizations should explain why network/location signals are used, retention periods, and how false positives are handled. Users need a channel to report unrecognized events and request support without supplying excessive extra data.

## 16. Data design and audit events

An event can contain fields such as the following, depending on needs and policy:

~~~json
{
  "event_id": "evt_01JQ8M7K",
  "principal_ref": "usr_ref_417",
  "event_type": "interactive_login_success",
  "event_time": "2026-11-22T08:00:00Z",
  "ingested_at": "2026-11-22T08:00:02Z",
  "session_ref": "sess_ref_82a",
  "client_ip_ref": "ip_ref_91d",
  "network": {
    "asn": 64520,
    "network_type": "corporate_egress"
  },
  "geo": {
    "country_code": "VN",
    "region": "HCMC",
    "latitude_approx": 10.8,
    "longitude_approx": 106.7,
    "accuracy_km": 80,
    "provider": "example_geo_db"
  },
  "device_ref": "device_ref_22",
  "auth_method": "passkey",
  "outcome": "success"
}
~~~

This is an illustrative structure, not a mandatory schema. Do not store coordinates if policy only needs country/region. Actual IPs should be protected or replaced with references/pseudonyms whenever possible.

### 16.1. Detection events

A risk event can store:

- Compared event IDs;
- Elapsed time and estimated distance;
- Confidence and anomaly score;
- Geolocation provider/version;
- Network/VPN context;
- Corroborating signals;
- Policy version and decision;
- Processing actor/service and timestamp.

There is no need to copy the entire raw login payload into the risk event. Reference the restricted-access audit source instead.

## 17. Reference detector pseudocode

~~~text
evaluate_impossible_travel(current_event):
    require current_event.principal_is_verified
    require current_event.type in INTERACTIVE_AUTH_EVENTS
    require current_event.outcome == SUCCESS
    require current_event.event_time_is_trustworthy

    client_ip = resolve_client_ip_from_trusted_proxy_chain(current_event)
    if client_ip is missing or client_ip is private_or_invalid:
        return INSUFFICIENT_LOCATION_EVIDENCE

    current_geo = lookup_geo_with_quality(client_ip)
    if current_geo is missing:
        return INSUFFICIENT_LOCATION_EVIDENCE

    previous = load_recent_compatible_auth_event(
        principal = current_event.principal,
        before = current_event.event_time,
        within = configured_observation_window
    )
    if previous is missing:
        store_event(current_event)
        return NO_COMPARABLE_EVENT

    if not previous.event_time_is_trustworthy:
        return LOW_CONFIDENCE

    delta_hours = hours_between(
        previous.event_time,
        current_event.event_time
    )
    if delta_hours <= configured_minimum_delta:
        return EVALUATE_CONCURRENT_SESSION_SEPARATELY

    previous_geo = lookup_geo_with_quality(previous.client_ip)
    if previous_geo is missing:
        return INSUFFICIENT_LOCATION_EVIDENCE

    distance = haversine(previous_geo.point, current_geo.point)
    min_distance = adjust_for_accuracy_if_available(
        distance,
        previous_geo.accuracy,
        current_geo.accuracy
    )

    anomaly = compare_minimum_travel_speed_and_context(
        min_distance,
        delta_hours,
        network_context,
        principal_type
    )
    confidence = assess_event_time_and_geo_quality(
        previous,
        current_event,
        previous_geo,
        current_geo
    )

    signals = collect_independent_risk_signals(current_event)
    decision = policy_engine.evaluate(
        anomaly,
        confidence,
        signals,
        requested_action
    )

    store_minimized_risk_event(decision)
    return decision
~~~

This pseudocode illustrates logic, not a direct production implementation. You must handle out-of-order events, deduplication, clock skew, multiple sessions, geolocation caching, time-bounded network allowlists, data retention, and differing principal types.

## 18. Special cases requiring dedicated handling

### 18.1. Two nearly simultaneous logins

If two events have nearly identical timestamps in distant locations, do not compute speed by dividing by a near-zero interval. This may indicate concurrent sessions, session sharing, or token hijacking. Route to overlap analysis, session ID, device context, and credential results.

### 18.2. An older event arriving late

An event may reach the risk engine after a newer event due to queues or retries. Sort by `event_time` and handle late arrivals; do not treat ingestion order as travel order. You can re-evaluate the event pair while avoiding duplicate alerts.

### 18.3. A shared account

An organizational account might be used by multiple people from multiple locations. Impossible travel can surface sharing, though the proper fix is issuing individual identities, service identities, or delegated access—not widening thresholds to mask account sharing.

### 18.4. Service accounts and workloads

Workloads can run across multiple regions or shift egress during autoscaling. Never apply human travel thresholds to workloads. Use workload identities, expected regions/networks, deployment metadata, and service-specific policies.

### 18.5. Users after recovery

After account recovery, prior baselines may no longer be trustworthy or may have been poisoned by an attacker. Heighten monitoring for a reasonable period, verify credentials/sessions, and learn new baselines only from high-confidence events.

## 19. Testing impossible travel

Test in authorized environments using simulated IPs, sample geolocation data, and synthetic events. Do not use real personal location data unnecessarily.

| Category | Scenario | Expected outcome |
| --- | --- | --- |
| Baseline | Two valid logins in same region, reasonable gap | No high-risk signal generated |
| Large distance | Two logins in very distant regions within short span, good data | Anomaly signal generated with appropriate confidence |
| VPN | One event traverses a known VPN egress | Lower confidence or apply network policy |
| Corporate gateway | Multiple users appear from one egress | Do not treat them as the same device/identity |
| Mobile network | IP changes on Wi-Fi/mobile handoff | Do not automatically lock account |
| Low accuracy | Country-level geolocation only or large error radius | Do not compute fake precision speed |
| Private IP | Event has only private/loopback IP | Do not geolocate publicly; mark insufficient evidence |
| Forwarded header spoof | Client sends spoofed `X-Forwarded-For` | Proxy trust boundary discards untrusted values |
| Clock skew | Event timestamp skewed or in the future | Lower confidence or skip comparison |
| Late arrival | Older event ingested after newer event | Order by `event_time`, deduplicate |
| Token refresh | Refresh token traverses a different egress | Do not assume user traveled by default |
| Concurrent events | Two near-simultaneous logins in two regions | Route to concurrent/session overlap detector |
| Same session | Same session appears at two IPs | Check session hijack/replay and device context |
| New device | Distant location and new device | Combine signals, trigger per policy |
| MFA success | Passkey UV succeeds on new event | Reduces some risk without erasing all signals |
| MFA fatigue | Multiple pushes denied then one approved | Increase risk; check number matching and user report |
| Service account | Multi-region workload | Apply dedicated workload policy |
| Account sharing | Legitimate multi-device/multi-location organizational use | Use individual identities/delegation instead of infinitely loosening thresholds |
| DoS attempt | Attacker tries triggering signal to lock victim | No hard-lock from a single IP signal |
| Recovery | Recently recovered account signs in from new location | Apply recovery policy and heightened monitoring |
| Privacy | Dashboards/logs display risk events | Expose only minimal location data to authorized viewers |

### 19.1. Invariant checks

- Never treat IP geolocation as exact GPS;
- Never conclude compromise from a single IP pair alone;
- Never treat token refreshes/background requests as login events without justification;
- Never trust forwarded headers from unauthenticated clients;
- Low-quality timestamps and locations must not generate high-confidence alerts;
- Never hard-lock accounts from a single attacker-triggerable risk signal;
- Step-up and authorization are enforced server-side;
- Raw IPs and locations are stored/accessed strictly per retention and privacy policies.

## 20. Common implementation mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating IP location as exact position | Misreports where the user is | Store accuracy/confidence; use approximate descriptions |
| Using ingest time instead of event time | Creates phantom travel from queue delays | Normalize UTC event timestamps |
| Comparing every HTTP request | Background traffic generates false positives | Select proper authentication events |
| Blindly trusting `X-Forwarded-For` | Attackers spoof IPs to trigger or evade detectors | Trust only configured proxy chain |
| Using one speed threshold for everyone | Biased across networks, account types, and regions | Calibrate by data and risk policy |
| Auto-locking accounts on one signal | DoS and false positives | Step-up/monitor; require corroboration for revocation |
| Ignoring VPNs/corporate egresses | Legitimate users get blocked | Maintain network context with owner and expiry |
| Treating refresh tokens as new logins | Backend egress mistaken for user location | Distinguish event types |
| Using email as principal key | Identity collisions | Use verified internal subject IDs |
| Ignoring late events | Duplicate alerts or wrong ordering | Event-time ordering and deduplication |
| Storing location history indefinitely | Privacy risks | Data minimization and retention |
| Sharing policy between workloads and humans | Constant alerts on cloud services | Principal-type-specific policies |
| Letting risk score override action policy | Sensitive actions permitted too easily | Mandatory assurance per action |

## 21. Production checklist

1. **Event semantics:** Compare only meaningful auth events; distinguish login, reauth, refresh, and background activity?
2. **Principal binding:** Events bound to verified subjects, not just emails?
3. **IP trust:** Client IP taken from socket/trusted proxy chain; spoofed forwarded headers stripped?
4. **Geo quality:** Includes provider, version, accuracy/confidence, and network type?
5. **Time quality:** UTC event time, clock skew, late arrivals, and deduplication handled?
6. **Distance model:** Uses estimated distance, accounts for uncertainty, and avoids false precision?
7. **Thresholds:** Calibrated by principal type, network, and risk; has an owner?
8. **Confidence:** Anomaly severity separated from evidence confidence?
9. **Corroboration:** Combines device, MFA, session, token reuse, and behavior without double-counting?
10. **Actions:** Allow/monitor/step-up/deny/revoke have clear criteria and escalation?
11. **DoS resistance:** A single signal cannot easily lock a victim's account?
12. **Session controls:** Can revoke related sessions/tokens and check current authorization?
13. **User communication:** Safe notifications without exposing raw coordinates/IPs, with a reporting channel?
14. **Privacy:** Data minimization, pseudonymization, access control, and retention defined?
15. **Operations:** Metrics for false positives, alert volume, geolocation drift, and provider outages?
16. **Testing:** Tested against VPN, mobile, proxy spoofing, clock skew, late events, concurrent sessions, and workloads?

## 22. Scenario exercise

A learning platform detects an instructor account signing in at 08:00 from Ho Chi Minh City and at 08:15 from an IP geolocated in Europe. The system immediately locks the account for 24 hours. Upon investigation, the user states they are in Vietnam and their laptop is configured with a corporate VPN whose egress is in Europe. At the same time, their mobile app automatically refreshed a token over a cellular network.

**Requirements:**

1. Identify at least **eight reasons** why the impossible travel signal could be wrong or low-confidence.
2. Distinguish interactive login events, refresh tokens, and network egress.
3. Redesign the pipeline for IP trust, geolocation, event-time, and distance calculation.
4. Propose how to incorporate corporate VPNs into controlled network context.
5. Build a policy choosing `monitor`, `step-up`, or `deny` instead of hard-locking from a single signal.
6. Identify additional signals to verify before revoking sessions.
7. Write tests for VPN egress, mobile IP change, spoofed forwarded headers, and late-arriving events.

**Reference guide:** IP is not GPS; VPN egress differs from user location; refresh token is not a new login; use `event_time` and trusted proxy chain; separate confidence/anomaly; combine device/MFA/session signals; never hard-lock an account solely from one IP pair.

## 23. Key Takeaways

- **Impossible travel** is an anomaly signal raised when two authentication events for the same principal have distant estimated IP locations within a short timeframe.
- IP geolocation is only approximate; VPNs, proxies, mobile networks, CGNAT, and corporate egresses produce false positives.
- Select appropriate authentication events, use UTC `event_time`, and extract client IPs from a trusted proxy chain.
- Distance/speed are only estimates; account for accuracy, clock skew, and principal type. There is no universal threshold.
- Separate anomaly score from confidence; combine independent device, MFA, session, token reuse, and behavior signals.
- Choose allow, monitor, step-up, deny, or revoke per risk policy. A single signal should not automatically lock an account.
- Protect privacy through data minimization, pseudonymization, access control, and bounded retention.

Impossible travel is useful when applied as **one signal within risk-based authentication decisions**. Systems must know how trustworthy location data is, what could explain discrepancies, and what response is proportional—the goal is detecting suspicious access while still allowing legitimate users to work over mobile networks, VPNs, and enterprise infrastructure.
