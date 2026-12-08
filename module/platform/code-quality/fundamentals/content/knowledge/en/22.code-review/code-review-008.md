# Writing Comments with Specific Location, Rationale, and Impact

A code review comment like “This looks off,” “Should be cleaner,” or “Bug here” can force the author to guess where the reviewer is pointing, why there is a problem, and how to fix it. Even when both people agree the code needs improvement, they can burn multiple rounds of discussion just because the comment fails to identify **the affected behavior**.

A useful comment does not need to be long. It should help the author answer quickly: **Where is the issue? What basis supports the claim? What is the consequence for the system? What needs to change or be verified?** When the reviewer is unsure, the comment should also show what is an observation, what is a hypothesis, and what needs verification.

This lesson belongs to the **Code Review** chapter of **CODE_QUALITY_FUNDAMENTALS**. Aligned with the module's objective—understanding the attributes that determine whether source code is **reliable, understandable, and easy to change**—we will practice writing comments with specific location, rationale, and impact, prioritizing by risk, phrasing feedback collaboratively, and turning review findings into verifiable actions.

## 1. A Code Review Comment Is a Unit of Engineering Information

A good comment does not merely express the reader's taste. It turns an observation into **evidence serving a code-change decision**.

Example:

> “In the free-shipping condition inside `ShippingPolicy.feeVnd`, the `>` operator excludes orders of exactly 500,000 VND from the free branch, whereas the rule is *from 500,000 VND and up*. Customers right at the threshold will be charged an extra 30,000 VND. Suggest using `>=` and adding a test at the exact threshold to prevent regressions. **Blocking — fee calculation bug**.”

This comment has four verifiable parts:

1. **Location:** the condition inside the method under review.
2. **Rationale:** `>` excludes the threshold value, contradicting the specification.
3. **Impact:** mischarges a defined group of orders.
4. **Action:** switch the operator, add a regression test, and verify results.

It also states **priority** explicitly. The author can act on it without asking back, “what specifically is the problem?”.

### 1.1. A Pragmatic Formula

~~~text
[At which location / under which condition]
[What I observe, based on which contract or evidence]
[What impact that causes]
[Suggested change or verification]
[Priority level, when needed]
~~~

This is a thinking framework, **not a mandatory template forcing every comment to have five lines**. For an obvious bug, two sentences may suffice; for cross-module issues, a PR-level comment linking to evidence may be better.

### 1.2. “Specific” Differs from “Long”

| Comment | Actionability |
| --- | --- |
| “Wrong.” | Unclear what is wrong and where |
| “Need more tests.” | Unclear which condition is unguarded |
| “Should split this function.” | Unclear which responsibilities are mixed |
| “In the `if` branch checking subtotal, there's no test at exactly 500,000 VND; if `>` is used, orders at the threshold still pay shipping. Adding a test for that case catches comparison bugs.” | Clear scenario, consequence, and verification check |
| “This method opens a transaction before calling HTTP; if the API times out, DB connections could be held open. Could we move the call outside the transaction or explain why atomicity is required here?” | Clear risk path with cautious wording when contract is unknown |

The goal is not word count, but **reducing ambiguity and back-and-forth effort**.

## 2. Choosing the Right Location: Line, Block, Method, or Whole PR?

A comment should attach to **the smallest unit large enough to contain the cause**, while giving the author necessary context.

| Location | When to Use | Example |
| --- | --- | --- |
| **A single line in the diff** | Bug tied directly to a condition, call, or constant | Wrong `>` operator at threshold |
| **A multi-line block** | Interaction among several statements causes the issue | Writing state before checking permissions |
| **Method / class** | Component responsibility or contract is unclear | Method both prices orders and sends emails |
| **File / module** | Dependencies, class organization, or config affecting multiple places | Domain directly importing JDBC classes |
| **PR-level comment** | Cross-file issue or overall design direction | Migration dropping a field before old consumers stop reading it |
| **Separate Issue / ADR** | Large problem outside the current change's scope | Quarterly plan to extract an entire module |

### 2.1. Diff Location Does Not Necessarily Mean “Fixed Line Numbers”

In review tools, attaching a comment directly to the changed line or block is usually better than writing “somewhere in the class.” However, **line numbers can shift** after the author pushes new commits.

In illustrative examples, you can write:

~~~text
File: src/main/java/example/checkout/ShippingPolicy.java
Location: threshold check inside feeVnd(...)
Condition: subtotalVnd > FREE_THRESHOLD_VND
~~~

The path above is illustrative only, not a verified path in the learner's repository. In real reviews, use **actual paths and locations** from the diff; if a comment becomes outdated after code edits, inspect the new version before keeping the request.

### 2.2. Do Not Force a Multi-File Issue onto One Random Line

For instance, **a producer emitting a new event version before consumers are upgraded** cannot be explained completely on one serializer line. Post a PR-level comment explaining rollout flow, data contracts, and compatibility requirements, and optionally link from a local comment where the event is built.

### 2.3. Do Not Turn One Root Cause into Ten Duplicate Comments

If five lines call the same broken validation helper, commenting at **the helper definition** and mentioning one or two representative affected paths is more effective than pasting the same message on all five call sites.

