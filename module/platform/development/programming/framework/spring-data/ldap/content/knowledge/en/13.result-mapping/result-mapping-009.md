# Controlling Exposure of Passwords and Sensitive Attributes

## 1. Why is LDAP result mapping a security boundary?

In **Spring Data LDAP**, an application queries a directory via repositories or `LdapTemplate` and maps LDAP entries into Java objects. These objects may travel across services, caches, logs, message queues, API responses, or analytics pipelines. If too many attributes are mapped, a seemingly harmless directory lookup can push confidential data into places without authorization to view it.

For example, a user entry may contain:

~~~ldif
dn: uid=alice,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: alice
cn: Alice Nguyen
sn: Nguyen
mail: alice@example.org
telephoneNumber: +84 28 1234 5678
employeeNumber: E-1042
userPassword: {SSHA}...
~~~

A directory screen may only need `uid`, `cn`, and `mail`. If the search requests all attributes, or the Java entity declares `userPassword`, sensitive data can be loaded into heap memory, accidentally serialized to JSON, written to logs, or cached.

This lesson focuses on **reading, mapping, and exposing strictly the required data**. Be sure to distinguish:

- **Bind credential:** the password the application uses to bind to LDAP, typically configured in `ContextSource` or a secret store. It is not an attribute the application searches to log users in.
- **`userPassword`:** an attribute that may hold a password verifier/hash in the LDAP entry. This remains sensitive authentication data, and directory-browsing apps should not read it.
- **Personal and authorization attributes:** email, phone numbers, employee IDs, groups, manager, certificates, photos, and custom attributes can be sensitive depending on use case.
- **DNs and filters:** may contain usernames, departments, or personal data; they also need protection in logs and traces.

After this lesson, you will be able to:

1. Design search projections with an attribute allow-list.
2. Distinguish bind passwords from the `userPassword` attribute.
3. Map LDAP entries safely into ODM entities and DTOs.
4. Combine least-privilege LDAP permissions with application-layer controls.
5. Prevent leaks through logs, exceptions, API responses, caches, and exports.
6. Write tests proving sensitive attributes do not cross unauthorized boundaries.

> **Principle:** Never fetch a sensitive attribute simply because it exists in the directory. Request only attributes permitted by business logic, map into minimal data types, and verify authorization before returning results.

## 2. Classifying data in LDAP

Not every attribute carries the same sensitivity level. Before writing a mapper, inventory the data and its intended use.

| Data category | Examples | Exposure risk |
| --- | --- | --- |
| Account identifiers | `uid`, DN, `entryUUID`, `objectGUID` | Cross-system identity correlation, account enumeration |
| Display details | `cn`, `displayName`, `sn` | PII, potentially abused for identification |
| Contact info | `mail`, `telephoneNumber`, `mobile` | Spam, phishing, privacy violation |
| Organizational info | `employeeNumber`, `departmentNumber`, `manager`, `title` | Exposing org chart and HR details |
| Authorization | `memberOf`, `member`, role/custom group attributes | Exposing privileges, admin groups, and access relationships |
| Authentication | `userPassword`, password verifiers, credential metadata | Offline cracking, account takeover |
| Application secrets | API keys, tokens, custom secret attributes | Unauthorized access to other services |
| Binary data | `jpegPhoto`, certificates, key material | Exposing photos, certificate identities, or keys |
| Operational metadata | `createTimestamp`, `modifyTimestamp`, `entryUUID` | Exposing internal history or audit trails if broadly published |

Sensitivity depends on organizational policy, schema, and context. For instance, `mail` might be visible in an internal staff directory yet prohibited on an internet-facing API; `memberOf` might be needed by an authorization service yet inappropriate for a profile screen.

### 2.1. `userPassword` is not the bind password

These two concepts are often confused:

- When an application connects to LDAP, it sends a bind DN and credential to the directory server via the bind mechanism. Spring LDAP obtains credentials from `ContextSource` configuration or a dedicated authentication source.
- The `userPassword` attribute belongs to an LDAP entry and may hold a directory-managed password verifier/hash. It is not a value an application should read to verify a user's password.

User login should use **LDAP bind/authentication flows** or the appropriate Spring Security authentication provider. Never search `userPassword`, never compare a user-entered password against a hash fetched from the directory, and never log its value.

Some directories block `userPassword` reads for regular bind identities; some admin setups might allow reading it. Server denial does not make the attribute less sensitive. Configure ACLs so application accounts lack read permission for password verifiers unless genuinely required.

