# Varargs, Array Parameters, and Ambiguous Calls

In Java 27, a method can accept a variable number of arguments using varargs syntax (ellipsis **...**). Varargs makes method calls more concise when passing zero to many values of the same type. At the declaration level, a varargs parameter still has an array type; at the call site, the compiler decides whether to pass an existing array or allocate an array to gather the individual arguments.

A common source of errors is that varargs participates in overload resolution alongside array parameters, boxing, unboxing, and type conversions. Consequently, a call like **print(null)** may pass a null array, pass a single null element, or become an ambiguous call depending on the declared overloads.

This article focuses on rules still applicable in Java SE 27: how to declare varargs, how arrays are passed, the three method selection phases, null cases, generic varargs, and how to design APIs that avoid ambiguous calls.

## 1. Array Parameters and Varargs

### 1.1. Regular Array Parameters

A method can accept an array as its last parameter or at any parameter position:

~~~java
static void printNames(String[] names) {
    for (String name : names) {
        System.out.println(name);
    }
}
~~~

When calling this method, the corresponding argument must be compatible with type String[]:

~~~java
String[] names = {"An", "Binh", "Chi"};

printNames(names);
printNames(new String[] {"Dung", "Ha"});
~~~

You cannot pass multiple separate String arguments in place of a String[] parameter:

~~~java
// printNames("An", "Binh"); // compile-time error
~~~

A method taking an array can process any number of elements, but the caller must create or supply the array.

### 1.2. Varargs as Variable-Arity Parameters

Varargs (variable arity parameter) uses an ellipsis after the element type:

~~~java
static void printNames(String... names) {
    for (String name : names) {
        System.out.println(name);
    }
}
~~~

This declaration allows calling with zero, one, or multiple arguments:

~~~java
printNames();
printNames("An");
printNames("An", "Binh", "Chi");
~~~

The compiler creates an appropriate array to pass into the method when the call uses varargs form. Inside the method body, names is still a String[] array, so you can use length, access elements, iterate with loops, or pass it along to a method taking an array.

### 1.3. Declaration Rules

A method may have at most one varargs parameter, and that parameter must be at the end of the parameter list.

~~~java
static void log(String level, String... messages) {
    for (String message : messages) {
        System.out.println(level + ": " + message);
    }
}
~~~

Calls:

~~~java
log("INFO");
log("INFO", "Application started");
log("WARN", "Retrying", "Connection is slow");
~~~

The following declarations are invalid:

~~~java
// Invalid: varargs parameter is not at the end of the list
// static void invalid(String... names, int limit) { }

// Invalid: a method cannot have two varargs parameters
// static void invalid(String... names, int... codes) { }
~~~

If you need multiple groups of data of variable length, put each group into an array, collection, or dedicated data type and pass them as regular parameters.

## 2. The Actual Type of a Varargs Parameter

### 2.1. Inside the Method Body, Varargs Is an Array

Given the declaration:

~~~java
static void calculateTotal(int... values) {
    int total = 0;

    for (int value : values) {
        total += value;
    }

    System.out.println(total);
}
~~~

The declared type of the values parameter is int[]. Therefore, array operations can be used:

~~~java
static void inspect(String... names) {
    System.out.println(names.length);

    if (names.length > 0) {
        System.out.println(names[0]);
    }
}
~~~

Declaring String... does not create a new data type. The ellipsis simply marks the last parameter of the method as a variable-arity parameter.

### 2.2. You Cannot Overload Simply by Changing an Array to Varargs

The following two declarations have the same name and the same parameter type in the method signature:

~~~java
class InvalidOverload {
    void send(String[] values) {
    }

    // Compile-time error: same signature as send(String[])
    // void send(String... values) {
    // }
}
~~~

Because the declared type of a varargs parameter is an array type, send(String[]) and send(String...) are not two distinct overloads.

This is also important when reading APIs: if the documentation shows String..., the method still operates on a String[] array internally.

### 2.3. Varargs with Primitive Types and Multidimensional Arrays

Varargs can be used with primitive types:

~~~java
static int sum(int... numbers) {
    int result = 0;

    for (int number : numbers) {
        result += number;
    }

    return result;
}

int total = sum(10, 20, 30);
int[] values = {4, 5, 6};
int anotherTotal = sum(values);
~~~

Here int... corresponds to int[]. An Integer[] array cannot be passed directly to an int... parameter because Integer[] is not int[]. Separate Integer arguments can be unboxed when permitted by invocation conversion rules, but a wrapper array and a primitive array remain two distinct types.

