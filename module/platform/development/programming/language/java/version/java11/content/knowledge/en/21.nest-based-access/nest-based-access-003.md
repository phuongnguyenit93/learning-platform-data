# Relationship between nest-based access, nested classes, inner classes, and interfaces (Java 11+)

## 1. The problem that nest-based access solves

When learning Java, we often see that a class inside another class can access the `private` fields/methods of the enclosing class, and the enclosing class can also access the `private` members of the nested class:

```java
class Box {
    private int number = 42;

    class Reader {
        int read() {
            return number; // Valid in Java.
        }
    }
}
```

This is an **illustrative code snippet**, not a program with `main`. Access rules in the **Java language** have long permitted such valid nested-type cases. However, when compiled, `Box` and `Box.Reader` are usually **two separate class files**. At the JVM layer, `private` was originally controlled per class, so another class file could not naturally access a private member directly.

**Java 11 added JEP 181 — Nest-Based Access Control.** The JVM recognizes a group of classes/interfaces belonging to the same **nest** (*nestmates*), allowing them to access each other's private members at the bytecode layer. The Java 11+ compiler can emit direct access instructions instead of having to generate bridge methods that widen access visibility just to handle private access for nested types.

**Most important point:** nest-based access is a **JVM mechanism**, not a new modifier, and it **does not change Java source rules on access permissions**. Do not interpret "same nest" to mean you can write any invalid access syntax or automatically have an enclosing object.

This lesson clarifies the relationship between that mechanism and:

1. `static nested class` — a `static` nested member class.
2. `inner class` — especially a non-static member class that has an enclosing object.
3. `local class` and `anonymous class`.
4. `nested interface`, interfaces with private methods, and classes nested inside interfaces.
5. `Class.getNestHost()`, `getNestMembers()`, `isNestmateOf()`, together with the `NestHost`/`NestMembers` class-file attributes.

These APIs and rules still apply in modern Java. The examples use features available in Java 11 and are verified with `javac --release 11`.

## 2. Nestmates and nested types: two related but distinct concepts

**Nested type** is a concept of the **Java language**: a class or interface declaration located inside another class/interface declaration, or a local/anonymous class declared in an appropriate context.

**Nest** is a concept of the **JVM**: a set of classes/interfaces sharing the same **nest host**, recognized via class-file metadata. Members in the same nest can access each other's private members under JVM access checks.

In the typical case, `javac --release 11` groups a **top-level class/interface** with its corresponding nested types (including compiled local/anonymous classes) into the same nest.

```text
A Java source file
|
+-- class Outer                 <-- nest host (class file Outer.class)
|   |
|   +-- static class Tool      <-- nest member (Outer$Tool.class)
|   |
|   +-- class Inner            <-- nest member (Outer$Inner.class)
|   |
|   +-- interface Rule         <-- nest member (Outer$Rule.class)
|   |    |
|   |    +-- class Impl        <-- nest member (Outer$Rule$Impl.class)
|   |
|   +-- method() {
|           class Local { ... } <-- nest member (separate class file)
|           new Runnable() {...} <-- nest member (separate class file)
|       }
|
+-- class OtherTopLevel         <-- separate nest, even in the same source file
```

The diagram depicts **what the Java 11 compiler typically generates**; it does not mean every class whose name contains `$` is a nestmate. Access permission is determined by **valid class-file attributes**, not because a class name "looks like" a nested class.

### 2.1. A nest has one host

- `Outer` is the **nest host**.
- `Outer$Tool`, `Outer$Inner`, and other members record the corresponding host.
- Members of the same host are **nestmates**, even if the two members are not declared directly inside one another.
- A class/interface that is not recorded as belonging to any other nest belongs to a **nest consisting only of itself**, and serves as its own host.

For example, `Outer.Tool` and `Outer.Inner` can be nestmates even though they are **two different kinds of members**: one `static` class and one inner class. The nest relationship does not decide whether an object holds a reference to an enclosing object.

### 2.2. Scope comparison table

| Declaration kind | Can it be a nestmate of the top-level enclosing type? | Does it immediately have an enclosing instance? | What to understand |
| --- | --- | --- | --- |
| `static class Nested` inside a class | Yes, when compiled into the same nest | **No** | Accesses outer's private static members; private instance members require an **explicit outer object**. |
| Non-static `class Inner` inside a class | Yes | **Yes**, per inner member class semantics | Can use `Outer.this` and outer's private instance members. |
| `class Local` inside a method | Yes in the Java 11 `javac` model | Depends on the declaration context | Can access eligible members and **final/effectively final** local variables. |
| Anonymous class | Yes in the Java 11 `javac` model | Depends on the creation context | Commonly used to implement an interface/class; still subject to scope/capture rules. |
| `interface Rule` inside a class | Yes | **No** (nested interfaces are implicitly static) | Private methods in the interface and nestmates can interact validly. |
| Class/interface as a member of an interface | Yes | **No** (member types of an interface are implicitly static) | Does not automatically hold an instance of the interface. |
| Subclass merely via `extends Outer` | **Not automatically** | Inheritance relationship, not an enclosing instance | `extends` does not create nest membership. |
| Another class in the same package/source file | **Not automatically** | No | Same package/file does not open `private` access. |
| Class merely implementing `implements Interface` | **Not automatically** | No | Implementing an interface does not automatically grant permission to read the interface's private methods. |