### 2.2. TLS protects transit, not everywhere data goes afterward

LDAPS or StartTLS protects data in transit between client and directory when certificates, hostnames, and trust chains are properly verified. TLS does not stop an application from:

- Fetching too many attributes.
- Serializing sensitive data into responses.
- Logging passwords or hashes.
- Putting data into inappropriate caches or queues.
- Granting a service account broader privileges than needed.

Security requires defense in depth: **LDAP ACLs, search projections, safe mapping, service/API checks, and log/cache governance**.

## 3. Request only permitted attributes

### 3.1. Why not search all attributes?

In JNDI `SearchControls`, the returning attributes list determines which attributes come back in search results. If left unspecified, the provider may request all user attributes by default. Wildcards like `*` (all user attributes) or `+` (operational attributes) widen the received payload.

Avoid these settings for routine directory screens:

~~~java
controls.setReturningAttributes(null); // May request all user attributes.
controls.setReturningAttributes(new String[] {"*"}); // All user attributes.
controls.setReturningAttributes(new String[] {"*", "+"}); // Both user and operational attributes.
~~~

Instead, use an explicit **allow-list** matching your requirements:

~~~java
SearchControls controls = new SearchControls();
controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
controls.setReturningAttributes(
    new String[] {"uid", "cn", "mail"}
);
controls.setReturningObjFlag(false);
~~~

The list above requests only `uid`, `cn`, and `mail`. Never include `userPassword`, tokens, or custom secret attributes in the projection.

If an operational attribute like `entryUUID` is needed for internal sync, request it explicitly and keep it inside internal flows. Never automatically forward all operational attributes into API responses.

### 3.2. Projections reduce data; ACLs remain mandatory

A client-side allow-list reduces downloaded data and prevents mappers from accidentally reading unintended attributes. Still, it does not replace server-side access control:

- If the client has permission to read `userPassword`, another code path might accidentally request it.
- If a new endpoint adds an attribute to its projection, overly broad ACLs will allow reading it immediately.
- If credentials leak, an attacker can query directly from another client.

Therefore, the application bind identity should have read permission only on the required attributes and branches. For secrets like `userPassword`, deny read access to directory-browsing accounts and grant password-change permissions only through a dedicated workflow if needed.

### 3.3. Pick attribute names from trusted configuration

Assertion values in LDAP filters must be escaped, and attribute names must be tightly controlled too. Never accept arbitrary attribute names from a request and pass them into `SearchControls` or filters:

~~~java
// Unsafe: caller chooses which attribute to read.
String attributeName = request.getParameter("attribute");
controls.setReturningAttributes(new String[] {attributeName});
~~~

Instead, define projections per use case:

~~~java
enum PersonProjection {
    DIRECTORY_CARD,
    INTERNAL_SYNC,
    AUTHORIZATION_CHECK
}
~~~

Each projection maps to a reviewed allow-list in code. API callers choose an authorized use case rather than arbitrarily requesting `userPassword`, `memberOf`, or custom attributes.

## 4. Safe mapping with AttributesMapper and ContextMapper

### 4.1. Build DTOs containing only data meant to be exposed

For example, a directory view needing name, UID, and email:

~~~java
public record PersonCard(
    String uid,
    String displayName,
    String email
) {}
~~~

This DTO omits DN, password, group memberships, employee number, and raw LDAP attributes. If another use case needs an internal stable ID, create a separate internal model instead of expanding the public DTO for every consumer.

### 4.2. Search with projection and ContextMapper

~~~java
import java.util.List;

import javax.naming.directory.SearchControls;

import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.filter.AndFilter;
import org.springframework.ldap.filter.EqualsFilter;

public List<PersonCard> findDirectoryCards(
        LdapTemplate ldapTemplate,
        String departmentNumber) {

    AndFilter filter = new AndFilter();
    filter.and(new EqualsFilter("objectClass", "inetOrgPerson"));
    filter.and(new EqualsFilter("departmentNumber", departmentNumber));

    SearchControls controls = new SearchControls();
    controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
    controls.setReturningAttributes(
        new String[] {"uid", "cn", "mail"}
    );
    controls.setReturningObjFlag(false);

    return ldapTemplate.search(
        "ou=people",
        filter.encode(),
        controls,
        (ContextMapper<PersonCard>) context -> {
            DirContextOperations entry =
                (DirContextOperations) context;

            return new PersonCard(
                entry.getStringAttribute("uid"),
                entry.getStringAttribute("cn"),
                entry.getStringAttribute("mail")
            );
        }
    );
}
~~~

