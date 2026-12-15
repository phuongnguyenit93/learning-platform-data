# Security Property vs. System Property: Configuring the Cache via the Right Mechanism and Before First Use

> **Chapter:** `InetAddress` Contracts — **Module:** `JAVA_VERSION_JAVA18`. This lesson distinguishes Java Security Properties from System Properties when configuring `InetAddress`'s name resolution cache. The focus is on setting the right property, choosing a startup config file, and completing configuration before the cache mechanism initializes. Guidelines apply to Java 18 and modern JDKs.

The two keys `networkaddress.cache.ttl` and `networkaddress.cache.negative.ttl` look like system properties because their names use a `key=value` form and often appear in Java launch command docs. However, they are **security properties**. Therefore, passing `-Dnetworkaddress.cache.ttl=30` or calling `System.setProperty("networkaddress.cache.ttl", "30")` does not configure `InetAddress`'s positive cache.

There are two proper ways to configure them: set the security property with `Security.setProperty` very early during bootstrap, before the first name lookup; or load a security properties file when the JVM starts. Using a startup file is usually easier to control and more reliable because a library or framework might inadvertently trigger a name lookup before `main` reaches your configuration code.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish System Properties from Java Security Properties.
2. Explain why `-Dnetworkaddress.cache.ttl` and `System.setProperty` do not configure the address cache.
3. Call `Security.setProperty` at the right time if in-code configuration is needed.
4. Load a supplemental security properties file via `-Djava.security.properties` at JVM startup.
5. Distinguish the supplemental `=` syntax from the full-replacement `==` syntax.
6. Verify loaded properties and design tests in fresh JVMs.
7. Avoid relying on internal flags or reflection to alter cache policy.

## 2. Two Property Types Have Two Configuration Spaces

Java maintains two distinct configuration groups:

| Group | Read/write API | Examples | Purpose |
|---|---|---|---|
| System Properties | `System.getProperty` / `System.setProperty` | `user.timezone`, `file.encoding`, `java.security.properties` | Process configuration and certain runtime behaviors |
| Java Security Properties | `Security.getProperty` / `Security.setProperty` | `networkaddress.cache.ttl`, `networkaddress.cache.negative.ttl` | Security policy configuration and components reading security properties |

A property name alone does not reveal which group it belongs to. You must read the property's documentation. Specifically, the two address cache keys are explicitly documented in Java Networking Properties as security properties; they are not set with ordinary `-D` options or `System.setProperty`.

### 2.1. Distinguishing via Example

Suppose you run:

```text
java -Dnetworkaddress.cache.ttl=30 -jar app.jar
```

The JVM creates a System Property named `networkaddress.cache.ttl` with value `30`. However, the address cache reads the **Security Property** of the same name. These two namespaces are separate, so seeing `30` via `System.getProperty` does not prove `InetAddress` uses a 30-second TTL.

Example checking both:

```java
import java.security.Security;

public class PropertyNamespaces {
    public static void main(String[] args) {
        String key = "networkaddress.cache.ttl";

        System.out.println("System property   = " +
                System.getProperty(key));
        System.out.println("Security property = " +
                Security.getProperty(key));
    }
}
```

If run with `-Dnetworkaddress.cache.ttl=30`, the output may look like:

```text
System property   = 30
Security property = null
```

`null` here means the security property has not been explicitly set in the active configuration. It does not mean the TTL is 0 or caching is disabled; the JDK may use an implementation default.

## 3. Why Do `-D` and `System.setProperty` Have No Effect?

`-Dname=value` is launcher syntax for creating a System Property. It corresponds to the application reading the value via `System.getProperty(name)`. Meanwhile, the address cache reads its policy from Java Security Properties.

The following two snippets do not configure the address cache:

```text
java -Dnetworkaddress.cache.ttl=30 -jar app.jar
```

```java
System.setProperty("networkaddress.cache.ttl", "30");
```

They can mislead an operator into thinking the TTL changed because the System Property value shows up when inspected, yet `InetAddress` does not use that System Property as standard configuration for either TTL.

### 3.1. Do Not Confuse with `java.security.properties`

