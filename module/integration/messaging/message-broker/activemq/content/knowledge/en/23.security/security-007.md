# Managing Secrets, Certificate Rotation, and Password Rotation in ActiveMQ

> **Chapter:** Security  
> **Scope:** ActiveMQ Classic and ActiveMQ Artemis serving Java/JMS producers and consumers. This lesson focuses on **login secrets**, **keystores/truststores**, **renewing or replacing TLS certificates**, **changing trusted CAs**, **zero-disruption rotation**, and **proving old credentials are revoked**. XML examples specify which broker they target; never copy Classic schemas into Artemis or vice versa.

## 1. A JMS Connection Involves Multiple Secret Layers

The Billing application uses user `billing-producer` to send to queue `billing.commands` over TLS endpoint `broker.messaging.internal.example:61617`. That send path involves at least three kinds of secrets/trust material:

1. **JMS username/password**: the broker verifies application identity via JAAS, a user store, LDAP, or configured security plugins.
2. **TLS private key + certificate chain**: the broker proves server identity; clients carry their own private key/certificate when **mutual TLS (mTLS)** is enabled.
3. **Trust anchors**: CAs/certificates the client trusts to verify the server, and CAs/certificates the broker trusts to verify clients under mTLS.

Changing one layer **does not automatically update** the other two.

| Change | Where Must Updates Happen? | Specific Risk |
|---|---|---|
| Change JMS login password | Broker user backend and producer/consumer config | Client reconnects with old password -> login fails |
| Change PKCS#12 keystore password | Store file and the password the process uses to open it | Process cannot unlock private key even though cert is valid |
| Renew server cert **same CA** | Broker keystore/TLS listener, or TLS-terminating proxy | Wrong SAN, missing intermediate, listener hasn't reloaded new cert |
| **Switch CA** signing server cert | Client truststore **first**, server cert **second**, cleanup last | Clients distrust new server if order is reversed |
| Change mTLS client cert | Broker truststore/identity mapping + client keystore | TLS handshake may succeed yet client lacks roles |
| Emergency revoke leaked secret | User backend, live connections, deployment secrets/audits | Changing password may **not** drop already-logged-in sessions |

**Rotation completion criteria** are not "Secret updated," but rather: **new connections using new credentials succeed**, send/consume permissions work, **new connections using old credentials fail** after revocation, and business flows lose no effects due to reconnects.

### 1.1. Four Independent Security Checkpoints

~~~mermaid
flowchart LR
    P["Producer / Consumer"] -->|TLS handshake| T["Broker TLS endpoint"]
    T -->|JMS login| A["JAAS / User store"]
    A -->|Check roles| Z["Authorization policy"]
    Z -->|send / consume| Q["Queue / Topic"]
~~~

- **TLS server authentication**: client verifies chain, validity window, and hostname in **Subject Alternative Name (SAN)**.
- **JMS authentication**: broker verifies principal/password or another identity mechanism.
- **Authorization**: do the principal/roles have send, receive, browse, or destination management permissions?
- **mTLS client authentication**: broker verifies the client certificate, yet **a valid cert does not grant JMS rights on its own**; identity mapping/roles are required for cert-based login.

You can encounter **TLS succeeding yet `JMSSecurityException`**, or **JMS login succeeding yet send being denied**. Diagnose layer by layer instead of weakening TLS or ACLs.

## 2. Inventory Secrets Before Rotating

Before any change, build an inventory:

| Inventory Field | Required Details |
|---|---|
| Owner | Team owning the secret/certificate, incident contact channel |
| Consumers | Which broker nodes, Spring Boot apps, batch workers, connectors, bridges, or management agents use it? |
| Source of truth | Vault/cloud secret manager, Kubernetes Secret, filesystem, or directory backend |
| Runtime path | File mount / config property / connector alias / Java `ConnectionFactory` |
| Secret version | Active version; issued date, expiry date, revocation target |
| Permissions | JMS roles/destinations; private key file permissions; trusted CAs |
| Rotation mechanism | Broker reload/restart, app restart/pool rebuild, HA failover |
| Fault domain | Broker nodes, load balancers, regions, standby, DR environments |
| Evidence | Cert fingerprint/serial, auth logs, fresh connection tests, audit timestamps |

Never **guess** the user backend just from seeing `artemis-users.properties` or `users.properties`. The broker might actually use LDAP, another JAAS config, or a custom plugin; verify the **currently effective** backend.

### 2.1. Storing and Delivering Secrets

Store the source of truth in a secret manager/PKI with least-privilege issuance. At runtime, use read-only file mounts or proper secret integration.

~~~text
/run/secrets/messaging/
    server-keystore.p12        # Broker private key
    server-keystore.pass       # Password to open keystore
    server-truststore.p12      # CAs/certs trusted by broker (mTLS)
    server-truststore.pass
    app-keystore.p12           # Dedicated client mTLS private key
    app-keystore.pass
    app-truststore.p12         # CAs verifying broker
    app-truststore.pass
    jms-username
    jms-password
~~~

This is an **example layout**, not a structure Artemis/Classic generates automatically. Never mount **`server-keystore.p12`** into producers/consumers: the broker's private key must never be shared with clients. Each mTLS service/instance can have its own certificate/key for independent revocation.

**Never place secrets in** Git, Dockerfile layers, JARs, build artifacts, tickets, dashboards, CI logs, command lines, or tracing baggage. Passwords "masked" in a configuration file can still be decoded if an attacker obtains both config and key; masking **does not replace** secret managers and access controls.

### 2.2. Kubernetes Limitations to Remember