This example illustrates a directory query:

- The filter is constructed with `AndFilter` and `EqualsFilter`; the department value is encoded per LDAP filter syntax.
- The search requests only `uid`, `cn`, and `mail`.
- The mapper reads only the three allow-listed attributes.
- The DTO carries no `Attributes`, `DirContextOperations`, or password verifiers.

For large result sets, overloads returning `List<PersonCard>` still accumulate all DTOs on the heap. In those cases, use callbacks and bounded batches as covered in the result-iteration lesson while keeping the allow-list rule intact.

### 4.3. AttributesMapper also needs an allow-list

When only attributes are needed without DN/context:

~~~java
import org.springframework.ldap.core.AttributesMapper;

List<PersonCard> cards = ldapTemplate.search(
    "ou=people",
    filter.encode(),
    controls,
    (AttributesMapper<PersonCard>) attributes ->
        new PersonCard(
            stringValue(attributes, "uid"),
            stringValue(attributes, "cn"),
            stringValue(attributes, "mail")
        )
);
~~~

Helper:

~~~java
import javax.naming.NamingException;
import javax.naming.directory.Attributes;

private static String stringValue(
        Attributes attributes,
        String name) throws NamingException {

    var attribute = attributes.get(name);
    return attribute == null
        ? null
        : String.valueOf(attribute.get());
}
~~~

Never write a generic mapper copying every returned attribute into a `Map<String, Object>` and returning it to a controller. Any new attribute added to the schema would automatically leak into responses without security review.

### 4.4. Never return raw JNDI/Spring LDAP objects

Avoid returning these types directly:

- `Attributes`
- `SearchResult`
- `DirContextOperations`
- `DirContextAdapter`
- `LdapEntryIdentification` if the API does not need internal identifiers
- ODM entities containing internal fields inappropriate for the caller

These objects mirror directory data and structure. They may carry extra attributes or metadata the API should never expose. Map to a purpose-built DTO before crossing service/controller boundaries.

## 5. ODM entities and Spring Data LDAP repositories

### 5.1. Entities map only business-permitted attributes

Example entity for a directory read flow:

~~~java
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
public class PersonEntry {

    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "mail")
    private String email;

    public PersonEntry() {}

    public Name getDn() { return dn; }
    public String getUid() { return uid; }
    public String getCommonName() { return commonName; }
    public String getEmail() { return email; }
}
~~~

This entity does not declare `userPassword`, tokens, or custom secret attributes. Omitting those fields reduces the chance that sensitive values are mapped into the object under normal ODM configuration.

Still, this does not replace ACLs or search projections. If an entity is shared across multiple use cases, review which fields each flow genuinely requires and avoid one overly broad entity for every API.

### 5.2. Repositories are not API boundaries

Example:

~~~java
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository
        extends LdapRepository<PersonEntry> {
}
~~~

The service invokes the repository, then maps the entity to a response DTO:

~~~java
public PersonCard toCard(PersonEntry person) {
    return new PersonCard(
        person.getUid(),
        person.getCommonName(),
        person.getEmail()
    );
}
~~~

Never return an ODM entity directly from a REST controller just because it serializes to JSON. Entities serve persistence/mapping; response DTOs define the API contract. The two types have different purposes and lifecycles.

### 5.3. Be cautious when extending entities

A schema change might introduce attributes such as `mobile`, `manager`, or `memberOf`. Never add those fields to the directory entity automatically just because they are available.

Before adding an `@Attribute`, confirm:

1. Which use case needs the attribute?
2. Who is authorized to read it?
3. Does the attribute contain PII, authorization data, or secrets?
4. Is it exposed in an API or used strictly internally?
5. Will it be cached, logged, or exported?
6. Are ACL and response serialization tests needed?

Never add `@Attribute(name = "userPassword")` to a shared entity. If the system supports password changes, implement a dedicated command with appropriate Modify privileges; never read password verifiers for business workflows.

## 6. Use LDAP bind for authentication, never search passwords

### 6.1. Authentication flow

User passwords are verified via LDAP bind or an authentication mechanism designed for the directory:

~~~mermaid
sequenceDiagram
    participant U as User
    participant A as Application / Authentication
    participant L as LDAP server
    U->>A: Username + password over TLS
    A->>L: Bind with user identity
    L-->>A: Bind success / invalid credentials
    A-->>U: Authentication result
~~~

The application never needs to read `userPassword`. The directory server verifies credentials against its own password policy and storage scheme.

Some flows bind as a service account to look up the user's DN first, then bind using that DN and the supplied password. Regardless of pattern:

- Never log user passwords.
- Never store passwords in sessions, caches, or job progress records.
- Never place passwords into LDAP filters.
- Never return password verifiers in responses.
- Never bind with an admin account on a user's behalf and assume the user's credentials are valid.

### 6.2. Service account bind credentials

Example Spring Boot configuration:

~~~yaml
spring:
  ldap:
    urls: "${LDAP_URL:ldaps://ldap.example.org:636}"
    base: "${LDAP_BASE_DN:dc=example,dc=org}"
    username: "${LDAP_BIND_DN}"
    password: "${LDAP_BIND_PASSWORD}"
~~~

Sensitive values are injected from a secret manager or secure deployment configuration. Never commit real passwords to Git, dump all configuration properties when debugging, or embed credentials in exception messages.

When multiple privilege levels are needed, separate bind identities for:

- Directory search.
- Internal synchronization.
- Password changes or administrative attributes.

Each identity receives only necessary permissions. Never use a single read-all/write-all admin account across the entire application.

### 6.3. Password changes belong in a dedicated command

If the application provides a password change feature, isolate it as a separate write operation:

- Authenticate the requester and verify authorization to change the password.
- Send updates over LDAPS/StartTLS with verified certificates.
- Use operations/APIs compatible with the directory's password policy.
- Never read back `userPassword` to verify the change.
- Never log old/new values, password verifiers, or Modify payloads.
- Return only a normalized success/failure outcome.

How the server stores passwords (hash scheme, salt, policy, history, expiration) depends on the directory. Never compute a hash yourself and write it to `userPassword` without verifying the server's format and password policy.

## 7. ACLs and least privilege on the LDAP server

### 7.1. Permissions by use case

Example design-level permission matrix:

| Bind identity | Read directory | Read group membership | Read `userPassword` | Change password |
| --- | --- | --- | --- | --- |
| `app-directory-reader` | Permitted attributes only | No, or scoped as needed | **Deny** | **Deny** |
| `app-sync-reader` | Required sync attributes | Per sync contract | **Deny** | **Deny** |
| `app-password-writer` | Minimal per flow | No | **Deny read** | Modify only per policy |
| Directory administrator | Per admin task | Per admin task | Only when genuinely required and audited | Per admin workflow |

Account names are illustrative. Real ACL syntax varies across OpenLDAP, Active Directory, and other vendors. Always test using the application's actual bind identity rather than testing solely as an admin.

### 7.2. Separate read and write privileges

A service that only displays a directory needs no Modify rights. A sync service may need to read `entryUUID` or business attributes without ever reading password verifiers.

If password updates use a dedicated account, define exact Modify permissions and identity verification rules. Never grant read permission on `userPassword` merely because an account can update passwords.

### 7.3. Testing ACLs against the server

Integration tests should verify:

- The directory bind identity can read `uid`, `cn`, and `mail`.
- That same identity cannot read `userPassword`.
- Read-only identities cannot Modify or Delete entries.
- Write identities have rights strictly on the target subtree and attributes.
- A new endpoint adding a sensitive attribute to a projection is still blocked by server ACLs.

Depending on the server, reading a forbidden attribute may omit the attribute, return an authorization error, or return search results without that attribute. Tests must assert the target vendor's expected behavior rather than inferring from a different server.

## 8. Protecting data in API responses

### 8.1. Response DTOs as public allow-lists

Example:

~~~java
public record PersonResponse(
    String username,
    String name,
    String email
) {}
~~~

Controller returns only the response type:

~~~java
@GetMapping("/people/{uid}")
public PersonResponse getPerson(@PathVariable String uid) {
    PersonEntry entry = personService.findRequired(uid);

    return new PersonResponse(
        entry.getUid(),
        entry.getCommonName(),
        entry.getEmail()
    );
}
~~~

In real applications, enforce authorization in the service/controller to verify whether the caller is permitted to view `email`. Having a field in a DTO does not mean every caller is authorized to see its value.

### 8.2. Do not rely solely on serializer annotations

