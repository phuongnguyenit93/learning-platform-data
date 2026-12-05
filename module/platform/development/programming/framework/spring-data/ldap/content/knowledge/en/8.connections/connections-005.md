# Passing Environment Properties to JNDI

When a **Spring Data LDAP** application accesses an LDAP directory, operations typically pass through several layers: Spring's repository or **LdapTemplate**, the **ContextSource** managing contexts, and then the JDK's **JNDI LDAP provider**. JNDI needs to know which server to connect to, how to authenticate, whether timeouts apply, how to handle referrals, and which LDAP attributes must be read in binary form. These settings are passed to the provider as **JNDI environment properties**.

This lesson belongs to the **Connections** chapter and focuses on properly passing environment properties from **Java**, **Spring LDAP**, and **Spring Boot**. Learners will distinguish standard JNDI properties from LDAP provider-specific properties, configure **LdapContextSource**, protect bind passwords, verify timeouts, read binary attributes such as Active Directory's **objectGUID**, troubleshoot cases where configuration has no effect, and verify with integration tests.

> **Key idea:** A JNDI environment property is a **client/provider** setting, not an attribute of an LDAP entry. Declaring a key in the environment does not create a **DN, objectClass**, user data, or **ACL** permissions on the server.

## 1. Where Does the JNDI Environment Sit in Spring Data LDAP?

**JNDI (Java Naming and Directory Interface)** is the Java API for accessing naming and directory services. When working with LDAP, the JDK's default provider uses environment information to create a **DirContext/LdapContext** and perform operations such as **search**, **lookup**, **bind**, **modify**, **add**, and **delete**.

~~~mermaid
flowchart TB
  A["Spring service"] --> B["Spring Data LDAP: LdapRepository"]
  A --> C["Spring LDAP: LdapTemplate"]
  B --> C
  C --> D["ContextSource: LdapContextSource"]
  E["JNDI environment: URL, auth, timeout, referral, binary attrs"] --> D
  D --> F["JDK JNDI provider"]
  F --> G[("LDAP server: schema, DN, ACL, entry")]
  H["Spring Boot: spring.ldap.* + base-environment"] -. "Bean configuration" .-> D
~~~

| Component | Responsibility | Example |
| --- | --- | --- |
| **Spring Data LDAP Repository** | Maps entries to domain objects, supports repository methods | **findByUid(...)**, **save(...)** |
| **LdapTemplate** | Sends LDAP queries or operations with flexible APIs | **search(...)**, **modifyAttributes(...)** |
| **ContextSource** | Provides contexts based on base DN, endpoint, and credentials | **LdapContextSource** |
| **JNDI environment** | Configures how the client/provider sets up and uses contexts | **java.naming.provider.url**, **com.sun.jndi.ldap.read.timeout** |
| **LDAP server** | Authenticates bind, executes queries per schema/ACL, returns entries | OpenLDAP, Active Directory |

This diagram helps avoid a common misconception: **LdapRepository does not have a network property set isolated from all other configuration**. When repositories and `LdapTemplate` share the same `ContextSource`/JNDI provider, the environment properties passed by `ContextSource` to JNDI typically affect both.

## 2. What Is the InitialDirContext Environment?

JNDI uses a set of **property name → value** pairs when initializing a context. A typical API pattern is:

~~~java
import java.util.Hashtable;
import javax.naming.Context;
import javax.naming.directory.DirContext;
import javax.naming.directory.InitialDirContext;

Hashtable<String, Object> environment = new Hashtable<>();
environment.put(
    Context.INITIAL_CONTEXT_FACTORY,
    "com.sun.jndi.ldap.LdapCtxFactory"
);
environment.put(
    Context.PROVIDER_URL,
    "ldaps://ldap.lab.example:636"
);

DirContext context = new InitialDirContext(environment);
try {
    // LDAP lookup/search/modify...
} finally {
    context.close();
}
~~~

This snippet illustrates how to pass the environment; a production-ready example also needs a **bind** policy, CA/truststore, TLS verification, and proper error handling. Each property has **its own semantics**, and the value types accepted by the provider may vary.

### 2.1. Standard JNDI Properties Group

These keys are defined as constants in **javax.naming.Context**:

| Java Constant | Key String | Meaning |
| --- | --- | --- |
| **Context.INITIAL_CONTEXT_FACTORY** | **java.naming.factory.initial** | Selects the initial context factory; for the JDK LDAP provider it is usually **com.sun.jndi.ldap.LdapCtxFactory** |
| **Context.PROVIDER_URL** | **java.naming.provider.url** | LDAP service address, e.g. **ldaps://ldap.lab.example:636** |
| **Context.SECURITY_AUTHENTICATION** | **java.naming.security.authentication** | Authentication mechanism, e.g. **simple** or a supported SASL mechanism |
| **Context.SECURITY_PRINCIPAL** | **java.naming.security.principal** | Bind identity, usually the DN of a service account |
| **Context.SECURITY_CREDENTIALS** | **java.naming.security.credentials** | Credentials; must never be logged or committed to source |
| **Context.REFERRAL** | **java.naming.referral** | Policy for handling LDAP referrals: **follow**, **throw**, **ignore** |
| **Context.SECURITY_PROTOCOL** | **java.naming.security.protocol** | Security property per JNDI provider; does not arbitrarily replace TLS/truststore configuration |

