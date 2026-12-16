# Accumulating Multiple Form Validation Errors with Applicative

## 1. Hands-On Problem: How Many Errors Should a Form with Six Invalid Fields Report?

Suppose a user fills out an account registration form with fields: name, email, age, password, password confirmation, and terms acceptance. They submit:

```text
name          = " "
email         = "not-an-email"
age           = "17"
password      = "abc"
confirmation  = ""
acceptedTerms = false
```

A *fail-fast* design returns the blank name error and stops. The user fixes the name, resubmits, gets the email error, and keeps fixing one field at a time. This experience is poor when **multiple independent fields can be validated in a single pass**.

The goal of this exercise is to produce:

```text
name          → required
email         → invalid_format
age           → too_young
password      → too_short
password      → missing_uppercase
password      → missing_digit
confirmation  → required
acceptedTerms → must_accept
```

All eight errors are collected together in a clear order without losing information about any invalid field. Once the independent checks pass, we perform a **dependent** check: the confirmation password must match the validated password.

This exercise belongs to the **Hands-on Practice** chapter of the **FUNCTIONAL_PROGRAMMING** module. The module goal is mastering functional programming thinking: pure functions, immutable data, higher-order functions, composition, recursion, lazy evaluation, side effects, Functor/Monad, and trade-offs when applying functional style to software design. Specifically, this exercise shows **Applicative** fits well when independent checks must accumulate errors, whereas **Monad/`flatMap`** fits when the next step depends on the previous value.

The exercise uses **Java 17** and **JUnit Jupiter 5**. The complete reference source code appears in section 13; earlier sections explain the thinking so you can implement it yourself before viewing the solution.

### After This Lesson, You Will Be Able To

1. Explain why a chain of `flatMap` calls normally returns only the first error.
2. Design `Validation<T>` representing **either success or a non-empty list of errors**.
3. Write `map`, `map2`, `map3`, and `ap` following the Applicative pattern.
4. Combine errors from multiple fields without mutating input data.
5. Choose how to combine independent checks with dependent checks.
6. Preserve ordering, error codes, field locations, and privacy policies.
7. Write tests covering all four combinations: success/failure across two checks.
8. Test error lists, blank fields, boundary values, and composition laws.
9. Extend to a list of form rows using `traverse`.
10. Recognize when validation must move from the pure core to the I/O layer.

## 2. Desired Output: Errors Are Data, Not Logs

Form validation is a transformation:

```text
RawForm
   │
   ▼
Validation<Registration>
   │
   ├── Success(Registration)
   │
   └── Failure([FormError, FormError, ...])
```

We use structured errors:

```java
record FormError(String field, String code) {}
```

Examples:

```java
new FormError("email", "invalid_format");
new FormError("password", "missing_digit");
```

**Do not** use free-form strings like `"Password abc123 is too weak"` as canonical errors. Reasons:

- Messages can be localized into Vietnamese/English at the UI layer.
- Tests assert stable error codes without depending on wording.
- The frontend knows the exact field to highlight.
- Avoids echoing passwords or personal data inside messages.
- Errors can be grouped, counted, or prioritized without text parsing.

**Lesson contract:** `Failure` holds **at least one error**, and each error has non-blank `field` and `code`. `Success` holds a validated, non-null value. The error list is copied and cannot be modified from outside.

## 3. Business Rules of the Form

To practice accurately, we define all rules upfront rather than letting the implementation guess:

| Field | Validity Rule | Error Codes When Invalid |
| --- | --- | --- |
| `name` | Non-null/non-blank, after `strip` length 2–60 Java `char` units | `required`, `too_short`, `too_long` |
| `email` | Non-blank, max length 254, matches illustrative email pattern | `required`, `invalid_format` |
| `age` | ASCII digit string parsing to integer 18 through 120 | `required`, `invalid_format`, `out_of_range`, `too_young`, `too_old` |
| `password` | Non-empty; at least 12 `char`s, contains uppercase and digit | `required`, `too_short`, `missing_uppercase`, `missing_digit` |
| `confirmation` | Non-null and non-empty | `required` |
| `acceptedTerms` | Must be `true` | `must_accept` |
| Password match | `confirmation` equals `password` | `does_not_match` |

**Note:** This is an educational policy, not a full RFC-compliant email validator or a recommendation to build custom production password security. Real applications need dedicated password security rules, proper hashing, and must never log or store plaintext passwords.

### 3.1. Different Categories of Checks

**Independent** group:

```text
validateName(raw.name)
validateEmail(raw.email)
validateAge(raw.age)
validatePassword(raw.password)
validateConfirmation(raw.confirmation)
validateTerms(raw.acceptedTerms)
```

**Dependent** group:

```text
Once password and confirmation pass validation:
    password == confirmation ?
```

You cannot meaningfully check whether two normalized values match if a prerequisite step failed. Hence we build **two stages** rather than forcing everything into one fail-fast chain.

## 4. Why Plain `flatMap` Loses Independent Errors

Suppose we have:

```java
Validation<String> name = checkName(raw.name());
Validation<String> email = checkEmail(raw.email());
Validation<Integer> age = checkAge(raw.ageText());
```

A Monad-style dependent chain looks like:

```java
checkName(raw.name()).andThen(name ->
    checkEmail(raw.email()).andThen(email ->
        checkAge(raw.ageText()).map(age ->
            new Personal(name, email, age)
        )
    )
);
```

When `checkName` returns Failure, the lambda inside `andThen` **does not run**, so `checkEmail` and `checkAge` are never called. That is the **right** behavior for a dependent sequence: without a valid `CustomerId`, you cannot query that customer's orders.

Yet for independent form fields, it forces the user to fix errors one round-trip at a time. We need a combinator that gathers errors from **both sides**, even when one side fails.

### 4.1. What Do We Need Beyond `flatMap`?

An operator:

```text
map2:
    Validation<A> × Validation<B> × (A × B → C)
           → Validation<C>
```

Rules:

- Both sides succeed → compute `combine(a,b)` and return Success.
- Left fails → keep left errors.
- Right fails → keep right errors.
- Both fail → **concatenate the two error lists**.

This is **Applicative validation**.

## 5. Applicative Viewed as a Decision Table

Let `first : Validation<A>` and `second : Validation<B>`. The result of `map2(first, second, combine)`:

| `first` | `second` | Result |
| --- | --- | --- |
| `Success(a)` | `Success(b)` | `Success(combine(a,b))` |
| `Failure([e1])` | `Success(b)` | `Failure([e1])` |
| `Success(a)` | `Failure([e2])` | `Failure([e2])` |
| `Failure([e1])` | `Failure([e2])` | `Failure([e1,e2])` |

Try two errors on the left and three on the right:

```text
Failure([name.required, name.too_short])
    ⊗
Failure([email.invalid, age.too_young, terms.must_accept])
    =
Failure([
  name.required,
  name.too_short,
  email.invalid,
  age.too_young,
  terms.must_accept
])
```

The `⊗` symbol here illustrates **left-to-right error concatenation**, not Java syntax.

### 5.1. Why Not Just Use `Optional`?

`Optional.empty()` represents **an absent result**, carrying no *field*, *error code*, or **multiple causes**. An error group should be structured data, such as `List<FormError>` inside Failure.

### 5.2. Why Not Catch Every Exception?

Exceptions can signal programmer bugs, database errors, timeouts, or bad data. **Only expected validation failures** should become `FormError` values per contract. Never catch broad `Exception` to "collect more errors" and accidentally mask system outages.

## 6. Error Concatenation Is the Algebraic Foundation of Applicative

An error list supports concatenation:

```text
combineErrors(xs, ys) = xs ++ ys
```

List concatenation is **associative**:

```text
(xs ++ ys) ++ zs = xs ++ (ys ++ zs)
```

And has an **identity element**, the empty list:

```text
[] ++ xs = xs
xs ++ [] = xs
```

Thus, List under concatenation forms a **Monoid**. From the perspective of combining two failures, an associative combining operation (a Semigroup structure) is already very useful.

**Why does `Failure` still forbid an empty error list?** Because a "failed with zero reasons" state is awkward for UIs to handle. The empty list identity is used **internally during accumulation**, not as a valid public `Failure([])` state.

### 6.1. Error Concatenation Order Is Not Commutative

```text
[A] ++ [B] = [A, B]
[B] ++ [A] = [B, A]
```

Both lists contain the same errors in **different orders**. This lesson chooses ordering by **field order on the form**, then rule order within each field. That gives UIs and tests deterministic outputs.

