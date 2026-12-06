# Testing ACLs, TLS, and Misconfigurations

Kafka security must be tested layer by layer rather than simply confirming a client can connect to a broker. A successful connection proves only part of the transport path; it does not prove identities are authenticated properly, permissions are scoped properly, or misconfigurations will be caught safely.

In this lesson, **TLS** protects transport and verifies peers; **SASL** authenticates client identities; **ACLs** decide which operations a principal may perform on topics, consumer groups, transactional IDs, or the cluster. With KRaft, the authorizer must be configured on brokers/controllers according to the deployment topology. Tests must include both allowed and denied cases.

## 1. Testing Objectives and Scope

A solid security test suite should prove the following properties:

1. Valid clients connect to the right listener and verify certificates and hostnames properly.
2. Clients untrusting the CA, presenting expired certificates, or failing hostname checks are rejected.
3. Clients with valid credentials authenticate; missing or wrong credentials are rejected.
4. Valid principals perform only the ACL operations granted to them.
5. Principals lacking ACLs cannot read/write out-of-scope resources.
6. Consumer group, transactional ID, and cluster-level permissions are not overlooked.
7. Listener, SASL, TLS, authorizer, or ACL misconfigurations fail diagnostically without leaking secrets.
8. After fixing a misconfiguration, services recover without over-permissive grants.

Never rely on a single test to conclude all security is correct. Test each layer and record the principal, listener, resource, operation, expected outcome, and evidence.

## 2. Distinguishing TLS, SASL, and ACLs

| Layer | Question Answered | Example Failures |
|---|---|---|
| Network/listener | Does the client reach the right endpoint and protocol? | Wrong DNS, firewall, port, or advertised listener |
| TLS | Do both sides establish an encrypted channel and trust each other's certificates? | Untrusted CA, expired certificate, SAN mismatch |
| SASL | Which principal is the client? | Wrong username/password, mismatched mechanism |
| ACL authorization | What is that principal allowed to do on which resource? | `TopicAuthorizationException`, `GroupAuthorizationException` |
| Application contract | Does the app handle errors properly? | Infinite retries, secrets logged, unsafe fallbacks |

**TLS alone does not grant Kafka permissions.** A client can complete TLS yet still be rejected by ACLs. **SASL authentication does not replace ACLs.** Successful authentication only establishes a principal; the authorizer still decides permissions. **ACLs cannot fix TLS/SASL errors.** If the handshake or authentication fails, requests never reach normal authorization.

Kafka can use SSL alone, `SASL_PLAINTEXT`, `SASL_SSL`, or separate listeners for clients, inter-broker traffic, and controllers. Production environments typically prefer TLS; when SASL is used, `SASL_SSL` is usually chosen so credentials never travel in plaintext.

## 3. KRaft and StandardAuthorizer Testing Model

In KRaft, Kafka can use `StandardAuthorizer`:

~~~properties
authorizer.class.name=org.apache.kafka.metadata.authorizer.StandardAuthorizer
allow.everyone.if.no.acl.found=false
super.users=User:cluster-admin
~~~

`allow.everyone.if.no.acl.found=false` enforces a deny-by-default policy when a resource has no matching ACL. Verify the effective value against your Kafka version and actual configuration. `super.users` is a privileged setting never meant for application accounts; principals listed here bypass normal ACLs.

Points to check per topology:

- Both brokers and controllers have compatible authorizer configurations for the running Kafka version.
- Controller and inter-broker listeners have the security protocols, principals, and permissions required for nodes to communicate.
- Client listeners do not accidentally inherit internal configs or open broader permissions.
- Principals derived from SASL or TLS map cleanly to expected ACL principals.
- ACL updates propagate and become visible consistently across nodes.

Never copy a KRaft configuration verbatim from a different topology and apply it blindly. Listeners, controller quorum, `process.roles`, `controller.listener.names`, and `inter.broker.listener.name` depend on your specific deployment.

## 4. Testing TLS

### 4.1. What to Verify

TLS testing is more than checking an open port. At minimum verify:

- The broker presents a certificate chain trusted by the client.
- Certificates are unexpired and carry appropriate Extended Key Usage for their role.
- Subject Alternative Names (SANs) include the hostname the client uses.
- Clients enable hostname verification.
- TLS versions and cipher suites comply with accepted policy.
- If using mutual TLS (mTLS), the broker requests and validates client certificates.
- Certificate rotation causes no unexpected disruption or unintended CA trust.

