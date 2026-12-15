# Applying SSLParameters to SSLSocket and SSLEngine in Java 17+

## 1. Objectives and Context

A Java application connecting over TLS needs to do more than create an `SSLContext`: it must select an appropriate TLS version/cipher, verify the **server's exact hostname identity**, send the right SNI, choose ALPN when needed, and decide whether to require a client certificate (mTLS). In JSSE, the class `javax.net.ssl.SSLParameters` groups these properties into an object that can be applied to:

- `SSLSocket`: TLS connection with `InputStream`/`OutputStream`, typically blocking I/O;
- `SSLEngine`: transport-independent TLS/DTLS engine processing ciphertext and plaintext via `ByteBuffer`;
- `SSLServerSocket`: TLS listener, applying policy before accepting connections.

`SSLParameters` remains a **current** API in Java SE 17 and Java SE 25, residing in module `java.base`. This lesson uses only still-applicable APIs: TLS 1.3 and TLS 1.2 where appropriate, HTTPS endpoint identification, SNI, ALPN, and JSSE `KeyManager`/`TrustManager`. It does not use SSLv3, TLS 1.0/1.1, weak algorithms, or internal APIs such as `sun.security.*`.

**Core distinction:** `SSLParameters` represents the **configuration** for the handshake; the actual negotiated TLS result must be retrieved **after the handshake completes** via `SSLSession.getProtocol()`, `getCipherSuite()`, and `SSLSocket/SSLEngine.getApplicationProtocol()`. A check that `setSSLParameters` + `getSSLParameters` succeeds **does not prove** that the certificate or server identity was verified.

~~~text
SSLContext (key managers, trust managers, JSSE provider)
          |                                |
   SSLSocketFactory                 createSSLEngine(...)
          |                                |
       SSLSocket                        SSLEngine
          |                                |
   getSSLParameters()              getSSLParameters()
   modify configuration            modify configuration
          |                                |
   setSSLParameters(p)             setSSLParameters(p)
          |                                |
   startHandshake()             beginHandshake() + wrap/unwrap
          |                                |
   TLS record transport            Caller transports TLS records
          |                                |
   SSLSession/ALPN                  SSLSession/ALPN
~~~

## 2. APIs and Responsibility Model

| Component | API | Meaning |
| --- | --- | --- |
| `SSLContext` | `getDefault()`, `getInstance("TLS")`, `init(...)` | Initializes TLS provider with credentials/trust |
| `SSLContext` | `getDefaultSSLParameters()` | Default configuration for the provider |
| `SSLContext` | `getSupportedSSLParameters()` | Options supported by provider; may not be enabled/allowed |
| `SSLParameters` | `setProtocols(String[])` | Allowed TLS versions |
| `SSLParameters` | `setCipherSuites(String[])` | Enabled cipher suites |
| `SSLParameters` | `setEndpointIdentificationAlgorithm("HTTPS")` | Enables TLS peer identity/hostname verification |
| `SSLParameters` | `setServerNames(List<SNIServerName>)` | SNI server names |
| `SSLParameters` | `setApplicationProtocols(String[])` | ALPN protocol names |
| `SSLParameters` | `setNeedClientAuth(boolean)` | Server mandatorily requires client certificate |
| `SSLParameters` | `setWantClientAuth(boolean)` | Server optionally requests client certificate |
| `SSLParameters` | `setUseCipherSuitesOrder(boolean)` | Hints server-side cipher preference |
| `SSLParameters` | `setAlgorithmConstraints(AlgorithmConstraints)` | Additional algorithm restrictions |
| `SSLSocket` | `getSSLParameters/setSSLParameters/startHandshake` | Applies config to blocking TLS socket |
| `SSLEngine` | `setUseClientMode/setSSLParameters/wrap/unwrap` | Applies config and drives TLS state |
| `SSLSession` | `getProtocol/getCipherSuite` | Negotiated results |
| `SSLSocket/SSLEngine` | `getApplicationProtocol` | Selected ALPN after handshake |

**Supported differs from default/enabled:** `getSupportedSSLParameters` may list more options than `getDefaultSSLParameters`. A supported protocol/cipher may be prohibited at runtime by `jdk.tls.disabledAlgorithms` or not enabled by default for security reasons. Do not enable all supported values to fix handshake errors.

**`SSLParameters` does not hold private keys/trust roots.** Local key/cert chains come from `KeyManagerFactory`; trust anchors and certificate path verification come from `TrustManagerFactory`; both are passed to `SSLContext.init(...)`. Setting `setEndpointIdentificationAlgorithm("HTTPS")` does not turn an untrusted certificate into a trusted one.

## 3. Correct Configuration Order

~~~text
1. Obtain SSLContext with appropriate KeyManager/TrustManager.
2. Create a NEW target SSLSocket or SSLEngine.
3. For SSLEngine, call setUseClientMode(true/false) BEFORE handshake.
4. Retrieve target.getSSLParameters or context.getDefaultSSLParameters.
5. Adjust protocols/ciphers, endpoint identification, SNI, ALPN,
   and need/want clientAuth if acting as server.
6. CALL target.setSSLParameters(p) to actually apply them.
7. ONLY THEN:
      SSLSocket -> connect/startHandshake/I/O.
      SSLEngine -> beginHandshake, wrap/unwrap, transport records.
8. Once handshake finishes, inspect SSLSession/ALPN/peer identity.
9. Close socket or run TLS close_notify through engine.
~~~

**Do not forget step 6.** `SSLParameters p = socket.getSSLParameters(); p.setProtocols(...);` does not ensure the socket uses the new settings unless `socket.setSSLParameters(p)` is called. Treat `getSSLParameters` as returning a copy to edit and then **apply back**. The same applies to the engine.

**Timing must precede the handshake:** `SSLSocket.startHandshake`, the first read/write, or `getSession` can trigger the handshake; `SSLEngine.beginHandshake`, `wrap`, and `unwrap` can also start TLS. Configure mode/parameters before these calls. Once TLS is negotiated, changing parameters does not mean the active session immediately switches cipher, hostname, or protocol.

