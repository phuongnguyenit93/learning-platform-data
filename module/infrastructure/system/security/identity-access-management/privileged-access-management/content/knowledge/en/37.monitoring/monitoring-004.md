# Atypical location: detecting unusual privileged access locations

## 1. Unusual locations in PAM monitoring

An administrator normally goes through the enterprise remote access gateway to enter PAM, receive time-bound admin privileges, and open a session to a production server. One day, that same identity requests credentials from a network that has never appeared before. The request can still pass authentication if someone else has hijacked a session or authenticator. A new location signal helps operations ask: does this access path fit the user, device, work, and requested privileges?

**Atypical location** is an access location or origin that differs significantly from the approved scope and observed legitimate behavior of an identity. In Privileged Access Management (PAM), monitored events can include admin logins, elevation requests, credential checkouts, secret retrievals, SSH/RDP connections via a broker, or emergency account usage.

"Location" is not merely a country name. It can be an enterprise network zone, VPN egress point, ISP ASN, cloud infrastructure, workload deployment region, or mandatory access route. An origin in the same city that bypasses controlled administration paths may matter more than an origin in another country following the verified workflow.

After this lesson, learners can:

- Distinguish estimated geographic location from network origin and access target.
- Select the right source address when VPNs, reverse proxies, bastions, or session brokers are present.
- Build appropriate baselines for human admins and service accounts.
- Combine new locations with JIT/JEA, devices, target assets, and session evidence to triage alerts.
- Design investigations, time-bound exceptions, and test cases without turning an IP change into a compromise conclusion.

## 2. Identifying exactly what is being observed

### 2.1. Source location vs. target asset location

Source location answers "where did the request originate through?". Target location answers "which system is being accessed?". These are two independent dimensions.

For example, an admin connects from an office network to a server in a data center in another region. The server's region is not the admin's location. Conversely, a workload deployed in a new region still calling an old vault has a source change even though the target is unchanged.

When defining a rule, explicitly document the event type and observation point:

| Observation point | Network source typically seen | What can be inferred | What cannot yet be inferred |
|---|---|---|---|
| VPN/ZTNA gateway | Address connecting to gateway | Entry origin into remote access infra at that time | User's exact physical location |
| PAM portal behind reverse proxy | Proxy peer; possibly proxy-verified origin | External origin if a trusted proxy chain is configured | True origin from an arbitrary client-sent header |
| Session broker | Client connected to broker | PAM session initiation point per broker logs | Human identity if only shared accounts exist |
| Target server | Broker or bastion address | Which admin path the session came from | User's original IP from target network logs alone |
| Vault API | Egress/NAT or API-calling workload | Network origin of secret retrieval | Responsible person if workload identity and deployment metadata are missing |

A rule stating "origin in unseen region" that takes the shared broker's address as the origin will not measure administrator behavior. It primarily measures the broker's location.

### 2.2. Three layers of location information

Data can be separated into three layers:

1. **Observed data:** peer address, verified origin address, entry gateway, event timestamp, device, session ID, and identity.
2. **Enrichment data:** estimated country, ASN, network type, cloud region, corporate VPN label, or admin network zone.
3. **Policy interpretation:** approved origin, new origin, outside deployment region, undetermined origin, or access-route violation.

Keeping these three layers separate avoids storing a conclusion as if it were raw fact. If geolocation data updates, investigators still know what the raw event was and which enrichment version produced the location label.

### 2.3. Unknown origin does not equal malicious origin

Private IPs, missing data, newly allocated address ranges, or origins lacking geolocation records can produce an `UNKNOWN` status. This status needs a dedicated handling branch rather than being automatically converted to "foreign country" or "allowed country".

However, if policy mandates access via a registered admin gateway and logs cannot identify the entry path, the system may still require additional verification. That decision is based on **access-origin assurance requirements**, not on having proven the user is in a dangerous location.

## 3. Collecting the right origin through intermediate layers

### 3.1. Event chain to correlate

A privileged access session may traverse the following chain:

```mermaid
flowchart LR
    A[Admin device] --> B[Remote access gateway]
    B --> C[IdP and PAM portal]
    C --> D[JIT or credential checkout]
    D --> E[Session broker]
    E --> F[Privileged asset]
    B -. connection origin logs .-> G[Monitoring system]
    C -. auth logs .-> G
    D -. entitlements & approvals .-> G
    E -. sessions & recordings .-> G
    F -. target audit .-> G
```

