# Group Lookup and Mapping to GrantedAuthority

In **Spring Data LDAP**, a Java application can use `LdapRepository` or `LdapTemplate` to read entries in an LDAP directory tree. When combined with **Spring Security**, a very common need arises: after a user logs in successfully via LDAP, the application must know **which groups** they belong to in order to decide which APIs they can call, which admin pages they can view, or which data operations they can perform.

This process involves two independent yet closely related tasks:

1. **Authentication:** verifying the user's identity, typically via an LDAP bind.
2. **Authorization:** finding the groups/permissions of that identity and converting them into `GrantedAuthority` objects that Spring Security can evaluate.

Spring Security LDAP provides **`LdapAuthoritiesPopulator`** and its common implementation **`DefaultLdapAuthoritiesPopulator`** for group lookup. This lesson focuses on reading memberships according to schema, generating authorities under controlled rules, and connecting the result to `hasRole(...)`/`hasAuthority(...)`.

After this lesson, you will be able to:

- Distinguish group entries, member DNs, `member`/`uniqueMember`/`memberUid` attributes, and `GrantedAuthority`.
- Configure `DefaultLdapAuthoritiesPopulator` with `groupSearchBase`, `groupSearchFilter`, `groupRoleAttribute`, and `rolePrefix`.
- Understand the placeholders **`{0}` as the full DN** and **`{1}` as the username** in group search filters.
- Map group names to `ROLE_DEVELOPERS` or `ROLE_ADMINS` and use the proper authorization APIs.
- Distinguish direct groups, nested groups, Active Directory specifics, and POSIX groups.
- Test role results, handle errors/ACLs, prevent privilege escalation, and manage permissions when memberships change.

## 1. LDAP Group and Permission Model in Spring Security

Suppose an LDAP server serves the naming context `dc=example,dc=org`:

```text
dc=example,dc=org
├── ou=people
│   ├── uid=lan
│   └── uid=minh
└── ou=groups
    ├── cn=developers
    └── cn=admins
```

With the `groupOfNames` schema, each group is represented as **a separate entry**. The group entry has a `member` attribute containing the **full DNs** of its members:

```ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Nguyen Thi Lan
sn: Nguyen

dn: uid=minh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: minh
cn: Tran Van Minh
sn: Tran

dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=lan,ou=people,dc=example,dc=org

dn: cn=admins,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: admins
member: uid=minh,ou=people,dc=example,dc=org
```

This LDIF illustrates **user and group data**; it contains no passwords. To test bind authentication, set valid test credentials via your LDAP server's mechanism. Never place real passwords or unprotected `userPassword` values in documentation or source code repositories.

### From LDAP Groups to Application Authorities

```text
User logs in: lan
        │
        ▼
LDAP authentication resolves
full DN = uid=lan,ou=people,dc=example,dc=org
        │
        ▼
Search under ou=groups:
(&(objectClass=groupOfNames)
  (member=uid=lan,ou=people,dc=example,dc=org))
        │
        ▼
Matching group: cn=developers
        │ groupRoleAttribute = cn
        │ rolePrefix = ROLE_
        │ convertToUpperCase = true
        ▼
SimpleGrantedAuthority("ROLE_DEVELOPERS")
        │
        ▼
Authentication.getAuthorities()
        │
        ▼
hasRole("DEVELOPERS") -> allow
hasRole("ADMINS")     -> deny
```

LDAP **does not itself define `ROLE_DEVELOPERS` as a Spring Security permission**. That is how the application chooses to interpret the group name as an authority. The directory is responsible for membership data; the application is responsible for **conversion rules and access-control policies**.

## 2. Distinguishing Authentication, Group Lookup, and Authority

| Layer | Input data | Output | Component |
| --- | --- | --- | --- |
| Authentication | Username, password | Authenticated user, DN/attributes | `LdapAuthenticator`, `BindAuthenticator` |
| Group lookup | Full DN, username | Group entries with matching membership | `LdapAuthoritiesPopulator` |
| Authority mapping | Group name, role attribute | `GrantedAuthority`, e.g., `ROLE_DEVELOPERS` | `DefaultLdapAuthoritiesPopulator` |
| Authority post-processing | Existing `GrantedAuthority` set | Normalized/filtered authority set | `GrantedAuthoritiesMapper` |
| Authorization | `Authentication.getAuthorities()` | Allow/deny request or method | `hasRole`, `hasAuthority`, AuthorizationManager |

**`GrantedAuthority`** is a Spring Security interface, commonly implemented by `SimpleGrantedAuthority`. Its `getAuthority()` returns a string such as `ROLE_DEVELOPERS`, `directory:read`, or `document:approve`.

**`ROLE_` is a convention**, not a default LDAP object class or attribute. Spring Security uses this prefix when calling `hasRole` (unless the application configures a different prefix). Therefore, keep generated authority names consistent with the names checked by your policies.

