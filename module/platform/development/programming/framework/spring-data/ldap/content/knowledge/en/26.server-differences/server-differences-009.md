# LDAP Controls and Server-Specific Matching Rules

When an application searches or updates LDAP entries, standard filters only describe selection criteria. In many scenarios, the application also needs the server to **paginate results, sort server-side, assert a precondition before writing, return the entry before or after an update, read deleted objects, or evaluate specialized comparisons**. LDAP provides two mechanisms to support these needs: **controls** attached to operations and **matching rules** used in filters and comparisons.

These two mechanisms serve different roles. An **LDAP control** is metadata attached to an LDAP message to alter or extend an operation's behavior. A **matching rule** defines how the server compares an attribute value against an assertion value—such as case-insensitive string matching, integer comparison, or bit-flag tests. A matching rule can be invoked by OID inside an extensible match filter.

In the `SPRING_DATA_LDAP` module, you need to understand how Spring LDAP sends and receives controls via **DirContextProcessor**, how to inspect server capabilities through Root DSE and schemas, and how to separate RFC-portable behavior from OpenLDAP, Active Directory, and version-specific behavior.

> **Implementation rule:** Never assume two LDAP servers support the same OIDs or identical semantics. Discover capabilities, check criticality and response controls, and test on the exact server and version you will deploy against.

## 1. Distinguishing LDAP Controls and Matching Rules

| Mechanism | Attached Where? | Used For What? | Example |
| --- | --- | --- | --- |
| **Request control** | LDAP request message | Requests additional server behavior | Simple paged results, server-side sort |
| **Response control** | LDAP response message | Returns control status or output | Sort result, paging cookie |
| **Matching rule** | Filter assertion or Compare operation | Defines how attributes compare against assertions | **caseIgnoreMatch**, **integerMatch** |
| **Extensible match** | A Search filter branch | Invokes a specific matching rule by name/OID | AD bitwise AND, transitive membership |

Example:

~~~text
Request control:
  SearchRequest + PagedResultsControl
  -> server returns one page and a cookie

Matching rule:
  (userAccountControl:1.2.840.113556.1.4.803:=2)
  -> server checks whether bit 0x2 is set
~~~

A control is not part of the filter text. Likewise, a matching rule is not a request control. Both can appear in the same `SearchRequest`, yet each preserves its own contract.

## 2. Control Structure in LDAPv3

Per RFC 4511, an LDAP message may carry one or more controls. A control consists of:

| Field | Meaning |
| --- | --- |
| **controlType** | Dotted-decimal OID identifying the control |
| **criticality** | Indicates whether the operation may proceed if the control cannot be applied |
| **controlValue** | OCTET STRING holding control data formatted per the OID's specification |

Clients send **request controls** in LDAP requests. Servers may return **response controls** in LDAP responses. A request control may have a response control with the same OID or a distinct OID, depending on the specification.

A control affects only the LDAP message to which it is attached. For example, a control attached to a `SearchRequest` does not automatically carry over to a subsequent `BindRequest`. If a control is needed across multiple searches, the application must attach it to each request via the appropriate API.

### 2.1. OID and controlValue

An OID uniquely identifies the control type. **controlValue** is not an arbitrary string: the specification may require BER-encoded ASN.1, an opaque byte cookie, an integer, or no value at all. Clients must never guess the value layout from the OID.

Examples of common OIDs:

| Control | OID | Specification / Vendor |
| --- | --- | --- |
| Simple Paged Results | **1.2.840.113556.1.4.319** | RFC 2696 |
| Server-side Sort request | **1.2.840.113556.1.4.473** | RFC 2891 |
| Server-side Sort response | **1.2.840.113556.1.4.474** | RFC 2891 |
| Assertion Control | **1.3.6.1.1.12** | RFC 4528 |
| Pre-Read | **1.3.6.1.1.13.1** | RFC 4527 |
| Post-Read | **1.3.6.1.1.13.2** | RFC 4527 |
| ManageDsaIT | **2.16.840.1.113730.3.4.2** | LDAPv3 control |

The OIDs in this table are protocol identifiers; whether a given server implements them must still be verified.

## 3. Criticality Determines Behavior When a Server Lacks Support

The **criticality** field has special significance on request controls:

- **criticality = TRUE**: if the server does not recognize the control, cannot apply it, or rejects it for that operation, the server **must not execute the operation** and must return **unavailableCriticalExtension**.
- **criticality = FALSE** (or omitted): the server may ignore an unsupported control and execute the operation normally.

This directly impacts application correctness. If business logic is only valid when the server sorts results, sending a non-critical sort control and receiving an unsorted list can cause incorrect processing. If a control is purely a performance optimization with a valid fallback, non-critical may be appropriate.

### 3.1. Do Not Infer Control Execution Solely from SearchResult

A `SearchRequest` can succeed while the server quietly ignores a non-critical control. Some controls also return a response control with its own status independent of the operation's result code. Therefore:

- Inspect the response control whenever the specification defines one.
- For server-side sort, read **SortResponseControl** and verify its **resultCode** is success.
- For paged results, inspect the response cookie and whether more pages remain.
- Handle cases where the response control is absent or the server omits an expected control.

### 3.2. Do Not Combine Controls Arbitrarily

An LDAP message can carry multiple controls, but arbitrary combinations are not guaranteed valid. If specifications do not define how controls interact or their ordering, the server may return **protocolError**. Especially when combining paging, sort, VLV, and vendor controls, consult each RFC/vendor's compatibility rules.

## 4. Capability Discovery via Root DSE and Subschema

Never choose controls or matching rules based purely on LDAP product names. Query the Root DSE before enabling features.

### 4.1. What Does Root DSE Expose?

Root DSE is the special entry at the empty base DN. Useful operational attributes typically include:

| Attribute | Information |
| --- | --- |
| **supportedLDAPVersion** | Supported LDAP protocol versions |
| **supportedControl** | Control OIDs advertised by the server |
| **supportedExtension** | Supported extended operation OIDs |
| **supportedFeatures** | Protocol feature OIDs |
| **supportedSASLMechanisms** | Supported SASL mechanisms |
| **namingContexts** | Naming contexts / base DNs served |
| **subschemaSubentry** | DN of the subschema entry for schema inspection |

**supportedExtension** lists extended operations, not controls. **supportedControl** is likewise not a list of matching rules.

### 4.2. Querying Root DSE with ldapsearch

~~~bash
ldapsearch -LLL -x \
  -H ldaps://ldap.example.test:636 \
  -b "" -s base "(objectClass=*)" \
  supportedLDAPVersion supportedControl supportedExtension \
  supportedFeatures supportedSASLMechanisms namingContexts \
  subschemaSubentry
~~~

Example output might contain:

~~~text
dn:
supportedLDAPVersion: 3
supportedControl: 1.2.840.113556.1.4.319
supportedControl: 1.3.6.1.1.12
supportedControl: 1.3.6.1.1.13.1
supportedControl: 1.3.6.1.1.13.2
subschemaSubentry: cn=Subschema
~~~

This is an illustrative example only; actual OIDs depend on server, version, configuration, and backend.

### 4.3. Inspecting Matching Rules in Schema

If Root DSE returns **subschemaSubentry**, read the schema attributes at that DN:

~~~bash
ldapsearch -LLL -x \
  -H ldaps://ldap.example.test:636 \
  -b "cn=Subschema" -s base "(objectClass=subschema)" \
  matchingRules matchingRuleUse attributeTypes
~~~

Replace **cn=Subschema** with the exact DN returned in **subschemaSubentry**. In the schema:

- **matchingRules** describes each matching rule's OID, name, and assertion syntax.
- **matchingRuleUse** describes which attribute types can use the rule in `extensibleMatch`.
- **attributeTypes** declares syntax along with default **EQUALITY**, **ORDERING**, and **SUBSTR** rules.

Some servers do not publish the complete schema or disallow anonymous reads of subschema. In those cases, rely on server documentation, an account authorized to read schema, and integration tests.

### 4.4. Matching Rules Are Not Necessarily Advertised on Root DSE

RFC 4512 defines subschema and **matchingRuleUse**, yet Active Directory provides no Root DSE attribute listing supported matching rules. For AD, consult documentation for your DC/AD DS/AD LDS version and test actual filters. Never treat an OID appearing in **supportedControl** as proof that a matching rule with the same OID exists.

## 5. Using Controls in Spring LDAP

Spring LDAP integrates controls into searches via **DirContextProcessor**. **LdapTemplate** invokes:

1. **preProcess(ctx)** before running the search to attach request controls.
2. Execute the search and exhaust the **NamingEnumeration**.
3. **postProcess(ctx)** after the search to read response controls.

Abbreviated signature:

~~~java
public interface DirContextProcessor {
    void preProcess(DirContext ctx) throws NamingException;
    void postProcess(DirContext ctx) throws NamingException;
}
~~~

When using LDAPv3 controls, configure **LdapContextSource** so operations receive an **LdapContext**. Spring LDAP requires **LdapContext** because the JNDI Control API is part of LDAPv3; a plain **DirContext** is insufficient.

### 5.1. Search with a Processor

~~~java
SearchControls controls = new SearchControls();
controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
controls.setReturningAttributes(new String[]{"uid", "cn", "mail"});

List<Person> people = ldapTemplate.search(
    "ou=people",
    "(objectClass=inetOrgPerson)",
    controls,
    personAttributesMapper,
    dirContextProcessor
);
~~~

**dirContextProcessor** is invoked before and after the operation. Never store context or response-control state in a shared mutable singleton processor across concurrent searches; create a fresh processor/exchange per operation unless a specific API is explicitly designed as immutable with a defined lifecycle.

### 5.2. Controls on Update Operations

**DirContextProcessor** wraps searches. For controls attached to Modify, Delete, or ModifyDN, use **LdapTemplate.executeReadWrite(...)** to work directly with **LdapContext**. Request controls must supply a `controlValue` matching the RFC/vendor format; Assertion Control specifically requires a BER-encoded LDAP Filter. Never pass plain filter text as `controlValue`.

The snippet below illustrates the JNDI lifecycle once the adapter has constructed a **javax.naming.ldap.Control** with the proper OID and RFC 4528 BER value. JNDI's **BasicControl** can wrap BER bytes produced by a dedicated LDAP encoder; never pass raw filter text in the byte array:

~~~java
import java.util.Arrays;
import javax.naming.ldap.BasicControl;
import javax.naming.ldap.Control;
import javax.naming.ldap.LdapContext;

Control assertionControl = new BasicControl(
    "1.3.6.1.1.12", true, assertionControlValueBer
);

ldapTemplate.executeReadWrite(ctx -> {
    LdapContext ldapContext = (LdapContext) ctx;
    Control[] previous = ldapContext.getRequestControls();
    Control[] requestControls;

    if (previous == null || previous.length == 0) {
        requestControls = new Control[]{assertionControl};
    } else {
        requestControls = Arrays.copyOf(
            previous, previous.length + 1
        );
        requestControls[previous.length] = assertionControl;
    }

    try {
        ldapContext.setRequestControls(requestControls);
        ldapContext.modifyAttributes(relativeDn, modifications);
        return null;
    } finally {
        // Prevent controls from this operation from leaking into the next context borrow.
        ldapContext.setRequestControls(previous);
    }
});
~~~

**assertionControl**, **relativeDn**, and **modifications** are prepared by the application; the snippet does not encode the Assertion Control itself. Per RFC 4528, Assertion Control **has no response control**: if the assertion evaluates to false or undefined, the server returns **assertionFailed (122)** and skips the update. When using connection pooling, restoring previous request controls before returning the context to the pool is especially critical. For controls that do return response controls, read responses inside the callback and verify the OID and result.

### 5.3. Spring LDAP 4.1 and Newer

