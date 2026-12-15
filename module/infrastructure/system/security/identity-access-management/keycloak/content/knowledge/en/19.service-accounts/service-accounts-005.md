# Token Audience for Target Services

A service account obtaining an access token from Keycloak does not mean that token is permitted for every API that trusts the realm. The signature proves the issuer and integrity; the audience specifies which recipient the token was issued for. The API must verify both before evaluating operation permissions.

In a multi-service architecture, explicit audience design prevents a token intended for service A from being used at service B. This is part of the security contract between Keycloak, the token requester, and the target API, independent of the API's implementation language.

## 1. From "Who Requests the Token?" to "Who Is the Token For?"

Suppose a machine job needs to read inventory data:

```text
Token requester: inventory-sync-worker
Issuer:          Keycloak realm automation
Token recipient: inventory-api
Required role:   stock-read
```

Intended flow:

```mermaid
sequenceDiagram
    participant W as inventory-sync-worker
    participant K as Keycloak
    participant A as inventory-api
    W->>K: client_credentials per allowed configuration
    K-->>W: Token with aud=inventory-api
    W->>A: Bearer token
    A->>A: Check issuer, signature, timestamps, and audience
    A->>A: Check stock-read permission
    A-->>W: Permitted data
```

The worker's client and the API's audience identity are not the same concept. The worker proves its identity to obtain the token; the API confirms the token was issued for it.

## 2. Distinguishing aud, azp, sub, scope, and Role

| Field/Concept | Question Answered | Example | Does Not Substitute For |
|---|---|---|---|
| `iss` | Who issued the token? | Realm `automation` | Audience or business permissions |
| `aud` | Which recipient is the token for? | `inventory-api` | Caller identity or roles |
| `azp`, if present per token contract | Which client is recognized in the token issuance context? | `inventory-sync-worker` | API audience |
| `sub` | Which principal does the token represent? | Service account identifier | Client ID or list of permitted APIs |
| `scope` | Scopes granted under the OAuth contract | `inventory-read` | Automatically creating roles or audience |
| Role | What permissions does the principal hold under the permission model? | `inventory-api:stock-read` | Checking whether the token is meant for this API |

In the Client Credentials Flow, the subject is typically the service account bound to the client. Do not treat `sub` as a logged-in employee.

A common error is an API seeing:

```json
{
  "azp": "inventory-sync-worker"
}
```

and concluding the token works for the inventory API. That field helps identify the client per contract, but does not prove the token is meant for the API. `aud` must be checked separately.

If the API wants to allow only specific clients to call it, that is an additional caller policy enforced after the token has been fully verified. It does not replace audience.

## 3. Audience Does Not Have to Be a URL

Audience is an identifier agreed upon by both sides. In Keycloak, the Client ID representing the API can commonly be used:

```text
inventory-api
```

Another design might use a URI identifier per contract:

```text
https://api.example.org/inventory
```

There is no general requirement that the audience must be the URL of the HTTP endpoint being called or a reachable URL. What matters is stability, scope, and agreement between issuer and verifier.

Avoid overly generic values like `api` across all services if they need distinct token acceptance boundaries. Conversely, there is no need to create an audience per resource URL if resources belong to the same API boundary and security contract.

Compare audience by exact value. Do not strip trailing slashes, alter casing, or perform substring matching to make configuration "fit more easily". If multiple aliases must be supported, declare each accepted value explicitly.

## 4. Why a Valid Signature Is Not Enough

Suppose two APIs both verify tokens issued by the `automation` realm:

```text
catalog-api
billing-api
```

A token intended only for `catalog-api` can carry a valid Keycloak signature. If `billing-api` checks only the signature and skips audience, it may accept a token never issued for it.

Example token not intended for billing:

```json
{
  "iss": "https://sso.example.org/realms/automation",
  "aud": "catalog-api",
  "azp": "catalog-indexer",
  "sub": "service-account-subject",
  "exp": 1796000000
}
```

