# Testing TLS, Time Zones, Fonts, and Providers Actually Used by the Application

## 1. Why Must You Test on the Final Runtime Image?

`jlink` allows creating a runtime image containing only the modules and resources an application needs. An application can run fine on a development machine's full JDK yet fail after creating a minimal runtime image. A full JDK includes more modules, locale data, providers, and tools than a distributed runtime configuration. Omitted components surface only when the application runs the exact feature that depends on them.

Features frequently missed in packaging tests include:

- **TLS:** certificates, truststores, cryptographic algorithms, providers, and TLS configuration.
- **Time zones:** timezone data, daylight saving time (DST) rules, and time zones used by the application.
- **Fonts:** physical fonts on the target machine, font fallback, character rendering capability, and native graphics libraries.
- **Providers:** JDBC drivers, charset providers, locale providers, timezone providers, security providers, and custom SPIs/plugins.

Tests must run using the `java` executable inside the runtime image itself or the application image launcher. Running tests only on a full JDK does not prove a minimal runtime packages all required components.

## 2. Listing Capabilities Before Creating the Runtime

Before selecting modules, record the features the application actually uses and how to verify them:

| Capability | Question to answer | Verification example |
| --- | --- | --- |
| TLS/HTTPS | Which endpoints does the app connect to, using which truststore and algorithms? | HTTPS request, hostname and certificate chain verification |
| Time zones | Which regions and DST transitions does the app process? | Converting instants to zoned date-times, checking DST |
| Fonts | Which characters and font families does the app render? | Checking font families, glyphs, and rendered images |
| Providers | Which implementations does the app load via SPI or security config? | Checking registered providers and calling actual functionality |

Also distinguish three sources of components:

1. **JDK modules:** e.g., `java.net.http`, `java.desktop`, `jdk.crypto.ec`, `jdk.localedata`.
2. **Resources external to the JDK:** custom truststores, OS fonts, native libraries, or configuration files.
3. **Application dependencies:** JDBC drivers, provider JARs, plugins, and service implementations.

`jlink` only links JDK modules and valid named modules on the module path. The tool does not automatically package custom truststores, OS fonts, or classpath JARs simply because the application references them.

## 3. Testing TLS and HTTPS

### 3.1. TLS Components to Confirm

JSSE APIs such as `javax.net.ssl` are part of the Java platform. When creating a runtime, verify both modules and related configuration:

- The application module has required dependencies, such as `java.net.http` if using the Java HTTP Client.
- Cryptographic providers include the algorithms required by certificates or the TLS handshake. `jdk.crypto.ec` is often required when using elliptic curve (EC), ECDSA, or ECDH algorithms.
- If integrating with an HSM via PKCS#11, consider `jdk.crypto.cryptoki` and the corresponding native library/token configuration.
- On Windows, if the application uses the Microsoft Crypto API provider, consider `jdk.crypto.mscapi`.
- The truststore containing trusted CAs must be present in the runtime or supplied by deployment configuration.
- Settings in `conf/security/java.security` and JSSE properties must conform to security policy.

Not every HTTPS application needs all crypto modules added. Determine the actual algorithms, providers, and key types from the integrated systems. `jdk.crypto.ec` is a separate module frequently missing when a minimal runtime needs EC algorithms.

### 3.2. Creating a Runtime with HTTP Client and EC Provider

For example, a modular application using Java HTTP Client and connecting to HTTPS endpoints may need these modules:

~~~powershell
jlink --module-path "$env:JAVA_HOME\jmods;mods" --add-modules com.example.client,java.net.http,jdk.crypto.ec --strip-debug --no-header-files --no-man-pages --output build\tls-runtime
~~~

This list is only an example. The application module may already pull in `java.net.http` via `requires`; `jdk.crypto.ec` should be added only when the application or TLS configuration needs EC algorithms. If using PKCS#11 or Windows Crypto API, identify and add the corresponding module.

### 3.3. HTTPS Smoke Test with Java HttpClient