Hostname verification is especially critical when clients connect to addresses returned in `advertised.listeners`. A client may bootstrap to the first broker and then receive metadata pointing to another hostname; if the certificate lacks a SAN for that hostname, subsequent requests fail.

### 4.2. Broker Listener Using SSL

Example standalone SSL client listener:

~~~properties
listeners=CLIENT://:9093,CONTROLLER://:9094
advertised.listeners=CLIENT://kafka-1.example.net:9093
listener.security.protocol.map=CLIENT:SSL,CONTROLLER:SSL
controller.listener.names=CONTROLLER

listener.name.client.ssl.keystore.location=/etc/kafka/secrets/broker.p12
listener.name.client.ssl.keystore.password=${BROKER_KEYSTORE_PASSWORD}
listener.name.client.ssl.keystore.type=PKCS12
listener.name.client.ssl.truststore.location=/etc/kafka/secrets/client-ca.jks
listener.name.client.ssl.truststore.password=${CLIENT_CA_PASSWORD}
listener.name.client.ssl.client.auth=required
ssl.enabled.protocols=TLSv1.2,TLSv1.3
~~~

This is an illustrative snippet, not a complete server config file. Listener name prefixes are lowercased in `listener.name.client...` properties. With mTLS, `client.auth=required` enforces client certificates; for server-side-only TLS, leave it disabled. Controller/inter-broker SSL configurations must be designed per topology rather than assuming shared truststores or keystores.

If using `SASL_SSL`, map the listener protocol to `SASL_SSL` and configure SASL mechanisms/JAAS for that listener. Do not mix plain SSL and `SASL_SSL` settings without aligning both clients and brokers.

### 4.3. Client Truststore and Hostname Verification

Example client properties using plain SSL:

~~~properties
security.protocol=SSL
ssl.truststore.location=/etc/app/kafka-truststore.jks
ssl.truststore.password=${KAFKA_TRUSTSTORE_PASSWORD}
ssl.truststore.type=JKS
ssl.endpoint.identification.algorithm=https
~~~

`ssl.endpoint.identification.algorithm=https` enables HTTPS-style hostname verification. Never set it to an empty string in production to bypass SAN errors; fix the certificate or hostname. Truststores should contain only necessary CAs—avoid importing arbitrary certificates into a shared truststore.

For mTLS, add the client keystore:

~~~properties
ssl.keystore.location=/etc/app/client-keystore.p12
ssl.keystore.password=${KAFKA_KEYSTORE_PASSWORD}
ssl.keystore.type=PKCS12
ssl.key.password=${KAFKA_KEY_PASSWORD}
~~~

Never commit real passwords to repositories, images, shell history, or logs. Use a secret manager or deployment-appropriate secret injection.

### 4.4. Verifying Handshakes with OpenSSL

Check the server certificate chain and hostname:

~~~bash
openssl s_client \
  -connect kafka-1.example.net:9093 \
  -servername kafka-1.example.net \
  -CAfile ca.crt \
  -verify_hostname kafka-1.example.net \
  -verify_return_error
~~~

For mTLS, supply the client certificate and private key:

~~~bash
openssl s_client \
  -connect kafka-1.example.net:9093 \
  -servername kafka-1.example.net \
  -CAfile ca.crt \
  -verify_hostname kafka-1.example.net \
  -cert client.crt \
  -key client.key \
  -verify_return_error
~~~

OpenSSL verifies the TLS handshake; it does not prove SASL or Kafka ACLs work. Use Kafka client CLI tools to test subsequent layers. If enforcing specific TLS versions or cipher policies, pass matching flags to OpenSSL to verify exact policy compliance.

### 4.5. Negative Tests for TLS

| Test | Intentional Change | Expected Result |
|---|---|---|
| Untrusted CA | Use truststore lacking broker cert's signing CA | TLS handshake fails |
| Expired certificate | Use expired cert in lab | Client rejects cert |
| SAN mismatch | Connect via hostname absent from SAN | Hostname verification fails |
| Missing client cert | Broker requires mTLS | Handshake rejected |
| Untrusted client cert | Client cert signed by different CA | Broker rejects client |
| Expired client cert | Use expired cert | Broker rejects client |
| Incompatible protocol | Force client to use forbidden TLS version | Handshake fails |
| Wrong port/listener | Connect to wrong listener or plaintext port | Protocol/handshake error |

