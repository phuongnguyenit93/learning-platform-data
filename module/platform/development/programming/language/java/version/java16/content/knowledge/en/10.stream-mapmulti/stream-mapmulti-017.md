# Consumer Lifecycle Limits and Prohibition Against Retaining for Asynchronous Emission

In `Stream.mapMulti`, the mapper receives a source element and a `Consumer` to emit zero, one, or many output elements. This Consumer is valid only for the duration of the current mapper execution. The mapper must call `accept` synchronously before returning; it must not retain the Consumer to call later, pass it to another thread, or register it as an asynchronous callback.

This rule also applies to the primitive variants: `mapMultiToInt` uses `IntConsumer`, `mapMultiToLong` uses `LongConsumer`, and `mapMultiToDouble` uses `DoubleConsumer`; primitive Streams have specialized mappers such as `IntMapMultiConsumer`, `LongMapMultiConsumer`, and `DoubleMapMultiConsumer`. The Consumer is a data-emitting channel belonging to the current mapper invocation, not a reusable publisher or callback.

## 1. The Downstream Consumer Belongs to a Single Mapper Invocation

The general signature of `Stream<T>.mapMulti`:

```java
<R> Stream<R> mapMulti(
    BiConsumer<? super T, ? super Consumer<R>> mapper
)
```

For each source element, the Stream calls the mapper and passes:

1. The current source element of type `T`.
2. The downstream Consumer accepting output elements of type `R`.

The mapper can call `accept` zero times, once, or multiple times. Those calls must happen within that very mapper execution:

```java
List<String> labels = products.stream()
    .<String>mapMulti((product, emit) -> {
        emit.accept(product.name());
        emit.accept("sku=" + product.sku());
    })
    .toList();
```

When the mapper processes a product, it emits the name and SKU label immediately inside the callback. After the lambda returns, the Stream can continue processing the pipeline, finish part of the work, or move on to another source element. The received Consumer is no longer permitted to be used.

Think of the Consumer as a temporary callback parameter. It is provided by the Stream so the mapper can send results into the next part of the pipeline while the mapper is running.

## 2. Why Must You Not Retain the Consumer After the Mapper Finishes?

The Stream API specifies that the Consumer is valid only during the execution of the mapper. If the mapper retains the Consumer and calls it after the mapper has returned, the behavior is undefined.

This means the program cannot rely on any particular outcome. A small test might happen to run by chance, but the program no longer obeys the API contract and may break when changing JDKs, changing pipeline implementations, or switching to a parallel Stream.

Do not store the Consumer in:

- An object field or static variable.
- A collection, queue, or cache for later emission.
- An object returned from the mapper.
- A `CompletableFuture`, callback, listener, or continuation running later.
- A task submitted via an `Executor`, thread, or scheduler.
- A task saved to run after the terminal operation finishes.

Do not call the Consumer after the callback finishes, even if the reference variable still exists and the program compiles.

## 3. Correct Approach: Emit Results Synchronously Inside the Mapper

For example, a document has multiple words. The mapper iterates over the word list and emits each valid word before returning:

```java
import java.util.List;

record Document(String title, List<String> words) {}

List<Document> documents = List.of(
    new Document("Java", List.of("record", "stream", "mapMulti")),
    new Document("JVM", List.of("memory", "thread"))
);

List<String> allWords = documents.stream()
    .<String>mapMulti((document, emit) -> {
        for (String word : document.words()) {
            if (!word.isBlank()) {
                emit.accept(word);
            }
        }
    })
    .toList();
```

The loop runs synchronously inside the mapper. Each word is emitted as soon as it is visited. Once the lambda finishes, no calls are deferred to emit later.

This is the proper usage: the mapper generates results and sends them into the Consumer within the same invocation.

## 4. Extracting a Helper Method Is Still Valid If the Helper Uses the Consumer Synchronously

You can extract data-emitting logic into a separate method to keep the mapper concise. The condition is that the helper must use the Consumer immediately during the call and must not store it for later use.

