# Limits of Code Analysis vs. Configuration, Dependencies, and Deployment Conditions

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **what static source/bytecode analysis can establish** from verifying **runtime configuration, dependencies, and deployment environments** in a Java system.
- Identify **untrusted sources**, transformation/checking steps, **sensitive sinks**, and **trust boundaries**, and state the assumptions a tool needs to draw conclusions.
- Explain why the same code snippet can be safe under one **specific configuration** yet unsafe under another, or be affected by a **dependency/runtime artifact** different from the one analyzed.
- Evaluate examples involving SQL queries, URL routing, files, proxy-forwarded headers, database privileges, and external data deserialization without mistaking a single defense for whole-system safety.
- Recognize false positives, false negatives, and inconclusive results when an analyzer lacks **configuration models**, **library summaries**, classpath, entry points, or deployment privileges.
- Combine **SAST**, **software composition analysis (SCA)**, **SBOM** inspection, secret scanning, IaC/config scanning, integration testing, and runtime monitoring within a verifiable scope.
- Compile an evidence checklist required before logging a security alert as a real bug or closing a finding as fixed in the IDE, build, or CI.

This lesson belongs to the **Untrusted Data** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. The module builds foundations in static analysis of Java source code and bytecode, CFGs, data flow, abstract interpretation, bug and security-risk rules, reading alerts/false positives, and integrating tools into the IDE, build, and CI. The focus here is **the boundaries of evidence**: source code is a critical source of truth, yet an application's security behavior also depends on **what gets loaded, how it is configured, and under what conditions it runs**.

> **Principle:** "The tool found no dangerous data paths in scanned code" **does not mean** "the deployed system has no dangerous data paths." Conversely, a dangerous path in code **must also be placed in deployment context** to assess exploitability and priority.

## 1. Three Layers of Truth to Keep Separate

When examining a Java program, distinguish three layers:

| Layer | Components | Example evidence |
|---|---|---|
| **Code and static analysis** | Java statements, bytecode, call graph, branch constraints, taint/aliasing, annotations, and method summaries | A path exists from `request.getParameter("id")` to an unbound SQL string |
| **Artifacts and runtime config** | Packaged/loaded JARs, JDK, dependencies and plugins, profiles, feature flags, secrets, network/TLS config, properties | A profile enables an admin endpoint; runtime driver differs from compile-time library |
| **Deployment conditions** | Reverse proxies, ingress, firewalls, IAM, database privileges, egress networking, DNS, real users, system data, scheduled jobs | Container can reach internal network; database account holds overly broad privileges |

The three layers interact:

```text
  External data (HTTP, file, queue, event)
                 |
                 v
          Proxy / Gateway
       (TLS, header, routing)
                 |
                 v
        Java runtime application
       +--------------------+
       | bytecode/JDK/libs  |
       | config / secrets   |
       | validation / auth  |
       +--------------------+
                 |
                 v
       DB / filesystem / API
      (privileges and network policy)

  Static analyzers see part of these edges clearly;
  every unseen part needs models or separate checks.
```

A trustworthy conclusion should take the form:

> "Given entry-point set `E`, classpath `C`, configuration `K`, and environment assumptions `M`, the tool found no flows violating rule `R` within the analyzed scope."

This statement is **narrow yet verifiable**; it is better than an absolute claim that "the application is safe."

## 2. What Is Untrusted Data? Sources, Sinks, and Trust Boundaries

**Untrusted data** is data that an attacker or an entity outside the trust contract can influence, directly or indirectly. Data sources are not just UI input fields.

| Potential source | Example | Notes |
|---|---|---|
| HTTP/API | Query parameters, headers, paths, JSON bodies | Client-sent headers are generally untrusted unless protected by a gateway |
| Database or cache | Records created from external interactions | Stored data does not become safe automatically (*second-order flow*) |
| Files, archives | Filenames, uploaded contents, metadata | Paths and archive structures can carry unexpected strings |
| Queues/events | Messages from other systems | Distinguish authenticated publishers from validated payload contents |
| Environment/config | Environment variables, CLI arguments, mounted configs | Can be modified during operations or deployment |
| Dependencies/plugins | Responses from SDKs, callbacks, dynamically loaded classes | Must inspect library contracts and data origins |

A **sink** is an operation where input data can cause risk if not handled according to context: SQL queries, OS command execution, constructing internal connection URLs, writing files, template/HTML output, deserialization, logging sensitive info, or performing authorization actions.

A *taint analysis* model can express:

\[
Source \xrightarrow{\text{propagate/transform}} Sink.
\]

The tool needs to know **which transforms retain untrustworthiness**, which are valid constraints for the sink, and which sources/sinks can actually be invoked.

For instance, `String.trim()` only strips leading and trailing whitespace—it **does not turn input into a safe SQL string**. Likewise, `URLEncoder.encode` is an encoding tool for **form/query components** in an appropriate context, not proof that a target URL belongs to an allowed domain.

### Untrustworthiness Depends on Property Type

The string `"admin"` may be perfectly suitable for displaying a name, yet must never serve as **proof of verified administrative privilege**. "Escaped for HTML" also does not mean "allowed as a file path." Data sanitized for **sink A** can remain dangerous at **sink B**.

