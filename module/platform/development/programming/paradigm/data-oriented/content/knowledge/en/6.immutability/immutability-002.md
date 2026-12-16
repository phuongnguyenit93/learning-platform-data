# Shallow Immutability and Deep Immutability in Nested Structures

## 1. Why Distinguish Between Them?

In **Data Oriented Programming (DOP)**, data is represented explicitly and processing operations take inputs and return verifiable outputs. A principle commonly used to reduce unpredictable mutable state is **immutability**: once a value is created, the data promised to be immutable will not be changed unexpectedly.

However, an object usually does not contain only numbers and strings. It can contain other objects, arrays, maps, or references to resources. Therefore, asking "is this object immutable?" is not enough. We need to ask: **does only the outer layer stay unchanged, or does all data reachable from it also stay unchanged?**

This lesson explains two levels:

- **Shallow immutability:** prevents direct modification of properties or elements at the outer layer, while referenced objects inside can still change.
- **Deep immutability:** extends the immutability commitment to nested values and objects reachable through references belonging to that structure.

After this lesson, you will be able to recognize aliasing, understand the limits of `readonly` and `Object.freeze()`, design read-only data types, choose an appropriate runtime freezing approach, and use copy-on-write or structural sharing to create new versions without mutating old data.

**Note:** immutability does not mean every piece of data in a system must be strictly immutable. It is a contract about write permissions. A high-performance processing region can still update in place if ownership, timing, and update scope are clearly defined.

## 2. What Is Shallow Immutability?

An object has properties that cannot be reassigned at the outer layer, while the values those properties reference can still change.

TypeScript example:

~~~typescript
type Lesson = {
  title: string;
  tags: string[];
};

type Course = {
  courseId: string;
  lesson: Lesson;
};

const course: Readonly<Course> = {
  courseId: "course-42",
  lesson: {
    title: "Data contracts",
    tags: ["data", "contract"],
  },
};

// Compile error: outer-layer property is readonly.
// course.courseId = "course-99";

// Still type-valid: the child object has not been made readonly.
course.lesson.title = "Advanced data contracts";
course.lesson.tags.push("typescript");
~~~

`Readonly<Course>` only makes the direct properties of `Course` read-only. The `lesson` field cannot be reassigned to another object through the `course` variable, but the object it points to can still be modified. This is **type-level shallow immutability**.

Similarly, `readonly` on an array only prevents modifying the array's structure through that reference:

~~~typescript
const tags: readonly string[] = ["data", "memory"];

// Compile error: cannot push through a readonly reference.
// tags.push("simd");
~~~

With an array of objects:

~~~typescript
type LessonView = {
  title: string;
};

const lessons: readonly LessonView[] = [
  { title: "Data" },
  { title: "Transforms" },
];

// Compile error: cannot replace an element through the array reference.
// lessons[0] = { title: "Other" };

// Still valid: the element is a mutable object.
lessons[0].title = "Data and contracts";
~~~

The array does not allow adding, deleting, or replacing elements through the `lessons` variable, but the object at index 0 is still mutable. This matters when a function accepts a read-only list: if the elements can still be modified, the function can still observe data changing from elsewhere.

## 3. Aliasing Is Why Shallow Immutability Is Not Enough

**Aliasing** occurs when multiple variables hold references to the same object. Even if one variable is declared read-only, another variable can still modify the object they both point to.

~~~typescript
type Profile = {
  displayName: string;
};

const sharedProfile: Profile = {
  displayName: "An",
};

const view: Readonly<{ profile: Profile }> = {
  profile: sharedProfile,
};

sharedProfile.displayName = "Bình";

// view.profile.displayName also observes "Bình".
console.log(view.profile.displayName);
~~~

No assignment was made through `view`, yet the data `view` observes still changed. That is why we must distinguish:

- **Disallowing writes through one reference:** only protects how a single variable or API is used.
- **Object not modified at runtime:** requires protecting the object itself and its related nested objects.
- **No external mutable aliases:** requires controlling ownership or creating appropriate copies, because another alias may still allow changes.

