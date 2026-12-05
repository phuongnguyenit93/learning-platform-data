# Metadata of Repositories, Entities, and Result Types

## 1. The Proxy Needs to Know More Than the Method Name

A repository can declare:

```java
Page<ProductSummary> findByActiveTrue(Pageable pageable);
```

To handle this call, the infrastructure needs to know:

- Which domain type and ID type the repository manages.
- Whether the method belongs to CRUD, queries, or an extension implementation.
- Which properties the domain has and under what names they are stored.
- Whether Pageable is a pagination control parameter or a value to bind into criteria.
- That the result is a Page containing projections rather than a single entity.

The information describing structure, types, and contracts is called **metadata**.

In the **SPRING_DATA_COMMONS** module, metadata lets the repository infrastructure reuse shared rules for CRUD, derived queries, pagination, projections, Query by Example, and auditing. Store modules add data-store-specific information and execution behavior.

This lesson distinguishes three central groups:

1. Repository metadata.
2. Entity and property metadata.
3. Method, parameter, and result-type metadata.

## 2. Metadata Differs from Stored Data

| Information | Which group? |
| --- | --- |
| Repository manages Product | Repository metadata |
| Product's ID has type String | Type/identifier metadata |
| Property name maps to product_name | Mapping metadata |
| Method returns Page<ProductSummary> | Result metadata |
| A product's SKU equals KEY-001 | Data value of an instance |
| The product currently costs 1,200,000 VND | Data value |
| createdAt of a record is a specific timestamp | Auditing data |
| A property is marked as the creation timestamp | Auditing metadata |

Metadata describes how data is interpreted and the access contract. It is not the full contents of records in the database.

Some abstractions combine metadata with an instance to make a decision, such as determining whether an object is new based on its ID or version. Even then, metadata does not become a copy of stored data.

## 3. Map of Common Abstractions

| Abstraction | Primary question |
| --- | --- |
| RepositoryMetadata | Which domain and ID types does the repository interface manage? |
| RepositoryInformation | How is the repository composed with the base implementation and methods? |
| PersistentEntity | What mapping structure and properties does a domain type have? |
| PersistentProperty | What name, type, and mapping role does a property have? |
| EntityInformation | By what strategy do we extract an ID and evaluate an instance's newness? |
| QueryMethod | What parameter and result contract does a query method have? |
| Parameters | Which parameters are bindable, and which are special control parameters? |
| ReturnedType and ResultProcessor | As which domain, DTO, or projection should results be viewed? |

An application does not need to use all of these abstractions directly. They primarily serve infrastructure, tooling, or repository extensions.

Nor should they be collapsed into a single "general metadata" object and assumed to know everything from schema to live database values.

## 4. Domain Example Used to Trace Metadata Layers

The primary example picks a Product mapped for MongoDB so the PersistentEntity and PersistentProperty abstractions stand out clearly. Repository and result contracts still belong to the shared Commons layer.

### 4.1. Product

```java
package example.metadata;

import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;
import org.springframework.data.mongodb.core.mapping.Field;

@Document("products")
public class Product {

    @Id
    private String id;

    private String sku;

    @Field("product_name")
    private String name;

    private String category;

    private Long priceInVnd;

    private boolean active;

    public Product() {
    }

    public Product(
            String sku,
            String name,
            String category,
            Long priceInVnd,
            boolean active
    ) {
        this.sku = sku;
        this.name = name;
        this.category = category;
        this.priceInVnd = priceInVnd;
        this.active = active;
    }

    public String getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }

    public String getName() {
        return name;
    }

    public String getCategory() {
        return category;
    }

    public Long getPriceInVnd() {
        return priceInVnd;
    }

    public boolean isActive() {
        return active;
    }
}
```

Prices in the example are integer VND values represented as Long to keep focus on property types. This is not a requirement that every monetary domain must use Long.

The Java name differs from the stored field name product_name. This difference will show up in mapping metadata.

### 4.2. Projection

