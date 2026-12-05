# Distinguishing LDAP Ports from Global Catalog in Active Directory

## Lesson Objectives

**Spring Data LDAP** allows Java applications to access directory services using repositories and map hierarchical entries to Java objects; **LdapTemplate** supports searches and attribute-level CRUD operations. When the target directory is **Microsoft Active Directory Domain Services (AD DS)**, a critical decision is **whether to connect to standard LDAP on a domain controller or to the Global Catalog (GC)**. Both endpoints can answer LDAP queries, but they differ in **data scope**, **replicated attributes**, and **their role in write operations**.

In the **Server Differences** chapter, this lesson helps you:

- Identify ports **389, 636, 3268, and 3269** and understand how TLS is used.
- Explain **domain controller**, **forest**, **domain naming context**, and **Global Catalog**.
- Distinguish searching within **a single domain** from looking up across **multiple domains in the same forest**.
- Understand the **Partial Attribute Set (PAS)** and why you cannot assume every attribute is present in the GC.
- Design separate **Spring LDAP/Spring Data LDAP** connections for reading via GC and writing via a domain controller when needed.
- Verify DN, filter, referral, TLS, permission, replication lag, and search result differences across servers.

## 1. LDAP Is the Protocol; Global Catalog Is an AD DS Service Role

**LDAP (Lightweight Directory Access Protocol)** is the protocol for searching, reading, and modifying directory data. Applications execute operations such as **bind**, **search**, **compare**, **add**, **modify**, **modify DN**, and **delete** through an LDAP server.

In AD DS, a **domain controller (DC)** holds a copy of the data for the domain it serves, along with required system naming contexts. An AD forest can contain multiple domains. For example:

~~~text
Forest: corp.example.com
|
+-- Domain: corp.example.com
|   +-- DC=corp,DC=example,DC=com
|       +-- OU=People
|       +-- OU=Groups
|
+-- Child domain: branch.corp.example.com
    +-- DC=branch,DC=corp,DC=example,DC=com
        +-- OU=People
        +-- OU=Groups
~~~

A DC in **corp.example.com** typically holds a full replica of the **corp.example.com** domain, while a DC in **branch.corp.example.com** holds a full replica of the **branch.corp.example.com** domain. If you search for users on the root domain DC using a standard LDAP query, you must not assume the query will directly return all users from child domains.

**Global Catalog** is a role/service enabled on certain domain controllers in an AD DS forest. A GC holds:

1. A **full replica** of objects belonging to the GC server's own domain.
2. A **partial replica** of objects belonging to all other domains in the **same forest**. This partial replica contains only a selected subset of attributes, called the **Partial Attribute Set (PAS)**.

As a result, the GC is useful for cases such as looking up a user by **userPrincipalName**, email, or other attributes present in the PAS when you do not know which domain the user belongs to.

> **Key takeaway:** Global Catalog uses the LDAP protocol and familiar LDAP search filters; the name GC does not mean a different version of LDAP. The difference lies in the AD DS service role, the data exposed by the endpoint, and the port the application connects to.

## 2. LDAP and Global Catalog Port Table

| TCP Port | Common Name | TLS | Typical Usage Scope |
| --- | --- | --- | --- |
| **389** | Standard LDAP on a domain controller | Plain LDAP initially; can be upgraded with StartTLS if supported and configured | Read/write and lookup within the domain/naming contexts served by the server |
| **636** | **LDAPS** on a domain controller | TLS from the start of the connection | Directory read/write over TLS, especially when using password-based binds |
| **3268** | LDAP to **Global Catalog** | Plain GC LDAP connection; not encrypted by default | Forest-wide searches over data the GC can provide |
| **3269** | **GC over TLS / LDAPS GC** | TLS from the start of the connection | Forest-wide GC searches over a TLS connection |

These are the **standard TCP ports** for AD DS. **UDP port 389** is also involved in **CLDAP** used during domain controller discovery; do not confuse it with Spring LDAP applications performing normal CRUD operations over TCP.

