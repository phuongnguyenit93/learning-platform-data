# Diamond Operator with Anonymous Classes

Starting from Java 9, the **diamond operator** (**<>**) can be used when creating an anonymous class from a generic class or when implementing a generic interface. The compiler infers the type arguments from constructor arguments and the usage context, keeping the source code concise while preserving type-safety checks.

A key point to remember is that using the diamond operator with anonymous classes is a Java language capability introduced in **Java 9**. The diamond operator in regular generic object creation expressions has existed since Java 7; Java 9 extends that syntax to cases that include an anonymous class body.

## 1. Two foundational concepts

### Diamond operator

The diamond operator is the pair of empty angle brackets <> placed after the name of a generic type in a new expression. It instructs the compiler to infer the type parameters instead of requiring you to repeat them:

~~~java
List<String> names = new ArrayList<>();
~~~

Here, ArrayList<> is inferred as ArrayList<String> based on the target type List<String>. The <> syntax is not a wildcard (?) and does not turn the object into a raw type. Generic type checking is still performed at compile time.

### Anonymous classes

An anonymous class is a class declared right at the point of object creation, without its own name. It is typically used to extend a class or implement an interface and define behavior inline:

~~~java
Runnable task = new Runnable() {
    @Override
    public void run() {
        System.out.println("Running");
    }
};
~~~

When the superclass or interface is generic, the concrete type arguments usually had to be specified explicitly in the new expression. Starting from Java 9, the diamond operator can be used in this position.

## 2. Diamond syntax with anonymous classes in Java 9+

General syntax when extending a generic class:

~~~java
GenericBase<String> value = new GenericBase<>("initial") {
    @Override
    public String transform(String input) {
        return input;
    }
};
~~~

With a generic interface:

~~~java
Processor<String> processor = new Processor<>() {
    @Override
    public String process(String input) {
        return input.trim();
    }
};
~~~

In both cases, <> asks the compiler to infer the type parameters. The body { ... } is the definition of the anonymous class created inline.

Before Java 9, the diamond syntax was not permitted alongside an anonymous class body. When compiling with a source level lower than Java 9, the type arguments must be written explicitly, for example new Processor<String>() { ... }. Using diamond with anonymous classes requires source level Java 9 or higher.

## 3. How does the compiler infer type arguments?

Type inference typically relies on two main sources of information:

1. **Arguments passed to the constructor:** the types of the arguments help determine the generic parameters. For example, if a constructor accepts T and a String is passed in, the compiler can infer T as String.
2. **Target type:** the type of the receiving variable, a method return type, or an assignment context can provide constraints for the generic parameters. This is especially useful when the constructor has no arguments to infer from.

Example with a constructor taking a value:

~~~java
Transformer<String> transformer = new Transformer<>("hello") {
    @Override
    public String transform(String input) {
        return input.toUpperCase();
    }
};
~~~

"hello" is a String, and the target type is Transformer<String>. The compiler infers the generic parameter as String; therefore, the method to implement accepts and returns String.

Example with an interface that has no constructor arguments:

~~~java
Processor<String> processor = new Processor<>() {
    @Override
    public String process(String input) {
        return "[" + input + "]";
    }
};
~~~

Here, the target type Processor<String> provides the information to infer T as String. Accordingly, the process method has a signature using String.

## 4. Complete compilable and runnable example

Save the following code in the file **DiamondAnonymousDemo.java**. The program demonstrates both cases: type inference from a constructor argument and inference from the target type of a generic interface.

~~~java
import java.util.Locale;

abstract class Transformer<T> {
    private final T initial;

    Transformer(T initial) {
        this.initial = initial;
    }

    public T initial() {
        return initial;
    }

    public abstract T transform(T input);
}

interface Processor<T> {
    T process(T input);
}

public class DiamondAnonymousDemo {
    public static void main(String[] args) {
        Transformer<String> transformer = new Transformer<>("hello") {
            @Override
            public String transform(String input) {
                return input.toUpperCase(Locale.ROOT);
            }
        };

        Processor<String> processor = new Processor<>() {
            @Override
            public String process(String input) {
                return "[" + input + "]";
            }
        };

        System.out.println(transformer.initial());
        System.out.println(transformer.transform("java 9"));
        System.out.println(processor.process("diamond"));
    }
}
~~~

