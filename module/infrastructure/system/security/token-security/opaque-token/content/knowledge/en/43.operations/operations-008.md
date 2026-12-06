# Handling Emergency Revocations

**Chapter:** Operations  
**Lesson:** Handling Emergency Revocations  
**Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
**Language:** English

When an opaque access token is exposed, a refresh token is stolen, an account is hijacked, or an OAuth client is compromised, operations teams must **block access early and verify that every Resource Server (RS) has actually stopped accepting the affected credential**. Calling the revoke endpoint successfully is only part of the job: the AS must update the token/grant state, introspection must reflect the new state, L1/L2/API gateway caches must be invalidated, and in-flight requests or other deployment regions must be handled according to policy.

Opaque tokens are typically checked using **OAuth 2.0 Token Introspection (RFC 7662)**. The RS asks the Authorization Server (AS) whether the token is still active. When the AS revokes the token, introspection is expected to return `active:false` after the revocation state is applied and propagated. However, an RS using a cached `active:true` result can continue allowing requests until the cache expires or receives an invalidation event. Therefore, **emergency revocation is an end-to-end process**, spanning the AS, token family/grant, client credentials, RS caches, edge gateways, background jobs, and post-action deny evidence.

This lesson belongs to the `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN` module, focusing on operating opaque access tokens securely: managing scope, audience, expiry, revocation, caching, and resilience. The runbook uses Orders, Billing, and Reports as examples; all tokens, clients, issuers, endpoints, timestamps, and metrics are synthetic. Do not put real access tokens, refresh tokens, client secrets, or DPoP proofs into lessons, tickets, chat, or logs.

> **Operational principle:** Revoke at the authoritative source, propagate the deny state everywhere decisions are made, and verify using synthetic requests across every RS/region. Do not equate an RFC 7009 HTTP 200 with all caches being cleared; do not equate the AS returning `active:false` with all in-flight requests having stopped.

**Scope:** OAuth 2.0 RFC 7009 (Token Revocation), RFC 7662 (Token Introspection), RFC 6749, RFC 6750, Spring Security Resource Server opaque tokens, L1/L2 caches, gateways, and multi-region operations. Specific steps must match the AS–RS contract and approved permissions within the organization.

## Learning objectives

1. Recognize the urgency level when an access token, refresh token, grant, user account, OAuth client, or AS caller credentials are compromised.
2. Distinguish revoking **a single token**, **refresh-token family**, **authorization grant**, **client**, **user sessions**, and **RS introspection credentials**.
3. Understand RFC 7009 semantics properly: `token` required, `token_type_hint` optional, and HTTP 200 does not disclose whether the token existed.
4. Use RFC 7662 to verify `active:false` and distinguish inactive from AS outage/caller authentication failure.
5. Invalidate positive caches at RS, Redis, gateways, and all regions; prevent stale-fill races and stale resurrection.
6. Choose invalidation, TTL, tombstone, and consistency strategies appropriate to risk/SLO.
7. Maintain fail-closed behavior when fresh evidence is unavailable; do not grant a default principal during an outage.
8. Handle emergency secret rotation, client disablement, refresh-token reuse, and AS/RS compromise.
9. Measure the time from the revocation decision until all RS instances deny, while preserving audit evidence without raw tokens.
10. Practice the runbook, communication, rollback, and post-incident review using synthetic tests.

---

## 1. What is emergency revocation?

**Revocation** is the action of making a token or token-issuing authority no longer accepted before its natural expiry. With opaque tokens, the AS can typically update the referenced state in the token store and return the verdict via introspection.

**Emergency revoke** is an incident response procedure with a tight deadline, typically triggered when there are signs of credential compromise or when access must be stopped immediately. It is not just a single API call; it must identify the **affected scope**, **source of truth**, **state replicas**, **clients using the token**, and **post-containment evidence**.

### 1.1. Objects that may need revocation

| Object | Example | Primary action |
| --- | --- | --- |
| Single access token | A bearer token pasted into a ticket | Revoke the token at the AS |
| Refresh token | Stolen refresh credential | Revoke the refresh token and handle family/grant per AS policy |
| Token family | Refresh-token rotation detects reuse | Revoke the related family/session/grant |
| Authorization grant | User withdraws consent or account is compromised | Revoke the grant/consent and related tokens |
| OAuth client | Client app is compromised | Disable/quarantine client, rotate credentials, revoke grants/tokens per blast radius |
| User account | Employee leaves the company or account is hijacked | Disable account/identity sessions and revoke grants |
| RS introspection credential | Orders RS secret is leaked | Rotate RS caller credential, narrow AS permissions |
| AS trust/authorization configuration | Caller policy or issuer trust is misconfigured | Contain configuration and inspect token issuance/validation |

**Not every incident requires revoking the entire system.** Too broad a scope can cause an outage, while too narrow a scope leaves compromised access open. The incident commander and security owner must determine the blast radius based on evidence, policy, and risk.

### 1.2. Revoking a token does not mean deleting a user

A user can remain active in the identity provider while a specific token is revoked. Conversely, disabling an account may require revoking multiple grants/sessions/tokens. These concepts operate at different layers; do not use “logout” as a synonym for every type of revocation.

### 1.3. Opaque tokens enable centralized revocation, but caches still create lag

The AS can mark a token inactive and the RS sees it via introspection. However, if the RS caches a positive result for 30 seconds, the token may still be accepted during that stale window unless stronger invalidation exists. An emergency process must cover **every layer holding positive evidence**.

## 2. Distinguishing RFC 7009 revoke and RFC 7662 introspection

The two endpoints serve two distinct responsibilities:

| Mechanism | RFC | Action | Result |
| --- | --- | --- | --- |
| Token Revocation | RFC 7009 | Authorized client asks the AS to revoke a token | HTTP 200 when request is valid per endpoint semantics |
| Token Introspection | RFC 7662 | Authorized RS asks the AS for token state | JSON metadata, where `active` is a required boolean |
| Local cache invalidation | Internal contract | Delete/mark stale positive cache | RS does not use old positive evidence |
| Client/grant disablement | AS/IdP-specific | Prevent new issuance or revoke entire grant/family | Scope depends on implementation/policy |

### 2.1. RFC 7009: revoke request

Illustrative example using a **synthetic token**:

```http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.test
Authorization: Basic <SYNTHETIC_CONFIDENTIAL_CLIENT_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<SYNTHETIC_OPAQUE_ACCESS_TOKEN>&token_type_hint=access_token
```

- `token` is a required parameter.
- `token_type_hint` is optional; it is only a hint for the AS to look up the token, not proof of the token type.
- The client must be authenticated/authorized per the AS contract.
- Send over HTTPS.
- Do not send the token via URL query parameters.
- Do not log the request body or Authorization header.
- Use a client identity authorized to revoke the right kind of token; do not assume every client has permission to revoke every grant.

### 2.2. HTTP 200 does not prove the token existed or changed state

RFC 7009 intentionally limits token probing: a valid revoke request may receive HTTP 200 even if the token does not exist or was already revoked earlier. Therefore, **200 only indicates that the endpoint processed the request per RFC semantics**, not independent proof that every RS is already denying it.

After issuing a revoke command, you must:
1. Check the AS state via an authorized control/audit channel.
2. Introspect using a valid caller identity in each RS context to verify.
3. Check invalidation propagation to L1/L2/gateway/regions.
4. Send synthetic requests to protected endpoints.
5. Confirm that no side effects occurred.

### 2.3. RFC 7662: introspection after revoke

Expected response for a token that is no longer active:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

`active:false` can mean the token was revoked, expired, non-existent, invalid, or the caller is not permitted to introspect it under AS policy. It is **not a single reason code**. Do not infer the exact cause unless the AS provides an authoritative audit channel.

### 2.4. Distinguishing revocation from dependency errors

| Result | Meaning | RS action |
| --- | --- | --- |
| HTTP 200 + `active:false` | AS returned an inactive verdict | Reject token |
| HTTP 200 + `active:true` | AS verified active at that moment | Continue checking issuer/aud/exp/scope/profile |
| AS HTTP 401/403 | RS caller authentication/authorization issue or contract-specific error | Do not treat as token revoked |
| AS HTTP 429 | Rate limited | Bounded retry if deadline allows; do not grant |
| AS HTTP 503/timeout | AS unavailable | Use fresh evidence per policy or fail closed |
| TLS/hostname error | Cannot verify trusted AS | Fail closed; do not bypass TLS |
| Malformed JSON/missing `active` | Protocol error | Reject; do not create principal |

## 3. Choosing the right revocation scope

Before calling the endpoint, classify the affected credential. Revoking the wrong scope may fail to stop the attacker or cause widespread disruption.

### 3.1. A single exposed access token

Example: a token was accidentally exposed in an insecure channel.

- Identify the issuer/AS and token type through a trusted source.
- Revoke that exact access token via the AS.
- Verify the token is inactive in each RS audience/caller context.
- Clear positive cache/invalidate the entry across every tier.
- Check in-flight requests and background jobs using that credential.
- If it is unknown whether the token was copied further, evaluate scope/subject/client/grant to expand the scope.

### 3.2. Compromised refresh token

A refresh token can be used to obtain new access tokens. Revoking only one current access token may not be enough.