## 3. From Source to Sink: What Does Static Code Know?

Consider a JDBC example:

```java
import java.sql.Connection;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;

final class UserLookup {
    static void unsafeFind(String rawId, Connection connection)
            throws SQLException {
        String sql = "SELECT name FROM users WHERE id = '" + rawId + "'";
        try (Statement statement = connection.createStatement();
             ResultSet rows = statement.executeQuery(sql)) {
            while (rows.next()) {
                System.out.println(rows.getString(1));
            }
        }
    }
}
```

If `rawId` comes from an untrusted HTTP request, string concatenation carries data into SQL syntax. **SAST/taint analysis** can detect this path without knowing database passwords or firewalls, given proper source and JDBC sink models.

Yet the report must distinguish:

- **Code-level conclusion:** an untrusted flow enters dynamic SQL statement construction.
- **Deployment-level conclusion:** whether the database is reachable from that endpoint, under which account, access mechanism, and real impact the query executes.

Deployment factors **do not turn string concatenation into a proper SQL injection defense**. They affect **reachability and impact**, rather than replacing separation of syntax and data.

### Code-Level Fix

```java
import java.sql.PreparedStatement;

static void safeFind(String rawId, Connection connection)
        throws SQLException {
    String sql = "SELECT name FROM users WHERE id = ?";
    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setString(1, rawId);
        try (ResultSet rows = statement.executeQuery()) {
            while (rows.next()) {
                System.out.println(rows.getString(1));
            }
        }
    }
}
```

When used properly, **parameter binding** separates `rawId`'s value from SQL syntax for that parameter slot. However, you must still verify **user authorization for the requested record**, database principal privileges, and any other dynamic queries such as table/column names.

In particular, **`PreparedStatement` does not solve authorization bugs**: a safely bound query can still return another user's data if business logic skips permission checks.

## 4. Runtime Config Can Change Bug Paths While Source Stays Identical

Suppose a feature is gated by a feature flag:

```java
final class ExportService {
    private final boolean allowRawName;

    ExportService(boolean allowRawName) {
        this.allowRawName = allowRawName;
    }

    String outputName(String requested) {
        if (allowRawName) {
            return requested;
        }
        return "report.txt";
    }
}
```

Where does `allowRawName` come from? It could be a config file, system property, environment variable, remote feature flag, or dependency-injected value. Scanning only `outputName`'s body reveals **two possible branches**, without knowing which is enabled in production.

We can model:

\[
PC_{\mathrm{raw}}=(allowRawName=true).
\]

If the tool assumes `false` by default while production enables `true`, it can **miss a path needing inspection**. If it treats both branches as feasible, it may emit an alert even in an environment keeping `false` always on; that may be a **false positive for runtime reachability in that environment**, yet still helpful for hardening against future config changes.

### Configuration Is One Dimension of Input Space

When a property depends on config `K` and request inputs `I`, behavior space is:

\[
Runs(P, I, K, M),
\]

where `M` represents the environment. A "safe" conclusion omitting `K` may hide a very strong assumption: that all valid configs are safe, or only one fixed config was verified.

### Watch Out for Defaults

- Defaults in source can be **overridden** by deployment manifests or environments.
- Multiple profiles can apply different configuration **precedence orders** depending on the framework.
- Dynamically loaded configs can **change while the application is running**.
- A missing variable may trigger a **fallback** different from empty or `false`.
- One server in a cluster might receive different values from another.

None of those scenarios can be inferred solely from `Boolean.parseBoolean(...)` in the open source file.

## 5. Testable Example: File Paths Constructed from Input and Config

Consider a report-writing feature:

```java
import java.nio.file.Path;

final class ExportPath {
    private final Path exportRoot;

    ExportPath(Path exportRoot) {
        this.exportRoot = exportRoot;
    }

    Path candidate(String requestedName) {
        return exportRoot.resolve(requestedName).normalize();
    }
}
```

If `requestedName` is untrusted, `Path.resolve(...).normalize()` **does not guarantee** the resulting path stays within `exportRoot`. A string containing `..` can place the candidate outside the root pathwise.

A **lexical containment** check for paths:

```java
import java.nio.file.Path;

final class CheckedExportPath {
    private final Path normalizedRoot;

    CheckedExportPath(Path root) {
        normalizedRoot = root.toAbsolutePath().normalize();
    }

    Path resolveLexically(String requestedName) {
        Path candidate = normalizedRoot.resolve(requestedName).normalize();
        if (!candidate.startsWith(normalizedRoot)) {
            throw new IllegalArgumentException("Outside export directory");
        }
        return candidate;
    }
}
```

`Path.startsWith(Path)` compares **path components**, not just string prefixes. Yet **this is still not a complete solution for handling untrusted files on a real filesystem**:

- `normalize()` does not resolve **symbolic links**.
- A path component can change between check and write (**TOCTOU**).
- Mounts, container volumes, filesystem permissions, and current working directory are deployment details.
- Operating systems and filesystems differ in case sensitivity, separators, and path aliases.
- If input is an archive entry, extraction rules, entry paths, links, and resource limits must also be handled.

