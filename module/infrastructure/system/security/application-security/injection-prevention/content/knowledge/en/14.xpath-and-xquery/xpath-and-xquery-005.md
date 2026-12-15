# Allowlist XPath Selector: Restricting XML Node Selection Paths to Prevent XPath Injection

## 1. The problem: never let clients write XPath

**XPath** is a language for selecting nodes and evaluating expressions over an XML tree. An expression can traverse elements, attributes, positions, filter conditions (*predicates*), functions, and *axes*. For example:

```xpath
/catalog/item[@id = 'P-100']/title/text()
```

This expression locates the `item` element whose `id` attribute equals `P-100`, then extracts the text from its `title` child element. Here, `/catalog/item`, `[@id = ...]`, and `/title/text()` are **XPath syntax**, while `P-100` is a **comparison value**.

A product display API might let users choose to view the **title**, **price**, or **SKU**. The UI only needs to send a business choice:

```text
GET /catalog/items/P-100?field=title
```

If the backend takes `field=title` verbatim and concatenates it into XPath, changing the parameter to `..`, `//*`, a union operator `|`, or another XPath expression can cause the engine to select **nodes outside the intended scope**. This is a form of **XPath injection**: untrusted data is treated as syntax of the query language.

An **allowlist XPath selector** is a technique where the client selects **one key from a finite set of values**—such as `title`, `price`, or `sku`—and the server maps that key to a **reviewed fixed XPath expression**. Users are never permitted to submit arbitrary XPath fragments, node names, functions, or axis names.

This lesson belongs to the **XPath and XQuery** chapter of the `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` module. The module examines injection flaws where untrusted data becomes SQL/NoSQL, OS commands, LDAP, XPath, templates, XSS, or prompt instructions, applying parameterization, output encoding, testing, and context-aware defenses. In this lesson, the focus is **safe XPath structure selection**, while distinguishing it from **XPath variables**, safe XML parsing, authorization, and output handling.

### Learning objectives

After this lesson, the reader will be able to:

1. Distinguish **selector/path expressions** from **filter values** in XPath.
2. Explain why parameter binding handles values, **but does not replace allowlists for node/path names**.
3. Design a mapping from business codes to fixed selectors with explicit resource scope.
4. Write Python/`lxml` examples and understand how Java/JAXP uses `XPathVariableResolver`.
5. Apply the same principles to XQuery, namespaces, and dynamic structural choices.
6. Test for injection, access permissions, XML parser safety, resource limits, and downstream sink handling of results.

## 2. XPath is a query language, not a simple field-name string

Consider an illustrative XML document:

```xml
<catalog>
  <item id="P-100" tenant="shop-a" public="true">
    <title>Study Desk</title>
    <price>1200000</price>
    <sku>DESK-01</sku>
    <internalNote>Supplier A</internalNote>
  </item>
  <item id="P-200" tenant="shop-b" public="false">
    <title>Prototype Item</title>
    <price>990000</price>
    <sku>TEST-02</sku>
    <internalNote>Unreleased</internalNote>
  </item>
</catalog>
```

The following XPath expressions have **very different meanings**:

| Expression | Effect | Security Implication |
| --- | --- | --- |
| `/catalog/item/title/text()` | Title text of items | Specific scope, but does not filter by tenant/owner yet |
| `/catalog/item[@id = 'P-100']` | Item by ID | ID is a value; pass via a variable if from a request |
| `./title/text()` | Title within the current item | Relative selector suitable once the item is authorized |
| `./internalNote/text()` | Internal note | May be a field that must not be exposed |
| `../item` | Ascends to parent and picks sibling items | Can escape the selected item's scope |
| `//*` | Every element in the tree | Far broader than a business selector |
| `@*` | All attributes of the current node | Can expose sensitive metadata |
| Union of `./title` and `./price` via the XPath union operator | Combines two node sets | Client altered the returned data types |
| `ancestor::*` | Selects ancestor elements | Exceeds children of the current node |

XPath also supports axes such as `descendant::` and `following-sibling::`, functions like `contains()` and `starts-with()`, and logical operators. **A syntactically valid XPath string does not mean a selector allowed by the application.**

Depending on XPath 1.0/2.0/3.1 and the engine, syntax, type systems, functions, and resource-access capabilities vary. Never design filters assuming every engine supports only simple paths.

### 2.1. Two uses of data that must be separated

The input `itemId=P-100` answers **"which item to find?"** That is a **comparison value** inside a predicate. The input `field=title` answers **"which path to select from the found item?"** That is a **structural choice**.