```java
package example.metadata;

public interface ProductSummary {

    String getSku();

    String getName();

    Long getPriceInVnd();
}
```

ProductSummary is a read result shape. It does not replace Product as the repository's root domain type.

### 4.3. Repository

```java
package example.metadata;

import java.util.List;
import java.util.Optional;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;
import org.springframework.data.repository.CrudRepository;

public interface ProductRepository
        extends CrudRepository<Product, String> {

    Optional<Product> findBySku(String sku);

    List<Product> findByActiveTrue();

    Page<ProductSummary> findByActiveTrue(
            Pageable pageable
    );

    Slice<Product> findByCategory(
            String category,
            Pageable pageable
    );

    <R> List<R> findByCategory(
            String category,
            Class<R> resultType
    );

    long countByActiveTrue();
}
```

Each public type goes into its own Java file. Metadata inspection snippets in later sections use these exact types.

Describing and reading metadata does not by itself create repository beans or connect to MongoDB. To execute a real repository, you still need a store module and appropriate configuration.

## 5. RepositoryMetadata: Domain Type and ID Type

### 5.1. Reading Generics on the Repository Contract

With:

```java
CrudRepository<Product, String>
```

the infrastructure determines:

```text
Repository interface = ProductRepository
Domain type          = Product
ID type              = String
```

This comes from the repository contract. It is not the result of a database query.

You can observe it using the Commons API:

```java
import org.springframework.data.repository.core.RepositoryMetadata;
import org.springframework.data.repository.core.support.DefaultRepositoryMetadata;

RepositoryMetadata metadata =
        new DefaultRepositoryMetadata(
                ProductRepository.class
        );

System.out.println(
        metadata.getRepositoryInterface().getSimpleName()
);
System.out.println(
        metadata.getDomainType().getSimpleName()
);
System.out.println(
        metadata.getIdType().getSimpleName()
);
```

Meaningful output:

```text
ProductRepository
Product
String
```

The example uses a repository extending Repository via CrudRepository, fitting DefaultRepositoryMetadata. Other declaration forms may require the infrastructure's corresponding metadata creation path.

### 5.2. Generics Can Span Multiple Layers

```java
import org.springframework.data.repository.NoRepositoryBean;
import org.springframework.data.repository.Repository;

@NoRepositoryBean
public interface LookupRepository<T, ID>
        extends Repository<T, ID> {

    java.util.Optional<T> findById(ID id);
}
```

A concrete repository:

```java
public interface ProductLookupRepository
        extends LookupRepository<Product, String> {
}
```

The infrastructure must resolve generics across the inheritance tree to go from T, ID to Product, String. Looking only at getReturnType of a method declared on the generic interface can yield raw or unresolved types for a concrete repository.

Therefore, custom tooling should not infer the domain by grabbing the first parent interface and casting according to a fixed structure.

### 5.3. Repository Domain Does Not Change per Method

Even though ProductRepository has methods returning ProductSummary or long, its domain type remains Product.

Do not conclude that:

```text
Has a method returning ProductSummary
    → repository manages ProductSummary

Has a method returning long
    → repository manages Long
```

The aggregate type managed by the repository and the result type of a query are two distinct layers.

## 6. RepositoryInformation: Metadata After Adding Implementation Details

RepositoryMetadata focuses on the contract. RepositoryInformation adds a view supporting repository-to-implementation composition and method classification.

Infrastructure may need to know:

- Which base implementation executes CRUD methods.
- Which methods belong to custom implementations.
- Which methods are handled as query methods.
- Which contract method corresponds to which executing method.

Do not classify everything by name prefix alone:

- A default method with a Java body is not just a string for building a query.
- A fragment can supply the implementation for a business method.
- An inherited method can be handled by the base implementation.
- A query method can use a store-specific declaration mechanism.

RepositoryInformation is not a store holding Product data. It describes the repository's execution structure so the proxy and related components can coordinate.

## 7. Entity Metadata: Domain Mapping Structure

