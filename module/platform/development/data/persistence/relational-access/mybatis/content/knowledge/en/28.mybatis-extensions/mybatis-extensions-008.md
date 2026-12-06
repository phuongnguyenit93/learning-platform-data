# Customizing Object Creation with ObjectFactory

When reading query results, MyBatis must instantiate Java objects before assigning column values to properties or gathering elements into collections. `ObjectFactory` is the extension point responsible for that instantiation step.

In most applications, the default factory is sufficient: instantiating DTOs with an appropriate constructor, creating `ArrayList` for `List`, and letting the mapping mechanism proceed. Only replace the factory when there is a shared instantiation rule that `resultMap` configuration, constructors, or DTO design cannot express cleanly.

This lesson covers the scope of `ObjectFactory`, extending `DefaultObjectFactory`, preserving constructor arguments and collections, and registering and testing in a MyBatis or Spring Boot application.

## 1. Object Creation Differs from Data Mapping

Consider the query:

```sql
SELECT id, order_code
FROM purchase_order
WHERE id = #{id}
```

And the result type:

```java
public class OrderView {
    private Long id;
    private String orderCode;

    public OrderView() {
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getOrderCode() {
        return orderCode;
    }

    public void setOrderCode(String orderCode) {
        this.orderCode = orderCode;
    }
}
```

With property-based mapping, the simple flow looks like:

```text
ResultSet
  -> MyBatis determines result type
  -> ObjectFactory instantiates OrderView
  -> MyBatis reads columns via matching TypeHandlers
  -> MyBatis sets id and orderCode
  -> places object into result
```

`ObjectFactory` answers the question “how do I create an instance of this type?”. It does not decide which property `order_code` maps to, does not bind `#{id}`, and does not select the TypeHandler for a column.

With constructor mapping, MyBatis reads the needed values first and passes the type and constructor arguments to the factory. The initialization flow changes, yet the factory's responsibility remains instantiating the object from the request it receives.

## 2. Distinguishing from Other Extension Points

| Requirement | Tool worth checking first |
|---|---|
| Mapping column names to properties | `resultMap`, SQL aliases, or name-mapping settings |
| Converting a JDBC value to a Java type | `TypeHandler` |
| Choosing a constructor and mapping constructor arguments | `<constructor>` in `resultMap` or suitable constructor mapping settings |
| Customizing property access of specialized objects | `ObjectWrapperFactory` and `ObjectWrapper` |
| Intercepting MyBatis execution activities | `Interceptor` plugin |
| Customizing DTO/collection instantiation | `ObjectFactory` |
| Providing repositories or services for business logic | Application dependency injection mechanism |

If `orderCode` is `null` due to mismatched column names, adding an `ObjectFactory` will not fix the root cause. If a JSON column needs conversion into a Java structure, `TypeHandler` is usually the proper layer.

Drawing this distinction prevents placing SQL, database access, or business logic inside a factory that gets invoked along many internal processing paths.

## 3. The `ObjectFactory` Contract

The core methods of the contract are:

```java
void setProperties(Properties properties);

<T> T create(Class<T> type);

<T> T create(
    Class<T> type,
    List<Class<?>> constructorArgTypes,
    List<Object> constructorArgs
);

<T> boolean isCollection(Class<T> type);
```

| Method | Responsibility |
|---|---|
| `setProperties` | Receives configuration for the factory via properties support |
| `create(type)` | Instantiates an object when the call passes no explicit constructor arguments |
| `create(type, types, args)` | Instantiates an object with resolved constructor argument types and values |
| `isCollection(type)` | Tells MyBatis whether the type should be treated as a collection |

The factory does not receive `ResultSet`, column names, statement ID, `SqlSession`, or `BoundSql` in these methods. Never design a rule based on “current column” or “current mapper” assuming the factory has that information.

The return type must be compatible with the `type` requested by MyBatis. Returning an unrelated object when asked to create `OrderView` will fail either inside the factory or at subsequent mapping steps.

## 4. Why Extend `DefaultObjectFactory`?

`DefaultObjectFactory` already handles common tasks:

