# Customizing TLS 1.3 Session Ticket Count via `jdk.tls.server.newSessionTicketCount`

## 1. Objectives and scope

**TLS 1.3 session resumption** lets a client use a **resumption ticket** issued by the server after a previous connection to establish a subsequent TLS session with less handshake work. Starting in **Java 24**, SunJSSE — the TLS implementation in standard OpenJDK/Oracle JDK distributions — provides the **system property `jdk.tls.server.newSessionTicketCount`** to set **the number of `NewSessionTicket` messages that a JSSE server emits for a TLS 1.3 session**.

This lesson belongs to the **JDK 24 Security Configuration** chapter in module **`JAVA_VERSION_JAVA24`**. It focuses on the **exact property syntax, valid values, what it actually controls, and how to test it**. The content is cross-checked against JDK 24 documentation and behavior on newer JDKs; it does not recommend using legacy TLS mechanisms to solve a TLS 1.3 problem.

After this lesson, you will be able to:

1. Distinguish between a **TLS handshake**, **post-handshake `NewSessionTicket`**, **PSK resumption**, and TCP/HTTP connection reuse.
2. Configure `-Djdk.tls.server.newSessionTicketCount=N` with **`0 <= N <= 10`**, understanding the **default of 1**.
3. Understand that `N = 0` prevents the server from emitting **new tickets**, without replacing all authentication/session policies.
4. Identify **invalid values** that SunJSSE **ignores and falls back to the default** instead of failing at startup.
5. Pinpoint the exact **TLS termination point**: the JVM, a reverse proxy/load balancer, or another TLS provider.
6. Test on TLS 1.3 using `javax.net.debug=ssl,handshake` to evaluate ticket counts and resumption.
7. Choose configuration based on measurements, rather than assuming “more tickets = faster” or “disabling tickets = blocking all session reuse”.

### 1.1. Version status

| Version | Status | Current interpretation |
| --- | --- | --- |
| **Java 24** | **JDK-8328608 — Configurable New Session Tickets Count for TLSv1.3** | Introduces the `jdk.tls.server.newSessionTicketCount` system property in SunJSSE |
| **Java 25–27** | Feature continues to exist in newer JDKs | `-D...Count=N` can still be set; verify the exact build/provider when deploying |
| **Newer updates of LTS JDK branches** | Some vendors/backports also include this feature | **Do not infer from major version number alone**; check the release notes of the specific update |

This is **not a JEP**, **not a preview API**, and **does not require `--enable-preview`**. It is a **SunJSSE implementation option** announced in the **JDK 24 Release Notes**, not a standard method on `SSLSocket` or `SSLContext`.

> **Property name warning:** The exact name is **`jdk.tls.server.newSessionTicketCount`** (**with `Count` at the end**), per the Oracle JDK 24 Release Notes and SunJSSE implementation code. Some JSSE documentation tables/summaries mistakenly write **`jdk.tls.server.newSessionTicket`** — do not use the name missing `Count` to configure ticket counts. Java syntactically accepts any arbitrary system property, so `System.getProperty(...)` returning a value **does not prove** that SunJSSE read that property.

## 2. What is a TLS 1.3 session ticket?

### 2.1. Initial connection and post-handshake tickets

TLS 1.3 uses **PSK (pre-shared key) resumption** for resumed sessions. After the initial handshake completes, the server can send **one or more `NewSessionTicket` messages** over the encrypted connection. The client stores usable tickets for subsequent handshakes if both sides and session policies permit.

```text
          Client                                      JSSE TLS 1.3 Server
            |                                                  |
            |--- ClientHello -------------------------------->|
            |<-- ServerHello, EncryptedExtensions, ... -------|
            |<-- Certificate, CertificateVerify, Finished ----|
            |--- Finished ----------------------------------->|
            |                                                  |
            |     Handshake complete, application data         |
            |<============ encrypted application data ========>|
            |                                                  |
            |<-- NewSessionTicket #1 (post-handshake) ---------|
            |<-- NewSessionTicket #2 (if N >= 2) --------------|
            |                                                  |
   close connection, then open a new TLS connection             |
            |                                                  |
            |--- ClientHello + PSK identity/ticket ----------->|
            |<-- ... resumption handshake, if accepted --------|
            |                                                  |
```

The diagram is a **conceptual model**, not a strict record-by-record transcript: TLS 1.3 allows `NewSessionTicket` to be sent post-handshake at appropriate times; both the application and client need to **actually process post-handshake data** to receive it.

**Do not confuse**:

- **TLS 1.3 resumption**: a new TLS handshake that can rely on a received PSK/ticket.
- **HTTP keep-alive or HTTP/2 multiplexing**: multiple requests sharing the **same existing TCP/TLS connection**, **requiring no** new handshake, and therefore not testing TLS resumption.
- **TLS session ID**: a field visible via `SSLSession.getId()`; equality or difference between session IDs **is not sole proof** of PSK resumption in TLS 1.3.
- **0-RTT early data**: a separate optional TLS 1.3 mechanism with replay risks. Ticket count **is not a direct switch** to enable/disable early data.

### 2.2. Ticket contents and lifecycle

