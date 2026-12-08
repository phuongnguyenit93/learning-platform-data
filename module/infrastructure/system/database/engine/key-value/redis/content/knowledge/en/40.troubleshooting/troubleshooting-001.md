# Connection Failures, Authentication Errors, and Invalid Certificates

A Java application reporting `Unable to connect to Redis` does not yet indicate whether Redis has received the request. The domain name may fail to resolve, the TCP port may be blocked, TLS may reject the certificate, or Redis may have returned a login error. Each scenario requires a different check. Changing the password when TCP cannot open only adds another variable; increasing the timeout when a certificate is expired only prolongs the failure.

This lesson builds a diagnostic approach starting from the connection path to identity and data access permissions. The scope covers standalone Redis, differences when using Sentinel or Cluster, command-line tools, and a Lettuce configuration example in Java. The domain names, accounts, certificate paths, and timeout budgets in the examples are illustrative data and must be replaced according to the actual environment.

## 1. Objectives and Connection Model

After this lesson, you should be able to:

- Identify whether an error belongs to DNS, TCP, TLS, AUTH, ACL, or connections to subsequently discovered nodes.
- Use evidence to distinguish between "did not reach Redis", "reached Redis but failed to log in", and "logged in but lacks permission".
- Diagnose certificate chain, hostname, expiration, and client certificate errors in the JVM.
- Fix the connection configuration properly, then verify with a new connection and an operation appropriate for the application.

A Redis connection using TLS typically goes through the following steps:

~~~mermaid
flowchart LR
    A[Effective configuration] --> B[DNS]
    B --> C[Open TCP]
    C --> D[TLS handshake and certificate verification]
    D --> E[AUTH or HELLO with AUTH]
    E --> F[ACL permission check for command and key]
    F --> G[Application operation]
    G --> H[Discovery or redirect to another node]
~~~

If the deployment uses plain TCP, skip the TLS step. If the application connects to Sentinel to find the primary, there is a connection path to Sentinel before the connection path to the Redis data node. With Cluster, a working seed only proves part of the path.

This model represents an order of reasoning, not a requirement that every client sends identical packets. A library may combine authentication and protocol negotiation in `HELLO`, execute initialization commands, and only then consider the connection ready.

### What Does Each Piece of Evidence Prove?

| Observation | What can be concluded | What cannot yet be concluded |
| --- | --- | --- |
| DNS returns an IP | The test machine obtained a name resolution result | The IP is the right target, TCP is open, or the JVM is using the same result |
| TCP opens successfully | A process or device is accepting TCP at the target | That it is Redis, TLS is valid, or authentication succeeds |
| TLS verification succeeds | A TLS channel was established according to the checked CA and target name | Redis accepts the username/password or allows reading the key |
| Redis returns `WRONGPASS` | Protocol exchange occurred with the corresponding Redis endpoint | The password is definitely the only wrong component |
| `PING` returns `PONG` with the application account | That connection can execute PING | That GET, HSET, XREADGROUP, or all application keys are allowed |
| An application operation succeeds | The path and permissions for that operation work at the time of testing | Every shard, replica, or subsequent reconnect will work |

Do not use the test result of one layer as substitute evidence for a subsequent layer.

## 2. Collect the Effective Configuration Before Attempting Fixes

The starting point is the configuration that the running process actually uses. Configuration files in the repository may differ from environment variables, mounted secrets, startup arguments, or configurations provided by the deployment platform.

Record a summary for the incident:

~~~text
UTC timestamp: 2026-11-29T04:20:00Z
Application/instance: checkout-api / instance-03
Environment: staging
Endpoint: cache.staging.example.internal
Port: 6379
Topology: standalone via platform-provided endpoint
TLS: enabled
ACL username: checkout-cache
Secret version: redis-checkout-v12
CA bundle version: internal-ca-2026-02
Java/client: actual version of JVM and Lettuce/Jedis
Root error: SSLHandshakeException -> PKIX path building failed
Scope: only instance-03 after the new deployment
~~~

The summary needs the secret version or identifier, not the password value. Do not log URIs containing passwords, private key contents, or full configurations. When comparing two instances, compare the endpoint, TLS mode, username, secret version, and truststore location first.

