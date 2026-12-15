# Policy list

## 1. What problem does a policy list solve?

In this article, **policy list** refers to a list of access control policies or rules that a system manages and feeds into the authorization decision process. This is a way of organizing policies; the name itself does not define a single permission model or evaluation algorithm.

A document management application might need several rules simultaneously:

- Disabled accounts or sessions cannot perform operations.
- Users cannot access documents outside their authorized active tenant.
- Users with read permission can view documents within their granted scope.
- Owners can edit their own documents per product policy.
- Documents under a mandatory retention hold cannot be deleted.

If rules are scattered across multiple controllers, services, and UI components, answering “why was this request permitted?” becomes harder. Gathering them into a structured list helps define scope, conditions, effective states, and testing.

However, **having a policy list is not enough to make a correct decision**. The system must also know which policies apply to the request, how each policy is evaluated, how conflicts are resolved, and how outcomes are enforced in the backend.

After this lesson, learners will be able to:

- Distinguish a policy list from ACLs, roles, and permission relationships.
- Design a rule structure with clear target, condition, and effect.
- Distinguish not applicable, deny, and indeterminate outcomes.
- Select an appropriate combining rule rather than relying arbitrarily on list order.
- Manage versioning, rollout, and auditing of policy changes.

## 2. How do policy lists, ACLs, and permission models relate?

### 2.1. ACLs typically organize permissions around resources

A simple document ACL might contain:

```text
document:DOC-105
  user:lan -> read, edit
  user:nam -> read
```

This list focuses on which subjects hold which permissions on one object. An ACL system may additionally support groups, inheritance, or denies depending on design; do not infer such features from the name “ACL” alone.

A policy list can express broader statements, such as “block deletion of any document under retention hold” or “allow owners to edit documents if in the same tenant and the account is active”. An ACL can serve as one data source evaluated by a policy rather than two mutually exclusive concepts.

### 2.2. Policy organization does not replace the authorization model

A rule can inspect roles, attributes, or relationships:

| Data used by a rule | Example |
|---|---|
| Role or role-bound permission | Users with `document.read` in the tenant may read documents in the corresponding scope |
| Attributes | High-sensitivity documents require an appropriate authentication assurance level |
| Relationships | The user is an owner or editor of the document |
| Environmental conditions | Special operations run only within configured time windows |

Thus, RBAC, ABAC, and ReBAC can all contribute data or derivation logic to the same policy system. Putting rules in a list does not turn them into a new model with implicit semantics of its own.

### 2.3. Rule, policy, and policy set

A design might structure them as:

```text
Policy set: document service access for tenant A
  Policy: mandatory identity and tenant conditions
    Rule: deny when session is no longer active
    Rule: deny when tenant mismatches
  Policy: document operation rights
    Rule: permit read by permission or ownership
    Rule: permit edit by permission or ownership
  Policy: document retention
    Rule: deny delete when retention hold is active
```

Terminology varies across products. In this article’s implementation examples, each list item is a rule with one effect; the whole list is called a policy set.

