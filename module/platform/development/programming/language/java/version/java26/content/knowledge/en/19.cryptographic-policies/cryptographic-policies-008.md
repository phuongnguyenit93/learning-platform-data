# Testing Readability and Verification on Target Environments

A cryptographic configuration is considered compatible only when the actual target runtime can read data, execute algorithms, verify certificates, and complete protocols under active policies. Seeing an algorithm name in a provider list or seeing a keystore file on disk is not enough to conclude the system works.

When testing, use the exact JDK vendor, update build, providers, security properties, truststore, operating system, and application configuration that will be deployed. A newer JDK may reject certificates, signatures, or algorithms an older JDK once accepted; conversely, an algorithm may still be provided by a provider yet blocked by policy at point of use.

JDK 26 brings a notable change: adding the **`jdk.crypto.disabledAlgorithms`** security property to block algorithms at the JCA/JCE layer. JDK 26 also adds PBMAC1 support for PKCS12, JKS/JCEKS warnings, and updates several algorithm requirements. JDK 27 introduces further changes to test during upgrades, including post-quantum hybrid key exchange for TLS 1.3, ML-KEM/ML-DSA private key encoding, and a tool to inspect active security properties.

## 1. Identifying the Exact Runtime to Test

Before checking certificates, keys, or algorithms, record the exact Java runtime and tools being invoked. On Windows PowerShell:

    $env:JAVA_HOME
    Get-Command java, javac, keytool, jarsigner | Select-Object Name, Source
    java --version
    javac --version
    keytool -J-version
    jarsigner -J-version

If the application runs as a service, container, or application server, check the executable and `JAVA_HOME` of that service itself. Results from an interactive terminal do not prove the service uses the same JDK. A machine can have multiple JDKs installed, and `PATH` can point to a different runtime than the directory used by an IDE or service.

Record at minimum:

| Information | Why It Is Needed |
|---|---|
| Full vendor and version | Oracle JDK, OpenJDK builds, and other vendors may bundle different providers, truststores, or policies |
| Actual runtime path | Confirms `java`, `keytool`, and `jarsigner` belong to the same JDK |
| Update/build level | CPU updates can alter root CAs, disabled algorithms, and security policies |
| Loaded providers | An algorithm may exist in SunJCE yet be absent from an HSM or third-party provider |
| Security properties | Determines effective policy after applying supplemental files and system properties |
| Truststore/keystore | Identifies trusted certificates and keys the application actually uses |

Do not substitute JDK 26 test results for JDK 27 or vice versa. When production runs multiple runtimes, run the same test suite on each runtime separately.

## 2. Reading Effective Security Properties

Default security properties reside in:

    %JAVA_HOME%\conf\security\java.security

This is the master security properties file of the current JDK. It can configure providers, algorithm restrictions, default trust managers, keystore types, cryptographic strength policies, and other security settings.

To view a summary of security settings applied by the runtime:

    java -XshowSettings:security -version

To log loaded security properties and processed include directives:

    java -Djava.security.debug=properties -version

When testing a security property in a separate file, you can pass a URL via `-Djava.security.properties=<URL>`. A single `=` appends the supplemental file to the master `java.security`; double `==` completely replaces the master file with the specified file. In typical tests, use the append mechanism so you do not inadvertently drop the JDK's default provider and security property settings.

You can read several values programmatically:

    import java.security.Security;

    String[] names = {
        "jdk.certpath.disabledAlgorithms",
        "jdk.tls.disabledAlgorithms",
        "jdk.jar.disabledAlgorithms",
        "jdk.security.legacyAlgorithms",
        "jdk.tls.legacyAlgorithms",
        "jdk.crypto.disabledAlgorithms",
        "crypto.policy",
        "keystore.type",
        "keystore.pkcs12.macAlgorithm"
    };

    for (String name : names) {
        System.out.println(
                name + " = " + Security.getProperty(name)
        );
    }

For `jdk.crypto.disabledAlgorithms`, JDK 26 allows a system property of the same name to override the security property. Therefore, if the application starts with `-Djdk.crypto.disabledAlgorithms=...`, record both sources:

    System.out.println(
            "Security property: "
                    + Security.getProperty("jdk.crypto.disabledAlgorithms")
    );

    System.out.println(
            "System override: "
                    + System.getProperty("jdk.crypto.disabledAlgorithms")
    );

Not every security property is reloaded once the application is running. Some values are read and cached when security classes initialize. Calling `Security.setProperty()` afterward may not alter behavior and does not necessarily throw an exception. When testing policies, configure at JVM startup and spawn a fresh process for each configuration.

### JDK 27: Reading Properties of a Running Process

JDK 27 adds the diagnostic command:

    jcmd <pid> VM.security_properties

