# Organizing Environment-Specific Configuration and Managing Sample Data

A Spring Data LDAP application typically runs on developer workstations, integration test environments, staging, and production. Each environment has different LDAP endpoints, base DNs, Bind accounts, TLS trust, schemas, and data. If these values are scattered across Java code or kept in a single shared configuration file, the application could connect to the wrong directory, run with inappropriate permissions, or accidentally load demo data into production.

Spring Boot provides **externalized configuration** and **profiles** to separate configuration per environment. Spring LDAP uses properties such as `spring.ldap.urls`, `spring.ldap.base`, `spring.ldap.username`, and `spring.ldap.password` to establish connections. Sample data should be managed separately using LDIF or a tightly scoped fixture loader, reproducible in development/test directories and free of real personal data or real passwords.

This lesson belongs to the **Setup** chapter of the `SPRING_DATA_LDAP` module. We will build shared configuration, `local`/`test`/`prod` profiles, validated property binding, runtime secret injection, LDIF fixtures for `inetOrgPerson` and `groupOfNames`, safe fixture loading, data verification, and strict production isolation.

> **Principle:** profiles select configuration; secret stores provide credentials; the LDAP server and ACLs enforce actual permissions; fixtures may only be loaded into directories explicitly designated as development or test environments.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why endpoints, base DNs, and Bind credentials must vary across environments.
2. Use `application.yml` and `application-{profile}.yml` to structure Spring Boot configuration.
3. Activate profiles via `SPRING_PROFILES_ACTIVE` or runtime arguments.
4. Understand configuration source precedence and how environment variables override YAML.
5. Configure Spring LDAP via `spring.ldap.*` without hardcoding passwords.
6. Bind business configuration using `@ConfigurationProperties` and validate required values.
7. Separate local/test/prod configurations and guard sample data loading flags.
8. Author LDIF fixtures with valid DNs, `objectClass` values, required attributes, and group references.
9. Load sample data via `ldapadd` or a controlled fixture loader.
10. Design idempotent seeders that safely skip matching fixtures without overwriting non-fixture entries.
11. Clean up test data in proper order within scoped subtrees.
12. Test against isolated directories, verify TLS/ACL setups, and prevent accidental connections to production.

## 2. What Changes Across Environments?

Suppose the same directory application must connect to the following directories:

| Property | Local | Test | Production |
| --- | --- | --- | --- |
| LDAP URL | `ldap://localhost:1389` | Test container/service LDAP URL | `ldaps://ldap.corp.example:636` or approved endpoint |
| Base DN | `dc=example,dc=org` | Dedicated test suffix | Organization's real naming context |
| Bind DN | Restricted dev account | Test account | IAM-managed service account |
| Password | Uncommitted local secret | CI/test secret | Secret manager or workload identity if supported |
| TLS trust | Dedicated test CA | Test service CA | Internal CA / verified production certificate |
| Data | Mock accounts, mock groups | Reproducible fixtures | Real data, never demo seeds |
| ACL | Permissions sufficient for lab exercises | Restricted test permissions | Least privilege per function |
| Fixture seeding | Conditionally enabled | Enabled during test setup | **Always disabled** |

It is not only the URL that changes. If local uses `groupOfNames` while production uses Active Directory's own group schema, code and fixtures must account for schema differences; changing hostnames alone will not solve it.

### Three Configuration Layers to Separate

- **Connection configuration:** URLs, base DN, Bind DN, timeouts, referrals, TLS.
- **Business configuration:** people base, groups base, search policies, operation bounds.
- **Sample data:** test entries, test groups, member relationships, and cleanup targets.

Never embed sample data inside connection configuration files. Never let a single fixture flag turn production into a demo environment.

## 3. Spring Boot Profiles and Externalized Configuration

Spring Boot can load a shared configuration file alongside profile-specific files for active profiles:

~~~text
src/main/resources/
├── application.yml
├── application-local.yml
├── application-test.yml
└── application-prod.yml
~~~

- `application.yml` holds shared settings, default timeouts, and placeholders reading secrets from the environment.
- `application-local.yml` overrides the local directory's endpoint and base.
- `application-test.yml` points to an isolated LDAP instance created for integration tests.
- `application-prod.yml` references only secret/endpoint variable names supplied by production infrastructure.

When the `local` profile is active, Spring Boot loads the shared configuration and then applies the matching profile configuration. Profiles can be activated via:

~~~bash
SPRING_PROFILES_ACTIVE=local
~~~

Or:

~~~bash
java -jar learning-platform.jar --spring.profiles.active=local
~~~

In PowerShell:

~~~powershell
$env:SPRING_PROFILES_ACTIVE = "local"
java -jar .\learning-platform.jar
~~~

Deployment pipelines should select the profile matching the target environment. Never let a local profile become the default inside production artifacts.

### 3.1. Shared Configuration

`src/main/resources/application.yml`:

~~~yaml
spring:
  application:
    name: ldap-learning-platform

  ldap:
    urls: "${LDAP_URLS}"
    base: "${LDAP_BASE}"
    username: "${LDAP_BIND_DN}"
    password: "${LDAP_BIND_PASSWORD}"
    base-environment:
      "[com.sun.jndi.ldap.connect.timeout]": "2000"
      "[com.sun.jndi.ldap.read.timeout]": "5000"

app:
  directory:
    people-base: "${DIRECTORY_PEOPLE_BASE:ou=people}"
    groups-base: "${DIRECTORY_GROUPS_BASE:ou=groups}"
    fixtures-enabled: false
    allow-fixture-reset: false
~~~

The placeholders `LDAP_URLS`, `LDAP_BASE`, `LDAP_BIND_DN`, and `LDAP_BIND_PASSWORD` are supplied by the deployment environment. In local/test profiles, profile-specific files can override the shared connection values. Without a profile override and when required variables are missing, the application should fail at startup rather than silently connecting to an ambiguous default directory.

`base-environment` holds Spring LDAP's JNDI environment properties. Bracket notation preserves dots inside keys like `com.sun.jndi.ldap.*` when Spring Boot binds the map.

### 3.2. Local Configuration

`src/main/resources/application-local.yml`:

~~~yaml
spring:
  ldap:
    urls: ldap://localhost:1389
    base: dc=example,dc=org
    username: cn=svc-dev,ou=service,dc=example,dc=org
    password: "${LDAP_LOCAL_BIND_PASSWORD}"

app:
  directory:
    people-base: ou=people
    groups-base: ou=groups
    fixtures-enabled: true
    allow-fixture-reset: false
~~~

`LDAP_LOCAL_BIND_PASSWORD` must be supplied via a local secret or environment variable. Never put real passwords in committed YAML. Use a disposable local directory with a dedicated test account; never reuse production credentials on personal machines.

### 3.3. Test Configuration

`src/test/resources/application-test.yml`:

~~~yaml
spring:
  ldap:
    urls: "${LDAP_TEST_URL}"
    base: "${LDAP_TEST_BASE:dc=example,dc=org}"
    username: "${LDAP_TEST_BIND_DN}"
    password: "${LDAP_TEST_BIND_PASSWORD}"

app:
  directory:
    people-base: ou=people
    groups-base: ou=groups
    fixtures-enabled: false
    allow-fixture-reset: false
~~~

For test containers bound to random ports, supply `spring.ldap.urls` via `@DynamicPropertySource` rather than hardcoding a port. Fixtures should be imported during test setup once the directory is ready. Disable the application seeder if the test harness already manages data directly.

### 3.4. Production Configuration

`src/main/resources/application-prod.yml`:

~~~yaml
spring:
  ldap:
    urls: "${LDAP_PROD_URLS}"
    base: "${LDAP_PROD_BASE}"
    username: "${LDAP_PROD_BIND_DN}"
    password: "${LDAP_PROD_BIND_PASSWORD}"

app:
  directory:
    people-base: "${LDAP_PROD_PEOPLE_BASE}"
    groups-base: "${LDAP_PROD_GROUPS_BASE}"
    fixtures-enabled: false
    allow-fixture-reset: false
~~~

Production must never include demo fixtures or sample passwords. If a secret is missing, deployment should fail fast. Never add defaults like `admin`/`password` just so the application "keeps running."

### 3.5. Multi-Document YAML

Spring Boot also supports multiple documents in one file, activating documents with `spring.config.activate.on-profile`:

~~~yaml
spring:
  ldap:
    urls: ldap://localhost:1389
---
spring:
  config:
    activate:
      on-profile: local
  ldap:
    base: dc=example,dc=org
~~~

Pick one readable strategy. Separate `application-local.yml`/`application-test.yml`/`application-prod.yml` files are usually clearer when each environment differs across many properties. Never put `spring.profiles.active` or `spring.profiles.include` inside a profile-activated document; profile control properties must live in non-profile-specific configuration sources.

## 4. Configuration Precedence and Environment Variables

Spring Boot supports multiple configuration sources. In practice:

- Command-line arguments such as `--spring.ldap.base=...` have high precedence.
- Java system properties and OS environment variables can override Config Data files.
- Profile-specific configuration overrides shared configuration.
- Defaults in code or placeholder defaults have lower precedence than actual configuration sources.

The full precedence order includes additional sources such as `SPRING_APPLICATION_JSON`, test properties, command-line args, JNDI, and Config Data; consult the Spring Boot documentation for your exact version.

Example:

~~~bash
export SPRING_PROFILES_ACTIVE=local
export LDAP_LOCAL_BIND_PASSWORD='secret-from-local-vault'
~~~

With relaxed binding, `spring.ldap.username` can be mapped from the environment variable `SPRING_LDAP_USERNAME`. Custom names such as `app.directory.people-base` can be supplied via `APP_DIRECTORY_PEOPLE_BASE`.

**Never print environment variables to logs** when debugging. They may contain credentials or other secrets beyond LDAP.

