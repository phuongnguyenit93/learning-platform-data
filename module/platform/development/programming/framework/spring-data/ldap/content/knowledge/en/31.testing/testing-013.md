# Verifying Behavior on Production-Like Servers

An LDAP test can pass on an embedded server and still fail when deployed against a real directory. The cause usually lies in differences between the two servers: schemas, matching rules, ACLs, TLS, referrals, Search limits, password policies, overlays, or replication topologies.

With Spring Data LDAP, repositories and `LdapTemplate` issue LDAP operations via JNDI/Spring LDAP. The application sees results shaped by the server's processing and the permissions granted to its Bind identity. Therefore, high-value tests must run against a server matching the product family, version, schema, and policies close to production. Embedded LDAP remains useful for unit tests and basic mapping checks, yet cannot represent every semantic of OpenLDAP, Active Directory, or commercial directory services.

This lesson belongs to the **Testing** chapter of the **SPRING_DATA_LDAP** module. We will define the required level of parity, build a reproducible test directory, configure Spring Boot against dynamic endpoints, test schema/ACLs/TLS/referrals/limits, evaluate OpenLDAP vs. Active Directory differences, simulate replication, and structure a safe pipeline.

> **Principle:** "Production-like" means reproducing characteristics that can change application behavior. Use synthetic data and isolated directories; never run write/delete tests against real production.

## 1. Learning Objectives

After this lesson, you can:

1. Explain why embedded LDAP tests are insufficient to prove production compatibility.
2. Build a parity matrix covering server version, schema, ACLs, TLS, referrals, and server limits.
3. Choose the right test type: unit, embedded, container integration, staging acceptance, and read-only smoke test.
4. Stand up a test LDAP server from a version- and config-pinned image/build.
5. Load schemas, naming contexts, service accounts, ACLs, and fixtures in a controlled order.
6. Configure Spring Boot with dynamic endpoints/ports via `@DynamicPropertySource`.
7. Test repositories, `LdapTemplate`, DNs, `objectClass`, and attribute mapping on the target server.
8. Catch differences in case matching, uniqueness, group schemas, and filter behavior.
9. Test Bind identities and real Read/Add/Modify/Delete permissions.
10. Test LDAPS/StartTLS, certificate chains, hostname verification, and truststores.
11. Test referrals, paging, sorting, size/time limits, and partial results.
12. Distinguish single-node testing from replication-topology testing.
13. Manage fixtures, test isolation, cleanup, and parallel execution.
14. Design a reproducible test pipeline that never depends on production data or real credentials.

## 2. Why Do We Need a Production-Like Server?

The LDAP protocol standardizes requests and responses, yet each directory server has its own schemas, matching rules, ACL models, extensions, overlays, and operational settings. The exact same SearchRequest can yield different results when:
- Attributes have different matching rules.
- Schemas allow or reject an entry.
- The Bind identity holds different permissions.
- The server enforces different size/time limits.
- Referrals are returned or chased automatically.
- Paging/sort/assertion controls are unsupported or restricted.
- Password policies enforce custom rules.
- Overlays or plugins intercept a Modify operation.
- Clients read from a replica that has not received recent writes yet.

A test verifying only that code invoked the right method does not prove a real server accepts the operation.

### 2.1. Embedded Tests and Production-Like Tests Answer Different Questions

| Environment type | Suited for verifying | Does not prove |
| --- | --- | --- |
| Mock repository / `LdapTemplate` | Logic branches, exception handling, unit-level mapping | LDAP protocol, schemas, ACLs, and server behavior |
| Embedded LDAP | Basic DNs, Bind/Search/Add/Modify/Delete, fast ODM mapping | Exact behavior of the production product/version |
| Same-family server container | Schemas, ACLs, controls, TLS, and behavior of the packaged build | Unmodeled replication/topology or infrastructure policies |
| Dedicated integration environment | Connectivity, networking, certificates, service accounts, referrals, replicas | Does not automatically prove every production state |
| Staging acceptance | Deployment config, secret injection, routing, near-production policies | Does not automatically prove every production state |
| Read-only production smoke test | Approved minimal DNS/TLS/Bind/Search check | Must never be used for destructive writes or fault injection |

Embedded servers remain valuable: fast startup, isolated tests, and quick feedback. Use them at the right layer, then supplement with contract/integration tests on real servers.

### 2.2. Selecting Parity Depth by Risk

Not every test needs the full production topology. For example:
- `@Entry`/`@Attribute` mapping tests can run embedded.
- ACL tests need a server with production-equivalent ACL models and rules.
- Password policy tests need the exact directory product/config.
- Referral tests need at least two naming contexts/servers and routing.
- Replication tests need a multi-node topology.
- TLS tests need real certificate chains and hostname verification.
- Paging tests need matching controls and server policies.

Set parity requirements before writing tests so you avoid a green suite that misses critical risks.

## 3. Building a Production Parity Matrix

Start by documenting every attribute that affects application behavior. Verify these details with operations/LDAP administrators rather than guessing from URLs or server names.

