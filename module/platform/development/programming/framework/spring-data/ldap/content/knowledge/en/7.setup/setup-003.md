# Setting Up a Development LDAP Server with Containers

When learning **Spring Data LDAP**, reading Java examples alone is not enough: Bind, Search, CRUD operations, `@Entry` mapping, and `objectClass` validation require a real directory to verify. You can run an **OpenLDAP server in a Docker container**, prepare entries using LDIF, and connect a Spring Boot application to it. This environment lets you repeat labs without altering your system's LDAP configuration.

This lesson belongs to the **Setup** chapter of the `SPRING_DATA_LDAP` module. The expected outcome is a development LDAP server with a defined root DN, user and group data, a test account for searching, and a Spring Data LDAP configuration to query hierarchical entries.

> **Scope:** the configuration below is strictly for local machine development. It intentionally exposes the LDAP port over `127.0.0.1` and disables TLS to simplify the initial steps. **Do not use this configuration as-is in shared or production environments.** The final section outlines the requirements when moving to LDAPS/StartTLS, ACLs, and secret management.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain how an LDAP directory differs from a relational database: entry, DN, RDN, `objectClass`, and schema.
2. Create and start an OpenLDAP container using Docker Compose, map a localhost port, and persist data via volumes.
3. Load a sample LDIF to create `ou=people`, `ou=groups`, and two `inetOrgPerson` entries.
4. Use `ldapwhoami` and `ldapsearch` to test Bind, Search, search base, scope, and filters.
5. Configure `spring.ldap.*`, create an entity/repository or use `LdapTemplate` to read entries.
6. Diagnose common errors such as wrong Base DN, wrong password, missing schema, duplicate entry, or insufficient permissions.
7. Distinguish between stopping a container, removing a container, and deleting volume data; know the steps to harden connection security.

## 2. Environment Diagram

~~~mermaid
flowchart LR
    A["Spring Boot running on development machine"] -->|"ldap://localhost:1389"| B["Docker: host port 1389"]
    B -->|"container port 389"| C["OpenLDAP Container"]
    C --> D["DIT: dc=example,dc=org"]
    D --> E["ou=people"]
    D --> F["ou=groups"]
    C --> G["Docker volumes: data + config"]
    H["ldapadd / ldapsearch"] --> C
~~~

| Component | Role in the Lab |
| --- | --- |
| OpenLDAP server | Stores entries, validates schemas, and handles Bind/Search/Modify. |
| Docker Compose | Declares the container, environment variables, ports, and volumes. |
| Docker volume | Preserves the LDAP database/config across container restarts. |
| LDIF | Describes entries to load into the directory. |
| `ldapadd` / `ldapsearch` / `ldapwhoami` | Verifies data and authentication directly, independent of the Java application. |
| Spring Data LDAP | Maps entries to Java objects and queries via repositories/`LdapTemplate`. |

**Distinguishing host and container:** if Spring Boot runs **on the host machine**, connect via `ldap://localhost:1389`. If Spring Boot is **a service in the same Compose network**, it calls `ldap://ldap:389`, where `ldap` is the Docker service name; `localhost` inside the app container refers to the app container itself.

## 3. Preparing the Tools

You need:

- Docker Engine or Docker Desktop running, along with the Docker Compose plugin (`docker compose` command).
- A terminal supporting Docker commands; on Windows, you can use PowerShell or the IDE terminal.
- A JDK compatible with the Spring Boot version you are studying (for example, Java 17 or higher with Spring Boot 3), plus Maven or Gradle to run the Java application.
- A free TCP port **1389** on the host. The port inside the container is **389**.

Verify the tools:

~~~bash
docker --version
docker compose version
docker info
~~~

The `docker info` command will fail if the Docker daemon is not running or your user session lacks permission to access Docker. Resolve Docker issues before trying LDAP, as the LDAP container cannot start if the runtime is down.

### Choosing an Image for the Lab

The example uses `osixia/openldap:1.5.0`, an OpenLDAP image with built-in support for configuring a domain, admin password, and a simple read-only account. **This is an example version for lab use, not a recommendation for an actively maintained or production-safe image for the current year.** Before using any image in a real system, check its maintenance status, CVEs, update policy, TLS support, and administration workflow.

