# Wrong URI, TLS, Authentication, Routing, or Database Name

When a Spring Data Neo4j (SDN) application fails to connect to Neo4j, the error typically appears at startup, on the first query, or when the driver needs to route a transaction to another cluster member. Common causes include an incorrect URI scheme/host/port, untrusted TLS certificates, invalid authentication credentials, a routing table containing unreachable addresses, or a selected database that does not exist.

Diagnose layer by layer: confirm the Spring Boot configuration, verify the network and Bolt endpoint, validate TLS, authenticate the account, check routing, and only then check the database and access privileges. This approach separates connectivity failures from query or entity mapping errors. A successfully created `Driver` instance does not prove connectivity succeeded because the Java Driver establishes connections lazily on demand; proactively call `verifyConnectivity()` or run a probe query against the target database.

## 1. Identifying the SDN Connection Configuration

With the Spring Boot starter, basic connection properties live under the `spring.neo4j` namespace. The database used by SDN repositories can be selected separately via `spring.data.neo4j.database`.

~~~yaml
spring:
  neo4j:
    uri: neo4j+s://graph.example.com:7687
    authentication:
      username: app_user
      password: ${NEO4J_PASSWORD}
  data:
    neo4j:
      database: appdb
~~~

Meaning:

- `spring.neo4j.uri`: URI of the Bolt endpoint or routing entry point.
- `spring.neo4j.authentication.username`: Neo4j user.
- `spring.neo4j.authentication.password`: password or secret injected from the environment.
- `spring.data.neo4j.database`: database that SDN repositories/templates will use.

Do not confuse `spring.neo4j.database` with `spring.data.neo4j.database`. Database selection belongs to Spring Data Neo4j configuration; URI and authentication belong to Driver configuration. If the application uses `DatabaseSelectionProvider` to choose the database dynamically per tenant, the provider can override the static configuration choice.

Configuration can also be provided via environment variables:

~~~text
SPRING_NEO4J_URI=neo4j+s://graph.example.com:7687
SPRING_NEO4J_AUTHENTICATION_USERNAME=app_user
SPRING_NEO4J_AUTHENTICATION_PASSWORD=<secret-from-secret-manager>
SPRING_DATA_NEO4J_DATABASE=appdb
~~~

Do not commit real passwords into `application.yml`, source control, or logs. If a secret contains special characters, pass it via environment variables/secret manager rather than embedding username and password into the URI.

## 2. Checking URI Structure, Host, and Port

The Java Driver uses URIs of the form:

~~~text
<scheme>://<host>[:<port>]
~~~

A Bolt URI is not an HTTP URL. Do not append a path like `/neo4j/`, do not use the HTTP Browser port instead of the Bolt port, and do not embed the database name in the path. The database name is selected on the session or via SDN configuration.

Common ports:

| Port | Purpose | Used for Java Driver Bolt? |
|---:|---|---|
| `7687` | Default Bolt | Yes, if the server is listening on this port |
| `7474` | HTTP endpoint/Neo4j Browser on self-managed setups | No |
| `7473` | HTTPS endpoint on self-managed setups | No |

Examples of incorrect vs. correct URIs:

| Wrong | Better |
|---|---|
| `http://localhost:7474` | `bolt://localhost:7687` for local without TLS |
| `neo4j://localhost:7474` | `neo4j://localhost:7687` when using routing |
| `neo4j://graph.example.com/neo4j` | `neo4j://graph.example.com:7687` |
| `neo4j://https://graph.example.com` | `neo4j+s://graph.example.com:7687` if the endpoint requires TLS and a valid CA certificate |

Verify that the host resolves via DNS from the exact environment running the application. `localhost` inside a container or pod refers to that container/pod itself, not the Neo4j host machine or another container. In Docker Compose, the application typically needs to use the service name on the shared network, such as `neo4j:7687`, instead of `localhost:7687`.

On Windows, you can test the TCP port with:

~~~powershell
Test-NetConnection graph.example.com -Port 7687
~~~

On Linux/macOS, you can use:

~~~bash
nc -vz graph.example.com 7687
~~~

If the TCP connection fails, check DNS, firewalls, security groups, network policies, port mappings, and the Bolt connector on Neo4j before investigating passwords or entity mapping.

## 3. Choosing the Right URI Scheme: Routing vs. Direct Connection

The scheme determines whether the Driver uses routing or a direct connection, and also defines TLS behavior:

| Scheme | Routing | TLS and trust | Common use case |
|---|---|---|---|
| `neo4j://` | Yes | Unencrypted by default | Local/self-managed without TLS |
| `neo4j+s://` | Yes | TLS, verifies CA certificate | Aura or endpoints with a trusted certificate chain |
| `neo4j+ssc://` | Yes | TLS, accepts self-signed certificates | Controlled environments using self-signed certificates |
| `bolt://` | No | Unencrypted by default | Direct connection to a single server |
| `bolt+s://` | No | TLS, verifies CA certificate | Direct connection to a single server with a CA certificate |
| `bolt+ssc://` | No | TLS, accepts self-signed certificates | Direct connection in controlled environments |

`neo4j://` creates a routing driver. The Driver fetches the routing table and selects an appropriate server for read/write transactions. `bolt://` creates a direct driver, sending sessions to the exact address in the URI without using a routing table to distribute transactions.

If the application connects to a cluster, it normally uses `neo4j://` or its corresponding TLS variant. Using `bolt://` to a single member ties the application to that member; when that member becomes unavailable, the Driver does not automatically fail over to another member via routing.