Thus code analysis can prove **lexical containment is checked**, yet must not conclude "safe against all symlinks and race conditions" from this code alone. Stronger designs use safe directories inaccessible to attacker manipulation, directory-handle relative file APIs where supported, filesystem policies, and testing on the target deployment platform.

### A Unit Test Suite for Lexical Logic

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;

class CheckedExportPathTest {
    @Test
    void acceptsSimpleRelativeFileName() {
        Path root = Path.of("exports");
        CheckedExportPath checked = new CheckedExportPath(root);
        Path result = checked.resolveLexically("report.txt");

        assertEquals(
            root.toAbsolutePath().normalize().resolve("report.txt"),
            result
        );
    }

    @Test
    void rejectsLexicalEscape() {
        CheckedExportPath checked =
            new CheckedExportPath(Path.of("exports"));
        assertThrows(
            IllegalArgumentException.class,
            () -> checked.resolveLexically("../outside.txt")
        );
    }
}
```

These two tests verify **lexical behavior**, not symlink safety, filesystem permissions, or real-write races. Naming **tests after their assurance level** helps prevent mistaking a local unit check for full-deployment security verification.

## 6. Dependencies: Is Scanned Code the Code That Runs?

A Java project has many dependency types:

- **Direct**: declared directly in build configuration.
- **Transitive**: pulled in via other dependencies.
- **Runtime-only**: needed only when the application executes.
- **Test-only**: used only during testing.
- **Provided/container-managed**: supplied by the runtime or application server.
- **Plugin/optional/dynamic**: selected, loaded, or activated under specific conditions.
- **Shaded/relocated**: packaged inside artifacts differently from the original JAR name.

SAST knows how application code **calls** libraries. It **does not automatically** verify all dependencies loaded in deployment, vulnerability history of each release, or whether a dangerous library API is **genuinely reachable** at runtime.

### One Call Across Different Versions

```java
final class TextAdapter {
    static String clean(String raw) {
        return ExternalSanitizer.clean(raw);
    }
}
```

This is **hypothetical code** illustrating an external API: `ExternalSanitizer` is not part of the JDK. The same `clean` call can change meaning across library versions:

| Version/condition | Tool model | Risk |
|---|---|---|
| Scanned and runtime versions match, accurate summary | Knows `clean`'s processing | Can analyze flow accurately under assumptions |
| Runtime loads a version different from analyzed one | Summary no longer accurate | False positives or false negatives |
| Runtime enables a different mode via config | Single summary insufficient | May miss behavioral branches |
| SDK calls native code or accesses network | Java code omits full side effects | Needs modeling or extra verification |

**Warning:** Never assess safety from method **names** like `clean`, `sanitize`, or `validate`. Effectiveness depends on **sink context**, specification, and actual implementation.

### Build Dependency Tree Is Not Equal to Running Components

A build-time dependency tree can differ from the actual runtime classpath because:

- conflict resolution picks a final version;
- artifacts are packaged as fat JARs or shaded JARs;
- application servers/classloaders provide another version;
- plugins load after startup;
- container images or native libraries carry components absent from Java compile dependencies.

Therefore record the **actual artifact inventory (with versions, hashes where appropriate)** of the deployed build and reconcile it with analysis results.

## 7. SCA, SBOM, and Dependency Vulnerabilities: Another Dimension to Verify

**Software Composition Analysis (SCA)** focuses on dependency components and known vulnerable version advisories. A **Software Bill of Materials (SBOM)** provides a structured inventory of recorded components in an artifact/product.

They complement SAST rather than replacing each other:

| Question | Suitable tools | Limitations |
|---|---|---|
| Does untrusted data reach an SQL sink? | SAST/taint analysis | Needs sources/sinks, call graph, models |
| Which library versions does the artifact use? | Build inventory, SCA, SBOM | Must match actual deployed artifact |
| Which vulnerability advisories apply to that version? | SCA/advisory database | Product/version mappings, details, and status can change |
| Is the library vulnerability reachable at runtime? | Reachability analysis and extra verification | Reflection, config, and inputs can skew estimates |
| If exploited, what privileges does the app have? | IAM, runtime, DB, infrastructure review | Cannot be inferred solely from call graphs |

**Having a dependency with an advisory does not prove the application is exploitable.** Yet **finding no call to a dangerous API in application code does not prove the dependency is safe either**: the bug may trigger at startup, during framework parsing, via callbacks, or on paths unseen by the analyzer.

When triaging an SCA finding, record:

1. Component name and **actual artifact version**.
2. Advisory/vulnerability type and affected version range.
3. Module/dependency path pulling the component into the application.
4. Whether the relevant feature is **enabled and reachable**.
5. Which untrusted data could trigger the affected path.
6. Remediation: upgrade version, swap component, disable risky feature, or apply compensating controls as appropriate.

Never turn *reachability = not found* into formal proof that a vulnerability cannot be triggered.

## 8. Reverse Proxies and Headers: Who Is Actually Trusted?

An HTTP request passing through a reverse proxy or gateway may carry headers with original client info, such as `X-Forwarded-For` or an equivalent mechanism. Yet **HTTP headers can be forged by clients** if entry paths are uncontrolled.

Consider a method intentionally interpreting a header as proof:

```java
import java.util.Map;