```java
import java.util.List;
import java.util.function.Consumer;

record Document(String title, List<String> words) {}

class DocumentMapper {
    static void emitWords(
        Document document,
        Consumer<String> downstream
    ) {
        for (String word : document.words()) {
            if (!word.isBlank()) {
                downstream.accept(word);
            }
        }
    }

    static List<String> collectWords(List<Document> documents) {
        return documents.stream()
            .<String>mapMulti(DocumentMapper::emitWords)
            .toList();
    }
}
```

`DocumentMapper.emitWords` uses the Consumer only while the method is executing. When the helper returns, the mapper also finishes and the Consumer is not retained.

Passing the Consumer through one or more synchronous helper methods is not a problem in itself. What must be avoided is letting the Consumer escape the mapper's execution scope, such as assigning it to a field, putting it in a queue, or passing it to a callback that runs later.

## 5. Wrong Approach: Saving the Consumer in a Collection to Emit Later

The code below may compile, yet it violates `mapMulti`'s contract:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

record Document(String title) {}

List<Document> documents = List.of(
    new Document("Java"),
    new Document("JVM")
);

List<Consumer<String>> savedConsumers = new ArrayList<>();

documents.stream()
    .<String>mapMulti((document, emit) -> {
        savedConsumers.add(emit);
    })
    .toList();

// Invalid: the Consumers were retained after the mapper finished.
savedConsumers.forEach(emit -> emit.accept("late value"));
```

`savedConsumers` retains the Consumers after the mapper returns. The `accept` calls at the end happen outside the validity window of those Consumers, so the behavior is undefined.

This issue cannot be fixed by keeping the collection alive longer, synchronizing it, or ensuring the terminal operation has finished. The Consumer is still no longer valid after the mapper invocation.

## 6. Wrong Approach: Sending the Consumer to an Executor

Do not pass the Consumer into a background task:

Continuing with `Document` and the `documents` list declared in section 5. The Executor in the example is taken from the common pool:

```java
import java.util.concurrent.Executor;
import java.util.concurrent.ForkJoinPool;

Executor executor = ForkJoinPool.commonPool();

documents.stream()
    .<String>mapMulti((document, emit) -> {
        executor.execute(() -> {
            emit.accept(document.title());
        });
    })
    .toList();
```

The task scheduled by the Executor can run after the lambda has already returned. At that point, it calls the Consumer outside its valid lifetime.

Even if the task usually runs very fast and appears to finish before the mapper returns, this approach still relies on another thread's scheduling and does not guarantee the Consumer is called properly within the mapper's scope. Also, do not call the same Consumer concurrently from multiple threads.

`mapMulti` does not turn a synchronous callback into an asynchronous data-emission mechanism. Calls to `accept` must stay within the mapper invocation; an Executor cannot extend the Consumer's lifecycle.

## 7. Wrong Approach: Capturing the Consumer in a CompletableFuture or Callback

Continuations of `CompletableFuture` can execute after the mapper finishes. Therefore, do not capture the Consumer inside them:

The example also uses `documents` from section 5:

```java
import java.util.concurrent.CompletableFuture;

documents.stream()
    .<String>mapMulti((document, emit) -> {
        CompletableFuture
            .supplyAsync(document::title)
            .thenAccept(emit);
    })
    .toList();
```

`thenAccept(emit)` stores the Consumer as a completion action. When the future completes, the callback may be invoked after the mapper has already returned. This uses the Consumer outside its valid lifetime.

The same rule applies to:

- `thenApply` or `thenAccept`.
- `whenComplete` and `handle`.
- Listeners registered on an event source.
- Timer or scheduler callbacks.
- Reactive subscriptions and I/O library callbacks.

Do not pass `mapMulti`'s downstream Consumer to any mechanism that may invoke it after the current callback.

## 8. If Asynchronous Processing Is Needed, Complete Tasks First and Emit Results Afterward

When work must be performed asynchronously, let each task return its own data. Then combine the results using `CompletableFuture`. The `mapMulti` Consumer does not participate in background tasks.

For example, each document is asynchronously tokenized into a list of words. Once the futures complete, the results are flattened into a list:

```java
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.stream.Stream;

