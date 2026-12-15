# How client scopes differ from roles and resource scopes

In Keycloak, the word `scope` appears in many places, but it does not always carry the same meaning. A **client scope** is a configuration unit used for issuing data and limiting scope for a client. A **role** represents a role granted to an identity. A **resource scope** describes a capability or action in a resource-based authorization model.

Confusing these three concepts easily leads to mistakes such as creating a client scope named `admin` and assuming users now have administrative privileges, requesting `scope=edit` and assuming an API must allow editing every resource, or assigning a role without verifying whether that role is actually issued and used by the application.

This lesson opens the **Scopes and mappers** chapter, building a conceptual model to configure and inspect tokens in Keycloak. The content applies to a centralized identity platform and many types of applications, independent of programming language or security framework.

## 1. Four terms to distinguish

Beyond the three main concepts, the OAuth `scope` parameter must be separated out because that is where integrators usually encounter the word first.

| Concept | Primary question | Example |
|---|---|---|
| Client scope in Keycloak | Which group of configurations is applied to a client/request? | `profile`, `learning-context` |
| Role | Which role or capability is granted to the identity? | `course-api:course.edit` |
| Resource scope | Which action or capability is being evaluated on the resource? | `view`, `edit`, `publish` |
| OAuth/OIDC scope in the protocol | Which scope is the client requesting per the protocol contract? | `scope=openid profile learning-context` |

These concepts can be connected through configuration and policies, but they are not automatically equivalent merely because they share the same name string.

For example, the following three objects can coexist:

```text
Client scope: editor-context
Client role: course.edit
Resource scope: edit
```

The relationship between them must be explicitly designed. There is no universal rule that the `editor-context` client scope automatically assigns the `course.edit` role, or that the `course.edit` role automatically grants the `edit` scope on every course.

## 2. A client scope is a group of configurations

Client scopes allow reusing configurations related to data issued to a client. Important components usually include:

- **Protocol mapper:** how data is retrieved and represented as a claim or attribute.
- **Role scope mapping:** which roles are allowed to participate in the issuance scope according to the corresponding mechanism.
- **Settings for display, consent, or how the scope appears in tokens**, depending on the protocol and version.

A single client scope can be attached to multiple clients. When a shared scope is modified, tokens of multiple applications may change accordingly.

### 2.1. Example of a scope providing profile data

The `learning-context` client scope has a mapper that puts the user's preferred language into a claim:

```text
Source: preferred_language attribute
Target claim: preferred_language
Data type: string
Token receiving the claim: per mapper configuration
```

When the scope is applied and matching data exists, the token may contain:

```json
{
  "preferred_language": "vi"
}
```

This does not grant permission to view or edit courses. It only adds information according to the token contract.

### 2.2. Having a client scope does not mean every claim is always issued

A mapper may issue only to the access token, ID token, or UserInfo depending on supported settings. The source attribute may also have no value.

Therefore:

```text
Applied scope
≠ every claim exists
≠ every token type has the same claims
≠ data in the claim is verified in every business sense
```

You must inspect the data source, data type, applicability conditions, and where the mapper emits the data.

## 3. Default client scopes and optional client scopes

### 3.1. Default client scope

A default client scope is applied to the client by default per its configuration, subject to the associated usage conditions. The client does not need to request it as an optional scope on every login.

For example, a client can be attached to a scope providing basic profile information and a scope containing role mappers.

Distinguish between scopes attached by default to a specific client and realm-level default configurations used when registering a client. Do not infer that a change to the default policy always updates every existing client in the intended way; always read back the actual state.

### 3.2. Optional client scope

An optional client scope is applied when requested appropriately and when system conditions are met.

For example:

```text
scope=openid profile learning-context
```

The client is requesting OIDC mode and the named scopes per the system's contract. If `learning-context` is an optional scope attached to the client, its configuration can participate in this token issuance.

Simply adding a scope name to the URL does not grant permission to use a scope not assigned to the client. If the scope has role conditions, verify whether the user meets the conditions for the scope to be applied.

### 3.3. A client scope name does not necessarily appear in the scope claim

Configuration can control whether a client scope is included in the `scope` claim. A scope can still participate in providing mappers even if its name does not appear in the `scope` string as an inspector might expect.

Conversely, seeing a name in the `scope` claim does not show all applied mappers, role mappings, or resource policies. This claim must be interpreted according to the system's actual contract.

## 4. A role is a permission-granting relationship for an identity

Roles answer the question of what role or capability an identity holds in the authorization model.

Keycloak can manage:

- Realm roles, such as `employee`.
- Client roles, such as `course-api:course.edit`.
- Composite roles containing member roles.

