# XPath injection surface: the attack surface of XPath expressions

**XPath injection** occurs when untrusted data is concatenated into an XPath expression in a way that alters the structure or meaning of the query. An application may intend to locate an XML element by user ID, status, or attribute; however, concatenating raw input into the XPath string allows characters in the data to be interpreted by the parser as query syntax. This can cause the query to return unintended records, bypass filter conditions, or expose XML data.

XPath is commonly used to search and select nodes in XML documents. It appears in applications processing SOAP, XML configurations, business documents, catalogs, identity systems, XSLT, or legacy integration services. A web application may not display XML directly to users while still using XPath on the backend to look up profiles, check attributes, filter data, or verify information.

In attack surface management, you must identify data sources capable of influencing XPath expressions, where expressions are constructed and executed, which XML documents are queried, process privileges, and what data can be returned. Inventory both query sinks and XML data sources; inspecting only XML parsers or only input forms fails to show the full data path.

## How does XPath work?

XPath is an expression language for selecting nodes or computing values inside an XML document. An expression can select elements by path, attribute, text content, position, parent-child relationships, or predicate conditions.

For example, given an XML catalog document:

~~~xml
<catalog>
  <item sku="BK-104">
    <title>Security Engineering</title>
    <category>Books</category>
    <status>active</status>
  </item>
  <item sku="HW-208">
    <title>Network Adapter</title>
    <category>Hardware</category>
    <status>active</status>
  </item>
</catalog>
~~~

The following XPath expression selects `item` elements whose `sku` attribute equals a specific value:

~~~xpath
/catalog/item[@sku = 'BK-104']
~~~

In this expression:

- The path specifies node locations within the XML tree.
- Predicates inside square brackets filter matching nodes.
- Attributes and element contents can be compared against values.
- Results may contain one or more nodes depending on the document and expression.

When an application builds expressions from dynamic data, it must keep the XPath structure fixed and pass values via the library's variable binding mechanism. If data is concatenated directly into the expression, the application can inadvertently turn values into syntax.

## What is XPath injection?

An application may need to look up a product by a user-selected SKU code. If the application builds the query via string concatenation, input data can alter predicate conditions or expression structure. As a result, query outputs may extend beyond the intended record.

Vulnerable implementation pattern:

~~~python
from lxml import etree

sku = request.args["sku"]
expression = "/catalog/item[@sku = '" + sku + "']"
matches = root.xpath(expression)
~~~

Here, data from the request is inserted directly into XPath syntax. If the value contains characters significant to expression syntax, the boundary between data and syntax is no longer guaranteed. Do not try to fix this by stripping quotes or a few characters; that approach easily misses edge cases and can corrupt valid data.

XPath injection can cause:

- Broadening search conditions to return more nodes than intended.
- Bypassing a filter condition or business check.
- Reading data belonging to another user, tenant, or group if the application relies on XPath results for authorization.
- Exposing XML document structure or contents through responses, error messages, or observable channels.
- Creating resource-intensive queries over large documents or complex expressions, degrading availability.
- Corrupting identity or status verification results if XPath is used in authentication flows.

Impact depends on what XML data the application can access, caller privileges, result handling, and response verbosity. A query searching a public catalog has a different impact than one reading HR records or identity configurations.

## Distinguishing XPath injection from XXE and XSLT injection

These risks can coexist in XML-processing systems, yet have distinct causes.

| Risk type | Cause | Primary control point |
|---|---|---|
| XPath injection | Untrusted data alters an XPath expression | Variable binding, fixed query structure, privilege limits, and result checks |
| XML External Entity (XXE) | XML parser unsafely processes DTDs or external entities | Disable external entities/DTDs when unneeded, secure parser, and restrict resource access |
| XSLT injection | Untrusted data influences executed XSLT stylesheets or expressions | Use trusted stylesheets, avoid interpolating data into stylesheet code, and restrict extensions |
| XML parser abuse | XML documents crafted to consume excessive memory, CPU, or depth | Limit size, depth, node count, and processing time |