If call sites have **distinct consequences**, note the major impacts separately. Reviewers should help authors see the **common root cause**, not just enumerate symptoms.

## 3. Separating Observations, Hypotheses, and Conclusions

Comment credibility rises when reviewers distinguish what they saw in the code from what they are inferring.

| Component | Phrasing | Example |
| --- | --- | --- |
| **Observation** | “On this line...” or “In the diff, ...” | `ownerId` is read from the request body |
| **Contract / basis** | “Per requirement...” or “In tests...” | Users may only view their own orders |
| **Inference** | “Therefore...” or “If...” | Callers could swap `ownerId` to query another user's order |
| **Certainty level** | “Confirmed” vs. “Needs verification” | No server-side verification of `ownerId` visible here |
| **Request** | “Can fix by...” or “Please add a test...” | Derive ID from authentication context and test two accounts |

Absolute assertions demand matching evidence. If the reviewer does not yet know whether middleware enforces permissions, ask:

> “I see `ownerId` comes from the request body here. Is there an upstream check binding it to the authenticated user? If not, callers could pass another ID to access orders outside their scope. Please add server-side validation or point to the test/contract protecting this case.”

This phrasing **does not pretend to know for sure** that an authorization flaw exists, yet still maps out the risk path and how to close the question.

### 3.1. Avoid Overly Vague “Might” Statements

Saying “There might be a security issue” is unhelpful because it omits conditions and assets. Replace it with:

> “If `accountId` comes straight from the query parameter and the repository does not filter by authenticated identity, account A could request B's records. Please confirm where permissions are checked and add a rejected-access test case.”

Good caution **specifies the conditions that make the conclusion true**, rather than stripping out all concrete details.

## 4. Rationale and Impact Are Not the Same Thing

Reviewers sometimes write “don't use `HashMap` because it's unsafe,” without explaining “unsafe” in what sense: wrong data, race conditions, unauthorized access, or lost ordering?

- **Rationale (why):** the technical mechanism or violated contract.
- **Impact (impact):** observable consequence in the system, product, or maintenance.

Example:

**Rationale:** “`currentRequestId` is a singleton field overwritten by multiple requests.”

**Impact:** “Request A can log or tag responses with Request B's ID, scrambling traces and leaking context.”

**Action:** “Keep the ID in a local variable or per-request context object; add a concurrency test if the handler is genuinely shared.”

A comment saying only “violates single responsibility” is also insufficient. Connect design rules to real cost:

> “This method calculates discounts and writes files. When pricing policies change, unit tests must spin up the filesystem, making threshold tests hard to run in isolation. Separating calculation into a function taking `Order` and returning `PriceQuote` lets us test policies without I/O.”

What matters is helping readers understand **why the change is suggested**, not merely throwing out principle names.

## 5. Writing Concrete Impact: Who Is Affected and Under What Conditions?

A comment can specify one of these impact types:

| Type | Question to Explain | Example |
| --- | --- | --- |
| **Correctness** | Which inputs return wrong results? | Exact-threshold orders get charged 30,000 VND extra |
| **Data** | Which records are lost, duplicated, or corrupted? | Retrying after timeout can create two orders with the same request ID |
| **Security** | Which permissions or assets are exposed? | Customer A views Customer B's invoice |
| **Reliability** | How does the system fail? | Half-written file leaves incomplete report |
| **Performance** | Which workload slows down, which resource spikes? | Per-product DB query scales calls by `n` |
| **Testability** | Why can't it be tested independently? | Fee logic calls HTTP client on every invocation |
| **Changeability** | Which places must change for a small requirement? | Changing discount rule requires editing three controllers |
| **Compatibility** | Which consumers stop understanding the contract? | Legacy consumers fail on new required event field |

Never turn a **hypothetical** impact into an actual incident. “Could read others' data if...” differs from “Data leak already occurred.” When lacking metrics, describe **the causal path to harm**, never inventing error rates or affected user counts.

## 6. Priority: Fix Before Merge or Just a Suggestion?

A PR may have a money-calculation bug, naming issues, and future refactoring ideas. If every comment says “please fix,” the author cannot tell what actually blocks merge.

Teams can agree on labels, for example:

| Illustrative Label | Meaning | Example |
| --- | --- | --- |
| **Blocking / Must fix** | Contract breach, severe risk, or insufficient evidence for current change | Missing permission check, wrong math, data-loss risk |
| **Should fix** | Issue worth addressing in PR with clear impact, though not necessarily urgent | Flawed failure branch handling or missing boundary test |
| **Suggestion / Non-blocking** | Reasonable improvement idea, open to discussion and deferral | Extracting a helper to reduce duplication |
| **Nit** | Minor, low-priority detail with no material contract impact | Secondary naming detail not covered by formatter |
| **Question** | Need to clarify assumptions to evaluate properly | Where does middleware check permissions? |

This is an **illustrative label scale**, not a mandatory standard for every organization. Some tools use P0/P1/P2, `blocking`, `non-blocking`, or other definitions. Follow your team's active review policy and **state expected action clearly**.

### 6.1. Priority Depends on Impact, Not Tone