If a business treats errors as an unordered set, compare as sets/multisets with explicit deduplication rules; never silently reorder via `HashMap` or parallel Streams and introduce nondeterministic order.

## 7. Step 1: Modeling `Success` and `Failure` as Typed Variants

Java 17 supports `sealed interface` and `record`, convenient for sum-type modeling:

```java
public sealed interface Validation<T>
    permits Success, Failure {

    <R> R fold(
        Function<? super T, ? extends R> onSuccess,
        Function<? super List<FormError>, ? extends R> onFailure
    );
}
```

Two records:

```java
public record Success<T>(T value)
    implements Validation<T> {

    public Success {
        Objects.requireNonNull(value, "value");
    }

    @Override
    public <R> R fold(
        Function<? super T, ? extends R> onSuccess,
        Function<? super List<FormError>, ? extends R> onFailure
    ) {
        return onSuccess.apply(value);
    }
}

public record Failure<T>(List<FormError> errors)
    implements Validation<T> {

    public Failure {
        errors = List.copyOf(
            Objects.requireNonNull(errors, "errors")
        );

        if (errors.isEmpty()) {
            throw new IllegalArgumentException(
                "failure must have at least one error"
            );
        }
    }

    @Override
    public <R> R fold(
        Function<? super T, ? extends R> onSuccess,
        Function<? super List<FormError>, ? extends R> onFailure
    ) {
        return onFailure.apply(errors);
    }
}
```

These are **excerpts** from the complete class in section 13. In the exercise, these records are **nested inside `FormValidationDemo`** so everything runs from one Java file.

### 7.1. Why Use `fold`?

`fold` requires providing **both handlers**:

```text
fold(onSuccess, onFailure)
```

Because it is a method on both records, we avoid `instanceof Success<T>` pattern matching with type parameters that can clash with Java 17 type erasure. `fold` also lets us write `map`, `andThen`, and `map2` cleanly and type-safely.

### 7.2. Immutability of Error Data

`Failure` uses `List.copyOf`: if a caller passes a mutable `ArrayList`, Failure copies the list structure and prevents callers from adding or removing errors afterward. `FormError` elements are records holding Strings, suitable for this lesson's snapshots.

## 8. Step 2: `map` Transforms Success and Preserves Errors

For `Validation<T>`, `map` takes `T → U`:

```java
default <U> Validation<U> map(
    Function<? super T, ? extends U> mapper
) {
    Objects.requireNonNull(mapper, "mapper");

    return this.<Validation<U>>fold(
        value -> new Success<U>(mapper.apply(value)),
        errors -> new Failure<U>(errors)
    );
}
```

Semantics:

```text
Success(5).map(x -> x + 1) → Success(6)
Failure([e]).map(f)      → Failure([e])
```

If the mapper is a **pure, total** function on the valid domain, it introduces no errors. `map` simply transforms a **validated value**.

### 8.1. Beware of Null-Returning or Throwing Callbacks

`Success` forbids null values. Hence a mapper returning null triggers `NullPointerException` in the constructor. Do not convert such programmer bugs into `FormError`, because `FormError` represents **user input validation errors**, not arbitrary runtime failures.

## 9. Step 3: `andThen` for Dependent Checks

`andThen` follows Monad's `flatMap` direction:

```java
default <U> Validation<U> andThen(
    Function<? super T, ? extends Validation<U>> next
) {
    Objects.requireNonNull(next, "next");

    return this.<Validation<U>>fold(
        value -> Objects.requireNonNull(
            next.apply(value),
            "next result"
        ),
        errors -> new Failure<U>(errors)
    );
}
```

If the prior step is Failure, the `next` callback **is not invoked**.

Example:

```java
Validation<Integer> parsedAge = checkAge("20");

Validation<String> message = parsedAge.andThen(age ->
    age >= 18
        ? ok("adult")
        : error("age", "too_young")
);
```

If `parsedAge` failed to parse an integer, we cannot meaningfully evaluate `age >= 18`. That is a sound dependent chain.

**However**, when checking name and email independently, `andThen` cannot collect both errors. We need `map2`.

## 10. Step 4: Writing `map2` to Combine Both Left and Right Errors

Using `fold`, we handle all four cases explicitly:

```java
public static <A, B, R> Validation<R> map2(
    Validation<A> first,
    Validation<B> second,
    BiFunction<? super A, ? super B, ? extends R> combine
) {
    Objects.requireNonNull(first, "first");
    Objects.requireNonNull(second, "second");
    Objects.requireNonNull(combine, "combine");

    return first.<Validation<R>>fold(
        left -> second.<Validation<R>>fold(
            right -> new Success<R>(
                combine.apply(left, right)
            ),
            errorsRight -> new Failure<R>(errorsRight)
        ),
        errorsLeft -> second.<Validation<R>>fold(
            right -> new Failure<R>(errorsLeft),
            errorsRight -> new Failure<R>(
                concat(errorsLeft, errorsRight)
            )
        )
    );
}

private static List<FormError> concat(
    List<FormError> left,
    List<FormError> right
) {
    List<FormError> combined =
        new ArrayList<>(left.size() + right.size());

    combined.addAll(left);
    combined.addAll(right);

    return List.copyOf(combined);
}
```

`concat` uses a **local mutable `ArrayList`** to build the result, then returns an unmodifiable snapshot. That fits functional design cleanly: immutable at the **public interface**, with non-escaping local mutation inside.

### 10.1. What Does Not Happen?

When `first` is Failure, `combine` **does not run**. If `second` is also Failure, we concatenate errors. If `second` is Success, we retain left errors.

Because `first` and `second` are **already-computed Validation values**, no callback is "re-run" to inspect raw fields. Applicative simply combines results of independent checks already performed.

### 10.2. Java Evaluates Arguments Before Calling `map2`

```java
Validation<Pair<String, String>> result =
    map2(
        checkName(raw.name()),
        checkEmail(raw.email()),
        Pair::new
    );
```

Java evaluates argument expressions in language-defined order before entering `map2`. Because `checkName` returns `Failure` **as a value** rather than throwing an exception, `checkEmail` still runs and returns its own errors.

If `checkName` throws an unexpected exception, evaluation stops before trailing arguments run; **Applicative does not automatically catch exceptions**. Expected validators must handle bad input with `Failure` rather than throwing on contracted scenarios.

## 11. Step 5: Building `map3` from `map2`

Forms have more than two fields. We do not need to write 8 combinations by hand for three arguments:

```java
public record Pair<A, B>(A first, B second) {}

@FunctionalInterface
public interface TriFunction<A, B, C, R> {
    R apply(A first, B second, C third);
}

public static <A, B, C, R> Validation<R> map3(
    Validation<A> first,
    Validation<B> second,
    Validation<C> third,
    TriFunction<? super A, ? super B,
                ? super C, ? extends R> combine
) {
    Objects.requireNonNull(combine, "combine");

    Validation<Pair<A, B>> firstTwo =
        map2(first, second, Pair::new);

    return map2(
        firstTwo,
        third,
        (pair, value) -> combine.apply(
            pair.first(),
            pair.second(),
            value
        )
    );
}
```

Thanks to associativity of error concatenation, three failing `Validation`s produce one ordered error list:

```text
first errors ++ second errors ++ third errors
```

Never add `if (firstFailure) return firstFailure` at the form level, because that **drops errors** from other fields.

### 11.1. When Do You Need `map4`, `map5`?

You can compose them by nesting `map2` and temporary records, use a library providing higher-arity combinators, or build a semantic builder. This lesson uses **two `map3`s + one `map2`** for six fields, which stays clear without exploding overloads.

## 12. Step 6: Understanding `ap` — The Classic Form of Applicative

A formal Applicative definition typically pairs `pure` with applying a function wrapped inside the context:

```text
pure(x) : Validation<A>

ap:
    Validation<Function<A, B>>
    × Validation<A>
    → Validation<B>
```

Since we already have `map2`, writing `ap` is short:

```java
public static <A, B> Validation<B> ap(
    Validation<Function<A, B>> function,
    Validation<A> argument
) {
    return map2(
        function,
        argument,
        (fn, value) -> fn.apply(value)
    );
}
```

Example:

```java
Validation<Function<Integer, Integer>> plusOne =
    ok(value -> value + 1);

Validation<Integer> input = ok(5);

Validation<Integer> output = ap(plusOne, input);

// Success(6)
```

`map2` is the **Java-ergonomic form** because it avoids nested curried functions. The core idea remains "multiple values wrapped in a context, combined by a pure function."

