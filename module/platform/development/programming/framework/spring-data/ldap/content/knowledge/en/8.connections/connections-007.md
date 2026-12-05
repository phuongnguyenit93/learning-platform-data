# Obtaining a Context with a Specified Identity Using ContextSource

In Spring LDAP, `ContextSource` is the component that produces `DirContext` objects for the application to communicate with the directory. Normally, `LdapTemplate` and Spring Data LDAP repositories use a **preconfigured service account** to look up or update entries. Sometimes, however, the application needs to obtain a context with **a different specified identity for a single use**: for example, verifying a user's password, performing a read under their ACLs, or testing the access permissions of a specific Bind DN.

The core method is:

~~~java
DirContext ctx = contextSource.getContext(principal, credentials);
~~~

`principal` is usually the **full DN** of the entry used for LDAP Bind, `credentials` are that identity's credentials, and `ctx` is a context created with the `ContextSource`'s connection settings. You **must close the context after use**, never mutate the username/password on a shared `ContextSource` bean, and never confuse a "read-only" context with an account guaranteed to lack write permissions.

This lesson belongs to the **Connections** chapter of `SPRING_DATA_LDAP`. We will go from DN, `objectClass`, and LDAP Bind to the three methods of `ContextSource`, safe Java code, the `LdapTemplate.authenticate` alternative, relationships with Spring Security, Spring Data LDAP repositories, ACLs, TLS, and direct testing against a directory.

## 1. What Will You Be Able to Do After This Lesson?

1. Explain why `ContextSource` is a **context factory**, not a global login session.
2. Compare `getReadOnlyContext()`, `getReadWriteContext()`, and `getContext(principal, credentials)`.
3. Determine the exact **full DN used for Bind** and **relative DN used for lookup** when `ContextSource` has a `base` configured.
4. Create a `DirContext` with a specified identity and close it in `finally` using `LdapUtils.closeContext`.
5. Distinguish **authentication succeeding** from **being allowed to Search/Read/Modify under ACLs**.
6. Resolve a user's DN by `uid` using `LdapTemplate` and safe filters before binding.
7. Use `LdapTemplate.authenticate(LdapQuery, password)` when only authentication is needed, avoiding reimplementing the entire flow manually.
8. Understand when to use Spring Security or `AuthenticationSource` instead of swapping temporary credentials.
9. Handle empty passwords, Bind errors, permission errors, connection limits, TLS, and referrals.
10. Test **valid identity**, **wrong password**, **insufficient ACL**, **missing entry**, and **context closing** scenarios.

## 2. Context: One Directory, Multiple Identities

Suppose a directory system has the tree:

~~~text
dc=example,dc=org
├── ou=people
│   ├── uid=lan
│   └── uid=minh
├── ou=groups
│   └── cn=engineering
└── ou=service
    ├── cn=svc-directory-reader
    └── cn=svc-account-admin
~~~

Lan's DN:

~~~text
uid=lan,ou=people,dc=example,dc=org
~~~

Illustrative entry:

~~~ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Nguyen Thi Lan
sn: Nguyen
mail: lan@example.org
title: Backend Developer
~~~

With the `inetOrgPerson` schema, `cn` and `sn` are required attributes inherited from `person`. An LDAP Bind to authenticate Lan uses **Lan's DN and corresponding password**; do not pass bare `uid=lan` unless the server provides a specifically configured and verified username/principal mechanism.

### Three Identities to Keep Separate

| Identity | DN Used to Bind | Purpose |
| --- | --- | --- |
| Service reader | `cn=svc-directory-reader,ou=service,dc=example,dc=org` | Search and read permitted directory attributes. |
| Service admin | `cn=svc-account-admin,ou=service,dc=example,dc=org` | Create/update entries in a restricted administrative flow. |
| User Lan | `uid=lan,ou=people,dc=example,dc=org` | Authenticate Lan and, if business logic permits, operate within Lan's ACLs. |

Sharing the same LDAP server does not mean identities share the same permissions. `Bind` verifies identity; **ACLs** govern subsequent operations. A reader or admin account's password must never be tried as a fallback when a user's Bind fails.

## 3. What Is ContextSource?

`org.springframework.ldap.core.ContextSource` provides methods that create `javax.naming.directory.DirContext` instances.

~~~text
                  ContextSource
                        |
          +-------------+------------------+
          |             |                  |
  getReadOnlyContext  getReadWriteContext  getContext(principal, credentials)
          |             |                  |
      DirContext    DirContext          DirContext
    default config  default config   explicitly passed identity
          |             |                  |
       Search        Modify           Dedicated Bind / dedicated operation
~~~

In Spring LDAP, `LdapContextSource` is the standard implementation. This bean holds the endpoint, base DN, default Bind DN/password, and other options; it **is not a network connection itself** held as "the current user's context".

### Three Key Methods

| Method | Connection Identity | Suitable For | Key Point to Understand |
| --- | --- | --- | --- |
| `getReadOnlyContext()` | Per `ContextSource` configuration; may be anonymous if configured. | Search/Lookup. | The name "read-only" does not replace LDAP ACLs. |
| `getReadWriteContext()` | Per `ContextSource` configuration. | Add/Modify/Delete when the account has permissions. | Does not escalate privileges just from the method name. |
| `getContext(principal, credentials)` | **The exact `principal`/`credentials` passed** for this context. | Authentication or intentional operations under another identity. | Creates a dedicated context; must be closed and credentials protected. |

With `AbstractContextSource`, by default both read-only and read-write use the configured credentials. Setting `anonymousReadOnly=true` can make the read-only path use anonymous connections; that is **a different configuration choice** and does not mean every read-only operation automatically uses the HTTP caller's identity.

**A read can still be denied for a reader account**, and a context obtained via `getReadWriteContext()` can still be unable to modify an entry if LDAP ACLs forbid it.

## 4. What Happens When Calling getContext?

