# Tests Pass Locally Yet Behave Differently Against Real Active Directory or OpenLDAP

A Spring Data LDAP test can pass on embedded LDAP yet fail when connecting to **Microsoft Active Directory (AD DS/AD LDS)** or **OpenLDAP**. The root cause is rarely Java syntax: each directory server has its own schema, naming contexts, matching rules, attributes, controls, ACLs, password policies, and configuration specifics. An embedded server usually simulates only the minimal subset of LDAP behavior needed for unit testing.

In the **SPRING_DATA_LDAP** module, applications work with DNs, `objectClass`, schemas, repositories, `LdapTemplate`, filters, and directory connections. Therefore, testing must verify both general LDAP contracts and the actual behavior of the target product and version. This lesson belongs to the **Diagnostics** chapter and focuses on **"Tests Pass Locally Yet Behave Differently Against Real Active Directory or OpenLDAP"**. It covers layering tests, inspecting RootDSE, comparing schemas and filters, testing group/account states, multi-valued attributes, paging, TLS, referrals, ACLs, and capturing diagnostics sufficient for reproduction.

> **Principle:** Embedded LDAP proves the code handles a minimal LDAP model. It does not prove compatibility with AD or OpenLDAP. Server-dependent behavior must be tested against the exact product, version, schema, configuration, and connection permissions.

## 1. Why Do Tests Pass Locally Yet Fail in Production?

An embedded directory may accept very simple fixtures and queries:

```ldap
dn: uid=linh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: linh
cn: Linh Nguyen
sn: Nguyen
mail: linh@example.org
```

This fixture suffices for a repository method searching by UID. Yet when switching to AD DS, a user entry may use class `user` with attributes `sAMAccountName`, `userPrincipalName`, `userAccountControl`, `objectGUID`, and `memberOf`. When switching to OpenLDAP, `inetOrgPerson` works, yet `memberOf` appears only if an administrator enabled the corresponding overlay.

Common discrepancies:

- Tests use `uid`, while production uses `sAMAccountName` or UPN.
- Tests assume every server provides `memberOf`.
- Tests assume group membership always includes primary groups and nested groups.
- Tests read all `member` values, while AD returns partial ranges.
- Tests assume paging/sort controls are always available.
- Tests run as root/admin accounts, while production runs with restricted-ACL service accounts.
- Tests skip TLS, hostname verification, and referrals.
- Tests assume identical `objectClass` hierarchies or matching rules.
- Tests ignore binary attributes such as `objectGUID`/`objectSid`.
- Tests do not reflect real server password policies or account states.

A green test is only meaningful within the bounds of behaviors the test environment actually simulates.

## 2. Layering Tests So You Know What Each Layer Proves

Split tests into independent tiers:

| Tier | Environment | Goal |
|---|---|---|
| Unit tests | No LDAP required | Verify filter builders, mappers, normalization, policies, and exception mapping |
| ODM/repository tests | Embedded LDAP | Verify `@Entry`, DN mapping, basic CRUD, and standard query methods |
| LDAP integration tests | Real OpenLDAP | Verify schema, ACLs, controls, overlays, and OpenLDAP behavior |
| Directory compatibility tests | Real AD DS or AD LDS | Verify Microsoft schema, binds, groups, account state, controls, and range retrieval |
| Environment acceptance | Production-like topology | Verify TLS, DNS, referrals, replication, service accounts, and real permissions |

Not every test needs to run on every pull request. You can run unit/embedded tests on every commit, OpenLDAP integration in CI, and the AD compatibility suite on a schedule or pre-release. However, releases need evidence from the exact directory type the system runs against.

## 3. Identifying the Exact Directory Under Test

Never write just "LDAP server". Record explicitly:

- Product: Active Directory Domain Services, Active Directory Lightweight Directory Services, or OpenLDAP.
- Version/build.
- Server role and topology: domain controller, Global Catalog, AD LDS instance, standalone OpenLDAP, or replica.
- TLS mode and logical endpoint.
- Base DN/naming context.
- Installed schema extensions.
- Enabled overlays/plugins.
- Supported controls and SASL mechanisms.
- Service account and ACLs used in tests.

AD DS and AD LDS are not identical. AD LDS provides an LDAP directory service without full AD DS domain semantics. Likewise, two OpenLDAP servers can differ by schemas, overlays, ACLs, backends, modules, and `cn=config` settings.

A test report saying only "AD" or "OpenLDAP" is not enough to reproduce a failure.

## 4. Inspecting RootDSE Before Running Tests

Every LDAP server exposes a RootDSE at the empty base DN. RootDSE advertises naming contexts and server capabilities.

Commonly useful attributes:

| RootDSE Attribute | Purpose |
|---|---|
| `namingContexts` | Naming contexts served by the server |
| `defaultNamingContext` | Default domain naming context in AD DS |
| `configurationNamingContext` | Configuration partition in AD |
| `schemaNamingContext` | Schema partition in AD |
| `supportedLDAPVersion` | Supported LDAP protocol versions |
| `supportedControl` | OIDs of controls advertised by the server |
| `supportedExtension` | Extended operations advertised by the server |
| `supportedSASLMechanisms` | Advertised SASL mechanisms |
| `vendorName`, `vendorVersion` | Vendor/version metadata if exposed by server |

Example RootDSE query with `ldapsearch`:

```bash
ldapsearch -LLL -x \
  -H ldaps://directory.example.org:636 \
  -s base -b "" "(objectClass=*)" \
  namingContexts defaultNamingContext \
  supportedLDAPVersion supportedControl \
  supportedExtension supportedSASLMechanisms \
  vendorName vendorVersion
```

Some attributes may be absent or hidden depending on server/configuration. Never assume every server's RootDSE returns the exact same fields. In AD, `defaultNamingContext` and `supportedControl` reveal the domain context and controls like paged results; OpenLDAP returns `namingContexts` and capabilities per config.

Never dump full RootDSE output into public logs. Hostnames, naming contexts, and capabilities can expose internal topology.

## 5. Comparing AD DS, AD LDS, and OpenLDAP

| Aspect | AD DS | AD LDS | OpenLDAP |
|---|---|---|---|
| Purpose | Windows domain/forest directory | Application LDAP directory requiring no domain controller | General-purpose directory server configured per organization |
| Naming contexts | Domain, Configuration, Schema, and other partitions | Application directory partitions plus config/schema | Suffixes/databases configured by administrator |
| User object | Typically `user` class hierarchy | Schema and classes depend on instance | Typically schemas like `inetOrgPerson`, `account`, or custom |
| Login attribute | May use DN, UPN, `sAMAccountName` depending on bind flow | Schema/configuration-dependent | Typically DN or application-resolved attribute |
| Group membership | `member`, `memberOf`, `primaryGroupID`, nested group semantics | Some AD attributes differ from AD DS | `groupOfNames`, `groupOfUniqueNames`, overlays, or custom schema |
| Account state | `userAccountControl`, computed attributes, domain policy | AD LDS-specific attributes | May use `ppolicy` overlay or schema/custom attributes |
| Binary identity | `objectGUID`, `objectSid` | May include AD-specific attributes | Typically `entryUUID` |
| Controls | Microsoft controls plus supported standard LDAP controls | Version differences apply | Controls depend on build/configuration/modules |

Do not write a single test and assume all three server types share the same schema and semantics. Identify the actual target product; if the application claims multi-directory support, each directory type needs its own compatibility suite.

## 6. Schema and `objectClass` Are the Most Common Culprits

An LDAP server accepts only attributes and `objectClass` values matching its loaded schema. An embedded server may allow stripped-down fixtures or broad schemas, whereas production rejects entries because:

- An attribute is undefined.
- An attribute has a different syntax.
- A single-valued attribute receives multiple values from a fixture.
- An entry lacks a MUST attribute.
- An entry mixes incompatible structural `objectClass` values.
- An attribute is non-user-modifiable (`NO-USER-MODIFICATION`).
- A value violates a matching rule or constraint.
- A custom schema extension is missing on one node.

### Example: Two Different User Models

OpenLDAP commonly uses `inetOrgPerson`:

```ldap
dn: uid=linh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: linh
cn: Linh Nguyen
sn: Nguyen
mail: linh@example.org
```

AD DS typically models a domain user with hierarchy `top`, `person`, `organizationalPerson`, `user`, with login attributes typically `sAMAccountName` or `userPrincipalName`:

```text
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: user
sAMAccountName: linh
userPrincipalName: linh@example.org
cn: Linh Nguyen
sn: Nguyen
```

This illustrates schemas, not a portable LDIF to import verbatim. AD has its own required attributes, naming rules, and provisioning semantics; OpenLDAP needs matching schemas/modules. Build fixtures per server schema and map to a unified domain DTO at the application layer.

### Intentional Schema Testing

- Test creating an entry with all MUST attributes.
- Test omitting each required attribute and verify server rejection.
- Test invalid syntax, multi-value violations, and `objectClass` combinations.
- Test modifying read-only or operational attributes.
- Verify custom schema extensions exist on every node.
- Never use root privileges to hide ACL or schema policy errors.

## 7. `objectClass` vs. `objectCategory` in Active Directory

In AD, `objectClass` holds multiple classes along the inheritance hierarchy. `objectCategory` is a single-valued attribute identifying a more specific class and is often preferable for type matching in searches.

Example AD filter:

```ldap
(&(objectCategory=person)(objectClass=user)(sAMAccountName=linh))
```

A common OpenLDAP filter for `inetOrgPerson`:

```ldap
(&(objectClass=inetOrgPerson)(uid=linh))
```

Never run the AD filter on OpenLDAP and blame `LdapTemplate` when OpenLDAP's schema lacks `objectCategory` or `sAMAccountName`. Nor should you rewrite every AD filter to `objectClass=inetOrgPerson` when real AD stores domain users under class `user`.

Create a `DirectoryQueryStrategy` or product/schema-specific adapter. Never scatter vendor-specific attribute names throughout controllers and business services.

## 8. Attribute Names, Syntax, and Matching Rules

LDAP attribute descriptions are matched case-insensitively per protocol rules, yet **value matching semantics** depend on each attribute's syntax and matching rules.

Differences you may encounter:

- Case-ignore strings vs. case-exact strings.
- Equality matching vs. substring matching.
- Ordering matching rules for greater/less comparisons.
- DN matching vs. plain string equality.
- Binary syntax vs. text.
- Generalized Time, integer, and numeric strings.
- Multi-valued attributes.

For example, comparing UIDs with Java `equalsIgnoreCase()` may not reflect the matching rule enforced by the directory server. Test filters against the real server with mixed case, Unicode, whitespace, and special characters.

Never blindly lowercase every attribute. Normalize according to the field's contract and actual matching rules.

## 9. LDAP Filter Escaping and DN Escaping Are Different

A frequent mistake is using the same escape helper for LDAP search filters and Distinguished Names.

- **Filter escaping** per RFC 4515 handles characters such as `*`, `(`, `)`, backslash, and NUL inside assertion values.
- **DN escaping** per RFC 4514 handles RDN formatting such as commas, plus signs, quotes, backslashes, leading/trailing spaces, and special characters.
- Both contexts have separate grammars; never feed filter-escaped output into a DN or vice versa.

Use Spring LDAP `EqualsFilter`, `LikeFilter`, or appropriate filter APIs to encode assertion values. Use `LdapName`/`Rdn` to parse and construct DNs; avoid concatenating raw user input into DN strings.

Tests should cover:

```text
Normal:       linh
Filter chars: a*(b)\c
DN value:     Nguyen, Linh
Unicode:      Nguyễn Văn Ánh
Leading/trailing spaces
```

Verify that the filter remains a well-formed assertion and the DN parses back to the expected RDN. Do not only assert that a filter string contains escaped characters; execute the search on the server and verify the actual entry is found.

## 10. Active Directory Extended Matching Rules

AD supports extensible matching rule OIDs that are not portable across all LDAP servers:

| OID | Name | Meaning |
|---|---|---|
| `1.2.840.113556.1.4.803` | `LDAP_MATCHING_RULE_BIT_AND` | All specified bits must be set |
| `1.2.840.113556.1.4.804` | `LDAP_MATCHING_RULE_BIT_OR` | At least one specified bit is set |
| `1.2.840.113556.1.4.1941` | `LDAP_MATCHING_RULE_IN_CHAIN` | Traverses DN ancestry/link chains |

Example AD query finding disabled users via bits in `userAccountControl`:

```ldap
(&(objectCategory=person)(objectClass=user)
  (userAccountControl:1.2.840.113556.1.4.803:=2))
```

Example finding nested group members:

```ldap
(member:1.2.840.113556.1.4.1941:=CN=Engineering,OU=Groups,DC=example,DC=org)
```

These filters depend on AD DS/AD LDS version and do not exist by default in OpenLDAP. Isolate them inside an AD adapter, verify version/capability, and run integration tests against the real server. Never embed vendor-specific OIDs in shared repository methods if the module supports multiple directories.

## 11. Group Membership Differs Between AD and OpenLDAP

### Active Directory

- Group entries typically use `member` holding member DNs.
- User entries expose `memberOf` for group backlinks within AD semantics.
- `memberOf` excludes the user's primary group; the primary group is tracked via `primaryGroupID`.
- Nested group membership must follow AD semantics, optionally using the in-chain matching rule where supported.
- Group scope/type (global, universal, domain local; security/distribution) affects how membership applies.

### OpenLDAP

- May use `groupOfNames` with `member`, or `groupOfUniqueNames` with `uniqueMember`.
- `memberOf` is not guaranteed by default in every configuration. OpenLDAP provides the `memberof` overlay to maintain backlinks when memberships change.
- `memberOf` from the overlay may be an operational attribute requiring explicit inclusion in the search attribute list.
- The overlay works only when loaded and configured on the relevant database.

### Tests Must Distinguish Direct and Nested Membership

Fixtures should include:

- A user directly inside Group A.
- Group A as a member of Group B.
- A user belonging to a primary group (when testing AD DS).
- A user belonging to zero groups.
- Entries deleted or renamed while still referenced.

Never assert that `memberOf` returns all effective groups identically across both servers. Decide whether business rules require direct membership or transitive membership, and implement the matching strategy.

## 12. Testing the `memberOf` Overlay on OpenLDAP

OpenLDAP documentation notes that the `memberof` overlay updates the backlink attribute when a group's membership attribute (usually `member`) changes. This configuration does not appear automatically simply because the server is OpenLDAP.

In integration tests:

1. Verify the overlay is loaded on the test database.
2. Create a `groupOfNames` entry with `member`.
3. Create a user entry.
4. Add the user DN to the group.
5. Search the user requesting the `memberOf` attribute.
6. Remove or change membership.
7. Search again and verify the backlink updated.
8. Run the test with a bind identity carrying realistic ACLs.

If the overlay is not installed, the test should report the missing prerequisite or conditionally skip the suite—never alter application code to assume the server always has the overlay.

## 13. Account State Differs Between AD and OpenLDAP

There is no single portable LDAP attribute representing full account state across all directories.

### Active Directory

Common attributes include:

- `userAccountControl`: bitmask of account flags, including account disabled and others.
- `lockoutTime`: timestamp when lockout occurred.
- `msDS-User-Account-Control-Computed`: computed bits such as lockout/password expired in AD DS per server semantics.
- `pwdLastSet`, `accountExpires`, `badPwdCount`, and related policy attributes.

Never read `userAccountControl` as a simple enum. It is a bit field; account disabled is not the same as account locked. Lockout follows policy semantics and computed state rather than being inferred from a single raw attribute.

### OpenLDAP

With the Password Policy overlay, the server may expose operational attributes such as:

- `pwdAccountLockedTime`.
- `pwdChangedTime`.
- `pwdFailureTime`.
- `pwdReset`.
- `pwdGraceUseTime`.

Availability and behavior depend on the `ppolicy` overlay, active policies, and read permissions. Without `ppolicy`, these attributes may not exist at all.

### Designing an Adapter

Create an application-layer abstraction:

```java
public enum DirectoryFlag {
    TRUE,
    FALSE,
    UNKNOWN
}

public record DirectoryAccountState(
        DirectoryFlag enabled,
        DirectoryFlag locked,
        DirectoryFlag passwordExpired,
        DirectoryFlag mustChangePassword
) {}

public interface AccountStateReader {
    DirectoryAccountState readAccountState(String userDn);
}
```

Implement separate AD and OpenLDAP adapters. When a server does not expose enough data, return `UNKNOWN` or use an appropriate verification flow—never default missing fields to `false`.

Test each state with real fixtures or policies. For lockout and password expiration, distinguish persisted values from values computed at read time.

## 14. Password Attributes and Password Changes Are Not Portable

AD and OpenLDAP model passwords differently:

- OpenLDAP typically stores `userPassword` using a configured password scheme; the Password Policy overlay can enforce expiration, quality, and lockout.
- AD DS uses `unicodePwd` with strict secure-channel and encoding rules; changing passwords is not an ordinary `repository.save()`.
- Password updates may require the LDAP Password Modify extended operation or a supported vendor-specific mechanism.
- ACLs, TLS, and server policy determine whether the operation is permitted.

Never read password hashes to authenticate manually. Never log passwords or bind credentials. Never write tests assuming a plain password attribute update works identically on both servers.

Isolate password changes behind an adapter with an explicit contract and test against the target directory. Test failure cases including invalid TLS, missing permissions, password policy rejections, and wrong old credentials.

## 15. Binary Identity: `objectGUID`, `objectSid`, and `entryUUID`

Never assume directory identity attributes are always Strings:

| Attribute | Common Directory | Type / Meaning |
|---|---|---|
| `objectGUID` | AD DS/AD LDS | 16-byte binary GUID |
| `objectSid` | AD DS security principals | Binary SID |
| `entryUUID` | OpenLDAP | Server/schema UUID |
| `entryCSN` | OpenLDAP replication metadata | CSN, not a general user ID |

AD `objectGUID` is binary; converting bytes to a UUID must respect GUID field byte ordering. Never use `new String(bytes)` or `UUID.nameUUIDFromBytes()` to interpret AD GUIDs.

Tests must:

- Read raw bytes and verify length/syntax.
- Convert through a verified adapter.
- Round-trip compare against vendor tool output.
- Never assume `entryUUID` shares the same representation or lifecycle as `objectGUID`.
- Never use DN as an immutable ID if entries can be renamed/moved.

If the business model needs a portable ID, map server-specific identities into a normalized internal type recording the source.

