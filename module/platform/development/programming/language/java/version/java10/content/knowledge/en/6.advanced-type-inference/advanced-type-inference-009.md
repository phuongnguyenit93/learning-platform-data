# Generic Types in Debug Info vs. Erased Types in Bytecode (Java 10+)

## 1. The Issue to Understand

In Java 10 and above, you can write:

```java
var names = new java.util.ArrayList<String>();
```

The compiler knows `names` has **static type `ArrayList<String>`**. IDEs and debuggers can display the type with the `String` generic parameter. However, when reading the **bytecode used for execution**, you may only see the type `java/util/ArrayList` and a `get` call returning `Object`. These two observations **do not contradict each other**:

- **In source code and at compile time:** Java checks generic type parameters such as `String`. `var` receives the static type of the initializer expression; type checking remains complete.
- **In descriptors and bytecode instructions executed by the JVM:** Java uses **type erasure** (removing type parameters). `ArrayList<String>` and `ArrayList<Integer>` both use the same runtime class `ArrayList`.
- **In optional metadata of the `.class` file:** the compiler can store a **generic signature** so debuggers and analysis tools further understand the declared type, even though bytecode instructions still use erased types. Two commonly seen attributes are `LocalVariableTable` and `LocalVariableTypeTable`; additionally there is the `Signature` attribute for class, field, and method declarations.

This lesson focuses on the differences between **the type Java infers for `var`**, **type information for debugging**, and **the types bytecode/the JVM use at execution time**. All of these mechanisms still apply in Java today.

## 2. `var` and Generics Are Still Statically Type-Checked

`var` is **local-variable type inference** syntax—not `Object`, not dynamic typing, and it does not turn off the generic type system. Example:

```java
var strings = new java.util.ArrayList<String>(); // ArrayList<String>
strings.add("Java");                              // Valid
// strings.add(100);                              // Compile error: not a String
```

In this example, the compiler knows `strings` is `ArrayList<String>` from `new ArrayList<String>()`. The line `add(100)` is rejected even before the program runs.

If the right-hand side is a generic method, `var` receives the **static return type of the call**:

```java
var languages = java.util.List.of("Java", "Kotlin"); // List<String>
var first = languages.get(0);                       // String
```

The `List.of` call infers the `String` element type from its arguments; `var languages` receives `List<String>`, and then `var first` receives `String` from `languages.get(0)`.

Another situation:

```java
var items = new java.util.ArrayList<>(); // ArrayList<Object>
items.add("Java");
items.add(10);
```

Here the diamond `<>` lacks sufficient context for the element type and the constructor has no arguments, so `Object` is inferred. This is **not a raw type**; `ArrayList<Object>` is still a generic type with a concrete type argument. One must not mistakenly explain that Java ignores generic type parameters on every variable using `var`.

## 3. What Does Type Erasure Do in Bytecode?

Per the Java specification, *type erasure* maps parameterized types to types without type parameters in execution descriptors:

| Type in Java code | Type after erasure, as used by the JVM in descriptors |
| --- | --- |
| `List<String>` | `List` |
| `ArrayList<Integer>` | `ArrayList` |
| `Map<String, Integer>` | `Map` |
| `T` where `T` has no explicit upper bound | `Object` |
| `T extends Number` | `Number` (erasure of the first bound) |

This is the rule for **execution types/descriptors**. It **does not mean** every character string describing generics disappears from the `.class` file: the compiler can still record *signature metadata* in other attributes. One must distinguish **erased descriptors** from **metadata-bearing generic signatures**.

### 3.1. The JVM does not create a separate class per element type

```java
var strings = new java.util.ArrayList<String>();
var numbers = new java.util.ArrayList<Integer>();

System.out.println(strings.getClass() == numbers.getClass()); // true
```

`strings` has static type `ArrayList<String>` and `numbers` has static type `ArrayList<Integer>`, yet both objects are instances of the same **runtime class `java.util.ArrayList`**. There are not two runtime classes named `ArrayList<String>` and `ArrayList<Integer>`.

### 3.2. The compiler may emit `checkcast`

Consider:

```java
var names = new java.util.ArrayList<String>();
names.add("Java");
var first = names.get(0); // first has type String
```

