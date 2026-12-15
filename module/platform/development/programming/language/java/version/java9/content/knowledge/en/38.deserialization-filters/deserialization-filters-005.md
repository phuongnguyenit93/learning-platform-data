# The Three Statuses: ALLOWED, REJECTED, and UNDECIDED

In a sequential filter chain, each filter can produce one of three outcomes: allow, reject, or make no decision. These three statuses separate two questions: whether the filter applies to the current request, and if so, what the policy outcome is.

`ALLOWED` means the filter makes an allow decision. `REJECTED` means the filter makes a reject decision. `UNDECIDED` means the filter lacks sufficient grounds or is not responsible for this case; the next filter is given the authority to evaluate.

These three statuses form an application-defined decision model, not a built-in JDK enum. They are useful when building pipelines for permission checks, business rules, request validation, or multi-layered policies. You must clearly define how results are combined, because the same triad of statuses can be used with different decision algorithms.

## 1. Exact Meaning of Each Status

| Status | Meaning | Typical Behavior in a Chain |
|---|---|---|
| `ALLOWED` | The filter has grounds and permits the request | Returns an allow result according to the chosen combination algorithm |
| `REJECTED` | The filter has grounds and rejects the request | Returns a reject result according to the chosen combination algorithm |
| `UNDECIDED` | The filter makes no decision | Continues evaluating the next filter |

`UNDECIDED` does not mean allow, nor does it mean reject. It is equivalent to the filter abstaining: this filter does not decide the current case. Another filter or the default policy will determine the final outcome.

For example, a filter checking a blocklist is only responsible for detecting locked accounts:

- Locked account → `REJECTED`.
- Account not on the lock list → `UNDECIDED`.

The second outcome cannot be interpreted as the account having been granted permission. That filter merely confirms it has no reason to block; other rules still need to run.

Conversely, if a filter is responsible for checking a mandatory condition and that condition fails, it should return `REJECTED` instead of `UNDECIDED`. Use `UNDECIDED` only when the filter genuinely makes no decision.

## 2. First-Decisive Algorithm: The First Outcome Ends the Chain

A common way to combine filters is sequential evaluation in priority order:

1. Run the first filter.
2. If the result is `UNDECIDED`, run the next filter.
3. If the result is `ALLOWED` or `REJECTED`, stop and return that result.
4. If all filters return `UNDECIDED`, apply the default decision.

This is the first-decisive algorithm (or first-applicable when each filter returns a decision only when its rule applies). Filter order has a direct impact: the first filter that makes a decision wins.

```text
Request
  |
  v
Filter 1 -- UNDECIDED --> Filter 2
  |                         |
  | ALLOWED / REJECTED      | UNDECIDED
  v                         v
Return decision           Filter 3
                              |
                    ALLOWED / REJECTED
                              |
                              v
                        Return decision

All filters UNDECIDED
          |
          v
   Default decision
```

For access control policies, place global deny rules such as locked accounts or forbidden requests before allow rules. If an allow filter runs first, a first-decisive chain stops and never sees a subsequent deny rule.

If the policy uses deny-by-default, all filters returning `UNDECIDED` will lead to `REJECTED`. This is fail-closed: without an explicit allow decision, permission is not granted.

## 3. Do Not Confuse UNDECIDED With a Passing Check

There are three distinct situations:

- **Rule does not apply:** The filter is not in charge of that request type → `UNDECIDED`.
- **Rule applies and condition passes:** The filter has confirmed allowance → `ALLOWED`.
- **Rule applies and condition fails:** The filter has confirmed rejection → `REJECTED`.

Do not write a filter like this:

```java
Decision evaluate(Request request) {
    if (request.isAdmin()) {
        return Decision.ALLOWED;
    }
    return Decision.UNDECIDED;
}
```

This code is only valid if the admin filter is not responsible for rejecting non-admins. If the business requirement is "only admins may perform this action," non-admins must receive `REJECTED`. If other allow mechanisms exist, `UNDECIDED` may be more appropriate.

Define each filter's responsibility before choosing statuses. Otherwise, a filter can inadvertently turn a mandatory condition into an optional one.

## 4. Java 17 Example: Ordered Decision Chain

The example below models a policy with three rules:

1. Locked accounts are always rejected.
2. Trusted clients are allowed.
3. Admin roles are allowed.
4. If no rule decides, reject by default.

Filters that do not apply return `UNDECIDED`. A filter that decides returns `ALLOWED` or `REJECTED` and terminates the chain. The attributes in the record are test data only; in a real application, account state and identity must come from server-side authentication sources, never trusting client-submitted booleans.

**Main.java**

