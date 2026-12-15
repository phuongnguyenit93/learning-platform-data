# Java 7 — MethodHandle: Composing Behavior with MethodHandles Combinators

## 1. Lesson Objectives

`java.lang.invoke.MethodHandle` is a typed reference to an operation that the JVM can invoke directly under a concrete signature. `MethodHandles` provides **combinators** to build new handles by composing existing handles: filtering arguments, transforming return values, fixing or permuting parameters, branching, catching exceptions, building loops, and cleanup.

Parent topic: **MethodHandle**. Specific topic: **Composing Behavior with MethodHandles Combinators**.

The core APIs of `java.lang.invoke` have existed since Java 7; additional combinators such as `countedLoop` and `tryFinally` arrived in Java 9. This lesson uses **Java 17+** to teach currently supported APIs, avoiding `sun.misc.Unsafe`, private JDK internals, illegal reflection, or legacy workarounds.

You will be able to:
- Determine the exact `MethodType` of original methods and adapters.
- Use `MethodHandles.lookup()`, `findStatic`, and `findVirtual` respecting access control.
- Combine `filterArguments` and `filterReturnValue` to build pipelines.
- Bind arguments via `insertArguments` or `bindTo`; add ignored parameters via `dropArguments`.
- Reorder, duplicate, and ignore arguments via `permuteArguments`.
- Branch via `guardWithTest`; catch specific exception types via `catchException`.
- Distinguish `foldArguments`, `collectArguments`, `asCollector`, and `asSpreader`.
- Use `asType` and `explicitCastArguments`, understanding conversion rules and overflow.
- Understand `invokeExact`, `invoke`, and `WrongMethodTypeException`.
- Compose control flow and cleanup via `countedLoop` and `tryFinally`.
- Choose maintainable code, manage thread safety/lookup permissions, and test thoroughly.

**Principle:** Combinators create **new adapted MethodHandles** without modifying the original method or bytecode. Type constraints are strictly enforced by `MethodType`; inspect `handle.type()` after every transformation.

## 2. MethodType: Signature Is Part of Behavior

`MethodType` stores **return type, parameter count, and parameter order**, without parameter names or method bodies. For example:

```java
MethodType type = MethodType.methodType(
    int.class, int.class, int.class);
MethodHandle add = MethodHandles.lookup().findStatic(
    Calculator.class, "add", type);
```

This is an **illustrative snippet**; there is no `Calculator` class here yet. If `Calculator` declares an accessible `static int add(int,int)`, the handle has type `(int,int)int`.

```text
MethodType: (String,int)boolean
               |      |     |
              arg0   arg1  return

MethodHandle: type() + target/adaptation + invocation semantics
```

When calling `invokeExact`, both argument types **and the return type inferred by the compiler at the call site** must match `type`. A missing or mismatched return cast triggers `WrongMethodTypeException` even when the target method is valid.

### 2.1. Type algebra example

```text
square:                   (int)int
parse:                    (String)int
filterArguments:          (String)int
label:                    (int)String
filterReturnValue:        (String)String
```

External input changed from `int` to `String` and output from `int` to `String`. The squaring logic did not change.

## 3. Lookup, Original Methods, and Access Control

`MethodHandles.lookup()` obtains a `Lookup` whose privileges are bound to the caller class. Common methods:

- `findStatic(Owner.class,name,type)` returns a handle to a static method.
- `findVirtual(Owner.class,name,type)` returns a handle with a **leading receiver** when invoked.
- `findConstructor(Owner.class,methodType(void.class,...))` looks up a constructor.
- `findGetter`/`findSetter` for permitted field access.
- `publicLookup()` provides only appropriate public access rights.

`lookup()` cannot read arbitrary private methods of other classes. `privateLookupIn` (Java 9+) must also obey module `opens`/access rules, not bypass boundaries globally. The runnable examples look up methods declared in the demo class itself so lookup privileges are valid.

## 4. Combinator Map

| Combinator | What it does |
| --- | --- |
| `filterArguments` | Preprocesses one or more parameters with unary filters |
| `filterReturnValue` | Postprocesses the target's return value |
| `insertArguments` | Freezes specific parameters to known values |
| `dropArguments` | Adds external parameters that the target ignores |
| `permuteArguments` | Swaps, duplicates, or skips input parameters |
| `guardWithTest` | Evaluates a boolean test and picks target or fallback |
| `catchException` | If target throws a matching exception, delegates to handler |
| `foldArguments` | Combiner computes a value while target can still reuse original inputs |
| `collectArguments` | Combines multiple inputs via filter and supplies one target argument |
| `asSpreader` | Spreads one array into multiple arguments |
| `asCollector` | Collects multiple positional arguments into one array |
| `asType` | Adapts via permitted conversions |
| `explicitCastArguments` | Adapts via explicit casts, potentially losing data |
| `identity`, `constant`, `empty` | Creates foundational handles for composition |
| `countedLoop` | Builds an iteration-counted loop |
| `tryFinally` | Ensures cleanup runs after target, even if target throws |

For every API, **inspect the type before and after**, instead of guessing from combinator names.

## 5. Program A — FilterPipelineDemo.java

Uses `filterArguments` to feed `String` into a parser before calling `square(int)`, then `filterReturnValue` to pass the result through `label(int)`.

```java
import java.lang.invoke.*;
import static java.lang.invoke.MethodType.methodType;

public final class FilterPipelineDemo {
 public static int parse(String text){return Integer.parseInt(text);}
 public static int square(int x){return x*x;}
 public static String label(int n){return "value="+n;}

 public static void main(String[] args)throws Throwable{
   MethodHandles.Lookup lookup=MethodHandles.lookup();
   MethodHandle parse=lookup.findStatic(
       FilterPipelineDemo.class,"parse",
       methodType(int.class,String.class));
   MethodHandle square=lookup.findStatic(
       FilterPipelineDemo.class,"square",
       methodType(int.class,int.class));
   MethodHandle label=lookup.findStatic(
       FilterPipelineDemo.class,"label",
       methodType(String.class,int.class));

   MethodHandle filtered=
       MethodHandles.filterArguments(square,0,parse);
   MethodHandle pipeline=
       MethodHandles.filterReturnValue(filtered,label);
   System.out.println("signature="+pipeline.type());
   System.out.println("result="+
       (String)pipeline.invokeExact("7"));
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 FilterPipelineDemo.java
java FilterPipelineDemo
```

**Verified stdout:**

```text
signature=(String)String
result=value=49
```

