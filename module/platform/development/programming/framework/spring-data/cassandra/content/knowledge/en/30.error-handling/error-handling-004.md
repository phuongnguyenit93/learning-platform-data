# Authentication, Authorization, DNS, and TLS Errors in Spring Data Cassandra

In an application using **Spring Data Cassandra**, a simple operation like `repository.findById(id)` or `CassandraTemplate.selectOne(...)` can fail before the CQL statement actually executes. The root cause may lie in a Cassandra node's hostname, network connectivity, TLS handshake, login credentials, or the role's permissions on the table. Diagnosing the right layer avoids editing the wrong configuration, prevents futile retries, and avoids exposing access secrets.

This lesson focuses on four error categories—**authentication**, **authorization**, **DNS**, and **TLS**—when Spring Data Cassandra communicates with Apache Cassandra via the Java Driver and the CQL protocol. Beyond fixing errors, we need to understand why a distributed cluster's configuration makes symptoms differ from a single-machine database.

## 1. Path of a CQL Operation

~~~mermaid
flowchart TD
    A["Repository / CassandraTemplate"] --> B["Cassandra Java Driver"]
    B --> C["DNS resolution and routing to node"]
    C --> D["TCP connection to CQL port"]
    D --> E{"Does node require TLS?"}
    E -->|Yes| F["TLS handshake: CA, SAN, validity period, mTLS"]
    E -->|No| G["CQL protocol handshake"]
    F --> G
    G --> H["Authenticate role / credentials"]
    H --> I["Check permissions on CQL resource"]
    I --> J["Execute statement and return results"]
~~~

The diagram illustrates the **diagnostic order**, not a guarantee that every error occurs once in strict sequence. The Driver may open multiple connections, discover topology, and route requests across nodes. Thus, a single contact point connecting successfully does not prove all nodes discovered by the driver have valid DNS, network paths, or certificates.

Distinguish two commonly confused terms:

- **Authentication:** Does Cassandra recognize and accept the login role? Check credentials, whether the role has `LOGIN` privilege, and the cluster's authenticator mechanism.
- **Authorization:** Does the logged-in role have permission to execute `SELECT`, `MODIFY`, `CREATE`, etc. on the target resource?

Do not infer a Cassandra login failure merely because an external API returns HTTP 401, or infer missing CQL permissions merely because an API returns HTTP 403. These are two independent security layers: the application's HTTP users and the Cassandra role used by the application.

## 2. Layer-by-Layer Error Identification Table

| Layer | Common Symptoms | Check First | Handling Approach |
| --- | --- | --- | --- |
| DNS | `UnknownHostException`; contact point hostname fails to resolve; discovered node has unusable name/address | DNS from the application's **actual runtime**; hostnames of contact points and discovered nodes | Fix DNS records, search domains, service discovery config, or node broadcast addresses |
| TCP / network | Connection refused, connect timeout, cannot reach CQL port | Firewalls, routes, actual CQL port, network policies | Open the proper network path; fix address or port |
| TLS | `SSLHandshakeException`, `PKIX path building failed`, hostname mismatch, client certificate error | Server certificates, CA chain, SAN, truststore, mTLS, TLS port | Update truststore/certificates and corresponding TLS settings |
| Authentication | Authentication failed, invalid credentials, role not permitted to log in | Role, authenticator mechanism, active username/password, rotation timing | Fix secret or role with `LOGIN` privilege; synchronize client/server config |
| Authorization | Unauthorized / missing permission on `SELECT`, `INSERT`, `UPDATE`, ... | Actual CQL, keyspace/table, and application role permissions | Grant least-privilege permissions required on the exact resources |

**Note:** Cassandra Java Driver's `AllNodesFailedException` is a *composite* error. It does not by itself mean all nodes are down. Underlying causes can differ per node—for instance, one node fails TLS, one times out, and another fails DNS resolution. Always inspect **per-node errors and the cause chain** before drawing conclusions.

## 3. Authentication Errors: Connected, Unable to Log In

In a cluster with `PasswordAuthenticator` enabled, the application must provide valid credentials to Cassandra. If the cluster uses another authentication scheme, configure a compatible auth provider on the Java Driver; for example, username/password only applies when supported by the server-side authenticator.

A typical Spring Boot 3.x configuration:

~~~yaml
spring:
  cassandra:
    contact-points:
      - cassandra-1.internal.example:9042
      - cassandra-2.internal.example:9042
    local-datacenter: dc1
    keyspace-name: catalog
    username: ${CASSANDRA_USERNAME}
    password: ${CASSANDRA_PASSWORD}
~~~

The values above are illustrative only: replace `dc1`, hostnames, port, and keyspace for your cluster. Secrets should be injected via environment variables or a secret manager, never hard-coded in repositories or written to logs. Property names may differ if the project uses an older Spring Boot line; for example, Spring Boot 2.x uses different Cassandra property prefixes.

Checklist when login fails:

1. **Confirm prior TCP/TLS connectivity:** if it failed earlier at DNS or TLS, changing the password will not fix it.
2. **Confirm the right cluster:** the hostname may point to a staging/production environment different from where the role was created.
3. **Check role and credentials:** exact username, password has not changed or expired during secret rotation, and the role still has `LOGIN` enabled.
4. **Check authentication mechanism:** has the server enabled the right authenticator? Which auth provider is the application using?
5. **Check existing connections:** credentials are typically used when establishing connections; after rotation, sessions/connections may need to be recreated according to your operational design.

Example CQL executed by an administrator with appropriate privileges:

~~~sql
CREATE ROLE catalog_reader
WITH PASSWORD = '<securely-provisioned-secret>'
AND LOGIN = true
AND SUPERUSER = false;
~~~

The `<securely-provisioned-secret>` placeholder is descriptive, **not an actual password to use**. In real environments, avoid entering plaintext secrets into shared scripts, command history, or pipeline logs. Creating a new role is not enough either: the role needs permissions on resources as covered next.

**Do not retry continuously** with the same username/password already rejected by Cassandra. Retrying does not grant new access, can increase load, and masks the underlying configuration error. Emit an internal alert or mark the dependency unready for operators to address.

## 4. Authorization Errors: Logged In, CQL Rejected

Cassandra grants permissions to **Cassandra roles**, and does not automatically inherit `USER`, `ADMIN`, or JWT scopes from Spring Security. A service may authenticate cleanly at startup and read metadata, yet still be denied when running `findById` on a specific table.

Suppose the application only reads the `catalog.products` table:

~~~sql
GRANT SELECT ON TABLE catalog.products TO catalog_reader;
LIST ALL PERMISSIONS OF catalog_reader;
~~~

If the service also writes data, grant only the permissions matching its operations:

~~~sql
GRANT MODIFY ON TABLE catalog.products TO catalog_writer;
~~~

In Cassandra, `MODIFY` covers data-mutating operations such as `INSERT`, `UPDATE`, and `DELETE`; `SELECT` covers reads. Permissions granted on a keyspace have broader scope than those granted on a single table. If using role inheritance, inspect inherited permissions as well, not just directly granted ones.

When diagnosing, compare the **actual CQL sent by the driver** against the **actual resource**:

| Spring Data Operation | Typical CQL | Cassandra Permission to Check |
| --- | --- | --- |
| `repository.findById(id)` | `SELECT ... FROM catalog.products WHERE ...` | `SELECT` on the table |
| `repository.save(entity)` | `INSERT` or `UPDATE` depending on mapping/write path | `MODIFY` on the table |
| `repository.deleteById(id)` | `DELETE FROM catalog.products ...` | `MODIFY` on the table |
| Schema initialization if table creation is enabled | `CREATE TABLE ...` | Appropriate DDL permission on the keyspace |
| Application uses custom CQL via `CassandraTemplate` | Depends on the specific CQL statement | Inspect the exact operation invoked |

Do not confuse missing-permission errors with non-existent tables, wrong keyspaces, or invalid CQL queries. Those errors have different causes and fixes. For a production service, manage schemas and roles through controlled migration/provisioning workflows; never grant `SUPERUSER` just to make a query work.

## 5. DNS Errors: Contact Points and Discovered Node Addresses

The Cassandra Driver uses **contact points** to bootstrap connections, then fetches topology information and may connect to other nodes. Hence there are two problem categories:

- **Unresolvable contact point:** e.g., misspelled hostname, wrong search domain, private DNS unavailable inside containers, or changed Kubernetes Service configuration.
- **Contact point resolves, but discovered nodes are unreachable:** node addresses broadcast to clients lack a route, hostnames only work inside another network, or per-node DNS records are missing or stale. In this case, the application may connect initially and then fail when executing requests.

From the host running the application, you can test using:

~~~bash
nslookup cassandra-1.internal.example
getent hosts cassandra-1.internal.example
nc -vz cassandra-1.internal.example 9042
~~~

`getent` and `nc` are not present on every OS or container image; in PowerShell you can use:

~~~powershell
Resolve-DnsName cassandra-1.internal.example
Test-NetConnection cassandra-1.internal.example -Port 9042
~~~

**Limits of these checks:** DNS success only proves name resolution where executed; TCP success only proves the port accepts connections. Neither proves TLS, authentication, or CQL authorization. Run the same checks from the **application's pod/container/VM** because DNS, proxies, and routes on a developer laptop may differ.

Additional items to verify in a multi-node cluster:

1. Contact point list and local datacenter match the cluster.
2. Every node address discovered by the driver is resolvable and reachable from the application runtime.
3. Client-facing broadcast settings (such as `broadcast_rpc_address` in Cassandra deployments using it) reflect addresses clients can actually reach.
4. Private/public addresses, zoned DNS, and network policies do not isolate a subset of nodes.

If name resolution works intermittently, capture timestamps, the resolver used, DNS responses, and affected nodes. Changing only contact points may hide the symptom without fixing the broadcast addresses of remaining nodes.

## 6. TLS Errors: Trusting Certificates and Verifying Node Identity

TLS secures the channel between the application and the CQL endpoint. The TLS handshake happens **before** Cassandra authentication on a TLS-enabled connection. Distinguish three checks:

1. **Trust:** the client's truststore trusts the CA signing the server certificate and the complete certificate chain.
2. **Endpoint identity:** the hostname the client connects to matches a valid name in the certificate's SAN (according to the client's hostname verification configuration).
3. **mTLS if required by the cluster:** in addition to the server certificate, the client must present a valid client certificate and private key.

Common failures:

| Symptom | Interpretation and Investigation |
| --- | --- |
| `PKIX path building failed` | CA or certificate chain is not trusted by the truststore |
| `No subject alternative DNS name matching ...` | SAN lacks the hostname in use; node may broadcast an IP while the certificate only has DNS names |
| `certificate expired` / `not yet valid` | Certificate validity window or system clock issue |
| `bad_certificate` / `certificate_required` | Check client certificate, private key, and mTLS config |
| `wrong version number` / `unrecognized_name` / connection closed during handshake | Possible TLS/plaintext port mismatch, wrong SNI, or incompatible endpoint; compare server config and handshake traces |

Test the TLS endpoint (run once you confirm the CQL endpoint **has TLS enabled**):

~~~bash
openssl s_client \
  -connect cassandra-1.internal.example:9042 \
  -servername cassandra-1.internal.example \
  -verify_hostname cassandra-1.internal.example \
  -showcerts
~~~

This command displays certificates and verification details; it does not test CQL permissions. If connecting by IP address, the certificate must match the active IP/hostname verification mode. Never solve SAN errors by disabling hostname verification in production.

With the Java Driver, TLS can be configured via an SSL engine factory and truststore/keystore, or via an `SSLContext` when the application explicitly configures `CqlSession`. Example core session builder snippet:

~~~java
CqlSession session = CqlSession.builder()
    .addContactPoint(new InetSocketAddress("cassandra-1.internal.example", 9042))
    .withLocalDatacenter("dc1")
    .withAuthCredentials(username, password)
    .withSslContext(sslContext)
    .build();
~~~

In this example, `sslContext` must be **initialized beforehand** with a trust manager trusting the cluster CA and a key manager if mTLS is needed. This illustrates attaching TLS to the driver; do not create a new `CqlSession` per request. In a Spring Boot app, pick **one** session management mechanism consistent with auto-configuration or your project's custom session config. In real deployments, verify endpoint identity verification options on the driver/SSL engine factory for your exact version.

**Never remediate by** using a trust-all trust manager, disabling hostname checks, falling back to plaintext arbitrarily, or copying private keys into source code. Those workarounds may make connections "work" while defeating TLS security.

## 7. Diagnosing the Right Layer When Spring Throws an Exception