This command prints the current security properties of the JVM with the corresponding PID, useful when inspecting long-running applications in production. This is a new JDK 27 utility; do not assume it exists on JDK 26. On JDK 26, use `-XshowSettings:security`, `-Djava.security.debug=properties`, or log `Security.getProperty` from the application itself.

## 3. Distinguishing Cryptographic Policy Groups

No single list governs every cryptographic operation in Java. Properties apply to different scopes:

| Security Property | Primary Scope | What to Check |
|---|---|---|
| `jdk.certpath.disabledAlgorithms` | Building and validating PKIX certificate paths | Certificate signing algorithms, key sizes, usage conditions, and rejection dates |
| `jdk.tls.disabledAlgorithms` | TLS/DTLS negotiation in SunJSSE | Protocols, cipher suites, key exchanges, handshake signatures, and key sizes |
| `jdk.jar.disabledAlgorithms` | JAR signature verification | Digests, signatures, and algorithms/certificates used to sign JARs |
| `jdk.security.legacyAlgorithms` | Flags weak or soon-to-be-restricted algorithms for security tools | Warnings from `keytool`/`jarsigner` when reading, signing, or verifying data |
| `jdk.tls.legacyAlgorithms` | Flags legacy algorithms in TLS/DTLS | SunJSSE negotiates them only when no better candidate remains |
| `jdk.crypto.disabledAlgorithms` | JCA/JCE services at the API layer | `Cipher`, `KeyStore`, `MessageDigest`, and `Signature` |
| `crypto.policy` | Cryptographic strength limits under jurisdiction policy | Maximum key size permitted by the runtime |

An algorithm may be supported by a provider yet blocked when used for a specific purpose. For example, SHA-1 might still be provided by `MessageDigest` for a compatibility task, while a SHA-1-signed certificate is rejected by CertPath or a JAR signature is flagged as insecure.

Conversely, an algorithm absent from disabled lists can still be unusable because no provider implements it, the key type is incompatible, key length limits apply, or data encoding is incompatible.

### New JDK 26 Property: jdk.crypto.disabledAlgorithms

JDK 26 adds `jdk.crypto.disabledAlgorithms` to restrict algorithms by service name and algorithm name at the JCA/JCE layer. In JDK 26, this property initially blocks no algorithms by default; policies may be updated in future JDK releases.

In JDK 26, the initially supported services are:

- `Cipher`
- `KeyStore`
- `MessageDigest`
- `Signature`

Example syntax:

    jdk.crypto.disabledAlgorithms=Cipher.RSA/ECB/PKCS1Padding, MessageDigest.MD2

The value above illustrates property scope, not a recommended configuration for all systems. Service and algorithm names must match Java Security Standard Algorithm Names.

Do not confuse this property with `jdk.tls.disabledAlgorithms`. The new property blocks specific JCA/JCE services; the TLS property controls algorithms allowed for negotiation in TLS/DTLS. Also do not assume the new property applies to every Java provider or every cryptographic service: Oracle documentation describes the behavior of the JDK reference implementation and the supported service list.

### Disabled vs. Legacy

- **Disabled:** the algorithm is rejected within policy scope. Applications cannot re-enable it merely with `setEnabledCipherSuites()` or by specifying the algorithm name in code.
- **Legacy:** the algorithm may still be provided but is flagged as weak or slated for removal. `jdk.tls.legacyAlgorithms` causes SunJSSE to negotiate legacy algorithms only when no other candidates exist; `jdk.security.legacyAlgorithms` is used by `keytool`/`jarsigner` to emit warnings. If a legacy algorithm is also disabled, it is rejected completely within that policy scope.
- **Available:** a provider supplies an implementation and policy does not block the operation being tested. This status still does not prove the entire protocol or trust chain is valid.

Do not remove an algorithm from a disabled list just to get an old connection working again. First identify which peer, certificate, provider, or dataset still depends on that algorithm, then establish a replacement plan.

## 4. Inspecting Providers and Executing Real Algorithms

You can list registered providers and services:

    import java.security.Provider;
    import java.security.Security;

    for (Provider provider : Security.getProviders()) {
        System.out.println(
                provider.getName() + " " + provider.getVersionStr()
        );

        for (Provider.Service service : provider.getServices()) {
            if (service.getType().equalsIgnoreCase("Cipher")
                    || service.getType().equalsIgnoreCase("Signature")
                    || service.getType().equalsIgnoreCase("MessageDigest")
                    || service.getType().equalsIgnoreCase("KeyStore")) {
                System.out.println(
                        "  " + service.getType()
                                + "." + service.getAlgorithm()
                );
            }
        }
    }