Deep immutability is useful when we need a stable data snapshot shared across multiple components. However, freezing an object tree alone does not automatically solve all issues regarding ownership and external resources.

## 4. Shallow Immutability at Runtime: Object.freeze()

In JavaScript, `Object.freeze()` locks the own-properties of an object: it prevents adding or removing properties, prevents changing values of data properties, and prevents changing property configurability. It returns the same object without creating a copy.

~~~typescript
const course = {
  title: "Data Oriented Programming",
  lesson: {
    title: "Immutability",
  },
};

Object.freeze(course);

// In strict mode, assigning to a frozen property typically throws TypeError;
// in non-strict mode, the assignment may be silently ignored.
// course.title = "Another title";

// The nested object has not been frozen.
course.lesson.title = "Deep immutability";

console.log(Object.isFrozen(course));        // true
console.log(Object.isFrozen(course.lesson)); // false
~~~

`Object.freeze(course)` is a **shallow freeze**. It does not automatically follow the `lesson` reference to freeze the child object.

For arrays, `Object.freeze(array)` prevents changing the positions and length of that array, but does not freeze the objects inside the array:

~~~typescript
const items = Object.freeze([
  { sku: "A-1", quantity: 2 },
  { sku: "B-2", quantity: 1 },
]);

// Cannot push or assign elements of a frozen array.
// items.push({ sku: "C-3", quantity: 1 });

// Element objects remain mutable.
items[0].quantity = 5;
~~~

`Object.freeze()` is a useful runtime measure for the outer layer, but it should not be confused with creating an independent copy. If another reference points to a child object, the child object can still be modified.

## 5. What Is Deep Immutability?

A data structure is considered **deeply immutable** when every mutable value within the scope of that structure is protected by contract: direct properties, child objects, array elements, and more deeply nested values. If the structure contains a reference to shared data, it must be clearly determined whether that reference falls within the committed scope or is merely a handle to an external resource.

~~~text
Shallow immutable

Course (outer layer protected)
  |-- courseId: string
  '-- lesson: mutable object
         |-- title: string
         '-- tags: mutable array
                |-- "data"
                '-- "memory"

Deep immutable (entire data tree protected)

Course
  |-- courseId: string
  '-- lesson
         |-- title: string
         '-- tags: readonly array
                |-- "data"
                '-- "memory"
~~~

This diagram illustrates a data tree. For an object graph with multiple references to the same node or with cycles, traversal must track visited objects to avoid infinite loops. In addition, a system needs to decide whether to also freeze objects shared from outside.

### Deep immutability is not just "recursively calling freeze"

Special data types have internal state:

| Type | Limitation of Object.freeze() | How to handle |
|---|---|---|
| Plain object | Freezes own-properties, but only at the layer it is called on | Recursively traverse child objects if needed |
| Array | Locks slots/elements at the array layer; objects inside may remain mutable | Traverse elements then freeze the array |
| Map | Object.freeze(map) does not prevent map.set() or map.delete() | Use a read-only wrapper, an API that does not expose a mutable Map, or a dedicated immutable structure |
| Set | Object.freeze(set) does not prevent set.add() or set.delete() | Use a truly read-only wrapper/collection |
| Date | Methods like setTime() can still alter internal values | Use numeric/string timestamps or a wrapper that does not expose mutators |
| TypedArray | Cannot rely on Object.freeze() for elements; some non-empty typed arrays throw errors when frozen | Use copies, clear ownership, or an appropriate read-only API |
| Class instance | Private fields and internal state are not fully protected solely by freezing properties | Design an immutable API or a dedicated adapter |

Therefore, you must define the **supported set of data types** before writing a general deep-freeze function. A function that only handles plain objects and arrays is useful for JSON-like data, but should not be advertised as a tool for freezing every JavaScript object.

## 6. readonly and DeepReadonly<T> in TypeScript

TypeScript can describe immutability at the type level. `Readonly<T>` is shallow; to represent nested data, a recursive mapped type can be used:

~~~typescript
type DeepReadonly<T> =
  T extends readonly (infer Item)[]
    ? readonly DeepReadonly<Item>[]
    : T extends object
      ? { readonly [Key in keyof T]: DeepReadonly<T[Key]> }
      : T;

type Course = {
  courseId: string;
  lesson: {
    title: string;
    tags: string[];
  };
};

type ImmutableCourse = DeepReadonly<Course>;
~~~

With `ImmutableCourse`, both `lesson.title` and mutating operations on `lesson.tags` are rejected by TypeScript:

~~~typescript
declare const course: ImmutableCourse;

// Compile errors.
// course.lesson.title = "New title";
// course.lesson.tags.push("simd");
// course.lesson.tags[0] = "memory";
~~~

`DeepReadonly<T>` is a **compile-time constraint**. It does not alter objects at runtime and does not prevent another mutable alias from modifying the data:

~~~typescript
const mutable = {
  profile: { displayName: "An" },
};

const readonlyView: DeepReadonly<typeof mutable> = mutable;

// Cannot modify through readonlyView according to type checking.
// readonlyView.profile.displayName = "Bình";

// The mutable alias can still modify the real object.
mutable.profile.displayName = "Bình";
console.log(readonlyView.profile.displayName); // "Bình"
~~~

**Important caveat:** the simple recursive mapped type above fits plain data structures consisting of primitives, objects, and arrays. It does not automatically define correct immutability semantics for `Map`, `Set`, `Date`, `Promise`, functions, class instances, or resources with internal state. For those types, dedicated types or an explicitly designed read-only API are needed.

Moreover, `readonly` in TypeScript primarily checks assignments through references of the corresponding type. Type assertions, `any`, unchecked JavaScript code, and runtime data can still bypass the constraint. Do not treat a type annotation as a security boundary against untrusted data.

## 7. Deep Freeze for Plain Data: An Example with Explicit Boundaries

If application data consists of plain objects and arrays, a recursive function can be written to freeze the entire structure. Cycles must be handled using a `WeakSet`, symbol keys must also be traversed, and getters must not be invoked during traversal.

~~~typescript
type DeepReadonly<T> =
  T extends readonly (infer Item)[]
    ? readonly DeepReadonly<Item>[]
    : T extends object
      ? { readonly [Key in keyof T]: DeepReadonly<T[Key]> }
      : T;

function deepFreezePlainData<T>(
  value: T,
  seen: WeakSet<object> = new WeakSet<object>()
): DeepReadonly<T> {
  if (typeof value === "function") {
    throw new TypeError("Functions do not belong in plain data");
  }
  if (value === null || typeof value !== "object") {
    return value as DeepReadonly<T>;
  }

  const object = value as object;
  if (seen.has(object)) return value as DeepReadonly<T>;

  const prototype = Object.getPrototypeOf(object);
  const isArray = Array.isArray(object);
  if (isArray) {
    if (prototype !== Array.prototype) {
      throw new TypeError("Array subclasses are not supported");
    }
  } else if (prototype !== Object.prototype && prototype !== null) {
    throw new TypeError("Only plain objects and arrays are supported");
  }

  seen.add(object);

  for (const key of Reflect.ownKeys(object)) {
    const descriptor = Object.getOwnPropertyDescriptor(object, key);
    if (!descriptor) continue;

    // Getters/setters can hide state or side effects.
    if (!("value" in descriptor)) {
      throw new TypeError("Accessor properties are not supported");
    }

    const child = descriptor.value;
    if (typeof child === "function") {
      throw new TypeError("Functions are not supported in data");
    }
    if (child !== null && typeof child === "object") {
      deepFreezePlainData(child, seen);
    }
  }

  return Object.freeze(object) as DeepReadonly<T>;
}
~~~

This function has intentional limitations:

- Supports only objects with prototype `Object.prototype` or `null`, and standard arrays.
- Rejects class instances, `Map`, `Set`, `Date`, typed arrays, functions, and accessor properties.
- Uses `WeakSet` to avoid infinite loops when the reference graph contains cycles.
- Traverses `Reflect.ownKeys()` so it includes symbol keys and non-enumerable properties.
- Does not invoke getters; accessors are rejected to prevent executing hidden behavior during inspection.