When using a bind account with a password, **prefer 636 for domain LDAP and 3269 for GC**. If you want to use StartTLS on a plain LDAP endpoint, you must verify server support and actually complete the TLS upgrade **before sending credentials**; simply using an **ldap://** URL does not automatically enable StartTLS.

Ports 3268/3269 are only meaningful on a DC that actually holds the **Global Catalog role and is ready**. Not every DC in a forest is configured as a GC. An open port also does not guarantee that GC replication has completed or can satisfy the application's query.

### 2.1. Four Similar-Looking URLs That Are Not Equivalent

~~~text
ldap://dc01.corp.example.com:389
ldaps://dc01.corp.example.com:636
ldap://gc01.corp.example.com:3268
ldaps://gc01.corp.example.com:3269
~~~

They differ in **service**, **port**, and **security characteristics**. The first two URLs target standard LDAP on a DC; the latter two target the GC on a GC-enabled DC. The **ldaps://** scheme specifies TLS from the beginning of the connection and does not change whether the endpoint is **domain LDAP or GC**.

If you need an entry in **DC=branch,DC=corp,DC=example,DC=com** with all readable attributes, target a **branch** DC on port **636**. If you need to locate an account in an unknown domain within the same forest using GC-replicated attributes, GC on port **3269** is usually appropriate.

## 3. Search Scope: Domain vs. Forest

### 3.1. Domain LDAP Endpoints Typically Answer Within Their Own Naming Context

A query to **ldaps://dc01.corp.example.com:636** with search base:

~~~text
OU=People,DC=corp,DC=example,DC=com
~~~

searches inside the **OU=People** branch of the root domain. For an entry in a child domain:

~~~text
CN=An Nguyen,OU=People,DC=branch,DC=corp,DC=example,DC=com
~~~

to read or write its full data, you normally need a DC endpoint for **branch**, such as:

~~~text
ldaps://branch-dc01.branch.corp.example.com:636
~~~

Some LDAP operations across naming contexts can return **referrals**. Do not assume an LDAP search against the root DC will always automatically follow referrals, merge results from every domain, and preserve the same bind identity/TLS channel across servers. Referral handling must be explicitly designed.

### 3.2. GC Supports Multi-Domain Lookups

Suppose an application needs to find an account with **userPrincipalName=an@branch.corp.example.com** without knowing its target domain. Querying the **GC**:

~~~text
Endpoint: ldaps://gc01.corp.example.com:3269
Base DN:  DC=corp,DC=example,DC=com
Filter:   (&(objectCategory=person)(objectClass=user)(userPrincipalName=an@branch.corp.example.com))
~~~

The GC can use its replicated attributes from other domains to return the matching DN, provided the object falls within the search base and the filter attributes are present in the GC.

**Note on multiple domain trees:** a forest can contain **multiple domain trees whose DNs do not share a common suffix**. For example, the forest root might be **corp.example.com**, while another tree is **example.net**. When searching with base **DC=corp,DC=example,DC=com**, do not assume naming contexts outside that DN subtree are covered. You must identify the target domain naming contexts and adopt an appropriate GC lookup strategy, such as searching each domain base separately or using a tested discovery/lookup mechanism.

The GC **does not automatically search across another forest just because a trust exists**. AD forest trusts and GC forest scope are separate concepts.

### 3.3. DNs Reflect the Full Domain Structure

Example GC result for An:

~~~ldif
dn: CN=An Nguyen,OU=People,DC=branch,DC=corp,DC=example,DC=com
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: user
userPrincipalName: an@branch.corp.example.com
displayName: An Nguyen
~~~

**The returned DN reflects the object's actual location in the directory.** When updating that user, the application must route according to the **DN's domain** to a DC capable of handling the write, rather than assuming the DN belongs to the GC server's domain.

In Spring LDAP, distinguish an **entry's full DN** from a **DN relative to the base DN** of a specific **ContextSource**. If a ContextSource has base **DC=branch,DC=corp,DC=example,DC=com**, An's relative DN may be **CN=An Nguyen,OU=People**. Do not append the base DN twice.

## 4. Partial Attribute Set (PAS): A Key Limitation of the GC

