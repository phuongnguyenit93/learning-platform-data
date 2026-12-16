# Risks of Creating Wrong Abstractions Just to Lower Metrics

The duplication metric helps teams spot code segments with similar structure that may be repeating logic. However, lowering the duplication rate is not a standalone goal. If developers bundle similar code segments into an abstraction just to make a dashboard look nicer, that abstraction may combine different business rules, create coupling, make APIs hard to understand, and cause a small change in one place to affect many other places.

Syntactically similar code segments do not necessarily share the same meaning. Two flows may both check for an empty value, yet one enforces a refund policy while the other validates input data. Today the two segments share a few lines; tomorrow their rules may evolve in two different directions. Forcing them to share a function just because the analyzer flagged duplication turns an accidental resemblance into a long-term dependency.

In continuous inspection, duplication is a signal to review, not an order to create an abstraction. Good decisions consider semantics, reason to change, business invariants, module boundaries, coupling levels, testability, and maintenance cost. This lesson presents how to recognize wrong abstractions, when to keep intentional duplication, when to create an abstraction, and how to use duplication metrics in quality profiles/gates without encouraging superficial refactoring.

## 1. What is the duplication metric measuring?

Analysis tools typically search for code segments with similar structure or tokens using their own algorithms and thresholds. Results may include:
- Number of duplicated blocks.
- Number of duplicated lines.
- Duplication percentage across the analyzed scope.
- Files or modules containing corresponding clones.
- New duplication in changed code.
- Duplication trends over time.

This metric helps point out where maintenance costs may arise from copied logic. However, the metric does not fully understand the business meaning of each code segment.

### 1.1. Syntactic duplication and semantic duplication

**Syntactic duplication** occurs when code segments share similar structure, tokens, or statements.

**Semantic duplication** occurs when code segments implement the same rule or business intent, even if written differently.

The two concepts can overlap, yet are not identical:

| Situation | Syntax | Semantics |
|---|---|---|
| Two functions both check null but apply to different policies | Similar | Different |
| Two functions calculate the same fee but are written differently | Different | Possibly similar |
| Two mapping segments use the same conversion rule | Similar | Similar |
| Two validation segments both check format, one for country codes and one for internal codes | Possibly similar | Different |
| Two retry-handling segments look alike but have different idempotency requirements | Similar | Different |

Analyzers usually detect structure more easily than semantics. Developers must apply domain understanding to decide whether duplication genuinely represents a shared rule or merely surface similarity.

### 1.2. Duplication is not always a bug

A repeated code segment may be:
- Identical logic that should be consolidated.
- Framework-required boilerplate.
- Generated code.
- Same structure with different policies.
- Part of two independent bounded contexts.
- Minor repetition that is easier to understand and changes less often than a shared abstraction.

Therefore, a duplication metric should prompt the review question: "Do these segments share the same reason to change and the same contract?" rather than defaulting to: "One segment must be deleted."

## 2. What is the purpose of abstraction?

Abstraction groups details that share the same meaning or responsibility into a concept with a clear name and contract. The goal is to make the system easier to understand, change, and test.

A good abstraction usually:
- Represents a meaningful concept in the domain or design.
- Has a clear contract.
- Hides volatile details behind a stable API.
- Groups parts that share the same reason to change.
- Reduces overall coupling.
- Helps callers express intent rather than repeating details.
- Avoids creating many confusing parameters or configuration flags.

A poor abstraction may reduce duplicated line counts while forcing readers to understand an extra layer of indirection, many parameters, or many special branches.

### 2.1. Do not create an abstraction just because two segments look alike

Suppose two code segments both have three steps:
1. Validate input.
2. Write audit log.
3. Return result.

That does not prove they should share one function. One flow is refund approval; the other is account locking. Validation rules, permissions, and audit requirements may differ. A shared function with many boolean flags can make the contract harder to understand.

### 2.2. Abstractions should be nameable in domain language

If the team cannot name the abstraction without using an overly generic name like processData, handleCommon, or doValidation, it may not yet understand the shared concept clearly.

