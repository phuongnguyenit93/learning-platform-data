# CamelCase Splitting Rules, Underscores, and Ambiguous Property Names

A method like `findByAddressZipCode` can represent a condition on `addressZipCode` or on `address.zipCode`. Spring Data does not rely on the author's intent to choose. The infrastructure parses method names according to rules and the Java type model it sees.

In the **Method Name Derivation** chapter of module `SPRING_DATA_COMMONS`, this lesson explains how property paths are resolved, when `_` is needed, and why a method name can remain valid after a model edit yet query a different property. The shared resolution rules form the foundation; whether that path can be turned into a query and executed also depends on each store module.

## 1. Separating the Problem into Two Layers

A derived query has grammar at the whole-method level and rules at the property-path level.

For example:

```java
List<Customer> findByAddressZipCodeAndActiveTrue(String zipCode);
```

Conceptually, the condition part contains:

```text
AddressZipCode  -> a property expression
And             -> condition conjunction
Active + True   -> active property with a true check
```

After identifying the query parts, the framework also has to resolve `AddressZipCode` into a valid path starting from domain type `Customer`.

| Question | Example | Which Concern? |
| --- | --- | --- |
| Is the method a find, count, or existence check? | `find…By`, `count…By`, `exists…By` | Query subject |
| What are the conditions and operators? | `And`, `Or`, `LessThan`, `True` | Predicate and keywords |
| Which property does the condition refer to? | `AddressZipCode` | Property path |
| Does the store support that query operation? | Comparisons, relationship traversal, pagination | Store module capability |

This lesson focuses on property paths. Successfully resolving a property name is not yet proof that every keyword and relationship traversal is supported by the store.

## 2. Use Java Property Names, Not Column Names

Consider a JPA-specific example:

```java
@Entity
class Customer {

    @Id
    private Long id;

    @Column(name = "postal_code")
    private String postalCode;

    // Getters, constructors, and other details omitted.
}
```

The standard query method name is:

```java
List<Customer> findByPostalCode(String postalCode);
```

Do not change it to `findByPostal_code` just because the column is named `postal_code`. Column names are store mapping details; property expressions in derived queries are based on names in the Java model.

The same principle applies when a module maps `postalCode` to a different storage field name. How mappings are declared and their level of support depend on the module, yet physical field names do not automatically replace property names in the method.

In subsequent sections, classes containing only field declarations are simplified models to illustrate paths. They do not yet supply full annotations, constructors, accessors, or storage configuration for a specific store. In real applications, identify the exact property names recognized by the store's metadata; fields and getters can affect those names depending on the mapping mode.

## 3. First Rule: Try Matching the Full Name

Suppose you have the model:

```java
class Customer {
    String addressZipCode;
    Address address;
}

class Address {
    String zipCode;
}
```

And the method:

```java
List<Customer> findByAddressZipCode(String value);
```

Spring Data first tries to find a property matching the entire expression `AddressZipCode`, according to property name recognition rules. In this model, `Customer.addressZipCode` exists, so it takes precedence.

The result is:

```text
findByAddressZipCode
        └───────────> Customer.addressZipCode
```

Not:

```text
Customer.address.zipCode
```

**A direct property matching the full name takes precedence over a nested path that could be formed by CamelCase splitting.** Having multiple uppercase letters in a method name does not mean the framework always splits it into multiple properties.

### 3.1. Parameter Variable Names Do Not Select the Path

Both methods below have the exact same property name part:

```java
List<Customer> findByAddressZipCode(String nestedZipCode);

List<Customer> findByAddressZipCode(String flatAddressZipCode);
```

These are two alternative ways of writing it, not two overloads that can coexist in the same interface with the same signature. Renaming the Java parameter does not make the framework switch from `addressZipCode` to `address.zipCode`.

Passed values also do not determine property path selection. Selection is based on the method name and type metadata, not on whatever data happens to be in the database.

### 3.2. Return Type Does Not Resolve This Ambiguity

Changing `List<Customer>` to a projection is not a way to specify using the direct property or the nested property. Condition resolution and result-shape handling are separate responsibilities.

## 4. When No Full Match Exists: Split CamelCase from Right to Left

Now remove the direct `addressZipCode` property:

```java
class Customer {
    Address address;
}

class Address {
    String zipCode;
}
```