- Projected-volume Secret mounts may update files periodically, **which does not make the broker/JVM automatically reload its TLS context**.
- Secrets mounted via `subPath` do not receive updates like regular projected volumes; a rollout is required.
- Secrets injected as environment variables never update inside already-running processes.
- Kubernetes Secrets themselves are not inherently secure at every layer without RBAC, encryption-at-rest, auditing, and least-privilege service accounts.
- Applications using connection pools/caching can hold **stale passwords or TLS sessions in memory** even after secret files update on disk.

## 3. Certificates, Private Keys, PKCS#12, and Truststores

A TLS certificate **does not** contain a private key. A PKCS#12 keystore can hold a **private key + leaf certificate + intermediate chain**. A truststore normally holds public CAs/certs used to verify the peer.

### 3.1. Broker Certificate Issuance Workflow

1. Lock down the exact hostname clients **actually use**: e.g., `broker.messaging.internal.example` or the load balancer DNS name.
2. Generate a **new key pair** in an authorized environment; create a CSR with exact SANs.
3. Have PKI issue the leaf cert, intermediate chain, validity period, and server authentication EKU.
4. Package key/cert/chain into PKCS#12 with a clear alias.
5. Record certificate serial, issuer, SAN, `notBefore`, `notAfter`, and SHA-256 fingerprint.
6. Distribute the trusted CA to clients—**never distribute the broker private key** to clients.
7. Test opening the new keystore with the new password version; verify public and private keys match.

When rotating due to suspected private key compromise, do not merely renew the leaf cert on the old private key. Generate a new key pair and revoke the old key/cert.

### 3.2. Inspecting Certificates and Keystores Without Printing Private Keys

~~~bash
openssl x509 -in broker-leaf.pem \
  -noout -subject -issuer -serial -dates \
  -fingerprint -sha256 -ext subjectAltName
~~~

~~~bash
# Enter password interactively; never put passwords on the command line.
keytool -list -v -storetype PKCS12 \
  -keystore /run/secrets/messaging/server-keystore.p12
~~~

~~~bash
# Fresh server TLS handshake + verify CA and hostname.
openssl s_client \
  -connect broker.messaging.internal.example:61617 \
  -servername broker.messaging.internal.example \
  -verify_hostname broker.messaging.internal.example \
  -verify_return_error \
  -CAfile org-messaging-ca.pem
~~~

With **mTLS**, the probe also needs a valid client cert/key (e.g., `-cert client.pem -key client.key`) to complete the handshake. `s_client` **does not verify JMS user/password or queue permissions**; follow TLS checks with an actual send/consume test.

### 3.3. Reading Errors from the Right Layer

| Symptom | Fault Layer and Common Cause |
|---|---|
| `PKIX path building failed` | Client missing CA/intermediate or loaded wrong truststore |
| `No subject alternative DNS name matching` | SAN lacks the hostname used in broker URL |
| `certificate expired/not yet valid` | Expired cert or invalid system clock |
| `bad_certificate` / `certificate_required` | Broker requires mTLS; client cert missing or untrusted |
| `UnrecoverableKeyException` | Wrong keystore password, key password, store type, or alias |
| TLS completes yet JMS login is rejected | Wrong JMS authentication backend or credentials |
| JMS login succeeds yet send is forbidden | Wrong authorization or queue/address ACLs |

**Never "fix"** chain/SAN errors with `trustAll=true`, disabling hostname checks, or temporarily opening all roles in production.

## 4. Artemis Broker: TLS and Security Settings Configuration

ActiveMQ **Artemis** configures Netty acceptors in `etc/broker.xml`. **Lab** TLS/mTLS example placed inside `<acceptors>` of `<core>`:

~~~xml
<acceptor name="netty-tls">
  tcp://0.0.0.0:61617?sslEnabled=true;keyStoreType=PKCS12;keyStorePath=/run/secrets/messaging/server-keystore.p12;keyStorePassword=LAB_ONLY_KEY_PASS;trustStoreType=PKCS12;trustStorePath=/run/secrets/messaging/server-truststore.p12;trustStorePassword=LAB_ONLY_TRUST_PASS;needClientAuth=true
</acceptor>
~~~

Explanation:

- `sslEnabled=true` enables TLS on the acceptor; `keyStore*` defines the server identity.
- `trustStore*` with `needClientAuth=true` is used when the broker verifies **client certificates**.
- `0.0.0.0` is the listen address, **not** a certificate SAN; clients must connect using a valid hostname.
- If using only **TLS server authentication + JMS password**, omit `needClientAuth=true` and client-cert truststore settings if unneeded; **clients must still trust the broker CA**.
- `LAB_ONLY_*` values are placeholders to **replace in a lab environment**. Never commit production passwords to `broker.xml`.

Production should retrieve files/passwords from a secret manager or render config at deploy time via tightly restricted pipelines, avoiding logging configs containing secrets. **Do not assume** an arbitrary `${ENV_VAR}` syntax inside `broker.xml` is interpolated by your running Artemis version without verifying property resolution.

### 4.1. Authorization Still Requires Roles, Even When TLS Works

Artemis fragment illustrating least-privilege permissions:

~~~xml
<security-settings>
  <security-setting match="billing.commands">
    <permission type="send" roles="billing-producer"/>
    <permission type="consume" roles="billing-worker"/>
    <permission type="browse" roles="billing-operator"/>
    <permission type="createDurableQueue" roles="broker-admin"/>
    <permission type="deleteDurableQueue" roles="broker-admin"/>
  </security-setting>
