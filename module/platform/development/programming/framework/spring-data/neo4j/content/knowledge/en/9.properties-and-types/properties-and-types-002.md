# Strings, Integers, Floats, Booleans, and Value Range Limits

When mapping entities with Spring Data Neo4j (SDN), the Java type of each property must match the property type stored by Neo4j and the business rules of the application. Strings, integers, floats, and booleans are the basic types commonly found in nodes. However, choosing the right data type is only the first step: an inventory quantity must also be non-negative, a rating must fall within the allowed range, a name must have a reasonable length, and a required status must be provided.

This lesson explains how to choose Java types, Neo4j storage limits, how to represent missing values, how to validate value ranges with Bean Validation, and how to protect data when writing via repositories or Cypher.

## Neo4j Property Types and Java Types in SDN

Neo4j stores properties using primitive data types supported by the graph database. SDN converts between Java types in entities and corresponding property types when reading or writing nodes.

| Common Java Type | Neo4j Property Type | Example |
|---|---|---|
| **String** | **STRING** | "Neo4j" |
| **Integer**, **int** | **INTEGER** | 42 |
| **Long**, **long** | **INTEGER** | 9000000000 |
| **Float**, **float** | **FLOAT** | 3.14 |
| **Double**, **double** | **FLOAT** | 3.1415926535 |
| **Boolean**, **boolean** | **BOOLEAN** | true |

Neo4j does not store Integer and Long as separate types: both are stored as 64-bit integers. Similarly, Neo4j's FLOAT property is a 64-bit double-precision floating-point number. If you use Java Float, precision is already limited to 32-bit before the value is written; for floating-point data requiring better precision, Double is usually the better choice.

Java types should be chosen based on semantics and data range. A small item quantity may fit in Integer, but large counts, monetary amounts in minor units, or values that could exceed 32-bit limits should consider Long. For toggle flags, use Boolean. For names, codes, and textual content, use String.

## Strings: Content, Length, and Normalization

String is suitable for textual data such as names, product codes, emails, code-based statuses, and short descriptions. Neo4j stores strings as type STRING; you should not store a numeric value as a string if you need numeric comparisons, numeric sorting, or summation.

For example, a product code should be a string because it is an identifier that may contain letters, leading zeros, or separators:

~~~cypher
CREATE (:Product {
    sku: "SKU-00042",
    name: "Graph Database Handbook",
    status: "ACTIVE"
});
~~~

If sku is stored as a numeric type, the value 00042 could lose its leading zeros and the code would no longer keep its proper format. Identifiers, phone numbers, postal codes, and account numbers should generally be treated as strings if the application does not perform arithmetic operations on them.

### Valid Length and Content

A string can be type-valid yet violate business rules. For example:

- A product name must not be blank and may be limited to a maximum of 120 characters.
- An SKU must follow an agreed-upon code format.
- An email must be validated for format before saving.
- A status code may only accept values from the valid status set.

You can use Jakarta Bean Validation on a request DTO:

~~~java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

public record CreateProductRequest(
    @NotBlank
    @Size(max = 120)
    String name,

    @NotBlank
    @Size(max = 32)
    @Pattern(regexp = "[A-Z0-9-]+")
    String sku
) {
}
~~~

@NotBlank rejects null, empty, or whitespace-only strings. @Size limits length. @Pattern validates format using a regular expression. These annotations only take effect when the application layer actually triggers Bean Validation, for example when a controller uses @Valid on a request body and the project has the corresponding validation dependency.

~~~java
@PostMapping("/products")
public Product create(@Valid @RequestBody CreateProductRequest request) {
    return productService.create(request);
}
~~~

String data should be normalized before applying uniqueness rules: trim outer whitespace, standardize case for case-insensitive codes, and normalize Unicode if business logic requires it. Neo4j compares strings by their stored value; SKU-42 and sku-42 are two different values. If a code must be unique case-insensitively, you can store an additional normalized property such as skuNormalized and place a uniqueness constraint on that property.

### Empty Strings, Null, and Missing Properties

In Neo4j, a property with a null value is not stored as a property. In Cypher, the statement SET p.description = null removes the description property from the node. An empty string "" is a real string value and differs from a non-existent property.

The following three states have different meanings:

| State | Meaning |
|---|---|
| p.description = "Useful book" | Has a description |
| p.description = "" | Has property, but content is empty |
| No p.description | Not provided yet or not applicable |

