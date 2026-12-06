# Structural Change Restrictions During Class Redefinition

## 1. Redefinition in Java Instrumentation

Java Instrumentation allows an agent to replace the bytecode definition of a class already loaded by the JVM. This mechanism is useful for profiling, runtime observability, controlled hot patching, and certain developer tools.

The primary API is `Instrumentation.redefineClasses(ClassDefinition...)`. The agent provides an existing class and new bytecode for that same class. The JVM validates the new definition, then applies it if the runtime supports it and the class meets redefinition restrictions.

Redefinition is not a mechanism for arbitrarily replacing the structure of existing objects. The JVM must preserve compatibility with already created instances, field layout, inheritance relationships, and running frames. Therefore, the scope of changes is mainly method implementations along with certain class metadata.

## 2. What Can Be Changed

Within the scope permitted by the JVM, a new definition may change:

- Bytecode inside method and constructor bodies.
- The constant pool used by the class.
- Certain class-file attributes and metadata that do not alter the class schema.
- Method contents to fix bugs or add instrumentation logic.

For example, a `calculateTotal()` method can be replaced with a new implementation while keeping the method's name, return type, parameters, and modifiers unchanged.

Redefinition does not create a new class with the same name. It updates the definition of the loaded class in the current JVM; existing objects remain instances of the same class identity.

## 3. Restricted Structural Changes

Redefinition and retransformation do not allow arbitrary changes to a class's schema. The following changes are typically rejected:

| Change | Allowed during redefine/retransform? | Reason |
| --- | --- | --- |
| Replacing method body while keeping signature | Yes, if new bytecode is valid | Does not change member schema |
| Adding a field | No | Alters layout/state of instances or the class |
| Removing a field | No | Loaded instances and code may still depend on the field |
| Renaming a field | No | Constitutes a member structural change |
| Adding a method | No | Alters class schema |
| Removing a method | No | Call sites and other classes may still reference it |
| Renaming a method | No | Constitutes a member structural change |
| Changing parameter types or return type | No | Changes method descriptor |
| Changing a field type | No | Changes field descriptor |
| Changing superclass or interface list | No | Alters type hierarchy and dispatch |
| Changing modifiers that alter schema | No | May alter access permissions and class contract |

Even a small source change can be a schema change. For example, adding an overloaded method or adding a `private` field does not become valid merely because external code does not access that member directly.

## 4. Example: Changing Implementation While Preserving Schema

Suppose the original class:

~~~java
package com.example.billing;

public class PriceCalculator {
    public int total(int unitPrice, int quantity) {
        return unitPrice * quantity;
    }
}
~~~

A replacement version can fix the calculation while keeping:

- Class name `com.example.billing.PriceCalculator`.
- Superclass and interfaces.
- Method name `total`.
- Parameter types `int, int`.
- Return type `int`.
- Class and method modifiers.
- List of fields and methods.

Example of replacing the method body to validate inputs:

~~~java
public int total(int unitPrice, int quantity) {
    if (unitPrice < 0 || quantity < 0) {
        throw new IllegalArgumentException("Negative input");
    }
    return unitPrice * quantity;
}
~~~

The key point is changing the implementation inside the method without changing the name, descriptor, or class structure. If overflow detection is needed, corresponding logic can be added, but it must use APIs appropriate for the target JDK version.

## 5. Why Does the JVM Disallow Adding Fields or Methods?

An object may have been created long ago and be in use by many threads. The JVM has already allocated memory according to the class layout at the time the definition was loaded. If redefining added an instance field, the JVM would have to change the layout of every existing object or create complex access rules for old and new objects.

Adding/removing methods can also affect:

- Method resolution of already compiled bytecode.
- Call sites, reflection, and framework metadata.
- Override/dispatch in the inheritance hierarchy.
- Other classes already verified and linked against the current definition.

Therefore, the standard API imposes schema restrictions to maintain consistency of class identity and existing objects.

## 6. Instance and Static State Are Not Reinitialized

When redefining a class:

- Existing instances remain and preserve their current state.
- Current static field values are preserved.
- The class initializer `<clinit>` is not re-run merely due to redefinition.
- Constructors are not re-invoked on existing instances.