Spring LDAP 4.1 introduced the **ControlExchange** and **ControlExchangeDirContextProcessor** abstractions to pair request controls with response controls. Specialized classes include:

- **PagedResultsControlExchangeDirContextProcessor**
- **PagedResultsControlExchange**
- **SortControlExchange**

**SortControlDirContextProcessor** and some older processors are deprecated; on newer versions, prefer **ControlExchangeDirContextProcessor** with **SortControlExchange**. If your project uses Spring LDAP 3.x or 4.0, APIs may differ; follow your active BOM/version.

## 6. Simple Paged Results: Splitting a Search Across Pages

Simple Paged Results per RFC 2696 uses control OID **1.2.840.113556.1.4.319**. The client sends a page size and cookie; the server returns a slice of entries along with a cookie for the next page. The cookie is opaque: clients must never read or modify its contents.

Paging controls response size and memory usage. It is not random-access pagination like SQL `OFFSET`, does not create an immutable snapshot of the directory, and does not guarantee identical result sets if entries change between pages.

### 6.1. Paging Example with Spring LDAP 4.1+

~~~java
List<Person> getAllPeople() {
    SearchControls searchControls = new SearchControls();
    searchControls.setSearchScope(SearchControls.SUBTREE_SCOPE);
    searchControls.setReturningAttributes(new String[]{"uid", "cn"});

    PagedResultsControlExchangeDirContextProcessor processor =
        new PagedResultsControlExchangeDirContextProcessor(200);

    return SingleContextSource.doWithSingleContext(
        contextSource,
        operations -> {
            List<Person> result = new LinkedList<>();
            do {
                List<Person> page = operations.search(
                    "ou=people",
                    "(&(objectClass=inetOrgPerson))",
                    searchControls,
                    personAttributesMapper,
                    processor
                );
                result.addAll(page);
            } while (processor.hasMore());
            return result;
        }
    );
}
~~~

This example assumes **contextSource** and **personAttributesMapper** are service dependencies. **searchControls** and **processor** are created fresh per call; never share cookies across two requests.

### 6.2. Paging Requires the Same Connection

The paged-results cookie tracks server state on the connection. Spring LDAP requires using the same underlying connection across pages. **SingleContextSource.doWithSingleContext(...)** or a transaction-aware context keeps the connection bound across the loop. Never open a new context per page and send the old cookie over another connection.

### 6.3. What to Verify

- Does the server advertise and implement the paging OID?
- Is page size capped by server policy?
- Is a cookie returned after each page and empty at the end?
- Are search base, filter, attributes, and sort keys kept identical across pages?
- Are duplicates/omissions handled if entries are added, modified, or deleted mid-pagination?
- Does the application stop paging and release the context if the client cancels the request?

## 7. Server-Side Sort: Sorting on the LDAP Server

RFC 2891 defines server-side sorting:

| Control | OID | Role |
| --- | --- | --- |
| Sort request | **1.2.840.113556.1.4.473** | Sends list of sort keys and direction |
| Sort response | **1.2.840.113556.1.4.474** | Reports sort success or error code |

Server-side sorting is useful when clients need results ordered according to an LDAP attribute's ordering rule. The server must know an ordering matching rule compatible with the sort key attribute; if the attribute or rule is unsuitable, the response control may report **noSuchAttribute** or **inappropriateMatching**.

### 7.1. Sort Example with Spring LDAP 4.1+

~~~java
import javax.naming.directory.SearchControls;
import javax.naming.ldap.SortControl;
import javax.naming.ldap.SortResponseControl;
import org.springframework.ldap.control.ControlExchangeDirContextProcessor;
import org.springframework.ldap.control.SortControlExchange;

SearchControls searchControls = new SearchControls();
searchControls.setSearchScope(SearchControls.SUBTREE_SCOPE);

SortControlExchange exchange =
    new SortControlExchange("sn", "givenName");

ControlExchangeDirContextProcessor<SortControl, SortResponseControl>
    processor = new ControlExchangeDirContextProcessor<>(exchange);

List<Person> people = ldapTemplate.search(
    "ou=people",
    "(objectClass=inetOrgPerson)",
    searchControls,
    personAttributesMapper,
    processor
);

SortResponseControl sortResponse =
    processor.getExchange().getResponse();

if (sortResponse == null || sortResponse.getResultCode() != 0) {
    throw new IllegalStateException(
        "LDAP server did not confirm the requested sort"
    );
}
~~~

This snippet demonstrates the Spring LDAP 4.1+ API; import **SortControl**, **SortResponseControl**, **SortControlExchange**, and **ControlExchangeDirContextProcessor** from JNDI/Spring LDAP. If the server does not support sorting, never treat results as sorted. If a fallback is needed, sort client-side over a bounded result set or return an error per your API contract.

### 7.2. Combining Sort with Paging

When combining sort control with paged results:

- Send the identical list of sort keys in every `SearchRequest` of the paging sequence.
- Never change key ordering between pages.
- The server must sort the entire logical result set, not just each page individually.
- Inspect the sort response control to confirm the server applied the sort.
- Maintain the connection and paging cookie across the full lifecycle.

If a server only sorts per page, the combined result will not be globally sorted. RFC 2891 defines how sort and paging interact to avoid this pitfall.

## 8. Assertion Control: Conditional Updates

Assertion Control per RFC 4528 has OID **1.3.6.1.1.12**. Its control value is a BER-encoded filter. The server performs the update only if the assertion filter matches the entry at operation execution time.

This implements **compare-and-set** at the LDAP operation level. For example, an application wants to update **description** only when **version** is still **42**:

~~~text
ModifyRequest:
  DN: uid=linh,ou=people,dc=example,dc=com
  Modification:
    replace description = "Updated"

Assertion Control:
  (version=42)
~~~

If the entry already has **version=43**, the server rejects the update instead of overwriting another client's edit. Assertion control can attach to Add, Compare, Delete, Modify, ModifyDN, and Search; it is not used with Abandon, Bind, Unbind, or StartTLS.