- Revoke the refresh token.
- If the AS uses refresh-token rotation/families, revoke the family/session per policy when reuse or compromise occurs.
- Per RFC 7009, when revoking a refresh token, the AS **SHOULD** revoke access tokens based on the same authorization grant if the AS supports that relationship.
- Check access tokens already issued from the family/grant.
- Disable the refresh session and require re-authentication when necessary.
- Check whether the AS could have refreshed a token concurrently during the incident.

### 3.3. Revoked access token: related refresh token

Per RFC 7009, when revoking an access token, the AS **MAY** revoke the related refresh token belonging to the same authorization grant. This is an AS implementation/policy decision. The runbook must know the actual behavior: if an access token is compromised while the refresh token remains valid, the attacker can mint new tokens; consider revoking the grant/family.

### 3.4. Compromised authorization grant or consent

When a grant/consent must be terminated:
- Revoke the grant/consent at the AS.
- Revoke access/refresh tokens tied to the grant per AS capability.
- Invalidate positive caches.
- Check remaining active client/device sessions.
- Verify new tokens cannot be issued using the old grant.
- Keep audit evidence of actor, reason, approval, and timestamp.

### 3.5. Compromised OAuth client

A client compromise can affect many users/grants. Steps may include:
- Disable or quarantine the client to prevent new issuance.
- Rotate client secrets/private-key credentials/certificates.
- Revoke refresh-token families/grants used by the client per blast radius.
- Consider revoking access tokens issued to the client.
- Narrow AS permissions and resource audiences.
- Check token issuance and introspection audits during the incident window.

Do not assume every token of a client must be revoked without risk evidence; but also do not assume rotating a secret automatically revokes already issued tokens.

### 3.6. Exposed RS introspection credential

This is an RS→AS credential, distinct from an end-user token:
- Rotate the RS client secret/certificate/private key per the AS client auth method.
- Narrow introspection permissions of the RS caller by audience/resource.
- Check AS audit logs to see if the caller credential was used outside normal patterns.
- Check logs/secret stores/CI to see where it was exposed.
- Do not automatically conclude all user access tokens are exposed; assess whether the attacker obtained tokens/metadata.
- Do not let the RS keep using the old credential past the cutover window.

### 3.7. AS compromise

If the AS token store, client credentials, or revoke/introspection policy is compromised, this is a platform-level incident:
- Activate incident commander/security owner.
- Contain token issuance and caller access per emergency policy.
- Preserve AS store/replicas/config/keys evidence per forensic procedures.
- Assess all affected token families/grants/client credentials.
- Issue an ordered revoke/rotation plan and track propagation.
- Independently verify across all RS instances/regions before reopening issuance.

## 4. Incident severity and scope decisions

A simple matrix helps teams choose consistent actions. Organizations must map these levels to their actual severity taxonomy.

| Level | Example | Response scope |
| --- | --- | --- |
| SEV-1 / Critical | AS compromise, mass bearer token exfiltration, privileged client secret exposed | Incident command; containment across all affected regions; possibly disable issuance/client |
| SEV-2 / High | Refresh-token family compromise, privileged user token exposed, mTLS/DPoP binding bypass | Revoke family/grant/subject scope; verify all RS instances |
| SEV-3 / Moderate | Single low-scope token exposed within limited reach | Revoke token, invalidate cache, verify audience endpoints |
| SEV-4 / Low | Synthetic test token exposed in a test-only isolated environment | Clean fixture/artifact, fix pipeline, confirm no production credential |

**Severity is not based on token type alone.** Consider scope, audience, subject/client privilege, ability to mint new tokens, remaining validity time, number of RS instances, data regions, and evidence of attacker token usage.

## 5. Pre-incident preparation: what must be ready

Emergency revocation will fail if on-call engineers do not know AS endpoints, caller credentials, or cache ownership. Prepare before an incident occurs.

### 5.1. Mandatory inventory

| Information | Owner | Purpose |
| --- | --- | --- |
| Trusted AS issuer and revoke endpoint | IAM/AS team | Send requests to the right place |
| Introspection endpoint | IAM/AS team | Verify post-revoke state |
| Client authentication method | IAM/AS team | Authenticate caller |
| Client permissions/revoke scope | IAM/AS team | Ensure proper permissions |
| Token/grant/family lookup workflow | IAM/AS team | Select the right scope |
| RS list by audience | Platform/service owners | Verify every resource |
| L1 cache implementation/TTL | RS owners | Clear positive entries |
| L2 Redis namespace/ACL | Platform/cache owner | Invalidate the right keys |
| Gateway/sidecar decision cache | Edge/platform owner | Clear stale decisions |
| Event bus/invalidation topic | Platform owner | Propagate revocations |
| Region/replica topology | SRE/AS owner | Verify every region |
| Emergency contacts/on-call | Incident management | Escalation |
| Revoke enforcement SLO | Security/product owner | Confirm deny deadline |

### 5.2. Access and credentials

- Emergency operators must have appropriate permissions and be audited.
- Caller credentials stored in a secret manager; never pasted into tickets/chat.
- Have a break-glass process with dual control if policy requires.
- Test revoke permissions in staging before an incident.
- Have backup operators without shared accounts.
- Credential rotation has a safe cutover/rollback plan.

### 5.3. Token lookup without exposing raw tokens

Do not log raw tokens to locate cache keys. The AS should provide a way to identify tokens/grants/families via a protected admin workflow, internal record ID, or keyed reference per policy. These IDs can also be sensitive and must have restricted access/retention. Do not ask incident reporters to send bearer tokens in normal chat channels.

### 5.4. The runbook must have ready-made synthetic commands

Maintain test fixtures and health probes free of production credentials:
- synthetic client in a test AS;
- synthetic access/refresh tokens;
- test RS endpoint requiring authentication;
- probe checking introspection active/inactive;
- probe measuring propagation to each region;
- script generating status reports without printing tokens.

## 6. End-to-end emergency revoke procedure

The following order is a general template; AS/client/RS contracts and incident severity may require parallel containment.

```mermaid
flowchart TD
    A["Incident detected"] --> B["Classify credential + blast radius"]
    B --> C["Incident commander / security approval"]
    C --> D["Contain issuance or client if needed"]
    D --> E["Revoke token / family / grant at AS"]
    E --> F["Verify AS state and introspection"]
    F --> G["Publish authenticated invalidation"]
    G --> H["Evict L1 / L2 / gateway / regional caches"]
    H --> I["Probe each RS and region"]
    I --> J{"All protected paths deny?"}
    J -->|No| K["Escalate: stale cache, replica, in-flight, bypass"]
    K --> G
    J -->|Yes| L["Record evidence + monitor + close containment"]
```

### 6.1. Step 1 — Activate incident and classify

Record:
- incident ID;
- time of detection;
- token/credential category;
- issuer/AS alias;
- affected client/subject/grant/family if verified;
- audiences/resource servers;
- privilege/scope class;
- exposure channel;
- evidence confidence.

Do not include raw tokens/secrets in the incident summary. If token-specific handling is needed, use a secure AS admin workflow.

### 6.2. Step 2 — Contain issuance and prevent the attacker from minting new tokens

Depending on the compromise type:
- disable the compromised OAuth client;
- rotate client credentials;
- revoke the refresh family/grant;
- disable the account/session;
- pause the grant flow or privileged integration;
- increase monitoring of AS issuance/reuse.

Do not only revoke the access token if the attacker still holds a refresh token or client credential to issue new tokens.

### 6.3. Step 3 — Call RFC 7009 revoke

Use the AS endpoint from trusted configuration. Client authentication follows the contract. Revoke access tokens, refresh tokens, or grants/families via AS administrative APIs when needed; RFC 7009 does not necessarily define a bulk revoke endpoint across all implementations.

### 6.4. Step 4 — Verify AS state

- Check the AS audit/admin state via an authorized channel.
- Use the introspection caller for each RS context.
- Confirm the token is no longer active after propagation within the AS completes.
- If the response is still `active:true`, halt incident closure; investigate replicas/authorization grant/wrong issuer/token reference.
- If the AS is unavailable, do not declare the revocation verified solely based on an earlier HTTP 200.

### 6.5. Step 5 — Invalidate caches and gateways

- Publish the event/tombstone via an authenticated channel.
- Clear L1/L2 positive caches and decision caches.
- Ensure every pod/region receives the event or reaches TTL expiry.
- Prevent in-flight requests from refilling the old entry.
- Check cache namespaces by issuer, caller, audience, and policy version.
- If caches cannot invalidate reliably, reduce/disable caching per emergency policy and capacity plan.

### 6.6. Step 6 — Probe protected endpoints

Using an approved harness, inject test credentials/secure test references and check:
- authentication result;
- authorization result;
- expected HTTP status;
- `SecurityContext`/principal absent when inactive;
- handler not invoked;
- DB/payment/export side effect count unchanged.

Do not paste real tokens into curl history, CI output, or probe logs. If token-specific AS record checks are needed, use the protected admin console.

### 6.7. Step 7 — Monitor post-containment

Monitor:
- repeated attempts with the revoked credential;
- AS issuance/refresh reuse;
- introspection active/inactive/errors;
- cache invalidation delivery lag;
- region/pod stale positive hits;
- protected operation denials;
- caller credential failures;
- unexpected new clients/sessions.

