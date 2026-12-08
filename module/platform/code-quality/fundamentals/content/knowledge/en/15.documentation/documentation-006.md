# Recording Design Decisions Alongside Considered Alternatives

## 1. Lesson Objective

In the **Documentation** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, we explore how to preserve not only **the chosen design** but also **context, constraints, and alternatives that were considered**. This information helps maintainers understand *why code has its current structure*, rather than guessing from the final result.

The module aims to **understand the properties that determine whether source code is reliable, understandable, and easy to change**. A design decision documented at the right level helps the team change safely: distinguishing which parts are still active requirements, which were merely assumptions at decision time, and which conditions call for revisiting it.

After this lesson, you will be able to:

- Distinguish **describing how the system currently works** from **recording why an option was chosen**.
- Identify which decisions deserve a dedicated record rather than living only in code comments or chat messages.
- Write a concise **Architecture Decision Record (ADR)** with enough context, alternatives, trade-offs, consequences, and revisit conditions.
- Fairly evaluate rejected options without turning documentation into a one-sided defense.
- Connect decision records to code, tests, and measurement evidence without treating an ADR as proof the design is right in every circumstance.
- Manage a decision's lifecycle when requirements or constraints change.

## 2. Why Looking at Source Code Alone Is Not Enough

Code shows what the system **is doing** and partially **how it is implemented**. Yet the exact same implementation can arise for very different reasons.

For example, a Java service reads product details straight from the database instead of using a cache. A newcomer might offer several explanations:

1. The team has not had time to add a cache yet.
2. Data must be fresh immediately after updates, making caching hard to keep accurate.
3. Current read load is small enough; performance measurements have not shown the database to be a bottleneck.
4. The system used a cache before, hit stale-data bugs, and removed it.
5. Reads are already cached at another layer; caching in Java would only duplicate state.

Looking solely at the query statement cannot tell which reason is right. If a newcomer adds a cache assuming "faster is always better", they might inadvertently violate an important constraint.

**A design decision record** fills that gap: capturing *the problem at decision time*, *viable choices*, *basis for selection*, and *accepted consequences*. It does not replace code or tests; it helps readers understand **the intent behind technical boundaries and trade-offs**.

| Information Source | Which Questions Does It Answer Well? | Limitations |
| --- | --- | --- |
| Code and tests | Which behavior is implemented and verified? | Does not itself explain why other designs were rejected. |
| API/Javadoc docs | What may callers expect from a contract? | Does not necessarily describe the architectural selection process. |
| Architecture diagrams | Which components depend on which? | Does not fully state assumptions and considered alternatives. |
| Issues, pull requests, meetings | Discussion progression, participants, and concrete changes | Info can be scattered, lack conclusions, and be hard to find months later. |
| **ADR / decision record** | Why pick an option in a specific context; consequences and when to revisit? | Can go stale; needs linking to current state and status updates. |

A good decision does not necessarily yield a "globally optimal" option. It may simply be **the best fit for the goals and constraints the team knew at that time**.

## 3. When Is a Decision Worth Recording?

Not every variable rename, method extraction, or formatting tweak needs an ADR. Writing too many records for obvious things makes it hard for readers to find decisions with real impact.

Consider keeping a dedicated record if the decision has one or more characteristics:

- **Broad impact:** affects multiple modules, services, datasets, or API consumers.
- **Hard to reverse:** schema changes, public protocols, consistency models, or storage approaches.
- **Non-obvious trade-offs:** e.g. choosing data freshness over load reduction, or simplicity over premature optimization.
- **Multiple reasonable options:** another experienced engineer might choose differently in a different context.
- **Likely to be questioned again:** why not use a cache, message queue, framework, distributed transaction, or a different data structure?
- **Assumption-dependent:** the decision ceases to be good if load rises, requirements shift, or a vendor changes contracts.
- **Tracked risks:** security, correctness, resilience, cost, or upgradability.

