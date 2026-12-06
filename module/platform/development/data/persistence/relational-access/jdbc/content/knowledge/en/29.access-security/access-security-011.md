# Controlling Untrusted JDBC URLs and Connection Properties

A Java application using **JDBC** typically receives connection configuration via `DataSource`, a JDBC URL, credentials, and driver properties. This configuration determines **where the application connects, whom it authenticates as, which transport protection is used, and which driver capabilities are enabled**. If raw values from a request, an uncontrolled admin form, a customer-uploaded file, or an untrusted config source are passed directly into `DriverManager.getConnection(...)`, the application can be directed to an unauthorized server or operated under weaker security than designed.

This lesson belongs to the **Access Security** chapter of the **JDBC** module. Its focus is establishing trust boundaries for **JDBC URLs and connection properties**, designing allowlist-based `DataSource` selection, managing credentials and TLS, avoiding arbitrary driver properties, monitoring connections, and testing malicious inputs. These controls complement `PreparedStatement`, database authorization, transactions, and other security practices.

**Core principle:** untrusted data may be used to **select a server-approved connection profile**, yet must never automatically hold authority to **define or directly alter the destination, driver, credentials, or security policies of the connection**.

## 1. A JDBC URL Is Privileged Configuration, Not Ordinary String Data

A JDBC URL generally starts with `jdbc:`, while the remainder is defined by the **corresponding driver**. For example:

```text
jdbc:postgresql://db.example.internal:5432/orders
jdbc:mysql://db.example.internal:3306/orders
jdbc:sqlserver://db.example.internal:1433;databaseName=orders
```

These strings merely illustrate **each driver's URL format**. Do not assume they share identical handling of `?`, `&`, `;`, hostnames, database names, URL encoding, or configuration properties. Some drivers also support multiple hosts, failover modes, special sockets, or local resources.

Code that must never exist at an HTTP boundary:

```java
// UNSAFE: jdbcUrl comes directly from the user request.
String jdbcUrl = request.getParameter("jdbcUrl");
Connection connection = DriverManager.getConnection(
        jdbcUrl, applicationUser, applicationPassword);
```

This is an **anti-pattern to recognize**, never code to deploy. If a caller controls `jdbcUrl`, they can make the driver target an unintended destination. When authentication and protocol settings are not properly guarded, credentials can be sent to an untrusted server. Even without leaking passwords, the application can open sockets into internal networks, exhaust resources, cause errors, or interact with other databases.

Distinguish this clearly from SQL injection:

- `PreparedStatement` with `?` placeholders protects **parameter values inside SQL statements**, within driver/database support.
- It **does not govern** the JDBC URL, driver class, server address, TLS properties, or account used to create the `Connection`.
- Parameterizing SQL alone is **insufficient** if a user has already steered the application to an unauthorized database.

## 2. Which Sources Must Be Treated as Untrusted?

Sources that look like "configuration" may still lack authority to control connections. For example:

| Data source | Risk | Appropriate policy |
| --- | --- | --- |
| HTTP parameters, query strings, JSON bodies | Callers can send arbitrary URLs/hosts/drivers/properties | Reject raw JDBC URLs; accept only **approved profile IDs** |
| Unverified headers, cookies, JWT claims | Data can be forged or lack scope | Authenticate/authorize; separate tenant identity from arbitrary input |
| Customer-uploaded CSV/YAML/JSON files | May contain unexpected connection strings or driver properties | Parse strictly as data; never auto-create `DataSource` from file |
| User-editable DB records | May be altered after initial system trust | Treat as untrusted input; enforce change control/approval |
| Remote config services, secrets stores | Usually managed, yet still vulnerable to bugs or misconfiguration | RBAC, source authentication, schema validation, change auditing |
| Environment variables, JVM properties | Typically set by operators, yet modifiable in CI/deploy | Restrict editors, validate at startup; never blindly assume all values safe |
| Reviewed config templates in code/repos | Higher trust | Version control, code review, keep secrets out of repos |

**Trust follows control authority**, not filename or storage location. A string from `System.getenv("JDBC_URL")` can be trusted config when only deployment automation can edit it, or arbitrary input if a pipeline allows external parties to inject values into that variable.

Distinguish three roles:

1. **Application user:** may propose a business action or select an allowed data profile.
2. **Authorized configuration plane:** manages endpoints, drivers, TLS, secrets, and usage policies.
3. **JDBC infrastructure layer:** builds `DataSource` and `Connection` from approved selections without altering them via arbitrary request parameters.

## 3. Major Risks of Allowing URL and Property Control

