# Registering a Resolver in the Right Place

## Lesson Objectives

In **SPRING_LDAP**, an application can read LDAP entries using `LdapTemplate` or `LdapClient`, map attributes into DTOs, and then use expressions or display rules to extract needed information. When you have a custom **resolver**, the key question is not just *how to write the resolver*, but also **registering the resolver on the exact object that uses it**. A Spring Expression `MethodResolver` only takes effect inside the `EvaluationContext` used when evaluating an expression; placing it in the Spring container as a `@Component` does not automatically cause every LDAP query or every SpEL expression to use that resolver.

This lesson belongs to the **Resolvers and Accessors** chapter and focuses on three boundaries:

1. **Spring Expression (SpEL):** `MethodResolver`, `MethodExecutor`, `PropertyAccessor`, `BeanResolver`, `EvaluationContext`, `SimpleEvaluationContext`, and `StandardEvaluationContext`. This is where resolvers are registered to handle expressions.
2. **Spring LDAP:** `ContextSource`, `LdapTemplate`/`LdapClient`, `AttributesMapper`, `ContextMapper`, `DirContextAdapter`, and ODM. This is where connections, queries, mapping, and LDAP entry modifications are handled; **it is not the default place to register a SpEL MethodResolver**.
3. **Security and Operations:** application authorization, LDAP ACLs, filter/DN escaping, TLS, pooling, error handling, and testing. **No resolver automatically replaces directory server access permissions.**

The name “resolver” is a term used across multiple APIs. In this lesson, the primary example is **`org.springframework.expression.MethodResolver`**. The lesson also covers `BeanResolver` and distinguishes other mappers/resolvers to prevent registering in the wrong place.

After this lesson, you will:

- Choose the right `EvaluationContext` instance to register `MethodResolver` and `PropertyAccessor`.
- Distinguish `SimpleEvaluationContext.forPropertyAccessors(...).withMethodResolvers(...)` from `StandardEvaluationContext.addMethodResolver(...)` and `setMethodResolvers(...)`.
- Write a custom resolver that only supports explicit methods for an LDAP DTO without opening arbitrary reflection.
- Understand that defining a Spring bean, parser, mapper, and LDAP context **does not automatically register the resolver elsewhere**.
- Avoid overly permissive fallback resolvers, untrusted expressions, state shared across tenants/requests, and the risk of cached expressions being reused across privilege levels.
- Design unit tests for resolver configuration and integration tests for the full LDAP read flow under ACLs/TLS.

## 1. Scenario: From an LDAP Entry to a Business Expression

Suppose the directory has base `dc=example,dc=org` and the entry:

```ldif
dn: uid=lan,ou=People,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen
mail: lan@example.org
description: Engineering department employee
```

A directory-reading API only needs a DTO containing `uid` and display name:

```java
public record DirectoryCard(String uid, String displayName) {}
```

The application has a *developer-controlled* rule:

```text
label()  -> "lan — Lan Nguyen"
```

Here `label()` is a **logical method name in an expression**, not an LDAP attribute or a built-in call on `DirContextAdapter`. To interpret this syntax in SpEL, the developer writes a `MethodResolver` returning a specific `MethodExecutor`.

If registered in the right place, the expression `label()` is resolved against `DirectoryCard`. If you only define `@Component CardLabelResolver` while the `EvaluationContext` used during evaluation **does not contain this resolver**, the expression call will fail or fall back to another resolver mechanism depending on configuration.

### 1.1. Data Flow Diagram

```mermaid
flowchart LR
    A["LDAP server: DN + attributes"] --> B["ContextSource + LdapTemplate.search"]
    B --> C["AttributesMapper / ContextMapper"]
    C --> D["DirectoryCard DTO"]
    D --> E["SpelExpressionParser: parse label()"]
    F["EvaluationContext: CardLabelResolver"] --> G["Expression.getValue(context, DTO)"]
    E --> G
    G --> H["String label for UI"]
```

Looking at the diagram, `LdapTemplate.search()` has no knowledge of `CardLabelResolver`. `EvaluationContext` is an independent configuration for the **expression path**, and the mapper is a separate callback for the **LDAP path**.

### 1.2. Three Concepts Often Mistakenly Called “Resolvers”

| Component | Package/API | Input | Output/Role | Where Registered? |
| --- | --- | --- | --- | --- |
| `MethodResolver` | `org.springframework.expression` | Java target, method name, arg types | Finds a `MethodExecutor` | The expression's `EvaluationContext` |
| `PropertyAccessor` | `org.springframework.expression` | Target and property name | Reads/writes Java properties | `EvaluationContext` |
| `BeanResolver` | `org.springframework.expression` | Bean reference in expression | Looks up a bean object | `StandardEvaluationContext.setBeanResolver(...)` when trusted |
| `AttributesMapper<T>` | `org.springframework.ldap.core` | `javax.naming.directory.Attributes` | Single-entry DTO | Passed to `ldapTemplate.search(..., mapper)` |
| `ContextMapper<T>` | `org.springframework.ldap.core` | Object from `DirObjectFactory` (usually adapter) | Single-entry DTO, can read DN | Passed to `search(..., mapper)` or `lookup(...)` |
| `ContextSource` | `org.springframework.ldap.core` | Connection/bind configuration | Creates LDAP `DirContext` | Injected into `LdapTemplate`/`LdapClient` |

**Naming note:** `ContextSource` is a connection factory; it is **not synonymous** with SpEL's `EvaluationContext`. `ContextMapper` contains the word *Context* but does not execute `MethodResolver`. LDAP servers have their own DN/referral or filter mechanisms; those are not SpEL method resolution either.

## 2. Where Does MethodResolver Resolve Methods?

Spring Framework defines:

```java
// Core contract of org.springframework.expression.MethodResolver:
MethodExecutor resolve(
        EvaluationContext context,
        Object targetObject,
        String name,
        java.util.List<org.springframework.core.convert.TypeDescriptor>
                argumentTypes)
        throws AccessException;
```

This is an **API signature excerpt**, not a top-level Java method declaration. The resolver returns:

- A `MethodExecutor` if it **takes responsibility** for handling the requested method on a compatible target and parameter count/types.
- `null` if it **does not resolve** that method, allowing SpEL to consider other resolvers (if any).
- `AccessException` when resolution fails under the contract.

`MethodExecutor` then executes:

```java
TypedValue execute(
        EvaluationContext context, Object target, Object... arguments)
        throws AccessException;
```

**Important security point:** Returning `null` from a custom resolver is not a **deny** policy. If the evaluation context still contains `ReflectiveMethodResolver`, the method can still be found via reflection. To restrict access, you must control **the entire set of resolvers** registered in the context.

### 2.1. PropertyAccessor Differs from MethodResolver

In SpEL:

```text
displayName           -> property access -> PropertyAccessor
label()               -> method call     -> MethodResolver
#selectedName          -> variable        -> EvaluationContext variables
@directoryService      -> bean reference  -> BeanResolver (if configured)
```

A `PropertyAccessor` that only supports `getStringAttribute("cn")` or Java fields **does not automatically resolve** the expression `label()`. Nor should you invoke a method resolver to replace every LDAP mapper: a mapper receives entry attributes, whereas a resolver operates on the expression's target.

### 2.2. The Parser Is Not Where the Resolver List Lives

`SpelExpressionParser` parses an expression string into an `Expression`. Property/method access during `getValue()` is determined by the `EvaluationContext` passed in, not by a resolver “installed globally” on the parser.

```text
SpelExpressionParser.parseExpression(...)
    -> Expression
       + EvaluationContext (contains resolvers/accessors)
       + root object / variables
    -> getValue(...)
```

**Register at the exact execution point:** If a service calls `expression.getValue(context, root)`, configure **that exact context**. Configuring a different context in a bean that is never passed to the evaluation has no effect.

## 3. Choosing Where to Register the Resolver

A decision guide:

| Requirement | Where to Configure | What to Avoid |
| --- | --- | --- |
| Expression only uses directory display DTO and approved method names | `SimpleEvaluationContext.forPropertyAccessors(...).withMethodResolvers(...)` | `StandardEvaluationContext` with default reflection |
| Complex internal configuration expression, trusted, needing full SpEL features | `StandardEvaluationContext` belonging to **that specific evaluator** | Applying the same broad-privilege context to HTTP input |
| Resolver used inside a component/service | Create a `DirectoryExpressionEvaluator` owning the parser/context | Only annotating `@Component` on the resolver and assuming automatic usage |
| Mapping LDAP attributes to DTO | `ldapTemplate.search(query, attributesMapper)` | Registering `MethodResolver` on `ContextSource` |
| Mapping LDAP entry needing DN | `ldapTemplate.search(query, contextMapper)` | Replacing `ContextMapper` with SpEL `MethodResolver` |
| ODM for domain entities | `@Entry`, `@Attribute` metadata and `ObjectDirectoryMapper` | Expecting a custom SpEL resolver to make LDAP ODM understand schemas |
| LDAP connection/TLS/pooling | `ContextSource` and infrastructure config | Using `EvaluationContext` as an LDAP connection |