This listing is only an inventory step. It does not prove algorithms work with real keys, parameters, policies, or data. You must invoke the APIs and execute a complete operation.

Example smoke test for common services:

    import java.nio.charset.StandardCharsets;
    import java.security.KeyPair;
    import java.security.KeyPairGenerator;
    import java.security.MessageDigest;
    import java.security.SecureRandom;
    import java.security.Signature;
    import java.util.Arrays;
    import javax.crypto.Cipher;
    import javax.crypto.KeyGenerator;
    import javax.crypto.SecretKey;
    import javax.crypto.spec.GCMParameterSpec;

    public class CryptoSmokeTest {

        public static void main(String[] args) throws Exception {
            byte[] message =
                    "crypto-policy-probe".getBytes(StandardCharsets.UTF_8);

            // MessageDigest: compute an actual digest.
            byte[] digest = MessageDigest.getInstance("SHA-256")
                    .digest(message);
            System.out.println("SHA-256 bytes: " + digest.length);

            // Cipher: test AES-256-GCM with a round trip.
            KeyGenerator keyGenerator = KeyGenerator.getInstance("AES");
            keyGenerator.init(256);
            SecretKey aesKey = keyGenerator.generateKey();

            byte[] nonce = new byte[12];
            new SecureRandom().nextBytes(nonce);

            Cipher encrypt = Cipher.getInstance("AES/GCM/NoPadding");
            encrypt.init(
                    Cipher.ENCRYPT_MODE,
                    aesKey,
                    new GCMParameterSpec(128, nonce)
            );
            byte[] ciphertext = encrypt.doFinal(message);

            Cipher decrypt = Cipher.getInstance("AES/GCM/NoPadding");
            decrypt.init(
                    Cipher.DECRYPT_MODE,
                    aesKey,
                    new GCMParameterSpec(128, nonce)
            );
            byte[] recovered = decrypt.doFinal(ciphertext);

            if (!Arrays.equals(message, recovered)) {
                throw new IllegalStateException("AES-GCM round trip failed");
            }

            // Signature: sign and verify using a temporary key pair.
            KeyPairGenerator rsa = KeyPairGenerator.getInstance("RSA");
            rsa.initialize(3072);
            KeyPair pair = rsa.generateKeyPair();

            Signature signer = Signature.getInstance("SHA256withRSA");
            signer.initSign(pair.getPrivate());
            signer.update(message);
            byte[] signature = signer.sign();

            Signature verifier = Signature.getInstance("SHA256withRSA");
            verifier.initVerify(pair.getPublic());
            verifier.update(message);

            if (!verifier.verify(signature)) {
                throw new IllegalStateException("Signature verification failed");
            }

            System.out.println("AES-GCM: PASS");
            System.out.println("SHA256withRSA: PASS");
            System.out.println(
                    "Maximum AES key length: "
                            + Cipher.getMaxAllowedKeyLength("AES")
            );
        }
    }

Compile and run on the exact target JDK:

    javac --release 26 -encoding UTF-8 -d out src/CryptoSmokeTest.java
    java -cp out CryptoSmokeTest

If using JDK 27, change `--release 26` to `--release 27` when compiling for release 27 APIs. The program uses only stable APIs; no preview flag is needed.

This smoke test checks providers, key generation, `Cipher` initialization, encryption/decryption, signing/verification, and AES key length limits. It does not replace testing certificate paths, TLS handshakes, PKCS12, or JAR signatures. Also never use the temporary keys in the example as production keys.

### Testing a Policy Blocking an Algorithm

You can verify the new property in a separate test process. For example, blocking SHA-256 for the `MessageDigest` service:

    java -Djdk.crypto.disabledAlgorithms=MessageDigest.SHA-256 -cp out CryptoSmokeTest

The expected result is that the call to `MessageDigest.getInstance("SHA-256")` is rejected in a JDK reference implementation enforcing this property. This example is only for testing the policy mechanism in a lab environment; do not run that configuration in production since many libraries, protocols, and verification operations depend on SHA-256.

When testing this property, remember it initially supports `Cipher`, `KeyStore`, `MessageDigest`, and `Signature` services. Do not extrapolate from this example to assume `KeyPairGenerator`, `Mac`, or every other API obeys the same policy.

## 5. Checking Key Strength and crypto.policy

JDK 26/27 uses the **unlimited** jurisdiction policy by default. The `limited` policy set is still shipped in the JDK for environments required to limit cryptographic strength due to cryptographic import/export regulations.

You can check the AES limit permitted by the runtime:

    System.out.println(
            Cipher.getMaxAllowedKeyLength("AES")
    );

Under the `unlimited` policy, the value is typically the API's maximum integer limit. Under the `limited` policy, the value can be lower, such as 128 bits for AES.