If the attacker keeps trying the credential, maintain alerts/containment through the end of the incident window per policy.

## 7. RFC 7009 requests and safe operation

### 7.1. Sample request using a synthetic token

```bash
# Chỉ chạy trong test/staging với synthetic credentials.
# Production: dùng approved operator tool/secret manager,
# không đặt real token/client secret vào shell history hoặc process args.
curl --fail-with-body --silent --show-error \
  --user "$SYNTHETIC_CLIENT_ID:$SYNTHETIC_CLIENT_SECRET" \
  --header "Content-Type: application/x-www-form-urlencoded" \
  --data-urlencode "token=$SYNTHETIC_ACCESS_TOKEN" \
  --data-urlencode "token_type_hint=access_token" \
  "https://auth.example.test/oauth2/revoke"
```

The command only illustrates syntax; credentials/token are synthetic variables. In production, CLI arguments/process lists, shell tracing, debug output, command history, crash reports, or CI logs can leak values. Use a reviewed approved AS admin console/secret injection/secure operator tool, turn off shell xtrace, and do not echo variables.

### 7.2. Refresh-token revoke

```bash
# SYNTHETIC ONLY — cùng endpoint, hint là optional.
curl --fail-with-body --silent --show-error \
  --user "$SYNTHETIC_CLIENT_ID:$SYNTHETIC_CLIENT_SECRET" \
  --header "Content-Type: application/x-www-form-urlencoded" \
  --data-urlencode "token=$SYNTHETIC_REFRESH_TOKEN" \
  --data-urlencode "token_type_hint=refresh_token" \
  "https://auth.example.test/oauth2/revoke"
```

Do not assume refresh-token revocation automatically invalidates all access tokens in every AS. Per RFC 7009, the AS **SHOULD** revoke access tokens tied to the same grant if possible; verify the actual implementation and introspection/cache propagation.

### 7.3. Do not retry blindly

- If the revoke endpoint times out, the request may already have been processed while the response was lost. **Re-submit** only when semantics/AS idempotency and operator policy allow; RFC 7009 handles repeated revocations appropriately, though the endpoint contract must be verified.
- HTTP 401/403 may indicate client authentication/authorization failure; rotate/fix caller access.
- HTTP 429/503 requires backoff/jitter and escalation.
- HTTP 200 does not substitute for verification via AS state/introspection and RS probes.

### 7.4. Revoke is not introspection

Do not send an access token to the introspection endpoint expecting it to revoke itself. Introspection is a read/status query; revocation is a state-changing operation. Use the proper endpoint and caller permission.

## 8. Post-revoke verification via introspection

### 8.1. Introspection probe

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <SYNTHETIC_RS_CALLER_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<SYNTHETIC_OPAQUE_ACCESS_TOKEN>
```

Expected response:

```json
{"active": false}
```

Do not log the body/token/caller credentials in probes. Results must be tied to the exact issuer and authenticated caller context.

### 8.2. Probes must be per RS caller/audience

If the AS restricts metadata per RS caller, the same token can produce different results/metadata depending on caller policy. Probing with the Orders caller does not substitute for the Billing caller. Build a list of affected caller contexts/regions and verify each one.

### 8.3. `active:false` does not tell the detailed cause

Do not conclude “revocation succeeded” solely from `active:false` if the token could already have expired or never existed before the incident. Combine the AS admin/audit record and revocation timestamp to prove the state transition. `active:false` is evidence that the token is inactive **at the time of the check**, not a complete audit trail.

### 8.4. Introspection returns `active:true` after revoke

Halt closeout. Check:
- whether the revoke request targeted the right issuer/AS/tenant/client;
- whether a wrong token_type_hint is handled per AS lookup policy;
- whether the refresh-token family/grant has not yet been revoked;
- stale AS replica/read cache;
- revocation event not yet committed/propagated;
- different RS caller context;
- wrong token/credential in incident evidence;
- custom AS revocation policy or client visibility.

Do not clear caches just to “make the probe green” while the AS is still authoritatively active; fix the root cause at the AS.

## 9. Cache invalidation: the hardest part of emergency revocation

A system can cache an `active:true` result in many places:

```text
AS token store
  -> RS in-process L1 (Caffeine)
  -> Redis L2
  -> API gateway/sidecar auth cache
  -> regional service cache
  -> downstream authorization decision cache