The expression `AddressZipCode` does not match a direct property of `Customer`. The algorithm tries splitting at CamelCase boundaries, starting from the right.

### 4.1. Steps with AddressZipCode

| Step | Segment Checked on `Customer` | Remainder | Outcome in the Model Above |
| --- | --- | --- | --- |
| 1 | `addressZipCode` | None | Does not exist |
| 2 | `addressZip` | `Code` | Head does not exist |
| 3 | `address` | `ZipCode` | Head exists; continue on type `Address` |
| 4 | `zipCode` on `Address` | None | Exists; path complete |

Result:

```text
Customer.address.zipCode
```

"From right to left" refers to the positions tried when splitting the expression, not traversing the model backwards from the last property to the first. The framework still starts from the domain type and follows the type of each resolved property.

### 4.2. The Tail Continues Resolving on the Newly Found Type

For a longer path, such as `Customer.address.country.code`, the remainder must continue resolving on `Address`, and then on `Country`.

It does not look up `country` and `code` directly on `Customer` after choosing `address`. Each segment changes the type under examination.

```mermaid
flowchart TD
    A["Property expression and current type"] --> B{"Is there a property matching the full expression?"}
    B -->|Yes| C["Select direct property"]
    B -->|No| D["Try splitting CamelCase from the right"]
    D --> E{"Does the head have a matching property?"}
    E -->|No| F["Try a split position further left"]
    F --> E
    E -->|Yes| G["Resolve the tail on the head property's type"]
    G --> H["Assemble into path or report tail error"]
```

This is a simplified responsibility diagram, not the parser's complete source code. The number of split positions is finite; when no valid path can be found, resolution fails.

## 5. Properties with Similar Prefixes Can Lead to the Wrong Branch

Consider another model:

```java
class Customer {
    Address address;
    AddressZip addressZip;
}

class Address {
    String zipCode;
}

class AddressZip {
    String value;
}
```

`Customer` has no `addressZipCode`, yet it has both `address` and `addressZip`.

For `findByAddressZipCode`, the first split position after full-name matching fails is:

```text
AddressZip | Code
```

The head matches `Customer.addressZip`. The resolver continues looking for `code` on `AddressZip`, but this type only has `value`, so resolution can fail on that branch.

The existence of `Customer.address.zipCode` does not mean the algorithm searches every combination and picks whichever path the author intended. Do not treat property path resolution as an exhaustive search across all possible paths in the model.

If `AddressZip` also had `code`, the method could be valid yet choose:

```text
Customer.addressZip.code
```

instead of:

```text
Customer.address.zipCode
```

These are two different kinds of risk:

| Model on the Chosen Branch | Consequence |
| --- | --- |
| Missing the target tail property | May fail with a query creation error |
| Has the tail property, but differs from business intent | Query may be created successfully yet target the wrong path |

The second case is harder to notice because no exception is necessarily thrown.

## 6. Using Underscores to Specify Traversal Points

To explicitly express the path `address.zipCode`, declare:

```java
List<Customer> findByAddress_ZipCode(String zipCode);
```

The `_` places a boundary between `Address` and `ZipCode`:

```text
Address_ZipCode
   │       │
   │       └── on type Address: zipCode
   └────────── on type Customer: address
```

In the earlier models, this notation avoids having the full name matched to `addressZipCode`, or having the head selected as `addressZip`.

### 6.1. `_` Is a Path Boundary

Compare:

| Method Name | Path Expressed When Matching Segments Exist |
| --- | --- |
| `findByAddressZipCode` | Depends on full-name precedence and CamelCase splitting |
| `findByAddress_ZipCode` | `address`, then resolve `ZipCode` on its type |
| `findByAddress_Zip_Code` | `address.zip.code` |

`Address_Zip_Code` is not an alternate spelling of `Address_ZipCode`. It requires an intermediate property `zip`, followed by property `code` on `zip`'s type.

If `Address` only has `String zipCode`, adding `_` between `Zip` and `Code` causes the method to no longer match that model accurately.

### 6.2. Each Part Can Still Be Parsed Further

Placing `_` only fixes the explicitly marked boundaries. It does not turn every remaining part into an indivisible literal name that is never split.

In `Address_ZipCode`, the framework already knows it must traverse `address`. On type `Address`, if `zipCode` exists, it matches directly; otherwise, the `ZipCode` segment can still be resolved via CamelCase rules, such as into `zip.code` when the model allows.