### 7.1. PersistentEntity and PersistentProperty

In modules using Commons mapping abstractions:

- PersistentEntity describes a domain type.
- PersistentProperty describes a property of that type.
- MappingContext manages and supplies metadata for discovered types.

Metadata can reveal:

| Item | Example |
| --- | --- |
| Domain type | Product |
| ID property | id |
| Java type of ID | String |
| Property name | Has type String |
| Version role | Whether a version property exists per mapping |
| Instantiation method | Constructor or appropriate object creation mechanism |
| Store-specific info | Collection name, stored field names, mapping characteristics |

Modules add specialized metadata. With MongoDB, MongoPersistentEntity and MongoPersistentProperty extend the shared view with document information.

### 7.2. Observing Mapping Without Querying Data

With Product from earlier:

```java
import org.springframework.data.mongodb.core.mapping.MongoMappingContext;
import org.springframework.data.mongodb.core.mapping.MongoPersistentEntity;
import org.springframework.data.mongodb.core.mapping.MongoPersistentProperty;

MongoMappingContext mappingContext =
        new MongoMappingContext();

mappingContext.afterPropertiesSet();

MongoPersistentEntity<?> entity =
        mappingContext.getRequiredPersistentEntity(
                Product.class
        );

System.out.println(entity.getType().getSimpleName());
System.out.println(entity.getCollection());

MongoPersistentProperty idProperty =
        entity.getIdProperty();

if (idProperty != null) {
    System.out.println(idProperty.getName());
    System.out.println(idProperty.getType().getSimpleName());
    System.out.println(idProperty.getFieldName());
}

MongoPersistentProperty nameProperty =
        entity.getPersistentProperty("name");

if (nameProperty != null) {
    System.out.println(nameProperty.getFieldName());
}
```

Details that can be cross-checked:

```text
Domain type:            Product
Mapped collection:      products
ID property name:       id
ID Java type:           String
MongoDB ID field name:  _id
Field name of name:     product_name
```

The code builds mapping metadata from Java types and annotations. It does not create a MongoClient and does not read existing documents.

In a real application, use the mapping context configured with the application's conversions and options. A minimal context for illustration does not replace full production configuration.

### 7.3. Viewing Through the Shared Abstraction

You can accept a PersistentEntity without knowing MongoDB details:

```java
import org.springframework.data.mapping.PersistentEntity;
import org.springframework.data.mapping.PersistentProperty;

static void printProperties(
        PersistentEntity<?, ?> entity
) {
    System.out.println(entity.getType().getSimpleName());

    for (PersistentProperty<?> property : entity) {
        System.out.println(
                property.getName()
                        + " : "
                        + property.getType().getSimpleName()
        );
    }
}
```

The helper uses Java property names and types. If you need a collection or MongoDB field name, you must use specialized metadata or an abstraction with the corresponding contract.

Do not add a cast to MongoPersistentProperty inside a utility claimed to support all stores if that utility genuinely needs technology independence.

### 7.4. Not Every Store Uses the Exact Same Mapping Model

JPA has a metamodel and JPA provider mapping mechanisms. Spring Data JPA additionally integrates abstractions such as JpaEntityInformation.

Do not claim all JPA mapping metadata is read via MongoMappingContext, or that every store must supply the exact same PersistentEntity kind with identical details.

Commons provides shared integration points; store modules decide how to connect them to the mapping system of the underlying technology.

## 8. EntityInformation: Using Metadata to Work with an Instance

EntityInformation belongs to the repository's view of an entity, typically providing capabilities such as:

- Knowing the domain type and ID type.
- Extracting the ID from an instance.
- Evaluating whether an instance is considered new under the applied strategy.

You can write a helper against this contract:

```java
import org.springframework.data.repository.core.EntityInformation;

static <T, ID> void inspectState(
        EntityInformation<T, ID> information,
        T entity
) {
    System.out.println(
            information.getJavaType().getSimpleName()
    );

    System.out.println(
            information.getIdType().getSimpleName()
    );

    System.out.println(information.getId(entity));
    System.out.println(information.isNew(entity));
}
```