A `NewSessionTicket` per **RFC 8446 Section 4.6.1** carries conceptual fields such as `ticket_lifetime`, `ticket_age_add`, `ticket_nonce`, `ticket`, and extensions. The ticket payload may hold **server-encrypted and authenticated** state or a reference to server-side state, depending on how JSSE is configured.

The client keeps the ticket to attempt session resumption later. A ticket is **not a plaintext certificate**, not an application cookie, and does not mean the client is logged in or authorized to access business resources.

Factors affecting resumption capability:

1. Does the client receive and store `NewSessionTicket`?
2. Is the ticket still within its lifetime and not invalidated/evicted?
3. Does the server still hold the keys/state needed to recognize the ticket?
4. Are the two handshakes compatible on TLS version, SNI, ALPN, authentication policy, and provider?
5. Does the new connection actually reach a **TLS endpoint** that can process the issued ticket?

Therefore, **increasing the ticket count** does not guarantee a specific resumption rate or latency.

## 3. Exact syntax of `jdk.tls.server.newSessionTicketCount`

### 3.1. This is a **Java system property**

Syntax set when **starting the server process**:

```bash
java -Djdk.tls.server.newSessionTicketCount=2 -jar server.jar
```

In PowerShell 5.1, quote arguments containing dots and `=` if needed:

```powershell
java '-Djdk.tls.server.newSessionTicketCount=2' -jar server.jar
```

**Set it on the JVM terminating TLS on the server side**, not arbitrarily on an HTTP client JVM. If a Java service runs behind a proxy performing TLS termination, the internal Java JSSE server **does not issue TLS tickets for the external connection**; you must configure the proxy or actual TLS terminator.

This is a **system property** (set with `-D` or an equivalent launcher configuration), **not a security property** placed in `conf/security/java.security`. Do not use `-XX:` for it.

### 3.2. Valid range and default

| Value `N` | Meaning on SunJSSE TLS 1.3 server | Recommendation |
| ---: | --- | --- |
| **0** | Emit no **new** resumption tickets for that session | Useful for testing no-ticket behavior or enforcing a no-ticket policy |
| **1** | Emit one ticket when conditions allow | **Default value** |
| **2** | Configure two tickets | Test multi-ticket/client support if required |
| **3–10** | Configure more tickets, **maximum 10** | Increase only after measuring benefits and overhead |
| **-1, 11, text, empty, ...** | Invalid value: **falls back to default 1** in current SunJSSE | Configuration error that should be caught early |
| **Property unset** | Default **1** | Sensible starting point |

According to Oracle JDK 24 Release Notes, this property accepts **an integer in the range 0–10**, **default 1**. OpenJDK's `SSLConfiguration` code checks the value; if it cannot be parsed or is out of range, it uses the default. **Do not write CI assuming the JVM will refuse to start when configured with `N=11`**; validate explicitly.

Do not interpret “2 tickets” as “2 TCP connections”, “2 certificates”, or “2 logged-in HTTP sessions”. Tickets are **capabilities for subsequent TLS 1.3 handshakes**.

### 3.3. The property is read when JSSE initializes

SunJSSE processes the property value while initializing SSL/TLS configuration. Therefore:

```java
// Illustrates reading the system property only, NOT confirming the provider uses it.
System.out.println(
    System.getProperty("jdk.tls.server.newSessionTicketCount", "(unset)")
);
```

**Do not change it repeatedly** via `System.setProperty(...)` after `SSLContext`/JSSE has already initialized and expect each handshake to pick up the new number. To be certain, **set `-D...` before the JVM initializes JSSE and restart the process** whenever changing the configuration value.

If application policy validates configuration before creating an `SSLContext`, use code like:

```java
static int validateTicketCount(String raw) {
    if (raw == null) return 1; // Documented SunJSSE default value
    try {
        int count = Integer.parseInt(raw);
        if (count >= 0 && count <= 10) return count;
    } catch (NumberFormatException ignored) {
        // Application must report config error, NOT silently fall back.
    }
    throw new IllegalArgumentException(
        "jdk.tls.server.newSessionTicketCount must be an integer from 0 to 10"
    );
}
```

This is **proactive validation performed by the application**, not a dedicated JSSE API; it helps CI/production **fail fast**, avoiding Java silently falling back to `1` when a configuration provider supplies a bad value.

## 4. Comparing with other TLS settings to avoid flipping the wrong switch

| Option | Scope | Do not confuse with |
| --- | --- | --- |
| **`jdk.tls.server.newSessionTicketCount`** | **Number of `NewSessionTicket` messages SunJSSE server emits for TLS 1.3** | Session cache size, timeout, TCP connection count |
| `jdk.tls.server.sessionTicketTimeout` | Lifetime of sessions in cache or stateless resumption tickets, documented default **86,400 seconds** | **Number** of tickets issued |
| `jdk.tls.server.enableSessionTicketExtension` | Determines **stateful/stateless style** of server-side tickets in SunJSSE | Not a direct flag setting count = 0 |
| `jdk.tls.client.enableSessionTicketExtension` | Controls the extension for **TLS 1.2 and earlier** clients | Not how TLS 1.3 server ticket count is configured |
| `SSLSessionContext.setSessionTimeout(int)` | Adjusts session timeout per `SSLSessionContext` | Does not change how many new tickets the server emits |
| `jdk.tls.server.protocols` / `SSLParameters.setProtocols(...)` | TLS versions allowed during handshake | Does not force clients to actually reuse tickets |
| `javax.net.debug=ssl,handshake` | Enables TLS handshake/post-handshake debug logging | Does not change ticket count |

