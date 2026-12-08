# Compatibility, Time, and Resource Constraints

## 1. Source Code Quality Is Always Decided in Context

Code with clear structure, low duplication, and easy testability is generally favorable for maintenance. However, when software serves real users, decisions to improve code are also shaped by **contracts with systems using it**, **when features must be delivered**, and **available resources**. A change may make internal code cleaner while breaking older clients; a refactor may help long-term maintenance while consuming all the time needed to fix a critical data bug.

In the `CODE_QUALITY_FUNDAMENTALS` module, learners explore **the properties that determine whether source code is reliable, understandable, and changeable**. This lesson in the **Context and Trade-Offs** chapter focuses on three constraints that directly affect those properties:

- **Compatibility:** does the change preserve the commitments that users and other systems rely on?
- **Time:** given concrete delivery deadlines and operational windows, which work must be completed first?
- **Resources:** given available people, expertise, tools, infrastructure, and budget, which solution is feasible and sustainable?

The goal is not choosing between “pretty code” and “working code”. The goal is **improving quality within real limits**, knowing precisely what is preserved, what can change, which risks are accepted, and how to verify the choices.

After this lesson, you can identify multiple forms of compatibility, analyze a trade-off under time pressure, scope improvements by risk, and plan safely deployable changes.

## 2. Compatibility Constraints: Code Has Dependents

**Compatibility** is the ability of a new version to keep working with the components, data, or behaviors that the system has committed to support. Consequently, the impact of a change does not stay inside the edited file: it can reach mobile apps, batch jobs, third-party libraries, databases, deployment configurations, or operator workflows.

### 2.1. Types of Compatibility to Distinguish

| Compatibility type | Question to answer | Risky example |
| --- | --- | --- |
| **API / protocol** | Can old clients still send requests and read responses? | Renaming a JSON field from `userId` to `id`, making a new field required |
| **Behavioral / semantic** | Do old inputs still produce the promised outcomes? | A function that used to return `null` when not found now throws an exception |
| **Source** (*source compatibility*) | Does caller code still compile with the new version? | Renaming a public method, changing parameter types |
| **Binary** (*binary compatibility*) | Can already-compiled programs still link/run against the new library? | Removing a public method that existing bytecode still calls |
| **Data** | Can existing data and schemas still be read, written, and migrated? | Changing a column type causing precision loss; dropping a column still used by old versions |
| **Deployment and configuration** | Can old and new versions coexist during rollout? | The new version writes a data format the old version cannot read |
| **Runtime environment** | Does existing infrastructure meet new requirements? | Raising required Java version from 11 to 21 while servers still run Java 11 |
| **Operational** | Do alerts, dashboards, runbooks, and support procedures still apply? | Changing error code meanings without updating existing alerts |

Two common concepts:

- **Backward compatibility:** a new component continues serving older callers or old data as promised. For example, a new API still accepts JSON fields from older mobile app versions.
- **Forward compatibility:** an older component can safely handle data or messages produced under a newer version's conventions, within defined limits. For example, an older reader ignores new JSON fields it does not need, if the contract allows.

Forward compatibility does not happen automatically just by using JSON; clients may reject unknown fields, unknown enums, or new values. You must verify the actual behavior of exchanging parties.

### 2.2. “Not Changing the Function Signature” Does Not Guarantee Compatibility

Suppose there is a call:

```java
int seconds = config.getTimeoutSeconds();
```

If `getTimeoutSeconds()` still returns `int` but from the new version onward returns **milliseconds**, the Java signature has not changed yet the **semantic contract has been broken**. Callers still compile, but may wait 1,000 times longer. Similarly, changing default sort order, normalizing strings differently, returning an empty list instead of an error, or treating `null` as valid data can break other systems without any compile error.

On the other hand, preserving every old behavior indefinitely also carries costs: bloated APIs, branching logic paths, and harder testing. When old behavior **causes data loss or security vulnerabilities**, changing it may be mandatory; announce the impact, provide a migration path, and control risk rather than keeping dangerous behavior solely for compatibility.

### 2.3. Listing Impacted Stakeholders

Before changing a public API, schema, or data format, answer:

1. **Who is using it?** Web UI, mobile, partner apps, services, scheduled jobs, internal tools, reports, or operational scripts?
2. **What do they depend on?** Field names, data types, error rules, result semantics, message ordering, configuration format, Java level, schema version?
3. **How many versions run concurrently?** Mobile users may take weeks to update; server rollouts often have an overlap period running old and new versions side by side.
4. **How are compatibility breaks detected?** Contract tests, integration tests, old API traffic metrics, upgrade tests, or testing with previous-version data?
5. **What is the rollback path?** If a rollback is needed, can the old version still read newly written data?

Not knowing all consumers is a **risk to investigate**, not proof that no consumers exist.

## 3. Time Constraints: Not Every Improvement Has the Same Urgency

Deadlines can come from release dates, customer commitments, compliance milestones, maintenance windows, or ongoing incidents. With a fixed time budget, every extra task creates an **opportunity cost**: doing this means not being able to do something else in the same timeframe.

A project wanting to improve readability of a fee-calculation class might weigh three options:

| Approach | Immediate benefit | Costs and risks |
| --- | --- | --- |
| Patch the exact bug and add a regression test | Resolves the incident quickly, proves the bug does not recur | Old design remains hard to read; must revisit later |
| Extract part of the buggy logic and add tests | Reduces repeat-bug risk and makes code easier to change | Needs time to check related code paths |
| Rewrite the entire fee calculator | Opportunity for a consistent design from scratch | Large scope, many implicit rules, long verification time |

If users are currently being overcharged, correctness and service restoration usually matter more than completing a large-scale rewrite. If small changes keep causing bugs across multiple releases, spending time on a controlled refactoring can yield better long-term efficiency. The decision depends on **severity, change frequency, current understanding, and remaining verification time**.

### 3.1. Scope, Time, and Risk Are Interconnected

With a fixed deadline, scope can be adjusted by importance; however, checks protecting data and correctness cannot be arbitrarily dropped. For instance, saving time by deferring UI logging improvements may be more reasonable than skipping duplicate-payment tests or skipping migration rollback checks.

Remember to include **time for clarifying requirements**, coding, review, testing, deployment, post-deploy observation, and incident handling. An estimate of “one day of coding” does not mean “one day to safely release”.

### 3.2. Breaking Changes into Verifiable Steps

When time is tight, small changes and sequential rollouts reduce the number of variables to verify at once:

```mermaid
flowchart TD
    A[Understand constraints and current behavior] --> B[Choose smallest change meeting goal]
    B --> C[Add tests for critical contracts]
    C --> D[Implement the change]
    D --> E[Verify compatibility and data]
    E --> F{Release criteria met?}
    F -->|Yes| G[Deploy with monitoring]
    F -->|No| H[Narrow scope or fix risks]
    H --> C
    G --> I[Evaluate impact and next steps]
```

This diagram does not demand a bulky process for every small edit. Its value is **giving each step a goal and verifiable evidence**, especially when modifying a widely used part of the system.

## 4. Resource Constraints: Cost Is Not Just Coding Hours

Resources include people, knowledge, equipment, and operational capability. Two teams each with three developers may not have the same ability to execute a migration if one team lacks permission to inspect the production database or lacks someone who understands the legacy system.

| Resource | Practical question | Impact on technical choices |
| --- | --- | --- |
| **Staff / expertise** | Who understands the legacy module, who can review business rules and concurrency? | Lacking domain context increases discovery time and mis-edit risk |
| **Testing** | Are integration environments, sample data, and performance testing available? | Large changes are hard to prove safe with unit tests alone |
| **Infrastructure** | Are CPU, memory, storage, connection limits, and cloud budget sufficient? | High-load designs may require services or resources not yet available |
| **Tools and operational access** | Are observability, backup, restore, and rollback in place? | Must add recovery capabilities before high-risk migrations |
| **Coordination capacity** | Can client, backend, QA, and operations move on the same schedule? | Favor multi-version compatibility paths and phased rollouts |
| **Maintenance budget** | Who maintains the solution after release? | Avoid complex mechanisms if no one can monitor and operate them |

Sometimes an algorithmically optimal solution is suboptimal under real conditions. Adding a message broker just to process one small job can create management overhead outweighing benefits; conversely, building a DIY queue inside a database for high traffic and multiple consumers can make code less reliable. Decisions must rest on real load, delivery requirements, and operational capacity.

