# Resolution and Turning Symbolic References into Runtime Links

In a class file, bytecode typically does not contain machine addresses of the classes, fields, or methods it uses. Instead, bytecode references entries in the **constant pool**. These entries store class names, member names, and descriptors in symbolic form (symbolic references). When a class is loaded and linked, the JVM must determine which actual runtime type or member that reference points to. This process is called **resolution**.

Resolution is part of linking. It connects information in the class file with classes and members already loaded by the JVM, while also checking conditions such as class kind, member existence, and access permissions. If the compile-time library differs from the runtime library, a symbolic reference may no longer be valid and cause errors such as `NoSuchMethodError`, `NoSuchFieldError`, or `IncompatibleClassChangeError`.

Understanding resolution helps you read the constant pool, analyze library compatibility errors, explain the impact of class loaders, and distinguish class loading, linking, and initialization from method dispatch.

## 1. What Is a Symbolic Reference?

Suppose an application has two classes:

~~~java
package com.example;

public class PriceService {
    public long calculate(long amount, int taxPercent) {
        return amount + amount * taxPercent / 100;
    }
}
~~~

~~~java
package com.example;

public class Checkout {
    public long total(PriceService service, long amount) {
        return service.calculate(amount, 8);
    }
}
~~~

When compiling `Checkout`, the compiler records a reference to the `calculate` method in the constant pool. That reference describes:

- Owning class: `com/example/PriceService`.
- Method name: `calculate`.
- Descriptor: `(JI)J`, meaning it takes `long`, `int` and returns `long`.

A `CONSTANT_Methodref` entry links `CONSTANT_Class` with `CONSTANT_NameAndType`. It does not store machine code addresses or object addresses. It is a symbolic description for the JVM to locate and verify the appropriate method during linking.

~~~mermaid
flowchart TD
    A["Bytecode invoke... #index"] --> B["CONSTANT_Methodref"]
    B --> C["CONSTANT_Class"]
    B --> D["CONSTANT_NameAndType"]
    C --> E["Internal class name"]
    D --> F["Method name"]
    D --> G["Method descriptor"]
    E --> H["Locate class in class loader namespace"]
    F --> I["Locate matching member"]
    G --> I
    H --> J["Resolved runtime type"]
    I --> K["Resolved runtime method"]
    J --> L["Link and check access permissions"]
    K --> L
~~~

Both name and descriptor must match per JVM rules. Having the same method name alone is not sufficient; overloads with different descriptors are distinct methods for bytecode linking.

## 2. Where Does Resolution Sit in the Linking Process?

The class lifecycle is typically described through three major phases:

1. **Loading:** the JVM finds the bytecode representation and creates the runtime representation of the class.
2. **Linking:** the JVM verifies, prepares, and resolves references.
3. **Initialization:** the JVM executes the class's static initializers.

Within linking, there are three conceptual steps:

- **Verification:** checks class file structure and bytecode validity.
- **Preparation:** allocates structures for static variables and assigns default values by type.
- **Resolution:** converts symbolic references in the runtime constant pool into links to the corresponding runtime class, field, method, or type.

~~~mermaid
flowchart TD
    A["Class file"] --> B["Loading"]
    B --> C["Linking"]
    C --> D["Verification"]
    D --> E["Preparation"]
    E --> F["Resolution"]
    F --> G["Initialization"]
    G --> H["Use class and members"]
~~~

This is a logical presentation. The JVM specification permits some resolution work to be performed eagerly or deferred until needed. Therefore, not every symbolic reference is necessarily resolved as soon as the class loader finishes reading a class file.

### Resolution Does Not Equal Initialization

Resolution determines which class or member a symbolic reference points to. Initialization executes the class's static initializers. The two operations are related yet distinct:

- The JVM can load and resolve a class without having run its static initializers yet.
- An active-use instruction such as `new`, `getstatic`, `putstatic`, or `invokestatic` can trigger initialization according to Java rules.
- A class literal like `PriceService.class` or type checking does not equate to running static initializers.

When investigating errors, distinguish resolution errors like `NoSuchMethodError` from errors inside static initializers like `ExceptionInInitializerError`.

## 3. Runtime Constant Pool

Each class or interface has a runtime constant pool in its runtime representation. The runtime constant pool is constructed from the class file's constant pool when the class or interface is created in the JVM.