| Risk | How it arises | Potential impact |
| --- | --- | --- |
| **Connecting to out-of-scope destinations** | Caller controls host, port, URL, or failover list | App reaches other DBs, internal networks, or externally controlled endpoints |
| **Credential leakage** | Sending app secrets to arbitrary URLs, TLS without server identity verification | Passwords or session details sent to untrusted parties |
| **Downgrading transport protection** | Accepting properties disabling TLS or skipping cert/identity checks | Traffic eavesdropped or server impersonated depending on network |
| **Triggering unintended driver features** | Letting users pass arbitrary properties, including driver extensions | File access, init SQL execution, local data loading, altered handling... per driver |
| **Resource abuse** | Opening pools to arbitrary endpoints, huge timeouts, many DB profiles | Exhausts threads, sockets, connections, memory, and server session limits |
| **Crossing tenant boundaries** | Trusting tenant/profile ID from request without authorization | Connects to another tenant's data |
| **Secret leaks via logs/monitoring** | Logging raw URLs, `Properties`, or exceptions with sensitive details | Secrets land in logs, traces, error responses, issue trackers |
| **Relying on inaccurate parsers** | Validating strings with `startsWith`/simple regex or mismatched URI parsers | URL valid to the driver yet interpreted differently from the check |

Exact risky features depend on **DBMS, driver, version, and configuration**. Never assume all JDBC drivers support identical URL forms or dangerous properties. During security reviews, inventory the exact drivers packaged with the app and consult documentation for those exact versions.

### Outbound Connections Are a Separate Attack Surface

A user-chosen URL can cause the app to open connections **from the server's network**, not the user's machine. In threat-modeling terms, this parallels *server-side request forgery* (SSRF): the caller makes the server reach addresses they might not reach directly.

With JDBC, that activity can also wield the **application's database permissions and secrets**. Thus checking SQL at the DAO alone is insufficient; **destination selection** must be guarded at the configuration and network layers.

## 4. Safest Rule: Allow Selecting Registered Connection Profiles Only

Instead of letting requests send:

```json
{
  "jdbcUrl": "jdbc:...",
  "driver": "...",
  "properties": { "..." : "..." }
}
```

have them send **a logical identifier**:

```json
{
  "databaseProfileId": "orders-read"
}
```

The application **maps** `orders-read` itself to a `DataSource` initialized from server-approved configuration:

```text
Untrusted request
  databaseProfileId = "orders-read"
                 │
                 ▼
  Authenticate principal / tenant
                 │
                 ▼
  Check permission to use profile
                 │
                 ▼
  Server-managed profile registry
    "orders-read" ──► DataSource A
    "orders-write" ─► DataSource B
                 │
                 ▼
  DataSource.getConnection()
                 │
                 ▼
  Fixed DB endpoint, TLS, secret, role already configured
```

Advantage: users **cannot invent a new endpoint** simply by changing the profile ID string. Unknown profiles or unauthorized principals must be rejected.

### Java Example: Allowlist and Access-Controlled Connection Router

