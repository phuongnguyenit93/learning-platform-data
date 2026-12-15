# Recovery request payload: account recovery initiation request data

The recovery initiation payload is the data sent by an application when a user selects “Forgot password”, “Lost MFA”, “No longer have passkey”, or another loss-of-access scenario. It is the intake point for a request, not proof that the sender owns the account.

The payload design needs to help the server determine what the user is requesting, while not creating authority to modify credentials solely from caller-asserted data. A small payload with clear boundaries is usually easier to defend than a form containing many flags such as `skipMfa`, `verified`, or an arbitrary address to receive a code.

This lesson focuses on the initiation API contract in recovery flows for passwords, MFA, passkeys, or authentication devices. The examples represent an illustrative design; field names, limits, and endpoint splits should be adjusted to fit the product.

## 1. What is the initiation payload allowed to decide?

An initiation request may provide:

- The identifier of the user who wants to recover access.
- The recovery purpose that the user is proposing.
- The interface language or a navigation choice from a supported list.
- Technical information to support safely resending a request, if supported by the API.

It does not unilaterally decide:

- That the sender is the legitimate account owner.
- Which channel is trusted to receive a token.
- Whether MFA can be bypassed or a passkey can be replaced.
- That evidence is sufficient to change a password.
- That the account must be locked, sessions must be revoked, or old factors must be removed.

This boundary can be expressed as follows:

```text
Initiation payload
    -> proposes starting a workflow

Verified evidence + server-side policy
    -> decides whether to grant a specific recovery privilege
```

Knowing someone else's email is enough to send a spoofed initiation request. Therefore, this endpoint must be designed assuming the caller may be an attacker and every field sent by the client can be modified.

## 2. An illustrative API contract

Suppose a product supports initiating recovery using the account's email address:

```http
POST /v1/account-recovery/requests
Content-Type: application/json
Idempotency-Key: c10d40e1-8cfe-4f47-866d-4c32d1706d10
```

```json
{
  "identifier": {
    "type": "EMAIL",
    "value": "lan@example.test"
  },
  "purpose": "MFA_RECOVERY",
  "locale": "vi-VN",
  "returnTo": "SIGN_IN"
}
```

In this example, the body does not contain a new password, OTP code, recovery token, or new email address to receive the link. That data belongs to different decisions and stages.

| Field | Required in example | Meaning | Boundary to preserve |
| --- | --- | --- | --- |
| `identifier` | Yes | Object specifying how to look up the account proposed for recovery | Not proof of ownership |
| `identifier.type` | Yes | Identifier type accepted by the endpoint | Only accept supported values |
| `identifier.value` | Yes | Value entered by the user | Validate type, length, and process according to the system's identifier rules |
| `purpose` | Yes | Purpose requested by the user | Not an already-approved privilege |
| `locale` | No | Language for messages or interface | Must not alter security policy |
| `returnTo` | No | Name of a server-defined return point | Not an arbitrary URL |
| Header `Idempotency-Key` | No, if the API allows omitting it | Helps identify retransmission of the same initiation operation | Does not authenticate the user, does not grant permission to view the account |

A product may split endpoints by purpose and omit the `purpose` field. Another product may support a username or another identifier. What matters is that the contract is explicit, rather than accepting arbitrary strings and guessing in a hard-to-control way.

### 2.1. Purpose is the user's request

Illustrative list of purposes:

```text
PASSWORD_RESET
MFA_RECOVERY
PASSKEY_RECOVERY
DEVICE_LOSS_RECOVERY
```

`DEVICE_LOSS_RECOVERY` may require asking follow-up questions in a later step because losing one device does not indicate which factors remain usable. It does not mean the server is allowed to remove all factors from the account.

If the account does not have a recovery path matching the proposed purpose, the backend must handle it according to policy. Do not automatically fall back to a weaker path just to satisfy the request.

### 2.2. The delivery channel must be selected by the server from trusted configuration

If the email being entered is the identifier used to look up the account, that does not mean any address in the body is permitted to receive a token.

The server needs to look up the account and the recovery channels already bound to the account under policy. If the sign-in address is also a valid recovery channel, that relationship comes from server-side data and registration workflows.

Fields such as `sendTo`, `newRecoveryEmail`, or `destinationPhone` should not be added to the initiation endpoint and used directly as secret destinations. Establishing a new channel requires a workflow that proves its relationship to the account; merely receiving a code at the new channel is not enough.

