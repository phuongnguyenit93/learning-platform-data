# Separating the LDAP Gateway from the Domain Service

## 1. Why Separate Them?

In a Spring application, LDAP typically stores accounts, display names, emails, groups, or identifying attributes. Meanwhile, the application has its own rules: who can view a profile, which fields are public, when information updates are allowed, and how accounts are combined with business data in the database. These two sets of responsibilities change for different reasons.

If a **domain service** calls **LdapTemplate** or **LdapClient** directly, manipulates **DirContext**, constructs DNs manually, or concatenates LDAP filters, every change in the directory structure can leak into the business logic. For example: moving users from **ou=people** to **ou=members**, changing the login attribute from **uid** to **sAMAccountName**, or changing how entries are searched will force modifications and retesting of classes that should only be responsible for profile rules.

The solution is to place an **LDAP gateway** in the infrastructure layer and have the business logic work through a **port (interface)** that describes the application's needs. The gateway is responsible for connecting, querying, mapping data, and handling LDAP communication errors. The class might be named **DirectoryUserGateway**, **DirectoryAccountPort**, or **LdapUserAdapter**; what matters is the direction of dependency.

Running example: a member management application needs to look up an account by username, display a public profile, and optionally update the email address in the LDAP directory. Assume the LDAP data resides under **ou=people,dc=example,dc=org**, the login identifier is **uid**, the display name is **cn**, and the email is **mail**. This is an *example schema*, not a mandatory convention for every LDAP server.

~~~mermaid
flowchart LR
    UI["REST controller / API"] --> UC["Application service / use case"]
    UC --> DOMAIN["Domain service / business rules"]
    UC --> PORT["DirectoryUserGateway (port)"]
    ADAPTER["SpringLdapUserGateway (adapter)"] -. "implements" .-> PORT
    ADAPTER --> TEMPLATE["LdapTemplate / LdapClient"]
    TEMPLATE --> SOURCE["ContextSource"]
    SOURCE --> LDAP[("LDAP directory")]
~~~

**Dependency rule:** the application and domain layers do not import Spring LDAP or **javax.naming** APIs. The infrastructure adapter depends on the application port and translates directory data into data types that the business logic understands.

## 2. Assigning Responsibilities Properly

| Component | Should Do | Should Not Do |
| --- | --- | --- |
| Domain model / domain service | Represent members, apply visibility rules, validate business meaning of data | Read DNs, build LDAP filters manually, manage connections |
| Application service (use case) | Orchestrate operations, call the gateway, map results to application responses, decide when to write | Contain LDAP schema details, call LdapTemplate directly |
| Port **DirectoryUserGateway** | Declare operations meaningful to the application, e.g., finding accounts and changing email | Return **Attributes**, **SearchResult**, **DirContextOperations**, or require callers to supply filters |
| Adapter **SpringLdapUserGateway** | Build queries, map **uid/cn/mail**, handle DNs, call LdapTemplate, normalize LDAP errors | Decide whether a user is allowed to change their email |
| **ContextSource** / configuration | LDAP URL, base DN, bind account, TLS, timeouts, pooling options | Hardcode passwords in source code or replace business rules |

A good port uses **intent-based** naming: **findByAccountName**, **changeEmail**, **findMemberships**. Avoid designing methods like **search(String rawFilter)** or **modify(Name dn, ModificationItem[] changes)** in the port; those are protocol details that defeat the purpose of the boundary you just created.

If the application uses a relational database, the business data repository and the LDAP gateway are **two independent data sources**. Do not assume LDAP operations will automatically participate in a JPA transaction. Decisions about synchronization, compensation, or event publishing when updating multiple systems must live in the application orchestration layer.

## 3. Defining an LDAP-Independent Contract

The example uses Java 17 and illustrative package names. Each **public** definition below resides in its own Java file in the project.

The **domain model** represents the member information used by the application:

~~~java
// domain/MemberIdentity.java
package com.example.members.domain;

public record MemberIdentity(
        String accountName,
        String displayName,
        String email
) {}
~~~

The **port** is placed in the application layer and uses only standard Java and domain types:

~~~java
// application/port/DirectoryUserGateway.java
package com.example.members.application.port;

import com.example.members.domain.MemberIdentity;
import java.util.Optional;

public interface DirectoryUserGateway {
    Optional<MemberIdentity> findByAccountName(String accountName);
    void changeEmail(String accountName, String newEmail);
}
~~~

**Not found** is a valid search result, so it uses **Optional.empty()**. **Unable to connect**, **insufficient bind permissions**, **inconsistent entry**, and **multiple entries found for a single account** are different situations and should not be turned into a "not found" result.

So that the application can distinguish infrastructure errors without importing Spring LDAP exceptions, you can declare a neutral exception:

~~~java
// application/port/DirectoryAccessException.java
package com.example.members.application.port;

public final class DirectoryAccessException extends RuntimeException {
    public enum Kind { UNAVAILABLE, DUPLICATE_ENTRY, INVALID_ENTRY }

    private final Kind kind;

    public DirectoryAccessException(Kind kind) {
        super("Directory operation failed: " + kind);
        this.kind = kind;
    }

    public DirectoryAccessException(Kind kind, Throwable cause) {
        super("Directory operation failed: " + kind, cause);
        this.kind = kind;
    }

    public Kind kind() {
        return kind;
    }
}
~~~

**Design note:** **MemberIdentity** and **DirectoryAccessException** do not contain DNs, **Attributes**, **LdapQuery**, or Spring-specific types. If you switch from OpenLDAP to Active Directory, the port and business rules can remain unchanged; mainly the mapping inside the adapter changes.

## 4. Keeping Business Rules in the Domain Service

In this example, a public profile may only display the account name and display name; email is a non-public attribute. If the directory lacks a display name, the application falls back to the account name. This is an **application rule**, not an LDAP responsibility.

~~~java
// domain/PublicMemberProfile.java
package com.example.members.domain;

public record PublicMemberProfile(
        String accountName,
        String displayName
) {}
~~~

~~~java
// domain/MemberProfilePolicy.java
package com.example.members.domain;

public final class MemberProfilePolicy {
    public PublicMemberProfile toPublicProfile(MemberIdentity member) {
        String name = member.displayName();
        if (name == null || name.isBlank()) {
            name = member.accountName();
        }
        return new PublicMemberProfile(member.accountName(), name);
    }
}
~~~

The application service coordinates retrieving the data and applying the policy. In a real project, **NoSuchElementException** can be replaced by a domain exception mapped to HTTP 404.

~~~java
// application/GetPublicMemberProfile.java
package com.example.members.application;

import com.example.members.application.port.DirectoryUserGateway;
import com.example.members.domain.MemberIdentity;
import com.example.members.domain.MemberProfilePolicy;
import com.example.members.domain.PublicMemberProfile;
import java.util.NoSuchElementException;
import org.springframework.stereotype.Service;

@Service
public class GetPublicMemberProfile {
    private final DirectoryUserGateway directory;
    private final MemberProfilePolicy policy = new MemberProfilePolicy();

    public GetPublicMemberProfile(DirectoryUserGateway directory) {
        this.directory = directory;
    }

    public PublicMemberProfile execute(String accountName) {
        MemberIdentity member = directory.findByAccountName(accountName)
                .orElseThrow(() -> new NoSuchElementException(
                        "Account not found: " + accountName));
        return policy.toPublicProfile(member);
    }
}
~~~

None of these three classes need to know the LDAP server address, **ou=people**, the **uid/cn/mail** schema, or how connections are created. You can test the visibility policy with just a **MemberIdentity** object, without an LDAP server.

## 5. Implementing the Gateway with Spring LDAP

The adapter is where Spring LDAP-specific logic is concentrated: **LdapTemplate**, **LdapQueryBuilder**, **ContextMapper**, **DirContextOperations**, and **ModificationItem**. The following example uses **LdapTemplate**; if the project chooses **LdapClient** or Spring LDAP ODM, only the adapter needs to change. **ContextSource** can be provided by Spring Boot from configuration.

~~~java
// infrastructure/ldap/SpringLdapUserGateway.java
package com.example.members.infrastructure.ldap;

import com.example.members.application.port.DirectoryAccessException;
import com.example.members.application.port.DirectoryUserGateway;
import com.example.members.domain.MemberIdentity;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.Optional;
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.stereotype.Repository;

@Repository
public class SpringLdapUserGateway implements DirectoryUserGateway {
    private final LdapTemplate ldapTemplate;

