# Recovery API documentation

## 1. API documentation must describe authority, not just requests and responses

In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, recovery APIs can change passwords, assist MFA replacement, re-enroll passkeys, or handle lost authentication devices. Documentation listing only URLs, sample JSON, and HTTP 200 is insufficient for clients to exercise that authority properly.

Clients need to know which state the caller is in, which evidence is accepted, what effects a request causes, when authority is consumed, and what to do if a response is lost. Support staff need to know what is public, what is internal operational data, and which operations require separate authority.

A documentation flaw can become a security flaw. For example, describing a recovery grant like a normal access token can lead clients to use it on sensitive APIs; advising retries on every POST can trigger duplicate SMS messages or multiple factor-change operations.

This lesson establishes how to write and verify recovery API contracts. All endpoints, schemas, classes, and policies in the examples are hypothetical for educational purposes, not claims that the project has implemented them.

### 1.1. Three documentation layers that must connect

| Layer | Purpose | Core content |
| --- | --- | --- |
| API reference | For machines and integrating developers | Methods, paths, schemas, security, statuses, and headers |
| Workflow guide | Explains ordering and authority | States, proofs, grants, retries, expiration, and session effects |
| Operations guide | Supports operations and incident response | Dependency failures, reconciliation, escalation, and authority limits |

A valid OpenAPI spec can still lack a secure workflow. A good runbook also cannot replace the schemas an SDK needs to build valid requests.

## 2. Identify audiences and public exposure boundaries

A system may have public initiation APIs, proof-exchange or recovery-grant APIs, factor-management APIs inside normal sessions, and support/admin APIs. These surfaces do not share the same authorization model.

| Caller | What they may currently hold | What documentation must clarify |
| --- | --- | --- |
| Unauthenticated user | Identifier they entered | Initiation neither confirms account existence nor grants credential mutation rights |
| Holder of recovery proof | Token or evidence of a specific type | Binding, expiry, usage count, and replaceable scope |
| Holder of recovery grant | Limited authority post-verification | Purpose, subject, tenant, and permitted operation |
| User with signed-in session | Active session | Whether step-up is required and whether factors remain trusted |
| Support operator | Role/scoped permission | Do not infer factor-reset authority from ticket-view permissions |
| Provider webhook | Corresponding signature/transport identity | Callback does not by itself prove the caller is the account owner |

Internal documentation may describe risk decisions or detailed reasons. Such details must not leak into public responses simply because they appear in an internal API reference.

### 2.1. Public does not mean uncontrolled

Initiation endpoints may not require an `Authorization` header, yet still need validation, anti-abuse, data limits, and tenant rules.

A proof-exchange endpoint may be public at the HTTP authentication layer yet only execute when the proof is valid. Documentation must describe this requirement rather than writing `"no authentication required"` and letting readers assume no evidence is needed.

The tenant must come from a defined trusted routing or authentication context. If a `tenant` field exists in the request, documentation must explain how the server validates it rather than letting clients pick arbitrary tenants to cross boundaries.

## 3. Write workflows and states before individual operations

An illustrative lost-password workflow:

```text
Initiate request
  -> If internal conditions align, generate and deliver proof via registered channel
  -> Caller presents proof
  -> Server verifies and issues scoped grant per policy
  -> Caller executes operation matching purpose
  -> Server commits mutation and handles privileges/sessions per contract
  -> Grant/proof is consumed or invalidated accordingly
```

For lost MFA/passkeys, proof steps and final operations may differ. Do not take a password-reset template and merely rename `newPassword` to `newFactor` across all mechanisms.

### 3.1. Distinguish resources from capabilities

| Object | Role | Grants authority by default? |
| --- | --- | --- |
| Recovery request reference | Identifies a resource or record | No; authorization check required on read/write |
| Correlation reference | Aids operational lookup | No; must not become a link to view confidential data |
| Proof token/code | Evidence under a specific contract | May be sensitive data granting authority within strict scope |
| Recovery grant | Scoped authorization post-verification | Only bound actions, subject, and purpose |
| Enrollment ticket | Authority to start/finish factor enrollment | Not a full session by default |
| Operation receipt | Tracks an operation's outcome | Read permission for the receipt must be defined separately |
| Session/access token | Access rights under the authentication system | Does not imply skipping step-up for all changes |

