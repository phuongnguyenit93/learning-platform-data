# Verifying ACLs, TLS, and Application Permissions

A Redis connection replying `PING` does not prove the application has the right permissions, uses TLS properly, or is prevented from accessing out-of-scope data. An overly permissive account can turn every functional test green while the deployment configuration violates least-privilege goals.

The test suite must prove two things simultaneously: valid application operations succeed, and out-of-contract operations are rejected. Separate TLS, authentication, and ACLs so failures localize to the right layer, and avoid accidentally using an administrative account for operations under test.

This lesson uses Redis 7.2 as the ACL/TLS semantics baseline. Application config examples use Spring Boot 3.2 and Lettuce; property names or TLS integration options must be cross-checked if using another library generation.

## 1. Three Protection Layers Answer Three Different Questions

| Layer | Question | Example Evidence |
|---|---|---|
| TLS | Is the transport protected and the peer verified? | Server certificate with wrong hostname causes connection failure |
| Authentication | Which identity is the client using? | Wrong username/password fails to establish a valid application session |
| ACL | Which commands and data can that identity access? | `GET` on allowed key succeeds; `GET` on forbidden key is rejected |

Successful TLS does not automatically mean Redis authenticated the right ACL user. An account with valid credentials also does not automatically have permission for every command.

With mutual TLS, the server also requests and verifies the client certificate. That does not implicitly map the certificate subject to a Redis ACL username; usernames/passwords and Redis policies must still be configured as designed.

Tests should check both the outcome and the right root cause. A TLS failure before sending a command is not a successful ACL rejection.

## 2. Define Identities and Contracts for Each Component

Suppose there are three task groups:

| Test Identity | Responsibility | Desired Scope |
|---|---|---|
| `app-reader` | Reads product cache | Read-only within one namespace; no writes or admin commands |
| `app-writer` | Updates product cache | Specific read/write commands within the namespace |
| `app-publisher` | Emits notifications | Publish to selected channels |

The fixture admin account is a separate identity used solely to set up the environment and verify required state. It must never silently stand in for the accounts above when a command gets rejected.

The contract must include commands the client executes upon connecting, not just business commands. Depending on the client and configuration, this may include `HELLO`, `PING`, setting connection names, client info, or `SELECT`. Observe and grant only what the deployment path actually needs, rather than granting `+@all` to silence startup errors.

If the application uses Sentinel, credentials for Sentinel and credentials for data nodes may belong to two separate scopes. A test that authenticates to Sentinel alone does not prove authentication works against a newly promoted primary after failover.

## 3. Test Environments Must Use Real TLS and ACLs

A mock throwing a `NOPERM` exception tests how the application reacts, but it does not prove real ACLs reject the command. Likewise, a mocked successful connection does not verify certificate chains or hostnames.

The test environment needs:

- A Redis build supporting TLS with TLS properly enabled.
- A test server certificate, private key, and CA with a well-defined trust relationship.
- Client certificates if mutual TLS is required.
- Real ACL users and policies matching the test case.
- A Java client configured with the exact TLS mechanism, credentials, and connection factory under test.
- A separate admin path for fixture setup and readback in the test environment.

Example test server config requiring mutual TLS:

```conf
port 0
tls-port 6379
tls-cert-file /tls/server.crt
tls-key-file /tls/server.key
tls-ca-cert-file /tls/ca.crt
tls-auth-clients yes
aclfile /conf/users.acl
```

Paths are examples within the fixture environment. `port 0` disables the plaintext port; TLS listens on the specified port. The server certificate must include a Subject Alternative Name matching the hostname the client actually uses.

If the design verifies only the server via TLS without requiring client certificates, `tls-auth-clients` must reflect that choice. Never run tests in one mode and claim mutual TLS was verified.

## 4. Create Scoped Test Policies

An example fixture key:

```text
app:{acl-fixture}:catalog:815
```

Control forbidden key:

```text
private:{acl-fixture}:catalog:815
```

They share the same hash tag, which helps later when testing multi-key commands on Cluster without `CROSSSLOT` masking the ACL question.

Example ACL commands on a dedicated owned test server:

```redis
ACL SETUSER app-reader reset on >TEST_ONLY_READER_PASSWORD ~app:{acl-fixture}:catalog:* -@all +ping +get +mget +exists +pttl
ACL SETUSER app-writer reset on >TEST_ONLY_WRITER_PASSWORD ~app:{acl-fixture}:catalog:* -@all +ping +get +set +del +pttl
ACL SETUSER app-publisher reset on >TEST_ONLY_PUBLISHER_PASSWORD &app:events:* -@all +ping +publish
```