Do not confuse Applicative with any Java `Application` library; the name comes from the mathematical structure of function application inside a context.

## 13. Reference Solution: A Complete Single-File Java 17 Program

Save the following code in **`FormValidationDemo.java`** when practicing in your own project. This is a self-contained program using only Java standard library classes. The current lesson is instructional only; do not create extra files beyond the assigned lesson files.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.function.BiFunction;
import java.util.function.Function;

public final class FormValidationDemo {
    private FormValidationDemo() {}

    public record FormError(String field, String code) {
        public FormError {
            Objects.requireNonNull(field, "field");
            Objects.requireNonNull(code, "code");

            if (field.isBlank() || code.isBlank()) {
                throw new IllegalArgumentException(
                    "field and code must not be blank"
                );
            }
        }
    }

    // Raw data at the form boundary: Strings may be null.
    public record RegistrationForm(
        String name,
        String email,
        String ageText,
        String password,
        String confirmation,
        boolean acceptedTerms
    ) {}

    // Validated value. Password exists here temporarily for
    // illustration only; never log or store it in plaintext.
    public record Registration(
        String name,
        String email,
        int age,
        String password
    ) {}

    public sealed interface Validation<T>
        permits Success, Failure {

        <R> R fold(
            Function<? super T, ? extends R> onSuccess,
            Function<? super List<FormError>,
                     ? extends R> onFailure
        );

        default <U> Validation<U> map(
            Function<? super T, ? extends U> mapper
        ) {
            Objects.requireNonNull(mapper, "mapper");

            return this.<Validation<U>>fold(
                value -> new Success<U>(
                    mapper.apply(value)
                ),
                errors -> new Failure<U>(errors)
            );
        }

        default <U> Validation<U> andThen(
            Function<? super T,
                     ? extends Validation<U>> next
        ) {
            Objects.requireNonNull(next, "next");

            return this.<Validation<U>>fold(
                value -> Objects.requireNonNull(
                    next.apply(value),
                    "next result"
                ),
                errors -> new Failure<U>(errors)
            );
        }
    }

    public record Success<T>(T value)
        implements Validation<T> {

        public Success {
            Objects.requireNonNull(value, "value");
        }

        @Override
        public <R> R fold(
            Function<? super T, ? extends R> onSuccess,
            Function<? super List<FormError>,
                     ? extends R> onFailure
        ) {
            return onSuccess.apply(value);
        }
    }

    public record Failure<T>(List<FormError> errors)
        implements Validation<T> {

        public Failure {
            errors = List.copyOf(
                Objects.requireNonNull(errors, "errors")
            );

            if (errors.isEmpty()) {
                throw new IllegalArgumentException(
                    "failure requires errors"
                );
            }
        }

        @Override
        public <R> R fold(
            Function<? super T, ? extends R> onSuccess,
            Function<? super List<FormError>,
                     ? extends R> onFailure
        ) {
            return onFailure.apply(errors);
        }
    }

    public static <T> Validation<T> ok(T value) {
        return new Success<>(value);
    }

    public static <T> Validation<T> error(
        String field,
        String code
    ) {
        return new Failure<>(
            List.of(new FormError(field, code))
        );
    }

    private static List<FormError> concat(
        List<FormError> left,
        List<FormError> right
    ) {
        List<FormError> combined =
            new ArrayList<>(left.size() + right.size());

        combined.addAll(left);
        combined.addAll(right);

        return List.copyOf(combined);
    }

    public static <A, B, R> Validation<R> map2(
        Validation<A> first,
        Validation<B> second,
        BiFunction<? super A, ? super B,
                   ? extends R> combine
    ) {
        Objects.requireNonNull(first, "first");
        Objects.requireNonNull(second, "second");
        Objects.requireNonNull(combine, "combine");

        return first.<Validation<R>>fold(
            left -> second.<Validation<R>>fold(
                right -> new Success<R>(
                    combine.apply(left, right)
                ),
                errorsRight ->
                    new Failure<R>(errorsRight)
            ),
            errorsLeft -> second.<Validation<R>>fold(
                right -> new Failure<R>(errorsLeft),
                errorsRight -> new Failure<R>(
                    concat(errorsLeft, errorsRight)
                )
            )
        );
    }

    public record Pair<A, B>(A first, B second) {}

    @FunctionalInterface
    public interface TriFunction<A, B, C, R> {
        R apply(A first, B second, C third);
    }

    public static <A, B, C, R> Validation<R> map3(
        Validation<A> first,
        Validation<B> second,
        Validation<C> third,
        TriFunction<? super A, ? super B,
                    ? super C, ? extends R> combine
    ) {
        Objects.requireNonNull(combine, "combine");

        Validation<Pair<A, B>> firstTwo =
            map2(first, second, Pair::new);

        return map2(
            firstTwo,
            third,
            (pair, last) -> combine.apply(
                pair.first(),
                pair.second(),
                last
            )
        );
    }

    public static <A, B> Validation<B> ap(
        Validation<Function<A, B>> function,
        Validation<A> argument
    ) {
        return map2(
            function,
            argument,
            (fn, value) -> fn.apply(value)
        );
    }

    public static Validation<String> checkName(
        String raw
    ) {
        if (raw == null || raw.isBlank()) {
            return error("name", "required");
        }

        String value = raw.strip();

        if (value.length() < 2) {
            return error("name", "too_short");
        }

        if (value.length() > 60) {
            return error("name", "too_long");
        }

        return ok(value);
    }

    public static Validation<String> checkEmail(
        String raw
    ) {
        if (raw == null || raw.isBlank()) {
            return error("email", "required");
        }

        String value = raw.strip();

        // Minimal regex for teaching Validation, not exhaustive
        // for every RFC-valid email format.
        boolean formatOk = value.matches(
            "[^@\\s]+@[^@\\s]+\\.[^@\\s]+"
        );

        if (value.length() > 254 || !formatOk) {
            return error("email", "invalid_format");
        }

        return ok(value);
    }

    public static Validation<Integer> checkAge(
        String raw
    ) {
        if (raw == null || raw.isBlank()) {
            return error("age", "required");
        }

        String value = raw.strip();

        if (!value.matches("[0-9]+")) {
            return error("age", "invalid_format");
        }

        int age;

        try {
            age = Integer.parseInt(value);
        } catch (NumberFormatException ex) {
            return error("age", "out_of_range");
        }

        if (age < 18) {
            return error("age", "too_young");
        }

        if (age > 120) {
            return error("age", "too_old");
        }

        return ok(age);
    }

    public static Validation<String> checkPassword(
        String raw
    ) {
        if (raw == null || raw.isEmpty()) {
            return error("password", "required");
        }

        List<FormError> errors = new ArrayList<>();

        if (raw.length() < 12) {
            errors.add(new FormError(
                "password",
                "too_short"
            ));
        }

        if (raw.codePoints()
            .noneMatch(Character::isUpperCase)) {
            errors.add(new FormError(
                "password",
                "missing_uppercase"
            ));
        }

        if (raw.codePoints()
            .noneMatch(Character::isDigit)) {
            errors.add(new FormError(
                "password",
                "missing_digit"
            ));
        }

        if (!errors.isEmpty()) {
            return new Failure<>(errors);
        }

        return ok(raw);
    }

    public static Validation<String> checkConfirmation(
        String raw
    ) {
        if (raw == null || raw.isEmpty()) {
            return error("confirmation", "required");
        }

        return ok(raw);
    }

    public static Validation<Boolean> checkTerms(
        boolean accepted
    ) {
        return accepted
            ? ok(true)
            : error("acceptedTerms", "must_accept");
    }

    private record Personal(
        String name,
        String email,
        int age
    ) {}

    private record Security(
        String password,
        String confirmation,
        boolean acceptedTerms
    ) {}

    private record IndependentlyChecked(
        String name,
        String email,
        int age,
        String password,
        String confirmation
    ) {}

    public static Validation<Registration> validate(
        RegistrationForm raw
    ) {
        Objects.requireNonNull(raw, "form");

        // Stage A: independent fields.
        Validation<Personal> personal = map3(
            checkName(raw.name()),
            checkEmail(raw.email()),
            checkAge(raw.ageText()),
            Personal::new
        );

        Validation<Security> security = map3(
            checkPassword(raw.password()),
            checkConfirmation(raw.confirmation()),
            checkTerms(raw.acceptedTerms()),
            Security::new
        );

        Validation<IndependentlyChecked> checked = map2(
            personal,
            security,
            (p, s) -> new IndependentlyChecked(
                p.name(),
                p.email(),
                p.age(),
                s.password(),
                s.confirmation()
            )
        );

        // Stage B: dependent condition.
        return checked.andThen(value -> {
            if (!value.password().equals(
                value.confirmation()
            )) {
                return error(
                    "confirmation",
                    "does_not_match"
                );
            }

            return ok(new Registration(
                value.name(),
                value.email(),
                value.age(),
                value.password()
            ));
        });
    }

