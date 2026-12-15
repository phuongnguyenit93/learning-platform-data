# Resource-Based Permissions and Scope-Based Permissions

In Keycloak Authorization Services, policies describe conditions for granting or denying access, while permissions attach those conditions to the protected targets. Two key permission types are **resource-based permission**, which takes resources as its primary scope, and **scope-based permission**, which distinguishes scopes such as view, update, or approve on a resource.

Choosing the right permission type helps the authorization model reflect business requirements. Someone allowed to view a contract is not necessarily allowed to update it; someone allowed to update is not necessarily allowed to approve. If actions carry different conditions, a single generic decision per resource is usually insufficient to express the requirement.

This lesson uses a contract management service `contract-api`. Examples focus on security modeling and protocols, applicable across platforms regardless of Java or Spring.

## 1. Distinguishing Resource, Scope, Policy, and Permission

Before comparing the two permission types, keep four concepts clear:

| Concept | Question it answers | Example |
|---|---|---|
| Resource | Which object is being protected? | Contract `271`, internal handbook document |
| Authorization scope | Which right or action on the object? | `view`, `update`, `approve` |
| Policy | Which conditions need to be evaluated? | Subject has the `contract-reader` role |
| Permission | Which policies apply to which resource or scope? | `view` permission on contract `271` bound to reader policy |

A role does not automatically bind to scopes of a similar name. Naming a role `contract-reader` and a scope `view` does not create an authorization link. A permission is required to connect the role-checking policy with the protected resource or scope.

Similarly, declaring the `approve` scope on a resource only describes a capability needing protection. It does not imply that anyone allowed to access the resource has approval permission per business intent.

```mermaid
flowchart LR
    R[Resource: contract 271] --> P[Permission]
    S[Scope: view or approve] --> P
    P --> C[Policies and combination strategy]
    C --> D[Decision for permission request]
    D --> E[API enforces on exact contract and action]
```

Resource name, resource ID, and business URL are distinct values. In the example, the business contract has ID `271`; the corresponding resource in Keycloak may have a different internal ID. The API needs to manage the mapping between them.

## 2. Resource-Based Permission: Binding Conditions to Resources