**Remember:** nestmate access is a condition of private access checking at **runtime**. It does not bypass the name, lexical scope, instance/static context, and visibility rules of the **source language**.

## 3. Static nested classes: same nest but no Outer.this

Example:

```java
class Account {
    private int balance = 100;
    private static String category = "basic";

    static class Inspector {
        String inspect(Account account) {
            return account.balance + ":" + category;
        }
    }
}
```

This is a **valid Java code snippet**. `Inspector` is a **static nested class**:
- It is a member type nested inside `Account`.
- It **does not need an `Account` instance to be instantiated**: syntactically, you can write `new Account.Inspector()` if access permissions allow.
- It **does not have `Account.this`** and cannot read `balance` as an outer instance field without an object.
- It can read `category` because that is a static member.
- It can read `account.balance` even though `balance` is private, because type nesting permits this syntax and the Java 11 JVM supports private access between nestmates.

### 3.1. Common mistake: thinking nestmate creates an enclosing instance

**Wrong (code intentionally does not compile):**

```java
class Container {
    private int value = 10;
    static class Nested {
        int read() {
            return value; // ERROR: no enclosing instance.
        }
    }
}
```

This is a **counterexample**, not to be placed in a runnable program. The error is not that the JVM lacks nestmate permission; the error is lacking **an object** for the instance field.

**Right:**

```java
class Container {
    private int value = 10;
    static class Nested {
        int read(Container outer) {
            return outer.value;
        }
    }
}
```

Nestmates enable access to **private members**, but do not automatically create an `outer` reference. When state from outer is needed, pass the object explicitly via a constructor/method instead of trying to access `Outer.this` in a static context.

### 3.2. Static nested classes still have a lexical enclosing class

`StaticNested.class.getEnclosingClass()` can return the outer class, even though a static nested class **has no enclosing instance**. The two concepts must be kept separate:

- **Enclosing class**: a relationship of **type declaration**.
- **Enclosing instance**: a relationship of **runtime objects**.
- **Nest host**: a **class-file/JVM-level** relationship for private access.

Do not rely solely on `getEnclosingClass() != null` to conclude that a nested class holds a reference to an outer object.

## 4. Non-static inner classes: have an enclosing instance and are nestmates

In Java, an **inner member class** is a member class not declared `static`:

```java
class Wallet {
    private int balance = 25;

    class Printer {
        String print() {
            return String.valueOf(balance); // Implicitly Wallet.this.balance.
        }
    }

    String run() {
        Printer printer = new Printer();
        return printer.print();
    }
}
```

This is a valid snippet in Java 11. `Printer` is an **inner class**, able to access `balance` of an enclosing `Wallet` instance.

It can be instantiated from outside where the type is accessible:

```java
Wallet wallet = new Wallet();
Wallet.Printer printer = wallet.new Printer();
```

The second snippet assumes the two classes are declared and within accessible scope.

### 4.1. What belongs to inner class, and what belongs to nestmate?

| Behavior | Primary mechanism |
| --- | --- |
| `new Wallet().new Printer()` | **Inner class / enclosing instance** semantics. |
| Using `Wallet.this.balance` in `Printer` | Has an **enclosing instance** in source semantics. |
| JVM letting class file `Wallet$Printer` directly access private field of `Wallet` | **Nest-based access** on Java 11+. |
| Outer class reading private field/constructor of `Printer` | Source access rules for nested types + **nest-based access** in the JVM. |
| `Printer` acting as a subclass or implementing an interface | Inheritance/implementation is **independent** of nest membership. |

**Do not infer in reverse that every nestmate has an enclosing instance.** `Wallet.Printer` does, whereas `Wallet.StaticMember` does not.

### 4.2. Outer and inner can read each other's private members

```java
class Outer {
    private String secret = "from-outer";

    class Inner {
        private String label = "from-inner";

        String read() {
            return Outer.this.secret;
        }
    }

    String readInner() {
        Inner inner = new Inner();
        return inner.label;
    }
}
```

Both directions of access above are valid in Java. `private` does not become `public`; code outside the nest and outside the permitted scope still cannot directly access those fields.

**Memory lifecycle:** an inner instance can retain a reference to its outer instance. If an inner object is placed in a long-lived structure (callbacks, listeners, caches), you must consider that it keeps outer state alive longer than expected. When an enclosing instance is not needed, using a static nested class or separating into an independent class with an explicitly passed dependency is simpler.

## 5. Local classes and anonymous classes: can also belong to the same nest

### 5.1. Local classes

A local class is declared inside a block/method:

```java
class Service {
    private String token = "safe";

    String run() {
        String suffix = "ready"; // effectively final

        class LocalFormatter {
            String format() {
                return token + "-" + suffix;
            }
        }

        return new LocalFormatter().format();
    }
}
```

This is a valid snippet. `LocalFormatter` can read the private field `token` of `Service` (depending on the enclosing-instance context) and the local variable `suffix` because it is **effectively final**.