Varargs can also accept arrays as elements:

~~~java
static void printGroups(String[]... groups) {
    for (String[] group : groups) {
        System.out.println(group.length);
    }
}

printGroups(
    new String[] {"A", "B"},
    new String[] {"C"},
    new String[] {"D", "E", "F"}
);
~~~

The type of the groups parameter inside the method body is String[][].

## 3. Passing Arguments to a Varargs Method

### 3.1. Passing Individual Values

When passing individual values, the compiler packs them into an array of the corresponding element type:

~~~java
static void show(String... values) {
    System.out.println("Element count: " + values.length);
}

show("Java", "Kotlin", "Go");
~~~

With the call above, the method receives a three-element array. Argument expressions are evaluated left to right before control transfers into the method body.

### 3.2. Passing an Existing Array

A compatible array can be passed directly:

~~~java
String[] frameworks = {"Spring", "Quarkus"};

show(frameworks);
~~~

In this case, the call can be applied as a fixed-arity invocation with an array parameter type. The compiler passes a reference to the existing array rather than creating a nested array containing that array.

If the method modifies elements:

~~~java
static void replaceFirst(String... values) {
    if (values.length > 0) {
        values[0] = "Updated";
    }
}

String[] names = {"Original", "Second"};
replaceFirst(names);

System.out.println(names[0]); // Updated
~~~

The caller's original array also changes because the parameter and the caller's variable refer to the same array object.

However, if the parameter variable is reassigned:

~~~java
static void replaceArray(String... values) {
    values = new String[] {"New array"};
}

String[] names = {"Original"};
replaceArray(names);

System.out.println(names[0]); // Original
~~~

Reassigning values changes only the local parameter variable. Java passes reference values by value (pass-by-value); the method receives a copy of the reference, not permission to replace the caller's reference variable.

### 3.3. Zero Arguments, Empty Arrays, and Null Arrays

The following three cases have different meanings:

| Call | Meaning inside the method |
|---|---|
| **show()** | Receives an empty array with length equal to 0 |
| **show(new String[0])** | Receives an empty array created by the caller |
| **show((String[]) null)** | Receives a null array reference |

If the method might be called with a null array, check before accessing it:

~~~java
static void safeShow(String... values) {
    if (values == null) {
        System.out.println("Null array");
        return;
    }

    System.out.println(values.length);
}
~~~

Do not treat an empty array and a null array as equivalent. An empty array is a valid array object containing zero elements; null does not refer to any array object.

### 3.4. Is an Array Passed as the Argument Array or as an Element?

For a method accepting Object..., a reference-type array can be directly compatible with Object[] due to array covariance. Therefore, when passing a String[], that array can be used directly as the varargs array:

~~~java
static void inspectObjects(Object... values) {
    System.out.println(values.length);
}

String[] names = {"An", "Binh"};

inspectObjects(names);          // passes String[] as the parameter array
inspectObjects((Object) names); // wraps names array into a single Object element
~~~

In the first call, the values parameter refers to the names array. In the second call, casting to Object makes the argument no longer directly compatible with array type Object[]; the compiler creates a one-element Object[] array whose element refers to the names array.

This is a common source of confusion when an API uses Object.... If the goal is to pass an array as a single value, make the intent explicit by casting to Object or creating an appropriate enclosing array.

## 4. Null Calls with Varargs

### 4.1. null Can Be Interpreted as a Null Array

Consider a method with only one overload:

~~~java
static void print(String... values) {
    if (values == null) {
        System.out.println("null array");
    } else {
        System.out.println(values.length);
    }
}
~~~

The call:

~~~java
print(null);
~~~

null is convertible to array type String[]. Therefore, this call is treated as a fixed-arity call passing a null array. The compiler typically emits a warning because a null argument can be mistaken for a single varargs element.

To express intent clearly, use one of two forms:

~~~java
print((String[]) null); // passes a null array
print((String) null);   // passes a single String element with value null
~~~

The call print((String) null) cannot match the String[] array parameter in fixed-arity form, so it is processed as a variable-arity call with a single null element.

If you want to pass zero elements, call print(). If you want to pass one null element, use print((String) null).

### 4.2. Why Can null Make Overloads Ambiguous?

Suppose there are two overloads:

~~~java
static void select(String... values) {
    System.out.println("String varargs");
}