</security-settings>
~~~

Roles must be granted by the user backend/JAAS or identity mapping. If auto-create is enabled, creating queues may require extra permissions. A trusted mTLS certificate **does not automatically turn into** role `billing-producer`; explicit cert-based authentication and mapping must be configured.

### 4.2. TLS Reload in Artemis Has Version Limits

Replacing a `.p12` file **does not automatically** make a running acceptor use the new certificate. Auto-reload/reload capabilities depend on Artemis version, acceptor type, and specific options; always prove it with a **fresh handshake** against the updated node.

If no tested reload mechanism exists:

1. Place the new keystore at a versioned path.
2. Prepare the updated broker config and password as **a deployment revision**.
3. Rolling restart/failover node by node per HA policy with quorum/fencing.
4. Run fresh TLS handshakes + JMS send/consume against **every endpoint**, including backups.
5. Clean up old certs only after every node has transitioned and the rollback window closes.

HA replication/journals **do not automatically replicate** keystore/truststore files stored on each broker node's local paths.

## 5. ActiveMQ Classic: SSL Transport, Not Artemis Netty Acceptors

ActiveMQ **Classic 5.x** configures SSL transport connectors in `conf/activemq.xml` with XBean `sslContext`. Fragment **inside the `<broker>` element**:

~~~xml
<sslContext
    keyStore="file:/run/secrets/messaging/server-keystore.p12"
    keyStorePassword="LAB_ONLY_KEY_PASS"
    keyStoreType="PKCS12"
    trustStore="file:/run/secrets/messaging/server-truststore.p12"
    trustStorePassword="LAB_ONLY_TRUST_PASS"
    trustStoreType="PKCS12"/>

<transportConnectors>
  <transportConnector
      name="ssl"
      uri="ssl://0.0.0.0:61617?needClientAuth=true"/>
</transportConnectors>
~~~

This is a **Classic XBean sample fragment**: check SSL context namespaces/versions and element placement against your current template rather than replacing the whole XML file. For broker-only TLS, set `needClientAuth` accordingly and omit the client-cert truststore.

| Item | Classic | Artemis |
|---|---|---|
| Broker file | `activemq.xml` | `broker.xml` |
| TLS listener | `ssl://` connector + `sslContext` | Netty `tcp://...?sslEnabled=true;...` |
| Password login | `SimpleAuthenticationPlugin`/JAAS/LDAP/plugin | JAAS/`PropertiesLoginModule`/LDAP/plugin |
| Authorization | Authorization plugin/destination policies | `security-settings` and roles per address |
| Secret/cert reload | Depends on backend/transport/version | Depends on backend/acceptor/version |
| Client certificate mapping | Requires matching auth/JAAS config | Requires matching auth/JAAS config |

**Never copy Classic `<sslContext>` into Artemis `broker.xml`**, or Artemis Netty `sslEnabled` config into Classic `activemq.xml`.

### 5.1. Changing Broker User/Password Does Not Automatically Cut Active Sessions

Both Classic and Artemis can use properties-based users, LDAP, or other plugins. When password A is changed/revoked at the authentication source:

- The backend may need a reload/restart for changes to take effect.
- Changing a password usually affects the **next login**, not necessarily closing already-authenticated connections.
- Test **new JMS connections** with both the new password and the revoked old password.
- If a secret leaked, have a plan to close old sessions/connections or isolate the actor rather than merely editing a file.

Never assume a file named `users.properties` is the active user store. Verify which JAAS/security plugin the running process actually uses.

## 6. Zero-Disruption JMS Password Rotation: Dual Identities A/B

Changing a password **in place** for a user shared by hundreds of clients can make every reconnecting client fail simultaneously. A much more verifiable strategy is **creating a new user B, overlapping temporarily, migrating clients, and then revoking A**.

~~~text
A = billing-producer-v1   # currently active
B = billing-producer-v2   # new identity
Permitted send queue = billing.commands
Both A and B hold only least-privilege roles during overlap.
~~~

### 6.1. A/B Sequence and Evidence

| Step | Broker / User Backend | Client | Evidence |
|---|---|---|---|
| 0. Inventory | Confirm active user store, roles, and destinations of A | List apps/instances using A | Every consumer/producer has an owner |
| 1. Create B | Grant B equivalent least-privilege roles to A | Unchanged | Fresh login as B succeeds |
| 2. Verify B permissions | Confirm all broker nodes updated | Probe sends to right queue using B | Send succeeds; forbidden destinations deny |
| 3. Distribute secret B | A and B both temporarily valid | Create new secret version | Zero passwords leaked in Git/logs |
| 4. Rolling rollout | Keep A so un-migrated instances stay up | Recreate factory/connections; roll over to B | Updated apps use B; queue lag steady |
| 5. Reconcile | Inspect active sessions/logins for A and B | All instances on B | Fresh reconnect succeeds per group |
| 6. Revoke A | Disable/delete A in the right backend | No config references A | **Fresh login as A fails**, B keeps running |
| 7. Cleanup | Purge copies of A per retention | Update audit/runbook | Overlap window cleanly closed |

**Do not mark rotation complete at Step 3.** Changing a secret file while a connection pool has not recreated its connections leaves password A cached in memory.

### 6.2. Emergency Revocation When a User Is Compromised

If A is compromised, you may not be able to keep an overlap window open until every client finishes migrating for availability's sake. Cut over rapidly to B, lock A per incident priority, and **terminate old active sessions** if the backend does not drop them automatically. Controlled brief disruption is acceptable to protect the system.

