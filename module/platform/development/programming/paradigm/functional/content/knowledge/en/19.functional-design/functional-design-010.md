# Updating Nested Data While Keeping the Model Easy to Understand

Real-world applications rarely contain only flat values. Data is often deeply nested: a workspace holds projects, each project holds tasks, and each task has labels, an assignee, and a checklist. When a user marks **one** item complete, the system must update just that item without accidentally modifying anything else.

In **Functional Programming**, we typically model updates as transformations:

\[
\operatorname{update}: State \times Action \rightarrow State
\]

The function takes the old state and the requested change, and **returns a new state**. If pure, it does not mutate the input state or perform I/O; identical inputs yield equivalent results. However, with many nesting levels, repeated object spreads (`...`), `map` calls, and nested callbacks can produce verbose code that is hard to check and easy to miswire.

The design problem is not "how to eliminate every assignment", but **preserving a consistent data model, clear update boundaries, readable business rules, and reasonable cost**. This lesson belongs to the **Functional Design** chapter of the **FUNCTIONAL_PROGRAMMING** module. We progress from manual nested updates to targeted update helpers, structural sharing, lenses/optics, and connecting pure state transitions with real persistence.

After this lesson, you will be able to:

- Explain why mutating nested objects in place creates risks when multiple parts of a program share state.
- Write immutable updates for objects, arrays, and deep branches without copying all data.
- Preserve references on unchanged branches, and understand `===` versus content equality.
- Handle nonexistent paths with explicit error outcomes rather than silently doing nothing.
- Choose between named update functions, reducers, lenses, traversals, copy-on-write libraries, and normalized data models.
- Understand the boundary between pure state calculations and I/O, concurrent update conflicts, and testing.

## 1. Data Model: Multi-Level Yet Clear in Meaning

We use a running example: a **workspace** containing projects; each project contains tasks; each task has a checklist.

~~~ts
type ChecklistItem = Readonly<{
  id: string;
  text: string;
  checked: boolean;
}>;

type Task = Readonly<{
  id: string;
  title: string;
  done: boolean;
  labels: readonly string[];
  details: Readonly<{
    assigneeId: string | null;
    checklist: readonly ChecklistItem[];
  }>;
}>;

type Project = Readonly<{
  id: string;
  name: string;
  archived: boolean;
  tasks: readonly Task[];
}>;

type Workspace = Readonly<{
  id: string;
  selectedProjectId: string | null;
  projects: readonly Project[];
}>;
~~~

A sample value:

~~~ts
const workspace: Workspace = {
  id: "w-1",
  selectedProjectId: "p-1",
  projects: [
    {
      id: "p-1",
      name: "Learning Platform",
      archived: false,
      tasks: [
        {
          id: "t-1",
          title: "Design API",
          done: false,
          labels: ["backend"],
          details: {
            assigneeId: "u-1",
            checklist: [],
          },
        },
        {
          id: "t-2",
          title: "Write docs",
          done: false,
          labels: ["docs"],
          details: {
            assigneeId: null,
            checklist: [
              { id: "c-1", text: "Outline", checked: false },
              { id: "c-2", text: "Examples", checked: false },
            ],
          },
        },
      ],
    },
    {
      id: "p-2",
      name: "Internal App",
      archived: false,
      tasks: [],
    },
  ],
};
~~~

The path to checklist item `c-2` is:

~~~text
Workspace
└── projects
    ├── Project p-1
    │   └── tasks
    │       ├── Task t-1
    │       └── Task t-2
    │           └── details
    │               └── checklist
    │                   ├── Item c-1
    │                   └── Item c-2  ← target to update
    └── Project p-2
~~~

`Readonly<T>` and `readonly T[]` express the **intent not to mutate via the current reference** during TypeScript type checking. They **do not freeze objects at runtime** and do not guarantee deep immutability if other code holds mutable references. Thus, real designs must also define data ownership, external data validation, and update callback responsibilities.

## 2. Why Direct Mutation Causes Trouble

Suppose another variable holds a reference to the first project:

~~~ts
const original = workspace;
const selected = original.projects[0];

// Do not do this when treating state as immutable:
// (original.projects[0].tasks[1] as MutableTask).done = true;
~~~

If shared objects are mutated in place, both `selected` and `original` see the new value even though nobody received a new state from an update function. This complicates:

- **Reasoning:** the same variable can represent two different states over time.
- **Testing:** test execution order can affect shared fixtures.
- **Undo/redo:** "old" and "new" snapshots may actually point to the same mutated object.
- **Reference-based UIs:** checks like `oldState === newState` can miss deep mutations.
- **Concurrency:** multiple tasks updating the same object can overwrite one another.

We want a transformation of the form:

\[
S_{\text{next}} = f(S_{\text{previous}}, \text{change})
\]

with two key properties:

1. **The old value is not mutated** by the update.
2. **The new value describes precisely what changed**; unrelated parts preserve their meaning.

This **does not require deep-copying the entire structure on every update**. Instead, recreate only the nodes along the path to the changed part and keep references to remaining branches.

## 3. Spread and Map Updates: Right Direction, Easily Verbose

For example, setting `done = true` on task `t-2` in project `p-1`:

~~~ts
const nextWorkspace: Workspace = {
  ...workspace,
  projects: workspace.projects.map((project) =>
    project.id === "p-1"
      ? {
          ...project,
          tasks: project.tasks.map((task) =>
            task.id === "t-2"
              ? { ...task, done: true }
              : task
          ),
        }
      : project
  ),
};

