# Root DSE and LDAP server capability information

When a **Spring Data LDAP** application connects to a directory, knowing a user's DN or the `inetOrgPerson` schema is not enough to determine every operation you can perform. The directory may support LDAP paging, a request control for conditional writes, the StartTLS operation, or different SASL authentication mechanisms. The information for **discovering server-advertised capabilities** resides on a special object called the **Root DSE** (*Root Directory-Specific Entry*).

The Root DSE is not a "root user", nor is it the top-level OU of an organization. It is an **information query point for the LDAP server itself**, carrying an empty DN and operational attributes describing the naming contexts, protocol versions, controls, and extensions recognized by the server. This lesson walks through reading the Root DSE with `ldapsearch` and Spring LDAP's `LdapTemplate`, interpreting the output, and using it as a capability-check step before designing repositories, filters, CRUD operations, and integration tests.

## 1. Learning objectives

After this lesson, you will be able to:

- Explain what the Root DSE is, why its DN is an empty string, and why it **does not belong to the business data** of the directory.
- Distinguish **Root DSE**, **naming context/suffix**, **the root entry of a data tree**, and **subschema entry**.
- Query the Root DSE using a search with `base=""`, `scope=baseObject`, and filter `(objectClass=*)`.
- Understand the attributes `namingContexts`, `supportedControl`, `supportedExtension`, `supportedFeatures`, `supportedLDAPVersion`, `supportedSASLMechanisms`, `altServer`, and `subschemaSubentry`.
- Identify how to check paging, StartTLS, and Assertion Control capabilities by OID, while understanding the limits of what "the server advertises."
- Configure a separate `LdapContextSource` with an empty base to query the Root DSE without confusing it with Spring Data LDAP's normal base DN.
- Write integration tests and handle cases where an LDAP server omits an attribute or returns different results per session/connection.

## 2. Where does the Root DSE sit in the LDAP model?

Suppose a directory serves two data domains:

```text
                    Root DSE
                 DN = "" (empty)
                  /          \
                 /            \
   dc=example,dc=org       dc=partner,dc=org
   (naming context A)      (naming context B)
          |                       |
       ou=people               ou=users
          |                       |
      uid=alice                 uid=bob
```

The diagram helps visualize the branches, but be precise: **the Root DSE is not a normal parent entry of the naming contexts in the DIT**. Under RFC 4512, it is a DSA-specific entry at the root of the information model, **outside all naming contexts and subtrees**.

| Concept | Example DN | Function |
| --- | --- | --- |
| **Root DSE** | `""` | Describes the capabilities and metadata of the LDAP server. |
| **Naming context / suffix** | `dc=example,dc=org` | Root of a data region provided by the server. |
| **Business entry** | `uid=alice,ou=people,dc=example,dc=org` | User, group, or resource data operated on by the application. |
| **Subschema entry** | Server-advertised DN, e.g. `cn=Subschema` | Contains `objectClasses` and `attributeTypes` definitions for the relevant data region. |

In Spring Boot, `spring.ldap.base=dc=example,dc=org` is **the application's base DN**, not the Root DSE. A repository `@Entry(base="ou=people")` further scopes the corresponding Java object branch; it does not automatically query or map the Root DSE.

### 2.1. An empty DN does not mean searching the entire tree

Two requests mean very different things:

```text
base = "" ; scope = baseObject ; filter = (objectClass=*)
→ Requests Root DSE information.

base = "dc=example,dc=org" ; scope = subtree ; filter = (objectClass=inetOrgPerson)
→ Searches user entries inside a naming context.
```

In particular, **the Root DSE is not returned as an entry in a subtree search starting at the root**. To retrieve the Root DSE, query with **base object** scope rather than running `SUBTREE` and expecting it among business entries.

## 3. Common attributes of the Root DSE

RFC 4512 specifies several discovery attributes. These are **operational attributes**: they typically **do not appear in default search results unless the client requests them explicitly**.