Usage example:

~~~typescript
const course = deepFreezePlainData({
  courseId: "course-42",
  lesson: {
    title: "Immutability",
    tags: ["data", "state"],
  },
});

console.log(Object.isFrozen(course)); // true
console.log(Object.isFrozen(course.lesson)); // true
console.log(Object.isFrozen(course.lesson.tags)); // true
~~~

This is an illustrative helper for trusted plain data within an application. It is not a sandbox against malicious `Proxy` objects, does not cover every runtime edge case, and should not be blindly applied to arbitrary objects. `Object.freeze()` may also throw an error if a property cannot be locked as requested, depending on the object and environment.

### Why not use structuredClone() instead of deep immutability?

`structuredClone(value)` creates a deep copy for many structured-cloneable data types, separating aliases between the original and the copy. However, **the copy is still mutable**. If immutability is desired, a type contract or an appropriate locking mechanism for that data type must still be added. `structuredClone()` also cannot clone every kind of value, such as functions, and does not replace ownership rules for external resources.

Similarly, `JSON.parse(JSON.stringify(value))` is not a general-purpose cloning solution: it loses or alters certain value types, does not handle cycles, can drop `undefined`/symbols, and does not preserve prototypes.

## 8. Creating New Versions with Copy-on-Write and Structural Sharing

If a structure is deeply immutable, how do we update a field? The common approach is **not to modify the old object**, but to create new objects along the branches that need to change.

~~~typescript
type CourseState = {
  courseId: string;
  title: string;
  settings: {
    language: string;
    visibility: "public" | "private";
  };
  lessons: {
    lessonId: string;
    title: string;
  }[];
};

const before: CourseState = {
  courseId: "course-42",
  title: "Data Oriented Programming",
  settings: {
    language: "vi",
    visibility: "public",
  },
  lessons: [
    { lessonId: "lesson-1", title: "Data" },
    { lessonId: "lesson-2", title: "Immutability" },
  ],
};

const after: CourseState = {
  ...before,
  lessons: before.lessons.map(lesson =>
    lesson.lessonId === "lesson-2"
      ? { ...lesson, title: "Deep Immutability" }
      : lesson
  ),
};
~~~

Result:

- `before` still retains the old title.
- `after` is a new outer object.
- The `lessons` array is a new array.
- The `lesson-2` element is replaced by a new object.
- `settings` and `lesson-1` are shared by reference because they did not change.

Sharing unchanged branches is called **structural sharing**. It is more economical than copying the entire data tree after every change. However, it is only safe when the shared branches are also treated as immutable; if another alias mutates `after.settings.language`, `before.settings.language` is affected as well.

**Copy-on-write** means only creating copies along the path to the element that needs modification. For deep trees or frequent updates, persistent data structure libraries can be used to reduce manual code and optimize storage structures.

### Shallow copying can leave mutable branches behind

~~~typescript
const next = { ...before };

// next and before still share the settings object and lessons array.
next.settings.visibility = "private";
next.lessons[0].title = "Modified";

console.log(before.settings.visibility); // "private"
console.log(before.lessons[0].title); // "Modified"
~~~

Object spread only copies one layer. To update safely, you must copy every branch along the path to the changed data and not modify shared branches.

## 9. Choosing the Right Level of Immutability for Each Scenario

| Scenario | Suitable level | Reason |
|---|---|---|
| Small configuration parameter, only need to prevent replacing outer fields | Shallow readonly/freeze | Sufficient when there are no mutable child objects or ownership is already clear |
| Multi-level nested API data snapshot shared among components | DeepReadonly and/or deep freeze for plain data | Prevents one component from silently altering another component's data |
| Large data, updating a few branches at a time | Copy-on-write/structural sharing | Preserves old versions and avoids copying everything |
| Internal lookup Map that needs to change over time | API encapsulation or read-only wrapper | Do not expect Object.freeze(map) to prevent set() |
| Buffer/TypedArray in high-performance loops | Ownership and in-place update rights | Continuous copying/freezing can increase allocations and hurt locality |
| Object managing sockets, files, or database connections | Clear resource interface and lifecycle | These are stateful resources, not plain data records |
| Events or messages emitted to multiple subscribers | Immutable snapshot or isolated copy | Prevents later subscribers from seeing data modified by earlier subscribers |