final class CallerIdentity {
    static boolean isLocalAdmin(Map<String, String> headers) {
        String address = headers.get("X-Forwarded-For");
        return "127.0.0.1".equals(address);
    }
}
```

This is an **anti-pattern example**: if `headers` holds client-controlled values, a caller can set `"127.0.0.1"`. String comparison does not authenticate users, does not prove real network addresses, and does not replace authorization.

A static analyzer can recognize that header data influences a privilege decision **if** the rule models header sources and authorization sinks. Yet from the method body alone, it cannot deduce:

- which proxy sits in front of the application;
- whether the proxy strips/overwrites client-supplied headers;
- whether the app can be called directly bypassing the proxy;
- how many trusted proxy hops exist and which address-selection rule applies;
- at which layer authentication/authorization actually occurs.

### Preventive Principles

1. **Never use caller-declared address headers as authorization proof.**
2. Accept forwarded info only from **trusted proxies**, with direct app ingress appropriately restricted.
3. Configure trusted proxy lists and chain-handling rules per the **specific framework/ingress**.
4. Use **independent authentication and authorization** mechanisms for privilege decisions.
5. Test both proxied paths and any direct-connection paths to the application.

Configuring "trust forwarded headers" is deployment-specific. A rule ignorant of network topology may **over-report** in tightly locked environments, or **miss bugs** when assuming traffic flows only through a proxy while production exposes a direct port.

## 9. SSRF: Checking URLs in Java Is Not Enough Without Knowing Real Networking

A feature accepting a URL and fetching its content can suffer **server-side request forgery (SSRF)** if attackers control the connection target to unauthorized resources.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

final class RemoteFetcher {
    static String fetch(String rawUrl)
            throws IOException, InterruptedException {
        URI uri = URI.create(rawUrl);
        HttpClient client = HttpClient.newHttpClient();
        HttpRequest request = HttpRequest.newBuilder(uri).GET().build();
        return client.send(
            request,
            HttpResponse.BodyHandlers.ofString()
        ).body();
    }
}
```

If `rawUrl` is uncontrolled user input, this is a **source-to-network sink path**. Risk exists even when `URI.create` parses cleanly; parsing **does not verify the destination URL is permitted**.

Yet impact also depends on:

- which endpoints container/pod egress networking can reach;
- DNS resolvers and resolution ordering;
- outbound proxies and redirect rules;
- permitted protocols and how the runtime handles requests;
- credentials/trust context carried by the application;
- whether sensitive internal endpoints exist in the environment.

### Why Checking Hostname Alone Is Insufficient

Suppose a policy checks `uri.getHost()` against an allowed domain list. That can be part of an **allowlist**, yet is **insufficient** to block all SSRF:

- domain names can resolve to different IP addresses over time;
- redirects can lead to different targets;
- DNS rebinding or changes between check and connection cause mismatches;
- proxies, IPv4/IPv6, and varied address representations must be handled consistently;
- URLs can carry unexpected usernames, ports, schemes, or encodings.

A layered defense **restricts allowed destinations and protocols in the app**, handles redirects/DNS per the threat model, and enforces **network egress policies** blocking unnecessary targets. Never advertise a short `if (host.equals(...))` as a complete SSRF solution.

### Rule Definitions Affect Conclusions

- A rule "external URL passed to HTTP client" can report **possible SSRF**.
- A rule "reachable path to sensitive internal endpoint from production" requires **network and deployment** evidence.

These two rules are not identical. A finding can be valid at the data layer while needing extra verification to determine **exploitability in a specific environment**.

## 10. Transport, TLS, Certificates, and Truststores: Code Does Not Decide Everything

An HTTP client using HTTPS does not by itself prove **the entire system** is properly protected:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;

final class UpstreamRequest {
    static HttpRequest build() {
        return HttpRequest.newBuilder(
            URI.create("https://service.example.invalid/api")
        ).GET().build();
    }

    static HttpClient client() {
        return HttpClient.newHttpClient();
    }
}
```

`example.invalid` is an **example domain**, not a real service. The code shows the request intends to use HTTPS and the standard client. Yet you also need to know:

- runtime JDK/provider and truststore configuration;
- whether custom `SSLContext`s, proxies, or certificate verification policies exist;
- how the real endpoint is overridden in config;
- where proxy/TLS termination occurs;
- whether post-TLS-termination traffic traverses trusted networks;
- whether peer identity and target hostname are verified properly.

Do not conclude "TLS safe" simply because a URL string starts with `https://`. Conversely, seeing HTTP on an internal link does not automatically carry the same severity as HTTP across the open internet; evaluate against the **trust diagram and transport policy**.

### Rules Around Trust Configuration

If code intentionally disables certificate or hostname verification, that is a strong signal requiring inspection. Yet finding no such pattern in the repository **does not guarantee** that the runtime, reverse proxy, and truststore are configured properly.

## 11. Decoding External Data: Code Paths, Libraries, and Policies Jointly Determine Risk