There is an easily confused detail: `-Djava.security.properties` is a special System Property read by the JDK's security mechanism to determine which extra security properties file to load.

Therefore:

- `-Dnetworkaddress.cache.ttl=30`: sets a System Property in the wrong namespace; does not configure the address cache.
- `-Djava.security.properties=file:/.../custom.properties`: specifies a file containing Java Security Properties; if the file contains address cache keys, they are loaded through the security mechanism.

The `-D` in the second case configures the **source of security properties**, rather than directly setting `networkaddress.cache.ttl` as a System Property.

## 4. Method 1: Setting via `Security.setProperty` Before the First Lookup

`Security.setProperty(key, value)` sets a value in the current process's Java Security Properties. To configure in code, you must set the value before the address-cache policy mechanism reads these properties.

### 4.1. Minimal Example

Create `ConfigureAddressCacheEarly.java`:

```java
import java.net.InetAddress;
import java.security.Security;

public class ConfigureAddressCacheEarly {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException("Hostname required");
        }

        // Configure security properties before the first name lookup.
        Security.setProperty("networkaddress.cache.ttl", "30");
        Security.setProperty("networkaddress.cache.negative.ttl", "5");

        System.out.println("Positive security property = " +
                Security.getProperty("networkaddress.cache.ttl"));
        System.out.println("Negative security property = " +
                Security.getProperty("networkaddress.cache.negative.ttl"));

        // The first lookup occurs only after configuration has been set.
        for (InetAddress address : InetAddress.getAllByName(args[0])) {
            System.out.println(address.getHostAddress());
        }
    }
}
```

Run:

```text
java ConfigureAddressCacheEarly.java example.com
```

This example demonstrates configuration ordering in a small program: setting security properties before calling name resolution APIs. When applying this to a large application, verify whether any library, logging appender, telemetry agent, HTTP client, or framework performs a name lookup before this bootstrap code runs.

### 4.2. The Boundary Before First Use

Cache policy is read by the networking component when initialized. In OpenJDK implementations, cache policy values are loaded into internal state when the policy mechanism initializes; they are not settings arbitrarily re-read on every `InetAddress.getByName` call.

Thus, calling `Security.setProperty` after the application has already resolved a hostname does not guarantee changing the active cache policy. Reading back `Security.getProperty` may show the new value, yet that does not prove the already-initialized cache policy reloaded.

There is no general public API to tell `InetAddress` to clear its cache and reload all TTLs in a running process. Once the bootstrap window is missed, the reliable way to test is to launch a new JVM with the desired configuration.

### 4.3. When Should You Use This Method?

Use `Security.setProperty` in code when:

- You own the entry point and control initialization order.
- The program is small or a standalone CLI tool.
- You can guarantee no library calls name resolution APIs before the configuration block.
- You want to configure from an application choice at bootstrap and have tested on the exact JDK.

Do not scatter calls inside request handlers, HTTP client factories, or business code. Late configuration is unpredictable and hard to reproduce.

## 5. Method 2: Loading a Security Properties File at JVM Startup

For server applications, framework-based applications, or programs with many dependencies, configuring via a file before the JVM starts is usually the more reliable choice.

### 5.1. The JDK Master File

The primary security properties file normally lives at:

```text
$JAVA_HOME/conf/security/java.security
```

This file belongs to the running JDK runtime. Do not assume the terminal JDK's file is the same as the one used by an IDE, service manager, or container. You can print `System.getProperty("java.home")` from the process itself to identify the runtime directory.

### 5.2. Creating a Supplemental File for the Application

Create `inetaddress-cache.properties`:

```properties
networkaddress.cache.ttl=30
networkaddress.cache.negative.ttl=5
```

Load the file at startup:

```text
java -Djava.security.properties=file:/opt/myapp/conf/inetaddress-cache.properties -jar app.jar
```

On Windows, use a valid file URI, for example:

```text
java -Djava.security.properties=file:///C:/myapp/conf/inetaddress-cache.properties -jar app.jar
```

The security properties file is loaded during security configuration initialization. As a result, address cache values are in place before application code or dependencies perform any hostname lookup.

### 5.3. Single Equals vs. Double Equals