Negative tests must run in an isolated test environment. Never alter certificates or TLS policies on production brokers just to prove a test case.

## 5. Testing SASL Authentication

### 5.1. What Is SASL/SCRAM?

SASL authenticates principals. With SCRAM, the broker stores verifiers/credential material and the client proves knowledge of the secret without sending plaintext passwords like `SASL/PLAIN`. Mechanisms, credential provisioning, and listeners must match.

Example `SASL_SSL` client config with `SCRAM-SHA-512`:

~~~properties
security.protocol=SASL_SSL
sasl.mechanism=SCRAM-SHA-512
sasl.jaas.config=org.apache.kafka.common.security.scram.ScramLoginModule required username="orders-app" password="${ORDERS_APP_PASSWORD}";
ssl.truststore.location=/etc/app/kafka-truststore.jks
ssl.truststore.password=${KAFKA_TRUSTSTORE_PASSWORD}
ssl.endpoint.identification.algorithm=https
~~~

The JAAS snippet is illustrative. In real deployments, inject secrets securely rather than committing passwords in config files.

The broker listener must enable the matching SASL mechanism. For SCRAM, user credentials must be provisioned in Kafka metadata/config per your Kafka version's admin procedure. Never assume creating an ACL creates a SASL user.

### 5.2. Negative Tests for SASL

- Nonexistent username.
- Wrong password.
- Missing SASL credentials.
- Client uses `SCRAM-SHA-256` while listener allows only `SCRAM-SHA-512`.
- Client sends `PLAIN` while broker does not enable `PLAIN`.
- Client connects to a listener that does not support SASL.
- Secret rotated on broker while client still uses old secret.
- Credential expired or revoked per internal policy.

Expected outcome is authentication rejection before authorization. Never accept an application silently falling back to `PLAINTEXT` or a shared principal when SASL fails.

### 5.3. Distinguishing Authentication from Authorization Errors

| Symptom | Usual Failing Layer | Where to Investigate |
|---|---|---|
| `SaslAuthenticationException` | SASL authentication | Username, password, mechanism, JAAS, and listener |
| `SSLHandshakeException` | TLS | CA, SAN, expiry, client cert, and protocol |
| `TopicAuthorizationException` | Topic ACL | Principal, topic pattern, and operation |
| `GroupAuthorizationException` | Consumer group ACL | Principal, group ID, and Read permission |
| `ClusterAuthorizationException` | Cluster ACL | Cluster resource and operation |
| `TransactionalIdAuthorizationException` | Transactional ID ACL | Transactional ID pattern and Write permission |
| `TimeoutException` or disconnect | May be network/listener/TLS/auth | Correlate client exceptions with broker logs; never diagnose from timeout alone |

Exception names may be wrapped inside `KafkaException`, `ExecutionException`, or framework callbacks. Capture root causes, broker logs, and request context instead of brittle full-string message assertions.

## 6. Testing ACL Authorization

### 6.1. Creating Least-Privilege ACLs

Suppose principal `User:orders-app` only needs to produce to topic `orders`:

~~~bash
kafka-acls.sh \
  --bootstrap-server kafka-1.example.net:9093 \
  --command-config admin.properties \
  --add \
  --allow-principal User:orders-app \
  --operation Write \
  --operation Describe \
  --topic orders
~~~

A consumer with group ID `orders-reader-v1` needs permission to read both the topic and the consumer group:

~~~bash
kafka-acls.sh \
  --bootstrap-server kafka-1.example.net:9093 \
  --command-config admin.properties \
  --add \
  --allow-principal User:orders-reader \
  --operation Read \
  --operation Describe \
  --topic orders

kafka-acls.sh \
  --bootstrap-server kafka-1.example.net:9093 \
  --command-config admin.properties \
  --add \
  --allow-principal User:orders-reader \
  --operation Read \
  --group orders-reader-v1
~~~

Explicit `Describe` grants in the example keep policies readable; Kafka has operation implication rules, so exact minimal ACLs can vary by operation and version. Verify via real tests rather than granting `All` just to make a command pass.

The admin account used in `--command-config` needs ACL management rights on the relevant resources or superuser status per policy. Never use admin credentials to run positive/negative application tests because that masks authorization bugs.

