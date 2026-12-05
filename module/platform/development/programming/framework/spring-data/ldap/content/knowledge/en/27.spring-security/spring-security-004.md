# Role of the Service Account in User Search

When a user logs into a Spring Boot application with an LDAP account, the application typically receives only a **username** such as `lan` and the **password** supplied by the user. Meanwhile, an LDAP bind operation usually requires a full **Distinguished Name (DN)**, such as `uid=lan,ou=people,dc=example,dc=org`. Who locates Lan's DN before the application has authenticated Lan? That is a common role of the **service account (also known as a manager or bind account)**.

In the **Spring Security** chapter of the **SPRING_DATA_LDAP** module, two flows must be distinguished: **Spring Security LDAP** locates the identity, verifies credentials, and loads authorities for the request; **Spring Data LDAP** uses repositories/`LdapTemplate` to read, search, and perform CRUD on entries according to DN, `objectClass`, and schema. Both flows can use the same directory, but **the service connection account** must never be confused with **the logging-in user**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why an application may need a service account to **search for an entry/DN before authenticating** a user.
2. Distinguish between **search bind via the service account**, **password-check bind via the user DN**, **group authority lookup**, and **entry access via repository**.
3. Identify cases where a search account is not needed (for example, when an exact DN pattern is known), while understanding the limitations of that approach.
4. Configure Spring Boot/Spring Security LDAP to locate users by `uid` without reading or manually comparing password attributes.
5. Design least-privilege LDAP permissions, TLS, secret management, search base/filter restrictions, and API authorization policies.
6. Separately test service account bind, user search, user bind, group search, and authorization, and classify failures accurately.

## 2. Tree Model and Involved Identities

Suppose a test directory has the following structure:

~~~text
dc=example,dc=org
├── ou=people
│   ├── uid=lan
│   └── uid=minh
├── ou=groups
│   └── cn=DIRECTORY_READER
└── ou=services
    └── cn=app-auth-search
~~~

The following identities/values may all appear in a single login request:

| Identity or value | Example | What is it used for? |
| --- | --- | --- |
| **Client-supplied username** | `lan` | Claimed user identifier; not yet authenticated. |
| **Service account DN** | `cn=app-auth-search,ou=services,dc=example,dc=org` | Binds to the directory to search for user entries and, when needed, groups. |
| **User's actual DN** | `uid=lan,ou=people,dc=example,dc=org` | Target of the **user bind authentication** step after the entry is found. |
| **User credentials** | Password sent over a secure login channel. | Used to attempt a bind under the user's DN; not the service account password. |
| **Authority in Spring Security** | `ROLE_DIRECTORY_READER` | Permission the application uses to allow or deny endpoints. |
| **Data-access account DN** | Possibly `cn=app-data-reader,...` | Bind used by `LdapTemplate`/repositories to read business entries, if configured separately. |

**A service account does not represent end users at the business layer.** It is a technical identity granted specific permissions by the directory. A search operation executed successfully by `app-auth-search` does not prove that the HTTP caller is `lan`.

### Illustrative Entries

~~~ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen
mail: lan@example.org
~~~

The groups branch might contain:

~~~ldif
dn: cn=DIRECTORY_READER,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfUniqueNames
cn: DIRECTORY_READER
uniqueMember: uid=lan,ou=people,dc=example,dc=org
~~~

These LDIF snippets describe an illustrative schema, not a universal configuration for every directory. In Active Directory, a user might have `cn` as the RDN, the login name in `sAMAccountName`, groups using `member`, or other differences. Inspect the real schema and ACLs before designing the user search.

## 3. Why Is User Search Needed Before Login?

A request may carry only the username `lan`, while the DN might:

- Live inside `ou=people` or department-specific sub-OUs.
- Use `cn` as the RDN instead of `uid`, e.g., `cn=Lan Nguyen,ou=employees,dc=example,dc=org`.
- Change due to entry renames or moves, even though the username remains the same.
- Be identified via attributes such as `uid`, `userPrincipalName`, or `sAMAccountName` depending on the directory.

Consequently, not every application can construct the DN from the username using a fixed pattern. In **search-based bind authentication**, Spring Security needs a context capable of **reading/searching entries before the user bind is authenticated**.