**javax.naming** remains the JNDI package in modern JDKs, even when a Spring project uses **jakarta.*** packages in other layers. JNDI belongs to the Java **java.naming** module, not a separate Maven dependency you install.

### 2.2. JDK LDAP Provider-Specific Properties Group

These are not constants in `Context`, but provider-specific key names:

| Key | Example Value | Purpose |
| --- | --- | --- |
| **com.sun.jndi.ldap.connect.timeout** | **"3000"** | Limits waiting to open TCP; can affect waiting to borrow a connection from the native JNDI pool |
| **com.sun.jndi.ldap.read.timeout** | **"5000"** | Limits waiting for an LDAP response |
| **java.naming.ldap.attributes.binary** | **"objectGUID objectSid"** | Requests these attributes to be returned as **byte[]** from the provider |
| **com.sun.jndi.ldap.connect.pool** | **"true"** | Requests native LDAP connection pooling when supported by the provider |

The timeout values here are in **milliseconds** and passed as **numeric strings**; do not pass **"3s"** or **"PT3S"** for these two timeout keys. Avoid enabling pooling by default if the application uses **StartTLS**, alters authentication state, or has special security requirements; understand provider compatibility conditions and test thoroughly.

**Portability:** keys under **com.sun.jndi.ldap.*** reflect the behavior of the JDK's LDAP provider, not part of the LDAP protocol. If the application switches to another LDAP SDK, equivalent configuration may need to use that SDK's own API.

## 3. Distinguishing JNDI Environment, Spring Config, and LDAP Entry Attributes

The three kinds of "properties" below are frequently confused:

| Kind | Where It Appears | Example | Function |
| --- | --- | --- | --- |
| **JNDI Environment** | Hashtable or ContextSource base environment | **com.sun.jndi.ldap.read.timeout** | Tunes client/provider behavior |
| **Spring application properties** | application.yml / application.properties | **spring.ldap.urls**, **spring.ldap.base** | Configures Spring Boot-managed beans |
| **LDAP entry attributes** | Directory data by DN and objectClass | **uid**, **cn**, **sn**, **mail**, **member** | Business data stored and returned by the LDAP server |

For example, adding:

~~~text
com.sun.jndi.ldap.read.timeout = 5000
~~~

only affects waiting for responses. It **does not add** a **read.timeout** attribute to an LDAP entry. Conversely, adding **@Attribute(name = "mail")** to a Java entity does not alter the environment properties of `ContextSource`.

This distinction matters especially for CRUD: configuring timeouts helps connections fail fast, while **save** operations must still conform to **schema**, **DN**, **objectClass**, and **ACLs** on the directory server.

## 4. Initializing JNDI Directly with a Full Environment

Example of a Java program performing a user search with **simple bind over LDAPS**, setting timeouts, referral policy, and a parameterized filter:

~~~java
import java.util.Hashtable;
import java.util.Objects;
import javax.naming.Context;
import javax.naming.NamingEnumeration;
import javax.naming.NamingException;
import javax.naming.directory.DirContext;
import javax.naming.directory.InitialDirContext;
import javax.naming.directory.SearchControls;
import javax.naming.directory.SearchResult;

public final class JndiEnvironmentExample {
    private JndiEnvironmentExample() {}

    public static void main(String[] args) throws NamingException {
        String password = Objects.requireNonNull(
            System.getenv("LDAP_BIND_PASSWORD"),
            "LDAP_BIND_PASSWORD is required"
        );

        Hashtable<String, Object> env = new Hashtable<>();
        env.put(Context.INITIAL_CONTEXT_FACTORY,
            "com.sun.jndi.ldap.LdapCtxFactory");
        env.put(Context.PROVIDER_URL,
            "ldaps://ldap.lab.example:636");
        env.put(Context.SECURITY_AUTHENTICATION, "simple");
        env.put(Context.SECURITY_PRINCIPAL,
            "uid=reader,ou=services,dc=lab,dc=example");
        env.put(Context.SECURITY_CREDENTIALS, password);

        env.put("com.sun.jndi.ldap.connect.timeout", "3000");
        env.put("com.sun.jndi.ldap.read.timeout", "5000");
        env.put(Context.REFERRAL, "throw");

        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
        controls.setReturningAttributes(
            new String[]{"uid", "cn", "mail"});
        controls.setCountLimit(100);
        controls.setTimeLimit(4000);

        DirContext ctx = null;
        NamingEnumeration<SearchResult> cursor = null;
        try {
            ctx = new InitialDirContext(env);
            cursor = ctx.search(
                "ou=people,dc=lab,dc=example",
                "(uid={0})",
                new Object[]{"linh"},
                controls
            );

            while (cursor.hasMore()) {
                SearchResult result = cursor.next();
                System.out.println(result.getNameInNamespace());
            }
        } finally {
            try {
                if (cursor != null) {
                    cursor.close();
                }
            } finally {
                if (ctx != null) {
                    ctx.close();
                }
            }
        }
    }
}
~~~