Good abstraction names describe purpose:
- RefundEligibilityPolicy.
- TenantAccessGuard.
- InvoiceNumberParser.
- RetryPolicy.
- MoneyRoundingRule.

A good name does not guarantee the abstraction is right, yet it forces the team to articulate intent and helps expose when two code segments do not actually share the same meaning.

## 3. Risks of wrong abstractions

Creating a wrong abstraction can make maintenance costs higher than the original duplication.

### 3.1. Unintended coupling

Two independent modules become linked through a shared helper. When one module changes, the other module must check for impacts even when the business rules are unrelated.

### 3.2. Conditional complexity

The shared abstraction gradually accumulates flags and branches to serve different cases:

~~~java
validate(input, true, false, true, mode);
~~~

Readers struggle to know what the boolean parameters mean. The function can end up containing many special branches and becoming more complex than the two original code segments.

### 3.3. Changing one place breaks another

An edit intended to satisfy module A's policy accidentally alters module B's behavior. Bugs can be hard to trace because callers do not visibly show the dependency.

### 3.4. Broken domain boundaries

Two bounded contexts may use the same term with different definitions. Merging them into one shared model can force one domain to depend on the language or policies of the other domain.

### 3.5. Hard to test and hard to review

A generic helper with many parameters, callers, and branches requires a large combinatorial test matrix. Reviewers must understand every usage to evaluate a small change.

### 3.6. Abstraction leakage

Callers still must know internal details or pass extensive information for the abstraction to work. In that case, the abstraction does not truly hide complexity—it just moves it elsewhere.

### 3.7. Increased change coordination costs

A small piece of logic that could previously be edited independently in one module now, after being moved into a shared library, requires:
- Discussions across multiple teams.
- Maintaining API compatibility.
- Versioning and publishing the package.
- Upgrading dependencies across multiple repositories.
- Running broader integration tests.
- Coordinating releases.

Reducing a few lines of duplication can create much higher change costs.

## 4. Using reasons to change to evaluate abstractions

A useful question is: "Do these code segments change for the same reason?"

If two segments always change together to satisfy the same rule, an abstraction may be justified. If they change independently according to requirements of two different domains, keeping them separate may be safer.

### 4.1. Change vectors

A change vector is a direction or category of change that a piece of code commonly has to respond to. For example:
- Tax policy changes.
- Authorization rules change.
- External data formats change.
- Fee calculation changes.
- Audit logging changes.

Two segments may look alike while serving different change vectors.

### 4.2. Co-change evidence

Git history can indicate whether files usually change together or independently. This is one source of evidence, not an automatic conclusion.

Check:
- Which commits edited both segments?
- Did the changes stem from the same requirement?
- Do separate edits occur frequently?
- Has a change in the shared helper caused regressions in another caller?
- Do different teams/domains own those segments?

High co-change frequency may suggest a relationship, or it may stem from a refactoring wave or cross-cutting change. Read commit contents and context.

### 4.3. Ownership and module boundaries

If two segments belong to two different teams and two different domains, a shared abstraction creates ownership dependencies. A shared library may require release, versioning, and compatibility processes that were not anticipated.

Do not merge logic solely to satisfy a metric when organizational and technical boundaries indicate they need to evolve independently.

## 5. Example: two syntactically similar segments with different policies

Suppose a system has two flows:
- Customer account registration.
- Supplier profile creation.

Both check that the email is non-empty and contains the @ character.

~~~java
void registerCustomer(String email) {
    if (email == null || email.isBlank() || !email.contains("@")) {
        throw new InvalidCustomerEmail();
    }
    customerRepository.save(new Customer(email));
}

void createSupplier(String email) {
    if (email == null || email.isBlank() || !email.contains("@")) {
        throw new InvalidSupplierContact();
    }
    supplierRepository.save(new Supplier(email));
}
~~~

The analyzer may report the two conditions as identical. Yet the two processes may have different policies:
- Customers may accept emails verified after the registration step.
- Suppliers may require an approved corporate domain.
- Exceptions and audit events may differ.
- Error handling processes may belong to different teams.

If merged immediately into a shared function:

~~~java
boolean isValidEmail(String email) {
    return email != null && !email.isBlank() && email.contains("@");
}
~~~

