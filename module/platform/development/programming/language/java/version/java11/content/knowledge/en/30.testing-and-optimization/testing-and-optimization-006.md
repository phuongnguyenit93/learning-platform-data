# Testing and Optimizing Java 11+: TLS, XDH, and ChaCha20 with Bad Inputs and Tampered Data

> **Goal:** Build **negative tests** for three cryptographic layers commonly used on Java 11+: TLS/JSSE, XDH (specifically X25519), and ChaCha20-Poly1305. Verify both valid connections and **wrong hostnames, untrusted certificates, invalid XDH public keys, wrong nonces/keys, modified ciphertext/tag/AAD, and truncated payloads**. Use only supported APIs; never re-enable TLS 1.0/1.1, never disable certificate verification, and never use bare ChaCha20 as if it provided integrity checking. Both programs at the end of the lesson were compiled with `javac --release 11` and run on modern OpenJDK HotSpot.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain that **TLS** is a channel-protection protocol, **XDH** is key agreement, **ChaCha20** is a stream cipher, and **ChaCha20-Poly1305** is authenticated AEAD.
2. Build a test matrix distinguishing **malformed data**, **invalid keys/configs**, **untrusted peers**, and **tampered ciphertext**.
3. Use `SSLContext`/`SSLSocket`/`SSLParameters` to create a loopback TLS 1.3 test connection with a controlled certificate.
4. Verify connections with valid certificates and matching hostnames; reject **mismatched hostnames** and **certificates absent from the trust store**.
5. Use `X25519`/`KeyAgreement` to verify two sides derive the same shared secret when exchanging valid keys.
6. Test rejection of malformed encoded public keys, low-order public points, and wrong-group keys; understand the difference between a **rejected key** and **MITM impersonation**.
7. Derive a symmetric key from an XDH shared secret via HKDF-HMAC-SHA256 instead of arbitrarily using the raw shared secret as a ChaCha key.
8. Encrypt and decrypt using `Cipher.getInstance("ChaCha20-Poly1305")` with AAD and a 12-byte nonce.
9. Assert `AEADBadTagException` for modified ciphertext, tag, AAD, wrong nonce, wrong key, and truncated payloads.
10. Test invalid nonce lengths and non-256-bit keys; avoid confusing input validation exceptions with authentication failures.
11. Prove that **bare ChaCha20 does not detect ciphertext modification**, motivating AEAD.
12. Run reproducible tests without weakening production security, logging sensitive keys/plaintext, or letting arbitrary caught exceptions turn into PASS.

## 2. Three Protection Layers and Responsibility Boundaries

~~~text
Java Application
  |
  | HTTP Client / SSL Socket
  v
TLS 1.3 (JSSE)
  |-- Negotiate protocol version / cipher suite / key exchange
  |-- Verify certificate and server identity (hostname)
  |-- Derive keying material from handshake transcript
  |-- AEAD protects TLS records against modification
  v
Application data sent inside the TLS channel

When building a custom encryption format (not TLS):
  X25519 / XDH  -> shared secret
                     |
                  HKDF with context
                     |
                 ChaCha20-Poly1305 key
                     |
               unique nonce + AAD
                     |
                  ciphertext + tag
~~~

**Do not mix up responsibilities:**

- **TLS** already performs the handshake, authenticates peers via trust/certificates, and protects TLS records per protocol; applications do not need (and should not) rewrite TLS using `Cipher`.
- **XDH** establishes a shared secret between two parties holding valid keys, yet **does not authenticate that the public key actually belongs to the intended peer**.
- **HKDF** derives structured keys from keying material; it **adds no authentication if XDH inputs were swapped by a MITM**.
- **ChaCha20** only provides byte-stream confidentiality and **does not detect modified data**.
- **ChaCha20-Poly1305** is **AEAD** (Authenticated Encryption with Associated Data): it authenticates ciphertext and AAD, yet **does not by itself solve replay, key ownership, or certificate trust**.
- Cipher suite `TLS_CHACHA20_POLY1305_SHA256` can be negotiated by TLS 1.3; TLS 1.3 **does not always use ChaCha20**, often picking AES-GCM depending on provider/configuration/peer.
- X25519 is supported in TLS 1.3 as a named group, yet **you cannot conclude a connection used X25519 merely because the JVM supports XDH**.

## 3. Why Are Negative Tests Necessary?

A single happy-path test like "encrypt → decrypt yields plaintext" proves only basic round-trip behavior. A security system must also reject these conditions:

| Category | Bad Input | Layer That Must Detect | Expectation |
| --- | --- | --- | --- |
| TLS trust | Self-signed certificate outside trust store | JSSE trust manager/PKIX | Handshake fails |
| TLS identity | Trusted certificate whose SAN does not match host | Endpoint identification | Handshake fails |
| TLS protocol | No compatible protocol/cipher suite | JSSE negotiation | Handshake fails |
| TLS record | Modified TLS record/bad tag | TLS record protection | Record/connection rejected; no fake plaintext delivered |
| XDH format | Corrupted encoded public key | `KeyFactory` | `InvalidKeySpecException` or appropriate exception |
| XDH group | X448 public key passed to X25519 exchange | `KeyAgreement` | Key rejected |
| XDH small-order | Low-order point, e.g., u = 0 | XDH provider/key agreement | Dangerous shared secret not used |
| XDH identity | MITM swaps in **mathematically valid** public key | Authentication/transcript binding | Must be caught by cert/signature/PSK auth; XDH alone misses it |
| AEAD ciphertext | Bit flipped in ciphertext | `ChaCha20-Poly1305` | Authentication tag mismatch |
| AEAD tag | Bit flipped in 16-byte tag | `ChaCha20-Poly1305` | Authentication tag mismatch |
| AEAD AAD | Modified header/sequence/type | `updateAAD` | Tag check fails |
| AEAD key/nonce | Wrong key or nonce of valid length | `doFinal` verification | Tag check fails |
| AEAD parameters | 11-byte nonce, 128-bit key | `Cipher.init` | Parameter/key validation failure |
| AEAD truncation | Truncated payload | `doFinal` | Fails authentication; plaintext not used |
| AEAD replay | Replaying an intact valid packet | **Application protocol state** | Rejected if sequence/message ID already seen; AEAD alone permits replay |

**Valid tests must distinguish causes**: a handshake can fail due to certificate, network error, or timeout. If the goal is testing hostname mismatch, never catch an arbitrary `Exception` and mark PASS; prove that the test server is listening, the trust store is right, and the happy path already passes.

## 4. TLS 1.3 on Java 11: Handshake and Verification

Java 11 supports TLS 1.3 via JSSE; later JDK updates/hotfixes may change default enabled algorithms and security constraints. A normal TLS 1.3 session performs:

1. Client proposes versions, cipher suites, named groups, and key shares.
2. Server selects compatible protocol parameters.
3. Both sides derive keying material and verify handshake transcripts.
4. Client checks certificate trust path, validity/usage/algorithm constraints, and hostname per client API/config.
5. Both sides use AEAD keys to protect application records.
6. If certificate/key exchange/Finished/record authentication fails, the protocol must fail rather than delivering data as an authenticated channel.

### Do Not Confuse Trust with Hostname

- **Certificate trusted:** has a validated trust chain up to trust anchors/policy.
- **Certificate matches hostname:** peer identity in SAN matches the server name the client actually connected to.
- Configuring a custom trust store **does not automatically verify hostname validity**.
- For raw `SSLSocket` applications, enable `SSLParameters.setEndpointIdentificationAlgorithm("HTTPS")` when HTTPS-style identity verification is desired.
- With `HttpsURLConnection`/`java.net.http.HttpClient`, keep default validation and only customize the trust store with clear reason; **never** install "trust-all"/"verify-all hostnames" to make tests pass.

### Do Not Assume Every TLSv1.3 Connection Uses ChaCha20

~~~java
SSLSession session = socket.getSession();

System.out.println(session.getProtocol());
System.out.println(session.getCipherSuite());
~~~

