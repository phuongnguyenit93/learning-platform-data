# Designing Immutable Snapshots and Nested Data Updates

**Lab context:** A task management application stores `Workspace → Project → Task → ChecklistStep`. Each task also has `labels` for extensible metadata. Users can toggle checklist items, add/remove steps, and edit labels; meanwhile dashboards, audit loggers, and other workers need to read **a stable version of the data**. If everything shares one mutable `Map`/`List` tree, a deep update on a task can alter contents a reader already captured, or leave a snapshot containing fragments from two different points in time.

The goal of this lab is to build an **immutable snapshot**, perform **path-based copy-on-write** when updating nested data, test invariants, and publish new versions in a controlled manner. This belongs to the **Hands-on Labs** chapter of the `DATA_ORIENTED_PROGRAMMING` module: define explicit data representations and contracts, limit shared mutable state, separate transformations from storage, and weigh locality, batching, ECS, and performance when needed.

> In this lab, *immutable* means that after creating a snapshot, no public API permits altering data observable from that snapshot; all inner components must uphold the same guarantee. **`final` and an unmodifiable outer `Map` are not enough** when inner elements are mutable objects.

## 1. Objectives and Lab Scope

Upon completion, you must be able to prove:

1. `Workspace` at version `v` remains unchanged when someone mutates the input `Map`/`List` after construction.
2. Updating one `ChecklistStep` produces snapshot `v+1`, leaving unrelated tasks/projects intact.
3. Updating labels or adding/removing steps does not drift IDs, checklist ordering, or parent–child relationships.
4. Invalid inputs or stale versions are rejected **without mutating the original snapshot**.
5. A change that alters no values (*no-op*) returns the same snapshot without incrementing the version per the lab contract.
6. Readers holding `Workspace v` can continue reading the old version while a writer prepares `v+1`.
7. With multiple writers, only one new snapshot is published at an atomic point; update conflicts are never silently overwritten.
8. The cost of copying large `Map`s is identified, measured, and has an improvement plan when needed.

**Learner deliverables:** data diagram; Java 17 implementation; JUnit Jupiter 5 test suite; test case table; preliminary measurements; and a short note explaining when to use copy-on-write and when not to.

The example keeps its scope to **a single in-memory state tree**. The lab does not build database transactions, event stores, distributed systems, or full CRDTs. Concerns such as persistence, conflict merging, and undo history are noted as extensions rather than assumed solved merely by using immutable records.

## 2. Data Contract and Observable State

Logical model:

```mermaid
flowchart TD
    W["Workspace (version, projects)"] --> P1["Project CORE"]
    W --> P2["Project OPS"]
    P1 --> T1["Task T-1"]
    P1 --> T2["Task T-2"]
    T1 --> S1["Step S-1: done=false"]
    T1 --> S2["Step S-2: done=false"]
    T1 --> L["labels: priority=low"]
```

A task has the fields:

| Field | Domain Type | Contract |
| --- | --- | --- |
| `taskId` | `String` | Non-blank; stable identity of the task within the project. |
| `title` | `String` | Non-blank; renaming does not change identity. |
| `steps` | `List<ChecklistStep>` | Order is meaningful; `stepId` is unique within the task. |
| `labels` | `Map<String,String>` | Non-blank key/value; map may be empty; homogeneously typed metadata. |
| `projectId` | `String` | Project Map key must match `Project.projectId`. |
| `version` | `long` | Non-negative snapshot version; increments by exactly 1 on value changes. |

A `Project` holds `Map<String,Task>`; a `Workspace` holds `Map<String,Project>`. Here the maps **act as ID indexes**, not replacements for the `Task` or `ChecklistStep` schemas. Each record has explicitly defined fields to reduce type and semantic ambiguity.

### 2.1. Four Mandatory Invariants

**Invariant A — Valid structure:** no blank IDs, `null` entries, or Map keys differing from child record IDs. No two steps in a task may share a `stepId`.

**Invariant B — Deeply immutable snapshot:** snapshots do not change after publication, even if callers mutate the collections originally passed to build them. Every path from root to leaf passes only through immutable records, `String`, unmodifiable collections, or properly defensively copied values.

**Invariant C — Localized, accurate updates:** updating task `T-1` alters only affected data. Task `T-2` and Project `OPS` retain their values. Siblings are never deleted, duplicated, or stripped of metadata. Unchanged immutable child objects **can safely share references** across snapshots.

**Invariant D — Version/publish:** only a complete `Workspace` is exposed to readers; new versions are created on changes without ever causing an old snapshot to "mutate in place."

### 2.2. Data Structure Breakdown

```text
Workspace v0
  projects["CORE"]
    tasks["T-1"]
      steps = [("S-1", false), ("S-2", false)]
      labels = {"priority":"low"}
    tasks["T-2"]  (unchanged)
  projects["OPS"] (unchanged)

setDone("CORE", "T-1", "S-1", true)

Workspace v1
  projects["CORE"]          (new Project)
    tasks["T-1"]             (new Task)
      steps = [("S-1", true), ("S-2", false)]  (new List)
      labels = {"priority":"low"}             (safely reused)
    tasks["T-2"]             (same immutable Task as v0)
  projects["OPS"]            (same immutable Project as v0)
```

Cloning the entire object graph on every change is usually unnecessarily expensive. Yet creating only a new `Workspace` while leaving inner `List`s mutable is also insufficient. The solution is **copying only the modified path**, reusing branches already proven immutable.

## 3. Warm-Up: Why Shallow Copy Is Not Deep Immutability

Consider this code:

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

Map<String, Object> task = new HashMap<>();
List<String> steps = new ArrayList<>(List.of("design", "test"));
task.put("steps", steps);

Map<String, Object> snapshot = Map.copyOf(task);
steps.add("deploy");

System.out.println(snapshot.get("steps"));
// [design, test, deploy] — outer snapshot cannot be mutated,
// yet the inner List is still the same mutable object.
```

Here `Map.copyOf` blocks `put/remove` on the resulting Map, without deep-copying the `List` value. `Collections.unmodifiableMap` likewise does not solve aliasing of nested values; it is merely an unmodifiable view.

**Task 1:** Explain why adding `final` to `snapshot` does not fix the bug. Then propose two fixes: (1) create `List.copyOf(steps)` when constructing schema-typed data; (2) move to records/collections where **each layer** protects its inputs and leaves are immutable.

### 3.1. Quick Comparison Table

| Technique | Prevents Reassigning Variable Reference? | Prevents Mutating Collection via That Reference? | Prevents Mutating Deeply Nested Values? |
| --- | --- | --- | --- |
| `final Map<K,V> m` | Yes | No, if Map is mutable | No |
| `Collections.unmodifiableMap(m)` | Unrelated to variable | Yes, through view | No; source Map can still change |
| `Map.copyOf(m)` | Unrelated to variable | Yes | No, if values are mutable |
| `record Task(List<Step> steps)` without defensive copy | Fixed fields | No, if passed a mutable List | No |
| `record Task` with `List.copyOf` and immutable `Step` | Fixed fields | Yes, through accessor | Yes, within the lab's typed graph |

**There is no universal "deep freeze" for arbitrary Java objects simply by calling `Map.copyOf` once.** You must understand the data's structure and ownership.

## 4. API Design: Separating Transformations from Snapshot Storage

Instead of writing:

```java
// Pseudocode of a mutable POJO model; does NOT run with lab records:
// Anti-pattern: mutate deeply across layers, then bump version.
workspace.projects().get(projectId)
    .tasks().get(taskId).steps().get(stepIndex)
    .setDone(true);
```

we build a value-oriented API:

```text
Workspace setStepDone(Workspace old, expectedVersion,
                      projectId, taskId, stepId, done)

