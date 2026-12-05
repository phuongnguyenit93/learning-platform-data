# Aliases, Referrals, and the Difference Between Local Data and Referenced Data

When searching for an employee in an LDAP directory, an application can encounter three situations: **a real entry located directly inside the data region being queried**, **an alias pointing to another entry**, or **the server returning a referral indicating where to continue the request**. All three might seem like "looking elsewhere", yet their meanings, returned results, and client responsibilities are completely different.

In Spring LDAP, confusing these situations can cause `LdapTemplate` to return unexpected data, miss results, contact the wrong server, or trigger hard-to-diagnose referral errors. This lesson belongs to the **LDAP Foundations** section, helping you identify aliases and referrals, distinguish direct data from referenced data, and design safe queries before moving on to configuring `ContextSource`, authentication, TLS, pooling, and testing.

## 1. Starting from Entries and Naming Contexts

Each LDAP entry has a **Distinguished Name (DN)** identifying its location in the **Directory Information Tree (DIT)**. For example:

~~~text
dc=example,dc=org
├── ou=people
│   └── uid=linh                  (real user entry)
├── ou=shortcuts
│   └── cn=contact-linh          (alias to uid=linh)
└── ou=partners                  (reference point to another data region)
~~~

In this illustrative scenario:

- `uid=linh,ou=people,dc=example,dc=org` directly holds attributes such as `uid`, `cn`, and `mail`; it is a **real data entry**.
- `cn=contact-linh,ou=shortcuts,dc=example,dc=org` has its own DN but carries information **pointing to another DN**; it is an **alias entry**.
- `ou=partners,dc=example,dc=org` may be configured by the LDAP server administrator to direct queries to another naming context via a **referral**.

A **naming context** (also called a naming partition or suffix depending on the implementation) is a portion of the directory tree served by a server as an authoritative namespace. Two suffixes may reside on the same server or on different servers. Therefore, **"local" means data managed by the server currently handling the query**, not necessarily a single physical database.

| Situation | Nature | Data Visible to Client |
| --- | --- | --- |
| Real entry | Object attributes stored and served in the directory | The entry and attributes permitted for reading |
| Alias | An entry with its own DN containing `aliasedObjectName` as the target DN | The alias or the target entry, **depending on dereference policy** |
| Referral | Reference information pointing to another LDAP location that can handle the request | Referral/LDAP URL, or subsequent results if the client actively follows the referral |

**Key distinction:** An alias represents an **alternative name** for an object in the LDAP naming system; a referral indicates **where to continue processing the request**. Neither means copying the target entry's contents into the pointing location.

## 2. Alias: An Alternative Name for an Entry

### 2.1. Structure of an Alias Entry

LDAP provides the `alias` object class together with the required `aliasedObjectName` attribute to store the DN of the referenced object. Illustrative LDIF example:

~~~ldif
dn: uid=linh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: linh
cn: Linh Nguyen
sn: Nguyen
mail: linh@example.org

dn: cn=contact-linh,ou=shortcuts,dc=example,dc=org
objectClass: top
objectClass: alias
objectClass: extensibleObject
cn: contact-linh
aliasedObjectName: uid=linh,ou=people,dc=example,dc=org
~~~

Here:

- The DN `cn=contact-linh,ou=shortcuts,dc=example,dc=org` identifies **the alias itself**.
- The `aliasedObjectName` attribute holds the **target DN**, `uid=linh,ou=people,dc=example,dc=org`.
- The name `contact-linh` is simply a convenient access point; updating `mail` on the target entry does not require "synchronizing" a copy of `mail` onto the alias.

The example assumes parent entries `dc=example,dc=org`, `ou=people`, and `ou=shortcuts` already exist. `extensibleObject` is used to illustrate attaching `cn` to the alias; real servers may enforce specific schema rules or restrictions on aliases. Not every LDAP product supports alias entries to the same extent.

**An alias is not another user record.** Do not count an alias as a separate account, apply separate account policies to an alias, or assume the target's attributes are already present on the alias when not dereferencing.

### 2.2. How Does Alias Dereferencing Change Search Results?

