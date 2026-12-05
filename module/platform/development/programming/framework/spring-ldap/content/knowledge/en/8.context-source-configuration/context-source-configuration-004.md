# Default Context Factory and Required Classpath

## Learning Objectives

After this lesson, you will be able to:

- Explain what a JNDI **initial context factory** is and why the default LDAP provider in common OpenJDK/Oracle JDK distributions is named `com.sun.jndi.ldap.LdapCtxFactory`.
- Distinguish between the **built-in JDK LDAP provider**, **Spring LDAP core**, **Spring Data LDAP**, and **Spring Security LDAP**, and identify the right dependency for each functional layer.
- Configure `LdapContextSource` and `LdapTemplate` in plain Spring or using Spring Boot LDAP auto-configuration without conflicting registrations.
- Distinguish **classpath**, **module path (JPMS)**, and runtime images built with `jlink`; diagnose missing `java.naming` or missing Spring JAR errors.
- Recognize why `ClassNotFoundException`, bind failures, wrong base DNs, timeouts, and TLS handshake failures require different fixes.
- Apply secure configuration practices for URLs, bind accounts, secrets, certificates, and access permissions.

This lesson belongs to the **ContextSource Configuration** chapter of the **SPRING_LDAP** module. As you learn `ContextSource`, `LdapTemplate`, `LdapClient`, ODM, authentication, TLS, and pooling, you need to understand precisely which component actually opens the LDAP connection: Spring LDAP provides the API and context management, while the **LDAP JNDI provider** is responsible for implementing the protocol.

## 1. Two “factory” objects, two distinct roles

In a Spring LDAP application, two classes are very often confused as one:

| Concept | API / class | Location | Role |
| --- | --- | --- | --- |
| JNDI **initial context factory** | `javax.naming.spi.InitialContextFactory`; common implementation `com.sun.jndi.ldap.LdapCtxFactory` | LDAP provider in the JDK's `java.naming` module | Creates the initial naming/directory context based on the JNDI environment |
| Spring LDAP **context source** | `org.springframework.ldap.core.ContextSource`, `org.springframework.ldap.core.support.LdapContextSource` | `spring-ldap-core` library | Provides contexts for LDAP operations; organizes connection config and credentials |
| LDAP operations **template** | `org.springframework.ldap.core.LdapTemplate` | `spring-ldap-core` | Invokes search, lookup, bind, modify, unbind, and maps results |
| **LDAP repository** | `LdapRepository`, `@EnableLdapRepositories` | `spring-data-ldap` | Accesses entries like entities/repositories |
| **LDAP authentication** | Spring Security's LDAP components | `spring-security-ldap` | Integrates login and authorities with Spring Security |

**Key distinction:** `LdapCtxFactory` belongs to the JNDI infrastructure, whereas `LdapContextSource` is a **Spring LDAP** implementation. Both may participate in **the same connection operation**, but they are not the same class or the same dependency.

### Context creation flow

~~~mermaid
flowchart TB
    App["Spring Application"]
    Template["LdapTemplate / LdapClient<br/>Or LDAP repository"]
    ContextSource["Spring LDAP<br/>LdapContextSource"]
    Env["JNDI environment<br/>provider URL · bind DN · credentials"]
    Factory["JNDI LDAP InitialContextFactory<br/>com.sun.jndi.ldap.LdapCtxFactory"]
    LDAP[("LDAP server<br/>LDAP / LDAPS")]
    App --> Template --> ContextSource
    ContextSource --> Env --> Factory --> LDAP
    Sec["Spring Security LDAP"] --> ContextSource
~~~

An application typically **does not have to create `InitialDirContext` itself** in every service when using `LdapTemplate`. `ContextSource` handles context initialization per configuration, and `LdapTemplate` manages invocation and releasing the corresponding resources.

## 2. What is the default context factory actually?

JNDI stands for Java Naming and Directory Interface. A context initialization call can pass a `Hashtable` environment containing configuration:

