# Step-up authentication

## 1. When is additional authentication required?

**Step-up authentication** is requiring a user to satisfy additional authentication conditions when the current context is insufficient for a resource or operation. The requirement may involve a stronger method, phishing resistance, recency of authentication, or a combination of conditions.

For example, Lan logs in to the HR admin portal to view the employee directory. When Lan wants to assign an admin role to Minh, the backend requires additional authentication via an appropriate method before proceeding. Lan is already logged in, but the current evidence is insufficient for that operation.

OWASP recommends reauthentication for sensitive functions and after risk events such as account recovery or important profile changes. [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#reauthentication-after-risk-events).

The benefit of step-up is expressing requirements according to usage context. Users can perform routine work under a baseline policy, while actions needing extra protection sit behind a dedicated condition. This mechanism must be enforced at the backend; a UI dialog does not protect an API on its own.

## 2. Distinguishing step-up from related concepts

| Concept | Role |
| --- | --- |
| Initial login | Establishes initial identity and authentication context. |
| MFA | Uses multiple distinct authentication factor types per the applied process. |
| Reauthentication | Performs authentication again to obtain appropriate or fresher evidence. |
| Step-up | Requires meeting additional authentication conditions for the accessed context. |
| Authorization | Decides whether the user has permission to perform an action on a resource. |
| Business approval | Satisfies conditions like manager approval or dual-person approval. |

These mechanisms can be combined. An initial login that already used MFA may still require reauthentication because the evidence is too old. A step-up requirement may be satisfied by an appropriate authenticator without necessarily showing multiple screens.

In Lan's example, completing step-up only adds authentication evidence. The backend must still verify that Lan has permission to assign that exact role, to that target person, in that tenant. If Lan lacks that permission, entering another code creates no new privilege.

Similarly, reauthentication does not substitute for manager approval if a privilege-granting process requires approval. The two conditions protect different boundaries.

## 3. Evaluating strength, freshness, and usage scope

A step-up policy must answer three sets of questions:

| Evaluation dimension | Example questions |
| --- | --- |
| Authentication properties | Does the method used satisfy the context class or phishing-resistance requirement? |
| Freshness | How long ago did the qualifying authentication event occur? |
| Usage scope | For which session, action, and resource is the evidence accepted? |

NIST treats AAL as a requirement on the authentication process, while noting that risk signals do not replace an authentication factor or alter the AAL on their own. [NIST — Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/).

Therefore, a low risk score is not evidence that Lan just used an authenticator. Conversely, a high risk score may prompt the system to require more evidence, or deny according to policy if the situation cannot be safely handled by additional authentication alone.

Distinguish “has MFA” from “uses a phishing-resistant method”. A code typed into a spoofed page can be relayed immediately to another session. The design team must choose a method satisfying the required properties rather than merely counting user steps.

## 4. Choosing the right trigger points

In an IAM application, the following operations may be evaluated for placing additional conditions:

- Adding or changing authenticators, recovery addresses, or MFA methods.
- Assigning privileged roles, modifying access policies, or changing federation configurations.
- Exporting sensitive data, creating broad-scope credentials, or altering security settings.
- Continuing important operations after an account recovery event.

These are illustrative situations; each system must define requirements based on the consequences of mistaken authentication and practical usability needs.

Not every operation labeled “admin” requires the same condition. For example, viewing identity sync status has different consequences than changing organization-wide permission rules. Policy should align with the action, resource, and blast radius.

When using behavioral signals, describe how decisions are made. An IP change can occur when a user switches networks; it does not prove account takeover by itself. The system must use signals in context and define clear outcomes for each risk level.

## 5. Writing testable policies

An application-defined example:

```yaml
policyId: grant-admin-role-v3
operation: ROLE_GRANT
acceptedAuthenticationContexts:
  - urn:example:acr:privileged-v1
maximumAuthenticationAgeSeconds: 300
evidenceScope: SINGLE_OPERATION
pendingOperationLifetimeSeconds: 120
```

This is a lesson schema and set of example values, not a mandatory standard configuration from NIST or OIDC. The implementation assumes class `privileged-v1` has documented rules defining accepted methods and properties.

In the example:

- Evidence must satisfy a context class accepted by the backend.
- The corresponding authentication event must be no older than 300 seconds when evaluated.
- Permission to proceed is restricted to the pending operation.
- The pending operation expires after 120 seconds by the server clock.

The two lifetimes have distinct meanings. Authentication evidence may still be fresh enough while a pending operation has expired; conversely, an unexpired operation does not mean current evidence satisfies policy.

The backend must determine the policy from trusted configuration. Callers must not be able to lower `maximumAuthenticationAgeSeconds`, switch `policyId` to an easier one, or declare satisfaction via a request field.

## 6. Execution flow from request to business change

An illustrative flow for Lan assigning an admin role:

1. The backend receives the request and validates the current session or access token.
2. The backend checks Lan's permissions on the tenant, target recipient, and requested role.
3. The backend determines the authentication policy for this operation.
4. If current evidence is insufficient, the backend does not alter the role yet and creates a step-up requirement.
5. Lan completes the appropriate authentication process through a trusted component.
6. The backend verifies the result and links it to the right subject and pending request.
7. The backend rechecks policy, permissions, and business data at execution time.
8. The backend records the change, marks the operation outcome, and emits appropriate audit events.

If the current context already satisfies policy, the application can proceed per design without generating an unnecessary prompt. If the user cancels or fails to complete additional authentication, the sensitive operation has not been executed.

The key is maintaining the boundary between **pending evidence** and **already executed**. Do not assign the role first and prompt for authentication afterward, because by then the harm to prevent has already occurred.

## 7. Binding results to the right person and operation

Example of the backend storing a pending request:

```json
{
  "pending_operation_id": "pending-81",
  "actor_subject": "user-42",
  "session_reference": "server-session-ref-7",
  "operation": "ROLE_GRANT",
  "tenant_id": "tenant-a",
  "target_subject": "user-73",
  "requested_role": "ADMIN",
  "policy_id": "grant-admin-role-v3",
  "status": "PENDING"
}
```

This is application-defined data protected by the backend. The `pending_operation_id` only serves correlation; knowing that ID must not be treated as authenticated or authorized.

Upon receiving the result, verify at least:

- The result comes from a trusted authentication source and belongs to the initiated flow.
- The subject matches the actor performing the operation; with federation, identify the subject within the right issuer domain.
- Session binding remains valid per workflow, even if the session identifier was rotated during reauthentication.
- The operation has not expired, been canceled, or already been consumed against policy.
- Tenant, target recipient, and role still match what was evaluated.

For example, additional authentication for granting role `AUDITOR` should not be reused by changing the request to role `ADMIN`. Similarly, a result from Minh's account must not be attached to Lan's pending operation merely because both are signed in on the same browser.

OWASP Transaction Authorization emphasizes server-side controls and binding authorization to transaction data. Proving that the user just authenticated and proving they confirmed the specific transaction content must be designed clearly. [OWASP — Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html).

A generic WebAuthn or MFA step does not by itself prove the user read and agreed to all business parameters. If the system requires confirming specific transaction details, a corresponding workflow must be added.

## 8. Step-up in OpenID Connect

OIDC provides relevant information and parameters:

| Name | Meaning |
| --- | --- |
| `acr` | Authentication context class satisfied. |
| `amr` | Authentication methods used. |
| `auth_time` | Time when the user authenticated. |
| `acr_values` | Context classes requested by the client in order of preference. |
| `max_age` | Maximum allowable age of active authentication, in seconds. |

`acr_values` is a request, not a guaranteed outcome. In OIDC Core, it requests `acr` as a voluntary claim. When `max_age` is used, the returned ID Token must contain `auth_time`. Parties must agree on the meaning of `acr` values. [OpenID Connect Core — Authentication Request](https://openid.net/specs/openid-connect-core-1_0.html#AuthRequest).

For example, the client requests class `urn:example:acr:privileged-v1` and `max_age=300`. After the user returns, the backend must still verify the response and evaluate the actual values received. A successful response lacking the required evidence is insufficient to execute the operation.

Do not compare `acr` strings lexicographically or assume every issuer shares the same scale. Applications must map agreed-upon classes; if a value's meaning is unknown, do not automatically interpret it as a high level.

## 9. How can OAuth APIs request step-up?

RFC 9470 defines the `insufficient_user_authentication` error and `acr_values`, `max_age` parameters in a Bearer challenge so a resource server can communicate context or freshness requirements to a client. [RFC 9470 — Authentication Requirements Challenge](https://www.rfc-editor.org/rfc/rfc9470.html#section-3).

Illustrative example (header written on a single line):

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="insufficient_user_authentication", acr_values="urn:example:acr:privileged-v1", max_age="300"
```

A participating client supporting the flow can request the authorization server to perform appropriate authentication, obtain a new access token, and retry the API call. The resource server must check whether the new token actually satisfies the requirement.

This is a mechanism of the implemented profile, which does not mean every OAuth system automatically supports step-up merely by recognizing `acr_values`. Capabilities of the client, authorization server, and resource server must be aligned.

APIs consume authentication info from verified access tokens or an agreed equivalent source. RFC 9068 describes claims such as `auth_time`, `acr`, and `amr` in JWT access tokens and validation rules for this token type. [RFC 9068 — JWT Access Token Profile](https://www.rfc-editor.org/rfc/rfc9068.html).

Do not take an ID Token issued to a client and use it by default as an access token to call arbitrary APIs. Nor should you trust claims merely because a JWT payload decoded; issuer, token type, audience, and relevant verification conditions must match.

If the requirement cannot be met, the flow must end with a clear outcome. Clients must not loop endlessly acquiring tokens and retrying the same API with unchanged evidence.

## 10. Freshness must rely on the authentication event

Suppose Lan authenticated at 08:00, a new token was issued at 10:00, and Lan requests a role grant at 10:01. The token is only one minute old, yet the authentication event may be over two hours old.

OIDC specifies that `auth_time` in an ID Token returned via refresh, if present, still reflects the initial authentication rather than the new issuance time. [OpenID Connect Core — Successful Refresh Response](https://openid.net/specs/openid-connect-core-1_0.html#RefreshTokenResponse).

Under this article's policy, the backend evaluates the age of **the authentication event satisfying the required class**. Do not substitute dialog open time, client callback receipt time, or the token's `iat` field as evidence.

If the context tracks multiple factors occurring at different times, establish clear rules on which event satisfies policy and which freshness timestamp applies. A session's `lastSeenAt` field is not enough to describe those details.

NIST also distinguishes session maintenance from reauthentication and does not permit treating a session as having a higher AAL than the authentication event that created it. [NIST — Session Management](https://pages.nist.gov/800-63-4/sp800-63b/session/).

Therefore, rotating cookies or refreshing tokens does not automatically turn into an active user authentication. Applications must manage both baseline session limits and windows permitting sensitive operations.

## 11. Completing the operation and handling contention

While Lan is performing additional authentication, conditions can change:

- Lan's account is disabled or role-granting permissions are revoked.
- The tenant is locked under an operational procedure.
- The requested role is deleted or its grant conditions change.
- Another tab already executed or canceled the pending operation.

Therefore, final execution must recheck state and authorization. The step-up outcome is one input into the decision, not a permission snapshot accepted indefinitely afterward.

For one-time evidence, marking it consumed must coordinate safely with the business mutation. If two concurrent requests both read status `PENDING` and both execute, an “authenticated” flag will not prevent duplicate effects. The application needs transactions, conditional state transitions, or durable coordination suited to its architecture.

When a network failure occurs after writing the change, the client may retry the request. The system must distinguish querying the outcome of the same operation from creating a new operation. Idempotency design addresses this scenario; its purpose is distinct from verifying an authenticator.

## 12. Failures, recovery, and user experience

A complete design must define outcomes when:

- The user cancels the request or times out.
- No method satisfies the policy.
- The authentication service is down or returns an unsuitable context.
- The user logs in as a different account during SSO.
- Signs of attack appear or attempt limits are exceeded.

In those cases, the backend has not executed the protected operation. Do not silently substitute a stronger requirement with an easier method just to continue. If policy permits an alternative, document its conditions and corresponding protections.

Losing an authenticator is a recovery problem. Recovery workflows can let users regain access per policy, but should not become a bypass around conditions for privileged operations.

The UI should briefly explain which operation needs extra verification, allow cancellation, and preserve non-sensitive input data where appropriate. Avoid exposing internal risk-scoring secrets or leading users through dead-end loops.

User step-up must also be separated from workload credentials. Interactive prompts do not fit automated service flows; those flows need dedicated authentication and authorization policies.

## 13. Auditing and test scenarios

Audits should explain which operation requested step-up, under which policy, what evidence was confirmed, and what the final decision was. Exclude raw passwords, OTPs, access tokens, and session IDs from logs per appropriate guidance. [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html).

Application-defined example events include `step_up_requested`, `step_up_satisfied`, `step_up_cancelled`, `step_up_expired`, and `protected_operation_completed`. Separating “additional authentication succeeded” from “business change completed” helps investigate cases denied after authentication.

| Test scenario | Expected outcome in the example |
| --- | --- |
| Baseline session calls role-grant API directly | API requires additional condition before modifying state. |
| Frontend sends `stepUpPassed=true` | Does not accept self-declared flag as evidence. |
| Authentication is strong enough but too old | Requests fresh evidence per policy. |
| Token recently refreshed but authentication event is old | Does not use token age to bypass freshness condition. |
| Callback belongs to another account | Does not attach to the original subject's operation. |
| Tenant, recipient, or role changed after step-up | Does not use evidence outside evaluated scope. |
| Unrecognized `acr` or missing context | Does not treat as satisfied by default. |
| Permissions revoked while user is stepping up | Rechecks and denies mutation if permission is gone. |
| Two requests concurrently use a one-time result | Does not produce two unintended effects. |
| User cancels or pending request expires | Protected operation is not executed. |
| Authorization server cannot meet requested class | Returns clear result without downgrading policy or looping infinitely. |

When designing step-up, you must be able to describe the decision chain from initial request to final mutation: which policy applied, what evidence was trusted, whom it bound to, and within what scope it was used. That framing connects authentication, MFA, sessions, SSO, and privilege control into an auditable IAM flow.