Spring Data Cassandra and the Java Driver can wrap multiple exceptions. Thus, the exception class caught at the service layer is not always the root cause.

Example:

~~~text
org.springframework.dao.DataAccessResourceFailureException
  caused by: AllNodesFailedException
    node A -> SSLHandshakeException: PKIX path building failed
    node B -> ConnectTimeoutException
~~~

This is an **illustrative diagram** of a failure chain, not a guarantee of exact exception classes or message formats across all versions. In practice, inspect the cause chain and per-node errors provided by the driver.

Practical troubleshooting steps:

1. Identify **timing**: session creation, first repository call, switching nodes after running for a while, or only on a specific query.
2. Identify **scope**: all nodes, a few nodes, one role, one table, one read/write operation, or only one deployment environment.
3. Record the **error layer closest to the root cause**: `UnknownHostException`, TLS error, authentication failed, or unauthorized CQL.
4. Perform minimal checks in order: DNS → TCP → TLS → login → permissions for a representative query.
5. After fixing, retest using the **application's actual role and network**, not merely an admin account from a laptop.

A compact decision flowchart:

~~~mermaid
flowchart TD
    A["Cassandra operation failed"] --> B{"Node name resolves?"}
    B -->|No| C["Check DNS / broadcast address"]
    B -->|Yes| D{"Reachable on CQL port?"}
    D -->|No| E["Check TCP / route / firewall"]
    D -->|Yes| F{"TLS handshake succeeds?"}
    F -->|No| G["Check CA / SAN / mTLS / TLS port"]
    F -->|Yes| H{"Login succeeds?"}
    H -->|No| I["Check credentials / LOGIN / authenticator"]
    H -->|Yes| J{"CQL permitted?"}
    J -->|No| K["Check role permissions on keyspace/table"]
    J -->|Yes| L["Continue diagnosing CQL, consistency, and performance"]
~~~

On clusters without TLS enabled, skip the TLS handshake branch while still verifying security settings according to deployment policy.

### Logging Enough to Investigate Without Leaking Secrets

Logs should include timestamp, environment, cluster/datacenter, logical operation name, error type, involved node(s), and correlation/request ID. If using dynamic CQL or sensitive data, control logging of raw queries and bind values.

Never log:

- Passwords, tokens, secret contents, private keys, or truststore passwords.
- Full connection strings containing credentials.
- Personal data in bind parameters or raw stack traces returned directly to end users.

For an HTTP service calling Cassandra, a failure of **the service logging into Cassandra** is usually an internal infrastructure/configuration issue; do not automatically return HTTP 401 to the user, because 401 implies the HTTP caller must re-authenticate. Map API status codes according to your API contract and failure semantics (e.g., 503 for a temporarily unavailable dependency); always preserve details in internal observability systems.

## 8. Retries, Readiness, and Safe Recovery

These four error categories do not share the same retry policy:

| Error Category | Should Auto-Retry? | Why |
| --- | --- | --- |
| Wrong credentials / role locked from login | No unbounded retries | Misconfiguration stays broken until updated |
| Missing CQL permissions | No | Retrying does not grant permissions |
| Unresolvable DNS | Bounded retry when transient failure suspected | Resolver or service discovery may recover, though a wrong hostname requires a config fix |
| Invalid TLS trust/SAN/mTLS | No unbounded retries | Certificates or truststore must be updated |
| TCP timeout due to network disruption | Bounded retry with backoff possible | Must consider idempotency and driver retry policy |

Do not blindly retry CQL write operations outside policies that account for idempotency; a request may have already reached a node before the client timed out. Avoid stacking retry loops simultaneously in the Java Driver, Spring service, and API gateway.

For monitoring:

- **Readiness:** if core functionality requires Cassandra, the application should not accept traffic before this essential dependency is ready. Readiness should rely on executing a well-designed check operation, not just DNS returning an IP.
- **Liveness:** do not mark the Java process "dead" simply because Cassandra is transiently failing; otherwise restart loops will hinder investigation.
- **Metrics/logs:** track connection failure rates, TLS handshake errors, authentication failures, and unauthorized CQL by node and time, alongside request success/failure counts.

