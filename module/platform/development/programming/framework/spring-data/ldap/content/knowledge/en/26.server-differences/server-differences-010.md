# Building an Adapter Layer Instead of Forcing All Servers to Behave Identically

**Spring Data LDAP** provides the repository model and Object-Directory Mapping (ODM) to work with LDAP entries as Java objects. In practice, however, LDAP servers vary in schema, search limits, paging, controls, referrals, authentication, membership representation, and vendor-specific extensions.

An application connecting to OpenLDAP, Microsoft Active Directory, 389 Directory Server, or another vendor's directory service must not assume every server supports the same features or returns identical results. The sustainable approach is building an **adapter layer**: business logic calls a stable contract, and the adapter chooses an access strategy matching the verified capabilities and tested profile of each directory.

The goal is not to hide every difference. The goal is to isolate differences in a place that is configurable, testable, observable, and replaceable, while keeping business rules independent of LDAP vendor details.

After this lesson, you will be able to:

- Distinguish behavior standardized by LDAP RFCs from directory-server-specific behavior.
- Discover the root DSE, naming contexts, schemas, and supported controls/extensions.
- Design ports and adapters for Spring Data LDAP.
- Use profiles and capabilities to choose paging, membership, referral, and vendor-specific strategies.
- Handle search limits, multi-valued attributes, and incomplete results.
- Separate environment configurations without scattering vendor-name conditionals across business services.
- Build contract tests and integration tests for each server family.

## 1. Why Can You Not Assume All LDAP Servers Are Alike?

LDAP standardizes the wire protocol, entry model, DNs, filters, operations, and extensibility mechanisms. The standard does not require every product to implement all optional extensions, identical schemas, identical limit policies, or identical application data models.

For example:

- One server may support the paged results control; another may not.
- One server may cap returned entries per search; another also caps how many values of a multi-valued attribute are returned.
- Active Directory uses range retrieval for multi-valued attributes like `member`; clients may receive only a slice of values per response.
- OpenLDAP allows configuring soft limits, hard limits, unchecked limits, and separate limits for paged searches.
- Two directories may both support `groupOfNames`, yet actual membership data may live in `member`, `uniqueMember`, `memberOf`, or a custom structure.
- Referrals may be followed automatically in one environment yet ignored or returned as partial-result errors in another.
- TLS, SASL, bind DNs, password policies, operational attributes, and custom schemas can also differ.

### 1.1. Three Layers of Differences

| Layer | Examples | How to Handle |
| --- | --- | --- |
| Protocol/capability differences | Paging, assertion, DirSync, extended operations | Discover capabilities, check OIDs, and select a strategy |
| Data model differences | Base DN, objectClass, attribute names, syntaxes, membership | Schema profiles and dedicated mappers |
| Operational/policy differences | Size/time limits, idle timeouts, referrals, TLS, permissions | Per-environment configuration and operational testing |

Some differences are administrator-configured limits rather than fixed vendor traits. For instance, `MaxPageSize` in Active Directory is configurable; never treat a default value as an immutable contract.

### 1.2. Distinguishing Standards from Extensions

| Mechanism | Origin | Notes |
| --- | --- | --- |
| LDAP Search, Add, Modify, Delete, ModifyDN | RFC 4511 | Core protocol operations |
| DN, objectClass, schema, root DSE | RFC 4512 | Information model and server discovery |
| LDAP filters | RFC 4515 | Filter syntax |
| Paged Results Control | RFC 2696 | Standard control for paginated searches |
| Assertion Control | RFC 4528 | Standard control attaching preconditions to operations |
| Modify-Increment | RFC 4525 | Optional standard extension |
| DirSync, range retrieval, custom matching rules | Microsoft AD DS / AD LDS | Active Directory-specific extensions |
| Overlays, limits, syncrepl | OpenLDAP | OpenLDAP-specific features and configuration |

Never call a vendor extension "standard LDAP." Conversely, do not reinvent a standardized capability simply because one server implements it differently.

## 2. Design Principles for the Adapter Layer

A well-designed adapter layer has these properties:

1. **Business logic depends on an internal interface**, not directly on `LdapTemplate`, JNDI controls, or vendor OIDs.
2. **Adapters translate** between the domain model and LDAP DNs, filters, attributes, and operations.
3. **Profiles declare known differences** such as base DN, schema mapping, paging strategy, and referral policy.
4. **Capability discovery verifies server support** instead of guessing from product names.
5. **Never assume a feature is available merely because a connection succeeded.**
6. **Never hide partial-result errors** by returning a list that looks complete.
7. **Non-normalizable differences are modeled explicitly** in internal APIs—for instance via cursors, partial results, or unsupported-operation errors.

### 2.1. Proposed Architecture

```text
                    Application services
                            |
                            v
                     DirectoryPort
                  (business contract)
                            |
                            v
                    Adapter selector
                            |
             +--------------+--------------+
             |              |              |
             v              v              v
       OpenLDAP adapter  AD adapter   Generic adapter
             |              |              |
             +--------------+--------------+
                            |
                   Spring LDAP / JNDI
                            |
                            v
                    LDAP directory
```

Profiles and capabilities work together inside the adapter:

```text
Server endpoint
      |
      v
Root DSE / schema probe
      |
      v
Discovered capabilities
      |
      +------ Explicit deployment profile
      |
      v
Validated DirectoryProfile
      |
      v
Adapter strategy selection
```

### 2.2. Business Interfaces Should Speak the Domain Language

Never expose `Attributes`, `DirContext`, `Control`, OIDs, or LDAP filters to business services:

```java
public interface DirectoryPort {

    Optional<Person> findPersonByUid(String uid);

    SearchPage<Person> searchPeople(PersonCriteria criteria,
                                    DirectoryCursor cursor);

    void replacePrimaryEmail(PersonId personId, EmailAddress email);

    Set<PersonId> findDirectGroupMembers(GroupId groupId);
}
```

The interface describes the actions the application needs. The adapter handles:

- Selecting the base DN.
- Selecting schema-appropriate attribute names.
- Building safe filters.
- Choosing search scopes and limits.
- Attaching controls when supported by the server.
- Translating LDAP result codes into domain errors.
- Mapping entries to domain objects.

Never leak `LdapQuery`, `Name`, `Attributes`, or `NamingException` outside the adapter without a clear reason.

### 2.3. Result Types Must Represent Paging and Partial Results

Not every server returns results through the same mechanism. Use an internal result wrapper:

```java
public final class SearchPage<T> {

    private final List<T> items;
    private final DirectoryCursor nextCursor;
    private final boolean complete;
    private final String diagnosticCode;

    public SearchPage(List<T> items,
                      DirectoryCursor nextCursor,
                      boolean complete,
                      String diagnosticCode) {
        this.items = List.copyOf(items);
        this.nextCursor = nextCursor;
        this.complete = complete;
        this.diagnosticCode = diagnosticCode;
    }

    public List<T> getItems() {
        return items;
    }

    public Optional<DirectoryCursor> getNextCursor() {
        return Optional.ofNullable(nextCursor);
    }

    public boolean isComplete() {
        return complete;
    }

    public Optional<String> getDiagnosticCode() {
        return Optional.ofNullable(diagnosticCode);
    }
}
```