If a choice touches only a few lines in one pull request and its rationale is clear through names/contracts/tests, the PR description may suffice. For decisions outliving a single PR, a record findable later is far more useful than a long chat thread.

**Detail level must match impact level.** A one-page ADR evaluating a few alternatives can be far more effective than a lengthy document that concludes nothing.

## 4. Essential Elements of a Decision Record

An ADR (*Architecture Decision Record*) is a common format for capturing a technical decision with context. No single template is mandatory for every project; the team should agree on a concise, discoverable template that fits into code review.

| Element | Required Content | Verification Question |
| --- | --- | --- |
| **ID and title** | Stable identifier and a name stating the choice | Can readers locate the record again? |
| **Status** | Proposed, Accepted, Superseded… per project convention | Is the decision still in effect? |
| **Context / problem** | Current behavior, what needs solving, scope | Why did the team need to decide right now? |
| **Constraints** | Business requirements, resource limits, compatibility, deadlines | Is anything mandatory and non-negotiable? |
| **Options considered** | Viable alternatives and main pros/cons | Are rejected choices described fairly? |
| **Decision** | Selected option, applicability scope | Exactly what will and will not the team do? |
| **Rationale** | Criteria, evidence, priority trade-offs | Why does this fit better than the alternatives right now? |
| **Consequences** | Benefits, costs, technical debt, or implementation work needed | What must maintainers accept and monitor? |
| **Revisit conditions** | Signals/events that may invalidate the decision | When must a new decision be opened? |
| **Links and owner** | Related PRs, issues, designs, responsible person | Who verifies and maintains traceability? |

**Distinguish data from inference:** "Measured p95 latency was 85 ms in experiment X" should only be written when actual test results and conditions exist. If unmeasured, write "no representative evidence yet" or "projected", never turning estimates into facts.

### A Reusable Markdown Template

```markdown
# ADR-XXX: [Verb + decision subject]

- Status: Proposed / Accepted / Superseded
- Date recorded: YYYY-MM-DD
- Scope: [Affected modules, services, data]
- Owner: [Role or team]

## Context
[Problem to solve and current situation]

## Requirements and Assumptions
[Must-haves, nice-to-haves, unverified assumptions]

## Options
- A: [Benefits, costs, risks]
- B: [Benefits, costs, risks]
- C: [Benefits, costs, risks]

## Decision and Rationale
[Which option is chosen, why, and within what scope]

## Consequences
[Benefits, drawbacks, follow-up tasks, and responsibilities]

## When to Revisit?
[Signals, thresholds, requirement changes, or new risks]

## Links
[Related PRs/issues/specs/tests/benchmarks]
```

This template does not require filling every section with long prose. If an item does not apply, write "not applicable" or omit it per team convention. What matters is that others **can reconstruct the decision reasoning**.

## 5. End-to-End Example: Choosing How to Read Product Catalog Data

### 5.1. Hypothetical Context

A Java application serves a **product showcase** page. The data contains names and descriptions, **excluding checkout pricing or stock quantities**. The page reads info by SKU from the database.

The team is weighing whether to add an application-level cache before the first release. The conditions below are **hypothetical learning scenario data**, not measurements of a real system:

- The display flow needs to reflect description edits relatively quickly, avoiding uncontrolled stale information.
- The product expects moderate read load; **no representative benchmark exists yet** at peak load.
- Initial priority is a reliable, observable implementation easy for a small team to operate.
- API p95 latency, database read counts, error rates, and database load will be monitored.
- The team agreed on a **discussion target** of p95 under 200 ms at defined load conditions; this figure is not yet evidence the system meets it.

Three viable options:

| Option | Benefits | Costs and Risks | When Suitable |
| --- | --- | --- | --- |
| **A — Direct database reads** | Little intermediate state; straightforward path; committed updates can be read on new queries under the chosen read model | Every request generates read pressure; latency depends on database | Load not yet high, simplicity needed, want to measure bottlenecks first |
| **B — In-memory app cache, TTL** | Can reduce query counts; low latency on cache hits | Each instance holds different data; TTL, invalidation, and memory need management; may show stale data | Data rarely changes, update lag acceptable, many repeated reads |
| **C — Shared cache like Redis** | Multiple instances can share cached data | Adds infrastructure dependency, operational cost, network/cache errors, invalidation strategy | Multiple instances and proven caching need |

**There is no absolutely "bad" option.** If load spikes and measurements reveal the database is a bottleneck, B or C can be great choices. While measurement data is still scarce, A keeps failure points and state requiring synchronization low.

### 5.2. Illustrative Decision Record

> **ADR-014 — Temporarily read product descriptions directly from the database**
>
> **Status:** Accepted (hypothetical in example)
>
> **Scope:** API reading product names and descriptions for the showcase page; *does not apply* to pricing and inventory.
>
> **Context:** Moderate load expected, team prioritizes simplicity, and full peak-load measurements are lacking. Description data may be edited by the content team.
>
> **Options:** A — direct reads; B — local TTL cache; C — shared cache. Pros/cons are in the accompanying comparison table.
>
> **Decision:** Choose A for the initial release. The business layer depends on the `ProductCatalog` contract, while a database adapter performs reads; no application cache added yet.
>
> **Rationale:** Avoids invalidation mechanisms and operational overhead before evidence proves a cache is required. Accepts the trade-off of issuing a read query per request; optimize queries/indexes if data proves it needed.
>
> **Consequences:** Must monitor latency and database load; if the database fails to meet targets, revisit this option. This record does not guarantee instantaneous visibility under all replica/isolation setups.
>
> **Revisit conditions:** When p95 consistently exceeds the agreed target under representative load, the database becomes a measured bottleneck, or data freshness requirements change. Specific operational thresholds will be approved in monitoring design.
>
> **Links to add at implementation:** Adapter configuration PR, integration tests, dashboards, and load figures when available.

Key takeaway: the record **clearly states what is unknown**. It does not assert "the database is always faster than a cache", nor promise "adding a cache later will definitely be easy". It records a **conditional choice**, deferred reasonable options, and grounds for revisiting.

### 5.3. Connecting the Record to Boundaries in Java Code

Saving an ADR does not automatically create good design; the code must reflect the decision. In the example, we can keep a catalog-reading contract so the presentation layer does not depend directly on how data is fetched.

```java
// ProductCard.java
import java.util.Objects;

public record ProductCard(String sku, String title) {
    public ProductCard {
        Objects.requireNonNull(sku, "sku");
        Objects.requireNonNull(title, "title");
        if (sku.isBlank() || title.isBlank()) {
            throw new IllegalArgumentException(
                    "sku and title must not be blank");
        }
    }
}
```

```java
// ProductCatalog.java
import java.util.Optional;

public interface ProductCatalog {
    // Missing SKU is a normal outcome.
    // Contract returns data without dictating database or cache source.
    Optional<ProductCard> findBySku(String sku);
}
```

```java
// ProductPageService.java
import java.util.Objects;
import java.util.Optional;

public final class ProductPageService {
    private final ProductCatalog catalog;

    public ProductPageService(ProductCatalog catalog) {
        this.catalog = Objects.requireNonNull(catalog, "catalog");
    }

    public Optional<ProductCard> view(String sku) {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("sku must not be blank");
        }
        return Objects.requireNonNull(
                catalog.findBySku(sku),
                "catalog result must not be null");
    }
}
```

Initially, the application composition root provides a database adapter implementing `ProductCatalog`. If migrating to conditional caching later, the service can keep depending on the same contract **provided** freshness, error, and data-meaning promises continue to be met.

**Note:** the contract above only describes data found or not found. If the product requires a specific freshness guarantee, document it explicitly in the contract or business boundary. Never use an interface to hide a consistency change that callers actually need to know about.