Use the Java HTTP Client to verify TLS under the runtime's default configuration:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class TlsSmokeTest {
    public static void main(String[] args) throws Exception {
        URI uri = URI.create("https://example.com/");

        HttpClient client = HttpClient.newBuilder().build();
        HttpRequest request = HttpRequest.newBuilder(uri)
                .GET()
                .build();

        HttpResponse<Void> response = client.send(
                request,
                HttpResponse.BodyHandlers.discarding());

        System.out.println("HTTP status: " + response.statusCode());
        response.sslSession().ifPresent(session -> {
            System.out.println("TLS protocol: " + session.getProtocol());
            System.out.println("Cipher suite: " + session.getCipherSuite());
        });
    }
}
~~~

Run the test using `java` inside the runtime image. Replace the illustrative endpoint with a test endpoint controlled by your organization to verify the real certificate chain, hostname, TLS version, and cipher suite.

Do not disable certificate validation or hostname verification to make a test pass. A connection succeeds validly only when certificate verification, hostname checks, and TLS policy remain enforced.

### 3.4. Truststores and Certificates

JSSE typically uses the runtime's default truststore. An application can specify a custom truststore via properties:

~~~powershell
.\build\tls-runtime\bin\java.exe -Djavax.net.ssl.trustStore="config\company-truststore.p12" -Djavax.net.ssl.trustStoreType=PKCS12 -m com.example.client/com.example.client.Main
~~~

Ensure the truststore file is distributed securely and the launcher points to the right path. Do not embed truststore passwords or private keys in source code, packaging scripts, or public images; obtain secrets from the deployment environment's secret management mechanism.

When using the default truststore, you can inspect the CA list using `keytool -list -cacerts` from the corresponding JDK. When using a custom truststore, check the aliases, expiration dates, and certificate chains of trusted CAs.

If TLS fails, enable diagnostic logging in a controlled manner:

~~~powershell
.\build\tls-runtime\bin\java.exe -Djavax.net.debug=ssl,handshake -m com.example.client/com.example.client.Main
~~~

TLS logs can contain endpoint details, certificates, and connection information; collect them only in appropriate environments and handle them according to security policy.

## 4. Testing Time Zone Data

### 4.1. Where Does Timezone Data Reside?

Modern time APIs such as `java.time.ZoneId` and `ZoneRules` belong to the `java.base` module. Timezone data (tzdb) is provided with the Java runtime; there is no separate JDK module named `jdk.timezone` that needs to be added with `jlink`.

`jdk.localedata` primarily provides locale data such as number/date formatting, month names, and language rules. Do not confuse this module with timezone rule data. If the application needs Vietnamese date formatting, it may need locale data; if it needs DST rules for a region, verify tzdb in the runtime.

### 4.2. Checking Zone IDs and Rule Versions

~~~java
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZonedDateTime;
import java.time.zone.ZoneRulesProvider;

public class TimeZoneSmokeTest {
    public static void main(String[] args) {
        ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
        ZonedDateTime now = Instant.now().atZone(zone);

        System.out.println("Zone: " + zone);
        System.out.println("Current local time: " + now);
        System.out.println("Current offset: " + now.getOffset());

        System.out.println(
                "Available zones: " + ZoneId.getAvailableZoneIds().size());

        System.out.println(
                "TZDB versions: "
                        + ZoneRulesProvider.getVersions("Asia/Ho_Chi_Minh")
                                .keySet());
    }
}
~~~

Verify the time zones the application actually uses, such as `Asia/Ho_Chi_Minh`, `Asia/Tokyo`, `Europe/Paris`, or `America/New_York`. An illustrative list does not replace identifying zone IDs from business data.

### 4.3. Checking DST Transition Points

A common mistake is assuming every day has 24 hours or every local date-time maps to exactly one instant. In regions with DST, a local time may not exist during a spring-forward gap or may occur twice during a fall-back overlap.

~~~java
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.zone.ZoneRules;