### 6.2. ACLs for Transactional Producers

Transactional producers require permissions on matching transactional IDs. Example granting access for prefix `orders-tx-`:

~~~bash
kafka-acls.sh \
  --bootstrap-server kafka-1.example.net:9093 \
  --command-config admin.properties \
  --add \
  --allow-principal User:orders-tx-app \
  --operation Write \
  --transactional-id orders-tx- \
  --resource-pattern-type prefixed
~~~

If the producer enables idempotence, check cluster-level `IdempotentWrite` requirements for your Kafka version. Never grant broader transactional ID or cluster permissions than needed just to silence errors. Test `initTransactions`, `beginTransaction`, `send`, `commit`, and `abort` in your test environment.

### 6.3. ACLs for Administrative Operations

Several operations depend on more than topic ACLs:

| Action | Resource/Operation to Check |
|---|---|
| Produce | Topic: `Write`; `Describe` may be required depending on API |
| Consume | Topic: `Read`; Group: `Read` |
| Commit offsets | Group: `Read` |
| Create topic | Cluster: `Create` or resource `Create` per policy/version |
| Delete topic | Topic: `Delete` |
| Alter topic configs | Topic: `AlterConfigs` |
| Describe topic configs | Topic: `DescribeConfigs` |
| Transactional producer | Transactional ID: `Write`; check `IdempotentWrite` if using idempotence |
| Manage ACLs | Cluster: `Alter` or corresponding admin permission |
| Describe cluster | Cluster: `Describe` |

This is a directional guide, not a substitute for each API's authorization matrix. A single CLI command may invoke multiple APIs and need more permissions than expected. Check broker authorization logs to see the exact resource and operation denied.

### 6.4. Literal, Prefixed, and Wildcard Patterns

Kafka ACLs support literal and prefixed resource patterns. Example granting `Read` on topics prefixed with `orders-`:

~~~bash
kafka-acls.sh \
  --bootstrap-server kafka-1.example.net:9093 \
  --command-config admin.properties \
  --add \
  --allow-principal User:orders-reader \
  --operation Read \
  --topic orders- \
  --resource-pattern-type prefixed
~~~

Test names both inside and outside the prefix—for example `orders-created`, `orders-dead-letter`, and `payments`. Never use wildcard `*` when only a subset of topics is needed. List ACLs afterward to verify the pattern was saved as intended.

### 6.5. Deny ACLs and Default Deny

When a principal matches both allow and deny ACLs, deny takes precedence in standard authorization decisions. Superusers may be handled specially. When testing deny ACLs, verify the principal is not in `super.users`, admin credentials are not used, and no wildcard ACL accidentally permits the action.

With deny-by-default, principals lacking matching ACLs must be rejected. This is a key check for newly created topics: never let un-ACL'd topics become public due to a wrong `allow.everyone.if.no.acl.found` setting.

## 7. Positive and Negative ACL Test Suite

Suppose three principals exist:

- `User:orders-producer`: writes only to topic `orders`.
- `User:orders-consumer`: reads only topic `orders` with group `orders-reader-v1`.
- `User:payments-app`: accesses only topic `payments`.

| ID | Principal | Action | Resource | Expected Result |
|---|---|---|---|---|
| ACL-01 | `orders-producer` | Produce | `orders` | Allow |
| ACL-02 | `orders-producer` | Consume | `orders` | Deny |
| ACL-03 | `orders-producer` | Produce | `payments` | Deny |
| ACL-04 | `orders-consumer` | Consume | `orders`, right group | Allow |
| ACL-05 | `orders-consumer` | Consume | `orders`, different group | Deny |
| ACL-06 | `orders-consumer` | Consume | `payments` | Deny |
| ACL-07 | `payments-app` | Produce | `payments` | Allow |
| ACL-08 | `payments-app` | Produce | `orders` | Deny |
| ACL-09 | Principal with no ACLs | List/consume protected topic | Any topic | Deny |
| ACL-10 | `orders-producer` | Create new topic | Cluster/topic | Deny unless `Create` granted |
| ACL-11 | `orders-tx-app` | Transaction commit | Matching transactional ID | Allow |
| ACL-12 | `orders-tx-app` | Transaction with other ID | Different transactional ID | Deny |
| ACL-13 | `orders-reader` | Consume | Topic matching allowed prefix | Allow |
| ACL-14 | `orders-reader` | Consume | Topic outside prefix | Deny |
| ACL-15 | Regular user | Alter ACLs | Cluster | Deny |