If a referral went unhandled or the server hit a size limit, the adapter must never set `complete=true`. The application must know whether the result is complete or partial.

Cursors should remain opaque tokens to services. Never let controllers or HTTP clients parse LDAP cookies. Cookies may be tied to a server connection, search context, or session.

## 3. Discovering the Server Before Selecting an Adapter

Never identify a server by checking whether a hostname contains `ad`, `ldap`, or `openldap`. Hostnames do not prove which server software runs behind them; proxies and load balancers can also sit in front of heterogeneous backends.

LDAP provides the **root DSE** so clients can discover server metadata. RFC 4512 defines key attributes:

| Root DSE Attribute | Meaning |
| --- | --- |
| `namingContexts` | Naming contexts mastered or shadowed by the server |
| `supportedLDAPVersion` | Supported LDAP versions |
| `supportedControl` | Request control OIDs recognized by the server |
| `supportedExtension` | Extended operation OIDs recognized by the server |
| `supportedFeatures` | Optional feature OIDs advertised by the server |
| `supportedSASLMechanisms` | Recognized/supported SASL mechanisms |
| `subschemaSubentry` | DN of the subschema entry associated with the root DSE, if any |
| `altServer` | Alternative server URIs if published |

Returned values may depend on session state and bind identity. Root DSE operational attributes must be requested explicitly; they do not appear automatically in every search. RFC 4512 also warns against assuming the subschema pointed to by root DSE governs every entry on the server.

### 3.1. Reading Root DSE via JNDI

To read root DSE, the context must have an empty base DN. If `ContextSource` is configured with base `dc=example,dc=org`, an empty relative DN points to that business base rather than root DSE.

Therefore, use a dedicated `ContextSource` with an empty base for capability probes:

```java
@Bean
LdapContextSource rootDseContextSource(DirectoryProperties properties) {
    LdapContextSource source = new LdapContextSource();
    source.setUrl(properties.url());
    source.setBase("");
    source.setUserDn(properties.bindDn());
    source.setPassword(properties.password());
    source.setPooled(false);
    return source;
}
```

Execute a search with empty base and `OBJECT` scope:

```java
Set<String> readRootDseAttributeNames(
        LdapTemplate rootDseTemplate) {

    return rootDseTemplate.executeReadOnly(context -> {
        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.OBJECT_SCOPE);
        controls.setReturningAttributes(new String[] {
                "namingContexts",
                "supportedLDAPVersion",
                "supportedControl",
                "supportedExtension",
                "supportedFeatures",
                "supportedSASLMechanisms",
                "subschemaSubentry"
        });

        NamingEnumeration<SearchResult> results =
                context.search("", "(objectClass=*)", controls);

        if (!results.hasMore()) {
            return Set.of();
        }

        Attributes attributes = results.next().getAttributes();
        Set<String> names = new HashSet<>();
        NamingEnumeration<? extends Attribute> all = attributes.getAll();
        while (all.hasMore()) {
            names.add(all.next().getID());
        }
        return Set.copyOf(names);
    });
}
```

This snippet illustrates the root DSE query and present attribute names. In a real capability probe, read each attribute's values, close `NamingEnumeration`s in `finally` (or via resource helpers), and handle cases where the server denies the principal read access to certain operational attributes.

### 3.2. Reading the Control OID List

`supportedControl` lists request control OIDs recognized by the server. For example:

| Control | OID | Purpose |
| --- | --- | --- |
| Simple Paged Results | `1.2.840.113556.1.4.319` | Paged searches per RFC 2696 |
| Assertion Control | `1.3.6.1.1.12` | Conditional operations per RFC 4528 |
| Server Side Sort | `1.2.840.113556.1.4.473` | Server-side sorting in AD |
| AD Range Retrieval | `1.2.840.113556.1.4.802` | Multi-valued attribute range retrieval capability in AD |

The OIDs in this table come from different sources. Paged Results and Assertion Control are standardized LDAP controls; Microsoft-prefixed controls are AD-specific extensions.

Do not confuse:

- `supportedControl`: request controls.
- `supportedExtension`: extended operations.
- `supportedFeatures`: elective features.

Not every response control needs to appear in `supportedControl`. Root DSE is a discovery signal, not a guarantee that every edge case of a feature works cleanly.

### 3.3. Reading Schema via subschemaSubentry

LDAP schemas describe:

- Attribute types, OIDs, syntaxes, and equality/ordering/substring matching rules.
- Object classes, structural/auxiliary/abstract kinds, and `MUST`/`MAY` attributes.
- Matching rules and other schema elements.

Procedure:

1. Read `subschemaSubentry` from root DSE or from an entry in the target naming context.
2. Query that subschema DN with `OBJECT` scope.
3. Request attributes such as `attributeTypes`, `objectClasses`, `matchingRules`, `matchingRuleUse`, and `ldapSyntaxes`.
4. Compare the live schema against what ODM entities expect.
5. Record a schema version/fingerprint in deployment reports if drift detection is needed.

Example query:

```java
Attributes schema = schemaTemplate.lookup(
        subschemaDn,
        new String[] {
                "attributeTypes",
                "objectClasses",
                "matchingRules",
                "matchingRuleUse",
                "ldapSyntaxes"
        });
```

Not every server permits reading schemas. Some servers host multiple naming contexts or partitions with different schemas and extensions. Never inspect only the root DSE schema and assume every partition shares the exact same definitions.

### 3.4. Bounded and Cached Discovery

Do not probe root DSE and schemas on every request. Instead:

- Probe at application startup or when endpoints change.
- Cache results per logical directory/endpoint.
- Attach a TTL or version to refresh when needed.
- Request only required attributes.
- Never log full schemas or sensitive internal details.
- If a critical capability cannot be verified, fail startup or disable the feature per policy.

## 4. Capabilities and Profiles Are Two Separate Sources of Truth

**Capabilities** answer: what does the server advertise or demonstrate supporting?

**Profiles** answer: with which schema, naming conventions, policies, and adapter choices is the application deployed?

Example:

```java
public final class DirectoryCapabilities {

    private final Set<String> controls;
    private final Set<String> extensions;
    private final Set<String> features;
    private final Set<String> saslMechanisms;

    public DirectoryCapabilities(Set<String> controls,
                                 Set<String> extensions,
                                 Set<String> features,
                                 Set<String> saslMechanisms) {
        this.controls = Set.copyOf(controls);
        this.extensions = Set.copyOf(extensions);
        this.features = Set.copyOf(features);
        this.saslMechanisms = Set.copyOf(saslMechanisms);
    }

    public boolean supportsControl(String oid) {
        return controls.contains(oid);
    }

    public boolean supportsExtension(String oid) {
        return extensions.contains(oid);
    }
}
```