**Important TLS 1.3 nuance:** per the Oracle JSSE Guide, `jdk.tls.server.enableSessionTicketExtension=false` does not necessarily disable **all TLS 1.3 resumption**; it changes how **ticket state is stored on the server**, while TLS 1.3 uses the **PSK resumption extension**. If you want to test “emit no new tickets” for SunJSSE TLS 1.3, the right option is **`newSessionTicketCount=0`**.

## 5. Minimal example: verifying the property was picked up by SunJSSE

**`System.getProperty` only proves the option reached the JVM**. To confirm *SunJSSE* actually read the property, make JSSE initialize its configuration while enabling TLS debugging.

Create `Tls13TicketConfigProbe.java`:

```java
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLEngine;
import java.security.SecureRandom;

public class Tls13TicketConfigProbe {
    public static void main(String[] args) throws Exception {
        String key = "jdk.tls.server.newSessionTicketCount";
        System.out.println("requested=" + System.getProperty(key, "(unset)"));

        SSLContext context = SSLContext.getInstance("TLSv1.3");
        context.init(null, null, new SecureRandom());

        // Create a server-side engine so the JVM initializes SunJSSE configuration.
        SSLEngine engine = context.createSSLEngine();
        engine.setUseClientMode(false);

        System.out.println("provider=" + context.getProvider().getName());
        System.out.println("serverMode=" + !engine.getUseClientMode());
        // No handshake/ticket occurs in this probe.
    }
}
```

Compile and run on JDK 24+:

```bash
javac Tls13TicketConfigProbe.java

# 1 ticket (default), property unset
java -Djavax.net.debug=ssl,handshake Tls13TicketConfigProbe

# Explicitly configure 3 tickets
java -Djdk.tls.server.newSessionTicketCount=3 \
     -Djavax.net.debug=ssl,handshake \
     Tls13TicketConfigProbe

# Test out-of-range value: JVM still starts, uses default 1
java -Djdk.tls.server.newSessionTicketCount=11 \
     -Djavax.net.debug=ssl,handshake \
     Tls13TicketConfigProbe
```

**Illustrative log lines to look for** in a matching SunJSSE build:

```text
jdk.tls.server.newSessionTicketCount set to 3

jdk.tls.server.newSessionTicketCount defaults to 1
as the property was not between 0 and 10
```

The two illustrative lines belong to **two separate runs**, not the same process; class names and line numbers in debug logs vary across JDKs/vendors.

**Directly verified on OpenJDK 25.0.1:** with `N=3`, the `SSLConfiguration` log confirms `3` was selected; with `N=11`, the log confirms **fallback to 1**. However, **the probe performs no TCP/TLS handshake**, so it **cannot prove 3 tickets were actually emitted**. The next section guides testing with real TLS 1.3 connections.

## 6. Hands-on lab: TLS 1.3 server and client running on localhost

This exercise uses **`SSLServerSocket`/`SSLSocket` from JSSE** and a **test certificate**. It lets you observe `NewSessionTicket` via TLS debug logs, **without using public servers or production secrets**.

### 6.1. Create a test keystore and truststore

Run **only in a local lab directory**, and never commit private keys to Git:

```bash
# Generate an EC key + self-signed certificate for localhost only.
# Example passwords are intentionally simple: DO NOT use in production.
keytool -genkeypair \
  -alias local-server \
  -keyalg EC -groupname secp256r1 \
  -sigalg SHA256withECDSA \
  -dname "CN=localhost" \
  -ext "SAN=dns:localhost,ip:127.0.0.1" \
  -validity 2 \
  -storetype PKCS12 \
  -keystore dev-server.p12 \
  -storepass changeit \
  -keypass changeit

# Export the public certificate, without exporting the private key.
keytool -exportcert \
  -alias local-server \
  -keystore dev-server.p12 \
  -storepass changeit \
  -file dev-server.cer

# For testing only: trust this self-signed certificate on the client.
keytool -importcert -noprompt \
  -alias local-server \
  -file dev-server.cer \
  -storetype PKCS12 \
  -keystore dev-trust.p12 \
  -storepass changeit
```

**Do not use** a trust-all `X509TrustManager`, a `HostnameVerifier` that always returns `true`, or `-Djavax.net.ssl.trustStore` pointing to an “empty” truststore to force the handshake through. The lab preserves trust and hostname checks: the certificate has SAN `127.0.0.1`, and the client connects to **127.0.0.1**.

### 6.2. Server: `Tls13TicketServer.java`