The EntityInformation object must be supplied by infrastructure or a matching implementation. The helper cannot build a new-entity detection strategy from the class name alone.

### 8.1. isNew Does Not Mean the Database Was Checked

A strategy may rely on:

- Whether the ID has a value.
- Version.
- A decision from Persistable.
- Store-specific metadata and rules.

The isNew result reflects how the infrastructure classifies an instance under that strategy. Do not assume it executed an exists query.

An object with a pre-assigned ID from the application can still be a new object. An object retaining an ID after a rollback does not prove the record was committed.

### 8.2. Distinguishing the Two Entity Abstractions

| Abstraction | Focus |
| --- | --- |
| PersistentEntity | Property structure and mapping |
| EntityInformation | Entity metadata for the repository, including ID and state decisions |

They may use related information, yet they are not completely interchangeable names for the same thing.

Being able to read the id property in mapping does not by itself prove how a specific implementation decides between insert and update.

## 9. Result Metadata: Wrapper Type and Inner Element

### 9.1. Domain Type Is Not Enough to Describe Results

With ProductRepository, the methods can be read as follows:

| Result signature | Wrapper or shape | Content type |
| --- | --- | --- |
| Product | Single object | Product |
| Optional<Product> | Zero or one result | Product |
| List<Product> | Collection | Product |
| Page<ProductSummary> | Page with total metadata | ProductSummary |
| Slice<Product> | Data slice with continuation info | Product |
| long | Scalar value | Count per method contract |

You cannot just call getReturnType and conclude the full result shape.

With Page<ProductSummary>:

```text
Repository domain = Product
Raw return type   = Page
Element/result    = ProductSummary
```

All three pieces of information are valid and serve different parts of processing.

### 9.2. Wrapper Type Affects Execution Strategy

A method returning Page indicates the caller expects page content and total metadata per contract.

A method returning Slice does not make the same contract regarding total element count.

A method returning Optional does not require creating an empty collection to express missing data.

The store module uses this information together with query metadata to choose how to execute. It does not merely run an arbitrary query and cast results by Java class name.

### 9.3. Result Type Does Not Automatically Prove Business Semantics

Optional<Product> does not create a unique index on SKU.

List<Product> is not automatically ordered by price unless the method or Sort requests it.

Page<ProductSummary> does not automatically prove the SQL or command physically reads only three fields.

Metadata states the contract and shape the infrastructure must satisfy. Guarantees of uniqueness, ordering, and query optimization still require proper design and execution.

## 10. QueryMethod: Pairing Method Metadata with the Repository

### 10.1. Inspecting a Method with Page and Projection

You can inspect parts of a query method using the Commons API:

```java
import java.lang.reflect.Method;

import org.springframework.data.domain.Pageable;
import org.springframework.data.projection.SpelAwareProxyProjectionFactory;
import org.springframework.data.repository.core.RepositoryMetadata;
import org.springframework.data.repository.core.support.DefaultRepositoryMetadata;
import org.springframework.data.repository.query.QueryMethod;

RepositoryMetadata metadata =
        new DefaultRepositoryMetadata(
                ProductRepository.class
        );

Method method = ProductRepository.class.getMethod(
        "findByActiveTrue",
        Pageable.class
);

QueryMethod queryMethod = new QueryMethod(
        method,
        metadata,
        new SpelAwareProxyProjectionFactory()
);

System.out.println(
        method.getReturnType().getSimpleName()
);

System.out.println(queryMethod.isPageQuery());

System.out.println(
        queryMethod.getParameters().hasPageableParameter()
);

System.out.println(
        queryMethod.getParameters()
                .getBindableParameters()
                .getNumberOfParameters()
);

System.out.println(
        queryMethod.getResultProcessor()
                .getReturnedType()
                .getReturnedType()
                .getSimpleName()
);
```

Place the snippet in a method that declares or handles ReflectiveOperationException from the getMethod step.

