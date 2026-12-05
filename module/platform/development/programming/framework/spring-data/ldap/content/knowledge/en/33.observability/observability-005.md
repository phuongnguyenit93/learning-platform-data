# Distinguishing Connection Health Checks from Required Data Read Permissions

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **LDAP connectivity** from **the ability to run business queries and read required attributes**.
2. Explain why TCP, TLS, and a **successful bind** still do not prove `LdapTemplate` or a Spring Data LDAP repository can read users/groups.
3. Design a **readiness probe** using the exact bind identity, base DN, search scope, LDAP filter, and set of attributes the application depends on.
4. Distinguish liveness from readiness and choose an appropriate **Spring Boot Actuator `HealthIndicator`** integration.
5. Write a Java example checking a fixed test entry without fetching sensitive data or performing writes inside a health check.
6. Classify connection, TLS, bind, ACL, search, mapping, and data errors; know when an empty result does not mean the directory is healthy.
7. Test read permissions against a real directory and monitor metrics safely without overloading the LDAP server.

This lesson belongs to the **Observability** chapter of the `SPRING_DATA_LDAP` module. In this module, Java applications access a directory via repositories and map hierarchical LDAP entries to objects; health checks must consider DNs, `objectClass`, schema, `LdapTemplate`, CRUD, safe filters, access rights, secure connections, and real data.

## 1. A Healthy LDAP Connection Does Not Guarantee the Application Works

Suppose an internal login service queries users under `ou=people` and then looks up authorization groups under `ou=groups`. A simple health check reports **UP** because TCP to the server succeeds. Yet users still cannot log in because the service account had its search permission under `ou=people` revoked.

From an operational perspective, these are two very different conclusions:

- **"LDAP endpoint reachable"**: the application can reach the endpoint or receive a response from the server.
- **"Required LDAP data readable"**: using **the exact identity and configuration serving the application**, the client can query in the right branch, filter the right entry type, and read all required attributes.

To define a health check, first state clearly **which boundary it verifies**.

```mermaid
flowchart TD
    A["TCP to LDAP endpoint"] --> B["TLS handshake + certificate verification"]
    B --> C["LDAP bind with appropriate principal"]
    C --> D["Search with right base / scope / filter"]
    D --> E["Required entry present in results"]
    E --> F["Read all attributes per ACL"]
    F --> G["ODM / mapper processes data properly"]
    G --> H["Business feature works"]
```

There are no backward arrows: passing one layer **does not guarantee** the layers below it are working.

### 1.1. Levels of Health Checks

| Level | Example Action | What It Proves | **What It Does Not Prove** |
| --- | --- | --- | --- |
| TCP/endpoint | Open a connection to host/port | Endpoint has network reachability at probe time | TLS, bind, ACL, schema, data |
| TLS | Complete handshake and verify certificate | TLS channel is established/trusted per client config | Bind password is valid or read permissions exist |
| Bind | Create LDAP context with bind principal/password | Identity is accepted by server if bind actually occurred | Permission to search/compare/read inside business OUs |
| Root DSE | Read selected Root DSE attributes | Server can return directory metadata | Ability to read `uid`, `cn`, or `member` in business branches |
| Search | Find an entry with exact base/scope/filter | Specific search works within current scope | All required attributes are returned |
| Required-attribute read | Search and verify required attributes on a known entry | Probe can read a sample matching business requirements | Every entry is readable or all CRUD operations work |
| Business end-to-end | Traverse repository/ODM and app rules | Tested flow works with test data | All scenarios or all future runs |

**A health check's validity is always scoped.** A probe that reads `cn` on one sample entry only proves that **one specific read** succeeded. Systems with multiple OUs, multiple ACLs, or multiple directories need appropriate probes to cover the dependencies that truly matter.

## 2. Why `getReadOnlyContext()` Is Not a Sufficient Read-Permission Check

Spring LDAP provides `ContextSource` with methods such as `getReadOnlyContext()`, `getReadWriteContext()`, and `getContext(principal, credentials)`. The common implementation is `LdapContextSource`.