Constraints:
- A local class is a type declared inside a block, **not a member class** of the enclosing class.
- Do not write `private class LocalFormatter` inside a block to replace scope rules; local classes do not declare access modifiers like member classes do.
- `getDeclaringClass()` on a local class normally returns **null**, because it is not a **member class**.
- `getEnclosingClass()` returns the corresponding enclosing class.
- `getNestHost()` on a class generated by `javac --release 11` can normally return the shared **top-level nest host**.

### 5.2. Anonymous classes

```java
class Service {
    private String token = "safe";

    Runnable task() {
        return new Runnable() {
            @Override
            public void run() {
                System.out.println(token);
            }
        };
    }
}
```

This is a valid Java snippet. An anonymous class can access private members of its enclosing class; the Java 11 compiler can place the anonymous class file into the host's nest.

**Do not confuse anonymous classes with lambdas:**
- `new Runnable() { ... }` represents an **anonymous class**.
- `() -> ...` is a **lambda expression**, which has its own implementation mechanism and should not have class-file nest membership inferred merely from the lambda's runtime name.
- Nestmate status is a relationship determined via metadata/class semantics, not "declared near each other in a method."

### 5.3. Class names are not proof of a nest

Class files of local/anonymous classes typically have names containing `$` and digits generated by the compiler, yet **do not rely on naming patterns** like `Outer$1`/`Outer$1Local` as a security check. Names can vary across compilers, versions, and source layout. Use `Class.isNestmateOf(...)` or inspect metadata when diagnosing.

## 6. Nested interfaces: implicitly static yet still participate in the nest

### 6.1. Interface nested inside a class

```java
class Outer {
    private interface Strategy {
        int calculate(int input);
    }
}
```

`Strategy` is a **member interface** of `Outer`, with `private` access (valid only in the context of a member interface of a class). **Nested interfaces are implicitly static**, so there is no `Outer.this` and it does not automatically hold an `Outer` instance.

Nevertheless, if the Java 11 compiler places `Outer.Strategy` in the same nest as `Outer`, the nest relationship permits private access checks among eligible member classes/interfaces.

### 6.2. Member class inside an interface

In Java 11, a member class/interface declared inside an interface is **implicitly `public static`**:

```java
interface Registry {
    class Entry {
        static String kind() {
            return "entry";
        }
    }
}
```

Valid illustrative snippet. You can call `Registry.Entry.kind()` from anywhere with access to `Registry`. **`Registry.Entry` does not have a `Registry` instance**, because interfaces cannot be instantiated directly and member classes are implicitly static.

**Common confusion:** `Entry` is a class nested inside an interface, but it is not a non-static inner class. Every **nested interface** is also implicitly static; there is no "inner interface" in the sense of an interface holding an outer object.

### 6.3. Private methods in interfaces and nestmates

Java 11 supports **private methods in interfaces**. A member class belonging to the same nest can call a private static helper in the interface when source context allows:

```java
interface Policy {
    private static String rule() {
        return "internal";
    }

    class Member {
        static String read() {
            return Policy.rule();
        }
    }
}
```

This is a **valid snippet in Java 11**. `Policy.Member` is an implicitly public static member class. Thanks to nested-type access semantics and the nestmate mechanism, the call to the private helper can succeed without making the helper public.

However, **another** class outside that merely writes `implements Policy` **does not automatically become a nestmate** and **has no permission to access `Policy.rule()`**. `implements` is a contract-implementation relationship, not proof of being in the same nest.

### 6.4. Deeply nested members across multiple levels

```java
class Top {
    interface A {
        class B { }
    }
}
```

When `javac --release 11` generates class files, `Top`, `Top.A`, and `Top.A.B` can belong to **a single nest with host `Top`**. The nest host is not necessarily `B`'s immediate `getDeclaringClass()`:

- `Top.A.B.class.getDeclaringClass()` → `Top.A.class`.
- `Top.A.B.class.getNestHost()` → `Top.class` (with normal metadata generated by the Java 11 compiler).

This shows that **nest host** and **immediate declaring/enclosing class** are not identical.

## 7. Java 11 JVM mechanism: NestHost, NestMembers, and private access

### 7.1. Which layer does JEP 181 change?

Java 11 introduces two class-file attributes:

- **`NestMembers`** resides on the **nest host**, listing the classes/interfaces permitted to claim membership in this nest.
- **`NestHost`** resides on a **member**, recording the class/interface acting as the host that the member joins.

The rule must be **consistently confirmed**: the member declares it belongs to the host, while the host must list the member, and they must satisfy the runtime-package constraint. You cannot just create a class name containing `$` or edit an attribute arbitrarily and assume the JVM will grant private access.

Java 11 class files have **major version 55**. In a normal Java program compiled with `--release 11`, the new attributes allow the JVM to check private access between nestmates without requiring the compiler to generate additional synthetic accessors merely because two members need to access each other's private members.

### 7.2. Why were synthetic accessors discussed previously?