### 4.1. Secrets from Environment Variables

Environment variables can be used in containers/CI, subject to safeguards:

- Restrict read access to the process environment.
- Never dump values into logs or diagnostic bundles.
- Never pass passwords on command lines, as they can appear in process lists or shell history.
- Never commit `.env` files containing secrets.
- Never share the same password across local, test, and production.
- Rotate credentials and maintain an application update workflow.

### 4.2. Secrets from Mounted Config Trees

Spring Boot supports config trees for reading secrets mounted as files by runtimes or secret managers:

~~~yaml
spring:
  config:
    import: "optional:configtree:/run/secrets/"
~~~

In a config tree, filenames map to property keys and file contents map to values. For example, a secret file mounted under the name matching `spring.ldap.password` can supply the password without storing it in YAML. Check your deployment platform's mounting layout and filenames.

`optional:` only allows the import location to be absent; if a password is required, validation or placeholders must still cause startup to fail when credentials are missing.

## 5. Binding Business Configuration with ConfigurationProperties

Do not scatter `@Value` annotations for individual properties across multiple services. Use `@ConfigurationProperties` to group the application's directory settings into one validated type.

`DirectoryProperties.java`:

~~~java
package com.example.directory.config;

import jakarta.validation.constraints.NotBlank;

import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "app.directory")
public record DirectoryProperties(
        @NotBlank String peopleBase,
        @NotBlank String groupsBase,
        boolean fixturesEnabled,
        boolean allowFixtureReset) {
}
~~~

Register scanning on the application class:

~~~java
@SpringBootApplication
@ConfigurationPropertiesScan
public class DirectoryApplication {
    public static void main(String[] args) {
        SpringApplication.run(DirectoryApplication.class, args);
    }
}
~~~

Validation requires `spring-boot-starter-validation` and Jakarta Validation matching your Spring Boot version. If the project lacks the validation starter, `@NotBlank` will not execute automatically.

### 5.1. Why Are Base DNs Critical Data?

`peopleBase` and `groupsBase` are DNs relative to `ContextSource.base` in this example:

~~~text
ContextSource.base = dc=example,dc=org
peopleBase         = ou=people
groupsBase         = ou=groups
~~~

When building DNs, the application must follow clear relative vs. full DN conventions. Never configure `peopleBase` as a full DN and then append it to ContextSource's base a second time.

### 5.2. Do Not Bind Secrets into Business Properties

`DirectoryProperties` holds only bases and fixture flags. Connection credentials are managed by Spring Boot LDAP auto-configuration via `spring.ldap.*`. This reduces places where secrets are stored or displayed and prevents accidentally logging business properties containing a password.

If the application manually defines multiple `LdapContextSource` beans, use separate configuration types per source, inject secrets appropriately, and apply explicit `@Qualifier` annotations on each template/repository.

## 6. Spring LDAP Auto-Configuration and ContextSource

When using the appropriate Spring Boot starter, Boot creates `ContextSource` and `LdapTemplate` from `spring.ldap.*` unless the application declares replacement beans.

Example injecting the template:

~~~java
@Service
public class PersonDirectoryReader {

    private final LdapTemplate ldapTemplate;