**Illustrative snippet** requiring an `SSLSocket socket` whose handshake completed. `getCipherSuite()` reports the negotiated suite; check it to verify the session's AEAD. Never infer from TLS 1.3 that the suite must be `TLS_CHACHA20_POLY1305_SHA256`, or infer group X25519 from a TLS 1.3 cipher suite name (the key exchange group is not in the suite name).

## 5. A Local TLS Test Suite — No Internet and No "Trust-All"

We generate a test certificate **exclusively for localhost** using `keytool`, then use:

- An `SSLServerSocket` bound to `127.0.0.1` allowing only TLS 1.3.
- A client **trusting this specific certificate**, connecting with peer name `localhost` → **PASS**.
- The same client/trust store, requiring identity verification for `not-localhost.example` → **rejected**.
- A client using an **empty trust store**, still connecting to `localhost` → **rejected**.

Opening a TCP socket to `127.0.0.1` and wrapping it via `SSLSocketFactory.createSocket(raw, peerHost, port, true)` tests **the hostname validated by the TLS client** without public DNS.

### Creating a Temporary Certificate

Run the command below **in a dedicated test directory** where `server.p12` does not yet exist:

~~~bash
keytool -genkeypair -alias localhost -keyalg EC -keysize 256 -sigalg SHA256withECDSA -storetype PKCS12 -keystore server.p12 -storepass changeit -keypass changeit -dname "CN=localhost,OU=Lab,O=Local,C=VN" -ext "SAN=dns:localhost" -validity 2 -noprompt
~~~

**Security note:** `changeit` is a password **deliberately public inside a disposable fixture**—never use it for production keystores. This self-signed certificate is not a public CA certificate. `SAN=dns:localhost` allows testing hostname `localhost`; the certificate is invalid for `not-localhost.example`.

## 6. Complete Java 11: TlsLocalNegativeLab.java

Create file **`TlsLocalNegativeLab.java`** with contents:

~~~java
import java.io.IOException;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.security.KeyStore;
import java.security.SecureRandom;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;

import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLException;
import javax.net.ssl.SSLParameters;
import javax.net.ssl.SSLServerSocket;
import javax.net.ssl.SSLSocket;
import javax.net.ssl.TrustManagerFactory;

public class TlsLocalNegativeLab {

    private static SSLContext context(KeyStore store, boolean server)
            throws Exception {
        SSLContext ctx = SSLContext.getInstance("TLS");

        if (server) {
            KeyManagerFactory kmf = KeyManagerFactory.getInstance(
                    KeyManagerFactory.getDefaultAlgorithm());
            kmf.init(store, "changeit".toCharArray());
            ctx.init(kmf.getKeyManagers(), null, new SecureRandom());
        } else {
            TrustManagerFactory tmf = TrustManagerFactory.getInstance(
                    TrustManagerFactory.getDefaultAlgorithm());
            tmf.init(store);
            ctx.init(null, tmf.getTrustManagers(), new SecureRandom());
        }
        return ctx;
    }

    private static KeyStore emptyTrust() throws Exception {
        KeyStore store = KeyStore.getInstance("PKCS12");
        store.load(null, null);
        return store;
    }

    private static String connect(
            SSLContext context, int port, String peerHost)
            throws Exception {
        Socket raw = new Socket();
        raw.connect(new InetSocketAddress("127.0.0.1", port), 4000);
        raw.setSoTimeout(5000);

        try (SSLSocket tls = (SSLSocket) context.getSocketFactory()
                .createSocket(raw, peerHost, port, true)) {

            tls.setSoTimeout(5000);
            SSLParameters p = tls.getSSLParameters();
            p.setProtocols(new String[] { "TLSv1.3" });
            p.setEndpointIdentificationAlgorithm("HTTPS");
            tls.setSSLParameters(p);
            tls.startHandshake();

            String protocol = tls.getSession().getProtocol();
            tls.getOutputStream().write(0x5A);
            tls.getOutputStream().flush();
            return protocol;
        }
    }

    private static boolean rejected(
            SSLContext ctx, int port, String host)
            throws Exception {
        try {
            connect(ctx, port, host);
            return false;
        } catch (SSLException expected) {
            return true;
        }
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: TlsLocalNegativeLab server.p12");
        }

        Path file = Paths.get(args[0]);
        if (!Files.isRegularFile(file)) {
            throw new IOException("Missing lab keystore");
        }

        KeyStore store = KeyStore.getInstance("PKCS12");
        try (java.io.InputStream in = Files.newInputStream(file)) {
            store.load(in, "changeit".toCharArray());
        }

        SSLContext serverCtx = context(store, true);
        SSLContext trusted = context(store, false);
        SSLContext untrusted = context(emptyTrust(), false);

        AtomicInteger serverGood = new AtomicInteger();
        AtomicInteger serverRejected = new AtomicInteger();
        AtomicReference<Throwable> serverError = new AtomicReference<>();

        try (SSLServerSocket listener = (SSLServerSocket)
                serverCtx.getServerSocketFactory().createServerSocket(
                        0, 8, InetAddress.getByName("127.0.0.1"))) {

            listener.setSoTimeout(10000);
            listener.setEnabledProtocols(new String[] { "TLSv1.3" });

            Thread thread = new Thread(() -> {
                for (int i = 0; i < 3; i++) {
                    try (SSLSocket peer =
                            (SSLSocket) listener.accept()) {

                        peer.setSoTimeout(5000);
                        peer.startHandshake();

                        if (peer.getInputStream().read() == 0x5A) {
                            serverGood.incrementAndGet();
                        }

                    } catch (IOException expectedForNegativeCase) {
                        if (i == 0) {
                            serverError.set(expectedForNegativeCase);
                            return;
                        }
                        // Client may send TLS alert or abruptly close
                        // when rejecting server identity.
                        serverRejected.incrementAndGet();

                    } catch (Throwable unexpected) {
                        serverError.set(unexpected);
                        return;
                    }
                }
            }, "tls-local-server");

            thread.start();

            String goodProtocol = connect(
                    trusted, listener.getLocalPort(), "localhost");

            boolean wrongHost = rejected(
                    trusted, listener.getLocalPort(),
                    "not-localhost.example");

            boolean noTrust = rejected(
                    untrusted, listener.getLocalPort(), "localhost");

            thread.join(12000);
            if (thread.isAlive()) {
                throw new IllegalStateException(
                        "TLS server did not finish");
            }
            if (serverError.get() != null) {
                throw new IllegalStateException(
                        "TLS server failed", serverError.get());
            }

            System.out.println("tls.goodHandshake="
                    + "TLSv1.3".equals(goodProtocol));
            System.out.println("tls.negotiatedProtocol="
                    + goodProtocol);
            System.out.println("tls.badHostnameRejected="
                    + wrongHost);
            System.out.println("tls.untrustedCertificateRejected="
                    + noTrust);
            System.out.println("tls.serverAccepted="
                    + serverGood.get());
            System.out.println("tls.serverNegativeConnections="
                    + serverRejected.get());
        }
    }
}
~~~

### Compiling and Running

~~~bash
javac --release 11 TlsLocalNegativeLab.java
java TlsLocalNegativeLab server.p12
~~~

**Actual stdout from a run on HotSpot** (TLS 1.3 supported, loopback bindable):

~~~text
tls.goodHandshake=true
tls.negotiatedProtocol=TLSv1.3
tls.badHostnameRejected=true
tls.untrustedCertificateRejected=true
tls.serverAccepted=1
tls.serverNegativeConnections=2
~~~

**Explanation:**

- `goodHandshake=true`: client has a matching trust entry and verifies `localhost` successfully.
- `badHostnameRejected=true`: the certificate is still in the trust store, yet **the assumed peer hostname does not match SAN**.
- `untrustedCertificateRejected=true`: hostname is `localhost`, yet the **trust store is empty**; the certificate is rejected.
- `serverAccepted=1`: one server connection read the application byte after handshake.
- `serverNegativeConnections=2`: two negative connections aborted. The server side may receive a **TLS alert or `SocketException`** when the client closes early; do not treat the server-side exception type as the primary proof of reason.
- The test confirms the client catches `SSLException`. When verifying the **exact cause**, add assertions on certificate identity/trust diagnostics and cause chains in the test environment; never assert verbatim exception message strings as they vary by provider/JDK/OS.
- Do not enable verbose `javax.net.debug` logging in production: TLS debugging can leak hostnames, certificates, handshake data, or sensitive info.

