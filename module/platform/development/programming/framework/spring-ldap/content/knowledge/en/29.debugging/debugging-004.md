# Checking When Returned Attributes Differ from Requested Attributes in Spring LDAP

You find an entry with `LdapTemplate`, yet `attrs.get("mail")` returns `null` even though the filter used the email; or the application receives `cn` and `uid` while missing `modifyTimestamp`. This is not necessarily a mapper bug. In LDAP, the **search condition**, the **list of attributes requested**, the **data that actually exists**, and **permission to read that data** are four independent factors.

This debugging lesson explains how to determine exactly which attributes were requested, which attributes the server actually returned, and why they differ in Spring LDAP. We will use `LdapTemplate`, `LdapQueryBuilder`, `SearchControls`, and `ldapsearch` to isolate the cause; the same principles are also helpful when working with `LdapClient`, `ContextMapper`, or ODM.

## 1. Distinguishing the Filter, Requested Attribute List, and Returned Set

Suppose the server holds a test entry:

```text
dn: uid=lan,ou=people,dc=example,dc=com
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen
mail: lan@example.test
description: Demo account
modifyTimestamp: 20261127090000Z
```

The `modifyTimestamp` value in the example represents an **operational attribute** managed by the server; readability of this attribute depends on the implementation and the bind account's permissions.

Two parts of an LDAP query serve different purposes:

- **Filter** `(&(objectClass=inetOrgPerson)(uid=lan))` selects entries matching the condition.
- **Requested attributes** such as `cn`, `mail` decide which attributes the client wants the server to return for each selected entry.

A query can find an entry because `uid=lan`, yet the response **does not contain `uid`** if only `cn` and `mail` were requested. Conversely, including `mail` in the requested list **does not produce `mail`** if the entry lacks the attribute or the account is not permitted to read it.

```mermaid
flowchart TD
    A[Base DN + search scope] --> B[Candidate entries considered]
    C[LDAP filter] --> D[Matching entries]
    B --> D
    D --> E[Requested attributes]
    E --> F{Attribute exists and is readable?}
    F -->|Yes| G[Attribute appears in result]
    F -->|No| H[Attribute may be missing from result]
    G --> I[AttributesMapper / ContextMapper / ODM]
    H --> I
```

**Separate two questions when debugging:**

1. *Did any entry match the query?* Check the returned entry count with a simple mapper.
2. *Does that entry contain the attributes the code needs?* Inspect response attributes and mapping, rather than inferring from the filter.

## 2. How Attributes Are Requested in LDAP and JNDI

LDAP allows the client to specify the set of attributes it wants to receive. Common special values:

| Request List | Meaning in LDAP | Debugging Notes |
|---|---|---|
| No list specified (search default) | Usually returns **user attributes** | Does not include all operational attributes by default. |
| `cn`, `mail` | Requests those two attributes explicitly | If only one field appears, check schema, data, and ACLs. |
| `*` | Requests all returnable **user attributes** | Can produce large responses and expose extra data; use on a test server. |
| `+` | Requests all returnable **operational attributes** as supported by the server | Defined by RFC 3673; not all servers support it identically. |
| `*` together with `+` | Requests both user and operational attributes | Use for verification in controlled environments, not by default in production. |
| `1.1` | Indicates **no attributes requested** when used alone | The DN may still appear; when combined with other attribute names, handling rules differ. |

In JNDI, `SearchControls#setReturningAttributes(String[])` has distinct states to tell apart:

```java
import javax.naming.directory.SearchControls;

SearchControls controls = new SearchControls();

// null: no attribute subset specified; typically retrieves user attributes.
controls.setReturningAttributes(null);

// Empty array: requests the entry only, no attributes.
controls.setReturningAttributes(new String[0]);

// Requests only two specific attributes.
controls.setReturningAttributes(new String[] {"cn", "mail"});

// Special selector syntax depending on server support.
controls.setReturningAttributes(new String[] {"*", "+"});
```

Do not confuse `new String[0]` with `null`: they have different meanings. In addition, `SearchControls` also holds `searchScope`, entry count limits, time limits, and other options; if the search returns no entries, changing the attribute list will not fix an incorrect filter or scope.

Some attribute names are represented by the server under another name or with **options**, such as `userCertificate;binary` or `cn;lang-vi`. LDAP attribute names are inherently case-insensitive; when comparing metadata, handle attribute descriptions according to schema/options rather than doing naive exact string matching.