**Explanation:** The input filter takes `(String)int`, matching where the target needs `int`, so `filtered` has type `(String)int`. The output filter `label` has `(int)String`, matching `filtered`'s return type, so the final pipeline is `(String)String`. If input fails to parse, the exception propagates; filters do not automatically handle errors.

## 6. insertArguments and dropArguments

`insertArguments(target,pos,values...)` creates a new handle with one or more arguments pre-bound at `pos`. Binding an argument **removes it from the external parameter list**.

`dropArguments(target,pos,classes...)` works in the reverse direction: the adapter **accepts extra** arguments at `pos` and ignores them when calling `target`.

```text
decorate:           (String,int,String)String
insert prefix:      (int,String)String
insert suffix:      (int)String
drop dummy long:    (long,int)String
```

Caution: After binding a parameter, indices of remaining parameters shift. Do not reuse indices from the old type. Binding a mutable object also does not make it immutable or automatically thread-safe.

## 7. Program B — InsertDropDemo.java

```java
import java.lang.invoke.*;
import static java.lang.invoke.MethodType.methodType;

public final class InsertDropDemo{
 public static String decorate(String prefix,int n,String suffix){
   return prefix+n+suffix;
 }
 public static void main(String[] args)throws Throwable{
   MethodHandle base=MethodHandles.lookup().findStatic(
       InsertDropDemo.class,"decorate",
       methodType(String.class,
           String.class,int.class,String.class));
   MethodHandle prefix=
       MethodHandles.insertArguments(base,0,"ID:");
   MethodHandle both=
       MethodHandles.insertArguments(prefix,1,"!");
   MethodHandle extra=
       MethodHandles.dropArguments(both,0,long.class);

   System.out.println("signature="+extra.type());
   System.out.println("result="+
       (String)extra.invokeExact(999L,42));
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 InsertDropDemo.java
java InsertDropDemo
```

**Verified stdout:**

```text
signature=(long,int)String
result=ID:42!
```

`999L` is accepted and ignored; `decorate` receives only prefix `"ID:"`, int `42`, and suffix `"!"`.

## 8. permuteArguments: Reordering, Duplicating, Skipping

`permuteArguments(target,newType,reorder...)` selects incoming arguments from `newType` according to the indices in `reorder` to invoke `target`:

- `[1,0]` swaps two arguments.
- `[0,0]` passes **the same argument** twice.
- `[0,2]` skips argument 1 of a three-parameter incoming signature.

Constraints: `reorder.length` must equal target parameter count, indices must be valid in `newType`, and return type plus corresponding parameter types must **match identically**. This combinator does not parse, box, or convert `String` to `int`.

## 9. Program C — PermuteArgumentsDemo.java

```java
import java.lang.invoke.*;
import static java.lang.invoke.MethodType.methodType;

public final class PermuteArgumentsDemo{
 public static String join(String a,String b){return a+"|"+b;}
 public static void main(String[] args)throws Throwable{
   MethodHandle base=MethodHandles.lookup().findStatic(
       PermuteArgumentsDemo.class,"join",
       methodType(String.class,String.class,String.class));
   MethodHandle swapped=MethodHandles.permuteArguments(
       base,methodType(String.class,
           String.class,String.class),1,0);
   MethodHandle duplicate=MethodHandles.permuteArguments(
       base,methodType(String.class,String.class),0,0);
   MethodHandle ignored=MethodHandles.permuteArguments(
       base,methodType(String.class,
           String.class,String.class,String.class),0,2);
   System.out.println("swap="+
       (String)swapped.invokeExact("A","B"));
   System.out.println("duplicate="+
       (String)duplicate.invokeExact("X"));
   System.out.println("skipMiddle="+
       (String)ignored.invokeExact("P","ignored","Q"));
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 PermuteArgumentsDemo.java
java PermuteArgumentsDemo
```

**Verified stdout:**

```text
swap=B|A
duplicate=X|X
skipMiddle=P|Q
```

Duplication here duplicates the **reference/input**, without deep-copying. If the reference points to a mutable object, both parameters observe the same state.

## 10. guardWithTest: Branching

`guardWithTest(test,target,fallback)` builds a dynamic if/else:

- `test` must return `boolean`.
- `target` and `fallback` must share the same `MethodType`.
- `test` accepts a compatible prefix of the parameters.
- If `test` is true, invokes `target`; if false, invokes `fallback`.
- If `test` or a branch throws an exception, the guard **does not catch it automatically**; to handle it, wrap with `catchException`.

```text
isEven(int) -> boolean
  true  -> even(int) -> String
  false -> odd(int)  -> String
combined type: (int)String
```

## 11. Program D — GuardWithTestDemo.java

```java
import java.lang.invoke.*;
import static java.lang.invoke.MethodType.methodType;

public final class GuardWithTestDemo{
 public static boolean isEven(int n){return n%2==0;}
 public static String even(int n){return n+":even";}
 public static String odd(int n){return n+":odd";}

 public static void main(String[] args)throws Throwable{
   MethodHandles.Lookup lookup=MethodHandles.lookup();
   MethodHandle pred=lookup.findStatic(
       GuardWithTestDemo.class,"isEven",
       methodType(boolean.class,int.class));
   MethodHandle a=lookup.findStatic(
       GuardWithTestDemo.class,"even",
       methodType(String.class,int.class));
   MethodHandle b=lookup.findStatic(
       GuardWithTestDemo.class,"odd",
       methodType(String.class,int.class));
   MethodHandle guarded=
       MethodHandles.guardWithTest(pred,a,b);
   System.out.println("signature="+guarded.type());
   System.out.println("four="+
       (String)guarded.invokeExact(4));
   System.out.println("five="+
       (String)guarded.invokeExact(5));
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 GuardWithTestDemo.java
java GuardWithTestDemo
```

**Verified stdout:**

```text
signature=(int)String
four=4:even
five=5:odd
```

A guard does not enforce access privileges or create transactions. Two branches with identical signatures can still have very different side effects and must be tested accordingly.

## 12. catchException: Handling a Specific Exception

`catchException(target,exType,handler)` returns a handle with the same type as `target`; if `target` throws a `Throwable` matching `exType`, `handler` is invoked.

```text
target:   (int,int)int
handler:  (ArithmeticException,int,int)int
adapted:  (int,int)int
```

`handler` takes the exception as its first parameter, shares `target`'s return type, and may accept a prefix of the original arguments. If `target` succeeds, `handler` does not run. Non-matching exceptions continue to propagate.