    public static List<FormError> errorsOf(
        Validation<?> result
    ) {
        Objects.requireNonNull(result, "result");

        return result.<List<FormError>>fold(
            value -> List.of(),
            errors -> errors
        );
    }

    public static void main(String[] args) {
        RegistrationForm invalid =
            new RegistrationForm(
                " ",
                "not-an-email",
                "17",
                "abc",
                "",
                false
            );

        Validation<Registration> result =
            validate(invalid);

        // Never print Registration or plaintext passwords.
        for (FormError error : errorsOf(result)) {
            System.out.println(
                error.field() + ":" + error.code()
            );
        }
    }
}
```

### 13.1. Output of the Reference Program

```text
name:required
email:invalid_format
age:too_young
password:too_short
password:missing_uppercase
password:missing_digit
confirmation:required
acceptedTerms:must_accept
```

Each line is a **coded error**, containing no user password or email. Errors are grouped with `Personal` before `Security`, and within each group in the order passed to `map3`.

### 13.2. Code Scope

- `FormValidationDemo` uses only standard Java classes.
- Validators access no DB/network, read no clock/random, and never mutate caller data.
- Returned error lists are unmodifiable snapshots.
- `Registration` holds the password temporarily to illustrate the next step; production systems must hand passwords off to secure handling at the appropriate boundary.
- Email pattern and length policies are for learning the technique and must be replaced with product specifications in real deployments.
- Avoid `parallelStream` or coroutines for running these validators; **data independence** does not mean checks must execute in parallel.

## 14. Reading the Code Outside-In: Why Is Every Field Checked?

The call:

```java
Validation<Personal> personal = map3(
    checkName(raw.name()),
    checkEmail(raw.email()),
    checkAge(raw.ageText()),
    Personal::new
);
```

produces three **independent validation results** and then combines them. Even when `checkName` returns Failure, the remaining two checks still run during normal argument evaluation.

Similarly:

```java
Validation<Security> security = map3(
    checkPassword(raw.password()),
    checkConfirmation(raw.confirmation()),
    checkTerms(raw.acceptedTerms()),
    Security::new
);
```

A Failure in `personal` **does not prevent** constructing `security`. `map2(personal, security, ...)` then concatenates errors from both groups.

Only when **all six independent results are Success** does `checked.andThen(...)` run the password comparison step. The output can never be "partially valid" as an invalid `Registration` object.

### 14.1. Explaining the Three Clear Checkpoints

```text
RawForm
  │
  ├─ independent personal checks ──► Validation<Personal>
  │
  ├─ independent security checks ──► Validation<Security>
  │
  └─ map2
        │
        ├── Failure: ALL collected independent errors
        │
        └── Success(IndependentlyChecked)
                    │
                    ▼
             andThen password match
                    │
                    ├── Failure(confirmation mismatch)
                    └── Success(Registration)
```

This is an intentional combination of **Applicative** and **Monad-style dependent chaining**, not mutually exclusive choices.

## 15. Complete Error Walkthrough: Why Eight Errors?

With the problem input:

```text
name=" "
email="not-an-email"
age="17"
password="abc"
confirmation=""
acceptedTerms=false
```

Each branch produces:

| Check | Result |
| --- | --- |
| `checkName(" ")` | Failure([name.required]) |
| `checkEmail("not-an-email")` | Failure([email.invalid_format]) |
| `checkAge("17")` | Failure([age.too_young]) |
| `checkPassword("abc")` | Failure([password.too_short, password.missing_uppercase, password.missing_digit]) |
| `checkConfirmation("")` | Failure([confirmation.required]) |
| `checkTerms(false)` | Failure([acceptedTerms.must_accept]) |

The Personal group has **3 errors**. The Security group has **5 errors**. The final `map2` receives two Failures and returns **8 errors**.

### 15.1. Why Is `confirmation.does_not_match` Absent?

Because confirmation is empty, there is no valid value to compare against. Adding both `required` and `does_not_match` here would show duplicate-cause errors or mislead the user.

Once all independent fields are valid, the dependent step determines mismatch. That is an **explicit UX/contract choice**, not a mandatory rule for every form.

## 16. Success Walkthrough: Normalized Values

Input:

```java
var valid = new FormValidationDemo.RegistrationForm(
    "  Lan Nguyen  ",
    "lan@example.test",
    "20",
    "StrongPass2026",
    "StrongPass2026",
    true
);
```

Output:

```java
new FormValidationDemo.Success<>(
    new FormValidationDemo.Registration(
        "Lan Nguyen",
        "lan@example.test",
        20,
        "StrongPass2026"
    )
);
```

Name is normalized with `strip()`. Age is parsed as an integer; password **is never stripped or case-folded**, since doing so silently alters the user's secret. Email only strips outer whitespace; the example does not lowercase the whole address because doing so can alter local-part meaning in some systems.

### 16.1. Only Success Holds `Registration`

This is an important invariant: downstream business logic after validation does not need to re-check `age >= 18` or `acceptedTerms`. Yet this **is not proof** that all external-world conditions hold; invariants tied to the DB, permissions, or sessions still belong at other boundaries.

## 17. Password Confirmation: A Dependent Check Clarifying Applicative Limits

Suppose:

```text
password     = "StrongPass2026"
confirmation = "StrongPass2027"
```

Both values pass their individual independent checks. After `map2`, `andThen` detects the mismatch and returns:

```java
Failure([
    FormError("confirmation", "does_not_match")
])
```

A common question: **"Can Applicative check a relationship between two fields?"**

Yes, if both raw inputs are already present and the relational check is modeled as a validator **independent of prior results** under a specific design. However, in this lesson we want to avoid reporting a mismatch when either field is individually invalid. Thus the comparison sits **after** the Applicative stage.

### 17.1. Trade-Off of the Two-Stage Design

If email is invalid while password and confirmation are individually valid yet mismatched, the reference code returns the email error and **does not yet return mismatch**, because the second stage runs only when the entire first stage succeeds.

If a product requires **showing mismatch even when email is invalid**, you can:

1. Validate the password and confirmation pair separately, running mismatch when **both succeed**.
2. Combine that pair's result applicatively with name/email/age/terms.
3. Avoid gating the whole form with `andThen` for a relation depending on only two fields.

This collects mismatch and email errors together while still avoiding cascading errors when password is empty. That is **dependency graph design**: only checks with direct data dependencies need fail-fast chaining.

## 18. Distinguishing Applicative, Monad, and Error-Accumulating Validation

| Combinator | Next Step Needs Previous Value? | When Prior Step Fails | Accumulates Independent Errors? |
| --- | --- | --- | --- |
| `map` | Takes one value inside context | Keeps Failure | Does not accumulate new errors |
| `andThen`/`flatMap` | Yes | Next step does not run | Typically fail-fast |
| Applicative `map2`/`map3` | No data dependency between validators | Evaluates results on both sides | Yes, via error concatenation |
| Multi-row error accumulation | Rows validated independently | Does not skip remaining rows | Yes |
| DB lookup depending on ID | Yes | Skips DB when ID is missing | Should not accumulate as field errors |

A `Validation` implementation can expose **both `map2` and `andThen`**. Do not assume `andThen` inherits `map2`'s **error-accumulating semantics**. When a continuation only exists given a valid previous value, there is no general way to compute "all errors of a step that cannot yet run."

### 18.1. Visualizing via a Dependency Graph

```text
Name ─────────┐
Email ────────┤
Age ──────────┼──── independent
Password ─────┤
Confirmation ─┤
Terms ────────┘
       │
       ▼
   Dependencies:
     Password + Confirmation → must_match
       │
       ▼
   Valid Registration
```

This separation mirrors thinking of **Applicative for static branches** and **Monad for value-dependent branches**.

## 19. Why Structured Errors Beat Hand-Concatenated Prose Strings

Instead of:

```java
new FormError(
    "password",
    "Password is not secure enough: " + raw
);
```

use:

```java
new FormError(
    "password",
    "missing_digit"
);
```

On the frontend, error codes map to localized messages:

```text
password.missing_digit
    → "Password must contain at least one digit."

age.too_young
    → "Registrant must be at least 18 years old."