The two syntaxes have different meanings:

| Syntax | Behavior |
|---|---|
| `-Djava.security.properties=file:/path/custom.properties` | Loads supplemental file, merging with master security properties |
| `-Djava.security.properties==file:/path/custom.properties` | Replaces master security properties with the specified file |

When you only want to override the two TTLs, typically use a single equals sign to load a supplemental file. Using `==` can drop other default security properties if the replacement file does not redeclare them.

Do not create a file with only two TTL keys and load it with the full-replacement syntax unless you genuinely intend to manage all runtime security properties yourself and have verified the impact.

### 5.4. Configuring in the Master File

Another option is for an administrator to update the file directly:

```text
$JAVA_HOME/conf/security/java.security
```

Add or update:

```properties
networkaddress.cache.ttl=30
networkaddress.cache.negative.ttl=5
```

This affects every application using that JDK installation, so it must be coordinated with runtime administration processes. If applications have different TTL requirements, per-application supplemental files keep configurations cleanly separated.

## 6. Comparing the Two Proper Configuration Methods

| Criterion | `Security.setProperty` | Security properties file at startup |
|---|---|---|
| Mechanism | Writes Java Security Property in-process | JDK loads Java Security Properties from file |
| Timing | Must happen before address-cache policy initializes | Before application code runs and before lookups |
| Sensitive to dependency init order | Yes | Less so; config exists from startup |
| Suitable for | Small tools, controlled entry points | Servers, framework apps, production deployments |
| Reproducibility | Must ensure bootstrap code always runs first | File and launch args can be stored with deployment |
| Changing in running process | Not guaranteed to take effect after first use | Changing the file requires starting a new process to reload |

If an application uses many libraries, agents, or plugins, prefer a startup configuration file. If using `Security.setProperty`, treat it as a one-time bootstrap setting, not a dynamic TTL toggle.

## 7. How to Verify Configuration Was Loaded

### 7.1. Reading the Security Property

Use:

```java
import java.security.Security;

public class ShowAddressCacheSettings {
    public static void main(String[] args) {
        System.out.println("networkaddress.cache.ttl = " +
                Security.getProperty("networkaddress.cache.ttl"));
        System.out.println("networkaddress.cache.negative.ttl = " +
                Security.getProperty("networkaddress.cache.negative.ttl"));
    }
}
```

Run with the application's exact JDK and launch flags. The output shows the security property visible inside the process.

If the value is `null`, inspect the master file and supplemental file, then check vendor defaults. Do not equate `null` with a TTL of 0.

### 7.2. Do Not Use `System.getProperty` as Evidence

The following only inspects System Properties:

```java
System.out.println(
        System.getProperty("networkaddress.cache.ttl"));
```

It does not tell you which security property the address cache uses. When checking, use `Security.getProperty` or inspect loaded security properties using diagnostic options supported by the JDK.

### 7.3. Readback Value and Initialized Policy Are Two Different Things

If a program calls `Security.setProperty` after a lookup, `Security.getProperty` may display the new value. However, the cache policy may already have read the old value during initialization. Thus, property readback alone is insufficient proof that the active cache reflects the configuration.

To verify, run a fresh JVM with the specified config file; perform the first lookup in that process and observe behavior via a resolver fixture or controlled test environment.

## 8. Example Testing Initialization Order

### 8.1. Correct Order Case

```java
import java.net.InetAddress;
import java.security.Security;

public class CorrectBootstrapOrder {
    public static void main(String[] args) throws Exception {
        Security.setProperty("networkaddress.cache.ttl", "0");
        Security.setProperty("networkaddress.cache.negative.ttl", "0");

        // Perform name lookup after setting security properties.
        InetAddress.getAllByName("localhost");
    }
}
```

### 8.2. Too-Late Case

```java
import java.net.InetAddress;
import java.security.Security;

public class LateBootstrapOrder {
    public static void main(String[] args) throws Exception {
        // First name lookup may initialize the cache policy.
        InetAddress.getAllByName("localhost");

        // Setting after the first lookup does not guarantee the active policy changes.
        Security.setProperty("networkaddress.cache.ttl", "0");
    }
}
```