Do not catch `Throwable` overly broadly and swallow serious errors. Choose a meaningful policy: returning a sentinel like `-1` is a teaching example, not automatically right for every business domain.

## 13. Program E — CatchExceptionDemo.java

```java
import java.lang.invoke.*;
import static java.lang.invoke.MethodType.methodType;

public final class CatchExceptionDemo{
 public static int divide(int a,int b){return a/b;}
 public static int fallback(
     ArithmeticException exception,int a,int b){
   return -1;
 }
 public static void main(String[] args)throws Throwable{
   MethodHandles.Lookup lookup=MethodHandles.lookup();
   MethodHandle div=lookup.findStatic(
       CatchExceptionDemo.class,"divide",
       methodType(int.class,int.class,int.class));
   MethodHandle catcher=lookup.findStatic(
       CatchExceptionDemo.class,"fallback",
       methodType(int.class,
           ArithmeticException.class,int.class,int.class));
   MethodHandle safe=MethodHandles.catchException(
       div,ArithmeticException.class,catcher);
   System.out.println("normal="+
       (int)safe.invokeExact(8,2));
   System.out.println("zero="+
       (int)safe.invokeExact(8,0));
   System.out.println("signature="+safe.type());
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 CatchExceptionDemo.java
java CatchExceptionDemo
```

**Verified stdout:**

```text
normal=4
zero=-1
signature=(int,int)int
```

`ArithmeticException` is caught on division by zero; returning `-1` merely demonstrates wiring the handler. In real systems, if `-1` is a valid domain value or failures must be logged, do not return silent sentinels.

## 14. foldArguments: Precomputing While Reusing Original Inputs

`foldArguments(target,combiner)` computes a value using `combiner`, passes that value into `target`, and still passes the original arguments to `target`.

For example:
- `multiply(a,b)` → product.
- `combine(product,a,b)` → `product+a+b`.
- The folded handle has type `(int,int)int`, computing `a*b+a+b`.

Exact types and layout must match; `combiner` is not an arbitrary filter. `combiner` executes before `target`, so if `combiner` throws an exception, `target` does not run.

## 15. Program F — FoldArgumentsDemo.java

```java
import java.lang.invoke.*;
import static java.lang.invoke.MethodType.methodType;

public final class FoldArgumentsDemo{
 public static int multiply(int a,int b){return a*b;}
 public static int combine(int product,int a,int b){
   return product+a+b;
 }
 public static void main(String[] args)throws Throwable{
   MethodHandles.Lookup l=MethodHandles.lookup();
   MethodHandle mul=l.findStatic(
       FoldArgumentsDemo.class,"multiply",
       methodType(int.class,int.class,int.class));
   MethodHandle comb=l.findStatic(
       FoldArgumentsDemo.class,"combine",
       methodType(int.class,int.class,int.class,int.class));
   MethodHandle fold=MethodHandles.foldArguments(comb,mul);
   System.out.println("signature="+fold.type());
   System.out.println("result="+
       (int)fold.invokeExact(3,4));
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 FoldArgumentsDemo.java
java FoldArgumentsDemo
```

**Verified stdout:**

```text
signature=(int,int)int
result=19
```

`3*4+3+4=19`. This clearly distinguishes `foldArguments` from simply replacing an input with an output filter.

## 16. collectArguments: Preprocessing Multiple Inputs

`collectArguments(target,pos,filter)` takes a subsequence of external call parameters, passes them to `filter`, and substitutes `filter`'s result into one parameter slot of `target`.

```text
combine: (String a,String b)String -> "A-B"
wrap:    (String combined,String suffix)String -> "[A-B]!"
collectArguments(wrap,0,combine):
         (String,String,String)String
```

Unlike `foldArguments`, `target` in this example needs only the **combined result** and suffix, not `A` and `B` again as two separate arguments.

**Do not confuse the names:** `collectArguments` is a static method on `MethodHandles`, whereas `asCollector` is an instance method on `MethodHandle` that packs positional arguments into an array.

## 17. Program G — CollectArgumentsDemo.java

```java
import java.lang.invoke.*;
import static java.lang.invoke.MethodType.methodType;

public final class CollectArgumentsDemo{
 public static String combine(String a,String b){
   return a+"-"+b;
 }
 public static String wrap(String combined,String suffix){
   return "["+combined+"]"+suffix;
 }
 public static void main(String[] args)throws Throwable{
   MethodHandles.Lookup l=MethodHandles.lookup();
   MethodHandle filt=l.findStatic(
       CollectArgumentsDemo.class,"combine",
       methodType(String.class,String.class,String.class));
   MethodHandle target=l.findStatic(
       CollectArgumentsDemo.class,"wrap",
       methodType(String.class,String.class,String.class));
   MethodHandle collected=
       MethodHandles.collectArguments(target,0,filt);
   System.out.println("signature="+collected.type());
   System.out.println("result="+
       (String)collected.invokeExact("A","B","!"));
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 CollectArgumentsDemo.java
java CollectArgumentsDemo
```

**Verified stdout:**

```text
signature=(String,String,String)String
result=[A-B]!
```

Filter `combine` consumes two `String`s and returns one `String`. `wrap` still receives a `suffix` `String` to build the output.

## 18. Array Adapters: asSpreader and asCollector

`handle.asSpreader(String[].class,3)` converts a handle taking three `String`s into a handle taking **one `String[]`**. Conversely, `handle.asCollector(String[].class,3)` converts a handle taking `String[]` into a handle taking **three `String`s**, allocating the array upon invocation.

```text
join:         (String,String,String)String
asSpreader:   (String[])String

bracket:      (String[])String
asCollector:  (String,String,String)String
```

Supply the exact array type and count; spreading an array whose length does not match the required count throws `IllegalArgumentException`. This is **method-call arity** adaptation, not a Java Stream collector.

## 19. Program H — SpreadCollectDemo.java

```java
import java.lang.invoke.*;
import java.util.Arrays;
import static java.lang.invoke.MethodType.methodType;

public final class SpreadCollectDemo{
 public static String join(String a,String b,String c){
   return a+"-"+b+"-"+c;
 }
 public static String bracket(String[] items){
   return "["+String.join(",",items)+"]";
 }
 public static void main(String[] args)throws Throwable{
   MethodHandles.Lookup l=MethodHandles.lookup();
   MethodHandle three=l.findStatic(
       SpreadCollectDemo.class,"join",
       methodType(String.class,
           String.class,String.class,String.class));
   MethodHandle spread=three.asSpreader(String[].class,3);
   MethodHandle array=l.findStatic(
       SpreadCollectDemo.class,"bracket",
       methodType(String.class,String[].class));
   MethodHandle collect=array.asCollector(String[].class,3);
   System.out.println("spreader="+
       (String)spread.invokeExact(
           new String[]{"A","B","C"}));
   System.out.println("collector="+
       (String)collect.invokeExact("X","Y","Z"));
   System.out.println("spreaderType="+spread.type());
   System.out.println("collectorType="+collect.type());
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 SpreadCollectDemo.java
java SpreadCollectDemo
```

