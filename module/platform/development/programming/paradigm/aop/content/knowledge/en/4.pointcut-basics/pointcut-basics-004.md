# Distinguishing Declared Type from Runtime Type When Selecting Interception Points

In **Aspect-Oriented Programming (AOP)**, a pointcut selects the execution points (join points) where additional behavior (advice) can run. When a pointcut inspects a **type**, you must determine whether it evaluates the type known at declaration/compile time or the class of the actual object at runtime. These two pieces of information can differ because of **interfaces, inheritance, polymorphism, overriding, proxies, and generics**.

This is foundational knowledge for **basic pointcuts**, yet confusing which type is being matched can cause advice to apply too broadly, too narrowly, or miss critical call paths.

## 1. Distinguishing Three Sources of Type Information

Illustrative example:

~~~java
Notifier notifier = new EmailNotifier();
notifier.send("Hello");
~~~

The snippet above assumes `Notifier` is an interface and `EmailNotifier` is an implementing class; it is not a standalone program. We have:

- **Declared/static type of variable** `notifier`: `Notifier`. This type is written in source code and used to check call validity at compile time.
- **Runtime/dynamic type of the object** the variable references: `EmailNotifier`. For a non-null object, `getClass()` returns that runtime class.
- **Declaring type of a specific method**: the type that declares the specific method being described. It can be an interface, superclass, or overriding subclass, depending on which method is examined.

The third point is crucial. Java Reflection's `Method.getDeclaringClass()` returns the class or interface declaring the `Method` object, **not necessarily** the runtime class of the target object. When a method has a declaration on an interface and an implementation in a subclass, the corresponding `Method` objects can have different `getDeclaringClass()` values.

| Question | Example | Data Source |
| --- | --- | --- |
| What static type does the variable/expression have? | `Notifier` | Compile-time declaration and type resolution |
| Who declared the method in a signature? | `Notifier.send` or `EmailNotifier.send` | Specific signature/`Method` metadata |
| What class does the actual target object belong to? | `EmailNotifier` | Object at runtime |
| Which method body actually executes? | `EmailNotifier.send` | Java dispatch rules and call kind |

**Do not collapse these four answers into a single notion of "type of the method."** When reading a pointcut rule, pinpoint the exact field of information it matches against.

## 2. Why Must Pointcuts Distinguish Static Type and Dynamic Type?

Suppose:

~~~java
Notifier first = new EmailNotifier();
Notifier second = new SmsNotifier();
~~~

This is an illustrative snippet, assuming both classes implement `Notifier`.

Both variables have the **same static type**, yet the objects they point to have **different runtime types**. A rule selecting calls under the `Notifier` contract may care about both. A rule monitoring only `EmailNotifier` target objects needs to exclude the second case.

We can state both conditions using **tool-neutral AOP pseudocode**:

~~~text
staticSelector:
    select join point whose static signature matches the Notifier contract

runtimeSelector:
    select join point if the target object at runtime
    is an instance of EmailNotifier

advice:
    perform logging, timing, or other behavior
    at the selected point
~~~

`staticSelector` and `runtimeSelector` merely illustrate two selection meanings; they are **not** pointcut syntax of a specific library. Different AOP mechanisms have different join point sets, type-pattern syntaxes, and runtime-checking capabilities.

Signature-based rules can be analyzed or eliminated early. Rules depending on runtime objects may have to be checked on every call. This affects performance, though the first priority must still be **correct selection semantics**.

## 3. Call Site and Execution Site Can Use Different Signature Information

A method can be **called** through an interface-typed reference and then **executed** by an overridden body in a concrete class:

~~~java
interface Notifier {
    void send(String message);
}

class EmailNotifier implements Notifier {
    @Override
    public void send(String message) {
        System.out.println("EMAIL " + message);
    }
}

Notifier viaInterface = new EmailNotifier();
EmailNotifier viaConcrete = new EmailNotifier();