A profile describes how the application intends to interact with the server:

```java
public enum PagingMode {
    RFC2696,
    CLIENT_SIDE_LIMITED,
    UNSUPPORTED
}

public enum MultiValueRetrievalMode {
    STANDARD,
    ACTIVE_DIRECTORY_RANGE,
    UNSUPPORTED
}

public enum ReferralMode {
    IGNORE,
    FOLLOW,
    THROW
}

public final class DirectoryProfile {

    private final String id;
    private final String baseDn;
    private final String personObjectClass;
    private final String uidAttribute;
    private final String emailAttribute;
    private final String groupMemberAttribute;
    private final PagingMode pagingMode;
    private final MultiValueRetrievalMode multiValueRetrievalMode;
    private final ReferralMode referralMode;
    private final int preferredPageSize;

    // Constructor, getters and validation omitted for brevity.
}
```

`PagingMode` only governs paginating search entries. `MultiValueRetrievalMode` is a separate choice for reading multi-valued attributes that may be truncated, such as Active Directory range retrieval. Never conflate these two modes: a group can be found via a paged search and still require multiple range requests to read all of its `member` values.

Cross-check capabilities against the profile:

| Situation | Action |
| --- | --- |
| Profile requires a control not advertised in root DSE | Fail startup or disable feature per policy |
| Root DSE advertises control not enabled in profile | Do not enable the control automatically |
| Control is advertised but integration test fails | Mark feature unsupported in profile |
| Root DSE cannot be read | Use an approved, tested profile; do not guess |
| Live schema disagrees with profile | Fail startup or mark instance unready |

Never auto-enable a feature purely because an OID appears. A server may advertise a control while imposing permission limits, session limits, configuration quirks, or version differences.

## 5. Directory Profiles Instead of Vendor `if` Branches

An anti-pattern:

```java
if (serverName.contains("AD")) {
    // Use approach A
} else if (serverName.contains("OpenLDAP")) {
    // Use approach B
} else {
    // Default approach
}
```

Problems:

- Server name strings can change or be masked by proxies.
- A single vendor has multiple versions and configurations.
- Servers can toggle extensions on or off.
- Different organizations use different schemas on the same product.
- Vendor logic leaks into business services and becomes hard to test.

Replace it with explicit configuration:

```yaml
app:
  directory:
    id: employee-directory
    adapter: active-directory
    base-dn: DC=corp,DC=example,DC=com
    schema:
      person-object-class: user
      uid-attribute: sAMAccountName
      email-attribute: mail
      group-object-class: group
      group-member-attribute: member
    paging:
      mode: RFC2696
      page-size: 500
    referrals:
      mode: IGNORE
```

This is a custom application profile example, not built-in Spring Boot LDAP properties. All values must be confirmed by administrators against the actual directory.

An OpenLDAP profile looks different:

```yaml
app:
  directory:
    id: staff-directory
    adapter: openldap
    base-dn: dc=example,dc=org
    schema:
      person-object-class: inetOrgPerson
      uid-attribute: uid
      email-attribute: mail
      group-object-class: groupOfNames
      group-member-attribute: member
    paging:
      mode: RFC2696
      page-size: 300
    referrals:
      mode: THROW
```

Never copy either profile into production without verifying schemas, ACLs, server limits, and tests.

## 6. Example Differences Between Active Directory and OpenLDAP

Both products can serve the same business use case while differing in data models and operations.

| Aspect | Active Directory | OpenLDAP |
| --- | --- | --- |
| Naming contexts | Typically a domain NC like `DC=corp,DC=example,DC=com`; also configuration/schema/application NCs | Naming contexts configured per suffix/database, e.g., `dc=example,dc=org` |
| Common user schema | `user`, `sAMAccountName`, `userPrincipalName`, `mail`, `objectGUID` | `inetOrgPerson`, `uid`, `cn`, `sn`, `mail` |
| Common group schema | `group`, `member`, `memberOf`, `primaryGroupID` | `groupOfNames`, `groupOfUniqueNames`, `member`, `uniqueMember` per schema |
| Membership | DN link attributes; AD-specific semantics | Depends on `objectClass`/schema and configured overlays |
| Large searches | `MaxPageSize`, paged control, and related policies | Soft/hard size/time limits, paged result limits, unchecked limits |
| Large multi-valued attributes | Range retrieval may be needed for `member` | Typically inspect server limits and attribute handling |
| Controls | Many Microsoft-specific controls like DirSync, range retrieval, VLV, tree delete | Depends on build/module/config; do not assume identical controls |
| Schema extensions | Forest-wide schema and AD extensions | Configured via schema files / `cn=config` backend |
| Operational features | AD replication, Global Catalog, DC sites, query policies | Syncrepl, overlays, backends, and per-database limits |

These are common patterns, not exhaustive rules. OpenLDAP can load AD-compatible schemas; AD LDS can use custom application schemas; organizations may customize objectClasses and attributes as needed.

### 6.1. Do Not Use Attribute Names as Business Contracts

Business logic needs concepts like `PersonId`, `EmailAddress`, and `GroupId`. Only the adapter knows whether they map to:

- `uid` or `sAMAccountName`.
- `mail` or a custom attribute.
- DN or `objectGUID`.

If domain objects carry vendor attribute names directly, any directory change ripples across the entire codebase.

### 6.2. Durable Identifiers

A DN locates an entry in the DIT and can change on rename/move. Depending on the directory, stable identifiers include:

- `entryUUID` on supporting servers.
- `objectGUID` in Active Directory.
- An immutable application-managed business identifier.

The adapter converts the identifier into an internal `PersonId`. Never assume `entryUUID` and `objectGUID` are the same attribute or share binary/string formats.

When supporting multiple servers, track the identifier's source and uniqueness scope. An identifier unique within one naming context is not guaranteed unique across a multi-directory system.

## 7. Schema Adapters: Mapping Attributes and objectClasses

Spring LDAP ODM uses annotations like `@Entry`, `@Id`, `@Attribute`, and `@DnAttribute` to map entities. ODM does not automatically unify vendor schemas.

Java domain entities should not embed single-server assumptions:

```java
public final class Person {

    private PersonId id;
    private String username;
    private String displayName;
    private EmailAddress email;

    // Constructor and accessors omitted.
}
```

Adapters can use profile-driven mappers:

```java
public interface PersonEntryMapper {

    Person toDomain(Attributes attributes, Name dn)
            throws NamingException;

    Attributes toAttributes(Person person);
}
```

With one schema:

```text
uid: lan
cn: Nguyen Thi Lan
mail: lan@example.org
objectClass: inetOrgPerson
```

With another schema:

```text
sAMAccountName: lan
displayName: Nguyen Thi Lan
mail: lan@example.org
objectClass: user
```