| Parity dimension | What to align | Why it matters |
| --- | --- | --- |
| Server family | OpenLDAP, Active Directory, 389 Directory Server, or deployed product | Schemas, ACLs, extensions, and semantics differ |
| Server version/build | Major/minor/patch, vendor build, hotfixes | Bug fixes and defaults can shift |
| Schema | Core schema, custom schema, `objectClass`, attribute syntax | Entries that Add/Modify cleanly in tests may fail in production |
| Naming context | Base DN, OUs, naming contexts | Search base and DN resolution |
| Matching rules | Case-ignore/exact, substring, ordering, equality | Filters may match more or fewer entries |
| ACL | Bind identities, entry/attribute/subtree permissions | Searches may miss attributes or writes may be denied |
| Authentication | Simple Bind, SASL, Kerberos, service account policies | Authentication mechanics and credential lifecycles |
| TLS | LDAPS/StartTLS, CA, SAN, protocol/cipher policies | Plaintext test connections miss trust errors |
| Referral | Referral URLs, chase policy, credential forwarding | Searches may return partial results or hit another server |
| Search controls | Paging, sort, assertion, ManageDsaIT if used | Server may lack support or restrict controls |
| Limits | Size/time/admin limits, connection limits | Results may be partial or operations rejected |
| Password policy | Complexity, expiry, lockout, password modify extension | Password tests may pass locally yet fail in production |
| Overlay/plugin | Referential integrity, `memberOf`, uniqueness, audit | Server-side side effects mutate data |
| Replication | Single node, multi-master, provider/consumer, read routing | Read-after-write may lag or hit another node |
| Network | DNS, firewall, proxy, latency, MTU | Timeouts and referral behavior |
| Pooling | Pool size, validation, idle timeout | Stale connections and concurrency bounds |

### 3.1. Recording Exact Versions

Avoid writing generic "OpenLDAP" or "AD". Record:
- Product and exact version/build confirmed by administrators.
- Image digest or package build used in integration tests.
- Schema bundle/version.
- ACL/config bundle commit.
- TLS CA/certificate profile.
- Server control/limit configuration.
- Test fixture version.

If production runs multiple versions during a rolling upgrade, test both during the transition or define the compatibility floor version.

### 3.2. Never Copy Production Data to Achieve Parity

Parity means server/configuration parity, not copying real people's data. Use synthetic UIDs/emails/names, DNs in an isolated test naming context, test passwords generated at runtime, fake groups and memberships, custom attributes free of personal data, and reviewed config snapshots stripped of secrets.

Never commit production LDIF dumps into Git or test artifacts. If you need representative scale/shape, generate a synthetic dataset with matching data types, cardinality, and relationships.

## 4. Designing a Test Pyramid for Spring Data LDAP

A practical pipeline spans multiple tiers:

~~~mermaid
flowchart TD
    A["Unit tests: query/service logic"] --> B["Embedded LDAP: ODM and basic operations"]
    B --> C["Same-family container: schema, ACL, controls"]
    C --> D["Dedicated integration: TLS, network, referral, topology"]
    D --> E["Staging acceptance: deployed config and identity"]
    E --> F["Approved read-only production smoke"]
~~~

### 4.1. Unit Tests

Verify the service selects the right base/scope/filter, input validation, DTO mapping, exception translation, and saga/journal logic. Mocks should not over-simulate server semantics. When mocks return whatever you wish, tests can hide real server failures.

### 4.2. Embedded LDAP

Fast verification for:
- `@Entry`, `@Id`, `@Attribute`.
- DN building/parsing.
- Basic Bind/Search.
- Add/Modify/Delete.
- Filter escaping on baseline cases.

Treat the embedded server as its own implementation. Never use passing embedded tests to conclude production ACLs, TLS, referrals, matching rules, or password policies are right.

### 4.3. Same-Family Container

This is the primary contract/integration tier:
- Use the target server family and version/build.
- Load versioned schemas/configurations.
- Provision near-production Bind identities and ACLs.
- Use synthetic LDIF fixtures.
- Run repository and `LdapTemplate` tests under the exact application identity.
- Tear down containers after tests.

For Active Directory, an OpenLDAP container cannot replace a domain controller. You may need a dedicated AD test domain or an IAM-managed lab environment.

### 4.4. Dedicated Integration / Staging

Use when testing TLS certificates and hostnames over real networks, DNS/firewall/routing, cross-context referrals, replication and read-after-write behavior, connection pools under real latency, password policies, and secret managers/workload identities.

Staging requires synthetic data and production-like access policies. Never let a test harness fall back to production when an endpoint variable is missing.

## 5. Standing Up a Reproducible Test LDAP Server

A production-like test environment must come from versioned sources of truth:
- Server image/package version.
- Schema files.
- Server configuration.
- ACLs.
- Test TLS certificates.
- Naming contexts.
- Service accounts.
- LDIF fixtures.
- Readiness checks.

Illustrative directory layout:

~~~text
src/test/
├── java/
│   └── com/example/directory/
│       ├── DirectoryRepositoryIT.java
│       ├── DirectoryAclIT.java
│       └── DirectoryTlsIT.java
└── resources/
    └── ldap/
        ├── openldap/
        │   ├── schema/
        │   ├── config/
        │   ├── acl/
        │   └── bootstrap/
        ├── fixtures/
        │   ├── 00-base.ldif
        │   ├── 10-service-accounts.ldif
        │   ├── 20-people.ldif
        │   └── 30-groups.ldif
        └── test-ca/
~~~

If production is AD, maintain a separate AD test set with AD schemas/OUs/ACLs. Avoid forcing one OpenLDAP LDIF across AD with runtime conditionals hiding differences.

### 5.1. Pinning Images or Packages

Never use the `latest` tag. Use a specific version, ideally an immutable digest managed by the pipeline.

Illustrative Docker Compose example:

~~~yaml
services:
  ldap-it:
    image: registry.example.test/directory/openldap:2.6.8-build3
    ports:
      - "127.0.0.1:1389:389"
      - "127.0.0.1:1636:636"
    volumes:
      - ./ldap/config:/etc/ldap-test/config:ro
      - ./ldap/schema:/etc/ldap-test/schema:ro
      - ./ldap/bootstrap:/etc/ldap-test/bootstrap:ro
      - ./ldap/test-ca:/etc/ldap-test/tls:ro
    healthcheck:
      test: ["CMD", "/opt/ldap-test/bin/healthcheck"]
      interval: 5s
      timeout: 3s
      retries: 20