Short example with an existing socket:

~~~java
SSLParameters p = socket.getSSLParameters();
p.setEndpointIdentificationAlgorithm("HTTPS");
p.setServerNames(List.of(new SNIHostName("service.example.test")));
p.setApplicationProtocols(new String[]{"h2", "http/1.1"});
socket.setSSLParameters(p);  // Required before handshake.
socket.startHandshake();
~~~

This is a **method-body** snippet: `socket` is a prepared `SSLSocket` using a valid trust context; requires imports `SSLParameters`, `SNIHostName`, `List`. Not a standalone runnable program.

## 4. Current TLS Versions and Cipher Suites

**TLS 1.3** should be preferred; **TLS 1.2** may still be used with an appropriate cipher/crypto policy when compatibility is required. Per RFC 9325, do not negotiate SSLv2/SSLv3/TLSv1.0/TLSv1.1. Do not "re-enable" TLS 1.0/1.1 just to connect to an outdated server; upgrade the server or isolate a compatibility bridge under security review.

Helper selecting the **intersection of default enabled protocols and current protocols**:

~~~java
static String[] modernDefaultProtocols(SSLContext context) {
    String[] enabled = context.getDefaultSSLParameters().getProtocols();
    String[] modern = Arrays.stream(enabled)
            .filter(p -> "TLSv1.3".equals(p) || "TLSv1.2".equals(p))
            .toArray(String[]::new);
    if (modern.length == 0) {
        throw new IllegalStateException("No acceptable TLS versions enabled");
    }
    return modern;
}
~~~

This is a valid Java 17+ method once `SSLContext` and `Arrays` are imported. **Fail closed** if no secure protocol is enabled. For TLS 1.3-only systems, update the allowlist per approved policy and test peer support.

### How to Select Cipher Suites?

Prefer letting **JDK default enabled cipher suites** handle selection unless a custom allowlist is required. If organizational policy mandates a cipher allowlist, intersect it with currently enabled suites and account for certificate/key exchange types:

~~~java
SSLParameters p = context.getDefaultSSLParameters();
Set<String> allowed = Set.of(
        "TLS_AES_128_GCM_SHA256",
        "TLS_AES_256_GCM_SHA384",
        "TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256");
String[] selected = Arrays.stream(p.getCipherSuites())
        .filter(allowed::contains)
        .toArray(String[]::new);
if (selected.length == 0) {
    throw new IllegalStateException("No approved enabled cipher suite");
}
p.setCipherSuites(selected);
~~~

This snippet is **not standalone**: it requires context/imports. The list illustrates AES-GCM in a suitable environment, not a complete policy for every ECDSA-only profile/FIPS/provider. TLS 1.3 cipher names do not themselves describe the full key-exchange/signature algorithm; certificate policy and `jdk.tls.disabledAlgorithms` still apply.

The JDK also has `jdk.certpath.disabledAlgorithms` and may have `jdk.tls.legacyAlgorithms` depending on security configuration. `SSLParameters.setAlgorithmConstraints` is an **additional restriction layer**, not a valid mechanism to bypass JVM disabled algorithms. When configuring an unsupported suite, `setSSLParameters` or the handshake may fail: fix policy/compatibility rather than weakening security.

## 5. Hostname Verification and SNI — Must Be Consistent

Raw `SSLSocket` or `SSLEngine` **must not be assumed to verify HTTP hostnames by default**. If a client intends to reach `api.example.test`, the certificate must be checked against **that logical hostname**, in addition to the certificate chain/trust anchors. Enable:

~~~java
p.setEndpointIdentificationAlgorithm("HTTPS");
p.setServerNames(List.of(new SNIHostName("api.example.test")));
~~~

**Endpoint identification** instructs JSSE to apply HTTPS server-identity matching rules during the handshake. **SNI** places the desired server name in `ClientHello` so a virtual-hosted server selects the right certificate. SNI **is not** proof of identity; PKIX/trust manager/hostname checks are still required. Do not take SNI from an untrusted user header.

**Important security detail in SunJSSE:** SNI **can be used ahead of `peerHost` during endpoint verification**. The Oracle JSSE Guide and `X509ExtendedTrustManager` implementation note that the SNI server name influences hostname identity checks. When code sets SNI differently from the logical hostname, the handshake may verify a different name than the application intended. Keep **expected origin host <-> peer host <-> SNI name** consistent.

In the end-to-end example, when testing a wrong name, we change **both `peerHost` and SNI** to `untrusted.invalid`. Leaving SNI as `localhost` while changing only `peerHost` can prevent the test from proving what it needs to prove.

For IP literals, IDNs, wildcards, or aliases differing from canonical URIs, design the relationship between certificate SAN, SNI, and expected hostname explicitly. Do not "fix" name mismatches with a trust-all manager or by disabling the `HTTPS` algorithm.

## 6. ALPN: Apply Config and Verify the Outcome

Application-Layer Protocol Negotiation:

~~~java
p.setApplicationProtocols(new String[]{"h2", "http/1.1"});
// After TLS handshake:
String selected = socket.getApplicationProtocol();
~~~

`getApplicationProtocol()` returns the negotiated result, **not the first element of the configured array**. Before the handshake, the value may be unset; if the TLS handshake finishes without selecting an application protocol, the code must handle it according to provider/application protocol semantics. A server may use an ALPN selection callback and its own preference order.

**ALPN does not automatically turn a TLS socket into an HTTP/2 implementation.** If `h2` is negotiated, the application must use the proper HTTP/2 parser/protocol; if `http/1.1` is negotiated, handle HTTP/1.1. Do not send bytes of the wrong protocol and blame `SSLParameters`.

