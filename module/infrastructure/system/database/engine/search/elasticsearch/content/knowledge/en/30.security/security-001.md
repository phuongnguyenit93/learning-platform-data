# TLS for HTTP and Node-to-Node Communication

In the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module, you learn how to use Elasticsearch for indexing, full-text search, and document data analysis, from mappings, analyzers, Query DSL, and relevance scoring to aggregations and vector search. This lesson belongs to the **Security** chapter and focuses on TLS for two critical network channels: HTTP for applications accessing the REST API and transport for Elasticsearch nodes exchanging data within the cluster.

TLS (Transport Layer Security) encrypts data in transit, verifies the identity of the remote endpoint using certificates, and helps detect data tampering during transmission. With Elasticsearch, properly configuring both HTTP TLS and transport TLS protects data, authentication credentials, and cluster membership against unauthorized connections.

## 1. What Does TLS Protect?

When a client connects to an HTTPS endpoint, both parties perform a TLS handshake. The server presents its certificate; the client verifies the trust chain, validity period, and hostname in the certificate. Both sides negotiate algorithms and session keys to encrypt data exchanged after the handshake.

TLS provides three primary properties:

- **Confidentiality:** network eavesdroppers cannot read requests, responses, tokens, or document data.
- **Integrity:** data modified in transit is detected.
- **Identity verification:** the client can verify it is connecting to the intended server. With mutual TLS (mTLS), the server also requests and verifies the client's certificate.

TLS does not automatically grant read or write permissions on an index. After a successful TLS connection, Elasticsearch still requires user or API key authentication and role/privilege checks. TLS also does not encrypt data stored on disk, does not protect an already compromised host, and does not replace firewalls or network segmentation.

### 1.1. One-Way TLS and Mutual TLS

With standard one-way TLS, the server presents a certificate for the client to verify. The client does not need to present a certificate; it can authenticate using a username/password, an API key, or another application-layer authentication mechanism.

With mTLS, both parties present certificates. Each side verifies the other's certificate against a trusted CA. Elasticsearch uses mTLS at the transport layer to authenticate nodes within the cluster. The HTTP layer can also require client certificates in architectures that need certificate-based authentication, but this is a separate option and must be configured explicitly.

~~~mermaid
sequenceDiagram
    participant C as HTTP Client
    participant E as Elasticsearch
    C->>E: ClientHello
    E-->>C: ServerHello + Server Certificate
    C->>C: Verify CA, validity period, and SAN
    C->>E: Key exchange / Finished
    E-->>C: Finished
    C->>E: HTTP request over TLS channel
    E-->>C: Encrypted HTTP response
~~~

In transport mTLS, the receiving node also requires the peer node to present a valid client certificate. Therefore, mere network reachability to the port does not mean a machine can join the cluster.

## 2. Two Network Channels to Protect

Elasticsearch has two communication layers commonly addressed when deploying TLS:

| Channel | Purpose | Common Default Port | TLS Requirement |
|---|---|---:|---|
| HTTP | REST API, Java client, Kibana, Logstash, Beats, and other applications | 9200 | Enabling HTTPS is recommended to protect client traffic |
| Transport | Internal node-to-node communication: cluster state, shards, replication, and coordination | 9300 | mTLS is required for multi-node clusters running in production mode |

The ports above are common defaults; deployment configurations may change them. Always use the actual addresses and ports of your cluster.

~~~mermaid
flowchart TB
    subgraph Clients["Applications and Tools"]
      A["Java / Spring Data"]
      B["Kibana"]
      C["Logstash / Beats"]
    end
    subgraph Cluster["Elasticsearch Cluster"]
      N1["Node 1"]
      N2["Node 2"]
      N3["Node 3"]
      N1 <-->|"Transport mTLS"| N2
      N2 <-->|"Transport mTLS"| N3
      N1 <-->|"Transport mTLS"| N3
    end
    A -->|"HTTPS"| N1
    B -->|"HTTPS"| N2
    C -->|"HTTPS"| N3
~~~

### 2.1. HTTP Layer

The HTTP layer receives REST requests. If you only enable username/password authentication while still using plain HTTP, credentials and data can be read on the network. HTTPS encrypts the entire HTTP payload, including the Authorization header, queries, and responses.