Afterward, audit message sends/consumes, admin privileges, access timestamps, and potential side effects from principal A. Never re-enable a compromised A just because rolling back seems convenient.

### 6.3. Why "Changing Password on the Same Username" Easily Breaks

~~~text
09:59 Client-1 logged in as A and holds a long-lived connection.
10:00 Broker accepts only the new password.
10:01 Client-2 reconnects with old password from env -> AUTH FAIL.
10:02 Consumer-3 hits network blip, reconnects -> AUTH FAIL.
10:05 Queue backlog grows even though broker is online.
~~~

Some user backends support multiple active secrets per account, yet **this is neither a JMS standard nor a Classic/Artemis default**. Without explicit support, use two identities or a scheduled maintenance window.

## 7. Renewing a Server Certificate Without Changing the CA

Standard procedure for a cert signed by the **same CA already trusted by clients**:

1. Verify the new certificate's SAN includes the hostnames clients use, and EKU/issuer/chain are valid.
2. Generate a **new private key and certificate**; package into keystore version N+1.
3. Test opening the keystore with the new password; record serial/fingerprint/expiry.
4. Deliver the new keystore file and password as **a versioned pair**, never overwriting an in-use file mid-read.
5. Reload TLS **only if supported and tested**; otherwise perform a rolling restart of brokers/proxies per HA.
6. Open a **fresh TLS handshake** to each endpoint; verify the new serial/cert, SAN, and chain.
7. Run real JMS login/send/consume tests; watch TLS/JMS errors, queue lag, and redelivery.
8. Once all endpoints have switched, clean up old private keys/certs per retention and rollback policies.

### 7.1. A New Certificate Does Not Affect Existing Live Connections

TLS checks certificates during the **handshake**. Long-lived JMS connections can keep running over TLS sessions established before the cert swap; a successful send on an existing connection **does not prove** the listener is presenting the new certificate.

Probe with a **fresh connection** and record the actual serial/fingerprint; if policy requires all clients to switch to the new cert, drain/reconnect existing connections.

### 7.2. Wrong Hostname SAN Is a Config Bug, Not a Reason to Disable Checks

~~~text
Client connects to: mq-prod.svc.cluster.local
Server SAN: DNS:broker.messaging.internal.example
Result: hostname verification fails
~~~

Solution: issue a certificate with a SAN matching the URI hostname, or change the URI to the DNS name validated by the certificate. Never set `verifyHost=false` or `trustAll` as a "fix."

## 8. Changing CAs: Always Distribute New Trust Before Swapping Broker Certs

If clients only trust **CA-A**, while the new broker presents a cert signed by **CA-B**, handshakes fail if you swap the broker cert first.

~~~mermaid
sequenceDiagram
    participant PKI as PKI / Secret Manager
    participant C as JMS Clients
    participant B as Broker TLS
    PKI->>C: Distribute truststore CA-A + CA-B
    C->>C: Rollout/recreate TLS context
    C->>B: Verify cert-A still trusted
    PKI->>B: Issue cert-B signed by CA-B
    B->>B: Controlled TLS reload/restart
    C->>B: Fresh TLS + JMS connection
    B-->>C: Certificate B
    C->>C: Verify chain, SAN, JMS send/consume
    Note over C,B: After every endpoint has switched
    PKI->>C: Remove CA-A from truststore
    C->>C: Rollout + fresh negative test for CA-A
~~~

| Phase | Client Truststore | Broker Cert |
|---|---|---|
| Initial | CA-A only | Cert-A signed by CA-A |
| **Overlap** | **CA-A + CA-B** | Still Cert-A |
| Cutover | CA-A + CA-B | **Cert-B** signed by CA-B |
| Cleanup | **CA-B only** | Cert-B |

**Never remove CA-A until every broker node and LB endpoint serves Cert-B.** If cross-signed chains exist, inspect the real chain and PKI policy; the table illustrates independent CA-A/CA-B.

### 8.1. mTLS Adds the Reverse Trust Direction

If clients also present certificates:

1. **Broker truststore** adds CA-B for **client certificates**, keeping CA-A during overlap.
2. Clients receive new private keys/certs signed by CA-B, deploy, and **reconnect**.
3. Broker verifies client certs and maps identities/roles accurately.
4. Only after all clients use Cert-B does the broker remove CA-A from its truststore.
5. Probe with a fresh connection using the old client cert to confirm rejection if required by policy.

Never conflate **the CA clients trust to verify the broker** with **the CA the broker trusts to verify clients**. They protect opposite directions.

## 9. Changing PKCS#12 Passwords Differs from Changing Certs or JMS Passwords

One broker can have **two unrelated passwords**:

- **JMS user password**: used by `billing-producer` to log in to the broker.
- **PKCS#12 store password**: used by the process to unlock keystores/truststores and read private keys/certificates.

You can change a keystore password **without changing the cert**, or change the cert/key while keeping the store password, depending on policy. However, for routine security hygiene, versioning both file and secret together makes deployment and rollback far cleaner.

### 9.1. Deploying File + Password Pairs as One Version

1. From PKI/secret manager, build **keystore version N+1** with verified key/cert/chain.
2. Provision **keystore password N+1**, never baked into images or Git.
3. Verify unlocking the store with password N+1 using an interactive tool.
4. Deliver the new file and password to nodes as **a single deploy version**; avoid updating the file before the password arrives.
5. Reload TLS if supported and tested by your version; otherwise rolling restart.
6. Run a **fresh TLS handshake** verifying the broker presents the expected cert.
7. Once every node/app has migrated and the rollback window expires, delete version N files/passwords from active runtime paths.

