# Managing EvaluationContext for Parameterized SpEL Queries

Spring Data KeyValue can use Spring Expression Language (SpEL) to evaluate query conditions. When an expression needs to reference values that change per invocation, such as a name, minimum age, or current tenant, the expression requires an **EvaluationContext** containing the variables and objects it is permitted to access.

EvaluationContext determines what SpEL can see at runtime: the root object, variables, properties, functions, and related access mechanisms. Spring Data provides EvaluationContextProvider and extensions to build contexts consistently. For custom queries built via KeyValueTemplate, you can also create your own EvaluationContext and pass it alongside the SpEL expression via SpelCriteria.

Distinguish these three components:

- **SpEL expression** describes the condition to evaluate.
- **EvaluationContext** supplies data and access rights to the expression.
- **QueryEngine** executes the condition over data managed by KeyValueAdapter.

With KeyValueTemplate, default queries are typically processed by SpELQueryEngine. KeyValueAdapter supplies the data, and the query engine evaluates the condition. When dynamic parameters are needed, place the values in the context instead of concatenating them directly into the SpEL string.

## 1. Role of EvaluationContext

A SpEL expression can access the root object and variables placed in EvaluationContext. For example:

```text
lastname == #lastName
```

In this expression:

- `lastname` is a property on the object currently being evaluated.
- `#lastName` is a variable named `lastName` in EvaluationContext.

If the context does not contain the `lastName` variable, the expression cannot evaluate as intended and may throw an error or yield unintended results depending on the access pattern and configuration.

A context can contain:

| Component | Role | Example |
|---|---|---|
| Root object | The root object the expression operates on | Current Person entity |
| Variable | A named value referenced with `#` | `#lastName`, `#minAge` |
| Property | Property provided by the root object or an extension | `tenantId` |
| Function | Function registered for SpEL to invoke | `normalizeName(...)` |
| Property accessor / method resolver | Rules for reading properties or invoking methods | Permitted getter access |

EvaluationContext is neither where entities are stored nor the adapter's memory. It only provides the evaluation context for an expression at query time.

## 2. SpELQueryEngine and SpelCriteria in Spring Data KeyValue

KeyValueTemplate executes queries through a QueryEngine. When no other query engine is configured, Spring Data KeyValue may use SpELQueryEngine to handle SpEL-based KeyValueQuery instances.

High-level processing flow:

```mermaid
flowchart TD
    A["Service creates query condition"]
    B["SpEL expression"]
    C["EvaluationContext"]
    D["SpelCriteria: expression + context"]
    E["KeyValueQuery"]
    F["KeyValueTemplate.find(...)"]
    G["SpELQueryEngine"]
    H["KeyValueAdapter"]
    I["Matching entity list"]

    A --> B
    A --> C
    B --> D
    C --> D
    D --> E --> F --> G
    G --> H --> I
```

`SpelCriteria` is the key bridge: it holds both the SpEL expression and the EvaluationContext for the query processor to use. Separating the expression from the context lets the same expression be evaluated with different contexts.

Example query without dynamic parameters:

```java
KeyValueQuery<String> query =
        new KeyValueQuery<>("lastname == 'targaryen'");

Iterable<Person> people = operations.find(query, Person.class);
```

When a condition needs to accept values from service parameters, create an EvaluationContext and place those values inside it.

## 3. Creating a Parameterized Query with SpelCriteria

Suppose the Person entity has lastname and age properties. We want to find people whose last name matches an input parameter and whose age is greater than or equal to a threshold.

Expression:

```text
lastname == #lastName and age >= #minAge
```

Creating a context for one query invocation:

```java
import org.springframework.expression.spel.support.StandardEvaluationContext;

StandardEvaluationContext context = new StandardEvaluationContext();
context.setVariable("lastName", "targaryen");
context.setVariable("minAge", 18);
```

Parsing the expression, creating SpelCriteria, and executing:

```java
import org.springframework.data.keyvalue.core.SpelCriteria;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;
import org.springframework.expression.spel.SpelExpression;
import org.springframework.expression.spel.standard.SpelExpressionParser;

SpelExpressionParser parser = new SpelExpressionParser();

SpelExpression expression = (SpelExpression) parser.parseExpression(
        "lastname == #lastName and age >= #minAge"
);

SpelCriteria criteria = new SpelCriteria(expression, context);
KeyValueQuery<SpelCriteria> query = new KeyValueQuery<>(criteria);

Iterable<Person> result = operations.find(query, Person.class);
```