~~~

`registry.example.test` and the container paths are placeholders for an internal image. Each LDAP image has its own way of mounting config, importing schemas, creating suffixes, and checking health; adapt to your chosen image's conventions. What matters is pinning the version and matching the production server family/build.

Do not publish LDAP ports on all CI host network interfaces when tests only need loopback. If CI uses an internal Docker network, avoid publishing ports to the host at all.

### 5.2. Bootstrap Order

A typical bootstrap sequence:

1. Start the server.
2. Wait for LDAP protocol readiness, not merely container process running.
3. Load required schemas.
4. Create naming context/base DN.
5. Create OUs for service accounts and fixtures.
6. Create reader/writer test accounts.
7. Apply ACLs.
8. Load people/group fixtures.
9. Verify Bind with each identity.
10. Run the test suite.

If schemas load after entries are imported, custom `objectClass`/attributes may be rejected. If ACLs apply before service accounts exist, bootstrap may need a separate bootstrap administrator; this credential exists strictly in the test harness and is never used by the application.

### 5.3. Readiness Means More Than an Open TCP Port

Open ports 389/636 do not prove the server finished loading schemas, naming contexts are ready, Bind identities exist, ACLs are active, TLS certificates are loaded, or fixture imports completed.

Health checks should execute a lightweight Bind/Search using a test account or scoped readiness probe. Tests must not start merely because the container state says `running`.

## 6. Configuring Spring Boot with Dynamic Endpoints

Never hardcode container ports. The test harness should supply the actual host/port after the container starts.

Example using Testcontainers `GenericContainer` wrapping a pre-configured image. Exact image and bootstrap scripts match the selected server:

~~~java
@Testcontainers
@SpringBootTest
@ActiveProfiles("it")
class DirectoryRepositoryIT {

    private static final String LDAP_IMAGE =
            System.getProperty("ldap.it.image");

    @Container
    static final GenericContainer<?> ldap =
            new GenericContainer<>(
                    DockerImageName.parse(LDAP_IMAGE))
                    .withExposedPorts(389)
                    .waitingFor(Wait.forListeningPort());

    @DynamicPropertySource
    static void ldapProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.ldap.urls", () ->
                "ldap://" + ldap.getHost() + ":"
                        + ldap.getMappedPort(389));
        registry.add("spring.ldap.base", () ->
                "dc=example,dc=org");
        registry.add("spring.ldap.username", () ->
                "cn=svc-app,ou=service,dc=example,dc=org");
        registry.add("spring.ldap.password", () ->
                "it-only-bind-secret");
    }

    @Autowired
    DirectoryPersonRepository repository;

    // Tests use fixtures created by the image/bootstrap before the context runs.
}
~~~

Required imports belong to JUnit 5, Testcontainers, Spring Boot Test, and Spring Data LDAP. `LDAP_IMAGE` must be supplied by the build pipeline with a pinned version/digest. `GenericContainer` here only waits for the port; in real projects, use a WaitStrategy/readiness probe testing LDAP Bind/Search to ensure bootstrap completed before the Spring context uses the directory.

The example assumes bootstrap already created `dc=example,dc=org`, service account `cn=svc-app,...`, ACLs, and fixtures. The password in the snippet is a test-only dummy secret. Never use it in staging or production.

### 6.1. TLS Tests Need Dedicated Configuration

Never downgrade `ldaps://` to `ldap://` just to make tests easier when production requires TLS. For LDAPS:
- Expose the test server's TLS port.
- Provide the test CA to the JVM truststore.
- Certificate SAN must match the hostname the client connects to.
- Keep hostname verification enabled.
- Test expired certificates and untrusted CAs in negative tests.
- Never use `TrustAllStrategy` or disable validation.

For StartTLS, test the proper order: StartTLS handshake followed by Bind. A plaintext LDAP connection before StartTLS completes can expose credentials if the client proceeds to Bind.

### 6.2. Keep Secrets Out of Test Reports

Never log LDAP passwords, Bind credentials, private key/truststore passwords, full environment dumps, or LDIFs containing secrets.

You can assert endpoints/profiles and Bind success without printing passwords. Test secrets should be generated per job and expire after the pipeline.

## 7. Fixtures and Isolation

Fixtures must reflect real schemas without carrying production data.

Example test naming context:

~~~text
dc=example,dc=org
├── ou=people
│   ├── uid=lan
│   ├── uid=minh
│   └── ou=engineering
│       └── uid=mai
├── ou=groups
│   └── cn=engineering
└── ou=service
    ├── cn=svc-app
    ├── cn=svc-reader
    └── cn=svc-writer
~~~

### 7.1. What Should Fixtures Verify?

- Parent entries exist before children.
- `objectClass` matches the schema.
- All required attributes are populated.
- DNs are encoded/parsed accurately.
- Group memberships reference existing DNs when required by schema/policy.
- Attributes have production-matching rules.
- Test markers cannot be confused with real data.
- Service accounts have the right ACLs after bootstrap.

If the production schema uses custom `objectClass` definitions, fixtures must load the same schema version or an administrator-approved compatibility schema.

### 7.2. Using an Isolated Namespace per Test

You can create a dedicated OU per test run:

~~~text
ou=run-20261126-8f2a,ou=tests,dc=example,dc=org
├── ou=people
└── ou=groups
~~~

UIDs can repeat across runs because base DNs differ. If the server forbids creating per-test OUs, use unique UID prefixes and clean up only created DNs.

Never let two parallel tests Add/Modify the same DN. When testing concurrency, explicitly coordinate two actors on a dedicated fixture rather than letting independent tests race accidentally.

### 7.3. Ownership-Based Cleanup