viaInterface.send("A");
viaConcrete.send("B");
~~~

This is an illustrative snippet containing the relevant declarations, without a standalone `main` method.

Both final calls execute the body of `EmailNotifier.send`. However:

| Property | `viaInterface.send("A")` | `viaConcrete.send("B")` |
| --- | --- | --- |
| Type of variable used by caller | `Notifier` | `EmailNotifier` |
| Runtime type of target object | `EmailNotifier` | `EmailNotifier` |
| Method body executed | `EmailNotifier.send` | `EmailNotifier.send` |
| Static signature at call site | May carry qualifying type `Notifier` | May carry qualifying type `EmailNotifier` |
| Runtime condition "target is EmailNotifier" | True | True |

A **method-call join point** is at the location where the caller issues the call. A **method-execution join point** is at the execution of the method body. Those are two different kinds of points, and not all AOP mechanisms support both.

~~~text
Caller has variable of type Notifier
              |
              v
         CALL join point
              |
              v
     Polymorphic dispatch
              |
              v
   EXECUTION of EmailNotifier.send
              |
              v
         Body of send
~~~

In an AOP model supporting both call and execution with static signatures, the qualifying type in a **call** signature can derive from the type used to access the method in caller code, whereas an **execution** signature can be tied to the declaring type of the executing body. This shows why "two calls running the same method body" **does not guarantee** both are selected by every call-signature-based pointcut.

Conversely, if a pointcut checks that the *runtime target object* is `EmailNotifier`, both calls can satisfy it, **provided the corresponding join point falls within the mechanism's interception capability and scope**.

## 4. Selecting by Signature, Declaration Location, or Actual Object

When stating "select methods of class `EmailNotifier`," the author should clarify one of the following requirements:

1. **By type appearing in the call-site signature:** the caller accesses the method via a specified static type.
2. **By executing method:** select only bodies declared/executed in a given class.
3. **By runtime target object:** select calls if the real object is `EmailNotifier` or a subclass.
4. **By runtime parameter type:** select if an actual argument is `EmailNotifier`, even when it is only a parameter and not the receiving object.
5. **By caller object:** inspect the object executing code at the call origin, which may differ from the target object.

These conditions are not equivalent. In AOP terminology, `this`, `target`, and `args` commonly denote different contextual roles. At a **call** point, the object executing caller code and the object **receiving the call** can be two separate objects. At an execution point in a `static` context, there may be no instance `this`. Some pointcut models allow binding these values for advice to use, though accessing data does not by itself change which points are selected.

**Rule for reading pointcuts:** before drawing conclusions, identify the **join point kind**, **kind of type being evaluated**, **participating objects**, and **actual implementation capability**.

## 5. Standalone Java 17 Example: Declared `Method` vs. Runtime Target

The following program uses **Java dynamic proxy** to model two matching conditions. This is an example of **AOP thinking** at points where calls go through an interface, not an AOP toolkit supporting every kind of join point.

Create file `DeclaredRuntimePointcutDemo.java`:

~~~java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;

public class DeclaredRuntimePointcutDemo {
    interface Handler {
        String handle(String value);
    }

    static class BasicHandler implements Handler {
        @Override
        public String handle(String value) {
            System.out.println("BUSINESS BasicHandler");
            return "basic:" + value;
        }
    }

    static class FastHandler extends BasicHandler {
        @Override
        public String handle(String value) {
            System.out.println("BUSINESS FastHandler");
            return "fast:" + value;
        }
    }

    // Example condition on the Method provided by the proxy.
    static boolean declaredMatch(Method method) {
        return method.getDeclaringClass() == Handler.class
                && method.getName().equals("handle");
    }

    // Example condition based on the runtime object.
    static boolean runtimeMatch(Handler target) {
        return target instanceof FastHandler;
    }

