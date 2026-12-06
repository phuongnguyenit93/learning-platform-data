# Accounts, JAAS, LDAP, and Broker-Specific Authentication Configuration

> **Chapter:** Security  
> **Scope:** Apache ActiveMQ **Classic** and Apache ActiveMQ **Artemis** in Java/JMS systems. This lesson focuses on client identities, JAAS/LDAP mechanisms, and configuration points that **differ between the two brokers**; authorization examples are used solely to verify that authentication has operational effect.  
> **Goal:** Create dedicated service accounts for producers/consumers; configure Classic `simpleAuthenticationPlugin` or `jaasAuthenticationPlugin`; configure Artemis via `bootstrap.xml`, `login.config`, and `broker.xml`; integrate LDAP securely; use Java JMS/Spring Boot to test valid and invalid credentials, send/receive permissions, and credential rotation.

## 1. Scenario: One Queue, Three Distinct Identities

The `Order API` service sends commands to the `orders.commands` queue, while `Order Worker` consumes commands. Operators should only use controlled administrative accounts, never worker credentials.

| Identity | Business Role | Allowed Actions | Disallowed Actions |
|---|---|---|---|
| `svc-orders-pub` | Producer | Connect and **send** to `orders.commands` | Consume commands, administer queues, read DLQ |
| `svc-orders-cons` | Consumer | Connect and **consume** from `orders.commands` | Publish commands, delete queues, view admin data |
| `broker-admin` | Operations | Provision/monitor per approved permissions | Never use as a shared application credential |
| `unknown-client` | Unassigned identity | No permissions | Cannot connect with invalid or empty credentials |

The access control flow has two gates, not just one:

```mermaid
flowchart LR
    C["JMS client"] -->|"username/password or certificate"| A["Broker authentication<br/>JAAS / properties / LDAP"]
    A -->|"Invalid credential"| X["Reject connection / authentication"]
    A -->|"Valid credential"| P["User principal + roles"]
    P --> Z["Destination authorization"]
    Z -->|"Insufficient permissions"| Y["Deny send / consume / manage"]
    Z -->|"Sufficient permissions"| Q["Permitted Queue / Topic"]
```

- **Authentication:** proves who the client is; typically triggered by username/password in `ConnectionFactory.createConnection(user, pass)` or by a certificate/other security mechanism.
- **Authorization:** checks whether the authenticated principal/roles are permitted to **send, consume, create/delete destinations, browse, or manage**.
- **Transport security:** TLS protects credentials and payloads over the network. JAAS/LDAP **does not automatically enable TLS** between client and broker.
- **Audit:** records which account performed which action. Not every protocol logs full audit details automatically; dedicated logging/metrics policies are required.

**Warning:** a client **connecting successfully** does not prove it has permission to send/consume on a specific queue. Tests must include both **positive** and **negative authorization**.

## 2. Where Does JAAS Fit in Classic and Artemis Architectures?

JAAS (Java Authentication and Authorization Service) defines a **login domain**, such as `ClassicDomain` or `ArtemisProperties`, and a chain of `LoginModule` instances that verify credentials and populate principals/roles.

```text
JMS client
    |
    +-- credentials over broker protocol
           |
           v
     JAAS login domain --------------+
           |                         |
           +-- PropertiesLoginModule |
           +-- LDAPLoginModule       |
           +-- other modules if configured
           |                         |
           v                         |
     Subject (user + roles)          |
           |                         |
           +------------> Broker authorization rules
                                  |
                                  v
                         send / consume / manage
```

Common pitfall: **JAAS `login.config` only defines how to authenticate and map roles**; it does not enforce "producers may only send to `orders.commands`." Destination permissions are still governed by broker security configuration.

### 2.1. File Structure Differences

| Component | ActiveMQ Classic | ActiveMQ Artemis |
|---|---|---|
| Broker authentication config | `<simpleAuthenticationPlugin>` or `<jaasAuthenticationPlugin>` in `activemq.xml` | JAAS security manager selected via `<jaas-security domain="...">` in `bootstrap.xml` |
| JAAS login domain config | `login.config` via `java.security.auth.login.config`/classpath | `etc/login.config` or JVM JAAS path configured by the broker profile |
| Properties module | `org.apache.activemq.jaas.PropertiesLoginModule` | `org.apache.activemq.artemis.spi.core.security.jaas.PropertiesLoginModule` |
| User file key | `org.apache.activemq.jaas.properties.user` | `org.apache.activemq.jaas.properties.user` |
| **Group/role file key** | **`org.apache.activemq.jaas.properties.group`** | **`org.apache.activemq.jaas.properties.role`** |
| LDAP module | `org.apache.activemq.jaas.LDAPLoginModule` | `org.apache.activemq.artemis.spi.core.security.jaas.LDAPLoginModule` |
| Send/receive ACL | `<authorizationPlugin>` / `authorizationMap` | `<security-settings>` / `<security-setting>` in `broker.xml` |
| Destination creation rights | Classic `admin` | Artemis splits `createAddress`, `createDurableQueue`, `createNonDurableQueue`... |
| Broker console/JMX authorization | Additional admin config, may differ from JMS | Separate management security; `manage`/`view`/`edit` and console realm must be verified |

Module names and options look similar but are **not fully equivalent**. Copying Classic's `.group` option to Artemis can cause login to succeed while the user **lacks the expected roles**, or fail configuration depending on the version.

## 3. ActiveMQ Classic: Direct Accounts via `simpleAuthenticationPlugin`

The simplest approach for a lab is placing users directly in the broker configuration. Example **snippet inside `<plugins>` of Classic `activemq.xml`**, not a standalone XML file:

```xml
<!-- Classic activemq.xml; use placeholders in labs only.
     In production, never store plaintext passwords in repos/shared configs. -->
<plugins>
  <simpleAuthenticationPlugin anonymousAccessAllowed="false">
    <users>
      <authenticationUser
          username="svc-orders-pub"
          password="REPLACE_WITH_TEST_SECRET"
          groups="orders-writers"/>
      <authenticationUser
          username="svc-orders-cons"
          password="REPLACE_WITH_TEST_SECRET"
          groups="orders-readers"/>
      <authenticationUser
          username="broker-admin"
          password="REPLACE_WITH_ADMIN_SECRET"
          groups="ops-admin"/>
    </users>
  </simpleAuthenticationPlugin>
</plugins>
```