## 3. Schema limits shape, not policy

The schema below illustrates a closed contract: undefined fields will be rejected. The 320-character limit is a choice of this application example, not a claim about every valid email address or every email system.

```json
{
  "type": "object",
  "additionalProperties": false,
  "required": ["identifier", "purpose"],
  "properties": {
    "identifier": {
      "type": "object",
      "additionalProperties": false,
      "required": ["type", "value"],
      "properties": {
        "type": {
          "type": "string",
          "enum": ["EMAIL"]
        },
        "value": {
          "type": "string",
          "minLength": 1,
          "maxLength": 320
        }
      }
    },
    "purpose": {
      "type": "string",
      "enum": [
        "PASSWORD_RESET",
        "MFA_RECOVERY",
        "PASSKEY_RECOVERY",
        "DEVICE_LOSS_RECOVERY"
      ]
    },
    "locale": {
      "type": "string",
      "enum": ["vi-VN", "en-US"]
    },
    "returnTo": {
      "type": "string",
      "enum": ["SIGN_IN", "RECOVERY_HELP"]
    }
  }
}
```

This schema does not yet fully validate email syntax, does not prove the email exists, and does not determine whether the account is eligible for recovery. Those are separate validation layers.

### 3.1. Validation before account lookup

Shape rules should be applied independently of whether the account exists:

- Accept only published HTTP methods and content types.
- Limit body size before parsing the entire JSON; account for decompressed data if compression is supported.
- Reject invalid JSON, overly deep nesting, and incorrect data types.
- Have a clear policy for duplicate JSON keys to prevent components from interpreting the same body in two different ways.
- Validate required fields, enums, and string lengths.
- Reject out-of-contract fields when using a closed schema model.

`null`, an empty string, an array, or an object placed in `identifier.value` must not be silently coerced into a value for lookup.

The following example must be rejected for a type mismatch, rather than being interpolated into a query:

```json
{
  "identifier": {
    "type": "EMAIL",
    "value": {"$ne": null}
  },
  "purpose": "PASSWORD_RESET"
}
```

Schema validation does not replace parameterized queries or safe database API usage. These two layers of defense address related but distinct problems.

### 3.2. Do not normalize emails with arbitrary rules

Normalization must be consistent with the identifier rules used when creating and updating accounts.

Do not arbitrarily strip dots, drop everything after a plus sign, or fold all address variants into the same account simply because one email provider behaves that way. Nor should you automatically lowercase the entire address if the system has not defined corresponding matching rules.

A value must not be mistakenly merged into a different account. If the product allows whitespace trimming or Unicode processing, that operation must be specified consistently across registration, sign-in, and recovery.

The goal is a canonical identifier representation consistent with the system, not guessing which account the user meant via overly broad transformations.

## 4. Fields that should not be accepted from the client

Privileged flags often appear when development teams want to reuse a single DTO across multiple steps. This easily leads to untrusted data directly affecting security state.

| Field that is dangerous if trusted directly | Why it does not belong in the initiation payload |
| --- | --- |
| `verified: true` | The caller cannot self-attest their own evidence |
| `skipMfa: true` | Turns a description of difficulty into permission to bypass policy |
| `accountId` used instead of a server-resolved account | Can cause components to operate on two different accounts if not properly bound |
| `role`, `isAdmin`, `assuranceLevel` | Belongs to server-side authorization and authentication assurance decisions |
| `token`, `otp`, `newPassword` | Belongs to verification or commit-change steps, unnecessary for initiation in this contract |
| `sendTo`, `newRecoveryEmail` | Can redirect secrets to an attacker-controlled channel |
| Arbitrary `baseUrl`, `callbackUrl` | Can make links or redirects point to untrusted destinations |
| `clientIp`, `trustedDevice: true` | Not proof of network origin or device trust |
| `tokenTtl`, `maxAttempts` | Allows the caller to set their own expiration or protection limits |

Not every API forbids using internal identifiers. The issue is preventing two identifier fields from conflicting or allowing a self-asserted account ID to act as proof of authority. For the public endpoint in this example, accepting `accountId` is unnecessary.

Do not pass the initiation DTO directly into an account entity update function. Explicitly map the fields being used; fields outside the contract must not become mass-assignable properties.