Distinguish two concepts:

- `crypto.policy` limits maximum cryptographic strength per jurisdiction policy.
- `jdk.crypto.disabledAlgorithms` blocks a specific algorithm by service and algorithm name.

Do not switch to `limited` just to make an application "more secure." Choose the policy according to legal requirements applicable to your organization and deployment environment; consult cryptographic compliance leads when import/export restrictions apply.

## 6. Testing KeyStore and PKCS12

`PKCS12` is the default and recommended keystore type in the JDK. It can store private keys, certificate chains, and appropriate secret entries. When testing, explicitly pass `-storetype PKCS12` to avoid relying on another JDK's default type.

List and read a keystore on the target runtime:

    keytool -list -v -keystore application.p12 -storetype PKCS12

`keytool` prompts interactively for the password. Upon successful read, inspect aliases, entry types, certificate chains, expiration dates, Subject/Issuer, and fingerprints. Loading a PKCS12 file with a password also checks the file's integrity MAC. A wrong password or altered file usually causes loading to fail.

In an application, you can test via API:

    KeyStore keyStore = KeyStore.getInstance("PKCS12");

    try (InputStream input =
            Files.newInputStream(Path.of("application.p12"))) {
        keyStore.load(input, storePassword);
    }

    if (!keyStore.containsAlias("service-key")) {
        throw new IllegalStateException("Missing service-key alias");
    }

After loading, check entry type, certificate, and key by alias. If the private key will be used, call `getKey(alias, keyPassword)` and perform an actual sign/verify operation with the corresponding certificate. Merely loading successfully does not prove the private key can be used by the provider in real operations.

Do not place store passwords or private-key passwords in command lines, scripts, logs, or source code. Prefer secure prompts, secret managers, or credential mechanisms of the deployment environment.

### Testing PBMAC1 on JDK 26+

JDK 26 adds PBMAC1 support for PKCS12 integrity protection. To create a test file using PBMAC1, set the security property:

    keystore.pkcs12.macAlgorithm=PBEWithHmacSHA256

You can place it in a separate test configuration file, then pass that file to the JVM running `keytool` using the `-J` option:

    keytool -J-Djava.security.properties=file:/C:/crypto-lab/pbmac1.security -genkeypair -alias probe -keyalg RSA -keysize 3072 -dname "CN=crypto-lab" -validity 30 -keystore probe-pbmac1.p12 -storetype PKCS12

The command creates a test key pair and keystore. `keytool` prompts for a password. Re-read using the exact target runtime and configuration:

    keytool -J-Djava.security.properties=file:/C:/crypto-lab/pbmac1.security -list -v -keystore probe-pbmac1.p12 -storetype PKCS12

Perform another read pass using the exact target JDK/vendor of the application. If the file must be shared with older runtimes or other tools, test readability on every side before deploying.

Points to remember:

- JDK 26 supports PBMAC1, but that does not mean previously created PKCS12 files automatically convert to PBMAC1.
- Existing PKCS12 files continue using the integrity algorithm they were created with.
- The property above controls the MAC algorithm for new PKCS12 files created in that process.
- Oracle notes that the default of `keystore.pkcs12.macAlgorithm` will switch to PBMAC1 in a future JDK; do not assume the default has already changed without checking the target runtime.
- PBMAC1 does not replace file protection, password management, access permissions, or private key protection.

If using OpenSSL or non-Java tools to exchange PKCS12 files, test the exact tool version. PBMAC1 readability depends on implementation and version, not solely the JDK.

### Migrating Legacy JKS/JCEKS Keystores to PKCS12

JDK 26 warns when `keytool`, `jarsigner`, and the `KeyStore` API use JKS/JCEKS. These formats use outdated algorithms and are announced for removal in a future JDK release. Do not use them as formats for new systems.

If legacy keystores remain, migrate a copy to PKCS12:

    keytool -importkeystore -srckeystore legacy.jks -srcstoretype JKS -destkeystore migrated.p12 -deststoretype PKCS12

After migration:

1. Read the new PKCS12 file with the exact target JDK.
2. Compare aliases and entry types.
3. Verify private keys and certificate chains.
4. Perform signing/verification or a TLS handshake with the migrated keys.
5. Update application configuration to point to the PKCS12 file.
6. Archive or retire the old file only per organizational key management procedures.

Do not delete the source keystore before confirming the application and recovery systems can use the new file.

## 7. Testing Certificates and Trust Paths

Being able to parse an X.509 certificate does not mean the certificate is trusted. Distinguish:

1. **Reading/parsing:** the file has a certificate structure `CertificateFactory` understands.
2. **Signature and validity:** the certificate signature is valid and within its validity period.
3. **PKIX path validation:** the chain connects to a trusted trust anchor and satisfies algorithm constraints.
4. **TLS endpoint verification:** hostname/SAN matches the endpoint and the handshake completes.
5. **Revocation:** checking revocation status via CRL/OCSP if required by policy.

List trust anchors of the running JDK:

    keytool -list -cacerts -v

Inspect a server's certificate from an endpoint:

    keytool -printcert -sslserver api.example.com:443 -v

The second command is helpful for inspecting the certificate chain presented by a server. Reading and displaying the chain does not substitute for a successful TLS handshake with the application's trust manager and hostname verification.

### Testing TLS with an Actual Java Client

You can use `HttpClient` with the default `SSLContext` to test handshakes, chain validation, and hostname verification under the runtime's JSSE configuration:

    import java.net.URI;
    import java.net.http.HttpClient;
    import java.net.http.HttpRequest;
    import java.net.http.HttpResponse;
    import java.time.Duration;

    public class TlsTargetProbe {
        public static void main(String[] args) throws Exception {
            URI endpoint = URI.create(args[0]);

            HttpClient client = HttpClient.newBuilder()
                    .connectTimeout(Duration.ofSeconds(10))
                    .build();

            HttpRequest request = HttpRequest.newBuilder(endpoint)
                    .timeout(Duration.ofSeconds(20))
                    .GET()
                    .build();

            HttpResponse<Void> response = client.send(
                    request,
                    HttpResponse.BodyHandlers.discarding()
            );

            System.out.println("HTTP status: " + response.statusCode());
            System.out.println("TLS handshake and request completed");
        }
    }

Run against staging or actual endpoints the application must call:

    java -cp out TlsTargetProbe https://api.example.com/health

If the application uses a custom truststore, custom `SSLContext`, proxy, client certificate, or different provider, run the probe with that exact configuration. Do not use a trust-all `TrustManager` or disable hostname verification to make a test "pass"; doing so removes the very thing being verified.

To observe the handshake and how the certificate trust manager handles it:

    java -Djavax.net.debug=ssl:handshake,trustmanager -cp out TlsTargetProbe https://api.example.com/health

To observe CertPath validation details:

    java -Djava.security.debug=certpath -cp out TlsTargetProbe https://api.example.com/health

Logs may contain hostnames, certificate metadata, and environment details. Enable only in test environments or controlled diagnostic sessions; do not collect and publish security logs publicly.

### Checking JDK 26 Truststore Changes

JDK 26 removed four inactive AffirmTrust root certificates from `cacerts`. Additionally, SunJSSE rejects TLS server certificates issued after 17-03-2026 if their chain anchors to a Chunghwa root CA under the distrust policy.

Therefore, when a TLS handshake that succeeded on an older JDK fails on JDK 26/27, check:

- The certificate chain sent by the server.
- The root CA where the chain terminates.
- The certificate's issue date and expiration date.
- SAN/hostname.
- Signature algorithms and key sizes.
- `jdk.certpath.disabledAlgorithms` and `jdk.security.caDistrustPolicies` values.
- Whether a custom truststore is used instead of the default `cacerts`.

Do not work around this by re-adding a distrusted root or relaxing policy without authorization from PKI leads. Update the certificate/trust chain according to the CA and active policy.

## 8. Verifying JAR Signatures and Legacy Algorithms

Use the target JDK's `jarsigner` to check signed JARs:

    jarsigner -verify -strict -verbose -certs application.jar

Outputs to examine:

- Whether signed entries have digests matching current contents.
- Whether the signature verifies against the certificate in the signature block.
- Whether the certificate chain is trusted in the target environment.
- Whether there are warnings for legacy algorithms, disabled algorithms, or expired certificates.
- Whether the command reports severe warnings causing `-strict` mode to return an error.

The JDK uses `jdk.jar.disabledAlgorithms` to determine which algorithms cause a JAR to be treated as unsigned. `jdk.security.legacyAlgorithms` can cause `keytool`/`jarsigner` to warn about weak algorithms that are not yet disabled. Read all warnings rather than relying solely on the final line "jar verified".

If organizational policy requires checking certificate revocation when verifying JARs, use:

    jarsigner -verify -strict -verbose -certs -revCheck application.jar

The `-revCheck` option can initiate network connections to fetch OCSP responses or CRLs. Thus, the test must run in an environment with network reachability and appropriate permissions. Do not assume `jarsigner` checks revocation when this option is not enabled.

JDK 26 supports creating and verifying JARs signed with ML-DSA. If a JAR signing pipeline uses this post-quantum algorithm, run both signing and verification on the exact target JDK/provider and test verification capabilities of downstream distribution tools.