Example of a service receiving binary data and reading it via Java serialization:

```java
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.ObjectInputStream;

final class IncomingObject {
    static Object parse(byte[] untrusted)
            throws IOException, ClassNotFoundException {
        try (ObjectInputStream in = new ObjectInputStream(
                new ByteArrayInputStream(untrusted))) {
            return in.readObject();
        }
    }
}
```

With **untrusted bytes**, `ObjectInputStream.readObject()` is a sink requiring serious review. Concrete behavior also depends on:

- which classes reside on the runtime classpath;
- stream contents and instantiated objects;
- deserialization hooks in available classes;
- **serialization filters** and policies if configured;
- runtime privileges and services reachable by the process.

A checker seeing only `readObject()` can emit a useful general warning. Yet it **has not proven a concrete gadget chain**. Conversely, ignoring the call simply because current classes "look simple" becomes dangerous when dependencies change.

### Design Choices

- Avoid native Java deserialization for untrusted data unless strictly necessary.
- Prefer **data formats with explicit schemas/types** and enforce contract validation.
- If legacy mechanisms must remain, apply class filtering, resource caps, input constraints, and dependency updates under an explicit threat model.
- Do not treat switching to JSON as **automatically safe**: polymorphic type handling, payload sizes, nested objects, and parser configs can introduce other risks.

## 12. Secrets and Deployment Privileges: What Can Untrusted Data Touch?

Code reading a secret from the environment:

```java
final class Credentials {
    static String apiKey() {
        return System.getenv("UPSTREAM_API_KEY");
    }
}
```

Source code can show that the app **reads** a secret, yet **cannot prove**:

- where the real secret is provisioned, or who can read/edit it;
- whether the secret gets written to logs, dumps, traces, or exceptions along another path;
- what scope the key holds and how it is rotated;
- whether test environments share production secrets;
- which permissions the filesystem, service account, and workload identity possess.

**Hardcoded secret scanning** and **secrets management review** address two different sides. Finding zero literal passwords in code **does not mean** secrets are stored, provisioned, and operated safely.

### Privileges Also Alter Bug Impact

Returning to SQL injection: if an attacker controls part of an SQL statement, **DB account privileges** limit which actions can execute without making the SQL correct. A least-privilege account can limit blast radius compared to an admin account. Apply **least privilege** alongside fixing injections.

For SSRF, the same URL path can carry drastically different risk depending on **network policies** and workload credentials. Therefore prioritize security using **data path + reachability + privileges and impact**.

## 13. Infrastructure-Determined Security Controls: A Two-Layer Example

A system may require:

> "Only authenticated users with role `ADMIN` may invoke data export."

Application code may check the role:

```java
final class RolePolicy {
    static boolean mayExport(boolean authenticated, String role) {
        return authenticated && "ADMIN".equals(role);
    }
}
```

Static analysis can inspect the Boolean check, call path, and origin of `role`. Yet the **true meaning** of `authenticated` and `role` depends on:

- whether authentication runs at the gateway, framework, or service;
- whether tokens/sessions verify signature, issuer, audience, expiry, and claims per policy;
- whether clients can supply `role` themselves;
- whether any route reaches the endpoint bypassing the gateway;
- whether object/tenant-level export permissions need extra checks.

If the API reads `role` directly from a query parameter and passes it to `mayExport`, attackers control the decision. Conversely, if `role` comes from a **verified security principal**, ignoring authentication wiring and flagging solely on variable name `role` can produce overly broad alerts.

### CORS Does Not Replace Authentication/Authorization

**CORS** controls whether browsers allow cross-origin scripts to read responses. It is **not a general authorization barrier** for all HTTP clients and does not block non-browser clients from sending requests. A system with strict CORS still requires authentication, authorization, and CSRF protection where appropriate for session/cookie mechanisms.

Likewise, firewalls or ingress policies must not be used as sole proof that a function skipping authentication is safe across all access paths.

## 14. Why Do Analyzers Easily Produce False Positives or False Negatives Without Context?

| Missing information | How the tool may reason | Potential outcome |
|---|---|---|
| Feature flag always off in target deployment scope | Conservatively assumes both enabled and disabled branches feasible | **FP for runtime reachability** in that environment, though still useful for hardening |
| Production enables feature flag | Assumes local default of off | **FN**, misses dangerous path |
| Library summary for `sanitize` | Assumes always safe for all sinks | **FN** if sanitizer mismatches context |
| Runtime dependency has a different version | Uses compile-time version summary | **FP/FN**, depending on behavioral change |
| Reverse proxy sanitizes headers | Lacks proxy model | **Possible untrusted header** alert needing verification |
| Direct proxy bypass possible | Assumes all traffic traversed trusted proxy | **FN**, misses forged headers |
| Network egress is restricted | Assumes URLs can reach any network | **Possible SSRF** alert may overestimate exploitability |
| Network egress open to internal resources | Assumes internal targets unreachable | **FN** on exploitability |
| Classpath contains deserialization gadgets | Models application code only | Potential **FN** on dangerous paths |
| DB data originally came from external input | Treats all DB records as trusted | **FN** on second-order data flows |
| Data crosses multiple queues/callbacks | Lacks external method/entry-point models | **FN** or incomplete analysis |