The following example takes `DataSource`s and permission sets from **verified server-side configuration**. `authenticatedTenantId` must originate from a verified security context, never directly from unverified query parameters or headers.

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.SQLException;
import java.util.Collections;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class AuthorizedDataSourceRouter {
    private final Map<String, DataSource> profiles;
    private final Map<String, Set<String>> permittedByTenant;

    public AuthorizedDataSourceRouter(
            Map<String, DataSource> trustedProfiles,
            Map<String, Set<String>> trustedPermissions) {

        Objects.requireNonNull(trustedProfiles, "profiles");
        Objects.requireNonNull(trustedPermissions, "permissions");

        // Copy defensively so requests cannot mutate the registry by reference.
        this.profiles = Collections.unmodifiableMap(
                new HashMap<>(trustedProfiles));

        Map<String, Set<String>> permissionsCopy = new HashMap<>();
        for (Map.Entry<String, Set<String>> entry
                : trustedPermissions.entrySet()) {
            permissionsCopy.put(
                    entry.getKey(),
                    Collections.unmodifiableSet(
                            new HashSet<>(entry.getValue())));
        }
        this.permittedByTenant =
                Collections.unmodifiableMap(permissionsCopy);
    }

    public Connection openFor(
            String authenticatedTenantId,
            String requestedProfileId) throws SQLException {

        Objects.requireNonNull(
                authenticatedTenantId, "authenticatedTenantId");

        // requestedProfileId is a user-chosen value.
        // Do not parse it as a URL or hostname.
        Set<String> allowed =
                permittedByTenant.get(authenticatedTenantId);

        if (requestedProfileId == null
                || allowed == null
                || !allowed.contains(requestedProfileId)) {
            // Do not disclose whether the profile exists for another tenant.
            throw new SecurityException(
                    "Database profile is not permitted");
        }

        DataSource selected = profiles.get(requestedProfileId);
        if (selected == null) {
            // Server config error; never fall back to a user JDBC URL.
            throw new IllegalStateException(
                    "Authorized database profile is not configured");
        }

        return selected.getConnection();
    }
}
```

Usage in a DAO:

```java
// authenticatedTenantId came from the authentication system,
// NEVER from an arbitrary tenant ID value in the request.
try (Connection connection = router.openFor(
        authenticatedTenantId, requestedProfileId);
     PreparedStatement statement = connection.prepareStatement(
        "SELECT id, total FROM orders WHERE id = ?")) {

    statement.setLong(1, orderId);

    try (ResultSet result = statement.executeQuery()) {
        if (result.next()) {
            long id = result.getLong("id");
            // Map result per business contract.
        }
    }
}
```

Imports for the DAO snippet include `java.sql.Connection`, `PreparedStatement`, and `ResultSet`. `router` must be initialized from valid profiles and permission sets controlled by the server.

**Router security contract:**

- `requestedProfileId` is **used solely for map lookup**, never concatenated into a JDBC URL, driver class name, database name, or SQL statement.
- Checks **tenant → profile authorization**, not merely whether the profile exists.
- `authenticatedTenantId` must come from a **trusted principal** assigned by authentication, not chosen by the caller.
- Registry and permission maps are copied at construction to avoid external mutation. If dynamic updates are needed, enforce an authorized, audited, synchronized update protocol.
- `DataSource` instances in the registry are **trusted to be configured properly**. The router cannot repair bad TLS, DB permissions, or wrong endpoints on a misregistered profile.
- Never fall back to an unexpected default host, and never try a request-supplied URL if the profile is missing.

The example still requires **database authorization** and query-level authorization. Connecting to the right profile does not prove the principal may read every row in `orders`; tenant predicates, row-level security, or business access controls may still be needed.

## 5. Standardizing Config: Separating Destination, Secrets, and Fixed Properties

A secure configuration breaks down as:

```text
Trusted connection profile
  ├─ Profile ID: orders-read
  ├─ Driver/dialect: PostgreSQL (chosen at build/deploy time)
  ├─ Host/port/database: server-managed
  ├─ TLS: requires server cert and identity verification
  ├─ Username/password: fetched from secret manager
  ├─ Pool limits/timeouts: per operational policy
  └─ DB role: minimum required access privileges only
```

If an application does not need dynamic database selection, **fix a single `DataSource`** and pass it to repositories. That is usually the simplest and lowest-risk option.

### Example Using `DriverManager` with Controlled URL and Properties

The example below illustrates **one specific PostgreSQL configuration**; it is not multi-driver code. Destination and TLS policy are server-controlled, while username/password are passed from the app's secret management system.

```java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.SQLException;
import java.util.Objects;
import java.util.Properties;

public final class TrustedPostgresConnection {
    // Server-configured/reviewed, never taken from requests.
    private static final String TRUSTED_JDBC_URL =
            "jdbc:postgresql://db.example.internal:5432/orders";

    private TrustedPostgresConnection() {
    }

    public static Connection open(
            String secretManagedUser,
            String secretManagedPassword) throws SQLException {

        Objects.requireNonNull(secretManagedUser, "username");
        Objects.requireNonNull(secretManagedPassword, "password");

        Properties options = new Properties();
        options.setProperty("user", secretManagedUser);
        options.setProperty("password", secretManagedPassword);

        // Property name and value follow the PostgreSQL JDBC driver.
        // Requires proper CA/trust config and valid hostname certificate.
        options.setProperty("sslmode", "verify-full");

        return DriverManager.getConnection(
                TRUSTED_JDBC_URL, options);
    }
}
```

In applications handling regular traffic, create a **pooled `DataSource` at startup** rather than opening physical connections via `DriverManager` per request. The example uses `DriverManager` to highlight the trust boundary of URL and `Properties`.

**Why doesn't the example accept `jdbcUrl` from callers?** Because only the server decides endpoints and driver policies. Passwords may rotate via the secret manager, yet must never be sent to arbitrary hosts.

**Why not copy all `Properties` from requests into `options`?** Because many drivers have properties affecting TLS, authentication, sockets, fallback host discovery, file reading, or initialization SQL. These properties are **privileged configuration**, not display preferences.

**Note:** `sslmode=verify-full` is a **PostgreSQL JDBC driver-specific property**. It only works when CA/cert paths and endpoint identity are properly configured, and must not be copied verbatim to MySQL, Oracle, or SQL Server. Each driver needs an equivalent TLS policy per its current version documentation.

## 6. Why Must URLs Never Be Built from User-Supplied Strings?

An error-prone way to build URLs:

```java
// BAD PATTERN: host and extraOptions controlled by user.
String jdbcUrl =
        "jdbc:postgresql://" + userHost + ":5432/orders?"
        + extraOptions;