**Explanation:**

1. **Context.INITIAL_CONTEXT_FACTORY** selects how the context is initialized. Do not use a factory from another provider when targeting the JDK's LDAP provider.
2. **Context.PROVIDER_URL** uses an **ldaps://** endpoint. The server and certificate must be valid against the JVM truststore; the JNDI environment does not install trusted CAs on its own.
3. **SECURITY_PRINCIPAL** is the DN used to bind; **SECURITY_CREDENTIALS** is read from an environment variable, never hardcoded or logged.
4. **connect.timeout** and **read.timeout** bound two different phases, not a total deadline for the entire operation.
5. **Context.REFERRAL = "throw"** tells the program to handle referrals via exceptions instead of automatically following another server; actual handling depends on the provider and server response.
6. **controls.setTimeLimit(...)** sets the **search time limit**, distinct from the two timeouts above.
7. **(uid={0})** with filter arguments lets the provider escape input according to LDAP filter syntax, safer than arbitrary string concatenation.
8. Close **NamingEnumeration** and **DirContext** in **finally**, even when network errors or LDAP exceptions occur.

**Never use simple bind over unencrypted ldap:// on a real network.** If an organization uses StartTLS instead of LDAPS, StartTLS and TLS verification must be completed in the proper order before sending passwords.

## 5. Spring LDAP: Passing Environment via LdapContextSource

Most Spring Data LDAP applications do not directly instantiate **InitialDirContext** on every request. They use **LdapContextSource** as a shared context source. To pass additional properties to the JNDI provider, Spring LDAP provides **setBaseEnvironmentProperties(...)**.

~~~java
import java.util.HashMap;
import java.util.Map;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration(proxyBeanMethods = false)
public class DirectoryLdapConfiguration {
    @Bean
    LdapContextSource ldapContextSource(
            @Value("${directory.ldap.url}") String url,
            @Value("${directory.ldap.base}") String base,
            @Value("${directory.ldap.bind-dn}") String bindDn,
            @Value("${directory.ldap.bind-password}") String password) {

        Map<String, Object> extra = new HashMap<>();
        extra.put("com.sun.jndi.ldap.connect.timeout", "3000");
        extra.put("com.sun.jndi.ldap.read.timeout", "5000");
        extra.put("java.naming.referral", "throw");

        LdapContextSource source = new LdapContextSource();
        source.setUrl(url);
        source.setBase(base);
        source.setUserDn(bindDn);
        source.setPassword(password);
        source.setBaseEnvironmentProperties(extra);
        return source;
    }

    @Bean
    LdapTemplate ldapTemplate(LdapContextSource source) {
        return new LdapTemplate(source);
    }
}
~~~

Example dedicated configuration for the bean above (used **instead of** the corresponding LDAP auto-configuration):

~~~yaml
directory:
  ldap:
    url: "ldaps://ldap.lab.example:636"
    base: "dc=lab,dc=example"
    bind-dn: "uid=reader,ou=services,dc=lab,dc=example"
    bind-password: "${LDAP_BIND_PASSWORD}"
~~~

Spring manages the bean lifecycle and executes the required initialization steps of **LdapContextSource**. If you use the object manually outside Spring, you must invoke the initialization step required by the API yourself.

### 5.1. Why Use setBaseEnvironmentProperties?

Spring LDAP constructs contexts with endpoint details, base DN, bind account, and core settings. **setBaseEnvironmentProperties** allows supplying additional properties to the JNDI LDAP provider without repeatedly constructing a `Hashtable` in every service.

You do not need to duplicate all authentication fields in this map if **setUserDn(...)** and **setPassword(...)** are already called. In particular, avoid configuring **SECURITY_CREDENTIALS** in multiple places where it becomes unclear which value takes effect.

**Note:** If a Spring Boot application defines a custom **LdapContextSource** bean or uses multiple `ContextSource` beans, verify explicitly which bean repositories and templates use. Adding timeouts to **one** bean does not propagate them to other contexts.

### 5.2. ContextSource Base and Relative DNs

Suppose:

~~~text
LdapContextSource base = dc=lab,dc=example
LDAP entry DN          = uid=linh,ou=people,dc=lab,dc=example
~~~

In **LdapTemplate**, the search base can be:

~~~java
import static org.springframework.ldap.query.LdapQueryBuilder.query;

query().base("ou=people").where("uid").is("linh");
~~~

However, when calling **DirContext.search(...)** directly on an **InitialDirContext** created from a URL without setting a common base, the call generally requires the full DN **ou=people,dc=lab,dc=example**. Confusing the two mechanisms can produce a **DN with a duplicated suffix**, leading to **noSuchObject (32)**; that is not a timeout bug or an ignored environment property.

## 6. Spring Boot: spring.ldap.base-environment

