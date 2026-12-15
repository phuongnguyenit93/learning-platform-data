# Location-Based Policy Conditions

## 1. Location Is an Additional Condition, Not Identity

A location-based policy condition uses location or network path information to participate in access decisions. In PAM, this condition can restrict activating production grants to a defined administrative ingress, require step-up authentication when connecting outside expected scope, or block an action when required location data is insufficient.

For example, an engineer who already holds diagnostic privileges must still connect via an allowed administrative path before opening a session to a sensitive host. Request approval does not automatically waive network conditions; conversely, traversing an allowed network does not automatically create administrative privileges.

NIST SP 800-207 states that no implicit trust is granted based solely on physical location, network location, or device ownership. [NIST — Zero Trust Architecture](https://csrc.nist.gov/pubs/sp/800/207/final)

In PAM design, location should answer a scoped question:

> For this action and resource, which location signal must be present, which source is trusted, and which outcome is permitted?

Do not simplify the question to "Is this IP trustworthy?" and reuse the answer for every user, every device, and every kind of privilege.

This lesson belongs to the Authorization chapter, combining location conditions with resource inventory, least privilege, JIT/JEA, vaults, session monitoring, and evidence. Configurations below are reference models, not syntax of any specific product.

## 2. Different Meanings of Location

| Location Type | What Does It Describe? | What Must Not Be Inferred |
|---|---|---|
| Observed source IP | Network point from which a component sees the request arriving | Exact physical location or individual identity |
| Named network location | A governed, named set of network ranges | All devices inside the set are safe |
| Country/region inferred from IP | Classification based on network address data | The user is physically standing in that region |
| Device-reported location | Data provided by device mechanisms per trust model | Client self-assertion suffices as evidence |
| Private network path | Request traverses a specific endpoint, network, or channel | Right workload or right user |
| Resource location | Region, site, or environment of the resource | Current location of the caller |

Microsoft Entra Conditional Access uses network signals such as public IPv4/IPv6 addresses, named locations, and country/region classifications; sources and usage depend on configuration. [Microsoft — Conditional Access network assignment](https://learn.microsoft.com/en-us/entra/identity/conditional-access/concept-assignment-network)

An important design point is naming data accurately. A `location=office` field is insufficient if it is unclear whether it means office egress IP, a managed device, or verified geographic location.

### 2.1. Resource Location and User Location Do Not Substitute for Each Other

A database in region A may receive requests from a broker in region B, while the engineer is elsewhere. These three locations must be distinguished in policy and audit.

A condition restricting the region where an API is called does not confirm where the user is located. Similarly, accessing via an in-country gateway does not prove the user's physical location or where all data is processed.

If there are specific requirements on where data is stored or processed, describe and verify them with appropriate controls. Do not infer compliance solely from the login user's GeoIP.

### 2.2. Observed Location Can Change

A device may switch from Wi-Fi to cellular, a VPN may shift egress, infrastructure may fail over, and addresses may be reassigned. A good condition states which changes matter and when the system re-evaluates.

Not every IP change proves compromise. Still, an old allow result should not persist indefinitely when policy requires current context.

## 3. Set Objectives by Action and Risk

Before creating IP lists, identify what action is being protected.

| PAM Action | Example of Using Location |
|---|---|
| View personal request status | May allow broader scope with appropriate authentication |
| Activate production grant | Require allowed administrative path plus MFA and device posture |
| Read credential value | May need stricter conditions than brokered session open |
| Edit strong policies or roles | Consider admin context, fresh authentication, and authority |
| Open or resume session | Check observed source at the corresponding connection-receiving point |
| Export recordings | Consider data scope and suitable receiving path |

Not every action needs the same conditions. Differences must be deliberate policy decisions, not the result of an API forgetting to check.

A clear objective might be:

> Allow activating production diagnostic grants only when the user connection is observed through an approved administrative ingress, the device meets conditions, authentication is sufficiently fresh, and the grant remains valid.

This objective does not claim the ingress is the sole proof of the user. Nor does it claim the system knows their exact physical coordinates.

For vendors, a separate remote access path can be prepared with individual identities, sponsors, scope, and duration. Do not open an entire partner network range and assume everyone inside it may use any administrative account.

## 4. Identifying the Right Observation Point

### 4.1. Each Component Sees a Different Source

A typical access path:

```mermaid
flowchart LR
    U[User and endpoint] --> V[VPN / egress / proxy]
    V --> E[Administrative ingress]
    E --> P[PAM policy and portal]
    P --> B[Session broker]
    B --> T[Target resource]
    I[IdP] --> P
```

Along this path:

- The IdP may see the login source.
- The ingress sees the connection entering PAM.
- The PAM backend may see only the reverse proxy as its peer.
- The broker sees the user's connection source per deployment protocol.
- The target resource usually sees the broker as the connecting party.

Thus, "source IP" in target logs may be the broker IP, not the user's endpoint IP. Policy must not treat those two facts as equivalent.

Define which data is used for each decision. For instance, checking user location at activation may rely on the ingress observation, while restricting broker-to-target traffic relies on the private network path between broker and target.

### 4.2. Context from the IdP May No Longer Be Current Context

An authentication result may rest on pre-existing SSO. If a user changes networks after logging in, location at authentication and location when calling PAM can differ.

PAM needs the timestamp and provenance of the data, not just a country string or a "trusted" label. Newly issued tokens also do not prove location was freshly re-observed unless the integration contract guarantees it.

Do not use "user's latest location" as context for all sessions. One person can have multiple devices and concurrent sessions; observations must bind to the exact interaction and relevant object.

### 4.3. Requests Traversing Intermediary Services Need a Separate Model

An automation calling the vault or a cloud service calling an API on behalf of a workload may not carry the initiator's network context. Policies designed for interactive users should not be applied mechanically to every service-to-service call.

For example, AWS notes that `aws:SourceIp` is absent when requests pass through VPC endpoints; some network context is also not preserved across service calls. Appropriate condition keys must be used while accounting for key availability. [AWS — Global condition context keys](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_policies_condition-keys.html#condition-keys-sourceip)

Absence of a key is not a reason to drop all conditions for services. Clear policy branches are needed for the exact principal, call path, and evidence types the platform actually supplies.

## 5. Proxy Headers Have Value Only Within a Trust Chain

A backend behind a proxy may receive `Forwarded` or `X-Forwarded-For`. These headers can contain client information, yet are not self-authenticating evidence.

RFC 7239 notes that `Forwarded` can be modified by nodes along the path, including the client; trustworthiness requires evaluating proxies and securing connections between components. [IETF RFC 7239, Section 8.1](https://datatracker.ietf.org/doc/html/rfc7239#section-8.1)

In the PAM model, ingress design must clarify:

1. Which proxies are permitted to assert source context.
2. How the backend authenticates the proxy peer or connection path.
3. How client-sent headers are stripped, overwritten, or handled at the trust boundary.
4. By which rules multi-proxy chains are resolved.
5. Whether direct requests to the backend are accepted.
6. How policy behaves when the chain is invalid or data is missing.

Do not simply take the first element of a header list and treat it as the true client. Also do not mark all private addresses as trusted proxies merely because they reside on an internal network.

Use source-resolution mechanisms configured to match actual topology. Whenever adding load balancers, CDNs, gateways, or failover paths, re-verify the observation chain rather than assuming results remain unchanged.

### Trust Boundary Example

Suppose only administrative ingress E is permitted to supply observations to the PAM backend. When receiving a request from a peer other than E, the backend does not use a self-asserted header to construct `source_location=approved_network`.

When the peer is E and trust is verified, the backend still trusts only the context E is responsible for establishing. E forwarding an unvalidated header directly from the client does not make that data trustworthy.

When passing context across services, protect origin, integrity, purpose, and transaction binding per chosen protocol. A JSON string with `verified=true` does not by itself meet those requirements.

## 6. IP, NAT, VPN, and Limits of GeoIP

### 6.1. One IP Can Represent Many Subjects

Corporate egress, VPNs, NAT, and proxies can place many users behind the same public IP. An allowed IP does not tell which of them holds administrative privileges.

Therefore, policy must combine location with identity, permissions, device, and grants. Audit also needs session/tunnel references or appropriate bindings rather than conflating all events sharing an IP into one person.

A VPN egress allowlist indicates a connection traversed a given point. It does not prove the endpoint is secure, the user still works for the organization, or all subsequent sessions are recorded.

### 6.2. VPN Changes the Meaning of Network Location

A remote person may route through an office egress. GeoIP then reflects the egress rather than that person's physical location.

If policy genuinely requires only the governed network path, this aligns with the goal. If policy demands physical location, using the same IP signal and claiming compliance misstates its meaning.

Do not name a condition "user is at headquarters" when it actually checks only the headquarters egress IP.

### 6.3. GeoIP Is Inferred Data

Country or region classification depends on mapping datasets, update schedules, and routing. New addresses, mobile networks, proxies, or ISP changes can yield unexpected results.

Design needs an `unknown` state and handling behavior. Do not turn `unknown` into an allowed country; nor treat every discrepancy as definitive proof of compromise.

Signals like rapid region changes or simultaneous sessions from different locations can aid assessment. They must be cross-checked against VPNs, egresses, and user context before concluding.

### 6.4. Device-Provided Location Also Needs a Trusted Source

Coordinates or place labels from a client require appropriate collection, authentication, freshness, and device-binding mechanisms. Do not use arbitrary coordinates submitted by an app as a verified attribute.

Collect only the granularity serving the goal. If policy only needs to know the entry path was governed, continuously storing detailed coordinates may be unnecessary.

## 7. Handling IPv4, IPv6, and Network Lists

An environment may use both IPv4 and IPv6. Configuring only one address family can produce inconsistent behavior across connection paths.

Technical design requires:

- Parsing addresses with format-aware mechanisms.
- Matching CIDRs by network address, not string prefix.
- Normalizing equivalent representations per chosen rules.
- Separating addresses from ports or header syntax.
- Handling missing, invalid, and supported address forms.
- Testing both direct and proxied connection paths.

Illustrative network list:

```yaml
network_location_ref: approved-admin-ingress-v4
owner_ref: network-security-team
classification: administrative_egress
ranges:
  ipv4:
    - 198.51.100.0/24
    - 203.0.113.0/24
  ipv6:
    - 2001:db8:100::/48
lifecycle:
  review_required: true
  changes_require_authorization: true
```

These ranges are strictly for documentation illustration, not real corporate networks, and must not be copied to build production allowlists. The YAML structure is also not directly applicable product configuration.

Lists require an owner, purpose, and lifecycle. When an enterprise changes ISPs or VPN egresses, update primary, backup, and decommissioned paths alike.

An old range no longer under control can become a condition-granting path for another party. "Previously an office network" is insufficient to keep it in the allowed set forever.

## 8. Combining Location with Privileges, MFA, and Grants

An expression of intent for activation might be:

```text
Allow activate_grant when:
    subject is appropriately authenticated
    AND has permission to activate this grant
    AND grant belongs to exact subject, resource, and scope
    AND grant remains active
    AND location observation has an accepted source and sufficient freshness
    AND network location belongs to allowed administrative set
    AND device and authentication level meet requirements
    AND mandatory broker/recording is ready
```

This describes intent. When implementing, clearly define policy order and combining, explicit denies, exceptions, and missing-attribute behavior. Do not infer an engine shares exact semantics simply by looking at a similar expression.

### 8.1. Three States to Distinguish

| Location Outcome | Example | Handling Under the Model |
|---|---|---|
| Known and allowed | Valid observation belonging to governed ingress | Continue checking remaining conditions |
| Known and not allowed | Valid observation outside set for this action | Deny or follow defined workflow |
| Unknown/unusable | Missing source, malformed data, or too stale | Do not yet permit the action requiring that condition |

`Unknown` does not necessarily lock every function. The system might still allow viewing instructions or request status if policy permits. However, do not drop a mandatory condition merely because data could not be collected.

### 8.2. Step-Up Does Not Replace Every Network Condition

If the requirement is "must traverse administrative ingress," a user completing MFA outside the ingress does not satisfy that requirement.

Another policy may allow access outside governed networks when raising authentication assurance and meeting additional conditions. That is a separate, approved design branch, not an automatic fallback for the first branch.

Nor should MFA be waived simply because an IP is on an allowlist. An actor using an endpoint inside that network still needs to prove identity per governance policy.

### 8.3. Separate Policies for Principal Types

An interactive user, a workload, and a broker may have different location sources. Policy must determine principal type and execution path from authoritative evidence, not self-declared client labels.

In particular, do not let every request labeled "internal service" bypass conditions. Service branches need clear principals, permissions, resources, and connection paths.

## 9. Example: Opening a Session Through an Administrative Ingress

### 9.1. Context and Objective

An on-call engineer needs to read service status and operational logs on a production application host. The grant allows only a diagnostic profile, forbidding password reading or file transfer.

The organization wants users to traverse a controlled administrative ingress. Policy does not claim to know the engineer's physical location. The target host accepts connections only from the broker per network design.

Conditions:

| Item | Illustrative Value |
|---|---|
| Actor | Individual identity issued the grant |
| Resource | Application host A in payments production |
| Network observation | Supplied by trusted ingress |
| Network location | Within active administrative egress set |
| Device | Meets administrative profile |
| Authentication | Required level and fresh at activation |
| Grant | Activate from 09:00 until before 09:10 |
| Session | Maximum 20 minutes, absolute limit 09:30 |
| Evidence | Mandatory recording and audit linkage |

Times are on the same day in UTC+07:00; these durations are arbitrary for the example.

### 9.2. Valid Flow

1. Engineer traverses an allowed administrative path and authenticates.
2. Ingress establishes the observation per topology and trust configuration.
3. PAM checks observation provenance, timestamp, and binding to the exact interaction.
4. PAM resolves grant and resource, checking permissions and conditions.
5. Broker opens session with exact profile and uses credentials via vault integration.
6. Audit retains references from actor, observation, and decision to grant/session.
7. Target account or JEA mechanism constrains diagnostic tasks.

Suppose the session starts at 09:05; the duration deadline is 09:25, before the absolute limit of 09:30. Passing location checks does not extend that deadline.

### 9.3. Illustrative Decision Data

```yaml
authorization_context_ref: authz-remote-diagnostic-518
subject_ref: principal-oncall-17
grant_ref: grant-diagnostic-518
resource_ref: payments-app-prod-01
operation: open_brokered_session
location_context:
  observation_ref: ingress-observation-884
  observer_ref: approved-admin-ingress-01
  observed_at: "2026-11-26T09:04:58+07:00"
  meaning: network_source_at_pam_ingress
  network_location_ref: administrative-egress-v4
  classification: allowed
decision:
  policy_ref: production-session-location-v3
  result: allow
  obligations:
    - use_diagnostic_profile
    - use_approved_broker
    - require_recording
    - do_not_disclose_target_credential
```

This describes server-side state, not a payload for clients to populate. The `classification: allowed` field has meaning only if produced from an actual verification source and process.

### 9.4. Branches Requiring Explicit Handling

| Scenario | Outcome Under the Model |
|---|---|
| Valid IP but actor has no grant | Deny session open |
| Valid grant but observation outside allowed set | Do not permit activation via routine branch |
| Client self-sends header with allowlisted IP | Do not use as verified observation |
| Backend sees only broker IP | Do not call it the user's endpoint location |
| IdP has stale location while current ingress differs | Check source and freshness per policy, do not reuse stale result |
| Observation passes but recorder fails | Do not automatically open direct session |
| User swaps resource outside grant | Deny even though location did not change |

## 10. Re-Evaluating When Connections or Context Change

### 10.1. Checking at Login Does Not Cover the Whole Lifecycle

Policies can be evaluated at different points:

- Login or receiving federation results.
- Creating requests or activating grants.
- Opening sessions, reconnecting, or switching channels.
- Reading secrets or performing subsequent sensitive actions.
- Receiving risk or network change events.
- Periodic re-evaluation if infrastructure supports it.

State explicitly which points are actually enforced. Do not call a condition "continuous" if IP is checked only at login.

### 10.2. Act Only on Observable Changes

A person can change physical locations while still traversing the same egress. An existing session may also generate no new network events visible to PAM.

Therefore, do not promise detection of every real-world move solely from source IP. If objectives require a specific re-evaluation level, matching signal sources, event channels, staleness limits, and enforcement capabilities are needed.

If the system observes a reconnect from a non-compliant source, it can block reconnects or require a new flow per policy. Do not reset grant durations or skip authentication to rejoin an old session.

### 10.3. Blocking New Uses and Closing Old Sessions Are Two Different Things

When location no longer meets conditions, policy may require preventing new actions, re-evaluating, or terminating affected sessions. Define scope and enforcement capability per channel.

Issuing a broker close command does not prove background tasks on the target stopped. Revoking a grant does not automatically invalidate already-disclosed passwords. Depending on the model, handle sessions, temporary privileges, and credentials separately.

Keep "requested," "pending," and "confirmed" states distinct. Do not report all access terminated simply because the policy engine just returned deny.

## 11. Caching, Policy Changes, and Network List Changes

### 11.1. Do Not Cache an Allow Result Too Broadly

A result allowing subject S to open a session to host A from context C should not allow that subject to read secrets of host B or operate in another tenant.

Caches must key on data meaningful to the decision: subject, action, scope, grant, observation context, expiration, and applicable policy version. Do not use a table of "this IP is permitted" to replace all authorization.

When a condition's validity is shorter than cache TTL, cached results must not extend that condition.

### 11.2. Changing Named Locations Can Be a Privilege Change

Adding a range to the administrative network set can open access conditions for many people and resources. Permission to edit lists should therefore be viewed as a capability affecting authorization.

Require owners, reasons, changers, versions, and blast radius. Sensitive changes may require multi-party controls or JIT limits per organizational design.

Someone with a pending request should not edit a named location to get their own request accepted.

### 11.3. Failover Must Be Rehearsed

A backup gateway or egress may use different addresses. If uninventoried, policy may block operators during an incident.

Handle this by preparing and testing backup paths within allowed boundaries. Do not solve it by allowlisting every network or disabling conditions across all of production.

When rolling back configurations, avoid restoring ranges previously revoked due to loss of control. An old configuration is not automatically a safe current state.

## 12. Exceptions, Travel, and Break-Glass

Someone authorized to work remotely or travel may need a context-update process. That does not necessarily require adding hotel IPs or cellular networks to a broad shared allowlist.

One can provide a controlled remote admin path, issue time-bounded per-subject/scope exceptions, or use an alternative policy branch meeting risk objectives. These options must specify signal sources and enforcement conditions.

Exceptions should include:

- Affected subject, device, and resources.
- Permitted actions and remaining mandatory conditions.
- Reason, authorizing party, and duration.
- Evidence, alerts, and revocation method.
- Handling when expired or work completes.

Do not use client-declared "urgent" flags to waive all location constraints. If break-glass exists for network or IdP outages, prepare a dedicated path with distinct identity, scope, duration, and post-review.

A location exception also does not permit reading secrets, changing roles, or skipping recording. Each capability still requires its own permissions and conditions.

## 13. Audit, Investigation, and Sensitive Data

A decision event should help answer:

| Category | Data to Link |
|---|---|
| Actor | Verified subject, device/session reference if any |
| Observation | Observation point, source meaning, timestamp, and reference |
| Classification | Named location or inference result with needed dataset version |
| Privileges | Role/assignment, request, grant, and resource |
| Decision | Policy version, outcome, passed or missing conditions |
| Enforcement | Broker/session reference, obligations, and outcome |
| Changes | Context change events, revocation, and confirmation |

Do not store merely `location trusted=true`. That label fails to show trusted according to which source, when, for which action, and against which network list.

For GeoIP or risk signals, audit should reflect their inferred nature. A `country changed` log is not by itself a conclusion that the user traveled or the account was compromised.

IP addresses, proxy chains, and location data can be sensitive. Limit collection detail to purpose, read access, exports, and retention per process. Do not record detailed coordinates if decisions need only network path classification.

Do not log tokens, cookies, passwords, or private keys to "prove origin." Use references to verified events and protect the evidence store.

Signals such as repeated blocks, unusual ingress paths, or allowlist edits should be reconciled against planned network changes, failovers, and on-call personnel. Monitoring is useful when it preserves context rather than merely counting denials.

## 14. Common Mistakes and Lab Practice

| Mistake | Why Is It Insufficient? | Adjustment |
|---|---|---|
| Office IP so skip MFA | Network does not prove identity | Combine authentication and action-based privileges |
| GeoIP equals exact physical location | Proxies, VPNs, and inferred data exist | Record exact meaning and signal limits |
| Trust any X-Forwarded-For | Clients or untrusted hops can influence it | Establish trust boundary and proper source resolution |
| Configure only IPv4 | Different behavior on IPv6 | Inventory and test both paths |
| Backend sees broker so everyone has valid location | Confuses intermediary peer with endpoint | Separate observations per hop |
| Unknown so skip condition | Loses control when data is missing | Define behavior for actions requiring that signal |
| Login passed location so keep forever | Context can change or go stale | Define re-evaluation checkpoints |
| Fresh MFA replaces all network conditions | Authentication does not create required network path | Design deliberate policy branches |
| Add backup network without review | Widens conditions for many privileges | Govern named locations as privileged changes |
| Denied means all sessions stopped | Decision differs from revocation outcome | Confirm each enforcement layer |

For practice, build a lab model with a controlled ingress, simulated PAM or test environment, and a resource without production data. Choose an action requiring location, such as opening a diagnostic session with a time-bounded grant.

Describe observation sources, proxy trust rules, allowed network sets, MFA/device conditions, and missing-data behavior. No spoofing campaigns or real-system edits are needed to complete the exercise.

Test cases: valid source; out-of-set source; client-declared header; IPv4/IPv6; changed proxy peer; stale IdP location; brokered request; expired grant; unavailable recorder; and reconnect from a non-compliant path.

For each case, record separately the location classification result, authorization decision, and enforcement outcome. Output must demonstrate that location signals narrow access by context without being mistaken for identity, proof of a secure device, or blanket administrative permission.