For the signature under inspection, meaningful values are:

```text
Raw return type:       Page
Is page query:         true
Has Pageable:          true
Bindable parameter count: 0
Content result type:   ProductSummary
```

The active true criterion resides in the derived query name, not from a value argument of the method. Pageable serves pagination control, not a category or SKU value to bind.

### 10.2. This Snippet Does Not Execute a Query Yet

Creating a QueryMethod does not by itself:

- Create a repository proxy.
- Open a connection.
- Run find.
- Read actual data.
- Confirm the store supports every return-type combination.

It helps inspect contract structure. The store's factory and query implementation still use specialized components to create, execute, and convert results.

When using infrastructure APIs in custom tooling, verify signatures and behavior against the actual Commons version. Do not rely on a constructor observed on one version line to assume all internal APIs remain forever unchanged.

## 11. Parameter Metadata: Not Every Argument Is a Query Condition

| Parameter | Typical role |
| --- | --- |
| String sku | Bound value for SKU condition |
| String category | Bound value for category condition |
| Pageable | Pagination control and may carry Sort |
| Sort | Ordering control when supported by signature |
| Class<R> matching dynamic projection pattern | Selects result shape per invocation |

Example:

```java
Slice<Product> findByCategory(
        String category,
        Pageable pageable
);
```

The method has two Java parameters, yet only category is a criteria value parameter. Pageable does not turn into an equality condition against a property named pageable.

Therefore, query-building tooling cannot take all args and bind them sequentially into placeholders without classifying parameters.

With dynamic projections, recognition also depends on the generic relationship between the Class parameter and the return type. Not every Class parameter automatically acts as a projection selector.

## 12. Dynamic Projection: Result Type Also Depends on the Call

The repository has the method:

```java
<R> List<R> findByCategory(
        String category,
        Class<R> resultType
);
```

Two calls:

```java
List<Product> products = repository.findByCategory(
        "ACCESSORIES",
        Product.class
);

List<ProductSummary> summaries =
        repository.findByCategory(
                "ACCESSORIES",
                ProductSummary.class
        );
```

The repository's domain remains Product. The passed Class value lets infrastructure determine the content shape to return for that specific call.

You cannot look solely at the raw return type List and know whether elements are Product or ProductSummary.

### 12.1. Generic Types and Type Tokens Serve Two Related Purposes

At the Java level, R lets the compiler preserve the relationship between Class<R> and List<R>.

At runtime, the passed Class object carries the concrete selection info. Infrastructure cannot read the caller's full intent merely from the name of the variable receiving the result.

ResultProcessor and returned-type metadata can be adjusted for dynamic projection within the call context.

### 12.2. Not a Change to Domain Metadata

Dynamic projection changes how read results are viewed, without switching the repository to manage a different aggregate.

A method returning ProductSummary does not cause the repository to:

- Create a separate collection for ProductSummary.
- Change the ID type of ProductRepository.
- Turn ProductSummary into an object saved through the repository's save method.
- Ignore Product's mapping when constructing queries.

Projection limitations still follow the store and actual query form.

## 13. How Metadata Participates in the Proxy Flow

You can picture the conceptual flow:

```text
Repository interface
        |
        v
Resolve domain type, ID type, interface hierarchy
        |
        v
Compose base implementation and fragments
        |
        v
Interpret query method, parameters, returned type
        |
        v
Combine store mapping metadata
        |
        v
Repository proxy receives a call
        |
        v
Classify arguments: bind / pagination / sort / projection
        |
        v
Store executes data access
        |
        v
Mapping, projection, and result wrapping per contract
```

When each part is constructed can depend on initialization mode and configuration. Do not interpret the diagram as rebuilding all metadata from scratch on every single call.

### 13.1. Metadata Guides, Store Executes

With Page<ProductSummary>, the infrastructure needs to coordinate:

- Domain Product to know the query source.
- Property mapping to construct valid queries.
- Pageable for limiting and sorting.
- Projection to express the data the caller needs.
- Page strategy to supply total metadata per contract.

