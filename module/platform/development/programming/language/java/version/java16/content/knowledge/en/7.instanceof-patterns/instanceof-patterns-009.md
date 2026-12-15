# Using pattern variables in explicit equals of data classes

## 1. Why is pattern matching useful in equals?

A data class often needs to define when two objects are considered equal. In Java, the method used for this purpose is `equals(Object obj)`, inherited from `Object`.

Before Java 16, the common style was to check the type and then cast manually:

~~~java
@Override
public boolean equals(Object obj) {
    if (this == obj) {
        return true;
    }
    if (!(obj instanceof AccountKey)) {
        return false;
    }

    AccountKey other = (AccountKey) obj;
    return accountId == other.accountId;
}
~~~

Starting in Java 16, pattern matching for `instanceof` allows combining the type check with declaring the variable that receives the matched object:

~~~java
@Override
public boolean equals(Object obj) {
    if (this == obj) {
        return true;
    }
    if (!(obj instanceof AccountKey other)) {
        return false;
    }

    return accountId == other.accountId;
}
~~~

The variable `other` has static type `AccountKey` and is usable only on paths where the pattern matched. There is no need to write an extra `(AccountKey) obj` cast. This is official syntax since Java 16 under JEP 394, not a preview feature.

## 2. Pattern for equals(Object) with a pattern variable

A data class can contain multiple fields that participate in defining identity:

~~~java
import java.util.Objects;

public final class AccountKey {
    private final String tenant;
    private final long accountId;

    public AccountKey(String tenant, long accountId) {
        this.tenant = tenant;
        this.accountId = accountId;
    }

    @Override
    public boolean equals(Object obj) {
        if (this == obj) {
            return true;
        }

        if (!(obj instanceof AccountKey other)) {
            return false;
        }

        return accountId == other.accountId
                && Objects.equals(tenant, other.tenant);
    }

    @Override
    public int hashCode() {
        return Objects.hash(tenant, accountId);
    }
}
~~~

In this method:

1. `this == obj` quickly handles the case where two references point to the same object.
2. `obj instanceof AccountKey other` checks whether the object is an `AccountKey` and declares the variable `other`.
3. If the pattern does not match, the method returns `false`.
4. If the pattern matches, the remainder compares the fields used to determine the key's value.

`Objects.equals(tenant, other.tenant)` compares safely when one or both string values are `null`. For `accountId`, which has primitive type `long`, direct comparison with `==` can be used.

## 3. Why is `other` usable after a guard statement?

The scope of a pattern variable is determined by control flow (*flow scoping*). In `equals`, the statement:

~~~java
if (!(obj instanceof AccountKey other)) {
    return false;
}
~~~

ensures that every path continuing past the `if` has matched `AccountKey`. If `obj` is `null` or has another type, the pattern fails, the negated condition is true, and the method terminates via `return false`.

Therefore, on the following comparison line, `other` is definitely bound and non-`null`:

~~~java
return accountId == other.accountId
        && Objects.equals(tenant, other.tenant);
~~~

There is no need to check `other != null` again. The `instanceof` operator returns `false` on a `null` source, so the pattern never provides an `other` with value `null`.

A shorter expression can be written using `&&`:

~~~java
return obj instanceof AccountKey other
        && accountId == other.accountId
        && Objects.equals(tenant, other.tenant);
~~~

The right-hand side of `&&` is evaluated only when the pattern matches. However, the guard-clause form is usually easier to read when `equals` has many fields or needs additional checks.

## 4. Always override `equals(Object)` properly

The method signature must accept `Object`, not the data class itself:

~~~java
public boolean equals(Object obj) {
    // ...
}
~~~

If you write `equals(AccountKey other)`, that is an overload, not an override of `Object`'s `equals(Object)` method. When an API or collection calls `equals(Object)`, the overloaded method may not be called as expected.

Always place `@Override`:

~~~java
@Override
public boolean equals(Object obj) {
    // Compare values
}
~~~

The compiler will report an error if the signature does not actually override the superclass method.

## 5. equals must obey its contract and go together with hashCode

When defining equality, it is not enough to just compare the right fields. The `equals` method must also obey Java's contract:

- **Reflexive:** an object must equal itself.
- **Symmetric:** if `a.equals(b)` is `true`, then `b.equals(a)` must also be `true`.
- **Transitive:** if `a.equals(b)` and `b.equals(c)` are both `true`, then `a.equals(c)` must also be `true`.
- **Consistent:** the result does not change as long as the data used in comparisons does not change.
- **Non-null:** for a non-`null` object, `equals(null)` must return `false`.

`hashCode` has a related contract:

- If two objects are equal according to `equals`, they must have the same `hashCode`.
- Two unequal objects may have the same hash code; Java does not require every hash code to be unique.

Therefore, the same set of fields must be used to determine `equals` and `hashCode`. In the `AccountKey` example, both use `tenant` and `accountId`.

~~~java
@Override
public int hashCode() {
    return Objects.hash(tenant, accountId);
}
~~~

`Objects.hash` is a standard Java API and works well when combining multiple fields. If a class uses array fields, you must choose the corresponding `Arrays.equals` and `Arrays.hashCode` methods rather than relying on the array's default reference comparison.

