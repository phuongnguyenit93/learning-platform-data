# TLS Encrypted Connections and Certificate Authentication

## Lesson Objectives

A **Spring Data Couchbase** application exchanges documents, queries, and metadata with Couchbase Server over the network. `CouchbaseRepository.findById` typically travels via Key-Value (KV), derived repository queries and `CouchbaseTemplate` can invoke SQL++, and TTL, CAS, transactions, and reactive APIs also rely on the Couchbase Java SDK. If transport is unprotected, business data and credentials can be observed. If **server certificate verification is wrong**, the app can be routed to an imposter server even though traffic is still encrypted.

This lesson in the **Security** chapter of the `SPRING_DATA_COUCHBASE` module explains how to establish proper TLS connections and separates **three layers**: transport encryption, identity authentication via certificates/passwords, and RBAC authorization after authentication. This is a practical connection-security guide, not a general reference on hiding passwords.

After this lesson, you will be able to:

- Explain the TLS handshake, CA/trust chain, certificate validity, and Subject Alternative Name (SAN).
- Choose `couchbase://` vs. `couchbases://`, and identify TLS ports for Data/Query/Management Services.
- Connect to Couchbase **Capella** with the Java SDK without adding unnecessary truststores.
- Configure a **Spring Boot SSL bundle** with a trusted CA for **self-managed Enterprise Server**.
- Distinguish **TLS + password** from **X.509 client-certificate authentication (mTLS)**; configure each properly.
- Verify node hostnames, advertised/alternate addresses, certificate chains, and DNS SRV.
- Write **read-only** KV/SQL++ smoke tests and classify network/TLS/authentication/RBAC/index failures.
- Plan certificate/CA rotation and verify changes before revoking old certificates.

> **Version Scope:** Per Java SDK documentation, full client TLS connections and client-certificate authentication are supported by **Couchbase Server Enterprise Edition** and **Capella** according to each product's mechanisms. Do not assume a **Community Edition** lab without TLS configured becomes protected simply by changing the URI to `couchbases://`. The X.509 client-auth examples below apply to **self-managed Enterprise Server with client-certificate handling enabled**, not Capella's default setup.

## 1. What Does TLS Protect, and What Does It Not Protect?

```mermaid
flowchart LR
    APP["Spring Boot: orders-api"]
    SDK["Couchbase Java SDK"]
    TLS["TLS: encryption + server verification"]
    KV["Data Service: KV get/upsert/CAS"]
    QUERY["Query Service: SQL++"]
    INDEX["Index Service"]
    APP --> SDK --> TLS
    TLS --> KV
    TLS --> QUERY --> INDEX
```

TLS provides:

- **Confidentiality:** messages exchanged are encrypted, reducing the risk of eavesdropping on JSON documents, SQL++ queries, and credentials in transit.
- **Integrity:** prevents undetected tampering with packet contents.
- **Server authentication:** when the Java SDK **properly verifies the certificate chain and hostname**, the client has proof that the endpoint belongs to a trusted server.

TLS **does not replace**:

- **RBAC:** a successfully connected user may still lack `data_reader` for KV or `query_select` for SQL++.
- **Application authorization:** one service account can read every document in its granted collection; the app must still enforce tenant/ownership checks at the API layer.
- **Encryption at rest**, backup encryption, field-level encryption, or a secret manager.
- **CAS, TTL, transactions, durability, and scan consistency:** these are data-operation semantics, not features that magically appear with TLS.
- **Endpoint security:** secrets in logs, heap dumps, or compromised containers can still leak.

### 1.1. Distinguishing Authentication Mechanisms

| Concept | Nature | Common Confusion |
| --- | --- | --- |
| **TLS encryption** | Encrypts and integrity-protects connections between SDK and Server. | Encryption does not grant data permissions. |
| **Server certificate validation** | SDK trusts a CA and verifies the endpoint/server certificate. | Does not necessarily require a client certificate. |
| **Password authentication over TLS** | App sends username/password over the TLS channel to Couchbase. | This is TLS, **not** two-way certificate mTLS. |
| **Client-certificate authentication** | SDK presents an X.509 certificate and proves possession of the private key; Server identifies the user. | Works only when Server supports and enables this mode. |
| **RBAC authorization** | Server checks the authenticated user's roles by bucket/scope/collection and service. | Roles are not inferred from certificates or URI schemes. |

For **standard Capella**, use `couchbases://` and **Cluster Access Credentials** (username/password). For self-managed Server requiring X.509 client authentication, deploy **mTLS** per cluster policy. Each model has its own configuration.

### 1.2. Client-to-Server TLS Differs from Node-to-Node Encryption

Spring Boot communicating with Couchbase service nodes is **client-to-server traffic**. Couchbase nodes communicating internally with each other is **node-to-node traffic**. Enabling TLS in the application **does not automatically configure** node-to-node encryption on the Server. Operations must evaluate both policies when workloads require full-path transport protection.

## 2. Connection Strings and Encrypted Ports

| Environment | Illustrative Connection String | Requirements |
| --- | --- | --- |
| Docker lab on host | `couchbase://127.0.0.1` | Non-TLS, isolated lab only with no real data. |
| App on same Docker Compose network | `couchbase://couchbase` | Uses service DNS; `localhost` inside app container points to itself. |
| Enterprise Server TLS | `couchbases://cb.internal.example` | Node certificates, trusted CA, DNS/SAN, and TLS ports active. |
| Capella public | `couchbases://...` string from **Connect → SDK** | TLS, DNS SRV, Allowed IP, and Cluster Access Credentials. |
| Capella private | Private connection string provided by Capella | Corresponding private DNS/network route and TLS. |

The **s** in `couchbases://` is a critical distinction. **Never use `https://`** as a Couchbase SDK connection string and never downgrade to `couchbase://` to evade certificate errors. With Capella, do not invent hostnames or replace the hostname with an IP from a single DNS lookup.

### 2.1. Common Server Ports

| Service | Non-TLS | TLS |
| --- | ---: | ---: |
| Web Console / Cluster Management | 8091 | 18091 |
| KV / Data Service | 11210 | 11207 |
| SQL++ / Query Service | 8093 | 18093 |
| Search Service | 8094 | 18094 |
| Analytics Service | 8095 | 18095 |

These are only **typical default ports for self-managed Server**. Clusters can customize ports or use additional ones; **Capella** requires using its official connection string and service discovery. Reaching port 18091 **does not prove** 11207 or 18093 are open. The Java SDK bootstraps and fetches node/service topology; subsequent addresses must also have valid routes, ports, and certificates.

### 2.2. Hostnames, NAT, and Alternate Addresses

Under Docker/NAT, a client may bootstrap over an external address while Server advertises bridge/container IPs unreachable by the app. With TLS, hostnames/addresses used by the SDK must also match the certificate on each corresponding node. Check:

1. Where the app runs: host, container, VM, or cloud runtime.
2. Whether the seed hostname and all node addresses discovered by the SDK have valid DNS/routing.
3. Whether firewalls open **all required TLS service ports**, not just management.
4. Whether the cluster defines proper **alternate/external addresses** across NAT; `io.networkResolution` merely selects among configured topology networks.
5. Whether **every node/endpoint certificate** matches the hostname used, not just the bootstrap node's certificate.