Workspace appendStep(Workspace old, expectedVersion,
                     projectId, taskId, ChecklistStep step)

Workspace removeStep(Workspace old, expectedVersion,
                     projectId, taskId, stepId)

Workspace putLabel(Workspace old, expectedVersion,
                   projectId, taskId, key, value)
```

**Inside these functions there is no I/O, no system clock usage, and no event emission.** Results depend solely on inputs; if DB writes or publishing are needed, let the orchestration layer handle them **after** selecting and committing the new snapshot.

### 4.1. Lab Failure/No-Op Conventions

| Case | Behavior |
| --- | --- |
| Missing project/task/step ID | `NoSuchElementException`; original snapshot unchanged. |
| Duplicate new ID, blank ID, or invalid label | `IllegalArgumentException`; no new snapshot created. |
| `expectedVersion` differs from `old.version` | `ConcurrentModificationException`; no silent overwrite. |
| Setting `done` to its existing value or setting a label to its existing value | Returns `old` itself, without incrementing version. |
| Valid value change | Creates a new snapshot with `version = old.version + 1`. |
| No `long` version numbers left to increment | `ArithmeticException` via `Math.addExact`; leaves `old` unchanged. |

The **no-op does not increment version** policy is a lab decision, not universal across all systems. Some systems count every command even when values do not change. In real products, document the version contract explicitly and test against that exact policy.

### 4.2. Path-Based Copy-on-Write

Updating `steps[0].done` flows through:

```mermaid
flowchart LR
    S["Snapshot v0"] --> P["Lookup Project"]
    P --> T["Lookup Task"]
    T --> L["Clone steps List"]
    L --> R["Replace immutable Step"]
    R --> NT["Create new Task"]
    NT --> NP["Create new Project with copied tasks Map"]
    NP --> NW["Create Workspace v1 with copied projects Map"]
```

The two `Map`s along the path (`projects`, and `tasks` inside the changed project) are rebuilt. Unchanged `Project` and `Task` instances remain immutable objects capable of **structural sharing**. This approach is **not yet a persistent HAMT**, because `HashMap`/`Map.copyOf` still copy entries of Maps along the update path; see the performance section.

## 5. Lab Environment Setup

Target is Java 17, requiring no database or framework for the standalone sample.

```text
JDK 17+
SnapshotLab.java               # standalone sample code
SnapshotLabTest.java           # JUnit Jupiter 5, if running tests
```

`SnapshotLab.java` uses `record`, `Map.copyOf`, `List.copyOf`, `Math.addExact`, and `AtomicReference` from Java SE. The JUnit Jupiter 5 part requires the corresponding dependency/test runner in your project; JUnit is not bundled with Java SE.

**Learning workflow:** design first from sections 2–4, implement `setStepDone`, run golden cases, and then compare against the reference code in the next section. Never copy the reference code and assume a single matching printout is enough.

## 6. Java 17 Reference Code: Immutable Records and Path Updates

Create `SnapshotLab.java`. The code below includes four domain records, three checklist operations, one label operation, a snapshot store class, and manual checks in `main`. Every `setStepDone`, `appendStep`, `removeStep`, and `putLabel` call **returns a new `Workspace`** or the old snapshot if unchanged; none mutates input arguments.

```java
import java.util.ArrayList;
import java.util.ConcurrentModificationException;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.Set;
import java.util.concurrent.atomic.AtomicReference;

public final class SnapshotLab {
    private SnapshotLab() {}