acceptedTerms.must_accept
    → "You must accept the terms to continue."
```

The pure form validator layer **does not need to know the UI language**. This lesson emphasizes separating data from effects and presentation: the core returns `FormError`, the UI decides display text, and the service decides logging or reporting.

### 19.1. Keep Passwords Out of `FormError`

Even when error codes are safe, `Registration` in the demo still holds the password. Avoid printing `result` directly because record `toString()` can expose the password field. Only print `errorsOf(result)` or a redacted summary.

## 20. First Test: Two Successful Results

The following tests assume `FormValidationDemo.java` from section 13 sits in the same source setup as `FormValidationDemoTest.java` in a project with JUnit Jupiter 5.

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class FormValidationDemoTest {
    @Test
    void map2CombinesTwoSuccesses() {
        var first = FormValidationDemo.ok(2);
        var second = FormValidationDemo.ok(3);

        var result = FormValidationDemo.map2(
            first,
            second,
            Integer::sum
        );

        assertEquals(
            new FormValidationDemo.Success<>(5),
            result
        );
    }
}
```

This test covers only **Success + Success**. Applicative accumulation requires testing at least the other three cases.

## 21. The Four Mandatory `map2` Cases

A concise test suite locks down the decision table:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import org.junit.jupiter.api.Test;

class Map2CasesTest {
    @Test
    void successAndSuccessCombines() {
        var result = FormValidationDemo.map2(
            FormValidationDemo.ok(2),
            FormValidationDemo.ok(3),
            Integer::sum
        );

        assertEquals(
            new FormValidationDemo.Success<>(5),
            result
        );
    }

    @Test
    void failureOnLeftIsKept() {
        var result = FormValidationDemo.map2(
            FormValidationDemo.<Integer>error(
                "a", "missing"
            ),
            FormValidationDemo.ok(3),
            Integer::sum
        );

        assertEquals(
            List.of(new FormValidationDemo.FormError(
                "a", "missing"
            )),
            FormValidationDemo.errorsOf(result)
        );
    }

    @Test
    void failureOnRightIsKept() {
        var result = FormValidationDemo.map2(
            FormValidationDemo.ok(2),
            FormValidationDemo.<Integer>error(
                "b", "invalid"
            ),
            Integer::sum
        );

        assertEquals(
            List.of(new FormValidationDemo.FormError(
                "b", "invalid"
            )),
            FormValidationDemo.errorsOf(result)
        );
    }

    @Test
    void bothFailuresAccumulateInOrder() {
        var result = FormValidationDemo.map2(
            FormValidationDemo.<Integer>error(
                "a", "missing"
            ),
            FormValidationDemo.<Integer>error(
                "b", "invalid"
            ),
            Integer::sum
        );

        assertEquals(
            List.of(
                new FormValidationDemo.FormError(
                    "a", "missing"
                ),
                new FormValidationDemo.FormError(
                    "b", "invalid"
                )
            ),
            FormValidationDemo.errorsOf(result)
        );
    }
}
```

If the last case returns only error `a`, `map2` is behaving as **fail-fast** and fails the exercise goal.

### 21.1. Testing That the Combiner Does Not Run When Either Side Fails

A separate test can use a counter as an observer:

```java
java.util.concurrent.atomic.AtomicInteger calls =
    new java.util.concurrent.atomic.AtomicInteger();

var result = FormValidationDemo.map2(
    FormValidationDemo.<Integer>error(
        "a", "missing"
    ),
    FormValidationDemo.ok(3),
    (a, b) -> {
        calls.incrementAndGet();
        return a + b;
    }
);

assertEquals(0, calls.get());
assertEquals(1, FormValidationDemo.errorsOf(result).size());
```

The counter verifies a specific contract: **without two valid values, the combiner function must not run**. It is not advice to put side effects inside production validators.

## 22. End-to-End Test for a Multi-Error Form

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import org.junit.jupiter.api.Test;

class RegistrationValidationTest {
    @Test
    void reportsAllIndependentFieldErrors() {
        var raw = new FormValidationDemo.RegistrationForm(
            " ",
            "not-an-email",
            "17",
            "abc",
            "",
            false
        );

        var result = FormValidationDemo.validate(raw);

        assertEquals(
            List.of(
                new FormValidationDemo.FormError(
                    "name", "required"
                ),
                new FormValidationDemo.FormError(
                    "email", "invalid_format"
                ),
                new FormValidationDemo.FormError(
                    "age", "too_young"
                ),
                new FormValidationDemo.FormError(
                    "password", "too_short"
                ),
                new FormValidationDemo.FormError(
                    "password", "missing_uppercase"
                ),
                new FormValidationDemo.FormError(
                    "password", "missing_digit"
                ),
                new FormValidationDemo.FormError(
                    "confirmation", "required"
                ),
                new FormValidationDemo.FormError(
                    "acceptedTerms", "must_accept"
                )
            ),
            FormValidationDemo.errorsOf(result)
        );
    }
}
```

Why assert **order** too? Because the lesson specifies field order and rule order as a UI contract. If a project displays errors unordered, tests should assert **membership/multiset equality** rather than strict sequence.

### 22.1. Distinguishing "Eight Errors" from "Six Invalid Fields"

`password` has three errors. **Error count** does not equal **invalid field count**. A UI may choose to display only the first error per field, while the validation layer accumulates all of them to provide full context.

## 23. Testing Valid Submissions and Dependent Checks

```java
@Test
void validFormReturnsNormalizedRegistration() {
    var raw = new FormValidationDemo.RegistrationForm(
        "  Lan Nguyen  ",
        "lan@example.test",
        "20",
        "StrongPass2026",
        "StrongPass2026",
        true
    );

    var result = FormValidationDemo.validate(raw);

    assertEquals(
        new FormValidationDemo.Success<>(
            new FormValidationDemo.Registration(
                "Lan Nguyen",
                "lan@example.test",
                20,
                "StrongPass2026"
            )
        ),
        result
    );
}

@Test
void mismatchedConfirmationIsReportedAfterBasicChecks() {
    var raw = new FormValidationDemo.RegistrationForm(
        "Lan Nguyen",
        "lan@example.test",
        "20",
        "StrongPass2026",
        "StrongPass2027",
        true
    );

    assertEquals(
        List.of(new FormValidationDemo.FormError(
            "confirmation", "does_not_match"
        )),
        FormValidationDemo.errorsOf(
            FormValidationDemo.validate(raw)
        )
    );
}
```

**Test security:** exposing a dummy password in public test fixtures is harmless, yet never use real passwords. When displaying outputs to users, never use `Registration.toString()` directly.

## 24. Testing Field-Order Error Policy

The order of `map3(checkName, checkEmail, checkAge, ...)` is:

```text
name errors
  then email errors
  then age errors
```

Combining `Personal` before `Security` preserves the order:

```text
name → email → age → password → confirmation → terms
```

This is a meaningful **canonical order** for the UI. To sort by severity or physical form layout, change the design intentionally and update both specification and tests together.

### 24.1. Never Make Ordering Unintentionally Nondeterministic

Switching `List<FormError>` to `HashSet<FormError>` can:

- Lose duplicate errors.
- Lose ordering.
- Alter equality semantics by field/code.
- Make tests and UI behavior unpredictable.

If duplicate errors truly need deduplication, design an explicit policy; do not treat changing collection types as a harmless refactor.

## 25. Domain Partitioning: Empty, Null, Boundaries, and Bad Formats

A form test suite needs more than one valid input and one completely invalid input. Partition every field:

| Field | Boundary / Special Values | Expected |
| --- | --- | --- |
| Name | `null`, `""`, `" "` | `required` |
| Name | `"A"` | `too_short` |
| Name | `"Ab"` | Success |
| Name | 60 / 61 `char`s long | Success / `too_long` |
| Email | `null`, `""` | `required` |
| Email | `"x@"`, `"x@y"` | `invalid_format` |
| Email | `"x@y.test"` | Success per illustrative regex |
| Age | `null`, `""`, `" "` | `required` |
| Age | `"abc"`, `"-1"` | `invalid_format` |
| Age | `"17"`, `"18"`, `"120"`, `"121"` | `too_young`, Success, Success, `too_old` |
| Age | `"999999999999999"` | `out_of_range` |
| Password | `null`, `""` | `required` |
| Password | length 11/12, missing uppercase, missing digit | Corresponding error codes |
| Confirmation | `null`, `""` | `required` |
| Terms | `false`/`true` | Failure/Success |
| Password match | Matching / mismatched | Success / `does_not_match` |

