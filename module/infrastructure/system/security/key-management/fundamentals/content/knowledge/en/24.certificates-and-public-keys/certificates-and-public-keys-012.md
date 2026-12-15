# Hostname Verification

Hostname verification is the step of checking whether the hostname an application intends to connect to matches the identity certified in the TLS certificate sent by the server. This step helps clients detect cases where they connect to a server presenting a certificate valid with respect to a CA signature, yet issued for a different domain name.

For example, an application calls **https://api.example.com**, but an intermediary device returns a certificate valid only for **login.example.net**. That certificate may still be signed by a CA present in the client's trust store. If the client validates only the certificate chain and skips hostname verification, it may mistakenly accept the intermediary server and send tokens, cookies, or sensitive data to that party.

In TLS, digital certificates bind a public key to a server identity. The CA attests the certificate per its issuance policy; TLS proves the server holds the corresponding private key; hostname verification confirms the identity in the certificate matches the target the client intended to reach. These three pieces complement one another.

## 1. Objectives and Scope

After this lesson, the reader should be able to:

- Explain why a certificate with a valid trust chain may still not match the server being accessed.
- Identify the exact reference identifier a client must check from a URL or service configuration.
- Distinguish DNS names, IP addresses, Subject Alternative Name (SAN), Common Name (CN), and Server Name Indication (SNI).
- Apply exact matching, wildcard, and IP address matching rules.
- Recognize the impact of DNS aliases, reverse proxies, CDNs, TLS termination, and mutual TLS.
- Configure TLS libraries with default identity verification and handle errors safely.
- Design tests to catch configurations that bypass hostname verification.

This lesson focuses on server identity verification in TLS, particularly HTTPS. It does not replace certificate chain validation, expiration checking, key usage controls, certificate revocation, or application-layer user authentication.

## 2. Two Names That Must Match

Hostname verification always compares two sides:

| Concept | Meaning | Example |
|---|---|---|
| Reference identifier | Identity the client expects at the other end of the connection | **api.example.com** taken from the URL |
| Presented identifier | Identity the server presents in the certificate | **DNS:api.example.com** inside SAN |
| DNS-ID | DNS name represented in SAN as dNSName | **DNS:api.example.com** |
| IP-ID | IP address represented in SAN as iPAddress | **IP Address:192.0.2.10** |
| Subject CN | Common Name field in the certificate's Subject | **CN=api.example.com** |
| SNI | Name sent by the client in ClientHello so the server selects matching config/certificate | **api.example.com** |

The reference identifier must originate from the target the application actually requested. For an HTTPS URL, this is normally the hostname in the URL authority. The presented identifier comes from the server certificate's SAN.

Example:

- Client requests **https://api.example.com/v1/orders**.
- Reference identifier is **api.example.com**.
- Server sends a certificate with SAN **DNS:api.example.com**.
- The two names match under DNS-ID rules, so the name check can succeed.

If the certificate only contains **DNS:admin.example.com**, hostname verification must fail, even if the certificate is signed by a trusted CA and unexpired.

## 3. Hostname Verification vs. Certificate Chain Validation

TLS certificate verification is a set of independent checks. A typical verification flow includes:

1. Build a certificate path from the server certificate to a trust anchor trusted by the client.
2. Verify signatures of certificates in the path and related CA constraints.
3. Check validity period, algorithms, key usage, and extended key usage appropriate for server authentication.
4. Check revocation policy if required by the application and deployment environment.
5. Match the reference identifier against identities presented in SAN.
6. Complete TLS authentication, and only then allow the application to use the connection.

A certificate can pass steps 1–4 yet fail at step 5. This is a hostname mismatch error. Conversely, a certificate whose SAN matches the hostname must still be rejected if its certificate chain is untrusted, expired, or invalid for server authentication.

Installing a CA in a trust store must not be treated as sufficient to authenticate a server. The trust store answers "which CAs do I trust to issue certificates?"; hostname verification answers "does this certificate represent the exact server I intend to call?"

### Example of Two Distinct Errors

| Scenario | Certificate Chain | Hostname | Outcome |
|---|---|---|---|
| Trusted CA, matching SAN name, unexpired certificate | Valid | Matches | Acceptable if other checks also pass |
| Trusted CA, SAN is a different domain | Valid | Mismatch | Reject |
| Matching SAN name but untrusted CA | Invalid | Matches | Reject |
| Matching SAN name but expired certificate | Invalid | Matches | Reject |
| Certificate has CN only, lacks matching SAN | Insufficient identity under modern model | Cannot be properly verified | Reject |