This is an **authentication mechanism**: the broker compares username/password and assigns the corresponding group principals. `anonymousAccessAllowed="false"` prevents automatic guest identity creation when a client omits credentials.

**Limitations:**

1. Plaintext credentials sit in configuration files and are easily exposed via backups, container images, secret scanning, or support tools. Use only in labs or deployments with strict secret injection/protection workflows.
2. Editing XML requires following actual reload/restart lifecycles; do not assume user/password changes take effect immediately on file save.
3. `groups="orders-writers"` does not create send permissions on its own; an **authorization plugin** is required.
4. Do not configure both the simple plugin and the JAAS plugin together just to "increase security"; the authentication sequence and mechanism must be explicitly designed.

### 3.1. Accompanying Classic Authorization for This Lab

This is a **plugin snippet placed/added inside the same `<plugins>` element**, not a second independent `<plugins>` block:

```xml
<authorizationPlugin>
  <map>
    <authorizationMap>
      <authorizationEntries>
        <authorizationEntry
            queue="orders.commands"
            read="orders-readers,ops-admin"
            write="orders-writers,ops-admin"
            admin="ops-admin"/>

        <authorizationEntry
            queue="ActiveMQ.DLQ"
            read="ops-admin"
            write="ops-admin"
            admin="ops-admin"/>

        <!-- Advisory destinations may be created as a side effect.
             Allow creation if clients need them, but do not grant broad
             Advisory read access to regular applications. -->
        <authorizationEntry
            topic="ActiveMQ.Advisory.>"
            read="ops-admin"
            write="ops-admin"
            admin="orders-writers,orders-readers,ops-admin"/>
      </authorizationEntries>
      <tempDestinationAuthorizationEntry>
        <tempDestinationAuthorizationEntry
            read="ops-admin" write="ops-admin" admin="ops-admin"/>
      </tempDestinationAuthorizationEntry>
    </authorizationMap>
  </map>
</authorizationPlugin>
```

**Expected outcomes:**

- `svc-orders-pub` can **write** to `orders.commands` but has no **read** permission.
- `svc-orders-cons` can **read** but has no **write** permission.
- `broker-admin` has administrative permissions **within the scope of the listed destinations**, not necessarily across all destinations on the broker.
- Only the admin role can read the DLQ in this example.

**Points to verify:** Classic uses `read/write/admin` per destination; `admin` also governs *lazy creation* of destinations. Advisory destinations are created by the broker/clients as side effects of operations, so overly narrow Advisory ACLs can cause secondary client errors, while `read="*"` can leak topology metadata. Never grant broad wildcards without testing.

If you need a policy covering all destinations, design default/wildcard entries with deny-by-default according to real broker policy; do **not** assume three ACL lines in an example describe the entire security posture of a production broker.

### 3.2. Testing Positive and Negative Cases in Classic

Run with a Classic client compatible with the broker:

1. Log in as `svc-orders-pub` with the right password -> connection succeeds.
2. Producer sends to `orders.commands` -> succeeds if the destination is provisioned and ACLs are valid.
3. Same account attempts `createConsumer` on the queue -> must be **denied**.
4. `svc-orders-cons` attempts consume -> succeeds; attempts send -> denied.
5. Wrong password / missing credentials -> authentication denied.
6. Regular client attempts to read `ActiveMQ.DLQ` -> denied.

Separate **authentication failure** (unable to log in) from **authorization failure** (logged in, but operation denied). Do not treat `receive()==null` as proof of denial: the queue may simply be empty.

## 4. ActiveMQ Classic: JAAS `PropertiesLoginModule` Instead of XML-Embedded Accounts

When separating accounts from `activemq.xml`, configure the JAAS plugin:

```xml
<!-- Classic activemq.xml, inside <plugins>.
     Replaces simpleAuthenticationPlugin; do not stack unintentionally. -->
<jaasAuthenticationPlugin configuration="ClassicDomain"/>
```

`ClassicDomain` must exactly match an entry in the `login.config` loaded by the broker JVM. Example:

```text
ClassicDomain {
    org.apache.activemq.jaas.PropertiesLoginModule required
        org.apache.activemq.jaas.properties.user="users.properties"
        org.apache.activemq.jaas.properties.group="groups.properties"
        reload=true
        debug=false;
};
```

`users.properties` — **structural template**; replace credentials with test secrets from a secure deployment channel:

```properties
svc-orders-pub=REPLACE_WITH_TEST_SECRET
svc-orders-cons=REPLACE_WITH_TEST_SECRET
broker-admin=REPLACE_WITH_ADMIN_SECRET
```

`groups.properties` — group on the left, **list of usernames** on the right:

```properties
orders-writers=svc-orders-pub
orders-readers=svc-orders-cons
ops-admin=broker-admin
```

**Linkage chain:**

```text
JMS createConnection("svc-orders-pub", password)
    -> Classic JAAS login domain "ClassicDomain"
    -> PropertiesLoginModule reads users.properties
    -> GroupPrincipal("orders-writers") from groups.properties
    -> authorizationPlugin checks write on orders.commands
```

The JAAS plugin handles **authentication**; retain the corresponding `authorizationPlugin` (as in Section 3.1). If authorization is omitted or ACLs are overly broad, "logging in with JAAS" does not provide least privilege.

### 4.1. Loading `login.config` in the Right JVM

You can set the system property **when starting the broker**, not on the producer:

```text
-Djava.security.auth.login.config=/secure/config/classic-login.config
```

In Java `login.config`, property filenames may be resolved via resource/classpath or the module's path resolution rules. Check your broker distribution, classloader, and running configuration. Do not assume the process working directory equals the directory containing `login.config`.

**Production trap:** passing `-Djava.security.auth.login.config` **only to the client JVM** does not change the broker's JAAS login domain. The broker must load the file and modules on the broker's own classpath.

### 4.2. `reload=true` Is Not Instant Session Management