    static Handler wrap(Handler target) {
        return (Handler) Proxy.newProxyInstance(
                Handler.class.getClassLoader(),
                new Class<?>[] { Handler.class },
                (proxy, method, args) -> {
                    if (method.getDeclaringClass() == Object.class) {
                        return method.invoke(target, args);
                    }
                    boolean declared = declaredMatch(method);
                    boolean runtime = runtimeMatch(target);
                    System.out.println("MATCH declared=" + declared
                            + " runtime=" + runtime);

                    if (declared && runtime) {
                        System.out.println("ADVICE "
                                + target.getClass().getSimpleName());
                    }

                    try {
                        return method.invoke(target, args);
                    } catch (InvocationTargetException ex) {
                        throw ex.getCause();
                    }
                });
    }

    public static void main(String[] args) throws Exception {
        Handler fast = new FastHandler();

        Method contract = Handler.class.getMethod("handle", String.class);
        Method actualMethod =
                FastHandler.class.getMethod("handle", String.class);

        System.out.println("METHOD declared="
                + contract.getDeclaringClass().getSimpleName());
        System.out.println("TARGET runtime="
                + fast.getClass().getSimpleName());
        System.out.println("METHOD implementation="
                + actualMethod.getDeclaringClass().getSimpleName());

        Handler fastProxy = wrap(fast);
        Handler basicProxy = wrap(new BasicHandler());

        System.out.println("RESULT " + fastProxy.handle("hi"));
        System.out.println("RESULT " + basicProxy.handle("hi"));
    }
}
~~~

Compile and run:

~~~bash
javac DeclaredRuntimePointcutDemo.java
java DeclaredRuntimePointcutDemo
~~~

Stdout:

~~~text
METHOD declared=Handler
TARGET runtime=FastHandler
METHOD implementation=FastHandler
MATCH declared=true runtime=true
ADVICE FastHandler
BUSINESS FastHandler
RESULT fast:hi
MATCH declared=true runtime=false
BUSINESS BasicHandler
RESULT basic:hi
~~~

Analysis:

- `Handler.class.getMethod(...)` returns the `Method` of the `Handler` interface; its declaring class is `Handler`.
- `fast.getClass()` returns `FastHandler`, the object's runtime class.
- `FastHandler.class.getMethod(...)` finds the override declared on `FastHandler`; its declaring class is `FastHandler`.
- Both calls through proxies pass the interface's `Method` into the handler, so `declaredMatch` is true in both cases.
- `runtimeMatch` is true for `FastHandler` and false for `BasicHandler`. Thus only one call prints the `ADVICE` line.
- Calling `method.invoke(target, args)` forwards to the appropriate method on the real object; exceptions wrapped by reflection in `InvocationTargetException` are unwrapped so business errors are not altered.

The functions `declaredMatch` and `runtimeMatch` are **purely custom illustrative conditions written by the program**. `Method` inside the proxy's `InvocationHandler` is information provided by this proxy mechanism; do not infer that every **call join point** model uses that exact `Method` to determine static signatures.

If you call `new FastHandler().handle("hi")` directly, the business method still runs, but **the proxy and advice in this example do not run**. Having an object with a matching runtime type does not automatically ensure the call path lies within the woven scope.

## 6. Inheritance, Overriding, and the Executing Body

Consider:

~~~java
class Parent {
    void execute() {
        System.out.println("Parent");
    }
}

class Child extends Parent {
    @Override
    void execute() {
        System.out.println("Child");
    }
}

Parent ref = new Child();
ref.execute();
~~~

This is illustrative code, not a program with `main`. Under normal virtual dispatch, `Child` is printed. The declared type of `ref` remains `Parent`, while the runtime object is `Child`.

If `Child` does not override `execute()`, the body executed can still be **declared on `Parent`**, while the runtime object is `Child`. A pointcut checking the body's declaring class and a pointcut checking the object's runtime class can therefore yield different results.

Further distinctions:

- **Override:** subclass method replaces implementation; dynamic dispatch selects the method when applicable.
- **Overload:** multiple methods with the same name but different parameter lists. The compiler picks the overload based on static types and call-resolution rules; it does not simply choose by the runtime class of arguments.
- **Static method:** no object-based virtual dispatch like overridable instance methods.
- **Private methods and `super` calls:** have separate resolution rules; do not generalize from override examples.
- **Constructors:** have their own join points and semantics in models that support them; do not treat them as ordinary method calls.

Overload example:

~~~java
void send(CharSequence value) { /* case A */ }
void send(String value)       { /* case B */ }
~~~

A pointcut filtering only the name `send` may select too broadly; call sites using the `CharSequence` signature and the `String` signature can belong to different point sets.

## 7. Exact Class or Including Subclasses?

A policy selecting "target is `EmailNotifier`" can have two meanings:

| Intent | Java Class Check Expression | Selects Subclasses? |
| --- | --- | --- |
| Strictly class `EmailNotifier` | `target.getClass() == EmailNotifier.class` | No |
| `EmailNotifier` or any subclass | `target instanceof EmailNotifier` | Yes |
| Any object implementing `Notifier` | `target instanceof Notifier` | Yes if under that contract |

These expressions are example checks on a non-null `target` variable, assuming the types exist. Type patterns in a pointcut language may have their own syntax and rules for including subclasses; **do not assume** symbols are identical across tools.

If the policy is "every implementation of a contract must undergo permission checks," selecting by interface/superclass relationship generally expresses intent more clearly than listing each implementing class name. Still, you must ensure all paths needing protection pass through the interception point.

## 8. Advanced Scenarios

### 8.1 Proxies, Wrappers, and Target Objects

A program may create proxy objects whose runtime class differs from the business object inside. Querying `getClass()` on the **proxy** yields a different result than querying the **object the proxy forwards to**. Before matching runtime types, ask clearly: "Which object is being evaluated: proxy, caller, receiver, or real target?"

This is also why you should not assume `Method.getDeclaringClass()` of a method invoked through an interface will be the implementation object's class. A call interceptor may see the method declared on the interface, while the method body runs on the concrete class.

### 8.2 Generics and Type Erasure

In Java, `List<String>` and `List<Integer>` share the same raw runtime class after **type erasure** for their corresponding `ArrayList` objects. Generic information in the declaration does not create two distinct runtime classes `ArrayList<String>` and `ArrayList<Integer>`.

A selection mechanism based on source signatures or generic metadata may hold different information from one matching only erased bytecode. When classes override generic methods, the compiler sometimes generates **bridge methods** to preserve dispatch after erasure. Those synthetic/bridge methods can make method enumeration or instrumentation behave differently than expected; check specifically and avoid double counting.

### 8.3 Annotations on Interfaces, Superclasses, and Overrides

Annotation metadata does not automatically carry the same meaning at every level of an inheritance tree. Placing an annotation on an interface method does not guarantee an overriding method carries the same direct annotation. In Java, `@Inherited` only supports annotation inheritance rules on **class types** within its defined scope; it does not automatically cause method annotations to be inherited across all overrides.

Therefore, a pointcut matching annotations at the original declaration may differ from matching on the actual method or the object's runtime type. You must clarify the metadata source.

### 8.4 Null Arguments and Dynamic Type Checks

A `null` argument has no runtime class; calling `getClass()` on `null` causes a `NullPointerException`. However, the method still has a **declared parameter type**. How a `null` argument matches when using a dynamic type expression is governed by the specific pointcut language's rules, and cannot be replaced by a blanket rule that "null always matches" or "null never matches."

### 8.5 Pointcut Optimization and Runtime Cost

Signature conditions can be computed or eliminated when program structure is known; runtime type conditions require reading actual objects and may be evaluated on every call. Avoid putting side-effecting or expensive checks into hot paths. Correctness of the selected join point set remains the priority; optimize only after measuring cost.