Each test tracks the DNs it created. Cleanup:
- Deletes children before parents.
- Removes group memberships/dependent entries per schema.
- Deletes only entries carrying the test run's marker/namespace.
- Never runs recursive deletes on a shared naming context.
- Fails loudly if cleanup is rejected by ACLs.
- For disposable containers, prefers destroying the entire container after the suite.

Never swallow cleanup errors. Leftover fixtures can cause later tests to pass falsely or fail flakily.

## 8. Testing ODM and Repositories on the Target Server

Repository tests must run with the exact `ContextSource`, `LdapTemplate`, Bind identity, and schema of the test server.

### 8.1. Sample Entity

~~~java
@Entry(objectClasses = {
        "top",
        "person",
        "organizationalPerson",
        "inetOrgPerson"
})
public class DirectoryPerson {

    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    @Attribute(name = "mail")
    private String email;

    // Constructors and accessors omitted.
}
~~~

### 8.2. Round-Trip Add/Lookup/Delete Test

~~~java
@SpringBootTest
class DirectoryPersonRoundTripIT {

    @Autowired
    DirectoryPersonRepository repository;

    @Test
    void addThenLookupMapsEntryOnTargetServer() {
        DirectoryPerson person = new DirectoryPerson();
        person.setDn(LdapNameBuilder.newInstance("ou=people")
                .add("uid", "it-lan-001").build());
        person.setUid("it-lan-001");
        person.setCommonName("Integration Test Lan");
        person.setSurname("Test");
        person.setEmail("it-lan-001@example.test");

        repository.save(person);

        Optional<DirectoryPerson> found =
                repository.findById(person.getDn());

        assertTrue(found.isPresent());
        assertEquals("it-lan-001", found.get().getUid());
        assertEquals("Integration Test Lan",
                found.get().getCommonName());

        repository.deleteById(person.getDn());
    }
}
~~~

This is an illustrative skeleton; the entity needs constructors/accessors and ID generation matching your project's repository model. Tests must run under the application's Bind identity. Never use an admin Bind for round-trip tests when the production app has restricted writer rights. Place cleanup in `@AfterEach` or a test fixture manager so entries are deleted even if assertions fail.

### 8.3. Testing Schema Rejections

Create an entry missing a `MUST` attribute or containing an unsupported `objectClass`. Expectations:
- The LDAP server rejects Add/Modify.
- The exception translates into the appropriate error.
- The journal records a confirmed rejection when the server returns an LDAP error response.
- Schema errors are never converted into empty Search results.

Do not hardcode a single schema error code across all servers if the suite targets multiple products. Assert error categories/diagnostics through the server adapter and record the product/version.

## 9. Testing Matching Rules and Filter Semantics

A filter can behave differently across servers if attribute syntaxes or matching rules differ.

Cases to include:
- Case-sensitive vs. case-insensitive UID comparisons.
- Equality on email.
- Substring/wildcard searches.
- Ordering `>=`/`<=` on attributes with suitable matching rules.
- Missing attributes.
- Multi-valued attributes.
- Unicode/diacritics if the app supports international names.
- Special filter character escaping.
- Attributes using `caseIgnoreMatch` vs. `caseExactMatch`.

Example test asserting schema-confirmed expectations:

~~~java
@Test
void equalitySearchUsesProductionMatchingRule() {
    LdapQuery query = query()
            .base("ou=people")
            .searchScope(SearchScope.SUBTREE)
            .where("uid").is("LAN");

    List<DirectoryPerson> result =
            repository.findAll(query);

    // Expectation must come from the target's schema/matching rules.
    assertEquals(expectedCaseMatchCount, result.size());
}
~~~

`expectedCaseMatchCount` is a per-server-profile fixture expectation, not a built-in variable. Never write a test expecting case-insensitive matching when production schema defines exact matching, or vice versa.

### 9.1. Testing LDAP Injection

Use inputs containing `*`, `(`, `)`, backslashes, and NUL. Contrast query builders/parameterized filters against raw string concatenation. Tests must prove inputs are handled as assertion values and cannot alter filter structure.

### 9.2. Testing Attribute Syntaxes

An attribute may be Directory String, Integer, DN, Generalized Time, or binary. Plain string tests can hide production schema requirements for other syntaxes.

Fixtures should include valid values, boundary values, invalid syntaxes, multi-values where schema allows, and DN references with escaped commas/plus signs where applicable.

## 10. Testing ACLs with Real Bind Identities

ACL tests require distinct separated identities:
- Reader.
- Writer.
- Compensator/admin automation if workflows require it.
- Bootstrap administrator strictly for setting up the test environment.

Never run the entire integration suite as an admin Bind DN; doing so lets tests pass even when production ACLs would deny the app.

### 10.1. Permission Matrix

| Test actor | Search/Read | Add | Modify | Delete |
| --- | --- | --- | --- | --- |
| Application reader | Yes within needed subtree | No | No | No |
| Application writer | Yes for needed fields | Yes within granted OU | Yes for granted attributes | Not by default |
| Compensator | Read snapshot/ownership | Only when restore is approved | Only attributes needing compensation | Only subtrees/entries owned by operation |
| Bootstrap admin | Setup only | Setup | Setup | Setup |

This matrix is illustrative; actual policies must match approved production permissions.

### 10.2. Positive and Negative Tests

Examples:
1. Reader can Search `ou=people`.
2. Reader cannot Modify `mail`.
3. Writer can Add users in `ou=people`.
4. Writer cannot Add into `ou=service`.
5. Writer can Modify `title` yet cannot change `userPassword`.
6. Writer cannot Delete users unless policy grants it.
7. Compensator deletes only entries carrying matching provisioning markers.
8. All identities are denied outside permitted subtrees.

