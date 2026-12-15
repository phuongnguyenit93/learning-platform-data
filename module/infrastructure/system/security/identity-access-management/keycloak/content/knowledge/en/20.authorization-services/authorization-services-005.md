# Aggregated Policies and Result Combination Strategies

## 1. A Correct Set of Policies Does Not Guarantee a Correct Decision

A sensitive action usually must satisfy multiple conditions. For example, an invoice approver must have review capability, the call must come from an accepted application, and the processing time must fall within the allowed range.

Each individual policy may check its own condition accurately, yet the system still grants permissions wrongly if the way results are combined is inappropriate. When the business requires "has review permission **and** within allowed hours", using a "only one condition needs to pass" strategy opens unintended permissions.

In Keycloak Authorization Services, distinguish:

- **Individual policy:** evaluates a single condition or condition group depending on the policy type used.
- **Aggregate policy:** references other policies and combines their results into a reusable policy.
- **Decision strategy:** the rule used to combine results at an evaluation layer.
- **Policy logic:** the choice of interpreting the result using positive or negative logic.

This lesson focuses on translating business requirements into a clear decision tree, choosing the right strategy at each layer, and proving that mandatory conditions cannot be bypassed by a broader permit branch.

## 2. From Business Sentence to Logical Expression

Consider the requirement for the `approve` scope of the invoice API:

> The user holds the reviewer role or belongs to the senior finance group; at the same time, the call must come from an accepted client and occur within the allowed time window.

Let the conditions be denoted:

| Symbol | Meaning |
| --- | --- |
| `R` | Has the appropriate reviewer role |
| `G` | Belongs to the configured senior finance group |
| `W` | Within the allowed time window |
| `C` | Client context meets the configured condition |

Desired expression:

```text
(R OR G) AND W AND C
```

Parentheses matter greatly. The following expression has a different meaning:

```text
R OR (G AND W AND C)
```

With the second expression, someone holding `R` can be permitted even without satisfying `W` or `C`. That can become a control bypass that the configurator did not intend to create.

Writing "must have the reviewer role or senior group and be on time" in documentation easily causes ambiguity. Before configuring, write conditions using explicit AND, OR, and parentheses, then agree on permitted and forbidden examples.

Tenant boundaries, invoice status, and the rule that the creator cannot self-approve still must be enforced where trusted data resides. If there are no suitable policies evaluating them in Keycloak, the API must check them. Do not treat the expression above as the complete business control if the requirement includes other conditions.

## 3. An Aggregate Policy Is a Node in the Decision Tree

The example can be organized into two aggregate policies:

```text
A-eligible-approver
  Strategy: Affirmative
  Children:
    P-has-approver-role
    P-in-senior-finance-group

A-approval-preconditions
  Strategy: Unanimous
  Children:
    A-eligible-approver
    P-within-approval-window
    P-accepted-client
```

Then, the permission for the `approve` scope references `A-approval-preconditions`.

```mermaid
flowchart TD
    PERM[Permission: approve invoice] --> ALL[Aggregate: approval preconditions\nUnanimous]
    ALL --> ANY[Aggregate: eligible approver\nAffirmative]
    ANY --> R[Reviewer role]
    ANY --> G[Senior finance group]
    ALL --> W[Within time window]
    ALL --> C[Accepted client]
```

An aggregate policy does not determine which invoices are protected. The permission remains the place that connects policies to the appropriate resource or scope.

Naming aggregates after their business meaning helps readers recognize their roles. A name like `approval-preconditions` is clearer than `policy-03`, though a good name does not replace checking the actual strategy and child policies.

Do not create reference cycles between aggregates. A directed acyclic graph or tree of dependencies is easier to evaluate, test, and manage. Do not design around error-handling behavior when cyclic configurations are rejected by the system.

## 4. Affirmative: One Permit Result Is Enough

At an aggregation layer using `Affirmative`, at least one child policy permitting can produce a permit result at that layer.

With two policies `P1` and `P2`:

| `P1` | `P2` | Affirmative |
| --- | --- | --- |
| Deny | Deny | Deny |
| Permit | Deny | Permit |
| Deny | Permit | Permit |
| Permit | Permit | Permit |

This strategy suits **valid alternative paths**. For instance, holding a reviewer role or belonging to an accepted group both satisfy the eligibility condition.

It is unsuitable for joining simultaneously mandatory conditions. If "has role" and "within time window" are joined by `Affirmative`, someone outside the time window can still be permitted via the role.