The runtime constant pool holds information needed for execution, including:

- Primitive and string constants.
- Symbolic references to classes, interfaces, fields, and methods.
- Method handle and method type information.
- Dynamic constants and dynamic call sites.

During resolution, the JVM may replace or supplement linking state for reference entries. Details of how caches, pointers, or resolved structures are stored are implementation-dependent. You should not treat constant pool indices in a class file as stable runtime addresses.

Example of an instruction:

~~~text
invokevirtual #18
~~~

`#18` is the index of an entry in the constant pool of the class containing the bytecode. That entry might be a `CONSTANT_Methodref`, describing the class, name, and descriptor of the method to call. The JVM resolves this reference according to the class loader and method resolution rules.

## 4. How Does the JVM Resolve Class References?

A `CONSTANT_Class` contains the internal name of a class or array type. When resolution is needed, the JVM determines the corresponding type within the namespace of the class loader associated with the referencing class.

Example:

~~~text
CONSTANT_Class
  name = "com/example/PriceService"
~~~

The JVM needs to identify which `com.example.PriceService` class is defined in that class loader context. The process may ask the class loader to load the class if it has not been loaded yet. If the class cannot be found or validly defined, resolution fails.

### 4.1. Class Identity Depends on the Class Loader

In Java, two classes with the same binary name but defined by two different class loaders can be two distinct runtime types.

You can think of a class's identity as the pair:

~~~text
(binary name, defining class loader)
~~~

For example, two plugins may both contain `com.example.PluginConfig`. If each plugin is loaded by a separate defining class loader, the two `PluginConfig` types are not automatically compatible with each other simply because their names match.

This is very important in application servers, plugin systems, hot reload, and environments running multiple library versions. A cast failure or `ClassCastException` may display the same class name on both sides while having different class loaders.

### 4.2. Initiating Loader and Defining Loader

The class loader that calls `loadClass` and initiates the class lookup process is called the initiating loader. The class loader that actually creates the runtime definition of the class via `defineClass` is called the defining loader.

Due to delegation, a child loader may ask its parent loader to load a class. In that case, the child loader is the initiating loader while the parent loader is the defining loader. Distinguishing these two roles helps explain why a class requested from a plugin ends up defined by a shared loader.

### 4.3. Constraints Between Class Loaders

The JVM has loading constraints to ensure types used across method boundaries are compatible under class identity rules. For instance, two loaders may need to agree that the parameter type `com.example.Message` of a method resolves to the same runtime definition.

If loaders define the same type name in a way that violates this constraint, the JVM may throw `LinkageError`. This mechanism prevents bytecode from being linked against inconsistent type definitions.

## 5. Resolving Field References

A `CONSTANT_Fieldref` consists of:

- `class_index`: the class or interface named in the symbolic reference.
- `name_and_type_index`: the field name and field descriptor.

The JVM searches for the field by name and descriptor, starting from the referenced class. The search rules are not limited strictly to fields declared directly in that class.

General procedure:

1. If the current class declares a field with a matching name and descriptor, select that field.
2. Otherwise, search direct superinterfaces and their superinterfaces according to resolution rules.
3. If still not found, continue searching the superclass.
4. If no matching field exists, throw `NoSuchFieldError`.

The complete order and rules are specified in the JVM specification; the outline above helps visualize searching across classes, interfaces, and superclasses.

Example:

~~~java
interface HasCode {
    int CODE = 7;
}

class BaseRecord {
    protected long id;
}

class OrderRecord extends BaseRecord implements HasCode {
}
~~~

When bytecode references `OrderRecord.id:J`, the JVM can resolve the field declared in `BaseRecord`. When referencing `OrderRecord.CODE:I`, the search can find the field declared in superinterface `HasCode`.

### Field Resolution and Access

After locating the field, the JVM must also check access permissions and compatibility with the opcode used:

- Private fields can only be accessed according to JVM access rules.
- Accessing a static field with an instance opcode or vice versa can cause `IncompatibleClassChangeError`.
- If the field does not exist with the exact name and descriptor, `NoSuchFieldError` can occur.
- If the field exists but access is not permitted, `IllegalAccessError` can occur.