Do not assert only that allowed operations succeed. Negative authorization tests matter just as much as positive tests.

### 10.3. Distinguishing API Authorization from LDAP ACLs

An API may authorize an operator to request a user reset, yet the LDAP Bind identity still needs specific permissions to execute it. Conversely, a Bind identity holding Delete rights does not mean every HTTP caller may trigger Delete.

Test both layers:
- Application authorization: who may invoke a use case.
- LDAP ACL: what the service identity may perform on the directory.

## 11. Testing TLS and Authentication

Production-like TLS tests must verify real handshakes, not just property configuration.

### 11.1. LDAPS

Verify:
- Server certificate is within validity period.
- Certificate chains to the trusted test CA.
- SAN matches the hostname the client connects to.
- JVM truststore contains the right CA.
- Hostname verification is enabled.
- Bind occurs only after the TLS handshake.
- Wrong CA or wrong hostname causes connection failure.

Never use a trust-all manager in integration tests. If tests accept every certificate unconditionally, they fail to catch production TLS misconfigurations.

### 11.2. StartTLS

If production uses StartTLS:
1. Connect over LDAP.
2. Execute the StartTLS extended operation.
3. Verify the certificate.
4. Bind only after TLS succeeds.
5. If StartTLS fails, close the connection; never fall back to plaintext unless production policy explicitly allows it.

Test both servers lacking StartTLS support and untrusted CAs.

### 11.3. Authentication Policies

For SASL/Kerberos or mechanisms beyond Simple Bind:
- Use a dedicated test realm/domain.
- Verify tickets/keytabs are provisioned properly.
- Test clock skew.
- Verify service principals/SPNs.
- Never copy production keytabs.
- Test credential rotation and expiry in an isolated environment.

If the application only uses Simple Bind over LDAPS, do not conclude SASL tests are covered.

## 12. Testing Referrals and Multiple Naming Contexts

An LDAP server may return a referral when a Search touches another naming context. JNDI/Spring LDAP referral settings determine whether clients chase referrals, ignore them, or throw partial results.

Tests should determine:
- Which base/scope triggers referral URLs.
- Whether the client chases referrals.
- Whether credentials are forwarded to the referred server.
- Whether TLS trust covers the target server.
- Whether referral loops are prevented.
- Whether referrals yield partial results.
- Whether the application distinguishes partial results from empty results.

~~~mermaid
flowchart LR
    A["Application"] --> B["LDAP server A"]
    B -->|Search base in A| C["Search result"]
    B -->|Referral to naming context B| D["Referral policy"]
    D -->|Chase enabled| E["LDAP server B"]
    D -->|Ignore/throw| F["Partial or referral outcome"]
    E --> G["Combined result or error"]
~~~

### 12.1. Never Assume Credential Forwarding Is Safe

Chasing referrals opens connections to additional endpoints. Verify hostnames/ports are allowlisted, the referred server's TLS certificate is verified, whether Bind credentials are forwarded, whether the referral server shares the same trust boundary, and whether network policies permit that connection.

Never enable broad referral chasing just to make Search tests pass. Chase only necessary, managed referrals.

### 12.2. Testing Multiple Naming Contexts

Stand up at least two servers/contexts in a test topology or controlled integration environment. Configure real referrals and verify the application handles outcomes per policy. Mocking referral URLs in unit tests does not replace integration tests.

## 13. Testing Limits, Paging, and Controls

Production servers may enforce lower limits than embedded test servers.

### 13.1. Size and Time Limits

Test:
- Searches returning fewer entries than the size limit.
- Searches exceeding the size limit.
- Slow searches exceeding the time limit.
- Client count limits lower than server limits.
- Bind identities carrying custom limit policies.
- Whether partial results are swallowed by the framework or raised as exceptions.

Never treat partial lists as complete. Upper API layers should distinguish complete results, explicit empty results, limit-exceeded/partial results, and directory unavailable.

### 13.2. Paged Results Control

If the app uses RFC 2696:
- Verify the server supports paged results.
- Verify maximum page size.
- Verify cookies persist across requests.
- Never reuse cookies after the search context expires.
- Verify cookies bind to the same Bind identity/query.
- Close the paging sequence cleanly if required by client/server.
- Verify total entry counts across multiple pages.

A test server without paged results enabled cannot prove production paging works.

### 13.3. Server-Side Sorting and Assertions

When using server-side sort or Assertion Control, test that the control OID is supported by the server, critical/non-critical flags behave as intended, ACLs allow the operation, unsupported critical controls fail cleanly, false assertions leave entries untouched, and sort keys have appropriate matching rules.

Never assume all LDAP servers support identical controls or policies.

## 14. Testing Password Policies and Account Lifecycles

Passwords are where servers commonly diverge most sharply.

Differences include:
- Password syntax/complexity.
- Minimum age/history.
- Expiration.
- Lockout thresholds/durations.
- Admin password reset vs. user password change.
- Must-change-at-next-login.
- Password Modify Extended Operation.
- Account disabled/locked/expired states.
- Admin reset privileges vs. self-service password change privileges.

### 14.1. Use Dedicated Test Accounts

Never use real users' passwords. Provision disposable accounts and random passwords at runtime. Ensure passwords never appear in logs, LDIFs, test reports, or exception messages.

### 14.2. Negative Policy Tests

Test weak passwords, password reuse, expired passwords, and locked accounts per the test server's policy. Expected exception/error codes may vary by product; map them to domain errors in the adapter rather than coupling the business layer to server-specific error codes.

### 14.3. Account Disabling Has No Universal Semantics

Active Directory uses `userAccountControl`; OpenLDAP may rely on overlays/password policies or custom schemas/policies. Tests must verify real login attempts are rejected, not merely check that an attribute changed.