public class DstSmokeTest {
    public static void main(String[] args) {
        ZoneId zone = ZoneId.of("America/New_York");
        ZoneRules rules = zone.getRules();

        LocalDateTime transitionTime =
                LocalDateTime.of(2026, 3, 8, 2, 30);

        System.out.println(
                "Valid offsets: "
                        + rules.getValidOffsets(transitionTime));
    }
}
~~~

An empty list of offsets means the local time falls inside a skipped gap; two offsets mean the timestamp is repeated. Choose test timestamps matching the DST rules for the supported years and regions, because transition schedules can change under local laws.

Do not manually add a fixed 24 hours to compute business days across time zones. Use `ZonedDateTime`, `LocalDate`, and `ZoneId` matching business semantics; store instants or explicit offsets when exchanging data between systems.

## 5. Testing Fonts and Character Rendering

### 5.1. Java Modules and Operating System Fonts

Font, AWT, and Java 2D APIs belong to the `java.desktop` module. If the application uses `Font`, `Graphics2D`, `BufferedImage`, or renders PDFs/images via Java2D, the runtime needs this module.

However, adding `java.desktop` does not mean `jlink` packages all operating system fonts. Java typically uses physical fonts installed on the machine and the platform's font configuration mechanism:

- Windows uses fonts available in the operating system.
- Linux typically needs fontconfig, FreeType, and appropriate font packages.
- macOS uses the operating system's fonts and font mechanisms.

If the application runs in a minimal Linux container, check native font libraries and actual font files inside the image/container. Logical fonts such as `SansSerif` or `Dialog` may fall back to other fonts; not all Vietnamese, CJK, or emoji characters are guaranteed to display as desired.

### 5.2. Adding java.desktop When the Application Needs Rendering

~~~powershell
jlink --module-path "$env:JAVA_HOME\jmods;mods" --add-modules com.example.report,java.desktop --strip-debug --no-header-files --no-man-pages --output build\font-runtime
~~~

Add `java.desktop` only when the application uses desktop/Java2D APIs or libraries depending on those APIs. Server applications that do not render fonts, images, or PDFs may not need the module.

### 5.3. Checking Font Families and Glyphs

~~~java
import java.awt.Font;
import java.awt.GraphicsEnvironment;

public class FontSmokeTest {
    public static void main(String[] args) {
        String requiredText = "Tiếng Việt: ă â ê ô ơ ư đ";
        String[] families =
                GraphicsEnvironment.getLocalGraphicsEnvironment()
                        .getAvailableFontFamilyNames();

        for (String family : families) {
            if (family.equalsIgnoreCase("Noto Sans")) {
                Font font = new Font(family, Font.PLAIN, 16);
                System.out.println("Font found: " + family);
                System.out.println(
                        "Missing glyph index: "
                                + font.canDisplayUpTo(requiredText));
            }
        }
    }
}
~~~

Tests must run on the exact OS/container to be distributed. On Linux, you can use `fc-match` and `fc-list` to inspect which font families fontconfig sees:

~~~bash
fc-match "Noto Sans"
fc-list : family | sort -u
~~~

If fonts are missing on the target machine, install the required font packages into the image/container or distribute fonts according to allowed licenses and configuration. Do not assume the Java runtime image brings the fonts the application needs by itself.

### 5.4. Inspecting Actual Rendered Images

Checking font families and glyphs does not yet guarantee the final layout is right. For applications exporting reports or images, render a sample image using `Graphics2D`:

~~~java
import java.awt.Font;
import java.awt.Graphics2D;
import java.awt.image.BufferedImage;
import javax.imageio.ImageIO;
import java.io.File;

public class FontRenderSmokeTest {
    public static void main(String[] args) throws Exception {
        BufferedImage image =
                new BufferedImage(640, 120, BufferedImage.TYPE_INT_ARGB);
        Graphics2D graphics = image.createGraphics();
        try {
            graphics.setFont(new Font("SansSerif", Font.PLAIN, 28));
            graphics.drawString("Báo cáo tiếng Việt: Đặng Thị Ánh", 16, 64);
        } finally {
            graphics.dispose();
        }

        ImageIO.write(image, "png", new File("font-smoke-test.png"));
    }
}
~~~