**Verified stdout:**

```text
spreader=A-B-C
collector=[X,Y,Z]
spreaderType=(String[])String
collectorType=(String,String,String)String
```

`Arrays` is imported but unused in this example and does not affect compilation. Production code can combine `permuteArguments` with spread/collect, tracking signatures carefully.

## 20. asType: Conditional Type Conversions

`MethodHandle.asType(newType)` builds an adapter capable of boxing, unboxing, primitive widening, and reference casting where permitted by MethodHandle conversion rules.

For example, `doubled(int)int` to `(Integer)long`:
- Accepts `Integer`.
- Unboxes to `int`.
- Calls `doubled`.
- Widens `int` result to `long`.

**There is no automatic `String`-to-`int` parsing.** `asType` cannot replace `Integer.parseInt`.

### 20.1. When do errors occur?

A disallowed conversion causes `asType` to throw `WrongMethodTypeException` when building the adapter. A type-valid conversion with an incompatible runtime value throws `ClassCastException` or `NullPointerException` at invocation time.

## 21. Program I — AsTypeDemo.java

```java
import java.lang.invoke.*;
import static java.lang.invoke.MethodType.methodType;

public final class AsTypeDemo{
 public static int doubled(int n){return n*2;}
 public static void main(String[] args)throws Throwable{
   MethodHandle original=MethodHandles.lookup().findStatic(
       AsTypeDemo.class,"doubled",
       methodType(int.class,int.class));
   MethodHandle adapted=original.asType(
       methodType(long.class,Integer.class));
   boolean invalidRejected=false;
   try{
     original.asType(
         methodType(int.class,String.class));
   }catch(WrongMethodTypeException expected){
     invalidRejected=true;
   }
   System.out.println("adaptedType="+adapted.type());
   System.out.println("adaptedValue="+
       (long)adapted.invokeExact(Integer.valueOf(6)));
   System.out.println("invalidAdaptationRejected="+
       invalidRejected);
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 AsTypeDemo.java
java AsTypeDemo
```

**Verified stdout:**

```text
adaptedType=(Integer)long
adaptedValue=12
invalidAdaptationRejected=true
```

If you genuinely need to handle `"6"`, write `parse(String)int` and apply `filterArguments`. Do not attempt to bypass restrictions with unchecked casts.

## 22. invokeExact Requires Matching the Return Expression Type Too

`MethodHandle.invokeExact` is a signature-polymorphic method. Static types of inputs and return at **the call site** dictate the method type the JVM demands.

Suppose a handle actually has type `(int)int`:

```java
int value=(int)handle.invokeExact(3);      // exact
long x=(long)handle.invokeExact(3);       // wrong return at call site
int y=(int)handle.invokeExact("3");       // wrong argument at call site
```

This is an **illustrative snippet** without defining `handle`. The latter two lines throw `WrongMethodTypeException` when invoked without proper adaptation, even though Java supports primitive conversions in other contexts.

## 23. Program J — InvokeExactTypesDemo.java

```java
import java.lang.invoke.*;
import static java.lang.invoke.MethodType.methodType;

public final class InvokeExactTypesDemo{
 public static int inc(int v){return v+1;}
 public static void main(String[] args)throws Throwable{
   MethodHandle handle=MethodHandles.lookup().findStatic(
       InvokeExactTypesDemo.class,"inc",
       methodType(int.class,int.class));
   boolean caught=false;
   try{
     int ignored=(int)handle.invokeExact("3");
   }catch(WrongMethodTypeException expected){
     caught=true;
   }
   System.out.println("exact="+
       (int)handle.invokeExact(3));
   System.out.println("wrongMethodTypeCaught="+caught);
   System.out.println("reportedType="+handle.type());
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 InvokeExactTypesDemo.java
java InvokeExactTypesDemo
```

**Verified stdout:**

```text
exact=4
wrongMethodTypeCaught=true
reportedType=(int)int
```

The failure on `"3"` is not a parsing failure; **no parsing was attempted**. The caller requested signature `(String)int` while the handle is `(int)int`.

## 24. identity, constant, empty: Foundational Building Blocks

- `MethodHandles.identity(int.class)` → `(int)int`, returns its input.
- `MethodHandles.constant(String.class,"READY")` → `()String`, returns the constant.
- `MethodHandles.empty(methodType(int.class))` → `()int`, returns `0`.
- `dropArguments` can adapt a constant into a callback accepting extra ignored parameters.

`empty` was added in Java 9 and remains current in Java 17. It produces default values (zero/null/void) and **is not a meaningful business fallback**. Never default to `0` as a success value when an input is invalid.

## 25. Program K — ConstantIdentityDemo.java

```java
import java.lang.invoke.*;
import static java.lang.invoke.MethodType.methodType;

public final class ConstantIdentityDemo{
 public static void main(String[] args)throws Throwable{
   MethodHandle constant=
       MethodHandles.constant(String.class,"READY");
   MethodHandle identity=
       MethodHandles.identity(int.class);
   MethodHandle ignored=
       MethodHandles.dropArguments(
           constant,0,int.class,boolean.class);
   System.out.println("constant="+
       (String)constant.invokeExact());
   System.out.println("identity="+
       (int)identity.invokeExact(9));
   System.out.println("ignored="+
       (String)ignored.invokeExact(7,false));
   System.out.println("emptyInteger="+
       (int)MethodHandles.empty(
           methodType(int.class)).invokeExact());
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 ConstantIdentityDemo.java
java ConstantIdentityDemo
```

**Verified stdout:**

```text
constant=READY
identity=9
ignored=READY
emptyInteger=0
```

You can use `dropArguments(constant,0,...)` to supply a guard fallback matching the target type, though if context or logging is needed, use a real handler method.

## 26. Composing Multiple Combinators into a Pipeline with Validation and Recovery

Goal: accept a `String`, parse to `int`, branch on positive vs negative, return a `String`; if parsing fails, return a dedicated message.