When HTTP TLS is enabled on Elasticsearch, clients must switch endpoints from http to https and trust the CA that signed Elasticsearch's certificate. If using a load balancer or reverse proxy, determine where TLS terminates. If the proxy terminates TLS and forwards plain HTTP to Elasticsearch, that internal network segment must still be protected by a private network or backend TLS.

Kibana has two independent connections: Kibana calls Elasticsearch over the HTTP API, and browsers call Kibana over HTTP. Configuring HTTPS between Kibana and Elasticsearch does not automatically enable HTTPS for browser-to-Kibana traffic. The Kibana HTTP endpoint certificate is a separate configuration.

### 2.2. Transport Layer

The transport layer is used for internal communication between Elasticsearch nodes. It is not a REST API and is not a channel for external applications to send queries. Nodes exchange cluster information, shard data, and internal messages over this channel.

For multi-node clusters running in production mode, transport TLS is a core security requirement. Never expose the transport port to the Internet or allow non-cluster machines arbitrary access. Username/password authentication at the HTTP layer does not replace mTLS at the transport layer.

## 3. Certificates, CA, and Subject Alternative Name

An X.509 certificate typically contains the subject identity, public key, validity period, signing CA information, and extensions such as Subject Alternative Name (SAN). The corresponding private key must be kept secret.

Components in a PKI model:

- **Certificate Authority (CA):** the entity that signs certificates. Elasticsearch and clients trust certificates issued by this CA.
- **CA certificate:** the public part of the CA, distributed to parties that need to verify certificates.
- **CA private key:** the authority to sign new certificates. Only the PKI management system should hold this key.
- **Node/server certificate:** a certificate identifying a specific node or endpoint.
- **Node/server private key:** used during the handshake to prove the node owns the corresponding certificate.
- **Trust store / certificate authorities:** the list of CAs a component trusts when verifying a peer.
- **Key store:** storage containing a component's own private key and certificate, typically in PKCS#12 or JKS format.

### 3.1. SAN Must Match How Clients Connect

If clients connect using the name es-node-1.example.internal, the certificate must contain the corresponding DNS SAN. If clients connect directly by IP, the certificate must contain a matching IP SAN. Common Name (CN) does not satisfy the SAN requirement of modern clients.

For example, a node might need the following SANs:

~~~text
DNS: es-node-1.example.internal
DNS: es-node-1
IP: 10.20.0.11
~~~

Only add names and IPs that are actually used. If clients connect through a load balancer alias, that alias must also be included in the SAN of the certificate presented at that endpoint.

### 3.2. verification_mode

Elasticsearch supports three certificate verification modes in TLS client contexts such as transport:

| Value | Checks | Notes |
|---|---|---|
| **full** | Validity period, trusted CA chain, and hostname/IP matching SAN | Recommended for production deployments |
| **certificate** | Valid certificate signed by a trusted CA; does not verify hostname | Used when there is a clear reason, such as nodes sharing a certificate |
| **none** | Does not verify certificates | Eliminates most of TLS's authentication benefits; do not use in operational configurations |

Choosing **full** means preparing accurate SANs for each node. Do not downgrade to certificate or none merely to bypass hostname or CA errors. Fix the certificate or trust chain to match the endpoint.

### 3.3. Choosing a CA for Each Purpose

For the transport layer, use a dedicated CA for the cluster. Only nodes issued a certificate by this CA are permitted to participate in transport communication. Do not use a common public CA for transport because the goal here is to restrict cluster membership, not to publicly identify the node.

For the HTTP layer, you can use an internal organizational CA or an appropriate public CA. If external clients need to access the endpoint, the certificate must have the correct SANs and a trust chain that clients can verify.

Do not copy the CA private key to every node. A node only needs its own private key and certificate along with the CA certificate to verify other nodes. Keep the CA private key in a controlled PKI system.

## 4. Reviewing Security Auto-Configuration

Starting in Elasticsearch 8.0, the first startup can automatically configure security when a node meets the conditions for security auto-configuration. This process can:

- Enable security features.
- Generate TLS certificates for HTTP and transport.
- Write TLS settings into elasticsearch.yml.
- Set a password for the built-in elastic user.
- Generate enrollment tokens for connecting Kibana or additional nodes.

Auto-configuration provides a secure starting point for new installations. However, it does not enable HTTPS for Kibana's HTTP endpoint; browser-to-Kibana still requires separate configuration.

If a cluster already exists, has incompatible settings, or needs organization-issued certificates, inspect the current state and perform manual configuration according to the running Elasticsearch version. Do not overwrite existing certificates or configurations simply because an auto-setup guide mentions them.

## 5. Enabling TLS for Node-to-Node Communication

This section illustrates a self-managed three-node cluster. The example uses a dedicated CA, individual certificates per node, and full hostname verification.

### 5.1. Listing Nodes and SANs

Suppose the cluster has:

| Node | DNS | IP |
|---|---|---|
| es-node-1 | es-node-1.example.internal | 10.20.0.11 |
| es-node-2 | es-node-2.example.internal | 10.20.0.12 |
| es-node-3 | es-node-3.example.internal | 10.20.0.13 |

Before generating certificates, identify the names that nodes actually use to connect. Ensure internal DNS, routing, and firewalls allow nodes to communicate over the transport port.

### 5.2. Creating a CA and Per-Node Certificates

You can use the elasticsearch-certutil tool bundled with Elasticsearch. Create a CA on a PKI management machine:

~~~bash
bin/elasticsearch-certutil ca --out transport-ca.p12
~~~

This command creates a PKCS#12 file containing the CA certificate and CA private key. Protect this file as a critical signing key; do not place it in the configuration directory of every node.

Extract only the CA certificate in PEM format to distribute as a trust anchor:

~~~bash
openssl pkcs12 -in transport-ca.p12 -cacerts -nokeys -out transport-ca.crt
~~~

The command prompts for the PKCS#12 file password. Distribute only transport-ca.crt to the nodes; keep transport-ca.p12 on the PKI machine to protect the CA private key.

Generate certificates for multiple nodes:

~~~bash
bin/elasticsearch-certutil cert --ca transport-ca.p12 --multiple --out transport-certs.zip
~~~

When the tool prompts for each instance's details, enter the node name and corresponding DNS/IPs from the table. Set a password for the node keystore. The resulting archive contains a separate certificate and private key for each instance.

If your organization uses its own PKI, you can generate CSRs using your organization's tools or PKI workflow, submit the CSRs to the CA for signing, and bring the certificates and chain back to Elasticsearch. The final certificates must be in a PEM or PKCS#12 format supported by the configuration.

### 5.3. Configuring Transport TLS on Each Node

Example for node 1 with a dedicated PKCS#12 keystore and a PEM-formatted CA certificate:

~~~yaml
cluster.name: orders-production
node.name: es-node-1

xpack.security.transport.ssl:
  enabled: true
  verification_mode: full
  client_authentication: required
  certificate_authorities:
    - certs/transport-ca.crt
  keystore.path: certs/es-node-1.p12
~~~

Node 2 and node 3 use the same CA, verification mode, and client authentication settings, but replace node.name and the keystore path with each node's individual certificate.

Store the keystore password in Elasticsearch secure settings:

~~~bash
bin/elasticsearch-keystore add xpack.security.transport.ssl.keystore.secure_password
~~~

The command prompts interactively for the value. If using a separate PKCS#12 truststore instead of certificate_authorities, add the secure setting for the truststore password and configure truststore.path. Do not configure both certificate_authorities and truststore.path in the same TLS context.

An alternative configuration uses PEM files directly:

~~~yaml
xpack.security.transport.ssl:
  enabled: true
  verification_mode: full
  client_authentication: required
  certificate_authorities:
    - certs/transport-ca.crt
  certificate: certs/es-node-1.crt
  key: certs/es-node-1.key
~~~

Choose one method for storing the private key and certificate: PEM with key/certificate, or keystore with keystore.path. Do not mix both methods for the same TLS context.

### 5.4. Why Does Transport Need mTLS?

When node 1 connects to node 2:

1. Both nodes initiate a TLS handshake.
2. Node 2 presents its server certificate.
3. Node 1 verifies node 2's certificate: CA, validity period, and SAN.
4. Node 2 requests a client certificate because client_authentication is required.
5. Node 1 presents its own certificate.
6. Node 2 verifies node 1's certificate against the trusted CA.
7. Once both sides succeed in verification, the transport connection is encrypted and authenticated.

If a node lacks a certificate signed by the trusted CA, has an expired certificate, or has a SAN that does not match its hostname, the handshake can fail and the node cannot join the cluster.

### 5.5. Considerations When Sharing a Certificate

Some simplified setups use the same certificate/keystore on every node and set verification_mode to certificate. This approach verifies that the certificate is trusted but does not check each node's hostname. It also turns the shared certificate file into a cluster membership credential: anyone who obtains the file can impersonate a valid node within that trust scope.

For production, prefer per-node certificates, accurate SANs, and verification_mode set to full. If sharing a certificate due to environment constraints, strictly control file read permissions, transport network access, and certificate lifecycle. Understand the direct trust behavior of keystores/truststores; a directly trusted certificate might not be rejected solely for expiration the way standard CA verification does.

### 5.6. Starting the Cluster

Transport TLS is a static setting. When migrating a multi-node cluster from unencrypted transport to transport TLS, nodes running in different modes cannot communicate with each other. Therefore, perform a full cluster restart following a controlled deployment procedure:

1. Prepare certificates, the CA, and configuration for all nodes.
2. Verify file read permissions, paths, SANs, passwords, and policy consistency across nodes.
3. Stop all nodes according to the restart plan.
4. Enable transport TLS configuration on all nodes.
5. Restart the cluster and monitor logs on each node.
6. Verify that all nodes join the cluster and cluster health returns to the expected state.

Do not enable TLS on one node while leaving the remaining nodes communicating over plaintext transport in a running cluster. For a new node joining an already TLS-enabled cluster, provision a certificate from the proper CA and configure TLS before allowing it to join.

## 6. Enabling HTTPS for the Elasticsearch HTTP API

Once transport is secured, enable HTTP TLS to protect the REST API. The example below uses a PKCS#12 keystore containing the node's certificate and private key.

~~~yaml
xpack.security.http.ssl:
  enabled: true
  keystore.path: certs/http-node-1.p12
~~~

HTTP TLS settings are static and require a node restart to take effect. For multi-node clusters, coordinate the restart schedule, load balancers, and clients so each request reaches an endpoint accepting the matching protocol. After enabling HTTPS, update all REST clients using that endpoint to HTTPS and trust the corresponding CA.

Add the keystore password to secure settings:

~~~bash
bin/elasticsearch-keystore add xpack.security.http.ssl.keystore.secure_password
~~~

Each HTTP node endpoint needs a certificate whose SAN matches the name or IP clients use to connect. You can use the HTTP mode tool:

~~~bash
bin/elasticsearch-certutil http
~~~

The tool guides you through creating a CA or using an existing CA, generating certificates for Elasticsearch nodes, and provides a README file inside the output bundle. If using certificates from your organization's PKI, ensure the certificates include complete SANs, intermediate chains, and appropriate key usages.

Once HTTP TLS is enabled, REST clients must use https. Clients need to trust the CA certificate that signed Elasticsearch's certificate. Do not distribute the server's private key to clients.

### 6.1. HTTP TLS and Client Certificates

HTTP TLS typically uses server authentication: Elasticsearch presents its certificate, and the client verifies the CA and SAN. By default, HTTP TLS does not require clients to present a certificate.

If you want to require mTLS on the HTTP endpoint, you can set xpack.security.http.ssl.client_authentication to required and provide a trusted CA to verify client certificates. In that case, every HTTP client connecting to the endpoint must possess a valid certificate. This change directly impacts all clients; only enable it once issuance, distribution, revocation, and rotation of client certificates have been fully designed and tested.

## 7. Configuring Clients to Trust the CA

### 7.1. Testing with curl

Assuming the client has the CA certificate at certs/http-ca.crt:

~~~bash
curl --cacert certs/http-ca.crt \
  -u elastic \
  https://es-node-1.example.internal:9200/
