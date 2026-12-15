# Rules for Additional Methods in Anonymous Classes Using Diamond

## 1. Context

The diamond operator uses empty angle brackets <> in generic object creation statements. The compiler infers type parameters instead of forcing the author to repeat them. Starting from Java 9, this syntax can be used together with an anonymous class body:

~~~java
List<String> names = new ArrayList<>() {
    // anonymous class body
};
~~~

In the example, the target type List<String> helps the compiler infer the type parameter String for ArrayList. This syntax is useful when you need to customize a few behaviors of an object inline without creating a separate named class.

When combining diamond with an anonymous class, Java applies a specific rule to methods declared in the class body. This rule ensures that the inferred type can still be expressed through the declared superclass or interface.

## 2. Mandatory rule for methods

If an object creation expression uses diamond and has an anonymous class body, every method declared in the anonymous class must belong to one of two categories:

1. A non-private method must override a method of the superclass or implement a method of the interface.
2. An additional method that does not override any method may only be declared with private access.

Therefore, public, protected, and package-private methods in an anonymous class using diamond must all override or implement an existing method. A new method not present in the supertype will cause a compile-time error if it is not private.

The rule applies to methods declared inside the anonymous class body. It does not mean every method must be rewritten: the anonymous class still inherits and normally uses existing methods from the superclass or interface.

### Permitted overriding methods

Overriding methods may keep valid access levels according to inheritance rules. The following example overrides add of ArrayList and adds a private helper to normalize strings:

~~~java
import java.util.ArrayList;
import java.util.List;

public class DiamondAnonymousDemo {
    public static void main(String[] args) {
        List<String> names = new ArrayList<>() {
            @Override
            public boolean add(String name) {
                return super.add(normalize(name));
            }

            private String normalize(String name) {
                return name.trim();
            }
        };

        names.add("  Java 9  ");
        System.out.println(names.get(0));
    }
}
~~~

Compile and run with Java 9 or later:

~~~bash
javac --release 9 DiamondAnonymousDemo.java
java DiamondAnonymousDemo
~~~

Output:

~~~text
Java 9
~~~

In the example:

- add(String) overrides a method from ArrayList, so it is allowed to be declared public.
- normalize(String) is an additional helper that overrides no method, so it is declared private.
- The variable names has declared type List<String>; therefore external code can only call methods belonging to List, such as add and get.

### Non-private additional methods are rejected

The following example does not compile:

~~~java
List<String> names = new ArrayList<>() {
    public void resetNames() {
        clear();
    }
};
~~~

resetNames() is a new public method that neither overrides nor implements any method of ArrayList or List. The compiler reports an error similar to:

~~~text
method does not override or implement a method from a supertype
(due to <>, every non-private method declared in this anonymous class
must override or implement a method from a supertype)
~~~

Changing public to protected or omitting the modifier to make it package-private does not resolve the error either, because all three access levels are non-private.

### How to fix when you only need an internal helper

If the method only serves other methods inside the anonymous class, declare it as private:

~~~java
List<String> names = new ArrayList<>() {
    @Override
    public boolean add(String name) {
        return super.add(normalize(name));
    }

    private String normalize(String name) {
        return name.trim();
    }
};
~~~

This is the appropriate approach when you want to keep diamond and only need internal supporting logic. A private method does not become part of the API callable through a variable of type List<String>.

## 3. When a public additional method is genuinely needed

If the anonymous class needs to declare a new public method, drop diamond and write the type parameters explicitly:

~~~java
new ArrayList<String>() {
    public void addNormalized(String value) {
        add(value.trim());
    }
};
~~~

When diamond is not used, the special restriction above does not apply. Normal Java rules on overriding, access control, and reference types still apply.

However, if the object is assigned to a variable whose declared type is List<String> or ArrayList<String>, external code still cannot call addNormalized through that variable. The reference type determines which members can be invoked.

Since Java 10, var can preserve the anonymous class type in a local variable. Combining var with explicitly written type arguments allows calling the additional method:

~~~java
import java.util.ArrayList;

public class ExplicitTypeAnonymousDemo {
    public static void main(String[] args) {
        var names = new ArrayList<String>() {
            public void addNormalized(String value) {
                add(value.trim());
            }
        };

        names.addNormalized(" Java 9 ");
        System.out.println(names);
    }
}
~~~

Output:

~~~text
[Java 9]
~~~

This is a Java 10+ example because it uses var. Using var does not remove the diamond restriction: if you change the object creation to new ArrayList<>() while keeping addNormalized() public, the compiler still rejects it.

If the additional method is part of an API needed in multiple places, a separate named class is usually clearer and easier to maintain than an anonymous class.

## 4. How to determine whether a method is valid

When reading the body of an anonymous class using diamond, check each method:

- Does the method actually override a superclass method or implement an interface method? If yes, it can be declared with a valid access level.
- If it does not override, is the method declared private? If yes, this is a valid internal helper.
- If the new method needs to be public, protected, or package-private, drop diamond and write the type arguments explicitly, or consider creating a separate named class.

The @Override annotation should be used for methods intended to override. The annotation helps the compiler catch misspelled names or mismatched signatures; it does not turn a new method into an overriding method.

An overloaded method is not automatically treated as an override either. For example, if the superclass has add(String), an add(Object) method does not override that signature merely by sharing the name. If declared non-private in an anonymous class using diamond, it can still be rejected.

Methods overridden from Object such as toString(), equals(Object), and hashCode() remain valid overriding methods. The anonymous class body can also use inherited methods without redeclaring them.

## 5. Common errors

| Syntax | Result | Reason |
|---|---|---|
| Diamond and public overriding method | Valid | Method belongs to the supertype |
| Diamond and private helper | Valid | Additional method used only internally |
| Diamond and new public method | Compile error | Non-private method does not override |
| Diamond and new protected method | Compile error | protected is still non-private |
| Diamond and new package-private method | Compile error | Not private |
| Explicit type argument and added public method | Valid | Diamond is not used |
| Using var while keeping diamond and adding a public method | Compile error | var does not change the diamond rule |

Another mistake is declaring a private helper and then trying to call it through a variable of an interface or superclass type. This is invalid because a private helper is not part of the external reference type's API. Call the helper from within an overriding method inside the anonymous class itself, or design a named class if it needs to be called from outside.

## 6. Best practices

- Use diamond with an anonymous class when the generic type can be inferred clearly from the target type or constructor arguments.
- Only declare non-private methods when they actually override or implement a supertype method.
- Make additional helpers private and give them descriptive names matching their responsibility.
- Use @Override on methods intended to override to get early errors when signatures do not match.
- Choose an appropriate reference type. An interface-typed variable only exposes the interface API, even if the actual object is an anonymous class with its own body.
- When multiple additional public methods or a stable API are needed, consider creating a separate named class.
- Distinguish language versions: diamond with anonymous classes is from Java 9; var for local variables is from Java 10. Do not use var in examples that require compiling with Java 9.

## 7. Key takeaways

In an anonymous class using diamond, declared methods must override or implement a supertype method, except for additional helpers declared as private. If you need a new public method, drop diamond by writing the type arguments explicitly or use a separate named class. The type of the reference variable still determines which methods can be called from outside.