## 4. Why Skipping Hostname Verification Creates a Vulnerability

Suppose an application sends a request to **api.bank.example**. An attacker may control a Wi-Fi network, DNS on a compromised network, a malicious proxy, or an on-path intermediary. The attacker presents a certificate for **attacker.example**, yet that certificate is signed by a CA trusted by the victim's device.

If the client checks only the CA signature and validity, it may accept the certificate. When hostname verification is performed properly, the client compares **api.bank.example** against SAN **DNS:attacker.example**, sees a mismatch, and aborts the handshake.

Situations that can lead to vulnerabilities include:

- Disabling name checking as a "quick fix" for certificate errors in staging or production.
- Using a trust manager that checks only the CA without checking endpoint identity.
- Writing a custom hostname verifier that always returns **true**.
- Allowing arbitrary self-signed certificates without binding hostname and trust anchor.
- Using an IP address or internal hostname different from the name represented by the certificate.
- Reusing a TLS connection across multiple targets without preserving exact endpoint identity.

Consequences go beyond passive eavesdropping. When a client accepts the wrong server, an attacker can harvest credentials, alter responses, replay or relay transactions, forge metadata, steal bearer tokens, and corrupt data.

## 5. Deriving the Reference Identifier from the Connection Target

The client must determine the name to verify before initiating TLS. For HTTPS, the usual source is the hostname in the URL requested by the application.

Examples:

| URL | Reference Identifier | Components Excluded from Hostname Matching |
|---|---|---|
| **https://api.example.com:8443/v1** | **api.example.com** | Scheme, port 8443, path /v1 |
| **https://www.example.com/** | **www.example.com** | Path / |
| **https://192.0.2.10/status** | IP **192.0.2.10** | Path /status |
| **https://[2001:db8::10]:9443/health** | IP **2001:db8::10** | Square brackets, port, and path |

Never derive the reference identifier from the IP address resolved by DNS. If an application calls **api.example.com** and DNS returns **192.0.2.10**, the identity to verify remains **api.example.com**. The IP address is merely routing information to reach the server.

Similarly, if **api.example.com** is a CNAME pointing to **edge-17.provider.net**, the client still verifies **api.example.com** per the original request. The target service's certificate must contain a SAN covering the alias name accessed by the user, or the proxy/CDN layer must present a matching certificate.

### Redirects

When an HTTP redirect takes a client from **https://a.example** to **https://b.example**, each TLS connection must verify the hostname against its respective target URL. Succeeding in verifying **a.example** does not grant trust to **b.example**.

Applications must also apply appropriate redirect policies regarding credentials. Never automatically forward tokens or sensitive headers to a different origin simply because the new origin's TLS connection is valid.

### Proxies

With an HTTP CONNECT proxy, the client establishes a tunnel to the proxy and then conducts TLS with the target server inside the tunnel. The certificate checked must still represent the target hostname in the URL. A proxy certificate is only used in an explicitly governed and trusted TLS interception model; it does not automatically replace the target server's identity.

## 6. SAN Is the Source of Server Identity

Subject Alternative Name (SAN) is the X.509 extension used to embed alternative identities in a certificate. For HTTPS and DNS names, clients check a SAN of type **dNSName**. When a URL uses an IP literal, the client needs a SAN of type **iPAddress**.

Illustrative SAN section:

~~~~text
X509v3 Subject Alternative Name:
    DNS:api.example.com
    DNS:admin.example.com
    DNS:*.svc.example.com
    IP Address:192.0.2.10
~~~~

The certificate above can represent two specific DNS names, one wildcard scope, and one IP address. Each reference identifier is matched against its corresponding SAN type.

Under the modern model described in RFC 9525, clients use identities in SAN. Do not issue server certificates containing only CN and expect clients to use CN as a fallback. Legacy libraries may still exhibit varying compatibility behaviors; new systems should issue full SANs and verify using modern clients.

### DNS Names and IP Addresses Are Not Interchangeable

Suppose a SAN contains:

~~~~text
DNS:192.0.2.10
~~~~

This is a DNS-ID string, not an IP-ID. It does not satisfy accessing a URL by IP **192.0.2.10**.

For a certificate to represent that IP, the SAN must contain an IP Address type with the corresponding binary address value. Conversely, if a client connects using hostname **api.example.com**, an IP SAN does not automatically substitute for a DNS SAN.

Never use reverse DNS or PTR records to turn an IP into a hostname and treat the PTR name as the requested identity. The reference identifier must come from the connection target and application policy.

## 7. DNS Name Matching Rules