Read the exception cause chain instead of just the wrapper line. For example, `RedisConnectionFailureException` in Spring may wrap a Lettuce error; underneath it may be `UnknownHostException`, `ConnectException`, or `SSLHandshakeException`. The outer layer error name tells you where the call failed, while the deeper cause usually helps choose the next check.

An error that appears only after secret rotation must be correlated with the time new connections are created. Old connections may still work while new connections fail. Conversely, an error present on only one application image version suggests a difference in the JVM, CA bundle, or packaging configuration.

## 3. DNS and TCP: Test from Where the Application Runs

### 3.1. Do Not Use a Personal Machine to Represent Every Environment

A laptop on a VPN, a container in a cluster, and a server in a private subnet may use different DNS, routes, and network policies. Prioritize running tests from the failing instance or a diagnostic environment sharing the same network path. If you can only test from elsewhere, clearly record that limitation.

On Windows, suitable cmdlets are built in, for example:

~~~powershell
$redisEndpointHost = 'cache.staging.example.internal'
$redisEndpointPort = 6379

Resolve-DnsName -Name $redisEndpointHost
Test-NetConnection -ComputerName $redisEndpointHost -Port $redisEndpointPort -InformationLevel Detailed
~~~

`Resolve-DnsName` performs a name resolution query. Check the returned IP, record type, and DNS server being used; a result with an IP still needs to be cross-checked against the endpoint provisioned for the environment. See [Microsoft's Resolve-DnsName](https://learn.microsoft.com/en-us/powershell/module/dnsclient/resolve-dnsname).

For the TCP test, read `RemoteAddress`, `RemotePort`, `SourceAddress`, and `TcpTestSucceeded`. A failed ICMP result does not by itself prove TCP failed because ICMP can be blocked separately. See [Microsoft's Test-NetConnection](https://learn.microsoft.com/en-us/powershell/module/nettcpip/test-netconnection).

The commands above are examples for Windows machines; Linux containers require corresponding tools approved by the organization. Installing tools on a laptop does not change where the test actually takes place.

### 3.2. Read Symptoms by Scope

| Common symptom | First check direction |
| --- | --- |
| `UnknownHostException` | Endpoint name, private DNS, search domain, runtime resolver |
| `Connection refused` | Wrong port, service not listening, target no longer running, or a device actively rejecting |
| Connect timeout | Route, firewall, security group, network policy, private endpoint, and path from the specific source |
| Connection reset/EOF right after opening | TLS mode mismatch, proxy closing connection, endpoint rejecting, or server restart |
| Only IPv6 or only IPv4 fails | AAAA/A records, corresponding routing capability, and client address selection |
| Errors only after failover | New address, DNS records, topology cache, and network path to the new primary |

These are reasoning directions, not a one-to-one mapping of an error to a single cause. `Connection refused` can also be caused by a network device returning a rejection signal; `Connection reset` can occur at multiple layers. Cross-check logs on both ends and the timing before concluding.

Do not assume TLS is always on port `6380` or plain TCP is always on `6379`. The port depends on the deployment configuration. Obtain the hostname, port, and TLS requirement from the service configuration of the exact environment experiencing the error.

### 3.3. Server-Side or Platform Checks

When you have operational permissions, inspect the process, listening port, bind address, and startup logs. Cross-check network policies against the actual source address. For managed services, use the endpoint and connection details provided by the vendor; do not infer internal ports from public ports.

If Redis returns a message related to `protected mode`, the connection has already reached the Redis protocol. That is a rejection based on protection configuration, requiring you to check how the service is placed on the network, bind settings, and authentication mechanism. Redis describes protected mode in its [security documentation](https://redis.io/docs/latest/operate/oss_and_stack/management/security/). The fix must fit the deployment model; do not treat disabling protection or opening ports to all sources as a default troubleshooting step.

## 4. TLS: Separate the Encrypted Channel from Redis Login

TLS and AUTH perform two separate tasks. TLS establishes the channel and verifies identity via certificates; AUTH identifies the Redis user. A TLS session can be valid while AUTH fails. A correct password also cannot fix a CA or hostname error.

First, confirm that both sides speak TLS. A client sending TLS to a plain TCP port may encounter errors such as `wrong version number`, connection closure, or malformed data. A client sending plain RESP to a TLS port may also have its connection closed. The exact message string depends on the client, proxy, and version.

### 4.1. Test TLS with a Verifying Tool

If the environment has OpenSSL, you can test the handshake separately:

~~~powershell
openssl s_client -connect cache.staging.example.internal:6379 -servername cache.staging.example.internal -CAfile C:\redis-certs\ca-bundle.pem -verify_hostname cache.staging.example.internal -verify_return_error -brief
~~~

In the example, `-servername` sends SNI; `-verify_hostname` requires checking the target name; `-CAfile` provides the trusted CA. `-verify_return_error` causes verification errors to fail the command instead of merely printing and continuing. Read the verification result, not just the line saying it connected. `s_client` is an interactive tool and may need to be closed with Ctrl+C after viewing the handshake. See the [openssl-s_client documentation](https://docs.openssl.org/3.5/man1/openssl-s_client/).

A successful handshake in OpenSSL only proves that specific test with that CA, hostname, and TLS implementation. It does not prove the JVM uses the same CA set, the same TLS settings, or the same target address.

To test Redis over TLS and enter the password via prompt:

~~~powershell
redis-cli -h cache.staging.example.internal -p 6379 --tls --cacert C:\redis-certs\ca-bundle.pem --user checkout-cache --askpass PING
~~~

If the deployment requires client certificates, add the options according to the provisioned configuration:

~~~powershell
redis-cli -h cache.staging.example.internal -p 6379 --tls --cacert C:\redis-certs\ca-bundle.pem --cert C:\redis-certs\client.crt --key C:\redis-certs\client.key --user checkout-cache --askpass PING
~~~

`redis-cli` uses plain TCP by default; `--tls` enables TLS, `--cacert` specifies the CA, and `--cert` and `--key` serve the client certificate. `--askpass` prompts for a masked password input. Check the version and `--help` of the binary in use if options are missing. Do not assume every CLI version has the same hostname verification policy as the JVM. See [Redis CLI](https://redis.io/docs/latest/develop/tools/cli/).

### 4.2. Understand Certificate Components Correctly

| Component | Role during connection |
| --- | --- |
| Server certificate | Presented by Redis or the TLS proxy for the client to verify server identity |
| Trusted CA | Trust anchor used by the client to build and verify the certificate chain |
| Intermediate certificates | Connect the server certificate to the root CA; missing an appropriate chain can cause a runtime to fail |
| Certificate SAN | DNS/IP identities covered by the certificate to match against the target name |
| Client certificate and private key | Client-side identity when the endpoint requires mutual TLS |

A CA file is not a client private key. Placing a CA in a truststore helps the client decide which server to trust; it does not automatically provide a client identity for mTLS. Similarly, sending a client certificate does not replace the Redis username/password unless the deployed product has a specific mapping mechanism configured.

Redis Open Source supports TLS starting from Redis 6, and TLS capability must be included in the build. TLS configuration may require client certificates; in Redis native TLS configuration, this requirement is controlled by `tls-auth-clients`. The behavior of managed endpoints or proxies must be checked separately. See [Redis TLS](https://redis.io/docs/latest/operate/oss_and_stack/management/security/encryption/).

### 4.3. Classify Certificate Errors

| Error or symptom | What to verify | Root-cause fix direction |
| --- | --- | --- |
| `PKIX path building failed` / unable to build trust chain | Is the CA in the JVM's effective configuration, and is the server sending complete intermediates? | Provide the right CA/bundle or fix the chain on the server side |
| Hostname/SAN mismatch | What DNS name is the application using, and what names does the certificate cover? | Use the right endpoint or reissue a certificate with the right identity |
| Certificate expired | Expiration time of server, intermediate, and client certificates | Renew, deploy a valid chain, and test a new connection |
| Certificate not yet valid | System time and `notBefore` | Fix clock skew or certificate issuance/deployment schedule |
| `certificate_required` / `bad_certificate` | Does the endpoint require mTLS, and is the client sending the right cert/key/chain? | Provision the right client identity and server-side CA |
| No matching protocol/cipher | JDK, TLS provider, algorithm policies, and endpoint configuration | Align both sides on a supported protocol/algorithm suite |

This table is an investigation map. For example, `bad_certificate` requires reading additional TLS alerts and server-side logs; a single alert name alone does not identify which certificate is wrong.

Connecting by IP to bypass DNS can cause identity verification to fail because the certificate only has a DNS SAN. Using an IP directly just to test TCP does not mean the application should switch to that IP. When an endpoint uses SNI or multiple services share a proxy, changing the hostname can also change which certificate is returned.

Disabling certificate verification strips the test of its ability to verify identity. If the goal is to fix the CA, target name, or expiration, a "works when verification is skipped" result only narrows down the issue; it is not a complete configuration for deployment.

## 5. How Does the JVM Connect Differently from the CLI?

### 5.1. The OS CA Is Not Necessarily the Java Client's CA

The CLI may use OpenSSL with its own CA bundle, whereas Lettuce uses the JDK TLS provider or another provider depending on configuration. The JVM may also run in a different image than the diagnostic machine. Therefore, the browser trusting the certificate or `redis-cli` succeeding does not prove Java has sufficient trust material.

When reading Java errors, confirm which JDK, truststore/CA the process uses, and whether the file exists and is readable inside the container. If a relative path is configured, cross-check the process's working directory. Check secret volumes and read permissions in the actual runtime rather than on the build machine.

JSSE provides the trust manager, key manager, and debugging mechanisms. With the JDK TLS provider, you can temporarily enable `-Djavax.net.debug=ssl,handshake` on a diagnostic instance to inspect the handshake. Limit the duration enabled and where logs are stored; overly broad levels or those logging plaintext/packets can generate unnecessary data. See [Oracle's JSSE Reference Guide](https://docs.oracle.com/en/java/javase/21/security/java-secure-socket-extension-jsse-reference-guide.html).

### 5.2. Lettuce Example with Custom CA and Credentials

The following example focuses on clarifying the endpoint, TLS, CA, and username. It is intended for a standalone Redis endpoint; do not use it verbatim to replace Cluster or Sentinel configurations.

~~~java
import io.lettuce.core.ClientOptions;
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisURI;
import io.lettuce.core.SocketOptions;
import io.lettuce.core.SslOptions;
import io.lettuce.core.api.StatefulRedisConnection;

import java.io.File;
import java.time.Duration;
import java.util.Objects;

public final class RedisConnectionProbe {
    private static String required(String name) {
        return Objects.requireNonNull(
                System.getenv(name), "Missing setting: " + name);
    }

    public static void main(String[] args) {
        String host = required("REDIS_HOST");
        int port = Integer.parseInt(required("REDIS_PORT"));
        String username = required("REDIS_USERNAME");
        String password = required("REDIS_PASSWORD");
        File caBundle = new File(required("REDIS_CA_PEM"));

        RedisURI uri = RedisURI.Builder.redis(host, port)
                .withSsl(true)
                .withAuthentication(username, password.toCharArray())
                .withTimeout(Duration.ofSeconds(2))
                .build();

        SslOptions tls = SslOptions.builder()
                .jdkSslProvider()
                .trustManager(caBundle)
                .handshakeTimeout(Duration.ofSeconds(3))
                .build();

        ClientOptions options = ClientOptions.builder()
                .socketOptions(SocketOptions.builder()
                        .connectTimeout(Duration.ofSeconds(2))
                        .build())
                .sslOptions(tls)
                .build();

        RedisClient client = RedisClient.create(uri);
        client.setOptions(options);
        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            String response = connection.sync().ping();
            System.out.println("Redis PING response: " + response);
        } finally {
            client.shutdown();
        }
    }
}
~~~

`withSsl(true)` enables TLS; `withAuthentication` attaches the username/password to the new connection configuration. Using the builder avoids URI concatenation bugs when the password contains special characters. Exact API details must match the dependency in use; see [RedisURI.Builder](https://javadoc.io/static/io.lettuce/lettuce-core/7.6.0.RELEASE/io/lettuce/core/RedisURI.Builder.html).

`trustManager(File)` in the example reads the trusted X.509 PEM certificate bundle. `handshakeTimeout` limits the TLS step. If mTLS is required, client key material must also be configured, for example via `keyManager` or an appropriate keystore; adding only the CA is not enough. See [SslOptions.Builder](https://javadoc.io/static/io.lettuce/lettuce-core/7.6.0.RELEASE/io/lettuce/core/SslOptions.Builder.html).

The program creates and closes the client according to the lifecycle of a short probe. In a long-running service, manage the client according to the application lifecycle, use a platform-supported secret provider, and avoid creating a new client per request. Do not print `uri`, `password`, or the entire environment on error. The timeout values here illustrate separate layers and must be tuned to the actual budget.

`PING` is also subject to ACLs. If the application user is not permitted to run PING, the program may report `NOPERM` even though login succeeded. In that case, test using a read command that the account is actually granted on a designated probe key, or use an appropriate diagnostic account. Do not broaden permissions just to make an arbitrary health check pass.

## 6. AUTH and ACL: Logging In Does Not Mean Permission to Do Everything

### 6.1. Two Forms of AUTH and the Default Account

Redis supports the syntax `AUTH [username] password`. When username is omitted, authentication applies to the `default` user. ACLs with username/password have existed since Redis 6. This is why an application that only sends a password can fail after switching to a dedicated ACL account even when the operator copied that account's password accurately. See [AUTH](https://redis.io/docs/latest/commands/auth/).

Configure the library to authenticate when creating connections, rather than sending ad-hoc AUTH commands in a business request. Pools and reconnects can create multiple connections; authenticating on one connection does not authenticate other connections.

### 6.2. Read the Error Group Correctly

| Response | Meaning to choose the next step |
| --- | --- |
| `NOAUTH Authentication required` | The connection is not authenticated as required by the endpoint; check whether the client sends credentials on this connection |
| `WRONGPASS ...` | AUTH/HELLO rejected the identity; check username, password, user status, and correct environment |
| `NOPERM ...` | The user lacks permission for the command, key, or channel being used; cross-check the ACL against the specific operation |
| AUTH error saying default has no password configured | Client and endpoint configurations mismatch; verify you are hitting the right environment and the right authentication model |

`NOAUTH` and `NOPERM` belong to different stages; see [Redis connection and security errors](https://redis.io/docs/latest/develop/reference/errors/all/redis/). `WRONGPASS` intentionally does not distinguish in its message between a wrong password, a non-existent user, and a disabled user; see [WRONGPASS](https://redis.io/docs/latest/develop/reference/errors/common/wrongpass/).

When receiving WRONGPASS, check in order:

1. Do the host/port match the environment containing that account?
2. Is the username actually passed, or left blank causing the client to use default?
3. Is the secret version on the instance the one currently accepted?
4. Was the value truncated or altered by shell escaping, URI encoding, or deployment templates?
5. Was a newline accidentally added when creating the secret from a file or reading the wrong format?
6. Is the user enabled and configured with an appropriate authentication method?

Do not automatically `trim()` passwords as a general fix. Spaces can be a valid part of a secret; fixing the provisioning pipeline or faulty reading logic preserves a consistent contract.

### 6.3. Investigate Missing Permissions with Real Operations

Suppose a caching application uses the key `checkout:order:123`. An account may be allowed to GET but not SET, or have permissions for a different prefix. A successful PING says nothing about these two permissions.

Record the command name, denied resource type, and key prefix with sensitive data masked. An operator with appropriate permissions can use `ACL LOG 10` to inspect recent denials. This command distinguishes reasons such as auth, command, key, and channel; `RESET` clears history and is therefore not a parameter for a diagnostic read. See [ACL LOG](https://redis.io/docs/latest/commands/acl-log/).

ACLs comprise multiple permission dimensions: user state, credentials, commands, and resource patterns. Enabling/disabling a user or changing rules must also account for existing connections; for example, `off` prevents new logins but does not automatically drop all already-authenticated connections. See [Redis ACL](https://redis.io/docs/latest/operate/oss_and_stack/management/security/acl/).

Changes should grant only the commands and key scopes that the business logic needs. If the client needs additional initialization commands, verify the exact rejected command and client version before adjusting. Granting all permissions may make the symptom disappear without explaining which permissions are actually needed.

## 7. Why Can the Seed Connect While the Application Still Fails?

### Sentinel: At Least Two Conversations Take Place

An application using Sentinel needs to ask Sentinel who the current primary is, then connect to the Redis primary. Sentinel's username/password may differ from the data Redis nodes; TLS and CA requirements must also be cross-checked separately for each connection path.

For example: Sentinel login succeeds and returns `10.20.3.18:6379`, but the application container only has a route to a public endpoint. The subsequent failure is the path to the data Redis node, not Sentinel's password. You must know which endpoint the exception is referring to.

After failover, verify the new primary endpoint from the client's perspective. Do not merely check whether the old primary still responds to TCP. If using a client configured for standalone instead of Sentinel, having a Sentinel list in environment variables does not automatically provide topology discovery capability.

### Cluster: Nodes Serving Slots Must Be Reachable

A seed may allow loading the topology, while the advertised nodes have hostnames/IPs/ports that the application cannot reach. Operations on one key succeeding while another key fails is a clue to check the path to each shard.

`MOVED` informs that the slot belongs to another node; a Cluster client must handle routing appropriately. If the application uses a standalone client against a Cluster node, redirection protocol errors may be misunderstood as "unable to connect to Redis". See [Redis Cluster errors](https://redis.io/docs/latest/develop/reference/errors/common/).

With TLS, the names of discovered nodes must also match the certificate. Adding only the seed to the SAN is insufficient if the client subsequently connects using a different name. When the network model uses NAT, proxies, or private endpoints, you must use a platform-supported configuration rather than arbitrarily altering advertised addresses to fix a single client.

Lettuce may open connections to each node on demand; therefore, some errors only surface when the first request is routed to that shard. The [Lettuce production usage documentation](https://redis.io/docs/latest/develop/clients/lettuce/produsage/) describes per-node connection opening and timeout considerations. Verification tests must cover the paths used by the workload, including replicas if the application reads from replicas.

## 8. Timeouts, Retries, and Pools Can Mask the Root Cause

Do not lump every timeout together as "Redis is slow". At a minimum, separate the following waits:

| Wait segment | Diagnostic question |
| --- | --- |
| Waiting to borrow a connection from pool | Is the pool exhausted by load, are connections not returned, or is creating new connections failing? |
| DNS/connect | Unable to open socket or trying multiple addresses? |
| TLS handshake | Has the server not completed the handshake or is the client waiting past the limit? |
| Init/AUTH/topology | Is the connection being rejected at a preparation command? |
| Waiting for command response | Was the command sent, is the client event loop blocked, and did the server receive it? |

For example, a pool reporting inability to acquire a resource may be the consequence of a wave of failed new connection attempts due to certificate errors. Simply increasing the connection count will generate more failed handshakes. Inspect the connection creation cause and active connection count before tuning the pool.

Budget according to the request deadline. Multi-layer timeouts and consecutive retries can add up far beyond what the user can wait for. Retrying repeatedly with a wrong password or expired certificate creates no chance of success; it increases load and log volume.

Once a write command has been sent, a timeout does not prove the command did not run. For instance, resending `INCR` can increment again if the previous response was lost. Connection diagnostics should prioritize read operations or clearly designed probe operations. When business commands genuinely need retries, use an appropriate idempotency contract and separate that from connection fixes.

When rotating credentials, verify both old and new connections. Depending on the credentials provider mechanism and library, resources must be refreshed or replaced according to the supported lifecycle. Do not treat a PONG on a connection alive from before rotation as proof that the new secret works.

## 9. A Repeatable Troubleshooting Workflow

The following workflow ensures each step adds a piece of evidence, rather than changing multiple settings at once.

1. **Lock down the scope.** Does it affect all instances or one instance, continuously or after idle, starting after which deploy, rotation, or failover? Record the timestamp and endpoint in the error.
2. **Collect the effective configuration.** Cross-check topology, host, port, TLS, username, secret version, and CA version in the failing runtime.
3. **Read the root error.** Pick the first failing layer based on the exception cause and server response if any.
4. **Check DNS then TCP.** Perform this from the same network path as the application; record the attempted target addresses.
5. **Check TLS if required.** Verify chain, hostname, and expiration; check client certificates if using mTLS.
6. **Check AUTH.** Use the right username and current secret on a new connection without putting passwords in logs or shared URIs.
7. **Check permissions for real operations.** Read `NOPERM` errors and corresponding ACL evidence rather than relying solely on PING.
8. **Check downstream paths.** With Sentinel/Cluster, verify discovered nodes, redirects, CAs, and identities on the required nodes.
9. **Fix one evidence-backed cause.** For example, replace a missing CA bundle in the image, fix a missing username, or open the designed network flow.
10. **Verify with a new connection.** Test the required operation and observe for a period sufficient to cover reconnects or the previously failing path.

Completion criteria are not merely the absence of exceptions in a single attempt. There must be an explanation linking symptom to cause, a specific change, and a verification check. If failover or a shard has not yet been tested, record the unverified scope.

A short result record might look like this:

~~~text
Symptom: new instance fails with PKIX, old instance is normal.
Evidence: DNS/TCP succeeded; OpenSSL with internal CA succeeded;
          JVM in the new image cannot access the configured CA file.
Cause: CA mount path changed while REDIS_CA_PEM still points to the old path.
Change: updated the mount path and deployment configuration.
Verification: new instance opens TLS + AUTH + GET on the probe key successfully;
              creating another new connection still succeeds.
Scope: staging standalone endpoint; not yet generalized to production.
~~~

## 10. Three Practical Scenarios

### Scenario A: CLI Works, Java Reports PKIX

The operations team runs `redis-cli --tls --cacert ...` and receives PONG, while the Java application still fails to connect. This is not contradictory: the CLI was given the CA directly, whereas the Java image is using different trust material.

Useful steps are comparing the CA bundle read by the CLI with the file in the Java container, checking effective `SslOptions` or truststore configuration, checking read permissions, and inspecting the exception cause. If Java uses a TLS provider other than the JDK, check that provider's trust mechanism. After supplying the right CA, create a new connection to verify. Do not change the password without an AUTH failure response.

### Scenario B: After Secret Rotation, Some New Requests Report WRONGPASS

The pool still holds a group of old connections, while new connections use secrets loaded from old environment variables. Requests assigned to old resources may succeed, making the incident appear random.

Correlate the rotation timestamp, connection age, and secret version per instance. Test a new connection with the currently provisioned secret. Fix how credentials are loaded/refreshed according to the client lifecycle, then verify all instances use the right version. If a rollout is needed, watch new connection creation errors during the rollout; looking only at overall success rate can miss the subset of un-updated instances.

### Scenario C: PING Succeeds, GET on Some Keys Times Out After Switching to Cluster

The application reaches the seed via a valid hostname, but the topology contains an internal address of a shard that the application subnet cannot reach. Keys routed to that shard fail.

Extract the actual endpoint from the exception and topology via authorized tools, then test DNS/TCP/TLS from the application runtime to that node. Cross-check the client type and endpoint required by the platform. Fix the network path or appropriate Cluster connection configuration; increasing the GET timeout will not make an unroutable address reachable.

## 11. Practice and Self-Check Questions

In an isolated test environment, prepare a Redis endpoint with controllable configuration and an application account with limited permissions. You do not need to reproduce every error by breaking shared configurations.

| Practice exercise | Evidence to record |
| --- | --- |
| Use a wrong hostname | Error appears at DNS; no AUTH evidence yet |
| Use a non-listening port | TCP result and client exception |
| Use an untrusted CA against a TLS endpoint | TCP may succeed, TLS fails before AUTH |
| Use the right username with a wrong secret | Authentication response and secret version being tested |
| Use a read-only account and try writing a fixture key | ACL response; distinguish from password errors |
| Rotate secret following a test procedure | Old connection and new connection results observed separately |

For each exercise, write a conclusion bounded by evidence: "this TLS connection was rejected because a trust chain could not be built using the configured CA" is more accurate than "Redis is broken". Fixture keys, certificates, and practice accounts should have isolated scopes with a predefined cleanup method.

Answer the following questions yourself:

1. Why does a successful TCP open not prove Redis is usable?
2. How do NOAUTH, WRONGPASS, and NOPERM lead to three different investigation steps?
3. When the CLI succeeds while the JVM fails, which trust components do you need to compare?
4. Why can changing a hostname to an IP cause TLS to fail even though the port is still open?
5. How do you prove a new secret works without relying on old connections?
6. A working Cluster seed alongside a failing subset of keys suggests checking which additional endpoints?
7. What does a timeout after a write command allow you to conclude about whether the command executed?

The crux of diagnostics is maintaining the link between evidence and the layer under inspection. The right endpoint, right network path, right TLS identity, right account, and right permissions must all align on the connection the application actually uses.