One child policy returning deny does not mean it vetoes the remaining policies. Therefore, do not attach a policy named `block-outside-hours` into an `Affirmative` set and assume it can block every other permit branch.

## 5. Unanimous: All Participating Conditions Must Permit

`Unanimous` is appropriate when every participating policy at that layer is a mandatory condition.

| `P1` | `P2` | Unanimous |
| --- | --- | --- |
| Deny | Deny | Deny |
| Permit | Deny | Deny |
| Deny | Permit | Deny |
| Permit | Permit | Permit |

In the example, `A-approval-preconditions` requires:

```text
Eligible AND right time AND right client
```

A single unsatisfied condition must cause this aggregation node to deny.

However, merely setting one aggregate to `Unanimous` does not prove the final decision cannot be bypassed. If another permission or an outer combination layer still permits through a broader path, the final request can yield a different outcome.

Nor should you stuff every condition of every business flow into a single shared aggregate. Mandatory conditions for `approve` do not necessarily apply to `read`. Reuse should follow business semantics and action scope.

## 6. Consensus: Permits Must Outnumber Denies

With `Consensus`, the number of permitting policies must be strictly greater than the number of denying policies at that aggregation layer. On a tie, the result does not become permit.

With three policies:

| Permits | Denies | Consensus |
| --- | --- | --- |
| 0 | 3 | Deny |
| 1 | 2 | Deny |
| 2 | 1 | Permit |
| 3 | 0 | Permit |

With four policies, two permits and two denies is a tie; to permit, at least three permit results are needed.

This strategy only fits when the business genuinely accepts majority voting. It does not replace mandatory conditions. If "correct tenant" is mandatory, do not put that condition into a vote where two other conditions could outvote it.

### Counting Policies Does Not Mean Counting Independent Evidence

If three policies all check nearly equivalent roles, they are not necessarily three independent sources of evidence. Adding equivalent policies can alter a majority outcome without increasing decision assurance.

For example, two role-based policies coming from the same administrative source both permit, while a mandatory time condition denies. `Consensus` could permit by a 2–1 margin, even though the business intended out-of-hours access to be blocked.

### Nested Aggregates Are Computed Layer by Layer

Suppose `A1` aggregates five child policies and returns deny. At the outer layer, `A1` contributes only its own single result, not automatically five deny votes.

```text
A-final uses Consensus:
  A1 -> Deny
  P6 -> Permit
  P7 -> Permit

Result at A-final: Permit
```

Do not compute majority by flattening every leaf policy across the entire tree. Evaluate bottom-up according to the actual structure.

## 7. Positive Logic and Negative Logic

Positive logic preserves the policy's outcome meaning; negative logic inverts the outcome meaning per that policy's mechanism.

Example using a group:

```text
P-member-of-blocked-approvers
  Condition: belongs to group blocked-approvers
  Positive logic:
    In group     -> Permit for this policy's result
    Not in group -> Deny
```

A group name containing the word `blocked` does not make the result automatically become deny. The policy is checking membership; when the condition holds, its positive outcome is true.

To express "not in the blocked group", appropriate negative logic can be used:

```text
P-not-blocked
  Base condition: belongs to group blocked-approvers
  Negative logic:
    In group     -> Deny
    Not in group -> Permit
```

Then, if the requirement is to be eligible **and** not blocked:

```text
A-final uses Unanimous:
  A-eligible-approver
  P-not-blocked
```

If `Affirmative` is used for these two policies, someone who is blocked yet eligible can still be permitted by the other branch.

### Negating an Aggregate Changes the Entire Expression

With positive logic:

```text
A = P1 AND P2
```

If the aggregate's result is negated:

```text
NOT (P1 AND P2)
```

This expression is equivalent to:

```text
(NOT P1) OR (NOT P2)
```

It differs from "neither condition holds":

```text
(NOT P1) AND (NOT P2)
```

Therefore, placing negative logic on a leaf policy and placing it on an aggregate are two different changes. When using negation, rewrite the full expression and test edge cases; do not rely solely on policy names.

## 8. Multiple Result-Combination Layers Exist

A decision can pass through the following layers:

| Layer | What is being combined? | Question to verify |
| --- | --- | --- |
| Aggregate policy | Results of child policies | Does AND, OR, or majority match the business requirement? |
| Permission | Policies linked to the permission | Does any policy create an unintended alternative permit path? |
| Resource server | Relevant permissions evaluated per configuration | Can a broad permission cause the final result to permit? |
| API enforcement point | Authorization result with token checks and business conditions | Does the API actually enforce all mandatory conditions? |