    private static String requiredText(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                field + " must not be blank");
        }
        return value;
    }

    public record ChecklistStep(String stepId, boolean done) {
        public ChecklistStep {
            requiredText(stepId, "stepId");
        }
    }

    public record Task(
        String taskId,
        String title,
        List<ChecklistStep> steps,
        Map<String, String> labels
    ) {
        public Task {
            requiredText(taskId, "taskId");
            requiredText(title, "title");
            Objects.requireNonNull(steps, "steps");
            Objects.requireNonNull(labels, "labels");

            // Steps contain only String/boolean, no mutable fields.
            steps = List.copyOf(steps);
            Set<String> stepIds = new HashSet<>();
            for (ChecklistStep step : steps) {
                if (!stepIds.add(step.stepId())) {
                    throw new IllegalArgumentException(
                        "Duplicate stepId: " + step.stepId());
                }
            }

            // Labels are dynamic metadata whose values are Strings.
            for (var entry : labels.entrySet()) {
                requiredText(entry.getKey(), "label key");
                requiredText(entry.getValue(), "label value");
            }
            labels = Map.copyOf(labels);
        }
    }

    public record Project(
        String projectId,
        Map<String, Task> tasks
    ) {
        public Project {
            requiredText(projectId, "projectId");
            Objects.requireNonNull(tasks, "tasks");
            for (var entry : tasks.entrySet()) {
                if (entry.getValue() == null ||
                    !Objects.equals(
                        entry.getKey(), entry.getValue().taskId())) {
                    throw new IllegalArgumentException(
                        "Map key must match taskId");
                }
            }
            tasks = Map.copyOf(tasks);
        }
    }

    public record Workspace(
        long version,
        Map<String, Project> projects
    ) {
        public Workspace {
            if (version < 0L) {
                throw new IllegalArgumentException(
                    "Version must not be negative");
            }
            Objects.requireNonNull(projects, "projects");
            for (var entry : projects.entrySet()) {
                if (entry.getValue() == null ||
                    !Objects.equals(
                        entry.getKey(),
                        entry.getValue().projectId())) {
                    throw new IllegalArgumentException(
                        "Map key must match projectId");
                }
            }
            projects = Map.copyOf(projects);
        }
    }

    private static void requireVersion(
        Workspace state, long expectedVersion
    ) {
        Objects.requireNonNull(state, "state");
        if (state.version() != expectedVersion) {
            throw new ConcurrentModificationException(
                "Expected version " + expectedVersion +
                ", actual " + state.version());
        }
    }

    private static Project requireProject(
        Workspace state, String projectId
    ) {
        Project project = state.projects().get(projectId);
        if (project == null) {
            throw new NoSuchElementException(
                "Missing project: " + projectId);
        }
        return project;
    }

    public static Task taskAt(
        Workspace state, String projectId, String taskId
    ) {
        Objects.requireNonNull(state, "state");
        Project project = requireProject(state, projectId);
        Task task = project.tasks().get(taskId);
        if (task == null) {
            throw new NoSuchElementException(
                "Missing task: " + taskId);
        }
        return task;
    }

    private static int indexOfStep(Task task, String stepId) {
        for (int i = 0; i < task.steps().size(); i++) {
            if (task.steps().get(i).stepId().equals(stepId)) {
                return i;
            }
        }
        throw new NoSuchElementException(
            "Missing step: " + stepId);
    }

    // Copy along the exact path: Task -> Project -> Workspace.
    private static Workspace replaceTask(
        Workspace oldState,
        String projectId,
        String taskId,
        Task newTask
    ) {
        Project oldProject = requireProject(oldState, projectId);
        Task oldTask = taskAt(oldState, projectId, taskId);
        Objects.requireNonNull(newTask, "newTask");
        if (!newTask.taskId().equals(taskId)) {
            throw new IllegalArgumentException(
                "Cannot change task identity");
        }
        if (oldTask.equals(newTask)) {
            return oldState; // No-op: keep same version and reference.
        }

        // Compute version before preparing commit; overflow fails early.
        long newVersion = Math.addExact(oldState.version(), 1L);

        Map<String, Task> newTasks =
            new HashMap<>(oldProject.tasks());
        newTasks.put(taskId, newTask);
        Project newProject = new Project(projectId, newTasks);

        Map<String, Project> newProjects =
            new HashMap<>(oldState.projects());
        newProjects.put(projectId, newProject);
        return new Workspace(newVersion, newProjects);
    }

    public static Workspace setStepDone(
        Workspace oldState, long expectedVersion,
        String projectId, String taskId,
        String stepId, boolean done
    ) {
        requireVersion(oldState, expectedVersion);
        Task task = taskAt(oldState, projectId, taskId);
        int row = indexOfStep(task, stepId);
        ChecklistStep oldStep = task.steps().get(row);
        if (oldStep.done() == done) {
            return oldState;
        }

        List<ChecklistStep> nextSteps =
            new ArrayList<>(task.steps());
        nextSteps.set(row, new ChecklistStep(stepId, done));
        Task changed = new Task(
            task.taskId(), task.title(), nextSteps, task.labels());
        return replaceTask(
            oldState, projectId, taskId, changed);
    }

    public static Workspace appendStep(
        Workspace oldState, long expectedVersion,
        String projectId, String taskId,
        ChecklistStep step
    ) {
        requireVersion(oldState, expectedVersion);
        Objects.requireNonNull(step, "step");
        Task task = taskAt(oldState, projectId, taskId);
        for (ChecklistStep existing : task.steps()) {
            if (existing.stepId().equals(step.stepId())) {
                throw new IllegalArgumentException(
                    "Duplicate stepId: " + step.stepId());
            }
        }
        List<ChecklistStep> nextSteps =
            new ArrayList<>(task.steps());
        nextSteps.add(step);
        Task changed = new Task(
            task.taskId(), task.title(), nextSteps, task.labels());
        return replaceTask(
            oldState, projectId, taskId, changed);
    }

    // Stable remove: remaining steps preserve order.
    public static Workspace removeStep(
        Workspace oldState, long expectedVersion,
        String projectId, String taskId,
        String stepId
    ) {
        requireVersion(oldState, expectedVersion);
        Task task = taskAt(oldState, projectId, taskId);
        int row = indexOfStep(task, stepId);
        List<ChecklistStep> nextSteps =
            new ArrayList<>(task.steps());
        nextSteps.remove(row);
        Task changed = new Task(
            task.taskId(), task.title(), nextSteps, task.labels());
        return replaceTask(
            oldState, projectId, taskId, changed);
    }

    public static Workspace putLabel(
        Workspace oldState, long expectedVersion,
        String projectId, String taskId,
        String key, String value
    ) {
        requireVersion(oldState, expectedVersion);
        requiredText(key, "label key");
        requiredText(value, "label value");
        Task task = taskAt(oldState, projectId, taskId);
        if (value.equals(task.labels().get(key))) {
            return oldState;
        }
        Map<String, String> nextLabels =
            new HashMap<>(task.labels());
        nextLabels.put(key, value);
        Task changed = new Task(
            task.taskId(), task.title(), task.steps(), nextLabels);
        return replaceTask(
            oldState, projectId, taskId, changed);
    }

    // Publication boundary: one reference holds the complete snapshot.
    public static final class Store {
        private final AtomicReference<Workspace> current;

        public Store(Workspace initial) {
            current = new AtomicReference<>(
                Objects.requireNonNull(initial, "initial"));
        }

        public Workspace read() {
            return current.get();
        }

        // Single CAS attempt; false means caller must re-read and decide.
        public boolean setStepDoneIfVersion(
            long expectedVersion,
            String projectId, String taskId,
            String stepId, boolean done
        ) {
            Workspace before = current.get();
            if (before.version() != expectedVersion) {
                return false;
            }
            Workspace after = setStepDone(
                before, expectedVersion,
                projectId, taskId, stepId, done);
            return current.compareAndSet(before, after);
        }
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        // Intentionally use mutable builders to test defensive copying.
        List<ChecklistStep> builderSteps =
            new ArrayList<>(List.of(
                new ChecklistStep("S-1", false),
                new ChecklistStep("S-2", false)));
        Map<String, String> builderLabels =
            new HashMap<>(Map.of("priority", "low"));

        Task first = new Task(
            "T-1", "Prepare release",
            builderSteps, builderLabels);
        Task sibling = new Task(
            "T-2", "Review",
            List.of(new ChecklistStep("S-9", true)),
            Map.of());

        Map<String, Task> builderTasks = new HashMap<>();
        builderTasks.put("T-1", first);
        builderTasks.put("T-2", sibling);
        Project core = new Project("CORE", builderTasks);
        Project ops = new Project("OPS", Map.of());

        Map<String, Project> builderProjects = new HashMap<>();
        builderProjects.put("CORE", core);
        builderProjects.put("OPS", ops);
        Workspace v0 = new Workspace(0L, builderProjects);

        // Caller mutates source; snapshot v0 stays unchanged.
        builderSteps.add(new ChecklistStep("INJECTED", true));
        builderLabels.put("priority", "hacked");
        builderTasks.clear();
        builderProjects.clear();
        check(taskAt(v0, "CORE", "T-1").steps().size() == 2,
            "Builder steps affected snapshot");
        check("low".equals(
            taskAt(v0, "CORE", "T-1").labels().get("priority")),
            "Builder labels affected snapshot");

        Workspace v1 = setStepDone(
            v0, 0L, "CORE", "T-1", "S-1", true);
        Workspace v2 = appendStep(
            v1, 1L, "CORE", "T-1",
            new ChecklistStep("S-3", false));
        Workspace v3 = putLabel(
            v2, 2L, "CORE", "T-1", "priority", "high");
        Workspace v4 = removeStep(
            v3, 3L, "CORE", "T-1", "S-2");

        Task oldTask = taskAt(v0, "CORE", "T-1");
        Task finalTask = taskAt(v4, "CORE", "T-1");
        check(!oldTask.steps().get(0).done(),
            "v0 was silently mutated");
        check(oldTask.steps().size() == 2,
            "v0 step count changed");
        check(finalTask.steps().equals(List.of(
            new ChecklistStep("S-1", true),
            new ChecklistStep("S-3", false))),
            "Wrong step list update");
        check("high".equals(finalTask.labels().get("priority")),
            "Wrong label update");
        check(v4.version() == 4L, "Wrong version");

        // Unrelated branches are reused.
        check(taskAt(v0, "CORE", "T-2") ==
              taskAt(v4, "CORE", "T-2"),
            "Immutable sibling was not reused");
        check(v0.projects().get("OPS") ==
              v4.projects().get("OPS"),
            "Project OPS was not reused");

        Workspace noop = setStepDone(
            v4, 4L, "CORE", "T-1", "S-1", true);
        check(noop == v4, "No-op must return same snapshot");

        Store store = new Store(v0);
        boolean firstPublish = store.setStepDoneIfVersion(
            0L, "CORE", "T-1", "S-1", true);
        boolean stalePublish = store.setStepDoneIfVersion(
            0L, "CORE", "T-1", "S-2", true);
        check(firstPublish && !stalePublish,
            "Incorrect CAS/version guard");
        check(store.read().version() == 1L,
            "Wrong published version");
        check(!oldTask.steps().get(0).done(),
            "Reader holding v0 must still see v0");

        System.out.println("v0 = " + v0.version());
        System.out.println("v4 = " + v4.version());
        System.out.println(finalTask.steps());
        // v0 = 0; v4 = 4
        // [ChecklistStep[stepId=S-1, done=true],
        //  ChecklistStep[stepId=S-3, done=false]]
    }
}
```

### 6.1. Tracing the Code Along the Update Path

When calling `setStepDone(v0, 0, "CORE", "T-1", "S-1", true)`:

1. Check version, look up project, task, and step by **stable IDs**.
2. Clone the step list from the old task and replace **one immutable Step** at the target index.
3. Construct a new `Task`. Task's constructor uses `List.copyOf` and `Map.copyOf`, so callers cannot mutate collections inside the snapshot.
4. Create a new `tasks` Map containing the updated Task while keeping remaining Tasks intact (same immutable references).
5. Create a new `Project` for the changed project.
6. Create a new `projects` Map containing the changed Project while keeping Project OPS intact.
7. Construct a complete `Workspace(version+1, projects)`; **no call mutates `v0`**.

If the step already has `done=true`, the method returns `v0` itself without allocating a new snapshot. If the version mismatches or an ID is missing, the operation throws before making any change to the input snapshot.

### 6.2. Why Using Maps in Snapshots Does Not Contradict DOP

`Map<String,Project>` and `Map<String,Task>` serve as **ID indexes** for variable numbers of projects/tasks. Their domain values are strongly typed records, not `Map<String,Object>` replacing every field. This establishes clear roles:

- **Record:** structural contract of Workspace/Project/Task/Step.
- **Map:** entity lookup by ID.
- **List:** ordered checklist of steps.
- **Transformation function:** takes a snapshot and returns a new value.
- **Store:** single place publishing the current snapshot reference.

For large datasets and hot CPU loops, numeric fields can be stored in primitive arrays/SoA. However, immutable columnar updates must maintain matching permutation/identity across columns; do not trade away correctness just to avoid objects in this lab.

### 6.3. Map.copyOf Gives Map-Level Immutability, Not a Persistent Map

Each `replaceTask` creates two new `HashMap`s from the old Maps, and record constructors run `Map.copyOf`. With `P` projects and `T` tasks in the changed project, entry-copying cost is roughly `O(P+T)`, excluding cloning `O(S)` steps or `O(L)` labels when needed. This is **object-level path copy-on-write**, not `O(log N)` updates on large maps like some persistent trees/HAMTs.

What is worth keeping is **safe sharing of unchanged branches**; what is worth measuring is the cost of rebuilding growing index tables. Never assume "O(1)" complexity just because unchanged leaf objects are reused.

## 7. JUnit Jupiter 5: Testing Invariants, Not Just One Output

Next, create `SnapshotLabTest.java`. The suite uses examples **with hand-calculated results**, followed by deterministic seeded operation sequences. Do not call `Store` in pure transformation tests unless specifically testing publication; `setStepDone` itself must work independently of the storage layer.

### 7.1. Illustrative Test Suite

```java
import java.util.ArrayList;
import java.util.ConcurrentModificationException;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.NoSuchElementException;
import java.util.Random;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class SnapshotLabTest {
    private static SnapshotLab.Workspace initial() {
        var first = new SnapshotLab.Task(
            "T-1", "Prepare",
            List.of(
                new SnapshotLab.ChecklistStep("S-1", false),
                new SnapshotLab.ChecklistStep("S-2", false)),
            Map.of("priority", "low"));
        var sibling = new SnapshotLab.Task(
            "T-2", "Review", List.of(), Map.of());
        var core = new SnapshotLab.Project(
            "CORE", Map.of("T-1", first, "T-2", sibling));
        var ops = new SnapshotLab.Project("OPS", Map.of());
        return new SnapshotLab.Workspace(
            0L, Map.of("CORE", core, "OPS", ops));
    }

    private static SnapshotLab.Task first(
            SnapshotLab.Workspace state) {
        return SnapshotLab.taskAt(state, "CORE", "T-1");
    }

    @Test
    void defensiveCopyProtectsEveryNestedCollection() {
        List<SnapshotLab.ChecklistStep> steps =
            new ArrayList<>(List.of(
                new SnapshotLab.ChecklistStep("A", false)));
        Map<String, String> labels =
            new HashMap<>(Map.of("priority", "low"));
        var task = new SnapshotLab.Task(
            "T-1", "Prepare", steps, labels);

        Map<String, SnapshotLab.Task> tasks =
            new HashMap<>(Map.of("T-1", task));
        var project = new SnapshotLab.Project("CORE", tasks);
        Map<String, SnapshotLab.Project> projects =
            new HashMap<>(Map.of("CORE", project));
        var snapshot = new SnapshotLab.Workspace(0L, projects);

        steps.add(new SnapshotLab.ChecklistStep("B", true));
        labels.put("priority", "hacked");
        tasks.clear();
        projects.clear();

        var observed = SnapshotLab.taskAt(
            snapshot, "CORE", "T-1");
        assertEquals(List.of(
            new SnapshotLab.ChecklistStep("A", false)),
            observed.steps());
        assertEquals("low", observed.labels().get("priority"));
        assertEquals(1, snapshot.projects().size());

        assertThrows(UnsupportedOperationException.class,
            () -> observed.steps().add(
                new SnapshotLab.ChecklistStep("C", true)));
        assertThrows(UnsupportedOperationException.class,
            () -> observed.labels().put("other", "x"));
        assertThrows(UnsupportedOperationException.class,
            () -> snapshot.projects().put(
                "X", new SnapshotLab.Project("X", Map.of())));
    }

    @Test
    void updateOneDeepStepKeepsOldSnapshotAndSiblings() {
        var before = initial();
        var after = SnapshotLab.setStepDone(
            before, 0L, "CORE", "T-1", "S-1", true);

        assertEquals(0L, before.version());
        assertEquals(1L, after.version());
        assertFalse(first(before).steps().get(0).done());
        assertTrue(first(after).steps().get(0).done());
        assertEquals(first(before).steps().get(1),
                     first(after).steps().get(1));

        // Unchanged branches can reuse the same immutable objects.
        assertSame(
            SnapshotLab.taskAt(before, "CORE", "T-2"),
            SnapshotLab.taskAt(after, "CORE", "T-2"));
        assertSame(
            before.projects().get("OPS"),
            after.projects().get("OPS"));
        assertNotSame(
            before.projects().get("CORE"),
            after.projects().get("CORE"));
        assertNotSame(first(before), first(after));
    }

    @Test
    void addRemoveAndLabelEditKeepCorrectPathAndVersion() {
        var v0 = initial();
        var v1 = SnapshotLab.appendStep(
            v0, 0L, "CORE", "T-1",
            new SnapshotLab.ChecklistStep("S-3", false));
        var v2 = SnapshotLab.removeStep(
            v1, 1L, "CORE", "T-1", "S-1");
        var v3 = SnapshotLab.putLabel(
            v2, 2L, "CORE", "T-1", "priority", "high");

        assertEquals(List.of(
            new SnapshotLab.ChecklistStep("S-2", false),
            new SnapshotLab.ChecklistStep("S-3", false)),
            first(v3).steps());
        assertEquals("high", first(v3).labels().get("priority"));
        assertEquals(3L, v3.version());

        assertEquals(2, first(v0).steps().size());
        assertEquals("low", first(v0).labels().get("priority"));
        assertEquals(0L, v0.version());
        assertSame(
            SnapshotLab.taskAt(v0, "CORE", "T-2"),
            SnapshotLab.taskAt(v3, "CORE", "T-2"));
    }

    @Test
    void noOpReturnsExactSameSnapshotAndDoesNotCountEvent() {
        var v0 = initial();
        var noStepChange = SnapshotLab.setStepDone(
            v0, 0L, "CORE", "T-1", "S-2", false);
        assertSame(v0, noStepChange);

        var noLabelChange = SnapshotLab.putLabel(
            v0, 0L, "CORE", "T-1", "priority", "low");
        assertSame(v0, noLabelChange);
        assertEquals(0L, v0.version());
    }

    @Test
    void invalidCommandsNeverMutateOldSnapshot() {
        var v0 = initial();
        var original = first(v0);

        assertThrows(ConcurrentModificationException.class,
            () -> SnapshotLab.setStepDone(
                v0, 99L, "CORE", "T-1", "S-1", true));
        assertThrows(NoSuchElementException.class,
            () -> SnapshotLab.setStepDone(
                v0, 0L, "CORE", "T-1", "missing", true));
        assertThrows(NoSuchElementException.class,
            () -> SnapshotLab.removeStep(
                v0, 0L, "UNKNOWN", "T-1", "S-1"));
        assertThrows(IllegalArgumentException.class,
            () -> SnapshotLab.appendStep(
                v0, 0L, "CORE", "T-1",
                new SnapshotLab.ChecklistStep("S-2", false)));
        assertThrows(IllegalArgumentException.class,
            () -> SnapshotLab.putLabel(
                v0, 0L, "CORE", "T-1", "", "x"));
        assertThrows(IllegalArgumentException.class,
            () -> new SnapshotLab.Project(
                "CORE", Map.of("wrong", original)));
        assertThrows(IllegalArgumentException.class,
            () -> new SnapshotLab.Task(
                "T-3", "Test",
                List.of(
                    new SnapshotLab.ChecklistStep("D", true),
                    new SnapshotLab.ChecklistStep("D", false)),
                Map.of()));

        assertEquals(original, first(v0));
        assertEquals(0L, v0.version());
    }

    @Test
    void versionOverflowIsRejectedWithoutChangingInput() {
        var base = initial();
        var max = new SnapshotLab.Workspace(
            Long.MAX_VALUE, base.projects());

        assertThrows(ArithmeticException.class,
            () -> SnapshotLab.setStepDone(
                max, Long.MAX_VALUE,
                "CORE", "T-1", "S-1", true));
        assertEquals(Long.MAX_VALUE, max.version());
        assertFalse(first(max).steps().get(0).done());
    }

    @Test
    void casPublishesOneCompleteVersionAndRejectsStaleWrite() {
        var original = initial();
        var store = new SnapshotLab.Store(original);
        var heldByReader = store.read();

        assertTrue(store.setStepDoneIfVersion(
            0L, "CORE", "T-1", "S-1", true));
        assertFalse(store.setStepDoneIfVersion(
            0L, "CORE", "T-1", "S-2", false));

        var published = store.read();
        assertEquals(1L, published.version());
        assertTrue(first(published).steps().get(0).done());
        assertFalse(first(published).steps().get(1).done());
        assertEquals(0L, heldByReader.version());
        assertFalse(first(heldByReader).steps().get(0).done());
    }

    @Test
    void deterministicRandomTraceMatchesIndependentListModel() {
        for (int trial = 0; trial < 16; trial++) {
            long seed = 0x2026_5EEDL + trial;
            Random random = new Random(seed);
            var actual = initial();

            // Oracle models the row list without copying Workspace Maps.
            List<SnapshotLab.ChecklistStep> model =
                new ArrayList<>(first(actual).steps());
            Map<String, String> modelLabels =
                new HashMap<>(first(actual).labels());
            long nextStep = 3L;

            for (int step = 0; step < 350; step++) {
                long oldVersion = actual.version();
                var beforeTask = first(actual);
                int operation = model.isEmpty()
                    ? 0 : random.nextInt(5);

                switch (operation) {
                    case 0, 4 -> { // Append new unique step.
                        var value = new SnapshotLab.ChecklistStep(
                            "S-" + nextStep++, random.nextBoolean());
                        actual = SnapshotLab.appendStep(
                            actual, oldVersion,
                            "CORE", "T-1", value);
                        model.add(value);
                    }
                    case 1 -> { // Toggle an existing step.
                        int index = random.nextInt(model.size());
                        var old = model.get(index);
                        boolean done = random.nextBoolean();
                        actual = SnapshotLab.setStepDone(
                            actual, oldVersion, "CORE", "T-1",
                            old.stepId(), done);
                        model.set(index,
                            new SnapshotLab.ChecklistStep(
                                old.stepId(), done));
                    }
                    case 2 -> { // Stable remove by ID.
                        int index = random.nextInt(model.size());
                        String id = model.get(index).stepId();
                        actual = SnapshotLab.removeStep(
                            actual, oldVersion,
                            "CORE", "T-1", id);
                        model.remove(index);
                    }
                    case 3 -> { // Set new label or no-op.
                        String value = "P" + random.nextInt(4);
                        actual = SnapshotLab.putLabel(
                            actual, oldVersion,
                            "CORE", "T-1",
                            "priority", value);
                        modelLabels.put("priority", value);
                    }
                    default -> throw new AssertionError(
                        "Operation out of range");
                }

                var expectedTask = new SnapshotLab.Task(
                    "T-1", "Prepare", model, modelLabels);
                assertEquals(expectedTask, first(actual),
                    "seed=" + seed + ", step=" + step +
                    ", op=" + operation);
                boolean changed = !expectedTask.equals(beforeTask);
                assertEquals(oldVersion + (changed ? 1L : 0L),
                    actual.version(),
                    "Wrong version, seed=" + seed +
                    ", step=" + step);
            }
        }
    }
}
```

### 7.2. Bugs the Tests Must Catch

| Intentional Code Mutation | Test Case That Detects It |
| --- | --- |
| Remove `List.copyOf(steps)` in `Task` constructor. | Mutating `builderSteps` after capture, or calling `steps().add`. |
| Remove `Map.copyOf(labels)`. | Mutating `builderLabels` after capture or calling `labels().put`. |
| Create new `Workspace` yet mutate old `Task.steps`. | Snapshot `v0` changes; caught by old/new and random trace tests. |
| When replacing `T-1`, forget `T-2` in the new Map. | Sibling reference and equality checks. |
| Use old `stepIndex` as ID after removal. | Appended/removed trace and step-ordering checks. |
| `version++` even on no-op. | No-op test and randomized version assertion. |
| Accept stale `expectedVersion`. | Stale write and exception test. |
| Omit duplicate step ID check. | Duplicate append and duplicate constructor tests. |
| Increment version with `version+1` allowing overflow. | `Long.MAX_VALUE` test. |
| Do not atomically publish root reference. | Concurrency tests/structure; see section 9. |

Mutation testing is the practice of **deliberately injecting bugs into a trial copy** to check whether tests fail; never leave injected bugs in production. Seeded random tests enable reproducibility, yet do not replace golden examples or multithreaded synchronization proofs.

### 7.3. Why Checking Only Version and Step Count Is Insufficient

A buggy operation can increment the version properly and keep the right step count while flipping `S-1`'s `done` flag onto `S-2`. Tests must compare **ID + state + order** of every `ChecklistStep`. Likewise, two Maps with equal entry counts may still hold wrong tasks or wrong labels.

Compare **domain contents** using record equality, adding reference-sharing checks only when structural sharing is an intentional design choice. Avoid asserting `assertSame` on objects that must be recreated, or relying on `Map.copyOf` iteration order for equality.

## 8. Advanced Task: Choosing the Right Level of "Deep Copying"

### 8.1. Why Is `List.copyOf` Sufficient in This Example?

`ChecklistStep` is a record containing `String stepId` and `boolean done`. `String` is immutable and `boolean` is primitive; hence **a copied list of immutable Steps** suffices to protect contents within this model's scope. `Task` copies the step list and labels map; `Project` copies the tasks map whose values are immutable Tasks; `Workspace` copies the projects map whose values are immutable Projects.

In other words, deep immutability is achieved by **defending every collection-holding boundary** and requiring leaves to be immutable. There is no need to recursively clone every immutable record whenever a new snapshot is created.

**Limitation at snapshot creation time:** defensive copies protect against mutations **after** copying finishes. If another thread mutates a builder Map/List **while** the constructor is capturing data, the snapshot may not reflect a consistent logical point in time or copying may fail. You need a single owner, lock/barrier, or already-published immutable source before building a snapshot; `Map.copyOf` does not turn reading multiple mutable collections into an atomic transaction.

### 8.2. When It Is Insufficient: Step Containing a Mutable Array

If the definition is changed to:

```java
record UnsafeStep(String stepId, byte[] attachmentBytes) {}
```

then the record is no longer deep-immutable:

```java
byte[] bytes = {1, 2, 3};
UnsafeStep step = new UnsafeStep("S-1", bytes);
bytes[0] = 99;
// step.attachmentBytes()[0] == 99
```

For an immutable snapshot, you must **defensively copy on input and on output** of the array, or replace `byte[]` with a value/snapshot type carrying a strong ownership contract.

Example class (avoiding `record` so no raw accessor is exposed):

```java
import java.util.Arrays;
import java.util.Objects;