**Human limits** also affect quality: a module where only one person understands the whole flow can be riskier than a slightly longer module with clear separation of responsibilities, documentation, and tests so others can take over.

## 5. Java Example: Improving Error Expression While Still Supporting Old Callers

Suppose a Java library has a long-standing contract: `find(String id)` returns a `User` object, or `null` when not found. The team wants newer callers to handle missing data more explicitly via `Optional<User>`. **Changing the return type of `find` itself** to `Optional<User>` will break callers compiling against `User` and programs depending on the old binary signature.

A gradual transition path is keeping the old method and adding a new one:

```java
import java.util.Objects;
import java.util.Optional;

public final class UserDirectory {
    public record User(String id, String displayName) {}

    public interface UserRepository {
        Optional<User> findById(String id);
    }

    private final UserRepository repository;

    public UserDirectory(UserRepository repository) {
        this.repository = Objects.requireNonNull(repository);
    }

    // Old contract: returns null when not found.
    @Deprecated(since = "2.0")
    public User find(String id) {
        return repository.findById(id).orElse(null);
    }

    // New contract: caller must handle the missing-data case.
    public Optional<User> findOptional(String id) {
        return repository.findById(id);
    }
}
```

With Java 17 or later, this example compiles if placed in `UserDirectory.java`. The old method still exists with the same name, parameter, and return type; **assuming repository behavior and other conditions remain unchanged**, old callers do not have to change immediately. New callers can write:

```java
UserDirectory.User user = directory.findOptional("u-123")
        .orElseThrow(() -> new IllegalArgumentException("User not found"));
```

In a real system, additional decisions and tests are needed: how `null` input is handled, whether database access errors change, which features treat `null` as valid, and when the old API may be removed. `@Deprecated` is a migration guidance signal; it **does not block** old callers and does not guarantee the method can be deleted in the next release.

### 5.1. Contract Tests for Both User Groups

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.Optional;
import org.junit.jupiter.api.Test;

class UserDirectoryTest {
    @Test
    void oldContractReturnsNullForMissingUser() {
        UserDirectory directory = new UserDirectory(id -> Optional.empty());
        assertNull(directory.find("missing"));
    }