console.assert(workspace.projects[0].tasks[1].done === false);
console.assert(nextWorkspace.projects[0].tasks[1].done === true);
~~~

This snippet has one good property: it does not mutate `workspace` directly. It uses `map` to allocate new arrays where needed and `...` to retain unchanged fields.

Yet several drawbacks remain:

- The `projects → tasks → done` traversal is repeated directly in business logic.
- Nested branches obscure "which **exact item** is being updated?".
- If project `p-1` or task `t-2` does not exist, a result is still returned with **no error**.
- If `done` was already `true`, new objects and arrays are still allocated despite identical content.
- If multiple screens perform similar updates, lookup and branch-reconstruction logic gets duplicated.

For a single simple operation, writing it directly can be reasonable. As the model grows, **name update operations clearly** and **separate finding the target location from the task-transformation rule**.

### When Updating Even Deeper

Checking off `c-2` in the checklist requires descending further into `details` and `checklist`:

~~~ts
const checkedWorkspace: Workspace = {
  ...workspace,
  projects: workspace.projects.map((project) =>
    project.id !== "p-1"
      ? project
      : {
          ...project,
          tasks: project.tasks.map((task) =>
            task.id !== "t-2"
              ? task
              : {
                  ...task,
                  details: {
                    ...task.details,
                    checklist: task.details.checklist.map((item) =>
                      item.id === "c-2"
                        ? { ...item, checked: true }
                        : item
                    ),
                  },
                }
          ),
        }
  ),
};
~~~

This is a **valid immutable update**, yet multi-level nested callbacks start obscuring the very simple business rule: "mark Examples as checked".

## 4. Structural Sharing: Copy the Path, Not the World

**Structural sharing** means the new state reuses **unchanged parts** of the old state.

~~~text
Old State                      New State
Workspace A                    Workspace B (new)
    │                              │
    ├── Project p-1 (old)          ├── Project p-1 (new)
    │      ├── Task t-1 ◀──────────┤      ├── Task t-1 (shared)
    │      └── Task t-2 (old)      │      └── Task t-2 (new)
    │                                     └── done = true
    └── Project p-2 ◀──────────────└── Project p-2 (shared)
~~~

For `nextWorkspace` from section 3:

~~~ts
console.assert(nextWorkspace !== workspace);
console.assert(nextWorkspace.projects !== workspace.projects);
console.assert(nextWorkspace.projects[0] !== workspace.projects[0]);

console.assert(
  nextWorkspace.projects[0].tasks[1] !==
  workspace.projects[0].tasks[1]
);

console.assert(
  nextWorkspace.projects[0].tasks[0] ===
  workspace.projects[0].tasks[0]
);

console.assert(
  nextWorkspace.projects[1] ===
  workspace.projects[1]
);
~~~

**Reference equality (`===`) and value equality are different things.** Two objects with identical data may not be `===`. Conversely, two paths pointing to one shared object will both observe changes if that object is mutated.

Structural sharing helps UI change detection and avoids reallocating whole structures. Yet it is safe only if shared objects are **never mutated secretly** while in use.

## 5. Separate Navigation Logic from Change Logic

A well-named update function should answer two questions:

- **Target:** which project and task need changing?
- **Transformation:** how should that task change?

We also need a clear policy when the target is missing. To avoid silently failing updates, use a result type:

~~~ts
type UpdateError = Readonly<{
  kind: "project-not-found" | "task-not-found" | "task-id-changed";
  id: string;
}>;

type Result<A, E> =
  | Readonly<{ ok: true; value: A }>
  | Readonly<{ ok: false; error: E }>;

const ok = <A, E = never>(value: A): Result<A, E> =>
  ({ ok: true, value });

const err = <A, E>(error: E): Result<A, E> =>
  ({ ok: false, error });
~~~

`modifyTask` locates a task by ID and rebuilds only the necessary branches:

~~~ts
function modifyTask(
  state: Workspace,
  projectId: string,
  taskId: string,
  change: (task: Task) => Task
): Result<Workspace, UpdateError> {
  const projectIndex = state.projects.findIndex(
    (project) => project.id === projectId
  );
  if (projectIndex < 0) {
    return err<Workspace, UpdateError>({
      kind: "project-not-found",
      id: projectId,
    });
  }

  // Index was checked >= 0 so the element exists
  // assuming array stability during this call.
  const project = state.projects[projectIndex]!;
  const taskIndex = project.tasks.findIndex(
    (task) => task.id === taskId
  );
  if (taskIndex < 0) {
    return err<Workspace, UpdateError>({
      kind: "task-not-found",
      id: taskId,
    });
  }

  const previousTask = project.tasks[taskIndex]!;
  const nextTask = change(previousTask);

  // ID is an identity key and must not change in this operation.
  if (nextTask.id !== previousTask.id) {
    return err<Workspace, UpdateError>({
      kind: "task-id-changed",
      id: previousTask.id,
    });
  }

  // Callback returning the exact same reference signals no change proposed.
  if (nextTask === previousTask) return ok(state);

  const nextTasks = [...project.tasks];
  nextTasks[taskIndex] = nextTask;

  const nextProjects = [...state.projects];
  nextProjects[projectIndex] = {
    ...project,
    tasks: nextTasks,
  };

  return ok({
    ...state,
    projects: nextProjects,
  });
}
~~~

Points to remember:

1. `modifyTask` does not know which task fields will change; it is responsible only for **locating the right task and rebuilding the path**.
2. If the project or task is missing, it returns an error `Result` with a specific code.
3. If the callback returns **the exact prior object**, the function preserves the entire `state` reference. This is an explicit **performance convention**, not automatic recognition of value equality between two distinct objects.
4. If the callback alters `id`, the operation is rejected to preserve structural identity invariants.
5. The function is pure only when `change` is pure and inputs are stable. A callback intentionally mutating `previousTask` via casts breaks the contract.