| Attribute | What values does it hold? | What is it used for? |
| --- | --- | --- |
| `namingContexts` | One or more DNs of naming contexts advertised by the server. | Discovering served data regions. |
| `supportedLDAPVersion` | LDAP protocol versions recognized by the server, e.g. `3`. | Checking LDAPv3 support. |
| `supportedControl` | List of **OIDs** for recognized LDAP request controls. | Detecting capabilities such as paged results or assertion. |
| `supportedExtension` | OIDs of recognized LDAP extended operations. | Checking StartTLS or other extensions. |
| `supportedFeatures` | OIDs of advertised LDAP features. | Discovering protocol features per RFC/vendor. |
| `supportedSASLMechanisms` | Names of SASL mechanisms such as `GSSAPI` or `EXTERNAL` when applicable. | Choosing a compatible SASL strategy. |
| `altServer` | URIs of alternative LDAP servers, if advertised. | Reference info when the preferred server is unavailable. |
| `subschemaSubentry` | DN of the subschema entry associated with the **Root DSE**. | Initial step for exploring schema; does not necessarily mean the schema of every entry. |

**Not every attribute has to be present.** Counts and values can vary by LDAP product, server configuration, read permissions, connection state, and even the authentication state of the current session.

### 3.1. `namingContexts` is not the Root DSE

Example:

```ldif
dn:
namingContexts: dc=example,dc=org
namingContexts: dc=partner,dc=org
supportedLDAPVersion: 3
```

The `dn:` line with nothing after the colon represents the **empty DN** of the Root DSE. The two `namingContexts` lines merely advertise two suffixes; they **do not** imply the application has read access to both, do not prove the suffixes share the same schema, and do not guarantee identical data policies.

Do not blindly pick the "first naming context" as `spring.ldap.base` in your application when business requirements already define the user branch. A single server may advertise multiple naming contexts with very different purposes.

### 3.2. `supportedControl` and `supportedExtension` are not the same

A **request control** attaches extra semantics to an existing LDAP operation, such as adding a precondition to `Modify` or requesting paging on `Search`. An **extended operation** is a distinct LDAP operation type, such as StartTLS.

```text
SearchRequest + Paged Results Control   → still a Search.
ModifyRequest + Assertion Control       → still a Modify.
StartTLS ExtendedRequest                → separate extended operation.
```

Check the right attribute accordingly: paging/Assertion Control OIDs belong in `supportedControl`, whereas the StartTLS OID belongs in `supportedExtension`.

## 4. Capability OIDs useful in applications

An OID is an identifier string for a protocol feature. Clients should use constants or stable lookup tables rather than relying on server-returned list order.

| Capability | OID | Look in Root DSE |
| --- | --- | --- |
| **Simple Paged Results Control** (RFC 2696) | `1.2.840.113556.1.4.319` | `supportedControl` |
| **Assertion Control** (RFC 4528) | `1.3.6.1.1.12` | `supportedControl` |
| **Server-Side Sort Request Control** (RFC 2891) | `1.2.840.113556.1.4.473` | `supportedControl` |
| **StartTLS** (RFC 4511) | `1.3.6.1.4.1.1466.20037` | `supportedExtension` |

Root DSE of a **hypothetical** server:

```ldif
dn:
namingContexts: dc=example,dc=org
supportedLDAPVersion: 3
supportedControl: 1.2.840.113556.1.4.319
supportedControl: 1.3.6.1.1.12
supportedExtension: 1.3.6.1.4.1.1466.20037
supportedSASLMechanisms: GSSAPI
```

From this example you can infer: the server **advertises** support for Paged Results Control and Assertion Control, and recognizes StartTLS. You **cannot infer** that the user has permission to execute every operation, that the schema matches, that paging cookies will always succeed, or that a TLS handshake will succeed.

### 4.1. Why not use `supportedSASLMechanisms` to check simple bind?

`supportedSASLMechanisms` lists the **SASL mechanisms** advertised by the server; simple bind with DN/password is **not** a SASL mechanism named `SIMPLE` that appears in that list. When simple bind is needed, the application must use a TLS channel with server verification and follow the server's authentication policy. When SASL GSSAPI/EXTERNAL is needed, design the connection and authentication flow properly; seeing a name in the Root DSE **does not** mean the client already has valid credentials configured.

### 4.2. "Advertised" capability differs from "succeeds at runtime"

Separate three questions:

1. **Discovery:** Does the server advertise the OID in the Root DSE?
2. **Protocol support:** Does the client send the properly formatted BER/control/extended request?
3. **Authorization and execution:** Is the operation permitted and functional on the specific entry/scope?

