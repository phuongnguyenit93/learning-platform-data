# Selecting Protocols and Cipher Suites per Modern Security Policies

## 1. Why must there be an explicit TLS policy?

TLS protects connections by negotiating protocol version, cipher suite, key exchange parameters, and signature algorithms. A connection is only secure when all of these components together meet the system's security policy. Simply calling **SSLContext.getInstance("TLS")** does not by itself guarantee that the session uses the desired TLS version or algorithms.

In Java, **SSLContext** and **SSLEngine** are the foundational APIs for creating and operating TLS connections. Applications need to know:

- Which protocols are allowed to be negotiated.
- Which cipher suites match the protocol and provider.
- Which key exchange mechanisms and cryptographic groups are accepted.
- Which signature algorithms and certificates are allowed.
- Which algorithm constraints the JDK/provider is enforcing.
- How to inspect the actual protocol and cipher suite after the handshake.

**SSLContext** and **SSLEngine** have existed since Java 5, whereas TLS 1.3 is only supported by JSSE in JDK 11 and later. Therefore, this lesson focuses on current TLS policies and how to configure them on supported JDKs; Java 5 is the API's origin milestone, not a suitable runtime for deploying modern TLS.

## 2. Distinguishing protocol, cipher suite, and component algorithms

These concepts are related yet not synonymous:

| Component | What does it decide? | Example |
| --- | --- | --- |
| TLS protocol version | Handshake rules and record protocol | TLS 1.2, TLS 1.3 |
| Cipher suite | Algorithm suite protecting application data and related hash | TLS_AES_128_GCM_SHA256 |
| Key exchange / named group | How the two parties establish a shared secret | ECDHE with X25519 or secp256r1 |
| Signature scheme | How handshake messages/certificates are signed and verified | RSA-PSS, ECDSA |
| Certificate path algorithm | Algorithms and keys used in the certificate chain | RSA, EC, SHA-256 |

With TLS 1.2, a cipher suite name usually indicates key exchange, authentication type, encryption algorithm, and MAC. For example **TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256** describes ECDHE, RSA authentication, and AEAD AES-GCM.

With TLS 1.3, the cipher suite specifies only the AEAD and HKDF hash. Key exchange group and signature scheme are negotiated separately. Therefore, you cannot infer the entire authentication or key exchange configuration solely from a TLS 1.3 cipher suite name.

## 3. Selecting TLS versions

For new systems, standard policy should allow:

- **TLS 1.3**: preferred choice when both sides and the provider support it.
- **TLS 1.2**: modern compatibility option when a peer does not yet support TLS 1.3.

TLS 1.0 and TLS 1.1 have been declared deprecated by the IETF. SSLv3 and older SSL versions are no longer suitable for modern deployments. Do not re-enable old protocols just to make an unmaintained peer connect successfully.

TLS 1.3 features a simplified handshake, removes many legacy cryptographic choices, and uses only AEAD cipher suites. TLS 1.2 can still be secure if restricted to strong cipher suites, forward-secret key exchange, and appropriate signatures.

Specific policies may be stricter, such as allowing only TLS 1.3 in internal systems with controlled clients. For systems integrating many partners, TLS 1.2 may be needed during a transition period; exceptions must have an owner, scope, and review deadline.

## 4. Modern cipher suites

### 4.1. TLS 1.3

Common TLS 1.3 cipher suites:

| Cipher suite | Data protection algorithm | Hash |
| --- | --- | --- |
| TLS_AES_128_GCM_SHA256 | AES-128-GCM | SHA-256 |
| TLS_AES_256_GCM_SHA384 | AES-256-GCM | SHA-384 |
| TLS_CHACHA20_POLY1305_SHA256 | ChaCha20-Poly1305 | SHA-256 |

These are AEAD options. The suite name does not indicate RSA or ECDSA, nor X25519 or another named group; those components are negotiated separately.

AES-GCM typically takes good advantage of AES hardware acceleration. ChaCha20-Poly1305 is an efficient choice on platforms lacking suitable AES acceleration. Actual selection also depends on performance, provider, hardware, and organizational standards.

### 4.2. TLS 1.2

For TLS 1.2, prioritize cipher suites with:

- ECDHE for forward secrecy.
- AES-GCM or ChaCha20-Poly1305 for AEAD encryption and authentication.
- RSA or ECDSA certificate signatures with strong hash algorithms, per PKI policy.

Common suite examples:

| Cipher suite | Key components |
| --- | --- |
| TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256 | ECDHE, RSA certificate, AES-128-GCM |
| TLS_ECDHE_ECDSA_WITH_AES_128_GCM_SHA256 | ECDHE, ECDSA certificate, AES-128-GCM |
| TLS_ECDHE_RSA_WITH_AES_256_GCM_SHA384 | ECDHE, RSA certificate, AES-256-GCM |
| TLS_ECDHE_ECDSA_WITH_AES_256_GCM_SHA384 | ECDHE, ECDSA certificate, AES-256-GCM |
| TLS_ECDHE_RSA_WITH_CHACHA20_POLY1305_SHA256 | ECDHE, RSA certificate, ChaCha20-Poly1305 |
| TLS_ECDHE_ECDSA_WITH_CHACHA20_POLY1305_SHA256 | ECDHE, ECDSA certificate, ChaCha20-Poly1305 |

These are examples for understanding how to read suites, not a mandatory list to force on every system. Certificates, providers, platforms, and compliance requirements may make certain suites unsuitable or unsupported.

### 4.3. Choices to exclude

Do not allow weak or obsolete algorithm groups in new deployments, such as:

- RC4, DES, 3DES, and EXPORT algorithms.
- NULL or anonymous cipher suites that do not authenticate the peer.
- Static RSA key exchange without forward secrecy.
- Legacy CBC choices when modern AEAD is available.
- MD5 or SHA-1 hashes for new signatures.
- Keys or key exchange groups that are too short per current security policy.

Do not try to maintain a manual blocklist in application code while ignoring JDK policy. Prohibited algorithms should be managed centrally through security configuration and runtime updates.

## 5. Key exchange and named groups

In TLS 1.2 and TLS 1.3, ECDHE is a common key exchange mechanism to achieve forward secrecy. Each session generates ephemeral secrets; later compromise of a certificate's private key does not automatically compromise past sessions provided ephemeral key generation and erasure are done properly.

Common named groups on modern platforms include:

- X25519.
- secp256r1 (NIST P-256).
- secp384r1 (NIST P-384).

Some environments following specific compliance standards may require different groups. Do not force a named group solely because it is present in a JDK; consider the provider, peer, and the organization's cryptographic policy.

Avoid weak groups, unvetted custom parameters, or insufficient key sizes. If configuring group restrictions, compatibility on both client and server sides must be tested.

## 6. Signature schemes and certificates

Cipher suites do not replace signature policy. TLS handshakes and certificates require signature algorithms supported by both sides and accepted by policy.

Modern choices typically include:

- RSA-PSS with appropriate key sizes and hashes.
- ECDSA with curves and hashes permitted by provider/policy.
- EdDSA when supported by JDK, provider, PKI, and peer.

Do not use MD5 or SHA-1 signatures for new configurations. Check key algorithm, key size, signature algorithm, and certificate path. A strong cipher suite cannot compensate for a weak certificate or untrusted trust anchor.

Two independent checks must be maintained:

1. Trust manager verifies the certificate chain and PKI policy.
2. Client verifies endpoint/hostname identity per application protocol.

Do not disable hostname verification to bypass SAN or hostname mismatch errors.

## 7. Configuring protocols on SSLEngine

**SSLEngine** allows reading supported protocols and currently enabled protocols:

```java
String[] supported = engine.getSupportedProtocols();
String[] enabled = engine.getEnabledProtocols();

System.out.println(Arrays.toString(supported));
System.out.println(Arrays.toString(enabled));
```

Do not equate the two lists. A supported protocol is not necessarily enabled; enabled protocols can also be further restricted by the provider's algorithm policy.

Example of selecting protocols from a modern allowlist while keeping only protocols enabled by the runtime:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

private static String[] intersect(
        String[] preferred, String[] available) {
    Set<String> availableSet =
            new HashSet<String>(Arrays.asList(available));
    List<String> selected = new ArrayList<String>();

    for (int i = 0; i < preferred.length; i++) {
        if (availableSet.contains(preferred[i])) {
            selected.add(preferred[i]);
        }
    }

    if (selected.isEmpty()) {
        throw new IllegalStateException(
                "No approved TLS protocol is enabled");
    }
    return selected.toArray(new String[selected.size()]);
}

String[] policyProtocols = {
        "TLSv1.3",
        "TLSv1.2"
};

engine.setEnabledProtocols(
        intersect(policyProtocols, engine.getEnabledProtocols()));