`findIndex` assumes **IDs are unique within the search scope**. If data contains duplicate task IDs, only the first match is updated; uniqueness must be enforced when creating or ingesting data.

## 6. Build Readable Business Operations on Top of Helpers

Once `modifyTask` exists, "mark task done" becomes concise and intention-revealing:

~~~ts
function setTaskDone(
  state: Workspace,
  projectId: string,
  taskId: string,
  done: boolean
): Result<Workspace, UpdateError> {
  return modifyTask(state, projectId, taskId, (task) =>
    task.done === done
      ? task
      : { ...task, done }
  );
}

const changed = setTaskDone(workspace, "p-1", "t-2", true);

console.assert(changed.ok);
if (changed.ok) {
  console.assert(changed.value.projects[0].tasks[1].done);
  console.assert(!workspace.projects[0].tasks[1].done);

  const repeated = setTaskDone(changed.value, "p-1", "t-2", true);
  console.assert(repeated.ok);
  if (repeated.ok) {
    console.assert(repeated.value === changed.value);
  }
}
~~~

Here the rule **"if already at the target value, make no change"** lives in the business operation, while locating and rebuilding live in `modifyTask`.

### Renaming Without Allowing Empty Strings

A real update operation may carry **data-validation errors** in addition to missing-target errors. We can define an extended error type:

~~~ts
type RenameError =
  | UpdateError
  | Readonly<{ kind: "invalid-title"; reason: string }>;

function renameTask(
  state: Workspace,
  projectId: string,
  taskId: string,
  newTitle: string
): Result<Workspace, RenameError> {
  const title = newTitle.trim();
  if (title.length === 0) {
    return err<Workspace, RenameError>({
      kind: "invalid-title",
      reason: "Title must not be empty",
    });
  }
  if (title.length > 120) {
    return err<Workspace, RenameError>({
      kind: "invalid-title",
      reason: "Title exceeds 120 characters",
    });
  }

  return modifyTask(state, projectId, taskId, (task) =>
    task.title === title
      ? task
      : { ...task, title }
  );
}
~~~

The function validates `title` first, then calls the helper. In TypeScript, `Result<Workspace, UpdateError>` is assignable to `Result<Workspace, RenameError>` because `UpdateError` is a narrower error union; under other type rules or libraries, an explicit error-mapping helper may be needed.

This demonstrates **clearer code through business-named operations**: callers simply call `renameTask` without rewriting four nested `map` layers.

## 7. Nested Arrays: Updating One Checklist Item

Going deeper into `Task.details.checklist`, define an operation with **clear target and errors**. Here we add another error variant:

~~~ts
type ChecklistError =
  | UpdateError
  | Readonly<{ kind: "checklist-item-not-found"; id: string }>;

function setChecklistChecked(
  state: Workspace,
  projectId: string,
  taskId: string,
  itemId: string,
  checked: boolean
): Result<Workspace, ChecklistError> {
  const project = state.projects.find((p) => p.id === projectId);
  if (!project) {
    return err<Workspace, ChecklistError>({
      kind: "project-not-found",
      id: projectId,
    });
  }

  const task = project.tasks.find((t) => t.id === taskId);
  if (!task) {
    return err<Workspace, ChecklistError>({
      kind: "task-not-found",
      id: taskId,
    });
  }

  const item = task.details.checklist.find((x) => x.id === itemId);
  if (!item) {
    return err<Workspace, ChecklistError>({
      kind: "checklist-item-not-found",
      id: itemId,
    });
  }

  return modifyTask(state, projectId, taskId, (current) => {
    if (item.checked === checked) return current;

    return {
      ...current,
      details: {
        ...current.details,
        checklist: current.details.checklist.map((x) =>
          x.id === itemId
            ? { ...x, checked }
            : x
        ),
      },
    };
  });
}
~~~

We deliberately **do not** ignore a missing `itemId`. If a user clicks an item already deleted on another device, the app may need to display a conflict rather than claiming success. A missing path is a business decision, not merely a technical error.

~~~ts
const updated = setChecklistChecked(
  workspace,
  "p-1",
  "t-2",
  "c-2",
  true
);

console.assert(updated.ok);
if (updated.ok) {
  const oldItems = workspace.projects[0].tasks[1].details.checklist;
  const newItems = updated.value.projects[0].tasks[1].details.checklist;

  console.assert(oldItems[1].checked === false);
  console.assert(newItems[1].checked === true);
  console.assert(oldItems[0] === newItems[0]);
}
~~~

With immutable input state, the callback allocates only one new `ChecklistItem` for `c-2`. Item `c-1` keeps the same reference. If `checked` was already right, the entire state reference is preserved per `modifyTask`'s convention.

### Not Every Array Operation Is an "Update"

Distinguish three operations:

- **Update existing element:** find by ID, replace just that element, error if missing when required.
- **Add element:** check duplicate IDs, decide insertion position, return a new list.
- **Remove element:** choose missing-element policy; in some APIs removing an absent element is idempotently successful, while in others it must error.

Avoid using a vague "upsert" function everywhere if silently creating new items or ignoring missing ones can corrupt data.

## 8. Optional Data and Sum Types: Never Traverse an Uncertain Path Blindly

Nested data is not limited to objects and arrays. A branch may have **no value**:

~~~ts
type Profile = Readonly<{
  id: string;
  address: Readonly<{
    city: string;
    postalCode: string;
  }> | null;
}>;

const profile: Profile = {
  id: "u-1",
  address: null,
};
~~~

To update `postalCode`, there are at least two sensible policies:

1. **Update only if an address exists:** if `address === null`, return an error.
2. **Create a new address if absent:** require supplying all mandatory fields, such as both `city` and `postalCode`.

No deep-access helper automatically knows the right policy. Under the first option:

~~~ts
type AddressError = Readonly<{ kind: "address-missing" }>;

function updatePostalCode(
  input: Profile,
  postalCode: string
): Result<Profile, AddressError> {
  if (input.address === null) {
    return err<Profile, AddressError>({
      kind: "address-missing",
    });
  }

  if (input.address.postalCode === postalCode) return ok(input);

  return ok({
    ...input,
    address: {
      ...input.address,
      postalCode,
    },
  });
}

console.assert(!updatePostalCode(profile, "70000").ok);
~~~

The function does not conjure up an empty address just to make updating convenient. If the business wants creation, define a separate named operation like `setAddress` accepting a **complete valid address value**.

### With Unions, Match the Right Variant

~~~ts
type Payment =
  | Readonly<{ kind: "card"; lastFour: string }>
  | Readonly<{ kind: "bank"; accountAlias: string }>;

function showPayment(payment: Payment): string {
  switch (payment.kind) {
    case "card":
      return "Card ****" + payment.lastFour;
    case "bank":
      return "Account " + payment.accountAlias;
  }
}
~~~

Never force a path like `payment.lastFour` across all variants. **Pattern matching** or discriminated `kind` checks preserve correctness.

In optics terminology, focusing on a field that **always exists** differs from focusing on a field that **exists only in some cases**. The latter requires structures supporting absent targets, such as a *prism* or *affine traversal*.

## 9. Protect Business Invariants Instead of Allowing Arbitrary Field Edits

An overly general update API looks flexible:

~~~ts
// Illustrates an API prone to business-logic loopholes:
type AnyTaskPatch = Partial<Task>;
~~~

However, `Partial<Task>` lets callers pass a new `id`, replace all of `details`, or inject an unvalidated checklist. It **does not guarantee valid updates** under system rules.

Design patches around **allowed editable fields**:

~~~ts
type TaskDisplayPatch = Readonly<{
  title?: string;
  done?: boolean;
}>;

type PatchError =
  | Readonly<{ kind: "invalid-title" }>
  | UpdateError;

function patchTaskDisplay(
  state: Workspace,
  projectId: string,
  taskId: string,
  patch: TaskDisplayPatch
): Result<Workspace, PatchError> {
  if (patch.title !== undefined && patch.title.trim().length === 0) {
    return err<Workspace, PatchError>({
      kind: "invalid-title",
    });
  }

  return modifyTask(state, projectId, taskId, (task) => {
    const title = patch.title === undefined
      ? task.title
      : patch.title.trim();
    const done = patch.done === undefined
      ? task.done
      : patch.done;

    return title === task.title && done === task.done
      ? task
      : { ...task, title, done };
  });
}
~~~

This function forbids modifying `id`, `labels`, or `details` via patches. Instead of mixing disparate policies into one open object, **edit permissions** are expressed right in the interface.

If the application must distinguish "field omitted from patch" from "field explicitly set to `undefined`", define explicit rules and validate inputs at runtime. TypeScript types do not validate JSON; a network payload can carry wrong-typed values despite a `TaskDisplayPatch` label.

### Two Updates Are Not Always Commutative

Suppose two actions both modify `title`:

~~~ts
const setA = (task: Task): Task => ({ ...task, title: "A" });
const setB = (task: Task): Task => ({ ...task, title: "B" });

const target = workspace.projects[0].tasks[1];

console.assert(setB(setA(target)).title === "B");
console.assert(setA(setB(target)).title === "A");
~~~

The outcome depends on order. **Pure functions do not mean changes can be reordered freely.** Updates to different fields can often be independent by value, yet whenever they interact with business rules, timestamps, or shared data, examine them before running concurrently.

## 10. Reducer: Expressing Changes with Named Actions

When a state supports many update kinds, we can define an **Action** type and a pure **reducer**:

~~~ts
type WorkspaceAction =
  | Readonly<{
      type: "task-done-set";
      projectId: string;
      taskId: string;
      done: boolean;
    }>
  | Readonly<{
      type: "task-renamed";
      projectId: string;
      taskId: string;
      title: string;
    }>
  | Readonly<{
      type: "checklist-checked-set";
      projectId: string;
      taskId: string;
      itemId: string;
      checked: boolean;
    }>;

type WorkspaceFailure =
  | UpdateError
  | RenameError
  | ChecklistError;

function reduceWorkspace(
  state: Workspace,
  action: WorkspaceAction
): Result<Workspace, WorkspaceFailure> {
  switch (action.type) {
    case "task-done-set":
      return setTaskDone(
        state,
        action.projectId,
        action.taskId,
        action.done
      );
    case "task-renamed":
      return renameTask(
        state,
        action.projectId,
        action.taskId,
        action.title
      );
    case "checklist-checked-set":
      return setChecklistChecked(
        state,
        action.projectId,
        action.taskId,
        action.itemId,
        action.checked
      );
  }
}
~~~

A reducer's goal is not creating one giant `switch` full of raw logic. Each branch simply **delegates to a named business operation**. Consequently:

- Valid operations are represented by a *discriminated union*.
- Each operation can be tested individually.
- Pure actions can be applied sequentially to compute final state.
- Errors are handled explicitly instead of being ignored.

