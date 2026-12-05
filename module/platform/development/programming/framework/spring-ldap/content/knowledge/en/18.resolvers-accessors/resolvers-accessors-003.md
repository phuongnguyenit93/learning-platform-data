# MethodResolver When Custom Logic Invocation Is Needed

In a Spring LDAP application, data is read from a directory server using `LdapTemplate` or `LdapClient`, then mapped into Java objects for business processing. There are cases where post-query rules involve more than checking a single attribute: the application needs to combine multiple fields, normalize data, or apply a controlled policy. When rules are expressed using **Spring Expression Language (SpEL)**, the **`MethodResolver`** mechanism lets you define how *a method call inside an expression* is found and executed.

For example, after reading the `uid`, `employeeType`, and `departmentNumber` attributes from LDAP, the application might evaluate:

```text
#person.isEligibleFor('internal-portal')
```

The `person` object does not necessarily have a Java method named `isEligibleFor`. A custom `MethodResolver` can recognize this call, validate its arguments, and delegate it to an approved business policy.

**Make the distinction right away:** `org.springframework.expression.MethodResolver` is a **Spring Expression** API, not an LDAP operation and not a Spring LDAP-specific mapping interface. It executes **inside the JVM**, after LDAP data has been fetched. Using `MethodResolver` does not cause the LDAP server to execute Java code, nor does it replace searching via LDAP filters, permission checks, or schema constraints.

After this lesson, you will be able to:

- Understand the differences among `MethodResolver`, `MethodExecutor`, `PropertyAccessor`, and `AttributesMapper`.
- Know when to extend SpEL method resolution rather than simply calling a regular Java service.
- Write a `MethodResolver` with an explicit allowlist of methods, argument type checks, and no arbitrary method invocation.
- Combine `LdapTemplate.search(...)` with business rule evaluation on objects mapped from LDAP.
- Recognize performance, caching, SpEL security, missing LDAP attribute, and testability issues.

## 1. Which Layer Does the Resolver Belong To in a Spring LDAP Application?

Consider the data flow:

```text
LDAP server
   │  LDAP search/filter
   ▼
ContextSource → LdapTemplate / LdapClient
   │
   │  AttributesMapper / ContextMapper
   ▼
DirectoryPerson (Java object)
   │
   ▼
SpEL: #person.isEligibleFor('internal-portal')
   │
   ├─ EvaluationContext
   ├─ MethodResolver        determines which call is supported
   └─ MethodExecutor        executes the business rule
   │
   ▼
true/false result for the application
```

There are distinct responsibilities that beginners often confuse:

| Component | Layer | Responsibility |
| --- | --- | --- |
| LDAP filter | LDAP server | Selects matching entries according to filter syntax and server matching capabilities |
| `AttributesMapper` / `ContextMapper` | Spring LDAP | Converts LDAP entry data into Java objects or values |
| `PropertyAccessor` | Spring Expression | Determines how expressions read/write properties on an object |
| `MethodResolver` | Spring Expression | Finds how to handle a method call by name, target, and parameter types |
| `MethodExecutor` | Spring Expression | Executes the method chosen by the resolver and returns a `TypedValue` |

Example:

```text
(user is of type employee, department D01)
    │
    ├─ LDAP filter: (employeeType=employee)
    │                 → the server can filter entries by attribute
    │
    └─ SpEL: #person.isEligibleFor('internal-portal')
                      → the application evaluates an additional internal policy
```

**Do not treat SpEL as an LDAP filter language.** A SpEL expression does not automatically translate into an LDAP search filter. If your goal is to reduce millions of entries down to a few dozen, optimize the base DN, scope, and LDAP filter **before** applying Java-side logic.

## 2. How Do `MethodResolver` and `MethodExecutor` Work?

Spring Expression provides two key interfaces:

```java
import java.util.List;

import org.springframework.core.convert.TypeDescriptor;
import org.springframework.expression.AccessException;
import org.springframework.expression.EvaluationContext;
import org.springframework.expression.MethodExecutor;
import org.springframework.expression.MethodResolver;
```

Abbreviated signature of `MethodResolver`:

```java
MethodExecutor resolve(
        EvaluationContext context,
        Object targetObject,
        String name,
        List<TypeDescriptor> argumentTypes)
        throws AccessException;
```

Meaning of the parameters:

| Parameter | Meaning |
| --- | --- |
| `context` | The SpEL evaluation context (variables, resolvers, conversion service, etc.) |
| `targetObject` | The object receiving the call, such as the value of variable `#person` |
| `name` | The method name in the expression, such as `isEligibleFor` |
| `argumentTypes` | Type descriptors for the supplied arguments |
| Return value | A `MethodExecutor` if the resolver handles the call, or `null` to let another resolver try |
| `AccessException` | Resolution or execution error reported by the method access mechanism |

Once `MethodResolver` finds an execution mechanism, SpEL calls `MethodExecutor`:

```java
import org.springframework.expression.TypedValue;

TypedValue execute(
        EvaluationContext context,
        Object target,
        Object... arguments)
        throws AccessException;
```

`TypedValue` wraps the evaluation result along with its type metadata. For instance, a boolean rule might return `new TypedValue(true)`.

### Call Processing Chain

```mermaid
flowchart TD
    A[SpEL encounters call isEligibleFor] --> B[Reads target and argument types]
    B --> C[MethodResolver.resolve]
    C --> D{Resolver accepts call?}
    D -- No --> E[Try another resolver or report error]
    D -- Yes --> F[Obtain MethodExecutor]
    F --> G[MethodExecutor.execute]
    G --> H[Return TypedValue to SpEL]
```

To create a *virtual method* (a method that exists only in expression semantics), `MethodResolver` can return an executor even when the target's Java class **does not have** a corresponding method.

**Safety rule:** Only recognize **specific method names and target types**. For calls outside that scope, return `null`; for calls with a recognized name but invalid arguments, throw a clear error. Do not write a resolver that automatically discovers and reflectively invokes arbitrary methods on arbitrary objects.

## 3. When Do You Actually Need a Custom `MethodResolver`?

In many situations, plain Java or standard SpEL is enough.

| Requirement | Sensible Choice | Need Custom `MethodResolver`? |
| --- | --- | --- |
| Read `uid`, `cn`, `mail` from LDAP | `AttributesMapper` or `ContextMapper` | No |
| Map `cn` to the `displayName` field on a DTO | Java mapper/service | No |
| Call an existing public method on a DTO in a trusted expression | Standard SpEL reflective method resolution | Usually no |
| Run a single rule with no reason to use expressions | Call a Java service directly | Usually no |
| Want an expression to use a virtual method name that the DTO does not implement | Custom `MethodResolver` + `MethodExecutor` | Possibly |
| Want to enforce an allowlist and control arguments and execution of a SpEL call | Custom resolver or tightly constrained evaluation context | Possibly |
| Want to change how property `person.department` is read | `PropertyAccessor` | Not the job of `MethodResolver` |
| Want the LDAP server to find entries matching a filter | `LdapQueryBuilder` / LDAP filter | No |

A good fit for a custom resolver: a system with multiple LDAP DTO types that keeps data objects pure, while the policy layer allows business expressions to invoke a virtual method with uniform semantics. The rules can be tested independently of LDAP.

Conversely, if a policy is only called from one place, writing directly:

```java
boolean allowed = directoryPolicy.isEligible(person, "internal-portal");
```

is simpler, easier to read, and safer. **Do not use SpEL just to replace an ordinary Java method call** when there is no real need for expression configuration or interpretation.

## 4. Data Example: Reading Attributes from an LDAP Entry

Suppose LDAP contains the entry:

```ldif
dn: uid=an,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an
cn: An Nguyen
sn: Nguyen
employeeType: employee
departmentNumber: D01
```

We want to check an illustrative condition: a user is permitted to use `internal-portal` if `employeeType=employee` and `departmentNumber` belongs to one of two allowed departments, `D01` or `D02`. This is **the application business rule in the example**, not an LDAP server ACL permission.

### Java DTO Decoupled from Queries

```java
public final class DirectoryPerson {
    private final String uid;
    private final String employeeType;
    private final String departmentNumber;

    public DirectoryPerson(
            String uid, String employeeType, String departmentNumber) {
        this.uid = uid;
        this.employeeType = employeeType;
        this.departmentNumber = departmentNumber;
    }

    public String getUid() {
        return uid;
    }

    public String getEmployeeType() {
        return employeeType;
    }

    public String getDepartmentNumber() {
        return departmentNumber;
    }
}
```

**Notice we intentionally do not declare `isEligibleFor(...)` on the DTO.** We will supply the semantics of that method name via `MethodResolver`.