An unguessable random ID does not replace authorization. If a receipt also grants status-reading authority, describe it as a capability and protect it accordingly rather than calling it a harmless correlation ID.

### 3.2. Observable states must be bounded

Do not expose a public status endpoint accepting an email and returning `"account exists, awaiting MFA"` to unauthorized callers. A generic initiation response loses its anti-enumeration protection if polling immediately reveals true state.

If polling is needed, documentation must define read permissions, data scope, receipt binding, and observable behavior for protected public cases. Never add a polling endpoint merely to round out an asynchronous diagram.

## 4. Contract template for an operation

Each operation should cover at least the sections below.

| Section | Question to answer |
| --- | --- |
| Intent | What the caller wants to achieve, beyond the HTTP method name |
| Preconditions | Which resources, proofs, grants, and policies must be valid |
| Caller identity | Anonymous, bearer grant, cookie session, or service identity |
| Authorization | Scope/purpose, tenant, subject, generation, and action |
| Input | Types, constraints, required fields, sensitive data |
| State transition | Before/after states and rejected states |
| Side effects | Credentials, sessions, outbox, audit, and notifications |
| Success | Which milestone actually completed |
| Failure | Error contract and information caller may know |
| Retry | Whether safe, which identity to use, when to reconcile |
| Concurrency | Multiple requests, resends, cancellations, or parallel recoveries |
| Data handling | Required caching, logging, retention, and redaction |
| Examples | Synthetic data, schema-valid, and matching privilege level |
| Evidence | Tests or enforcement sources used for cross-checking |

Full prose need not be repeated on every operation. Link to shared contracts, keeping exceptions and specific conditions close to where developers will read them.

### 4.1. Prose template for a completion operation

```text
Intent:
  Replace password using a recovery grant with purpose password_reset.

Preconditions:
  Grant valid, matching tenant/subject, execution rights not revoked;
  recovery and policy permit finalization at commit point.

Success:
  Mutation committed and mandatory completion conditions met.
  Response does not grant a full sign-in session in this contract.

Side effects:
  Consume authority per policy, handle scoped sessions,
  record audit, and enqueue notification intent per design.

Ambiguous response:
  Do not rotate operation identity and re-execute blindly.
  Use the idempotency/reconciliation workflow documented for the operation.
```

The snippet above is a contract example, not proof that a real server implements those controls.

## 5. Public initiation and anti-enumeration

An illustrative request:

```http
POST /v1/account-recovery/requests HTTP/1.1
Host: recovery.example.invalid
Content-Type: application/json
Accept: application/json

{
  "identifier": "learner@example.invalid",
  "purpose": "password_reset"
}
```

A generic response might be:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Cache-Control: no-store