```java
import java.io.InputStream;
import java.net.InetAddress;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.SecureRandom;
import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLServerSocket;
import javax.net.ssl.SSLSocket;

public class Tls13TicketServer {
    public static void main(String[] args) throws Exception {
        char[] password = "changeit".toCharArray(); // Local demo only
        KeyStore store = KeyStore.getInstance("PKCS12");
        try (InputStream in =
                 Files.newInputStream(Path.of("dev-server.p12"))) {
            store.load(in, password);
        }

        KeyManagerFactory kmf = KeyManagerFactory.getInstance(
            KeyManagerFactory.getDefaultAlgorithm()
        );
        kmf.init(store, password);

        SSLContext context = SSLContext.getInstance("TLSv1.3");
        context.init(kmf.getKeyManagers(), null, new SecureRandom());

        System.out.println("TLS provider=" + context.getProvider().getName());
        System.out.println("ticketCount requested=" +
            System.getProperty(
                "jdk.tls.server.newSessionTicketCount", "(unset)"
            ));

        try (SSLServerSocket listener = (SSLServerSocket)
                context.getServerSocketFactory().createServerSocket(
                    8443, 10, InetAddress.getByName("127.0.0.1"))) {
            listener.setEnabledProtocols(new String[] {"TLSv1.3"});
            System.out.println("Listening on 127.0.0.1:8443");

            // Serve 3 connections, enough for the client to try reusing a session ticket.
            for (int n = 1; n <= 3; n++) {
                try (SSLSocket socket = (SSLSocket) listener.accept()) {
                    socket.setEnabledProtocols(new String[] {"TLSv1.3"});
                    socket.setSoTimeout(10_000);
                    socket.startHandshake();
                    System.out.println("server handshake " + n + ": " +
                        socket.getSession().getProtocol());

                    // Exchange data so the client has a chance to process
                    // post-handshake NewSessionTicket messages.
                    socket.getOutputStream().write(42);
                    socket.getOutputStream().flush();
                    socket.getInputStream().read(); // Read 1 confirmation byte
                }
            }
        }
    }
}
```

**Note:** the server stops after 3 connections, exiting once the client finishes. Port 8443 is for localhost only; do not run this demo as an Internet-facing TLS service. The program **does not report the number of sent tickets via a public Java API**, so inspect TLS debug logs or appropriate instrumentation.

### 6.3. Client: `Tls13TicketClient.java`

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.SecureRandom;
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLParameters;
import javax.net.ssl.SSLSocket;
import javax.net.ssl.TrustManagerFactory;

public class Tls13TicketClient {
    public static void main(String[] args) throws Exception {
        KeyStore trust = KeyStore.getInstance("PKCS12");
        try (InputStream in =
                 Files.newInputStream(Path.of("dev-trust.p12"))) {
            trust.load(in, "changeit".toCharArray());
        }

        TrustManagerFactory tmf = TrustManagerFactory.getInstance(
            TrustManagerFactory.getDefaultAlgorithm()
        );
        tmf.init(trust);

        // Reuse the SAME SSLContext so the client can cache tickets.
        SSLContext context = SSLContext.getInstance("TLSv1.3");
        context.init(null, tmf.getTrustManagers(), new SecureRandom());

        for (int n = 1; n <= 3; n++) {
            try (SSLSocket socket = (SSLSocket)
                    context.getSocketFactory().createSocket(
                        "127.0.0.1", 8443)) {
                socket.setEnabledProtocols(new String[] {"TLSv1.3"});

                // Important: verify certificate matches the server address.
                SSLParameters params = socket.getSSLParameters();
                params.setEndpointIdentificationAlgorithm("HTTPS");
                socket.setSSLParameters(params);
                socket.setSoTimeout(10_000);

                socket.startHandshake();
                System.out.println("client handshake " + n + ": " +
                    socket.getSession().getProtocol());

                int reply = socket.getInputStream().read();
                if (reply != 42) {
                    throw new IllegalStateException("Wrong server reply");
                }
                socket.getOutputStream().write(7);
                socket.getOutputStream().flush();
            }
        }
    }
}
```

**Why reuse `SSLContext`?** JSSE can store sessions/tickets in a session cache bound to the context. Creating a new context each time makes it unlikely the client can reuse a ticket in the next handshake. In production, session resumption also depends on the server, ALPN/SNI, authentication policy, and ticket lifecycle.

### 6.4. Compile and run in two terminals

```bash
# In the directory containing both Java files + demo keystore/truststore:
javac Tls13TicketServer.java Tls13TicketClient.java

# Terminal 1: run server. Start before client.
java -Djdk.tls.server.newSessionTicketCount=2 \
     -Djavax.net.debug=ssl,handshake \
     Tls13TicketServer 2> server-2.log

# Terminal 2: open another terminal, after seeing "Listening...":
java -Djavax.net.debug=ssl,handshake \
     Tls13TicketClient 2> client-2.log
```

If using **Windows PowerShell**:

```powershell
# Terminal 1
javac Tls13TicketServer.java Tls13TicketClient.java
java '-Djdk.tls.server.newSessionTicketCount=2' '-Djavax.net.debug=ssl,handshake' Tls13TicketServer 2> server-2.log