With **Spring Boot** and the appropriate LDAP starter, additional JNDI properties can be passed via **spring.ldap.base-environment**. Complete example:

~~~yaml
spring:
  ldap:
    urls:
      - "ldaps://ldap.lab.example:636"
    base: "dc=lab,dc=example"
    username: "uid=reader,ou=services,dc=lab,dc=example"
    password: "${LDAP_BIND_PASSWORD}"
    base-environment:
      "[com.sun.jndi.ldap.connect.timeout]": "3000"
      "[com.sun.jndi.ldap.read.timeout]": "5000"
      "[java.naming.referral]": "throw"
~~~

In this example, **spring.ldap.urls**, **base**, **username**, and **password** are Spring Boot's configuration for the LDAP source; **base-environment** holds extra JNDI keys.

**Why do keys have square brackets and quotes?** Spring Boot's YAML-to-**Map** binding rules process key names. For dotted names like **com.sun.jndi.ldap.read.timeout**, the **"[...]"** syntax preserves the exact key during binding, avoiding splitting or misinterpreting a property name that must match the JNDI provider verbatim.

### 6.1. Equivalent in application.properties

~~~properties
spring.ldap.urls=ldaps://ldap.lab.example:636
spring.ldap.base=dc=lab,dc=example
spring.ldap.username=uid=reader,ou=services,dc=lab,dc=example
spring.ldap.password=${LDAP_BIND_PASSWORD}
spring.ldap.base-environment.[com.sun.jndi.ldap.connect.timeout]=3000
spring.ldap.base-environment.[com.sun.jndi.ldap.read.timeout]=5000
spring.ldap.base-environment.[java.naming.referral]=throw
~~~

Do not apply both the custom bean configuration from section 5 and auto-configuration from this section at the same time without knowing which bean is actually active. **A single consistent configuration source** avoids "edited the file but timeout did not change" bugs.

### 6.2. Map Property Is Not a Duration

Values inside **base-environment** are passed directly to the JNDI provider. For example:

~~~text
"3000" = 3000 milliseconds
"5000" = 5000 milliseconds
~~~

Do not substitute **3s**, **5s**, or a **Duration** object without checking provider support. Unlike some Spring Boot duration properties, **com.sun.jndi.ldap.connect.timeout** and **com.sun.jndi.ldap.read.timeout** are parsed by the JNDI LDAP provider as numeric millisecond strings.

### 6.3. Profiles and Configuration Overrides

In systems with **dev/staging/prod**, properties may come from:

- **application.yml** or **application-{profile}.yml**.
- Environment variables, command-line arguments, or a secret delivery system.
- Spring Boot configuration from a module or a custom-declared bean.

When configuration does not take effect, check the active profile, the winning property source, and the actual injected `ContextSource`, and **never print the entire configuration environment**, because it may contain bind passwords.

## 7. Controlling Referrals with Context.REFERRAL

An LDAP **referral** is information from a server suggesting that the client look up an entry on another LDAP server or naming context. They commonly appear in directories with multiple naming contexts or partitioned trees.

~~~text
LDAP server A
  └── Returns referral to LDAP server B
          └── Entry the application needs
~~~

The JNDI provider accepts **Context.REFERRAL**:

| Value | General Meaning | What to Watch Out For |
| --- | --- | --- |
| **follow** | Provider may automatically follow the referral | May open connections to another endpoint; must evaluate auth, TLS, timeouts, and trust |
| **throw** | Surfaces the referral to the application, typically via **ReferralException** | Appropriate when you want explicit control over endpoint redirection |
| **ignore** | Does not follow referrals automatically per provider setting | May result in **PartialResultException** or other server/provider-dependent behavior |

Example:

~~~java
environment.put(Context.REFERRAL, "throw");
~~~

Or via Spring Boot:

~~~yaml
spring:
  ldap:
    base-environment:
      "[java.naming.referral]": "throw"
~~~

**Do not blindly enable `follow`** in multi-domain environments. Verify whether the target server is trustworthy, whether its certificate is valid, how bind credentials are used or forwarded, and whether there is a risk of querying beyond authorized data boundaries. A successful bind to server A does not guarantee the user has permissions on server B.

### 7.1. Referral Is Not Equivalent to Search Scope

**SearchScope.SUBTREE** expands the search scope within the tree from the base DN according to search semantics; it does not guarantee automatically searching across every server or every naming context. If data resides behind a referral to another server, the application still needs an appropriate referral policy.

## 8. Requesting Binary Attributes with the Right Java Type

Some LDAP attributes contain binary data such as **jpegPhoto** or **Active Directory's objectGUID**. If the provider converts the data to a `String`, Java code can corrupt the bytes or hit a cast failure.

For the JNDI LDAP provider, the property:

~~~text
java.naming.ldap.attributes.binary = objectGUID objectSid
~~~

specifies the space-separated list of attribute names to return as **`byte[]`**.

Example for a Spring Boot application connecting to AD:

~~~yaml
spring:
  ldap:
    urls: "ldaps://dc1.corp.example.com:636"
    base: "DC=corp,DC=example,DC=com"
    username: "CN=LDAP Reader,OU=Services,DC=corp,DC=example,DC=com"
    password: "${LDAP_BIND_PASSWORD}"
    base-environment:
      "[java.naming.ldap.attributes.binary]": "objectGUID objectSid"
      "[com.sun.jndi.ldap.read.timeout]": "5000"
~~~

When JNDI returns the result:

~~~java
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

// 'attributes' comes from SearchResult.getAttributes().
Attribute objectGuid = attributes.get("objectGUID");
if (objectGuid == null) {
    throw new IllegalStateException("objectGUID not returned");
}

Object value = objectGuid.get();
if (!(value instanceof byte[] guidBytes) || guidBytes.length != 16) {
    throw new IllegalStateException("objectGUID must be 16 bytes");
}

// 'guidBytes' is a byte[] in Active Directory's binary format.
~~~

With **entryUUID** supported by OpenLDAP under RFC 4530, the result is typically read as a **UUID string** once that operational attribute is requested. Do not apply an AD byte converter indiscriminately to every LDAP identifier. Note that **AD's objectGUID uses a specific byte layout**: before creating a textual **java.util.UUID**, the first three fields must be converted from little-endian rather than reading all 16 bytes as a big-endian UUID.

**Do not add `objectGUID` into a regular OpenLDAP LDIF file** expecting the server to support that schema. Attribute names, syntax, and operational data differ across directory servers.

### 8.1. Binary Parameter and Search Filter Are Not the Same

**java.naming.ldap.attributes.binary** controls how the client **returns attribute values** to Java. It does not automatically format a search filter for `objectGUID`. If you need to search by GUID, encode the **16 bytes in AD format** and use JNDI **`byte[]`** filter arguments or RFC 4515 octet-escaped notation.

Therefore, in an AD environment, two separate things must be tested: **SearchResult receiving `objectGUID` as `byte[]`** and **filters querying by GUID being properly encoded**.

## 9. Timeouts: The Environment Affects Multiple Phases

Setting these two keys:

~~~java
env.put("com.sun.jndi.ldap.connect.timeout", "3000");
env.put("com.sun.jndi.ldap.read.timeout", "5000");
~~~

does not mean every repository user lookup finishes within exactly 5 seconds. Distinguish:

~~~mermaid
sequenceDiagram
  participant App as Spring/JNDI client
  participant Net as TCP/TLS
  participant Ldap as LDAP server
  App->>Net: TCP connect
  Note over App,Net: Connect timeout
  Net-->>App: Connected
  App->>Ldap: BindRequest
  Note over App,Ldap: Read timeout while waiting for BindResponse
  Ldap-->>App: BindResponse
  App->>Ldap: SearchRequest
  Note over App,Ldap: Read timeout while waiting for LDAP response
  Ldap-->>App: SearchResultEntry / Done
~~~

| Mechanism | Format | What Is Bounded? |
| --- | --- | --- |
| **connect.timeout** | Millisecond string | Wait time to open TCP; some native pool wait scenarios |
| **read.timeout** | Millisecond string | Wait time for an LDAP response from the provider |
| **SearchControls.setTimeLimit** | Millisecond integer | Bounds a single LDAP Search at the search API/provider layer |
| **HTTP/job timeout** | Framework-dependent | Overall task deadline per application policy |

For example, **SearchControls.setTimeLimit(4000)** is not a JNDI environment property. It is set on the search controls object and affects only the search operation using those `SearchControls`.

**Note:** A single search may involve multiple LDAP responses, multiple backup URLs, DNS/TLS, and connection pooling. These timeouts do not form a single cumulative deadline; measure actual duration and enforce application-level bounds when SLAs apply.

## 10. Native Connection Pooling: Do Not Confuse Properties

The JNDI provider has a native LDAP connection pooling mechanism. When using it, distinguish:

| Property | Scope | Role |
| --- | --- | --- |
| **com.sun.jndi.ldap.connect.pool** | Property on JNDI context | Requests that the context use native pooling if eligible |
| **com.sun.jndi.ldap.connect.pool.maxsize** | Provider JVM system property | Caps the number of connections in the pool per configuration |
| **com.sun.jndi.ldap.connect.pool.prefsize** | JVM system property | Preferred number of connections in the pool |
| **com.sun.jndi.ldap.connect.pool.timeout** | JVM system property | Idle duration before the pool may release a connection |
| **com.sun.jndi.ldap.connect.timeout** | JNDI environment | Limits TCP open and certain pool-wait scenarios |

Several pool configuration settings are read as **JVM system properties**, **not** keys you simply drop into **spring.ldap.base-environment**. Example JVM launch:

~~~bash
java -Dcom.sun.jndi.ldap.connect.pool.maxsize=20 \
     -Dcom.sun.jndi.ldap.connect.pool.prefsize=5 \
     -jar application.jar
~~~

Use these values only as syntax examples; pool sizing must be calculated from actual workload and directory limits. **Do not enable native pooling merely because request volume is high** without checking compatibility with **TLS/StartTLS**, bind identities, and context lifecycle management.