Annotations like `@JsonIgnore`, `@JsonView`, or `@JsonProperty(access = WRITE_ONLY)` help control serialization, yet should never be your only defense:

- Other code can still read the field.
- Another serializer or message converter may ignore those annotations.
- `toString()` logging can still print the value.
- Event/cache mapping might inspect the raw object.

A safer design is **never putting secrets into the response model in the first place**. Use dedicated DTOs at each boundary and test JSON serialization.

### 8.3. Attribute-level authorization

Not all callers share the same visibility across fields. Example:

| Caller | UID | Name | Email | Phone | Group membership |
| --- | --- | --- | --- | --- | --- |
| Employee in same org | Yes | Yes | Per policy | Per policy | Not by default |
| HR service | Yes | Yes | Per role | Per role | Not by default |
| Authorization service | Stable ID | Not needed | Not needed | Not needed | Only groups under check |
| Public API | By design | By design | Typically restricted | Typically restricted | No |

Create tailored response models or enforce field-level authorization in the mapper. Never return a broad object and expect the frontend to hide sensitive fields.

## 9. Logs, traces, and exceptions must not become leak channels

### 9.1. Data you must not log

Never log:

- Bind passwords, user passwords, or `userPassword`.
- Full `Attributes`, `SearchResult`, or `DirContextOperations` objects.
- Raw LDAP entries or ODM objects with sensitive fields.
- Full LDAP filters if they contain emails, usernames, employee IDs, or personal data.
- Full DNs if they reveal personal identifiers and are not needed for diagnostics.
- Request/response bodies carrying profile details.
- Unchecked exception messages that might contain filters, DNs, credentials, or attribute values.

Dangerous examples:

~~~java
log.debug("LDAP attributes: {}", attributes);
log.debug("LDAP entry: {}", contextOperations);
log.warn("LDAP query failed, filter={}", filter, exception);
~~~

Those objects may print far more values than anticipated. Stack traces can also embed messages from the provider or server.

### 9.2. Log sanitized operational metadata

Safe to log:

~~~java
log.info(
    "LDAP lookup completed: operationId={}, resultCount={}, durationMs={}",
    operationId,
    resultCount,
    durationMs
);
~~~

On errors, prefer normalized error codes and correlation IDs:

~~~java
log.warn(
    "LDAP lookup failed: operationId={}, errorCategory={}, exceptionType={}",
    operationId,
    safeErrorCategory,
    exception.getClass().getSimpleName()
);
~~~

Never write raw exception messages to logs unless verified free of sensitive data. When stack traces are required for investigation, apply redaction filters and strict log access controls. Never use DNs or emails as metric labels due to high cardinality and PII exposure.

### 9.3. Exception responses must not mirror LDAP internals

APIs should return generic errors, for instance:

~~~json
{
  "code": "DIRECTORY_LOOKUP_FAILED",
  "message": "Unable to complete the lookup request.",
  "correlationId": "op-7f42"
}
~~~

Never return raw `NamingException`s, LDAP diagnostic messages, bind DNs, internal server hostnames, filters, or attributes to callers. Keep detailed technical diagnostics inside controlled operational channels.

## 10. Caches, message queues, and exports

### 10.1. Cache only data required for the use case

Never cache passwords, password verifiers, bind credentials, or authentication tokens. For PII and group memberships:

- Define cache purpose and TTL.
- Restrict cache read access.
- Encrypt at rest when policy requires.
- Invalidate when entries or memberships change.
- Avoid caching full LDAP entities when callers only need a small DTO.
- Avoid sensitive DNs or usernames in cache keys when unnecessary.

Caching is never an excuse to retain data beyond its intended purpose.

### 10.2. Messages and events carry only necessary fields

When publishing events:

~~~java
public record PersonChangedEvent(
    String stableId,
    String username,
    String displayName,
    String changeType
) {}
~~~

Never serialize an entire ODM entity onto a queue. Consumers may have lower privileges than producers, and message broker retention can be long. If a consumer needs extra data, design an explicit event contract or have the consumer query the source under its own permissions.

### 10.3. Exports and reports

CSV/Excel/JSON exports need a dedicated projection approved for the recipient and purpose. Never use `attributes=*` and dump whole entries to a file. Exports require:

- Only approved columns.
- Appropriate access controls and retention.
- Auditing of creator and downloader.
- Encryption or secure delivery channels when containing PII.
- Cleanup of temporary files per policy.
- Content inspection before external delivery.

