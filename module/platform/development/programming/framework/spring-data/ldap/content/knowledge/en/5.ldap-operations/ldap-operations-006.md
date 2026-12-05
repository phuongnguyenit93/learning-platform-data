# Controls and Extended Operations

In the **LDAP Operations** chapter of **SPRING_DATA_LDAP**, you have seen how `LdapRepository` or `LdapTemplate` can search, add, modify, and delete entries. However, basic operations are not enough for every requirement: how do you fetch an employee list page by page, ask the server to sort results, assert a condition right at write time, identify the bound identity, or upgrade a connection to TLS?

LDAPv3 provides two key extension mechanisms:

- **LDAP controls:** attach extra directives or control information to an LDAP operation, such as **Search with pagination**.
- **LDAP extended operations:** define **a dedicated extended LDAP operation type**, such as **StartTLS** or **Who Am I?**.

They are typically identified by an **OID** (*Object Identifier*) and may carry ASN.1/BER-encoded data. In Java, **JNDI `LdapContext`** provides the low-level API for working with controls and extended requests; Spring LDAP adds processors and abstractions suited for `LdapTemplate`. Spring Data LDAP repositories facilitate working with entities, yet do not automatically implement every control or extended operation of every directory.

**Objectives:** distinguish the two mechanisms at the protocol level, explain OIDs and `criticality`, read server support via Root DSE, implement verified pagination, understand StartTLS/Who Am I/Password Modify, integrate cleanly with Spring LDAP, and test safely against a live directory.

## 1. Quick Distinction: Controls vs. Extended Operations

| Criterion | LDAP Control | LDAP Extended Operation |
| --- | --- | --- |
| Position in protocol | Optional `controls` field attached to an **LDAPMessage** | A `protocolOp` choice: `ExtendedRequest` |
| Function | Modifies or augments the semantics of the operation being performed | Invokes an extended operation with its own semantics |
| Identifier | `controlType` is an OID | `requestName` is an OID |
| Optional payload | `controlValue` | `requestValue`; response may include `responseName`, `responseValue` |
| Has `criticality`? | **Yes**, applies to request controls | **No** general `criticality` field analogous to controls |
| Examples | Paged Results, Server-Side Sort, Assertion Control | StartTLS, Who Am I, Password Modify |
| JNDI | `Control`, `LdapContext.setRequestControls(...)`, `getResponseControls()` | `ExtendedRequest`, `ExtendedResponse`, `LdapContext.extendedOperation(...)` |
| Nature | Not a new LDAP operation type | Itself an extended request/response type |

For example, fetching 200 employees using a `SearchRequest` with **Paged Results Control** is still a **Search**. Conversely, StartTLS is sent as an **ExtendedRequest**; it is not a Search with a "TLS control" attached.

```mermaid
flowchart TD
    A["LDAP client: Spring LDAP / JNDI"] --> B{"Goal?"}
    B -->|"Alter Search/Modify behavior"| C["Standard LDAP request\n+ request control OID"]
    B -->|"Invoke new operation"| D["ExtendedRequest\nrequestName = OID"]
    C --> E[("LDAP server")]
    D --> E
    E --> F["Response: result code\n+ response controls if any"]
    E --> G["ExtendedResponse:\nresult code + responseValue if any"]
```

## 2. Why Does LDAP Need OIDs and BER Encoding?

LDAP allows defining features without redesigning the entire protocol syntax. An **OID** uniquely identifies a control, extended operation, or matching rule. For instance, `1.2.840.113556.1.4.319` is the OID for **Simple Paged Results**.

Two points to keep in mind:

1. **An OID is an identifier, not a version number or network port.** Never replace an OID with a Java class name or CLI utility name.
2. **Values sent on the wire are encoded per the corresponding specification**, typically using BER. A control having a byte-array `controlValue` does not mean the client can write arbitrary JSON/UTF-8 strings into it.

JNDI classes like `PagedResultsControl` and `StartTlsRequest` handle protocol representation for well-known features. For an extended control without a built-in class, you need a spec-compliant BER encoder/decoder implementation or an appropriate LDAP library; merely constructing `new BasicControl(oid, true, arbitraryBytes)` **does not automatically make the payload valid**.

### 2.1. Structure of a Request Control

In LDAPv3, a control has the general structure:

```text
Control ::= SEQUENCE {
    controlType   LDAPOID,
    criticality   BOOLEAN DEFAULT FALSE,
    controlValue  OCTET STRING OPTIONAL
}
```

- **`controlType`:** OID telling the server which control the client wants to use.
- **`criticality`:** indicates whether the operation **strictly** depends on the server understanding and applying the control.
- **`controlValue`:** optional data, potentially containing element counts/state/cookies, encoded per the control's spec.

Each control has specific applicability conditions: it may apply to Search, a set of write operations, or responses. Do not attach arbitrary controls to arbitrary operations expecting the server to honor them.

### 2.2. Critical and Noncritical Are Not the Same

| `criticality` | Server Does Not Recognize/Support Control | Consequence for Application |
| --- | --- | --- |
| `true` | Typically rejects the operation with **`unavailableCriticalExtension` (LDAP result code 12)** per protocol rules | Must not process the result as if the control were applied |
| `false` | Server may ignore the unsupported control and proceed with the request | Operation may succeed **while missing the behavior the client expected** |

