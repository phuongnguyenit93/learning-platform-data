# Testing Object Mutation Through Shared References

When working with Spring Data KeyValue and the Map adapter, it is important to understand the difference between **an object** and **variables referencing that object**. If two variables point to the same mutable instance, mutating it through one variable is visible when reading through the other. A Java Map stores a reference to the value put into it; it does not automatically create a deep copy of the object.

This trait can affect repository and adapter tests. With a Map adapter storing objects directly, mutating a shared reference can show up on subsequent reads even without calling `update`. However, when going through `KeyValueTemplate`, a converter may transform the entity into another representation and instantiate a new object when reading back. Therefore, never assume every access path preserves the same object identity. Tests must clearly specify whether they are verifying the adapter's reference semantics or the template's round-trip mapping.

## 1. Distinguishing Object Identity and Value Equality

Consider a simple entity:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("people")
public class Person {

    @Id
    private String id;

    private String name;

    protected Person() {
    }

    public Person(String id, String name) {
        this.id = id;
        this.name = name;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public void rename(String name) {
        this.name = name;
    }
}
```

Two variables can reference the same instance:

```java
Person original = new Person("p-101", "An");
Person alias = original;

alias.rename("An Nguyen");

assertThat(original.getName()).isEqualTo("An Nguyen");
assertThat(alias).isSameAs(original);
```

`alias = original` does not copy the object. It only copies the reference value. Thus, `alias` and `original` both point to the same object in the heap.

The two assertion concepts also differ:

- `isSameAs(...)` checks whether two variables point to the exact same instance.
- `isEqualTo(...)` checks equality via `equals`; if the entity does not override `equals`, the default is typically an identity comparison.
- Comparing individual properties checks business values without requiring the same instance.

When testing shared references, use `isSameAs` or JUnit `assertSame`. When testing mapping after reading, usually assert the ID and properties instead of forcing two objects to share identity.

## 2. Maps Store References, Not Automatic Clones

With a Java Map, `put(key, value)` stores the value's reference. For example:

```java
import java.util.HashMap;
import java.util.Map;

Map<String, Person> people = new HashMap<>();

Person person = new Person("p-101", "An");
people.put(person.getId(), person);

Person loaded = people.get("p-101");
loaded.rename("An Nguyen");

assertThat(person.getName()).isEqualTo("An Nguyen");
assertThat(loaded).isSameAs(person);
```

The Map does not invoke a constructor to create a new Person, nor does it copy fields. `people.get("p-101")` returns the exact reference stored earlier.

`ConcurrentHashMap` does not copy values either. It provides concurrency guarantees for the Map structure and certain key operations; mutable objects stored inside can still be mutated through shared references.

## 3. Testing Reference Semantics at the `KeyValueAdapter` Layer

To verify whether the adapter in use preserves references, you can access the adapter SPI inside tests via `KeyValueTemplate.execute(...)`. This invokes `put` and `get` on the adapter directly, bypassing the template's entity mapping/conversion step:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.keyvalue.core.KeyValueTemplate;

@SpringBootTest
class SharedReferenceAdapterTest {

    @Autowired
    KeyValueTemplate template;

    @Test
    void mapAdapterReturnsTheStoredObjectReference() {
        Person original = new Person("p-ref-1", "An");

        template.execute(adapter -> {
            adapter.put(original.getId(), original, "people");

            Person loaded = (Person) adapter.get(original.getId(), "people");

            assertThat(loaded).isSameAs(original);

            loaded.rename("An Nguyen");

            assertThat(original.getName()).isEqualTo("An Nguyen");
            return null;
        });
    }
}
```

This test targets a configuration using a Map adapter that stores object references directly. `KeyValueAdapter.put(id, value, keyspace)` and `get(id, keyspace)` are adapter-layer operations; parameter ordering and API signatures should be verified against your project's Spring Data KeyValue version.

If you replace the adapter with a backend that serializes values, the adapter may store bytes/documents and instantiate new objects upon read. In that case, `isSameAs(original)` is not a general guarantee of `KeyValueAdapter`; tests must accurately reflect the contract of the specific adapter.

## 4. Mutations Through References Can Appear Without Calling `update`

When an adapter holds object references directly, mutating a retrieved object can immediately show up through the same Map entry:

```java
Person original = new Person("p-ref-2", "Binh");

template.execute(adapter -> {
    adapter.put(original.getId(), original, "people");

    Person loaded = (Person) adapter.get(original.getId(), "people");
    loaded.rename("Binh Tran");

    Person readAgain = (Person) adapter.get(original.getId(), "people");

    assertThat(readAgain).isSameAs(original);
    assertThat(readAgain.getName()).isEqualTo("Binh Tran");
    return null;
});
```

In this case, there is no second `adapter.put` call after renaming. The Map entry still points to the old object, and that object was mutated. This does not mean the adapter executed a new update call; it is simply a consequence of mutable values being shared by reference.

An important implication for tests: if you only call `find` again and observe the new property value, that does not prove an `update` operation actually ran. To verify the update path, explicitly test that the service invokes the write API and check the result via an adapter/converter with appropriate semantics.

## 5. Separating `KeyValueTemplate` Behavior

`KeyValueTemplate` operates at the entity layer and may use a converter to transform objects into the representation stored by the adapter. Consequently, going through the template can behave differently from calling `KeyValueAdapter.put/get` directly.

Typical round-trip example:

```java
@Test
void updatesEntityThroughTemplateAndReadsTheNewValue() {
    Person original = new Person("p-template-1", "Chi");

    template.insert(original);

    Person loaded = template.findById("p-template-1", Person.class);
    assertThat(loaded.getId()).isEqualTo("p-template-1");

    loaded.rename("Chi Nguyen");
    template.update(loaded);

    Person reloaded = template.findById("p-template-1", Person.class);
    assertThat(reloaded.getName()).isEqualTo("Chi Nguyen");
}
```

This test verifies that the value read back after calling `update` reflects the new state. It does not assert that `original`, `loaded`, and `reloaded` are the exact same instance. If you need to know whether the active converter/adapter preserves identity, verify that with a dedicated assertion and scope it strictly to that specific configuration.

Do not write general-purpose `KeyValueTemplate` tests that always require `assertThat(loaded).isSameAs(original)`. That couples tests to an implementation detail and will break whenever the converter or adapter changes.

## 6. Sharing References Across Multiple Variables in the Same Test

A test can accidentally create aliases when retaining the original entity, the retrieved entity, and another variable referencing the same instance:

```java
Person saved = new Person("p-alias-1", "Dung");
Person working = saved;
Person observer = working;

working.rename("Dung Le");

assertThat(observer.getName()).isEqualTo("Dung Le");
assertThat(saved.getName()).isEqualTo("Dung Le");
```

Three variables are not three copies. They all point to one object. If a test needs a pre-mutation snapshot, create an independent copy instead of assigning a reference.

## 7. Shallow Copy vs. Deep Copy

A copy constructor may create a new outer object while still sharing references to child objects. This is a shallow copy:

```java
import java.util.ArrayList;
import java.util.List;

public class Profile {

    private String id;
    private List<String> tags;

    public Profile(Profile source) {
        this.id = source.id;
        this.tags = source.tags;
    }
}
```

Two distinct `Profile` instances still hold the same `List`:

```java
Profile original = ...;
Profile copy = new Profile(original);

assertThat(copy).isNotSameAs(original);
assertThat(copy.getTags()).isSameAs(original.getTags());
```

Calling `copy.getTags().add(...)` also modifies `original`'s list. If an independent snapshot is required, copy mutable internal structures as well:

```java
public Profile(Profile source) {
    this.id = source.id;
    this.tags = new ArrayList<>(source.tags);
}
```

This is a deep copy at the level of the `tags` collection; if elements inside the list are also mutable, decide whether to copy each element too. No shallow copy constructor automatically guarantees an independent snapshot of an entire object graph.

## 8. Testing Whether Two Keys Store the Same Object

If the same object is inserted under two different keys in a Map, both entries can point to the same instance:

```java
Map<String, Person> people = new HashMap<>();
Person shared = new Person("p-shared", "Ha");

people.put("primary", shared);
people.put("backup", shared);

people.get("primary").rename("Ha Pham");

assertThat(people.get("backup").getName()).isEqualTo("Ha Pham");
assertThat(people.get("primary")).isSameAs(people.get("backup"));
```

This is aliasing across multiple entries. In a KeyValue entity model, you generally should not store the same mutable instance under multiple IDs/keyspaces unless it is explicitly intended. Any mutation through one entry can affect all remaining entries sharing the reference.

## 9. Shared References and Concurrent Access

A thread-safe Map does not automatically make mutable objects stored inside it thread-safe. If two threads retrieve references to the same `Person` and mutate its fields, field updates still need proper synchronization rules.

```java
Person shared = new Person("p-thread-1", "Lan");

Runnable renameA = () -> shared.rename("Lan A");
Runnable renameB = () -> shared.rename("Lan B");
```

The two assignments can interleave; the final value depends on execution order. For objects with multiple related fields, another thread can even observe intermediate state between assignments.

Design options:

- Prefer immutable objects so no mutation occurs after sharing.
- Use copy-on-read or copy-on-write so each caller works on its own copy.
- Guard operations on the object with clearly scoped locks.
- Use version/CAS or backend-supported atomic primitives when concurrent updates are required.
- Avoid keeping mutable entities in shared caches or collections across requests without a synchronization policy.

`ConcurrentHashMap` only protects the Map structure and operations per its own contract; it does not automatically lock `Person.rename()` or entity read-modify-write sequences.

## 10. Designing Tests That Distinguish Identity from Stored State

Split tests by objective rather than using a single `isSameAs` assertion across every access path:

| Objective | How to Test | What the Test Proves |
|---|---|---|
| Java aliasing | `alias = original`, then mutate alias | Two variables reference the same object |
| Map reference storage | Adapter `put/get` and `isSameAs` | Specific adapter returns the same instance |
| Mutation visible via alias | Mutate one reference, read via another | Shared object mutation |
| Template mapping | `insert`, `findById`, `update`, read back | Mapping and storage round-trip correctly |
| Value equality | Assert ID and properties | Correct business state without requiring identical instance |
| Copy semantics | `isNotSameAs` and inspect nested objects | Whether the copy is independent or still shares child objects |

Separating tests this way makes it clear whether a bug lies in Java references, adapter storage, converters, or update operations.

## 11. Complete Test Example with the Map Adapter

The following example combines both goals: testing direct adapter references and testing template round-trip behavior. The test configuration should use a Map adapter and `KeyValueTemplate` managed by Spring.

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.keyvalue.core.KeyValueTemplate;

@SpringBootTest
class SharedObjectReferenceTest {