Option display and exact behavior must be checked against the deployed version. Do not assume a single `Decision Strategy` field applies to the entire tree.

Example of a control-bypass grant path:

```text
Permission A: approve on invoice
  Policy: eligible AND on time
  Result: Deny

Permission B: broad permission applying to the same request
  Policy: all users in employees group
  Result: Permit
```

If the permission-combination layer permits based on one approving result, Permission B can make the request succeed even though Permission A denied it.

The fix is not merely renaming or adding a deny policy into Permission A. You must identify all permissions applicable to the resource and scope, then narrow or remove redundant grant paths.

Pay particular attention to permissions applying by resource type, shared scopes, default resources, or initial sample configurations. They can silently participate in requests that the configurator thought went through only one dedicated permission.

## 9. Workflow for Building a Policy Tree

### Step 1: Write the Access Contract

State clearly the subject, resource, scope, and mandatory conditions. Example:

```text
Resource server: invoice-api
Scope: approve
Object: requested invoice
Conditions in policy tree: (R OR G) AND W AND C
Business conditions in API: correct tenant, permitted status,
                            no separation-of-duties violation
```

You must specify which parts are checked in Keycloak and which stay in the API. A blank cell in a document must not be assumed to be automatically checked by the system.

### Step 2: Standardize Leaf Policies

Each leaf policy should have an easily verifiable meaning. For instance, `P-within-approval-window` only represents the allowed time range; it does not simultaneously mean "on time or administrator".

Inspect the inputs for each policy type:

- Which realm or client are roles drawn from; are composite roles or inheritance involved?
- Which groups are referenced, and how is subgroup membership handled in the configuration?
- Under what setting is time evaluated, including which start and end boundaries?
- How is the client in the evaluation context identified; is it the expected caller identity?

Do not trust role, group, or client values self-submitted by the caller in arbitrary JSON. Authorization context must be constructed from verified data and authoritative sources.

### Step 3: Create Aggregates by Semantic Group

Create an OR aggregate for alternative ways to meet eligibility. Create an outer AND aggregate for mandatory conditions. Choose strategies explicitly rather than relying on defaults that others might interpret differently.

Keep the tree just deep enough to express the requirement. An overly deep tree makes it hard to trace which branch permitted and increases the risk of misjudging the impact of a change.

### Step 4: Connect Aggregates to Scoped Permissions

Select the corresponding resource or resource type, scope, and policy. Ensure a permission for `read` is not accidentally used as grounds for `approve`.

Review other permissions that may also apply, including configurations created by default. Do not look only at the permission you just created.

### Step 5: Verify the API Enforcement Path

The API must validate the token or decision response per the integration contract, check the exact resource and scope, and enforce the result. An account or token with permission for another invoice must not be usable to approve the current invoice.

The enforcement mode must suit the protected resource. Do not leave a permissive mode or error-handling branch allowing requests through without a valid decision.

## 10. Test Matrix for Nested Expressions

For `(R OR G) AND W AND C`, the following cases clarify each condition:

| `R` | `G` | `W` | `C` | Expected | What is proven |
| --- | --- | --- | --- | --- | --- |
| No | No | Yes | Yes | Deny | Missing all eligibility paths |
| Yes | No | Yes | Yes | Permit | Role is a valid path |
| No | Yes | Yes | Yes | Permit | Group is a valid alternative path |
| Yes | Yes | Yes | Yes | Permit | Satisfies all condition groups |
| Yes | No | No | Yes | Deny | Role does not bypass time limit |
| No | Yes | No | Yes | Deny | Group does not bypass time limit |
| Yes | No | Yes | No | Deny | Role does not bypass client limit |
| No | Yes | Yes | No | Deny | Group does not bypass client limit |
| Yes | Yes | No | No | Deny | Both eligibility paths passing is still insufficient |

This is a representative matrix, not the full truth table. For a small tree, you can enumerate the full truth table to avoid omissions. For larger trees, still ensure every mandatory condition has at least one case where it fails while all other conditions pass.

Additional tests:

- Add a child policy to an aggregate and confirm it changes the outcome according to the intended semantics.
- Change membership, inherited roles, or client configuration and test with the new context.
- Access a different resource, different scope, and different tenant.
- Test before, right at the boundary of, and after the allowed time range.
- Test cases with no matching permission, misconfigured policy, or decision service unavailable.
- Test direct API access paths, not only UI flows.