The bytecode-level signature used for `ArrayList.get(int)` returns `Object`, i.e., descriptor `(I)Ljava/lang/Object;`. To use the result with static type `String`, the compiler may emit a `checkcast java/lang/String` instruction. The concrete compiled example in a later section demonstrates this instruction appearing.

**Important point:** having a cast instruction after erasure does not make `var` dynamically typed. The compiler has already checked generics beforehand. If a program uses raw types or unchecked conversions allowing wrongly typed data into a collection, the read and cast may throw `ClassCastException` at runtime. With safely checked generic code, such errors are prevented at compile time where sufficient type information exists.

## 4. Three Places Holding Type Information in a `.class` File

To read `javap -v` output, separate these structures.

| Component | Primary information | Role |
| --- | --- | --- |
| **Descriptor** of fields/methods and bytecode instructions | Erased JVM types, e.g. `Ljava/util/List;` or `(I)Ljava/lang/Object;` | Used for method linkage, verification, and execution |
| **`LocalVariableTable` (LVT)** | Local variable name, scope by bytecode offset, slot, and descriptor, e.g. `names Ljava/util/ArrayList;` | Optional metadata for debugging tools to locate local variables |
| **`LocalVariableTypeTable` (LVTT)** | *Generic signature* info for local variables with generic/type-variable types, e.g. `names Ljava/util/ArrayList<Ljava/lang/String;>;` | Optional metadata so debuggers can see generic arguments |
| **`Signature`** | Generic signatures of declarations such as fields, methods, classes, e.g. method parameter `List<String>` | Tools and reflection can read part of the declared generic information |

**Distinguish two JVM type notations:**

- `Ljava/util/List;` is the **descriptor** of the erased reference type `java.util.List`.
- `Ljava/util/List<Ljava/lang/String;>;` is the **generic signature** containing type argument `String`.
- `L` begins a reference type description in JVM syntax, `;` ends the type; `/` separates packages in internal names. This syntax is not ordinary Java code and is not a new runtime class name.

### 4.1. `LocalVariableTable`

`LocalVariableTable` typically holds the variable name, its index in the local variable array (slot), valid range in bytecode offsets, and the variable's descriptor. For example:

```text
LocalVariableTable:
  Start  Length  Slot  Name   Signature
      9      49     1 names   Ljava/util/ArrayList;
```

The column labeled `Signature` in **`javap`'s display table** here holds the **descriptor `Ljava/util/ArrayList;`**. Do not conclude that LVT preserved `<String>` just because the column header says `Signature`.

### 4.2. `LocalVariableTypeTable`

For generic variables, the compiler can additionally record:

```text
LocalVariableTypeTable:
  Start  Length  Slot  Name   Signature
      9      49     1 names   Ljava/util/ArrayList<Ljava/lang/String;>;
```

Both entries describe the `names` variable at the corresponding range/slot, yet LVTT provides the type with the `String` parameter. Per the JVM specification, LVTT is for **generic signatures of local variables**; for variables without parameterized or type-variable types, usually only an LVT entry is present.

**These tables are optional metadata**: the compiler or build configuration may omit them. Debuggers may sometimes display less info if metadata is missing, yet the bytecode still runs according to the same Java/JVM type rules.

### 4.3. The `Signature` attribute is independent of local-variable debug info

Example declaration:

```java
static void show(java.util.List<String> words) {
    // ...
}
```

The method descriptor used by the JVM is:

```text
(Ljava/util/List;)V
```

However, the `.class` file can contain a `Signature` attribute:

```text
(Ljava/util/List<Ljava/lang/String;>;)V
```

`V` means the method returns `void`. **A method's `Signature` is not `LocalVariableTypeTable`**: it is metadata of the *method declaration*, serving tools reading generic info in class files and appropriate reflection APIs. Hence, the claim that "type erasure wipes every trace of generics from everywhere in the class file" is inaccurate.

## 5. Complete Java 17+ Program for Verification

Save the following code in **`GenericDebugDemo.java`**:

```java
import java.util.ArrayList;
import java.util.List;

public class GenericDebugDemo {
    static void show(List<String> words) {
        // Inferred static type: ArrayList<String>.
        var names = new ArrayList<>(words);

        // Inferred static type: String.
        var first = names.get(0);

        // The same result can be used under type Object.
        Object rawView = names.get(0);

        System.out.println("first=" + first.toUpperCase());
        System.out.println(
                "runtimeElement=" + rawView.getClass().getSimpleName()
        );
    }

    public static void main(String[] args) {
        show(List.of("java", "bytecode"));

        var strings = new ArrayList<String>();
        var numbers = new ArrayList<Integer>();

        System.out.println(
                "sameClass=" + (strings.getClass() == numbers.getClass())
        );
    }
}
```