For each case, record the actual principal, topic/group/transactional ID, operation, exit code or exception, broker log, and before/after ACL snapshots.

## 8. Running Tests with Kafka CLI

Create `producer.properties` for the producer principal and `consumer.properties` for the consumer principal. Both must configure the secure listener, truststore, and SASL settings for the exact principal. Keep a separate `admin.properties` for ACL commands.

Produce a record:

~~~bash
kafka-console-producer.sh \
  --bootstrap-server kafka-1.example.net:9093 \
  --producer.config producer.properties \
  --topic orders
~~~

Consume with the authorized group:

~~~bash
kafka-console-consumer.sh \
  --bootstrap-server kafka-1.example.net:9093 \
  --consumer.config consumer.properties \
  --topic orders \
  --group orders-reader-v1 \
  --from-beginning
~~~

Attempt to access an unauthorized topic in the test environment:

~~~bash
kafka-console-producer.sh \
  --bootstrap-server kafka-1.example.net:9093 \
  --producer.config producer.properties \
  --topic payments
~~~

The last command must fail with an authorization error. Do not judge purely by CLI console errors: verify the broker log records the exact principal and resource. Consumers with `--from-beginning` read only data still within retention; do not mistake expired records for an ACL error.

List existing ACLs:

~~~bash
kafka-acls.sh \
  --bootstrap-server kafka-1.example.net:9093 \
  --command-config admin.properties \
  --list
~~~

To avoid deleting the wrong ACLs, snapshot ACLs before testing and delete only the principals/resources created for the test. Never run broad ACL deletions on shared environments.

## 9. Controlled Misconfiguration Testing

Misconfigurations often produce confusing symptoms: wrong listeners or advertised addresses can look like timeouts; wrong truststores cause handshake failures; wrong SASL mechanisms cause authentication failures; wrong ACLs cause authorization failures. Change one variable at a time to preserve cause-and-effect clarity.

### 9.1. Fault-Injection Matrix

| ID | Intentional Misconfiguration | Expected Symptom | Failing Layer |
|---|---|---|---|
| CFG-01 | Client hits PLAINTEXT port instead of SSL | Protocol/handshake error | Listener |
| CFG-02 | `advertised.listeners` returns unresolvable hostname | Bootstrap works yet subsequent requests fail/timeout | Metadata/network |
| CFG-03 | Advertised hostname missing from SAN | Hostname verification error | TLS |
| CFG-04 | Client truststore missing CA | SSL handshake failure | TLS trust |
| CFG-05 | Broker requires mTLS yet client lacks cert | Handshake rejected | TLS client auth |
| CFG-06 | Client SASL mechanism mismatches broker | Authentication failure | SASL |
| CFG-07 | Wrong username/password | SASL authentication failure | SASL |
| CFG-08 | Right principal yet missing ACL `Write` | Produce authorization denied | ACL |
| CFG-09 | Consumer has Topic `Read` yet lacks Group `Read` | Consumer group operation denied | ACL |
| CFG-10 | Wrong topic filter or ACL pattern | Only a subset of topics accessible | ACL/resource naming |
| CFG-11 | Listener protocol map mismatches listener | Broker fails to start or client handshake errors | Broker config |
| CFG-12 | Wrong or incompatible authorizer class | Broker fails to start or authorization inactive | Authorizer |
| CFG-13 | Controller/inter-broker listener security mismatch | Nodes fail to join or cluster loses quorum | Internal listener |

### 9.2. Fault-Injection Principles

1. Pick an isolated lab cluster and back up the working configuration.
2. Record baseline: broker health, controller quorum, listener endpoints, client success, and ACL snapshot.
3. Choose one small fault affecting a single broker/client or test principal.
4. Predict expected logs and exceptions beforehand.
5. Apply the change, observe client behavior, broker logs, and metrics.
6. Restore configuration immediately afterward; verify node/cluster health returns to baseline.
7. Record detection time, recovery time, and false positives.

Never intentionally break controller quorum, inter-broker security, or all listeners on a production cluster. Control-plane fault injection can break quorum and impact the entire cluster.