The image uses a **fixed tag** so the configuration and documentation share the same starting point. For strict reproducibility across machines, a project can pin the image by digest after selecting and vetting an appropriate release.

## 4. Creating the Lab Directory Structure

Create the files according to the following layout in a dedicated working folder:

~~~text
ldap-lab/
├── compose.yaml
├── .env
└── ldif/
    └── people.ldif
~~~

`compose.yaml` declares the server and volumes. `.env` holds only local Compose secrets for your test machine; do not commit this file to Git. `people.ldif` contains non-sensitive sample data.

In the lab project's `.gitignore`, add:

~~~gitignore
.env
.env.*
!.env.example
~~~

You can place a template file named `.env.example` (containing only variable names and placeholders) in shared instructional documentation. **Do not include real LDAP passwords in examples, test fixtures, or commits.**

## 5. Writing Docker Compose for OpenLDAP

Contents of `compose.yaml`:

~~~yaml
services:
  ldap:
    image: osixia/openldap:1.5.0
    environment:
      LDAP_ORGANISATION: "Example Organization"
      LDAP_DOMAIN: "example.org"
      LDAP_ADMIN_PASSWORD: "${LDAP_ADMIN_PASSWORD:?Set LDAP_ADMIN_PASSWORD}"
      LDAP_READONLY_USER: "true"
      LDAP_READONLY_USER_USERNAME: "readonly"
      LDAP_READONLY_USER_PASSWORD: "${LDAP_READONLY_USER_PASSWORD:?Set LDAP_READONLY_USER_PASSWORD}"
      LDAP_TLS: "false" # For localhost lab only
    ports:
      - "127.0.0.1:1389:389"
    volumes:
      - ldap_data:/var/lib/ldap
      - ldap_config:/etc/ldap/slapd.d
      - ./ldif/people.ldif:/work/people.ldif:ro

volumes:
  ldap_data:
  ldap_config:
~~~

Explanation of key lines:

| Setting | Meaning |
| --- | --- |
| `LDAP_DOMAIN: "example.org"` | Creates the naming context `dc=example,dc=org` when initializing a fresh volume. |
| `LDAP_ADMIN_PASSWORD` | Password for the admin account created for the domain. |
| `LDAP_READONLY_USER: "true"` | Instructs the image to create a read-only account for searching according to the image configuration. |
| `LDAP_READONLY_USER_USERNAME` | Username of the read-only account, `readonly` in this example. |
| `LDAP_TLS: "false"` | Disables TLS strictly for initial LDAP learning over loopback. |
| `127.0.0.1:1389:389` | Publishes container port 389 only to IPv4 loopback port 1389 on the host. |
| `ldap_data` | Persists entry data. |
| `ldap_config` | Persists OpenLDAP configuration, including schemas/ACLs. |
| `people.ldif:/work/people.ldif:ro` | Mounts the fixture read-only into the container to run `ldapadd` manually. |

With the example image, the admin DN is `cn=admin,dc=example,dc=org`; the read-only account configured with the name `readonly` typically has the DN `cn=readonly,dc=example,dc=org`. **Verify the actual Bind using `ldapwhoami` in the verification section**, as different images may create different accounts and ACLs.

**One-time initialization note:** many of the image's environment variables take effect only when the **LDAP volumes are empty**. If you change `LDAP_DOMAIN` or passwords and simply restart the container against an existing volume, existing data/config may remain unchanged. Do not assume restarting the container automatically migrates the DN or updates passwords in the database.

### The .env File for Compose

Create `.env` in the same directory as `compose.yaml`:

~~~dotenv
LDAP_ADMIN_PASSWORD=replace-with-strong-local-admin-password
LDAP_READONLY_USER_PASSWORD=replace-with-strong-local-read-password
~~~

