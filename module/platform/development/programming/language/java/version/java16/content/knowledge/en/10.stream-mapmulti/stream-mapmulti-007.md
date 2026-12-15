# Extracting the Mapper into a Method Reference with a Clear Signature

The mapper of `Stream.mapMulti` is responsible for taking a source element and emitting zero, one, or many values downstream using a `Consumer`. When emission logic is short, an inline lambda is usually easy to read. When the logic is longer, reused, or belongs to the source data type, you can extract it into a separate method and pass a method reference to `mapMulti`.

The key is that the referenced method's signature must be compatible with the `BiConsumer` functional interface required by `mapMulti`. For a source Stream of type `T` and a resulting Stream of type `R`, the most recognizable signature form is:

```java
void emitResults(T source, Consumer<R> downstream)
```

The method receives the source element first, the emitting Consumer second, and calls `accept` for each value to send downstream.

## 1. Reviewing the Mapper Signature of mapMulti

The generic method on `Stream<T>` has the signature:

```java
<R> Stream<R> mapMulti(
    BiConsumer<? super T, ? super Consumer<R>> mapper
)
```

The mapper is a `BiConsumer`, so it takes two arguments and returns no result directly:

1. The first argument is the source element of type `T`.
2. The second argument is the Consumer used to emit result elements of type `R`.

A corresponding lambda looks like this (illustrative snippet inside a pipeline):

```java
source.<String>mapMulti((element, emit) -> {
    emit.accept(element.toString());
});
```

You can move the lambda body into a method with the same two parameters, then replace the lambda with a method reference. This preserves the pipeline's behavior; only the location of the mapper logic changes.

## 2. Extracting the Mapper into a Static Method

For example, each order has multiple line items and we want to emit the SKUs of items with positive quantities. This logic can be placed in a static method:

```java
import java.util.List;
import java.util.function.Consumer;

record LineItem(String sku, int quantity) {}
record Order(List<LineItem> items) {}

class OrderMapper {
    static void emitAvailableSkus(
        Order order,
        Consumer<String> emit
    ) {
        for (LineItem item : order.items()) {
            if (item.quantity() > 0) {
                emit.accept(item.sku());
            }
        }
    }

    static List<String> collectSkus(List<Order> orders) {
        return orders.stream()
            .<String>mapMulti(OrderMapper::emitAvailableSkus)
            .toList();
    }
}
```

The method reference:

```java
OrderMapper::emitAvailableSkus
```

is used as the mapper for `mapMulti`. The method signature `emitAvailableSkus(Order, Consumer<String>)` is compatible with a mapper receiving an `Order` and a Consumer emitting `String`.

For each order, the Stream calls this method once. The method iterates through the line items and calls `emit.accept` for each valid SKU. Orders without valid line items emit no output elements.

## 3. Method Signature Must Match Parameter Order

Parameter order matters. `mapMulti` passes the source element first and the Consumer second. Therefore, the helper method should also accept its parameters in that order:

```java
import java.util.List;
import java.util.function.Consumer;

record Product(String name) {}

class ProductMapper {
    static void emitLabels(
        Product product,
        Consumer<String> emit
    ) {
        emit.accept(product.name());
        emit.accept("product=" + product.name());
    }

    static List<String> labels(List<Product> products) {
        return products.stream()
            .<String>mapMulti(ProductMapper::emitLabels)
            .toList();
    }
}
```

A method that takes only a Consumer without the source element cannot directly replace the mapper in this static reference form. Likewise, a method taking the Consumer first and the source element second does not match the parameter order of the functional descriptor.

Check three points when creating a helper method:

- The first parameter accepts the source element type.
- The second parameter accepts a Consumer compatible with the output element type.
- The method emits results by calling `accept`.

## 4. Using an Unbound Instance Method Reference

If the emission logic belongs to the source object itself, you can define the method on that element's type. Then a method reference of the form `TypeName::instanceMethod` can be used directly.