For DNS-IDs, the client compares the reference name against one or more **dNSName** values in SAN per TLS hostname matching rules.

Key principles:

- DNS names are case-insensitive.
- Match full names along DNS labels, not arbitrary substring matching.
- Never treat **api.example.com.attacker.net** as matching **api.example.com**.
- Never strip or add labels to force a match.
- Use a consistent hostname canonicalization policy across the entire client.
- Never replace the requested hostname with a CNAME target or post-DNS-resolution IP address.

Examples:

| Reference Identifier | SAN | Outcome |
|---|---|---|
| **api.example.com** | **DNS:api.example.com** | Exact match |
| **API.EXAMPLE.COM** | **DNS:api.example.com** | Match under case-insensitive DNS rules |
| **api.example.com** | **DNS:admin.example.com** | Mismatch |
| **api.example.com.attacker.net** | **DNS:api.example.com** | Mismatch |
| **api.example.com** | **DNS:example.com** | Mismatch |

Never write custom comparison functions using **endsWith**, **contains**, or simple regexes. Those approaches easily accept domains with matching suffixes, dots, empty labels, or invalid wildcards. Use the hostname verifier from a trusted TLS library.

## 8. Wildcard Certificates

Wildcard certificates allow a single SAN to represent a group of hostnames within a specific scope. For example, **DNS:*.example.com** is commonly used for single-level hosts like **api.example.com** or **shop.example.com**.

Wildcards must be handled strictly:

- The **\*** may only be used as the entire leftmost label per wildcard matching rules.
- A wildcard matches only a single label.
- **\*.example.com** can match **api.example.com**.
- **\*.example.com** does not match **example.com**.
- **\*.example.com** does not match **v2.api.example.com**.
- Do not use partial wildcards such as **api*.example.com** or **\*api.example.com**.

Example table:

| Reference Identifier | Wildcard SAN | Outcome |
|---|---|---|
| **api.example.com** | **\*.example.com** | Match |
| **shop.example.com** | **\*.example.com** | Match |
| **example.com** | **\*.example.com** | Mismatch |
| **a.b.example.com** | **\*.example.com** | Mismatch |
| **api.example.net** | **\*.example.com** | Mismatch |
| **api-v2.example.com** | **api\*.example.com** | Not considered a valid wildcard |

Wildcards reduce the number of certificates to manage yet expand the blast radius when the private key is exposed. If a wildcard key is shared across multiple tenants or services, an incident in one place can affect every domain inside that scope.

Limit wildcards by zone and environment, separate private keys between production and non-production, manage access under least privilege, monitor issuance and replacement, and avoid using broad wildcards across distinct trust boundaries.

## 9. Internationalized Domain Names (IDNs)

Domains with Unicode characters can be represented in human-readable U-label form and punycode A-label form for DNS. Illustrative example:

~~~~text
U-label: bücher.example
A-label: xn--bcher-kva.example
~~~~

Clients and certificate issuance systems must apply the same IDNA policy to avoid two differing interpretations of one name. During matching, the TLS library should handle conversion and comparison per standard, typically using ASCII A-label form when representing DNS names on the wire.

Never write custom Unicode-to-punycode converters or strip lookalike characters manually. Unicode characters can look visually similar while having different code points; IDNA processing and safe display policies reduce confusion and domain spoofing risks.

In operations, verify domains are canonicalized at registration, certificate issuance, service discovery configuration, and on the client side. Do not let each component canonicalize under its own ad-hoc rules.

## 10. SNI Assists Certificate Selection, Not Hostname Verification

Server Name Indication (SNI) is a TLS extension allowing the client to send its intended server name in ClientHello. A single IP address can host multiple websites or TLS services; the server uses SNI to select the right virtual host, policy, and certificate.

For example, a load balancer might serve:

- **api.example.com**
- **admin.example.com**
- **static.example.com**

The client sends SNI **api.example.com**, and the server picks and returns the matching certificate. Upon receiving the certificate, the client must still verify that its SAN represents **api.example.com**.

SNI and hostname verification play different roles:

| Component | Question Solved |
|---|---|
| SNI | Which virtual host/certificate should the server pick for this connection? |
| Hostname verification | Does the returned certificate represent the hostname the client requested? |
| Certificate path validation | Does the certificate link to a trust anchor and satisfy trust policies? |
| TLS proof of possession | Did the server prove control over the corresponding private key? |

A client can send the right SNI yet still receive the wrong certificate due to load balancer misconfiguration. Conversely, a client sending the wrong SNI may cause the server to return a default certificate; hostname verification will catch it if the default certificate lacks the reference name.