For truststore passwords, remember that **changing the password does not remove CA-A from trust**. Changing trusted CAs requires rebuilding the truststore contents too.

### 9.2. Safe File Replacement

Never overwrite a `.p12` file byte-by-byte while a process has it open. Write the new file under a versioned filename, set proper file permissions, check checksums, and switch config references atomically as supported by the runtime.

On filesystems, new files and passwords must match the same version; on Kubernetes, projected Secrets update file contents without guaranteeing the broker **reloads** them, and `subPath` does not update automatically.

**A valid rollback is `store-N.p12 + pass-N`, never `store-N.p12 + pass-N+1`.**

## 10. Java Artemis Core: Proving a New Connection Uses Updated TLS and Credentials

To validate rotation, you must **open a fresh connection**, not just see an existing live connection keep sending. Example using Artemis Core (distinct from Jakarta JMS) with Netty transport parameters. Code illustrates the **Artemis Core client** on Java 17+ with `org.apache.activemq:artemis-core-client` matching the broker branch.

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.HashMap;
import java.util.Map;

import org.apache.activemq.artemis.api.core.TransportConfiguration;
import org.apache.activemq.artemis.api.core.client.ActiveMQClient;
import org.apache.activemq.artemis.api.core.client.ClientSession;
import org.apache.activemq.artemis.api.core.client.ClientSessionFactory;
import org.apache.activemq.artemis.api.core.client.ServerLocator;
import org.apache.activemq.artemis.core.remoting.impl.netty.NettyConnectorFactory;

public final class ArtemisTlsLoginProbe {

    private static String secret(Path path) throws Exception {
        // Small file mounted by secret manager; preserve valid spaces.
        // Strip only trailing newlines from file creation.
        return Files.readString(path, StandardCharsets.UTF_8)
                .replaceFirst("[\\r\\n]+$", "");
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: ArtemisTlsLoginProbe <secretDirectory>");
        }
        Path secrets = Path.of(args[0]);

        Map<String, Object> params = new HashMap<>();
        params.put("host", "broker.messaging.internal.example");
        params.put("port", 61617);
        params.put("sslEnabled", true);
        params.put("verifyHost", true);

        params.put("trustStoreType", "PKCS12");
        params.put("trustStorePath",
                secrets.resolve("app-truststore.p12").toString());
        params.put("trustStorePassword",
                secret(secrets.resolve("app-truststore.pass")));

        // Required only when broker enables mTLS:
        params.put("keyStoreType", "PKCS12");
        params.put("keyStorePath",
                secrets.resolve("app-keystore.p12").toString());
        params.put("keyStorePassword",
                secret(secrets.resolve("app-keystore.pass")));

        TransportConfiguration transport = new TransportConfiguration(
                NettyConnectorFactory.class.getName(), params);
        ServerLocator locator =
                ActiveMQClient.createServerLocatorWithoutHA(transport);

        ClientSessionFactory factory = null;
        ClientSession session = null;
        try {
            factory = locator.createSessionFactory();

            // Read latest version from mounted files at createSession time.
            String user = secret(secrets.resolve("jms-username"));
            String pass = secret(secrets.resolve("jms-password"));

            session = factory.createSession(
                    user, pass,
                    false, true, true, false, 0);

            System.out.println("CONNECTED_AND_AUTHENTICATED");
        } finally {
            if (session != null) session.close();
            if (factory != null) factory.close();
            locator.close();
        }
    }
}
~~~

**Notes for proper use:**

- `verifyHost=true` requires the endpoint name to match the certificate SAN. Never disable it when testing new certs.
- `app-keystore.p12` holds the **client's private key**, not the broker's. Without mTLS, **omit all three `keyStore*` parameters**.
- This program only checks **TLS + user authentication**; it does not prove queue permissions. Add send/consume tests against an authorized test destination and negative tests against a forbidden destination.
- Existing sessions do not re-read secret files when files change; run a fresh probe or recreate the connection factory/pool.
- This Core client API is not the JMS interface; with Spring Boot/`JmsTemplate`, configure a provider-appropriate JMS `ConnectionFactory` and manage its lifecycle similarly.
- Passwords are `String` because the API accepts `String`; Java does not guarantee wiping `String` memory. Avoid logging, uncontrolled heap dumps, and long-lived references; use runtime secret integration where available.

### 10.1. Classic: Creating a Fresh SSL Connection

Example for **ActiveMQ Classic 5.x** and `javax.jms` using `ActiveMQSslConnectionFactory`:

~~~java
import javax.jms.Connection;
import org.apache.activemq.ActiveMQSslConnectionFactory;

// Illustrative snippet inside a method that already has a secret loader.
ActiveMQSslConnectionFactory cf =
        new ActiveMQSslConnectionFactory(
                "ssl://broker.messaging.internal.example:61617");

cf.setTrustStore("/run/secrets/messaging/app-truststore.p12");
cf.setTrustStorePassword(loadSecret("app-truststore.pass"));

// Required when broker enables mTLS:
cf.setKeyStore("/run/secrets/messaging/app-keystore.p12");
cf.setKeyStorePassword(loadSecret("app-keystore.pass"));

Connection connection = cf.createConnection(
        loadSecret("jms-username"),
        loadSecret("jms-password"));
try {
    connection.start();
    // Create session and test send/consume on an authorized test queue.
} finally {
    connection.close();
}
~~~

