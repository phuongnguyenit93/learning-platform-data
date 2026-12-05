# Responsibility Boundaries Among the Configuration Layer, Repository, and Service

> **Chapter:** Spring Architecture  
> **Module:** SPRING_DATA_LDAP — accessing LDAP directory services via Spring Data LDAP, mapping hierarchical entries to Java objects, understanding DNs, objectClass, schemas, repository/LdapTemplate queries, CRUD, safe filters, connection security, and directory testing.

A Spring Data LDAP application typically has three groups of components that easily get blurred together: the **configuration layer**, the **Repository**, and the **application service**. When all three know LDAP URLs, assemble DNs, write filters, enforce business checks, and invoke CRUD, code quickly becomes hard to test, hard to change, and prone to security bugs.

A clean architecture divides responsibilities as follows:

- **Configuration** creates and wires infrastructure components: `ContextSource`, `LdapTemplate`, repository scanning, TLS, pooling, and related beans.
- **Repository** expresses how LDAP entities are stored and read: `@Entry` mapping, DN as ID, finder methods, and specialized persistence operations.
- **Service** executes use cases: validating business inputs, orchestrating operations, applying business rules, controlling outcomes, and returning appropriate data to callers.

This boundary lets you change endpoints, base DNs, query approaches, or entry storage details without modifying business logic across many places.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the role and scope of Configuration, Repository, and Service in a Spring Data LDAP application.
2. Describe dependency flow from services to repositories and from repositories to LDAP infrastructure.
3. Configure `LdapContextSource`, `LdapTemplate`, and `@EnableLdapRepositories` in a single composition root.
4. Map LDAP entries to Java entities using `@Entry`, `@Id`, and `@Attribute`.
5. Design repositories for finder methods and custom persistence operations.
6. Place validation, authorization, orchestration, and result handling in services.
7. Recognize anti-patterns such as assembling DNs in controllers, calling LDAP directly from services, and putting business rules into repositories.
8. Distinguish LDAP infrastructure errors from business errors and map errors at the right layer.
9. Test each layer independently and write integration tests against a real directory.

## 2. Overall Architecture

A typical flow:

~~~mermaid
flowchart TD
    HTTP["Controller / API"]
    SVC["Application Service"]
    REPO["Spring Data LDAP Repository"]
    FRAG["Custom Repository Operation"]
    ODM["ODM Mapping / Query Derivation"]
    TEMPLATE["LdapTemplate"]
    SOURCE["ContextSource"]
    LDAP["LDAP Directory"]

    CONFIG["Configuration"]
    CONFIG -. creates bean .-> TEMPLATE
    CONFIG -. registers .-> REPO
    CONFIG -. configures .-> SOURCE

    HTTP --> SVC
    SVC --> REPO
    REPO --> ODM
    REPO --> FRAG
    FRAG --> TEMPLATE
    ODM --> SOURCE
    TEMPLATE --> SOURCE
    SOURCE --> LDAP
~~~

In real applications, repositories and `LdapTemplate` share the appropriate connection configuration. Custom repository operations are where specialized LDAP operations belong when basic repository CRUD cannot express them well.

| Component | Question it answers | Primary responsibility |
|---|---|---|
| Configuration | How does the application connect to the directory? | URL, base DN, bind credentials, TLS, ContextSource, LdapTemplate, repository scanning |
| Entity/ODM | How is an LDAP entry represented in Java? | Object classes, DN, attribute mapping |
| Repository | Which operations read and write entities? | Finders, CRUD, query persistence, custom LDAP operations |
| Service | Which use cases does the application execute? | Business validation, orchestration, authorization, consistency policy, result mapping |
| Controller | How does HTTP/API communication work? | Parse requests, call services, format responses |

**Core point:** Configuration wires infrastructure; Repository encapsulates persistence; Service orchestrates business logic. Controllers should remain pure adapters for external protocols.

## 3. Dependencies Flow in One Direction

A manageable dependency direction:

~~~text
Controller
    |
    v
Application Service
    |
    v