~~~

curl with the -u elastic option prompts for a password. Never place real passwords in shell history or script files. The server certificate must have a DNS SAN matching the hostname in the URL.

Do not use -k or --insecure as a permanent fix. This option skips certificate verification, preventing the client from reliably authenticating the endpoint it connects to.

### 7.2. Configuring Kibana to Connect to Elasticsearch

Kibana acts as an HTTP client when calling Elasticsearch. Its configuration needs the HTTPS endpoints and CA certificate:

~~~yaml
elasticsearch.hosts:
  - https://es-node-1.example.internal:9200
  - https://es-node-2.example.internal:9200
elasticsearch.ssl.certificateAuthorities:
  - /etc/kibana/certs/http-ca.crt
~~~

Kibana must trust Elasticsearch's CA. If Elasticsearch uses a different CA for a monitoring cluster, configure trust accordingly for the monitoring endpoint.

To protect browser connections to Kibana, enable server TLS separately in Kibana:

~~~yaml
server.ssl.enabled: true
server.ssl.certificate: /etc/kibana/certs/kibana.crt
server.ssl.key: /etc/kibana/certs/kibana.key
~~~

Kibana's certificate must have a SAN matching the hostname users enter in their browser. Browsers must also trust the CA that signed that certificate.

### 7.3. Java Client and Spring

Java clients must connect over HTTPS and trust the CA that signed Elasticsearch's HTTP certificate. If the CA is already added to the trust store used by the JVM, the application can use that trust store. If using a dedicated trust store for the application, create it from the CA certificate:

~~~bash
keytool -importcert \
  -alias elasticsearch-http-ca \
  -file http-ca.crt \
  -keystore es-http-truststore.p12 \
  -storetype PKCS12
~~~

Then configure the Java runtime or the HTTP client's SSL context to use this trust store. For example, the JVM can accept the trust store path via deployment configuration:

~~~text
-Djavax.net.ssl.trustStore=/etc/myapp/certs/es-http-truststore.p12
-Djavax.net.ssl.trustStoreType=PKCS12
~~~

The trust store password must be supplied via a secret manager or the runtime environment's secure mechanism. Do not commit files containing passwords or private keys to a repository.

With Spring Data Elasticsearch, configure the HTTPS URI and SSL trust in the HTTP client used by Spring Boot/Spring Data. SSL configuration APIs vary by version; consult the documentation for your exact version before applying. Do not disable hostname verification to make the connection work.

## 8. TLS Protocols and Cipher Suites

Supported TLS protocols and cipher suites depend on the JDK/JVM version running Elasticsearch. Choose policies according to your organization's security standards and the JDK support matrix.

Best practices:

- Allow only supported TLS versions approved by security policy; typically TLS 1.2 or higher, and TLS 1.3 when supported by the environment.
- Disable SSLv3, TLS 1.0, and TLS 1.1 per current standards.
- Do not copy a cipher suite list from another machine without checking the JDK.
- Avoid weak cipher suites or those deprecated by internal standards.
- If FIPS mode is enabled, also verify provider restrictions and compatible protocols.

You do not need to manually specify cipher suites if the JDK/Elasticsearch defaults already meet policy. Any protocol/cipher changes are typically static settings and should be tested before deployment.

## 9. Protecting Private Keys and Secure Settings

Certificates can be public for verification; private keys cannot. Key principles:

- Only the OS account running Elasticsearch may read the required private keys or keystores.
- Do not place the CA private key on Elasticsearch nodes.
- Use restrictive file permissions, such as owning by the service account and an appropriate group.
- Never commit .key, .p12 files, passwords, or secrets into Git.
- Store keystore/truststore passwords in the Elasticsearch keystore using elasticsearch-keystore.
- Back up the CA private key and PKI data in a separate, access-controlled secure system.
- Monitor access permissions and certificate change history.

Secure setting values should not be written directly into elasticsearch.yml. Regular configuration files may be readable by management tools or deployment systems; secure settings are stored separately in the Elasticsearch keystore on the node. Protect the keystore file with OS permissions and a password if required by the environment.

