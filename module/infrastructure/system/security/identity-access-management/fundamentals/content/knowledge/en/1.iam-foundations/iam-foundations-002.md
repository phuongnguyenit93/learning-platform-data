# Identity, Authentication, and Authorization

## 1. Three concepts that form the foundation of IAM

In Identity and Access Management (IAM), an access request must be examined through three questions:

1. **Identity:** Which subject is the system representing?
2. **Authentication:** What evidence does the system have to trust that the requester controls the credentials associated with that identity?
3. **Authorization:** Is this subject permitted to perform this action on this resource, under the current conditions?

For example, employee Lan signs in to an expense management system using a password and a security key. The system identifies Lan as the employee with ID `usr_1042`, authenticates the login session, and then checks whether Lan is permitted to approve expense `exp_7001`. A successful login does not answer the final question: Lan might only be permitted to view her own expenses, while approval rights belong to her department manager.

| Concept | Core question | Typical input | Typical output |
| --- | --- | --- | --- |
| Identity | Which subject is represented? | Profile, identifier, organizational relationship | Identity record with a stable ID |
| Authentication | Is the access evidence valid? | Password, response from authenticator, certificate, or authenticated session | Authentication context of a principal |
| Authorization | Is the specific request permitted? | Principal, action, resource, policy, and context | Allow or deny, along with appropriate reason |

These three concepts are closely related yet carry different responsibilities. A system with strong authentication can still leak data if permission checks are wrong.

After this lesson, learners should be able to explain the difference between the three concepts, describe a complete access flow, and recognize common mistakes when using authentication results in place of access permission decisions.

## 2. Identity: modeling subjects in the system

### 2.1. Identity is more than a username

A digital identity is a collection of identifiers and attributes that a system uses to represent a subject. A subject can be a human, an application, a service, or an automated workload.

An employee identity may be represented as follows:

```json
{
  "id": "usr_1042",
  "displayName": "Lan",
  "email": "lan@example.test",
  "department": "finance",
  "tenantId": "org_alpha",
  "employmentStatus": "active"
}
```

This is illustrative data, not a mandatory schema. In practice, individual attributes may come from different sources: HR manages employment status, the account system manages login information, and the business application manages permission scope.

Display names or email addresses should not be used as immutable identifiers. They can change; old email addresses can also be reassigned. Applications typically need a stable internal ID and a mechanism for linking to external identifiers.

### 2.2. Distinguishing subject, identity, account, credential, and principal

| Term | Meaning in this lesson | Example |
| --- | --- | --- |
| Subject | An entity capable of requesting access | Lan or the invoice processing service |
| Identity | Digital representation of a subject within a management domain | Employee record `usr_1042` |
| Account | An account record within a system | Lan's account in the expense application |
| Identifier | A value used to distinguish or reference | Internal user ID |
| Credential | Information or mechanism proving control over an identity | Password, key pair with proof-of-possession mechanism |
| Principal | Representation of a subject in an execution or access control context | User attached to the current request |

Terminology usage can vary across platforms. What must remain clear is that an identity profile, an account, authentication secrets, and the active execution context are not the same thing.

One person can have multiple accounts: a daily work account and a privileged administrative account. A service also has its own identity to call APIs. Services should not share an employee's account, because doing so creates difficulties when revoking permissions, handling personnel changes, and tracing actions.

### 2.3. Identity always has a trust scope

User ID `1042` issued by provider A does not automatically refer to the same person as ID `1042` issued by provider B. When integrating identities via OIDC, applications typically distinguish external identifiers by the pair `iss` and `sub`, then map them to an internal ID. Do not assume `sub` is globally unique across all issuers or all applications.

In multi-tenant systems, membership relationships with each tenant must also be considered. One person may belong to multiple tenants with different permissions. Identifying the right person does not automatically identify the right organization on whose behalf that person is acting.

Linking two accounts is also a sensitive operation. Two accounts sharing the same email string is insufficient to conclude they can be merged; proper verification processes and trust policies aligned with the identity provider are required.

### 2.4. Identity proofing differs from authentication

**Identity proofing** is the process of verifying information about a subject during registration or when raising the assurance level of an identity, such as matching an HR profile against official documents per organizational procedures.

**Authentication** verifies evidence tied to an account during a login or access attempt. That someone proves control over an email inbox does not automatically prove their job title, employment relationship, or legal identity.

This distinction helps avoid flawed designs such as assuming "logged in with a company email" equals "is an employee permitted to view all internal data".