The GC holds partial replicas of objects from other domains. The **PAS** is the set of attributes configured to replicate into the GC. Its goal is to provide fast forest-wide lookups without replicating every attribute of every domain to every GC.

Suppose an object in **branch.corp.example.com** has:

~~~text
distinguishedName
userPrincipalName
displayName
mail
department
telephoneNumber
someCustomAttribute
~~~

When querying a **branch domain DC** on port 636, the client can retrieve the attributes the account is permitted to read and that the server stores. When querying a **GC hosted in another domain**, certain attributes may not be returned if they are **not in the PAS**; only readable attributes present in the GC replica are available to the query.

| Situation | With Domain LDAP | With GC |
| --- | --- | --- |
| Reading a user in the server's own domain | Can read stored attributes, subject to ACLs | GC has a full replica of its own domain, though actual behavior should still be verified |
| Reading a user in another domain in the forest | Must pick the right DC, handle referrals, or call the target domain | GC holds a partial replica for PAS-based lookups |
| Searching by an attribute not in the PAS | Search on a DC of the domain holding that attribute | May fail to find entries belonging to other domains |
| Reading a custom attribute absent from the GC | Can be read from a DC in the target domain | May be missing or have no value |
| Modifying profile/user attributes | Perform on an appropriate DC with write permissions | Design the application **not to write through the GC endpoint**; use a DC of the object's domain |

**There is no fixed PAS list that applies to every forest and every AD version.** Many commonly searched attributes—such as **userPrincipalName**, **mail**, and **displayName**—may be in the GC, but administrators and forest schemas can alter the list. You must **inspect the actual forest schema/PAS** and verify the business attributes you need.

An attribute missing from a GC result does not always mean the entry lacks that attribute at the source. Possible causes include:

- The attribute is not included in the PAS for cross-domain replicas.
- ACLs do not permit the bind account to read the attribute.
- The attribute genuinely has no value.
- Replication to the GC has not yet completed, or another DC holds newer data.
- The query used the wrong base, scope, or filter.

Therefore, **do not equate a null value from the GC with null on a domain DC** when business logic requires high accuracy.

### 4.1. Checking Whether an Attribute Is in the PAS

In the AD schema, an **attributeSchema** definition has an **isMemberOfPartialAttributeSet** flag indicating whether the attribute is included in the Global Catalog PAS. Reading the schema requires appropriate permissions and search base.

Conceptual query example:

~~~text
Search base: CN=Schema,CN=Configuration,DC=corp,DC=example,DC=com
Filter:      (&(objectClass=attributeSchema)(lDAPDisplayName=department))
Attributes:  lDAPDisplayName, isMemberOfPartialAttributeSet
~~~

The actual schema naming context path should be obtained from **RootDSE.schemaNamingContext**; do not hardcode **CN=Schema,CN=Configuration,...** in code without confirming the forest domain/structure. Changing the PAS impacts forest-wide replication and is a directory administration task, not an automatic Spring LDAP application configuration step.

## 5. Choosing an Endpoint Based on Business Requirements

| Requirement | Recommended Endpoint | Why |
| --- | --- | --- |
| Finding users by UPN/mail across multiple domains in the same forest | **GC 3269** | Locates objects using attributes replicated into the PAS |
| Reading many custom profile fields for users in a single domain | **That domain's DC, LDAPS 636** | Accesses the domain's full replica, subject to ACLs |
| Creating users, changing passwords, renaming DNs, or updating attributes | **Domain DC 636** | Write operations belong to the target domain with schema/ACL checks |
| Looking up direct group membership in one domain | **DC 636** | Reads complete membership data within domain scope |
| Finding users forest-wide then reading full details | **GC 3269 → Target domain DC 636** | GC is used to locate, DC is used to read full details or write |
| Evaluating complex effective permissions | AD-appropriate permission/group resolution mechanism, not a single GC search | Nested memberships and domain-local groups have specific rules |

A **two-stage pattern** is usually easier to reason about and control:

~~~mermaid
flowchart TD
    A["Application needs to find a user in the forest"] --> B["Search via GC:3269 by UPN / PAS attribute"]
    B --> C{"DN found?"}
    C -->|No| D["Report not found; check base, PAS, replication"]
    C -->|Yes| E["Determine domain from DN"]
    E --> F["Select an allowed domain DC from configuration"]
    F --> G["Read detailed attributes or write via LDAPS:636"]
    G --> H["Verify ACL, schema, and final result"]
~~~

Never take a DC hostname from untrusted LDAP data and connect to it blindly. Applications should maintain a managed allowlist of domains/endpoints, reliable DNS/AD discovery, and authorization checks before writing.

## 6. Discovering AD DC and GC Servers

### 6.1. Using DNS SRV Records

In an AD DS environment, DNS SRV records help clients locate domain controllers and Global Catalogs. Example for a forest with DNS root **corp.example.com**:

~~~bash
# Find DCs for the domain (common example; actual records depend on DNS/AD site).
nslookup -type=SRV _ldap._tcp.dc._msdcs.corp.example.com

# Find Global Catalog servers in the forest.
nslookup -type=SRV _gc._tcp.corp.example.com
~~~

DNS SRV helps locate servers, but applications must also consider **site** locality, availability, network latency, and secure endpoint selection. The certificate on an LDAPS endpoint must include a **DNS SAN matching the actual hostname the client connects to**. Any alias or load-balancer DNS name must be covered by the SAN if it appears in the URL.

### 6.2. Reading RootDSE to Confirm Naming Contexts

**RootDSE** is the special entry at the empty base DN providing server metadata. It can be read over a secured LDAP/GC endpoint:

~~~bash
ldapsearch -LLL -x \
  -H ldaps://gc01.corp.example.com:3269 \
  -D "CN=svc-reader,OU=Service Accounts,DC=corp,DC=example,DC=com" -W \
  -b "" -s base \
  defaultNamingContext rootDomainNamingContext \
  configurationNamingContext schemaNamingContext \
  namingContexts isGlobalCatalogReady
~~~

RootDSE attributes can help identify the **server's default domain**, **forest root domain**, **configuration/schema naming contexts**, and **GC readiness**, depending on server version and read permissions. Do not infer solely from **defaultNamingContext** that the server serves GC for the whole forest: that attribute typically reflects the server's own domain, whereas the GC can hold partial replicas of many other domains.

A good verification step is to **query a known DN from another domain** on port 3269, then compare it against querying the same DN on a DC of that domain.

## 7. Practical Verification with ldapsearch

For comparison, assume:

- Root-domain DC: **dc01.corp.example.com**.
- Child-domain DC: **branch-dc01.branch.corp.example.com**.
- Global Catalog: **gc01.corp.example.com**.
- User **an@branch.corp.example.com** belongs to the child domain.

### 7.1. Querying via GC over TLS

~~~bash
ldapsearch -LLL -x \
  -H ldaps://gc01.corp.example.com:3269 \
  -D "CN=svc-reader,OU=Service Accounts,DC=corp,DC=example,DC=com" -W \
  -b "DC=corp,DC=example,DC=com" -s sub \
  "(&(objectCategory=person)(objectClass=user)(userPrincipalName=an@branch.corp.example.com))" \
  distinguishedName userPrincipalName displayName mail
~~~

This query illustrates a forest where the **child domain sits under the root domain's DN tree**. If the forest contains a domain tree with a different suffix, query using the appropriate naming context. Results depend on PAS, replication, filter, and ACLs.

### 7.2. Querying the User's Domain DC Directly

~~~bash
ldapsearch -LLL -x \
  -H ldaps://branch-dc01.branch.corp.example.com:636 \
  -D "CN=svc-reader,OU=Service Accounts,DC=corp,DC=example,DC=com" -W \
  -b "DC=branch,DC=corp,DC=example,DC=com" -s sub \
  "(&(objectCategory=person)(objectClass=user)(userPrincipalName=an@branch.corp.example.com))" \
  distinguishedName userPrincipalName displayName mail department
~~~

Here, **department** is an extra attribute included to illustrate checking data on the source DC. If the GC omits an attribute that the domain DC returns, inspect PAS/ACL/replication rather than treating the GC result as the complete source of truth.