**Important:** A "possible flow" result is not automatically a false positive just because **one test configuration** does not trigger the branch. Compare findings against the **property, environment, input set, and guarantees** of the rule itself.

### A True Code Alert Can Still Carry Low Deployment Risk

If `rawUrl` reaches `HttpClient.send`, the rule "untrusted URL reaches network sink" can be true. Production blocking all outbound traffic does not erase the **source-to-sink relationship in code**. It can reduce **exploitable impact** in deployment.

Conversely, if the rule claims **"proven internal network access,"** network evidence is required to count it as a true positive under that stronger description. **Rule definitions dictate classification.**

## 15. Soundness Must Be Tied to Specific Assumptions

In static analysis, a conservative approximation preserves all states and real paths **within the stated model**, adding potential spurious ones. For a safety rule, if the abstraction avoids error states, safety can be proven **under those assumptions**.

The catch is that **real production semantics** depend not only on program `P`, but also:

\[
Runs(P, A, K, D, M, I),
\]

where:

- `A`: actual artifacts/JDK/dependencies;
- `K`: runtime configuration;
- `D`: external data and state such as DB, caches, files;
- `M`: networking, privileges, gateways, deployment conditions;
- `I`: valid inputs and entry points.

A tool scanning source with `A_0` and `K_0` cannot automatically extend conclusions to every `A,K,D,M`. If library summaries fail to capture runtime behavior, proofs may cease to be sound for the **real system** even when formulas solve accurately.

### Separate Three Levels of Evidence

| Conclusion level | Example | Must not be called |
|---|---|---|
| **Pattern/possible finding** | Header data reaches an authorization branch | Exploitable bug |
| **Data path and feasible conditions in model** | SAT constraints exist for assumed inputs and config | Bug reproduced in exact production |
| **Reproduced/measured on matching artifact and environment** | Integration test confirms unauthorized request through exact gateway and config | Proof all future configs are safe/unsafe |

The gap between **"no counterexample found"** and **"proven no counterexample exists"** widens further when analyzers cap call-graph depth, solver time, or path count.

## 16. Complementary Verification Matrix Across Layers

A layered security verification process pairs tools with the **exact question to answer**, rather than picking one scanner and calling its output comprehensive.

| Layer | Verification activity | Evidence to retain |
|---|---|---|
| **Source & bytecode** | SAST/taint, nullness, path, call graph, unsafe API usage | Rule, source→sink path, code revision, scope, models |
| **Build/artifact** | Dependency tree, checksums, runtime classpath, SBOM | Artifact names, versions, commit, and digests |
| **Dependency risk** | SCA, advisory triage, policy versions | Advisory, affected/fixed range, dependency path, and decision |
| **Config** | Config schema/validation, flag audit, secret reference review | Profile files/resolved values, precedence order, environment |
| **IaC/container** | IaC scan, image scan, permission review, network policy review | Deployed manifests, image digests, IAM/ingress/egress |
| **Integration** | Testing through actual gateway, DB, and dependencies | Request/response, test config, assertions, isolated environment |
| **Runtime** | Safe logging/metrics/tracing, anomaly detection | Minimal logs, correlation IDs, no leaked sensitive data |
| **Change management** | Comparing build to production, drift tracking | Release ID, approvals, privilege/config changes, owners |

Activities complement one another:

**SAST** establishes relations in code; **SCA/SBOM** inspects components; **config/IaC review** checks intended deployment; **runtime verification** observes the running system; **threat modeling** ties them to concrete risk questions.

### Difference Between "Scanning IaC" and "Measuring Reality"

A Kubernetes manifest may declare a network policy, yet not be applied to the right namespace or be overridden by other infrastructure. Likewise, a committed config file does not prove that exact file is loaded in production. Therefore **reconcile desired state with effective state** for critical properties.

## 17. End-to-End Example: A Customer-Data Export Endpoint

Suppose a service receives `customerId` over HTTP and queries the DB before writing a report to a file. State the properties:

> "A user may read/export only data belonging to customers they are authorized for; the report path must not escape the storage area; input data must not become SQL syntax."

These three properties **differ**:

1. **SQL syntax safety** — bind parameters, no raw string concatenation.
2. **Authorization/tenant isolation** — requested customer belongs to the logged-in user's permissions.
3. **Filesystem containment and write rights** — write target stays inside allowed region, handling symlinks and right runtime privileges.

Partial code:

```java
final class ExportRequest {
    final String customerId;
    final String outputName;

    ExportRequest(String customerId, String outputName) {
        this.customerId = customerId;
        this.outputName = outputName;
    }
}

final class RequestChecks {
    static boolean hasFields(ExportRequest request) {
        return request != null
            && request.customerId != null
            && request.outputName != null;
    }
}
```

`hasFields` confirms only **field presence**. It **does not**:

- prove `customerId` belongs to the authenticated user;
- prove `outputName` stays within the allowed directory;
- make strings safe for SQL concatenation;
- prove the user's roles/claims are genuine.