## 3. Authentication: establishing trust for an access attempt

### 3.1. Claiming an identity is not authentication

When someone enters a username, they are only **claiming** the identity they want to use. The system must verify appropriate evidence before accepting that claim.

Common authentication factor categories include:

| Factor category | Examples | Key point to understand |
| --- | --- | --- |
| Something the user knows | Password, PIN | Two passwords still belong to the same factor category |
| Something the user has | Key-holding device, code-generating authenticator | Requires a mechanism to prove control, not just claiming a device name |
| Characteristic of the user | Biometrics | May be used locally to unlock an authenticator |

MFA uses factors from different categories according to the specific solution's mechanism. For instance, biometrics might only unlock a private key on a device; the server receives cryptographic proof from the authenticator rather than necessarily receiving fingerprint data.

Confidence levels also depend on phishing resistance, how factors are enrolled, account recovery flows, and session protection. Having MFA does not mean all MFA methods offer the same protection level, nor does it mean the user receives additional business permissions.

### 3.2. The authentication result is a context

After successful authentication, an application typically knows more than a `loggedIn = true` flag:

- Which principal was authenticated.
- Which source authenticated that principal.
- Authentication timestamp and context lifetime.
- Authentication method or assurance level, if provided and verified.
- Session or mechanism carrying authentication information for subsequent requests.

An application may allow viewing basic information with the current session but require re-authentication or stronger authentication before changing an MFA factor. This is commonly called **step-up authentication**. After step-up, the application still must check permissions for that operation.

### 3.3. Sessions and tokens maintain access context

Users do not repeatedly re-enter their password for every request. Instead, a browser may send a session cookie; an application or workload may send a token.

For server-side sessions, the cookie typically holds a reference value for the server to look up the session context. For access tokens, the API must verify the token according to the system's mechanism: either verifying a JWT locally or referencing the authorization server's token inspection mechanism, depending on token type and architecture.

Being able to read token contents does not prove the token is trustworthy. For signed JWTs, verification typically includes checking the signature with a trusted key, allowed algorithms, issuer, audience, and appropriate time constraints. Requirements such as revocation or account status must be handled according to system design; a valid signature does not resolve those requirements on its own.

A JWT encoded using Base64url does not make its contents confidential. Do not place secrets into a token simply because it looks unreadable. For bearer tokens, any party capturing the token can use it within the scope and validity window accepted, so tokens must be protected in transit, storage, and logging.

### 3.4. Do not conflate SSO, OAuth, and OIDC

Within IAM foundations, they can be briefly distinguished as follows:

- **SSO:** the experience of using a single sign-in to access multiple applications within an appropriate trust relationship. Each application still must make its own permission decisions.
- **OAuth:** an access delegation framework, commonly using access tokens for clients to access resources according to granted permissions. OAuth by itself is not a user login protocol.
- **OIDC:** an identity layer built on OAuth 2.0, providing mechanisms for clients to authenticate users and receive identity information.

ID tokens and access tokens serve different purposes. Do not take an arbitrary token obtained after login and assume it works for every API. Tokens must be the right type, for the right recipient, and verified for the usage context.

## 4. Authorization: deciding for each specific request

### 4.1. Access permission is a relationship among multiple factors

One way to express an access permission decision is:

```text
decision = evaluate(subject, action, resource, context, policy)
```

In the expense system:

```text
subject  = employee usr_1042, member of org_alpha
action   = expense.approve
resource = expense exp_7001, belonging to org_alpha and finance department
context  = request time, authentication context, expense status
policy   = organization's expense approval rules
```

An illustrative policy might simultaneously require:

1. The actor has valid membership in the organization that owns the expense.
2. The actor has the `expense.approve` permission within the relevant scope.
3. The expense belongs to a department the actor is authorized to approve.
4. The actor is not the creator of the expense.
5. The amount does not exceed the limit and the expense is pending approval.

This is a business example showing the specificity of authorization. Real policies must be defined by the organization, not inferred solely from role names.

### 4.2. Role, permission, scope, and ownership are not synonymous

| Concept | Role in the decision | Example |
| --- | --- | --- |
| Permission | Describes a granted action | `expense.approve` |
| Role | Groups permissions by job function | `finance_approver` |
| OAuth Scope | Expresses access scope granted to a token per the system | `expenses.read` |
| Ownership | Ownership relationship between subject and resource | Creator of an expense |
| Resource attribute | Attributes of the target object being accessed | Tenant, department, amount, status |