Disabling external entities mitigates XXE but does not prevent XPath injection. Conversely, binding XPath variables does not protect an XML parser from malicious DTDs or entities. Assess each layer independently.

## Data sources that can reach XPath expressions

Data sources extend beyond a single input field. In many applications, values traverse multiple layers before constructing an expression.

| Source | Examples | Points to trace |
|---|---|---|
| Web forms | Record IDs, names, product SKUs, statuses | User-submitted values reaching controllers |
| APIs | Path/query parameters, JSON fields, headers | Endpoints forwarding data to services or repositories |
| SOAP requests | Values inside XML bodies or SOAP headers | Client or partner data used in queries |
| Uploaded XML files | Metadata, element names, attributes, and content | Document contents queried later after storage |
| Databases | Values imported from external systems or prior users | Stored data can remain untrusted |
| Configuration | Element names, namespaces, selectors, or filters | Config edit rights and release provenance |
| Identity integrations | Subjects, groups, roles, attributes, or claims | XPath used to select nodes in identity documents |
| Queues and jobs | Resource IDs, filters, or task parameters | Data processed asynchronously by workers |
| Pipelines and internal tools | Check parameters, artifact names, or build configs | Inputs from branches, pull requests, or operators |

For instance, a user submits a record ID via an API; the service enqueues a request; a worker retrieves the value and looks up a node in an XML export. Inspecting only the controller misses the data path to the worker's XPath sink. Trace both synchronous and asynchronous flows.

## XPath sinks and locations to inventory

An **XPath sink** is a location where an application compiles, evaluates, or executes an XPath expression. Common locations include:

- XPath calls in the programming language's XML library.
- Repository or service components constructing queries from request parameters.
- XML filters in SOAP engines or integration gateways.
- Node-selection logic in SAML or identity documents.
- XPath expressions inside XSLT stylesheets, configs, or transformation workflows.
- Workers processing XML uploads, reports, documents, or messages.
- Admin tools using XPath to filter data or inspect configurations.
- Internal wrapper libraries accepting caller-supplied XPath strings.

Do not search only for functions named `xpath`. A library may hide XPath compilation and execution behind search or mapping APIs. Verify code paths, dependencies, how queries are constructed, and which data can influence expressions.

## Source-to-sink model and trust boundaries

The diagram below illustrates the path from request to XPath result:

~~~mermaid
flowchart LR
    USER[User / partner] --> INPUT[Form / API / SOAP / XML file]
    INPUT --> SERVICE[Controller / service]
    SERVICE --> STORE[Database / queue / XML document]
    STORE --> BUILD[XPath query construction]
    BUILD --> SINK[XPath compile / evaluate]
    SINK --> RESULT[Node selection / result handling]
    RESULT --> DATA[(Response / business decision)]
    VAR[XPath variable binding] -. keeps data separate from query .-> SINK
    AUTHZ[Authorization and tenant check] -. controls access .-> RESULT
    LIMIT[Query / document limits] -. limits resources .-> SINK
    AUDIT[Audit and monitoring] -. observes .-> SERVICE
~~~

At each boundary, determine:

1. Who can create or modify the input value?
2. Which components store or forward the value?
3. Which component constructs the XPath expression?
4. Is data bound as a variable or concatenated directly into the query?
5. Which XML document is queried, and does it contain sensitive data?
6. Are XPath results used for display, business decisions, or authorization?
7. Are caller permissions checked independently of XPath conditions?
8. Are document size, query complexity, and processing time bounded?

Form validation is insufficient if data can be modified via APIs, queues, databases, or configs. Ensure at the sink that data continues to be treated strictly as values rather than interpreted as XPath syntax.

## Implementation patterns that create risk

### Concatenating strings into expressions

This is the most common pattern: the application concatenates input values into a query string. Wrapping values in quotes provides no security guarantee unless the application handles all XPath characters and rules properly.

The preferred remedy is XPath variable binding. The expression retains a fixed structure and values are passed separately via the library API.

### Allowing callers to supply entire XPath expressions