{
  "message": "If the information matches, recovery instructions will be sent via the registered channel."
}
```

OWASP recommends keeping forgot-password responses consistent between existing and non-existing accounts while protecting against excessive automated requests. API documentation must describe this observability goal, not just examples for real accounts. [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

### 5.1. Accepted is not delivered or recovered

HTTP 202 indicates the request was accepted for processing, without asserting processing has completed. Never interpret the response above as `"SMS arrived"` or `"account verified."` [RFC 9110 §15.3.3](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.3.3).

In this example contract, the endpoint does not return an account ID, factor count, or full recipient. Nor does it provide a public status handle usable to probe the true state of the account.

Clearly state that a generic `202` neither guarantees an account exists nor that a message was sent. However, if the system is completely unable to accept work, system failures need their own contract; do not use a generic response to hide outages from operations.

### 5.2. Public rate limits and subject throttling

If the public API returns `429` by source, documentation must explain a meaning callers can act on without exposing private subject history. Internal subject limits may need to remain masked behind generic responses per policy.

RFC 6585 defines `429` for too many requests and allows a `Retry-After` header. Counting by account, IP, or other scopes is part of the system contract. [RFC 6585 §4](https://www.rfc-editor.org/rfc/rfc6585.html#section-4).

Do not expose sensitive anti-abuse thresholds in error details if policy forbids it. Clients still need to know whether to wait, stop automatic retries, or offer an alternative path.

## 6. Proof, grants, and session impact

Proof-exchange documentation must answer where tokens come from, their purpose, how they are submitted, when they expire, and when they are consumed. Never require passing proofs in API URLs when they can be sent safely in request bodies and kept out of logs.

In the illustrative bearer model, proof is sent in the body to a dedicated operation, after which the server may issue an opaque recovery grant with restricted actions. That grant is not yet a system-wide access token.

### 6.1. Expiry and single-use contract

Specify the point at which the server evaluates time: upon request receipt, at processing start, or at the authorization decision point per design. Use server time; never allow clients to pass `now` to extend a proof.

If a proof is exchanged for a one-time grant, retrying the exchange after losing the response must not by default mint a new grant. Documentation needs an explicit workflow: controlled idempotency/reconciliation or restarting an eligible proof path per policy.

An illustrative TTL value must be flagged as an example if it does not reflect live policy. Never pick an arbitrary number and let it become an SDK commitment.

### 6.2. Purpose and generation

A password-reset token must not be documented as authority to reset MFA or add a passkey. Every operation accepting a grant must check action/purpose alongside tenant/subject and appropriate current state.

When resends increment generation, cancellations, or forced factor resets invalidate old privileges, documentation must state the impact on held proofs/grants. Writing only `"token expires"` inadequately describes the lifecycle.

### 6.3. Post-recovery sessions

State explicitly whether the API automatically signs the user in, which sessions/refresh tokens are revoked, when new access is granted, and pending states if external effects have not yet finished.

In this lesson's illustrative contract, the password-reset operation does not return a full login session. The client must go through the authentication step required by the system.

If another implementation uses auto-login, documentation must describe its actual privilege level and assurance; never copy this illustrative contract while letting actual behavior diverge unchecked.

## 7. Status codes, problem details, and allowed disclosure

An illustrative policy table, not a mandatory mapping for every recovery API:

| Situation | Candidate response in example contract | What the client needs to know |
| --- | --- | --- |
| Schema-valid initiation | 202 with generic message | Does not confirm account/delivery/completion |
| Invalid body | 400 with disclosable validation | Fix types/fields; do not retry verbatim |
| Proof invalid for exchange | 400 with generic proof code | Do not infer account-specific state |
| Missing or invalid bearer grant | 401 on operations requiring HTTP auth | Lacks valid authorization for the operation |
| Valid grant, wrong action | 403 per contract | Do not repurpose or probe other APIs to bypass |
| Conflicting scope/payload on replay | 409 | Do not rotate key blindly to proceed |
| Publicly disclosable rate limit | 429 | Wait per contract; do not hammer retries |
| Dependency unable to decide | 503 or matching error contract | Outcome may require reconciliation; do not assume rollback |
| Password reset completed per contract | 204 | No body and no automatic full session |

If using `401`, the response must include an appropriate `WWW-Authenticate` challenge per HTTP. Never document a JSON error as a replacement for that required header. HTTP `204` carries no response content. [RFC 9110 §15.5.2 and §15.3.5](https://www.rfc-editor.org/rfc/rfc9110.html).

### 7.1. An illustrative problem response

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://docs.example.invalid/problems/recovery-proof-invalid",
  "title": "Unable to use recovery proof",
  "status": 400,
  "code": "RECOVERY_PROOF_INVALID",
  "detail": "Please follow the appropriate recovery instructions again."
}
```

RFC 9457 provides the problem-details model for HTTP errors and warns against leaking risk-inducing information. `code` in the example is an API-defined extension, not a standard mandatory RFC field. [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html).

In a specific contract, certain fields may be required for SDK stability. Distinguish those from general standard requirements. Messages may be localized, while machine codes need compatibility rules.

Never include stack traces, raw tokens, OTPs, account existence, full phone numbers, or internal policy details in `detail`. Any correlation reference should not be a public URL exposing the entire case.