A behavioral test at the service layer can use a simple fake:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.Optional;
import org.junit.jupiter.api.Test;

class ProductPageServiceTest {
    @Test
    void delegatesLookupAndReturnsCatalogValue() {
        ProductCatalog catalog = sku -> "SKU-A".equals(sku)
                ? Optional.of(new ProductCard("SKU-A", "Notebook"))
                : Optional.empty();
        ProductPageService service = new ProductPageService(catalog);

        assertEquals(
                Optional.of(new ProductCard("SKU-A", "Notebook")),
                service.view("SKU-A"));
        assertEquals(Optional.empty(), service.view("SKU-X"));
    }

    @Test
    void rejectsInvalidSkuBeforeLookup() {
        ProductPageService service = new ProductPageService(
                sku -> { throw new AssertionError("must not be called"); });

        assertThrows(IllegalArgumentException.class,
                () -> service.view(" "));
    }
}
```

These tests verify the contract of `ProductPageService`, **not that option A meets performance goals**. That evidence requires load measurement, testing the real database adapter, and operational observation. This is why ADRs should link to **multiple types of evidence**, rather than merely noting "unit tested".

## 6. Comparing Options Fairly

A useful record captures not only why an option was chosen, but also **why other options were not chosen in the current context**.

### 6.1. Use the Same Criteria Across Options

Pick several problem-relevant criteria, such as:

- Correctness and data freshness.
- Latency and load scalability.
- Memory, I/O, and operational cost.
- Implementation and testing complexity.
- Failure observability and recovery.
- Cost of change when requirements or load grow.

Evaluate options against **the exact same criteria** to avoid bias. For instance, do not merely call caching "fast" while ignoring invalidation, nor criticize caching as "complex" while ignoring its benefits under high load.

### 6.2. Distinguish Requirements, Assumptions, and Evidence

| Information Type | Example | How to Record |
| --- | --- | --- |
| **Confirmed requirement** | Must not show checkout prices from a stale cache | Record as a mandatory constraint. |
| **Assumption needing proof** | Catalog read load will be moderate | Mark clearly as projected and note how to measure once data arrives. |
| **Existing evidence** | Load test results in a defined setup | Link to metrics, commit, test conditions, and measurement date. |
| **Accepted trade-off** | Accept extra queries to reduce data synchronization mechanisms | State who owns it and possible consequences. |
| **Remaining risk** | Database may overload if read traffic grows rapidly | Include monitoring signals and conditions to open a new decision. |

A poor phrasing is:

> "Pick DB because caching is messy and unnecessary."

A more valuable phrasing:

> "No measurements currently show DB queries are a bottleneck; caching would introduce invalidation and consistency duties. Choose direct reads for the initial phase, while measuring p95 and DB load to re-evaluate if signs exceed thresholds."

The second version **acknowledges strengths of the alternative** and states what data could cause the team to change its decision.

### 6.3. Do Not Retroactively Rationalize Decisions After Implementation

Sometimes documentation is written **after** an implementation wave. If so, honestly note that it is a reconstructed record, distinguishing what was **known at decision time** from insights **gained after deployment**.

Never replace historical figures with new ones to make an old choice look better. If new data reverses the assessment, add a timestamped update or create a new decision.

## 7. Decision Status and Lifecycle

A record should not appear as a permanently binding requirement. A simple workflow can be used:

```mermaid
flowchart LR
    P["Proposed: under discussion"] --> A["Accepted: currently applied"]
    P --> R["Rejected: not chosen"]
    A --> S["Superseded: replaced by a new decision"]
    A --> D["Deprecated: being phased out"]
    S --> N["Link to new ADR"]
