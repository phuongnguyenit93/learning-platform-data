# Component Identity, Stable Keys, and State Preservation

## 1. Why Does a Declarative UI Need Stable Identity?

In declarative UIs, an application describes the UI tree to display based on current data and state. When data changes, the framework computes a new tree and compares it with the previous one to update the actual interface.

Consider a task list example:

~~~jsx
function TaskList({ tasks }) {
  return (
    <ul>
      {tasks.map(task => (
        <TaskRow task={task} />
      ))}
    </ul>
  );
}
~~~

If the list merely appends a row at the end, the framework can easily recognize that most existing rows remain. However, when users sort, filter, insert, or delete in the middle of the list, the framework must determine which row in the new tree corresponds to which row in the old tree.

If matched incorrectly, state bound to one component can shift onto different data. For instance, a user is typing a note for task A; after sorting the list, the input retains the typed text but appears under task B's row. The UI may look valid while its internal state is attached to the wrong object.

Component identity and stable keys allow the framework to recognize a UI element across multiple renders. They form the basis for preserving state, focus, typed input, animations, and resources tied to a component's lifecycle.

## 2. Distinguishing Data Identity, Component Identity, and Visual Position

Three concepts are often confused:

- **Data identity:** which business object is being represented, such as a task with ID T-42.
- **Component identity:** which UI instance owns state, effects, focus, or lifecycle.
- **Visual position:** which slot an element occupies in a list or which branch of the UI tree it sits in.

Position can change without data identity changing. Task T-42 might move from the second row to the top row after sorting. If the framework uses position as the sole identifier, state risks binding to the old row at that slot rather than task T-42.

A good key usually comes from stable data identity. It tells the framework that a UI element represents the same object across renders, even if ordering or displayed fields change.

Not every component requires an explicitly assigned key. A single component at a fixed position in the tree can be identified by its parent structure, slot, and component type. Keys become especially critical in collections of elements whose order or membership can change.

## 3. How Do Frameworks Reconcile UI Trees?

A high-level model:

~~~text
State + Data
    |
    v
Render new UI tree
    |
    v
Compare old and new trees
    |
    +--> Keep components with the same identity
    |
    +--> Update props of kept components
    |
    +--> Move or reorder elements
    |
    +--> Create new components
    |
    +--> Remove components that no longer exist
    |
    v
Commit changes to the real UI
~~~

This is a conceptual model; exact algorithms differ across React, Vue, Flutter, SwiftUI, Jetpack Compose, and other frameworks. What they share is needing a rule to determine whether a new element continues to represent the same UI entity.

When the framework recognizes the same component, it can preserve state and update input data. When it recognizes that a component has disappeared or its identity changed, it can tear down the old instance, release resources, and create a new instance.

## 4. Identity in React: Component Type, Position, and Key

In React, state is tied to a component's position in the render tree. Element type and key participate in defining that logical position. Among sibling elements in a list, `key` lets React pair new elements with old ones accurately.

Example:

~~~jsx
function TaskList({ tasks }) {
  return (
    <ul>
      {tasks.map(task => (
        <TaskRow key={task.id} task={task} />
      ))}
    </ul>
  );
}
~~~

If task T-42 remains in the list with key T-42, React can preserve the corresponding `TaskRow` instance when the task moves. Its `task` prop updates with the new data while the component's local state is preserved.

Three important rules apply:

1. **Same element type:** a `TaskRow` component is matched against a `TaskRow` component at the same logical position. If the component type changes, React generally unmounts the old subtree and creates a new one.
2. **Same key among siblings:** a stable key lets React recognize which elements persist even when their order changes.
3. **Same parent context:** keys are not global IDs. Moving a component to a different parent usually creates a distinct identity position; state does not automatically follow the key across two parents.

Do not think of `key` as a data attribute attached to the DOM. A key is metadata for React's reconciliation process.

## 5. Why Using Array Index as Key Easily Causes Bugs

An unstable example:

~~~jsx
function TaskList({ tasks }) {
  return (
    <ul>
      {tasks.map((task, index) => (
        <TaskRow key={index} task={task} />
      ))}
    </ul>
  );
}
~~~