To make all three segments explicit, use `Address_Zip_Code`. The spelling must match the actual type structure, not just how the method name looks.

### 6.3. `_` Does Not Change Condition Conjunctions

Example:

```java
List<Customer> findByAddress_ZipCodeAndActiveTrue(String zipCode);
```

`_` specifies the path for one property expression. `And` still joins that expression with the condition on `active`. `_` does not create logical parentheses, does not alter precedence between `And` and `Or`, and does not replace derived query keywords.

## 7. snake_case Field Names Are Not a Convenient Convention

Suppose the Java model actually has the field:

```java
class Customer {
    String first_name;
}
```

Do not assume `findByFirst_name` will definitely query the `first_name` field directly. `_` has a special role in property-path grammar and can be interpreted as a path split point.

A much cleaner organization is:

```text
Java property name: firstName
Storage name:       first_name
Method name:        findByFirstName
```

Use the store's mapping mechanism to bridge the two names instead of bringing column naming conventions into Java property names.

If you are working with a legacy model that cannot be renamed, check query mechanisms supported by the module, such as declared queries or custom repository fragments. Do not invent a blanket escaping rule by doubling every `_` in arbitrary positions.

Doubling `_` has one specific case involving properties that begin with `_`, explained separately below; it is not a general escape rule for arbitrary snake_case names.

## 8. Properties Starting with `_` and Double Underscores `__`

Spring Data has a rule for handling property names that begin with an underscore. That underscore must be retained in the property expression.

Model example:

```java
class Account {
    String _name;
    User user;
}

class User {
    String name;
    String _name;
}
```

Illustrative methods:

```java
List<Account> findBy_name(String name);

List<Account> findByUser_Name(String name);

List<Account> findByUser__name(String name);
```

| Method | Intended Path |
| --- | --- |
| `findBy_name` | `Account._name` |
| `findByUser_Name` | `Account.user.name` |
| `findByUser__name` | `Account.user._name` |

In `User__name`, both the boundary after `user` and the leading `_` of `_name` need to be represented. Thus, two consecutive underscores have a different meaning from a single underscore in this example.

Do not let formatters, name generators, or search-and-replace tools automatically collapse `__` into `_`. Doing so can change the path from `user._name` to `user.name` in a model containing both properties.

Such names are less common than standard camelCase. When using them in a project, verify the exact property name recognized by your version's metadata and mapping mechanism, rather than just looking at fields in a simplified snippet.

## 9. All-Uppercase Names and Names with an Uppercase Second Letter

Not every property name is formed by lowercasing all letters. JavaBeans conventions and property lookup have cases where uppercase names must be preserved.

### 9.1. All-Uppercase Properties

Example:

```java
class DirectoryEntry {
    UserDetails USER;
}

class UserDetails {
    String name;
}
```

When metadata recognizes the property as `USER`, that exact uppercase name can be used. Nested paths should be marked explicitly with `_`, for example:

```java
List<DirectoryEntry> findByUSER_name(String name);
```

The expression represents `USER.name`, not a request to automatically lowercase `USER` to `user`.

A similar situation can appear with acronyms like `URL`. Do not assume `URL`, `Url`, and `url` are always three equivalent spellings of the same property. Check the actual property name exposed by the model and metadata.

### 9.2. Properties with an Uppercase Second Letter

Consider:

```java
class Container {
    String qCode;
    Code q;
}

class Code {
    String code;
}
```

For property `qCode`, the expression starting with two uppercase letters is `QCode`:

```java
List<Container> findByQCode(String value);
```

When `qCode` exists, the full name takes precedence over splitting into `q.code`.

To specify the nested path:

```java
List<Container> findByQ_Code(String value);
```

| Expression | In the Model Above |
| --- | --- |
| `QCode` | Prefers `qCode` |
| `Q_Code` | Traverses `q`, then `code` |

If `qCode` is removed leaving only `q.code`, the expression `QCode` can be resolved to the nested path via splitting rules. That is also why adding a direct property later can change how a method name is interpreted.

### 9.3. Check Both Fields and Accessors

A model with field `qCode` but accessors following a different convention can create confusion when inspecting property names. JavaBeans does not simply always lowercase the first letter when a name starts with two uppercase letters.