~~~java
import javax.naming.Context;
import javax.naming.directory.DirContext;
import javax.naming.directory.InitialDirContext;
import java.util.Hashtable;

Hashtable<String, String> env = new Hashtable<>();

env.put(
    Context.INITIAL_CONTEXT_FACTORY,
    "com.sun.jndi.ldap.LdapCtxFactory"
);
env.put(
    Context.PROVIDER_URL,
    "ldaps://ldap.example.org:636"
);
env.put(Context.SECURITY_AUTHENTICATION, "simple");
env.put(
    Context.SECURITY_PRINCIPAL,
    "uid=reader,ou=services,dc=example,dc=org"
);
env.put(
    Context.SECURITY_CREDENTIALS,
    System.getenv("LDAP_BIND_PASSWORD")
);

DirContext ctx = new InitialDirContext(env);
try {
    // Perform appropriate LDAP operations.
} finally {
    ctx.close();
}
~~~

Meaning of the configuration:

- `Context.INITIAL_CONTEXT_FACTORY` identifies the factory class for the initial context; the familiar value for the LDAP provider on the JDKs mentioned is `com.sun.jndi.ldap.LdapCtxFactory`.
- `Context.PROVIDER_URL` supplies the server URI; `ldap://` and `ldaps://` lead to different connection protection choices.
- `Context.SECURITY_PRINCIPAL` and `Context.SECURITY_CREDENTIALS` describe the identity/account used to bind when accessing the directory.
- `Context.SECURITY_AUTHENTICATION = "simple"` requests JNDI's simple authentication mechanism; sending a password as in the example should only be done over a protected connection with certificate verification.

**An important clarification about the word “default”:** `com.sun.jndi.ldap.LdapCtxFactory` is often called the *default context factory* when referring to Spring LDAP using the default JNDI provider on common JDKs. In **raw JNDI**, do not assume that omitting `Context.INITIAL_CONTEXT_FACTORY` will make every Java environment automatically select LDAP. The initial context factory can be resolved from multiple configuration sources or service/provider discovery depending on the environment; the raw JNDI example above sets it **explicitly** to avoid ambiguity.

### 2.1. Why does the name start with `com.sun`?

The name `com.sun.jndi.ldap.LdapCtxFactory` is the familiar implementation name of the LDAP JNDI provider on Oracle/OpenJDK. The package starting with `com.sun` **does not mean** you need to download a separate “Sun LDAP” library from Maven.

In a **full JDK containing the `java.naming` module**, this LDAP provider normally ships with the runtime. It is a JDK-provided implementation class, so you should consider compatibility of the JDK/runtime in use rather than treating it as a stable public API for direct application calls.

Applications should depend on the standard `javax.naming.*` interfaces and Spring LDAP's `ContextSource` class; do not import and instantiate the `com.sun.jndi.ldap.LdapCtxFactory` implementation directly in business code.

### 2.2. `InitialContextFactory` vs. `ObjectFactory`

Similarly named JNDI interfaces serve different purposes:

- `InitialContextFactory`: creates the initial context for accessing a naming/directory provider.
- `javax.naming.spi.ObjectFactory`: can construct a Java object from an object/reference supplied by JNDI.
- `javax.naming.spi.DirObjectFactory`: a directory-specific factory variant with an overload accepting `Attributes`.

Registering `Context.OBJECT_FACTORIES` **cannot replace** configuring `Context.INITIAL_CONTEXT_FACTORY` when connecting to LDAP. Conversely, choosing an LDAP context factory does not turn every LDAP entry into a Java entity automatically. Spring LDAP typically maps entries via `AttributesMapper`, `ContextMapper`, or ODM.

## 3. How does Spring LDAP use the LDAP JNDI provider?

`LdapContextSource` is Spring LDAP's JNDI-based `ContextSource` implementation. It builds the directory access environment and provides contexts to templates/LDAP services.

Key concepts to remember:

| Component | Meaning |
| --- | --- |
| `ContextSource` | Contract for obtaining a suitable context for LDAP operations |
| `LdapContextSource` | Spring LDAP implementation backed by JNDI |
| `LdapTemplate` | Utility executing LDAP operations via `ContextSource` |
| `base` | Base DN used as the context for relative DNs/search bases |
| `url` / `urls` | Address of the LDAP server or servers as supported by configuration |
| `userDn` / `password` | Bind account used for operations under the service identity |
| `context factory` | `InitialContextFactory` implementation that JNDI uses to create contexts |

When using `LdapContextSource` normally, Spring LDAP already knows the default JNDI provider for LDAP in supported JDK environments; **you typically only need the URL, base DN, and bind credentials**. There is no need to repeat `LdapCtxFactory` on every `search` call.

Do not confuse these values:

~~~text
LDAP host URL:
    ldaps://ldap.example.org:636

Directory base DN:
    dc=example,dc=org

Service bind DN:
    uid=reader,ou=services,dc=example,dc=org

Relative search base:
    ou=people
~~~

With this configuration, searching with relative search base `ou=people` means searching under `ou=people,dc=example,dc=org` (per the applicable API semantics). Passing a full DN again into a parameter expecting a relative DN can duplicate the base or target the wrong entry. That is a DN error, **not a context factory error**.

## 4. Classpath: which dependencies are needed to use Spring LDAP?

On a standard JVM, **two class sources** must be distinguished:

1. **The JDK** provides the JNDI API and LDAP provider in the `java.naming` module.
2. **Application dependencies** provide Spring LDAP classes and related Spring Framework dependencies.

### 4.1. JNDI and the LDAP provider from the JDK

Classes such as:

~~~java
javax.naming.Context
javax.naming.directory.DirContext
javax.naming.directory.InitialDirContext
javax.naming.ldap.LdapName
javax.naming.spi.InitialContextFactory
~~~

belong to Java SE, in the **`java.naming`** module. With a JDK that includes that module, you normally do not need a separate Maven/Gradle dependency for the JNDI API.

In common OpenJDK/Oracle JDK distributions, `com.sun.jndi.ldap.LdapCtxFactory` is also provided by the implementation inside `java.naming`. Having this module present in the runtime affects the ability to create LDAP contexts.

**With Java 9+ and JPMS:** if writing the application as a *named module* with `module-info.java` and using JNDI APIs directly, you must declare:

~~~java
module example.ldap.client {
    requires java.naming;
}
~~~

In a project using Spring on the **module path**, you also need to handle the corresponding Spring modules depending on the library version and packaging. Do not guess `requires` names for Spring libraries without checking the actual module descriptors or automatic module names of the artifacts.

For a Spring Boot application deployed on the standard **classpath**, you do not necessarily have a `module-info.java`; what matters is that the runtime contains the required Java modules and the Spring JARs are packaged properly.

### 4.2. Spring LDAP core

To use `LdapContextSource`, `LdapTemplate`, and most core Spring LDAP APIs, add the dependency:

~~~gradle
dependencies {
    implementation("org.springframework.ldap:spring-ldap-core")
}
~~~

This example assumes the application has **dependency management** (such as the Spring Boot BOM or a version catalog) providing compatible versions. Without version management, specify a version compatible with the Spring Framework/JDK in use.

With Maven in a project that already manages dependency versions:

~~~xml
<dependency>
    <groupId>org.springframework.ldap</groupId>
    <artifactId>spring-ldap-core</artifactId>
</dependency>
~~~

An application that **only** uses `LdapTemplate` for LDAP search/modify does not require Spring Data LDAP repositories or Spring Security LDAP.

### 4.3. Spring Boot starter

If using Spring Boot and you want to configure LDAP via application properties along with Spring Data LDAP infrastructure, the commonly used starter is:

~~~gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-ldap")
}
~~~

The starter brings in Spring LDAP along with related Spring Data LDAP components through the dependency graph managed by Spring Boot. When only Spring LDAP core is needed, you can use the core dependency directly and rely on the appropriate auto-configuration conditions of your Boot version.