`loadSecret(String)` is an **application helper you must implement**; the snippet is not a complete class. Check which PKCS#12 truststore/keystore types your **actual Classic SSL factory and JDK** support, and configure store types per supported API/JSSE. **Verify hostname verification via negative testing** (a hostname absent from the SAN must fail), never relying on assumptions from legacy Classic versions.

## 11. Spring Boot JMS: Restart/Rebuild ConnectionFactory When Secrets Change

In a Spring Boot application, you might configure:

~~~yaml
# Classic application.yml
spring:
  activemq:
    broker-url: ssl://broker.messaging.internal.example:61617
    user: PLACEHOLDER_FROM_SECRET_SOURCE
    password: PLACEHOLDER_FROM_SECRET_SOURCE
~~~

Or with Artemis:

~~~yaml
# Artemis application.yml
spring:
  artemis:
    mode: native
    broker-url: tcp://broker.messaging.internal.example:61617
    user: PLACEHOLDER_FROM_SECRET_SOURCE
    password: PLACEHOLDER_FROM_SECRET_SOURCE
~~~

**These placeholders merely illustrate that config must come from a real secret source**; the YAML above is not a copy-paste production guide. With Artemis native TLS, enable `sslEnabled` and trust/hostname verification using **URI/provider SSL options or a custom factory** supported by your Spring Boot version; `broker-url=tcp://...` alone **does not enable TLS**. With Classic `ssl://`, configuring truststores/client keystores and verifying hostnames per your client/JDK is mandatory.

More important than YAML syntax is **lifecycle**:

1. Secret manager issues version B.
2. Runtime receives version B (files/env/config).
3. Application **rebuilds** its `ConnectionFactory`/pool or performs a rolling restart.
4. `JmsTemplate` and listener containers open **new connections** using B.
5. Broker logs logins from B; producers/consumers operate normally.
6. After all instances transition, the broker revokes A.

Caching/pooled JMS factories hold connections for long periods. Updating an environment variable in the cluster or updating a Secret object **does not** replace the password already stored inside a Java bean.

For long-lived connections, do not treat "A was revoked yet the connection can still send" as proof that **new-login** rotation failed. However, it proves old active sessions remain open; when full revocation is required, drain/close them per procedure.

## 12. Rotation in HA and Multi-Endpoint Topologies

In multi-node setups, inventory all of the following:

- JMS client TLS listeners on each primary/backup broker.
- Client URLs listing multiple endpoints (Classic Failover Transport, Artemis topology/reconnect).
- Cluster/replication connectors if using separate TLS/auth.
- Load balancers, ingresses, or reverse proxies where TLS **actually terminates**.
- Management consoles/APIs, monitoring agents, bridge connectors, integration tests.
- DR sites/standbys and rarely run automation jobs holding credentials.

**Never test only one load-balancer hostname**: it may route you to an already-rotated node while a backup node still holds the old cert or user backend.

### 12.1. Failover During Cert Changes Can Trigger Multi-Layer Failures

~~~mermaid
sequenceDiagram
    participant P as Producer
    participant A as Broker A
    participant B as Broker B
    P->>A: JMS send in TLS session
    Note over A: Rotation/restart of A
    A--xP: Connection lost before commit response
    P->>B: New TLS handshake + JMS login
    Note over B: B needs new cert, CA, and user/roles
    B-->>P: New connection OK
    Note over P: Outcome of commit on A may be unknown
    P->>B: Retry with same business eventId
~~~

Three things must be verified independently:

1. **New TLS to B** presents the right cert and is trusted by the client.
2. **Credential B** is recognized by Broker B's backend with the right roles.
3. Producers/consumers handle **unknown commit/redelivery** without dropping messages or duplicating side effects.

Success of (1) and (2) **does not guarantee** (3).

## 13. JMS Transaction Semantics When Rotation Cuts a Connection

A producer sends `InvoiceRequested(eventId=E-1001)`:

~~~text
Producer send()/commit()
  -> Broker commits message successfully
  -> TLS connection drops before response reaches Java
  -> Producer sees JMSException/timeout
  -> Send outcome is UNKNOWN, not guaranteed rolled back
  -> Retry using new credential B
  -> Two deliveries with the same eventId may exist
~~~

**Never generate a new `eventId` on retry.** Producers should use a transactional outbox retaining durable publish intent, payload, and a stable `eventId`. Consumers use an inbox/unique constraint so one event never triggers duplicate business side effects.

The receive side has a similar failure window:

~~~text
Consumer processes and COMMITs invoice in DB
  -> TLS/JMS connection drops before JMS ACK/commit
  -> Broker may redeliver after reconnect
  -> Without idempotency, a duplicate invoice is created
~~~

Rotation needs **redelivery metrics and business completion metrics**, not merely TLS/JMS uptime.

### 13.1. Safe Rollout with In-Flight Work

1. Capture baselines for queue depth, oldest pending age, send latency, consumer count, and error rate.
2. Drain/reduce traffic to the rotating instance when workload permits.
3. Ensure new instances using secret B are healthy online before removing old instances.
4. Allow in-flight transactions to finish within shutdown/grace periods.
5. For unknown commit outcomes, keep outbox events in pending/unknown state; retry with backoff and idempotency.
6. After rollout, reconcile pending/inflight queues, redeliveries, DLQs, and business outcomes.
7. For durable topic subscriptions, preserve client IDs and subscription names per contract; rotating credentials must not create new subscriptions.

**Never promise absolute zero downtime** simply because you use A/B credentials. Outcomes depend on broker HA/reload behavior, networking, client retries, and transaction durations.

## 14. Verification Runbook: Including Positive and Negative Tests

### 14.1. Case Matrix