Repository interface
    |
    v
Spring Data LDAP / custom persistence implementation
    |
    v
LdapTemplate / ContextSource
    |
    v
LDAP server
~~~

Configuration sits at the edge of the application, creating and wiring required beans. Services do not need to know how to create JNDI contexts or LDAP URLs. Repositories do not need to know which HTTP endpoint a request arrived from.

Rules to uphold:

- Controllers call services rather than calling repositories directly for every use case.
- Services depend on repository abstractions or persistence ports, never creating connections themselves.
- Repositories recognize entries and attributes according to the schema; they do not decide high-level business policies.
- Configuration does not contain conditions like "if the user is an admin, allow changing email".
- LDAP entities should not become default API response objects.
- Never allow a layer to call upward into a higher layer, such as a repository depending on a controller or service.

## 4. Suggested Package Structure

One way to organize a directory module:

~~~text
com.example.directory
├── config
│   └── LdapConfiguration.java
├── person
│   ├── api
│   │   ├── PersonController.java
│   │   └── PersonResponse.java
│   ├── application
│   │   ├── PersonDirectoryService.java
│   │   └── RegisterPersonCommand.java
│   ├── domain
│   │   └── PersonView.java
│   └── persistence
│       ├── PersonEntry.java
│       ├── PersonRepository.java
│       └── PersonDirectoryOperationsImpl.java
└── group
    ├── application
    └── persistence
~~~

This is an example, not a mandatory Spring rule. Smaller projects may use fewer packages; what matters is not mixing responsibilities.

| Package | May contain | Should NOT contain |
|---|---|---|
| config | ContextSource, LdapTemplate, repository scanning, TLS properties | Account creation rules, business authorization |
| persistence | ODM entities, repositories, custom queries/modifications | HTTP DTOs, UI messages, workflows |
| application/service | Use cases, validation, orchestration, policies | JNDI contexts, string-concatenated filters, TLS setup |
| api/controller | HTTP requests/responses, status codes | LDAP ModifyItems, Base DNs, bind passwords |
| domain | Business identity, value objects, domain rules | Spring bean wiring or connection details |

## 5. Configuration: Where LDAP Infrastructure Is Assembled

Configuration is responsible for creating the beans Spring Data LDAP needs to interact with the directory.

~~~java
package com.example.directory.config;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.ldap.repository.config.EnableLdapRepositories;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
@EnableLdapRepositories(
        basePackages = "com.example.directory.person.persistence",
        ldapTemplateRef = "ldapTemplate")
public class LdapConfiguration {

    @Bean
    public LdapContextSource ldapContextSource(
            @Value("${app.ldap.url}") String url,
            @Value("${app.ldap.base}") String base,
            @Value("${app.ldap.bind-dn}") String bindDn,
            @Value("${app.ldap.password}") String password) {

        LdapContextSource source = new LdapContextSource();
        source.setUrl(url);
        source.setBase(base);
        source.setUserDn(bindDn);
        source.setPassword(password);
        return source;
    }

    @Bean
    public LdapTemplate ldapTemplate(
            LdapContextSource ldapContextSource) {
        return new LdapTemplate(ldapContextSource);
    }
}
~~~

The example above uses one directory endpoint and one `LdapTemplate` bean. `@EnableLdapRepositories` registers repositories in the specified package and binds them to the configured template name.

Sample configuration values:

~~~yaml
app:
  ldap:
    url: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    bind-dn: uid=svc-directory,ou=services,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
~~~

Passwords should be injected from a secret manager or environment variables managed by the deployment platform. Never commit real credentials into source code repositories.

### Why not put the URL inside the service?

If a service creates `LdapContextSource` or `LdapTemplate` itself:

- Different use cases can accidentally use different base DNs.
- TLS, timeout, or pool settings easily become inconsistent.
- Unit tests have to know connection details.
- Changing environments requires editing application logic.
- Unnecessary duplicate contexts/connections may be created.

Configuration centralizes environmental differences and lets Spring manage bean lifecycles.