Decide clearly which fields are required and which are optional. For required fields, validate using @NotBlank or an equivalent rule. For optional fields, avoid automatically replacing missing values with empty strings if doing so erases the "unknown" meaning.

## Integers: Quantities, Counters, and Discrete Values

Neo4j stores integers as 64-bit signed INTEGER. The storage range is:

\[
-2^{63} \leq n \leq 2^{63}-1
\]

That is from -9,223,372,036,854,775,808 to 9,223,372,036,854,775,807. Java int only has a 32-bit range, whereas long has a 64-bit range. If you use Integer, the value must still stay within Java int bounds even though Neo4j can store larger numbers.

Fields suited for integers:

- Inventory quantities.
- View counts, retry counts, or counters.
- Sequence numbers, item quantities in an order.
- Monetary prices in minor units when currency and precision rules have been defined.
- Weight in grams or distance in a chosen integer unit.

Product entity example:

~~~java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Product")
public class Product {

    @Id
    private String sku;

    private String name;
    private Long stockQuantity;
    private Long priceVnd;
    private Long weightGrams;

    protected Product() {
    }

    public Product(
            String sku,
            String name,
            Long stockQuantity,
            Long priceVnd,
            Long weightGrams) {
        this.sku = sku;
        this.name = name;
        this.stockQuantity = stockQuantity;
        this.priceVnd = priceVnd;
        this.weightGrams = weightGrams;
    }

    public String getSku() {
        return sku;
    }

    public Long getStockQuantity() {
        return stockQuantity;
    }

    public void setStockQuantity(Long stockQuantity) {
        this.stockQuantity = stockQuantity;
    }
}
~~~

In this example, stockQuantity is an integer count, priceVnd is a monetary amount in Vietnamese Dong, and weightGrams is weight in grams. Representing values in integer units avoids floating-point errors in monetary calculations. If the application supports multiple currencies, store the currency code and determine the number of decimal digits according to each currency's rules; do not assume all currencies have two decimal places.

### Type Limits vs. Business Limits

A data type's storage limits differ from the limits allowed by the domain. Neo4j and Java can store negative numbers, but inventory quantity typically cannot be negative. A quantity may fit within Long range while business rules allow at most one million units.

For example, domain rules specify:

| Property | Recommended Type | Value Range |
|---|---|---|
| stockQuantity | Long | 0 to 1,000,000 |
| priceVnd | Long | 0 to defined business limit |
| weightGrams | Long | Greater than 0 |
| retryCount | Integer | 0 to 10 |

Do not rely on the Long type alone to conclude that an inventory quantity is valid. Data types only prevent values from exceeding technical bounds; the application must validate business bounds.

## Floats: Measurements, Scores, and Floating-Point Errors

Neo4j stores floating-point numbers using 64-bit FLOAT. In Java, Double is usually the appropriate choice to map this type directly. Floats are useful for measurement values or calculated results such as:

- Average rating scores.
- Ratios or probabilities.
- Temperatures, coordinates, or measurements with decimal parts.
- Weights or coefficients in algorithms.

In the **Product** entity declared above, you can add an average rating property:

~~~java
private Double averageRating;
~~~

If a rating is only allowed between 0 and 5, Double can still store values like 7.8 or -1.0. Therefore, value range validation is needed:

~~~java
import jakarta.validation.constraints.DecimalMax;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotNull;

public record UpdateRatingRequest(
    @NotNull
    @DecimalMin("0.0")
    @DecimalMax("5.0")
    Double averageRating
) {
}
~~~

### Do Not Use FLOAT for Money Requiring Exact Precision

Floating-point numbers represent many decimal numbers as binary approximations. Therefore, monetary operations such as addition, subtraction, or comparison can encounter rounding errors if Float or Double is used.

Do not store monetary values requiring precision directly as Double. You can store monetary amounts as integers in a defined minor unit, such as priceVnd = 199000, or use a standardized decimal convention converted explicitly at the application layer. When arbitrary decimal digits are needed, BigDecimal is suitable for calculations in Java, but Neo4j has no corresponding native decimal property type; you must decide how to serialize and restore the value before mapping.

Do not round data arbitrarily when saving. Define scale, rounding rules, and units upfront in the data contract, then apply them consistently across APIs, services, and queries.

## Boolean: True or False Flags

Boolean in Java maps to Neo4j's BOOLEAN property. This type fits simple flags:

- active: whether the account is active.
- published: whether the content has been published.
- verified: whether the information has been verified.
- deleted: whether the record has been marked for deletion.

Example:

~~~cypher
CREATE (:Account {
    accountId: "ACC-1042",
    active: true,
    verified: false
});
~~~

Boolean only has two true values: true and false. If you need to represent a third state such as "undetermined", do not force it into false. Decide to use an optional property (no value when unknown), a status enum, or an explicit state model.

### boolean or Boolean?

| Java Type | Nullable? | Suitable When |
|---|---|---|
| boolean | No | The value is always required and always true/false |
| Boolean | Yes | You need to distinguish true, false, and no value yet |

Primitive boolean defaults to false, so if left unassigned, the application might accidentally record a false state when business logic intends to represent "not set yet". Use Boolean when you need to distinguish an unprovided value from false. Use Bean Validation @NotNull if the API requires the client to send this flag.

## Validating Value Ranges with Bean Validation

Bean Validation helps validate input data at the application boundary before writing to Neo4j. Some commonly used annotations:

| Annotation | Purpose | Example |
|---|---|---|
| @NotNull | Value must not be null | Required status |
| @NotBlank | String must not be null, empty, or whitespace-only | Product name |
| @Size(min, max) | Limits string length or collection size | SKU maximum 32 characters |
| @Min, @Max | Limits integer values | Inventory from 0 to 1,000,000 |
| @Positive, @PositiveOrZero | Number must be positive or non-negative | Weight, quantity |
| @DecimalMin, @DecimalMax | Limits decimal number values | Rating from 0 to 5 |
| @Pattern | Validates string against regex | Code containing only uppercase letters, digits, and hyphens |

Full request example for product creation:

~~~java
import jakarta.validation.constraints.DecimalMax;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

public record CreateProductRequest(
    @NotBlank
    @Size(max = 120)
    String name,

    @NotBlank
    @Size(max = 32)
    @Pattern(regexp = "[A-Z0-9-]+")
    String sku,

    @NotNull
    @Min(0)
    @Max(1_000_000)
    Long stockQuantity,

    @NotNull
    @Min(0)
    Long priceVnd,

    @NotNull
    @DecimalMin("0.0")
    @DecimalMax("5.0")
    Double averageRating,

    @NotNull
    Boolean active
) {
}
~~~

When the controller receives the request, trigger validation with @Valid:

~~~java
@PostMapping
public Product create(@Valid @RequestBody CreateProductRequest request) {
    return productService.create(request);
}
~~~

For the annotations to work, the project needs a Bean Validation implementation, usually provided via Spring Boot's validation starter. Place validation at the ingestion and service layers so different write paths share the same rules. If an import or batch job bypasses the controller, that job must still invoke the validator or check the data before writing.

Bean Validation does not automatically protect every Cypher command. A script executed directly in Neo4j, an ETL tool, or another service may write data without passing through the controller. Therefore, additional rules at the database layer and data verification processes are needed.

## Protecting Data Types with Neo4j Constraints

Neo4j supports constraints such as uniqueness, existence, and property type constraints. They can enforce certain rules at the database layer even when data is written from multiple applications.

Example uniqueness constraint for SKU:

~~~cypher
CREATE CONSTRAINT product_sku_unique IF NOT EXISTS
FOR (p:Product)
REQUIRE p.sku IS UNIQUE;
~~~

In Neo4j versions and editions that support property type constraints, you can require a property to exist with a specific type, for example:

~~~cypher
CREATE CONSTRAINT product_stock_type IF NOT EXISTS
FOR (p:Product)
REQUIRE p.stockQuantity IS :: INTEGER;
~~~

Availability of property type constraints and property existence constraints depends on the Neo4j version, edition, and environment. Check the documentation for the deployed DBMS version before adding them to migrations. A uniqueness constraint is not the same as a value range constraint.

Neo4j does not provide a general SQL-equivalent CHECK expression to declare arbitrary conditions such as stockQuantity >= 0 or averageRating <= 5. Min/max limits must be checked at the application layer, in import pipelines, and in controlled data-write procedures. Verification queries can be used to detect violating data:

~~~cypher
MATCH (p:Product)
WHERE p.stockQuantity IS NULL
   OR p.stockQuantity < 0
   OR p.stockQuantity > 1000000
RETURN p.sku, p.stockQuantity;
~~~

This query finds products missing an inventory quantity or having a quantity outside the 0 to 1,000,000 range. It can be run periodically as a data quality check, especially after imports or migrations.