Even with a valid signature, `billing-api` must reject the token under its audience contract. Do not proceed to evaluate roles and accept it merely because a similar-looking permission name is found.

Audience reduces the risk of tokens being used against the wrong service; roles and resource policies further constrain operations within the right service.

## 5. Ways to Include Audience in Tokens in Keycloak

There are two commonly designed explicit approaches: an explicit audience mapper and a role-based audience resolution mapper.

### 5.1. Explicit Audience Mapper

A protocol mapper can add a chosen audience to the access token. Common fields include:

- **Included Client Audience:** select the client representing the API.
- **Included Custom Audience:** use a custom audience value per contract.
- Option to add to the **access token**.

Label names or locations may vary by version. Confirm the mapper belongs to the correct client or client scope of the token requester and actually applies to the access token used by the workload.

Example logic:

```text
Client scope: inventory-api-access
Mapper type: Audience
Included Client Audience: inventory-api
Add to access token: yes
```

This client scope is then assigned to `inventory-sync-worker` in the appropriate default or optional mode.

If using a custom audience, the API must verify that exact custom string. Do not expect a custom value to automatically create a corresponding client, role, or API policy.

### 5.2. Role-Based Audience Resolve

Keycloak has a mapper commonly called **Audience Resolve**. This mechanism can place client audiences into the token based on effective client roles processed during token issuance.

For example, if the service account has a role on `inventory-api`, and the mapper/scope configuration causes that role to be processed, the API's audience can be added through this mechanism.

Do not turn that example into a rule that "assigning a role somewhere automatically gives every token the right audience". The outcome still depends on:

- Whether the mapper is attached and active in the effective configuration.
- Which roles of the service account are effective.
- Role scope mappings/client scopes and related settings.
- Which client owns the role, rather than merely a realm role that identifies no target API.

If defaults have been modified or the relevant client scope removed, tokens may differ from expectations. Always inspect the actual token after configuring.

### 5.3. Which Approach to Choose?

| Approach | Advantage | What Must Be Managed |
|---|---|---|
| Explicit audience | Target contract is easy to see and decoupled from role renames | Assign mapper/client scope to the right scope; avoid adding it to unneeded clients |
| Audience Resolve | Ties audience to the designed client role model | Understand effective roles, mappers, and changes that can expand/shrink audience |

Multiple mappers can add audiences simultaneously. Therefore, inspect the entire `aud` set, not just whether one expected value appears.

## 6. Assigning Mappers via Default or Optional Client Scopes

### 6.1. Default Client Scope

If `inventory-sync-worker` serves only `inventory-api`, the client scope containing the audience can be attached as a default scope for that client.

When requesting a token, the workload does not need to send an optional scope name to trigger this mapper. However, do not attach that audience scope as default for every client in the realm just for configuration convenience.

### 6.2. Optional Client Scope

If a workload has multiple approved needs, separate optional client scopes can be designed:

```text
inventory-api-access → aud includes inventory-api
reporting-api-access → aud includes reporting-api
```

An illustrative request:

```http
POST /realms/automation/protocol/openid-connect/token HTTP/1.1
Host: sso.example.org
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&client_id=inventory-sync-worker&client_secret=<credential>&scope=inventory-api-access
```

Fields must be form-encoded and sent using a supported client authentication method. The example shows structure only and contains no usable credentials.

A client scope name does not automatically become an audience just because it appears in the `scope` parameter. The mapper and permitted configuration produce the intended audience.

Nor does an optional scope allow a client to arbitrarily obtain any permission: it must be assigned/permitted in configuration, and business roles must still be granted per policy.

### 6.3. Do Not Assume an Audience Parameter at the Token Endpoint

Do not assume that appending:

```text
audience=inventory-api
```

to any `client_credentials` request will automatically alter `aud`. Parameters and capabilities related to resources/audiences depend on the grant, features, and deployed version.

For the model in this lesson, configure mappers/client scopes explicitly and verify the token. If using a different target-selection feature, base it on actually supported capabilities and the corresponding token issuance policy.