- Selecting concrete implementation classes for familiar interfaces.
- Locating constructors matching instantiation requests.
- Passing constructor arguments to that constructor.
- Handling constructor accessibility via reflection and runtime access rules.
- Recognizing `Collection` implementation types per default behavior.

Notable default implementation choices:

| Requested type | Typical default concrete class |
|---|---|
| `List` | `ArrayList` |
| `Collection` | `ArrayList` |
| `Map` | `HashMap` |
| `Set` | `HashSet` |
| `SortedSet` | `TreeSet` |

This is not a general classpath scanner for arbitrary implementations. A business interface such as `OrderProjection` is not automatically mapped to `DefaultOrderProjection` simply because both types exist.

When only a small behavior addition is needed, extending the default factory and delegating the rest via `super.create(...)` is usually safer than rewriting all reflection logic yourself.

Extending it also does not remove constructor constraints. Java modules, visibility rules, and actual constructors must still permit MyBatis to instantiate the object.

## 5. Example: Setting Default Metadata for a Group of DTOs

Suppose an application wants `OrderView` objects created by MyBatis to carry a technical tag `creationSource`. This tag only describes the instantiation path, not business data or database audit evidence.

### 5.1. DTO with Both a No-Arg Constructor and a Data Constructor

```java
package example.mybatis.model;

public class OrderView {
    private Long id;
    private String orderCode;
    private String creationSource;

    public OrderView() {
    }

    public OrderView(Long id, String orderCode) {
        this.id = id;
        this.orderCode = orderCode;
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getOrderCode() {
        return orderCode;
    }

    public void setOrderCode(String orderCode) {
        this.orderCode = orderCode;
    }

    public String getCreationSource() {
        return creationSource;
    }

    public void setCreationSource(String creationSource) {
        this.creationSource = creationSource;
    }
}
```

### 5.2. Extended Factory

```java
package example.mybatis.factory;

import java.util.List;
import java.util.Properties;

import example.mybatis.model.OrderView;
import org.apache.ibatis.reflection.factory.DefaultObjectFactory;

public final class OrderViewObjectFactory extends DefaultObjectFactory {
    private static final long serialVersionUID = 1L;

    // Configured during startup; does not change per request.
    private String creationSource = "mybatis";

    @Override
    public void setProperties(Properties properties) {
        super.setProperties(properties);

        String configuredSource = properties.getProperty(
            "creationSource", "mybatis"
        ).trim();
        if (configuredSource.isEmpty()) {
            throw new IllegalArgumentException(
                "creationSource cannot be empty"
            );
        }
        creationSource = configuredSource;
    }

    @Override
    public <T> T create(
        Class<T> type,
        List<Class<?>> constructorArgTypes,
        List<Object> constructorArgs
    ) {
        T instance = super.create(
            type, constructorArgTypes, constructorArgs
        );

        if (instance instanceof OrderView) {
            OrderView orderView = (OrderView) instance;
            orderView.setCreationSource(creationSource);
        }

        return instance;
    }
}
```

In `DefaultObjectFactory`, `create(type)` delegates to the overload accepting constructor arguments. Thus, in this example overriding only the three-parameter overload adds the behavior for both call paths.

Crucially, the factory always forwards `constructorArgTypes` and `constructorArgs` intact. It never turns a parameterized constructor request into a no-arg constructor call.

The `instanceof OrderView` check applies to subclasses of `OrderView` as well. If you want strictly one type, check `type == OrderView.class` per your specific policy. Choose scope deliberately rather than letting conditions expand unintentionally.

The factory can also be called to create lists or maps. For those types, the `OrderView` branch does not execute and default behavior is preserved.

### 5.3. Property-Based Result Map

```xml
<resultMap id="orderViewMap"
           type="example.mybatis.model.OrderView"
           autoMapping="false">
  <id property="id" column="id"/>
  <result property="orderCode" column="order_code"/>
</resultMap>

<select id="findById" resultMap="orderViewMap">
  SELECT id, order_code
  FROM purchase_order
  WHERE id = #{id}
</select>
```