**Do not add every starter simultaneously just because it has “LDAP” in the name.** Categorize your needs:

| Need | Primary dependency | Are other layers needed? |
| --- | --- | --- |
| Raw JNDI | JDK `java.naming` | No Spring needed if not using Spring APIs |
| `LdapContextSource`, `LdapTemplate`, `LdapClient` | `spring-ldap-core` | Compatible Spring Framework dependencies managed by build tool |
| Repository + ODM | `spring-data-ldap` or Boot data LDAP starter | Uses Spring LDAP infrastructure |
| Authentication via Spring Security LDAP | `spring-security-ldap` | Spring Security and authentication/authorization config |
| Spring Boot auto-configuration | Spring Boot + LDAP dependency on classpath | Auto-config depends on conditions and Boot version |

Spring Data LDAP and Spring Security LDAP serve different purposes: repositories manage entry/entity access; Security uses LDAP for authentication/authorities. Neither replaces the JNDI class `LdapCtxFactory`.

### 4.4. Do not confuse `javax.naming` with `jakarta.naming`

Even though Spring Framework 6/Spring Boot 3 migrated many Jakarta EE APIs (such as Servlet and Validation), **JNDI in Java SE still uses `javax.naming`**. The correct imports remain:

~~~java
import javax.naming.Name;
import javax.naming.directory.Attributes;
import javax.naming.directory.DirContext;
~~~

Do not change these imports to `jakarta.naming.*` just because the application uses a newer Spring Boot version.

## 5. Configuring Spring Boot with application.yml

With Spring Boot having LDAP support and appropriate dependencies, configuration can look like:

~~~yaml
spring:
  ldap:
    urls:
      - ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: uid=reader,ou=services,dc=example,dc=org
    # password: read from environment variable / secret manager
~~~

`spring.ldap.password` can be supplied via Spring Boot's externalized configuration mechanism, such as the **`SPRING_LDAP_PASSWORD`** environment variable, instead of writing plaintext passwords in the file.

When auto-configuration conditions are met, Spring Boot can create `LdapContextSource`/`ContextSource` and `LdapTemplate` beans for the application to inject:

~~~java
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.stereotype.Service;

@Service
public class DirectoryOuService {
    private final LdapTemplate ldapTemplate;

    public DirectoryOuService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public String readPeopleOuName() {
        return ldapTemplate.lookup(
            "ou=people",
            (AttributesMapper<String>) attrs ->
                (String) attrs.get("ou").get()
        );
    }
}
~~~

**Limitations of the example:** `lookup(...)` reads an entry with a known DN and maps the `ou` attribute; the example assumes the entry exists and the bind account can read `ou`. Real applications must handle missing attributes, `NameNotFoundException`/Spring LDAP exceptions, and access permissions. This service demonstrates bean injection and data reading, not a comprehensive health check.

For an explicit attribute lookup operation:

~~~java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.filter.EqualsFilter;

public List<String> findNamesByUid(
        LdapTemplate ldapTemplate, String uid) {

    String filter = new EqualsFilter("uid", uid).encode();

    return ldapTemplate.search(
        "ou=people",
        filter,
        (AttributesMapper<String>) attrs ->
            (String) attrs.get("cn").get()
    );
}
~~~

The example assumes returned entries have `cn`, the filter is escaped via `EqualsFilter`, bind permissions suffice for searching, and the relative base is correct. Production code must handle missing attributes, search limits, and multiple matching entries.

### 5.1. When does Boot fail to auto-configure?

Auto-configuration is **conditional**, not a guarantee that “having YAML is enough”. If you only declare `spring.ldap.*` without **having the required LDAP library on the classpath**, Boot cannot instantiate beans for classes the application lacks.

Depending on the version and configuration, manually declaring a `ContextSource` or `LdapTemplate` bean may also cause the corresponding auto-configuration to **back off** to avoid duplicate beans. When facing a missing bean error, inspect dependencies, auto-configuration conditions, and manually declared beans.

## 6. Manual configuration in Spring Framework