| Test | Before Change | During Overlap | After Cleanup |
|---|---|---|---|
| Fresh JMS login with A | PASS | PASS | **FAIL** |
| Fresh JMS login with B | Not issued | **PASS** | PASS |
| B sends to authorized queue | Not issued | PASS | PASS |
| B sends to forbidden queue | FAIL | **FAIL** | FAIL |
| Client trusting CA-A connects to cert-A | PASS | PASS before cutover | Incompatible if trusting only CA-A while broker uses cert-B |
| Client trusting CA-A+CA-B connects to cert-B | Before cutover depends on config | **PASS** after cutover | PASS |
| Client uses hostname absent from SAN | **FAIL** | **FAIL** | **FAIL** |
| mTLS client with revoked trust cert | Per overlap | May still be trusted | **FAIL on fresh connection** |

Assumes independent CA-A/CA-B without extra cross-signed chains. After rotation, verify the **actual cert/CA** rather than trusting filenames.

### 14.2. Testing TLS to Verify CA-B

~~~bash
openssl s_client \
  -connect broker.messaging.internal.example:61617 \
  -servername broker.messaging.internal.example \
  -verify_hostname broker.messaging.internal.example \
  -verify_return_error \
  -CAfile org-messaging-ca-B.pem
~~~

When the broker enables mTLS, supply an appropriate client certificate to complete the handshake. Use a JMS program to **open a fresh connection**, send a uniquely identified test message, and receive from an authorized queue while also testing a forbidden queue operation.

Test **fresh login A rejected** after revocation; also verify whether **existing connections for A** must be closed when thorough revocation is required.

### 14.3. Recording Evidence Without Leaking Secrets

~~~json
{
  "rotationId": "ROT-2026-11-17-001",
  "brokerEndpoint": "broker.messaging.internal.example:61617",
  "secretVersion": "B",
  "newCertificateSerial": "example-serial",
  "expectedSAN": "DNS:broker.messaging.internal.example",
  "freshTlsVerified": true,
  "freshJmsAuthenticated": true,
  "allowedDestinationSucceeded": true,
  "deniedDestinationRejected": true,
  "oldCredentialRejected": true
}
~~~

Values are **illustrative**, not real test results. Logging certificate serials/fingerprints and secret **version IDs** suffices for audits; never log private keys, passwords, tokens, or entire truststores.

## 15. Rotation Metrics and Alerts

| Metric / Audit | What Is It Used For? |
|---|---|
| Certificate expiry (days) | Alert ahead of expiration, e.g., 30/14/7 days |
| Certificate serial/fingerprint per broker endpoint | Detect nodes/LBs that haven't rotated certs |
| TLS handshake failures by reason | Identify CA/SAN/client cert/protocol errors |
| JMS authentication failures by user | Detect clients still using password A |
| JMS authorization denials by destination/role | Detect identity B missing or exceeding permissions |
| Active connections by user/node | Spot unclosed sessions for A |
| Deployed secret version per app instance | Know which instances haven't moved to B |
| Producer send latency/errors | Catch rollout timeouts/backpressure |
| Consumer reconnect/redelivery | Verify listener resumption and duplicate handling |
| Queue pending/inflight/oldest age/DLQ | Observe impact on business backlogs |
| DR/standby configuration drift | Confirm backup nodes/DR sites are updated |

Metric names in the table are **observability recommendations**, not identical default JMX/API names across Classic and Artemis.

Never attach passwords or secret values to metric tags. Store identity audits in appropriately access-controlled log systems; never dump the full Java environment into logs.

## 16. Fault Injection: Five Mandatory Experiments

### A — Password A/B: One Client Forgets to Migrate

1. Two consumers run on A; create B with permissions only on `rotation.test.jobs`.
2. Roll consumer 1 to B and test fresh login/send/consume.
3. Leave consumer 2 on A, then revoke A in the lab.
4. Force consumer 2 to reconnect: must be denied; confirm alerts fire.
5. Migrate consumer 2 to B and restart/rebuild its pool; verify queue drain.

**Conclusion:** updating the user store is not enough; check every connection factory and consumer instance.

### B — Switching CAs with Overlap

1. Broker uses cert-A/CA-A; clients initially trust only CA-A.
2. Roll out truststore CA-A+CA-B to all clients.
3. Swap to server cert-B/CA-B on an isolated/HA-managed broker node.
4. Run fresh TLS + JMS probes directly against every endpoint.
5. After all nodes serve cert-B, remove CA-A from client truststores.
6. Fresh clients trusting only CA-A must fail.

**Conclusion:** switch CAs as **trust first, swap cert second, revoke last**.

### C — Valid mTLS, Missing Permissions

1. Client presents a valid cert signed by a CA the broker trusts.
2. Broker does not map that cert identity to a role permitted to consume.
3. TLS may PASS while JMS login/consume FAILs depending on security integration.
4. Fix least-privilege role mapping and retest.
5. Sending to a forbidden destination must still FAIL.

**Conclusion:** certificates and JMS authorization are two independent boundaries.

### D — Pool Still Using Stale Password

1. Build a long-lived pool using A.
2. Update the mounted secret to B **without rebuilding the pool**.
3. Force a reconnect; observe whether the client still sends A.
4. Recreate the connection factory/pool or perform a rolling app restart.
5. Verify fresh login with B, then disable A.

**Conclusion:** writing a secret to a file **does not mean** the runtime reloaded it.

### E — Broker Restarts Right at JMS Commit

