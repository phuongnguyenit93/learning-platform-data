# Token Role

A token role is role information conveyed in a token or token context for the recipient to use when making access control decisions. For example, an access token might indicate that the subject is assigned the role `training.instructor` in a training application. The API must validate the token, interpret the role's meaning accurately, and enforce policy before permitting an operation.

In this lesson, "role" refers to an authorization role, not OAuth protocol participants such as client, authorization server, and resource server. The goal is to understand how a role claim becomes an input to an authorization decision and why merely seeing `admin` inside a token is not enough to grant administrative privileges.

## 1. From IAM Roles to Role Claims

In an RBAC model, a role typically groups a set of permissions suited to a job responsibility. For example, a training system might define:

| Illustrative role | Permissions under application policy |
|---|---|
| `training.learner` | View enrolled lessons and own learning progress |
| `training.instructor` | Manage content of assigned courses |
| `training.reviewer` | Approve content under the publishing workflow |
| `training.tenant-admin` | Administer users within an authorized tenant |

The role names and permission sets above are defined by the illustrative application. They are not a standard set of OAuth or JWT roles.

An issuance flow might work as follows: an administrator assigns roles to a user, the authorization server retrieves eligible assignments, issues an access token, and the API maps role claims to internal policies. The token carries assignment information; the API remains responsible for enforcing permissions on each specific request.

## 2. Role Claims Exist, but There Is No Universal Permission Dictionary