```java
import java.util.List;
import java.util.Objects;

public class Main {
    enum Decision {
        ALLOWED,
        REJECTED,
        UNDECIDED
    }

    record Request(
            String name,
            boolean blocked,
            boolean trusted,
            boolean admin) {
    }

    @FunctionalInterface
    interface DecisionFilter {
        Decision evaluate(Request request);
    }

    record NamedFilter(String name, DecisionFilter filter) {
    }

    record Evaluation(
            Decision decision,
            String source,
            List<String> trace) {
    }

    static Evaluation evaluate(
            Request request,
            List<NamedFilter> filters) {

        var trace = new java.util.ArrayList<String>();

        for (NamedFilter filter : filters) {
            Decision decision = Objects.requireNonNull(
                    filter.filter().evaluate(request),
                    "Filter returned null: " + filter.name());

            trace.add(filter.name() + "=" + decision);

            if (decision != Decision.UNDECIDED) {
                return new Evaluation(
                        decision,
                        filter.name(),
                        List.copyOf(trace));
            }
        }

        trace.add("default=REJECTED");
        return new Evaluation(
                Decision.REJECTED,
                "default",
                List.copyOf(trace));
    }

    public static void main(String[] args) {
        List<NamedFilter> filters = List.of(
                new NamedFilter(
                        "blocklist",
                        request -> request.blocked()
                                ? Decision.REJECTED
                                : Decision.UNDECIDED),
                new NamedFilter(
                        "trusted-client",
                        request -> request.trusted()
                                ? Decision.ALLOWED
                                : Decision.UNDECIDED),
                new NamedFilter(
                        "admin-role",
                        request -> request.admin()
                                ? Decision.ALLOWED
                                : Decision.UNDECIDED)
        );

        List<Request> requests = List.of(
                new Request("blocked-trusted", true, true, false),
                new Request("trusted", false, true, false),
                new Request("admin", false, false, true),
                new Request("guest", false, false, false)
        );

        for (Request request : requests) {
            Evaluation result = evaluate(request, filters);

            System.out.println(
                    request.name() + ": "
                    + String.join(" -> ", result.trace())
                    + " => " + result.decision()
                    + " (by " + result.source() + ")");
        }
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac --release 17 -Xlint:all Main.java
java Main
```

Stdout result:

```text
blocked-trusted: blocklist=REJECTED => REJECTED (by blocklist)
trusted: blocklist=UNDECIDED -> trusted-client=ALLOWED => ALLOWED (by trusted-client)
admin: blocklist=UNDECIDED -> trusted-client=UNDECIDED -> admin-role=ALLOWED => ALLOWED (by admin-role)
guest: blocklist=UNDECIDED -> trusted-client=UNDECIDED -> admin-role=UNDECIDED -> default=REJECTED => REJECTED (by default)
```

Observe each case:

- `blocked-trusted` is rejected right at the first filter. Being a trusted client cannot override a higher-priority block rule.
- `trusted` is allowed at the second filter. The admin filter does not need to run.
- `admin` passes through the first two filters with `UNDECIDED` and is allowed by the third filter.
- `guest` is not decided by any filter. The default policy rejects it.

The `trace` list shows which filters ran and which filter made the decision. In production, you can log the trace at DEBUG level to diagnose policies; avoid logging sensitive request data.

## 5. Filter Order and Combination Policies

First-decisive is an option, not a mandatory rule for every three-state system. Choose a combination algorithm that matches the semantics of your filters.

| Algorithm | How It Combines | When Suitable |
|---|---|---|
| First-decisive | The first non-UNDECIDED decision ends the chain | Rules have an explicit priority order |
| Deny-overrides | Any REJECTED wins; if no REJECTED and an ALLOWED exists, allow | Every deny rule must be respected |
| Allow-overrides | Any ALLOWED wins; if no ALLOWED and a REJECTED exists, reject | One allow source suffices per policy |
| Unanimous | Any REJECTED rejects; allow only when at least one ALLOWED exists and no REJECTED/unhandled UNDECIDED per rule | Multiple parties must agree |

With deny-overrides, you cannot stop immediately upon seeing `ALLOWED`, because a subsequent filter might still return `REJECTED`. You can stop immediately upon seeing `REJECTED` if policy dictates that a single rejection suffices.

With first-decisive, both `ALLOWED` and `REJECTED` end the chain. With deny-overrides, `ALLOWED` is only an allow vote and evaluation must continue checking remaining filters. Do not mix these two approaches in the same pipeline without clearly defined rules.

## 6. Choosing a Default Decision

If all filters return `UNDECIDED`, the system must have a final decision. Do not allow this status to implicitly turn into an allowance.

| Default | Behavior | Notes |
|---|---|---|
| `REJECTED` | Reject when no allow rule matches | Appropriate for authorization and allowlists |
| `ALLOWED` | Allow when no deny rule matches | Appropriate only when business rules explicitly specify open-by-default |
| Return undecided status | Delegate handling to the calling layer | Use only when the API contract requires another layer to decide |

For access rights, deny-by-default is usually safer. When there is a configuration mistake, missing filter, or a request matching no rule, the system will not accidentally grant permission.

Not every pipeline is authorization. For routing or classification filters, the final outcome might be "no matching handler" rather than `REJECTED`. Represent that case explicitly with a distinct result type or business error rather than assigning a misleading security meaning.

## 7. Organizing Filters for Maintainability