### 2.1. Successful Login Does Not Grant Every Permission

A user may bind successfully yet **belong to no permitted groups**. In that case, `Authentication` still authenticates the identity, while an endpoint requiring `hasRole("ADMINS")` must deny access.

Never use a privileged "default" role just to work around accounts with no groups. The principle is **deny by default** for sensitive resources.

### 2.2. Does a Spring Data LDAP Repository Replace the Authorities Populator?

No. Repositories read and write LDAP entities like `Person` or `Group`; they **do not automatically turn group query results into Spring Security authorities**. You can build a custom `LdapAuthoritiesPopulator` using a repository/template if your schema is non-standard, but you must still wire that logic into the **authentication provider** and define how permissions are checked.

## 3. Group Schema Determines the Filter to Write

LDAP servers have multiple ways to represent group membership. There is **no single filter** that works across every directory.

| Group type | Membership attribute | Value stored in group | Typical filter |
| --- | --- | --- | --- |
| `groupOfNames` | `member` | Full DN of user or group | `(&(objectClass=groupOfNames)(member={0}))` |
| `groupOfUniqueNames` | `uniqueMember` | DN, optionally with a unique identifier per schema | `(&(objectClass=groupOfUniqueNames)(uniqueMember={0}))` |
| `posixGroup` | `memberUid` | **Username** (not full DN) | `(&(objectClass=posixGroup)(memberUid={1}))` |
| Active Directory `group` | `member` | DN of user/group | `(&(objectClass=group)(member={0}))`, implementation-dependent |
| AD/user `memberOf` | Server-maintained attribute on user | Group DN | May use a dedicated mechanism; not universal |

### 3.1. `groupOfNames`: `member` Holds a DN

For Lan, the `developers` group has:

```ldif
dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: groupOfNames
cn: developers
member: uid=lan,ou=people,dc=example,dc=org
```

The filter `(member={0})` must substitute `{0}` with the **full DN** `uid=lan,ou=people,dc=example,dc=org`, not merely `lan` or `uid=lan`. The server uses the **DN attribute's matching rule** per schema, not standard Java `String` equality.

The `groupOfNames` schema requires at least one `member` value; do not try to create an empty group by removing all members if the directory enforces the standard schema. To support empty groups, use a model/schema permitted by your server.

### 3.2. `groupOfUniqueNames`: `uniqueMember` Has Its Own Rules

`groupOfUniqueNames` uses `uniqueMember` instead of `member`. Many practical setups store only full DNs, though the syntax permits a DN paired with a unique identifier depending on configuration. Inspect the real schema and data rather than simply renaming the filter and assuming identical behavior to `member`.

### 3.3. `posixGroup`: `memberUid` Holds a Username

Example:

```ldif
dn: cn=linux-operators,ou=groups,dc=example,dc=org
objectClass: posixGroup
cn: linux-operators
gidNumber: 2050
memberUid: lan
```

Here the appropriate filter is `(memberUid={1})`, because `memberUid` holds `lan`, not Lan's DN. For POSIX groups, check `gidNumber`/primary group rules: membership represented by the user's primary group attribute might **not be listed in `memberUid`**. If the application treats the primary group as a permission, add dedicated lookup logic instead of assuming one filter covers everything.

### 3.4. Active Directory Specifics

Microsoft Active Directory includes attributes such as `member` and `memberOf`, as well as specialized mechanisms for computing group memberships and nested groups. `memberOf` may omit the **primary group**; some groups may be nested across many levels and resolution depends on group type and scope.

Do not take an OpenLDAP example and assume `memberOf` is maintained and readable on every directory. With AD, choose a query strategy suited to your **domain, schema, global catalog, read permissions, nested groups, and organizational policy**.

## 4. Configuring `DefaultLdapAuthoritiesPopulator`

For `groupOfNames` in our example, Spring Security provides:

```java
org.springframework.security.ldap.userdetails.DefaultLdapAuthoritiesPopulator
```

The `LdapAuthoritiesPopulator` contract:

```java
Collection<? extends GrantedAuthority> getGrantedAuthorities(
        DirContextOperations userData,
        String username);
```

Spring Security calls this interface **after the user has been authenticated** and entry data is available. The populator locates groups by DN and/or username and turns role names into authorities.

### 4.1. Key Configuration Properties

| Setting | Example value | Meaning |
| --- | --- | --- |
| `groupSearchBase` | `ou=groups` | Root DN for searching groups, **relative to the ContextSource's base** |
| `groupSearchFilter` | `(&(objectClass=groupOfNames)(member={0}))` | Selects groups containing the user's DN in `member` |
| `groupRoleAttribute` | `cn` | Attribute name on the group entry converted into a role |
| `rolePrefix` | `ROLE_` | Prefix prepended to the role name |
| `convertToUpperCase` | `true` | Normalizes `developers` to `DEVELOPERS` |
| `searchSubtree` | `false` | Searches only **direct children** under `ou=groups` |
| `defaultRole` | Unset | If set, adds a default role to every user; avoid privileged roles |