Example application config using a technical account:

```yaml
spring:
  ldap:
    urls: "ldaps://ldap.example.org:636"
    base: "dc=example,dc=org"
    username: "uid=ldap-reader,ou=service,dc=example,dc=org"
    password: "${LDAP_BIND_PASSWORD}"
```

When acquiring a context succeeds:

```java
DirContext context = contextSource.getReadOnlyContext();
try {
    // Only holds a context; no proof yet
    // that ou=people is searchable or cn is readable.
} finally {
    context.close();
}
```

This snippet illustrates logic inside a Java method that declares/handles JNDI exceptions when closing the context. `ContextSource` is in `org.springframework.ldap.core`, while `DirContext` is in `javax.naming.directory`.

Keep in mind:

- Creating or borrowing a context may include connect, TLS, and bind; **providers/pools may defer or reuse** part of those steps.
- Even after a context binds successfully, the LDAP server may grant search permission in one OU while **denying reads of another attribute**.
- The name `getReadOnlyContext()` describes client-side intent; **server-side ACLs**, not the method name, determine whether the account can read or write.
- A context may use the default reader account while the actual application uses another context for user authentication or group lookups. Probe **the exact connection source** used by the business flow.

A connection probe is useful for incident triage, but it should not be labeled **"user data readable"**.

## 3. ACLs Can Allow Binding While Hiding Data

In LDAP, **bind identity** and **access control** are separate concerns. A bind account can authenticate validly yet lack permissions for a specific branch or attribute.

Example entry:

```ldif
dn: uid=an.nguyen,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an.nguyen
cn: An Nguyen
sn: Nguyen
mail: an.nguyen@example.org
```

Suppose the application needs to search by `uid` and display `cn`. Depending on the directory server and ACL rules:

1. The account may **bind** but not browse/search under `ou=people`.
2. The account may search by `uid` yet **not be allowed to read `cn`**.
3. An entry may be partially visible while hidden attributes are omitted from results.
4. The server may return **not found**, empty results, or a specific LDAP error for restricted queries; do not assume every ACL denial throws the same exception.
5. The account may read `ou=people` yet fail to search `groupOfNames.member` under `ou=groups` — authentication then succeeds while group-based authorization fails.

### 3.1. Search Matches, Yet Attributes Are Missing

Compare these situations:

| Search Result | Safe Interpretation |
| --- | --- |
| Entry returned with both `uid` and `cn` | Probe read the specific attributes on that entry |
| Entry returned but `cn` is missing | May be ACL, invalid data, wrong returning attributes, or mapping; **do not report data health as UP** |
| No entry returned | May be missing fixture, wrong base/filter, ACL, or entry genuinely absent |
| Timeout/communication error | No reliable complete result; this is not "user does not exist" |
| Entry returned but mapper fails type conversion | Mapping/schema/codec failure even though connection and ACL may be fine |

In particular, an LDAP client may be permitted to use an attribute inside a **filter** while being forbidden from having that attribute returned to the application. Thus a health check must **explicitly request the required attribute set**, not just count matching entries.

## 4. Which Dataset Should Be Used to Test Read Permissions?

A health check should not depend on an arbitrary real user, because that user may be locked, renamed, moved to another OU, deleted, or have custom permissions changed. Instead, when directory policy permits, create **a fixed test entry** in the branch the application actually needs to read.

Example:

```ldif
dn: uid=ldap-probe,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: ldap-probe
cn: LDAP Read Probe
sn: Probe
```

The entry contains only **synthetic data, no password**, and need not be used for login. The service account has permission to read `uid` and `cn` on the entry under the same policy as the application's data area.

Probe criteria can be:

```text
Base DN: dc=example,dc=org
Search base: ou=people
Scope: subtree
Filter: (&(objectClass=inetOrgPerson)(uid=ldap-probe))
Required attributes: uid, cn
Expected cardinality: exactly 1 entry
```

**A good probe has a concrete contract:** retrieve exactly one test entry and read all mandatory attributes. Getting 0 entries or 2 entries is not a healthy outcome for the contract being verified.