These two examples illustrate API call ordering. In a real application, a dependency might have already called the resolver before either snippet runs. Hence, do not look only for direct calls in your source; inspect framework initialization, telemetry, proxies, HTTP clients, and early-running components.

## 9. Production Configuration Procedure

1. **Identify the runtime:** record `java.vendor`, `java.runtime.version`, `java.vm.version`, and `java.home` from the application process.
2. **Select the policy:** determine positive TTL and negative TTL suited to endpoint churn, failover, and resolver fault tolerance.
3. **Choose configuration source:** prefer a security properties file loaded at JVM startup; only use `Security.setProperty` if bootstrap order is strictly controlled.
4. **Configure the right namespace:** place both keys in security properties; do not pass them directly with `-Dnetworkaddress.cache.*`.
5. **Verify file and launcher:** confirm `java.security.properties` points to the right file and uses the right equals sign.
6. **Launch a fresh JVM:** do not rely on editing files or calling setters in a process that has already performed lookups.
7. **Read back security properties:** use `Security.getProperty` inside the process itself.
8. **Test lookups:** use a fixture hostname and observable resolver; control OS/DNS caches if measuring the backend.
9. **Record configuration:** save runtime identity, both TTL values, file source, and startup time alongside the release.

## 10. Common Configuration Mistakes

| Practice | Why wrong or risky | Proper practice |
|---|---|---|
| `-Dnetworkaddress.cache.ttl=30` | Only creates a System Property | Set in a security properties file or call `Security.setProperty` early |
| `System.setProperty("networkaddress.cache.ttl", "30")` | Writes to the wrong namespace | Use `Security.setProperty` |
| Calling `Security.setProperty` after a lookup | Cache policy may have already initialized and will not re-read | Set before first lookup or configure file at startup |
| Checking only `System.getProperty` | Does not read security property values | Use `Security.getProperty` |
| Editing security properties file without restarting | Running JVM does not auto-reload configuration | Start a new process |
| Using `java.security.properties==` for a file with only two TTLs | Replaces entire master security properties, potentially losing other settings | Use a single `=` to load supplementally |
| Using internal `sun.net.inetaddr.*` properties | Not a public, stable application configuration | Use only the two documented security properties |
| Using reflection to mutate private cache | Implementation-dependent and may break across JDKs | Configure before startup or launch a fresh JVM |

## 11. Self-Check Exercises

1. Why is `networkaddress.cache.ttl` a Security Property rather than a System Property?
2. What does `-Dnetworkaddress.cache.ttl=30` create, and why does it not change the address cache?
3. Before what boundary must `Security.setProperty` be called?
4. Why might an application have already used the resolver before entering `main` or before your bootstrap code?
5. How does `-Djava.security.properties=file:/...` differ from `-Dnetworkaddress.cache.ttl=30`?
6. What do single equals and double equals mean in `java.security.properties`?
7. Why is `Security.getProperty` after the setter runs not sufficient proof that the cache policy updated?
8. Why is startup file configuration usually more reliable than a setter in server applications?
9. When editing a security properties file, why should you run a fresh JVM to verify?

**Completion criteria:** You can distinguish the two property namespaces, configure both TTLs properly using Security Properties, apply configuration before the first name resolution, and verify the exact file and runtime your application actually uses.

## 12. Authoritative References

- [Networking Properties — Java SE 18](https://docs.oracle.com/en/java/javase/18/docs/api/java.base/java/net/doc-files/net-properties.html): confirms both TTLs are security properties and not set via `-D` or `System.setProperty`.
- [InetAddress — Java SE 18 API](https://docs.oracle.com/en/java/javase/18/docs/api/java.base/java/net/InetAddress.html): caching of successful and failed resolutions, along with the two TTL security properties.
- [Networking Properties — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/doc-files/net-properties.html): security properties contract for address caching on modern JDKs.
- [The Security Properties File — Java SE 26](https://docs.oracle.com/en/java/javase/26/security/security-properties-file.html): master file, supplemental file, and security properties loading mechanism.
- [Security — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/Security.html): `Security.getProperty` and `Security.setProperty` APIs.