### Folding a Sequence of Actions

When all actions must run **in order** and stop on error:

~~~ts
function applyActions(
  initial: Workspace,
  actions: readonly WorkspaceAction[]
): Result<Workspace, WorkspaceFailure> {
  let current: Result<Workspace, WorkspaceFailure> = ok(initial);

  for (const action of actions) {
    if (!current.ok) return current;
    current = reduceWorkspace(current.value, action);
  }
  return current;
}

const changes: readonly WorkspaceAction[] = [
  { type: "task-renamed", projectId: "p-1",
    taskId: "t-2", title: "Write guides" },
  { type: "task-done-set", projectId: "p-1",
    taskId: "t-2", done: true },
];

const finalState = applyActions(workspace, changes);
console.assert(finalState.ok);
~~~

`current` is a local variable updated inside the function. It does not mutate `initial` or external state. **Using a local variable does not mean observable side effects**; purity depends on whole-function behavior and the functions invoked.

With an abstract `reduce` or `fold`, the same logic can be expressed too. The loop version makes **early stopping on error** clearer and avoids unnecessary callback calls.

## 11. Lens: Abstracting an Always-Present Focus

When many updates target fields that **always exist** inside nested records, a functional programming concept is the **lens**. Think of a lens as a pair of operations:

- `get(s)`: read the **focused part** from `s`.
- `set(s, a)`: return a new `s` with the focused part replaced by `a`.

Simple interface:

~~~ts
type Lens<S, A> = Readonly<{
  get: (source: S) => A;
  set: (source: S, value: A) => S;
}>;

function modifyLens<S, A>(
  lens: Lens<S, A>,
  source: S,
  transform: (value: A) => A
): S {
  return lens.set(source, transform(lens.get(source)));
}
~~~

Small configuration example:

~~~ts
type AppConfig = Readonly<{
  theme: "light" | "dark";
  notifications: Readonly<{
    emailEnabled: boolean;
    dailyDigest: boolean;
  }>;
}>;

const notificationsLens: Lens<
  AppConfig,
  AppConfig["notifications"]
> = {
  get: (config) => config.notifications,
  set: (config, notifications) =>
    config.notifications === notifications
      ? config
      : { ...config, notifications },
};

const emailEnabledLens: Lens<
  AppConfig["notifications"],
  boolean
> = {
  get: (notifications) => notifications.emailEnabled,
  set: (notifications, emailEnabled) =>
    notifications.emailEnabled === emailEnabled
      ? notifications
      : { ...notifications, emailEnabled },
};
~~~

Two lenses can **compose** into a lens targeting the nested field directly:

~~~ts
function composeLens<S, A, B>(
  outer: Lens<S, A>,
  inner: Lens<A, B>
): Lens<S, B> {
  return {
    get: (source) => inner.get(outer.get(source)),
    set: (source, value) => {
      const oldInnerSource = outer.get(source);
      const nextInnerSource = inner.set(oldInnerSource, value);
      return outer.set(source, nextInnerSource);
    },
  };
}

const config: AppConfig = {
  theme: "dark",
  notifications: {
    emailEnabled: false,
    dailyDigest: true,
  },
};

const emailLens = composeLens(
  notificationsLens,
  emailEnabledLens
);

const changedConfig = modifyLens(
  emailLens,
  config,
  (enabled) => !enabled
);

console.assert(config.notifications.emailEnabled === false);
console.assert(changedConfig.notifications.emailEnabled === true);
console.assert(changedConfig.theme === config.theme);
~~~

Thanks to `composeLens`, business code uses `emailLens` without manually invoking `get` and `set` at every level.

### Three Lens Laws

A "well-behaved" lens should satisfy three **value-level** properties:

1. **Get–Put:** reading and writing back the same value does not alter the source's **meaning**.
2. **Put–Get:** writing a value and reading it back yields the value just written.
3. **Put–Put:** writing `a` then `b` has the same outcome as writing `b` directly.

\[
\begin{aligned}
\operatorname{set}(s,\operatorname{get}(s)) &\equiv s \\
\operatorname{get}(\operatorname{set}(s,a)) &= a \\
\operatorname{set}(\operatorname{set}(s,a),b)
&\equiv\operatorname{set}(s,b)
\end{aligned}
\]

For objects, `≡` usually means **value equality**, not necessarily reference identity. The two lenses above also preserve references when unchanged, which is an **additional optimization**, not part of the core lens laws.

If `set` silently alters other fields, rejects valid values, or performs side effects, re-examine the laws and API intent before calling it a lens.

## 12. Lenses Do Not Replace Array Element Lookup

Lenses fit best when a target **always exists and has a single fixed position**. With a `tasks` array, "focusing on the task with ID `t-2`" is not guaranteed to succeed: the task might be deleted, or data might contain duplicate IDs.

Never build a generic lens assuming:

~~~text
workspace.projects[0].tasks[1].details.checklist[1]
~~~

is always **item `c-2`**. After insertions, sorting, or filtering, that index can point to a different item.

Broader optics concepts capture this distinction:

| Tool | Focus | Appropriate Use Case |
| --- | --- | --- |
| **Lens** | One always-present value | Fixed field in a record |
| **Prism** | One variant that may or may not match | Variant `kind: "card"` in a union |
| **Optional/Affine traversal** | At most one value, possibly absent | Key lookup or optional field |
| **Traversal** | Zero, one, or many values | Updating all tasks matching a predicate |