For **Assertion Control**, seeing `1.3.6.1.1.12` helps detect compatibility, yet conditional write tests must still send a properly marked **critical control** and verify the conflict error when the condition fails. Never drop the control if the server lacks support and proceed with an unconditional write.

## 5. Querying the Root DSE with `ldapsearch`

Against a test/production LDAP endpoint with **LDAPS** enabled and a verified certificate, for example:

```bash
ldapsearch -LLL -x \
  -H ldaps://ldap.example.org:636 \
  -b "" -s base "(objectClass=*)" \
  namingContexts supportedLDAPVersion supportedControl \
  supportedExtension supportedFeatures supportedSASLMechanisms \
  altServer subschemaSubentry
```

Explanation:

- `-b ""`: sets the search base to the **empty DN string** (Root DSE).
- `-s base`: evaluates only the **base object**, without searching children or subtrees.
- `"(objectClass=*)"`: filter specified by RFC 4512 for querying the Root DSE.
- Trailing attribute names: asks the server to return **the exact operational attributes** you want to inspect.
- `-x`: uses simple authentication; without `-D`/`-W`, the command typically attempts an anonymous connection depending on LDAP CLI/server defaults.
- `-LLL`: displays compact LDIF output.

If the server disallows anonymous Root DSE reads, use a **read-only account with appropriate permissions** over TLS:

```bash
ldapsearch -LLL -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=svc-reader,ou=services,dc=example,dc=org" -W \
  -b "" -s base "(objectClass=*)" \
  namingContexts supportedControl supportedExtension supportedLDAPVersion
```

`-W` prompts interactively for the password. Never place passwords in URLs, committed script files, or the `-w` plaintext CLI option. In environments requiring StartTLS, **upgrade to TLS and verify the certificate before sending any password** (for instance, the OpenLDAP CLI provides `-ZZ` to enforce mandatory StartTLS).

### 5.1. Why can't `ldapsearch -b "" -s sub` replace this?

The Root DSE is a special object. Under RFC 4512, **it is not part of the result set of a subtree search starting at the root**. Always use `-s base` when reading Root DSE attributes.

### 5.2. Why might requesting only `*` show no information?

`namingContexts`, `supportedControl`, and capability fields are **operational attributes**. In LDAP, `*` normally requests user attributes; operational attributes must be **requested by name**. Some clients/servers support the `+` selector for operational attributes (RFC 3673), yet you should not assume every directory supports it and returns all metadata.

If the output shows only `dn:` or very little data, check **the requested attribute list, ACLs, and session state** before concluding the server lacks capabilities.

## 6. Root DSE and Spring Data LDAP: a common base DN pitfall

Suppose Spring Boot configures:

```yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
```

Then the standard `LdapTemplate` uses a `ContextSource` with **base `dc=example,dc=org`**. The following code **does not necessarily query the Root DSE**:

```java
// Easy to mistake: base("") here is relative to ContextSource's base.
ldapTemplate.search("", "(objectClass=*)", controls, mapper);
```

Under this configuration, `base("")` is normally resolved as **the context base itself**, namely `dc=example,dc=org`. That is a data entry, not the LDAP server's empty DN.

To read the Root DSE cleanly, create a **separate `ContextSource` with an empty base** and a dedicated `LdapTemplate` for server discovery. Normal ODM repository calls should continue using the context with the business base.

### 6.1. Configuring a dedicated Root DSE ContextSource

Example of two **separate** beans for reading server information. If the application already defines a primary `ContextSource` bean, check how Spring Boot selects the primary bean because declaring a custom `ContextSource` can affect auto-configuration; use explicit bean names/`@Qualifier` and optionally `@Primary` intentionally on the repository context.

```java
package com.example.directory;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class RootDseConfiguration {
    @Bean("rootDseContextSource")
    public LdapContextSource rootDseContextSource(
            @Value("${app.ldap.root-url}") String url,
            @Value("${app.ldap.bind-dn}") String bindDn,
            @Value("${app.ldap.bind-password}") String password) {
        LdapContextSource source = new LdapContextSource();
        source.setUrl(url);       // e.g. ldaps://ldap.example.org:636
        source.setBase("");       // Required: do not attach a business suffix.
        source.setUserDn(bindDn); // Full DN of the service account.
        source.setPassword(password);
        return source;
    }

    @Bean("rootDseLdapTemplate")
    public LdapTemplate rootDseLdapTemplate(
            @Qualifier("rootDseContextSource") LdapContextSource source) {
        return new LdapTemplate(source);
    }
}
```

