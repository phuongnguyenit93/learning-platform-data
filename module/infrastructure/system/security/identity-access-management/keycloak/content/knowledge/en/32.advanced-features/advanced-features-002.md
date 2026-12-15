# Distinguishing Standard Token Exchange from Legacy Mechanisms

Two requests sent to the same token endpoint with the same token exchange grant type do not necessarily mean the same thing in Keycloak. The standard mechanism and the legacy mechanism differ in client model, how scopes and audiences are applied, authorization permissions, and supported use cases.

This is especially important when upgrading a system that has long used token exchange. A request may still return HTTP success while the new token carries a different audience, roles, or lifecycle than the application contract expects. This lesson helps identify the right mechanism, design appropriate requests, and migrate with behavioral testing.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish the RFC standard from the scope implemented by a given Keycloak version.
- Identify Standard Token Exchange V2 and Legacy Token Exchange V1.
- Explain the roles of initial client, requester client, target resource, and subject token.
- Analyze scope/audience differences when migrating from V1 to V2.
- Avoid confusing token exchange with refresh, client credentials, impersonation, or federated login.
- Plan testing and migration without unintentionally broadening permissions.

## 2. A Protocol Standard Differs from a Product Feature

RFC 8693 defines a grant for requesting a new token based on a presented token, along with related parameters and semantics. The specification describes a broad framework; a product supporting this grant does not mean every token type, parameter, or delegation style is implemented. [RFC 8693](https://www.rfc-editor.org/rfc/rfc8693.html)

Therefore, always ask three questions:

1. Which protocol and parameters is the request using?
2. Which feature branch does the running Keycloak version execute?
3. What output contract does the application actually rely on?

Saying "the system uses RFC 8693" is not enough to answer which client may exchange, which resource the token is for, or whether a refresh token is issued.

### 2.1 Two Implementations to Distinguish

Keycloak uses the feature identifiers `token-exchange-standard:v2` and `token-exchange:v1`. Feature documentation distinguishes supported features, preview features, and versioned features; using a feature name without specifying the version can lead to different selections across releases. [Keycloak Feature Management](https://www.keycloak.org/server/features)

Standard Token Exchange became supported in Keycloak 26.2 with an internal-to-internal scope. This is a historical milestone, not a claim that every subsequent release shares the exact same behavior set. [Keycloak 26.2 Release Notes](https://www.keycloak.org/docs/26.5.7/release_notes/#keycloak-26-2-0)

In the token exchange documentation referenced for this lesson, V2 is the supported implementation enabled by default on the server; V1 is the deprecated preview mechanism disabled by default. "Enabled on the server" must still be distinguished from whether a client is allowed to use it. [Two Token Exchange Implementations](https://www.keycloak.org/securing-apps/token-exchange)

When applying this, lock down the exact distribution version, image, and active features of your environment. Do not take an old V1 guide as configuration for V2 just because the endpoint is the same.

## 3. Roles in an Exchange

Suppose a user opens a portal, the portal calls Order API, and Order API needs to call Invoice API:

```mermaid
sequenceDiagram
    participant U as User
    participant P as Portal
    participant O as Order API
    participant K as Keycloak
    participant I as Invoice API
    U->>P: Logs in via designed flow
    P->>O: Calls API with token intended for Order API
    O->>K: Authenticates client and requests subject token exchange
    K-->>O: New token per policy
    O->>I: Calls Invoice API with new token
    I->>I: Verifies token and checks permissions
    I-->>O: Result
    O-->>P: Business result
```

| Role | In the example | Security question |
|---|---|---|
| Subject | User whose identity is represented in the token | Does that user have permission to perform the operation? |
| Initial client | Portal that initiates token acquisition | In what context was the original token issued? |
| Requester client | Order API sending the exchange request | Is it authenticated and allowed to use the input token? |
| Target resource/audience | Invoice API receiving the new token | Is the token actually intended for this API? |
| Authorization server | Keycloak | Which policies govern issuance? |

A service can be a resource server when receiving a request and an OAuth client when calling the token endpoint. Both roles coexisting does not mean the service may exchange every token it happens to receive.

The subject token is an input to the exchange operation. Client authentication proves the requester's identity. Do not treat possession of the subject token as a substitute for client authentication requirements.

## 4. Key Differences to Remember

The table below focuses on differences that directly affect migration. Other extensions must be checked separately per release.

| Aspect | Standard V2 | Legacy V1 |
|---|---|---|
| Core mechanism | Internal-to-internal under the new model | Old implementation, including additional legacy use cases |
| Requester | Confidential client | Limited public client support |
| Scope resolved against | Requester client | Target client |
| Audience request | Can take multiple values, used for filtering | Single target client |
| FGAP permissions for exchange | Does not use V1 permissions | Depends on FGAP V1 |
| Default requested type | Access token | Refresh token |

Reference: [Keycloak Comparison of V2 and V1](https://www.keycloak.org/securing-apps/token-exchange#comparison-of-standard-token-exchange-and-legacy-token-exchange).

The design consequence is that you must review the contract, not just flip a feature flag. In particular, an application that previously expected a refresh token or read roles from the target client may need updates to both configuration and response handling.

### 4.1 Same Endpoint Has No Universal "Select V2" Parameter

Do not invent `version=2` and expect the endpoint to change semantics. Features and clients must be configured according to the version documentation.

The migration guide explains that both mechanisms can be enabled simultaneously; execution routing also depends on client configuration and request parameters. Non-standard parameters such as `requested_issuer` or `requested_subject` indicate a legacy request. FGAP V2 does not replace FGAP V1 exchange permissions. [Token Exchange Migration Guide](https://www.keycloak.org/docs/latest/upgrading/index.html#_migration_changes)

Therefore, a test passing in an environment with both mechanisms enabled does not prove the request went through V2. Inspect actual requests and re-run in a test environment where the V1 branch is removed if the goal is to prove no legacy dependency remains.

### 4.2 Full RFC Is Not a List of V2 Capabilities

You may see concepts like actor, resource, multiple token types, or impersonation in the specification. Do not arbitrarily send every parameter and assume Keycloak must support it.

Similarly, a separate delegation feature in a newer release must be evaluated as its own feature, with its own support status and policies. Do not attribute that capability by default to every V2 release, nor take V1's support for a form of impersonation as proof that V2 behaves the same way.

## 5. Conditions for a Typical V2 Request

In the currently documented V2 internal-to-internal model:

- The requester must be a confidential client with Standard Token Exchange enabled on the client.
- The requester authenticates using the configured client authentication method.
- The subject token is an access token; the requester must be in its audience, with the documented exception when a client exchanges a token issued for itself.

These conditions must be checked against other release constraints, especially tokens with proof-of-possession or consent. [Standard Token Exchange Conditions](https://www.keycloak.org/securing-apps/token-exchange#token-exchange-additional-details)

### 5.1 Why Must the Requester Be a Valid Recipient?

Consider a token intended only for another service that Order API obtained from logs or a misrouted request. A valid signature does not mean Order API is allowed to use it to request a new token.

At the application layer, Order API must still verify the input token and authorization for the operation before performing an exchange. If an Order API endpoint lets callers arbitrarily specify subject token, target, and scope without checks, it can become an unintended token-issuing intermediary.

### 5.2 Responsibilities Must Be Clearly Divided

| Component | Design responsibility |
|---|---|
| Initial request-receiving API | Verifies the input token and business permission |
| Requester client | Selects permitted scopes/audiences as needed, keeps credentials secure |
| Keycloak | Enforces issuance configuration and grant policies |
| Target API | Independently verifies the new token and checks resource permissions |
| Operations platform | Manages secrets, logs, rate limits, and resilience |

Do not skip verification at the target API just because the token went through an exchange. The new token still requires signature, issuer, audience, expiration, and permission checks per the API contract.

## 6. Scope and Audience: The Most Error-Prone Changes

### 6.1 Moving from Target to Requester

The migration guide emphasizes that V2 applies the client scopes of the requesting client rather than the target client indicated by audience as in the legacy mechanism. Public clients cannot send V2 exchange requests; legacy public-client downscoping use cases require another suitable design, such as the refresh grant under its conditions. [Changes When Migrating to V2](https://www.keycloak.org/docs/26.3.5/upgrading/#_migration_changes)

Implications in our example:

- Do not only configure `invoice.read` on Invoice API and assume Order API exchange will use it.
- Design client scopes, role scope mappings, and audiences on Order API in its role as requester.
- Unnecessary default scopes on the requester must also be reviewed.
- Expected tokens must be tested with multiple users having different permission sets.

This is where simply renaming configuration from V1 to V2 is usually insufficient.

### 6.2 Audience Is Not Permission to Call Every Resource

V2 uses `audience` to filter audiences resolvable from effective client scopes; it does not automatically add an unconfigured audience. `scope` may request optional client scopes, so exchange does not implicitly take only a subset of the subject token's claims. [V2 Scopes and Audiences](https://www.keycloak.org/securing-apps/token-exchange#scopes-and-audiences)

Thus, separate two questions:

1. Is the issued token intended for Invoice API?
2. Does the subject have permission to read the specific invoice?

Audience answers the first group of questions. Roles, scopes, and API policies answer the second. A token with the right audience but insufficient permissions must still be rejected.

### 6.3 Do Not Assume Absolute Downscoping Automatically

In our hypothetical design, the input token is intended only for Order API. The output token needs to be intended for Invoice API per the requester's policy. Assuming every output audience must already exist in the input token would misunderstand this model.

Conversely, do not treat the ability to configure new scopes as license for the requester to ask for arbitrary permissions. Restrict client scopes, role mappings, and policies as required, and test that the output token contains no out-of-contract scopes/roles.

If the organization requires strictly reducing permissions relative to the input, express that condition explicitly and use the policy mechanism supported by the deployed release; verify with negative tests. Do not treat the name "token exchange" as an automatic guarantee of that requirement.

## 7. Example Request Design and Token Contract

### 7.1 Example Assumptions

The following example is a hypothetical design for learning and testing:

- Realm `commerce` has Portal, Order API, and Invoice API.
- Order API has a confidential client to perform the exchange.
- The sample user is allowed to read invoices, not administer invoices.
- The requester's effective configuration allows generating tokens intended for Invoice API.
- The exchange branch used is V2 internal-to-internal.
- Client authentication and policies are properly configured for the test environment.

These assumptions must actually be provisioned before running; a sample request does not create roles, scopes, or audiences in the realm.

### 7.2 Illustrative Request

```http
POST https://id.example.test/realms/commerce/protocol/openid-connect/token
Authorization: <client-authentication-for-order-api>
Content-Type: application/x-www-form-urlencoded

grant_type=urn:ietf:params:oauth:grant-type:token-exchange
&subject_token=<validated-input-access-token>
&subject_token_type=urn:ietf:params:oauth:token-type:access_token
&requested_token_type=urn:ietf:params:oauth:token-type:access_token
&scope=invoice.read
&audience=invoice-api
```

This is a placeholder illustration. The header must be replaced with the registered authentication method; form values must be properly encoded. The URN names identify the grant type and token type per specification. [Token exchange parameters in RFC 8693](https://www.rfc-editor.org/rfc/rfc8693.html#section-2.1)

Explicitly specifying the requested token type makes the contract easier to test than relying on defaults. Requester credentials and subject tokens must stay in authorized backend services, never in browser code, logs, or URLs.

### 7.3 Inspecting Input and Output Tokens

A hypothetical input payload:

```json
{
  "iss": "https://id.example.test/realms/commerce",
  "sub": "user-example-42",
  "azp": "portal",
  "aud": ["order-api"]
}
```

Output contract desired by the design:

```json
{
  "iss": "https://id.example.test/realms/commerce",
  "sub": "user-example-42",
  "azp": "order-api",
  "aud": ["invoice-api"],
  "scope": "invoice.read",
  "resource_access": {
    "invoice-api": {
      "roles": ["invoice-reader"]
    }
  }
}
```

These are abbreviated payloads, not complete JWTs or guaranteed outputs for every Keycloak configuration. Claims, scope names, and roles are illustrative data; timestamps, signatures, and other metadata are omitted.

Tests must verify:

- The actual token has a valid signature from the trusted issuer.
- Subject remains the expected user.
- Requester is identified per contract.
- Audience includes exactly Invoice API and no unneeded resources.
- Invoice admin permissions do not appear.
- The target API accepts allowed read operations and rejects admin operations.

Do not merely decode the payload and mark it passed.

### 7.4 When the Request Succeeds but the Contract Is Wrong

Suppose the output token has the Invoice API audience but also carries an admin role for another client due to overly broad default scopes. Protocol-level exchange success does not prove the design obeys least privilege.

Conversely, a token might lack read permission because an optional scope was mistakenly placed on the target instead of the requester. In that case, fix the scopes model rather than granting all roles "to make it work."

A token contract should state both required fields and prohibited fields, especially sensitive audiences or roles.

## 8. Legacy Use Cases to Separate from Mechanical Migration

### 8.1 External-to-Internal

If the input is issued by an external issuer, additional trust relationships must be designed: which issuer is accepted, who owns subject mapping, whether accounts already exist or how they are created/linked, and which claims are trusted.

Do not treat an external token as an internal subject token merely because both use JWT format. Signatures from an external issuer require proper trust relationships; there is no reason for Keycloak to trust every incoming JWT.

When migrating a legacy integration of this kind, choose a federation or assertion grant architecture supported by the release and trust model. Switching internal-to-internal to V2 does not automatically migrate external flows.

### 8.2 Internal-to-External

If an application needs a token from an external provider, determine who holds that token, what authorizes retrieval, token lifetime, and external revocation.

A Keycloak token intended for internal APIs does not automatically become a token accepted by an external provider's API. This is a different integration problem from changing audience within the same realm.

### 8.3 Impersonation and Delegation

Impersonation may cause the recipient to see the subject's identity without full context of who is acting. Delegation requires representing and controlling the relationship between the represented party and the actor by design.

Do not use a parameter specifying a username and treat the application as authorized to act on behalf of anyone. A specific permission model, audit trail, and constraints are needed for permitted cases.

If a legacy system uses impersonation for user support, inventory who can initiate it and whether the target API is aware of the context. Do not lump it into the ordinary "exchange access token for access token" test suite.

These use cases need their own roadmap, especially when newer releases add specialized features with different support statuses. Do not assume deprecating V1 means all such needs already have an equivalent replacement.

## 9. How Token Exchange Differs from Similar Mechanisms

| Mechanism | Primary question it solves |
|---|---|
| Authorization code flow | User logs in and application receives results through an interactive flow |
| Refresh grant | Client requests a new token using a refresh token under lifecycle policy |
| Client credentials | Client acts with its own identity/permissions |
| Token exchange | Client presents an input token to request an output token under policy |
| Identity brokering | Federates authentication with another identity source |
| Impersonation/delegation | Controls one party acting in the context of another |

Client credentials is not an equivalent substitute when the business logic requires a specific user's permissions. It can change the subject and audit accountability entirely.

The refresh grant is not a license to exchange tokens from other clients. Conversely, using exchange to extend access instead of an appropriate session policy can create hard-to-control lifetimes.

Design should choose the mechanism based on subject, trust boundaries, and business requirements—not simply whichever request is easiest to send.

## 10. Lifecycle and Revocation Must Be Tested Separately

### 10.1 Do Not Infer Lifecycle Solely from Feature Name

Lifecycle changes exist across Standard Token Exchange releases, including how expiration is calculated relative to the subject token and compatibility modes. Therefore, consult the upgrading guide for your exact upgrade path instead of treating a measurement from an older release as a permanent contract. [Keycloak Upgrading Changes](https://www.keycloak.org/docs/latest/upgrading/index.html)

Measure scenarios:

- Long-lived and very short-lived subject tokens.
- Repeated exchange requests near expiration.
- Client not permitted to receive refresh tokens.
- Client configured to receive refresh tokens within an approved scope.
- Subject session ended or token source no longer allowed.
- New token used at APIs doing local verification or stateful checks per architecture.

### 10.2 Input Revocation Does Not Automatically Propagate Instantly

The output token is a credential needing its own validity policy. Do not claim that revoking the subject token immediately causes APIs to reject all derived access tokens unless that mechanism is proven.

An API verifying signatures locally may not query fresh state from Keycloak on every request. Token lifetime, session mechanisms, introspection, or other revocation mechanisms must align with actual requirements.

Refresh tokens and access tokens may relate differently within a release. Test suites should separate them rather than applying results from one token type to the other.

### 10.3 Do Not Enable Refresh Just to Avoid Updating the Client

A legacy application might expect a refresh token because of the old contract. Before enabling refresh issuance in the new design, ask:

- Does the requester genuinely need to keep acting when no new user request arrives?
- Are the duration and scope of action acceptable?
- Where is this credential stored, rotated, and revoked?
- Does the risk profile change if the requester is compromised?
- Can exchange be performed using a fresh input token per legitimate need instead?

Answers must come from requirements and policy, not merely from the fact that the old response included that field.

## 11. Migration Plan from V1 to V2

### 11.1 Inventory Current Dependencies

For each requester, record:

| Item | Information to collect |
|---|---|
| Client type | Confidential or public |
| Input type | Internal token, external token, or other case |
| Actual request | Grant, token type, scope, audience, and legacy parameters |
| Client authentication | Method and credential source |
| Authorization | Current permissions/policies and who can modify them |
| Output token | Subject, audience, scope, roles, token type, and lifecycle |
| Consumers | Which APIs verify it and which claims they rely on |
| Dependent behaviors | Refresh, revocation, session, audit, and retry |

Collect requests with tokens/credentials redacted. Do not use raw production HTTP body dumps as migration documentation.

### 11.2 Classify Before Modifying

Group flows into:

1. Internal-to-internal that can be redesigned for V2.
2. Public clients or flows relying on old behavior requiring architectural change.
3. External tokens or impersonation needing separate roadmaps.
4. Integrations with unknown contracts needing measurement first.

A list of "all clients with token exchange enabled" is not enough for this classification.

### 11.3 Build New Configuration in a Test Environment

Prepare requester, client authentication, scopes, and policies per the new contract. Use users with varying permission sets, not just admin accounts.

If possible, use dedicated test clients to compare the two models without immediately altering production configuration. Defaults, client scopes, and audiences must be verified empirically, not copied by name alone.

In the V2 target test suite, disable legacy fallback as supported by the release to expose requests still depending on V1. Do not enable all preview features as a default migration step.

### 11.4 Compare Semantically

Do not compare two JWTs as raw strings: timestamps, token IDs, signatures, or claim order may differ. Compare contracts:

- Which subject is acting.
- Whether requester and audience match.
- Which permissions are present and absent.
- TTL and expiration handling.
- Whether a refresh token is issued.
- Which cases are rejected.
- Whether audit preserves caller accountability.
- Whether the target API makes equivalent access decisions for the new requirement.

"HTTP 200 on both" is not a sufficient comparison.

### 11.5 Scoped Rollout

Select a small group of integrations, monitor exchange results, target API errors, and permission discrepancies. Do not log raw tokens for debugging.

Keep a clear remediation plan. If rollback to the old configuration is needed, determine how long tokens already issued under the new configuration remain valid and whether they caused lasting state changes.

Once all legacy dependencies are resolved, remove unused legacy features and permissions. Also update operational documentation so future engineers do not re-enable V1 based on an outdated guide.

## 12. Mandatory Contract Test Suite

| Test case | What to prove |
|---|---|
| Valid request per design | Issues right token type, subject, audience, and permissions |
| Client not permitted to exchange | Does not receive tokens against policy |
| Requester mismatched with input token | Cannot use tokens outside permitted relationships |
| Wrong client credentials | Rejected |
| Expired or invalid-signature subject token | Rejected |
| Audience outside permitted configuration set | Does not automatically open additional resources |
| Unapproved sensitive scope | Does not appear in output token |
| Read-only user | Cannot obtain or use admin permissions |
| Legacy parameters in pure V2 suite | Detects wrong-branch dependency |
| Public client attempting V2 exchange | Rejected per implementation capability |
| Refresh not requested | Response matches finalized contract |
| Revocation/session termination | Behavior matches token type and consumption architecture |
| Output token calling another API | Not accepted solely due to valid signature |
| User from another tenant | Does not cross data and policy boundaries |

Rejections must be tested at both the token endpoint and the resource. An API with a misconfigured audience can allow token abuse even when Keycloak issues tokens properly.

For multi-tenant systems, audience does not replace the entire tenant policy. The API must still bind subject and permissions to the accessed business object.

## 13. Observability Without Exposing Tokens

Useful operational data includes timestamp, realm, requester, target group, grant type, requested token type, normalized outcome, and appropriate correlation IDs.

Avoid logging subject tokens, output tokens, client secrets, authentication headers, or full response bodies. Scopes/audiences may also need control if their names reveal sensitive organizational information.

When investigating, distinguish:

- Token endpoint rejected the exchange.
- Exchange succeeded but output did not match the contract.
- Output was right but the target API was misconfigured.
- API validated the token properly but denied the action due to missing business permissions.

These four categories require different fixes. Broadening requester permissions to clear every error is an easy way to create excessive privilege.

## 14. Synthesis Scenario

A system used V1 so Order API could request a token for Invoice API. In the old configuration, the team placed required client scopes on the target client and the application expected a refresh token by default.

After enabling V2 for the requester, requests no longer yielded the same token. The team initially considered granting broad permissions to Order API.

Contract analysis revealed two separate dependencies: where scopes are resolved had changed, and the application relied on the old default token type. They adjusted scope configuration on the requester to least privilege, explicitly specified the requested access-token type, updated the client not to expect refresh if unneeded, and tested with a read-only user.

Another flow still used legacy parameters to act in another user's context. That flow was separated from the internal-to-internal migration and evaluated for its own permission and audit model. They did not mark the migration complete just because Order-to-Invoice passed.

The desired outcome is a clear set of contracts per use case rather than a single feature flag flipped across the entire system.

## 15. Practice Exercise

You inherit a realm with three integrations:

- Backend A exchanges user tokens to call API B within the same realm.
- A public SPA client relies on old downscoping behavior.
- A support tool uses legacy requests with a parameter selecting the subject.

Prepare:

1. A classification table showing which flow fits V2 internal-to-internal and which need a different path.
2. Conceptual requester, scope, and audience configuration for A-to-B.
3. Input/output token contract, including prohibited permissions.
4. Sample request with redacted credentials and explicit token type.
5. How to prove the test suite no longer hits the V1 fallback.
6. Scenarios for wrong audience, sensitive scope, under-privileged user, and expired token.
7. Lifecycle/revocation policy along with how to measure actual behavior.
8. A plan to remove legacy permissions and features once no dependencies remain.

A satisfactory answer must explain which mechanism handles the request, which client owns the scopes, how audiences are produced/filtered, and where final permissions are enforced. Those points determine the correctness of migrating from legacy mechanisms to the standard implementation.
