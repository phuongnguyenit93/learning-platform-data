# Requesting Certificates by Domain, SAN, and TTL with Spring Vault

## 1. Objective and real-world scenario

In Java systems using HTTPS or mTLS, each service needs an **X.509 certificate** verifying its identity. **HashiCorp Vault PKI Secrets Engine** can issue certificates from a configured CA, while **Spring Vault** lets Java call Vault through **VaultTemplate/VaultOperations** using a workload identity. This allows a service to request certificates for allowed domains, Subject Alternative Names (**SAN**), and validity lifetimes (**TTL**) without configuring a static long-lived certificate.

This lesson focuses on certificate issuance requests using an internal example:

- **Common Name (CN):** api.example.internal.
- **DNS Subject Alternative Names (DNS SAN):** api.example.internal and api-alt.example.internal.
- **Requested TTL:** 12 hours.
- **PKI mount:** pki; **issuance role:** server-int.
- **Application:** a Spring Boot service needing a TLS server certificate.

The domain names are for illustration only. In real environments, replace them with the DNS names the application actually serves and that the PKI role allows.

After this lesson, you will understand how to configure issuance policies in Vault, use **VaultPkiOperations.issueCertificate(...)**, inspect actual validity periods on the certificate, verify DNS SANs, and avoid exposing the private key.

## 2. Three primary parameters: CN, SAN, and TTL

| Parameter | Meaning during issuance | Notes |
| --- | --- | --- |
| **CN / common_name** | Identifier in the Subject field of the certificate, e.g., api.example.internal. | Modern TLS clients verify hostnames primarily via **SAN**; CN alone is insufficient in many cases. |
| **DNS SAN / alt_names** | List of additional or alternative DNS names the certificate permits, e.g., api-alt.example.internal. | Each name must comply with the **PKI role** policy. In the example, CN is also included in DNS SAN for explicit hostname checking. |
| **IP SAN / ip_sans** | IP address included in Subject Alternative Name. | Use only if clients genuinely connect by IP and the role permits it; an IP is not a DNS SAN. |
| **URI SAN / uri_sans** | URI-formatted identity, sometimes used in service identity systems. | Requires an appropriate URI SAN policy on the role. |
| **TTL** | Requested validity duration for the certificate, e.g., 12h. | Constrained by role max TTL, PKI configuration, and CA/issuer lifetime. |

**CN does not replace SAN.** When a client connects to **api-alt.example.internal**, it checks whether that name is present in the certificate's DNS SANs. Even when CN is **api.example.internal**, connecting to the secondary name is valid for hostname verification if the SAN contains that secondary name and the trust chain and other TLS checks pass.

**TTL is not the Vault token TTL.** The application token has its own lifetime and access policy; certificate validity is recorded in the X.509 **notBefore** and **notAfter** fields. Token expiration does not immediately expire an already-issued certificate; conversely, certificate expiration does not automatically expire the token.

### Certificate issuance request flow

~~~mermaid
sequenceDiagram
    participant Workload as Spring Boot workload
    participant Spring as VaultTemplate / VaultPkiOperations
    participant Vault as Vault PKI
    participant TLS as TLS listener

    Workload->>Spring: CN + DNS SAN + TTL (12h)
    Spring->>Vault: POST /v1/pki/issue/server-int
    Note over Spring,Vault: Workload token has update permission on issue path
    Vault->>Vault: Validate role, SAN, TTL, issuer
    Vault-->>Spring: Certificate + private_key + CA chain
    Spring-->>Workload: CertificateBundle
    Workload->>Workload: Verify SAN and notAfter
    Workload->>TLS: Install certificate and private key securely
~~~

The key point is that **the Vault role determines which names are allowed to be issued**. Never infer that an application can request any CN, SAN, or TTL merely because it successfully authenticated to Vault.

## 3. Preparing the PKI engine, issuer, and role

The example assumes an administrator has enabled **pki** and configured a CA/issuer capable of signing certificates for **example.internal**. Building root CAs, intermediate CAs, trust chains, CRLs, and OCSP belongs to PKI administration; real environments should follow organization-approved CA/issuer procedures.

To check mounts with administrative permissions:

~~~bash
vault secrets list

# Only perform this step if the pki mount does not already exist:
vault secrets enable -path=pki pki
~~~