Each line must hold a real value dedicated to the lab machine. Compose substitutes `${LDAP_ADMIN_PASSWORD:?Set LDAP_ADMIN_PASSWORD}` and `${LDAP_READONLY_USER_PASSWORD:?Set LDAP_READONLY_USER_PASSWORD}` in `compose.yaml` with values from the environment or `.env` file. If a variable is missing, Compose fails fast with a prompt requesting configuration.

**Important distinction:** Docker Compose's `.env` file **does not automatically become environment variables of a Spring Boot process launched directly in your IDE**. For Spring Boot to use that password, you must set the corresponding environment variable in your Run/Debug configuration or the shell launching Java. Do not assume another tool automatically loads the Compose file.

## 6. Putting Test Data into LDIF

Before starting Compose, write `ldif/people.ldif`:

~~~ldif
dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people

dn: ou=groups,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: groups

dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Nguyen Thi Lan
sn: Nguyen
givenName: Lan
mail: lan@example.org
title: Backend Developer

dn: uid=minh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: minh
cn: Tran Van Minh
sn: Tran
givenName: Minh
mail: minh@example.org
title: QA Engineer

dn: cn=engineering,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: engineering
member: uid=lan,ou=people,dc=example,dc=org
member: uid=minh,ou=people,dc=example,dc=org
~~~

### How to Read LDIF

A `dn: ...` line begins an **entry**. The `objectClass` lines specify its structure. Every entry in the example sits under the naming context `dc=example,dc=org`, and `ou=people`/`ou=groups` must exist before adding child entries.

- `person` is a structural object class requiring `cn` and `sn`.
- `organizationalPerson` inherits from `person` and adds organizational attributes.
- `inetOrgPerson` inherits from `organizationalPerson` and is commonly used for users with `uid`, `mail`, and `givenName`.
- `groupOfNames` is a structural class for groups, requiring `cn` and at least one `member`; `member` holds the **DN of each member entry**.
- `uid=lan` is the **RDN**; `uid=lan,ou=people,dc=example,dc=org` is the **full DN**.

The `uid=lan` and `uid=minh` entries are created for **directory lookups** and do not yet contain `userPassword` for user authentication exercises. Do not assume an `inetOrgPerson` entry can log in by default. If you want to practice Binding as a user account, design password provisioning, password policies, and a TLS channel separately; in this lesson, Bind uses the lab's service or admin account.

**Schema note:** OpenLDAP's schema must include `inetOrgPerson`, `organizationalUnit`, and `groupOfNames`. The example image normally includes those schemas. If another server reports `objectClassViolation`, inspect its schema instead of adding random attributes.

## 7. Starting the Container and Testing Connectivity

From the directory containing `compose.yaml`, run:

~~~bash
docker compose up -d
docker compose ps
docker compose logs --tail=80 ldap
~~~

On the first run, Docker may need to pull the image. Wait for the service to finish initializing before calling LDAP; a container status of "running" does not by itself prove the directory is ready to accept Binds.

### Verifying the Naming Context

Test using the LDAP CLI directly inside the container:

~~~bash
docker compose exec ldap ldapsearch -LLL -x \
  -H ldap://127.0.0.1:389 \
  -D "cn=admin,dc=example,dc=org" -W \
  -b "dc=example,dc=org" -s base \
  "(objectClass=*)" dn objectClass
~~~

Enter the admin password from `.env` when prompted. `-W` avoids passing the password directly on the command line, where it could leak into shell history or process lists. Expect to see the root entry:

~~~text
dn: dc=example,dc=org
objectClass: top
objectClass: dcObject
objectClass: organization
~~~

The exact set of `objectClass` values on the root entry depends on the image; the essential point is that the base `dc=example,dc=org` exists.

### Distinguishing Types of DNs in LDAP Calls

| Name | Example | Role |
| --- | --- | --- |
| Naming context / root base DN | `dc=example,dc=org` | Root of the lab directory's data. |
| Admin Bind DN | `cn=admin,dc=example,dc=org` | Identity used when loading fixtures. |
| User DN | `uid=lan,ou=people,dc=example,dc=org` | Stored directory entry. |
| Search base | `ou=people,dc=example,dc=org` | Branch limiting employee searches. |
| User RDN | `uid=lan` | Direct naming component under `ou=people`. |

