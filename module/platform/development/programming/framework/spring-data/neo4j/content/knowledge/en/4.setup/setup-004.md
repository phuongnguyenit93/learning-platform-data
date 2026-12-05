# bolt/neo4j URIs, Connection Ports, and Authentication Credentials

For Spring Data Neo4j to work with the database, the Java application must know where the Neo4j server is located, which protocol to use, which port to connect through, and which account to authenticate with. These details are grouped into the connection URI and authentication configuration of Neo4j Java Driver. Spring Boot exposes them under the `spring.neo4j` configuration properties, and Spring Data Neo4j then uses the driver to execute Cypher queries and map data.

In this lesson, you will distinguish Bolt connections from Neo4j's HTTP interface, understand the `bolt://` and `neo4j://` schemes, choose the right port, configure TLS and authentication credentials, and verify connectivity from a Spring Boot application.

## 1. What Makes Up a Neo4j Connection?

A typical connection URI has the form:

```text
<scheme>://<host>[:<port>]
```

Where:

- `scheme` selects the protocol, routing mechanism, and connection encryption mode.
- `host` is a DNS name or IP address reachable from the application process.
- `port` is the service port. If omitted, the driver uses the default port for the scheme.

Example of connecting to Neo4j running on the same machine as the application:

```text
bolt://localhost:7687
```

Here, `bolt` is the scheme, `localhost` is the host, and `7687` is the Bolt port. This URI only tells the driver how to locate and connect to the server. Username, password, and target database are configured separately.

A complete working connection also depends on the following conditions:

1. The Neo4j process is running and the Bolt service is enabled.
2. The application host can resolve `host` and has a network path to `port`.
3. Client TLS settings are compatible with the server certificate if using an encrypted connection.
4. The provided account has valid credentials and sufficient privileges on the target database.

Succeeding at one layer does not prove the remaining layers are correct. For example, being able to open Neo4j Browser over HTTP does not mean the Java application can reach the Bolt port.

## 2. Distinguishing Bolt and HTTP

Neo4j exposes multiple ports for different purposes. In typical installations, the default ports are:

| Port | Protocol/Service | Common Purpose |
|---|---|---|
| `7687` | Bolt | Binary connections from Neo4j Java Driver, Spring Data Neo4j, and other driver-based apps |
| `7474` | HTTP | Neo4j Browser web UI and HTTP endpoints when enabled |
| `7473` | HTTPS | TLS-encrypted web/HTTP access when enabled |

Spring Data Neo4j applications use the Java Driver and connect over Bolt, usually on port `7687`. Neo4j Browser is a web interface, usually accessed at `http://localhost:7474` in development. The two services serve different purposes.

For example, the following configuration mistakenly points the Java application to the HTTP port:

```text
bolt://localhost:7474
```

This URI specifies the Bolt protocol yet uses the default HTTP port. The driver cannot complete a Bolt handshake with the HTTP service. The proper configuration for a local Neo4j server is usually:

```text
bolt://localhost:7687
```

You do not need to open every port to every application. If only the Spring Boot backend accesses the database, the network between the backend and Neo4j needs to allow Bolt. HTTP/HTTPS ports only need to be open for users or systems that actually access those web endpoints.

## 3. Choosing the `bolt://` or `neo4j://` Scheme

Neo4j Java Driver supports two fundamental connection styles:

| Scheme | Behavior | Common Use Case |
|---|---|---|
| `bolt://` | Direct connection to the specified server | Single Neo4j server or when the application must connect directly to a specific endpoint |
| `neo4j://` | Routing-enabled connection; driver retrieves routing information from the server and picks an appropriate server | Neo4j clusters or deployments requiring role-based server routing |

For standalone local Neo4j, the following URI is the simplest choice:

```text
bolt://localhost:7687
```

The following URI uses the routing mechanism:

```text
neo4j://localhost:7687
```

In a clustered environment, `neo4j://` lets the driver obtain a routing table and dispatch read/write operations to the appropriate server according to cluster topology. The application does not need to manually manage lists of readers and writers for every query.

Routing only works well if every address that Neo4j advertises to the driver is reachable from the application's network. A common pitfall when running in Docker or behind NAT is that the application reaches the initial seed address but cannot connect to the internal addresses returned by the cluster. When deploying routing, verify the advertised address configuration, DNS, firewalls, and network routing for all cluster members.

Choose the scheme based on deployment architecture. Use `bolt://` for direct connections when intentional; use `neo4j://` when you want the driver to perform routing. The scheme does not replace configuring the right host, port, and access permissions.

## 4. TLS and URI Variants

When data travels over a network, TLS encrypts the transport and verifies the server's identity. The driver provides the following scheme variants:

| Scheme | Connection | Certificate Semantics |
|---|---|---|
| `bolt://` | Direct Bolt, TLS not enabled by scheme | Suitable for trusted dev networks or setups where unencrypted traffic is permitted |
| `neo4j://` | Routed Bolt, TLS not enabled by scheme | Used when routing is configured and the environment does not require TLS |
| `bolt+s://` | Direct Bolt, with TLS | Verifies certificates against a trusted CA chain |
| `neo4j+s://` | Routing, with TLS | Verifies certificates against a trusted CA chain |
| `bolt+ssc://` | Direct Bolt, with TLS | Accepts self-signed certificates; normally only for controlled test environments |
| `neo4j+ssc://` | Routing, with TLS | Accepts self-signed certificates; normally only for controlled test environments |

Example URI using TLS with a certificate issued by a trusted CA:

```text
neo4j+s://graph.example.com:7687
```

Example using a direct Bolt connection with a self-signed certificate:

```text
bolt+ssc://localhost:7687
```

Both `+s` and `+ssc` suffixes enable TLS encryption, but they differ in how certificates are trusted. `+s` verifies certificates against a trusted CA; `+ssc` accepts self-signed certificates. Do not use self-signed certificate acceptance as a workaround for certificate errors in production. In real environments, install valid certificates and configure the trust chain properly.

TLS schemes still typically use Bolt port `7687`, unless the server is configured on a different port. TLS protects the transport, but it does not replace account authentication, database authorization, or secret management.

## 5. Local Neo4j Setup and Port Mapping

When running Neo4j with Docker, you can map the Bolt and HTTP ports from the container to the host machine. Minimal Compose example for a learning environment:

```yaml
services:
  neo4j:
    image: neo4j:5
    environment:
      NEO4J_AUTH: neo4j/${NEO4J_PASSWORD}
    ports:
      - "7474:7474"
      - "7687:7687"
    volumes:
      - neo4j_data:/data

volumes:
  neo4j_data:
```

Set the `NEO4J_PASSWORD` environment variable before running Compose. Replace the example value with a password specific to your environment; never put real passwords into Git. `NEO4J_AUTH` initializes the initial account for the Neo4j image. If the volume already contains an initialized database, changing the environment variable does not necessarily reset the password already stored in the database.

With the `"7687:7687"` mapping, processes running on the host machine connect to `localhost:7687`. If Spring Boot also runs on the same Docker Compose network, it should connect using the service name:

```text
bolt://neo4j:7687
```

Inside the backend container, `localhost` points to the backend container itself, not the Neo4j container. This is a common reason why a configuration works on a personal machine yet fails once the application is containerized.

After the container starts, open `http://localhost:7474` to access Neo4j Browser. Use Bolt port `7687` for the Java backend. In real environments, expose only the necessary ports and restrict access sources via network configuration or firewalls.

## 6. Configuring URI and Credentials in Spring Boot

Spring Boot auto-configures Neo4j Java Driver from `spring.neo4j` properties. Spring Data Neo4j uses that driver for repositories and graph operations. An `application.yml` configuration can be written as:

```yaml
spring:
  neo4j:
    uri: ${NEO4J_URI:bolt://localhost:7687}
    authentication:
      username: ${NEO4J_USERNAME:neo4j}
      password: ${NEO4J_PASSWORD}
  data:
    neo4j:
      database: ${NEO4J_DATABASE:neo4j}
```

Meaning of each property:

- `spring.neo4j.uri`: Connection URI consisting of scheme, host, and port.
- `spring.neo4j.authentication.username`: Neo4j account username.
- `spring.neo4j.authentication.password`: Password for the account.
- `spring.data.neo4j.database`: Database used by Spring Data Neo4j. If omitted, the driver/server applies the default database per Neo4j configuration.

The `${VAR_NAME:default_value}` expressions allow changing configuration per environment. For example, during local development, `NEO4J_URI` may be unset and the application falls back to `bolt://localhost:7687`. In container or staging environments, set `NEO4J_URI` to the appropriate URI. `NEO4J_PASSWORD` has no default value to prevent accidentally running the application with a sample password.

Set the environment variables before starting the application. Example in PowerShell:

```powershell
$env:NEO4J_URI = "bolt://localhost:7687"
$env:NEO4J_USERNAME = "neo4j"
$env:NEO4J_PASSWORD = "<environment-password>"
$env:NEO4J_DATABASE = "neo4j"
```

On Linux or macOS, you can export the corresponding variables in the application runtime environment. Deployment systems should retrieve the password from a secret manager or the platform's secret management mechanism rather than writing it directly into committed configuration files.

If running the backend in Docker Compose alongside Neo4j, set `NEO4J_URI` to `bolt://neo4j:7687`. If connecting to a cluster with routing and TLS, use a `neo4j+s://...` URI according to the address provided by your provider or administrator.

## 7. Accounts, Passwords, and Access Privileges

Neo4j authenticates users before allowing queries to run. In a basic setup, the application uses a username and password through an authentication mechanism supported by the driver. For the default account of a fresh installation, the username is typically `neo4j`; the password is set during initialization or according to deployment setup.