Corresponding defenses:

- `itemId` → **runtime validation + XPath variable binding** via a supporting engine API.
- `field` → **business-code allowlist + mapping to a fixed selector**.

Never replace the second step with quote escaping on `field`. Even without quotes, strings such as `..` or `//*` remain valid syntax capable of changing which nodes are selected.

## 3. Flawed pattern: concatenating ID and selector into XPath source

Python example using `lxml`:

```python
# UNSAFE: both item_id and selector come from the request.
expression = (
    "/catalog/item[@id = '" + item_id + "']/"
    + selector + "/text()"
)
result = root.xpath(expression)
```

There are two independent risks:

1. **Predicate injection:** `item_id` sits inside XPath quotes; input containing syntax-control characters can alter the condition.
2. **Selector injection:** `selector` is spliced directly as an XPath path step; users can select unintended nodes or expressions.

Example illustrating predicate alteration without touching a live system:

```text
Expected ID input:          P-100
Unintended ID value:        x' or '1'='1

Expression after concatenation:
  /catalog/item[@id = 'x' or '1'='1']/title/text()
```

The condition `'1'='1'` is always true under string comparison; hence the expression **changes meaning** from comparing a single intact ID. Whether this produces a concrete result depends on the XML document; the key point is that data took control of the XPath syntax tree.

For selectors, merely replacing `title` with a path syntax fragment can redirect the query unexpectedly. **Never try to build a generic character filter** and keep concatenating values: the right fix is **never letting untrusted data become XPath source**.

## 4. Defensive architecture: verify ID, bound scope, pick a predefined selector

A suitable flow for an API returning a single field of an item:

```mermaid
flowchart TD
    A["Request: itemId + field key"] --> B["Parse / check type, count, length"]
    B --> C["Obtain authenticated identity/tenant from server"]
    C --> D["Look up item via fixed XPath + value variables"]
    D --> E{"Is item within authorized scope?"}
    E -->|"No"| F["404/403 per policy"]
    E -->|"Yes"| G{"Is field in role-authorized allowlist?"}
    G -->|"No"| H["Reject selector"]
    G -->|"Yes"| I["Run fixed relative XPath on item"]
    I --> J["Verify cardinality/type, return minimal data"]
    J --> K["Output-encode if placed into HTML/JS"]
```

This reduces both injection classes because:

- The item lookup query **never concatenates the ID directly into syntax**.
- The field path **never contains raw client selectors**.
- The selector runs **relatively against an already scope-checked item**, not against the entire document.
- Field-level read permissions are checked separately; **a syntax allowlist does not prove authorization**.

**Core rule:** Input only picks a **business code**; every XPath expression executed by the engine is server-defined or constructed from verified structural components.

## 5. Complete Python/`lxml` example with an allowlist selector

Suppose the application uses XML retrieved from an internal source; the server needs to return `title`, `price`, or `sku` of a product belonging to the user's tenant.

### 5.1. Define fixed XPath expressions

```python
from dataclasses import dataclass
import re
from lxml import etree

# Pre-reviewed selectors, relative to each item.
FIELD_SELECTORS = {
    "title": etree.XPath("./title/text()"),
    "price": etree.XPath("./price/text()"),
    "sku": etree.XPath("./sku/text()"),
}

# Fixed item-lookup expression with 2 value variables.
ITEM_LOOKUP = etree.XPath(
    "/catalog/item[@id = $item_id and @tenant = $tenant_id]"
)

@dataclass(frozen=True)
class Actor:
    # Must be populated from an authenticated server session identity.
    tenant_id: str
    user_id: str
```

The two expression types are separated:

- `FIELD_SELECTORS`: keys `title`/`price`/`sku` map to narrowly scoped selectors.
- `ITEM_LOOKUP`: fixed structure with two **XPath variables** `$item_id` and `$tenant_id`. Per the `lxml` API, variable values are supplied at evaluation time and never concatenated into XPath source.

### 5.2. Parse and validate inputs

```python
def parse_item_id(raw_id: object) -> str:
    if type(raw_id) is not str:
        raise ValueError("item ID must be a string")
    if re.fullmatch(r"[A-Za-z0-9-]{1,36}", raw_id) is None:
        raise ValueError("invalid item ID")
    return raw_id


def parse_field_key(raw_field: object) -> str:
    if type(raw_field) is not str:
        raise ValueError("field must be a string")
    if raw_field not in FIELD_SELECTORS:
        raise ValueError("unsupported field selector")
    return raw_field
```