The domain receives the same `Person`; the adapter handles the differences.

### 7.1. Attribute Names Alone Do Not Guarantee Identical Semantics

Two attributes with the exact same name can still differ in:

- Syntax.
- Equality matching rules.
- Case sensitivity.
- Single-valued vs. multi-valued.
- Read/write permissions.
- Operational vs. user attribute.
- Link/backlink behavior.

For example, `memberOf` in one directory may be a server-computed backlink, while in another it may be an overlay-managed or application-written attribute. Never assume every `memberOf` shares identical semantics.

### 7.2. Checking objectClass and MUST/MAY

Before creating an entry, the adapter must know which attributes its `objectClass` requires:

- `MUST`: mandatory attributes.
- `MAY`: optional attributes.
- Structural object class defines the entry kind.
- Auxiliary object classes can attach extra attributes.

If a server requires `sn` and the application only sends `cn`, `Add` may fail with an objectClass violation or constraint violation.

Never build a minimal entry tailored to server A's schema and send it to server B without validating the profile.

### 7.3. Multi-Valued Attributes

LDAP attributes can hold one or multiple values. Never map an attribute to a single `String` if the schema allows multiple values.

Example:

```java
private Set<String> mailAliases;
private Set<PersonId> directMembers;
```

When writing, choose explicit semantics:

- Replace the entire value set.
- Add a single value.
- Remove a single value.
- Remove the whole attribute.

Never substitute `REPLACE_ATTRIBUTE` for `ADD_ATTRIBUTE` simply to avoid duplicate errors: `Replace` can overwrite values concurrently added by another application.

## 8. Membership Adapters for Different Group Models

A business API might require:

```java
Set<PersonId> findDirectGroupMembers(GroupId groupId);
```

Yet membership storage varies:

| Kind | Common Attribute | Meaning |
| --- | --- | --- |
| `groupOfNames` | `member` | Member DNs; schema usually requires at least one member |
| `groupOfUniqueNames` | `uniqueMember` | DNs with `NameAndOptionalUID` |
| Active Directory group | `member` | Forward link to members; AD-specific link semantics |
| AD primary group | `primaryGroupID` on user | Not necessarily listed in `member` |
| Nested group | Group containing another group's DN | Must explicitly decide direct vs. transitive membership |

If the API returns direct membership, never silently expand nested groups. If the business requires effective membership, the adapter must apply a server-tested strategy.

### 8.1. Active Directory In-Chain Matching Rule

Active Directory supports the in-chain matching rule with OID:

```text
1.2.840.113556.1.4.1941
```

This matching rule can be used in filters to follow DN-linked chains, such as nested group membership. It is an AD extension—never put this filter into a generic adapter.

Do not look for this OID in `supportedControl`: it is a matching rule for `extensibleMatch` filters, not a request control. Microsoft explicitly states that supported matching rules have no root DSE listing attribute. Declare the feature in a tested AD profile and verify it with behavior tests on the exact target Windows Server / AD LDS version.

The profile should specify:

- Whether the feature is enabled.
- Tested server and version.
- Whether queries enforce scope and timeouts.
- Whether results represent direct or transitive membership.

For servers lacking that matching rule, the adapter can traverse nested groups client-side with cycle detection, depth bounds, and entry-count caps. Never silently alter the API's contract.

### 8.2. Primary Groups in AD

In AD, primary group membership is represented via the user's `primaryGroupID` and the group's RID; reading `member` alone cannot be assumed to return all effective memberships.

If the business requires effective membership:

- Read `primaryGroupID` and map the RID using the domain SID.
- Handle group `member` links separately.
- Decide whether nested groups apply.
- Test against a real domain with the applicable group policies.

If the business only needs direct link membership, name the method and document it clearly.

## 9. Search Limits: Not All Servers Enforce the Same Limits

Clients can configure:

- Search time limit.
- Search count limit.
- Scope.
- Returning attributes.

Servers may still enforce lower hard limits. Operations may terminate with `sizeLimitExceeded`, `timeLimitExceeded`, or `adminLimitExceeded`.

Never:

- Treat the number of received entries as the total count if the server signaled a limit.
- Keep increasing page size indefinitely after rejections.
- Retry the same heavy search blindly without narrowing filters or scopes.
- Ignore partial-result errors and mark a sync job complete.

### 9.1. OpenLDAP Limits

OpenLDAP supports configuring:

- Global soft/hard size limits.
- Global soft/hard time limits.
- `size.unchecked` to cap candidates examined after index lookup.
- `size.pr` to cap page size.
- `size.prtotal` to cap total entries across a paged search.
- Per-database and per-user/group limits.

Key point: enabling paged results does not bypass all hard limits. OpenLDAP can enforce a hard size limit on total paged search results alongside other limits.

### 9.2. Active Directory Policies

Microsoft AD DS defines LDAP policies such as:

| Policy | Meaning |
| --- | --- |
| `MaxPageSize` | Maximum objects in one search result; larger searches require paged search control |
| `MaxQueryDuration` | Maximum time for a search or batched extended operation |
| `MaxValRange` | Maximum values of a multi-valued attribute returned in one request |
| `MaxResultSetsPerConn` | Optimal number of paged search result sets maintained per connection |
| `MaxConnIdleTime` | Idle duration before the server closes a connection |
| `MaxConnections` | Concurrent connection limit |

Microsoft documents defaults per Windows Server release and allows administrators to customize query policies. Verify profiles against your actual forest/domain/controller rather than hardcoding defaults as invariants.

### 9.3. Mapping Result Codes to Domain Errors

Never leak `NamingException` or raw numeric LDAP result codes to controllers.

Adapters can translate them:

| LDAP Result / Exception | Suggested Domain Error |
| --- | --- |
| `sizeLimitExceeded` | `DirectoryResultLimitExceeded` |
| `timeLimitExceeded` | `DirectoryQueryTimedOut` |
| `adminLimitExceeded` | `DirectoryPolicyLimitExceeded` |
| `unavailableCriticalExtension` | `DirectoryFeatureUnavailable` |
| `insufficientAccessRights` | `DirectoryAccessDenied` |
| `noSuchObject` | `DirectoryEntryNotFound` |
| `entryAlreadyExists` | `DirectoryEntryConflict` |
| `invalidAttributeSyntax` | `DirectoryDataRejected` |
| `CommunicationException` | `DirectoryUnavailable` or `DirectoryOutcomeUnknown` depending on operation |

For writes, timeouts can leave the outcome indeterminate. Adapters should distinguish `DirectoryUnavailable` before dispatch from `DirectoryOutcomeUnknown` when the request may already have reached the server.

## 10. Paging Strategies and Cookies

RFC 2696's Paged Results Control uses cookies to resume searches across pages. Clients send a page size and the cookie received from the previous response.

### 10.1. Paged Results Are Not Offset/Limit