If not using Spring Boot auto-configuration, you can declare the `LdapContextSource` bean manually:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class DirectoryLdapConfiguration {

    @Bean
    LdapContextSource contextSource() {
        LdapContextSource source = new LdapContextSource();

        source.setUrl("ldaps://ldap.example.org:636");
        source.setBase("dc=example,dc=org");
        source.setUserDn(
            "uid=reader,ou=services,dc=example,dc=org"
        );

        // Example using an environment variable; production should use a secret manager.
        source.setPassword(System.getenv("LDAP_BIND_PASSWORD"));

        return source;
    }

    @Bean
    LdapTemplate ldapTemplate(LdapContextSource contextSource) {
        return new LdapTemplate(contextSource);
    }
}
~~~

When Spring manages the lifecycle, the `LdapContextSource` bean can be initialized/validated according to its initialization interfaces. If creating `LdapContextSource` **outside** the Spring container, follow the library version's initialization contract (e.g., `afterPropertiesSet()`) before requesting a context.

Avoid both declaring this manual configuration and relying implicitly on Boot auto-configured beans without clearly knowing the configuration source. You must know which bean is injected and which credentials/base URL are in effect.

### 6.1. Do you need to set the context factory manually?

With the JDK's default JNDI provider and `LdapContextSource`, you generally **do not need** to reconfigure the context factory. Let Spring LDAP use its default initialization designed for LDAP.

Only customize the initial context factory when there is an explicit technical requirement: a specialized LDAP provider, a custom Java runtime, or an application-managed JNDI environment. If you must do so, verify that the setter/environment property is supported by the **actual Spring LDAP version**, the factory class is on the classpath/module path, and provider behavior is not altered unexpectedly.

### 6.2. LdapContextSource and LdapTemplate do not make TLS secure automatically

Using the URL:

~~~text
ldaps://ldap.example.org:636
~~~

does not exempt you from verifying the certificate chain, hostname, and truststore. For StartTLS, connection upgrade requirements, lifecycle, and pooling capabilities have specific nuances; you cannot simply change a URL and assume every connection is properly protected.

Never use a “trust all certificates” workaround to resolve `SSLHandshakeException` in production. TLS verification must rely on a valid truststore/certificates and organizational security policy.

## 7. Classpath, module path, and runtime image

### 7.1. Classpath is where application libraries are located

In a traditional Java application, the JVM looks for application classes and dependencies on the **classpath**. For instance, `LdapContextSource` comes from the `spring-ldap-core` artifact; if the artifact is missing or packaged incorrectly, the JVM cannot load the class.

Typical message:

~~~text
java.lang.NoClassDefFoundError:
  org/springframework/ldap/core/support/LdapContextSource
~~~

Most likely the `spring-ldap-core` dependency is missing, not packaged, or has a version/classloader conflict. Inspect the dependency tree and the actual deployed artifact.

### 7.2. `java.naming` comes from the JDK, not Maven Central

In Java 9+ when using the **module path** or a **custom runtime image** (such as one created with `jlink`), the `java.naming` module might not be included in the packaged module set. A JNDI application may then fail to load standard `javax.naming.*` classes or the provider.

Helpful diagnostic commands:

~~~bash
java --version
java --list-modules
java --describe-module java.naming
~~~

On a runtime supporting these commands, you should see the `java.naming` module present. With a custom runtime image, check whether the `jlink` configuration or launcher included all necessary modules. Having Spring LDAP libraries on the classpath **cannot supply** a JDK module that was stripped from the runtime image.

Conceptual outline when designing a runtime image:

~~~text
Application needs JNDI/LDAP
    -> java.naming must be present in the runtime modules set
    -> spring-ldap-core library and accompanying dependencies are packaged
    -> URL / TLS / bind DN / password can then be verified at runtime
~~~

Do not copy `com.sun.jndi.ldap.*` classes into a separate JAR to patch a runtime error. Fix the runtime image or use a JDK that includes an appropriate LDAP JNDI provider.