```text
                input String
                    |
            parse(String)int
                    |
            guardWithTest(int)
               /          \
         nonnegative      negative
             |               |
            "ok:n"      "negative:n"
               \          /
                 String result
                      |
     catchException(NumberFormatException)
                      |
                 "invalid:..."
```

Steps:
1. `guardWithTest` over `(int)boolean` and two `(int)String` branches.
2. `filterArguments(guarded,0,parse)` producing `(String)String`.
3. `catchException(parsed,NumberFormatException,handler)` keeping `(String)String`.

**Wrapping order matters critically**: if `catchException` wraps only the guard before `parse` is attached, parser exceptions fall **outside** the catch scope.

## 27. Program L — ComposedPipelineDemo.java

```java
import java.lang.invoke.*;
import static java.lang.invoke.MethodType.methodType;

public final class ComposedPipelineDemo{
 public static int parse(String s){return Integer.parseInt(s);}
 public static boolean nonnegative(int n){return n>=0;}
 public static String positive(int n){return "ok:"+n;}
 public static String negative(int n){return "negative:"+n;}
 public static String recover(NumberFormatException e,String s){
   return "invalid:"+s;
 }

 public static void main(String[] args)throws Throwable{
   MethodHandles.Lookup l=MethodHandles.lookup();
   MethodHandle parse=l.findStatic(
       ComposedPipelineDemo.class,"parse",
       methodType(int.class,String.class));
   MethodHandle pred=l.findStatic(
       ComposedPipelineDemo.class,"nonnegative",
       methodType(boolean.class,int.class));
   MethodHandle a=l.findStatic(
       ComposedPipelineDemo.class,"positive",
       methodType(String.class,int.class));
   MethodHandle b=l.findStatic(
       ComposedPipelineDemo.class,"negative",
       methodType(String.class,int.class));
   MethodHandle guarded=
       MethodHandles.guardWithTest(pred,a,b);
   MethodHandle parsed=
       MethodHandles.filterArguments(guarded,0,parse);
   MethodHandle handler=l.findStatic(
       ComposedPipelineDemo.class,"recover",
       methodType(String.class,
           NumberFormatException.class,String.class));
   MethodHandle safe=MethodHandles.catchException(
       parsed,NumberFormatException.class,handler);
   System.out.println("type="+safe.type());
   System.out.println("ok="+
       (String)safe.invokeExact("12"));
   System.out.println("negative="+
       (String)safe.invokeExact("-3"));
   System.out.println("bad="+
       (String)safe.invokeExact("abc"));
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 ComposedPipelineDemo.java
java ComposedPipelineDemo
```

**Verified stdout:**

```text
type=(String)String
ok=ok:12
negative=negative:-3
bad=invalid:abc
```

One pipeline handle processes three paths: success, negative branch, and parse failure. This illustrates intentional exception recovery; production systems should define explicit error types and validation policies.

## 28. bindTo: Binding the Receiver of a Virtual Method

`lookup.findVirtual(String.class,"concat", methodType(String.class,String.class))` creates a handle with a leading receiver of type `(String,String)String`. `bindTo("Hi, ")` fixes the receiver and returns `(String)String`.

`bindTo` applies to the first reference parameter. To bind primitives or parameters at other indices, use `insertArguments`.

## 29. Program M — BindToDemo.java

```java
import java.lang.invoke.*;
import static java.lang.invoke.MethodType.methodType;

public final class BindToDemo{
 public static void main(String[] args)throws Throwable{
   MethodHandle concat=MethodHandles.lookup().findVirtual(
       String.class,"concat",
       methodType(String.class,String.class));
   MethodHandle bound=concat.bindTo("Hi, ");
   System.out.println("type="+bound.type());
   System.out.println("output="+
       (String)bound.invokeExact("Java"));
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 BindToDemo.java
java BindToDemo
```

**Verified stdout:**

```text
type=(String)String
output=Hi, Java
```

With a mutable receiver, the bound handle retains the reference and exposes mutations and side effects; no deep copy occurs.

## 30. countedLoop: Combinator Representing Loops

`MethodHandles.countedLoop(iterations,init,body)` was introduced in Java 9 and remains current in Java 17.

- `iterations` returns `int` iteration count.
- `init` initializes a loop variable, or may be `null` to use the default.
- `body` receives the current state and `int` loop index, returning the updated state (when non-void).
- The counter starts at `0` and increments up to the iteration count.
- Start/end overloads exist for custom ranges.

```text
n = 4, initial sum = 0
i=0 -> sum=1
i=1 -> sum=3
i=2 -> sum=6
i=3 -> sum=10
return 10
```

A standard `for` loop is usually more readable for static code. Loop combinators are intended for frameworks **dynamically generating** behavior chains purely out of `MethodHandle`s.

## 31. Program N — CountedLoopDemo.java

```java
import java.lang.invoke.*;
import static java.lang.invoke.MethodType.methodType;

public final class CountedLoopDemo{
 public static int step(int sum,int index){
   return sum+index+1;
 }
 public static void main(String[] args)throws Throwable{
   MethodHandle n=MethodHandles.identity(int.class);
   MethodHandle body=MethodHandles.lookup().findStatic(
       CountedLoopDemo.class,"step",
       methodType(int.class,int.class,int.class));
   MethodHandle loop=
       MethodHandles.countedLoop(n,null,body);
   System.out.println("type="+loop.type());
   System.out.println("sum4="+
       (int)loop.invokeExact(4));
   System.out.println("sum0="+
       (int)loop.invokeExact(0));
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 CountedLoopDemo.java
java CountedLoopDemo
```

**Verified stdout:**

```text
type=(int)int
sum4=10
sum0=0
```

`identity(int.class)` acts as the iteration-count handle. `init=null` initializes the state to `0`, and each step adds `index+1` in `step(sum,index)`.

## 32. tryFinally: Cleanup Does Not Mean Exception Recovery

`MethodHandles.tryFinally(target,cleanup)` (Java 9+) invokes `cleanup` whether `target` succeeds or throws a `Throwable`. Signature rules:

- `cleanup` receives `Throwable` first: `null` on normal return, the actual exception when `target` fails.
- If `target` has a non-void return type, `cleanup` receives the **result value** second (or a default placeholder when `target` throws).
- `cleanup` may also accept a prefix of original arguments.
- `cleanup` has the **same return type** as `target`, allowing it to alter the return value on normal completion.
- If `target` throws, that exception is still rethrown unless `cleanup` throws another exception first.

```text
target:  (int)int
cleanup: (Throwable,int result,int input)int
adapter: (int)int
```