### 4.1. Do not use incident description fields as evidence

If the interface asks “What did you lose?”, the answer can help select guidance. However, values such as `lostMfa` or `lostAllDevices` are merely caller assertions.

They do not prove that the old factor was lost, nor do they allow lowering recovery requirements. The server must still determine the policy and evidence required for the proposed action.

### 4.2. Do not use caller-supplied addresses to construct secret links

Recovery links should be constructed from a configured, trusted origin and path. Do not take the raw `Host`, forwarding headers, or an arbitrary `baseUrl` from the request to serve as the container for a token in messages sent to the user.

If there is a proxy in front, trust forwarding information only from proxies explicitly configured as trusted. A header named `X-Forwarded-Host` does not become trustworthy merely by being present.

`returnTo` in the example is an enum for the server to map to allowed internal destinations. It must not be turned into an arbitrary URL after the token has been verified.

## 5. Tenant boundaries and execution context

In a multi-tenant system, the same email address may be associated with multiple accounts or different policies.

If the API requires a tenant, a clear tenant source must be defined: a trusted-mapped application domain, an established organizational context, or a public identifier resolved by explicit rules. Do not let the body self-assert `tenantId` and treat it as proof that the caller has permissions in that tenant.

Points that must be bound include:

- Looking up the identifier within the exact tenant scope.
- Applying the recovery policy of the exact tenant and account type.
- Binding subsequent tokens, transactions, and privileges to that same scope.
- Preventing changes to a path, header, or body field from shifting the transaction to another organization.
- Not disclosing account existence via differing responses across lookup branches.

An existing session, if permitted as supplementary context, must be verified server-side. It does not turn every recovery request sent from that browser into a fully authorized request. Having a session and having recently re-authenticated with an appropriate factor are two different things.

## 6. Public responses must not confirm account existence

An illustrative response for a syntactically valid request:

```http
HTTP/1.1 202 Accepted
Cache-Control: no-store
Content-Type: application/json
```

```json
{
  "message": "If the information matches a recoverable account, instructions will be sent via the registered channel.",
  "receiptId": "rcpt-opaque-example"
}
```

In this contract, `202` means the system has accepted the request for processing; it does not mean an account was found, an email was sent, or recovery privilege was granted.

`receiptId` is an opaque intake receipt used for operational correlation. It is not a recovery token and does not itself grant permission to view the progress of an account. If the product does not need a public receipt ID, this field can be omitted to reduce the processing surface.

Public responses must remain consistent across cases:

- The identifier matches no account.
- The account exists but does not support the proposed purpose.
- The request was coalesced with a previous request.
- A valid channel is currently rate-limited for sending.
- The system accepted the request, but the dispatch task will be decided in a later processing step.

Do not return a partially masked recovery email, MFA status, passkey count, or account type merely because the caller knows the sign-in address. That information can still aid account enumeration and attack planning.

### 6.1. Syntax errors differ from account-related errors

| Scenario | Response usable in this design | Condition to avoid creating an enumeration oracle |
| --- | --- | --- |
| Malformed JSON or missing required fields | Input error, such as `400` | Apply the same rules before evaluating the account |
| Body exceeds limit | Reject per contract, such as `413` | Independent of whether the identifier exists |
| Unsupported content type | Reject per contract, such as `415` | Checked at the intake layer |
| Sender exceeds global rate limit | Request throttling, potentially `429` | Public criteria must not depend specifically on account existence |
| Valid identifier but account not found | Generic intake response | Do not confirm lookup result |
| Account policy disallows that recovery | Generic intake response | Do not disclose account configuration |
| Intake system cannot persist the request | Generic service error | Do not expose only on the existing-account branch |

Specific status codes must align with the API contract. Not every error has to be masked as success; what must be avoided is turning an account lookup result or security configuration into an externally observable difference.

### 6.2. Identical content is not enough

Response timing, body size, headers, additional verification steps, or retry behavior can reveal differences between branches.

One design approach is to accept the request along a common processing path and perform lookup, policy selection, and message dispatch asynchronously. Actual behavior must still be evaluated; simply adding a random delay does not guarantee eliminating observable differences across multiple attempts.

## 7. Abuse prevention and request retries

### 7.1. Multi-scope rate limiting

A public endpoint can be abused to send bulk emails, harass an account, enumerate identifiers, or flood queues.