### 8.1. Distinguishing Assertion Control from SearchRequest Filters

A filter in `SearchRequest` selects matching entries. Assertion control attaches to an operation to check a condition on the target entry atomically as the server executes that operation. Both filters share LDAP syntax, yet differ in placement and effect.

### 8.2. Do Not Assume Universal Server Support

Verify **supportedControl** contains OID **1.3.6.1.1.12**. When the assertion is mandatory to prevent lost updates, send the control as critical and handle **unavailableCriticalExtension** and assertion-failed errors properly. Never silently drop the control and proceed with the write.

## 9. Pre-Read and Post-Read: Reading Entry State Within the Same Update

RFC 4527 defines two controls allowing the server to return a copy of the entry immediately before or after an update:

| Control | OID | Used with Operations |
| --- | --- | --- |
| Pre-Read request/response | **1.3.6.1.1.13.1** | Modify, Delete, ModifyDN |
| Post-Read request/response | **1.3.6.1.1.13.2** | Add, Modify, ModifyDN |

The client sends a list of attribute names in the control value. The server returns a `SearchResultEntry` inside the response control. Reading and updating are processed atomically/isolated per the control specification, subject to ACLs and other constraints.

### 9.1. When to Use Pre-Read

Pre-Read is useful when you need the pre-update values without issuing a separate `SearchRequest` right before `ModifyRequest`—for example, changing account status while capturing the prior **description** and **modifyTimestamp**.

### 9.2. When to Use Post-Read

Post-Read is useful when you need server-populated values immediately after Add/Modify/ModifyDN, including operational attributes such as **modifyTimestamp** or **entryUUID** if the server allows returning them. This lets the application receive committed server state in the same update response.

### 9.3. Limits and Access Rights

- Request only needed attributes to avoid fetching unrelated sensitive data.
- Servers still enforce ACLs; the control does not bypass read permissions.
- If the update fails, the corresponding response control is not returned as a successful update.
- Never assume a server supports RFC 4527 merely because it supports RFC 4511.

## 10. ManageDsaIT: Operating on Referral Entries

**ManageDsaIT** has OID **2.16.840.1.113730.3.4.2**. This control alters how a server handles referral entries on certain operations, letting clients manage referral objects directly as directory entries instead of having the server return or chase referrals as usual.

This control is useful for directory administration tools that read or edit referral entries. It is not a blanket way to disable referrals across all operations, nor does it replace proper referral/chaining configuration.

Before using it:

- Verify the server advertises the ManageDsaIT OID in **supportedControl**.
- Identify which operations accept the control.
- Verify the client/provider sends the control on the right LDAP message.
- Never allow external requests to enable ManageDsaIT to bypass the application's referral-handling logic.

## 11. Summary of Standard Controls and Use Cases

| Control | OID | Use Case | What to Watch |
| --- | --- | --- | --- |
| Simple Paged Results | **1.2.840.113556.1.4.319** | Reading large result sets in pages | Opaque cookie; many servers require same connection |
| Server-side Sort | **1.2.840.113556.1.4.473** | Sorting results on the server | Read response OID **.474** to confirm |
| Assertion | **1.3.6.1.1.12** | Conditional updates | Assertion filter evaluated within operation |
| Pre-Read | **1.3.6.1.1.13.1** | Reading entry before update | Valid only on RFC-specified operations |
| Post-Read | **1.3.6.1.1.13.2** | Reading entry after update | Subject to ACLs and attribute selection |
| ManageDsaIT | **2.16.840.1.113730.3.4.2** | Managing referral entries | Server/provider dependent |

These controls have their own specifications and implementation histories. Some servers offer partial support; others require specific permissions or configuration. Use Root DSE discovery and real tests instead of hardcoding one capability matrix for every environment.

## 12. Matching Rules Define Comparison Semantics

A matching rule defines how to normalize and compare an attribute value against an assertion value. An attribute type's schema can specify:

- **EQUALITY**: equality comparison.
- **ORDERING**: ordering comparison, used by `>=` and `<=` filters.
- **SUBSTR**: substring comparison, used by wildcard filters.

For example, **cn** may use **caseIgnoreMatch** for equality and **caseIgnoreSubstringsMatch** for substrings. Thus **cn=Alice** can match **alice** depending on schema and matching rules.

Matching rules are not uniform across the whole directory. The same characters or strings can compare differently on attributes with different syntaxes or rules.

### 12.1. Examples of Common Rules

| Matching Rule | OID | Kind | Meaning |
| --- | --- | --- | --- |
| **distinguishedNameMatch** | **2.5.13.1** | Equality | Compares DNs |
| **caseIgnoreMatch** | **2.5.13.2** | Equality | Case-insensitive string match |
| **caseIgnoreOrderingMatch** | **2.5.13.3** | Ordering | Case-insensitive ordering |
| **caseIgnoreSubstringsMatch** | **2.5.13.4** | Substrings | Case-insensitive substrings |
| **caseExactMatch** | **2.5.13.5** | Equality | Case-sensitive string match |
| **caseExactOrderingMatch** | **2.5.13.6** | Ordering | Case-sensitive ordering |
| **caseExactSubstringsMatch** | **2.5.13.7** | Substrings | Case-sensitive substrings |
| **integerMatch** | **2.5.13.14** | Equality | Integer equality |
| **integerOrderingMatch** | **2.5.13.15** | Ordering | Integer ordering |

This list illustrates standard rules defined in RFC 4517; servers and schemas may implement additional rules.

### 12.2. Matching Rules Must Match Attribute Syntax

A rule only works with attribute/assertion syntaxes it supports. For instance, integer ordering makes no sense on an arbitrary binary attribute. When a rule is incompatible, the server may return **inappropriateMatching**. Never randomly cycle through OIDs until a filter runs; consult the schema and specification.

## 13. Schema Declares Default Matching Rules for Attributes

An `AttributeTypeDescription` may declare:

~~~text
attributeType (
  1.2.3.4
  NAME 'employeeNumber'
  EQUALITY integerMatch
  ORDERING integerOrderingMatch
  SYNTAX 1.3.6.1.4.1.1466.115.121.1.27
  SINGLE-VALUE
)
~~~

In this example:

- The attribute has integer syntax.
- Equality uses **integerMatch**.
- Ordering uses **integerOrderingMatch**.
- The attribute is single-valued.

This is an illustrative schema; attribute OID **1.2.3.4** is purely an example OID. Never register it in a production schema; organizations must use OIDs assigned to their own namespace.

### 13.1. matchingRuleUse

**matchingRuleUse** describes which attribute types may use a matching rule in `extensibleMatch`. It is schema metadata, not a control capability. If a server does not publish **matchingRuleUse**, that alone does not prove the rule does not exist; read the documentation and test appropriate queries.

### 13.2. Why Can Two Servers Return Different Results?

- Attribute schemas may specify different **EQUALITY**, **ORDERING**, or **SUBSTR** rules.
- One server may implement custom matching rules that another lacks.
- Value syntax and normalization may differ.
- A matching rule may be supported only for specific attribute types.
- A vendor-specific matching rule OID may work only on a specific product line or version.

Therefore, when migrating directories or switching LDAP servers, re-test queries that depend on matching rules.

## 14. ExtensibleMatch: Invoking a Matching Rule Directly in a Filter

LDAPv3 provides extensible match filters with the general syntax:

~~~text
(attribute[:dn][:matchingRuleOID]:=assertionValue)
~~~

Components:

- **attribute**: attribute description; may be omitted if the rule permits.
- **dn**: optional flag instructing the server to also test attributes present in the entry's DN.
- **matchingRuleOID**: name or OID of the matching rule.
- **assertionValue**: assertion value whose syntax is compatible with the rule.

Example:

~~~text
(cn:2.5.13.5:=Alice)
~~~

This filter requests comparing **cn** using **caseExactMatch**. A rule name may substitute for the OID if the server recognizes that descriptor.

### 14.1. The dnAttributes Flag

Example:

~~~text
(cn:dn:2.5.13.5:=Alice)
~~~

The **dn** flag tells the server to inspect **cn** attributes appearing in the entry's DN in addition to regular attribute values, per `extensibleMatch` semantics. This is not syntax for comparing a full DN; the rule invoked is still **caseExactMatch**.

### 14.2. Not Every Matching Rule Works with Every Attribute

The rule must accept the assertion value's syntax and apply to the attribute. Servers may also restrict `extensibleMatch` or scope rules to specific attributes. Check **matchingRuleUse**, vendor docs, and integration tests before shipping such filters to production.

## 15. Standard Matching Rules in OpenLDAP

OpenLDAP 2.6 supports many standard matching rules, such as:

- **caseIgnoreMatch** and **caseIgnoreSubstringsMatch** for directory strings.
- **caseExactMatch** for case-sensitive matching.
- **distinguishedNameMatch** for DN values.
- **integerMatch** and **integerOrderingMatch** for integer syntax.
- **numericStringMatch** for numeric strings.
- **octetStringMatch** for octet data.

Default rules are referenced by attribute schemas via **EQUALITY**, **ORDERING**, and **SUBSTR**. OpenLDAP also allows extending schemas and loading custom matching rule modules where implementations exist.

### 15.1. Inspecting Schema on OpenLDAP

Read **subschemaSubentry** from Root DSE, then query **matchingRules**, **matchingRuleUse**, and **attributeTypes**. With dynamic configuration, schemas may be loaded via `cn=config` or schema files depending on installation.

Never assume a custom schema is loaded simply because an LDIF schema file exists on disk. Confirm the server started with that schema and query Root DSE/subschema after reloading.

### 15.2. Controls on OpenLDAP Can Depend on the Backend

OpenLDAP 2.6 supports controls such as assertion, paging, pre-read/post-read, and permissive modify depending on build, configuration, and backend. The Monitor backend can list **supportedControl** per backend object, which is helpful when a single server hosts multiple databases/backends with differing control sets.

Do not assume that because an MDB backend supports a control, every backend or database on the same `slapd` supports it identically. Check Root DSE, monitor data when enabled, and run tests against the target database.

## 16. Active Directory-Specific Matching Rules

Active Directory adds several useful matching rules for numeric bitfields and DN links. These rules are not portable standard matching rules across all LDAP servers.

| Microsoft Name | OID | Supported per Microsoft Docs |
| --- | --- | --- |
| **LDAP_MATCHING_RULE_BIT_AND** | **1.2.840.113556.1.4.803** | AD DS / AD LDS |
| **LDAP_MATCHING_RULE_BIT_OR** | **1.2.840.113556.1.4.804** | AD DS / AD LDS |
| **LDAP_MATCHING_RULE_IN_CHAIN / TRANSITIVE_EVAL** | **1.2.840.113556.1.4.1941** | Windows Server 2008 and later |
| **LDAP_MATCHING_RULE_DN_WITH_DATA** | **1.2.840.113556.1.4.2253** | Windows Server 2012 R2 and later |

Microsoft explicitly notes these rules are invoked in `SearchRequest` `extensibleMatch` filters; they are not listed in a dedicated Root DSE attribute.

Per Microsoft's version matrix, BIT_AND and BIT_OR have been present since Windows 2000/ADAM; IN_CHAIN since Windows Server 2008 in AD DS and AD LDS; and DN_WITH_DATA since Windows Server 2012 R2 in AD DS and AD LDS. Verify your actual DC/AD LDS version before using them.

### 16.1. Bitwise AND: Testing Account Flags

**LDAP_MATCHING_RULE_BIT_AND** evaluates to TRUE when every bit set in the assertion value is also set in the attribute. For example, **userAccountControl** has flag **ACCOUNTDISABLE = 0x2 = 2**:

~~~text
(&(objectCategory=person)
  (objectClass=user)
  (userAccountControl:1.2.840.113556.1.4.803:=2))
~~~

This filter finds users with the disable bit set. The assertion value must be decimal—never pass hex strings or constant names.

### 16.2. Bitwise OR: Testing Any Matching Flag

**LDAP_MATCHING_RULE_BIT_OR** evaluates to TRUE if at least one bit in the assertion value is set in the attribute:

~~~text
(groupType:1.2.840.113556.1.4.804:=2147483648)
~~~

This tests the security-enabled bit in **groupType**. The decimal value **2147483648** corresponds to hex **0x80000000**.

### 16.3. IN_CHAIN: Querying Nested Group Relationships

**LDAP_MATCHING_RULE_IN_CHAIN** walks DN-linked chains to evaluate ancestor/nested-group membership. For example, finding users who are direct or transitive members of a group:

~~~text
(memberOf:1.2.840.113556.1.4.1941:=CN=Engineering,OU=Groups,DC=example,DC=com)
~~~

This rule applies only to AD-supported DN/link attributes; never use it as a generic string lookup. Check link read permissions, base DNs, and query load on large directories.

### 16.4. DN_WITH_DATA: Comparing DN Values with Embedded Data

**LDAP_MATCHING_RULE_DN_WITH_DATA** applies to link attributes with syntax **Object(DN-String)** or **Object(DN-Binary)**. It compares both the DN portion and the string/binary data portion; it is not a general DN comparison and does not apply to plain DN attributes.

Illustrative example with AD attribute **msDS-HasInstantiatedNCs**:

~~~text
(msDS-HasInstantiatedNCs:1.2.840.113556.1.4.2253:=B:8:0000000D:CN=Schema,CN=Configuration,DC=example,DC=com)
~~~

DN-Binary values combine a binary payload and a DN. Follow AD's exact encoding/value format for that attribute; never extrapolate `B:...` strings to arbitrary attributes.

### 16.5. AD-Specific Limits on extensibleMatch

Active Directory exposes only the four vendor-specific matching rules listed above for `extensibleMatch`. AD's regular comparison rules (such as Unicode string equality/ordering) are defined per syntax rather than exposed as portable `extensibleMatch` OIDs like RFC 4517's **caseExactMatch** or **caseIgnoreMatch**.

Additionally, AD **ignores the `dnAttributes` flag** in `MatchingRuleAssertion`, always treating it as FALSE. Consequently, filters like **(cn:dn:2.5.13.5:=Alice)** from section 14 are not portable to AD. AD also implements **approxMatch** identically to `equalityMatch` rather than performing true approximate matching.

## 17. Active Directory-Specific Controls

Active Directory advertises many control OIDs in Root DSE **supportedControl**. Representative controls include:

| Control | OID | Effect |
| --- | --- | --- |
| Paged Results | **1.2.840.113556.1.4.319** | Paginates search results |
| Show Deleted | **1.2.840.113556.1.4.417** | Exposes tombstone/deleted objects |
| Show Recycled | **1.2.840.113556.1.4.2064** | Exposes recycled objects |
| Show Deactivated Link | **1.2.840.113556.1.4.2065** | Exposes link attributes pointing to deleted objects |
| Sort request | **1.2.840.113556.1.4.473** | Sorts results on the DC |
| Extended DN | **1.2.840.113556.1.4.529** | Returns extended DNs containing `objectGUID` and optionally `objectSid` |
| DirSync | **1.2.840.113556.1.4.841** | Retrieves changes since a prior cookie |
| SD Flags | **1.2.840.113556.1.4.801** | Selects which security descriptor parts to read/write |
| Permissive Modify | **1.2.840.113556.1.4.1413** | Alters handling of redundant/missing modify items |

These are AD-specific controls and must not be assumed part of portable LDAPv3.

### 17.1. DirSync: Cookie-Based Incremental Synchronization

DirSync uses control OID **1.2.840.113556.1.4.841** to query objects changed since the previous sync. The server returns an opaque cookie; the client stores and sends it back on the next poll.

Key points:

- DirSync is designed to track changes across an entire naming context replica, not as a substitute for arbitrary subtree searches.
- Cookies are DC-issued; clients must not interpret them.
- Store cookies alongside domain/DC identifiers and sync state; handle cookie expiration or replication topology changes.
- Permissions to read change sets and control flags affect what the server returns.
- Do not confuse DirSync with paged results: paging splits one search result, whereas DirSync fetches changes since a previous state.

### 17.2. Show Deleted: Reading Tombstones

Control **1.2.840.113556.1.4.417** instructs the DC to return matching tombstone/deleted objects. Deleted objects retain a limited subset of attributes during their retention period before garbage collection removes them. Recycled objects require control **1.2.840.113556.1.4.2064**; link attributes pointing to deleted objects require **1.2.840.113556.1.4.2065** in the AD-specified control combinations.

Do not treat this control as a full object-restore facility. Permissions to read deleted objects, naming contexts, tombstone/recycled states, and retention policies all affect results. Certain deleted/recycled object classes require additional controls and version conditions.

### 17.3. Extended DN: Receiving GUID/SID Alongside DN

Control **1.2.840.113556.1.4.529** asks the DC to return DNs in an extended format that may include **objectGUID** and **objectSid**:

~~~text
<GUID=...>;<SID=...>;CN=SomeGroup,OU=Groups,DC=example,DC=com
~~~

This format helps when DNs change via rename/move and the application needs stable GUID/SID identifiers. Extended DN is a **server response format**, not a substitute DN to send in requests; the application parser must extract GUID/SID and the regular DN rather than passing the raw extended DN string to APIs expecting RFC 4514 DNs.

### 17.4. SD Flags: Selecting Security Descriptor Parts

Control **1.2.840.113556.1.4.801** selects which parts of a security descriptor are read or updated: OWNER, GROUP, DACL, SACL. When omitted, AD defaults to **15 (0x0000000F)**—all four parts (OWNER, GROUP, DACL, and SACL). Applications should request only the parts actually needed.