`tryFinally` **must not** be used in place of `catchException` to turn failures into successes. If `cleanup` throws while handling another failure, the cleanup exception can mask the root cause, so define a clear error strategy.

## 33. Program O — TryFinallyDemo.java

```java
import java.lang.invoke.*;
import static java.lang.invoke.MethodType.methodType;

public final class TryFinallyDemo{
 static int cleanups=0;
 static boolean sawFailure=false;
 public static int risky(int n){
   if(n<0)throw new IllegalArgumentException("negative");
   return n*3;
 }
 public static int cleanup(Throwable problem,int original,int n){
   cleanups++;
   if(problem!=null)sawFailure=true;
   return original+1;
 }
 public static void main(String[] args)throws Throwable{
   MethodHandles.Lookup l=MethodHandles.lookup();
   MethodHandle action=l.findStatic(
       TryFinallyDemo.class,"risky",
       methodType(int.class,int.class));
   MethodHandle cleanup=l.findStatic(
       TryFinallyDemo.class,"cleanup",
       methodType(int.class,
           Throwable.class,int.class,int.class));
   MethodHandle mh=MethodHandles.tryFinally(action,cleanup);
   System.out.println("type="+mh.type());
   System.out.println("normal="+
       (int)mh.invokeExact(4));
   boolean threw=false;
   try{
     int ignored=(int)mh.invokeExact(-1);
   }catch(IllegalArgumentException e){
     threw=true;
   }
   System.out.println("exceptionRethrown="+threw);
   System.out.println("cleanupCount="+cleanups);
   System.out.println("cleanupSawFailure="+sawFailure);
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 TryFinallyDemo.java
java TryFinallyDemo
```

**Verified stdout:**

```text
type=(int)int
normal=13
exceptionRethrown=true
cleanupCount=2
cleanupSawFailure=true
```

The normal path computes `12`, then `cleanup` returns `13`. The failure path still runs `cleanup`, yet `IllegalArgumentException` is rethrown. The demo's static counters assume a single thread; concurrent invocations require synchronizing shared state.

## 34. explicitCastArguments: Explicit Casting Can Lose Data

`MethodHandles.explicitCastArguments(target,newType)` adapts types using explicit casts, permitting narrowing rejected by `asType`.

Casting `int 130` to `byte` yields `-126`, because `byte` is 8-bit signed. For IDs, money, ages, or security values, this can cause **severe data corruption**. Use explicit narrowing only intentionally and test range/truncation behavior.

## 35. Program P — ExplicitCastDemo.java

```java
import java.lang.invoke.*;
import static java.lang.invoke.MethodType.methodType;

public final class ExplicitCastDemo{
 public static byte echo(byte v){return v;}
 public static void main(String[] args)throws Throwable{
   MethodHandle byteEcho=MethodHandles.lookup().findStatic(
       ExplicitCastDemo.class,"echo",
       methodType(byte.class,byte.class));
   MethodHandle cast=MethodHandles.explicitCastArguments(
       byteEcho,methodType(int.class,int.class));
   boolean noAsType=false;
   try{
     byteEcho.asType(
         methodType(int.class,int.class));
   }catch(WrongMethodTypeException e){
     noAsType=true;
   }
   System.out.println("type="+cast.type());
   System.out.println("narrowed130="+
       (int)cast.invokeExact(130));
   System.out.println("asTypeNarrowingRejected="+noAsType);
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 ExplicitCastDemo.java
java ExplicitCastDemo
```

**Verified stdout:**

```text
type=(int)int
narrowed130=-126
asTypeNarrowingRejected=true
```

A cast permitted by the JVM is not automatically valid in the domain. To reject overflow, use explicit validation or checked conversions instead of silent narrowing.

## 36. Comparing Commonly Confused Combinators

| Need | API |
| --- | --- |
| Unary filter per parameter | `filterArguments` |
| Postprocess return value | `filterReturnValue` |
| Multiple inputs filtered into one target argument | `collectArguments` |
| Combiner computes a value while target still reuses original inputs | `foldArguments` |
| Collect positional arguments into an array | `asCollector` |
| Spread an array into positional arguments | `asSpreader` |
| Fix known argument values | `insertArguments` |
| Accept unused arguments | `dropArguments` |
| Swap/duplicate/skip input positions | `permuteArguments` |
| Select one of two branches via boolean predicate | `guardWithTest` |
| Recover from a matching exception | `catchException` |
| Always run cleanup (success or failure) | `tryFinally` |
| Supported boxing/unboxing/widening/casting | `asType` |
| Controlled explicit narrowing | `explicitCastArguments` |

**Major pitfall:** Do not assume `collect`, `fold`, and `filter` are interchangeable because of their names. Each combinator enforces distinct rules for **positions, parameter counts, and return types**.

## 37. Errors When Creating Adapters vs Invoking Handles

| Error | When |
| --- | --- |
| `NoSuchMethodException` | `findStatic/findVirtual` cannot find a method with exact signature |
| `IllegalAccessException` | Lookup lacks access privileges |
| `IllegalArgumentException` | Invalid combinator types, positions, or counts |
| `WrongMethodTypeException` | Disallowed `asType` conversion or wrong `invokeExact` call-site type |
| `ClassCastException` | Invalid runtime reference cast when conversion is type-valid |
| `NullPointerException` | Unboxing `null`, or `null` passed to a non-null API parameter |
| `NumberFormatException` | Target/parser throws on non-numeric text |
| `ArithmeticException` | Target division by zero |
| Throwable from cleanup | `tryFinally` cleanup throws and masks root cause |

Never catch `Throwable` broadly and always return a default as if nothing failed. Errors during **adapter construction** are typically coding/configuration bugs to fix, whereas errors during **target invocation** may be data/business failures requiring a handling policy.

### 37.1. invoke vs invokeExact

`invokeExact` requires exact call-site typing. `invoke` permits conversions compatible with `asType`. `invokeWithArguments` is a generic bridge that boxes, converts, and allocates; avoid using it gratuitously on hot paths.

`MethodHandle` generally throws target exceptions directly rather than wrapping them in `InvocationTargetException` like reflection's `Method.invoke`. Catch exceptions matching the invoked target API.

### 37.2. MethodType differs from parameter names

`MethodType` records only types and arity, not business parameter names. Two `String` parameters can be swapped while remaining type-valid, yet producing wrong logic. Unit tests must verify **semantic output**, not merely types.

## 38. Designing Safe Pipelines

Step 1: Write down the target's `MethodType` and the desired external signature.

