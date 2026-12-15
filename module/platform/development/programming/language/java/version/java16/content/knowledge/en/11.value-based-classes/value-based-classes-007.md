# Avoiding identityHashCode and IdentityHashMap for Data with Value Semantics

In Java, there are two ways to view an object: as a value and as an entity with a distinct identity. For data with value semantics, the program cares about the content the object represents. For data with identity semantics, the program needs to distinguish each specific object, even when two objects have the same content.

**System.identityHashCode()** and **IdentityHashMap** serve identity-based operations. They have legitimate uses, such as tracking individual nodes in an object graph. However, they are unsuitable for comparing, identifying, or storing instances of value-based classes such as **Integer**, **Optional**, and many types in **java.time**. The contract of those classes guarantees value meaning, not stable identity of individual instances.

This lesson distinguishes value-based hash codes from identity hash codes, explains how **IdentityHashMap** compares keys, points out common traps, and guides choosing the right collection in modern Java.

## 1. Value and Identity Are Two Different Concepts

Two objects can represent the same value while still being two different objects:

~~~java
String first = new String("Java");
String second = new String("Java");

System.out.println(first.equals(second)); // true
System.out.println(first == second);      // false
~~~

- **equals()** checks whether two objects are equal according to the class's contract.
- **==** when applied to two references checks whether they point to the same object.

For value-based classes, the program must rely on value. For example, two **Integer** instances with the same integer must be treated as interchangeable in operations defined by the API:

~~~java
Integer first = Integer.valueOf(1000);
Integer second = Integer.valueOf(1000);

System.out.println(first.equals(second)); // true
~~~

There is no guarantee that two variables must share the same reference or must reference two separate objects. Factories and the runtime may reuse instances when the API contract permits.

Java SE documentation explicitly states that identity-sensitive operations on value-based instances should be avoided. Examples cited include reference comparison with **==**, identity hash codes, and synchronization on instances.

## 2. How Do hashCode() and System.identityHashCode() Differ?

Both return an **int** value, but they serve different purposes.

### hashCode() per the Class's Contract

**object.hashCode()** is the ordinary method of an object. A class may override this method to compute a hash code from the data participating in **equals()**.

~~~java
String first = new String("Java");
String second = new String("Java");

System.out.println(first.equals(second)); // true
System.out.println(first.hashCode() == second.hashCode()); // true
~~~

Because the two strings are equal according to **String.equals()**, they must have the same **hashCode()**. This is a requirement of the **Object.hashCode()** contract and a condition for collections such as **HashMap** and **HashSet** to work properly.

### System.identityHashCode() Bypasses the hashCode() Override

**System.identityHashCode(object)** returns the object's identity hash code, that is, the value that the default **Object.hashCode()** method would provide, even if the class has overridden **hashCode()**.

~~~java
String value = new String("Java");

int valueHash = value.hashCode();
int identityHash = System.identityHashCode(value);
~~~

- **valueHash** is computed from the string content because **String** overrides **hashCode()**.
- **identityHash** does not use the **String.hashCode()** implementation; it represents the hash code by object identity.

The two values may happen to be equal. You cannot rely on them being different.

### Identity Hash Code Is Not a Unique Identifier

An identity hash code is an integer, not a memory address and not a unique identifier. Two distinct objects can receive the same identity hash code. Therefore, do not use it as a unique key, business ID, or basis to conclude that two references share the same identity.

~~~java
Object first = new Object();
Object second = new Object();

int firstIdHash = System.identityHashCode(first);
int secondIdHash = System.identityHashCode(second);

// You cannot conclude first == second from these two hash numbers alone.
~~~

If the two hash numbers differ, the two objects definitely cannot be the same object during the same run. But if the two numbers are equal, they may still be two different objects due to hash collision.

For **null**, **System.identityHashCode(null)** returns **0**. This also shows that the method's result is not a unique ID for every object.

## 3. Why Not Use Identity Hash Codes for Value-Based Classes?

Value-based classes define equality by value. The class's ordinary **hashCode()** is designed to be compatible with **equals()**. Conversely, **System.identityHashCode()** deliberately bypasses the value contract to reflect object identity.

For example:

~~~java
Integer first = Integer.valueOf(500);
Integer second = Integer.valueOf(500);

boolean sameValue = first.equals(second);
int firstIdentityHash = System.identityHashCode(first);
int secondIdentityHash = System.identityHashCode(second);
~~~

**sameValue** is the appropriate result to check whether two numeric values are equal. The two identity hash codes do not indicate whether the two numbers are equal. They may be equal or different depending on instance identity; hash collisions can also occur.

Some usages to avoid:

- Using **System.identityHashCode(value)** to generate an identifier for an **Integer**, **Optional**, or **LocalDate**.
- Using identity hash codes to group instances with the same value.
- Using identity hash codes as keys in a **HashMap<Integer, ...>** assuming each object has a distinct hash number.
- Using the identity hash code result to infer whether an object is cached or reused.
- Storing identity hash codes in persistent data and reusing them after the application restarts.

If the business logic needs a stable identifier, create an explicit identifier such as a **UUID**, order code, or business key. If you need a hash for value-based storage, use **hashCode()** per the class's contract.

## 4. IdentityHashMap Behaves Differently from HashMap

**HashMap** uses equality according to the **equals()** and **hashCode()** contract. Two keys equal according to **equals()** are treated as the same logical key.

**IdentityHashMap** replaces key comparison with reference equality. It distinguishes two objects by whether they share the same identity, even when **equals()** returns **true**.

Example with **HashMap**:

~~~java
import java.util.HashMap;
import java.util.Map;

Map<String, Integer> byValue = new HashMap<>();

byValue.put(new String("Java"), 1);
byValue.put(new String("Java"), 2);

System.out.println(byValue.size()); // 1
System.out.println(byValue.get("Java")); // 2
~~~

The two strings have equal content, so the second put updates the value of the same logical key.

Same example with **IdentityHashMap**:

~~~java
import java.util.IdentityHashMap;
import java.util.Map;

Map<String, Integer> byIdentity = new IdentityHashMap<>();

byIdentity.put(new String("Java"), 1);
byIdentity.put(new String("Java"), 2);

System.out.println(byIdentity.size()); // 2
~~~

The two strings were created as two distinct objects. Because **IdentityHashMap** compares keys using **==**, they are treated as two different keys even though **String.equals()** returns **true**.

### IdentityHashMap Also Compares Values by Identity

According to the API contract, **IdentityHashMap** uses reference equality instead of object equality when comparing both keys and values. This is an important difference from ordinary **Map** implementations.

This collection intentionally violates the general **Map** equality contract, which is based on **equals()**. Therefore, do not use **IdentityHashMap** as a differently performing version of **HashMap** or as a default collection for application data.

## 5. Why Is IdentityHashMap Unsuitable for Value-Based Classes?

A value-based class can have multiple instances representing the same value. The API contract neither guarantees a separate identity for each instance nor requires the runtime to always reuse the same instance.

If those instances are used as keys in **IdentityHashMap**, the stored result depends on the actual identity of the objects:

~~~java
import java.util.IdentityHashMap;
import java.util.Map;
import java.util.Optional;

Map<Optional<Integer>, String> labels = new IdentityHashMap<>();

Optional<Integer> first = Optional.of(10);
Optional<Integer> second = Optional.of(10);

labels.put(first, "First value");
labels.put(second, "Second value");

// Do not rely on the identity of the two Optionals to predict the number of keys.
~~~

The two Optionals are equal according to **equals()** because they contain the same value, yet there is no guarantee that two factory calls must return the same reference. Thus, **IdentityHashMap** might treat them as two separate keys, or as the same key if the runtime returns the same instance. Neither behavior is suitable as a data equality rule.

For data with value semantics, use **HashMap**:

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

Map<Optional<Integer>, String> labels = new HashMap<>();

labels.put(Optional.of(10), "Value");
System.out.println(labels.get(Optional.of(10))); // "Value"
~~~

**HashMap** uses Optional's **equals()** and **hashCode()**, so lookups are based on the value represented by the container.

In real-world code, for a key that may be absent, it is usually worth considering an explicit business key type instead of using **Optional** as a key. For instance, you can use a record holding business fields or a normalized identifier.

## 6. When Does IdentityHashMap Have a Legitimate Use Case?