Users receive roles directly or through groups and inheritance relationships. Service accounts also have a set of roles for machine identities per configuration.

### 4.1. A role is not a profile data requirement

Assigning the `course.edit` role does not necessarily put an email, phone number, or organization details into the token. Those data fields are determined by mappers, scopes, and profile sources.

### 4.2. A client scope does not automatically assign a role

If An does not have `course.edit`, allowing `editor-web` to receive that role does not automatically make An an editor.

You can reason in two layers:

```text
Underlying permissions:
Which roles does An have?

Issuance scope:
In this client context, which roles are eligible to be included in the token?
```

Role scope mapping configuration primarily participates in the second layer. Assigning a role to a user/group directly creates the role-granting relationship in the standard model.

### 4.3. Roles in a token must be used properly by the application

A common OIDC structure when mappers are configured accordingly:

```json
{
  "resource_access": {
    "course-api": {
      "roles": ["course.read", "course.edit"]
    }
  }
}
```

The API must verify the token, read the correct namespace, and check resource conditions. Having roles in the payload alone does not enforce endpoint protection.

Hardcoded or custom mappers can generate claims using different rules. Therefore, review the entire claim generation path instead of assuming every string in an array named `roles` comes from the same role assignment relationship.

## 5. Role scope mapping is a bounded bridge

The name `role scope mapping` can easily lead readers to think it is a new kind of role. In reality, it is a configuration concerning the scope of roles that a client or client scope is allowed to use during token issuance.

Conceptual model for the standard role path:

```text
U = effective roles of the user, including composites
A = roles within the scope of the client and applied client scopes

Eligible roles for the mapper to emit ≈ U ∩ A
```

The actual token also depends on mappers, token type, and other settings. With `Full Scope Allowed`, how role allowlisting is bounded also differs from when this feature is turned off.

For example:

```text
An has: course.read, course.edit, course.publish
reader-web is allowed to receive: course.read

The token for reader-web may carry only course.read
```

An still holds the publish role in the identity model, but the reader application does not need to carry that permission along.

### 5.1. A client scope's role mapping also affects applicability conditions

When a client scope has role scope mappings, you must check the relationship between the user's effective roles and the scope's roles to determine whether the scope is allowed to apply.

Thus, there are two separate questions:

1. Does this client scope apply to the current user's request?
2. If so, which mappers and role scope does it contribute?

Adding a role mapping to a shared scope can change the conditions for using the scope itself, not just the token contents.

### 5.2. Full Scope Allowed does not grant new roles

Enabling `Full Scope Allowed` can allow a client to receive a broader scope of the user's roles according to the corresponding mappers and configuration. It does not create roles that the user has not been granted.

Do not use this toggle as a default fix for every missing claim or `403` error. Determine whether the issue lies in underlying roles, scopes, mappers, or application checks.

## 6. Resource scopes describe capabilities on a resource

In a resource authorization model, a resource is a protected object, and a scope describes a capability associated with that object.

For example:

```text
Resource: course course-417
Scopes: view, edit, publish
```

In Keycloak Authorization Services, a resource server can define resources, scopes, policies, and permissions per configuration. A resource scope is not just an arbitrary label in a login request.

### 6.1. A scope alone does not state who is allowed

Creating the `edit` scope only defines the capability to be evaluated. Associated policies and permissions are needed to decide who can do what in a specific context.

Decision example:

```text
Allow edit on course-417 if:
- the identity has the course.edit role;
- belongs to an organization with rights to the course;
- the course is in an editable state;
- additional policy conditions are satisfied.
```

A role is one input that can be used in a policy. A resource scope is the action being requested. The allow decision is the result of evaluating them together with context.

### 6.2. Permission on one resource does not automatically extend to all resources

A permission for the `edit` scope on `course-417` does not mean editing `course-999` is allowed. The application must check the exact resource identifier, not merely search for an `edit` string anywhere in the token.

Similarly, having the `course.edit` role may only be a necessary condition. Tenant boundaries, ownership, and state constraints must still be enforced at the decision point.

### 6.3. Example of permissions in a token

In a properly configured Authorization Services flow, a token may contain a permissions section such as:

```json
{
  "authorization": {
    "permissions": [
      {
        "rsid": "resource-id-for-course-417",
        "rsname": "course-417",
        "scopes": ["view", "edit"]
      }
    ]
  }
}
```

This is an illustrative claim snippet, not a complete token. Not every Keycloak access token has this structure; it depends on the deployed authorization flow and configuration.

The API must verify the token and match the exact resource/scope per contract. Do not skip audience or resource identifier checks just because a `permissions` array is present.