A very polite comment can still be **blocking** if it uncovers a data-leak risk. Conversely, a variable-naming suggestion should not become an absolute command just because the reviewer feels strongly.

A comment could read:

> “[Blocking — authorization] Could you confirm `tenantId` comes from the verified authentication context? Currently the repository takes `tenantId` from the request body, so without an upstream guard, users could swap IDs to access another tenant. If middleware handles this, please link the verification path; if not, add enforcement and a negative test.”

Being friendly and being firm **do not conflict**.

### 6.2. Do Not Demand Fixing All Technical Debt in One PR

If a reviewer spots messy architecture while the PR fixes a small bug, file the architectural issue separately unless **the changed area amplifies risk or prevents safe verification**.

Continually adding out-of-scope demands bloats PRs, slows reviews, and complicates rollbacks. Good comments also know how to **bound proposal scope**.

## 7. Java Example: Turning “Bug Here” into a Verifiable Comment

Suppose the specification is: **orders from 500,000 VND and up get free shipping; below that, shipping is 30,000 VND**. Inputs are non-negative; the example uses whole VND integers.

### 7.1. Code Under Review

~~~java
final class ShippingPolicy {
    private static final long FREE_THRESHOLD_VND = 500_000L;
    private static final long STANDARD_FEE_VND = 30_000L;

    static long feeVnd(long subtotalVnd) {
        if (subtotalVnd < 0L) {
            throw new IllegalArgumentException(
                    "subtotalVnd must be non-negative");
        }

        if (subtotalVnd > FREE_THRESHOLD_VND) {
            return 0L;
        }
        return STANDARD_FEE_VND;
    }
}
~~~

The method handles negative inputs, has two fee branches, and names fields with clear units. However, `>` excludes the exact threshold.

### 7.2. Weak Comment

~~~text
Bug here. Fix the condition.
~~~

The author sees pushback without knowing why. If the author read the requirement as “above 500,000” instead of “from 500,000,” back-and-forth friction easily follows.

### 7.3. Better Comment

~~~text
[Blocking — fee calculation]
Location: ShippingPolicy.feeVnd, condition subtotalVnd > FREE_THRESHOLD_VND.

Per the rule "free shipping from 500,000 VND and up", > skips
the case subtotalVnd = 500_000. The method then returns 30,000 VND,
mischarging orders right at the threshold.

Suggest using >= and adding regression tests for 499_999,
500_000, and 500_001 VND to guard all three sides of the boundary.
~~~

Location and data are concrete enough for the author to reproduce. The reviewer needs neither “this code is terrible” nor vague rules.

### 7.4. Contract-Based Regression Tests

JUnit 5 example:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class ShippingPolicyTest {
    @Test
    void chargesFeeImmediatelyBelowThreshold() {
        assertEquals(
                30_000L,
                ShippingPolicy.feeVnd(499_999L));
    }

    @Test
    void waivesFeeAtExactThreshold() {
        assertEquals(
                0L,
                ShippingPolicy.feeVnd(500_000L));
    }

    @Test
    void waivesFeeImmediatelyAboveThreshold() {
        assertEquals(
                0L,
                ShippingPolicy.feeVnd(500_001L));
    }

    @Test
    void rejectsNegativeSubtotal() {
        assertThrows(
                IllegalArgumentException.class,
                () -> ShippingPolicy.feeVnd(-1L));
    }
}
~~~

`waivesFeeAtExactThreshold` **will fail** on the buggy code. Changing `>` to `>=` makes it pass, while the other cases guard both sides of the threshold and negative inputs.

No mocks or database are needed to test pure arithmetic. This exemplifies asking for **the right level of testing**, rather than vaguely saying “raise coverage.” Testing behavior right at the threshold beats merely traversing both branches.

### 7.5. Clearly State What Was Actually Verified

If the reviewer only read the diff without running tests, do not write “I confirmed the build fails.” Instead say:

> “Under the current condition, an input of 500,000 VND returns 30,000 VND; the threshold test above would fail. I have not run the test suite on this branch yet.”

The comment retains solid code reasoning without falsely claiming actual test execution. Once tests run, logs or results can be added if process requires.

## 8. Security Comment Example: Safe Query vs. Access Control

A reviewer sees Java code using `PreparedStatement`:

~~~java
String sql =
        "SELECT id, owner_id, total_vnd FROM orders WHERE id = ?";

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setLong(1, orderId);
    // Execute query, map result, and return to caller.
}
~~~

**Parameter binding** properly prevents user data from being parsed as SQL syntax in value positions. Yet one cannot conclude the query guarantees **authorization to view the order**.

### 8.1. Under-Specified Comment

~~~text
Missing security in this query.
~~~

### 8.2. Comment with Impact Path and Clear Question

~~~text
[Blocking if the endpoint lets customers query by orderId directly]
Location: query loading order by id in OrderReader.

The query filters by id without constraining who may view the order.
If orderId comes from a user URL and no other authorization check exists,
user A could swap ids to read user B's order.

Please point to where owner/tenant is verified server-side. If missing,
enforce per-object authorization (e.g., also filter owner_id from trusted
authentication context) and test with two accounts:
A can read A's order yet cannot read B's order.
~~~