### TLS Fixture Lifecycle

The program opens a socket solely on `127.0.0.1`, spawns one server thread, accepts three clients, and closes when done. Its purpose is **not** to serve as a production HTTPS server. The trust keys and literal passwords here are strictly for disposable experiments.

## 7. TLS Negative Tests Without Rewriting the Record Cipher

TLS 1.3 already provides AEAD record protection and verifies Finished messages. To test implementation/protocol integration, focus on:

- Untrusted certificate → handshake rejected.
- Wrong hostname/SAN → handshake rejected.
- Expired cert / missing appropriate Extended Key Usage → rejected per policy.
- No shared enabled protocol/cipher suite → handshake rejected.
- Client permits only TLS 1.3, test server permits only TLS 1.2 → fails handshake when no fallback is allowed.
- Peer sends TLS record with invalid tag/length → record rejected; no unauthenticated plaintext delivered to application.
- Peer drops connection mid-handshake/response → protocol/transport error; never infer from EOF that the server accepted the request.
- Test timeouts, socket closure, and resource cleanup when handshakes fail.

**Never send tampered ciphertext across a production network**, disable certificate validation, or enable insecure fallbacks to TLS 1.0/SSLv3. To fault-inject TLS records, use a test proxy/record mutator **in an isolated lab**, asserting that **no forged data reaches the application**, rather than merely expecting a specific stack trace spelling.

### Why Does the Example Above Not Directly Modify TLS Record Bytes?

Because `SSLSocket` manages framing, AEAD sequence numbers, and the handshake transcript. Mutating bytes written to the socket application stream only changes **plaintext before TLS encryption**, which JSSE will validly encrypt rather than simulating "ciphertext tampered by an attacker". Testing tampering directly on **ChaCha20-Poly1305** later isolates authentication semantics without writing a custom TLS stack.

## 8. XDH/X25519: Key Agreement, Not Authentication

Java 11 supports algorithm names **`XDH`, `X25519`, `X448`**. In practice, X25519 is widely used for key agreement so two sides derive the same secret:

~~~text
Alice: private_a + public_a
Bob:   private_b + public_b

Alice sends public_a ------> Bob
Bob   sends public_b ------> Alice

Alice: X25519(private_a, public_b) = K
Bob:   X25519(private_b, public_a) = K
~~~

**Public keys may be transmitted**, while private keys must be protected. However, the scheme above is **vulnerable to MITM** if an attacker swaps both public keys. Both sides can still compute separate secrets with the attacker without realizing they are talking to the wrong peer.

To truly secure a session, you must **authenticate keys/handshake transcripts** with certificates/signatures/PSKs or an analyzed protocol. **TLS 1.3 does this**, so if the goal is simply network communication, use TLS instead of rolling a custom XDH+AEAD protocol.

### Java 11 API

~~~java
KeyPairGenerator generator =
        KeyPairGenerator.getInstance("X25519");

KeyPair alice = generator.generateKeyPair();
KeyPair bob = generator.generateKeyPair();

KeyAgreement agreement =
        KeyAgreement.getInstance("X25519");

agreement.init(alice.getPrivate());
agreement.doPhase(bob.getPublic(), true);
byte[] aliceSecret = agreement.generateSecret();
~~~

**Illustrative snippet** requiring `KeyPairGenerator`, `KeyPair`, `KeyAgreement` imports. Bob's side must run the symmetric protocol and both parties must authenticate peer keys on a real connection.

## 9. XDH Invalid Input: Three Cases to Test

### 9.1. Malformed Encoded Public Key

An X25519 public key is encoded as **X.509 SubjectPublicKeyInfo** when calling `PublicKey.getEncoded()`. Do not assume any arbitrary 32-byte array is a valid `X509EncodedKeySpec`.

~~~java
KeyFactory factory = KeyFactory.getInstance("X25519");
factory.generatePublic(
        new X509EncodedKeySpec(new byte[] { 0x30, 0x01 }));
~~~

**Illustrative snippet intentionally causing failure**. With truncated/corrupt DER/SPKI input, `generatePublic` must fail with `InvalidKeySpecException` (or an equivalent provider exception if testing other cases). Tests must ensure **the key is rejected**, rather than checking validity merely by file length.

### 9.2. Low-Order Public Point

X25519 has low-order points that can yield an insecure secret. Test `XECPublicKeySpec(NamedParameterSpec.X25519, BigInteger.ZERO)` and pass the key to `KeyAgreement`. In tested HotSpot SunEC, the agreement method **rejects low-order points** with `InvalidKeyException`. Other providers may reject upfront in `KeyFactory`; both are safe behaviors to test.

Never **rely on** an all-zero 32-byte output as an encryption key; if a provider accepts a dangerous public key, system design must enforce security policy. **Never bypass validation just to complete a handshake**.

### 9.3. Group Mismatch

An X448 public key does not belong to the X25519 group. The test passes an X448 public key into an X25519 agreement and verifies `InvalidKeyException`. Never try to "slice bytes/key specs to match byte length" to force compatibility between curves—that destroys the cryptographic meaning.

### Note: Invalid Key Differs from Unauthenticated Peer

A **mathematically valid** X25519 public key sent by a MITM passes group and format checks. **Key validation alone does not stop MITM**. Signature/certificate/PSK authentication, transcript binding, and downgrade protection are required. Avoid the fallacy "doPhase() succeeded, so the server is authentic".

## 10. HKDF After XDH: Turning Keying Material Into an AEAD Key

`KeyAgreement.generateSecret()` returns **shared secret bytes**, not a key directly suitable for every purpose. In a custom construction (used solely for this lab), a KDF and context info are needed.

**HKDF-HMAC-SHA256 (RFC 5869)** has two steps:

1. **Extract:** `PRK = HMAC(salt, sharedSecret)`.
2. **Expand:** `OKM = HMAC(PRK, info || 0x01)` for a single 32-byte output block.

To derive more than 32 bytes, implement the full RFC HKDF-Expand loop; the program below **requires only 32 bytes**, so one block suffices.

~~~text
X25519 shared secret:      32 bytes
HKDF salt:                32 bytes randomly generated for the session
HKDF info:                "lesson/xdh-chacha20poly1305/v1"
HKDF output:              32-byte ChaCha20-Poly1305 symmetric key
~~~

**Lab model, not an authenticated production protocol.** Changing salt/info does not fix XDH MITM exposure. In production, use TLS or a standardized cryptographic protocol with authenticated key exchange.

### Domain Separation

Each distinct key purpose needs explicit `info`, e.g., `app/v1/client-to-server/encryption` and `app/v1/server-to-client/encryption`. Do not reuse the same key, nonce, and "data type" across different purposes without context. For multi-message protocols, use a designed key schedule/sequence and nonce management, **rather than just picking random nonces and forgetting replay tracking**.

## 11. How Do ChaCha20 and ChaCha20-Poly1305 Differ?

| API/Algorithm | Confidentiality | Detects Modification | Java 11 Parameters |
| --- | --- | --- | --- |
| `Cipher.getInstance("ChaCha20")` | Stream cipher encryption | **No** authentication | `ChaCha20ParameterSpec(nonce12, counter)` |
| `Cipher.getInstance("ChaCha20-Poly1305")` | AEAD encryption + Poly1305 tag | **Yes**, when key/nonce/AAD are used properly | `IvParameterSpec(nonce12)` |
| TLS 1.3 cipher suite ChaCha20-Poly1305 | AEAD in TLS record protocol | Yes, sequence/keys managed by JSSE | Do not instantiate `Cipher` in application |
| `Cipher.getInstance("AES/GCM/NoPadding")` | Alternative AEAD | Yes, with proper nonce/key policy | `GCMParameterSpec` |

**Do not use `ChaCha20ParameterSpec` to initialize `ChaCha20-Poly1305`**; in SunJCE on Java 11+, the AEAD mode expects `IvParameterSpec` holding a **12-byte nonce**. For bare ChaCha20, `ChaCha20ParameterSpec` carries the 12-byte nonce plus an initial counter.