## 6. What Configuration Should and Should Not Do

Configuration should:

- Create `LdapContextSource` with URL, base DN, and bind identity.
- Configure LDAPS/StartTLS, trust material, timeouts, and pools per operational requirements.
- Create shared `LdapTemplate` beans.
- Declare repository scanning and bind the right template.
- Create beans for multiple directory sources if the architecture genuinely requires them.
- Bind properties from environment configuration and secrets.

Configuration should NOT:

- Check whether a UID already exists to decide if a user can register.
- Automatically create groups when a user is registered.
- Check whether someone has business authorization to edit an entry.
- Translate LDAP errors into HTTP messages.
- Build filter strings per use case.
- Contain multi-step workflows such as creating a user, adding groups, and publishing events.

You can use a `@ConfigurationProperties` class to group LDAP properties when configuration grows complex. This helps validate input configuration, without turning property classes into a home for business rules.

## 7. Repository: The Persistence Boundary

Repositories express storage operations in the language of entities.

~~~java
package com.example.directory.person.persistence;

import java.util.List;

import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository
        extends LdapRepository<PersonEntry> {

    List<PersonEntry> findByUid(String uid);
}
~~~

The repository lets services find entries by UID without needing to know the exact LDAP filter or how mappers convert Attributes into Java objects.

Responsibilities of a repository:

- Identify the entity/ID stored in the directory.
- Declare appropriate finder methods.
- Encapsulate queries by LDAP attributes.
- Provide CRUD according to Spring Data LDAP semantics.
- Host custom persistence operations when specialized LDAP actions are needed.
- Keep mapping and query details in the persistence layer.

Repositories should NOT:

- Return HTTP status codes.
- Check whether a user is allowed to approve a request.
- Send emails or call payment systems.
- Choose workflows based on business roles.
- Return UI messages.
- Decide multi-step retry policies for a use case.

### Why do finder methods belong in the Repository?

The method:

~~~java
List<PersonEntry> findByUid(String uid);
~~~

describes a way to retrieve data by the `uid` attribute. It does not say "log in", "invite employee", "approve account", or "grant role". Those are service use cases.

If a finder needs a complex filter or specific matching rules, those details still belong to persistence. Services only need a method with clear retrieval semantics.

## 8. ODM Entity: Representing an Entry, Not the Entire Domain

Spring LDAP ODM can map an entry to a Java class:

~~~java
package com.example.directory.person.persistence;

import javax.naming.Name;

import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=people",
    objectClasses = {
        "top",
        "person",
        "organizationalPerson",
        "inetOrgPerson"
    }
)
public class PersonEntry {

    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    @Attribute(name = "mail")
    private String mail;

    public PersonEntry() {
    }

    public Name getDn() {
        return dn;
    }

    public void setDn(Name dn) {
        this.dn = dn;
    }

    public String getUid() {
        return uid;
    }

    public void setUid(String uid) {
        this.uid = uid;
    }

    public String getCommonName() {
        return commonName;
    }

    public void setCommonName(String commonName) {
        this.commonName = commonName;
    }

    public String getSurname() {
        return surname;
    }

    public void setSurname(String surname) {
        this.surname = surname;
    }

    public String getMail() {
        return mail;
    }

    public void setMail(String mail) {
        this.mail = mail;
    }
}
~~~

Here:

- `@Entry` describes the object classes and base DN for the entity.
- `@Id` marks the DN identifying the entry.
- `@Attribute` binds Java fields to LDAP attributes.
- `Name` holds the DN in structured form instead of manipulating arbitrary strings.

The entity reflects the storage structure. It may contain attribute names, DNs, and schema details that an API should not expose directly.

### Do not confuse entities with DTOs

Do not return `PersonEntry` directly from a controller without deliberate intent. The entity may gain internal attributes in the future, or its DN/objectClass may be inappropriate to expose over the API.

Create a separate DTO/view:

~~~java
package com.example.directory.person.domain;

public record PersonView(
        String uid,
        String commonName,
        String surname,
        String mail) {
}
~~~