ALPN is available on both `SSLSocket` and `SSLEngine` via `getApplicationProtocol()`. In the runnable program in Section 10, both sides advertise only `http/1.1`, allowing exact assertion of the result.

## 7. SSLParameters for SSLEngine: Mode and Transport

`SSLEngine` does not create a TCP socket or send TLS records on its own. Client configuration:

~~~java
SSLEngine engine = context.createSSLEngine("api.example.test", 443);
engine.setUseClientMode(true);

SSLParameters p = engine.getSSLParameters();
p.setProtocols(modernDefaultProtocols(context));
p.setEndpointIdentificationAlgorithm("HTTPS");
p.setServerNames(List.of(new SNIHostName("api.example.test")));
p.setApplicationProtocols(new String[]{"h2", "http/1.1"});
engine.setSSLParameters(p);

// When buffers and transport are ready:
engine.beginHandshake();
~~~

This is a **method-body** snippet requiring context/helper/imports. `createSSLEngine(peerHost, port)` passes peer metadata that is **advisory**, yet useful for hostname verification and session management. In client mode, do not create an engine without a peer host and expect JSSE to guess the expected hostname.

After `beginHandshake`, the application **must drive the state machine loop**:

~~~text
NEED_WRAP         -> engine.wrap(plaintext, networkOut) -> send TLS records
NEED_UNWRAP       -> receive bytes -> engine.unwrap(networkIn, plaintextOut)
NEED_UNWRAP_AGAIN -> continue unwrapping as required by provider
NEED_TASK         -> run getDelegatedTask() until exhausted
FINISHED          -> operation result reports handshake completion
NOT_HANDSHAKING   -> TLS not currently handshaking; process app data
~~~

`SSLEngineResult.Status` differs from `HandshakeStatus`:

| Status | Meaning | How to react |
| --- | --- | --- |
| `OK` | Operation progressed normally | Check `HandshakeStatus`/`bytesConsumed`/`Produced` |
| `BUFFER_UNDERFLOW` | Input lacks a complete TLS record | Read more bytes, preserve partial bytes |
| `BUFFER_OVERFLOW` | Output buffer too small | Resize or size buffer per `SSLSession` |
| `CLOSED` | TLS engine is closed/closing | Complete closure/cleanup |

When `NEED_TASK`:

~~~java
Runnable task;
while ((task = engine.getDelegatedTask()) != null) {
    task.run();
}
~~~

Illustrative snippet inside a handshake driver with variable `engine`, not a standalone driver. Delegated tasks may execute certificate verification or CPU-intensive computations; event loops require an appropriate executor. Skipping tasks prevents state progression.

Obtain initial buffer sizes from the API:

~~~java
int packetSize = engine.getSession().getPacketBufferSize();
int applicationSize = engine.getSession().getApplicationBufferSize();
ByteBuffer networkBuffer = ByteBuffer.allocate(packetSize);
ByteBuffer applicationBuffer = ByteBuffer.allocate(applicationSize);
~~~

Snippet requires `import java.nio.ByteBuffer` and a valid engine variable. Do not hardcode a fixed buffer size and assume it suffices for every provider/handshake. Track `bytesConsumed()`/`bytesProduced()`, `ByteBuffer.flip/compact`, and handle partial reads/writes and deadlines. `wrap` may produce handshake data without consuming application data.

**Closing the engine:** `closeOutbound()` does not itself send `close_notify` to the peer; you must keep calling `wrap`, transport TLS records out, and handle responses per policy. When receiving closure via `unwrap`, monitor `isInboundDone()`; a TCP EOF without TLS `close_notify` poses a truncation risk. A closed engine must not be reused.

## 8. Server Side: Need/Want Client Certificate

A TLS server can apply:

~~~java
SSLEngine serverEngine = context.createSSLEngine();
serverEngine.setUseClientMode(false);
SSLParameters p = serverEngine.getSSLParameters();
p.setProtocols(modernDefaultProtocols(context));
p.setNeedClientAuth(true);
p.setUseCipherSuitesOrder(true);
p.setApplicationProtocols(new String[]{"http/1.1"});
serverEngine.setSSLParameters(p);
~~~

Method-body illustrative snippet; it has **not** created server credentials or performed a handshake. `setNeedClientAuth(true)` forces the client to send a certificate trusted by the server; if the client lacks one, the handshake fails per TLS/profile. `setWantClientAuth(true)` only requests one optionally and may allow a client without a certificate.

**`needClientAuth` and `wantClientAuth` are mutually exclusive.** Calling `setNeedClientAuth(true)` clears `wantClientAuth`; calling `setWantClientAuth(true)` clears `needClientAuth`. These flags are meaningful only for server-side TLS client certificate authentication, **not client hostname verification**.

`SSLServerSocket` likewise has `getSSLParameters/setSSLParameters`; apply server policy **before `accept`**. The server needs a private key/cert via `KeyManagerFactory`; if mTLS is enabled, the server needs a `TrustManagerFactory` trusting the right client CA. A valid TLS certificate alone does not grant an `admin` role: the application must map identity/tenant and enforce authorization.

`setUseCipherSuitesOrder(true)` expresses server preference and may behave differently across providers/protocols; it does not guarantee the server picks the first element in every TLS handshake.

## 9. Java 17+ Program #1: Configuration Application Only, No Network Opened

The file **`TlsParametersDemo.java`** runs standalone with the standard JDK, requiring no internet, certificates, or server. It creates an **unconnected** `SSLSocket`, a client `SSLEngine` (with `peerHost` declared), and a server-mode engine, then inspects `getSSLParameters` after applying them.

~~~java
import java.util.Arrays;
import java.util.List;
import javax.net.ssl.SNIHostName;
import javax.net.ssl.SSLEngine;
import javax.net.ssl.SSLEngineResult;
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLParameters;
import javax.net.ssl.SSLSocket;

public final class TlsParametersDemo {
    private static final String PEER = "api.example.test";
    private static final String[] APPLICATION_PROTOCOLS = {"h2", "http/1.1"};