Uppercase passwords are strictly fixture placeholders, not deployment credentials. These examples show Redis command syntax; if passed through a shell or another tool, characters like `>`, `~`, `*`, and `&` must be passed literally as data rather than interpreted by the shell.

`reset` prevents a test case from accidentally retaining permissions from a prior user configuration. `ACL SETUSER` modifies an existing policy incrementally per rule; adding a rule does not automatically strip earlier grants.

The rules above reflect minimal business commands for the example. If the real client requires additional handshake commands or specific subcommands, add only those exact grants and test them. Never grant whole command categories blindly just to bypass an unexplained error.

## 5. Do Not Let the Default User Falsify Auth Tests

If the `default` user still allows passwordless access, a connection sending no credentials may still execute some commands. A "connects without password" test in that state does not check what the author thinks it checks.

Fixtures must explicitly define the `default` user's state and the admin path before testing anonymous access. When the goal is rejecting unauthenticated access, verify it on a fresh connection with no application credentials.

Never modify the `default` user casually on a shared server. These modifications belong inside dedicated test environments with clear admin paths and cleanup.

Tests should distinguish:

```text
No credentials sent
Nonexistent username
Wrong password for valid username
User disabled by policy
Valid credentials but forbidden command
```

Do not require every case to return the exact same verbatim error string. Verify that out-of-contract access is blocked and that the application separates authentication errors from authorization errors.

## 6. Positive and Negative TLS Matrix

| Case | Expectation |
|---|---|
| Valid CA, valid hostname, valid credentials | Authorized operations succeed |
| Untrusted CA | Cannot establish a trusted connection to run commands |
| Server certificate wrong hostname | Rejected when hostname verification is properly enabled |
| Expired or not-yet-valid server certificate | Fails per certificate validation |
| Missing client certificate when server requires it | Cannot execute commands over a valid session |
| Client certificate issued by CA untrusted by server | Rejected per server-side verification |
| Plaintext client talking to TLS port | Cannot conduct valid plaintext Redis protocol |
| Connecting to disabled plaintext port | No plaintext endpoint reachable |

TLS handshakes can occur lazily; errors may surface during `connect` or on the first command depending on the client API. Assertions should cover both setup and a time-bounded probe operation.

Never fix a failing wrong-hostname test by disabling peer verification. A negative test with a mismatched hostname is essential proof that the client actually verifies endpoint identity rather than encrypting traffic to any arbitrary server.

Fixture certificates need controlled names, lifetimes, and CAs. Never let an entire suite fail unexpectedly because a sample certificate expired without clear diagnostics.

## 7. Java Configuration Must Exercise the Real Deployment Path

A Spring Boot configuration sample using a PEM SSL bundle:

```yaml
spring:
  ssl:
    bundle:
      pem:
        redis-client:
          truststore:
            certificate: file:/tls/ca.crt
          keystore:
            certificate: file:/tls/client.crt
            private-key: file:/tls/client.key
  data:
    redis:
      client-type: lettuce
      host: redis.test.local
      port: 6379
      username: app-reader
      password: ${REDIS_APP_TEST_PASSWORD}
      connect-timeout: 2s
      timeout: 1s
      ssl:
        enabled: true
        bundle: redis-client
```

This example assumes the hostname resolves from where Java runs and the server certificate carries a matching SAN. Fixture private keys and passwords must be injected via suitable test mechanisms and never printed to logs.

If the client runs on the host while Redis runs in a container, announced hostnames/ports and network mappings must align. A random port mapped by Testcontainers does not automatically make certificate names match the address the client dials.

Test cases should start the application context with the real factory/template under test, then call the real service or adapter. A manually constructed connection with working settings does not prove application beans use the same trust store and credentials.

## 8. Test Command Permissions and Key Permissions Separately

For `app-reader`, useful cases include:

| Operation | Expectation |
|---|---|
| `GET` existing `app:{acl-fixture}:catalog:815` | Succeeds with exact value |
| `GET` missing key in allowed namespace | Normal cache miss |
| `GET` `private:{acl-fixture}:catalog:815` | Rejected |
| `GET` nonexistent forbidden key | Still rejected; never treated as a cache miss |
| `SET` on a readable key | Rejected because user lacks `SET` permission |
| `FLUSHALL`, `CONFIG`, or ACL edits | No administrative privileges outside contract |

For `app-writer`, verify `SET`/`GET`/`DEL` within the allowed namespace and confirm similar operations outside that namespace fail.

Do not test only ungranted admin commands like `FLUSHALL`. Reading a forbidden key with `GET` proves key-pattern restrictions apply even when `GET` itself is allowed.