For instance, if a client needs genuine pagination to sync 100,000 entries, sending a **noncritical** Paged Results control and assuming the server will paginate is dangerous. An unsupported server can ignore the control and run a normal Search, hitting size limits or tricking the client into treating a single page as the full dataset.

**Criticality expresses mandatory enforcement of the control, not request priority.** Setting `critical=true` does not make the operation "high priority", grant new permissions, or force a server to implement an unsupported feature.

## 3. Common Controls When Accessing LDAP

| Control | OID | Role | Notes |
| --- | --- | --- | --- |
| **Simple Paged Results** (RFC 2696) | `1.2.840.113556.1.4.319` | Splits Search results across pages using a cookie | Must read all pages; do not assume a consistent snapshot |
| **Server-Side Sorting — request** (RFC 2891) | `1.2.840.113556.1.4.473` | Requests the server to sort Search results by attribute | Requires matching rule, permissions, and server support |
| **Server-Side Sorting — response** (RFC 2891) | `1.2.840.113556.1.4.474` | Reports sort execution status | Search success does not prove sorting succeeded |
| **Assertion Control** (RFC 4528) | `1.3.6.1.1.12` | Requires a condition to hold on the server before the operation | Useful to prevent updates based on stale data |
| **Pre-Read Control** (RFC 4527) | `1.3.6.1.1.13.1` | Requests selected attributes **before** the modification | Not a multi-entry transaction |
| **Post-Read Control** (RFC 4527) | `1.3.6.1.1.13.2` | Requests selected attributes **after** the modification | Still subject to ACLs/read permissions |
| **ManageDsaIT** (RFC 3296) | `2.16.840.1.113730.3.4.2` | Treats referral entries as regular entries in supported scenarios | Does not automatically follow referrals |
| **LDAP Content Synchronization** (RFC 4533) | `1.3.6.1.4.1.4203.1.9.1.1` | Supports server-driven change synchronization | Not equivalent to Paged Results and has specific server requirements |

This table lists representative controls and **does not claim every LDAP server supports them**. Product-specific extensions (such as Active Directory DirSync) have different OIDs/semantics; never confuse them with standard controls without checking vendor documentation.

### 3.1. Controls Do Not Replace DNs, Filters, or Schemas

Paged Results returns Search output in pages, yet **does not alter** the base DN, `SearchScope`, or filter. A Sorting control does not create indexes automatically. Assertion Control does not grant Modify permissions to a Bind account. Everything remains governed by the schema (`objectClass`, attribute types), ACLs, TLS, and directory resource limits.

For example, `(uidNumber>=10000)` still depends on an **ORDERING matching rule** in the schema, even if the server also accepts a Sorting Control on `uidNumber`. Conversely, a Search with successful sorting does not prove results were paginated or read to completion.

## 4. Checking Which Controls or Extended Operations a Server Supports

The Root DSE (empty DN `""`, Search scope `base`) typically advertises OID lists via:

- **`supportedControl`:** controls the server advertises support for.
- **`supportedExtension`:** extended operations the server advertises support for.
- **`supportedFeatures`:** certain other LDAP features.
- **`supportedLDAPVersion`:** LDAP versions advertised by the server.
- **`namingContexts`:** naming contexts served; does not imply the entire topology resides on this node.

Example:

```bash
ldapsearch -x -H ldaps://directory.example.org:636 \
  -b "" -s base "(objectClass=*)" \
  supportedControl supportedExtension supportedFeatures namingContexts
```

If the server allows reading Root DSE, output might include:

```ldif
dn:
supportedControl: 1.2.840.113556.1.4.319
supportedExtension: 1.3.6.1.4.1.1466.20037
supportedExtension: 1.3.6.1.4.1.4203.1.11.3
namingContexts: dc=example,dc=org
```

This is **illustrative data**, not a default list for any specific LDAP product. A server may advertise a capability yet restrict its use via ACLs, state, version, or configuration. An account with limited permissions may not be able to read all Root DSE information.

**Checking OIDs is only the first step.** You must still test end-to-end with the right account, endpoint, TLS, base, and data to verify the operation succeeds with the expected semantics. Nor should "OID not listed" be used by itself as grounds to automatically downgrade a required security feature.

## 5. Paged Results Control: The Most Important Practical Example

Suppose `ou=people,dc=example,dc=org` contains 50,000 employees. A single Search fetching all entries at once may hit server size/time limits or consume excessive RAM. **Simple Paged Results Control** (RFC 2696) allows the client to request a bounded number of entries per page.

### 5.1. Cookie Lifecycle

```mermaid
sequenceDiagram
    autonumber
    participant C as LDAP client
    participant S as LDAP server
    C->>S: Search + Paged Results(size=200, cookie=empty)
    S-->>C: Page 1 + response cookie A
    C->>S: Search + Paged Results(size=200, cookie=A)
    S-->>C: Page 2 + response cookie B
    C->>S: Search + Paged Results(size=200, cookie=B)
    S-->>C: Last page + empty cookie
    Note over C: Paging loop is complete only after an empty cookie and no errors
```

Processing flow:

1. Send Search with a page size and an initially **empty** cookie.
2. Iterate through **the entire current page**, process entries, and read the response control.
3. Extract the **server-returned cookie**; send the next request with the **same** base, scope, filter, and related control semantics.
4. Repeat until the server returns an **empty cookie** and all operations succeed without error.
5. If any page errors, times out, or lacks the mandatory response control, **do not** report results as complete.