### 7.2. Validation errors can also leak information

An `"email format invalid"` message differs from `"email not registered."` Only the first is typically a schema check; the second touches account data.

Fields like `proofExpired`, `mfaEnabled`, or `remainingAttempts` can create an oracle. Disclosure must be evaluated based on the caller and verified capabilities, not added merely because frontend wants to display details.

## 8. Timeouts, retries, and idempotency must be written per operation

HTTP methods alone do not determine whether a request is safe to retry in recovery workflows. A `POST` may have committed even if the client never received the response.

Documentation must distinguish:

| Operation | When response is lost | What must not be assumed |
| --- | --- | --- |
| Initiate/resend | May have recorded send intent or called provider | Timeout does not mean unsent |
| One-time proof exchange | Proof may be consumed and grant created | Do not assume re-exchanging yields a new grant |
| Replace password/factor | Mutation may have committed | Do not rotate operation key and re-run unconditionally |
| Cancel request | Cancellation may have taken effect while waiting | Do not resurrect request via old initiation retry |
| Enroll factor | Credential may be pending or active | Do not equate starting enrollment with completion |

### 8.1. Minimum idempotency contract

If the API supports `Idempotency-Key`, state:

- Which operations require or permit the key.
- Which namespace binds tenant, subject/grant, and mutation type.
- How same key + same payload is handled.
- What outcome same key + semantically different payload returns.
- How two concurrent in-flight requests behave.
- How long keys/outcomes are retained per policy and what guarantees hold afterward.
- How callers must authenticate to re-read an outcome.
- What key or grant expiration means for past operation outcomes.

A key is not authorization. A caller knowing a key must not view or execute another subject's operation.

If a grant is already consumed, returning the prior receipt/outcome requires a verification rule bound to the exact operation and caller; do not turn a used grant into authority to run a new action. If the caller is no longer eligible to read back the outcome, an authorization failure does not prove the prior operation rolled back.

### 8.2. Retries must not mint extra secrets or privileges

Payload comparison must protect data like new passwords rather than dumping payloads into a ledger for easy diffing. Describe the fingerprint/binding mechanism and scope at the level integrators need, keeping secret details in internal design.

Replaying a successful outcome may return only the completion status. Never issue extra sessions, refresh tokens, recovery codes, or grants simply because a client re-sent an already-finished operation.

If an implementation lacks idempotency for an operation, documentation should state this plainly and indicate allowed reconciliation or restart paths. Advising `"retry up to three times"` does not resolve unknown side effects.

### 8.3. Concurrency and client-expected behaviors

Describe scenarios where the same token is submitted twice, resends invalidate old generations, cancellations race with finalization, and two recoveries target the same account.

Never promise that the request arriving first by client clock will win. State the commit condition and observable outcomes under the server contract.

For asynchronous operations, receipts/polling need authorization and clear states. In the OpenAPI example below, password reset returns `204` only when contract completion is achieved; an implementation returning `202` pending needs a different contract for pending states rather than merely changing the status code in docs.

## 9. Illustrative OpenAPI for the lost-password flow

The following chooses OpenAPI 3.1.1 as a fixed illustrative version; it does not claim this is the newest version or that all tools support it identically.

Three operations are included: public initiation, proof exchange, and password reset using a scoped grant. MFA, passkeys, support, and callbacks are outside this small document.