| Offset Pagination | LDAP Paged Results |
| --- | --- |
| Client sends offset and page size | Client sends page size and opaque cookie |
| Can jump to any arbitrary page | Normally advances sequentially via cookie |
| Large offsets can cause full scans | Server maintains cursor/state per implementation |
| Not tied to an LDAP connection | Cookie may be tied to connection/search state |

Never decode or synthesize LDAP cookies yourself. Treat cookies strictly as opaque data.

### 10.2. Spring LDAP Supports Paging via DirContextProcessor

Spring LDAP provides `DirContextProcessor` to attach request controls before a search and read response controls afterward.

In Spring LDAP 4.2, the documented class is:

```java
PagedResultsControlExchangeDirContextProcessor
```

Example:

```java
SearchControls controls = new SearchControls();
controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
controls.setReturningAttributes(new String[] {"uid", "cn", "mail"});

PagedResultsControlExchangeDirContextProcessor processor =
        new PagedResultsControlExchangeDirContextProcessor(300);

List<Person> all = SingleContextSource.doWithSingleContext(
        contextSource,
        operations -> {
            List<Person> collected = new ArrayList<>();
            do {
                List<Person> page = operations.search(
                        "ou=people",
                        "(objectClass=inetOrgPerson)",
                        controls,
                        personMapper,
                        processor);
                collected.addAll(page);
            } while (processor.hasMore());

            return collected;
        });
```

For cookies to remain valid, paged searches must share the same underlying connection. Spring LDAP recommends `SingleContextSource` or an appropriate transaction context using `ContextSourceTransactionManager` and `TransactionAwareContextSourceProxy`.

Never instantiate a new `PagedResultsControlExchangeDirContextProcessor` on every page and discard the previous cookie.

### 10.3. Never Assume a Server Supports Paged Results

Before using it:

1. Check OID `1.2.840.113556.1.4.319` in `supportedControl`.
2. Verify permissions of the bind principal.
3. Send a reasonable page size.
4. Verify the response control contains a valid cookie.
5. Handle `unsupported critical extension` errors.
6. Measure total entry count and total duration.

If the server does not support paging, the profile can choose a small client-side cap or return a feature-unavailable error. Never load the entire DIT into memory to slice pages in the application for large datasets.

### 10.4. Never Expose Raw Cookies to HTTP Clients

LDAP cookies can be bound to a connection, server state, and lifetime. If an HTTP API needs multi-request pagination:

- Store cursors in a server-side cache with a TTL.
- Or encrypt/sign a cursor holding the profile, search criteria hash, cookie, and session identity.
- Prevent clients from altering filter/base DN while reusing a cookie.
- Never transfer cookies to another server unless portability is guaranteed.
- Return a clear error when a cursor expires.

### 10.5. AD Range Retrieval for Multi-Valued Attributes

Paged results paginate **entries**. It does not solve an entry holding thousands of values in a single attribute.

Active Directory may return ranged attributes such as:

```text
member;range=0-1499
member;range=1500-2999
member;range=3000-*
```

Clients must:

1. Request the attribute with an appropriate range.
2. Read the exact attribute name returned by the server.
3. Parse lower and upper bounds.
4. Continue requesting subsequent ranges until the server returns `*` as the upper bound.
5. Check whether the entry changed between requests if consistency is required.

Never assume requesting `member` always returns all group members. Microsoft documents `MaxValRange` as a dedicated policy and range retrieval as a multi-request protocol.

## 11. Controls and Extensions: Wrapping Behind Strategies

Spring LDAP supports controls via `DirContextProcessor`:

- `preProcess`: attaches request controls to `LdapContext`.
- `postProcess`: reads response controls.

Skeleton example:

```java
public final class CapabilityControlProcessor
        implements DirContextProcessor {

    @Override
    public void preProcess(DirContext context)
            throws NamingException {
        if (!(context instanceof LdapContext ldapContext)) {
            throw new IllegalArgumentException(
                    "LDAPv3 controls require an LdapContext");
        }

        Control[] existing = ldapContext.getRequestControls();
        // Build a new array and preserve controls required by other layers.
        // Add the profile-selected request control here.
        ldapContext.setRequestControls(existing);
    }

    @Override
    public void postProcess(DirContext context)
            throws NamingException {
        if (!(context instanceof LdapContext ldapContext)) {
            throw new IllegalArgumentException(
                    "LDAPv3 controls require an LdapContext");
        }

        Control[] responseControls = ldapContext.getResponseControls();
        // Parse only the response controls this strategy understands.
    }
}
```

This is an illustrative skeleton; real implementations must add concrete controls, handle criticality, preserve/restore prior controls, and inspect responses. Spring LDAP provides `AbstractRequestControlDirContextProcessor` to avoid writing all boilerplate manually.

### 11.1. Criticality Is a Business Decision

LDAP controls carry a `critical` flag:

- Critical: if the server lacks support or cannot apply the control, the operation must fail.
- Non-critical: the server may ignore the control and still execute the operation.

When a feature is mandatory for correctness—such as an assertion to prevent lost updates—never send it non-critical and assume the server checked it.

### 11.2. Never Share Stateful Processors Across Requests

Paging processors retain cookies and search state. Never register one mutable singleton processor inside an adapter shared across concurrent requests.

Create processors per search/session, keep them scoped appropriately, and never share cookies across principals or tenants.

### 11.3. Keep OIDs Out of Business Services

Services should call:

```java
directoryPort.searchPeople(criteria, cursor);
```

The adapter decides whether to use paged results, sort, assertion, VLV, or vendor-specific controls. Never construct `BasicControl` with Microsoft OIDs inside business services.

## 12. Referrals and Partial Results

A search may encounter referrals to another directory/server. Spring LDAP's `ContextSource` supports policies:

- `ignore`
- `follow`
- `throw`

Choose the policy based on trust boundaries:

| Policy | Behavior | Risk |
| --- | --- | --- |
| `ignore` | Does not automatically follow | May receive only partial results |
| `follow` | JNDI provider follows referrals automatically | Credentials, TLS, and target hosts must be controlled |
| `throw` | Raises referral exception to application | Requires explicit handling logic |

If `follow` is enabled:

- Allowlist referral hosts.
- Verify TLS certificates and hostnames.
- Decide whether credentials may be forwarded to the target endpoint.
- Cap hop count and duration.
- Verify base DN and permissions at the target directory.

Note: JNDI/Spring LDAP in `follow` mode follows referrals automatically; `setReferral("follow")` does not enforce a hostname allowlist on its own. If host restriction is mandatory, enforce it via a custom referral handler or network egress policy. Without that safeguard, use `throw` and handle referrals only after validating URLs.

Never use `ignore-partial-result` merely to make searches look successful. Spring LDAP offers an option to ignore `PartialResultException`, yet results may be incomplete. Use it only when business logic accepts partial data and the adapter exposes that incomplete state explicitly.

## 13. TLS and Authentication per Profile

Not all servers use the same bind mechanism:

- SIMPLE bind over TLS.
- SASL mechanisms such as GSSAPI/Kerberos.
- EXTERNAL via client certificates.
- Proxy authorization or custom authentication flows.

Spring LDAP supports `DirContextAuthenticationStrategy` and TLS strategies. `ContextSource` lets you configure referrals, base DNs, failover URL lists, and environment properties.

### 13.1. Profiles Must Never Weaken Security

Never build fallbacks like:

```text
LDAPS fails
   -> fall back to clear-text LDAP
```

An adapter must never downgrade TLS or disable hostname verification for server compatibility. A TLS or certificate failure is a configuration or trust bug that must be fixed.

### 13.2. AuthenticationSource and Pooling

Spring LDAP's `PoolingContextSource` assumes pooled contexts share a consistent environment and principal. Never reuse a fixed service-account pool across varying user bind credentials.

If each request authenticates with its own username/password:

- Use an appropriate bind/authentication flow.
- Never share bound contexts across principals.
- Consider per-identity pooling only if safely designed and supported.
- Never log credentials or put passwords in metric labels.

### 13.3. Multi-URL Does Not Mean One Unified Directory

Spring LDAP accepts multiple URLs for failover. Use this only when endpoints are nodes/replicas of the same logical directory or share a verified compatible contract.

Never bundle two independent directories into one URL list if they differ in naming contexts, schemas, ACLs, or data. Configure two separate `ContextSource`s and two separate adapters.

## 14. Separating Multiple Directories in One Application

An application might read employees from AD while reading partner contacts from OpenLDAP. Never force both sources into a single profile.

```text
Application service
       |
       +---- EmployeeDirectoryPort
       |          |
       |          v
       |      ActiveDirectoryAdapter
       |
       +---- PartnerDirectoryPort
                  |
                  v
             OpenLdapAdapter
```

Each adapter owns:

- Its own `ContextSource`.
- Its own base DN.
- Its own credentials/secrets.
- Its own TLS trust and timeouts.
- Its own schema mapping.
- Its own capabilities/profile.
- Its own pool and metrics.

If a workflow combines data from both sources, service orchestration decides which source is authoritative for each field. Never pick servers arbitrarily by URL.

## 15. Configuring Spring LDAP per Adapter

Spring LDAP offers `LdapContextSource`, `LdapTemplate`, `LdapClient`, and repository support. Define multiple qualified beans:

```java
import java.util.Locale;

@Configuration
public class DirectoryConfiguration {

    @Bean
    @Qualifier("employeeContextSource")
    LdapContextSource employeeContextSource(
            EmployeeDirectoryProperties properties) {
        LdapContextSource source = new LdapContextSource();
        source.setUrl(properties.url());
        source.setBase(properties.baseDn());
        source.setUserDn(properties.bindDn());
        source.setPassword(properties.password());
        source.setReferral(properties.referralMode().name().toLowerCase(Locale.ROOT));
        return source;
    }

    @Bean
    @Qualifier("employeeLdapTemplate")
    LdapTemplate employeeLdapTemplate(
            @Qualifier("employeeContextSource")
            ContextSource contextSource) {
        return new LdapTemplate(contextSource);
    }

    @Bean
    @Qualifier("partnerContextSource")
    LdapContextSource partnerContextSource(
            PartnerDirectoryProperties properties) {
        LdapContextSource source = new LdapContextSource();
        source.setUrl(properties.url());
        source.setBase(properties.baseDn());
        source.setUserDn(properties.bindDn());
        source.setPassword(properties.password());
        source.setReferral(properties.referralMode().name().toLowerCase(Locale.ROOT));
        return source;
    }

    @Bean
    @Qualifier("partnerLdapTemplate")
    LdapTemplate partnerLdapTemplate(
            @Qualifier("partnerContextSource")
            ContextSource contextSource) {
        return new LdapTemplate(contextSource);
    }
}
```

This code is an illustrative configuration. In real applications, bind passwords must come from a secret manager or secure configuration—never embed literals in source code or committed YAML.

### 15.1. LdapTemplate vs. LdapClient

In Spring LDAP 4.2:

- `LdapTemplate` supports ODM and familiar LDAP operations.
- `LdapClient` offers a fluent API for bind/search/modify/unbind/authenticate with `Stream` support.
- `LdapClient` does not currently support ODM.
- Both can coexist if the application needs both ODM mapping and manual LDAP operations.

Do not rewrite a working repository layer merely to switch APIs. Choose the API that fits your mapping and control-processing needs.

### 15.2. Repositories Belong Behind the Port

Repositories are convenient for entity CRUD, yet business services do not need to know which schema a repository uses. Have the adapter implement `DirectoryPort` and inject the Spring Data LDAP repository inside the adapter.

When two servers use different objectClasses, maintain separate ODM entities:

```text
Person domain model
       |
       +---- ActiveDirectoryPersonEntry
       |
       +---- OpenLdapPersonEntry
```

The adapter maps each entity into the shared domain model.

## 16. Filters, DNs, and Escaping Inside Adapters

Servers may share filter syntax while differing in schemas and matching rules. Adapters must:

- Use `LdapQueryBuilder` or filter encoders.
- Never concatenate user input into filters.
- Distinguish filter-value escaping from DN-component escaping.
- Allow only attribute names from validated profiles.
- Bound the base DN server-side.
- Keep custom matching rules confined to the relevant adapter.

Example finding a person by UID:

```java
LdapQuery query = LdapQueryBuilder.query()
        .base(profile.getPeopleBase())
        .where(profile.getUidAttribute())
        .is(uid);

return ldapTemplate.search(query, personMapper);
```

`profile.getUidAttribute()` must be configured and validated at startup—never taken directly from HTTP requests. The `uid` value flows through the builder so it is properly escaped.

### 16.1. Separate Base DNs

Spring LDAP `ContextSource` may configure a base DN; DNs passed in and returned are typically relative to that base.

With multiple directories:

- Never share a base DN.
- Never manually join DNs with commas.
- Use `LdapName`/`Name` and `LdapUtils` to manipulate DNs.
- Convert consistently between full DNs and relative DNs at the adapter boundary.

### 16.2. Differing Matching Rules

One server may compare a given attribute case-insensitively while another uses a different matching rule. Never blindly lowercase all values before writing or querying.

If business logic requires specific equality semantics:

- Identify the attribute's matching rule in the schema.
- Verify the server supports the needed matching rule.
- Use the matching rule OID/descriptor inside the adapter when needed.
- Test Unicode, whitespace, normalization, and casing.

## 17. Operational Attributes and Timestamps

Servers may expose:

- `createTimestamp`, `modifyTimestamp`.
- `creatorsName`, `modifiersName`.
- AD `whenCreated`, `whenChanged`, `uSNChanged`, `objectGUID`.
- OpenLDAP `entryUUID`, `entryCSN`.

Names and semantics differ:

| Purpose | Common in AD | Common in OpenLDAP |
| --- | --- | --- |
| Stable identifier | `objectGUID` | `entryUUID` |
| Creation time | `whenCreated` | `createTimestamp` |
| Modification time | `whenChanged` | `modifyTimestamp` |
| Change sequence | `uSNChanged` | `entryCSN` |

These are common mappings, not exact semantic equivalents. `uSNChanged` is scoped per domain controller; `entryCSN` ties into OpenLDAP replication state. Never compare the two as a shared global version.

Operational attributes are typically omitted unless explicitly requested by the client. Adapters must request needed attributes explicitly and verify read permissions.

## 18. Referrals, Replication, and Consistency

A server may be a replica or shadow copy. RFC 4512 notes that caching/shadow servers may answer searches from local replicas while returning referrals or contacting another server on modifications.

Consequently:

- A successful search does not prove writes go to the same server.
- Read-after-write may observe replication lag.
- Multi-URL failover may route to a replica in a different state.
- Adapters must know which operations require authoritative reads/writes.

For authorization, membership, or sensitive state, never read from stale replicas when business logic requires the latest consistent view.

## 19. Capability Discovery Does Not Replace Contract Tests

Root DSE tells you what the server advertises. It does not prove every behavior works end-to-end.

Examples:

- A server advertises paged results, yet page cookies expire sooner than expected.
- A server advertises sort control, yet restricts sort keys or memory.
- Schema defines an attribute, yet ACLs block the service account from reading it.
- `supportedSASLMechanisms` changes depending on session security state.
- Referrals are followed, yet the target server uses a different TLS trust chain.

Therefore, maintain two test layers:

1. **Discovery tests:** read root DSE, schemas, controls, and feature OIDs.
2. **Behavior tests:** run small real operations verifying behavior, permissions, and semantics.

Never run write probes against production solely to discover capabilities. Use read-only operations or controlled test fixtures.

## 20. Contract Tests for Adapters

Define one shared test suite for `DirectoryPort`. Every adapter must pass the same business contract:

| Contract | What to Verify |
| --- | --- |
| Find person | Locates the right person by business identifier |
| Search people | Accurate filter, scope, paging, and completeness |
| Replace email | Updates only the email attribute |
| Add group membership | Avoids duplicates and preserves existing members |
| Delete membership | Removes only the intended membership |
| Missing entry | Translates consistently to domain not-found |
| Access denied | Translates consistently to domain access denied |
| Schema violation | Does not blindly retry |
| Size/time limit | Never marks partial results as complete |
| Referral | Follows configured profile behavior |
| Unicode DN/value | Reads and writes accurately |
| Multi-valued attribute | Does not drop values on read or write |

### 20.1. Capability-Specific Tests

- Root DSE omits `supportedControl`.
- Root DSE returns partial attributes due to ACLs.
- Paged control is advertised yet rejected on execution.
- Referral returns partial results.
- Schema subentry differs per naming context.
- Server omits vendor name.
- Server capabilities change after upgrade.

### 20.2. Paging-Specific Tests

- Result set smaller than one page.
- Result set equal to one page.
- Result set spanning multiple pages.
- Null/empty cookie signals end of pages.
- Expired cookie handling.
- Connection mismatch between two pages.
- Server lacks paging support.
- Paged search hits total size limit.
- Caller aborts mid-scan and releases connection.

### 20.3. Active Directory Range Retrieval Tests

- Attribute spans less than one range.
- Attribute equals exactly one range.
- Attribute spans multiple ranges.
- Response uses `range=...-*`.
- Group modified between range calls.
- Service account lacks read permission on some values.
- No infinite loops if the server returns malformed ranges.

### 20.4. OpenLDAP Limit Tests

- Soft limit reached.
- Hard limit reached.
- `size.unchecked` blocks unindexed queries.
- Paged search capped by `size.prtotal`.
- Different principals subject to different policies.
- Referrals/overlays alter returned results.

## 21. Per-Adapter Observability

Metrics must distinguish logical directory and operation:

```text
directory=employee, operation=search-person, result=success
directory=employee, operation=search-person, result=size-limit
directory=partner, operation=lookup-contact, result=not-found
directory=employee, feature=paged-results, state=enabled
directory=employee, feature=range-retrieval, state=enabled
```

Monitor:

- Latency p50/p95/p99 per operation.
- Success/error/partial-result rates.
- LDAP result codes and exception categories.
- Page count and total entries read.
- Paging cookie expired/rejected counts.
- Range retrieval round trips.
- Pool active/idle/waiter counts.
- Referral follow/throw/ignore counts.
- Capability probe success/failure.
- Schema fingerprint/version drift.

Never use full DNs, UIDs, emails, filters, or cookies as metric labels. They have high cardinality and may expose personal data or internal tokens.

## 22. Change Management During Server Upgrades

Directory server upgrades can change:

- Supported controls and features.
- Schema extensions.
- Default query policies.
- TLS/certificates.
- SASL mechanisms.
- Referral behavior.
- Replication behavior.
- Attribute range/paging behavior.

Release pipelines should:

1. Run discovery tests against the new server version.
2. Diff root DSE capabilities.
3. Diff schema fingerprints.
4. Run adapter contract tests.
5. Run search/paging load tests.
6. Verify query policies and limits.
7. Verify read-after-write and replication.
8. Shift traffic only after the profile is validated.

Never swap adapters automatically just because a server version string changed. New profiles must be tested and approved.

## 23. Anti-Patterns to Avoid

| Anti-Pattern | Consequence | Fix |
| --- | --- | --- |
| Scattering vendor conditionals in services | Hard to test and upgrade | Profile + adapter strategy |
| Assuming all servers support paged results | Searches fail or return missing data | Capability probe + behavior tests |
| Using a huge page size | Hits hard limits and spikes load | Configurable page size tuned by measurement |
| Slicing pages client-side after loading all entries | Exhausts memory and bandwidth | Server-side paging or strict limits |
| Assuming `member` returns all group members | Misses values during AD range retrieval | Range strategy |
| Assuming `memberOf` is always authoritative | Wrong effective memberships | Profiled schema and semantics |
| Ignoring `PartialResultException` by default | Silent incomplete syncs | Explicit partial-result representation |
| Following every referral blindly | Credentials/TLS sent to unintended hosts | Allowlist and referral policy |
| Sharing one `ContextSource` across two directories | Mixed base DNs, credentials, and schemas | Dedicated beans and adapters |
| Reading root DSE through a context with a business base | Confuses base entry with root DSE | Dedicated empty-base `ContextSource` |
| Using root DSE schema for every naming context | Wrong partition mappings | Discover subschema per context |
| Sending a required control as non-critical | Server ignores control while app assumes success | Critical control + capability validation |
| Sharing a mutable processor singleton | Cookies/state leak across requests | Per-search/session processor |
| Hardcoding vendor default limits | Breaks after policy/version changes | Inspect policies and test |
| Leaking vendor OIDs into domain models | Business logic couples to server | Keep OIDs inside adapters |
| Treating operational attributes as global versions | Consistency/replication bugs | Server-specific semantics |