Connection connection = DriverManager.getConnection(
        jdbcUrl, user, password);
```

The risk goes beyond odd characters in hostnames. Drivers can have:

- Different host and port parsing, supporting **multiple hosts/failover**.
- URL parameters using `?`, `&`, `;`, custom delimiters, or escaping.
- Special meanings for database/path names, sockets, or server names.
- TLS, auth, fallback endpoint, SQL auto-init, or utility properties.
- Differing precedence rules when the same property appears in **both URL and `Properties`**.

There is no universal JDBC URL parser across all drivers. `java.net.URI` **is not a universal parser for JDBC URLs**. A check like:

```java
if (jdbcUrl.startsWith(
        "jdbc:postgresql://db.example.internal")) {
    // NOT ENOUGH to prove the sole endpoint is the allowed host.
}
```

can miss hostname boundaries, URL extensions, or how the driver resolves endpoints. Likewise, checking for `"ssl=true"` in the URL does not prove the driver verifies certificates and hostnames.

**Best prevention:** reject raw URLs. Let users select a **profile ID**; the server builds and maintains fixed `DataSource`s or JDBC URLs.

### If Multiple Distinct Endpoints Are Truly Needed

A multi-database admin tool or partner-connector service may need to onboard new endpoints. Even then, never turn that into "every request may open any JDBC URL." Instead:

1. Build a **dedicated endpoint registration workflow** with strong auth, admin rights, and auditing.
2. Support only an **approved list of drivers/dialects**, disallowing arbitrary driver class loading.
3. Collect strongly typed fields like logical ID, host, port, database, TLS profile; **never accept raw URLs and open-ended property maps**.
4. Validate endpoints against network/DNS policies, resolving hostnames and checking all permitted target addresses; account for IPv4/IPv6, CNAMEs, multi-host, failover, and mutable DNS.
5. Enforce **egress network controls** so the app tier can open sockets only to allowed networks/endpoints. String checks in Java do not replace firewalls/network policies.
6. Require TLS and **server identity** verification, not merely "encryption."
7. Issue **dedicated secrets and DB roles per endpoint/tenant** with least privilege; never reuse broad credentials across unapproved endpoints.
8. Cap profile counts, pool counts, pool sizes, timeouts, and resource budgets; periodically re-verify endpoints before use.
9. Only after approval, create the `DataSource` and register it for business use.

**Specifically:** a hostname approved at registration time can later change DNS resolution. Control network egress at runtime too. Checking "whether IP is internal" via a one-time DNS lookup and trusting it forever is insufficient.

## 7. Allowlist Rules for Connection Properties

JDBC properties are usually passed via `Properties` or `DataSource` config APIs. **There is no universal, exhaustive property list across all drivers.** For example, PostgreSQL's `sslmode` differs in name and values from TLS configs in other products.

A useful policy:

| Property group | Who controls it? | Rationale |
| --- | --- | --- |
| Driver and protocol | Approved at build/deploy time | Prevent expanding connectivity outside intent |
| Host, port, database | Server-side endpoint registry | Prevent redirecting to other DBs or networks |
| Username/password/token | Secret manager or authorized auth system | Prevent secret leaks, enforce least privilege |
| TLS, trust store, hostname verification | Trusted security/ops policy | Prevent requests from downgrading transport security |
| Pool size, connect/socket/network timeouts | Bounded operational policy | Prevent callers from holding resources indefinitely |
| SQL session initialization, session role | Infrastructure / transaction manager layer | Prevent arbitrary role or session context changes |
| Driver options for files, secondary URLs, local imports, plugins | Closed to user input by default | May have side effects beyond normal SQL execution |
| Locale / data formatting | Only via verified value set, if needed | Prevent driver properties from altering security policy |

### Never Merge Arbitrary JSON or `Properties` Keys into the Driver

A common mistake:

```java
// BAD PATTERN: passing all user key/values into the driver.
Properties properties = new Properties();