# Terminal 2 (run after server is listening)
java '-Djavax.net.debug=ssl,handshake' Tls13TicketClient 2> client-2.log
```

When both programs match their keystore and truststore, server and client are expected to print **`TLSv1.3` three times**. If you get `Connection refused`, verify the server is running and the port is free; if `SSLHandshakeException` or `PKIX path building failed`, check the **truststore, certificate SAN, and endpoint identification**. Do not disable certificate validation to force the test to pass.

### 6.5. Inspecting tickets in debug logs

On Linux/macOS:

```bash
# Find ticket emission logs on the SERVER side:
grep -n "NewSessionTicket" server-2.log

# Find ticket consumption logs on the CLIENT side:
grep -n "NewSessionTicket" client-2.log

# Also search for PSK resumption markers in subsequent handshakes:
grep -n "pre_shared_key\|PreSharedKey\|resum" client-2.log
```

In PowerShell:

```powershell
Select-String -Path server-2.log -Pattern 'NewSessionTicket'
Select-String -Path client-2.log -Pattern 'NewSessionTicket'
Select-String -Path client-2.log -Pattern 'pre_shared_key','PreSharedKey','resum'
```

Logs may show indicators like:

```text
Produced NewSessionTicket message
Consuming NewSessionTicket message
pre_shared_key
```

**These exact strings are not guaranteed across every JDK/vendor.** Some JSSE builds emit multi-line traces and may print binary ticket contents, certificate chains, or session details. **Do not send raw `javax.net.debug` logs to public logging systems**, as they may contain sensitive data and metadata sufficient to analyze TLS traffic.

**Proper measurement method:** the server handles **3 TLS connections**, so `N = 2` can result in **more than 2 `NewSessionTicket` lines across the whole log**. You must **group by each handshake/connection**, rather than comparing the total line count across the entire file directly against `N`. TLS records and post-handshake messages can be sent/received at different times; keep the connection open and exchange application data so the client can read tickets.

### 6.6. Comparative runs with `N = 0, 1, 2, 3`

Successively **restart the server** and **re-run the client in a new process** over four rounds (only one server on port 8443 at a time):

```bash
# Example run issuing NO new tickets:
java -Djdk.tls.server.newSessionTicketCount=0 \
     -Djavax.net.debug=ssl,handshake Tls13TicketServer 2> server-0.log

# Then run the client from the second terminal.
java -Djavax.net.debug=ssl,handshake \
     Tls13TicketClient 2> client-0.log
```

Repeat similarly for `1`, `2`, and `3`, renaming the log files accordingly. Each time you **must start a new server**, because the property is processed during the JSSE initialization phase. **Starting a new client** also clears tickets/caches between scenarios. Testing `N=0` is a test of **issuing no new tickets**, not a claim that every previously cached resumption ticket everywhere is revoked.

| Scenario | Expected on SunJSSE TLS 1.3 server | Additional check |
| --- | --- | --- |
| **N=0** | No new `NewSessionTicket` emitted for eligible handshakes | Connections normally still perform full handshakes |
| **N=1** | One new ticket per eligible session | Client can use the ticket for a later handshake |
| **N=2** | Two new tickets per eligible session | Client can receive/store multiple tickets |
| **N=3** | Three new tickets per eligible session | Measure extra overhead and actual client capability |

This is a **configuration target**, not a guarantee that any arbitrary client will always **receive, store, or use exactly N tickets**. Specific behavior depends on the protocol, JSSE provider, version, and connection-closing sequence.

## 7. Validating misconfiguration: do not let SunJSSE silently fall back

### 7.1. Invalid values do not necessarily fail the JVM

According to OpenJDK `SSLConfiguration`, out-of-range or unparseable values cause SunJSSE to default to **1**. For example:

```bash
# INVALID: falls back to 1 in SunJSSE, not "11 tickets".
java -Djdk.tls.server.newSessionTicketCount=11 \
     -Djavax.net.debug=ssl,handshake Tls13TicketConfigProbe

# INVALID: cannot parse as integer.
java -Djdk.tls.server.newSessionTicketCount=many \
     -Djavax.net.debug=ssl,handshake Tls13TicketConfigProbe
```

**On OpenJDK 25.0.1**, initializing JSSE with `11` was tested and produced a meaningful debug line:

```text
jdk.tls.server.newSessionTicketCount defaults to 1
as the property was not between 0 and 10
```

Do not use an out-of-range value as a way to “disable ticket count” or expect an `IllegalArgumentException` at startup. If system policy requires `N=0` or `N=2`, a bad config falling back to `1` can alter behavior without dashboards noticing immediately.

### 7.2. An easy validation step for CI

An application can validate the property **before initializing any JSSE context**:

```java
public final class TicketConfigGuard {
    public static void main(String[] args) {
        String raw = System.getProperty(
            "jdk.tls.server.newSessionTicketCount"
        );
        int count = raw == null ? 1 : Integer.parseInt(raw);
        if (count < 0 || count > 10) {
            throw new IllegalArgumentException(
                "Ticket count must be between 0 and 10");
        }
        System.out.println("Requested TLS 1.3 ticket count: " + count);
    }
}
```

This snippet **throws `NumberFormatException`** if the input is not an integer; that is a type of `IllegalArgumentException` that clearly reports configuration errors instead of silently falling back. When integrating into production, log the property name/numeric value (never key material), **fail fast**, and allow only values approved by the security team.

**Caution:** checking `System.getProperty` does not confirm TLS terminates in the JVM and does not confirm SunJSSE is the chosen provider. Pair it with a **TLS handshake test** and check **`SSLContext.getProvider()`**.

### 7.3. Missing `Count` in the property name is easy to overlook

```bash
# INCORRECT: name appears without suffix in some doc tables/summaries.
java -Djdk.tls.server.newSessionTicket=3 -jar server.jar