With `groupSearchBase = "ou=groups"` and a `ContextSource` base of `dc=example,dc=org`, searching starts under `ou=groups,dc=example,dc=org`. By default `searchSubtree=false`; if groups live under `ou=engineering,ou=groups`, consider setting it to `true`.

### 4.2. Two Placeholders in the Filter

**`{0}` = full DN** of the authenticated user.

**`{1}` = username** used by the application during login.

Example:

```text
username = lan
full DN  = uid=lan,ou=people,dc=example,dc=org

groupOfNames:
(&(objectClass=groupOfNames)(member={0}))

posixGroup:
(&(objectClass=posixGroup)(memberUid={1}))
```

Do not write `(member={1})` for entries storing DNs when `{1}` is just `lan`; group lookup will be wrong or empty. Also never concatenate user input into filters: Spring Security uses library parameter substitution; when building custom filters with `LdapTemplate`, use a builder and RFC 4515 escaping.

### 4.3. Java Config for Spring Security LDAP

The following example assumes a modern Spring Security version (6.x/7.x with the corresponding APIs), an existing Spring Boot `BaseLdapPathContextSource` or custom bean, and base DN `dc=example,dc=org`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.support.BaseLdapPathContextSource;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.config.ldap.LdapBindAuthenticationManagerFactory;
import org.springframework.security.ldap.userdetails.DefaultLdapAuthoritiesPopulator;
import org.springframework.security.ldap.userdetails.LdapAuthoritiesPopulator;

@Configuration(proxyBeanMethods = false)
public class LdapAuthorityConfiguration {

    @Bean
    LdapAuthoritiesPopulator ldapAuthorities(
            BaseLdapPathContextSource contextSource) {

        DefaultLdapAuthoritiesPopulator populator =
                new DefaultLdapAuthoritiesPopulator(
                        contextSource, "ou=groups");
        populator.setGroupSearchFilter(
                "(&(objectClass=groupOfNames)(member={0}))");
        populator.setGroupRoleAttribute("cn");
        populator.setRolePrefix("ROLE_");
        populator.setConvertToUpperCase(true);
        populator.setSearchSubtree(false);
        return populator;
    }

    @Bean
    AuthenticationManager ldapAuthenticationManager(
            BaseLdapPathContextSource contextSource,
            LdapAuthoritiesPopulator authorities) {

        LdapBindAuthenticationManagerFactory factory =
                new LdapBindAuthenticationManagerFactory(contextSource);

        // Only suitable if users live directly under ou=people.
        factory.setUserDnPatterns("uid={0},ou=people");
        factory.setLdapAuthoritiesPopulator(authorities);
        return factory.createAuthenticationManager();
    }
}
```

Flow summary:

1. Spring Security receives `username/password`.
2. `LdapBindAuthenticationManagerFactory` configures authentication via LDAP bind using a DN pattern (in this sample configuration).
3. Once authentication succeeds, `DefaultLdapAuthoritiesPopulator` searches for matching group entries under `ou=groups`.
4. Each matching group's `cn` receives the prefix and uppercase normalization.
5. `Authentication.getAuthorities()` holds the resulting `GrantedAuthority` objects.

**Do not assume** that the `ContextSource` of a Spring Data LDAP repository automatically configures Spring Security LDAP authentication: the two frameworks share Spring LDAP yet have **distinct roles and configurations**. Verify which `AuthenticationManager` bean the application actually uses.

### 4.4. Connection Configuration in Spring Boot

A reference configuration for a directory rooted at `dc=example,dc=org`:

```yaml
spring:
  ldap:
    urls: ldaps://directory.example.org:636
    base: dc=example,dc=org
    username: uid=directory-reader,ou=services,dc=example,dc=org
    password: ${LDAP_READER_PASSWORD}
```

`LDAP_READER_PASSWORD` is an external environment variable/secret outside source code. The reader account needs permissions to search users/groups and required attributes; the user's authentication account is bound separately by Spring Security. **LDAPS or StartTLS must verify certificates and hostnames**—never disable TLS verification just to "get the example running".

Add the `spring-security-ldap` dependency alongside Spring LDAP/Data LDAP and configure web security appropriately for your version. Examples may vary across Spring Boot/Spring Security upgrades; verify exact APIs and dependency management in your project.

## 5. Mapping Authorities to HTTP Authorization Rules

After mapping `cn=developers` to `ROLE_DEVELOPERS`, you can configure:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class WebSecurityConfiguration {

    @Bean
    SecurityFilterChain securityFilterChain(
            HttpSecurity http,
            AuthenticationManager ldapAuthenticationManager)
            throws Exception {

        http.authenticationManager(ldapAuthenticationManager);
        http.authorizeHttpRequests(auth -> auth
                .requestMatchers("/admin/**").hasRole("ADMINS")
                .requestMatchers("/dev/**").hasRole("DEVELOPERS")
                .anyRequest().authenticated());
        http.formLogin(Customizer.withDefaults());
        return http.build();
    }
}
```