~~~mermaid
sequenceDiagram
    autonumber
    participant A as Java Service
    participant CS as ContextSource
    participant LDAP as LDAP Server
    A->>CS: getContext(fullDn, password)
    CS->>LDAP: TLS connection and LDAP Bind
    LDAP-->>CS: Authentication result
    alt Valid identity
        CS-->>A: DirContext with passed principal
        A->>LDAP: Lookup / Search per principal's ACLs
        LDAP-->>A: Data or permission error
    else Invalid
        CS-->>A: NamingException / AuthenticationException
    end
    A->>CS: Close DirContext in finally
~~~

This sequence is a conceptual model. Some JNDI providers/authentication mechanisms may **defer actual Bind verification until the first LDAP operation**. Therefore, simply getting a `DirContext` object returned from the method is not always enough to conclude the user was authenticated across all implementations. For systems that must prove Bind succeeded, use Spring LDAP's authenticate API and test against the real LDAP server/JDK; when needed, perform a harmless read operation permitted to the account to trigger authentication.

### Do Not Mutate a Shared ContextSource

Never do this:

~~~java
// DO NOT DO THIS: singleton ContextSource shared across requests.
sharedContextSource.setUserDn(userDnFromRequest);
sharedContextSource.setPassword(passwordFromRequest);
ldapTemplate.search(...);
~~~

This code can cause two concurrent requests to **mix up identities**, leak credentials through bean state, cause repositories to run under a user's permissions by mistake, and complicate secret rotation.

Instead, leave the bean configuration untouched and acquire a **local** context:

~~~java
DirContext ctx = null;
try {
    ctx = contextSource.getContext(fullUserDn, userPassword);
    // Use ctx within the short scope of this request.
} finally {
    LdapUtils.closeContext(ctx);
}
~~~

`getContext` does not alter `setUserDn` or `setPassword` on `ContextSource` for other requests.

## 5. Configuring LdapContextSource in Spring Boot

Use compatible Spring Boot and Spring LDAP versions in your module. If there is only one directory, `spring.ldap.*` lets Spring Boot configure the shared connection. To make identities explicit, this lesson creates **a named bean** from a custom application namespace.

`application.yml`:

~~~yaml
directory:
  url: ldaps://ldap.example.org:636
  base: dc=example,dc=org
  reader:
    bind-dn: cn=svc-directory-reader,ou=service,dc=example,dc=org
    password: "${LDAP_READER_PASSWORD}"
~~~

This is a **custom-defined configuration namespace**, not the full `spring.ldap.*` auto-configuration. Real passwords come from a secret manager or environment variables, never committed to Git.

`config/DirectoryConnectionConfig.java`:

~~~java
package com.example.directory.config;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class DirectoryConnectionConfig {

    @Bean("directoryContextSource")
    public LdapContextSource directoryContextSource(
            @Value("${directory.url}") String url,
            @Value("${directory.base}") String base,
            @Value("${directory.reader.bind-dn}") String bindDn,
            @Value("${directory.reader.password}") String password) {

        LdapContextSource source = new LdapContextSource();
        source.setUrl(url);
        source.setBase(base);
        source.setUserDn(bindDn);
        source.setPassword(password);

        // Do not automatically forward credentials to unexpected referrals.
        source.setReferral("throw");

        // Do not enable native JNDI pooling for authentication examples.
        source.setPooled(false);
        return source;
    }

    @Bean("directoryLdapTemplate")
    public LdapTemplate directoryLdapTemplate(
            @Qualifier("directoryContextSource")
            LdapContextSource source) {
        return new LdapTemplate(source);
    }
}
~~~

The Spring container invokes `afterPropertiesSet()` during the `LdapContextSource` bean lifecycle. If instantiated manually outside the Spring container, complete the lifecycle per Javadoc before use. The `directoryLdapTemplate` bean serves Searches with the **reader account**; `contextSource.getContext(userDn, password)` can still use **another identity** for a dedicated context.

### A Warning About Multiple Beans

If the project also has a `ContextSource` for administration and Spring Data LDAP repositories, use `@Qualifier` and configure the repository's `ldapTemplateRef` accurately. Never rely on `@Primary` pointing to an admin account and assume reads always run as the reader.

## 6. The Bind DN Must Be a Full DN

Suppose the configuration is:

~~~text
ContextSource.base = dc=example,dc=org
~~~

Three strings are easily confused:

| Value | Meaning | Can be used directly as Bind principal per example? |
| --- | --- | --- |
| `lan` | Business username. | **No**. Must resolve DN first. |
| `uid=lan,ou=people` | DN relative to `ContextSource.base`. | **No** for `getContext` per Spring LDAP contract. |
| `uid=lan,ou=people,dc=example,dc=org` | Lan's full DN. | **Yes**. |

Spring LDAP documentation emphasizes that the `principal` passed to `getContext(principal, credentials)` should be a **full DN**, even when `ContextSource` has `base` configured.

Conversely, **entry names when performing lookups on a context** usually use a DN **relative to `base`**. For example, to read Lan's entry:

~~~text
Principal used for Bind:
uid=lan,ou=people,dc=example,dc=org

DN passed to ctx.getAttributes(...) with ContextSource.base:
uid=lan,ou=people
~~~

**Do not** strip `dc=example,dc=org` from the Bind principal, and do not manually append `base` a second time to an LDAP operation's DN.

### Building DNs with LdapNameBuilder

~~~java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

Name fullUserDn = LdapNameBuilder
        .newInstance("dc=example,dc=org")
        .add("ou", "people")
        .add("uid", "lan")
        .build();

Name relativeUserDn = LdapNameBuilder
        .newInstance("ou=people")
        .add("uid", "lan")
        .build();
~~~

Result:

~~~text
fullUserDn     = uid=lan,ou=people,dc=example,dc=org
relativeUserDn = uid=lan,ou=people
~~~

`LdapNameBuilder` escapes and assembles DNs structurally; never do:

~~~java
// Do not use with untrusted input.
String dn = "uid=" + uidFromHttp + ",ou=people,dc=example,dc=org";
~~~

DN escaping per RFC 4514 and LDAP filter escaping per RFC 4515 are **different**.

## 7. Minimal Example: Acquiring and Closing a Context as Lan

The snippet below illustrates the core API. `principalDn` must come from a user-selection step **scoped to the permitted OU**, never an arbitrary DN taken directly from an HTTP client.

`service/SelectedIdentityContextDemo.java`:

~~~java
package com.example.directory.service;

import javax.naming.NamingException;
import javax.naming.directory.Attributes;
import javax.naming.directory.DirContext;

import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.support.LdapUtils;

public final class SelectedIdentityContextDemo {

    private final ContextSource contextSource;

    public SelectedIdentityContextDemo(ContextSource contextSource) {
        this.contextSource = contextSource;
    }

    public String readOwnDisplayName(
            String fullUserDn,
            String userPassword,
            String relativeUserDn) throws NamingException {

        if (fullUserDn == null || fullUserDn.isBlank()
                || userPassword == null || userPassword.isEmpty()) {
            throw new IllegalArgumentException(
                    "Principal and non-empty password are required");
        }

        DirContext ctx = null;
        try {
            // Bind with the exact specified identity.
            ctx = contextSource.getContext(fullUserDn, userPassword);

            // The operation's DN is typically relative to ContextSource.base.
            // This is also a practical operation to verify behavior
            // on providers that may defer authentication at context creation.
            Attributes attrs = ctx.getAttributes(
                    relativeUserDn,
                    new String[] { "cn" });

            return attrs.get("cn").get().toString();
        } finally {
            // DirContext is NOT AutoCloseable in this example.
            LdapUtils.closeContext(ctx);
        }
    }
}
~~~

**Limitations of the minimal example:** accepting `fullUserDn` and `relativeUserDn` independently risks the two values **not pointing to the same person** if the caller is untrusted. In real code, both must be built by the service from **the same validated UID**, or taken from a Search result whose uniqueness was verified. `attrs.get("cn")` may be null if ACLs hide the attribute; production implementations must handle that instead of assuming it is readable.

### Why Must DirContext Be Closed?

- Each context can hold connection/socket resources in the provider.
- If left unclosed, open connections accumulate under load.
- `ContextSource#getContext(...)` **does not use native Java LDAP pooling** per the API contract, even when `ContextSource` is configured for such pooling, so password changes take effect promptly.
- Never store a context in static fields, singletons, HTTP sessions, or application caches.
- Never reuse a context authenticated as identity A for a request from identity B.

Even if Bind fails before a context is created, `finally` calling `LdapUtils.closeContext(null)` is safe.

## 8. Resolving a User DN Should Start from a Controlled Search

In many systems, users log in with a `uid` rather than knowing their full DN. You must locate a unique DN before calling `getContext`.

Steps:

1. Receive `uid` and password over HTTPS.
2. Validate `uid` against policy and verify password is **non-empty**.
3. Use the reader service account to Search for the user under `ou=people` with the filter builder.
4. If **exactly one full DN** is found, use that DN for Bind.
5. If none is found, more than one is found, or the Search is incomplete, **never Bind with a guessed DN**.
6. Never reveal to HTTP clients whether a username exists; rate-limit login attempts to reduce enumeration risk.

### Searching for the DN with LdapTemplate

`service/UserDnResolver.java`:

~~~java
package com.example.directory.service;

import java.util.List;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;
import org.springframework.stereotype.Component;

@Component
public class UserDnResolver {

    private final LdapTemplate readerTemplate;

    public UserDnResolver(
            @Qualifier("directoryLdapTemplate")
            LdapTemplate readerTemplate) {
        this.readerTemplate = readerTemplate;
    }

    public String resolveUniqueFullDn(String uid) {
        if (uid == null
                || !uid.matches("[a-z][a-z0-9._-]{2,31}")) {
            throw new IllegalArgumentException("Invalid uid");
        }

        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .searchScope(SearchScope.SUBTREE)
                .countLimit(2)
                .timeLimit(2_000)
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid);

        List<String> fullDns = readerTemplate.search(
                query,
                (ContextMapper<String>) entry ->
                    ((DirContextOperations) entry)
                            .getNameInNamespace());

        if (fullDns.size() != 1) {
            // In login flows, the public error surface is generic;
            // do not let clients guess whether an account exists.
            throw new IllegalStateException(
                    "User entry was not resolved uniquely");
        }

        return fullDns.get(0);
    }
}
~~~

`DirContextOperations.getNameInNamespace()` provides the entry's full DN as mapped by Spring LDAP. `@Id Name` in an ODM entity may hold a DN relative to the context; do not take `@Id.toString()` and assume it is always the full principal.

### Notes on Search-Before-Bind

- `SearchScope.SUBTREE` is only needed when users reside in child OUs. If all users live directly under `ou=people`, `ONELEVEL` is tighter.
- `countLimit(2)` helps catch at least two duplicate-UID results in the normal case; configure **not to ignore size limit/partial result errors** when results must be unique.
- `timeLimit(2_000)` is in **milliseconds** in Spring LDAP/JNDI; it does not replace connect/read timeouts.
- `LdapQueryBuilder.where(...).is(uid)` escapes filter values; never concatenate `"(uid=" + uid + ")"`.
- An empty search may result from missing permissions, a non-existent entry, or wrong base/scope; environment errors must be separated from wrong login credentials.
- In large directories, `uid` uniqueness must be enforced via appropriate policies/indexes rather than relying solely on `List.size()`.

For production login flows, the framework-managed approach in section 11 or Spring Security in section 12 is usually better than wiring Search + Bind manually.

## 9. Example Authentication Service with Error Classification

To make the `getContext` API concrete, the snippet below pairs DN lookup with context creation. It is suitable for practice, **not a full replacement for web authentication**.

`service/DirectoryBindVerifier.java`:

~~~java
package com.example.directory.service;

import javax.naming.AuthenticationException;
import javax.naming.NamingException;
import javax.naming.directory.DirContext;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.support.LdapUtils;
import org.springframework.stereotype.Service;

@Service
public class DirectoryBindVerifier {

    public enum BindStatus {
        VALID,
        INVALID_CREDENTIALS
    }

    private final UserDnResolver resolver;
    private final ContextSource contextSource;

    public DirectoryBindVerifier(
            UserDnResolver resolver,
            @Qualifier("directoryContextSource")
            ContextSource contextSource) {
        this.resolver = resolver;
        this.contextSource = contextSource;
    }