## 16. Multi-Valued Attributes and Range Retrieval in AD

An entry can hold thousands of values in an attribute like `member`. AD caps how many values return in one search response via the `MaxValRange` policy. To read all values, AD uses **range retrieval**.

For example, the client requests:

```text
member;range=0-1499
```

The server returns an attribute description like:

```text
member;range=0-1499
```

If more values remain, the client requests the next range. When the server returns a range ending in `*`, such as `member;range=1500-*`, that marks the final chunk. Actual returned ranges may differ from requested ranges based on server config limits.

Never assume a single `Attributes.get("member")` call in AD returns the entire membership list. OpenLDAP has different server behavior and size limits/overlays; never apply AD range syntax to OpenLDAP.

Build a capability-driven `MultiValueAttributeReader`. Test entries below, at, and above the range limit; inspect both returned attribute IDs and actual value counts. Never hardcode a constant like `1500` across all forests/servers.

## 17. Operational Attributes and Projections

Searches usually return only requested user attributes. Operational attributes may require explicit requests or separate read permissions.

For instance, OpenLDAP's `memberOf` overlay may expose `memberOf` as an operational attribute; if a mapper requests only `uid`, `cn`, `mail`, it will not appear even when backlinks exist.

Instead of wildcarding every attribute:

- Specify exact needed projections.
- Separate user attributes from operational attributes.
- Verify ACLs per attribute.
- Distinguish an attribute withheld by permissions from one that does not exist.
- Never map a missing attribute to a default value that alters business meaning.

In LDAP searches, `*` and `+` have distinct semantics: `*` requests user attributes; `+` requests operational attributes where supported by the server. Test server and JNDI provider behavior before relying on them.

## 18. Differing DNs, Naming Contexts, and Search Bases

An application might configure base DN:

```text
ou=people,dc=example,dc=org
```

Yet AD DS has multiple naming contexts such as Domain, Configuration, and Schema. OpenLDAP uses suffixes/databases configured in `slapd`. A DN existing on server A may lie outside server B's naming context.

Common errors:

- Using domain A's base DN when connecting to domain B's DC.
- Using `defaultNamingContext` when searching an AD LDS application partition.
- Querying the Global Catalog expecting every attribute to be present; GC holds only a partial attribute set for certain naming contexts.
- Hardcoding OU paths in tests and running them against environments with different OUs.
- Concatenating DNs from inputs containing commas or special characters.
- Confusing a `ContextSource` relative base with an absolute DN.

Tests must verify actual base DNs, naming contexts, search scopes, and behavior when the base does not exist or cannot be read.

## 19. Referrals and Topology

AD may return referrals when searches touch another naming context/domain or when the client hits a suboptimal endpoint. OpenLDAP can also be configured with referrals or chaining/proxy backends.

Tests must verify:

- Whether referral chasing is enabled or disabled.
- Whether the client holds credentials valid for binding to referral targets.
- Whether the TLS truststore trusts the target's certificate.
- Whether the referral target shares the same security boundary.
- Whether there is any risk of sending credentials to an untrusted endpoint.
- How referral loops or unreachable targets are handled.

Never enable referral chasing globally without security review. If an application is authorized to read only one naming context, referrals must not widen access scope.

AD Global Catalog (GC) uses separate endpoints and attribute availability. When using GC, verify required attributes belong to the partial attribute set and search scope matches the intended forest/domain.

## 20. Paging, Sorting, and Server Limits

Both AD and OpenLDAP support the paged results control, yet capabilities, policy limits, and administration differ.

- Read `supportedControl` from RootDSE to confirm the server advertises the control OID.
- Verify real page sizes, server-side size limits, and cookie lifecycles.
- Keep the same connection when required by the Spring LDAP processor.
- Never assume `countLimit` equals paging.
- Never assume sort controls are supported or that servers return sorted results.
- Never treat an estimate as an exact total count.
- Test the final page, empty cookies, timeouts, cancellations, and directory mutations between pages.

AD enforces `MaxPageSize`/`MaxValRange` and other server policies. OpenLDAP enforces `sizelimit`, `timelimit`, per-identity limits, and config-dependent controls/overlays. Never hardcode defaults from one environment as application constants.

## 21. TLS and Bind Behavior Must Be Tested on Real Servers

A passing embedded LDAP test does not prove production TLS works. Against AD/OpenLDAP, verify:

- LDAPS or StartTLS is configured properly.
- The certificate chain is trusted.
- SAN/hostname matches the endpoint used by the application.
- The client does not disable hostname verification.
- Truststores in containers/CI match deployment configs.
- The server accepts the bind identity.
- Referral targets present valid certificates.
- SASL mechanisms are actually supported and configured.