Events must be joined on durable identifiers such as identity-source user ID, PAM request ID, session ID, workload identity, and device ID if available. Display names or shared account names are insufficient to identify who performed an action.

A person may authenticate at the IdP from origin A, then call a privileged API from origin B. Preserve the origin of each action. Do not assign the most recent login's location to all subsequent credential uses.

### 3.2. Do not trust origin headers blindly

Forwarding headers like `X-Forwarded-For` can contain untrusted addresses if supplied directly by clients. Log consumers should only use origins verified by trusted edge components according to the system's specific proxy-chain configuration.

Design must specify:

- Which proxies are authorized to supply origin metadata.
- How external headers are stripped or processed at the edge.
- How trusted hops are determined in the proxy chain.
- Whether direct peer and origin are stored separately for investigation.
- How to detect config changes that suddenly give all users the proxy's IP.

Do not apply a blanket rule like "always take the first IP" or "always take the last IP" across all deployments. Chain semantics depend on routing and how proxies construct headers.

### 3.3. Labeling origin along with confidence

A normalized event should distinguish addresses from origin evidence:

```json
{
  "event_id": "evt-lab-004",
  "occurred_at": "2026-11-20T02:15:00Z",
  "received_at": "2026-11-20T02:15:08Z",
  "event_type": "pam.session.request",
  "actor_id": "id-admin-17",
  "actor_type": "HUMAN",
  "device_id": "device-managed-17",
  "peer_ip": "192.0.2.10",
  "origin_ip": "198.51.100.27",
  "origin_evidence": "VERIFIED_ACCESS_GATEWAY",
  "origin_confidence": "HIGH",
  "source_zone": "REMOTE_EGRESS_B",
  "geo_label": "GEO_B",
  "geo_confidence": "MEDIUM",
  "enrichment_version": "lab-geo-v1",
  "target_id": "db-prod-01",
  "target_tier": "CRITICAL",
  "requested_role": "db-maintainer",
  "jit_request_id": "jit-lab-204",
  "pam_session_id": "session-lab-104"
}
```

This is synthetic data. Addresses are documentation ranges, while `GEO_B` and `REMOTE_EGRESS_B` are custom labels for this lab; they are not real geolocation results for those IPs. Network-origin confidence and geographic-location confidence are also not the same value: one can be certain of the connecting IP yet only approximate the region.

Do not place passwords, secrets, tokens, or sensitive session contents into location-enrichment events. Store only necessary references to access-controlled evidence repositories.

## 4. Why IPs and geography can mislead

Public IPs usually represent an Internet egress point or intermediary. They do not guarantee the user's physical location. Common cases include:

| Situation | Effect on location signals | Rule design consequence |
|---|---|---|
| Corporate VPN changes egress point | Many users simultaneously shift to a new region | Correlate with confirmed infrastructure changes; avoid treating each account as an independent incident |
| NAT or shared provider networks | Multiple devices share an IP | Do not use IP as the sole identifier for a person or device |
| Mobile networks or dynamic IPs | IPs and sometimes region labels change | Prioritize device, network origin, and behavior over requiring static IPs |
| Inaccurate or stale geolocation data | A legitimate source is mislabeled geographically | Store enrichment version; verify further before high-impact decisions |
| Centralized bastion/session broker | Target sees only the broker's IP | Capture session initiation origin at the right layer and join by session ID |
| Threat actor routing near the user | Geography looks familiar | Familiar location is insufficient to dismiss other alerts |
| Workload failover or egress change | Service account appears from a new region | Cross-check deployments, workload identity, and approved region lists |

Proxy, VPN, or hosting labels are also enrichment data subject to error and lag. Do not treat cloud-provider usage as automatic proof of attack. Evaluate whether that origin fits the identity type and approved access route.

Do not use city as a default session-termination condition if data quality is insufficient. In many environments, admin network zones, access gateways, and device identities produce clearer operational signals than estimated coordinates.

## 5. Building identity-appropriate baselines

### 5.1. Distinguish allowed set from previously seen set

These two datasets serve different purposes:

- **Approved scope:** network zones, gateways, or deployment regions approved by policy for a specific identity and action type.
- **Observed baseline:** legitimate origins observed over a defined historical period.

A previously seen origin can still violate policy. Conversely, a new origin can be valid if within approved scope and backed by a verified change request. Never automatically expand the allowed list simply because an address succeeded many times.

Baselines should draw from events assessed as sufficiently trustworthy: verified sessions, approved infrastructure changes, or confirmed legitimate activity. Events under investigation, blocked behaviors, and unverified origins must not automatically become "normal" merely through repetition.

### 5.2. Human identities

For administrators, a baseline can examine the combination:

```text
actor_id + action class + target environment
    -> valid access gateway
    -> verified origin zone
    -> familiar managed device
    -> approved schedule and work type
```

Do not build tiny per-combination baselines if history is sparse. Use tiers: individual when data is sufficient, operational peer group sharing the same duties when individual data is sparse, and finally general organizational policy. Every conclusion must note which tier it relied upon.

New team members or newly provisioned admin accounts enter a **cold start** state. "No history yet" should not be scored identically to "clear deviation from verified history". During this phase, approved-origin enforcement, managed devices, least privilege, and JIT carry more value than data-starved behavioral anomaly scores.

### 5.3. Service and workload identities

Service accounts do not go on business trips. Their baselines must bind to workloads and runtime environments:

- Workload identity or machine-specific authentication mechanism.
- Registered clusters, deployment regions, and egresses.
- Secret paths and actually required privilege types.
- Activity windows and frequencies matching the job.
- Verified rollouts, scale-outs, or failovers.

For example, a pipeline normally fetches secrets from two CI environment egresses. The same identity appearing from outside CI regions warrants investigation, even if the IP geolocates to the same country as the CI cluster.

Do not evaluate a shared account as a single human to compute travel distance. If actions cannot yet be tied to an actual human or workload, record the attribution limitation and improve identity mapping first.

### 5.4. Choosing the unit of comparison

Exact IP matching is sensitive to network changes. Country matching can be too coarse. Use tiered levels with clear roles:

| Unit | Suited to detect | Limitations |
|---|---|---|
| Managed IP or network range | Stepping outside a specific approved route | Requires updates on infra changes; unsuitable for arbitrary dynamic IPs |
| Entry gateway or source zone | Bypassing standard admin paths | Requires trustworthy infrastructure metadata |
| ASN/network type | Shifting from corporate network to another origin class | ASNs are broad and do not identify users |
| Estimated country/region | Major geographic differences | Subject to inaccuracy and VPN/proxy effects |
| Cloud region/workload cluster | Workloads running outside deployment scope | Requires proper workload identity and deployment metadata linkage |

Keep both the exact origin and aggregated labels together for investigation. Do not assume an arbitrary subnet is "corporate network" without inventory and approval.

## 6. Separating detection types before scoring severity

### 6.1. New origin without a policy violation

An identity accesses from a source zone absent from its baseline, yet still goes through an approved gateway using a managed device. This may be a legitimate change. Rules can emit an investigative signal or require step-up authentication depending on operation sensitivity.

Do not wait for multiple occurrences to record the first instance. Conversely, alerting every minute for the same session creates noise. Appropriate grouping keys and suppression intervals are needed.

### 6.2. Origin violating approved scope

For example, production admin accounts must enter via admin gateway A, yet a credential checkout request appears directly on channel B. If path evidence is trustworthy, this is an **access policy violation**, even if the geographic location is familiar.

Policy at enforcement points can deny new requests or require verification before granting privileges. Distinguish this enforcement decision from behavioral alerts so investigators understand why the action was blocked.

### 6.3. Impossible travel or concurrent sessions

Two events for the same person in two distant regions within a short time may suggest session hijacking or credential sharing. However, VPNs, centralized egress points, tokens used through intermediary services, and geolocation errors can produce similar patterns.

An illustrative calculation is:

```text
estimated_speed = distance_between_two_estimated_points / time_between_two_events
```

Consider this calculation only when both origins have sufficient geolocation quality, resolve to the same person, use normalized event times, and have a positive time delta. The result does not prove the person physically moved at that speed; it measures inconsistency between two network observations.

