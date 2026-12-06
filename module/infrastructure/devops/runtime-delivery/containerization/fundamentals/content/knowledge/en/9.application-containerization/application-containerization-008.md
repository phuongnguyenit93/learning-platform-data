# Packaging CA Certificates and Handling TLS Connections from Applications

Applications running in containers still must verify server identity when connecting to HTTPS endpoints, databases, message brokers, or internal services. This verification relies on the TLS certificate chain and the set of CAs trusted by the runtime or application library. A minimal image may lack the CA certificate package; an enterprise environment may use an internal CA or a TLS inspection proxy; a Java, Node.js, or Python application may also use its own trust store. Thus, an application can run normally yet fail when calling services over TLS if the container lacks the right CAs or the application does not read the right trust store.

To handle this properly, identify which CA signed the server certificate, install the appropriate trust anchor in the image or configure the application's trust store, verify hostnames and certificate chains, and manage client authentication certificates and private keys separately. Never disable TLS verification to bypass certificate errors.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners explore how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, managing networking, storage, resources, security, and the deployment lifecycle. Proper CA packaging enables applications to connect securely and deploy consistently across development machines, CI, and production.

## 1. How Does TLS Verify a Server?

When an application connects to a TLS endpoint, the server sends its leaf certificate (identifying the server) along with required intermediate certificates in the chain. The client verifies signatures, validity period, key usage, and the server hostname on the certificate. The chain must lead to a root CA or trust anchor already trusted by the client.

Key components:

- **Leaf/server certificate:** certificate identifying the hostname or service being connected to.
- **Intermediate CA:** intermediate CA that signs leaf certificates or subordinate CAs.
- **Root CA:** root CA configured as a trust anchor in the client's trust store.
- **Trust store/CA bundle:** set of CA certificates used by the OS, runtime, or application to verify chains.

Certificate chain diagram:

~~~mermaid
flowchart TD
    A[Root CA trusted by client] --> B[Intermediate CA]
    B --> C[Leaf certificate of api.internal.example]
    C --> D[Application in container]
    A -. trust anchor in trust store .-> D
~~~

The diagram illustrates the signing relationship: the intermediate signs the leaf, and the root CA signs the intermediate. Servers normally send the leaf and intermediate; clients need the corresponding root CA in their trust store. Do not ask the server to send the root CA as a substitute for managing trust anchors on the client.

### 1.1. CA Certificates vs. Server Certificates

A CA certificate establishes a trust point for verifying certificates signed by that CA. A server certificate identifies a specific server, such as api.internal.example. Putting a server certificate into a trust store as a CA can create narrow or improper trust depending on configuration. Standard practice is installing the organization-approved root CA and having the server send the full intermediate chain.

Do not install an arbitrary certificate just because it makes connection errors go away. Before trusting an internal CA, verify its issuer, fingerprint, or signature through an organization-managed channel. A CA added to the trust store can sign certificates for many hostnames and alter the scope of servers the application trusts.

### 1.2. Certificate Formats

CA bundles on Linux commonly use PEM, which consists of one or more Base64-encoded certificates enclosed between markers:

~~~text
-----BEGIN CERTIFICATE-----
MIIF...
-----END CERTIFICATE-----
~~~

A single PEM file can contain multiple concatenated certificates. DER is a binary format; if a tool requires PEM, convert to the proper format before using. Never rename a DER file to .crt and assume its contents have become PEM.

Inspect a PEM certificate with:

~~~bash
openssl x509 -in company-root.crt -noout -subject -issuer -dates -fingerprint -sha256
~~~

If the file contains multiple certificates, split or inspect each certificate with appropriate tools. The command above illustrates checking a single PEM certificate.

## 2. Why Might a Container Lack CAs?

Full images usually include a default CA package, whereas minimal or custom-built images may lack a trust bundle. Common causes include:

- Using a minimal base image such as scratch or a distroless variant that omits the required CA bundle.
- Using a fresh runtime image without installing the ca-certificates package.
- The application uses a dedicated trust store rather than the OS trust store.
- The organization uses an internal CA that has not been added to the image or runtime.
- Container traffic traverses a TLS inspection proxy and the client does not yet trust the proxy's CA.
- CAs were updated on the host, which does not automatically propagate into the container's filesystem.
- The server certificate is missing an intermediate or has a hostname mismatch; these issues cannot always be solved by adding a CA to the container.

Containers have their own filesystems. Installing a CA on the host does not mean the CA is automatically installed in every image or container. If bind-mounting a trust bundle from the host, understand that the container becomes dependent on that host's configuration and lifecycle; the image may no longer be reproducible across environments.

## 3. Installing System CAs into a Linux Image

If the application uses the OS default trust store, install the CA package and place verified internal certificates into the proper directory for additional CAs.

### 3.1. Debian and Ubuntu

On Debian/Ubuntu images, the ca-certificates package provides the CA bundle and trust store update tool. PEM-formatted internal CA certificates are normally placed under /usr/local/share/ca-certificates/ with a .crt extension, followed by running update-ca-certificates.

Dockerfile example:

~~~dockerfile
FROM debian:bookworm-slim

RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates && rm -rf /var/lib/apt/lists/*

COPY company-root.crt /usr/local/share/ca-certificates/company-root.crt
RUN update-ca-certificates

WORKDIR /app
COPY app /app/app
ENTRYPOINT ["/app/app"]
~~~

The update command creates or updates the system bundle, usually at /etc/ssl/certs/ca-certificates.crt, along with certificate links in /etc/ssl/certs/. Applications using OpenSSL or libraries relying on the system trust store can typically use this bundle by default.

Do not use COPY to put CA private keys into the image. Only approved public root CA certificates should enter the trust store.

### 3.2. Alpine Linux

On Alpine, install the ca-certificates package and run update-ca-certificates similarly:

~~~dockerfile
FROM alpine:3.21

RUN apk add --no-cache ca-certificates
COPY company-root.crt /usr/local/share/ca-certificates/company-root.crt
RUN update-ca-certificates

WORKDIR /app
COPY app /app/app
ENTRYPOINT ["/app/app"]
~~~

Check exact package names, paths, and behavior for your base image version. Do not assume a minimal Alpine image already has a CA bundle just because it includes OpenSSL or curl.

### 3.3. RHEL-Based and Compatible Images

On RHEL-based systems, trust management usually uses update-ca-trust and the anchors directory:

~~~dockerfile
FROM registry.access.redhat.com/ubi9/ubi-minimal

RUN microdnf install -y ca-certificates && microdnf clean all
COPY company-root.crt /etc/pki/ca-trust/source/anchors/company-root.crt
RUN update-ca-trust extract
~~~

This example depends on the package manager and tools present in the image variant. Some minimal images use microdnf, others use dnf or different utilities. Verify on the actual base image before use.

### 3.4. Do Not Modify Trust Stores by Arbitrarily Copying Files

Simply copying a certificate file into a random directory does not guarantee TLS libraries will read it. Use the distribution's trust store update mechanism or configure the exact bundle path for the application.

If assembling a custom CA bundle, keep PEM format, ensure the file contains all needed certificates, and set appropriate read permissions. Do not overwrite the system bundle with a file containing only internal CAs if the application still needs to trust public CAs. Generally, add internal CAs via the OS anchors mechanism so the bundle includes both public CAs and organization-approved CAs.

## 4. Packaging CAs in Multi-Stage Builds and Minimal Images

Some runtime images lack a package manager or the update-ca-certificates tool. You can prepare the CA bundle in a build stage and copy the generated bundle into the runtime stage, ensuring the path and format are compatible with the final runtime image.

General example for two stages from the same Debian family:

~~~dockerfile
FROM debian:bookworm-slim AS trust
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates && rm -rf /var/lib/apt/lists/*
COPY company-root.crt /usr/local/share/ca-certificates/company-root.crt
RUN update-ca-certificates

FROM debian:bookworm-slim AS runtime
COPY --from=trust /etc/ssl/certs/ca-certificates.crt /etc/ssl/certs/ca-certificates.crt
WORKDIR /app
COPY app /app/app
ENTRYPOINT ["/app/app"]
~~~

This example illustrates transferring an updated bundle to the runtime stage. In practice, the runtime stage also needs whatever libraries and system packages the application requires. If using distroless or another platform, verify the CA bundle path supported by that runtime; do not assume every image reads /etc/ssl/certs/ca-certificates.crt.

With Java, copying the OS CA bundle does not necessarily alter the trust store used by the JVM. With Node.js or Python, TLS libraries may also have their own trust store options. Verify the specific runtime rather than merely seeing a CA file inside the image.

### 4.1. Choosing Between Baked-In CAs and Runtime-Mounted CAs

| Provisioning Method | When Suitable | Trade-offs |
|---|---|---|
| Bake CA into image | CAs are stable per release environment and self-contained trust config is desired | Changing CAs requires building and releasing a new image |
| Mount CA bundle read-only at run time | CAs vary by environment or are managed outside image lifecycle | Deployment depends on mounted file and host/orchestrator config |
| Configure app-specific trust store | App needs an independent CA set or runtime ignores OS trust store | Must maintain separate configuration per runtime |

If mounting, mount to the exact path the application reads, set read-only, and version-manage the bundle. Avoid mounting an empty file or a bundle missing public CAs that narrows trust unexpectedly.

## 5. Configuring CAs by Runtime and Application Library

Not all applications use the same trust store. A container may have valid system CAs yet still fail because an application library uses its own CA bundle. Before making changes, identify the runtime, HTTP/TLS library, and active configuration.

### 5.1. OpenSSL and curl

Programs using OpenSSL usually look for CAs at a compiled-in default path or via environment variables. You can specify a bundle when testing with curl:

~~~bash
curl --cacert /etc/ssl/certs/ca-certificates.crt https://api.internal.example/health
~~~

Common environment variables:

- SSL_CERT_FILE: path to a file-based CA bundle in libraries supporting this variable.
- SSL_CERT_DIR: directory containing CA certificates in the format and hashing scheme supported by the library.
- CURL_CA_BUNDLE: CA bundle that curl may use depending on its build configuration.

Environment variable support and precedence can vary by library version or build options. Check runtime documentation and pass explicit CA flags when diagnosing issues.

### 5.2. Python and Requests

Python has multiple TLS libraries. requests typically uses certifi's CA bundle in many installations. If the application needs internal CAs, configure the bundle explicitly:

~~~dockerfile
ENV REQUESTS_CA_BUNDLE=/etc/ssl/certs/ca-certificates.crt
~~~

Or specify in code:

~~~python
import requests

response = requests.get(
    "https://api.internal.example/health",
    verify="/etc/ssl/certs/ca-certificates.crt",
    timeout=10,
)
response.raise_for_status()
~~~

If passing a custom bundle file to verify, that file must contain all CAs the application needs to trust. Never replace it with verify=False; that option disables certificate verification and leaves connections vulnerable to spoofing.

### 5.3. Node.js

Node.js has its own CA management, and default behavior depends on version, build, and startup flags. Additional CAs can be supplied via:

~~~dockerfile
ENV NODE_EXTRA_CA_CERTS=/etc/ssl/certs/company-root.pem
~~~

The referenced file must contain valid PEM certificates. NODE_EXTRA_CA_CERTS is read when the Node process starts; changing it after the process is running does not update that process's trust store. If the application passes a custom ca option to a TLS client, check how that option interacts with default and extra CAs in the documentation for your Node version.

Never set NODE_TLS_REJECT_UNAUTHORIZED=0 to bypass TLS verification in production. That removes server identity verification.

### 5.4. Java and JVM Truststore

The JVM normally uses a Java truststore, commonly cacerts in the JRE/JDK security directory. The Java truststore can be independent of the system CA bundle. Therefore, installing CAs into /etc/ssl/certs may not suffice for Java applications.

You can create a dedicated truststore containing the internal CA:

~~~bash
keytool -importcert -noprompt -trustcacerts -alias company-root -file company-root.crt -keystore /opt/app/truststore.p12 -storetype PKCS12 -storepass changeit
~~~

This example creates a custom truststore containing only the internal CA with an illustrative password so the command runs non-interactively. When javax.net.ssl.trustStore points to a custom truststore, the JVM uses that truststore for verification; it does not automatically merge with default cacerts. If the application also calls services using public CAs, include required public root CAs in the custom truststore or update the default cacerts rather than replacing it with an internal-only truststore.

~~~dockerfile
ENV JAVA_TOOL_OPTIONS="-Djavax.net.ssl.trustStore=/opt/app/truststore.p12 -Djavax.net.ssl.trustStoreType=PKCS12 -Djavax.net.ssl.trustStorePassword=changeit"
~~~

The password changeit is an illustrative value only and should be chosen and managed per organizational policy. A truststore containing only public CAs can be packaged in the image if acceptable to the organization; protect write permissions so the application process cannot alter trust anchors. If the application configures its own truststore in code or HTTP clients, inspect that client's configuration.

Check aliases and certificates inside a truststore using:

~~~bash
keytool -list -keystore /opt/app/truststore.p12 -storetype PKCS12
~~~

### 5.5. Go and Applications Using the System Root Pool

On Linux, many Go applications use the system certificate pool by default when making TLS calls. Thus, installing CAs into the OS trust store is usually appropriate. Go can also honor SSL_CERT_FILE and SSL_CERT_DIR to locate CA sources on certain platforms.

If an application constructs a custom tls.Config and assigns RootCAs to a brand-new pool, that pool can override default system roots behavior. Inspect application code: to supplement internal CAs, load the system pool first and append certificates when supported by the platform, rather than creating an empty pool with only one CA if the application still calls public services.

### 5.6. .NET and Other Runtimes

.NET applications on Linux typically rely on the OS trust store through the underlying TLS stack. Exact configuration depends on .NET version, base image, and HTTP handler in use. Other runtimes may also use the system trust store or separate bundles.

Do not apply one environment variable blindly across every language. Identify the specific TLS library, check the runtime version documentation, and test using the exact binary running inside the container.

## 6. Connecting Through a TLS Inspection Proxy

In some corporate networks, an intermediary proxy decrypts and re-encrypts TLS connections. Applications see certificates signed by the organization's CA instead of the destination website's public CA. If the container does not trust the proxy's CA, connections may fail with unknown issuer or certificate verify failed.

To handle this:

1. Confirm the application actually routes through the proxy via HTTPS_PROXY or client configuration.
2. Obtain the proxy's root CA from the organization's official distribution channel.
3. Verify the CA fingerprint and expiration date.
4. Install the CA into the OS trust store or runtime-specific trust store.
5. Check NO_PROXY for internal services that should bypass the proxy.
6. Test connecting from inside the container and inspect the certificate chain received by the client.

Example proxy environment variables:

~~~dockerfile
ENV HTTPS_PROXY=http://proxy.internal.example:8080
ENV HTTP_PROXY=http://proxy.internal.example:8080
ENV NO_PROXY=localhost,127.0.0.1,.internal.example
~~~

The addresses and list above are illustrative only. Never put proxy credentials into a Dockerfile via ENV or ARG. If the proxy requires authentication, supply credentials through an appropriate runtime secret and ensure logs do not print them.

TLS inspection proxies change the trust model because the proxy CA can sign certificates on behalf of many hostnames. Install this CA only when required by organizational security policy and after verifying its origin. Never accept a CA of unknown origin solely to make a request succeed.

## 7. Distinguishing Trust Stores from Client Certificates in mTLS

One-way TLS normally requires the client to verify the server's certificate. Mutual TLS (mTLS) adds server verification of the client's certificate. Both directions may use different CAs:

- The client uses its trust store to verify the server certificate.
- The client sends its client certificate and proves possession of the matching private key when requested by the server.
- The server has its own trust store to verify client certificates.

Client certificates and private keys are not CA certificates. Never put private keys into the image, Dockerfile, build arguments, source repositories, or image layers. Provide them at run time via a secret manager, Kubernetes Secret, or platform secret mechanism; mount them read-only with restricted file permissions.

Example of two files an application expects mounted at run time:

~~~text
/run/secrets/client.crt
/run/secrets/client.key
~~~

The application is configured with paths to the client certificate and private key. The root CA for verifying the server can reside in the image or a separately mounted trust store. Never merge client private keys into the CA bundle.

## 8. Testing TLS from Inside the Container

When an application encounters TLS errors, test from the exact image and container because the host environment may have different trust stores, DNS, proxies, and libraries.

### 8.1. Confirm the CA Bundle Exists

~~~bash
ls -l /etc/ssl/certs/ca-certificates.crt
openssl version
~~~

Bundle paths depend on the distribution. If the file does not exist, check the CA package and the image's trust store mechanism. If a Java application or runtime has its own trust store, inspect that trust store as well.

### 8.2. Verify Certificate Chain with OpenSSL

~~~bash
openssl s_client -connect api.internal.example:443 -servername api.internal.example -verify_hostname api.internal.example -CAfile /etc/ssl/certs/ca-certificates.crt -verify_return_error </dev/null
~~~

The -servername flag sends SNI so the server picks the right certificate for the hostname. -CAfile specifies the trusted bundle, and -verify_return_error ensures verification errors are reflected in the return status. Inspect the verify return code and chain details.

This command checks the chain against the CA bundle and hostname via verify_hostname. A successful OpenSSL TLS connection does not guarantee the application uses the same library or the same trust store.

### 8.3. Test with curl

~~~bash
curl --verbose --fail https://api.internal.example/health
~~~

If testing a specific CA bundle:

~~~bash
curl --cacert /etc/ssl/certs/ca-certificates.crt --verbose --fail https://api.internal.example/health
~~~

Do not use curl -k or --insecure to conclude that a connection is properly configured. Those flags bypass certificate verification.

### 8.4. Test with the Actual Runtime

After OpenSSL or curl succeeds, run a smoke test using the application itself:

- Java: call the endpoint using the HTTP client the application uses.
- Python: perform a request using Requests or the actual library.
- Node.js: execute a request through the application's TLS/HTTP client.
- Go: run the binary and verify system roots or tls.Config settings.

If command-line tools succeed while the application fails, the application very likely uses a different trust store, a different CA bundle, or different TLS settings. Inspect application logs and trust store paths instead of changing the whole system arbitrarily.

## 9. Diagnosing Common TLS Errors

| Error or Symptom | Possible Cause | How to Check |
|---|---|---|
| unknown authority or unable to get local issuer certificate | Missing root CA, missing intermediate, or server sends incomplete chain | Inspect chain with OpenSSL; check trust store and server config |
| certificate has expired | Leaf or CA has expired | Check validity dates on each certificate and system clock |
| not yet valid | Container/host clock is wrong or certificate validity starts in the future | Check system time and validity fields |
| hostname mismatch | URL does not match certificate SAN | Use the correct hostname; check DNS and SANs |
| handshake failure | Protocol, cipher, client certificate, or server policy mismatch | Check logs on both sides and TLS config |
| Fails only when going through proxy | Container does not trust proxy CA or proxy config is wrong | Check proxy, chain, and NO_PROXY |
| curl succeeds but application fails | Application uses a different CA bundle or trust store | Check runtime, environment variables, and client code |
| Server rejects client certificate | Missing mTLS cert, wrong private key, or server does not trust CA | Check client cert, key pair, and server config |

### 9.1. Missing Intermediate Certificate Error

If the server fails to send required intermediates, some clients cannot build a chain back to the root CA. Adding an arbitrary intermediate to the container's trust store can mask a server configuration error and alter the trust scope. The preferred fix is configuring the server to send the full intermediate chain as required of a TLS server.

If the organization has special trust anchor requirements or operates a private PKI, follow the approved PKI architecture. Never turn every intermediate seen in a failed connection into a trusted root CA.

### 9.2. Hostname and SNI Errors

A certificate may have a valid signature yet be invalid for the hostname the application is calling. Clients must verify that the SAN (Subject Alternative Name) matches the hostname. Connecting by IP when the certificate only contains DNS names can cause verification to fail.

SNI allows the client to send the hostname during the TLS handshake so the server selects the right certificate when multiple virtual hosts share an IP address. Use accurate hostname URLs and proper DNS configuration; do not disable hostname verification to skip mismatches.

### 9.3. System Clock

Certificate expiration checks depend on the system clock. Containers usually share the host kernel clock; if the host clock drifts, multiple containers can simultaneously encounter not yet valid or expired errors. Check the time on the host and inside the container before replacing certificates.

## 10. Managing CA Rotation and Image Updates

CAs may be rotated due to expiration, policy changes, key incidents, or PKI infrastructure transitions. When a new root CA is deployed, applications must trust the new CA before services begin presenting certificates signed by it.

A safe rotation process typically includes:

1. Obtain the new root CA from the official source and verify its fingerprint through an independent channel.
2. Update bundles to contain both the old and new CAs during a transition period if required by the PKI architecture.
3. Build a new image or update the mounted trust bundle.
4. Deploy to a test environment and verify connectivity to endpoints using the new chain.
5. Roll out the new image/configuration to workloads.
6. Switch servers to the new certificate chain as planned.
7. Confirm no clients still rely on the old CA before removing the old trust anchor.
8. Monitor handshake errors and complete decommissioning of the old CA per policy.

Do not remove the old CA too early while endpoints still use the old certificate chain. Nor should a revoked or unauthorized CA remain trusted indefinitely. Keeping both old and new CAs should only be a time-bound, managed transition period.

### 10.1. Baked-In CAs and Immutability

If CAs are packaged inside the image, changing a CA requires building a new image and rolling out new containers. This aligns with the immutable image model: every replica of the same version shares the exact same set of trust anchors.

If CAs are mounted at run time, manage bundle versions and update mechanisms. Some applications read the trust store only at startup; after replacing the file, restarting the process or container may be required for the application to reload CAs.

### 10.2. Never Put Private Keys into Images During Rotation

A CA root certificate is public data used to verify signatures. A CA private key is an extremely sensitive asset and must never be packaged into an application image. Similarly, client private keys used for mTLS must be supplied via a secret store at run time, with restricted access permissions and a separate rotation process.

## 11. Security and Operations

When managing CAs in containers, uphold these principles:

- Trust CAs only from verified sources with clear ownership.
- Keep hostname verification and certificate chain validation always enabled.
- Never use verify=False, curl -k, --insecure, or NODE_TLS_REJECT_UNAUTHORIZED=0 in production.
- Never put private keys, passwords, tokens, or credentials in Dockerfiles, build args, image layers, or logs.
- Install CAs into the trust store matching the application's distribution and runtime.
- Retain both required public CAs and internal CAs; do not overwrite the system bundle with an incomplete list.
- Set trust store permissions to read-only for the application if runtime updates are unnecessary.
- Record CA fingerprints, expiration dates, issuers, and rotation dates.
- Test TLS from inside the container and using the exact library the application uses.
- Monitor certificate verification errors after updating images, proxies, or PKI.

## 12. Implementation Example: Java Application Calling an Internal API

Suppose a Java application calls https://orders-api.internal.example. The endpoint uses a certificate signed by an internal CA. The runtime image is Debian-based and the application uses the JVM truststore.

First, an administrator retrieves company-root.crt from the internal PKI and verifies its fingerprint. The Dockerfile updates the JDK's default cacerts to add the internal CA, then transfers that truststore to the JRE image alongside the application artifact:

~~~dockerfile
FROM eclipse-temurin:21-jdk-jammy AS trust
COPY company-root.crt /tmp/company-root.crt
RUN keytool -importcert -noprompt -trustcacerts -alias company-root -file /tmp/company-root.crt -cacerts -storepass changeit

FROM eclipse-temurin:21-jre-jammy
WORKDIR /app
COPY --from=trust /opt/java/openjdk/lib/security/cacerts /opt/java/openjdk/lib/security/cacerts
COPY app.jar /app/app.jar
USER 10001
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

The example uses the same Temurin Jammy image family across both stages and updates the JDK's default cacerts directly, preserving existing public CAs alongside the internal CA. The JAVA_HOME path may vary by image; verify the truststore path on the actual tag before use. The value changeit is a common illustrative default password that must be adjusted per organizational policy, with write permissions on the file protected.

After building, run the container in a test environment and verify:

~~~bash
docker run --rm example/orders-service:1.0
~~~

Check application connectivity, handshake logs, and confirm the hostname orders-api.internal.example matches the SAN on the server certificate. If errors persist, inspect the chain sent by the server, the truststore loaded by the JVM, and certificate validity dates. Never disable hostname verification or trust managers to force requests through.

## 13. Pre-Release Image Checklist

- Determined whether the application uses the OS trust store or a runtime-specific trust store.
- Root CA obtained from an official source with verified fingerprint.
- CA certificate is in PEM format or the format required by the tool.
- No CA private keys or client private keys are included in the image.
- CA installed via the distribution's proper mechanism or explicitly configured for the application.
- The final runtime image actually contains the bundle/truststore read by the application.
- Necessary public CAs remain in the bundle.
- Hostname verification, chain validation, and certificate expiration remain enforced.
- Proxy and NO_PROXY configured per environment.
- Connectivity verified from inside the container and with the real runtime.
- A plan exists for CA rotation, image rollout, and retiring old CAs.
- Logs do not print tokens, private keys, passwords, or secret contents.

## 14. Common Misconceptions

**"The host already has the CA installed, so the container trusts it too."** Containers have their own filesystems and trust stores. CAs must be packaged, mounted, or configured within the container runtime.

**"Just copy the .crt file into any directory."** TLS libraries only read configured locations or bundles. Use the distribution's trust store update mechanism or specify the exact path.

**"Adding the server certificate to the trust store is the standard fix."** Trust anchors are normally approved root CAs. Servers must send the full intermediate chain; never arbitrarily turn a leaf certificate into a trusted CA.

**"All runtimes share the OS CA bundle."** Java, Node.js, Python, and custom-configured TLS applications may use separate trust stores or CA bundles.

**"Secret mounts and CA certificates are the same type of data."** Public CA certificates are used to verify signatures; private keys and credentials are secrets requiring separate management.

**"Disabling TLS verification is equivalent to installing the CA."** Disabling verification removes server identity checks and exposes connections to man-in-the-middle attacks.

**"Once a new CA is installed, every running application reloads it automatically."** Some runtimes read the trust store only at startup. Restarts or reloads may be needed depending on application and deployment behavior.

## 15. Concluding Principles

For TLS connections to work securely in containers, identify the right CAs to trust, verify certificate provenance, install them into the trust store the runtime actually uses, and test the entire chain and hostname from inside the container. If a TLS inspection proxy is present, configure the proxy's CA according to organizational policy. If using mTLS, manage client certificates and private keys as runtime secrets separate from the CA bundle.

Packaging CAs inside the image ensures a consistent runtime environment traceable by image version. Mounting CAs at run time works when trust bundles are managed per environment, but requires update and reload procedures. Whichever approach is chosen, TLS verification must stay enabled, CAs must come from trusted sources, and rotation must be rolled out cleanly.