Resolution finds the member from the symbolic reference; the `getfield`, `putfield`, `getstatic`, or `putstatic` opcode performs the corresponding runtime operation.

## 6. Resolving Class Method References

A `CONSTANT_Methodref` describes a method of a class. The JVM uses the class name, method name, and method descriptor to find the matching method.

General procedure for a class:

1. Check whether the referenced class is a valid class as required by Methodref.
2. Look for a method declared directly in the class with a matching name and descriptor.
3. If absent, search up the superclass chain.
4. If still not found, consider maximally-specific methods in superinterfaces per JVM rules.
5. If no valid method is found, resolution fails, typically with `NoSuchMethodError`.

Example:

~~~java
class Parent {
    Number value() {
        return 1;
    }
}

class Child extends Parent {
}
~~~

If bytecode references `Child.value:()Ljava/lang/Number;`, the JVM can find the method inherited from `Parent`.

### 6.1. Method Resolution Is Not Method Dispatch

This is a very important distinction:

- **Method resolution** determines which declared method a symbolic reference in the constant pool points to.
- **Method selection/dispatch** determines which implementation is executed for a specific receiver when running an instance call.

Example:

~~~java
class Animal {
    void speak() {
        System.out.println("Animal");
    }
}

class Cat extends Animal {
    @Override
    void speak() {
        System.out.println("Cat");
    }
}

Animal animal = new Cat();
animal.speak();
~~~

The symbolic reference is compiled based on the declared type `Animal` and method descriptor `()V`. When executing `invokevirtual`, the JVM selects the overriding implementation matching the actual runtime class of the receiver, so the result is `Cat`.

Resolution does not vary per object instance. Dispatch examines the runtime class of the receiver. JIT optimizations or call inlining do not alter these semantic rules.

## 7. Resolving Interface Method References

A `CONSTANT_InterfaceMethodref` describes a method referenced through an interface. The JVM identifies the interface and looks up the method according to interface method resolution rules.

General procedure:

1. Check that the referenced type is indeed an interface.
2. Look for a method declared directly in the interface with the corresponding name and descriptor.
3. If absent, certain public instance methods of `java.lang.Object` may be found per specification rules.
4. If still absent, consider maximally-specific methods in superinterfaces.
5. If no matching method exists, resolution may fail with `NoSuchMethodError`.

Example:

~~~java
interface Identifiable {
    String id();
}

class User implements Identifiable {
    @Override
    public String id() {
        return "u-100";
    }
}

static String readId(Identifiable value) {
    return value.id();
}
~~~

The bytecode of `readId` typically uses `invokeinterface`. The symbolic reference describes `Identifiable.id:()Ljava/lang/String;`; when executed with a `User`, the JVM selects the `User.id()` implementation.

### Default Methods and Interface Conflicts

Interfaces can declare default methods. If multiple superinterfaces provide methods with the same signature, maximally-specific rules determine which method can be used. If multiple default methods cannot be disambiguated by the rules, the implementing class may need to override the method to resolve the conflict.

When analyzing errors related to default methods, examine the entire interface inheritance hierarchy and methods declared in the implementing class, rather than looking for a method name in just a single interface.

## 8. Access Permissions Are Part of Linking

Finding a member does not mean the calling code is permitted to access that member. The JVM performs access checks based on access flags, class relationships, runtime packages, modules, and specification rules.

Common access levels:

- `public`: broadly accessible if other relevant conditions are met.
- `protected`: has package-based and inheritance-based access rules.
- package-private: depends on sharing the same runtime package.
- `private`: accessible only within the scope allowed by private access rules, including nestmate mechanisms in modern Java.

A runtime package is not determined solely by the package name string. The class definition and class loader also play a role. Two classes with the same package name but defined by different loaders do not automatically belong to the same runtime package.

If a reference resolves to a member but access permission is invalid, the JVM may throw `IllegalAccessError`. With the module system, an unexported package or unread module can also affect accessibility and lead to linkage or access errors depending on the call path.

## 9. Checking Compatibility Between Opcode and Member

Bytecode invokes members using opcodes tailored to the member kind. If an API changes between compile time and runtime, an opcode in bytecode may no longer be compatible with the loaded definition.

For example, an application is compiled when a method is an instance method:

~~~java
class Config {
    public String name() {
        return "default";
    }
}
~~~

Later, the runtime library changes the method to static:

~~~java
class Config {
    public static String name() {
        return "default";
    }
}
~~~

Old bytecode may use `invokevirtual`, while the new runtime definition is static. This incompatibility can result in `IncompatibleClassChangeError`.

Similar changes can occur when:

- A class is changed into an interface or an interface into a class.
- A static field is changed into an instance field or vice versa.
- A static method is changed into an instance method or vice versa.
- A method is removed or its descriptor is changed.
- Access visibility is narrowed.
- Default method changes introduce a conflict.

Therefore, checking API names visually is not enough. You must compare descriptors, access flags, class/interface kinds, and caller bytecode.

## 10. Method Handles and Resolution

The constant pool can contain `CONSTANT_MethodHandle` and `CONSTANT_MethodType`. A method handle is a typed reference to an operation on a field or method, while a method type describes the type signature of a call.

A method handle constant has:

- `reference_kind`: the kind of operation, such as get field, invoke virtual, invoke static, invoke special, or invoke constructor.
- `reference_index`: a reference to an appropriate Fieldref, Methodref, or InterfaceMethodref.

When the JVM resolves a method handle, it checks the reference kind, target member, access permissions, and compatibility between the reference kind and the member. If invalid, resolution can trigger the corresponding linkage error.

Method handles are widely used in `java.lang.invoke`, lambdas, method references, dynamic language runtimes, and frameworks needing dynamic typed method invocation.

## 11. invokedynamic and Bootstrap Methods

`invokedynamic` is a mechanism for a class file to describe a dynamically linked call site. Unlike `invokevirtual` or `invokeinterface`, the JVM does not simply look up a method via traditional dispatch rules; it calls a bootstrap method to produce a `CallSite` matching the call site's descriptor.

General process:

1. Bytecode contains `invokedynamic` pointing to `CONSTANT_InvokeDynamic`.
2. That entry references a `BootstrapMethods` entry and a `NameAndType`.
3. The JVM resolves the bootstrap method's method handle along with bootstrap arguments.
4. The JVM invokes the bootstrap method with lookup information, call site name, method type, and bootstrap arguments.
5. The bootstrap method returns a `CallSite` whose target is compatible with the method type.
6. The JVM links the call site; subsequent invocations use the linked target according to the CallSite's rules.

~~~mermaid
flowchart TD
    A["invokedynamic #index"] --> B["CONSTANT_InvokeDynamic"]
    B --> C["BootstrapMethods entry"]
    C --> D["Bootstrap method handle"]
    C --> E["Bootstrap arguments"]
    B --> F["NameAndType: name + descriptor"]
    D --> G["Invoke bootstrap method"]
    E --> G
    F --> G
    G --> H["CallSite"]
    H --> I["Target MethodHandle"]
    I --> J["Subsequent call site invocations"]
~~~

### Example: Lambdas

~~~java
Runnable task = () -> System.out.println("run");
task.run();
~~~

The compiler may represent lambda creation using `invokedynamic`. The bootstrap method typically involves `LambdaMetafactory`, which receives a method handle to the lambda body and produces an appropriate call site. Specific bytecode implementation details depend on the compiler and JDK version.

### Example: String Concatenation

Since Java 9, `javac` often uses `invokedynamic` and `StringConcatFactory` for many string concatenation expressions. Inspecting with `javap -v` reveals `InvokeDynamic` entries with bootstrap methods rather than the older pattern of `StringBuilder` instruction chains.

If the bootstrap method fails, the JVM may report `BootstrapMethodError`. The root error may lie in the bootstrap method, bootstrap arguments, or target call site creation.

## 12. CONSTANT_Dynamic

`CONSTANT_Dynamic` (often called condy) represents a constant computed or resolved dynamically via a bootstrap method. It is similar to `invokedynamic` in using a bootstrap method, except the result is a constant value whose type is described by a field descriptor, rather than a call site.

General process:

1. Bytecode references a `CONSTANT_Dynamic`.
2. The JVM locates the bootstrap method and bootstrap arguments.
3. The bootstrap method is invoked to produce the value.
4. The returned value must be compatible with the type described by the descriptor.
5. The resolved result is cached for subsequent references according to JVM rules.

Condy allows compilers and runtimes to represent complex constants, defer value creation until needed, and reuse resolved results.