Do not pick a scheme merely out of habit. The scheme must match the Bolt/TLS configuration provided by your DBA or platform. Driver documentation lists the schemes and how routing works at [Advanced connection information](https://neo4j.com/docs/java-manual/current/connect-advanced/).

## 4. Verifying Connectivity Immediately on Driver Initialization

Calling `GraphDatabase.driver(...)` primarily constructs the configuration object and connection pool. Network connections may only be opened when executing the first operation. To detect failures early, call `verifyConnectivity()`:

~~~java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;

public class Neo4jConnectionCheck {

    public static void main(String[] args) {
        String uri = System.getenv("NEO4J_URI");
        String username = System.getenv("NEO4J_USERNAME");
        String password = System.getenv("NEO4J_PASSWORD");

        try (Driver driver = GraphDatabase.driver(
                uri, AuthTokens.basic(username, password))) {
            driver.verifyConnectivity();
            System.out.println("Neo4j connectivity verified");
        }
    }
}
~~~

This example verifies that the Driver can connect to the DBMS with the provided configuration and credentials. It does not replace checking the specific database that SDN will use. After verifying connectivity, open a session to the application database and run a lightweight query.

In a Spring Boot application using the SDN starter, do not create a new Driver per request. The Driver is thread-safe, manages a connection pool, and should be used as a shared bean. The starter auto-configures the Driver from `spring.neo4j.*`; create a custom Driver configuration only when there is an explicit requirement.

## 5. Diagnosing TLS and Certificate Errors

When the server requires TLS but the client uses an unencrypted URI, the handshake may fail. Conversely, using `neo4j+s://` against a server that does not support TLS can also cause handshake failures.

Common symptoms:

- `SSLHandshakeException`: TLS handshake did not complete.
- `PKIX path building failed`: JVM could not build a certificate chain to a trusted CA.
- `No subject alternative DNS name matching ...`: hostname in the URI does not match the certificate's SAN.
- `UntrustedServerException`: Driver could not verify that the server is a trusted Neo4j instance.
- `Connection reset` or handshake failure: may be caused by wrong port, proxy, firewall, or a server not speaking TLS on that endpoint.

Check in order:

1. Confirm whether the server's Bolt connector has TLS enabled.
2. Choose the right `neo4j+s`, `neo4j+ssc`, `bolt+s`, or `bolt+ssc` scheme for the endpoint.
3. Use a hostname present in the certificate's Subject Alternative Name (SAN); avoid substituting an IP if the certificate only contains DNS names.
4. Check that the certificate is not expired and the chain includes required intermediate/root CAs.
5. Verify that the JVM trust store contains the appropriate CA or configure a trust strategy per Driver guidance.
6. If the certificate was recently replaced, verify the application/container is using the updated trust store and has been restarted if needed.

`+s` is for certificates signed by a trusted CA with full verification. `+ssc` permits self-signed certificates, suitable for controlled environments. Do not switch to `+ssc` just to mask certificate errors in production; install the proper certificate chain and use a hostname matching the certificate.

You can inspect the certificate presented by the server with:

~~~bash
openssl s_client -connect graph.example.com:7687 -servername graph.example.com
~~~

This command helps observe the handshake and certificate chain. It does not replace testing with the Java Driver itself, because the JVM has its own trust store, providers, and TLS configuration.

Do not enable trust-all certificates or disable hostname verification as a long-term fix. Those settings weaken server identity verification and can allow the application to connect to spoofed endpoints.

## 6. Distinguishing TLS Errors from Authentication Errors

TLS verifies and secures the transport channel. Authentication verifies user identity after the channel is established. These two layers are independent:

| Scenario | Symptom | Action |
|---|---|---|
| Untrusted certificate | `SSLHandshakeException`, `PKIX path building failed` | Fix CA chain/trust store and URI scheme |
| Certificate hostname mismatch | SAN/hostname verification error | Use the correct hostname or issue a certificate with a matching SAN |
| Server requires TLS, client uses non-TLS URI | Handshake/connection reset | Choose the right TLS scheme |
| TLS succeeds, username/password wrong | `AuthenticationException` | Check secret, username, password, and auth provider |
| Authentication succeeds, missing permissions | `SecurityException` or authorization error on query | Grant privileges on the right database/graph |

Do not change passwords to fix `PKIX path building failed`; likewise, do not swap certificates to fix `AuthenticationException`. Identify the error layer before changing configuration.

## 7. Handling AuthenticationException and Bad Credentials

`AuthenticationException` indicates the Driver could not authenticate with the supplied credentials. Common causes:

- Incorrect username or password.
- Secret in the environment differs from the updated secret on Neo4j.
- Deployment has not reloaded the new secret.
- Application points to the wrong Neo4j instance or environment.
- Account is locked or an external authentication mechanism like LDAP/SSO failed.
- User is in a password-change-required state that the application does not handle.

Checks:

1. Confirm `spring.neo4j.uri` points to the right DBMS.
2. Confirm the username is exact, with no trailing/leading whitespace.
3. Check the secret manager/environment variable at runtime, not just local file values.
4. Test logging in with `cypher-shell` to the same endpoint and user.
5. If the password was rotated, update the secret and restart or refresh configuration per deployment mechanics.
6. Check user status using an admin account if you suspect the user is locked or requires a password change.

Example check with Cypher Shell; the command will prompt for the password:

~~~bash
cypher-shell -a neo4j+s://graph.example.com:7687 -u app_user -d appdb
~~~

Do not pass passwords directly on the command line or write them into scripts/logs. Command lines can be saved in shell history or exposed in process lists.

`AuthorizationExpiredException` or `TokenExpiredException` differs from an initially wrong password: the credentials currently in use may have expired or been revoked. If the application uses a token manager, check the token issuance flow and refresh behavior; do not simply keep retrying the same expired token.

## 8. Distinguishing Authentication from Authorization

Authentication answers "who are you?". Authorization answers "what are you allowed to do?".

A user can log in successfully and still be unable to access a database or run queries:

- Lacks `ACCESS` on the target database.
- Missing `MATCH`/`READ` privileges for nodes or relationships.
- Missing `CREATE`, `SET PROPERTY`, or `DELETE` privileges on writes.
- Roles were granted on a different graph/database than the one SDN is using.

Permission errors usually surface when querying or opening a session against the target database. Check roles and privileges using an admin account; do not grant full DBMS admin privileges to the runtime user just to make the error disappear.

## 9. Diagnosing Routing Errors in a Cluster

With `neo4j://`, the Driver connects to a routing entry point, receives the routing table, and then uses the addresses in that table to send read/write transactions to the appropriate members. Therefore, simply being able to reach the initial address does not prove the entire cluster is reachable from the application.

Common causes:

- Hostnames in the routing table cannot be resolved from the application container/pod.
- Firewalls only open ports to the entry point, not to the advertised member addresses.
- Neo4j advertised addresses use internal hostnames unreachable by clients.
- DNS returns different addresses across laptops, containers, and production networks.
- The cluster is changing topology or the database is not yet online.
- A `bolt://` direct URI is being used when routing/failover is required.

`DiscoveryException` indicates the Driver encountered an issue fetching the routing table; this can be temporary while cluster topology is changing. If no valid routing table can be retrieved from routing servers, the Driver may end with `ServiceUnavailableException`. `FatalDiscoveryException` may occur when a routing table cannot be fetched for the requested database, such as when the database does not exist.

Checks:

1. Use `neo4j://` or `neo4j+s://` if the application requires routing.
2. Confirm the seed host and Bolt port are reachable.
3. From the application environment itself, resolve DNS and open TCP connections to the advertised member addresses.
4. Check `server.bolt.advertised_address` and Neo4j routing/advertised address configuration against the topology.
5. Check firewalls/security groups/network policies for all required members.
6. Confirm the target database is online and exists in the DBMS.

The Driver provides a custom address resolver to map cluster addresses when DNS or advertised addresses do not fit the client network. Use a resolver only after understanding the topology and the real addresses that must be reached; a resolver cannot fix an offline cluster member or a firewall blocking traffic.

## 10. Checking Database Name and Database State

Since Neo4j 4, a DBMS can host multiple databases. The URI connects to the DBMS; the database is chosen separately per session. SDN supports static database configuration:

~~~yaml
spring:
  data:
    neo4j:
      database: appdb
~~~

Or dynamic selection via `DatabaseSelectionProvider` in imperative applications and `ReactiveDatabaseSelectionProvider` in reactive applications. If no database selection is configured, the session uses the default database for the user/DBMS.

Possible issues:

- Database name has a typo or differs in casing/spelling from the actual name.
- Database has not been created yet.
- Database is `offline`, `quarantined`, or not ready.
- User lacks `ACCESS` privilege on the database.
- Database selection provider returns an invalid tenant name.
- Application is running under the wrong profile and pointing to another environment's database.

SDN does not create new databases automatically. Create the database using admin tools or migration/infra scripts before the application uses it.

An admin account can inspect databases with:

~~~cypher
SHOW DATABASES;
~~~

Test the application database directly with Cypher Shell:

~~~bash
cypher-shell -a neo4j+s://graph.example.com:7687 -u app_user -d appdb
~~~

If the default session succeeds but a session for `appdb` fails, check the database name, state, and the user's `ACCESS` privilege on `appdb`.

## 11. Checking Dynamic Database Selection

In multi-tenant applications, a provider can pick the database based on the tenant or security context. Errors often arise when the tenant key does not match a real database, a request lacks tenant context, or the provider returns an unexpected value.

Static imperative provider example:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.core.DatabaseSelectionProvider;

@Configuration
public class Neo4jDatabaseConfiguration {

    @Bean
    DatabaseSelectionProvider databaseSelectionProvider() {
        return DatabaseSelectionProvider
            .createStaticDatabaseSelectionProvider("appdb");
    }
}
~~~

With a dynamic provider, log the chosen database selection at an appropriate level without logging sensitive tenant data. Verify the selection is resolved properly at the start of each transaction and does not change mid-way across operations requiring the same database. Do not take a database name directly from a request without validating against an allowlist or a controlled tenant mapping.

## 12. Using a Probe Query to Separate Connection Errors from Database Errors

After `verifyConnectivity()` succeeds, open a session to the database SDN uses and run a lightweight query:

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.SessionConfig;

public class Neo4jDatabaseProbe {

    private final Driver driver;

    public Neo4jDatabaseProbe(Driver driver) {
        this.driver = driver;
    }

    public void verifyDatabase(String database) {
        try (var session = driver.session(
                SessionConfig.builder()
                    .withDatabase(database)
                    .build())) {
            session.run("RETURN 1 AS probe").single();
        }
    }
}
~~~

`verifyConnectivity()` checks connectivity to the DBMS; the probe with `withDatabase(database)` additionally verifies opening a session and running a query on the specified database. `RETURN 1` does not confirm all repository read/write graph privileges. If you need to verify business privileges, run a representative read-only query as the same user.

## 13. Error and Cause Reference Table

| Error/symptom | Likely failing layer | First thing to check |
|---|---|---|
| `UnknownHostException` | DNS/host | Hostname, DNS inside container/pod |
| `ConnectException: Connection refused` | TCP/port/listener | Bolt port, service, firewall, port mapping |
| Connect timeout | Network/routing | Routes, firewall, advertised addresses |
| `SSLHandshakeException` | TLS | URI scheme, certificate, TLS config |
| `PKIX path building failed` | Certificate trust | CA chain and JVM trust store |
| Hostname/SAN mismatch | Certificate identity | Hostname in URI vs. SAN |
| `AuthenticationException` | Authentication | Username, password, secret rotation |
| `AuthorizationExpiredException`/`TokenExpiredException` | Token lifecycle | Token expiry and refresh |
| `SecurityException` on query | Authorization/security | ACCESS and graph privileges |
| `DiscoveryException` | Routing table | Seed host, routing addresses, cluster topology |
| `ServiceUnavailableException` | Connectivity/cluster | Member availability, network, routing table |
| `FatalDiscoveryException` | Routing/database selection | Database name and routing table for the database |
| Database not found | Database selection | `spring.data.neo4j.database`, `SHOW DATABASES` |
| Repository works but health is DOWN | Health indicator selects a different database | User's default database vs. SDN database |

Read the underlying cause inside Spring's `DataAccessException` or wrapper exceptions if SDN translates the error. Retain the Neo4j error code, exception type, and root cause when logging; never log credentials or tokens.

## 14. Enabling Logging and Observing at the Right Level

In development/staging environments, you can increase Driver logging to observe connections and routing:

~~~yaml
logging:
  level:
    org.neo4j.driver: DEBUG
~~~

Logger names and useful log levels may vary by Driver version. Enable only during investigation, limit output, and inspect logs before sharing. Never leave passwords, auth tokens, certificate private keys, or sensitive information in logs.

Alongside application logs, cross-check:

- Whether Neo4j's Bolt connector is listening on the expected host/port.
- Whether Neo4j server logs show TLS, authentication, or database state errors.
- DNS and TCP from the application environment to seed hosts/members.
- Database state via `SHOW DATABASES`.
- When secrets/certificates were rotated relative to when errors started.

A brief routing error during cluster topology changes may recover on its own. If the error repeats, inspect advertised addresses, network, and member health instead of just increasing retries or timeouts.

## 15. Step-by-Step Diagnostic Order

1. Confirm the active Spring profile and runtime value of `spring.neo4j.uri`.
2. Confirm the URI uses the proper scheme, hostname, and Bolt port.
3. Verify DNS and TCP port 7687 from the exact container/pod/host running the application.
4. Check TLS scheme, certificate chain, hostname SAN, and JVM trust store.
5. Verify username/password or token; check secret rotation.
6. Call `Driver.verifyConnectivity()` to isolate DBMS connectivity errors.
7. If using a cluster, verify the routing scheme and reachability of all advertised addresses.
8. Confirm the configured database exists, is online, and has the exact name.
9. Open a session to the target database and run `RETURN 1`.
10. Check `ACCESS` and graph privileges if business queries are still denied.
11. Cross-reference the root cause, Neo4j error code, and server logs; change only one configuration layer at a time.

## 16. Common Troubleshooting Mistakes

| Wrong approach | Why it fails | Right approach |
|---|---|---|
| Using port `7474` for Java Driver | Usually the HTTP endpoint, not Bolt | Use the configured Bolt port, typically `7687` |
| Using `bolt://` for a cluster and expecting routing | Direct driver does not fetch routing tables | Use `neo4j://` or `neo4j+s://` |
| Using `neo4j+s://` for a certificate not trusted by a CA | Certificate verification fails | Install proper CA chain; only use self-signed schemes in controlled environments |
| Using `+ssc` to bypass certificate errors in production | Weakens server identity verification | Issue a valid certificate and matching hostname |
| Changing password on PKIX errors | PKIX is a trust chain error, not credentials | Fix CA/trust store and URI scheme |
| Creating a Driver per request | Repeatedly creates connection pools, wasting resources | Use the Spring-managed singleton Driver |
| Checking only the seed host in a cluster | Members in the routing table may still be unreachable | Check DNS/firewalls to advertised addresses |
| Assuming `spring.data.neo4j.database` creates the database | SDN only selects an existing database | Create the database via admin/migration tools |
| Granting admin rights to fix ACCESS errors | Runtime user gets excessive privileges | Grant minimal `ACCESS` and graph privileges |
| Retrying infinitely on bad password/token | Configuration errors do not self-heal | Fix credentials or refresh token |
| Calling only `verifyConnectivity()` and assuming repositories work | Does not verify database selection and graph privileges | Probe the target database and a representative read-only query |

## 17. Self-Check

1. Why does creating a `Driver` successfully not prove Neo4j is reachable?
2. What is the difference between `neo4j://` and `bolt://`?
3. How do `neo4j+s://` and `neo4j+ssc://` differ in certificate trust requirements?
4. Why should `+ssc` not be used as a quick fix for TLS errors in production?
5. How does `AuthenticationException` differ from an authorization error?
6. Why does a routing driver need access to the cluster's advertised addresses?
7. What do `DiscoveryException` and `ServiceUnavailableException` suggest when diagnosing?
8. Does SDN automatically create the database selected by `spring.data.neo4j.database`?
9. How does `verifyConnectivity()` differ from a probe query using `SessionConfig.withDatabase(...)`?
10. Why should you not retry infinitely when credentials are wrong or the database name does not exist?

When SDN cannot connect to Neo4j, determine whether the failure belongs to URI/network, TLS, authentication, routing, or database selection. Use the right Bolt URI scheme, validate certificates and credentials, verify all cluster routing addresses, and probe the target database with an explicit session. Keep a shared Driver, never log secrets, and never use admin privileges or trust-all settings to work around configuration errors.

References:

- [Spring Data Neo4j – Getting started and connection configuration](https://docs.spring.io/spring-data/neo4j/reference/getting-started.html)
- [Spring Data Neo4j FAQ – Multiple databases and database selection](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
- [Neo4j Java Driver – Connection](https://neo4j.com/docs/java-manual/current/connect/)
- [Neo4j Java Driver – Advanced connection information](https://neo4j.com/docs/java-manual/current/connect-advanced/)
- [Neo4j Java Driver API – Exceptions](https://neo4j.com/docs/api/java-driver/current/org.neo4j.driver/org/neo4j/driver/exceptions/package-summary.html)
- [Neo4j Operations Manual – SSL framework](https://neo4j.com/docs/operations-manual/current/security/ssl-framework/)