Note: `" 18 "` is stripped before parsing; `"018"` matches the digit regex and parses to 18, so the example **accepts leading zeros**. To forbid `"018"`, update the specification/regex and add a dedicated test.

### 25.1. Unicode and String Length

`String.length()` returns UTF-16 `char` code units, not user-perceived grapheme clusters. Names containing emoji or combining marks may need a different Unicode policy in real applications. This lesson keeps measurement simple to focus on Applicative rather than claiming full personal-name validation.

## 26. A Single Field Can Also Accumulate Multiple Errors

In `checkPassword`:

```java
List<FormError> errors = new ArrayList<>();

if (raw.length() < 12) {
    errors.add(new FormError("password", "too_short"));
}

if (raw.codePoints().noneMatch(
    Character::isUpperCase
)) {
    errors.add(new FormError(
        "password", "missing_uppercase"
    ));
}

if (raw.codePoints().noneMatch(
    Character::isDigit
)) {
    errors.add(new FormError(
        "password", "missing_digit"
    ));
}
```

We use a **local accumulator** to gather errors for one field, then return an immutable Failure. Nothing here contradicts FP: purity in the sense of no external effects **does not require every internal variable to be a persistent data structure**.

### 26.1. Why Not Return Immediately on Short Password?

Because there are three independent rules on the same string: length, uppercase, and digit. Returning only `too_short` forces users to lengthen the password only to discover missing uppercase or digits on subsequent submits. Field-level accumulation shares the exact same motivation as form-level accumulation.

### 26.2. Avoid Cascading Errors That Hurt UX

An empty password returns **`required`** rather than `required + too_short + missing_uppercase + missing_digit`. This is a **cascading-error suppression rule**: when no value exists, detailed rules do not run.

## 27. Independent vs. Dependent Errors: Do Not Combine Blindly

Consider two fields:

```text
country = "VN"
province = "HCM"
```

Checking whether `country` is in the allowed country list is one step. Checking whether `province` **belongs to that country** is a dependent step. If `country` is invalid, reporting both `country.invalid` and `province.not_in_country` confuses users since there is no valid country to check against.

Good design:

```text
checkCountry → ValidCountry
checkProvinceSyntax → ValidProvince
         │
         ▼
map2 (two basic checks)
         │
         ▼
andThen(isProvinceOfCountry)
```

If there are more independent fields, let them accumulate errors in their own branches before entering this dependent step.

**Ability to model the dependency graph** matters far more than "using as many Applicative combinators as possible."

## 28. When Mismatch Must Be Reported Even If Email Is Invalid

The reference design in section 13 checks mismatch only after **the entire form** passes independent validation. That is simple, yet not optimal UX for every product.

A variant:

```text
name ────────────┐
email ───────────┤
age ─────────────┤
terms ───────────┤
                 │
password ────────┬──┐
confirmation ────┘  │
                    ▼
       validate matching pair
                    │
                    └──── map2 with other fields
```

You can write a helper:

```java
static Validation<String> checkedPasswordPair(
    String password,
    String confirmation
) {
    Validation<String> checkedPassword =
        FormValidationDemo.checkPassword(password);

    Validation<String> checkedConfirmation =
        FormValidationDemo.checkConfirmation(confirmation);

    return FormValidationDemo.map2(
        checkedPassword,
        checkedConfirmation,
        (p, c) -> new FormValidationDemo.Pair<>(p, c)
    ).andThen(pair ->
        pair.first().equals(pair.second())
            ? FormValidationDemo.ok(pair.first())
            : FormValidationDemo.error(
                "confirmation",
                "does_not_match"
            )
    );
}
```

This returns the validated password when both match. You can then compose `checkedPasswordPair` applicatively with `checkName`/`checkEmail`/`checkAge`/`checkTerms`. That way email errors and password mismatch appear together, while an empty password **still** avoids bogus mismatch errors.

### 28.1. UX Design Exercise

Specify the **desired policy** before coding:

- When password is empty, report only `required` or all rules?
- When confirmation is empty, also report mismatch?
- When email is invalid and passwords mismatch, report in the same pass or wait?
- When a field is absent due to an older form version, validate under which API version?

Applicative provides the composition tools; **the business decides which messages are meaningful**.

## 29. Applicative Does Not Mandate Parallel Execution

Independence here means **the email check result does not need the successful result of the name check**. It does not mean the two validators must run on two threads.

In Java:

```java
map2(
    checkName(raw.name()),
    checkEmail(raw.email()),
    Pair::new
);
```

validators run under normal expression evaluation, and `map2` receives their results. There is no `CompletableFuture`, executor, or Parallel Stream.

When validators are pure and fast, sequential execution is straightforward to reason about. Parallelizing makes sense only when performance demands it and concurrency policies, error ordering, resources, and latency have been verified.

### 29.1. Independence for Accumulation Differs from Allowing Arbitrary Effects

If `checkEmail` sends a network request or writes to a database, it is no longer a pure check under this lesson's model. I/O calls involve timeouts, retries, quotas, and effect ordering that belong in the imperative shell.

## 30. From Pure Form to HTTP API: Boundary of Responsibilities

A web service can use the pipeline:

```text
HTTP request
    │
    ▼
Parse JSON/transport
    │
    ▼
RegistrationForm
    │
    ▼
Functional validation core
    ├── Failure(errors) ──> HTTP response with field errors
    │
    └── Success(Registration)
              │
              ▼
      Imperative shell
      - hash password securely
      - check uniqueness against DB
      - save account in transaction
      - send confirmation event
```

**Never write to a database inside `checkName`, `checkAge`, or `map2`**. Keeping pure data validation in the core makes unit tests fast, predictable, and reusable.

### 30.1. HTTP Status Codes Are Not Dictated by FP Structures

An API protocol may choose `400 Bad Request` or `422 Unprocessable Content` depending on conventions, HTTP contracts, and system requirements. This lesson does not mandate a specific status code; what matters is a structured error response without passwords that conforms to your public API.

Conceptual payload example:

```json
{
  "errors": [
    {"field": "name", "code": "required"},
    {"field": "email", "code": "invalid_format"},
    {"field": "age", "code": "too_young"}
  ]
}
```

This illustrates a payload constructed by an HTTP adapter from `FormError`; `Validation` itself has no dependency on web frameworks or JSON serializers.

## 31. Checking Duplicate Email Is a Different Kind of Condition

`checkEmail` in the pure core checks **pattern syntax** only. Checking "is this email already registered?" normally requires querying a database or external service:

```text
format(email) : Validation<String>
emailExists(email) : I/O effect → Boolean/Result
```

Because it performs I/O, it cannot be disguised as pure validation merely because it returns a boolean.

A clean layering approach:

1. Validate basic data with Applicative.
2. Given `Success(Registration)`, orchestrate the email/username uniqueness lookup per policy.
3. If taken, translate that outcome into a typed domain error.
4. On DB timeout, preserve an **infrastructure error** (do not pretend "email already exists").
5. On account creation, database unique constraints remain essential to prevent *check-then-insert* races.

### 31.1. Never Treat a Pre-Check as a Uniqueness Guarantee

Two concurrent requests can both observe that an email does not exist yet and both attempt to insert. A DB unique constraint/transaction enforces the final invariant. Applicative form validation solves **input errors**, not database constraints.

## 32. Accumulating Errors Over a List: The `traverse` Idea

Forms can have multiple rows: lists of products, recipients, or addresses. Each row needs individual validation, and the UI wants errors from **every row**.

```text
List<RawLine>
    │ traverse(validateLine)
    ▼
Validation<List<ValidatedLine>>
```

In the Applicative model:

- If every row succeeds → `Success(List of valid rows)`.
- If one or more rows fail → `Failure(accumulated error list)`.
- For an empty input list → `Success(empty List)` per the general `sequence/traverse` law.
- If the business requires at least one row → add an explicit "list not empty" validator.

### 32.1. Sequential Implementation Using a Local Accumulator

Add this method to `FormValidationDemo` to extend the lab:

```java
public static <A, B> Validation<List<B>> traverse(
    List<A> input,
    Function<? super A,
             ? extends Validation<B>> validator
) {
    Objects.requireNonNull(input, "input");
    Objects.requireNonNull(validator, "validator");

    List<B> values = new ArrayList<>();
    List<FormError> errors = new ArrayList<>();

    for (A item : input) {
        Validation<B> checked = Objects.requireNonNull(
            validator.apply(item),
            "validator result"
        );

        checked.<Void>fold(
            value -> {
                values.add(value);
                return null;
            },
            failures -> {
                errors.addAll(failures);
                return null;
            }
        );
    }

    if (!errors.isEmpty()) {
        return new Failure<>(errors);
    }

    return ok(List.copyOf(values));
}
```