If verifying access permissions, querying `system.local` can verify basic connectivity and authentication, **but does not prove** the role has permissions on business tables. Run a lightweight query against the actual table used by the service, preferring a known partition key and avoiding `ALLOW FILTERING` or large table scans just for a health check.

When rotating credentials or certificates, provide a transition window for old/new values per system policy, roll out incrementally, and verify new connections before revoking old values. Especially in multi-node Cassandra clusters, certificates and address configurations must be consistent **across every node the driver may select**.

## 9. Practical Scenarios

### Scenario A — App Enables TLS and Suddenly Fails to Start

Logs show `AllNodesFailedException` with a child error `PKIX path building failed`. DNS and TCP to the contact point both succeed.

**Analysis:** the connection reached the server far enough to begin TLS, but the client could not build a trust chain for the server certificate. Focus on checking the CA, intermediate certificates, and deployed truststore; do not change the Cassandra password "just to test".

**Verification after fix:** TLS connects from the application runtime; the driver builds a session; business queries succeed using the app role.

### Scenario B — Reads Work, Writes Are Denied

`repository.findById(id)` returns data, while `repository.save(entity)` fails with an unauthorized message on `catalog.products`.

**Analysis:** authentication and `SELECT` permission are sufficient for reads. Check the role and `MODIFY` permission on the table the write statement actually targets. Do not grant `SUPERUSER`, and do not edit DNS/TLS settings.

### Scenario C — Starts Up Cleanly, Then Fails Sporadically by Node

One contact point resolves and connects cleanly. Once the driver discovers topology, some requests hit a node whose private address is unroutable from the application's Kubernetes cluster.

**Analysis:** do not check only the contact point; inspect the CQL address each node broadcasts, per-node DNS, and network policies. Fixing only the contact point list may allow the error to reappear whenever the driver selects another node.

### Scenario D — Switching from Hostname to IP Triggers TLS Errors

A service switches contact points to IPs to "bypass DNS" and hits hostname/SAN verification errors.

**Analysis:** the certificate may be valid for the old hostname but not for the IP address in use. Connect using an address matching the certificate or issue a certificate with an appropriate SAN; keep identity verification enabled.

## 10. Self-Check Exercises

**Question 1.** Is `AllNodesFailedException` enough to conclude the entire Cassandra cluster is down?

**Answer:** No. Inspect per-node child errors; the issue could be DNS, TCP, TLS, or authentication, occurring across nodes for different reasons.

**Question 2.** A service logs in successfully, yet `DELETE FROM catalog.products ...` is denied. What should be checked first?

**Answer:** The role the service actually uses and its `MODIFY` permission on `catalog.products` (or corresponding inherited permissions). Do not change the password when authentication already succeeded.

**Question 3.** Both `nslookup` and `nc` succeed. Does that prove the Cassandra connection is usable?

**Answer:** No. You still need to verify TLS, authentication mechanism, CQL permissions, and reachability of all nodes discovered by the driver.

**Question 4.** Why shouldn't you disable certificate verification to resolve `PKIX` or SAN errors?

**Answer:** Because the client could accept the wrong server or allow traffic interception; fix the truststore, certificate chain, and endpoint identity instead.

**Question 5.** When should retries be considered?

**Answer:** For likely transient failures such as DNS/network blips, and only with bounds, backoff, and idempotency evaluation. Invalid credentials, missing permissions, or invalid certificates require configuration fixes.

---

## Checklist Before Marking an Issue Resolved

- [ ] Application resolves both contact points **and** node addresses the driver needs to reach.
- [ ] The actual CQL port is reachable from the application's runtime environment.
- [ ] If TLS is enabled, trust chain, SAN, expiration, mTLS, and port are verified.
- [ ] The Cassandra role logs in with current credentials and has `LOGIN` enabled.
- [ ] The role holds least-privilege permissions for the exact repository/template operations used.
- [ ] No secrets or sensitive bind values appear in logs, committed configs, or API responses.
- [ ] Tested a representative read/write operation from the same runtime using the application's exact role.
- [ ] Retry/readiness behavior matches the failure type and does not mask configuration bugs needing fixes.

**Takeaway:** In Spring Data Cassandra, a repository failure can originate from an entirely different layer than the CQL query. Follow **DNS → TCP → TLS → authentication → authorization → CQL execution**, inspect the deepest cause per node, and verify in the exact environment with the application's exact role.