```yaml
openapi: 3.1.1
info:
  title: Account Recovery API - Educational Example
  version: 1.0.0-example
  description: >
    Educational example for password recovery.
    Not a deployed API of the project.
servers:
  - url: https://recovery.example.invalid
security:
  - RecoveryGrant: []
paths:
  /v1/account-recovery/requests:
    post:
      operationId: startPasswordRecovery
      summary: Initiate recovery with generic response
      security: []
      description: >
        Does not confirm account existence, successful delivery, or valid proof.
        Tenant is resolved from trusted routing context.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/StartRecoveryInput'
      responses:
        '202':
          description: Accepted under public initiation contract
          headers:
            Cache-Control:
              schema: { type: string, const: no-store }
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/GenericAccepted'
        '400':
          $ref: '#/components/responses/ProblemResponse'
        '429':
          $ref: '#/components/responses/Throttled'
        '503':
          $ref: '#/components/responses/ProblemResponse'
  /v1/account-recovery/token-exchanges:
    post:
      operationId: exchangeRecoveryProof
      summary: Exchange valid proof for a scoped grant
      security: []
      description: >
        Requires proof in body even without HTTP Authorization.
        Proof and grant bind exact purpose, subject, and tenant.
        Do not auto-retry on timeout; proof may already be consumed.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/ExchangeProofInput'
      responses:
        '200':
          description: Issued grant strictly for password reset per policy
          headers:
            Cache-Control:
              schema: { type: string, const: no-store }
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/RecoveryGrantOutput'
        '400':
          $ref: '#/components/responses/ProblemResponse'
        '429':
          $ref: '#/components/responses/Throttled'
        '503':
          $ref: '#/components/responses/ProblemResponse'
  /v1/account-recovery/password-resets:
    post:
      operationId: completePasswordReset
      summary: Change password with matching-purpose recovery grant
      description: >
        Requires bearer recovery grant and Idempotency-Key.
        Returns 204 only when completion conditions are satisfied.
        Does not grant a full sign-in session.
        Retries and outcome reads must obey operation bindings.
      parameters:
        - $ref: '#/components/parameters/OperationKey'
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/PasswordResetInput'
      responses:
        '204':
          description: Operation completed, no response body
          headers:
            Cache-Control:
              schema: { type: string, const: no-store }
        '400':
          $ref: '#/components/responses/ProblemResponse'
        '401':
          $ref: '#/components/responses/Unauthorized'
        '403':
          $ref: '#/components/responses/ProblemResponse'
        '409':
          $ref: '#/components/responses/ProblemResponse'
        '429':
          $ref: '#/components/responses/Throttled'
        '503':
          $ref: '#/components/responses/ProblemResponse'
components:
  securitySchemes:
    RecoveryGrant:
      type: http
      scheme: bearer
      bearerFormat: OpaqueRecoveryGrant
      description: >
        Scoped authority for password_reset operation.
        Not a general access token.
  parameters:
    OperationKey:
      name: Idempotency-Key
      in: header
      required: true
      description: >
        Key for the same operation and payload.
        Does not replace authorization; do not rotate key blindly on timeout.
      schema:
        type: string
        minLength: 16
        maxLength: 128
  responses:
    ProblemResponse:
      description: >
        Error per operation contract; code and detail filtered by caller.
      headers:
        Cache-Control:
          schema: { type: string, const: no-store }
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/Problem'
    Throttled:
      description: Publicly disclosable limit per policy
      headers:
        Cache-Control:
          schema: { type: string, const: no-store }
        Retry-After:
          description: Value if provided per HTTP contract
          schema: { type: string }
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/Problem'
    Unauthorized:
      description: Lacks valid HTTP authorization
      headers:
        Cache-Control:
          schema: { type: string, const: no-store }
        WWW-Authenticate:
          required: true
          schema: { type: string }
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/Problem'
  schemas:
    StartRecoveryInput:
      type: object
      additionalProperties: false
      required: [identifier, purpose]
      properties:
        identifier:
          type: string
          minLength: 1
          maxLength: 254
        purpose:
          type: string
          const: password_reset
    GenericAccepted:
      type: object
      additionalProperties: false
      required: [message]
      properties:
        message:
          type: string
    ExchangeProofInput:
      type: object
      additionalProperties: false
      required: [recoveryToken]
      properties:
        recoveryToken:
          type: string
          minLength: 1
          writeOnly: true
    RecoveryGrantOutput:
      type: object
      additionalProperties: false
      required: [recoveryGrant, expiresAt, allowedAction]
      properties:
        recoveryGrant:
          type: string
          minLength: 1
          description: Secret usable strictly within grant scope
        expiresAt:
          type: string
          format: date-time
        allowedAction:
          type: string
          const: password_reset
    PasswordResetInput:
      type: object
      additionalProperties: false
      required: [newPassword]
      properties:
        newPassword:
          type: string
          minLength: 1
          writeOnly: true
          description: Must meet server-enforced password policy
    Problem:
      type: object
      required: [type, title, status, code]
      properties:
        type:
          type: string
          format: uri
        title:
          type: string
        status:
          type: integer
          minimum: 400
          maximum: 599
        code:
          type: string
        detail:
          type: string
```