This uses mutable accumulators **within local scope**, without mutating input or returning a mutable List. All items are checked before building the final result, assuming normal `Failure` returns.

### 32.2. Why Not Merge Lists with `map2` on Every Iteration?

You could write:

```text
result = map2(result, check(item), append)
```

However, if `append` copies the entire accumulated list each time, a long loop incurs **quadratic** element-copying cost. A local mutable accumulator is a sound optimization that preserves a pure external interface.

### 32.3. Tagging Errors with Row Indices

Instead of bare `"quantity"`, use a path:

```java
new FormError("items[0].quantity", "must_be_positive");
new FormError("items[3].sku", "required");
```

Paths should be built from **trusted loop indices**, never by concatenating raw user-controlled strings that a frontend evaluates dynamically. If the UI consumes nested structures, design a typed `FieldPath` instead of raw strings.

## 33. Performance Concerns: Accumulating Errors Without Losing Control

For a small 6-field form, allocating a few records and Lists is negligible. Yet a 100,000-row batch can generate millions of errors. Applicative accumulation costs:

- CPU from running **every independent validator**.
- Memory holding all `FormError` instances.
- Repeated list concatenation overhead.
- Large response serialization overhead.
- UX overload if displaying too many errors.

Real APIs can cap returned errors, paginate, or attach a total error count, **but must define that explicitly as policy**. Never silently drop errors via stream short-circuiting if the contract promises "collect all."

### 33.1. Error Caps and Purity

A pure function can accept `maxErrors` and return deterministic results. Yet if a cap stops checking early, it no longer runs "every validator" as in this lesson. State clearly:

```text
AccumulateAll: check all, collect all.
AccumulateUpTo(N): check/collect under cap policy N.
FailFast: stop on first error.
```

Never refer to all three policies by the same vague name.

## 34. Testing `map`, `ap`, and Error Concatenation Laws

Key laws can be verified with JUnit or property-based testing.

### 34.1. `map` Identity

```text
v.map(identity) = v
```

Applies to both Success and Failure:

```java
import java.util.function.Function;

var success = FormValidationDemo.ok(7);
var failure = FormValidationDemo.<Integer>error(
    "age", "required"
);

assertEquals(
    success,
    success.map(Function.identity())
);

assertEquals(
    failure,
    failure.map(Function.identity())
);
```

### 34.2. `map` Composition

```text
v.map(f).map(g)
    =
v.map(x -> g(f(x)))
```

Preconditions: functions are pure, total on the test domain, and never return null per contract. Do not extrapolate this law to callbacks sending HTTP requests or mutating shared variables and claim all effects match.

### 34.3. Applicative Identity

```text
ap(ok(identity), v) = v
```

In Java, give the function type explicitly:

```java
Function<Integer, Integer> identity =
    Function.identity();

var result = FormValidationDemo.ap(
    FormValidationDemo.ok(identity),
    FormValidationDemo.ok(5)
);

assertEquals(
    new FormValidationDemo.Success<>(5),
    result
);
```

### 34.4. Associativity of Three-Way Error Combination Preserves Content and Order

For error lists `e1`, `e2`, `e3`:

```text
(e1 ++ e2) ++ e3 = e1 ++ (e2 ++ e3)
```

This core property lets `map3` build on `map2`. Still, **swapping argument order** changes error order, because list concatenation is not commutative.

## 35. Property-Based Testing: Generating Cases to Catch Accumulation Bugs

Manual testing of the four `map2` cases is necessary. To raise confidence, generate varied inputs:

- Left error lists with 1, 2, 3 errors.
- Right error lists with 1, 2, 3 errors.
- Duplicate and distinct error codes.
- Two Success values of varying types.
- Mappers returning composite records.
- Validators returning Failure without throwing exceptions.
- Boundary inputs like `null`, blank, Unicode strings, and huge numbers.

### 35.1. Error List Length Property

Given `Failure(left)` and `Failure(right)`:

```text
size(errors(map2(left,right,f)))
    = size(left) + size(right)
```

With fixed order:

```text
errors(map2(left,right,f))
    = left ++ right
```

These oracles are **independent of how `fold` is used**. If an implementation only keeps the left side, this test catches it.

### 35.2. Shrinking

When a generator triggers a bug with 50 errors across many fields, a property-based framework can shrink it down to a minimal case such as:

```text
left  = Failure([a])
right = Failure([b])
observed = Failure([a])
expected = Failure([a,b])
```

A tiny counterexample pinpoints the exact issue: **Applicative turned into fail-fast**.

## 36. Do Not Turn Validation into a Chain of Side Effects

A hard-to-test design:

```java
static void validateAndWriteErrors(
    RegistrationForm raw,
    javax.servlet.http.HttpServletResponse response
) {
    // Validate fields and write straight to response.
}
```

This **illustrates a pattern to avoid**; `javax.servlet` is not part of standard Java 17. When validation writes straight to an HTTP response, it becomes coupled to the web framework and hard to test via pure input/output.

Instead:

```text
validate(raw) → Validation<Registration>
       │
       ▼
HTTP adapter:
   Success → orchestrate next step
   Failure → build error response with List<FormError>
```

Keeping `Validation` as a **value** lets the exact same validator serve REST APIs, CLI tools, batch imports, and unit tests.

## 37. Common Pitfalls

### Pitfall 1 — Using `andThen` for All Independent Fields

It stops at the first error and fails the goal of collecting multiple errors in one pass.

### Pitfall 2 — Returning `Optional.empty()` for All Errors

Loses field/code and cannot distinguish multiple failure causes.

### Pitfall 3 — Catching Every Exception as a `FormError`

Can mask programmer bugs and infrastructure failures; only translate expected input errors.

### Pitfall 4 — Allowing `Failure([])` as a Public State

The UI can receive "unsuccessful, yet zero errors." Enforce a clear invariant.

### Pitfall 5 — Switching `List` to `Set` Without Considering Order

Drops duplicate errors or breaks defined display order.

### Pitfall 6 — Checking Password Confirmation Before Both Values Are Valid

Can emit cascading `does_not_match` errors when one field is merely missing.

### Pitfall 7 — Omitting Mismatch When Email Fails While Claiming "All Errors"

That is a specific limitation of the whole-form two-stage pattern. If UX needs mismatch alongside email errors, refine the dependency graph per section 28.

### Pitfall 8 — Mistaking Minimal Email Regex for Verified Ownership

Valid syntax does not prove an inbox exists or belongs to the user. Email confirmation is a separate business step.

### Pitfall 9 — Using `strip` to Alter Passwords

Never silently transform a user's password into a different string. Define an explicit whitespace policy.

### Pitfall 10 — Logging `Registration` Containing the Password

Record `toString()` can print plaintext secrets. Log safe error codes and metadata, never secrets.

### Pitfall 11 — Putting a DB Query Inside `checkEmail`

Couples validation to I/O, timeouts, and races. Move uniqueness checks to the shell while keeping DB unique constraints.

### Pitfall 12 — Testing Only the Two-Success Case

Misses the biggest Applicative bug: **dropping errors when both sides fail**.

### Pitfall 13 — Using a Mutable Accumulator Shared Across Requests

Can leak one user's errors to another and cause data races. Use local Lists per validation pass and return immutable snapshots.

### Pitfall 14 — Assuming Applicative Automatically Runs Checks Lazily or in Parallel

Java evaluates arguments eagerly; `map2` here combines already-evaluated values. There is no default scheduling or laziness.

### Pitfall 15 — Appending Hundreds of Errors into an Unbounded Response

Collecting everything has a cost. Large batches need explicit error-cap contracts.

## 38. Guided Hands-On Task: Build It from an Empty File

To practice without looking at section 13's solution, follow five stages:

### Stage A — Data Types

Define `FormError`, `Validation<T>`, `Success<T>`, and `Failure<T>`. Write tests proving empty Failures cannot be constructed and error lists cannot be mutated externally.

**Acceptance criteria:** creates `Success(5)` and `Failure([age.required])`; Failure holds an unmodifiable List.

### Stage B — Functor and Applicative

Implement `fold` and `map`, then `map2`. Pass all four test cases in section 21.

**Acceptance criteria:** `map2` returns Success when both succeed, and merges both error lists when both fail.

### Stage C — Independent Form Fields