### Layered Verification Path

```text
HTTP request (customerId, outputName)
       |
       v
Gateway: identity and forwarding?
       |
       v
Application: validation, authorization?
       |
       +--> JDBC PreparedStatement
       |       |
       |       v
       |   DB principal / tenant policy
       |
       +--> outputName -> Path
               |
               v
         volume / mount / permissions

Also: runtime dependencies, feature flags,
      audit/logging, error handling.
```

A scanner detecting `PreparedStatement` can clear **only one SQL injection risk class** if modeled accurately. It does not "certify" the endpoint obeys all three properties.

### Verification Checklist for the Case Study

| Property | Code question | Off-code evidence |
|---|---|---|
| SQL syntax | Are parameters bound in the right spots? | Runtime driver and real query path |
| Authorization | Is `customerId` checked against verified identity? | Gateway/identity provider config, tenant model |
| Filesystem | Are paths checked and writes handled safely? | Real symlinks/mounts/permissions |
| Dependencies | Which parsers/drivers/gateway clients are used? | Runtime SBOM, update policy |
| Logging | Are `customerId` or sensitive contents logged? | Log config, log read access, retention |
| Coverage | Which endpoints entered the call graph? | Route table, feature flags, deployment profile |

A sound analysis order is **define properties → identify source-to-sink paths → list assumptions → collect supplementary evidence → conclude within scope**.

## 18. How to Triage a Finding When Code and Deployment Disagree

Suppose a scanner reports:

```text
Rule: USER_CONTROLLED_URL_TO_NETWORK
Location: RemoteFetcher.fetch(String)
Path: request.url -> URI.create -> HttpClient.send
Severity: review required
```

This is an **illustrative report**, not output from a specific tool. Workflow:

1. **Identify rule:** does it flag only user-controlled URLs reaching a sink, or claim exploitable SSRF?
2. **Verify source:** can users enter URLs, or only signed/internally generated values?
3. **Trace real path:** does any controller, queue, callback, or branch invoke `fetch`?
4. **Check transforms:** URI parsing, allowlists, redirects, DNS, proxy config, and other limits.
5. **Match runtime artifacts:** same JDK, HTTP client, and dependency versions?
6. **Check topology:** how is egress locked down; are there outbound proxies, metadata services, or sensitive internal networks?
7. **Controlled testing:** use team-controlled test endpoints; never target unauthorized third-party services/addresses.
8. **Assess risk:** is the source-to-sink path valid, can it reach out-of-policy targets, what privileges/impacts apply?
9. **Plan remediation:** enforce allowed destinations, handle redirects/DNS, network policies; assign owners per layer.
10. **Record status:** confirmed, possible, false positive per **rule definition**, or insufficient evidence.

### What Must the Report Record?

```text
Finding ID/rule:
Property to prove:
Commit/source + binary artifact:
Entry point and data origin:
Data path source -> sink:
Branches/paths/validation:
Classpath/dependency summary:
Runtime config/profiles/feature flags:
Gateway/proxy/trust boundary:
Network/IAM/DB/filesystem constraints:
Reproduction conditions in authorized environment:
Observed results / verification limits:
Classification and rationale:
Remediation + owner:
Regression test / IaC/config guard:
```

**Never include live secrets, tokens, passwords, PII payloads, or sensitive internal details** in public reports. Use placeholders, build identifiers, and sanitized evidence.

## 19. Self-Check Exercises

Distinguish **code evidence** from **deployment evidence**. When a question lacks sufficient facts, a good answer **identifies the missing facts** rather than guessing.

### Exercise A — Unchanged Source, Changed Feature Flag

A branch processing `rawUrl` runs only when `enableFetch=true`. The IDE scans with default `false`, while production sets `true`. Why can relying on local defaults to prune the branch cause a false negative?

### Exercise B — `PreparedStatement` and Authorization

An endpoint uses `PreparedStatement` properly to look up a customer by `customerId`. User A can pass customer B's ID and retrieve data if the service omits permission checks. Is this still SQL injection? Which layer does the issue belong to?

### Exercise C — Function Name `sanitize`

A library provides `sanitize(String)` that only escapes HTML. A caller concatenates its result into an SQL query. Can the data be marked "safe" for the SQL sink solely from the function name?

### Exercise D — Different Runtime Dependency

A module is scanned against library version X, while the runtime artifact loads version Y with different behavior. What must be checked before relying on the analyzer's conclusion?

### Exercise E — Forwarded Headers

Code reads `X-Forwarded-For` and grants admin rights when seeing `127.0.0.1`. If the app receives direct internet traffic, where is the risk? If it sits strictly behind a trusted proxy, what else must be verified?

### Exercise F — `Path.normalize`

`root.resolve(name).normalize()` is used before writing a file. Is it enough to ensure every written file stays within `root`? Name at least two missing factors.

### Exercise G — SSRF and Network Egress

SAST finds a user-entered URL reaching `HttpClient.send`. Production network policy blocks internal ranges. Can the source-to-sink path itself be dismissed as a false positive? Which conclusions must be distinguished?

### Exercise H — HTTPS

