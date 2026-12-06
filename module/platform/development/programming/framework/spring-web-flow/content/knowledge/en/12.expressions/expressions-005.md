# Reading Properties, Collections, and Nested Values in Spring Web Flow Expressions

In an order checkout flow, data rarely lives in a single variable. A draft has a customer, an address, a list of items, shipping options, and metadata. A routing expression may need to read the customer's city; an action may calculate total item quantity; a view may display the first item's name. Without understanding how to access **nested properties**, **collections**, and **map values**, flow expressions easily run into null errors, wrong indices, or accidentally trigger expensive operations.

Spring Web Flow (SWF) uses an expression language to read and update data in the flow context. Examples in this article use common **Spring Expression Language (SpEL)** syntax with the corresponding SWF configuration. Exact syntax depends on the expression parser declared in `flow-builder-services`; if an application chooses Unified EL or another parser, cross-check against the active parser's syntax.

This article is part of the **Expressions** chapter of the `SPRING_WEB_FLOW` module. Content progresses from JavaBean property paths, nested objects, lists/arrays/maps, collection selection/projection, null and index handling, to placing expressions in flow XML, testing, security, and performance optimization.

## 1. Expression Context and Scopes

A flow expression does not run in a vacuum. SWF supplies an evaluation context with special objects such as `flowScope`, `viewScope`, `requestScope`, `conversationScope`, `flashScope`, `requestParameters`, and current event details. These let expressions access data according to the appropriate flow scope.

For example, if the flow has initialized `orderDraft`:

~~~xml
<var name="orderDraft" class="com.example.checkout.OrderDraft" />

<decision-state id="checkOrder">
    <if test="flowScope.orderDraft != null"
        then="reviewOrder"
        else="restartRequired" />
</decision-state>
~~~

`flowScope.orderDraft` is the draft object kept in the flow session. From there, SpEL can traverse deeper into the object's properties:

~~~xml
<if test="flowScope.orderDraft.customer.email != null"
    then="checkAddress"
    else="enterContact" />
~~~

Reading along the chain: retrieve `orderDraft` from `flowScope`, retrieve property `customer`, then read `email` on the customer. Each dot represents one property access on the preceding object.

| Expression Source | Purpose | Example |
|---|---|---|
| `flowScope` | Data needed across multiple states of a flow session | `flowScope.orderDraft` |
| `viewScope` | Data belonging to the current view-state | `viewScope.searchFilter` |
| `requestScope` | Temporary data for the request being processed | `requestScope.notice` |
| `conversationScope` | Data intentionally shared across a conversation | `conversationScope.locale` |
| `flashScope` | Short-lived notice across the next render step | `flashScope.message` |
| `requestParameters` | Request values sent by the client | `requestParameters.page` |
| `currentEvent` | Event currently being processed in the appropriate context | `currentEvent.id` |

Not every expression needs to access a scope. When using a scope, include the explicit prefix so readers know where the data comes from and how long it lives. In particular, `requestParameters` is untrusted input; never use it directly to grant permissions, calculate prices, or confirm payment status.

## 2. Reading JavaBean Properties with Dot Notation

SpEL supports property access via **property paths**. For a standard JavaBean, property `email` is read through getter `getEmail()`; boolean properties can use getter `isActive()` per JavaBean conventions.

Suppose we have this model:

~~~java
package com.example.checkout;

import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public class OrderDraft {
    private Customer customer;
    private List<OrderLine> items = new ArrayList<>();
    private Map<String, String> attributes = new HashMap<>();
    private BigDecimal shippingFee = BigDecimal.ZERO;

    public Customer getCustomer() { return customer; }
    public void setCustomer(Customer customer) { this.customer = customer; }

    public List<OrderLine> getItems() { return items; }
    public void setItems(List<OrderLine> items) { this.items = items; }

    public Map<String, String> getAttributes() { return attributes; }
    public void setAttributes(Map<String, String> attributes) {
        this.attributes = attributes;
    }

    public BigDecimal getShippingFee() { return shippingFee; }
    public void setShippingFee(BigDecimal shippingFee) {
        this.shippingFee = shippingFee;
    }
}

class Customer {
    private Address address;
    private String email;

    public Address getAddress() { return address; }
    public void setAddress(Address address) { this.address = address; }

    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }
}

class Address {
    private String city;
    private String postalCode;