## 3. Spring LDAP Example: Seeing the Exact Request and Response

Suppose `ContextSource` is configured with base `dc=example,dc=com`, and entry `uid=lan` is a direct child of `ou=people`. In `LdapQueryBuilder`, `.base("ou=people")` is the **relative** base with respect to `ContextSource.base`.

The following code requests specifically `cn` and `mail`, then returns the **presence/absence status** of the attributes. The mapper does not write usernames, emails, or private values into logs.

```java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

record AttributePresence(boolean hasCn, boolean hasMail, boolean hasUid) {}

public final class AttributeProbe {
    private final LdapTemplate ldapTemplate;

    public AttributeProbe(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<AttributePresence> inspect(String uid) {
        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .searchScope(SearchScope.ONELEVEL)
                .attributes("cn", "mail")
                .where("uid").is(uid);

        return ldapTemplate.search(
                query,
                (AttributesMapper<AttributePresence>) attrs ->
                        new AttributePresence(
                                attrs.get("cn") != null,
                                attrs.get("mail") != null,
                                attrs.get("uid") != null));
    }
}
```

For an entry with sufficient read permissions, the test is expected to yield:

```text
Entry count: 1
hasCn  = true
hasMail = true
hasUid = false  // uid is used in the filter, but NOT requested to be returned.
```

If `hasMail=false`, do not immediately conclude the mapper is broken: the attribute might not exist, might be hidden by an ACL, might have a different name/option, or the server might omit it due to specific configuration. If the entry count is **0**, the mapper was not called; go back and check base, scope, filter, and bind identity first.

**API Note:** `LdapQueryBuilder.searchScope(...)` uses the `SearchScope.ONELEVEL`/`SUBTREE` enum. When using the `LdapTemplate.search(...)` overload that accepts a `SearchControls` object, scope uses JNDI constants such as `SearchControls.ONELEVEL_SCOPE`. The two scope types differ in API but describe the same search scope.

## 4. Testing with `SearchControls` to Rule Out Builder Bugs

When suspecting the `LdapQuery` builder, you can construct `SearchControls` directly with **synthetic, constant** data in a test environment:

```java
import java.util.List;
import javax.naming.directory.SearchControls;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;

SearchControls controls = new SearchControls();
controls.setSearchScope(SearchControls.ONELEVEL_SCOPE);
controls.setReturningAttributes(new String[] {"uid", "cn", "mail"});

List<Boolean> found = ldapTemplate.search(
        "ou=people",        // Relative to ContextSource.base
        "(uid=lan)",        // Test constant; do not concatenate user input
        controls,
        (AttributesMapper<Boolean>) attrs ->
                attrs.get("uid") != null && attrs.get("cn") != null);
```

This check returns a `Boolean` per entry, so `found.size()` gives the entry count while `found.get(0)` (if present) shows whether both expected attributes appear together. It helps separate **the set of entries found** from **the attributes received**. In production code, use the builder/`Filter` to escape user-provided values, avoiding manual LDAP filter concatenation.

If the two approaches return different attributes, compare all parameters: base, filter, scope, `returningAttributes`, referrals, size/time limits, and bind identity. Changing the mapper can alter the Java result, but a mapper cannot conjure an attribute the LDAP server never sent.

## 5. Identifying Which Attributes Were Actually Returned

Sometimes you want to know the **names** of the received attributes, rather than checking only known names. In a test environment, `Attributes.getIDs()` can list the attribute IDs provided by JNDI.

```java
import java.util.LinkedHashSet;
import java.util.Set;
import javax.naming.NamingEnumeration;
import javax.naming.directory.Attributes;

public static Set<String> attributeIds(Attributes attributes)
        throws javax.naming.NamingException {
    Set<String> ids = new LinkedHashSet<>();

    NamingEnumeration<String> names = attributes.getIDs();
    try {
        while (names.hasMore()) {
            ids.add(names.next());
        }
    } finally {
        names.close();
    }

    return ids;
}
```

This helper returns the set of **attribute names**, containing no values. Still, in production, even custom attribute names, field counts, or the presence of a sensitive field can disclose information. It is better to log status against an allowlisted set of names, such as `expectedCn=true`, `returnedCn=false`, or compare inside an integration test and assert the result. Avoid printing the full `Attributes` object, whole entries, DNs, or filters containing real data.

To diagnose an entry, use a comparison like:

```text
requested: cn, mail, uid
returned : cn, uid
missing  : mail
extra    : (none)
```

"Missing" here means **absent from the response**, not proof that the original entry lacks the attribute. "Extra" also requires checking whether the client actually sent only the intended list or used a wildcard/`null`. Some mapping libraries may add technical attributes to the request; verify the effective request before concluding the server returned unrequested data.

## 6. Cross-Checking with `ldapsearch` Using the Same Account

If the application is missing `mail`, run an independent query against the same LDAP server. In the example below, the base DN is the **full DN** (unlike the relative base in `LdapTemplate`):

```bash
ldapsearch -LLL -x \
  -H ldaps://ldap.example.com:636 \
  -D "uid=reader,ou=system,dc=example,dc=com" -W \
  -b "ou=people,dc=example,dc=com" \
  -s one "(uid=lan)" cn mail uid
```

`-W` prompts for the password interactively; do not put passwords into shell history. Use LDAPS with proper server certificate and CA validation. Only run against data and accounts you are authorized to inspect.

To explore the difference between user and operational attributes, you can run against a test directory:

```bash
# User attributes (subject to bind identity permissions)
ldapsearch -LLL -x -H ldaps://ldap.example.com:636 \
  -D "uid=reader,ou=system,dc=example,dc=com" -W \
  -b "uid=lan,ou=people,dc=example,dc=com" \
  -s base "(objectClass=*)" "*"

# Request a specific operational attribute
ldapsearch -LLL -x -H ldaps://ldap.example.com:636 \
  -D "uid=reader,ou=system,dc=example,dc=com" -W \
  -b "uid=lan,ou=people,dc=example,dc=com" \
  -s base "(objectClass=*)" modifyTimestamp
```

If `ldapsearch` and the application hit the exact same server with the same bind identity, DN, scope, and attribute selection yet return different results, inspect referrals, schema, ACLs, and client behavior. Do not compare an `ldapsearch` command bound as an administrator account against an application using a read-only account: the permission difference alone can explain the entire discrepancy.

## 7. Common Reasons Request Differs from Response

| Symptom | Possibility to Check | Useful Check |
|---|---|---|
| Entry returned, but mapper sees `null` for `mail` | Entry lacks `mail`, restricted read permission, requested list omits `mail` | Request `mail` explicitly on the same entry; compare using the service account. |
| `uid` is in the filter, but absent in mapper | `uid` is not in `returningAttributes` | Add `uid` to the requested list; keep filter and scope unchanged. |
| `modifyTimestamp` missing with default or `*` | Operational attributes are not automatically returned alongside user attributes | Request `modifyTimestamp` or try `+` if the server supports it. |
| Mapper receives no attributes despite finding entry | `new String[0]`, `1.1`, or empty returning-attributes setting | Check `SearchControls.getReturningAttributes()` and the actual request. |
| `cn` has a value, but app reports missing | Mapper looks up wrong attribute ID/option, type conversion error, wrong ODM mapping | Check `getIDs()`, schema name, annotations, and data types. |
| Field missing only for certain bind accounts | Different ACL/visibility across identities | Run the same query with two authorized test accounts; compare permission policies. |
| Results differ across LDAP servers/Active Directory | Schema, operational/constructed attribute behavior, provider limits | Confirm directory type, server-specific attributes, and server documentation. |
| Multi-valued attribute loses or returns wrong value | Mapper calls `get()` and ignores other values | Use `Attribute.getAll()`, handle data types and ordering semantics. |
| Entry missing from response | Filter, base DN, scope, or search ACL | Use `Boolean.TRUE` mapper and verify entry count before debugging attributes. |

### 7.1. Schema, Aliases, Options, and Multi-Valued Attributes

Attribute names can have aliases or options; normalize names based on the directory schema and check the actual attribute ID strings when in doubt. In particular, `userCertificate;binary` can be returned with an option; `attrs.get("userCertificate")` is not necessarily equivalent across all providers. Some directories return values as byte arrays instead of strings. Do not call `toString()` on binary data or cast every value to `String`.

For multi-valued attributes, `get()` retrieves only one value; to read all values, iterate over `getAll()` in the mapper and close the `NamingEnumeration` afterward. LDAP does not guarantee business ordering for all multi-valued attributes; if ordering matters, an application-defined rule is required.

### 7.2. Operational and Constructed Attributes