record Document(String title, String text) {}

class AsyncTokenizer {
    static List<String> tokenize(Document document) {
        return Stream.of(document.text().split("\\s+"))
            .filter(token -> !token.isBlank())
            .toList();
    }

    static CompletableFuture<List<String>> tokenizeAll(
        List<Document> documents,
        Executor executor
    ) {
        List<CompletableFuture<List<String>>> tasks = documents.stream()
            .map(document -> CompletableFuture.supplyAsync(
                () -> tokenize(document),
                executor
            ))
            .toList();

        CompletableFuture<?>[] taskArray =
            tasks.toArray(new CompletableFuture<?>[0]);
        CompletableFuture<Void> allTasks = CompletableFuture.allOf(taskArray);

        return allTasks.thenApply(ignored ->
            tasks.stream()
                .flatMap(task -> task.join().stream())
                .toList()
        );
    }
}
```

Each future owns its own `List<String>` result. `allOf` waits for the tasks to finish; then the pipeline gathers the completed results and flattens them.

No downstream Consumer is retained. If `mapMulti` is needed in a later step, call it on the list of ready results and emit synchronously inside the mapper:

Continuing with the `Document` record and `AsyncTokenizer` class declared above. Initialize the source and Executor, wait for the asynchronous results, and only then use the Stream:

```java
import java.util.List;
import java.util.concurrent.Executor;
import java.util.concurrent.ForkJoinPool;

List<Document> documents = List.of(
    new Document("Java", "stream record mapper"),
    new Document("JVM", "thread memory")
);
Executor executor = ForkJoinPool.commonPool();

List<String> completedWords = AsyncTokenizer.tokenizeAll(documents, executor).join();

List<String> uniqueWords = completedWords.stream()
    .<String>mapMulti((word, emit) -> {
        if (!word.isBlank()) {
            emit.accept(word.trim());
        }
    })
    .distinct()
    .toList();
```

In this example, `completedWords` is data already available after the asynchronous tasks finish. `mapMulti` only performs synchronous transformation on that data.

## 9. If You Only Need to Launch Asynchronous Work Per Element, Return Futures Instead of Retaining the Consumer

Another design is having the Stream produce futures. Each source element produces a future; the pipeline can later combine them:

```java
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.ForkJoinPool;

record Document(String title, List<String> words) {}

List<Document> documents = List.of(
    new Document("Java", List.of("stream", "record")),
    new Document("JVM", List.of("thread", "memory"))
);
Executor executor = ForkJoinPool.commonPool();

List<CompletableFuture<String>> titleTasks = documents.stream()
    .map(document -> CompletableFuture.supplyAsync(
        document::title,
        executor
    ))
    .toList();
```

Here, `map` returns a `CompletableFuture<String>` for each document. The future is the actual result of the transformation and has its own lifecycle; no `mapMulti` Consumer is retained.

When one element needs to spawn multiple tasks, you can create a list of futures for that element and flatten them with `flatMap`:

```java
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.ForkJoinPool;

record Document(String title, List<String> words) {}

List<Document> documents = List.of(
    new Document("Java", List.of("stream", "record")),
    new Document("JVM", List.of("thread", "memory"))
);
Executor executor = ForkJoinPool.commonPool();

List<CompletableFuture<String>> tasks = documents.stream()
    .flatMap(document -> document.words().stream()
        .map(word -> CompletableFuture.supplyAsync(
            word::toUpperCase,
            executor
        )))
    .toList();