### Spring LDAP Query and Data Mapping

Assume `LdapTemplate` is configured with a `ContextSource` base DN of `dc=example,dc=org`, an account with sufficient read permissions, and a certificate-verified TLS connection.

```java
import java.util.List;

import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;

public final class DirectoryPersonRepository {
    private final LdapTemplate ldapTemplate;

    public DirectoryPersonRepository(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public DirectoryPerson findByUid(String uid) {
        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .attributes("uid", "employeeType", "departmentNumber")
                .where("uid").is(uid);

        List<DirectoryPerson> results = ldapTemplate.search(
                query,
                (AttributesMapper<DirectoryPerson>) attrs ->
                        new DirectoryPerson(
                                readString(attrs, "uid"),
                                readString(attrs, "employeeType"),
                                readString(attrs, "departmentNumber")));

        if (results.size() != 1) {
            throw new IllegalStateException(
                    "Expected exactly one UID entry in the selected branch; got "
                    + results.size());
        }
        return results.get(0);
    }

    private static String readString(Attributes attrs, String name)
            throws NamingException {
        Attribute attribute = attrs.get(name);
        if (attribute == null || attribute.size() == 0) {
            return null;
        }
        Object value = attribute.get();
        return value instanceof String ? (String) value : null;
    }
}
```

Key points to note:

- `LdapQueryBuilder` handles `uid` in the **filter**, avoiding manual string concatenation into an LDAP filter.
- `.base("ou=people")` is a name relative to the configured `ContextSource` base.
- Only the three attributes needed for the policy are requested, avoiding fetching the entire entry.
- Optional attributes that do not exist or cannot be read may yield `null`; downstream rule logic must handle that safely.
- The example requires **exactly one** result, instead of arbitrarily picking the first entry when `uid` might collide across different branches.

If the application already knows the exact DN, `lookup`/`lookupContext` can be used instead of a search. Do not use `MethodResolver` to replace locating the entry to read.

## 5. Defining Business Logic Independently of SpEL

Write a plain Java service for the internal portal access rule:

```java
import java.util.Set;

public final class DirectoryEligibilityPolicy {
    private static final Set<String> ALLOWED_DEPARTMENTS =
            Set.of("D01", "D02");

    public boolean isEligible(DirectoryPerson person, String program) {
        if (person == null || program == null) {
            return false;
        }

        // Only recognize approved programs.
        if (!"internal-portal".equals(program)) {
            return false;
        }

        return "employee".equalsIgnoreCase(person.getEmployeeType())
                && ALLOWED_DEPARTMENTS.contains(
                        person.getDepartmentNumber());
    }
}
```

`Set.of(...)` requires Java 9 or later; if the project runs on Java 8, use an equivalent immutable set. In a real system, the department list and rules must be managed according to appropriate business and security policies.

**Advantage of separating policy from resolver:** Logic can be unit-tested without Spring, SpEL, or an LDAP server. `MethodResolver` only handles resolving the method name and forwarding valid arguments to the service.

Note that `isEligible` is **not** an LDAP authentication check, does not verify passwords, does not replace LDAP ACLs, and does not validate that all LDAP data is complete. If `employeeType` or `departmentNumber` is missing, the example above explicitly returns `false`.

## 6. Writing a `MethodResolver` with Clear Boundaries

We define the virtual method `isEligibleFor(String program)` exclusively for `DirectoryPerson` objects. Calls outside this set will not be handled by the custom resolver.

```java
import java.util.List;

import org.springframework.core.convert.TypeDescriptor;
import org.springframework.expression.AccessException;
import org.springframework.expression.EvaluationContext;
import org.springframework.expression.MethodExecutor;
import org.springframework.expression.MethodResolver;
import org.springframework.expression.TypedValue;

public final class DirectoryMethodResolver implements MethodResolver {
    private final DirectoryEligibilityPolicy policy;

    public DirectoryMethodResolver(DirectoryEligibilityPolicy policy) {
        this.policy = policy;
    }

    @Override
    public MethodExecutor resolve(
            EvaluationContext context,
            Object targetObject,
            String name,
            List<TypeDescriptor> argumentTypes) throws AccessException {

        // Only accept one virtual method on the exact target type.
        if (!(targetObject instanceof DirectoryPerson)
                || !"isEligibleFor".equals(name)) {
            return null; // Another resolver may handle the call.
        }

        // For a recognized method, wrong arguments are a clear error.
        if (argumentTypes.size() != 1
                || argumentTypes.get(0) == null
                || !String.class.isAssignableFrom(
                        argumentTypes.get(0).getType())) {
            throw new AccessException(
                    "isEligibleFor requires exactly one String argument");
        }

        return (executionContext, target, arguments) -> {
            if (!(target instanceof DirectoryPerson)
                    || arguments.length != 1
                    || !(arguments[0] instanceof String)) {
                throw new AccessException(
                        "Invalid target or arguments");
            }

            boolean allowed = policy.isEligible(
                    (DirectoryPerson) target,
                    (String) arguments[0]);

            return new TypedValue(allowed);
        };
    }
}
```