for (Map.Entry<String, String> entry
        : requestProperties.entrySet()) {
    properties.setProperty(entry.getKey(), entry.getValue());
}

DriverManager.getConnection(requestJdbcUrl, properties);
```

Even when the caller does not control the JDBC URL, a driver property can alter fallback endpoints, TLS, or session behavior. Therefore **never treat arbitrary maps as harmless**.

If business logic needs users to choose a few non-sensitive behaviors, translate them through **a small, typed input model with clear value ranges**. For instance, a user may pick a *query* timeout from a service-approved range; the DAO applies it via `Statement.setQueryTimeout()` after verifying request budget, rather than accepting an arbitrary connection-level property name.

**Default-deny:** unknown keys or out-of-range values must be rejected rather than silently passed to the driver.

## 8. Do Not Rely on URL-vs-Properties Precedence to Force Safety

A seemingly safe setup:

```java
Properties trusted = new Properties();
trusted.setProperty("sslmode", "verify-full");

// jdbcUrl may still come from an untrusted source:
DriverManager.getConnection(jdbcUrl, trusted);
```

**Never assume `trusted` overrides every property embedded in `jdbcUrl`.** URL parsing rules, duplicate property handling, and precedence are specific to each driver/version. There are even setups where the JDBC URL is resolved into a different connection path before the driver applies remaining properties.

The right direction:

1. Use **approved URLs only**; reject raw URLs from requests.
2. Configure security properties using **driver-documented APIs and settings**.
3. Avoid conflicting definitions of the same property across URL, config sources, and `Properties` objects.
4. In startup/integration tests, **verify the live connection actually uses TLS and verifies server identity** as supported by the DB/driver, rather than checking config strings alone.
5. If config is invalid or unverifiable, **refuse to initialize the pool and raise a configuration error**, never downgrading to an insecure mode.

## 9. Passwords, Tokens, and URLs: Preventing Information Exposure

Passwords or tokens must never sit in URL query parameters used in logs, metrics, or error screens. A URL can travel through many places:

```text
Application config
      │
      ├─ Startup logs
      ├─ Exception messages
      ├─ Distributed tracing attributes
      ├─ Monitoring dashboard
      ├─ Error report / support ticket
      └─ Connection pool diagnostics
```

One place logging the raw string can persist the secret long-term.

### Secret Management Principles

- Fetch credentials from a **secret manager** or restricted-access config channel; never hard-code in source or commit to repositories.
- Use **separate database accounts** per application/environment or permission group, enforcing *least privilege* and granting only needed `SELECT`/`INSERT`/`UPDATE`/`DELETE` rights.
- Never use DDL or superuser accounts to serve routine CRUD requests.
- Never send the same credentials to endpoints belonging to different tenants/partners without explicit design and approval.
- Restrict secret visibility in CI/CD, logs, dumps, and dashboards; maintain a secret rotation plan.
- Avoid printing `Properties`, raw JDBC URLs, or full `DataSource.toString()`, since implementations may include sensitive info.
- When diagnostics are required, log **profile ID**, DB product/driver, stage, and trace ID; avoid raw hosts when unnecessary and never log username/password/token.

In Java, JDBC generally requires credentials as `String` at the driver boundary, so "erasing every password copy from memory" cannot be promised merely by using `char[]`. Shortening secret lifetimes and restricting access remain valuable, yet API and driver limitations must be understood.

### Separating Connection Errors from Public Messages

Never return raw `SQLException.getMessage()` in HTTP responses. Drivers may expose URLs, hosts, database names, or authentication details. Translate infrastructure/DAO errors into stable categories like `DATABASE_UNAVAILABLE` or `DATABASE_ACCESS_DENIED`, keeping detailed diagnostics in controlled internal log channels.

## 10. TLS: Encrypting the Channel Is Not Enough Without Server Verification

A setting saying "SSL/TLS enabled" does not guarantee verification of **which server** sits at the other end. Distinguish two requirements:

1. **Channel encryption and integrity protection:** reduces eavesdropping/tampering risk.
2. **Certificate and endpoint identity verification:** stops unauthorized parties from impersonating a database server with an invalid cert or name.

The PostgreSQL JDBC example with `sslmode=verify-full` in Section 5 illustrates identity verification policy; the driver needs trusted roots/CAs and the actual hostname matching the certificate. If the DB uses an internal CA, manage CA/trust stores properly—**never skip hostname checks just to "get connected."**

| Design flaw | Remediation |
| --- | --- |
| Disabling TLS where encryption is required | Fail closed; fix config and certificates rather than downgrading |
| Enabling encryption without server identity check | Enable hostname verification and trust chain per driver |
| Letting requests alter TLS properties | Reject; TLS policy is managed by server/security |
| Using an arbitrary request-supplied trust store | Use only approved trust material |
| Not checking failover/replicas | Every real endpoint must satisfy identity policy |
| Skipping TLS in test and copying config to prod | Test production config independently and guard startup |

There is no single uniform TLS property across all JDBC drivers. Deployment docs should record **driver, version, properties, trust configuration, and verification method in integration tests**.

## 11. The Right Account Does Not Replace Data-Scope Controls

Suppose multiple tenants share one database. Even though the router in Section 4 selects the right `DataSource`, a DAO can still query the wrong scope if it omits data permissions:

```java
// Insufficient when the table holds multiple tenants:
String sql = "SELECT id, total FROM orders WHERE id = ?";
```

If application policy relies on a tenant column, SQL must use the **authenticated tenant ID** (or tested database row-level security):

```java
String sql =
        "SELECT id, total FROM orders " +
        "WHERE id = ? AND tenant_id = ?";