### 10.1. StartTLS and Pooling

**StartTLS** upgrades a plain LDAP connection to TLS; it can alter the socket and security state of a context. Native JNDI pooling does not necessarily track these state changes for safe reuse. Per Oracle's provider guide, avoid pooling contexts whose security state changes in ways the provider cannot manage.

If using **LDAPS**, **StartTLS**, custom socket factories, or SASL, consult the JDK and Spring LDAP docs for your exact version, test the context lifecycle in integration tests, and verify certificate/hostname validation. Never enable native pooling with a single property and assume every authentication mode is compatible.

## 11. Where Do Repositories and LdapTemplate Get Their Environment?

Example entity:

~~~java
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=people",
    objectClasses = {"top", "person", "organizationalPerson", "inetOrgPerson"}
)
public class DirectoryPerson {
    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    // Constructors and getters/setters omitted.
}
~~~

Repository:

~~~java
import java.util.Optional;
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository
        extends LdapRepository<DirectoryPerson> {
    Optional<DirectoryPerson> findByUid(String uid);
}
~~~

When a service calls:

~~~java
Optional<DirectoryPerson> result =
    personRepository.findByUid("linh");
~~~

the typical path is **repository → Spring LDAP → ContextSource → JNDI**. If `ContextSource` received a **read timeout** or **referral policy**, repository requests sent through that context are also governed by those corresponding client settings.

Points to remember:

- **@Id** in Spring LDAP ODM represents the entry's **DN**, not a UUID or auto-incrementing integer.
- **@Entry(base = "ou=people")** specifies the branch relative to **ContextSource base**, and does not define a new JNDI environment.
- **@Attribute(name = "uid")** maps an entry attribute to a Java field; it **does not** control JNDI bind or timeouts.
- If **PersonRepository** and **LdapTemplate** are backed by different `ContextSource` beans, differences in endpoint, bind DN, ACLs, timeouts, and referrals may occur.
- A repository bean initializing successfully **does not prove** the LDAP server is reachable. The real connection may only be opened when the first operation runs.

## 12. Verifying That the Environment Actually Takes Effect

When a property does not affect the application, trace from the **Spring configuration** layer down to the **LDAP request** instead of randomly increasing values.

### 12.1. Inspecting Non-Sensitive Properties

In an integration test with a configured **ContextSource** and running LDAP server, you can inspect the environment of the created context:

~~~java
import java.util.Hashtable;
import javax.naming.directory.DirContext;
import org.springframework.ldap.core.ContextSource;
import static org.junit.jupiter.api.Assertions.assertEquals;

// Inside a @Test method with 'contextSource' injected.
DirContext context = contextSource.getReadOnlyContext();
try {
    Hashtable<?, ?> env = context.getEnvironment();
    assertEquals("3000",
        env.get("com.sun.jndi.ldap.connect.timeout"));
    assertEquals("5000",
        env.get("com.sun.jndi.ldap.read.timeout"));
} finally {
    context.close();
}
~~~

**Do not log the entire `getEnvironment()` Hashtable**, as it may contain **SECURITY_CREDENTIALS** or other sensitive credentials. During inspection, read only explicitly allowed keys and never expose environment values in HTTP responses.

Having the right keys in the environment is a **configuration precondition**, not proof that the provider actually enforces TCP connect or LDAP read timeouts at runtime. To verify timeout behavior, you need a controlled network/server delay scenario.

### 12.2. Integration Test Pattern for a Query Operation

With **LdapTemplate** using the same `ContextSource`:

~~~java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

public class PersonLookup {
    private final LdapTemplate ldapTemplate;