### 4.1. Do Not Make the Probe So Special That It Loses Value

If an administrator grants a special ACL allowing the service account to read only `ldap-probe` while blocking real users, the health check will still report UP. Therefore:

- Place the probe in the **same protection zone** as critical business entries.
- Use the **same bind identity** as the repository/`LdapTemplate` serving the application.
- Check the **actual attributes needed**; reading only `objectClass` is insufficient for an app that needs `mail` or `member`.
- When permissions differ between `ou=people` and `ou=groups`, use **separate probes per critical capability** or a combined contract check.
- Never infer create, modify, delete, or rename permissions from a read probe; those require controlled integration tests.

If creating a probe entry is not possible, you may choose an existing, stably managed configuration entry, accepting operational risk if that entry changes. Never use personal data as a "sentinel" when a less sensitive option exists.

## 5. Example: `HealthIndicator` Checking Data Read via `LdapTemplate`

In Spring Boot, **Actuator** supports `HealthIndicator` to contribute health status to groups such as readiness. Below is a read-only example using `LdapTemplate` with a static query, performing no LDAP updates.

Assumptions:

- The application uses Spring Boot with `spring-boot-starter-actuator` and Spring LDAP.
- `LdapTemplate` is injected and points to the actual directory/configuration being monitored.
- `ContextSource` has base DN `dc=example,dc=org`.
- Entry `uid=ldap-probe,ou=people,...` has been provisioned in the test/production directory through administrative procedures.
- Build uses Java 17+; the class is a standalone single-file Java example.

```java
import java.util.List;
import javax.naming.directory.Attribute;

import org.springframework.boot.actuate.health.Health;
import org.springframework.boot.actuate.health.HealthIndicator;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.SearchScope;
import org.springframework.stereotype.Component;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

@Component("ldapRequiredRead")
public final class LdapRequiredReadHealthIndicator
        implements HealthIndicator {

    private final LdapTemplate ldapTemplate;

    public LdapRequiredReadHealthIndicator(
            LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    @Override
    public Health health() {
        try {
            List<Boolean> matches = ldapTemplate.search(
                query()
                    .base("ou=people")
                    .searchScope(SearchScope.SUBTREE)
                    .attributes("uid", "cn")
                    .where("objectClass").is("inetOrgPerson")
                    .and("uid").is("ldap-probe"),
                (AttributesMapper<Boolean>) attributes ->
                    hasValue(attributes.get("uid"))
                    && hasValue(attributes.get("cn"))
            );

            boolean readable =
                matches.size() == 1 && Boolean.TRUE.equals(matches.get(0));

            if (readable) {
                return Health.up()
                    .withDetail("capability", "people-required-read")
                    .build();
            }

            return Health.down()
                .withDetail("reason",
                    "probe-entry-or-required-attribute-unavailable")
                .build();

        } catch (RuntimeException ex) {
            // Do not expose exception messages, DNs, or secrets in health JSON.
            // Log errors internally with appropriate classification/redaction policy.
            return Health.down()
                .withDetail("reason", "ldap-read-probe-failed")
                .build();
        }
    }

    private static boolean hasValue(Attribute attribute) {
        return attribute != null && attribute.size() > 0;
    }
}
```

### 5.1. Why Check Both Entry Count and Attributes?

In the example:

- `where("objectClass").is("inetOrgPerson")` identifies the expected entry type.
- `and("uid").is("ldap-probe")` selects the managed sentinel.
- `base("ou=people")` targets the right branch relative to `ContextSource`'s base DN convention.
- `attributes("uid", "cn")` requests both required attributes, not merely entry existence.
- `hasValue(...)` requires the attribute to be present and non-empty; if `cn` is hidden or blank, the probe returns DOWN.
- `matches.size() == 1` prevents duplicate data or ambiguous results from passing as healthy.
- `Health.down()` expresses that **this flow's essential data-read capability does not satisfy its contract**, not necessarily that the LDAP server is down.