```

Revocation must address every place capable of making an accept decision.

### 9.1. Positive cache is temporary authorization state

A cache entry should contain:
- issuer/AS namespace;
- RS caller/audience/token profile;
- verified result;
- `verifiedAt`;
- absolute `cacheUntil`;
- expiry;
- policy/schema version;
- minimal validated metadata.

Do not use a single global `token -> principal` cache shared across Orders/Billing/Reports.

### 9.2. TTL must not slide

If an L2 Redis entry expires at 10:00:05 and L1 hydrates at 10:00:04, L1 only has one second left. A cache hit must not reset the deadline to a new TTL. During an emergency, cache bypass/disablement can be forced per policy, though AS capacity must be evaluated.

### 9.3. Invalidation event

An internal event can carry safe reference information:

```json
{
  "event": "oauth.token_revoked",
  "issuer_alias": "auth-primary",
  "resource_scope": "orders-api",
  "reference_version": 18,
  "revoked_at": "2030-01-01T00:00:00Z",
  "event_id": "rev-evt-81"
}
```

This illustrative schema is not an RFC standard. Do not put raw tokens, refresh tokens, client secrets, or token fingerprints into general events. If a cache entry must be identified, use a keyed reference/internal AS ID per contract, with ACLs, key rotation, and retention.

### 9.4. Authenticated, ordered, and replay-safe events

- The event publisher is an authenticated AS/control-plane identity.
- Consumers verify signature/transport identity, schema/version, and issuer namespace.
- Event ID/version supports deduplication and replay protection.
- Consumers must be idempotent.
- Monitor consumer lag and dead-letter queues.
- Do not accept invalidation events from client headers/public topics.
- When a consumer restarts, replay/snapshots must reconstruct the deny state without resurrecting positive caches.

### 9.5. Stale-fill race

Scenario:
1. RS cache misses and starts introspection.
2. AS returns `active:true` at a moment before the revoke commits.
3. Revoke commits and the invalidation event is published.
4. Consumer deletes the cache entry.
5. In-flight request receives the old response and writes `active:true` back.

Solutions may include:
- version/fencing tokens on cache writes;
- checking revoke generation/version before cache fill;
- time-bounded tombstones with higher precedence than positive entries;
- compare-and-set with monotonic state;
- not writing an entry if the response/verification started before the invalidation watermark;
- bounded max age and revalidation.

### 9.6. Tombstone

A tombstone is a marker that a token/grant has been revoked, taking precedence over positive cache entries. It must:
- carry an issuer/RS context namespace;
- be integrity/ACL protected;
- persist long enough to outlast all positive TTLs/replication delays;
- not be evicted prematurely by normal cache eviction;
- not leak raw tokens/references in logs.

If a tombstone is removed before all pods/regions have expired their positive evidence, stale cache entries can reappear.

### 9.7. Invalidation failure

If the event bus/Redis/region does not receive invalidation:
- record the propagation failure;
- reduce/disable positive caching under emergency mode;
- force online introspection for protected/high-risk routes if the AS is healthy;
- fail closed when fresh evidence is missing;
- verify each pod/region via probes;
- do not mark the incident contained until the SLO is met or an approved compensating control is in place.

## 10. Ordered L1/L2/gateway invalidation

| Layer | Example | Revoke action | Evidence |
| --- | --- | --- | --- |
| AS token store | Token status/grant | Mark revoked/disable grant | Admin audit state |
| L1 RS cache | Caffeine/in-memory | Invalidate key/tombstone | Per-pod cache probe |
| L2 shared cache | Redis | Delete/tombstone namespace entry | Cache version/lookup result |
| Gateway/sidecar | Auth decision cache | Purge/reload policy | Synthetic endpoint deny |
| Regional cache | Regional AS/RS replica | Propagate revoke generation | Region probe |
| App session/job | Background job/session | Cancel/re-auth/revoke session | Side-effect counters |
| Downstream policy cache | Tenant/object permission | Invalidate affected decision | Domain authorization test |

Do not assume deleting Redis automatically clears each pod's Caffeine cache. An owner and evidence are required for every layer.

## 11. Fail-closed and behavior when the AS is unavailable

Emergency revocation often coincides with increased AS load, network incidents, or cache invalidation outages. The RS must know when fresh evidence still exists and when it does not.

### 11.1. Decision matrix

| Cache/evidence | AS status | Behavior |
| --- | --- | --- |
| Fresh positive, no revoke signal | AS healthy | Allow after policy/proof checks |
| Fresh positive, newer revoke tombstone | Any AS state | Reject |
| Positive cache past deadline | AS returns `active:false` | Reject |
| Cache miss | AS returns `active:false` | Reject |
| Cache miss | AS 503/timeout | Fail closed |
| Cache expired | AS 503/timeout | Do not use stale positive |
| Cache integrity error | AS unverified | Fail closed |
| Invalidation consumer lag exceeds SLO | AS healthy | Emergency mode/revalidate or disable cache |
| Sender proof missing/invalid | AS `active:true` | Reject bound-token request |

### 11.2. Do not fall back to an authenticated user

Anti-pattern:

```java
// SAI: AS down nhưng tự cấp quyền.
try {
    return introspector.introspect(token);
} catch (Exception unavailable) {
    return defaultAuthenticatedPrincipal("ROLE_USER");
}
```

A dependency error is not an active-token verdict. Do not use `ROLE_USER`, default scopes, or a stale principal beyond policy to keep uptime.

### 11.3. High-risk endpoints have separate policies

Payout, account recovery, admin, key rotation, or sensitive exports may require fresh introspection/strong invalidation or additional step-up. Do not apply a “shorter cache TTL” policy across all endpoints without factoring in AS capacity and SLOs; classify risk by route and threat model.

### 11.4. Circuit breaker

A circuit breaker opening when the AS errors can protect the AS from overload. When open:
- do not fabricate principals;
- use fresh cache only when emergency policy permits and no newer revoke/tombstone exists;
- for protected high-risk routes, fail closed if sufficiently fresh evidence is unavailable;
- record low-cardinality `as_unavailable`/`circuit_open` metrics;
- do not turn circuit breaker open into `active:false` in audit logs.

## 12. Revocation across multi-region and multiple Resource Servers

A token may be used across multiple RS instances or regions. “Revoke at the AS primary” is not enough if an RS reads separate replicas/caches.

### 12.1. Inventory by audience

Example:

| Resource Server | Audience | Caller alias | Region |
| --- | --- | --- | --- |
| Orders | `orders-api` | `orders-rs` | ap-southeast, eu-west |
| Billing | `billing-api` | `billing-rs` | ap-southeast, eu-west |
| Reports | `reports-api` | `reports-rs` | ap-southeast, us-east |

Probes and invalidation must check the exact caller/audience/region. An `active:false` at Orders does not prove Billing has received the deny event.

### 12.2. Regional replication

Check:
- AS primary commit timestamp/version;
- replication lag;
- regional introspection `active` verdict;
- RS cache deadline;
- invalidation event consumer offset/lag;
- stale-fill races;
- whether regional failover could revert to an old replica.

Do not route to a stale replica just to lower RTT during an emergency revocation.

### 12.3. Cross-region event delivery

If the event bus is partitioned:
- record the affected region;
- disable local positive cache or reduce trust per emergency policy;
- query the authoritative AS endpoint if the network route is reliable;
- if fresh authoritative evidence is unavailable, fail closed for protected operations;
- once the partition heals, replay invalidation events and verify state convergence.

### 12.4. Shared cache isolation

If sharing a Redis namespace, cache keys must separate issuer/caller/audience/profile/policy version. Invalidation for Orders must not accidentally delete or retain Billing entries due to an ambiguous key format. Test the same token string across two caller contexts.

## 13. Emergency revocation by incident type

### 13.1. A single exposed bearer access token

1. Confirm the issuer/RS audience and token owner via a secure workflow.
2. Revoke the token at the AS.
3. Verify `active:false` with relevant RS callers.
4. Publish invalidation and evict caches/gateways.
5. Probe protected endpoints and verify zero side effects.
6. Check whether the token was used after the exposure time.
7. If a refresh credential/grant is impacted, expand the revocation.

### 13.2. Refresh-token reuse detected

1. Flag the reuse signal as a security event.
2. Revoke the refresh-token family/session per AS policy.
3. Revoke the grant's access tokens if supported/required by the AS contract.
4. Block further refreshes.
5. Require the user to re-authenticate via a trusted flow.
6. Check for tokens minted after the reuse time.
7. Check RS caches and jobs using already-issued access tokens.

### 13.3. User account compromise

1. Disable the account/identity sessions in the authoritative identity system.
2. Revoke the subject's grants/families per AS capabilities.
3. Identify active client/device sessions and token audiences.
4. Revoke privileged access and refresh credentials.
5. Invalidate caches across all RS instances.
6. Verify post-revoke behavior and side effects.
7. Re-enable the account only after an identity recovery/step-up process.

### 13.4. Client secret/private key compromise

1. Quarantine the client or disable the credential.
2. Rotate the secret/certificate/key per cutover policy.
3. Check whether the attacker could have minted tokens during the exposure window.
4. Revoke grants/token families/client-issued tokens based on risk.
5. Narrow scopes/audiences/client permissions if needed.
6. Inspect AS audits, token issuance, and RS usage.
7. Verify the old credential is no longer accepted.

### 13.5. RS introspection caller credential compromise

1. Rotate the RS caller credential.
2. Revoke the old client credential/disable the key.
3. Restrict the caller's introspection authorization.
4. Check AS audits and source IPs/workload identities.
5. Assess whether token metadata was read without authorization.
6. Do not automatically revoke all user tokens without justification.
7. Deploy the new secret, verify caller auth, and retire the old configuration.

### 13.6. AS token store or revoke endpoint compromise

1. SEV-1/security incident command.
2. Contain issuance/revocation admin surfaces per policy.
3. Preserve AS database/audit/replica evidence.
4. Identify which trust boundaries were breached.
5. Reconcile token/grant state from authoritative records.
6. Revoke/rotate affected clients, grants, and tokens per blast radius.
7. Verify introspection consistency across every RS.
8. Resume issuance only after security owner sign-off.

## 14. Emergency client/secret rotation

Revoking access tokens does not replace rotation if a secret allows minting new tokens.

### 14.1. Rotation with an overlap window

Some client credentials require a short overlap to deploy the new secret:
1. Create the new credential at the AS/secret manager.
2. Deploy to RS/client workloads using secure delivery.
3. Verify authentication with the new credential.
4. Disable/revoke the old credential.
5. Verify all instances have dropped the old credential.
6. Check logs/metrics for zero `client_auth_failed` errors from stale pods.
7. End the overlap by the deadline.

In a compromise incident, overlap may be **unsafe**; the security owner decides whether to disable immediately or use a staged cutover with containment. Do not keep an old secret active long just to avoid a deploy.

### 14.2. Private-key JWT/mTLS credentials

If the AS caller uses private-key JWT or mTLS:
- rotate keys/certificates via trust configuration;
- check JWKS/certificate propagation;
- revoke old keys/certs;
- check clock skew, `kid`, and certificate chain;
- do not log private keys, assertion JWTs, or certificate private material;
- verify the old identity can no longer introspect/revoke after cutover.

### 14.3. Secret rotation does not automatically revoke access tokens

A client secret is the OAuth client's credential; an already-issued access token is a separate object. Rotating the secret can prevent minting new tokens, but does not necessarily make old access tokens inactive. You must revoke tokens/grants or disable the client token family per AS policy and verify via introspection.

## 15. Background jobs, queues, and long-running requests

A token revoked after being used to launch a job may not automatically stop the job.

### 15.1. Jobs that already received a token

- The job runner may have cached `Authentication`/principal.
- Message queues may contain serialized credentials.
- Jobs may run long after the access token expires/is revoked.
- Batch workers may use a separate service account token.
- Downstream APIs may maintain separate caches/authorization state.

Do not serialize raw bearer tokens into message/job state if workload identity or short-lived exchange can be used. Upon revocation, check the job registry and cancellation policy.

### 15.2. In-flight HTTP requests

A request that already passed authentication before the revocation time may have an active transaction running. Determine the boundary:
- does revocation block only new requests or already-authenticated requests too?
- can transaction commits happen after revocation?
- do high-risk operations need authorization re-checks before commit?
- does idempotency/compensation need to be triggered?
- have downstream side effects already been sent?

Do not claim “all access stopped at time T” if only new requests were blocked.

### 15.3. Queue consumers

If a queue event was authorized at enqueue time:
- check permissions at enqueue and/or execution per policy;
- avoid storing the original access token in the payload;
- jobs using workload identities can be revoked independently;
- cancellation/deny markers must be checked at the consumer;
- replay/dead-letter queues also need policies.

### 15.4. Long-running streams/WebSockets

HTTP authentication at handshake time may not automatically revalidate throughout the stream. For WebSockets/SSE/streaming:
- enforce a max session lifetime;
- revalidate by interval/risk policy;
- push disconnect/revoke events;
- close active connections when an identity/grant is revoked;
- inspect gateway and backend connection registries.

## 16. Emergency verification: proving denial everywhere

A revocation incident is only considered contained when there is **evidence across the entire scope**.

### 16.1. Verification matrix

| Layer | Probe | Expected |
| --- | --- | --- |
| AS authoritative store | Admin/audit query | Token/grant revoked |
| AS introspection | Proper caller per RS | `active:false` |
| Orders L1 | Per-pod cache lookup | Miss/tombstone/inactive |
| Orders L2 | Redis namespace | No positive entry |
| Billing L1/L2 | Per-pod/Redis | No positive entry |
| Reports L1/L2 | Per-pod/Redis | No positive entry |
| Gateway/sidecar | Protected endpoint probe | Deny |
| Regional replicas | Introspection per region | Inactive after consistency bound |
| Background jobs | Job registry/worker probe | Cancelled/re-authorized |
| Long-lived sessions | Session registry | Closed/revoked |
| Business side effects | DB/payment/export counters | No unauthorized operation |

### 16.2. Probe using synthetic requests

Using an approved harness, inject test credentials/secure test references and check:
- authentication result;
- authorization result;
- expected HTTP status;
- `SecurityContext`/principal absent when inactive;
- handler not invoked;
- DB/payment/export side effect count unchanged.

Do not paste real tokens into curl history, CI output, or probe logs. If token-specific AS record checks are needed, use the protected admin console.

### 16.3. Status code is not enough

- 401 usually indicates the bearer credential was not authenticated.
- 403 may mean authenticated but lacking scope/role or denied by domain policy.
- 503 may indicate the AS is unavailable.
- 200 from a public/health route does not prove the token was revoked.
- Custom error mappings may alter the status code.

Check the decision reason via safe test hooks and side effects; do not rely on a single HTTP code.

### 16.4. Every region/pod must have evidence

One canary pod denying does not prove all pods deny. Probe according to the inventory:
- all RS audiences;
- all deployments/regions;
- gateways/sidecars;
- L1 cache nodes;
- background workers;
- downstream authorization caches.

If the inventory is incomplete, the incident status must state **containment not yet comprehensively verified**.

## 17. Revoke enforcement SLO and propagation time

Define the metric from AS revoke commit until all protected RS instances deny.

\[
T_{\mathrm{enforcement}} =
T_{\mathrm{AS\ commit}}
+ T_{\mathrm{event\ delivery}}
+ T_{\mathrm{cache\ invalidation}}
+ T_{\mathrm{verification}}
\]

This is a component breakdown for investigation; in practice steps may run in parallel. Measure the **worst relevant path**, not just the average.

### 17.1. Example SLOs

| Risk class | Illustrative target | Possible measures needed |
| --- | --- | --- |
| Low-risk read | Bounded seconds per policy | Short positive cache + invalidation |
| Sensitive data read | Shorter than low-risk | Faster invalidation/fresh introspection |
| Payment/admin/credential change | Near-immediate policy | Fresh state/strong propagation/step-up |
| AS compromise | Emergency containment | Disable issuance + force deny/reconcile |

Time targets must be approved by the security/product owner; these are not RFC values.

### 17.2. Measure p50/p95/p99 and max

A region with a 100 ms p50 while another region takes 60 seconds is still a serious issue. Track:
- AS commit-to-event;
- event delivery per region;
- consumer processing;
- cache eviction;
- last positive cache hit;
- first deny probe;
- maximum stale acceptance;
- retry/dead-letter counts.

### 17.3. TTL is only an upper bound if respected everywhere

A 5-second positive TTL does not guarantee revoke lag under 5 seconds if:
- a cache hit refreshes the TTL;
- L1 resets TTL when hydrating from L2;
- a stale-fill race writes the entry after revocation;
- the gateway has a different cache;
- a regional replica is stale;
- a worker holds the principal in memory;
- clock skew is large.

Absolute deadlines, event delivery, and in-flight behavior must all be tested.

### 17.4. Clocks and ordering

Use timestamps/monotonic versions for event ordering. Wall-clocks can skew across regions; do not compare `revoked_at` timestamps alone without clock discipline. An AS-issued version/fencing token or monotonic sequence can be more reliable than raw timestamps.

## 18. Security audit and evidence without raw tokens

Emergency revocation requires auditing without creating another credential leak vector.

### 18.1. Sample audit event

```json
{
  "event": "oauth.emergency_revoke",
  "incident_id": "INC-2030-0042",
  "issuer_alias": "auth-primary",
  "scope_type": "refresh_token_family",
  "affected_resource_group": "orders,billing",
  "initiated_by_role": "security_on_call",
  "approval_reference": "SEC-APPROVAL-18",
  "result": "as_revocation_confirmed",
  "propagation_result": "all_regions_verified",
  "started_at": "2030-01-01T00:00:00Z",
  "completed_at": "2030-01-01T00:00:03Z"
}
```

Contains no raw token, refresh token, secret, `sub`, email, or token fingerprint. `incident_id` and `approval_reference` are internal system identifiers and also require access/retention policies.

### 18.2. Minimum required audit fields

- Actor/role/approval and timestamp.
- AS alias/issuer.
- Action scope (token, family, grant, client, subject).
- Reason per taxonomy.
- AS revoke request result.
- Introspection/RS verification outcomes.
- Cache/event propagation results.
- Affected regions/RS inventory.
- Exceptions/compensating controls and sign-off.

### 18.3. Do not log raw tokens to prove revocation

An AS internal record ID can link the event to token state in a protected audit store. Do not place that ID/secret in general logs or metrics if it creates a stable tracking handle. Evidence can be the AS state transition ID and verified inactive outcome.

### 18.4. Retention and access

Incident evidence may contain identity/authorization metadata. Retain per policy, encryption/RBAC, access/export audits, and legal hold when needed. Do not upload raw dumps to unapproved chat/tickets/third-party tools.

## 19. Incident communication

### 19.1. Internal updates

Updates must answer:
- which credential/grant type is affected;
- RS/audience/region scope;
- whether the revoke request has been sent;
- whether the AS state has been verified;
- how far cache invalidation has progressed;
- which places remain stale/unknown;
- whether protected operations are blocked;
- decisions to disable client/issuance;
- ETA and owner for the next step.

Do not include token strings, client secrets, DPoP proofs, or raw log snippets.

### 19.2. Client/user communication

If users must re-authenticate or clients must rotate credentials:
- explain the required action;
- deadline/cutover window;
- approved endpoint/flow;
- impact and retry behavior;
- support path;
- never ask them to send tokens/secrets via email/chat.

### 19.3. Status vocabulary

| Status | Meaning |
| --- | --- |
| `DETECTED` | Signs of an incident exist |
| `SCOPED` | Preliminary scope determined |
| `AS_REVOKE_REQUESTED` | Revoke request sent |
| `AS_REVOKE_CONFIRMED` | AS authoritative state verified |
| `PROPAGATING` | Caches/regions receiving invalidation |
| `PARTIALLY_CONTAINED` | Some RS instances deny, others still unverified |
| `CONTAINED` | All identified paths deny per SLO |
| `RECOVERY` | Restoring issuance/client after controls |
| `CLOSED` | Evidence/postmortem/action owners finalized |

Do not transition from `AS_REVOKE_REQUESTED` to `CONTAINED` just because the endpoint returned 200.

## 20. Recovery and rollback after emergency revocation

### 20.1. Revocation generally cannot be rolled back like a config deploy

Once a token/grant is revoked, issuing a new token or requiring re-authentication is typically the recovery path. Do not “unrevoke” an old token unless the AS has clear semantics and security owner approval; normally treat a revoked token as terminal.

### 20.2. Client recovery

- Create new credentials and verify.
- Re-enable the client via staged rollout.
- Issue new grants/tokens under least privilege.
- Check audience/scope/expiry and token profile.
- Monitor issuance, introspection, and error rates.
- Do not restore old secrets or cached active entries.

### 20.3. Cache recovery

Re-enable positive caching only when:
- event consumers are healthy;
- cache namespaces are correct;
- tombstone/version states are reconciled;
- TTL uses an absolute deadline;
- revoke propagation SLO is proven;
- AS capacity and rate budgets are sufficient;
- no stale-fill race remains unresolved.

### 20.4. Rollback mistakes to avoid

- Rolling back code to a version without revocation checks.
- Rehydrating Redis from an old snapshot containing pre-revocation positive entries.
- Re-enabling a compromised client secret.
- Allowing stale active during an AS outage to increase availability.
- Deleting tombstones to save cache memory before the old TTL expires.
- Temporarily using `permitAll`/default roles to fix 401/503s.

## 21. Common mistakes in emergency revocation

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Only calling RFC 7009 then closing the incident | Caches still accept the token | End-to-end verification |
| Assuming HTTP 200 means all RS deny | False containment status | Probe per RS/region |
| Revoking only access token, forgetting refresh token | Attacker mints new tokens | Family/grant assessment |
| Rotating client secret without revoking issued tokens | Old access tokens stay active | Separate token/grant revocation |
| Revoking user grant but forgetting service account | Workload continues access | Inventory client identities |
| Clearing Redis but forgetting L1 | Pods still use positive cache | Per-pod invalidation |
| Forgetting API gateway/sidecar cache | Edge lets requests through | Gateway owner/probe |
| Unauthenticated invalidation events | Attacker spoofs revokes or poisons state | Signed/secured events |
| Duplicate/out-of-order events | Inconsistent cache state | Idempotency/version/fencing |
| Stale-fill race | Positive entry reappears | Tombstone/CAS/version |
| Sliding TTL | Stale token lives indefinitely | Absolute deadline |
| Token-only cache key | Cross-RS/context confusion | Context-scoped key |
| Treating AS 503 as `active:false` | Wrong audit/alert | Error taxonomy |
| Treating AS 503 as `active:true` | Fail-open | Fail closed |
| Unbounded retries | AS overload | Budget/backoff |
| Calling revoke endpoint on wrong issuer | Real token stays active | Trusted issuer inventory |
| Probing with wrong caller context | Results do not reflect RS | Probe per caller/audience |
| Testing only one pod | Other regions still accept | Full inventory |
| Forgetting jobs/queues/WebSockets | Access continues via sessions/jobs | Long-running workload plan |
| Revoking proof token but caching proof | Bound-token bypass | Per-request proof |
| Logging token in incident ticket | Expands exposure | Secure evidence workflow |
| Re-enabling old secret | Compromise returns | Rotation/cutover verification |

### 21.1. Four mandatory questions before closing

1. **Which object did the AS revoke?** Token, refresh family, grant, client, or subject sessions?
2. **Who can still mint new tokens?** Refresh token, client secret, device session, or compromised account?
3. **Where does positive evidence still remain?** L1/L2/gateway/replica/job/long-lived connection?
4. **What evidence proves every path denies?** Which probes, which callers, which regions, at what timestamp, and which side effects were checked?

## 22. Test strategy for emergency revocation

You should not write only unit tests for a `revoke()` function. You must test AS semantics, cache propagation, the RS filter chain, and business side effects.

### 22.1. Test layers

| Layer | Goal | Example |
| --- | --- | --- |
| AS contract | RFC 7009/7662 behavior | Revoke, idempotent request, active false |
| Unit | Decision logic | Scope of revoke, TTL, tombstone precedence |
| Cache integration | L1/L2 invalidation | Redis + Caffeine + stale fill |
| Spring RS integration | Real Bearer flow | active false → 401/no principal |
| Multi-RS E2E | Caller/audience/region | Orders/Billing/Reports deny |
| Concurrency | In-flight requests | No stale refill |
| Chaos | AS/Redis/event bus outage | Fail closed |
| Operations drill | Human runbook | Approval, audit, communication |
| Security regression | No bypass | No default principal, no stale token |

### 22.2. Synthetic token fixtures

- Token strings do not represent production tokens.
- AS test client credentials come from an isolated test secret store.
- Test token records include issuer, audience, scope, expiry, and grant/family relation.
- Fixtures can trigger revocation and inactive introspection.
- CI output must not print raw synthetic tokens; logs must be sanitized.
- Use a controllable Clock/ticker and deterministic event versions.

### 22.3. Testing revocation idempotency

Calling revoke twice must not reactivate or corrupt state. RFC 7009 semantics avoid disclosing token existence; the AS may return success for an already-invalid/unknown token. Test the observable contract rather than expecting a single internal database transition.

### 22.4. Testing no principal/no side effect

For a revoked token:
- authentication provider rejects;
- SecurityContext has no authenticated principal;
- controller/service handler is not invoked;
- DB mutation/payment/export side effect count stays unchanged;
- logs/metrics only record safe reasons.

### 22.5. Testing before and after cache expiry

- Before revoke: token valid.
- Revoke commits.
- Immediately after: invalidation event/tombstone must block.
- Simulate event delay: measure maximum stale window.
- Reproduce stale-fill race: no positive resurrection.
- Test cache restore/restart: tombstone/version still wins.

## 23. Matrix of 80 emergency revocation test scenarios

This table is a set of **test requirements**, not a claim that 80 automated tests have been executed. Each row needs an owner, test layer, fixture, expected outcome, and execution evidence.

| # | Test scenario | Mandatory assertion |
| ---: | --- | --- |
| 1 | RFC 7009 revoke valid access token | AS processes request per contract |
| 2 | Revoke already-inactive token | Idempotent/HTTP semantics accurate |
| 3 | Revoke non-existent token | Does not leak existence via response |
| 4 | Missing form `token` | Request rejected |
| 5 | `token_type_hint` omitted | AS still handles lookup per contract |
| 6 | Hint access but token is refresh | Hint does not replace actual token validation |
| 7 | Wrong caller credentials | Revocation not executed without authorization |
| 8 | Caller lacks revoke permission | Authorization rejected |
| 9 | HTTP 429 revoke endpoint | Bounded retry/backoff |
| 10 | HTTP 503/timeout | Reconcile state because request may have committed |
| 11 | Revoke token on right issuer | Token state changes at authoritative AS |
| 12 | Sent to wrong issuer/AS | Do not close incident; target token still checked |
| 13 | Active token introspection before revoke | `active:true` per fixture |
| 14 | Introspection after revoke | `active:false` after propagation |
| 15 | HTTP 200 `active:false` | RS creates no principal |
| 16 | HTTP 200 missing `active` | Protocol error/fail closed |
| 17 | HTTP 200 `active:"false"` string | Reject wrong type |
| 18 | AS 401 caller auth failed | Do not confuse with inactive token |
| 19 | AS 503 cache miss | Fail closed |
| 20 | AS 503 cache expired | Do not use stale positive |
| 21 | Revoke access token | Exact access token becomes inactive |
| 22 | Revoke refresh token | Refresh token cannot mint new tokens |
| 23 | Refresh revoke related access tokens | SHOULD behavior per AS contract verified |
| 24 | Does access revoke also revoke refresh token | MAY behavior per AS contract verified |
| 25 | Revoke grant | All related tokens per policy invalidated |
| 26 | Revoke refresh family | No member continues refreshing |
| 27 | Refresh token reuse detection | Family/session revoked per policy |
| 28 | Disable OAuth client | Client cannot mint new tokens |
| 29 | Rotate client secret | Old credential rejected after cutover |
| 30 | Old access token after secret rotation | Revoked separately if policy requires |
| 31 | RS introspection secret exposed | Rotate RS caller credentials |
| 32 | Old RS caller secret after rotation | AS rejects old caller |
| 33 | User account disable | Grants/sessions revoked per contract |
| 34 | Privileged client compromise | Scope/client blast radius handled |
| 35 | AS admin compromise | Incident escalation/containment |
| 36 | L1 cache positive entry | Invalidation/tombstone blocks reuse |
| 37 | L2 Redis positive entry | Delete/tombstone in right namespace |
| 38 | Gateway decision cache | Protected route denies |
| 39 | Sidecar cache | All sidecars receive invalidation |
| 40 | Multi-region cache | All regions converge |
| 41 | Same token Orders/Billing context | Cache namespaces do not cross-share |
| 42 | Duplicate invalidation event | Consumer is idempotent |
| 43 | Out-of-order invalidation event | Version/fencing prevents state rollback |
| 44 | Event bus partition | Emergency cache disable/revalidate policy |
| 45 | Consumer dead-letter queue | Lag/failures alerted |
| 46 | Stale-fill race | Old active response does not overwrite tombstone |
| 47 | Premature tombstone eviction | Test detects stale resurrection |
| 48 | L1 hydrates from L2 near expiry | Absolute deadline preserved |
| 49 | Sliding TTL hit | Does not extend positive cache |
| 50 | Redis restart/restore old snapshot | Reconciles tombstones/versions |
| 51 | Stale AS replica after revoke | Revoke lag measured/bounded |
| 52 | Failover to another replica | Does not accept stale token |
| 53 | In-flight request during revoke | Side-effect boundary verified |
| 54 | Background job using revoked token | Job cancelled/re-authorized per policy |
| 55 | Queue message replay | Does not bypass current authorization |
| 56 | WebSocket/SSE session | Revoke disconnects/revalidates |
| 57 | Active DPoP token with invalid proof | Request rejected |
| 58 | Wrong mTLS-bound token certificate | Request rejected |
| 59 | Sender-bound token cache hit | Proof still checked every request |
| 60 | High-risk payout route | Freshness/step-up policy enforced |
| 61 | Missing Authorization header | Protected route denies |
| 62 | Revoke then protected GET request | 401/no principal per contract |
| 63 | Revoke then POST write request | No business side effect |
| 64 | Authenticated token missing scope | 403/insufficient scope per policy |
| 65 | Wrong audience after revoke | No principal created |
| 66 | Wrong issuer after revoke | No principal created |
| 67 | Expired token during revoke | Audit distinguishes expired vs revoke if AS provides |
| 68 | Revocation API response 200 | Does not conclude all RS deny |
| 69 | Probe with right caller context | Introspection verdict matches RS |
| 70 | Probe with different caller context | Does not substitute for verification |
| 71 | Probe all RS pods | Every pod denies after propagation |
| 72 | Probe all regions | No stale region |
| 73 | Business DB side effect counter | No unauthorized write |
| 74 | Payment/export side effect | No unauthorized payout/export |
| 75 | Audit event | Has actor, scope, approval, timestamps |
| 76 | Logs/metrics | No raw token/client secret |
| 77 | Incident ticket/export | No bearer/refresh token |
| 78 | AS caller credential rotation | Old secret no longer works |
| 79 | Client/grant recovery | New token least privilege; old token still inactive |
| 80 | Post-incident replay/rollback | Cache restore does not resurrect token |

### 23.1. Priority release gates

**P0:** revoke semantics, active false, caller auth, cache invalidation, stale-fill race, AS outage fail-closed, all-RS/region probes, no side effects, client/refresh family compromise.

**P1:** long-running jobs/streams, multi-region failover, event bus replay, credential rotation, proof binding, and audit/communication.

**P2:** scale drills, extreme token spraying, cache restore chaos, multi-hour incident exercises. For payment/admin systems, some P1/P2 items become blocking P0 depending on risk appetite.

### 23.2. What does a test prove?

A passing tombstone unit test proves **decision logic**, not that the AS received the revocation. A MockMvc test using a synthetic opaque token might not call AS HTTP. A probe on one pod does not prove all regions deny. Clearly document coverage per layer and execution evidence.

## 24. Gherkin: handling revocation and verifying deny

```gherkin
Feature: Emergency revocation opaque access tokens

  Scenario: Revoke một access token bị lộ
    Given AS đã cấp synthetic opaque access token T cho orders-api
    And Orders có positive cache entry cho T
    When security operator revoke T qua RFC 7009
    And AS xác nhận token state inactive
    And invalidation event tới mọi Orders pod
    Then introspection trả active false
    And GET protected Orders bị từ chối
    And không có business side effect

  Scenario: HTTP 200 revoke không tự chứng minh containment
    Given revoke endpoint trả HTTP 200 cho request T
    When incident commander kiểm tra trạng thái
    Then incident vẫn chưa là CONTAINED
    Until AS state, caches, gateways, regions và RS probes đã được xác minh

  Scenario: Refresh token bị compromise
    Given refresh token family F bị compromise
    When AS revoke refresh token và family theo policy
    Then không thể mint access token mới từ F
    And access tokens liên quan bị revoke theo AS capability
    And mọi RS cache được invalidated

  Scenario: AS outage trong lúc revoke
    Given revoke request timeout và kết quả commit chưa rõ
    When operator kiểm AS authoritative state
    Then không tuyên bố revoke confirmed
    And RS không cấp principal khi thiếu fresh evidence
    And operator reconcile request theo AS contract

  Scenario: Invalidation event bị trễ
    Given AS đã commit revoke
    And một region chưa nhận event
    When emergency propagation SLO bị vượt
    Then incident ở trạng thái PARTIALLY_CONTAINED
    And region đó disable stale positive cache hoặc fail closed
    And on-call được alert

  Scenario: Stale-fill race
    Given request A bắt đầu introspection trước revoke
    And AS trả active true cũ sau khi revoke event đã commit
    When request A hoàn thành cache write
    Then tombstone/version fencing chặn positive entry cũ
    And request B bị từ chối

  Scenario: AS 503 không bị coi là active false
    Given AS introspection trả 503
    And RS không có fresh positive evidence
    When client gọi protected API
    Then RS fail closed
    And audit ghi as_unavailable riêng inactive

  Scenario: Wrong RS caller không xác minh được revoke
    Given Orders caller đã probe active false cho T
    And Billing caller context chưa được kiểm
    When incident commander xem status
    Then Billing vẫn là NOT_VERIFIED
    And incident không được đóng toàn bộ

  Scenario: Client secret rotation không tự revoke old tokens
    Given OAuth client C có secret bị lộ và đã rotate secret
    And C đã phát hành access token T trước rotation
    When RS introspect T
    Then quyết định revoke T theo grant/client incident policy
    And không giả định secret rotation đã làm T inactive

  Scenario: Sender-constrained token vẫn cần proof
    Given AS trả active true cho token có cnf
    And current request không có DPoP/mTLS proof hợp lệ
    When RS xử lý token
    Then RS từ chối request
    And không dùng cached proof result từ request khác

  Scenario: Revoke user grant và cancel background job
    Given user grant G đã bị revoke
    And background job J còn giữ authorization context cũ
    When worker J kiểm current authorization
    Then J bị cancel hoặc re-authorize theo policy
    And không tạo side effect trái phép

  Scenario: Multi-region convergence
    Given AS primary đã commit revoke version V
    And Orders Billing Reports chạy ở nhiều regions
    When invalidation V được phát và probes chạy
    Then mọi protected path được xác minh deny
    And max revoke enforcement lag nằm trong SLO

  Scenario: Audit không chứa bearer token
    Given operator revoke một synthetic token
    When audit event được ghi
    Then audit có actor, incident id, scope và result
    And audit không chứa raw token, refresh token hoặc client secret

  Scenario: Recovery sau revoke
    Given token cũ đã bị revoke và client đã rotate credential
    When client được re-enable theo staged rollout
    Then chỉ token mới theo least privilege được chấp nhận
    And token cũ vẫn inactive

  Scenario: Rollback không khôi phục stale cache
    Given một release đã ghi tombstone cho token T
    When service rollback và Redis snapshot cũ được restore
    Then tombstone/version vẫn có precedence
    And token T không được chấp nhận lại