# CORRECT: name used by Oracle JDK 24 Release Notes and SunJSSE code.
java -Djdk.tls.server.newSessionTicketCount=3 -jar server.jar
```

Java accepts many unrecognized `-D` names as ordinary system properties; thus **the wrong command can still start**. The TLS configuration will **not pick up the 3-ticket request** when the wrong name is set.

Verify before deploying:

```text
Expected key: jdk.tls.server.newSessionTicketCount
Expected range: integer 0..10
Default: 1
Provider: SunJSSE (verify)
TLS termination: Java JVM (verify)
TLS version: TLSv1.3 (verify)
```

## 8. Performance and security impact: when to adjust the ticket count?

### 8.1. Why might you want more than one ticket?

In TLS 1.3, clients can store and use tickets for **future connections**. Issuing multiple tickets can help with clients/workloads that frequently reconnect or consume tickets under a single-use policy. However, the benefit depends on:

- Does the client cache/consume multiple tickets?
- Does the same TLS termination point or server cluster accept older tickets?
- Are session ticket lifetime and session cache settings appropriate?
- What is the ratio of new handshakes to requests reusing existing connections?
- What are the actual full TLS 1.3 handshake cost, crypto CPU, and TLS handshake latency?

**Do not** assume `N=10` is guaranteed to be optimal, because each extra ticket also consumes **bytes on the wire, creation/decryption time, client memory/metadata**, and potential session-management overhead.

### 8.2. Why might you choose `0`?

A system whose policy forbids **issuing new TLS 1.3 tickets** can choose:

```bash
java -Djdk.tls.server.newSessionTicketCount=0 -jar server.jar
```

This is useful when testing that new connections **do not have a ticket issued from a prior session in that test**, or when reducing resumption-credential issuance. However, **do not extrapolate**:

- “All existing TLS sessions are logged out”: **false**, already-open connections can continue.
- “All old tickets are immediately invalidated”: **not guaranteed**, prior tickets/cached state must be managed separately.
- “Application data is protected without authn/authz”: **false**.
- “Every TLS/server implementation outside the JVM obeys this”: **false**.
- “Disabling session tickets guarantees overall security improvement”: **cannot be concluded from a single flag**.

Ticket signing/encryption key management, lifetimes, replay risks, and invalidation strategies must be designed for the actual TLS infrastructure.

### 8.3. Do not confuse resumption with authentication or authorization

A ticket speeds up TLS resumption; it does not grant permission to read orders, view files, or process payments. If a user's permissions are revoked after a ticket is issued, **the application must still enforce business-layer authorization** on every request per current policy.

With mTLS, client certificate policy and resumability must be tested separately; do not assume changing `N` suffices to force every subsequent connection to re-run **all** authentication steps required by protocol or application.

## 9. Deployment context: does the property actually take effect?

### 9.1. Java terminates TLS directly

```text
User/Browser ── TLS 1.3 ──> Java/SunJSSE server
                               |
                               └─ -Djdk.tls.server.newSessionTicketCount=2
```

In this setup, the property can govern the **server-side TLS handshake**. Ensure the application uses **SunJSSE**, rather than switching to a third-party native TLS provider.

### 9.2. TLS termination at a proxy or load balancer

```text
User/Browser ── TLS ──> Load balancer/Proxy ── HTTP ──> Java service
                               |
                               └─ TLS tickets for the external connection live here