    static String[] modernDefaultProtocols(SSLContext context) {
        String[] enabled = context.getDefaultSSLParameters().getProtocols();
        String[] modern = Arrays.stream(enabled)
                .filter(p -> "TLSv1.3".equals(p) || "TLSv1.2".equals(p))
                .toArray(String[]::new);
        if (modern.length == 0) {
            throw new IllegalStateException("No acceptable TLS versions enabled");
        }
        return modern;
    }

    static SSLParameters clientPolicy(SSLContext context, String host) {
        SSLParameters params = context.getDefaultSSLParameters();
        params.setProtocols(modernDefaultProtocols(context));
        params.setEndpointIdentificationAlgorithm("HTTPS");
        params.setServerNames(List.of(new SNIHostName(host)));
        params.setApplicationProtocols(APPLICATION_PROTOCOLS);
        return params;
    }

    static SSLParameters serverPolicy(SSLContext context) {
        SSLParameters params = context.getDefaultSSLParameters();
        params.setProtocols(modernDefaultProtocols(context));
        params.setNeedClientAuth(true);
        params.setUseCipherSuitesOrder(true);
        params.setApplicationProtocols(APPLICATION_PROTOCOLS);
        return params;
    }

    static boolean hasExpectedSni(SSLParameters params) {
        return params.getServerNames() != null
                && params.getServerNames().size() == 1
                && params.getServerNames().get(0) instanceof SNIHostName name
                && PEER.equals(name.getAsciiName());
    }

    public static void main(String[] args) throws Exception {
        SSLContext context = SSLContext.getDefault();
        SSLParameters clientPolicy = clientPolicy(context, PEER);

        try (SSLSocket socket =
                (SSLSocket) context.getSocketFactory().createSocket()) {
            socket.setUseClientMode(true);
            socket.setSSLParameters(clientPolicy); // Before connect/handshake.
            SSLParameters effective = socket.getSSLParameters();
            System.out.println("socket modern protocols: "
                    + Arrays.equals(effective.getProtocols(),
                                    modernDefaultProtocols(context)));
            System.out.println("socket HTTPS name check: "
                    + "HTTPS".equals(effective.getEndpointIdentificationAlgorithm()));
            System.out.println("socket explicit SNI: " + hasExpectedSni(effective));
            System.out.println("socket ALPN configured: "
                    + Arrays.equals(effective.getApplicationProtocols(),
                                    APPLICATION_PROTOCOLS));
            System.out.println("socket default ciphers retained: "
                    + Arrays.equals(effective.getCipherSuites(),
                                    context.getDefaultSSLParameters().getCipherSuites()));
            System.out.println("socket connected: " + socket.isConnected());
        }

        SSLEngine clientEngine = context.createSSLEngine(PEER, 443);
        clientEngine.setUseClientMode(true); // Must be set before handshake.
        clientEngine.setSSLParameters(clientPolicy(context, PEER));
        SSLParameters engineEffective = clientEngine.getSSLParameters();
        System.out.println("engine client mode: " + clientEngine.getUseClientMode());
        System.out.println("engine peer host: " + PEER.equals(clientEngine.getPeerHost()));
        System.out.println("engine HTTPS name check: "
                + "HTTPS".equals(engineEffective.getEndpointIdentificationAlgorithm()));
        System.out.println("engine explicit SNI: " + hasExpectedSni(engineEffective));
        System.out.println("engine ALPN configured: "
                + Arrays.equals(engineEffective.getApplicationProtocols(),
                                APPLICATION_PROTOCOLS));
        System.out.println("engine handshake not started: "
                + (clientEngine.getHandshakeStatus()
                        == SSLEngineResult.HandshakeStatus.NOT_HANDSHAKING));

        SSLEngine serverEngine = context.createSSLEngine();
        serverEngine.setUseClientMode(false);
        serverEngine.setSSLParameters(serverPolicy(context));
        SSLParameters serverEffective = serverEngine.getSSLParameters();
        System.out.println("server engine mode: " + !serverEngine.getUseClientMode());
        System.out.println("server engine mTLS required: "
                + serverEffective.getNeedClientAuth());
        System.out.println("server engine want disabled: "
                + !serverEffective.getWantClientAuth());
        System.out.println("server cipher order configured: "
                + serverEffective.getUseCipherSuitesOrder());

        SSLParameters precedence = new SSLParameters();
        precedence.setWantClientAuth(true);
        precedence.setNeedClientAuth(true);
        System.out.println("need clears want: "
                + (precedence.getNeedClientAuth()
                    && !precedence.getWantClientAuth()));
    }
}
~~~

Commands:

~~~bash
javac --release 17 TlsParametersDemo.java
java TlsParametersDemo
~~~

**Exact stdout** verified with OpenJDK **24.0.2** and `--release 17`:

~~~text
socket modern protocols: true
socket HTTPS name check: true
socket explicit SNI: true
socket ALPN configured: true
socket default ciphers retained: true
socket connected: false
engine client mode: true
engine peer host: true
engine HTTPS name check: true
engine explicit SNI: true
engine ALPN configured: true
engine handshake not started: true
server engine mode: true
server engine mTLS required: true
server engine want disabled: true
server cipher order configured: true
need clears want: true
~~~

**Meaning:** all `true` lines here are **configuration checks**, not proof that a TCP connection has been secured. `socket connected: false` and `engine handshake not started: true` show that no TLS negotiation with an external peer took place at all. `server engine mTLS required: true` is just a flag, not proof that the server has a private key/cert or that the client has a certificate.

## 10. Program #2: Real TLS Handshake with Test Certificate on localhost