try (PreparedStatement statement =
             connection.prepareStatement(sql)) {

    statement.setLong(1, orderId);
    statement.setLong(2, authenticatedTenantId);

    try (ResultSet result = statement.executeQuery()) {
        // Process only rows belonging to the authenticated tenant.
    }
}
```

In the second example, `authenticatedTenantId` is a `long` provided by the security context, **not a client-supplied parameter**. If the system uses UUID strings or another type, use the appropriate setter.

**Choosing the right connection and choosing the right data are two separate checks.** Likewise, a `read-only` account must have writes genuinely restricted by the DB; `Connection.setReadOnly(true)` is a connection hint/API, **not a replacement for database `GRANT`/`REVOKE` permissions**.

### Role/Schema/Session State

Some apps switch roles or schemas per tenant. This adds risk if pooled connections are reused without resetting session state. Design explicit transaction and cleanup boundaries, preventing requests from changing schema/role via arbitrary input and returning connections in an indeterminate state. For tenant isolation, **connection pool config and DB roles must also support the chosen model**.

## 12. Pool Size and Timeouts Are Part of Security Policy

Input might not change the host yet still cause outages if allowed to dictate:

- Very large `maximumPoolSize`, opening hundreds of DB sessions beyond budget.
- Overly long connect/borrow/socket timeouts, stalling requests and threads indefinitely.
- Misconfigured validation/keepalive, triggering constant reconnections.
- Unbounded creation of new `DataSource`s per tenant or request.
- Session init SQL or session roles running with excessive privileges.

Limit **profile count, pool count, total connections, and connection-creation rate**, set sensible timeouts, and ensure cleanup via `try-with-resources`. Never create a new pool per request just because a user changes `databaseProfileId`.

Useful operational metrics:

| Metric | Meaning |
| --- | --- |
| Pool active/idle/pending | Detects long-held connections or pool exhaustion |
| Acquisition timeout count | Signals requests waiting too long to borrow |
| Physical connection creation failures | Detects broken endpoint/credential/TLS/DB |
| Login/TLS handshake failures | Alerts on cert, hostname, or auth errors |
| Connection attempts by approved profile | Compares runtime behavior with approved registry |
| Unexpected destination / denied egress | Sign of misconfig or attempts to bypass allowlist |
| Authorization denials by profile | Detects unauthorized profile selection without secret-bearing labels |

Metrics should use **controlled-cardinality profile IDs**, never raw user URLs or hosts as labels. An attacker can send endless strings to overload metrics and accidentally leak sensitive info into observability systems.

## 13. When Is Real URL Validation Needed?

In an architecture favoring a **server-side profile registry**, the application may never parse URLs from requests. Yet at the infrastructure configuration layer, verifying **correctness** of JDBC URLs remains important.

At startup or profile approval time:

1. Confirm **allowed driver/dialect** and valid syntax supported by that driver.
2. Verify the approved endpoint set, including multi-host, failover, redirect, or host resolution mechanisms if supported by the driver.
3. Verify host/port/database, schema, authentication mode, TLS, and actual referenced files.
4. Inspect properties that could alter endpoints or security modes; reject unapproved keys.
5. Verify DB role privileges; run safe test `SELECT`/`UPDATE` checks if needed to confirm grants.
6. Test mismatched cert/hostname scenarios and verify connections **fail** without falling back.
7. Cross-check runtime network egress policies, not just URL strings.
8. Record an audit entry for profile changes and config versions, **never storing raw secrets**.

**Never use `startsWith("jdbc:...")` as a security validator.** If parsing an admin-supplied URL is unavoidable, use **driver-specific parser/validator rules**, then verify the actual connected endpoint. Especially avoid inferring host boundaries after `//` using `java.net.URI` when driver syntax deviates from standard URIs.