When issuing an LDAP `SearchRequest`, a client can pass a **derefAliases** policy. The four standard values are:

| LDAP Option | Value | Meaning |
| --- | --- | --- |
| `neverDerefAliases` | `0` | Do not automatically resolve aliases while searching |
| `derefInSearching` | `1` | Resolve aliases encountered while traversing the result set |
| `derefFindingBaseObj` | `2` | Resolve an alias if the search's **base DN** itself is an alias |
| `derefAlways` | `3` | Resolve aliases both at the base and while traversing search results |

Two aspects must be separated:

1. **Base object**: at which DN does the client start the search? If the base itself is an alias, `derefFindingBaseObj` affects resolving the target base.
2. **Entries encountered during traversal**: when searching under a branch containing aliases, `derefInSearching` affects whether the server follows through to the target instead of treating the alias as a regular entry.

Illustrative search query:

~~~text
Search base: ou=shortcuts,dc=example,dc=org
Scope:       ONELEVEL
Filter:      (objectClass=*)
derefAliases: neverDerefAliases
~~~

With dereferencing disabled, a matching result may be the **alias entry** `cn=contact-linh,...`, containing `aliasedObjectName` without automatically surfacing the employee's `mail`. If dereferencing during search is enabled, the server may follow through to `uid=linh,ou=people,...` and return the **target's** DN and attributes subject to search rules, access permissions, and server implementation.

Exact results also depend on whether the server supports dereferencing, the search scope, ACLs, and whether the alias is valid. An alias does not guarantee the client will always receive exactly one result or bypass namespace boundaries.

### 2.3. Situations Requiring Caution

- **Target missing or inaccessible:** dereferencing can fail; do not assume an alias remains valid after the target entry is deleted or moved to a new DN.
- **Reference loops:** circular aliases or invalid structures can cause errors; the server is responsible for enforcing related constraints and limits.
- **Access permissions:** permission to read an alias does not mean permission to read sensitive attributes on the target entry. ACLs still apply.
- **Target DN changes:** if administrative processes do not maintain references, `aliasedObjectName` can become stale.
- **Product differences:** some servers do not implement aliases the same way OpenLDAP does; do not make assumptions solely from product names or object classes.

The LDAP protocol defines error codes such as `aliasProblem (33)` and `aliasDereferencingProblem (36)`. The exact meaning of an error and the exception type received by the application depend on the operation, server, and Java library layer in use.

## 3. Referral: Information Pointing Where to Continue Access

### 3.1. A Referral Is Not an Alias

Suppose LDAP server `directory.example.org` serves `dc=example,dc=org`, while partner data is managed under `dc=partner,dc=example` at `directory.partner.example`. The first server may return a **referral** when a client queries a data region outside its responsibility.

A referral can contain an LDAP URL, for example:

~~~text
ldap://directory.partner.example/ou=people,dc=partner,dc=example
~~~

The URL specifies the **referenced LDAP endpoint and DN**. An LDAP URL may also express attribute lists, scope, filter, or extensions depending on the case. The example uses `ldap://` only to clarify syntax; **never automatically transmit passwords or sensitive data over unencrypted connections** in real deployments.

Referrals can appear in two common forms at the protocol level:

1. **`referral` result code (10):** the LDAP server indicates the request must be handled elsewhere and provides referral URLs.
2. **`SearchResultReference`:** during a search operation, the server may return references for the client to continue searching in another region alongside locally found entries.

These are parts of the **protocol response**, not the same data type as a regular `SearchResultEntry`. A query may return several local entries **and** encounter a referral for another branch; do not interpret a referral as "no data".

### 3.2. Referral Entries in the Directory

Some directory services allow storing a **referral entry** to represent a referenced location. Illustrative example, subject to server/schema support:

~~~ldif
dn: ou=partners,dc=example,dc=org
objectClass: top
objectClass: referral
objectClass: extensibleObject
ou: partners
ref: ldap://directory.partner.example/ou=people,dc=partner,dc=example
~~~

The `ref` attribute holds the URL of the referred target. On servers supporting referral entries, when a client accesses that area, the server may issue a referral instead of returning the `objectClass=referral` entry as ordinary data. To administer and read the referral entry itself, a mechanism like the **ManageDsaIT control** (if supported by the server) may be needed instead of a regular search.