Binding with the admin DN does not make that DN the search base. **Authentication identity**, **search scope**, and **target entry** are distinct concepts.

## 8. Loading Fixtures into the Server with ldapadd

Once the server is ready, run:

~~~bash
docker compose exec ldap ldapadd -x \
  -H ldap://127.0.0.1:389 \
  -D "cn=admin,dc=example,dc=org" -W \
  -f /work/people.ldif
~~~

The command loads entries in order: it creates `ou=people` and `ou=groups` first, followed by employees and groups. Success normally prints lines like `adding new entry ...`.

- `-x`: uses Simple authentication without automatically choosing SASL.
- `-H`: LDAP URI inside the container. This is an **in-container connection** because the CLI runs inside the server container.
- `-D`: DN used to Bind before sending Add requests.
- `-W`: prompts for the password interactively.
- `-f`: path to the LDIF file mounted read-only.

**Only run `ldapadd` when the data has not yet been loaded.** If you run it again, the server returns `Already exists (68)` for existing DNs. This is not a Compose bug: the volume preserved the data from the previous run. If you need to update existing entries, use `ldapmodify` or Spring LDAP CRUD; if you need a full reset, see the final section.

## 9. Testing Bind and Search Queries

### 9.1. Verifying the Bound Identity

Try authenticating with the read-only account:

~~~bash
docker compose exec ldap ldapwhoami -x \
  -H ldap://127.0.0.1:389 \
  -D "cn=readonly,dc=example,dc=org" -W
~~~

Expect it to return the corresponding identity (usually prefixed with `dn:`). If it reports `Invalid credentials (49)`, check `LDAP_READONLY_USER`, the DN, the password, and whether the volume had already been initialized before the read-only account settings were added.

A successful `ldapwhoami` confirms **Bind**, whereas Search/Modify permissions are separate and must be verified against the server's ACLs.

### 9.2. Searching for an Entry by uid

~~~bash
docker compose exec ldap ldapsearch -LLL -x \
  -H ldap://127.0.0.1:389 \
  -D "cn=readonly,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s one \
  "(&(objectClass=inetOrgPerson)(uid=lan))" \
  dn uid cn sn mail title
~~~

Expected result is one entry:

~~~text
dn: uid=lan,ou=people,dc=example,dc=org
uid: lan
cn: Nguyen Thi Lan
sn: Nguyen
mail: lan@example.org
title: Backend Developer
~~~

Four key parts of the query:

| Part | Example | Meaning |
| --- | --- | --- |
| Bind DN | `cn=readonly,dc=example,dc=org` | Identity with access permissions. |
| Search base | `ou=people,dc=example,dc=org` | Search only within the people branch. |
| Scope | `-s one` | Direct child entries of the base only, without descending into child OUs. |
| Filter | `(&(objectClass=inetOrgPerson)(uid=lan))` | Filters by user class and uid equal to `lan`. |

Try finding all users who have an email address:

~~~bash
docker compose exec ldap ldapsearch -LLL -x \
  -H ldap://127.0.0.1:389 \
  -D "cn=readonly,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s one \
  "(&(objectClass=inetOrgPerson)(mail=*))" \
  dn uid cn mail
~~~

Expected results are `lan` and `minh`. The presence filter `(mail=*)` requires the attribute to exist, unlike `(mail=)`. Do not build filters by concatenating raw input from HTTP requests; in Spring LDAP, use `LdapQueryBuilder` or filter classes to escape values.

### 9.3. Inspecting Groups

~~~bash
docker compose exec ldap ldapsearch -LLL -x \
  -H ldap://127.0.0.1:389 \
  -D "cn=readonly,dc=example,dc=org" -W \
  -b "ou=groups,dc=example,dc=org" -s one \
  "(cn=engineering)" dn cn member
~~~

Expect `member` to list two DNs under `ou=people`. This is a reference relationship by **DN**, not an automatic foreign-key constraint as in a relational database; renaming a user's DN may require updating group references depending on directory configuration.

## 10. Connecting Spring Boot to the LDAP Container

Add the dependencies matching your project's Spring Boot version:

~~~xml
<!-- Place inside <dependencies> in pom.xml. -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-ldap</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web</artifactId>
</dependency>
~~~

If using Gradle, add the corresponding dependencies and let Spring Boot manage library versions. For this example, there is no need to manually add a separate Spring LDAP version incompatible with the Boot BOM.

Configure `application-local.yml` for **Spring Boot running on the host**:

~~~yaml
spring:
  ldap:
    urls: ldap://localhost:1389
    base: dc=example,dc=org
    username: cn=readonly,dc=example,dc=org
    password: "${LDAP_READONLY_USER_PASSWORD}"
~~~

Set the `LDAP_READONLY_USER_PASSWORD` environment variable in the shell launching Java or in your IDE's Run Configuration. If using the `local` profile, activate it via IDE settings or `--spring.profiles.active=local`.

**Do not confuse them:** Spring Boot reads environment variables from the **Java process itself**. The `.env` file substitutes variables for Compose, so you must pass the same secret to Java separately. In production environments, replace this approach with a secret manager or an approved secret delivery system.

If the application is containerized within the same Compose project, the URL becomes `ldap://ldap:389`, not `ldap://localhost:1389`. In all cases, the application must use a **search base aligned with the actual naming context**; here `ou=people` sits beneath `dc=example,dc=org`.

## 11. Mapping Entries with Spring Data LDAP

You can represent an `inetOrgPerson` entry as a Java entity containing its DN and profile attributes.

`DirectoryPerson.java`:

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

    public Name getDn() { return dn; }
    public void setDn(Name dn) { this.dn = dn; }

    public String getUid() { return uid; }
    public void setUid(String uid) { this.uid = uid; }

    public String getCommonName() { return commonName; }
    public void setCommonName(String commonName) {
        this.commonName = commonName;
    }

    public String getSurname() { return surname; }
    public void setSurname(String surname) {
        this.surname = surname;
    }

    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }
}
~~~

In Spring LDAP ODM:

- `@Entry` maps the Java class to a set of object classes and a location in the directory.
- `@Id` holds the **DN**, not an SQL-style auto-incrementing key.
- `@Attribute` binds a Java field name to an LDAP attribute.
- `@Entry(base = "ou=people")` is relative to `spring.ldap.base` in the active configuration.

The example maps single values for `cn`/`mail`. Some LDAP attributes can be multi-valued; if real data actually holds multiple values, use a collection type and test the mapping.

Repository for reading entries by `uid`:

~~~java
import java.util.Optional;

import org.springframework.data.ldap.repository.LdapRepository;

public interface DirectoryPersonRepository
        extends LdapRepository<DirectoryPerson> {

    Optional<DirectoryPerson> findByUid(String uid);
}
~~~

In the lab, both `uid` values are distinct and each `uid` matches at most one entry. However, the LDAP schema does not automatically enforce global `uid` uniqueness across different DNs; that must be managed through data rules and corresponding constraints.

### Write Permissions Needed When Testing CRUD

The `readonly` account is only suitable for reading/searching. If you try `repository.save(...)` or Modify/Delete operations with this account, LDAP may return `Insufficient access (50)`. That is **expected per policy**; never grant admin rights to an API that only performs lookups.

To learn CRUD, you can create a service account with write permissions **restricted to the lab branch** or use admin **solely when importing test data**, then test each ACL rule. Never use a shared admin account for a real system's API.

## 12. Querying with LdapTemplate, Returning Minimal Data

`LdapTemplate` lets you explicitly specify scope, base, and filter. Example service that looks up names by `uid`:

~~~java
import java.util.List;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;
import org.springframework.stereotype.Service;

@Service
public class PeopleLookupService {

    private final LdapTemplate ldapTemplate;

    public PeopleLookupService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findNamesByUid(String uid) {
        if (uid == null || !uid.matches("[a-z][a-z0-9._-]{1,31}")) {
            throw new IllegalArgumentException("Invalid uid");
        }

        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .searchScope(SearchScope.ONELEVEL)
                .countLimit(20)
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid);