Here, MyBatis instantiates the object, the factory sets `creationSource`, and the mapper assigns the two declared data properties. `creationSource` is not mapped from SQL results.

If another mapping explicitly assigns `creationSource`, or auto-mapping finds a matching column, the later value can overwrite the factory-set value. Initial values do not take precedence over result mapping.

Do not use such default setting as a substitute for tenant filters, access controls, or trustworthy audit data. Those requirements demand data sources and lifecycles clearer than a tag on a DTO.

## 6. Preserving Constructor Instantiation Paths

The same DTO can be mapped by constructor:

```xml
<resultMap id="orderViewConstructorMap"
           type="example.mybatis.model.OrderView"
           autoMapping="false">
  <constructor>
    <idArg column="id" javaType="java.lang.Long"/>
    <arg column="order_code" javaType="java.lang.String"/>
  </constructor>
</resultMap>

<select id="findByIdUsingConstructor"
        resultMap="orderViewConstructorMap">
  SELECT id, order_code
  FROM purchase_order
  WHERE id = #{id}
</select>
```

With this configuration, the factory receives an equivalent request:

```java
create(
    OrderView.class,
    Arrays.<Class<?>>asList(Long.class, String.class),
    Arrays.<Object>asList(42L, "ORD-42")
);
```

The instance is created using `OrderView(Long, String)`, and then the factory attaches `creationSource`.

Do not write a factory like this:

```java
// Wrong: drops the constructor requirement determined by MyBatis.
return super.create(type, null, null);
```

That snippet might pass in a test using only DTOs with no-arg constructors, yet it breaks immutable DTOs or mappers declaring constructor mappings.

Constructor types must also be exact. `Long.class` and `long.class` are different reflection types; do not assume they are interchangeable when looking up constructors by signature. When using primitive types in mapping, select the matching `javaType` declaration accurately, such as the `_long` alias for `long`.

`null` values make preserving the type list even more critical: inspecting `constructorArgs` alone cannot determine the type of an argument that happens to be `null`.

## 7. Immutable Objects: Start with Constructor Mapping

For an immutable type:

```java
public final class OrderSnapshot {
    private final Long id;
    private final String orderCode;

    public OrderSnapshot(Long id, String orderCode) {
        this.id = id;
        this.orderCode = orderCode;
    }

    public Long getId() {
        return id;
    }

    public String getOrderCode() {
        return orderCode;
    }
}
```

The first solution is configuring proper constructor mapping, not adding a factory to construct an empty instance and reflectively mutate `final` fields.

A factory does not possess row column values unless MyBatis supplies them through constructor arguments. Nor can it fabricate a mandatory business argument knowing only `Class<T>`.

If static factories or builders are required, explicitly design how MyBatis instantiation requests translate into that creation pattern, the supported type scope, and behavior across relevant constructor mappings. For simple DTOs, explicit constructors are usually easier to read and test.

Records or multi-constructor DTOs also require checking constructor selection rules against your MyBatis version and settings. Do not treat installing an `ObjectFactory` as a way to automatically solve every constructor mapping case.

## 8. Customizing Collection Implementations

Another common need is having requests for `Set` use `LinkedHashSet` to preserve insertion order instead of the default `HashSet` behavior.

You can override the implementation resolution hook in the default factory:

```java
package example.mybatis.factory;

import java.util.LinkedHashSet;
import java.util.Set;

import org.apache.ibatis.reflection.factory.DefaultObjectFactory;

public final class StableSetObjectFactory extends DefaultObjectFactory {
    private static final long serialVersionUID = 1L;

    @Override
    protected Class<?> resolveInterface(Class<?> type) {
        if (type == Set.class) {
            return LinkedHashSet.class;
        }
        return super.resolveInterface(type);
    }
}
```

Characteristics of this approach:

- Replaces only exact requests for the `Set` interface.
- Does not force all collections to become `LinkedHashSet`.
- Does not turn requests for `TreeSet`, `List`, or concrete collection classes into incompatible types.
- Preserves remaining constructor paths and collection detection from the default factory.