## 9. Testing Post-Quantum TLS When Targeting JDK 27

JDK 27 adds post-quantum hybrid key exchange for TLS 1.3. New groups include:

- `X25519MLKEM768`
- `SecP256r1MLKEM768`
- `SecP384r1MLKEM1024`

`X25519MLKEM768` is enabled by default with highest priority. Client support does not mean a handshake actually used this group: the server must also support it and both sides must negotiate it successfully.

To verify the group actually selected, enable JSSE handshake debugging:

    java -Djavax.net.debug=ssl:handshake -cp out TlsTargetProbe https://api.example.com/health

In the TLS 1.3 handshake log, look for the `key_share` extension in `ServerHello` and check the named group. Example expected output if the hybrid group was negotiated:

    key_share (51):
      server_share:
        named group: x25519mlkem768

If you only see `X25519` or another classical group, the connection may still be encrypted securely under current configuration, but it does not prove hybrid post-quantum key exchange was used. Check capabilities of the server, proxy, load balancer, TLS inspection appliance, and active provider.

JDK 26 does not have this JDK 27 change. Do not treat JDK 26 as broken merely because it does not negotiate `X25519MLKEM768`; align expectations with your target runtime and system policy.

## 10. Testing ML-KEM/ML-DSA Key Compatibility Between JDK 26 and JDK 27

JDK 27 changes the default PKCS #8 encoding when generating ML-KEM and ML-DSA private keys. JDK 27 uses the `seed` format, whereas the earlier JDK used the equivalent `expandedKey` form.

JDK 27 can read the aforementioned formats, but new private keys in seed format are not accepted by older JDKs by default. If you must generate keys on JDK 27 and transfer them to an application running JDK 26, test format compatibility.

You can instruct JDK 27 to generate private keys in the older format via properties:

    -Djdk.mlkem.pkcs8.encoding=expandedKey
    -Djdk.mldsa.pkcs8.encoding=expandedKey

These properties must be set on the process performing key generation or key translation, prior to `KeyPairGenerator`/`KeyFactory` operations. Example configuration when running a key-generation program:

    java -Djdk.mlkem.pkcs8.encoding=expandedKey -Djdk.mldsa.pkcs8.encoding=expandedKey -cp out KeyGenerationProbe

Set only the property relevant to the algorithm the system actually uses. After creating the key, verify:

1. JDK 27 reads back the newly generated private key.
2. JDK 26 reads that private key via the corresponding `KeyFactory`.
3. The public/private key pair executes encapsulate/decapsulate or sign/verify operations properly.
4. Exchanged PKCS #8 files are not altered during storage, encryption, or transfer.
5. Providers in both runtimes support the exact algorithm parameter set.

Do not just compare byte encodings and conclude two keys differ cryptographically. Verify actual cryptographic operations and formats supported by each runtime.

## 11. Testing Third-Party Providers

If the application uses providers such as HSMs, PKCS#11, commercial providers, or internal providers, test both loading the provider and running real operations.

In Oracle JDK 26, a third-party JCE provider signed with a certificate from the expired legacy Sun JCE CA may be rejected with the error:

    java.lang.SecurityException:
    JCE cannot authenticate the provider MyProvider

Check the provider JAR signature:

    jarsigner -verify -verbose -certs MyProvider.jar

If the provider-signing certificate shows the legacy issuer `Sun Microsystems Inc`, contact the vendor to re-issue the provider signed with a current JCE code-signing certificate. Do not disable provider signature verification to force the runtime to load an untrusted JAR.

Also check differences between Oracle JDK and OpenJDK/vendor builds. Oracle JDK requires third-party cryptographic providers to have a JCE Code Signing Certificate; OpenJDK continues allowing unsigned third-party providers to load. Therefore, a provider working on OpenJDK does not automatically prove it will load on Oracle JDK.

## 12. Algorithm Changes to Watch When Upgrading

JDK 26 removes several algorithms from the implementation requirements list because they are no longer recommended for new deployments:

| Algorithm/Variant | Action Needed |
|---|---|
| DESede (Triple DES) | Do not choose for new data; replace with AES-GCM or an appropriate AEAD algorithm |
| DESede/CBC and DESede/ECB | Do not depend on implementation availability in future JDKs |
| RSA/ECB/PKCS1Padding for encryption | Do not use for new encryption designs; prefer RSA-OAEP or suitable modern mechanisms |
| SHA-1 for signatures/certificates | Check policy and replace with SHA-256 or stronger per purpose |
| JKS/JCEKS | Migrate to PKCS12 |
| Legacy algorithms with warnings | Plan replacement before they transition to disabled state |