Implement `checkName`, `checkEmail`, `checkAge`, `checkPassword`, `checkConfirmation`, `checkTerms`. Create `Personal`/`Security` and compose with `map3`/`map2`.

**Acceptance criteria:** the problem's invalid form returns the exact eight `FormError`s in order.

### Stage D — Dependent Checks

Implement `andThen` and verify matching passwords. Test matching, mismatched, and missing-field cases.

**Acceptance criteria:** no `Registration` is built when confirmation differs from password; no mismatch error is emitted on blank confirmation.

### Stage E — Application Layer

Write a mock adapter:

```text
RegistrationForm → validate → Success / Failure
```

On Success, print a success message **without the password**. On Failure, print field/code pairs. Perform no DB calls or emails inside validators.

**Acceptance criteria:** the same validation function works in both tests and the adapter with zero framework coupling.

## 39. Extension Exercises

### Exercise 1 — Add Phone Number Validation

Add a `phone` field with illustrative rules: 10 ASCII digits, optional (`null`/blank permitted). Choose `Optional<String>` for an absent optional field, while returning Failure when non-blank content has invalid format. Combine with other fields via `map2`.

### Exercise 2 — Account-Type-Dependent Age Limits

Add `accountType` with `PERSONAL` and `BUSINESS`. If minimum age depends on `accountType`, design the dependency graph so invalid age is not reported when `accountType` itself is invalid.

### Exercise 3 — Report Mismatch Alongside Email Errors

Implement section 28's design. Test an invalid email with mismatched confirmation and valid password. Both errors must appear together.

### Exercise 4 — Multiple Errors from One Name

Design `checkName` to return both `too_short` and `invalid_characters` simultaneously if both apply. Ensure a blank name still yields only `required`.

### Exercise 5 — `map4` or `map5`

Build a higher-arity combinator out of `map2` and temporary records. Show why error order remains stable.

### Exercise 6 — Law Testing

Write tests for `map(identity)` on Success/Failure, `map` composition, `ap` identity, and error-concatenation associativity. State preconditions on pure/non-null callbacks.

### Exercise 7 — Shipping Address List

Use `traverse` to validate `List<RawAddress>`. If row 0 lacks city and row 3 lacks postalCode, return `items[0].city` and `items[3].postalCode`.

### Exercise 8 — 20-Error Cap Policy

Design `AccumulateUpTo(20)` and compare with `AccumulateAll`. Specify the stop condition and when to attach `truncated=true` so the UI does not mistake the capped list for complete.

### Exercise 9 — Structured JSON Response

Convert `Failure<FormError>` into a payload containing `errors`, `field`, and `code`. Omit raw passwords from the response. Choose an HTTP status code fitting your mock API contract.

### Exercise 10 — Property-Based Test

Generate two Failures holding arbitrary non-empty error lists. Assert `map2`'s output error count equals the sum of both sizes and preserves concatenation order.

### Exercise 11 — Compare Fail-Fast and Accumulate-All

Write two validators for the same form: one using nested `andThen`, one using `map2`. Feed an input with multiple errors. Compare UI behavior and CPU cost.

### Exercise 12 — Reading from CSV

Each CSV row is a `RegistrationForm`. Use `traverse` to gather errors with line numbers. Distinguish transport-layer CSV parsing errors from domain-layer business validation errors.

### Exercise 13 — Do Not Mutate Input Data

Use an input object containing strings and a mutable List; snapshot before validation. Verify the validator mutates neither the input nor the List. Explain shallow vs. deep copying.

### Exercise 14 — Email Uniqueness

Design a service orchestrating pure `validate` followed by a DB uniqueness lookup. Test that a DB timeout is not turned into `email.invalid_format` or "email already exists."

### Exercise 15 — Security Audit

Audit all places a password might leak via `toString`, logs, exceptions, debug output, and responses. Propose ways to keep plaintext passwords out of unnecessary channels.

### Exercise 16 — Safe Refactoring

Replace `checkPassword`'s loop/conditionals with another internal combinator while preserving exact errors and ordering. Use tests with short, missing-uppercase, and missing-digit inputs to prove identical behavior.

## 40. Self-Assessment Questions

1. Why can a six-field form produce eight errors?
2. What information does `Optional.empty()` lack compared to `Failure(List<FormError>)`?
3. In this lesson, what does Success hold and what does Failure hold?
4. Why is Failure forbidden from holding an empty error list?
5. How does `List.copyOf` protect list structure?
6. Why can `FormError` records be compared with `equals` in tests?
7. Which branch of `Validation` does `map` transform?
8. Does `map` on Failure invoke the callback?
9. How does `andThen` differ from `map2`?
10. Why is an `andThen` chain normally fail-fast?
11. What are the four input combinations of `map2`?
12. When both sides fail, what must `map2` return?
13. Why must error concatenation be associative?
14. Is error List concatenation commutative?
15. Where does the error order in `map3` come from?
16. What type does `ap` accept on its function side?
17. Does `map2` automatically execute two validators in parallel?
18. How does Java evaluate argument expressions before calling `map2`?
19. Why shouldn't expected validators throw exceptions for invalid input?
20. When should an exception not become a `FormError`?
21. Why should an empty password report only `required` under this lesson's policy?
22. Why can password `"abc"` produce three errors?
23. Why shouldn't you `strip` a password?
24. What error code does `checkAge("17")` return?
25. What error code does `checkAge("999999999999999")` return?
26. Why is the illustrative email regex insufficient for full production email validation?
27. When should confirmation mismatch run in the reference solution?
28. Why might a form with an invalid email not report mismatch even if passwords differ?
29. How does an alternative dependency graph report mismatch alongside email errors?
30. Why shouldn't DB uniqueness checks be mixed into pure validators?
31. What does a DB unique constraint protect that a pre-check cannot guarantee?
32. What should `traverse(List.of())` return under the general law?
33. What information does a path like `items[3].quantity` give the UI?
34. Why can concatenating Lists by copying at every step take quadratic cost?
35. What resource costs can accumulate-all incur on huge batches?
36. Why must the demo avoid logging `Registration.toString()`?
37. What is a key property test on error count when combining two Failures?
38. Why shouldn't errors be kept in a `HashSet` when the UI requires deterministic order?
39. When should a dependent check stop instead of adding cascading error codes?
40. How do Applicative and Monad complement each other within the same program?

## 41. Review Checklist Before Marking a Form Validator Complete

| Question | Passing Criterion |
| --- | --- |
| Is the contract clear? | Rules, error codes, null/blank handling, boundaries |
| Are independent and dependent errors separated? | Intentional dependency graph |
| Are errors accumulated across fields? | `map2`/`map3` return all independent errors |
| Are errors accumulated within one field where helpful? | Password reports multiple codes |
| Are cascading errors prevented? | No mismatch when confirmation is blank |
| Are errors structured? | Field + code, no echoed secrets |
| Are invariants publicly enforced? | Non-empty Failure, copied List |
| Are all four `map2` branches tested? | Success/Failure × Success/Failure |
| Is a multi-error form tested? | All eight errors in order |
| Is a valid form tested? | Normalized `Registration` output |
| Are boundaries tested? | 17/18/120/121, null, empty |
| Are functions kept pure? | No I/O or input mutation in validators |
| Are DB/infrastructure errors separated? | Never disguised as input errors |
| Are performance risks addressed? | Explicit error cap policy for large batches |
| Are passwords protected? | Never logged or serialized in plaintext outside needed boundaries |

## 42. Summary: Using Applicative to Gather Maximum Meaningful Feedback

A form should not force users to fix one error at a time when **multiple independent checks already have enough data to run**. With `Validation<T>`, check outcomes become `Success` or `Failure(List<FormError>)`; `map2`/`map3` combine successful values and **accumulate errors from both sides**.

A concise mental model:

```text
Independent fields
       │
       ▼
Applicative map2 / map3
       │
       ├── Failure(errors from every branch)
       │
       └── Success(values)
                  │
                  ▼
          Dependent andThen
                  │
                  ├── Failure(relation error)
                  └── Success(valid model)
```

In Functional Programming, the benefit is not merely shorter code. **Turning errors into data**, **separating pure checks from I/O**, **composing according to dependency structure**, and **keeping results immutable** make programs easier to test, extend, and reason about without hiding failures.

**Key takeaway:** Choose `map2`/Applicative when checks **can be decided independently** and you want to collect multiple errors; choose `andThen`/Monad when the next step **makes sense only after a valid prior value exists**. Do not aim to use the most combinators—aim to **return the most useful errors to the user in a single pass**.