For example, if `PriceCalculator` has a static counter, redefining a method does not automatically reset the counter to its initial value. If the new logic requires changing state, design an explicit migration API and execute it via controlled application code.

Do not use class redefinition as a way to reset singletons or reconstruct object graphs.

## 7. Running Stack Frames

If a thread is executing a method of the class at the time of redefinition, the active frame continues running the old bytecode. New invocations of the method after redefinition is applied will use the new implementation.

This means that for a short period of time, the same class may have:

- Running frames from the previous implementation.
- New method calls entering the subsequent implementation.

Applications should not assume all threads switch to the new implementation at the exact same logical point in time. When a behavioral change affects invariants or protocols, coordinate rollout at the application level, such as stopping new requests, waiting for old tasks to finish, and then redefining.

## 8. How Do Redefine and Retransform Differ?

Instrumentation has two related but non-identical mechanisms:

| Mechanism | API | Purpose |
| --- | --- | --- |
| Redefinition | `redefineClasses()` | Directly supplies new bytecode for loaded classes |
| Retransformation | `retransformClasses()` | Asks the JVM to recreate the definition of loaded classes through the transformer pipeline under retransformation rules |

Redefinition has existed since Java 5. Retransformation and its corresponding capability were added in Java 6.

With retransformation, the JVM re-runs transformers registered as retransformation-capable; inputs and results of transformers that do not support retransformation are handled according to API rules. Agents should not assume this is an operation that invokes all transformers identically from scratch.

Both mechanisms are subject to class structural change restrictions. Choose the API by goal:

- Have replacement bytecode ready and want to apply it directly: consider redefine.
- Want the JVM to re-run the transformer pipeline for loaded classes: consider retransform.

## 9. Declaring Capabilities in the Manifest

An agent that wants to redefine classes must request the capability in its manifest:

~~~text
Manifest-Version: 1.0
Premain-Class: com.example.agent.PatchAgent
Can-Redefine-Classes: true
~~~

An agent that wants to retransform classes must request the corresponding capability:

~~~text
Manifest-Version: 1.0
Premain-Class: com.example.agent.PatchAgent
Can-Retransform-Classes: true
~~~

Declare only the capabilities actually needed. Capabilities must be requested when the JVM loads the agent; they cannot be arbitrarily enabled after `premain` has run.

## 10. Checking Capabilities and Modifiable Classes

Before performing the operation, check capability and class modifiability:

~~~java
import java.lang.instrument.Instrumentation;

static void checkRedefinition(
        Instrumentation instrumentation,
        Class<?> targetClass) {

    if (!instrumentation.isRedefineClassesSupported()) {
        throw new UnsupportedOperationException(
                "JVM does not support class redefinition");
    }

    if (!instrumentation.isModifiableClass(targetClass)) {
        throw new IllegalArgumentException(
                "Target class is not modifiable: "
                + targetClass.getName());
    }
}
~~~

`isRedefineClassesSupported()` checks whether the JVM supports the capability. `isModifiableClass()` checks whether a specific class can be redefined/retransformed under the current runtime.

These two checks do not guarantee the new bytecode will be valid. The JVM still has to verify the class file and schema restrictions when executing the operation.

## 11. Example of Calling redefineClasses

`ClassDefinition` pairs a loaded `Class<?>` object with the byte array of the replacement class file:

~~~java
import java.lang.instrument.ClassDefinition;
import java.lang.instrument.Instrumentation;
import java.lang.instrument.UnmodifiableClassException;

static void redefine(
        Instrumentation instrumentation,
        Class<?> targetClass,
        byte[] replacementBytes)
        throws Exception {

    if (!instrumentation.isRedefineClassesSupported()) {
        throw new UnsupportedOperationException(
                "Redefinition is not supported");
    }
    if (!instrumentation.isModifiableClass(targetClass)) {
        throw new UnmodifiableClassException(
                targetClass.getName());
    }

    ClassDefinition definition =
            new ClassDefinition(targetClass, replacementBytes);
    instrumentation.redefineClasses(
            new ClassDefinition[] { definition });
}
~~~

`replacementBytes` must be the bytecode of the exact corresponding class, with a binary name matching `targetClass` and satisfying schema constraints. In a real application, obtain bytecode from a verified artifact; do not accept arbitrary class bytes from requests or untrusted sources.