## 11. Safe filters and protecting search inputs

### 11.1. Escaping filter values

Filter values may contain personal data. Besides keeping them out of logs, prevent LDAP filter injection:

~~~java
import org.springframework.ldap.filter.EqualsFilter;

EqualsFilter filter =
    new EqualsFilter("uid", requestedUid);

String encoded = filter.encode();
~~~

Never concatenate strings:

~~~java
// Unsafe.
String filter = "(uid=" + requestedUid + ")";
~~~

Special characters in LDAP filters must be escaped per RFC 4515. DNs follow separate escaping rules under RFC 4514; never reuse one escaping function for both.

### 11.2. Allow-list attribute names and filter structure

Never let callers control:

- Arbitrary attribute names.
- Arbitrary base DNs or naming contexts.
- Unbounded search scopes.
- Privileged filter clauses.
- Projections containing passwords or tokens.

Build filters per use case and validate inputs in the service layer. Even a properly encoded filter can be overly broad or leak data if permissions and query scope are not enforced.

## 12. Testing to prove zero leakage

### 12.1. Test that projections do not request passwords

In integration tests against a test LDAP server, verify searches request only public attributes:

~~~java
SearchControls controls = new SearchControls();
controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
controls.setReturningAttributes(
    new String[] {"uid", "cn", "mail"}
);
controls.setReturningObjFlag(false);
~~~

Map the results and assert the object holds only expected fields. Do not rely on the server hiding `userPassword` for you; the projection must be right even if a test server grants broad permissions.

### 12.2. Test that responses contain no secrets

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;

import static org.assertj.core.api.Assertions.assertThat;

@Test
void publicResponseDoesNotExposeCredentialAttributes() throws Exception {
    PersonResponse response =
        new PersonResponse("alice", "Alice Nguyen", "alice@example.org");

    String json = new ObjectMapper().writeValueAsString(response);

    assertThat(json).doesNotContain(
        "userPassword",
        "password",
        "secret",
        "{SSHA}"
    );
}
~~~

This test verifies the DTO's JSON contract. In real tests, avoid placing real passwords in fixtures; use synthetic markers to confirm secrets never appear in responses.

### 12.3. Test ACLs with the application's bind identity

Use the actual service account in your test environment:

1. Searching `uid`, `cn`, and `mail` succeeds.
2. Searching `userPassword` is denied or omitted per ACL.
3. Modify/Delete fails for read-only identities.
4. Password-writer identities can modify only per policy.
5. Newly added sensitive attributes in a projection remain blocked unless ACLs grant access.

Exact behavior varies by server. Run tests against the target vendor, schema, and ACLs rather than extrapolating from a different embedded server.

### 12.4. Test log and exception redaction

Use a test appender to capture logs across scenarios:

- Bind failure.
- Search returning no entries.
- ACL denying an attribute.
- Directory timeout.
- Mapper throwing an exception.
- Downstream serialization failure.

Assert that logs contain no password markers, raw filter values, sensitive full DNs, or attribute values. Inspect both log messages and throwable stack traces. This catches debug changes that accidentally print JNDI objects.

## 13. Pre-production security checklist

**LDAP search and mapping**

- [ ] Every search has an explicit attribute allow-list projection.
- [ ] No `*`, `+`, or default returning attributes used in routine workflows.
- [ ] Never request `userPassword`, tokens, or custom secret attributes.
- [ ] Mappers read only allow-listed attributes.
- [ ] Never return raw `Attributes`, `SearchResult`, or `DirContextOperations`.
- [ ] Shared ODM entities declare no credential fields.

**Permissions and transport**

- [ ] Bind identities follow least privilege.
- [ ] ACLs deny reading password verifiers for accounts that do not need them.
- [ ] Modify permissions are separated from Search permissions where appropriate.
- [ ] LDAPS/StartTLS verifies CA and hostname.
- [ ] Bind credentials come from a secret store, never committed or logged.

**API and observability**

- [ ] Controllers return dedicated DTOs with field-level authorization.
- [ ] Logs exclude passwords, raw attributes, filters, and sensitive DNs.
- [ ] Exception responses omit diagnostic messages.
- [ ] Caches, events, and exports contain strictly needed data.
- [ ] Metrics never use PII as labels.
- [ ] Tests cover responses, ACLs, and log redaction.

## 14. Common mistakes