The service converts entities into views per the use-case contract. This allows changing LDAP mappings without automatically changing API responses.

## 9. Service: Where Use Cases Are Orchestrated

Services describe the actions the application wants to perform. Example of a use case reading a profile by UID:

~~~java
package com.example.directory.person.application;

import java.util.List;

import org.springframework.stereotype.Service;

import com.example.directory.person.domain.PersonView;
import com.example.directory.person.persistence.PersonEntry;
import com.example.directory.person.persistence.PersonRepository;

@Service
public class PersonDirectoryService {

    private final PersonRepository repository;

    public PersonDirectoryService(PersonRepository repository) {
        this.repository = repository;
    }

    public PersonView getPerson(String uid) {
        if (uid == null || !uid.matches("[A-Za-z0-9._-]{1,64}")) {
            throw new IllegalArgumentException("Invalid uid");
        }

        List<PersonEntry> matches = repository.findByUid(uid);

        if (matches.isEmpty()) {
            throw new PersonNotFoundException(uid);
        }
        if (matches.size() > 1) {
            throw new IllegalStateException(
                    "UID is ambiguous in the configured search base");
        }

        return toView(matches.get(0));
    }

    private static PersonView toView(PersonEntry entry) {
        return new PersonView(
                entry.getUid(),
                entry.getCommonName(),
                entry.getSurname(),
                entry.getMail());
    }
}
~~~

The service performs:

1. Validating the UID against the use case's input rules.
2. Calling the repository to fetch entries.
3. Handling zero-result or multi-result cases.
4. Converting the entity into an application view.

This example uses simple validation to keep responsibilities clear. Real projects can use Bean Validation, custom exceptions, and authorization policies.

**Note:** UID validation in the service does not replace filter or DN escaping. Repositories/LDAP APIs must still build safe queries; services must never assemble LDAP filters manually.

## 10. Services Should Not Contain LDAP Details

A service might mistakenly be written like this:

~~~java
@Service
public class BadPersonService {

    public PersonEntry find(String uid) {
        LdapContextSource source = new LdapContextSource();
        source.setUrl("ldaps://ldap.example.org:636");
        source.setBase("dc=example,dc=org");
        source.afterPropertiesSet();

        LdapTemplate template = new LdapTemplate(source);

        String filter = "(uid=" + uid + ")";
        // Call search directly and parse Attributes manually...
        return null;
    }
}
~~~

Problems:

- The service knows the URL, base DN, and context lifecycle.
- The filter is concatenated directly from input, risking escaping/injection bugs.
- Shared beans and configuration are not reused.
- Persistence is difficult to mock in unit tests.
- LDAP logic gets duplicated across multiple services.

The right approach is for the service to call the repository:

~~~java
@Service
public class PersonDirectoryService {

    private final PersonRepository repository;

    public PersonDirectoryService(PersonRepository repository) {
        this.repository = repository;
    }

    public List<PersonEntry> findByUid(String uid) {
        return repository.findByUid(uid);
    }
}
~~~

In this abbreviated snippet the service merely forwards the call; a real service should encapsulate meaningful use cases, validation, authorization, mapping, or orchestration. When simply exposing a basic finder, controllers/application facades may call according to project design, without creating empty pass-through services solely to add another layer.

## 11. Custom Repository Operations for Specialized LDAP Actions

Not every persistence operation fits a derived finder or `save(entity)`. For example, updating a single attribute should use LDAP Modify so the entire entry is not overwritten.

Declare a repository fragment:

~~~java
package com.example.directory.person.persistence;

public interface PersonDirectoryOperations {

    void replaceMailByUid(String uid, String newMail);
}
~~~

Implementation using `LdapTemplate`:

~~~java
package com.example.directory.person.persistence;