Nor test only forbidden keys. Attempting `SET` on a readable key proves command restrictions apply, not just key-name restrictions.

After a rejected write, use the fixture admin observer to verify data remained unchanged per test contract. Never grant extra read permissions to the test identity just to let it verify a forbidden key itself, which defeats the least-privilege goal.

## 9. Multi-Key Commands Must Validate Every Key

A request:

```redis
MGET app:{acl-fixture}:catalog:815 private:{acl-fixture}:catalog:815
```

contains both an allowed key and a forbidden key. When policy does not authorize every key required by the command, no partial success should leak unauthorized data.

For multi-key write commands, tests must also confirm zero unauthorized mutations occurred after the ACL rejection. Fixture keys and configurations should avoid letting another error—such as `CROSSSLOT` or `WRONGTYPE`—become the actual reason a test turns red.

This does not mean a pipeline acts as an atomic multi-key command. A pipeline holding one permitted command and one forbidden command can produce per-command outcomes: the permitted command runs while the forbidden one errors. Wrapper tests must inspect each reply rather than assuming an ACL error on one item rolls back the entire batch.

## 10. Key Patterns Do Not Filter Every Observable Piece of Data

A `~app:*` pattern restricts key access for matching commands and rules. It is not a universal result filter across every server-inspection command.

If granting commands like `SCAN`, `KEYS`, `MONITOR`, or broad admin commands, assess whether they can expose key names or activity outside intent. Never treat `SCAN MATCH app:*` in application code as a server-enforced security boundary; callers can pass different patterns if the account allows the command.

Numeric databases also do not create isolated per-database user accounts. Access control must rely on supported Redis mechanisms and application key design, not an assumption that database 1 is an independent security zone.

Key-level ACLs also do not enforce per-JSON-field or per-Hash-field authorization for arbitrary business rules. If multiple end users share one Redis account, controlling who sees which field still belongs to application design or an appropriate data model.

## 11. Pub/Sub Channels Have a Separate Permission Scope

Key patterns and channel patterns are two separate scopes. A user allowed to read `app:*` keys does not automatically have permission to publish or subscribe to matching channels.

For the fixture publisher:

```redis
PUBLISH app:events:orders test-message
```

must succeed under its granted permissions, whereas:

```redis
PUBLISH private:events:orders test-message
```

must be rejected.

If subscribers exist, define dedicated subscriber users and policies, then verify `SUBSCRIBE`/`UNSUBSCRIBE` alongside any commands the client genuinely requires. Pattern subscriptions follow specific permission-matching rules and must be tested explicitly; never assume a direct channel rule allows every `PSUBSCRIBE` variant the application may send.

Receiving zero delivered subscribers is not an ACL failure on `PUBLISH`. It is the normal business outcome when no listener is connected at that instant. Distinguish error replies from valid integer return values.

## 12. Lua and Transactions Do Not Bypass ACLs

Permission to invoke `EVAL` or `EXEC` does not mean every subcommand or key is allowed.

Cases to test include:

- Script reading only contract-permitted keys.
- Script attempting to read a forbidden key declared in `KEYS`.
- Script invoking a command the user lacks permission for.
- Transaction queuing a forbidden command.
- Transaction or pipeline mixing permitted and forbidden operations.

Use small scripts with known execution order. To test "rejected before writing", place the checked command first or use a single-write script. If a script writes first and then hits a permission error, Redis has no general rollback to undo earlier writes.

Assertions must verify final state through an appropriate observer rather than merely checking for exceptions. Queue-time, `EXEC`-time, and script-runtime error details must also be distinguished per server and client under test.

Never grant entire scripting/transaction categories to the application just to make a single test pass. Know which operations are genuinely needed and what broader capabilities those grants unlock.

## 13. Check Auxiliary Commands Required by Frameworks

A service appearing to call only `save(entity)` can trigger multiple Redis operations:

| Feature | Operations That May Be Generated |
|---|---|
| Repository | Hashes, index Sets, metadata, expirations, and notifications |
| Spring Cache | Entry reads/writes, TTLs, key deletes, and writer-driven clears |
| Streams | Group reads, pending inspection, claiming, ACKs, and DLQs |
| Cluster | Topology discovery and client redirects |
| Health check | Probes such as `PING` or configured check operations |

The test suite must walk through those exact paths to uncover missing permissions. Direct `GET`/`SET` tests do not prove Repository index updates or pending-entry recovery are authorized.

If an adapter attempts to modify notification settings via `CONFIG` while a managed service forbids it, switch to service-appropriate configuration and test the real listener. Broadening admin permissions is not the default fix for a narrow application requirement.