## 13. Eager Resolution and Lazy Resolution

The JVM specification allows implementations to perform resolution eagerly or defer it until a symbolic reference is actually used, provided observable behavior still conforms to specification rules.

For example:

- One JVM may resolve certain references when linking the class.
- Another JVM may resolve a method reference only when bytecode first invokes that method.
- A dynamic constant or dynamic call site typically only needs bootstrapping when requested for the first time.

Consequently, an error may surface at the moment the application enters a specific code path. However, you should not rely on the internal resolution order or timing of a particular JVM as an application contract.

If resolution fails, the JVM throws a linkage error at the execution point that directly or indirectly uses that symbolic reference. Linkage errors are typically subclasses of `LinkageError`.

## 14. Common Resolution and Linkage Errors

| Error | Meaning | Common Causes |
|---|---|---|
| `NoClassDefFoundError` | The JVM could not find/define a required class during linking or usage | Missing runtime class, class loader cannot find the class, or earlier class initialization failed. |
| `NoSuchFieldError` | Field not found by name and descriptor | Runtime library version removed the field or changed the field type. |
| `NoSuchMethodError` | Method not found by name and descriptor | API removed, signature changed, or runtime loaded a different JAR version. |
| `IncompatibleClassChangeError` | Class/interface structure or member kind is incompatible with bytecode | Static/instance changed, class/interface changed, or incompatible inheritance hierarchy. |
| `IllegalAccessError` | Member exists but calling code lacks access permission | Access visibility, runtime package, or module access changed. |
| `AbstractMethodError` | Runtime call could not find a suitable concrete implementation | Implementing class no longer matches the interface/superclass the caller compiled against. |
| `BootstrapMethodError` | Bootstrap method of condy or invokedynamic failed | Bootstrap threw an error, returned wrong type, or created an invalid call site. |
| `VerifyError` | Bytecode did not pass verification | Malformed bytecode or incompatible with linked types/references. |

### ClassNotFoundException and NoClassDefFoundError

These two errors are often confused:

- `ClassNotFoundException` is a checked exception, typically thrown when an application calls an explicit class-loading API such as `Class.forName(name)` or `ClassLoader.loadClass(name)` and the class cannot be found.
- `NoClassDefFoundError` is a `LinkageError`, which can appear when the JVM needs a class during linking or execution but cannot define that class. It can also appear after a class previously failed during initialization.

When encountering `NoClassDefFoundError: Could not initialize class ...`, look for the first error inside the static initializer, typically an `ExceptionInInitializerError`, rather than checking only the classpath.

## 15. Example Error from Library Version Mismatch

Suppose version 1 of a library contains:

~~~java
package com.example.lib;

public class Formatter {
    public String format(String value) {
        return "[" + value + "]";
    }
}
~~~

The application is compiled against this version:

~~~java
import com.example.lib.Formatter;

public class Client {
    public static void main(String[] args) {
        System.out.println(new Formatter().format("hello"));
    }
}
~~~

Later, version 2 of the library removes `format(String)` or changes its descriptor to `format(Object)`. The old application still contains the symbolic reference:

~~~text
com/example/lib/Formatter.format:(Ljava/lang/String;)Ljava/lang/String;
~~~

When running with version 2, the JVM cannot find a method matching the name and descriptor. The result can be `NoSuchMethodError`.

Diagnostic workflow:

1. Identify the actual JAR loaded at runtime.
2. Run `javap -classpath ... -s -p com.example.lib.Formatter` to inspect the descriptor in the running library.
3. Run `javap -v -p Client` to inspect the Methodref compiled into the client.
4. Compare the internal class name, method name, and descriptor.
5. Check the dependency tree, classpath/module path, and class loaders.

This is a binary compatibility error: caller code was compiled against one API structure, while runtime supplies another.

## 16. Class Loaders and Resolution in Plugin Applications

In application servers or plugin systems, each plugin may use its own class loader. A symbolic reference is resolved in the context of the loader of the class containing the bytecode, so the same class name can resolve to different definitions.

Common issues include:

- Two plugins bundle two different versions of the same library.
- A child loader fails to delegate properly for shared APIs.
- A type is passed across plugin boundaries while both sides use different definitions.
- A class loader retains references to classes, preventing them from unloading.
- Changing class loaders causes a new symbolic reference to resolve to a different version than before.