**There is no single default global “resolver registry” suited for every problem.** The registration path depends on **who creates the evaluation context and who actually evaluates the expression**.

## 4. Example: Custom MethodResolver Supporting Only One Display Operation

We build `CardLabelResolver` so a trusted `label()` expression produces a string from the DTO:

```text
root = new DirectoryCard("lan", "Lan Nguyen")
expression = label()
result = lan — Lan Nguyen
```

**Scope:** The computation operates solely on a Java object **already read by the mapper and permitted by authorization**. The resolver does not invoke LDAP searches, has no permission to modify entries, and does not directly touch `DirContextAdapter`.

### 4.1. Implementing CardLabelResolver

```java
import java.util.List;
import org.springframework.core.convert.TypeDescriptor;
import org.springframework.expression.AccessException;
import org.springframework.expression.EvaluationContext;
import org.springframework.expression.MethodExecutor;
import org.springframework.expression.MethodResolver;
import org.springframework.expression.TypedValue;

public final class CardLabelResolver implements MethodResolver {

    @Override
    public MethodExecutor resolve(
            EvaluationContext context,
            Object targetObject,
            String name,
            List<TypeDescriptor> argumentTypes)
            throws AccessException {

        // Do not serve arbitrary object types or arbitrary methods.
        if (!(targetObject instanceof DirectoryCard)
                || !"label".equals(name)
                || !argumentTypes.isEmpty()) {
            return null;
        }

        // Executor may be cached, so MUST use the actual target
        // from execute(); do not capture targetObject in resolve().
        return (executionContext, target, arguments) -> {
            if (!(target instanceof DirectoryCard card)
                    || arguments.length != 0) {
                throw new AccessException(
                        "Unsupported label() invocation");
            }
            return new TypedValue(
                    card.uid() + " — " + card.displayName());
        };
    }
}
```

Breakdown:

1. `resolve()` checks the **root type**, method name, and argument count. This is an allowlist rule, not “automatically support every method on the object.”
2. Returns `null` for other methods to indicate the resolver **does not handle** them; to guarantee those methods are blocked, the context must not have other resolvers capable of handling them.
3. `MethodExecutor` only constructs a string from two DTO fields. It does not use reflection or call a repository.
4. `execute()` re-validates the target and arguments because Spring can **cache the executor** for reuse across multiple compatible root objects.
5. The resolver does not store user IDs, tenants, LDAP connections, or DTOs in mutable fields. A stateless instance can be reused within **the same group of evaluation contexts sharing equivalent privilege levels**.

**Extensibility does not equal security authorization:** Any other Java code holding the DTO can still call `card.uid()` or `card.displayName()`. A custom resolver only constrains a **specific expression evaluation path**.

### 4.2. Registering a Read-Only PropertyAccessor on the Same Root

If the expression also needs to read the `uid` and `displayName` properties directly, write a minimal `PropertyAccessor`. Do not enable a broad reflective accessor hoping a resolver will block other properties.

```java
import org.springframework.expression.AccessException;
import org.springframework.expression.EvaluationContext;
import org.springframework.expression.PropertyAccessor;
import org.springframework.expression.TypedValue;

public final class CardPropertyAccessor
        implements PropertyAccessor {

    @Override
    public Class<?>[] getSpecificTargetClasses() {
        return new Class<?>[] {DirectoryCard.class};
    }

    @Override
    public boolean canRead(
            EvaluationContext context, Object target, String name) {
        return target instanceof DirectoryCard
                && ("uid".equals(name)
                    || "displayName".equals(name));
    }

    @Override
    public TypedValue read(
            EvaluationContext context, Object target, String name)
            throws AccessException {
        if (!canRead(context, target, name)) {
            throw new AccessException("Property not readable");
        }

        DirectoryCard card = (DirectoryCard) target;
        return new TypedValue(
                "uid".equals(name) ? card.uid()
                                   : card.displayName());
    }

    @Override
    public boolean canWrite(
            EvaluationContext context, Object target, String name) {
        return false;
    }

    @Override
    public void write(
            EvaluationContext context, Object target, String name,
            Object newValue) throws AccessException {
        throw new AccessException("Read-only accessor");
    }
}
```

This class is an **accessor for a Java DTO**, not a mechanism for reading `cn` directly from LDAP. If the LDAP query result lacks `cn`, the mapper must handle that **before** the expression is evaluated; the accessor will not fetch missing fields itself.

### 4.3. Registering in the Evaluator's SimpleEvaluationContext

This is the **most important step** in the lesson:

```java
import org.springframework.expression.Expression;
import org.springframework.expression.ExpressionParser;
import org.springframework.expression.spel.standard.SpelExpressionParser;
import org.springframework.expression.spel.support.SimpleEvaluationContext;

public final class DirectoryExpressionEvaluator {
    private final SimpleEvaluationContext context;
    private final Expression labelExpression;
    private final Expression nameExpression;

    public DirectoryExpressionEvaluator() {
        // Context dedicated to the directory display path.
        this.context = SimpleEvaluationContext
                .forPropertyAccessors(new CardPropertyAccessor())
                .withMethodResolvers(new CardLabelResolver())
                .withAssignmentDisabled()
                .build();

        ExpressionParser parser = new SpelExpressionParser();
        // Two constant expressions controlled by the developer.
        this.labelExpression = parser.parseExpression("label()");
        this.nameExpression =
                parser.parseExpression("displayName");
    }

    public String label(DirectoryCard card) {
        return labelExpression.getValue(
                context, card, String.class);
    }

    public String displayName(DirectoryCard card) {
        return nameExpression.getValue(
                context, card, String.class);
    }
}
```

Usage:

```java
DirectoryExpressionEvaluator evaluator =
        new DirectoryExpressionEvaluator();

DirectoryCard card =
        new DirectoryCard("lan", "Lan Nguyen");

String label = evaluator.label(card);
// "lan — Lan Nguyen"

String name = evaluator.displayName(card);
// "Lan Nguyen"
```

The `context` **inside `DirectoryExpressionEvaluator`** is where the resolver is registered. Each call to `getValue(context, card, ...)` uses that context, so Spring can locate `CardLabelResolver`.

`SimpleEvaluationContext` here is built with a **custom property accessor** and **custom method resolver**, without enabling arbitrary reflective method resolution. `withAssignmentDisabled()` also blocks assignment operators within expressions evaluated with this context. Those restrictions **do not turn SpEL into an absolute sandbox**, and the example **only** evaluates constant developer-selected expressions.

### 4.4. Why Not Use withInstanceMethods() Unconditionally?

`SimpleEvaluationContext.Builder.withInstanceMethods()` registers `DataBindingMethodResolver` to call matching instance methods. It is convenient for **certain developer-controlled data-binding expressions**, whereas the current use case only needs one logical method `label()`. Using `withMethodResolvers(new CardLabelResolver())` explicitly states the exact set of resolvable methods.

Do not assume “instance methods only” means **safe methods only**: an instance method can perform network I/O, delete files, or send an LDAP Modify. To keep method invocation narrowly scoped, use a dedicated resolver and carefully designed root objects.

## 5. Registering as a Spring Bean While Keeping the Right Usage Site

A resolver can be a shared bean if it holds no mutable state. However, declaring a bean **does not automatically alter every EvaluationContext**.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class DirectoryExpressionConfig {

    @Bean
    CardLabelResolver cardLabelResolver() {
        return new CardLabelResolver();
    }

    @Bean
    CardPropertyAccessor cardPropertyAccessor() {
        return new CardPropertyAccessor();
    }

    @Bean
    DirectoryRuleEngine directoryRuleEngine(
            CardLabelResolver resolver,
            CardPropertyAccessor accessor) {
        return new DirectoryRuleEngine(resolver, accessor);
    }
}
```

In `DirectoryRuleEngine`, the **constructor** must accept the dependencies and **attach them to the context** used during evaluation:

```java
import org.springframework.expression.Expression;
import org.springframework.expression.spel.standard.SpelExpressionParser;
import org.springframework.expression.spel.support.SimpleEvaluationContext;