AD commonly serves LDAP on 389 and LDAPS on 636; Global Catalog uses 3268/3269. OpenLDAP can configure StartTLS and/or LDAPS. These are common defaults, not a guarantee every organization uses default ports.

Test negative cases:

- Expired certificate.
- Untrusted certificate chain.
- Hostname mismatch.
- StartTLS rejected by server.
- Incompatible TLS protocol/cipher suite.
- Wrong service account password.
- Non-existent bind DN.
- Empty password sent unintentionally.

With simple bind, never send an empty password. RFC 4513 defines unauthenticated simple bind behavior; applications should reject empty credentials before calling LDAP so unauthenticated binds are never mistaken for successful authentication.

## 22. Testing ACLs with the Exact Service Account

Many integration tests run as root DN or Domain Admin, making every attribute readable. Production typically uses a least-privilege service account.

Provision test identities:

- A bind identity allowed only to search/read the employee OU.
- An identity permitted to read `uid`, `cn`, `mail` but denied sensitive attributes.
- An identity permitted to write specific attributes but denied DN renames.
- An identity denied access to other OUs.
- User bind identities for authentication if the app uses per-user binds.

Verify:

1. Searches succeed within the authorized base.
2. Searches outside the base fail or return no entries per server ACLs.
3. Withheld attributes are never mapped to fake defaults.
4. Unauthorized modifies/deletes return appropriate errors.
5. Never fall back to root bind when the service account is denied.
6. Logs never record credentials or sensitive diagnostics.

When an application uses a shared read-only service account, LDAP ACLs see only that service account's identity. End-user authorization must be enforced at the application layer.

## 23. Designing Test Suites with Separate Adapters and Fixtures

Maintain a **logical fixture** describing domain data, and generate server-specific LDIFs from it:

```text
Logical fixture:
- person: uid=linh
- displayName: Linh Nguyen
- email: linh@example.org
- department: Engineering
- directGroup: Developers
- nestedGroup: Engineering
```

The OpenLDAP fixture can use `inetOrgPerson`, `groupOfNames`, `member`, and overlays if `memberOf` is required.

The AD fixture can use `user`, `group`, `sAMAccountName`, `userPrincipalName`, `member`, `memberOf`, and matching account flags.

Never try to force one verbatim LDIF file onto both servers. Server-specific mapping is part of what must be tested, not something to hide.

A test source layout organized by capability might look like:

```text
src/test/
  java/
    unit/
    ldap-common/
    ldap-openldap/
    ldap-ad/
  resources/
    ldap/
      common/
      openldap/
      ad-ds/
      ad-lds/
```

This layout is only a suggestion; adapt naming conventions to your current build. The goal is making it obvious from a test's location which server and capability it requires.

## 24. Using `@DataLdapTest` Appropriately

Spring Boot provides `@DataLdapTest` to configure an LDAP test slice: it can start an embedded LDAP server when matching dependencies exist, configure `LdapTemplate`, and scan ODM `@Entry` classes and repositories.

This is useful for:

- Checking basic mappings.
- Checking repository query methods.
- Checking CRUD against a test schema.
- Checking service query builders against a small directory.

However, embedded LDAP does not turn into real AD or OpenLDAP. When tests need a real server, disable embedded auto-configuration and supply `ContextSource`/connection properties pointing to the test server.

Separate test configurations by profile or test class:

```properties
# application-test-openldap.properties
spring.ldap.urls=ldaps://openldap-test.example:636
spring.ldap.base=dc=example,dc=org
spring.ldap.username=cn=app-reader,ou=service,dc=example,dc=org
```

```properties
# application-test-ad.properties
spring.ldap.urls=ldaps://ad-test.example:636
spring.ldap.base=DC=example,DC=org
spring.ldap.username=CN=app-reader,OU=Service Accounts,DC=example,DC=org
```

These are illustrative snippets; property names and bind formats depend on your Spring Boot/Spring LDAP version, and secrets must come from a test secret manager or environment—never commit passwords to the repository.

## 25. Minimum Compatibility Matrix

Before releasing, maintain an explicit matrix:

| Behavior | Embedded LDAP | Real OpenLDAP | Real AD DS/AD LDS |
|---|---|---|---|
| ODM DN mapping | Yes | Yes | Yes |
| Schema required attributes | Per embedded schema | Per loaded schema | Per Microsoft/extension schema |
| Query filters | Basic filters | Real matching rules/config | AD-specific attributes/OIDs |
| Group membership | Simple fixture | Group schema/overlays | `member`, `memberOf`, primary/nested groups |
| Account state | Usually mocked | `ppolicy` if configured | UAC/computed attributes |
| Binary IDs | Fixture-dependent | `entryUUID` | `objectGUID`, `objectSid` |
| Large multi-value | Typically small | Per limits | Range retrieval may be required |
| Paging | Embedded-dependent | Real controls/config | Controls and `MaxPageSize` |
| TLS | Often skipped | Real certificates | Real certificates and AD endpoints |
| Referrals | Rarely simulated fully | Configured referrals | Naming context/domain topology |
| ACLs | Often simplified | Real ACLs | DACLs/attribute permissions |
| Replication | Usually absent | Syncrepl/topology | Multi-DC/GC topology |