Compile with **full debug info** and run:

```bash
javac -encoding UTF-8 -g GenericDebugDemo.java
java GenericDebugDemo
```

**Exact stdout output:**

```text
first=JAVA
runtimeElement=String
sameClass=true
```

Explanation:

1. `new ArrayList<>(words)` relies on the `List<String>` argument to infer type `ArrayList<String>`. `var names` keeps that static type.
2. `names.get(0)` has static type `String`; `toUpperCase()` yields `JAVA`.
3. `rawView` is declared `Object`, yet the actual object is `String`, so `getClass().getSimpleName()` prints `String`. Calling `getClass()` inspects the runtime class of the **element**, not the generic type argument of `ArrayList`.
4. The two variables `strings` and `numbers` have different generic type arguments at compile time yet share the same runtime class `ArrayList`, so `sameClass=true`.

This example uses stable Java features from Java 10 onward and runs on JDK 17+. No preview flags need to be enabled.

## 6. Using `javap` to Inspect Bytecode and Metadata

After running `javac -g`, use the standard JDK tool:

```bash
javap -v -p GenericDebugDemo
```

The `-v` option prints detailed info on the constant pool, code, descriptors, and class file attributes; `-p` shows non-public members as well. You can add `-c -l` to explicitly request instructions and variable tables, though `-v` already displays much of the corresponding info.

**Representative excerpt** from the class compiled with `javac -g` (shortened and with unrelated lines omitted; **offsets and constant pool indices may vary across JDKs/compilers**):

```text
static void show(java.util.List<java.lang.String>);
  descriptor: (Ljava/util/List;)V
  ...
  invokevirtual ... // Method java/util/ArrayList.get:(I)Ljava/lang/Object;
  checkcast     ... // class java/lang/String
  ...
  LocalVariableTable:
    Start  Length  Slot  Name   Signature
        0      58     0 words   Ljava/util/List;
        9      49     1 names   Ljava/util/ArrayList;
       18      40     2 first   Ljava/lang/String;
  LocalVariableTypeTable:
    Start  Length  Slot  Name   Signature
        0      58     0 words   Ljava/util/List<Ljava/lang/String;>;
        9      49     1 names   Ljava/util/ArrayList<Ljava/lang/String;>;
  Signature: ... // (Ljava/util/List<Ljava/lang/String;>;)V
```

Read each part in order:

- **`descriptor: (Ljava/util/List;)V`:** the JVM sees one erased `List` parameter and `void` return type; the `<String>` part is not in the descriptor.
- **`invokevirtual ... get:(I)Ljava/lang/Object;`:** the `ArrayList.get` call returns `Object` at the bytecode descriptor level.
- **`checkcast ... String`:** the compiler inserts a check/cast when converting the erased generic result into static type `String`.
- **LVT of `words` and `names`:** records only `List` and `ArrayList` in descriptors.
- **LVTT of those same variables:** contains the `String` type argument. This is the metadata source that lets debugging tools display generic types.
- **`Signature` on the method:** stores the generic signature `List<String>` of the declared parameter, **distinct from** the local variable LVTT.

In `main`, if you inspect the debug tables, you will also see `strings` and `numbers` have the same descriptor `Ljava/util/ArrayList;` yet two different signatures: `Ljava/util/ArrayList<Ljava/lang/String;>;` and `Ljava/util/ArrayList<Ljava/lang/Integer;>;`. This is a direct way to compare debug info against type erasure.

## 7. Effect of Debug Compilation Options

`LocalVariableTable` and `LocalVariableTypeTable` depend on the debug info emitted by the compiler. With **current `javac`**:

| Compile command | Local variable info in class file |
| --- | --- |
| `javac -g GenericDebugDemo.java` | Requests all debug info, including local variables; in this example LVT and LVTT will be present |
| `javac -g:vars GenericDebugDemo.java` | Requests debug info for local variables |
| `javac GenericDebugDemo.java` | Defaults to line and source file info, **does not emit full local variable info by default** |
| `javac -g:none GenericDebugDemo.java` | Emits none of the corresponding debug attributes; LVT/LVTT will not appear in this example |