To observe `SSLParameters` taking effect in a handshake, use `SSLServerSocket` and `SSLSocket` on **127.0.0.1**. The program requires only the JDK, no internet or external libraries. Both sides use a **self-signed test certificate** generated by `keytool` and an explicit `TrustManager`. It tests:
1. TLS 1.2/1.3 is negotiated;
2. test certificate `localhost` is trusted and hostname checking is enabled;
3. ALPN `http/1.1` is negotiated;
4. both peers exchange one byte inside the TLS tunnel;
5. a hostname/SNI differing from the certificate (`untrusted.invalid`) is rejected at handshake.

**Never use the demo keystore and password in production.** Commands use a hardcoded dummy password visible in the shell/process list so the lesson is reproducible; production uses a secrets manager, vetted CAs/trust anchors, and rotation/revocation checks.

### A. Create PKCS12 Using keytool

~~~bash
keytool -genkeypair -alias localhost -keyalg RSA -keysize 3072 \
  -sigalg SHA256withRSA -validity 2 -dname "CN=localhost" \
  -ext "SAN=dns:localhost,ip:127.0.0.1" \
  -keystore test.p12 -storetype PKCS12 \
  -storepass testpass123 -keypass testpass123 -noprompt
~~~

On Windows PowerShell, run on a single line (without Bash `\` continuation):

~~~powershell
keytool -genkeypair -alias localhost -keyalg RSA -keysize 3072 -sigalg SHA256withRSA -validity 2 -dname "CN=localhost" -ext "SAN=dns:localhost,ip:127.0.0.1" -keystore test.p12 -storetype PKCS12 -storepass testpass123 -keypass testpass123 -noprompt
~~~

This is a **temporary** private key/cert with a two-day validity. Delete the test file when done; if the cert expires, generate a new one. Do not commit `test.p12` to Git, and do not use it as a Root CA for real services.

### B. File TlsLoopbackHandshakeDemo.java

~~~java
import java.io.*;
import java.net.*;
import java.nio.file.*;
import java.security.*;
import java.util.*;
import java.util.concurrent.*;
import javax.net.ssl.*;

public final class TlsLoopbackHandshakeDemo {
    static String[] modern(SSLContext c) {
        String[] values=Arrays.stream(c.getDefaultSSLParameters().getProtocols())
                .filter(p->p.equals("TLSv1.3")||p.equals("TLSv1.2"))
                .toArray(String[]::new);
        if(values.length==0)throw new IllegalStateException("No modern TLS");
        return values;
    }
    static SSLContext context(KeyStore keys,char[] password,boolean server)
            throws Exception {
        TrustManagerFactory trusts=TrustManagerFactory.getInstance(
                TrustManagerFactory.getDefaultAlgorithm());
        trusts.init(keys);
        SSLContext c=SSLContext.getInstance("TLS");
        if(server){
            KeyManagerFactory km=KeyManagerFactory.getInstance(
                    KeyManagerFactory.getDefaultAlgorithm());
            km.init(keys,password);
            c.init(km.getKeyManagers(),trusts.getTrustManagers(),
                    new SecureRandom());
        }else{
            c.init(null,trusts.getTrustManagers(),new SecureRandom());
        }
        return c;
    }
    static SSLServerSocket listener(SSLContext c)throws IOException{
        SSLServerSocket socket=(SSLServerSocket)c.getServerSocketFactory()
                .createServerSocket(0,4,InetAddress.getByName("127.0.0.1"));
        socket.setSoTimeout(5000);
        SSLParameters p=socket.getSSLParameters();
        p.setProtocols(modern(c));
        p.setApplicationProtocols(new String[]{"http/1.1"});
        socket.setSSLParameters(p);
        return socket;
    }
    static SSLSocket connect(SSLContext c,int port,String host)throws IOException{
        Socket tcp=new Socket();
        tcp.connect(new InetSocketAddress("127.0.0.1",port),5000);
        SSLSocket ssl=(SSLSocket)c.getSocketFactory()
                .createSocket(tcp,host,port,true);
        ssl.setSoTimeout(5000);
        SSLParameters p=ssl.getSSLParameters();
        p.setProtocols(modern(c));
        p.setEndpointIdentificationAlgorithm("HTTPS");
        p.setServerNames(List.of(new SNIHostName(host)));
        p.setApplicationProtocols(new String[]{"http/1.1"});
        ssl.setSSLParameters(p);
        return ssl;
    }
    public static void main(String[] args)throws Exception{
        if(args.length!=2)throw new IllegalArgumentException(
                "Usage: java TlsLoopbackHandshakeDemo test.p12 password");
        char[] pwd=args[1].toCharArray();
        KeyStore ks=KeyStore.getInstance("PKCS12");
        try(InputStream in=Files.newInputStream(Path.of(args[0]))){
            ks.load(in,pwd);
        }
        SSLContext server=context(ks,pwd,true);
        SSLContext client=context(ks,pwd,false);
        Arrays.fill(pwd,'\0');
        ExecutorService executor=Executors.newSingleThreadExecutor();
        try{
            try(SSLServerSocket bound=listener(server)){
                Future<Boolean> worker=executor.submit(()->{
                    try(SSLSocket peer=(SSLSocket)bound.accept()){
                        peer.setSoTimeout(5000);
                        peer.startHandshake();
                        int b=peer.getInputStream().read();
                        peer.getOutputStream().write(b+1);
                        peer.getOutputStream().flush();
                        return b==42&&"http/1.1".equals(peer.getApplicationProtocol());
                    }
                });
                try(SSLSocket clientSocket=connect(client,bound.getLocalPort(),"localhost")){
                    clientSocket.startHandshake();
                    clientSocket.getOutputStream().write(42);
                    clientSocket.getOutputStream().flush();
                    int read=clientSocket.getInputStream().read();
                    String version=clientSocket.getSession().getProtocol();
                    System.out.println("modern TLS negotiated: "+
                            (version.equals("TLSv1.3")||version.equals("TLSv1.2")));
                    System.out.println("peer certificate accepted: "+
                            clientSocket.getSession().getPeerPrincipal().getName()
                                    .contains("CN=localhost"));
                    System.out.println("ALPN negotiated: "+
                            "http/1.1".equals(clientSocket.getApplicationProtocol()));
                    System.out.println("encrypted roundtrip: "+(read==43));
                }
                System.out.println("server exchange succeeded: "+
                        worker.get(10,TimeUnit.SECONDS));
            }
            try(SSLServerSocket bound=listener(server)){
                Future<Boolean> worker=executor.submit(()->{
                    try(SSLSocket peer=(SSLSocket)bound.accept()){
                        peer.setSoTimeout(5000);
                        peer.startHandshake();
                        return false;
                    }catch(IOException handshakeOrTransportClosed){
                        return true;
                    }
                });
                boolean rejected=false;
                try(SSLSocket wrong=connect(client,bound.getLocalPort(),
                                            "untrusted.invalid")){
                    wrong.startHandshake();
                }catch(SSLHandshakeException expected){
                    rejected=true;
                }
                System.out.println("wrong hostname rejected: "+rejected);
                System.out.println("server handled failed handshake: "+
                        worker.get(10,TimeUnit.SECONDS));
            }
        }finally{
            executor.shutdownNow();
        }
    }
}
~~~

### C. Compile and Run

~~~bash
javac --release 17 TlsLoopbackHandshakeDemo.java
java TlsLoopbackHandshakeDemo test.p12 testpass123
~~~

**Exact stdout** verified with JDK 24.0.2 and the `localhost` certificate created with `keytool`:

~~~text
modern TLS negotiated: true
peer certificate accepted: true
ALPN negotiated: true
encrypted roundtrip: true
server exchange succeeded: true
wrong hostname rejected: true
server handled failed handshake: true
~~~

**Notes on interpretation:**
- `modern TLS negotiated` uses `SSLSession.getProtocol()` **after** the handshake, not the enabled array.
- `peer certificate accepted` combines a successful handshake with checking the fixture's subject name; actual SAN/hostname checking is performed by JSSE's HTTPS endpoint identification + `TrustManager`. **String-matching CN alone does not replace certificate verification.**
- `ALPN negotiated` is the negotiated value, while byte `42->43` does not mean a real HTTP/1.1 request is running; the code only performs a TLS-protected raw-byte exchange.
- `wrong hostname rejected` proves the HTTPS ID check configuration works when both expected `peerHost` and SNI are a name absent from the SAN.
- `server handled failed handshake` groups `IOException` failures (TLS alert or transport closed/reset); specifically, Windows/Linux may throw different exceptions, so do not assume every failure produces the exact same TLS alert.
- This evidence applies to **`SSLSocket`**; `SSLEngine` in Program #1 only checked config and had no engine-to-engine driver. Do not infer that an engine handshake was tested.

### Test Bug: SNI Diverging from peerHost

If you simulate a wrong `peerHost` while still forcing `SNIHostName("localhost")`, SunJSSE may use the SNI name to verify the certificate and make the test pass for the wrong reason. Every security test must specify the **logical target** clearly. In production, take the expected hostname from a trusted origin and keep URL, peer metadata, and SNI consistent.

## 11. SNI, ALPN, mTLS, and Authentication Can Be Wrong Even When TLS Works

**SNI does not provide identity:** the client sends SNI so the server picks the virtual-host certificate. That cert must still have a valid chain and SAN. Do not assume that because the server sees SNI, the user is logged in or the client has proven anything.

**ALPN is not authorization:** `h2` and `http/1.1` are just protocol names. The application must implement the negotiated HTTP protocol properly and enforce authentication and authorization separately.

**mTLS provides client certificate authentication only at the TLS layer.** To decide which user/service may call which API, map certificate subject/issuer/fingerprint/trust domain to role/tenant/scope policies. A valid client-cert TLS session alone does not authorize deleting data.

**Session reuse/rotation:** TLS session resumption and pooled connections can have lifecycles separate from rotating stores/certificates. Changing `SSLParameters` or keystore files does not force open TLS sessions to re-verify. When rotating credentials, replace `SSLContext`/connections according to lifecycle and check application policy at request time.

**TLS 1.3 0-RTT:** early data carries replay risks; do not assume data sent before handshake completion is safe. The examples do not enable 0-RTT; state-changing operations require replay protection at the application layer.

## 12. How Do SSLSocket and SSLEngine Differ?

| Aspect | SSLSocket | SSLEngine |
| --- | --- | --- |
| Creation | `SSLContext.getSocketFactory().createSocket` | `SSLContext.createSSLEngine` |
| Client/server mode | `setUseClientMode` | `setUseClientMode` |
| Apply SSLParameters | `setSSLParameters` | `setSSLParameters` |
| Start handshake | `startHandshake`/implicit I/O | `beginHandshake` or `wrap`/`unwrap` |
| Transport | Has Socket/TCP streams | Caller manages channel/network |
| ByteBuffers | Handled internally by provider | Caller manages packet/app buffers |
| Delegated tasks | Handled by provider/socket | Caller must run tasks |
| Negotiated TLS | `getSession` | `getSession` |
| ALPN result | `getApplicationProtocol` | `getApplicationProtocol` |
| Closure | `close` socket | `closeOutbound`/`closeInbound`/`close_notify` |
| I/O model | Usually blocking | Suited for NIO/nonblocking event loops |
| Certificates/identity | `SSLContext` + `SSLParameters` | Same mechanism |
| Security level | Determined by policy/trust | Determined by policy/trust |

`SSLEngine` is not "more secure" than `SSLSocket` merely because it is nonblocking; security for both depends on certificate/trust, hostname, protocol/cipher, SNI, ALPN, and authorization.

## 13. Troubleshooting TLS Errors

| Symptom | Possible Cause | Right Response |
| --- | --- | --- |
| Modified `getSSLParameters` with no effect | Forgot to call `setSSLParameters` | Apply back before handshake |
| Protocol/cipher unsupported | List outside provider support | Use defaults+allowlist and fail closed |
| TLS `protocol_version` alert | Both sides share no version | Check TLS 1.3/1.2; do not enable legacy |
| No cipher suites in common | Incompatible cipher/key/cert | Check enabled suites, certificate algorithms |
| `PKIX path building failed` | Missing trust anchor or invalid certificate chain | Fix truststore/PKI; no trust-all |
| No subject alternative DNS name matching | Hostname/SNI does not match SAN | Fix origin/SAN; keep HTTPS identification |
| Wrong hostname yet handshake succeeded | Endpoint algo not enabled or SNI mismatch | Check `p.getEndpointIdentificationAlgorithm`/SNI/`peerHost` |
| No application protocol | No ALPN overlap | Fix app-layer protocol policy |
| `getApplicationProtocol` null/empty | Handshake not done or nothing negotiated | Read only after handshake and handle fallback clearly |
| Server `needClientAuth` but client has no cert | mTLS requires mandatory cert | Provision proper client cert/`KeyManager` |
| `SSLEngine` stuck at `NEED_TASK` | Delegated tasks not run | Run `getDelegatedTask` |
| `SSLEngine` `BUFFER_UNDERFLOW` | Incomplete TLS packet received | Read more bytes, keep input buffer |
| `SSLEngine` `BUFFER_OVERFLOW` | Output buffer too small | Resize and retry |
| TCP reset during wrong-host handshake | Client closed when validation failed | Report expected failure, do not infer cipher issue |
| Changing `SSLParameters` after handshake does not change session | Parameters do not auto-renegotiate | Create new connection |
| Server missing private key | Only `TrustManager` configured without `KeyManager` | Configure server keystore |
| Valid certificate yet app user lacks permission | TLS authentication differs from authorization | Check tenant/role/permissions |
| Debug logs leak TLS internals | `javax.net.debug` enabled in production | Limit debugging and redact data |

## 14. Security/Test Checklist

| Test | Expected Behavior |
| --- | --- |
| `SSLContext` has modern default protocols | Intersection with `TLSv1.3`/`TLSv1.2` is non-empty |
| `SSLSocket` `setSSLParameters` | Readback of protocols/HTTPS/SNI/ALPN is accurate |
| Unconnected `SSLSocket` | Do not treat configuration as handshake |
| `SSLEngine` client mode | `getUseClientMode() == true` |
| `SSLEngine` `peerHost` | Equals logical hostname to verify |
| `SSLEngine` `setSSLParameters` | Readback HTTPS/SNI/ALPN |
| `SSLEngine` before `beginHandshake` | `NOT_HANDSHAKING` |
| Server engine mTLS required | `need=true`, `want=false` |
| `SSLServerSocket` config before accept | TLS versions/ALPN apply to accepted socket |
| Valid trust chain and `localhost` SAN | Handshake succeeds |
| Wrong peer hostname/SNI | TLS handshake fails |
| Untrusted certificate | Fails closed; no trust-all installed |
| Both sides ALPN `http/1.1` | Negotiated result matches |
| TLSv1.0/TLSv1.1 server | No fallback to legacy |
| TLSv1.2 or 1.3 with compatible cipher | Handshakes if trust also valid |
| Server requires client cert, client lacks one | TLS handshake fails |
| Server wants client cert, client lacks one | May pass TLS, then app policy evaluates further |
| Engine `NEED_TASK` | Tasks run before progressing |
| Engine `BUFFER_UNDERFLOW` | Retry when more data arrives, no partial record lost |
| Engine `BUFFER_OVERFLOW` | Resize and retry |
| Engine `close_notify` | Orderly TLS shutdown per policy |
| Session protocol/cipher | Read negotiated values, do not guess from config |
| Cert/key rotation | New connections use new context |
| TLS logs | Do not leak private keys, secrets, plaintext |

**Three distinct testing layers:** (1) config readback on socket/engine; (2) real TLS handshake with trust/certificate/ALPN; (3) business authorization and credential lifecycle. Testing only one layer is insufficient to prove the whole system is secure.

## 15. Common Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| "`SSLParameters` is a TLS handshake." | It is only a config object |
| "Modifying params from `getSSLParameters` applies automatically." | Must call `setSSLParameters` back |
| "Supported protocols are secure defaults." | Supported may be disabled or against policy |
| "Enabling all supported ciphers fixes all errors." | May expose algorithms that should not be used |
| "Hostname verification is enabled by default on raw `SSLSocket`." | Must configure HTTPS endpoint algorithm and proper trust |
| "SNI is only routing and does not affect name checks." | SunJSSE may use SNI during endpoint validation |
| "Arbitrarily setting `peerHost` and SNI differently is fine." | May check the wrong logical identity |
| "ALPN `h2` means HTTP/2 is active." | Only negotiates the protocol name |
| "`setNeedClientAuth` on client verifies the server." | `NeedClientAuth` is for server-side mTLS |
| "`setWantClientAuth` and `setNeedClientAuth` both true." | One setter clears the other flag |
| "`SSLEngine` creates its own network socket." | Caller transports TLS records |
| "`SSLEngine` needs no delegated tasks." | `NEED_TASK` must be processed |
| "`NEED_UNWRAP_AGAIN` is an error." | It is a handshake status to be driven |
| "`BUFFER_UNDERFLOW` means invalid TLS." | Usually insufficient input bytes |
| "`BUFFER_OVERFLOW` means broken cipher." | Usually output `ByteBuffer` is too small |
| "Closing TCP equals TLS `close_notify`." | Closing TLS engine has its own state/records |
| "A `TrustManager` skipping all cert checks tests realistically." | Loses validity of TLS peer authentication |
| "Self-signed demo keystore works in production." | Ephemeral test trust only |
| "The first cipher in the array is guaranteed to be negotiated." | Read `SSLSession` after handshake |
| "A TLS client cert alone suffices for authorization." | Still requires identity/role/tenant checks |
| "Changing `SSLParameters` rotates existing TLS sessions." | Must manage context and connection lifecycle |

## 16. Self-Check Questions

1. Which package does `SSLParameters` belong to? — `javax.net.ssl`.
2. What attaches `SSLParameters` to an `SSLSocket`? — `setSSLParameters`.
3. What attaches them to an `SSLEngine`? — `setSSLParameters`.
4. Do you need to call `setSSLParameters` after modifying `getSSLParameters`? — Yes.
5. When should parameters be configured? — Before the handshake or first read/write.
6. Modern TLS versions? — `TLSv1.3` and `TLSv1.2` per policy.
7. Does `supported` equal `enabled`? — No.
8. Should TLS 1.0/1.1 be enabled? — No.
9. What enables HTTPS hostname verification? — `setEndpointIdentificationAlgorithm("HTTPS")`.
10. Does it replace `TrustManager`? — No.
11. What is SNI used for? — Sending the desired server name in `ClientHello`.
12. Why must `peerHost`/SNI match? — JSSE may use SNI for identity verification.
13. Where is ALPN configured? — `setApplicationProtocols`.
14. Where is the actual ALPN read? — `getApplicationProtocol` after handshake.
15. How to read the TLS version after handshake? — `SSLSession.getProtocol`.
16. How to read the actual cipher suite? — `SSLSession.getCipherSuite`.
17. How do `setNeedClientAuth` and `setWantClientAuth` differ? — Mandatory vs optional client cert.
18. Can both `need` and `want` flags be true simultaneously? — No, per setter behavior.
19. When is `SSLEngine` client mode set? — Before `beginHandshake`/`wrap`/`unwrap`.
20. Should a client engine be created with `peerHost`? — Yes, when proper peer identity is needed.
21. Does `SSLEngine` perform TCP I/O itself? — No.
22. What does `NEED_WRAP` require? — Call `wrap` and send TLS bytes.
23. What does `NEED_UNWRAP` require? — Receive bytes and call `unwrap`.
24. What does `NEED_TASK` require? — Run delegated tasks.
25. How is `BUFFER_UNDERFLOW` usually handled? — Read more data.
26. How is `BUFFER_OVERFLOW` usually handled? — Enlarge the output buffer.
27. How is a TLS engine closed cleanly? — `closeOutbound` and send `close_notify` per contract.
28. Does passing mTLS automatically grant admin access? — No.
29. Does testing configuration prove the handshake? — No.
30. What does the loopback test prove? — TLS handshake, trust+hostname, ALPN, and data exchange.
31. Does a CN check replace SAN verification? — No.
32. Why must a wrong-host test also change SNI? — To test the expected hostname accurately under JSSE.
33. Does replacing a certificate file automatically update a running `SSLContext`? — No.
34. Does TLSv1.3 have TLSv1.2-style renegotiation? — No.
35. Does 0-RTT carry replay risk? — Yes, if used by the protocol/provider.
36. What else should a real system verify? — Truststore, authz, timeouts, credential rotation, and negative TLS tests.

## 17. Still-Applicable Official Documentation

- [Java SE 25 — SSLParameters](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/SSLParameters.html): protocols, ciphers, endpoint identification, SNI, ALPN, mTLS.
- [Java SE 25 — SSLSocket](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/SSLSocket.html): `setSSLParameters`/`startHandshake`/`getSession`.
- [Java SE 25 — SSLEngine](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/SSLEngine.html): transport-independent TLS, `wrap`/`unwrap`, tasks, close.
- [Java SE 25 — SSLEngineResult](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/SSLEngineResult.html): `Status`/`HandshakeStatus`/`bytesConsumed`.
- [Java SE 25 — SSLContext](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/SSLContext.html): defaults, supported params, `createSSLEngine`.
- [Java SE 25 — SSLServerSocket](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/SSLServerSocket.html): server-side TLS listener.
- [Java SE 25 — SNIHostName](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/SNIHostName.html): SNI host names.
- [Java SE 25 — SSLSession](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/SSLSession.html): negotiated protocol/cipher and buffer sizing.
- [Java SE 25 — KeyManagerFactory](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/KeyManagerFactory.html): private-key credentials.
- [Java SE 25 — TrustManagerFactory](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/TrustManagerFactory.html): certificate trust anchors.
- [Oracle Java SE 25 — JSSE Reference Guide](https://docs.oracle.com/en/java/javase/25/security/java-secure-socket-extension-jsse-reference-guide.html): application of `SSLParameters`, TLS/DTLS, SNI/hostname verification, ALPN, disabled algorithms.
- [RFC 9325 — TLS/DTLS Security Recommendations](https://www.rfc-editor.org/rfc/rfc9325): TLS 1.3 priority, TLS 1.2 compatibility, disabled legacy versions.
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446): handshake and TLS record protocol.
- [RFC 6066 — TLS SNI Extension](https://www.rfc-editor.org/rfc/rfc6066): server name indication.
- [RFC 7301 — TLS ALPN Extension](https://www.rfc-editor.org/rfc/rfc7301): application protocol negotiation.
- [Java SE 25 — keytool](https://docs.oracle.com/en/java/javase/25/docs/specs/man/keytool.html): generating PKCS12 test certificates with SAN.

**Conclusion:** to apply TLS configuration on Java 17+, retrieve `SSLParameters`, adjust TLS/hostname/SNI/ALPN policies, and **call `setSSLParameters` before the handshake** on the target `SSLSocket` or `SSLEngine`. In client mode, verify the server certificate and hostname using `TrustManager` + endpoint identification; in server mode, `needClientAuth`/`wantClientAuth` control mTLS according to role. `SSLEngine` additionally requires a caller-driven `wrap`/`unwrap`/`ByteBuffer`/delegated-task state machine. Trust only real TLS outcomes after the handshake (`SSLSession`/ALPN), and never treat configuration flags or a self-signed test certificate as proof of production security.