Exact names and APIs vary by library, yet the key idea is: **the possibility of an absent target must appear in the contract**. When ID lookup can fail, explicitly return `Option`/`Result` or follow a "no-op" policy rather than using type casts to assume presence.

### When Are Optics Libraries Unnecessary?

If an application has only a handful of deep updates, named functions like `setTaskDone`, `renameTask`, and `setChecklistChecked` are usually easier to read than a generic abstraction system.

Lenses or traversals pay off when **many updates share identical paths**, when data models have fixed fields composed across many modules, or when the team agrees on the convention. An abstraction earns its keep only when it reduces complexity **for maintainers**, not merely character count.

## 13. Is "Mutate-Style" Copy-on-Write Appropriate?

Some libraries support **copy-on-write**: authors express intent using mutation syntax on a **managed draft**, while the library produces a new state leaving the original source intact.

Conceptual example using syntax from a library like Immer:

~~~ts
// Illustration assuming the project installed a library providing produce.
import { produce } from "immer";

const next = produce(workspace, (draft) => {
  const project = draft.projects.find((p) => p.id === "p-1");
  const task = project?.tasks.find((t) => t.id === "t-2");
  if (task) {
    task.done = true;
  }
});
~~~

Here assignments modify the library-managed **draft**, not the original `workspace`. This illustrates update syntax; compiling and running it requires installing and importing the library and checking which object types it supports.

Considerations:

- Can eliminate many spread layers in deep updates.
- Still requires specifying the **policy when `project` or `task` is missing**. This example silently skips when absent; business APIs may need errors.
- Does not replace validating business rules, edit permissions, and identity keys.
- Never infer from "mutate draft" syntax that external references outside the draft are also copied and protected.
- Structural sharing, freezing, patch generation, and performance depend on library version and configuration; evaluate in your project environment.

The goal is not "banning" assignment syntax, but **separating mutation of live shared state from describing a transformation that yields a new state**.

## 14. When Nesting Gets Too Deep: Consider Normalizing Data

Sometimes verbose update code is not merely a syntax issue. It can signal a **data model that is too deeply nested** for frequent operations.

For example, if many places look up tasks by ID, extract lookup maps:

~~~ts
type ProjectIndex = Readonly<{
  id: string;
  name: string;
  taskIds: readonly string[];
}>;

type NormalizedWorkspace = Readonly<{
  projectsById: Readonly<Record<string, ProjectIndex>>;
  tasksById: Readonly<Record<string, Task>>;
}>;
~~~

Instead of scanning `projects` then `tasks`, access directly by ID:

~~~ts
function markDoneNormalized(
  state: NormalizedWorkspace,
  taskId: string
): Result<NormalizedWorkspace, UpdateError> {
  const task = state.tasksById[taskId];
  if (task === undefined) {
    return err<NormalizedWorkspace, UpdateError>({
      kind: "task-not-found",
      id: taskId,
    });
  }
  if (task.done) return ok(state);

  return ok({
    ...state,
    tasksById: {
      ...state.tasksById,
      [taskId]: { ...task, done: true },
    },
  });
}
~~~

This is **data normalization**: relationships between projects and tasks are represented via `taskIds` rather than nesting full `Task` objects. Advantages include fast ID lookup and avoiding duplicate task copies in multiple branches.

Yet it introduces new responsibilities:

- Maintaining consistency between `taskIds` and `tasksById`.
- Handling dangling IDs in relationships missing from lookup maps.
- Preserving display order explicitly if `taskIds` is ordered.
- Deciding when deleting a task whether to clean up all references and related data.

Spreading a `Record` object may still **copy many keys**; normalization shortens update paths, **without guaranteeing constant-time copying complexity**. For very large datasets, consider persistent data structures or a proper database.

### Choose the Model Based on Common Operations

If most screens render the **entire project tree** and updates are rare, nested structures can be the clearest model. If most operations **find/edit tasks by ID** across many places, normalization simplifies code and prevents storing one task in multiple spots.

Never normalize solely because nesting seems "bad", nor keep everything deeply nested solely because JSON arrived that way. Modeling is a design decision guided by **queries, updates, consistency, and usage**.

## 15. Cost: Immutable Updates Do Not Always Cost $O(n)$ of the Entire System

Along a **fixed chain of objects** from root to field, spreading typically copies only objects on **that path**. At depth `d`, newly allocated nodes scale roughly with `d`, though cost also depends on how many fields each object copies.

For **arrays**, `map`, `slice`, or spread allocates a new array proportional to that array's length, even when only one element changes. In `modifyTask` from section 5:

- Finding the project via `findIndex` scans up to `p` projects.
- Finding the task via `findIndex` scans up to `t` tasks in that project.
- On change, allocates a new projects array of length `p` and a new tasks array of length `t`.
- Rebuilds only one `Task`, one `Project`, and one `Workspace`; remaining branches are shared.

Thus time and memory costs depend on **array sizes along the path**, not just nesting depth. If `projects` and `tasks` are huge, copying those arrays can become significant.

### Avoid Allocating New State When Values Do Not Change

~~~ts
function setLabelIfMissing(
  task: Task,
  label: string
): Task {
  if (task.labels.includes(label)) return task;
  return {
    ...task,
    labels: [...task.labels, label],
  };
}
~~~

With stable inputs, this adds the label only if absent. Returning the original `task` when unchanged lets `modifyTask` avoid rebuilding the root. This helps when UIs rely on reference equality to detect which slices changed.

Still, **never treat `===` as the sole criterion for correctness**: different references do not imply different contents, and identical references do not guarantee other code did not mutate the data. When needed, check **business values** using explicit properties or value comparisons.