Compile with Java 9 or later:

~~~bash
javac --release 9 DiamondAnonymousDemo.java
java DiamondAnonymousDemo
~~~

Stdout output:

~~~text
hello
JAVA 9
[diamond]
~~~

Explanation:

- new Transformer<>("hello") uses diamond with a generic abstract class. The compiler infers T as String from the constructor argument and the target type Transformer<String>.
- The anonymous class implements the transform(String input) method according to the contract of Transformer<String>.
- new Processor<>() uses diamond with a generic interface. The target type Processor<String> lets the compiler infer T as String, even though the interface has no constructor arguments.
- @Override lets the compiler verify that the method in the anonymous class actually overrides or implements a method of the supertype.
- Locale.ROOT ensures that uppercase conversion does not depend on the machine's default locale.

## 5. The denotable type requirement

Java 9 allows diamond with an anonymous class when the inferred type arguments are **denotable**. A denotable type can be understood as a type that can be expressed using type syntax in Java source code, such as String, Integer, or List<String>.

In some complex generic expressions, type inference may produce an internal type that cannot be written directly in source code, such as a capture type resulting from wildcard capture. If an inferred type argument is not denotable, the compiler does not allow using diamond with an anonymous class and reports a compile-time error.

When encountering this case:

- Inspect the target type and the types of constructor arguments to understand what type the compiler is inferring.
- If there is a concrete type that can be written in source code and fits the API, declare the type argument explicitly instead of using <>.
- If the type comes from a wildcard or complex capture, consider redesigning the intermediate type or generic signature to use a named, denotable type.

Do not assume that every generic expression can use <> with an anonymous class. The denotable requirement is an important limitation of this feature.

## 6. Syntax comparison and points to note

| Syntax | Meaning |
|---|---|
| new ArrayList<String>() | Explicitly specifies the type argument as String |
| new ArrayList<>() | Compiler infers the type argument from context |
| new ArrayList() | Uses a raw type; loses generic checking and may produce unchecked warnings |
| new Processor<String>() { ... } | Anonymous class with an explicit type argument |
| new Processor<>() { ... } | Anonymous class with an inferred type argument; supported since Java 9 |

Several points to keep in mind when applying this:

- Diamond is only used with generic types. If a class or interface declares no type parameters, there is no type argument to infer.
- The anonymous class body must implement the required abstract methods and conform to the signatures after the type arguments are inferred.
- The target type must provide sufficient information when the constructor does not supply inference information.
- Inferred type arguments must be denotable when diamond is used with an anonymous class.
- Diamond only changes how code is written at compile time; it does not eliminate Java generics' type erasure mechanism.
- If a project sets its source level to Java 8 or lower, <> with an anonymous class will not compile. Explicit type arguments such as new Processor<String>() { ... } can be used to maintain compatibility with that source level.

## 7. Common errors

| Error | Cause | How to fix |
|---|---|---|
| Using <> with an anonymous class at a source level below Java 9 | The syntax is not supported at that source level | Upgrade the source level to Java 9+ or write the type argument explicitly |
| Thinking <> is equivalent to ? | Confusing diamond with wildcard | <> asks the compiler to infer a type; ? represents a wildcard in a type declaration |
| Using a raw type instead of diamond | Bypassing generic checks | Use new GenericType<>() or explicit type arguments |
| Inferred type is non-denotable | Compiler cannot represent the type argument in the anonymous class type | Review the target type, wildcards, and generic signature; use a suitable explicit type when possible |
| Implementing a method with the wrong parameter type | Signature does not match the generic type after inference | Check the type argument and use @Override |

## 8. Key takeaways

- The diamond operator <> lets the compiler infer type arguments of a generic type automatically.
- Java 9 extends the diamond operator so it can be used with anonymous classes.
- The compiler can rely on constructor arguments and the target type to infer types.
- With anonymous classes, the inferred type arguments must be denotable types.
- <> is neither a wildcard nor a raw type; generic checking still occurs at compile time.
- If you need to support source level Java 8 or earlier, write explicit type arguments instead of using diamond with anonymous classes.
