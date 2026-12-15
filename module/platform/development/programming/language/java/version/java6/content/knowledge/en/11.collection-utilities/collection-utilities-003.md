# Creating a Set Using Identity Comparison When Required by Business Logic

## 1. “Duplicate” Can Carry Two Different Meanings

Before choosing a set, you must define what makes two elements duplicates.

- **Duplicate by value:** two objects are considered equal according to `equals`. For example, two customer codes with the same content represent the same business ID.
- **Duplicate by object identity:** two references point to the exact same object, meaning `a == b`.

Two distinct objects can have identical data where `a.equals(b)` is `true`, while `a == b` is `false`.

`HashSet` suits ordinary equality semantics based on `equals` and `hashCode`. But if the task is “has this specific object instance already been processed?”, merging two objects just because their values are equal can make the algorithm wrong.

For example, when traversing an in-memory object graph, two distinct nodes may share the same label. If the requirement is to visit each object instance, those two nodes still need to be processed separately.

## 2. Creating an Identity Set with a Backing Map

Java provides a way to create a set backed by a map:

```java
Set<Node> visited =
        Collections.newSetFromMap(new IdentityHashMap<>());
```

This is a declaration pattern, assuming type `Node` exists and classes in `java.util` are imported.

The two components have distinct roles:

- `IdentityHashMap` determines how keys are identified: using reference identity instead of `equals`.
- `Collections.newSetFromMap` provides a `Set` interface over that map's keys.

The backing map type is `Map<E, Boolean>`. Set elements correspond to keys; the `Boolean` values are managed by the wrapper. When you only need a set, you do not need to write or read those values yourself.

