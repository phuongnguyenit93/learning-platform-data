# Simulating a Reconciler to Converge Current State to Desired State

In this hands-on exercise, you will build a small reconciler in Java to bring a service's configuration from its current state to a desired state. The reconciler reads desired state, observes actual state, computes the diff, produces the required actions, and re-verifies the outcome.

The exercise simulates how a controller works in a declarative system. Operators only declare how many replicas a service should have, which image to run, and which configuration version to use. The reconciler decides which fields must be updated. Another controller loop can continue observing readiness and re-running reconciliation until the system converges.

You will practice core principles of Declarative Programming: declaring target state, separating decisions from mutations, keeping the planning function pure, making actions safe to repeat, and distinguishing configuration state from operational state.

The lesson uses Java 17 or later with no external libraries. We simulate a simple Deployment in memory to focus on reconciler semantics.

## 1. Exercise Objectives

After this lab, you will be able to:

- Represent desired state and observed state with explicit data types.
- Compare two states and generate a deterministic plan.
- Separate a pure planner from the adapter executing changes.
- Write set-to-value actions so they are idempotent.
- Distinguish an updated spec from a ready workload.
- Handle partial failures and retries by re-reading state.
- Prove that repeated reconciliation produces no extra changes once converged.
- Design tests for drift, readiness, partial failure, and field ownership.

## 2. Context and Requirements

The **catalog-api** service is currently running with this configuration:

| Attribute | Current state |
|---|---|
| Replicas | 2 |
| Image | catalog-api:2.3.0 |
| Config version | catalog-config-v7 |
| Ready replicas | 2 |
| Generation | 4 |
| Observed generation | 4 |

The development team wants the desired state to be:

| Attribute | Desired state |
|---|---|
| Replicas | 3 |
| Image | catalog-api:2.4.1 |
| Config version | catalog-config-v8 |

The reconciler must detect three points of drift and generate actions to update the spec. Once the API accepts the changes, the underlying controller may take time to roll out new pods. Therefore, a matching spec does not yet mean the service is ready.

We use three concepts:

- **Desired state:** the configuration requested by the operator.
- **Observed state:** the configuration and status reported by the system at read time.
- **Convergence:** the observed spec matches the desired spec and readiness conditions are satisfied.

`readyReplicas` and `observedGeneration` are observed data managed by the controller/platform. The lab's reconciler only modifies image, config version, and replica count; it does not write readiness itself.

## 3. Reconciliation Rules

Before writing code, define the contract:

1. Deployment name must match between desired and observed state.
2. Replicas must not be negative.
3. Image and config version must be non-blank.
4. The planner only reads state and produces a list of actions; it performs no I/O.
5. Actions must set a field to a target value, never add/subtract relatively.
6. The reconciler writes only fields it owns.
7. After applying a plan or encountering an error, re-read observed state.
8. If an action fails, abort the current plan and retry on the next cycle from fresh state.
9. If the spec matches but readiness is insufficient, return a status indicating waiting for the controller.
10. Report `CONVERGED` only when the spec matches, the controller has observed the new generation, and enough replicas are Ready.

### 3.1. Loop Diagram

~~~mermaid
flowchart TD
    A[Read desired state] --> B[Read observed state]
    B --> C[Compute diff]
    C --> D{Any actions?}
    D -- Yes --> E[Apply idempotent actions]
    E --> F[Read observed state again]
    D -- No --> F
    F --> G{Spec matches?}
    G -- No --> H[Progressing or retry]
    G -- Yes --> I{Generation observed and ready?}
    I -- No --> J[Wait for controller]
    I -- Yes --> K[Converged]
    H --> A
    J --> A
~~~

This is a convergence loop. The reconciler does not need to remember which actions it sent previously; it reads the current state and recomputes what is still missing.

### 3.2. Why Must Actions Be Idempotent?

Suppose an action is "set replicas = 3". If the request times out and the reconciler resends it, the value remains 3. That action is idempotent with respect to spec state.

If the action were "increase replicas by 1", a retry could push replicas from 3 to 4. That is a relative operation and can double its effect.

In controllers, prefer expressing actions as "ensure image = X", "ensure replicas = N", and "ensure configVersion = V".

## 4. Setting Up the Project

Create a working directory, then create `ReconcileLab.java`. You can compile and run with JDK 17:

~~~bash
javac ReconcileLab.java
java ReconcileLab
~~~