In a class-file model lacking nest metadata, the compiler could use **synthetic bridges** with broader access than private to support Java syntax allowing nested types to read each other's private members. Java 11/JEP 181 resolves this in the JVM so the compiler can emit **direct private access**.

For example, when compiling the code in section 8 for Java 11, `javap` confirms:

```text
major version: 55
NestMembers: ...        (on the nest host)
NestHost: ...           (on the members)
```

This is a **description of what information to look for**, not the complete output of `javap -v` (because the output is long and constant-pool indices vary by compiler).

**Note:** do not say "all synthetic members in all Java classes have disappeared." Synthetic constructs can still appear for many other purposes. What is accurate is: for private access between nestmates compiled targeting Java 11, the compiler **no longer needs** accessors that widen visibility solely to cross the class-file boundary.

### 7.3. JVM private access differs from Java source access

The JVM decides whether a member has permission to read another private member **after bytecode has been generated**. The Java compiler still enforces Java's syntax and scope rules:

- Static nested classes do not have `Outer.this`.
- Non-static inner classes have an enclosing instance according to source semantics.
- Another class is not permitted to read a private field merely because it is in the **same package** or **same `.java` file**.
- You cannot create a nest using a `nest` keyword in Java source.
- `extends`/`implements` relationships do not make two types nestmates.

**Nest-based access does not turn private into package-private or public.** It preserves private while allowing class files declared in the same nest to access each other at the JVM level.

## 8. Complete Java 11 program: class, inner, interface, local, anonymous

The following example tests **both private access and class-metadata relationships**:

- `StaticMember` reads `NestRelationsDemo`'s private state and private method via an **explicitly passed outer object**.
- `InnerMember` accesses outer's private state via its enclosing instance, and reads private state from another nested class.
- Outer reads inner's private field; accesses nested private constructors.
- `Policy` is a private nested interface; `Policy.Member` is an implicitly public static class inside the interface that accesses `Policy`'s private static method.
- An anonymous implementation can call the private helper of nested interface `Handler` and outer's private method.
- Local/anonymous classes and nested interfaces are all checked via `Class.isNestmateOf`.
- Two other top-level classes, including a subclass, **are not automatically nestmates**.

Save the file **`NestRelationsDemo.java`**:

```java
import java.lang.reflect.Modifier;
import java.util.Arrays;

public class NestRelationsDemo {
    private final int points = 7;
    private static final String TOKEN = "TOP";

    private String secret() {
        return "outer";
    }

    private static class StaticMember {
        private static final String LABEL = "static";
        private StaticMember() {}

        private static String view(NestRelationsDemo outer) {
            return outer.points + ":" + outer.secret()
                    + ":" + outer.new InnerMember().own;
        }
    }

    private class InnerMember {
        private final String own = "inner";
        private InnerMember() {}

        private String view() {
            return points + ":" + secret() + ":" + StaticMember.LABEL;
        }
    }

    private interface Policy {
        private static String privateRule() {
            return "policy";
        }

        class Member {
            static String readRule() {
                return Policy.privateRule();
            }
        }
    }

    private interface Handler {
        String handle();

        private static String format() {
            return "interface";
        }
    }

    private String localAndAnonymous() {
        class Local {
            String read() {
                return secret() + ":" + points;
            }
        }
        Local local = new Local();
        Handler anonymous = new Handler() {
            @Override
            public String handle() {
                return Handler.format() + ":" + secret();
            }
        };

        System.out.println("localResult=" + local.read());
        System.out.println("anonymousResult=" + anonymous.handle());
        System.out.println("localNestmate=" +
                local.getClass().isNestmateOf(NestRelationsDemo.class));
        System.out.println("anonymousNestmate=" +
                anonymous.getClass().isNestmateOf(NestRelationsDemo.class));
        System.out.println("localDeclaringNull=" +
                (local.getClass().getDeclaringClass() == null));
        System.out.println("localEnclosingOuter=" +
                (local.getClass().getEnclosingClass() == NestRelationsDemo.class));
        return "localDone";
    }

    public static void main(String[] args) {
        NestRelationsDemo outer = new NestRelationsDemo();
        StaticMember nested = new StaticMember();
        InnerMember inner = outer.new InnerMember();

        System.out.println("staticAccess=" + StaticMember.view(outer));
        System.out.println("innerAccess=" + inner.view());
        System.out.println("outerReadsInner=" + inner.own);
        System.out.println("outerReadsNested=" + nested.LABEL);
        System.out.println("interfaceMember=" + Policy.Member.readRule());
        System.out.println("outerReadsInterface=" + Policy.privateRule());

        System.out.println("host=" +
                InnerMember.class.getNestHost().getSimpleName());
        System.out.println("staticNestmate=" +
                StaticMember.class.isNestmateOf(InnerMember.class));
        System.out.println("policyNestmate=" +
                Policy.class.isNestmateOf(NestRelationsDemo.class));
        System.out.println("policyMemberNestmate=" +
                Policy.Member.class.isNestmateOf(InnerMember.class));
        System.out.println("interfaceStatic=" +
                Modifier.isStatic(Policy.Member.class.getModifiers()));
        System.out.println("innerNonStatic=" +
                !Modifier.isStatic(InnerMember.class.getModifiers()));
        System.out.println("staticEnclosingClassOuter=" +
                (StaticMember.class.getEnclosingClass() == NestRelationsDemo.class));
        System.out.println("differentTopLevelNestmate=" +
                NestRelationsDemo.class.isNestmateOf(OtherTopLevel.class));
        System.out.println("subclassNestmate=" +
                NestRelationsDemo.class.isNestmateOf(SubclassOutside.class));
        System.out.println("nestedDeclaringOuter=" +
                (InnerMember.class.getDeclaringClass() == NestRelationsDemo.class));
        System.out.println("membersContainPolicy=" +
                Arrays.asList(NestRelationsDemo.class.getNestMembers())
                    .contains(Policy.class));
        outer.localAndAnonymous();
    }
}

class OtherTopLevel {}

class SubclassOutside extends NestRelationsDemo {}
```