final class AttachmentSnapshot {
    private final byte[] bytes;

    AttachmentSnapshot(byte[] source) {
        bytes = Objects.requireNonNull(
            source, "source").clone();
    }

    public byte[] copyBytes() {
        return bytes.clone();
    }

    public int size() {
        return bytes.length;
    }
}
```

`AttachmentSnapshot` provides no method returning raw `bytes`; callers only receive a copy. This model incurs memory-copy overhead, so for large attachments consider immutable blob storage, content addressing, or ownership hand-off with explicit contracts. **Never place a mutable `byte[]` as a value in `Map.copyOf` and call it an immutable snapshot.**

### 8.3. Dates, Nested Collections, and Service References

Field types to watch carefully:

| Child Field | Value-Immutable? | How to Handle |
| --- | --- | --- |
| `String`, `Instant`, `BigInteger` | Yes, via standard APIs | Safe to share across snapshots. |
| `List<ImmutableStep>` | Yes, if immutable list and immutable Step | `List.copyOf` on input, expose no mutable alias. |
| `Map<String,String>` | Yes, if immutable map and immutable Strings | Validate then `Map.copyOf`. |
| `List<List<MutableThing>>` | Not automatically | Defensively copy at each level or convert leaves to immutable types. |
| `byte[]` or mutable `Date` | No | Copy on input/output or switch value type. |
| Objects holding connections/caches/services | Not pure domain snapshots | Keep in service/infrastructure layers, never inside state values. |

## 9. Publishing Snapshots: Immutability and Atomicity Are Separate Concerns

`setStepDone` **does not by itself make an application thread-safe**. It only transforms values. If readers/writers access separate references for projects, tasks, and version, a reader can still observe inconsistent state.

### 9.1. Anti-Pattern: Publishing Fields Separately

```text
Writer:
    currentProjects = newProjects;
    currentVersion  = oldVersion + 1;