import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public class PersonDirectoryOperationsImpl
        implements PersonDirectoryOperations {

    private final LdapTemplate ldapTemplate;

    public PersonDirectoryOperationsImpl(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    @Override
    public void replaceMailByUid(String uid, String newMail) {
        Name relativeDn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        ModificationItem change = new ModificationItem(
                DirContext.REPLACE_ATTRIBUTE,
                new BasicAttribute("mail", newMail));

        ldapTemplate.modifyAttributes(
                relativeDn,
                new ModificationItem[] { change });
    }
}
~~~

Repository combining CRUD and the fragment:

~~~java
package com.example.directory.person.persistence;

import java.util.List;

import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository
        extends LdapRepository<PersonEntry>,
                PersonDirectoryOperations {

    List<PersonEntry> findByUid(String uid);
}
~~~

Spring Data repository composition merges fragment implementations into the main repository. Implementation naming, package discovery, and repository configuration must follow the conventions of your Spring Data version; placing the fragment implementation next to the interface keeps discovery straightforward.

**The boundary remains intact:** the service calls a meaningful persistence method; `LdapNameBuilder`, `ModificationItem`, and `LdapTemplate` details stay inside the adapter/repository fragment.

## 12. Service Calling a Custom Repository Operation

The service coordinates validation and business authorization before asking persistence to execute:

~~~java
@Service
public class PersonDirectoryService {

    private final PersonRepository repository;

    public PersonDirectoryService(PersonRepository repository) {
        this.repository = repository;
    }

    public void changeMail(String uid, String newMail) {
        validateUid(uid);
        validateMail(newMail);

        List<PersonEntry> matches = repository.findByUid(uid);

        if (matches.isEmpty()) {
            throw new PersonNotFoundException(uid);
        }
        if (matches.size() != 1) {
            throw new IllegalStateException("UID is not unique");
        }

        repository.replaceMailByUid(uid, newMail);
    }

    private static void validateUid(String uid) {
        if (uid == null || !uid.matches("[A-Za-z0-9._-]{1,64}")) {
            throw new IllegalArgumentException("Invalid uid");
        }
    }

    private static void validateMail(String mail) {
        if (mail == null || mail.isBlank() || mail.length() > 254) {
            throw new IllegalArgumentException("Invalid mail");
        }
    }
}
~~~

The service does not need to know which `ModificationItem` represents the attribute change. The repository fragment owns that detail.

The example above performs two LDAP operations: finding the person and modifying mail. Between those two operations, a race condition can occur if the entry is deleted/renamed or data changes concurrently. Pre-checking yields clear business errors, yet is not a transaction or compare-and-swap. The outcome of Modify on the server remains the final source of truth.

## 13. Who Is Responsible for DN, Filter, and Schema?

These details belong at the persistence boundary, though services may pass validated business keys.

| Detail | Layer that should handle it | Reason |
|---|---|---|
| Relative DN and base DN | Configuration + Repository | Tied to topology and entry placement |
| Building RDNs with `LdapNameBuilder` | Repository/adapter | DN representation rules |
| Escaping filter assertions | Repository/query builder | Protects LDAP filter syntax |
| Object class and attribute mapping | ODM entity/schema | Reflects entry structure |
| Choosing search base/scope | Repository | Part of the persistence query |
| Whether a UID is valid per business rules | Service/domain policy | Application rules |
| Whether caller has permission to edit profile | Security/application service | Authorization |
| Whether `mail` is updated via Modify or entity save | Repository/custom operation | Persistence implementation decision |
| URL, TLS, bind account | Configuration/secret management | Infrastructure and environment |

Never let a service accept a raw DN from a client and pass it straight into a repository when the client is not authorized to choose directory locations. Typically APIs accept a UID or employee ID, the service validates the business identity, and the repository constructs the DN from configured base/OUs.

## 14. Distinguishing Repository and Service Through a Use-Case Example

Suppose the requirement is "transfer an employee to a new department and add them to the corresponding group".

A repository may provide operations such as:

- Find person by UID.
- Update department attribute.
- Find group by name.
- Add member DN to group.

The service coordinates sequence and rules:

1. Verify the requester has permission to transfer employees.
2. Verify the person exists and their status permits transfer.
3. Determine the target OU/group according to business rules.
4. Call the repository to update the attribute/entry.
5. Call the repository membership operation.
6. Handle each step's outcome and record state if a step fails.

The repository should not hardcode rules like "department A always belongs to group B" when that policy changes by business requirements. Nor should the service craft `(member=...)` filters or invoke JNDI directly.

### A multi-step workflow is not automatically atomic

An LDAP Modify on a single entry does not create a transaction spanning updates to a person entry and a group entry. If updating the person succeeds while adding the group member fails, the service must have a policy:

- Report an error indicating partial completion.
- Attempt compensation if the compensating action is safe.
- Persist workflow state/checkpoints to resume.
- Use LDAP transaction extensions only when supported by the directory/client and thoroughly tested.

Do not assume Spring's `@Transactional` with a database transaction manager rolls back LDAP changes.

## 15. Exceptions: Which Layer Handles What?

Errors can arise at several layers:

| Error | Initial detection point | How to handle |
|---|---|---|
| Invalid input UID format | Service | Validation error |
| Person not found | Service after repository result | Business not found |
| UID returns multiple entries | Service or repository contract | Ambiguous identity; investigate uniqueness |
| DN does not exist during Modify | Repository/LDAP adapter | Convert to appropriate persistence outcome; service decides use case |
| Schema violation | LDAP server, translated to exception by client | Preserve technical cause; map to business error if rules apply |
| Invalid credentials | Connection/bind layer | Report infrastructure/auth failure; never retry infinitely |
| Insufficient access rights | LDAP server | Fix ACLs or service account permissions |
| Timeout/network failure | ContextSource/client | Timeouts, bounded retries, handle unknown outcomes |
| Attribute mapping mismatch | ODM/repository | Fix mapping/schema contract |
| HTTP serialization error | Controller/API | Handle at the HTTP adapter |

Spring LDAP normally translates JNDI errors into Spring's exception hierarchy through template APIs (note that `org.springframework.ldap.NamingException` is a separate runtime hierarchy from `DataAccessException`). Never catch generic `Exception` and return an empty list, as that turns directory failures into "no data found".

Services can translate persistence errors into use-case errors, while preserving causes and distinguishing retryable errors from validation/ACL/schema errors.

## 16. Security: Bind Identity and Authorization Are Not the Same Responsibility

Configuration determines which account the application binds to LDAP with. That is the **technical identity** of the connection.

Service/Spring Security determines **whether the user invoking the use case has permission to perform the action**. That is application authorization.

Two distinct concepts:

- A Bind DN such as `uid=svc-directory,ou=services,...` is the application account used to access the directory.
- The UID of the employee being modified is a business identity.
- The principal logged into the API is the caller's identity.
- LDAP ACLs govern which entries/attributes the bind account may read/write.
- Application authorization governs whether the caller principal is allowed to request that action.

Never use a high-privilege bind account as a substitute for checking caller permissions. Conversely, do not expect LDAP ACLs to encode all application business rules.

Principles:

- Use LDAPS or StartTLS with certificate verification.
- Inject bind passwords through a secret manager or environment variables.
- Use least-privilege service accounts.
- Separate read-only and writer accounts if topology or policy requires it.
- Never log credentials, full entries, or unnecessary sensitive data.
- Restrict allowed OUs/bases and rename/delete permissions.
- Test ACLs using each bean's actual bind identity.

## 17. Multiple ContextSources: Configuration Selects, Repository Routes

An application can use multiple directory sources, such as an internal LDAP directory and a partner directory. Configuration can define two `ContextSource` beans and two explicitly qualified `LdapTemplate` beans.

~~~java
@Bean("internalLdapTemplate")
LdapTemplate internalLdapTemplate(
        @Qualifier("internalContextSource")
        LdapContextSource source) {
    return new LdapTemplate(source);
}

@Bean("partnerLdapTemplate")
LdapTemplate partnerLdapTemplate(
        @Qualifier("partnerContextSource")
        LdapContextSource source) {
    return new LdapTemplate(source);
}
~~~

Repositories must be wired to the right template for their package/aggregate. With Spring Data LDAP, you can configure separate repository scan groups via `@EnableLdapRepositories` and the corresponding `ldapTemplateRef`; avoid scanning the same repository twice or leaving bean selection ambiguous.

Services should call the repository matching their use case. Services should not inspect hostnames and pick an `LdapTemplate` by URL string. Directory routing policy belongs to adapters/configuration and must be tested.

## 18. Common Anti-Patterns

| Anti-pattern | Problem | Fix |
|---|---|---|
| Controller calls `LdapTemplate` directly | Mixes HTTP and persistence | Controller calls service |
| Service instantiates `LdapContextSource` | Duplicates config, hard to test | Declare beans in Configuration |
| Service concatenates DNs/filters | Escaping bugs and base drift | Use repositories/query builders |
| Repository decides business roles | Persistence holds high-level policy | Move policy to service/domain |
| Entity used as API response | Exposes LDAP structure and schema | Map to DTO/view |
| Repository sends emails or events | Persistence knows workflows | Orchestrate in service |
| Service makes scattered direct `modifyAttributes` calls | Low-level LDAP spread everywhere | Encapsulate in custom repository operation |
| Catching all exceptions and returning empty list | Masks ACL/network/schema errors | Classify exceptions properly |
| Using `save` to update a single attribute | Can overwrite unintended fields | Custom partial Modify operation |
| Taking URL/base from request input | Routing risk and out-of-scope access | Select source/base from configuration |
| Using `@Transactional` as a multi-entry transaction | Creates false sense of atomicity | Design partial success/compensation |
| Creating a new LdapTemplate per request | Hard-to-control lifecycle and config | Reuse Spring beans |

## 19. Testing Along Each Boundary

You do not need a single test type to prove every layer.

| Test type | Component | Goal |
|---|---|---|
| Service unit test | Mocked repositories/ports | Validation, orchestration, not-found, ambiguous results |
| Repository integration test | Repository + test directory | Mapping, finders, CRUD, custom Modify |
| Configuration/context test | Spring application context | Bean wiring, repository scan, qualifiers |
| LDAP contract test | Real directory server | Schema, ACLs, TLS, referrals, result codes |
| API test | Controller + service | HTTP contract, validation, and error mapping |

### Service unit test

Example testing a service when a person is not found:

~~~java
@ExtendWith(MockitoExtension.class)
class PersonDirectoryServiceTest {

    @Mock
    private PersonRepository repository;

    @InjectMocks
    private PersonDirectoryService service;

    @Test
    void throwsWhenUidDoesNotExist() {
        when(repository.findByUid("lan"))
                .thenReturn(List.of());

        assertThrows(
                PersonNotFoundException.class,
                () -> service.getPerson("lan"));
    }
}
~~~

This test does not require an LDAP server because its goal is to test the use case. It does not prove query filters or ODM mappings are correct.

### Repository integration test

Use a test directory to verify:

- `@Entry` and `@Attribute` map objectClasses and attributes accurately.
- Relative DNs combine with the base DN accurately.
- Finder methods return the right entries.
- Custom fragments modify only the requested attributes.
- Schema violations and duplicate DNs are handled as expected.
- Reader/writer ACLs enforce intended permissions.
- TLS connections work as configured.

### Configuration test

Start the Spring context to verify:

- `LdapContextSource` has the right URL and base.
- `LdapTemplate` receives the right source.
- Repository scanning targets the right package.
- Repositories use the intended template.
- No duplicate bean names/qualifiers cause ambiguity.

Never put real credentials into test logs or fixtures.

## 20. Deciding Where to Place Code

When unsure which layer a piece of code belongs to, consider its purpose:

| Question | Appropriate layer |
|---|---|
| What are the LDAP URL, base DN, and bind DN? | Configuration |
| How are truststore, pool, and timeouts configured? | Configuration |
| Which attribute does a Java field map to? | ODM entity |
| Which LDAP query finds a person by UID? | Repository |
| Which ModifyRequest updates only the mail attribute? | Repository/custom fragment |
| Is the user allowed to change their email? | Service/security policy |
| Is the new email valid by business rules? | Service/domain |
| Which other systems must be updated when email changes? | Service/orchestrator |
| How is partial success handled across two entry updates? | Service/workflow |
| Should HTTP return 404 or 409? | Controller/API exception adapter |

A helpful litmus test: **if you change the LDAP server or how entries are mapped, must this code change?** If yes, it usually belongs in configuration/persistence. **If you change a business rule without changing the LDAP schema, must this code change?** If yes, it usually belongs in service/domain.

## 21. Practice Exercises

**Scenario:** build an employee management API backed by LDAP. The API supports viewing a profile by UID, changing email, and adding an employee to a group. The directory has base DN `dc=example,dc=org`, OU `people`, and OU `groups`.

Implement against a test directory:

1. Create packages `config`, `person.persistence`, `person.application`, and `person.api`.
2. Write `LdapConfiguration` to create `LdapContextSource`, `LdapTemplate`, and enable repository scanning.
3. Define `PersonEntry` with `@Entry`, `@Id Name`, and fields `uid`, `cn`, `sn`, `mail`.
4. Create `PersonRepository` with a finder by UID.
5. Write `PersonDirectoryService` handling invalid UIDs, not found, and duplicate matches.
6. Create DTO `PersonView`; never return the LDAP entity directly from the API.
7. Write a custom repository operation to replace only `mail` using `LdapTemplate.modifyAttributes`.
8. Place email validation and authorization in the service/security policy.
9. Try placing the LDAP URL inside the service and then refactor it back to Configuration; compare unit testability.
10. Write service unit tests mocking the repository.
11. Write integration tests for finders, mapping, and custom Modify against a test LDAP server.
12. Test misconfiguring the base DN or bind credentials; verify errors surface at the right layer.
13. Simulate partial success when updating a person and group; design error reporting/recovery.
14. Explain why database `@Transactional` does not automatically roll back multiple LDAP operations.
15. Draw a dependency diagram indicating where DN builders, filter builders, secrets, and business rules belong.

**Completion criteria:** the learner can explain and implement the Configuration/Repository/Service boundaries; services contain no connection/filter/JNDI details; repositories contain no business workflows; configuration contains no policies; each layer is independently testable and the end-to-end flow runs against a test directory.

## 22. Summary and References

A Spring Data LDAP application stays maintainable when each layer has one clear responsibility:

- **Configuration** creates and wires `ContextSource`, `LdapTemplate`, repository scanning, TLS, pools, and secrets.
- **Repository** maps entities, runs queries, and encapsulates CRUD or custom LDAP operations.
- **Service** executes use cases, validation, authorization, orchestration, consistency, and result handling.
- **Controller** adapts HTTP requests/responses without performing LDAP persistence itself.

When an operation spans multiple steps, the service orchestrates them and handles partial success. Repositories perform well-scoped LDAP operations; Configuration ensures operations target the right endpoint, base, and credentials. Never assume database transactions cover multiple LDAP entries.

References:

- [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/): repositories, ODM, entity mapping, and repository configuration.
- [Spring LDAP Reference](https://docs.spring.io/spring-ldap/reference/): LdapContextSource, LdapTemplate, queries, Modify, and exception translation.
- [Spring Framework — Java-based Container Configuration](https://docs.spring.io/spring-framework/reference/core/beans/java.html): @Configuration, @Bean, and dependency injection.
- [Spring Data Commons — Repository Abstraction](https://docs.spring.io/spring-data/commons/reference/repositories/core-concepts.html): repository abstraction and composition.
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): authorization at the application/service boundary.
- [RFC 4511 — LDAP Protocol](https://www.rfc-editor.org/rfc/rfc4511): Search, Add, Modify, Delete, and ModifyDN.
- [RFC 4512 — LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512): DIT, entries, schemas, and attributes.