In this example, the context supplies two typed variables. SpELQueryEngine uses SpelCriteria to evaluate the condition against entities in Person's keyspace.

Do not concatenate strings like this:

```java
// Unsafe: input data is concatenated directly into the SpEL code.
String queryText =
        "lastname == '" + lastName + "' and age >= " + minAge;
```

String concatenation makes expressions hard to control, fails easily when values contain quotes, and can open expression injection risks if input data is untrusted. Placing values into variables keeps the expression structure fixed and keeps data isolated in EvaluationContext.

## 4. Encapsulating Context Creation in a Service

In a real application, avoid repeating expression parsing and variable binding logic in many places. Encapsulate it in a query component:

```java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.SpelCriteria;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;
import org.springframework.expression.spel.SpelExpression;
import org.springframework.expression.spel.standard.SpelExpressionParser;
import org.springframework.expression.spel.support.StandardEvaluationContext;
import org.springframework.stereotype.Repository;

@Repository
public class PersonSearchStore {

    private final KeyValueOperations operations;
    private final SpelExpression expression;

    public PersonSearchStore(KeyValueOperations operations) {
        this.operations = operations;

        SpelExpressionParser parser = new SpelExpressionParser();
        this.expression = (SpelExpression) parser.parseExpression(
                "lastname == #lastName and age >= #minAge"
        );
    }

    public Iterable<Person> findByLastNameAndMinimumAge(
            String lastName,
            int minAge) {

        StandardEvaluationContext context =
                new StandardEvaluationContext();

        context.setVariable("lastName", lastName);
        context.setVariable("minAge", minAge);

        SpelCriteria criteria = new SpelCriteria(expression, context);
        KeyValueQuery<SpelCriteria> query = new KeyValueQuery<>(criteria);

        return operations.find(query, Person.class);
    }
}
```

The expression is parsed once in the constructor and reused; each call creates a new context with its own parameters. This approach avoids re-parsing the expression and avoids sharing variables across concurrent requests.

Expressions can be cached to reduce parsing overhead. An EvaluationContext holding per-call data should be created separately for each call unless the application has an explicitly synchronized design and tightly controlled context lifecycle.

## 5. EvaluationContextProvider

Spring Data Commons provides the `EvaluationContextProvider` interface to create an EvaluationContext from a root object. This interface enables the application to apply a centralized context-creation policy.

The default provider is `EvaluationContextProvider.DEFAULT`. It creates a StandardEvaluationContext with the passed root object. When you need to add custom variables for queries, you can create a dedicated context or supply a suitable implementation.

Example custom provider:

```java
import org.springframework.data.spel.EvaluationContextProvider;
import org.springframework.expression.EvaluationContext;
import org.springframework.expression.spel.support.StandardEvaluationContext;

public class TenantEvaluationContextProvider
        implements EvaluationContextProvider {

    private final TenantContext tenantContext;

    public TenantEvaluationContextProvider(TenantContext tenantContext) {
        this.tenantContext = tenantContext;
    }

    @Override
    public EvaluationContext getEvaluationContext(Object rootObject) {
        StandardEvaluationContext context =
                new StandardEvaluationContext(rootObject);

        context.setVariable(
                "tenantId",
                tenantContext.getRequiredTenantId()
        );

        return context;
    }
}
```

The provider receives the root object, creates a context, and sets the tenantId variable. The expression can then use that variable:

```text
tenantId == #tenantId
```

This example illustrates creating a context with a tenant-scoped variable. When wiring a provider into repository infrastructure or query components, use the extension point supported by the Spring Data version you are using. Not every KeyValueTemplate constructor accepts an EvaluationContextProvider; the direct template API accepts a SpelCriteria already holding a context.

Do not keep a shared StandardEvaluationContext and repeatedly call setVariable() for different requests. Concurrent requests could overwrite each other's variables. A provider should create a context scoped to the evaluation lifecycle or use immutable/thread-safe mechanisms.

## 6. Extending the Context with EvaluationContextExtension