public final class DirectoryRuleEngine {
    private final SimpleEvaluationContext evaluationContext;
    private final Expression labelExpression;

    public DirectoryRuleEngine(
            CardLabelResolver resolver,
            CardPropertyAccessor accessor) {
        this.evaluationContext = SimpleEvaluationContext
                .forPropertyAccessors(accessor)
                .withMethodResolvers(resolver)
                .withAssignmentDisabled()
                .build();
        this.labelExpression =
                new SpelExpressionParser()
                        .parseExpression("label()");
    }

    public String renderLabel(DirectoryCard card) {
        return labelExpression.getValue(
                evaluationContext, card, String.class);
    }
}
```

Here `@Bean` only handles **instance management and injection**. The actual SpEL registration happens in `SimpleEvaluationContext.forPropertyAccessors(...).withMethodResolvers(...)` inside `DirectoryRuleEngine`.

**Do not confuse this:**

```java
@Bean
CardLabelResolver cardLabelResolver() {
    return new CardLabelResolver();
}

// Nothing above automatically registers the resolver
// into LdapTemplate, SpelExpressionParser, any
// StandardEvaluationContext, or other Spring beans.
```

If another subsystem creates its own `EvaluationContext`, you must inspect **that subsystem's** extension/configuration API. There is no technical reason to apply a directory-card display resolver to every expression across the entire system.

## 6. When to Use StandardEvaluationContext?

`StandardEvaluationContext` provides the full feature set: reflection-based property/method resolution, constructor resolution, type lookup, bean references (if a `BeanResolver` is configured), converters, variables, and functions. It fits **trusted internal expressions managed by developers/administrators under a secure process** when those extra capabilities are genuinely required.

### 6.1. addMethodResolver vs. setMethodResolvers

```java
import org.springframework.expression.spel.support.StandardEvaluationContext;

StandardEvaluationContext trusted =
        new StandardEvaluationContext();

// Adds a resolver while keeping existing resolvers intact.
trusted.addMethodResolver(new CardLabelResolver());
```

`addMethodResolver()` **appends** rather than replaces. `StandardEvaluationContext` uses `ReflectiveMethodResolver` by default unless reconfigured; therefore, a custom resolver returning `null` for other methods **does not block** remaining reflection-based calls.

If you only want a custom list of method resolvers for a specific context:

```java
import java.util.List;
import org.springframework.expression.spel.support.StandardEvaluationContext;

StandardEvaluationContext context =
        new StandardEvaluationContext();

context.setMethodResolvers(
        List.of(new CardLabelResolver()));

// This is the exact set of method resolvers you chose for this context.
// Other default resolvers are no longer retained.
```

**Do not conclude this context is safe for untrusted expressions.** `StandardEvaluationContext` still retains full SpEL features, including property access paths, type/constructor access, and other extensibility points depending on configuration. Blocking reflection method resolution does **not** lock down the entire expression engine.

If you need a custom set of property accessors on `StandardEvaluationContext`, there is:

```java
context.setPropertyAccessors(
        List.of(new CardPropertyAccessor()));
```

`setPropertyAccessors()` **replaces** the context's accessor list; `addPropertyAccessor()` **appends** to the list, so default accessors may remain. Even when you reconfigure both sets, never use `StandardEvaluationContext` as a “sandbox” for SpEL strings from HTTP/clients.

### 6.2. Inspect Configuration Instead of Guessing

When debugging a trusted component, you can inspect:

```java
System.out.println(
        context.getMethodResolvers()
                .stream()
                .map(x -> x.getClass().getSimpleName())
                .toList());
System.out.println(
        context.getPropertyAccessors()
                .stream()
                .map(x -> x.getClass().getSimpleName())
                .toList());
```

The output shows **the resolver/accessor list configured on this context instance**, not a JVM-wide list. Do not log LDAP attribute contents, session tokens, or root objects containing PII to “debug” a resolver.

In practice, verify via tests that:

1. The context passed to `Expression.getValue()` is indeed the newly configured context.
2. The resolver list contains no unintended fallback resolvers.
3. Fields outside the allowlist cannot be accessed through that context.
4. A parsed `Expression` previously evaluated with broader privileges is never reused in a more restricted context.

### 6.3. BeanResolver: Register Only If Bean References Are Genuinely Needed

`BeanResolver` is not the same as `MethodResolver`. It handles bean references in expressions such as `@someService`, typically via `StandardEvaluationContext.setBeanResolver(...)`. For instance, a trusted internal application might use `BeanFactoryResolver`:

```java
import org.springframework.context.ApplicationContext;
import org.springframework.context.expression.BeanFactoryResolver;
import org.springframework.expression.spel.support.StandardEvaluationContext;

// ONLY for an evaluator running trusted internal expressions.
StandardEvaluationContext trustedContext =
        new StandardEvaluationContext();
trustedContext.setBeanResolver(
        new BeanFactoryResolver(applicationContext));
```

In the snippet above, `applicationContext` is an `ApplicationContext` instance injected at the configuration layer (not a global variable or request-derived data). Registering `BeanFactoryResolver` lets expressions access Spring beans found by the resolver, including beans capable of LDAP operations; **never use it for expressions from users, forms, or APIs**.

`SimpleEvaluationContext` intentionally **does not support bean references**. If the application only needs to format names from a DTO, there is no reason to register a `BeanResolver`. If business rules genuinely need an approved “function list,” design explicit safe methods/commands rather than granting reference access to arbitrary beans.

### 6.4. Distinguishing Other Resolver Types

| Name in Spring Expression | Responsibility | When to Consider |
| --- | --- | --- |
| `MethodResolver` | Selects `MethodExecutor` for method invocations | Clear custom method syntax in trusted code |
| `ConstructorResolver` | Selects how objects are instantiated when SpEL allows it | Internal expressions only; carefully inspect target types |
| `BeanResolver` | Looks up beans by name | Very restricted; usually unnecessary in LDAP DTO formatting |
| `PropertyAccessor` | Accesses properties, not method invocations | DTOs/map-like data or custom property policies |
| `TypeLocator` | Resolves `T(...)` type references | Do not use to expand user-supplied expressions |
| `TypeConverter` | Converts types during expression evaluation | When narrow conversions are needed; check for side effects |

Never register all resolvers just because an expression failed to resolve. **First identify which syntax category failed**, then enable the minimal required capability in a context bound to the specific consumer.

## 7. Proper Integration with Spring LDAP

Suppose the application reads a directory and uses `DirectoryExpressionEvaluator` in the service/response-formatting layer. The LDAP path uses a **mapper**, while the SpEL path uses a **resolver**:

```mermaid
sequenceDiagram
    participant S as DirectoryService
    participant T as LdapTemplate
    participant LDAP as LDAP server
    participant M as AttributesMapper
    participant E as DirectoryExpressionEvaluator
    S->>T: search(query, mapper)
    T->>LDAP: SearchRequest(base, scope, filter, attrs)
    LDAP-->>T: LDAP entries
    T->>M: mapFromAttributes(attrs)
    M-->>T: DirectoryCard
    T-->>S: List DirectoryCard
    S->>E: label(card)
    E->>E: Expression.getValue(context, card)
    E-->>S: String label
```

### 7.1. A Repository Dealing Strictly with LDAP

```java
import static org.springframework.ldap.query.LdapQueryBuilder.query;

import java.util.List;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;

public final class DirectoryCardRepository {
    private final LdapTemplate ldap;

    public DirectoryCardRepository(LdapTemplate ldap) {
        this.ldap = ldap;
    }

    public List<DirectoryCard> findByUid(String uid) {
        if (uid == null || uid.isBlank()) {
            throw new IllegalArgumentException("uid required");
        }

        LdapQuery request = query()
                .base("ou=People")
                .attributes("uid", "cn")
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid);

        AttributesMapper<DirectoryCard> mapper = attrs ->
                new DirectoryCard(
                        required(attrs, "uid"),
                        required(attrs, "cn"));