The comment avoids declaring a definite vulnerability without checking other layers. It describes **the hypothetical risk path**, asks for evidence, and specifies a concrete test case.

### 8.3. Do Not Turn One Illustrative Fix into a Universal Rule

For instance, `WHERE id = ? AND owner_id = ?` fits when **the rule is owner-only read**. Real apps might permit support staff, delegates, or tenant-wide permissions. Reviewers should ask about **the true policy**, rather than forcing one template query on every product.

In particular, `ownerId` must never be taken from a self-reported client parameter and trusted as proof of authorization. It must rely on verified identity and authentication contracts.

## 9. Error-Handling Example: Commenting on Swallowed Exceptions

Consider:

~~~java
try {
    invoiceWriter.write(invoice);
} catch (Exception ignored) {
    return true;
}
~~~

If the contract requires returning success only after the invoice is persisted, catching all exceptions and returning `true` creates false results.

**Insufficient comment:** “Don't catch Exception.”

**Comment with rationale and impact:**

> “[Blocking — outcome status] In `saveInvoice`'s catch block, write failures are ignored and the method returns success. If the database or disk rejects the write, callers will assume the invoice was saved and may proceed to payment even though the data does not exist. Preserve error reporting and return failure per current contract; add a test where `invoiceWriter.write` throws `IOException` (if that is what the adapter throws).”

What needs protection is **truthfulness of outcomes and post-error state**, not just a syntactic “never catch broadly” rule. Some boundaries legitimately catch broadly to map to HTTP 500 or log and rethrow; evaluate against the contract.

### 9.1. Certainty Level of the Comment

If `write` has internal retries or async persistence, the reviewer must verify what “success” means in the contract. Do not assume every success implies synchronous durable writes, yet **question boundaries where callers rely on the result**.

## 10. Shared-State Example: Specifying the Concurrency Condition

A singleton-scoped handler has a mutable field:

~~~java
final class RequestHandler {
    private String currentRequestId;

    String handle(String requestId) {
        currentRequestId = requestId;
        return "processed:" + currentRequestId;
    }
}
~~~

Sequentially, outputs look right. Yet if two threads invoke the same instance, request A can assign its ID and get overwritten by request B before A reads it back.

**Better comment to write:**

> “[Blocking if handler is shared across requests] In `RequestHandler.handle`, `currentRequestId` is a mutable field written and read back. If this bean is singleton-scoped and two requests run concurrently, B's ID can appear in A's response. Can we keep the ID in the local `requestId` parameter instead of a field? Please confirm the handler's lifecycle; if shared, add concurrency safety review or tests.”

Here the **condition “singleton and multiple threads”** is essential. If each request gets a fresh instance, the risk path differs. Reviewers should not claim a proven race from a snippet without knowing object lifecycles.

### 10.1. When Fixing, Check Observable Effects

A simple fix:

~~~java
final class RequestHandler {
    String handle(String requestId) {
        return "processed:" + requestId;
    }
}
~~~

The goal is removing unnecessary shared state. Do not “fix” it by adding `volatile` to the field: `volatile` does not give per-request ownership and cannot stop two calls from overwriting each other.

## 11. Performance Comments Need Workloads and Data, Not Just Intuition

A comment like “This is O(n²), optimize immediately” may be asymptotically true yet lack evidence that complexity hurts real requirements.

Suppose:

~~~java
for (String requestedSku : requestedSkus) {
    if (allowedSkus.contains(requestedSku)) {
        accepted.add(requestedSku);
    }
}
~~~

If `allowedSkus` is a `List`, each `contains` call scans linearly in the worst case. With `n` allowed elements and `m` requested items, comparison cost can reach **O(n × m)**.

A helpful comment:

> “[Suggestion — batch performance check] This loop calls `List.contains` per SKU. If the catalog holds tens of thousands of entries and batches look up many items, total comparisons scale by `n × m`. Do we have numbers on catalog size and typical lookup counts? If the workload is large enough, we could build a `HashSet` once per batch and benchmark both indexing cost and memory.”

This avoids claiming the new approach is always faster. For tiny lists or single lookups, building a `HashSet` can add pointless overhead.

### 11.1. When Measurements Already Exist

A comment can be stronger given real data:

> “In the attached benchmark using a representative workload, this lookup takes a major share of batch runtime and exceeds our agreed target. Suggest indexing the snapshot once; verify identical matching semantics and watch heap/GC.”

**Never invent p95 latencies, timings, or dataset sizes** when unmeasured. Spotting performance risks can start with a question; blocking merge requires backing from risks, budgets, or stated requirements.

## 12. Comments on Structure and Maintainability

For design comments, explain **cost of change** instead of merely naming a “code smell.”

### 12.1. Multi-Responsibility Method

**Weak:** “Function is too long. Refactor.”

**Specific:**

> “[Should fix — testability] `generateQuote` computes discounts, opens DB connections, and writes files. Right now, threshold tests must set up both DB and filesystem; if file formatting breaks, pricing tests fail too. Could we separate `PriceQuote` calculation from the I/O adapters so policy thresholds test with pure data?”