Try recompiling after observing the `-g` build:

```bash
javac -encoding UTF-8 -g:none GenericDebugDemo.java
javap -v -p GenericDebugDemo
```

At this point the LVT/LVTT tables disappear from the example, yet **bytecode descriptors still use erased types**, and **the `Signature` of method `show(List<String>)` can still be present**, because the `Signature` attribute is not a local-variable debug table controlled by `-g`. This has been verified with `javac --release 17` as well.

**Do not confuse `-parameters` with `-g:vars`:** the `-parameters` option stores formal parameter names of methods/constructors for reflection; it does not replace emitting local variable debug tables. Having or omitting `-g` does not change static types in the source program or type erasure rules.

## 8. What Can Debuggers See, and What Can Reflection See?

### 8.1. When debugging a generic `var` variable

If the class was compiled with appropriate metadata, a debugger can read LVTT and display the inferred type such as `ArrayList<String>`. This is **compile-time info recorded in the `.class` file**, not proof that the JVM created a separate `ArrayList<String>` runtime class.

Display capability also depends on the debugger tool, compiler, class file attributes present, and breakpoint location. Because LVT/LVTT are optional, **you must not assume every build or every debugger displays local-variable type arguments accurately**.

### 8.2. Java reflection and generic metadata of declarations

Java reflection can read some generic signatures **declared on fields, methods, and classes**. For instance, with `show(List<String> words)` above, `Method.getGenericParameterTypes()` can report that the declared parameter is `List<String>`, thanks to the method's `Signature` metadata.

However, standard reflection APIs **have no regular API to enumerate individual local variables in a method body and query their generic types**. Generic info for local variables can be read from LVTT by debugging tools or bytecode parsers if that table is present.

Nor can you do:

```java
// Intentionally invalid example: List<String> is not reifiable at runtime.
// if (value instanceof java.util.List<String>) { ... }
```

If you only need to know whether an object is a `List`, you can check `instanceof List<?>` or `instanceof List` depending on context, yet **that does not verify the actual elements are all `String`**. The generic type `List<String>` is a static constraint; no automatic runtime check exists for the entire type parameter.

### 8.3. Why doesn't `Class.getTypeParameters()` reveal `ArrayList<String>`?

`ArrayList.class.getTypeParameters()` indicates that the `ArrayList` class **declares** a type parameter such as `E`, not whether a specific instance was created as `ArrayList<String>` or `ArrayList<Integer>`. `strings.getClass()` simply returns the `Class` object corresponding to the runtime class `ArrayList`.

Distinguish **generic declarations** (which may still have `Signature` metadata) from **generic instantiation of a runtime object** (largely erased).

## 9. Common Misconceptions and Errors

**Misconception 1: "`var` loses generic types."**  
False. `var` receives the static type of the initializer expression. For example, `var xs = new ArrayList<String>();` is still checked as `ArrayList<String>`. Erasure happens when lowering generics to bytecode, whether the source declaration uses `var` or an explicit type.

**Misconception 2: "In `javap` I only see `ArrayList`, so the compiler did not know `String`."**  
False. The `String` type already participated in compile-time checking. JVM descriptors are erased; the LVTT table can retain the `ArrayList<String>` signature for debugging.

**Misconception 3: "Metadata in LVTT makes the JVM automatically check `String` elements."**  
False. LVTT is optional metadata. The JVM executes bytecode according to descriptors and check/cast instructions; LVTT does not turn `ArrayList<String>` into a separate runtime class.

**Misconception 4: "Turning off `-g` removes all generic info from the entire class file."**  
False. `-g:none` disables debug tables, yet the `Signature` attribute on generic declarations such as `show(List<String>)` may still be emitted. Check the right kind of attribute before concluding.

**Misconception 5: "Having `checkcast` means `var` is dynamic or generics are unsafe."**  
False. `checkcast` is part of how the compiler implements type erasure and enforces type assumptions where needed. `var` itself remains statically typed syntax.

**Misconception 6: "`new ArrayList<>()` in `var` always infers `String` if strings are added later."**  
False. When the constructor has no arguments and no concrete target type, `var xs = new ArrayList<>();` typically infers `ArrayList<Object>`. To get `String`, write `new ArrayList<String>()` or `List<String> xs = new ArrayList<>();`. This is a **source-level** generic inference issue, distinct from erasure.