| Mistake | Consequence | Proper approach |
| --- | --- | --- |
| Searching all attributes | Sensitive data enters heap memory | Allow-list projection |
| Adding `userPassword` to ODM entity | Password verifier can traverse layers | Never read or map credentials |
| Comparing bind password with `userPassword` | Broken auth model, hash exposure risk | LDAP bind/authentication flow |
| Assuming TLS alone protects data | Secrets still leak in logs/responses/caches | Protect the full data lifecycle |
| Returning ODM entities directly from REST | Internal fields leak as entities grow | Separate response DTOs |
| Serializing `Attributes` or `SearchResult` | Unexpected attributes exposed | Map allow-list to DTO |
| One admin service account for all flows | Huge blast radius if credentials leak | Least privilege and separate accounts |
| Relying solely on `@JsonIgnore` | Logs/events can still expose fields | Omit secrets from DTOs entirely |
| Logging filters, DNs, and exception messages | Leaks PII, directory tree, or auth data | Log sanitized metadata |
| Caching entire entries | Retains PII/secrets beyond need | Cache projections with TTL and ACLs |
| Letting callers pick attribute names | Callers can request sensitive fields | Use-case-based allow-list projections |
| Building filters via string concatenation | LDAP filter injection | Filter builder/encoder |
| Granting `userPassword` read to password writer | Password verifier can leak | Separate Modify rights, deny read if unneeded |
| Treating embedded LDAP as proof of production ACLs | Vendors differ in behavior | Test against target directory and ACLs |

## 15. Self-check questions

1. How does the bind password differ from the `userPassword` attribute?
2. Why should an application not search `userPassword` to authenticate users?
3. Which risks does `SearchControls.setReturningAttributes` mitigate?
4. What is the difference between a projection allow-list and an LDAP ACL?
5. When should you request an operational attribute like `entryUUID`?
6. Why avoid `*` or `+` in routine directory searches?
7. Does `returningObjFlag=false` replace ACLs?
8. Why should `Attributes`, `SearchResult`, or `DirContextOperations` never be returned by an API?
9. Which fields belong in an ODM entity?
10. Why should response DTOs be separated from repository entities?
11. Is `@JsonIgnore` enough to protect secrets across all channels?
12. Should a directory-reading service account have Modify permissions?
13. Does a password-writer account need read access to password verifiers?
14. What does TLS protect, and what does it not protect?
15. Why avoid logging raw LDAP filters or DNs?
16. Which rules govern escaping filter values vs. DNs?
17. How do you test that an API response contains no secrets?
18. Why must ACL tests run with the application's actual bind identity?
19. What risks arise from caching full LDAP entries?
20. When a schema adds a new sensitive attribute, how should your mapping review process adapt?

## 16. Summary

Preventing leaks in Spring Data LDAP begins with **data minimization at search time**: request only needed attributes, avoid wildcards, and never fetch password verifiers for directory workflows. `userPassword` is distinct from `ContextSource` bind credentials; user authentication must flow through LDAP bind/authentication rather than reading and comparing hashes.

After search, mappers should build allow-listed DTOs, ODM entities should include only necessary fields, and APIs should never return raw JNDI objects or persistence entities. LDAP ACLs must restrict read/write privileges per bind identity; TLS secures transit yet does not prevent leaks through logs, caches, events, or responses. Filters, DNs, exceptions, and audits must be sanitized per data policy.

**Security does not end at the search query.** It spans the entire pipeline from directory to heap, service, API, cache, queue, log, and file export. When every boundary enforces proper projections, privileges, DTOs, and tests, the application delivers strictly the required data to authorized recipients.

### References

- [Spring LDAP Reference — Basic Usage and LdapTemplate](https://docs.spring.io/spring-ldap/reference/basic-usage.html).
- [Spring LDAP Reference — Object-Directory Mapping](https://docs.spring.io/spring-ldap/reference/odm.html).
- [Spring LDAP API — LdapTemplate](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html).
- [RFC 4511 — LDAPv3 Protocol: Search and Bind Operations](https://www.rfc-editor.org/rfc/rfc4511).
- [RFC 4515 — LDAP String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515).
- [RFC 4519 — LDAP Schema for User Applications (`userPassword`)](https://www.rfc-editor.org/rfc/rfc4519).
- [OWASP Cheat Sheet Series — Secrets Management](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html).
- [OWASP Cheat Sheet Series — Logging](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html).
