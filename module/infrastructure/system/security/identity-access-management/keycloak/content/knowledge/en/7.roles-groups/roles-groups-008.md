# Distinguishing a User Having a Role from a Client Being Permitted to Receive a Role

A user having a role in Keycloak does not mean every client that user logs into receives that role in its token. Conversely, a client configured to receive a role does not mean every user of that client automatically gets granted that role.

These are two different decisions: **the principal's permissions** and **the scope of permissions represented for a client**. Understanding this difference helps design minimal necessary tokens, explain cases where an assigned role does not appear in a token, and avoid granting broad permissions just to make one application work.

This lesson belongs to the **Roles and groups** chapter, within the scope of Keycloak as a centralized identity platform. The content applies across application types and protocols, independent of the application's language or security framework.

## 1. Two Questions That Must Be Answered Separately

### 1.1. Which Roles Does the User Have?

Keycloak determines a user's effective roles from relationships such as:

- Roles directly assigned to the account.
- Roles received through groups and parent groups.
- Component roles of relevant composite roles.
- Mappings maintained by default policies, federation sources, or provisioning systems.

For example, An has three roles on client `course-api`:

```text
course.read
course.edit
course.publish
```

This describes which roles An holds in the realm's authorization model. It does not yet describe what tokens for each application will contain.

### 1.2. Which Roles Is the Client Permitted to Receive?

A client can have the scope of roles included in its tokens restricted through **role scope mappings**, full-scope settings, and client scopes applied to a specific request.

Example:

```text
reader-web  → permitted to receive course.read
editor-web  → permitted to receive course.read and course.edit
```

If An logs into `reader-web`, the token can represent only the read capability. If An logs into `editor-web`, the token can represent both reading and editing. An's underlying permissions are not deleted merely because one token is issued with a narrower scope.

### 1.3. Being Permitted to Receive Is Not Being Granted the Role

Suppose Bình has only `course.read`, while `editor-web` is permitted to receive both `course.read` and `course.edit`.

Bình's token does not automatically get `course.edit` simply because the client is permitted to receive this role. Role scope mapping is a representation-scope limit, not a user role-assignment operation.

| Does user have role? | Does client allow role in token scope? | Result in standard role-mapper flow |
|---|---|---|
| Yes | Yes | Role can be emitted if mappers and token config match |
| Yes | No | Role is excluded from scope emitted for that client |
| No | Yes | Does not create extra roles for the user |
| No | No | No role to emit |

The table describes standard role-granting paths. Special or custom mappers can create claims directly; check them separately and do not assume every string bearing a role name in a token is produced by the same algorithm.

## 2. Distinguishing Four Frequently Mixed-Up Concepts

| Concept | Question it answers | Example |
|---|---|---|
| User role mapping | Who has which roles? | An is assigned `course.edit` |
| Role scope mapping | Which roles does a client or client scope allow into tokens? | `reader-web` allows only `course.read` |
| Client scope | Group of settings applicable to clients and requests | Scope containing mappers, role scope mappings, and related settings |
| Protocol mapper | How is data transformed into claims or attributes? | Places client roles into `resource_access` |

The word `scope` is used in many contexts. A string in the OAuth `scope` parameter is not automatically the name of a role, nor is it proof the user was granted the corresponding permission.

Example:

```text
scope=openid profile
```

This request does not mean the user has a role named `profile`. Similarly, a client requesting an optional scope named `course-publish` does not automatically grant the user the `course.publish` role.

## 3. A Set Model for Reasoning

You can use the following conceptual model for the standard role-emission path:

```text
U = effective roles of the user, with composites expanded
A = roles within the permitted scope of the client and applicable client scopes

Roles eligible for emission ≈ U ∩ A
```

The approximately-equal sign reminds us that actual tokens still depend on mappers, token type, claim representation, and active features. This is a model for reasoning, not the complete implementation code of every provider or mapper.

Example:

```text
U = {course.read, course.edit, course.publish}
A_reader = {course.read}
A_editor = {course.read, course.edit}

Token for reader-web: {course.read}
Token for editor-web: {course.read, course.edit}
```