```

- **Proposed:** options are under evaluation; not yet treated as a binding conclusion.
- **Accepted:** approved within the stated scope.
- **Rejected:** proposal not chosen; can be kept to explain rationale and avoid rehashing debates.
- **Superseded:** a new decision replaces the old one; the old record remains as history.
- **Deprecated:** legacy design is being retired on a schedule, though it may still exist in code during transition.

These are **suggested status names**, not a mandatory standard. Teams can use different statuses as long as they explain meanings and who has authority to transition them.

### If a Decision Changes, How Should Documentation Be Updated?

Suppose three months later, metrics show catalog reads surged and the database is a bottleneck. The team decides to add a shared cache. Do not silently edit ADR-014 to say "we always chose Redis", because that erases the rationale of the earlier phase.

Instead:

1. Create a new record stating the changed context and load/latency evidence.
2. Re-compare options against current constraints.
3. Document the new decision, migration plan, and invalidation/cache-failure risks.
4. Transition ADR-014 to **Superseded** and link the new ADR.
5. Check whether code, config, tests, and operational docs reflect the new decision.

Preserving history helps maintainers see **why the design evolved over time**, rather than misinterpreting earlier choices as mistakes.

## 8. Where Should ADRs Live and How Should They Link to Code?

A popular choice is storing ADRs as **Markdown alongside the codebase**, under a team-agreed path such as `docs/decisions/`. Numbered filenames or stable IDs make referencing in issues and pull requests easy. That exact folder is not mandatory; what matters is being **discoverable, having a review process, and sharing the change lifecycle**.

Helpful practices:

1. **Start before large changes:** open a record in Proposed status to gather critique on constraints and options.
2. **Review alongside code when appropriate:** records should show problem, scope, options, and consequences; code PRs should link related decisions.
3. **Link to evidence sources:** tests, load-test reports, issues, or metrics; include dates and environments when evidence may expire.
4. **Preserve IDs and history:** when changing decisions, create a new record or keep timestamped revision trails rather than erasing old choices.
5. **Assign maintainers:** identify which team is responsible for revisiting when recorded signals appear.
6. **Keep secrets out of docs:** avoid copying tokens, passwords, customer data, or sensitive operational details into ADRs.

An ADR does not need to sit next to every Java class it affects. Yet without a path from **decision name to code** and vice versa, records are easily forgotten. Link from PRs or module docs; avoid scattering long, duplicated comments across many classes.

### ADRs Do Not Replace Other Documentation

- **Javadoc/contract:** explains how an API must be used *currently*.
- **README/runbook:** guides setup, running, monitoring, and incident handling *currently*.
- **Architecture diagrams:** describe relationships among components *currently*.
- **ADR:** captures the **rationale, options, and trade-offs** of a decision at a point in time.

All can cross-link. If actual behavior differs from an Accepted record, that signals a need to investigate and update the trail; **never use an ADR to claim the code definitely behaves as written**.

## 9. When Can ADRs Harm Instead of Help?

**Too long and inconclusive.** A multi-page document surveying every technology without stating the chosen option and practical consequences is hard to use during reviews.

**Decision only, no context.** A line saying "use Redis for everything" does not tell anyone which data, why, its limits, or how to tell when the decision stops fitting.

**One-sided evaluation.** Portraying rejected options as absurd makes the team miss opportunities to reconsider when context shifts.

**Presenting unmeasured opinions as evidence.** "This is 3x faster" needs measurements and conditions; if it is only an expectation, state it as such.

**Contradicting contracts and records.** An ADR says data can be one minute stale while the API promises immediate read-after-write visibility: resolve the contradiction rather than wordsmithing around it.

**Unmaintained status.** Leaving an old ADR as Accepted after code switched approaches misleads readers into thinking there are two sources of truth.

**Turning every tiny choice into an ADR.** Wastes writing and search time, diluting attention on genuinely important decisions.

**Using ADRs instead of tests or reviews.** Records explain *why an option was picked*, not *that the implementation is correct, optimal, or safe*. Decisions still require implementation and verification.

## 10. Practical Workflow: From Question to Verifiable Decision

When facing a design choice with meaningful impact, proceed in order:

1. **Name the question:** e.g. "Should we add application-layer caching for catalog queries in the first release?" rather than a vague title like "System Design".
2. **State boundaries and mandatory requirements:** which data, who uses it, freshness, compatibility, and non-negotiable invariants.
3. **List assumptions and unknowns:** load figures, user behavior, vendor constraints; avoid passing guesses as facts.
4. **List 2–4 realistic options:** including keeping the current approach if viable.
5. **Evaluate on shared criteria:** correctness, performance, memory, operations, security, and changeability as suited to the problem.
6. **Record decision and consequences:** what was chosen, why, which risks are accepted, what tests/observability are needed.
7. **State revisit conditions:** which events or metrics could invalidate the decision.
8. **Review, approve, and link implementation:** move from Proposed to Accepted only when authorized owners agree per process.
9. **Maintain post-release:** track new evidence; if the decision changes, create new history rather than deleting old history.

**The most important review question for an ADR:** "Six months from now, if someone wants to change this approach, will they know which constraints must be preserved and what needs to be verified before changing?"

## 11. Applied Exercise

The team is designing an **order confirmation email** feature. Two options exist:

- **A:** Send email synchronously inside the order-creation request before returning the response.
- **B:** Persist an email-send request for an asynchronous worker to process after the order is saved.

Draft an ADR outline by answering:

1. **Business boundaries:** must order creation fail if the email fails to send? May an email be sent more than once?
2. **Option A pros/cons:** is observing immediate errors simpler? How do latency and email-provider dependencies affect the request?
3. **Option B pros/cons:** how can it improve latency and decouple email failures from order creation? Who stores jobs, handles retries, prevents duplicate sends, and monitors backlogs?
4. **Data risks:** if the database commits yet the send command isn't saved, or the send command is saved while the order rolls back, what mechanism prevents lost or erroneous emails?
5. **Revisit conditions:** when do shifts in latency needs, resend capability, or error rates warrant picking the other option?

**Hint:** A good ADR must distinguish **"order created"** from **"email sent"**. For Option B, a transaction/outbox can be considered to avoid dropping events between order writes and send requests; workers need idempotency handling because jobs may execute more than once. Never write "asynchronous guarantees the email is sent exactly once" if the system lacks matching contracts and evidence. Depending on requirements, either A or B can be reasonable.

## 12. Self-Check Questions

**Question 1.** A service uses the database directly. Why can't a developer look only at code and be sure the team rejected caching due to data consistency issues?

**Question 2.** If an ADR states "verified cache is 50% faster" without measurement conditions and a report, what is the limitation of that claim?

**Question 3.** Caching was previously rejected. When read traffic increases manyfold, should the old ADR be treated as a permanent ban on caching?

**Question 4.** If an ADR simply states "chose PostgreSQL" without mentioning transactional, load, operational, data needs, and alternative options, what information is the maintainer missing?

**Question 5.** Why does testing `ProductPageService` with a fake `ProductCatalog` not prove that direct DB reads meet latency targets?

**Hints:** (1) Current code structure does not preserve rejected options or historical rationale. (2) Cannot assess representativeness, reproducibility, or applicability limits of the result. (3) No; ADRs document context-bound decisions and should be revisited when assumptions change. (4) Missing reasoning, criteria, trade-offs, consequences, and revisit triggers. (5) Fake tests verify service logic, not real database behavior, config, load, or I/O.

## 13. Takeaways

**Recording design decisions alongside considered alternatives** turns technical choices from "tribal lore" into **reasoning that can be read, challenged, and revisited**. A good record shows *the problem, requirements, considered options, reasons for choosing, accepted costs, and signals to revisit*. It must distinguish facts from assumptions, preserve history when context shifts, and link to related code/tests/evidence. That enables future developers to **understand old decisions accurately, avoid repeating mistakes, and evolve the system on solid footing**.