    public BindStatus verify(String uid, String password) {
        if (uid == null || uid.isBlank()
                || password == null || password.isEmpty()) {
            // Do not attempt an LDAP Bind with an empty password.
            return BindStatus.INVALID_CREDENTIALS;
        }

        // Search/DNS/TLS/ACL errors must be classified separately.
        // Do not treat every infrastructure failure as a wrong password.
        String userFullDn = resolver.resolveUniqueFullDn(uid);

        DirContext ctx = null;
        try {
            ctx = contextSource.getContext(userFullDn, password);

            // Depending on the provider, Bind may be deferred lazily;
            // real apps should use an authenticate API with a callback
            // when a verifying operation under the user context is needed.
            return BindStatus.VALID;
        } catch (AuthenticationException invalid) {
            return BindStatus.INVALID_CREDENTIALS;
        } catch (NamingException infrastructureOrPolicy) {
            throw new IllegalStateException(
                    "Directory authentication unavailable",
                    infrastructureOrPolicy);
        } finally {
            LdapUtils.closeContext(ctx);
        }
    }
}
~~~

**Business warning:** `resolveUniqueFullDn` in the example throws if no entry exists, duplicates exist, or a resource error occurs. In a login system, map "thorough Search found no entry" to authentication failure with the **same generic message** as a wrong password, while logging ACL/timeout/TLS errors as incidents. Never return raw exceptions or DNs to the API caller.

Also, per Spring LDAP documentation warnings, some mechanisms/servers require **performing an additional operation on the new context** to trigger real authentication. Thus, returning `VALID` right after acquiring the context only illustrates the common path; **do not use this example as a production authenticator** without testing your provider. Use `LdapTemplate.authenticate(...)`, `LdapClient.authenticate(...)`, or Spring Security and supported callbacks to avoid this pitfall.

## 10. Using a Specified Identity to Perform Operations Under ACLs

`getContext` is not only for authentication. It returns a `DirContext`, so the application can perform Lookup, Search, or Modify **under the passed Bind identity**, provided the server permits it.

Example verifying a read-only account:

~~~java
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.DirContext;

import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.support.LdapUtils;

public String readLanAsSpecifiedIdentity(
        ContextSource source,
        String approvedPrincipalDn,
        String secret) throws NamingException {

    DirContext ctx = null;
    try {
        ctx = source.getContext(approvedPrincipalDn, secret);

        Attributes attrs = ctx.getAttributes(
                "uid=lan,ou=people",
                new String[] { "cn", "sn" });

        Attribute cn = attrs.get("cn");
        return cn == null ? null : cn.get().toString();
    } finally {
        LdapUtils.closeContext(ctx);
    }
}
~~~

With `ContextSource.base=dc=example,dc=org`, `"uid=lan,ou=people"` is a valid relative name in the example. If the account lacks ACL permission to read `cn`, the server may omit the attribute or throw an exception depending on permission type and operation. **Never escalate privileges** by retrying with an admin account when a read is denied.

### Performing Modify Under an Approved Identity

For a fixed administrative workflow, `DirContext` supports:

~~~java
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

ModificationItem changeTitle = new ModificationItem(
        DirContext.REPLACE_ATTRIBUTE,
        new BasicAttribute("title", "Senior Developer")
);

// Call only when ctx is Bound as an authorized account,
// and the HTTP actor has already passed admin authorization checks:
ctx.modifyAttributes(
        "uid=lan,ou=people",
        new ModificationItem[] { changeTitle });
~~~

**Never use** this write snippet inside a user authentication method. It merely shows that `DirContext` operates under **the LDAP permissions of the Bound identity**. Obtaining a "read-write" context or passing an admin principal **does not make the workflow safe** if the API lets clients choose arbitrary target DNs or modifications.

In production, a **dedicated service account for administrative functions** with `LdapTemplate` and narrow ACLs is usually easier to manage and audit than accepting arbitrary admin principals/passwords per request.

## 11. When Only Authentication Is Needed, Prefer LdapTemplate.authenticate

Spring LDAP already provides a **Search entry then Bind with discovered DN** flow with framework-managed context handling.

Example:

~~~java
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

// Check password != null && !password.isEmpty() first.
LdapQuery query = LdapQueryBuilder.query()
        .base("ou=people")
        .searchScope(SearchScope.SUBTREE)
        .countLimit(2)
        .timeLimit(2_000)
        .where("objectClass").is("inetOrgPerson")
        .and("uid").is(validatedUid);

// On Spring LDAP versions supporting this API, failed authentication
// is surfaced through the appropriate exception.
ldapTemplate.authenticate(query, password);
~~~

Advantages:

- Uses the filter builder and exact search base.
- Avoids assembling login DNs from raw HTTP strings.
- The framework handles Binding the discovered entry via `ContextSource#getContext(...)`.
- Frees the service from manually managing every context-closing detail.
- Offers an overload accepting **`AuthenticatedLdapEntryContextMapper`** to run operations on the authenticated context.

### Running Operations on the Authenticated Context

Some environments require executing an extra operation after creating the context. Spring LDAP provides the overload:

~~~java
ldapTemplate.authenticate(
        query,
        password,
        (ctx, entryIdentification) -> {
            // entryIdentification.getRelativeName() is the relative DN.
            // An operation here executes on the user-authenticated context,
            // not a new context acquired by the reader template.
            try {
                return ctx.getAttributes(
                    entryIdentification.getRelativeName(),
                    new String[] { "uid" }
                );
            } catch (javax.naming.NamingException error) {
                throw new IllegalStateException(
                        "Authenticated context lookup failed",
                        error);
            }
        }
);
~~~

In this example, the callback reads the `uid` attribute. If the user's ACL **denies reading `uid`**, the callback can fail even with a valid Bind; choose an allowed operation or an authentication strategy suited to your directory. Never use an operation with side effects just to "test if logged in".

Spring LDAP documentation also provides `LdapClient.authenticate()` with a fluent syntax; depending on your version, it can be used when ODM is not needed. If the application implements full web login, Spring Security offers stronger support for sessions, authorization, and user handling.

### Choosing the Right Tool