~~~mermaid
flowchart TD
    A["HTTP login: username + password"] --> B["Spring Security LDAP authentication"]
    B --> C["Service bind: app-auth-search"]
    C --> D["Search uid=lan under ou=people"]
    D --> E{"Found exactly one matching DN?"}
    E -- "No" --> F["Authentication failed / appropriate search error"]
    E -- "Yes" --> G["Bind with user DN + entered password"]
    G --> H{"Directory accepts user bind?"}
    H -- "No" --> I["Authentication failed"]
    H -- "Yes" --> J["Search groups/authorities per configuration"]
    J --> K["Spring Security Authentication"]
    K --> L{"User authorized to call API?"}
    L -- "No" --> M["Denied: HTTP 403 once authenticated"]
    L -- "Yes" --> N["Controller / Service"]
    N --> O["Spring Data LDAP Repository / LdapTemplate"]
    O --> P["Directory checks ACL of the bind used for data access"]
~~~

**Key point:** the service account helps *locate the DN*; **binding under the user's identity with the supplied password** is the actual authentication step in bind authentication. Finding the entry alone is not enough to log in.

### Who Performs Each Operation?

| Step | Who is bound to LDAP? | Outcome to verify |
| --- | --- | --- |
| Search DN by `uid=lan` | Service account used in the search `ContextSource`. | Finds entry within search base and can read its DN. |
| Verify password | Connection/context created to bind under **Lan's DN**. | Directory accepts or rejects Lan's credentials. |
| Group lookup | Usually the service account/manager context per authorities populator config. | Memberships are mapped to `GrantedAuthority`. |
| `PersonRepository.findByUid("lan")` | Bind account of the context used for **data access**. | Data entry is returned if filter, base, and ACL allow. |

Exact context creation/reuse depends on the Spring Security LDAP version and configured components. Never assume all LDAP operations automatically "carry" the HTTP caller's credentials.

## 4. Minimum Permissions the Service Account Actually Needs

For **search-based bind authentication**, the technical account typically needs:

1. **Bind** permission per directory policy.
2. **Search** permission on the user branch supported by the application, such as `ou=people`.
3. Read permission on attributes required to locate and map the identity (depending on server/search setup), such as `uid` and the returned entry's DN.
4. If the same context is used to look up groups, search/read permission on `ou=groups` and required membership attributes such as `uniqueMember`.

It **does not need**:

- Read access to `userPassword` when using **bind authentication**.
- Permission to modify passwords, disable accounts, or add users to admin groups.
- Read access to the entire directory, other service entries, or unrelated sensitive data.
- Permission to create or delete entries if its only job is searching.

Specific permissions are enforced by the LDAP server through ACLs. An account may bind successfully yet receive empty search results or `insufficientAccessRights` because it is not permitted to see the corresponding entries or attributes.

### Important Difference: Searching a DN vs. Reading a Password

When the service account reads `uid=lan` and Lan's DN, that is an **identity lookup**. In **bind authentication**, Spring Security authenticates directly against the server using that DN and the password Lan supplied; the application does not need to read a password hash from the entry or manually compare `userPassword` strings.

Spring Security can support a **password comparison** model in dedicated configurations, but that is a different mechanism from user bind. Do not use password comparison as a "quick fix" when a search account lacks permissions or bind authentication is misconfigured; you must understand schema, hashing, policy, and credential safety before choosing it.

## 5. Configuring Spring Boot and Spring Security LDAP

The example uses **Spring Boot 3.x / Spring Security 6.x** API organization. Verify the exact versions in your project before deploying. The sample directory uses `uid` under `ou=people` and `groupOfUniqueNames` under `ou=groups`.

### 5.1. Dependencies

Gradle Kotlin DSL:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-security")
    implementation("org.springframework.security:spring-security-ldap")
    implementation("org.springframework.boot:spring-boot-starter-data-ldap")
    implementation("org.springframework.boot:spring-boot-starter-web")
}
~~~

Here, **Spring Security LDAP** handles authentication/authorities; **Spring Data LDAP** provides repositories/`LdapTemplate` for data access. Spring Boot manages compatible dependency versions when using the proper BOM/starters.