If using an IDE, create a Java 17 project and place the code below into `ReconcileLab.java`. The entire example uses nested records and interfaces to keep the lab in a single file.

## 5. Step 1 — Modeling Desired State and Observed State

Start with two immutable records. The desired record holds only fields the user declares. The observed record adds runtime information such as readiness and generation.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public class ReconcileLab {

    record DesiredDeployment(
        String name,
        int replicas,
        String image,
        String configVersion
    ) {
        DesiredDeployment {
            if (name == null || name.isBlank()) {
                throw new IllegalArgumentException("name is required");
            }
            if (replicas < 0) {
                throw new IllegalArgumentException("replicas must be >= 0");
            }
            if (image == null || image.isBlank()) {
                throw new IllegalArgumentException("image is required");
            }
            if (configVersion == null || configVersion.isBlank()) {
                throw new IllegalArgumentException("configVersion is required");
            }
        }
    }

    record ObservedDeployment(
        String name,
        int replicas,
        String image,
        String configVersion,
        int readyReplicas,
        long generation,
        long observedGeneration
    ) {
        ObservedDeployment {
            if (name == null || name.isBlank()) {
                throw new IllegalArgumentException("name is required");
            }
            if (replicas < 0) {
                throw new IllegalArgumentException("replicas must be >= 0");
            }
            Objects.requireNonNull(image, "image");
            Objects.requireNonNull(configVersion, "configVersion");
            if (readyReplicas < 0 || readyReplicas > replicas) {
                throw new IllegalArgumentException("invalid readyReplicas");
            }
            if (generation < 0 || observedGeneration < 0) {
                throw new IllegalArgumentException("generation must be >= 0");
            }
            if (observedGeneration > generation) {
                throw new IllegalArgumentException(
                    "observedGeneration cannot exceed generation"
                );
            }
        }
    }
~~~

This is the beginning of the Java file. Subsequent code snippets go inside class `ReconcileLab`, before the final closing brace of the class.

### 5.1. Check Questions

- Why does desired state omit `readyReplicas`?
- Why does observed state have both `generation` and `observedGeneration`?
- If a user declares `replicas = -1`, should it be rejected in the parser, model, or planner?
- If the platform automatically attaches an annotation, should the reconciler delete that annotation?

Hint: manage only the fields belonging to the component's contract and ownership. Do not turn the entire observed object into data a single reconciler has authority to overwrite.

## 6. Step 2 — Defining Actions and the API Boundary

The planner produces actions describing what needs to be done. Actions do not access databases or call APIs themselves; they only know how to ask an adapter to apply a change.

~~~java
    interface DeploymentApi {
        ObservedDeployment get(String name);

        void setImage(String name, String image);

        void setConfigVersion(String name, String configVersion);

        void scale(String name, int replicas);
    }

    sealed interface Action
        permits SetImage, SetConfigVersion, ScaleReplicas {

        String description();

        void apply(DeploymentApi api, String name);
    }

    record SetImage(String value) implements Action {
        @Override
        public String description() {
            return "Set image to " + value;
        }

        @Override
        public void apply(DeploymentApi api, String name) {
            api.setImage(name, value);
        }
    }

    record SetConfigVersion(String value) implements Action {
        @Override
        public String description() {
            return "Set config version to " + value;
        }

        @Override
        public void apply(DeploymentApi api, String name) {
            api.setConfigVersion(name, value);
        }
    }

    record ScaleReplicas(int value) implements Action {
        @Override
        public String description() {
            return "Scale replicas to " + value;
        }

        @Override
        public void apply(DeploymentApi api, String name) {
            api.scale(name, value);
        }
    }
~~~

`DeploymentApi` is the boundary between reconciliation logic and external systems. In the lab, we use an in-memory implementation. In real applications, the adapter might call the Kubernetes API, a cloud API, or a deployment management service.

### 6.1. Why Not Call the API Inside the Planner?

The planner must be repeatable on the same inputs and produce the same plan. If the planner both diffs and mutates resources, tests become hard to isolate and previewing changes can cause side effects.

Separating the planner lets us:

- Unit-test diffing without a cluster.
- Display the plan before applying.
- Compare plans across two policy versions.
- Add logging and approvals at the execution boundary.
- Swap adapters without changing decision logic.

## 7. Step 3 — Writing a Pure Planner

The planner takes desired state and observed state, then returns an action list in deterministic order.

~~~java
    static List<Action> plan(
        DesiredDeployment desired,
        ObservedDeployment actual
    ) {
        if (!desired.name().equals(actual.name())) {
            throw new IllegalArgumentException("deployment name mismatch");
        }

        List<Action> actions = new ArrayList<>();

        if (!desired.image().equals(actual.image())) {
            actions.add(new SetImage(desired.image()));
        }

        if (!desired.configVersion().equals(actual.configVersion())) {
            actions.add(new SetConfigVersion(desired.configVersion()));
        }

        if (desired.replicas() != actual.replicas()) {
            actions.add(new ScaleReplicas(desired.replicas()));
        }

        return List.copyOf(actions);
    }
~~~

The plan has a stable order: image, config version, then replica count. In the lab, this ordering simply makes output and tests deterministic. Real systems must choose ordering based on rollout strategy, availability, quotas, and inter-field dependencies.

### 7.1. Checking Purity

The planner does not mutate `desired`, does not mutate `actual`, calls no APIs, and reads no clock. Given the same two records, it always yields the same action list.

This property is testable:

~~~java
List<Action> first = plan(desired, actual);
List<Action> second = plan(desired, actual);

if (!first.equals(second)) {
    throw new AssertionError("planner must be deterministic");
}
~~~

### 7.2. Why Return an Immutable List?

`List.copyOf` prevents callers from modifying the plan after creation. This turns the plan into a clear artifact that can be logged, reviewed, or compared.

## 8. Step 4 — Simulating a Stateful Mutable API

Create a simple implementation storing observed state in memory. Each spec update increments `generation`. Readiness does not rise immediately because the controller needs time to process.

~~~java
    static final class InMemoryDeploymentApi implements DeploymentApi {
        private ObservedDeployment state;
        private boolean failNextScale;

        InMemoryDeploymentApi(ObservedDeployment initial) {
            this.state = Objects.requireNonNull(initial);
        }

        @Override
        public ObservedDeployment get(String name) {
            checkName(name);
            return state;
        }

        @Override
        public void setImage(String name, String image) {
            checkName(name);
            if (state.image().equals(image)) {
                return;
            }

            state = new ObservedDeployment(
                state.name(),
                state.replicas(),
                image,
                state.configVersion(),
                0,
                state.generation() + 1,
                state.observedGeneration()
            );
        }

        @Override
        public void setConfigVersion(String name, String configVersion) {
            checkName(name);
            if (state.configVersion().equals(configVersion)) {
                return;
            }

            state = new ObservedDeployment(
                state.name(),
                state.replicas(),
                state.image(),
                configVersion,
                0,
                state.generation() + 1,
                state.observedGeneration()
            );
        }

        @Override
        public void scale(String name, int replicas) {
            checkName(name);

            if (failNextScale) {
                failNextScale = false;
                throw new IllegalStateException("simulated API failure");
            }

            if (state.replicas() == replicas) {
                return;
            }

            int ready = Math.min(state.readyReplicas(), replicas);
            state = new ObservedDeployment(
                state.name(),
                replicas,
                state.image(),
                state.configVersion(),
                ready,
                state.generation() + 1,
                state.observedGeneration()
            );
        }

        void failNextScale() {
            failNextScale = true;
        }

        void markReady(int readyReplicas) {
            int ready = Math.min(readyReplicas, state.replicas());
            state = new ObservedDeployment(
                state.name(),
                state.replicas(),
                state.image(),
                state.configVersion(),
                ready,
                state.generation(),
                state.generation()
            );
        }

        private void checkName(String name) {
            if (!state.name().equals(name)) {
                throw new IllegalArgumentException("deployment not found");
            }
        }
    }
~~~

When image or config changes, the lab resets ready replicas to 0 to simulate a rollout requiring restarts. This is a simplifying assumption for the exercise, not a universal rule of all orchestrators.

`markReady` simulates the underlying controller having processed the new generation and reporting replicas ready. The reconciler does not call this method; that responsibility belongs to the workload management system.

In this simulated adapter, each setter performs a separate spec update and increments generation. Real APIs may patch multiple fields in a single request to avoid triggering multiple rollouts; choose granularity according to the platform's contract and atomic update capabilities.

## 9. Step 5 — Writing the Reconcile Loop

The reconcile loop performs four tasks:

1. Read observed state.
2. Compute the plan.
3. Apply actions until finished or an error occurs.
4. Re-read state and classify the outcome.

~~~java
    enum Status {
        CONVERGED,
        WAITING_FOR_CONTROLLER,
        PROGRESSING,
        RETRY_PENDING
    }

    record Result(
        Status status,
        List<Action> actions,
        ObservedDeployment observed,
        String detail
    ) {
        Result {
            actions = List.copyOf(actions);
        }
    }

    static boolean specMatches(
        DesiredDeployment desired,
        ObservedDeployment actual
    ) {
        return desired.name().equals(actual.name())
            && desired.replicas() == actual.replicas()
            && desired.image().equals(actual.image())
            && desired.configVersion().equals(actual.configVersion());
    }

    static Result reconcile(
        DesiredDeployment desired,
        DeploymentApi api
    ) {
        ObservedDeployment before = api.get(desired.name());
        List<Action> actions = plan(desired, before);

        String failure = null;

        for (Action action : actions) {
            try {
                action.apply(api, desired.name());
            } catch (RuntimeException exception) {
                failure = action.description()
                    + " failed: "
                    + exception.getClass().getSimpleName();
                break;
            }
        }

        ObservedDeployment after = api.get(desired.name());

        if (failure != null) {
            return new Result(
                Status.RETRY_PENDING,
                actions,
                after,
                failure
            );
        }

        if (!specMatches(desired, after)) {
            return new Result(
                Status.PROGRESSING,
                actions,
                after,
                "Observed spec still differs from desired spec"
            );
        }

        boolean generationObserved =
            after.observedGeneration() >= after.generation();

        boolean replicasReady =
            after.readyReplicas() >= desired.replicas();

        if (!generationObserved || !replicasReady) {
            return new Result(
                Status.WAITING_FOR_CONTROLLER,
                actions,
                after,
                "Spec matches; waiting for generation and readiness"
            );
        }

        return new Result(
            Status.CONVERGED,
            actions,
            after,
            "Desired spec and readiness are satisfied"
        );
    }
~~~

### 9.1. Meaning of Status Values

| Status | Meaning |
|---|---|
| CONVERGED | Spec matches, generation is observed, and enough replicas are Ready |
| WAITING_FOR_CONTROLLER | Spec matches, but rollout/readiness is not yet complete |
| PROGRESSING | Actions ran, but observed spec still differs |
| RETRY_PENDING | An action failed; must re-read and reconcile in the next cycle |

In production systems, state-read failures, authorization failures, missing resources, and version conflicts should have distinct error categories. The lab groups action failures under `RETRY_PENDING` to focus on retry behavior.

`Result.actions` holds the planned action list. When the status is `RETRY_PENDING`, this list does not imply all actions succeeded; inspect observed state to determine actual progress.

### 9.2. Never Replay an Old Plan Blindly

If an action fails partway through, preceding actions may already have succeeded. The next cycle must call `reconcile` again, read the new actual state, and compute a fresh plan.

For instance, image and config were updated, then scale failed. On the next run, the planner produces only `ScaleReplicas(3)`. This is why state is the source of truth; there is no need to persist and replay the entire old action list.

## 10. Step 6 — Running the Convergence Scenario

Append the `main` method at the end of the class:

~~~java
    static void printResult(String label, Result result) {
        System.out.println(label + ": " + result.status());

        if (result.actions().isEmpty()) {
            System.out.println("  No actions required");
        } else {
            result.actions().forEach(action ->
                System.out.println("  " + action.description())
            );
        }

        System.out.println("  " + result.detail());
    }

    public static void main(String[] args) {
        DesiredDeployment desired = new DesiredDeployment(
            "catalog-api",
            3,
            "catalog-api:2.4.1",
            "catalog-config-v8"
        );

        InMemoryDeploymentApi api = new InMemoryDeploymentApi(
            new ObservedDeployment(
                "catalog-api",
                2,
                "catalog-api:2.3.0",
                "catalog-config-v7",
                2,
                4,
                4
            )
        );

        Result first = reconcile(desired, api);
        printResult("Reconcile 1", first);

        api.markReady(3);

        Result second = reconcile(desired, api);
        printResult("Reconcile 2", second);

        Result third = reconcile(desired, api);
        printResult("Reconcile 3", third);

        if (first.status() != Status.WAITING_FOR_CONTROLLER) {
            throw new AssertionError("first reconcile should wait");
        }
        if (second.status() != Status.CONVERGED) {
            throw new AssertionError("second reconcile should converge");
        }
        if (!third.actions().isEmpty()) {
            throw new AssertionError("third reconcile should be a no-op");
        }
    }
}
~~~