    public PersonLookup(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> namesByUid(String uid) {
        return ldapTemplate.search(
            query().base("ou=people")
                   .attributes("uid", "cn")
                   .where("uid").is(uid),
            (AttributesMapper<String>) attrs ->
                (String) attrs.get("cn").get()
        );
    }
}
~~~

If **ldapsearch** with the same bind identity finds the user while the template throws **noSuchObject (32)**, compare **ContextSource base**, relative DNs, and the endpoint rather than assuming read timeout is causing the error.

### 12.3. Environment Test Matrix

| Scenario | Lab Control | Expected Outcome |
| --- | --- | --- |
| ContextSource healthy | Directory has a sample entry and valid bind DN | Query returns expected data |
| Waiting on TCP connect | Network proxy simulates an incomplete connection | Connect timeout observed per provider behavior |
| Waiting on BindResponse | LDAP test double accepts TCP without returning bind | Read timeout or appropriate communication error |
| Bind succeeds but SearchResponse slow | Server/proxy delays response | Read timeout or search time limit |
| Referral | Lab server returns referral to another server | **throw/follow/ignore** policy reflected accurately in outcome |
| AD objectGUID | Test AD server returns objectGUID | Received as **`byte[16]`** when binary property is applied |
| Invalid credentials | Intentionally wrong bind password | Authentication error, not turned into an empty result |
| Wrong search base | Query non-existent OU | Appropriate `noSuchObject`/`NameNotFoundException` |
| Restricted ACL | Bind with under-privileged reader | Attributes withheld per policy; do not mask with admin |
| Multiple ContextSources | Repository/template use different beans | Test catches configuration/endpoint divergence |

For timeouts, **an unused IP does not guarantee a timeout**: it may immediately return **No route to host** or **Connection refused**. For deterministic measurements, use a **test proxy/fault injector** capable of delaying a specific stage.

## 13. Common Pitfalls When Passing Environment Properties

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Timeout set yet still waits very long | Property on wrong bean or not passed to JNDI; delay is in DNS/TLS/multiple URLs | Check profile, `ContextSource`, provider, and run controlled tests |
| **Connect timeout** does not bound full request | It only governs the connection phase, not an overall deadline | Set a separate API/job-level deadline policy |
| Used **3s** with no effect | JNDI provider expects a numeric millisecond string | Use **"3000"** |
| Dotted key altered during Spring binding | Missing bracket syntax for map keys in YAML/properties | Use **"[com.sun.jndi.ldap.read.timeout]"** |
| Repository timeout differs from LdapTemplate | Two beans use different `ContextSource` instances | Review dependency injection / auto-config |
| **objectGUID** causes **ClassCastException** | Provider returned wrong type or attribute not requested | Configure **java.naming.ldap.attributes.binary**, check `byte[]` |
| Referral causes unexpected failures | `follow`/`throw`/`ignore` policy mismatches requirements | Review topology and provider behavior; do not follow unknown endpoints |
| Pool ignores `maxsize` in environment | Pool `maxsize` is a JVM system property | Set on JVM and test with native JNDI pool |
| Bind fails when switching TLS | Misconfigured truststore/certificate/StartTLS | Check TLS; do not disable verification |
| Search returns empty despite successful bind | Base DN, scope, filter, schema, ACL, or different directory | Cross-check with an LDAP search using the same identity before altering environment |
| Password appears in logs | Printing full environment or configuration | Log only an allowlist, mask credentials |
| Save after timeout has uncertain result | Server may have processed request while response was lost | Reconcile state and verify idempotency before retrying |

A **CommunicationException** does not automatically mean you should raise connect timeout. It can stem from network failures, read timeouts, TLS, or another communication stage. Inspect the **cause chain** and collect metrics across connect, bind, and search.

## 14. Security and Operations with JNDI Environment

The environment can hold critical secrets. Follow these principles:

1. **Secrets:** supply **SECURITY_CREDENTIALS** only from environment variables, a secret manager, or a protected source; never hardcode passwords in Java, LDIF, or repositories.
2. **TLS:** use **LDAPS/StartTLS**, verify CA and hostname; never disable TLS validation to "fix" LDAP errors.
3. **Least privilege:** use a bind DN with minimal search/read permissions; separate read and write accounts if business needs require it.
4. **Referrals:** allow following referrals only to organization-approved servers; evaluate credential exposure risks.
5. **Filter escaping:** use **LdapQueryBuilder** or JNDI filter arguments instead of concatenating strings from user input.
6. **DN escaping:** use **LdapName/Rdn** when constructing DNs from dynamic data; filter escaping does not replace DN escaping.
7. **Resource limits:** set sensible connect/read timeouts, search time/size limits, base/search scope, and monitor pools.
8. **Observability:** log only endpoints, error codes, exception types, timings, request IDs, and explicitly permitted environment keys; never dump the full context or sensitive attributes.

### 14.1. TLS Truststore Does Not Belong to LDAP Entry Schema

For the JDK, truststores/certificates are typically controlled by the JVM's **JSSE configuration**, such as systems using **javax.net.ssl.trustStore** and **javax.net.ssl.trustStorePassword** system properties or a vetted custom SSL context.

Do not treat these properties as **LDAP attributes** or blindly add them to **spring.ldap.base-environment** expecting JSSE to pick them up. When using custom socket factories or StartTLS, TLS setup may differ; use the appropriate APIs, test hostname/certificate verification, and avoid exposing truststore details.

## 15. Complete Hands-on Walkthrough

Suppose a lab directory has:

~~~text
dc=lab,dc=example
├── ou=people
│   └── uid=linh
└── ou=services
    └── uid=reader
~~~

Under `people`, there is the corresponding entry:

~~~ldif
dn: uid=linh,ou=people,dc=lab,dc=example
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: linh
cn: Linh Nguyen
sn: Nguyen
mail: linh@lab.example
~~~

To complete the lab:

1. **Prepare a lab LDAP server** with the suffix, OUs, and reader account, with valid TLS.
2. **Choose one configuration path:** Spring Boot **spring.ldap.base-environment** or a custom **LdapContextSource**; do not copy both in a way that creates ambiguous beans.
3. **Set connect/read timeouts** to 3000/5000 ms; ensure the keys are exact strings and the runtime picks them up.
4. **Run ldapsearch** under the application's exact bind identity to confirm DN/filter/ACL/data before diagnosing Java code.
5. **Use LdapTemplate** to read **uid=linh** from **ou=people** with the query filter builder.
6. **Record results and duration**, without printing passwords, sensitive DNs, or full environment values.
7. **Change the referral policy** in a lab with real referrals, verifying the behavioral difference and authorization to access the target server.
8. **On a test AD**, request `objectGUID` and inspect bytes if your setup includes an AD backend.
9. **Test with fault injection** for TCP stalls and LDAP response stalls; verify against timeouts.
10. **Restore lab settings** and retain automated tests to catch regressions when upgrading JDK/Spring.

To inspect data from the terminal:

~~~bash
ldapsearch -LLL -x -H 'ldaps://ldap.lab.example:636' \
  -D 'uid=reader,ou=services,dc=lab,dc=example' -W \
  -b 'ou=people,dc=lab,dc=example' -s sub \
  '(uid=linh)' dn uid cn mail
~~~

This command uses the **OpenLDAP client**, not the JNDI provider, so it **cannot prove on its own** that **com.sun.jndi.ldap.*** keys are active inside the JVM. It only provides a baseline check for endpoint, bind identity, base DN, filter, and data/ACLs.

## 16. Review Questions

1. How does a JNDI environment property differ from LDAP entry attributes like **uid**, **cn**, and **member**?
2. How are **Context.PROVIDER_URL** and **spring.ldap.urls** related, and which layer does each belong to?
3. Why should extra keys be placed in **LdapContextSource.setBaseEnvironmentProperties(...)** rather than building a separate `Hashtable` in every service?
4. How do **spring.ldap.base-environment** and **spring.ldap.base** differ?
5. Why is the key **"[com.sun.jndi.ldap.connect.timeout]"** wrapped in square brackets in YAML?
6. How do **connect timeout**, **read timeout**, and **SearchControls.setTimeLimit** differ?
7. What security/operational risks come with **Context.REFERRAL=follow**?
8. How do you instruct JNDI to return **objectGUID** as **`byte[]`**, and why should it not be cast directly to `String`?
9. Why cannot **com.sun.jndi.ldap.connect.pool.maxsize** be treated as a per-context map key?
10. If a repository works normally yet `LdapTemplate` times out, what would you inspect on `ContextSource`?
11. Can you verify every timeout solely by inspecting `getEnvironment()`? Why or why not?
12. Why must you determine the server outcome before retrying an LDAP Modify after a read timeout?

## 17. Key Takeaways and Reference Docs

**Key takeaway:** The JNDI environment passes parameters for the **LDAP client/provider** to connect, authenticate, and query the directory. With direct JNDI, supply properties in a **Hashtable** when creating **InitialDirContext**. With Spring LDAP, put extra keys into **LdapContextSource.setBaseEnvironmentProperties(...)**. With Spring Boot, prefer **spring.ldap.base-environment** when using auto-configuration.

Keep **JNDI standard properties** such as **java.naming.provider.url**, **java.naming.security.principal**, and **java.naming.referral** distinct from **provider-specific properties** such as **com.sun.jndi.ldap.connect.timeout**, **com.sun.jndi.ldap.read.timeout**, and **java.naming.ldap.attributes.binary**. Do not confuse these keys with **DNs, objectClasses, LDAP filters**, or entry attributes. Verify effectiveness through real integration tests, keep credentials secret, protect TLS, and grant only the minimum required LDAP permissions.

Further reading:

- [Oracle JNDI — Context API](https://docs.oracle.com/en/java/javase/21/docs/api/java.naming/javax/naming/Context.html): standard environment properties such as factory, provider URL, authentication, and referrals.
- [Oracle JNDI — InitialDirContext](https://docs.oracle.com/en/java/javase/21/docs/api/java.naming/javax/naming/directory/InitialDirContext.html): creating contexts with an environment.
- [Oracle JNDI LDAP Service Provider](https://docs.oracle.com/javase/8/docs/technotes/guides/jndi/jndi-ldap.html): connect/read timeouts, referrals, binary attributes, and provider-specific properties.
- [Oracle JNDI LDAP Connection Pooling](https://docs.oracle.com/javase/jndi/tutorial/ldap/connect/pool.html): conditions, system properties, and pool lifecycle.
- [Spring LDAP — Reference](https://docs.spring.io/spring-ldap/reference/): `ContextSource`, `LdapTemplate`, and LDAP queries.
- [Spring LDAP — AbstractContextSource API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/support/AbstractContextSource.html): **setBaseEnvironmentProperties**.
- [Spring Boot — Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/): **spring.ldap.base-environment** and LDAP connection properties.
- [Spring Data LDAP — Reference](https://docs.spring.io/spring-data/ldap/reference/): DN/entry mapping and repositories.
- [RFC 4511 — LDAPv3](https://www.rfc-editor.org/rfc/rfc4511.html): bind, search, modify operations, and LDAP result codes.
- [RFC 4515 — LDAP Search Filters](https://www.rfc-editor.org/rfc/rfc4515.html): filter syntax and escaping.