### Do not freeze the entire system by default

Deep immutability can increase initialization time, traversal cost, and the number of locked objects. For large structures or hot processing loops, continually making deep copies also increases memory and garbage collector pressure. Place immutability at boundaries where it brings value:

- Loaded configuration and schemas can be validated, normalized, and frozen as snapshots.
- Business data can flow through pure functions and be updated by producing new versions.
- Processing buffers can be owned by one component and updated in place within a controlled region.
- External resources are managed through intentional APIs rather than pretending to be immutable objects.

What matters is knowing **who has write permission, when writes are allowed, and which components share references**.

## 10. Common Misconceptions

| Claim | Reality |
|---|---|
| `const` makes an object immutable | `const` prevents reassigning the variable, not locking object properties |
| `Readonly<T>` makes all nested fields readonly | It is shallow readonly on the direct property layer |
| `Object.freeze()` automatically freezes the entire tree | It only freezes the object passed into it |
| `Object.freeze(new Map())` prevents modifying the Map | `set`, `delete`, and `clear` can still mutate the Map's contents |
| Deep cloning means deep immutability | Cloning separates references, but the copy can still be mutable |
| Deep immutability is always faster | It can increase copying, traversal, and allocation costs |
| No setters means an object is immutable | Other methods, aliases, or internal state can still mutate the data |
| Structural sharing is always safe | Shared branches must genuinely not be mutated through any alias |
| TypeScript alone is enough | Runtime, JSON, and non-TypeScript code still need validation |

## 11. Testing Immutability Contracts

A design claiming immutability should be tested at the type, runtime, and behavioral levels.

### 11.1. Verifying frozen structures

With a deep-freeze helper scoped to plain data, each branch can be verified:

~~~typescript
const snapshot = deepFreezePlainData({
  profile: { name: "An" },
  tags: ["data", "immutable"],
});

if (
  !Object.isFrozen(snapshot) ||
  !Object.isFrozen(snapshot.profile) ||
  !Object.isFrozen(snapshot.tags)
) {
  throw new Error("Snapshot is not fully frozen");
}
~~~

This check proves those specific objects are frozen; it does not prove every resource referenced outside the tree is immutable.

### 11.2. Verifying transform functions do not modify inputs

For a copy-on-write update:

~~~typescript
const oldTitle = before.lessons[1].title;
const oldSettings = before.settings;

const updated: CourseState = {
  ...before,
  lessons: before.lessons.map(item =>
    item.lessonId === "lesson-2"
      ? { ...item, title: "Deep Immutability" }
      : item
  ),
};

if (before.lessons[1].title !== oldTitle) {
  throw new Error("Input was modified");
}
if (updated.settings !== oldSettings) {
  throw new Error("Unchanged branch was not shared");
}
~~~

The second condition in the example only holds when we intentionally want structural sharing for the unchanged branch. A test should clearly express the contract: which branches must retain identity, which must be copies, and whether identity is an API commitment.

### 11.3. Cases to include in the test suite

- Modifying an outer-layer property through a readonly reference must be rejected by the compiler.
- Modifying a child object through a deep readonly type must be rejected by the compiler.
- Mutable aliases must not leak into regions promised to be immutable, or must be isolated via copies.
- Transform functions do not mutate input data.
- Cyclic structures do not cause recursive helpers to loop infinitely if the helper claims to support cycles.
- Unsupported types such as `Map`/`Set`/`Date` must be rejected or handled by dedicated adapters.
- Measure allocation/latency cost on representative data sizes before placing deep freeze on a hot path.

## 12. Process for Designing Immutable Nested Data