Enabling the secrets engine **is not enough** to issue certificates; a valid CA/issuer and issuance path must be configured before calling the issue API.

An administrator can create the demo role as follows:

~~~bash
vault write pki/roles/server-int \
  allowed_domains="example.internal" \
  allow_subdomains=true \
  allow_bare_domains=false \
  allow_ip_sans=false \
  ttl="24h" \
  max_ttl="72h"
~~~

Meaning of the issuance policy:

- **allowed_domains="example.internal"** together with **allow_subdomains=true** allows matching subdomains such as **api.example.internal** and **api-alt.example.internal**.
- **allow_bare_domains=false** forbids requesting the bare apex name **example.internal**.
- **allow_ip_sans=false** blocks arbitrary IP SANs in this example.
- **ttl=24h** is the role's default lifetime when the request omits a TTL.
- **max_ttl=72h** caps the lifetime accepted by the role; a **12h** request falls within this limit.

The role is only part of the policy: the issuer must be valid with sufficient remaining lifetime, and the application must be authorized to call the right endpoint.

Example HCL policy dedicated to a workload authorized to issue certificates via role **server-int**:

~~~hcl
path "pki/issue/server-int" {
  capabilities = ["update"]
}
~~~

The administrator attaches this policy to the configured workload authentication method (e.g., Kubernetes auth or AppRole). The application only needs **update** permission on the issuance endpoint for its role; it does not need permissions to create CAs, modify roles, read CA private keys, or issue admin tokens.

**Do not use a root token in the application.** Nor should you enable options that allow issuing any domain as a quick workaround for configuration errors, as that breaks the role's identity boundaries.

## 4. Testing the request with the Vault CLI

Before writing Java code, an administrator or test workload can call the same endpoint using the Vault CLI:

~~~bash
vault write -format=json pki/issue/server-int \
  common_name="api.example.internal" \
  alt_names="api.example.internal,api-alt.example.internal" \
  ttl="12h" \
  | jq '{
      serial_number: .data.serial_number,
      certificate_present: (.data.certificate != null),
      private_key_present: (.data.private_key != null),
      ca_chain_length: (.data.ca_chain | length)
    }'
~~~

The command above prints only non-sensitive metadata and **does not print the private key**. The **alt_names** parameter is a comma-separated string of DNS/email SANs in Vault's API; **ip_sans** and **uri_sans** require separate fields.

To inspect CN, SAN, and validity dates on the newly issued certificate:

~~~bash
vault write -format=json pki/issue/server-int \
  common_name="api.example.internal" \
  alt_names="api.example.internal,api-alt.example.internal" \
  ttl="12h" \
  | jq -r '.data.certificate' \
  | openssl x509 -noout -subject -dates -ext subjectAltName
~~~

Example of the observable output (exact timestamps vary with request time):

~~~text
subject=CN = api.example.internal
notBefore=...
notAfter=...
X509v3 Subject Alternative Name:
    DNS:api.example.internal, DNS:api-alt.example.internal
~~~

The two CLI commands **issue two distinct certificates**, because every call to the issue endpoint creates a new issuance. In real applications, manage the lifecycle and store the issued material safely. Do not repeat an issue request merely to re-read fields that could have been saved/checked from the initial issuance.

**Security note:** the **issue** endpoint returns **private_key** as sensitive data alongside the certificate; do not print the full JSON to the console, logs, crash reports, or files committed to Git. The public certificate may be inspected, but the private key must be protected as a secret.

## 5. Sending CN, SAN, and TTL from Java with Spring Vault

The Spring application requires the **org.springframework.vault:spring-vault-core** dependency (directly or via the appropriate dependency configuration) and a **VaultOperations** bean configured with the Vault endpoint, TLS trust, and workload authentication. In Spring Cloud Vault, use the project's active configuration and authentication setup to provide this bean.

Spring Vault offers two core components:

- **VaultOperations.opsForPki("pki")** returns the PKI access API at the **pki** mount. If using the default mount, you can call **opsForPki()**.
- **VaultCertificateRequest** represents a request with **commonName**, **altNames**, and **ttl**, after which **VaultPkiOperations.issueCertificate(roleName, request)** sends the request and returns a **VaultCertificateResponse**.

Service example:

~~~java
import java.security.cert.CertificateException;
import java.security.cert.X509Certificate;
import java.time.Duration;
import java.util.List;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultPkiOperations;
import org.springframework.vault.support.CertificateBundle;
import org.springframework.vault.support.VaultCertificateRequest;
import org.springframework.vault.support.VaultCertificateResponse;

@Service
public class ServiceCertificateIssuer {

    private static final String ROLE = "server-int";
    private static final String COMMON_NAME = "api.example.internal";

    private final VaultPkiOperations pki;

    public ServiceCertificateIssuer(VaultOperations vaultOperations) {
        this.pki = vaultOperations.opsForPki("pki");
    }

    public CertificateBundle issue() throws CertificateException {
        VaultCertificateRequest request = VaultCertificateRequest.builder()
                .commonName(COMMON_NAME)
                .altNames(List.of(
                        COMMON_NAME,
                        "api-alt.example.internal"))
                .ttl(Duration.ofHours(12))
                .build();

        VaultCertificateResponse response =
                pki.issueCertificate(ROLE, request);

        // getRequiredData() throws an error if the response does not contain a bundle.
        CertificateBundle bundle = response.getRequiredData();

        // Verify the certificate is currently within its validity period.
        X509Certificate x509 = bundle.getX509Certificate();
        x509.checkValidity();

        // Return only to the internal component authorized to install the TLS certificate.
        return bundle;
    }
}
~~~

In this example:

1. **commonName(COMMON_NAME)** sets the desired CN.
2. **altNames(...)** sends the list of DNS SANs. Explicitly include the CN in SANs to proactively satisfy hostname verification.
3. **ttl(Duration.ofHours(12))** sends the requested validity duration; this is not a guarantee Vault will grant exactly 12 hours under every configuration.
4. **issueCertificate(...)** only requests issuance under the role; Vault may reject it if CN/SAN/TTL violates the role or the issuer is unavailable.
5. **getRequiredData()** extracts **CertificateBundle**, which contains the X.509 certificate, the private key returned by the issue endpoint, and the accompanying CA/issuer information.

**The private key is generated on the Vault side for an issue request and returned in the response.** Since the application receives the private key in plaintext, transport it over TLS, restrict access, and install it securely into the keystore/TLS runtime. Never serialize the full **CertificateBundle** into a public REST response or log this object.

### Inspecting certificate details to verify the result

Code using **X509Certificate** can inspect validity dates and SANs before loading the certificate into the TLS runtime:

~~~java
CertificateBundle bundle = certificateIssuer.issue();
X509Certificate certificate = bundle.getX509Certificate();

System.out.println("Subject: " + certificate.getSubjectX500Principal());
System.out.println("Valid from: " + certificate.getNotBefore());
System.out.println("Valid until: " + certificate.getNotAfter());
System.out.println("SAN: " + certificate.getSubjectAlternativeNames());

// Never print: bundle.getPrivateKey()
~~~

The snippet prints only certificate metadata. In real applications, log at an appropriate level or emit metrics on **notAfter**, avoiding logging SANs/CNs if they constitute sensitive internal topology metadata.

You can use **bundle.getCertificate()** to get the PEM/DER-encoded certificate, **bundle.getPrivateKey()** to get the private key (sensitive), and **bundle.getIssuingCaCertificate()** to get the issuing CA certificate. They are not interchangeable strings: the public certificate is sent to peers during the TLS handshake; the private key must remain secret on the server; and the CA chain must be properly trusted by peers.

### When to use sign instead of issue?

With **issueCertificate(...)**, Vault generates the keypair and returns the private key with the certificate. If policy requires that **the private key never leave the machine/HSM that generated it**, the application must generate its own key and create a **CSR**, then call **VaultPkiOperations.signCertificateRequest(...)** so Vault signs the CSR. Vault then never receives the private key. This is an important distinction when choosing a PKI flow for a workload.

## 6. TTL constraints to verify

Do not assume a certificate has **notAfter = Java API call time + exact 12h**. You must inspect the actual X.509 validity window.

| Constraint source | Effect |
| --- | --- |
| **Requested TTL (12h)** | Desired lifetime passed in the issue call. |
| **Role ttl (24h)** | Default TTL if the application does not specify a value. |
| **Role max_ttl (72h)** | Blocks requests exceeding the role's maximum. |
| **PKI/system mount TTL** | Can bound the allowed validity based on Vault configuration. |
| **CA/issuer expiration** | Can cause Vault to cap or reject issuance depending on version/settings; a certificate must not be assumed useful after the CA chain expires. |