Classic `PropertiesLoginModule` (since 5.12) supports `reload=true` to reload credential/role files when modified. When disabled, they are typically loaded at broker startup.

Even when reload works, **already-authenticated Connections may remain open** and keep their security context; do not assume removing a user from a file immediately drops all open sockets. For emergency revocation, control Connection sessions, trigger restarts/reconnects, and re-verify effective permissions.

## 5. Classic + LDAP: Authenticate via Directory, Keep ACLs at the Broker

For organizations using Active Directory/OpenLDAP, JAAS can look up users and roles in LDAP. Diagram:

```mermaid
sequenceDiagram
    participant C as Classic JMS client
    participant B as Classic broker
    participant L as LDAP directory
    C->>B: username/password
    B->>L: bind service account + search user DN
    L-->>B: User DN
    B->>L: verify credentials + search groups
    L-->>B: Roles / Group principals
    B->>B: authorizationPlugin checks destination ACL
    B-->>C: auth status and per-operation permissions
```

Classic JAAS plugin configuration:

```xml
<!-- Classic activemq.xml, inside <plugins> -->
<jaasAuthenticationPlugin configuration="ClassicLdapDomain"/>
```

Example `login.config` for a `groupOfNames`-style directory storing group members by **full user DN**:

```text
ClassicLdapDomain {
    org.apache.activemq.jaas.LDAPLoginModule required
        initialContextFactory="com.sun.jndi.ldap.LdapCtxFactory"
        connectionURL="ldaps://ldap.internal.example:636"
        authentication="simple"
        connectionUsername="cn=mq-bind,ou=ServiceAccounts,dc=example,dc=org"
        connectionPassword="INJECT_SECRET_AT_DEPLOYMENT"
        userBase="ou=People,dc=example,dc=org"
        userSearchMatching="(uid={0})"
        userSearchSubtree=true
        roleBase="ou=Groups,dc=example,dc=org"
        roleName="cn"
        roleSearchMatching="(member={0})"
        roleSearchSubtree=true;
};
```

- `userBase` is the root DN for user searches; `(uid={0})` uses the client's username to build the filter.
- `roleBase` is the root DN containing groups; `roleSearchMatching="(member={0})"` matches the **full user DN** when the directory stores DNs in `member`.
- `roleName="cn"` extracts the group name as the role. If a group has `cn=orders-writers`, the role must **exactly match** `orders-writers` in Classic ACLs.
- `connectionUsername` is the **broker bind account** used to query the directory, not an application service account.
- `connectionPassword` in this snippet **does not automatically read environment variables**. It is only a placeholder: securely inject/template the secret **before** the broker loads the file, or use a verified secret integration mechanism.

**Do not treat the sample config as ready-to-use LDAP config.** Directories may use `sAMAccountName` instead of `uid`, `memberOf` attributes on users, nested groups, different DNs, or restricted search ACLs. Adapt filters to your **actual schema**, verify bind/TLS, and test mappings.

### 5.1. LDAP Auth vs. LDAP Authorization Map

Classic `LDAPLoginModule` uses the directory to **authenticate and produce group principals**. Destination ACLs can still live in **`authorizationPlugin` with an XML map** as shown in Section 3.1.

If you want **destination ACLs stored in LDAP as well**, Classic provides mechanisms like `LDAPAuthorizationMap` or `cachedLDAPAuthorizationMap` depending on version. This is **a separate configuration**, not enabled automatically just by using `LDAPLoginModule`. Do not mix Artemis class names or ACL formats into Classic without verifying directory structure.

### 5.2. LDAP Service Account and Least Privilege

The bind account only needs **read/search** access on the user/group subtrees required for authentication. Do not grant the broker permission to modify groups or passwords. In production networks:

- Use **LDAPS or LDAP + StartTLS** as supported by the module/JNDI and directory.
- Configure a trusted truststore for the **broker JVM** and verify certificates/hostnames.
- Set bounded connect/read timeouts; never let login requests hang indefinitely.
- Put directory filters and role mappings under reviewed security contracts.
- Never log bind passwords, user passwords, or sensitive raw DNs in debug logs.

## 6. Artemis: Three Configuration Pieces That Must Not Be Put in the Wrong File

Artemis uses a JAAS Security Manager and defines permissions in broker XML:

```text
Artemis broker instance
  |
  +-- etc/bootstrap.xml
  |     +-- <jaas-security domain="ArtemisProperties"/>
  |
  +-- etc/login.config
  |     +-- ArtemisProperties { PropertiesLoginModule ...; };
  |
  +-- etc/artemis-users.properties
  |     +-- username -> password/hash
  |
  +-- etc/artemis-roles.properties
  |     +-- role -> comma-separated usernames
  |
  +-- etc/broker.xml
        +-- <security-enabled>true</security-enabled>
        +-- <security-settings><security-setting ...>
        +-- addresses/queues/acceptors
```

**Difference from Classic:** do not put Classic's `<jaasAuthenticationPlugin>` into Artemis `broker.xml`. Artemis `<jaas-security>` lives in `bootstrap.xml` (or is controlled by system properties depending on version), while `send/consume/create*` permissions live in `broker.xml`.

### 6.1. Selecting the JAAS Domain in `bootstrap.xml`

In the broker instance's existing bootstrap file:

```xml
<!-- Place in the security-manager configuration of bootstrap.xml
     per existing structure; do not create two security managers. -->
<jaas-security domain="ArtemisProperties"/>
```

`ArtemisProperties` must match the entry name in `login.config`. The JAAS file path is usually set via a JVM option in the Artemis broker profile or startup arguments; for example:

```text
-Djava.security.auth.login.config=/opt/artemis-instance/etc/login.config
```

Editing `bootstrap.xml` without editing `login.config`, or editing only `broker.xml` expecting the login module to change, can break authentication.

### 6.2. Artemis `PropertiesLoginModule` and Role File

`login.config`:

```text
ArtemisProperties {
    org.apache.activemq.artemis.spi.core.security.jaas.PropertiesLoginModule required
        debug=false
        reload=true
        org.apache.activemq.jaas.properties.user="artemis-users.properties"
        org.apache.activemq.jaas.properties.role="artemis-roles.properties";
};
```

`artemis-users.properties`:

```properties
svc-orders-pub=REPLACE_WITH_HASH_OR_TEST_SECRET
svc-orders-cons=REPLACE_WITH_HASH_OR_TEST_SECRET
broker-admin=REPLACE_WITH_HASH_OR_TEST_SECRET
```

`artemis-roles.properties`:

```properties
orders-writers=svc-orders-pub
orders-readers=svc-orders-cons
ops-admin=broker-admin
```

**Distinctions to memorize:**

- Classic `PropertiesLoginModule` uses **`org.apache.activemq.jaas.properties.group`**.
- Artemis `PropertiesLoginModule` uses **`org.apache.activemq.jaas.properties.role`**.
- Both property file formats here map **`roleName=username1,username2`**; do not reverse it to `username=role`.
- `reload=true` depends on login module/version support and does not mean credentials are revoked on already-active Connections.

### 6.3. Do Not Store Plaintext Passwords in Artemis Production

Artemis supports storing password hashes in `artemis-users.properties` using the `ENC(...)` syntax interpreted by the corresponding codec. Do not type a fake hash into the file and expect login to work.

For a running broker instance, the Artemis CLI provides user management commands such as `artemis user add`, `user reset`, and `user remove` depending on version. Use the CLI/admin interface for the exact **broker instance**, appropriate filesystem permissions, and your organization's secrets workflow to create/update hashes; then verify actual user login.

Distinguish **password hashing** (one-way verification of credentials) from **reversible masking/encoding** of configuration values. Do not assume the literal `ENC(...)` wrapper guarantees overall credential safety or allows omitting TLS.

## 7. Artemis: Enabling Authentication and Turning Roles into Real Permissions

In Artemis `broker.xml`, set **`security-enabled`** and per-address ACLs. Example for pre-existing queues:

```xml
<!-- Fragment inside <core> of Artemis broker.xml. -->
<security-enabled>true</security-enabled>

<security-settings>
    <!-- By default only ops-admin can operate.
         More specific rules below do not inherit permissions from #. -->
    <security-setting match="#">
        <permission type="send" roles="ops-admin"/>
        <permission type="consume" roles="ops-admin"/>
        <permission type="browse" roles="ops-admin"/>
        <permission type="createAddress" roles="ops-admin"/>
        <permission type="createDurableQueue" roles="ops-admin"/>
        <permission type="deleteAddress" roles="ops-admin"/>
        <permission type="deleteDurableQueue" roles="ops-admin"/>
    </security-setting>

    <!-- Exact policy for orders.commands. -->
    <security-setting match="orders.commands">
        <permission type="send" roles="orders-writers,ops-admin"/>
        <permission type="consume" roles="orders-readers,ops-admin"/>
        <permission type="browse" roles="ops-admin"/>
        <permission type="createAddress" roles="ops-admin"/>
        <permission type="createDurableQueue" roles="ops-admin"/>
        <permission type="deleteAddress" roles="ops-admin"/>
        <permission type="deleteDurableQueue" roles="ops-admin"/>
    </security-setting>

    <security-setting match="DLQ">
        <permission type="send" roles="ops-admin"/>
        <permission type="consume" roles="ops-admin"/>
        <permission type="browse" roles="ops-admin"/>
    </security-setting>
</security-settings>

<addresses>
    <address name="orders.commands">
        <anycast>
            <queue name="orders.commands" durable="true"/>
        </anycast>
    </address>
    <address name="DLQ">
        <anycast>
            <queue name="DLQ" durable="true"/>
        </anycast>
    </address>
</addresses>
```

**Meaning:**

1. `security-enabled=true` keeps security checks enabled. Disabling `security-enabled` to "fix login errors" is extremely dangerous.
2. `send` and `consume` separate producers and consumers. `browse` allows inspecting queues without removing messages; it can also expose payloads, so do not grant it to producers by default.
3. `createAddress`/`createDurableQueue` control address/queue creation. This example **pre-provisions queues** in XML, so producer/consumer services do not need resource creation rights.
4. `match="orders.commands"` is **more specific** than `match="#"`, and Artemis **does not automatically inherit permissions** from broader rules; admin permissions are explicitly listed to preserve them.
5. `DLQ` may still require broker-internal routing/auto-create and an appropriate security policy. If the broker manages dead-lettering internally, you do not automatically have to grant DLQ send permission to every app.
6. Console/JMX/management-message administration is **a separate permission plane**; this snippet is not a complete management security policy.

### 7.1. Do Not Confuse FQQN with Address ACLs

Artemis can authorize **consume/browse** specifically by Fully Qualified Queue Name, e.g., `orders.events::billing.orders`, when an address has multiple queues. However:

- `send` to a **shared address** can route to multiple queues; an FQQN security rule does not replace controlling send permission on the address.
- FQQN wildcard matching differs from standard address rule matching; use exact FQQNs when targeting them.
- With a single queue `orders.commands` sharing the address name, the Section 7 example suffices to understand the core mechanism.

**A selector like `tenantId = 'tenant-17'` is neither authentication nor an ACL**: a client with broad consume permission can change its selector.

## 8. Artemis + LDAP: JAAS Login Module with User DNs and Group Mapping

If an enterprise uses LDAP, replace `ArtemisProperties` with the LDAP domain declared in the broker, for example:

```xml
<!-- bootstrap.xml: replace existing domain; do not declare duplicates -->
<jaas-security domain="ArtemisLdap"/>
```

In `login.config`, example for a directory using `groupOfNames` where `member` holds the full user DN:

```text
ArtemisLdap {
    org.apache.activemq.artemis.spi.core.security.jaas.LDAPLoginModule required
        initialContextFactory="com.sun.jndi.ldap.LdapCtxFactory"
        connectionURL="ldaps://ldap.internal.example:636"
        connectionProtocol=""
        authentication="simple"
        connectionUsername="cn=mq-bind,ou=ServiceAccounts,dc=example,dc=org"
        connectionPassword="INJECT_SECRET_AT_DEPLOYMENT"
        connectionTimeout="5000"
        readTimeout="5000"
        userBase="ou=People,dc=example,dc=org"
        userSearchMatching="(uid={0})"
        userSearchSubtree=true
        roleBase="ou=Groups,dc=example,dc=org"
        roleName="cn"
        roleSearchMatching="(member={0})"
        roleSearchSubtree=true;
};
```