```

The code preserves restrictions already applied by the provider or administrator, while removing protocols outside the application's allowlist. If no suitable protocol remains, the connection is rejected in a fail-closed manner.

If deployment policy permits only TLS 1.3, the allowlist must contain only TLSv1.3. Do not add TLS 1.2 as a fallback when security requirements or regulations disallow it.

## 8. Configuring cipher suites

**SSLEngine** provides:

```java
String[] supportedSuites = engine.getSupportedCipherSuites();
String[] enabledSuites = engine.getEnabledCipherSuites();

System.out.println(Arrays.toString(supportedSuites));
System.out.println(Arrays.toString(enabledSuites));
```

The provider usually pre-enables a set of suites selected by runtime policy. You should keep these secure defaults unless the application has specific compatibility or compliance requirements.

If further narrowing is needed, use a tested allowlist and intersect with the enabled set:

```java
String[] preferredSuites = {
        "TLS_AES_128_GCM_SHA256",
        "TLS_AES_256_GCM_SHA384",
        "TLS_CHACHA20_POLY1305_SHA256",
        "TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256",
        "TLS_ECDHE_ECDSA_WITH_AES_128_GCM_SHA256",
        "TLS_ECDHE_RSA_WITH_AES_256_GCM_SHA384",
        "TLS_ECDHE_ECDSA_WITH_AES_256_GCM_SHA384",
        "TLS_ECDHE_RSA_WITH_CHACHA20_POLY1305_SHA256",
        "TLS_ECDHE_ECDSA_WITH_CHACHA20_POLY1305_SHA256"
};

engine.setEnabledCipherSuites(
        intersect(preferredSuites, engine.getEnabledCipherSuites()));
```

This is an example of further filtering on top of the enabled suite set, not a mandatory configuration. If the result is empty, do not automatically fall back to weak suites; review the JDK/provider and deployment policy.

Cipher suites must be compatible with enabled protocols, server certificates, signature schemes, named groups, and peer capabilities. A suite appearing in the supported list does not guarantee it will negotiate successfully.

## 9. Using SSLParameters for unified configuration

On modern JDKs, **SSLParameters** groups parameters for a connection:

```java
SSLParameters parameters = engine.getSSLParameters();
parameters.setProtocols(new String[] {
        "TLSv1.3",
        "TLSv1.2"
});
engine.setSSLParameters(parameters);
```

This example illustrates the API. In production, filter protocols against an allowlist and the runtime-permitted set as in the previous section, rather than assuming every provider supports both.

**SSLParameters** was added in Java 6. It can be used to configure protocols, cipher suites, endpoint identification, and algorithm constraints. Some methods date from Java 7 onward, such as endpoint identification and algorithm constraints; check the application's minimum JDK version before using them.

Do not create a new empty SSLParameters and accidentally wipe out useful default parameters. Retrieve the current configuration from the engine, modify only what is needed, and set it back.

## 10. JDK algorithm policies

JSSE does not rely solely on the protocol and cipher suite lists set by the application. The JDK also enforces centralized algorithm constraints.

Security properties worth knowing:

| Property | Scope |
| --- | --- |
| **jdk.tls.disabledAlgorithms** | Disables protocols, ciphers, keys, or algorithms in TLS |
| **jdk.certpath.disabledAlgorithms** | Constrains algorithms and keys when validating certificate paths |
| **jdk.tls.legacyAlgorithms** | Classifies legacy algorithms with lower priority that may only be used when needed for compatibility, depending on provider/policy |

These properties reside in JDK security configuration, usually managed via the **java.security** file or supplemental security configuration. They are not simply system properties that an application can arbitrarily set via **System.setProperty()**.

Do not delete or relax the disabled algorithms list just to connect to a legacy peer. If an exception exists, it must undergo risk assessment, be narrowly scoped, time-bound, and approved through security governance.

### 10.1. Distinguishing disabled algorithms from enabled cipher suites

**getEnabledCipherSuites()** reflects suites enabled on the engine. However, a suite or component algorithm can still be rejected by algorithm constraints during the handshake, for example due to a certificate key being too short or a banned signature.

Therefore:

- The application sets protocol/suite allowlists.
- The JDK/provider applies disabled algorithms and algorithm constraints.
- The trust manager checks the certificate chain.
- Endpoint identification checks the hostname.

These control layers complement one another; no single cipher suite list replaces the full policy.

## 11. AlgorithmConstraints for custom policies

Modern JDKs allow setting additional **AlgorithmConstraints** on **SSLParameters**. This mechanism fits when an application has requirements stricter than provider policy.

Conceptual example:

```java
SSLParameters parameters = engine.getSSLParameters();
parameters.setAlgorithmConstraints(applicationConstraints);
engine.setSSLParameters(parameters);
```

**applicationConstraints** is an application-supplied implementation checking primitives and algorithms against an approved policy. Do not write a homegrown filter based on simple string matching and consider it sufficient cryptographic control.

**AlgorithmConstraints** and **SSLParameters.setAlgorithmConstraints()** have existed since Java 7. This is not a Java 5 API. Without custom policy requirements, keeping the JDK's default constraints is usually safer and easier to maintain.

## 12. Configuring named groups and signature schemes

Some providers allow managing key exchange groups and signature algorithms via JDK-specific configuration. For example, named groups can be controlled via the **jdk.tls.namedGroups** property on supporting JDKs.

Do not set this property merely based on a list copied from another environment. Before restricting:

1. Verify the JDK/provider supports the intended groups.
2. Confirm peer compatibility.
3. Confirm PKI policy and compliance requirements permit them.
4. Test handshakes, certificates, and performance in a representative environment.
5. Have a controlled rollback plan if the configuration causes disruption.

Signature schemes are affected by certificates, providers, key algorithms, and security policy. Do not confuse enabling an AES-GCM cipher suite with having allowed RSA-PSS or ECDSA signatures.

## 13. Consistent client and server configuration

Client and server do not necessarily need the exact same cipher suite list, yet must share at least one compatible combination of protocol, suite, key exchange, signature, and certificate to negotiate.

Example of configuring protocols on both engines:

```java
String[] allowedProtocols = {
        "TLSv1.3",
        "TLSv1.2"
};