The ID rule here allows only short ASCII codes. If your product uses Unicode IDs, UUIDs, or other formats, define an appropriate format instead of reusing this regex blindly. **Valid format does not imply permission to view the object**.

Note that `parse_field_key` checks **exact membership in the allowlist**; it does not merely check for letters and hyphens. The string `internalNote` is well-formed text, yet must not be permitted just because it looks like a "field name."

### 5.3. Parse the XML document under parser policy

```python
def parse_catalog_xml(xml_bytes: bytes) -> etree._Element:
    if type(xml_bytes) is not bytes:
        raise ValueError("XML must be bytes")
    if len(xml_bytes) > 200_000:
        raise ValueError("XML exceeds input limit")

    parser = etree.XMLParser(
        resolve_entities=False,
        load_dtd=False,
        no_network=True,
        huge_tree=False,
        recover=False,
    )
    return etree.fromstring(xml_bytes, parser=parser)
```

This sets an illustrative size cap and restricts DTD/entity processing, network access, and oversized trees. That is **XML parser defense**, distinct from the XPath selector allowlist. You must also assess CPU/memory usage, entities, custom resolvers, and the entire XML ingestion flow; never assume `no_network=True` alone blocks all file access or external entities across every configuration.

**Never take an XML file path/URL from a request and pass it directly to the parser or `document()`** when the feature is supposed to query a fixed catalog. The identity of the XML document is itself a resource choice requiring permission checks and source limits.

### 5.4. Query a field with permission checks

```python
def read_catalog_field(
    root: etree._Element,
    raw_item_id: object,
    raw_field: object,
    actor: Actor,
) -> str | None:
    item_id = parse_item_id(raw_item_id)
    field_key = parse_field_key(raw_field)

    # XPath variables hold values without altering the source expression.
    matches = ITEM_LOOKUP(
        root,
        item_id=item_id,
        tenant_id=actor.tenant_id,
    )
    if not matches:
        return None

    # Assumes ID is unique within the tenant scope.
    if len(matches) != 1:
        raise RuntimeError("duplicate item identifier")

    item = matches[0]
    selected = FIELD_SELECTORS[field_key](item)

    # Example contract: each field is a single text node.
    if len(selected) != 1:
        raise ValueError("unexpected XML field shape")
    return str(selected[0])
```

Here:

1. `item_id` and `field_key` are validated for type and domain.
2. `actor.tenant_id` comes from the **server-authenticated context**, not from query parameters.
3. The item lookup query uses **variables `$item_id` and `$tenant_id`**.
4. Only after finding the item within scope policy does the server apply the relative selector `./title/text()` or its counterpart.
5. No step ever uses `raw_field` to construct new XPath source.
6. The output is a single string value; the entire XML tree or unnecessary attributes are never returned.

**Permission limitation:** This example uses a policy where "users can read all products in their tenant." For private records, you may need owner checks, roles, ACLs, field-level permissions, or publication state; adding `@tenant = $tenant_id` **is not enough for every domain**. If `price` or another field is restricted to a certain role, the application must verify field permission before selecting or returning it.

### 5.5. XPath variables are not selector names

Do not attempt to write a dynamic path assuming a variable can act as an element name:

```xpath
/catalog/item/$field
```

This is **not** a mechanism that substitutes `$field` as a node name in standard XPath syntax. XPath variables act as **expression values** via engine APIs, not token-insertion macros inside path source.

When choosing between `title` and `price`, use the `FIELD_SELECTORS` mapping or an application-controlled structured expression model. Never take `$field` and concatenate it into an XPath string.

## 6. Why not use only a regex for selectors?

Some codebases perform checks like:

```python
if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_-]*", user_selector):
    expression = "./" + user_selector + "/text()"
```

That regex restricts characters yet still permits **out-of-policy fields**, such as `internalNote` or a new node added later that developers never intended to expose. If the XML schema evolves to include a sensitive field whose name matches the regex, the endpoint automatically exposes it.

**Allowlists verify meaning**, not just character shape:

```python
SELECTOR_PATHS = {
    "publicTitle": "./title/text()",
    "publicPrice": "./price/text()",
}

def resolve_selector(key: str) -> str:
    if type(key) is not str or key not in SELECTOR_PATHS:
        raise ValueError("unsupported selector")
    return SELECTOR_PATHS[key]
```