Artemis-specific notes:

- This `LDAPLoginModule` belongs to package **`org.apache.activemq.artemis.spi.core.security.jaas`**, distinct from Classic.
- `connectionProtocol=""` is an option documented by Artemis for this module; do not copy `connectionProtocol=s` from legacy Classic examples into a modern Artemis broker.
- `ldaps://...` requires the **broker JVM to trust the LDAP server certificate**. Never disable TLS verification to work around truststore errors; fix the trust chain, hostname, and JNDI SSL configuration.
- `userSearchMatching` and `roleSearchMatching` must match your LDAP schema and search permissions. For AD, examine `sAMAccountName`, `memberOf`, referrals, nested groups, and how roles map. Never copy demo filters into production if your directory differs.
- `connectionTimeout` and `readTimeout` provide bounded failure when the directory is slow, but values must be tuned against latency/availability targets.
- `connectionPassword` is a **placeholder**, not environment-variable syntax. Inject secrets via a controlled deployment/secret manager before the broker reads the login config.

**Distinguish authentication and authorization again:** the LDAP module supplies users/roles such as `orders-writers`. `broker.xml` still needs `<security-settings>` using those exact role names. If LDAP returns `cn=app-queue-publishers` while the ACL expects `orders-writers`, login may succeed while send is denied. Artemis supports broker-side role mapping when external roles must be mapped to internal roles; test real role mappings, not just successful binds.

### 8.1. When LDAP Returns No Groups

Common causes:

1. User search finds the right DN and password is accepted, but the role search filter mismatches the schema.
2. The bind account lacks permission to read group memberships.
3. Groups reside outside `roleBase`.
4. Nested groups are not expanded per configuration.
5. The module returns a DN/attribute different from the role value in security settings.

Result: the client **authenticates** but **has no roles to authorize**. When investigating, separate identity validation logs from role resolution logs; do not rush to grant `roles="*"` just to make tests pass.

### 8.2. LDAP Outages, Caching, and Fail-Closed Behavior

Some Artemis versions cache authentication/authorization to reduce directory load. When LDAP is unavailable, behavior depends on configured cache TTL/invalidation and policies. Do not assume every cache hit means the account is still valid or that LDAP role changes take effect immediately.

Define clear policies for:

- Behavior on directory timeout: fail closed or use valid unexpired cache?
- Emergency revocation of an account with compromised credentials.
- Revocation propagation delay on existing Connections.
- Verified cache invalidation and restart procedures.
- Alerting when LDAP is unreachable, role mappings are unexpectedly empty, or authentication failures spike.

**Do not add `GuestLoginModule` in production just so "login still works when LDAP is down."** This can open unintended access paths.

## 9. JAAS Control Flags: `required`, `requisite`, `sufficient`, `optional`

A JAAS domain can contain **multiple LoginModules**. Control flags govern the overall outcome:

| Flag | Short Meaning | Risk When Misconfigured |
|---|---|---|
| `required` | Module must succeed; if it fails, evaluation continues down the chain and then fails overall | Failure may be logged after subsequent modules; understand the full chain |
| `requisite` | Module must succeed; on failure, terminates the chain immediately | Wrong ordering prevents reaching intended modules |
| `sufficient` | On success (with no prior `required`/`requisite` failure), may return success immediately | A guest fallback placed after a failed module can accept wrong passwords |
| `optional` | Module may succeed or fail depending on the overall combination | A lone optional module can lead to policy misunderstandings |

### 9.1. The `GuestLoginModule` Trap

A configuration like the following can turn **invalid credentials** into a guest user if the guest module is allowed to succeed:

```text
DemoUnsafeDomain {
    org.apache.activemq.artemis.spi.core.security.jaas.PropertiesLoginModule sufficient
        org.apache.activemq.jaas.properties.user="artemis-users.properties"
        org.apache.activemq.jaas.properties.role="artemis-roles.properties";
    org.apache.activemq.artemis.spi.core.security.jaas.GuestLoginModule sufficient
        org.apache.activemq.jaas.guest.user="guest"
        org.apache.activemq.jaas.guest.role="guests";
};
```

**This is an anti-pattern—do not deploy to production.** If guest access is genuinely needed for clients **with no credentials**, Artemis provides `credentialsInvalidate=true` on `GuestLoginModule` along with documented ordering/control flags so **a wrong password does not fall back to guest**. For sensitive production brokers, the simplest approach is **no guest domain at all**.

Never let a user rejected by LDAP fall through to an unintended local admin fallback. Every fallback requires explicit design, threat modeling, and negative tests for wrong passwords, disabled accounts, and revoked roles.

## 10. Java JMS: Connecting with Credentials, Testing Send and Receive Permissions

The examples below use Jakarta Messaging 3.x (`jakarta.jms`) with a provider `ConnectionFactory` suitable for Classic/Artemis. Broker URL/ConnectionFactory creation is provider-specific and configured externally.

### 10.1. Producer Using a Service Account

```java
import jakarta.jms.Connection;
import jakarta.jms.ConnectionFactory;
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSException;
import jakarta.jms.MessageProducer;
import jakarta.jms.Queue;
import jakarta.jms.Session;
import jakarta.jms.TextMessage;

public final class AuthenticatedOrderPublisher {

    public static void send(
            ConnectionFactory factory,
            String username,
            String password,
            String orderId) throws JMSException {

        Connection connection = factory.createConnection(username, password);
        try {
            Session session = connection.createSession(
                false, Session.AUTO_ACKNOWLEDGE);
            try {
                Queue queue = session.createQueue("orders.commands");
                MessageProducer producer = session.createProducer(queue);
                try {
                    producer.setDeliveryMode(DeliveryMode.PERSISTENT);

                    TextMessage m = session.createTextMessage(orderId);
                    m.setStringProperty("eventType", "CreateOrder");
                    m.setStringProperty("eventId", "create:" + orderId);

                    producer.send(m); // This is where send permission is checked.
                } finally {
                    producer.close();
                }
            } finally {
                session.close();
            }
        } finally {
            connection.close();
        }
    }

}
```