## 9. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating variable type as runtime type | Misses different implementing classes | Distinguish static reference type and dynamic target type |
| Assuming `getDeclaringClass()` always returns runtime class | Wrong selection when observing interface or parent `Method` | Identify which `Method` object is being used |
| Equating call with execution | Misunderstands signatures and interception site | Verify the join point kind |
| Selecting the right type but ignoring proxy/weaving scope | Some calls do not run advice | Test all call paths |
| Using exact class comparison when intending subclasses | Misses subclasses | Use appropriate subtype/instance relationship |
| Assuming compile-time generic types exist at runtime | Pointcut does not match as expected | Check erasure and bridge methods |
| Confusing runtime target with runtime argument | Object selection rule misses target | Specify `target`, `this`, and `args` clearly |
| Assuming annotations on contracts appear automatically on overrides | Missed advice or skewed selection | Check where annotations are declared and lookup rules |
| Testing only the success case of one class | True scope of the pointcut remains unknown | Test both matching and non-matching branches |

## 10. Testing with a Type Matrix

Suppose you have interface `Notifier`, two implementations `EmailNotifier`, `SmsNotifier`, and subclass `FastEmailNotifier`:

1. Call via **`Notifier` variable** to `EmailNotifier`: compare static call signature and runtime target type.
2. Call via **`EmailNotifier` variable** to the same object: different reference type, unchanged runtime target.
3. Call via **`Notifier` variable** to `SmsNotifier`: interface-side signature may remain the same, runtime target changes.
4. Call `FastEmailNotifier`: test "strictly equal to EmailNotifier" vs. "instance of EmailNotifier" conditions.
5. Call a method **inherited without override**: declaring class of the body may still be the superclass.
6. Call a method **through a proxy** and **directly**: separate correct type conditions from whether advice actually fires.
7. Test **overloads**, generics/bridges, annotations, and `null` arguments wherever the actual system supports those points.

For each case, record the **static type**, **join point kind**, **declaring type of the relevant signature**, **runtime object type**, **match result**, and **whether advice actually ran**. One successful log line on a single call does not prove the pointcut covers all critical call paths.

## 11. Self-Practice Questions

Consider:

~~~java
Payment p = new CardPayment();
p.pay();
~~~

Assume `Payment` is an interface, and `CardPayment` implements it and overrides `pay()`.

**Declared type of `p`?** — `Payment`.

**Runtime type of the object?** — `CardPayment`.

**Can we assume the call point carries the signature of `CardPayment` merely because the object is `CardPayment`?** — No. You must check the join point kind and how signatures are formed.

**Can a condition selecting runtime target `instanceof CardPayment` match when called through a `Payment` variable?** — Yes, if the model supports that selection kind and the call path lies within interception scope.

**If a proxy wraps only some call paths, does a correct type condition guarantee advice runs for direct calls?** — No.

**If `PremiumCardPayment extends CardPayment`, does `getClass()==CardPayment.class` select `PremiumCardPayment` objects?** — No; `instanceof CardPayment` does.

**If you want to apply a common check to all implementations of `Payment`, what kind of information should you think in terms of?** — The shared contract and the set of points needing protection, combined with verifying all call paths, rather than relying on a single implementation class name.

## References

- [AspectJ Programming Guide – Signatures and Matching](https://eclipse.dev/aspectj/doc/latest/progguide/progguide.html): model examples on the difference between method call and method execution signatures.
- [AspectJ Language Semantics – Pointcuts](https://eclipse.dev/aspectj/doc/latest/progguide/semantics.html): AOP mechanism examples distinguishing signature conditions and runtime type conditions.
- [Java SE 17 – Method.getDeclaringClass()](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/Method.html#getDeclaringClass()): Reflection rules for a method's declaring type.

**Takeaway:** When reading or writing a pointcut, ask **"which declaration/signature's static type?"** and **"which object's runtime type?"**. Distinguishing them alongside join point kind, subtype relationships, and weaving scope helps select the right interception points in polymorphic programs.