A case that should be forbidden yet succeeds in returning data or mutating state via the API is an authorization bug, even if the individual policy evaluator reports deny.

## 11. Diagnosing Unexpected Outcomes

### Individual Policy Is Correct, but Permission Permits Wrongly

Check the list of linked policies and the permission's strategy. Another policy may be permitting via OR.

### Aggregate Denies, Yet Request Succeeds

Find all permissions applying to the resource and scope. Inspect the permission-combination layer, stale permission tokens, caches, and the API enforcement point. The request may have taken a path that did not use the observed decision.

### Someone with a Role Is Unexpectedly Permitted

Expand composite roles and check group inheritance per configuration. Directly assigned role names may not reflect all role conditions visible to the policy.

### Out-of-Hours Access Is Still Permitted

Check whether the time condition sits inside the mandatory AND aggregate or only in an OR branch. Determine when the policy is evaluated and whether granted permissions are held in a token or cache past the end time.

### Adding a Policy Broadens Permissions

With `Affirmative`, adding a branch can create a new permit path. With `Consensus`, adding a policy can shift the vote ratio. "Adding a check" does not inherently make the system stricter.

### Policy Is Named Deny, Yet Does Not Veto

Inspect positive or negative logic and the strategy of the layer containing the policy. Display names do not define precedence. A deny outcome in one branch does not automatically carry global deny-overrides semantics.

Do not fix errors by granting broad administrative roles or adding an always-permit policy just to make a request run. Find the exact node in the tree that evaluated differently from the contract.

## 12. Tokens, Caching, and Evaluation Timing

A time or membership policy can change after permission was granted. If the API uses a still-valid permission token or decision cache, it may not immediately re-evaluate when data changes.

Example:

```text
16:55 -> Policy permits and permission is granted
17:00 -> Time window closes
17:02 -> API receives request with still-valid permission token
```

The outcome at 17:02 depends on the enforcement design. If the API only verifies token expiration without re-evaluating the time limit, the 17:00 cutoff may not be enforced as the business expects.

Decide explicitly:

- Must permissions reflect conditions at issuance time or at use time?
- What is the acceptable lag after changing roles, groups, or policies?
- What are appropriate token lifetimes and cache durations?
- When emergency revocation is needed, what verified mechanism exists?

Do not assume editing a policy immediately invalidates all existing tokens and caches. For conditions that must always hold at write time, consider re-evaluating or adding checks directly in the business processing path.

Network errors, missing context data, or invalid responses must be handled per the security contract. Never treat an evaluation error as a permit vote, nor automatically switch to a permissive strategy to maintain availability.

## 13. Managing Changes to Shared Aggregate Policies

An aggregate can be referenced by multiple permissions or other aggregates. Editing one leaf policy can propagate across many resources and scopes.

Before making a change, identify:

| Information needed | Reason |
| --- | --- |
| Referencing aggregates and permissions | Estimate blast radius |
| Logical expression before and after | Spot whether the change broadens or narrows permissions |
| Related roles, groups, clients, and times | Prepare realistic test contexts |
| Parallel grant paths | Avoid missing a branch that still permits |
| Tokens and caches that may still be valid | Understand when changes affect the API |
| Rollback procedure | Respond quickly if changes cause unintended outcomes |

A seemingly minor change such as adding `P-emergency-access` to an `Affirmative` aggregate can open a new access path for every permission using that aggregate. If emergency access requires extra conditions, express those conditions in a clearly structured branch and test them separately.

For sensitive business operations, preserve the expression description, test case table, and configuration change trail. Do not store real tokens or secrets in test documentation.

## 14. Completion Criteria for a Policy Combination Model

A configuration has a solid basis for production use when:

1. Business requirements are written as expressions with clear parentheses.
2. Each leaf policy's meaning, input data, and expected outcome are defined.
3. Aggregates use the right AND, OR, or majority strategy for each condition group.
4. Negative logic is verified with a truth table rather than relying on policy names.
5. Permissions and outer combination layers do not create grant paths bypassing mandatory conditions.
6. The API enforces the exact decision for the specific subject, resource, and scope.
7. Negative cases, error cases, and lag from tokens or caches have been tested.
8. There is an owner and an impact-review process for modifying shared policies.

Aggregate policies help break a complex rule into understandable, reusable parts. The safety of the model depends on how those parts are wired together and how the API enforces the outcome—especially preserving every mandatory condition across all paths that can lead to a permit.