### Parameter Sizes to Remember

- ChaCha20 key: **256 bits = 32 bytes**.
- ChaCha20-Poly1305 nonce: **96 bits = 12 bytes**.
- Poly1305 authentication tag: **128 bits = 16 bytes**.
- Java AEAD `doFinal` output typically contains **ciphertext plus appended tag**, not plaintext.
- AAD is not encrypted, yet it is authenticated: altering AAD must fail verification.
- **Nonces are not secret**, yet **must never be reused with the same key to encrypt another message**.
- Every encryption operation needs a unique nonce per key; for long-lived protocols, use a **bounded nonce schedule/counter and rotation**, not blind random nonces without tracking message volume.

### API Ordering Rule

~~~java
cipher.init(Cipher.ENCRYPT_MODE, key, new IvParameterSpec(nonce));
cipher.updateAAD(headerBytes);
byte[] ciphertextWithTag = cipher.doFinal(plaintext);
~~~

**Illustrative snippet**: `headerBytes` is authenticated without being encrypted. `updateAAD` must precede processing ciphertext/plaintext via `update/doFinal`. Never call `doFinal` again on the same state to encrypt a second message without reinitializing with a new nonce.

## 12. AEAD Bad Input and Tampering Scenarios

Tests must isolate distinct failure classes:

### Tampered Ciphertext

Clone a validly generated ciphertext; flip **one bit** in the data portion without touching the original. On decrypt, the tag mismatches and `Cipher.doFinal` throws `AEADBadTagException`. **Never consume any temporary plaintext bytes before the tag is verified**.

### Tampered Tag

Clone the message and flip one bit in the final 16-byte tag. Expect `AEADBadTagException`. Do not assert exact exception message strings as providers may vary wording.

### Tampered AAD

Keep ciphertext/key/nonce intact, but pass different AAD to `updateAAD`. Verification must fail. This guarantees metadata like `message type`, `version`, and `sequence` cannot be altered and accepted under the same key/nonce.

### Wrong Key or Nonce

If the key/nonce has the **right length but a different value**, initialization can succeed; failure surfaces only during tag verification in `doFinal`. Never assume "Cipher.init succeeded" means the peer holds the same key.

### Truncated Payload

If ciphertext/tag is truncated, verification fails. Inputs still long enough to hold a tag but failing verification usually throw `AEADBadTagException`; overly short or malformed inputs may cause the API/provider to throw a different exception. Tests should specify **where truncation occurred** and verify no authenticated plaintext is emitted.

### Wrong Key/Nonce Length

This is **parameter validation**, before any tag verification: an 11-byte nonce may throw `InvalidAlgorithmParameterException` in `Cipher.init`; a 16-byte key instead of a 32-byte ChaCha20 key throws `InvalidKeyException`.

### Replaying a Valid Packet

AEAD detects modification yet **does not automatically detect someone replaying an unmodified valid message+nonce+AAD**. At the application layer, track message ID/sequence numbers, bound receive windows, and bind context/session. **A fresh nonce during encryption does not replace anti-replay verification during decryption**.

## 13. Complete Java 11: CryptoBadInputLab.java

This example generates X25519 keypairs, runs HKDF for a 32-byte key, encrypts **one message** using ChaCha20-Poly1305 with a random 12-byte nonce, and tests modifications on **copies of the ciphertext**. **Decrypting the same ciphertext in tests** does not reuse a nonce to **encrypt** a new message. Finally, it uses a **completely separate** raw ChaCha20 key/nonce to demonstrate that modified data can still decrypt without an authentication error.

Create file **`CryptoBadInputLab.java`**:

~~~java
import java.math.BigInteger;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.InvalidKeyException;
import java.security.KeyFactory;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.MessageDigest;
import java.security.PublicKey;
import java.security.SecureRandom;
import java.security.spec.InvalidKeySpecException;
import java.security.spec.NamedParameterSpec;
import java.security.spec.X509EncodedKeySpec;
import java.security.spec.XECPublicKeySpec;
import java.util.Arrays;

import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.KeyAgreement;
import javax.crypto.Mac;
import javax.crypto.spec.ChaCha20ParameterSpec;
import javax.crypto.spec.IvParameterSpec;
import javax.crypto.spec.SecretKeySpec;

public class CryptoBadInputLab {
    private static final SecureRandom RANDOM = new SecureRandom();

    @FunctionalInterface
    interface CryptoAttempt {
        void run() throws Exception;
    }

    private static boolean rejectsBadTag(CryptoAttempt op)
            throws Exception {
        try {
            op.run();
            return false;
        } catch (AEADBadTagException expected) {
            return true;
        }
    }

    private static byte[] shared(KeyPair self, PublicKey remote)
            throws Exception {
        KeyAgreement exchange =
                KeyAgreement.getInstance("X25519");
        exchange.init(self.getPrivate());
        exchange.doPhase(remote, true);
        return exchange.generateSecret();
    }

    private static byte[] hkdf32(byte[] ikm,
            byte[] salt, byte[] info)
            throws GeneralSecurityException {

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(salt, "HmacSHA256"));
        byte[] prk = mac.doFinal(ikm);

        mac.init(new SecretKeySpec(prk, "HmacSHA256"));
        mac.update(info);
        mac.update((byte) 1);
        byte[] key = mac.doFinal();