This is a utility class with a real `send(...)` method, not a standalone `main` program: the caller supplies the provider `ConnectionFactory` and credentials via secure configuration. In Spring Boot, use `JmsTemplate` backed by a configured broker `ConnectionFactory` with user/password; do not open a new Connection on every publish.

### 10.2. Consumer Using a Separate Account

```java
import jakarta.jms.Connection;
import jakarta.jms.ConnectionFactory;
import jakarta.jms.JMSException;
import jakarta.jms.Message;
import jakarta.jms.MessageConsumer;
import jakarta.jms.Queue;
import jakarta.jms.Session;

public final class AuthenticatedOrderConsumer {

    public static Message receiveOne(
            ConnectionFactory factory,
            String username,
            String password) throws JMSException {

        Connection connection = factory.createConnection(username, password);
        try {
            Session session = connection.createSession(
                true, Session.SESSION_TRANSACTED);
            try {
                Queue queue = session.createQueue("orders.commands");
                MessageConsumer consumer = session.createConsumer(queue);
                try {
                    connection.start();

                    Message m = consumer.receive(3_000L);
                    if (m != null) {
                        // Demo: commit immediately. Production must execute
                        // idempotent business effects before JMS commit.
                        session.commit();
                    }
                    return m;
                } finally {
                    consumer.close();
                }
            } finally {
                session.close();
            }
        } finally {
            connection.close();
        }
    }
}
```

**Permission check:** with `svc-orders-cons`, creating the consumer and receiving succeed; using `svc-orders-pub` for `createConsumer` must trigger an **authorization failure** per provider/broker. JMS exceptions may occur at `createConsumer`, `start`, `send`, or when the broker processes the request; do not write brittle tests assuming it happens on a single specific line.

With an account using a wrong password, the error may surface immediately on `createConnection` or during connection initialization/start depending on client/protocol. A `JMSException` carries a linked cause/security error; never log the password while investigating.

### 10.3. Do Not Put Credentials in URLs or Logs

Do not embed `username:password@host` into broker URLs unless required by a client library with proper masking in place. Prefer `ConnectionFactory.createConnection(user, pass)` or a provider factory whose credentials are injected via a secret manager. Avoid printing `ConnectionFactory.toString()` if the implementation might expose sensitive connection details.

## 11. Spring Boot: Passing Different Accounts for Classic and Artemis

Spring Boot only configures **client credentials**; it does not replace broker JAAS.

### 11.1. Artemis Client — Spring Boot 3

```yaml
spring:
  artemis:
    mode: native
    broker-url: tcp://127.0.0.1:61616
    user: ${JMS_USERNAME}
    password: ${JMS_PASSWORD}
```

### 11.2. Classic Client — Spring Boot 3

```yaml
spring:
  activemq:
    broker-url: tcp://127.0.0.1:61616
    user: ${JMS_USERNAME}
    password: ${JMS_PASSWORD}
```

Use **one client provider version matching the application**: Spring Boot 3 uses `jakarta.jms`, so do not mix a legacy Classic 5.x client supporting only `javax.jms` into Boot 3 code.

The environment variables `JMS_USERNAME`/`JMS_PASSWORD` are resolved by Spring **in the application JVM**. They are **not automatically forwarded** into broker JAAS `login.config`. In Kubernetes/VM deployments, secrets should be protected by a secret manager/OS permissions and kept out of Git, images, `docker inspect`/command lines, and log files.

### 11.3. Do Not Use One Admin Account for All Microservices

A publisher service only needs `send`; a consumer only needs `consume`. If everything uses `broker-admin`:

- Compromising one application credential can lead to reading/deleting any queue or DLQ.
- Audit logs cannot distinguish which service performed an action.
- Rotating the password for one service forces restarts across unrelated services.
- A misconfiguration can cause a client to auto-create destinations outside its intended scope.

Per-service/per-role accounts, least privilege, and independent rotation limit the blast radius.

## 12. Broker TLS and LDAP TLS Are Two Separate Hops

```text
[Java JMS client] --TLS 1--> [ActiveMQ broker]
                                   |
                                   +--TLS 2--> [LDAP/AD directory]
```

- **TLS 1** protects credentials/payloads between the JMS client and the broker (Classic `ssl://` transport or Artemis TLS-enabled acceptor, depending on protocol/client).
- **TLS 2** protects LDAP bind credentials and directory queries. Use `ldaps://...` or StartTLS supported by the module/JNDI, with truststore/hostname validation on the broker JVM.
- **Authentication** verifies username/password/subject; **authorization** checks roles; neither replaces encrypting the transport channel.

If you enable JMS TLS while the broker still queries LDAP over plaintext `ldap://`, bind secrets may still be exposed on the broker–directory segment. If you enable LDAPS while JMS clients connect over unencrypted `tcp://`, client credentials remain exposed on the first hop.

### 12.1. Certificates and Truststores Must Be Owned by the Right JVM

For the broker to trust the LDAP server, configure the truststore/cert chain on the **broker JVM** or a verified JNDI mechanism; configuring a truststore on the **JMS application JVM** does not help the broker verify the LDAP server.

Some environments require LDAPS hostname verification/matching certificate SANs. Never disable certificate checking or set trust-all as a "quick fix."

### 12.2. Do Not Confuse mTLS with JAAS User/Password

Artemis can configure a certificate-based JAAS domain alongside password-based domains, but it requires a dedicated module/certificate mapping. Do not assume enabling `sslEnabled=true` automatically generates users/roles from client certificates; requiring client certificates and mapping certificate DNs to broker principals are distinct steps.

## 13. Account Lifecycle, Secret Rotation, and Revocation

A system with correct accounts at deploy time but no rotation/revocation runbook is not yet sufficiently secure.

### 13.1. Safe Rotation Procedure

1. Inventory services using the credential, broker endpoints, and permissions.
2. Create the new credential via the secrets workflow; prefer **parallel new accounts** when the system/LDAP does not support two simultaneous passwords.
3. Grant minimal roles/ACLs to the new account; test connect/send/consume against a test destination.
4. Update secrets on the client apps, perform a rolling restart/reconnect, and check broker connection identities.
5. Confirm all instances use the new account; revoke the old account and close any remaining connections/sessions.
6. Run negative tests with the old credential; verify audits and security cache invalidation.
7. Record the change audit **without storing passwords**.