Source code contains `URI.create("https://...")`. Can we infer that deployment TLS config, truststores, and TLS termination are all safe?

### Exercise I — SCA and Reachability

A dependency has a vulnerability advisory, yet reachability scanning finds no call to the affected API. Can the finding be closed without checking runtime versions/configs/plugins?

### Exercise J — Serialization

An application uses `ObjectInputStream.readObject` on external data. Which runtime-dependent facts affect risk assessment?

### Exercise K — CORS

An API team believes strict CORS configuration prevents all unauthorized HTTP calls. Is that claim accurate? Why?

### Exercise L — Measuring CI Results

CI runs SAST and SCA with zero new alerts. Can we write "production is free of vulnerabilities"? What is a more accurate statement?

### Exercise M — Second-Order Data Flow

A program previously stored an HTTP string into a database. A later worker reads that string and uses it as a file path. If a scanner treats all DB-read data as trusted, what is the risk?

### Exercise N — Reviewing Deployment Changes

Without changing source code, a team updates network policy so a container can reach a new subnet. Why must previous SSRF impact conclusions be revisited?

### Answers and Explanations

| Exercise | Answer |
|---|---|
| **A** | Analysis **excluded the real production path** by using the wrong configuration. If the enabled branch reaches a dangerous sink, that can be a false negative. Analyze with deployed artifact config `K`. |
| **B** | **Not necessarily SQL injection** if values are safely bound. It is an **authorization/IDOR or object-level access-control flaw**, depending on spec. |
| **C** | **No**. HTML escaping does not prove SQL syntax safety; proper parameter binding and accurate sink models are required. |
| **D** | Inspect deployed artifacts, dependency tree/runtime classpath, real version, whether APIs/summaries changed, and which environment loads the library. |
| **E** | Clients can **spoof the header**, making admin decisions untrustworthy. With a proxy, verify trusted proxies, header overwrite/stripping, zero bypasses, and independent authorization. |
| **F** | **No**. Check containment and account for symlinks, TOCTOU, and filesystem/mount permissions; pure normalization does not solve all of these. |
| **G** | **Not automatically**. The URL-to-sink flow may still be true; egress policy reduces **reachability/impact** in that environment. Check the exact rule definition. |
| **H** | **No**. An HTTPS scheme does not prove truststores, peer validation, proxy/TLS termination, or effective config. |
| **I** | **Should not** rely solely on "no call found." Check runtime version, loading mechanisms, entry points, config, reachability assumptions, and advisory scope. |
| **J** | Classpath/deserialization hooks, serialization filters, stream contents, dependency versions, runtime resources/privileges, and real caller paths. |
| **K** | **Wrong**. CORS mainly governs whether browsers allow cross-origin scripts to read responses; it does not replace authentication/authorization or appropriate CSRF protection. |
| **L** | **No**. Say "no new findings under the rules, artifacts, config, and scope of this SAST/SCA run"; production status needs separate verification. |
| **M** | Potential **false negative**: stored untrusted data re-emerges at a sink across multiple steps (*second-order flow*). |
| **N** | The new subnet expands **reachable targets** from the workload. The same SSRF code may now carry higher impact; revisit deployment models and tests/policies. |

## 20. Summary Checklist

Before closing a security finding involving untrusted data, ask:

1. **What is the exact property?** SQL syntax safety, authorization, filesystem containment, SSRF, deserialization, secret exposure, or another security contract?
2. **Which sources and sinks did the tool recognize?** Does that include data from DB, cache, files, queues, callbacks, and config?
3. **Is the path feasible under deployment config?** Were feature flags, profiles, environment variables, and override precedence checked?
4. **Does scanned code match the executed artifact?** JARs, classpath, shaded/plugin/native dependencies, JDK, and binary digests.
5. **Do library summaries match version/semantics?** "sanitize" and "safe" are just names unless contracts are known.
6. **Are entry points and trust boundaries complete?** Proxies, frameworks, bypasses, message consumers, and service-to-service calls.
7. **How do networking/privileges shape impact?** Egress, ingress, DB privileges, IAM, filesystem, and secret scopes.
8. **Is one check being mistaken for whole-system proof?** SAST, SCA, SBOM, IaC scans, runtime tests, and threat models complement one another.
9. **Is there evidence of actual deployment state?** Effective config, image digests, applied manifests, connectivity paths, and matching environment tests.
10. **Does the finding describe a risk, a feasible path, or a reproduced bug?** Never conflate evidence levels.
11. **Were false positives/negatives classified per rule definition?** Impact-reducing mitigations do not necessarily erase source-to-sink code flows.
12. **Is there a plan to prevent recurrence?** Tests, policy-as-code, dependency updates, config validation, secret management, and drift monitoring.

**Remember:** Java code analysis clarifies **data paths, branch conditions, side effects, and dangerous usage points**; yet the reliability of security conclusions also depends on **loaded configuration, actual dependencies, runtime privileges, and deployment connectivity**. To separate false alerts from real risks, connect **source/bytecode evidence** with **artifacts, configuration, and environment**, document unverified assumptions, and test the exact property you aim to protect. No single isolated code scan replaces verifying the running system as a whole.