The examples use **-W** to prompt for the bind password interactively. OpenLDAP CLI tools (`ldapsearch`) and the JVM use different CA trust configuration systems; configure trust properly, verify server certificates, and **do not disable hostname verification** just to make a command work.

## 8. Configuring Spring Boot to Query via GC

If an application only needs directory search, you can configure an **LdapTemplate** pointing to the GC:

~~~yaml
spring:
  ldap:
    urls: ldaps://gc01.corp.example.com:3269
    base: DC=corp,DC=example,DC=com
    username: ${GC_BIND_DN}
    password: ${GC_BIND_PASSWORD}
~~~

The application must have the proper CA in the JVM truststore, a matching hostname SAN, and an account permitted to read the queried attributes. **base** must match the search scope; if the forest has multiple domain trees, design queries per naming context instead of assuming a single base covers every domain.

Example service using **LdapTemplate**:

~~~java
package org.example.directory;

import java.util.List;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.stereotype.Service;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

record DirectoryUser(String upn, String displayName) {}

@Service
public class ForestDirectoryLookup {
    private final LdapTemplate ldapTemplate;

    public ForestDirectoryLookup(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<DirectoryUser> findByUpn(String upn) {
        if (upn == null || upn.isBlank() || upn.length() > 256) {
            throw new IllegalArgumentException("Invalid UPN");
        }

        return ldapTemplate.search(
                query().base("")
                        .attributes("userPrincipalName", "displayName")
                        .where("objectCategory").is("person")
                        .and("objectClass").is("user")
                        .and("userPrincipalName").is(upn),
                (AttributesMapper<DirectoryUser>) attrs ->
                        new DirectoryUser(
                                value(attrs, "userPrincipalName"),
                                value(attrs, "displayName"))
        );
    }

    private static String value(Attributes attrs, String name)
            throws NamingException {
        Attribute attribute = attrs.get(name);
        return attribute == null ? null : (String) attribute.get();
    }
}
~~~

Because **spring.ldap.base** is already **DC=corp,DC=example,DC=com**, **query().base("")** searches from the ContextSource's base. The filter uses **LdapQueryBuilder** to escape the UPN value; never concatenate filters manually from request strings. The result returns a DTO with the **two requested attributes**, matching the GC lookup model.

**Code sample limitations:** this is a minimal search example without size limits, timeouts, pagination, UPN uniqueness checks, or multi-naming-context handling. **Do not automatically assume a single user** from a result list. For sensitive attributes or attributes absent from the PAS, follow up on a DC of the target domain after locating the DN.

A Spring Data LDAP repository can also read through a ContextSource pointing to the GC, but **@Entry**, **@Attribute**, and repository methods will not make non-PAS attributes appear on the GC. Java mapping annotations do not change the directory server's data scope.

## 9. Separating GC Reads and Domain LDAP Writes in a Spring Application

An application that both searches across the forest and updates user data should declare **two explicit connection paths**: GC for lookup reads, and a domain DC for detailed reads/writes.

Example configuration for a known target domain:

~~~yaml
app:
  ldap:
    gc:
      url: ldaps://gc01.corp.example.com:3269
      base: DC=corp,DC=example,DC=com
      bind-dn: ${GC_BIND_DN}
      password: ${GC_BIND_PASSWORD}
    domain:
      url: ldaps://dc01.corp.example.com:636
      base: DC=corp,DC=example,DC=com
      bind-dn: ${DOMAIN_BIND_DN}
      password: ${DOMAIN_BIND_PASSWORD}
~~~

Illustrative Spring LDAP Java configuration:

~~~java
package org.example.directory;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration(proxyBeanMethods = false)
public class DirectoryConnections {

    @Bean("gcContextSource")
    LdapContextSource gcContextSource(
            @Value("${app.ldap.gc.url}") String url,
            @Value("${app.ldap.gc.base}") String base,
            @Value("${app.ldap.gc.bind-dn}") String bindDn,
            @Value("${app.ldap.gc.password}") String password) {
        return contextSource(url, base, bindDn, password);
    }