        return ldap.search(request, mapper);
    }

    private static String required(
            Attributes attrs, String name)
            throws NamingException {
        Attribute field = attrs.get(name);
        if (field == null || field.size() == 0) {
            throw new IllegalStateException(
                    "LDAP attribute not returned: " + name);
        }
        Object value = field.get();
        if (!(value instanceof String text)
                || text.isBlank()) {
            throw new IllegalStateException(
                    "Invalid LDAP attribute: " + name);
        }
        return text;
    }
}
```

In the code:

- `LdapTemplate.search(query, mapper)` is the API for **registering a mapper per LDAP call**. It does not use `MethodResolver`.
- `LdapQueryBuilder.where(...).is(uid)` escapes filter values in the LDAP context; never concatenate input directly into filters.
- `.attributes("uid","cn")` limits requested attributes. If absent from the result, distinguish projection, schema, ACLs, and data errors.
- If using a DN for lookup/modify, use `LdapNameBuilder` and `ContextSource.base` conventions; never take a DN string from an untrusted SpEL expression.
- Search returns `0, 1, or more entries`. UID uniqueness contracts must be verified by the service; do not blindly grab the first element and return the wrong person.

### 7.2. Service Combining Repository and Evaluator

```java
import java.util.List;

record DirectoryCardResponse(
        String uid, String label) {}

public final class DirectoryCardService {
    private final DirectoryCardRepository repository;
    private final DirectoryRuleEngine ruleEngine;

    public DirectoryCardService(
            DirectoryCardRepository repository,
            DirectoryRuleEngine ruleEngine) {
        this.repository = repository;
        this.ruleEngine = ruleEngine;
    }

    public List<DirectoryCardResponse> findCards(String uid) {
        // The application must verify caller permissions before this operation.
        return repository.findByUid(uid).stream()
                .map(card -> new DirectoryCardResponse(
                        card.uid(), ruleEngine.renderLabel(card)))
                .toList();
    }
}
```

**Responsibilities are clearly separated:**

1. Repository handles LDAP queries, mapping, and directory errors.
2. Rule engine handles **developer-controlled** expressions and its own resolvers.
3. Application service/controller handles authorization, selecting only permitted response fields, entry limits, and HTTP contracts.
4. LDAP server enforces actual read permissions via **bind identity/ACLs**.

**Avoid:** calling LDAP searches from `MethodExecutor.execute()` per row, or letting `CardLabelResolver` hold an `LdapTemplate` to fetch any arbitrary attribute requested by an expression. That design breeds **N+1 LDAP queries** and makes scope, permissions, and timeouts hard to control.

### 7.3. When Data Needs the DN Instead of Just Attributes

If business logic requires the entry's DN, use `ContextMapper<T>`/`DirContextOperations` at the repository layer, for example:

```java
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;

ContextMapper<String> dnMapper = raw ->
        ((DirContextOperations) raw).getDn().toString();
```

`DirContextOperations.getDn()` typically returns a DN **relative** to the `ContextSource` base, not an arbitrary identifier safe to expose to browsers. `ContextMapper` receives the adapter created by `DefaultDirObjectFactory`; if a custom factory is used, verify the object is cast to the proper type.

Choosing `ContextMapper` **does not change** where `MethodResolver` must be registered: if you later evaluate expressions over the DTO, the resolver still belongs in the expression evaluator's `EvaluationContext`.

### 7.4. ODM and LdapClient Do Not Automatically Pick Up SpEL Resolvers

`LdapTemplate.find(..., Entry.class)` uses ODM metadata such as `@Entry`, `@Id`, `@Attribute`, and `@DnAttribute`. `LdapClient` offers a fluent API for LDAP operations and mapping depending on version. **No step automatically uses `CardLabelResolver`** unless the application explicitly organizes an expression evaluation step after fetching data.

When you see a “resolver” method in another library, check **its specific interface and consuming API**. Do not let similar names lead you to inject a Spring Expression resolver into an LDAP mapper or vice versa.

## 8. Designing EvaluationContext by Usage Scope

A system may have different kinds of expressions: directory display, administrative rules, batch job transformations. Those cases **do not necessarily share the same resolver set**.

| Scope | Root Object | Minimal Resolver/Accessor | Should Use StandardEvaluationContext? |
| --- | --- | --- | --- |
| Read-only directory | Authorized `DirectoryCard` | `CardPropertyAccessor` + `CardLabelResolver` | Not needed |
| Mapping LDAP data to DTO | `Attributes` or `DirContextOperations` | `AttributesMapper` or `ContextMapper` | SpEL not needed |
| Profile edit form | Validated DTO/command | Explicit setters/validators; SpEL likely unnecessary | Avoid if input is untrusted |
| Fixed internal operational rules | Minimal DTO containing needed data | Contract-specific resolver | Only if full SpEL is needed and expressions are **trusted** |
| LDAP sync batch | Entity/DTO via mapper | Explicit mapping/transform service | SpEL not needed if plain Java is clear |
| Directory permission check | Actor + entry ID + field | Authorization service and LDAP ACLs | Do **not** use MethodResolver as an ACL |

### 8.1. Each Use Case Can Have Its Own Context Factory

Instead of one singleton `StandardEvaluationContext` loaded with uncontrolled resolvers, encapsulate configuration inside a per-use-case factory or evaluator:

```text
DirectoryCardService
  -> DirectoryRuleEngine
       -> SimpleEvaluationContext (CardPropertyAccessor, CardLabelResolver)

ProfileUpdateService
  -> Validation + authorization + explicit LDAP Modify
       -> No SpEL MethodResolver needed

InternalAdminRuleService (if any)
  -> Dedicated context for developer-managed expressions
       -> Reviewed and tested resolvers
```

Configuration objects can be reused within **the same privilege profile**, but **never store mutable actorId, tenantId, or LDAP passwords in a singleton resolver**. Request permission context must come from policies/contexts with appropriate lifecycles; it is usually safer when authorization executes **before the DTO ever reaches the evaluator**.

### 8.2. Do Not Reuse a Parsed Expression Across Privilege Levels

Spring Framework warns that a parsed `Expression` can cache resolved `PropertyAccessor`, `MethodExecutor`, `ConstructorExecutor`, and certain other access paths. Therefore:

**Avoid:**

```java
// Conceptual example you SHOULD NOT use across two security profiles.
Expression shared = parser.parseExpression("label()");

shared.getValue(adminEvaluationContext, adminRoot);
shared.getValue(viewerEvaluationContext, viewerRoot);
```

When two contexts have different **security implications**, Spring Framework does not support reusing a single parsed expression instance in this way; caches populated during a privileged evaluation could be reused in a restricted context. Even for the same expression string, **parse separate `Expression` instances per security profile**.

You can cache the same expression instance across multiple root objects and contexts **with equivalent configuration and the same trust level**. Do not interpret this as banning all caching; the rule is never to cross **privilege boundaries**.

### 8.3. Do Not Evaluate SpEL Expressions from Untrusted Sources

`SimpleEvaluationContext` restricts many SpEL features, yet Spring Framework emphasizes it is **not a complete sandbox**. Methods or getters can carry side effects, and root objects can hold sensitive services/connections.

**Forbidden pattern:**

```java
// Unsafe: raw expression sent by an HTTP client.
String expressionText = request.getParameter("expression");
Object result = new SpelExpressionParser()
        .parseExpression(expressionText)
        .getValue(standardEvaluationContext, rootObject);
```

If an API lets users choose a display field, accept only an **enum or allowlisted token**, for example:

```java
enum CardDisplayField {
    UID, DISPLAY_NAME, LABEL
}

public final class CardFieldSelector {
    private CardFieldSelector() {}

    public static String selectField(
            CardDisplayField requested, DirectoryCard card,
            DirectoryRuleEngine rules) {
        return switch (requested) {
            case UID -> card.uid();
            case DISPLAY_NAME -> card.displayName();
            case LABEL -> rules.renderLabel(card);
        };
    }
}
```

Here Spring Expression only runs the **developer-created `label()` expression**. Clients select an enum validated by the API and cannot inject arbitrary SpEL syntax. In fact, if the computation is trivial, you can omit SpEL altogether and compute the label in Java.

### 8.4. Do Not Pass DirContextOperations as the Root Object

`DirContextOperations` and `DirContextAdapter` expose methods like `getStringAttribute()`, `setAttributeValue()`, and DN information. Passing them as the root to a reflection-enabled `StandardEvaluationContext` dramatically widens the access surface:

```text
Avoid:
LDAP adapter -> StandardEvaluationContext -> user-supplied expression

Prefer:
LDAP adapter -> mapper -> DirectoryCard DTO
                         -> narrow context + trusted expression
                         -> permitted display string