Combine all code snippets in order into the same `ReconcileLab.java` file, then run:

~~~bash
javac ReconcileLab.java
java ReconcileLab
~~~

### 10.1. Expected Output

~~~text
Reconcile 1: WAITING_FOR_CONTROLLER
  Set image to catalog-api:2.4.1
  Set config version to catalog-config-v8
  Scale replicas to 3
  Spec matches; waiting for generation and readiness

Reconcile 2: CONVERGED
  No actions required
  Desired spec and readiness are satisfied

Reconcile 3: CONVERGED
  No actions required
  Desired spec and readiness are satisfied
~~~

On the first run, the reconciler updates three fields. The spec matches, but readiness is not yet met, so it reports waiting. After simulating the controller reporting three Ready replicas and an updated observed generation, the second run converges. The third run generates no actions.

## 11. Step 7 — Simulating Mid-Plan Failure and Retry

Run the retry scenario in a dedicated method. Place this method inside class `ReconcileLab`, before the final closing brace of the class; you can invoke `demonstrateRetry()` from `main` or a test. The mock API lets the first two actions succeed, then intentionally fails the scale action once.

~~~java
static void demonstrateRetry() {
    DesiredDeployment retryDesired = new DesiredDeployment(
        "catalog-api", 3, "catalog-api:2.4.1", "catalog-config-v8"
    );

    ObservedDeployment initialState = new ObservedDeployment(
        "catalog-api", 2, "catalog-api:2.3.0", "catalog-config-v7",
        2, 4, 4
    );

    InMemoryDeploymentApi flakyApi =
        new InMemoryDeploymentApi(initialState);

    flakyApi.failNextScale();

    Result failed = reconcile(retryDesired, flakyApi);
    if (failed.status() != Status.RETRY_PENDING) {
        throw new AssertionError("expected retry pending");
    }

    ObservedDeployment afterFailure = flakyApi.get("catalog-api");
    if (!afterFailure.image().equals("catalog-api:2.4.1")
        || !afterFailure.configVersion().equals("catalog-config-v8")
        || afterFailure.replicas() != 2) {
        throw new AssertionError("unexpected partial state");
    }

    List<Action> retryPlan = plan(retryDesired, afterFailure);
    if (retryPlan.size() != 1
        || !(retryPlan.get(0) instanceof ScaleReplicas scale)
        || scale.value() != 3) {
        throw new AssertionError("retry should only scale to 3");
    }

    Result retried = reconcile(retryDesired, flakyApi);
    if (retried.status() != Status.WAITING_FOR_CONTROLLER) {
        throw new AssertionError("expected to wait for readiness");
    }

    flakyApi.markReady(3);
    Result completed = reconcile(retryDesired, flakyApi);
    if (completed.status() != Status.CONVERGED) {
        throw new AssertionError("retry flow should converge");
    }
}
~~~

