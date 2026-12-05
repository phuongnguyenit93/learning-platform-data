# Configuring URL, Base DN, and Connection Account

Spring Data LDAP helps Java applications work with an LDAP directory service via `LdapTemplate` or repositories, mapping hierarchical entries to Java objects and performing queries/CRUD operations. Before writing a repository, you need to configure the **right server**, the **right search root**, and the **right identity used to connect**. These three groups of information are independent of one another, yet together they determine whether the application can read the directory.

## 1. Learning Objectives

After this lesson, you can:

- Distinguish between LDAP URL, `base DN`, entry DN, and service account `bind DN`.
- Configure `spring.ldap.urls`, `spring.ldap.base`, `spring.ldap.username`, and `spring.ldap.password` in Spring Boot.
- Explain why a repository/`LdapTemplate` searches in the right LDAP branch, as well as how to recognize misconfiguration.
- Verify connectivity, authentication, and access permissions with `ldapsearch`; apply TLS, secret management, and safe filters.

## 2. Four Easily Confused Concepts

LDAP stores data as an **entry** with a **distinguished name (DN)**. The DN describes the identifying path of an entry in the directory tree; each component such as `dc`, `ou`, `uid`, `cn` is a *relative distinguished name* (RDN).

Suppose the sample directory has the following structure:

~~~text
dc=example,dc=org                       <- data root
├── ou=people                           <- users branch
│   └── uid=lan                         <- a user entry
└── ou=system                           <- service accounts branch
    └── cn=svc-reader                   <- account used by the application to bind
~~~

The full DN of user `lan` is:

~~~text
uid=lan,ou=people,dc=example,dc=org
~~~

| Component | Example | Role |
| --- | --- | --- |
| **LDAP URL** | `ldaps://ldap.example.org:636` | Server address, protocol, and connection port. |
| **Base DN** | `dc=example,dc=org` | Relative root from which `LdapTemplate`/repository operations typically start. |
| **Entry DN** | `uid=lan,ou=people,dc=example,dc=org` | Identifies a specific entry in the LDAP tree. |
| **Bind DN** | `cn=svc-reader,ou=system,dc=example,dc=org` | Identity used by the application to authenticate with the server, along with a password. |

For example, if the `base DN` is `dc=example,dc=org` and a query uses the relative base `ou=people`, the actual search scope is the `ou=people,dc=example,dc=org` branch. Setting the `base DN` does not move entries in the directory.

**Important distinction:** The Bind DN can belong to a different branch from where you search for users. Do not use `uid=lan,...` as the connection account just because you want to read information about user `lan`. In many applications, a dedicated service account with minimal read permissions is sufficient; if the use case requires authenticating each user's password, that is a separate authentication flow.

## 3. Choosing the LDAP URL

The URL points to the directory server endpoint:

~~~text
ldap://ldap.example.org:389
ldaps://ldap.example.org:636
ldap://localhost:1389
~~~

- `ldap://` typically uses port **389**. This connection is **not encrypted by default**; to encrypt it with StartTLS, you must configure connection upgrade separately and ensure the server supports it.
- `ldaps://` typically uses port **636** and establishes TLS immediately upon connection. The application must trust the server's certificate and verify its hostname.
- The port depends on the actual server configuration and does not have to be the default port. `localhost:1389` is commonly a test port or a port mapped from a container.
- `spring.ldap.urls` can declare multiple endpoints in a single configuration; it should not be assumed to automatically load-balance or guarantee failover in every case.

For a typical Spring Boot configuration, place the **endpoint** in `urls` and the **data root** in `base`. Do not mix DNs, search filters, or passwords into the server URL string.

## 4. Configuring Spring Boot with `application.yml`

Add the Spring Data LDAP starter (for example, Gradle Kotlin DSL):

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-ldap")
}
~~~

Then declare `src/main/resources/application.yml`:

~~~yaml
spring:
  ldap:
    urls:
      - ${LDAP_URL}
    base: ${LDAP_BASE_DN}
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
~~~

Sample environment variables for **a test directory**:

~~~dotenv
LDAP_URL=ldap://localhost:1389
LDAP_BASE_DN=dc=example,dc=org
LDAP_BIND_DN=cn=svc-reader,ou=system,dc=example,dc=org
LDAP_BIND_PASSWORD=<separately-provisioned-password>
~~~

These are **example values**; they only work if the directory actually has the corresponding base DN, bind account, and password. In a production environment, prefer `ldaps://` or properly configured StartTLS. Supply the password variable via a secret manager or the runtime environment's secret mechanism; do not commit secrets to Git or print them in logs.