### 9.3. Checking Listeners and Metadata

Use Kafka tooling to inspect endpoints and APIs:

~~~bash
kafka-broker-api-versions.sh \
  --bootstrap-server kafka-1.example.net:9093 \
  --command-config client.properties
~~~

This checks connectivity and API exchange with the broker; it does not replace produce/consume/ACL tests. When clients bootstrap successfully yet produce/consume calls time out, inspect metadata responses and all hostnames/ports in `advertised.listeners`, not just the bootstrap server.

Properties to review together:

- `listeners`: addresses and listeners the broker binds to.
- `advertised.listeners`: addresses the broker advertises to clients.
- `listener.security.protocol.map`: maps listener names to protocols.
- `inter.broker.listener.name`: listener used for broker-to-broker traffic.
- `controller.listener.names`: controller listeners in KRaft.
- `sasl.enabled.mechanisms` and per-listener JAAS settings.
- SSL keystore, truststore, client-auth policy, and certificate SANs.

Never expose controller listeners to application clients. Never place internal-only listeners into `advertised.listeners` for external clients.

### 9.4. Inspecting Effective Configuration

With proper admin privileges, use `kafka-configs.sh --describe` to view dynamic configs per broker/topic/user according to version and entity type:

~~~bash
kafka-configs.sh \
  --bootstrap-server kafka-1.example.net:9093 \
  --command-config admin.properties \
  --entity-type brokers \
  --entity-name 1 \
  --describe
~~~

Note: this command does not necessarily display every static property from broker config files. Cross-check deployment manifests, startup logs, dynamic configs, and version-specific docs. Never paste output containing secrets into tickets/chats; redact passwords, JAAS configs, and private keys.

## 10. Testing with Spring Kafka

### 10.1. Spring Boot Client Configuration

Example producer/consumer app config using `SASL_SSL` and SCRAM:

~~~yaml
spring:
  kafka:
    bootstrap-servers: kafka-1.example.net:9093
    properties:
      security.protocol: SASL_SSL
      sasl.mechanism: SCRAM-SHA-512
      sasl.jaas.config: org.apache.kafka.common.security.scram.ScramLoginModule required username="orders-app" password="${ORDERS_APP_PASSWORD}";
      ssl.endpoint.identification.algorithm: https
    ssl:
      trust-store-location: file:/etc/app/kafka-truststore.jks
      trust-store-password: ${KAFKA_TRUSTSTORE_PASSWORD}
      trust-store-type: JKS
~~~

Property names and binding support depend on Spring Boot version. For mTLS, configure client keystore and key password per your Spring Boot version reference. Never put literal passwords into committed `application.yml`.

Separate profiles clearly: test profiles use test brokers and test credentials; production profiles fetch secrets from a secret manager. Never let tests accidentally connect to a production cluster.

### 10.2. Testing Authorization in Integration Tests

JUnit 5 example verifying a producer without write access is rejected on a locked topic. The test must run with genuinely unprivileged credentials, not admin credentials:

~~~java
@SpringBootTest
class KafkaAclIntegrationTest {

    @Autowired
    private KafkaTemplate<String, String> kafkaTemplate;

    @Test
    void shouldRejectProduceToForbiddenTopic() {
        assertThatThrownBy(() ->
                kafkaTemplate.send("payments-private", "order-1", "payload")
                    .get(10, TimeUnit.SECONDS)
        ).hasRootCauseInstanceOf(TopicAuthorizationException.class);
    }
}
~~~

This snippet assumes JUnit 5, AssertJ, and Spring Kafka are present in the project. If exceptions are wrapped differently by your client version, inspect the cause chain and broker logs; avoid brittle assertions matching entire exception strings.

Corresponding consumer tests must verify both topic `Read` and group `Read` permissions. A consumer cannot subscribe successfully with topic permissions alone if group authorization is missing.

### 10.3. Application-Level TLS/SASL Tests

Split tests by objective:

- Valid config test: producer sends and consumer receives records over the secured listener.
- Wrong credentials test: client fails authentication with no fallback.
- Wrong truststore test: client fails the TLS handshake.
- Wrong hostname test: endpoint verification rejects the certificate.
- Wrong ACL test: TLS/SASL succeed yet topic/group operations are denied.

You do not need to assert one identical exception class across all TLS providers or client versions. Assert that requests fail at the right layer while verifying log/metric evidence.