Commons does not automatically convert every request into SQL or a MongoDB command. The store module and underlying infrastructure perform the concrete translation.

### 13.2. Do Not Assign Every Responsibility to ResultProcessor

ResultProcessor supports viewing and processing results according to ReturnedType, including projections in supported cases.

It does not open connections, run counts, create indexes, or guarantee transactions. Returning a complete Page still requires the query execution mechanism and corresponding pagination info.

Likewise, ProjectionFactory supports building projection shapes. It does not replace domain mapping and does not automatically validate query performance.

## 14. Things Metadata Does Not Prove on Its Own

| Readable information | What it does NOT prove by itself |
| --- | --- |
| Domain type is Product | A collection or table holding Product data exists |
| ID type is String | Every String ID exists or has a valid business format |
| Mapped collection is products | The collection is created, indexed, or accessible |
| name is mapped to product_name | All legacy documents contain that exact field |
| Method returns Optional<Product> | SKU has a unique constraint |
| Method returns Page | Every invocation always runs exactly two queries |
| Method returns a three-getter projection | The store physically reads only three fields in all cases |
| Property is marked for auditing | Auditing is enabled and runs on every write path |
| isNew returns false | The database was queried and confirmed the record exists |
| Generics resolve successfully | All mappings and return types are supported by the store |

Java metadata and mapping configuration are one source of truth. Physical store state, legacy data, constraints, permissions, and performance are separate sources of truth.

If you need to inspect actual schemas or documents, use appropriate tools or APIs. Reading PersistentEntity is not a full database verification.

## 15. Common Mistakes When Exploiting Metadata Directly

### 15.1. Treating the Proxy Runtime Class as the Domain

```java
Class<?> runtimeType = repository.getClass();
```

This class may be a proxy class generated at runtime. It is not Product and does not necessarily have a stable name across runs.

Do not infer the domain from the proxy class name or from the first position in the list of interfaces the proxy implements.

Prefer the concrete repository interface and metadata abstractions provided by the infrastructure.

### 15.2. Reading Only the Raw Return Type

With Page<ProductSummary>, getReturnType yields Page. If tooling stops there, it loses the content type and projection information.

If using generic reflection directly, you must also handle type variables, inherited interfaces, and wrappers. Commons abstractions aggregate part of that work under the repository contract.

### 15.3. Writing Derived Queries Using Stored Field Names

In the sample domain:

```text
Java property name: name
MongoDB field name: product_name
```

Derived queries and Sort are normally expressed using Java property paths. The store uses mapping to translate to stored field names.

Do not name a method after product_name expecting the parser to treat it as the property name. Underscores in query methods also carry path-traversal semantics, not just character copying from storage fields.

### 15.4. Assuming Repository Metadata Fixes a Wrong ID Type

If a repository declares ID Long while the domain is mapped with ID String, repository metadata may accurately reflect what you declared as Long.

That does not alter the domain mapping to match. You must reconcile both sources of information and fix the contract consistently.

Do not expect generic metadata to magically turn an incorrect declaration into the ID type you intended to use.

### 15.5. Equating Property Type with Physical Representation

PersistentProperty can tell you a Java property has type Long. Conversion and representation in the store may still be influenced by converters or store configuration.

A tool reading only getType should not claim to know the full storage format and all conversion rules.

### 15.6. Caching Metadata Without Respecting Configuration Scope

Infrastructure can typically reuse metadata rather than re-analyzing it per record.

However, metadata depending solely on repository type has a different scope from mapping metadata depending on context, naming strategy, or custom conversions.

If building caches in an extension library, key and scope lifecycles according to the exact metadata type. Do not place entity data values into a shared metadata object reused across requests.

## 16. Diagnosing Errors by Choosing the Right Layer