In the code:

1. `resolve(...)` runs when the engine needs to determine how to handle a method call.
2. The resolver checks **target type**, **method name**, **argument count**, and **argument type**. It does not match arbitrary methods via reflection.
3. If the target is not `DirectoryPerson` or the name is not `isEligibleFor`, it returns `null` — meaning *this resolver does not handle it*.
4. For a recognized call whose arguments violate the contract, it throws `AccessException` to report the error.
5. `MethodExecutor` calls `DirectoryEligibilityPolicy` and returns the result wrapped in a `TypedValue`.

This is a **virtual method at the SpEL layer**; no code is sent to the LDAP server when `isEligibleFor(...)` is evaluated.

### Why Check Arguments Twice?

`argumentTypes` helps the resolver decide during **resolution** whether the call is supported. The executor's `arguments` are the actual runtime values passed during **execution**. Checking inside `execute(...)` protects the contract, especially when expressions or type conversions become more complex and the engine may cache the executor.

If you want to support multiple types or overloads, design explicit resolution/casting rules. Do not silently call `toString()` on arbitrary objects, as that can accept unintended inputs.

## 7. Registering the Resolver in `StandardEvaluationContext`

`StandardEvaluationContext` manages the variables, resolvers, and configuration required to evaluate SpEL expressions. Create a dedicated evaluator:

```java
import java.util.List;

import org.springframework.expression.Expression;
import org.springframework.expression.spel.standard.SpelExpressionParser;
import org.springframework.expression.spel.support.StandardEvaluationContext;

public final class DirectoryRuleEvaluator {
    private final DirectoryMethodResolver resolver;
    private final Expression expression;

    public DirectoryRuleEvaluator(DirectoryEligibilityPolicy policy) {
        this.resolver = new DirectoryMethodResolver(policy);

        // Expression is defined by the application, not taken from requests.
        this.expression = new SpelExpressionParser().parseExpression(
                "#person.isEligibleFor('internal-portal')");
    }

    public boolean canAccessPortal(DirectoryPerson person) {
        // Create a context per evaluation: do not share mutable variables.
        StandardEvaluationContext context =
                new StandardEvaluationContext();

        // Example only allows this custom resolver to resolve methods.
        context.setMethodResolvers(List.of(resolver));
        context.setVariable("person", person);

        Boolean result = expression.getValue(context, Boolean.class);
        return Boolean.TRUE.equals(result);
    }
}
```

You can invoke it as:

```java
DirectoryEligibilityPolicy policy = new DirectoryEligibilityPolicy();
DirectoryRuleEvaluator evaluator = new DirectoryRuleEvaluator(policy);

DirectoryPerson an =
        new DirectoryPerson("an", "employee", "D01");

DirectoryPerson binh =
        new DirectoryPerson("binh", "contractor", "D01");

System.out.println(evaluator.canAccessPortal(an));   // true
System.out.println(evaluator.canAccessPortal(binh)); // false
```

**Design details:**

- `setMethodResolvers(...)` replaces the list of resolvers handling method calls. In this example there is only `DirectoryMethodResolver`; any other method call not supported by this resolver will not find an executor in that list.
- `addMethodResolver(...)` adds a resolver to a context that already has other resolvers. Resolver ordering can affect which call gets selected; make sure you understand the current configuration before customizing or prioritizing a method.
- `expression` is parsed when the evaluator is initialized, while `StandardEvaluationContext` holding the `#person` variable is created fresh for each evaluation. This prevents variables from being overwritten across concurrent requests.
- `resolver` and `policy` are used consistently throughout the evaluator's lifecycle. Avoid reusing an expression with cached executors across tenants or incompatible stateful policies without accounting for SpEL's caching mechanism.