**The cookie is an opaque value:** never parse it, modify it, infer page numbers from it, or treat it as a protected token to send to arbitrary HTTP clients. Depending on the server, it may embed session state, expire, or be tied to a specific server/query.

### 5.2. Paged Results vs. Size Limit and `SearchControls`

| Concept | Effect | Must Not Be Inferred |
| --- | --- | --- |
| `pageSize=200` | Requests pages of roughly 200 entries | Exactly 200 entries on every page |
| `PagedResultsResponseControl.getResultSize()` | May provide an estimated total result count | Always an exact, stable total count |
| `SearchControls.countLimit` | Limits entries received in a Search via JNDI/server mechanisms | Acts as a cookie or pagination mechanism |
| Server size limit | Administrative cap on Search results | Paged Results can always bypass all limits |
| Empty cookie at loop end | Signals the server finished the paging cycle | Provides a transactional snapshot of the LDAP tree under continuous writes |

**Paged Results does not guarantee a consistent snapshot.** Entries may be added, modified, deleted, or moved between pages, causing duplicates or omissions depending on server behavior. If exact synchronization is required, build a checkpointing, reconciliation, and stable-identifier strategy, and consider dedicated change-synchronization mechanisms.

## 6. JNDI Example: Paginated Search Using `LdapContext`

The following example assumes the caller already holds an `LdapContext` **bound over verified TLS** to the proper directory. **`LdapContext` must not be shared concurrently across threads**, because request controls and Search/connection state are attached to the context.

```java
import java.io.IOException;
import java.util.ArrayList;
import java.util.List;

import javax.naming.NamingEnumeration;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.SearchControls;
import javax.naming.directory.SearchResult;
import javax.naming.ldap.Control;
import javax.naming.ldap.LdapContext;
import javax.naming.ldap.PagedResultsControl;
import javax.naming.ldap.PagedResultsResponseControl;

public final class PagedPersonReader {
    public List<String> readAllUids(LdapContext ctx)
            throws NamingException, IOException {

        final int pageSize = 200;
        byte[] cookie = null;
        List<String> uids = new ArrayList<>();

        SearchControls searchControls = new SearchControls();
        searchControls.setSearchScope(SearchControls.SUBTREE_SCOPE);
        searchControls.setCountLimit(0); // Do not truncate individual pages on the client
        searchControls.setReturningAttributes(new String[]{"uid"});

        try {
            do {
                ctx.setRequestControls(new Control[]{
                    new PagedResultsControl(
                        pageSize, cookie, Control.CRITICAL)
                });

                NamingEnumeration<SearchResult> entries = ctx.search(
                    "ou=people,dc=example,dc=org",
                    "(objectClass=inetOrgPerson)",
                    searchControls);

                try {
                    while (entries.hasMore()) {
                        Attribute uid = entries.next()
                            .getAttributes().get("uid");
                        if (uid != null && uid.size() > 0) {
                            uids.add(String.valueOf(uid.get()));
                        }
                    }
                } finally {
                    entries.close();
                }

                PagedResultsResponseControl pageResponse = null;
                Control[] responseControls = ctx.getResponseControls();
                if (responseControls != null) {
                    for (Control control : responseControls) {
                        if (control instanceof PagedResultsResponseControl) {
                            pageResponse =
                                (PagedResultsResponseControl) control;
                            break;
                        }
                    }
                }

                if (pageResponse == null) {
                    throw new NamingException(
                        "Paged Results response control is missing");
                }

                cookie = pageResponse.getCookie();
            } while (cookie != null && cookie.length > 0);

            return uids;
        } finally {
            // Clear controls after use; the context is managed by the caller.
            ctx.setRequestControls(null);
        }
    }
}
```

Requirements for this code to be reliable:

- **Trusted inputs:** Search base and filter are fixed; if filtering by user-supplied `uid`, use JNDI filter-argument overloads or a filter builder to avoid injection.
- **Critical control:** because the algorithm relies on paging, request `Control.CRITICAL` so it never silently degrades to an ordinary Search.
- **Drain each page completely:** read the cookie only after consuming results, because final Search completion and response controls may arrive after entries.
- **Do not mark complete on page error:** exceptions while iterating `NamingEnumeration` must propagate to the caller; any collected `uids` are **partial data**, not complete.
- **Context state:** never mutate request controls on a context concurrently used by another thread. With pooled/wrapped contexts, strictly follow the implementation's borrow/return lifecycle.
- **Final page:** an empty or null cookie signals completion per API; completely missing the Paged Results response control during a required cycle is an error condition to handle, not to be assumed as the final page.
- **Business data:** only `uid` is read here for simplicity; real synchronization must verify required attributes, stable identifiers, multi-domain/referral results, and mid-scan mutations.

This is a **low-level JNDI** example. In Spring LDAP, prefer built-in processor APIs when supported by your library version and `LdapTemplate` paths, instead of managing raw `LdapContext` in every service.

## 7. How Do Spring LDAP and Spring Data LDAP Use Controls?

### 7.1. Different Roles of Repositories vs. `LdapTemplate`