Here `app.ldap.*` are **custom example properties defined by the application**, not default Spring Boot property names. Provide them via secret/config management. The LDAPS channel still requires JVM CA and hostname verification. The `rootDseLdapTemplate` bean is strictly for discovery; do not replace the existing `LdapTemplate` used for CRUD or repositories.

### 6.2. Return data class

A compact snapshot capturing the capabilities actually **advertised**:

```java
package com.example.directory;

import java.util.Set;

public record RootDseSnapshot(
        Set<String> namingContexts,
        Set<String> supportedControls,
        Set<String> supportedExtensions,
        Set<String> supportedLdapVersions,
        Set<String> supportedSaslMechanisms,
        String subschemaDn
) {
    public boolean announcesPagedResults() {
        return supportedControls.contains("1.2.840.113556.1.4.319");
    }

    public boolean announcesAssertionControl() {
        return supportedControls.contains("1.3.6.1.1.12");
    }

    public boolean announcesStartTls() {
        return supportedExtensions.contains("1.3.6.1.4.1.1466.20037");
    }
}
```

The `announces...` methods deliberately use the word **announces**, rather than `canDefinitelyUse...`. This avoids inferring operation permission or runtime validity solely from Root DSE data.

### 6.3. Using `LdapTemplate` with `OBJECT_SCOPE`

`RootDseReader` requests only the attributes truly needed and handles missing fields:

```java
package com.example.directory;

import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;
import javax.naming.NamingEnumeration;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.SearchControls;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.stereotype.Service;

@Service
public class RootDseReader {
    private final LdapTemplate template;

    public RootDseReader(
            @Qualifier("rootDseLdapTemplate") LdapTemplate template) {
        this.template = template;
    }

    public RootDseSnapshot read() {
        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.OBJECT_SCOPE);
        controls.setReturningAttributes(new String[] {
                "namingContexts",
                "supportedControl",
                "supportedExtension",
                "supportedLDAPVersion",
                "supportedSASLMechanisms",
                "subschemaSubentry"
        });

        List<RootDseSnapshot> rows = template.search(
                "", "(objectClass=*)", controls,
                (AttributesMapper<RootDseSnapshot>) attrs ->
                        new RootDseSnapshot(
                                values(attrs, "namingContexts"),
                                values(attrs, "supportedControl"),
                                values(attrs, "supportedExtension"),
                                values(attrs, "supportedLDAPVersion"),
                                values(attrs, "supportedSASLMechanisms"),
                                first(attrs, "subschemaSubentry")));

        if (rows.size() != 1) {
            throw new IllegalStateException(
                    "Root DSE did not return exactly one entry; check base and ACLs");
        }
        return rows.get(0);
    }

    private static Set<String> values(Attributes attrs, String name)
            throws NamingException {
        Attribute attr = attrs.get(name);
        if (attr == null) {
            return Set.of();
        }
        Set<String> values = new LinkedHashSet<>();
        NamingEnumeration<?> all = attr.getAll();
        try {
            while (all.hasMore()) {
                values.add(String.valueOf(all.next()));
            }
        } finally {
            all.close();
        }
        return Set.copyOf(values);
    }

    private static String first(Attributes attrs, String name)
            throws NamingException {
        Attribute attr = attrs.get(name);
        return attr == null || attr.size() == 0
                ? null : String.valueOf(attr.get());
    }
}
```

These classes are **separate illustrative Java files** (`RootDseConfiguration.java`, `RootDseSnapshot.java`, and `RootDseReader.java`). Never place multiple `public` types in the same Java file. Unused imports in real integration should be removed by your IDE.

Why use `SearchControls.OBJECT_SCOPE`?

- The Root DSE is only queried at the **base object**; `ONELEVEL`/`SUBTREE` are unnecessary.
- `setReturningAttributes(...)` requests the operational attributes **by name**.
- The filter `(objectClass=*)` is a **fixed literal** specified by RFC 4512 for querying the Root DSE. Do not build it via `where("objectClass").is("*")`: the equality API escapes the asterisk as literal data rather than a presence filter.
- `values(...)` reads **multi-valued** attributes like `supportedControl`; calling `attr.get()` only once would drop OIDs.
- Missing fields become empty sets/`null`; that means **not observed via this query**, not proof that the server completely lacks support.