Both tokens can represent the same user, yet are issued to two clients with different scopes. This supports the principle of least privilege: a content-reading app does not need to carry the logged-in user's publishing permissions.

```mermaid
flowchart LR
    D[Direct roles] --> U[User effective roles]
    G[Groups and inheritance] --> U
    C[Composites] --> U
    S[Client scope and applicable client scopes] --> F[Select eligible roles]
    U --> F
    F --> M[Protocol mappers]
    M --> T[Token or assertion]
    T --> A[Application verifies and enforces permissions]
```

No step in the diagram replaces permission checking at the application. Roles in a token are input data for decisions; they do not automatically govern every business action.

## 4. What Does Full Scope Allowed Do?

The `Full Scope Allowed` setting determines whether a client is restricted by the role scope mapping list in the usual manner.

### 4.1. When Enabled

The client can receive the user's broad role scope according to active role-emission mechanisms and mappers. It is not restricted solely to roles explicitly listed in a narrow allowlist.

However, enabling this setting does not mean:

- The user is granted extra roles they lack.
- Every claim always appears in every token type.
- Every API's audience is automatically added as needed.
- The application automatically has permission to call every resource.

A user holding many roles across many systems can produce tokens containing more information than a client needs. This increases information exposure and can create risk if downstream applications accept overly broad tokens or validate audience improperly.

### 4.2. When Disabled

You must explicitly configure which roles lie within the client's scope, including contributions from applicable client scopes. This is how you build a role allowlist for each usage purpose.

If disabled without adding appropriate mappings, a user may still hold a role in the realm while tokens lack the role the application expects. The fix is checking the required scope, not automatically turning full scope back on.

### 4.3. Do Not Use It as a Switch to Fix Every 403 Error

Suppose an API denies access because it is reading the wrong claim. Enabling `Full Scope Allowed` might alter the token and mask symptoms, but does not fix the permission-checking model.

Identify which layer the error belongs to:

```text
Does the user lack the role?
Has the client not included the role in scope?
Was the client scope not applied?
Is the mapper not emitting the claim?
Is the token being inspected an old token?
Is the API reading the wrong role or wrong audience?
```

Each cause requires a properly scoped fix.

## 5. How Do Client Scopes Contribute to Role Scope?

A client scope can contain protocol mappers and role scope mappings. When a scope is applied to a request, its configuration participates in token construction per Keycloak policy.

### 5.1. Default Client Scope

Default client scopes are applied to a client by default per configuration, without needing callers to list that scope name as an optional scope in every request.

Inspect the contents of default scopes. A shared scope whose roles are expanded or whose mappers are added can affect every client using it.

### 5.2. Optional Client Scope

Optional client scopes are applied when the client properly requests them and scope-usage conditions are met.

For example, `editor-web` has optional scope `course-publish`. When publishing functionality is needed, the request can include:

```text
scope=openid profile course-publish
```

This only requests applying the scope configuration. The user must still hold the appropriate role and all token-issuance conditions must still be met.

If the client does not have that optional scope attached, manually typing the scope name into the URL does not create new permissions. Similarly, an attached scope whose role conditions do not match the user should not be assumed to apply merely because it was requested.

### 5.3. Role Scope Mappings Can Also Restrict Who Uses a Client Scope

When a client scope has role scope mappings, Keycloak also evaluates the relationship between the user's effective roles and the scope's roles to determine whether the scope is allowed to apply. Therefore, check both questions:

1. Is this scope effective in the current user's request?
2. If yes, which roles become eligible for mappers to emit?

A scope without role scope mappings does not thereby become ineffective; it can still provide mappers or other settings. Conversely, adding a role scope mapping to a shared scope can alter whether the scope applies to users.

### 5.4. Dedicated Client Scope vs. Shared Configuration

Depending on the version, the UI may present client-specific settings inside a dedicated client scope or a corresponding scope/mapper section. Distinguish:

- Settings intended for only one client.
- Client scopes shared among multiple clients.
- Default scopes and optional scopes actually attached to that client.

Do not edit a shared scope just to solve one application's specific need if the change will make other applications' tokens broader than intended.

## 6. Realm Roles, Client Roles, and Composites