`LdapQueryBuilder` handles filter construction and value escaping; never concatenate raw usernames into filters. Here, `ldap-probe` is constant, which is both safe and avoids generating varying queries per health request.

**Exception note:** The code catches `RuntimeException` at the `HealthIndicator` boundary to prevent health responses from breaking on external failures; in production systems, classify exceptions internally (network, TLS, bind, ACL, mapping, bug) and monitor unexpected errors. Never expose raw messages that could leak DNs, filters, or sensitive details in HTTP health responses.

### 5.2. What Does UP Mean?

UP can be interpreted accurately as:

> At check time, the configured `LdapTemplate` found exactly one `ldap-probe` entry within the specified scope and read the `uid` and `cn` attributes.

UP **does not** mean:

- Every user under `ou=people` is readable.
- Every group under `ou=groups` can be queried.
- Every user can authenticate with their password.
- The service account has LDAP write permissions.
- Every replica or every server URL is available.
- Complex repository queries, ODM mappers, or other business logic have been verified.

If the business also depends on `member` and `cn` in group entries, design a group check under `ou=groups` using the corresponding filter/ACL.

## 6. Integrating the Probe into Spring Boot Actuator Readiness

An application must separate two concepts:

- **Liveness:** is the application process still healthy enough to keep running, or does it need a restart? External LDAP failures are usually **not** evidence of a broken JVM.
- **Readiness:** is the instance eligible to **receive traffic for mandatory features**? If the system cannot serve requests because it cannot read the directory, readiness can report unavailable.

With Spring Boot Actuator and health probes enabled, a configuration might look like:

```yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
      group:
        readiness:
          include: "readinessState,ldapRequiredRead"
```

With `@Component("ldapRequiredRead")` above, the contributor ID used in the readiness group is `ldapRequiredRead`. Verify configuration and health groups against your **Spring Boot version** and project endpoint setup.

Group endpoints are typically:

```text
/actuator/health
/actuator/health/liveness
/actuator/health/readiness
```

Paths also depend on Actuator configuration (base path, exposure, security, probes). Do not assume these endpoints are publicly exposed.

### 6.1. Do Not Mechanically Tie LDAP to Liveness

Suppose the LDAP server drops connections for 30 seconds. If every application instance's liveness depends on LDAP, the orchestrator could repeatedly **restart multiple instances** simultaneously, even though restarting JVMs cannot fix a directory outage. Doing so can also create connection storms when the server recovers.

Choose readiness based on **truly mandatory** dependencies:

| Situation | Recommended Decision |
| --- | --- |
| API performs only LDAP lookups and cannot serve when directory fails | Readiness should reflect inability to read LDAP |
| Service also has features independent of LDAP | Consider whole-service readiness and product-approved graceful degradation |
| LDAP feature is optional with approved caching | Not every LDAP error needs to fail instance-wide readiness |
| Directory is temporarily down while JVM is healthy | Liveness can stay UP; do not restart just for an external dependency |
| App is initializing/migrating mandatory data | Readiness can stay non-UP until baseline conditions are met |

There is no single health group configuration right for every architecture. **Health checks are traffic-serving decisions**, not mere network pings.

### 6.2. Does a Built-in LDAP Indicator Replace a Business Probe?

Depending on dependencies, Spring Boot version, and auto-configuration conditions, Actuator may provide a default **LDAP health indicator**. That indicator helps verify basic connectivity/general queries, but do not assume it:

- Searches specifically under `ou=people` by `uid`.
- Checks read access for `cn` or `mail` required by the business.
- Checks group membership via `groupOfNames.member`.
- Uses the specialized bind account and `ContextSource` used by repositories.
- Covers multiple directory sources or multiple permission scopes.

Read **the contract and behavior of the active indicator**. You may keep the default indicator for connection visibility and add a **readiness capability probe** like the example; avoid exposing two indicators with similar names whose meanings are unclear.

## 7. An Application May Need Multiple Probe Types

Suppose a product has two features:

1. **Read user profiles** from `ou=people`: filter by `uid` and require `cn`, `mail`.
2. **Resolve roles** from `groupOfNames` groups under `ou=groups`: filter `member=<full-user-DN>` and read group `cn`.

A probe that checks only `people` will miss ACL problems on `groups`.

| Feature | Sample Base and Filter | Attributes to Read | Potential Mismatch |
| --- | --- | --- | --- |
| Profile | `ou=people`, `(uid=ldap-probe)` | `uid`, `cn`, `mail` (if required) | `mail` hidden from service account |
| Role groups | `ou=groups`, `(member=<probe-DN>)` | `cn` and permission to search/filter `member` | Account cannot query groups even though users are readable |
| OU structure check | Specific configured OU | `ou`, `objectClass` | Base changed or OU entry deleted |
| Data writes | Create/modify/delete per DN and schema | Write permission, naming rules | **Do not test writes in routine health checks**; reserve for controlled integration/canary tests |

### 7.1. When Checking Group Membership

A group sentinel can use synthetic data:

```ldif
dn: cn=ldap-probe-readers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: ldap-probe-readers
member: uid=ldap-probe,ou=people,dc=example,dc=org
```

If the feature truly relies on **searching groups by `member`**, the group readiness probe should run the corresponding query and verify reading the group's `cn`. A probe that only does a `lookup` by group DN may pass **while searching by `member` is blocked by ACLs**.

Do not treat `memberOf` on user entries as a universal substitute. That attribute may be server/plugin-provided, does not exist in every LDAP directory, and behaves differently from querying `groupOfNames.member` directly.

## 8. Measuring and Interpreting Observation Results

Health status is an aggregate signal, yet troubleshooting requires **latency**, **error types**, and **permission scope** metrics as well.

### 8.1. Sensible Metrics

| Metric | Question | Recommended Tags |
| --- | --- | --- |
| `ldap_connect_probe_total` | Is the endpoint reachable? | `outcome=success/failure` |
| `ldap_bind_probe_total` | Is the default bind identity accepted? | `outcome`, normalized `error_class` |
| `ldap_required_read_probe_total` | Can required data actually be read? | `capability=people/groups`, `outcome` |
| `ldap_required_read_duration_seconds` | How long does the business probe take? | `capability`, `outcome` |
| `ldap_search_errors_total` | Did search fail due to network, ACL, filter, or mapper? | Low-cardinality error group |
| `ldap_probe_up` | Is the required capability healthy? | Defined capability name, never personal DNs |

These names are **application metric suggestions**, not a claim that Spring Boot generates all of them automatically. Use Micrometer `Counter`/`Timer` or your platform's metrics.

**Never place** full DNs, `uid`, email, password, filters containing user data, or hostnames containing sensitive information into metric tags. Use a fixed label set such as `capability=people-read`, `cause=bind|timeout|acl|mapping|missing-probe` with safe categorization.

### 8.2. A Single DOWN Result Does Not Tell the Whole Cause

Example:

```text
ldap.connection:         UP
ldap.bind:               UP
ldap.people.requiredRead: DOWN
ldap.groups.requiredRead: UP
```

This suggests **focusing on the `people` branch**: search base, ACLs on `uid`/`cn`, probe entry, and mapping. Do not start by rotating the bind password when the bind probe is already succeeding.

Conversely:

```text
ldap.connection:         DOWN
ldap.bind:               UNKNOWN / NOT_RUN
ldap.people.requiredRead: UNKNOWN / NOT_RUN
```

In a system with multiple separate probes, downstream layers can be marked **not run** rather than generating countless "permission lost" errors when a connection could not even be opened. For a standalone `HealthIndicator`, the Section 5 example deliberately returns DOWN when the read fails; dashboards can break down causes in more detail.

### 8.3. Bounding Readiness Probe Load

Health endpoints may be polled every few seconds by multiple instances and load balancers. Running a broad LDAP search on every poll can turn the probe itself into a major load source.

Reduce overhead by:

- Using a **test entry with a highly selective filter**, properly indexed on the server.
- Requesting only required attributes and bounding scope.
- Setting timeouts aligned with readiness goals and directory capacity.
- Controlling probe frequency, avoiding synchronized retry storms, and avoiding unnecessary duplicate health endpoints.
- If caching health results with a short TTL, understanding incident detection lag and freshness requirements.
- Coordinating with LDAP administrators to avoid aggressive probing during peak load.

Never execute writes, password changes, or bulk credential checks inside routine health checks.

## 9. Common Failures and How to Identify Them

| Symptom | Likely Interpretation | Next Check |
| --- | --- | --- |
| Port 636 open yet app cannot connect | TLS truststore/hostname/protocol error | Inspect TLS handshake and certificate verification |
| `ContextSource` acquired yet query empty | Wrong base/scope/filter, ACL, deleted fixture, or wrong branch | Re-verify query using the exact bind identity |
| Bind with reader account succeeds yet `cn` missing | Attribute ACL or mapping/returning attributes | Search requesting `cn`, compare with data/schema |
| Root DSE returns data yet `ou=people` unreadable | Root DSE often has different read ACLs from business branches | Probe directly inside the right branch and scope |
| Users readable yet groups empty | `member` not searchable or `ou=groups` outside permissions | Check group search base, ACLs, schema |
| Repository returns object with null fields | Attribute not returned, wrong Java/LDAP mapping name, or converter error | Check `@Attribute(name=...)` and actual returned data |
| Readiness UP yet some users still inaccessible | Sentinel has different ACL from real entries, per-OU ACLs, or inconsistent data | Add representative permission tests / periodic reconciliation |
| Probe DOWN after entry renamed | Probe depended on an unmanaged DN/uid | Manage fixture and sentinel contract |
| Liveness DOWN during LDAP network outage | External dependency mixed into liveness | Move LDAP availability to readiness/appropriate indicator |
| Health logs/responses leak full filter/password | Overly verbose debug logging or returning exception messages to Actuator | Redact, secure endpoints, expose only summary status |
| Health endpoint spikes LDAP load | Broad search, high polling frequency, many instances polling | Use selective filter, reduce frequency, enforce timeouts |

## 10. Independent Verification with `ldapsearch`

A useful way to separate Spring issues from LDAP issues is testing **the exact same service account** with an independent client in an authorized environment.

### 10.1. Root DSE / Basic Connection

```bash
ldapsearch -LLL -x \
  -H "ldaps://ldap.example.org:636" \
  -D "uid=ldap-reader,ou=service,dc=example,dc=org" -W \
  -b "" -s base "(objectClass=*)" \
  namingContexts supportedLDAPVersion
```

This can prove the server returns Root DSE under current permissions, **but it does not verify read access to users under `ou=people`**.

### 10.2. Searching the Entry and Required Attributes

```bash
ldapsearch -LLL -x \
  -H "ldaps://ldap.example.org:636" \
  -D "uid=ldap-reader,ou=service,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s sub \
  "(&(objectClass=inetOrgPerson)(uid=ldap-probe))" \
  dn uid cn
```

Observe:

- Is there **exactly one** `uid=ldap-probe` entry?
- Are both `uid` and `cn` attributes returned?
- Does the search return any ACL/referral/size limit error?
- Are you using the same server/port and principal as the application?
- Is the query a subtree search matching the running code?

`-W` prompts interactively for the password, avoiding placing passwords in commands or shell history. Addresses and DNs in the example are hypothetical. Never run unauthorized tests against a production directory.

**Note:** CLI clients may use a different truststore/certificate configuration than the JVM. `ldapsearch` succeeding does not guarantee Java TLS succeeds; verify both environments.

## 11. Integration Testing the Readiness Probe

Unit tests with Mockito can test branching logic in `HealthIndicator`, **but cannot confirm a real LDAP server permits searching or reading attributes**. Therefore, run integration tests against a directory with matching schema and ACLs.

### 11.1. Test Data

Create a test tree:

```ldif
dn: dc=example,dc=org
objectClass: top
objectClass: domain
dc: example

dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people

dn: uid=ldap-probe,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: ldap-probe
cn: LDAP Read Probe
sn: Probe
```

Configure the `ldap-reader` account and ACL rules specifically on the test server. Never put real personal data or real passwords into fixtures.

### 11.2. JUnit Example with Spring Boot

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.actuate.health.HealthIndicator;
import org.springframework.boot.actuate.health.Status;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;

@SpringBootTest
@ActiveProfiles("test")
class LdapRequiredReadIntegrationTest {

    @Autowired
    @Qualifier("ldapRequiredRead")
    HealthIndicator ldapReadHealth;

    @Test
    void probeIsUpWhenRequiredAttributesAreReadable() {
        assertEquals(Status.UP, ldapReadHealth.health().getStatus());
    }
}
```

The test should run with profile `test` pointing to a test LDAP server seeded with `ldap-probe`. Avoid misconfiguring tests to hit production. Expected DOWN states should be tested in a dedicated setup with ACLs intentionally hiding `cn` or an invalid search base.

### 11.3. Test Scenario Matrix

| Scenario | Expected Result | What Is Verified |
| --- | --- | --- |
| Valid LDAPS server, account can read `uid` and `cn` | Required-read UP | Essential read permissions of probe |
| TCP works yet TLS certificate untrusted | DOWN | Does not bypass TLS failure |
| TLS succeeds, wrong reader password | DOWN | Bind failure caught |
| Reader binds yet cannot search `ou=people` | DOWN | Search/base ACLs |
| Search finds entry yet `cn` hidden | DOWN | Not just counting entries; attributes must be readable |
| Sentinel entry deleted or moved OU | DOWN | Probe data contract |
| Two entries match `uid=ldap-probe` in scope | DOWN | Result must be unambiguous |
| People search succeeds, groups search denied by ACL | People UP, groups DOWN | Per-capability permission split |
| Directory allows reading Root DSE only | Connect/rootDSE may be UP, required-read DOWN | Distinguishing generic vs business checks |
| `LdapTemplate` wired to wrong context source | May report UP/DOWN against wrong target | Verifies wiring and actual URL/base/principal |
| Multiple instances probe simultaneously | Does not overload server | Frequency, indexes, timeouts, pooling |
| Temporary LDAP network outage | Readiness DOWN if LDAP mandatory; liveness stays independent | Service orchestration policy |

Ensure DOWN test cases fail for **the intended reason**, not merely because the test directory wasn't started or TLS wasn't configured. For sensitive authorization logic, also test end-to-end flows through repositories/ODM or Spring Security LDAP so logic outside the probe isn't missed.

## 12. Operational Design: Notifications and Incident Response on Probe Failure

An operational workflow can be defined as:

```mermaid
flowchart TD
    A["Readiness probe"] --> B{"Required LDAP read UP?"}
    B -->|Yes| C["Instance receives traffic"]
    B -->|No| D["Temporarily stop receiving affected traffic"]
    D --> E["Check connect / TLS / bind"]
    E --> F{"Basic layers OK?"}
    F -->|No| G["Investigate network, certificates, credentials"]
    F -->|Yes| H["Check base, filter, ACL, attributes, and fixture"]
    G --> I["Remediate + re-run tests"]
    H --> I
```

Several important rules:

1. **Never recreate users/groups or relax ACLs automatically** just because a health check turns DOWN; those are administrative changes requiring policy, evidence, and proper authorization.
2. If LDAP is a system-wide dependency experiencing an outage, multiple instances reporting readiness DOWN simultaneously is expected. Plan graceful degradation, approved caching, or traffic routing for the product.
3. Base alerting thresholds on sustained failure duration/error ratio to avoid paging on a single transient probe blip.
4. Health endpoints and logs must limit information disclosure: expose only capability type and generic reason, never DNs, credentials, or full queries.
5. After fixing ACLs or truststores, **re-verify business queries**; a green connection indicator alone is not enough to close an incident.
6. When multiple naming contexts, replicas, OUs, or data sources exist, model each required capability explicitly rather than relying on a single "LDAP up" flag.

## 13. Practice Exercises

A service has:

```yaml
spring:
  ldap:
    urls: "ldaps://ldap.lab.example.org:636"
    base: "dc=lab,dc=example,dc=org"
    username: "uid=reader,ou=service,dc=lab,dc=example,dc=org"
    password: "${LDAP_BIND_PASSWORD}"