| Need | Recommended Approach |
| --- | --- |
| Understand and work with `DirContext` under a specific principal | `ContextSource.getContext(principal, credentials)`. |
| Authenticate user from `uid`, find DN then Bind | `LdapTemplate.authenticate` or `LdapClient.authenticate`. |
| Web login with sessions/cookies/authorization/CSRF | Spring Security LDAP. |
| Regular Search/CRUD with a service account | `LdapTemplate`/Spring Data LDAP repositories. |
| Execute operations with identity from Spring Security | Controlled `AuthenticationSource` configuration, or a dedicated service. |

## 12. ContextSource AuthenticationSource: Controlled Dynamic Identity

`AbstractContextSource` supports configuring an `AuthenticationSource`. Unlike an explicit `getContext(principal, credentials)` call, `AuthenticationSource` supplies a principal/password for **each created context** when `getReadOnly`/`getReadWrite` requires an authenticated environment.

Per Spring LDAP documentation, `SpringSecurityAuthenticationSource` can be used when you want the default context of an LDAP flow to be created using the identity of the user currently authenticated by Spring Security.

However, this is an architectural choice with many constraints:

1. The application must actually use `LdapAuthenticationProvider` or an authentication mechanism ensuring the LDAP principal/credential types match.
2. The security context source must hold suitable credentials; sessions/JWTs usually **do not contain** a reusable LDAP password for Binding.
3. Never store user passwords in sessions or logs merely for convenience in subsequent LDAP operations.
4. When HTTP requests run asynchronously or on schedulers, the security context may not exist or propagate as expected.
5. Connection pooling must never swap contexts across different principals.
6. LDAP permissions depend on the account's real ACLs, not standalone `@PreAuthorize` annotations.

**Never mutate `userDn`/`password` on a singleton bean** to simulate an `AuthenticationSource`. If per-request identity switching is required, design a proper authentication bean/source, review security boundaries, and test concurrency.

In most directory CRUD applications, the more controllable choice is a **read-only service account** for Searches and a **narrowly scoped admin service account** for writes, while Spring Security enforces API caller permissions in the Java layer.

## 13. Relation to Spring Data LDAP Repositories and ODM

Spring Data LDAP provides mapping of entries to Java entities:

~~~java
package com.example.directory.model;

import javax.naming.Name;

import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=people",
    objectClasses = {
        "top", "person", "organizationalPerson", "inetOrgPerson"
    }
)
public class DirectoryPerson {

    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String name;

    @Attribute(name = "sn")
    private String surname;

    @Attribute(name = "mail")
    private String email;

    // Constructor/getter/setter in a real application.
}
~~~

Repository:

~~~java
package com.example.directory.repo;

import org.springframework.data.ldap.repository.LdapRepository;
import com.example.directory.model.DirectoryPerson;

public interface DirectoryPersonRepository
        extends LdapRepository<DirectoryPerson> {
}
~~~

Repositories typically use the `LdapTemplate`/`LdapOperations` configured at startup, acquiring contexts through that template's `ContextSource`.

**Calling `contextSource.getContext(userDn, password)` does not automatically change the identity of a repository** sharing the `directoryLdapTemplate` bean. Likewise, `@Entry(base="ou=people")` only describes the mapping location and **does not specify the Bind identity**.

### Responsibility Table

| Component | What It Determines |
| --- | --- |
| `@Entry(base="ou=people")` | Which branch the entity class lives under when ODM computes DNs. |
| `@Id Name dn` | DN of the mapped Java entry. |
| `LdapTemplate` | Executes Search/CRUD through the configured `ContextSource`. |
| `ContextSource.getContext(userDn, password)` | Creates **a dedicated context** using the specified principal/credentials. |
| Spring Security | Authenticates/authorizes application callers. |
| LDAP ACLs | What the context can actually do in the directory. |

If a use case requires repositories to operate as the current user's identity, it cannot be solved by calling `getContext` once outside and then calling a normal repository. It requires a context/operations architecture configured for that identity with lifecycle management and permission boundaries.

## 14. Distinguishing LDAP Bind from LdapTemplate's CRUD bind

Two APIs have easily confused names:

| API | Meaning |
| --- | --- |
| `ContextSource.getContext(principal, credentials)` | Creates a context via **authentication LDAP Bind** with the specified identity. |
| `LdapTemplate.bind(Name dn, Object obj, Attributes attrs)` | Creates a **new entry** in the directory (LDAP Add in template usage semantics). |
| `LdapTemplate.unbind(Name dn)` | **Deletes an entry** in the directory, not "log out". |
| `DirContext.close()` / `LdapUtils.closeContext(ctx)` | Releases the used context/connection. |

**Never** call `LdapTemplate.unbind(...)` to "log out a user": it can delete the **user entry** if the account has permission. Closing `DirContext` is a client lifecycle operation; it does not delete an LDAP entry.

`getReadWriteContext()` also does not mean the user "has admin rights". Only server ACLs decide whether Add/Modify/Delete/Modify DN operations are permitted.

## 15. Context Lifecycle, Pooling, and Thread Safety

### 15.1. Standard Lifecycle

~~~text
Obtain Spring-managed ContextSource
       |
       v
getContext(principal, credentials)
       |
       v
Use DirContext in a short scope
       |
       v
finally { LdapUtils.closeContext(ctx); }
~~~

Guidelines:

- Acquire the context as close as possible to the actual operation.
- Never store `DirContext` in an HTTP session or share it across requests.
- Never pass a context to another thread without strict lifecycle control.
- Close the context even when Search/Modify throws `NamingException`.
- Never log context objects or JNDI environments; they may contain principals/credentials.
- Under high login volume, rate-limit and bound connection load; never leave thousands of unclosed contexts open.

### 15.2. Pooling and getContext

Per the `ContextSource#getContext` Javadoc, this call **does not use native Java LDAP pooling**, even if pooling is enabled on `ContextSource`, so password changes take effect as soon as possible.

Do not assume **every custom wrapper/pool** in the wild behaves identically; when adding `PoolingContextSource` or another proxy layer, verify its contract and test it. Spring LDAP has separate pooling documentation; never reuse Lan's authenticated context for Minh.

### 15.3. Does getReadOnlyContext Truly Forbid Writes?