Step 2: Classify the transformation:
- Input/output values → filters.
- Arity/positions → insert/drop/permute/collector/spreader.
- Branching/errors → guard/catch/tryFinally.
- Loops → `countedLoop` or ordinary Java logic.

Step 3: After every combinator, verify `handle.type()` and `MethodType` constraints.

Step 4: Test happy paths, invalid data, exception paths, nulls, overflow, argument positions, array lengths, and side effects.

Step 5: Use `invokeExact` with the exact return type. Never use unchecked conversions to hide mismatches.

Step 6: Cache configured handles if reused; avoid recreating lookups/adapters needlessly inside hot loops.

Step 7: When the target holds mutable state, enforce thread safety and ownership on the target/receiver itself.

## 39. Combinator Order Affects Exception Scope

Consider:

```text
catchException(filterArguments(target,parse),handler):
  catches exceptions from parse AND target.

filterArguments(catchException(target,handler),parse):
  catches exceptions from target, NOT parser.
```

Similarly:
- `guardWithTest` fallback runs only when the predicate returns `false`, not when `target` throws.
- `tryFinally` cleanup still runs when `target` throws, and the exception propagates.
- `foldArguments` combiner side effects happen before `target`; if `target` throws, `combiner` is not rolled back.
- If `collectArguments`'s filter throws, `target` does not run yet.
- `permuteArguments` can alter side-effect semantics when `target` receives arguments in a different order.
- `insertArguments` can retain references to mutable or privileged objects long-term.

When interacting with databases, files, networks, or stateful resources, a `MethodHandle` chain **provides no atomic transaction**. Manage transactions, cleanup, retries, and idempotency at the application layer.

## 40. Thread Safety, Access Control, and Performance

A `MethodHandle` can be reused across multiple threads, yet the underlying methods, receivers, and filters **are not automatically thread-safe**. When binding mutable objects, counters, or stateful services, use synchronization, immutable configuration, or thread confinement.

On security:
- Lookup enforces caller privileges and module boundaries.
- Never use reflection or `Unsafe` to reach private JDK internals.
- Never take arbitrary class/method names from users to construct privileged handles.
- Binding a privileged object into a handle and sharing that handle can leak capabilities.
- `WrongMethodTypeException` is a type check, **not an authorization check**.

On performance:
- The JIT can optimize and inline, though not every chain is guaranteed faster than direct calls or lambdas.
- Avoid rebuilding lookups/handles on every request when a pipeline is stable.
- Measure throughput/latency with warmed-up benchmarks such as JMH, not a single `System.nanoTime()`.
- `invokeWithArguments` can incur boxing and array-conversion overhead.
- For simple static business logic, a regular Java method or lambda is usually clearer and easier to maintain.

## 41. Test Matrix of All 16 Programs

| Program | What was verified | Result |
| --- | --- | --- |
| `FilterPipelineDemo` | input/output filters | `(String)String`, value=49 |
| `InsertDropDemo` | bind and ignore arguments | `(long,int)String`, ID:42! |
| `PermuteArgumentsDemo` | reorder, duplicate, skip | B\|A, X\|X, P\|Q |
| `GuardWithTestDemo` | predicate if/else | 4:even, 5:odd |
| `CatchExceptionDemo` | exception handler | normal 4, divide zero -1 |
| `FoldArgumentsDemo` | precompute and reuse inputs | result 19 |
| `CollectArgumentsDemo` | multi-argument filter | [A-B]! |
| `SpreadCollectDemo` | array vs positional args | A-B-C, [X,Y,Z] |
| `AsTypeDemo` | boxing/unboxing/widening | value 12, invalid rejected |
| `InvokeExactTypesDemo` | exact call-site signature | correct 4, wrong exception |
| `ConstantIdentityDemo` | constant/identity/empty | READY/9/READY/0 |
| `ComposedPipelineDemo` | guard/filter/catch | ok/negative/invalid |
| `BindToDemo` | virtual receiver binding | Hi, Java |
| `CountedLoopDemo` | counted loop state | sum4 10, sum0 0 |
| `TryFinallyDemo` | normal/error cleanup | cleanup2, exception rethrown |
| `ExplicitCastDemo` | explicit narrowing | int 130→-126 |

All 16 standalone classes above were tested with `javac --release 17 -encoding UTF-8` and ran cleanly; stdout shown for each example is verified actual output. Examples use public Java SE 17 APIs without external libraries, servers, or network calls.

**Do not assert:** fixed method-handle runtime speed, thread scheduling order, internal JVM implementation details, or that a type-valid conversion is automatically business-valid.

**Do assert:** `handle.type()`, happy-path outputs, exact exception types, cleanup execution, overload/arity behavior, and intended side effects.

## 42. Common Mistakes

1. Assuming `MethodHandle` is identical to `java.lang.reflect.Method`.
2. Failing to check `type()` after filter/insert/permute.
3. Omitting the return cast in `invokeExact`.
4. Using `invokeExact` like `invoke` expecting automatic boxing.
5. Expecting `asType` to parse `String` into numbers.
6. Using `explicitCastArguments` and ignoring overflow.
7. Using stale parameter indices after `insertArguments` reduces arity.
8. Assuming `dropArguments` removes an original parameter.
9. Assuming `permuteArguments` reorders from target rather than `newType`.
10. Assuming `permuteArguments` converts types automatically.
11. Passing non-unary filters to `filterArguments`.
12. Having a guard predicate return `String` instead of `boolean`.
13. Giving two guard branches different `MethodType`s.
14. Assuming guard fallback runs when `target` throws.
15. Giving `catchException` handler a different return type from `target`.
16. Catching `Throwable` broadly and masking critical errors.
17. Assuming `tryFinally` recovers from exceptions.
18. Letting cleanup throw a new exception that masks the original error.
19. Confusing `collectArguments` with `asCollector`.
20. Confusing `foldArguments` with `filterArguments`.
21. Passing wrong array type/count to `asSpreader`/`asCollector`.
22. Assuming `bindTo` works on primitive parameters.
23. Holding a mutable bound object without a thread-safety policy.
24. Using lookup to bypass private or module access.
25. Assuming a high-privilege `MethodHandle` is safe to share freely.
26. Rebuilding chains on every call, ignoring setup overhead.
27. Benchmarking without warm-up or control groups.
28. Using `MethodHandles` for simple static code, hurting readability.
29. Neglecting exception paths when composing parsers, guards, and fallbacks.
30. Substituting type compatibility for business validation.
31. Ignoring transaction policies when targets have side effects.
32. Mistaking Java 9+ method-handle combinators for original Java 7 features.
33. Overusing `invokeWithArguments` in hot loops.
34. Using unchecked casts to hide code bugs.
35. Failing to test module/classloader access in deployment environments.