## Enforcing the Same Rules Across Repositories and Cypher

Both repositories and Cypher can write properties. If only the controller validates data, other write commands may introduce invalid values. Consolidate business rules in a shared service or validator, and ensure import tasks and direct Cypher follow the same contract.

For example, updating stock should validate input before calling the repository:

~~~java
@Transactional
public Product updateStock(String sku, long newQuantity) {
    if (newQuantity < 0 || newQuantity > 1_000_000) {
        throw new IllegalArgumentException("Stock quantity is outside the allowed range");
    }

    Product product = products.findById(sku)
        .orElseThrow(() -> new ProductNotFoundException(sku));

    product.setStockQuantity(newQuantity);
    return products.save(product);
}
~~~

If using Cypher directly, use parameters and write only after conditions are checked in the execution flow:

~~~cypher
MATCH (p:Product {sku: $sku})
WHERE $newQuantity >= 0
  AND $newQuantity <= 1000000
SET p.stockQuantity = $newQuantity
RETURN p;
~~~

If the condition is not satisfied, the query does not update the node and returns no result. The service needs to check the number of updated records to distinguish a non-existent SKU from an invalid quantity. For critical operations, return a clear business error instead of silently treating no results as success.

## Converting and Cleaning Legacy Data

When changing a property type, do not convert data immediately without auditing it first. For example, a legacy system might store stockQuantity as the string "120"; the new entity declares Long. Unconvertible values, nulls, whitespace, and out-of-range numbers must be identified before migration.

You can find non-digit string values with Cypher:

~~~cypher
MATCH (p:Product)
WHERE p.stockQuantityText IS NOT NULL
  AND NOT p.stockQuantityText =~ '^[0-9]+$'
RETURN p.sku, p.stockQuantityText;
~~~

After data has been inspected and cleaned, it can be converted using toInteger() in a controlled migration:

~~~cypher
MATCH (p:Product)
WHERE p.stockQuantityText IS NOT NULL
SET p.stockQuantity = toInteger(p.stockQuantityText)
RETURN count(p) AS migrated;
~~~

Do not run this migration before handling malformed values or numbers exceeding integer bounds. Back up data, test on a copy, verify the count of migrated nodes, and delete the old property only after the new application reads the data properly.

## Common Mistakes

| Mistake | Consequence | Solution |
|---|---|---|
| Storing SKUs or phone numbers as numeric types | Loss of leading zeros or character formatting | Use String |
| Storing quantities as String | Comparisons and sorting may use lexicographical order | Use Integer or Long |
| Using Double for money requiring exact precision | Floating-point errors during calculations | Use integers in a defined minor currency unit |
| Relying solely on Long to ensure non-negative inventory | Negative values can still be saved | Add range validation |
| Using primitive boolean for potentially unknown states | Default false value hides the unset state | Use Boolean or a status enum |
| Treating empty strings like missing properties | Loss of distinction between "entered empty" and "not provided" | Explicitly define null, empty, and required |
| Validating only in the controller | Batch jobs or direct Cypher can write invalid data | Use shared validators/services and guard other write paths |
| Assuming data type constraints enforce min/max | Type-valid but out-of-range values are still saved | Validate min/max in the application and data pipelines |

## Hands-on Exercise

For the Product entity in a sales system, choose data types and value ranges for the following properties:

1. sku: code that may contain letters, digits, and leading zeros.
2. name: required product name, maximum 120 characters.
3. stockQuantity: inventory quantity, from 0 to 1,000,000.
4. priceVnd: price in Vietnamese Dong, non-negative.
5. averageRating: average rating score from 0 to 5.
6. active: flag indicating whether the product is actively sold; decide whether this state is allowed to be unset.

Then perform the following steps:

- Declare the entity with appropriate Java types and a repository whose ID type matches the @Id property.
- Create a request DTO using Bean Validation to validate strings, integers, floats, and booleans.
- Create a uniqueness constraint for SKU and consider a property type constraint if supported by your Neo4j version.
- Write a query to check for products with negative inventory or out-of-bounds ratings.
- Test writing data through both the repository and Cypher with valid and invalid values to verify all write paths follow the rules.

When designing properties in Spring Data Neo4j, choose Java types aligned with Neo4j types, distinguish technical limits from business limits, and clearly define how missing values are handled. Combining application-layer validation with appropriate Neo4j constraints keeps data consistent even with multiple write sources.