The method name expresses **intended usage**. In `AbstractContextSource`, by default both read-only and read-write methods may Bind with the configured principal. Therefore, **only ACLs** reliably guarantee a reader account cannot write to the directory.

If a reader was mistakenly granted LDAP Modify permissions, calling `getReadOnlyContext()` **is not a reliable substitute for ACLs**.

## 16. Securing Credentials and Connections

### 16.1. Never Send Simple Bind Over Plaintext

User/Bind account passwords must be transmitted over a secure channel:

- `ldaps://ldap.example.org:636` with a valid certificate; or
- StartTLS completed **before Simple Bind** on a supported connection.

Verify CA, certificate chain, hostname/SAN, and TLS policy. Never "fix" handshake failures by disabling verification or automatically falling back from LDAPS to unencrypted `ldap://`.

`getContext` does not turn an `ldap://` URL into an encrypted connection by itself. A secure channel must be established/configured before sending credentials.

### 16.2. Beware of Empty Passwords

LDAP Simple Bind has special edge cases involving **unauthenticated authentication** or anonymous authentication. Depending on server/configuration, a Bind request with a DN and an empty password may not mean "verify account with empty password" as the application expects.

Therefore:

~~~java
if (password == null || password.isEmpty()) {
    throw new IllegalArgumentException(
            "Non-empty credentials required");
}
~~~

**Do not** call `password.strip()` or `trim()` before Binding: whitespace can be a valid part of a password. Checking only `isEmpty()` does not reject whitespace-only passwords; if policy forbids those, enforce an explicit rule without silently altering user input.

### 16.3. Never Log Secrets or Enumeration Hints

Do not log:

- User passwords.
- `Context.SECURITY_CREDENTIALS` or the JNDI environment.
- Full LDAP Bind DNs when unnecessary or unauthorized.
- Raw exceptions containing DNs, endpoints, or internal policy details in HTTP responses.

Logs may include request ID, operation, coded statuses such as `AUTH_FAILURE`/`DIRECTORY_UNAVAILABLE`, directory region, and duration, subject to data protection policy.

### 16.4. Brute-Force Protection

Receiving username/password and calling `getContext` is typically part of login:

- Enforce rate limiting, throttling, and brute-force/password-spraying detection.
- Respect the directory's account lockout policy; do not retry multiple usernames/passwords against the same target.
- Do not expose differences between "account exists" and "wrong password" to unauthorized callers.
- Ensure credentials are retained only as briefly as needed and never cache passwords.
- When using Spring Security, apply session, CSRF, and authorization policies suited to the client type.

### 16.5. Referrals and Identity

A directory may return referrals to other servers. Never enable unconditional auto-follow when a context holds a user's password, because the provider may inherit the JNDI environment and forward credentials to an untrusted destination. This example sets `source.setReferral("throw")` so the application handles it explicitly; if multiple servers are needed, configure separate endpoints/credentials and an allowlist.

## 17. Identifying Errors at the Right Layer

When working directly with `DirContext`, JNDI exceptions generally belong to `javax.naming`.

| Error or Case | Common Symptom | What Not to Misconclude |
| --- | --- | --- |
| Wrong DN/password | `javax.naming.AuthenticationException`, LDAP 49. | Do not split into wrong username vs. wrong password from message text. |
| Context Bind succeeds yet attribute unreadable | Hidden attribute or permission error, possibly LDAP 50. | Do not treat as authentication failure. |
| DN missing | `NameNotFoundException`/LDAP 32. | Not equivalent to wrong password. |
| Invalid DN syntax | `InvalidNameException`/LDAP 34 or parser error. | Do not retry as admin. |
| Server refuses connection | `CommunicationException` or network exception. | Do not fabricate LDAP 49 when no Bind response was received. |
| Wrong TLS certificate | SSL/TLS handshake failure. | Do not fall back to plaintext. |
| Referral not followed | `ReferralException`/`PartialResultException` depending on operation/provider. | Do not treat the Search as complete. |
| ACL forbids Modify | LDAP `insufficientAccessRights (50)` or matching exception. | Do not "escalate permissions" just because Java method says read-write. |

### JNDI Exceptions Differ from Spring LDAP Exceptions

If calling `contextSource.getContext(...)` or `ctx.getAttributes(...)` directly, you primarily handle **checked `javax.naming.NamingException`**. If calling via `LdapTemplate`/repositories, Spring LDAP normally **translates JNDI exceptions** into the unchecked `org.springframework.ldap.*` hierarchy.

For example, two class names look very similar:

~~~java
javax.naming.AuthenticationException
org.springframework.ldap.AuthenticationException
~~~

**Do not import the wrong one** when writing a `catch` block for a direct `getContext` call. For timeout/server-unavailable errors, record service status rather than returning "wrong password"; if authentication is part of a web API, keep public responses safe and consistent.

## 18. Practicing Identity Verification with the LDAP CLI

Before writing code, verify the Bind DNs on a **test** directory using the LDAP CLI. The following commands use LDAPS with trusted certificates.

### 18.1. Bind with Reader Service Account

~~~bash
ldapwhoami -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=svc-directory-reader,ou=service,dc=example,dc=org" -W
~~~

### 18.2. Bind as Lan

~~~bash
ldapwhoami -x \
  -H ldaps://ldap.example.org:636 \
  -D "uid=lan,ou=people,dc=example,dc=org" -W
~~~

`-W` prompts for the password interactively, avoiding placing passwords on the command line. A successful output usually shows the identity authenticated by the server. **Never repeatedly test wrong passwords** on a real system, as that can trigger account lockout.

### 18.3. Test Lan's Read Permissions

~~~bash
ldapsearch -x \
  -H ldaps://ldap.example.org:636 \
  -D "uid=lan,ou=people,dc=example,dc=org" -W \
  -b "uid=lan,ou=people,dc=example,dc=org" -s base \
  "(objectClass=inetOrgPerson)" \
  dn uid cn sn mail
~~~

### 18.4. Test Write Permissions in a Controlled Way

In a test directory, prepare a dedicated fixture entry and a Modify command expected to be rejected for the reader account. Operate only on recoverable data, then re-read the entry to confirm nothing changed.