Some admin tools or search APIs allow callers to submit free-form selectors or XPath expressions. This can turn the application into an arbitrary query engine over documents readable by the process.

If business logic genuinely requires flexible filtering, design a bounded filter language or custom filter schema, then map permitted selections into fixed XPath queries. Never accept arbitrary XPath from clients unless built as a dedicated privileged query tool with separate authentication, authorization, limits, and auditing.

### Interpolating element names, attributes, or namespaces

XPath variables typically supply data values and do not directly substitute for element names, attribute names, or path structures. If node names must vary per business logic, use an allowlist mapping selections to predefined fragments. Never insert user-supplied node names or namespaces directly.

### Using XPath results for authorization decisions

An application may use XPath to find a user or record and conclude the caller has access rights. If the query is broadened or the document holds multiple tenants, results can include nodes outside the caller's scope. Authorization must be checked independently using verified principal, tenant, and ownership relationships at the business layer.

### Returning overly detailed parser errors or results

XPath error messages can disclose document structure, node names, internal paths, or fragments of the expression. Differing responses based on true/false outcomes can also create a data inference channel. Clients should receive generic errors; internal logs should retain error codes and context while redacting sensitive data.

### Complex queries on large documents

Expressions with multi-step traversals, nested predicates, or string functions on large XML documents can consume substantial CPU and memory. If callers control expressions or document sizes, denial-of-service risk rises. Limit XML size, node counts, depth, timeouts, and permitted query structures.

## Prevention via XPath variable binding

The core defense is keeping the XPath structure fixed and passing data via variables. When a library supports variable binding, values are handled strictly as data instead of being concatenated into syntax.

### Python with lxml

Vulnerable pattern:

~~~python
from lxml import etree

sku = request.args["sku"]
expression = "/catalog/item[@sku = '" + sku + "']"
matches = root.xpath(expression)
~~~

Safer pattern:

~~~python
from lxml import etree

sku = request.args["sku"]
matches = root.xpath(
    "/catalog/item[@sku = $sku]",
    sku=sku
)
~~~

In the safe example, the expression is fixed; the library binds `sku` as an XPath value. Input strings cannot alter predicate structure. The application must still validate SKU length and format per business rules, check record access permissions, and enforce document limits.

### Java with JAXP

JAXP supports supplying variable values via `XPathVariableResolver`. Example:

~~~java
import java.util.List;
import javax.xml.namespace.QName;
import javax.xml.xpath.XPath;
import javax.xml.xpath.XPathConstants;
import javax.xml.xpath.XPathFactory;
import javax.xml.xpath.XPathVariableResolver;
import org.w3c.dom.Document;
import org.w3c.dom.NodeList;

String sku = request.getParameter("sku");

XPath xpath = XPathFactory.newInstance().newXPath();
xpath.setXPathVariableResolver(new XPathVariableResolver() {
    @Override
    public Object resolveVariable(QName name) {
        if ("sku".equals(name.getLocalPart())) {
            return sku;
        }
        return null;
    }
});

NodeList matches = (NodeList) xpath.evaluate(
    "/catalog/item[@sku = $sku]",
    document,
    XPathConstants.NODESET
);
~~~

This illustrates variable binding; in real applications, scope the resolver per request or expression to avoid mixing values across concurrent transactions. Never share a mutable stateful resolver across requests without proper synchronization and isolation.

### When query structure selection is required

Variable binding suits data values such as product SKUs, usernames, or statuses. It does not replace node names, attribute names, or arbitrary syntax fragments. For structural choices, use fixed mappings:

~~~python
ALLOWED_FIELDS = {
    "sku": "@sku",
    "status": "status",
    "category": "category",
}

field = request.args["field"]
path = ALLOWED_FIELDS.get(field)
if path is None:
    raise ValueError("Unsupported field")

expression = f"/catalog/item[{path} = $value]"
matches = root.xpath(expression, value=request.args["value"])
~~~

In this example, structural fragments come strictly from an application-controlled allowlist; search values remain bound separately. Never expand allowlists using caller-submitted data.

