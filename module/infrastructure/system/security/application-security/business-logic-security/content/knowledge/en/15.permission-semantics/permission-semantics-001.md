# Permission naming — Naming permissions according to true business semantics

## 1. Permission names are part of the security contract

**Permission naming** is the practice of assigning a stable identifier to a grantable capability so that designers, developers, permission grantors, and investigators share a consistent understanding of the action that the code represents.

A permission name is not merely for display on an administration screen. It appears in policies, roles, tokens, configurations, authorization check code, and audits. An ambiguous code can cause the same group of people to receive more privileges than intended without any obvious change in the permission-granting interface.

For example, a system initially uses `ORDER_WRITE` to edit draft orders. Later, a developer reuses this code for the approval function because "both are order updates." Everyone who is allowed to edit drafts may accidentally become able to approve orders. The flaw lies in the semantics and usage of the permission, not merely in capitalization or which separator is used.

This lesson belongs to the **Permission Semantics** chapter of the `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY` module. Its goal is to name permissions in a way that helps protect business rules against price tampering, bypassing approval steps, unauthorized operations, and duplicate request execution. Permission codes must clarify the action; object-level authorization, state machines, transactions, and idempotency still need to be enforced separately.

After this lesson, learners should be able to distinguish permission codes from roles and grants, establish a naming convention with clear boundaries, avoid inferring permissions from character strings, and rename or split permissions without silently expanding privileges.

## 2. Distinguishing permission, role, grant, scope, and policy

| Concept | Example | What it represents |
| --- | --- | --- |
| Permission code | `procurement.purchase_order.approve` | The type of action evaluated for authorization |
| Role | `PURCHASING_REVIEWER` | A set of permissions serving a job function |
| Grant or role binding | Granting approval permission to An in project P1 | Who can use the permission, within what scope and conditions |
| Resource scope | Tenant T1, project P1, or a specific order | The set of resources covered by the grant |
| Constraint | Amount limit, validity period, authentication requirement | Conditions limiting a grant or decision |
| Policy | A reviewer cannot approve an order they created | The full evaluation rule to allow/deny |
| Display label | "Approve purchase order" | A human-readable label that can be localized |

Do not use `ADMIN` as the permission code for every action just because an administrative role exists. Nor should you use a permission name to replace the entire policy, such as assuming someone with the `approve` code is always allowed to approve every order.

A complete check may take the form:

```text
Has a matching permission code in an effective grant
    AND the grant covers the right tenant and resource
    AND the grant conditions are satisfied
    AND business invariants are not violated
    => only then is there a basis to allow the action.
```

### 2.1. Stable machine codes, changeable display labels

A permission code should be a controlled identifier that does not depend on translations or current button names. For instance, the code remains unchanged while the Vietnamese label can be updated from "Duyệt đơn" to "Phê duyệt đề nghị mua hàng" for clearer wording.

Do not use administrator-entered labels or frontend-translated strings as keys for permission checks. Two identical labels do not mean two permissions are equivalent; renaming a button does not automatically change the authorization contract.

### 2.2. An OAuth scope is not implicitly an internal permission

Access token scopes can be mapped to internal permissions, but that relationship must be explicitly designed. Do not assume every string in an arbitrary claim is a permission understood and trusted by the resource service.