### 6.1. Role Scope Is Not Limited to the Client Logging In

Client `learning-web` may need to receive roles of resource client `course-api`. A client role of `course-api` is not restricted to appearing in tokens only when `course-api` itself initiates login.

This is the standard pattern when a frontend or application calls an API:

```text
Client initiating login: learning-web
Client representing API: course-api
Role to emit: course-api:course.read
```

Therefore, checking the exact role namespace is critical. A `read` role of client `report-api` is not the `read` role of `course-api`.

### 6.2. Composites Must Be Expanded When Assessing

Suppose composite role `course.author` contains:

```text
course.read
course.edit
```

If a user receives the composite, they can hold the component roles as effective roles. If a client's scope allows a composite, assess the impact of the components that the composite brings along, rather than looking only at the outermost name.

Example change:

```text
Before: course.author → course.read, course.edit
After:  course.author → course.read, course.edit, course.publish
```

Adding `course.publish` can increase effective permissions for many people and change roles appearing in tokens of clients allowing the relevant scope. Actual impact depends on real mappings, but this cannot be treated as a mere name change.

To keep token scope narrow, you can select specific functional roles for the client instead of including a broad composite whose members change frequently.

## 7. Mappers Determine How Roles Are Represented

Even when a role is eligible, mappers still need to emit data in a format the application understands.

### 7.1. OIDC Examples

With appropriate configuration, a token for `reader-web` might contain:

```json
{
  "iss": "https://sso.example.com/realms/learning",
  "sub": "opaque-user-subject",
  "azp": "reader-web",
  "aud": "course-api",
  "scope": "openid profile",
  "resource_access": {
    "course-api": {
      "roles": ["course.read"]
    }
  }
}
```

A token for the same user via `editor-web` might contain:

```json
{
  "iss": "https://sso.example.com/realms/learning",
  "sub": "opaque-user-subject",
  "azp": "editor-web",
  "aud": "course-api",
  "scope": "openid profile",
  "resource_access": {
    "course-api": {
      "roles": ["course.read", "course.edit"]
    }
  }
}
```

Both JSON snippets illustrate only the relevant claims; they are not complete JWTs. Actual values and whether certain claims are strings or arrays depend on the issued token.

Roles are not necessarily listed under the `scope` claim. The `scope` claim and role claims are two different representation mechanisms.

### 7.2. Realm Roles and Client Roles Typically Reside in Different Locations

In common OIDC mapper configurations:

```text
realm_access.roles
resource_access.<client-id>.roles
```

An application looking for `course.edit` in `realm_access.roles` may reject a request even though the role sits properly in `resource_access.course-api.roles`.

If a system uses mappers that rename claims or alter data structure, applications must rely on that system's token contract. Do not assume an example's structure is always every realm's structure.

### 7.3. Special Mappers Must Be Reviewed Separately

Hardcoded or custom mappers can generate roles/claims under different rules. A mapper reading a user attribute and emitting it as a permission also creates a distinct trust boundary.

For example, if users can edit their own `accessLevel` attribute while a mapper turns that value into an admin role, a standard role allowlist may fail to protect the model as the designer expects. Control data sources and all claim-generation paths.

### 7.4. With SAML

Roles can be mapped into attributes in assertions per SAML mapper configuration. The concepts of effective permissions, permitted scope, and data representation still must be separated, but do not apply OIDC claim shapes verbatim to a SAML Service Provider.

The Service Provider must verify the assertion and read the exact agreed attribute. Holding a role in Keycloak does not automatically make a SAML application receive or use that role.

## 8. Role, Audience, and Initiating Client Are Three Distinct Pieces of Information

In the OIDC example:

```text
azp = reader-web
  → client associated with requesting the token in the issuance context

aud = course-api
  → resource intended to consume the token

resource_access.course-api.roles = [course.read]
  → role represented within the course-api scope
```

Applications should not simply search for the string `course.read` and accept the token. The API must verify signature, issuer, expiration, audience, and applicable conditions before trusting claims.

A `course-api` role appearing in a token is not a reason to skip checking `aud`. Conversely, having `course-api` in `aud` does not automatically grant the `course.edit` role to the user.