### Weigh Abstraction Overhead

Generic updaters, lenses, traversals, copy-on-write, and persistent collections all carry costs: object allocations, closures, API learning curves, or metadata encoding. Optimize based on **actual hot update paths** and benchmarks, not merely counting spreads in a snippet.

## 16. Local Updates Differ from Durable Updates

`setTaskDone` produces a **new `Workspace` value in memory**. It has not written anything to a database. If two users edit a task concurrently, both may start from the same snapshot:

~~~text
                  Workspace revision 12
                      /         \
                     /           \
            User A                User B
       renames title to X    renames title to Y
          snapshot A            snapshot B
                     \           /
                      \         /
                Both try to save
~~~

Without backend conflict control, one user's change can overwrite the other's. **In-memory immutability does not automatically ensure consistency under concurrent updates.**

A simple persistence contract pattern is **optimistic concurrency control**:

~~~ts
type PersistedWorkspace = Readonly<{
  revision: number;
  state: Workspace;
}>;

type SaveResult =
  | Readonly<{ ok: true; revision: number }>
  | Readonly<{ ok: false; kind: "version-conflict" }>;

type WorkspaceStore = Readonly<{
  load: () => Promise<PersistedWorkspace>;
  saveIfRevisionMatches: (
    expectedRevision: number,
    next: Workspace
  ) => Promise<SaveResult>;
}>;

async function persistTaskDone(
  store: WorkspaceStore,
  projectId: string,
  taskId: string,
  done: boolean
): Promise<Result<SaveResult, UpdateError>> {
  const snapshot = await store.load();
  const changed = setTaskDone(
    snapshot.state, projectId, taskId, done
  );
  if (!changed.ok) return changed;

  const saved = await store.saveIfRevisionMatches(
    snapshot.revision,
    changed.value
  );
  return ok(saved);
}
~~~

Here **the effectful storage layer** sits outside pure `setTaskDone`. `saveIfRevisionMatches` is a **contract that must be enforced atomically at the storage layer**; function names and TypeScript types do not provide atomicity automatically.

On `version-conflict`, the application can reload, show the conflict, or **reapply the business action onto the fresh snapshot** if safe. Never blindly overwrite the entire state with stale data.

Renaming titles, checking checklist items, and adding labels may each have **different conflict-resolution rules**. For instance, adding a label may be idempotent by label ID, whereas renaming a title may require deciding which user wins. Those policies must be designed explicitly; they cannot be deduced from spreads or reducers.

## 17. Testing: Values, Immutability, References, and Error Cases

For nested updates, checking only "is `done` now `true`?" is not enough. Verify both **the old input** and **unrelated branches**.

~~~ts
const outcome = setTaskDone(workspace, "p-1", "t-2", true);
console.assert(outcome.ok);

if (outcome.ok) {
  const next = outcome.value;

  // Business value is right.
  console.assert(next.projects[0].tasks[1].done === true);

  // Input was not mutated.
  console.assert(workspace.projects[0].tasks[1].done === false);

  // Unchanged branches are reused.
  console.assert(next.projects[1] === workspace.projects[1]);
  console.assert(
    next.projects[0].tasks[0] ===
    workspace.projects[0].tasks[0]
  );

  // Changed branches have new references.
  console.assert(next !== workspace);
  console.assert(next.projects[0] !== workspace.projects[0]);
  console.assert(
    next.projects[0].tasks[1] !== workspace.projects[0].tasks[1]
  );
}
~~~

### Testing Missing Paths

~~~ts
const missingProject = setTaskDone(
  workspace, "no-such-project", "t-2", true
);
const missingTask = setTaskDone(
  workspace, "p-1", "no-such-task", true
);

console.assert(!missingProject.ok);
if (!missingProject.ok) {
  console.assert(missingProject.error.kind === "project-not-found");
}

console.assert(!missingTask.ok);
if (!missingTask.ok) {
  console.assert(missingTask.error.kind === "task-not-found");
}
~~~

### Invariants Worth Checking with Property-Based Tests

- **Input untouched:** before and after calling the function, source data retains identical values.
- **Targeted scope:** only the task with the chosen ID changes; other tasks remain identical.
- **No unintended additions or deletions:** updates do not alter project, task, or checklist counts unless intended.
- **Unchanged ID:** the identity key of the updated task remains intact.
- **Value-level idempotency:** setting `done=true` twice yields the same result as once, absent extra rules.
- **Explicit missing-element policy:** either errors or intentionally no-ops, never false success.
- **Stable array ordering:** editing a field never reorders lists silently.
- **Composability:** a sequence of pure actions yields consistent results when applied in order.

Property testing can generate random nested structures, IDs, and actions to uncover counterexamples. Yet test tools do not replace **data contracts**: if the system permits duplicate IDs, specify expected behavior when selecting by ID.

### Do Not Confuse Pure Tests with Persistence Tests

The tests above do not prove the backend handles version conflicts properly, saves atomically, or syncs data across devices. Those require integration or system tests against matching infrastructure configurations.

## 18. Common Mistakes and How to Spot Them