URL validation is still only **one defense layer**. If the app host can open sockets anywhere and holds overly broad credentials, the impact of misconfiguration is far larger. Network defenses and least-privilege DB rights remain critical layers.

## 14. Error-Prone Patterns and Replacements

### Wrong 1: Taking JDBC URL from Request to Access Specified Data

```java
// Wrong: request supplies authority to define the endpoint.
Connection connection =
        DriverManager.getConnection(requestUrl, user, password);
```

**Replace with:** `router.openFor(authenticatedTenantId, requestedProfileId)` backed by an approved registry and authorization checks.

### Wrong 2: Letting Users Send Arbitrary Connection Properties

```java
// Wrong: requestProps may contain driver security properties.
Properties options = new Properties();
options.putAll(requestProps);
```

**Replace with:** build properties in the infrastructure layer from **verified** keys and values. If exposing a business preference, use typed fields with bounded ranges; never map directly to driver keys/values.

### Wrong 3: Checking Only the JDBC URL Prefix

```java
// Wrong: prefix does not guarantee host, port, failover, or security mode.
if (requestUrl.startsWith("jdbc:postgresql://db.example.internal")) {
    DriverManager.getConnection(requestUrl);
}
```

**Replace with:** **fixed server-defined endpoints** or an endpoint registry with approval workflows and network controls.

### Wrong 4: Logging Full Config for Debugging

```java
// Wrong: can leak username/password/token or internal endpoints.
logger.info("JDBC config: " + jdbcUrl + " " + properties);
```

**Replace with:** log approved profile ID, driver name, stage, and categorized error code—never raw URLs or secret-bearing objects.

### Wrong 5: Assuming TLS "Being Enabled" Is Enough

Never use "a property contains `ssl`" as proof of protection. Verify certificates, endpoint identity, and non-fallback policies in integration tests.

### Wrong 6: Skipping Tenant Authorization Because the JDBC Profile Is Valid

A valid `databaseProfileId` does not mean every principal may use it. The router must enforce authorization, and DAO/DB layers still must enforce internal data boundaries.

## 15. Testing JDBC Configuration as a Security Surface

Test at **two layers**: verify authorization/registry logic with unit tests, and verify driver/TLS/destinations with integration tests in controlled environments. Never test endpoints outside your system's authority.

| Scenario | Expected outcome |
| --- | --- |
| Valid profile and authorized tenant | Router uses the exact registered `DataSource` |
| Valid profile but unauthorized tenant | Rejected **before calling `getConnection()`** |
| Unknown or `null` profile ID | Rejected, never falls back to another URL |
| Unauthenticated tenant ID from request | Never used as identity; accept only verified principals |
| User injects extra `jdbcUrl` or `properties` fields | API has no path forwarding them to the driver |
| URL/driver config has out-of-allowlist parameter | Startup/approval fails closed |
| Expired TLS certificate or hostname mismatch | Connection fails; no TLS downgrade |
| Endpoint DNS changes to out-of-scope address | Network/runtime policy denies connection |
| Read-only DB profile receives write command | DB role/permissions block operation; not relying solely on `setReadOnly(true)` |
| Anomalous creation of many profiles/pools | Rate limit/quota caps connections and resources |
| `SQLException` contains URL or server details | API responses and metrics leak no raw URLs/secrets |
| Connection reused after schema/role change | Session state safely restored/discarded per pool |

### Unit Test Example for Router Without a Real Database

With `AuthorizedDataSourceRouter`, a mocked `DataSource` can record invocations. Key test cases:

```java
// Test pseudocode: source must only be called after permission check.
Map<String, DataSource> profiles = new HashMap<>();
profiles.put("orders-read", mockedReadSource);

Map<String, Set<String>> permissions = new HashMap<>();
permissions.put(
        "tenant-a",
        Collections.singleton("orders-read"));

AuthorizedDataSourceRouter router =
        new AuthorizedDataSourceRouter(profiles, permissions);

// Permitted:
Connection allowed = router.openFor("tenant-a", "orders-read");
allowed.close();

// Must reject, never calling the DataSource:
try {
    router.openFor("tenant-b", "orders-read");
    throw new AssertionError("Unauthorized request was accepted");
} catch (SecurityException expected) {
    // Test passes.
}
```

