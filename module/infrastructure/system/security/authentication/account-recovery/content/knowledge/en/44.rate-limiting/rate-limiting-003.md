# Per network rate limit

## 1. What does "per network" mean?

**Per network rate limit** is traffic limiting based on the network source of a request, such as an IP address or a CIDR prefix. In account recovery, this layer helps curb a single source from generating excessive requests to send emails, send SMS, guess codes, or consume processing resources.

For example, one machine continuously calls the forgot-password feature with thousands of different email addresses. Per-account limits alone may be insufficient because each account is called only once. A shared budget for the network source helps detect and throttle that traffic.

However, an IP address does not equate to a person, device, or account:

- Many people may share a public IP via NAT, proxy, or VPN.
- One person may change IPs when switching Wi-Fi, mobile networks, or VPNs.
- An IPv6 device may use multiple addresses within the same prefix.
- An attacker may distribute requests across many networks.

Therefore, network-based rate limiting is an anti-abuse layer, not proof of account ownership. It must work alongside limits by account, destination, challenge, and overall system cost.

## 2. Choosing the network entity to count

| Entity | Meaning | Strengths | Limitations |
| --- | --- | --- | --- |
| IPv4 /32 | A single IPv4 address | Throttles a specific source | May be a shared address for many people |
| IPv6 /128 | A single IPv6 address | Identifies traffic at address level | Easily spread across multiple addresses in the same network |
| CIDR prefix | A group of addresses sharing a leading prefix | Aggregates some address-rotation behavior | May group unrelated users together |
| ISP group or ASN | Large infrastructure scope | Useful for campaign analysis | Too coarse to treat as one user by default |
| Source via verified proxy | Network boundary reliably observed | Fits systems behind CDN or gateway | Depends on correct proxy-chain configuration |

A prefix used for rate limiting is a **policy grouping**, not automatic proof of administrative control or identity for the addresses inside it.

Do not assume every IPv4 /24 or IPv6 /64 needs the same fixed ceiling. Prefix width must be chosen from network models, operational data, and acceptable false-positive rates.