| Symptom | Potential Issue | Improvement |
|---|---|---|
| `state.projects[0].tasks[1].done = true` | Mutating shared data directly | Create new state or use library-managed drafts properly |
| Deep `map` ladders copied in many places | Duplicated lookup logic, hard to maintain | Name helpers by path or business operation |
| `map` misses target yet still returns "success" | Data bugs or conflicts get hidden | Return `Option`/`Result` with explicit policy |
| `Partial<Task>` opens every field | Callers can change IDs and invalid data | Restrict patches to allowed fields |
| Rebuilding root even when nothing changed | Unnecessary UI and memory work | Return prior reference when unchanged |
| Using `!` right after `find` | Assumes element exists without checking | Handle missing cases explicitly |
| Shallow copy then mutating shared child objects | Old input is modified indirectly | Rebuild every node along the modified path |
| Using array index as durable identifier | Reordering updates the wrong item | Use stable keys and enforce uniqueness |
| Deep-cloning entire state for one field | High cost, breaks all references | Structural sharing or suitable data structures |
| Trusting `Readonly` as full runtime protection | External data can still be mutated | Control ownership, validate, or freeze when needed |
| Assuming immutable state cannot lose updates | Two requests can write from stale snapshots | Revisions/transactions and conflict policies |

The goal is not applying one technique to every line of code. For small structures, a short spread can read more easily than a lens. For large tabular data, normalization reduces lookup effort. For critical business operations, clearly named functions with explicit error types usually beat an ultra-generic update API.

## 19. Practice Exercises

### Exercise 1 — Update One Field Without Mutating Input

Using the sample `Workspace`, write `renameProject(state, projectId, name)`. Requirements:

- Produce a new state only when the name actually changes.
- Do not mutate input data.
- Preserve references to other projects.
- Return a clear error if the project is not found.
- Do not alter `id` or `tasks`.

Test the case where the new project name matches the old one.

### Exercise 2 — Update Checklist via ID Path

Use `setChecklistChecked` to set `c-1` to `true` in task `t-2` of project `p-1`. Verify item `c-2` and project `p-2` stay unchanged. Try targeting `c-99` and explain why the outcome should be an error rather than a no-op state treated as success.

### Exercise 3 — Add Unique Labels

Write `addTaskLabel(state, projectId, taskId, label)` using `modifyTask`. Normalize labels with rules of your choice, return an error if blank, and **do not add duplicates** if the label already exists. Verify `labels` immutability and task reference preservation when called again with the same label.

### Exercise 4 — Protect Identity Keys

Try calling `modifyTask` with a callback returning `{ ...task, id: "t-other" }`. Predict the outcome. Why should ordinary update functions reject ID changes, while a dedicated **rename-identifier** operation may need its own policy for references pointing to the old ID?

### Exercise 5 — Lenses and the Three Laws

From `notificationsLens` and `emailEnabledLens`, compose `emailLens`. On the sample `config`, verify Get–Put, Put–Get, and Put–Put by **configuration values**, not just `===`. Try adding side logic in the setter that toggles `dailyDigest`; identify which law(s) break.

### Exercise 6 — Reducers and Update Ordering

Create an action sequence: rename task title, mark done, and mark checklist `c-2` checked. Use `applyActions` to compute the final state. Then swap the order of two actions **both modifying title** to different values, and explain why the outcome can change despite a pure reducer.

### Exercise 7 — Normalize or Keep Nested?

Suppose an application has 10,000 projects, each with many tasks. Staff frequently look up tasks by ID to change status; another screen displays all tasks of a project in order. Compare a nested model with a `projectsById`/`tasksById` model. State how to preserve order and handle deleting a task from both lookup maps and reference lists.

### Exercise 8 — Updates from Two Devices

Devices A and B both read revision `7`. A edits the title; B marks the task done. Describe what happens if both overwrite the entire Workspace. Design usage of `saveIfRevisionMatches` and propose a reload-or-reapply policy after conflict. Explain why **having two pure update functions** is not enough to prevent data loss.

### Exercise 9 — Identify Side-Effect Boundaries

Design an action "mark complete and send notification". Which part should be a pure data transformation? Which part requires I/O? If sending the notification fails after saving state, how will you handle retries without duplicate notifications or dropped work?

## 20. Workflow for Choosing an Appropriate Update Strategy

When modifying nested data, walk through these practical questions:

1. **Is the update target guaranteed to exist?** If not, choose explicitly between error, no-op, or creation.
2. **Are identifiers stable?** Prefer IDs over array indices whenever items can be inserted, deleted, or sorted.
3. **Does the operation have business invariants?** Restrict editable fields, validate inputs, and preserve unrelated fields.
4. **Which branches need rebuilding?** Rebuild only the modified path and share remaining branches.
5. **Is this update repeated in many places?** If so, extract a named helper or simple abstraction matching the contract.
6. **Does depth come from syntax or data shape?** If operations mostly look up by ID, consider normalization; if whole trees are needed, nesting may feel more natural.
7. **Is anything persisted externally?** Separate pure computations from I/O and manage revisions, transactions, conflicts, and retries.
8. **Have both values and immutability been tested?** Test missing paths, unchanged branches, no-ops, duplicate IDs, and actions touching the same field.

You do not have to start with lenses, generic reducers, or an immutability library. Start with **a clearly named function, a clear data type, and a sound update contract**; add abstractions only when repeated operations genuinely simplify the model.

## Key Takeaways

**Updating nested data in a functional style does not mean copying the entire object on every change.** We typically rebuild only the parts along the path to the modified field, while unchanged branches are **structurally shared**. This keeps old states meaningful, reduces unintended mutations, and supports reasoning with pure functions.

To keep the model understandable, **name operations after business concepts**, handle missing paths explicitly, protect identity keys and invariants, distinguish value equality from reference equality, and avoid over-abstracting. Lenses, traversals, reducers, copy-on-write, and data normalization are tools with trade-offs—not ends in themselves. Finally, always separate **computing new state in memory** from **persisting durable state**, because immutability alone does not solve concurrent conflicts, transactions, or real-world side effects.