If production uses SSO or an authentication gateway, test the full authentication path or real adapter. A single LDAP attribute change does not prove a user cannot log in.

## 15. Testing Overlays, Plugins, and Uniqueness

Server-side extensions can alter operation outcomes:
- Referential integrity overlays update DN references when entries are Renamed/Deleted.
- `memberOf` overlays maintain group backlinks.
- Uniqueness overlays reject duplicate attributes.
- Audit overlays record events.
- Password policy modules enforce lockouts/expiry.
- Custom plugins inject defaults or validate attributes.

### 15.1. Testing Overlays as Part of Configuration

Record overlay versions/configs alongside the server image. Test:
- Adding a user then adding group membership.
- Renaming a user and checking references per policy.
- Deleting a user and checking whether group memberships are cleaned up.
- Adding duplicate emails/UIDs and verifying uniqueness enforcement.
- Password policy rejections and lockouts.
- Audit records appearing after writes.

Never assume production overlays are enabled in tests simply because the image shares the same family.

### 15.2. Never Let Overlays Hide Application Bugs

Even if an overlay automatically strips memberships when a user is deleted, application tests should still verify group state after compensation. Server-side behavior can vary by naming context or ACL.

## 16. Testing Replication and Consistency

A single container does not simulate replication. If production runs multi-master or provider/consumer replication, use a dedicated topology.

Scenarios:
- Write to node A, read immediately from node A.
- Write to node A, read from replica B.
- Replication lag.
- Replica unavailable.
- Conflicts from concurrent writes on two nodes.
- Failover mid-request.
- Referral/traffic routing to another node.
- Operational attribute/version differences.

### 16.1. Read-After-Write Must Be Endpoint-Aware

If Add succeeds on node A while Search routes to an unsynced replica B, tests may observe the entry as missing. That does not prove Add failed.

Journals should record which endpoint/node received the write if infrastructure exposes it. Reconciliation should read from an authoritative node or an endpoint with appropriate consistency guarantees. Never blindly retry Add simply because a replica has not converged yet.

### 16.2. Testing Eventual Consistency

Measure time from write commit until replicas observe the entry, membership sync delay, behavior when replica lag exceeds SLAs, behavior when a replica disconnects, and how the app surfaces pending states.

Never hardcode an arbitrary short timeout and treat any replication lag as a failure. Use SLAs/contracts agreed upon with the directory team.

### 16.3. Testing Concurrent Updates

Two writers updating the same entry can cause last-writer-wins or conflicts depending on the operation/server. Use Assertion Control/versions/preconditions when domain invariants require protection. Test with two independent connections, not just two threads sharing one Java object.

## 17. Testing Connection Pools and Network Failures

Production-like networking tests should simulate:
- Connect timeouts.
- Read timeouts.
- Server restarts.
- Stale pooled connections.
- TLS handshake failures.
- DNS resolution delays/failures.
- Unavailable referral endpoints.
- Connection limits reached.
- Network interruption after the server applied a write but before returning the response.

Write response loss tests are especially important: the client may not know whether LDAP applied the operation. That state must be `UNKNOWN` and recovery must reconcile.

Never convert every `CommunicationException` into "operation definitely failed". Preserve the cause chain, classify the outcome, and inspect actual state before retrying or compensating.

## 18. Comparing OpenLDAP and Active Directory in Tests

A contract test suite can run across multiple server profiles, with expectations split into shared and server-specific behaviors.

| Topic | Common in OpenLDAP | Common in Active Directory |
| --- | --- | --- |
| Person object | `inetOrgPerson` commonly when schema loaded | `user` per AD schema |
| Group object | `groupOfNames`, `groupOfUniqueNames`, or custom schema | `group` |
| Login attribute | `uid` commonly used | `sAMAccountName`/UPN |
| Account enablement | Password policy/overlay or custom schema | `userAccountControl` |
| ACLs | `olcAccess`/ACL config | AD security descriptors/ACLs |
| Membership | `member` depending on group schema | `member`, linked attribute semantics |
| Password policy | Overlay/policy module and server config | Domain password policy / fine-grained policy |
| Naming contexts | Configured directory suffix | Domain/Configuration/Schema naming contexts |
| Referrals | Referral config | Referrals and domain/forest topology |
| Controls/extensions | Depends on version/modules | Depends on AD DS version/policies |

This is a comparison guide, not a claim that every deployment uses defaults. Verify your organization's actual schemas and policies.

### 18.1. Separating Shared Contracts from Server-Specific Adapters

The shared contract can verify Bind with service identity, Search within permitted base, ODM mapping of stable attributes, escaped filter inputs, Add/Modify/Delete in test subtrees, and error translation into domain outcomes.

Adapter-specific tests verify custom `objectClass`/attributes, account disabling/password policies, ACL syntax/semantics, referrals and controls, and group membership behavior.

Never force one identical fixture across all directories when schemas differ. Aim for the same business contract backed by server-appropriate adapters and fixtures.

## 19. CI/CD Pipeline for Production-Like LDAP Tests

Recommended pipeline:

~~~mermaid
flowchart TD
    A["Compile and unit tests"] --> B["Embedded LDAP tests"]
    B --> C["Start pinned LDAP container"]
    C --> D["Bootstrap schema, base, ACL and fixtures"]
    D --> E["Wait for Bind/Search readiness"]
    E --> F["Repository and LdapTemplate integration tests"]
    F --> G["TLS, ACL, controls and failure tests"]
    G --> H["Destroy disposable environment"]
    H --> I["Dedicated staging acceptance"]
    I --> J["Approved read-only production smoke"]
~~~

### 19.1. Fast Feedback