This states the **concrete problem** and a narrow fix. No need to demand six new classes just to fit a pattern.

### 12.2. Premature Abstraction

**Weak:** “Don't overengineer.”

**Specific:**

> “[Suggestion] `DiscountStrategyFactory` currently has one implementation and every `channel` returns the same strategy. When updating discount rates, readers traverse a factory and registry even though no real branching exists. Until approved channel variants appear, could we call the policy directly and note when to revisit?”

Still, **an interface with one implementation is not automatically a smell** if it marks an I/O boundary or public extension point. Check before asking to remove it.

### 12.3. Unclear Names and Units

**Weak:** “Bad name.”

**Specific:**

> “[Non-blocking — clarity] Is `amount` pre-discount or post-discount VND? The method below also has `total`. Naming this `subtotalVnd` clarifies units and avoids confusion with `amountDueVnd` once shipping fees are added.”

This is a small comment with clear rationale. If formatters or naming rules handle it automatically, link them or apply directly instead of dragging out discussion.

## 13. Relationship Between Comments and Tests

Review is not just “skimming before merge.” A risk-finding comment should help the team build **evidence distinguishing right code from wrong code**.

| Issue Raised | Suitable Test or Evidence |
| --- | --- |
| Wrong right at threshold | Unit tests at threshold and both adjacent sides |
| Returning success after write failure | Adapter-failure test and outcome-state check |
| Possible cross-tenant data leak | Two-identity / two-tenant tests, allowed and denied cases |
| Cache serves stale data | Update, invalidation, and freshness-contract tests |
| Retries create duplicate records | Idempotency tests with same request ID and mid-way errors |
| Handler leaks state across requests | Scope verification, concurrency tests, and isolated state checks |
| SQL query mis-maps columns | Integration tests with representative DB/schema |
| PR breaks event compatibility | Contract tests with old consumers and migration plan |
| Overly confusing rule | Behavior and structure review; tests cover contracted behavior |

**Do not ask to “add unit tests” for every problem.** Some bugs surface only when framework wiring, transactions, network configs, or legacy clients interact. Test level must match the causal path to harm.

### 13.1. Coverage Does Not Replace a Test Oracle

If tests run both `true` and `false` branches of `subtotal > 500_000`, they can still miss exact `500_000`. A good comment specifies **which case is missing and what expected value applies**, instead of saying “coverage is low/high.”

### 13.2. Never Force Meaningless Tests Just to Satisfy a Comment

An assertion like `assertNotNull(quote)` does not protect an exact 10% discount. Reviewers can clarify:

> “To catch threshold-operator bugs, the test must assert `discountVnd == 50_000` and `amountDueVnd == 450_000` for a 500,000 VND input, not just assert the object is non-null.”

That way the author sees the test's true purpose rather than adding empty test lines.

## 14. How to Ask Questions While Communicating Risk

Asking questions fits when reviewers lack facts, yet questions must **clarify the deciding point**, not ask for a generic explanation.

| Weak Question | Better Question |
| --- | --- |
| “Why do it this way?” | “Can `retry` re-run after a timeout? If so, what idempotency key prevents duplicate writes?” |
| “Did you think about security?” | “Is `tenantId` here bound to the authenticated user?” |
| “Could it be faster?” | “How many SKUs are in a typical batch? If large, is there a benchmark comparing `List` scan vs. `Set` lookup?” |
| “Why not use an interface?” | “Is there an I/O boundary or existing variant this interface needs to isolate?” |
| “Do we need tests?” | “Are there tests guarding the exact-threshold case and external timeout failures?” |

A good question contains **conditions**, **why you ask**, and **the fact needed**. Authors can answer with links to tests, docs, code, or confirmed decisions.

## 15. Collaborative Tone: Debate Code, Never Judge People

The exact same issue can trigger defensiveness or invite collaboration.

| Avoid | Better Phrasing |
| --- | --- |
| “Why did you write it like this?” | “I'm reading this as X; does the contract require Y?” |
| “Obviously wrong.” | “For input Z, the current condition returns A while the spec requires B.” |
| “Don't you know SOLID?” | “Pricing depends directly on JDBC, forcing boundary tests to hit a DB; separating boundaries lowers test cost.” |
| “Redo all of this.” | “Suggest decoupling the persistence step from calculation first; the rest can stay as-is in this PR.” |
| “I prefer this way.” | “Under our unit-naming convention, `subtotalVnd` clarifies meaning better than `total`.” |
| “Just fix it my way.” | “Is there an approach preserving the contract while removing this risk? Option A is one possibility.” |

The aim is **clarity, courtesy, and accountability**. Never soften a security warning just to sound gentle; never elevate personal taste into a merge blocker.

### 15.1. Separating Requirements from Suggestions

- **Requirement:** “Please ensure exact-threshold orders are not charged; boundary test required before merge.”
- **Suggestion:** “We could use `PriceQuote` instead of parallel variables to make the contract clearer.”
- **Question:** “Do any consumers still read the old event schema?”
- **FYI:** “The formatter handles this whitespace automatically; no manual edit needed.”

Never phrase a comment as a gentle question while expecting a **mandatory fix** without saying so. If it truly blocks merge, say why and what resolves it.