## 10. Verifying Configuration After Enabling TLS

### 10.1. Verifying the HTTP Endpoint

Call the REST API using HTTPS and the right CA:

~~~bash
curl --cacert certs/http-ca.crt \
  -u elastic \
  https://es-node-1.example.internal:9200/
~~~

If the request succeeds and the client reports no certificate verification errors, HTTP TLS is working for that endpoint.

You can inspect the handshake in detail with OpenSSL:

~~~bash
openssl s_client \
  -connect es-node-1.example.internal:9200 \
  -servername es-node-1.example.internal \
  -verify_hostname es-node-1.example.internal \
  -CAfile certs/http-ca.crt \
  -verify_return_error
~~~

Inspect SANs, issuer, and certificate expiration:

~~~bash
openssl x509 -in certs/http-node-1.crt \
  -noout -subject -issuer -dates -ext subjectAltName
~~~

### 10.2. Verifying Transport and Cluster State

After restarting, verify the cluster has all expected nodes:

~~~http
GET /_cat/nodes?v
GET /_cluster/health
GET /_nodes/transport?filter_path=nodes.*.name,nodes.*.transport_address
~~~

Check the expiration dates of certificates currently used by Elasticsearch:

~~~http
GET /_ssl/certificates
~~~

This API returns certificate details and validity periods. API access permissions depend on security configuration and version. Combine API output with node logs to confirm there are no handshake failures or trust errors.

### 10.3. What to Confirm

| Check | Expected Result |
|---|---|
| HTTP URL | Clients use HTTPS, with no unintended plaintext endpoint calls |
| CA chain | Clients verify certificates using the trusted CA |
| SAN | DNS/IP in the URL matches the certificate's SAN |
| Transport | Nodes verify each other's certificates |
| Cluster membership | All expected nodes have joined the cluster |
| Cluster health | Returns to the desired state after rollout |
| Certificate expiry | Remaining validity is sufficient and a renewal plan exists |
| Secret storage | Keystore passwords reside in secure settings |
| Network | Transport port allows access only from valid nodes |

## 11. Certificate Renewal and Rotation

Certificates have expiration dates. Allowing a certificate to expire can cause HTTP clients to reject connections and nodes to fail TLS handshakes upon reconnection or restart. Therefore, certificate management is a recurring operational task.

### 11.1. Monitoring Expiration

You can view certificates currently loaded by Elasticsearch:

~~~http
GET /_ssl/certificates
~~~

For PEM files, OpenSSL can read the expiration date:

~~~bash
openssl x509 -in node.crt -noout -enddate
~~~

Set alerts well ahead of expiration to allow time for generating certificates, distributing trust, and rolling out changes. Do not wait until the final day to rotate.

### 11.2. Replacing Certificates While Keeping the Same CA

If the current CA is still trusted and valid, you can issue new node certificates using that same CA. For each node:

1. Generate a new certificate with SANs preserving the exact DNS/IPs used by clients and nodes.
2. Update the certificate/keystore file on the node.
3. If changing configuration or secure setting passwords, plan a rolling restart.
4. If only replacing file contents at the same path, Elasticsearch can automatically reload SSL resources; still verify new handshakes and new connections.
5. Monitor the cluster, HTTP clients, Kibana, and logs after the change.

Elasticsearch watches configured SSL files and can reload them when contents change. However, replacing a certificate does not force all existing connections to re-handshake. A node may continue working over old connections while new connections fail. Therefore, a controlled rolling restart is often safer and easier to verify.

### 11.3. Rotating the CA

Replacing a CA requires planning for both nodes and clients. Switching certificates directly to a new CA while peers do not yet trust that CA will cause TLS handshakes to fail.

A CA migration process typically has two phases:

1. **Expand trust:** distribute the new CA to all nodes and clients that verify certificates while keeping the old CA in the trust list.
2. **Replace certificates:** issue and deploy new certificates signed by the new CA, verify all connections, and only then remove the old CA from trust.

The exact rollout order depends on whether you are changing the CA for transport or HTTP, how trust stores are stored, and the cluster's rolling restart capability. For HTTP, update trust on Kibana, Java clients, Logstash, Beats, and other integrations. For transport, every node must trust the new CA before node certificates are switched to the new CA.