**Never** use `ldapmodify` to try changing a real user's password or deleting a production entry to "see how permissions work".

### 18.5. Checking ContextSource Base DN

If `ContextSource.base=dc=example,dc=org`, Spring LDAP can use `uid=lan,ou=people` during lookups. The `ldapsearch` command usually takes the **full** DN in `-b`, so do not confuse CLI syntax with the naming context inside Java.

## 19. Integration Testing with Two Identities

A useful test must prove that two `getContext` calls obtain **two independent contexts with different ACLs**, not merely assert non-null objects.

### Test Matrix

| Test Case | Operation | Expectation |
| --- | --- | --- |
| Reader valid Bind | `getContext(readerDn, readerPassword)` | Context acquired and allowed reads work. |
| Lan valid Bind | `getContext(lanFullDn, lanPassword)` | Lan's context acquired. |
| Lan wrong password | `getContext(lanFullDn, wrongPassword)` | Authentication fails. |
| Empty password | Validate input before call. | No empty-password Bind sent. |
| Relative DN passed as principal | `getContext("uid=lan,ou=people", password)` | Do not rely on auto-appending base; use full DN. |
| Full DN passed to lookup on context with base | `ctx.getAttributes(fullDn)` | Do not assume framework strips base; use relative DN. |
| Reader attempts Modify | `ctx.modifyAttributes(...)` | Rejected by ACL. |
| Writer account Modifies allowed attribute | Modify `title` on fixture. | Permitted; does not alter DN or other attributes. |
| Reader attempts Modify after writer used a separate context | Reader Modifies again. | Still rejected; no identity mix-up. |
| Missing entry | Read non-existent DN. | Classified as missing entry, not mistaken for Bind error. |
| LDAP connection lost | Stop test server. | Transport error, not wrong password. |
| Invalid TLS certificate | Use invalid test CA/host. | Bind fails; TLS is not bypassed. |
| Insufficient permission to read base | User Bind succeeds yet base lookup is denied. | Distinguish authentication from authorization. |
| Referral to another server | Configure test referral. | Secret is not forwarded outside policy. |
| Concurrent requests | Authenticate Lan/Minh simultaneously. | No credential bleed; `ContextSource` bean is not mutated. |
| Forgot to close context | Load/connection metrics test. | Rising open context/socket count is detected. |
| Password changed | Re-bind with old secret. | Does not rely on stale pooled auth context; verified per server policy. |

### JUnit 5 Example: Reading with a User Context

This is an **integration** test assuming the directory fixture and test secret are present in the environment. Lan's account must be permitted by LDAP ACLs to read `cn` on her own entry.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import javax.naming.directory.Attributes;
import javax.naming.directory.DirContext;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.support.LdapUtils;

@SpringBootTest
class SelectedIdentityContextIntegrationTest {

    @Autowired
    @Qualifier("directoryContextSource")
    ContextSource contextSource;

    @Value("${test.ldap.lan-password}")
    String testPassword;

    @Test
    void contextUsesSpecifiedUserIdentity() throws Exception {
        DirContext ctx = null;
        try {
            ctx = contextSource.getContext(
                "uid=lan,ou=people,dc=example,dc=org",
                testPassword
            );

            Attributes attrs = ctx.getAttributes(
                "uid=lan,ou=people",
                new String[] {"cn"}
            );

            assertEquals(
                "Nguyen Thi Lan",
                attrs.get("cn").get().toString()
            );
        } finally {
            LdapUtils.closeContext(ctx);
        }
    }
}
~~~

To test **no identity mix-up**, Bind separately as reader, Lan, and an admin account; run the same Modify operation on the fixture and compare results against ACLs. Never mock `ContextSource` to "prove" real permissions; mocks do not execute LDAP Binds or server ACLs.

### Tests Must Separate Infrastructure Failures from Wrong Passwords

- Unit test: when password input is empty, the service **does not call** `getContext`.
- Integration test: wrong secret -> expected authentication error.
- Fault injection: unresponsive LDAP server -> transport/timeout error, **not** wrong password.
- Lazy authentication: force an appropriate operation or use an authenticate API with a callback to confirm provider behavior.
- Cleanup: every context must be closed in `finally`; load tests can observe open connection counts.

## 20. Common Anti-Patterns

| Anti-pattern | Risk | Correct Approach |
| --- | --- | --- |
| Calling `setUserDn`/`setPassword` on a singleton per request | Credential leak/mix-up across threads. | `getContext(principal, credentials)` or separate beans/contexts. |
| Using `uid=lan` as principal even though `ContextSource` has base | Bind may fail to select the right identity. | Use full DN. |
| Passing full DN to a base-configured Lookup expecting auto-trimming | Doubles the base or targets wrong entry. | Use DN relative to `ContextSource`. |
| Failing to close `DirContext` | Resource/connection leak. | `LdapUtils.closeContext(ctx)` in `finally`. |
| Treating `getReadOnlyContext` as a read-only ACL | Reader may still have Modify permission on the server. | Verify and restrict LDAP ACLs. |
| Assuming a returned context always means Bind succeeded on all providers | Lazy authentication may mask failure. | Authenticate API with callback or verifying operation. |
| Treating every `NamingException` as wrong password | Hides network, ACL, TLS, and referral errors. | Classify exceptions by layer. |
| Letting HTTP clients specify arbitrary full Bind DNs | Increases abuse/enumeration risk and bypasses scope policy. | Resolve UID inside a trusted OU and verify uniqueness. |
| Building Search filters via raw input concatenation | LDAP injection or overly broad Search. | `LdapQueryBuilder`/filter builders. |
| Using an admin account to retry a user's failed Bind | Breaks authentication and authorization boundaries. | Fail closed; never fall back on credentials. |
| Using native pooling for user Binds expecting new passwords to apply immediately | May reuse stale/unsuitable contexts. | Per contract `getContext` skips native pooling; test wrappers. |
| Using LDAP Simple Bind over unencrypted `ldap://` | Passwords exposed on the wire. | LDAPS/StartTLS with certificate verification. |
| Using `LdapTemplate.unbind` to "log out" | Deletes the LDAP entry. | Close the context; handle logout in web security. |
| Enforcing reader role in Java while LDAP ACL still allows writes | Wrong infrastructure protection layer. | Test LDAP ACLs with the actual Bind DN. |