static void select(Integer... values) {
    System.out.println("Integer varargs");
}
~~~

When calling:

~~~java
// select(null); // compile-time error: ambiguous call
~~~

During the fixed-arity check phase, the last parameters have types String[] and Integer[], respectively. null is convertible to both array types. However, String[] is not a subtype of Integer[] and vice versa. Neither method is more specific for the compiler to choose, so the call is ambiguous.

This can be resolved by casting to the desired type:

~~~java
select((String[]) null);
select((Integer[]) null);
select((String) null);
~~~

The first two calls pass a null array to the corresponding overload. The third call passes a single null String element to the String varargs overload.

### 4.3. When One Overload Is More Specific

Not every null call is ambiguous. Consider:

~~~java
static void display(Object value) {
    System.out.println("Object");
}

static void display(String... values) {
    System.out.println("String array");
}
~~~

The call:

~~~java
display(null);
~~~

In fixed-arity form, the varargs method has an effective parameter type of String[]. Because String[] is a subtype of Object, the array parameter is more specific than the Object parameter. Thus, the display(String...) overload is chosen and receives a null array.

This example shows why varargs must be viewed as an array parameter when analyzing overloads. You cannot assume the compiler will always pick the varargs method in the variable-arity phase.

## 5. How Does the Compiler Select an Overload?

Java does not pick a method based solely on argument count. The compiler determines the set of applicable methods, tests them phase by phase, and finally picks the most specific method in the first phase that has an applicable method.

### 5.1. Three Phases of Overload Resolution

| Phase | Rule | Key Details |
|---|---|---|
| 1. Strict invocation | Fixed-arity | No boxing, unboxing, or variable-arity calls; allows strict conversions such as appropriate widening |
| 2. Loose invocation | Fixed-arity | Additionally allows boxing and unboxing; still does not expand varargs |
| 3. Variable-arity invocation | Variable-arity | Considers packing multiple arguments into the final varargs parameter |

If an applicable method is found in phase 1, the compiler selects the most specific method within that phase and does not proceed to phase 2 or phase 3. Similarly, if phase 2 yields a match, phase 3 is not needed.

This guarantees that a call capable of matching a fixed-arity method will not be diverted to a varargs form merely because varargs can also accept that argument count.

### 5.2. Example Where Fixed-Arity Takes Precedence

~~~java
static void process(Object value) {
    System.out.println("Object");
}

static void process(String... values) {
    System.out.println("String[]");
}

String[] names = {"An", "Binh"};

process(names); // String[]: matches the array parameter in the fixed-arity phase
process("An");  // String[]: evaluated in the variable-arity phase
~~~

With process(names), String[] exactly matches the array parameter of the varargs method in the fixed-arity phase. No new array needs to be created, nor does resolution reach the variable-arity phase.

With process("An"), the String argument cannot be passed to a String[] parameter in fixed-arity form. The compiler moves to the variable-arity phase and wraps the string into an array.

### 5.3. Boxing and Unboxing Can Change the Selected Overload

Consider:

~~~java
static void convert(long value) {
    System.out.println("long");
}

static void convert(Integer value) {
    System.out.println("Integer");
}

convert(10);
~~~

The literal argument 10 has type int. Converting from int to long is a widening primitive conversion and is applicable in the strict invocation phase. Converting from int to Integer requires boxing, which is only considered in the loose invocation phase.

Because the strict phase already finds convert(long) applicable, convert(Integer) is not considered as a competitor in a later phase. As a result, the convert(long) overload is selected.

This is also why you should not reason about overloads merely by intuitively counting conversion steps; you must follow the exact phase order defined by the JLS.

### 5.4. Selecting the Most Specific Method

If multiple methods match within the same phase, Java selects the most specific method. Subtype relationships of parameter types are often the deciding factor.

~~~java
static void printValue(Object value) {
    System.out.println("Object");
}

static void printValue(String value) {
    System.out.println("String");
}

printValue("Java"); // String
printValue(null);   // String
~~~

String is a subtype of Object, so the overload accepting String is more specific. For null, both reference types can accept the value, yet String remains more specific than Object.

Conversely, if parameter types have no subtype relationship and equally match a call, the compiler cannot determine a most specific method. In that case, the call is reported as ambiguous.

### 5.5. Return Types Are Not Used to Distinguish Overloads

Two methods cannot differ solely in their return types:

~~~java
class InvalidReturnOverload {
    // int find(String value) { return 1; }