This uses a mock `DataSource` (`mockedReadSource`), so it cannot run standalone without initializing mocks and importing Java classes. Unit tests verify **authorization before connection checkout**; integration tests verify TLS, DB roles, driver parsing, and pool session handling.

### Mandatory Integration Tests for Security Configuration

When using PostgreSQL with TLS hostname verification or another driver with equivalent mode, include tests for:

1. Connecting to a valid endpoint with valid cert/CA → succeeds.
2. Hostname-mismatched cert or untrusted root → fails; never falls back to unverified connection.
3. Attempting via profile to reach an endpoint blocked by network policy → connection blocked.
4. Logging in with `read-only` role and running a write on test DB → rejected by DB.
5. Updating profile config and secrets in a test deployment flow → audit and rotation work without leaking secrets in logs.
6. Attempting to send disallowed property names via user-supplied config → rejected before creating `DataSource`.

Never treat **driver metadata** or `supports...()` flags as absolute proof of security. Observe actual connection results and database-side policies.

## 16. Secure Design Checklist

- **Never accept raw JDBC URLs, driver names, or `Properties` from requests** to open connections carrying application credentials.
- **Accept profile IDs only**, look them up in a server-side registry, and authorize against the authenticated principal/tenant.
- **Pin or formally approve endpoints**, including multi-host/failover, DNS, and egress network policies.
- **Enforce TLS with server identity verification**, disallowing requests from altering or disabling protection.
- **Retrieve secrets through protected channels** and use least-privilege DB accounts; never hard-code or log secrets.
- **Never merge arbitrary properties** into driver config; use key/value allowlists and fail closed.
- **Never rely on simple string checks** to prove URLs safe; test against real drivers.
- **Bound pools and timeouts**, never creating unbounded `DataSource`s from user input.
- **Authorize data at DAO/DB layers**, not only connection selection.
- **Close resources with `try-with-resources`** and manage transaction/connection state across pool reuse.
- **Test deny cases, TLS, roles, and log redaction** alongside happy-path tests.
- **Audit profile change history** and monitor destination/connection failures by profile ID, never raw URL.

### Practice Exercises

1. Build a registry with two profiles `orders-read` and `orders-write`, each mapped to a `DataSource` configured from a trusted source.
2. Add a `tenant → profile` check in `AuthorizedDataSourceRouter`. Write unit tests proving an unauthorized tenant cannot trigger `getConnection()` on another profile.
3. Replace direct endpoint input in an API with `databaseProfileId`. Try sending extra `jdbcUrl` and `properties` fields in JSON; confirm they are ignored by schema or rejected, **never forwarded to the driver**.
4. Configure identity-verified TLS on a test DB. Test mismatched certificates/hostnames and confirm the driver does not fall back.
5. Use a genuine read-only DB account rather than just `Connection.setReadOnly(true)`; attempt `INSERT` and observe the permission error.
6. Run concurrent load with many requests picking the same profile; confirm pools are not created per request and quotas hold.
7. Inspect logs, traces, and error responses when the driver throws `SQLException`: ensure no passwords, tokens, raw URLs, or sensitive schema details appear.
8. Write a brief report specifying **trust sources**, **allowed properties**, **TLS mechanisms**, **authorization rules**, **network policy**, and **tests executed**.

## 17. Summary

1. **JDBC URLs and connection properties are security-sensitive configuration**, not harmless data. One untrusted value can alter destination, authentication, TLS, or driver behavior.
2. **The safest boundary is a server-side profile registry.** Clients select only an authorized logical ID, while endpoints, drivers, secrets, and properties remain system-managed.
3. **`PreparedStatement` alone is not enough:** it protects SQL values, not `Connection` creation or database selection.
4. **Never permit property pass-through or superficial URL string checks.** URL syntax and property names vary by driver; use allowlists and test on deployed versions.
5. **TLS requires server identity verification; secrets require least privilege.** These two layers reinforce destination allowlists and network egress controls.
6. **Protect availability and data authorization too:** bound pool/connection counts, timeouts, tenant/profile permissions, and DB role read/write privileges.
7. **Testing denial paths is as important as success paths.** When an endpoint is wrong, a profile is unauthorized, or TLS is invalid, connections must fail cleanly without falling back to weaker modes.

**Conclusion:** in a secure JDBC application, untrusted sources may request **business operations** and select **approved profiles**, yet must never directly control JDBC URLs, drivers, credentials, or connection properties. Enforcing this boundary at the configuration/`DataSource` layer—paired with permission checks, network controls, TLS, and database authorization—reduces risks of misdirected connections, leaked secrets, downgraded security, and resource abuse.