it can still make sense if this is truly a shared email syntax check carrying no domain policy. However, this function should not carry names or responsibilities like validateCustomerRegistration or validateSupplierOnboarding if it does not enforce those policies.

The key point is distinguishing shared **primitive validation** from separate **business policies**. Small technical checks can be shared while keeping domain logic in each module.

## 6. Example: an identical business rule that should be consolidated

Suppose multiple modules all calculate expiry dates according to a unified contract policy:
- The start date comes from the confirmed contract.
- The term is counted in calendar days.
- If it falls on a non-working day, move to the next working day.
- The rule is managed by one domain owner group.

If copied code segments implement the exact same rule, and policy changes must apply uniformly, an abstraction like ContractExpiryPolicy can be useful.

~~~java
public interface ContractExpiryPolicy {
    LocalDate calculateExpiry(
        LocalDate effectiveDate,
        int termDays
    );
}
~~~

An implementation can hold date calculation logic and use an injected work calendar. Callers clearly express intent through the policy name.

Before consolidating, still confirm:
- Do modules share the same definition of start date?
- Does "working day" use the same regional calendar?
- Do they handle holidays the same way?
- Who owns policy changes?
- How are versioning and compatibility managed?

If the answers differ, you can use a shared interface while keeping separate implementations, or avoid creating a shared abstraction.

## 7. A generic abstraction with many flags is a warning sign

A common sign of a wrong abstraction is a shared function needing many parameters to describe variants.

Example:

~~~java
processPayment(
    payment,
    true,   // allowPartial
    false,  // requireApproval
    true,   // recordAudit
    "legacy"
);
~~~

Callers cannot understand the contract without opening the definition or searching documentation. As flags multiply, the function can become a collection of many different workflows.

### 7.1. Use types that express intent

If variants genuinely belong to the same abstraction, meaningful types or policies can be used instead of booleans:

~~~java
PaymentPolicy policy = PaymentPolicy.standard();
paymentProcessor.process(payment, policy);
~~~

However, replacing booleans with an object does not automatically make the abstraction right. If PaymentPolicy contains many unrelated branches, the abstraction can still be overly broad.

### 7.2. Split by behavior instead of merging by syntax

You can keep a small interface for a stable contract and let each domain provide its own implementation. This reuses orchestration without forcing every module to follow the same policy.

### 7.3. Check the number of variants

If a shared helper needs many modes, flags, callbacks, or hooks, ask:
- How many real usages exist?
- Does each usage share the same invariants?
- Would a change require updating multiple callers?
- Can it be split into clearly named functions?
- Should logic stay separate to reduce coupling?

There is no absolute parameter-count threshold, yet complexity and caller usage provide critical evidence.

## 8. Duplication within the same module vs. across bounded contexts

The location of duplication affects the decision.

### 8.1. Within the same module

Two segments in the same module, with the same owner and domain, typically have a higher chance of legitimately sharing logic. Still, check whether they share the same reason to change and contract.

### 8.2. Across modules in the same domain

An abstraction can be created at the domain layer or in a shared component if:
- There is a unified rule.
- There is a clear owner.
- There is a stable API.
- Appropriate testing and release mechanisms exist.
- Modules need the same change.

### 8.3. Across different bounded contexts

Do not create a shared domain abstraction merely because two segments share similar names or structures. Each bounded context may have:
- Its own concepts.
- Its own invariants.
- Its own lifecycle.
- Its own rate of change.
- Its own owner.

Purely technical libraries such as parsers or date utilities can be shared if semantics are genuinely identical. However, domain policies should not be shared if each context has its own definition.

### 8.4. Across repositories

A shared library across multiple repositories carries higher costs:
- Versioning.
- Compatibility.
- Publishing.
- Dependency updates.
- Release coordination.
- Incident ownership.

Before creating a library, compare the cost of maintaining the dependency against the cost of keeping a small, stable amount of duplication.

## 9. When should intentional duplication be accepted?

Duplication can be the better choice if a shared abstraction creates more coupling than benefit.