## 7. Using Root DSE in technical decisions

Reading the Root DSE is useful during startup or diagnostics, yet final decisions must combine **API contracts, permissions, and real testing**.

### 7.1. LDAP pagination

An endpoint needing to iterate through many users can check:

```java
RootDseSnapshot caps = rootDseReader.read();
if (!caps.announcesPagedResults()) {
    // Record missing advertised capability; use another design or report unsupported.
}
```

`Simple Paged Results Control` has OID `1.2.840.113556.1.4.319`, but having the OID **does not automatically enable paging**. The client must still send the proper control, manage cookies, and handle server limits. Nor should a Spring Data LDAP repository be assumed to support Spring Data JPA-style paging simply because the server advertises the OID.

### 7.2. Conditional writes with Assertion Control

When business logic requires updating an entry **only if its state has not changed**, first check whether the server advertises `1.3.6.1.1.12` (RFC 4528). Then send the `Modify` operation **with a critical request control** and an appropriate assertion filter so the server checks the condition **atomically with the write**.

If the server lacks support for the required control or tests fail to verify the protection mechanism, the application must **halt the conditional write feature** rather than dropping the control and writing unconditionally. The Root DSE is only a discovery step, not a substitute for concurrent two-writer tests.

### 7.3. StartTLS and authentication

OID `1.3.6.1.4.1.1466.20037` in `supportedExtension` indicates the server recognizes the **StartTLS Extended Operation**. It **does not guarantee** that the TLS handshake will succeed on the current endpoint/connection: you must still verify the certificate, trust chain, and hostname.

If the application uses LDAP simple bind, passwords must only be sent **after TLS has been established and verified**. With `ldaps://`, TLS starts immediately at connection time; with `ldap://` and StartTLS, a mandatory upgrade must occur **before binding**. Never use the presence of StartTLS in the Root DSE as an excuse to fall back to plaintext.

### 7.4. Choosing a naming context and schema

`namingContexts` shows the suffixes advertised by the server. If your application manages `ou=people,dc=example,dc=org`, confirm that `dc=example,dc=org` matches the target directory, then configure `spring.ldap.base` accordingly.

`subschemaSubentry` in the Root DSE, **if present**, points to the subschema entry for the **Root DSE**; RFC 4512 warns **not to assume** that same schema governs other data entries. To locate the schema actually governing Alice, follow the subschema discovery procedure for the relevant entry/naming context with proper read permissions, then read `objectClasses`/`attributeTypes` from the corresponding schema entry.

## 8. Root DSE can differ across servers and across sessions

Root DSE data is **server-specific** (*DSA-specific*). In environments with load balancers, replicas, multiple directory providers, or multiple service ports, two connections can observe different capability sets.

Example:

```text
ldap-1.example.org → supportedControl has Paged Results + Assertion
ldap-2.example.org → supportedControl has only Paged Results
```

If a client queries the Root DSE on server 1 and then sends an update to server 2, it cannot assume Assertion Control behaves the same as on server 1. Instead:

1. Check capabilities against **the actual endpoints/cluster the application uses**.
2. Keep **criticality** aligned with required features; never turn discovery into a reason to skip validation.
3. Design proper connection routing/pooling when an operation requires a capability present only on a subset of servers.
4. Test failover and scenarios where a replica/server changes versions.
5. Account for capability cache lifetimes; do not assume Root DSE data is immutable for the entire lifetime of the application.

Per RFC 4512, some information is also **session-dependent**. For instance, the SASL `EXTERNAL` mechanism might be advertised only after the client establishes a lower-layer identity such as a TLS client certificate. Therefore, **not seeing a mechanism** in one search does not prove it is absent under all conditions.

## 9. Security when discovering server capabilities

The Root DSE is handy for diagnostics, yet it is **not a configuration endpoint meant for all application users**.