### 7.3. Packaging a Spring Boot executable JAR

A standard Spring Boot executable JAR places dependencies in a packaging layout loadable by the Spring Boot launcher. If a build runs in the IDE but the deployed artifact throws `ClassNotFoundException`, check:

- Is the deployed artifact the proper **executable/fat JAR**?
- Was `spring-ldap-core` marked with the wrong scope, such as **`compileOnly`** or `provided`, leaving it absent at runtime?
- Are there Spring LDAP/Spring Framework version conflicts from manually overriding versions?
- Is the application running on a **different JRE/JDK** than during development?
- Did a container image or `jlink` image strip out `java.naming`?

Do not try to fix those issues by setting `Context.INITIAL_CONTEXT_FACTORY` if the JNDI provider class is actually absent.

## 8. Differences among factory, connection, and authentication errors

Quick diagnostic table:

| Error / symptom | Possible cause category | Appropriate verification step |
| --- | --- | --- |
| `ClassNotFoundException: com.sun.jndi.ldap.LdapCtxFactory` or factory cannot load | Runtime missing LDAP provider/`java.naming`, wrong classloader, custom JDK | Check JDK/runtime image, `java.naming`, provider, and factory configuration |
| `NoClassDefFoundError: org/springframework/ldap/...` | Missing/mismatched `spring-ldap-core` at runtime | Dependency tree, packaged JARs, versions |
| `ClassNotFoundException: javax.naming.Context` | Runtime lacks required JNDI API | Check `java.naming` and module resolution |
| `CommunicationException` / unable to connect | Host/port, DNS, firewall, server down, or timeout | Check address, network, port, and timeouts |
| `SSLHandshakeException` | Certificate, hostname, truststore, or TLS negotiation | Check TLS per security policy; do not disable certificate verification |
| `AuthenticationException` or bind failure | Wrong bind DN/password, account policy, auth mechanism | Verify credentials via secure channel and server config |
| `NameNotFoundException` | Wrong base DN or relative DN, entry missing, or visibility policy | Check DN, tree structure, and permissions |
| `PartialResultException` | May relate to referrals or provider behavior | Determine referral handling, server response, and provider settings |
| No `LdapTemplate` bean | Auto-config conditions unmet or bean not declared | Check dependencies, bean config, and auto-config |
| Search returns empty even though bind succeeded | Wrong base/scope/filter/schema/ACL | Check every part of the search request |

**Not every LDAP call failure is a “missing context factory”.** If the runtime already created a JNDI context and the bind failed, adding provider JARs or changing the factory will not help. You must pinpoint the exact layer causing the error.

### 8.1. Reading the root cause of an exception

Spring LDAP translates many JNDI exceptions into Spring LDAP's exception hierarchy. When diagnosing, inspect the **cause chain** to see whether the error originated during:

1. Loading classes/providers (classpath/module/runtime).
2. Establishing TCP or TLS connections.
3. Binding with the service account.
4. Searching by DN/filter/scope.
5. Mapping attributes into objects.
6. Closing/releasing contexts or hitting search limits.

In logs, never record passwords and restrict printing sensitive DNs/attributes. Detailed error records can go to controlled operational channels; messages returned to end users should follow the application's security and UX policies.

## 9. Impact on pooling and user authentication

### 9.1. Service accounts and user accounts are different

`LdapContextSource` is typically configured with a **service bind DN** to read the directory. In a Spring Security LDAP bind authentication flow, checking a password may require a context using the **logging-in user's DN and password**.

Do not assume that sharing a `ContextSource` means every context has the same identity:

~~~text
Looking up profiles:
  ContextSource -> service bind -> read uid/cn/mail

Logging in:
  Spring Security LDAP -> find DN -> bind with user's credentials
  -> Authentication / authorities per configuration
~~~

Spring LDAP core provides context operations, while Spring Security LDAP handles integrating authentication and authorization for the application. Do not treat the existence of an entry as proof that the user has logged in.

### 9.2. Pooling does not change the classpath