```

Setting `-D...Count=2` on the **Java service** does not make the load balancer emit more tickets. If **proxy→Java** also uses TLS, that is a **separate TLS connection**: determine which hop you intend to configure.

Common examples include TLS handled by nginx, Envoy, cloud LBs, or native OpenSSL providers. **Do not apply a SunJSSE option to a non-SunJSSE TLS stack** and expect it to work.

### 9.3. Multi-server clusters

In multi-replica environments, a session ticket issued by replica A is only useful if the endpoint receiving the next handshake **can understand/decrypt the ticket** per the provider's architecture. Issuing **10 tickets** from A does not solve **unshared/unsynchronized ticket keys** or traffic routing to a different proxy.

Measure resumption rate **on the actual TLS terminator** and per client group. Do not infer it from application-level session metrics or endpoint latency without observing the TLS layer.

## 10. Benchmarking and observability guide

### 10.1. Metrics to collect

| Metric | Why it is needed |
| --- | --- |
| Full TLS 1.3 handshake count | Cost of handshakes without PSK resumption |
| Successful resumption/PSK handshake count | Actual optimization target, not just emitted ticket count |
| TLS handshake latency p50/p95/p99 | Latency of TLS establishment |
| TLS termination CPU | Changes in crypto work and ticket generation |
| Handshake/post-handshake bytes | Wire cost of sending multiple tickets |
| Reconnect and connection-reuse rate | Apps mostly using keep-alive may gain little benefit |
| Memory/session cache and ticket lifetime | Client/server cost and reuse eligibility |
| TLS errors, negotiation failures | Ensure the change causes no compatibility errors |

Measure under the **same JDK build, provider, certificate, TLSv1.3, traffic, CPU limit, and client pool**. Vary **only N** per test run if you want to isolate the property's impact.

### 10.2. Why not rely on `SSLSession.getId()`?

`SSLSession` is a general API for TLS sessions; in TLS 1.3, caches, PSKs, and session tickets have specific implementation details. Comparing two `getId()` values and seeing “equal” or “different” **is not sufficient independent proof** that the server accepted **PSK resumption**.

Prefer inspecting the **TLS handshake transcript** and `pre_shared_key` indicators from JSSE debug logs, or using metrics from the **TLS terminator** if it exports handshake-resumption events. Do not rely on counting a single debug line string because log formats change across versions.

### 10.3. One successful test does not prove resumption always occurs

Even with `N=2`, a client may:

- Fail to read post-handshake messages before closing the connection.
- Have its cache cleared, timed out, or restricted by a reuse policy.
- Connect to another endpoint unable to decrypt the old ticket.
- Change negotiation parameters, causing the server to reject the ticket.

Therefore, evaluate the feature across multiple connections using **one client context with a session cache**, process post-handshake data, and confirm the server **actually accepts PSK**. Do not treat “resumption wasn't seen once” as “the property doesn't work”.

## 11. Common errors and troubleshooting

| Symptom | Possible cause | Check steps |
| --- | --- | --- |
| `System.getProperty` set, but ticket count unchanged | **Wrong name** (missing `Count`); JSSE initialized before setting | Verify exact key, pass `-D` at startup, enable debug |
| `N=11` without any exception | SunJSSE fell back to default `1` | Validate config in app/CI, look for debug fallback line |
| `N=0`, yet client still has old session/cached state | Flag only stops **issuing new tickets**, does not wipe prior state | Use fresh client process/cache and check ticket lifetime |
| Server log has more than `N` `NewSessionTicket` lines | Multiple TLS handshakes/connections, re-issuing tickets per session | Group log lines by handshake/connection |
| Client does not show `Consuming NewSessionTicket` | Post-handshake data unread, socket closed too early, different client implementation | Keep socket open, exchange data, inspect both sides |
| Server configured `N=2`, yet browser does not resume | Cache/client policy, timing, SNI/ALPN, different endpoints | Inspect PSK negotiation and actual TLS terminator |
| JVM config has no effect on external traffic | TLS terminates at reverse proxy/LB | Configure the actual TLS terminator |
| TLS 1.2 behavior unchanged | Property is for **TLS 1.3** | Check `getSession().getProtocol()`, do not force TLS 1.2 for testing |
| `SSLHandshakeException` / `PKIX` | Incorrect truststore/certificate/SAN | Fix TLS authentication; do not disable verification |
| `Address already in use` on localhost:8443 | Previous server still open or port occupied | Stop previous server before starting a new configuration |
| Debug output huge or contains sensitive info | `javax.net.debug` emits detailed transcripts | Enable only in tests, protect logs, limit retention |
| Property works on JDK 24 but not another server | Different JDK update/vendor/provider or native TLS stack | Verify actual runtime, release notes, and provider |

## 12. Operations and deployment checklist

```text
[ ] java --version/vendor confirms the JDK build supports the property
[ ] Configured exact key jdk.tls.server.newSessionTicketCount (WITH Count)
[ ] N is integer 0..10; if unset, understood as default 1
[ ] Actual TLS termination point identified (JVM or proxy/LB)
[ ] JSSE provider verified via SSLContext.getProvider()
[ ] -D...Count=N set before JSSE initializes; restart when changed
[ ] Negotiated protocol verified as TLSv1.3
[ ] Smoke tests run for N=0, N=1, N=2 (and any target values)
[ ] TLS debug used in tests; sensitive logs not exposed publicly
[ ] Produced/Consuming NewSessionTicket observed per connection
[ ] Actual PSK resumption verified, not just ticket count
[ ] Reconnect/connection reuse and multi-replica TLS termination tested
[ ] p95/p99 handshake latency, CPU, bytes, errors evaluated
[ ] Invalid config tests in place to prevent silent fallback
[ ] Business authn/authz ensured independent of resumption
[ ] Rollback capability maintained per environment and JDK vendor
```

## 13. Thought exercises and practice

### Exercise 1 — Identify valid values

Given `-Djdk.tls.server.newSessionTicketCount=N` with `N` equal to `0, 1, 2, 10, 11, -1`. Which values are valid, and when invalid what value does SunJSSE pick?

**Answer:** `0,1,2,10` are valid; `11,-1` are invalid and fall back to **`1`** in current SunJSSE.

### Exercise 2 — Spot the typo

An internal doc states `-Djdk.tls.server.newSessionTicket=3`. Why does the JVM still run while the TLS server does not emit three tickets as intended?

**Answer:** missing the **`Count`** suffix; this is a misspelled system property name, and the JVM does not necessarily error when an arbitrary system property is set.

### Exercise 3 — Distinguish TLS/HTTP

A browser sends 100 requests over an already-open HTTP/2 connection. Does `newSessionTicketCount=10` cause those 100 requests to re-handshake TLS 10 times?

**Answer:** no; **reusing an existing connection** is different from **TLS session resumption on new connections**.

### Exercise 4 — Disabling new tickets

After setting `N=0`, can you declare “all users are logged out and all old tickets are invalid”?

**Answer:** no. The option stops issuing **new tickets**; it does not necessarily revoke existing tickets/caches or log out application sessions.

### Exercise 5 — Easily confused settings

Distinguish `newSessionTicketCount`, `sessionTicketTimeout`, and `enableSessionTicketExtension`.

**Hint:** number of new tickets, session/ticket lifetime, and server-side ticket state storage mechanism — three separate responsibilities.

### Exercise 6 — Why do three handshakes print many tickets?

In the example, the server accepts 3 connections with `N=2`. You count 6 `NewSessionTicket` lines. Is this a bug?

**Answer:** not necessarily. `N` applies **per eligible session/handshake**, not as a total ticket count across the entire process log. Group lines by connection.

### Exercise 7 — Config with no effect

A Spring service runs internal HTTP behind an nginx ingress that terminates TLS from browsers. The team sets `-Djdk.tls.server.newSessionTicketCount=3` on the service JVM. What will you check?

**Hint:** the property belongs to a **SunJSSE server endpoint**; browser traffic is handled by nginx, so you must configure/measure at nginx or the actual load balancer.

### Exercise 8 — Fair benchmark

Design an experiment comparing `N=0,1,2,3` with TLS 1.3, using the same provider, client context, certificates, CPU, and reconnect ratio. List at least 5 metrics, including **actual resumption**, not just emitted ticket count.

### Exercise 9 — Testing misconfiguration

JDK logs show `jdk.tls.server.newSessionTicketCount defaults to 1 as the property was not between 0 and 10` even though the deployment intended `2`. Should you change TLS code or fix the configuration first?

**Hint:** check startup options, configuration sources, `Count` spelling, duplicate flags, and the value of `N`; fail fast at the config boundary.

## 14. Official documentation and current references

- [Oracle — JDK 24 Release Notes, JDK-8328608](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html): **authoritative source for the name `jdk.tls.server.newSessionTicketCount`**, range **0–10**, default **1**.
- [Oracle — Consolidated JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24all-relnotes.html): same change under `security-libs/javax.net.ssl`.
- [Oracle JDK 24 — JSSE Reference Guide](https://docs.oracle.com/en/java/javase/24/security/java-secure-socket-extension-jsse-reference-guide.html): `SunJSSE`, TLS 1.3 configuration, PSK resumption, `NewSessionTicket`, timeouts, and stateless/stateful tickets. **Note that a property table omits the `Count` suffix in one spot; prioritize the name from Release Notes and the SunJSSE implementation**.
- [Oracle JDK 27 — JSSE Reference Guide](https://docs.oracle.com/en/java/javase/27/security/java-secure-socket-extension-jsse-reference-guide.html): compare TLS 1.3/resumption behavior on newer JDKs and verify related system properties.
- [OpenJDK — `SSLConfiguration` source](https://github.com/openjdk/jdk/blob/master/src/java.base/share/classes/sun/security/ssl/SSLConfiguration.java): handling of `jdk.tls.server.newSessionTicketCount`, valid range, and fallback to default.
- [RFC 8446 — The Transport Layer Security (TLS) Protocol Version 1.3](https://www.rfc-editor.org/rfc/rfc8446.html): `4.6.1 New Session Ticket Message` and `2.2 Resumption and Pre-Shared Key`.
- [Oracle — `javax.net.debug` and JSSE debugging](https://docs.oracle.com/en/java/javase/24/security/java-secure-socket-extension-jsse-reference-guide.html): inspecting TLS handshake/post-handshake logs; avoid using debug mode for production throughput measurements.
- [Red Hat OpenJDK 21.0.11 Release Notes](https://docs.redhat.com/en/documentation/red_hat_build_of_openjdk/21/html/release_notes_for_red_hat_build_of_openjdk_21.0.11/rn_openjdk-21011-features_openjdk): example of **backporting** the property to an LTS JDK branch, illustrating that vendor/update version also matters.

**Summary:** `jdk.tls.server.newSessionTicketCount` is a **SunJSSE system property** for adjusting the **number of TLS 1.3 `NewSessionTicket` messages emitted by the server per session**, introduced in **Java 24** (and potentially backported). Default is **1**, accepting **0–10**; `0` means no new tickets are issued, while invalid inputs **fall back to 1** in current SunJSSE. The property name **must include `Count`**. Configure it on the **actual TLS terminator**, verify the provider/version, inspect both **server and client debug logs**, measure **actual PSK resumption**, and continue enforcing authn/authz as an independent responsibility.