When multiple expressions need to share common properties or functions, Spring Data Commons provides the `EvaluationContextExtension` SPI. An extension can contribute:

- A root object for expressions.
- Named properties.
- Named functions for SpEL to call.

`ExtensionAwareEvaluationContextProvider` can aggregate extensions registered in the ApplicationContext via ListableBeanFactory. This is well suited when sharing a common set of variables or functions for value expressions or repository expressions supported by the infrastructure.

Example extension providing tenant information:

```java
import java.util.Map;

import org.springframework.data.spel.spi.EvaluationContextExtension;
import org.springframework.stereotype.Component;

@Component
public class TenantEvaluationContextExtension
        implements EvaluationContextExtension {

    private final TenantContext tenantContext;

    public TenantEvaluationContextExtension(TenantContext tenantContext) {
        this.tenantContext = tenantContext;
    }

    @Override
    public String getExtensionId() {
        return "tenant";
    }

    @Override
    public Object getRootObject() {
        return new TenantVariables(
                tenantContext.getRequiredTenantId()
        );
    }

    @Override
    public Map<String, Object> getProperties() {
        return Map.of(
                "tenantId",
                tenantContext.getRequiredTenantId()
        );
    }

    public record TenantVariables(String tenantId) {
    }
}
```

In this example, TenantContext is the application component responsible for retrieving the current tenant. The extension exposes tenantId in the context so expressions can reference it.

When the extension is discovered by ExtensionAwareEvaluationContextProvider, the provided properties can be used in expressions per the extension mechanism. Example expression referencing the tenantId property:

```text
tenantId == 'tenant-42'
```

The exact expression syntax depends on how the extension exposes properties or root objects into the context. For extension properties, Spring Data allows accessing exposed properties directly; for variables set directly on StandardEvaluationContext, use `#variableName` syntax. Do not confuse these two mechanisms.

Expose only the data that is strictly needed. Do not put the entire ApplicationContext, administrative services, or high-privilege objects into the root object. An extension shared across many expressions can broaden the attack surface if designed too permissively.

## 7. How Root Object, Variables, and Extension Properties Differ

Different access mechanisms use different syntax:

| Data Source | How It Enters Context | Typical Reference Syntax |
|---|---|---|
| Root object | Passed into StandardEvaluationContext or provider | `name`, `#root.name`, `#this.name` depending on evaluation site |
| Local variable | `context.setVariable("minAge", 18)` | `#minAge` |
| Extension property | Returned by `EvaluationContextExtension.getProperties()` | Exposed property, e.g. `tenantId` |
| Extension root object | Returned by `getRootObject()` | Properties/methods of the root object |
| Extension function | Registered in `getFunctions()` | Function exposed in SpEL |

The root object in a KeyValue query is usually the entity currently being evaluated by the query engine. Variables are supplementary data passed into the expression. Extension properties are shared data contributed by an extension provider.

When an expression uses both entity properties and parameters, keep both sources clear:

```text
age >= #minAge and tenantId == #tenantId
```

Here age is an entity property, while minAge and tenantId are variables supplied in the query invocation's context.

## 8. Repository Parameters and EvaluationContext

For query methods derived from method names, Spring Data KeyValue uses query derivation and ParameterAccessor to obtain parameter values. For example:

```java
import java.util.List;

import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface PersonRepository
        extends KeyValueRepository<Person, String> {

    List<Person> findByLastnameAndAgeGreaterThanEqual(
            String lastname,
            int age
    );
}
```

In this case, there is no need to manually create an EvaluationContext just to bind two parameters for a derived query. The repository infrastructure parses the method name and forwards parameter values to the query creator.

EvaluationContext becomes important when a SpEL expression or value expression needs extra variables, a root object, functions, or context extensions. For repository query annotations, named or positional parameter syntax depends on the specific module and query mechanism. Verify the syntax supported by the Spring Data KeyValue version you are using instead of copying syntax from Spring Data JPA or another module.

Rules to keep in mind:

- Use query derivation when the condition can be expressed in a method name.
- Use SpelCriteria when manually building SpEL queries at the KeyValueTemplate layer.
- Use extensions when multiple expressions need shared properties or functions.
- Pass method parameters through the binding mechanism supported by the repository module.
- Never concatenate parameter values directly into a SpEL string.