Connection pooling deals with reusing contexts/connections to reduce connection-opening overhead. It does not solve missing `java.naming` or missing `spring-ldap-core` errors.

When pooling, distinguish service account contexts from binds under user identities, as well as the effects of StartTLS, timeouts, and server-side connection limits. Only enable pooling when you understand the exact mechanism and security policy of the provider/library in use.

### 9.3. Restricting service bind permissions

The `uid=reader,...` account in the example should only have the permissions needed to read data for business logic. If modifying entries or managing groups is required, use appropriate ACL policies and write permissions rather than using a full-privilege account for every request.

When an operation is denied, check **ACLs and the DN of the executing context**; changing the context factory will not make the server grant write access.

## 10. Hands-on exercise: distinguishing dependency errors from LDAP errors

### 10.1. Preparing the environment

Use a Java/Spring Boot application with the `spring-ldap-core` dependency or corresponding LDAP starter, plus a test LDAP server over LDAPS/StartTLS with a valid certificate. Prepare base `dc=example,dc=org`, an OU `ou=people`, and a bind account with read-only permissions.

First inspect the runtime:

~~~bash
java --version
java --list-modules
~~~

With Java 9+ and a standard runtime, verify `java.naming` appears. Next verify Gradle/Maven dependencies actually include `spring-ldap-core` and the application loads the needed classes.

### 10.2. Test cases to run

| Scenario | Action | Conclusion to draw |
| --- | --- | --- |
| Missing `spring-ldap-core` | Remove dependency in a test environment | Spring classes fail to load; error is not from the LDAP server |
| Missing `java.naming` in custom runtime | Run an image stripped of the module | JNDI API/provider unavailable; fix the runtime image |
| Provider URL with wrong host | Configure an unreachable URL | Connection or DNS error, not a missing class error |
| Wrong LDAPS port | Point `ldaps://` to an endpoint not supporting corresponding TLS | TLS/connection failure |
| Wrong bind DN | Keep URL right, change bind principal | Authentication or identity lookup error |
| Wrong password | Keep bind DN right, change test password | Server rejects bind |
| Wrong base DN | Keep URL/credentials right, change base | Search/lookup errors or returns empty per config |
| Right base and scope | Search a test entry with `EqualsFilter` | End-to-end validation of Spring LDAP config |
| Missing truststore | Do not trust server certificate | TLS handshake failure; fix chain/truststore |
| Misconfigured pooling | Use multiple connection identities | Verify no context with wrong credentials is reused |

### 10.3. Testing against a real LDAP test server

Example query with `LdapTemplate`:

~~~java
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.filter.EqualsFilter;
import org.springframework.ldap.core.AttributesMapper;

long matches = ldapTemplate.search(
    "ou=people",
    new EqualsFilter("uid", "lan").encode(),
    (AttributesMapper<String>) attrs ->
        (String) attrs.get("uid").get()
).size();

System.out.println("Matches: " + matches);
~~~

This is a simple **functional smoke test**, not a load or full security test. A successful result confirms one path from Spring LDAP configuration through the JNDI provider, TLS, bind, search, and mapping for test data. It does not prove the server has no other issues, that the full schema is valid, or that write ACLs are well designed.

### 10.4. Troubleshooting when running in a container

If the application runs in a container or cloud runtime:

- Check which JDK/JRE the image uses and whether `java.naming` is present.
- Check that the truststore contains the CA issuing the LDAP server's certificate and that the hostname matches the certificate.
- Check DNS, firewall, egress policies, and ports 389/636 or system-assigned ports.
- Check that secrets are actually injected when the process starts; do not print credentials to the console.
- Check that the deployment artifact contains required dependencies and matches what passed integration tests.
- When using multiple LDAP URLs, verify connection attempt order, failover policy, and provider behavior.

Do not treat a successful local run on a developer machine as proof that the production container will have the same JDK modules and truststore.

## 11. Common misconceptions