When encountering this case, inspect the name used by metadata, the store's field/property access mode, and the generated accessors. Simply changing `QCode` to `Qcode` by guesswork can make the method look for a different name.

## 10. Model Changes Can Change Query Meaning Without Changing the Method

Suppose the initial version only has:

```text
Customer
  address
    zipCode
```

The method `findByAddressZipCode` resolves to `address.zipCode`.

Later, the team adds a direct property:

```text
Customer
  addressZipCode
  address
    zipCode
```

The method name has not changed, yet the full-name precedence rule can make it switch to `addressZipCode` when the query is regenerated.

### 10.1. Test Data Must Distinguish the Two Paths

If both properties always hold the same value in test data, choosing the wrong path can go undetected.

A distinguishing dataset might be:

| Customer | `addressZipCode` | `address.zipCode` |
| --- | --- | --- |
| A | `700000` | `100000` |
| B | `100000` | `700000` |

Searching for code `700000` will return two different result sets depending on which path was selected. This is how to design meaningful behavioral tests rather than merely checking whether the repository starts up.

### 10.2. Use Explicit Names When a Nested Path Is Intended

If the business requirement is the postal code inside the address, `findByAddress_ZipCode` makes that boundary clear. Adding `addressZipCode` on the root will not turn `Address_ZipCode` into the direct property of the same name.

However, if the internal structure of `Address` changes further, the path must still be checked. `_` states intent at the boundaries where it is placed; it does not make a repository immune to every model change.

## 11. Placing This Rule Within Commons' Scope

In Spring Data infrastructure, derived query parsing typically involves `PartTree`, `Part` instances, and `PropertyPath` mechanics. The store module uses the parsed result to build an appropriate query.

Distinguish the levels:

| Level | What to Determine |
| --- | --- |
| Method name splitting | Subject, conditions, keywords |
| Property path resolution | Whether each property and intermediate type is recognized |
| Query generation for the store | Whether that path and operator can be expressed |
| Execution and mapping | Whether data, result types, and resources fulfill the contract |

For example, the same model-level path `address.zipCode` may correspond to an embedded value, an association, or a nested document. Query translation, join capability, and missing/null semantics cannot be inferred from CamelCase naming alone.

`_` does not instruct JPA to use a specific join type, does not eagerly load associations, and does not guarantee a document store supports querying across arbitrary references.

### 11.1. Applies Only When the Method Enters the Derived Query Path

A method implemented by a custom fragment or having a declared query selected by lookup strategy does not necessarily have its query built from its name via the path described above.

If adding `_` does not change behavior, verify whether the method actually goes through derived query execution or another implementation. Do not infer solely from the method name that it is definitely derived.

Query by Example also expresses criteria via probes and matchers within store capabilities; not all of its criteria are derived from splitting method names.

### 11.2. Pageable and Sort Do Not Alter Condition Property Paths

Example:

```java
Page<Customer> findByAddress_ZipCode(
    String zipCode,
    Pageable pageable
);
```

`Pageable` controls paging and sorting when supported by the store, while `Address_ZipCode` is still resolved by property path rules. Adding control parameters does not fix a wrong property expression.

Property name strings passed to another API, such as `Sort.by(...)`, have their own acceptance and handling rules in the corresponding infrastructure. Do not mechanically copy `_` from method names into path strings of every API.

## 12. Diagnosing Ambiguous Names with a Short Workflow

### Step 1: Separate the property part from the rest of the grammar

For `findByAddressZipCodeAndActiveTrue`, examine `AddressZipCode` on its own. Do not look for a property named `addressZipCodeAndActiveTrue` on the domain type.

Exact keyword splitting depends on Spring Data's grammar; if property names overlap with special keywords, check how the method is actually parsed instead of splitting by intuition.

### Step 2: List the actual properties of each type

Write down the paths that could cause confusion:

```text
Customer.addressZipCode
Customer.addressZip.code
Customer.address.zipCode
```

Do not substitute column names or JSON field names returned by the application's API into this list.

### Step 3: Simulate match precedence

Try the full name first, then try CamelCase split positions from right to left. When selecting a head, switch to the exact type of that head to inspect the tail.

If a head exists but the tail is invalid, do not assume the parser will backtrack and pick another path matching business intent.

### Step 4: Place `_` only at boundaries where needed