**Compile and run:**

```bash
javac -encoding UTF-8 --release 11 NestRelationsDemo.java
java NestRelationsDemo
```

**Verified output** (compiled with `--release 11` on JDK 24):

```text
staticAccess=7:outer:inner
innerAccess=7:outer:static
outerReadsInner=inner
outerReadsNested=static
interfaceMember=policy
outerReadsInterface=policy
host=NestRelationsDemo
staticNestmate=true
policyNestmate=true
policyMemberNestmate=true
interfaceStatic=true
innerNonStatic=true
staticEnclosingClassOuter=true
differentTopLevelNestmate=false
subclassNestmate=false
nestedDeclaringOuter=true
membersContainPolicy=true
localResult=outer:7
anonymousResult=interface:outer
localNestmate=true
anonymousNestmate=true
localDeclaringNull=true
localEnclosingOuter=true
```

### 8.1. Explanation of private access

- `staticAccess=7:outer:inner`: `StaticMember` accesses `outer.points`, `outer.secret()`, and the private field `InnerMember.own` through an **explicit outer instance**. A static nested class does not have `NestRelationsDemo.this`, yet it can still use an outer object passed in.
- `innerAccess=7:outer:static`: `InnerMember` accesses private field/method from its enclosing instance and a private static field of a sibling nested class.
- `outerReadsInner=inner`: outer code accesses the private field of `InnerMember`.
- `outerReadsNested=static`: outer code reads a field of the static nested class.
- `interfaceMember=policy`: the class nested inside the interface calls the interface's private static method.
- `outerReadsInterface=policy`: the outer class accesses a private method inside the nested interface under nested-type access rules.

### 8.2. Explanation of Class metadata

- `host=NestRelationsDemo`: `InnerMember` belongs to the nest whose host is the top-level class.
- `staticNestmate=true`: `StaticMember` and `InnerMember` are nestmates, even though the first is static and the second is an inner class.
- `policyNestmate=true`, `policyMemberNestmate=true`: the nested interface and the class inside it belong to the same nest as the other members.
- `interfaceStatic=true`: `Policy.Member` inside the interface is implicitly static.
- `innerNonStatic=true`: `InnerMember` is a non-static member class.
- `staticEnclosingClassOuter=true`: the static nested class is still **declared inside** the outer type. This line does **not** mean it carries an outer instance.
- `differentTopLevelNestmate=false`: `OtherTopLevel` is a different top-level class, even though declared **in the same source file**.
- `subclassNestmate=false`: `SubclassOutside extends NestRelationsDemo`, yet **inheritance alone** does not create a nestmate.
- `nestedDeclaringOuter=true`: member class `InnerMember` has `NestRelationsDemo` as its immediate declaring class.
- `membersContainPolicy=true`: `getNestMembers()` on the host includes the nested interface `Policy`.

### 8.3. Explanation of local/anonymous

- `localResult=outer:7`: the local class reads private members of the enclosing class.
- `anonymousResult=interface:outer`: the anonymous implementation calls the nested interface's private helper and the outer's private method.
- `localNestmate=true`, `anonymousNestmate=true`: the two class files generated by `javac --release 11` share the same nest host.
- `localDeclaringNull=true`: a local class is not a member class, so `getDeclaringClass()` is null.
- `localEnclosingOuter=true`: the enclosing class of the local type is still identified.

**Note:** the tests rely only on stable boolean results, **not on the auto-generated class-file names** of local/anonymous classes.

## 9. Using javap to inspect nest metadata in class files

After compiling the program in section 8, run:

```bash
javap -v -p NestRelationsDemo
javap -v -p 'NestRelationsDemo$InnerMember'
javap -v -p 'NestRelationsDemo$Policy$Member'
```

In PowerShell/Bash, single quotes around names with `$` prevent the shell from interpreting special characters. The `javap -v` command displays a lot of metadata, so focus on these parts:

- `major version: 55` of the class file when compiled with `--release 11`.
- `NestMembers` on `NestRelationsDemo.class`.
- `NestHost` on `NestRelationsDemo$InnerMember.class` and `NestRelationsDemo$Policy$Member.class`.
- The private methods/fields/constructors remain `private` in the class file.

