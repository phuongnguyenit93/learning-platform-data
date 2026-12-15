# New network signal: accessing from a new network in account recovery

## 1. What does the new network signal tell us?

In an account recovery flow, the **new network signal** indicates that the network context of a request has never appeared before, or is no longer considered familiar, when compared against the valid history the system maintains for that account.

For example, a user typically signs in from a home network and mobile network in Vietnam. A request to reset MFA appears from a network provider never previously recorded. This is a change that merits evaluation, though it does not prove the request is fraudulent: the user may have just lost their phone, traveled for work, or enabled a VPN.

In the account recovery module, this signal serves three roles:

1. Provide additional context when a user requests a password, MFA, or passkey reset.
2. Help select the appropriate verification strength and abuse-mitigation measures.
3. Help recognize notable changes between steps within the same request.

Network signals do not prove account ownership. OWASP explicitly states that IP or location can be a risk signal, but does not replace an authentication factor; combining a password with a familiar IP does not constitute MFA. [Source: OWASP — Multifactor Authentication](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#source-ip-address).

Therefore, both of the following conclusions are unsafe if based solely on network context:

- "New network, so this is definitely an attacker."
- "Familiar network, so the requester is definitely the account owner."

## 2. Defining "new" clearly by level

An IP address, a routing address range, and a network operator are different concepts. Collapsing all of them into a single boolean flag easily causes the system to both miss risk and hinder legitimate users.

| Comparison level | Example of what is observed | Limitation |
| --- | --- | --- |
| Specific IP | Current address is not in qualifying history | Dynamic IPs can change frequently |
| Address group or policy prefix | Request arrives from a different address block | Block size does not equate to one person or one household |
| ASN | Request originates from a previously unseen autonomous system | One ASN can serve vast numbers of people, locations, and connection types |
| Estimated country | Database maps the current IP to another country | Network-derived inference, not proven physical location |
| Estimated network type | Residential, mobile, hosting, or intermediary service | Classification may be wrong, missing, or outdated |

**ASN**, short for Autonomous System Number, identifies an autonomous system in Internet routing. It can be useful for grouping observations by network operator, but it is not a user identifier.

An explainable design keeps features separate:

```text
ipNovelty
prefixNovelty
asnNovelty
countryNovelty
networkClassification
sourceReliability
baselineStatus
```

Example:

```text
ipNovelty      = NEW
asnNovelty     = SEEN
countryNovelty = SEEN
```

This result means the specific address has not appeared in the considered history, whereas the ASN and estimated country have been seen. It is different from all three being new.

These levels can depend on one another. Changing the Internet egress path can simultaneously change IP, ASN, and estimated country. They should not automatically be treated as three independent pieces of fraud evidence.

### 2.1. Situations that legitimately change networks

Users may:

- Switch from Wi-Fi to mobile data.
- Use a workplace computer to recover an account after losing a phone.
- Travel for work, move homes, or switch ISPs.
- Turn on a VPN when connecting over public networks.
- Go through a corporate proxy or experience an ISP egress shift.
- Use IPv6 with temporary addresses that rotate over time.

Conversely, many people can share the same public IP through NAT or CGNAT. Attackers can also appear from the same corporate network, the same VPN service, or a compromised device. "IP seen before" only describes observation history; it grants no recovery authority.

## 3. Collecting the source address from the right trust boundary

### 3.1. The address seen by the application may be a proxy address

A common path is:

```mermaid
flowchart LR
    U[Browser or app] --> E[CDN or edge proxy]
    E --> L[Load balancer]
    L --> A[Recovery API]
    A --> N[Normalize network observation]
    N --> F[Compare against qualifying history]
    F --> P[Recovery policy]
```

If the API reads the connection's peer address from the load balancer, all users may appear to come from the same internal network. If the API arbitrarily reads values from client-sent headers, an attacker can spoof a familiar IP.

Therefore, the system needs a clear contract across hops:

- Which proxies are permitted to supply origin address information?
- Does that proxy overwrite or append to the header?
- Can the API be reached directly to bypass the proxy?
- Which component is responsible for determining the final source address?
- When the forwarding chain is invalid, how is the result marked?

The application should only accept network context established by trusted components over controlled transport and service identity. A header bearing a name similar to an internal header does not automatically become trusted data.

### 3.2. Do not mechanically pick the first or last header element

Suppose a chain looks like:

```text
X-Forwarded-For: client-claimed, observed-client, trusted-proxy
```

The meaning of each segment depends on how proxies process the chain. The leftmost element may be client-supplied; the rightmost element may just be an intermediate proxy.

No "always take the first element" rule fits all architectures. The direct peer must be checked, applying the algorithm matching the trusted proxy list and the infrastructure's header-writing contract.

NGINX provides dedicated directives to specify trusted sources and how forwarded addresses are interpreted: `set_real_ip_from`, `real_ip_header`, and `real_ip_recursive`. When recursive processing is enabled, address selection depends on the configured trusted addresses. Read the exact semantics before applying them to a specific topology. [Source: NGINX — ngx_http_realip_module](https://nginx.org/en/docs/http/ngx_http_realip_module.html).

A configuration declaring every Internet source allowed to supply replacement addresses destroys the trust boundary. Likewise, blocking direct access to the API is part of the design, not merely string manipulation on headers.

### 3.3. Separating observations from self-reported data

Fields like the following must not be used directly as network evaluation results:

```json
{
  "clientIp": "192.0.2.18",
  "knownNetwork": true,
  "networkRisk": "LOW"
}
```

If they arrive from a browser-submitted body, the requester can alter them. The backend must construct the network observation itself from the established request context. Self-reported data can be logged separately if needed by business logic, but must never be promoted to a safety conclusion.

Illustrative addresses in this article are for documentation and do not represent real ISPs or systems.

## 4. Normalizing before comparing

Directly comparing IP strings can create false "new" results. In particular, the same IPv6 address has multiple equivalent textual representations.

The normalizer should handle:

- Parsing addresses with an appropriate library instead of checking only with regular expressions.
- Storing or comparing a consistent binary representation.
- Stripping ports according to the input format.
- Having an explicit policy for IPv4-mapped IPv6 addresses.
- Distinguishing the real source address from intermediate infrastructure addresses.
- Rejecting or flagging invalid data rather than silently replacing it with a default address.

Valid parsing only confirms syntax. It does not prove the source providing the address is trustworthy.

### 4.1. Prefixes must carry their definition

If the system groups addresses by prefix, the grouping rule and rule version must be recorded. One should not assume an IPv4 /24 or IPv6 /64 corresponds to one user, one device, or one location.

A wide prefix reduces volatility but lumps many sources together. A narrow prefix retains more granularity but is prone to flagging normal shifts as anomalous. Appropriate sizing also depends on network type and feature purpose.

Also distinguish:

- **Routing prefix:** obtained from routing data or metadata providers.
- **Product-chosen grouping prefix:** a technical rule for comparison.

These two types must not be swapped while keeping the same feature name.

### 4.2. Network metadata has timestamps and versions

Mappings from IP to ASN, country, or network type can change when upstream datasets update. Therefore, an observation should carry:

```text
observedAt
sourceResolutionVersion
enrichmentDatasetVersion
enrichmentStatus
normalizationVersion
```

When comparing a new observation against old history, avoid mistaking a dataset version change for the user actually switching networks. Retained eligible observations can be recomputed under the same version, or comparison limits can be flagged when that is not possible.

## 5. Building a history that is hard for attackers to poison

### 5.1. Observation history and qualifying baseline are two separate sets

If every request adds the network to a familiar list, an attacker only needs to send multiple requests before attempting recovery. After a while, their network becomes "seen".

Separate:

| Dataset | Contents | Purpose |
| --- | --- | --- |
| Raw observations | Succeeded, failed, pending, or rejected requests | Investigation and abuse detection |
| Qualifying baseline | Observations meeting defined trust criteria | Novelty comparison for the account |
| Pending review observations | Activity lacking enough grounds to enter baseline | Awaiting verification or investigation |

Qualifying criteria must tie to independent evidence of legitimate activity, authentication strength, and incident context. One correct password entry may not suffice in a system where stolen passwords are the primary threat.

Do not automatically add a network to the baseline just because:

- A recovery code was successfully sent.
- The requester opened a link in an email.
- An old cookie is present whose trustworthiness has not been checked.
- The request waited long enough.
- Another risk score happened to be low.

### 5.2. Baselines must have expiration and provenance

A legitimate observation from years ago is not necessarily still useful. The baseline needs time and item-count limits, along with attributes such as:

```text
accountId
networkFeatureType
normalizedValueOrProtectedKey
firstQualifiedAt
lastQualifiedAt
qualifyingEventRef
assuranceContext
baselinePolicyVersion
revokedOrDisputed
```

If a session is later determined to have been used by an attacker, observations arising from that session need a way to be removed from the baseline. Updates must retain provenance so explainability is not lost.

No single time window fits all products. Daily users differ from users who access a service a few times a year. Balance adaptation to new habits against the risk of keeping stale observations.

### 5.3. Having no baseline does not mean a bad network

A new account, a low-activity account, or an account whose history retention expired may have no qualifying baseline. The result should reflect that rather than assigning "suspicious new network" by default.

Similarly, account A's baseline must not become account B's baseline merely because they share a corporate email domain, IP, or shared device.

## 6. Representing results with uncertainty

Each comparison should support at least three outcomes:

| Value | Meaning |
| --- | --- |
| `SEEN` | Value appeared in an active, comparable baseline |
| `NEW` | Reliable observation and eligible baseline exist, but value has not appeared |
| `UNKNOWN` | Insufficient data or insufficient data reliability to conclude |

`UNKNOWN` should include reasons, such as:

- `NO_QUALIFIED_BASELINE`
- `UNTRUSTED_FORWARDING_CONTEXT`
- `ENRICHMENT_UNAVAILABLE`
- `BASELINE_EXPIRED`
- `INCOMPATIBLE_DATASET_VERSION`

`ipNovelty=NEW` may be computable while `asnNovelty=UNKNOWN` because the ASN lookup service is down. Do not discard all valid results just because one component is missing.

Example of a server-generated feature record:

```json
{
  "requestId": "rr_network_003",
  "observationId": "netobs_82",
  "observedAt": "2026-11-23T10:20:00Z",
  "sourceReliability": "TRUSTED_EDGE",
  "baselineStatus": "AVAILABLE",
  "baselineVersion": 18,
  "ipNovelty": "NEW",
  "asnNovelty": "SEEN",
  "countryNovelty": "UNKNOWN",
  "reasonCodes": [
    "COUNTRY_ENRICHMENT_UNAVAILABLE"
  ],
  "featurePolicyVersion": "network-novelty-v2"
}
```

This record describes observation and comparison results. It is not yet a decision authorizing a password change, MFA removal, or new passkey registration.

## 7. From network features to recovery decision

### 7.1. Put evidence conditions before context signals

A sound policy can apply this order:

1. Identify the action: password reset, MFA replacement, passkey replacement, or recovery channel change.
2. Check whether the evidence provided by the requester satisfies the requirements for that action.
3. Verify whether the network data source and each comparison result are sufficiently reliable.
4. Combine network signals with independent indicators, such as recent security changes or abusive behavior.
5. Select the handling path and privilege scope.

A familiar network must not compensate for missing evidence. Nor does a new network automatically render strong evidence worthless.

Some illustrative outcomes:

| Context | Interpretation | Possible handling path |
| --- | --- | --- |
| New IP, familiar ASN, old authenticator still verified valid | Likely just a dynamic IP change | Proceed per evidence requirements and current policy |
| New ASN, new device, recovery email recently changed | Multiple changes needing joint evaluation | Request additional evidence, hold, or route for review per policy |
| Familiar network, but only knows public personal info | Lacks proof of ownership | Do not approve recovery |
| ASN lookup failed, but reliable IP observation exists | Partial metadata missing | Use valid data portion and prescribed fallback path |
| Cannot resolve source IP due to proxy boundary failure | Unreliable network observation | Mark data unreliable; do not infer low risk |
| Same IP sending many requests to many accounts | Source-scoped abuse indicator | Rate-limit flow and assess behavior while evaluating per-account evidence |

This table is a design example, not a universal threshold standard. The final decision must depend on policy and account impact level.

### 7.2. Avoid double-scoring the same change

Suppose a user turns on a VPN. New IP, new ASN, and new estimated country may all trigger from one cause. If each flag adds a large independent penalty, legitimate users will be over-penalized.

Policies can be structured by group:

- Network egress change group.
- Authentication evidence group.
- Security-info change group.
- Automation or abuse behavior group.
- Data quality group.

Grouping does not mean ignoring individual features. It clarifies relationships and limits treating correlated indicators as multiple separate proofs.

Conversely, a familiar network should not grant a "safety bonus" large enough to override alerts about a reused recovery code or an unauthorized full MFA replacement.

### 7.3. Do not use service errors as a security downgrade path

If the network metadata service fails, converting `UNKNOWN` into `SEEN` creates a control bypass. Yet treating every data error as fraud and locking users out also causes widespread outages.

Define controlled degradation paths:

- Keep results that can still be computed.
- Use approved snapshots if within freshness limits.
- Require another approved verification method.
- Temporarily hold sensitive actions if mandatory conditions are missing.
- Report infrastructure errors to operational channels rather than labeling them user fraud.

Fallback paths must not emerge accidentally because a developer caught an exception and returned a "safe" default value.

## 8. Pseudocode separating observation, comparison, and decision

The following model helps avoid overloading a single `isNewIp()` function:

```text
evaluateNetworkContext(requestContext, accountId, action, now):
    source = resolveSourceAtTrustedBoundary(requestContext)

    if source is not reliable:
        features = unknownFeatures("UNTRUSTED_FORWARDING_CONTEXT")
        return features

    address = normalizeAddress(source.address)
    baseline = loadQualifiedBaseline(accountId, now)
    metadata = lookupNetworkMetadata(address, boundedDeadline)

    features = newFeatureRecord(
        observationId = source.observationId,
        observedAt = now,
        sourceResolutionVersion = source.version,
        baselineVersion = baseline.version
    )

    features.ipNovelty = compare(
        address,
        baseline.qualifiedIpValues,
        availability = baseline.ipAvailability
    )

    features.asnNovelty = compare(
        metadata.asn,
        baseline.qualifiedAsnValues,
        availability = combine(
            metadata.asnAvailability,
            baseline.asnAvailability
        )
    )

    features.countryNovelty = compare(
        metadata.country,
        baseline.qualifiedCountryValues,
        availability = combine(
            metadata.countryAvailability,
            baseline.countryAvailability
        )
    )

    recordObservationWithoutPromotingBaseline(features)
    return features


compare(value, qualifiedValues, availability):
    if availability is not usable:
        return UNKNOWN with reason

    if value is in qualifiedValues:
        return SEEN

    return NEW


decideRecovery(action, verifiedEvidence, networkFeatures, otherSignals):
    require mandatoryEvidenceFor(action, verifiedEvidence)

    return applyVersionedPolicy(
        action,
        verifiedEvidence,
        networkFeatures,
        otherSignals
    )
```

This is pseudocode illustrating separation of responsibilities, not complete runnable code. `compare` returns `NEW` only when both the current value and corresponding baseline are eligible for comparison.

Design invariants to preserve:

- `accountId` is resolved and checked on the server.
- Metadata lookup deadlines must be bounded so external services cannot hang requests indefinitely.
- Recording an observation does not mean promoting it to the baseline.
- Recovery decisions require verified evidence, never self-asserted verification flags.
- Results must retain versions so decisions remain explainable later.

Promoting data into the baseline should be a separate, conditional step tied to legitimate activity outcomes. Never let a baseline-read query simultaneously mutate the baseline with unverified requests.

## 9. Tracking network context across multiple steps of the same request

A recovery flow can span sending a code, entering a code, registering a replacement authenticator, and confirming completion. The network may change during that interval.

### 9.1. Changing IP does not automatically invalidate a token

A recovery token proves authority within the scope issued by the system. An IP is not a secret and can change legitimately. Hard-binding every token to the initial IP can break users switching between Wi-Fi and mobile data.

Instead of treating source address as a token's sole identity factor, you can:

- Bind tokens to account, request, purpose, expiry, and usage status.
- Record network observations at sensitive steps.
- Apply policy when context shifts significantly.
- Require re-evaluation or extra evidence when warranted.

If a product enforces network binding for a specific scenario, there must be a rationale, scope, and safe continuation path when the network changes. Never assume IP is a stable user identifier.

### 9.2. Re-evaluating before high-impact actions

A request can be initiated from a familiar network and completed from different infrastructure after a token is stolen. Hence, evaluating the network only at the initial step misses mid-flow changes.

At the moment of registering a replacement authenticator, the system can read:

```text
initialObservationRef
latestObservationRef
approvedEvidenceRefs
accountSecurityVersion
policyVersion
requestState
```

Then check whether conditions remain valid. If a context change renders the previous approval invalid, the system needs a mechanism to revoke temporary authority or return the request to re-evaluation. Decisions must be checked server-side before applying changes.

Re-evaluation must work alongside concurrency handling: prevent one process from using an old approval while another process has canceled or updated the request state.

### 9.3. Avoiding infinite verification loops

Mobile network users can change IPs repeatedly. If every new IP forces restarting the entire recovery flow, the system creates a loop that is hard to complete.

This problem can be reduced by:

- Distinguishing specific IP changes from ASN or network-type changes.
- Accounting for already verified and still valid evidence.
- Scoping re-evaluation to the operation being performed.
- Not discarding valid verification results merely because of a minor network shift.
- Providing an alternative path if the user no longer holds the requested authentication method.

The system must still protect sensitive actions, while clearly stating which conditions require redoing which steps.

## 10. End-to-end examples

### Scenario A: User loses phone and uses a new network

Lan normally signs in from home. After losing the phone holding her MFA, she uses a library computer to recover her account.

Observations show:

```text
ipNovelty      = NEW
asnNovelty     = NEW
countryNovelty = SEEN
baselineStatus = AVAILABLE
```

Lan still has a backup code stored separately. The system checks the code per the account's verification mechanism and recovery policy, then combines other signals to decide.

The library network is new context, not proof that Lan is lying. If policy requires additional verification, the system chooses a method feasible when a phone is lost. Simply demanding that Lan enter a code from the lost MFA app will not resolve the situation.

After completion, the library network does not automatically become a "safe network" for all future access. Whether any observation enters the baseline still follows separate criteria.

### Scenario B: Familiar network but insufficient evidence

A request arrives from a company's public IP where the account has signed in many times. The requester knows the account owner's name and phone number but lacks valid recovery evidence.

The result may be `ipNovelty=SEEN`, yet the request still fails eligibility. Sharing the same public IP does not prove the same user; personal details could be leaked or known by a coworker.

### Scenario C: Proxy misconfiguration makes all requests look identical

After an infrastructure change, the Recovery API only sees the load balancer's address. If the evaluator keeps using this address as the user IP, hordes of requests appear as "familiar network".

This is an observation-quality failure. Mark or disable the unreliable feature portion, use the prescribed fallback path, and fix the infrastructure bug. Do not insert the load balancer address into every account's baseline.

### Scenario D: Attacker tries to pre-warm a network

An actor sends recovery requests to the same account from one IP over several days. None of the requests prove ownership.

The attempts can be useful for abuse detection, but they do not qualify to become a valid baseline. When the actor keeps sending requests, the IP appearing in logs does not make it a trusted source.

## 11. Combining anti-abuse and data protection

### 11.1. Distinguishing novelty from activity volume

"Network is new to the account" and "source is sending too many requests" are two different features.

An IP may be new to an account yet send only one legitimate request. A familiar IP may suddenly send thousands of requests across many accounts. Abuse rate limiters need to look across account, source, request, delivery channel, and system capacity scopes.

Limiting solely by IP can penalize users behind shared NAT and miss distributed attacks. Limiting solely by account can be abused to lock victims out of recovery. Combine scopes and provide quota-recovery policies.

An anonymous request from a new network should not automatically disable the entire account. Incident-driven account protection decisions require separate grounds to avoid turning the recovery endpoint into a denial-of-service tool.

### 11.2. Avoiding unnecessary exposure of network profiles

Network data can reveal habits and relationships across activities. Designs should specify:

- The purpose of each stored field.
- How long the data must be retained.
- Which people or services are permitted access.
- The granularity required for decisions and investigations.
- How expired data is removed and protection keys managed.

If only equality comparison is needed, consider comparison keys generated with HMAC using a system-managed secret key. Raw hashes of IPv4 do not guarantee anonymity because the address space can be enumerated. HMAC does not make data completely anonymous either; key management, usage scope, and accompanying metadata still matter.

Do not use a single global comparison key that inadvertently enables cross-tenant or cross-purpose tracking. Truncating addresses, prefix grouping, or encryption each carry trade-offs and must fit the comparison needed.

Decision logs can prioritize:

```text
requestId
observationRef
featurePolicyVersion
baselineVersion
noveltyStates
dataQualityReasons
decisionReasonCodes
```

If full IPs are needed for investigation, store them in a separately controlled store. Never log recovery tokens, OTPs, or authentication secrets alongside network observation logs.

### 11.3. Monitoring effectiveness across user groups

A policy can create more friction for mobile network, VPN, or shared-network users. When evaluating operational effectiveness, distinguish these groups and separate data errors from fraud indicators.

Useful metrics include the `UNKNOWN` rate, requests requiring extra verification due to network changes, completion rate of legitimate users, and confirmed takeover incidents with reliable investigation outcomes.

Do not treat every blocked request as a prevented attack, nor every completed request as legitimate. Outcome labels may be missing or delayed; keep that limitation in mind when interpreting metrics.

## 12. Common design mistakes

| Mistake | Problem caused | Better design approach |
| --- | --- | --- |
| Trusting IP in request body | Requester chooses their own network to look familiar | Construct observation from trusted infrastructure boundary |
| Taking first header element in all topologies | May pick a client-injected value | Interpret based on peer, trusted proxies, and forwarding contract |
| Using load balancer IP as user IP | Every account looks like the same network | Define address roles clearly and monitor source quality |
| Comparing IPv6 strings only | One address can be treated as multiple new addresses | Normalize with a library and consistent representation |
| Treating ASN as a user identifier | Lumps vastly different sources together | Keep ASN as a bounded context feature |
| Adding every request to baseline | Attackers poison history | Promote only qualifying observations to baseline |
| Using expired baseline as current | Conclusions rely on stale data | Check timestamps, provenance, and version |
| Coercing missing data to "seen" | System errors create security downgrade paths | Use `UNKNOWN` with reasons and fallback policy |
| Summing IP, ASN, country as independent proofs | Amplifies a single network egress change | Consider dependencies and group signals |
| Familiar network allows skipping recovery evidence | Attackers on the same network gain access | Keep evidence requirements independent of context |
| IP change restarts all steps | Mobile users struggle to complete | Evaluate change by impact and still-valid evidence |
| Evaluating network only at start of flow | Misses changes before authenticator replacement | Re-evaluate at sensitive points per policy |

## 13. Self-check questions

1. When a person switches from Wi-Fi to mobile data, which features can change? Why should all of them not be lumped into "fraud"?
2. Why can a header containing a syntactically valid IP still be untrustworthy?
3. If an account does not yet have a qualifying history, how do `NEW` and `UNKNOWN` differ?
4. How can an attacker poison the baseline using unverified requests?
5. What decisions can a familiar network support, and what evidence can it never replace?
6. If the ASN service fails while the source address remains trustworthy, what portion of information should the system retain?
7. How can you detect a token being used from a new context without forcing every user to keep the same IP?
8. Why is an IP appearing in logs many times insufficient to make that IP part of a valid baseline?

A useful new network signal must be able to answer "new relative to which history, at which network level, based on which source, and with what certainty". Subsequent account recovery decisions still require appropriate evidence, clear privilege scoping, and explainable policy.