**Do not equate referral entries with all `SearchResultReference` responses**: protocol-level referrals can be generated from naming-context configuration or server policy, even when the client does not see an LDIF referral entry like the illustration.

### 3.3. What Does Referral Chasing Mean?

A client receiving a referral can choose to:

- **Not follow:** report that the result contains a referral, retain the URL for routing/troubleshooting, and return an explicit status.
- **Follow with controls:** validate the URL and trust policy, connect to the referred endpoint, re-execute the necessary operation, and aggregate results appropriately.
- **Follow automatically via the LDAP provider:** let the library handle part of the workflow, while still accounting for authentication, TLS, loops, and error handling policies.

Chasing a referral triggers **new network requests**. The target server may have different certificates, service accounts, ACLs, schemas, query limits, and security policies. **Never blindly reuse the origin server's credentials against any arbitrary server listed in a referral.** You need a trusted destination allowlist, TLS verification, hop/depth limits, timeouts, and loop-handling safeguards.

A referral does not have to point to a different physical server; it can point to another naming context within the same infrastructure. The crucial point is that **the responding server does not directly return that data as a local entry for the current request**.

## 4. Comparing the Three Result Types with an Example

Suppose there are two internal branches and one partner branch:

~~~mermaid
flowchart LR
    C["Spring LDAP Application"] -->|"Search ou=people"| S["LDAP server A"]
    S -->|"SearchResultEntry: uid=linh"| C
    C -->|"Search ou=shortcuts"| S
    A["Alias: cn=contact-linh"] -.->|"aliasedObjectName"| P["Real entry: uid=linh"]
    S --> A
    S --> P
    C -->|"Search ou=partners"| S
    S -.->|"Referral: LDAP URL"| C
    C -.->|"Only if policy permits"| B["LDAP server / naming context B"]
~~~

| Question | Local Data | Alias | Referral |
| --- | --- | --- | --- |
| What is being read? | Attributes of the entry returned directly | Alias entry or target entry depending on dereferencing | URL/instruction to continue querying, or data from the followed endpoint |
| Is there a DN at the searched branch? | Yes, the real entry's DN | Yes, the alias's own DN | There may be a referral entry, though clients typically see protocol references |
| Does it create a duplicate copy of the object? | Not applicable | No | No |
| Does it require connecting to another server? | No, because the entry itself is served by the server | Not a function of an alias | Possibly, depending on the URL and where the naming context lives |
| Is it governed by ACLs? | Yes | Yes, on the alias and/or target per server rules | Yes, at both the origin and target when the client continues |
| What must the client decide? | Filter, attributes, and scope | Whether to dereference, and whether to read alias or target | Whether to chase the referral, where to go, and with which credentials |

**Example: "seeing a DN" does not mean "having the data":** If a search result only provides `aliasedObjectName`, you are not guaranteed to have read `mail` from the target DN. If the result is a referral URL, you have not received any target entry at all. Only when the server returns a `SearchResultEntry` containing readable attributes does the application actually have the needed data.

## 5. Search Scope, Filters, and DNs Combined with Aliases/Referrals

An LDAP search is minimally defined by **base DN**, **scope**, **filter**, and **requested attributes**, along with additional settings such as **derefAliases**, timeouts, and result limits.

~~~text
Base DN:       dc=example,dc=org
Scope:         SUBTREE
Filter:        (&(objectClass=inetOrgPerson)(uid=linh))
Attributes:    uid, cn, mail
Deref aliases: neverDerefAliases (illustrative)
~~~

With dereferencing disabled, the filter only matches entries satisfying the condition; an alias using `objectClass=alias` does not automatically turn into an `inetOrgPerson`. Enabling dereferencing can cause the search to evaluate the target object. If there is a referral to another branch, the client still has to decide whether to query there; merely changing `derefAliases` **does not** enable referral chasing.

Several design principles:

1. **Limit the base DN and scope** to what is needed; do not search the entire tree when only `ou=people` is required.
2. **Use a filter builder** to construct conditions from user input, preventing LDAP injection; filter escaping differs from DN escaping.
3. **Do not equate an alias DN with a real user's DN** when building reference keys or authorization checks.
4. **Aggregate results across multiple servers** only after establishing identity, uniqueness, read permissions, and source precedence.
5. **Distinguish missing data from data that could not be fetched** due to referrals, ACLs, timeouts, or network errors.

## 6. How Should This Be Handled in Spring LDAP?

### 6.1. `LdapTemplate` Queries Entries, but Does Not Decide Referral Policy for You

The following Java example searches for an account under the people branch, using `LdapQueryBuilder` to build the filter instead of string concatenation:

~~~java
import java.util.List;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

public class EmployeeDirectoryReader {
    private final LdapTemplate ldapTemplate;

    public EmployeeDirectoryReader(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<Employee> findByUid(String uid) {
        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .searchScope(SearchScope.SUBTREE)
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid);

        return ldapTemplate.search(query, (AttributesMapper<Employee>) attrs ->
                new Employee(
                        (String) attrs.get("uid").get(),
                        (String) attrs.get("cn").get()));
    }

    public record Employee(String uid, String name) {}
}
~~~

The example assumes `ContextSource` already sets base DN `dc=example,dc=org`, so `ou=people` in the query is a **relative** DN. `AttributesMapper` only maps attributes that are returned and permitted for reading. In production code, handle missing attributes, multiple matching results, DN rules, and server exceptions.

This code **does not automatically set the alias dereference mode**, **does not automatically ensure referrals are followed safely**, and does not perform user authentication. Access behavior depends on `ContextSource`, the LDAP provider, the corresponding `SearchControls`/request, and server configuration.

### 6.2. Two Configuration Groups to Reason About Separately

| Group | Meaning | Example in LDAP/JNDI |
| --- | --- | --- |
| **Alias dereference** | Are aliases resolved when locating the base and/or while traversing the search? | LDAP search `derefAliases`; with the JNDI LDAP provider, this can be configured via `java.naming.ldap.derefAliases` with values such as `never`, `searching`, `finding`, `always` |
| **Referral handling** | Should the client ignore referrals, follow them automatically, or surface them for the application to handle? | JNDI `Context.REFERRAL` (`java.naming.referral`) commonly takes `ignore`, `follow`, `throw` |

These are **two separate policies**. Defaults and exact support vary by JDK/LDAP provider, Spring LDAP version, and server. When configuring `LdapContextSource`, consult the documentation for the exact version in use and verify with integration tests; never copy a property value from JNDI into Spring without confirming how configuration properties are passed.

With JNDI, `throw` on referrals can cause the provider to raise an exception that must be handled intentionally. `follow` can issue queries to other servers. `ignore` should not be interpreted as "all data was retrieved completely"; some situations still produce a **partial result**. Spring LDAP normally translates JNDI exceptions into Spring's LDAP data-access exception hierarchy, so do not assume `javax.naming.ReferralException` always propagates raw to the service layer.

**Do not enable `LdapTemplate#setIgnorePartialResultException(true)` merely to silence errors.** Depending on the system, that setting can hide incomplete results. Use it only when you understand the exact server behavior and accept skipping unreachable portions of data.

### 6.3. Choosing a Practical Policy

For applications that only need internal users from a trusted suffix, a straightforward and controllable approach is usually:

- Configure `LdapContextSource` pointing to a trusted server over **LDAPS or StartTLS**; verify the hostname and TLS certificate.
- Use a least-privilege bind account, retrieve secrets from a secure configuration store, and never place credentials in source code or logs.
- Choose a base DN bounded to the data region you actually manage; decide explicitly whether aliases are used.
- When encountering a referral, follow it only if the application requires data from another suffix **and** enforces destination allowlisting, TLS checks, credentials policy, timeouts, and hop limits.
- Return distinct states for "entry not found", "access denied", "unhandled referral present", and "connection error", avoiding collapsing all of them into an empty list.

Spring LDAP utilities such as `LdapClient` or LDAP ODM make writing operations and mapping data cleaner, yet **do not eliminate** protocol-level decisions around aliases, referrals, ACLs, and TLS.