Here, the return value of `resolve_selector` is always a **constant string authored by the server**. You can precompile the XPaths as in Section 5 for maintainability and to avoid repeatedly parsing expressions.

### 6.1. Do not use arbitrary prefix matching

Wrong:

```python
if raw_selector.startswith("title"):
    expression = "./" + raw_selector
```

This fails to validate the **entire** string. A selector with a valid prefix can carry extra syntax that changes the path. Likewise, do not strip spaces, slashes, or special characters for comparison and then execute the original string.

Right: perform an **exact match** on the business key, then use only the mapped expression.

### 6.2. A "seemingly read-only" selector can still leak data

XPath selectors can read elements, attributes, or values elsewhere in the XML. Even when an engine only supports read queries, allowing unrestricted queries can leak sensitive data or degrade availability. "No update statements" **does not eliminate the need for permission and scope limits**.

## 7. Multiple selectors: accept a list of keys, never concatenate XPath fragments

Suppose an aggregation API needs to return both `title` and `price`. Do not accept a `title|price` string and try to build an XPath union via interpolation:

```python
# Bad: client can supply complex XPath expressions.
expression = "./" + raw_fields_expression
```

Accept structured input instead:

```json
{
  "itemId": "P-100",
  "fields": ["title", "price"]
}
```

The parser verifies:

- `fields` is an **array**, not a string or object.
- Field count is between 1 and a cap, e.g., maximum 3.
- Every item is an exact key string in the allowlist.
- No duplicate entries if the contract requires a unique set.
- Permissions are checked **per field**, not merely on item access.
- Selectors are evaluated individually on **the permission-verified item**.

```python
def parse_field_keys(raw_fields: object) -> list[str]:
    if type(raw_fields) is not list:
        raise ValueError("fields must be an array")
    if not (1 <= len(raw_fields) <= 3):
        raise ValueError("invalid field count")

    result = [parse_field_key(value) for value in raw_fields]
    if len(set(result)) != len(result):
        raise ValueError("duplicate fields")
    return result


def read_multiple_fields(item: etree._Element, fields: list[str]):
    values = {}
    for field in fields:
        selected = FIELD_SELECTORS[field](item)
        if len(selected) != 1:
            raise ValueError("unexpected XML field shape")
        values[field] = str(selected[0])
    return values
```

`read_multiple_fields` assumes the item was already resolved within tenant/ACL scope and each field was authorized. Never invoke it directly on an unverified node and mistake selector allowlisting for authorization.

## 8. Java/JAXP: XPath variables and selector allowlists

In Java, `javax.xml.xpath` provides `XPath` and `XPathVariableResolver`. Value binding syntax differs from `lxml` and requires configuring a resolver, yet the principle is the same: **fixed expressions, values in variables**.

Minimal example assuming `org.w3c.dom.Document xmlDocument` was safely parsed and `tenantId` comes from an authenticated principal:

```java
import javax.xml.namespace.QName;
import javax.xml.xpath.XPath;
import javax.xml.xpath.XPathConstants;
import javax.xml.xpath.XPathFactory;
import org.w3c.dom.Document;
import org.w3c.dom.NodeList;
import java.util.Map;

public final class CatalogQuery {
    static final Map<String, String> FIELD_PATHS = Map.of(
        "title", "./title/text()",
        "price", "./price/text()",
        "sku", "./sku/text()"
    );

    public static String readField(
            Document xmlDocument,
            String rawItemId,
            String rawField,
            String trustedTenantId) throws Exception {

        String fieldPath = FIELD_PATHS.get(rawField);
        if (fieldPath == null) {
            throw new IllegalArgumentException("Unsupported field");
        }

        XPath xpath = XPathFactory.newInstance().newXPath();
        Map<QName, Object> values = Map.of(
            new QName("itemId"), rawItemId,
            new QName("tenantId"), trustedTenantId
        );
        xpath.setXPathVariableResolver(values::get);

        NodeList items = (NodeList) xpath.evaluate(
            "/catalog/item[@id = $itemId and @tenant = $tenantId]",
            xmlDocument,
            XPathConstants.NODESET
        );

        if (items.getLength() != 1) {
            return null;
        }

        // fieldPath comes strictly from fixed FIELD_PATHS.
        return xpath.evaluate(fieldPath, items.item(0));
    }
}
```

Notes:

- `XPathVariableResolver` supplies `rawItemId` and `trustedTenantId` as **values**, never concatenated into the expression.
- `FIELD_PATHS` controls selector structure; input never turns into an arbitrary path.
- This demo omits ID validation, field cardinality checks, fine-grained ACLs, and XML parsing setup—all of which must be enforced at the application boundary.
- When parsing XML via JAXP, configure protections against **DTDs, external entities, XInclude, external access, and resource limits** for your specific parser/provider, not just XPath controls.
- For XPath 2.0/3.1 or other engines, variable-binding APIs and type handling may differ; consult the exact engine documentation.

**`XPathVariableResolver` does not restrict selectors by itself.** If an application concatenates `rawField` into a path before evaluating, it remains injectable even when IDs are properly bound.

## 9. XML namespaces: select namespaces in code, not from raw input

XML documents may use namespaces:

```xml
<c:catalog xmlns:c="urn:shop:catalog">
  <c:item id="P-100">
    <c:title>Study Desk</c:title>
  </c:item>
</c:catalog>
```

XPath does not treat prefixed tags like `c:` as equivalent to unprefixed tags. Declare the namespace mapping properly per the engine:

```python
from lxml import etree

NAMESPACES = {"c": "urn:shop:catalog"}

TITLE_SELECTOR = etree.XPath(
    "./c:title/text()",
    namespaces=NAMESPACES,
)
ITEM_SELECTOR = etree.XPath(
    "/c:catalog/c:item[@id = $item_id]",
    namespaces=NAMESPACES,
)
```

Security notes:

1. Namespace prefixes in XPath map to namespace URIs; **prefixes in the XML document and prefixes in the XPath expression do not have to match**, provided the URIs match.
2. Never accept arbitrary namespace URIs or prefixes from requests and splice them into expressions.
3. Never use `local-name()` to strip all namespaces unconditionally; that can match nodes in unintended namespaces and broaden results.
4. If the application supports multiple valid XML document types, **map document types to fixed namespaces/selectors** rather than accepting free-form namespace expressions.
5. Ingest XML only from valid sources using an appropriately hardened parser and external-resource policy.

A request with a valid selector targeting an unauthorized namespace or document must still be rejected by **authorization and data scope**.

## 10. XQuery: same principle, different APIs

**XQuery** is an XML query and transformation language supporting richer expressions, FLWOR, variables, functions, document access, and complex structures. If an application takes XQuery source from a client and evaluates it, users can control processing logic to the full extent of the engine's capabilities.

Design pattern to avoid (pseudocode):

```text
querySource = "for $x in ... where $x/@id = '" + userId + "' return ..."
executeXQuery(querySource)
```

Do not try to "escape a few quotes and keep concatenating." Instead, use **fixed XQuery source** and pass values via **external variable binding** when supported by the processor:

```xquery
declare variable $requestedId as xs:string external;

for $item in doc("catalog.xml")/catalog/item
where string($item/@id) = $requestedId
return $item/title/text()
```

**This is only an illustrative expression**: the application must bind `$requestedId` via the active XQuery processor's API. The file `catalog.xml` must be chosen by the application, never a user-controlled URI. For sensitive documents, add tenant/owner checks or restrict document identity scope; the expression above does not guarantee authorization on its own.

If clients need to choose output fields, still use:
- **Fixed query templates** mapped from an enum.
- Or a structured AST/query builder controlled by the application, never assembling XQuery source strings from client input.

**XPath variables and XQuery external variables protect values**, not macro-style insertion of node or function names into source. APIs allowing dynamic expression evaluation or external resource reads demand special scrutiny for permissions and availability.

## 11. XPath injection, XXE, and XSLT injection are different issues

Many systems process XML across multiple layers. Identify **which parser or execution engine receives the data**:

| Issue Class | Data–Syntax Intersection | Primary Defense |
| --- | --- | --- |
| **XPath injection** | Input concatenated into an XPath expression | Variables for values; allowlists for selectors/operators |
| **XQuery injection** | Input concatenated into XQuery source | External variables; server-managed query templates/ASTs |
| **XXE / entity expansion** | XML parser processing entities/DTDs/external references | Restrict DTDs/entities, external access, parser limits |
| **XSLT injection** | Input becomes stylesheet source or executable expression | Fixed stylesheets, data parameters, restrict extensions/resources |
| **Output XSS** | XML/XPath output inserted into HTML/JavaScript | HTML output encoding, DOM `textContent`, proper serialization |
| **Authorization bypass** | Query reads unauthorized nodes/documents | Trusted principal, tenant/ACL/field-level permissions |
| **Availability** | XPath/XQuery/XML triggers excessive compute/memory | Document, complexity, timeout, and rate limits |