```

Gherkin is a **behavioral specification**; step definitions, an AS test instance, a cache/event harness, synthetic tokens, and probes are needed to turn it into executable tests.

## 25. Sample incident timeline and status report

### 25.1. Sample timeline

| Time | Event | Evidence |
| --- | --- | --- |
| T+00:00 | Token exposure detected | Incident ID, source |
| T+00:02 | Incident commander/severity | Preliminary scope |
| T+00:04 | Revoke request sent to AS | Request reference, no raw token |
| T+00:05 | AS revoke confirmed | Protected AS audit |
| T+00:06 | Invalidation event published | Event ID/version |
| T+00:07 | L1/L2/gateway eviction | Consumer lag/ack |
| T+00:09 | Orders/Billing probes deny | Per-region probe IDs |
| T+00:10 | Background jobs cancelled | Job counters |
| T+00:12 | Monitor attempts/reuse | Safe metrics |
| T+00:30 | Containment sign-off | Owner + evidence |
| T+24h | Post-incident review | Root cause/actions |

Timestamps are illustrative only; use synchronized clocks/monotonic ordering and retain incident evidence per policy.

### 25.2. Incident update template

```text
Incident ID:
Severity:
Credential category:
Issuer / AS alias:
Affected client / grant / family:
Affected audiences / RS / regions:
AS revoke status:
Introspection verification:
Cache invalidation status:
Background jobs / long-lived sessions:
Last stale-positive observation:
Protected side-effect verification:
Outstanding unknowns:
Next action / owner / deadline:
Status: DETECTED | SCOPED | AS_REVOKE_REQUESTED |
        AS_REVOKE_CONFIRMED | PROPAGATING |
        PARTIALLY_CONTAINED | CONTAINED | RECOVERY | CLOSED