This is a **form login** example to illustrate authorization and is not automatically suitable for stateless APIs. For REST APIs using sessions, HTTP Basic, or bearer tokens, design authentication, CSRF, and session policies explicitly; never disable CSRF casually.

### 5.1. `hasRole` vs. `hasAuthority`

| Authority in Authentication | Check | Result |
| --- | --- | --- |
| `ROLE_DEVELOPERS` | `hasRole("DEVELOPERS")` | Allowed |
| `ROLE_DEVELOPERS` | `hasAuthority("ROLE_DEVELOPERS")` | Allowed |
| `ROLE_DEVELOPERS` | `hasAuthority("DEVELOPERS")` | Mismatch |
| `ROLE_ADMINS` | `hasRole("ADMINS")` | Allowed |
| `ROLE_DEVELOPERS` | `hasRole("ADMINS")` | Mismatch |

By default convention, `hasRole("ADMINS")` checks for `ROLE_ADMINS`. Do not pass `ROLE_ADMINS` into `hasRole(...)` when using the default configuration, as the method expects the **unprefixed role name**. If using `hasAuthority("ROLE_ADMINS")`, pass the full authority string.

Some systems define `GrantedAuthorityDefaults` to customize the role prefix. When doing so, review all configurations and policies; **do not mix two conventions** in the same application without a compatibility plan.

### 5.2. Authorities Should Not Trust Arbitrary Group Names Literally in Policy

`cn=admins` in LDAP does not mean every application must grant admin privileges just because a string says `admins`. Mapping group names to authorities is a **trust boundary**: only groups within approved trees and policies should grant permissions.

If a directory allows regular users to **create or rename groups** under the search base, the application could inadvertently grant high privileges based on a user-controlled `cn`. Protect ACLs under `ou=groups`, verify who administers groups, and consider mapping via a **group-identifier allowlist** rather than trusting any name.

## 6. GrantedAuthoritiesMapper: Normalizing After Loading Groups

`LdapAuthoritiesPopulator` **looks up and creates** authorities from LDAP; `GrantedAuthoritiesMapper` **transforms the generated authority set** before attaching it to `Authentication`.

Spring Security provides `SimpleAuthorityMapper` to convert case, add a prefix, and deduplicate after normalization:

```java
import org.springframework.security.core.authority.mapping.SimpleAuthorityMapper;

SimpleAuthorityMapper mapper = new SimpleAuthorityMapper();
mapper.setConvertToUpperCase(true);
mapper.setPrefix("ROLE_");

// You can attach the mapper to the authentication factory:
factory.setAuthoritiesMapper(mapper);
```

The snippet above illustrates code **inside the factory configuration method**, where `factory` is already declared. In practice, choose **one primary normalization layer**: if `DefaultLdapAuthoritiesPopulator` already adds `ROLE_` and uppercases, repeating it in `SimpleAuthorityMapper` is usually unnecessary. Use post-processing mainly when combining multiple authority sources or applying extra rules.

### 6.1. Allowlist Mapping Instead of Trusting All Group Names

For applications with a small set of official roles, you can accept only an explicit list of permitted authorities:

```java
import java.util.Set;
import java.util.stream.Collectors;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.authority.mapping.GrantedAuthoritiesMapper;

GrantedAuthoritiesMapper allowedRoles = source -> {
    Set<String> allowed = Set.of("ROLE_DEVELOPERS", "ROLE_ADMINS");

    return source.stream()
            .map(GrantedAuthority::getAuthority)
            .filter(allowed::contains)
            .map(name -> (GrantedAuthority) new SimpleGrantedAuthority(name))
            .collect(Collectors.toSet());
};

factory.setAuthoritiesMapper(allowedRoles);
```

When adding a new valid role, update the allowlist under controlled review. This example blocks authorities outside the list; **it does not prove** that the `admins` group itself is trustworthy if an unauthorized user can edit that group's membership. Pair **LDAP-side ACLs** with application-side mapping policies.

If you need to map organizational group names like `cn=backend-team` to a specific business permission such as `project:read`, use an **explicit mapping table** rather than mechanically prefixing every group name. This prevents group renames from accidentally changing permissions.

### 6.2. Use `setDefaultRole` with Extreme Caution

`DefaultLdapAuthoritiesPopulator` offers `setDefaultRole(...)` to assign a role to every user it processes. This is not a fix for broken group searches: if your filter or base is wrong, adding a default `ROLE_ADMINS` is a **critical authorization vulnerability**.

Only use a default role if the product genuinely grants every **authenticated** user a minimal set of actions, and that role carries no elevated privileges. Prefer `authenticated()` checks when you simply want to require login.