For example, even if an XPath selector is allowlisted, an XML parser lacking DTD/external-entity restrictions may still suffer XXE depending on configuration. Conversely, disabling external entities does not make concatenating raw selectors into XPath safe.

Never use **HTML escaping** to "sanitize" XPath expressions. Each engine has its own syntax and data model; output encoding applies only at the target output sink.

## 12. Authorization: an allowlisted selector is not permission to view resources

Suppose `field=price` is an allowlisted selector. A caller might still:
- Not belong to the item's tenant.
- Lack permission to view an item in an internal draft state.
- Be allowed to view `title` but not financial fields.
- Have read access without permission to export or modify XML.

**An allowlist answers "which selectors are syntactically/structurally valid?"; authorization answers "who may do what with which data?"**

Illustrative policy:

```text
Authenticated principal:
  userId: U-17
  tenantId: shop-a
  permission: catalog.read

Request:
  itemId: P-100
  field: price

Checks:
  Holds catalog.read permission?
  Does P-100 belong to shop-a?
  Is P-100 viewable in its current state?
  Does role permit viewing price?
  Only when all pass, select the field and return the result.
```

Never let a client submit `tenantId=shop-a` or `canSeePrice=true` and accept it as authorization proof. In multi-tenant systems, you can include the tenant constraint inside the XPath lookup as in Section 5, provided **the tenant comes from a server-authenticated context** and ACLs/ownership are checked when needed.

### 12.1. Sensitive data paths must not reach the client even if hidden

If the backend evaluates XPath and returns the entire XML while the frontend simply chooses to display `title`, users can still read `internalNote` in the network response. Restrict data on the backend: return only a **DTO containing authorized fields**. Hiding elements via CSS or UI toggles is not authorization.

### 12.2. XML documents and data sources must also be authorized

If an API accepts a URI/file path to load XML before running a selector, a client could request an out-of-scope document even with `field=title`. Map **resource IDs** to authorized documents instead of allowing arbitrary file or URL reads. In XQuery, strictly govern allowed targets for `doc()`, `collection()`, or engine-equivalent external resource functions.

## 13. Preventing XPath injection with other dynamic filters

A feature might support filtering by product category, price range, or sort order. To support this safely, define a **business sub-language**:

```json
{
  "category": "desk",
  "minPrice": 1000000,
  "field": "title"
}
```

Constraints:
- `category` is a string enum, not predicate source.
- `minPrice` is a number in a valid range, not an XPath expression.
- `field` is an allowlisted key.
- Condition counts, lengths, and depths are capped.
- XPath variables carry values; predicate and selector structures live in code.

Fixed expression example for XPath 1.0:

```xpath
/catalog/item[
    category = $category
    and number(price) >= $min_price
]
```

With an engine supporting XPath variables, both variables are **validated/parsed values**. Be mindful that `number(price)` in XPath 1.0 returns `NaN` on malformed data; define explicit policies for data format, currency/units, negative values, and business bounds.

Never let clients send `condition=price>1000000` or `predicate=[...]` and interpolate it into an expression. When filter combinations are few, write distinct fixed queries; when complex, use a schema-checked AST/DSL compiled from allowlists.

### 13.1. XPath can be resource-intensive even when read-only

Some expressions scan every node, apply nested predicates/functions on massive trees, or trigger costly repeated evaluations. With XPath/XQuery, outputs can also contain huge node counts or payloads.

Enforce limits on:
1. Size, depth, node count, and source of parsed XML.
2. Number of selectors/conditions allowed per request.
3. Subtree scope, query breadth, and returned result counts.
4. Evaluation timeouts and quotas per principal/request.
5. Available functions/extensions and external resource access if supported by the engine.

Even an allowlist containing `//*` or `descendant::*` can be **far broader than business needs require**. Always review the **contents of the allowlist itself**, not just membership checks.

## 14. Fixed selectors when XML/schemas evolve

An allowlist cannot be written once and forgotten. XML structures can gain new fields, change namespaces, or alter cardinality.

For instance, initially the XML contains:

```xml
<item><title>Study Desk</title></item>
```

Later the XML adds:

```xml
<item>
  <title>Study Desk</title>
  <internalNote>Private note</internalNote>
</item>
```

If the selector allowlist only includes `./title/text()`, the new element is not automatically exposed. That is the strength of **explicit mapping**. Had the system allowed any node name matching a regex, adding the field would silently expose it to clients.