[RFC 9068, Section 2.2.3.1](https://www.rfc-editor.org/rfc/rfc9068.html#section-2.2.3.1) mentions `roles`, `groups`, and `entitlements` claims for carrying authorization information in JWT access tokens. The specification does not mandate a universal set of role values across all applications.

One system uses `roles`, while another may use a custom claim or nested structure. Even when the same string `admin` appears, its meaning depends on the issuer, target application, and authorization contract. Never combine all roles from all issuers into a single system-wide administrative privilege.

The abbreviated payload example below uses the illustrative app's contract: `roles` is an array of strings and `tenant_id` is a custom claim. It is not a complete token, has no signature, and cannot be used to sign in:

```json
{
  "iss": "https://identity.example.org",
  "sub": "user-42",
  "aud": "https://api.training.example.org",
  "iat": 1999999100,
  "exp": 2000000000,
  "scope": "courses:read courses:write",
  "roles": ["training.instructor"],
  "tenant_id": "tenant-a"
}
```

The timestamps are illustrative numbers. From this payload alone, the application cannot infer that the user may edit all courses, used MFA, or has rights in another tenant.

## 3. How Do Role, Scope, Group, and Permission Differ?

These concepts can relate through policy, but their names should not be swapped automatically:

| Concept | Usage in illustrative design | Example |
|---|---|---|
| Role | Set of responsibilities assigned to a subject in an app | `training.instructor` |
| Scope | Range of access granted to the access token | `courses:write` |
| Group | Membership group from the identity system | `department-learning` |
| Permission | Specific action permitted by policy | Edit content of course `course-17` |

For example, an API policy might simultaneously require scope `courses:write`, role `training.instructor`, and assignment to the specific course. A department group only grants a role if an approved mapping rule exists; not every department member is automatically an instructor.

Representations also depend on the product. In Microsoft Entra ID, `scp` represents scopes in user tokens, while `roles` can contain roles assigned to users or application permissions in application tokens. Thus, having `roles` does not prove an interactive user is present. See [Microsoft: Access token claims reference](https://learn.microsoft.com/en-us/entra/identity-platform/access-token-claims-reference).

The token contract must clarify whether the subject is a human or a workload, which entity holds the assigned role, and what kind of policy the API must apply. Do not use a service-account role to infer user consent or MFA completion.

## 4. Validate the Token Before Using Roles

With JWT access tokens, Base64url-decoding the payload only reads the data. Authorization decisions must rely on a token validated for algorithm, key, issuer, audience, expiration, and token-type rules. [RFC 8725](https://www.rfc-editor.org/rfc/rfc8725.html) emphasizes cryptographic verification, issuer/audience validation, and preventing confusion across JWT types.

A recommended processing sequence:

1. Identify the access token acceptance mechanism supported by the API.
2. Validate the token against trusted configuration; do not let the token expand trusted issuers or keys.
3. Verify the role claim schema per the contract of the issuer and target API.
4. Map recognized roles to internal authorities or permissions.
5. Enforce policy for the operation, resource, and tenant being accessed.

If a client alters the payload from `training.learner` to `training.tenant-admin`, the original token's signature no longer protects the altered payload. The API must reject the tampered token, rather than trusting data decoded by a frontend and re-sent in a custom header.

Likewise, an ID token containing roles is not automatically a valid API access token. The purpose and contract of the received token must be verified; do not use "it also has `roles`" to bypass those checks.

## 5. Controlled Mapping from Roles to Permissions

The following is an illustrative design for the training API, not a mandatory protocol algorithm.

An internal mapping table could be:

| Role from verified connection | Internal authority | Additional condition |
|---|---|---|
| `training.instructor` | `COURSE_EDIT_ASSIGNED` | Subject is assigned to the course |
| `training.reviewer` | `COURSE_REVIEW` | Cannot approve content created by oneself |
| `training.tenant-admin` | `TENANT_USER_MANAGE` | Target tenant is within assignment scope |

Pseudocode for a course-edit request:

```text
principal = verifyAccessToken(request.token)
authorities = mapRecognizedRoles(principal, trustedConnection)

require principal.hasScope("courses:write")
require authorities.contains("COURSE_EDIT_ASSIGNED")
require principal.tenantId == course.tenantId
require assignments.isInstructorOf(principal.subjectId, course.id)

updateCourse(course, requestedChanges)
```

These conditions were chosen for this specific scenario. There is no universal rule that every endpoint must check both roles and scopes; each API must publish policies matching its token model and business logic.

When mapping, specify clearly:

- Which roles are accepted from each connection and for which resource scope.
- Data type, claim name, case sensitivity, and handling for schema violations.
- Unrecognized roles grant no permissions.
- Missing roles do not satisfy policies requiring that role; never substitute a privileged default role.
- Role hierarchy and conflict rules, if any, must be explicitly defined; never infer them from array order.

If an endpoint only requires authentication and lets users view their own profile, having no role claim can still conform to the contract. Distinguish invalid tokens from valid tokens lacking permission for the requested action.

## 6. Application Scope and Tenant Boundaries

Suppose a user is an administrator of tenant A but only a learner in tenant B. A token stating only `roles: ["admin"]` without a clear scoping contract easily leads to overly broad access.

A design may issue tokens scoped to the active tenant context, or have the API look up assignments per tenant. Either way, bind roles to the appropriate resources and administrative domain.

Example request:

```http
DELETE /tenants/tenant-b/users/user-99 HTTP/1.1
Host: api.training.example.org
Authorization: Bearer <access-token>
```

In the illustrative policy, if the token establishes an admin role for tenant A, changing the URL path to tenant B does not transfer the assignment. The API must verify the resource's tenant and permission scope, rather than merely checking `hasRole("admin")`.

The `tenant_id` claim must also have trusted semantics: who may issue it, which tenant it represents, and how it relates to roles. A signed claim does not make arbitrary application interpretations correct.

Do not automatically equate identically named roles from external providers with internal privileged roles. For example, an `admin` role used by a partner to manage their own profiles should not map directly to training platform administrator.

## 7. Connection to Spring Security

In Spring Security Resource Server, mapping claims into `GrantedAuthority` is a configurable step. Documentation describes `JwtGrantedAuthoritiesConverter` for choosing the claim and authority prefix, as well as combining converters when reading multiple sources. See [Spring Security: JWT, configuring authorities](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html).

With an illustrative contract, two distinct name groups can be maintained:

```text
scope "courses:write"        -> SCOPE_courses:write
role  "training.instructor"  -> ROLE_training.instructor
```

The application must configure the corresponding mapping. Do not assume that merely having a `roles` claim in a token causes the framework to understand every issuer's roles automatically.

Consistency between actual authorities and check conditions is critical. If a converter produces `ROLE_training.instructor` while policy checks `ROLE_INSTRUCTOR`, users may be denied despite valid tokens. Conversely, a converter turning every string from an arbitrary claim into admin authorities can over-grant privileges.

Authority mapping does not replace JWT verification, and endpoint role checks do not replace object-level business authorization.

## 8. Roles in a Token Are Point-in-Time Information

Suppose the AS issues a JWT with the instructor role at 09:00. At 09:05, the user's role is removed. If the API only validates JWTs locally and lacks state-change checks, the issued token may remain accepted until expiration.

An illustrative timeline:

| Time | State |
|---|---|
| 09:00 | Token T1 issued with instructor role |
| 09:05 | Instructor assignment removed in management source |
| 09:06 | API inspecting only T1 may still see the old role |
| When T1 expires or revocation applies | Permissions under T1 are no longer accepted |

Design options to evaluate include short-lived tokens, introspection reflecting current state, online assignment checks for sensitive actions, or system-supported token/session invalidation mechanisms. Each option involves trade-offs in load, latency, and effective revocation window.

Do not assume introspection always recomputes roles from the freshest source; that depends on how the AS implements it. If results are cached, include cache duration in the revocation latency target.

For offboarding, processes must cover assignments, tokens, subsequent token issuance capability, and application sessions. Merely hiding UI buttons or removing a role from a table the API does not read is not enough to prove permissions were revoked at every enforcement point.

## 9. Privileged Roles Require Additional Conditions

An administrative role is a policy input, not proof of authentication freshness or identity assurance level. In a controlled administrative design, an application may additionally require:

- Time-bounded and approved assignments for the specific tenant.
- Step-up authentication per policy for sensitive tasks.
- Separation between requester and approver.
- Online status checks before altering others' permissions.
- Decision logs capturing subject, trusted connection, tenant, action, resource, policy, and outcome.

Never infer MFA merely from a role name or an arbitrary client-sent claim. If policy requires authentication assurance, use verified signals and interpretations agreed upon with the authentication provider.

Avoid putting excessive internal roles into tokens. Issue only information needed by the recipient, avoiding exposure of organizational structure or unrelated assignments. Operational logs should also avoid storing full access tokens just to prove which roles were observed.

## 10. Common Mistakes

| Mistake | Potential consequence | Proper design approach |
|---|---|---|
| Decode JWT and immediately trust roles | Accepts forged payloads or wrong-context tokens | Validate token before mapping |
| Treat every `admin` as the same privilege | Role from another app/issuer becomes internal privilege | Map per connection and target resource |
| Check role while ignoring tenant | Cross-tenant administrative access | Bind assignments to tenant/resource |
| Automatically turn groups into roles | Grants privileges from inappropriate memberships | Use controlled mapping rules |
| Check only in the UI | Direct API calls bypass restrictions | Enforce at all server-side access points |
| Remove role without accounting for old tokens | Privileges persist longer than intended | Measure and design effective revocation window |
| Bypass object-level permissions when role matches | Instructor edits unassigned courses | Combine RBAC with resource conditions |

## 11. Scenario Self-Check

**A user has the instructor role and course-write scope, but is not assigned to the course being edited. Should it be allowed?**

Under the illustrative policy, no. Role and scope satisfy application-level conditions, but not the relationship to the specific course.

**A valid token issued by a trusted issuer for a different API contains the `admin` role. Can it be used at the training API?**

Access cannot be granted based on the role alone. The token must be intended for this API and satisfy its verification, mapping, and policy contracts.

**Is a token with `roles` but no interactive user unusual?**

Not necessarily. A workload can be granted application roles or permissions depending on the vendor's model. The API must distinguish workload policies from operations requiring user context.

**A role was removed at 09:05, yet an old token remains unexpired. What evidence shows the permission is gone?**

Behavior must be verified at the enforcement point: whether the old token is rejected for that operation, via which mechanism, and after how long. New assignment state in the management source does not by itself prove every API has applied the change.

A role claim is useful when it has a trusted source, clear scope, and consistent mapping rules. Final decisions must still tie the subject to the right operation, right resource, right tenant, and current permission state per system policy.