Suppose the initial list is:

| Position | Key | Task |
| ---: | ---: | --- |
| 0 | 0 | T-10 |
| 1 | 1 | T-20 |
| 2 | 2 | T-30 |

The user expands row T-20 and types a local note. Then T-10 is deleted. The new list is:

| Position | Key | Task |
| ---: | ---: | --- |
| 0 | 0 | T-20 |
| 1 | 1 | T-30 |

React sees key `0` still present and may keep the previous instance at position 0. However, that instance previously represented T-10 and now receives T-20's props. Local state that belonged to T-10 can appear on T-20. Similarly, T-20's state can shift onto T-30.

Indices are safe only when position is the true identity and the list cannot have elements inserted, removed, filtered, or reordered in ways that shift positions. For instance, a fixed list with immutable order and no add/remove operations can use indices, though stable IDs remain easier to maintain.

## 6. Using Stable Business IDs

If each record has a stable ID, use that ID as the key:

~~~jsx
function TaskList({ tasks }) {
  return (
    <ul>
      {tasks.map(task => (
        <TaskRow key={task.id} task={task} />
      ))}
    </ul>
  );
}
~~~

When the list is sorted, filtered, or receives new items, the key stays tied to the same task. The framework recognizes the moved element instead of confusing it with another item at the old slot.

A stable key should have these properties:

- Unique within the rendered sibling set.
- Unchanged across renders of the same object.
- Independent of the array's current order.
- Not randomly regenerated on every render.
- Unchanged merely because a display attribute such as name or status is edited.

If an ID is unique only within a single tenant or data source, add an appropriate namespace. For instance, if two sources both have record ID 17, the key can combine source and record ID.

## 7. Keys Must Be Unique Among Siblings, Not Application-Wide

In React, two elements sharing the same key within the same sibling list trigger a warning and make reconciliation ambiguous. However, the same key can be used in two independent lists under different parents.

Example:

~~~jsx
<section>
  <ActiveTasks>
    {activeTasks.map(task => (
      <TaskRow key={task.id} task={task} />
    ))}
  </ActiveTasks>

  <ArchivedTasks>
    {archivedTasks.map(task => (
      <TaskRow key={task.id} task={task} />
    ))}
  </ArchivedTasks>
</section>
~~~

Each list has its own sibling scope. If a task can appear in both lists simultaneously, the two rows still maintain two separate instances because they sit under different parents.

If items from multiple sources are rendered in the same array, keys must distinguish records across sources. A composite key can be created:

~~~jsx
<Row
  key={record.source + ":" + record.id}
  record={record}
/>
~~~

Composite keys must avoid collisions if the delimiter character can appear in the data. For complex IDs, use an explicit encoding or namespace scheme rather than ad-hoc string concatenation.

## 8. Key Is Not a Prop: Pass ID Separately If Needed by the Component

In React, `key` is a special element attribute and is not passed through as an ordinary component prop. If `TaskRow` needs the ID to call an API or update external state, pass it separately:

~~~jsx
{tasks.map(task => (
  <TaskRow
    key={task.id}
    taskId={task.id}
    task={task}
  />
))}
~~~

The component receives `taskId` as a normal prop. Do not try reading `props.key` to obtain the ID; that value is not provided as a standard prop.

Separating `key` from the ID prop clarifies two responsibilities:

- `key` serves reconciliation.
- `taskId` serves business logic.

Both values may derive from the same data ID, yet their roles must not be conflated.

## 9. Same Key with Different Component Type Still Resets State

Keys are not the only factor governing identity. Component type matters as well.

~~~jsx
function Screen({ mode, record }) {
  if (mode === "edit") {
    return <Editor key={record.id} record={record} />;
  }

  return <Preview key={record.id} record={record} />;
}
~~~

When `mode` switches from `edit` to `preview`, the component type changes from `Editor` to `Preview`. Even though the key holds the same value, React does not treat two different component types as the same state instance. The old tree is replaced by the new tree.

This usually aligns with intent: editing state inside `Editor` should not automatically become `Preview` state. When designing interfaces, decide which components should preserve state across mode switches and which should reinitialize.