JDK 26 simultaneously adds modern PBES2 requirements such as `PBEWithHmacSHA256AndAES_128`, `PBEWithHmacSHA256AndAES_256`, and `PBKDF2WithHmacSHA256`. Removing an algorithm from mandatory requirements does not necessarily mean every provider immediately deletes its implementation; it means applications should not rely on its presence for long-term compatibility.

Do not edit policy yourself to retain old algorithms before identifying the business rationale, risk level, and replacement roadmap. If you must preserve the ability to read legacy data, separate the legacy read compatibility path from the path creating new data.

## 13. Target Environment Test Matrix

Build a repeatable test suite for each JDK/vendor in the system:

| Item | Test | Evidence to Retain |
|---|---|---|
| Runtime | `java --version`, `java.home`, vendor | Version/build and JDK path |
| Security properties | `-XshowSettings:security`, `java.security.debug=properties` | Policy values and included files |
| JDK 27 runtime policy | `jcmd VM.security_properties` | Properties of the running process |
| Providers | List providers and run smoke test | Providers, algorithms, actual errors |
| Key strength | `Cipher.getMaxAllowedKeyLength` and AES-256-GCM round trip | Maximum key size and encryption result |
| PKCS12 | `keytool -list`, `KeyStore.load` | Integrity load, aliases, entries, and certificates |
| PBMAC1 | Create PKCS12 with `PBEWithHmacSHA256` then read back | Readability across all target runtimes/tools |
| Certificates | PKIX validation and TLS handshake | Trust anchors, chain, SAN, validity, algorithm constraints |
| JAR | `jarsigner -verify -strict` | Signatures, digests, warnings, and trust |
| JCE providers | Verify JAR signature and load provider | Code-signing certificate and provider services |
| TLS 1.3 PQ | JSSE handshake debug on JDK 27 | Actually negotiated named group |
| ML-KEM/ML-DSA | Generate, store, read, and use keys on JDK 26/27 | Encoding and cryptographic operation results |

Save additional logs and configurations, but redact passwords, private keys, PSKs, tokens, and sensitive data. You can record SHA-256 fingerprints of certificates/public keys to compare across environments without logging complete secrets.

## 14. Error Classification and Investigation Guide

| Error | Common Cause | Next Check |
|---|---|---|
| `NoSuchAlgorithmException` | Provider lacks algorithm or policy blocks service/algorithm | Provider list, `jdk.crypto.disabledAlgorithms`, standard names, and key type |
| `NoSuchPaddingException` | Provider does not support the padding in the transformation | Split transformation and check provider support |
| `InvalidKeyException` | Wrong key type, key size, parameters, or invalid key | `KeyFactory`, `KeyPairGenerator`, provider, and algorithm parameters |
| `InvalidAlgorithmParameterException` | Incompatible parameters or restricted algorithm | Policy, parameter spec, and provider |
| `AEADBadTagException` | Ciphertext/AAD/key/nonce mismatch or tampered data | Inspect input bytes; never consume failed plaintext |
| `IOException` on `KeyStore.load` | Wrong password, invalid integrity MAC, corrupt file, or unsupported format | Password prompt, keystore type, PBMAC1, and runtime |
| `CertPathValidatorException` | Invalid certificate chain, policy blocks algorithm, or unsuitable trust anchor | `certpath` debug, root CA, validity, key size, and disabled list |
| `SSLHandshakeException` | No common protocol/cipher/group, untrusted certificate, or provider error | JSSE handshake debug, named groups, signature schemes, and trust manager |
| `SecurityException: JCE cannot authenticate provider` | Provider JAR lacks a signature trusted by Oracle JDK | `jarsigner -verify -verbose -certs` and code-signing certificate |
| JAR treated as unsigned | Signature/digest uses disabled algorithm or invalid signature | `jarsigner -verify -strict` and `java.security` policy |

Do not collapse every security failure into "JDK does not support algorithm." An error can stem from provider, policy, certificate chain, format, password, parameters, or handshake configuration. Preserve the full exception cause and enable the right debug flag for each layer.

## 15. Pre-Release Testing Workflow

1. Select the exact JDK build and executable production will run.
2. Collect security properties, provider order, truststore, and crypto strength policy.
3. Run smoke tests for `MessageDigest`, `Cipher`, `Signature`, and actual key sizes.
4. Test PKCS12 with `keytool` and the `KeyStore` API; verify private keys/certificates if the app uses them.
5. Test certificate paths and TLS handshakes using the application's exact `SSLContext`/truststore.
6. Run `jarsigner` verification in strict mode on signed artifacts.
7. If custom providers exist, verify JAR signatures and load providers under the exact JDK distribution.
8. Test PBMAC1 if creating new PKCS12 files or exchanging files across runtimes.
9. If using ML-KEM/ML-DSA, test PKCS #8 formats when exchanging between JDK 26 and 27.
10. If using TLS on JDK 27, confirm hybrid named groups are actually negotiated when peers support them.
11. Run integration tests inside containers/VMs/services matching production, not just in a developer terminal.
12. Record results, errors, policies, and fingerprints; release only when mandatory tests pass or exceptions have explicit approval.