| Component | Role |
| --- | --- |
| `LdapRepository<PersonEntry>` | Find/save/delete entries via Java models and derived queries |
| `LdapTemplate` | Execute explicit LDAP Search/Modify/Lookup, manage contexts and mapping |
| Spring LDAP `DirContextProcessor` | Hook to process the context **before/after** an operation on supported overloads |
| `PagedResultsDirContextProcessor` | Assists using Paged Results with `LdapTemplate` in Spring LDAP versions with that API |
| `SortControlDirContextProcessor` | Assists requesting LDAP-layer sorting when supported by library/server |
| JNDI `LdapContext` | Low-level API for request/response controls and extended operations |

There is no rule that **Spring Data LDAP's `findAll()` automatically paginates at the LDAP server level** merely because its method name resembles database APIs. Spring Data LDAP repositories have their own capabilities and limits; always verify your version, queries, and actual control support.

A service querying a few entries via `findByUid` usually does not need Paged Results. Conversely, a job exporting the **entire** directory must explicitly design a paging loop, data limits, error handling, and completeness checks rather than blindly calling `repository.findAll()` and holding every entry in RAM.

### 7.2. `PagedResultsDirContextProcessor`

Spring LDAP provides a **`DirContextProcessor`** mechanism with `LdapTemplate`. Conceptual example:

```java
import org.springframework.ldap.control.PagedResultsDirContextProcessor;

// Request/response control processor for a paging cycle.
PagedResultsDirContextProcessor processor =
    new PagedResultsDirContextProcessor(200);

// In a real implementation: use an LdapTemplate.search overload supporting
// DirContextProcessor matching your Spring LDAP version.
// After each page, check cookie/hasMore per the API version,
// looping until finished without errors.
```

**This is a processor setup illustration, not a complete paging loop.** Exact `LdapTemplate.search(...)` overload signatures and cookie/`hasMore` APIs must be checked against your actual dependency version. An application using `PagedResultsDirContextProcessor` that calls Search **only once** still fetches **only one page**; you cannot conclude all data was exported. For a runnable JNDI-level example, see Section 6.

### 7.3. Entry Mapping Does Not Replace Controls

A Spring Data LDAP entity:

```java
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;
import org.springframework.ldap.odm.annotations.Attribute;

@Entry(
    base = "ou=people",
    objectClasses = {"top", "person", "organizationalPerson", "inetOrgPerson"}
)
public class PersonEntry {
    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String name;

    public PersonEntry() {}
    public Name getDn() { return dn; }
    public String getUid() { return uid; }
    public String getName() { return name; }
}
```

`@Entry` describes base/`objectClass`, `@Id` maps the DN, and `@Attribute` maps data fields. **No annotation automatically enables StartTLS, Paged Results, Assertion Control, or Server-Side Sorting.** Those belong to connection/operation configuration and must be handled in the Spring LDAP adapter or appropriate LDAP client.

## 8. Server-Side Sorting: Requesting Ordered Results

**Server-Side Sorting Control** (RFC 2891) lets the client ask the server to order returned entries by one or more attributes. It differs from:

```text
(uidNumber>=10000)
```

because the filter above only **selects entries**; it does not sort them.

JNDI provides the `SortControl` class:

```java
import javax.naming.ldap.Control;
import javax.naming.ldap.SortControl;

Control sort = new SortControl(
    new String[]{"cn"},
    Control.CRITICAL
);

// Attach sort along with any needed request controls on LdapContext
// before calling Search, then inspect the server's sort response control.
```

When a sort control is **critical**, inspect both request success and the **Sort Response Control**. Do not rely solely on LDAP Search returning code 0 to assume every sorting requirement was applied; the sort response control can report its own status. With a noncritical control, the server may ignore the feature.

### 8.1. Conditions for Reliable Sorting

- The sort attribute must be supported by the server and have an appropriate **ORDERING matching rule**; do not assume `cn`, `mail`, or custom attributes always sort as the application expects.
- Servers may impose result size, memory, index, and access-permission restrictions on sorting.
- When combining **sort + paging**, verify the server supports **both controls simultaneously**, process both response controls, and account for stability if entries change while paging.
- If multiple entries share the same sort key, relative order among ties may be unstable; consistent paging requires an appropriate tie-breaker/identifier and testing against server behavior.
- Sorting **on the client after fetching only one page** does not produce a global ordering over all Search results.

## 9. Assertion Control and Pre/Post-Read: Safe Writes

One risk when using `LdapRepository.save()` or `LdapTemplate.modifyAttributes(...)` is **reading first and writing later** while another client modifies the entry in between.

```text
T1: Service A reads mail=lan@example.org
T2: Service B changes mail=lan.new@example.org
T3: Service A writes mail=lan.hr@example.org based on stale data
```

Not every directory supports SQL-style transactions/locking. **Assertion Control** (RFC 4528) lets you require an LDAP condition to hold at the exact time the server executes a supported operation—for example, Modify only if an attribute still holds the expected value.

### 9.1. Semantics of Assertion Control

Suppose the application read `mail=lan@example.org` and wants to update only if the email has not changed:

```text
LDAP Modify DN: uid=lan,ou=people,dc=example,dc=org
Assertion filter: (mail=lan@example.org)
Operation: REPLACE mail: lan.hr@example.org
```

If the assertion condition is false, the server may return **`assertionFailed` (LDAP result code 122)** per RFC 4528. This differs from `noSuchObject` (32), `insufficientAccessRights` (50), `objectClassViolation` (65), or transport timeouts.

**Assertion Control does not guarantee "system-wide ACID transactions"**: it guards a single LDAP operation within server capabilities. It does not lock SQL rows, update group entries elsewhere, or give every repository API optimistic locking.