    public String getCity() { return city; }
    public void setCity(String city) { this.city = city; }

    public String getPostalCode() { return postalCode; }
    public void setPostalCode(String postalCode) {
        this.postalCode = postalCode;
    }
}

class OrderLine {
    private Product product;
    private int quantity;
    private BigDecimal unitPrice;

    public Product getProduct() { return product; }
    public void setProduct(Product product) { this.product = product; }

    public int getQuantity() { return quantity; }
    public void setQuantity(int quantity) { this.quantity = quantity; }

    public BigDecimal getUnitPrice() { return unitPrice; }
    public void setUnitPrice(BigDecimal unitPrice) {
        this.unitPrice = unitPrice;
    }
}

class Product {
    private String name;
    private String sku;

    public String getName() { return name; }
    public void setName(String name) { this.name = name; }

    public String getSku() { return sku; }
    public void setSku(String sku) { this.sku = sku; }
}
~~~

Nested classes in the example are kept concise to highlight properties; in a real project, each type may live in its own file with appropriate constructors, validation, and visibility.

Some expressions reading the object graph:

~~~xml
<!-- Read customer email -->
<evaluate expression="flowScope.orderDraft.customer.email"
          result="flowScope.customerEmail" />

<!-- Read shipping city -->
<if test="flowScope.orderDraft.customer.address.city == 'Ho Chi Minh City'"
    then="localDelivery"
    else="standardDelivery" />

<!-- Read shipping fee -->
<evaluate expression="flowScope.orderDraft.shippingFee"
          result="flowScope.currentShippingFee" />
~~~

`result` in the example stores the expression's value in another scope. Ensure intermediate objects (`orderDraft`, `customer`, `address`) are initialized before deep access.

### 2.1. Property Paths Are Not Arbitrary Field Names

Standard property access expressions go through the parser's property accessor mechanism, typically based on JavaBean getters/setters. Thus:

- `customer.email` typically corresponds to `getCustomer().getEmail()`.
- `items` corresponds to `getItems()`.
- `active` may correspond to `isActive()`.

If a property name is wrong, no getter exists, or the accessor does not support the object type, evaluating the expression may throw an error. Do not guess property names from database column names; verify against the actual model API.

### 2.2. Reading Multi-Level Nested Properties

Example:

~~~xml
<if test="flowScope.orderDraft.customer.address.postalCode != null"
    then="review"
    else="completeAddress" />
~~~

An expression can traverse deep through multiple objects, but each level is a potential null point. If `customer` or `address` does not exist yet, further access can fail. Concise deep chaining does not eliminate the need to verify preconditions.

## 3. Accessing Elements of Lists, Arrays, and Maps

SpEL uses an **indexer** inside square brackets. The meaning of the index depends on the collection type.

### 3.1. Lists and Arrays

For a `List`, indexing starts at `0`. Example:

~~~xml
<!-- Quantity of the first item -->
<evaluate expression="flowScope.orderDraft.items[0].quantity"
          result="flowScope.firstItemQuantity" />

<!-- Name of the first product -->
<evaluate expression="flowScope.orderDraft.items[0].product.name"
          result="flowScope.firstProductName" />
~~~

For arrays, the index syntax is similar:

~~~text
flowScope.orderDraft.tags[0]
flowScope.orderDraft.tags[1]
~~~

Before accessing `items[0]`, ensure the list is non-null and has at least one element. If the list is empty, the expression can raise an index error; if the first element is null, reading `.quantity` afterward can also fail.

An explicit guard:

~~~xml
<decision-state id="checkItems">
    <if test="flowScope.orderDraft.items != null and
              !flowScope.orderDraft.items.isEmpty()"
        then="reviewFirstItem"
        else="emptyCart" />
</decision-state>
~~~

`and` in SpEL short-circuits, so `isEmpty()` is only called when `items` is non-null. After entering `reviewFirstItem`, the flow can read `[0]` based on the precondition just verified; if another action could modify the list between steps, check again where it is used.

### 3.2. Maps

For a `Map`, the expression inside square brackets is a **key**:

~~~xml
<!-- Map attributes has key channel -->
<if test="flowScope.orderDraft.attributes['channel'] == 'WEB'"
    then="webCheckout"
    else="otherCheckout" />