`newSetFromMap` has existed since Java 6 and still applies in modern Java. The set-creation contract is described in [Collections.newSetFromMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html#newSetFromMap(java.util.Map)).

### Backing Map Requirements

The passed-in map must be **empty**. If the map already contains elements, `newSetFromMap` throws `IllegalArgumentException`.

After creating the set, do not continue accessing the map directly. Modify elements through the returned set. Passing a newly instantiated map inline as in the example helps avoid unintentionally keeping an extra access path.

Do not use `newSetFromMap(new HashMap<>())` to get identity semantics. `HashMap` still uses `equals`/`hashCode`; the wrapper does not change comparison rules on its own. For value semantics, using `HashSet` directly is usually clearer.

## 3. Complete Runnable Example: Same Data, Different Objects

Use a `record` to get data-based `equals`. Two `new` expressions create two distinct objects, even when their components are identical.

Save as `IdentitySetDemo.java`:

```java
import java.util.Collections;
import java.util.HashSet;
import java.util.IdentityHashMap;
import java.util.Set;

public class IdentitySetDemo {
    record Sample(String value) {}

    public static void main(String[] args) {
        Sample first = new Sample("blue");
        Sample second = new Sample("blue");
        Sample alias = first;

        System.out.println("equal values: " + first.equals(second));
        System.out.println("same object: " + (first == second));
        System.out.println("alias is first: " + (alias == first));

        Set<Sample> byValue = new HashSet<>();
        System.out.println("value add first: " + byValue.add(first));
        System.out.println("value add second: " + byValue.add(second));
        System.out.println("value size: " + byValue.size());

        Set<Sample> byIdentity =
                Collections.newSetFromMap(new IdentityHashMap<>());

        System.out.println("identity add first: " + byIdentity.add(first));
        System.out.println("identity add second: " + byIdentity.add(second));
        System.out.println("identity add alias: " + byIdentity.add(alias));
        System.out.println("identity size: " + byIdentity.size());

        System.out.println("contains new equal object: "
                + byIdentity.contains(new Sample("blue")));
        System.out.println("remove alias: " + byIdentity.remove(alias));
        System.out.println("still contains second: "
                + byIdentity.contains(second));
        System.out.println("remaining size: " + byIdentity.size());
    }
}
```

Compile and run with Java 17+:

```shell
javac IdentitySetDemo.java
java IdentitySetDemo
```

Stdout:

```text
equal values: true
same object: false
alias is first: true
value add first: true
value add second: false
value size: 1
identity add first: true
identity add second: true
identity add alias: false
identity size: 2
contains new equal object: false
remove alias: true
still contains second: true
remaining size: 1
```

Key takeaways:

1. `HashSet` keeps one element because `first` and `second` are equal by value.
2. The identity set keeps both because they are two distinct objects.
3. `alias` does not add another element: it points to `first` itself.
4. A new object with data `"blue"` is not considered present in the identity set.
5. Removing via `alias` removes `first`'s element, not object `second`, even though their data matches.

This is a change in the meaning of duplication, not merely a performance optimization choice.

## 4. Suitable Scenario: Traversing an Object Graph with Cycles

Suppose we are analyzing actual objects existing in memory:

```text
          root
         /    \
    leaf #1  leaf #2
       |
       +------> root
```

Both leaf objects share the label `"leaf"`. The node class defines `equals` based on the label, yet the current task requires counting every distinct object reachable from the root.

Both conditions must be handled together:

- Do not loop infinitely when encountering an edge back to `root`.
- Do not skip a leaf object merely because it shares a label with another leaf object.

Save as `IdentityGraphVisitDemo.java`:

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Deque;
import java.util.HashSet;
import java.util.IdentityHashMap;
import java.util.List;
import java.util.Objects;
import java.util.Set;

public class IdentityGraphVisitDemo {
    static final class Vertex {
        final String label;
        final List<Vertex> next = new ArrayList<>();

        Vertex(String label) {
            this.label = Objects.requireNonNull(label);
        }

        @Override
        public boolean equals(Object other) {
            return other instanceof Vertex vertex
                    && label.equals(vertex.label);
        }

        @Override
        public int hashCode() {
            return label.hashCode();
        }
    }

    // Pass an empty seen set on each call.
    // The graph in this example has no null edges and is not modified during traversal.
    static int countReachable(Vertex root, Set<Vertex> seen) {
        Deque<Vertex> pending = new ArrayDeque<>();
        pending.push(root);

        while (!pending.isEmpty()) {
            Vertex current = pending.pop();

            if (!seen.add(current)) {
                continue;
            }

            for (Vertex target : current.next) {
                pending.push(target);
            }
        }

        return seen.size();
    }

    public static void main(String[] args) {
        Vertex root = new Vertex("root");
        Vertex firstLeaf = new Vertex("leaf");
        Vertex secondLeaf = new Vertex("leaf");

        root.next.add(firstLeaf);
        root.next.add(secondLeaf);
        firstLeaf.next.add(root);

        System.out.println("leaves equal: "
                + firstLeaf.equals(secondLeaf));
        System.out.println("leaves same object: "
                + (firstLeaf == secondLeaf));

        int valueCount = countReachable(root, new HashSet<>());

        Set<Vertex> seenByIdentity =
                Collections.newSetFromMap(new IdentityHashMap<>());
        int identityCount = countReachable(root, seenByIdentity);

        System.out.println("visited by value: " + valueCount);
        System.out.println("visited by identity: " + identityCount);
    }
}
```

Compile and run:

```shell
javac IdentityGraphVisitDemo.java
java IdentityGraphVisitDemo
```

Stdout:

```text
leaves equal: true
leaves same object: false
visited by value: 2
visited by identity: 3
```

Calling `seen.add(current)` both checks and records the visit:

- `true`: this is the first time the object is seen under the set's rule; continue exploring edges.
- `false`: the element was already recorded; skip to avoid duplicate processing.

With the identity set, the edge back to the root is stopped because it is the exact `root` object already seen. Both leaves are still kept separately.

If your graph model defines vertices by business ID rather than by object instance, a value-based set may be the right choice instead. This example picks identity because the task inspects individual objects in memory.

Transformations that must preserve reference structure, such as deep-copying a graph, share a similar need. For copying, you usually also need a map from original object to target object; a visited set alone only records existence. This family of applications is noted in [IdentityHashMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/IdentityHashMap.html).

## 5. When to Use and When Not to Use?

| Actual requirement | Appropriate choice |
| --- | --- |
| Visit each object instance exactly once during a traversal | Identity set |
| Track individual objects allocated or being processed within a scope | Can use identity if specific object instances must be distinguished |
| Detect when two references share the same resource object | Identity comparison or an identity-keyed structure |
| Deduplicate emails, product codes, customer IDs | Value-based set or set of stable IDs |
| Merge two objects representing the same record loaded at two different times | Comparison by business identifier |
| Deduplicate strings solely by content | `HashSet<String>` or another appropriate value-based structure |

A customer loaded twice can produce two distinct objects. If the goal is “each customer receives at most one notification,” an identity set may let both pass through. In that case, store customer IDs or use an equality rule designed for the business logic.

Conversely, in a memory analysis tool, those two customer objects may be precisely two separate instances that need to be observed individually.

The deciding question is: **if two objects have the same data from different instantiations, does the requirement want them merged?**

## 6. Identity Is Not identityHashCode

`System.identityHashCode(object)` returns the hash code associated with identity rather than calling the overridden `hashCode` method on the object. However, a hash code is an integer, not a guaranteed unique identifier for all objects. See [System.identityHashCode](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/System.html#identityHashCode(java.lang.Object)).

Do not replace an identity set with:

```java
Set<Integer> visitedHashes = new HashSet<>();
// Do not use hash codes as unique proof of identity.
```

This snippet only illustrates a design to avoid. Two distinct objects can share the same hash code. If you only store hash codes, you can mistakenly skip an object.

`IdentityHashMap` uses hashing to organize lookups while still distinguishing keys by reference. A hash collision does not turn two different objects into one key.

Nor should you describe the identity hash code as a stable memory address. If you need an identifier to save to a database, send over the network, or reuse in a later run, design an explicit business identifier.

## 7. Design Constraints to Respect

### Different Equality Semantics from Ordinary Sets

`IdentityHashMap` intentionally uses an equality relation different from the standard `equals`-based contract. A set built from it also identifies elements by identity.

Do not substitute this set for a `HashSet` in a general-purpose API and assume all callers still interpret “duplicate” the old way. Name it to express intent, such as `visitedByIdentity` or `activeInstances`, and document its scope of use.

When comparing `equals`/`hashCode` between this set and value-based sets, or using set operations combining multiple comparison rules, do not assume the rules are equivalent. Prefer keeping an identity set internal to an algorithm with clear requirements.

If you need to test membership in an identity set, check each relevant reference directly with `contains`, check size, and test duplicate reference additions. A value-based expected set may not express what actually needs testing.

### No Guaranteed Iteration Order

`IdentityHashMap` does not guarantee key order; a set backed by it is likewise not an insertion-ordered set. The example in this article does not print the set's element order directly, instead asserting results independent of order.

If you need both identity tracking and output in discovery order, keep a separate result list. Only add `node` to the list when `visited.add(node)` returns `true`. Do not infer order from the hash table.

### Not Inherently Thread-Safe

A set backed by a plain `IdentityHashMap` is not safe when multiple threads modify it concurrently. If sharing is required, an appropriate synchronization policy is needed, such as a synchronized wrapper used consistently everywhere.

Even when set operations are synchronized, the graph's fields and edges are not automatically protected. The graph traversal example in this article assumes the structure does not change during traversal.

### Holding References Can Extend Object Lifetimes

This set holds references to elements. A tracking set that lives too long can retain objects no longer needed elsewhere.

For a visited set during a single traversal, scope it to that traversal. If used as an active-object registry, there must be an appropriate time to `remove` or `clear`.

`IdentityHashMap` allows one `null` key, so a set created from it can hold one `null` element. However, this does not force algorithms to accept `null` nodes; the graph example excludes that case from its input.

## 8. Common Selection Mistakes

| Mistake | Consequence | Adjustment |
| --- | --- | --- |
| Using identity to deduplicate business data | Two objects with identical data stay separate | Use value or business ID |
| Using `newSetFromMap(new HashMap<>())` expecting `==` comparison | Still identifies by `equals` | Choose `IdentityHashMap` as the backing map |
| Passing a non-empty map | Throws `IllegalArgumentException` | Create an empty map, then add via the set |
| Continuing to mutate the backing map directly | Breaks wrapper usage rules | Operate only through the returned set |
| Storing `identityHashCode` instead of objects | Risk of wrong merges from hash collisions | Use a structure with reference comparison |
| Relying on iteration order | Output presentation may vary | Maintain order in a separate structure |
| Switching to identity to dodge `equals`/`hashCode` bugs | Alters business meaning instead of fixing root cause | Fix the equality contract or data rules |

Do not rely on distinctions among reused, cached, or shared objects as an implicit business rule. For example, strings may be interned/shared; boxed number objects may be cached. If what needs comparing is content or numeric value, use value semantics.

## 9. Self-Check

1. Can two objects equal by `equals` with `a != b` coexist in an identity set? **Yes.**
2. Do two differently named variables pointing to the same object create two elements? **No.**
3. Why is an identity set appropriate for the graph in the example? **Every object instance must be visited without merging two nodes merely because they share a label.**
4. Why not use it to deduplicate two loads of the same customer ID? **In-memory identity does not by itself represent the same business entity.**
5. May the backing map for `newSetFromMap` already contain data? **No; it must be empty at creation time.**
6. Are two objects with the same `identityHashCode` guaranteed to be the same object? **No; hash codes can collide.**
