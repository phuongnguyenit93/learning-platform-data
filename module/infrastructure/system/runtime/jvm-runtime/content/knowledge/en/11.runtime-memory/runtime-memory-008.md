# Distinguishing the Location of a Reference Variable from the Location of an Object

In Java, a variable of a reference type such as `User user` does not hold the entire `User` object. The variable holds a **reference value** used to access the object. The object and the variable holding a reference to it are two separate concepts, can reside in different storage areas, and have different lifecycles.

This distinction explains why two variables can point to the same object, why reassigning a parameter does not change the caller's variable, why an object can remain alive after a local variable leaves scope, and why the GC can reclaim an object when no reference paths from GC roots remain.

In the JVM runtime model, objects and arrays are allocated on the thread-shared heap; each thread has a private Java stack with frames holding a local variable array and operand stack. However, do not treat these logical descriptions as a fixed physical address map: the JIT may keep values in registers, eliminate object allocations, or optimize representations while preserving Java semantics.

## 1. A Reference Variable and an Object Are Two Different Things

Consider the code snippet:

~~~java
User user = new User("An");
~~~

Two things happen:

1. `new User("An")` creates a `User` object and initializes its state.
2. The reference value to that object is assigned to the variable `user`.

The variable `user` is not the object itself. It only holds the value allowing the program to access the object. If you assign that reference value to another variable, both variables can access the same object:

~~~java
User first = new User("An");
User second = first;

second.rename("Binh");
System.out.println(first.name()); // Binh
~~~

The assignment `second = first` copies the reference value. It neither creates a second object nor copies the object's fields. Both variables refer to the exact same instance.

~~~mermaid
flowchart LR
    A["Variable first"] --> O["One User object<br/>name = Binh"]
    B["Variable second"] --> O
~~~

This is a conceptual model. Arrows depict reference relationships, not memory addresses that a Java program can read directly.

## 2. Logical Locations of Variables and Objects in the JVM

The JVM defines runtime data areas with distinct roles:

- **Java Virtual Machine Stack:** each thread has its own stack. Each method invocation creates a logical frame.
- **Frame:** holds the local variable array, operand stack, and data supporting runtime linking.
- **Heap:** shared runtime data area where objects and arrays are allocated under the JVM model.
- **Method area:** logical area holding per-class data such as class structures, runtime constant pools, and field/method data. Physical layout depends on the JVM.

For example:

~~~java
class User {
    String name;
}

static void greet() {
    User user = new User();
    user.name = "An";
}
~~~

In the simplified model:

| Component | Typical logical location |
|---|---|
| Local variable `user` | Slot in the local variable array of the `greet` frame |
| `User` object | Heap |
| Field `name` | Inside the `User` object on the heap |
| `String` object `"An"` | `String` object; literals may be interned and shared |
| Reference from field `name` | Inside the `User` object, pointing to the `String` object |

~~~mermaid
flowchart TB
    subgraph T["Current thread's Java stack"]
      F["Frame greet()"]
      L["Local variable array<br/>slot user: reference"]
      F --> L
    end
    subgraph H["Shared heap"]
      U["User object<br/>field name: reference"]
      S["String object<br/>content An"]
      U --> S
    end
    L --> U
~~~

A local variable references an object on the heap. That object can in turn contain fields referencing other objects. The result is an object graph connected by reference values.

## 3. Reference Variables Can Be Stored in Many Places

Not every reference variable sits on the Java stack. Its logical location depends on where the variable is declared:

| Kind of reference variable | Where the reference value is stored in the JVM model |
|---|---|
| Local variable in a method | Local variable array of the current frame |
| Method parameter | Local variable array of the invoked frame |
| Instance field | Inside the object containing that field, typically on the heap |
| Element of a reference array | Inside the array object on the heap |
| Static field | Data attached to the class/interface in the class runtime data area; physical storage varies by JVM |

For example:

~~~java
class Session {
    static User currentUser; // static reference

    User owner;              // instance reference

    void update(User next) { // parameter reference
        User local = next;   // local reference
        owner = local;
    }
}
~~~

- `currentUser` is a static reference belonging to class `Session`.
- `owner` is a field of each `Session` object.
- `next` is a parameter in the frame of `update`.
- `local` is a local variable in that same frame.

Reference values can all point to the same object, even though they themselves are stored in different logical locations.

### 3.1. Primitive fields and reference fields

Primitive fields store primitive values. Reference fields store reference values:

~~~java
class Order {
    long id;
    double total;
    Customer customer;
}
~~~

Inside an `Order` object, `id` and `total` hold primitive data; `customer` holds a reference value to a `Customer` object or `null`. No `Customer` object is automatically created merely because a reference field is declared.

### 3.2. Array references and array objects

~~~java
User[] users = new User[3];
~~~