When upgrading schemas/XML:
- Re-audit the selector map and sensitive field permissions.
- Test XML with missing fields, repeated fields, nested elements, and attributes instead of text.
- Define behavior for empty node-sets, multiple nodes, or non-string result types.
- Ensure data from other namespaces cannot be matched accidentally.
- Align XML schema validation as needed; it **does not replace** allowlists and authorization.

## 15. XPath selector allowlist testing matrix

| Scenario | Property to Verify | Expected Result |
| --- | --- | --- |
| `field=title` | Valid key | Selects `./title/text()` |
| `field=price` | Valid key | Selects `./price/text()` |
| `field=sku` | Valid key | Selects `./sku/text()` |
| `field=internalNote` | Unpublished field | Rejected despite simple name |
| `field=..` | XPath axis/path | Rejected prior to evaluation |
| `field=//*` | Overly broad selector | Rejected |
| `field=title%7Cprice` (decodes to union) | Expression union | Rejected because not in allowlist |
| `field=ancestor::*` | Unsupported axis | Rejected |
| `field=` | Empty string | Rejected |
| `field=["title"]` | Wrong scalar type | Rejected |
| `field=title&field=price` | Duplicate query parameter | Rejected per single-value contract |
| `itemId=P-100` | Valid ID value | Bound via variable, never concatenated into source |
| ID with quotes and XPath operators | XPath variable boundary | Does not alter expression structure |
| Cross-tenant ID | Object-level authorization | Does not return item |
| Valid key, role barred from `price` | Field-level authorization | Rejects price field |
| XPath returns extra text nodes outside schema | Cardinality check | Never silently returns out-of-contract data |
| XML with different namespace | Namespace mapping | Does not match unintended nodes |
| XML with out-of-policy DTD/entity | XML parser | Rejected or not resolved per configuration |
| Selector run on huge document | Availability | Bounded by size/cost limits |
| Output contains `<`, `&` | HTML/DOM sink | Encoded or rendered via `textContent` |
| XQuery `doc()` targeting unapproved source | Resource authorization | Arbitrary access blocked |

### 15.1. Unit tests with Python/`lxml`

Assuming `parse_catalog_xml`, `parse_field_key`, `ITEM_LOOKUP`, `read_catalog_field`, and `Actor` are defined:

```python
import pytest

XML = b"""
<catalog>
  <item id="P-100" tenant="shop-a">
    <title>Desk</title>
    <price>1200</price>
    <sku>D-1</sku>
    <internalNote>private</internalNote>
  </item>
  <item id="P-200" tenant="shop-b">
    <title>Other</title>
    <price>900</price>
    <sku>D-2</sku>
    <internalNote>secret</internalNote>
  </item>
</catalog>
"""
ROOT = parse_catalog_xml(XML)
ACTOR = Actor(tenant_id="shop-a", user_id="U-17")


def test_allowed_selector():
    assert read_catalog_field(ROOT, "P-100", "title", ACTOR) == "Desk"


@pytest.mark.parametrize(
    "field",
    ["internalNote", "..", "//*", "title|price", "ancestor::*", ""],
)
def test_unknown_selector_is_rejected(field):
    with pytest.raises(ValueError):
        parse_field_key(field)


def test_other_tenant_not_visible():
    assert read_catalog_field(ROOT, "P-200", "title", ACTOR) is None


def test_xpath_variables_do_not_reparse_id_as_expression():
    # Test the XPath variable directly to isolate binding from the ID regex.
    matches = ITEM_LOOKUP(
        ROOT,
        item_id="x' or '1'='1",
        tenant_id="shop-a",
    )
    assert matches == []
```

The last test confirms that a string resembling XPath syntax **is still treated as a value** when bound via a variable, never as a predicate. In the example endpoint, `parse_item_id` also rejects such IDs for violating format rules.

### 15.2. Integration tests and data-flow verification

Alongside unit tests, verify that:

1. The query-parameter parser returns **a single string**, and raw unvalidated inputs are never reused afterward.
2. The endpoint never passes raw `field` straight into `xpath()`/`evaluate()`.
3. When using XPath variables, values with special characters do not alter query source.
4. Selectors run only against the already permission-checked subtree.
5. Users from other tenants/ACLs cannot view unauthorized nodes even when the selector is allowlisted.
6. Malformed XML, oversized XML, and DTDs/entities are blocked per parser policy.
7. Namespaces resolve against fixed configurations.
8. Results rendered into HTML/JavaScript receive context-appropriate output encoding.
9. XPath/XQuery expressions stay within service cost and time budgets.
10. Data extracted from XML and passed to SQL, shell, templates, or LLMs **is never promoted into syntax or instructions**.