        Arrays.fill(prk, (byte) 0);
        return key;
    }

    private static byte[] seal(byte[] key, byte[] nonce,
            byte[] aad, byte[] plaintext) throws Exception {

        Cipher c = Cipher.getInstance("ChaCha20-Poly1305");
        c.init(Cipher.ENCRYPT_MODE,
                new SecretKeySpec(key, "ChaCha20"),
                new IvParameterSpec(nonce));
        c.updateAAD(aad);
        return c.doFinal(plaintext);
    }

    private static byte[] open(byte[] key, byte[] nonce,
            byte[] aad, byte[] ciphertext) throws Exception {

        Cipher c = Cipher.getInstance("ChaCha20-Poly1305");
        c.init(Cipher.DECRYPT_MODE,
                new SecretKeySpec(key, "ChaCha20"),
                new IvParameterSpec(nonce));
        c.updateAAD(aad);
        return c.doFinal(ciphertext);
    }

    private static boolean invalidNonceRejected(byte[] key)
            throws Exception {
        Cipher c = Cipher.getInstance("ChaCha20-Poly1305");
        try {
            c.init(Cipher.ENCRYPT_MODE,
                    new SecretKeySpec(key, "ChaCha20"),
                    new IvParameterSpec(new byte[11]));
            return false;
        } catch (
                java.security.InvalidAlgorithmParameterException expected) {
            return true;
        }
    }

    private static boolean shortKeyRejected(byte[] nonce)
            throws Exception {
        Cipher c = Cipher.getInstance("ChaCha20-Poly1305");
        try {
            c.init(Cipher.ENCRYPT_MODE,
                    new SecretKeySpec(new byte[16], "ChaCha20"),
                    new IvParameterSpec(nonce));
            return false;
        } catch (InvalidKeyException expected) {
            return true;
        }
    }

    private static boolean malformedPublicRejected()
            throws Exception {
        try {
            KeyFactory.getInstance("X25519").generatePublic(
                    new X509EncodedKeySpec(
                            new byte[] { 0x30, 0x01 }));
            return false;
        } catch (InvalidKeySpecException expected) {
            return true;
        }
    }

    private static boolean lowOrderPublicRejected(KeyPair ours)
            throws Exception {
        try {
            PublicKey lowOrder = KeyFactory.getInstance("XDH")
                    .generatePublic(new XECPublicKeySpec(
                            NamedParameterSpec.X25519,
                            BigInteger.ZERO));
            shared(ours, lowOrder);
            return false;
        } catch (InvalidKeySpecException |
                 InvalidKeyException expected) {
            return true;
        }
    }

    private static boolean wrongGroupRejected(KeyPair ours)
            throws Exception {
        KeyPair other = KeyPairGenerator.getInstance("X448")
                .generateKeyPair();
        try {
            shared(ours, other.getPublic());
            return false;
        } catch (InvalidKeyException expected) {
            return true;
        }
    }

    public static void main(String[] args)
            throws Exception {
        KeyPairGenerator kpg =
                KeyPairGenerator.getInstance("X25519");

        KeyPair alice = kpg.generateKeyPair();
        KeyPair bob = kpg.generateKeyPair();

        byte[] aliceShared =
                shared(alice, bob.getPublic());
        byte[] bobShared =
                shared(bob, alice.getPublic());

        System.out.println("xdh.sharedEqual="
                + MessageDigest.isEqual(
                        aliceShared, bobShared));

        byte[] salt = new byte[32];
        RANDOM.nextBytes(salt);

        byte[] info =
                "lesson/xdh-chacha20poly1305/v1"
                        .getBytes(StandardCharsets.UTF_8);

        byte[] aliceKey = hkdf32(aliceShared, salt, info);
        byte[] bobKey = hkdf32(bobShared, salt, info);

        System.out.println("hkdf.keysEqual="
                + MessageDigest.isEqual(
                        aliceKey, bobKey));

        byte[] nonce = new byte[12];
        RANDOM.nextBytes(nonce);

        byte[] aad = "type=lesson;seq=1"
                .getBytes(StandardCharsets.UTF_8);
        byte[] plaintext = "Xin chao, AEAD"
                .getBytes(StandardCharsets.UTF_8);

        byte[] ciphertext = seal(
                aliceKey, nonce, aad, plaintext);

        System.out.println("aead.roundTrip="
                + Arrays.equals(plaintext,
                        open(bobKey, nonce, aad, ciphertext)));

        byte[] corruptCiphertext = ciphertext.clone();
        corruptCiphertext[0] ^= 0x01;

        System.out.println(
                "aead.ciphertextTamperRejected="
                + rejectsBadTag(() ->
                        open(bobKey, nonce, aad,
                                corruptCiphertext)));

        byte[] corruptTag = ciphertext.clone();
        corruptTag[corruptTag.length - 1] ^= 0x01;

        System.out.println("aead.tagTamperRejected="
                + rejectsBadTag(() ->
                        open(bobKey, nonce, aad, corruptTag)));

        byte[] wrongAad = "type=lesson;seq=2"
                .getBytes(StandardCharsets.UTF_8);

        System.out.println("aead.aadTamperRejected="
                + rejectsBadTag(() ->
                        open(bobKey, nonce, wrongAad, ciphertext)));

        byte[] wrongNonce = nonce.clone();
        wrongNonce[0] ^= 0x01;

        System.out.println("aead.wrongNonceRejected="
                + rejectsBadTag(() ->
                        open(bobKey, wrongNonce, aad, ciphertext)));

        byte[] wrongKey = new byte[32];
        RANDOM.nextBytes(wrongKey);

        System.out.println("aead.wrongKeyRejected="
                + rejectsBadTag(() ->
                        open(wrongKey, nonce, aad, ciphertext)));

        byte[] truncated =
                Arrays.copyOf(ciphertext, ciphertext.length - 1);

        System.out.println("aead.truncatedRejected="
                + rejectsBadTag(() ->
                        open(bobKey, nonce, aad, truncated)));

        System.out.println("aead.badNonceLengthRejected="
                + invalidNonceRejected(aliceKey));
        System.out.println("aead.shortKeyRejected="
                + shortKeyRejected(nonce));
        System.out.println("xdh.malformedPublicRejected="
                + malformedPublicRejected());
        System.out.println("xdh.lowOrderPublicRejected="
                + lowOrderPublicRejected(alice));
        System.out.println("xdh.wrongGroupRejected="
                + wrongGroupRejected(alice));

        byte[] rawKey = new byte[32];
        byte[] rawNonce = new byte[12];
        RANDOM.nextBytes(rawKey);
        RANDOM.nextBytes(rawNonce);

        Cipher rawEncrypt = Cipher.getInstance("ChaCha20");
        rawEncrypt.init(Cipher.ENCRYPT_MODE,
                new SecretKeySpec(rawKey, "ChaCha20"),
                new ChaCha20ParameterSpec(rawNonce, 1));

        byte[] rawCiphertext =
                rawEncrypt.doFinal(plaintext);
        rawCiphertext[0] ^= 0x01;

        Cipher rawDecrypt = Cipher.getInstance("ChaCha20");
        rawDecrypt.init(Cipher.DECRYPT_MODE,
                new SecretKeySpec(rawKey, "ChaCha20"),
                new ChaCha20ParameterSpec(rawNonce, 1));

        byte[] rawPlain =
                rawDecrypt.doFinal(rawCiphertext);

        System.out.println("rawChaCha20.tamperUndetected="
                + !Arrays.equals(plaintext, rawPlain));

        Arrays.fill(aliceShared, (byte) 0);
        Arrays.fill(bobShared, (byte) 0);
        Arrays.fill(aliceKey, (byte) 0);
        Arrays.fill(bobKey, (byte) 0);
        Arrays.fill(rawKey, (byte) 0);
    }
}
~~~

### Compiling and Running

~~~bash
javac --release 11 CryptoBadInputLab.java
java CryptoBadInputLab
~~~

The APIs used are already present in Java 11. The program compiled with `javac --release 11` and ran successfully on modern OpenJDK HotSpot. If another provider does not support X448, low-order validation, or ChaCha20-Poly1305 the same way as SunJCE, tests must **report incompatibility/different support**, never silently skip failing cases.

### Verified Stdout

~~~text
xdh.sharedEqual=true
hkdf.keysEqual=true
aead.roundTrip=true
aead.ciphertextTamperRejected=true
aead.tagTamperRejected=true
aead.aadTamperRejected=true
aead.wrongNonceRejected=true
aead.wrongKeyRejected=true
aead.truncatedRejected=true
aead.badNonceLengthRejected=true
aead.shortKeyRejected=true
xdh.malformedPublicRejected=true
xdh.lowOrderPublicRejected=true
xdh.wrongGroupRejected=true
rawChaCha20.tamperUndetected=true
~~~

### What Does Each Line Mean?

- `xdh.sharedEqual=true`: matching public/private key pairs yield the same shared secret. **Does not prove the peer is authenticated**.
- `hkdf.keysEqual=true`: same IKM, salt, and info derive the same 32-byte key.
- `aead.roundTrip=true`: AEAD accepts a valid message and returns the exact plaintext.
- `aead.*TamperRejected`, `wrong*Rejected`, `truncatedRejected`: mismatched ciphertext/key/AAD/nonce cause tag verification failure.
- `badNonceLengthRejected` and `shortKeyRejected`: rejected immediately during parameter/key validation, **distinct** from tag mismatch.
- `xdh.malformedPublicRejected`: refuses to parse corrupted SPKI public key.
- `xdh.lowOrderPublicRejected`: refuses low-order public point on the tested path.
- `xdh.wrongGroupRejected`: X448 public key cannot be used as an X25519 public key.
- `rawChaCha20.tamperUndetected=true`: an unauthenticated stream cipher decrypts into **corrupted plaintext without raising an authentication error**. This demonstrates why AEAD must be used.

**Keys, nonces, and salts are random and differ on every run**, yet the boolean outputs above are the fixture's expected results on a compatible provider; never log or compare raw shared secrets, ciphertexts, or keys.

## 14. Writing Safe Assertions for Negative Tests

### 14.1. Never Treat "Any Exception = PASS"

Wrong pattern:

~~~java
try {
    decrypt(badMessage);
    fail("Expected an error");
} catch (Exception ignored) {
    // Wrong: can pass even on NullPointerException,
    // IOException, or another programming bug.
}
~~~

This is **broken illustrative code** with undefined helpers. In JUnit, exception assertions should **catch only the expected error category** and never catch assertion errors thrown by the test itself.

Proper pattern in plain Java:

~~~java
boolean rejected = false;

try {
    cipher.doFinal(corruptedCiphertext);
} catch (AEADBadTagException expected) {
    rejected = true;
}

if (!rejected) {
    throw new AssertionError(
            "Tampered AEAD ciphertext was accepted");
}
~~~

**Illustrative code** assuming `cipher` is initialized for DECRYPT with matching AAD already supplied via `updateAAD`. This separates verification failures from other bugs. If a provider throws a more general exception per its contract, document the compatibility test clearly instead of catching everything blindly.