## 10. Changing Keys Intentionally to Reset State

Changing a key instructs React to create a fresh instance. This is a useful technique when a component needs completely fresh state for a different object.

~~~jsx
function DocumentScreen({ document }) {
  return (
    <DocumentEditor
      key={document.id}
      document={document}
    />
  );
}
~~~

When `document.id` changes, `DocumentEditor` is treated as a new instance. Local state such as draft content, open panels, or validation errors resets for the new component.

This is cleaner than writing multiple effects to manually clear each piece of state when the ID changes. However, if the user needs drafts preserved while switching back and forth between documents, store draft state outside the component, indexed by document ID.

### Avoid Generating a New Key on Every Render

Avoid:

~~~jsx
<DocumentEditor
  key={Math.random()}
  document={document}
/>
~~~

Every render generates a new key, forcing React to unmount the old component and create a new one. State resets, effects clean up and re-run, inputs can lose focus, and initialization work repeats.

Likewise, do not use the current timestamp or a UUID generated directly inside a render expression as a key for an element representing the same ongoing object.

## 11. Stable Keys Do Not Guarantee State Always Persists

A stable key helps the framework recognize the same element as long as it remains in the render tree at a compatible structural position. It is not durable state storage.

If a row is filtered out of the tree, the component may unmount. When it reappears later with the same key, the framework typically creates a fresh instance and local state is gone.

Example:

~~~jsx
const visibleTasks = tasks.filter(task => task.visible);

return visibleTasks.map(task => (
  <TaskRow key={task.id} task={task} />
));
~~~

When `task.visible` becomes `false`, `TaskRow` is removed from the tree. When it turns `true` again, the component is recreated. The key remained stable, yet it cannot preserve state across periods when the component did not exist.

If state must survive filtering, tab switching, or leaving a screen, lift that state to a persistent parent, a store, or a cache indexed by business ID.

## 12. Local State vs. Data-Bound State

Not all state belongs inside a component:

| State type | Example | Appropriate storage |
| --- | --- | --- |
| Ephemeral instance state | Open tooltip, running animation | Local component state |
| Per-record state | Draft, completion toggle, task note | Store or parent map keyed by task ID if it must survive unmounting |
| Screen-shared state | Filters, workspace selection | Common parent, URL, or app-level store |
| Server-sourced state | Task content, permissions, version | Server/data cache with sync mechanism |
| Recoverable state | Drafts across refresh or browser close | Persistent storage or backend per policy |

Stable keys solve binding local state to a currently mounted instance. They do not replace storage strategies for state that must outlive a component's lifecycle.

## 13. Example of State Bugs When Reordering a List

A row may contain local state:

~~~jsx
function TaskRow({ task }) {
  const [note, setNote] = React.useState("");
  const [expanded, setExpanded] = React.useState(false);

  return (
    <li>
      <button onClick={() => setExpanded(value => !value)}>
        {task.title}
      </button>
      {expanded && (
        <input
          value={note}
          onChange={event => setNote(event.target.value)}
          placeholder="Personal note"
        />
      )}
    </li>
  );
}
~~~

If the list uses index as key and sorts by title, `note` and `expanded` may stay tied to position. If the list uses `task.id` as key, state stays attached to the right task as items move within the same list.

~~~jsx
function TaskList({ tasks }) {
  return (
    <ul>
      {tasks.map(task => (
        <TaskRow key={task.id} task={task} />
      ))}
    </ul>
  );
}
~~~

If `note` is user data that must be saved long-term, still store it by task ID in the model or store. Local state suits transient interactions; business data needs a clear lifecycle and persistence mechanism.

## 14. Controlled Inputs and Uncontrolled Inputs

Controlled inputs obtain their value from external state or a model:

~~~jsx
function TaskTitle({ task, onChange }) {
  return (
    <input
      value={task.title}
      onChange={event => onChange(task.id, event.target.value)}
    />
  );
}
~~~

The displayed value is determined by the task's data. When reordered with a bad key, the input might still show the right title if the parent passes the right `value`, yet focus, text selection, child component state, or other local data can still attach to the wrong row.

Uncontrolled inputs retain their value primarily inside the DOM:

~~~jsx
function TaskNote() {
  return <input defaultValue="" placeholder="Note" />;
}
~~~

If React reuses that DOM node for a different task due to an unstable key, user-entered text can remain in that node and appear under the new data row.

Controlled inputs keep the model as the source of the displayed value; stable keys are still needed to maintain proper component and DOM identity. These two techniques address related but distinct problems.

## 15. Asynchronous Data and Optimistic UI

UIs often create an element before the server assigns an official ID. For example, a user adds a new task and the app renders the row immediately while the request is in flight.

One strategy is generating a stable client ID:

~~~jsx
const newTask = {
  clientKey: crypto.randomUUID(),
  id: null,
  title: "New task",
  saving: true
};
~~~

Rendering uses `clientKey` as the key:

~~~jsx
{tasks.map(task => (
  <TaskRow
    key={task.clientKey}
    task={task}
  />
))}
~~~

When the server returns the ID, update the business property while keeping `clientKey` throughout the UI lifecycle:

~~~jsx
const savedTask = {
  ...task,
  id: response.id,
  saving: false
};
~~~

Switching the key from a temporary `clientKey` to the server ID as soon as the request finishes can remount the component and wipe transient state such as focus or active typing. Keeping a stable UI identity prevents server confirmation from disrupting ongoing interaction.

In some applications, a server ID (or client-generated UUID accepted by the server) is available from creation. In that case, use it as the key from the start. What matters is that the key does not change across renders of the same row.

### Request Failure Case

If creating the task fails, the UI can either keep the row in an error state so the user can edit and retry, or remove the optimistic row. If kept, `clientKey` continues identifying the right row. If removed, the component unmounts and local state is lost; any draft worth preserving should be saved in parent/store state before removal.

## 16. Nested Lists Need Keys at Every Level

Example grouping tasks by project:

~~~jsx
function ProjectList({ projects }) {
  return projects.map(project => (
    <section key={project.id}>
      <h2>{project.name}</h2>
      {project.tasks.map(task => (
        <TaskRow key={task.id} task={task} />
      ))}
    </section>
  ));
}
~~~

Each project needs a key within the sibling project list. Each task needs a key within that project's task list. A task's key does not substitute for the project's key.

If you want a fragment wrapping multiple elements for a single project, use a keyed `Fragment`:

~~~jsx
import { Fragment } from "react";

function ProjectList({ projects }) {
  return projects.map(project => (
    <Fragment key={project.id}>
      <h2>{project.name}</h2>
      <ProjectSummary project={project} />
    </Fragment>
  ));
}
~~~

Shorthand fragment syntax (`<>...</>`) cannot accept keys. Key scope always applies to the direct sibling list, never the entire application tree.

## 17. Sorting, Filtering, Pagination, and Tabs

An item may pass through multiple display modes:

- Sorting by name or date.
- Filtering by status.
- Switching pages.
- Switching tabs.
- Switching from list view to grid view.

If elements remain in the same sibling set and only change order, stable keys let the framework recognize them. However, if switching tabs unmounts the component, local state can be lost even with identical keys.

With pagination, only records for the current page may be rendered. When the user navigates away, rows on the old page can unmount. If drafts must survive page switches, store drafts by ID at a higher layer.

When switching between list and grid modes, if the two modes render different component types, the framework may create new instances. To preserve shared state, hold it in a parent or store and pass it to both views.

## 18. Virtualization and Element Identity

Large lists often use virtualization: rendering only rows inside the visible viewport plus a buffer. During scrolling, rendered components may be recycled for different data or removed from the tree.

In this setup, row-local state should not be the sole storage for information that must stay attached to a record long-term. Selected checkboxes, drafts, or expanded states should be stored in a structure keyed by item ID if they must persist when a row scrolls out of the viewport.

Some virtualization libraries accept a callback returning an item key. Provide the stable data ID rather than the index whenever the list can reorder or change membership.

Virtualization optimizes node counts and render cost, yet it alters row mount/unmount lifecycles. State design must account for a row temporarily disappearing from the UI tree.

## 19. Keys in Other Frameworks