Reader interleaving between the two assignments:
    sees v1 projects
    sees v0 version
```

When multiple fields share invariants, separate assignments do not become **one transaction**. The illustrative solution puts `version + projects` together inside **one immutable `Workspace`**, and publishes **a single reference**.

### 9.2. Why Does `AtomicReference<Workspace>` Help?

`Store` holds an `AtomicReference` pointing to the root of the immutable tree. Reader:

```java
SnapshotLab.Workspace held = store.read();
// Use only `held` for the entire calculation/report.
```

The writer builds `next` outside observable state and calls `compareAndSet(before, next)`. If CAS succeeds, readers fetching the reference afterward see `next`; readers already holding `before` continue seeing the old version. Java `AtomicReference` provides appropriate memory visibility semantics to **publish the constructed object safely**, provided inner objects truly remain unmutated after publication.

**Caution:** if a reader calls `store.read()` multiple times within the same report, it may observe two different versions between calls. For **snapshot consistency**, a reader must hold **one** `Workspace held` throughout the read pass.

### 9.3. Two Writers and Optimistic Concurrency

Suppose both observe `v7`:

```text
Writer A: toggle S-1, build v8A
Writer B: putLabel priority=high, build v8B

CAS(A, expected=v7): success → current=v8A
CAS(B, expected=v7): fail    → current remains v8A
```

If B retries against the new snapshot, B must **re-read and re-evaluate** on `v8A`. Never blindly assume every operation is safe to retry:

- A pure, deterministic, side-effect-free transformation can **rebase/retry** if the contract allows.
- A conditional command tied to an old version should return a **conflict** to the caller rather than silently applying onto new data.
- Commands that emit events, charge money, or send emails must never be freely re-executed inside a CAS retry lambda.

In the lab's `Store`, `setStepDoneIfVersion` makes **a single attempt**: returning `false` on version mismatch or CAS failure. Callers can return HTTP 409, show a UI conflict, or re-read and issue a new command per application policy.

### 9.4. An In-Memory Snapshot Is Not a Database Transaction

`AtomicReference` solves **root publication within a single JVM**. It does **not** automatically:

- Persist changes durably to disk.
- Synchronize multiple JVMs/servers.
- Keep database and cache updates in one transaction.
- Merge two competing updates.
- Issue globally unique IDs across nodes.
- Guarantee exactly-once event delivery.

When scaling to distributed state, use persistence-layer transactions/versions, real optimistic locking, event ordering/idempotency, or appropriate consensus protocols. Never treat this CAS example as a cross-network consistency guarantee.

### 9.5. Coordinated Multithreaded Testing

To test `Store` with two writers, use `CountDownLatch`:

1. Both A and B acquire the same snapshot/expected version.
2. Have both writers wait at a barrier (latch), then call update concurrently.
3. Assert **exactly one** CAS succeeds when both modify the same version and each tries once.
4. Assert the published snapshot reflects **one complete change**, never a hybrid state.
5. Assert the previously held snapshot remains unchanged.

Multithreaded tests must include timeouts and clean thread shutdown; passing once does not prove every interleaving is safe. Memory visibility relies on the Java Memory Model and synchronization primitives, while stress tests help expose concrete implementation bugs.

## 10. Memory and Performance Cost of Copy-on-Write

Immutable snapshots simplify reasoning and local rollback, yet they are not free. Given:

- `P` projects in Workspace.
- `T` tasks in the modified project.
- `S` steps in the modified task.
- `L` labels on the task.

An update in the illustrative implementation may traverse/copy corresponding entries and elements:

\[
T_{\mathrm{update}} \approx O(P+T+S+L)
\]

This is an **estimate for the example's specific representation**, not a general formula for all immutable data structures. When `putLabel` changes a label, the constructor may still copy `steps`; when updating `done`, copying labels may occur depending on how `Map.copyOf` handles its source map. Do not assume JVM-internal collection sharing guarantees.

### 10.1. Data Shape Matrix

| Scenario | Where Is the Expected Bottleneck? | What to Measure |
| --- | --- | --- |
| One project with 1 million tasks | Copying the `tasks` Map on each update | Time/allocations when updating one task. |
| 100,000 projects, a few tasks each | Copying the `projects` Map | Updating one project copies many root entries. |
| One task with 100,000 checklist steps | Cloning the `steps` List on toggle | CPU/memory and GC. |
| One task with many labels | Copying the `labels` Map per change | Allocation and latency. |
| Many readers holding old snapshots long-term | GC cannot reclaim old object trees | Retained heap and memory pressure. |
| 100 writes/s on the same Workspace | CAS conflicts/retries | Conflict rate, tail latency, throughput. |
| Many reads, few updates | Copy-on-write can fit well | Read latency, memory, update budget. |

### 10.2. Structural Sharing Does Not Mean "Zero Allocation"

In `replaceTask`, the code allocates:

- A temporary `ArrayList`/`HashMap` when editing a leaf or labels.
- A new `Task`, `Project`, and `Workspace`.
- Copied Maps along the path.

Unchanged objects like Task `T-2` and Project `OPS` share references between `v0` and `v1`. Yet parent map containers are recreated. If many root snapshots are retained, GC must keep all objects still reachable from old roots.

Therefore define **snapshot retention**: how long readers may hold roots, how many audit versions are retained, and when old references are dropped. Immutability makes sharing safe; it does not solve memory lifecycle automatically.

### 10.3. When to Use True Persistent Collections?

When maps hold millions of entries with frequent small updates, evaluate persistent maps/trees or specialized immutable collection libraries with deeper structural sharing. Measure:

- Lookup cost vs. `HashMap`.
- Update/allocation cost.
- Retained memory across snapshots.
- Serialization/GC behavior.
- Null, ordering, and equality contracts.
- Compatibility with Java/JVM and real workloads.

Do not swap structures merely because "persistent" sounds appealing. A single-writer mutable batch builder that freezes once at the publication boundary can be faster and simpler for bulk update workloads.

### 10.4. Batch Updates: Packing Multiple Changes into One Snapshot

For 100 consecutive checklist edits, the naive approach:

```text
v0 → v1 → v2 → ... → v100
100 copies of root projects/tasks Maps.
```

An alternative applies multiple commands to a **single-writer mutable draft**, validates everything, then builds one immutable snapshot and publishes **once**. Note:

- Never let readers observe the mutable draft.
- Define failure policy: full batch rollback or partial progress allowed?
- Does version increment once per batch or once per command?
- If commands have business ordering, do not arbitrarily reorder them.
- Test against a reference model matching the exact commit policy.

The current example increments version per change because each call creates a snapshot. When switching to batch commits, update and re-test the version contract rather than assuming the same semantics.

## 11. Connection to Memory Layout, SoA, ECS, and SIMD

This lab chooses a record/Map/List tree because it models **application state and version history**. It does not claim this data shape is fastest for every computation.

In Data-Oriented Programming, two layers can be separated:

1. **Immutable domain snapshots:** hold IDs, structure, and publication rules—ideal for reading/reconciliation.
2. **Explicitly owned compute buffers:** hold primitive arrays, vectors, or batches to process many elements with good locality.

```mermaid
flowchart LR
    A["Immutable Workspace v17"] --> B["Validate & select tasks"]
    B --> C["Pack: taskIds[], doneFlags[]"]
    C --> D["Batch compute / SIMD if suitable"]
    D --> E["Domain commands / changes"]
    E --> F["Copy-on-write -> Workspace v18"]
    F --> G["CAS publish root"]