Insertion order only preserves the order in which MyBatis adds elements to the collection. If deterministic ordering from the database is needed, the query still needs an appropriate `ORDER BY`. `LinkedHashSet` does not create a business ordering that SQL did not specify.

Sets still deduplicate elements using `equals` and `hashCode`. Thus, swapping implementations does not fix broken DTO equality definitions.

If both `OrderView` metadata and `LinkedHashSet` selection are required, combine both behaviors into one implementation or a deliberate delegation design. One `Configuration` holds one `ObjectFactory`; this is not a plugin list where multiple independent factories are registered in sequence.

## 9. Why `isCollection` Matters

MyBatis uses collection information across many processing paths, such as recognizing multi-element return types or initializing collection properties on nested results.

Example:

```java
public interface OrderMapper {
    Set<OrderView> findAll();
}
```

Returning a `Set` may require converting multi-element results into the declared collection type. Nested collections in `resultMap` also need to instantiate and append elements.

If you implement `ObjectFactory` from scratch and always return `false` from `isCollection`, MyBatis may fail to recognize types the application expects to treat as collections.

Conversely, returning `true` for an arbitrary class does not turn that class into a full collection. Element addition, access via `MetaObject`, and related processing paths must still be supported.

Therefore:

- When only augmenting DTO creation or swapping the `Set` implementation, usually keep `isCollection` from `DefaultObjectFactory`.
- When supporting a custom data structure, verify instantiation, collection recognition, and element access/addition together.
- Do not treat `Map` as a `Collection` simply because both hold multiple values; MyBatis has separate contracts for them.

## 10. Mapping Business Interfaces Requires Complete Design

Suppose you have:

```java
public interface OrderProjection {
    Long getId();
    String getOrderCode();
}
```

And `DefaultOrderProjection` is the concrete implementation. A factory can be extended to pick a compatible implementation, yet creating a new instance is only part of the requirement.

You must also clarify:

1. Which type does MyBatis use to infer properties, setters, or constructors before and after instantiation?
2. Do the interface and implementation expose enough contract for the declared mapping to work?
3. Do constructor arguments intended for the requested type match the implementation?
4. When lazy loading or other proxies are involved, are type constraints still satisfied?

Unless there is a strong requirement to keep the result type as an interface, pointing `resultMap` directly to the concrete DTO is usually clearer. Do not assume overriding `resolveInterface` alone makes all interface mappings work automatically.

Similarly, returning a subclass in place of the requested class must preserve type compatibility, constructors, and property behavior. A factory is not the place to arbitrarily reshape the data model the mapper expects.

## 11. Registering via XML Configuration

Place `objectFactory` in the proper position within MyBatis configuration:

```xml
<configuration>
  <properties resource="database.properties"/>

  <settings>
    <setting name="mapUnderscoreToCamelCase" value="true"/>
  </settings>

  <objectFactory type="example.mybatis.factory.OrderViewObjectFactory">
    <property name="creationSource" value="order-query"/>
  </objectFactory>

  <!-- environments, mappers, and other sections per application configuration -->
</configuration>
```

This snippet illustrates factory configuration; the application still needs valid connection environments and mappers. When using XML validated against the MyBatis DTD, element ordering must follow the supported schema.

The XML configuration loader instantiates the factory and passes the corresponding properties. Therefore, the class must satisfy that instantiation mechanism, typically by having an accessible no-arg constructor.

The `creationSource` property in the example is a convention of the application-written factory, not a built-in MyBatis setting.

## 12. Registering in Java and Spring Boot Integrations

### 12.1. Java Configuration

If the application builds `Configuration` directly, create and configure the factory before building `SqlSessionFactory`:

```java
Properties properties = new Properties();
properties.setProperty("creationSource", "order-query");

OrderViewObjectFactory objectFactory = new OrderViewObjectFactory();
objectFactory.setProperties(properties);

// environment already contains an appropriate DataSource and TransactionFactory.
Configuration configuration = new Configuration(environment);
configuration.setObjectFactory(objectFactory);
configuration.addMapper(OrderMapper.class);

SqlSessionFactory sqlSessionFactory =
    new SqlSessionFactoryBuilder().build(configuration);
```