For example, each article knows how to emit its own valid tags:

```java
import java.util.List;
import java.util.function.Consumer;

record Article(String title, List<String> tags) {
    void emitTags(Consumer<String> emit) {
        for (String tag : tags) {
            if (tag != null && !tag.isBlank()) {
                emit.accept(tag.trim());
            }
        }
    }
}

class ArticleSearch {
    static List<String> allTags(List<Article> articles) {
        return articles.stream()
            .<String>mapMulti(Article::emitTags)
            .toList();
    }
}
```

Here, `Article::emitTags` is an unbound instance method reference. The first argument passed by the Stream becomes the receiver of the method call; the second argument is passed into the `emit` parameter.

The mapping works as follows:

| What the mapper expects | Method on Article |
|---|---|
| `Article article` | Receiver of `article.emitTags(...)` |
| `Consumer<String> emit` | Parameter of `emitTags` |

This style fits well when emitting child values is a natural responsibility of the source object. If the emission rule belongs to a separate processor class, a static helper or mapper object may express responsibility more clearly.

## 5. Using a Bound Instance Method Reference

Another option is to place the logic in a separate handler object and pass a method reference bound to that instance using `this::methodName` or `mapper::methodName`.

For example, an alert policy decides which messages to emit for each measurement:

```java
import java.util.List;
import java.util.function.Consumer;

record Measurement(String sensorId, double temperature) {}

class AlertPolicy {
    void emitAlerts(
        Measurement measurement,
        Consumer<String> emit
    ) {
        if (measurement.temperature() >= 80.0) {
            emit.accept(
                measurement.sensorId() + ": high temperature"
            );
        }

        if (measurement.temperature() <= 0.0) {
            emit.accept(
                measurement.sensorId() + ": low temperature"
            );
        }
    }

    List<String> collectAlerts(List<Measurement> measurements) {
        return measurements.stream()
            .<String>mapMulti(this::emitAlerts)
            .toList();
    }
}
```

`this::emitAlerts` retains the current `AlertPolicy` object as the receiver. Each time the mapper is invoked, the Stream passes a `Measurement` and the Consumer into that method.

A bound method reference is useful when the helper needs to use configuration or immutable state from a handler object. If the object holds mutable state, keep in mind that the Stream might run in parallel and invoke the mapper concurrently on multiple source elements.

## 6. Comparing the Three Method Reference Forms

The same mapper signature can be connected in different ways:

| Syntax | Meaning |
|---|---|
| `OrderMapper::emitAvailableSkus` | Static method reference; both parameters are passed directly |
| `Article::emitTags` | Unbound instance method; the source element acts as the receiver |
| `this::emitAlerts` | Bound instance method; the current object acts as the receiver |

All three can fit the mapper slot if the effective signature is compatible with `BiConsumer<T, Consumer<R>>`.

Choose where to place the logic based on its responsibility:

- Use a static method when the rule needs no instance state.
- Use an unbound instance method when the source object itself is responsible for emitting its data.
- Use a bound instance method when a handler object holds policy or configuration needed to emit results.

## 7. When Should You Keep an Inline Lambda?

You do not need to extract every mapper into a separate method. For short, one-off, easy-to-understand logic, an inline lambda usually lets the reader grasp the entire pipeline in one place:

```java
import java.util.List;

record User(String name, boolean active) {}

List<User> users = List.of(
    new User("An", true),
    new User("Binh", false),
    new User("Chi", true)
);

List<String> names = users.stream()
    .<String>mapMulti((user, emit) -> {
        if (user.active()) {
            emit.accept(user.name());
        }
    })
    .toList();
```

Consider a method reference when:

- The mapper has many lines of processing or multiple branches.
- The same emission rule is used across multiple pipelines.
- The emission logic has a distinct domain name.
- You want to test or read the emission rule separately.
- The types of the source parameter and Consumer should be shown explicitly through a method signature.