**Important security boundary:** Merely replacing the `MethodResolver` list **does not automatically turn `StandardEvaluationContext` into a safe sandbox**. SpEL can still access properties, types, constructors, and other capabilities depending on the context. For that reason, in this example **the expression string is an application-controlled constant**. Never accept an arbitrary SpEL string from an HTTP request, an untrusted LDAP attribute, or a user and evaluate it directly with `StandardEvaluationContext`.

When users need to configure restricted expressions, consider `SimpleEvaluationContext` or a dedicated constrained rule language, while verifying which features are allowed and checking the API of your Spring version. `MethodResolver` is only *one* part of the security model, not an authorization mechanism replacing the application.

## 8. Combining the LDAP Repository and Evaluator

Once you have `DirectoryPersonRepository` and `DirectoryRuleEvaluator`, the service layer becomes clean and explicit:

```java
public final class PortalAccessService {
    private final DirectoryPersonRepository repository;
    private final DirectoryRuleEvaluator ruleEvaluator;

    public PortalAccessService(
            DirectoryPersonRepository repository,
            DirectoryRuleEvaluator ruleEvaluator) {
        this.repository = repository;
        this.ruleEvaluator = ruleEvaluator;
    }

    public boolean canEnterInternalPortal(String uid) {
        DirectoryPerson person = repository.findByUid(uid);
        return ruleEvaluator.canAccessPortal(person);
    }
}
```

Process flow:

```text
input uid
   │
   ├── LdapTemplate.search(filter with properly escaped value)
   │           ↓
   │      DirectoryPerson
   │           ↓
   └── SpEL / MethodResolver / Policy
               ↓
          true or false
```

Distinguish a `true` policy result from user authentication: the example only illustrates checking business attributes. In a login system, you must also authenticate identity via an approved mechanism, protect connections with TLS, enforce authorization, and never trust a client-supplied `uid` without binding it to verified identity.

### When Should Conditions Be Pushed Down to the LDAP Server?

If the condition is simply "`employeeType=employee`", an LDAP filter can handle it directly:

```java
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;

LdapQuery query = LdapQueryBuilder.query()
        .base("ou=people")
        .where("employeeType").is("employee");
```

For more complex conditions, you can still apply a **filter to narrow the candidate set**:

```java
LdapQuery query = LdapQueryBuilder.query()
        .base("ou=people")
        .where("employeeType").is("employee")
        .and("departmentNumber").is("D01");
```

However, if two departments `D01` or `D02` are needed, the filter must express the proper AND/OR logic; the snippet above only searches **D01**, not the full example policy. Java-side business logic can hold product-varying conditions, supplementary rules, or require other data sources. Even so, **never load the entire DIT just to run SpEL** when the server can filter out most entries using properly indexed filters.

**Do not confuse execution layers:** LDAP filters run according to the directory server's schema and matching rules; `equalsIgnoreCase` or `Set.contains` in Java follow Java semantics. The two are not always equivalent when Unicode, normalization, or special matching rules are involved.

## 9. How Does `MethodResolver` Differ from `PropertyAccessor` and Mappers?

Consider an LDAP entry after being mapped into `DirectoryPerson`:

```text
#person.employeeType
#person.isEligibleFor('internal-portal')
```

The two expressions are not the same:

- `#person.employeeType` is **property access**. How the property is retrieved is governed by the `PropertyAccessor` instances in the evaluation context and the object's readable properties. For a POJO with getters, SpEL normally reads via standard property access.
- `#person.isEligibleFor(...)` is a **method call**. How the method or executor is selected is governed by `MethodResolver`.

Meanwhile, Spring LDAP's `AttributesMapper` solves an entirely different problem: converting LDAP `Attributes` into a `DirectoryPerson` or Java value. It does not handle method-call syntax inside expressions.

| What Needs Customization | Typical Hook | Example |
| --- | --- | --- |
| How LDAP attributes convert into Java fields | `AttributesMapper` / `ContextMapper` | `employeeType` → `DirectoryPerson.employeeType` |
| Reading a property from a Java object or custom data structure | `PropertyAccessor` | `#person.employeeType` |
| Resolving a SpEL method call | `MethodResolver` | `#person.isEligibleFor('internal-portal')` |
| Executing the selected method | `MethodExecutor` | Call `policy.isEligible(...)` |
| Determining which LDAP entries should be returned | LDAP filter, base DN, and search scope | `(employeeType=employee)` |