The example uses `throws Exception` to focus on the main API. Production code should specifically handle `ClassNotFoundException`, `UnmodifiableClassException`, artifact read errors, and format/verification errors.

## 12. Possible Errors

| Error | Common Cause | How to Handle |
| --- | --- | --- |
| `UnsupportedOperationException` | JVM does not support capability or capability was not requested | Check manifest and support flag |
| `UnmodifiableClassException` | Class is not allowed to be modified in this runtime | Check `isModifiableClass()` and class kind |
| `ClassFormatError` | Replacement bytecode has invalid format | Check class file and compiler target |
| `VerifyError` | Bytecode fails the verifier | Check stack map/frames and type flow |
| `NoClassDefFoundError` | Bytecode references a type absent from the runtime | Check dependencies and class loader |
| `ClassNotFoundException` | Class identified in definition cannot be found as requested | Check class identity and artifact |
| `LinkageError` | New definition conflicts with existing linkage state | Compare schema and dependencies |
| `IllegalArgumentException` | Invalid argument, class definition, or class set | Check each `ClassDefinition` |

When a call to redefine multiple classes fails, do not design the application assuming part of the classes were updated. The API applies the set of definitions as one operation; if it fails, treat it as a failed update and verify state with appropriate tools/runtime.

## 13. Multiple Class Sets and Consistency

`redefineClasses()` takes an array of `ClassDefinition`. This is useful when multiple classes have method body changes that need to be applied in a single operation.

Before submitting the array:

- Confirm each class supports modification.
- Confirm each class's bytecode matches its exact binary name.
- Check dependency relationships among the classes.
- Keep each class's schema compatible.
- Test the entire set of classes in an equivalent runtime.

Do not split an interdependent logic change across multiple separate redefinitions if the application could observe intermediate state. Although the API operation has set-application semantics, it does not replace business transactions or coordination between threads.

## 14. Which Classes Are Usually Unmodifiable?

Certain kinds of classes cannot be redefined in many runtimes, such as:

- Primitive classes.
- Array classes.
- Classes that the JVM reports as not modifiable.
- Certain foundational classes or special classes excluded by the implementation.

Do not hardcode a list of prohibited classes by guesswork. Use `isModifiableClass()` on the exact target JVM and handle the unsupported case.

## 15. Transformers and Schema Restrictions

`ClassFileTransformer` can transform bytecode when a class is loaded. For a class not yet defined for the first time, a transformer can construct the class file per the agent's design, provided the bytecode is valid and passes the verifier.

For an already loaded class, retransformation/redefinition is subject to strict schema restrictions. A transformer may work at load-time yet fail when re-invoked for a loaded class if it attempts to add fields or methods.

Therefore:

- Separate load-time transformation logic from retransformation logic if needed.
- Register a retransformation-capable transformer only when needed.
- Do not assume a transformer can add fields to an already loaded class.
- Test new class loading, redefine, and retransform separately.

## 16. Design Strategies When Adding State or Methods Is Needed

If a fix needs to add fields or methods, revisit the design rather than trying to bypass redefinition limits:

- Place new state in an external registry, such as a map keyed by object identity, if lifecycle and memory retention are controlled.
- Use a new collaborator/service and route calls through an already existing API.
- Create a new class version and gradually migrate instantiation sites to that version.
- Restart the process under a controlled rollout if schema changes are mandatory.

An external registry outside objects can cause memory leaks if it holds strong references to dead objects. If using `WeakHashMap`, understand key equality/hashCode and semantics; do not use this solution as an automatically safe approach for every object.

For major structural changes, deploying a new version of the application and restarting is usually easier to control than attempting to hot-redefine.

## 17. Safety Workflow Before Redefining

1. Identify the target class and binary name.
2. Check redefine capability and `isModifiableClass()`.
3. Obtain new bytecode from a reviewed artifact and verify its digest.
4. Compare old/new schema: fields, methods, descriptors, modifiers, superclass, and interfaces.
5. Check verifier, dependencies, and compatibility on the target JDK.
6. Execute in staging with a representative workload.
7. Determine how to handle in-flight requests/frames and current state.
8. Monitor exceptions, latency, linkage errors, and behavior after applying.
9. On failure, keep the process in a safe state per runbook; do not try falling back to unapproved bytecode.