RFC 7421 analyzes the common role of the /64 boundary in IPv6 architecture. It is a document on network addressing, not a mandate that application rate limiters must use /64 in every situation. [Source: RFC 7421](https://www.rfc-editor.org/rfc/rfc7421.html).

## 3. Threat model of per-network rate limiting

| Abuse pattern | Why a simple limiter fails | Remediation direction |
| --- | --- | --- |
| Rotating IPs within the same prefix | Each address gets a fresh counter | Combine appropriate address and prefix limits |
| Using multiple independent networks | No single source exceeds its ceiling | Add per-account, per-destination, and aggregate budgets |
| Spoofing IP headers | Server uses client-supplied data | Resolve source via a trusted proxy chain |
| Calling multiple endpoints with shared impact | Each route has its own counter | Group related routes into action families |
| Exhausting shared network budget | Real users behind the same NAT are denied | Tier responses and protect valid continuation paths |
| Creating excessive counter keys | State store fills up or churns | Bound resources, retention, and edge handling |
| Hitting origin directly | Bypasses limits at CDN | Protect origin ingress and enforce inside the service |
| Running across multiple instances | Each instance grants a full quota | Use shared budgets or explicitly bounded allocation |

Blocking the right number of requests per network can still miss notification flooding aimed at a single victim from many networks. Likewise, reducing overall traffic does not automatically ensure recovery-code attempts on one account are bounded.

## 4. Resolving the source address before counting

### 4.1. Connection peer and header addresses are different

When the application connects directly with the client, the connection peer address is network data provided by the transport layer. When the application sits behind a reverse proxy, the peer is usually the proxy closest to the application.

Headers like `X-Forwarded-For` or `Forwarded` are only useful when processed under a clear trust model. Clients can send them directly; the header name does not make its contents trustworthy.

An easily abused configuration:

~~~text
clientIp = request.header("X-Forwarded-For").firstValue()
limitBy(clientIp)
~~~

Callers only need to change the first value in the header to create a different key if the system accepts this data directly.

### 4.2. Walking inward from the trusted boundary

One approach using a trusted proxy list:

1. Obtain the actual connection peer address.
2. If the peer is not a trusted proxy, do not use forwarding headers to select the source.
3. If the peer is trusted, parse the forwarding chain according to the deployed protocol.
4. Walk outward from the application side, skipping hops configured as trusted proxies.
5. Stop at the first address outside the trusted boundary; that is the source boundary used for security decisions.
6. Do not walk further into segments that untrusted hops could have self-declared.

The resulting address may be an untrusted intermediate proxy, not necessarily the originating device. MDN describes selecting from right to left using a trusted proxy list and notes this limitation. [Source: MDN X-Forwarded-For](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/X-Forwarded-For#selecting_an_ip_address).

Illustrative example:

~~~text
Real client -> Trusted edge proxy -> Trusted ingress -> Application

Header received by application:
X-Forwarded-For: client-supplied-addr, real-client-addr, edge-proxy

Connection peer:
ingress
~~~

If proxies are configured and operate faithfully according to that contract, walking right to left stops at `real-client-addr`. Do not immediately take the first element because it may have been injected by the client.

### 4.3. Trust configuration must match actual network paths

- Edge proxies must strip, overwrite, or append headers according to a consistent policy.
- The origin must be protected so callers cannot arbitrarily bypass trusted proxies.
- Do not treat all private addresses or entire cloud IP ranges as trusted proxies.
- Do not use a fixed hop count if the system has multiple ingress paths with varying chain lengths.
- Specify how to handle duplicate headers, overly long chains, malformed addresses, and conflicting data.
- If using the PROXY protocol, accept it only on appropriately controlled connection paths.

Do not choose "first non-private IP" as a trust algorithm. Whether an address is public or private does not prove that hop is authorized to declare sources for the system.

When a valid source cannot be determined, apply the designed failure or fallback policy. Do not generate a fresh random key for every malformed request, as that defeats rate limiting.

## 5. Normalizing IPv4, IPv6, and prefixes

### 5.1. One address can have multiple representations

IPv6 has compressed and expanded forms. Using the raw input string as the key can cause the same address to be counted separately.

Example of equivalent representations that must normalize to the same address value:

~~~text
2001:db8:1200:34::10
2001:0db8:1200:0034:0000:0000:0000:0010
~~~

Parse into a valid binary address, normalize the address family, and apply the prefix mask via address arithmetic. Do not construct prefixes by slicing characters from an IPv6 string.

Use an appropriate literal address parser; do not allow parsing an arbitrary header to trigger DNS lookups. Define clearly whether port suffixes, brackets, or non-IP strings are accepted.

For IPv4-mapped IPv6 addresses such as `::ffff:198.51.100.17`, standardize normalization according to how the network layer actually delivers addresses. Do not overgeneralize that all embedded or transition IPv6 forms can be arbitrarily collapsed into IPv4.

### 5.2. Creating consistent network keys

The following documentation addresses are illustrative, not deployment configurations:

| Address | Illustrative prefix policy | Counting group |
| --- | --- | --- |
| 198.51.100.17 | IPv4 /32 | 198.51.100.17/32 |
| 198.51.100.17 and 198.51.100.99 | IPv4 /24 | 198.51.100.0/24 |
| 2001:db8:1200:34::10 and 2001:db8:1200:34::ff01 | IPv6 /64 | 2001:db8:1200:34::/64 |
| 2001:db8:1200:35::10 | IPv6 /64 | 2001:db8:1200:35::/64 |

Aggregating by /64 can curb rotating device-interface identifiers within the same prefix, but does not stop callers from using multiple prefixes. Aggregating too broadly can allow one actor to consume the budget of many other customers.

A policy key can be constructed from:

~~~text
policyVersion | scope | actionGroup | addressFamily | prefixLength | maskedAddress
~~~

Scope must be server-determined. If scoped only by tenant, a source can target multiple tenants to raise total load; a shared infrastructure-level source layer may also be needed.

HMAC can be used to obscure addresses in stored keys. That key remains a linkable identifier requiring access control and retention limits. Rotating the HMAC key or `policyVersion` can also create new budgets, so this must be accounted for during configuration changes.

## 6. Placing limits at the right recovery stages

| Stage | Network rate-limiting goal | Controls still required separately |
| --- | --- | --- |
| Recovery initiation | Curb account scanning, job creation, and notification sending | Enumeration-safe responses; account and recipient quotas |
| Resend code or link | Prevent switching endpoints to amplify sends | Cooldown and challenge lifecycle |
| Verify OTP or recovery code | Reduce attempts from a single source | Total failures per account/challenge and verification policy |
| Complete password reset | Protect resources and sensitive actions | Properly scoped single-use token, atomic checks |
| Re-enroll MFA or passkey | Limit automation at new-credential enrollment | Proof of ownership and authorization to act |
| Upload evidence for support | Limit uploads and analysis cost | Authorization, size limits, and untrusted-content handling |

If "forgot password," "resend," and "MFA recovery" can all trigger SMS sends, appropriate controls must account for their combined impact. Do not just put a cap on each URL and let callers switch routes.

Changing IPs must not reset an account's or challenge's failure counter to zero. Conversely, an overloaded shared IP is no reason to lock accounts, remove MFA, or revoke all sessions for everyone on that network.

OWASP recommends protecting password reset forms against abuse, returning responses that prevent account enumeration, and not changing account state based solely on an unverified request. Network rate limits supplement these requirements. [Source: OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

## 7. Choosing an algorithm and understanding quota semantics

### 7.1. Common options

| Algorithm | Characteristics | Considerations |
| --- | --- | --- |
| Fixed window | Counts within fixed intervals | Can create large bursts around window boundaries |
| Sliding window | Evaluates traffic in the most recent interval | State cost and approximation error depend on implementation |
| Token bucket | Has burst capacity and refill rate | Must define capacity, refill, and action cost |
| Concurrency limit | Blocks too many in-flight jobs | Does not replace request-rate limits over time |

A source sending many sequential requests might never hit a concurrency limit. A source opening many slow jobs can exhaust resources even at a low request rate. Depending on the impact to defend against, both layers may be necessary.

### 7.2. Token bucket example

Let:

- B be maximum capacity.
- r be units refilled per second.
- w be the cost of one action.
- t be elapsed time since the previous update.

Refilled units:

~~~text
available = min(B, previousAvailable + r * t)
~~~

Admit only if `available` is greater than or equal to w; then subtract w in the same atomic operation.

An illustrative example of B = 20, r = 0.5, and w = 1 allows an initial burst of up to twenty requests when the bucket is full. Over sixty seconds, total admitted units do not exceed B + r × 60 = 50 units under that ideal model. This is not threshold advice for a specific service.

Sending an SMS and loading a static page can carry different costs. However, network weights do not replace per-recipient send budgets or anti-code-guessing controls.

When using multiple tiers, such as /128 and /64, remaining budget at the smaller tier does not permit bypassing the aggregate tier. At the same time, an overly tight aggregate tier can cause false positives for many users; choose appropriate mitigations rather than simply shrinking every threshold.

## 8. Updating counters atomically and managing state

### 8.1. Do not separate read, decision, and write

The following pseudocode illustrates a shared bucket:

~~~text
tryConsume(key, policy, cost):
    requireValidPolicy(policy)
    require(0 < cost <= policy.capacity)

    atomic at authoritative limiter store:
        state = loadOrInitializeFullBucket(key)
        now = readTrustedStoreTime()

        effectiveNow = max(now, state.lastUpdate)
        elapsed = effectiveNow - state.lastUpdate
        available = min(
            policy.capacity,
            state.available + policy.refillRate * elapsed
        )

        if available >= cost:
            state.available = available - cost
            decision = ALLOW
        else:
            state.available = available
            decision = LIMIT

        state.lastUpdate = effectiveNow
        persistWithCorrectExpiration(key, state)
        return decision
~~~

This is an algorithm description, not a complete implementation. Reading state, refilling units, deducting units, and persisting the result must fall within the concurrency guarantees of the chosen store.

Time must not come from client-declared headers or parameters. Precision, clock skew, and time jumps across nodes must be handled. Preventing backward time updates is one measure in the model, not a fix for all clock errors; large forward jumps can also grant unexpected extra budget.

Rejected requests must not push the refill timestamp backward indefinitely. If there is a separate penalty policy or temporary restriction period, it must be designed explicitly rather than arising accidentally from timestamp updates.

### 8.2. TTL and store capacity also affect guarantees

A bucket can be deleted once its state is equivalent to having refilled back to full. If the TTL is shorter than the time needed to refill completely, deleting and reinitializing grants an early burst.

Retention duration must be calculated from the algorithm, remaining budget, and time rules. Setting an arbitrary TTL like "every key lives thirty seconds" can break policies with longer refill periods.

Bound key count, storage capacity, and key creation rate to prevent store exhaustion. Policy changes, evictions, or data recovery can also cause buckets to reinitialize; factor this impact into overload behavior.

### 8.3. Multiple budgets are not automatically one transaction

If a request must pass address, prefix, and tenant buckets, define how budgets are deducted. Two options might be:

- Grant multi-dimensional authorization in a single mechanism with appropriate atomic support.
- Check tier by tier with conservative charging rules, accepting that an earlier tier may deduct even if a later tier rejects.

The second option can fit resource protection, provided its impact on fairness and cross-user budget exhaustion is understood. Do not call it "all-or-nothing" if the steps are actually independent.

Do not blindly refund units on timeout: the operation may already have executed. If supporting retry reconciliation after failures, operation identifiers and bindings are needed so resending requests does not become a way to regain budget.

## 9. Layering limits without multiplying quotas

~~~mermaid
flowchart TD
    A[Internet] --> B[CDN or gateway: coarse traffic protection]
    B --> C[Ingress: validate entry path and metadata]
    C --> D[Application: normalized network source]
    D --> E{Network budget for action group}
    E -->|Insufficient| F[Appropriate rate-limited response]
    E -->|Sufficient| G[Account, challenge, and recipient controls]
    G --> H[Verify and execute business logic]
~~~

Gateways can block obviously abnormal traffic early. The application still needs to understand action groups and subjects that the gateway does not know.

If four instances each grant a full bucket B and rate r for the same network, the total can become four times the intended quota. A key with the same string name living in four separate memory spaces is not a shared counter.

Organizational approaches include a shared coordinated state store, consistent routing to the bucket owner, or quota allocation per node. With local allocation, total allocated portions and reallocation rules must be controlled.

Across multiple geographic regions, clearly state the policy scope:

| Policy | Guarantee scope |
| --- | --- |
| Limit at one edge or one Region | Guaranteed only within that scope |
| Shared multi-Region budget | Requires corresponding coordination mechanism |
| Approximate counters | Margin of error or overshoot is evaluated |
| Hard ceiling for a specific security action | Requires an enforcement point strong enough for that commitment |

Approximate network counters can be useful for load protection, but must not be used to claim an exact limit on code-guessing attempts per account.

Origin and internal entry paths also need explicit access scoping. Do not let a legacy endpoint, direct host access, or support API bypass the entire notification and code-verification policy.

## 10. HTTP responses and avoiding account enumeration

### 10.1. When to use 429?

RFC 6585 defines HTTP `429 Too Many Requests` for rate-limited conditions; responses may include `Retry-After`. The specification does not mandate a single way to identify subjects or count requests. [Source: RFC 6585, section 4](https://www.rfc-editor.org/rfc/rfc6585.html#section-4).

A network-source response might look like:

~~~http
HTTP/1.1 429 Too Many Requests
Content-Type: application/json
Cache-Control: no-store
Retry-After: 30

{
  "code": "RECOVERY_REQUEST_RATE_LIMITED",
  "message": "Too many requests from this network source. Please wait before trying again."
}
~~~

Thirty seconds in the example only illustrates the format. Actual values must come from policy and state that can be safely disclosed.

`Retry-After` is not a reservation for a future attempt. Once the wait expires, the request must still satisfy other limits and may continue competing with traffic from the same network.

Do not allow shared caches to store a rate-limit response and serve it to everyone calling the same URL. RFC 6585 prohibits caching `429` responses; infrastructure configuration must preserve this behavior.

### 10.2. Do not leak account counters in network-source responses

A network limit evaluated before account matching can return the same policy for both existing and non-existent emails.

Conversely, returning the following information can leak data:

- "This IP has already sent three times for an existing account."
- Remaining attempts for an unverified account.
- Timestamp when that account last requested recovery.
- A `Retry-After` header appearing only when the email is registered.
- Status codes or latency differences pronounced enough to infer lookup results.

Separate public source controls from internal limits by account or recipient. Content, status codes, headers, and processing paths must be chosen with the goal of preventing account enumeration.

A rate-limit store error does not necessarily mean a quota was exceeded. It may be appropriate to respond as temporarily unavailable per policy, rather than falsely reporting that the user sent too many requests.

## 11. Shared networks and legitimate user continuation

### 11.1. Do not punish accounts for network neighbors

An enterprise may have hundreds of users behind one egress IP. A single bot on that network can drain the IP bucket, preventing others from submitting recovery requests.

It is impossible to reliably distinguish every person solely by a shared IP. The design must acknowledge this limitation rather than treating every request on the same network as one actor.

Responses can be tiered:

| Signal level | Responses to consider |
| --- | --- |
| Short burst from a shared network | Temporary limit, wait guidance |
| Repeated anomalous traffic | Risk-based anti-automation measures |
| Valid recovery continuation evidence present | Processing path with separate budget and bounded authority |
| Coordinated campaign | Combined investigation of source, accounts, and recipients |
| User unable to proceed | Support via established verification procedures |

Responses must have bounded resources. A CAPTCHA or a new cookie does not prove account ownership and should not automatically grant unlimited sending privileges.

### 11.2. Separate public initiation from authorized completion

Creating a public recovery request and continuing an already legitimately issued challenge carry different information levels. Separate policies can be designed for continuation steps so legitimate users are less likely to be stranded by flooding at initiation.

That does not mean removing code-verification limits or replay checks. A still-valid challenge must retain its exact scope, expiration, attempt count, and consumption state.

If using an active authenticator or verified support flow, priority access must bind to the exact subject and action. Do not expose a public API allowing the client to self-declare "verified" to bypass the limiter.

Do not invalidate existing tokens, remove MFA, or revoke login sessions merely because an IP hit a ceiling. Nor re-grant account privileges to a caller merely because they are using a network considered familiar.

### 11.3. Network changes are not attacks by default

Users may start on Wi-Fi and finish on cellular data. Network changes can be used as a risk signal, but hard-binding every link to one IP can break legitimate flows.

The decision on whether to require additional evidence must come from the recovery design and risk level, not from assuming a stable IP equals identity.

## 12. When the limiter store or source metadata fails

Fallback policies must be defined in advance per action:

| Incident | Behavior to consider |
| --- | --- |
| Limiter store unreachable | Restrict unverified new sends or use a bounded fallback budget |
| Invalid proxy metadata | Reject or use designed fallback; do not trust arbitrary headers |
| Desynchronization across regions | Maintain guaranteed scope and bound allowable overshoot |
| Counters cleared or version changed | Control newly granted bursts |
| Prolonged shared-network outage | Operational intervention and verified support channels |

A local fallback can help sustain partial service, but each instance must not independently claim the entire aggregate budget. Clearly document protection bounds in fallback mode.

Do not switch to a state where "if the limiter fails, send SMS freely." At the same time, do not assume every limiter failure must lock all accounts that hold secure sessions.

No fallback mode may bypass dedicated controls on code guessing, identity verification, single-use tokens, or authorization to enroll MFA/passkeys.

If conditions are insufficient to perform a sensitive action safely, halt that action and provide appropriate retry or support guidance. Denying a new send and losing account control have very different impacts.

## 13. End-to-end example: many users on one network, one abusive source

A company shares a single egress IP. Normally, a few employees request recovery over a given period. Later, one machine in the company automatically sends high volumes of requests to forgot-password and resend endpoints.

| Event | Desired design behavior |
| --- | --- |
| Automated machine sends rapid requests | Address or prefix bucket curbs impact from the shared source |
| Machine rotates target emails | Network limit still applies even as `account_id` changes |
| Machine switches to resend endpoint | Shared action group prevents multiplying budgets per route |
| Real user on the same IP is limited | Receives wait guidance and appropriate authorized continuation path |
| Request injects another IP into `X-Forwarded-For` | Cannot alter the source resolved via trusted proxies |
| Someone opens an older valid challenge from cellular | Checks challenge authority and risk policy, not IP alone |
| Bot shifts to multiple independent networks | Account, recipient, and aggregate budgets continue protecting |

After blocking the network source, do not conclude the attack is over. Inspect actual notification counts, code attempts, and the state of affected accounts.

In a variant scenario, the entire application sees only the ingress IP because the forwarding chain is misconfigured. All users fall into one bucket. The operational symptom is abnormally low unique network-source counts alongside many distinct accounts and devices; the fix lies in source resolution, not necessarily in raising thresholds.

## 14. Observability, privacy, and policy tuning

### 14.1. Measuring protection and user impact

Useful metrics:

- Admitted or rate-limited requests by action group, address family, and prefix type.
- Bucket key count and new-key creation rate.
- Limiter store latency, timeouts, and errors.
- Suspected false positives on NAT, VPN, or enterprise egress networks.
- Completion rate of legitimate users after encountering a limit.
- Actual notification sends and remaining invalid code attempts.
- Observed overshoot across multiple instances or regions.
- Frequency of entering fallback mode.

Do not use IPs, `account_id`s, or raw headers as unbounded-cardinality metric labels. When deep investigation is needed, store limited data in access-controlled logs.

Network addresses and proxy chains can be sensitive data. Retain only what is necessary, with defined retention and purpose; do not append recovery tokens, OTPs, or URLs containing secrets into rate-limit events.

### 14.2. Recording decision rationale

~~~json
{
  "eventType": "RECOVERY_NETWORK_LIMIT_DECISION",
  "actionGroup": "RECOVERY_MESSAGE_REQUEST",
  "decision": "LIMIT",
  "networkFamily": "IPv6",
  "prefixLength": 64,
  "sourceResolution": "TRUSTED_PROXY_CHAIN",
  "policyVersion": "example-network-policy-v2",
  "requestId": "request_example_44",
  "accountMutationApplied": false
}
~~~

The example contains no real addresses or recovery secrets. If referencing a source for investigation, use controlled identifiers under retention policies; do not assume hashing an address removes all data-protection requirements.

When changing prefix widths, quotas, or trusted proxy lists, examine the impact on bucketing and existing budgets. A seemingly small configuration tweak can merge many users into one bucket or reopen many full buckets.

Proposed decisions can be evaluated in shadow mode before enforcing stricter limits, with results monitored after rollout. The goal is understanding real-world impact, not merely increasing the blocked-request rate.

## 15. Common mistakes

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| Taking the first `X-Forwarded-For` element | Client changes limit key via header | Rely on peer and trusted proxy chain |
| Counting only the app's peer behind a proxy | Groups everyone into ingress IP | Configure source resolution per actual topology |
| Using raw IPv6 strings as keys | Same address gets multiple keys | Parse literals and normalize binary form |
| Treating /64 as the right rule for all networks | Misgroups or mis-splits users | Choose prefix from network model and operational data |
| Each instance having its own full quota | Total quota is multiplied | Coordinate or allocate budgets explicitly |
| Bucket TTL too short | Reinitialization grants early bursts | Preserve state across refill duration |
| Unrelated ceiling per endpoint | Route switching bypasses limits | Group by business impact |
| Throttling an IP and locking related accounts | Users behind same NAT lose access | Decouple source limits from account decisions |
| Using a familiar network to skip verification | IP mistaken for identity | Keep proof of ownership and action authorization |
| Allowing unlimited traffic when limiter fails | Loses protection when system is weakest | Bounded fallback or controlled rejection |

Per-network rate limiting is valuable when sources are resolved reliably, address groupings are chosen appropriately, and budgets are genuinely enforced within committed scopes. It reduces recovery abuse, but does not replace identity verification, replay protection, or account session controls.

## References

- [MDN — X-Forwarded-For](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/X-Forwarded-For): proxy address selection and trust considerations.
- [RFC 6585 — 429 Too Many Requests](https://www.rfc-editor.org/rfc/rfc6585.html#section-4): rate-limiting response semantics.
- [RFC 7421 — Analysis of the 64-bit Boundary in IPv6 Addressing](https://www.rfc-editor.org/rfc/rfc7421.html): context on the /64 boundary in IPv6.
- [OWASP — Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): preventing abuse and account enumeration in password reset flows.