        return ldapTemplate.search(
                query,
                (AttributesMapper<String>) attrs ->
                        (String) attrs.get("cn").get()
        );
    }
}
~~~

Calling `findNamesByUid("lan")` is expected to return a list containing `Nguyen Thi Lan`.

**Why not concatenate filters?** Code like `"(uid=" + uid + ")"` introduces an LDAP filter injection risk. `LdapQueryBuilder` handles escaping comparison values; application-level validation is still necessary. For DNs, use the `LdapNameBuilder` API rather than concatenating strings from input. Filter escaping (RFC 4515) and DN escaping (RFC 4514) follow two different sets of rules.

Additionally:

- On large directories, set `countLimit` and Search scope to avoid reading too many entries.
- Do not expose raw `DirectoryPerson` as JSON if it contains DNs or internal fields; map it to a response DTO instead.
- Search results depend on ACLs and the server schema. An attribute omitted from results may be due to access permissions or the requested attribute list, not necessarily because the entry lacks it.
- If exposing a REST API, authenticate HTTP callers **separately**; the application binding to LDAP with a read account does not authenticate the API caller.

## 13. Quick End-to-End Test from Container to Application

Once LDAP is running and the LDIF is loaded, you can follow these steps:

1. Verify `docker compose ps` shows the container running.
2. `ldapwhoami` with the `readonly` account succeeds.
3. `ldapsearch` for `uid=lan` returns a valid entry.
4. Start Spring Boot with the `local` profile and the right password.
5. Call `findNamesByUid("lan")` via a unit/integration test or test endpoint; expect `Nguyen Thi Lan`.
6. Call `findNamesByUid("unknown")`; expect an empty list.
7. Call `findNamesByUid("lan*)(uid=*)")`; validation must reject it without altering the filter structure.
8. Test with a wrong read password, confirming the application distinguishes connection/Bind failures from empty Search results.

You can build a read-only endpoint to inspect the output during the lab:

~~~java
import java.util.List;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/people")
public class PeopleController {

    private final PeopleLookupService peopleLookupService;

    public PeopleController(PeopleLookupService peopleLookupService) {
        this.peopleLookupService = peopleLookupService;
    }

    @GetMapping
    public List<String> lookup(@RequestParam String uid) {
        return peopleLookupService.findNamesByUid(uid);
    }
}
~~~

Run on your development machine:

~~~bash
curl --get "http://localhost:8080/api/people" \
  --data-urlencode "uid=lan"
~~~

Expected JSON:

~~~json
["Nguyen Thi Lan"]
~~~

This endpoint is an illustration for testing connectivity; before exposing it over a network, add HTTP authentication/authorization, consistent error handling, rate limiting, and personal data protection.

## 14. Common Errors and How to Diagnose Them

| Symptom | Common Cause | How to Check |
| --- | --- | --- |
| Docker fails to start | Daemon not running, missing permissions, or port 1389 already in use. | Check `docker info`, `docker compose ps`, and host ports. |
| `Can't contact LDAP server (-1)` | Container not ready, wrong host/port, or blocked. | Test `ldapsearch` inside the container; compare `localhost:1389` vs `ldap:389`. |
| `Invalid credentials (49)` | Wrong Bind DN/password; old volume uses a different secret. | Check DN, secret, and when the volume was initialized. |
| `No such object (32)` | Base DN or OU does not exist yet. | Check the naming context, `ou=people`, and LDIF load order. |
| `Already exists (68)` on `ldapadd` | Same DN already loaded into the volume. | Search the entry and decide whether to use Modify or reset the lab. |
| `Object class violation (65)` | Missing `cn`/`sn`, missing schema, or invalid attributes. | Check object classes and the server schema. |
| `Insufficient access (50)` | Readonly account lacks Add/Modify rights or read access to certain attributes. | Inspect ACLs; use a dedicated restricted write account for CRUD. |
| Spring Boot on host cannot connect | Using `ldap://ldap:389`, which only resolves inside the Compose network. | Switch to `ldap://localhost:1389`. |
| App inside container cannot connect | Using `localhost:1389` inside the app container. | Change URI to `ldap://ldap:389` in the same Compose network. |
| Search returns empty even though entry exists | Wrong search base, scope, filter, permissions, or matching rule. | Compare using the same Bind DN and filter with `ldapsearch`. |
| Config changes have no effect | LDAP volume retained previously initialized database/config. | Check configuration, update properly, or reset the lab explicitly. |
| TLS handshake error when switching to LDAPS | CA not trusted, or certificate hostname mismatch. | Check the certificate chain, SAN/hostname, truststore, and server TLS. |