By separating responsibilities, Java rules can evolve without changing the DIT structure, while mappers stay focused on LDAP data and resolvers stay focused on invocation syntax.

## 10. Performance, Caching, and Resource Lifecycle

### Avoid Querying LDAP Inside Every Method Call

A common anti-pattern is having `MethodExecutor` call `ldapTemplate.search(...)` each time `#person.isEligibleFor(...)` is evaluated. Over a list of 5,000 entries, this can trigger **5,000 extra LDAP queries** (*N+1 queries*), driving up server load and latency.

Prefer this approach instead:

1. Determine the required attributes up front.
2. Use an LDAP filter with an appropriate base/scope and load only the attributes actually needed.
3. Map entries into simple DTOs.
4. Use `MethodResolver` to invoke pure Java logic on the already-fetched data.
5. Make additional LDAP calls only when unavoidable, with limits, timeouts, and caching aligned with freshness requirements.

In this example, `DirectoryEligibilityPolicy` does not access LDAP; all attributes were fetched once by the repository.

### Caching Expressions and Executors

Parsing SpEL has a cost. **Fixed and trusted** expressions can be parsed once and reused, as in `DirectoryRuleEvaluator` above. However:

- Do not share a `StandardEvaluationContext` holding a mutable `#person` variable across multiple requests.
- Resolvers may hold configuration/policy state; avoid sharing cached expressions/executors across different tenants or policy sets.
- If policies change over time, adopt a versioning or reload strategy; do not let cached results persist indefinitely when business rules require updates.
- Never treat cached LDAP attributes as proof that an account still holds permissions. LDAP data, account status, and ACLs may have changed on the server.

**Memory and streaming:** For hundreds of thousands of entries, use callbacks or pagination rather than a massive `List`. A resolver operating on individual DTOs does not automatically resolve LDAP server size/time limits.

## 11. Security and Trust Boundaries

Spring Expression is very flexible, so customizing `MethodResolver` requires clear boundaries:

| Risk | Mitigation |
| --- | --- |
| User-supplied expressions may access unintended APIs | Only use approved expressions; never evaluate arbitrary SpEL with an unrestricted context |
| Resolver accepts any method name | Allowlist by method name, target type, and parameter types |
| Executor uses dynamic reflection based on input names | Directly call the defined business method; do not use arbitrary `getMethod(...).invoke(...)` |
| LDAP attributes missing or hidden by ACLs | Handle `null` safely; never implicitly allow access when information is missing |
| Repository query concatenates filter from input data | Use `LdapQueryBuilder` or parameterized filters |
| User data leaks into logs | Do not log credentials, full entries, or unnecessary sensitive details |
| Policy result mistaken for LDAP authentication | Separate authentication, authorization, and business rules |
| Every evaluation hits LDAP again | Eliminate N+1 queries; optimize server filters, timeouts, and permissions |
| Directory server uses insecure connections | Use LDAPS/StartTLS with certificate/hostname verification and least privilege |

**Do not rely solely on `MethodResolver` to protect data.** Even if the resolver only permits `isEligibleFor`, other SpEL components configured in the context may remain broad. The primary boundary remains where expressions originate, what capabilities the context grants, and who is permitted to invoke the feature.

## 12. Testing `MethodResolver` Without an LDAP Server

An advantage of this design is that three layers can be tested independently:

1. **Policy**: whether different input values are allowed or denied.
2. **Resolver/evaluator**: virtual method name, argument types, and `TypedValue` results.
3. **Repository**: mapping `Attributes` data from LDAP and handling missing/duplicate UIDs.

### Testing Business Logic

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;

class DirectoryEligibilityPolicyTest {
    private final DirectoryEligibilityPolicy policy =
            new DirectoryEligibilityPolicy();

    @Test
    void employeeInAllowedDepartmentCanEnter() {
        DirectoryPerson person =
                new DirectoryPerson("an", "employee", "D01");

        assertTrue(policy.isEligible(person, "internal-portal"));
    }

    @Test
    void contractorCannotEnter() {
        DirectoryPerson person =
                new DirectoryPerson("binh", "contractor", "D01");

        assertFalse(policy.isEligible(person, "internal-portal"));
    }