Keycloak can use mappers to determine or add audience, including deriving audience from roles in some configurations. However, audience is a setting that must be checked explicitly, not something guaranteed merely by creating a role or role scope mapping.

An API that ignores audience can accept tokens issued in a different context and undermine the goal of restricting permissions per client.

## 9. Complete Design Example

### 9.1. Requirements

A training platform has:

- `reader-web`: reads courses.
- `editor-web`: reads and authors content.
- `publisher-web`: supports the publishing workflow.
- `course-api`: API checking permissions on courses.

Roles of `course-api`:

```text
course.read
course.edit
course.publish
```

Users:

```text
An:   course.read, course.edit, course.publish
Bình: course.read, course.edit
Chi:  course.read
```

### 9.2. Desired Client Scopes

| Client | Roles permitted to receive in this model |
|---|---|
| `reader-web` | `course.read` |
| `editor-web` | `course.read`, `course.edit` |
| `publisher-web` | `course.read`, `course.publish` |

Narrow scope settings must be paired with appropriate mappers and audience for `course-api`.

### 9.3. Expected Results

| User | `reader-web` | `editor-web` | `publisher-web` |
|---|---|---|---|
| An | read | read, edit | read, publish |
| Bình | read | read, edit | read |
| Chi | read | read | read |

The table abbreviates role names for easier comparison. It assumes all clients can be accessed by the users under login policy and mappers behave as designed.

The `publisher-web` client being permitted to receive publishing roles does not mean Bình and Chi are allowed to publish. The UI might let them log in and display a lack-of-permission state; if the product wants to block entry into the client from the start, a separate client access policy is required. Role scope mappings are not by themselves an allowlist of users permitted to log in.

### 9.4. Resource-Side Constraints

Even though An has `course.edit`, the API still must verify which specific courses An may edit. Roles do not by themselves fully represent tenants, ownership, document status, or approval requirements.

A token with the right role scope can still be misused if the API checks only roles and skips resource-level permissions.

## 10. Verifiable Configuration Sequence

### Step 1: Define the Authorization Contract

List which roles have meaning for each API, which clients need to carry which roles, and where applications will read claims. Separately define audience and resource conditions.

### Step 2: Assign Roles to Users Per Policy

Use appropriate direct mappings, groups, or composites. Check effective permissions before dealing with token scopes. If the user lacks a role, editing a client's role scope mappings will not resolve the missing base permission.

### Step 3: Restrict Client Scope

In the client's scope configuration, disable `Full Scope Allowed` when the design requires an explicit allowlist and add the required roles. Inspect roles coming from both dedicated scopes and shared client scopes.

Menu names may change across versions. What matters is finding the exact place to configure role scope mappings, without confusing it with user role mappings or role definitions.

### Step 4: Inspect Default and Optional Client Scopes

Confirm which scopes are attached, which apply by default, and which must be requested. If a scope has role conditions, verify whether the test account can use that scope.

### Step 5: Inspect Mappers and Token Types

Confirm mappers emit roles into the access token or assertion that the resource actually uses. Do not inspect an ID token and conclude the access token has the same data.

If an API needs an access token, do not substitute an ID token merely because the ID token happens to have the roles visible to the frontend.

### Step 6: Evaluate and Issue Real Tokens

Use the client scope/token evaluation feature if provided by your version to preview expected configuration. Then run an actual login or token-issuance flow with the right client, right user, and right scope set.

Evaluation tools help explain configuration, but do not replace end-to-end testing of application behavior. Real requests may use different scopes, sessions, or flows than selections in the evaluation screen.

### Step 7: Verify at the API

Test an allowed operation and a denied operation. If every operation succeeds, you do not yet have sufficient evidence that the role-restriction model is working.

## 11. Diagnosing "User Has Role but Token Does Not"

Follow the order from permission source to enforcement point:

1. **Right realm and account?** The same email can appear in multiple realms.
2. **Right role and namespace?** `admin` of two clients are two different roles.
3. **Is the role effective?** Check direct mappings, parent groups, composites, and sync sources.
4. **Which client is requesting the token?** Do not look only at the target API while ignoring the initiating client.
5. **What is the state of Full Scope Allowed and role scope mappings?** Check the scope actually in effect.
6. **Is the client scope attached, requested, and permitted to apply?** Distinguish default and optional.
7. **Does the mapper emit into the token type being inspected?** Check the actual access token or assertion.
8. **Are you inspecting an old token?** Signed tokens do not change when configuration is edited.
9. **Is the application reading the right claim?** Check path, namespace, and how role lists are handled.
10. **Is the error truly a missing role?** Audience, signature, issuer, expiration, or resource permissions can all cause denials.

Do not send production tokens to external decoding websites for diagnosis. Inspect claims using internal tools or test environments, keeping tokens and personal data within controlled boundaries.

## 12. Why Do Unwanted Roles Appear?

If a token is broader than expected, check:

- The client still has `Full Scope Allowed` enabled.
- A shared default client scope has broad role scope mappings or mappers.
- A sensitive optional scope was requested in the flow under test.
- A composite was expanded since the last configuration review.
- The user receives the role through another group or parent group.
- A hardcoded or custom mapper emits claims outside standard role paths.
- The tester is inspecting a token from a different client.
- The application merges permissions from a separate source outside Keycloak.

Do not remove a user's original role merely to narrow one client's token if that role remains valid for another client. Fix the client's representation scope or token contract instead.

## 13. Scope Changes Do Not Rewrite Old Tokens

Example:

```text
11:00  An receives a token containing course.read and course.edit
11:01  Administrator removes course.edit from reader-web's scope
11:02  An still holds the token issued at 11:00
```

The old token does not automatically lose the `course.edit` claim. Access validity still depends on token lifetime, state checks, and the resource's revocation mechanisms.

When changing scopes to reduce permissions, plan for both new tokens and handling old tokens if the requirement is urgent. Do not assume clicking save immediately revokes all permissions stored in JWTs across devices.

Similarly, adding a role to a scope does not make old tokens acquire the new role. During testing, check issuance timestamps and ensure you use a token issued after the change.

## 14. Machine-to-Machine Cases

With client credentials, distinguish:

- Roles assigned to the client's service account.
- The role scope the client is permitted to receive.
- Mappers and audience of the issued token.

A client having valid credentials does not automatically grant all roles in the realm. In standard token-issuance paths, the service account must have appropriate roles and the client's scope must permit representing those roles.

Do not use a realm administrator's roles as a template and copy all of them onto a service account merely to stop an API from reporting missing permissions. Identify the machine permissions needed and restrict both mappings and token scope.

A service account is also not proof that an end user approved an operation. If the system needs to distinguish machine-initiated actions from human-initiated actions, the token contract and auditing must reflect that context accurately.

## 15. Reviewing and Testing Before Operations

A useful test matrix includes both users with and without roles, combined with clients with and without corresponding scopes.

| Case | Outcome to confirm |
|---|---|
| User has role, client allows role, right mapper | Token has role in the right claim |
| User has role, client excludes role from scope | Token does not emit that role via standard mapper |
| User lacks role, client allows role | Does not automatically create permissions for user |
| Optional scope not requested | Not applied as a requested optional scope |
| Optional scope requested but not attached to client | No permissions arise merely from scope name |
| Client scope has unmet role condition | Do not assume scope still applies |
| Composite changes | Detect affected permission and token-scope changes |
| Mapper changes claim location | Application handles per contract or explicitly rejects |
| Token has role yet wrong audience | API rejects token |
| Scope narrowed while old token remains | Behavior matches lifetime and revocation policy |
| Service account lacks role | Client credentials do not automatically grant missing permissions |
| Two tenants share functional roles | API still protects data scope per tenant |

During periodic reviews, inspect both users' effective permissions and clients' token scopes. Checking only one side can miss either a client receiving too much information or a user retaining permissions through another grant path.

"User has role" answers the question of the identity's permissions. "Client is permitted to receive role" answers which permissions are carried in a specific usage context. A token becomes a trustworthy basis for access only when the resource verifies the token properly and proceeds to check permissions on the data the request acts upon.