For example, requesting **96h** against a role with **max_ttl=72h** must be treated as an invalid request under role limits; do not work around it by raising max TTL merely to bypass the error. If no TTL is passed, Vault applies the default lifetime per role/engine policy.

You can verify in Java:

~~~java
X509Certificate certificate = bundle.getX509Certificate();

certificate.checkValidity(); // Confirms now is within [notBefore, notAfter].
long secondsRemaining = Duration.between(
        java.time.Instant.now(),
        certificate.getNotAfter().toInstant()
).getSeconds();

if (secondsRemaining <= 0) {
    throw new IllegalStateException("Certificate is no longer valid");
}
~~~

**Do not use the Vault token or lease TTL as the source of truth for X.509 expiration.** Track the certificate's **notAfter** field directly and design a reissuance flow before expiration. Setting a 12-hour TTL does not automatically rotate the certificate currently served over TLS; automatic renewal/reinstallation must be built separately.

## 7. Verifying SAN with the right data type

Subject Alternative Names in X.509 have multiple types. In Java, **X509Certificate.getSubjectAlternativeNames()** returns typed entries; **type 2** represents a **DNS name**, and **type 7** represents an IP address.

Example helper to verify a required DNS SAN:

~~~java
import java.security.cert.CertificateParsingException;
import java.security.cert.X509Certificate;
import java.util.Collection;
import java.util.List;

public static boolean hasDnsSan(
        X509Certificate certificate, String expectedDnsName)
        throws CertificateParsingException {

    Collection<List<?>> names = certificate.getSubjectAlternativeNames();
    if (names == null) {
        return false;
    }

    return names.stream().anyMatch(entry ->
            Integer.valueOf(2).equals(entry.get(0))
            && expectedDnsName.equalsIgnoreCase(String.valueOf(entry.get(1))));
}
~~~

Example usage after issuance:

~~~java
X509Certificate cert = certificateIssuer.issue().getX509Certificate();

if (!hasDnsSan(cert, "api.example.internal")
        || !hasDnsSan(cert, "api-alt.example.internal")) {
    throw new IllegalStateException("Certificate is missing required DNS SAN");
}
~~~

The helper above only checks **the presence of the issued DNS SAN**; it does not replace hostname verification algorithms or full JDK/HTTP client TLS peer verification. Wildcard hostnames, IDNs, CA chains, key usages, CA trust, and revocation must be handled by properly configured TLS components.

If a service is accessed by IP, you must request an **IP SAN** via **ipSubjectAltNames(...)** and ensure the role has **allow_ip_sans=true** with suitably tight constraints. Do not put an IP address into **altNames(...)** expecting it to become an IP SAN.

## 8. Common errors and resolution

| Symptom | Possible cause | How to verify/resolve |
| --- | --- | --- |
| HTTP 403 / permission denied | Workload token lacks **update** on **pki/issue/server-int**. | Check policy, auth method, and exact path; do not test with a root token in the application. |
| Role reports invalid name | CN or a SAN exceeds **allowed_domains**, disallowed wildcard, or wrong domain. | Check each CN/SAN against the role; request only genuinely needed identities. |
| TTL rejected | TTL exceeds **max_ttl** or PKI/issuer limits. | Adjust TTL within admin-permitted limits; check CA expiration. |
| Certificate missing connection name | DNS hostname is absent from SAN, or CN was excluded from SAN. | Add the connection hostname to DNS SAN and inspect the issued certificate. |
| IP access fails | Role blocks IP SANs, or certificate contains only DNS SANs. | Use managed DNS or configure valid IP SANs per policy. |
| Java cannot connect to Vault | DNS, TLS trust, expired token, network, or Vault unavailable. | Verify TLS connectivity, health, and workload auth; separate 4xx from infrastructure errors. |
| Browser/TLS client rejects certificate | Issuing CA not in truststore or chain missing/incorrect. | Install the proper CA trust chain on the client; never disable certificate validation. |
| TLS still serves old certificate | New cert issued but not loaded into TLS runtime, or listener not reloaded. | Implement safe keystore/SSL context replacement and verify the actively served certificate. |