### 9.2. Pre-Read and Post-Read

**Pre-Read Control** can ask the server to return selected attributes **before a write operation**; **Post-Read Control** can return selected attributes **after a write operation**. Usage must match the operation type, server support, and ACLs.

Business example:

```text
Modify Lan's mail
  + Pre-Read: mail
  + Post-Read: mail

Expected output if server accepts controls:
  Before: mail=lan@example.org
  After:  mail=lan.new@example.org
```

This is a useful aid for auditing and reconciliation on **one operation**, not proof that related database/cache changes are consistent. Moreover, having **write** permission does not imply **read** permission for every attribute; the server still enforces ACLs on data returned via controls.

### 9.3. Never Assume `BasicControl` Encodes an Assertion Filter

Assertion Control has a `controlValue` encoding an **LDAP filter in BER**. Passing a raw string `"(mail=...)"` via `String.getBytes()` into `BasicControl` does not produce a valid assertion control. When needed, use a library/mechanism implementing proper RFC 4528 encoding and write integration tests against the target server.

## 10. How Do Extended Operations Work?

LDAPv3 defines a protocol operation named `ExtendedRequest`. The request has:

```text
ExtendedRequest ::= SEQUENCE {
    requestName   LDAPOID,
    requestValue  OCTET STRING OPTIONAL
}
```

The `ExtendedResponse` includes **`LDAPResult`** (with result code and related fields), and may also contain `responseName` and `responseValue`. The meaning of `requestValue`/`responseValue` is defined by each specific extended operation; never interpret every response as arbitrary UTF-8 text.

In JNDI:

```java
import javax.naming.ldap.ExtendedRequest;
import javax.naming.ldap.ExtendedResponse;
import javax.naming.ldap.LdapContext;

// Invoke a concrete ExtendedRequest implementing proper OID/BER encoding:
// ExtendedResponse response = ctx.extendedOperation(request);
```

`LdapContext.extendedOperation(...)` is a low-level API; `ExtendedRequest` and `ExtendedResponse` are interfaces, so you cannot simply send an arbitrary OID without providing spec-compliant encode/decode implementations.

### 10.1. Representative Extended Operations

| Extended Operation | OID | Purpose | Notes |
| --- | --- | --- | --- |
| **StartTLS** (RFC 4511) | `1.3.6.1.4.1.1466.20037` | Requests upgrading an existing LDAP connection to TLS | Must complete TLS and verify certificates **before simple Bind** |
| **Password Modify** (RFC 3062) | `1.3.6.1.4.1.4203.1.11.1` | Requests changing/setting a password via server-supported mechanism | Depends on ACLs, password policy, TLS, and implementation |
| **Who Am I?** (RFC 4532) | `1.3.6.1.4.1.4203.1.11.3` | Queries the connection's current authorization identity | Does not prove Modify or Admin permissions |
| **Cancel** (RFC 3909) | `1.3.6.1.1.8` | Requests canceling an in-progress operation | Does not guarantee every operation can be canceled or rolled back |

Not every server supports all of these. **Abandon** is a built-in LDAP request type in the core protocol and is not identical to Extended Cancel. Similarly, Password Modify Extended Operation is not always equivalent to directly editing `userPassword` via LDAP Modify; some directories enforce dedicated password-change APIs/policies.

## 11. StartTLS: Security-Critical Extended Operation

StartTLS typically operates over an `ldap://...:389` connection in this sequence:

1. Establish the initial LDAP connection.
2. Send a **StartTLS ExtendedRequest** while the connection is in an allowed state.
3. Server accepts the StartTLS request.
4. Both sides perform the **TLS handshake over that same connection**, verifying CA/certificate/hostname.
5. **Only after TLS succeeds**, perform simple Bind with DN and password if needed.
6. Run LDAP Search/Modify over the protected connection, closing it cleanly in lifecycle.

```mermaid
sequenceDiagram
    autonumber
    participant C as Java LDAP client
    participant S as LDAP server
    C->>S: TCP to ldap://server:389, password not yet sent
    C->>S: ExtendedRequest StartTLS
    S-->>C: ExtendedResponse success (0)
    C->>S: TLS handshake + CA/hostname verification
    S-->>C: TLS established
    C->>S: Bind with credentials over TLS
    S-->>C: BindResponse
    C->>S: Search/Modify over TLS
```

**StartTLS and LDAPS differ in how TLS is established**: LDAPS (`ldaps://...:636` in typical setups) begins the TLS handshake immediately on connection; StartTLS upgrades an existing LDAP connection via an extended operation. Both require certificate verification. Using an `ldap://` endpoint does **not** automatically mean StartTLS is enabled.

### 11.1. Structural JNDI StartTLS Example

JNDI provides `StartTlsRequest` and `StartTlsResponse`:

```java
import java.util.Hashtable;
import javax.naming.Context;
import javax.naming.ldap.InitialLdapContext;
import javax.naming.ldap.LdapContext;
import javax.naming.ldap.StartTlsRequest;
import javax.naming.ldap.StartTlsResponse;

public final class StartTlsExample {
    public void connectWithStartTls(String bindDn, String password)
            throws Exception {
        Hashtable<String, Object> env = new Hashtable<>();
        env.put(Context.INITIAL_CONTEXT_FACTORY,
                "com.sun.jndi.ldap.LdapCtxFactory");
        env.put(Context.PROVIDER_URL,
                "ldap://directory.example.org:389");
        env.put(Context.SECURITY_AUTHENTICATION, "none");

        LdapContext ctx = new InitialLdapContext(env, null);
        StartTlsResponse tls = null;
        try {
            tls = (StartTlsResponse)
                ctx.extendedOperation(new StartTlsRequest());

            // Must configure truststore and validate hostname/certificate
            // properly before accepting TLS success.
            tls.negotiate();

            // Perform simple Bind only after TLS is successfully established.
            ctx.addToEnvironment(Context.SECURITY_PRINCIPAL, bindDn);
            ctx.addToEnvironment(Context.SECURITY_CREDENTIALS, password);
            ctx.addToEnvironment(Context.SECURITY_AUTHENTICATION, "simple");
            ctx.reconnect(null);

            // Now execute LDAP Search/Modify requiring Bind permissions.
        } finally {
            try {
                if (tls != null) {
                    tls.close();
                }
            } finally {
                ctx.close();
            }
        }
    }
}
```

This illustrates **StartTLS/JNDI lifecycle structure**, not a complete production TLS/secrets configuration. Ensure the JVM trusts the proper CA, validates each endpoint's hostname, never logs passwords, and **never falls back to unencrypted simple Bind** if StartTLS fails.

When using Spring LDAP, use the **ContextSource/StartTLS strategy** supported by your library version to manage lifecycles; do not let controllers manually invoke StartTLS on a connection in an unknown state. **Never carelessly enable JNDI pooling on StartTLS connections**, because TLS state, Bind state, and context lifecycles must be preserved accurately.

## 12. Who Am I? and Password Modify

### 12.1. Who Am I? — Identifying the Current Identity

After Binding, the **Who Am I? Extended Operation** can return the authorization identity currently assigned by the server to the connection. Command-line tool:

```bash
ldapwhoami -x -H ldaps://directory.example.org:636 \
  -D "uid=directory-reader,ou=services,dc=example,dc=org" -W
```

The response may take forms such as `dn:...`, `u:...`, or empty depending on the identity/Bind mechanism. It is a diagnostic tool for **Bind identity**, very useful when an application configures multiple `ContextSource` beans for repositories, sync jobs, and user authentication.

**Never infer permissions from Who Am I?** The server recognizing the connection as `directory-reader` does not mean this account can Modify `mail`, rename RDNs, or delete entries. Always check ACLs per operation and specific DN/attributes.

### 12.2. Password Modify — Policy-Compliant Password Changes

**Password Modify Extended Operation** (RFC 3062) may allow password change requests through a standard interface. Exact behavior depends on the server, permissions, password policy, authentication method, and TLS requirements. Some directories have proprietary mechanisms to reset passwords or manage account status; never assume `Password Modify` is universally supported.

Example with OpenLDAP CLI in an authorized test environment:

```bash
ldappasswd -x -H ldaps://directory.example.org:636 \
  -D "uid=lan,ou=people,dc=example,dc=org" -W \
  -S "uid=lan,ou=people,dc=example,dc=org"
```

`-W` prompts for the Bind password, while `-S` prompts for the new password per the tool's mechanism; avoid passing `-s` with password values on the command line because they can leak via shell history/process arguments. This command **actually changes credentials** if accepted by the server: run it only against test accounts with approved permissions.

Applications should **not** read `userPassword` and perform string comparison to replace LDAP Bind authentication. Nor should calling `LdapRepository.save(person)` to update a field be treated as equivalent to a controlled Password Modify Extended Operation. Password policies may involve lockout, history, password quality, and directory restrictions.

## 13. Extended Operations and Spring Security LDAP

Spring Security LDAP can use LDAP Bind to authenticate users; Spring Data LDAP/Spring LDAP handles directory data access. Distinguish clearly:

- **StartTLS** protects the connection before sending credentials and sensitive data.
- **Bind** is an identity-authentication operation, **not** an extended operation.
- **Who Am I?** reports the identity currently recognized by the server; it does **not** create a Spring Security `Authentication` for HTTP requests.
- **Password Modify** is a credential-change request, **not** authorization at the HTTP API layer.
- **Paged Results/Sort** govern Search results, **not** password authentication or ACL bypass.

An application may use a **service account** to locate employee entries, while binding with the **user's** credentials to verify login. Connections/contexts must preserve proper identities, permissions, and TLS policies; never casually reuse a connection bound as identity A for operations expected to run under identity B.

## 14. Controls/Extended Operations in Application Architecture

Real applications should keep protocol details inside an **adapter**, rather than letting controllers manage BER cookies, response controls, or TLS lifecycles.

```mermaid
flowchart LR
    H["HTTP / Scheduler"] --> S["Application service"]
    S --> P["DirectoryPort"]
    P --> A["LDAP Adapter"]
    A --> R["Spring Data LDAP repository\nsimple entity CRUD/queries"]
    A --> T["LdapTemplate + DirContextProcessor\ncontrol-based queries"]
    A --> J["JNDI LdapContext\nextended ops or specialized controls"]
    R --> D[("LDAP Directory")]
    T --> D
    J --> D
```

Suggested service-layer contracts:

| Use Case | Adapter Should Expose | What to Guarantee |
| --- | --- | --- |
| Look up employee by UID | `findByUid(uid)` | Safe filter, proper base/scope/ACL |
| Export all employees | `streamAllPeople(...)` or paging job | Consume all cookies, checkpoint, report partial/unknown on failure |
| Retrieve sorted list | `searchSorted(criteria)` | Server supports sort, inspect response control, verify order |
| Conditional email update | `updateMailIfUnchanged(...)` | Assertion Control or verified concurrency control mechanism |
| Verify Bind identity | `whoAmI()` in admin/diagnostic tooling | Never infer write rights from identity |
| Change password | `changePassword(...)` via approved IAM service | TLS, permissions, password policy, audit |

**Completeness is part of the API contract.** When a Search page hits a limit, encounters an unhandled referral, or receives a server error, never return a `List` as if all records were read so a downstream job deletes absent accounts. For large read models, you can use application-level states like `COMPLETE`/`PARTIAL`/`UNKNOWN`; do not confuse them with a built-in LDAP control.

## 15. Security When Using Controls and Extended Operations

### 15.1. Never Trust an OID or Response Value Merely Because It Arrived

A valid OID does not make a request safe if the endpoint is spoofed, TLS is unverified, or the caller lacks authorization. Always:

1. **Verify TLS and hostnames**; never disable certificate verification just to make StartTLS succeed.
2. **Restrict endpoints and referrals**; never blindly follow arbitrary referral URLs with service credentials.
3. **Scope permissions per operation:** Search, Modify, Modify DN, and Password Modify have distinct requirements; use least-privilege service accounts.
4. **Bound resources:** page size, page count, total entries, deadlines, concurrency, and timeouts.
5. **Prevent data leaks:** raw control values, cookies, DNs, passwords, and diagnostic messages can be sensitive.
6. **Verify server support:** Root DSE, per-control responses, and tests with real accounts; never silently fall back when a critical feature is missing.
7. **Never write ad-hoc BER decoders** for unknown controls; use vetted libraries or official specifications.

### 15.2. Common Pitfalls When Combining Multiple Controls

A Search can carry multiple controls, such as Paged Results and Sorting. Yet **the server might not support that combination**, even when each OID is advertised individually. Make sure to:

- Set criticality according to business requirements per control.
- Determine meaningful application order and compatibility per spec/server.
- Read response controls of **the exact operation**, never reusing results from a prior request.
- Keep the exact same sort/filter criteria and cookie across every page.
- Bound retries to avoid reusing expired cookies or stale server state.

Never attach a control to a pooled `LdapContext` and forget to clear it: the next operation might inadvertently carry stale paging/sorting directives.

## 16. Errors and Result Codes to Distinguish

| Signal | Typical Meaning | Handling |
| --- | --- | --- |
| `0 success` on Search | Search executed successfully | Does not prove all pages were fetched or sort control succeeded |
| `12 unavailableCriticalExtension` | Server cannot fulfill a critical control | Do not silently downgrade; verify OID/combination support |
| `122 assertionFailed` | Assertion Control evaluated false | Re-read entry, report update conflict, do not overwrite blindly |
| `3 timeLimitExceeded` | Search exceeded server time limit | Do not treat results as complete |
| `4 sizeLimitExceeded` | Exceeded entry count limit | Narrow query, paginate if appropriate; do not swallow error |
| `10 referral` or continuation reference | Data may reside elsewhere | Handle referrals safely and track completeness status |
| `49 invalidCredentials` | Bind failed | Do not continuously retry the same credentials |
| `50 insufficientAccessRights` | Missing LDAP permission for operation | Inspect Bind account, ACLs, DN/attributes |
| `53 unwillingToPerform` | Server refuses due to condition/policy | Inspect server policy/audit; do not blame network indiscriminately |
| `51 busy`, `52 unavailable` | Server busy/unavailable | Bounded retries with backoff/jitter; avoid retry storms |
| TLS handshake/certificate failure | Secure transport could not be established | Do not send passwords or downgrade; check truststore/hostname |
| Socket timeout after write operation | May not receive LDAP result code | Reconcile entry state before retrying; do not assume unapplied |

**Do not automatically map every misbehaving control to code 12.** Code 12 applies when the server returns that specific response. For an ignored noncritical control, Search may return 0; the application must still verify that the control took effect as required.

### 16.1. Telemetry Distinguishing Operations and Response Controls

Consider recording:

```json
{
  "operation": "search",
  "resource_kind": "person",
  "endpoint_id": "ldap-primary",
  "controls_requested": ["paged_results"],
  "outcome": "success",
  "pages_completed": 5,
  "completeness": "complete",
  "duration_ms": 183
}
```

This is an **application-defined event**; JNDI does not emit all of these fields automatically. `completeness=complete` is valid only after reading all required pages without errors/unhandled referrals and meeting the agreed scope. Never put raw cookies, credentials, personal DNs, filters containing user data, or sensitive `requestValue` payloads into metric labels or centralized logs.

## 17. Testing Controls and Extended Operations

Unit tests can verify request-control builders, safe filters, and cookie loop logic; **integration tests** require a real server or test directory supporting the relevant OIDs.