The variable `users` holds a reference to an array object on the heap. All three elements are initially `null`, because reference arrays are initialized with default values:

~~~text
users ──> User[] object
          [ null, null, null ]
~~~

When assigning:

~~~java
users[0] = new User("An");
~~~

a new `User` object is created; element `users[0]` stores the reference to that object. The array and each `User` object are separate objects.

## 4. Primitive Variables vs. Reference Variables

Java has two categories of types:

- **Primitive types:** `boolean`, `byte`, `short`, `char`, `int`, `long`, `float`, `double`.
- **Reference types:** classes, interfaces, arrays, and other reference types.

A primitive variable stores a primitive value. A reference variable stores a reference value or `null`.

~~~java
int count = 10;
User user = new User("An");
~~~

For `count`, the value 10 sits in the local slot (or wherever the JVM optimizes storage). For `user`, the slot holds the reference value; the state of the `User` object resides inside the referenced object.

### Comparison

| Characteristic | Primitive variable | Reference variable |
|---|---|---|
| Stored value | Primitive value | Reference or `null` |
| Has a separate object? | No | No; the object is a separate entity |
| Can access members via dot? | No | Yes, if reference is non-null |
| Assignment to another variable | Copies the primitive value | Copies the reference value |
| Can cause object aliasing? | No | Yes, when multiple variables reference the same object |

A wrapper such as `Integer` is a reference type, distinct from `int`. Autoboxing can make source code look primitive-like, yet wrapper values remain objects under Java semantics.

## 5. Assigning a Reference Does Not Copy the Object

Consider:

~~~java
class Counter {
    int value;
}

Counter a = new Counter();
a.value = 1;

Counter b = a;
b.value = 2;
~~~

After `b = a`, both variables refer to the same `Counter` object:

~~~text
a ─┐
   ├──> Counter object { value = 2 }
b ─┘
~~~

If you want two independent objects, you must instantiate a new object and copy state as needed:

~~~java
Counter copy = new Counter();
copy.value = a.value;
~~~

Afterward, `a` and `copy` reference two distinct objects. For complex objects, a shallow copy may still share child objects; define the copy contract explicitly.

## 6. Java Always Passes Parameters by Value

Java uses **pass-by-value**. When invoking a method, the value of the argument is copied into the method's parameter.

For primitives, the copy is the primitive value:

~~~java
static void increment(int number) {
    number++;
}

public static void main(String[] args) {
    int count = 10;
    increment(count);
    System.out.println(count); // 10
}
~~~

For objects, the copy is the reference value:

~~~java
static void rename(User user) {
    user.name = "Binh";
}

public static void main(String[] args) {
    User original = new User("An");
    rename(original);
    System.out.println(original.name); // Binh
}
~~~

Caller and callee hold two copies of the same reference value, so both access the same object. Because the method mutates the object's state, the caller sees the mutation.

However, if the method reassigns the parameter:

~~~java
static void replace(User user) {
    user = new User("Lan");
}
~~~

then only the parameter variable in the callee's frame changes its reference. The caller's `original` variable still points to the old object. This demonstrates that Java does not pass a variable by reference in a way that lets the callee directly overwrite the caller's variable.

## 7. A Reference Variable's Lifetime Differs from an Object's Lifetime

A local variable has a scope and lifetime bound to a method or block in source code. An object can continue existing after the local variable has gone out of scope, provided the object remains reachable via another reference path.

For example:

~~~java
class UserRegistry {
    static User saved;

    static void create() {
        User local = new User("An");
        saved = local;
    }
}
~~~

After `create()` returns:

- The frame of `create` is popped from the Java stack.
- Local variable `local` is no longer an active variable in a frame.
- Static field `UserRegistry.saved` still holds a reference to the `User` object.
- The object remains reachable and is not eligible for collection simply because the method returned.

~~~mermaid
flowchart TD
    A["Inside create()"] --> B["local reference"]
    B --> O["User object"]
    D["create() returns"] --> E["Frame disappears"]
    C["saved static field"] --> O
~~~

The diagram illustrates the state after the frame ends: the static field still keeps the object alive.

## 8. The GC Cares About Reachability, Not Just Variable Scope

The Garbage Collector does not reclaim an object simply because the variable that created it exited a block. The GC determines which objects remain reachable from **GC roots** according to the collector's rules.

Common root categories:

- References from stack frames of active threads, while those values remain live.
- Static references of live classes.
- JNI global references.
- Certain internal JVM and thread references.

For example:

~~~java
User user = new User("An");
user = null;
~~~

After assigning `null`, `user` no longer points to the newly created object. If no other strong reference path from GC roots leads to the object, it can become eligible for garbage collection.

You cannot conclude that the object will be collected immediately. The GC determines timing, and a collection may not run right after setting a variable to `null`.

### 8.1. Unreferenced by one variable while another variable remains live