Do not modify the master `java.security` of a shared JDK just to make a test pass. Use a separate runtime or dedicated security properties file in a lab environment, then launch a fresh process. When rolling out a new policy, test impact across all applications sharing that runtime.

## 16. Final Checklist

- [ ] Correct vendor, JDK build, `JAVA_HOME`, and toolchain.
- [ ] Inspected actual security properties and checked for system overrides.
- [ ] Distinguished disabled, legacy, unavailable, and unsupported.
- [ ] Tested actual cryptographic operations rather than just listing provider names.
- [ ] Checked AES key length and `crypto.policy`.
- [ ] New keystores use PKCS12; legacy files have a migration plan.
- [ ] Tested PBMAC1 and file readability across all target runtimes to support.
- [ ] Certificate chains, trust anchors, SANs, and validity periods are valid.
- [ ] TLS handshakes run with a real trust manager, not trust-all.
- [ ] JAR signatures verified with `jarsigner` strict mode.
- [ ] Third-party providers authenticated and loaded successfully.
- [ ] ML-KEM/ML-DSA private key encoding is compatible across JDKs.
- [ ] JDK 27 TLS hybrid groups confirmed via handshake when required.
- [ ] No passwords, private keys, or secrets written to logs.
- [ ] Disabled algorithms were not relaxed to mask compatibility errors.

## Official Documentation

- [Oracle — Security Properties File, Java SE 26](https://docs.oracle.com/en/java/javase/26/security/security-properties-file.html): configuration files, includes, system overrides, `-XshowSettings:security`, and debug properties.
- [Oracle — Disabled and Restricted Cryptographic Algorithms, Java SE 26](https://docs.oracle.com/en/java/javase/26/security/java-secure-socket-extension-jsse-reference-guide.html): scope of `jdk.certpath.disabledAlgorithms`, `jdk.tls.disabledAlgorithms`, and `jdk.crypto.disabledAlgorithms`.
- [JDK 26 Release Notes](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html): new JCE property, PBMAC1, JKS/JCEKS warnings, truststore changes, algorithms no longer implementation requirements, and provider code signing.
- [Java Security Standard Algorithm Names, Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/specs/security/standard-names.html): standard names for Cipher, Signature, MessageDigest, PBES2, PKCS12, and cryptographic services.
- [Oracle — JDK 26 Providers Documentation](https://docs.oracle.com/en/java/javase/26/security/oracle-providers.html): providers, algorithms, jurisdiction policies, and key limits.
- [Oracle — Java Cryptography Architecture Reference Guide, Java SE 27](https://docs.oracle.com/en/java/javase/27/security/java-cryptography-architecture-jca-reference-guide.html): providers, KeyStore, PKCS12, and cryptographic strength settings.
- [Java SE 26 API — KeyStore](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/KeyStore.html): loading, storing, checking integrity, and accessing entries.
- [Oracle — keytool Command, Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/keytool.html): reading, checking, creating, and converting keystores.
- [Oracle — jarsigner Command, Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jarsigner.html): verifying signatures, warnings, strict mode, and revocation checking.
- [Oracle — Security Updates in JDK 26](https://docs.oracle.com/en/java/javase/26/migrate/security-updates.html): overview of JDK 26 security updates.
- [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): ML-KEM/ML-DSA PKCS #8 encoding, `jcmd VM.security_properties`, TLS certificate compression, and TLS changes.
- [JDK 27 Release Notes — TLS Hybrid Key Exchange](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): hybrid named groups and how to verify the actual group in `ServerHello`.
- [RFC 9180 — Hybrid Public Key Encryption](https://www.rfc-editor.org/rfc/rfc9180.html): HPKE standard; reference when testing HPKE services used in applications.
- [Oracle — Java Cryptographic Roadmap](https://www.java.com/en/configure_crypto.html): update status of algorithms and cryptographic policies across JDK releases.

Cryptographic policies must be tested on the exact runtime and provider being deployed. For JDK 26, new items requiring dedicated verification are `jdk.crypto.disabledAlgorithms` and PBMAC1 for PKCS12. When targeting JDK 27, add tests for hybrid TLS and ML-KEM/ML-DSA encoding. Conclude compatibility only after actual data is read, cryptographic operations complete, and certificates/JARs/TLS are verified under the exact production configuration.