```

A constrained custom resolver does not make `StandardEvaluationContext` completely safe, especially if the root object holds references to services, connections, or credentials.

## 9. Real-World Permission Boundaries in LDAP and the Application

`CardLabelResolver` can return a string for any `DirectoryCard`. It **does not know** who the caller is, whether they are allowed to read this entry, or whether `cn` is hidden by an LDAP ACL.

### 9.1. Authorization Has Two Layers

```text
HTTP caller + tenant
  -> Application authorization: which entries may be searched?
  -> LdapTemplate + ContextSource identity:
       LDAP server ACL: which DNs/attributes may be read?
  -> AttributesMapper -> DirectoryCard (needed fields only)
  -> DirectoryRuleEngine (per-use-case resolver)
  -> Controlled HTTP response
```

Just because `svc-reader` is allowed to read `cn` for all employees does not mean every HTTP caller is allowed to view the entire directory. The service must verify actor/tenant/scope and constrain queries.

If `cn` is hidden by an ACL, the mapper may receive incomplete data. **Never use a resolver to re-query using a higher-privilege account** or disguise errors as empty names. Address the actual cause: projection, ACLs, entry/schema, or mapping.

### 9.2. Filters, DNs, and Resolvers Must Match Their Contexts

When building a search from input:

```java
// Prefer:
var filterQuery = query()
        .base("ou=People")
        .where("uid").is(userSuppliedUid);

// Avoid concatenating filters from unescaped input:
String unsafeFilter = "(uid=" + userSuppliedUid + ")";
```

`LdapQueryBuilder` handles **LDAP filter values**; `LdapNameBuilder` handles **DNs/RDNs**. These are different syntaxes (RFC 4515 and RFC 4514). `MethodResolver` replaces neither builder; nor does a narrow method at the SpEL layer fix LDAP filter injection at the repository layer.

If business logic needs `update()` or `modifyAttributes()`, perform it through a **dedicated authorized service**. Never let `CardLabelResolver` or a display expression trigger LDAP writes.

### 9.3. TLS, Pooling, and Timeouts Still Belong to ContextSource

Illustrative Spring Boot LDAP configuration:

```properties
spring.ldap.urls=ldaps://ldap.example.org:636
spring.ldap.base=dc=example,dc=org
spring.ldap.username=cn=svc-reader,ou=Services,dc=example,dc=org
spring.ldap.password=${LDAP_BIND_PASSWORD}
```

Never place real credentials in documentation or source code; load them from a secret manager or protected environment variables. Use **LDAPS or StartTLS with certificate/hostname verification**. Pooling and connect/read timeouts are managed at the LDAP client/context infrastructure layer, **not in SpEL's EvaluationContext**.

If an LDAP search times out, that failure **must not be turned into** “resolver could not find method.” If SpEL fails to resolve a method, the fault lies in **expression/context configuration**; if LDAP fails to return entries/attributes due to schema/ACL/network issues, the fault lies in **repository/connection**. Layer-accurate error classification enables proper handling and operations.

### 9.4. Logs/Metrics: Record Only Necessary Information

Never log raw LDAP passwords, full attribute sets, LDAP cookies, root objects containing sensitive data, or untrusted expressions. You may record:

```text
event=EXPRESSION_EVALUATION
evaluator=directory-card
expressionId=LABEL_V1
resolver=CardLabelResolver
status=SUCCESS

event=LDAP_SEARCH
operation=SEARCH_PEOPLE
status=TIMEOUT
```

In a protected audit layer, actor/entry IDs may be logged per policy, but avoid placing UIDs/DNs into metric labels because they inflate cardinality and leak information. Keep a trace ID to correlate an **LDAP operation** with **expression evaluation** during incident analysis without conflating the two error sources.

## 10. Troubleshooting: Misregistered or Broken Resolver?

| Symptom | Common Cause | How to Check and Fix |
| --- | --- | --- |
| Expression `label()` cannot find method | `EvaluationContext` containing the resolver was not passed to `getValue()` | Verify the exact context instance at the evaluation site |
| `CardLabelResolver` bean exists, yet SpEL never calls it | A Spring Bean does not automatically become a global MethodResolver | Inject it into the evaluator and call `withMethodResolvers(...)` |
| `resolve()` returns `null`, yet an unexpected method still runs | `ReflectiveMethodResolver`/another resolver remains present | Check `getMethodResolvers()`, use a narrow context |
| Used `setMethodResolvers()`, yet properties can still be read | Method resolution is separate from property access | Inspect and restrict `getPropertyAccessors()` separately |
| SpEL cannot read `displayName` | `PropertyAccessor` not registered or wrong property name | Use `forPropertyAccessors(...)`, check target class |
| `getValue(context, root)` still returns old root's data | Executor cached/captured target in `resolve()` | Use the runtime `target` parameter inside `execute()` |
| Wrong method overload selected | Failed to check `argumentTypes` or conversions | Match name, parameter count, and parameter types explicitly |
| With Standard context, non-allowlisted methods are still callable | Added a resolver while keeping default reflection | Re-evaluate needing Standard; use Simple where suitable |
| `@service` fails | No `BeanResolver`, or using Simple context | Do not enable bean access except for trusted internal use cases |
| `LdapTemplate.search()` returns wrong DTO | Mapper, filter, projection, or schema/ACL bug | Fix `AttributesMapper`/`ContextMapper`, not the SpEL resolver |
| LDAP access denied | Bind account/ACL lacks permission | Check bind identity and server ACLs |
| TLS handshake error | Certificate, truststore, hostname, or endpoint issue | Fix TLS; never downgrade to plaintext LDAP |
| Request sees another user's results | Missing authorization, or tenant/request state leak | Enforce application authorization; avoid mutable singleton resolvers |
| Viewer expression reuses admin cache/result | Shared `Expression` across security profiles | Parse separate instances per profile |
| Expressions trigger excessive LDAP queries | Resolver calls repository/network per row | Batch map first, keep DTO resolver pure |

### 10.1. Four Debugging Questions in Order

When an expression is syntactically valid but the resolver is not invoked, check:

1. **Who evaluates?** Which code calls `getValue()` or `setValue()`? Does it pass an `EvaluationContext` or call an overload without a context?
2. **Which context?** Does the exact instance passed in have `CardLabelResolver` and `CardPropertyAccessor`? Was a new `StandardEvaluationContext` created after configuring another context?
3. **Which syntax?** `label()` is a method invocation; `displayName` is a property. A `MethodResolver` does not substitute for a `PropertyAccessor`.
4. **Which target?** Is the root object a `DirectoryCard`? Are the method name and argument types permitted by the resolver? Is code capturing an old target inside the executor?

Only after resolving these four questions should you investigate the LDAP layer. Do not see an empty person name and assume “MethodResolver is unregistered” if the LDAP query never returned `cn`.

### 10.2. Returning Errors at the Right Layer

A service can categorize failures:

| Layer | Example | Response Handling |
| --- | --- | --- |
| HTTP input | Invalid UID or enum field | Validation error |
| Application authorization | Caller not permitted to view entry | Forbidden or not-found per disclosure policy |
| LDAP search | No matching entries | Valid empty result if search succeeded |
| LDAP infrastructure | Connection timeout, TLS failure | Dependency error; do not return “user not found” |
| LDAP schema/ACL | Missing attribute, restricted access | Classify error and enforce data contract |
| LDAP mapping | DTO missing required field | Data/mapping error; do not escalate to admin credentials |
| SpEL configuration | `label()` fails to resolve | Programming/evaluator configuration bug |
| SpEL runtime | MethodExecutor rejects target/arguments | Expression contract error; do not convert into an LDAP error |

In logs, record the operation ID/correlation ID, error category, and evaluator ID. Do not log raw untrusted expression inputs or `Attributes` that the application service is not authorized to disclose.

## 11. Unit Tests: Proper Registration and Locking Out Unintended Resolvers

The examples use JUnit 5 with Java 17+ and the `DirectoryCard`, `CardLabelResolver`, `CardPropertyAccessor`, and `DirectoryRuleEngine` classes shown earlier.

### 11.1. Testing That the Evaluator Has the Right Resolver

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class DirectoryRuleEngineTest {
    private final DirectoryRuleEngine engine =
            new DirectoryRuleEngine(
                    new CardLabelResolver(),
                    new CardPropertyAccessor());

    @Test
    void registeredResolverFormatsDifferentRootObjects() {
        DirectoryCard a = new DirectoryCard("lan", "Lan Nguyen");
        DirectoryCard b = new DirectoryCard("mai", "Mai Tran");

        assertEquals("lan — Lan Nguyen", engine.renderLabel(a));
        assertEquals("mai — Mai Tran", engine.renderLabel(b));
    }
}
```