~~~java
User first = new User("An");
User second = first;

first = null;
~~~

The object remains reachable through `second`. Assigning `first = null` removes only one reference path; it does not cause the object to be collected.

### 8.2. Reference cycles can still be collected

~~~java
class Node {
    Node next;
}

Node a = new Node();
Node b = new Node();
a.next = b;
b.next = a;

a = null;
b = null;
~~~

The two objects reference each other, yet if no path from a GC root reaches the cycle, both can still be collected. Tracing GC does not rely solely on reference counting; a cycle by itself does not keep objects alive.

## 9. A Reference Is Not a Physical Address Manipulable by Java

At the language level, Java does not define a reference as a C pointer that can be incremented, decremented, or dereferenced arbitrarily. A reference is an abstract value managed by the JVM.

In a concrete implementation, a reference might be represented as an address, handle, or another encoded form. HotSpot can use compressed ordinary object pointers (compressed oops) in certain configurations. That is an implementation detail, not a language contract.

Consequences:

- Do not treat `System.identityHashCode(object)` as a memory address. That value is an identity hash code, not a physical address.
- Do not assume two consecutive objects in source code or on the heap have addresses ordered by creation time.
- Do not save a native address inferred from a reference and use it after GC.
- Do not assume a reference keeps the same bit pattern when the GC relocates an object.

Some garbage collectors move objects to compact memory. The JVM updates the required references so the Java program continues observing the right objects. Java code does not need to fix up references after objects move.

## 10. Object Layout and Reference Fields

An object typically has a header and storage for its fields. The exact structure depends on the JVM, CPU architecture, alignment, compressed pointers, and runtime flags.

Illustrative model:

~~~text
User Object
+-------------------------------+
| Object header                 |
|  - mark / identity metadata   |
|  - class metadata reference   |
+-------------------------------+
| field name: reference         | ----> String object
+-------------------------------+
| field age: int                |
+-------------------------------+
| padding / alignment (if any)  |
+-------------------------------+
~~~

A reference field resides inside its containing object; the target object is a separate object. Primitive fields store primitive values directly inside the object's layout according to implementation rules.

Do not rely on a specific object byte size without verifying the JDK, JVM, architecture, and settings. If you need to measure object layout in HotSpot, you can use tools such as JOL (Java Object Layout) in a test environment.

## 11. Static References vs. Instance References

Two reference variables can hold the same object yet impact its lifecycle differently:

~~~java
class Cache {
    static User shared; // static reference
}

class Request {
    User current;       // instance reference
}
~~~

- `Cache.shared` is bound to class `Cache` and can keep the object alive as long as that class/reference path persists.
- `Request.current` belongs to a `Request` instance; the `User` object can be collected once the `Request` and all other reference paths are no longer reachable.

Static caches are a frequent source of memory leaks when applications store objects without an eviction policy. However, a static field is not inherently a leak; the problem arises when references are retained longer than needed.

In plugin-based or dynamic class loader applications, a static field in a long-lived class can retain objects belonging to a child class loader, thereby preventing the old class loader from being reclaimed.

## 12. Local Variables Do Not Necessarily Exist as Physical Memory Slots

The JVM model describes local variable arrays and operand stacks to explain bytecode. However, after JIT compilation, the JVM can:

- Keep local values in CPU registers.
- Fold multiple operations or eliminate intermediate variables.
- Inline methods, eliminating a one-to-one correspondence between physical frames and bytecode frames.
- Determine that a local reference is no longer live before the method ends.

Therefore, "a variable resides on the stack" should be understood as a logical location in the JVM execution model, not a claim that every variable always has a fixed slot in the native stack.

### 12.1. Escape analysis and scalar replacement

The JIT can analyze whether an object escapes its usage scope. If the object does not escape and optimization conditions hold, the JVM can eliminate the actual allocation and replace the object with individual field values. This technique is called **scalar replacement**.

For example:

~~~java
class Point {
    int x;
    int y;
}

static int distanceSquared() {
    Point point = new Point();
    point.x = 3;
    point.y = 4;
    return point.x * point.x + point.y * point.y;
}
~~~

If the JIT proves the `Point` object does not escape the method and no observation requires the object to physically exist, it can replace the fields with scalar values and eliminate the allocation.

This does not mean Java guarantees objects are stack-allocated. The JVM model defines the heap as the area for allocating objects and arrays; however, the JIT can eliminate an allocation if the object cannot be observed as a distinct entity. In HotSpot, escape analysis commonly enables scalar replacement. Do not assume all local objects are stack-allocated.

## 13. Combined Example: Multiple Variables, One Object

~~~java
class Profile {
    String name;

    Profile(String name) {
        this.name = name;
    }
}

public class ReferenceDemo {
    static Profile cached;

    static void update(Profile input) {
        Profile local = input;
        local.name = "Updated";
    }