### 15.2. Avoid Excessive Hedging That Buries the Issue

“Just a tiny thought, maybe there's a slight issue...” can obscure a serious billing defect. A good comment simultaneously **respects the author** and **states severity accurately**.

## 16. When to Propose a Fix vs. Let the Author Choose

Reviewers need to state **the outcome to achieve**. A specific fix helps when short, contract-aligned, and easy to verify. Yet reviewers may not know every implementation trade-off.

### 16.1. Propose a Concrete Fix When

- The bug and direct fix are obvious, such as `>` to `>=`.
- An agreed convention applies, such as unit suffixes in names.
- A strongly established safety mechanism exists, like parameter binding in SQL.
- Exactly one missing test case is needed.

### 16.2. State Goal and Discuss Options When

- Changes span multiple services or schemas.
- Multiple options carry differing trade-offs.
- Full object lifecycles, loads, data, or consumers are not yet known.
- Optimization requires benchmarking before picking structures.
- Coordination with another system-owning team is required.

Example:

> “The goal is ensuring timeouts never create duplicate payments. Using a request-bound idempotency key and reconciling status before retry looks promising, though I'd like to confirm the payment gateway's contract and transaction boundaries before locking in the design.”

This gives **direction** without imposing an ill-fitting solution.

## 17. How Authors Should Respond to Comments

Review is two-way. When receiving comments with location, rationale, and impact, authors can reply with evidence rather than just “done.”

A collaborative cycle:

1. **Confirm understanding:** which scenario and contract are involved?
2. **Check basis:** reproduce tests, trace callers, or inspect configs.
3. **Fix or explain:** share commits, tests, or reasons for not taking the suggestion.
4. **State impact:** which behaviors changed or stayed intact; did risk shift elsewhere?
5. **Invite verification:** point to updated diff, tests, and results for re-review.

### 17.1. Example Reply After Fixing

~~~text
Changed condition to >= in ShippingPolicy.feeVnd.
Added tests for 499_999, 500_000, and 500_001 VND,
confirming the exact-threshold case failed on the prior version.
Ran the relevant test suite on the updated branch and all three pass.
Please re-review the change in the latest commit.
~~~

This is a **reply template**, not a claim of having run tests in a real repository.

### 17.2. Example Reply When Guarded at Another Layer

~~~text
Thanks for flagging this risk. tenantId here does not come directly
from the body; middleware maps it from authentication context and rejects
cross-tenant requests. I added a link to that guard and an integration
test where account A attempts to read B's data. If any call path bypasses
middleware, I'll check that too.
~~~

If the reviewer started from a wrong assumption, reply with **technical reasons** rather than merely “no bug.” Reviewers must likewise be ready to update conclusions when new evidence arrives.

### 17.3. When Two Sides Have Not Aligned

Summarize into a decision question:

> “Does this API's contract require synchronous confirmation after durable storage, or only acknowledging job acceptance? The two interpretations lead to different error-handling designs. Asking the business owner to confirm before choosing.”

Not every disagreement belongs in syntax debates inside a comment thread. For broad decisions, schedule a brief discussion or write an ADR/issue, ensuring **conclusions are recorded where the team can find them**.

## 18. Using Automated Tools to Cut Repetitive Comments

Formatters, linters, static analysis, CI, and tests handle objective, repetitive rules. Reviewers should focus on **semantics, risks, and design rationale** that tools cannot fully assess.

| Issue | What Tools Can Support | What Reviewers Still Must Do |
| --- | --- | --- |
| Indentation, import sorting | Configured formatter / linter | Stop debating manually once standardized |
| Simple structural violations | Static analysis, architecture checks | Verify rules apply to the right scope |
| Unclosed resources | Static rules and failure tests | Check ownership, lifecycles, and error paths |
| Business boundary bugs | Unit tests with right data | Confirm specifications and oracle quality |
| Missing object authorization | Auth tests and data-flow review | Verify real ownership/tenant policies |
| Performance regressions | Profiling and benchmarks | Confirm workloads, targets, and trade-offs |
| Broken API contracts | Contract tests, schema compatibility | Confirm consumers and migration plans |

**Never cite an analyzer warning as an infallible verdict.** False positives and false negatives exist; inspect sources/sinks, configs, and tool assumptions. Likewise, a green CI report does not prove every business scenario was checked.

### 18.1. Comments About Tools Should Also Be Specific

Instead of:

> “Sonar flagged this, fix it.”

Write:

> “Rule X flags that this branch may leave `ResultSet` unclosed if `executeQuery` throws an exception. On error paths, connections could stay held until closed, pressuring the pool under failing traffic. Please check whether `try-with-resources` fits and add a matching error test. I haven't verified the full lifecycle in this adapter.”

If review confirms an alert is a false positive, document why and handle per process rather than leaving the comment open indefinitely.

## 19. A Workflow for Writing PR Comments

### Step 1 — Understand the Goal of the Change

Before commenting, read the PR description, requirements, contracts, and related tests. A weird line might be an agreed compatibility workaround; conversely, a tiny edit might impact critical data.