Testing with **two different root objects** is critical because SpEL can cache `MethodExecutor`. If a resolver accidentally captures the first instance inside `resolve()`, the second evaluation may return the first person's data — a severe bug when handling directories and multiple users/tenants.

### 11.2. Testing That the Resolver Rejects Unrecognized Methods

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.core.convert.TypeDescriptor;
import org.springframework.expression.MethodExecutor;

class CardLabelResolverTest {

    @Test
    void resolvesOnlyLabelWithoutArguments() throws Exception {
        CardLabelResolver resolver = new CardLabelResolver();
        DirectoryCard card = new DirectoryCard("lan", "Lan Nguyen");

        MethodExecutor allowed =
                resolver.resolve(null, card, "label", List.of());

        assertNotNull(allowed);
        assertEquals("lan — Lan Nguyen",
                allowed.execute(null, card).getValue());

        assertNull(resolver.resolve(
                null, card, "uid", List.of()));
        assertNull(resolver.resolve(
                null, "not-a-card", "label", List.of()));
        assertNull(resolver.resolve(
                null, card, "label",
                List.of(TypeDescriptor.valueOf(String.class))));
    }
}
```

Passing `null` for `EvaluationContext` in this direct unit test is fine because the sample resolver **does not use the context** to determine the outcome. For resolvers that inspect the context, pass a real instance and test the full contract.

**Do not infer from `resolve()==null` that a method is forbidden across all SpEL contexts.** This unit test checks only a single resolver; a full context test is needed to catch fallbacks.

### 11.3. Testing That SimpleEvaluationContext Blocks Fallbacks

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.expression.EvaluationException;
import org.springframework.expression.spel.standard.SpelExpressionParser;
import org.springframework.expression.spel.support.SimpleEvaluationContext;

class LimitedContextTest {
    private final SpelExpressionParser parser =
            new SpelExpressionParser();
    private final SimpleEvaluationContext context =
            SimpleEvaluationContext
                    .forPropertyAccessors(new CardPropertyAccessor())
                    .withMethodResolvers(new CardLabelResolver())
                    .withAssignmentDisabled()
                    .build();

    @Test
    void onlyRegisteredMethodIsResolvable() {
        DirectoryCard card = new DirectoryCard(
                "lan", "Lan Nguyen");

        assertEquals("lan — Lan Nguyen",
                parser.parseExpression("label()")
                        .getValue(context, card, String.class));

        assertThrows(EvaluationException.class,
                () -> parser.parseExpression("uid()")
                        .getValue(context, card));
    }

    @Test
    void onlyAllowedPropertyIsReadable() {
        DirectoryCard card = new DirectoryCard(
                "lan", "Lan Nguyen");

        assertEquals("Lan Nguyen",
                parser.parseExpression("displayName")
                        .getValue(context, card, String.class));

        assertThrows(EvaluationException.class,
                () -> parser.parseExpression("class")
                        .getValue(context, card));
    }

    @Test
    void assignmentsAreDisabled() {
        DirectoryCard card = new DirectoryCard(
                "lan", "Lan Nguyen");

        assertThrows(EvaluationException.class,
                () -> parser.parseExpression("displayName")
                        .setValue(context, card, "Another name"));
    }
}
```

The `DirectoryCard` record has a Java method `uid()`, yet in a context configured **solely with the custom MethodResolver** for `label()`, the expression `uid()` cannot be resolved as a method invocation. The property `uid` remains readable via `CardPropertyAccessor` if the application uses the corresponding property expression.

### 11.4. Testing add vs. set on StandardEvaluationContext

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.expression.EvaluationException;
import org.springframework.expression.spel.standard.SpelExpressionParser;
import org.springframework.expression.spel.support.StandardEvaluationContext;

class StandardContextRegistrationTest {
    private final SpelExpressionParser parser =
            new SpelExpressionParser();

    @Test
    void addingResolverDoesNotRemoveReflectionFallback() {
        StandardEvaluationContext context =
                new StandardEvaluationContext();
        context.addMethodResolver(new CardLabelResolver());

        DirectoryCard card = new DirectoryCard("lan", "Lan");

        // Method uid() exists on the record, so reflection can still invoke it.
        assertEquals("lan",
                parser.parseExpression("uid()")
                        .getValue(context, card, String.class));
    }

    @Test
    void replacingResolversDoesNotProvideReflectionFallback() {
        StandardEvaluationContext context =
                new StandardEvaluationContext();
        context.setMethodResolvers(
                List.of(new CardLabelResolver()));

        DirectoryCard card = new DirectoryCard("lan", "Lan");
        assertThrows(EvaluationException.class,
                () -> parser.parseExpression("uid()")
                        .getValue(context, card));
    }
}
```

**Scope of conclusion:** These tests demonstrate the difference in **method resolution** between the two contexts; they **do not prove** that `StandardEvaluationContext` with `setMethodResolvers` is safe for user-supplied expressions. Other features of full SpEL remain active.

### 11.5. Testing Spring Bean Configuration Using the Real Resolver

If the service uses `@Configuration/@Bean` from Section 5, you can write a test running a Spring context:

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.context.annotation.AnnotationConfigApplicationContext;

class DirectoryBeanConfigTest {
    @Test
    void beanIsInjectedIntoEvaluator() {
        try (var application = new AnnotationConfigApplicationContext(
                DirectoryExpressionConfig.class)) {
            DirectoryRuleEngine engine =
                    application.getBean(DirectoryRuleEngine.class);
            assertEquals("lan — Lan Nguyen",
                    engine.renderLabel(
                            new DirectoryCard("lan", "Lan Nguyen")));
        }
    }
}
```

This Spring bean test requires `spring-context` and a suitable JUnit dependency; `spring-test` is not required for manually instantiating `AnnotationConfigApplicationContext` as above. In this structure, `DirectoryExpressionConfig` wires `DirectoryRuleEngine` and the resolvers via constructor injection, proving without an LDAP server that the resolver is connected to the right evaluator.

## 12. Integration Testing: From LDAP to an Evaluator Actually Using the Resolver

Unit tests confirm SpEL configuration is valid, but do not verify that:

- The query uses the right `ContextSource.base`, filter, scope, and attribute projection.
- The LDAP server holds valid data and the service account is allowed to read `uid/cn`.
- LDAP TLS/truststore, bind identity, and connection timeouts work.
- HTTP callers cannot view entries outside their tenant or authorization scope.
- Runtime actually calls the injected `DirectoryRuleEngine` rather than creating another `StandardEvaluationContext` and forgetting to configure it.

Therefore, you must test **end-to-end** against a test directory with realistic schema and ACLs.

### 12.1. Preparing Fixtures

```text
dc=example,dc=org
└── ou=People
    ├── uid=lan  (cn=Lan Nguyen, sn=Nguyen)
    └── uid=mai  (cn=Mai Tran, sn=Tran)
```

Start the app with `DirectoryCardRepository`, `DirectoryCardService`, and `DirectoryExpressionConfig` wired properly, a read-only service account, and an endpoint for callers authorized to query `ou=People`.

### 12.2. Integration Test Matrix

| Case ID | Scenario | Expected Outcome |
| --- | --- | --- |
| **REG-01** | App initializes `DirectoryExpressionConfig` | `DirectoryRuleEngine` bean actually receives the injected resolver |
| **REG-02** | LDAP finds `uid=lan` | DTO contains `lan` and `Lan Nguyen` |
| **REG-03** | Service runs `renderLabel(card)` | Response label is `lan — Lan Nguyen` |
| **REG-04** | A resolver bean is registered in Spring, but another evaluator does not use it | Do not expect the method to resolve on that other evaluator |
| **REG-05** | `label()` evaluated in the configured Simple context | Succeeds |
| **REG-06** | `uid()` invoked as a method on the narrow Simple context | Rejected (no matching resolver) |
| **REG-07** | `uid` read as a property via the custom accessor | Succeeds |
| **REG-08** | Expression attempts to read `class` | Rejected by the configured custom accessor |
| **REG-09** | Expression attempts assignment to `displayName` | Rejected per read-only/assignment policy |
| **REG-10** | `StandardEvaluationContext.addMethodResolver(...)` | Test proves reflection fallback may still exist |
| **REG-11** | `StandardEvaluationContext.setMethodResolvers(...)` | Methods outside configured resolvers are not resolved via another method resolver |
| **REG-12** | `StandardEvaluationContext.setPropertyAccessors(...)` | Default property accessors are replaced per contract |
| **REG-13** | Client sends a field name not in the allowlist | API returns validation error; does not parse SpEL |
| **REG-14** | Client sends a raw SpEL string | API does not pass it to `parseExpression()` |
| **REG-15** | Two different DTO roots evaluated with the same expression in the same profile | Resolver/executor does not reuse the previous person's data |
| **REG-16** | Contexts with different privilege levels have separate parsed expressions | No cached executor shared between admin/viewer |
| **REG-17** | LDAP account not permitted to read `cn` | Mapper reports missing data/permission per contract; does not escalate privilege |
| **REG-18** | LDAP search succeeds with zero entries | Service handles empty set; does not treat as a method resolver error |
| **REG-19** | LDAP server times out | Reports dependency error; does not return empty directory as full success |
| **REG-20** | Untrusted LDAPS certificate | Connection fails; does not downgrade |
| **REG-21** | Caller-supplied UID contains filter characters such as `*` | Filter builder escapes value; does not unintentionally widen search |
| **REG-22** | Cross-tenant caller tries to query another tenant's DN/UID | Blocked by application authorization |
| **REG-23** | Read-only service account attempts Modify | Rejected by LDAP server ACL |
| **REG-24** | Batch processing 500 DTOs | No extra LDAP search issued per `label()` call |
| **REG-25** | Two concurrent HTTP requests | No mixing of root/actor/tenant and no context leaks |
| **REG-26** | Resolver bean omitted from evaluator injection | Test catches misconfiguration instead of silently falling back |