1. In a lab broker, a producer sends a persistent transacted event with a stable `eventId`.
2. Inject a restart/TLS disconnect near commit time.
3. Record outcome **unknown** if response is lost.
4. Retry using credential B with the **same `eventId`**.
5. Consumer inbox permits only one business side effect.
6. Observe redelivery/queue lag before concluding rotation lost no data.

**Conclusion:** rotation can create a JMS failure window that subsequent successful TLS handshakes cannot heal on their own.

## 17. Rollback, Revocation, and Stop-Rollout Criteria

| Situation | Safe Action |
|---|---|
| New cert has wrong SAN/chain | Halt rollout, keep old endpoint if safe; fix certificate |
| B can log in yet lacks permissions | Halt rollout, assign exact role via review; never open broker-wide ACLs |
| Backup/DR node not migrated | Do not remove CA-A/credential A; complete inventory |
| Auth failures spike, queue lag exceeds threshold | Pause rollout, verify app secret versions and broker nodes |
| New keystore cannot be opened | Roll back the tested **store + password pair** |
| A is confirmed compromised | **Never roll back to A**; use clean credentials, incident response |
| One app cannot reconnect with B | Isolate app/traffic if needed, inspect config/pool, then bounded retry |

A rollback plan requires an owner, decision threshold, an **uncompromised** prior version, communication channels, and post-cutover message reconciliation. Never re-enable a leaked credential just to recover faster.

**Rotation closure criteria:** all endpoints serve the new cert/version; fresh JMS connections use identity B; user A cannot open new logins; active A sessions are handled per policy; ACL policies retain least privilege; redelivery/queue backlogs are stable; audit records are complete.

## 18. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "Kubernetes Secret updated means the app updated its password." | Beans/pools may hold stale values; recreate/restart is needed |
| "Disabling A automatically cuts all logged-in sessions." | Backends may check passwords only at login; handle existing sessions explicitly |
| "An unexpired cert is always valid." | SAN, chain, EKU, trust, algorithms, hostname, and clock also matter |
| "Successful mTLS grants send rights to every queue." | Roles/authorization still govern permissions |
| "New broker cert deployed means every client already sees it." | Existing connections do not necessarily re-handshake |
| "Changing PKCS#12 password changes the certificate." | Store password is separate from key/cert contents |
| "Removing CA-A from truststore is fine while broker still serves cert-A." | Clients trusting only CA-B will reject cert-A |
| "Swap server CA first, then add CA-B trust later." | Clients suffer outages; roll out trust overlap first |
| "Disable `verifyHost` during SAN changes to restore traffic." | Weakens server identity checks and increases MITM risk |
| "Both Classic and Artemis use `sslEnabled` URIs on the broker." | Classic uses SSL transport/XBean; Artemis uses Netty acceptors |
| "TLS failover guarantees no duplicate sends." | Commit responses can be unknown; use `eventId`/outbox/inbox |
| "Logging secret files speeds up debugging." | Risks leaking private keys/passwords; log versions, metadata, and redacted errors |

## 19. Production Pre-Rotation Checklist

- [ ] Inventoried all broker nodes, producers/consumers, management/cluster connectors, and secret sources?
- [ ] Identified whether rotating JMS passwords, keystore passwords, TLS certificates, client certs, or CAs?
- [ ] Secrets stored/versioned with RBAC, auditing, retention, and secure delivery?
- [ ] Zero passwords/private keys in Git, images, CI output, command lines, or logs?
- [ ] New certs have valid SAN/EKU/issuer/expiry/chain and matching private keys?
- [ ] TLS clients enforce hostname/chain checks, with no `trustAll` or `verifyHost=false`?
- [ ] For mTLS, verified identity mapping and JMS permissions independently?
- [ ] When changing CAs, clients trust A+B **before** brokers present cert-B?
- [ ] When changing JMS passwords, using A/B identities or an explicit maintenance window?
- [ ] Keystore files + passwords deployed as matching versions without mixing old/new?
- [ ] Verified runtimes load new secrets and restart/rebuild pools as required?
- [ ] Executed fresh TLS/JMS positive tests and negative tests for old credentials/CAs and forbidden ACLs?
- [ ] Verified every node/LB, backup, failover path, and DR environment?
- [ ] Protected in-flight interrupted JMS transactions via outbox/`eventId`/idempotency?
- [ ] Enabled alerts for certificate expiry, handshake/auth errors, queue lag, reconnects, and DLQs?
- [ ] Approved rollback to a **clean** version and stop-rollout criteria?
- [ ] Audited confirmation that old secrets are invalidated and copies cleaned up per retention?

## 20. Conclusion

**Managing secrets, renewing certificates, and rotating passwords** in ActiveMQ is never a one-line config edit. Classic uses SSL transport/XBean and its authentication backends; Artemis uses Netty acceptors, JAAS/user backends, and address-based security settings. Both require **accurate TLS trust, valid credentials, scoped permissions, and runtimes actually reloading new secrets**.

The safe strategy is **controlled overlap**: JMS passwords use **A/B identities**; server CAs use **client trust for CA-A+CA-B before swapping certs**; mTLS adds the reverse trust direction on the broker for the new client CA. Every step must be proven with **fresh TLS handshakes, fresh JMS authentication, real queue operations, and negative tests** for revoked credentials.

Finally, credential rotation can interrupt producers/consumers while a JMS commit outcome is unknown. A reliable system pairs rotation with **stable event IDs, outboxes, idempotent consumers, observability, and a rollback plan that never reactivates leaked secrets**. Rotation finishes only when **the new identity works, the old identity fails, and business state remains consistent**.