```

If batch updates need synchronized `taskIds[]` and `doneFlags[]`, any sort/compact must apply the same permutation. **Never** drop identity or assign a step to the wrong task for the sake of columnar layout. In ECS, entity handles/generations must also prevent slot reuse from pointing stale references to new entities.

The `pack/compute/unpack` cost only pays off if the kernel saves enough or the batch is reused. Combining immutable domain snapshots with privately owned temporary mutable buffers can strike a solid balance: easy reasoning at boundaries, efficient inside hot paths.

## 12. Lab Milestones and Acceptance Criteria

Work through the milestones sequentially, **advancing only when the previous milestone's tests pass**. Values below are sample data, not from a production system.

### Milestone A — Immutable Model and First Snapshot

Construct a `Workspace v0` with:

```text
version = 0

CORE:
  T-1 "Prepare"
    S-1: false
    S-2: false
    priority: low
  T-2 "Review"
    S-9: true

OPS:
  (no tasks yet)
```

**Tasks:** use record constructors to validate IDs, step lists, and Map keys. Build the snapshot from `HashMap`/`ArrayList` builders, then mutate/clear the builders. Verify the Workspace still holds identical records.

**Pass criteria:** all fields and ID → object mappings remain accurate; mutating collections returned from accessors is rejected; nested values remain unaffected after builder mutation.

### Milestone B — Sequential Changes

Execute:

```text
v1 = setStepDone(v0, 0, "CORE", "T-1", "S-1", true)
v2 = appendStep(v1, 1, "CORE", "T-1", ("S-3", false))
v3 = putLabel(v2, 2, "CORE", "T-1", "priority", "high")
v4 = removeStep(v3, 3, "CORE", "T-1", "S-2")
```

**Expected state at `v4`:**

```text
version = 4
CORE / T-1:
  steps = [("S-1", true), ("S-3", false)]
  labels = {"priority":"high"}