## 10. Practical Workflow When Analyzing Generic Issues

1. **Check the static type in source code:** what type does the expression on the right of `var` have? Does the diamond `<>` have enough context to infer the intended type argument?
2. **Compile with local variable info:** use `javac -g` or `javac -g:vars` if a debugger needs to see names/generic types of local variables.
3. **Run `javap -v -p` on the right `.class` file:** read descriptors and bytecode instructions first, and only then cross-check LVT, LVTT, and `Signature`.
4. **Read each piece of information for its actual purpose:** descriptors show the JVM type used for execution; LVTT shows generic signatures for tools; `Signature` on methods/classes/fields shows part of the generic declaration.
5. **If encountering `ClassCastException`:** inspect raw types, unchecked casts, reflection, or untyped data. Do not blame `var` alone or missing debugger metadata.
6. **When needing to communicate clear intent:** declaring `List<String> xs = new ArrayList<>();` expresses the interface type, whereas `var xs = new ArrayList<String>();` gives static type `ArrayList<String>`. Choose based on the contract and code readability.

## 11. Self-Check Questions

**Question 1.** Does `var names = new ArrayList<String>();` allow `names.add(42)`, even though bytecode contains `ArrayList` without `String`?  
**Answer:** No. Java rejects it at compile time because the static type of `names` is `ArrayList<String>`. Bytecode erasure does not eliminate source-level type checking.

**Question 2.** In `javap`, `LocalVariableTable` displays `Ljava/util/List;`, while `LocalVariableTypeTable` displays `Ljava/util/List<Ljava/lang/String;>;`. Do the two lines describe two different variables?  
**Answer:** Not necessarily. They can describe **the same variable**: LVT supplies the erased descriptor, while LVTT supplies the supplementary generic signature.

**Question 3.** Does running `javac -g:none` turn `List<String>` into `List<Object>` at compile time?  
**Answer:** No. That option only changes which debug information is emitted; static types and source generic rules do not change.

**Question 4.** Why does `ArrayList.get(int)` return `Object` at the bytecode level while `var first = names.get(0);` still has type `String`?  
**Answer:** The generic API is checked against `ArrayList<String>` at compile time; after erasure, the call has a descriptor returning `Object` and the compiler can insert `checkcast String` before using the result as `String`.

**Question 5.** Reflection can read `List<String>` on a declared method parameter, so can `getClass()` be used to discover the `String` type argument of an `ArrayList<String>` instance?  
**Answer:** No. Reflection reads generic metadata of **declarations** via `Signature` where applicable; calling `getClass()` on an instance only reveals the runtime class `ArrayList`.

## 12. Takeaways

- `var` infers the **complete static type**, including generic type parameters, from the initializer expression. Java still enforces type checking at compile time.
- **Type erasure** causes descriptors and JVM execution code to use erased types, such as `List` instead of `List<String>`; the compiler can insert `checkcast` when needed.
- **`LocalVariableTable`** holds descriptors of local variables; **`LocalVariableTypeTable`** can hold generic signatures of those same variables so debuggers understand `<String>`.
- **`Signature`** on classes, fields, and methods is a different kind of metadata that can still exist even when **`-g:none`** removes local-variable debug tables.
- Generic metadata **does not recreate a separate runtime type per type argument**. Both `ArrayList<String>` and `ArrayList<Integer>` objects share the runtime class `ArrayList`.
- When analyzing bytecode, treat **descriptors, cast instructions, and debug/signature metadata** as three complementary pieces of information, not replacements for one another.

## Official References

- OpenJDK JEP 286 — Local-Variable Type Inference (Java 10): https://openjdk.org/jeps/286
- Java Language Specification (Java SE 25), `4.6 Type Erasure and `4.7 Reifiable Types: https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html
- Java Virtual Machine Specification (Java SE 25), `4.7.13 LocalVariableTable, `4.7.14 LocalVariableTypeTable, `4.7.9 Signature: https://docs.oracle.com/javase/specs/jvms/se25/html/jvms-4.html
- Java SE 25 Tools — `javac`, options `-g`, `-g:vars`, and `-g:none`: https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html
- Java SE 25 Tools — `javap`: https://docs.oracle.com/en/java/javase/25/docs/specs/man/javap.html