Open the output image to verify Vietnamese diacritics, spacing, font fallback, and layout. If the application generates PDFs or images with a dedicated library, run tests through that actual rendering pipeline rather than relying solely on a Java2D example.

## 6. Testing Providers and SPIs Used by the Application

### 6.1. Not Every Provider Is Loaded the Same Way

Java has several provider mechanisms. Identify the specific API before deciding on modules:

| Provider type | Discovery/configuration mechanism | Verification example |
| --- | --- | --- |
| Modular SPI | `uses`/`provides`, `ServiceLoader`, and service binding | Verify provider type is found |
| Classpath SPI | `META-INF/services` and class loader | Check JAR along with service config file |
| JDBC driver | `java.sql`, `DriverManager`, and service provider | Open connection using actual driver |
| JCA/JSSE security provider | Provider list in security config and `java.security.Security` | List providers, test algorithms |
| Charset provider | `CharsetProvider` and provider module/JAR | `Charset.isSupported` and data round-trip |
| Timezone provider | `ZoneRulesProvider` | Verify zone IDs and rules |
| Locale provider | Locale SPI and `jdk.localedata` | Format data for actual locales |

`jlink --bind-services` handles JPMS service binding for modules declaring services. It does not replace individual configuration for every provider registry. In particular, security providers also depend on `java.security` configuration and provider ordering; test using the actual security APIs.

### 6.2. Checking JCA Security Providers and Algorithms

~~~java
import java.security.Provider;
import java.security.Security;
import java.security.Signature;

public class SecurityProviderSmokeTest {
    public static void main(String[] args) throws Exception {
        for (Provider provider : Security.getProviders()) {
            System.out.println(
                    provider.getName() + " " + provider.getVersionStr());
        }

        Signature signature = Signature.getInstance("SHA256withECDSA");
        System.out.println(
                "ECDSA provider: " + signature.getProvider().getName());
    }
}
~~~

The ECDSA example applies only if the application actually requires that algorithm. If the system uses RSA, EdDSA, or an HSM, substitute the real algorithm and provider. Do not assume a provider is available merely because a module was added; check `Security.getProviders()` and instantiate the algorithm.

### 6.3. Checking JDBC Providers

For JDBC drivers, verify the driver JAR or module is packaged with the application and can open a connection to a test database:

~~~java
import java.sql.Connection;
import java.sql.DriverManager;

public class JdbcSmokeTest {
    public static void main(String[] args) throws Exception {
        String url = System.getenv("JDBC_TEST_URL");
        String user = System.getenv("JDBC_TEST_USER");
        String password = System.getenv("JDBC_TEST_PASSWORD");

        try (Connection connection =
                     DriverManager.getConnection(url, user, password)) {
            System.out.println(
                    "Database: "
                            + connection.getMetaData().getDatabaseProductName());
        }
    }
}
~~~

Connection credentials are passed via environment variables or a secret manager; do not hard-code credentials in code or Markdown files. If the driver is a named module, check the module path and service provider declarations. If the driver is a classpath JAR, preserve `META-INF/services/java.sql.Driver` and ensure the launcher places the JAR on the classpath.

## 7. Selecting Modules Based on Actual Features

Example runtime for a modular reporting application requiring HTTPS, font rendering, Vietnamese locale, and the EC provider:

~~~powershell
jlink --module-path "$env:JAVA_HOME\jmods;mods;providers" --add-modules com.example.report,java.net.http,java.desktop,jdk.crypto.ec,jdk.localedata --include-locales=vi-VN,en-US --compress=zip-6 --no-header-files --no-man-pages --output build\report-runtime
~~~

This is an illustrative module set, not a default list for every application. Remove unused modules and add actual provider modules after checking dependencies, security configuration, and service contracts.

Core time zones are supplied by `java.base`, which is always present in a runtime image; no separate timezone module is needed. If using PKCS#11, Windows Crypto API, extended charsets, or diagnostic tools, add the corresponding modules based on verified needs.

