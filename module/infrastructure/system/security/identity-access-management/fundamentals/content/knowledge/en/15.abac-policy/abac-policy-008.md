# Policy Conflict — Access Policy Conflicts in ABAC

## 1. What Is a Policy Conflict?

An IAM system typically involves multiple policies participating in access decisions: platform, tenant, department, resource, role, and emergency policies. A **policy conflict** occurs when policies with overlapping scopes produce incompatible requirements or outcomes for the same access request.

For example, the learning platform has two rules:

```text
P1: Permit assigned reviewers to publish approved courses.
P2: Deny suspended accounts from performing publish operations.
```

Lan is an assigned reviewer, but her account was just suspended. For the same `course.publish` request, P1 can yield a Permit result while P2 yields Deny. The system must have deterministic combining semantics to reach a final decision; the outcome must never depend on which rule happens to be read first.

In ABAC, policies evaluate subject, resource, action, and possibly environmental attributes. Different attribute combinations mean the same two policies may conflict on one request while not intersecting on another. The model's foundations are presented in [NIST SP 800-162 — Guide to Attribute Based Access Control](https://csrc.nist.gov/pubs/sp/800/162/upd2/final).

One way to represent a request for analysis is:

```text
q = (subject, resource, action, environment)
```

For meaningful comparison of outcomes, policies must evaluate the exact same subject, resource, action, and a defined data context. Two services seeing two different versions of account-state can return different outcomes without the policy expressions themselves contradicting each other.

## 2. Distinguishing Conflicts from Related Phenomena

| Phenomenon | Example | Meaning to analyze |
| --- | --- | --- |
| Effect contradiction | One policy Permits, another Denies the same operation | Needs combining rules and clarified business intent |
| Same-effect overlap | Two policies both Permit the same scope | May be redundant, not necessarily contradictory |
| Shadowing | A broad earlier rule prevents a narrower later rule from being evaluated | Can render exceptions or prohibitions ineffective |
| Coverage gap | No policy applies to a protected operation | Needs explicit default behavior |
| Evaluation error | Unable to read a required attribute | Indeterminate condition, do not treat as inapplicable policy |
| Version skew | Gateway uses old bundle, service uses new bundle | Needs policy distribution and consistency handling |
| Incompatible output requirements | One policy requires masking a field, another demands returning the raw field | Execution constraints must be resolved, not just effect |

Not every overlap must be eliminated. An organization policy and a resource policy may both permit to represent independent grant paths. What matters is knowing how they combine and what revoking one grant path affects.

Nor should policy expressions be patched to mask a data-sync bug. If an account is suspended while one service still caches ACTIVE status, deny-overrides only helps if the service actually observes the fact producing the Deny.

## 3. Evaluation Outcomes Must Be Modeled Clearly

Instead of using only booleans, a model can retain the following outcomes:

| Outcome | Conceptual meaning in this lesson |
| --- | --- |
| Permit | Policy produces a basis to allow the request |
| Deny | Policy produces a basis to refuse the request |
| NotApplicable | Policy produces no applicable decision for the request |
| Indeterminate | Unable to evaluate a deterministic outcome |

The specific application or policy engine must define how outcomes are generated and combined. Do not assume every false condition creates a Deny. For instance, a rule solely for `course.publish` can be inapplicable to `course.read`, rather than prohibiting all read operations.

Missing attributes also do not always share the same semantics. An optional attribute lacking a value might leave a condition unmet; an unreadable required attribute might cause an evaluation error. Attribute contracts and policy languages determine this behavior.

At the enforcement point, distinguish the **policy outcome** from the **final behavior**. In this lesson's design, only a qualifying Permit outcome can allow the request to proceed. Deny, NotApplicable, and Indeterminate all refuse access on their own, yet are kept separate for investigation and operations.

A policy that does not grant permission is not necessarily issuing a prohibition. In RBAC using union, role A lacking `course.publish` does not create a Deny that overrides role B holding that permission. When integrating RBAC into ABAC, outcomes must map accurately to chosen semantics.

## 4. Combining Algorithms Must Be Part of Policy

A policy set is incomplete if it has only conditions without specifying how they combine. Common directions include deny-overrides, permit-overrides, or ordered evaluation.