    public PersonDirectoryReader(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    // Search/lookup operations are implemented in the service.
}
~~~

Do not declare a custom `LdapContextSource` assuming all auto-configuration properties will automatically apply to it. When creating the bean manually, your Java config must explicitly set URL, base, Bind DN, password, timeouts, TLS, and referral policy.

### 6.1. When Are Multiple ContextSources Needed?

An application may separate:
- `directoryReaderContextSource` for Search/Lookup.
- `directoryWriterContextSource` for Add/Modify/Delete.
- `directoryAuthContextSource` for authenticating user identities.

Each source requires its own credentials and ACLs. Never mutate `userDn`/`password` on a singleton per HTTP request. Use `@Qualifier` on each `LdapTemplate` and bind repositories to the right template when multiple directory contexts exist.

### 6.2. TLS and Trust

With LDAPS or StartTLS:
- Use an approved TLS endpoint.
- Verify the certificate chain and hostname/SAN.
- Supply the truststore/CA via appropriate runtime configuration.
- Never disable certificate validation to bypass connection errors.
- Never fall back automatically from LDAPS to plaintext LDAP.
- Test certificates in CI/staging in a production-like manner.

Profiles only choose the endpoint and trust configuration. They do not make a connection secure by themselves.

## 7. Structure for Managing Sample Data

Keep fixtures separate from application configuration:

~~~text
src/
├── main/
│   └── resources/
│       └── application.yml
└── test/
    └── resources/
        ├── application-test.yml
        └── ldap/
            └── fixtures/
                ├── 00-people-and-groups-ou.ldif
                └── 10-sample-directory.ldif
~~~

Development fixtures can live in a dedicated directory if shared across a team, yet must be clearly marked as synthetic data for local/dev directories only. Never commit fixtures containing real employee records to source control.

### Fixture Rules

- Use recognizable synthetic UIDs, emails, names, and DNs.
- Never use partially masked production data without formal data approval.
- Never store real passwords in LDIF.
- Use a clear base DN isolated from production naming contexts.
- Create parent entries before child entries.
- Use objectClasses/attributes matching the server schema.
- Clearly define which entries belong to fixtures so cleanup never deletes non-fixture data.
- Version fixtures alongside code and review them when schemas change.
- Do not rely on Search return order to determine whether seeding completed.

## 8. Creating LDIF Fixtures for an OpenLDAP-Style Schema

The example uses a schema with `inetOrgPerson` and `groupOfNames`. This is an illustrative fixture for OpenLDAP or directories with matching schemas.

The two LDIF files below assume the naming context `dc=example,dc=org` **was already created when starting the test LDAP server**. They create only the two OUs and their child entries; if your test server does not yet have this suffix, provision the suffix first according to your server's setup. The `svc-fixture-loader` DN must also be provisioned with ACLs outside user fixtures—do not assume that account already exists.

`00-people-and-groups-ou.ldif`:

~~~ldif
dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people

dn: ou=groups,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: groups
~~~

`10-sample-directory.ldif`:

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
employeeNumber: TEST-1001

dn: uid=minh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: minh
cn: Tran Quang Minh
sn: Tran
mail: minh@example.org
employeeNumber: TEST-1002

dn: cn=engineering,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: engineering
member: uid=lan,ou=people,dc=example,dc=org
member: uid=minh,ou=people,dc=example,dc=org
~~~

`inetOrgPerson` inherits required attributes from `person` such as `cn` and `sn`. `groupOfNames` requires at least one `member` under the standard schema; the group fixture references the two existing user DNs.

### 8.1. Do Not Apply This Fixture Verbatim to Active Directory

Active Directory uses its own group schema, commonly `objectClass=group` and the `member` attribute. Do not assume AD accepts `groupOfNames` entries like OpenLDAP by default.

AD fixtures require:
- DNs matching AD's naming context.
- `objectClass` values matching the AD schema.
- Required attributes per group type and domain policy.
- A test account permitted to create entries and edit memberships.
- Group scope/type rules when creating groups with the AD schema.

If you need to support multiple server types, maintain separate fixture sets per directory family and corresponding integration tests.

## 9. Loading Fixtures with ldapadd

In disposable local/test directories, LDIFs can be imported using OpenLDAP command-line tools.

POSIX shell example:

~~~bash
ldapadd -x -H ldap://localhost:1389 -D "cn=svc-fixture-loader,ou=service,dc=example,dc=org" -W -f src/test/resources/ldap/fixtures/00-people-and-groups-ou.ldif

ldapadd -x -H ldap://localhost:1389 -D "cn=svc-fixture-loader,ou=service,dc=example,dc=org" -W -f src/test/resources/ldap/fixtures/10-sample-directory.ldif
~~~

`-W` prompts interactively for the password. Never place passwords on the command line. The fixture loader account should only have permissions under the test base—never use production rootdn or domain admin accounts.

Before importing:
1. Start the intended test LDAP instance.
2. Verify the endpoint and base DN.
3. Verify the schema supports the objectClasses/attributes in the LDIF.
4. Verify the Bind DN has Add permission in the test branch.
5. Import parent OUs before importing users and groups.

`ldapadd` is an Add operation. Re-running the same fixture on a directory that already has the entries usually returns `entryAlreadyExists`; it does not automatically synchronize or skip existing entries.

### 9.1. Verifying After Import

~~~bash
ldapsearch -LLL -x -H ldap://localhost:1389 -D "cn=svc-directory-reader,ou=service,dc=example,dc=org" -W -b "ou=people,dc=example,dc=org" "(objectClass=inetOrgPerson)" dn uid cn sn mail employeeNumber
~~~

Verify the group:

~~~bash
ldapsearch -LLL -x -H ldap://localhost:1389 -D "cn=svc-directory-reader,ou=service,dc=example,dc=org" -W -b "cn=engineering,ou=groups,dc=example,dc=org" -s base "(objectClass=groupOfNames)" dn cn member
~~~

Read results using the exact Bind DN that the application uses. If the fixture loader has admin rights while the reader cannot read attributes, tests will not reflect real application behavior.

## 10. Loading Fixtures with Spring LDAP in the Local Profile

Another option is writing a small fixture loader. It activates only under the `local` profile and when a config flag is enabled.

`LocalDirectoryFixtureLoader.java`:

~~~java
package com.example.directory.fixture;

import javax.naming.Name;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;

import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.annotation.Profile;
import org.springframework.ldap.NameAlreadyBoundException;
import org.springframework.ldap.NameNotFoundException;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Component;

@Component
@Profile("local")
@ConditionalOnProperty(
    prefix = "app.directory",
    name = "fixtures-enabled",
    havingValue = "true"
)
public class LocalDirectoryFixtureLoader implements ApplicationRunner {

    private final LdapTemplate ldapTemplate;