### 10.4. Running Integration Tests in Pipelines

Pipelines can use a dedicated Kafka test cluster, containers, or ephemeral environments. To test real ACLs/TLS, the test environment must enable matching listeners, authorizers, and credentials; a default unsecured broker cannot verify negative security cases.

Suggested stages:

1. Static validation: parse YAML/properties, detect literal secrets, verify required properties.
2. Broker startup: node startup, controller quorum, and listener health.
3. TLS handshake: valid/invalid CA, valid/invalid SAN, mTLS if enabled.
4. SASL authentication: valid/invalid credentials, valid/invalid mechanisms.
5. ACL authorization: allow/deny across topics, groups, and transactional IDs.
6. Application integration: Spring producer/consumer, retries, and exception handling.
7. Cleanup: delete test topics, test ACLs, temporary users/credentials, and secrets.

Never run negative tests concurrently on the same principal/resource if tests mutate ACLs or rotate credentials; doing so introduces race conditions and nondeterministic results.

## 11. Logs, Metrics, and Test Evidence

A test case should archive enough evidence for traceability without exposing secrets:

- Timestamp, environment, and Kafka version.
- Connected broker/listener/hostname.
- Authenticated principal or principal mapping.
- Resource type, resource name, pattern type, and operation.
- Expected vs. actual result, exception class, and root cause.
- Matching broker authorization or authentication logs.
- Redacted ACL snapshot and config diff.
- Detection time and recovery time.

Signals to watch:

| Category | Signals |
|---|---|
| TLS | Handshake failures, certificate expiry, protocol/cipher mismatches |
| SASL | Authentication failures by listener/mechanism |
| ACL | Authorization denials by principal/resource/operation |
| Broker | Listener startup errors, connection counts, request error rates |
| KRaft | Controller quorum health, metadata propagation |
| Application | Produce/consume failures, retry counts, startup failures |
| Secrets | Certificate expiry, rotation age, failed secret fetches |

Metric and logger names vary by Kafka version and monitoring stack. Verify exact metric/log names from the running release; never build alerts on unverified metric names.

## 12. Ordered Troubleshooting

When a client fails, work from the lowest layer upward:

1. **Network:** DNS, routes, firewalls, ports, and advertised endpoints.
2. **Listener:** protocol map, listener bindings, and advertised endpoints.
3. **TLS:** CA chain, SANs, expiry, client certificates, TLS version.
4. **SASL:** mechanism, username, password/credential provisioning, and JAAS.
5. **Principal mapping:** verify what principal the client actually resolves to.
6. **ACL:** resource patterns, operations, group IDs, transactional IDs, and deny ACLs.
7. **Application:** timeouts/retries, error handling, serializers, and business flow.

| Symptom | Common Cause | First Check |
|---|---|---|
| Connection refused | Port/listener/firewall | `listeners`, service status, and network |
| Bootstrap succeeds yet requests time out | Advertised hostname/port unreachable | Metadata and `advertised.listeners` |
| SSL handshake failure | Truststore, SAN, expiry, protocol | OpenSSL and client TLS logs |
| SASL authentication failed | Secret/mechanism/JAAS | Listener SASL config and credentials |
| Topic authorization failed | Missing topic operation or wrong principal | ACL list and broker authorization log |
| Group authorization failed | Missing Group `Read` or mismatched group ID | ACLs on group resource |
| Transactional ID authorization failed | Missing transactional ID permission | Transactional ID pattern/`Write` |
| Only one broker has TLS errors | Differing cert or advertised hostname | Per-broker certificate SANs |
| Client still fails after rotation | Cached truststore/keystore or partial secret rollout | Restart/refresh per runbook and check cert chain |
| Broker won't start after config edit | Bad property, listener map, or incompatible authorizer | Startup logs and config diff |

Never fix authorization errors by adding wildcard users or `All` operations for applications. Never fix TLS errors by disabling hostname verification. Those hide bugs instead of fixing root causes.

## 13. Safe Testing and Rollback Runbook

Before testing:

- Assign an owner, test window, lab cluster, and rollback authority.
- Back up broker configs, ACL snapshots, and certificate inventory.
- Create dedicated test principals, topics, groups, and transactional IDs.
- Verify no superuser is used in application tests.
- Define expected failures and abort conditions.