## 24. Process for Onboarding a New Adapter

When adding support for a new directory server:

1. **Gather the contract:** base DN, schema, objectClasses, attributes, ACLs, and required operations.
2. **Discover capabilities:** root DSE, `supportedControl`, `supportedExtension`, `supportedFeatures`, SASL, and subschema.
3. **Identify differences:** paging, limits, referrals, group membership, operational attributes, TLS, and authentication.
4. **Author the profile:** declare verified configuration values.
5. **Implement the adapter:** map domain models, queries, writes, and errors.
6. **Select strategies:** paging, range retrieval, membership, referrals, or controls.
7. **Run contract tests:** same business test suite used by existing adapters.
8. **Run behavior tests:** server-specific extensions and limits.
9. **Add telemetry:** metrics/logs tagged by logical directory.
10. **Canary rollout:** verify results and latency before shifting full traffic.

## 25. Self-Practice Exercises

**Question 1.** Why should you not pick an adapter merely by checking whether the hostname contains `AD`?

*Hint:* Hostnames do not prove server product, version, capabilities, or schema configuration.

**Question 2.** Which capabilities can Root DSE report?

*Hint:* `namingContexts`, `supportedControl`, `supportedExtension`, `supportedFeatures`, `supportedLDAPVersion`, `supportedSASLMechanisms`.

**Question 3.** If root DSE advertises the paged results control, can you skip integration testing?

*Hint:* No. Discovery is only a signal; you still need to verify behavior, permissions, cookies, and connection lifecycle.

**Question 4.** Why is root DSE's `subschemaSubentry` insufficient to guarantee the schema of every naming context?

*Hint:* RFC 4512 warns that the subschema referenced by root DSE may govern only the root DSE itself.

**Question 5.** How do paged results and AD range retrieval differ?

*Hint:* Paged results paginate entries; range retrieval chunks values inside one multi-valued attribute.

**Question 6.** Why can an OpenLDAP paged search still hit a hard size limit?

*Hint:* `size.prtotal` and hard limits can cap the total number of results, not just entries per page.

**Question 7.** Why should you not return raw LDAP cookies directly to HTTP clients?

*Hint:* Cookies may be tied to connection/server state; use opaque cursors managed inside the adapter.

**Question 8.** When do you need two `ContextSource`s in the same application?

*Hint:* When two directories differ in endpoints, base DNs, credentials, schemas, or policies.

**Question 9.** Should `memberOf` be used to compute effective membership across all servers?

*Hint:* No. Attributes and semantics vary by schema/server; nested groups and primary groups may require dedicated handling.

**Question 10.** If a server lacks support for a control required to prevent lost updates, what should the adapter do?

*Hint:* Never silently drop the control; fail fast or use a proven equivalent strategy.

## 26. Takeaways

- LDAP standardizes the protocol and foundational data model, yet does not force every server to share the same schemas, extensions, limits, and policies.
- **Decouple business logic from LDAP vendors:** use `DirectoryPort`, adapters, and a stable domain model.
- **Root DSE is the starting point for discovery:** inspect naming contexts, supported controls/extensions/features, and SASL mechanisms.
- **Capability discovery does not replace behavior tests:** a server advertising a feature does not guarantee every operation succeeds in your application's context.
- Profiles capture base DNs, schema mappings, paging, referrals, membership, and tested policies.
- OpenLDAP provides soft/hard limits, unchecked limits, and dedicated paged-results limits.
- Active Directory enforces `MaxPageSize`, `MaxQueryDuration`, `MaxValRange`, and range retrieval for multi-valued attributes.
- Paged results paginate entries; range retrieval paginates values within a single attribute.
- Spring LDAP uses `DirContextProcessor` to attach/read controls; paged results require reusing the same connection across pages.
- Never follow referrals blindly or ignore partial results without surfacing incomplete state.
- Never treat `member`, `memberOf`, `objectGUID`, `entryUUID`, `uSNChanged`, or `entryCSN` as having identical semantics across servers.
- Separate `ContextSource`, credentials, base DNs, profiles, and pools when an application accesses multiple independent directories.
- Contract tests must run on every adapter; behavior tests must exercise real server extensions, limits, schemas, and ACLs.

**Official References:**

- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511): LDAP operations, controls, search results, and referrals.
- [RFC 4512 — LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512): root DSE, `namingContexts`, `supportedControl`, `supportedExtension`, `supportedFeatures`, and subschema discovery.
- [RFC 2696 — LDAP Control Extension for Simple Paged Results Manipulation](https://www.rfc-editor.org/rfc/rfc2696): paging cookies and paged searches.
- [RFC 4528 — LDAP Assertion Control](https://www.rfc-editor.org/rfc/rfc4528): conditional operations.
- [Spring LDAP 4.2 — Configuration](https://docs.spring.io/spring-ldap/reference/configuration.html): `ContextSource`, referrals, base DN, authentication strategies, `LdapTemplate`, and `LdapClient`.
- [Spring LDAP 4.2 — Processing the DirContext](https://docs.spring.io/spring-ldap/reference/processing-the-dircontext.html): `DirContextProcessor`, controls, and paged searches.
- [Spring LDAP — PagedResultsControlExchangeDirContextProcessor API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/control/PagedResultsControlExchangeDirContextProcessor.html): processor for paged results.
- [Microsoft MS-ADTS — LDAP Policies](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-adts/3f0137a1-63df-400c-bf97-e1040f055a99): `MaxPageSize`, `MaxQueryDuration`, `MaxValRange`, and query policies by Windows Server release.
- [Microsoft MS-ADTS — LDAP Extended Controls](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-adts/3c5e87db-4728-4f29-b164-01dd7d7391ea): control OIDs including paged results, range retrieval, and AD extensions.
- [Microsoft MS-ADTS — LDAP_SERVER_RANGE_OPTION_OID](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-adts/83fa0a7f-e3cb-48d9-be74-43c95f96ad45): range retrieval of multi-valued attributes.
- [Microsoft — Search Filter Syntax](https://learn.microsoft.com/en-us/windows/win32/adsi/search-filter-syntax): matching rule OIDs, `LDAP_MATCHING_RULE_IN_CHAIN`, and nested group query examples.
- [Microsoft MS-ADTS — LDAP Matching Rules](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-adts/4e638665-f466-4597-93c4-12f2ebfabab5): matching rule OIDs and supported AD DS / AD LDS versions.
- [OpenLDAP 2.6 Administrator's Guide — Limits](https://www.openldap.org/doc/admin26/limits.html): soft/hard limits, unchecked limits, per-database limits, and paged result limits.
- [OpenLDAP 2.6 Administrator's Guide — Overlays](https://www.openldap.org/doc/admin26/overlays.html): overlay architecture and configuration-dependent behavior.