    public LocalDirectoryFixtureLoader(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    @Override
    public void run(ApplicationArguments args) {
        ensureLanFixture();
    }

    private void ensureLanFixture() {
        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", "lan")
                .build();

        try {
            Attributes existing = ldapTemplate.lookup(
                    dn, attrs -> attrs);
            verifyExistingFixture(existing);
            return;
        } catch (NameNotFoundException missing) {
            // Entry does not exist yet: safe to create fixture.
        }

        try {
            ldapTemplate.bind(dn, null, lanAttributes());
        } catch (NameAlreadyBoundException concurrentCreate) {
            Attributes actual = ldapTemplate.lookup(
                    dn, attrs -> attrs);
            verifyExistingFixture(actual);
        }
    }

    private static Attributes lanAttributes() {
        Attributes attrs = new BasicAttributes(true);
        Attribute objectClass = new BasicAttribute("objectClass");
        objectClass.add("top");
        objectClass.add("person");
        objectClass.add("organizationalPerson");
        objectClass.add("inetOrgPerson");

        attrs.put(objectClass);
        attrs.put("uid", "lan");
        attrs.put("cn", "Nguyen Thi Lan");
        attrs.put("sn", "Nguyen");
        attrs.put("mail", "lan@example.org");
        attrs.put("employeeNumber", "TEST-1001");
        return attrs;
    }

    private static void verifyExistingFixture(Attributes attrs) {
        try {
            String uid = (String) attrs.get("uid").get();
            String employeeNumber =
                    (String) attrs.get("employeeNumber").get();

            if (!"lan".equals(uid)
                    || !"TEST-1001".equals(employeeNumber)) {
                throw new IllegalStateException(
                        "Existing entry conflicts with local fixture");
            }
        } catch (NamingException ex) {
            throw new IllegalStateException(
                    "Cannot verify local fixture", ex);
        }
    }
}
~~~

The illustrative loader creates only one user. In a real project, you can extract each fixture into a helper method or use LDIF imports to manage many entries.

### 10.1. Why Shouldn't the Loader Use rebind?

`rebind` can replace an existing entry. If a fixture DN happens to collide with an entry created manually by a developer, the seeder could overwrite that data. Instead, the example:
- Performs a lookup first.
- If the entry exists, verifies a stable fixture marker such as `employeeNumber=TEST-1001`.
- If absent, adds it with `bind`.
- On a concurrent `NameAlreadyBoundException`, reads back and verifies.
- If existing data mismatches, stops with a conflict rather than silently overwriting.

### 10.2. Limitations of the Seeder

This is a local convenience example, not a general-purpose migration system:
- `@Profile("local")` is the first guard; the `fixtures-enabled` flag is the second.
- Uses only fixed DNs inside approved local OUs.
- Has no reset or subtree deletion method.
- Does not seed passwords or privileged accounts.
- If multiple instances start concurrently, handles duplicates via read-after-add, though proper concurrency design is still needed.
- For multi-entry fixtures with dependencies, load in parent → user → group order.
- Tests should use disposable directories reset by the test harness rather than relying on an application seeder.

## 11. Idempotency and Fixture Lifecycle

A fixture loader must define behavior for both initial runs and re-runs.

| Directory State | Desired Behavior |
| --- | --- |
| DN does not exist | Add fixture. |
| DN exists and marker/identity match | Skip, treating fixture as already present. |
| DN exists with different marker | Report conflict; do not overwrite. |
| DN exists missing fixture attributes | Report mismatch or run versioned fixture migration; never silently rebind. |
| Group fixture does not exist | Add after member user entries exist. |
| Group exists with different members | Compare and report conflict; never silently replace all members. |
| LDAP timeout after Add | State is uncertain; look up against the same directory before retrying. |
| LDAP ACL denies | Stop and fix fixture loader permissions; never swap to full admin. |

### 11.1. Fixture Markers

You can use a schema-permitted business attribute to identify test entries, such as:
- `employeeNumber=TEST-1001`.
- `description=Managed test fixture`.
- A custom attribute defined in an internal schema.

Never invent attributes that do not exist in the schema. Markers must never be used to grant privileges or distinguish real users in production.

### 11.2. Fixtures Are Not Production Migrations

Fixtures create data for testing; schema and production data migrations are separate processes. Never put sample user Add steps into production startup to "ensure initial data." For production bootstrap data, use a formal provisioning workflow with approvals, auditing, backups, and dedicated idempotency.

## 12. Cleaning Up Sample Data Safely

Test data must be cleaned up within fixture boundaries. For the group and users example:

1. Delete group fixtures first.
2. Delete user fixtures afterward.
3. Delete fixture OUs only if certain the OU holds no other data.
4. Never delete the base naming context.
5. Never run recursive deletes on shared OUs.

Example:

~~~bash
ldapdelete -x -H ldap://localhost:1389 -D "cn=svc-fixture-loader,ou=service,dc=example,dc=org" -W "cn=engineering,ou=groups,dc=example,dc=org"

ldapdelete -x -H ldap://localhost:1389 -D "cn=svc-fixture-loader,ou=service,dc=example,dc=org" -W "uid=lan,ou=people,dc=example,dc=org"

ldapdelete -x -H ldap://localhost:1389 -D "cn=svc-fixture-loader,ou=service,dc=example,dc=org" -W "uid=minh,ou=people,dc=example,dc=org"
~~~

The commands target specific fixture DNs. Do not pass `-r` to recursively delete an uncontrolled subtree.

### 12.1. Cleanup in Tests

Each test should:
- Use unique UIDs/DNs or reset the directory before the test suite.
- Never run two tests in parallel writing the same DN unless namespaces are isolated.
- Clean up in `@AfterEach` or a test fixture manager.
- If cleanup fails, fail the test and clearly report leftover data in the directory.
- Do not swallow `NameNotFoundException` if doing so masks broken state expectations.

With disposable test containers, you can destroy the entire container after tests instead of issuing bulk Deletes against a shared directory. That is usually a cleaner isolation strategy.

## 13. Testing Profile-Specific Configuration

Environment-specific configuration is part of application behavior and must be tested.

### 13.1. Testing Profiles and Property Binding

~~~java
@SpringBootTest
@ActiveProfiles("test")
class DirectoryPropertiesTest {