No default speed threshold fits every organization. Rules must be calibrated to actual access architecture. When locations are shared VPN exit points, the calculation may be meaningless for human movement.

### 6.4. Insufficient location data

Missing origin addresses, delayed logs, or lost gateway mappings create visibility gaps. Emit a separate data-quality signal and determine impact on entitlement-granting decisions.

Do not turn a log-pipeline outage into hundreds of compromised-account conclusions. Likewise, do not silently label missing-data origins as trusted just to maintain login success rates.

## 7. Combining location with entitlements and PAM evidence

Location is only one dimension. Priority should reflect **anomaly strength**, **evidence confidence**, and **potential consequences**.

Context raising handling urgency includes Tier-0/high-tier assets, broad admin privileges, reusable credentials, unmanaged devices, recent authenticator changes, missing matching JIT requests, or sensitive actions occurring in-session.

Context supporting legitimate explanation includes verified egress changes, approved on-call schedules, right device for the actor, and scope-matched JIT. These are not exemptions from all inspection. A valid JIT request does not prove every action inside the session is legitimate.

| Signal combination | Example assessment | Actions to consider |
|---|---|---|
| New origin; managed device; right gateway; matching JIT | Difference needing explanation with supporting evidence | Record, verify change, or step-up auth per policy |
| Out-of-scope origin; production admin secret checkout | High-impact violation if origin evidence is reliable | Deny new requests per policy, open investigation, assess issued credentials |
| Two inconsistent origins; new device; active sensitive session | Multiple independent signals raising suspicion | Prioritize investigation, verify via trusted channel, execute controlled containment |
| Many users change origin simultaneously after confirmed gateway change | Likely shared infrastructure cause | Group events, verify change, then update mappings appropriately |
| Workload calls vault from outside deployment region; no rollout | Machine identity deviating from operational scope | Verify workload, restrict new call paths, assess retrieved secrets |
| Break-glass account from new origin | Needs rapid response due to emergency nature and high privileges | Verify emergency trigger, responsible person, scope, and session evidence |

These are design options, not a mandatory severity table for every enterprise. Any scores must be explainable via specific signals; avoid an opaque total score that hides which factors drove the decision.

### JIT/JEA and location monitoring support each other

JIT limits privilege duration; JEA limits permitted operations within design scope. Location monitoring adds questions about access origin and session consistency. When an unusual origin is detected, further privilege grants can be paused, re-verification required, or new sessions restricted per policy. Never grant broader privileges for "investigation convenience".

For break-glass, response plans must account for preserving system recovery capability. Do not automatically lock all emergency accounts solely over an uncertain geo label. Every usage still requires monitoring, an accountable owner, and post-event review.

## 8. Processing flow and illustrative pseudocode

An operable design separates normalization, enrichment, policy checks, baseline comparison, correlation, and response decisions. Separating steps helps investigate why a rule fired or why it did not.

```text
function inspect_privileged_event(event, policy, baselines):
    if not is_supported_privileged_event(event):
        return NO_MATCH

    normalized = normalize_event(event)
    if already_processed(normalized.event_id):
        return DUPLICATE

    origin = resolve_origin_with_trusted_provenance(normalized)
    if not origin.has_required_evidence:
        emit_data_quality_signal(normalized, "ORIGIN_NOT_VERIFIED")
        apply_origin_assurance_policy_if_required(normalized, policy)
        return NEEDS_ORIGIN_CONTEXT

    context = enrich_origin_and_load_access_context(normalized, origin)
    findings = []

    if violates_approved_source_scope(context, policy):
        findings.add("SOURCE_SCOPE_VIOLATION")

    baseline = baselines.for_identity_and_action(context)
    if baseline.has_sufficient_trusted_history:
        if is_new_source_context(context, baseline):
            findings.add("ATYPICAL_LOCATION")
    else:
        findings.add("LIMITED_HISTORY")

    if context.actor_type == HUMAN:
        previous = find_eligible_previous_event(context)
        if eligible_for_location_consistency_check(previous, context):
            if location_sequence_is_inconsistent(previous, context):
                findings.add("LOCATION_SEQUENCE_ANOMALY")

    if findings.is_empty:
        record_monitoring_decision(context, "NO_LOCATION_FINDING")
        return NO_LOCATION_FINDING

    exception = find_scoped_unexpired_exception(context, findings)
    decision = assess_with_privilege_device_and_session_context(
        context, findings, exception, policy
    )
    emit_or_group_signal_with_reasons(context, findings, decision)
    execute_only_preapproved_response(decision)
    return decision
```

