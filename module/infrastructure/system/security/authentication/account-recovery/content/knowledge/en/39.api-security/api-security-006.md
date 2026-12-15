# Recovery API versioning

## 1. An old version can become a weaker recovery path

**Recovery API versioning** is the practice of maintaining and transitioning the API contract of a recovery flow as data structures, states, or user experiences evolve. For this capability, versioning directly affects account takeover risk.

Suppose a product has two recovery completion paths:

```text
POST /api/v1/password-reset/complete
POST /api/v2/recovery/password
```

The new version requires additional evidence when risk is detected. The old version still accepts the same token type and only checks that the token has not expired. If both act on the same account, an attacker can choose the old path instead of passing the new requirement.

Switching the primary application to v2 does not make v1 disappear. Custom clients can still call an active endpoint.

OWASP describes the risks of legacy API versions, forgotten hosts, and inconsistent security controls in [API9:2023 Improper Inventory Management](https://api-security.owasp.org/editions/2023/en/0xa9-improper-inventory-management/). From that risk, this lesson proposes a design principle: **all versions still being served must uphold the same minimum level of protection for the recovery action**.

APIs may differ in how they represent data. Authority to reset passwords, replace MFA, register new passkeys, and manage sessions must still be governed by server-side policy.

## 2. Distinguishing types of versions

A single version number should not be used for every layer of the system.

| Version type | Illustrative example | Responsibility |
| --- | --- | --- |
| Public API contract | `/api/v1`, `/api/v2` | Requests, responses, and how clients interact |
| Grant or token format | `grant_format=2` | How the server decodes and verifies evidence |
| Recovery policy | `policy_revision=7` | Conditions required to perform an action |
| Storage data schema | `record_schema=3` | How records are persisted and read across deployments |
| Client app version | A mobile release | UI capabilities and client integration |

The numbers in the table are examples only, not mandatory schemas.

A client using API v1 must not be allowed to select a weaker policy by sending `policy_revision=1`. Likewise, releasing API v2 does not require replacing the entire token format if the current format still meets requirements.

Separating these concepts helps answer the right question during incidents. A “v2 failure” might be a response mapping bug, while shared verification decisions and token states remain completely valid. Rolling back the interface layer must not accidentally roll back the consumed state of a token.

## 3. Contracts include both semantics and state

Compatibility is not merely keeping URL names intact or keeping JSON parseable. Clients also rely on response semantics and how subsequent steps are driven.

Google's [AIP-180](https://google.aip.dev/180) distinguishes source, wire, and semantic compatibility. This is a Google design guide; this lesson uses that distinction to analyze recovery APIs, not as a mandatory rulebook for every product.

Examples of changes to evaluate:

| Change | Potential impact |
| --- | --- |
| Renaming `token` to `recovery_grant` | Old clients no longer send the expected field |
| Adding a required field | Old requests fail the new contract |
| Changing `success=true` from “completed” to “accepted” | Clients may report success prematurely |
| Adding a state requiring independent verification | Old clients may not know how to render the next step |
| Changing error responses by account existence | May create new identifier enumeration paths |
| Changing session revocation policy | Users and clients must understand post-recovery impact |

Security patches should not be delayed solely to preserve unsafe behavior. If compatibility cannot be maintained while achieving required protection, the product needs an explicit migration or deprecation decision.

In particular, never resolve an old client's inability to understand a new verification step by skipping that step.

## 4. Multiple adapters, one recovery authorization decision point

The design below is a **reference architecture proposed by this lesson**. API versions have separate adapters while invoking a single shared recovery business layer.

```mermaid
flowchart TD
    V1["API v1: legacy contract"] --> A1["Adapter v1"]
    V2["API v2: new contract"] --> A2["Adapter v2"]
    A1 --> C["Normalized recovery command"]
    A2 --> C
    C --> P["Shared evidence and risk policy"]
    P --> S["Challenge, grant, and replay-protection state"]
    S --> D["Change credential and apply session policy"]
```

An adapter is responsible for reading requests under its published contract, validating structure, and translating them into an internal command. It must not decide on its own that v1 is “exempt from MFA” or v2 “can reuse a token twice.”

Example of two requests with different naming conventions:

```json
{
  "reset_token": "<opaque-secret>",
  "password": "<new-password>"
}
```

```json
{
  "recovery_grant": "<opaque-secret>",
  "new_password": "<new-password>"
}
```

Both can be translated into:

```text
CompletePasswordRecovery
  grant
  proposedPassword
  requestContext
```

This illustrates mapping only. It does not mean every v1 token is accepted on v2 or vice versa. Accepted formats and purposes must be explicitly defined by the server.

The server derives the target account from the verified record or grant. Do not re-select the account solely from an accompanying email field sent by the client.

## 5. Invariants to preserve across active versions

In the reference architecture, adapters must obey the same set of invariants:

- Evidence belongs to the exact account and exact action type.
- Challenges or grants are unexpired, unrevoked, and unused according to their rules.
- Actions satisfy the policy currently in effect for that record.
- Sensitive requests stay within the recovery session's permission scope.
- Code attempt limits and notification limits are not multiplied by switching versions.
- Public responses do not introduce unnecessary differences for account enumeration.
- Upon successful credential change, session handling and security notifications follow the same policy.

For example, a `RESET_PASSWORD` grant must not be usable to invoke `REPLACE_AUTHENTICATOR`, even if an old adapter exposes only a generically named `complete` endpoint.

Updating field names in v2 does not change the grant's scope. Conversely, keeping field names unchanged in v1 does not guarantee internal permissions remain appropriate.

A guessing limit tied separately to `/api/v1` and an independent limit for `/api/v2` can grant extra attempts for the same challenge. This lesson's design binds core limits to the record and action; per-route limits are an additional layer only.

## 6. Single-use tokens must be single-use across all accepted paths

Suppose the same grant is supported through both v1 and v2. If the two versions track usage in separate stores, each may believe the grant is still unused.

Failure scenario:

```text
v1: sees grant unused in v1 store -> accepts
v2: sees grant unused in v2 store -> accepts
```

In the reference design, every completion path goes through the same grant-consumption decision. Pseudocode:

```text
completeRecovery(normalizedCommand):
    grant = verifySupportedGrant(normalizedCommand.grant)
    require grant purpose is PASSWORD_RESET

    begin transaction
        recovery = loadRecoveryForUpdate(grant.recoveryId)
        require grant belongs to recovery
        require recovery is active and not expired
        require grant is not consumed or revoked
        require evidence meets effective policy
        require action is allowed for this recovery

        updatePassword(recovery.accountId, normalizedCommand.proposedPassword)
        consumeGrant(grant.id)
        applySessionPolicy(recovery.accountId)
        enqueueSecurityNotification(recovery.accountId)
    commit transaction
```

The example assumes core changes can be coordinated within a suitable transaction boundary. If the system spans multiple services, an equivalent consistency mechanism is required; per-version caches cannot substitute for a single-use decision.

An old version must not continue trusting a token merely because it previously verified the signature and cached the result. Consumed or revoked states must still be respected.

If retries are supported, the idempotency mechanism must be bound to the same business action. Re-submitting must return the appropriate outcome without performing another credential change or issuing extra authority. Matching only a client-supplied idempotency key is insufficient if the actual request differs.

## 7. Do not let the client choose the assurance level via version

A client may choose a supported contract. It must not choose to drop security requirements.

The following behaviors are incompatible with this lesson's design:

```text
v2 verification fails -> automatically fall back to v1 with fewer conditions
token unreadable in new format -> try every legacy parser
unknown policy_revision -> default to the first policy
old client missing evidence -> treat evidence as already present
```

Effective policy must be resolved by the server from the record, action type, and current security requirements. Do not interpret policy numbers as integers to always pick the minimum or maximum; revisions can carry different meanings.

For records created before a security update, a product may choose to:

1. Allow continuation if existing evidence still meets acceptable requirements.
2. Require additional evidence before completion.
3. Revoke old records and guide the user to restart.

The decision must be explicitly specified. Do not freeze a policy identified as insecure merely because a token was issued before the update date.

If v1 cannot represent the additional step, the adapter must not return a fake success. It may return a response directing the user to a supported flow, with public content that reveals no account details or internal risk decisions.

## 8. Explicit version selection and no automatic fallback

An API can place versions in the path, headers, or media types. The reference design chooses the path so routing is observable:

```text
/api/v1/...
/api/v2/...
```

Do not combine multiple selection mechanisms without a clear need. If a product also supports headers, it must define how conflicts between headers and paths are resolved.

In the example, conflicting requests are rejected before any business effect occurs. Do not process as v1 at the gateway while applying the v2 schema in the application.

Operational rules in the example include:

- Unsupported versions receive a documented response.
- Unrecognized version names do not silently fall back to an older version.
- No unversioned route accidentally points to an outdated implementation.
- Clients do not automatically replay a sensitive POST across another version after arbitrary errors.
- Changing response mapping does not change whether authorization has been consumed.

For instance, a timeout after the completion step does not prove the server failed to update the credential. Clients need a contract-aligned way to retry or inspect state; arbitrarily resending to v1 can introduce ambiguity.

## 9. Handling in-flight records and rollbacks

While v1 and v2 operate concurrently, old email links, unfinished recovery sessions, and un-updated mobile clients may coexist.

Do not assume every old record must continue through v1. Nor should you automatically reissue all tokens merely because a new UI expects a different field name.

A transition plan must answer:

| Existing data | Decision required |
| --- | --- |
| Unexpired links | Where are they still accepted and under what conditions? |
| Restricted recovery sessions | Which adapters can continue them? |
| Used challenges | Do all versions recognize the consumed state? |
| Records needing extra evidence | How do old clients receive guidance to continue? |
| Schema changes | Can rollback-capable app versions read the new data? |

In the reference architecture, schema changes are separated from authorization decisions. Data supporting v2 can be added first, consumers migrated gradually, and legacy structures removed once no dependencies remain.

Rolling back an adapter must not revert consumed tokens to unused, re-enable revoked grants, or lower newly required evidence levels. If an older version cannot understand a new security state, reverting to it may no longer be a safe recovery option.

One incident response option is to temporarily pause the affected sensitive action while still providing appropriate guidance. Do not use availability as a reason to reopen a recovery path known to be weaker.

## 10. Deprecation and sunset notifications

Deprecation signals that a resource is or will be discouraged from continued reliance. Sunset announces the expected date a resource will stop serving. The two are not synonymous.

Per [RFC 9745](https://www.rfc-editor.org/rfc/rfc9745.html), `Deprecation` uses a Structured Fields date value; a `deprecation` link relation can point to migration documentation. The header does not itself alter the resource's functionality.

`Sunset` uses the HTTP-date format and is described in [RFC 8594](https://www.rfc-editor.org/rfc/rfc8594.html). It is a lifecycle signal, not a mechanism that blocks requests by itself.

Example hypothetical schedule for a v1 resource:

```http
Deprecation: @1798761600
Sunset: Thu, 01 Apr 2027 00:00:00 GMT
Link: <https://accounts.example.com/docs/recovery-v1>; rel="deprecation"; type="text/html"
```

In this example:

- The deprecation timestamp is 00:00:00 UTC on 2027-01-01.
- The planned sunset timestamp is 00:00:00 UTC on 2027-04-01.
- Documentation explains the replacement endpoints and how in-flight records continue.

This is an illustrative schedule, not a deployment schedule for the module. When both headers are used, the sunset timestamp must not be earlier than the deprecation timestamp per RFC 9745.

Actually turning off v1 still must be performed in routing and application configuration. Do not treat headers or removing an endpoint from documentation as proof that the endpoint can no longer be invoked.

## 11. Retiring old versions is attack-surface management

To remove a version, you must know every path through which it is served. Beyond the primary host, there may be aliases, legacy paths, partner hosts, or deployments serving a dedicated client group.

OWASP recommends inventorying hosts, environments, and versions and protecting externally exposed versions; when a newer version introduces security improvements, evaluate how to handle older versions. See [API9:2023](https://api-security.owasp.org/editions/2023/en/0xa9-improper-inventory-management/#how-to-prevent).

In the reference design, retiring v1 follows a sequence:

1. Identify remaining dependent consumers and owners for each serving path.
2. Stop creating new dependencies on v1 per the published plan.
3. Migrate eligible consumers to the new contract.
4. Handle in-flight records according to the chosen policy.
5. Block v1 at all identified serving points while keeping required backend defenses intact.
6. Maintain migration guidance and necessary operational audit trails.

Post-retirement responses must align with the lifecycle contract. A response such as `410 Gone` can be chosen when appropriate, without returning different outcomes depending on whether an account exists.

Retiring an endpoint does not mean deleting all records, logs, or revocation state. Retention periods for operational evidence and recovery data must follow separate policies.

## 12. Observing migration without logging secrets

Declining v1 request volume is a useful signal, but not enough to know users migrated successfully. An old client may stop calling because users are stuck before the verification step.

Signals to track in the example:

- Initiations and completions by API version.
- Contract errors or unsupported version errors.
- Records requiring a different continuation flow.
- Rate of encountering expired or consumed challenges.
- Repeated attempts of the same action across multiple versions.
- Requests still reaching hosts or routes expected to be retired.

Operational data should use appropriate correlation IDs and outcome classifications. Do not log tokens, OTPs, new passwords, or full request bodies to explain version-migration errors.

Observing high v1 traffic does not by itself prove an attack. It may be a mobile release still in active use. However, the need to support that client also does not justify dropping security conditions.

## 13. Applying to three scenarios

### V2 fixed a bug, but v1 still connects to the same production data

If v1 still holds authority to change credentials under weaker conditions, v2's security gains do not protect the full account. Equivalent protection must be applied to v1 or that path must be retired based on risk.

### A token is reused by switching paths

If a grant has been consumed by v2, a request to v1 must see the same consumed state. Separating adapters must not split “single-use” into once per version.

### An old client does not understand a new MFA recovery step

The server preserves the verification requirement. The adapter may direct the user to a supported flow, without reporting completion or skipping the step merely to preserve the old response.

Successful recovery API versioning maintains usable migration paths while every active path continues to uphold permissions, evidence, tokens, and session state for the same account.