SNI is not a signature attesting identity and does not make a certificate automatically trustworthy. For URLs using IP literals, clients typically do not send DNS SNI; if connecting by IP, verify IP-ID against an IP SAN.

## 11. Verification Flow in a TLS Connection

The diagram below shows the relationship between reference identifier, SNI, certificate, and connection acceptance decision:

~~~~mermaid
sequenceDiagram
    participant A as Client App
    participant T as TLS Client
    participant S as TLS Server
    A->>T: Request https://api.example.com
    T->>T: Extract reference identifier api.example.com
    T->>S: ClientHello + SNI api.example.com
    S->>T: Certificate chain + SAN
    T->>T: Verify chain, validity, and purpose
    T->>T: Match api.example.com against DNS-ID in SAN
    alt All checks succeed
        T->>S: Complete handshake
        T->>A: Provide TLS connection
    else Any check fails
        T-->>A: Report TLS error and close connection
    end
~~~~

Exact message sequences may vary by TLS version, authentication mechanism, and library. What matters for security is that the client only hands an authenticated connection to the application when all mandatory conditions pass.

Never allow the application to send data first and verify the hostname afterward. Verification must occur inside the handshake or trusted TLS client layer before the application uses the connection.

## 12. Hostname Verification in Multi-Layer Architectures

In systems with CDNs, API gateways, ingress, or reverse proxies, clearly define which identity each TLS hop authenticates.

~~~~mermaid
flowchart LR
    C[Client] -->|TLS 1: api.example.com| E[CDN / Edge]
    E -->|TLS 2: origin.internal.example| O[Origin service]
    O -->|TLS 3: inventory.internal.example| I[Inventory service]
~~~~

In this example:

- The client verifies the edge certificate against **api.example.com**.
- The edge verifies the origin certificate against **origin.internal.example**.
- The origin verifies the inventory certificate against **inventory.internal.example**.

Each TLS hop has its own reference identifier. Never take the external hostname and reuse it across all internal connections if services have distinct identities.

A common misconfiguration occurs when the edge connects to the origin by IP address and disables hostname verification because the origin certificate was issued for a DNS name. The proper approach is to preserve the origin's reference identifier, configure matching SNI, and verify the origin certificate's SAN against that name, even when the socket routes over an IP.

With service meshes or workload identities, systems may verify URI SANs against an identity format like SPIFFE. This is workload-level identity verification policy. Configure it explicitly and never confuse it with ordinary HTTPS DNS hostname verification.

## 13. Server Authentication vs. Mutual TLS

In standard one-way TLS, the client verifies the server certificate. The server does not require the client to prove identity via certificate during the handshake.

In mutual TLS (mTLS), both sides authenticate certificates:

- The client verifies the server certificate and server hostname.
- The server verifies the client certificate against trust policy, workload identity, or permitted client identities.

Client-side hostname verification does not replace the server checking the client certificate. Likewise, the server accepting the client certificate does not mean the client verified the server's hostname properly.

An mTLS system should explicitly define:

- Which trust anchors are used for server certificates and client certificates.
- Which identities are extracted from SAN.
- Whether DNS-ID, IP-ID, or URI-ID is permitted for each connection type.
- Which services are allowed to call which services.
- Workflows for certificate issuance, rotation, revocation, and auditing.

## 14. Secure Client Configuration

Prefer TLS libraries with default hostname verification enabled. When internal CAs are needed, add the exact CA or trust anchor to the trust store while keeping hostname checking intact.

### Python

In Python, **ssl.create_default_context()** creates a context with secure default certificate checking. When calling **wrap_socket**, pass the target hostname into **server_hostname**; this value both enables SNI for DNS hostnames and lets the library perform name checking.

~~~~python
import socket
import ssl

hostname = "api.example.com"
port = 443

context = ssl.create_default_context()

with socket.create_connection((hostname, port), timeout=5) as raw_socket:
    with context.wrap_socket(
        raw_socket,
        server_hostname=hostname,
    ) as tls_socket:
        print("TLS version:", tls_socket.version())
        print("Peer:", tls_socket.getpeercert())
~~~~

If using a private CA:

~~~~python
context = ssl.create_default_context(
    cafile="/etc/my-service/trust/internal-root-ca.pem"
)
~~~~

Never use **ssl._create_unverified_context()** or disable **check_hostname** to bypass certificate errors. If connecting via an IP literal, pass the IP literal as the reference identity and require a certificate with a matching IP SAN.

### Java 17

With Java HTTP Client, preserve default verification configuration and change trust material only when explicitly needed. The example below uses the default system trust store:

~~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class HttpsRequest {
    public static void main(String[] args) throws Exception {
        URI uri = URI.create("https://api.example.com/v1/health");

        HttpClient client = HttpClient.newBuilder()
                .build();

        HttpRequest request = HttpRequest.newBuilder(uri)
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request,
                HttpResponse.BodyHandlers.ofString()
        );

        System.out.println("HTTP status: " + response.statusCode());
    }
}
~~~~

If an application uses a custom **SSLContext** to trust an internal CA, it must still retain HTTPS endpoint identification. With a manually managed **SSLSocket**, set the endpoint identification algorithm before the handshake:

~~~~java
import javax.net.ssl.SSLParameters;
import javax.net.ssl.SSLSocket;
import javax.net.ssl.SSLSocketFactory;

public class VerifiedTlsSocket {
    public static void main(String[] args) throws Exception {
        String hostname = "api.example.com";
        int port = 443;

        SSLSocketFactory factory =
                (SSLSocketFactory) SSLSocketFactory.getDefault();

        try (SSLSocket socket = (SSLSocket) factory.createSocket(
                hostname,
                port
        )) {
            SSLParameters parameters = socket.getSSLParameters();
            parameters.setEndpointIdentificationAlgorithm("HTTPS");
            socket.setSSLParameters(parameters);

            socket.startHandshake();

            System.out.println("TLS protocol: "
                    + socket.getSession().getProtocol());
            System.out.println("Peer principal: "
                    + socket.getSession().getPeerPrincipal());
        }
    }
}
~~~~

When using low-level APIs, the developer is responsible for configuring all TLS parameters, trust managers, timeouts, SNI, and endpoint identification. Never add a custom **HostnameVerifier** that always returns **true** or ignores errors detected by endpoint identification.

### Go

Go verifies certificates and hostnames when **InsecureSkipVerify** is not enabled. You can explicitly set **ServerName** to configure the expected name and SNI:

~~~~go
package main

import (
    "crypto/tls"
    "fmt"
    "log"
)

func main() {
    config := &tls.Config{
        ServerName: "api.example.com",
    }

    conn, err := tls.Dial("tcp", "api.example.com:443", config)
    if err != nil {
        log.Fatal(err)
    }
    defer conn.Close()

    state := conn.ConnectionState()
    fmt.Println("TLS version:", state.Version)
    fmt.Println("Peer certificates:", len(state.PeerCertificates))
}
~~~~

Never enable **InsecureSkipVerify: true** in production to "just use encryption." If additional verification is needed, use **VerifyConnection** or an appropriate verification hook while retaining default verification, and test both success and failure paths.

### curl

curl verifies CA chains and hostnames by default:

~~~~bash
curl --fail --show-error https://api.example.com/health
~~~~

If the server uses an internal CA, specify the CA to trust:

~~~~bash
curl --fail --show-error \
  --cacert ./internal-root-ca.pem \
  https://api.internal.example/health
~~~~

Never use **-k** or **--insecure** as a permanent fix. That option disables certificate verification and can allow connecting to forged servers.

### OpenSSL for Diagnostics

You can use **s_client** to inspect certificates and test hostnames:

~~~~bash
openssl s_client \
  -connect api.example.com:443 \
  -servername api.example.com \
  -verify_hostname api.example.com \
  -verify_return_error \
  -CAfile ./roots.pem
~~~~

When testing URLs using IP literals, use **-verify_ip** with the exact IP. SNI selects the virtual host; **-verify_hostname** or **-verify_ip** is what enforces matching identity verification. The OpenSSL version and CA bundle used must match the environment being diagnosed.

Diagnostic commands do not replace testing inside the real application. Confirm that the application's actual library and runtime configuration perform hostname verification.

## 15. Dangerous Configurations to Eliminate

| Environment | Common Bypass | Risk |
|---|---|---|
| curl | **-k**, **--insecure** | Skips certificate verification |
| Python requests | **verify=False** | Does not verify CA or server identity |
| Python ssl | Disabling **check_hostname** or using unverified context | Can accept server with wrong identity |
| Go | **InsecureSkipVerify: true** | Disables default verification; faulty custom verify can let MITM through |
| Node.js | **rejectUnauthorized: false** | Accepts invalid certificates |
| Java | Trust manager trusting all certificates | Skips trust chain verification |
| Java | HostnameVerifier always returning **true** | Skips server hostname verification |

