# Client Certificate

## 1. What Problem Does a Client Certificate Solve?

A **client certificate** is a digital certificate presented by a client to participate in authentication with a receiving party. In TLS, it is typically an X.509 certificate containing a public key along with information signed by a certificate issuer.

The crucial point is not that the client can send a certificate file. Certificates can be copied because public-key contents are not secret. The client must also prove the ability to use the **corresponding private key** according to the protocol.

For example, a payment-processing service calls the Orders API:

```text
payments-worker
    holds private key
    has certificate issued by an accepted CA
           |
           | TLS with client authentication
           v
Orders API
    verifies evidence
    maps to workload principal
    checks permissions on the request
```

A client certificate helps answer "which credential does the other end of this connection control?". To become a complete IAM design, the system must also determine which principal that credential belongs to, whether it is active, and what actions it is allowed to perform.

A client can be an application, workload, device, or software using a human's credential. The word "client" here describes a communication role, not a business customer or a specific individual.

## 2. Distinguishing Certificate, Private Key, and Principal

| Component | Role | Primary Protection Requirement |
|---|---|---|
| Private key | Generates cryptographic evidence per protocol | Do not expose or allow unauthorized parties to use it |
| Public key | Used to verify corresponding evidence | Preserve accurate trust binding to the principal |
| Certificate | Binds public key to issuer-signed information | Verify issuer, validity period, intended usage, and policy |
| Certificate chain | Supports building a trust path to a trust anchor | Validate certification path per policy |
| Principal | Internal identity of a user, workload, or device | Manage state, owner, and permissions |
| Trust anchor | Starting point of trust configured by the verifier | Add or modify only through authorized processes |

A certificate does not contain a private key as part of the X.509 structure. A bundle file like PKCS#12 can hold both a private key and a certificate chain; therefore, never assume a `.p12` file is "just a certificate so it can be shared."

A PEM file is also merely a text encoding or packaging format. It can hold a certificate, a private key, or multiple items. Inspect contents and object types rather than classifying sensitivity solely by file extension.

### This Is Usually a Possession Factor

When a client proves control of a private key, the mechanism typically represents "something you have." If the key resides in a copyable file, anyone with a copy and permission to use it can act as that same credential.

Keeping private keys in hardware can restrict key export, yet you must still protect key-usage permissions and the calling environment. "Non-exportable key" does not mean compromised software cannot request signing when it holds sufficient access.

A client certificate also does not automatically create MFA. If a PIN or biometric is required to activate an authenticator, you must evaluate how they combine, the protection boundaries, and the evidence the system actually verifies. A password protecting a file and a certificate both used automatically by a background process must not be counted as MFA merely because two configurations exist.

## 3. Fields to Understand in an X.509 Certificate

A client certificate may contain:

| Field or Extension | Meaning in Design |
|---|---|
| Subject | Subject name or attributes per CA profile |
| Subject Alternative Name — SAN | Alternative names, usable for representing identities per profile |
| Issuer | Issuing authority information |
| Serial number | Certificate identifier within the issuer's scope |
| Subject public key | Subject's public key |
| Not Before, Not After | Validity time interval |
| Key Usage — KU | Permitted key usages |
| Extended Key Usage — EKU | Extended intended usages |
| Basic Constraints | Whether it is a CA certificate and related constraints |
| Issuer signature | Protects certificate contents and links to the issuer |

