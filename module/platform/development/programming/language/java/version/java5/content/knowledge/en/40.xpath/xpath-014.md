# Thread-Safety Limitations of XPath Objects

## 1. Why Does XPath Need to Be Managed per Thread?

Java's XPath API allows compiling an expression and then evaluating it across multiple documents or context nodes. Because a compiled object can be reused, a common mistake is creating a static XPath or XPathExpression and sharing it across multiple threads.

JAXP XPath objects are not designed for arbitrary concurrent sharing. XPath and XPathExpression are specified as neither thread-safe nor reentrant. XPathFactory should also not be treated as a safely shared object. If multiple requests call evaluate() concurrently on a single instance, results and behavior may depend on the provider, resolver state, or access timing.

This lesson focuses on thread-safety boundaries when using XPath in Java:

- Distinguishing XPathFactory, XPath, and XPathExpression.
- Understanding how thread-safe differs from reentrant.
- Separating evaluator safety from DOM and NodeList safety.
- Choosing per-task or per-worker-thread instances.
- Using ThreadLocal properly in Java 5 and thread pools.
- Managing NamespaceContext, variable resolvers, and function resolvers.
- Avoiding shared mutable state, mis-scoped caches, and cross-request data leaks.
- Testing concurrency and measuring performance without sacrificing correctness.

javax.xml.xpath was introduced in Java 5 and remains present in modern Java. Examples use Java 5 syntax, without lambdas, var, or try-with-resources.

## 2. Three Classes of Objects to Distinguish

An XPath processing flow typically involves three main objects:

| Object | Role | Sharing Rule |
| --- | --- | --- |
| XPathFactory | Creates XPath objects according to provider | Not thread-safe by default; create separately per usage scope |
| XPath | Holds namespace configuration, variable resolver, function resolver, and compiles expressions | Not thread-safe, not reentrant |
| XPathExpression | Compiled expression, used to evaluate | Not thread-safe, not reentrant |

XPathFactory.newInstance() locates a provider via the JAXP mechanism and creates a factory. XPathFactory.newXPath() creates an XPath object. XPath.compile() creates a parsed XPathExpression.

Do not assume that a compiled expression is automatically immutable and safe for multiple threads to evaluate. Pre-compiling avoids repeated parsing, but it does not change the thread-safety contract of XPathExpression.

An easy rule to apply is that each thread or each task gets its own evaluator. An expression can be reused within the same thread provided there are no nested calls that re-enter that same expression.

## 3. What Does Thread-Safe Mean?

A thread-safe object can be accessed concurrently by multiple threads under the API's contract without callers needing their own synchronization to guarantee correctness.

If an object has mutable state and multiple threads read/write it together, unsynchronized access can lead to:

- Reading intermediate state.
- Overwriting another request's configuration.
- Input data from one thread affecting another thread's results.
- Bugs that only appear under high load or when execution order changes.

With XPath, state may reside in resolver configurations, namespace contexts, the provider, or the expression implementation. You should not rely on a few simple parallel tests to conclude an object is safe.

## 4. Reentrant Differs from Thread-Safe

Thread-safe concerns multiple threads. Reentrant concerns the same thread being able to invoke an object or routine again while a previous call has not yet completed.

A non-reentrant API can fail even with only a single thread if, during evaluation, it invokes a callback and that callback evaluates the same expression or reuses the same XPath.

Example of a risky scenario:

1. A thread calls expression.evaluate().
2. During evaluation, a resolver or function callback is invoked.
3. The callback invokes a method that uses that very same expression.
4. The second evaluation re-enters the object before the first has finished.

Do not use the same XPath or XPathExpression for nested calls. If a callback needs another XPath query, create an independent evaluator/expression for the nested call or design the callback so it does not call back into the same pipeline.

## 5. Do Not Create a Singleton XPathExpression Shared by All Requests

The following pattern is unsafe when multiple requests call it concurrently:

~~~java
public final class SharedXPath {
    private static XPathExpression OPEN_ORDERS;

    static {
        try {
            XPath xpath = XPathFactory.newInstance().newXPath();
            OPEN_ORDERS = xpath.compile(
                    "/orders/order[@status='OPEN']");
        } catch (XPathExpressionException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    public static NodeList find(Document document)
            throws XPathExpressionException {
        return (NodeList) OPEN_ORDERS.evaluate(
                document, XPathConstants.NODESET);
    }
}
~~~

OPEN_ORDERS is initialized once and shared across all threads. Even the static final keyword does not make the referenced object thread-safe; it only prevents reassigning the reference after initialization.

Even when an expression only reads XML, that does not mean the evaluator is allowed to evaluate concurrently. Keep the XPath string as an immutable configuration if you want to share it, and compile it into an expression within the thread or task scope.

## 6. Simplest Approach: Create a Separate Evaluator per Task

If query frequency is low or simplicity is prioritized, create the factory, XPath, and expression inside each processing invocation:

~~~java
public static NodeList findOpenOrders(Document document)
        throws XPathExpressionException {

    XPathFactory factory = XPathFactory.newInstance();
    XPath xpath = factory.newXPath();

    XPathExpression expression = xpath.compile(
            "/orders/order[@status='OPEN']");

    return (NodeList) expression.evaluate(
            document, XPathConstants.NODESET);
}
~~~

Each call has an independent object graph, so mutable evaluators are never shared across requests. This approach is easy to read and easy to test.

The cost is creating the provider/factory, XPath, and compiling the expression on each call. For infrequent queries or paths not on the hot path, this cost is usually acceptable. If optimization is needed, measure first and then switch to a separate evaluator per worker thread.

Note: the returned NodeList remains tied to the input DOM. Creating a separate evaluator does not automatically make Document, Node, or NodeList thread-safe.

## 7. Creating a Separate XPathExpression per Worker Thread

For fixed expressions used repeatedly, a separate expression can be created for each worker thread. ThreadLocal has existed since before Java 5 and can hold a separate context per thread.

The following pattern compiles the expression the first time on each thread, then reuses it within that same thread:

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import javax.xml.xpath.XPath;
import javax.xml.xpath.XPathConstants;
import javax.xml.xpath.XPathExpression;
import javax.xml.xpath.XPathExpressionException;
import javax.xml.xpath.XPathFactory;
import org.w3c.dom.Document;
import org.w3c.dom.NodeList;

public final class OpenOrderQuery {
    private static final ThreadLocal<XPathExpression> EXPRESSION =
            new ThreadLocal<XPathExpression>() {
        protected XPathExpression initialValue() {
            try {
                XPath xpath = XPathFactory.newInstance().newXPath();
                return xpath.compile(
                        "/orders/order[@status='OPEN']/@id");
            } catch (XPathExpressionException e) {
                throw new IllegalStateException(
                        "Cannot compile XPath", e);
            }
        }
    };

    public static List<String> findIds(Document document)
            throws XPathExpressionException {

        NodeList ids = (NodeList) EXPRESSION.get().evaluate(
                document, XPathConstants.NODESET);

        List<String> result = new ArrayList<String>();
        for (int i = 0; i < ids.getLength(); i++) {
            result.add(ids.item(i).getNodeValue());
        }

        return Collections.unmodifiableList(result);
    }

    public static void clearThreadContext() {
        EXPRESSION.remove();
    }
}
~~~

Each thread has an independent XPathExpression. Multiple threads can call findIds() concurrently without sharing the expression. Results are copied into a list of Strings so callers do not need to continue accessing the NodeList and original DOM.

ThreadLocal only solves separating instances per thread. It does not protect the Document passed in, nor does it protect other mutable objects referenced by resolvers or callbacks.

## 8. ThreadLocal Suits Fixed Configuration, Not Request Data

The example above fits because the expression only contains the fixed condition status='OPEN'. No user-specific values are stored in ThreadLocal.

Do not store request data such as user ID, tenant, token, varying locale, or dynamic filters in a reused ThreadLocal while forgetting to clear it. Thread pools reuse worker threads for other requests; data from a previous request can remain and leak into the next request.

If an expression depends on dynamic values, pass values through a resolver created separately for the task, or design a per-task context. Do not mutate a shared resolver while another thread is evaluating.

## 9. When to Call ThreadLocal.remove()?

ThreadLocal keeps values attached to the thread. In a thread pool, a worker can outlive a request. When the context holds data used only for a single request, call remove() in a finally block after completion:

remove() only clears the value attached to the thread calling the method. Cleanup code must run on the exact worker thread that created the context; calling remove() from a coordinator thread cannot clear another worker's value.

~~~java
try {
    processRequest();
} finally {
    OpenOrderQuery.clearThreadContext();
}
~~~

For fixed expressions, retaining the expression per worker thread is an intentional cache and may not need removal after each task. Even so, applications running in containers, servers with hot redeploy, or plugin class loaders need a clear cleanup lifecycle to avoid retaining class loaders and objects longer than expected.

Deliberately choose one of two strategies:

- Cache fixed expressions per worker thread for the worker's lifetime.
- Clear ThreadLocal after the task if the context holds per-request or short-lived state.

Do not use a single ThreadLocal for both immutable expressions and mutable user data.

## 10. XPath and DOM Are Two Separate Thread-Safety Issues

A common design mistake is creating a separate expression per thread while sharing the same DOM document that another thread is modifying.

DOM Document, Node, NodeList, and child nodes form a mutable object graph. The DOM API gives no general guarantee that all implementations support safe concurrent access. Some NodeLists are also live, meaning observed results can change as the DOM tree changes.

Principles:

- Do not simultaneously modify a DOM and evaluate XPath on the same tree from another thread.
- Do not assume concurrent reads on the same DOM are always safe across all providers.
- If each task processes its own document, parse or build a separate DOM for that task.
- If a DOM must be shared, treat the whole tree as a single shared state region and protect it with a unified synchronization mechanism.
- Do not hand NodeList/Node to another thread if that thread will continue accessing the DOM without a clear safety contract.

Separating evaluators does not replace designing DOM ownership and lifecycle.

## 11. Copying Results Before Handing Off to Another Thread

If query results need to be sent to another executor, convert nodes into independent data such as Strings, integers, BigDecimals, or immutable DTOs.

~~~java
NodeList nodes = (NodeList) expression.evaluate(
        document, XPathConstants.NODESET);

List<String> orderIds = new ArrayList<String>();

for (int i = 0; i < nodes.getLength(); i++) {
    Node node = nodes.item(i);
    orderIds.add(node.getNodeValue());
}

List<String> snapshot =
        Collections.unmodifiableList(orderIds);
~~~

Collections.unmodifiableList() prevents callers from modifying through the wrapper reference, but does not automatically make inner objects immutable. In the example, String is immutable, so the snapshot can be safely shared once properly published.

If returning a DTO, design the DTO to hold only immutable fields or defensive copies of mutable collections. Do not put Node, Element, NodeList, or Document into a DTO and treat the DTO as immutable.

## 12. NamespaceContext Also Needs Proper Management

XPath.setNamespaceContext() accepts an application-supplied object. JAXP does not automatically make your NamespaceContext implementation thread-safe.

A read-only NamespaceContext that is completely initialized and whose internal map is never modified afterward can be shared if the implementation is genuinely immutable. Conversely, if it reads from a mutable HashMap or changes prefixes per request, sharing across threads can create races.

Safe patterns:

- Build the prefix → namespace URI mapping before publishing.
- Do not modify the mapping after evaluation begins.
- Use a map that does not expose mutable references.
- If namespaces vary by task, create a separate NamespaceContext per task or thread.
- Do not swap the NamespaceContext of an XPath while another thread is using it.

In particular, XPath.setNamespaceContext() is a configuration operation on the XPath object. Do not interleave it with compile() or evaluate() on the same instance from different threads.

## 13. Variable Resolvers and Function Resolvers Can Carry State

XPathVariableResolver and XPathFunctionResolver are callbacks implemented by the application. They are invoked while XPath evaluates or resolves functions. If a callback holds shared mutable state, concurrency risks live inside the callback even when expressions are separated.

Example of a dangerous resolver:

~~~java
public class MutableStatusResolver
        implements XPathVariableResolver {

    private String currentStatus;

    public void setCurrentStatus(String value) {
        currentStatus = value;
    }

    public Object resolveVariable(QName name) {
        if ("status".equals(name.getLocalPart())) {
            return currentStatus;
        }
        return null;
    }
}
~~~

If one thread sets OPEN while another sets CLOSED, an expression can read the other thread's value. Synchronizing the setter or getter methods individually does not guarantee that the entire “set then evaluate” pair is an atomic operation.

A better solution is an immutable per-task resolver, or a separate resolver for each XPath context. If a resolver must be reused, state must be managed per thread and values must be ensured to be set before evaluate and unchanged during evaluate.

## 14. Passing Dynamic Variables Safely per Task

When XPath values change per request, create a resolver holding final values for that task's compile/evaluate pass. For example:

~~~java
final String wantedStatus = requestStatus;

XPath xpath = XPathFactory.newInstance().newXPath();
xpath.setXPathVariableResolver(new XPathVariableResolver() {
    public Object resolveVariable(QName name) {
        if ("wantedStatus".equals(name.getLocalPart())) {
            return wantedStatus;
        }
        return null;
    }
});

XPathExpression expression = xpath.compile(
        "/orders/order[@status=$wantedStatus]");

NodeList matches = (NodeList) expression.evaluate(
        document, XPathConstants.NODESET);
~~~

Each task has its own resolver and expression, so a request's value cannot overwrite another task's state. The value wantedStatus is final so Java 5's anonymous class callback can access it.

If caching expressions with variables is needed, the expression structure can be cached per thread while keeping the resolver non-mutable; supplying dynamic parameters to a resolver requires a per-task state design. Never change values in a shared resolver while an expression is being evaluated.

## 15. Do Not Share XPath via Mutable Static Fields or Swap Config Between Requests

You should not use a singleton XPath and sequentially set resolvers or namespace contexts for each request:

~~~java
private static final XPath XPATH =
        XPathFactory.newInstance().newXPath();

public static NodeList find(String status, Document document)
        throws XPathExpressionException {
    XPATH.setXPathVariableResolver(
            new RequestResolver(status));
    XPathExpression expression = XPATH.compile(
            "/orders/order[@status=$wantedStatus]");
    return (NodeList) expression.evaluate(
            document, XPathConstants.NODESET);
}
~~~

Two requests can interleave between setting the resolver, compiling, and evaluating. Beyond thread-safety issues, one request can mistakenly use another request's resolver.

Keep configuration stable throughout the lifecycle of an XPath context. If configuration varies per request, create a new context per request. If configuration is fixed, initialize a separate context for each worker thread.

## 16. Using synchronized Can Protect Shared Access at a Cost

If sharing an expression is unavoidable, the entire evaluate operation can be synchronized on the same lock:

~~~java
public final class SynchronizedQuery {
    private static final Object LOCK = new Object();
    private static XPathExpression expression;

    public static NodeList evaluate(Document document)
            throws XPathExpressionException {
        synchronized (LOCK) {
            return (NodeList) expression.evaluate(
                    document, XPathConstants.NODESET);
        }
    }
}
~~~

The example only illustrates the lock scope. `expression` must still be safely initialized before publication, and all accesses to it must obey the same lock. If resolvers or the DOM have shared mutable state, the synchronized region must protect those states as well.

Drawbacks:

- Threads must wait for one another, losing parallelism.
- A coarse lock can become a bottleneck.
- Callbacks can cause deadlocks if they acquire additional locks in inconsistent order.
- Synchronization does not automatically make the DOM or external data safe if code accesses them outside the lock.
- synchronized does not turn a non-reentrant API into a reentrant API; avoid callbacks re-invoking the same expression currently evaluating.

For parallel workloads, per-thread evaluators usually scale better and are less error-prone than a globally locked singleton.

## 17. Organizing Evaluators in ExecutorService

Java 5 provides ExecutorService, suitable for running multiple XPath tasks. Each task can create its own evaluator; or worker threads can keep fixed expressions via ThreadLocal.

~~~java
ExecutorService executor =
        Executors.newFixedThreadPool(4);

List<Future<List<String>>> futures =
        new ArrayList<Future<List<String>>>();

for (int i = 0; i < documents.size(); i++) {
    final Document document = documents.get(i);

    futures.add(executor.submit(new Callable<List<String>>() {
        public List<String> call() throws Exception {
            return OpenOrderQuery.findIds(document);
        }
    }));
}

for (int i = 0; i < futures.size(); i++) {
    List<String> ids = futures.get(i).get();
    System.out.println(ids);
}

executor.shutdown();
~~~

OpenOrderQuery in the example uses the ThreadLocal expression from the previous section. Each worker thread will have its own instance. The result is a copied list of Strings, not a NodeList tied to the DOM.

The example snippet assumes documents are prepared beforehand and each Document belongs exclusively to one task during evaluation. Do not pass the same DOM being mutated into multiple concurrent tasks.

In real applications, handle InterruptedException and ExecutionException, shut down the executor in a finally block or appropriate lifecycle hook, and prevent a task from holding resources indefinitely.

## 18. ThreadLocal in Thread Pools: Benefits and Risks

Thread pools reuse threads, so a ThreadLocal holding an expression can reduce compilation count. However, worker threads live long and can serve many different requests.

Things to manage:

- ThreadLocal should only hold stable shared configuration for the worker.
- Do not store tokens, users, tenants, or request data unless cleared after the task.
- When namespace/provider configuration changes, create a new context or clear the old cache.
- Call remove() at appropriate lifecycle boundaries.
- Do not create a new ThreadLocal per request and lose the reference without cleanup.
- Do not assume the next task always runs on the same worker thread.

If request data must be attached to ThreadLocal, set and clear it in try/finally. If only caching fixed expressions, document the lifecycle clearly and bound the number of expressions to avoid memory growth proportional to worker count.

## 19. Caching XPathExpression by String Can Cause Design Bugs

A static map like Map<String, XPathExpression> looks convenient because the same expression compiles only once. However, if multiple threads retrieve the same expression from the cache and evaluate concurrently, the cache becomes a source of unsafe object sharing.

Even with ConcurrentHashMap, only the map operations are safe; objects stored in the map do not automatically become thread-safe. Container safety does not propagate to values.

If caching is desired:

- Cache expression strings or immutable metadata in shared scope.
- Cache compiled expressions per thread, for example in a bounded ThreadLocal map.
- Or cache contexts per worker thread.
- Include namespace mappings and resolver configurations in the cache key if they affect semantics.
- Do not cache expressions whose resolvers bind mutable request data.

Do not create an unbounded global cache for user-submitted XPath; beyond thread-safety risks, it can also cause unbounded memory growth.

## 20. XPathFactory and Provider Configuration

XPathFactory is the object that creates evaluators. Do not use a single mutable factory instance as a singleton across multiple threads without provider guarantees. Creating the factory while initializing a per-thread/per-task context keeps ownership boundaries clear.

Providers can be selected via the JAXP mechanism. If an application deploys different providers across environments, verify the actual provider's behavior, XPath version support, and resolver configuration.

Do not treat the fact that XPathFactory.newInstance() returns the same provider class as proof that factory instances can be shared. Identical provider classes do not imply thread-safe object instances.

## 21. Thread Safety Does Not Replace XPath Security

Thread safety protects consistency during concurrent access. It does not prevent XPath injection, XXE, or overly broad queries.

You still need to:

- Use XPathVariableResolver for dynamic data; do not concatenate input strings into expressions.
- Restrict expressions defined by the application.
- Configure the XML parser against external entities according to runtime/provider.
- Do not let users query nodes outside their access permissions.
- Limit XML size, processing time, and query count.
- Do not write secrets or sensitive XML data into debug logs.

A separate evaluator per thread can still run a dangerous XPath or an insecurely configured parser. Both groups of issues must be controlled independently.

## 22. Testing Race Conditions and Cross-Request Data

Sequential tests usually do not expose evaluator-sharing bugs. Create concurrent load with clearly distinguishable inputs:

- Multiple threads using the same expression while each thread has a distinct Document and expected values.
- Two requests with different statuses to detect overwritten resolvers.
- XML with different namespaces or different context nodes.
- Repeated evaluations on the same worker thread.
- Stateful resolver/function callbacks to verify they are not shared.
- Thread pools reusing workers across many requests.
- Concurrent DOM modifications to verify ownership or locking rules.
- Exceptions occurring mid-task to verify ThreadLocal and resource cleanup.

A test can run thousands of iterations and verify that each result contains only IDs belonging to that task's own input. Do not just verify that no exception was thrown; race conditions often return type-valid results with wrong data.

## 23. Measuring Performance Properly

Three approaches are commonly compared:

| Strategy | Initialization Cost | Parallelism | Complexity |
| --- | --- | --- | --- |
| Create factory/XPath/expression per task | Higher | Good because evaluators are not shared | Low |
| ThreadLocal fixed expression | Compiled once per worker | Good if DOM is also separated | Medium |
| One shared expression with synchronized | Low at initialization | Evaluations are serialized | Medium, prone to bottleneck |

Benchmarks must use the same XML, same XPath, same provider, and same thread count. Measure compile, evaluate, DOM parse, and result-copy times together. Measuring only evaluate while omitting parse cost may yield conclusions that do not reflect the actual bottleneck.

Do not optimize by removing thread-safety boundaries. If compilation is a small cost compared to XML parsing or data processing, per-task evaluators may be the most reasonable choice.

## 24. Common Mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Using a static XPathExpression for all threads | Concurrent evaluation on a non-thread-safe object | Separate instances per thread/task |
| Thinking static final makes an object thread-safe | Fixes only the reference, not internal state | Manage lifecycle and ownership |
| Compiling once and then sharing | Compiling does not alter the thread-safety contract | Compile once per worker |
| Separating XPath while sharing a mutable DOM | Races on Document/Node/NodeList | Separate DOMs or synchronize the tree |
| Using a shared mutable resolver | Request values get overwritten | Immutable resolver or separate per task |
| Changing NamespaceContext while requests are running | Expressions may use a different mapping | Configure before compile/evaluate and do not mutate |
| Using ThreadLocal to hold request data | Data leaks to the next task | Clear in finally |
| Using ConcurrentHashMap to cache expressions | Map is safe, but expression values are not safe | Cache per thread or lock evaluate |
| Using synchronized only around put() | Does not protect the configure-then-evaluate sequence | Synchronize all related operations |
| Re-invoking expression from a resolver callback | Re-enters a non-reentrant object | Create an independent expression for nested queries |
| Passing NodeList to another thread | Accessing DOM without clear ownership | Copy into DTO/immutable values |
| Testing only sequentially | Misses race conditions | Stress test with distinct inputs |
| Confusing thread safety with security | XPath injection/XXE still possible | Control resolvers and parser separately |

## 25. Practice Exercise

A Java service uses ExecutorService to process multiple XML documents concurrently. Initially, the development team created a static XPathExpression to select all orders by status. After increasing the worker count, some results occasionally contained orders from other requests.

**Questions:**

1. Why is a static XPathExpression unsuitable for concurrent evaluation?
2. Are XPath and XPathExpression guaranteed to be thread-safe?
3. How does reentrant differ from thread-safe?
4. Why does static final not solve the problem?
5. What ways exist to create separate evaluators per thread or task?
6. When is ThreadLocal appropriate?
7. Why should mutable request status not be stored in a shared resolver?
8. Why must DOM also have its own ownership rules?
9. If results must be returned to another thread, what data form should NodeList be converted into?
10. What are the pros and cons of using synchronized?
11. Does ConcurrentHashMap make XPathExpression values thread-safe?
12. Why is calling ThreadLocal.remove() necessary in some lifecycles?
13. What kind of test can detect cross-request data?
14. Does thread safety prevent XPath injection or XXE?

### Guiding Answers

1. XPathExpression is not specified as thread-safe; multiple threads evaluating the same instance can interact via internal/provider state.
2. No. Do not share arbitrarily across threads.
3. Thread-safe concerns concurrent access; reentrant concerns nested re-invocation of an object/routine while a previous call is unfinished.
4. final only prevents reassigning the reference; the inner object can still be mutable and non-thread-safe.
5. Create factory/XPath/expression inside each task, or create a separate set for each worker thread.
6. When expressions and configuration are fixed and reused on long-lived worker threads.
7. Two requests can overwrite the value before the expression reads the resolver.
8. DOM can be mutable and implementations have no general concurrent access guarantee.
9. Copy into Strings, numbers, or immutable DTOs; do not pass NodeList/Node arbitrarily.
10. Synchronized is simple but serializes evaluate and can become a bottleneck; all related shared state must be protected.
11. No. A thread-safe container does not make its values thread-safe.
12. When ThreadLocal holds request data or needs cleanup per worker/application lifecycle.
13. Run multiple tasks with distinct statuses/Documents/IDs and verify each result contains only data belonging to that task.
14. No. Injection and XXE require separate resolvers, expression policies, and parser security.

## 26. Thread-Safety Limitations Checklist

Before deploying XPath in a multithreaded application, confirm:

1. **Factory:** Is XPathFactory being mutably shared across threads?
2. **Evaluator:** Does each thread/task have its own XPath and XPathExpression?
3. **Reentrancy:** Do resolvers or callbacks re-invoke the same expression?
4. **Configuration:** Do NamespaceContext, variable resolvers, and function resolvers hold mutable state?
5. **Request isolation:** Can request values be overwritten or left behind?
6. **DOM ownership:** Are Document and Node being modified/read concurrently?
7. **Result ownership:** Are NodeList/Node being passed across to other threads?
8. **ThreadLocal:** Is cleanup done according to lifecycle and is holding request data avoided?
9. **Cache:** Does the cache hold expressions per thread or use a proper locking mechanism?
10. **Synchronization:** Does the lock cover all related shared state?
11. **Executor:** Are worker threads reused and their lifecycles managed properly?
12. **Security:** Does dynamic input use a resolver; is the parser configured against external access?
13. **Tests:** Are there multithreaded stress tests with distinguishable inputs?
14. **Performance:** Have compile, parse, evaluate, and result-copy been measured before optimizing?

XPathFactory, XPath, and XPathExpression must be managed at thread or task scope; specifically, XPath and XPathExpression are neither thread-safe nor reentrant. Separating evaluators is insufficient if DOM, NodeList, or resolvers still hold shared mutable state. Choose separate instances per task or worker thread, cache only fixed expressions in ThreadLocal when cleanup is explicit, and test concurrently with data distinguishable across requests. This is the necessary foundation for using JAXP XPath reliably in modern Java.