Conversely, if a feature is forbidden in deployment, tests should make that boundary explicit rather than giving every user admin-like rights.

## 14. Credential Rotation and Open Connections

Changing a password does not automatically disconnect already-authenticated connections. A pool may keep using existing sessions while new connections authenticate with the new secret.

Test two distinct paths:

```text
connections opened before the change
new connections created after the change
```

Useful cases:

1. Old password cannot authenticate on new connections once revoked per policy.
2. New password works on new connections.
3. The application can roll connection resources over to the new secret per deployment workflow.
4. When immediate session revocation is required, the chosen admin mechanism actually terminates old sessions.
5. No reconnect storms or unbounded retention of stale threads/clients occur.

Modifying a user's command permissions should also be tested on already-authenticated connections: never assume an existing session retains all old permissions forever.

Similarly, certificate rotation tests must verify new connections complete handshakes using the updated trust material and certificates. An open TLS session does not automatically re-run a full handshake merely because certificate files changed on disk.

## 15. Sentinel, Replicas, and Cluster Must Maintain Consistent Policies

Never assume ACLs and certificates propagate automatically to every node simply because Redis data replicates. Permission policies and secrets must be managed across all relevant endpoints by your configuration system.

On failover:

- Does the application user exist with matching policy on the new primary?
- Are credentials valid on the new node?
- Is the new node's certificate trusted by the client with a matching hostname?
- Is the client using the right credentials for Sentinel versus data nodes?
- Are client topology-discovery permissions sufficient per configuration?

In Cluster, test keys routing to multiple primaries rather than a single seed node. One node with broader permissions than others creates security gaps or makes tests pass or fail mysteriously depending on slot assignment.

Also test replicas if the application reads from them. Read permissions, TLS, and credentials along that path must follow the same contract, keeping replication lag separate from authorization failures.

## 16. Record Evidence Without Leaking Secrets

Each test case should capture:

| Evidence | Appropriate Content |
|---|---|
| Identity | Test username; never log passwords |
| Connection path | Topology type, required endpoints, TLS enabled status |
| Certificate fixture | Fixture name, CA, and known validity window; never log private keys |
| Operation | Command, namespace, and permission type tested |
| Outcome | Success, TLS error, auth error, ACL error, or other error |
| Readback | Before/after state for potentially mutating operations |
| Versions | Redis, client, and relevant Spring configuration line |

`ACL LOG` can aid troubleshooting rejections in test environments. It is a supplementary signal, not a replacement for client assertions and readbacks. Its contents may include usernames, keys, or channels, so handle it according to data sensitivity.

Never print full URIs containing credentials. Never pass passwords on command lines or inside custom exception messages when safer secret-injection mechanisms exist. A security test must never introduce secret leaks into CI logs.

## 17. Avoid Negative Tests Passing for the Wrong Reason

A test claiming "`app-reader` cannot read the private key" can turn green because of:

```text
wrong certificate
wrong password
nonexistent endpoint
malformed key structure
genuine ACL rejection
```

Only the last case proves the key rule the test targets.

A good sequence first verifies a permitted operation using the same identity and connection path, then runs the forbidden operation and inspects the error classification. Deliberately wrong TLS or password cases belong in separate tests with their own goals.

Similarly, a forbidden `SET` test might fail because the value fails serialization before ever reaching Redis. Use valid payloads and the already-verified serialization path so ACL rejection is genuinely the cause.

Never catch generic `Exception` and treat it as satisfying a rejection requirement. Infrastructure or code bugs will also make such tests pass falsely.

## 18. Pre-Deployment Verification Matrix

A test set can include:

1. Valid TLS, valid hostname, and authorized application operations.
2. Wrong CA, wrong hostname, expired certificate, and missing client certificate per selected mode.
3. Anonymous access, wrong username, wrong password, and disabled user.
4. `GET` on permitted key, `GET` on forbidden key, and `GET` on nonexistent forbidden key.
5. Forbidden write command on a readable key.
6. Administrative commands outside the application contract rejected.
7. Multi-key command containing one out-of-scope key.
8. Permitted and forbidden Pub/Sub publish/subscribe channels.
9. Lua, transactions, and pipelines checked per command and for post-error state.
10. Repository, Cache, Streams, or real framework features possessing exact required permissions.
11. Credential/certificate rotation across both old and new connections.
12. Failover or Cluster routing reaching nodes with consistent policies and valid TLS.
13. Logs and reports free of leaked secrets.

ACL/TLS testing is valuable when it proves both valid service availability and rejection boundaries. By isolating error layers, testing with real application identities, and reconciling post-operation state, teams know exactly what their permission configuration protects rather than merely knowing Redis accepts connections.