Do not check only for HTTP `200`; test **rejection cases** and verify **no sensitive content leaks in responses**.

## 16. Anti-patterns and remediations

| Anti-pattern | Why Is It Wrong? | Replacement |
| --- | --- | --- |
| Splicing `itemId` into XPath quotes | Data can alter predicates | Bind XPath variable |
| Splicing raw `field` into the path | Client chooses nodes/axes/functions | Map field key to fixed selector |
| Checking selectors only with regex | Sensitive field names can still pass | Exact-match business allowlist |
| Allowing arbitrary XML selectors | Overly broad scope, hard to govern access and cost | Business codes + subtree/field allowlists |
| Accepting `tenantId` from the client | Drops authorization scope | Tenant from authenticated principal |
| Blocking only single quotes | Leaves other structural regions unprotected | Variable binding + fixed structure |
| Using default XML parser on external inputs | May enable DTDs/entities/external resources | Harden parser and enforce resource limits |
| Sending full XML to frontend | May expose internal fields | Minimal authorized DTO |
| Inserting XPath results into `innerHTML` | XSS risk at HTML parser | `textContent` or context-aware output encoding |
| Accepting raw XQuery source in requests | Client controls query program | Fixed queries, external variables, allowlists |

Never treat wrapping evaluator calls in `try/except` to catch parser errors as an injection defense. The parser can **accept a syntactically valid yet unintended expression**, so "no exception thrown" proves nothing about safety.

## 17. Hands-on scenario: HR XML document

A system stores HR records in XML:

```xml
<employees>
  <employee id="E-17" department="sales">
    <name>Lan</name>
    <jobTitle>Sales Representative</jobTitle>
    <salary>30000000</salary>
    <privateContact>...</privateContact>
  </employee>
</employees>
```

The API wants employees to view their own `name` and `jobTitle`, while managers may view additional fields per policy.

**Risky design:**

```python
expression = (
    "/employees/employee[@id='" + req_id + "']/"
    + req_field + "/text()"
)
return xml_root.xpath(expression)
```

The caller can influence both the predicate and the selector. There is no authorization, no field restriction, and the output returns an XML node-set exceeding the contract.

**Appropriate design:**

1. Authenticate the caller and derive `employee_id`/department/role on the server.
2. If selecting another ID is permitted, check ACLs: may the principal read that employee?
3. Define `FIELD_SELECTORS` with `name` and `jobTitle` for all employees; expose `salary` only when role/ACL explicitly permits it.
4. Look up the employee using a fixed expression with XPath variables for ID and scope.
5. Apply the relative selector on the permission-verified employee node.
6. Return a DTO containing only authorized data; never expose raw XML containing `salary`/`privateContact`.
7. Escape output in HTML, harden the XML parser, and bound evaluation time.
8. Test that an ordinary user requesting `field=salary` or `field=privateContact` is rejected even though both names are syntactically valid.

### Self-assessment questions

- Why must `field=name` be a **business code** instead of a free-form XPath fragment?
- How does `$employee_id`'s role in an XPath expression differ from `/employees/employee`?
- When a client sends an ID containing quotes, how does binding protect query structure?
- Can regex validation on node names replace an allowlist? Why or why not?
- If a user can read an employee record but cannot view salary, which check is still missing?
- Why does disabling external entities in the XML parser not replace a selector allowlist?
- If XPath output is later placed into HTML or a shell command, what extra controls are required?

## 18. Summary

**Allowlist XPath selectors** convert client choice into **a server-controlled set of paths**. Clients select `title`, `price`, or another business code; the server determines the exact XPath expression, subtree scope, and returned data types. Never let clients submit raw selectors, axes, predicates, or functions to be executed as query source.

**XPath variables pass values; allowlists choose structure.** Both mechanisms complement each other: IDs, names, or filter values require binding where the engine supports it, whereas node names, paths, operators, and dynamic query types require safe structural selection in code. For XQuery, the same principle holds, though external-variable binding APIs vary by processor.

Complete defense also requires **a safe XML parser, resource limits, principal authorization over documents/nodes/fields, sink-specific output encoding, and out-of-scope testing**. Never treat an allowlisted selector as proof of data access authorization.

During review, ask: **"Does external input merely select an authorized business key, or is it being concatenated into an expression that the XPath/XQuery engine will interpret as syntax?"**