## 9. Value Expressions and ValueEvaluationContext

Newer Spring Data versions provide a Value Expressions API to combine SpEL with property placeholders. A value expression can use `#{...}` expressions, `${app.keyvalue.suffix}` placeholders, or a string combining both forms.

Example:

```text
#{tenantService.getCurrentTenant()}
${app.keyvalue.default-tenant}
orders-${app.keyvalue.region}
```

Where:

- SpEL `#{...}` evaluates an expression.
- Dollar-brace placeholders read values from the Environment/PropertySource.
- Combined expressions can contain literals, SpEL, and placeholders.

`ValueEvaluationContext` combines Environment and EvaluationContext to supply all information needed during evaluation. `ValueEvaluationContextProvider` builds the appropriate context for an evaluation; in query methods, a specialized accessor can also add method arguments into the context.

Example using ValueExpressionParser at the API level:

```java
import org.springframework.data.expression.ValueEvaluationContext;
import org.springframework.data.expression.ValueExpression;
import org.springframework.data.expression.ValueExpressionParser;
import org.springframework.data.expression.ValueParserConfiguration;
import org.springframework.expression.spel.standard.SpelExpressionParser;

ValueParserConfiguration configuration = SpelExpressionParser::new;

ValueExpressionParser parser =
        ValueExpressionParser.create(configuration);

ValueExpression expression =
        parser.parse("#{2 + 3}-${app.keyvalue.suffix}");

ValueEvaluationContext context =
        ValueEvaluationContext.of(environment, evaluationContext);

Object result = expression.evaluate(context);
```

This is an example of the Value Expressions API in Spring Data Commons. It does not replace KeyValueQuery or KeyValueTemplate.find(); the application connects the evaluated result to the specific operation as needed. Verify the exact API and packages against the Spring Data Commons version in your project's dependency management.

A ValueExpression can be parsed and cached because the expression itself is thread-safe. Any context holding per-request data still needs to be created with the appropriate lifecycle, without sharing mutable variables across requests.

## 10. Limits and Safety When Extending EvaluationContext

SpEL can access properties, invoke methods, and execute logic. An overly permissive EvaluationContext can allow an expression to do far more than querying requires.

Safety principles:

1. Only evaluate expressions from trusted sources, such as annotations or configuration controlled by the development team.
2. Never accept raw SpEL strings directly from HTTP requests, end users, or untrusted data.
3. Never concatenate user parameters into an expression string.
4. Expose only the properties and functions that are truly required.
5. Never expose services with administrative privileges, filesystem access, process execution, or arbitrary network access.
6. Create a separate EvaluationContext per query when the context holds per-request variables.
7. Validate parameters before placing them into the context.
8. Limit expression complexity and avoid calling resource-intensive methods.
9. Do not log sensitive data from the context.
10. Test missing variables, mistyped values, and invalid expressions.

In particular, do not treat EvaluationContextProvider as a complete sandbox. The provider only determines how the context is constructed; actual execution privileges also depend on the root object, property accessors, method resolvers, and registered functions.

## 11. Performance and Expression Reuse

Parsing SpEL has overhead. If the same query runs repeatedly, parse the expression once and reuse the expression instance when the API permits.

You can enable the SpEL compiler in IMMEDIATE mode using a system property:

```bash
java -Dspring.expression.compiler.mode=IMMEDIATE -jar app.jar
```

Spring Data KeyValue documentation recommends considering compiled SpEL expressions for performance benefits. However, measure on your real workload and verify that the expressions you use are compatible with the compiler. Not every expression optimizes equally.

Also pay attention to entity getters/setters. When SpELQueryEngine queries or sorts entity properties, Spring Data KeyValue requires matching getters and setters per the Template API documentation. Missing accessors can prevent queries or sorting from working as expected.

Performance does not depend solely on expressions. The Map adapter, Map structure type, entity count, and how the query engine scans data all affect query latency. Optimizing expressions does not automatically turn the Map adapter into an indexed database.

## 12. Testing EvaluationContext

Independently verify three things:

- The expression parses correctly.
- The context contains all required variables.
- The actual query returns the expected entities.

Example test for expression and context:

```java
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;
import org.springframework.expression.spel.SpelExpression;
import org.springframework.expression.spel.standard.SpelExpressionParser;
import org.springframework.expression.spel.support.StandardEvaluationContext;

class PersonSpelContextTest {

    @Test
    void evaluatesQueryWithParameters() {
        SpelExpression expression = (SpelExpression)
                new SpelExpressionParser().parseExpression(
                        "lastname == #lastName and age >= #minAge"
                );

        StandardEvaluationContext context =
                new StandardEvaluationContext(
                        new Person("p-1", "Aegon", "targaryen", 21)
                );

        context.setVariable("lastName", "targaryen");
        context.setVariable("minAge", 18);

        Boolean matches = expression.getValue(context, Boolean.class);

        assertTrue(Boolean.TRUE.equals(matches));
    }
}
```

In this test, Person is set as the root object and two parameters are set as variables. The test confirms the expression evaluates to true for the sample data. When using SpelCriteria with KeyValueTemplate, add an integration test that saves several Person records through the adapter and calls operations.find() with that criteria.

Cases worth testing:

| Case | Expected Result |
|---|---|
| All variables present and typed correctly | Expression evaluates successfully |
| Missing variable | Context error is clearly detected |
| Null value | Follows designed null handling rules |
| Wrong data type | Conversion or comparison error is detected |
| No matching entities | Returns an empty collection |
| Tenant changes between two requests | Each evaluation uses the corresponding tenant |
| Two concurrent requests | No shared mutable variables |
| Invalid expression | Error caught at parse/initialization step |

For extensions, test that the extension is discovered by the ApplicationContext and that its properties/functions appear in the context as intended. Do not merely check that the extension bean exists while ignoring whether the query infrastructure actually uses a provider that picks up that extension.

## 13. Common Mistakes When Managing Context

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Expression cannot find variable | setVariable was not called or extension was not registered | Check variable names and the passed context |
| Using #tenantId when only property tenantId is exposed | Confusing variables with extension properties | Use property-access syntax or register a variable |
| Query expression cannot read entity property | Wrong root object or entity lacks required getters/setters | Check root object and accessors |
| Two requests see the same variable value | Sharing a mutable EvaluationContext | Create a new context per query invocation |
| Extension does not appear | Provider does not discover extension beans or a custom context bypasses extensions | Check ApplicationContext and the actual provider |
| Expression fails at runtime | Invalid syntax, missing property, or incompatible data types | Parse and test the expression independently |
| Slow queries | Repeated parsing, complex expressions, or scanning large data | Cache expressions, profile performance, consider a fitting query engine |
| Users can control the expression | Accepting raw SpEL from untrusted input | Use trusted expressions only and bind values separately |
| Confusing parameter syntax across modules | Copying query expressions from JPA/MongoDB to KeyValue | Verify binding syntax for the specific module |

When debugging, record the expression template, the names of required variables, and which provider created the context. Do not log sensitive variable values. This helps isolate whether the bug lies in the expression, context, or adapter without leaking data.

## 14. Workflow for Building Parameterized SpEL Queries

1. Identify the business condition and the entity properties to query.
2. Choose query derivation if the condition fits a method name.
3. If custom SpEL is needed, write a fixed expression and verify syntax.
4. Identify which values are root-object properties, local variables, or extension properties.
5. Create an EvaluationContext per query invocation and bind parameter values under the right variable names.
6. Build SpelCriteria from the SpEL expression and EvaluationContext.
7. Wrap the criteria in KeyValueQuery and invoke KeyValueOperations/KeyValueTemplate.
8. If shared variables/functions are needed, implement EvaluationContextExtension and verify the provider discovers the extension.
9. Never accept arbitrary expressions from users; bind input data into the context only.
10. Test the expression, context, query results, and concurrent access.
11. Parse/cache expressions where appropriate and measure performance with the real adapter.
12. Verify entity getters/setters and query engine/backend limits.

EvaluationContext determines what data SpEL can reference during a query. In Spring Data KeyValue, SpelCriteria combines the expression and context, while SpELQueryEngine executes the condition over adapter-supplied data. Separating expressions from parameters, scoping contexts to the right lifecycle, and exposing only necessary access makes SpEL queries easier to control, test, and maintain.