```

Do not add raw bearer tokens, refresh tokens, client secrets, DPoP proofs, private keys, or raw introspection responses to the template.

### 25.3. Status vocabulary

| Status | Meaning |
| --- | --- |
| `DETECTED` | Signs of an incident exist |
| `SCOPED` | Preliminary scope determined |
| `AS_REVOKE_REQUESTED` | Revoke request sent |
| `AS_REVOKE_CONFIRMED` | AS authoritative state verified |
| `PROPAGATING` | Caches/regions receiving invalidation |
| `PARTIALLY_CONTAINED` | Some RS instances deny, others still unverified |
| `CONTAINED` | All identified paths deny per SLO |
| `RECOVERY` | Restoring issuance/client after controls |
| `CLOSED` | Evidence/postmortem/action owners finalized |

Do not transition from `AS_REVOKE_REQUESTED` to `CONTAINED` just because the endpoint returned 200.

## 26. Metrics and alerts for revoke operations

### 26.1. Recommended metrics

| Metric | Safe labels | Purpose |
| --- | --- | --- |
| `oauth_revocation_requests_total` | AS alias, result, token type class | Revoke attempts |
| `oauth_revocation_confirmed_total` | AS alias, scope type | Confirmed transitions |
| `oauth_invalidation_events_total` | region, result | Event delivery |
| `oauth_invalidation_lag_seconds` | region, RS | Propagation delay |
| `oauth_cache_tombstones` | cache tier, RS | Active deny markers |
| `oauth_stale_positive_rejected_total` | RS, region | Fencing effectiveness |
| `oauth_introspection_inactive_total` | RS, AS alias | Verified inactive |
| `oauth_introspection_unavailable_total` | RS, AS alias | Dependency failures |
| `oauth_revoke_enforcement_lag_seconds` | RS, region, risk class | Commit-to-deny |
| `oauth_revocation_probe_failures_total` | RS, region, reason enum | Verification failures |
| `oauth_refresh_reuse_detected_total` | client class, result | Family compromise |
| `oauth_rs_caller_rotation_failures_total` | RS alias, environment | Credential rotation |
| `oauth_background_job_cancelled_total` | workload, result | Long-running cleanup |

Do not use tokens, token hashes/HMAC fingerprints, `sub`, email, `jti`, unbounded raw audience strings, or client-supplied labels.

### 26.2. Recommended alerts

- Revoke event consumer lag exceeds SLO.
- A region has not acknowledged invalidation.
- `active:true` appears in probes after revoke confirmation.
- Tombstone count drops unexpectedly before the TTL window ends.
- Cache positive hit after expiry/tombstone.
- AS caller auth 401/403 spikes after rotation.
- AS 429/503 or timeouts spike sharply during an emergency.
- Refresh-token reuse detected.
- Protected side effects still occur after a deny probe.
- Invalidation DLQ has unprocessed events.

### 26.3. Do not alert on raw tokens

Alerts must only contain incident ID, RS/region/AS alias, reason, and timestamp. Do not send raw tokens to PagerDuty/Slack/email webhooks; information linking to a specific token must stay in the secure incident store.

## 27. Post-incident review

After containment, determine **why the token was compromised**, **why revocation took as long as it did**, and **why controls worked or failed**.

### 27.1. Root-cause questions

- Where did the token/secret leak from: browser, gateway, logs, CI, support, code, endpoint?
- Were scopes/audiences overly broad?
- Were access token TTL/cache TTL appropriate for the risk?
- Did refresh rotation/reuse detection work?
- How long did AS revoke commit take?
- Were event bus/Redis/L1/regions stale?
- Was there a stale-fill race?
- Which RS accepted the token after revocation?
- Did in-flight requests/jobs produce side effects?
- Were caller credentials used without authorization?
- Did logging/monitoring leak raw tokens?
- How was the incident detected, and was there delay?
- Were the runbook/approval/escalation clear?

### 27.2. Action items with owners/deadlines

Categorize:
- immediate fix: revoke, rotate, disable unsafe logging;
- short-term: cache invalidation/fencing/TTL, tests, alerts;
- medium-term: AS architecture, event consistency, token family model;
- long-term: least privilege, client inventory, workload identity, regional reliability.

Do not close an action item simply by “wrote documentation”; test/measurement evidence is required.

### 27.3. Blameless yet accountable

Document config/technical/process factors, remediation owners, and due dates. Do not include raw credentials in the postmortem or blame an individual instead of fixing the control.

## 28. Checklist before declaring CONTAINED

### AS/token state

- [ ] Right issuer/AS and right token/grant/family/client scope.
- [ ] RFC 7009 request processed by AS per contract.
- [ ] HTTP 200 not mistaken for all RS denying.
- [ ] AS authoritative state/audit confirms the target is revoked.
- [ ] Introspection returns `active:false` across relevant caller contexts.
- [ ] Refresh-token family/grant handled if there is risk of minting new tokens.
- [ ] Client/account/RS caller credentials disabled/rotated as needed.
- [ ] No remaining path for the attacker to issue new tokens.

### Cache and propagation

- [ ] L1 on all RS pods invalidated/tombstoned.
- [ ] L2 Redis/cache namespace handled.
- [ ] Gateway/sidecar decision caches invalidated.
- [ ] Event bus consumer lag/DLQ within limits.
- [ ] Stale-fill race prevented by fencing/tombstones.
- [ ] TTL is absolute, not sliding refresh.
- [ ] AS replicas/regions have converged.
- [ ] Cache restore/rollback cannot resurrect the token.

### Resource Server and workloads

- [ ] Orders/Billing/Reports probed for each caller/audience.
- [ ] All regions/pods verified against inventory.
- [ ] Revoked token creates no principal.
- [ ] Protected handler/DB/payment/export side effects equal zero.
- [ ] Background jobs/queues/streams cancelled or re-authorized.
- [ ] mTLS/DPoP proofs still verified per request.
- [ ] AS outage does not trigger a fallback principal.
- [ ] High-risk routes have freshness/step-up controls.

### Operations and evidence

- [ ] Incident commander/security owner sign-off.
- [ ] Incident status and timeline backed by evidence.
- [ ] Audit records actor/approval/scope/result/timestamps.
- [ ] No raw tokens/secrets in logs/tickets/alerts.
- [ ] Revoke enforcement lag within SLO or approved exception.
- [ ] Post-containment monitoring maintained.
- [ ] User/client communication performed via secure channels.
- [ ] Postmortem/action owners/deadlines created.
- [ ] Recovery does not re-enable old credentials or stale caches.

## 29. Self-check questions

1. How does emergency revocation differ from a normal logout?
2. What two distinct tasks do RFC 7009 and RFC 7662 solve?
3. Why does RFC 7009 HTTP 200 not prove all RS instances have rejected the token?
4. Is `token_type_hint` required?
5. What conditions can `active:false` represent?
6. Why is AS HTTP 503 not an inactive token?
7. How can revoking an access token affect the related refresh token under RFC 7009?
8. What is recommended for access tokens under the same grant when revoking a refresh token?
9. Why might revoking only the access token be insufficient when a refresh token is compromised?
10. When should a grant/family be revoked instead of a single token?
11. Does client secret rotation automatically revoke already-issued access tokens?
12. How does an exposed RS introspection credential differ from an exposed user access token?
13. When the AS is compromised, why must incident command be expanded?
14. Which cache layers can retain `active:true`?
15. Why does clearing Redis not automatically clear L1 Caffeine?
16. In what sequence does a stale-fill race occur?
17. What role does a tombstone play?
18. Why do invalidation events need authentication and versioning?
19. How can sliding TTL keep a stale token alive indefinitely?
20. Which contexts must cache keys be namespaced by?
21. Why must the same token string not share a principal between Orders and Billing?
22. How should AS outages and cache misses be handled?
23. When may a positive cache still be used during an emergency?
24. What freshness policies might high-risk routes require?
25. Does one pod denying prove all regions deny?
26. Why must probes use the proper caller/audience context?
27. How can HTTP 401/403/503 differ during verification?
28. Why must side effects be checked rather than just status codes?
29. Does an in-flight HTTP request stop automatically when a token is revoked?
30. How can a background job/queue keep acting after revocation?
31. What mechanisms do WebSockets/SSE need to react to revocation?
32. What can cause a DPoP/mTLS-bound token to be bypassed if cached?
33. From what point to what point should revoke enforcement lag be measured?
34. Why is p50 insufficient to confirm propagation?
35. How does wall-clock skew affect event ordering?
36. When is disabling an OAuth client necessary?
37. Does rotating an RS caller secret require revoking user tokens?
38. How can raw tokens be avoided in incident evidence?
39. When does an incident transition to `AS_REVOKE_CONFIRMED`?
40. When can it transition to `CONTAINED`?
41. Why must a rollback not restore an old Redis snapshot?
42. Why are HTTP 200 revoke and `active:false` still insufficient for closeout?
43. What event bus/Redis failure modes need testing?
44. How do you distinguish an AS caller auth failure from user token revocation?
45. Why should token spraying not be handled by logging raw tokens?
46. What metrics are needed for emergency revocation?
47. When is user re-authentication needed?
48. Which root causes should a postmortem focus on?
49. How do you prove all protected business operations have stopped?
50. Which checklist items must pass before declaring an incident contained?

## 30. Key takeaways

**Emergency revocation is the process of blocking access across the token's entire path.** The AS must revoke the right token/grant/family/client; introspection must reflect `active:false`; all positive caches, gateways, regions, and workers must receive the deny; the RS must fail closed when fresh evidence is lacking; and operations must prove protected side effects have stopped.

Invariants:

- RFC 7009 HTTP 200 does not prove the token existed or that every RS has denied it.
- RFC 7662 `active:false` is an inactive verdict, not a single reason code.
- Refresh token/family/grant/client compromises can allow minting new tokens if not contained at the proper scope.
- Rotating a client secret does not automatically revoke already-issued access tokens.
- Invalidation must cover L1, L2, gateways, sidecars, regions, jobs, and long-lived sessions.
- Events require authenticated transport, idempotency, version/fencing, and tombstones.
- Do not use stale positive evidence past the deadline; do not fall back to a default principal during an AS outage.
- Every RS caller/audience/region must be probed; status codes do not replace side-effect verification.
- mTLS/DPoP proofs must still be verified on every request.
- Incident audits/runbooks must never record raw bearer/refresh tokens, client secrets, or proofs.
- Only declare `CONTAINED` when every path in the blast radius denies within the SLO or an approved compensating control is in place.

```text
Detect -> Classify -> Contain issuance/client
      -> RFC 7009 revoke token/family/grant
      -> Verify AS state + RFC 7662 active:false
      -> Publish authenticated invalidation/tombstone
      -> Evict L1/L2/gateway/regions
      -> Probe every RS + jobs + long-lived sessions
      -> Assert no protected side effects
      -> Monitor + audit + recover + postmortem