When issuance errors occur, log **operation name**, role, response code, trace/correlation ID, and timestamp; avoid logging raw requests/responses because they may contain **private_key**, tokens, or sensitive infrastructure details. Use bounded retries for transient failures; do not continuously retry requests with invalid domain names or missing permissions.

Retrying an **issue** call can mint an extra certificate if the previous request actually succeeded while the response was lost. Account for duplicate issuances, track serial numbers, and manage revocation of unused certificates.

## 9. Integration testing practice

Meaningful testing requires a test Vault with PKI enabled, a valid CA/issuer, the **server-int** role configured as shown, and a workload with exact issue permissions. Do not run ad-hoc issuance tests against production PKI because every run creates a new certificate.

Example with JUnit 5 and AssertJ in a Spring Boot application configured to connect to a test Vault:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.security.cert.CertificateParsingException;
import java.security.cert.X509Certificate;
import java.time.Duration;
import java.time.Instant;
import java.util.Collection;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.vault.support.CertificateBundle;

@SpringBootTest
class ServiceCertificateIssuerIT {

    @Autowired
    ServiceCertificateIssuer certificateIssuer;

    @Test
    void issuesCertificateWithExpectedDnsSansAndUsefulLifetime() throws Exception {
        CertificateBundle bundle = certificateIssuer.issue();
        X509Certificate certificate = bundle.getX509Certificate();

        certificate.checkValidity();

        assertThat(hasDnsSan(certificate, "api.example.internal")).isTrue();
        assertThat(hasDnsSan(certificate, "api-alt.example.internal")).isTrue();
        assertThat(bundle.getSerialNumber()).isNotBlank();

        Instant now = Instant.now();
        Instant notAfter = certificate.getNotAfter().toInstant();
        assertThat(notAfter).isAfter(now);

        // Wide bound check to avoid flakiness from a few elapsed seconds.
        assertThat(notAfter).isBefore(
                now.plus(Duration.ofHours(12).plusMinutes(10)));
    }

    private static boolean hasDnsSan(
            X509Certificate certificate, String expectedDnsName)
            throws CertificateParsingException {

        Collection<List<?>> names = certificate.getSubjectAlternativeNames();
        return names != null && names.stream().anyMatch(entry ->
                Integer.valueOf(2).equals(entry.get(0))
                && expectedDnsName.equalsIgnoreCase(String.valueOf(entry.get(1))));
    }
}
~~~

The **hasDnsSan** helper in the test uses the same verification logic as section 7. The upper time bound above reflects the **12-hour** lab configuration, not a universal standard for every Vault role. If Vault/CA is configured with shorter lifetimes, adjust expectations to match actual policy.

Additional test cases should cover: tokens without issue permission must be denied; domain requests outside **example.internal** must fail; TTL requests exceeding **max_ttl** must be rejected; the issued certificate must have a valid trust chain and be able to serve a test TLS connection. Never include real private keys in assertion messages or snapshot tests.

## 10. Operational checklist

1. Clearly identify the **actual hostname clients connect to**, include that hostname in **DNS SAN**, and request only the needed SANs.
2. Ensure the PKI role defines **allowed_domains**, SAN limits, **ttl**, and **max_ttl** per organizational policy; the workload has only the necessary **pki/issue/<role>** permission.
3. In Java, build **VaultCertificateRequest** with **commonName**, **altNames**, and **ttl**, then call **VaultOperations.opsForPki(...).issueCertificate(...)**.
4. Verify the actual X.509 certificate: **notBefore**, **notAfter**, DNS SANs, and CA chain; install the private key only in authorized locations.
5. Monitor **notAfter** expiration, reissue and update the TLS listener ahead of expiry, with error/latency observability and recovery strategies.
6. Keep the **issue** flow (Vault generates and returns the private key) separate from the **sign CSR** flow (application retains its own private key) according to security requirements.

Upon completing this hands-on lesson, the Java application can **request PKI certificates with the right domain, SAN, and TTL** using Spring Vault, while verifying the issued attributes and enforcing the authorization boundaries defined by HashiCorp Vault.

### Official references

- [Spring Vault — VaultPkiOperations API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultPkiOperations.html).
- [Spring Vault — VaultCertificateRequest API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/VaultCertificateRequest.html).
- [HashiCorp Vault — PKI Secrets Engine HTTP API](https://developer.hashicorp.com/vault/api-docs/secret/pki).