Changing a properties file or LDAP role does not immediately strip permissions from an open Connection. For urgent revocation, combine **closing Connections**, cache invalidation, and broker/client reconnects as supported by your version.

### 13.2. Directory Outages, Caching, and Never Falling Back to Anonymous

If LDAP is unavailable:

- New logins may fail or slow down; configure bounded timeouts.
- Existing open Connections may continue operating per current authorization state/cache.
- Do not enable `GuestLoginModule` or `anonymousAccessAllowed` for "zero disruption" without a proper threat model and deny ACLs.
- Alerts must distinguish bad passwords, missing roles, and directory timeouts.
- Recovery tests should cover LDAP down, LDAP restored, account disabled, and role revoked.

### 13.3. Beyond JMS Lies the Admin/Management Plane

JMX, the web console, Hawtio, management addresses/APIs, exporters, and broker bridges/network connectors are distinct entry points. They may use separate credentials/realms and permissions. Do not claim "JAAS is done so the whole broker is protected" without auditing:

- Console login and authorization;
- Remote JMX access;
- Broker-to-broker connection credentials;
- AMQP/STOMP/OpenWire/Core acceptors and anonymous mechanisms;
- Advisory/management destinations;
- Secrets in backups, logs, and monitoring.

## 14. Verification Suite with Clear Criteria

Run **on a dedicated Classic or Artemis staging broker**, never in production. Provision `orders.commands` before testing so queue-creation permission errors are not mixed with send/consume errors. For Artemis, prepare the role file/JAAS/`security-settings` as above. For Classic, choose **one** mechanism—simple or JAAS—and keep the authorization map.

### Test A — Authentication: Valid Password, Wrong Password, No Credentials

1. Connect using `svc-orders-pub` and a valid password.
2. Retry the same username with an invalid password.
3. Retry with no credentials.
4. Record the failure category: authentication failure at create/start/handshake.
5. Check broker logs to ensure passwords are not printed.

**PASS:** only valid credentials are authenticated by the broker; no unintended guest/anonymous fallback occurs.

### Test B — Authorization: Producer Only Sends, Consumer Only Consumes

1. `svc-orders-pub` sends a test message to `orders.commands`; must succeed.
2. Same user creates a consumer on that queue; must be denied.
3. `svc-orders-cons` receives a message; must succeed.
4. Same user attempts to publish to the queue; must be denied.
5. Both accounts attempt to browse the DLQ; must be denied if policy grants no permission.

**PASS:** successful authentication is clearly separated from authorization denial on specific operations.

### Test C — Classic Simple Authentication vs. JAAS Properties

1. Use `simpleAuthenticationPlugin` on the test Classic broker and run A/B.
2. Switch to `jaasAuthenticationPlugin configuration="ClassicDomain"` and the two properties files.
3. Restart the broker per lifecycle requirements.
4. Repeat A/B and verify exact group names.
5. Modify `groups.properties` in the test environment; observe the difference with `reload=true` vs. without reload, including existing connections.

**PASS:** confirms the identity store changes while destination ACLs remain governed by the authorization plugin.

### Test D — Artemis Role File: `.group` vs. `.role` Key Mistake

1. Use Artemis `PropertiesLoginModule` with the correct `org.apache.activemq.jaas.properties.role` option.
2. Confirm `svc-orders-pub` gets role `orders-writers` and can send.
3. On a clean test broker, intentionally use Classic's **`.group`** option instead of `.role`.
4. Observe warnings/login/role resolution and authorization behavior.
5. Restore the correct option, reload broker config, and retest.

**PASS:** confirms you cannot copy Classic's JAAS properties module configuration verbatim to Artemis.

### Test E — LDAP User Bind Succeeds, Role Mapping Fails

1. Set up a test directory with user `svc-orders-pub` and group `orders-writers`.
2. Use the LDAP JAAS login domain and confirm user bind succeeds.
3. Change `roleBase` or `roleSearchMatching` to a non-matching value.
4. Verify login can succeed while send is denied due to missing roles.
5. Restore the mapping and verify roles and ACLs align again.

**PASS:** provides separate proof for **credential authentication** and **role-based authorization**.

### Test F — LDAP Timeout and User Revocation

1. Enable LDAP with reasonable connect/read timeouts on the test broker.
2. Cut the broker–LDAP link in a controlled way and attempt a new login.
3. Restore LDAP and verify logins recover.
4. Disable the account in the directory; test new logins and existing live connections.
5. Using the broker's supported mechanism, invalidate/close connections and retest.

**PASS:** no anonymous fallback; demonstrates cache and connection lifecycle boundaries.

### Test G — Independent TLS on Both Hops

1. Enable client–broker TLS and use a valid client truststore.
2. Test a client with a truststore missing the CA; connection must fail at the TLS handshake.
3. Enable broker–LDAP LDAPS; verify the broker truststore holds the right CA.
4. Test the broker with a wrong LDAP truststore in staging; observe the distinct error.
5. Restore both hops and rerun A/B.

**PASS:** distinguishes TLS handshake failures from wrong passwords or missing roles.

### Test H — No Accidental Grant of Destination Creation or DLQ Access

1. With standard producer/consumer clients, send/receive on provisioned `orders.commands`: succeeds per role.
2. Attempt to create a new unauthorized queue; must be denied.
3. Attempt to browse/consume `DLQ`; must be denied.
4. Verify advisory/management operations are not over-exposed.
5. Audit specific authorization maps/security-settings and wildcard defaults.

**PASS:** creation/deletion rights and DLQ inspection rights are not implicitly granted just because a user can send/consume.

### Reporting Matrix