For Search, the server returns the security descriptor when the SD attribute is explicitly requested or all attributes are requested. For Modify, only the parts marked in the control are updated; other parts in the submitted value are ignored. If sent with Add, AD ignores the control.

Reading/writing SACLs and security descriptor components requires elevated privileges, often including audit-read rights. Never treat this control as an ACL bypass; the DC still enforces access checks.

## 18. Building Matching Rule Filters in Spring LDAP

For vendor-specific matching rules, keep OIDs and filter structures under application control. Never accept arbitrary OIDs or raw filter fragments from clients.

AD bitwise AND example:

~~~java
import static org.springframework.ldap.query.LdapQueryBuilder.query;
import org.springframework.ldap.query.LdapQuery;

LdapQuery disabledUsers = query().filter(
    "(&(objectCategory=person)(objectClass=user)"
    + "(userAccountControl:1.2.840.113556.1.4.803:=2))"
);
~~~

IN_CHAIN example with a validated group DN:

~~~java
LdapQuery members = query().filter(
    "(memberOf:1.2.840.113556.1.4.1941:={0})",
    validatedGroupDn
);
~~~

The **filter(format, params)** overload uses `MessageFormat` and encodes parameter values per Spring LDAP. Filter templates and matching rule OIDs must remain application-controlled literals. If dynamic attributes or rules are needed, map an enum to an allowlist of predefined filter templates.

### 18.1. Do Not Replace Vendor Matching Rules with Derived Queries

Method names like **findByUserAccountControl(...)** express store-supported equality/keyword semantics; they do not translate into AD `extensibleMatch` OIDs. When bitwise or transitive matching is needed, use explicit filters via `LdapQueryBuilder` or a custom repository implementation.

### 18.2. Do Not Parameterize OIDs Like Assertion Values

A matching rule OID is part of filter structure. Never pass a user-supplied OID as a parameter value expecting framework escaping to protect syntax. Select OIDs from a code allowlist, and bind/escape assertion values separately.

## 19. Server Differences, Common Errors, and Testing

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| **unavailableCriticalExtension** | Server does not support critical control | Check Root DSE/version; drop control only if business logic permits |
| Search succeeds without sorting | Non-critical sort control ignored or response reported error | Inspect `SortResponseControl`/`resultCode` |
| Invalid paging cookie | Switched connections or reused/out-of-order cookie | Reuse same connection; create fresh processor |
| **inappropriateMatching** | Matching rule incompatible with attribute syntax | Check schema `EQUALITY`/`ORDERING`/`SUBSTR` and `matchingRuleUse` |
| **protocolError** | Malformed `extensibleMatch` filter or invalid control combination | Inspect matching rule delimiters and `dnAttributes` flag |
| AD bitwise filter matches nothing | Used hex/string instead of decimal, or wrong bit flag | Convert value to decimal and verify attribute |
| IN_CHAIN returns missing results | Attribute is not a valid link, missing link read rights, or unsupported version | Verify AD DS version, link attribute, and ACLs |
| Show Deleted returns few attributes | Tombstones retain only a subset of attributes | Check lifecycle/retention; do not expect full objects |
| Root DSE lacks expected OID | Control unconfigured, different backend, or server omits it | Check vendor docs, monitor/backend, and integration tests |
| Sort + paging not globally ordered | Server/client sorts per page or sort keys changed mid-loop | Keep sort keys identical; verify RFC 2891/RFC 2696 combined support |

### 19.1. Capability-Based Testing

For every supported server and version, maintain dedicated integration tests:

1. Read Root DSE and record **supportedControl**, **supportedExtension**, and **supportedFeatures**.
2. Read subschema to confirm syntax, **EQUALITY**, **ORDERING**, **SUBSTR**, and **matchingRuleUse** where published.
3. Run a test request for each control against small fixture data.
4. Inspect both the operation result code and response controls.
5. Verify behavior when a control is unsupported in both critical and non-critical modes.
6. Test matching rules with mixed case, numeric, DN, and bit-flag inputs.
7. Confirm vendor-specific filters only run on matching server/version targets and fail clearly elsewhere.

### 19.2. Never Use Production Data to Test Risky Controls

Controls such as Show Deleted, SD Flags, DirSync, Tree Delete, or admin controls can expose sensitive records or alter directory state. Test in a lab directory with controlled bind identities and ACLs. Log OIDs, operations, server versions, and result codes; avoid logging sensitive cookies, security descriptors, or full personal attributes.

## 20. Checklist, Hands-On Practice, and Review Questions

### 20.1. Pre-Deployment Checklist

~~~text
[ ] Root DSE queried on the exact target server/endpoint
[ ] Distinguished supportedControl, supportedExtension, and supportedFeatures
[ ] Read subschemaSubentry when inspecting matching rules
[ ] Did not assume supportedControl lists matching rules
[ ] Confirmed criticality matches business correctness requirements
[ ] Read response controls wherever required by specification
[ ] Paging reuses the same connection and maintains cookie lifecycle
[ ] Sort response checked rather than assuming server sorted results
[ ] Assertion control used when conditional updates are needed
[ ] Pre-read/post-read used only with RFC-permitted operations
[ ] Vendor-specific OIDs allowlisted in code
[ ] AD bitwise values passed in decimal
[ ] IN_CHAIN used only with appropriate link attributes
[ ] Target OpenLDAP backend/database verified separately
[ ] Integration tests run on every supported server/version
[ ] ACLs and read/write rights verified independently of controls
~~~

### 20.2. Hands-On Practice