clientEngine.setEnabledProtocols(
        intersect(allowedProtocols,
                clientEngine.getEnabledProtocols()));

serverEngine.setEnabledProtocols(
        intersect(allowedProtocols,
                serverEngine.getEnabledProtocols()));
```

In real deployments, the server may need suites matching the installed RSA or ECDSA certificate. The client needs a trust store and hostname verification. The server may require mTLS if the business needs certificate-based client authentication.

Do not solve handshake errors by enabling every supported suite. Read the alerts and provider logs, pinpoint the exact incompatible component, and fix it according to policy.

## 14. Inspecting configuration before and after the handshake

Before the handshake, record enabled protocols and suites:

```java
System.out.println(
        Arrays.toString(engine.getEnabledProtocols()));
System.out.println(
        Arrays.toString(engine.getEnabledCipherSuites()));
```

After the handshake completes, retrieve the negotiated session info:

```java
SSLSession session = engine.getSession();

System.out.println("Protocol: " + session.getProtocol());
System.out.println("Cipher suite: " + session.getCipherSuite());
```

Only post-handshake information tells you the actual protocol and cipher suite used. Do not rely solely on intended configuration or the supported list.

Operational logs should record protocol, cipher suite, JDK/provider version, and peer verification outcome when needed for diagnostics. Do not log private keys, passwords, session secrets, or sensitive application data.

## 15. Analyzing negotiation failures

Some common causes:

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| No common protocol | Client/server enabled disjoint protocol sets | Compare enabled protocols and runtime policies |
| No common cipher suite | Both sides' allowlists do not intersect | Check enabled suites, protocols, and providers |
| Cannot select certificate | Key manager lacks matching alias/certificate | Check key store, EKU, key usage, and signature scheme |
| Untrusted certificate | Invalid trust anchor or certificate path | Check trust store and certpath constraints |
| Hostname mismatch | SAN does not match endpoint | Check hostname and endpoint identification |
| No common group | Both sides' named groups do not intersect | Check provider and group configuration |
| Signature algorithm rejected | Signature algorithm or key size fails policy | Check signature scheme and disabled algorithms |
| A suite shows enabled yet handshake still fails | Suite component blocked by algorithm constraints or incompatible | Check security properties and JSSE logs |

Do not downgrade protocols or enable weak algorithms as the first remediation step. Identify the cause at the right layer and then adjust the peer or configuration under an evaluated exception.

## 16. Testing TLS policy

A test suite should cover:

- Successful connection with TLS 1.3 when both sides support it.
- Successful connection with TLS 1.2 if policy permits fallback.
- Rejecting TLS 1.0/1.1 and legacy SSL.
- Rejecting cipher suites outside the allowlist.
- Rejecting untrusted or expired certificates.
- Rejecting mismatched hostnames.
- Rejecting certificates/keys/signature schemes blocked by disabled algorithms.
- Checking behavior when no common protocol or suite remains.
- Verifying protocol and cipher suite after the handshake.
- Testing client/server compatibility against the target provider and JDK.

Test both connection directions when the application acts as both client and server. A secure server configuration does not automatically ensure outbound clients verify peers properly.

## 17. Common mistakes

| Mistake | Cause | Resolution |
| --- | --- | --- |
| Thinking TLS means TLS 1.3 | Context name specifies the protocol family | Configure and verify enabled protocols |
| Checking only supported protocols | Supported does not mean enabled | Check enabled protocols as well |
| Allowing TLS 1.0/1.1 for compatibility | Uses deprecated protocols | Upgrade peer or isolate a time-bound exception |
| Picking suites without considering the certificate | RSA/ECDSA and signature schemes may be incompatible | Check key manager, certificate, and peer |
| Thinking TLS 1.3 suites contain key exchange | TLS 1.3 separates suites from group/signature | Check each negotiated component |
| Setting a single global cipher suite list | Providers and workloads may differ | Keep secure defaults or use tested allowlists |
| Removing disabled algorithms on handshake failure | Weakens the entire runtime | Find root cause and fix peer/config at the right layer |
| Checking only before handshake | Intended config is not the negotiated outcome | Read SSLSession after handshake |
| Forcing a named group unsupported by peer | Two sides lack a common key exchange | Check group/provider and compliance requirements |
| Using Java 5 runtime for modern TLS | Runtime lacks TLS 1.3 and is end-of-life | Deploy on a supported modern JDK |

## 18. Self-check exercises

1. Distinguish protocol version, cipher suite, named group, and signature scheme.
2. Why does a TLS 1.3 cipher suite not indicate RSA/ECDSA or key exchange?
3. List the protocols that should be permitted in a new system.
4. Distinguish a TLS 1.2 ECDHE-RSA-AES-GCM suite from a TLS 1.3 AES-GCM suite.
5. Why is forward secrecy an important property?
6. Write a code snippet filtering protocols by an allowlist and the runtime's currently enabled set.
7. Why should you not enable every cipher suite supported by the provider?
8. Distinguish jdk.tls.disabledAlgorithms from jdk.certpath.disabledAlgorithms.
9. What is the role of AlgorithmConstraints and from which Java version was it added?
10. Why does verifying the certificate chain not replace hostname verification?
11. List causes preventing a handshake from finding a common cipher suite.
12. Write a code snippet reading the actual negotiated protocol and cipher suite from SSLSession after the handshake.

## 19. Principles for applying in modern Java

- Prioritize TLS 1.3; retain TLS 1.2 when compatibility is needed and policy permits.
- Do not enable SSLv3, TLS 1.0, or TLS 1.1 in new systems.
- Prioritize AEAD such as AES-GCM or ChaCha20-Poly1305 and key exchanges with forward secrecy.
- Distinguish cipher suites, named groups, signature schemes, and certificate path policies.
- Keep JDK/provider secure defaults; only use custom allowlists once compatibility is tested.
- Respect jdk.tls.disabledAlgorithms and jdk.certpath.disabledAlgorithms; do not relax them arbitrarily.
- Verify both certificate chain and hostname per protocol.
- Check enabled protocols/suites before the handshake and actual negotiated results via SSLSession after the handshake.
- Document compatibility exceptions, owners, and removal deadlines.
- Deploy on a supported modern JDK; Java 5 is only the origin milestone of SSLContext/SSLEngine.

## References

- [Java SE 25 JSSE Reference Guide](https://docs.oracle.com/en/java/javase/25/security/java-secure-socket-extension-jsse-reference-guide.html) — protocols, cipher suites, providers, and JSSE configuration.
- [Java SE 25 JDK Security Guide](https://docs.oracle.com/en/java/javase/25/security/java-security-overview.html) — JDK security policies and algorithm configuration.
- [Java SE 25 API – SSLEngine](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/SSLEngine.html) — supported/enabled protocols and cipher suites.
- [Java SE 25 API – SSLParameters](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/SSLParameters.html) — configuring protocols, cipher suites, and algorithm constraints.
- [RFC 8446 – TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446.html) — TLS 1.3 cipher suites, key exchange, signature schemes, and handshake.
- [RFC 5246 – TLS 1.2](https://www.rfc-editor.org/rfc/rfc5246.html) — TLS 1.2 cipher suite structure and negotiation.
- [RFC 8996 – Deprecating TLS 1.0 and TLS 1.1](https://www.rfc-editor.org/rfc/rfc8996.html) — reasons for deprecating TLS 1.0 and TLS 1.1.
