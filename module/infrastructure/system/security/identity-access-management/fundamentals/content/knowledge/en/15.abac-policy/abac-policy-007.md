# Policy Combination

## 1. When Multiple Policies Apply, Who Decides the Final Outcome?

A document application has three rules:

- Owners may read their own documents.
- Project members may read documents belonging to the project.
- Users may not access documents of another tenant, except through a specifically designed cross-tenant mechanism.

An is the owner of a document, but the document has been transferred to a tenant An no longer belongs to. The owner policy might produce a permit basis, while the tenant constraint fails. If the system only asks "does any policy allow this?", it can bypass the tenant boundary.

**Policy combination** is combining the results or conditions of multiple rules, policies, or policy groups into one final authorization decision. This involves identifying relevant policies, handling conflicts, ordering if applicable, behavior when policies are missing or evaluation errors occur, and constraints that must be enforced.

Writing each policy correctly in isolation is not enough. How policies are combined can produce a permission system different from what the designer intended.

## 2. Before Combining, Understand Each Component's Outcome

In this lesson's teaching model, a component returns one of four states:

| Outcome | Meaning |
| --- | --- |
| `PERMIT` | Basis to permit exists within the scope evaluated by the component |
| `DENY` | Explicit deny decision per the component's contract |
| `NOT_APPLICABLE` | Component issues no decision for this request |
| `INDETERMINATE` | Unable to evaluate reliably due to missing data or error |

Do not collapse all four into a boolean right at the start. If everything other than `PERMIT` turns into `false`, the aggregation layer cannot distinguish an explicit prohibition, an irrelevant policy, and an error.

### 2.1. Not Granting Differs from Explicit Denying

Consider a granting rule:

```text
Permit read when the caller is the document owner.
```

If the caller is not the owner, this rule may return `NOT_APPLICABLE` under the granting-rule group's contract. It does not necessarily create a global prohibition, because the caller might still receive permission through another delegation mechanism.

Conversely:

```text
Deny reading documents when the account is suspended.
```

When the account is suspended, this is an explicit basis for denial. If the suspension rule is mandatory, a project read-permit rule must not nullify it.

Whether a false condition is represented as `DENY` or `NOT_APPLICABLE` depends on the rule contract and engine. Define this before choosing a combiner. Do not convert a library's result to different semantics just because enum names look similar.

### 2.2. Not Applicable Differs from Unknown Applicability

If a policy applies only to `document:export`, a `document:read` request may fall outside that policy's scope.

If the system fails to load the document's tenant to determine relevant policies, it has not proven the policy is inapplicable. Skipping the policy in that case can drop a protective constraint.

An error in the policy-selection step must also be handled. Accurately evaluating an incomplete set of policies can still yield wrong permission outcomes.

## 3. Distinguishing Mandatory Constraints from Alternative Grant Paths

In the document application, responsibilities can be organized into two groups:

```text
Mandatory constraints:
    active account
    AND valid tenant boundary
    AND required data conditions met

Alternative grant bases:
    is owner
    OR holds delegated permission
    OR holds appropriate business role
```

A permit decision is described by:

```text
All mandatory constraints are met
AND at least one valid grant basis exists
```

Example:

```text
accountActive
AND tenantAllowed
AND (ownerGrant OR delegatedGrant OR projectRoleGrant)
```

The following expression has a different meaning:

```text
(accountActive AND tenantAllowed AND ownerGrant)
OR delegatedGrant
OR projectRoleGrant
```

The last two branches in the second expression can bypass both account status and tenant. This is a combination-structure bug, even when every variable comes from a trustworthy source.

Conversely, using `AND` across all grant bases can also be wrong. Someone delegated to read a document does not necessarily also have to be the owner. Distinguish "all conditions must hold" from "only one accepted grant path is needed."

## 4. Common Combining Approaches

Several names appear commonly in XACML-supporting engines:

| Combining approach | Main idea when no evaluation error occurs |
| --- | --- |
| Deny-overrides | If `DENY` exists, deny takes precedence |
| Permit-overrides | If `PERMIT` exists, permit takes precedence |
| First-applicable | Uses the first applicable result in order |
| Ordered variants | Guarantees evaluation order for corresponding variants |

WSO2 describes these options in its Identity Server policy documentation. Similar names do not guarantee two products share identical error and output contracts. [WSO2 Identity Server 6.1 — Create a new policy](https://is.docs.wso2.com/en/6.1.0/guides/authorization/create-a-policy/).

In XACML 3.0, `only-one-applicable` selects by policy or policy-set target: if no target matches, `NotApplicable`; if multiple targets match, `Indeterminate`. It does not count `Permit` outcomes. The standard also includes `deny-unless-permit`: if `Permit` exists then permit, otherwise deny; and `permit-unless-deny`: if `Deny` exists then deny, otherwise permit. Some algorithms distinguish `Indeterminate{P}`, `{D}`, `{DP}` to preserve information about potential effect had an error not occurred. [OASIS XACML 3.0 — Appendix C](https://docs.oasis-open.org/xacml/3.0/xacml-3.0-core-spec-os-en.html).

The table below uses fully determined decisions, without errors or obligations, to illustrate differences among the first three strategies:

| Ordered outcomes | Deny-overrides | Permit-overrides | First-applicable |
| --- | --- | --- | --- |
| `PERMIT, DENY` | `DENY` | `PERMIT` | `PERMIT` |
| `DENY, PERMIT` | `DENY` | `PERMIT` | `DENY` |
| `NOT_APPLICABLE, PERMIT` | `PERMIT` | `PERMIT` | `PERMIT` |
| `NOT_APPLICABLE, DENY` | `DENY` | `DENY` | `DENY` |
| `NOT_APPLICABLE, NOT_APPLICABLE` | `NOT_APPLICABLE` | `NOT_APPLICABLE` | `NOT_APPLICABLE` |

The table does not replace the engine's full specification. In particular, never add an `INDETERMINATE` row and guess the result solely from the word "deny" or "permit."

### 4.1. Choose Strategy by Business Intent

If tenant rules are mandatory boundaries, do not place them inside a group where any grant may override them. If owner and delegation bases are alternatives, do not force users to satisfy both simultaneously.

An algorithm does not automatically know which rule is a tenant boundary and which is a business exception. That meaning must be expressed through policy structure, administrative scope, and the combining contract.

### 4.2. Deny-by-Default and Deny-Overrides Are Different Choices

Given the outcome set `PERMIT, DENY`, a strategy of "just one permit, if no permit then deny" can still permit. A name mentioning deny-by-default does not prove a specific prohibition will always win.

Conversely, a deny-overrides strategy still needs clear behavior when no component issues a decision. Keeping `NOT_APPLICABLE` internally helps identify missing grant bases; the PEP then allows execution only when the final decision is a valid `PERMIT`.

### 4.3. When Only One Policy Domain Should Match

Suppose an application divides resources into independently administered domains and requires each request to belong to only one domain. When two domains both claim responsibility for a resource, the problem to detect is overlapping administrative scope, not checking which returned permit faster.

In a custom-designed model, domain uniqueness can be verified before evaluating business policies. Do not replace domain checks with counting permit rules; one domain may contain multiple valid permitting rules.

## 5. Evaluation Order Can Change Permissions

Consider a list processed by first-applicable:

```text
1. If role PROJECT_READER is present then PERMIT.
2. If account is suspended then DENY.
```

A suspended user who still holds `PROJECT_READER` could be permitted before the suspension rule is checked. Swapping the two items changes the outcome.

If account status is a mandatory condition, an easier-to-verify design places it in a separate constraint layer rather than depending on a rule's position in a grant list.

If the system genuinely uses order as part of business logic, ordering must be governed as versioned policy data. Do not take order from a `HashMap`, a query lacking `ORDER BY`, or the response arrival order of parallel calls.

An implementation may stop early only when stopping does not alter the outcome contract. Stopping because one grant finished first in wall-clock time is not equivalent to precedence in a designed policy list.

## 6. Union, Intersection, and Policy Trees

Set operations can help discuss permissions in well-scoped cases:

```text
Union of grant sources:    G1 ∪ G2
Intersection of limits:    G ∩ B1 ∩ B2
Subtract denied parts:     G \ D
```

This describes effective permissions for the model under discussion, not a way to replace every multi-state decision with simple set operations.

A combining tree might have this structure:

```mermaid
flowchart TD
    A[Final decision] --> B[All mandatory constraints met]
    A --> C[Grant basis group]
    B --> D[Active account]
    B --> E[Valid tenant]
    B --> F[Data limits]
    C --> G[Owner]
    C --> H[Delegated]
    C --> I[Business role]
```

In the example tree, constraints combine via intersection; the grant group needs at least one accepted basis. Flattening all nodes and applying a single `OR` changes semantics.

A product example is AWS IAM: its evaluation logic documentation distinguishes combining some permission sources via union from restricting permissions with permissions boundaries or organization policies in described contexts. Explicit deny also plays a specific role. Details depend on policy type, principal, and access context; a single-line formula cannot cover every AWS request. [AWS IAM — Policy evaluation logic](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_policies_evaluation-logic.html).

Do not infer that child-tenant policies automatically override every organization-level policy, or vice versa. Governance hierarchy and precedence relationships must be designed or read accurately from the platform in use.

## 7. Evaluation Errors Need Their Own Contract

### 7.1. Do Not Turn Errors into Not Applicable

Suppose a document read grant returns `PERMIT`, while the suspended-account policy fails to load data. If an adapter turns the error into `NOT_APPLICABLE`, the aggregation layer might continue permitting.

When a constraint is mandatory, the system must prove that constraint was checked and passed. Receiving no result, missing data, and having no protective policy are not three ways to say "passed."

In this lesson's conservative model, an unresolved error in a relevant component will not produce `PERMIT`. This is an application design choice, not the default behavior of every engine.

### 7.2. An Engine May Handle Errors Differently from the Application Model

Cedar uses deny-by-default and lets a satisfied `forbid` take precedence over `permit`. At the same time, a policy encountering an error is skipped from combination, while the error is placed in diagnostics. Applications can inspect diagnostics and apply a more conservative decision if their contract requires it. [Cedar — How authorization works](https://docs.cedarpolicy.com/auth/authorization.html).

Consequently, a requirement that "mandatory constraint errors must block access" must be implemented to fit the actual engine. One cannot look at an algorithm label or a final allow result and assume all protective checks succeeded.

### 7.3. Distinguishing Decisions from Operational Reasons

An account determined to lack permission and a request blocked due to a policy store error are both blocked, yet operational remediation differs.

The system should retain info on the failing policy, missing data type, versions, and related request. Do not fix infrastructure errors by adding broad grants or removing constraints from the policy set.

## 8. Java Example: Combining Mandatory Constraints and Grant Groups

The Java 17 example below intentionally defines a custom contract:

1. There is a manifest of mandatory constraint IDs managed by server configuration.
2. The constraint results set must match the manifest; missing or extra IDs are configuration/data errors.
3. Every constraint must return `PERMIT`; `NOT_APPLICABLE` here is insufficient to proceed.
4. The grant group prioritizes `DENY`, then error, then `PERMIT`; if no basis applies, `NOT_APPLICABLE`.
5. The PEP executes only when the final decision is strictly `PERMIT`.

The code only aggregates already-evaluated results for the same request and appropriate snapshot. It does not implement XACML, load policies, handle obligations, or verify attribute sources.

```java
import java.util.List;
import java.util.Map;
import java.util.Set;

public final class PolicyCombinationDemo {
    enum Decision {
        PERMIT, DENY, NOT_APPLICABLE, INDETERMINATE
    }

    static Decision combineRequiredGates(Set<String> requiredIds,
                                         Map<String, Decision> results) {
        if (requiredIds == null || requiredIds.isEmpty() || results == null) {
            return Decision.INDETERMINATE;
        }
        for (String id : requiredIds) {
            if (id == null || id.isBlank()) {
                return Decision.INDETERMINATE;
            }
        }
        if (!results.keySet().equals(requiredIds)) {
            return Decision.INDETERMINATE;
        }

        boolean incomplete = false;
        for (String id : requiredIds) {
            Decision decision = results.get(id);
            if (decision == Decision.DENY) {
                return Decision.DENY;
            }
            if (decision != Decision.PERMIT) {
                incomplete = true;
            }
        }
        return incomplete ? Decision.INDETERMINATE : Decision.PERMIT;
    }

    static Decision combineGrantPolicies(List<Decision> decisions) {
        if (decisions == null) {
            return Decision.INDETERMINATE;
        }

        boolean sawPermit = false;
        boolean sawError = false;
        for (Decision decision : decisions) {
            if (decision == Decision.DENY) {
                return Decision.DENY;
            }
            if (decision == null || decision == Decision.INDETERMINATE) {
                sawError = true;
            }
            if (decision == Decision.PERMIT) {
                sawPermit = true;
            }
        }

        if (sawError) {
            return Decision.INDETERMINATE;
        }
        return sawPermit ? Decision.PERMIT : Decision.NOT_APPLICABLE;
    }

    static Decision combine(Set<String> requiredIds,
                            Map<String, Decision> gateResults,
                            List<Decision> grantResults) {
        Decision gates = combineRequiredGates(requiredIds, gateResults);
        if (gates != Decision.PERMIT) {
            return gates;
        }
        return combineGrantPolicies(grantResults);
    }

    static boolean mayExecute(Decision decision) {
        return decision == Decision.PERMIT;
    }

    public static void main(String[] args) {
        Set<String> required = Set.of("account-active", "tenant-boundary");
        Map<String, Decision> passingGates = Map.of(
                "account-active", Decision.PERMIT,
                "tenant-boundary", Decision.PERMIT);

        System.out.println(combine(required, passingGates,
                List.of(Decision.PERMIT, Decision.NOT_APPLICABLE)));
        System.out.println(combine(required, Map.of(
                "account-active", Decision.PERMIT,
                "tenant-boundary", Decision.DENY),
                List.of(Decision.PERMIT)));
        System.out.println(combine(required, Map.of(
                "account-active", Decision.PERMIT),
                List.of(Decision.PERMIT)));
        System.out.println(combine(required, passingGates,
                List.of(Decision.PERMIT, Decision.INDETERMINATE)));
        System.out.println(combine(required, passingGates,
                List.of(Decision.NOT_APPLICABLE, Decision.NOT_APPLICABLE)));
    }
}
```

Expected output:

```text
PERMIT
DENY
INDETERMINATE
INDETERMINATE
NOT_APPLICABLE
```

The third case is missing the `tenant-boundary` result. If the code merely looped over available results and saw all were permit, it would let a skipped check pass. Checking against the manifest catches that flaw.

The manifest must come from authoritative configuration, not a list chosen by the client. For conditional constraints, the server must compute the exact set of IDs required for the current action and resource before calling the combiner. Evaluation data should also be an immutable snapshot to avoid changes during aggregation.

An unmatched grant must return `NOT_APPLICABLE` under the example's contract, rather than returning `DENY` simply because it does not grant permission. A genuine `DENY` in the grant group blocks other grants. This is a semantic choice that must be maintained across all adapters.

`INDETERMINATE` in this code does not track error variants with differing potential effects. Therefore, do not use this function as a substitute for an XACML engine's standard algorithm.

## 9. The Same Policy Can Be Combined Incorrectly in Implementation Languages

In a declarative language, multiple definitions with the same name may act as alternative paths, while multiple conditions inside one rule body act conjunctively. Understand the language's exact semantics, not merely file layout.

Rego example using the `if` syntax:

```rego
package example.combination

default allow := false

allow if {
    input.guardrails_ok == true
    input.owner_grant == true
}

allow if {
    input.guardrails_ok == true
    input.delegated_grant == true
}
```

In the example, both grant paths require `guardrails_ok`. Adding a new `allow` definition that checks only `delegated_grant` creates another path bypassing that constraint.

Input values here must be computed and verified by the server; do not let the client self-assert `guardrails_ok=true`. This is a logic representation example, not a production integration or multi-state error model. [OPA — Policy Language](https://www.openpolicyagent.org/docs/policy-language).

Extracting constraints into a shared helper can reduce duplication, yet you still must verify every grant path goes through that helper. Renaming files or moving rules to another module does not automatically raise their priority.

## 10. Combining Decisions Must Also Preserve Attached Constraints

One policy may permit reading with a requirement to mask fields. Another policy may restrict time or record sets. Taking only a boolean `allow=true` and dropping those limits can make effective execution broader than the evaluated decision.

A design must determine:

- Where are global mandatory requirements applied?
- Which conditions are attached to a specific grant path?
- When multiple valid grants exist, which path does the system pick or how are conditions combined?
- If two requirements are incompatible, what is the result?
- If the PEP cannot fulfill a mandatory requirement, is the operation halted?

There is no universal rule that simply concatenating every obligation of every policy is right. For example, an owner grant allowing full viewing and a delegated grant allowing only masked viewing need an explicit contract on which permission path is used. Conversely, an organization-wide mandatory data restriction must not lose effect because another grant path was chosen.

In a custom-designed application model, you can require all mandatory constraints to be retained and block if unfulfilled. If using an engine with its own obligation mechanism, follow that mechanism instead of stitching outputs together by intuition.

## 11. Exceptions Must Have Scope and Authority

A special rule like `if admin then PERMIT` placed at a high level can accidentally override every constraint. If an admin is only supposed to provide support within one tenant, that rule expands permissions beyond their duty.

When an exception is genuinely needed, describe clearly:

```text
Which action is the exception for?
Which resource types and scopes does it apply to?
Who may request it and who may approve it?
What expiration and activation conditions apply?
Which constraints remain mandatory?
Which conditions may be intentionally overridden?
```

For example, cross-tenant support can be a dedicated delegation path with target tenant, purpose, and specific expiration. It should not appear haphazardly as an `OR admin` branch inside every document policy.

Users permitted to author application- or tenant-level policies should also not be able to override organization-level combining order or algorithms if that lies outside their authority. Managing combiners is a permission-administration capability.

## 12. Consistency, Caching, and Decision Traces

### 12.1. Outcomes Must Refer to the Same Request

Do not combine a permit for `document:read` with a tenant check for a different document and use it for export. Outcomes must bind to the exact subject, action, resource, and relevant context.

If policies and attributes change mid-evaluation, a snapshot or version contract is needed to avoid mixing inconsistent states. A policy permitting only draft documents must not combine with metadata that already transitioned to approved without proper handling.

### 12.2. The Policy Set Is Part of Cache Keys and Validity

Cached final results can become wrong when a new deny is added, the algorithm changes, ordering changes, or the constraint manifest changes, even though user identity stays unchanged.

Account for policy set version, combining structure, relevant attribute data, and revocation requirements. Do not use `subjectId` alone as the key for all decisions.

Using old policies when new policies cannot be fetched must follow designed validity and freshness contracts. Never silently drop unfetchable policies and treat the remaining subset as complete.

### 12.3. Logs Must Explain How Combination Occurred

An illustrative event:

```json
{
  "requestId": "req-840",
  "subjectId": "user-an",
  "action": "document:read",
  "resourceId": "doc-42",
  "policySetVersion": "documents-v8",
  "combiner": "required-gates-and-conservative-grants-v1",
  "gateResults": {
    "account-active": "PERMIT",
    "tenant-boundary": "DENY"
  },
  "grantResults": {
    "owner-grant": "PERMIT",
    "delegated-grant": "NOT_APPLICABLE"
  },
  "finalDecision": "DENY",
  "reasonCode": "REQUIRED_GATE_FAILED"
}
```

The combiner name in the example is an application-designed contract. Preserving component outcomes helps explain why a grant existed while the request was still blocked.

Full tokens or sensitive attribute data do not need to be logged. Aggregators may short-circuit for decisions, but if auditing requires full diagnostics, collection mechanisms must be designed accordingly rather than expecting unexecuted policies to log themselves.

## 13. Testing Algorithms and Policy Structure

| Scenario | What to verify |
| --- | --- |
| Both permit and deny in the same group | Outcome matches chosen strategy |
| All components not applicable | No new permissions appear at PEP |
| All constraints pass, but no grant | Operation not executed |
| Grant exists, but a mandatory constraint is missing | Not passed through due to incomplete result set |
| Grant exists, but constraint errors | Handled per exact error contract |
| One non-matching grant | Not misinterpreted as a global prohibition |
| Add new grant path | Does not bypass mandatory constraints |
| Change list order | Changes result only when algorithm semantics depend on order |
| Two governance domains overlap target | Detected per designed domain rules |
| Change combiner while keeping policies | Verify impact on prior requests |
| Missing policy or component outcome | Remaining subset not assumed complete |
| Mandatory obligation cannot be executed | Does not return data broader than evaluated permission |
| Cache holds result from before adding restriction | Meets update and revocation contract |
| Components return outcomes for different actions or resources | Not combined into one valid permit |

For the custom combiner in Section 8, invariants can be defined:

- Adding a `DENY` to the grant group cannot turn the outcome into `PERMIT`.
- A mandatory constraint not returning `PERMIT` cannot be compensated by adding grants.
- Permuting outcomes within the grant group does not alter the final decision.
- A constraint set missing an ID is never treated as fully checked.
- An empty grant set never generates permission.

These are invariants of the example contract, not default properties of every engine. For an order-dependent combiner, tests must prove order is preserved and precedence rules actually sit in the right positions.

Beyond testing the combiner, test policy selection and the PEP. A correct combining function cannot protect an endpoint that bypassed authorization or selected only permitting policies while omitting restrictive ones.

## 14. Scenario Exercise

A development team has two independent policies:

```text
Policy A: owners may read documents.
Policy B: suspended accounts may not read documents.
```

Originally, the team checked B before A using an ordered list. While optimizing performance, they ran both policies in parallel and returned whichever result finished first. Policy A is usually faster because it only compares IDs; policy B has to look up account status.

Identify why this change can cause wrong permissions and where adjustments are needed.

### Analysis Hints

The first result to finish is execution-time order, not policy precedence order. If A returns permit before B determines the account is suspended, the system can open access without finishing evaluation of a mandatory constraint.

Define the business contract: account status is a required condition, while ownership is a grant basis. Parallel evaluation is fine if the aggregation layer still waits for sufficient required evidence and decides per that contract. Execution optimizations must not change combining semantics.

If account status cannot be retrieved, the system must handle it per the chosen error contract, preserve operational reasons, and never treat B as irrelevant. Tests must observe both the final decision and whether data is returned before the decision completes.

## 15. References

- [OASIS XACML 3.0 Core Specification](https://docs.oasis-open.org/xacml/3.0/xacml-3.0-core-spec-os-en.html): standard definitions of combining algorithms and extended error states.
- [WSO2 Identity Server 6.1 — Create a new policy](https://is.docs.wso2.com/en/6.1.0/guides/authorization/create-a-policy/): examples of combining options in a policy-implementing product.
- [AWS IAM — Policy evaluation logic](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_policies_evaluation-logic.html): example distinguishing how multiple policy types combine in an IAM platform.
- [Cedar — How authorization works](https://docs.cedarpolicy.com/auth/authorization.html): Cedar's combining rules and error handling.
- [Open Policy Agent — Policy Language](https://www.openpolicyagent.org/docs/policy-language): rule semantics, defaults, and Rego expressions.