1. Use `ldapsearch` to read Root DSE and record `supportedControl`, `supportedExtension`, `namingContexts`, and `subschemaSubentry`.
2. Read subschema and identify `EQUALITY`, `ORDERING`, and `SUBSTR` for `cn`, `uid`, `member`, and one numeric attribute.
3. Build a search with the paged results control and read all pages using Spring LDAP 4.1+.
4. Add server-side sorting, inspect the response control, and test a sort key lacking an ordering rule.
5. Use Assertion Control to modify an entry only when its `version` attribute holds the expected old value.
6. Use Pre-Read and Post-Read to capture values before and after a `ModifyRequest`.
7. In an OpenLDAP lab, compare controls advertised in Root DSE and the monitor backend.
8. In an Active Directory lab, find disabled users via bitwise AND.
9. Query nested group members via `IN_CHAIN`.
10. Test DirSync by persisting its cookie and resuming in a subsequent search.
11. Test Show Deleted in a lab and verify tombstones omit many original attributes.
12. Write a capability test confirming the application rejects enabling OIDs outside the server/version allowlist.

### 20.3. Review Questions

1. How do request controls and response controls differ?
2. What do `OID`, `criticality`, and `controlValue` represent?
3. When `criticality` is TRUE and the server lacks support for the control, what must happen?
4. Why does a successful `SearchResult` not prove the server applied a sort control?
5. How does `supportedControl` differ from `supportedExtension` and `supportedFeatures`?
6. Why can matching rules not be inferred from the list of controls?
7. What do `EQUALITY`, `ORDERING`, and `SUBSTR` describe in a schema?
8. What role does `matchingRuleUse` play in `extensibleMatch`?
9. How do `extensibleMatch` syntax and the `dnAttributes` flag work?
10. Why does paged results require the same underlying connection?
11. How does Assertion Control address lost updates at the LDAP operation level?
12. Which update operations accept Pre-Read and Post-Read?
13. How do AD's Bitwise AND and Bitwise OR differ?
14. Which attribute types are valid for `IN_CHAIN`?
15. How does DirSync differ from paged results in purpose and cookie lifecycle?

### 20.4. Takeaways

**Controls extend LDAP operation behavior; matching rules govern how servers compare values.** OIDs identify the mechanism, criticality controls whether the server may ignore an unsupported control, and response controls can carry status that must be checked explicitly. Spring LDAP uses **DirContextProcessor** to attach request controls and read response controls; since 4.1, **ControlExchangeDirContextProcessor** provides dedicated exchanges for paging and sorting.

Default matching rules come from attribute schemas via **EQUALITY**, **ORDERING**, and **SUBSTR**; `extensibleMatch` invokes rules by name or OID. OpenLDAP provides standard rules and extensible schemas; Active Directory adds bitwise AND/OR, `IN_CHAIN`, and `DN_WITH_DATA` alongside custom controls like DirSync, Show Deleted, Extended DN, and SD Flags. No single set of OIDs works across every server. Root DSE/schema discovery, response-control verification, ACL checks, and server/version-specific integration tests are essential for safe deployment.

## References

- [RFC 4511 — LDAPv3 Protocol](https://www.rfc-editor.org/rfc/rfc4511.html): LDAP messages, request/response controls, criticality, and SearchRequest.
- [RFC 4512 — LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512.html): Root DSE, subschema, matchingRules, and matchingRuleUse.
- [RFC 4517 — LDAP Syntaxes and Matching Rules](https://www.rfc-editor.org/rfc/rfc4517.html): standard equality, ordering, substring, and extensible matching rules.
- [RFC 2696 — Simple Paged Results](https://www.rfc-editor.org/rfc/rfc2696.html): paging cookies and client/server interaction.
- [RFC 2891 — Server Side Sorting](https://www.rfc-editor.org/rfc/rfc2891.html): sort request/response controls and paging interaction.
- [RFC 4528 — Assertion Control](https://www.rfc-editor.org/rfc/rfc4528.html): conditional operations via assertion filters.
- [RFC 4527 — Read Entry Controls](https://www.rfc-editor.org/rfc/rfc4527.html): Pre-Read and Post-Read.
- [RFC 3296 — Named Subordinate References in LDAP Directories](https://www.rfc-editor.org/rfc/rfc3296.html): ManageDsaIT control and referral entries.
- [IANA LDAP Parameters](https://www.iana.org/assignments/ldap-parameters): registry of LDAP control, extension, and filter feature OIDs.
- [Spring LDAP — Processing the DirContext](https://docs.spring.io/spring-ldap/reference/processing-the-dircontext.html): DirContextProcessor, controls, and paging.
- [Spring LDAP — ControlExchangeDirContextProcessor API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/control/ControlExchangeDirContextProcessor.html): request/response control lifecycle.
- [Spring LDAP — SortControlExchange API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/control/SortControlExchange.html): server-side sort exchange.
- [OpenLDAP 2.6 Administrator's Guide](https://www.openldap.org/doc/admin26/guide.html): schema matching rules and per-backend controls.
- [Microsoft — LDAP Matching Rules (extensibleMatch)](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-adts/4e638665-f466-4597-93c4-12f2ebfabab5): AD-specific matching rule OIDs and version support.
- [Microsoft — Search Filters](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-adts/0bb88bda-ed8d-4af7-9f7b-813291772990): AD `extensibleMatch`, `dnAttributes`, and `approxMatch` limitations.
- [Microsoft — LDAP_MATCHING_RULE_DN_WITH_DATA](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-adts/e5bfc285-05b9-494e-a123-c5c4341c450e): matching Object(DN-String) and Object(DN-Binary) values.
- [Microsoft — SD Flags Control](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-adts/932a7a8d-8c93-4448-8093-c79b7d9ba499): security descriptor parts and default values.
- [Microsoft — LDAP Extended Controls](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-adts/3c5e87db-4728-4f29-b164-01dd7d7391ea): list of AD controls and OIDs.
- [Microsoft — LDAP_SERVER_DIRSYNC_OID](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-adts/2213a7f2-0a36-483c-b2a4-8574d53aa1e3): incremental synchronization and cookies.
- [Microsoft — LDAP_SERVER_SHOW_DELETED_OID](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-adts/4b8f2a0e-9ea6-4be3-b639-4b019948c568): querying tombstones and deleted objects.