## 7. An OAuth scope is a protocol request whose meaning is determined by contract

In an OIDC authorization request:

```text
scope=openid profile email
```

`openid` places the request into an OIDC context. Scopes such as `profile` or `email` relate to information groups per the OIDC contract and configured mappers. They are not business roles like `course.edit`.

An OAuth system can also design an API scope named `courses.read`. However, that scope name must be tied to a clear policy and enforcement mechanism. There is no universal transformation:

```text
Requesting courses.read
→ automatically having the courses.read role
→ automatically allowed to read all courses
```

### 7.1. The same name does not mean the same object

Suppose a system simultaneously has:

```text
Client scope: edit
Client role: edit
Resource scope: edit
```

The three objects can have different identifiers, owners, and behaviors. A change to the client scope does not automatically modify the resource scope definition or the user's role mappings.

Prefer semantically clear names and documentation indicating the object type:

```text
Client scope: course-api-context
Client role: course-api:course.edit
Resource scope: edit
```

It is not strictly mandatory to use different names in every system, but when names overlap, the actual relationship must be explained clearly.

### 7.2. Requesting a scope does not prove entitlement

A client can send a scope name in a request. Keycloak and the resource must decide whether that request is valid, applicable, and authorized.

If an API relies on the `scope` claim for authorization, the organization must ensure the scope-granting process checks the right conditions and that a client cannot obtain a sensitive scope simply because it is attached by default for everyone.

## 8. End-to-end example: course authoring

### 8.1. The objects

```text
Login client: editor-web
Resource server: course-api

User An:
  role course-api:course.edit

Client scopes:
  profile
  learning-context
  course-api-access

Resource:
  course-417
  scopes: view, edit
```

`learning-context` has mappers for language or organization details per profile policy. `course-api-access` can contribute the required role scope and mappers/audience per design. The `course.edit` role is assigned to An through an editors group.

### 8.2. When An logs in

1. `editor-web` initiates the OIDC request.
2. Keycloak authenticates An.
3. Keycloak determines which client scopes apply to the request.
4. Mappers emit allowed claims into the appropriate token types.
5. Roles are selected based on effective permissions and configured scope.
6. The application receives the token, verifies it, and establishes appropriate state.

At this point, it cannot yet be concluded that An is allowed to edit every course.

### 8.3. When An requests to edit course-417

The API or deployed authorization mechanism must determine:

```text
Subject: An
Action/resource scope: edit
Resource: course-417
Tenant: organization owning the course
Evidence: valid access token and relevant policy data
```

If using Authorization Services, policies and permissions are evaluated per the designed flow. If the application enforces policies itself, the application must check the corresponding conditions. The two models should not be mixed implicitly.

```mermaid
flowchart LR
    R[Roles granted to An] --> T[Token for editor-web]
    C[Applied client scopes] --> M[Mappers and issuance scope]
    M --> T
    T --> V[Verification at resource]
    V --> P[Permission evaluation]
    S[Resource course-417 and scope edit] --> P
    X[Tenant and business conditions] --> P
    P --> D[Allow or deny]
```

### 8.4. When Binh does not have the edit role

Binh may still receive `profile` and `learning-context` if permitted. That does not automatically turn Binh into an editor.

If Binh's token contains language and organization claims, the API must still deny edit operations when permissions are lacking. A client scope that supplies data is not a license to perform every action inferable from that data.

## 9. Consent does not replace business authorization

A client scope can participate in how consent is displayed to the user per configuration. A user agreeing to share their email with a client does not mean they grant themselves administrative privileges in the application.

Distinguish:

- **Consent to share data:** the user agrees to let the client access data according to the flow.
- **Subject permissions:** which roles the organization or system has granted.
- **Resource permissions:** which specific operations policies allow.

Revoking consent also does not automatically delete data the application received earlier. The impact on future token issuances and sessions must be verified against actual operations and configuration.

A scope's display label must truthfully describe its impact. Do not use a generic label like `Basic information` for a scope that also emits sensitive data users cannot easily recognize.

## 10. Data minimization and claim source control

Client scopes are a convenient place to reuse mappers, but they can also cause data to be issued more broadly than necessary.

Before adding a mapper to a shared scope, ask:

1. Which clients actually need this data?
2. Is the data needed in the access token, ID token, or UserInfo?
3. Is the attribute source trustworthy for the intended purpose?
4. Can users edit that attribute themselves?
5. Will it bloat tokens or unintentionally expose organizational structure?
6. Will the change affect other clients sharing the scope?

A `tenant_id` claim from a user-editable attribute must not be trusted as a tenant authorization decision. Similarly, a mapper putting full group paths into the token does not automatically create a tenant isolation policy.