    public SpringLdapUserGateway(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    @Override
    public Optional<MemberIdentity> findByAccountName(String accountName) {
        return locate(accountName).map(LocatedMember::member);
    }

    @Override
    public void changeEmail(String accountName, String newEmail) {
        if (newEmail == null || newEmail.isBlank()) {
            throw new IllegalArgumentException("Email must not be blank");
        }
        LocatedMember found = locate(accountName)
                .orElseThrow(() -> new NoSuchElementException(
                        "Account to update not found"));

        ModificationItem[] changes = {
                new ModificationItem(
                        DirContext.REPLACE_ATTRIBUTE,
                        new BasicAttribute("mail", newEmail))
        };

        try {
            ldapTemplate.modifyAttributes(found.dn(), changes);
        } catch (org.springframework.ldap.CommunicationException ex) {
            throw new DirectoryAccessException(
                    DirectoryAccessException.Kind.UNAVAILABLE, ex);
        }
    }

    private Optional<LocatedMember> locate(String accountName) {
        if (accountName == null || accountName.isBlank()) {
            throw new IllegalArgumentException("Account name must not be blank");
        }

        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .attributes("uid", "cn", "mail")
                .where("uid").is(accountName);

        List<LocatedMember> matches;
        try {
            matches = ldapTemplate.search(
                    query,
                    (ContextMapper<LocatedMember>) context -> {
                        DirContextOperations entry = (DirContextOperations) context;
                        String uid = entry.getStringAttribute("uid");
                        if (uid == null || uid.isBlank()) {
                            throw new DirectoryAccessException(
                                    DirectoryAccessException.Kind.INVALID_ENTRY);
                        }
                        MemberIdentity member = new MemberIdentity(
                                uid,
                                entry.getStringAttribute("cn"),
                                entry.getStringAttribute("mail"));
                        return new LocatedMember(entry.getDn(), member);
                    });
        } catch (org.springframework.ldap.CommunicationException ex) {
            throw new DirectoryAccessException(
                    DirectoryAccessException.Kind.UNAVAILABLE, ex);
        }

        if (matches.size() > 1) {
            throw new DirectoryAccessException(
                    DirectoryAccessException.Kind.DUPLICATE_ENTRY);
        }
        return matches.stream().findFirst();
    }

    private record LocatedMember(Name dn, MemberIdentity member) {}
}
~~~

Details to understand when implementing:

1. **Query builder** builds the filter from the **accountName** input; avoid string concatenation like **"(uid=" + accountName + ")"** because inputs with special characters can break the filter or introduce LDAP injection. When building a DN from dynamic components, use **LdapNameBuilder** instead of manual DN string concatenation.
2. **base("ou=people")** is relative to the **base DN** configured in **ContextSource**. If the base DN is **dc=example,dc=org**, the search is scoped to **ou=people,dc=example,dc=org**. Do not repeat the base DN in both the configuration and the query.
3. **ContextMapper** lets you keep the entry's **actual DN** inside the adapter for updates. Do not assume every entry has a DN matching **uid=...,ou=people,...**: many schemas use **cn**, **entryUUID**, or different OU locations.
4. **attributes("uid", "cn", "mail")** limits the data retrieved. Verify the presence of required fields; optional attributes such as **cn** or **mail** may be absent. Never retrieve or log the **userPassword** attribute.
5. **modifyAttributes** replaces an existing attribute in the entry. Before calling the gateway, the application/domain layer should check update permissions and email rules; the gateway still validates basic input so it does not send empty requests.
6. **CommunicationException** is translated into a neutral exception. In production, add mappings for **AuthenticationException**, **NameNotFoundException**, **NoPermissionException**, schema violations, and timeouts according to each system's policy; do not collapse all errors into **Optional.empty()**.

This code is an example for the illustrative schema; attribute names, search base, how a single entry is uniquely identified, and write permissions must be adjusted for the actual LDAP server. To avoid inconsistencies if an entry is modified or moved between the search and update steps, you can catch the "entry no longer exists" error on write and apply an appropriate retry or conflict-reporting policy.

## 6. Configuring Connections, TLS, and Pooling at the Infrastructure Layer

In a Spring Boot project with Spring LDAP on the classpath, connection settings can be placed in **application.yml**:

~~~yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
~~~

**LDAP_BIND_DN** is a service account with only the minimum required permissions; secrets are loaded from environment variables or a secret manager. The example uses **LDAPS** to protect the connection. Certificate and hostname verification must be enforced against a managed truststore; do not disable TLS checks just to "get the connection working." If the infrastructure uses **StartTLS**, configure the handshake and connection lifecycle properly, and do not treat plain **ldap://** as an encrypted connection.

Options such as **connect/read timeouts**, **pooling**, connection limits, stale-connection checks, and **retry** mechanisms belong to the adapter/configuration layer. Consider pooling carefully with **TLS/StartTLS** and user-identity bind operations: connections may carry authentication state, so do not reuse them arbitrarily across principals. Only retry operations that are safe for the situation; an LDAP write may have succeeded even if the client received a timeout.

Do not write LDAP credentials, internal DNs, or filters containing sensitive data to standard logs. At the API layer, transient directory failures are usually translated into an appropriate temporary error response rather than exposing server details or the bind account.

## 7. Handling Authentication and Authorization at the Proper Boundary

Account lookup, **password authentication**, and **application authorization** are three distinct needs:

- **Profile lookup**: the gateway reads the required attributes using a least-privilege service account.
- **Authentication**: if you need to verify a user's password, design a separate port such as **DirectoryAuthenticationGateway** and perform bind/authentication through an appropriate mechanism (or use Spring Security LDAP integration). Do not read the password attribute directly from the entry to compare it.
- **Authorization**: the domain/application decides operation permissions based on application roles or policies; the gateway may provide LDAP group information mapped to a neutral model, but it does not decide who is allowed to edit a profile.

This is also why you should not pass a **DirContext** or **LdapUserDetails** object across layers. Doing so both exposes the authentication mechanism and locks business logic to a specific library.

## 8. Testing Each Boundary

No LDAP server is required to test the **domain service** and **application service**. For the domain, verify that an empty name is replaced by the account name and that email does not appear in the public profile. For the application, use a fake gateway to simulate found, not found, and gateway errors:

~~~java
// Unit test idea: mock the port, no network connection needed.
DirectoryUserGateway fake = new DirectoryUserGateway() {
    @Override
    public Optional<MemberIdentity> findByAccountName(String name) {
        return Optional.of(new MemberIdentity(
                "an", "Nguyễn An", "an@example.org"));
    }

    @Override
    public void changeEmail(String name, String email) {
        throw new UnsupportedOperationException();
    }
};

PublicMemberProfile actual = new GetPublicMemberProfile(fake).execute("an");
// Expected: accountName = "an", displayName = "Nguyễn An";
// the PublicMemberProfile type has no email property.
~~~

**Integration tests for the adapter** require a test LDAP server initialized with deterministic data (for example, an OpenLDAP container or a compatible embedded LDAP server). You should cover the following cases:

| Scenario | Expected Behavior |
| --- | --- |
| Exactly one entry matches **uid** | Maps **uid/cn/mail** accurately and returns the domain model |
| No entry found | **Optional.empty()**, not treated as an infrastructure failure |
| Multiple entries match | **DUPLICATE_ENTRY** error, does not arbitrarily pick the first element |
| Missing required attribute | **INVALID_ENTRY** error or equivalent data error |
| Input contains **\***, **(**, **)**, **\\** | Filter is properly escaped, preventing unintended queries |
| Updating email on a valid entry | Only the **mail** attribute is modified; DN is not constructed incorrectly |
| LDAP down, timeout, or bind lacks permissions | Exception is categorized; not disguised as "user does not exist" |
| Invalid TLS/certificate | Connection is rejected, does not silently fall back to unencrypted LDAP |

You can add architectural checks to ensure the **domain** and **application** packages do not depend on **org.springframework.ldap** or **javax.naming**. Some projects use ArchUnit; smaller projects can maintain import conventions and check them during code review.

## 9. Common Design Mistakes

| Symptom | Consequence | Fix |
| --- | --- | --- |
| Domain service injects **LdapTemplate** | Domain is coupled to Spring LDAP, unit tests become complex | Inject a port into the use case; move LDAP APIs into the adapter |
| Port accepts an LDAP filter or DN from the controller | Protocol and schema leak up to the API layer | Only accept parameters with business meaning, such as **accountName** |
| Gateway returns **Attributes** or an LDAP DTO | Caller must know **uid**, **cn**, **mail** attribute names | Map to **MemberIdentity** before returning |
| Treating every exception as "user not found" | Hides outages and configuration errors, leading to wrong decisions | Distinguish absent, unavailable, invalid data, and missing permissions |
| Concatenating DN/filter strings from input | Broken escaping and increased injection risk | Use **LdapQueryBuilder**, **LdapNameBuilder**, and mappers |
| Domain service updates both LDAP and JPA directly | Business rules are mixed with two non-transactional data sources | Coordinate via ports and design consistent failure/retry handling |
| Every feature shares one "do-it-all" gateway | Interface bloats, hard to replace and test | Split ports by purpose, such as lookup vs. authentication |

## 10. Project Application Checklist

1. Identify the application's tasks: identity lookup, attribute updates, reading groups, or authentication. Write the **port** in business terms before writing LDAP queries.
2. Keep models and domain rules free of Spring LDAP dependencies; put **uid/cn/mail**, base DN, entry DNs, and filters inside the adapter.
3. Use **ContextSource** with TLS and a least-privilege service account; verify certificates, set timeouts, and control pooling.
4. Standardize **not found** results and distinct directory errors; define retry, logging, and API response policies.
5. Test domain/application layers with a fake gateway; test the adapter against a real or test LDAP server with the corresponding schema.
6. When switching between OpenLDAP, Active Directory, Spring LDAP **LdapTemplate**, **LdapClient**, or ODM, review mainly the adapter and configuration; the business contract only changes if **application requirements** actually change.

**Conclusion:** separating the gateway lets the domain service focus on application rules and the application service orchestrate use cases, while Spring LDAP handles directory communication. Clear boundaries allow you to change schemas, connection mechanisms, and mapping logic without cascading changes into classes that have no need to understand LDAP.