## 43. Exercises with Answers

**1.** What does `MethodType` store? **Return type and ordered list of parameter types**.

**2.** How does `filterArguments` differ from `filterReturnValue`? **Filters inputs before target vs output after target**.

**3.** Filtering `(int)int` with `(String)int` yields what type? **`(String)int`**.

**4.** Adding an output filter `(int)String` yields what type? **`(String)String`**.

**5.** What does `insertArguments` do? **Binds values at positions, reducing external parameters**.

**6.** Does `dropArguments` pass extra data to `target`? **No; the adapter accepts and ignores them**.

**7.** What does reorder `[1,0]` do? **Swaps two input positions**.

**8.** What does reorder `[0,0]` do? **Duplicates the same input reference into two positions**.

**9.** What type must `guardWithTest`'s test return? **boolean**.

**10.** How must guard target and fallback types relate? **Identical `MethodType`**.

**11.** If a guard's target throws, does the fallback run automatically? **No**.

**12.** Can `catchException` catch a specific exception class? **Yes**.

**13.** What must `catchException`'s handler return? **Same return type as `target`**.

**14.** Can `foldArguments` still pass original inputs to `target`? **Yes**.

**15.** When is `collectArguments` used? **Multiple inputs combined into one argument for `target`**.

**16.** How does `asCollector` differ from `collectArguments`? **Packs positional arguments into an array**.

**17.** `asSpreader` turns three `String`s into what input type? **String[]**.

**18.** Can `asType` perform `Integer→int→long`? **Yes, permitted conversions**.

**19.** Does `asType` perform `String→int` numeric parsing? **No**.

**20.** Does `invokeExact` require matching return type? **Yes**.

**21.** Is `WrongMethodTypeException` an access error or a type error? **Type mismatch**.

**22.** What does `identity(int.class).invokeExact(9)` return? **9**.

**23.** How many parameters does `constant(String.class,"READY")` take? **None**.

**24.** What does `empty(methodType(int.class))` return? **0**.

**25.** What does `bindTo` on `String.concat` bind? **The leading reference receiver**.

**26.** What is `countedLoop` sum for `1..4`? **10**.

**27.** Does `tryFinally` run cleanup when `target` throws? **Yes**.

**28.** Does a normal return from cleanup when `target` throws convert failure to success? **No**.

**29.** What does `explicitCastArguments` `int 130→byte→int` yield? **-126**.

**30.** Does `MethodHandles` modify the original method's bytecode? **No**.

**31.** What can `lookup.findStatic` throw on wrong type? **NoSuchMethodException**.

**32.** Does `lookup()` grant access to all private classes? **No**.

**33.** Does `MethodHandle` automatically guarantee thread safety for its target? **No**.

**34.** Are `MethodHandles` always faster than direct Java methods? **No guarantee**.

**35.** To catch exceptions from both parser and target, should catch wrap outside or inside the filter? **Wrap outside the entire chain**.

**36.** Were `countedLoop` and `tryFinally` original Java 7 APIs? **No, added in Java 9, available in Java 17**.

**37.** When should you use combinators? **When runtime composition/type adaptation is genuinely needed, not just to replace ordinary Java methods**.

## 44. Production and Java 17 Checklist

- [ ] Choose target and exact `MethodType`.
- [ ] Ensure `Lookup` has valid access; never open private JDK internals against policy.
- [ ] Record types before and after every combinator.
- [ ] Ensure `filterArguments` unary filters have matching types.
- [ ] Ensure `filterReturnValue` accepts the exact target output.
- [ ] Use positions relative to the **current type** in `insertArguments`.
- [ ] Use `dropArguments` only to accept and ignore incoming values.
- [ ] Validate indices/types in `permuteArguments`, and test semantic reorderings.
- [ ] Ensure `guardWithTest` predicate returns `boolean` and branches share identical types.
- [ ] Ensure `catchException` catches only policy-approved exception groups.
- [ ] Avoid mixing up `foldArguments` and `collectArguments` layouts.
- [ ] Supply exact array type/count for `asCollector`/`asSpreader`.
- [ ] Keep `asType` to valid conversions; never expect `String` parsing.
- [ ] Audit `explicitCastArguments` for data loss.
- [ ] Match argument and return types at `invokeExact` call sites.
- [ ] Ensure `tryFinally` cleanup has exact signature and never masks root causes.
- [ ] Confirm `countedLoop` input/loop types and iteration count.
- [ ] Enforce thread safety and ownership for target/receiver/filters.
- [ ] Never hand privileged handles to untrusted callers.
- [ ] Never substitute `MethodHandle` for authentication or business validation.
- [ ] Write unit tests for happy paths, wrong types, exceptions, and boundary values.
- [ ] Run real benchmarks if performance motivated the choice.
- [ ] Avoid overusing `invokeWithArguments` on hot paths.
- [ ] Compile and run on Java 17+.
- [ ] Avoid legacy APIs or JDK internal hacks.

## 45. Java SE 17 References

- [`MethodHandle`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/invoke/MethodHandle.html): `type`, `invoke`, `invokeExact`, `asType`, `asCollector`, `asSpreader`, `bindTo`.
- [`MethodHandles`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/invoke/MethodHandles.html): `filterArguments`, `filterReturnValue`, `insertArguments`, `dropArguments`, `permuteArguments`, `guardWithTest`, `catchException`, `foldArguments`, `collectArguments`, `countedLoop`, `tryFinally`, `explicitCastArguments`.
- [`MethodType`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/invoke/MethodType.html): exact method signatures.
- [`MethodHandles.Lookup`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): `findStatic`, `findVirtual`, access rights.
- [`WrongMethodTypeException`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/invoke/WrongMethodTypeException.html): type adaptation and invocation errors.
- [`Throwable`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Throwable.html): exception propagation and cleanup.

**Summary:** The strength of `MethodHandles` lies in **typed behavior composition**: transforming inputs and outputs, branching, catching errors, fixing parameters, reordering arguments, adapting arrays, and constructing control flow without modifying original methods. Track `MethodType` at every step and understand the boundaries between valid conversions, type errors, business exceptions, lookup privileges, and side effects. Combinators are powerful tools for runtime adapters and frameworks, not a reason to replace ordinary Java methods.