## 8. Testing Against the Exact Release Runtime and Platform

An effective verification process should include these steps:

1. Create the runtime image using the exact JDK/toolchain used in the release pipeline.
2. Check modules with `java --list-modules` inside the image.
3. Run TLS smoke tests against a real test endpoint, certificate chain, and hostname.
4. Run timezone tests with business zone IDs and DST transition points.
5. Run font/glyph/rendering tests on the exact target OS or container image.
6. Verify each provider through actual APIs: `ServiceLoader`, `Security`, `Charset`, `ZoneRulesProvider`, or `DriverManager`.
7. Create the application image with `jpackage` and run the launcher, because the launcher may use different Java options, module path, or classpath than manual test commands.
8. Re-run smoke/integration tests on a clean machine without a full JDK installed.

A runtime image is tied to the OS and CPU architecture on which it is built. Fonts, native libraries, crypto providers, and installers are also platform-dependent. Build and test separately for each target platform; do not use Windows results to conclude Linux or macOS behave identically.

## 9. Common Failure Matrix

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| HTTPS trust path error | Missing CA or wrong truststore | Check truststore and certificate chain |
| TLS cannot select cipher/algorithm | Provider or algorithm absent or disallowed | Check `Security.getProviders()`, `jdk.crypto.ec`, and security properties |
| TLS handshake error after JDK upgrade | TLS policy, certificate, or algorithm changed | Check handshake logs and `java.security` configuration |
| ZoneId not found | Wrong zone ID or missing provider/tzdb | Check `ZoneId.getAvailableZoneIds()` and standard zone IDs |
| Incorrect DST calculation | Using fixed offsets or outdated timezone data | Use `ZoneRules` and update runtime with newer tzdb |
| Font substituted or missing diacritics | Font absent on machine, missing fontconfig/native dependencies | Check font families, glyphs, and rendered image |
| JDBC driver not found | Missing JAR/module or service descriptor | Check classpath, module path, and `META-INF/services` |
| Security provider missing | Missing module, wrong `java.security`, or provider not registered | Check `Security.getProviders()` and security configuration |
| Fails only inside application image | Launcher or resource path differs from test environment | Check launcher options, classpath, and working directory |

## 10. Release Checklist

- Identify TLS endpoints, truststores, certificate chains, TLS versions, and algorithms to support.
- Add `jdk.crypto.ec`, `jdk.crypto.cryptoki`, or `jdk.crypto.mscapi` only when the corresponding provider is used.
- Confirm the default or custom truststore is present in the deployment environment.
- Test timezone IDs, tzdb version, and business DST points; do not confuse timezone data with locale data.
- Add `java.desktop` when the application renders fonts/images/PDFs via Java desktop APIs.
- Install and verify physical fonts, fontconfig, and native dependencies on the target OS/container.
- Verify specific providers: SPI, JDBC, JCA/JSSE, charset, locale, and timezone.
- Use `--bind-services` for JPMS provider modules when needed; verify security provider configuration separately.
- Run smoke tests on the runtime image, then re-run via the application launcher.
- Repeat testing on each target OS/CPU before releasing.

**Remember:** A runtime image is sufficient only when all real capabilities work in the target environment. TLS depends on truststores, algorithms, and providers; time zones rely on tzdb in `java.base`; fonts need `java.desktop` plus OS fonts; providers use diverse registration mechanisms. Test real functionality on the final runtime image and launcher, not just the module list.

## Official References

- [The jlink Command — JDK 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jlink.html)
- [Java Secure Socket Extension (JSSE) Reference Guide — JDK 26](https://docs.oracle.com/en/java/javase/26/security/java-secure-socket-extension-jsse-reference-guide.html)
- [Java Cryptography Architecture (JCA) Reference Guide — JDK 26](https://docs.oracle.com/en/java/javase/26/security/java-cryptography-architecture-jca-reference-guide.html)
- [java.time.zone API — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/zone/package-summary.html)
- [java.awt.Font API — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.desktop/java/awt/Font.html)
- [ServiceLoader API — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ServiceLoader.html)