| Test Case | Data/Condition | What to Verify |
| --- | --- | --- |
| Root DSE | Server advertises `supportedControl`/`Extension` | Record the OID list readable by the account |
| Multi-page Paged Results | Seed more entries than `pageSize` | Read all pages with no duplicates/omissions on static data |
| Final page | Entry count not divisible by `pageSize` | Empty cookie returned, loop terminates cleanly |
| Unsupported Paged Results | Test server rejects OID or lacks support | Critical request fails appropriately; do not treat normal Search as sufficient |
| Noncritical control | Server ignores unsupported feature | Application does not assume the control was applied |
| Mid-paging failure | Stop server/timeout after page 2 | Report PARTIAL or error; do not advance checkpoint or delete accounts |
| Expired cookie/changed query | Reuse old cookie with altered base/filter | Handle error; do not "decode" cookie or continue inconsistently |
| Search + Sort | Server supports simultaneous sort/paging | Check sort response control, order, and all pages |
| Sort without ORDERING | Use attribute lacking suitable matching rule | Report error/failure properly; do not rely on implicit order |
| Assertion passes | Entry unchanged since read | Modify executes; verify final state |
| Assertion fails | Another client modifies entry before Modify | Assertion failed; no unintended overwrite |
| StartTLS succeeds | Valid CA/hostname, endpoint supports it | TLS established **before** simple Bind |
| StartTLS fails | Untrusted certificate/unsupported endpoint | Abort connection; never fall back to plaintext password Bind |
| Who Am I? | Bind test service account | Matching authorization identity; do not infer Modify rights |
| Password Modify | Authorized test account, valid TLS | Password changed per policy; audited, no secrets logged |
| Unauthorized LDAP account | Bind read-only then attempt Modify | Server rejects; controls do not bypass ACLs |
| Multi-naming-context referral | Search encounters reference to another server | Do not silently treat partial data as complete |
| Reused JNDI context | Two distinct query types run sequentially | Previous request controls do not leak into the next query |

### 17.1. Cross-Checking with `ldapsearch`

With OpenLDAP clients, Root DSE can be inspected via `ldapsearch` as shown in Section 4. Some `ldapsearch` builds support Paged Results via `-E pr=...`, for example:

```bash
ldapsearch -x -H ldaps://directory.example.org:636 \
  -D "uid=directory-reader,ou=services,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s sub \
  -E pr=200/noprompt \
  "(objectClass=inetOrgPerson)" uid cn
```

Exact flag names and behavior depend on your `ldapsearch` build; check `ldapsearch -E help`/tool docs. This command **does not prove** the Spring application handles cookies properly, since the CLI client and JNDI manage control lifecycles differently.

For StartTLS, OpenLDAP CLI commonly uses `-ZZ` to enforce mandatory StartTLS; use `ldap://` only when TLS upgrade and verification are enforced:

```bash
ldapwhoami -x -H ldap://directory.example.org:389 \
  -ZZ -D "uid=directory-reader,ou=services,dc=example,dc=org" -W
```

Never use patterns like "try StartTLS, and if it fails, Bind anyway" in production scripts. When connection protection is required, TLS failure must fail the request.

## 18. Self-Check Questions

1. **How do a control and an extended operation differ?** A control augments the behavior of an LDAP operation; an extended operation is a standalone request identified by a `requestName` OID.
2. **Does `criticality=true` give an LDAP request higher processing priority?** No. It states that the client requires the control to be supported/applied for the operation to be valid.
3. **When does LDAP code 12 appear?** When the server cannot fulfill a critical control and returns `unavailableCriticalExtension` per protocol rules.
4. **What is the Paged Results OID?** `1.2.840.113556.1.4.319`; it concerns Search pagination, not StartTLS.
5. **Why can't you fetch one page and claim you have everything?** The server may return a cookie for the next page; you must iterate until an empty cookie arrives with no errors.
6. **Does Paged Results guarantee a transactional snapshot while data changes?** No. A reconciliation strategy, checkpointing, or another sync mechanism is needed if business logic requires it.
7. **Does Search filter `(uidNumber>=10000)` sort results?** No. Server-side sorting requires the appropriate control and checking the sort response.
8. **What problem does Assertion Control help solve?** Reduces the risk of overwriting based on stale data by evaluating a condition at server execution time.
9. **Is StartTLS a control or an extended operation?** An extended operation, OID `1.3.6.1.4.1.1466.20037`.
10. **When may a simple Bind password be sent with StartTLS?** Only after StartTLS succeeds, the TLS handshake completes, and the certificate/hostname are verified.
11. **Does Who Am I? prove a user can edit groups?** No. It reports the authorization identity, while Modify permissions are governed by LDAP ACLs.
12. **Is Password Modify Extended Operation the same as writing `userPassword` through a repository?** No. Server policies and APIs may differ; use the mechanism supported and approved by the directory.
13. **Why shouldn't you write a filter string straight into `BasicControl` as an assertion control?** Because `controlValue` must follow BER/spec encoding, not arbitrary plain text.
14. **How do you know if a server supports an OID?** Inspect `supportedControl`/`supportedExtension` on Root DSE when permitted, then run integration tests against the actual endpoint and account.

**Remember:** In LDAPv3, **controls** extend the behavior of operations like Search and Modify, whereas **extended operations** are dedicated requests such as StartTLS, Who Am I, and Password Modify. When implementing SPRING_DATA_LDAP, understand OIDs, criticality, response controls, cookies, and per-operation permissions; never mistake a single page for the full result, never confuse sorting with filtering, and never downgrade TLS or ignore mandatory control errors. Use `LdapTemplate`/JNDI inside a clean adapter, combining schema, ACLs, safe filters, and real-directory testing before relying on extended features in production workflows.