Unit and embedded tests run on every commit for quick failure detection. Same-family container tests run in CI or pull requests as pipeline budgets allow. Staging acceptance runs before releases or on a defined cadence.

### 19.2. Pinning and Caching Images Safely

- Pin image digests/versions.
- Scan images under supply-chain security processes.
- Never use mutable `latest` tags.
- Cache images by digest.
- Record digests in test reports.
- Review image updates whenever production upgrades versions.

### 19.3. Storing Test Artifacts

You can store server version/build, image digest, schema/config revisions, test results and correlation IDs, redacted LDAP result codes, latency/limit metrics, and container logs scrubbed of secrets/PII.

Never store Bind passwords, private keys, LDIFs with real data, or full directory dumps.

### 19.4. Cleaning Up Environments Even When Tests Fail

Use Testcontainers/CI lifecycle hooks to destroy test containers, networks, and volumes. With dedicated shared servers, use isolated test namespaces and ownership-guarded cleanup jobs.

Never let a mid-run test failure leave permanent entries in a shared directory.

## 20. Safe Production Smoke Tests

Production smoke tests perform only approved operations, typically:
- DNS resolution of the endpoint.
- TLS handshake and certificate validation.
- Bind using a low-privilege health-check identity.
- Base Search on a defined health entry.
- Response time and availability checks.
- Naming context/rootDSE check if policy allows.

Never:
- Add or delete test users in production.
- Test weak passwords to trigger lockouts.
- Modify group memberships.
- Run fault injection or proxy response drops.
- Read bulk sensitive attributes.
- Use Domain Admin/`rootdn` for health checks.

Health-check accounts need only minimal permissions on one probe entry or subtree. Keep rate limits low and timeouts tight to avoid noticeable load.

## 21. Test Reports and Parity Evidence

Every integration test run should archive a manifest:

~~~yaml
testEnvironment:
  serverFamily: openldap
  serverVersion: "2.6.8"
  imageDigest: "sha256:..."
  schemaRevision: "directory-schema-17"
  aclRevision: "ldap-acl-9"
  fixtureRevision: "fixture-12"
  tlsProfile: "test-ca-v3"
  topology: single-node
  testRunId: "it-20261126-8f2a"
~~~

These values are illustrative. CI must record real metadata from the launched image/config. If server versions or schema revisions mismatch the compatibility matrix, the report must flag an environment mismatch instead of simply reporting green.

### 21.1. Result Classification

- **PASS:** test ran against an approved parity profile.
- **FAIL:** observed behavior diverged from expectations.
- **SKIPPED:** feature is excluded from this profile.
- **NOT_APPLICABLE:** server lacks the feature and application does not require it.
- **ENVIRONMENT_MISMATCH:** server/schema/ACL/TLS differed from declared configuration.
- **INCONCLUSIVE:** server unavailable, partial result, or test harness could not determine outcome.

Never collapse `SKIPPED` or `INCONCLUSIVE` into `PASS`.

## 22. Common Mistakes When Aligning with Production

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Testing only embedded LDAP | Misses schema/ACL/server semantics | Add same-family integration tests |
| Using `latest` images | Uncontrolled test drift | Pin versions/digests |
| Substituting OpenLDAP for AD | Wrong schema/ACL/password behavior | Use an AD test domain for AD production |
| Comparing only product names | Misses patches, overlays, and configs | Record version/build/config revisions |
| Running tests as admin Bind | Masks missing app permissions | Test with realistic reader/writer identities |
| Testing with plaintext LDAP | Misses TLS/trust failures | Test LDAPS/StartTLS matching production |
| Ignoring referrals | Partial results or unintended credential forwarding | Build referral topology and test policies |
| Failing to simulate server limits | Partial searches treated as complete | Test size/time limits and error handling |
| Testing replication on a single node | Misses read-after-write lag | Stand up a multi-node topology |
| Reusing DNs across parallel tests | Races, duplicates, and broken cleanup | Use isolated namespaces / test run IDs |
| Importing fixtures before schemas | Entries rejected or mapped differently | Bootstrap schemas before fixtures |
| Cleaning up via recursive delete | Deletes entries outside test scope | Clean up by ownership and explicit DNs |
| Testing only positive ACLs | Misses overly broad permissions | Add negative authorization tests |
| Disabling hostname verification | False-green TLS tests | Verify real SANs/hostnames |
| Logging environment dumps | Leaks secrets | Redact and log metadata only |
| Running destructive tests on production | Corrupts real data | Test only on disposable/staging servers |
| Treating un-replicated read as failed Add | Duplicate retries or wrong compensation | Reconcile against authoritative node |
| Converting partial results to empty lists | Hides server errors | Distinguish empty, partial, and error |
| Omitting image/schema revisions | Failures become unreproducible | Archive parity manifests |

## 23. Pre-Release Checklist

| Item | Criterion |
| --- | --- |
| Server family/version | Matches compatibility target |
| Schema | Core/custom schemas at exact revision |
| Naming context | Base DN and OUs match |
| ACLs | Reader/writer/compensator tested independently |
| TLS | CA, chain, SAN, hostname verification |
| Authentication | Bind mechanism matches production |
| Referrals | Chase/ignore/error policies tested |
| Matching rules | Equality/substring/ordering verified |
| Search limits | Size/time/partial results tested |
| Controls | Paging/sort/assertion verified if used |
| Password policy | Negative/expiry/lockout tested if app manages passwords |
| Overlay/plugin | Enabled and revisions recorded in manifest |
| Replication | Topology/lag/failover tested if production uses replicas |
| Pool/network | Timeouts, stale connections, restarts, and lost responses |
| Fixtures | Synthetic, schema-valid, isolated |
| Cleanup | Ownership-guarded, no arbitrary recursive deletes |
| CI evidence | Image digest, schema/ACL revisions, report |
| Production smoke | Read-only, least privilege, approved |