After testing:

1. Restore modified configs and verify broker/controller health.
2. Confirm secure listeners work on every broker.
3. Re-run positive TLS/SASL tests.
4. Re-run ACL allow/deny smoke tests.
5. Revoke temporary ACLs, users, and certificates within created scope.
6. Delete test topics if policy permits; never delete shared topics.
7. Verify no temporary secrets remain in files, logs, or pipeline artifacts.
8. Document results, remaining defects, owners, and deadlines.

Rollback is more than copying back an old config file. If tests rotated certificates, changed credentials, or altered ACLs, restore the corresponding secret store, truststore/keystore, and ACL state as well.

## 14. Lab: End-to-End Kafka Security Testing

Execute on an isolated KRaft test cluster:

1. Enable `StandardAuthorizer` and deny-by-default.
2. Create a TLS listener for clients; verify certificate chain and SANs.
3. Enable SASL/SCRAM on a `SASL_SSL` listener and create test application principals.
4. Create topics `orders` and `payments`; create group `orders-reader-v1`.
5. Grant ACL `Write` to `orders-producer` on `orders`.
6. Grant ACL `Read` to `orders-consumer` on `orders` and group `orders-reader-v1`.
7. Run positive produce/consume tests and save results.
8. Attempt `orders-producer` writing to `payments`; confirm authorization denial.
9. Attempt `orders-consumer` reading under another group; confirm group authorization denial.
10. Use a wrong password; confirm SASL authentication failure.
11. Use a wrong truststore or wrong hostname; confirm TLS failure.
12. Attempt an untrusted client certificate if the lab enables mTLS.
13. Test a wrong advertised hostname in isolation; observe bootstrap/metadata behavior and roll back.
14. Restore valid configuration, run smoke tests, and clean up test resources.

Recording table:

| Case | Principal | Layer Tested | Expected | Actual | Evidence |
|---|---|---|---|---|---|
| TLS-01 | `orders-producer` | Valid TLS | Allow handshake | | |
| TLS-02 | `orders-producer` | Untrusted CA | Deny handshake | | |
| TLS-03 | `orders-producer` | Wrong SAN | Deny hostname verification | | |
| SASL-01 | `orders-producer` | Valid credentials | Authenticated | | |
| SASL-02 | `orders-producer` | Wrong password | Authentication denied | | |
| ACL-01 | `orders-producer` | Write `orders` | Allow | | |
| ACL-02 | `orders-producer` | Write `payments` | Deny | | |
| ACL-03 | `orders-consumer` | Read `orders`, right group | Allow | | |
| ACL-04 | `orders-consumer` | Read `orders`, wrong group | Deny | | |
| CFG-01 | Test client | Wrong advertised hostname | Connection/metadata failure | | |
| CFG-02 | Test broker | Wrong listener map | Startup/connection failure | | |

## 15. Completion Checklist

- [ ] Distinguished network, TLS, SASL, ACL, and application behaviors.
- [ ] KRaft `StandardAuthorizer` is configured properly per topology.
- [ ] Default authorization policy is deny-by-default as required.
- [ ] Applications never use superusers or wildcard principals.
- [ ] TLS chains, SANs, expiry, hostname verification, and mTLS are tested.
- [ ] Both valid and invalid SASL mechanisms and credentials are tested.
- [ ] ACL allow/deny rules are tested for topics, groups, and transactional IDs.
- [ ] Literal/prefixed patterns and deny precedence are tested.
- [ ] Listeners, `advertised.listeners`, controller, and inter-broker security are reviewed.
- [ ] Misconfigurations are fault-injected in a lab and rolled back cleanly.
- [ ] Spring Kafka integration tests verify both success and expected failures.
- [ ] Log/metric evidence contains no passwords, JAAS secrets, or private keys.
- [ ] Certificate/credential rotation and rollback procedures exist.
- [ ] Post-change smoke tests and periodic permission audits are in place.

A secure Kafka system requires more than enabling TLS or adding a few ACLs. You must prove transport trust, accurate principal authentication, resource- and operation-scoped authorization, layer-accurate misconfiguration detection, and working rollbacks for every change. Positive tests prove valid flows work; negative tests prove invalid users or configurations are truly blocked. Both are required to avoid security theater and reduce outage risk when modifying brokers, certificates, credentials, or ACLs.