Common cases:
- Two domains have similar policies but different reasons to change.
- Logic is small and rarely changes.
- Module separation matters more than eliminating a few repeated lines.
- A shared component would pull in unnecessary dependencies.
- Callers need to retain independent decision-making authority.
- A shared abstraction would require too many modes or flags.
- Code is auto-generated and should not be edited directly.
- Two copies serve as adapters for two different external APIs.

### 9.1. Bounded and intentional duplication

Accepting duplication does not mean ignoring every copy. Document:
- Why it is kept separate.
- Which domain or policy each segment belongs to.
- Which conditions would trigger the team to revisit it.
- Who owns it.
- Whether the finding needs tracking or suppression.

If the analyzer raises a finding and the team decides to keep duplication, use a policy-compliant disposition or exception with a clear rationale. Do not disable the entire rule.

### 9.2. Copy-paste can be better than a wrong abstraction

A small amount of copied code can be easier to understand and edit independently than an overly generic helper. This is not an endorsement of reckless copy-paste; it is a reminder that coupling costs must also be counted.

## 10. When should an abstraction be created?

An abstraction is justified when evidence shows the code segments genuinely represent the same concept.

Positive signals:
- Same business or technical meaning.
- Same invariants and preconditions.
- Same reason to change.
- Same owner or agreeing owners.
- Same lifecycle and compatibility expectations.
- Callers can use a short, clear API.
- The abstraction reduces total coupling and duplication.
- Tests exist for the shared contract and boundary cases.
- Future changes are expected to apply uniformly.

### 10.1. Common forms of abstraction

- Small functions/helpers for pure algorithms.
- Value objects for data concepts with invariants.
- Policies/strategies for changeable rules.
- Adapters for external APIs.
- Shared components within the same module.
- Shared libraries across modules when ownership and versioning are clear.

Not all duplication calls for the same technique. Choose the form based on the nature of the logic and architectural boundaries.

### 10.2. Abstractions need a contract

Describe:
- Inputs and outputs.
- Preconditions.
- Postconditions.
- Error behavior.
- Side effects.
- Thread/concurrency behavior if relevant.
- Ownership.
- Compatibility expectations.

A clear contract helps callers understand what is guaranteed and what is not.

## 11. Decision method: comparing whole-lifecycle cost

Do not compare only duplication numbers before and after. Compare expected maintenance costs.

Consider:
- Cost of editing multiple copies when policy changes.
- Cost of maintaining the abstraction.
- Cost of coupling between callers.
- Cost of testing and debugging.
- Cost of releases/versioning.
- Cost of coordinating across multiple teams.
- Regression risk.
- Ability to change independently.

An abstraction is worth creating when the benefits of synchronizing logic and reducing bugs outweigh the dependency costs it introduces.

### 11.1. Decision matrix

| Evidence | Decision tendency |
|---|---|
| Same semantics, same invariants, same reason to change | Lean toward abstraction |
| Same syntax, different business policy | Keep separate or share only a purely technical primitive |
| Same domain, same owner, changes frequently happen together | Can consolidate if contract is clear |
| Different bounded contexts and different owners | Lean toward keeping independent |
| Helper requires many booleans/modes | Re-examine abstraction boundary |
| Small, stable, rarely modified logic | Duplication may be acceptable |
| Multiple copies causing drift and real bugs | Seek a meaningful abstraction |
| Shared library creates high release coupling | Weigh against intentional duplication |

### 11.2. Questions before refactoring

1. What single concept do the two segments represent?
2. Do they share the same preconditions and invariants?
3. Do they change for the same reason?
4. Who owns the abstraction?
5. If one side needs a separate change, does the API support it?
6. Are additional flags or modes needed?
7. Which layer does the abstraction sit in to avoid reverse dependencies?
8. Are there tests proving each caller's behavior?
9. What are the release and migration costs?
10. Do benefits outweigh coupling and operational costs?

If the team cannot answer these, defer the abstraction and gather more evidence.

## 12. Evaluating duplication metrics properly

Metrics should be used to find areas worth reviewing, not optimized directly by shrinking numbers.

### 12.1. Inspect scope and algorithm