Each filter should have a small responsibility and be independently testable:

- Checking account status.
- Checking request type or resource scope.
- Checking roles or permissions.
- Checking time-based limits or quotas.
- Applying the default policy at the end of the chain.

A filter's name should reflect the condition it decides. Avoid a monolithic filter that authenticates identity, checks quotas, decides permissions, and writes logs all at once.

Rules should be configured or ordered in one place. Do not let individual filters dynamically add other filters to the chain while evaluating a request, as that makes order and results unpredictable.

If the filter list can change at runtime, create an immutable snapshot for each evaluation. This prevents a request from running half on old configuration and half on new configuration.

## 8. Handling Errors in Filters

An exception inside a filter is not automatically equivalent to `UNDECIDED`. The two states have different meanings:

- `UNDECIDED` is a valid business outcome: the filter does not decide.
- An exception is a technical or execution error: the filter could not complete evaluation per its contract.

Do not catch all exceptions and return `UNDECIDED`. Doing so can cause database access failures, authentication errors, or configuration errors to be interpreted as "this filter doesn't care," allowing a downstream allow filter to grant permission.

Choose an explicit error policy:

1. For access control, an error in a mandatory filter should typically fail-closed, returning an error or rejecting per contract.
2. For optional filters, return `UNDECIDED` only when valid data indicates the filter does not apply.
3. Log errors at a layer with sufficient context, without logging tokens or secret data.
4. Never silently swallow exceptions.

## 9. Distinguishing From Built-In Java Filtering APIs

Do not confuse this three-state model with every JDK API named filter:

- `java.util.function.Predicate<T>` returns a boolean: `true` or `false`. It has no `UNDECIDED` state.
- `Stream.filter(predicate)` retains elements when the predicate returns `true` and drops them when it returns `false`. It does not implement a three-state policy.
- `java.util.logging.Filter` uses `isLoggable(LogRecord)` returning a boolean to decide whether a log record is written.
- `System.Logger` and JUL levels control logging severity, not three-state authorization outcomes.

If an application needs three states, define a domain-appropriate enum and interface as in the example. Do not shoehorn `UNDECIDED` into a boolean by defaulting to `true`; that can turn a non-applicable filter into an allow filter.

## 10. Testing Branches and Ordering

A test suite should cover at least:

| Case | Expected Result |
|---|---|
| First filter rejects | REJECTED; subsequent filters do not run |
| First filter undecided, later filter allows | ALLOWED |
| Multiple filters undecided, last filter allows | ALLOWED |
| All filters undecided | Default decision applied |
| Reject filter after allow filter in first-decisive | Reject filter does not run |
| Filter returns null | Contract error reported, not treated as UNDECIDED |
| Filter throws exception | Defined error policy applied |

Testing ordering is especially important. Testing each filter in isolation does not prove the pipeline combines them properly. Tests are needed to verify short-circuiting, that filters do not run after a final decision, and the default when no filter decides.

## 11. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating UNDECIDED as ALLOWED | Unchecked requests still receive permission | Only ALLOWED is an allow decision |
| Treating UNDECIDED as REJECTED immediately at every filter | Chain cannot pass control to subsequent filters | Continue when a filter abstains |
| No default decision | Final outcome is undefined | Explicitly declare a default |
| Placing allow before global deny in first-decisive | Allow rule can shadow deny rule | Place deny with higher priority first or choose deny-overrides |
| Mixing first-decisive with deny-overrides | Behavior changes depending on filter position | Pick one clear combination algorithm |
| Catching exceptions and returning UNDECIDED | Technical errors are masked and may open a path to allow | Separate execution errors from abstaining |
| Returning null | Caller does not know whether it is an error or a fourth state | Require returning one of the three enum values |
| Filters with non-idempotent side effects | Hard to test and hard to reuse | Keep evaluation pure; execute side effects after the decision |

## 12. Design Checklist

- Does the enum have exactly three statuses, and do their names reflect the domain accurately?
- Does each filter clearly define when to return `ALLOWED`, `REJECTED`, and `UNDECIDED`?
- Does `UNDECIDED` genuinely mean "no decision" rather than "condition passed"?
- Is the combination algorithm first-decisive, deny-overrides, or another defined policy?
- Is the priority order of filters defined and tested?
- Is the default decision when all filters are undecided clear?
- Are exceptions and nulls handled separately rather than turned into `UNDECIDED`?
- Is there sufficient tracing or logging to explain why a request was allowed or rejected?
- Do identity/permission attributes come from trusted server-side sources?
- Are there tests for short-circuiting, default decisions, ordering, and filter errors?

The three statuses `ALLOWED`, `REJECTED`, and `UNDECIDED` allow a filter chain to clearly express the difference between making a decision and abstaining. In a first-decisive policy, `UNDECIDED` delegates evaluation to the next filter; `ALLOWED` or `REJECTED` terminates the chain; if no filter decides, the default applies. Choose the combination algorithm, priority order, and default decision before implementation to avoid inadvertently permitting unverified requests.