### 5.2. Configuring the Address and Search Identity

`application.yml`:

~~~yaml
spring:
  ldap:
    urls: ${LDAP_URL:ldaps://ldap.example.org:636}
    base: ${LDAP_BASE_DN:dc=example,dc=org}
    username: ${LDAP_SEARCH_BIND_DN}
    password: ${LDAP_SEARCH_BIND_PASSWORD}
~~~

Example environment values:

~~~dotenv
LDAP_URL=ldaps://ldap.example.org:636
LDAP_BASE_DN=dc=example,dc=org
LDAP_SEARCH_BIND_DN=cn=app-auth-search,ou=services,dc=example,dc=org
LDAP_SEARCH_BIND_PASSWORD=<secret-provided-by-system>
~~~

Meaning:

| Property | Sample value | Role |
| --- | --- | --- |
| `spring.ldap.urls` | `ldaps://ldap.example.org:636` | Directory service address. |
| `spring.ldap.base` | `dc=example,dc=org` | Relative root for searches and operational DNs. |
| `spring.ldap.username` | `cn=app-auth-search,ou=services,dc=example,dc=org` | Service account used when the context binds with a manager identity. |
| `spring.ldap.password` | Supplied via environment variable/secret manager. | Password **of the service account**, not Lan's password. |

The example uses a single `ContextSource` configured by Spring Boot to focus on the authentication flow. Because Spring Data LDAP can also use this context by default, the service account's permissions must be scoped appropriately; if data read/write requirements differ from identity lookup permissions, design **separate contexts/accounts** as described in section 8.

**Secure connections:** `ldaps://` encrypts from the start when TLS and certificates are properly configured. `ldap://` is typically an unencrypted connection unless **StartTLS** is explicitly upgraded. Never fall back to unencrypted LDAP simply because a user bind fails or the JVM does not trust a certificate.

### 5.3. Locating the DN by Username and Binding the User

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.ldap.core.support.BaseLdapPathContextSource;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.ldap.LdapBindAuthenticationManagerFactory;
import org.springframework.security.ldap.userdetails.DefaultLdapAuthoritiesPopulator;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class LdapSecurityConfiguration {

    @Bean
    AuthenticationManager ldapAuthenticationManager(
            BaseLdapPathContextSource contextSource) {

        var factory = new LdapBindAuthenticationManagerFactory(contextSource);

        // User DN is unknown: search by uid under the people branch.
        factory.setUserSearchBase("ou=people");
        factory.setUserSearchFilter("(uid={0})");

        // After user bind succeeds, search for groups assigned to the DN.
        var groups = new DefaultLdapAuthoritiesPopulator(
                contextSource, "ou=groups");
        groups.setGroupSearchFilter("(uniqueMember={0})");
        groups.setGroupRoleAttribute("cn");
        groups.setRolePrefix("ROLE_");
        groups.setConvertToUpperCase(true);
        factory.setLdapAuthoritiesPopulator(groups);

        return factory.createAuthenticationManager();
    }

    @Bean
    SecurityFilterChain securityFilterChain(
            HttpSecurity http,
            AuthenticationManager ldapAuthenticationManager)
            throws Exception {

        http.authenticationManager(ldapAuthenticationManager)
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/directory/people/**")
                    .hasRole("DIRECTORY_READER")
                .anyRequest().denyAll())
            .httpBasic(Customizer.withDefaults());

        return http.build();
    }
}
~~~

**Reading the configuration in order:**

1. Spring Boot creates a `ContextSource` from the URL, base DN, and service account (when auto-configuration is active and no custom bean replaces it).
2. `setUserSearchBase("ou=people")` limits the user search branch relative to `spring.ldap.base`.
3. `setUserSearchFilter("(uid={0})")` defines the criteria to retrieve the user's DN. `{0}` is the username parameter handled by Spring Security LDAP's filter substitution/escaping mechanism; **never** concatenate the username string into a filter.
4. `LdapBindAuthenticationManagerFactory` uses a bind authenticator: after finding a matching DN, it attempts to bind with that DN and the password supplied by the user. A successful user bind establishes identity authentication.
5. `DefaultLdapAuthoritiesPopulator` looks up groups whose `uniqueMember` contains the user's full DN (`{0}` in group search) and turns `cn` into an authority prefixed with `ROLE_`.
6. `hasRole("DIRECTORY_READER")` requires `ROLE_DIRECTORY_READER` in `Authentication`. A user who binds successfully without this role is still denied the endpoint.
7. `httpBasic(...)` is used for easy testability in the illustration. In real applications, all requests carrying credentials must go over HTTPS with an appropriate authentication/session strategy.

If the directory uses `member` instead of `uniqueMember`, or `sAMAccountName` instead of `uid`, update the configuration to match the schema. Nested groups, group search bases, and authority mapping in Active Directory may require specialized handling. Never assume a role equals an identity or OU name.

### 5.4. Why Must the User Search Filter Be Constrained?

Do not set an overly broad search base like all of `dc=example,dc=org` when users only reside in `ou=people`. A broad search can accidentally match technical accounts, accounts in non-application OUs, or multiple entries sharing the same `uid`.

Ensure the filter selects **exactly one user** according to the managed schema/login key. If multiple entries match, treat it as an identity/environment error rather than picking the first entry arbitrarily. `uid` is used because the sample directory guarantees uniqueness within the application's branch; LDAP in general does not automatically enforce global `uid` uniqueness across the entire tree.

## 6. The Service Account and Group Authority Lookup

After authenticating Lan via bind, Spring Security may need to know what permissions Lan has. Suppose the group entry is:

~~~ldif
dn: cn=DIRECTORY_READER,ou=groups,dc=example,dc=org
objectClass: groupOfUniqueNames
cn: DIRECTORY_READER
uniqueMember: uid=lan,ou=people,dc=example,dc=org
~~~

`DefaultLdapAuthoritiesPopulator` can search groups using a context permitted to read the `ou=groups` branch. This generally requires the service account to have **search/read group membership** permissions, even though the user bind authentication has already succeeded.

| Scenario | User bind | Group search | Application outcome |
| --- | --- | --- | --- |
| Lan, right password, in `DIRECTORY_READER`. | Succeeded. | Returns group. | Has `ROLE_DIRECTORY_READER`; passes endpoint check. |
| Minh, right password, not in group. | Succeeded. | No matching group. | Remains an authenticated identity; denied endpoints requiring the role. |
| Lan, right password, service account cannot read `ou=groups`. | May succeed. | Denied or incomplete results. | Must not assume role is present; handle as missing authority/config error per policy. |
| Wrong user password. | Failed. | Does not proceed to load authorities for a successful authentication. | Login rejected. |

**The service account's role in group search differs from the HTTP user's permissions.** The service account is merely a data source enabling group mapping. Rules governing who may call an API belong to Spring Security authorization and business rules, and do not arise automatically from a user's presence in the directory.

### Nested Groups and Stale Authority Data

Some directories allow groups to contain other groups, or expose membership via `memberOf`/directory-specific attributes. The filter `(uniqueMember={0})` in the example only illustrates **direct groups** using the `groupOfUniqueNames` schema; it does not support nested groups out of the box. When group memberships change, authorities stored in a session, JWT, or cache may not refresh immediately. Sensitive applications need policies for refreshing authorities, revoking sessions, and re-checking when appropriate.

## 7. When Is a Service Account Not Needed for DN Lookup?

In some directories, DNs follow a fixed template:

~~~text
uid={username},ou=people,dc=example,dc=org
~~~

If the system **guarantees** every user has a `uid` RDN directly under `ou=people`, the application can attempt a **direct bind** using a DN pattern without searching first to resolve the DN.

An example configuration option in Spring Security LDAP is `setUserDnPatterns(...)` instead of user search, depending on the factory/provider implementation. However, the precondition is that the application **truly knows how to construct every valid user's DN** and escapes RDNs properly via library APIs.

| DN resolution approach | Pros | Limitations |
| --- | --- | --- |
| **Search DN via service account** | Supports users across multiple OUs, unpredictable DNs, RDNs different from username. | Requires search permission, secrets, ACL setup, and error/duplicate handling. |
| **DN pattern/direct bind** | Less dependent on manager search for the DN resolution step. | Breaks if DNs move, users fall outside the pattern, or username is not the RDN; may still need a context for group lookup. |
| **External identity provider (OIDC/SAML)** | Application need not handle LDAP passwords directly when login is delegated to an IdP. | Requires token/claim/permission integration design; LDAP data access use cases do not necessarily disappear. |

Do not choose a DN pattern solely to avoid managing a service account if the real directory has a complex structure. Conversely, do not create an overly privileged service account if the application uses direct bind and does not need to search entries or groups.

## 8. Should the Identity-Lookup Account and Data-Access Account Be Separate?

**They can be**, and often should be separated when responsibilities and permissions differ.

~~~mermaid
flowchart LR
    A["HTTP login"] --> B["Spring Security LDAP"]
    B --> C["Auth search ContextSource<br/>cn=app-auth-search"]
    C --> D["LDAP: user DN + groups"]
    A --> E["Business API after authorization"]
    E --> F["Spring Data LDAP<br/>Repository / LdapTemplate"]
    F --> G["Data ContextSource<br/>cn=app-data-reader"]
    G --> H["LDAP: permitted readable attributes"]
~~~

Example split:

| Account | Scope | Desired minimum permissions |
| --- | --- | --- |
| `app-auth-search` | `ou=people` and `ou=groups` | Search DNs, required identity attributes, and memberships. |
| `app-data-reader` | Directory branch used by the API. | Read-only access to `uid`, `cn`, `mail`, or approved attributes. |
| `app-directory-writer` (if any) | Specific administrative branch. | Write only authorized attributes and entries, not directory-wide administration. |

In section 5's example, everything can share **one** `ContextSource` to keep the lesson concise. To split them in a real application, configure multiple `LdapContextSource` beans and wire the right context into the authentication provider/authorities populator and `LdapTemplate`/repositories using explicit beans or qualifiers. Never just put two password properties in YAML and assume Spring Boot automatically routes each flow to its own account.

### Caution with CRUD Operations

Spring Data LDAP repositories expose `save` and `delete`, while `LdapTemplate` exposes `bind`/`modifyAttributes`/`unbind`. The fact that a service account can find a DN **does not** mean the application should be allowed to add, edit, or delete entries. CRUD permissions must be designed separately in the API/service layer and directory ACLs.

Never use the identity-lookup service account to automatically modify `userPassword`, alter admin groups, or update account state. Those are high-privilege operations requiring dedicated workflows, auditing, and authorization.

## 9. Finding an Entry via Spring Data LDAP Is Not Authentication

Suppose the application has an LDAP entity:

~~~java
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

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
    private String commonName;

    public String getUid() { return uid; }
    public String getCommonName() { return commonName; }
}
~~~

Repository:

~~~java
import java.util.Optional;
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository extends LdapRepository<PersonEntry> {
    Optional<PersonEntry> findByUid(String uid);
}
~~~

`findByUid("lan")` returns user information **if the entry exists, the filter/base matches, and the bind account has read permission**. It does not know who is sending the request and does not take a password to authenticate Lan.

Inside a protected API service:

~~~java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

public record PersonView(String uid, String displayName) {}

@Service
public class DirectoryPeopleService {
    private final PersonRepository repository;

    public DirectoryPeopleService(PersonRepository repository) {
        this.repository = repository;
    }

    @PreAuthorize("hasRole('DIRECTORY_READER')")
    public PersonView getByUid(String uid) {
        PersonEntry person = repository.findByUid(uid)
            .orElseThrow(() -> new IllegalArgumentException(
                "Entry not found"));
        return new PersonView(person.getUid(), person.getCommonName());
    }
}
~~~

For `@PreAuthorize` to take effect, `@EnableMethodSecurity` must be enabled and the service must be invoked through a Spring-managed proxy; internal self-invocation within the same object can bypass the proxy. The snippet focuses on responsibility boundaries and does not yet show exception mapping to HTTP 404, ownership checks, or full security configuration for other endpoints.

**Two separate permission checks:**

- Spring Security checks that the **HTTP principal** has `ROLE_DIRECTORY_READER`.
- The directory server checks that the **repository's bind account** can read the entry/attributes.

If the service account can read everything but the HTTP user lacks authorization, the API must still deny the request. If the HTTP user is authorized but the bind account is restricted by an ACL, LDAP may still return no data.

## 10. Security Mistakes to Avoid

| Mistake | Consequence | Proper design |
| --- | --- | --- |
| Using a directory admin account as the search account. | If credentials leak, the blast radius is massive. | Dedicated technical account with minimal read ACLs. |
| Granting the search account read access to `userPassword` when using bind auth. | Unnecessary exposure of sensitive data. | Authenticate via user bind; do not read password hashes. |
| Passing the user's credentials into the default repository. | Mixes authentication identity with data context; complicates pooling and auditing. | Configure distinct contexts for authentication and data access. |
| Putting the service account password in `application.yml` and committing it. | Secret leaked in Git, build artifacts, or logs. | Secret manager, environment variables, credential rotation. |
| Using unencrypted `ldap://` to verify passwords. | Credentials can be eavesdropped. | Proper LDAPS/StartTLS with CA/hostname verification. |
| Searching users from the directory root with an unconstrained filter. | Matches service accounts, duplicate usernames, heavy load. | Narrow base, specific filter, search and data limits. |
| Concatenating username into a filter string. | LDAP filter injection or altered query semantics. | Use `{0}` with Spring Security APIs and context-appropriate query builders/escaping. |
| Returning "account does not exist" distinctly from "wrong password". | Enables valid username enumeration. | Generic login message for callers, controlled internal logs. |
| Assuming a successful bind grants all permissions. | Users outside groups still access APIs. | Check authorities and object-level policies. |
| Unlimited retries when LDAP rejects a bind. | Can trigger account lockouts or directory overload. | Rate limiting, brute-force protection, backoff, monitoring. |

### Filter Escaping and Scope Restriction

`(uid={0})` is a filter template for usernames, not an authorization to choose arbitrary attributes or bases. If an API accepts a branch or field parameter, enforce a server-defined allowlist. Never let users directly control `userSearchBase` or `userSearchFilter` from a request. DNs and LDAP filters have different escaping rules; use the appropriate API for each.

### Technical Accounts Also Have a Lifecycle

A service account needs an owner, a clear scope of use, processes for provisioning/revoking/rotating passwords, bind auditing, and alerts before credentials expire. When rotating secrets, test both user search and group search against every standby LDAP endpoint so the application does not succeed on one server while failing on another due to replication lag or differing ACLs.

## 11. Verifying Each Layer with LDAP Tools

Before blaming Spring Security, verify the test directory independently of Java code. The following commands require OpenLDAP command-line tools and an authorized account.

### 11.1. Can the Service Account Find the User?

~~~bash
ldapsearch -LLL -x \
  -H "ldaps://ldap.example.org:636" \
  -D "cn=app-auth-search,ou=services,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s sub \
  "(&(objectClass=inetOrgPerson)(uid=lan))" dn uid cn
~~~

`-W` prompts for the password instead of putting it on the command line. Succeeding on Lan's entry proves **the search account can read the DN and requested fields** under the active base/filter. It does not prove Lan's password is valid.

### 11.2. Binding with the User's DN and Password

~~~bash
ldapwhoami -x \
  -H "ldaps://ldap.example.org:636" \
  -D "uid=lan,ou=people,dc=example,dc=org" -W
~~~

At this step, enter **Lan's password** at the prompt, not `app-auth-search`'s password. If the bind succeeds, the directory accepts Lan's credentials under current policy. Never use someone else's account or a production directory outside authorized scope.

If the user's DN is `cn=Lan Nguyen,ou=staff,...` rather than `uid=lan,...`, use the **actual DN retrieved from the previous step**; guessing the DN from the username can produce wrong results.

### 11.3. Checking the Service Account's Group Search

~~~bash
ldapsearch -LLL -x \
  -H "ldaps://ldap.example.org:636" \
  -D "cn=app-auth-search,ou=services,dc=example,dc=org" -W \
  -b "ou=groups,dc=example,dc=org" -s sub \
  "(uniqueMember=uid=lan,ou=people,dc=example,dc=org)" dn cn
~~~

This command checks groups under the illustrative schema. If `DIRECTORY_READER` is missing, inspect `uniqueMember`, group location, ACLs, nested groups, and how Spring Security maps groups to authorities. An empty group search does not turn a user bind into a wrong-password error; it affects the authorities loaded after authentication.

### 11.4. Testing Over HTTP

With the test application running HTTPS:

~~~bash
curl -i --user lan \
  https://localhost:8443/api/directory/people/lan
~~~

`curl --user lan` prompts for the password in a standard CLI environment. Test Lan with the right password and group; Minh with the right password and no group; a wrong password; a non-existent user; and a service account whose search permission has been revoked.

In a typical HTTP Basic configuration, wrong or missing credentials return **HTTP 401**, while an authenticated account lacking the role returns **HTTP 403**. Backend LDAP failures caused by network, TLS, or service account bind errors may be mapped by the application to service errors; do not conclude that every LDAP failure is a wrong user password.

## 12. Step-by-Step Troubleshooting

| Symptom | Primary suspect | Check |
| --- | --- | --- |
| Service bind in `ldapsearch` fails with code **49**. | Service account DN/secret or account status. | Verify credentials via secret manager, account policy, and server. |
| Service bind works, user search returns empty. | User search base/filter, schema, attribute name, ACL, or entry truly missing. | Run the exact base/filter with that account on the server. |
| Search finds multiple entries with the same username. | Login identifier is not unique within search scope. | Narrow base, fix data/identity convention; never pick arbitrarily. |
| User search succeeds, user bind returns code **49**. | Wrong user password, locked/expired account, or directory policy. | Check user status through an authorized procedure. |
| User bind succeeds but user has no roles. | Group search base/filter, `uniqueMember`, role prefix, nested groups, ACL. | Query groups independently with the service account. |
| Valid login but endpoint returns **403**. | `hasRole` mismatch with `GrantedAuthority` or another policy. | Inspect mapped authorities in tests/debug while protecting PII. |
| LDAP code **50** during entry/group search. | ACL of the bound account lacks permission. | Check read/search policy on branch and attributes. |
| LDAP code **32**. | DN/base does not exist, branch moved, or policy hides entry. | Confirm DN tree, relative base, and search scope. |
| `SSLHandshakeException`/timeout. | TLS, DNS, firewall, truststore, or endpoint. | Verify certificates/hostname/network and JVM configuration. |
| Repository returns empty even though user logged in. | Data context differs from auth context; repository base/ACL/filter differs. | Separate and compare both search paths. |

**Codes 49/50/32 are LDAP result codes**, whereas 401/403 are HTTP status codes; they belong to different layers. An empty search result does not prove with certainty that an account does not exist, since ACLs and search bases can also prevent an entry from appearing.

## 13. Designing Integration Tests

Prepare a test directory containing at least:

- User **Lan** with a valid password and membership in `DIRECTORY_READER`.
- User **Minh** with a valid password who is not in the group.
- A user in another OU that the filter is not permitted to search.
- A service account that can read users but **cannot read** groups, to test missing permissions.
- A read-only account for Spring Data LDAP queries and, if needed, a separate write account.

### Test Matrix

| Case | User search via service account | User bind | Group search | Expected outcome |
| --- | --- | --- | --- | --- |
| Lan, right password, in group. | Finds one exact DN. | Succeeded. | Gets `DIRECTORY_READER`. | Authorized to call protected GET. |
| Lan, wrong password. | May find exact DN. | Failed. | Does not load authorities for a valid login. | Login rejected. |
| Minh, right password, no group. | Finds DN. | Succeeded. | Lacks required role. | HTTP 403 on role-protected endpoint. |
| User outside search base. | Not found. | No matching DN to bind in search flow. | No authorities loaded. | Authentication rejected per config; inspect internal logs. |
| Service account loses user search permission. | Error or empty per server/ACL. | May not reach bind step. | Undetermined. | Does not grant access; surfaces operational error. |
| Service account loses group search permission. | Still finds DN. | May succeed. | Missing/errored groups. | Does not grant missing role; logs configuration error. |
| Group renamed or attribute changed. | Still finds user. | Succeeded. | Mapping fails to match. | Re-check `cn`/`member`/`uniqueMember` settings. |
| Repository uses read-only bind account. | Auth search independent. | Auth may succeed. | Mapping independent. | Reads only attributes granted to the data account. |

Tests should observe both **HTTP status codes** and **actual LDAP binds/searches** (via permitted server/proxy logs) so authentication is not confused with data reads. When inspecting logs, never print passwords, tokens, hashes, or full personal attributes.

### Directory-Independent Policy Unit Tests

Include tests verifying that `hasRole("DIRECTORY_READER")` admits Lan and denies Minh, even when a stubbed repository returns entries for both. This proves **data access does not replace authorization**.

Integration tests are required to verify real directory ACLs, user bind behavior, group schemas, and Spring Security's DN/authority mapping. Never conclude the entire login flow is secure solely because a mocked `LdapRepository.findByUid` returns the expected result.

## 14. Scenario Exercise

An internal application has the following LDAP layout:

~~~text
dc=company,dc=internal
├── ou=employees
│   └── cn=Mai Le           uid=mai
├── ou=roles
│   └── cn=HR_VIEWER
└── ou=technical
    └── cn=app-searcher
~~~

`cn=app-searcher,ou=technical,dc=company,dc=internal` has permission to search entries in `ou=employees` and read memberships in `ou=roles`. Employee Mai logs in with `uid=mai`, though her full DN is `cn=Mai Le,ou=employees,dc=company,dc=internal`.

**Questions:**

1. Why can't the login DN always be built using the pattern `uid={0},ou=employees,...`? Explain how to use search base/filter to find the real DN.
2. In search-based bind authentication, which steps run with the service account and which step uses Mai's DN + password?
3. If the service account can find users but cannot read groups, will logging in with the right password automatically grant `ROLE_HR_VIEWER`?
4. If the application calls `LdapRepository.findByUid("mai")` and finds the entry, can the request be considered authenticated as Mai?
5. If Mai logs in successfully without `HR_VIEWER`, may the system return the HR directory simply because the repository account has a read ACL?
6. Build a test matrix covering: wrong password for Mai, wrong secret for service account, wrong user search base, wrong group filter, missing ACL permission, and untrusted LDAPS certificate.
7. When the organization decides to split one shared technical account into `app-auth-search` and `app-data-reader`, what must change in contexts, permissions, and tests?

**Suggested answers:**

- The real DN uses `cn=Mai Le`, not `uid=mai`; search inside `ou=employees` with filter `(uid={0})`, then bind with the returned DN.
- The service account performs user search and possibly group search; user bind verifies Mai's password.
- Without a valid group result, `ROLE_HR_VIEWER` is not automatically created.
- The repository only reads data; it does not authenticate the HTTP caller.
- Spring Security must still enforce roles/policies independently of the data account's ACL.
- Each failure must be verified at the proper layer: service bind, user search, user bind, group search, authorization, and TLS.
- Separate the two `ContextSource`/bind DNs and wire each to the auth/data components, grant least-privilege ACLs, and test both flows against a real directory.

## 15. Key Takeaways

In LDAP bind authentication, **the service account is used to locate the user** when the application only knows the username and needs to determine the actual DN. Afterward, **the directory verifies credentials via user bind**; Spring Security can look up groups and map them to roles/authorities to govern API access.

**A service account finding a DN is not the logging-in user; a repository finding an entry is not authentication.** Restrict search bases, filters, and ACLs, enforce TLS, keep secrets safe, separate auth and data contexts when permissions differ, and verify step by step: service bind → user search → user bind → group search → authorization → repository. That is how to combine Spring Security with Spring Data LDAP safely and diagnosably.

### References

- [Spring Security Reference — LDAP Authentication](https://docs.spring.io/spring-security/reference/servlet/authentication/passwords/ldap.html)
- [Spring Security Reference — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html)
- [Spring Security Reference — LDAP Authorities](https://docs.spring.io/spring-security/reference/servlet/authentication/passwords/ldap.html)
- [Spring LDAP Reference — Basic Usage](https://docs.spring.io/spring-ldap/reference/basic.html)
- [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/)
- [RFC 4511 — LDAPv3 Bind and Search](https://www.rfc-editor.org/rfc/rfc4511)
- [RFC 4513 — LDAP Authentication Methods and Security Mechanisms](https://www.rfc-editor.org/rfc/rfc4513)