When instantiating manually in Java, there is no reason to expect properties to reach `setProperties` automatically. Application startup code must supply them as shown or via a dedicated configuration API designed on the factory.

Install the factory before configuration-dependent components initialize and before the factory serves sessions. Never swap `ObjectFactory` between requests to vary behavior per user.

### 12.2. MyBatis-Spring and Spring Boot

If the application configures `SqlSessionFactoryBean` directly, that bean provides a factory setter:

```java
// Part of factory configuration that already has DataSource and mapper resources.
factoryBean.setObjectFactory(objectFactory);
```

For auto-configuration in Spring Boot, use the customization hook supported by your integration and version, or use XML configuration loaded by the integration. Declaring an `ObjectFactory` Spring bean takes effect only when the `SqlSessionFactory` build process actually consumes that bean.

Do not build an extra `SqlSessionFactory` just to test the factory while leaving mappers attached to the old factory. Inspect the final configuration:

```java
ObjectFactory actualFactory =
    sqlSessionFactory.getConfiguration().getObjectFactory();

System.out.println(actualFactory.getClass().getName());
```

With multiple datasources/factories, check each factory individually. `ObjectFactory` belongs to `Configuration` and does not propagate automatically across all data sources in the application.

## 13. `ObjectFactory` Is Not a Business Bean Locator

An error-prone implementation looks like:

```java
// Do not use as a general rule for creating result objects.
return applicationContext.getBean(type);
```

If that type's bean has singleton scope, multiple rows may receive the same instance. Mapping a later row overwrites the earlier row's properties; the resulting list can contain multiple references to the same mutated object.

Even with prototype beans, you still have to handle constructor arguments from MyBatis, allowed bean-lookup types, bean instantiation overhead, and resource lifecycles. Putting DI into the factory does not automatically turn entities/DTOs into well-designed services.

You can let the `ObjectFactory` instance itself be Spring-managed to receive configuration or an appropriate lightweight dependency. That differs from requiring every SQL result object to be a Spring bean.

Result objects should carry mapped query data. Never inject repositories or call services from a DTO constructor just because the factory has container access.

## 14. Lifecycle, Concurrency, and Shared State

One `ObjectFactory` inside `Configuration` can be used concurrently by many sessions and threads. A safe design typically ensures:

- Configuration is determined at startup and does not vary per request.
- Per-creation data lives in local variables.
- Each standard DTO creation request returns a fresh instance.
- No `ResultSet`, `Connection`, current tenant, or object being mapped is stored in shared fields.

Do not cache a DTO instance and return it on subsequent `create` calls to reduce allocations. A DTO may be mutated during mapper property assignment; sharing it causes cross-row data corruption and race conditions.

For result lists, sets, or maps, returning a shared mutable collection causes the same bug. State from a previous query can show up in results of the next query.

If you need to count instantiations for instrumentation, use a thread-safe mechanism and understand what the count means. Factory invocation counts do not equal database row counts or business entity counts: collections may be created, parents may merge across nested mappings, objects may be discarded after processing, or scalar return paths may not instantiate DTOs.

## 15. What Not to Do Inside `create`

### 15.1. Do Not Query the Database to Enrich Data

If creating each `OrderView` calls a mapper to fetch configuration, the flow can trigger N+1 queries, nested calls, or infinite recursion when the secondary mapper also needs the factory to create its results.

Those secondary queries also complicate transactions and slow down mapping. If extra data belongs in the result, fetch it in the query, relationship mappings, or the service layer with an explicit data-access plan.

### 15.2. Do Not Own Transactions or Connections

The factory has no authority to commit, roll back, or close connections. It is not a transaction boundary. Successfully creating an object does not mean the query, service, or transaction succeeded.

### 15.3. Do Not Treat Constructors as Business-Logic Handlers

A constructor may enforce type invariants, yet it should not send emails, emit external events, or write audit records merely because a row was read from the database.

MyBatis can instantiate objects along internal paths that do not map one-to-one with final results. Side effects during instantiation make data reads unpredictable and hard to test.