**Verification performed:** the example was compiled with `javac -encoding UTF-8 --release 11`; checking `javap -v -p` confirmed class file major 55, `NestMembers` on the host, and `NestHost` on the inner class and nested interface member. No synthetic accessors named `access$...` were found in the inspected classes of this example.

**Do not compare the entire output of `javap -v` character-for-character** across JDKs, because constant-pool indices, member/metadata order, and how the compiler formats information can differ.

### 9.1. Nest metadata differs from InnerClasses and EnclosingMethod

A class file can contain all of these:

| Attribute / API | What is it for? |
| --- | --- |
| `InnerClasses` | Declaration info for nested/member classes/interfaces; helps describe source/member relationships. |
| `EnclosingMethod` | Enclosing method/constructor info for local/anonymous classes when applicable. |
| `NestHost` | Which nest this class/interface declares itself to belong to. |
| `NestMembers` | Which members the host authorizes to be in its nest. |
| `Class.getDeclaringClass()` | Immediate **member type** declaration relationship. |
| `Class.getEnclosingClass()` | Enclosing class of a nested/local/anonymous type. |
| `Class.getNestHost()` | Host of the **private access** checking group. |

**Do not infer `getNestHost() == getDeclaringClass()`**: for multi-level nested types like `Top.A.B`, the immediate declaring class is `A` while the nest host is normally `Top`.

## 10. Java 11 Reflection APIs: inspecting nests properly

`java.lang.Class` has three APIs since Java 11:

### 10.1. getNestHost()

```java
Class<?> host = SomeNestedType.class.getNestHost();
```

Returns the nest host of that class/interface. If the type lacks valid nest information, it may belong to a single-element nest of **itself**. `getNestHost()` also has specific behavior for primitive/array types — usually returning the corresponding `Class` itself.

**Do not use `getEnclosingClass()` as a substitute**, because that is a declaration/source relationship rather than the private-access permission group.

### 10.2. getNestMembers()

```java
Class<?>[] members = NestRelationsDemo.class.getNestMembers();
```

Returns the list of members of the nest containing that class. The first element is the **nest host**; subsequent elements have **no guaranteed stable order**. When you need to check for a specific member:

```java
boolean contains = Arrays.asList(
        NestRelationsDemo.class.getNestMembers()
).contains(NestRelationsDemo.InnerMember.class);
```

This is an illustrative snippet using classes like those in the section 8 program. Do not hardcode an index such as `members[2]` to represent a nested type. When metadata is broken, checking/loading members may throw `LinkageError`; do not mask linkage errors by falsely pretending "there is no nest."

### 10.3. isNestmateOf(Class<?>)

```java
boolean sameNest =
        NestRelationsDemo.InnerMember.class.isNestmateOf(
                NestRelationsDemo.StaticMember.class);
```

In the example, the result is `true`. `isNestmateOf` indicates whether **two classes/interfaces have the same nest host**. It does not check:
- Whether two **objects** share the same outer instance.
- Whether they share the same superclass or implement the same interface.
- Whether two classes reside in the same source file/package/module.
- Whether a specific caller has permission to access a `public`/`private` API under all Java source rules.

A class is always in the same nest as **itself**. A top-level class with no nested members can be a single-element nest.

## 11. Nestmates do not erase encapsulation and module boundaries

### 11.1. Same file does not mean same nest

```java
class First {
    private int value = 1;
}

class Second {
    int read(First first) {
        return first.value; // Does not compile: value is private.
    }
}
```

This is **intentionally invalid code**, even though `First` and `Second` may be in the same package and the same file. Two **independent top-level classes** do not automatically share a nest host.

### 11.2. Inheritance does not create nestmates

```java
class Parent {
    private int secret = 5;
}

class Child extends Parent {
    int read() {
        return secret; // Invalid: Parent's private is not inherited this way.
    }
}
```

This is also **intentionally non-compiling code**. A subclass outside the nest cannot read its superclass's private members merely via `extends`. Conversely, a nested subclass declared **inside the same nest** can have certain private access rights thanks to **nest membership**, not because inheritance grants them automatically.

### 11.3. Same module or package is also not enough

A nest is a JVM-recognized group with valid host/members. You cannot place two independent classes into the same package and expect Java to automatically grant private access. With custom-generated bytecode, metadata must be consistent and satisfy runtime package requirements; changing class loaders, packaging, or missing class files can affect nest membership validation and lead to access/linkage errors.

**Do not use nest metadata to break module boundaries or create a bypass for untrusted code.** Class loaders, module accessibility, and runtime packages remain meaningful concepts; nests do not turn arbitrary types into an object with unrestricted permissions.

### 11.4. Nestmates and reflection

The Java 11 JVM also uses nest membership in certain access checks of core reflection and method handles. However:

- `Class.isNestmateOf` only **queries the nest relationship**; it is not a switch enabling global `setAccessible(true)` reflection.
- Do not infer that every class in the same module can access private members via reflection.
- When using `MethodHandles.Lookup`, distinguish the lookup context and granted access modes; do not treat nestmates as unrestricted reflection over arbitrary types.
- Avoid using deep reflection solely to read private members of third-party libraries; keep APIs clear and respect module encapsulation.