Having the `finance_approver` role is not enough to approve every expense across every organization. Having the `expenses.read` scope also does not prove a token can read any arbitrary expense. The API still must enforce object-level and business constraints.

**RBAC** organizes permissions via roles. **ABAC** decides permissions based on attributes of the subject, resource, action, and environment. These two approaches can be combined: the role provides expense approval permission, while tenant, department, and limit attributes restrict where that permission takes effect.

### 4.3. Check at the point of action execution

Hiding the "Approve" button in the UI helps users understand what they can do, but it does not enforce a security boundary. Another client can still send an HTTP request directly.

The server or service executing the action must check permissions. In architectures with an API gateway, the gateway may validate tokens or general permissions; the service holding business data still must check things the gateway does not know, such as owner, tenant, and resource status.

This applies to every object and every operation. Being allowed to open a list does not guarantee permission to read details, modify, or export data for every object in that list.

### 4.4. Apply least privilege and default deny

The least privilege principle requires granting only the permissions needed, within the necessary scope and timeframe. Default deny means that without a valid basis for allowing access, the system does not perform the protected action.

For example, if a service cannot retrieve membership data to check approval rights, it must not allow the action just to avoid disruption. Proper error handling and user experience are needed while still preserving access boundaries.

Public endpoints may actively allow anonymous access per policy. Authorization still exists in that case: the policy decides that an anonymous subject may perform certain specific actions.

## 5. Combining the three concepts in an access flow

```mermaid
sequenceDiagram
    actor U as User
    participant I as Identity Service
    participant C as Client App
    participant A as Expense API
    participant P as Policy Check
    participant D as Business Data
    U->>I: Sign in and provide evidence
    I-->>C: Complete login flow per protocol
    C->>A: Request to approve expense with access evidence
    A->>A: Verify evidence, establish principal
    A->>D: Load expense attributes within controlled scope
    D-->>A: Tenant, department, owner, status
    A->>P: Principal + action + resource + context
    P-->>A: Allow or deny
    alt Allowed
        A->>D: Update with consistency controls
        A-->>C: Success result
    else Denied
        A-->>C: Appropriate denial response
    end
```

The diagram describes logical responsibilities; the system is not required to have a standalone policy service. What matters is having a point that verifies access evidence, a point that decides permissions, and a point that enforces the decision before the protected action.

A successful flow must distinguish the following conclusions:

- **Identity:** `usr_1042` maps to the correct subject within the trust domain.
- **Authentication:** the request carries valid access evidence per the mechanism in use.
- **Authorization:** the subject has permission to approve this specific expense in its current state.
- **Audit:** the system records who requested what action, on which object, and with what outcome.

## 6. Access control example in an API

Suppose a client sends:

```http
POST /api/expenses/exp_7001/approve
Authorization: Bearer <access-token>
Content-Type: application/json

{"comment": "Sufficient receipts"}
```

The following pseudocode illustrates the order of responsibilities, not cryptographic or security library implementation code:

```text
function approveExpense(request):
    principal = accessVerifier.verify(request.accessEvidence)
    if principal is absent:
        return unauthenticatedResponse()

    membership = membershipService.findActiveMembership(
        principal.internalSubjectId,
        request.requestedTenant
    )
    if membership is absent:
        return deniedResponse()

    begin transaction
        expense = expenseRepository.findForUpdate(
            membership.tenantId,
            request.expenseId
        )
        if expense is absent:
            return resourceNotAvailableResponse()

        decision = expensePolicy.canApprove(
            principal,
            membership,
            expense,
            trustedRequestContext()
        )
        if decision is not allow:
            audit.recordDenied(principal, expense.id, decision.reason)
            return deniedResponse()

        expense.approveBy(principal.internalSubjectId)
        expenseRepository.save(expense)
        audit.recordApproved(principal, expense.id)
    commit transaction

    return successResponse()
```

Key points to understand from the example:

- `accessVerifier` checks evidence before building the principal. The API does not accept a client-supplied `userId` and treat that as an authenticated user.
- The tenant selected by the client is only a context request. The server must verify membership before using that tenant to access data.
- Resource queries are scoped by the verified tenant. The policy also checks permissions and business conditions on the resource.
- State checks and updates require an appropriate consistency mechanism, such as locking or conditional updates. If data changes after the check, the prior decision may no longer hold.
- Logs must support traceability without containing passwords, bearer tokens, or unnecessary sensitive data.