Source: [Couchbase Server — Ports](https://docs.couchbase.com/server/current/install/install-ports.html), [Java SDK — Managing Connections](https://docs.couchbase.com/java-sdk/current/howtos/managing-connections.html).

## 3. Certificate Chain, SAN, and Trust Anchors

```mermaid
flowchart TD
    ROOT["Trusted Root CA public certificate"]
    INT["Intermediate CA certificate"]
    NODE["Server certificate with SAN: cb.internal.example"]
    JAVA["JVM/SDK truststore"]
    ROOT -->|"certifies"| INT
    INT -->|"signs"| NODE
    JAVA -->|"trusts exact CA"| ROOT
    JAVA -->|"checks chain + SAN + validity"| NODE
```

A typical TLS handshake follows these steps:

1. Server presents the endpoint/node certificate and necessary intermediate certificates.
2. Java SDK/JVM builds a **chain of trust** to a CA/root trusted by the client.
3. Client verifies signatures, validity dates, certificate usage extensions, and **hostname/SAN** per TLS settings.
4. Once verification succeeds, the TLS session is established; the app authenticates via password or client certificate per the chosen mode.

A **public CA certificate** like `ca.pem` is not confidential, yet its origin and integrity must be verified. **Server private keys** must never be distributed to Java applications. **Client private keys** are used solely for client-certificate auth and must be protected as secrets.

### 3.1. Why Trusting the CA Is Not Enough

A certificate signed by a trusted CA with SAN `old-cb.internal.example` will not validate for endpoint `cb.internal.example`. Or a certificate may contain only DNS SANs while the app connects by an IP absent from SANs. **Disabling hostname verification** is not a fix; fix DNS/endpoints or issue a certificate with the right SANs.

DNS SRV can resolve to multiple Capella nodes. All advertised nodes and addresses in a self-managed cluster must also validate under the same policy. Inspect handshake results **from where the application runs**, not just from an administrator's browser.

### 3.2. Separating CA, Certificates, and Private Keys

| File/Material | Purpose | Sensitivity |
| --- | --- | --- |
| `root-ca.pem` / intermediate public cert | Used by client to trust Server, or by Server to trust client CA | Public; source integrity must be verified. |
| `server.crt` | Server presents certificate containing public key, SAN, and issuer | Public. |
| `server.key` | Server private key | **Secret**, never sent to clients. |
| `client.crt` | Application identity when mTLS is enabled | Public, yet lifecycle must be managed. |
| `client.key` | Client private key matching `client.crt` | **Secret**; never place in images/Git. |
| Truststore/keystore password | Opens the store when needed | **Secret**, separate from Couchbase passwords. |

Exposing only the public CA certificate is not equivalent to leaking the CA signing private key. Conversely, a compromised **CA signing private key** is a severe incident requiring review of every certificate and trust anchor protected by that CA.

### 3.3. Common Reasons TLS Handshakes Fail

| Observed Error | Causes to Check |
| --- | --- |
| `PKIX path building failed` / `certificate_unknown` | Missing trusted CA, missing intermediate chain, bundle not loaded, proxy intercepting certificates. |
| Hostname verification failed | SAN mismatch with seed/node hostname, or connecting by an IP not in SAN. |
| Certificate expired/not yet valid | Certificate validity window or skewed host/node clocks. |
| Protocol/handshake failure | Mismatched scheme/port, incompatible TLS protocol/cipher policy, or mTLS requirement. |
| Connect timeout/refused | DNS, firewall, advertised addresses, service down; **not necessarily a TLS error**. |
| Authentication failure after TLS | Wrong user/password or client certificate not mapped to a valid user. |

**Never install a trust-all `TrustManager`, disable hostname verification, or downgrade to plaintext** to work around these errors. Doing so forfeits server identity verification and opens man-in-the-middle risk.

## 4. Connecting to Couchbase Capella: TLS and Cluster Access Credentials

Capella provisions each Operational Cluster with an appropriate connection string and certificate. **Modern Java SDKs already bundle Capella's standard CA**, so standard setups only need `couchbases://`; you do **not** need to manually download `ca.pem` and add a truststore for every application.

### 4.1. Preparation Workflow

1. Open the **Capella Operational Cluster** for the target environment (**staging/test**, never production by mistake).
2. Open **Connect → SDK** and copy the exact **connection string** provided by Capella. Never construct DNS names manually from bucket or cluster names.
3. Create **Cluster Access Credentials** for the service; this is the SDK data identity, **distinct from your Capella Console login account**.
4. Grant minimal roles on the bucket/scope/collection used by `CouchbaseRepository` or `CouchbaseTemplate`. KV Data Reader/Writer and SQL++ Query Select have separate permission checks.
5. With public connectivity, add the **application host's public egress IPv4** to **Allowed IP Addresses** and wait for the rule to turn **Active**. An admin laptop's IP often differs from a cloud VM's NAT IP or CI runner's IP.
6. Verify the runtime has DNS SRV, network reachability to service nodes, and TLS. With private connectivity, use the **deployed private endpoint and private DNS/routing**.
7. Execute a **read-only** KV/SQL++ check from the runtime itself; never use `Administrator` as a smoke-test account.

### 4.2. Minimal Spring Boot Configuration for Capella

```yaml
# src/main/resources/application.yml - contains no real secrets
spring:
  couchbase:
    connection-string: ${CB_CONNECTION_STRING}
    username: ${CB_APP_USERNAME}
    password: ${CB_APP_PASSWORD}
  data:
    couchbase:
      bucket-name: ${CB_BUCKET_NAME}
```

Environment variables in Capella staging look like:

```text
CB_CONNECTION_STRING=<full couchbases:// string provided by Capella Connect>
CB_APP_USERNAME=<cluster-access-credential-name>
CB_APP_PASSWORD=<secret from vault or secret manager>
CB_BUCKET_NAME=<staging bucket>
```

This is a **configuration template**, not a `.env` file with real secrets to commit. If the SDK already trusts Capella's standard CA, **do not add a custom SSL bundle just to enable TLS**. If using a TLS-inspecting proxy or custom trust setup, understand the exact certificate chain seen by the client, verify organizational policy, and avoid accidentally replacing the standard CA bundle.

### 4.3. Checking DNS SRV from the Application Host

Using the real hostname provided by Capella, strip the scheme and query the record:

```bash
# Replace <host-capella> with the real DNS hostname, without "couchbases://".
dig SRV _couchbases._tcp.<host-capella>
```

On Windows PowerShell:

```powershell
Resolve-DnsName -Type SRV "_couchbases._tcp.<host-capella>"
```

DNS resolution proves only name lookup—**it does not prove** TCP, TLS handshake, or RBAC. Do not require ICMP ping as a prerequisite for a Couchbase SDK connection: cloud firewalls frequently block ICMP while allowing TCP/TLS traffic normally.

### 4.4. When Must You Download the CA Certificate from the Capella UI?

In some non-Java-SDK systems, environments using custom truststores, or separately managed validation pipelines, you may need the X.509 root certificate provided by Capella under **Settings → Security Certificate**. Capella docs explain downloading it as `.txt` and saving it as `.pem`/`.crt` if required by the client.

**Always verify the certificate's origin.** Never trust a CA file received via email or uncontrolled file shares just because its hostname looks right. Also never download the cert and **replace the entire default truststore** without checking what other CAs the application needs.

Source: [Couchbase Java SDK — Managing Connections](https://docs.couchbase.com/java-sdk/current/howtos/managing-connections.html), [Capella Root Certificates](https://docs.couchbase.com/cloud/security/security-certificates.html), [Capella — Connect](https://docs.couchbase.com/cloud/get-started/connect.html), [Troubleshooting Cloud Connections](https://docs.couchbase.com/java-sdk/current/howtos/troubleshooting-cloud-connections.html).

## 5. Self-Managed Enterprise Server: Server-Side TLS Preparation

With a self-managed cluster, **the application cannot enable TLS on the Server** via a property in `application.yml`. The security/platform team must provision certificates and configure **each node/endpoint** according to the cluster network architecture.

### 5.1. Admin Team Provisioning Checklist

1. Define internal hostnames/DNS that clients will use, including **advertised/alternate addresses** across NAT or multiple networks.
2. Provide an approved CA/root trust anchor and node certificate chains. Node certificates have **SANs** matching client-facing hostnames; private keys are protected.
3. Configure root/intermediate/node certificates, TLS services, and encryption levels per your **Server Enterprise version**.
4. Verify ports **18091, 11207, 18093**, and any other services used by apps, with proper firewalls/ACLs. **Never** expose management ports to the open Internet.
5. Check TLS certificates on **every node** after rebalance/failover, not just the bootstrap node.
6. Design a separate **node-to-node encryption** policy; do not assume client TLS encrypts internal cluster traffic.
7. Create an **application user** with least-privilege RBAC; manage users/roles/indexes with separate provisioning or security identities.
8. Record CA fingerprints, expiration schedules, and rotation runbooks; distribute the **public CA** to apps, **never the Server private key**.

**Official docs:** [Configure Server Certificates](https://docs.couchbase.com/server/current/manage/manage-security/configure-server-certificates.html), [Manage Certificates](https://docs.couchbase.com/server/current/manage/manage-security/manage-certificates.html), [Couchbase Server Ports](https://docs.couchbase.com/server/current/install/install-ports.html).

### 5.2. Using a CA in the JVM Truststore

With **Java SDK 3.4+**, if the Server certificate is issued by a CA already trusted by the **JVM truststore**, the SDK normally does not need a separate root certificate via `securityConfig`. For an internal/corporate CA not yet in the truststore, you can:

- Import the CA into a **platform-managed truststore** for the exact JDK/runtime image.
- Configure a **Spring Boot SSL bundle** using the public CA certificate file scoped solely to Couchbase.
- Or, when using the SDK directly, configure `securityConfig.trustCertificate(...)` or an equivalent trust mechanism.

Do not manually hack the global JVM `cacerts` inside uncontrolled container images just for a quick test. If an app has multiple TLS connections, a **named SSL bundle** scoping trust is easier to govern and deploy than modifying the entire JVM truststore.

### 5.3. Obtaining and Verifying the CA File

Operations distributes the public CA file via an approved secret/config channel. Inspect its metadata (**public** certificate only):

```bash
openssl x509 \
  -in /etc/couchbase-certs/ca.pem \
  -noout -subject -issuer -dates -fingerprint -sha256
```

Compare the fingerprint against the value provided by the security/platform team over an **independent channel**. This command merely reports properties of the local file; **printing the fingerprint of a rogue CA does not prove it is legitimate**. Never pass `server.key`, `client.key`, or a CA signing key into debug commands that produce public logs.

## 6. Spring Boot SSL Bundles for Enterprise Server

Spring Boot can attach an **SSL bundle** to the Couchbase client via `spring.couchbase.env.ssl.bundle` on supported versions. Verify compatibility across your project's **Spring Boot BOM**, **Spring Data Couchbase**, and **Java SDK**. The PEM and PKCS12 options below are **mutually exclusive alternatives**—never declare overlapping bundles and rely on precedence.

### 6.1. Trusting a Public CA in PEM Format

Suppose the platform mounts a valid CA file at `/etc/couchbase-certs/ca.pem`:

```yaml
# Example for self-managed Server Enterprise with TLS configured
spring:
  couchbase:
    connection-string: ${CB_CONNECTION_STRING}
    username: ${CB_APP_USERNAME}
    password: ${CB_APP_PASSWORD}
    env:
      ssl:
        enabled: true
        bundle: couchbase-server-trust
  ssl:
    bundle:
      pem:
        couchbase-server-trust:
          truststore:
            certificate: "file:/etc/couchbase-certs/ca.pem"
  data:
    couchbase:
      bucket-name: ${CB_BUCKET_NAME}
```

In this profile, `CB_CONNECTION_STRING` must use a real TLS hostname, e.g., `couchbases://cb.internal.example`. `truststore.certificate` is the **public CA**, **not a client certificate** and never a client private key. The bundle lets the client verify the Server; the app still authenticates to Couchbase with username/password and requires matching RBAC.

For **standard Capella using the SDK's default trusted CA**, do not copy this `spring.ssl.bundle.*` block into the Capella profile without an explicit need. If you do, verify the actual effective trust source after overriding.

### 6.2. PKCS12/JKS Truststore

If the organization distributes a truststore holding the trusted CA:

```yaml
spring:
  ssl:
    bundle:
      jks:
        couchbase-server-trust:
          truststore:
            location: "file:/etc/couchbase-certs/truststore.p12"
            type: PKCS12
            password: ${CB_TRUSTSTORE_PASSWORD}
  couchbase:
    connection-string: ${CB_CONNECTION_STRING}
    username: ${CB_APP_USERNAME}
    password: ${CB_APP_PASSWORD}
    env:
      ssl:
        enabled: true
        bundle: couchbase-server-trust
  data:
    couchbase:
      bucket-name: ${CB_BUCKET_NAME}
```

`CB_TRUSTSTORE_PASSWORD` is the truststore password when required by format/deployment, **distinct** from `CB_APP_PASSWORD`. Never store real passwords in YAML or CI logs. A **truststore** holds public CAs trusted by the client; a **keystore** holds the client's identity/private key when using mTLS. The two are not interchangeable.

### 6.3. Direct Java SDK (Without Spring Boot Auto-Config)

In a standalone Java SDK program, you can configure the CA at connect time:

```java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.ClusterOptions;
import java.nio.file.Path;

// Code sample for a standalone program; credentials supplied by a secret provider.
String connectionString = System.getenv("CB_CONNECTION_STRING");
String username = System.getenv("CB_APP_USERNAME");
String password = System.getenv("CB_APP_PASSWORD");

Cluster cluster = Cluster.connect(
    connectionString,
    ClusterOptions.clusterOptions(username, password)
        .environment(env -> env.securityConfig(security ->
            security.trustCertificate(
                Path.of("/etc/couchbase-certs/ca.pem")
            )
        ))
);
try {
    var bucket = cluster.bucket("training");
    bucket.waitUntilReady(java.time.Duration.ofSeconds(30));
    System.out.println("SDK TLS/KV bootstrap completed");
} finally {
    cluster.disconnect();
}
```

This assumes Server uses a custom CA, `CB_CONNECTION_STRING` starts with `couchbases://`, and the JDK/SDK supports the API. In a **Spring Boot application**, prefer the Boot-managed `Cluster` and SSL bundle instead of calling `Cluster.connect(...)` inside methods. This snippet only verifies bootstrap/bucket readiness; it **does not** prove the user can read a specific key.

**Lifecycle security:** `Cluster` and `ClusterEnvironment` are shared resources; manually created clients must `disconnect` cleanly at shutdown. Never create a new cluster per HTTP request. If managing a custom `ClusterEnvironment`, close it per SDK guidance.

Source: [Spring Boot — Couchbase SSL Bundle](https://docs.spring.io/spring-boot/reference/data/nosql.html), [Spring Boot — SSL Bundles](https://docs.spring.io/spring-boot/reference/features/ssl.html), [Java SDK — Managing Connections](https://docs.couchbase.com/java-sdk/current/howtos/managing-connections.html).

## 7. X.509 Client-Certificate Authentication: Mutual TLS

In **TLS + password**, the client verifies the Server's certificate while Server authenticates the client via username/password. In **X.509 client-certificate authentication**, Server also requests or accepts a **client-presented certificate**, validates its signing CA, maps the certificate to a Couchbase user, and enforces RBAC. This is the basis of what is commonly called **mTLS**.

```mermaid
sequenceDiagram
    participant C as Java SDK / Spring Boot
    participant S as Couchbase Server Enterprise
    C->>S: ClientHello over TLS connection
    S-->>C: Server certificate chain
    Note over C: Verify trusted CA, SAN, expiry
    S-->>C: CertificateRequest (if enabled/required)
    C->>S: Client certificate chain + key proof
    Note over S: Verify CA, expiry, username mapping
    Note over S: Look up user and RBAC by resource/API
    C->>S: KV GET or SQL++ SELECT
    S-->>C: Result / authorization error
```

**Important:** Having a valid client certificate **does not grant Admin privileges**. Couchbase Server extracts a username from the certificate per mapping config, then enforces that user's RBAC. If the certificate maps to a user holding only KV Data Reader on `commerce.orders`, a SQL++ `SELECT` will still be denied due to missing Query Select.

### 7.1. Enabling Server-Side Client-Certificate Handling

Couchbase Server Enterprise exposes modes under **Security → Certificates**; security administrators can choose:

| Mode | Meaning | Impact on Applications |
| --- | --- | --- |
| **Disable** | No client-certificate authentication; clients authenticate via other methods such as password | Apps only need TLS + username/password. |
| **Enable** | Server accepts a client certificate if presented; clients without certificates can still use username/password | Fits controlled migration toward X.509. |
| **Hybrid** | Accepts certificates or username/password for clients; enforces mTLS requirements for node-to-node per Server policy | Requires checking cluster encryption prerequisites and cluster-wide impact. |
| **Mandatory** | Enforces client-certificate authentication and stricter node-to-node requirements | Password-only apps will **fail** once enforced. |

**Never switch directly to Mandatory** on a cluster serving password-only apps. Inventory all SDKs, backup tools, and automations; prepare client identities, CAs, RBAC, canary, rollback, and a change window. Hybrid/Mandatory have `clusterEncryptionLevel` prerequisites; follow exact Server version docs before enabling.

Source: [Enable Client-Certificate Handling](https://docs.couchbase.com/server/current/manage/manage-security/enable-client-certificate-handling.html).

### 7.2. How Does Server Determine the Username from a Certificate?

Couchbase does not trust arbitrary client certificates signed by just any CA. Server requires:

1. Trusting a valid configured **client CA/root**, with an intact chain and unexpired certificate.
2. Receiving a certificate with extensions/usage suitable for **client authentication**.
3. Extracting the **username** from an administrator-configured certificate path—such as `subject.cn`, `san.dns`, `san.email`, or `san.uri`, depending on version and policy.
4. Looking up the matching **Couchbase user** and evaluating that user's roles on the resource/operation.

```text
Client cert: Subject CN = orders-api
              |
              v
Server configured mapping: subject.cn -> "orders-api"
              |
              v
Couchbase user orders-api holds roles:
  data_reader[training:commerce:orders]
  query_select[training:commerce:orders] (if SQL++ is needed)
              |
              v
KV read and SQL++ SELECT allowed within role boundaries
```

Paths, prefixes, delimiters, and external/local user mappings must match your live Server configuration. **Changing CN or SAN in a certificate without updating the mapping breaks authentication** even when the CA is trusted. Server 7.1+ can store multiple root CAs, including CAs dedicated to client-auth; the client CA does not have to be the same CA that signs node certificates.

### 7.3. Preparing Client Identities Safely

The security/platform team issues:

- A new **client private key**, generated inside a secret manager/HSM or approved secure workflow.
- A **Certificate Signing Request (CSR)** and client X.509 certificate with the right identity mapping, `clientAuth` key usage, validity period, and CA.
- The client **certificate chain** (when intermediates exist) and Server trust anchors.
- Least-privilege RBAC on the Couchbase user the certificate maps to.

Store `client.key` in a **read-only secret volume** accessible only to the target process. Never commit private keys, print PEM contents to logs/tickets, or pass Server private keys or CA signing keys to apps. Reading the certificate file alone is not enough: Server must enable client-cert handling and know the identity mapping.

**CA signing and certificate issuance** are PKI administration duties—never place an enterprise CA private key into a developer workspace just to mint test certificates.

## 8. Spring Boot Configuration for X.509 Client Authentication

These examples are **alternatives** to username/password TLS in Section 6 and work only when Couchbase Server Enterprise has certificate handling enabled. **Do not use them by default with Capella** just because Capella uses TLS; Capella typically uses Cluster Access Credentials for the Java SDK.

### 8.1. PEM Client Certificate + Private Key

Suppose the platform mounts:

```text
/etc/couchbase-certs/
  server-ca.pem                 # Public CA for SDK to trust Server
/run/secrets/couchbase-client/
  client-chain.pem              # Public client certificate chain
  client.key                    # Client private key - SECRET
```

Configuration:

```yaml
spring:
  couchbase:
    connection-string: ${CB_CONNECTION_STRING}
    env:
      ssl:
        enabled: true
        bundle: couchbase-server-trust
    authentication:
      pem:
        certificates: "file:/run/secrets/couchbase-client/client-chain.pem"
        private-key: "file:/run/secrets/couchbase-client/client.key"
  ssl:
    bundle:
      pem:
        couchbase-server-trust:
          truststore:
            certificate: "file:/etc/couchbase-certs/server-ca.pem"
  data:
    couchbase:
      bucket-name: ${CB_BUCKET_NAME}
```

**Legend:**

- `spring.couchbase.authentication.pem.certificates` is the certificate/chain for **Server to authenticate the client**.
- `spring.couchbase.authentication.pem.private-key` is the **client's own private key**.
- `spring.ssl.bundle.pem.*.truststore.certificate` is the **public CA for the client to verify the Server**.
- `CB_CONNECTION_STRING` must point to the **TLS** endpoint of the self-managed cluster, usually starting with `couchbases://`.
- Do not simultaneously declare `spring.couchbase.username/password` in this **pure client-certificate auth** example; pick the single method matching Server policy and Boot/SDK versions.

**Never swap `client.key` and `server-ca.pem`.** A private key does not belong in `truststore.certificate`; a public CA certificate cannot serve as `authentication.pem.private-key`. TLS trust and client identity are two distinct cryptographic roles.

### 8.2. PKCS12/JKS Client Identity

If the platform supplies a Java keystore containing the **client certificate and private key**:

```yaml
spring:
  couchbase:
    connection-string: ${CB_CONNECTION_STRING}
    env:
      ssl:
        enabled: true
        bundle: couchbase-server-trust
    authentication:
      jks:
        location: "file:/run/secrets/couchbase-client/client-identity.p12"
        password: ${CB_CLIENT_KEYSTORE_PASSWORD}
  ssl:
    bundle:
      pem:
        couchbase-server-trust:
          truststore:
            certificate: "file:/etc/couchbase-certs/server-ca.pem"
  data:
    couchbase:
      bucket-name: ${CB_BUCKET_NAME}
```

`CB_CLIENT_KEYSTORE_PASSWORD` protects the client keystore, **not a Couchbase user password**. If the Server CA is already in the JVM truststore or the platform supplies a separate truststore, adapt the SSL bundle section accordingly. Never assume a client identity keystore also holds every CA needed to verify the Server.

**Verify the format/alias/chain** of `.p12` for your Java/Spring Boot versions. If a private key leaks, rotate both **keypair + certificate**, not merely the keystore password.

### 8.3. Java SDK `CertificateAuthenticator`

The Java SDK provides `CertificateAuthenticator` for client-certificate auth. In an SDK app **managing its own `Cluster`** (outside Spring Boot auto-config), you can do:

```java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.ClusterOptions;
import com.couchbase.client.java.env.ClusterEnvironment;
import com.couchbase.client.java.auth.CertificateAuthenticator;
import java.nio.file.Path;
import java.security.KeyStore;

// Assumes a KeyStore containing client certificate + private key,
// loaded securely from a secret volume. loadClientKeyStore() is an
// application helper, not a built-in Java SDK API.
KeyStore clientKeyStore = loadClientKeyStore();
char[] keyStorePassword = readSecretFromProvider();

var authenticator = CertificateAuthenticator.fromKeyStore(
    clientKeyStore,
    new String(keyStorePassword)
);

Cluster cluster = Cluster.connect(
    System.getenv("CB_CONNECTION_STRING"),
    ClusterOptions.clusterOptions(authenticator)
        .environment(env -> env.securityConfig(
            security -> security.trustCertificate(
                Path.of("/etc/couchbase-certs/server-ca.pem")
            )
        ))
);

try {
    var bucket = cluster.bucket("training");
    bucket.waitUntilReady(java.time.Duration.ofSeconds(30));
    // Run read-only KV using the provisioned X.509 identity.
} finally {
    cluster.disconnect();
    java.util.Arrays.fill(keyStorePassword, '\0');
}
```

**This is an illustrative snippet**, not a complete Java file: `loadClientKeyStore()` and `readSecretFromProvider()` must be implemented by your project. Do not use `new String(...)` assuming secrets are wiped from memory afterward; `String` is immutable and persists until GC. In production, prefer version-appropriate auth/keystore APIs and Spring Boot-managed lifecycles instead of creating clusters per request.

### 8.4. Certificate Required Mode and Migrating from Passwords

With Server in **Enable** mode, you can deploy a canary using client certificates while other apps keep using passwords if policy permits. Under **Mandatory**, password-only apps are rejected. Recommended sequence:

1. Provision client users, certificate chains, and trust.
2. Set Enable in staging; smoke-test both password and Cert paths per migration plan.
3. Roll out client-certificate auth across each supported workload and batch/backup tool.
4. Verify user mapping + RBAC and all service endpoints.
5. Consider Mandatory only once every client is ready and Server rollback procedures exist.

The decisive check is **proving RBAC for the certificate-mapped identity**, not merely seeing the handshake succeed. If a certificate accidentally maps to an overly privileged user, that is a security design bug even when TLS succeeds.

Source: [Java SDK — Authentication](https://docs.couchbase.com/java-sdk/current/howtos/sdk-authentication.html), [Configure Client Certificates](https://docs.couchbase.com/server/current/manage/manage-security/configure-client-certificates.html), [Enable Client-Certificate Handling](https://docs.couchbase.com/server/current/manage/manage-security/enable-client-certificate-handling.html), [Spring Boot — Couchbase](https://docs.spring.io/spring-boot/reference/data/nosql.html).

## 9. Verifying Certificates and TLS Handshakes Safely

The hard part of TLS is proving the **exact endpoint** is verified by the **exact CA**, not merely that a TCP port is open. Run the commands below only against certificates/hostnames of an **authorized lab or staging cluster**.

### 9.1. Inspecting Public Certificate Metadata

If the platform supplies a public CA file:

```bash
openssl x509 \
  -in /etc/couchbase-certs/ca.pem \
  -noout -subject -issuer -dates -fingerprint -sha256
```

Compare the SHA-256 fingerprint against the record **provided by the security/platform team over another trusted channel**. Computing a fingerprint from an unverified file alone does not prove it is the real CA. Check `notBefore`, `notAfter`, and issuer; never print private keys to "inspect certificates".

### 9.2. Checking an HTTPS Endpoint with OpenSSL

For **self-managed Enterprise Server** with TLS on management port 18091, you can run:

```bash
# Checks only the admin HTTPS endpoint; does not replace KV/Query SDK smoke tests.
openssl s_client \
  -connect cb.internal.example:18091 \
  -servername cb.internal.example \
  -verify_hostname cb.internal.example \
  -CAfile /etc/couchbase-certs/ca.pem \
  -verify_return_error
```

- `-connect` selects the target host/port; `-servername` sends SNI.
- `-verify_hostname` checks the hostname against the certificate.
- `-CAfile` specifies the trusted public CA; `-verify_return_error` ensures validation failures fail the check.
- Inspect the certificate chain and `Verify return code`. **Never use `-verify 0` or verification-skipping flags** to declare PASS.

This verifies **one HTTPS endpoint** (typically management) and does not prove the Java SDK succeeds with TLS/CA when reaching **KV 11207** or **Query 18093**. The SDK must still pass smoke tests against real services. For Capella, **never** extrapolate self-managed ports to probe 18091; follow Capella's official connection guidance.

### 9.3. Inspecting a JKS/PKCS12 Truststore

For a platform-supplied truststore, list metadata:

```bash
keytool -list \
  -keystore /etc/couchbase-certs/truststore.p12 \
  -storetype PKCS12
```

`keytool` prompts for a password if the store is protected; never pass `-storepass <secret>` directly into shell history/process listings on shared hosts. This lists aliases/entries and **does not prove** the Java SDK uses the certificate chain properly at runtime. Also verify the SSL bundle name, mount path, process identity, and redacted effective configuration.

### 9.4. Differences Between TLS Errors and Application Errors

| Check | What PASS Proves | What It Does Not Prove |
| --- | --- | --- |
| `nc -vz host 11207` / TCP port check | Network path to one listener. | TLS, certificates, credentials, buckets. |
| `openssl s_client` with CA + hostname | Trust/handshake on the **probed endpoint**. | Other KV/SQL++ service endpoints. |
| `bucket.waitUntilReady` with `couchbases://` | SDK bootstrapped and bucket reached configured readiness. | Key read permission, seeded data, indexes/Query Service. |
| SDK `collection.get(id)` | Real KV read on collection using app identity. | SQL++ permissions or other business ops. |
| SDK `SELECT ... USE KEYS` | Query Service and key-based Query Select without secondary index. | Derived queries by status/index or transaction permissions. |
| Spring `CouchbaseRepository.findByStatus` | Real framework query and compatible index/metadata. | Other DDL/transaction roles. |

**Never print full exception contexts containing hostnames/URIs/credentials to public channels.** TLS debugging may need select certificate metadata, yet check allowed log contents, sensitivity, and retention windows.

## 10. Spring Boot Integration Test Confirming TLS + Data Access

A self-contained test is stronger than a lone ping because it exercises **real Spring Boot configuration, the Java SDK, and data reads**. The test below is **read-only**, targeting a dedicated test cluster/credential; provision data and permissions beforehand.

### 10.1. Configuring a Profile for TLS Integration Tests

Create `src/test/resources/application-tls-test.yml` in **your practice project**:

```yaml
spring:
  config:
    activate:
      on-profile: tls-test
  couchbase:
    connection-string: ${CB_IT_CONNECTION_STRING}
    username: ${CB_IT_USERNAME}
    password: ${CB_IT_PASSWORD}
  data:
    couchbase:
      bucket-name: ${CB_IT_BUCKET_NAME}
```

**Never commit real values** for `CB_IT_PASSWORD`; use placeholders only. If tests target a self-managed internal CA, add the corresponding SSL bundle config to the test profile and mount the CA via a trusted path. If testing standard Capella, no custom truststore is required.

### 10.2. Preparing Fixtures and Account

A provisioner/admin (**not the runtime account**) creates in the test environment:

```text
Bucket:      it_tls
Scope:       commerce
Collection:  orders
Document ID: order::tls-test-001
Body JSON:   {"type":"order","status":"NEW","total":120000}
```

The test user holds **Data Reader** on `it_tls.commerce.orders`, plus **Query Select** if testing SQL++ afterward. Do not grant Admin or index DDL roles to the test runtime just for a smoke check. Using a dedicated bucket named `it_tls` is an **extra guard**, not a substitute for network/RBAC controls blocking CI from production.

### 10.3. JUnit + Spring Boot: TLS and Read-Only KV

```java
package com.example.orders;

import com.couchbase.client.java.Cluster;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;

import java.time.Duration;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

@SpringBootTest
@ActiveProfiles("tls-test")
class CouchbaseTlsIT {

    private static final String SEED_ID = "order::tls-test-001";

    @Autowired
    Cluster cluster;

    @Value("${spring.couchbase.connection-string}")
    String connectionString;

    @Value("${spring.data.couchbase.bucket-name}")
    String bucketName;

    @Test
    void connectsOverTlsAndReadsSeed() {
        assertTrue(connectionString.startsWith("couchbases://"),
                "TLS must be enabled in this test profile");
        assertEquals("it_tls", bucketName,
                "Refuse to test against an unexpected bucket");

        var bucket = cluster.bucket(bucketName);
        bucket.waitUntilReady(Duration.ofSeconds(30));
        var orders = bucket.scope("commerce").collection("orders");

        var result = orders.get(SEED_ID);
        assertEquals(
            "NEW",
            result.contentAsObject().getString("status")
        );
    }
}
```

This test requires Spring Boot main configuration, `spring-boot-starter-data-couchbase`, and JUnit Jupiter (`spring-boot-starter-test`). **It does not execute inside this Markdown lesson**; learners place it in their own app and run it against a test environment.

**Important:** This test assumes Spring Boot's active TLS config comes from properties; if the project overrides `Cluster` via a custom bean or `@ServiceConnection`, checking the property string alone is **not enough** to prove the client uses it. Verify effective connection details, the handshake, and real services. A `DocumentNotFoundException` may indicate an unseeded key rather than a TLS error.

### 10.4. JUnit: Adding Index-Free SQL++

If the app uses SQL++ repository queries, add this method **inside the same `CouchbaseTlsIT` class**:

```java
@Test
void queryServiceAlsoWorksOverTls() {
    assertEquals("it_tls", bucketName);
    var result = cluster.query(
        "SELECT META(o).id AS docId, o.status " +
        "FROM `it_tls`.`commerce`.`orders` AS o USE KEYS $id",
        com.couchbase.client.java.query.QueryOptions.queryOptions()
            .parameters(
                com.couchbase.client.java.json.JsonObject.create()
                    .put("id", "order::tls-test-001")
            )
    );
    var rows = result.rowsAsObject();
    assertEquals(1, rows.size());
    assertEquals("order::tls-test-001",
                 rows.get(0).getString("docId"));
}
```

`USE KEYS` needs no secondary index, making this a clean test of **Query connectivity + Query Select**. Afterward, separately verify `WHERE status = "NEW"`, `system:indexes`/`EXPLAIN`, and Spring Data `_class` metadata if derived repository queries exist. TLS succeeding does not guarantee `findByStatus` will work when indexes are unavailable.

### 10.5. Running Tests and Interpreting Results

In a project with the Gradle wrapper:

```bash
./gradlew test --tests "com.example.orders.CouchbaseTlsIT"
```

On Windows use `gradlew.bat`. Supply `CB_IT_*` exclusively through the CI secret store targeting an isolated test environment. Never pass passwords in `--args` or debug logs. A **PASS** on these two methods confirms only the tested KV and Query paths—it does **not** prove transactions, Index DDL, every service, or certificates on future nodes.

## 11. Diagnosing TLS by Layer Instead of Guessing from One Error Message

```mermaid
flowchart TD
    A["Start: app has connection error"]
    B{"DNS/TCP to node/port?"}
    C["Fix routing, firewall, alternate addresses"]
    D{"TLS handshake + trust + SAN?"}
    E["Fix CA, certificate chain, hostname"]
    F{"Authentication valid?"}
    G["Check password or client cert mapping"]
    H{"RBAC/resource/API valid?"}
    I["Check Data/Query roles, bucket/collection"]
    J["Run KV and SQL++ smoke tests"]
    A --> B
    B -->|No| C
    B -->|Yes| D
    D -->|No| E
    D -->|Yes| F
    F -->|No| G
    F -->|Yes| H
    H -->|No| I
    H -->|Yes| J
```

| Symptom | First Suspect | Verification Step |
| --- | --- | --- |
| `UnknownHostException` or missing SRV | DNS/wrong hostname, invalid Capella endpoint | Resolve DNS from app runtime; re-copy connection string from Connect → SDK. |
| TCP 18091 reachable yet SDK KV times out | Port 11207/advertised address unreachable | Check topology, firewalls, and post-bootstrap alternate addresses. |
| `PKIX path building failed` | Wrong CA/JVM truststore/SSL bundle or incomplete chain | Inspect issuer and trust chain; verify trusted CA source; never trust-all. |
| Certificate SAN mismatch | Wrong hostname/IP or unaligned node cert | Fix DNS/SAN/cert and advertised addresses; never disable hostname verification. |
| Certificate expired | Node or client cert past `notAfter` | Rotate certificate/keypair per runbook; sync clocks. |
| Handshake fails after enabling Mandatory | Client lacks valid cert/private key or bad mapping | Check X.509 policy and client identity; roll back via approved procedure. |
| Password authentication fails yet TLS PASSES | Wrong user/password or wrong cluster account | Check runtime secret, Capella Cluster Access Credentials/Server user. |
| Client certificate TLS PASSES yet 403 | Certificate mapped user, yet lacks roles | Check user mapping and direct/inherited RBAC per collection. |
| Capella unreachable despite valid certificate | Public egress IP not allowlisted, DNS SRV/proxy/firewall | Check Active allowed IPs and networking from the runtime itself. |
| KV GET PASSES, SQL++ fails | Query Service/RBAC/port 18093, or missing index for WHERE | Check Query Select and query plan; do not assume TLS failure. |
| JUnit GET fails with missing key | Fixture missing, TTL expired, wrong collection | Seed fixture in test cluster; keep TLS config intact. |
| Client A works, Client B fails after CA rotation | B has not rolled out new CA trust or uses a different JDK/store | Compare store versions, cert chains, roots/intermediates, and deployments. |

### 11.1. Do Not Turn TLS Debugging into a New Leak

Java/JVM offers TLS debug flags like `javax.net.debug=ssl,handshake`, yet output is verbose and can expose certificate chains and internal infrastructure metadata. If required, enable it only in an **isolated, time-boxed environment**, restrict log access, and redact before sharing. Never enable it by default in production or dump environments/passwords alongside it.

**Reading errors accurately:** `TLS/PKIX` sits at handshake/trust; `AuthenticationFailure` points to identity; `Authorization/403` points to permissions; `DocumentNotFound` points to keys; `No index available` points to indexing/querying. Each requires a different fix. Changing a password cannot fix a SAN mismatch; granting admin cannot build a trust chain.

## 12. Managing and Rotating Certificates

Certificates carry `notBefore`/`notAfter`, issuer, subject/SAN, serial number, and public key. They can expire, require CA changes, or need revocation upon private key exposure. Solid TLS operations require a **certificate inventory**, expiration alerts, and change procedures that avoid breaking every client simultaneously.

### 12.1. Two Distinct Types of Changes

| Change Type | What Changes? | Impact on Apps |
| --- | --- | --- |
| **Renew/rotate node certificate**, same CA | Public cert, private key, and validity of a node | CA trust can stay unchanged; still check SAN, chain, and node/SDK reconnects. |
| **CA rotation** | Trust anchor/chain signing Server certs changes | Clients must trust the new CA **before** needing to verify new certs, via an approved overlap plan. |
| **Client certificate renewal** | New client keypair + X.509 cert | App gets new client identity; Server still maps the user and trusts the signing CA. |
| **Client CA rotation** | CA used by Server to verify client certs changes | Server must hold the right trust root and clients rotate certs in order. |
| **Certificate/private key compromise** | Old key/CA can no longer be trusted | Incident response, rapid revoke/replace; **never** keep a risky overlap just to avoid downtime. |

### 12.2. Standard Server CA Rotation Workflow

```mermaid
flowchart TD
    INVENTORY["Inventory certs, SANs, CAs, nodes, SDKs, clients"]
    NEW["Prepare new CA and node certificates"]
    TRUST["Roll out client trust: old CA + new CA (if policy allows)"]
    CANARY["Canary trust + TLS, KV, Query"]
    SWITCH["Switch Server/node certs to new CA"]
    VERIFY["Verify all nodes/services and workloads"]
    RETIRE["Remove old CA once no dependencies remain"]
    INVENTORY --> NEW --> TRUST --> CANARY --> SWITCH --> VERIFY --> RETIRE
```

Controlled sequence:

1. **Inventory** all Couchbase nodes and endpoints, SDK/JDK versions, truststores, certificate SANs, service accounts, batch jobs, and expiry dates. Record owners and change dates.
2. **Issue new CA/certs** via approved PKI procedures, with fresh private keys and accurate node SANs; check root/intermediate chains and node-to-node encryption requirements.
3. During **routine rotation** (old CA still trusted), configure clients to trust **both old and new CAs** across a planned overlap window; roll out trust material to all Java runtimes and batch jobs. With custom SSL bundles/truststores, build the bundle with the exact approved CA set.
4. **Canary:** connect using the new trust against the current cluster and test TLS, KV, and SQL++. Canary must match production JDK/runtime image versions.
5. **Switch node certificates** following Couchbase Server procedures, verifying cluster health and all TLS ports; account for brief staggered states while multiple nodes swap certs.
6. **Post-switch verification:** zero PKIX/SAN errors, and Key-Value, Query, and Search (if used) all healthy; check long-running clients and batch jobs.
7. **Remove old CA** from truststores once the overlap window ends and no certificate depends on it; archive change records, fingerprints/expirations, and audit logs.

**Constraint:** Overlap is only valid while the old CA **remains trusted**. If a CA signing private key or Server private key is suspected compromised, switch to **incident response**, revoking immediately or isolating systems even with downtime. Never keep trusting a compromised CA just to keep dashboards green.

### 12.3. Rotating Client Certificates Independently of Server Trust

When a self-managed cluster uses mTLS:

1. Generate a **new client keypair**, never reusing the old private key; store it in a controlled secret provider/HSM.
2. Issue a new X.509 certificate with issuer/chain, `clientAuth` usage, and Server-supported identity mapping.
3. Update `client-chain.pem`, `client.key`, or `client-identity.p12` secret files on **canary** first, never all of production at once.
4. Verify Server accepts the certificate and **maps to the exact Couchbase user**; test KV/SQL++ under that user's RBAC.
5. Roll out pods, batch jobs, and connection pools. Ensure **connections are recreated/restarted** properly—never assume the SDK immediately reloads a private key off disk.
6. Revoke old certificates/keys and remove access to old secret versions once all consumers have migrated; record audit trail.

**Client certificate rotation does not replace Server CA rotation.** If client keys are signed by a dedicated client-auth CA, the platform team must verify **Server's trust in the client CA**, not merely the Java app's truststore for Server.

### 12.4. Certificate and Secret Distribution

One clean mount layout:

```text
/etc/couchbase-certs/
  server-ca.pem                 # Public trust material
/run/secrets/couchbase-client/
  client-chain.pem              # Public client identity
  client.key                    # Secret private key
```

In Kubernetes/secret managers:

- Grant read access to the private key solely to workloads that need it, never every pod/service account in the namespace.
- Use read-only volumes, strict filesystem permissions, and platform encryption at rest.
- Never commit Kubernetes Secret manifests containing base64 `data:` with real keys to Git: **base64 is not encryption**.
- Never put private keys into Docker `ARG`, build-time `ENV`, image layers, stdout, or `docker compose config`.
- Control logs, heap dumps, and core dumps, and never expose sensitive config properties via Actuator endpoints.

**An updated Secret file on disk does not mean a live Java SDK switches TLS identity automatically.** Pair updates with rollouts/reconnections and measured smoke tests. For long-lived transactions or batch jobs, handle graceful shutdown requirements.

Source: [Couchbase Server — Certificate Rotation](https://docs.couchbase.com/server/current/manage/manage-security/rotate-server-certificates.html), [Configure Server Certificates](https://docs.couchbase.com/server/current/manage/manage-security/configure-server-certificates.html), [Kubernetes Secrets](https://kubernetes.io/docs/concepts/configuration/secret/).

## 13. Defining GO/NO-GO Criteria Before Enabling TLS or mTLS

| Gate | Item | PASS Evidence |
| --- | --- | --- |
| **T0 — Right System** | Server/Capella version/edition, cluster, workload, and environment known | Deployment contract exists; tests cannot target production. |
| **T1 — Connectivity** | DNS, TCP, firewall/allowlists to all required service nodes | Connected from **app runtime**, not only an admin workstation. |
| **T2 — Trust** | Verified CA origin, complete chain, SAN/hostname match, unexpired cert | Real handshake verification; no skipped certificate checks. |
| **T3 — Authentication** | Password or client X.509 identity aligned with Server policy | Client authenticated as the **exact application identity**. |
| **T4 — RBAC** | User holds exact KV/SQL++ roles on target keyspace | Read-only KV GET/SQL++ SELECT pass; negative tests deny out-of-scope access. |
| **T5 — Application** | Spring Boot env/SSL bundle/mount paths valid, SDK properly configured | Smoke tests PASS from the target app process/container. |
| **T6 — Operations** | Certificate expiry, alerts, rotation/rollback/runbooks, and owners | Canary, consumer inventory, and tested cert replacement path exist. |

**GO for TLS + password:** T0–T6 PASS, no client private key if Server does not require it, and no admin account in the app. **GO for X.509 mTLS:** additionally verified certificate handling mode, client cert/key, Server CA trust, username extraction/mapping, and mapped user RBAC. **NO-GO** if trust-all is needed, certificates have wrong SANs, client keys live in Git, or workloads risk breaking silently upon switching Server to Mandatory.

### 13.1. Startup, Readiness, and Liveness Differ

In Kubernetes or load-balanced environments:

- **Startup probe:** gives the app enough time to initialize the SDK and beans before health checks judge it.
- **Readiness probe:** indicates an instance is ready to serve Couchbase/TLS-dependent traffic per minimal defined criteria. Never run a heavy SQL++ query continuously inside it.
- **Liveness probe:** checks the process is alive; avoid coupling it rigidly to every transient database hiccup to prevent restart storms.
- **Integration preflight:** deeply validates gates T0–T6, scopes/collections, roles, fixtures, and indexes prior to deployment/test suites.

A Spring Boot Couchbase health indicator may report connection status at one level yet **does not automatically prove** SANs, roles, indexes, query metadata, or CA rotation safety. Verify against your exact Boot/Actuator versions and run real tests.

### 13.2. Evidence That Must Never Count as PASS

- `docker ps` shows the Couchbase container `Up`, while Server has no TLS configured.
- HTTPS Web Console works on 18091, yet the app still uses `couchbase://` and KV 11210.
- `openssl s_client` connects while **skipping certificate verification**.
- Java SDK `waitUntilReady` succeeds as Administrator while runtime uses a different user.
- `ping` reaches one node while other nodes/query endpoints carry invalid certificates.
- `findById` succeeds while `findByStatus` lacks Query Select or Index Service; those are two separate capabilities.

## 14. Scenario Exercises with Answers

### Exercise 1 — TLS Does Not Mean mTLS

A Java app connects to Capella with `couchbases://` and username/password. An engineer claims "having the `s` means Server also authenticates the app via a client certificate." Is that true?

**Answer:** False. `couchbases://` denotes a TLS connection; the Java SDK verifies the Server's certificate and the app authenticates via **Cluster Access Credentials**. Client-side certificate authentication (mTLS) exists only when Server requests/accepts a **client X.509 certificate** and the client presents a valid cert/key pair.

### Exercise 2 — Valid CA, Wrong SAN

The app connects to `couchbases://10.10.0.5`. The node certificate is signed by a trusted corporate CA yet lists only SAN `cb.internal.example`. May we disable hostname verification so it runs?

**Answer:** No. Use the DNS hostname matching the SAN, or provision certificates/node advertised addresses matching the endpoints used. Disabling hostname verification weakens server identity assurance; a trusted CA does not make arbitrary IPs match.

### Exercise 3 — TLS Web Console Works, KV Still Times Out

Port 18091 to Enterprise Server is reachable and HTTPS Web Console opens. `bucket.waitUntilReady` still times out when the app uses `couchbases://`. Where do you investigate?

**Answer:** Check port 11207 for KV, Server-advertised node addresses, firewalls/NAT/alternate addresses, DNS, and per-node certificates. Web Console reachability does not prove the full service topology is reachable.

### Exercise 4 — Does Capella Need a Downloaded CA File?

A modern Java SDK app connects to Capella via the standard `couchbases://` connection string. The team plans to manually download the CA and replace the JVM truststore across every pod. Is this mandatory?

**Answer:** Usually **no**, because the SDK already bundles Capella's standard CAs. Add custom trust material only for genuine requirements or special environments/SDKs, ensuring you do not drop default trusted CAs. Fetch the CA from the exact cluster in Capella Console.

### Exercise 5 — Signed Client Certificate Still Rejected

A certificate has a valid chain from a Server-trusted client CA, yet the Java SDK fails authentication. The certificate has `CN=svc-order-api`, whereas Server username mapping and the real user expect `orders-api`. What do you do?

**Answer:** Inspect client-certificate handling mode, username extraction path/prefix/delimiter, mapped identity, real user's roles, and expiry/key-usage constraints. Reissue the certificate with the policy-compliant identity or update the approved mapping. Never grant Admin to bypass errors.

### Exercise 6 — Do Truststore and Keystore Differ?

Someone puts `client.key` (private key) into `spring.ssl.bundle.pem.*.truststore.certificate` and public `server-ca.pem` into `spring.couchbase.authentication.pem.private-key`. Can this work?

**Answer:** No. The **truststore** holds public trust anchors so the client can verify the Server. The **client private key** proves application identity alongside the **client certificate** in mTLS. Swapping them prevents a valid handshake.

### Exercise 7 — Will Rotating the Password Fix a PKIX Error?

After updating the base JDK image, CI fails with `PKIX path building failed`. The team suspects the Couchbase user password expired and plans to rotate it. Is that conclusion justified?

**Answer:** Not yet. PKIX signals a **certificate chain/trust** check failure; the new JDK image may carry a different truststore. Inspect root/intermediate certificates, SSL bundles, hostnames, TLS-inspecting proxies, and SDK/JDK versions. Only investigate passwords once TLS succeeds and actual authentication errors appear.

### Exercise 8 — Switching Server to Mandatory

An Enterprise Server cluster currently uses password authentication. An admin plans to switch client certificates to **Mandatory** immediately during peak hours to boost security. What are the risks?

**Answer:** Password-only apps will be rejected; node-to-node security policies also impose requirements. Inventory all clients/batch tools, issue client certs/keys, verify CAs, username mappings, RBAC, and canary in staging; roll out before enforcing Mandatory, with rollback plans and a change window.

### Exercise 9 — Order of CA Rotation

Operations switches Server certificates to ones signed exclusively by the new CA **first**, planning to update app truststores afterward. What happens?

**Answer:** Apps trusting only the old CA fail TLS handshakes. In **routine rotation**, deploy client trust for both new and old CAs in a controlled overlap, canary, switch Server certificates, verify, and only then retire the old CA. If the old CA was compromised, handle urgently without prolonging an unsafe overlap.

### Exercise 10 — TLS Succeeds, Repository Query Gets 403

`findById` reads orders over KV/TLS, yet `findByStatus` fails with missing permissions. Should we configure a different client certificate or turn off TLS?

**Answer:** No. This is likely a **Query Select** permission issue or a SQL++ query touching another collection; inspect the exact user's roles and generated query. If the error reports no index, check Index Service/DDL provisioning. Transport encryption, RBAC, and indexes are three independent layers.

### Exercise 11 — Negative Certificate Test

A test uses a bogus CA yet enables trust-all and then concludes the app can fail over safely to any node. What is wrong?

**Answer:** The test disabled the very security property under test. A valid negative TLS test confirms that an **untrusted CA** or **wrong hostname** causes verification failure under normal secure settings. Run only on an isolated test cluster; never accept bypassed validation.

### Exercise 12 — Client Private Key Committed to Git

`orders-api`'s `client.key` appeared in Git history even though the latest commit deletes the file. Is deleting it from HEAD enough?

**Answer:** No. Treat the private key as compromised: revoke/replace the client identity per PKI/Server policy, generate a new keypair, update secrets and roll out, audit access, and remediate Git history/logs/registries per procedure. Never assume a private key is safe merely because HEAD no longer contains it.

## 15. Acceptance Checklist for TLS Connections and Certificate Authentication

### 15.1. Environment and Networking

- [ ] Confirmed **Server Enterprise/Capella** version/edition supporting TLS/mTLS.
- [ ] Connection string uses `couchbases://` when TLS is required; never uses `https://` or downgrades to plaintext.
- [ ] App runtime has DNS/routing/TCP to **all required nodes/services**, not only bootstrap/Web Console.
- [ ] Docker/NAT, alternate addresses, and SANs/hostnames align across multi-network clusters.
- [ ] Capella uses the endpoint from Connect → SDK, with accurate public egress IP allowlist or private connectivity.

### 15.2. Certificates and Trust

- [ ] Public CA/trust material obtained from a **trusted source**, with fingerprints verified independently.
- [ ] Complete certificate chain, unexpired dates, matching SAN/hostname, and synchronized system clocks.
- [ ] Spring Boot SSL bundle/JVM truststore matches requirements, without unintentionally overlapping PEM and PKCS12.
- [ ] For standard Capella with a supported Java SDK, no unnecessary custom CA overrides added.
- [ ] No trust-all, disabled hostname verification, skipped cert checks, or plaintext fallbacks hiding errors.
- [ ] Server private key and CA private signing key never appear in app environments, images, or repositories.

### 15.3. Authentication and RBAC

- [ ] Clearly selected **TLS + username/password** or **X.509 client-certificate authentication** per Server policy.
- [ ] If using client X.509, verified Enable/Hybrid/Mandatory mode, Server client-CA trust, and `clientAuth` usage.
- [ ] Certificate identity maps to the exact Couchbase user, with sufficient KV/SQL++ roles per collection.
- [ ] Client private keys come from a secret manager/read-only volume with minimal permissions, never committed to Git.
- [ ] Runtime user does not use Administrator and holds no Index/Schema/User Admin roles when only CRUD/query is needed.
- [ ] TTL/CAS/transaction/reactive operations have appropriate roles; TLS is never mistaken for data privileges.

### 15.4. Testing and Operations

- [ ] Read-only KV smoke test PASSES with the exact runtime credentials.
- [ ] SQL++ `SELECT ... USE KEYS` PASSES if the service uses SQL++; indexes checked separately for attribute queries.
- [ ] Negative TLS tests (wrong CA/wrong SAN) are not bypassed by trust-all `TrustManager`s.
- [ ] Certificate chain/node/expiry and credential consumer inventories exist; expiry alerts are configured.
- [ ] Runbooks/canaries exist for certificate/CA rotation and client key rotation; connection rollouts are verified.
- [ ] Private key/CA compromise procedures prioritize security revocation; compromised CAs are never kept to avoid downtime.
- [ ] CI/logs/Actuator never expose passwords, private keys, full environments, or sensitive document payloads.

**GO:** App connects to the right cluster over verified TLS, with clear client identity, scoped RBAC, and matching KV/SQL++ smoke test evidence. **NO-GO:** Wrong certificate SAN requires disabling verification, keys reside in Git, runtime uses Admin, or client certificates cannot be tracked before switching Server to Mandatory.

## 16. Official References

1. [Couchbase Java SDK — Managing Connections and Secure Connections](https://docs.couchbase.com/java-sdk/current/howtos/managing-connections.html).
2. [Couchbase Java SDK — Certificate Authentication](https://docs.couchbase.com/java-sdk/current/howtos/sdk-authentication.html).
3. [Couchbase Java SDK — Client Settings and TLS Certificates](https://docs.couchbase.com/java-sdk/current/ref/client-settings.html).
4. [Couchbase Java SDK — Troubleshooting Cloud Connections](https://docs.couchbase.com/java-sdk/current/howtos/troubleshooting-cloud-connections.html).
5. [Couchbase Server — Certificates](https://docs.couchbase.com/server/current/learn/security/certificates.html).
6. [Couchbase Server — Configure Server Certificates](https://docs.couchbase.com/server/current/manage/manage-security/configure-server-certificates.html).
7. [Couchbase Server — Configure Client Certificates](https://docs.couchbase.com/server/current/manage/manage-security/configure-client-certificates.html).
8. [Couchbase Server — Enable Client-Certificate Handling](https://docs.couchbase.com/server/current/manage/manage-security/enable-client-certificate-handling.html).
9. [Couchbase Server — Certificate Rotation](https://docs.couchbase.com/server/current/manage/manage-security/rotate-server-certificates.html).
10. [Couchbase Server — Required Ports](https://docs.couchbase.com/server/current/install/install-ports.html).
11. [Couchbase Capella — Connect to Your Cluster](https://docs.couchbase.com/cloud/get-started/connect.html).
12. [Couchbase Capella — Root Certificates](https://docs.couchbase.com/cloud/security/security-certificates.html).
13. [Couchbase Capella — Allowed IP Addresses](https://docs.couchbase.com/cloud/clusters/allow-ip-address.html).
14. [Spring Boot — Working with Couchbase](https://docs.spring.io/spring-boot/reference/data/nosql.html).
15. [Spring Boot — SSL Bundles](https://docs.spring.io/spring-boot/reference/features/ssl.html).
16. [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html).
17. [Spring Data Couchbase — Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html).
18. [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/).

## Summary

A secure connection with Spring Data Couchbase requires **three independent verifications**: (1) traffic runs over **TLS** rather than unauthorized plaintext; (2) the Java SDK verifies the **right Server certificate, CA, and hostname**, and when X.509 is chosen, Server verifies the **client certificate identity**; (3) Couchbase enforces **RBAC** on the application's actual KV, SQL++, Index, and collection operations.

A `couchbases://` configuration is only the starting point. The lesson is complete when learners prove live connectivity from Spring Boot/Java SDK, distinguish TLS errors from permission or data errors, safeguard private keys, and plan certificate rotation. Only then can document mapping, `CouchbaseRepository`, `CouchbaseTemplate`, TTL, CAS, transactions, and reactive APIs operate over an **authenticated and encrypted channel** without sacrificing security for convenience.