Key principles to follow:

1. **Never hardcode secrets in source code.** Do not put real passwords in `application.yml`, Dockerfiles, committed Compose files, or commands saved in shell history. Use environment variables or a secret manager.
2. **Separate accounts per application.** Do not use the administrator account for every backend. Create dedicated accounts with the minimum privileges needed on the database.
3. **Distinguish authentication from authorization.** A connection may authenticate successfully yet still be rejected when the account lacks read or write permissions on the required data.
4. **Plan secret rotation.** When changing a password, update the application's secrets and deploy consistently. Verify connectivity after the update so the backend does not continue using stale credentials.
5. **Encrypt connections over untrusted networks.** Choose the appropriate TLS scheme and manage certificates properly.

Do not embed username and password directly inside the URI as a hand-crafted string. Spring Boot provides dedicated authentication properties, separating server location from secrets and avoiding leaking credentials in logs or error messages containing the URI.

## 8. Verifying Connectivity Before Running the Application

When setting up a new configuration, testing layer by layer helps isolate errors faster.

**Step 1: Verify Neo4j is running.** Confirm the container or service is active. With Docker, check container status and startup logs to see if the database is ready.

**Step 2: Check the port from the application host.** In PowerShell, you can run:

```powershell
Test-NetConnection localhost -Port 7687
```

If `TcpTestSucceeded` is `False`, inspect Docker port mapping, Bolt configuration, firewall, host, and network path. A successful TCP check only proves the port is reachable; it does not verify the Bolt handshake, TLS, or authentication.

**Step 3: Test login with Cypher Shell.** If `cypher-shell` is installed, connect to the Bolt endpoint and enter the password when prompted:

```bash
cypher-shell -a bolt://localhost:7687 -u neo4j
```

After signing in, run a simple query:

```cypher
RETURN 1 AS connection_ok;
```

If the query returns `connection_ok = 1`, the Bolt connection and basic authentication are working. Exit the shell before testing the Spring Boot configuration.

**Step 4: Start the Spring Boot application.** Inspect startup logs to confirm the driver establishes a connection. Then invoke a repository or service with a simple query to confirm the application accesses the right database.

## 9. Common Configuration Errors

| Symptom | Possible Cause | How to Investigate |
|---|---|---|
| `Connection refused` | Neo4j is not running, Bolt is disabled, wrong host, or port not published | Check server status, Bolt config, and `7687` port mapping |
| Timeout | Blocked by firewall, wrong DNS, unreachable network route, or overloaded server | Check DNS, network path, firewall, and server readiness time |
| Handshake or protocol error | Using Bolt scheme with HTTP port, or connecting to a non-Bolt service | Verify the URI uses the Bolt port, usually `7687` |
| Authentication failure | Wrong username/password, password changed, or application secret not updated | Try logging in via Cypher Shell and cross-check runtime secrets |
| TLS certificate error | Expired certificate, hostname mismatch, or untrusted CA | Check certificate chain, hostname, and trust store; use the appropriate TLS scheme |
| Initial connection succeeds but routing fails | Server addresses in the routing table are unreachable from the application | Check advertised addresses, DNS, firewalls, and cluster ports |
| Login succeeds but queries are denied | Account lacks permissions on the database or operation | Check roles and minimum required privileges |
| Browser works but application fails | HTTP works, yet Bolt may not be exposed or backend URI is wrong | Test port `7687` separately and connect using Cypher Shell |

When reading logs, never publicly share passwords, tokens, URIs containing sensitive data, or internal identifiers. Mask secret values before sending logs to others.

## 10. Configuration Checklist for a New Environment

Before running a Spring Data Neo4j application, verify:

- [ ] Neo4j is running and the target database is ready.
- [ ] The URI uses the correct scheme: direct or routed, with or without TLS.
- [ ] The host is resolvable and reachable from the exact environment running Spring Boot.
- [ ] The backend connects to Bolt, usually on port `7687`; not confused with HTTP `7474` or HTTPS `7473`.
- [ ] Username and password are loaded from the environment or a secret manager.
- [ ] The account has the minimum required privileges on the selected database.
- [ ] If TLS is used, the certificate and hostname are properly verified.
- [ ] If routing is used, all addresses advertised in the routing table are reachable.
- [ ] Connectivity has been tested with the driver/Cypher Shell and a query has been verified from the application.

## 11. Self-Check

1. Why does Spring Data Neo4j connect to port `7687` instead of Neo4j Browser port `7474`?
2. What is the main difference between `bolt://` and `neo4j://`? When is routing needed?
3. How does the `neo4j+s://` scheme differ from `neo4j+ssc://` in terms of certificate verification?
4. Why does `localhost` inside a Spring Boot container not point to another Neo4j container?
5. Which Spring Boot properties configure the URI, username, password, and database?
6. If Neo4j Browser is accessible but the application reports `Connection refused`, which components would you check first?