## 6. Choosing `instanceof` or exact class checking with `getClass()`?

This is an important design decision for data classes that can be inherited.

### 6.1. `final` data classes: usually use an `instanceof` pattern

In the `AccountKey` example, the class is declared `final`. No subclass can extend it, so checking:

~~~java
if (!(obj instanceof AccountKey other)) {
    return false;
}
~~~

is concise and clear. Every matching object has exact type `AccountKey`; there are no subclasses adding state that alters the meaning of equality.

For standalone, immutable value classes that do not need inheritance, a `final` design makes equality rules easy to maintain.

### 6.2. When exact runtime class distinction is required

If a class is not `final` and equality requires two objects to have the exact same runtime class, you can combine the pattern with `getClass()`:

~~~java
public class Amount {
    private final long cents;

    public Amount(long cents) {
        this.cents = cents;
    }

    @Override
    public boolean equals(Object obj) {
        if (this == obj) {
            return true;
        }
        if (!(obj instanceof Amount other)
                || getClass() != other.getClass()) {
            return false;
        }
        return cents == other.cents;
    }

    @Override
    public int hashCode() {
        return Long.hashCode(cents);
    }
}
~~~

The first condition confirms `obj` is an `Amount` or a subtype of it. The second condition requires the runtime classes of `this` and `other` to be identical. Thanks to short-circuit evaluation of `||`, `other.getClass()` is called only after the pattern has matched.

Checking `getClass()` has stricter semantics than `instanceof`: an `Amount` and a subclass of `Amount` are not considered equal, even if their `cents` values match.

### 6.3. Why does inheritance make equals harder?

Suppose `Amount` has a subclass adding a `discount` field. If `equals` in the superclass compares only `cents`, two objects of the subclass could be considered equal even though `discount` differs. If the subclass overrides `equals` to also compare `discount`, comparisons between superclass and subclass objects can violate symmetry.

`getClass()` prevents equality between two different runtime classes, but it does not automatically compare new fields of a subclass. If a subclass inherits the superclass's `equals` unchanged, two instances of the same subclass can still be compared using only the superclass's fields.

Therefore, for stateful data classes, the most maintainable options are usually:

- Use a `final` class if equality depends only on the class's own data.
- If inheritance is allowed, design the `equals`/`hashCode` contract for the entire hierarchy up front and require subclasses to participate fully.
- Do not add stateful subclasses to an already-defined equality hierarchy without revisiting symmetry and transitivity.

## 7. Cases to watch out for when comparing fields

### 7.1. Nullable reference fields

Use `Objects.equals` for reference fields:

~~~java
Objects.equals(left.name, right.name)
~~~

The expression returns `true` if both are `null`, or if two non-null values are equal according to `equals`. If a field is required to be non-null, you can validate it in the constructor and use `field.equals(other.field)` directly.

### 7.2. Primitive types

Primitive types can be compared directly:

~~~java
return active == other.active
        && score == other.score;
~~~

For `float` and `double`, choose a comparison approach suited to the data's meaning and desired contract; do not assume every floating-point comparison should use `==`.

### 7.3. Collections

Standard collections such as `List` define `equals` by element contents and order. If two `List<String>` fields are used in equality, they can be compared with `Objects.equals`:

~~~java
return Objects.equals(tags, other.tags);
~~~

Ensure the elements inside also have appropriate equality. If the collection or its elements are mutable, the equality and hash code of the containing object can change as well.

## 8. Do not mutate fields participating in equality after inserting into a hash collection

If an object is placed into a `HashSet` or used as a `HashMap` key, fields participating in `equals` and `hashCode` should remain immutable while the object is in the collection.

For example, if `tenant` or `accountId` changes after adding an `AccountKey` to a `HashSet`, the new hash code may differ from the hash code at insertion time. Looking up or removing the object may then fail to work as expected.

This is a practical reason to use `final` fields for value classes:

~~~java
private final String tenant;
private final long accountId;
~~~

`final` protects against reassigning references or primitive values. For a field referencing a mutable collection, merely declaring the reference `final` is not enough; make a defensive copy or use an unmodifiable collection if equality depends on its contents.

## 9. When to write equals manually vs. when to use a record?

Since Java 16, `record` is an official feature for declaring data classes. A record automatically generates `equals`, `hashCode`, and `toString` based on its components:

~~~java
public record AccountKey(String tenant, long accountId) {
}
~~~

If the default component-based equality meets your requirements, you usually do not need to write `equals` manually for a record. Records are also `final` types, so there is no issue of subclasses extending state as with ordinary data classes.

Regular classes still need an explicit `equals` when:

- An existing API or class model cannot be converted to a record.
- The equality rule intentionally differs from default component comparison.
- Compatibility with an existing class design must be preserved.

In those cases, a pattern variable makes the type-check part of `equals(Object)` cleaner and eliminates manual casting.

**Remember:** In `equals(Object obj)`, use `obj instanceof DataType other` to check the type and bind the matched variable in one step. After a guard clause, `other` is available only when the pattern succeeded. Compare the same set of fields in `equals` and `hashCode`, and clearly decide whether the data class allows inheritance to keep the equality contract stable.