**Run only against authorized test OUs/data.** Specialized cases, such as testing ACL denials or TLS errors, require administrator-created fixture accounts/certificates; never weaken security or break production permissions just to make tests PASS.

### 12.3. Verifying LDAP Data with ldapsearch

When cross-checking a mapper, run the LDAP CLI tool with the same server, identity, base/scope, and permissions:

```bash
ldapsearch -LLL -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=svc-reader,ou=Services,dc=example,dc=org" -W \
  -b "ou=People,dc=example,dc=org" -s sub \
  "(&(objectClass=inetOrgPerson)(uid=lan))" \
  uid cn
```

`-W` prompts for the password interactively. Trust the server certificate and verify hostname matching; do not disable TLS verification. If `ldapsearch` returns `uid/cn` while the repository does not, verify **the same LDAP endpoint/replica**, bind identity, filter, and requested attribute list before blaming the SpEL resolver.

### 12.4. Proving the Resolver Does Not Cause N+1 Queries

Integration tests can use spies/instrumentation on the repository:

1. Execute a search to fetch 100 DTOs in **one or a known number of LDAP requests**.
2. Call `DirectoryRuleEngine.renderLabel()` across all 100 DTOs.
3. Verify the LDAP call count **does not increase** during formatting, because the resolver only operates on Java DTOs.
4. Measure latency and memory; never allow the resolver to open network connections or retain LDAP contexts across requests.

If display requirements need additional data such as group membership, design a separate batch query or projection at the service layer consistent with permissions and cost — do not embed LDAP searches inside `MethodExecutor.execute()` per row.

## 13. Checklist for Registering a Resolver in the Right Place

Before approving a pull request containing a custom resolver, check:

| Question | PASS Criterion |
| --- | --- |
| **Which API does the resolver belong to?** | Clearly distinguishes `MethodResolver`/`BeanResolver` from LDAP mappers/contexts |
| **Who creates the EvaluationContext?** | Consuming code or framework is explicitly identified |
| **Who calls getValue()?** | Call uses the exact registered context |
| **Any false auto-registration?** | Does not confuse Spring `@Component/@Bean` with SpEL registration |
| **Is the custom resolver narrow?** | Matches target type, method name, argument types, and re-checks on execute |
| **Are there fallback resolvers?** | No reflection/bean/method paths outside policy |
| **Is a matching property accessor present?** | Properties and methods are configured under the right mechanisms |
| **Are expressions trusted?** | Only developer-configured expressions; client inputs are enums/allowlists |
| **Any cross-privilege caching?** | Expression instances separated per security profile |
| **Is the root object safe?** | Narrow DTO containing no repository/connection/password |
| **Are application/LDAP permissions enforced?** | AuthN/AuthZ and LDAP ACLs verified independently |
| **Are queries bounded?** | Correct base/scope/filter/attributes and bounded result counts |
| **Is infrastructure managed?** | TLS, bind identity, pooling, and timeouts handled at ContextSource |
| **Are negative tests present?** | Non-allowlisted methods/properties are genuinely rejected |
| **Are integration tests present?** | Path LDAP → mapper → evaluator → response is verified |

### 13.1. Quick Decision Workflow

```mermaid
flowchart TD
    A["What needs extending?"] --> B{"Fetching LDAP data or calling a SpEL method?"}
    B -->|LDAP attributes -> DTO| C["AttributesMapper or ContextMapper"]
    B -->|Evaluating a method in an expression| D{"Is the expression trusted?"}
    D -->|No| E["Do not run SpEL; use enum/allowlist + Java"]
    D -->|Yes| F{"Need full SpEL?"}
    F -->|No| G["SimpleEvaluationContext + custom resolver"]
    F -->|Yes, internal| H["Dedicated StandardEvaluationContext"]
    G --> I["Register in the context used by the evaluator"]
    H --> I
    I --> J["Verify fallbacks, root, cache, permissions, and tests"]
    C --> K["Keep mapper separate from expressions"]
    K --> J
```

The central decision is not **“which package should the resolver class live in?”**, but **“which component owns the exact evaluation context used for this expression?”**. For LDAP mappers, the corresponding question is **“which `search/lookup/find` call consumes the callback or ODM metadata?”**.

## 14. Capstone Exercise: Resolver for a Directory Screen

**Context:** A Spring LDAP application reads employees in `ou=People,dc=example,dc=org`. The UI displays employee UIDs and names. Developers want to reuse a `label()` formatter in **internal** configuration expressions. HTTP users may select only one of three values: `UID`, `DISPLAY_NAME`, `LABEL`; they **cannot** submit raw SpEL.

### Part A — Define the Right Boundaries

1. Draw a diagram distinguishing `ContextSource`, `LdapTemplate`, `AttributesMapper`, `DirectoryCard`, `MethodResolver`, and `EvaluationContext`.
2. Explain why `@Component CardLabelResolver` does not automatically register itself into any `SpelExpressionParser` or `LdapTemplate`.
3. Identify whether `label()` is handled by `MethodResolver` or `PropertyAccessor`, and which component handles `displayName`.
4. Propose a root DTO containing no LDAP DNs, passwords, or connections.
5. Write an authorization policy defining who can view which entries and fields, independent of SpEL.

### Part B — Implement the Resolver and Registration Site

6. Create `CardLabelResolver implements MethodResolver` accepting only target `DirectoryCard`, method `label`, and **zero arguments**.
7. Return a `MethodExecutor` producing `uid + " — " + displayName` without calling LDAP.
8. Inside `MethodExecutor.execute()`, use the target passed at execution time; do not capture the first DTO in a closure.
9. Create `CardPropertyAccessor` reading only `uid` and `displayName`, with writing disabled.
10. Build `SimpleEvaluationContext.forPropertyAccessors(...).withMethodResolvers(...).withAssignmentDisabled().build()`.
11. Use `SpelExpressionParser` to parse constant `label()` and `displayName`, invoking `getValue(context, card)` inside an explicit evaluator.
12. Create a Spring `@Configuration/@Bean` setup injecting the resolver/accessor into **the evaluator itself**, rather than declaring orphan beans.

### Part C — Compare Registration Methods

13. Try `StandardEvaluationContext.addMethodResolver(new CardLabelResolver())`; demonstrate that `ReflectiveMethodResolver` can still execute.
14. Try `setMethodResolvers(List.of(new CardLabelResolver()))`; observe the difference between **appending** and **replacing**.
15. Repeat the same comparison with `addPropertyAccessor()` and `setPropertyAccessors()`.
16. Explain why even after replacing method resolvers, `StandardEvaluationContext` is still not a sandbox for untrusted expressions.
17. Never share parsed `Expression` instances between viewer/admin evaluation contexts with different privilege levels.

### Part D — Spring LDAP Integration

18. Write `DirectoryCardRepository` finding `inetOrgPerson` by UID with `LdapQueryBuilder`, requesting only `uid,cn`.
19. Use `AttributesMapper<DirectoryCard>` to build DTOs. If the DN is needed, design a separate `ContextMapper<T>` in the repository.
20. Create `DirectoryCardService` combining the repository and evaluator. The formatting path must issue no additional LDAP requests.
21. Accept the `CardDisplayField` enum from HTTP; never evaluate arbitrary client-supplied expressions.
22. Ensure `ContextSource` reads only permitted data over verified LDAPS/StartTLS; application policy still blocks unauthorized entries.