## 24. Practice Exercises

**Exercise 1 — Parity matrix.** Compare production and integration servers on product/version, schema, base DN, ACLs, TLS, referrals, controls, and replication. Highlight dimensions not yet reproduced.

**Exercise 2 — Reproducible container.** Stand up an LDAP container matching production's family/version. Pin the image digest and bootstrap schemas/base/service accounts/ACLs and synthetic fixtures. Run tests twice on clean environments to confirm deterministic results.

**Exercise 3 — Repository contract.** Run identical `findOne`, `findAll`, Add, Modify, Rename, and Delete tests on embedded and same-family servers. Document differences instead of weakening assertions to force a pass.

**Exercise 4 — ACL matrix.** Use reader/writer/compensator identities. Verify both permitted operations and operations that must be denied.

**Exercise 5 — TLS.** Enable LDAPS with a test CA. Test valid CA, untrusted CA, mismatched hostname, and expired certificate without disabling hostname verification.

**Exercise 6 — Matching rules.** Create UIDs/emails differing by case and test equality/substring queries per production schema.

**Exercise 7 — Referrals.** Provision two naming contexts/servers, add a referral, and verify chase policy, TLS, credential forwarding, and partial results.

**Exercise 8 — Limits.** Configure low size/time limits. Confirm the app never treats partial lists as complete and APIs return proper errors.

**Exercise 9 — Replication lag.** Set up two nodes or an integration lab. Write to node A, read node B before/after replication; verify recovery does not blindly retry Add.

**Exercise 10 — Password policy.** Create a disposable test account and test non-compliant passwords, expiry, and lockouts. Never use production credentials.

**Exercise 11 — Network failure.** Drop responses after the server applies a write. Verify the journal transitions to `UNKNOWN` and reconciliation queries the authoritative node.

**Exercise 12 — Pipeline evidence.** Emit a parity manifest containing server version, image digest, schema/ACL/fixture revisions, TLS profile, topology, and test run ID.

## 25. Self-Assessment Questions

1. Why is embedded LDAP insufficient to prove production compatibility?
2. Which parity dimensions can alter Search results?
3. Why must server versions/builds be pinned?
4. How do schemas and ACLs affect Add/Modify?
5. Why must tests run under the application's Bind identity?
6. Why do reader tests need negative Modify/Delete assertions?
7. Why must TLS tests verify hostnames?
8. Should StartTLS occur before or after Bind?
9. Which servers can receive credentials when referral chasing is enabled?
10. How can size limits produce partial results?
11. Is count limit the same as paging?
12. Why can't a single node test replication?
13. When a replica has not seen an Add yet, why shouldn't you retry immediately?
14. How can a uniqueness overlay cause tests to diverge from an embedded server?
15. Why can't an OpenLDAP fixture be used verbatim on AD?
16. How do you test group memberships and last-member constraints?
17. Why do password policy tests require a real server or matching product?
18. What must Testcontainers readiness check beyond an open TCP port?
19. Why must fixtures be synthetic and placed in isolated namespaces?
20. What risks come with recursive cleanup?
21. When do you need staging acceptance in addition to container tests?
22. How should production smoke tests be constrained?
23. Which revisions belong in a parity manifest?
24. Why must `INCONCLUSIVE` never be reported as `PASS`?

**Key takeaway:** production-like testing must reproduce the exact server family/version, schemas, ACLs, TLS, referrals, controls, limits, and topology that affect your application. Embedded LDAP gives fast feedback, whereas same-family containers and dedicated integration environments validate target server semantics. Use synthetic fixtures, least-privilege Bind identities, isolated namespaces, and ownership-guarded cleanup; run production smoke tests strictly in approved read-only mode.

### References

- [Spring LDAP — Testing](https://docs.spring.io/spring-ldap/reference/testing.html): test support, embedded LDAP, and organizing Spring LDAP tests.
- [Spring LDAP — Configuration](https://docs.spring.io/spring-ldap/reference/configuration.html): `ContextSource`, pooling, and connection configuration.
- [Spring Data LDAP — Reference](https://docs.spring.io/spring-data/ldap/reference/): repositories and ODM.
- [Testcontainers for Java](https://java.testcontainers.org/): managing disposable containers in integration tests.
- [Testcontainers — JUnit 5 integration](https://java.testcontainers.org/test_framework_integration/junit_5/): container lifecycle with JUnit Jupiter.
- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511.html): Bind, Search, Modify, referrals, and LDAP result codes.
- [RFC 4512 — LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512.html): schemas, DNs, entries, and attributes.
- [RFC 4513 — LDAP Authentication Methods and Security Mechanisms](https://www.rfc-editor.org/rfc/rfc4513.html): authentication and transport security.
- [RFC 4515 — LDAP Search Filters](https://www.rfc-editor.org/rfc/rfc4515.html): filter syntax and escaping.
- [RFC 2696 — LDAP Control Extension for Simple Paged Results Manipulation](https://www.rfc-editor.org/rfc/rfc2696.html): paged results control.
- [RFC 4528 — LDAP Assertion Control](https://www.rfc-editor.org/rfc/rfc4528.html): conditional updates.
- [RFC 3062 — LDAP Password Modify Extended Operation](https://www.rfc-editor.org/rfc/rfc3062.html): password modify operation.
- [OpenLDAP Administrator's Guide](https://www.openldap.org/doc/admin26/): schemas, ACLs, overlays, replication, and administration.
- [Microsoft Learn — Active Directory Domain Services](https://learn.microsoft.com/en-us/windows-server/identity/ad-ds/active-directory-domain-services): AD DS schemas, directory partitions, security, and replication.