Compare `Address_ZipCode` with `Address_Zip_Code` against the type model, not by which name looks more readable. For properties starting with `_`, preserve that underscore when representing a nested path.

### Step 5: Verify the chosen query path and test data

If the method uses a declared query or custom implementation, inspect that execution path first. If it is a derived query, use data that distinguishes competing property paths to confirm intended behavior in an appropriate test environment.

### Step 6: Read the cause of query-creation errors

`PropertyReferenceException` or a query-creation exception can indicate the unfound segment and the type under inspection. If the message says `AddressZip` has no `code`, look at why the parser entered `addressZip` instead of `address`.

Exception messages and structure depend on the version; check against the exact dependency when reading source code. Property resolution errors can occur during repository creation before the database ever receives a query.

## 13. Misconceptions That Lead to Wrong Fixes

| Misconception | What to Replace It With |
| --- | --- |
| Every uppercase letter opens a new property | Full-name matching takes precedence first; splitting happens only when needed |
| The parser tries all paths and picks whichever has data | Selection relies on names and types, not data values |
| `AddressZipCode` always means `address.zipCode` | It may match a direct property or another branch |
| `_` only makes method names easier to read | It carries property-path delimiter semantics |
| `Address_Zip_Code` is the same as `Address_ZipCode` | The two names describe different boundaries |
| Using snake_case column names in methods is right | Use Java property names and store mappings |
| Doubling `_` escapes any field name | `__` has a specific role when joining a path to a property starting with `_` |
| Renaming a parameter variable changes the selected property | Property paths come from the method name and metadata |
| Repository startup succeeding proves the path is right | Another path may also be valid; test with distinguishing results |
| Resolving a path means every store can query it | Check store module capabilities and semantics |

## 14. Method-Name Reading Exercises

### Exercise A: Both a direct property and a nested path exist

The model has `Customer.addressZipCode` and `Customer.address.zipCode`. The method is `findByAddressZipCode`.

**Analysis:** the full name matches `addressZipCode`, so the direct property takes precedence. If you need the nested path, use `findByAddress_ZipCode` and verify the store supports that path.

### Exercise B: A longer head leads into the wrong branch

The model has `addressZip` and `address`, without `addressZipCode`. The type of `addressZip` has no `code`; the type of `address` has `zipCode`.

**Analysis:** the split `AddressZip | Code` can select the head `addressZip` and then fail on the tail. Do not assume the framework will automatically pick `address.zipCode`. Mark the boundary with `Address_ZipCode`.

### Exercise C: Double underscore differs from single underscore

The model has both `Account.user.name` and `Account.user._name`.

**Analysis:** `findByUser_Name` targets `user.name`; `findByUser__name` preserves the leading `_` of `_name`. Do not collapse the two underscores into one.

### Exercise D: qCode and q.code

The model has `String qCode` and `Code q`, where `Code` has `String code`.

**Analysis:** `findByQCode` prioritizes the direct property `qCode`. For `q.code`, use `findByQ_Code`.

### Exercise E: Confusing storage name with property

An entity has property `postalCode` mapped to column `postal_code`. The author writes `findByPostal_Code`.

**Analysis:** `_` can cause the parser to look for path `postal.code`, not the column name `postal_code`. The method following the Java property is `findByPostalCode`.

### Exercise F: Adding a new property after a refactor

Initially `AddressZipCode` resolved to `address.zipCode`; later, `addressZipCode` is added at the root of the model.

**Analysis:** full-name precedence can make the method change meaning when queries are regenerated. Data with distinct values on the two paths is needed to catch this, and you should consider using a boundary-explicit name if business logic requires the nested path.

## 15. Self-Check Before Finalizing a Derived Query

1. Am I using the Java property name or the storage name?
2. Does any direct property match the full expression and shadow a nested path?
3. When splitting right to left, does a longer prefix exist that causes the wrong branch to be chosen?
4. Do the `_` delimiters I placed accurately describe each intermediate type?
5. Are there names starting with `_`, all uppercase, or with an uppercase second letter that must be preserved accurately?
6. Does the method actually use derived queries, or does it go through a declared query/fragment?
7. Does the store support this path, operator, and return type?
8. Does test data distinguish competing property paths?

For an ambiguous name, write out the intended path such as `customer.address.zipCode`, verify each segment against the model, and then name the method to express the exact boundaries. This keeps query intent clear as the repository grows and the data model evolves.