## 7. Direct Groups vs. Nested Groups

Suppose:

```text
uid=lan
   │ member of
   ▼
cn=developers
   │ member of
   ▼
cn=engineering
   │ member of
   ▼
cn=all-staff
```

With `groupOfNames`, the `engineering` entry may contain:

```ldif
dn: cn=engineering,ou=groups,dc=example,dc=org
objectClass: groupOfNames
cn: engineering
member: cn=developers,ou=groups,dc=example,dc=org
```

When the filter looks for **groups directly containing the user's DN**:

```ldap
(&(objectClass=groupOfNames)(member=uid=lan,ou=people,dc=example,dc=org))
```

it will match `developers`, but **will not automatically match `engineering`** if `engineering` only contains the DN of the `developers` group. LDAP's `SUBTREE` search scope only expands **where entries are searched in the tree**; it does **not** follow nested membership chains.

### 7.1. When Authorities Are Needed from Nested Groups

Spring Security LDAP includes **`NestedLdapAuthoritiesPopulator`**, which can recursively resolve static nested groups. When choosing this mechanism, check:

- Does the schema represent **a group as a member of another group**?
- Does the directory have depth limits, cycles, or corrupt membership data?
- Does the system have large/deeply nested groups that multiply query counts?
- Is there a policy restricting to specific group types or branches?
- Are both indirect grants and non-grants thoroughly tested?

Some LDAP products, notably AD, offer proprietary extensions for recursive membership queries. These are **vendor features**, not standard LDAP filters portable across all servers. Do not replace `DefaultLdapAuthoritiesPopulator` with an unconstrained recursive search that could grant broader permissions than intended.

### 7.2. Avoiding Cycles

If group A contains group B and group B contains group A, a custom recursive query must enforce:

- A visited DN set.
- Maximum depth and maximum entry limits.
- Timeout controls.
- Handling for referrals and partial results.
- Behavior that **never grants extra roles arbitrarily** when membership cannot be confirmed.

Even when using a built-in implementation, verify behavior against a real directory; never treat recursion alone as sufficient proof to grant permissions.

## 8. Verifying Filters Before Configuring Authorization

In a test environment, you can verify the group search using `ldapsearch`:

```bash
ldapsearch -x \
  -H "ldaps://directory.example.org:636" \
  -D "uid=directory-reader,ou=services,dc=example,dc=org" -W \
  -b "ou=groups,dc=example,dc=org" -s one \
  "(&(objectClass=groupOfNames)(member=uid=lan,ou=people,dc=example,dc=org))" \
  dn cn member
```

This command illustrates a **test directory with appropriate read permissions**. `-W` prompts interactively for the password instead of putting it on the command line. For environments using SASL/LDAPS or different security policies, select a valid bind method.

Expected output: the `cn=developers,ou=groups,...` entry. If no results return, check:

1. Does the group entry exist in the expected OU?
2. Is the group's `objectClass` actually `groupOfNames`?
3. Does `member` contain the user's **full DN** under its current name?
4. Does the reading principal have permission to see `member` and `cn`?
5. Is `ONELEVEL` search scope missing groups in sub-OUs?
6. Is the query pointing to the right directory/naming context?

Never hardcode a role in code to "compensate" for a broken group query: fix the configuration or data at the proper layer.

### 8.1. Diagnostic Query Using `LdapTemplate`