## 12. Impact on practical code design

### 12.1. When to use a static nested class?

Use one if the class is an implementation detail tied to an outer type yet **does not need to automatically hold an enclosing instance**. Examples: builders, internal-only DTOs, validators/helpers.

```java
class Config {
    private final String name;

    Config(String name) {
        this.name = name;
    }

    static class View {
        String read(Config config) {
            return config.name; // Uses an explicit outer instance.
        }
    }
}
```

Even though `name` is private, `View` can read it through `config` because they are in the same nest in the Java 11 `javac` model. This is **not** a reason to expose private keys or secrets to public APIs.

### 12.2. When to use an inner class?

Use one if the class truly needs the **state of an outer instance** and the lifecycle relationship is clearly managed. In long-lived callbacks/caches, consider that an inner class can retain an outer instance unnecessarily; a static nested class with an explicitly passed dependency is usually easier to reason about for memory management.

### 12.3. When to use a nested interface?

Use one when a small contract belongs exclusively to a component; you can place the interface inside the enclosing class/interface to clarify namespace scope. **Nested interfaces are implicitly static**; do not expect them to directly read an outer instance field via `Outer.this`.

Private static helpers in an interface can be used to share logic within the valid interface/nest scope. However, an external implementing class **has no permission** to call private helpers merely by implementing the contract.

### 12.4. When to use local/anonymous classes?

Use them for small logic tied directly to a single method that does not need an external type name. Pay attention to capturing final/effectively final local variables and holding an enclosing instance when applicable. If the code grows in size or develops an independent lifecycle, consider extracting it into a named class/interface.

### 12.5. Nest access does not replace API design

Even though the compiler/JVM supports private access among nested types, you should maintain:
- Small public APIs with clear contracts.
- Private data used only within trusted components.
- Not using `static nested` merely to "circumvent" security boundaries of a large class.
- Not manually modifying class files to link unrelated classes.
- Behavior-based tests, not relying on compiler-generated names or assuming "there are never any synthetic fields."

## 13. Common misconceptions

| Misconception | Why it is wrong | Correct understanding |
| --- | --- | --- |
| Nest is a Java 11 keyword. | There is no `nest` keyword in Java source. | A nest is a JVM/class-file mechanism. |
| Nestmates exist because names share `$`. | A name with `$` does not prove valid metadata. | Check `getNestHost`/`isNestmateOf` or `javap`. |
| Static nested classes cannot read any outer private fields. | They can use an **explicit outer object**. | Distinguish private access from an enclosing instance. |
| Static nested classes always have `Outer.this`. | They have no enclosing instance. | Pass `Outer` as a parameter if needed. |
| Both inner classes and static nested classes need `outer.new Inner()`. | Only non-static member inner classes require an outer instance with that syntax. | Static nested classes use `new Outer.Nested()` when permitted. |
| Being nestmates means always sharing the same outer object. | A nest is a **class-level** relationship, not object-level. | Two inner objects with different outer instances are still in the same nest. |
| `extends` or `implements` automatically creates nestmates. | Inheritance and interface implementation are different relationships. | Nests are based on host/member metadata. |
| All top-level classes in the same file are in the same nest. | Each top-level type is normally its own host. | Same file/package does not grant private access. |
| A nested interface is a non-static inner interface. | Nested interfaces are implicitly static. | There is no enclosing interface instance. |
| Classes inside an interface do not belong to a nest because they are implicitly static. | Staticness does not prevent nest membership. | Member classes/interfaces can still share a nest host. |
| Implementing an interface lets you read the interface's private methods. | Not every implementation is a nestmate. | Only valid source/runtime permissions are granted. |
| `getDeclaringClass` always equals `getNestHost`. | A deeply nested member has a different immediate declaring class than the host. | Use the right API for the purpose. |
| `getEnclosingClass` means an object holds an enclosing instance. | Static nested types still have an enclosing class. | Distinguish declaration from instance. |
| `getNestMembers` has a stable order. | Members after the host have no guaranteed order. | Check using a set/`contains`. |
| Java 11 turns private into public in bytecode. | Nestmates are granted direct private access by the JVM. | Private remains private to code outside the nest. |
| Java 11 removed all synthetic members. | Synthetic mechanisms still serve other purposes. | JEP 181 removes the need for bridge accessors for private nestmate access. |
| Being in the same module is enough to read private members. | Module is not synonymous with nest. | Module access and nest access serve different functions. |

## 14. Self-check exercises (with answers)

**Question 1.** Is nest-based access in Java 11 a feature of Java source or the JVM?

**Answer:** Primarily a **JVM/class-file mechanism** (JEP 181). Java source semantics for private access within nested types already existed; Java 11 enables the JVM to perform the check directly via nest metadata.

**Question 2.** Can a static nested class read an outer class's private instance field?

**Answer:** Yes, **if it has an explicit outer instance reference** and source rules permit. It does not automatically have `Outer.this`.

**Question 3.** Must a non-static member inner class share the same outer object as every other instance of itself?

**Answer:** No. Inner instances can be bound to different outer objects. Nest membership of the **class type** does not depend on a specific object.