### Part E — Testing

23. Unit test two distinct root DTOs with the same resolver to detect target-capturing cache bugs.
24. Unit test that `uid()` method and `class` property are blocked in the narrow context.
25. Unit test that the Spring bean wiring injects a real `DirectoryRuleEngine` that actually uses the resolver.
26. Integration test with LDAP fixtures, ACLs, special filter inputs, and invalid TLS certificates.
27. Count search invocations when formatting 100/500 DTOs; formatting must not trigger N+1 LDAP queries.
28. Document where the resolver is registered and the security rules so another team does not accidentally add `ReflectiveMethodResolver` or `BeanFactoryResolver`.

### Acceptance Criteria

| Category | Evidence |
| --- | --- |
| **Registered in the right place** | `DirectoryRuleEngine` uses a context containing `CardLabelResolver` |
| **Right API type** | `MethodResolver` for `label()`, `PropertyAccessor` for `displayName` |
| **No false auto-registration** | Spring `@Bean` only creates instances; evaluator injects and registers them |
| **No fallback** | Narrow context rejects methods outside the allowlist |
| **Safe caching** | Two distinct roots never leak each other's data |
| **Clean LDAP boundary** | `AttributesMapper` processes entries before the resolver runs |
| **Security** | No raw user SpEL; narrow DTO, AuthN/AuthZ, and LDAP ACLs |
| **Operations** | TLS, timeouts, pooling, LDAP errors, and SpEL errors are cleanly separated |
| **Testing** | Negative tests, JUnit, and suitable integration tests |

## 15. Knowledge Self-Check

**1. Does annotating a `MethodResolver` with `@Component` make `SpelExpressionParser` use it automatically?**

No. `@Component` lets the Spring container manage the resolver bean. You must attach the instance to the `EvaluationContext` that the evaluator actually passes to `getValue()`.

**2. For the `label()` expression, where is the right place to register the resolver?**

In the `EvaluationContext` serving the `label()` evaluation — for instance, the `SimpleEvaluationContext` inside `DirectoryRuleEngine`.

**3. Does `LdapTemplate.search(query, mapper)` use `MethodResolver`?**

No. That API uses `AttributesMapper` or `ContextMapper` to turn LDAP data into Java objects. `MethodResolver` only participates when the application runs a separate SpEL evaluation step.

**4. Does `addMethodResolver()` automatically remove `StandardEvaluationContext`'s default `ReflectiveMethodResolver`?**

No. It appends the resolver. To replace the list, use `setMethodResolvers()`, and remember that the Standard context retains other capabilities not disabled by replacing method resolvers.

**5. Does `PropertyAccessor` handle the `label()` expression?**

No. `label()` is a method invocation. `PropertyAccessor` handles property access such as `displayName`.

**6. Why does returning `null` from a custom resolver for `uid()` not guarantee the method is blocked?**

Because the context may have other resolvers registered, such as a reflection-based resolver. To ensure a method cannot be invoked through expressions, control the entire set of resolvers.

**7. Why shouldn't `MethodExecutor` capture `DirectoryCard` inside `resolve()`?**

Because the executor may be cached. When evaluating a different root, it could keep returning the old root's data if the closure captured the initial target. Always use the `target` parameter of `execute()`.

**8. Does `SimpleEvaluationContext` make it safe to evaluate arbitrary SpEL from HTTP users?**

No. Spring warns that it narrows language scope on a best-effort basis and is not a sandbox. Accept an enum/allowlist and run specific developer-managed computations instead.

**9. Can the same parsed `Expression` be reused between admin and viewer contexts?**

You should not if the two contexts have **different security implications**. Spring Framework warns that cached accessors/executors from a broader-privilege context can affect evaluations in a restricted context. Parse separate instances per profile.

**10. When accessing a Spring bean via `@beanName`, do you use `MethodResolver` or `BeanResolver`?**

`BeanResolver`. Configure it only in a trusted internal context when genuinely needed, since it can expose access to sensitive Spring beans.

**11. Does `SimpleEvaluationContext.withInstanceMethods()` mean only safe methods can be called?**

No. Instance methods can still cause side effects. For a narrow use case, use a custom `MethodResolver` limited to the exact allowed methods.

**12. If SpEL displays an empty name, should you fix `MethodResolver` or `AttributesMapper` first?**

Identify the failing layer first. If the LDAP query did not return `cn` due to projection/ACL or a mapper bug, fix the repository/mapping. If the DTO is correct but `label()` fails to resolve, inspect `EvaluationContext` and resolver configuration.

**13. Is LDAP's `ContextSource` the same as SpEL's `EvaluationContext`?**

No. `ContextSource` manages creating LDAP `DirContext`/connections, whereas `EvaluationContext` manages resolving properties/methods/types/beans while evaluating expressions.

**14. Why shouldn't `MethodExecutor` execute an LDAP search every time a label is rendered?**

Because it causes N+1 queries, slows down the application, complicates permission checks, and masks infrastructure errors. Read/map data up front in the repository, then run pure computations on the DTO.

**15. Does a properly running resolver prove the caller is authorized to read an entry?**

No. It only proves the expression was processed. Caller rights are determined by application authorization; LDAP operational rights are determined by bind identity and server ACLs.

**16. If another Spring subsystem creates its own `EvaluationContext`, will it automatically use this resolver?**

Never assume so. Check **that subsystem's own extension/configuration point** to verify whether it uses a context you supply. Never register resolvers in the application context assuming global effect.

## Summary

**Registering a resolver in the right place** means:

```text
Spring Expression Resolver
    -> EvaluationContext for the right use case
       -> Expression.getValue(context, root)

Spring LDAP Mapper
    -> LdapTemplate.search(query, mapper)
       -> LDAP entry -> DTO

Spring LDAP ContextSource
    -> Connection configuration, bind identity, TLS/pooling
       -> LDAP server ACLs and schema
```

For formatting expressions over directory DTOs, use `SimpleEvaluationContext.forPropertyAccessors(...).withMethodResolvers(...)` with only **developer-controlled** expressions. If you must use `StandardEvaluationContext` for internal tasks, understand the difference between `addMethodResolver()` and `setMethodResolvers()`, and lock down reflection, property/bean/constructor access, and fallback paths.

**Core rule:** Spring Beans only help own and inject a resolver; **the exact context at the evaluation site** is what brings the resolver into play. Resolvers do not replace `AttributesMapper`, `ContextMapper`, LDAP schemas, authorization, ACLs, TLS, or data access bounds. Test the real path from directory to DTO and expression, including **rejection cases**.

### References

- **Spring Framework Reference — EvaluationContext and Security Considerations**: https://docs.spring.io/spring-framework/reference/core/expressions/evaluation.html.
- **Spring Framework Javadoc — MethodResolver**: https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/expression/MethodResolver.html.
- **Spring Framework Javadoc — MethodExecutor**: https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/expression/MethodExecutor.html.
- **Spring Framework Javadoc — PropertyAccessor**: https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/expression/PropertyAccessor.html.
- **Spring Framework Javadoc — SimpleEvaluationContext**: https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/expression/spel/support/SimpleEvaluationContext.html.
- **Spring Framework Javadoc — SimpleEvaluationContext.Builder**: https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/expression/spel/support/SimpleEvaluationContext.Builder.html.
- **Spring Framework Javadoc — StandardEvaluationContext**: https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/expression/spel/support/StandardEvaluationContext.html.
- **Spring Framework Javadoc — ReflectiveMethodResolver**: https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/expression/spel/support/ReflectiveMethodResolver.html.
- **Spring LDAP Javadoc — ContextMapper and AttributesMapper**: https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/ContextMapper.html and https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/AttributesMapper.html.
- **Spring LDAP Javadoc — LdapTemplate**: https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html.
- **Spring LDAP Reference — ODM**: https://docs.spring.io/spring-ldap/reference/odm.html.
- **Spring LDAP Reference — DirContextAdapter**: https://docs.spring.io/spring-ldap/reference/dirobjectfactory.html.
- **RFC 4511/4512 — LDAP Protocol and Directory Information Models**: https://www.rfc-editor.org/rfc/rfc4511 and https://www.rfc-editor.org/rfc/rfc4512.
- **RFC 4514/4515 — Distinguished Names and Search Filters**: https://www.rfc-editor.org/rfc/rfc4514 and https://www.rfc-editor.org/rfc/rfc4515.