```

**Successful revocation at the AS is the start of propagation; containment is only complete when every affected access path has been verified to deny.**

### Standards and references

**OAuth and token lifecycle:**

- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoke request, client authentication, and response semantics.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, metadata, and RS caller authorization.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access/refresh tokens, grants, and client roles.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer token handling and `invalid_token`/`insufficient_scope`.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): security guidance for OAuth deployments.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS client auth and certificate-bound tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): proof-of-possession and replay protections.

**Spring, incident response, and operations:**

- [Spring Security — Opaque Token Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): introspection and resource server behavior.
- [Spring Security — Authentication Architecture](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html): authentication provider and SecurityContext.
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session invalidation and lifecycle.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): credential rotation and secret handling.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): audit/logging and sensitive data.
- [NIST SP 800-61 Rev. 2 — Computer Security Incident Handling Guide](https://csrc.nist.gov/pubs/sp/800/61/r2/final): incident response lifecycle (cross-reference with the current guidance version in your organization).
- [Google SRE Book — Managing Incidents](https://sre.google/sre-book/managing-incidents/): incident command, communication, and response.
- [OpenTelemetry — Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/): telemetry labels and attributes.

*Endpoints, clients, regions, incident IDs, JSON events, timestamps, TTLs, and test fixtures are examples. Revoke/family/consent semantics must be verified against your AS implementation and internal contracts; there is no single standard bulk-revoke API across all ASes. This STEP 4 lesson is reference learning material/runbook and does not claim that revocations have been executed, tests run, or specialist Content QA completed in STEP 6.*
