# Inbound TLS and Outbound TLS

## Goal and Scope

A browser showing an HTTPS connection to the login page does not prove the entire Keycloak system is protected by TLS. Traffic may be decrypted at a reverse proxy and continue over HTTP. Keycloak may also call LDAP, SMTP, an IdP, or a database over connections that do not properly verify the server.

In the **Production Hardening** chapter, this lesson helps you:

- Map each TLS hop when accessing Keycloak directly, through a proxy, or through a service mesh.
- Distinguish server certificates, private keys, truststores, and realm signing keys.
- Protect both inbound connections to Keycloak and outbound connections initiated by Keycloak.
- Verify certificate chains, hostnames, SNI, protocols, certificate rotation, and CA rotation.
- Diagnose errors without disabling certificate verification in production.

Examples use the `learning` realm, the public hostname `sso.example.org`, and internal services of a learning platform. The knowledge applies to general security infrastructure, independent of the language or framework of applications using Keycloak. All domains, IPs, and paths are illustrative.

## 1. Enumerate Every Hop Instead of Saying "HTTPS Is Enabled"

### 1.1. Inbound TLS

Inbound connections are those where Keycloak or a front-end proxy acts as the server:

- Browsers opening the login page and Account Console.
- Applications calling the token endpoint, discovery, JWKS, or other protocol endpoints.
- Admin tools calling the Admin Console and Admin API.
- Proxies or load balancers connecting to Keycloak nodes.
- Monitoring systems calling authorized management interfaces.

The entity presenting the certificate and the TLS termination point can differ by architecture. You need to know the exact decryption point and who can see passwords, authorization codes, tokens, or cookies after decryption.

### 1.2. Outbound TLS

Keycloak can act as a client when connecting to:

| Target | Sensitive data or function |
|---|---|
| External OIDC IdP | Discovery, JWKS, client authentication, token exchange |
| SAML IdP/integration | Metadata, artifact resolution, or backchannel communication depending on configuration |
| LDAP/AD | Bind credentials, user queries, authentication, or synchronization |
| SMTP | Mail sending credentials, recipient info, notification content |
| Database | Users, clients, realm configuration, and operational data |
| Integrated applications | Backchannel logout or protocol-compliant callbacks |
| Extension services | Dependencies introduced by additionally deployed providers or extensions |

Not all of these protocols share a single TLS configuration. You must inspect each protocol client, version, and deployment setup. If there is traffic between nodes or to an external cache system, include it in a separate diagram and protect it according to cluster architecture; HTTPS on the public port does not automatically protect that hop.

```mermaid
flowchart LR
    B[Browser / Application] -->|TLS A| P[Reverse proxy]
    P -->|TLS B or HTTP with evaluated risk| K[Keycloak]
    K -->|TLS C| I[External IdP]
    K -->|LDAPS / STARTTLS| L[LDAP]
    K -->|SMTP over TLS| M[Mail server]
    K -->|Database TLS| D[Database]
```

TLS A, B, and C are separate sessions. Success of A does not prove B or C is encrypted and verified.

## 2. Four Components to Distinguish

### 2.1. Server Certificate and Private Key

The server presents a certificate so the connecting party can verify its identity. A certificate typically contains the public key, issued identity, validity period, and information for building the trust chain. The corresponding private key must be protected and provisioned only to the component actually terminating TLS.

If a proxy terminates public TLS, the public certificate's private key resides on the proxy or its TLS system. If the proxy establishes a new TLS session to Keycloak, Keycloak needs a separate certificate and key for the backend hop. The two certificates can differ, provided each side verifies the designed identity.

Do not send the private key to the party that needs to verify the server. The verifying party only needs an appropriate public trust anchor.

### 2.2. Truststore

A truststore defines which CAs or certificates a client/server is permitted to use to verify a peer. Adding a CA does not create a private key for the server and does not fix the server name inside a certificate.

With one-way TLS, Keycloak calling an external IdP needs to trust the IdP's server certificate. With mTLS, the server also verifies a client certificate. Both trust directions must be defined separately.

A CA certificate does not need secrecy like a private key, but its **integrity** must be protected. Someone who can alter a truststore can cause the system to accept unauthorized servers or clients.

### 2.3. Hostname and SNI

