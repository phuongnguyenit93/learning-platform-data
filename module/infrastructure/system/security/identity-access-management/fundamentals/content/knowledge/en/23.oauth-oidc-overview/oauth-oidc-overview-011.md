# Scope in OAuth and OpenID Connect

## 1. Scope Describes the Extent of Access

**Scope** consists of values used to describe the access extent a client requests and the extent of an issued access token. The authorization server defines the meaning of those values within the system. A client sending a scope request does not mean the request has been approved. [RFC 6749, Section 3.3](https://www.rfc-editor.org/rfc/rfc6749.html#section-3.3).

Suppose a learning platform establishes the following scopes. These are illustrative conventions, not standard OAuth scope names:

| Scope | Meaning defined by the platform |
|---|---|
| `courses.read` | Allows the client to perform course-reading functions within policy limits |
| `courses.write` | Allows performing course-content editing functions |
| `grades.read` | Allows performing grade-reading functions |
| `grades.publish` | Allows performing grade-publishing functions |

A student portal that only displays courses does not need to request `grades.publish`. An instructor having the grade-publishing function also does not mean every application the instructor signs into should be granted that scope.

Scopes help separate two questions: **what permissions does the user have in the organization** and **what access extent is this application currently being used with**. A single successful sign-in does not yet fully answer both questions.

## 2. Syntax Does Not Automatically Create Permission Relationships

The `scope` parameter contains case-sensitive, space-delimited strings; order carries no meaning. When omitting this parameter, the server uses a defined default or rejects according to protocol rules. [RFC 6749, Section 3.3](https://www.rfc-editor.org/rfc/rfc6749.html#section-3.3).

```text
scope=courses.read grades.read
```

When placed in a URL, the value must be properly encoded, for example:

```text
scope=courses.read%20grades.read
```

The following names should not be assumed by the application to mean the same permission:

| Value | What must be specified in the API contract |
|---|---|
| `courses.read` and `Courses.Read` | Are these two different values? Do not automatically lowercase uppercase characters |
| `courses.write` | Does it include read? Only if policy defines it that way |
| `courses.*` | Is `*` supported? Do not treat it as a wildcard merely because it looks like a permission pattern |
| `courses.read,grades.read` | Do not treat commas as delimiters between two scopes |

Implementation bug example: a program checks whether the scope string contains the word `read`. A token with scope `courses.read.archived` might mistakenly be treated as having `courses.read`. Checks must rely on **exact scope elements** parsed according to the system's format.

## 3. Distinguishing Registered, Requested, Granted, and Enforced Scopes

An easily auditable IAM design needs to explicitly document these four layers:

| Layer in the learning platform example | Data represented |
|---|---|
| What the client is configured to request | List approved by administrators for the application |
| What the client is requesting | `scope` parameter of the authorization transaction |
| What the token is actually granted | Scopes bound to the access token after the authorization decision |
| What operations the API accepts | Server-side verification of token, scopes, and resource policies |

If the granted scope differs from the requested scope, the authorization server must return the `scope` parameter so the client knows the actual extent. [RFC 6749, Section 3.3](https://www.rfc-editor.org/rfc/rfc6749.html#section-3.3).

Example of a transaction intended only for the courses API:

```text
Client requests: courses.read courses.write
Token granted: courses.read
```

Illustrative token response:

```json
{
  "access_token": "<access-token>",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "courses.read"
}
```

The client must handle the missing edit permission: hide or disable the corresponding UI feature and explain appropriately to the user. However, UI decisions only aid experience; the API must still check when an edit request is sent directly.

In this illustrative design, granting scopes evaluates functional need, client configuration, the user, and policy. Do not implement a rule like "whatever permission name the client sends, the token gets that permission". Consent screens must also not be turned into a way to grant extra business permissions the user never held.

## 4. Scope Differs from Audience and Role

**Audience or target resource** answers which service the token is intended for; **scope** expresses the access extent requested at that service. When a system supports Resource Indicators, the client can use the `resource` parameter to indicate the target resource. [RFC 8707, Sections 1–2](https://www.rfc-editor.org/rfc/rfc8707.html#section-2).

Example:

```text
Target resource: https://api.learning.example.com
Scope: courses.read
```

A finance API must not accept this token merely because it also uses a scope named `courses.read` in some configuration. It must verify that the token is intended for the exact receiving API before interpreting permissions per the API's contract.

Roles express roles such as `LEARNER`, `INSTRUCTOR`, or `ACADEMIC_ADMIN` in the platform's policy. In a JWT access token, scope and other authorization attributes such as roles can be separate claims, not a single data kind. [RFC 9068, Section 2.2.3](https://www.rfc-editor.org/rfc/rfc9068.html#section-2.2.3).

Consider three cases on the same platform:

- Instructor using an app to read courses: role may be `INSTRUCTOR`, yet the app's token only has `courses.read`.
- App has a token with `grades.publish`: the API must still determine whether the subject is permitted to publish grades for that specific class.
- Sync job running with a workload identity: the job's scope is not proof that an instructor is present.

Mapping roles to scopes can be designed in IAM, but it must be a defined and controlled rule. Do not assume a scope named `admin` carries the same meaning across every API.

## 5. Where Does the API Get Scopes and How Does It Check Them?

Some systems use JWT access tokens containing a `scope` claim. Under the RFC 9068 profile, scopes in this claim must have meaning for the resource indicated in `aud`. The API must verify the token per profile before trusting claims. [RFC 9068, Sections 2.2.3 and 4](https://www.rfc-editor.org/rfc/rfc9068.html#section-4).

Not every access token is a JWT for the API to decode itself. Where introspection is supported, the resource server queries the authorization server for token status and metadata; the response may include `active`, `scope`, and related fields. Results must come from an authenticated introspection channel, never trusting JSON self-submitted by the client. [RFC 7662, Section 2](https://www.rfc-editor.org/rfc/rfc7662.html#section-2).

The following pseudocode describes the course API's policy, not a specific library's API:

```text
context = accessTokenVerifier.verify(
    request.authorization,
    expectedIssuer,
    expectedAudience
)

grantedScopes = context.trustedScopes

if "courses.read" not in grantedScopes:
    rejectInsufficientScope()

course = courseRepository.load(courseId)

if not policy.canReadCourse(context.subject, course, context.tenant):
    rejectResourceAccess()

return course.allowedViewFor(context.subject)
```

Here, checking the scope is insufficient to conclude permission to read every course. The API also evaluates whether the course belongs to the right tenant and whether the user belongs to an allowed viewing group. Two users with the same `courses.read` scope can still receive different outcomes for the same course code.

Do not accept a self-asserted header like `X-Scopes: grades.publish` to replace the scope of a verified token. An intermediary service passing permission context to another service needs an explicitly designed trust mechanism, not merely relocating a data string.

## 6. OIDC Scopes Also Request Identity Information

OIDC requires the `openid` scope; scopes like `profile` and `email` request groups of identity claims. `offline_access` requests the ability to obtain a refresh token for access when the user is absent, subject to corresponding grant conditions. [OpenID Connect Core, Sections 3.1.2.1, 5.4, and 11](https://openid.net/specs/openid-connect-core-1_0.html#ScopeClaims).

| Scope | Purpose |
|---|---|
| `openid` | Indicates an OpenID Connect request |
| `profile` | Requests the group of profile information |
| `email` | Requests `email` and `email_verified` claims |
| `offline_access` | Requests offline access when the user is absent per OIDC conditions |

Requested claims are not guaranteed to always be complete. `offline_access` also does not guarantee a refresh token will always be issued; OIDC specifies consent conditions and flows that return an authorization code. Refresh tokens can also be issued in other contexts. [OpenID Connect Core, Sections 5.4 and 11](https://openid.net/specs/openid-connect-core-1_0.html#OfflineAccess).

Example configuration of needs for the learning portal:

```text
openid profile email courses.read
```

The first three values serve login and identity information under OIDC. `courses.read` is an API permission defined by the illustrative platform. The `email` scope does not permit sending bulk emails, editing every account's email, or reading exam scores. Do not use receiving a verified email to infer administrative privileges.

## 7. Insufficient Scope Differs from Invalid Token

Under the Bearer mechanism, `insufficient_scope` indicates the token lacks the required scope, typically accompanied by HTTP 403; the resource server can indicate the needed scope. `invalid_token` typically accompanies HTTP 401 for an invalid token, such as an expired one. [RFC 6750, Section 3.1](https://www.rfc-editor.org/rfc/rfc6750.html#section-3.1).

Example response when a grade-publishing operation requires a scope the token lacks:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="grades.publish"
```

The client should not repeatedly refresh the token and resend the same request if the granted authorization scope has not changed. For the illustrative application, the handling is to confirm the feature is genuinely needed, verify the app is permitted to request that scope, and initiate an appropriate authorization flow if policy permits.

Conversely, if the user lacks permission to publish grades for that class, re-requesting the same scope will not fix the issue. This is why token errors, token scope errors, and policy decisions on specific resources must be distinguished.

## 8. Designing Scopes by the Principle of Least Privilege

Access token permissions should be restricted to the minimum necessary for the application or use case. This restriction also helps reduce the impact if a token leaks. [RFC 9700, Section 2.3](https://www.rfc-editor.org/rfc/rfc9700.html#section-2.3).

For the learning platform, a scope catalog can be designed around concrete decisions:

| Decision | Applied example |
|---|---|
| Separate read and write when needs differ | Student portal does not request `courses.write` |
| Separate sensitive operations | Publishing grades has `grades.publish`, not bundled into an `all` scope |
| Keep names stable, descriptions clear | Explicitly note `grades.read` remains subject to class and tenant policies |
| Assign an accountable owner | Grading team approves semantics and changes to `grades.publish` |
| Review when features change | Drop data-export permission requests if the app retired export features |

Avoid both creating one scope per record and dropping all object-level checks at the API. For example, a platform with millions of classes does not necessarily need millions of scope names to distinguish classes; scopes can remain functional while specific classes are evaluated by resource policy.

When an employee transfers departments, check effective permissions and existing tokens according to the system's design. Do not assume changing a role automatically edits the contents of already-issued JWT access tokens. Token lifetimes, current-permission checks, and revocation mechanisms must be coordinated with feature requirements.

## 9. Self-Check with a Scenario

Mai is the instructor for class A. Mai's mobile app has a token intended for the learning API with scopes `courses.read grades.read`.

1. Can Mai use that token to publish grades for class A? No, the token lacks `grades.publish`; Mai's business permissions do not automatically add scopes to the token.
2. Since the token has `grades.read`, can it read grades for class B? Cannot be concluded yet; the API must check Mai's permissions for class B.
3. Does changing the scope string in application memory elevate permissions? No; the API must rely on verified tokens or trusted metadata.
4. Does requesting an extra `email` scope fix the grade-publishing error? No; that scope serves OIDC identity information, not the platform's grade-publishing permission.
5. Can the learning API token be replaced with a token intended for a different API? The API must reject tokens not intended for it, even if scope names look identical.

When analyzing an access request, sequentially determine whether the token is valid and matches the target resource, whether actual scopes satisfy the feature, and then whether policy allows the operation on the exact object. This check connects OAuth/OIDC scopes with business authorization in IAM.