In HTTP APIs, `401` typically indicates the request lacks valid authentication credentials for a protected resource; `403` typically indicates access is denied. Some APIs intentionally return `404` to limit disclosing object existence. The API contract should specify consistent response behavior; error messages must not leak resource details to unauthorized parties.

## 7. Permissions and authentication context change over time

Successful authentication is a point-in-time result. Afterward, an employee might transfer departments, have their account locked, or reach the expiration of granted administrative rights.

If a token still holds an old role and the API relies solely on that token until expiration, permission changes may not take effect immediately. Therefore, the system must clearly define:

- The maximum acceptable duration for old permissions to continue being used.
- Which operations require fetching fresher permission or account status data.
- When sessions, tokens, or grants must be revoked per supported mechanisms.
- How background jobs and workload permissions are handled when owners or intended purposes change.

Locking an account in an identity store does not guarantee that all issued sessions and tokens stop working immediately. This is a coordination problem across identity lifecycle, authentication, session management, and permission enforcement.

For workloads, the principles remain similar: authenticate the calling service, determine the permissions needed for its job, restrict accessible resources, and revoke credentials when the workload stops operating. Authentication does not require a human typing a password.

## 8. Confusions that easily lead to vulnerabilities

| Confusion | Why it is wrong | Remediation direction |
| --- | --- | --- |
| Being logged in means reading all APIs | Authentication does not answer permissions for actions and resources | Check authorization in the executing API |
| Having MFA means administrative privileges | MFA raises authentication assurance, does not grant privileges | Grant admin rights via clear policies and scopes |
| Frontend hid the button so backend doesn't need to check | Clients can be replaced or modified | Enforce permissions server-side |
| UUIDs are hard to guess so ownership check is unnecessary | Unpredictability does not create access rights | Check object, tenant, and action |
| Decodable JWT means valid token | Decoding representation does not verify issuer or audience | Verify token via trusted mechanism |
| Read scope allows reading every record | Scopes do not necessarily capture all business conditions | Combine scopes with object-level constraints |
| Same email means two accounts are one | Email has a trust scope, can change, or be reassigned | Link via appropriate verification process |
| Logging out of one app ends all SSO sessions | App sessions and provider sessions can have different lifecycles | Design logout and revocation behavior explicitly |
| Checking permissions only at login is enough | Permissions, resources, and business state change | Check permissions on each protected request |

## 9. Scenario self-check

### Scenario 1: valid authentication but wrong owner

Minh signs in validly and calls `GET /api/expenses/exp_8002`. This expense belongs to a colleague, while Minh only has permission to read expenses he created.

**Analysis:** authentication succeeded. Authorization must deny because the relationship to the object does not satisfy the policy. The client knowing the expense ID does not change permissions.

### Scenario 2: same user, different organizations

Lan is an expense approver in `org_alpha` and a regular member in `org_beta`. Lan selects `org_beta` in the UI and submits a request to approve an expense in that organization.

**Analysis:** Lan's identity has not changed, but permissions depend on the tenant under evaluation. A role in `org_alpha` must not automatically apply to `org_beta`. The server must check membership and permissions within the exact tenant that owns the resource.

### Scenario 3: account just had permissions revoked

An employee had their admin role removed, but still holds an unexpired access token containing the old role.

**Analysis:** the token may still pass cryptographic and time checks. The issue is the freshness of permission data and revocation mechanisms. The design must meet the committed permission revocation window, especially for privileged operations.

### Scenario 4: service calling service

The report export service uses a workload identity to read aggregated data. It sends a request to delete a user account.

**Analysis:** the service identity may authenticate successfully, but the delete action must be denied because it exceeds the granted scope. Machine identities do not automatically hold more permissions than human identities.

## 10. Takeaways for reading subsequent IAM topics

Identity provides the model of a subject; authentication establishes trust in access evidence; authorization decides which actions are allowed on which resources in a specific context.

When studying MFA and session management, pay attention to the trust level and lifecycle of the authentication context. When studying RBAC, ABAC, and privileges, pay attention to how permissions are represented, scoped, and revoked. When studying SSO, OAuth/OIDC, and identity federation, pay attention to trust boundaries between systems. When studying auditing, ensure actions can be linked to the corresponding principal, resource, and permission decision.

A useful design check is to take a specific request and trace step by step: which identity is being used, what evidence was verified, which policy permits the action, and which component enforces that decision.