XACML defines algorithms such as deny-overrides, permit-overrides, and first-applicable. The specification also handles detailed Indeterminate forms; algorithm names do not substitute for full semantics. When using XACML, follow the standard algorithm rather than inferring from names. See [OASIS XACML 3.0 — Combining algorithms](https://docs.oasis-open.org/xacml/3.0/xacml-3.0-core-spec-os-en.html).

In application design, understand the impact of each option:

### 4.1. Prioritizing Deny Outcomes

If an explicit denial must block all grants at the same level, a deny-overrides mechanism can be chosen. For example, a suspended-account restriction designed as a mandatory condition will not be bypassed by an ordinary business role.

However, "Deny takes precedence" does not say enough about evaluation errors. If one policy Permits while the account-status policy errors, the system needs an explicit decision for that combination. Never assume safety merely because the code contains an `if (deny)`.

### 4.2. Prioritizing Permit Paths

A policy set may be designed to accept any of multiple valid delegation paths. Yet if a Permit is allowed to override a Deny intended as a mandatory limit, the combining structure fails to reflect intent.

Do not place tenant limits, account locks, or self-approval bans inside the same group as business grants where an arbitrary broad grant can nullify them. Mandatory conditions may need to be separated into an independent guardrail layer evaluated before grant paths.

### 4.3. Ordered Evaluation

When order participates in semantics, the order must be stable, explicitly stored, and reviewed as part of permission changes. Map iteration order or an unguaranteed database return order is not a business policy.

A rule permitting everyone with the `REVIEWER` role placed before a rule forbidding self-publishing can prevent the forbid rule from ever being reached, depending on the evaluation mechanism. Writing a correct forbid rule inside a structure that never executes still fails to protect the system.

### 4.4. Priority Numbers Carry No Inherent Meaning

A field `priority=100` needs a contract: does a larger or smaller number win, how are ties broken, does Indeterminate halt evaluation, and who may set priorities? If every team invents its own convention, priorities merely move conflicts to a harder-to-see place.

"More specific policy wins" also requires defining specificity. A policy narrow on resource yet broad on subject is not inherently more specific than one narrow on subject yet broad on resource. Do not compare condition string lengths to decide automatically.

## 5. Designing Mandatory Boundaries and Business Grants

An illustrative structure for publishing courses might have two layers:

```text
Mandatory guardrail layer:
    valid subject and account allowed to operate
    tenant and resource within scope
    appropriate course state
    separation-of-duties or other defined constraints

Grant path layer:
    grant via assigned reviewer role
    or an approved scoped task grant

Final permit:
    all mandatory constraints met
    AND grant paths yield a valid permit outcome
    AND attached execution requirements are met
```

Mandatory constraints must not be assumed satisfied simply because no Deny occurred. If a mandatory check fails to load or evaluate, the constraint layer is incomplete.

This is the example's model, not mandatory syntax for every policy engine. The same intent can be expressed via a policy set or other structures if semantics are equivalent and verified.

```mermaid
flowchart TD
    A[Request with verified context] --> B[Check mandatory constraints]
    B --> C{Complete and all conditions met?}
    C -- No --> D[Block request per error or deny contract]
    C -- Yes --> E[Evaluate business policies in right scope]
    E --> F[Combine per defined algorithm]
    F --> G{Valid Permit?}
    G -- No --> D
    G -- Yes --> H[Fulfill mandatory output requirements]
    H --> I{Satisfied?}
    I -- No --> D
    I -- Yes --> J[Execute exact action and resource]
```

If the product has emergency exceptions, define which conditions the exception relaxes and which constraints remain binding. Do not place a global emergency Permit and assume all remaining limits stay intact automatically.

## 6. A Custom Combining Rule for the Example

To illustrate without simulating a full standard, the remainder uses this application rule:

1. If any explicit Deny exists, the outcome is Deny.
2. If no Deny exists but Indeterminate exists, retain Indeterminate.
3. If neither exists and Permit exists, the outcome is Permit.
4. If all outcomes are NotApplicable or the list is empty, the outcome is NotApplicable.

This rule is an example choice. It is not a full implementation of XACML's deny-overrides algorithm. Specifically, the example intentionally preserves any same-level error as Indeterminate when no Deny exists, even if another Permit is present.

| Child outcomes | Combined outcome in example | Let request proceed based solely on this result? |
| --- | --- | --- |
| Permit, Deny | Deny | No |
| Permit, Indeterminate | Indeterminate | No |
| Deny, Indeterminate | Deny | No |
| Permit, NotApplicable | Permit | Only when mandatory constraints and other execution requirements also hold |
| NotApplicable, NotApplicable | NotApplicable | No |
| No outcomes | NotApplicable | No |

Keeping error outcomes separate helps detect a failing attribute source instead of misrecording that policy actively denied. For external users, responses can still be normalized to avoid disclosing sensitive data.

The rule also shows why writing `anyMatch(Permit)` and returning early is unsafe: it can skip a Deny or error that the example's semantics require considering. Short-circuit optimization is valid only when it does not alter the outcome or related enforcement responsibilities.