A secure TLS session must verify at least:

1. The certificate chains to an accepted trust anchor.
2. The certificate is within its validity period and satisfies usage policies.
3. The identity in the certificate matches the connected hostname or IP according to verification rules.
4. The peer proves possession of the corresponding private key during the handshake.

SNI helps the server select a certificate when multiple names share the same endpoint. SNI does not replace hostname verification. A tool can send the right SNI yet still skip name verification if configured insecurely.

Do not change a URL from hostname to IP to "fix DNS" and then disable name verification. If connecting by IP is unavoidable, the certificate and policy must support that IP identity. For routing tests, keep the hostname/SNI intact while selecting the target IP in a controlled manner.

### 2.4. TLS Keys Differ from Realm Signing Keys

| Material | Purpose | Party using it for verification |
|---|---|---|
| HTTPS certificate/key | Protect connections to listener or proxy | Connecting browser, application, or proxy |
| CA in truststore | Define trusted TLS peers | Component performing TLS verification |
| Realm signing key | Sign tokens and related protocol artifacts | Token/signature verifier |
| Client credential | Authenticate application or connection per protocol | Corresponding resource/identity server |

Rotating an HTTPS certificate does not automatically rotate realm signing keys. An access token does not expire just because the old HTTPS certificate just expired; however, new connections to obtain tokens, fetch JWKS, or refresh may fail. Conversely, a valid JWT signature must not be used as an excuse to send bearer tokens over an insecure transport.

## 3. Choosing Inbound TLS Termination

### 3.1. Direct HTTPS Access or TLS Passthrough

In the direct model, Keycloak terminates TLS. With passthrough, the proxy forwards the TLS stream to Keycloak without decrypting HTTP.

```text
Client ===== TLS session =====> Keycloak
               via TCP proxy if present
```

Keycloak must present a certificate covering the hostname seen by clients. Because the proxy does not decrypt traffic, it cannot insert `Forwarded`/`X-Forwarded-*` into HTTP or filter HTTP paths in the usual way. If passing the real client address is needed, that mechanism must be designed separately, such as PROXY protocol when both sides support it and are configured with trust.

Do not enable acceptance of forwarded headers just because a device labeled "proxy" appears in the diagram. You must know what headers it can actually generate and is responsible for generating.

### 3.2. Edge Termination with HTTP Backend

```text
Client ===== TLS =====> Proxy ----- HTTP -----> Keycloak
```

Passwords and tokens are protected on the public hop, though the backend hop may still be HTTP. This model requires clearly evaluated network boundaries, restricting backend access strictly to the proxy, and controlling where traffic can be read after decryption.

If organizational policy requires encrypting every network hop, an HTTP backend model does not satisfy that merely by enabling HTTPS externally. Re-encryption or an equivalent proven encryption layer on that hop may be needed.

An HTTP redirect to HTTPS also does not retroactively secure a request that already carried credentials. Clients must send sensitive data to HTTPS from the start.

### 3.3. Re-encryption

```text
Client ===== TLS A =====> Proxy ===== TLS B =====> Keycloak
```

The proxy verifies Keycloak's certificate on hop B. Enabling TLS B while setting the proxy to `verify off` only provides encryption without the required server identity verification. A rogue server could be accepted if the network hop is redirected.

If the proxy uses the backend name `keycloak.internal.example.org`, the backend certificate must match that name and the proxy must send the corresponding SNI and perform name verification. The public certificate `sso.example.org` verified on hop A is a separate concern.