**IdentityHashMap** is not a bad collection. It solves a different problem: tracking individual specific objects rather than merging objects merely because they are equal according to **equals()**.

Some suitable cases:

- Copying an object graph while preserving reference relationships between nodes.
- Detecting objects already visited in a cyclic graph.
- Storing metadata attached to individual specific instances.
- Building object graph analyzers, serializers, or frameworks that need to distinguish identity.

For example, when copying an object graph, one node may be referenced from multiple places. The copy must ensure that references to the same original node all point to one copied node, instead of creating multiple separate copies.

~~~java
import java.util.IdentityHashMap;
import java.util.Map;

class Node {
    String label;
    Node next;

    Node(String label) {
        this.label = label;
    }
}

Map<Node, Node> copies = new IdentityHashMap<>();
~~~

The **copies** map can map each original node to its single copied node. If two different nodes have the same content or are defined by a class as equal according to **equals()**, they still need two separate copies when the original node's identity must be preserved.

This is a genuine identity problem. Here the nodes are objects with distinct lifecycles and reference relationships, not value-based instances representing interchangeable data by value.

## 7. Choosing a Collection by Data Semantics

You can use the following table to choose the right tool:

| Need | Choice |
| --- | --- |
| Looking up keys by value | **HashMap** |
| Storing a set of unique values per **equals()** | **HashSet** |
| Maintaining sorted order via comparator | **TreeMap**, **TreeSet** |
| Distinguishing objects by reference identity | **IdentityHashMap** |
| Needing a stable business identifier | **UUID**, String ID, or key record |
| Needing a hash code per the class's contract | **hashCode()** |
| Needing an identity hash code for technical diagnostics | **System.identityHashCode()**, but never as a unique ID |

When designing a collection, ask yourself: should two instances equal according to **equals()** be treated as the same logical key?

- If yes, choose **HashMap** or a collection based on value equality.
- If no, and each individual instance truly has distinct meaning, **IdentityHashMap** can be considered.
- If an ID durable across runs is needed, generate an explicit ID rather than using a hash code.

## 8. Process for Reviewing Identity-Sensitive Operations

When reviewing code with value-based classes, check:

1. Is **==** used to compare two instances by value?
2. Is **System.identityHashCode()** called to identify instances?
3. Are value-based instances placed into **IdentityHashMap** or identity-based collections?
4. Is an instance used as a monitor for **synchronized**, **wait()**, or **notify()**?
5. Are identity hash codes stored as long-lived data keys or sent to other systems?
6. Can they be replaced with **equals()**, **Objects.equals()**, **hashCode()**, **HashMap**, **HashSet**, or a business ID?

You can enable **javac**'s **identity** lint category to help detect certain identity-sensitive usages of value-based classes:

~~~bash
javac -Xlint:identity -d out src/example/Main.java
~~~

Compiler warnings serve as an extra check layer. Not every indirect usage through helpers, libraries, or collections is necessarily detected from source code at the call site. Review the operation's semantics and API contract rather than relying solely on whether the build emits warnings.

## 9. Conclusion

**System.identityHashCode()** and **IdentityHashMap** serve operations based on object identity. An identity hash code is not a unique ID; **IdentityHashMap** intentionally compares keys and values by reference rather than content equality.

For value-based classes, use **equals()** and **hashCode()** according to the value contract, store with **HashMap** or **HashSet**, and create dedicated business IDs when stable identification is needed. Choose **IdentityHashMap** only when the algorithm truly needs to distinguish specific individual objects, such as when traversing or copying an object graph.

## References

- [Value-based Classes — Java SE 27 API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/doc-files/ValueBased.html)
- [System.identityHashCode() — Java SE 27 API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/System.html#identityHashCode(java.lang.Object))
- [IdentityHashMap — Java SE 27 API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/IdentityHashMap.html)
- [Object.hashCode() — Java SE 27 API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Object.html#hashCode())
- [Object.equals() — Java SE 27 API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Object.html#equals(java.lang.Object))
- [HashMap — Java SE 27 API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/HashMap.html)
- [JEP 390: Warnings for Value-Based Classes](https://openjdk.org/jeps/390)
- [The javac Command — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html)