    public static void main(String[] args) {
        Profile first = new Profile("Original");
        Profile second = first;

        update(second);
        cached = first;
        second = null;

        System.out.println(first.name); // Updated
        System.out.println(cached.name); // Updated
    }
}
~~~

Step-by-step analysis:

1. `new Profile("Original")` creates one `Profile` object.
2. `first` holds a reference to that object.
3. `second = first` copies the reference value; both variables point to the object.
4. When calling `update(second)`, the reference value is copied into parameter `input`.
5. `local = input` creates another reference variable pointing to the same object.
6. `local.name = "Updated"` mutates the field on the shared object.
7. `cached = first` stores the reference into the static field.
8. `second = null` clears only the reference in variable `second`; `first` and `cached` still point to the object.

~~~mermaid
flowchart TB
    subgraph L["Reference variables"]
      A["first"]
      B["second = null"]
      C["cached (static)"]
      D["input (in update, no longer live after return)"]
      E["local (in update, no longer live after return)"]
    end
    O["Profile object<br/>name = Updated"]
    A --> O
    C --> O
    D -. "while update runs" .-> O
    E -. "while update runs" .-> O
~~~

After `update` returns, `input` and `local` no longer belong to an active frame. `first` and `cached` keep the object reachable. `second` is already `null`.

## 14. Observing References and Objects with Debuggers and Heap Dumps

When investigating memory issues, distinguish:

- Which variable holds the reference?
- Which object is being referenced?
- Which path leads to the object from a GC root?
- Is the reference in a local, static field, instance field, array, or JNI global reference?
- Does the object truly need to live that long?

### 14.1. Debugger

In an IDE debugger:

1. Set a breakpoint after a `new` statement.
2. Inspect local variables and object field values.
3. Step over `second = first`.
4. Open the object inspector to see both variables referencing the same instance.
5. Step over field assignments to observe the object's state updating across both aliases.

Debuggers often display an IDE-specific object ID or object summary. Do not interpret that ID as a physical memory address.

### 14.2. Heap dumps

You can capture a heap dump from a HotSpot process via:

~~~bash
jcmd <pid> GC.heap_dump ./heap.hprof
~~~

In Eclipse Memory Analyzer (MAT) or equivalent:

- Search for the class and instances under investigation.
- Check outgoing references to see which objects an instance retains.
- Check incoming references to see who holds references to the object.
- Use Path to GC Roots to trace the reference chain from a root.
- Use the dominator tree to identify objects or collections retaining most of the heap.

A heap dump represents the object graph at capture time. It is not a complete snapshot of every local variable residing in every register; representation and detail depend on dump format and JVM.

### 14.3. Thread dumps and JFR

Thread dumps help identify which methods threads are executing, which monitors they hold, and which resources they await. They help locate reference chains retained via active threads or tasks, though they do not replace heap dumps when inspecting the full object graph.

Java Flight Recorder can supply allocation, GC, thread, and runtime event data depending on recording settings. JFR excels at detecting high allocation rates, heavily created object types, or GC spikes, whereas heap dumps excel at identifying surviving objects and the reference paths retaining them.

## 15. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| Variable `user` is the `User` object itself | The variable holds a reference value; the object is a separate entity. |
| `second = first` creates an object copy | Assignment copies the reference value; both can point to the same object. |
| Every reference variable sits on the stack | Locals/parameters have logical positions in frames; fields and array elements live inside objects; static references attach to classes. |
| Every object is always physically allocated on the heap | The heap is the runtime model; the JIT can eliminate allocations via optimizations if semantics allow. |
| Setting one variable to `null` collects the object | The object stays alive if another reference path from a GC root remains. |
| Reference cycles cannot be collected | Cycles unreachable from roots can still be collected by GC. |
| A Java reference is always a stable raw pointer | A reference is an abstract value; implementations may encode or update it when GC relocates objects. |
| `identityHashCode` is the object's address | It is an identity hash code, not a physical address. |
| Java passes objects by reference | Java passes a copy of the reference value via pass-by-value. |
| When a local disappears, the object also disappears | Objects can outlive locals via static fields, other fields, arrays, threads, or JNI references. |

## Key Takeaways

A reference variable and an object are two distinct entities. The variable holds a reference value; the object holds state and fields. Local references and parameters have logical locations in frames, instance references live inside their containing objects, array references live inside array objects, and static references attach to class runtime data. Objects and arrays are placed on the shared heap by the JVM model.

Java passes parameters by value. When passing an object, the copied value is the reference, so caller and callee can mutate the same object, yet reassigning the parameter does not change the caller's variable. The GC determines object liveness through paths from GC roots, not merely variable scope or reference counts. When investigating memory, identify both where references are stored and the objects they point to, then use heap dumps and Path to GC Roots to trace what keeps objects alive.