```

This clearly expresses that the produced data consists of asynchronous tasks. Combine or await the futures in a separate step according to the application's requirements.

## 10. mapMulti and Parallel Streams Do Not Mean Asynchronous Emission

`parallelStream()` allows the Stream framework to process source elements in parallel. This is an execution mechanism managed by the Stream, not permission to retain the Consumer and call it after the mapper.

Valid example:

```java
import java.util.List;

List<Integer> expanded = List.of(1, 2, 3)
    .parallelStream()
    .<Integer>mapMulti((number, emit) -> {
        emit.accept(number);
        emit.accept(number * 10);
    })
    .toList();
```

Each mapper calls the Consumer synchronously within its own execution. The framework may run mappers for different source elements on different threads, but a mapper does not hand off its Consumer to a task that runs later.

With an encounter-ordered source, ordered result operations such as `toList()` preserve encounter order. Do not rely on the order in which threads start or finish to perform side effects.

Do not share a Consumer received from a mapper across multiple threads, and do not spawn background tasks that invoke that Consumer. If work needs to be parallelized, let each task return an independent result and combine them via Stream or CompletableFuture.

## 11. Short-Circuiting Can Cause the Pipeline to Stop Consuming Early

Terminal operations such as `findFirst()`, `findAny()`, `anyMatch()`, `allMatch()`, or `noneMatch()` can finish without consuming the entire source.

Example:

```java
import java.util.List;
import java.util.Optional;

List<List<String>> groups = List.of(
    List.of("alpha", "beta"),
    List.of("target", "delta"),
    List.of("omega")
);

Optional<String> found = groups.stream()
    .<String>mapMulti((group, emit) -> {
        for (String value : group) {
            emit.accept(value);
        }
    })
    .filter("target"::equals)
    .findFirst();
```

Once `target` is found, the pipeline can stop requesting further source elements. However, do not rely on `findFirst()` to break out of a loop inside the mapper mid-way: the mapper may finish emitting values for the current source element before downstream applies short-circuiting. The Stream does not pass a cancellation signal into the mapper's loop.

This further demonstrates that the Consumer is not an event channel to save and emit full results at another time. The Consumer only serves the current mapper invocation; the pipeline decides when to consume and when to stop.

Do not use side effects inside the mapper to guarantee every element is processed. If business requirements demand processing all elements, choose a terminal operation that consumes the entire source and keep side-effecting logic in an appropriate step.

## 12. Primitive Consumers Have the Same Lifecycle Limits

Primitive variants change the accepted and emitted data types, but they do not change lifecycle rules.

| Method | Mapper | Emitting Consumer |
|---|---|---|
| `Stream<T>.mapMulti` | `BiConsumer<? super T, ? super Consumer<R>>` | `Consumer<R>` |
| `Stream<T>.mapMultiToInt` | `BiConsumer<? super T, ? super IntConsumer>` | `IntConsumer` |
| `Stream<T>.mapMultiToLong` | `BiConsumer<? super T, ? super LongConsumer>` | `LongConsumer` |
| `Stream<T>.mapMultiToDouble` | `BiConsumer<? super T, ? super DoubleConsumer>` | `DoubleConsumer` |
| `IntStream.mapMulti` | `IntMapMultiConsumer` | `IntConsumer` |
| `LongStream.mapMulti` | `LongMapMultiConsumer` | `LongConsumer` |
| `DoubleStream.mapMulti` | `DoubleMapMultiConsumer` | `DoubleConsumer` |

Valid example with a primitive Consumer:

```java
import java.util.stream.IntStream;

int[] digits = IntStream.of(12, 305)
    .mapMulti((number, emit) -> {
        for (int value = number; value > 0; value /= 10) {
            emit.accept(value % 10);
        }
    })
    .toArray();