Proxy models and trust considerations are documented in [Keycloak: Configuring a reverse proxy](https://www.keycloak.org/server/reverseproxy). With a service mesh, you must also map clearly whether TLS terminates at the sidecar or inside Keycloak and which segments remain plaintext within the same workload; do not infer from a mesh "mTLS" label that every socket in the application has the same properties.

## 4. Inbound Configuration: Separating Listeners from Published URLs

### 4.1. Illustrative PEM Configuration

Example TLS configuration snippet for a Keycloak node terminating HTTPS itself:

```ini
# TLS-related snippet only, not a complete production configuration.
KC_HOSTNAME=https://sso.example.org
KC_HTTP_ENABLED=false
KC_HTTPS_CERTIFICATE_FILE=/run/keycloak-tls/server-fullchain.pem
KC_HTTPS_CERTIFICATE_KEY_FILE=/run/keycloak-tls/server-key.pem
KC_HTTPS_PROTOCOLS=TLSv1.3,TLSv1.2
```

These are Keycloak environment variable names injected into the process by the deployment platform. For `keycloak.conf` or CLI usage, use the corresponding option names and syntax rather than copying environment variable syntax verbatim across every format.

`KC_HOSTNAME=https://...` describes the published URL; it does not generate certificates or enable a TLS listener by itself. The certificate and private key must exist at the right paths with appropriate permissions, and the key pair must match. PEM options, protocols, and certificate reloading are described in [Keycloak: Configuring TLS](https://www.keycloak.org/server/enabletls).

The protocol set above is an example of a common compatibility policy and does not replace checking organizational requirements and actual clients. Do not re-enable obsolete protocols just to keep one legacy client working without a plan to address that client.

### 4.2. Configuration Snippet When a Proxy Re-encrypts and Generates X-Forwarded Headers

In addition to backend HTTPS, the example may require:

```ini
KC_PROXY_HEADERS=xforwarded
KC_PROXY_TRUSTED_ADDRESSES=192.0.2.10/32
```

The IP above is an illustrative proxy address. Only use options supported by the deployed version and use sufficiently narrow real source ranges. Simultaneously ensure:

- The proxy overwrites the headers it is responsible for setting, rather than preserving arbitrary values sent by clients.
- The backend permits only designed connection sources; do not allow clients to bypass directly to the listener.
- Choose the exact `forwarded` or `xforwarded` type matching the proxy rather than enabling by guesswork.
- Verify the scheme, host, and port Keycloak uses to generate URLs.

These headers affect identification of the original request. TLS encryption between the proxy and Keycloak does not make the content of a client-forged forwarded header trustworthy.

### 4.3. Admin and Monitoring Endpoints

Public login, administration, and monitoring have different audiences. Network/path restrictions must be applied to the Admin API, Admin Console, and management interface as designed. A dedicated admin hostname does not automatically create an ACL blocking all other access paths.

Health checks and metrics should not be broadly exposed simply because a load balancer needs health checks. Check TLS and client authentication for health checkers if management listener configuration changes. An mTLS change can break probes even while regular users continue to be served.

## 5. Outbound TLS: Truststores and Hostname Verification

### 5.1. Provisioning Required CAs to Keycloak

When calling a server using an internal CA, Keycloak needs an appropriate trust anchor. Example provisioning an additional PEM file for a controlled CA:

```ini
KC_TRUSTSTORE_PATHS=/run/keycloak-trust/corporate-ca.pem
KC_TLS_HOSTNAME_VERIFIER=DEFAULT
```

The path is illustrative; mount only necessary trust anchors. If configuring a directory, understand which files the provider processes and whether it scans recursively so unrelated CAs are not inadvertently included.

According to current documentation, `tls-hostname-verifier` controls name verification for outbound HTTPS/SMTP; the `ANY` option is unsuitable for production. This setting does not apply in the same way to LDAP secure connections, which require strict hostname verification. See [Keycloak: Configuring trusted certificates](https://www.keycloak.org/server/keycloak-truststore).

Do not treat `KC_TRUSTSTORE_PATHS` as a switch that enables TLS for all connections. It supplies trust anchors; each protocol must still be configured to use transport protection and proper verification.

### 5.2. Do Not Disable the Trust Manager as a Temporary Fix

If a CA or intermediate chain is missing, the fix is providing the proper chain/trust policy. If the hostname is wrong, fix the URL, certificate, or network mapping. If the certificate has expired, replace the certificate.

Do not fix it by accepting all certificates or disabling name verification. Keycloak's outbound HTTP documentation explicitly states that the `disable-trust-manager` option must not be used in production. Refer to [Keycloak: Configuring outgoing HTTP requests](https://www.keycloak.org/server/outgoinghttp).

A handshake that succeeds with verification disabled does not prove the real server is on the other side. That is a test that has removed the very property it needed to verify.

### 5.3. TLS Does Not Replace Endpoint Controls

An unauthorized server can still hold a valid certificate for its own domain. Therefore, control who can edit IdP, SMTP, LDAP, or callback URLs, while also enforcing egress policies and appropriate destination allowlists.

If an outbound proxy performs TLS inspection, identify the proxy's CA, the scope of decryption, and access permissions to its logs. Keycloak may be verifying a certificate re-issued by the inspection proxy rather than the external IdP's certificate directly. That is a trust-chain change requiring evaluation, not a harmless network detail.

## 6. Applying to Each Dependency

### 6.1. OIDC, SAML, and HTTPS Backchannel

For external IdPs, inspect the endpoints actually called: discovery, JWKS, token endpoint, userinfo if used, and metadata or artifact endpoints per the flow. An initial HTTPS URL does not guarantee every URL fetched from metadata satisfies the desired policy.

Test a fresh login through to the backchannel communication step. A user with an existing SSO session in Keycloak may access an application without touching the external IdP; that does not verify outbound TLS.

TLS protects communication with the endpoint. Signature verification of ID tokens/SAML assertions, issuer, audience, state, nonce, and protocol constraints still must be performed properly. Do not skip token checks just because the token endpoint connection used HTTPS.

### 6.2. LDAP and STARTTLS

Choose a method appropriate for the LDAP server:

- LDAPS establishes TLS before any LDAP operations on the connection.
- STARTTLS upgrades an LDAP connection to TLS before sending sensitive information per configured policy.

Prove that when TLS fails to establish, the flow does not continue sending bind credentials in plaintext. Do not assume STARTTLS is always strictly enforced just because a UI toggle is enabled; test the failure scenario in a controlled environment.

Check the LDAP server name, trusted CA, and certificate chain of every endpoint/failover replica. When multiple servers are configured, one node having the right certificate does not speak for all remaining nodes.

Create a fresh bind connection when verifying. A connection pool authenticated prior to changes can mask certificate or credential errors on new connections.

### 6.3. SMTP

Configure immediate TLS upon connection or STARTTLS matching the mail server. Do not blindly enable both options. Verify the mail server hostname and CA chain, then establish a fresh SMTP session, authenticate, and send a test email to a controlled mailbox.

If using an OAuth token to authenticate mail sending, there is an additional HTTPS hop to the token endpoint. Successful SMTP TLS does not prove the token-acquisition hop is also properly verified.

Do not confuse SMTP TLS with end-to-end email content encryption. It protects the transport hops established, while the mail server can still read message contents by service design.

### 6.4. Database

The database holds sensitive Keycloak data. Connection protection requires **encryption and server identity verification**, not just picking a mode containing the word `ssl` that accepts any certificate.

Keycloak versions supporting unified configuration can use options such as the following for PostgreSQL:

```ini
# Illustrative TLS snippet, applicable only when the running version supports these options.
KC_DB_TLS_MODE=verify-server
KC_DB_TLS_TRUST_STORE_FILE=/run/keycloak-trust/database-ca.pem
```

Verify file formats and capabilities per database vendor/version. Official documentation notes that `verify-server` protects the transport and verifies the server; see [Keycloak: Configuring the database](https://www.keycloak.org/server/db).

Do not assume an HTTP truststore automatically applies properly to all database modes. If older versions use vendor-specific parameters, follow the corresponding documentation and run negative tests. Avoid stacking conflicting layers of options where it becomes unclear which layer takes effect.

### 6.5. mTLS

mTLS adds client certificate verification. Define who the certificate represents, which CAs are trusted, and what permissions are granted after authentication. A client holding a certificate signed by a trusted CA does not automatically gain all admin privileges or all scopes.

When Keycloak accepts mTLS, requiring client certificates is a listener/deployment configuration, not a per-realm isolated toggle. With a proxy terminating mTLS, if certificate details are forwarded via headers, use a supported mechanism, trust the proxy to verify properly, and block clients from spoofing headers or bypassing to the backend.

Certificate requirement modes and their impact on the management interface should follow [Keycloak: Configuring trusted certificates for mTLS](https://www.keycloak.org/server/mutual-tls). Test valid clients, clients without certificates, and clients with untrusted certificates.

## 7. Verifying with Tools and Real Flows

### 7.1. Checking HTTPS Without Sending Credentials

Bash example using `curl` to read public discovery:

```bash
curl --fail --silent --show-error \
  --cacert /path/to/approved-ca-bundle.pem \
  'https://sso.example.org/realms/learning/.well-known/openid-configuration'
```

Do not add `--insecure` or `-k`. If using a public CA already present in the tool's trust store, `--cacert` may be unnecessary. `curl`'s trust store may differ from Keycloak's, so tool results do not replace testing from the workload itself.

To target a specific IP during testing while preserving hostname and SNI:

```bash
curl --fail --silent --show-error \
  --resolve sso.example.org:443:192.0.2.40 \
  --cacert /path/to/approved-ca-bundle.pem \
  'https://sso.example.org/realms/learning/.well-known/openid-configuration'
```

The IP above is illustrative. Do not use results from a single node to conclude every IP behind a load balancer has the same configuration.

### 7.2. Checking Handshake and Hostname

Example with OpenSSL in an environment with that tool available:

```bash
openssl s_client \
  -connect sso.example.org:443 \
  -servername sso.example.org \
  -verify_hostname sso.example.org \
  -verify_return_error \
  -CAfile /path/to/approved-ca-bundle.pem \
  </dev/null
```

`-servername` sends SNI; `-verify_hostname` enforces name verification; `-verify_return_error` ensures verification errors are not merely printed while continuing as if the test passed. Inspect both the verification output and the exit code according to the tool version.

This tool verifies the TLS handshake. It does not test OIDC client authentication, LDAP bind, or mail-sending permissions. Follow up with the corresponding business flows.

### 7.3. Negative Test Matrix

Run failure cases using test endpoints/certificates in a controlled environment; do not break production certificates to prove the design.

| Scenario | Expected result |
|---|---|
| Certificate with valid CA, valid name, within validity | Handshake and valid flow succeed |
| Certificate signed by untrusted CA | Connection fails; no sensitive data sent onward |
| Certificate with valid CA but wrong hostname | Rejected |
| Expired or not-yet-valid certificate | Rejected per verification policy |
| Missing required intermediate certificate | Do not rely on luck from a client's cache; fix the server chain |
| STARTTLS fails to establish | Does not proceed in plaintext with credentials |
| Backend proxy fails to verify certificate | Test must detect the non-compliant configuration |
| Client sends forged forwarded headers | Does not override scheme/host/IP beyond proxy trust policy |
| mTLS missing or presenting untrusted certificate | Outcome matches the designed enforcement mode |
| Failover endpoint uses a different certificate | Must still be fully verified |
| Replace certificate then open a new connection | New certificate observed and flow continues working |

Test from the corresponding network locations: browser/application, proxy, and Keycloak workload. The same hostname may traverse different network paths or trust stores at each location.

## 8. Rotating Certificates and CAs Without Unexpected Outages

### 8.1. Replacing a Leaf Certificate Under the Same CA

Basic procedure:

1. Issue the new certificate with proper SANs and key usages; check validity and chain.
2. Protect the new private key using an appropriate secret-provisioning mechanism; never commit it to an image or Git.
3. Deploy the certificate/key pair consistently, avoiding a mismatched state of one new file and one old file.
4. Apply the reload or restart mechanism supported by the version and platform.
5. Initiate fresh handshakes across access paths, inspect the served certificate, and execute business flows.
6. Monitor for errors, then handle old copies and backups per policy.

Keycloak provides a mechanism to reload TLS files in the HTTPS configuration group at a configurable interval. Do not assume replacing a file takes effect immediately or that the same interval reloads every outbound trust anchor. Cross-check [Keycloak TLS documentation](https://www.keycloak.org/server/enabletls) and the procedures of your proxy/secret distributor.

Keep-alive connections or existing TLS sessions can mask that a listener is still serving the old certificate. Tests must establish new connections; a single request over an existing socket is insufficient.

### 8.2. Replacing a CA Requires a Transition Trust Window

When rotating an internal CA:

```text
Add trust for the new CA on clients
    -> verify the new CA has reached every node
    -> replace server certificates with the new chain
    -> test new connections and failover paths
    -> confirm no remaining dependencies on the old chain
    -> remove the old CA per scope and policy
```

Switching server certificates before clients trust the new CA can cause all new connections to fail. Keeping the old CA indefinitely retains an unnecessary trust anchor. The client inventory includes proxies, Keycloak, applications, health checkers, and relevant operational tools.

Watch for intermediate chains, cross-signing, and other default trust anchors. Removing one CA file does not necessarily eliminate every path building a chain to the same identity. If a CA is compromised, perform incident response and verifiable trust revocation rather than waiting out a normal transition window.

### 8.3. Revocation and Certificate Policies

Do not assume every client and protocol automatically checks OCSP/CRL with the same behavior when revocation services are unreachable. Know the capabilities and policies of each component if organizational policy requires revocation checks.

System clocks, CA sources, network paths to auxiliary services, and certificate distribution sources are all operational dependencies. Monitor them alongside leaf certificate expiration dates.

## 9. Layer-by-Layer Troubleshooting

| Symptom | Questions to check | Remediation direction |
|---|---|---|
| Browser works, Keycloak calling IdP fails | Do both sides share the same CA source and network path? | Check workload truststore and outbound endpoint |
| Only some requests fail after cert rotation | Are there un-updated nodes/proxies or old connections? | Test each path/node with fresh connections |
| Chain untrusted | Missing CA, intermediate, or wrong file used? | Fix presented chain and approved trust anchor |
| Hostname mismatch | Do URL, SNI, and SAN match? | Fix identity/endpoint while keeping name verification |
| TLS succeeds but 401/403 returned | Are credentials/protocol/permissions right? | Diagnose authentication and authorization layers separately |
| LDAP/SMTP TCP connects but flow fails | Is there a fresh bind/auth and mandatory TLS? | Test post-connection protocol steps |
| Callback URL becomes HTTP or internal host | Are hostname and forwarded headers right? | Fix published URL and proxy trust chain |
| Health check fails after enabling mTLS | Does the probe have proper certificate and trust? | Update management interface/probe config per design |
| API/JWKS fails despite valid public cert | Did a backend hop or internal CA expire? | Inventory every hop, not just external certificates |

Logs should record authorized endpoints, error types, node, timestamp, and correlation IDs. Do not log passwords, cookies, authorization codes, or full tokens. When increasing TLS debug levels, evaluate the volume of logged data and restrict duration/access.

Never use disabling TLS verification as a triage technique and leave it in configuration. Root causes can be identified using certificates, truststores, and diagnostic tools while preserving security requirements.

## 10. Applied Exercise

A system has the following setup:

- Users access `https://sso.example.org` through a reverse proxy.
- The proxy forwards HTTP to Keycloak inside a shared subnet.
- Keycloak connects to LDAP over LDAPS, but a test IdP was configured to skip certificate verification.
- The database enables encryption, yet the client does not fully verify server identity.
- The proxy certificate is about to expire while the LDAP certificate expires next week.

**Task:** Identify the gaps and establish a verifiable remediation sequence.

**Analysis approach:**

1. Map the user→proxy and proxy→Keycloak hops separately. Evaluate backend HTTP against encryption requirements, subnet privileges, and bypass risks; switch to re-encryption or appropriate protection if required.
2. Remove the non-verifying IdP setting by supplying the right CA/chain and fixing the hostname, then test a fresh broker login. Do not use an existing SSO session as evidence.
3. Configure the database to verify the server, supply the right trust anchor, and test fresh connections including failover.
4. Rotate the proxy and LDAP certificates on separate schedules; verify SANs, chains, deployment/reload, and post-rotation tests.
5. Check forwarded headers, trusted proxy sources, and block direct backend access.
6. Add expiration monitoring for every certificate in the diagram, not just the one visible to browsers.

Minimum inventory template for each hop:

```text
Source -> target:
Protocol and target hostname:
Where TLS terminates:
Certificate identity/SAN and CA:
Who verifies chain and hostname:
Actual truststore:
Is mTLS used, what is the client identity:
Reload method and fresh-connection test:
Expiration date and owner:
Test evidence for valid/wrong CA/wrong hostname:
Remaining exceptions and accountable owner:
```

A production-ready TLS configuration needs evidence for **every hop**, **every verifying party**, and **every certificate lifecycle**. Opening the login page over HTTPS is only the starting point; protection must extend to backend connections and the systems Keycloak trusts when managing identities.