Budgets should be considered across sender source, target identifier, tenant, system scope, and sending resources. IP does not reliably represent a single person: many users may share a network, while an attacker can rotate sources.

Per-identifier limits can be applied to any normalized identifier without confirming account existence. If a limit depends on account data, that outcome should not become a distinct public response.

A CAPTCHA or anti-bot step can assist abuse management, but it does not prove account ownership. Completing that step does not reduce the evidence requirements in the recovery stage.

### 7.2. Idempotency is not authentication authority

A user may double-click, or an app may retransmit after losing a response. If `Idempotency-Key` is supported, the server must define:

- The scope within which the key has meaning, such as an established application and submission context.
- The retention period for the intake result.
- How the key is bound to the normalized request content, tenant, and purpose.
- Behavior when the same key is sent with different content.
- How to prevent a predictable key from becoming a tool to read someone else's request.

With the same key and the same operation within a valid scope, the previous intake result can be returned instead of generating additional notifications. If a key is reused with different content, a contract error can be returned under rules independent of account existence.

Client-sent keys are untrusted data. Size must be bounded and raw values must not be written to unprotected logs. Coalescing requests via idempotency is also distinct from forbidding a user from starting a new request after an old one expires.

### 7.3. Do not let initiation become a tool to invalidate recovery

A design that invalidates old tokens whenever a new request arrives can be abused: an attacker sends requests continuously so the legitimate user's link is always invalidated.

Reissuance policy must consider the limit on active secrets, reusability, notification coalescing, and disruption risk together. There is no simple rule that every initiation must create a new token or must revoke all prior tokens.

Similarly, merely submitting an unverified request should not automatically lock an account, remove MFA, sign out all devices, or change recovery channels. Those are security-impacting actions requiring proper justification and authority.

## 8. Separating public payload from internal processing commands

An illustrative design can be split into two stages:

```mermaid
flowchart TD
    A["Receive public payload"] --> B["Validate structure and intake limits"]
    B --> C["Normalize per contract and bind context"]
    C --> D["Persist request and processing job durably"]
    D --> E["Return generic intake response"]
    D --> F["Asynchronous processing"]
    F --> G["Scoped lookup, select policy"]
    G --> H{"Is a permitted path available?"}
    H -->|"No"| I["Finish internally, do not disclose account"]
    H -->|"Yes"| J["Create transaction or challenge per policy"]
    J --> K["Send via registered channel and record outcome"]
```

Using a queue does not automatically guarantee safety. Data in the queue must be protected, processor permissions controlled, and recovery mechanisms provided when dispatch or state persistence fails.

The following pseudocode shows only the order of responsibilities, not complete implementation code:

```text
initiateRecovery(httpRequest):
    enforceTransportAndBodyLimits(httpRequest)
    payload = parseStrictlyAndValidateShape(httpRequest.body)
    context = resolveTrustedApplicationContext(httpRequest)
    identifier = normalizeUsingAccountIdentifierRules(payload.identifier)

    enforceIntakeBudgets(context, identifier)
    intake = createOrReuseDurableIntake(
        context,
        identifier,
        payload.purpose,
        payload.locale,
        payload.returnTo,
        httpRequest.idempotencyKey
    )

    return genericAcceptedReceipt(intake.publicReceipt)
```

```text
processIntake(intake):
    account = findWithinTrustedScope(intake.scope, intake.identifier)
    if account is absent:
        finishWithoutAccountDisclosure(intake)
        return

    plan = chooseRecoveryPlanFromServerPolicy(account, intake.purpose)
    if plan is not allowed or delivery budget is exhausted:
        finishWithoutAccountDisclosure(intake)
        return

    transaction = createRecoveryTransaction(account, plan)
    dispatchThroughRegisteredChannel(transaction, plan)
    recordInternalOutcomeWithoutSecrets(transaction)
```

Account details, delivery channel, token TTL, attempt limits, and post-verification privileges come from the server. They are never copied from privileged fields added by the caller to the body.

`createOrReuseDurableIntake` needs a consistent contract between saving the request and scheduling processing, such as a durable job-recording mechanism paired with an appropriate data transaction. If durable intake has not yet succeeded, a result must not be returned that leads the caller to believe the request was saved.