Redefinition is a sensitive runtime operation. Only allow verified agents to perform it, restrict target classes/packages, and record the release ID of replacement bytecode.

## 18. Common Mistakes

| Mistake | Why It Is Wrong | How to Handle |
| --- | --- | --- |
| Adding a private field then redefining | A new field still alters the schema | Use external state or release a new class version |
| Adding an overloaded method | This is a method schema change | Keep existing signatures or restart with a new artifact |
| Changing the return type | The method descriptor changes | Create a new API version |
| Changing superclass/interfaces | Alters type relationships and dispatch | Deploy a new class version |
| Assuming static initializer re-runs | Redefinition does not reinitialize the class | Design separate state migration |
| Assuming running frames switch immediately to new bytecode | Active frames continue old bytecode | Coordinate request draining or accept controlled transition |
| Skipping `isModifiableClass()` | Some classes cannot be modified | Check beforehand and handle unsupported cases |
| Using redefine when wanting to re-run transformers | The two APIs have different semantics | Choose `retransformClasses()` when the transformer pipeline is needed |
| Treating load-time and retransformation transformers identically | Schema limits for loaded classes differ from loading classes | Test each lifecycle separately |
| Believing redefine is an application-wide rollback | The API only affects class definitions inside the JVM | Have previous artifact/version and a rollback runbook |

## 19. Self-Check Exercises

### Exercise 1: Replacing a method body

Can a method's implementation be replaced while keeping its name, parameters, and return type unchanged?

**Answer:** Yes, if the bytecode is valid, the class is modifiable, and the JVM supports redefinition.

### Exercise 2: Adding a field

Why is adding a private field still not allowed during redefinition?

**Answer:** Fields are part of the class schema. Private access does not make changing layout/state valid.

### Exercise 3: Static initializer

Does redefining a class re-run `<clinit>` and reset static fields?

**Answer:** No. Current static values are preserved and the class initializer does not automatically re-run.

### Exercise 4: Active frame

Which bytecode will a thread currently running a method at the time of redefinition use to complete that frame?

**Answer:** The active frame continues with the old bytecode; new calls after applying use the new implementation.

### Exercise 5: Redefine vs. retransform

When should retransform be chosen instead of redefine?

**Answer:** When you want the JVM to re-run the retransformation-capable transformer pipeline for loaded classes.

### Exercise 6: Capability

The manifest does not request `Can-Redefine-Classes: true`. Can the agent enable this capability on its own in premain?

**Answer:** No. The capability must be requested when the JVM loads the agent and the runtime must support it.

### Exercise 7: Modifiable class

Which API should be checked before modifying a specific class?

**Answer:** `Instrumentation.isModifiableClass(targetClass)`, along with `isRedefineClassesSupported()` or `isRetransformClassesSupported()` depending on the operation.

### Exercise 8: Needing to add state

A fix needs to add a field to store new state. What is the appropriate approach?

**Answer:** Use external state with controlled lifecycle, a new collaborator/API, or release a new class version and perform a planned restart.

## 20. Reference Material

- [Java SE 25 API — Instrumentation](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/Instrumentation.html): redefineClasses, retransformClasses, capability, and class modification limits.
- [Java SE 25 API — ClassDefinition](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/ClassDefinition.html): pair of a loaded class and new definition bytecode.
- [Java SE 25 API — UnmodifiableClassException](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/UnmodifiableClassException.html): class that cannot be redefined or retransformed.
- [Java SE 25 API — ClassFileTransformer](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/ClassFileTransformer.html): transformer contract and retransformation.
- [JVMTI Specification — RedefineClasses](https://docs.oracle.com/en/java/javase/25/docs/specs/jvmti.html#RedefineClasses): structural and behavioral restrictions of class redefinition.

**Key takeaway:** Redefinition allows changing implementations while preserving the class schema. Do not add, remove, or rename fields/methods; do not change descriptors or inheritance relationships. Existing instance and static state are preserved, and running frames continue old bytecode. Check capability, modifiability, and verified bytecode before applying.