## 7. Both Audience and Role Must Be Correct

Consider four scenarios:

| Audience | Role Needed for Operation | Desired Result |
|---|---|---|
| Right API | Present | May be allowed after other checks pass |
| Right API | Absent | Authentication may succeed, operation denied for insufficient permission |
| Wrong API | Has role string resembling required permission | Reject token per audience check |
| Wrong API | Absent | Reject |

Adding an audience is not granting a role. Assigning a role also does not replace checking the audience.

Example of a token intended for the inventory API but lacking write permission:

```json
{
  "aud": "inventory-api",
  "resource_access": {
    "inventory-api": {
      "roles": ["stock-read"]
    }
  }
}
```

The API may allow reading inventory, but must reject quantity adjustments if another role is required. Do not treat `aud=inventory-api` as a permission to "access all inventory endpoints".

## 8. Tokens with Multiple Audiences

A JWT can represent `aud` as a string or an array:

```json
{
  "aud": ["inventory-api", "reporting-api"]
}
```

A verification library should handle both forms properly per JWT contract and API configuration. Do not compare raw payloads with a check that only works when `aud` is a string.

Typical policy is for the API to confirm its own audience identifier belongs to the issued audience set, along with all other conditions. If the API has a stricter policy on allowed recipient sets, configure that policy explicitly.

### Multiple Audiences Widen Usage Scope

A token with two audiences is not "safer because it has more conditions". It is issued so it can be accepted by multiple recipients under the contract.

If the token is exposed, the range of services where the token can be used must also be considered broader. Therefore:

- Add only the audiences the workload genuinely needs.
- Avoid putting all system APIs into every token by default.
- Consider separate purpose-built tokens when clearer boundaries are needed.

A role-based mapper can add multiple audiences if the service account holds roles on multiple clients. This is why both effective roles and the audience set must be reviewed after permission changes.

## 9. Verification Configuration at the API

A minimum contract might look like:

```text
API: inventory-api
Allowed issuer:
  https://sso.example.org/realms/automation
Expected audience:
  inventory-api
Checks:
  signature or trusted token check mechanism
  issuer
  expiration and related time conditions
  audience
  permissions per operation
```

If the API uses JWTs, decoding the payload is not verifying the token. The API needs to select the issuer's trusted keys via an appropriate mechanism and enforce mandatory checks.

If the API uses introspection or tokens with a different representation, the audience check requirement must still remain in the authentication/authorization contract, using the data and mechanism employed by the deployment. Do not use a change in verification method as an excuse to drop recipient checks.

A logical representation:

```text
If token is not verified → reject.
If issuer is not allowed → reject.
If time validity fails → reject.
If API's audience is not granted → reject.
If operation permission is missing → reject.
If all conditions match → process resource per policy.
```

This is a responsibility model, not instructions for writing a custom JWT library. Configure a maintained library/verifier to enforce that contract.

### Multiple Realms or Tenants

The same `inventory-api` string appearing in a token from another realm does not make the token acceptable. The API must bind the exact issuer–audience pair and tenant policy.

Do not use audience alone to infer the issuing source or a tenant's data access rights.

## 10. Downstream Calls Must Not Rewrite Token Targets

Suppose:

```text
Worker → inventory-api → reporting-api
```

If the initial token has only `aud=inventory-api`, `reporting-api` must not accept it merely because inventory forwarded the request.

Several design directions should be evaluated separately:

1. Inventory uses its own service identity to request a token meant for reporting. In that case, reporting receives inventory's service identity, not automatically treating it as the original worker/user identity.
2. The initial token includes multiple audiences if truly designed and approved for those recipients.
3. Use a delegation/token exchange mechanism supported by the system and configured per policy, if preserving appropriate context is required.

Do not edit the `aud` field inside a JWT and forward it. Altering the payload breaks the signature and is not a way to obtain a new token grant.

Nor should reporting be asked to skip audience checks so that a token meant for inventory can pass through.

## 11. Managing Token Caches by Target

If a workload requests different tokens for different APIs, the token cache must reflect that distinction.