For authorization-affecting claims, authoritative sources and server-side write permissions must be controlled. Hiding a field from the profile UI is not enough to prove a user cannot write the value.

## 11. Layer-by-layer configuration verification

### 11.1. Identity layer

Identify the exact realm, user ID, and effective roles. Check direct mappings, groups, composites, and synchronization sources.

### 11.2. Client layer

Identify the exact client requesting the token. Check default/optional scopes, applicability conditions, role scope mappings, and `Full Scope Allowed`.

### 11.3. Mapper layer

Check the data source, claim type, claim name, and token types receiving the data. Distinguish role mappers from user attribute mappers.

### 11.4. Token layer

Issue a new token with the exact set of scopes. Verify the token before trusting the payload. Check issuer, audience, expiration, and claims against the contract.

Old tokens do not automatically change when scopes are added, mappers are edited, or roles are revoked. Do not use a token issued before a change to conclude the new configuration has not taken effect.

### 11.5. Resource layer

Confirm the API or Service Provider checks the right roles, scopes, or permissions and resource conditions. If using an authorization service, verify evaluation inputs against the real request.

An introspection result indicating an active token does not replace deciding whether the user may edit a specific resource.

## 12. Common conceptual mistakes

| Symptom or practice | Confusion | Proper remediation |
|---|---|---|
| Creating an `admin` client scope and expecting admin rights | Confusing a configuration group with a role | Identify roles, assignment relationships, and enforcement policies |
| Sending `scope=edit` and allowing edits on all resources | Confusing a scope request with an authorization result | Check the scope-granting process and resource permissions |
| User has the role, but the token does not | Ignoring role scope mapping and mappers | Check applied client scopes, scope boundaries, and token types |
| Profile claim appears, so it is trusted for authorization | Confusing presence of data with authoritative data | Check source and attribute edit permissions |
| Having `edit` scope on resource A and using it for B | Ignoring resource identifiers | Match the exact resource and scope |
| Enabling Full Scope Allowed to fix every error | Confusing scope expansion with fixing permission sources | Diagnose layer by layer and keep tokens minimal |
| Not seeing the scope name in the scope claim and concluding the mapper did not run | Ignoring scope representation settings | Check target claims and corresponding scope configuration |
| Adding a mapper to a shared scope for one client | Ignoring other affected clients | Inventory usage or separate configurations appropriately |
| Consent accepted, so role checks are skipped | Confusing data consent with business permissions | Keep both decisions separate and check at the resource |

## 13. OIDC and SAML do not use the same protocol representation

Client scope is a configuration concept in Keycloak with associated mappers and protocols. When integrating OIDC, the `scope` parameter and claims in tokens have specific roles. When integrating SAML, data is usually represented as attributes in assertions via SAML mappers.

Do not require a SAML Service Provider to read `resource_access` like OIDC JSON if the actual contract uses different attributes. Likewise, do not treat the OAuth `scope` parameter as a universal parameter for all SAML logins.

The distinction model remains useful for both: what permissions an identity has, which configuration emits data, and how the resource makes decisions. The protocol portion must be implemented according to each standard and its corresponding configuration.

## 14. Comparative lab exercise

In a test realm:

1. Create client `editor-web` and a client representing API `course-api` per lab architecture.
2. Create client role `course.edit`, assign it to An, and do not assign it to Binh.
3. Create optional client scope `learning-context` with a non-sensitive attribute mapper.
4. Issue tokens without requesting the scope and with requesting the scope.
5. Compare profile claims; confirm this change does not automatically grant roles to Binh.
6. Restrict the client's role scope and observe that the role can be excluded from the token even though it remains effective for An.
7. Inspect mappers and issue a new token to observe the difference from the old token.
8. If the environment uses Authorization Services, add a resource with the `edit` scope and appropriate policies, then test against two resources with different conditions.

Expected result matrix to observe:

| Identity/context | Data from client scope | Effective role | Resource edit permission |
|---|---|---|---|
| An, scope applied | Per mapper and source data | Present if granted | Still depends on policy and resource |
| Binh, scope applied | May still be present | Not automatically generated | Must not be inferred from profile claims |
| An, scope not applied | That scope's mappers do not contribute as when applied | Underlying role is not deleted | Depends on actual token and policy |
| An, resource outside tenant | Claims may still be complete | May still have edit role | Must be denied if no granted relationship exists |

The expected outcome is being able to explain why a change to a client scope alters the token without automatically granting roles, or why a valid role is still insufficient for an operation scope on a specific resource. When the three layers—configuration, roles, and resource decisions—are kept clearly separate, authorization design and integration troubleshooting have a verifiable foundation.