If a library lacks variable support, prefer switching libraries or using a binding-capable API. Writing custom XPath literal escape helpers is error-prone when inputs contain both single and double quotes or traverse multiple layers. Use vetted helpers only if no alternative exists and subject them to dedicated review.

## Authorization and post-XPath result handling

Variable binding stops data from altering query syntax, but does not ensure the user is permitted to view the result. For example, an employee lookup query by ID may return a syntactically valid node belonging to another department or tenant.

Required layers:

- Authenticate the principal prior to executing operations.
- Derive tenant or data scope from a trusted context rather than arbitrary parameters.
- Verify the caller is authorized on the selected object.
- Return only fields and nodes needed for business functionality.
- Ensure error messages and result counts do not disclose unauthorized data.
- Log audit trails for queries accessing sensitive or administrative data.

If XPath selects nodes inside SAML or identity documents, follow standard verification libraries and profiles. Never write custom XPath logic to pick assertions or subjects by arbitrary position. Verify signatures, issuer, audience, timestamps, recipients, and related conditions using proper libraries; XPath selection does not substitute for signature verification and trust policies.

## Protecting the XML parser and limiting resources

XPath operates over a parsed XML tree. Therefore, protect both the parser and query evaluation:

- Disable DTDs and external entities when the application does not require them.
- Enable secure processing mode or safe parser settings per library guidance.
- Prevent parsers from accessing unintended files or network endpoints.
- Limit document size, tree depth, node count, and text node size.
- Limit processing time and result size.
- Use schema validation where appropriate, without treating schemas as XPath injection protection.
- Partition documents by tenant or data scope where feasible instead of querying one large multi-group XML file.
- Keep parser and XPath engine libraries updated via dependency management.

Parser hardening primarily mitigates XXE and XML resource exhaustion. XPath variable binding remains necessary to prevent data from altering expression structure. Conversely, safely bound queries do not make an XML parser permitting external entities safe.

## Designing XPath inventory records

Each XPath execution point should be documented to track data sources, queries, documents, and access rights.

| Field | Content to record |
|---|---|
| XPath sink ID | Identifier of the XPath compile/evaluate site |
| Application / service | Component using XPath |
| Source | Form, API, SOAP, XML file, database, queue, or config |
| Dataflow | Path from source to query construction and sink |
| XML document | Document type, storage location, owner, and sensitivity level |
| Query purpose | Search, filter, verification, mapping, or business decision |
| Expression location | Source code, template, stylesheet, or configuration |
| Dynamic components | Values, node names, attributes, or fragments that can vary |
| Variable binding | Library, variables, and how values are bound |
| Namespace handling | Prefixes, namespace URIs, and config source |
| Caller / principal | Who or which workload can trigger the query |
| Authorization | Permissions on documents, nodes, tenants, and actions |
| Parser configuration | DTD, external entities, secure processing, and limits |
| Resource limits | XML size, depth, timeouts, and result limits |
| Error / logging | Error behavior, redaction, and audit events |
| Owner / evidence | Responsible team, tests, code references, and verification date |

Avoid storing full XML documents or sensitive data inside the inventory unless needed. Record metadata, reference locations, and data classifications; restrict access to inventory records because they describe internal structures and access paths.

## XPath injection surface discovery and assessment workflow

### 1. Define scope

List applications, APIs, SOAP services, workers, repositories, XML documents, environments, and owning teams in scope. Define permitted test data, accounts, and authorizations. Explicitly exclude out-of-scope partner systems or IdPs.

### 2. Locate XPath sinks

Review source code, dependencies, configs, stylesheets, and wrappers to locate XPath compilation or evaluation points. Check synchronous code, workers, scheduled jobs, and XML integrations.

### 3. Trace data sources

For each sink, determine which values originate from requests, XML uploads, databases, queues, configs, or external systems. Trace through mapping, serialization, storage, and background processing. Document where validation occurs.

### 4. Inspect expression construction

Verify whether queries are concatenated; whether values are bound via variable resolvers or equivalent APIs; whether callers can control entire expressions, node names, or fragments. Verify namespaces and query structures come from trusted sources.