    @Bean("domainContextSource")
    LdapContextSource domainContextSource(
            @Value("${app.ldap.domain.url}") String url,
            @Value("${app.ldap.domain.base}") String base,
            @Value("${app.ldap.domain.bind-dn}") String bindDn,
            @Value("${app.ldap.domain.password}") String password) {
        return contextSource(url, base, bindDn, password);
    }

    private static LdapContextSource contextSource(
            String url, String base, String bindDn, String password) {
        LdapContextSource source = new LdapContextSource();
        source.setUrl(url);
        source.setBase(base);
        source.setUserDn(bindDn);
        source.setPassword(password);
        return source; // Spring will initialize the bean and invoke lifecycle callbacks.
    }

    @Bean("gcTemplate")
    LdapTemplate gcTemplate(
            @Qualifier("gcContextSource") ContextSource source) {
        return new LdapTemplate(source);
    }

    @Bean("domainTemplate")
    LdapTemplate domainTemplate(
            @Qualifier("domainContextSource") ContextSource source) {
        return new LdapTemplate(source);
    }
}
~~~

In a service:

~~~java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.stereotype.Service;

@Service
public class DirectoryService {
    private final LdapTemplate gcTemplate;
    private final LdapTemplate domainTemplate;

    public DirectoryService(
            @Qualifier("gcTemplate") LdapTemplate gcTemplate,
            @Qualifier("domainTemplate") LdapTemplate domainTemplate) {
        this.gcTemplate = gcTemplate;
        this.domainTemplate = domainTemplate;
    }