Suppose image and config were already updated before scaling failed. Observed state at that point is:

| Field | Observed after failure |
|---|---|
| Replicas | 2 |
| Image | catalog-api:2.4.1 |
| Config version | catalog-config-v8 |
| Ready replicas | 0 |

The planner creates only the action to scale to 3 because image and config already match. Once scaling succeeds, the spec matches, though the reconciler still waits for the controller to report readiness.

### 11.1. Verification Checks

- Confirm the first run returns `RETRY_PENDING`.
- Confirm image and config changes were preserved.
- Confirm the retry plan contains only `ScaleReplicas`.
- Confirm no action raises replicas above 3.
- Call `reconcile` again after `markReady` and confirm `CONVERGED`.

Never reuse the old plan to re-run all actions. Always read observed state and compute a fresh diff.

## 12. Step 8 — Writing Tests for the Planner

The planner is a pure function and can be tested independently without `DeploymentApi`.

Minimum test cases:

| Test | Desired | Observed | Expected plan |
|---|---|---|---|
| Already matched | Same spec | Same spec | Empty |
| Wrong image | New image | Old image | SetImage |
| Wrong config | New config | Old config | SetConfigVersion |
| Scale up | 3 | 2 | ScaleReplicas(3) |
| Scale down | 1 | 3 | ScaleReplicas(1) |
| Multiple drifts | All three fields differ | Old spec | Three actions in order |
| Wrong identity | Different name | Different name | Validation error |