| Symptom | Metadata or configuration to inspect |
| --- | --- |
| Unable to resolve domain type | Generic interfaces, concrete repository, and RepositoryMetadata |
| Domain or ID mismatch | Repository contract versus entity mapping |
| Property not found in derived query | Java names and property paths |
| Query receives wrong number of parameters | Bindable/special parameter classification |
| Projection missing or wrong properties | Getters, ReturnedType, mapping, and store support level |
| Method does not route to expected fragment | Implementation composition structure and method classification |
| Page has results yet total is wrong | Query/count, criteria, and store pagination mechanism |
| Auditing has no value | Metadata roles and actual callback/listener configuration |
| Metadata reads cleanly yet query fails | Connectivity, full mapping, store support, and store state |

A single error may require checking multiple layers. For example, a projection with a valid getter name where a custom query fails to populate the corresponding value can produce unexpected results.

Do not merely tweak an entity annotation if the root cause lies in the result signature or query implementation.

## 17. Hands-On Exercise Comparing the Three Metadata Groups

### Step 1: Inspect the Repository Contract

Create RepositoryMetadata for ProductRepository and note:

```text
Repository interface = ProductRepository
Domain type          = Product
ID type              = String
```

Repeat with ProductLookupRepository to see generics still resolve across an intermediate interface.

These steps inspect Java structure and do not require Product records to exist in MongoDB.

### Step 2: Inspect Entity Mapping

Use MongoMappingContext from the example and verify:

- Product is mapped to products.
- id is the ID property with type String.
- The stored field for ID is _id.
- name is mapped to product_name.

Explain why these details do not prove the collection currently contains indexes or documents.

### Step 3: Inspect Result Metadata

Inspect findByActiveTrue with parameter Pageable:

- Raw return type is Page.
- Content type is ProductSummary.
- Repository domain remains Product.
- There is one Pageable parameter.
- There are zero criteria value parameters to bind from the caller in this signature.

Distinguish the active true condition expressed in the method name from how a provider might represent boolean literals in a physical query.

### Step 4: Classify Parameters

With findByCategory(String, Pageable):

```text
category → criteria value
pageable → pagination control info
```

With findByCategory(String, Class<R>):

```text
category   → criteria value
resultType → dynamic projection selection when matching contract
```

Explain why all Java arguments cannot be bound using the same rule.

### Step 5: Only Then Try Executing Against the Store

Once MongoDB and repositories are configured:

1. Insert several Products with known SKU, category, and state.
2. Call a query returning the entity and a query returning ProductSummary.
3. Compare the field values.
4. Observe commands when needed to verify how data is fetched.
5. Keep conclusions from metadata separate from conclusions from an actual query run.

A successful metadata read is not a connection test. A query returning valid data also does not by itself prove every projection or pagination combination is supported.

## 18. Questions You Should Be Able to Answer Yourself

**Why does the repository manage Product yet a method can return ProductSummary?**

Because the domain type describes the root aggregate managed by the repository, while the returned type describes the result shape of a specific method.

**Why is getReturnType returning Page still insufficient?**

Because it is only the wrapper's raw type and does not give full information about elements, projections, and generics in the repository context.

**Does PersistentEntity hold an entire Product record?**

No. It describes mapping structure; each instance's values are separate data.

**Is EntityInformation.isNew an existence query?**

Not by default. It evaluates state per strategy, which may rely on ID, version, or Persistable.

**Is Pageable treated like a regular filter value?**

No. It is a special control parameter in supported signatures.

**Can MongoMappingContext be used to describe all JPA mappings?**

No. JPA has its own metamodel and integration; use the abstraction appropriate for the store.

## 19. What to Keep in Mind When Reading Repository Infrastructure

Always separate three questions: which type the repository manages, how the entity is mapped, and what result shape each method needs to return.

RepositoryMetadata, entity metadata, and QueryMethod complement one another. They help the proxy understand the contract and choose a handling path, while the store module and underlying infrastructure execute queries, conversions, and data access.

This distinction lets you extend repositories and work with projections, pagination, QBE, and auditing without confusing Java structure with the actual state of the data store.