    @Autowired
    DirectoryProperties properties;

    @Test
    void bindsDirectoryBasesFromTestConfiguration() {
        assertEquals("ou=people", properties.peopleBase());
        assertEquals("ou=groups", properties.groupsBase());
        assertFalse(properties.fixturesEnabled());
        assertFalse(properties.allowFixtureReset());
    }
}
~~~

The test assumes `application-test.yml` is loaded with the corresponding properties. There is no need to contact an LDAP server just to test configuration binding.

### 13.2. Testing Auto-Configuration

When the application uses Boot auto-configuration, verify:
- `ContextSource` is created with the right URL/base/Bind DN.
- `LdapTemplate` is created and uses the intended source.
- The test profile never points to local or prod URLs.
- Test secrets come from environment/test properties.
- Timeouts bind to the JNDI environment of the intended bean.

Never assert a password by printing it to logs or snapshot tests. You may inspect beans/environment inside isolated tests without writing secret values to output.

### 13.3. Testing with DynamicPropertySource

For a test LDAP server with a dynamic URL/port:

~~~java
@SpringBootTest
@ActiveProfiles("test")
class DirectoryIntegrationTest {

    @DynamicPropertySource
    static void ldapProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.ldap.urls", TestDirectory::url);
        registry.add("spring.ldap.base", () -> "dc=example,dc=org");
        registry.add("spring.ldap.username", TestDirectory::bindDn);
        registry.add("spring.ldap.password", TestDirectory::password);
    }