CORE / T-2: unchanged
OPS: unchanged
```

**Critical checks:** `v0` still has `S-1=false`, `S-2=false`, and `priority=low`. Any reader holding `v0` continues reading those values. Also verify `T-2` and `OPS` reuse the same immutable objects, while `CORE` and `T-1` are new instances.

### Milestone C — Errors and Idempotency

Try:

```text
setStepDone(v4, 4, "CORE", "T-1", "S-1", true)
putLabel(v4, 4, "CORE", "T-1", "priority", "high")
appendStep(v4, 4, "CORE", "T-1", ("S-1", false))
removeStep(v4, 4, "CORE", "T-1", "missing")
setStepDone(v4, 3, "CORE", "T-1", "S-1", false)
```

The first two calls are no-ops, returning **the exact reference `v4`**. The last three reject with their specified exception types without mutating `v4`. For idempotent operations, distinguish a successful no-op from a "missing element" error: the lab intentionally throws on `removeStep(missing)`. Real APIs may choose differently, yet must stay consistent.

### Milestone D — Store Publication and Conflict Handling

Create `Store(v0)` and issue two operations with `expectedVersion = 0`. The first publishes successfully; the second is rejected due to stale version. Verify:

- `Store.read()` returns one root at version 1.
- Fields of the new root match with no partial updates.
- Snapshot `v0` held by a reader remains intact.
- Callers can report conflicts and re-read rather than silently overwriting.

**Pass criteria:** deterministic test for stale versions; for optional two-thread tests, use barriers/latches instead of inserting `Thread.sleep` and hoping.

## 13. Extension Exercises for Learners

### 13.1. Add `renameTask` API

Design:

```text
renameTask(old, expectedVersion, projectId, taskId, newTitle)
  -> Workspace