    @Test
    void newContractReturnsEmptyOptionalForMissingUser() {
        UserDirectory directory = new UserDirectory(id -> Optional.empty());
        assertTrue(directory.findOptional("missing").isEmpty());
    }
}
```

This is a unit-level behavioral test example. If the library is published to other projects, you also need to verify that existing callers compile or link against the new version and confirm the public API preserves the actual contract. If it is an HTTP API, contract tests with JSON requests/responses and status codes are needed; the Java test above is not sufficient to replace them.

### 5.2. When to Use an Adapter Layer?

An **adapter** or **facade** can preserve an old interface at the boundary while internal logic is improved. This approach fits when multiple callers need to migrate in phases. It also has a cost: an extra layer to maintain and the risk of keeping two business representations for too long. Therefore, each adapter layer should come with an owner, usage measurement, and criteria for sunsetting support.

## 6. Data Change Example: Rolling Deployments Disallow Arbitrary Schema Changes

Suppose a system stores customer names in a `full_name` column and wants to split it into `given_name` and `family_name` to support search. API servers are deployed server group by server group. For a period of time, old and new versions **concurrently read from and write to the same database**.

A direct operation “drop `full_name`, add two new columns, then deploy” will break old servers immediately; if the application needs to roll back, the old version may also fail to read post-migration data.

An **expand → migrate → contract** path is usually easier to control:

| Phase | Action | What to verify |
| --- | --- | --- |
| **Expand** | Add new columns without dropping the old column; update code to tolerate both forms | Old version still runs; new version handles un-backfilled data |
| **Migrate** | Backfill in batches, prepare data-sync policy while two versions coexist | No lost values; job can re-run safely; new data stays accurately updated |
| **Switch** | Gradually switch read/write logic, monitor caller counts and post-deploy errors | No critical legacy read paths remain; rollback remains feasible |
| **Contract** | Drop old column/behavior only when transition conditions are met | No old versions still depend on it; verified backup/recovery path exists |

For personal names, splitting `full_name` into given and family names **is not a deterministic transformation**: name structures vary across cultures and cannot be reliably inferred from a single string. Thus, before writing a backfill script, define business rules and cases needing re-entry; if no reliable rule exists, `full_name` can be kept while adding the new structure for confirmed records.

A real rollout may need dual-writes, triggers, sync jobs, or source-of-truth precedence rules during the transition. **Dual-writes are not automatically atomic** across two targets; when one write succeeds and the other fails, there must be a way to detect and reconcile discrepancies. Depending on the DBMS, adding columns or creating indexes on large tables can also cause locks or load spikes. Test on representative data and scale before scheduling production runs.

### Rollback Rules Must Be Thought Through in Advance

Application code rollback is only safe when the old version still understands the data and configuration after the new version was deployed. Destructive data migrations such as dropping columns, lossy type conversions, or one-way overwrites usually **cannot be undone** merely by redeploying the previous build. Define backup, restore, or reverse-conversion options beforehand, along with acceptable time limits.

## 7. Prioritizing Work When Time and Resources Are Fixed

Consider a **hypothetical** scenario: a team has one week before release, one developer owning payments, and one QA engineer with limited availability. The team discovers three issues:

1. Possible duplicate charges on timeout, directly affecting customer money.
2. The transaction handler class is long, hard to read, and has many duplicated branches.
3. Variable names and log formats are inconsistent on a rarely used reporting screen.

Do not prioritize solely by what is “easiest to do first”. The team must weigh **consequences of failure**, likelihood, number of people affected, solution uncertainty, implementation effort, and verifiability. Under the assumptions above, prioritize fixing the duplicate-charge risk along with related tests and monitoring; then use remaining time to improve code sections that change frequently. Standardizing low-risk log names can move to the next cycle.

A transparent decision table might look like this:

| Task | Impact if skipped | Urgency | Verification cost | Choice in example |
| --- | --- | --- | --- | --- |
| Prevent duplicate charges after timeout | Very high, financial impact | High | Requires integration tests and reconciliation | **Do first**, keep change scope tight |
| Split large transaction class | Increases long-term maintenance and regression risk | Medium | Can be high if tests are lacking | Split area adjacent to bug, plan the rest |
| Standardize log names on report screen | Mainly affects readability | Low | Low | Do later if time budget remains |

A rough risk score like `impact × likelihood` can be used, but only as a discussion aid. Subjective scores **do not replace** evidence from incidents, traffic data, severity, and testing. A rare incident causing data loss should not be ranked low simply because estimated probability is small.

### 7.1. Set a Non-Negotiable Minimum Baseline

When timelines are compressed, distinguish:

- **Mandatory conditions:** financial and data correctness, security, critical contracts, recoverability, tests for dangerous paths.
- **Reducible scope:** refactoring breadth, documentation improvements for untouched areas, unverified optimizations.
- **Managed deferrals:** quality improvements with low current impact, with a designated owner and review date.

“Defer” must have evidence and an owner; otherwise, today's time constraint becomes a recurring source of bugs for months to come.

## 8. Technical Debt: Trade-Off Decisions Need a Review Date

**Technical debt** expresses the future cost arising from a suboptimal technical choice or a gap in design, testing, documentation, or architecture. Not every messy snippet is debt worth prioritizing; nor is every workaround wrong. A short-term adapter to preserve compatibility can be a reasonable choice if tracked and removed on time.

Technical debt can accrue “interest” in the form of: every new feature requiring edits in many places, every release requiring manual regression testing, rising bug counts, or longer onboarding. However, do not attach a specific cost figure without supporting data.

When accepting a temporary workaround, record at least:

| Field | What to record |
| --- | --- |
| Decision | What is done in this cycle and what is deferred |
| Cause | Which time, compatibility, or staffing constraint forced this choice |
| Expected consequences | Added technical risk, complexity, and maintenance activities |
| Safety conditions | Tests, monitoring, rollback, or data constraints that must still hold |
| Owner | Who understands the decision and can coordinate remediation |
| Review milestone | After a release milestone, when legacy caller share drops below a threshold, or next time that code area changes |

A short note in an issue, ADR (*Architecture Decision Record*), or team doc usually suffices if it helps teammates understand why two APIs currently coexist. Do not build a process heavier than the decision's impact.

### Signs Debt Should Be Paid Early

- The same area causes repeated incidents and each fix breaks another behavior.
- Updating the API requires editing many compatibility branches that no longer have real users.
- Testing and deployment times grow noticeably due to inability to isolate behavior.
- A critical business requirement is blocked by legacy data structures or constraints.

If no significant impact has appeared yet, continuing to monitor can also be a reasonable choice. Paying down debt should be based on observed impact and opportunity cost.

## 9. An Explainable, Verifiable Decision Process

When facing a change request, go step by step:

1. **Write down the goal clearly:** what is being improved — reducing bugs, increasing readability, extending modifiability, or meeting a business need? By what signals will success be measured?
2. **Identify what cannot break:** API contracts, data invariants, runtime versions, user behavior, security and recovery requirements.
3. **Clarify limits:** time until release, people who understand the system, QA capacity, infrastructure, budget, and partner team schedules.
4. **Propose at least two viable options:** e.g., a small change with tests vs. partial refactoring. Do not compare only against an impractical ideal.
5. **Compare impact and verification cost:** which option reduces the most risk within allowed time; which introduces new dependencies or technical debt?
6. **Choose a transition strategy:** adapter, versioning, feature flag, staged rollout, expand–contract, measuring legacy API usage; state conditions for ending support.
7. **Verify and observe:** use contract tests, regression tests, migration/rollback rehearsals, metrics, and real signals to confirm assumptions.
8. **Re-evaluate after the change:** did the solution achieve the goal, which constraints changed, and what work remains for the next cycle?

A short decision template can be used by both authors and reviewers:

```text
Goal: Reduce errors when looking up nonexistent users.
Compatibility to preserve: find(String) still returns null when absent.
Constraints: 5 days before release; partner apps cannot upgrade simultaneously.
Option: Add findOptional(String), keep find(String) and mark deprecated.
Verification: Tests for both old and new APIs; test with active callers.
Remaining risk: Two call paths coexist, requiring temporary maintenance.
Review milestone: After measuring remaining consumers on the old API.
```

This template is helpful because it turns often-overlooked assumptions — especially compatibility contracts and when legacy paths will be removed — into discussable information.

## 10. Self-Assessment Scenarios

**Scenario A — Shared library.** You want to change a Java method from returning `null` to throwing an exception so callers catch errors sooner. Five projects use the library; two cannot upgrade this month.

Identify the old contract, semantic differences of the new behavior, compatibility preservation options, and test types needed. Hint: consider a clearly named new API, keeping the old API with deprecation warnings, or releasing the breaking change only in a major version with a migration plan.

**Scenario B — Column type change.** A transactions table stores money in a type with insufficient precision. Changing the column type needs time for migration rehearsal; release is in three days.

Distinguish **preventing new bad data**, **fixing existing data**, and **changing the schema**. Which steps need transactions, backups, result comparisons, and rollback testing? If safety evidence is not yet sufficient, how can release scope be limited while still protecting data?

**Scenario C — Shortage of operators.** A team wants to introduce a new queue technology to handle a periodic task. Currently only one person knows how to configure and recover this technology.

Evaluate current load, reliability requirements, simpler alternatives, observability, and on-call cost. When do the benefits of the new queue outweigh maintenance costs and single-person dependency?

For each scenario, write a decision with **constraints, options, remaining risks, and verification plan**. A good answer does not necessarily pick the newest option; it must explain why the option meets the scenario's goals and limits.

## 11. Key Takeaways

- Source code quality must be evaluated relative to existing commitments. A change that makes code more readable yet breaks behavior or data currently relied upon can reduce overall system quality.
- Compatibility spans **API, behavioral, data, binary, runtime, and operational** dimensions; merely compiling does not prove full compatibility.
- Deadlines force teams to choose **scope and priority**. Correctness, data safety, and recoverability should not be cut just to hit a delivery date superficially.
- Resources include domain understanding, testing capability, operational access, and long-term maintenance capacity, beyond developer headcount.
- Transitional solutions like adapters, versioning, or expand–contract break large changes into verifiable steps; measure usage and explicitly record removal criteria.
- Intentional trade-offs must be **documented, monitored, and revisited**. That is how source code stays reliable, reasonably understandable, and changeable under real constraints.