### 14.2. Do Not Assert Raw Exception Strings

Messages like `"Tag mismatch"`, `"Tag mismatch!"`, or `"bad record MAC"` can change across JDKs/providers. Assert:

- Appropriate exception **category/class**;
- Failure timing;
- No untrusted plaintext delivered to business logic;
- Connection/cipher state released or invalidated;
- Logs omit keys, plaintext, tokens, or long raw ciphertexts.

### 14.3. Never Use Plaintext Before Tag Verification

With some AEAD APIs supporting streaming `update`, intermediate output can exist **before final authentication** depending on the provider. Consume/decode/process plaintext only after `doFinal` succeeds; for large files, design **quarantine/atomic commit** of output after verification. Never write partially decrypted data to a public destination file before discovering the tag failed.

## 15. Nonce Uniqueness: Test Properly Without Creating New Risks

ChaCha20-Poly1305 requires each **(key, nonce)** pair to encrypt **at most one message**.

**Consequence of reuse:** can leak relationships between plaintexts and break AEAD confidentiality/integrity. Never reuse key+nonce on real data just to see what happens.

### Scenarios to Test

1. Sequence counters increment properly through 0,1,2,... within a managed session.
2. Keys rotate on reconnect/rekey and reset sequences under the new key.
3. Process restarts never collide nonces under the **same key** (ideally using rotation/session keys).
4. Concurrent encryption uses thread-safe nonce allocation, never an unsynchronized mutable counter.
5. Decryption rejects old sequence/message IDs if the protocol requires anti-replay.
6. Encryption rejects 11-byte nonces or 16-byte keys.
7. Never cache and invoke `doFinal` repeatedly on the same encrypt cipher/IV for distinct messages.
8. Never confuse "12-byte random nonce" with a **guarantee of zero collisions** at arbitrary scale.

### Why Does the Lab Use a Random Nonce?

The fixture encrypts **one single message** under a freshly generated session key, so a random 96-bit nonce is straightforward. Multi-message systems require **structured nonce management**, per-key usage limits, and key rotation per a standardized protocol.

### Replay Differs from Tampering

An AEAD packet whose tag, AAD, and ciphertext are intact will **still pass tag verification** when replayed. For payments, balance updates, or control commands, the receiver must check **sequence/session ID/idempotency keys**; never rely on `AEADBadTagException` to stop duplicate business operations.

## 16. Testing TLS Against Still-Supported Security Configurations

### TLS 1.3 and TLS 1.2

In Java 11/modern applications, prefer TLS 1.3, allowing safe TLS 1.2 where compatibility is needed and organization policy permits. **Never enable TLS 1.0/1.1/SSLv3 just to make tests pass** or keep talking to legacy peers.

Sample socket test configuration:

~~~java
SSLParameters params = socket.getSSLParameters();
params.setProtocols(new String[] { "TLSv1.3" });
params.setEndpointIdentificationAlgorithm("HTTPS");
socket.setSSLParameters(params);
socket.startHandshake();
~~~

**Illustrative snippet** for a client `SSLSocket socket`. Do not copy this `"HTTPS"` setting mechanically onto a server socket or another identity protocol without understanding its semantics.

### Testing Downgrade and Suite Negotiation

In the lab:

- Client enables only TLS 1.3 and server enables only TLS 1.2 → **handshake must fail** due to no shared version.
- When TLS 1.2 is needed, restrict suites per security policy; never re-enable RC4, 3DES, static RSA key exchange, or NULL/anonymous cipher suites.
- When testing ChaCha20 suites, inspect `getSupportedCipherSuites()` and `getEnabledCipherSuites()`; a suite can be **supported yet disabled**, or enabled yet unselected by the peer.
- Never alter system-wide `jdk.tls.disabledAlgorithms` to force a weak algorithm to work for a legacy peer.
- Testing TLS 1.3 does not automatically confirm X25519 was used unless the handshake named group is checked via JSSE diagnostics/approved tooling.

### Cert-Specific Tests

- Unknown CA/empty trust;
- Expired or not-yet-valid certificate;
- Hostname missing from SAN;
- Incomplete certificate chain;
- Signature algorithm forbidden by policy;
- EKU/key usage unsuitable for server authentication;
- Server requires mutual TLS yet client sends no cert (if using mTLS);
- Certificate key change violating pinning policy;
- Revocation checks where infrastructure has an appropriate OCSP/CRL policy (do not assume online revocation is always enabled by default).

For expired-cert tests, generate a properly dated fixture via `keytool`/test CA; **never alter production system clocks**.

## 17. Key Agreement Tests Are Harder: Attackers Do Not Always Send Junk Bytes

A public input can be:

1. **Malformed:** fails to decode.
2. **Wrong group:** decodes, yet does not match X25519.
3. **Low order:** decodes syntactically, yet cannot yield a safe secret.
4. **Valid but unauthenticated:** completely valid, yet generated by an attacker.
5. **Replay of an old ephemeral key:** valid public key, yet not from the expected handshake/session.
6. **Cross-protocol confusion:** valid key, yet missing domain separation allows misuse in another context.

The `InvalidKeySpecException`/`InvalidKeyException` checks in code address **the first three categories**. They **cannot** detect categories 4–6. Real protocols need identity binding/certificates/signatures/transcript hashes/nonces/session identifiers.

**Never treat passing XDH key agreement tests as proof of TLS server authentication.** Conversely, a valid JSSE TLS connection authenticated per policy may negotiate a named group other than X25519; inspect the handshake outcome before making algorithm-specific claims.

## 18. Distinguishing Failure Classes: Invalid Input vs. Tampering

| What Failed | Typical Exception | Why | Action |
| --- | --- | --- | --- |
| Missing keystore/cert path | `IOException` | Broken lab setup | Fix fixture; **never** mark negative crypto PASS |
| Wrong keystore password | `IOException`/`UnrecoverableKeyException` | Cannot read private key | Fix setup/secret management |
| Invalid trust path | `SSLHandshakeException` | Chain validation failed | Reject peer, no insecure fallback |
| Wrong hostname | `SSLHandshakeException` or `SSLException` | Endpoint identity mismatch | Reject peer |
| Incompatible protocol | `SSLHandshakeException` | No negotiated version/suite | Upgrade peer; do not enable legacy |
| TCP closed | `SocketException`/`EOFException` | Transport failure; not necessarily crypto failure | Bounded retry with idempotency |
| Corrupt DER/SPKI public key | `InvalidKeySpecException` | Unparseable key | Reject input |
| Low-order/wrong-curve XDH public key | `InvalidKeyException` or spec error | Unsafe/incompatible | Reject key |
| Wrong ChaCha nonce length | `InvalidAlgorithmParameterException` | Requires 12 bytes | Reject request/schema |
| Wrong ChaCha key length | `InvalidKeyException` | Requires 32 bytes | Reject key config |
| Tampered ciphertext/tag/AAD | `AEADBadTagException` | Verification failed | Deliver no plaintext |
| Overly short ciphertext | `AEADBadTagException`/`IllegalBlockSizeException` per provider | No valid tag | Reject payload |
| Nonce reuse on encryption | May **not throw** | Violates security contract | Enforce protocol uniqueness |
| Full valid replay | May **not throw** | AEAD holds no replay history | Enforce anti-replay state |
| MITM supplies valid X25519 public key | XDH may **not throw** | Identity unauthenticated | Use TLS/certificates/signatures |

**Fail closed:** never fall back to unencrypted HTTP, skip certificate checks, decrypt with bare ChaCha20, or pick a default fallback key when TLS/AEAD fails.

## 19. Which Fields Should Tampering Tests Modify?

A fault-injection harness can clone valid packets and mutate individual parts:

~~~text
Envelope (custom app model, not a TLS record)
+---------+-----------+--------------+--------------------+
| version | keyId     | nonce[12]    | ciphertext || tag |
+---------+-----------+--------------+--------------------+
      \        \             \                 \
       \        \             \                 +-- Flip data/tag
        \        \             +-- Wrong nonce
         \        +-- AAD binding: keyId mismatch
          +-- AAD binding: version mismatch