EKU `clientAuth` represents TLS client authentication usage. If a certificate includes both KU and EKU, the usage must match both rather than checking only one extension. [RFC 5280, Extended Key Usage](https://www.rfc-editor.org/rfc/rfc5280.html#section-4.2.1.12).

Using SAN URI, SAN DNS, or another field to map a client principal must be defined by the system's certificate profile. Do not assume every TLS stack automatically knows which URI represents your application's internal account.

Illustrative information example:

```text
Issuer: Example Production Workload CA
Serial: 41A7
SAN URI: urn:example:workload:orders-importer
Extended Key Usage: TLS Web Client Authentication
Validity: a time period defined by issuance policy
```

The above merely illustrates the intent of a profile, not a real certificate.

### CN, Fingerprint, and Serial Serve Different Roles

- Common Name is not a universal identity key; it can collide or change across issuance processes.
- A fingerprint identifies the contents of one specific certificate; it usually changes when a new certificate is issued.
- Serial numbers must be interpreted within the scope of the issuer.
- An internal principal can remain stable while its certificates and keys are rotated.

If a service uses a fingerprint to pin a specific certificate, replacing the certificate requires updating that association through a controlled process. Do not silently switch to "trust any certificate from the same CA" just to avoid the update step.

## 4. Conceptual mTLS Flow

In standard HTTPS, the client verifies the server's identity per TLS mechanisms and client policy. With **mutual TLS — mTLS**, the server also requests and verifies client certificate authentication.

Illustrative flow for a TLS 1.3 handshake with mutual certificate authentication:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: ClientHello
    S->>C: Handshake parameters and CertificateRequest
    S->>C: Server Certificate and proof
    Note over C: Verify server against trust and target hostname
    C->>S: Client Certificate and proof
    Note over S: Verify client against trust and policy
    C->>S: Complete corresponding handshake steps
    C->>S: Application requests over established channel
    Note over S: Map principal and check permissions
```

This is a conceptual diagram that merges multiple messages and does not depict exact message ordering, encryption, or protocol variants.

In TLS 1.3, `CertificateVerify` provides evidence that the endpoint controls the private key corresponding to the certificate while protecting related handshake contents. Sending a certificate without valid proof does not complete certificate authentication. [RFC 8446, Certificate Verify](https://www.rfc-editor.org/rfc/rfc8446.html#section-4.4.3).

Applications should not invent a "send certificate in JSON and consider it authenticated" scheme. Receiving a certificate in a request body gives the server only public data; there is no proper proof that the sender controls the key.

### mTLS Does Not Remove Server Verification Requirements

Clients must still verify the server, including trust and endpoint hostname, using appropriate mechanisms. The client having a certificate is no reason to disable hostname verification or accept all server certificates.

A client certificate is also not a key used directly to encrypt every byte of application data. TLS combines protocol mechanisms to establish and protect the channel; do not imagine the server simply takes the client's public key and encrypts the entire HTTP response with it.

## 5. A Valid Certificate Does Not Mean the Client Is Authorized

Decisions can be separated into three layers:

```text
Layer 1: Protocol authentication
    Are the key proof and handshake valid?

Layer 2: Credential trust and identity mapping
    Is the certificate accepted by policy?
    Which principal does it map to?

Layer 3: Authorization
    Is the principal allowed to perform this action,
    on this resource, within this tenant?
```

A certificate with a valid trust chain from an internal CA might belong to another workload or another environment. If the server grants all permissions just because the chain is valid, the permission scope will be wider than designed.

For example, a CA issues certificates for both `report-generator` and `orders-importer`. The Orders API should grant importer permission to import orders, not report generator. "Same CA" does not mean "same principal" or "same permissions."

### Checks Needed in an Acceptance Policy

The design must clearly assign components responsible for:

- Building and validating the certification path to an allowed trust anchor.
- Checking time validity and related constraints.
- Checking permitted key usage, algorithms, and accepted profiles.
- Handling revocation status per policy.
- Verifying expected client identity or registration.
- Mapping to an active principal.
- Enforcing permissions on requests and resources.

Do not check only the leaf certificate's signature and conclude the chain is valid. Nor treat calling an API that checks expiration dates as completing certificate validation.

## 6. Model for Mapping to an IAM Identity

One way to manage the relationship:

```text
Authenticated certificate
      |
      v
Read identifier per permitted certificate profile
      |
      v
Credential registration / identity mapping
      |
      v
Internal principal
      |
      v
Status + environment + tenant + permissions
```

Illustrative descriptor data:

```yaml
principal:
  id: workload-orders-importer
  type: workload
  owner: team-orders
  environment: production

certificateProfile:
  acceptedIssuerGroup: production-workload-ca
  identityField: san-uri
  expectedIdentity: urn:example:workload:orders-importer

authorization:
  tenantScope: assigned-tenants
  permissions:
    - orders.import
```

This is an illustrative schema, not a configuration loadable directly into every product.

Certificate identifiers must be compared under explicit rules. If reading a Subject DN, do not split strings on commas yourself or use substring checks like `contains("admin")`. Name encoding, attribute ordering, or special characters can break such checks.

In a multi-tenant platform, mapping must prevent a holder of a tenant Alpha certificate from becoming a Beta principal. Trust in CAs and authority to issue tenant identities need constraints; do not merely trust an arbitrary `tenantId` field sent by the request.

### Devices and Humans Need Separate Contexts

A certificate issued to a laptop can prove device identity, not the identity of the person currently using the laptop. A certificate belonging to a workload usually proves workload identity, not the end user it is serving.

If a request needs both service identity and user-delegated permissions, the design must preserve both contexts. Do not replace end-user identity with machine identity and bypass the user's permissions on data.

## 7. Provisioning and Protecting Private Keys

The lifecycle starts before the server sees any certificate:

1. Define principal, owner, environment, and intended usage.
2. Generate the key pair in a policy-approved location.
3. Create a certificate signing request and required evidence.
4. The issuer verifies authority to request that identity.
5. Issue the certificate matching profile and lifetime.
6. Register the mapping, deploy the credential, and verify operation.
7. Monitor, renew, revoke, and remove at end of lifecycle.

A Certificate Signing Request — CSR — does not by itself prove the requester is authorized to use every name inside it. The issuer must verify entitlement to the requested identity; otherwise, a client could request a certificate carrying a privileged identity that does not belong to it.

Distinguish proving key possession during issuance from proving a workload or user is authorized to receive that identity.

### Key Storage Location Is a Security Decision

Keys can be stored in managed keystores, hardware, protected runtimes, or dedicated credential components. Each choice carries different trust assumptions and operational characteristics.

Points to clarify:

- Which process or person is allowed to use the key.
- Whether the key can be exported, copied, or backed up.
- How the credential is delivered to the workload.
- Whether logs, core dumps, or support systems could expose the key.
- When a workload is deleted, where the credential still persists.
- In an emergency, who can disable it.

Never put private keys or key-containing files into repositories, shared images, documentation guides, or support tickets. Keystore passwords must also be managed as secrets; storing them right beside the file under the same read permissions may fail to establish the intended protection boundary.

### Do Not Mindlessly Share One Key Across All Instances

A shared credential makes identifying the misbehaving instance and revoking selectively harder. Issuing credentials per workload or per instance depending on architecture helps bound blast radius, though it also requires suitable provisioning and rotation mechanisms.

What matters is making an intentional choice, keeping an inventory, and knowing what happens if one key copy is compromised.

## 8. Keystores and Truststores in Java

In JSSE, two roles must be distinguished:

- Client **key material** consists of the private key and corresponding certificate chain, used by the key manager.
- Client **trust material** helps decide server acceptance, used by the trust manager.

Keystore and truststore are role descriptions; they do not have to be different file formats. Both can use PKCS#12 format.

On an mTLS server, the server also has its own key material and trust material for verifying clients. A client's truststore does not substitute for the server's truststore that accepts clients. [Oracle JSSE Reference Guide](https://docs.oracle.com/en/java/javase/25/security/java-secure-socket-extension-jsse-reference-guide.html).

### Example Creating an HTTP Client with SSLContext

The following snippet illustrates loading two pre-provisioned PKCS#12 stores. Password arguments are supplied by the application's secrets-management mechanism; the example contains no real certificates or secrets.

```java
import java.io.IOException;
import java.io.InputStream;
import java.net.http.HttpClient;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.GeneralSecurityException;
import java.security.KeyStore;
import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLParameters;
import javax.net.ssl.TrustManagerFactory;

final class MutualTlsClientFactory {

    static HttpClient create(
            Path clientStore,
            char[] storePassword,
            char[] keyPassword,
            Path serverTrustStore,
            char[] trustStorePassword)
            throws IOException, GeneralSecurityException {

        KeyStore keys = KeyStore.getInstance("PKCS12");
        try (InputStream in = Files.newInputStream(clientStore)) {
            keys.load(in, storePassword);
        }

        KeyStore trust = KeyStore.getInstance("PKCS12");
        try (InputStream in = Files.newInputStream(serverTrustStore)) {
            trust.load(in, trustStorePassword);
        }

        KeyManagerFactory kmf = KeyManagerFactory.getInstance(
                KeyManagerFactory.getDefaultAlgorithm());
        kmf.init(keys, keyPassword);

        TrustManagerFactory tmf = TrustManagerFactory.getInstance(
                TrustManagerFactory.getDefaultAlgorithm());
        tmf.init(trust);

        SSLContext context = SSLContext.getInstance("TLS");
        context.init(kmf.getKeyManagers(), tmf.getTrustManagers(), null);

        SSLParameters parameters = new SSLParameters();
        parameters.setEndpointIdentificationAlgorithm("HTTPS");

        return HttpClient.newBuilder()
                .sslContext(context)
                .sslParameters(parameters)
                .build();
    }
}
```

This is an integration illustration, not a complete production configuration, and was not executed in the lesson environment. It does not implement key provisioning, hot reload, complex alias selection, application authorization checks, or full revocation policy configuration.

Points to check when using this approach:

- The client store holds a private key entry and matching certificate chain.
- The truststore contains the right trust anchor for the target server.
- TLS providers, algorithms, and protocol versions comply with environment policy.
- Hostname verification is not disabled elsewhere.
- If multiple keys exist, the credential selection mechanism matches server requirements.
- File read permissions and password array lifecycles are managed.
- A way exists to update credentials for clients, connection pools, and TLS sessions on key rotation.

Never fix certificate errors with a trust manager that accepts all certificates. That removes the trust boundary mTLS is meant to protect.

## 9. When TLS Terminates at a Reverse Proxy or Gateway

There are two different architectures:

```text
A. Client -------- mTLS -------- Backend
   Backend directly verifies client authentication.

B. Client -- mTLS -- Gateway -- internal channel -- Backend
   Gateway verifies client; Backend receives result via a trust contract.
```

In option B, the backend does not directly observe the client's TLS session. It must know how trustworthy identity details forwarded by the gateway are and what paths could bypass the gateway.

If passing a header like `X-Client-Identity` or certificate information, the design must:

1. Strip or overwrite corresponding headers from external requests.
2. Allow only trusted parties to produce forwarded information.
3. Protect and authenticate the gateway-to-backend channel.
4. Block direct backend calls that bypass the authentication point.
5. Preserve verification details and policy scope needed by the backend.
6. Document whether the backend trusts the original client identity or only the gateway identity.

Sending PEM inside a header does not by itself turn the header into mTLS evidence. It can still be caller-supplied data unless backed by a protected forwarding contract.

If a gateway calls multiple backends using the gateway's own certificate, backends inherently authenticate the gateway at the TLS layer rather than individual external clients. Preserving original identity or user delegation requires an explicit additional mechanism.

## 10. Client Certificates and OAuth Are Not the Same Mechanism

mTLS can be used directly between two services without OAuth. mTLS can also be used inside an OAuth architecture.

RFC 8705 distinguishes two mechanisms:

- OAuth client uses mTLS to authenticate with the authorization server.
- Access token is bound to a certificate so the resource server checks the presenter of the token.

Both mechanisms can work together, yet they do not automatically always accompany each other. A token obtained over an mTLS connection does not automatically become a certificate-bound token. [RFC 8705, Introduction](https://www.rfc-editor.org/rfc/rfc8705.html#section-1).

For example:

```text
OAuth client
    -- mTLS --> Authorization server
    <-- access token --

OAuth client
    -- token + proof per required mechanism --> Resource server
```

If implementing certificate-bound tokens, the resource server must verify the token-to-certificate binding per protocol. Checking only the token signature and expiration is insufficient for that binding condition.

Even with token binding, audience, scopes or permissions, and resource authorization are still required. mTLS does not automatically grant permission to read all data an API serves.

### Self-Signed Certificates Require a Trust Context

Self-signed certificates are not automatically trusted by every server. Yet that does not mean every usage is invalid. For example, RFC 8705 includes a method using registered self-signed certificates under the corresponding mechanism.

The deciding factor is which trust relationship or registration was established and what evidence is verified. "Self-signed" is no reason to accept arbitrary keys submitted by clients.

## 11. Renewal, Expiration, and Revocation

Three operations serve different purposes:

| Operation | Purpose |
|---|---|
| Renewal | Issuing a new certificate to maintain usability |
| Key rotation | Replacing the key pair and related credential |
| Revocation or disablement | Preventing continued acceptance of a credential or principal |

Renewal may use a new key or follow whatever policy allows; never assume every new certificate issuance rotated the private key.

### A Controlled Renewal Workflow

Implementation example:

1. Issue new key and certificate per policy.
2. Verify identity mapping and ensure permissions did not expand.
3. Deploy the new credential to authorized clients.
4. Verify servers accept the new credential.
5. Shift traffic and monitor errors.
6. End the acceptance window for the old credential as planned.
7. Remove old keys, certificates, and registrations in the relevant places.

If an overlap window is needed, it must have bounds and inventory. "Temporarily keeping old credentials" without an end condition increases the number of valid credentials unexpectedly.

### Expiration Is Not Emergency Revocation

Short-lived certificates shorten how long a credential can remain usable in some models, yet they do not replace all needs for premature invalidation. When a key is exposed, waiting for `Not After` may exceed incident response goals.

Design must decide whether CRL, OCSP, or other credential status checks are used, where they run, how fresh they are, and how unreachable status endpoints behave. Never assume every library or TLS stack enables revocation checks matching organizational requirements by default.

Similarly, "locking an internal account" and "revoking a certificate at the CA" are two layers that can work together. If the backend checks active principal state on requests, it can deny at the application layer per policy, though that does not prove all other systems have stopped trusting the certificate.

## 12. Open Connections and TLS Sessions Must Factor Into the Lifecycle

Never assume every HTTP request always re-runs the full handshake and certificate validation.

One TLS connection can serve many requests. Connection pools can hold connections for a long time; session resumption mechanisms also have their own policies and state.

Consequently, a just-revoked certificate or just-disabled principal does not instantly close every open connection. Revocation targets must account for:

- Principal or permission status checks per request.
- Connection hold times and how related connections are closed.
- Session resumption policies and session ticket lifetimes.
- Caches for mappings, revocation status, and trust configuration.
- Connections traversing proxies, meshes, or gateways.
- Ability to update credentials on running instances.

For example, an organization requires a locked workload to lose API access within at most 60 seconds. A design checking certificates only at handshake while keeping connections open for hours has not proven that requirement.

The 60-second figure here is a hypothetical target illustrating how requirements are stated. Enforcement mechanisms must be chosen and measured on the actual system.

## 13. Audit and Operations

An audit record should suffice for reconciliation:

```text
eventTime
connectionOrRequestReference
authenticatedPeerReference
certificateIssuerReference
certificateSerialOrFingerprint
mappedPrincipalId
environment
targetTenant
action
authorizationDecision
reasonCode
policyVersion
```

Never log private keys, keystore passwords, or secret contents. Certificates can hold identifying data or sensitive metadata; do not expose full details to every dashboard user merely because they are not private keys.

Useful operational metrics include:

- Credentials nearing expiration by owner and environment.
- Handshake errors by cause category.
- Principal mapping failures after TLS succeeds.
- Old credentials still in use past cutover time.
- Configuration sources that have not received trust or revocation updates.
- Latency from disablement decision to confirmed rejection.

TLS errors can occur before an HTTP request reaches the application. Looking solely at application logs can miss errors at the load balancer or TLS endpoint.

Separate protocol errors, trust errors, certificate profile errors, identity mapping errors, and authorization errors. If every failure displays "invalid certificate," investigation becomes hard and tempts overly broad trust exceptions.

## 14. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Sending a certificate in JSON and treating it as login | Fails to prove control of the private key | Use an appropriate authentication protocol |
| Trusting all certificates from the same CA with the same rights | Conflates credential trust with authorization | Separate principal mapping and policy |
| Checking Subject contains "admin" for permissions | Easy to mis-map or escalate privileges | Use controlled profiles and identifiers |
| Copying one key across all environments | Hard to isolate development and production | Separate credentials, trust, and owners |
| Disabling server checks when client has a certificate | Loses protection of server identity | Keep server and hostname verification active |
| Accepting certificate headers from any request | Lets external callers self-assert identities | Protected gateway-to-backend contract |
| Relying solely on expiry for key compromise | Credential remains usable too long | Design invalidation and measure enforcement |
| Rotating certificate without updating pinning | Client or server rejects the new credential | Tested rotation and mapping plan |
| Equating mTLS with human MFA | Claims assurance beyond evidence | Evaluate actual factors and authenticators |
| Viewing mTLS as full business protection | Misses tenant, permission, and input controls | Continue enforcing authorization and app controls |

## 15. Scenario-Based Self-Check

**Scenario 1 — Only the certificate file is held.** Someone obtains a workload's public certificate without access to its private key. Explain why a copy of the certificate is insufficient to complete key-control proof in TLS.

**Scenario 2 — Same CA, different principals.** Reporting service holds a valid certificate from the same CA as Orders importer. It calls the order-import endpoint. TLS may succeed, yet authorization must deny if the principal lacks permission.

**Scenario 3 — Certificate is replaced.** Principal stays the same while certificate and fingerprint change. Identify which identity mapping should stay stable, which registration needs updating, and until when the old credential remains valid.

**Scenario 4 — mTLS terminates at the gateway.** Backend receives `X-Client-Identity`. List the evidence and controls needed before trusting that header. Determine what happens if a path bypasses the gateway.

**Scenario 5 — Key compromised while connection pools are open.** Identify the revocation points, caches, connections, and sessions to address. Do not stop the plan at marking the certificate revoked in one place.

**Scenario 6 — Obtaining an OAuth token over mTLS.** May the resource server automatically treat that token as certificate-bound? Check issuance mechanics, binding data, and token usage policy.

Client certificates deliver value when certificates, key proof, trust relationships, identity mapping, and access permissions are designed together. When reviewing a system, always clarify whom the certificate represents, where the private key is protected, who verifies it, and under what conditions the credential ceases to be accepted.