### 9.1. Meaning of security in the example

Root-level security applies by default to the password-change operation. The two public operations use `security: []` to override that requirement.

OpenAPI allows operations to override root security. Separate Security Requirement Objects in an array act as alternatives; never accidentally add an empty option unless intending to make security optional. [OpenAPI 3.1.1 — Operation Object and Security Requirement Object](https://spec.openapis.org/oas/v3.1.1.html).

Removing the HTTP bearer requirement for exchange does not remove the proof requirement in the body. Schemas also do not automatically enforce purpose, tenant, or single-use; those are server controls that must be covered in prose docs and verified by tests.

`bearerFormat` documents format for readers/tools; it does not turn an arbitrary token into an appropriately scoped grant. `writeOnly` likewise does not configure log redaction or prevent a proxy from capturing bodies.

### 9.2. Intentional limits of the example

The schema does not fully describe password rules, TTL values, rate-limit thresholds, or idempotency storage. These belong in real contracts with clear policy sources; never infer from `minLength: 1` that a one-character password is accepted by a real system.

A small OpenAPI file does not allow integrators to deduce reconciliation, support, or security assurance workflows. Link to those sections and identify unsupported parts.

Never change the password-reset operation to `security: []` simply to make Swagger UI testing easier. Test environments must provide ways to mint synthetic data/grants with proper privileges.

## 10. Write safe integration examples and sandboxes

Examples should use synthetic addresses, tokens, and accounts. Never capture live traffic and swap only the email while leaving real `Authorization` headers, cookies, token URLs, or proof artifacts intact.

An illustrative happy path may be presented in steps:

1. Submit initiation, receive generic message.
2. Within a controlled sandbox, retrieve proof via the corresponding test sink.
3. Exchange proof under matching purpose, receive scoped grant.
4. Submit password reset with grant and operation key.
5. Confirm completion response per contract without assuming a full session.
6. Perform subsequent authentication if required by the product.

Test sinks must never become public endpoints reading OTPs for any account. Sandbox documentation must specify data scope and differences from production.

### 10.1. Try it out and auto-generated clients

A documentation portal may store `Authorization` headers, request history, or entered values. Assess where it is stored, user scope, and how to prevent real secrets from entering inappropriate environments.

Do not assume generated SDKs understand recovery grants properly just because they share the bearer format with access tokens. Name credentials and methods clearly to reduce confusion, while still enforcing authorization server-side.

If a generator automatically retries `POST` requests or logs bodies in debug mode, documentation must provide per-operation configuration guidance. Never ship one client-wide retry config and treat it as safe across all recovery steps.

### 10.2. Browser and cookie-based variants

The example uses bearer grants to illustrate one contract style. Cookie-based implementations need dedicated documentation on cookie attributes, CSRF, origin/CORS, and terminating recovery sessions.

Bearer tokens do not by themselves make browser integrations safe; XSS protections, avoiding unsafe secret storage, and preventing leaks via analytics remain necessary.

CORS is not authorization. A browser preventing an origin from reading a response does not stop other clients from sending requests, nor replace subject/tenant/purpose checks.

## 11. Extend documentation for MFA, passkeys, and support

### 11.1. MFA recovery

Clearly state which independent factors the user still holds, which alternative proofs are accepted, and what privileges are granted after proof. Never document `"if MFA is lost, skip MFA"` as an API condition.

If issuing an enrollment grant, state its restricted action, expiry, single-use rule, and conditions moving the new factor from pending to active. Never let developers assume beginning enrollment completes recovery.

Documentation must state how old sessions, recovery codes, and remembered devices are impacted per policy. Resetting a binding does not automatically revoke all previously granted privileges.

### 11.2. Passkey recovery

WebAuthn registration has distinct steps and payloads; never describe a new passkey like a replacement password string. Guidance must link to the system's appropriate registration/verification contract.

Explain the difference between revoking a credential binding at the relying party and deleting private keys/copies from devices. APIs should not promise remote wiping when only updating server records.

Never let proof for regaining account access automatically authorize adding any authenticator across arbitrary tenants. Enrollment requires matching account, RP context, and policy.

### 11.3. Support/admin and callbacks

Support APIs require separate principals, scopes, approvals, and audits. Do not expose them under the same limited security scheme designed for user recovery.

Webhooks must describe source verification, event binding, duplicates, ordering, and replay handling per provider contract. A callback reporting delivery must not be documented as verified proof.

Internal operator responses may be more detailed than public APIs, yet still require privilege boundaries and redaction. Never share an internal schema containing secrets with a public portal simply because code reuses a DTO.

## 12. Versioning and security-relevant changes

The following changes can affect clients or privileges even when paths do not change:

| Change | Impact to evaluate |
| --- | --- |
| Switching from anonymous to requiring grant | Client and verification workflows change |
| Changing grant purpose/action | Granted authority and eligible APIs change |
| Changing lifetimes or expiry evaluation points | Client retries/handoffs may break |
| Changing resend/generation rules | Old proofs may invalidate under new rules |
| Switching synchronous to asynchronous | Clients need receipts, polling, and pending outcomes |
| Adding required fields or closing schema | Old requests may be rejected |
| Changing error codes or public details | SDKs and disclosed information change |
| Changing idempotency scope/retention | Retries may behave differently |
| Changing session policy | Users may retain or lose privileges differently |

Never dismiss every description edit as `"docs only."` The old description may be the only guidance instructing clients to use grants within proper scope.

### 12.1. Synchronize policy, code, and documentation

Record versions, owners, statuses, and environments to which contracts apply. If policies vary by tenant or account class, document how clients discover published parameters rather than hardcoding one example as a promise for all tenants.

Emergency incident changes must be reflected in contracts and changelogs per process. An endpoint blocked at the gateway while docs still instruct calling it increases errors and support load.

Deprecations must state what is ending support and safe migration paths. Never allow old endpoints to keep granting weaker privileges merely because legacy clients have not upgraded.

## 13. Verify documentation against observable behavior

At least three layers must be distinguished:

| Verification layer | Proves | Does not automatically prove |
| --- | --- | --- |
| Parse/lint OpenAPI | Structure, references, certain schema rules | Server enforces privileges and policy |
| Contract tests | Request/response match tested cases | All races, abuse paths, and state transitions |
| Security/workflow tests | Selected invariants in real flows | All configurations, tenants, and dependencies are safe |

Never mark an API `"secured"` simply because OpenAPI renders cleanly and the happy path returns 200.

### 13.1. Oracles to inspect

Cross-check responses against committed state, consumed proofs/grants, notification outboxes, credential versions, and session privileges.

An endpoint might return `403` yet have already mutated the factor before catching the wrong purpose. Checking status codes alone misses that bug.

Anti-enumeration tests must inspect bodies, headers, and observable behavior; timing measurements require controlled environments and methodology. One pair of requests with similar latency does not prove all leakage channels are closed.

### 13.2. Negative tests and ambiguous outcomes

Prepare proofs with wrong purpose, wrong tenant, expired, already used, old generation, and enrollment-only grants hitting sensitive APIs.

Induce concurrent requests and post-commit failures before response delivery. Verify retry/idempotency documentation reflects true outcomes and actual state.

A test passing a cryptographically malformed proof does not prove tenant binding is enforced. Inputs must remain valid on all other conditions to isolate the control being evaluated.

## 14. Recovery API documentation acceptance matrix

| ID | Item to verify | Expected outcome |
| --- | --- | --- |
| DOC-01 | Root/operation security | Public and protected operations declared accurately |
| DOC-02 | Recovery grant scheme | Not confused with full session/access token |
| DOC-03 | Public start | Does not leak accounts/delivery outside contract |
| DOC-04 | Proof exchange | Purpose, binding, expiry, and single-use clear |
| DOC-05 | Grant authorization | Matching tenant, subject, action, and generation |
| DOC-06 | Password/factor completion | Milestones and session impacts stated accurately |
| DOC-07 | 202 and 204 | Accepted not confused with completed; no body on 204 |
| DOC-08 | 401 | Includes appropriate `WWW-Authenticate` |
| DOC-09 | Problem details | Stable schema/codes; detail filtered by caller |
| DOC-10 | Rate limits | Retries and public info create no out-of-policy oracle |
| DOC-11 | Post-commit timeout | Does not advise blind re-execution |
| DOC-12 | Idempotency conflict | Same key/different payload and concurrency contracted |
| DOC-13 | Consumed/expired grant | Does not reopen authority; auth error not mistaken for rollback |
| DOC-14 | Resend/cancel/race | Stale proofs and race states documented |
| DOC-15 | Async receipt if present | Read permissions and pending/unknown states clear |
| DOC-16 | Browser/cookie variant | CSRF, CORS, and secret handling properly addressed |
| DOC-17 | Examples/sandbox | Synthetic data, no real secrets, no public OTP-read endpoints |
| DOC-18 | Support/webhook | Separate authority; callbacks never mint unauthorized proof |
| DOC-19 | Version/change policy | Security and compatibility changes tracked |
| DOC-20 | Evidence | Docs cross-checked against code, config, and in-scope tests |

This matrix is an evaluation tool, not a certification. Mark which items are verified, which are pending, and which configurations lack evidence.

## 15. Handover and maintenance records

A handover package may include versioned OpenAPI specs, workflow guides, error catalogues, retry/idempotency contracts, sandbox guides, and evidence from test cases.

```text
CONTRACT_ID: recovery-api-example-v1
SCOPE: operations, environments and caller types
OWNER: implementation and documentation owners
SECURITY_MODEL: proof, grant, session and operator boundaries
STATE_AND_EFFECTS: transitions and completion conditions
ERRORS_AND_RETRY: codes, ambiguity, idempotency and reconcile
DATA_HANDLING: cache, logs, examples and sandbox
VERIFICATION: actual checks and known gaps
CHANGE_HISTORY: versions and security-relevant changes
```

Do not mark every item `PASS` just upon drafting docs. Sample code in this lesson is not evidence of a tested real implementation.

When drift is detected, determine whether code is wrong, documentation is wrong, or policy remains undecided. Never edit descriptions to legitimize a weaker authorization path without reviewing behavior.

A useful issue states the operation, caller, initial state, request, actual outcome, and diverging contract section. Reports should use safe references rather than pasting `Authorization` headers or still-valid proofs.

## 16. Design exercises

**Exercise A — 202 mistaken for sent.** A client displays `"SMS arrived"` after the generic initiation response. Rewrite the contract and UI guidance to preserve `accepted` semantics without disclosing account existence.

**Exercise B — Grant confused with access token.** An SDK uses a recovery grant on sensitive data-management APIs. Identify naming, security scheme, scope documentation, and server test changes needed to block confusion.

**Exercise C — Timeout after password change.** The server committed, yet the response was lost. Describe the operation identity, outcome-read conditions, and behavior when the grant expires; explain why rotating the key and retrying blindly fails.

**Exercise D — Status endpoint breaks anti-enumeration.** The start endpoint responds generically, yet an email-based poll endpoint returns real status. Redesign read permissions/payloads or drop unsafe public polling from the contract.

**Exercise E — OpenAPI makes security optional.** Root requires bearer, yet one operation adds an empty security alternative. Analyze OAS semantics and propose a test catching mis-published protected operations.

**Exercise F — Schema-valid docs with broken workflow.** OpenAPI renders cleanly, yet prose allows retrying single-use proof exchange after any timeout. Specify data and fault injection needed to prove the token may be consumed, then write client guidance reflecting the true contract.

Good recovery API documentation lets integrators know what authority they hold, which milestone an operation reached, and how to act when outcomes fail or remain unknown. Those facts must connect to verifiable policies and server behavior.