Some development teams create a **skipTlsVerify** flag to assist local environments. Such flags are easily enabled by mistake in production, inherited across configs, or triggered in untested code branches. If a local CA is needed, create a dedicated dev CA and install it in the dev environment's trust store. If a mock server is needed, use test certificates with SANs matching test hostnames.

Never turn hostname mismatch errors into ignorable warnings. If a system must support a legacy endpoint, determine the exact identity, issue a matching certificate, or establish a narrow, approved, time-bound, audited exception policy. Exceptions must never weaken other connections.

## 16. Common Errors and How to Diagnose Them

| Symptom | Possible Cause | How to Remediate |
|---|---|---|
| **hostname mismatch** | SAN does not contain the name the client is calling | Check URL, SAN, and actual certificate sent by endpoint |
| Fails only on a domain alias | Certificate has canonical name but lacks alias | Add alias to SAN or configure client to call the exact public hostname |
| Fails only when accessing by IP | Certificate has DNS SAN but lacks IP SAN | Use proper DNS name or issue certificate with IP SAN |
| Fails on one node in a cluster | That node is serving an old or default certificate | Check SNI routing and rollout state of each node |
| Fails after adding CDN | Edge returns certificate of another virtual host | Check SNI, hostname mapping, and CDN certificate config |
| Fails after DNS change | Client accesses new alias not yet in SAN | Retain reference hostname and add SAN prior to shifting traffic |
| OpenSSL succeeds but app fails | Differing trust stores, proxies, SNI, or runtimes | Run tests from exact host/container using exact CA/runtime |
| Browser succeeds but service fails | Differing trust stores or hostname policies across clients | Check CA bundle, proxy, and service libraries |
| Fails only in internal environment | Internal CA not installed or internal hostname lacks SAN | Update trust store and certificate per internal inventory |
| Certificate has right CN yet still fails | SAN lacks name or client does not use CN fallback | Reissue certificate with exact SAN |

### Ordered Diagnostic Procedure

1. Record the exact URL the application calls, including scheme, hostname, and port.
2. Identify the hostname the TLS client actually uses as reference identifier.
3. Check DNS resolution and network path to know which node or proxy receives the request.
4. Check the SNI sent and the actual certificate returned by the endpoint.
5. Read the certificate's SAN and confirm exact DNS-ID or IP-ID type.
6. Check validity, chain, EKU, trust store, and revocation policy.
7. Repeat the test from the exact container, host, runtime, and proxy of the application.
8. Check redirects, connection pools, and upstream configs if the failure occurs on one path only.
9. Fix SAN, SNI, trust store, or routing; deploy node-by-node and monitor handshakes.
10. Add regression tests so the error does not recur.

Never inspect a certificate at a single IP address and conclude the whole service is healthy. Load balancers, CDNs, and DNS round-robin can route different connections to nodes with differing certificates.

## 17. Certificate Lifecycle and Key Management

Hostname verification depends on the quality of identity data placed into certificates. Therefore, certificate and private key management workflows must remain consistent from issuance through revocation.

A typical workflow:

1. Service owner declares DNS names or IP addresses to represent.
2. System verifies domain control or address ownership per CA policy.
3. Generate key pair in an appropriate storage location; for sensitive systems, private keys can be generated and held in an HSM or key management service.
4. Generate CSR with accurate SANs; never put hostname in CN alone.
5. CA issues certificate per policy.
6. Deploy certificate chain and private key to the right TLS terminator.
7. Test hostname from real clients and network paths.
8. Monitor expiration dates, handshake errors, SAN changes, and private key usage.
9. On rotation, issue a new certificate with the approved identity set, deploying prior to old expiry.
10. On revocation or replacement due to compromise, update trust status and rotate private keys per incident plan.

Hostname verification only confirms the name in the certificate matches the name requested by the client. It does not prove the issuance process was sound, that the private key was unexposed, or that the user is authorized to call the API. Issuance controls, private key protection, authorization, and auditing remain essential.

### SAN Changes Must Be Governed Like Identity Changes

Adding a DNS name to a SAN allows the certificate to represent a new name. This can expand the access scope that private key can authenticate. Therefore, adding SANs requires a service owner, proof of name control, proper approval, and an audit trail.

Do not automatically add every hostname found in DNS into a SAN. A DNS record may exist for routing or testing purposes and does not imply the service is authorized to represent that name.

## 18. Testing Hostname Verification

A strong test suite must prove both valid cases and mandatory rejection cases.