This is pseudocode, not an API or syntax of a specific product. `NO_LOCATION_FINDING` only means this rule found no location anomaly, not an overall assessment that the session is safe. `LIMITED_HISTORY` is a missing-data context, not a violation severity by itself.

An exception applies only to approved signals and actions. It must not bypass device checks, disable logging, or erase session evidence.

### Handling time, late events, and duplicates

Location-sequence comparisons must use occurrence time (`occurred_at`), not merely ingestion time (`received_at`). Late-arriving logs can make arrival order differ from occurrence order.

Define correlation windows, acceptable lag, conclusion-update mechanisms for late events, and clock synchronization across components. Events with missing or untrusted timestamps must carry a data-quality label. Never compute speed when the time delta is zero or negative.

Deduplicate using stable keys from log sources when available. Group alerts by identity, session, and detection type within an appropriate interval, while keeping separate sessions or assets with different consequences if merging would obscure impact scope.

## 9. Investigating an atypical location alert

### Step 1: confirm what triggered it

Read the rule's detection reasons: new origin, out of scope, inconsistent location sequence, or missing trusted origin. Check rule and baseline versions. Identify whether the observed location is original IP, VPN egress, broker, or target.

If the data source itself is wrong, classify accurately as a pipeline or mapping bug. Never close an alert as "user confirmed normal" without fixing the system error that prevented origin attribution.

### Step 2: link identity to session and entitlements

Cross-check identity ID, device, auth events, JIT requests, approvals, credential checkouts, session ID, and target asset. Determine whether privileges were actually granted or only requested.

For shared accounts, locate PAM records mapping the checkout user to the target session. For workloads, verify machine identity and approved deployments rather than asking where a human is "located".

### Step 3: look for an evidence-backed explanation

Check gateway changes, failovers, travel schedules, on-call rosters, or deployment changes. A valid explanation must match timestamp, identity, device, origin, and work scope; merely having a ticket name is insufficient.

If contacting the user is needed, use known channels aligned with organizational process. Never send verification requests or secret-submission instructions through the suspect session itself. Never ask users to share OTPs, passwords, or tokens to prove identity.

### Step 4: assess scope and execute response

Check which sessions remain active, which privileges have not expired, which secrets were retrieved, which assets were accessed, and which actions occurred. Separate measures blocking new requests from measures addressing already-issued privileges or credentials.

Options may include requiring step-up re-authentication via appropriate methods, pausing new JIT grants, revoking active privileges, terminating sessions, invalidating related auth sessions, or rotating affected credentials. Choices must follow playbooks, evidence, and operational impact.

Logging out of a portal does not guarantee all checked-out credentials lose validity. Revoking a token also does not automatically close all independent sessions on target assets. Check validity at each relevant layer and confirm response outcomes in logs.

### Step 5: retain evidence and close conclusion

Save references to raw logs, timestamps, sessions, approval requests, rule versions, enrichment data, and response actions. If session recordings exist, preserve them per organizational retention and access-control mechanisms; avoid copying session contents broadly into alert tickets.

Conclusions should distinguish true incidents, new legitimate behavior, policy violations without compromise evidence, and data errors. Each leads to different actions: incident response, updating approved scope, process reminders, or fixing the pipeline.

## 10. Designing exceptions and updating baselines

A location exception is useful when sufficiently narrow and time-bound. For instance, an admin approved to work through an alternate egress during gateway maintenance. An exception should specify at least:

```yaml
exception_id: ex-lab-021
actor_id: id-admin-17
allowed_source_zone: REMOTE_EGRESS_B
entry_gateway: gateway-admin-secondary
allowed_action: pam.session.request
allowed_target_group: maintenance-staging
valid_from: '2026-11-20T01:00:00Z'
valid_until: '2026-11-20T05:00:00Z'
approval_ref: change-lab-031
owner: access-operations
effect: reduce_location_novelty_notification
logging_required: true
```

This is an illustrative design schema, not a configuration to deploy directly into a product. The exception above only reduces novelty notifications for the new origin within the specific scope; it does not permit access to other asset groups, bypass JIT, or disable in-session behavioral alerts.