`modifyTimestamp`, `createTimestamp`, or `entryUUID` are common examples, but the set of operational attributes depends on the server. Some attributes are **constructed/computed**, and may only be returned when explicitly requested or only under specific scopes/conditions. Do not assume `*` or `+` guarantees retrieving everything from every server.

Specifically, Microsoft Active Directory has distinct limits when returning **very large multi-valued linked attributes**; the server may send attribute names like `member;range=0-1499` instead of returning a single `member` attribute containing all values at once. The range interval and behavior depend on the server/configuration; if you encounter `;range=...`, implement AD ranged retrieval instead of concluding data was lost. This is specific to AD, not a general rule for all LDAP servers.

### 7.3. ACLs and Empty Results Can Look Alike

ACLs can allow an attribute to be matched in a filter while denying permission to **read its value** in the response; the exact policy depends on the server and rules. Therefore, an entry matching `(uid=lan)` does not prove `uid` will appear in the response. Do not escalate privileges or log sensitive values to "prove" an ACL. Compare using authorized test identities and record presence status in line with least-privilege requirements.

## 8. Recommended Debugging Workflow

1. **Lock down search conditions.** Record endpoint config ID, effective base DN, filter ID, scope, and authorized bind identity. Verify whether the application finds the right entry.
2. **Capture the requested attribute list in code.** Inspect `LdapQueryBuilder.attributes(...)`, `SearchControls.getReturningAttributes()`, wildcards, `null`, or empty arrays; do not guess from the mapper.
3. **Create a safe comparison.** Check the presence of allowlisted attribute names in `Attributes` without logging real values. Distinguish 0 entries from 1 entry with 0 attributes.
4. **Verify with a standalone LDAP client.** Keep server, bind DN, filter, scope, and attribute list identical. Test a missing attribute by requesting it explicitly.
5. **Investigate server/schema/ACLs.** If it is still missing in the standalone client, check whether the entry actually has the field, whether it is a user/operational attribute, read permissions, aliases/options, and provider-specific behavior.
6. **Check mapper/ODM last.** If the response already contains the attribute yet the DTO loses or misreads it, inspect the mapper, data types, null rules, multi-value handling, `@Attribute`/`@Id` annotations, and which fields were requested.

Summary diagram for troubleshooting incidents:

```mermaid
flowchart TD
    A[Mapper reports missing attribute] --> B{Did search return entries?}
    B -->|No| C[Check base, scope, filter, and search permissions]
    B -->|Yes| D{Did request specify attributes?}
    D -->|No| E[Check null, empty, wildcards, and operational]
    D -->|Yes| F{Do response Attributes contain field?}
    F -->|No| G[Check schema, data, ACL, options, server]
    F -->|Yes| H[Check mapper, types, and multi-values]
```

## 9. Hands-On Exercise on a Test Directory

With an entry `uid=lan` containing `uid`, `cn`, `mail` and a bind account authorized to read those fields, run:

| Query | Expected Result and Explanation |
|---|---|
| `filter=(uid=lan)`, request `cn` | Entry found; `cn` present, `uid` should not be expected in response. |
| Same filter, request `cn,uid` | Both `cn` and `uid` readable if permitted. |
| Same filter, request empty array | Still identifies matching entry, but receives no attributes. |
| Same filter, request `modifyTimestamp` | Received only if server provides it and bind account may read it. |
| Same filter, request `mail` under account without `mail` read permission | `mail` may be missing or error returned per server policy; check ACL. |
| Same filter, mapper reads `displayName` while request asks for `cn` | Mapper will not automatically rename `cn` to `displayName` without a mapping rule. |

**Self-check question:** If `attrs.get("mail") == null`, which three pieces of evidence are needed before editing the Java mapper? Hint: one piece of evidence about the **entry**, one about the **requested attributes**, and one about the **actual response under the right bind permissions**.

After testing, record a short diagnostic table like this without filling in PII:

```text
operationId : people.findByUid
baseId      : people
scope       : ONELEVEL
entryCount  : 1
requested   : [cn, mail]
present     : [cn]
missing     : [mail]
nextCheck   : schema / ACL / original entry
```

The crux of this debugging lesson: **finding an entry**, **requesting an attribute**, and **receiving an attribute** are three separate states. In Spring LDAP, confirm `returningAttributes` first, observe the received `Attributes`, and only then inspect `AttributesMapper`, `ContextMapper`, or ODM. This approach fixes the right layer without accidentally broadening read permissions or leaking sensitive directory data into logs.