| Test Case | Certificate or Reference | Expected Result |
|---|---|---|
| DNS exact match | Reference **api.example.com**, SAN **DNS:api.example.com** | Pass |
| Different DNS name | Reference **api.example.com**, SAN **DNS:admin.example.com** | Fail |
| Confusing suffix name | Reference **api.example.com.attacker.net**, SAN **DNS:api.example.com** | Fail |
| Single-label wildcard | Reference **api.example.com**, SAN **DNS:*.example.com** | Pass if client policy supports wildcards |
| Multi-label wildcard | Reference **v2.api.example.com**, SAN **DNS:*.example.com** | Fail |
| Non-leftmost wildcard | SAN **DNS:api.*.example.com** | Certificate/name rejected under wildcard rules |
| Apex domain | Reference **example.com**, SAN **DNS:*.example.com** | Fail |
| IP exact match | Reference **192.0.2.10**, SAN **IP:192.0.2.10** | Pass |
| IP with only DNS SAN | Reference **192.0.2.10**, SAN **DNS:192.0.2.10** | Fail |
| CN-only | Matching CN but lacks matching SAN | Fail under modern policy |
| CNAME alias | Reference is alias, SAN has only canonical target | Fail |
| Redirect to another host | New host not in SAN of new certificate | Fail on new connection |
| Expired certificate | Matching SAN but expired certificate | Fail |
| Untrusted CA | Matching SAN but untrusted chain | Fail |
| Wrong SNI | Server returns default certificate not matching reference | Fail |
| TLS interception proxy | Proxy presents certificate not trusted by policy or wrong hostname | Fail |

### Testing Across Multiple Layers

- Unit tests for logic deriving reference identifiers from URLs, including DNS names, IPv4, IPv6, and redirects.
- Integration tests using TLS test servers with diverse certificate fixtures.
- Negative tests confirming clients close connections on SAN mismatch.
- Tests on the exact runtime and trust store used in production.
- Tests through CDNs, load balancers, service meshes, or outbound proxies if present on the real path.
- Regression tests confirming config never accidentally enables **InsecureSkipVerify**, **verify=False**, or **rejectUnauthorized=false**.

Do not check only HTTP status codes. If hostname verification fails, the application must never send request bodies or credentials over that connection.

## 19. Practical Scenarios

### Scenario A: CNAME Pointing to a CDN Provider

An enterprise configures **shop.example.com** as a CNAME pointing to **tenant-42.cdn-provider.net**. Clients access **https://shop.example.com**.

The CDN must serve a certificate with a SAN covering **shop.example.com**. A certificate containing only **tenant-42.cdn-provider.net** does not satisfy the client's reference identifier, even when DNS resolution is completely accurate.

When diagnosing, inspect the certificate the edge returns upon receiving SNI **shop.example.com**, not just the certificate at the provider's internal hostname.

### Scenario B: Calling an Internal Service by IP

A service calls **https://10.20.4.12:9443** while the backend certificate contains only **DNS:orders.internal.example**.

If the client uses the IP literal as reference identifier, hostname verification must look for a matching IP SAN and will fail. Two design paths exist:

- Call **orders.internal.example**, letting DNS or service discovery resolve the name to the IP; the certificate carries the matching DNS SAN.
- If using an IP literal as endpoint identity is mandatory, issue a certificate with an IP SAN matching the address.

Never fix this by disabling hostname verification or writing a verifier that always returns success.

### Scenario C: Reverse Proxy Verifying Upstream

An API gateway receives requests from clients at **api.example.com**, then calls backend **orders.service.local**.

Clients verify the edge certificate against **api.example.com**. The gateway must verify the backend certificate against **orders.service.local**, configure matching SNI, and trust the internal CA per policy. If the gateway enables TLS encryption yet skips upstream hostname verification, an attacker on the internal network could impersonate the backend.

### Scenario D: Certificate Rotation

The old certificate for **payments.example.com** is about to expire. Operations issues a new certificate, yet the CSR only contains **CN=payments.example.com**, lacking a SAN.

Some legacy clients might still connect; modern clients reject it. Behavioral differences across environments create unpredictable failures. Issuance pipelines must validate SANs in both CSRs and signed certificates prior to rollout. Mark a rollout successful only after testing from real clients.

## 20. Implementation Checklist

### Design and Issuance

- [ ] Every endpoint has an explicit list of reference hostnames or IPs.
- [ ] Certificates have SANs covering the exact DNS names/IPs served.
- [ ] No reliance on CN-only certificates.
- [ ] Wildcards are limited to required scope and have owners.
- [ ] IDN names are canonicalized under a unified IDNA policy.
- [ ] All SAN additions have approval and audit trails.
- [ ] Private keys are stored, authorized, and rotated per policy.

### Client Configuration