Know:
- Whether the analyzer counts tokens or lines.
- Minimum block/line threshold.
- Whether comments or whitespace are ignored.
- Whether generated code is counted.
- Whether test sources are counted.
- Which files are excluded.
- Whether duplication is computed across the whole repository or on new code.
- How clones are mapped across branches.

Two tools may report different percentages due to differing definitions and scopes. Do not compare figures without normalizing.

### 12.2. Read findings in context

When the analyzer flags a clone:
- Read both segments.
- Inspect callers and domains.
- Inspect change history if needed.
- Check tests and invariants.
- Determine whether they share the same policy.
- Check existing abstractions.
- Estimate coupling if merged.

Do not refactor based solely on a snippet without reading the usage sites.

### 12.3. Distinguish new duplication from legacy duplication

A legacy project may already contain many clones. Gates should consider:
- Baseline for legacy duplication.
- New duplication in PRs.
- Increases in modified modules.
- Findings confirmed as consolidatable.
- Justified exceptions for intentional duplication.

This helps control new debt without forcing every PR to resolve the entire history.

## 13. Do not set quality gates solely on duplication rate

If a gate requires the duplication rate to drop in every PR, developers may be incentivized to:
- Create premature abstractions.
- Merge different domains.
- Add complex configuration or flags.
- Exclude files from scope.
- Move code into generated files.
- Rewrite code in ways the analyzer does not detect as clones, yet are harder to read.

Gates should reflect quality goals, not incentivize optimizing an isolated metric.

### 13.1. Gate for new code

You can:
- Prevent new duplication from exceeding a reasonable threshold.
- Require review when duplication increases significantly.
- Allow justified exceptions.
- Evaluate alongside maintainability, complexity, and testability.
- Avoid requiring overall repository duplication rate to drop in every PR.

### 13.2. Metrics are not individual reward/punishment targets

Do not use lines of duplication removed as an individual KPI. That encourages superficial refactoring. Evaluate outcomes by change quality, risk reduction, maintainability, and test evidence.

## 14. Example: wrong refactoring increases coupling

Suppose both the Shipping and Billing modules contain order status checks. A developer creates CommonOrderValidator with multiple flags to reduce clones:

~~~java
validateOrder(order, true, false, false);
validateOrder(order, false, true, true);
~~~

Initially duplicated line counts drop. However:
- Shipping only needs to check shippable status.
- Billing needs to check billable status.
- Some statuses are valid for shipping yet not yet valid for billing.
- The shared helper must know both policies.
- Every domain change requires editing the helper and testing both modules.

The abstraction combined two independent business decisions. A better design might be two separately named policies that share only truly common primitives or value objects.

~~~java
shippingPolicy.assertShippable(order);
billingPolicy.assertBillable(order);
~~~

Both policies can share some status-reading helpers while keeping separate business contracts. Duplication metrics may not drop maximally, yet the architecture is clearer and changes are more independent.

## 15. Example: right abstraction reduces drift

Two modules both parse country codes from requests according to one unified standard. Over time, one module trims whitespace while the other does not; one accepts lowercase while the other rejects it. Bugs arise from logic drift.

If both modules must truly follow the same standard and share the same owner, a CountryCode value object can make sense:
- Normalizes input.
- Validates format.
- Represents a valid value.
- Contains no module-specific policy.

The abstraction has a clear name, clear invariants, and shared tests. This is a case where reducing duplication simultaneously reduces inconsistency risk.

## 16. Process for reviewing duplication findings

A workflow may include:

~~~mermaid
flowchart TD
    A[Analyzer detects clone] --> B[Read both segments and callers]
    B --> C{Same semantics and invariants?}
    C -- No --> D[Keep separate or share primitive]
    C -- Unclear --> E[Consult domain owner and check history]
    C -- Yes --> F[Assess change vector and ownership]
    F --> G{Does abstraction reduce total coupling?}
    G -- No --> D
    G -- Yes --> H[Design API/contract]
    H --> I[Refactor and add tests]
    I --> J[Review impact and run analysis]
    D --> K[Record rationale if needed]
    E --> F
    J --> L[Compare maintainability and behavior]
~~~

### 16.1. Recording decisions