**Safe logging:** you can selectively raise log/trace levels for Spring LDAP/JNDI when diagnosing issues, but never log passwords, credentials, or sensitive entry contents to the console or CI logs. Avoid sharing the raw `.env` file when reporting bugs.

## 15. Stopping, Restarting, and Resetting the Environment

After finishing your study session:

~~~bash
docker compose stop
~~~

This stops the container while keeping both container and volumes intact. To start again:

~~~bash
docker compose start
~~~

If you want to stop and remove containers/networks created by Compose **while keeping named volumes**:

~~~bash
docker compose down
~~~

Next time, `docker compose up -d` can reattach `ldap_data` and `ldap_config` with the existing data.

**Only when you want to wipe all lab data completely**, run:

~~~bash
docker compose down -v
~~~

`-v` deletes the named volumes managed by Compose in this project. This operation **destroys all entries and LDAP config inside the volumes**, which cannot be recovered by running start; on the next launch, the image will initialize from scratch. Always verify you are in the right Compose/project directory before deleting, especially if Docker volumes serve other labs.

If you need to repeat an exercise while keeping data, edit entries using `ldapmodify` or apply an LDIF with explicit change records instead of resetting every time.

## 16. From Localhost Lab to Shared Development Environment

Running plaintext LDAP over loopback lets learners clearly see connections, DNs, Bind, and Search. When moving to a shared server, the security design must change:

### 16.1. TLS and Certificates

- Choose **LDAPS** or **StartTLS** for connections from Spring to LDAP.
- With LDAPS, typically use `ldaps://hostname:636` and ensure the server supports that port.
- With StartTLS, establish TLS **successfully before sending a password-bearing Simple Bind**.
- Issue a certificate with a SAN matching the hostname the application uses; configure the JVM truststore to trust the issuing CA.
- Never bypass certificate/hostname verification with an "accept-all" TrustManager.
- For container images, consult image-specific guidance on mounting private keys, certificates, CAs, and file permissions. TLS parameters and startup behavior vary by image.

### 16.2. Identities, Permissions, and Networking

- Use a dedicated read-only account for directory lookup APIs; use a write account with minimal ACLs when practicing CRUD.
- Restrict read access to sensitive attributes; never assume every `inetOrgPerson` entry is public.
- Open ports only to applications that need to connect; avoid publishing plaintext LDAP on public network addresses.
- Manage secrets through an approved secret delivery mechanism, rotate passwords, and separate test and production accounts.
- Test ACLs using the **exact DN that the application uses to Bind**, as admin search results can differ from a read-only account.
- Keep **HTTP** authentication and authorization independent from the application binding to LDAP with a service account.

### 16.3. Reliability, Data, and Testing

- Implement health checks that genuinely verify LDAP is ready for Bind/Search, rather than relying solely on container status.
- Configure connection/read timeouts, Search limits, and monitor resource usage.
- Create synthetic data fixtures for tests; never put real employee records or real passwords into LDIF.
- Run integration tests for schemas, DNs, filters, ACLs, and TLS against the exact directory server type you will deploy.
- Perform controlled image upgrades with backups and a migration process when structures/schemas change.

## 17. Reinforcement Exercises

**Exercise 1 — Understand DNs and Search Scope.** Explain the difference between the DN `uid=lan,ou=people,dc=example,dc=org`, search base `ou=people,dc=example,dc=org`, and Bind DN `cn=readonly,dc=example,dc=org`. Try changing `-s one` to `-s sub` to observe behavior when child OUs exist.