Some design principles:

- Place shared APIs in a parent loader or shared module.
- Avoid bundling duplicate copies of types that must cross plugin boundaries.
- Clearly specify parent-first or child-first delegation as required.
- Manage plugin lifecycle and close resources before discarding a class loader.
- Log the class name alongside its defining class loader when investigating cast or linkage errors.

## 17. Observing Resolution and Linkage

There is no single command that shows the complete resolution state of every JVM. Combine class file inspection, class loading logs, and runtime data.

### 17.1. Using javap to Inspect Symbolic References

~~~bash
# Inspect constant pool, descriptors, attributes, and bytecode
javap -v -p -classpath app.jar com.example.Client

# Inspect descriptors of the library API
javap -s -p -classpath lib-v2.jar com.example.lib.Formatter

# Inspect caller bytecode and opcodes using symbolic references
javap -c -p -classpath app.jar com.example.Client
~~~

When reading the output:

1. Locate `invokevirtual`, `invokeinterface`, `invokestatic`, `getfield`, or related instructions.
2. Note the constant pool index referenced by the instruction.
3. Follow the Methodref/InterfaceMethodref/Fieldref.
4. Read Class, NameAndType, name, and descriptor.
5. Compare with the class file of the runtime library.

### 17.2. Tracking Class Loading with Unified Logging

On HotSpot, you can enable class loading and initialization logs:

~~~bash
java -Xlog:class+load=info,class+init=info -jar app.jar
~~~

`class+load` helps identify where classes are loaded from; `class+init` records initialization activity. These logs are not a complete record of every resolved symbolic reference, yet they are helpful for finding the exact JAR, class loader, and time a class appeared.

You can check logging tags supported by the current JVM using:

~~~bash
java -Xlog:help
~~~

Some HotSpot builds provide logging tags related to resolve or verification; tag names and detail levels depend on the version. Enable tags only after confirming they are listed by the specific runtime being investigated.

### 17.3. Checking Class Loaders and JFR

On HotSpot, `jcmd` provides useful diagnostic commands:

~~~bash
jcmd -l
jcmd <pid> VM.classloader_stats
jcmd <pid> VM.command_line
~~~

`VM.classloader_stats` can show class loader counts, class counts, and related statistics. Supported command names depend on the JDK version; run `jcmd <pid> help` to see available commands.

Java Flight Recorder can record class load, class define, and class unload events along with timestamps, loader, or class source details depending on the version. JFR is helpful for correlating class loading activity with the timing of an error, though it does not replace reading the constant pool and descriptors when identifying the exact failing symbolic reference.

## 18. Resolution Error Investigation Checklist

When encountering a `LinkageError`, collect evidence in order:

1. **Record the root error:** full exception type, message, and first stack trace.
2. **Identify the caller:** the class and method containing bytecode using the symbolic reference.
3. **Read the constant pool:** class name, member name, and descriptor of the reference.
4. **Identify the runtime class:** actual JAR/module path and defining class loader.
5. **Compare the API:** verify whether the runtime member has the same descriptor, static/instance kind, and access permissions.
6. **Check namespaces:** if multiple class loaders exist, determine which loader defines each type.
7. **Distinguish initialization:** if the error is `ExceptionInInitializerError` or `NoClassDefFoundError: Could not initialize class`, look for the root cause inside the initializer.
8. **Check dynamic linkage:** if the error is `BootstrapMethodError`, inspect the bootstrap method and nested cause.

Do not randomly swap JARs or clear caches before identifying which symbolic reference is mismatched. Doing so can mask dependency bugs or create a new version combination that is hard to reproduce.

## Takeaways

Resolution turns symbolic references in the constant pool into runtime links to classes, fields, methods, method handles, or call sites. This process relies on names, descriptors, class/interface kinds, class loaders, and access permissions. Resolution differs from initialization; method resolution also differs from dispatch based on the receiver's actual runtime class.

When bytecode runs with a different library version, a reference that was valid at compile time can fail at runtime. Read the constant pool index, trace the internal name and descriptor, determine the defining class loader, and compare against the actual loaded definition. Combining `javap`, unified logging, `jcmd`, JFR, and stack traces helps isolate linkage errors on solid evidence.