    // Compile-time error if declared alongside find(String) above:
    // String find(String value) { return value; }
}
~~~

Overload resolution is based on method name, parameter types, and applicability rules; the return type does not make two declarations with the same signature two valid overloads. If two operations have different meanings, use different method names or design parameters that clearly express the intent.

## 6. Generic Varargs and Heap Pollution

### 6.1. Why Do Generic Varargs Require Attention?

Java uses type erasure for generics. With a parameter such as T..., the parameter's declared type is T[], but at runtime there is insufficient type information to create a precise generic array like new T[].

Certain element types are non-reifiable, such as List<String>, because generic type argument information is erased at runtime. When declaring or calling a varargs method with a non-reifiable element type, the compiler may emit an unchecked warning.

~~~java
static void printLists(List<String>... lists) {
    for (List<String> list : lists) {
        System.out.println(list);
    }
}
~~~

The lists parameter has declared type List<String>[], yet the runtime array cannot verify the String type argument for each element. This is the root of heap pollution risk.

### 6.2. What Is Heap Pollution?

Heap pollution occurs when a variable of a parameterized type refers to an object that does not satisfy the parameterized type assumed by the source code. With generic varargs, accessing the array via a broader-typed reference can insert an improperly typed element into the array.

The example below demonstrates an unsafe operation:

~~~java
static void unsafe(List<String>... lists) {
    Object[] values = lists;
    values[0] = List.of(123);

    String first = lists[0].get(0); // may throw ClassCastException
}
~~~

The varargs array can be viewed through the broader type Object[]. Because of type erasure, storing a List<Integer> into an element of the runtime array whose component type is List can pass the array store check. However, when reading back as List<String> and retrieving a String element, the compiler-inserted cast can fail.

Therefore, do not store elements of unverified types into a generic varargs array, do not return that array outside, and do not let unsafe references escape the method.

### 6.3. Using @SafeVarargs Properly

@SafeVarargs allows a method author to assert that using the varargs parameter does not cause heap pollution. This annotation suppresses compiler unchecked warnings related to generic varargs parameters at the declaration and corresponding call sites.

Example of a method that only reads the lists and does not write wrongly typed values into the array:

~~~java
@SafeVarargs
static <T> void printAll(List<T>... groups) {
    for (List<T> group : groups) {
        System.out.println(group);
    }
}
~~~

In current Java, @SafeVarargs can be applied to:

- static methods.
- final instance methods.
- private instance methods.
- Constructors with a varargs parameter.

It cannot be placed on an overridable instance method, because a subclass could change how the parameter is used. The annotation is a pledge by the code author; the compiler does not prove the entire method body safe. Do not use @SafeVarargs just to silence warnings if the method still modifies the array unsafely or exposes a reference to the array.

## 7. Designing Safe APIs with Varargs and Overloads

### 7.1. When Should Varargs Be Used?

Varargs is appropriate when:

- The number of arguments can be 0, 1, or many values.
- The values share the same type or element type.
- An array is a natural representation for that group of data.
- Callers typically have individual values on hand rather than having to construct a collection.

Examples include string formatting methods, logging, summing numbers, checking multiple conditions, or creating an initial set of values.

If the method needs structured options, mutable data, or operations such as adding/removing elements, a collection parameter usually expresses intent better than varargs.

### 7.2. Avoiding Ambiguous Overloads

Some practical guidelines:

1. Do not declare overloads that differ only between T[] and T....
2. Avoid varargs overloads with unrelated element types such as String... and Integer... if callers might pass null or zero arguments.
3. When null has domain meaning, require explicit casts or use APIs with distinct names to distinguish a null array from a null element.
4. Prefer an explicit fixed-arity overload for special cases if it makes calls easier to read.
5. Do not rely on return types to create overloads.
6. With generic varargs, consider using List<T> or a collection type instead; only use @SafeVarargs after verifying the method body is genuinely safe.

Example of an API with two distinct meanings that should use separate names:

~~~java
static void printAll(String... values) {
    // Process a list of values
}

static void printArrayReference(String[] values) {
    // Process an array, including the null case
}
~~~

In practice, if two methods have the same parameter type, they cannot be declared as two overloads with the same name. Thus, using two distinct names clearly conveys the difference in meaning.

### 7.3. Checklist When Reading a Varargs Call

When a call is confusing, check in order:

1. Is the method's last parameter varargs? What is the element type?
2. Is the last argument an array compatible with the array parameter type?
3. If null is passed, can it match the array type in the fixed-arity phase?
4. Is there another overload that also matches in the strict or loose phase?
5. Only when both fixed-arity phases find no method is the variable-arity phase considered.
6. If multiple candidates remain, which parameter type is more specific by subtype relationship?
7. If there is no most specific method, is the call ambiguous?

This checklist is especially helpful when overloads combine arrays, varargs, boxing, unboxing, and reference types.

## 8. Comprehensive Example

~~~java
import java.util.List;

public class VarargsExamples {

    static void show(String... values) {
        if (values == null) {
            System.out.println("null array");
            return;
        }

        System.out.println("count = " + values.length);
        for (String value : values) {
            System.out.println(value);
        }
    }

    static int sum(int... numbers) {
        int total = 0;
        for (int number : numbers) {
            total += number;
        }
        return total;
    }

    static void select(String... values) {
        System.out.println("String varargs");
    }

    static void select(Integer... values) {
        System.out.println("Integer varargs");
    }

    @SafeVarargs
    static <T> void inspectGroups(List<T>... groups) {
        for (List<T> group : groups) {
            System.out.println(group);
        }
    }

    public static void main(String[] args) {
        show();
        show("Java", "JVM");

        String[] names = {"An", "Binh"};
        show(names);

        show((String) null);
        show((String[]) null);

        System.out.println(sum(1, 2, 3));
        System.out.println(sum(new int[] {4, 5, 6}));

        // select(null); // error: String[] and Integer[] have no subtype relationship
        select((String[]) null);
        select((Integer[]) null);
        select((String) null);

        inspectGroups(
            List.of("A", "B"),
            List.of("C")
        );
    }
}
~~~

This example brings together the key cases: zero-argument calls, passing individual elements, passing an existing array, distinguishing a null array from a null element, ambiguous overloads, and generic varargs.

## 9. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| T... is a separate data type | In declarations, a varargs parameter has array type T[] |
| Varargs can be declared at any parameter position | Varargs must be the last parameter, and each method can have at most one varargs parameter |
| method(T[]) and method(T...) are two overloads | They have the same parameter type and the same signature |
| Passing an array to varargs always creates a nested array | A compatible array can be passed directly in fixed-arity form |
| method() and method((T[]) null) are the same | One call receives an empty array; the other receives a null array reference |
| method(null) always means a single null element | Often null can match the array type; use cast (T) null to pass a single null element |
| The compiler always prioritizes varargs | Fixed-arity is evaluated first; variable-arity is the third phase |
| Overloads only need different return types | Method signatures are not distinguished by return types |
| @SafeVarargs automatically checks and fixes heap pollution | The annotation is the author's pledge; the method body must still be safe |
| A varargs array cannot be mutated from within | Elements of the array can be modified; those changes are observable by the caller if sharing the reference |

## 10. Knowledge Self-Check

1. Why can a String... values parameter use values.length inside the method body?
2. Why cannot send(String[]) and send(String...) be declared simultaneously in the same class?
3. What is the difference between show(), show((String) null), and show((String[]) null)?
4. When passing a String[] variable to show(String... values), does the compiler need to create a new array?
5. In what order do Java's three overload resolution phases run?
6. Why is select(null) ambiguous when select(String...) and select(Integer...) are present?
7. When can @SafeVarargs be used in current Java?
8. How can heap pollution occur with generic varargs?

## 11. Official References

- [Java Language Specification, Java SE 27 — §8.4.1 Formal Parameters](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-8.html#jls-8.4.1): declaring regular parameters, varargs parameters, and the array type of varargs parameters.
- [Java Language Specification, Java SE 27 — §8.4.2 Method Signature](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-8.html#jls-8.4.2): method signatures and rules for determining when two declarations have the same signature.
- [Java Language Specification, Java SE 27 — §9.6.4.7 @SafeVarargs](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-9.html#jls-9.6.4.7): applicability scope and meaning of the SafeVarargs annotation.
- [Java Language Specification, Java SE 27 — §15.12 Method Invocation Expressions](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-15.html#jls-15.12): method selection, overload resolution, the three applicability phases, and argument evaluation.
- [Java Language Specification, Java SE 27 — §4.7 Reifiable Types](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-4.html#jls-4.7): reifiable types and restrictions related to generics.
- [Java Language Specification, Java SE 27 — §4.12.2 Variables of Reference Type](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-4.html#jls-4.12.2): heap pollution and scenarios related to reference types.