```

The application must search users under `ou=people` by `uid`, read `cn`, and look up direct `groupOfNames` memberships by `member` under `ou=groups`.

**Question 1.** Opening a TCP connection to port 636 succeeds. Can we conclude users' display names will render properly?

**Question 2.** `getReadOnlyContext()` returns a context successfully. Is that enough to prove the `reader` account can read `cn`?

**Question 3.** Search finds `uid=ldap-probe` and returns `uid` without `cn`. What should readiness be for the name-display feature?

**Question 4.** The people probe is UP while the group probe is DOWN. Should we conclude the entire LDAP server is down?

**Question 5.** When LDAP loses network connectivity, why is it usually bad practice to fail liveness and trigger continuous restarts?

**Question 6.** Is a single sentinel entry sufficient to prove the account can read every entry in the directory?

**Question 7.** If the health check needs to guarantee searching groups by `member`, is checking a `lookup` by group DN enough?

### Suggested Answers

- **1. No.** TCP reachability has not verified TLS, bind, ACLs, search, the `cn` attribute, or mapping.
- **2. No.** Context creation/bind only verifies connectivity and authentication to a certain extent; ACLs for searching/reading `cn` are a separate requirement.
- **3. DOWN** for readiness of the mandatory `cn`-reading capability, even though the entry exists.
- **4. No.** This may reflect ACLs, base/scope, schema, or group-specific configuration; general connectivity may still be healthy.
- **5.** Restarting JVMs does not fix a directory outage, and it creates extra connection load and unnecessary restart loops.
- **6. No.** A sentinel is only a sample; design representative ACLs and additional tests matching actual capabilities and scopes.
- **7. No.** A `lookup` by DN does not prove the account can filter by `member`; it must run the exact member search used by the business logic.

## 14. Key Takeaways

**Connection health checks and required-data read-permission health checks answer two different questions.** TCP, TLS, and a successful bind are foundational, yet **do not prove** the service can search the right branch or receive all attributes under ACLs. With Spring Data LDAP, readiness reflects true serving capability only when the probe tests **the exact same `ContextSource`/bind identity, base DN, filter, scope, and attributes** required in production.

- Use a **stable, synthetic probe entry** and verify exactly one result containing the required attributes.
- Separate **liveness** from external LDAP status; place essential dependencies into **readiness** intentionally.
- Compare built-in LDAP indicators against your application's contract—do not assume one generic indicator is sufficient.
- Protect health endpoints, credentials, logs, and metrics; avoid broad queries or excessive polling frequency.
- Test ACLs/search/TLS against a real directory to verify probe conclusions rather than only mocking repositories.

## References

1. [Spring Boot Actuator — Health Information](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html#actuator.endpoints.health) — health indicators, groups, and health statuses.
2. [Spring Boot Actuator — Kubernetes Probes](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes) — liveness and readiness.
3. [Spring LDAP Reference](https://docs.spring.io/spring-ldap/reference/) — `ContextSource`, `LdapTemplate`, queries, and context management.
4. [Spring LDAP — LDAP Query Builder](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html) — filters, search base/scope, and safe values.
5. [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/) — repositories and Object-Directory Mapping.
6. [RFC 4511 — Lightweight Directory Access Protocol](https://www.rfc-editor.org/rfc/rfc4511.html) — bind, search, and LDAP result codes.
7. [RFC 4512 — LDAP: Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512.html) — LDAP entries, attributes, and schema.
8. [RFC 4513 — LDAP Authentication Methods and Security Mechanisms](https://www.rfc-editor.org/rfc/rfc4513.html).