Never mark a column green if tests ran only on embedded LDAP.

## 26. Collecting Reproducible Diagnostics

When a test fails, capture non-secret details:

- Directory product and version.
- Logical endpoint alias and TLS mode.
- Normalized naming context/base DN.
- Search scope.
- Filter template with sensitive assertion values redacted.
- Requested attributes.
- Sent control OIDs.
- Bind identity alias/role, never passwords.
- Scrubbed LDAP result code and exception class.
- Relevant RootDSE capabilities.
- Test fixture ID and server profile.
- Timestamp and correlation ID.

Never record:

- Passwords or service account secrets.
- Raw bind requests containing credentials.
- Raw access tokens.
- Sensitive full DNs or user data unnecessarily.
- Full directory entries.
- Unscrubbed diagnostic strings exposing DNs/hostnames/usernames.

Diagnostics must suffice to distinguish schema errors, ACL denials, unsupported controls, invalid credentials, referrals, and network/TLS failures.

## 27. Diagnostic Workflow When Embedded Passes but Real Server Fails

Proceed in order:

1. **Verify the endpoint:** product, version, AD DS/AD LDS, OpenLDAP, TLS, and naming context.
2. **Read RootDSE:** verify base contexts, controls, and required SASL mechanisms.
3. **Verify Bind:** identical identity/secret policy and TLS; never test as admin if production runs a service account.
4. **Run manual search:** identical base, scope, filter, and attribute projection via `ldapsearch` or vendor tools.
5. **Inspect schema:** `objectClass`, required attributes, syntax, matching rules, and overlays.
6. **Inspect ACLs:** per OU and per attribute.
7. **Inspect server-specific behavior:** groups, account state, range retrieval, paging, referrals.
8. **Compare JNDI/provider config:** referrals, timeouts, pooling, TLS, and controls.
9. **Narrow the test:** one entry, one filter, one operation.
10. **Add a regression test:** run against the exact product/version that failed.

Never tweak filters by guesswork before establishing whether the failure stems from schema, ACLs, or search base.

## 28. Common Failures and Resolutions

| Symptom | Possible Cause | What to Check |
|---|---|---|
| `objectClass=inetOrgPerson` finds no AD users | AD uses different `objectClass`/schema | Use AD adapter filter such as `objectCategory` + `user` per schema |
| `memberOf` empty on OpenLDAP | Overlay disabled or operational attribute unrequested | Check `memberof` overlay and attribute projection |
| `memberOf` misses primary group in AD | AD semantics exclude primary group | Read `primaryGroupID` |
| Nested groups not found | Query checks direct membership only | Verify in-chain rule or expansion strategy |
| `member` missing values in AD | Range retrieval | Check `member;range=...` attribute descriptions |
| Search returns `sizeLimitExceeded` | Broad search or server limit | Base/filter/indexes/paging |
| Paged cookie fails to continue | New connection or expired cookie | Pin connection and cookie sequence |
| AD OID filter fails on OpenLDAP | Vendor-specific matching rule | Use server-specific adapter |
| Modify fails with `constraintViolation` | Schema MUST/MAY or syntax | Inspect schema and required attributes |
| Modify fails with `insufficientAccessRights` | Service account lacks ACL | Check operation/attribute permissions |
| TLS handshake fails | Trust chain, SAN, protocol, or endpoint | Check certificate and hostname verification |
| Referral loop/timeout | Topology or referral chasing | Check referral targets and credentials |
| Wrong GUID mapping | Binary byte order handled as text | Write binary adapter with round-trip tests |
| Password update rejected | AD/OpenLDAP password semantics differ | Use server-specific password-change adapter |
| Test passes as admin, fails in prod | Test ACLs differed from runtime | Run with realistic service account |

## 29. Practice Exercise

An employee management application uses Spring Data LDAP and claims support for both OpenLDAP and AD DS. Embedded tests are green, yet production exhibits failures: users can be found, group memberships are missing, and users in many groups return truncated results.

Build a compatibility suite:

1. Create a logical fixture with one user, two direct groups, one nested group, and one very large group.
2. Create separate LDIFs/seeds for OpenLDAP and AD DS.
3. For OpenLDAP, enable the `memberof` overlay if backlinks are needed; test explicit attribute requests.
4. For AD, verify `memberOf`, `primaryGroupID`, and nested membership semantics.
5. Add a range retrieval test for `member` exceeding the server's configured threshold.
6. Test server-specific user filters matching each schema.
7. Read RootDSE and record product/version/capabilities in the test report.
8. Run with a service account matching production ACLs.
9. Verify paging controls, TLS, and referrals.
10. Verify binary identity mapping (`objectGUID`/`entryUUID`).
11. Verify the account-state adapter per server.
12. Add regression tests for every discovered discrepancy.

**Self-assessment questions:**

- Why does a green `@DataLdapTest` not prove AD compatibility?
- Why is `objectClass=inetOrgPerson` not a portable user filter?
- Why does `memberOf` in OpenLDAP depend on an overlay?
- Why does AD `memberOf` exclude the primary group?
- When does AD range retrieval cause a multi-valued attribute to return incomplete values?
- Why can `objectGUID` not be mapped with `new String(byte[])`?
- Why must realistic service accounts be used in integration tests?
- Why is RootDSE `supportedControl` helpful before testing paging?
- Why do AD DS, AD LDS, and OpenLDAP require separate fixtures?

## 30. Pre-Release Checklist

- [ ] Documented supported directory products, versions, roles, and topologies.
- [ ] Separated unit, embedded, OpenLDAP, and AD compatibility tests.
- [ ] Verified RootDSE, naming contexts, and controls.
- [ ] Built fixtures tailored to each server's schema.
- [ ] Verified user/group filters on real servers.
- [ ] Tested filter escaping and DN escaping separately.
- [ ] Isolated vendor-specific matching rules inside adapters.
- [ ] Explicitly tested direct, nested, and primary group memberships.
- [ ] Verified OpenLDAP `memberof` overlay if required.
- [ ] Handled AD `memberOf` and `primaryGroupID` accurately.
- [ ] Account-state adapter makes no assumptions about portable attributes.
- [ ] Password updates separated per server semantics.
- [ ] Binary identities mapped and round-trip tested.
- [ ] AD multi-valued range retrieval tested if needed.
- [ ] Operational attributes and projections verified.
- [ ] Base DN, naming context, and Global Catalog behavior tested.
- [ ] Referral chasing configured and tested safely.
- [ ] Paging, size/time limits, and server controls verified.
- [ ] TLS certificates/hostnames and bind identities tested.
- [ ] ACL tests run with production-like service accounts.
- [ ] Diagnostics scrubbed to exclude unnecessary secrets and PII.
- [ ] Regression suite executed on target product/version prior to release.

### References

- [Spring Boot — Auto-configured Data LDAP Tests](https://docs.spring.io/spring-boot/4.1/reference/testing/spring-boot-applications.html) — `@DataLdapTest`, embedded LDAP, and switching to a real LDAP server.
- [Microsoft Learn — objectCategory vs. objectClass](https://learn.microsoft.com/en-us/windows/win32/adsi/objectcategory-vs--objectclass) — semantics and type matching in Active Directory.
- [Microsoft Learn — Search Filter Syntax](https://learn.microsoft.com/en-us/windows/win32/adsi/search-filter-syntax) — matching rule OIDs, bitwise filters, and in-chain membership.
- [Microsoft Open Specifications — LDAP Matching Rules](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-adts/4e638665-f466-4597-93c4-12f2ebfabab5) — matching rules supported by AD version.
- [Microsoft Open Specifications — Range Retrieval of Attribute Values](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-adts/e27b48db-6f82-44cd-9038-2e54f790cc1f) — reading multi-valued attributes in ranges.
- [Microsoft Open Specifications — memberOf](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-ada2/cc24555b-61c7-49a2-9748-167b8ce5a512) — primary group is not reflected in `memberOf`.
- [Microsoft Learn — RootDSE](https://learn.microsoft.com/en-us/windows/win32/adsi/rootdse) — directory server naming contexts and capabilities.
- [OpenLDAP Administrator's Guide — Overlays](https://www.openldap.org/doc/admin24/overlays.html) — `memberof`, proxy cache, and overlay behavior.
- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511) — LDAP operations, search, controls, and result codes.
- [RFC 4514 — LDAP: String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514) — DN string escaping.
- [RFC 4515 — LDAP: String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515) — filter assertion escaping.

**Conclusion:** Embedded LDAP is a fast test tier for basic mappings and queries. AD/OpenLDAP compatibility is proven only when tests run against the real server, schema, overlays, ACLs, TLS, and topology. Inspect RootDSE, maintain per-server fixtures, build adapters for product-specific attributes/matching rules, test groups/accounts/ranges/paging, and run with realistic service accounts. When test reports specify exact product/version and capabilities, environment discrepancies become straightforward to reproduce and resolve.