| Property | Meaning | What to check |
| --- | --- | --- |
| `spring.ldap.urls` | One or more LDAP server URLs. | Scheme, hostname, DNS, port, firewall, and TLS. |
| `spring.ldap.base` | DN suffix used as the root for LDAP operations. | Root entry exists; target branches are under this root. |
| `spring.ldap.username` | Identity used to bind. Example uses a full DN. | Correct account; identifier format accepted by the server. |
| `spring.ldap.password` | Password of the bind identity. | Provided via secret; not unintentionally left blank. |

Spring Boot uses these properties to auto-configure `LdapContextSource` and provide `LdapTemplate`. If repositories are in packages automatically scanned by Spring Boot, you can use LDAP repositories without manually rebuilding the connection. When placing repositories in another package, configure repository scanning appropriately, such as `@EnableLdapRepositories`.

You can also use the equivalent `application.properties`:

~~~properties
spring.ldap.urls=${LDAP_URL}
spring.ldap.base=${LDAP_BASE_DN}
spring.ldap.username=${LDAP_BIND_DN}
spring.ldap.password=${LDAP_BIND_PASSWORD}
~~~

### At what level should you choose `base DN`?

- `dc=example,dc=org`: can access related branches if the bind account's ACL permits.
- `ou=people,dc=example,dc=org`: suitable for applications that only search for users within this branch.
- `ou=system,dc=example,dc=org`: usually unsuitable for searching `ou=people` because the users branch lies outside the search root.

Choose a root narrow enough for the use case while still covering all required entries. If you set `spring.ldap.base=ou=people,dc=example,dc=org`, do not also add `ou=people` to queries/repositories, as that will construct an incorrect relative path.

## 5. How Does Base DN Affect Repositories?

With `spring.ldap.base=dc=example,dc=org`, the entry `uid=lan,ou=people,dc=example,dc=org` resides in the relative branch `ou=people`.

An example entity:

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

    public Name getDn() { return dn; }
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

When calling `personRepository.findByUid("lan")`, the repository maps LDAP attributes to `PersonEntry` and uses the shared connection configuration. `@Entry(base = "ou=people")` specifies the entity branch relative to the configured root. `@Id` must be a DN of type `javax.naming.Name` and use the `org.springframework.ldap.odm.annotations.Id` annotation; do not replace it with `org.springframework.data.annotation.Id`.

The `objectClasses` list and attributes are only an example for a directory using the `inetOrgPerson` schema. If the server uses Active Directory, a custom schema, or additional object classes, you must inspect the actual schema before mapping. `uid` is also not guaranteed to be unique across every directory; the application needs appropriate identification/uniqueness checks.

### Using the Same Connection with `LdapTemplate`

When you need direct control over search scope and criteria:

~~~java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.stereotype.Service;

@Service
public class PeopleDirectory {
    private final LdapTemplate ldapTemplate;

