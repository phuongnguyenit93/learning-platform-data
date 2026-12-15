# Recovery API compatibility

Account recovery APIs often serve multiple generations of clients at the same time: newly updated websites, un-upgraded mobile apps, and partner integrations with independent release schedules. When adding verification methods, changing token formats, or adjusting the recovery journey, a small API change can leave users unable to regain access to their accounts.

However, maintaining compatibility does not mean continuing to permit a recovery method that is no longer sufficiently secure. The design must keep supportable contracts stable while ensuring legacy clients do not become a bypass around current security policies.

This lesson covers how to manage contracts, versions, tokens, and transitions for APIs recovering passwords, MFA, passkeys, and authenticator devices.

## 1. Compatibility has multiple layers

A client that can send a request to a new server is not necessarily fully compatible.

| Compatibility layer | What must be preserved | Example change that can break |
| --- | --- | --- |
| Library or source | Clients still compile/work with the SDK per published contract | Renaming a function or parameter type |
| Wire format | Requests and responses decode properly | Changing a field from string to object |
| Semantics | Clients still understand outcomes and next actions correctly | Using the same success state for both “accepted” and “recovered” |
| Workflow | Legacy flows still have a valid continuation path | Adding a verification step the client cannot display |
| Security invariants | Every version enforces required permissions and states | V1 skipping extra evidence required by V2 |