- [ ] Hostname verification is enabled by default.
- [ ] SNI is configured properly for virtual hosting.
- [ ] Trust stores hold the exact CAs to trust.
- [ ] Custom trust managers do not bypass endpoint identity.
- [ ] Redirects verify the new hostname on each connection.
- [ ] DNS CNAMEs do not alter the reference identifier.
- [ ] IP literals are verified using IP SANs.
- [ ] No insecure flags are enabled in production.

### Operations and Testing

- [ ] Tested from the exact containers, runtimes, proxies, and trust stores.
- [ ] Negative tests exist for wrong SAN, missing SAN, invalid wildcard, and IP mismatch.
- [ ] Handshake failures are monitored by hostname and node.
- [ ] Certificates are checked across all edges/load balancers/replicas.
- [ ] Procedures exist for handling hostname mismatches and certificate rollouts.
- [ ] Regression tests prevent accidentally disabling TLS verification.

## 21. Self-Check Questions

**1. Should a certificate signed by a trusted CA whose SAN lacks the accessed hostname be accepted?**

No. A valid trust chain does not replace hostname verification. The client must reject because the certificate does not represent the reference identifier.

**2. Which hostname does the URL https://api.example.com:8443/orders use for checking?**

**api.example.com**. Port and path do not participate in hostname matching.

**3. DNS for api.example.com returns IP 192.0.2.10. May the client verify the certificate against that IP instead of the hostname?**

Not by default. The reference identifier remains **api.example.com**; DNS only supplies routing address info.

**4. Is a SAN with DNS:192.0.2.10 sufficient for a URL using an IP literal?**

No. IP addresses require an **iPAddress** type SAN, not a DNS-ID string.

**5. Does *.example.com match v2.api.example.com?**

No. A wildcard matches only one label at the permitted position.

**6. Does wildcard *.example.com match example.com?**

No. The apex domain lacks a sub-label for the wildcard to represent.

**7. Does SNI replace hostname verification?**

No. SNI helps the server pick a virtual host/certificate; the client must still verify the SAN of the returned certificate.

**8. A CNAME points from shop.example.com to tenant.cdn.net. Which name does the client verify?**

The client verifies **shop.example.com**, because that is the reference identifier in the original request.

**9. Should a certificate with only CN matching the hostname and lacking SAN be used for new systems?**

No. New systems must issue full SANs and use the modern verification model.

**10. If using mTLS, does hostname verification go away?**

No. The client still verifies the server certificate and hostname. The server verifies the client certificate under separate policy.

**11. Can you add an internal CA to the trust store and then disable hostname verification?**

No. Adding a CA only addresses the trust anchor. The client must still verify the certificate represents the right endpoint.

**12. On an HTTP redirect to a different hostname, can the initial hostname verification result be reused?**

No. The new connection must verify the certificate against the new hostname.

**13. Why is a custom verifier that always returns true dangerous?**

It removes endpoint identity checking and allows accepting another server's certificate, opening the door to MITM.

**14. If OpenSSL verification succeeds while the application fails, what should be checked?**

Compare runtime, CA bundle, proxy, SNI, actual hostname, returned certificate, and the application's TLS configuration.

**15. Does hostname verification prove the user is authorized to call the API?**

No. It authenticates server identity at the TLS layer. User/workload authentication and authorization must still be performed separately.

## 22. Conclusion

Hostname verification binds a TLS connection to the exact identity the application intends to access. The client derives the reference identifier from the request target, reads the DNS-ID or IP-ID in the certificate's SAN, and applies standard matching rules. SNI assists the server in choosing a certificate yet does not replace this check.

A secure deployment must retain default TLS library verification, issue accurate SANs, govern wildcards and aliases carefully, verify each TLS hop independently, and test cases that must be rejected. When a hostname mismatch occurs, fix the identity, certificate, or routing at its root cause; ignoring the error removes a vital layer of TLS protection.

## 23. References

- RFC 9525 — Service Identity in TLS: rules for reference identifiers, presented identifiers, and service identity verification in TLS.
- RFC 5280 — Internet X.509 Public Key Infrastructure Certificate and CRL Profile: X.509 certificate structure, SAN, certificate path validation, and CRLs.
- RFC 8446 — The Transport Layer Security (TLS) Protocol Version 1.3: TLS 1.3 handshake and server authentication mechanisms.
- RFC 6066 — Transport Layer Security (TLS) Extensions: Server Name Indication (SNI).
- Official documentation of the TLS library/runtime in use: Python ssl, Java JSSE/HttpClient, Go crypto/tls, OpenSSL, and curl.