Framework-free test example:

If putting tests in the same file, place this method inside `ReconcileLab` before its final closing brace, or move it into a separate test class in the same package.

~~~java
static void testAlreadyConverged() {
    DesiredDeployment desired = new DesiredDeployment(
        "catalog-api", 2, "catalog-api:2.4.1", "cfg-v8"
    );

    ObservedDeployment actual = new ObservedDeployment(
        "catalog-api", 2, "catalog-api:2.4.1", "cfg-v8",
        2, 5, 5
    );

    if (!plan(desired, actual).isEmpty()) {
        throw new AssertionError("expected empty plan");
    }
}
~~~

You can call test methods from `main` or use JUnit in a separate project.

## 13. Step 9 — Testing Idempotency

Reconciler idempotency means re-running after convergence causes no further mutations.

A test can:

1. Set an actual state differing from desired.
2. Reconcile to apply changes.
3. Simulate the controller completing readiness.
4. Reconcile again.
5. Record the number of API writes.
6. Reconcile a third time and verify the write count does not increase.

Do not check only `actions().isEmpty()`. In real systems, an adapter might still issue an API update even when values are unchanged. Verify write counts at the boundary too, ensuring the adapter skips no-ops or uses proper patch semantics.

### 13.1. Distinguishing Idempotent State from Idempotent Side Effects