**Step 1 — Map out the reference structure.** List outer objects, child objects, arrays, and special resources. Find writable aliases.

**Step 2 — Define ownership.** Which component creates the data? Who is allowed to modify it? Is the object shared across modules, requests, or workers?

**Step 3 — Choose the immutability guarantee.** Do you only need shallow readonly, type-level deep readonly, runtime freeze, or copies to isolate aliases?

**Step 4 — Define the supported types.** If the data is JSON-like plain data, you can use validators and a scoped deep freeze. If there are `Map`/`Set`/`Date`/typed arrays or resources, design dedicated adapters/wrappers.

**Step 5 — Define update operations.** Use functions that return new values, copy-on-write, structural sharing, or an owned in-place update region.

**Step 6 — Test behavior and aliasing.** Verify that old inputs are not mutated, nested data is not altered outside the contract, and shared branches behave as intended.

**Step 7 — Measure costs.** Measure traversal/freeze time, allocations, GC, memory, and end-to-end latency. Optimize based on evidence.

## 13. Hands-on Exercises

### Exercise A — Identify shallow immutability

Given `Readonly<{ learner: { name: string }; scores: number[] }>` and a concrete object, list which assignments TypeScript rejects and which mutations remain accepted. Then convert it to deep readonly for plain data.

**Success criteria:** explain why `learner` cannot be reassigned while `learner.name` can still be modified in the shallow readonly type.

### Exercise B — Write a scoped deep freeze

Write a helper that only supports plain objects and arrays, uses a `WeakSet` to handle repeated/cyclic references, traverses symbol keys as well, and rejects accessors. Test it with nested objects, nested arrays, cyclic objects, `Date`, and `Map`.

**Success criteria:** freezes supported data, does not loop infinitely, and explicitly rejects unsupported types.

### Exercise C — Copy-on-write

Given a course state containing `settings`, `lessons`, and `progress`, write a function that changes one lesson's title. Only create copies along the path to that lesson; keep the old object intact and share unchanged branches. Check both contents and identity.

**Success criteria:** no assignments into the input object; clear understanding of which branches are new and which are shared.

### Exercise D — Choose an immutability boundary

A data processor receives one million records, modifies the `status` field for a small subset, and then writes them out in batches. Compare deep cloning everything, deep freezing then creating a new copy, and updating in place inside an exclusive-ownership region. State the metrics and risks for each approach.

**Success criteria:** make a choice grounded in data-sharing requirements, correctness, and performance measurements rather than slogans.

## 14. Self-Assessment Checklist

- [ ] Can distinguish between `const`, `Readonly<T>`, `Object.freeze()`, and deep immutability.
- [ ] Can identify child objects, array elements, and aliases that can mutate data.
- [ ] Contracts clearly state which scope of data is guaranteed immutable.
- [ ] Runtime data is validated before entering an immutable structure.
- [ ] `DeepReadonly<T>` is used only for data types that its definition actually supports.
- [ ] Deep freeze helpers document their limits for `Map`, `Set`, `Date`, typed arrays, classes, and accessors.
- [ ] Copy-on-write creates copies along the path to changed data and does not mutate old branches.
- [ ] Structural sharing is used only with branches contracted not to be mutated.
- [ ] Ownership and in-place update permissions are clearly defined when performance requires it.
- [ ] Runtime, allocation, and GC costs have been measured if applied to large datasets.

## Conclusion

**Shallow immutability** protects the outer layer of a structure, while **deep immutability** extends the commitment to nested data. `Readonly<T>` and `Object.freeze()` protect shallowly by default; `DeepReadonly` in TypeScript only applies at compile time; runtime deep freeze requires scoped traversal and must handle types with internal state separately.

To design safely, control aliases and ownership first, pick the right level of immutability, and then update with copy-on-write or structural sharing where appropriate. For large, performance-sensitive processing regions, updating in place can still be a good choice if ownership and write boundaries are clearly defined. The goal is data whose state and mutation permissions are easy to understand, testable, and cost-effective for the workload.