The concept of stable keys is not unique to React. Syntax and identity mechanics vary, yet the shared goal is helping the framework track elements as lists change.

### Vue

In Vue, `key` is used with `v-for`:

~~~vue
<TaskRow
  v-for="task in tasks"
  :key="task.id"
  :task="task"
/>
~~~

Keys help Vue track node and component identity when reordering lists. Without keys, Vue may use an in-place patch strategy based on position, which works for simple lists but is unsafe for stateful components or DOM state.

### Svelte

Svelte supports keyed `each` blocks:

~~~svelte
{#each tasks as task (task.id)}
  <TaskRow {task} />
{/each}
~~~

The expression in parentheses is each item's key. When items move, the runtime preserves the matching block instead of updating strictly by index.

### Flutter

Flutter uses `Key` to match `Element`s to `Widget`s in the tree. `ValueKey` is typically suitable when you have a data ID:

~~~dart
ListView(
  children: tasks.map((task) {
    return TaskTile(
      key: ValueKey(task.id),
      task: task,
    );
  }).toList(),
)
~~~

`ObjectKey` uses object identity; `ValueKey` uses value equality. `UniqueKey` generates a fresh key and is therefore unsuitable for preserving identity across builds when the object remains the same task. `GlobalKey` has special scope and purposes, such as accessing state or reparenting a subtree when needed; do not use `GlobalKey` for every list row.

### Jetpack Compose

In Compose, `LazyColumn` accepts a `key` per item:

~~~kotlin
LazyColumn {
    items(
        items = tasks,
        key = { task -> task.id }
    ) { task ->
        TaskRow(task = task)
    }
}
~~~

Keys allow Compose to preserve item identity when the list changes. Without an appropriate key, certain states can bind to position rather than the business item.

### SwiftUI

In SwiftUI, `ForEach` commonly uses `Identifiable` or a stable `id` property:

~~~swift
ForEach(tasks) { task in
    TaskRow(task: task)
}
~~~

If data does not conform to `Identifiable`, an explicit `id` key path can be specified. The ID must remain stable throughout the lifetime the application expects the framework to treat it as the same element.

## 20. `useId` Is Not a Tool for Generating List Keys

In React, `useId` generates IDs linking UI elements, commonly for accessibility attributes like `htmlFor` and `aria-describedby`. Do not use `useId` to generate keys for items in a list.

List keys must come from data identity. `useId` is designed for UI-tree IDs and maintaining consistency between server rendering and client hydration under React's rules; it does not replace record IDs.

Example:

~~~jsx
function SearchField() {
  const inputId = React.useId();

  return (
    <>
      <label htmlFor={inputId}>Search</label>
      <input id={inputId} />
    </>
  );
}
~~~

In a list, still use:

~~~jsx
{tasks.map(task => (
  <TaskRow key={task.id} task={task} />
))}
~~~

## 21. Server Rendering and Hydration

With server-side rendering, the server produces initial HTML and the client hydrates it to attach interactive logic. If server and client produce different trees, the framework may report hydration mismatches or unexpectedly repair the DOM.

List identity and structure must remain consistent across both sides:

- Same data and same input order at render time.
- Keys derived from stable data, not random values or current time.
- No independently generated random IDs on server and client if those IDs affect structure or element linkage.
- No relying on browser-only state to alter the initial tree prior to hydration.

Keys do not necessarily appear in HTML, yet they affect how the framework reconciles the tree. Differing data between server and client can still trigger mismatches even when keys are generated stably.

## 22. Keys, Focus, Selection, and Animation

Identity does not only govern developer-created state. DOM nodes hold browser-managed state:

- Which input element currently has focus.
- Cursor position inside a text field.
- Text selection range.
- Open state of certain native elements.
- Running animations or transitions.

If a component remounts due to a key change, the old DOM node can be removed and a new node created. Focus or selection may be lost. When the framework recognizes the element and moves it, some DOM states can be preserved.

List animations also rely on stable identity. Animation frameworks need to know which items just entered, exited, or moved in order to run transitions accurately. Random keys make every item appear deleted and recreated on each render.

## 23. Component Types Must Also Be Stable

Another identity bug happens when defining a component function inside another component:

~~~jsx
function Parent({ value }) {
  function Editor() {
    const [draft, setDraft] = React.useState("");
    return <input value={draft} onChange={e => setDraft(e.target.value)} />;
  }

  return <Editor />;
}
~~~

Every time `Parent` renders, a new `Editor` function is created with a distinct function identity. React may treat it as a brand-new component type, unmount the old instance, and create a new one. `draft` resets even though no key changed.

Define the component at module scope instead:

~~~jsx
function Editor() {
  const [draft, setDraft] = React.useState("");
  return <input value={draft} onChange={e => setDraft(e.target.value)} />;
}

function Parent() {
  return <Editor />;
}
~~~

A stable component type lets React preserve identity across renders. Intentional component factories or higher-order components must be designed so they do not create new types on every render.

## 24. Changing Keys Can Be a Lifecycle Design Tool

Sometimes remounting is the desired behavior:

- Switching to a completely different record and needing to clear an old draft.
- Starting a fresh editing session.
- Resetting wizard state when starting a new workflow.
- Reinitializing a UI region whose state is invalid after a context switch.

Example:

~~~jsx
function ProfilePage({ user }) {
  return <ProfileEditor key={user.id} user={user} />;
}
~~~

When `user.id` changes, the editor reinitializes. Ensure unsaved changes are already saved or the user has confirmed discarding them before resetting. Otherwise, changing keys can cause input loss.

If only part of the state should reset, manage that slice separately and update it intentionally rather than remounting the entire component.

## 25. Testing Identity and State Preservation

A test asserting only that a list renders in the right order is not enough. You must verify that state continues to belong to the right item.

Recommended test cases:

1. Insert items at the start, middle, and end.
2. Delete items from the start, middle, and end.
3. Sort ascending and descending.
4. Filter and clear the filter.
5. Switch pages or tabs.
6. Move items between groups.
7. Replace an object with a new object sharing the same ID.
8. Change ID or component type and verify state resets at the right moment.
9. Create an optimistic item and then receive the server ID.
10. Verify focus, text selection, drafts, and expanded state after reordering.

Behavioral test example:

- Expand task T-20.
- Enter the note "call customer".
- Sort the list by name.
- Verify the note still belongs to task T-20.
- Delete T-20 and verify its local state does not appear on another task.

Assert using specific data IDs rather than relying only on row positions. When possible, run randomized ordering tests to catch order-dependent bugs.

## 26. Property-Based Testing for Lists

List operations can be modeled as a sequence of transformations:

~~~text
Initial items
  -> insert(id)
  -> remove(id)
  -> reorder(permutation)
  -> filter(predicate)
  -> replace object with same id
  -> render
~~~

Properties to uphold:

- Each visible data ID has a single unique key within its list scope.
- An item surviving with the same ID and component type in the same list must keep its identity per the framework's contract.
- Item state must never migrate to another ID after reordering.
- Once an item unmounts, local state must not be assumed to survive automatically afterward.
- When a key changes intentionally, state resets as designed.

Property-based tests can generate lists and permutations, then assert displayed state by ID. This catches edge cases that a few fixed examples might miss.

## 27. Common Anti-Patterns

| Anti-pattern | Consequence | Alternative |
| --- | --- | --- |
| Using index in lists with reorder/insert/delete | State may attach to wrong item | Use stable ID |
| Using random values or timestamps in render | Remounts on every render | Use durable keys from data |
| Using display name as key | Renaming resets identity; names can collide | Use immutable ID |
| Using duplicate keys in the same list | Ambiguous reconciliation | Ensure uniqueness in sibling set |
| Treating key as a component prop | Component does not receive `key` as a prop | Pass ID separately |
| Using global keys for all nesting levels | Misunderstands sibling scoping | Place keys at each direct list level |
| Assuming stable keys preserve state after unmount | State is lost when item leaves the tree | Store state externally by ID |
| Using `useId` as a data key | Mixes UI linkage ID with record identity | Use business ID |
| Defining component types inside render | Type identity changes and causes remounts | Define stable components outside |
| Changing keys to force updating everything | Loses focus, drafts, and state unnecessarily | Update props/state intentionally |

## 28. Checklist for Choosing List Keys

When designing a declarative list, follow these steps:

1. Identify the data entity each element represents.
2. Identify which ID stays stable across fetches, sorts, filters, and updates.
3. Check whether that ID is unique within the sibling set.
4. If the ID is unique only per source or tenant, build a namespace or composite key.
5. If an item lacks a server ID yet, generate a stable client key and keep it after server confirmation.
6. Apply keys at the exact list level, including nested lists and fragments.
7. Never regenerate keys inside render or use mutable display attributes.
8. Identify which state must survive unmounting and store it at the right layer.
9. Decide which cases intentionally change keys to reset state.
10. Test inserts, deletes, reorders, filters, pagination, optimistic updates, and focus.

## 29. Complete Example: Sortable and Editable Task List

The following example stores drafts by task ID in the parent so drafts survive when rows are temporarily filtered out of the list. Keys let React preserve `TaskRow` identity when items change positions in the tree:

~~~jsx
function TaskRow({ task, draft, onDraftChange }) {
  return (
    <li>
      <strong>{task.title}</strong>
      <input
        value={draft}
        onChange={event => onDraftChange(task.id, event.target.value)}
        aria-label={"Note for " + task.title}
      />
    </li>
  );
}

function TaskList({ tasks }) {
  const [drafts, setDrafts] = React.useState({});
  const [query, setQuery] = React.useState("");
  const [sortByTitle, setSortByTitle] = React.useState(false);

  const visibleTasks = React.useMemo(() => {
    const filtered = tasks.filter(task =>
      task.title.toLowerCase().includes(query.toLowerCase())
    );

    return sortByTitle
      ? [...filtered].sort((a, b) => a.title.localeCompare(b.title))
      : filtered;
  }, [tasks, query, sortByTitle]);

  function updateDraft(taskId, value) {
    setDrafts(current => ({
      ...current,
      [taskId]: value
    }));
  }

  return (
    <>
      <input
        value={query}
        onChange={event => setQuery(event.target.value)}
        placeholder="Filter tasks"
      />
      <button onClick={() => setSortByTitle(value => !value)}>
        Toggle order
      </button>
      <ul>
        {visibleTasks.map(task => (
          <TaskRow
            key={task.id}
            task={task}
            draft={drafts[task.id] ?? ""}
            onDraftChange={updateDraft}
          />
        ))}
      </ul>
    </>
  );
}
~~~

In this example:

- `task.id` is the stable data identity and serves as `TaskRow`'s key.
- Sorting changes order without changing IDs.
- `draft` is stored in the parent by task ID, so it survives when a task is temporarily filtered out of the tree.
- The input is controlled, reading its value from the `drafts` map.
- When a task is deleted from the source data, you need a policy to clear its corresponding draft or retain it for undo depending on business rules.

This is an illustrative example. Larger applications may use a reducer, form store, or dedicated cache instead of simple object state.

## 30. Code Review Checklist

When reviewing a component with lists, ask:

- Does every item have a key?
- Is the key stable across renders?
- Is the key unique within its sibling group?
- Is an index being used in a list that can change?
- Does the key depend on a name or editable attribute?
- Is a random value or timestamp generated as a key inside render?
- Are component types defined stably?
- Which state belongs to the item and which belongs to the slot/screen?
- Can filtered, paginated, or virtualized items unmount?
- Is state that must survive unmounting stored externally?
- Could changing a key unintentionally wipe drafts or focus?
- Are reorder, insert, delete, and optimistic update tested?

## Conclusion

Component identity determines which UI elements persist across renders. In dynamic lists, stable keys allow the framework to pair new elements with old ones correctly when data is inserted, deleted, filtered, or reordered. Immutable business IDs are typically the right key source; indices, random values, timestamps, or mutable display fields can misbind state or trigger unintended resets.

Keys only assist recognition within the render structure managed by the framework. They do not preserve state after a component unmounts, do not replace stores for long-lived data, and do not resolve changes in component type. Combining stable keys, stable component types, ID-indexed state storage, and tests for real list operations enables declarative UIs to keep interactions faithfully tied to the object the user is working on.