`set replicas = 3` may be idempotent with respect to spec. However, if each reconcile also sends a "scaled" notification, notifications can still repeat.

External effects such as emails, tickets, payments, or audit events require dedicated idempotency keys or outbox/deduplication mechanisms. Do not assume they are protected merely because resource spec converges.

## 14. Step 10 — Checking Field Ownership

Suppose the platform attaches an annotation `platform.example/managed-by` or updates status. The application reconciler does not own those fields.

Extend the model with a metadata map if desired, clearly distinguishing fields in the desired contract from observed-only metadata.

Practical rules:

- The planner creates actions only for fields it owns.
- The adapter patches only its own fields, avoiding whole-object replacement that could overwrite another controller's fields.
- When encountering a conflict from another field manager, record the conflict and stop or hand off per policy.
- Never delete an unfamiliar field simply because it is absent from the desired object.
- Never put status/readiness into the desired spec unless the domain genuinely manages it.

### 14.1. Extension Challenge

Add a user-managed `ownerTeam` field and a controller-managed `lastObservedAt` field.

- Desired state may include `ownerTeam`.
- Observed state includes both fields.
- The reconciler may modify only `ownerTeam`.
- `lastObservedAt` must never trigger an action even when values differ.

Write a test proving the planner does not attempt to synchronize fields outside its ownership.

## 15. Extension Challenge: Dry-Run and Approval

Add a `dryRun` mode:

- The planner still builds the plan.
- The reconciler returns the plan without invoking any actions.
- Output shows which fields would change.
- Generation is not incremented and observed state is untouched.

Next, add an approval token or boolean in the lab so actions are applied only when the plan has been approved. In real systems, approval must be bound to a plan digest/version; if desired state changes after approval, recompute the plan and require re-approval.

## 16. Extension Challenge: Optimistic Concurrency

Between reading observed state and applying an action, another controller might update the resource. In that case, the plan was built from a stale snapshot.

Simulate this using generation:

1. Read `generation = 7`.
2. Another writer updates the resource to `generation = 8`.
3. The reconciler sends a patch based on generation 7.
4. The API returns a conflict.
5. The reconciler re-reads the fresh state and computes a new plan.

In real systems, use resource versions, ETags, or API compare-and-set tokens. Never blindly overwrite newer changes.

## 17. Extension Challenge: Missing and Deleted Resources

The lab currently assumes the Deployment already exists. Extend it:

- If missing, create the resource from desired state.
- If deleted unexpectedly, determine whether the controller is authorized to recreate it.
- If desired state requests `replicas = 0`, distinguish scale-to-zero from deleting the resource.
- If desired state is removed from the registry, decide whether garbage collection is allowed or requires finalizers/approvals.

Not every controller should recreate every resource automatically. Behavior must follow ownership and lifecycle contracts.

## 18. Observing and Debugging the Reconciler

Add structured logs/metrics to see what each cycle does:

~~~text
reconcile_total{resource="catalog-api"}
reconcile_actions_total{action="set_image"}
reconcile_failures_total{reason="api_conflict"}
reconcile_duration_seconds
reconcile_waiting_for_readiness
~~~

In logs, consider recording:

- Resource identity.
- Desired version or digest.
- Observed generation.
- Action types.
- Result status.
- Error category.
- Correlation/reconcile ID.

Avoid dumping full payloads or secrets into logs. Metric labels should have low cardinality; avoid attaching unique IDs of every resource when counts are large.

When a reconciler fails to converge, investigate:

1. Is desired state stable?
2. Which actor is modifying actual state?
3. Are fields outside ownership being compared?
4. Are API patches hitting conflicts or admission mutations?
5. Do actions produce side effects that keep re-creating drift?
6. Is the controller updating `observedGeneration`?
7. Is readiness actually achievable?
8. Is retry/backoff causing queue growth?

## 19. Synthesis Exercise

Complete the following requirements yourself before checking the hints:

- [ ] Add validation for image tag and config version.
- [ ] Planner generates no action when a field already matches.
- [ ] Plans have deterministic ordering.
- [ ] Every action uses an idempotent setter.
- [ ] Reconciler stops when an action fails.
- [ ] Retries read fresh observed state and compute a new plan.
- [ ] Matching spec without Ready status returns a waiting status.
- [ ] `CONVERGED` only when generation is observed and enough replicas are Ready.
- [ ] A third reconcile after convergence issues no new actions or writes.
- [ ] Fields owned by other controllers remain untouched.
- [ ] Tests cover drift, partial failure, readiness, and no-op.
- [ ] Dry-run displays the plan without side effects.

### 19.1. Completion Criteria

The lab passes when:

1. Identical desired/observed inputs always produce the same plan.
2. Planning performs zero I/O.
3. Partial application followed by a crash can resume safely.
4. Retries do not duplicate replicas or external effects.
5. Reconciler distinguishes spec convergence from readiness.
6. When actual state drifts, the next cycle detects it and plans remediation.
7. Fields outside ownership are never overwritten.
8. Every result status can be explained from observed data.

## 20. Analysis Hints and Answers

### 20.1. Why Must the Planner Be Pure?

The planner decides "what needs to be done." If it calls APIs, reads clocks, or mutates state, identical inputs could yield different results and become hard to test. A pure planner enables deterministic plans, dry-run, and review.

### 20.2. Why Re-Read After Apply?

The API may reject, normalize, or update asynchronously. Sending an action successfully does not prove desired state has taken effect. Read-after-write reveals the actual observed state at verification time.

### 20.3. Why Separate Readiness from Spec?

Spec describes intent. Readiness describes whether the system has realized that intent. A Deployment might have `replicas = 3` in spec while only 2 pods are Ready. Checking spec alone would report completion prematurely.

### 20.4. Why Must Retries Recompute the Diff?

Some actions may already have succeeded before failure. Recomputing from actual state avoids re-running completed changes and lowers the risk of duplicating side effects.

### 20.5. Why Are Setters Better Than Increments?

Setters describe target state. Increments describe relative operations, easily doubled on retry. A reconciler must be safe to run repeatedly without drifting away from desired state.

## 21. Connection to SQL, Java Stream, Constraints, and DSLs

The lab simulates a controller, yet the principles apply more broadly:

| Declarative model | Corresponding desired/observed | Engine's job |
|---|---|---|
| SQL | Query intent and database state/statistics | Pick access paths and physical plan |
| Java Stream | Pipeline definition and source characteristics | Execute lazy operations |
| Constraint solving | Constraints/domains and search state | Propagate, branch, find solution |
| Query/policy DSL | AST/spec and runtime context | Resolve, optimize, evaluate |
| Desired state | Manifest and actual resource | Diff, apply, reconcile |

The common thread is that users describe conditions or outcomes while the engine chooses execution. Therefore, we need ways to inspect plans, separate intent from actual state, and define who owns each piece.

## 22. Key Principles to Remember

A good reconciler is not a one-off script patching a few fields. It is a repeatable loop that reads current state, computes the diff, applies safe actions, and checks convergence conditions.

**Desired state is the goal; observed state is the evidence; plan is the decision; action is the effect; readiness is the completion criterion.** Keep these concepts separate, design idempotent actions, and always recompute diffs after failures so the system can recover gracefully from drift and retries.