    // TestDirectory is the project's test harness:
    // starts a disposable directory, loads fixtures, and shuts down after the suite.
}
~~~

`TestDirectory` is a project test-harness abstraction, not a built-in Spring Boot class. It can be implemented with Testcontainers or an embedded LDAP server. The goal is supplying URLs/credentials from the live test server instead of hardcoding ports.

## 14. Profiles Are Not a Security Boundary

`@Profile("local")` and `SPRING_PROFILES_ACTIVE` select beans and configuration. They do not stop someone with permission to modify environment variables from activating a different profile.

Required defense-in-depth controls:
- Deployment pipelines enforce allowed profiles.
- Secret managers issue secrets strictly per environment.
- Network policies restrict which LDAP endpoints an application can reach.
- LDAP ACLs constrain each Bind DN by function and subtree.
- Application-level authorization protects APIs.
- Production fixture seeders are excluded from deployments or disabled by policy.
- Alerting fires if a production process tries connecting to localhost/test LDAP or using a test Bind DN.

Never rely on a single line `fixtures-enabled: false` as your sole safeguard. For sensitive systems, exclude fixture seeders from production artifacts or guarantee the bean is never registered in production profiles.

## 15. Protecting Secrets and Sample Data

### 15.1. Secrets

Never commit:
- LDAP Bind passwords.
- Sample user passwords.
- Private keys or truststore passwords.
- Secret manager access tokens.
- Real directory dump files.

Never put credentials into LDIF fixtures, Docker image layers, Git history, CI logs, exception messages, or startup banners.

Use separate credentials across local/test/staging/prod. Rotate and revoke credentials per policy. Use LDAPS/StartTLS with certificate verification; never disable TLS validation to bypass trust errors.

### 15.2. Sample Data

Fixture data should:
- Be synthetic data, not a production copy.
- Use names/emails/UIDs clearly recognizable as test data.
- Carry no real administrative privileges.
- Avoid sharing default passwords across environments.
- Stay confined to dedicated OUs/bases.
- Be cleaned up or reset alongside the test environment lifecycle.

If authentication tests are needed, provision test passwords via the test server's process and supply them via test runtime secrets; never put plaintext passwords into committed LDIF files.

## 16. Distinguishing Configuration from Directory Data

| Item | Where It Lives | Example |
| --- | --- | --- |
| LDAP URL | Environment/config | `ldaps://ldap.example.org:636` |
| Base DN | Environment/config | `dc=example,dc=org` |
| Bind DN | Protected secret/config | `cn=svc-reader,ou=service,...` |
| Bind password | Secret manager/config tree | Runtime secret value |
| People/group base | Business configuration | `ou=people`, `ou=groups` |
| Schema | LDAP server/schema management | `inetOrgPerson`, `groupOfNames` |
| Sample user entries | LDIF/test fixtures | `uid=lan,ou=people,...` |
| Sample memberships | Group entry fixtures | `member: uid=lan,...` |
| Seeded state | Fixture journal/version if needed | Fixture version or marker |
| Read/write permissions | LDAP ACLs + application authorization | Reader/writer Bind DNs and API authorities |

Do not store sample user/group lists inside `application.yml` and treat it as a directory database. YAML configures connectivity; the LDAP server stores entries and relationships.

## 17. Handling Schema Differences Across Directories

The same exercise might use OpenLDAP locally and Active Directory in production. Matching fixtures and mappings are required:

| Concept | OpenLDAP-Style Fixture | Active Directory |
| --- | --- | --- |
| Person | `inetOrgPerson` | `user` with AD schema |
| Group | `groupOfNames` | `group` |
| Membership | `member` holding DNs | `member` holding DNs |
| Username/login | Commonly `uid` | Often `sAMAccountName`/UPN |
| DN suffix | `dc=example,dc=org` | Actual domain naming context |
| Group constraints | `groupOfNames` requires `member` | Group type/scope and AD schema |
| Password | `userPassword` per schema/server | AD-specific rules, typically appropriate password operations |
| Membership visibility | ACL/schema/overlay | ACLs, nested groups, and linked attributes |

Never write business logic tightly coupled to an attribute specific to one server without an adapter. For instance, logging in by `uid` will not work by default on AD if the actual directory identifies users by `sAMAccountName` or UPN.

### 17.1. Configuring the Naming Attribute

You can configure the login attribute name per environment:

~~~yaml
app:
  directory:
    username-attribute: uid
~~~

In the AD profile:

~~~yaml
app:
  directory:
    username-attribute: sAMAccountName
~~~

Filters must be built using a filter-escaping API; never concatenate raw usernames into LDAP filter strings. The attribute name comes from trusted, validated/allowlisted configuration, while the user-supplied value must be escaped.

## 18. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Hardcoding LDAP URLs in Java | Cannot switch environments safely. | Externalized configuration. |
| Committing Bind passwords in YAML | Credentials leaked via Git/history. | Environment/secret manager/config tree. |
| Reusing credentials between local and prod | Cross-environment blast radius. | Separate credentials, least privilege. |
| Making local profile the deploy default | Risk of hitting wrong directory. | Explicit profile selection on deploy. |
| Treating profiles as a security boundary | Profiles can be switched via env vars. | Network policies, secret policies, and LDAP ACLs. |
| Using production data in fixtures | Personal data leakage. | Synthetic data. |
| Re-running `ldapadd` expecting skips | Duplicate DN fails import. | Reset disposable server or use a reconciling loader. |
| Using `rebind` for seeding | Overwrites existing entries. | Bind + verify stable marker; halt on conflict. |
| Importing child before parent | Add fails because parent does not exist. | Load LDIF in tree order. |
| Using `groupOfNames` on AD by default | Schema mismatch. | Fixtures/schemas per directory family. |
| Guarding seeder with a single flag | Fixtures may load in wrong environment. | Local profile + condition + deployment guard. |
| Recursive delete to clean shared base | Deletes non-test data. | Delete explicit fixture DNs or destroy test container. |
| Ignoring reader ACLs in tests | Production app fails to read data. | Test with the application's actual Bind DN and ACLs. |
| Storing sample passwords in LDIF | Secrets get committed. | Provision test credentials at runtime. |
| Parallel tests sharing DNs | Race conditions and flaky tests. | Isolated namespaces or disposable directories. |
| One fixture for every LDAP server | Schema differences cause errors. | Separate fixtures per directory family. |

## 19. Hands-On Exercises

**Exercise 1 — Separate Profiles.** Create `application.yml` along with `application-local.yml`, `application-test.yml`, and `application-prod.yml`. Activate each profile and verify the selected URL/base/Bind DN. Never print passwords to the console.

**Exercise 2 — External Secrets.** Supply `LDAP_LOCAL_BIND_PASSWORD` from the environment or a secret store. Try starting without the secret and verify the application fails fast instead of falling back to an unintended anonymous bind.

**Exercise 3 — ConfigurationProperties.** Create `DirectoryProperties` with `@NotBlank` on people/group bases. Write a test verifying missing configuration fails at startup.

**Exercise 4 — Loading LDIF.** Create people/groups OUs, two `inetOrgPerson` entries, and one `groupOfNames`. Import in order, then Search and verify member DNs.

**Exercise 5 — Safe Seeder.** Write a loader that runs only in `local` and when `fixtures-enabled=true`. Run twice; the second run must create no duplicates, and mismatched markers must raise a conflict instead of rebinding.

**Exercise 6 — Cleanup.** Write a cleanup deleting group fixtures first and user fixtures second. Verify no OUs or non-fixture entries are deleted.

**Exercise 7 — Dynamic Test Directory.** Start a disposable LDAP server on a dynamic port, supply the URL via `@DynamicPropertySource`, and load LDIF during test setup. Avoid depending on a shared developer LDAP server.

**Exercise 8 — Schema Differences.** Compare OpenLDAP `groupOfNames` fixtures with AD `group`. Write separate adapters/fixtures and verify repository mapping works accurately.

**Exercise 9 — ACLs.** Provision a reader and a fixture loader account. Grant the reader read-only rights and the loader Add rights under the test OU. Verify no full admin account is used by the application.

**Exercise 10 — Production Guard.** Write a test/context assertion proving the `prod` profile creates no fixture loader bean and `fixtures-enabled` stays false. Check deployment policies forbid `local` in production.

## 20. Self-Assessment Questions

1. Why must LDAP URL, base DN, and Bind credentials be separated by environment?
2. How does Spring Boot load `application.yml` and `application-local.yml`?
3. How do you activate a profile using an environment variable?
4. Can an OS environment variable override a YAML value?
5. Why should real passwords never be placed in `application-prod.yml`?
6. How do the roles of `spring.ldap.username` and `app.directory.people-base` differ?
7. What advantages does `@ConfigurationProperties` have over scattering many `@Value` annotations?
8. Why does `@NotBlank` require the corresponding validation starter?
9. Why is a profile not a security boundary?
10. Should LDIF fixtures create parent OUs before or after users/groups?
11. Which attributes inherited from `person` does `inetOrgPerson` require?
12. Why does `groupOfNames` require at least one `member` under the schema?
13. Why shouldn't OpenLDAP fixtures be applied verbatim to AD?
14. Is `ldapadd` automatically idempotent when re-run?
15. Why should a seeder use Bind and verify instead of `rebind`?
16. What should happen when a DN already exists but has a different fixture marker?
17. Why must fixture loaders be restricted to local/test?
18. Should cleanup delete groups or users first, and why?
19. How do you supply a dynamic test LDAP port to Spring Boot?
20. Why should integration tests use the application's actual Bind DN and ACLs?
21. Should sample user passwords be stored in LDIF?
22. If production is missing a secret, should the application fail fast or fall back to demo defaults?
23. Why are separate fixtures needed per directory schema/capability?
24. What safeguards beyond `fixtures-enabled=false` are needed to protect production?

**Key takeaway:** connection configuration must be externalized and selected by profile; credentials must come from runtime secrets; sample data must be managed separately, synthetic, schema-compliant, and scoped for cleanup. Seeders should run only in controlled local/test environments using Add + verify to avoid overwrites; production never loads demo fixtures. Profiles do not replace LDAP ACLs, TLS, network policies, or secret management.

### References

- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): property sources, precedence, environment variables, and Config Data.
- [Spring Boot — Profiles](https://docs.spring.io/spring-boot/reference/features/profiles.html): profile-specific files, activation, and profile groups.
- [Spring Boot — Type-safe Configuration Properties](https://docs.spring.io/spring-boot/reference/features/external-config.html#features.external-config.typesafe-configuration-properties): `@ConfigurationProperties`, binding, and validation.
- [Spring Boot — LDAP](https://docs.spring.io/spring-boot/reference/data/nosql.html#data.nosql.ldap): LDAP auto-configuration and `spring.ldap.*` properties.
- [Spring LDAP — Basic Usage](https://docs.spring.io/spring-ldap/reference/spring-ldap-basic-usage.html): ContextSource, LdapTemplate, Bind, and entry operations.
- [Spring LDAP — Testing](https://docs.spring.io/spring-ldap/reference/testing.html): test support and embedded LDAP.
- [Spring LDAP — LdapTestUtils API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/test/LdapTestUtils.html): test data setup/cleanup utilities if available in your version.
- [RFC 2849 — The LDAP Data Interchange Format (LDIF)](https://www.rfc-editor.org/rfc/rfc2849): LDIF format and change records.
- [RFC 4512 — LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512): directory entries, DNs, attributes, and schemas.
- [RFC 4519 — LDAP Schema for User Applications](https://www.rfc-editor.org/rfc/rfc4519): `person`, `groupOfNames`, and related schema attributes.
- [OpenLDAP Administrator's Guide](https://openldap.org/doc/admin26/): schemas, LDIF, ACLs, and directory administration.
- [Microsoft Learn — Active Directory Schema](https://learn.microsoft.com/en-us/windows/win32/adschema/active-directory-schema): Active Directory-specific schemas and attributes.