<!-- Read campaign code -->
<evaluate expression="flowScope.orderDraft.attributes['campaign-code']"
          result="flowScope.campaignCode" />
~~~

Bracket notation is especially useful when keys contain hyphens, spaces, or characters unsuitable for dot-style property paths. For ordinary keys, `attributes.channel` may be interpreted by the parser as map property access depending on the accessor; `attributes['channel']` explicitly states that it is a key.

If the key does not exist, the returned value is typically null. When using the result, check for null before calling methods or reading nested properties.

### 3.3. Comparing the Three Access Styles

| Java Construct | SpEL Syntax | Meaning |
|---|---|---|
| `customer.getEmail()` | `customer.email` | Read property |
| `items.get(0)` | `items[0]` | Read first list element |
| `tags[1]` (array) | `tags[1]` | Read second element |
| `attributes.get("channel")` | `attributes['channel']` | Read value by map key |

For a `Set`, avoid indexing as if element order were guaranteed. If positional access is needed, use a `List` or convert the data into an explicitly ordered structure.

## 4. Filtering and Transforming Collections with SpEL

When the expression parser uses SpEL and the version supports collection operators, you can perform **selection** (filtering elements) and **projection** (transforming each element).

Assume `orderDraft.items` is a list of `OrderLine` instances.

### 4.1. Selection: Retrieving Elements Matching a Condition

The `.?[ ... ]` operator filters a collection using a predicate:

~~~xml
<!-- Lines with positive quantity -->
<evaluate expression="flowScope.orderDraft.items.?[quantity gt 0]"
          result="flowScope.validItems" />

<!-- Lines with unit price greater than 500000 -->
<evaluate expression="flowScope.orderDraft.items.?[unitPrice gt 500000]"
          result="flowScope.highValueItems" />
~~~

Inside the predicate, properties like `quantity` or `unitPrice` are evaluated against each current element. You can write `#this` explicitly:

~~~text
flowScope.orderDraft.items.?[#this.quantity gt 0]
~~~

`#this` represents the element currently under evaluation. Selection over a collection normally creates a new result collection containing matching elements; it does not mutate the source collection.

### 4.2. Projection: Extracting a Property from Each Element

The `.![ ... ]` operator (written without spaces in practice: `.![expression]`) creates a new collection from the expression result on each element:

~~~xml
<evaluate expression="flowScope.orderDraft.items.![product.name]"
          result="flowScope.productNames" />
~~~

If the list has three order lines, `productNames` is a list of the three corresponding product names. Projection is useful when a view only needs one simple property rather than the entire object.

### 4.3. Selecting the First or Last Matching Element

SpEL also has selection operators:

| Operator | Meaning | Example |
|---|---|---|
| `.?[predicate]` | All elements matching condition | `items.?[quantity gt 0]` |
| `.^[predicate]` | First element matching condition | `items.^[quantity gt 0]` |
| `.$[predicate]` | Last element matching condition | `items.$[quantity gt 0]` |
| `.![expression]` | Projection; computes a value from each element | `items.![product.name]` |

Selection/projection operators are SpEL features, not universal syntax across all expression languages. If a project uses Unified EL or a custom parser, do not assume these operators exist. Also, for very large collections, avoid filtering everything in an expression when a database query can do so more efficiently.

### 4.4. Combining Collections with Flow Conditions

Example allowing review only when at least one valid order line exists:

~~~xml
<decision-state id="checkCart">
    <if test="flowScope.orderDraft.items != null and
              !flowScope.orderDraft.items.?[quantity gt 0].isEmpty()"
        then="reviewOrder"
        else="emptyCart" />
</decision-state>
~~~

In a critical flow, long expressions like this can be hard to read and depend on the returned collection type. A cleaner approach is using a read-only method or Java action to compute a flag:

~~~xml
<decision-state id="routeCart">
    <if test="cartPolicy.hasPurchasableItems(flowScope.orderDraft)"
        then="reviewOrder"
        else="emptyCart" />
</decision-state>
~~~

`cartPolicy.hasPurchasableItems(...)` should be a fast, side-effect-free check. If database queries or complex calculations are needed, place them in an appropriate action/service instead of letting an expression evaluate repeatedly unexpectedly.

## 5. Safe Access When Null Values Exist

Nested data is often incomplete. An `OrderDraft` may exist while `customer` has not been entered yet; `customer` may exist while `address` has not been created yet. The following expression can fail:

~~~xml
<if test="flowScope.orderDraft.customer.address.city == 'Da Nang'"
    then="localDelivery"
    else="standardDelivery" />
~~~

### 5.1. Guarding with Short-Circuit Conditions

A broadly compatible and readable way is checking each level upfront:

~~~xml
<if test="flowScope.orderDraft != null and
          flowScope.orderDraft.customer != null and
          flowScope.orderDraft.customer.address != null and
          flowScope.orderDraft.customer.address.city == 'Da Nang'"
    then="localDelivery"
    else="completeAddress" />
~~~

Because `and` short-circuits, later clauses are only evaluated when earlier clauses are true. However, if `city` can be null, comparing it to a string still yields false; if you need to distinguish a missing city from another city, create a separate check branch.

### 5.2. Safe Navigation in SpEL

SpEL supports the safe navigation operator `?.` in compatible Spring versions:

~~~text
flowScope.orderDraft.customer?.address?.city
~~~

When the object immediately before `?.` is null, the expression returns null instead of throwing an error at that access step. Place `?.` at **every link that may be null**. For instance, `customer?.address?.city` protects both `customer` and `address`; `customer.address?.city` can still fail if `customer` is null.

Safe navigation does not turn missing data into valid data. If the expression returns null, decide what null means for the next branch. For flows running on older parsers or non-SpEL parsers, check supported syntax; when unsure, use explicit guards.

### 5.3. Null Differs from Empty Collection

| Value | Meaning | Appropriate Check |
|---|---|---|
| `items == null` | Uninitialized or no data source | `items != null` |
| `items.isEmpty()` | Collection exists but has zero elements | `!items.isEmpty()` |
| `items[0] == null` | First element exists but element value is null | Check element before reading properties |
| `attributes['channel'] == null` | Key missing or mapped value is null | Check key/value per data contract |

Do not collapse all situations into a single expression if business behavior differs. For instance, an unloaded cart may need to display a system error, while an empty cart may invite the user to add products.

## 6. Assigning Nested Values and Type Conversion

Expressions do not just read data. SWF can use `<set>` or `<evaluate>`'s `result` attribute to write values into scope:

~~~xml
<!-- Write metadata into the draft's map -->
<set name="flowScope.orderDraft.attributes['source']"
     value="'web-flow'" />

<!-- Count order lines and save result -->
<evaluate expression="flowScope.orderDraft.items.size()"
          result="flowScope.itemCount" />
~~~

`<set>` must be placed in a valid flow definition position (such as an action hook or transition per schema). The value `'web-flow'` is a SpEL string literal; single quotes inside the XML attribute distinguish a literal from a property reference.

When writing to a nested property, intermediate objects must exist and the property must have a setter or write mechanism supported by the parser. For example, assigning `orderDraft.customer.address.city` will not automatically instantiate `customer` and `address` if they are null. Initialize the model at the start of the flow or use a service/action to build the structure beforehand.

### 6.1. Type Conversion Does Not Replace Validation

When binding a request into a model, Spring Web Flow/Spring binding infrastructure can convert strings into target types (e.g., `String` to `Integer`, `LocalDate`, or `BigDecimal`) depending on configured conversion services or property editors.

Property-reading expressions typically receive **already typed values**. Do not rely on implicit conversion to validate input. For amounts, dates, and quantities, use appropriate types, configure conversion explicitly, and validate value ranges.

Example quantity check:

~~~xml
<if test="flowScope.orderDraft.items[0].quantity gt 0"
    then="reviewOrder"
    else="correctQuantity" />
~~~

This condition assumes `items` exists, has a first element, and `quantity` was already converted to a numeric type. If the request submits an unconvertible string, that is a binding/conversion error before or during model update; do not treat it as a Boolean false condition.

## 7. Writing Readable Expressions in Flow XML

A well-written flow definition lets readers clearly see which data is retrieved, which condition is checked, and where results are stored.

~~~xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
        http://www.springframework.org/schema/webflow
        http://www.springframework.org/schema/webflow/spring-webflow-2.0.xsd">

    <var name="orderDraft" class="com.example.checkout.OrderDraft" />

    <decision-state id="hasCustomer">
        <if test="flowScope.orderDraft.customer != null"
            then="checkAddress"
            else="enterContact" />
    </decision-state>

    <decision-state id="checkAddress">
        <if test="flowScope.orderDraft.customer.address != null and
                  flowScope.orderDraft.customer.address.city != null"
            then="checkItems"
            else="enterAddress" />
    </decision-state>

    <decision-state id="checkItems">
        <if test="flowScope.orderDraft.items != null and
                  !flowScope.orderDraft.items.isEmpty()"
            then="reviewOrder"
            else="emptyCart" />
    </decision-state>

    <view-state id="enterContact" view="checkout/contact" />
    <view-state id="enterAddress" view="checkout/address" />
    <view-state id="reviewOrder" view="checkout/review" />
    <view-state id="emptyCart" view="checkout/empty-cart" />
</flow>
~~~

The example above illustrates property paths and guards in a flow; to run end-to-end, add events/transitions for the view-states and initialize the relevant objects before entering the decision-states.

### 7.1. XML Escaping Inside Expression Attributes

Because expressions sit inside XML attributes, they must obey XML syntax:

| Intent | How to Write in XML |
|---|---|
| Less-than comparison | `&lt;` |
| Less-than-or-equal comparison | `&lt;=` |
| Logical AND | Use `and` or escape `&&` as `&amp;&amp;` |
| String literal | Use single quotes inside double-quoted attributes |
| Map key with hyphen | `attributes['campaign-code']` |

Example:

~~~xml
<if test="flowScope.orderDraft.items.size() &lt; 1"
    then="emptyCart"
    else="reviewOrder" />
~~~

`>` can usually appear directly inside an XML attribute, though using word-form SpEL operators like `gt`/`ge` or escaping characters when needed makes expressions easier to read and prevents syntax errors.

### 7.2. Do Not Put Overly Long Expressions in Flows

If a single condition checks multiple properties, calls three services, filters a collection, and computes a total price, it becomes hard to test and hard to diagnose when failing. Split it into:

- a read-only Java method with a domain-meaningful name;
- an `action-state` to perform computations and store results;
- one or more short `decision-state` elements for routing.

Expressions should describe **small conditions or lookups**, not replace the service layer.

## 8. Common Errors When Reading Object Graphs and Collections

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Property-not-found error | Wrong property name, missing getter/accessor | Check JavaBean and expression parser |
| Null pointer/property access exception | An intermediate object is null | Guard each level or use safe navigation if supported by parser |
| Index out of bounds | Empty list/array or index exceeds size | Check size before indexing |
| Map result is null | Key does not exist or mapped value is null | Verify key and data contract |
| Cannot filter collection | Using selection syntax with a parser that does not support SpEL | Confirm expression parser and version |
| `quantity gt 0` fails | Collection element lacks property or has incomparable type | Inspect model and runtime data |
| Projection returns list of nulls | Projected property can be null | Check individual elements and handle missing values |
| Assigning nested property fails | Intermediate object is null or lacks setter | Initialize objects beforehand and verify write access |
| Expression hits database too often | Getter/service triggers queries or lazy loading | Put needed data into DTOs, compute once in an action |
| XML expression fails to parse | Forgot to escape `<` or `&` | Use `&lt;`, `&amp;`, or word-form SpEL operators |
| Results differ across environments | Different parser/version | Check `flow-builder-services` and dependencies |

### 8.1. Lazy Loading and Hidden-Cost Expressions

Reading `flowScope.orderDraft.customer.address.city` looks simple, yet if `orderDraft` is a JPA entity with lazy associations, the getter can trigger queries. Reading a collection and projecting each element can likewise cause N+1 queries or `LazyInitializationException` if the persistence context has already closed.

In multi-request flows, copy data needed for rendering/routing into compact DTOs and load them via services at appropriate points. Avoid holding managed entities or proxies in long-lived scopes; avoid calling side-effecting methods in `test`, as the engine may evaluate expressions at times unsuitable for writing data.

## 9. Security When Expressions Access Nested Values

Expressions are evaluated server-side, but many model values originate from requests. Being able to read a property does not mean the user is authorized to modify it.

- Only bind properties that the current view allows users to edit.
- Do not use `requestParameters.ownerId`, `requestParameters.role`, or hidden fields as authorization evidence.
- Do not let an expression decide ownership solely based on an ID in `flowScope`; the service must verify the current principal against trusted records.
- Do not invoke data-modifying methods in `<if test="...">`; decision-states should use read-only conditions.
- Avoid putting tokens, passwords, or sensitive payment info into an object graph just for view rendering.
- Escape data when rendering HTML; an expression reading a value accurately does not ensure safe HTML output.

The following condition is suitable only for **UI routing**, not as a replacement for authorization:

~~~xml
<if test="flowScope.orderDraft.customer.email != null"
    then="reviewOrder"
    else="enterContact" />
~~~

When the order confirmation action executes, the service itself must verify that the current user owns or has access to the order, that prices and state remain valid, and that resubmission is safe.

## 10. Testing Expressions with Representative Data

Create fixtures covering complete objects, objects with missing fields, empty collections, maps missing keys, and null elements. Then drive the flow through events to verify expression results.

| Test Case | Data | What to Verify |
|---|---|---|
| Full nested properties | `customer.address.city = 'Hanoi'` | Reads city accurately and picks the matching branch |
| Null customer | `customer = null` | Guard/safe navigation handles it as designed |
| Null address | Customer exists, address missing | No unexpected property access error |
| Non-empty list | `items[0]` exists | Reads quantity/product properly |
| Empty list | `items = []` | Does not access `[0]` before guard |
| Map with key | `attributes['channel'] = 'WEB'` | Reads exact value |
| Map missing key | `channel` absent | Null handled per contract |
| Selection | Some lines have quantity 0 | Keeps only elements matching predicate |
| Projection | Multiple distinct products | Returns list of names in source order |
| Wrong property | `customer.mail` when model only has `email` | Test catches expression error when building/running flow |
| Collection containing null | One element is null | Does not access properties on null element |
| XML with `<` operator | Expression escaped with `&lt;` | Flow XML parses successfully |

### 10.1. Testing Selection and Projection Separately

With a sample list of three order lines having quantities `2`, `0`, and `5`, expect:

- `items.?[quantity gt 0]` returns two order lines.
- `items.![product.name]` returns three names in original order.
- `items.^[quantity gt 0]` returns the first line with positive quantity.
- `items.$[quantity gt 0]` returns the last line with positive quantity.

If an element has `product == null`, the projection `product.name` can fail; fixtures should test this case separately or validate data before the expression runs.

### 10.2. Testing Flow Expressions Rather Than String Comparisons

A unit test comparing an expression string against an expected string does not prove the parser understands it. Load the flow definition using the actual parser, populate scopes with fixtures, fire the event leading to the state under test, and assert on the resulting state/outcome or scope values.

You can use Spring Web Flow's test support (such as `AbstractXmlFlowExecutionTests` in versions providing that API) to test flow XML. For expressions using selection/projection or safe navigation, run against the **exact parser and version** used by the application. Test Spring MVC separately if you need to verify execution URLs, form binding, validation, sessions, and view rendering.

## 11. Practice Exercise

Build an order review flow using an `OrderDraft` DTO containing:

- `customer`: holds `email` and `address.city`;
- `items`: list of `OrderLine`, each having `product.name`, `quantity`, `unitPrice`;
- `attributes`: map storing `channel` and `campaign-code`.

Requirements:

1. Use property paths to read the email and delivery city.
2. Use an indexer to read the first order line after checking the list is non-null/non-empty.
3. Use map key notation to distinguish `WEB` orders from other channels.
4. Use selection to filter lines where `quantity gt 0`.
5. Use projection to build a list of product names for the review view.
6. Handle null nested objects and missing map keys with intentional branches.
7. Write a read-only action counting valid lines, store the result in `flowScope`, then use a short `decision-state` for routing.
8. Write tests for empty lists, null elements, missing map keys, null city, and a parser that does not support advanced SpEL syntax.

**Completion criteria:** learners can explain which property dot notation accesses, whether bracket notation denotes an index or a map key, how selection differs from projection, why nulls and indices require guards, and why expressions should stay short, read-only, and never replace the service layer. With these structures mastered, flow definitions can express nested data cleanly while remaining easy to test and maintain.

## Compatibility Notes

Collection selection/projection, safe navigation, and comparison operator examples use SpEL syntax. Verify the expression parser and Spring version configured in your application. If using Unified EL or another parser, translate expressions to the corresponding syntax; do not mix syntax from different parsers within the same flow without supporting configuration.