### Step 2 — Read Flows Instead of Only Isolated Diffs

Place code in context: who calls it, where data arrives from, where outputs go, and what state/transactions/permissions are involved. For multi-file edits, review dependencies and impact before structural comments.

### Step 3 — Classify Findings

Separate correctness, security, reliability, compatibility, performance, and maintainability. Assign priority; weigh whether the PR actually introduced or worsened the issue.

### Step 4 — Place Comments at the Right Location

Attach to the line holding the root cause whenever possible. If the issue spans blocks, write a PR-level comment citing relevant locations. Spare authors from searching the whole repository to guess your point.

### Step 5 — State Conditions and Evidence

Describe triggering data or state, how code runs, and affected contracts. When unsure, mark hypotheses and ask directly what needs verifying.

### Step 6 — State Impact and Action

Answer “what happens if unfixed?” and “how do we know it's solved?”. Propose tests, small edits, config checks, or design decisions.

### Step 7 — Review Severity and Tone

Check that comments do not accidentally attack people, impose personal taste, or inflate minor items into blockers. Consolidate comments sharing one root cause.

### Step 8 — Follow Up on the New Version

After the author edits, read the updated code and verify with fitting evidence. Do not close comments solely on “fixed”; nor leave outdated comments hanging without reading the new code.

## 20. Example Matrix: From Vague to Actionable Comments

| Situation | Vague Comment | Useful Comment |
| --- | --- | --- |
| **Boundary condition** | “Fix comparison operator.” | “Orders of exactly 500,000 VND miss free shipping due to `>`; need `>=` and a threshold test.” |
| **Authorization** | “Weak security.” | “If URL IDs lack ownership checks, A can read B's order; confirm guard and add denied test.” |
| **Shared state** | “Thread unsafe.” | “Field holding request ID is written by concurrent requests on a singleton; move to per-call state.” |
| **Swallowed error** | “Don't catch broadly.” | “When writes fail, the function returns `true` so callers think it saved; surface failure per contract.” |
| **Performance** | “N+1 query.” | “Each item hits the DB once; a 100-item batch makes 100 round-trips. Can we batch-fetch and measure query count/latency?” |
| **Variable name** | “Bad name.” | “`total` leaves pre/post-discount and units unclear; use `subtotalVnd` or `amountDueVnd` by role.” |
| **Separation of concerns** | “SOLID!” | “Pricing also writes files, forcing unit tests to use I/O; extract calculation to test boundaries independently.” |
| **Schema change** | “Dangerous migration.” | “Old column is dropped before legacy reader jobs upgrade; need compatibility/expand–contract plan.” |
| **Weak test** | “Add tests.” | “New test only asserts `notNull`; assert exact values at threshold since `>` would still pass.” |
| **Minor suggestion** | “Use another name.” | “Non-blocking: `requestedAt` clarifies request timestamp vs. `date` which sounds like delivery date.” |

This table illustrates **reasoning style**, not fixed priorities for every project. Non-durable writes may block a financial system while formatting on an internal report stays lighter.

## 21. When Not to Comment

Sometimes **skipping a comment** makes reviews more effective.

- The issue is handled automatically by formatters and CI fixes or flags it accurately.
- The remark is pure personal taste with no convention or clear impact.
- The code lies outside PR scope and adds no risk to current changes; file a separate issue if needed.
- The reviewer has not read enough context to trace the data path; read further or ask one targeted question first.
- Another comment already raised the same issue and the author is addressing it.
- An older comment was resolved in a newer commit and no longer reflects current code.

This **does not mean ignoring severe bugs outside the diff**. If you spot data-loss or authorization risks, report them with suitable priority and coordinate resolution scope. The point is not turning reviews into noisy lists of duplicate or unactionable remarks.

## 22. Common Mistakes When Writing Comments

**“This isn't good.”** Lacks exact location, conditions, and impact; forces recipients to guess.

**“Everything should use pattern X.”** Design patterns do not automatically ensure quality. Explain a real boundary or variation requiring that pattern.

**“Definitely causes a bug” without checking configs.** Unverified assumptions must be framed as conditions and answerable questions.

**“Possible performance issue” without workload.** Distinguish asymptotic concerns from measured bottlenecks; never invent numbers.

**“Suggest adding tests” without specifying cases.** Provide inputs, expected values, and why tests catch discrepancies.

**“Blocker” for every aesthetic difference.** Erodes severity meaning, making it hard for authors to separate major and minor risks.

**“Rewrite the whole class” inside a narrow bugfix PR.** Inflates diffs and regression risk. Favor minimal edits solving the identified bug.

**“Why didn't you know this approach?”** Shifts debate from code to people, hurting collaboration.

**“Fixed” without evidence.** When contracts are in doubt, point to tests or updated code proving the condition holds.

**“Impact is unclean code.”** That is a stylistic label. Explain specifically where readability suffers, which edits cost more, or what becomes untestable.

**“No impact because tests are green.”** Tests may omit boundaries or integration. Conclusions must rest on executed test scope and its oracle.

**“Reviewers always hold final say.”** Processes may vest authority in module owners, security, or team leads; either way, arguments rely on evidence and contracts, not titles.