### 5. Evaluate documents and parsers

Determine what information XML documents hold, tenant scope, who generates documents, and how parsers are configured. Inspect DTD, external entity settings, size limits, depth, node counts, and timeouts.

### 6. Evaluate permissions and results

Verify which documents and nodes callers are authorized to query; whether results drive display or authorization decisions; whether the backend enforces object/tenant checks independently; and whether responses leak out-of-scope data.

### 7. Safe testing

Use test XML and test accounts. Test valid inputs containing quotes, Unicode characters, empty strings, oversized values, and out-of-allowlist inputs. Verify variables bind as data, query structure remains invariant, users cannot select unauthorized nodes, and errors do not leak document content. Never attempt to extract real data or overload services.

### 8. Document and update the inventory

Record sink, source, dataflow, expression, binding mechanism, parser, document, principal, permissions, limits, owner, and evidence. Track remediation, re-verify with appropriate tests, and update when libraries, queries, schemas, or data sources change.

## Example: looking up employee records in XML

An internal service stores an employee directory in XML and provides an API to look up profiles by employee ID. Each profile contains ID, name, and department. The API may return only profiles within the caller's permitted scope.

Vulnerable pattern:

~~~python
employee_id = request.args["employeeId"]
expression = "/directory/employee[@id = '" + employee_id + "']"
nodes = document.xpath(expression)
~~~

Safer pattern:

~~~python
employee_id = request.args["employeeId"]
nodes = document.xpath(
    "/directory/employee[@id = $employee_id]",
    employee_id=employee_id
)

if not nodes:
    return not_found()

employee = nodes[0]
if not authorization.can_view_employee(current_principal, employee):
    return forbidden()

return serialize_allowed_fields(employee)
~~~

In the safe pattern, `employee_id` is bound as an XPath variable; after selecting the node, the application still checks the principal's permissions for that employee and returns only permitted fields. Handle multiple matching nodes according to data rules rather than arbitrarily picking the first element if uniqueness is unguaranteed.

| Component | Risk | Control |
|---|---|---|
| API parameter | Values capable of altering expression | Format validation and variable binding |
| XML document | May contain multi-department data | Data classification and access restrictions |
| XPath expression | String concatenation alters predicate | Fixed query structure |
| Query result | May return nodes outside caller scope | Independent authorization by principal and object |
| Error response | May disclose XML structure | Generic messages and redacted logs |

## Prioritizing XPath injection risk

Factors to consider when ranking:

- Whether data sources are controllable by Internet users, partners, or authenticated users.
- Whether expressions are concatenated or accepted wholesale from callers.
- Whether XPath queries documents containing personal, financial, identity, or secret data.
- Whether results drive authentication, authorization, or business decisions.
- Whether documents hold data across multiple tenants or groups.
- Whether callers can query many nodes, complex expressions, or large documents.
- Whether errors and responses can disclose XML structure or contents.
- Whether parsers and XPath engines enforce resource limits, logging, and monitoring.

| Priority | Indicative signs | Action |
|---|---|---|
| Urgent | Internet/partner input concatenated directly with access to sensitive docs or auth decisions | Restrict access path, fix query construction, and verify data scope |
| High | Dynamic XPath over user data lacking variable binding or result authorization | Prioritize variable binding, fixed queries, and authorization checks |
| Medium | Queries bind variables, yet parser hardening, resource limits, errors, or logging are incomplete | Add hardening and time-bound testing |
| Low | Fixed expressions, bound variables, verified permissions, and bounded documents | Maintain monitoring and periodic review |

This is a reference framework. Adjust for data sensitivity, exposure, business impact, and evidence confidence.

## Testing and post-remediation verification

Testing should focus on verifying data is handled strictly as values and authorization is enforced independently:

- Test valid strings containing single quotes, double quotes, or Unicode characters to verify variable binding.
- Verify expression structure remains constant as input values change.
- Verify out-of-allowlist values are rejected prior to node selection.
- Verify callers cannot submit entire XPath expressions or alter node names/fragments outside permitted lists.
- Use two test accounts or tenants to confirm cross-scope nodes cannot be viewed.
- Test empty results, multiple results, missing attributes, and schema-invalid data.
- Test XML size, depth, node count, and query timeout limits.
- Verify errors do not expose expressions, internal paths, or XML contents.
- Verify parsers do not access external entities or unintended resources.
- Verify logs capture sufficient events without unnecessary documents, credentials, or sensitive data.

Exploit payloads against real data are not needed to prove controls. Use XML fixtures, mock repositories, and unit tests to demonstrate invariant query structure. Runtime testing must remain within approved environments and scope.

## Maintaining the inventory as the system changes

The XPath surface changes when applications add XML endpoints, swap parsers, add documents, alter queries, or change libraries. Update the inventory when:

- Adding or changing XPath expressions, XSLT, or query wrappers.
- Adding new data sources from APIs, SOAP, uploads, queues, or partners.
- Changing XML documents, schemas, namespaces, or tenant scopes.
- Changing parser libraries, XPath engines, or secure processing configs.
- Changing authentication, authorization, or how query results are consumed.
- Adding dynamic filtering, advanced search, or user-selectable fields.
- Discovering concatenated queries, data-leaking parser errors, or abnormally expensive queries.

XPath sink reviews can be integrated into code reviews, SAST, dependency checks, and XML integration design reviews. Automated tools can flag dynamic XPath string construction, but findings require verification of actual dataflows and controls. Do not treat every XPath expression as a vulnerability; fixed queries with bound variables and proper authorization are normal usage.

Useful metrics include count of inventoried XPath sinks, percentage using variable binding, count accepting caller-supplied expressions, count accessing sensitive XML, percentage of documents with parser limits, findings lacking authorization, and remediation time for unowned sinks.

## Common misunderstandings

- **Only XML uploads have XPath injection.** APIs, SOAP, databases, queues, configs, and internal documents can also supply query-influencing data.
- **Escaping quotes is enough.** XPath has diverse contexts and libraries; variable binding is far more reliable than custom escaping.
- **Variable binding automatically solves authorization.** It prevents syntax changes but does not decide which nodes a caller may view.
- **Disabling DTDs prevents XPath injection.** That primarily mitigates XML parser/XXE risks and does not replace variable binding.
- **XPath injection and XXE are the same flaw.** One lies in query construction; the other lies in how the parser processes external entities.
- **Checking only endpoints without workers is sufficient.** Data can flow through databases or queues before reaching an XPath sink.
- **No parser errors means the query is safe.** Expressions can still return unintended data without raising errors.
- **Authenticated callers can query any node.** Authentication does not substitute for document, object, and tenant permissions.
- **Letting users send arbitrary XPath adds harmless flexibility.** Doing so turns the application into a privileged query engine requiring dedicated controls.
- **Small XML documents need no limits.** High request rates or complex expressions can still consume substantial resources.

## Self-check

1. How does XPath injection occur when input data affects expressions?
2. Distinguish XPath injection, XXE, and XSLT injection.
3. Why is variable binding safer than string concatenation or custom XPath literal escaping?
4. Which authorization issues does variable binding not solve?
5. Which data sources can traverse queues or databases before reaching an XPath sink?
6. Why must both XML parsers and XPath engines be inventoried?
7. Which fields belong in an XPath inventory to track sources, sinks, documents, and permissions?

## Conclusion

The XPath injection surface encompasses data sources capable of influencing XPath expressions, query compile/evaluation points, and XML documents reachable by queries. Effective inventorying requires tracing dataflows from forms, APIs, SOAP, XML files, databases, and queues to XPath sinks; identifying query construction, variable binding, parsers, permissions, and resource limits. Keeping query structures fixed, binding values as variables, enforcing independent authorization on results, and hardening XML parsers reduce the risks of query manipulation, data leakage, and resource exhaustion. When sinks are documented, tested with mock data, and updated alongside system changes, organizations maintain stronger control over XML processing points in the attack surface.