**Question 4.** Can two members `Outer.A` and `Outer.B` be nestmates if A is a static nested class and B is an inner class?

**Answer:** Yes. `static`/non-static is not a criterion for determining the nest host.

**Question 5.** A local class has `getDeclaringClass() == null`. Does that mean it cannot be a nestmate of outer?

**Answer:** No. A local class is not a member class so its declaring class is null, yet it has an enclosing class and can share the nest host.

**Question 6.** Why did `Policy.Member` in the example report `interfaceStatic=true`?

**Answer:** A class that is a member of an interface is **implicitly public static** per the Java 11 JLS; no enclosing interface instance is needed.

**Question 7.** Does an external class that `implements Policy` automatically gain permission to read `Policy.privateRule()`?

**Answer:** No. `implements` does not create a nestmate; nor is a private method a public API for implementing classes.

**Question 8.** Are two top-level classes in the same source file automatically nestmates?

**Answer:** No. In the normal Java compilation model, they belong to separate nests, unless special bytecode is validly structured under JVMS constraints.

**Question 9.** Must `Class.getNestMembers()` always return members in the order they appear in source?

**Answer:** No. The host comes first; the remaining order is unspecified. Do not rely on indices.

**Question 10.** If two types share the same superclass, is `isNestmateOf` always true?

**Answer:** No. Subclass/superclass relationships do not automatically create nestmates.

**Question 11.** In Java 11, what are the two main class-file attributes for recording a nest?

**Answer:** **`NestHost`** (recording the host on a member) and **`NestMembers`** (recording members recognized by the host).

**Question 12.** `Class.getEnclosingClass()` returns outer for a static nested class. Does that mean it holds an outer instance?

**Answer:** No. It only describes the **enclosing type at the declaration level**, not the state of an object.

**Question 13.** If no synthetic accessor is seen in Java 11 `javap`, can we infer that all synthetic members no longer exist?

**Answer:** No. JVM nest-based access removes the need for bridge accessors for private nestmate access; other synthetic structures can still exist.

**Question 14.** Why does bytecode that manually edits `NestHost` not automatically gain all private permissions?

**Answer:** The JVMS requires host/member agreement, the same runtime package, and other linking/access conditions. You cannot forge the relationship merely by writing an arbitrary host name.

**Question 15.** When choosing between a static nested class and an inner class, what is the most practical question?

**Answer:** Does the new class truly need an **enclosing instance**? If not, a static nested class / explicit dependency is usually easier to manage for lifecycle. Nestmate private access does not decide this question.

## 15. Summary and references

- Java 11 (JEP 181) allows the JVM to recognize **nest host + nest members** to handle private access directly between classes/interfaces in the same nest. Java source rules for nested types **were not broadened**.
- **Static nested classes** and **inner member classes** can both be nestmates; the core difference is the **enclosing instance**, not private access from the nest.
- **Local/anonymous classes** can be placed by `javac --release 11` into the top-level host's nest, even though `getDeclaringClass()` on local/anonymous classes differs from member classes.
- **Nested interfaces** and classes/interfaces inside interfaces are **implicitly static** per the JLS. They can still be members of the same nest, and Java 11 supports private methods in interfaces.
- `extends`, `implements`, and sharing a package/file/module **do not automatically create** nestmates.
- Java 11 class files (major version 55) can use **`NestHost`** on members and **`NestMembers`** on the host. These attributes differ from `InnerClasses`/`EnclosingMethod`.
- Use `Class.getNestHost()`, `getNestMembers()`, and `isNestmateOf()` to inspect at runtime; do not infer from class names containing `$`.
- Do not assume `getEnclosingClass` implies an object relationship, or that `getNestHost` always matches `getDeclaringClass`.
- Nest-based access helps **keep private truly private in the JVM** without widening permissions via bridge accessors for nested private access. It does not replace API design, validation, and module encapsulation.

**Official, still-applicable documentation:**

- [JEP 181 — Nest-Based Access Control](https://openjdk.org/jeps/181).
- [Oracle Java SE 11 — Class.getNestHost/getNestMembers/isNestmateOf](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/Class.html).
- [Java SE 11 — Java Language Specification, §8.1.3 Inner Classes](https://docs.oracle.com/javase/specs/jls/se11/html/jls-8.html#jls-8.1.3).
- [Java SE 11 — JLS §8.5 Member Type Declarations](https://docs.oracle.com/javase/specs/jls/se11/html/jls-8.html#jls-8.5).
- [Java SE 11 — JLS §9.5 Member Type Declarations in Interfaces](https://docs.oracle.com/javase/specs/jls/se11/html/jls-9.html#jls-9.5).
- [Java SE 11 — JVM Specification §4.7.28 NestHost](https://docs.oracle.com/javase/specs/jvms/se11/html/jvms-4.html#jvms-4.7.28).
- [Java SE 11 — JVM Specification §4.7.29 NestMembers](https://docs.oracle.com/javase/specs/jvms/se11/html/jvms-4.html#jvms-4.7.29).
- [Oracle JDK 11 Release Notes — JEP 181](https://www.oracle.com/java/technologies/javase/11-relnote-issues.html).