**Exercise 2 — Modify Data.** Add employee `uid=an` using a valid LDIF; `cn` and `sn` are required. Load it as admin, then Search as readonly. Predict the error if you try creating an entry with only `uid` and `mail` while omitting `sn`.

**Exercise 3 — Safe Filter Search.** Add a `findByEmail(String email)` method using `LdapQueryBuilder`. Restrict the base to `ou=people` and use equality instead of concatenating `"(mail=" + email + ")"`.

**Exercise 4 — Test Permissions.** Try modifying `title` using the readonly account and verify the directory rejects it. Then explain why you should not modify ACLs to grant full permissions just to make a CRUD test "pass."

**Exercise 5 — Persistence.** Restart the container and run `ldapsearch`, proving the entries still exist. Explain the difference in outcome between `docker compose down` and `docker compose down -v`.

### Acceptance Matrix

| Test Case | Expected Result |
| --- | --- |
| Compose starts with empty volumes | Naming context `dc=example,dc=org` exists. |
| Admin Bind with correct password | Succeeds; can query the root entry. |
| Readonly Bind with correct password | Succeeds; can query entries allowed by ACLs. |
| Bind with wrong password | Fails cleanly; never treated as authenticated. |
| Load sample LDIF the first time | Creates OUs, two `inetOrgPerson` entries, and one `groupOfNames`. |
| Reload LDIF without edits | Reports duplicate entry; does not create duplicate DNs. |
| Search `uid=lan` in `ou=people` | Finds exactly one entry for Lan. |
| Search `(mail=*)` in `ou=people` | Finds two entries with email per the fixture. |
| Spring Data LDAP with right base | Can read `uid=lan` via repository or `LdapTemplate`. |
| Filter value with special characters | Input is validated/escaped; filter structure is unchanged. |
| Attempt edit using readonly | Directory denies per ACL; no privilege escalation. |
| Stop and restart container | Data on named volumes persists. |
| Delete volumes for this lab project only | Data is recreated from initial state on fresh start. |

## 18. Self-Review Questions

1. Why does LDAP use DN, RDN, and `objectClass` instead of SQL's familiar table/primary-key model?
2. Which naming context does `LDAP_DOMAIN=example.org` produce in the example image?
3. When Spring Boot runs on the host, why is `ldap://localhost:1389` different from `ldap://ldap:389`?
4. Why doesn't `docker compose restart` automatically apply a new `LDAP_DOMAIN` when the volume already contains data?
5. Why must `ou=people` be loaded before `uid=lan,ou=people,...`?
6. Does a successful `ldapwhoami` prove the account has permission to add entries?
7. Why must `inetOrgPerson` have `cn` and `sn`?
8. If `repository.save(...)` fails using `readonly`, is that an application bug?
9. Why use `LdapQueryBuilder` when a filter contains values coming from an HTTP client?
10. What must change before using the containerized LDAP server in a shared environment?

**Key takeaway:** an OpenLDAP container gives you a restartable test directory, yet learning works best when verifying layer by layer: **container running → naming context valid → Bind works → LDIF matches schema → Search returns entries → Spring Data LDAP maps/queries properly**. From there, expand into CRUD, TLS security, ACLs, and integration testing.

### References

- [Docker Compose Documentation](https://docs.docker.com/compose/): configuring services, ports, and volumes.
- [osixia/docker-openldap](https://github.com/osixia/docker-openldap): documentation for the lab image and its environment variables.
- [OpenLDAP Administrator's Guide](https://openldap.org/doc/admin26/): slapd, schemas, ACLs, TLS, and directory operations.
- [RFC 4511 — Lightweight Directory Access Protocol (LDAP): The Protocol](https://www.rfc-editor.org/rfc/rfc4511): Bind, Search, and LDAP operations.
- [RFC 4512 — LDAP: Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512): entries, DNs, schemas, and object classes.
- [RFC 2798 — Definition of the inetOrgPerson LDAP Object Class](https://www.rfc-editor.org/rfc/rfc2798): the `inetOrgPerson` class.
- [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/): repositories and entry mapping.
- [Spring LDAP Reference](https://docs.spring.io/spring-ldap/reference/): `LdapTemplate`, queries, and context management.