A decision to keep duplication or create an abstraction should record:
- Finding ID or clone locations.
- Involved code segments.
- Semantics and invariants.
- Change vector.
- Rationale for keeping/merging.
- Owner.
- Tests and risks.
- Conditions to revisit.

This ensures the next review does not have to start from scratch.

## 17. Testing after creating an abstraction

Refactoring to reduce duplication can still alter behavior. Verify:

- Unit tests for the abstraction.
- Tests for each caller.
- Boundary cases.
- Error handling.
- Side effects.
- Compatibility.
- Integration tests if shared state or external dependencies exist.
- Before/after behavior on representative inputs.

Where possible, use characterization tests to capture current behavior before refactoring. Do not check only whether coverage increased; check whether assertions properly protect the contract.

### 17.1. Avoid testing only the happy path

Shared abstractions often serve multiple callers. Tests should cover:
- Valid inputs.
- Boundary inputs.
- Invalid inputs.
- Policy differences across callers.
- Exceptions.
- Timezone/locale if relevant.
- Null/empty and default values.
- Side effects and retries if present.

Do not merge two implementations and then run only one test for a simple case.

## 18. Post-refactoring monitoring

After merging, monitor:
- Whether duplication findings decreased in the relevant scope.
- Whether complexity of the abstraction increased.
- Number of callers and new dependencies.
- Number of changes requiring coordination through the abstraction.
- Regressions or bugs arising.
- Review and testing time.
- Ownership shifts.
- Modules' ability to change independently.

If the abstraction becomes overly generic or gains many new modes, revisit the design. Refactoring is not an immutable decision.

## 19. Common mistakes

| Mistake | Consequence | How to improve |
|---|---|---|
| Treating every clone as a bug | Merges logic from different domains | Review semantics and invariants |
| Creating helpers solely to lower metrics | Increases coupling, reduces clarity | Require an abstraction rationale |
| Using many boolean flags | Confusing API, many branches | Use named policies or split behaviors |
| Merging code across bounded contexts | Domains depend on each other | Keep boundaries or share primitives |
| Creating shared libraries too early | Increases release/version coordination | Wait for evidence of a shared change vector |
| Refactoring without tests | Regressions are hard to detect | Characterization and caller tests |
| Looking only at duplication rate | Overlooks complexity and coupling | Read multiple quality dimensions |
| Disabling rules globally due to noise | Loses visibility | Narrow exceptions with rationale |
| Using metrics as individual KPIs | Encourages superficial reductions | Measure outcomes and maintainability |
| Not recording reasons for keeping duplication | Findings repeat across reviews | Store disposition and owner |

## 20. Checklist before creating an abstraction to reduce duplication

- [ ] Read all involved clone segments and callers in full.
- [ ] Distinguished syntactic duplication from semantic duplication.
- [ ] Do the segments share the same invariants and contract?
- [ ] Do they share the same reason and direction of change?
- [ ] Do they belong to the same domain or bounded context?
- [ ] Is the abstraction's owner clear?
- [ ] Does the abstraction have a name that accurately describes its meaning?
- [ ] Does the API avoid confusing boolean flags and modes?
- [ ] Does it increase coupling between modules/teams?
- [ ] Does it create new dependencies or release coordination?
- [ ] Is the cost of maintaining the abstraction lower than the cost of duplication?
- [ ] Are there tests for the abstraction and each caller?
- [ ] Were boundary cases and current behavior checked?
- [ ] Is the duplication metric understood in terms of scope and definition?
- [ ] Does the gate encourage quality rather than optimizing numbers?
- [ ] If keeping duplication, are rationale and owner documented?
- [ ] After refactoring, are complexity, coupling, and regressions monitored?

Duplication metrics help locate code segments worth examining, yet do not decide on the developer's behalf that they must be merged. An abstraction is only helpful when segments share the same meaning, invariants, and reasons to change, and when the new boundary reduces overall maintenance cost. When creating an abstraction just to lower a rate, the team can trade visible duplication for harder-to-see coupling, conditional complexity, and release coordination. Use metrics to ask questions, use domain understanding and change evidence to decide, and verify refactorings through tests and impact evaluation across the whole design.