- **Use a secure connection** when querying with service credentials, preferring LDAPS or mandatory StartTLS with certificate validation.
- **Least privilege:** the account only needs read access to the relevant attributes; do not use directory administrator privileges for routine discovery if unnecessary.
- **Limit external exposure:** never expose the raw Root DSE, alternate server lists, internal naming contexts, or sensitive vendor/config details in public REST responses.
- **Do not use Root DSE to grant permissions:** an advertised naming context does not mean the caller may read every DN inside it. Access remains governed by ACLs and application authorization.
- **Fail safely:** when lacking permission to read the Root DSE, log diagnostics safely in technical logs or rely on fixed infrastructure config; never "auto-discover by probing arbitrary LDAP DNs."
- **Do not trust server metadata blindly:** hostnames/URIs from `altServer` are server-advertised strings, not automatically trusted endpoints to which the client can send passwords. Only connect to endpoints permitted by DNS/TLS/allowlist policies.

The Root DSE is designed to **provide information**, not act as a configuration table for arbitrary application CRUD edits. Any administrative changes to Root DSE/schema must belong to controlled directory administration workflows, not user-query services.

## 10. Integration testing for Root DSE

Unit tests on `RootDseSnapshot` can verify OID mapping, but only **integration tests against an LDAP server** confirm that the Root DSE is returned properly at the empty base with real ACLs and connections.

A test can run against a preconfigured test directory: suffix `dc=example,dc=org`, LDAPv3, valid TLS, and read permission on the Root DSE for the test account.

```java
package com.example.directory;

import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;

@SpringBootTest
@ActiveProfiles("test")
class RootDseReaderIT {
    @Autowired RootDseReader reader;

    @Test
    void discoversNamingContextAndLdapVersion() {
        RootDseSnapshot root = reader.read();

        // This expectation is only for a directory fixture advertising these values.
        assertTrue(root.namingContexts().contains("dc=example,dc=org"));
        assertTrue(root.supportedLdapVersions().contains("3"));
    }
}
```

Test assumptions must be explicit: if a test directory/provider does not advertise `namingContexts` or `supportedLDAPVersion` to the current account, do not conclude the Root DSE reader is broken merely because an attribute is permission-restricted. First verify the output using `ldapsearch` with **the exact same endpoint and account**.

### 10.1. Additional cases worth testing

| Case | Purpose |
| --- | --- |
| `base=""` and `OBJECT_SCOPE` | Confirms querying the Root DSE rather than a suffix entry. |
| `ContextSource` with a business base | Catches mistakes when reusing the repository's `LdapTemplate`. |
| `supportedControl` with multiple OIDs | Ensures **all values** of a multi-valued attribute are read. |
| Unadvertised attribute | Mapper handles `null`/empty set without `NullPointerException`. |
| Anonymous vs. authenticated session | Verifies differences caused by ACLs/sessions, if any. |
| Endpoint lacking a control | Required feature must fail closed rather than falling back without the control. |
| Invalid LDAPS certificate | Connection fails before any credential-bearing operation. |
| Two replicas with different capabilities | Verifies cache/routing logic without assuming server B shares server A's metadata. |

Never run test writes with controls against a production directory. You may inspect the Root DSE in production under granted permissions, while write/delete integration tests must run on a dedicated test directory.

## 11. Common errors and troubleshooting guide

| Symptom | Possible cause | How to resolve |
| --- | --- | --- |
| `base("")` returns the `dc=example,...` entry | `ContextSource` has a non-empty `spring.ldap.base`. | Create a separate `base=""` context for Root DSE or bind directly at the server root via JNDI. |
| Subtree search from `""` misses Root DSE | Root DSE is outside subtree results under RFC 4512. | Search with `OBJECT_SCOPE`/`-s base`. |
| Output contains only `dn:` | Operational attributes were not requested or ACLs restrict them. | Explicitly list `namingContexts`, `supportedControl`, etc. |
| `supportedControl` reads only one OID | Mapper used `Attribute.get()` instead of `getAll()`. | Read all values of multi-valued attributes. |
| `subschemaSubentry` is missing | Server does not advertise it or ACL/session differs; or it is absent. | Use subschema discovery for a real entry instead of guessing schema DNs. |
| Root DSE has paging OID but paging code fails | Having the OID does not mean valid control/cookie/size handling or permissions. | Inspect request/response controls, server limits, and error handling. |
| Root DSE advertises StartTLS but handshake fails | Invalid CA/hostname/truststore. | Fix TLS config; never fall back to plaintext. |
| `EXTERNAL` missing from SASL list | Session-dependent: no TLS client identity yet or ACL restriction. | Check session state and authentication policy. |
| Servers behind load balancer return different results | Requests hit backends with differing features/configs. | Inspect each endpoint, caching, and routing. |
| Root DSE succeeds in LDAP CLI but fails in Java | JVM and CLI use different truststores or bind settings. | Compare actual URL, CA, hostname, credentials, and base. |