AAD and key schedule determine which metadata is authenticated.
~~~

If an app stores `version`/`keyId` at the start of a file, bind critical fields into **AAD**. On decryption, recompute AAD from **untrusted-tamper-protected metadata** and strictly version the format.

### Invalid Length / Fuzzing

- Empty ciphertext;
- Ciphertext shorter than the 16-byte tag;
- Too-long or too-short tag;
- Nonces of 0, 11, 13, 64 bytes;
- Keys of 0, 16, 31, 33 bytes;
- DER public key truncated by 1 byte, altered length field, trailing garbage;
- Low-order X25519 public point;
- X448 public key passed to X25519 exchange;
- Null vs. empty vs. missing AAD (protocol rules must be explicit);
- Duplicate envelope/nonce/sequence;
- Very large input causing memory exhaustion.

**Every huge-input test needs an upper bound + memory/time limits.** Parsers must reject oversized payloads **before allocating huge arrays** to avoid DoS.

## 20. Optimization and Benchmarking: Measure What Matters

This topic sits in **testing and optimization**, yet "faster" is meaningless if authentication checks are removed.

### Metrics to Measure

| Group | Metric | Do Not Omit |
| --- | --- | --- |
| TLS | Handshake success/failure, handshake latency, session resumption | Hostname/cert verification |
| TLS | CPU/bytes/request latency, negotiated protocol/suite | TLS record authentication |
| XDH | Key pair generation time, agreement time | Key validation/authentication |
| KDF | HKDF time, memory | Salt/info domain separation |
| ChaCha20-Poly1305 | Throughput MB/s, p99 encrypt/decrypt, CPU | Nonce uniqueness/tag verification |
| Negative tests | Rejection rate/time, zero plaintext released | Never "catch all PASS" |
| Resources | Heap allocations, CPU, file/socket handles | Timeouts, closures, input size limits |

### Fair Benchmarking

1. Use the same JDK/vendor/CPU quota, workloads, and message sizes.
2. Warm up JIT before measuring across multiple forks/runs; **never** reuse key+nonce to encrypt the same plaintext thousands of times in a benchmark.
3. If benchmarking many encryptions, generate a **unique fresh nonce** per message; avoid rekeying every message if simulating a real protocol, while still managing nonces.
4. Measure `KeyPairGenerator`/`KeyAgreement`, HKDF, and AEAD separately instead of lumping everything into "ChaCha20 latency".
5. Re-verify correctness/tag failure after any provider/flag change.
6. Measure failure rate and failure latency on tampered inputs without timing/logging secret leaks.
7. For TLS, confirm which cipher suite was actually negotiated; provider/JDK changes can shift defaults.
8. Never disable authentication, hostname verification, or downgrade protocols to inflate benchmark numbers.
9. Never log raw keys, peer private material, session secrets, or real plaintext during debugging.
10. With harnesses like JMH, account for measurement overhead, forks, generated inputs, and nonce/key rotation.

**Specifically:** comparing bare `ChaCha20` against `ChaCha20-Poly1305` and choosing bare ChaCha "because it is faster" compares **different security contracts**; never use that to justify production use when integrity is required.

## 21. Recommended CI Test Matrix

| Case | Input | Expected Result | Included in the Two Demos? |
| --- | --- | --- | --- |
| TLS trusted cert + matching SAN | local `localhost` | Handshake succeeds | Yes |
| TLS trusted + wrong SAN | `not-localhost.example` | `SSLException` | Yes |
| TLS untrusted + matching SAN | empty trust store | `SSLException` | Yes |
| TLS protocol mismatch | client TLS 1.3 / server TLS 1.2 | Handshake failure | Extension guide |
| TLS expired cert | Expired cert fixture | Rejected per trust policy | Extension guide |
| TLS modified encrypted record | Fault-injection TLS proxy | Record rejected / no bogus plaintext | Extension guide |
| X25519 valid pair | Alice, Bob | Shared secrets equal | Yes |
| HKDF same input | Same secret/salt/info | Keys equal | Yes |
| XDH malformed encoded key | Corrupt SPKI | Rejected | Yes |
| XDH low-order public | Zero u coordinate | Rejected | Yes |
| XDH wrong group | X448 public key | Rejected | Yes |
| XDH MITM valid key | Test-proxy substitution | Auth fails when protocol binds identity | Guided, not pretending TLS |
| AEAD valid message | Exact key/nonce/AAD | Plaintext equal | Yes |
| AEAD ciphertext bit flip | Flip first byte | Tag rejection | Yes |
| AEAD tag bit flip | Flip last byte | Tag rejection | Yes |
| AEAD AAD mismatch | `seq=2` instead of `seq=1` | Tag rejection | Yes |
| AEAD wrong nonce | Same length, different bytes | Tag rejection | Yes |
| AEAD wrong key | Other 32-byte random key | Tag rejection | Yes |
| AEAD truncated payload | Drop 1 byte | Rejected | Yes |
| AEAD nonce length 11 | Invalid init parameters | Rejected | Yes |
| AEAD key length 16 | Invalid key | Rejected | Yes |
| Raw ChaCha20 altered bytes | Bit flip without tag | **Tampering not detected** | Yes, failure demo |
| AEAD replay | Same valid envelope twice | App rejects duplicate via state | Extension guide |
| Oversized input | > policy bound | Rejected before huge allocation | Extension guide |
| Concurrent nonce allocation | Parallel encrypt ops | No duplicate `(key,nonce)` | Extension guide |

### PASS Criteria

- Valid tests return exact plaintext, protocol, and message content.
- Every negative test actually feeds bad input into the layer under test.
- Rejection happens via the **right mechanism**, not merely because a fixture or port failed to start.
- Zero unauthenticated data reaches downstream business logic.
- Expired inputs or bad keys never trigger insecure fallbacks.
- Check for resource leaks/timeouts after failures.
- Never use test keys/passwords/certs in production or store sensitive logs.

## 22. Common Mistakes

| Mistake | Consequence | Right Way |
| --- | --- | --- |
| "TLS handshake succeeded = definitely the right server." | `SSLSocket` may have lacked hostname verification | Verify trust chain + endpoint identification |
| "Trusted self-signed cert = valid for any hostname." | Mismatched SAN remains dangerous | Enable hostname verification |
| "Catching any `Exception` is PASS." | Network errors or bugs pass as security rejections | Catch right exception + verify happy path |
| "Equal X25519 shared secrets = trusted peer." | MITM can still swap public keys | Authenticated key exchange / TLS |
| "A 32-byte public key is valid enough." | Format/curve/low-order may be wrong | `KeyFactory`/spec validation |
| "X448 works as X25519 if bytes are trimmed." | Wrong group | Reject wrong group |
| "ChaCha20 already detects bit flips." | Stream cipher lacks authentication | Use ChaCha20-Poly1305 |
| "`ChaCha20ParameterSpec` works for ChaCha20-Poly1305." | Wrong parameters | Use 12-byte `IvParameterSpec` |
| "`Cipher.init` succeeded means key and nonce match." | Wrong values may fail only at `doFinal` | Check AEAD tag |
| "Calling `updateAAD` after decrypting data." | May throw `IllegalStateException` / break protocol | Supply AAD before data |
| "`doFinal()` failed yet temporary plaintext is usable." | Feeds forged data into business logic | Accept only after tag verification |
| "Nonces can repeat since they are not secret." | Breaks AEAD security | Unique per key |
| "Random nonces guarantee zero collisions." | No absolute guarantee at scale | Bound messages + nonce schedule |
| "AEAD stops replay completely." | Replaying intact packets passes tag check | Anti-replay/app sequence tracking |
| "Valid XDH needs no HKDF." | Raw secret lacks key separation/context | KDF per protocol |
| "HKDF stops MITM." | KDF does not authenticate peers | Certificates/signatures/PSK |
| "TLS 1.3 always uses ChaCha20 or X25519." | Negotiation picks compatible algorithms | Inspect session/capabilities |
| "Disable hostname verification to benchmark." | Drops critical security | Benchmark with real validation |
| "Keep a trust-all `TrustManager` from tests by accident." | Production MITM risk | Scoped test trust store |
| "Log full keys/ciphertexts for debugging." | Exposes secrets and diagnostic artifacts | Log redacted metadata |
| "Leave TLS debug flags on long-term in prod." | Huge and sensitive logs | Enable briefly under strict control |
| "One negative test is enough." | Misses trust, host, protocol, AEAD, replay | Layered fault matrix |
| "Passing on one JVM means all providers behave identically." | Versions and provider policies differ | Test on target deployment JDK/vendor |