## 21. Extended Exercises

**Exercise 1 — Compare the three methods.** With a reader account and a user account, record the Bind identity of `getReadOnlyContext`, `getReadWriteContext`, and `getContext(userDn, password)` by inspecting `ldapwhoami` and test logs. Explain why "read-only" does not guarantee writes are impossible.

**Exercise 2 — Safe DN lookup.** Write `UserDnResolver` searching only in `ou=people` using `LdapQueryBuilder`, handling 0/1/many results and size limit errors. Use `DirContextOperations.getNameInNamespace()` instead of concatenating a raw DN from UID.

**Exercise 3 — Closing contexts.** Write a unit test/mock around an operation that throws an exception to verify `LdapUtils.closeContext` or `DirContext.close()` is still invoked along the proper cleanup path.

**Exercise 4 — Test ACLs.** Use the same target entry and two test-configured principals (reader/admin). For reader, Modify must be rejected; for properly authorized admin, modifying `title` succeeds. Then re-read the entry to verify.

**Exercise 5 — Authentication callback.** Use the `LdapTemplate.authenticate(query, password, mapper)` overload to read `uid` on the authenticated context and compare with calling `getContext` directly. Discuss why callbacks help verify behavior on servers/providers with lazy Bind.

**Exercise 6 — Spring Security.** Design a login flow using LDAP Bind and mapping `groupOfNames.member` groups to allowlisted application authorities, without storing the LDAP password in the session.

**Exercise 7 — TLS and pooling.** Configure an LDAPS test server and verify certificate hostname. After changing a test account's password, test authenticating with the old and new passwords. Evaluate differences with any wrappers/pools the application actually uses.

**Exercise 8 — Referrals.** Configure an LDAP referral from the test server to a non-allowlisted endpoint. Verify the application does not automatically forward the user's password to that target.

## 22. Self-Assessment Questions

1. Is `ContextSource` a factory or a single login session?
2. How does `getContext(principal, credentials)` differ from `getReadOnlyContext()`?
3. Does the principal passed to `getContext` need to be a full DN when `ContextSource` already has a base?
4. Why is the name passed to `ctx.getAttributes(...)` typically a relative DN when the context already has a base?
5. Why should you not call `setUserDn/setPassword` on a singleton per HTTP request?
6. Does `getReadWriteContext` let you bypass LDAP ACLs?
7. If Bind succeeds yet lookup gets `insufficientAccessRights (50)`, did the user fail authentication?
8. Why must a context from `getContext` be closed with `LdapUtils.closeContext`?
9. Does `getContext` use native Java LDAP pooling by default? Why does this matter for password changes?
10. Why must empty passwords be rejected before LDAP Simple Bind?
11. If a user knows only their `uid`, how do you locate the correct, unique DN?
12. How does `LdapQueryBuilder` protect filters, and how does it differ from `LdapNameBuilder`?
13. When should you use `LdapTemplate.authenticate` instead of manually wiring Search + `getContext`?
14. If a provider defers authentication, why does receiving a created context not always mean Bind succeeded?
15. Under what conditions is `SpringSecurityAuthenticationSource` suitable, and why should plaintext passwords never be stored in the session?
16. Why does repository `save` not automatically switch to an identity passed into a separate `getContext` call?
17. Why must `LdapTemplate.unbind` never be used as "LDAP logout"?
18. What must be tested to prove a reader context cannot Modify entries?
19. Is a TLS handshake failure necessarily LDAP `invalidCredentials (49)`?
20. Why must referrals be controlled before deciding which credentials to use when following them?

**Key takeaway:** `ContextSource.getContext(principal, credentials)` creates **a `DirContext` under the specified identity**, typically used to authenticate or perform intentional operations under that account's ACLs. Pass a **full DN** when Binding, use a **relative DN** for operations on a context with a base, close the context in `finally`, never mutate singleton credentials, and never confuse `DirContext` permissions with HTTP caller permissions. For login flows, prefer Spring LDAP's authenticate API or Spring Security and test against a real directory.

### References

- [Spring LDAP — ContextSource API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/ContextSource.html): `getReadOnlyContext`, `getReadWriteContext`, `getContext(principal,credentials)`, and pooling.
- [Spring LDAP — User Authentication](https://docs.spring.io/spring-ldap/reference/user-authentication.html): full DN on Bind, closing contexts, and lazy authentication notes.
- [Spring LDAP — Configuration](https://docs.spring.io/spring-ldap/reference/configuration.html): `LdapContextSource`, base, `AuthenticationSource`, and pooling.
- [Spring LDAP — AbstractContextSource API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/support/AbstractContextSource.html): default credentials, `anonymousReadOnly`, and lifecycle.
- [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html): `authenticate(LdapQuery,password)`, callbacks, Search/Lookup.
- [Spring LDAP — Pooling Support](https://docs.spring.io/spring-ldap/reference/pooling.html): pooling, context lifecycle, and validation.
- [Spring Security — LDAP Authentication](https://docs.spring.io/spring-security/reference/servlet/authentication/passwords/ldap.html): authentication, Bind, and web security integration.
- [Spring Data LDAP — Reference](https://docs.spring.io/spring-data/ldap/reference/): repositories, ODM, and directory connections.
- [Java SE — DirContext API](https://docs.oracle.com/en/java/javase/21/docs/api/java.naming/javax/naming/directory/DirContext.html): `getAttributes`/`modifyAttributes`/`close` methods.
- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511): Bind, Search, and LDAP result codes.
- [RFC 4513 — LDAP Authentication Methods and Security Mechanisms](https://www.rfc-editor.org/rfc/rfc4513): Simple Bind, unauthenticated authentication, and TLS.
- [RFC 4514 — LDAP DN String Representation](https://www.rfc-editor.org/rfc/rfc4514): DN syntax/escaping.
- [RFC 4515 — LDAP Search Filter String Representation](https://www.rfc-editor.org/rfc/rfc4515): filter escaping.