    // Use gcTemplate for forest-wide queries;
    // use domainTemplate for detailed reads or writes within the configured domain.
}
~~~

When multiple **LdapTemplate/ContextSource** beans exist, always use **@Qualifier** or an equivalent qualifier to avoid injecting the wrong bean. Repositories configured via Spring Data LDAP must also be bound to the **correct ContextSource**; do not assume repositories automatically choose GC or a domain DC based on the DN passed.

**The illustrative configuration only serves the root domain.** If you need to write users in **branch.corp.example.com**, the application must have a domain ContextSource pointing to a DC of **branch** with the corresponding base, or a controlled allowlisted routing mechanism. Do not take a DN belonging to branch, pass it directly to **domainTemplate** configured for the root domain, and expect it to succeed reliably.

## 10. Limitations That Cannot Be Solved Simply by Switching Ports

### 10.1. Replication and Data Freshness

The GC receives partial replicas from domains via replication. If a user was just created or updated on a DC, another GC may **not immediately reflect** the change. Search results depend on DC/GC placement, replication state, and query timing.

If business logic requires **read-your-writes**, prefer verifying against the DC involved in the write operation. Do not treat stale GC results as proof that the write transaction failed.

### 10.2. Group Membership and Access Permissions

AD group membership follows rules for **domain local**, **global**, and **universal** scopes, nesting levels, and applicability boundaries. The GC is used for certain cross-domain membership lookups—especially involving **universal groups**—but **a single member/memberOf search on the GC cannot serve as a complete answer for all effective permissions**.

When making authorization decisions, use a source/algorithm aligned with AD policies, tokens, and groups enforced at the target resource. Cross-check against the relevant domain/DC if membership data falls outside GC scope or is subject to replication lag.

### 10.3. A GC Port Does Not Equal Forest-Wide Write Access

Being able to **read partial data from multiple domains** via GC does not mean the application account can create/modify/delete entries across all domains or write through the GC port. **Route writes to a DC of the domain owning the entry** and let the server enforce ACLs, schema, operation privileges, password policies, and DN rules.

Do not share a single over-privileged admin account for both GC lookups and write updates when the workload can be separated into a **GC read-only** account and a least-privilege **domain writer** account.

### 10.4. Not Every Directory Has a Global Catalog

**Global Catalog is specific to AD DS forests**; it is not a default service in OpenLDAP or other LDAP directories. AD LDS, Microsoft Entra ID, and other LDAP servers should not be assumed to share port 3268/3269 behavior. If a Spring LDAP application must support multiple directory types, keep endpoint selection and search-scope strategies provider-specific and backed by integration tests.

## 11. Common Errors and Diagnostics

| Symptom | Possible Cause | How to Verify |
| --- | --- | --- |
| **Connection refused** on 3269 | Endpoint is not a GC, GC is not ready, port closed, or firewall blocking | Check DNS SRV, GC readiness, listener, and firewall |
| **PKIX path building failed** on 3269/636 | JVM does not trust the endpoint's CA/certificate chain | Check JVM truststore, intermediate CA, and server certificate |
| **Hostname mismatch** | Hostname in LDAPS URL does not match certificate SAN | Reissue certificate or use the approved hostname |
| User found on 3269 without **department** | Attribute is not in the PAS for cross-domain replicas, or restricted by ACL/replication | Check PAS and query the same DN on a domain DC |
| Found on domain DC but not on GC | Wrong base/scope/filter, missing from PAS, or replication not finished | Compare search base, RootDSE, PAS, and replication status |
| Searching root domain misses users in another domain tree | DN does not sit under the query's base | Identify the naming context of the second domain tree |
| **Invalid credentials / LDAP result 49** | Wrong bind DN, password, or account policy violation | Verify authentication after TLS succeeds |
| **No such object / LDAP result 32** | Wrong DN or base, or wrong domain DC selected | Check naming context and relative vs. full DN |
| **Insufficient access rights / result 50** | Account lacks read/write permission for the attribute | Inspect ACLs and specific permissions |
| LDAP update succeeded but GC still returns stale data | Replication lag | Re-read from the domain DC and monitor replication |
| Query returns too many results or hits limits | Broad search scope, size/time limits, or paging needed | Narrow filter, limit results, use server-supported paging |

**Note on result size limits:** AD enforces search limits and range retrieval mechanisms for large multi-valued attributes such as **member**. Switching to the GC does not eliminate size/paging limits, nor does it turn a large membership list into complete immediate data.

## 12. Integration Testing with AD DS

To test these differences properly, use a **test forest** containing at least a root domain and a child domain, a non-GC DC (if possible), and a GC-enabled DC. Prepare a least-privilege read account, sample data in both domains, and trusted TLS certificates.

| Test Case | Action | Result to Demonstrate |
| --- | --- | --- |
| Domain LDAP 636 | Search for users in the DC's domain | Returns readable data for that domain |
| GC 3269 | Search for a child-domain user via GC | Returns the object if base/filter and PAS match |
| PAS | Compare an attribute in the PAS vs. one outside the PAS in another domain | GC may omit non-replicated fields; domain DC returns them if permitted |
| Restricted Base DN | Use a base only within the root domain | Results follow DN scope, not automatically forest-wide |
| Multi-tree forest | Query a domain tree with a different suffix | Must select the matching naming context to cover that tree |
| Writing to child domain | Use a child domain DC on 636 | Operations are governed by the child domain's schema/ACLs |
| Replication lag | Write then immediately inspect on DC and GC | Temporary divergence may be observed; do not assume write failure solely from GC |
| Reading membership | Compare GC vs. domain DC queries | Understand group scope/nesting limits and effective permissions |
| TLS | Use an untrusted CA certificate or wrong SAN | Connections on 636/3269 fail securely |
| Wrong GC endpoint | Call 3269 on a server without GC | Connection/configuration error is logged and handled |
| Referral | Query outside the naming context on domain LDAP | Application handles referrals per policy without connecting to unauthorized endpoints |
| Password/ACL | Use an account with wrong password or missing permissions | Distinguish bind errors from authorization errors |

In Java tests, use a **real Spring LDAP ContextSource** and **LdapTemplate** to issue requests. Plain mock repositories cannot verify PAS, replication, GC ports, hostname verification, or LDAP referrals. Test logs should record **endpoint used, base DN, filter, requested attributes, timestamp, and domain**; never log passwords or sensitive data.

### 12.1. Small Repeatable Test Procedure

1. Verify DNS/SRV and RootDSE of both the GC and domain DC.
2. Create or seed one user in the root domain and one in the child domain; record their full DNs.
3. Query both users through **GC 3269** requesting attributes in the PAS.
4. Query the child-domain user through **child DC 636** to retrieve additional attributes.
5. Compare results, especially for custom attributes and immediately after updates.
6. Test an invalid SAN/CA in the test environment to confirm the client does not bypass TLS validation.
7. Verify application code never writes through the GC, never blindly follows referrals, and enforces timeouts and result limits.

Only use authorized test directories; changes to schema/PAS and AD permissions can impact the entire forest, so never run exercises against production.

## 13. Common Misconceptions

**"Port 3269 is a newer LDAP version than 636."** False. Both use LDAP over TLS; **3269** targets the **Global Catalog**, while **636** targets standard LDAP on a domain controller.

**"The GC contains every attribute from every domain."** False. The GC contains a full replica of its own domain and partial replicas of other domains according to the **PAS**.

**"Selecting the GC always finds every user across the forest with a single base."** False. Base DN, domain tree, filter, PAS, and replication still determine results.

**"If you can read a user in another domain via GC, you can also write via GC."** False as an application design. Write operations must target a domain DC with appropriate permissions and full data.

**"Port 3268 is always secure because it belongs to Active Directory."** False. Port 3268 is unencrypted GC LDAP; if the connection requires TLS, use an appropriate TLS mechanism—typically **3269**—and verify the certificate/hostname.

**"@Entry or a Spring Data LDAP repository automatically detects when to switch to the GC."** False. Repositories use whichever **ContextSource** the application configures; query behavior and returned data depend on that endpoint.

**"An attribute missing from a GC result means the attribute was deleted."** You cannot draw that conclusion without checking PAS, ACLs, replication, and the source DC.

## 14. Summary and Self-Practice Exercises

Choose between **LDAP 389/636** and **Global Catalog 3268/3269** based on **access purpose and data scope**, not port numbers alone. In practice, **636** is suited for reading/writing to a domain DC over TLS, while **3269** is suited for many forest-wide lookup needs over TLS. Because the GC stores partial replicas from other domains, it does not guarantee every attribute or authorization relationship is available. Spring Data LDAP and LdapTemplate consume whatever the endpoint provides, so applications must configure **ContextSource, base DN, filters, PAS, TLS, and ACLs** accurately.

**Exercises:**

1. Diagram a forest with a root domain and two child domains. Mark DCs with GC and DCs without GC; label ports **389, 636, 3268, and 3269**.
2. A user in a child domain does not appear when querying the root domain's DC. List the verification steps and explain how the GC can help locate that user.
3. Use RootDSE to obtain **schemaNamingContext** and inspect the **isMemberOfPartialAttributeSet** flag on a custom attribute. Explain the impact when the attribute is not in the PAS.
4. Build a Spring LDAP service using **gcTemplate** to find a UPN and then **domainTemplate** to read the full profile. Ensure domain-based routing and never take server URLs from user input.
5. After updating **displayName** on a domain DC, the GC still returns the old value. Explain how to verify replication and satisfy read-your-writes requirements.
6. Why can reading only **memberOf** from the GC be insufficient for authorization decisions? What additional sources/groups must be checked?
7. Explain the differences between **GC 3268**, **GC 3269**, and **LDAP 636**, particularly when using password-based binds.

### References

- [Microsoft Learn — Global Catalog](https://learn.microsoft.com/en-us/windows/win32/ad/global-catalog) — purpose and contents of the Global Catalog in AD DS.
- [Microsoft Learn — Searching in the Global Catalog](https://learn.microsoft.com/en-us/windows/win32/ad/searching-in-the-global-catalog) — searching against the GC.
- [Microsoft Learn — Active Directory Domain Services](https://learn.microsoft.com/en-us/windows/win32/ad/active-directory-domain-services) — foundational documentation on AD DS organization and services.
- [Spring LDAP Reference](https://docs.spring.io/spring-ldap/reference/) — ContextSource, LdapTemplate, LDAP queries, and TLS connections.
- [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/) — repositories and mapping LDAP entries to Java.