Avoid exceptions like "allow any IP in the same country", "ignore alerts for this admin account permanently", or "do not monitor service accounts". When an exception expires, the rule must return to normal processing. Test before, during, and after the validity window.

A long-term infrastructure change may require updating approved scope and origin mappings. Behavioral baselines update via defined processes with provenance and traceability. Never learn directly from an alerting session before that session is confirmed legitimate; doing so risks normalizing malicious actor behavior.

## 11. Practice lab with synthetic data

### 11.1. Input policies and baselines

Assume a lab environment has these rules:

- `admin-17` normally uses managed device `device-17` via `gateway-admin-primary`, origin `CORP_EGRESS_A`.
- Production admin access must pass through an approved admin gateway with JIT matching asset, role, and duration.
- `job-backup` is a workload permitted to fetch secrets only from `WORKLOAD_ZONE_1` or `WORKLOAD_ZONE_2`.
- `admin-new` was recently granted privileges and lacks sufficient personal history.
- An approved gateway change applies to the operations team within a specific window. Outside that window, that change cannot exempt alerts.

Zone labels below are conventions defined for the lab. The lab performs no real IP geolocation and connects to no production systems.

### 11.2. Event set and expected outcomes

| Event | Observation | Expected detection | Additional checks needed |
|---|---|---|---|
| E1 | `admin-17`, `CORP_EGRESS_A`, familiar device and gateway, valid JIT | No location finding in this scenario | Other behavioral rules remain active |
| E2 | `admin-17`, new origin `REMOTE_EGRESS_B`, valid gateway, managed device | New origin relative to baseline | Does an exception match full scope and timeframe? |
| E3 | `admin-17`, same geo label as E1 yet request went outside mandatory gateway | Scope or access-route violation | Origin evidence and whether credentials were issued |
| E4 | Two events for `admin-17` in two distant regions shortly apart; both are shared VPN egresses | Do not conclude impossible physical travel automatically | Pre-VPN origin and identity/device consistency |
| E5 | `job-backup` fetches secret from `WORKLOAD_ZONE_3`, no deployment change | Origin outside approved workload zone | Workload identity, deployment version, retrieved secrets |
| E6 | `admin-new` via right gateway, managed device, no history yet | Cold start context | Enforce origin and JIT policies; do not assume personal baseline |
| E7 | Client sends arbitrary origin header; no confirmation from trusted proxy | Insufficient origin evidence | Emit data-quality signal and enforce origin-assurance policy |
| E8 | Many admins switch to new egress exactly during verified gateway change | Recognize shared cause | Verify mapping, change scope, and any sessions outside scope |
| E9 | Duplicate of E2 re-sent with same event ID | Do not emit additional independent alert | Deduplication mechanism and linkage to processed record |
| E10 | An older event arrives after a newer event | Order and evaluate by occurrence time | Latency, correlation window, ability to update conclusions |

### 11.3. Lab execution

1. Represent events in memory or an internal rule-testing tool without real credentials. Record both occurrence time and ingestion time.
2. Build origin mappings from trusted lab data. Keep peer, origin, zone label, and origin evidence separate.
3. Implement or trace three branches: outside approved scope, new origin vs. baseline, missing origin evidence.
4. Add correlation with device, JIT, target asset, and session. Record reasoning behind decisions rather than a score alone.
5. Run E1–E10 sequentially; verify duplicates do not multiply alerts and late events do not create negative time calculations.
6. Apply an exception for E2 in a narrow window, then re-test with an out-of-scope asset and post-expiration timestamp. Those latter two cases must not receive the exception.
7. Simulate E5 confirmed as a valid failover. Update scope or baseline only after approval evidence; retain initial decision for auditability.
8. Describe the response if E3 already led to credential checkout: block new issuances, identify affected credentials, assess rotation need, and verify effectiveness on target.

Outputs should include the normalized event table, detection reasons, recommended actions, missing evidence, and exception handling results. Completing the lab does not require locking real accounts or terminating live sessions.

## 12. Measuring monitoring quality

The operational goal is reliable detection and timely response, not higher alert volume. Metrics should tie to clear scope:

| Metric | Question answered | Interpretation notes |
|---|---|---|
| Rate of privileged events with verified origin | Is data sufficient to evaluate location? | Denominator must be event types actually needing origin, per access channel |
| Log ingestion latency | How near real-time does the system see? | Separate occurrence time from ingestion time; check source clocks |
| Confirmed-issue alert rate | How many investigated alerts yielded useful findings? | Compute only on concluded set; a small sample does not represent the whole |
| Rate of alerts from mapping/egress errors | Is noise coming from data or behavior? | Fix shared root cause instead of adding per-account exceptions |
| Time to detect and time to handle | How long for operations to know and act? | Define start point, end point, and late-arriving log impact |
| Overdue or overly broad exceptions | Are noise-reduction mechanisms creating gaps? | Check owner, scope, expiration, and actual usage |
| Controlled test results | Do rules recognize designed scenarios? | Lab results do not prove all real-world misses have been measured |

Do not infer miss rates merely from low alert volume. Evaluating detection capability requires test sets, authorized simulations, or independently labeled events. Rules can run in observe-only mode before enabling high-impact responses, then be calibrated with evaluated real data.

## 13. Evidence, privacy, and maintenance

Employee access locations can be sensitive information. Collect only the granularity necessary for protecting privileged access, restricting viewers and retention periods per organizational policy. Collecting GPS or tracking personal movement is unnecessary to solve PAM access-origin monitoring in this lesson.

Decision logs should include event ID, session ID, data sources, enrichment version, rule version, baseline used, applied exceptions, and response references. Separate permissions for evidence viewers, rule editors, and exception approvers to prevent someone from granting themselves monitoring exemptions.

Rules also require maintenance when changing VPNs, gateways, brokers, egress ranges, cloud architectures, or workload identity mechanisms. After each relevant change, trace the origin path across every layer and re-run tests for spoofed origins, missing origins, cold starts, late logs, and expired exceptions.

Never overwrite raw logs when fixing mappings. Maintain explainability for both the decision at detection time and re-evaluation outcomes after data enrichment.

## 14. Design mistakes to avoid

- **Equating IP with a human:** multiple people share NAT, one person uses multiple exits. Connect identity, device, and session.
- **Using target location as source location:** which region a server or broker sits in does not determine where the user is.
- **Trusting geolocation absolutely:** location is estimated data; high-impact decisions need proportional evidence.
- **Substituting history for policy:** a frequently appearing origin does not automatically hold access authorization.
- **Learning immediately from suspect sessions:** risks normalizing bad behavior in baselines. Require sufficiently trusted data and confirmation workflows.
- **Evaluating humans and workloads identically:** humans change work locations; workloads must match deployment scope and machine identity.
- **Letting exceptions disable all monitoring:** exceptions must have scope, owner, expiration, and still retain evidence.
- **Assuming valid MFA or JIT clears all suspicion:** they are important signals yet do not prove every session action is permitted.
- **Mass-terminating sessions over egress changes:** identify shared infrastructure causes and operational impact.
- **Closing alerts without evaluating issued credentials:** privileges may remain valid outside the portal; verify down to target assets.

## 15. Self-check questions

1. The target server sees only the broker's IP. Where else must logs come from to analyze session initiation location? Why are target logs alone insufficient?
2. An admin accesses from a new IP yet uses the right gateway, device, and JIT request. What evidence helps distinguish a legitimate change from a hijacked session?
3. Why can an origin in the same country still violate PAM policy? Give an example involving mandatory access routes.
4. Two events appear in two distant regions five minutes apart. Before calling it impossible travel, which data conditions must be verified?
5. A service account appears from a new region during failover. How should baselines and approved scope be handled to support operations while keeping control?
6. What should a rule do when a client sends an arbitrary origin header that no proxy has verified? Why must header values not be treated as real locations?
7. When an alert leads to confirming credential exposure, why may ending the portal session be insufficient? At which layers must response effectiveness be verified?
8. An exception allowing a new origin has expired yet the rule still suppresses notifications. Where is the bug, and which test case would catch it?

A good design answers three questions for every alert: **which origin was observed with what confidence, how that origin differs from what is allowed or legitimate behavior, and which elevated privileges are affected**. Connecting these three parts to session evidence and response workflows makes atypical location a useful signal in privileged access control.