## 12. Practice exercises

**Exercise 1.** A server advertises `namingContexts: dc=example,dc=org`. Is the Root DSE's DN `dc=example,dc=org`?

**Answer:** No. The Root DSE's DN is the empty string `""`; `dc=example,dc=org` is the **DN of a naming context** advertised by the server.

**Exercise 2.** Why is `ldapsearch -b "" -s sub "(objectClass=*)"` unsuitable when targeting the Root DSE?

**Answer:** The Root DSE is not included in a subtree search at the root. You must use `-s base` and request operational attributes by name.

**Exercise 3.** You need to check whether the server advertises Paged Results Control. Which attribute and OID should you look for?

**Answer:** `supportedControl` containing OID `1.2.840.113556.1.4.319`. Presence aids discovery, yet you must still test sending the control and handling real responses when paging.

**Exercise 4.** Does the StartTLS OID belong in `supportedExtension` or `supportedControl`?

**Answer:** `supportedExtension`, with OID `1.3.6.1.4.1.1466.20037`. StartTLS is an extended operation, not a Search request control.

**Exercise 5.** `spring.ldap.base=dc=example,dc=org` and the code runs `ldapTemplate.search("",...)`. Is it guaranteed to read the Root DSE?

**Answer:** No. With a suffix attached to the context, a relative empty base normally points to `dc=example,dc=org` itself. Use a dedicated `ContextSource` with `base=""` to query the Root DSE.

**Exercise 6.** The Root DSE includes the Assertion Control OID. Can you omit the control in a write request if another replica returns an unsupported error?

**Answer:** No. Conditional writes must fail closed; the request needs a **critical** Assertion Control and testing against the target endpoint. If the target server lacks support, do not retry as an unconditional write.

**Exercise 7.** Why is relying solely on `subschemaSubentry` in the Root DSE to conclude the schema for all user entries incorrect?

**Answer:** RFC 4512 states that `subschemaSubentry` on the Root DSE (if present) points only to the subschema associated with the Root DSE; you must not assume the same schema applies to all data entries. Discover the schema for the actual entry/naming context.

## 13. Key takeaways

- The **Root DSE** has the **empty DN `""`**, sits outside all naming contexts, and is excluded from subtree search results.
- Query the Root DSE using a **base object search**, the `(objectClass=*)` filter, and **explicit operational attribute names**.
- `namingContexts` advertises data regions; `supportedControl`, `supportedExtension`, `supportedFeatures`, `supportedSASLMechanisms`, and `supportedLDAPVersion` describe server capabilities.
- Paged Results and Assertion OIDs belong to **`supportedControl`**; StartTLS belongs to **`supportedExtension`**.
- The Root DSE is distinct from a suffix like `dc=example,...`; an `LdapTemplate` bound to a business-base `ContextSource` needs a **separate empty-base context** to read the Root DSE.
- Discovery data is affected by **server, session, permissions, and replicas**. Seeing an OID does not guarantee operational success; test against the real server and fail closed when required capabilities are unsupported.
- Protect LDAP connections with TLS, avoid exposing infrastructure metadata, and never substitute Root DSE checks for authorization or schema validation.

## References

- [RFC 4512 — LDAP: Directory Information Models, Section 5.1](https://www.rfc-editor.org/rfc/rfc4512.html#section-5.1): definition of Root DSE, empty DN, base-object queries, and operational attributes.
- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511.html): Search, request controls, and extended operations.
- [RFC 2696 — LDAP Simple Paged Results Control](https://www.rfc-editor.org/rfc/rfc2696.html): paging OID and operation.
- [RFC 4528 — LDAP Assertion Control](https://www.rfc-editor.org/rfc/rfc4528.html): OID and conditional-write semantics.
- [Spring LDAP — `LdapTemplate` API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html): `search` overloads with `SearchControls`.