    @Test
    void missingDepartmentIsDenied() {
        DirectoryPerson person =
                new DirectoryPerson("chi", "employee", null);

        assertFalse(policy.isEligible(person, "internal-portal"));
    }
}
```

### Testing the Evaluator Calling the Resolver

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;

class DirectoryRuleEvaluatorTest {
    private final DirectoryRuleEvaluator evaluator =
            new DirectoryRuleEvaluator(new DirectoryEligibilityPolicy());

    @Test
    void expressionCallsSyntheticMethod() {
        assertTrue(evaluator.canAccessPortal(
                new DirectoryPerson("an", "employee", "D01")));

        assertFalse(evaluator.canAccessPortal(
                new DirectoryPerson("binh", "employee", "D99")));
    }
}
```

At an advanced testing level, you can call `DirectoryMethodResolver.resolve(...)` with an unsupported method name and assert `null`, or test calls with wrong argument counts/types and verify errors are thrown. Do not test only the `true` cases; cover **denied** and **missing-data** scenarios as well.

For LDAP integration tests, use a test server whose schema and ACLs represent the target environment, with secure connections and non-sensitive data. Do not create or modify production entries just to test a resolver: resolver logic can largely be covered completely by unit tests.

## 13. Extended Practice Exercise

Suppose the application also needs to support the `partner-portal` program:

- Users have `employeeType=partner`.
- `departmentNumber` belongs to a business-defined set.
- Missing data or unsupported programs are denied.

Try implementing the following:

1. Add the rule to `DirectoryEligibilityPolicy`, keeping the DTO and `MethodResolver` unchanged if the virtual method contract does not change.
2. Add tests for a valid partner, a partner in the wrong department, and an unknown program.
3. Change the trusted expression in `DirectoryRuleEvaluator` to `#person.isEligibleFor('partner-portal')` and verify the results.
4. If multiple expressions must be supported, design an approved expression list rather than accepting raw strings from users.
5. Observe that all changes remain within **application logic**, requiring no extra Java methods on `DirectoryPerson` and without making LDAP filters understand `isEligibleFor`.

### Self-Check Questions

**Question 1.** Is `MethodResolver` a Spring LDAP interface used to query the server?

**Answer:** No. It resides in Spring Expression (`org.springframework.expression`) and resolves SpEL method calls inside the JVM. Spring LDAP supplies the data that this logic operates on.

**Question 2.** When an expression `#person.isEligibleFor('internal-portal')` is evaluated, must the `person` object have a Java method named `isEligibleFor`?

**Answer:** No, provided a custom `MethodResolver` recognizes the call and supplies a corresponding `MethodExecutor`. That is how virtual methods are added to expressions.

**Question 3.** Does returning `null` from `MethodResolver.resolve(...)` mean the expression evaluates to boolean `false`?

**Answer:** No. `null` means the resolver **does not handle** the call, letting another resolver try next. The boolean result comes from `MethodExecutor.execute(...)` if the method resolves successfully.

**Question 4.** Does a resolver configured with an allowlist make any user-entered SpEL expression safe?

**Answer:** No. SpEL has many capabilities beyond method invocation; you must control the expression source, the entire evaluation context, other resolvers/accessors, and application permissions.

**Question 5.** If you want to filter 100,000 entries by `employeeType=employee`, is filtering in Java with `MethodResolver` better than using an LDAP filter?

**Answer:** Usually no. An LDAP filter can narrow the result set right on the server and leverage indexes; a custom resolver fits business logic that needs evaluation **after** the necessary data has been fetched.

**Question 6.** Do `PropertyAccessor` and `MethodResolver` solve the same problem?

**Answer:** No. `PropertyAccessor` handles property access such as `#person.employeeType`; `MethodResolver` handles method calls such as `#person.isEligibleFor(...)`.

## Key Takeaways

**`MethodResolver` helps SpEL understand and execute custom logic calls in the application, not on the LDAP server.** When paired with Spring LDAP, fetch data via `LdapTemplate`/`LdapClient`, map attributes via mappers, and then evaluate policies via `MethodResolver` and `MethodExecutor` when an expression mechanism is genuinely needed. Tightly constrain method names, targets, and arguments; favor testable Java logic; avoid evaluating SpEL from untrusted sources. For large LDAP datasets, still optimize search bases, filters, indexes, paging, and returned payload size — a custom resolver does not replace those querying and security fundamentals.