Conversely, if the system persisted the request durably but message dispatch fails, internal retries may be required. Do not alter the public message to reveal that only a specific address reached the dispatch step.

## 9. Sensitive data, logs, and retention

An email or username is data that can identify a user. Even a body without a password should not be logged verbatim into every application log, proxy log, or analytics tool.

Storage purposes should be separated:

| Where data is used | Necessary data | What needs protection |
| --- | --- | --- |
| Request processing | Identifier and purpose sufficient for scoped lookup | Read access, transit, storage, and retention lifetime |
| Abuse prevention | Information to compute budgets by source or destination | Do not turn rate-limit data into a public identifier store |
| Operational tracing | Receipt ID, timestamp, event type, controlled internal outcome | Do not put secrets or account details in public logs |
| Product analytics | Counts, shape errors, latency, retry rates by appropriate cohorts | Minimize personal data and restrict unnecessary linkability |

If a lookup key for identifiers is needed for rate limiting or metrics, a plain hash does not inherently hide emails because the address space can be guessed. A keyed transformation may be considered in an appropriate model, with key protection and lifetime management; the result must still be treated as linkable data.

Do not put emails, OTPs, or secret tokens in the public URL of an initiation request. Values in URLs appear in more log layers and histories than expected. Tokens sent in a recovery link at a later step also require protections specific to that flow.

## 10. Comparing valid payloads and over-privileged payloads

### 10.1. Password reset request

```json
{
  "identifier": {
    "type": "EMAIL",
    "value": "minh@example.test"
  },
  "purpose": "PASSWORD_RESET"
}
```

The payload expresses a proposal. The server independently determines whether the account is eligible, selects the policy, and chooses the registered delivery channel. MFA is not removed simply because the purpose is a password reset.

### 10.2. Attempting to redirect secrets to a new email

```json
{
  "identifier": {
    "type": "EMAIL",
    "value": "minh@example.test"
  },
  "purpose": "MFA_RECOVERY",
  "sendTo": "another-person@example.test",
  "skipMfa": true
}
```

Under the closed contract of the example, the request is rejected because it contains out-of-schema fields. More importantly, the backend must not quietly read those fields through another processing path and send tokens or skip MFA.

If a product has a channel-replacement flow when all factors are lost, that flow must be designed and authorized separately. Do not solve difficult scenarios by trusting a new address in the initiation payload.

### 10.3. Same request retried after a network error

The application resends the same body and the same `Idempotency-Key` within the valid scope. The server can return the previous intake result. The user should not receive multiple emails simply because the application retransmitted the same operation.

If the backend accepted the request but the client did not receive the response, retrying should not create new security effects outside the contract. If the user genuinely wants instructions reissued, that needs to be distinguished from a transport retry.

### 10.4. All-devices-lost request

The caller selects `DEVICE_LOSS_RECOVERY`. The server can start an appropriate guidance path, but it does not yet know whether the person still has email, recovery codes, a security key, or another device.

Do not infer that all factors are permitted to be replaced. Subsequent steps must collect and verify evidence, then grant privileges within the approved scope. An account should only change security state when there is a sufficiently substantiated decision.

## 11. Criteria for evaluating a payload contract

A sufficiently clear initiation specification needs to answer the following questions:

| Question | Design outcome to define |
| --- | --- |
| Which identifier types does the endpoint accept? | Clear allowlist, matching rules, and limits |
| Is the purpose an already-granted privilege? | Only a proposal; backend decides policy |
| Who chooses the channel and token destination? | Server, based on established trust relationships |
| How are out-of-contract fields handled? | Consistent rules, no mass assignment onto accounts |
| Where do tenant and context come from? | Trusted sources and binding rules |
| What can an outsider observe? | No confirmation of account or recovery configuration via body, error codes, or distinctive behavior |
| Do retries create additional effects? | Distinguish retransmission, new requests, and message reissuance |
| Can a spoofed request lock the account? | No sensitive side effects from unverified assertions alone |
| What do logs, queues, and metrics store? | Minimal data, appropriate access controls, and defined retention |
| What does successful intake guarantee? | Accepted per contract; does not assert successful delivery or account ownership |

A good initiation payload helps the server capture intent accurately while keeping critical decisions on the authoritative side. From this step until changing a password, MFA, or passkey, there must remain a chain of evidence, policy, and state checks; no client-asserted field is allowed to bypass that chain.