If the old CA's private key is compromised, this is a trust incident rather than routine renewal. Assess the blast radius, replace the CA and affected certificates, restrict network connections, and follow your organization's incident response process.

## 12. Deploying Changes Safely

TLS affects every connection passing through the protected endpoint. Before deploying, inventory all clients and nodes to avoid missing any:

- Elasticsearch nodes and transport connections.
- Java API Client, Spring Data Elasticsearch, and REST applications.
- Kibana, Logstash, Beats, Elastic Agent, and monitoring exporters.
- Load balancers, reverse proxies, health checks, and administrative tools.
- Snapshot/restore tooling or automated jobs calling the REST API.

A deployment plan should include:

1. A connection flow diagram and list of hostnames/IPs.
2. CAs, certificates, SANs, expiration dates, and renewal owners.
3. The list of trust stores to update.
4. A restart/rolling restart plan and rollout abort criteria.
5. Cluster health and client verification after each phase.
6. A controlled rollback plan, including still-valid old certificates and required trust.

Do not delete the old CA or old certificates immediately after copying new files. Revoke old trust only after verifying that all relevant components are successfully using the new certificates.

## 13. Diagnosing Common TLS Errors

| Symptom | Common Cause | Resolution |
|---|---|---|
| PKIX path building failed or unable to find valid certification path | Client lacks the appropriate CA, missing intermediate certificate, or wrong trust store | Inspect issuer/chain and update the trust store with the proper CA |
| No subject alternative DNS name matching | Hostname in the URL is not in the SAN | Use the matching hostname or reissue the certificate with the appropriate SAN |
| certificate expired | Certificate expired or system clock is wrong | Check system clock and validity dates; issue a new certificate |
| bad certificate or unknown ca in transport | Node does not trust peer's CA or certificate is invalid | Check CA, chain, keystore, and client certificate |
| Received plaintext http traffic on an https channel | Client sent HTTP to an HTTPS-enabled port | Switch endpoint to HTTPS and configure CA trust |
| NotSslRecordException or protocol handshake error | Wrong port, client/server TLS mismatch, or misconfigured proxy forwarding | Verify endpoint, port, TLS termination, and proxy settings |
| Node fails to join cluster after enabling TLS | Certificate/SAN/CA mismatch or a node still configured for plaintext transport | Compare node configs, inspect handshake logs, and ensure all nodes share the same TLS policy |
| HTTP client connects briefly then fails after restart | New certificate is incorrect or only old connections survived | Open fresh connections after changes, inspect logs, and verify the actual certificate |

When investigating, never disable certificate verification to hide errors. Gather data from Elasticsearch logs, client logs, certificate chains, SANs, and expiration dates to pinpoint the exact root cause.

## 14. Distinguishing Common Configuration Mistakes

**Enabling transport TLS but forgetting HTTP TLS.** Nodes communicate internally over a secure channel, but REST clients can still send data over plain HTTP. Both channels must be configured independently.

**Enabling HTTP TLS while skipping transport TLS.** Clients access the REST API over HTTPS, but multi-node clusters can still exchange internal data without encryption or certificate authentication. Protect transport as well.

**Installing the CA on the node instead of on the client.** The Elasticsearch server needs its own private key and certificate; the client needs the CA certificate to verify the server. Giving the server or CA private key to clients violates the model.

**Using a hostname absent from the SAN.** A certificate may be signed by a trusted CA and still be invalid for the hostname the client calls. verification_mode full checks the hostname as well.

**Sharing a node certificate without assessing the risk.** A shared file becomes a cluster-join credential. Per-node certificates allow scoped identity and per-node replacement.

**Forgetting to update client trust.** Elasticsearch switches to a new certificate, but Kibana or applications still trust only the old CA. As a result, clients cannot connect.

**Using verification_mode none or curl -k in production.** These options bypass certificate checks and open the door to endpoint spoofing.

**Failing to monitor expiry.** Expired certificates disrupt connections during new handshakes or node restarts. Alerts and a renewal schedule are mandatory.

## 15. Hands-On Lab: Securing a Three-Node Cluster