XACML defines rules, policies, policy sets, and combining algorithms. It is a reference showing why a rule collection needs explicit evaluation semantics, not just an array of data. See [XACML 3.0](https://docs.oasis-open.org/xacml/3.0/xacml-3.0-core-spec-os-en.html).

## 3. What should an item in the list contain?

### 3.1. Target, condition, and effect

A rule can be split into three parts:

```text
Target: which requests fall within this rule's scope?
Condition: within that scope, what condition makes the rule take effect?
Effect: when target and condition match, does the rule permit or deny?
```

Example:

```text
ID: deny-delete-retained-document
Target:
  resource.type = document
  action = delete
Condition:
  resource.retentionHold = true
Effect:
  deny
```

A request to read a document is outside this rule’s target. A request to delete a document without a retention hold matches the target, but its condition fails. In both cases, the rule does not produce an effective deny.

A deny rule does not mean every request failing its condition is permitted. Allowing an action still requires a permit source per the model and all other mandatory conditions.

### 3.2. Metadata for managing policies

Beyond decision logic, a policy registry may track:

| Field | Purpose |
|---|---|
| `id` | Stable identifier, unique within the chosen scope |
| `version` | Identifies the deployed content |
| `scope` | Tenant, service, resource type, or action group |
| `effect` | Permit or deny when the rule applies |
| `target` | Request scope evaluated by the rule |
| `condition` | Condition to check |
| `enabled` or release status | Distinguishes drafts from active policies |
| Effective timestamps | Supports scheduled activation and expiration if needed |
| Maintainer and rationale | Governance accountability, approval, and traceability |

Not every system needs every field. However, every field affecting behavior needs a deterministic meaning. For instance, whether `priority = 1` is highest or lowest must be specified, and it only matters if the combining algorithm actually uses priority.

Disabling a mandatory deny can expand permissions. Thus, an `enabled` field is not a harmless UI toggle; changing it must be governed as a policy change.

### 3.3. Structured configuration example

The following YAML is an illustrative application schema, not a standard configuration for an existing engine:

```yaml
policySetId: document-access
version: "7"
scope:
  service: document-service
combining: conservative-deny-overrides
defaultDecision: deny
rules:
  - id: deny-delete-retained-document
    effect: deny
    target:
      resourceType: document
      actions: [delete]
    condition:
      resourceRetentionHoldEquals: true
  - id: permit-document-read
    effect: permit
    target:
      resourceType: document
      actions: [read]
    condition:
      permissionInSelectedTenant: document.read
```

Conditions must be parsed and evaluated according to the schema. An arbitrary string in YAML does not automatically become a safe or executable expression. Avoid mechanisms that let policy editors execute arbitrary application code just to express conditions.

## 4. Selecting policies applicable to a request

### 4.1. Context is verified input

Before evaluating the list, the system needs at least the subject, resource, and action. Conditions may also require tenant, session status, ownership, current permissions, or sensitivity level.

Data sources must match the meaning of each field:

```text
subjectId       <- server-side authentication layer
selectedTenant  <- request combined with membership check
resourceTenant  <- business data of the exact resource
action          <- server-side endpoint and operation mapping
permissions     <- effective rights in the selected tenant
resourceOwner   <- authoritative relationship or metadata source
retentionHold   <- retention state of the resource
```

A client may send the identifier of the resource it wishes to access, but must not self-assert ownership or inject permissions via headers. A correct policy evaluated on forged context can still grant unauthorized access.

### 4.2. Selection must be complete

A policy-selection step may fetch rules at service-wide, tenant, and resource-type scopes. You must ensure mandatory rules are not omitted due to pagination, stale indexes, or queries that fetch only permit rules.

For example, selecting rules where `tenantId = tenant-a` may miss a system-wide deny if those rules use a different scope. Define how global and local scopes combine before optimizing queries.

A confirmed valid empty list can lead to default deny. Failing to load the list, loading incomplete pages, or not knowing which version is active is an error state; do not treat it as a complete policy set and keep permitting requests from a partial subset.

### 4.3. Visible lists are not enforcement lists

An administrative API may return only the policies a viewer is allowed to inspect or edit. That list is not necessarily complete for the authorization engine.

Never use “list policies visible to current user” as the sole input for controlling that user. The engine needs the policy set selected under the enforcement contract, while the admin UI needs data filtered under administrative permissions.

## 5. Outcomes of individual rules

A single Boolean is usually insufficient to explain important cases. Four outcomes can be distinguished:

| Outcome | Meaning |
|---|---|
| `PERMIT` | Rule is in scope, condition holds, and effect is permit |
| `DENY` | Rule is in scope, condition holds, and effect is deny |
| `NOT_APPLICABLE` | Rule does not apply or condition does not yield an effect under this model |
| `INDETERMINATE` | Cannot be validly evaluated due to missing data, type error, dependency error, or evaluation failure |

For example, `deny-delete-retained-document` can return:

```text
Read document                                   -> NOT_APPLICABLE
Delete document, retentionHold = false          -> NOT_APPLICABLE
Delete document, retentionHold = true           -> DENY
Delete document, failed to read required state  -> INDETERMINATE
```

Do not turn `INDETERMINATE` into `NOT_APPLICABLE` just so other permits can still allow the request, unless the model defines and proves that handling safe. An error in a blocking rule can mask a deny that should have taken effect.

XACML also distinguishes applicable outcomes from evaluation errors; standard algorithms handle them in finer detail, including potential effects during errors. The simple example in this article does not implement full XACML semantics. See [XACML 3.0, Section 7 and Appendix C](https://docs.oasis-open.org/xacml/3.0/xacml-3.0-core-spec-os-en.html).

## 6. Combining multiple rules: a list does not decide who wins on its own

### 6.1. First applicable: order matters

An algorithm may evaluate rules in order and return the first effective outcome. In that case, reordering the list can alter permissions.

For instance, if a read permit is evaluated before a deny blocking disabled users, an implementation that stops at the first permit will skip the later deny. If you choose an order-dependent algorithm, design scopes, priorities, and error behavior carefully; do not treat UI display order as authorization evaluation order unless the contract explicitly says so.

### 6.2. Deny-overrides and permit-overrides

Other models may give priority to an effective deny, or priority to an effective permit. However, saying “deny wins” or “permit wins” alone still leaves error handling and all-not-applicable cases unspecified.

| Question | Must be specified |
|---|---|
| Both permit and deny exist | Which outcome takes precedence? |
| Permit exists but a related rule errored | May execution proceed? |
| No rule applies | What is the default decision? |
| Two rules share the same priority | How are ties broken if order matters? |
| Multiple policy sets or layers exist | How do layers combine? |

Do not assume every IAM product uses the same algorithm. For example, [AWS IAM policy evaluation logic](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_policies_evaluation-logic.html) describes both unions and intersections across policy types in specific contexts, along with the role of explicit denies. You cannot inspect one allow list and ignore constraints from another policy layer.

### 6.3. Conservative algorithm used in the example

The implementation section of this article chooses the rule:

```text
If any effective DENY exists:
    result = DENY
Else if any INDETERMINATE exists:
    result = INDETERMINATE
Else if at least one PERMIT exists:
    result = PERMIT
Else:
    result = DENY by default
```

This is an illustrative deny-overrides algorithm that blocks on unresolved errors, not a full implementation of XACML’s deny-overrides algorithm. It conservatively refuses access in some cases where other models analyze errors more granularly.

The enforcement point proceeds only when the outcome is `PERMIT`. Both remaining outcomes of the combining step block the operation, but they must remain distinct for operations and troubleshooting.

### 6.4. Default deny is not an unconditional deny rule in every model

In the algorithm above, adding a “deny every request” rule at the end of the list makes that rule always take effect, overriding every permit. Placing it last does not make it a fallback because the algorithm does not prioritize list position.

Default deny here is implemented at the combining step when no valid permit exists, not via an unconditional deny competing against other rules. An order-based engine may use a fallback rule by design, but you must not mix the two semantics without adjusting the model.

## 7. Example: document service policy list

### 7.1. Illustrative rule set

Assume each service request has already been mapped to a concrete document. Permissions in the context are effective in the selected tenant, not merged across every tenant the user belongs to.

| ID | Target | Condition producing effect | Effect |
|---|---|---|---|
| P001 | All actions in the service | Unauthenticated, inactive account/session, or invalid membership | Deny |
| P002 | All actions in the service | Selected tenant differs from document tenant | Deny |
| P003 | Delete document | Document has an active retention hold | Deny |
| P101 | Read document | Holds `document.read` or is current owner | Permit |
| P102 | Edit document | Holds `document.edit` or is current owner | Permit |
| P103 | Delete document | Holds `document.delete` | Permit |

Under this choice, an owner can read and edit, but does not automatically gain delete permission. Deletion still requires a separate permission and must not be blocked by a retention hold. This is the example’s policy, not a universal permission set for all resource owners.

Trace several requests:

```text
Lan is owner, same tenant, active session, requests edit:
  P001 = NOT_APPLICABLE
  P002 = NOT_APPLICABLE
  P102 = PERMIT
  outcome = PERMIT

Lan has document.delete, document is under retention hold:
  P003 = DENY
  P103 = PERMIT
  outcome = DENY

Lan has document.read, but document belongs to another tenant:
  P002 = DENY
  P101 = PERMIT
  outcome = DENY
```

`P101` in the last case does not create a cross-tenant bypass because the combined outcome is still blocked by `P002`. This also illustrates why you must guarantee `P002` is actually loaded. Default deny cannot save you from omitting a deny if another permit still matches.

### 7.2. Java example evaluating rules and combining outcomes

The snippet below uses hardcoded predicates to illustrate semantics. It does not parse or execute arbitrary code from YAML, is not a general-purpose policy engine, and does not implement full XACML.

Context must be built by the backend from authoritative sources. Identity, permission, ownership, and retention values must never be trusted merely because the client sent matching field names. The example policy list is constructed by the application, not supplied by the caller.

```java
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.Set;
import java.util.function.Predicate;

public final class DocumentPolicyList {
    public enum Action { READ, EDIT, DELETE }
    public enum Effect { PERMIT, DENY }
    public enum Outcome { PERMIT, DENY, NOT_APPLICABLE, INDETERMINATE }

    public record Request(
            String subjectId,
            String selectedTenantId,
            String resourceId,
            String resourceTenantId,
            String resourceOwnerId,
            Action action,
            boolean authenticated,
            boolean accountActive,
            boolean sessionActive,
            boolean membershipActive,
            boolean retentionHold,
            Set<String> permissions) {
        public Request {
            permissions = Set.copyOf(permissions);
        }
    }

    public record Rule(
            String id,
            Effect effect,
            Predicate<Request> target,
            Predicate<Request> condition) {
        public Rule {
            if (blank(id)) {
                throw new IllegalArgumentException("Missing rule id");
            }
            Objects.requireNonNull(effect);
            Objects.requireNonNull(target);
            Objects.requireNonNull(condition);
        }

        public Outcome evaluate(Request request) {
            try {
                if (!target.test(request) || !condition.test(request)) {
                    return Outcome.NOT_APPLICABLE;
                }
                return effect == Effect.PERMIT ? Outcome.PERMIT : Outcome.DENY;
            } catch (RuntimeException evaluationError) {
                return Outcome.INDETERMINATE;
            }
        }
    }

    public record PolicySet(String version, List<Rule> rules) {
        public PolicySet {
            if (blank(version)) {
                throw new IllegalArgumentException("Missing policy version");
            }
            rules = List.copyOf(rules);
            Set<String> ids = new HashSet<>();
            for (Rule rule : rules) {
                if (!ids.add(rule.id())) {
                    throw new IllegalArgumentException("Duplicate rule id");
                }
            }
        }
    }

    public static Outcome decide(Request request, PolicySet policySet) {
        if (request == null || policySet == null || request.action() == null
                || blank(request.subjectId())
                || blank(request.selectedTenantId())
                || blank(request.resourceId())
                || blank(request.resourceTenantId())
                || blank(request.resourceOwnerId())) {
            return Outcome.INDETERMINATE;
        }

        boolean hasPermit = false;
        boolean hasError = false;

        for (Rule rule : policySet.rules()) {
            Outcome result = rule.evaluate(request);
            if (result == Outcome.DENY) {
                return Outcome.DENY;
            }
            hasPermit |= result == Outcome.PERMIT;
            hasError |= result == Outcome.INDETERMINATE;
        }

        if (hasError) {
            return Outcome.INDETERMINATE;
        }
        return hasPermit ? Outcome.PERMIT : Outcome.DENY;
    }

    public static PolicySet examplePolicySet() {
        return new PolicySet("document-policy-v7", List.of(
            new Rule("P001", Effect.DENY, r -> true,
                r -> !r.authenticated() || !r.accountActive()
                    || !r.sessionActive() || !r.membershipActive()),
            new Rule("P002", Effect.DENY, r -> true,
                r -> !r.selectedTenantId().equals(r.resourceTenantId())),
            new Rule("P003", Effect.DENY,
                r -> r.action() == Action.DELETE, Request::retentionHold),
            new Rule("P101", Effect.PERMIT,
                r -> r.action() == Action.READ,
                r -> r.permissions().contains("document.read")
                    || r.subjectId().equals(r.resourceOwnerId())),
            new Rule("P102", Effect.PERMIT,
                r -> r.action() == Action.EDIT,
                r -> r.permissions().contains("document.edit")
                    || r.subjectId().equals(r.resourceOwnerId())),
            new Rule("P103", Effect.PERMIT,
                r -> r.action() == Action.DELETE,
                r -> r.permissions().contains("document.delete"))
        ));
    }

    private static boolean blank(String value) {
        return value == null || value.isBlank();
    }
}
```

A non-applicable rule produces neither permit nor deny. If `target` returns false, `condition` is short-circuited via `||`. If `target` or `condition` throws a runtime exception, the rule evaluates to `INDETERMINATE`.

The combiner can short-circuit on `DENY` because deny is always decisive in this algorithm. If an error occurs before a later deny, it continues scanning so a deterministic deny can still be returned. Reordering rules does not change the decision under this algorithm when inputs and predicates are pure and deterministic.

In production, evaluation errors need internal traces tied to the rule and version rather than being hidden behind a bare enum. Do not leak exception details or sensitive attributes to callers.

### 7.3. What the illustrative code does not guarantee

`PolicySet` checks for duplicate IDs and copies the list, but it does not verify that the list is complete. A production loader must verify schema, scope, version, and presence of mandatory policies. In the example, `examplePolicySet()` explicitly includes `P001` and `P002`; callers must never be allowed to substitute an arbitrary permit set.

Constructing `Request` with an invalid collection can fail before evaluation. The calling layer must block the dependent operation and handle the error rather than catching it and assigning default permissions.

`List.copyOf` prevents adding or removing elements after construction, but Java predicates can still reference external state. The example uses predicates reading only the captured context. If a predicate performs network calls or reads mutable state mid-evaluation, you must design consistency, timeouts, and error behavior accordingly.

The code also omits conditions such as deleted document states, field-level restrictions, or approval workflows. Those must be added if business rules require them. The example’s permit outcome holds only within the described model scope.

## 8. Policy evaluation and decision enforcement

### 8.1. A policy decision does not block an endpoint by itself

A flow can be structured as follows:

```mermaid
sequenceDiagram
    participant C as Client
    participant E as Enforcement backend
    participant S as Context source
    participant P as Policy decision point
    participant D as Data store
    C->>E: Request to act on resource
    E->>S: Verify identity, permissions, and relevant data
    S-->>E: Context with clear provenance and validity
    E->>P: Context and exact policy set version
    P-->>E: Decision and enforcement metadata
    E->>E: Block if permit conditions are unmet
    E->>D: If permitted, execute authorized operation
    D-->>E: Business result
    E-->>C: Appropriate response
```

If an endpoint calls the evaluator yet continues writing data after a deny, the policy list provides no protection. Enforcement points must sit in the backend across read, write, download, export, and related background paths.

UI checks help user experience, but callers can submit requests directly. OWASP recommends enforcing authorization checks on every relevant request and failing safely when checks fail. See [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

### 8.2. Permits may carry enforcement obligations

A policy may permit viewing data on the condition of masking certain fields or recording a mandatory audit entry. If a system supports conditional outcomes like this, the enforcement point must fulfill them before completing the operation.

Do not tuck mandatory requirements into a note string that an endpoint might ignore. Response schemas and enforcement contracts must separate required obligations from purely explanatory information.

The Java example above returns only a decision and does not implement obligations. If masking, row limits, or audit obligations are needed, extend the interface and test the enforcement path rather than adding a descriptive field to the list.

### 8.3. Bind to the state actually mutated

An edit permit may rely on ownership or tenant of the version being read. If ownership, parent folder, or retention status changes before the write executes, the prior decision may no longer hold.

Depending on business rules, use re-verification, version checks, transactions, or suitable consistency mechanisms to bind the decision to the operation. Capturing the policy version alone is insufficient if the business context changed.

## 9. Managing the lifecycle of a policy list

### 9.1. Policies are privilege-granting configuration

Anyone permitted to edit policies can indirectly grant access to themselves or others. Therefore, policy administration APIs, configuration stores, and release pipelines need dedicated permissions, scope limits, and auditing.

Do not assume a document owner may edit service-wide policies. Nor should a tenant user administrator necessarily be allowed to disable mandatory system-level denies.

If tenants are permitted to customize policies, define clearly whether they can add grants, restrict access, or both. Custom rules must not escape delegated scope via overly broad wildcards or by altering the combining algorithm.

### 9.2. From draft to active version

A release workflow may include:

1. Draft changes with ID, scope, and rationale.
2. Validate schema, attribute types, and combining algorithm.
3. Verify mandatory rules were not removed, disabled, or unintentionally rescoped.
4. Run test suites covering permits, denies, errors, and conflicts.
5. Diff old vs. new decisions against representative requests.
6. Release a complete version and monitor impact.

This is an illustrative workflow; approval rigor must match the authority a change can expand. Clarifying a description has a very different impact from changing an effect from deny to permit.

### 9.3. Load a complete snapshot

Updating individual rules in-place inside live serving memory can expose a request to half the old list and half the new list. One option is validating the complete new version first and atomically swapping the reference to an immutable snapshot in-process.

Each evaluation uses one deterministic policy snapshot. If instances update asynchronously, understand the window during which multiple versions coexist and which requests must wait or verify the newer version.

A manifest or release management mechanism can help verify list completeness. Signatures, if used, verify provenance and integrity under trusted keys; they do not prove the policy content is business-correct or currently authorized for active use.

### 9.4. Rollbacks can also alter permissions

Reverting to an older version can restore a grant or remove a deny added during an incident. Therefore, rollbacks must evaluate the authorization decisions produced by the older version, not merely whether the application boots cleanly.

If the loader fails, the system needs predefined behavior: keep serving a previously accepted snapshot within an allowed grace period, or block operations requiring the updated policy. Do not default to “keep using the old snapshot forever” during an urgent revocation.

## 10. Caching, performance, and audit information

### 10.1. Optimizations must not alter semantics

With many rules, indexing by resource type or action can reduce the items inspected. However, the index must still include all global rules and rules whose scope covers the request.

Do not optimize by stopping at the first permit if the algorithm requires evaluating denies or other errors. A rule shadowed by first-applicable may be valid in an ordered model, yet be a bug if designers assumed deny-overrides.

For timeouts, distinguish “no rule applied” from “evaluation did not finish”. Exhausting an evaluation budget is not evidence permitting access.

### 10.2. Decision caches depend on both policy and context

A cache key with only user and resource can omit action, tenant, policy version, or ownership changes. Read permission cannot be reused for deleting the same document.

Cache design must account for all inputs that actually affect decisions, expiration, and revocation. Bumping the policy version invalidates results under old policies, but does not reflect a newly removed membership if that version stayed constant.

If an operation uses time-based data or dynamic state, cache lifetimes must align with those conditions. An unchanged policy list does not make all past decisions remain valid.

### 10.3. What is needed to explain a decision

A decision record might contain:

```json
{
  "requestId": "req-710",
  "subjectId": "user:lan",
  "tenantId": "tenant-a",
  "resourceId": "DOC-105",
  "action": "delete",
  "policySetVersion": "document-policy-v7",
  "decision": "DENY",
  "decisiveRuleIds": ["P003"],
  "reasonCode": "RETENTION_HOLD"
}
```

If the evaluator short-circuits on a deny, the audit must not claim all rules were evaluated when they were not. It can log the evaluated rules, decisive rules, or an appropriate explain mode.

Do not store tokens, session secrets, or full sensitive attributes solely for debugging. Traces can use controlled identifiers, versions, and reason codes to support investigation.

Policy-change audits and access-decision audits are two separate datasets. During an impact investigation, you need to know both who modified `P003` and which requests `P003` blocked.

## 11. Testing the list and combining algorithm

### 11.1. Testing combining outcomes

Under the illustrative algorithm, the following table must hold consistently:

| Outcomes of evaluated rules | Combined outcome |
|---|---|
| Only `NOT_APPLICABLE`, or valid empty list | Default `DENY` |
| `PERMIT`, with no deny or error | `PERMIT` |
| `PERMIT` and `DENY` | `DENY` |
| `PERMIT` and `INDETERMINATE`, no deny | `INDETERMINATE` |
| `DENY` and `INDETERMINATE` | `DENY` |
| Only errors and non-applicable rules | `INDETERMINATE` |

`NOT_APPLICABLE` is a per-rule outcome; the illustrative `decide` function turns the all-not-applicable case into default deny. Do not conflate that with an explicit deny originating from a specific rule when recording reasons.

### 11.2. Testing business rules and data failures

| Scenario | Expected behavior in the example |
|---|---|
| Owner edits own document, matching tenant, active session | May permit per `P102` |
| Owner tries to delete without `document.delete` | No delete permit |
| Has delete permission while retention hold is active | Deny per `P003` |
| Has read permission but document tenant mismatches | Deny per `P002` |
| Account suspended while still holding permission | Deny per `P001` |
| Client self-asserts ownership | Assertion ignored in favor of authoritative source |
| Blocking rule needs data from a failing source | Does not grant access from another permit under the chosen algorithm |
| Duplicate rule ID in policy set | Caught before the set is used |
| Loader receives only a partial list | Not treated as a verified complete snapshot |
| `P002` omitted from release | Completeness checks block release instead of relying on default deny |
| Unconditional deny added to deny-overrides set | Identified that every request will be blocked |
| Direct endpoint call even though UI hides button | Backend still enforces policy |
| Policy changes mid-evaluation | Request uses deterministic snapshot per contract |
| Authorization context changes after decision before write | Consistency mechanism appropriate to the operation applies |

### 11.3. Verifying algorithm properties

With pure predicates and fixed context, the example algorithm exhibits useful properties:

- Reordering rules does not change the decision outcome.
- Adding a rule that returns `NOT_APPLICABLE` does not change the outcome.
- Adding an effective deny cannot turn an outcome into permit.
- Adding a permit cannot override an effective deny.
- Without a valid permit, the operation is not executed.

These properties do not hold verbatim for first-applicable or models with different semantics. Tests must match the chosen algorithm rather than applying one expectation set to every policy engine.

## 12. Design exercise

An application allows employees to read reports by tenant. The finance group may read financial reports; owners may edit reports they manage; reports under retention hold cannot be deleted. Suspended accounts must be blocked even if prior permissions remain.

Design the policy list and answer:

1. What are the target, condition, and effect of each rule?
2. Which rules are mandatory at service scope, and which may be customized per tenant?
3. When both a permit and a deny take effect, which outcome is chosen?
4. If the retention hold state cannot be read, how is a delete operation handled?
5. How do you detect a missing page of policy data when permit rules are still present in the list?
6. Which decisions must be re-evaluated after changes to ownership, membership, or policy version?
7. What audit records distinguish business denials from loader failures or attribute lookup errors?

A complete answer describes rule contents, completeness of the applicable set, and enforcement of outcomes. A policy list delivers value when every item has clear semantics and the full list has a verifiable evaluation contract.