```

Requirements:

- `newTitle` non-blank.
- Task ID unchanged.
- Preserve steps/labels.
- If new title equals old title, return old snapshot.
- If changed, increment version by 1.
- Leave unrelated tasks/projects unchanged.

**Hint:** construct a new `Task` with the new title and reuse `replaceTask`, without mutating the old record. Verify blank title inputs leave state untouched.

### 13.2. Implement `removeLabel` with an Explicit Contract

Decide:

1. If the label does not exist, return a no-op or throw an error?
2. Does removing a label increment version?
3. If the caller lacks permission to delete labels, which validation/auth layer rejects it?
4. Does the metadata Map need caps on entry count or key/value length?

Never call `labels.remove(key)` directly on a snapshot's Map; construct a new map. Write tests proving other labels are preserved and the old task is unmutated.

### 13.3. Combine Changes into One Commit

Design `applyBatch(Workspace base, long expectedVersion, List<Command>)` with two commands:

```text
SetDone("CORE", "T-1", "S-1", true)
PutLabel("CORE", "T-1", "priority", "high")
```

Enforce an **all-or-nothing** policy: if the second command fails, nothing in the batch publishes. Use a writer-owned draft, validate all commands, then create **one new Workspace** and one CAS. Document that version increments per **batch commit**, not per command.

**Adversarial test:** first command valid, second command has blank label. Initial snapshot and store must show zero effect from the first command. Never let callers observe the mutable draft before commit.

### 13.4. Using IDs and Versions for Read-Only History

Try retaining:

```java
List<SnapshotLab.Workspace> history = List.of(v0, v1, v2, v3, v4);
```

Each snapshot must accurately reflect its version's state. Compute total completed steps in `CORE` across versions. Then answer:

- When retaining 10,000 snapshots, which objects are shared and which stay in heap?
- When keeping only the 10 latest snapshots, which old roots become eligible for GC if no readers hold them?
- Do you need durable history or just an in-memory rollback window?
- If replay across restarts is needed, would you store a **command log** or **snapshots**, and how would you handle schema versions?

Never rely on an in-RAM `List<Workspace>` as a durable audit mechanism: on JVM restart, history is lost.

### 13.5. Introducing SoA Buffers into the Processing Path

A dashboard needs to count completed checklist steps across 100,000 tasks. Compare:

- Traversing the `Workspace` tree and iterating every `Task.steps()`.
- Packing a `taskId[]`, `stepId[]`, `doneFlag[]` batch and scanning `boolean[]` in blocks.

Keep identical logical records and step counts. Measure **pack**, **compute-only**, and **pack + compute** separately; also verify equivalence per step ID, not just total count. If packing from Map/List into SoA runs on every single-scan call, packing can cost more than the kernel saves.

## 14. Common Mistakes When Doing This Lab

| Mistake | Symptom | How to Detect / Fix |
| --- | --- | --- |
| `record` holds caller's `ArrayList` without copying | Caller appends a step and snapshot changes | Defensively copy in constructor; test aliasing. |
| Using only outer `Collections.unmodifiableMap` | Source Map or nested values can still mutate | Independent snapshot and immutable children. |
| Copying Workspace Map yet mutating old `Task` | Both snapshots see the task change | Replace `Task` with a new record and copy path. |
| Assuming `final` makes an object immutable | Inner List/Map remains mutable | Distinguish final references from immutable graphs. |
| Rebuilding Workspace and dropping siblings | Project OPS or Task T-2 disappears | Golden tests and structural-sharing assertions. |
| Using checklist index as identity | Updates hit wrong step after remove/insert | Use `stepId`; use index only inside current snapshot. |
| Omitting duplicate step ID checks | Updates by ID become ambiguous | Validate uniqueness on Task creation and append. |
| Incrementing version before validation | Failed commands advance version | Pure transformation; commit only after validation. |
| No-op creates a new version against contract | Unnecessary conflicts | `assertSame` tests and version invariants. |
| Incrementing with `version + 1` unchecked | Version can wrap negative | Use `Math.addExact`. |
| Reader calls `store.read()` per field | Report mixes v0 and v1 | Hold one root snapshot for the entire read pass. |
| Writer publishes maps/fields separately | Readers see half-old, half-new state | Publish one immutable root reference. |
| Treating failed CAS as succeeded | Lost updates | Return conflict, fetch new snapshot, re-evaluate. |
| Retrying lambdas containing side effects | Emits events or charges multiple times | Pure change proposal + separate side-effect commit. |
| Retaining full history unboundedly | Retained heap/GC spikes | Define retention and snapshot lifecycle management. |
| Calling every immutable update `O(1)` | Large map copies still cost `O(P+T)` | Benchmark across data shapes. |
| Viewing Maps as anti-DOP | Discarding useful ID indexes | Maps for lookup, records for domain, batches for kernels. |
| Optimizing SoA yet forgetting identity mapping | `doneFlag` attaches to wrong step | Assert `(taskId,stepId,done)` tuples after reordering. |

## 15. Pre-Acceptance Verification Checklist

```text
Do Workspace/Project/Task/Step have clear schemas and identities?
Are IDs non-blank, with Map keys always matching child IDs?
Are step IDs unique per task while preserving checklist order?
Are null/empty/invalid values handled explicitly?
Does every constructor defensively copy input collections?
Are there mutable arrays/lists/dates at leaves needing protection?
Do created snapshots expose zero mutable references?
Does mutating builders after creation leave snapshots unchanged?
Do setStepDone/appendStep/removeStep/putLabel return new state?
Does no writer directly mutate any object in an old snapshot?
Is expectedVersion checked with stale conflicts handled?
Do no-ops preserve exact reference and version per contract?
Do invalid commands preserve state, version, and siblings?
Does version increment via Math.addExact without wrapping?
Is only the changed path cloned while reusing immutable branches?
Are all ID-keyed Maps validated without dropping entries?
Do readers hold one root throughout an entire read pass?
Does AtomicReference/CAS publish only complete snapshots?
Are there tests for stale writers and readers holding v0?
Are there JUnit golden examples, invalid inputs, and seeded random traces?
Is there compilation/test execution evidence from the project environment?
Are retained heap and copy costs checked as entry counts grow?
Are retention, cleanup, ownership, and rollback policies defined?
If packing into SoA, are setup costs included and identity/validity preserved?
```

## 16. Self-Test Questions and Completion Criteria

Before checking answers, answer for yourself:

1. **Why is `Map.copyOf(workspaceProjects)` insufficient if `Project` holds a mutable `ArrayList<Task>`?** Give an example of mutating the source after snapshot creation.
2. **What is the difference between an immutable snapshot and atomic publication?** Describe a race when publishing two fields separately.
3. **Which objects must be recreated to update step S-1?** Identify which branches can be structurally shared.
4. **If a Map has one million tasks, why might the lab's copy-on-write not be cheap?** Describe the data shape and measurements needed.
5. **When a CAS fails, why shouldn't payments/emails be automatically re-sent inside the callback?** Relate to side effects and retries.
6. **If `Step` holds a `byte[]`, how must the constructor and accessor change?** Analyze copy-on-read/copy-on-write and ownership.
7. **If two writers update two different tasks at the same version, must one fail?** With single-root CAS and one attempt per writer: yes; to merge, define a retry/merge strategy.
8. **If `putLabel` sets the exact existing value, does version increment?** Answer per the lab contract and contrast with an event-counter policy.
9. **If a reader holds `v5` and a writer publishes `v6`, is the reader forced to read `v6`?** No: the reader already holds root `v5` and should complete on that snapshot.
10. **When does moving checklist processing to arrays/SoA pay off?** Cite correctness, batch size, pass count, packing cost, and real measurements.

### 16.1. Acceptance Rubric

| Criterion | Minimum Evidence | Expected Status |
| --- | --- | --- |
| Data contract | Type/ID/version/null table and tree diagram | Invariants clearly explained. |
| Immutable construction | Tests mutating builders and blocking mutation via accessors | Initial snapshot stays unchanged. |
| Path copying | Old/new and sibling reference tests | Only affected path is recreated. |
| Semantic updates | Golden expected state after 4 changes | Steps, labels, and version accurate. |
| Validation/errors | Stale, duplicate, missing, invalid label cases | Invalid inputs leave old snapshot untouched. |
| No-op/overflow | Equality/reference and `Long.MAX_VALUE` tests | Accurate version contract. |
| Publication | Store CAS and stale writer tests | No silent lost updates. |
| Property/random | Seed, trace, independent list oracle | Step-by-step comparison, reproducible failures. |
| Performance | Map/List size table, alloc/latency if run | Accurately states costs and limits. |
| Scalability design | Conditional Batch/SoA/ECS/retention discussion | Never trades correctness for speed. |

**Execution note:** Code and tests in this document are examples for learners to place in a Java 17 project and run. Authoring this Markdown lesson does not mean the code was compiled or JUnit executed; record actual outputs from your project's build tools to mark those criteria verified.

**Conclusion:** Designing **immutable snapshots** is not merely adding `final` or wrapping the outer layer with `Map.copyOf`. You must establish contracts at every level of nested data, guard collections/leaves from mutable aliasing, and update by constructing **new values along the path** while sharing already-immutable branches. Pure transformations ensure single-snapshot correctness; `AtomicReference`/CAS enables publishing an intact root and detecting writer conflicts within one JVM. Only after golden tests, oracles, failure tests, and versioning are solid should you measure copy costs, retention, batch/SoA, or SIMD to choose trade-offs suited to real workloads.