    @Autowired
    KeyValueTemplate template;

    @Test
    void directMapAdapterAccessSharesTheStoredReference() {
        Person original = new Person("p-ref-10", "Mai");

        template.execute(adapter -> {
            adapter.put(original.getId(), original, "people");

            Person loaded = (Person) adapter.get(original.getId(), "people");
            assertThat(loaded).isSameAs(original);

            loaded.rename("Mai Tran");

            Person readAgain = (Person) adapter.get(original.getId(), "people");
            assertThat(readAgain).isSameAs(original);
            assertThat(readAgain.getName()).isEqualTo("Mai Tran");
            return null;
        });
    }

    @Test
    void templateUpdatePersistsTheChangedEntityState() {
        Person original = new Person("p-template-10", "Nam");
        template.insert(original);

        Person loaded = template.findById("p-template-10", Person.class);
        Person replacement = new Person(loaded.getId(), "Nam Pham");
        template.update(replacement);

        Person reloaded = template.findById("p-template-10", Person.class);
        assertThat(reloaded.getName()).isEqualTo("Nam Pham");
    }
}
```

The first test targets the Map adapter's reference semantics at the SPI layer. The second test targets entity mapping and update behavior through the template. If the adapter/converter is swapped, keep the business-state assertion in the second test; only keep the identity assertion in the first test when the actual adapter has a contract to store object references directly.

In a test suite sharing an application context, clean up the keyspace or use unique IDs. If tests run in parallel and write to the same keyspace, clearing the entire keyspace can wipe another test's data.

## 12. Common Mistakes

**Confusing reference assignment with object copying.** `Person alias = original` creates an alias, not a copy.

**Using `isEqualTo` to assert identity.** Equality and reference identity are two different concepts; use `isSameAs` or `assertSame` when verifying the same instance.

**Assuming every adapter preserves references.** Adapters may serialize, clone, or convert values; identity depends on the implementation.

**Assuming `KeyValueTemplate.findById` always returns the exact inserted instance.** Converters may reconstruct entities from a representation; test value semantics and identity separately.

**Assuming mutation through a reference means update was called.** Shared objects can change directly inside the Map; tests must distinguish alias side effects from template writes.

**Only copying the outer object.** Shallow copies can still share mutable lists, maps, or child objects.

**Assuming `ConcurrentHashMap` protects entity fields.** A thread-safe Map does not make mutable values thread-safe.

**Using one mutable entity across multiple keys.** Multiple entries can reference one object and propagate unintended changes to one another.

## 13. Shared Reference Testing Checklist

- Identify whether the test verifies Java aliasing, the adapter, or the template.
- Use `isSameAs`/`assertSame` only when confirming identical instances.
- Assert properties when only confirming values after mapping.
- For the Map adapter, test `put/get` directly if verifying reference semantics.
- For the template, separately test `insert/findById/update` and round-trip behavior.
- Do not assume converters always preserve object identity.
- Test shallow copies if entities contain mutable collections or child objects.
- Do not share mutable entities across threads without protection.
- Use unique IDs or safe cleanup so tests do not interfere with one another.
- Repeat tests on the production adapter if its conversion/serialization differs from the Map adapter.

Testing object mutation through shared references requires clarifying whether two variables point to the same instance and whether the adapter preserves references. Separating Map adapter-layer tests from round-trip tests through `KeyValueTemplate` prevents confusing Java aliasing with adapter-specific mapping and storage behavior.