Example:

```text
Cache key for inventory token:
  issuer + client + configuration/scope producing token for inventory

Cache key for reporting token:
  issuer + client + configuration/scope producing token for reporting
```

Do not keep only one "current token" variable for all targets if token requests have different scopes. An unexpired token with the wrong audience must still be rejected by the API.

When audience or role configuration changes, a new token must be requested to observe the result. Already-issued JWTs do not have their payloads rewritten. Removing an audience from a mapper primarily affects tokens issued after the change; old tokens must be handled according to system lifetimes and revocation mechanisms.

## 12. Configuration and Verification Procedure

### Step 1: Define the API Contract

Document the issuer, exact audience, and required permissions for each operation. Choose a stable API identifier rather than grabbing an arbitrary URL used in a test environment.

### Step 2: Check the Workload Client

The client must be permitted to use a service account and client authentication per configuration. Assign the right roles to the service account if the API uses roles.

### Step 3: Select the Audience Mechanism

Use an explicit mapper or Audience Resolve per the designed model. Check other mappers that might broaden the audience set beyond expectations.

### Step 4: Limit Client Scope Exposure

Assign default or optional client scopes strictly to workloads that need them. Do not broaden realm-wide defaults to fix an individual client.

### Step 5: Obtain a New Token and Inspect

Inspect `iss`, `aud`, `azp` when present, subject, and permissions. Do not print real tokens into shared logs. Decoded payloads are diagnostic data only; the API still needs cryptographic and contract verification.

### Step 6: Test Both Allowed and Denied Cases

The target API must accept appropriate tokens, reject wrong-audience tokens, and continue rejecting operations lacking permissions. This is evidence that the audience boundary is enforced.

## 13. Verification Matrix

The table below is a test plan, not executed test results:

| Case | Expectation at inventory-api |
|---|---|
| Correct issuer, valid signature, aud includes inventory-api, sufficient roles | Allow corresponding operation |
| Valid signature, but aud contains only reporting-api | Reject token |
| Aud includes inventory-api, but invalid signature | Reject |
| Correct aud, but token expired | Reject |
| Correct aud, but missing stock-read | Reject read operation per policy |
| Aud is an array containing inventory-api | Handle array form and related policies properly |
| Aud is inventory-api-extra | Must not match merely for containing the substring inventory-api |
| Different realm/issuer using the same audience name | Must not be accepted if outside the trust contract |
| Optional scope not permitted for client | Cannot self-grant unconfigured audience/permissions |
| Change mapper and reuse old token | Do not expect old payload to change automatically |
| Workload holds roles on multiple APIs | `aud` set is no broader than the approved model |
| API A forwards token intended only for A to API B | B rejects if lacking matching audience and contract |

Test from the actual API side. Seeing the right `aud` in a token decoder tool does not prove the API verifier has audience checking enabled.

## 14. Diagnosing Audience Errors

| Symptom | Priority Check |
|---|---|
| Token lacks expected audience | Audience mapper, effective client scopes, new vs. old token |
| Role assigned yet audience still missing | Is Audience Resolve active, are roles/scopes effective? |
| Audience present yet API reports mismatch | Exact value, string/array form, and API configuration |
| Correct role yet API still rejects | Audience, issuer, timestamps, and signature before permissions |
| One request succeeds, another has wrong audience | Does token cache distinguish target/scope? |
| Token has too many audiences | Overlapping mappers, default scopes, and client roles across APIs |
| Sent audience in form yet token unchanged | Is that parameter supported by the grant/feature in use? |
| Token from another realm accepted by API | Check issuer–audience binding and trust configuration |

Do not fix errors by skipping audience or allowing all audiences. Make issuer and verifier enforce one clear target contract together.

Audience answers the question "which service is this token for?". It must be issued with the proper scope at Keycloak, verified accurately at the API, and managed separately from client identity, roles, and token lifecycle. For service accounts, it is a necessary boundary ensuring machine identities can use tokens only for their granted purpose.