If extracting a method forces readers to jump across multiple layers without improving comprehension, a short lambda may be the better choice.

## 8. Combining Method References with a Type Witness

When the output type needs to be stated explicitly, you can place a type witness right before `mapMulti` even when the mapper is passed as a method reference:

Continuing with the `Order` and `OrderMapper` types declared in section 2:

```java
List<Order> orders = List.of(
    new Order(List.of(new LineItem("BOOK-01", 2))),
    new Order(List.of(new LineItem("PEN-02", 0)))
);

List<String> skus = orders.stream()
    .<String>mapMulti(OrderMapper::emitAvailableSkus)
    .toList();
```

Here, `<String>` determines the element type of the resulting Stream. It also makes the target signature of the method reference clearer: the referenced method must be compatible with a mapper receiving `Order` and `Consumer<String>`.

A type witness is not always needed. If the result type is clearly inferred from the method signature and context, you can omit it. Use an explicit type specification when the compiler needs extra information or when you want the type contract to be easier to read.

## 9. Choosing a Common Result Type When Emitting Multiple Subtypes

When a helper emits values of multiple subtypes, declare the Consumer with an appropriate common type. For instance, both `String` and `StringBuilder` can be emitted through `Consumer<CharSequence>`:

```java
import java.util.List;
import java.util.function.Consumer;

record Article(String title) {}

class ArticleMapper {
    static void emitArticleTitles(
        Article article,
        Consumer<CharSequence> emit
    ) {
        emit.accept(article.title());
        emit.accept(new StringBuilder(article.title()));
    }

    static List<CharSequence> allTitles(List<Article> articles) {
        return articles.stream()
            .<CharSequence>mapMulti(ArticleMapper::emitArticleTitles)
            .toList();
    }
}
```

`<CharSequence>` determines the element type of the resulting Stream. When using generic or overloaded helpers, consider specifying a type witness to fix `R`. If there are multiple methods with the same name, overload signatures must be clearly distinguishable. Dedicated helper names per rule usually avoid ambiguity better than relying on complex inference.

## 10. Common Mistakes

**Wrong parameter order.** The mapper receives the source element first and the Consumer second. Declare helper methods in this exact order.

**Returning a Stream instead of emitting via Consumer.** The mapper of `mapMulti` is a `BiConsumer`. A helper used as a mapper should emit values through `accept`, without creating and returning a nested Stream.

**Misusing Consumer's own method reference.** `Consumer::accept` references a method taking one value on an existing Consumer. It does not automatically become a mapper taking a source element and a downstream Consumer. Reference a helper method with the two corresponding parameters.

**Output type mismatch.** If the resulting Stream is `Stream<String>`, the helper's Consumer parameter must accept a Consumer compatible with `String`, and emitted values must be compatible with that type.

**Ambiguous overloads.** Multiple helpers with the same name but different parameter types can make method reference resolution difficult. Use distinct names or explicitly specify the result type when needed.

**Using a bound reference with unsafe mutable state.** If a parallel Stream invokes the mapper concurrently, the instance captured by `this::method` may be shared across multiple invocations. Avoid mutating shared state inside the helper or ensure access is designed safely.

## 11. Key Takeaways

- The `mapMulti` mapper is compatible with `BiConsumer<T, Consumer<R>>`.
- The most readable helper signature is usually `void method(T source, Consumer<R> emit)`.
- A static method reference uses the form `ClassName::method`.
- An unbound instance method reference can use the source element as the receiver, such as `Article::emitTags`.
- A bound instance method reference retains a specific receiver, such as `this::emitAlerts`.
- A type witness `.<String>mapMulti(...)` can be combined with a method reference to clarify the result type.
- Extract the mapper only when the method name, reusability, or complexity makes the code easier to understand.

When a helper's signature matches the `mapMulti` mapper, method references make pipelines cleaner and place emission rules into a clearly named, readable, and reusable method.