```

`emit` has type `IntConsumer`. Calls to `accept(int)` occur within the mapper's loop and complete before the mapper returns.

Do not store `IntConsumer`, `LongConsumer`, or `DoubleConsumer` to emit from asynchronous tasks. Using a primitive type does not extend the Consumer's lifecycle.

## 13. Do Not Confuse the Consumer with Storable Results

If you need to keep data for later use, store the produced data itself, not the Consumer provided by the Stream.

For example, results can be collected into a collection using a terminal operation:

Using `Document` and `documents` declared in section 3:

```java
List<String> tokens = documents.stream()
    .<String>mapMulti((document, emit) -> {
        for (String token : document.words()) {
            emit.accept(token);
        }
    })
    .toList();
```

After the terminal operation completes, `tokens` is an independent result list that can be stored, passed to another thread, or processed later according to the application's synchronization rules.

The difference:

- **Result data** such as `String`, `Integer`, or records are values owned by the application.
- **The downstream Consumer** is a temporary callback provided by the Stream to feed data into the pipeline.
- You can store result data after emission; do not keep the Consumer to emit data later.

If data needs to be sent to a queue or event bus, send the resulting values inside or after the terminal operation using the appropriate API, not the mapper's Consumer.

## 14. Design Guidelines for Mappers

A mapper with a well-controlled Consumer lifecycle typically has these characteristics:

- Emits results directly inside the mapper body.
- Does not assign the Consumer to a field or collection.
- Does not return the Consumer from a helper method.
- Helpers taking the Consumer only perform synchronous emission and return.
- Does not create threads, futures, or callbacks to call the Consumer later.
- Does not share the Consumer across multiple threads.
- Does not rely on the mapper being called exactly once to perform side effects.
- Does not rely on the pipeline consuming all elements when the terminal operation can short-circuit.

If data-emission logic needs long-lived state or an ongoing event stream, model that state or event stream with an API that has an appropriate lifecycle. `mapMulti` is only an intermediate operation within a finite Stream pipeline.

## 15. Common Mistakes

**Storing the Consumer in a field or collection.** The Consumer is no longer valid after the mapper returns. Store output data if you need to use it later.

**Calling accept inside an Executor.** The task may run after the mapper invocation or from another thread. Have the task return its own data and combine results afterward.

**Capturing the Consumer in a CompletableFuture.** The continuation may execute after the mapper ends. Do not pass the Consumer to futures, listeners, or callbacks.

**Thinking parallelStream allows asynchronous emission.** Parallel Streams are managed by the framework; the mapper must still call the Consumer within the current invocation.

**Passing the Consumer to a helper that retains it.** Synchronous helpers can use the Consumer; a helper must not store it or hand it off to a callback running later.

**Relying on findFirst or anyMatch to run every mapper.** Short-circuiting can stop the pipeline early. Do not use the mapper to guarantee side effects for the entire source.

**Confusing result data with the Consumer.** You can store collected lists of values; do not store the downstream callback supplied by the Stream.

**Assuming code that appears to work is valid.** Being able to invoke a Consumer through a saved reference does not prove it is still valid under the API contract.

## 16. Key Takeaways

- The Consumer passed to the mapper is valid only during the current mapper invocation.
- Call `accept` synchronously zero, one, or many times before the mapper returns.
- Do not store the Consumer in fields, collections, queues, or returned objects.
- Do not pass the Consumer to an Executor, thread, CompletableFuture, listener, or asynchronous callback.
- You can pass the Consumer to a helper method if the helper uses it synchronously and does not retain it.
- Parallel Streams do not change Consumer lifecycle rules.
- Short-circuiting operations can stop consuming the pipeline early; do not assume every mapper runs.
- If asynchronous work is needed, have tasks return data or separate futures and combine results; do not emit through a mapper's Consumer after the callback.
- The same rules apply to the generic `Consumer` and primitive Consumers such as `IntConsumer`, `LongConsumer`, and `DoubleConsumer`.

`mapMulti` is a way to emit zero, one, or many results inside a synchronous mapper. Keeping the Consumer within its proper callback scope ensures the pipeline obeys the Stream contract, avoids thread-scheduling dependencies, and avoids undefined behavior from late data emission.