## 23. Self-Practice Scenarios

### Scenario A — Threshold Condition

In `ShippingPolicy`, the rule is free shipping from 500,000 VND. Code uses `subtotalVnd > 500_000`. The reviewer plans to write: “Wrong operator.”

**Task:** rewrite into a comment with location, rationale, impact, and action.

**Hint:** point to the `if` branch, input 500,000, output 30,000 violating contract, use `>=`, and add exact-threshold tests.

### Scenario B — API Returning Data by ID

Endpoint `GET /orders/{id}` runs a parameterized SQL query, yet the reviewer sees no authorization step for viewing orders.

**Task:** ask a specific enough question without asserting a definite vulnerability before having full data.

**Hint:** ask where `ownerId`/tenant is checked, specify the condition that without a guard A can read B's order, and ask for two-identity tests.

### Scenario C — Logging the Entire Request

An error branch runs `logger.error("failed {}", request)` and the request may contain tokens.

**Task:** write a comment prioritized proportionally to the risk path.

**Hint:** trace token source, log destination, and who reads logs; suggest logging selected fields and masking tests/policies. If unsure whether `request.toString()` includes the token, ask to verify instead of asserting exposure as fact.

### Scenario D — Unmeasured Performance Warning

A loop calls `List.contains` per element, yet lists typically hold 5–10 elements. The reviewer wants to block the PR to use `HashSet`.

**Task:** decide what evidence is needed before blocking.

**Hint:** check queries/batch, set construction cost, memory, and latency targets. For tiny workloads, changing structures may be unnecessary. A “suggestion/question” fits better.

### Scenario E — Author Replies “Tests Exist”

A new test calls the fee method with 600,000 VND and only checks the result is non-null. The reviewer worries about exact 500,000 VND.

**Task:** write a reply that avoids arguing vaguely about coverage.

**Hint:** note specifically that existing tests never hit input 500,000 and never assert fee 0. Illustrate with a brief JUnit case.

### Scenario F — Cross-Service Schema Change

A PR adds a required field to an event and removes an old field. One consumer still runs on the old schema.

**Task:** pick comment placement and explain why it is hard to revert.

**Hint:** PR-level comment linking producer and affected consumer, explaining old versions fail to parse new events, requesting compatibility checks and an expand–migrate–contract plan.

### Scenario G — Purely Style-Based Remark

Reviewer writes “I prefer streams over loops.” The loop is short, readable, and follows conventions.

**Task:** should you comment? If yes, what level?

**Hint:** no need to force a change. If streams bring a real benefit, explain clearly; if pure taste, skip or mark non-blocking as a light suggestion.

### Scenario H — Concurrency and Object Lifecycles

A mutable field is updated inside `handle`, yet the reviewer does not know whether the handler is instantiated per request or singleton-scoped.

**Task:** turn a “race condition” suspicion into a conditional comment.

**Hint:** point to the field, note two calls can interleave if sharing an instance, ask about lifecycle/scope, and suggest local variables if state need not persist.

## 24. Comment Templates and Checklist for Reviews

A full template for critical issues:

~~~text
[Priority level — issue type]
Location: <actual file / method / condition in diff>

Observation:
<What does the code currently do; which data or state is involved?>

Basis:
<Which spec, contract, test, convention, or measurement?>

Impact:
<Under which conditions does who or what suffer what consequence?>

Proposal:
<Minimal edit or verification; what should tests guard?>

Certainty:
<Reproduced / direct deduction / what condition needs verifying?>
~~~

A short template for minor notes:

~~~text
[Non-blocking] At <location>, <old name> doesn't convey <meaning>.
Could we use <new name> so readers distinguish <two concepts>?
~~~

### Comment-Author Checklist

- **Location:** did I attach to the right line, block, or PR level?
- **Context:** did I understand callers, data, and requirements of the change?
- **Observation:** can I describe what the code does without judging the author?
- **Rationale:** did I cite the contract or mechanism making this an issue?
- **Impact:** do I know which inputs/states trigger what concrete consequence?
- **Certainty:** did I separate confirmed evidence from hypotheses?
- **Priority:** is it clearly marked blocker, should fix, suggestion, nit, or question?
- **Action:** does the author know what to change or verify?
- **Testing:** can I propose a test whose expected value actually distinguishes right from wrong?
- **Scope:** does this belong in the PR or a separate task?
- **Tone:** am I commenting on code and contracts instead of people?
- **Follow-up:** after code changes, did I re-check the comment against the new version?

## 25. Conclusion

**Quality code review comments drive engineering decisions, rather than merely airing whether code feels “pretty” or “ugly.”** Specific locations help authors find the exact spot. Rationale and evidence let both sides test the same hypothesis. Impact enables risk-based prioritization. Proposed actions or tests confirm when issues are resolved.

A good comment also knows when to say **“I am unsure under this condition,”** keeps **blocking** for critical risks, and stops at **suggestion** when an alternative design choice is equally valid. Within **CODE_QUALITY_FUNDAMENTALS**, this skill turns reviews into a tool that makes code **more reliable by catching real bugs, more understandable through clear rationale, and easier to change through discoverable, verifiable decisions**.