| Case | Broker | Identity | Operation | Expected | Actual |
|---|---|---|---|---|---|
| A1 | Classic/Artemis | svc-orders-pub valid pass | Connect | Allow | |
| A2 | Classic/Artemis | svc-orders-pub wrong pass | Connect | Deny | |
| A3 | Classic/Artemis | Anonymous | Connect | Deny | |
| B1 | Classic/Artemis | svc-orders-pub | Send orders.commands | Allow | |
| B2 | Classic/Artemis | svc-orders-pub | Consume orders.commands | Deny | |
| B3 | Classic/Artemis | svc-orders-cons | Consume orders.commands | Allow | |
| B4 | Classic/Artemis | svc-orders-cons | Send orders.commands | Deny | |
| D | Artemis | Misconfigured role file | Send | Deny/error | |
| E | Classic/Artemis LDAP | Valid user, wrong role | Send | Deny | |
| F | Classic/Artemis LDAP | Directory down | New login | Per fail-closed policy | |
| G | Classic/Artemis | Wrong TLS truststore | Handshake | Deny | |
| H | Classic/Artemis | App user | Browse DLQ | Deny | |

**Record as evidence:** broker/client versions, protocol (`OpenWire`/`Core`/`AMQP`), username *without secrets*, resolved roles, destination, operation, exception class, security audit IDs, cache/reload settings, and login latency. Never turn test reports into credential stores.

## 15. Troubleshooting by Failure Point

| Symptom | Fault Layer | What to Check |
|---|---|---|
| Wrong password still enters the broker | Authentication fallback / anonymous | `GuestLoginModule`, `anonymousAccessAllowed`, JAAS flags, active domain |
| Valid credentials, yet connect is refused | Authentication/transport | Right domain, password, broker profile, TLS handshake, LDAP lookup |
| Connect succeeds, yet send is denied | Authorization | User roles vs. Classic `write` / Artemis `send`, actual destination, wildcard ACLs |
| Consumer receives nothing, no security exception | Insufficient evidence of permission error | Selector, pending messages, `connection.start`, consumer count, destination |
| User has roles, yet queue creation fails | Resource creation authorization | Classic `admin`, Artemis `createAddress`/`create*Queue` |
| Artemis uses right JAAS, yet roles are always empty | LoginModule options | `.role` instead of `.group`; file path, `Role=UserList` format |
| Classic uses `.role` and gets no groups | LoginModule options | Classic requires `.group`; check users/groups files |
| LDAP binds successfully, yet lacks permissions | Role search/ACL | `roleBase`, group membership, `roleName`, role-to-ACL mapping |
| Long LDAP login timeouts | Directory/LDAP transport | `connectionTimeout`, `readTimeout`, DNS/network, LDAP responsiveness |
| TLS error "PKIX path building failed" | JVM truststore/chain | Broker JVM truststore for LDAPS; client JVM truststore for JMS TLS |
| Password changed, yet old connection still works | Session/cache lifecycle | Cache/reload, existing connections, forced reconnect, revocation procedure |
| Edited `broker.xml`, yet JAAS domain unchanged | Wrong config file | Artemis `bootstrap.xml` + `login.config`, startup JVM property |
| Classic plugin is ignored | Wrong broker config | Actually loaded `activemq.xml`, `<plugins>`, plugin ordering/entries |
| Boot app uses stale credentials | Client config/deploy | `spring.activemq.*` or `spring.artemis.*`, env resolution, connection pool |
| DLQ/advisories open to every user | Authorization map | Wildcards, role groups, management/advisory permissions |

## 16. Production Checklist and References

### Checklist

- [ ] Every application has its own **service account**; producers/consumers never use admin accounts.
- [ ] Authentication and authorization are tested **independently**.
- [ ] Classic uses one intentional strategy: `simpleAuthenticationPlugin` or JAAS; no accidental plugin stacking.
- [ ] Classic `PropertiesLoginModule` uses option `.group`; Artemis uses `.role`.
- [ ] Artemis JAAS domain is declared in `bootstrap.xml`, modules in `login.config`, and permissions in `broker.xml`.
- [ ] Roles/groups from properties/LDAP **match** destination ACLs exactly.
- [ ] `security-enabled` is never turned off to bypass errors; anonymous/guest fallbacks are not left open unchecked.
- [ ] LDAP uses verified LDAPS/StartTLS, a read-only bind account, truststore on the right JVM, and bounded timeouts.
- [ ] Passwords/bind secrets are absent from source, images, logs, and CLI arguments visible to unauthorized users.
- [ ] Account changes/revocations have procedures to manage existing Connections and security caches.
- [ ] Negative tests cover wrong password, roleless user, producer consume, consumer send, DLQ, and queue creation.
- [ ] Management/console/JMX/bridges/advisories/acceptors are audited as separate attack surfaces.
- [ ] Credential rotation, auditing, login-failure spike alerts, and LDAP outages have clear owners.
- [ ] Security tests run against the exact broker, JMS client versions, protocols, and JAAS login modules used in production.

### Official Documentation

1. [ActiveMQ Classic — Security](https://activemq.apache.org/components/classic/documentation/security): `simpleAuthenticationPlugin`, JAAS plugin, `PropertiesLoginModule`, `authorizationPlugin`, and LDAP examples.
2. [ActiveMQ Classic — Cached LDAP Authorization Module](https://activemq.apache.org/components/classic/documentation/cached-ldap-authorization-module): mechanism for storing ACLs in LDAP separately from the login module.
3. [Apache ActiveMQ Artemis — Security](https://artemis.apache.org/components/artemis/documentation/latest/security.html): `bootstrap.xml`, JAAS security manager, `PropertiesLoginModule`, `LDAPLoginModule`, role permissions, and security settings.
4. [Apache ActiveMQ Artemis — Configuring Transports](https://artemis.apache.org/components/artemis/documentation/latest/configuring-transports.html): transport acceptors and TLS.
5. [JAAS LoginModule Control Flags — Oracle](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/security/auth/login/Configuration.html): the `required/requisite/sufficient/optional` flags in JAAS.

> **Remember:** **The broker must know who the client is first, and only then decide what the client is allowed to do.** Classic selects its authentication plugin in `activemq.xml`; Artemis selects its JAAS domain in `bootstrap.xml` and enforces role ACLs in `broker.xml`. LDAP only supplies identities/groups when searches and binds are configured accurately; **TLS, authorization, secret management, and revocation** must still be designed, verified, and operated separately.