If you need to inspect group results independently (not to replace Spring Security's configuration), you can use:

```java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

public List<String> groupNamesForDn(
        LdapTemplate ldapTemplate, String fullUserDn) {
    LdapQuery query = LdapQueryBuilder.query()
            .base("ou=groups")
            .searchScope(SearchScope.ONELEVEL)
            .attributes("cn")
            .where("objectClass").is("groupOfNames")
            .and("member").is(fullUserDn);

    return ldapTemplate.search(query,
            (AttributesMapper<String>) attrs ->
                    (String) attrs.get("cn").get());
}
```

`.is(fullUserDn)` builds an equality filter and escapes special characters per filter syntax. **DNs have their own escaping rules when constructed**, distinct from filter escaping; here the full DN is used as the **value of the `member` attribute**.

This snippet illustrates a diagnostic query; in a real application, handle missing or multi-valued `cn` attributes, bound result sizes, and avoid exposing memberships through unauthorized APIs.

## 9. Group Lookup Performance and Impact on Login

Because group lookup may run every time a user authenticates, a poorly selective filter or overly broad search base can noticeably increase login latency.

| Issue | What to examine |
| --- | --- |
| Scanning the entire directory for groups | Use a narrow `groupSearchBase`, e.g., `ou=groups` |
| `SUBTREE` search scope on a large group tree | Enable only if groups truly live in sub-OUs |
| Filter mismatched with schema | Choose the exact `member`, `uniqueMember`, or `memberUid` attribute |
| Slow `member={0}` lookup | Check server-side equality indexing on the `member` attribute (backend-dependent) |
| Multi-level nested groups | Measure query count, depth, group set size, and cycles |
| Group search returns excessive attributes | Request only the attributes needed for mapping, if supported by API/config |
| LDAP connections frequently opened anew | Evaluate valid pooling/contexts without sharing user bind state |

**Pooling does not fix a bad filter**; indexes do not fix wrong role assignments. Measure both **correctness** of the authority set and p50/p95/p99 latency on a test directory with realistic data.

### 9.1. Avoid Pooling Contexts Across Different Users

Spring LDAP and Spring Security may use a service account to search groups while **bind authentication** uses each user's credentials. If a generic context pool is attached to an `AuthenticationSource` that varies the principal per request, you risk reusing a context under the wrong identity. Do not arbitrarily pool dynamic authentication contexts; use configurations supported by Spring Security and separate group reading onto a stable service account when appropriate.

## 10. Safety: Do Not Let Group Names Become a Privilege Escalation Hole

### 10.1. Controlling ACLs and Sources of Truth

If a user can create a `cn=admins` group or add their own DN to `member` under an OU searched by the application, mapping `cn=admins` straight to `ROLE_ADMINS` grants unintended privileges.

Mitigations:

- **Block users from editing** authorization groups in LDAP; restrict edits to approved administrative workflows.
- **Constrain `groupSearchBase`** to the branch containing trusted groups.
- Verify the **objectClass** and role attribute before mapping.
- Consider an **allowlist** mapping specific group DNs to application permissions instead of treating every group name as a role.
- Never trust a client-supplied `memberOf` value or user-editable attributes.
- Never grant `ROLE_ADMINS` by default and never substitute a privileged role when a group search fails.

### 10.2. Fail Closed When the Directory Is Unavailable

Do not conflate these cases:

| Situation | Interpretation |
| --- | --- |
| Authenticated, group search returns empty list | Either no matching groups or wrong query/ACL; insufficient permission for role-protected endpoints |
| Group search throws connection/timeout error | Permissions cannot be verified; never grant privileged access on incomplete data |
| User bind fails | Authentication failed; never reaches authorization grant step |
| Group membership changes after login | Authorities in session/token may still be stale |

Application configuration must handle query errors by **never granting extra permissions when verification fails**. Either block login or deny role-dependent endpoints, per policy. Never swallow group-lookup exceptions and retain dangerous permissions from an earlier login.

### 10.3. Protecting Filters and Sensitive Data in Logs

Do not write passwords, raw LDAP filters containing personal identifiers, sensitive membership lists, or full DNs into logs/tracing tags unless permitted by policy. Log operation types, error categories, latencies, and managed correlation IDs instead. Use LDAPS/StartTLS with server verification and least-privilege permissions for the group-reading account.

## 11. When Do Group Changes Take Effect?

When Spring Security authenticates a user and loads authorities, that list is typically stored inside the `Authentication` object. In stateful applications, it may live in the **session/SecurityContext**. With tokens like JWTs, roles embedded in the token may persist until the token expires or is revoked by design.

Example:

```text
09:00: Lan logs in, member of group developers
       → Authentication authorities = [ROLE_DEVELOPERS]

09:10: Admin removes Lan from developers' member in LDAP

09:11: Lan still holds the old session or token
       → Permissions are not guaranteed to vanish immediately without reload/revoke
```

Therefore, define a **freshness** policy:

- Reload authorities on every login, every request, or via TTL/cache?
- When revoking access, is there session/token invalidation or a sync event?
- How long are memberships cached, and who can invalidate them?
- During directory replication lag, might different app instances see different roles?

**Never assume "removing membership in LDAP immediately revokes access on all requests"**. This is an architectural decision involving authentication, sessions/tokens, and synchronization timing.

### 11.1. When a User DN Changes Due to Modify DN

If a user moves from `ou=people` to `ou=staff` while a group still holds the old DN:

```text
member: uid=lan,ou=people,dc=example,dc=org
```

then the `(member={0})` filter using the **new DN** may no longer find the group. Some directories have plugins that automatically update referenced DNs, though you must not assume that by default. Verify renames/moves, group memberships, and where repositories/authenticators search for users; `userDnPatterns("uid={0},ou=people")` will also need updating if users leave that OU.

## 12. Testing from LDAP Groups to Spring Security Authorities

### 12.1. Test Dataset

Prepare a test directory or embedded LDAP server with:

| User | DN | Membership | Expected result |
| --- | --- | --- | --- |
| Lan | `uid=lan,ou=people,...` | `developers` | `ROLE_DEVELOPERS` |
| Minh | `uid=minh,ou=people,...` | `admins` | `ROLE_ADMINS` |
| Mai | `uid=mai,ou=people,...` | Not in any searched group | No roles from group lookup |

With `groupOfNames`, ensure groups contain at least one valid member. Provision test passwords via the embedded directory or secure bootstrap; never use real accounts.

### 12.2. Unit Testing Authority Mapping

Authority post-processing can be tested independently of an LDAP server:

```java
import java.util.List;
import java.util.Set;
import java.util.stream.Collectors;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.authority.mapping.SimpleAuthorityMapper;

SimpleAuthorityMapper mapper = new SimpleAuthorityMapper();
mapper.setPrefix("ROLE_");
mapper.setConvertToUpperCase(true);

Set<String> result = mapper.mapAuthorities(List.of(
        new SimpleGrantedAuthority("developers"),
        new SimpleGrantedAuthority("admins")))
        .stream()
        .map(authority -> authority.getAuthority())
        .collect(Collectors.toSet());

if (!result.equals(Set.of("ROLE_DEVELOPERS", "ROLE_ADMINS"))) {
    throw new AssertionError("Unexpected authorities: " + result);
}
```

This is a unit test of **authority string normalization**; it does not prove group search works. An **integration test** is required to verify LDAP `member`/`cn` lookup and the authentication flow.

### 12.3. Integration Testing AuthenticationManager

Assuming a configured `AuthenticationManager` bean and test credentials provided from a secure source:

```java
import java.util.Set;
import java.util.stream.Collectors;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;

Authentication authenticated = authenticationManager.authenticate(
        UsernamePasswordAuthenticationToken.unauthenticated(
                "lan", testPassword));

Set<String> authorities = authenticated.getAuthorities().stream()
        .map(a -> a.getAuthority())
        .collect(Collectors.toSet());

if (!authenticated.isAuthenticated()
        || !authorities.contains("ROLE_DEVELOPERS")
        || authorities.contains("ROLE_ADMINS")) {
    throw new AssertionError("LDAP authority mapping is incorrect");
}
```

Expectation: Lan logging in properly receives `ROLE_DEVELOPERS` and **not `ROLE_ADMINS`**. This test requires a test LDAP server, a successful user bind, and group read permissions for the populator.

### 12.4. Testing Endpoints and Negative Cases

With the rules:

```java
.requestMatchers("/dev/**").hasRole("DEVELOPERS")
.requestMatchers("/admin/**").hasRole("ADMINS")
```

Verify:

1. Lan logs in validly → `/dev/reports` is allowed; `/admin/users` is denied.
2. Minh logs in validly → `/admin/users` is allowed per example rules.
3. Mai logs in validly without matching groups → both endpoints above are denied.
4. Wrong password → authentication fails, **with no role-granting step succeeding**.
5. Change `groupSearchFilter` to a wrong attribute → Lan loses access; test catches the misconfiguration.
6. Place groups in a sub-OU → `searchSubtree=false` misses them; enable `true` only when policy permits subtree scanning.
7. Group names with mixed casing → verify `convertToUpperCase` and policy.
8. Shut down LDAP server during group read → verify the system **does not grant privileged roles**.
9. Remove membership after login → verify session/token refresh policy.
10. Change user DN without updating `member` → check membership and login/search behavior.
11. Use a group-reading principal missing ACL permissions → test does not silently treat "unreadable" as "non-existent" without diagnostics.
12. Test nested groups → verify direct and indirect roles per chosen strategy.

Do not rely solely on `@WithMockUser(roles = "ADMINS")` to conclude LDAP group mapping works: that mock **bypasses LDAP** and only exercises the authorization rule layer. You also need integration tests against a real or embedded directory.

## 13. Common Errors

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Login succeeds but user has no roles | Wrong group search base/scope/filter, or hidden by ACL | Check `groupSearchBase`, `member`, returned attributes |
| Group uses `memberUid` but filter is `member={0}` | POSIX schema paired with DN filter | Switch to `memberUid={1}` where appropriate |
| `groupOfUniqueNames` group not found | Used `member` instead of `uniqueMember` | Check `objectClass` and filter |
| `hasRole("DEVELOPERS")` always denies | Actual authority is `DEVELOPERS`, `ROLE_DEVELOPER`, or wrong case | Inspect authority names in a controlled test |
| Wrong prefix added | Multiple mappers running with conflicting rules | Align prefix/uppercase in a single layer |
| Users in sub-OUs cannot authenticate | `userDnPatterns` applies only to direct OU | Use user search matching actual structure |
| Groups in sub-OUs are ignored | `searchSubtree=false` | Consider subtree search if permitted |
| Nested groups grant no roles | Default populator only checks direct members | Use a supported nested-group mechanism and test |
| AD primary group is missed | Relying solely on standard `memberOf`/`member` | Verify AD model and handle primary group |
| Group search is very slow | Broad search base, unindexed filter | Measure server queries, narrow scope, check indexes |
| User gains ADMIN role after creating a group | User-editable groups under searched branch | Fix ACLs, group trust policy, and allowlist |
| Membership revoked but session keeps role | Authorities cached at login or in JWT | Implement refresh/revoke/TTL |
| DN change loses group membership | `member` still points to old DN | Check Modify DN and reference-update policy |
| Directory errors yet app still grants role | Overly permissive fallback/default role | Fail closed and monitor group lookup errors |

## 14. Practice Questions

**Question 1.** User Lan has DN `uid=lan,ou=people,dc=example,dc=org`, and group `developers` uses `member` storing DNs. Which filter should be used, and what replaces `{0}`?

*Suggested answer:* `(member={0})` or a filter combined with `objectClass=groupOfNames`; `{0}` is the **full DN**, not the username.

**Question 2.** A POSIX group uses `memberUid: lan`. Which placeholder should be used?

*Suggested answer:* `{1}` represents the username, so the filter is `(memberUid={1})` when matching schema and group policy.

**Question 3.** The directory returns group `cn=developers`. With `rolePrefix=ROLE_` and `convertToUpperCase=true`, what will the default authority be?

*Suggested answer:* `ROLE_DEVELOPERS`. `hasRole("DEVELOPERS")` will match using the default prefix.

**Question 4.** A user has `ROLE_DEVELOPERS` but not `ROLE_ADMINS`. Does `hasAuthority("ROLE_ADMINS")` allow access?

*Suggested answer:* No. Authenticating an identity does not mean possessing every permission.

**Question 5.** `cn=engineering` contains group `cn=developers`, while Lan is only in `developers`. Why doesn't filter `member={0}` return `engineering`?

*Suggested answer:* The filter looks for **direct** membership; `engineering` holds the group's DN rather than the user's DN. A nested-group strategy is required if inherited roles are needed.

**Question 6.** Why doesn't changing `searchSubtree=false` to `true` automatically enable nested groups?

*Suggested answer:* Subtree search only expands **where group entries are searched in the DIT**; it does not recursively traverse membership attributes.

**Question 7.** If a user can edit `member` on the `admins` group, what is the risk?

*Suggested answer:* The user can add their own DN to a group mapped to `ROLE_ADMINS`. Enforce ACLs, allowlists, and controlled role-granting workflows.

**Question 8.** Admin removes Lan from `developers`, yet Lan holds an active session/JWT. Is access revoked immediately?

*Suggested answer:* Not guaranteed. You need authority refresh rules, session/token expiration or revocation, and synchronization handling from LDAP.

## 15. Key Takeaways

- **Authentication** verifies the user; **LdapAuthoritiesPopulator** looks up groups/roles **after authentication**; **GrantedAuthority** is the data Spring Security uses to make access decisions.
- For `groupOfNames`, `member` holds a **DN** and the filter uses **`{0}`**. For `posixGroup.memberUid`, the value is typically a **username** and **`{1}`** can be used.
- `DefaultLdapAuthoritiesPopulator` can configure group base/filter, role attribute, prefix, uppercase normalization, and search scope. Always inspect the actual `Authentication.getAuthorities()`.
- `hasRole("DEVELOPERS")` checks `ROLE_DEVELOPERS` under the default convention; `hasAuthority("ROLE_DEVELOPERS")` checks the exact full string.
- **Subtree search is not nested group traversal**. Nested groups require an explicit strategy and security testing.
- **Directory ACLs + group allowlist + fail closed** form the foundation against self-granted privilege escalation. Never use a privileged fallback when group lookup fails.
- When memberships or DNs change, **authorities inside sessions/tokens may become stale**; implement appropriate refresh and revocation policies.

**References:**

- [Spring Security — LDAP Authentication](https://docs.spring.io/spring-security/reference/servlet/authentication/passwords/ldap.html): bind authentication, `LdapAuthoritiesPopulator`, and configuring `LdapBindAuthenticationManagerFactory`.
- [Spring Security API — DefaultLdapAuthoritiesPopulator](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/ldap/userdetails/DefaultLdapAuthoritiesPopulator.html): `groupSearchBase`, `{0}`/`{1}` filters, role attribute/prefix, and search scope.
- [Spring Security API — NestedLdapAuthoritiesPopulator](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/ldap/userdetails/NestedLdapAuthoritiesPopulator.html): static nested groups.
- [Spring Security API — AbstractLdapAuthenticationManagerFactory](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/config/ldap/AbstractLdapAuthenticationManagerFactory.html): configuring authority populators and mappers.
- [Spring Security API — SimpleAuthorityMapper](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/core/authority/mapping/SimpleAuthorityMapper.html): authority normalization and prefixing.
- [Spring Security — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): `hasRole`, `hasAuthority`, and URL rules.
- [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/): repositories and LDAP entry mapping.
- [RFC 4511 — LDAP Protocol](https://www.rfc-editor.org/rfc/rfc4511), [RFC 4512 — LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512), [RFC 4515 — LDAP Search Filters](https://www.rfc-editor.org/rfc/rfc4515).