Google AIP-180 distinguishes source, wire, and semantic compatibility. That taxonomy can be used to analyze recovery APIs, though it is guidance from the Google ecosystem rather than a mandatory requirement for all APIs. See [AIP-180: Backwards compatibility](https://google.aip.dev/180).

Two opposite mistakes to avoid:

- Caring only that JSON remains readable while clients misinterpret permissions or states.
- Preserving all old behaviors by letting callers choose a version with weaker verification requirements.

A design may need to reject overly old clients safely and direct users to a supported journey. That must be treated as a user-impacting change, never masked with fake success responses.

## 2. Identify constraints that must not be relaxed per version

Before designing V2, identify what must always hold true across both V1 and V2.

| Constraint | Implication for compatibility |
| --- | --- |
| Do not modify accounts without sufficient evidence | Adapters for old clients must not treat a new step as already completed |
| Permissions bind to exact account, purpose, and transaction | Do not take `accountId` from the body to override the verified target |
| Single-use tokens or grants must not be replayed | Changing endpoint versions does not create a fresh use |
| Expiration and revocation apply at every ingress | Do not let V1 accept a token that V2 already rejected |
| Public responses limit account enumeration | Legacy versions must not leak account details just to preserve old UIs |
| MFA and passkey policies are not bypassed | Clients lacking capability must switch flows or stop safely |
| Recovery sessions have restricted scope | Do not issue a full login session just because an old client expects one |

Principles such as consistent responses and time-limited, single-use tokens are also noted in [OWASP: Forgot Password](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html). When applied to MFA or passkeys, the system also needs verification policies tailored to that operation.

An older API version is a supported communication contract, not a caller-selectable security policy.

## 3. Classify changes before modifying the contract

### Potentially compatible changes

Adding an optional response field can be compatible if clients are designed and documented to ignore unknown fields.

Example initial response:

~~~json
{
  "requestId": "EXAMPLE_REQUEST_ID",
  "state": "PROOF_PENDING"
}
~~~

Extended response:

~~~json
{
  "requestId": "EXAMPLE_REQUEST_ID",
  "state": "PROOF_PENDING",
  "helpUrl": "https://accounts.example.com/recovery/help"
}
~~~

A change cannot be assumed safe merely because a new field is optional. An SDK using an overly strict deserializer can still fail; another client might automatically navigate to `helpUrl` without applying destination rules. Understand the contract and actual consumption patterns.

Other changes often worth evaluating include adding new endpoints, appending non-sensitive metadata, and expanding documentation. Adding data must still never disclose account status to callers unauthorized to know.

### Commonly breaking changes

| Change | Potential issue |
| --- | --- |
| Renaming `recoveryToken` to `credential` | Old clients keep sending the old field |
| Changing `expiresIn` from seconds to milliseconds | Clients miscalculate deadlines |
| Adding a required request field | Old clients cannot send the needed data |
| Changing 200 completed to 202 processing | Clients may display “recovered” before work finishes |
| Adding a `WAITING_REVIEW` state | Clients do not know whether to wait, stop, or continue |
| Changing token format while keeping old validators | Clients truncate or misvalidate format |
| Requiring an extra verification step | Old clients lack UI or mechanism to complete it |

In particular, extending an enum is not always compatible. Old clients may hit an incorrect default branch or fail to decode the new value.

Unrecognized states must lead to cautious behavior: disallow sensitive operations and provide an appropriate continuation path. Never map arbitrary unknown states to `SUCCESS`.

### Do not “pad” security fields with permissive defaults

Suppose V2 requires additional verification before replacing MFA. V1 cannot be made compatible with a rule such as:

~~~text
If client does not send additionalProof:
    additionalProofPassed = true
~~~

The server must determine verified evidence from the transaction's trusted state. When required evidence is absent, the journey is not yet eligible, regardless of client version.

## 4. Use adapters to keep old shapes while sharing the business core

One architectural option is separating contract adapters from recovery logic.

~~~mermaid
flowchart LR
    C1[Client V1] --> A1[V1 Contract Adapter]
    C2[Client V2] --> A2[V2 Contract Adapter]
    A1 --> S[Shared Recovery Service]
    A2 --> S
    S --> P[Verification and Authorization Policy]
    S --> T[Transaction and Token State Store]
    S --> R[Session Revocation and Notifications]
~~~

An adapter is responsible for:

- Validating requests against the version's exact schema.
- Translating field names and structures into internal business commands.
- Mapping outcomes back to the legacy response when semantics remain accurate.
- Rejecting or guiding a flow switch when the legacy contract cannot express the new requirement.

An adapter is not responsible for fabricating verification evidence, expanding permissions, or reviving an expired token.

### Request translation example

V1 accepts:

~~~json
{
  "token": "EXAMPLE_RECOVERY_CREDENTIAL",
  "password": "EXAMPLE_NEW_PASSWORD"
}
~~~

V2 accepts:

~~~json
{
  "recoveryCredential": "EXAMPLE_RECOVERY_CREDENTIAL",
  "newPassword": "EXAMPLE_NEW_PASSWORD"
}
~~~

Both can be translated into a single internal command:

~~~text
CompletePasswordRecovery(
    credential = credential taken from the specified field,
    newPassword = password received verbatim
)
~~~

The shared service authenticates the credential, locates the transaction, and checks purpose, permissions, expiration, and single-use state. The adapter only changes phrasing.

Do not trim, change case, or auto-normalize passwords during translation. If the system has password handling rules, they must be an explicit part of policy consistent with sign-in.

### Do not accept every field variant with an ambiguous parser

If an endpoint accepts both `token` and `recoveryCredential`, define clear rules for when both appear together. Reject invalid combinations rather than choosing randomly or by parser order.

Policies for unknown fields in commands should be defined separately. Allowing clients to ignore new response fields does not mean the server must accept arbitrary request fields, especially fields that appear to control permissions such as `verified` or `skipMfa`.

## 5. Separate API version, token version, and verification policy

These three version dimensions serve different purposes:

| Version type | What does it control? | Source of truth |
| --- | --- | --- |
| API version | Request/response shapes and interaction flow | Endpoint contract or published negotiation mechanism |
| Token version | How supported credentials are validated and interpreted | Trusted verifier and issuance metadata |
| Policy version | Evidence requirements, permissions, and risk handling | Server and managed policy configuration |

A request to `/v1` does not make a token reusable, does not alter the token's purpose, and does not revert verification policy to when V1 was released.

### Use a single source of truth for transaction state

If the same credential is supported across both adapters, consumption must update the same business state:

~~~text
POST /v1/recovery/password
    credential = C
    -> transaction T completes, C is consumed

POST /v2/recovery/password
    credential = C
    -> must not modify the account a second time
~~~

Do not store separate `used` flags per endpoint version. Likewise, evidence attempt limits must consider account, transaction, or required risk scopes; changing the API path must not grant an unintended independent attempt budget.

### Transitioning credential formats

If V2 introduces a new format, the server must explicitly define:

1. Under what conditions and deadlines legacy credentials remain accepted.
2. Which endpoints may accept which credential types.
3. How token types are detected without trusting a client-asserted field.
4. How revocation or consumption takes effect across all relevant verifiers.
5. Behavior when encountering an unsupported token version.

Do not try multiple verifiers sequentially until a permissive one accepts. Each credential type needs clear identification and validation rules to avoid confusing login tokens with recovery tokens.

If a mechanism converts legacy credentials to new ones, the exchange must verify current permissions and transaction state. Never extend expiration, restore uses, or add scopes merely because a credential was repackaged.

### In-flight transactions when policy changes

A `policyVersion` record can help audit prior decisions, but does not obligate the server to keep executing a policy that was revoked due to risk.

The design must state when an in-flight transaction can proceed, when additional evidence is required, and when it must restart. Do not let this choice become implicit behavior depending on which endpoint the client calls last.

## 6. Versioning and capability negotiation

An observable versioning approach places the major version in the path:

~~~text
POST /v1/recovery/requests
POST /v2/recovery/requests
~~~

Google AIP-185 uses major versions for Google APIs and describes transition windows between versions. This is a reference for organizing contracts, not a requirement that every system adopt the same strategy. See [AIP-185: API Versioning](https://google.aip.dev/185).

Versioning via media types or another mechanism can be chosen, provided it is clearly published and avoids guessing versions from conflicting signals.

When using media types, `Content-Type` describes the request payload while `Accept` expresses response formats the client can receive. When unsupported, codes such as `415` or `406` carry specific HTTP semantics; never silently decode under a different schema and then modify the account. See [RFC 9110: HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html).

### Client capabilities are communication metadata, not evidence

A client may declare that it supports certain actions:

~~~json
{
  "supportedActions": [
    "ENTER_RECOVERY_CODE",
    "OPEN_HOSTED_RECOVERY"
  ]
}
~~~

The server may use that information to choose presentation or a continuation path. It must never use this declaration to conclude the user is verified or to lower security requirements.

For example, a client that cannot handle an extra step can be directed to a system-hosted recovery page. The handoff must protect transaction authority, use an established destination, and avoid leaking long-lived credentials in URLs.

A `User-Agent` or app version number is not proof that the caller is running trusted software. Attackers can supply these values themselves.

### Do not automatically fall back after arbitrary errors

Clients must not interpret `401`, `403`, or `429` as signals to retry the same operation on V1. Authentication, authorization, and anti-abuse errors are not invitations to seek an endpoint with weaker policy.

If the system supports a valid version-switching path, transition conditions must be defined in the contract and still pass through the same business controls.

## 7. State changes and retry handling

Changing from synchronous recovery to asynchronous processing directly affects semantics.

V1 might return:

~~~json
{
  "result": "COMPLETED"
}
~~~

While V2 might need:

~~~json
{
  "result": "PENDING",
  "nextAction": "WAIT_FOR_REVIEW"
}
~~~

`PENDING` must never be mapped to `COMPLETED` merely so legacy clients do not error. If V1 has no way to represent a waiting state, design a safe response or move the user to an appropriate journey; never claim recovery succeeded.

Stable business error codes should be decoupled from display text. Clients should not parse message strings to decide whether they hold sufficient authority to replace MFA.

### Retries across multiple versions

A connection can drop after the server has already changed the password. A client retrying via another endpoint must still face the single-use constraint of the same transaction.

If an idempotency key is present, its scope should bind to the authenticated principal or authorization, transaction, and business operation. Do not let merely switching `/v1` to `/v2` lose recognition of the same completion attempt.

Payload comparison for idempotency must compare validly decoded semantics. Do not “normalize” in ways that alter passwords or evidence submitted by the user.

Nor should consumed credentials be returned inside a stored response for retry serving. Re-served results should contain only minimal data the caller is still authorized to receive.

## 8. Retiring older versions explicitly

A transition plan must identify:

- Which clients and partners still use the legacy contract.
- Which features remain compatible via adapters.
- Which changes require client updates or switching to another interface.
- How active transactions and valid credentials are handled.
- Cutoff dates for accepting new requests and how in-flight journeys conclude.
- Communication channels and migration documentation.

`Deprecation` can indicate that a resource is or will be marked discouraged, while linking to guidance. RFC 9745 specifies Structured Fields date values. See [RFC 9745: Deprecation](https://www.rfc-editor.org/rfc/rfc9745.html).

`Sunset` expresses when a resource is expected to stop responding as before; it serves a different purpose than a deprecation notice. See [RFC 8594: Sunset](https://www.rfc-editor.org/rfc/rfc8594.html).

Header example with purely illustrative dates:

~~~http
Deprecation: @1893456000
Sunset: Mon, 01 Jul 2030 00:00:00 GMT
Link: <https://developer.example.com/recovery/migrate-v2>; rel="deprecation"; type="text/html"
Cache-Control: no-store
~~~

In the example, `Deprecation` corresponds to 2030-01-01 UTC and `Sunset` to 2030-07-01 UTC. When using both, `Sunset` must not be earlier than `Deprecation` per RFC 9745.

Headers are signals to clients and developers, not a guarantee that every legacy app reads them. Appropriate outreach to actual consumers is required.

After retirement, legacy endpoint responses must be consistent and must not reveal whether accounts exist. Do not forward secrets to an arbitrary new destination, and do not keep an endpoint that skips verification just so “old clients still run.”

## 9. Rolling out transitions and rollbacks without reviving authority

During transition, V1 and V2 adapters can run side by side over the same business core. Compatibility across server versions must also be managed, as a deployment may temporarily contain both old and new nodes.

One approach is expanding storage structures so both server generations can read them, gradually migrating usage, and removing old structures only once no dependents remain. For verification and authorization data, all default rules during transition must be explicitly defined.

Software rollback must never mean rolling back security state. Do not restore snapshots that turn consumed tokens back into unused ones, erase revocation markers, or reduce recorded attempt counts.

If an older server version does not understand a new security state, routing that transaction back to it may be unsafe. In that case, restrict rollbacks or keep those transactions outside nodes lacking the capability.

Operational data supporting migration can include API version, declared client type, request counts, and non-sensitive error codes. There is no need to capture tokens, passwords, or backup codes to learn which clients face compatibility issues.

An evolvable recovery API allows multiple communication contracts to coexist for as long as needed, while keeping authorization decisions consistently controlled. When a legacy contract can no longer express security requirements, the system must provide a clear transition path instead of weakening verification.