    public PeopleDirectory(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findCommonNames(String uid) {
        LdapQuery query = LdapQueryBuilder.query()
            .base("ou=people")
            .where("uid").is(uid);

        return ldapTemplate.search(
            query,
            (AttributesMapper<String>) attributes ->
                String.valueOf(attributes.get("cn").get())
        );
    }
}
~~~

`.base("ou=people")` is **relative** to `spring.ldap.base`. When the `uid` value comes from user input, use the filter builder API such as `where("uid").is(uid)` to encode the value according to LDAP rules. Avoid string concatenation like `"(uid=" + uid + ")"` or passing untrusted data into raw filters. If constructing a DN from dynamic data, use the `Name`/`LdapNameBuilder` API to handle special characters in RDNs.

## 6. Verifying from Network to Read Permissions

You should verify each layer: **server reachable → valid TLS → bind succeeds → base DN exists → entry found → sufficient attribute read permissions**.

For example, using the `ldapsearch` command-line tool on a machine with OpenLDAP client. For an LDAPS server:

~~~bash
# 1. Check the root entry and authenticate the service account
ldapsearch -LLL -x \
  -H "ldaps://ldap.example.org:636" \
  -D "cn=svc-reader,ou=system,dc=example,dc=org" -W \
  -b "dc=example,dc=org" -s base \
  "(objectClass=*)" dn

# 2. Search for a user under the actual branch
ldapsearch -LLL -x \
  -H "ldaps://ldap.example.org:636" \
  -D "cn=svc-reader,ou=system,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s sub \
  "(uid=lan)" dn uid cn
~~~

The `-W` option prompts for the password interactively, avoiding storing the password in command history or process lists. `-s base` checks only the root entry, while `-s sub` searches the entire subtree. When using StartTLS over an `ldap://` connection, the OpenLDAP tool typically uses `-ZZ` to **require** a TLS upgrade; this does not mean Spring Boot is already configured for StartTLS either.

Note: `ldapsearch` and the JVM may use **different certificate truststores**. A successful CLI command does not prove Java trusts the LDAP certificate.

### Example of Interpreting Results

If `ldapsearch` can read `uid=lan` in `ou=people` but `findByUid("lan")` returns empty, check `spring.ldap.base`, `@Entry(base=...)`, object classes, and the `uid` attribute name. If even the CLI command cannot bind, resolve URL/TLS/account/permissions before modifying repository code.

## 7. Securing Connections and Credentials

1. **Transport encryption:** use LDAPS with a valid certificate or explicitly configured StartTLS. Plain `ldap://` does not protect the bind password from eavesdropping on the wire.
2. **Certificate verification:** trust the CA via an appropriate truststore/SSL bundle; verify the hostname. Do not disable certificate verification to "fix" connection errors.
3. **Least privilege:** use a service account permitted to read only the necessary branches/attributes. Grant write permissions only when the application actually requires CRUD operations.
4. **Secret management:** load passwords from environment variables/secret managers, restrict secret access and lifecycle, and never hardcode them in source code.
5. **Safe filters and DNs:** use query builders for filter values and DN builders for dynamic data; do not construct filters/DNs via direct string concatenation.
6. **Resource limits:** set appropriate connection/read timeouts (you can use JNDI options via `spring.ldap.base-environment`) and restrict search scope and result counts according to system requirements.

In Spring Boot versions that support SSL configuration for LDAP, you can use `spring.ldap.ssl.bundle` together with an `ldaps://` URL to specify trust material. The SSL bundle mechanism does not automatically set up StartTLS over `ldap://`; StartTLS requires a separately configured authentication/connection strategy, such as an appropriate `DirContextAuthenticationStrategy`.

## 8. Quick Troubleshooting Table

| Symptom | Common Cause | How to Check |
| --- | --- | --- |
| Connection refused/timeout | Wrong hostname, port, network, or firewall. | Verify `spring.ldap.urls`, DNS, LDAP port, and network path. |
| `SSLHandshakeException` | Untrusted CA, wrong hostname/expired certificate, or missing TLS configuration. | Inspect the certificate, JVM truststore, and `ldaps://` URL. |
| LDAP result code **49** (`invalidCredentials`) | Invalid bind DN/account/password, or account locked/expired depending on server. | Test binding independently with `ldapsearch -W`; check the actually injected secret. |
| LDAP result code **32** (`noSuchObject`) | DN/search root does not exist or relative branch was joined incorrectly. | Review the DN tree; check `spring.ldap.base` and the query base. |
| LDAP result code **50** (`insufficientAccessRights`) | Bind account lacks ACL permissions for the operation. | Check read/write permissions of the account on the relevant branch. |
| Bind succeeds but query returns empty | Wrong branch, attribute, filter, or entity object class. | Run `ldapsearch` with the same base/filter; compare against the actual schema. |
| `InvalidNameException` or DN syntax error | Malformed DN structure or unescaped special characters. | Inspect the DN; use `LdapNameBuilder` or `LdapName`. |

LDAP error codes reflect responses from the server; log messages and specific error distinctions may vary between OpenLDAP, Active Directory, and other implementations.

## 9. Hands-on Exercise

Suppose the application needs to read personnel profiles under `ou=staff,dc=company,dc=internal` and the service account is `cn=app-reader,ou=services,dc=company,dc=internal`.

1. Configure the URL `ldaps://directory.company.internal:636`, base DN, and bind DN using environment variables.
2. Design an entity `@Entry(base = "ou=staff")` if `spring.ldap.base` is set to `dc=company,dc=internal`. State the full DN of entry `uid=an`.
3. Verify bind and user search using `ldapsearch -W`, then run an `LdapTemplate` or repository query.
4. Try mistakenly changing `spring.ldap.base` to `ou=services,dc=company,dc=internal`. Explain why the personnel query no longer searches the right branch.

**Suggested answer:** the application's base is `dc=company,dc=internal`; the bind DN is `cn=app-reader,ou=services,dc=company,dc=internal`; the full DN of `an` is `uid=an,ou=staff,dc=company,dc=internal`. If you change the base to `ou=services,...`, `ou=staff` does not lie under the new base. The bind password must only be retrieved from a valid environment secret.

## 10. Key Takeaways

When a Spring Data LDAP application "cannot find a user", do not rush to modify the repository. Verify in order: **LDAP URL → TLS → bind DN/password → base DN → query branch → filter/schema → ACL**. Properly configuring the three inputs—URL, base DN, and bind account—is the foundation for reliable LDAP entry mapping, querying, and CRUD operations.

### References

- [Spring Boot — Working with NoSQL Technologies, LDAP](https://docs.spring.io/spring-boot/reference/data/nosql.html)
- [Spring Data LDAP — Configuration](https://docs.spring.io/spring-data/ldap/reference/ldap/configuration.html)
- [Spring LDAP — Object-Directory Mapping](https://docs.spring.io/spring-ldap/reference/odm.html)
- [Spring LDAP — Advanced LDAP Queries](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html)