## 7. Diagnosing Issues When Querying References

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Search under `ou=shortcuts` returns the alias without `mail` | Alias was not dereferenced | Check `derefAliases`, filter, schema, and target DN |
| Search returns a different DN than the starting branch | Alias was dereferenced | Log the actual returned DN and compare with `aliasedObjectName` |
| Local results are returned, but staff from another branch are missing | Referral / search reference was not processed | Check response result codes/references, naming contexts, and referral policy |
| Client hits a referral / partial result error | Provider reports an unfollowed reference or partial result | Check `Context.REFERRAL`, sanitized logs, and server traces |
| Can read the alias, but cannot read the target entry | ACL on target entry, wrong DN, or missing target | Check using the application's bind account and per-entry permissions |
| Referral leads to TLS or timeout errors | Target endpoint differs in certificates, connectivity, firewall, or DNS | Verify host, CA, timeout, and allowlisted servers |
| Query loops across multiple referrals | Circular referral configuration or missing hop limit | Enforce hop/time limits and inspect suffix configuration |

Do not write full referral URLs or sensitive DNs into public logs if they expose internal organizational structure. LDAP error codes are helpful for diagnosis, but avoid leaking system details to end users.

## 8. Practice and Testing

**Scenario:** You have a test LDAP server supporting aliases and referrals. Set up `ou=people`, `ou=shortcuts`, a real user entry `uid=linh`, and an alias `cn=contact-linh`. If the server supports referral entries, also configure `ou=partners` pointing to a second test LDAP service.

Perform targeted checks:

1. **Read the real entry:** search `uid=linh` under `ou=people`, requesting `uid`, `cn`, and `mail`; record the returned DN.
2. **Read the alias without dereferencing:** search the `ou=shortcuts` branch, observe the alias and `aliasedObjectName`; do not assume the alias contains email addresses.
3. **Enable dereferencing in the search:** repeat the query with the appropriate policy, compare the resulting DN and attributes, and note your server's specific behavior.
4. **Modify or delete the target entry in the test environment:** observe the impact on the alias and error codes when dereferencing; restore the test data afterward.
5. **Test referrals:** query `ou=partners` with a non-following policy, then test controlled following to a trusted test endpoint; compare results and errors.
6. **Verify security controls:** reject referrals to hosts outside the allowlist; reject invalid TLS channels; confirm credentials are not leaked.
7. **Verify permissions and errors:** use an account lacking read permission on the target entry, trigger a controlled timeout, and ensure the application does not return "not found" for every failure.

Not every embedded LDAP server used in tests supports referral entries or full alias dereferencing. When verifying production server behavior, run integration tests against **the exact server product and schema** in an isolated environment rather than drawing conclusions solely from a mocked `LdapTemplate`.

### Self-Assessment Questions

**Question 1:** Alias `cn=contact-linh` points to `uid=linh`. When reading the alias with dereferencing disabled, are you guaranteed to receive Linh's `mail`?

**Answer:** No. The client may receive the alias itself and `aliasedObjectName`; `mail` is only obtained when accessing the target entry under an appropriate policy.

**Question 2:** The server returns an LDAP referral URL pointing to another server. Is this proof that the user has already been authenticated?

**Answer:** No. A referral only supplies a reference address for the query. Authentication via LDAP bind or an IdP mechanism is a separate concern; never forward passwords to an untrusted referral target.

**Question 3:** Does enabling `derefAlways` automatically follow referrals?

**Answer:** No. `derefAliases` governs alias resolution, whereas referral policy governs how the client handles references to other locations.

**Question 4:** Why should you distinguish "no results" from "partial result"?

**Answer:** Because a partial result may mean **there are still unreached data regions** due to referrals, ACLs, or access errors; returning an empty list as if it were a complete result can cause the application to make decisions based on incomplete information.

When designing a Spring LDAP application, start by asking: **"Am I reading the entry at this DN, dereferencing an alias to read another DN, or receiving a referral to decide whether to continue querying elsewhere?"** That answer determines your search configuration, how results are interpreted, and your connection trust boundaries.