## 23. Pre-Deployment Security Checklist

- [ ] TLS trust store and hostname verification are active; zero trust-all/allow-all.
- [ ] TLS 1.0/1.1/SSLv3 are disabled and algorithm constraints remain intact.
- [ ] When TLS 1.2 is needed, allow only policy-compliant suites.
- [ ] Certificate SAN/expiry/EKU/path validation is tested.
- [ ] With mTLS, verify both client certificates and authorization.
- [ ] Do not rewrite TLS record encryption with `Cipher`.
- [ ] X25519 peer keys are authenticated/bound to the session transcript.
- [ ] Reject malformed/wrong-group/low-order XDH public inputs.
- [ ] Never use raw shared secrets directly across multiple key purposes.
- [ ] ChaCha20-Poly1305 uses a **32-byte key** and **12-byte nonce**, unique per key.
- [ ] AAD includes exact metadata/context to authenticate, with a strict format/version.
- [ ] Wrong ciphertext/tag/AAD/key/nonce causes the operation to **reject**.
- [ ] Never process plaintext before tag verification succeeds.
- [ ] Application enforces anti-replay/idempotency for side-effecting messages.
- [ ] Never use bare ChaCha20 where integrity is required.
- [ ] Negative tests assert exception categories without swallowing unexpected errors.
- [ ] Key material is stored securely with rotation and deletion policies.
- [ ] Oversized payloads are rejected before parsing/allocating.
- [ ] Lab password `changeit` is never used in production.
- [ ] Logs/metrics omit raw secrets/PII, with retention and ACLs.
- [ ] Retested on the exact Java 11 update/vendor or modern JDK used in production.
- [ ] Verified timeouts and thread/socket/keystore file cleanup on test failures.

## 24. Self-Check Questions

**1.** Why must a TLS client verify both the certificate chain and hostname?

Because a certificate may be trusted yet belong to **another server**. Without checking the hostname, the client can trust the wrong peer even with a validly signed certificate.

**2.** Can tests generate a self-signed certificate and use it as a trust anchor in the lab?

**Yes, inside an isolated lab**, when you control the key and trust store to prove verification logic. Never turn a lab trust store into a trust-all configuration.

**3.** Does X25519 producing the same secret on both sides eliminate MITM?

**No.** XDH alone does not prove peer identity. Proper protocol authentication/transcript binding is required.

**4.** If `KeyFactory.generatePublic` succeeds on an X25519 input, is the public key always safe?

**No.** You must consider group, low-order points, key agreement, and whether the peer is authenticated.

**5.** If bare ChaCha20 decrypts a ciphertext with a flipped bit without throwing an exception, is that abnormal?

**No.** That is the property of an **unauthenticated** stream cipher. Use ChaCha20-Poly1305 for integrity.

**6.** With ChaCha20-Poly1305, where is a bad tag detected?

Normally in `Cipher.doFinal` during decryption and tag verification, throwing an exception like `AEADBadTagException`.

**7.** How do an 11-byte nonce and a valid-length 12-byte wrong-value nonce differ?

An 11-byte nonce can be rejected **immediately at init**; a wrong 12-byte nonce may succeed at init yet **fail the tag check**.

**8.** If AAD is modified while ciphertext is untouched, is the tag still valid?

**No.** AEAD authenticates AAD alongside ciphertext, so an AAD mismatch causes verification failure.

**9.** Can the same nonce be reused to encrypt another message with the same ChaCha20 key?

**No.** A unique `(key,nonce)` pair must be maintained for every encryption operation.

**10.** Does AEAD by itself block an attacker from replaying an intact valid ciphertext/tag twice?

**No.** An intact packet passes tag verification; the application must enforce anti-replay state/sequences/idempotency.

**11.** Why not catch `Exception` across all negative tests?

Because a test could fail due to fixture issues, networking, NPE, or a code bug rather than the cryptographic layer rejecting bad input.

**12.** Does running TLS 1.3 guarantee ChaCha20-Poly1305 and X25519 are in use?

**No.** Inspect the negotiated cipher suite and named group via proper handshake diagnostics if required.

## 25. Official, Currently Applicable References

1. [Oracle Java 11 — JSSE Reference Guide](https://docs.oracle.com/en/java/javase/11/security/java-secure-socket-extension-jsse-reference-guide.html): TLS 1.3 handshake, cipher suites, certificate validation, debugging, and JSSE errors.
2. [Oracle Java 11 — SSLParameters](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/javax/net/ssl/SSLParameters.html): `setProtocols`, `setCipherSuites`, `setEndpointIdentificationAlgorithm("HTTPS")`.
3. [Oracle Java 11 — SSLSocket](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/javax/net/ssl/SSLSocket.html): handshake, enabled suites/protocols, session.
4. [Oracle Java 11 — SSLContext](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/javax/net/ssl/SSLContext.html): key managers, trust managers, and TLS contexts.
5. [Oracle Java 11 — Java Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/11/docs/specs/security/standard-names.html): XDH, X25519, X448, ChaCha20/ChaCha20-Poly1305, SSLContext TLS.
6. [Oracle Java 11 — Cipher](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/javax/crypto/Cipher.html): AEAD, AAD order, nonce uniqueness, init/doFinal.
7. [Oracle Java 11 — AEADBadTagException](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/javax/crypto/AEADBadTagException.html): authentication tag verification failure.
8. [Oracle Java 11 — ChaCha20ParameterSpec](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/javax/crypto/spec/ChaCha20ParameterSpec.html): 12-byte nonce, initial counter for bare ChaCha20.
9. [Oracle Java 11 — NamedParameterSpec](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/security/spec/NamedParameterSpec.html) and [XECPublicKeySpec](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/security/spec/XECPublicKeySpec.html): X25519/448 parameters and public-key spec.
10. [OpenJDK JEP 324 — Key Agreement with Curve25519 and Curve448](https://openjdk.org/jeps/324): XDH in JDK 11.
11. [OpenJDK JEP 329 — ChaCha20 and Poly1305 Cryptographic Algorithms](https://openjdk.org/jeps/329): ChaCha20 and ChaCha20-Poly1305 in JDK 11.
12. [RFC 7748 — Elliptic Curves for Security](https://www.rfc-editor.org/rfc/rfc7748): X25519/X448 and public point/security considerations.
13. [RFC 8439 — ChaCha20 and Poly1305 for IETF Protocols](https://www.rfc-editor.org/rfc/rfc8439): 256-bit key, 96-bit nonce, Poly1305 tag, and AEAD security.
14. [RFC 5869 — HKDF](https://www.rfc-editor.org/rfc/rfc5869): extract/expand and domain separation.
15. [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446): handshake, key schedule, AEAD records, and authentication.
16. [Oracle JDK 26 — JDK Providers](https://docs.oracle.com/en/java/javase/26/security/oracle-providers.html): algorithms supported by providers on modern JDKs.
17. [Oracle JDK 27 — JSSE Reference Guide](https://docs.oracle.com/en/java/javase/27/security/java-secure-socket-extension-jsse-reference-guide.html): current TLS, debugging/compatibility, and configuration safety.

**Conclusion:** Properly configured TLS must **verify both trust and hostname**, not merely "encrypt successfully". XDH must **authenticate public keys/peers** and use KDF/context binding; succeeding at key agreement does not prevent MITM. Bare ChaCha20 **does not detect modified ciphertext**; for data requiring integrity, use **ChaCha20-Poly1305** with unique nonces, proper AAD, and accept plaintext only **after tag verification**. Solid negative tests verify each specific failure layer—including input format, trust/identity, curve/group, tag, AAD, nonce, key, replay, and resource cleanup—while never using cryptographic experiments to weaken production settings.