RFC 6749 defines the scope value as a list of space-delimited, case-sensitive strings defined by the authorization server. It does not dictate which business actions a word like `write` must permit in your system. [RFC 6749, Section 3.3](https://www.rfc-editor.org/rfc/rfc6749.html#section-3.3).

Mapping must also be bound to the appropriate issuer, token audience, and trust context. A code with the same name in another system's token does not automatically carry the same authority.

## 3. Choosing a business-driven naming structure

### 3.1. An illustrative convention

This lesson uses the convention:

```text
<business_namespace>.<resource_type>.<action>

procurement.purchase_order.read
procurement.purchase_order.edit_draft
procurement.purchase_order.submit
procurement.purchase_order.approve
```

This is an example design convention, not a mandatory standard for every framework or product.

The chosen syntax rules are:

- Exactly three components, separated by dots.
- Lowercase ASCII letters, digits, and underscores inside each component.
- Singular resource type name: `purchase_order`.
- The action is a verb or verb phrase with clear business meaning.
- No spaces, wildcards, or resource IDs in the canonical code.
- Exact, case-sensitive matching; only registered codes are accepted.

You may choose `:` or another structure if the system already has an established convention. What matters is that the syntax has a consistent interpretation and semantics that do not shift depending on who writes the check.

### 3.2. Namespaces express a stable business domain

`procurement` indicates the code belongs to the procurement domain. It does not need to contain the current pod name, repository, Java package, or deployment service.

If a microservice is split into two services, the fact that the `approve` permission in the procurement domain keeps the same meaning should not force all grants to be renamed. Conversely, two domains sharing the word `approve` with different effects need sufficiently clear namespaces or resource types to avoid code collisions.

### 3.3. Name after the action, not the HTTP operation

A `POST` request might create a draft, submit for review, approve, or cancel. Using `POST_ORDER` does not tell you which action is permitted.

Similarly, a screen may call multiple endpoints. A permission like `page_order_detail` should not accidentally permit every mutation originating from that screen. If UI navigation permissions are needed, they must be separated from server-side business execution permissions.

## 4. Separating actions with different risks and responsibilities

### 4.1. Illustrative catalog for purchase orders

| Permission code | Capability that may be granted | Must not be inferred automatically |
| --- | --- | --- |
| `procurement.purchase_order.read` | Read the base representation allowed by policy | Reading all sensitive fields or all orders |
| `procurement.purchase_order.read_sensitive_fields` | Supplemental permission to read a defined group of sensitive fields | Permission to read the base object or export all data |
| `procurement.purchase_order.create` | Create a request within the granted scope | Creating on behalf of anyone or self-approving |
| `procurement.purchase_order.edit_draft` | Edit allowed fields in draft state | Editing approved content or changing state arbitrarily |
| `procurement.purchase_order.submit` | Submit a valid draft into the approval workflow | Deciding the approval outcome |
| `procurement.purchase_order.approve` | Perform the approval action when conditions are met | Editing prices, self-approving, or approving across any tenant |
| `procurement.purchase_order.reject` | Record a valid rejection decision | Permission to edit or cancel the object via another action |
| `procurement.purchase_order.cancel_pending` | Cancel while pending according to policy | Canceling an already approved/executed order |
| `procurement.purchase_order.amend_approved` | Initiate/execute a defined post-approval amendment workflow | Retaining approval validity for new content |
| `procurement.purchase_order.export` | Request data export within the permitted scope | Exceeding read scope or exporting additional sensitive fields |

In this convention, `read_sensitive_fields` is a supplemental permission: reading sensitive fields also requires `read` on the same resource and the appropriate field policy. `export` also needs to intersect with the read/export scope of the related resources. Do not rely on the shape of the name to infer those relationships.

### 4.2. "Write" often hides many different actions

`write`, `manage`, `process`, `handle`, or `full_access` may fit a capability that is genuinely defined broadly. However, without a clear description, they easily lump together responsibilities that ought to be separated.

For an approval workflow, at a minimum you need to distinguish intents such as:

```text
Create or edit request
    -> Submit into workflow
    -> Approve or reject
    -> Execute the authorized effect
```

Having permission to request a refund does not mean being allowed to approve or execute the refund. Having permission to edit a draft order does not mean being allowed to approve the order. Using only the name `write` across all steps makes separation of duties hard to verify.

### 4.3. Do not turn names into copies of every dynamic condition

Names such as `approve_under_100m_in_pending_before_5pm` embed many changing facts into the identifier. They create a bloated catalog that is hard to maintain when limits or business hours change.

In the example, `approve` is the stable capability; limits, currency, resource scope, and validity period live in the grant/policy. `edit_draft` is separated because it is a business capability that administrators need to grant differently from post-approval amendments.

The criterion is: do two actions need to be granted, revoked, or audited independently? If yes, they usually require two permissions or two clearly described capabilities. If they differ only in the value of a bounding parameter, a typed constraint with a defined meaning is usually better.

## 5. Separating permission codes from scope and grant conditions

### 5.1. Do not embed resource IDs into the permission catalog

Avoid generating codes such as:

```text
procurement.purchase_order.approve_order_123
procurement.purchase_order.approve_tenant_t1
```

They mix a capability type with a specific grant instance. The catalog will grow with the number of resources, and it becomes difficult to determine whether two grants share the same semantics.

An illustrative grant structure:

```json
{
  "permission_code": "procurement.purchase_order.approve",
  "principal_id": "reviewer-an",
  "scope": {
    "type": "PROJECT",
    "tenant_id": "tenant-t1",
    "project_id": "project-p1"
  },
  "constraints": {
    "max_amount_minor_units": 100000000,
    "currency": "VND"
  },
  "valid_until": "2026-12-01T00:00:00Z"
}
```

This is example data, not a payload that a client is allowed to send to grant itself permissions. Grant management operations must verify the grantor's authority and the limits they are allowed to grant.

`scope` here is the resource scope of an internal grant, which differs from the string `scope` field in OAuth. Using the same word does not mean the two structures are automatically interchangeable.

### 5.2. Conditions must belong to the same matching grant

Suppose a person has:

| Grant | Permission | Scope | Limit |
| --- | --- | --- | --- |
| G1 | `procurement.purchase_order.approve` | Project A | 500 million VND |
| G2 | `procurement.purchase_order.approve` | Project B | 50 million VND |

That person must not take the 500 million limit from G1 and the Project B scope from G2 to approve a 200 million order in B. Sharing the same permission code does not allow arbitrarily combining favorable condition fragments from multiple grants.

With the example's allow-grant model:

```text
There is at least one grant where simultaneously:
    the permission matches exactly
    AND the subject/scope matches
    AND the validity period is active
    AND all constraints of that grant are satisfied.

In addition, all mandatory invariants of the action must still hold.
```

If the system supports explicit deny, the engine's deny-and-allow combination rules must be defined. Do not assume every product shares the same precedence rules, nor infer combination semantics from a permission name prefix.

### 5.3. "Own" must have a defined business meaning

A permission like `edit_own` is clearer than `edit` only when documentation defines what "own" means: the creator, the requester on record, the current assignee, or another relationship.

Changing the current owner must not accidentally erase requester–reviewer history. In many cases it is better to keep the capability code stable and represent the `REQUESTER` relationship or a semantically clear scope type in the grant/policy.

If `own` and `any` are still used as two independent capabilities, the scope of `any` must be stated clearly. It might mean every resource in the granted project, not implicitly every tenant on the system.

## 6. Exact name matching and no implicit permission inference

### 6.1. Do not use substring or prefix checks instead of a permission check

```java
// Wrong: a permission whose name contains this string is not necessarily the permission to check.
boolean allowed = authorityText.contains("purchase_order.approve");

// Wrong unless a safe wildcard/hierarchy model has been explicitly defined.
boolean allowedByPrefix = grantedCode.startsWith("procurement.purchase_order");
```

The codes `approve`, `approve_comment`, and `approve_override` are not implicitly equivalent. An externally supplied string containing the desired name does not become a valid grant either.

Match canonical codes by equality after the grant source has been verified. A syntactically valid code that is absent from the registry is still an unknown code and must not be assigned meaning automatically.

### 6.2. Separators do not create inheritance relationships

Under the convention in this lesson:

```text
procurement.purchase_order.approve
    does not automatically imply procurement.purchase_order.read
    does not automatically imply procurement.purchase_order.reject
    does not automatically imply procurement.purchase_order.edit_draft.
```

If the reviewer role needs read, approve, and reject, list the corresponding permissions explicitly. Any implication relationship, if needed, must be explicitly registered and tested, preserving scope/constraints when deriving permissions. Do not create a hierarchy merely via `split(".")` or string length.

### 6.3. Wildcards can grant actions that do not even exist today

The example's canonical convention does not allow `*`. If another role/policy layer supports wildcards, it must define whether they include future permissions or only a frozen set.

For example, `procurement.purchase_order.*` today might include read and edit draft; when a sensitive new action is added, holders of the wildcard may receive the new permission without a separate grant. Kubernetes RBAC documentation specifically calls out the risk of wildcards automatically covering new resources/subresources/verbs in Kubernetes' model. This is an example of wildcard semantics impact, not a universal rule for every engine. [Kubernetes: Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

One way to accidentally create a wildcard in Java code is using `EnumSet.allOf(Permission.class)` to build a regular business role. Adding a new enum constant will alter that role. Business permission bundles should have explicit lists or an equivalent change-management mechanism.

### 6.4. Do not "auto-fix" similar-looking strings

With the chosen canonical convention, do not automatically trim whitespace, convert all `:` to `.`, lowercase strings, or map near-synonyms across different services.

Inconsistent normalization steps can cause the granting point and the checking point to interpret things differently. If legacy names must be supported, use a controlled alias table with clear targets and a migration deadline, rather than rewriting strings arbitrarily.

Unicode characters that look like ASCII letters must also not be accepted as the same code. Use multilingual display labels for humans; canonical machine codes follow the chosen character set.

## 7. Managing the permission catalog as an owned contract

### 7.1. Names must be accompanied by definitions

An illustrative registry entry:

```yaml
code: procurement.purchase_order.approve
displayNameVi: Phê duyệt đơn mua hàng
resourceType: PURCHASE_ORDER
action: APPROVE
semanticsVersion: 1
owner: procurement
status: ACTIVE
grantableScopes:
  - PROJECT
  - RESOURCE
description: >-
  Allows requesting to record an approval decision on an order within the
  grant scope, when all authorization and business conditions are met.
doesNotImply:
  - procurement.purchase_order.edit_draft
  - procurement.purchase_order.reject
requiredPolicies:
  - resource_scope_match
  - independent_reviewer
  - current_reviewed_content
  - approval_limit
  - valid_source_state
```

This is an illustrative contract. The names in `requiredPolicies` are design references; writing them into YAML does not make the engine enforce them automatically without corresponding implementation and checks.

The registry should help identify unique codes, definition owners, lifecycle statuses, grantable scopes, allowed effects, and what must not be implied. It should not be just a list of names that each service interprets on its own.

### 7.2. Java types help avoid scattered string bugs

Example of a subset of the registry represented as an enum:

```java
import java.util.Arrays;
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;

public enum Permission {
    ORDER_READ("procurement.purchase_order.read"),
    ORDER_EXPORT("procurement.purchase_order.export"),
    ORDER_EDIT_DRAFT("procurement.purchase_order.edit_draft"),
    ORDER_SUBMIT("procurement.purchase_order.submit"),
    ORDER_APPROVE("procurement.purchase_order.approve"),
    ORDER_REJECT("procurement.purchase_order.reject");

    private final String code;

    Permission(String code) {
        this.code = code;
    }

    public String code() {
        return code;
    }

    private static final Map<String, Permission> BY_CODE =
        Arrays.stream(values()).collect(Collectors.toUnmodifiableMap(
            Permission::code, Function.identity()));

    public static Permission fromExactCode(String code) {
        if (code == null) {
            throw new IllegalArgumentException("Unknown permission code");
        }
        Permission permission = BY_CODE.get(code);
        if (permission == null) {
            throw new IllegalArgumentException("Unknown permission code");
        }
        return permission;
    }
}
```

The enum constant name is a Java code detail; the `code()` string is the canonical code in the contract. Do not use `name()` and arbitrarily alter conventions when serializing to tokens or audits.

This snippet only maps exact codes; it does not yet verify who granted the code, the scope, or object-level permissions. Exceptions for unknown codes must be handled by the call path as a safe denial/configuration error before any business effect occurs—never catch the exception and turn it into `ALLOW`.

In large systems, the necessary definitions can be generated from a managed registry to reduce drift between enums, documentation, and the identity provider. Every service must still know the part of the contract it supports; the enum here is only an illustrative subset, not the full catalog from earlier.

### 7.3. The backend decides which permission an action requires

```java
public void approveOrder(ApproveOrderCommand cmd, TrustedActor actor) {
    transactions.executeWithoutResult(tx -> {
        PurchaseOrder order = orders.lockByTenant(
            actor.tenantId(), cmd.orderId());

        authorization.require(
            actor, Permission.ORDER_APPROVE, order);

        businessRules.requireApprovable(actor, order);
        approvals.recordAndApply(cmd, actor, order);
    });
}
```

This is an illustrative application service skeleton; the dependencies are contracts not implemented in this lesson. The required permission is selected by the operation as a constant, not taken from a `required_permission` field that the client could swap for a read permission.

`authorization.require` must check the grant, scope, and constraints; `businessRules` together with the write path protect state, content, and the remaining invariants. A good permission name does not replace those steps.

## 8. Naming patterns that easily distort meaning

| Ambiguous name or usage | Problem | Clearer phrasing direction |
| --- | --- | --- |
| `ADMIN` used as a single permission | Mixes a role with every action | A role with explicitly described permissions and scopes |
| `ORDER_WRITE` | Unclear whether it includes edit, submit, approve, or cancel | Split actions that need independent granting/revocation |
| `button_approve_order` | Ties security to a specific UI element | `procurement.purchase_order.approve` |
| `POST_ORDER` | Ties to an HTTP verb, ignoring business intent | `create`, `submit`, or `approve` per the real operation |
| `order_123_approve` | Mixes a permission type with a single object | Stable permission and structured resource scope |
| `approve_under_500m` | Embeds dynamic parameters into the code catalog | `approve` capability plus amount/currency constraint |
| `approve_admin` | Ties the action to the current role holder | Stable action with separate role mapping |
| `read_all` | Unclear if "all" means all fields, objects, or tenants | Split projections and explicitly defined scopes |
| `delete` shared for archive/cancel/purge | Different effects treated as synonymous | Use the real business verb and define the effect |
| `process` for both request and execution | Easy to bypass approval steps | Split create/request, approve, and execute if needed independently |
| `edit_v2` because the endpoint moved to `/v2` | Mixes transport version with permission meaning | Keep the code if semantics are unchanged; version the API separately |

Longer names are not automatically clearer. A short name with a stable definition that is properly checked is usually better than a multi-word string interpreted differently in different places.

## 9. Permissions, roles, and delegation must change under control

### 9.1. Roles are explicit sets of permissions

For example, a reviewer role might contain:

```text
PURCHASING_REVIEWER
  - procurement.purchase_order.read
  - procurement.purchase_order.approve
  - procurement.purchase_order.reject
```

This is only the capability set. Role bindings still require resource scope and constraints. A role does not automatically grant price-editing rights just because it contains the word `PURCHASING`, nor does it bypass maker–checker simply because a user holds multiple roles.

Adding a permission to a role already used by many people is an effective privilege change. You must review who is affected, which scopes are covered, and whether it breaks separation of duties.

### 9.2. Granting permissions must not become self-privilege escalation

A grant-management capability should not implicitly allow granting every code in the registry to oneself or to others.

Policy must specify which permissions a grantor may delegate, within which scopes, what maximum limits/durations apply, and whether grant-administration rights themselves may be re-granted. Merely naming it `permission_grant.create` does not solve these limits.

In delegation workflows, preserve the identities of both the executor and the represented party according to policy. Changing a permission code string or creating a new role must not be used to evade the rule that requester and reviewer must be independent.

### 9.3. Similar names do not mean interchangeable

If `approve`, `approve_override`, and `approve_emergency` coexist, their differences must be explicitly defined. Do not use a `startsWith("approve")` check to accept all of them as regular permission.

An exception action may require different policies and evidence, yet it must still have a clear scope and accountability. Do not name an exception and then implement it as a shortcut that skips all checks.

## 10. Renaming, splitting permissions, and lifecycle management

### 10.1. Changing labels does not require changing codes

If you are only fixing translations, descriptions, or UI layout, keep the canonical code. Changing a code impacts the identity provider, live tokens, roles, caches, audits, and consuming services; it should not be done merely for stylistic preference.

### 10.2. Truly renaming a code requires a compatibility plan

If a code must be renamed while keeping its semantics unchanged:

1. Document the old–new mapping explicitly and confirm the two capabilities are truly equivalent.
2. Restrict aliases to controlled mapping points; do not let every service normalize names on its own.
3. Track where the old code is granted and used, and update roles/grants and admin UIs.
4. Handle tokens/caches still containing the old code according to the system's validity/revocation mechanism.
5. Set a cutoff for stopping new grants, then stop accepting the old code on schedule.
6. Preserve historical audit interpretability: which code was used and which policy/catalog version applied.

Do not reuse a retired code for a different action. Old audits and unexpired tokens could be misinterpreted.

### 10.3. Splitting a broad permission must not automatically grant all new permissions

Suppose `ORDER_WRITE` previously only allowed editing drafts in practice. When splitting it into `edit_draft`, `submit`, and `approve`, do not map all previous holders to all three.

Reconcile what behavior and authority were actually granted previously. If the old permission was too ambiguous to determine entitlement, clarify or re-grant through the permission governance process. "Backward compatibility" is not a reason to automatically add approval capabilities.

If the old permission genuinely covered multiple actions, narrowing or changing the mapping is also a change that must be governed. Do not simply give it a nicer name and assume the risk has disappeared.

### 10.4. Distinguish capability changes from policy changes

Adjusting a policy while keeping the same action type can keep the permission code and bump the policy version, but the privilege impact must still be assessed. Raising limits, widening scopes, or removing an independence check can all increase effective privilege even when the name does not change.

If the business effect changes significantly, create a new capability or redefine it with a clear migration process. Merely adding a `semanticsVersion` field to the registry without changing how the system checks tokens/grants does not automatically prevent old grants from being used under the new meaning.

A `DEPRECATED` status may allow existing grants to work under the old meaning while blocking new grants. A `RETIRED` status must be properly understood by permission-checking points and denied per policy. Do not just change a badge color on the admin screen.

## 11. Tying permission codes to enforcement, auditing, and testing

### 11.1. Invariants that a permission name cannot replace

Someone holding `procurement.purchase_order.approve` must still be blocked if:

- The order is outside the granted tenant/project/resource scope.
- That person is not independent from the maker per policy.
- The order has not passed a required step or has expired.
- The price/content changed compared to the reviewed version.
- The amount/currency exceeds the matching grant's constraints.

If a request was already committed and the response was lost, retries must use idempotency to return the previous result without recording an extra approval. If two commands race, transactions/versions must protect state. Naming it `approve_once` does not automatically create these guarantees.

The principles of least privilege and fail-safe defaults support adding new actions without unintentionally granting broad privileges. Checks must be enforced, not merely expressed in a permission's label. [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

### 11.2. Audits must record codes and bases, not just labels

Audits can record the required canonical permission, the actual operation, principal, scope/resource, grant or policy version, outcome, and reason code. If aliases exist, store enough information to show how the input was mapped under the contract.

Display labels changing by language should not break searching for the same capability over time. Nor should raw tokens be logged verbatim just to remember which permissions a user held.

Permission caches must consider the canonical code together with principal, scope, resource, and relevant versions/contexts. Changing the catalog or revoking a grant may require invalidation or freshness checks; a right code name does not guarantee a cache is still valid.

### 11.3. Testing semantics matters more than checking whether a string looks nice

| Scenario | Outcome to guarantee |
| --- | --- |
| Syntactically valid but unregistered code | Must not be auto-assigned meaning or allow the action |
| Code with whitespace, wrong case, or lookalike characters | Handled strictly per canonical contract, no silent elevation |
| Has `read`, calls `approve` | Denied without a matching approve grant |
| Has `edit_draft`, calls post-approval action | Draft permission cannot be used to edit approved content |
| Has `approve`, lacks `reject` | Reject is not inferred from name or ungranted role |
| Has `read_sensitive_fields` without object read permission | Cannot read data solely via supplemental field permission |
| Has `export` but object is outside read/export scope | Cannot export out-of-scope resources |
| Grants with the same code in two projects with different limits | Cannot combine scope of one grant with limit of another |
| Sensitive permission added to registry | Legacy business roles do not auto-receive it via enum/wildcard |
| Client swaps `required_permission` to an easier permission | Backend still uses the operation's fixed permission |
| Same code name from an untrusted issuer/audience | Not accepted as a trusted entitlement |
| Label or translation changed | Does not alter effective privileges |
| Alias from old code to new code | Only defined mappings apply, no capability expansion |
| Splitting `write` into multiple actions | Does not auto-grant approve to all legacy holders |
| Retired permission still present in token/cache | Handled per defined current validity, not silently allowed |
| Reviewer is maker or resource is outside tenant | Blocked by object/business policy even if permission code matches |
| Retry of an already committed action | Does not produce additional business effects |
| Policy/registry error or missing configuration | Does not fall back to a default-allow branch |

Tests should verify action outcomes and committed data, not just assert that an enum contains a string. For a denied action, ensure there are no state changes, decisions, outbox events, or unauthorized side effects.

The Java skeletons and structures in this lesson are design illustrations; they have not been run as a complete application.

## 12. Permission catalog design exercise

A system currently has three names: `ORDER_VIEW`, `ORDER_WRITE`, and `ORDER_ADMIN`. Actual features include reading orders, viewing sensitive data, editing drafts, submitting for review, approving/rejecting, exporting reports, and amending after approval.

Complete the following:

1. List the actions that must be granted or revoked independently; name them using a consistent convention.
2. Clearly describe the effect and what permissions must not be inferred for each code.
3. Separate tenant/project/resource scopes and limits from canonical codes.
4. Define the required roles, explicitly listing capabilities and binding conditions.
5. Identify which data shows what actions holders of legacy `ORDER_WRITE` were actually granted; call out mappings that cannot be guessed automatically.
6. Design an alias/deprecation plan, token/cache handling, and preservation of historical audit meaning.
7. Write negative test cases proving that a draft editor cannot approve, a reviewer cannot self-approve, and a grant in one project does not unlock another project.

A good permission name accurately identifies the requested capability and keeps that contract stable over time. Safe design also requires binding codes to scoped grants, enforced policies, and permission-change mechanisms that do not silently expand business authority.