| Misconception | Reality |
| --- | --- |
| “Having `spring-ldap-core` automatically includes `LdapCtxFactory`” | `LdapCtxFactory` is usually provided by the JDK's LDAP provider inside `java.naming` |
| “Having the JDK means `spring-ldap-core` isn't needed” | The JNDI API is built-in; `LdapContextSource`/`LdapTemplate` still require Spring LDAP |
| “To use LDAP you must download `com.sun.jndi.ldap` separately from Maven” | Not a normal requirement on a JDK supporting the LDAP provider |
| “Not declaring a factory in YAML means there is no provider” | Spring LDAP typically uses the default provider; check actual configuration/context |
| “Raw JNDI always picks LDAP automatically when no factory is set” | Never assume that; set the factory explicitly or verify what the environment supplies |
| “Login failure means a missing LDAP JAR” | You may have connected fine, while bind credentials were rejected |
| “Spring Boot 3 requires changing `javax.naming` to `jakarta.naming`” | Java SE JNDI remains under `javax.naming` |
| “Count limit, pooling, and LDAPS are the context factory's job” | They belong to different operational/LDAP layers; the factory is only part of context creation |
| “A JNDI ObjectFactory is the same as an initial context factory” | These are two different SPIs |
| “Using `ldap://` is safe because the password lives in a secret manager” | A secret manager protects storage/delivery of secrets, not encryption over the network |

## 12. Pre-deployment checklist

- [ ] Application runs on a JDK/runtime with `java.naming` and an appropriate LDAP provider.
- [ ] Dependencies include `spring-ldap-core` if using `LdapContextSource`/`LdapTemplate`.
- [ ] Only add Spring Data LDAP repositories or Spring Security LDAP when the problem requires them.
- [ ] Do not mix Boot auto-configuration and manually configured beans without explicit control.
- [ ] URL, port, and `ldap://`/`ldaps://` scheme match the server.
- [ ] Base DN and service bind DN are accurately determined, distinguishing full DN from relative DN.
- [ ] Credentials are supplied from a secure source and never committed to Git/logs.
- [ ] LDAPS/StartTLS uses valid certificates and the correct truststore.
- [ ] Test class-loading errors separately from network/TLS/bind/schema/search errors.
- [ ] Have integration tests using an LDAP test server with realistic filters, DNs, and ACLs.
- [ ] For container/`jlink` runtimes, verify actual modules and JARs in the artifact.
- [ ] Pooling and per-user-identity connections are appropriately configured and tested.
- [ ] Monitor timeouts and search results; never mask all exceptions as “no data”.

## 13. Takeaways

**“Default context factory” refers to the low-level JNDI LDAP provider that Spring LDAP can use; the “required classpath” consists of Java SE's `java.naming` in the runtime plus the properly versioned Spring LDAP libraries in the application.** On a JDK supporting the LDAP provider, you typically do not need to hunt for an extra JAR for `com.sun.jndi.ldap.LdapCtxFactory`; you still must have the `spring-ldap-core` dependency to use `LdapContextSource` or `LdapTemplate`.

When an error occurs, identify whether it happened during **class loading, context initialization, connection opening, TLS, bind, search, or mapping**. Factory configuration does not replace configuring base DNs, permissions, certificates, timeouts, or LDAP server matching rules.

### References

- [Java SE — InitialContextFactory](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/spi/InitialContextFactory.html)
- [Java SE — Context (environment properties)](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/Context.html)
- [Java SE — InitialDirContext](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/directory/InitialDirContext.html)
- [Java SE — java.naming module](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/module-summary.html)
- [Oracle JNDI LDAP Provider Guide](https://docs.oracle.com/javase/8/docs/technotes/guides/jndi/jndi-ldap.html)
- [Spring LDAP Reference — Configuration](https://docs.spring.io/spring-ldap/reference/configuration.html)
- [Spring LDAP Reference Documentation](https://docs.spring.io/spring-ldap/reference/)
- [Spring Boot Reference — LDAP](https://docs.spring.io/spring-boot/reference/data/nosql.html#data.nosql.ldap)