### 15.4. Do Not Mutate Shared Configuration Data

The factory should not alter `MappedStatement`, result maps, or global settings based on the type being created. Those configuration structures serve many callers, whereas a single instantiation call should only fulfill the current creation request.

## 16. Testing the Factory at Two Levels

### 16.1. Standalone Instantiation Tests

For the example factory, you can verify:

```java
OrderViewObjectFactory factory = new OrderViewObjectFactory();
Properties properties = new Properties();
properties.setProperty("creationSource", "test-mybatis");
factory.setProperties(properties);

OrderView first = factory.create(OrderView.class);
OrderView second = factory.create(OrderView.class);

// Assert using your test framework:
// first is a distinct reference from second.
// Both have creationSource = "test-mybatis".

OrderView constructorCreated = factory.create(
    OrderView.class,
    Arrays.<Class<?>>asList(Long.class, String.class),
    Arrays.<Object>asList(42L, "ORD-42")
);

// constructorCreated.id = 42L.
// constructorCreated.orderCode = "ORD-42".
// constructorCreated.creationSource = "test-mybatis".
```

Also test an out-of-scope type such as `List.class` to prove the factory keeps default behavior. For the custom `Set` factory, verify return type, insertion order, and that requests for `List` or concrete collections remain unchanged.

Include a test case where constructor arguments contain `null` to verify the factory does not infer types from values and break the original constructor request.

### 16.2. Testing with a Real Mapper

Initialize a real `SqlSessionFactory` with a suitable test database and execute mappers. Points to verify:

| Scenario | What to confirm |
|---|---|
| Setter-based mapping | Column data is accurate and initialization metadata matches mapping |
| Constructor-based mapping | Constructor arguments are preserved |
| Multiple rows | DTOs are independent references with no cross-row overwrites |
| Nested collections | Parent/child objects and collections are instantiated properly |
| Scalar types | Do not assume the DTO factory runs for every return type |
| Set return types | Implementation and equality yield the designed results |
| Out-of-scope types | Default behavior is intact |
| Constructor failures | Failures surface clearly instead of silently turning into null |
| Concurrency | No mixing of data or per-request settings |
| Multiple factories | Only the configured factory uses the intended implementation |

If the application uses lazy loading, cursors, or special result types, add corresponding test paths. Creating a DTO directly in a unit test does not prove the entire mapping and result lifecycle works.

## 17. Diagnosing Common Failures

| Symptom | Cause to check |
|---|---|
| Custom factory is not called | Registered on wrong factory, XML not loaded, or result path does not instantiate that DTO |
| Missing no-arg constructor | Mapping requests no-arg creation while type only has parameterized constructors |
| Parameterized constructor not found | Wrong type list, primitive/wrapper mismatch, or factory drops constructor arguments |
| Properties stay null | Wrong mapping/`TypeHandler`, not strictly instantiation |
| Default values overwritten | Result mapping or auto-mapping reassigns property after instantiation |
| Multiple elements share identical final data | Factory returns the same mutable instance or singleton bean |
| Nested collections fail | `isCollection`, concrete class, or element addition mechanism is incompatible |
| Instantiating interface fails | No implementation selected or mapping fails interface contract |
| Failure appears only under concurrency | Shared fields hold per-call state |
| Data reads become very slow | Constructor/factory performs I/O, calls mappers, or does heavy work |

When investigating, start with the actual factory class in `Configuration`, the type received by `create`, and both constructor argument lists. Do not log full constructor argument values if they contain sensitive data; type names and positions are usually enough to isolate signature mismatches.

## 18. Choosing an Appropriately Sized Solution

Use the default factory when DTOs and collections instantiate normally. Use constructor mapping for immutable objects. Use `TypeHandler` for column value conversions. Extend `ObjectFactory` only when the problem genuinely lies in how objects are instantiated.

When extending, start from `DefaultObjectFactory`, scope to the exact type group, preserve constructor arguments, and delegate the rest. Configure once before serving sessions, test with real mappers, and keep instantiation concise without business side effects.