### Objective

Establish transport mTLS across three nodes, enable HTTPS for the REST API, and verify that a client connects only when trusting the correct CA.

### Prerequisites

- A self-managed three-node cluster with stable DNS/IPs.
- Elasticsearch administrative privileges and permission to deploy certificates on each host.
- elasticsearch-certutil, elasticsearch-keystore, curl, and OpenSSL tools.
- A dedicated CA for transport and an appropriate CA for HTTP.

### Steps

1. Record the node name, DNS, IP, and transport port of all three nodes.
2. Create the transport CA and individual certificates for each node with SANs matching DNS/IPs.
3. Distribute each node keystore and the public CA certificate to the right node; keep the CA private key on the PKI machine.
4. Configure transport TLS with enabled: true, verification_mode: full, and client_authentication: required.
5. Add the keystore password to the Elasticsearch keystore and verify file read permissions.
6. Perform a planned full cluster restart.
7. Verify all three nodes joined the cluster, cluster health is stable, and logs show no handshake errors.
8. Create HTTP certificates for each node, enable HTTP TLS, and store the password in secure settings.
9. Update clients to use HTTPS and trust the HTTP CA.
10. Use curl with the right CA to call the REST API; then test with a wrong CA to confirm the client rejects the certificate.
11. Check expiration dates with _ssl/certificates and set up renewal alerts.

### Expected Results

- The three nodes establish transport connections over mTLS.
- Clients call the REST API only over HTTPS as configured.
- Clients trusting the right CA connect successfully.
- Clients not trusting the CA or using an incorrect hostname receive certificate verification errors.
- Passwords and private keys do not appear in repositories or logs.

### Controlled Failure Testing

In a lab environment, test each scenario individually:

- Use a hostname not listed in the SAN.
- Use an untrusted CA.
- Use an expired certificate in an isolated environment.
- Send plaintext HTTP to the HTTPS endpoint.
- Configure one node with a different CA to observe the mTLS error.

Record the error messages and fixes. Do not run tests that break quorum or disrupt a production cluster.

## 16. Pre-Production Checklist

- [ ] HTTP TLS is enabled for REST endpoints requiring protection.
- [ ] Transport TLS and mTLS are enabled for multi-node clusters.
- [ ] A dedicated transport CA and per-node certificates are used.
- [ ] SANs contain the exact DNS/IPs used in connections.
- [ ] verification_mode full is kept for transport.
- [ ] Clients trust the right CA and use HTTPS.
- [ ] Kibana-to-Elasticsearch and browser-to-Kibana are configured separately.
- [ ] Keystore passwords are stored in Elasticsearch secure settings.
- [ ] Private keys have restrictive file permissions and are not in Git.
- [ ] Transport ports allow access only from valid nodes.
- [ ] Handshakes, cluster membership, and cluster health have been verified.
- [ ] Certificate expiration monitoring and a rotation plan are in place.
- [ ] A trust-update plan exists for CA rotation.

## 17. References

- [Set up transport TLS](https://www.elastic.co/docs/deploy-manage/security/set-up-basic-security) — creating a CA, issuing node certificates, and configuring mTLS.
- [Set up HTTPS in Elasticsearch](https://www.elastic.co/docs/deploy-manage/security/set-up-basic-security-plus-https) — enabling HTTP TLS and configuring Kibana to trust Elasticsearch's CA.
- [Security settings in Elasticsearch](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/security-settings) — list of TLS settings for HTTP and transport, secure settings, and verification modes.
- [elasticsearch-certutil](https://www.elastic.co/docs/reference/elasticsearch/command-line-tools/certutil) — creating CAs, certificates, CSRs, and certificate bundles.
- [Update TLS certificates](https://www.elastic.co/docs/deploy-manage/security/updating-certificates) — renewing, replacing certificates, and reloading TLS resources.
- [TLS encryption for cluster communications](https://www.elastic.co/docs/deploy-manage/security/secure-cluster-communications) — overview of communication channels and differences across deployment types.

Setting names and procedures may vary by Elasticsearch version or deployment type. In operations, always check the documentation for the exact version and deployment model in use.