A resource-based permission specifies one or more resources protected by the associated policies. It fits when a common condition is needed at the resource level, or when you want to apply the same rule set to resources of a given type. Keycloak allows selecting specific resources or using **Apply To Resource Type** to apply to resources with the matching type. [Resource-based permission documentation](https://github.com/keycloak/keycloak/blob/26.2.5/docs/documentation/authorization_services/topics/permission-create-resource.adoc) describes these configuration fields.

### 2.1. Example of a General Permission for an Internal Document

Suppose a resource `employee-handbook` represents an internal guide with a simple requirement: employees with internal access rights may access this document.

Conceptual model:

```text
Resource: employee-handbook
Policy: is-employee
Permission: employee-handbook-access
    Type: resource-based
    Resource: employee-handbook
    Policy: is-employee
```

If this document only has one access level to control, a resource-based permission can express the requirement cleanly. There is no need to create lots of business scopes if they introduce no real distinction in policy.

However, if the document later gains editing and publishing features, the rule "employees may access the document" cannot by itself express the full difference between reading, editing, and publishing. At that point, scopes and permissions matching the new actions should be designed.

### 2.2. Applying by Resource Type

Suppose many resources have type `urn:contract-api:resource:contract`. A typed resource permission can use this type as its scope of application instead of listing each resource individually.

Type is a classification label of a resource in the Authorization Services model. It is not by itself a tenant, owner, or data isolation condition. Two contracts belonging to different customers can share the same type; policies still need appropriate conditions if permissions must differ across customers.

Typed permissions also affect new resources carrying the same type. When creating additional contracts and registering corresponding resources, you need to know which typed permissions will participate in evaluation. This scope inheritance reduces administrative work, but it can also amplify the impact of an overly broad policy.

### 2.3. Limitations to Understand

A resource-based permission does not provide a scope list for designing separate `view`, `update`, and `approve` conditions inside that same permission. If actions have different requirements, model that difference using scope-based permissions rather than expecting a resource permission's name to create per-action authorization.

Do not treat a resource-level grant as a baseline condition that is always ANDed with every finer-grained permission. When multiple permissions affect a request, the outcome still depends on the combination strategy. A broad permission and a specific permission do not automatically form a parent-child priority hierarchy.

## 3. Scope-Based Permission: Distinguishing Permissions on the Same Resource

A scope-based permission binds policies to one or more authorization scopes. You can select resources to restrict the scope to those resources' scopes. If no resource is selected, the scope selection is not constrained to a specific resource; you must check which resources may be affected within the same resource server. [Scope-based permission documentation](https://github.com/keycloak/keycloak/blob/26.2.5/docs/documentation/authorization_services/topics/permission-create-scope.adoc) describes this distinction.

### 3.1. Example Contract with Three Actions

The resource for contract `271` has these scopes attached:

- `view`: view content.
- `update`: edit content within business limits.
- `approve`: approve the contract.

Create independent policies for each permitted group, then link them via permissions:

| Permission | Resource | Scope | Illustrative policy |
|---|---|---|---|
| `contract-271-view` | Contract `271` | `view` | Has role `contract-reader` |
| `contract-271-update` | Contract `271` | `update` | Has role `contract-editor` |
| `contract-271-approve` | Contract `271` | `approve` | Has role `contract-approver` |

This example focuses on the difference between actions, assuming object access scope is already established for the illustrative environment. In multi-tenant systems or those with owner-based conditions, single role checks are usually insufficient; object-level conditions from trusted data must be added.

With the model above, a subject holding only `contract-reader` does not automatically receive update or approve permissions. If a group is meant to hold multiple permissions, that must be expressed through policies, role mappings, or corresponding permissions; group names do not automatically create containment relationships among scopes.

### 3.2. One Permission Containing Multiple Scopes

Multiple scopes can be selected for the same scope-based permission when they share the exact same condition. For instance, `view` and `download` both require only the same reader policy set.

That does not mean the caller must request both scopes in every call. It means the permission is designed to govern the selected scopes under the same set of conditions. If `download` later requires higher protection, split the permission or restructure the policies so the model reflects that difference.

Avoid lumping `view`, `update`, and `approve` into one permission merely to reduce configuration lines if the actual actions need different conditions. Admin UI tidiness should not erase permission boundaries.

### 3.3. Omitting Resource Does Not Mean Automatically Granting All Scopes

In a scope-based permission, leaving Resource blank removes restriction to a specific resource. You still must select the scopes the permission governs; this action does not mean all scopes are granted unconditionally.

The caution here is that a scope like `view` can be used by many resources within the same resource server. A permission constrained only by scope may participate in evaluation more broadly than the configurator expects. If the requirement is "allowed to view only contract 271", keep the resource constraint or an equivalent design expressing the exact scope.

## 4. Comparing to Choose the Right Permission Type

| Criterion | Resource-based | Scope-based |
|---|---|---|
| Primary scope | Specific resource or resource type | One or more scopes, optionally bound to specific resources |
| Granularity expressed directly | Common rule for the resource | Separate rules per action or permission scope |
| Suitable scenario | Single common access level; shared rules for a resource type | View, update, approve have different conditions |
| Easily overlooked risk | Common permission may be too broad for sensitive actions | Shared scope may affect multiple resources |
| Still required | Correct policy, right scope, enforcement point in app | Correct policy, right resource/scope, enforcement point in app |

Both permission types use policies to evaluate conditions. Resource-based does not mean RBAC-only; scope-based does not inherently mean ABAC. Appropriate policy types can be used for both, depending on configuration capabilities and evaluation data.

A practical selection approach:

1. List the objects to protect.
2. List the actions with distinct security significance.
3. Write conditions for each object and action.
4. If only one general access level is needed for the object, consider a resource-based permission.
5. If actions require separate conditions, prefer an explicit scope-based model.
6. If combining both, describe the intersection and how the result is computed.

## 5. Two Layers of Decision Strategy to Distinguish

A permission can attach multiple policies. At the same time, a permission request can be affected by multiple permissions. Hence there are at least two combination layers to examine.

### 5.1. Combining Policies Within a Permission

For example, contract approval permission requires both:

- Holding the `contract-approver` role.
- Satisfying trusted business or contextual conditions.

If the requirement is that both conditions are mandatory, the strategy must reflect this AND. According to Keycloak 26.2.5 documentation, permission strategies include:

| Strategy | How policy results are combined |
|---|---|
| `Unanimous` | All policies must return a positive result |
| `Affirmative` | Only at least one policy needs to return a positive result |
| `Consensus` | Positive results must outnumber negative results; ties do not grant |

Combination behavior is described in [Policy decision strategies](https://github.com/keycloak/keycloak/blob/26.2.5/docs/documentation/authorization_services/topics/permission-decision-strategy.adoc).

If `Affirmative` is configured for two mandatory conditions, someone outside the approval group can still be granted permission when the remaining condition returns positive. The problem lies in the combination logic, not in whether the permission is resource-based or scope-based.

### 5.2. Combining Multiple Permissions for the Same Request

At the resource server level, the decision strategy governs how results from related permissions are combined. With `Affirmative`, one permitting permission can make the request succeed even if another permission denies; with `Unanimous`, relevant permissions must all permit. [Resource server configuration](https://github.com/keycloak/keycloak/blob/26.2.5/docs/documentation/authorization_services/topics/resource-server-enable-authorization.adoc) highlights this conflict case.

Suppose the system simultaneously has:

```text
P1: Broad resource-based permission for the contract
    Result: permit

P2: Scope-based permission for approve
    Result: deny
```

Do not conclude P2 automatically wins because it is "more specific". Nor assume every deny result always takes highest priority. You must check which permissions are actually evaluated and the strategy at the exact layer.

An easily explainable design typically avoids creating broad overlapping permissions over sensitive operations. If a mandatory condition must apply to every operation, place it inside a policy and permission structure with clear semantics, and verify overlapping cases. Do not rely on intuition about row ordering in the UI.

## 6. Setting Up the Example in the Admin Console

Tab or button names may change across versions. A conceptual workflow for `contract-api` consists of the following steps.

### 6.1. Preparing the Model

In the client used as the resource server, enable Authorization Services and choose the appropriate evaluation mode. Create authorization scopes `view`, `update`, and `approve`, then attach them to the resource for contract `271`.

Create the role-checking policies used in the example. Name policies after the actual condition, such as `has-contract-reader-role`, so administrators distinguish conditions from permissions attached to resources.

Document the display name and actual ID of the resource. Do not assume the `/contracts/271` URL automatically becomes the resource ID or is mapped automatically by Keycloak across all integration modes.

### 6.2. Creating a Resource-Based Permission When Requirements Are Resource-Level

Under Permissions, choose resource-based, select the resource to protect, choose the policy and decision strategy. If using a resource type, select the exact type and review the scope of resources sharing that type.

For this lesson, the `employee-handbook` document resource from earlier can serve as a separate example. Avoid enabling an additional broad resource permission for contracts while verifying the scope model unless there is a clear purpose for the overlap.

### 6.3. Creating Scope-Based Permissions for the Contract

Under Permissions, choose scope-based. For each permission:

1. Give it a name indicating the resource or applicability scope and the action.
2. Select the resource for contract `271`.
3. Select the corresponding scope, e.g., `view`.
4. Select the policy checking the condition for this permission.
5. Choose the appropriate decision strategy if multiple policies exist.

Repeat for `update` and `approve`. Re-check existing permissions, especially typed permissions or broad configurations created initially, to see if they also affect the request.

### 6.4. Using Evaluate to Inspect the Exact Authorization Question

In Evaluate, supply the subject and required context data, then select the specific resource and scope. Do not evaluate only the generic resource if the real API will query `resource#approve`.

Inspect the participating policies and permissions rather than just looking at the final verdict. If an unexpected outcome appears, this list helps identify overly broad permissions or mismatched strategies.

Evaluate helps understand the centralized configuration. It does not prove the API sends the right query, validates the token properly, or blocks real operations.

## 7. Requesting Permissions via Protocol: Resource Paired with Scope

Keycloak Authorization Services allow requesting permissions via the token endpoint with the UMA grant. The following example queries `view` permission for an identified resource:

```bash
curl --silent --show-error --fail-with-body \
  'https://identity.example.org/realms/platform-prod/protocol/openid-connect/token' \
  --header "Authorization: Bearer ${SUBJECT_ACCESS_TOKEN}" \
  --data-urlencode 'grant_type=urn:ietf:params:oauth:grant-type:uma-ticket' \
  --data-urlencode 'audience=contract-api' \
  --data-urlencode "permission=${KC_CONTRACT_RESOURCE_ID}#view" \
  --data-urlencode 'response_mode=permissions'
```

`SUBJECT_ACCESS_TOKEN` represents the subject to be evaluated. `KC_CONTRACT_RESOURCE_ID` is the resource ID determined via server-side mapping. `audience` selects the resource server holding the permission configuration to evaluate.

The `permissions` mode returns the granted permissions, such as:

```json
[
  {
    "rsid": "resource-id-of-contract-271",
    "scopes": ["view"]
  }
]
```

This example illustrates the format; actual ID values depend on the registered resource. The `permission` syntax, UMA grant, and response modes are described in [Obtaining permissions](https://github.com/keycloak/keycloak/blob/26.2.5/docs/documentation/authorization_services/topics/service-authorization-obtaining-permission.adoc).

Do not infer `approve` from a result containing `view`. When querying multiple permissions, verify all resources and scopes required by the operation; a successful HTTP response or a non-empty list does not prove all requested permissions were granted.

A caller obtaining a permission on their own does not yet execute the business action. The enforcement point at the API must validate and apply the corresponding permission to the live request.

## 8. API Mapping Determines the Meaning of Scopes

A scope only has effect when the application checks it accurately. An illustrative mapping:

| Business request | Resource to check | Required scope |
|---|---|---|
| `GET /contracts/271` | Resource of contract `271` | `view` |
| `PATCH /contracts/271` | Resource of contract `271` | `update` |
| `POST /contracts/271/approve` | Resource of contract `271` | `approve` |

This is an application convention, not a default HTTP mapping for every Keycloak integration. The same `POST` method can represent creation, complex search, approval, or publishing; do not map every `POST` to the same scope while ignoring business semantics.

The PEP at the API or trusted server component must ensure:

- Identity is taken from a verified token, not a caller-supplied header.
- The resource is resolved from the exact object to be read or modified.
- The required scope is chosen by server functionality, not accepted verbatim from the caller.
- The decision is checked prior to any business effect.
- Missing mappings, missing data, or evaluation errors never turn into permits.

If the API only checks permission on a single generic resource for all contracts, that `view` permission will not prevent access to contracts of another tenant. Scope-based protection and object-based protection are two dimensions that must work together.

## 9. Do Not Confuse Authorization Scopes with Similarly Named Concepts

| Concept | Meaning in Keycloak context | What not to infer |
|---|---|---|
| Resource server authorization scope | Permission scope like `view`, `approve` used in Authorization Services | Simply having the scope name exist means the caller has permission |
| OAuth/OIDC scope in token requests | Protocol scope or requested claims per configuration, such as `openid` | Every string in the `scope` claim is a permission on a specific resource |
| Client scope | Group of mapper configurations and scope mechanisms tied to clients | Automatically replaces scope-based permissions |
| Role | Role or permission attribute usable as a policy input | Roles and authorization scopes with the same name are automatically linked |
| Granted permission | Outcome for a resource/permission scope per the evaluation model | Being granted one permission allows all actions |

In particular, adding `approve` to an arbitrary request scope string is not enough to create contract approval permission. The system must have the right permission model and an enforcement point reading results per the designed contract.

## 10. Designing Meaningful Verification Test Cases

A behavioral matrix helps surface the difference between the two permission types. With the scope-based model for contract `271`, assuming policies rely solely on the independent roles stated and there are no overlapping grants:

| Subject | `view` | `update` | `approve` |
|---|---|---|---|
| Reader role only | Permit | Deny | Deny |
| Editor role only | Deny | Permit | Deny |
| Approver role only | Deny | Deny | Permit |
| All three roles | Permit | Permit | Permit |
| No relevant role | Deny | Deny | Deny |

This matrix does not assume the approver role automatically implies the reader role. If the business requires that relationship, configure and document it explicitly and update expected outcomes.

Beyond happy paths, design verification for:

- Same subject and same scope, switched to a different resource.
- Same resource, switched from `view` to `approve`.
- New resource carrying a type that already has a typed permission.
- Scope permission with no Resource selected when multiple resources share the scope.
- Resource-based permission permitting while scope-based permission denies.
- Cross-tenant subjects or resources when the system is multi-tenant.
- API receiving a valid token without the appropriate permission.
- Policy changed while tokens or caches still hold previous decisions.

This is a model verification plan at deployment time. A configuration screen saving successfully does not prove all of these behaviors are correct.

## 11. Organizing Configuration as Resource Counts Grow

Creating a manual set of permissions per contract is easy to understand at small scale, but can become hard to manage with millions of objects. Choose resource granularity and management mechanisms suited to object volume, churn rate, and per-object permission needs.

Consider typed permissions for shared conditions, scope-based permissions for action differences, and automated resource management when per-object granularity is required. Every choice must preserve tenant, owner, or actual business relationship conditions.

Do not use typed resource permissions as a way to erase all object-level constraints. Types help reuse rules; trustworthy data and accurate policies determine whether rules distinguish individual objects.

Name scopes stably after business actions. The name `approve` is easier to explain than reusing `write` for edit, approve, and cancel when the three operations have different requirements. When adding a new scope or changing a resource type, treat it as a security model change and re-evaluate broadly scoped permissions.

Keep change history for policies, permissions, scopes, and API mappings. An over-privileged access incident can stem from centralized configuration or from the API switching an endpoint to check the wrong scope.

## 12. Principles of Selection and Enforcement

Resource-based permissions fit well for expressing common conditions for a resource or a group of resources by type. Scope-based permissions fit when permissions must be distinguished by action on a resource. Both require accurate policies, clear combination rules, and an enforcement point on the live processing path.

A good design lets you explain any decision using four concrete pieces of information: which subject, which resource, which scope, and which policy/permission produced the result. Only when those four factors match the actual API operation does the Authorization Services model protect the intended business scope.