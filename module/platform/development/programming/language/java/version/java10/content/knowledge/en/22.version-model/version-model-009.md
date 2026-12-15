# Distinguishing Java Version Ordering from Feature Availability

**Topic:** Version Model — Java 10 and later.

A Java version that is **newer** under `Runtime.Version.compareTo(...)` does not automatically guarantee that every feature a program expects **exists, is enabled, is accessible, and works**. These are two completely different questions:

1. **Version ordering:** How do two releases order before/after one another under a version-numbering rule? For instance, between `10.0.2` and `10.0.10`, which is newer; how do `21-ea` and `21` compare?
2. **Actual availability:** In the **currently running environment**, is an API, module, language feature, or application capability present and **usable under the required conditions**?

Java has had the `Runtime.Version` class since Java 9; Java 10 revised the version model around **`FEATURE.INTERIM.UPDATE.PATCH`** and added the accessors `feature()`, `interim()`, `update()`, and `patch()`. Those APIs remain current, whereas `major()`, `minor()`, and `security()` were **deprecated in Java 10**; use the new names. Crucially, **`FEATURE` in the version number is a release counter**, **not an inventory of that Java release's capabilities**.

This lesson explains how to sort versions properly, when to use `feature()` as a compatibility condition, when to probe real APIs/modules/methods, the difference between **compile time** and **runtime**, and how to design fallbacks. Five pure Java programs were compiled with `javac --release 10` and verified by running them; an additional snippet using a Java 11 API was intentionally compiled with `--release 10` to confirm the expected compile error.

## 1. Two questions that must be kept separate

Suppose an application needs to call a capability named `Feature X`:

~~~text
Question A — VERSION ORDERING
Is the running Java 17.0.12 or 21.0.2?
Is it >= a specified version milestone?

Question B — FEATURE AVAILABILITY
Is Feature X actually in the runtime image?
Are the class/method/module accessible?
Have the necessary flags been enabled?
Are the required dependencies/providers/platform present?
Was the code compiled against the right API version?
~~~

A single `Runtime.version().feature() >= 11` check answers only **part of Question A**. It does not check whether the class the program needs is present in a `jlink`-trimmed runtime, whether the module has been resolved, whether third-party libraries are installed, or whether runtime configuration enables the feature.

### Comparison table

| Concept | How to check | Permitted conclusion |
| --- | --- | --- |
| **Running version** | `Runtime.version()` | Identifies the declared Java runtime |
| **Order of two Java versions** | `Runtime.Version.compareTo(...)` | Which version orders before/after per the class contract |
| **Feature release count** | `Runtime.version().feature()` | Gives the feature-release number, e.g., 17 or 21 |
| **Java SE API supported at compile time** | `javac --release N` | Enforces syntax, bytecode target, and public APIs for release N |
| **Whether a module is in the runtime image** | `ModuleFinder.ofSystem().find(name)` | The system module exists in this image |
| **Whether a module is resolved in the boot layer** | `ModuleLayer.boot().findModule(name)` | The module is present in the boot layer |
| **Whether a class/method can be found** | `Class.forName` or reflection | Verifies the class/method under the current class loader; **does not guarantee all calls succeed** |
| **Whether a feature works for business logic?** | Capability probe + config + behavioral test + integration testing | Conclude only within the scope of verified conditions |

**Do not replace a specific capability check with a `java.version` string comparison.** Version comparisons have valid uses, but you must be clear about which question they answer.

## 2. The Java version model from Java 10 still applies today

Java 10 started the time-based release model. `Runtime.Version` models a version number as:

~~~text
$FEATURE.$INTERIM.$UPDATE.$PATCH
~~~

Meaning of the components:

- **`FEATURE`:** feature-release version counter, incremented on the release cycle, **not a count of features**; a feature release may add features, alter behavior, or remove APIs per published policy.
- **`INTERIM`:** reserved for interim releases with compatible fixes/enhancements, not a feature release.
- **`UPDATE`:** update release fixing bugs, security issues, or regressions within the same feature-release line.
- **`PATCH`:** emergency patch for a critical issue.
- Beyond these four components, an implementation may include additional components; a version string may also carry **pre-release**, **build number**, and **optional build information**.

Never write `Runtime.Version.major()`, `minor()`, or `security()` in new code: those are legacy names deprecated in Java 10. Use `feature()`, `interim()`, `update()`, and `patch()`.

Example for `17.0.12+7`:

| API | Result | Meaning |
| --- | --- | --- |
| `feature()` | 17 | Feature-release counter |
| `interim()` | 0 | Interim counter |
| `update()` | 12 | Update counter |
| `patch()` | 0 | No non-zero patch element |
| `build()` | `Optional.of(7)` | Build number |
| `version()` | `[17, 0, 12]` | List of numeric components; trailing zeros are not appended |
| `pre()` | `Optional.empty()` | Not a pre-release per the parsed string |

Trailing `0` counters need not appear in the string form. For example, `17.0.12` has `patch() == 0` without needing to write `17.0.12.0`. When parsing, follow **`Runtime.Version` syntax** and do not assume arbitrary product-label strings or JAR filenames are valid Java versions.

### `Runtime.Version` describes a version, not a feature catalog

`Runtime.Version` is a **value-based class**: do not use `==` to compare identity between instances, synchronize on these objects, or rely on identity hash codes. Compare contents with `equals`/`compareTo`. It models **version ordering and metadata**, without querying installed APIs.

`Runtime.version()` returns the version of the **Java runtime executing the current process**. If the program runs in a container or custom runtime image, that is the runtime inside the container/image, not a JDK installed in another terminal or the Java version your IDE uses to build.

## 3. Version comparison must use numeric components, not lexicographical order

A common bug:

~~~java
// WRONG if using String to compare version order:
boolean newer = "10.0.2".compareTo("10.0.10") > 0;
~~~

This is an illustrative snippet inside a method. `String.compareTo` performs **character-by-character lexicographical comparison**, so it thinks `"10.0.2"` is greater than `"10.0.10"` because `'2'` > `'1'`. Yet `2 < 10` in the update component.

Correct for Java versions:

~~~java
Runtime.Version oldVersion = Runtime.Version.parse("10.0.2");
Runtime.Version newVersion = Runtime.Version.parse("10.0.10");

boolean correct = oldVersion.compareTo(newVersion) < 0; // true
~~~

`Runtime.Version.compareTo` compares version components **numerically**, then evaluates pre-release, build, and optional information per the class contract.

### Metadata ordering must also be understood accurately

General ordering rules of `Runtime.Version.compareTo`:

1. Numeric version sequences are checked first, component by component numerically.
2. When numeric sequences match, a **pre-release** (e.g., `21-ea`) sorts **before** a version without pre-release (e.g., `21`).
3. When earlier parts match, **build number** also participates in comparison, such as `21+1 < 21+2`.
4. **Optional build information** participates in standard `compareTo`, but can be **ignored** using `compareToIgnoreOptional`.
5. Pair `equals` with `compareTo`; pair `equalsIgnoreOptional` with `compareToIgnoreOptional` when intentionally ignoring the optional field.

**A higher build number is not proof that features are more ready.** It merely orders later under comparison rules. Likewise, `21-ea` has `feature() == 21` yet is **early access**, and should not be assumed to share the stability/deployment policy of final `21`.

### Runnable program 1 — Comparing version order properly

Save **`VersionOrderingDemo.java`**:

~~~java
public class VersionOrderingDemo {
    public static void main(String[] args) {
        Runtime.Version a = Runtime.Version.parse("10.0.2");
        Runtime.Version b = Runtime.Version.parse("10.0.10");
        System.out.println("numeric-order=" + (a.compareTo(b) < 0));
        System.out.println("lexical-wrong=" +
                ("10.0.2".compareTo("10.0.10") > 0));

        Runtime.Version early = Runtime.Version.parse("21-ea");
        Runtime.Version finalRelease = Runtime.Version.parse("21");
        System.out.println("early-before-final=" +
                (early.compareTo(finalRelease) < 0));

        Runtime.Version build1 = Runtime.Version.parse("21+1");
        Runtime.Version build2 = Runtime.Version.parse("21+2");
        System.out.println("build-order=" +
                (build1.compareTo(build2) < 0));
        System.out.println("same-feature=" +
                (build1.feature() == build2.feature()));

        Runtime.Version optionalA =
                Runtime.Version.parse("17.0.2+8-alpha");
        Runtime.Version optionalB =
                Runtime.Version.parse("17.0.2+8-beta");
        System.out.println("compare-optional=" +
                (optionalA.compareTo(optionalB) < 0));
        System.out.println("ignore-optional=" +
                (optionalA.compareToIgnoreOptional(optionalB) == 0));
        System.out.println("equals-optional=" +
                optionalA.equals(optionalB));
        System.out.println("equals-ignore-optional=" +
                optionalA.equalsIgnoreOptional(optionalB));
    }
}
~~~

Run with a JDK supporting `--release 10`:

~~~bash
javac --release 10 VersionOrderingDemo.java
java VersionOrderingDemo
~~~

**Exact stdout:**

~~~text
numeric-order=true
lexical-wrong=true
early-before-final=true
build-order=true
same-feature=true
compare-optional=true
ignore-optional=true
equals-optional=false
equals-ignore-optional=true
~~~

Key results:

- `numeric-order=true` while `lexical-wrong=true`: direct string comparison gives **the opposite conclusion** of numeric versioning.
- `early-before-final=true`: for matching version numbers, pre-release sorts before the final release.
- `build-order=true` while `same-feature=true`: build order can differ while the feature-release counter **does not change**.
- `compare-optional=true` differs from `ignore-optional=true`: you must specify whether the application **considers** optional build metadata.
- `equals-optional=false` while `equals-ignore-optional=true`: do not use `equals` in one place and optional-ignoring logic in another, as that creates inconsistent criteria.

If an application wants to compare strictly **feature-release numbers**, `a.feature() >= b.feature()` can be more appropriate than `a.compareTo(b) >= 0`. For example, `21+1` and `21+2` share **the same feature level** even though `compareTo` orders them differently.

## 4. Reading components via the Java 10 API rather than guessing from `java.version`

Two types of questions:

- "Which feature release is the running runtime?" → `Runtime.version().feature()`.
- "Which update/build/pre-release does this version string have?" → `Runtime.Version.parse(...)` followed by the corresponding getters.

Splitting strings manually with `split("\\.")` has many flaws: `-ea`, `+`, and optional metadata sit outside the numeric part, and compatible updates can add extra components. Using Java's purpose-built parser is far clearer.

### Runnable program 2 — Version components

Save **`VersionPartsDemo.java`**:

~~~java
public class VersionPartsDemo {
    public static void main(String[] args) {
        Runtime.Version version =
                Runtime.Version.parse("17.0.12+7");

        System.out.println("feature=" + version.feature());
        System.out.println("interim=" + version.interim());
        System.out.println("update=" + version.update());
        System.out.println("patch=" + version.patch());
        System.out.println("build=" + version.build().orElse(-1));
        System.out.println("elements=" + version.version());
        System.out.println("pre-absent=" + !version.pre().isPresent());

        Runtime.Version early = Runtime.Version.parse("21-ea+5");
        System.out.println("early-pre=" + early.pre().orElse("none"));
        System.out.println("early-build=" + early.build().orElse(-1));
    }
}
~~~

Compile and run:

~~~bash
javac --release 10 VersionPartsDemo.java
java VersionPartsDemo
~~~

**Exact stdout:**

~~~text
feature=17
interim=0
update=12
patch=0
build=7
elements=[17, 0, 12]
pre-absent=true
early-pre=ea
early-build=5
~~~

This snippet illustrates **version structure**, without testing any API availability in the runtime. Having `update() == 12` says nothing directly about "feature X is enabled"; it merely describes a numeric component.

### Avoid APIs deprecated in Java 10

~~~java
int release = Runtime.version().feature(); // recommended
// int legacy = Runtime.version().major(); // deprecated in Java 10
~~~

This snippet sits inside a method; the second line is **commented out** to avoid deprecated APIs in new code. Reason for renaming: the first position is a **feature release** counter and should not be interpreted via old `major/minor/security` labels.

## 5. Version ordering does not prove feature availability

A version comparison establishes only that **the reported runtime is version N or higher**. For a feature to work, several conditions usually must hold simultaneously:

| Required condition | Example | How to verify in practice |
| --- | --- | --- |
| **Java/API milestone** | Standard API introduced in Java 11 | Check Javadoc/JEP; check `feature` level if needed |
| **Compile environment** | Code uses Java 11 API while targeting Java 10 | Compile with `javac --release 10` to catch it |
| **Runtime image** | Module `java.net.http` may be omitted from a custom image | Use `ModuleFinder.ofSystem()` or inspect image configuration |
| **Resolved module** | Module exists in image yet is not in boot layer | `ModuleLayer.boot().findModule(...)` or appropriate resolution mechanism |
| **Class/method present** | `String.isBlank()` from Java 11 | Reflection, check Javadoc, and exercise required behavior |
| **Config/flags** | A preview feature or functionality disabled by an admin | Check enablement mode, startup flags, and policy |
| **External dependencies** | JDBC driver, provider, native library, server | Check provider/dependency and run real tests |
| **OS/architecture** | Native feature or platform-linked library | Check OS/arch/runtime library and deployment environment |
| **Product contract** | Application feature flag turned off | Check business config, permissions, rollout |
| **Compatibility/security level** | A bug fix or CVE patch | Check build, vendor advisory, and verify the patch |

**`>=` version is only one piece of data, not a sufficient condition.** In many cases, applications should prefer **probing the actual API/capability needed** or declaring **minimum runtime requirements** in builds and deployments rather than scattering version-check branches.

### Example: standard API vs. optional capability

`java.net.http.HttpClient` became a standard API in module `java.net.http` in Java 11 (JEP 321). A full, normally configured newer JDK runtime provides this API; however, on a custom runtime image stripped down to required modules, you must not read `feature` and conclude the module **is guaranteed to be present and resolved**.

Similarly, `String.isBlank()` arrived in Java 11. If source code **must compile targeting Java 10**, it **cannot directly call Java 11 APIs** even inside an `if (Runtime.version().feature() >= 11)` branch; the compiler still checks every method call written in source.

## 6. Compile time differs from runtime

When building on a newer JDK while wanting the application to run on Java 10, use:

~~~bash
javac --release 10 MyApp.java
~~~

`--release 10` (on JDKs still supporting that target) instructs the compiler to:

1. Check Java syntax against the target version.
2. Emit class files targeting that version.
3. Compile against **public APIs present in the target release**, avoiding accidental use of APIs found only in the build JDK.

`--source 10 --target 10` alone **is not a complete substitute** for `--release 10` in restricting platform APIs to the target release. Use `--release` when consistent checking of Java 10 APIs is required.

**Example intentionally failing compilation with `--release 10`:**

~~~java
public class NewApiCompileFailure {
    public static void main(String[] args) {
        if (Runtime.version().feature() >= 11) {
            System.out.println(" ".isBlank());
        }
    }
}
~~~

This is a **compile-error illustration**, not a runnable Java 10 program. `String.isBlank()` was introduced in **Java 11**. Running:

~~~bash
javac --release 10 NewApiCompileFailure.java
~~~

**Expected result:** `javac` exits with a non-zero exit code and reports it cannot find method `isBlank()` on `String` in the Java 10 API. Testing confirmed the expected error.

**Why doesn't the `if` branch save it?** The compiler must resolve method symbols before the program can ever run. It does not wait for a runtime condition to decide whether to compile that branch.

To support multiple Java releases, better options generally are:

- Maintain **one defined Java baseline** and call only APIs present in that baseline.
- Use baseline-compatible libraries/adapters or a **multi-release JAR** when genuinely needed and properly designed/tested.
- For optional capabilities present only on newer runtimes, use a **reflective adapter** or plugin/service mechanism while weighing maintenance, linking errors, and access rules. Do not make reflection the default for every API.
- If the application truly requires Java 11+, raise the project baseline and verify deployment environments rather than writing version-check branches that mislead users into thinking Java 10 is still supported.

## 7. Checking modules, classes, and methods instead of only the Java number

In the Java 9+ module system, there can be a difference between **a module residing in the runtime image** and **a module present in the boot layer**:

- `ModuleFinder.ofSystem().find("java.net.http")`: searches for the module in **the current runtime image**. A trimmed `jlink` image might omit this module.
- `ModuleLayer.boot().findModule("java.net.http")`: checks whether the module has been **resolved in the boot layer**. When the image contains the module yet it was not resolved into that layer, the two results can differ.
- `Class.forName(name, false, loader)`: attempts to find/load **a class** with the chosen loader without immediately initializing it (`initialize=false`). It does not guarantee every method is callable, providers are loaded, or configuration is valid.
- `Class.getMethod(name, ...)`: can verify a specific **public method signature**. A method's existence is not proof that an entire business feature runs successfully.

### Runnable program 3 — Capability probe using Java 10 APIs

Save **`ApiAvailabilityDemo.java`**:

~~~java
import java.lang.module.ModuleFinder;

public class ApiAvailabilityDemo {
    static boolean visibleClass(String className) {
        try {
            Class.forName(className, false,
                    ClassLoader.getPlatformClassLoader());
            return true;
        } catch (ClassNotFoundException | LinkageError ex) {
            return false;
        }
    }

    static boolean hasPublicMethod(Class<?> owner, String method) {
        try {
            owner.getMethod(method);
            return true;
        } catch (NoSuchMethodException ex) {
            return false;
        }
    }

    public static void main(String[] args) {
        System.out.println("runtime-at-least-10=" +
                (Runtime.version().feature() >= 10));
        System.out.println("http-module-in-image=" +
                ModuleFinder.ofSystem()
                        .find("java.net.http").isPresent());
        System.out.println("http-module-in-boot-layer=" +
                ModuleLayer.boot()
                        .findModule("java.net.http").isPresent());
        System.out.println("http-api-class-visible=" +
                visibleClass("java.net.http.HttpClient"));
        System.out.println("string-isBlank-method=" +
                hasPublicMethod(String.class, "isBlank"));
        System.out.println("invented-class-visible=" +
                visibleClass("java.example.NoSuchCapability"));
    }
}
~~~

Compile against the **Java 10 API** and run on the test JDK (JDK 24.0.2):

~~~bash
javac --release 10 ApiAvailabilityDemo.java
java ApiAvailabilityDemo
~~~

**Exact stdout in the test environment:**

~~~text
runtime-at-least-10=true
http-module-in-image=true
http-module-in-boot-layer=true
http-api-class-visible=true
string-isBlank-method=true
invented-class-visible=false
~~~

What the program proves:

1. The code **compiles under Java 10** because it directly uses only `ModuleFinder`, `ModuleLayer`, reflection, and `Runtime.Version.feature()` already in the target API; it does not directly reference `java.net.http.HttpClient` as a type or call `String.isBlank()` at compile time.
2. On a full JDK 24 runtime, module `java.net.http` is detected in both the image and boot layer, the class is visible through the platform class loader, and `isBlank` is found via reflection.
3. On a Java 10 runtime, checks for Java 11 APIs can return false; on a newer custom runtime with trimmed modules, `in-image`/`in-boot-layer` can also differ. **Do not copy JDK 24 stdout verbatim as a universal prediction for every runtime.**
4. A nonexistent class name is handled as an unavailable capability in that specific probe.
5. `Class.forName` with `initialize=false` does not turn class existence into a guarantee that methods can be called successfully.

**Intentional limitation of the demo:** reflection and class-loader checks do not prove that access permissions, third-party dependencies, security restrictions, or feature configuration are satisfied. For a real business API, exercise the required path in integration tests and handle errors properly. Never catch `Throwable` indiscriminately and silently assume fallback is safe; serious errors may need to fail rather than be hidden.

## 8. Dual-condition model: version milestone + capability + configuration

A capability may have a **minimum version milestone**, yet should be enabled only when independent conditions all hold:

~~~text
CAN_USE_FEATURE =
    runtime_feature_release >= minimum_release
    AND required_API_or_provider_present
    AND feature_enabled_by_configuration
    AND permission_and_platform_requirements_met
~~~

This is an **illustrative logic model**, not a built-in API signature. Real applications may require more conditions. Notably, a product's **feature flag** has nothing to do with the `Runtime.Version.feature()` counter despite sharing the word "feature."

### Runnable program 4 — Proving "newer" is still insufficient

Save **`FeatureDecisionDemo.java`**:

~~~java
public class FeatureDecisionDemo {
    static boolean canUse(Runtime.Version runtime,
                          int minimumFeature,
                          boolean apiPresent,
                          boolean enabled) {
        return runtime.feature() >= minimumFeature
                && apiPresent && enabled;
    }

    public static void main(String[] args) {
        Runtime.Version newer = Runtime.Version.parse("25");
        Runtime.Version older = Runtime.Version.parse("10");

        System.out.println("newer-but-api-missing=" +
                canUse(newer, 11, false, true));
        System.out.println("newer-but-disabled=" +
                canUse(newer, 11, true, false));
        System.out.println("older-than-minimum=" +
                canUse(older, 11, true, true));
        System.out.println("all-conditions-met=" +
                canUse(newer, 11, true, true));
    }
}
~~~

Run:

~~~bash
javac --release 10 FeatureDecisionDemo.java
java FeatureDecisionDemo
~~~

**Exact stdout:**

~~~text
newer-but-api-missing=false
newer-but-disabled=false
older-than-minimum=false
all-conditions-met=true
~~~

**Limitation of the example:** `25` and `10` are **simulated versions via `parse`**, not claims about the actual JDK on the machine. `apiPresent` and `enabled` are passed in to represent independent capability/configuration checks. This is a **policy-testing model**: proving logically that even a sufficiently new version number **cannot rescue** a missing API or a disabled feature.

In real applications, `apiPresent` should not be a developer-guessed boolean. Wire it to designed API/module/provider detection; `enabled` should come from authoritative configuration/feature flags. Test separately for **high version with missing API**, **API present with flag disabled**, and **low version with flag enabled** to prevent false positives.

## 9. When is checking `feature()` alone appropriate?

Version checks **are not wrong**; they are wrong when treated as **complete proof** of every feature's usability. Appropriate cases:

- **Fail fast on minimum JDK:** a program/installer requires a clearly defined minimum feature release, checks it, and reports "Java runtime is too old."
- **Telemetry/diagnostics:** recording feature release, vendor, and runtime build for troubleshooting alongside module and config data.
- **Selecting a tested compatibility path:** a code branch using only APIs in the compile baseline, or adapters packaged for the exact execution environment.
- **Parsing/comparing Java versions:** sorting lists of `Runtime.Version` accurately by numeric components, pre-release, and build.

### Runnable program 5 — Properly scoped guard

Save **`VersionGateDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.List;

public class VersionGateDemo {
    static boolean supportsGeneralApi(int minimumFeature) {
        return Runtime.version().feature() >= minimumFeature;
    }

    public static void main(String[] args) {
        Runtime.Version now = Runtime.version();

        System.out.println("runtime-version-parses=" +
                Runtime.Version.parse(now.toString()).equals(now));
        System.out.println("feature-at-least-10=" +
                supportsGeneralApi(10));

        List<String> values = new ArrayList<>();
        values.add("java");
        System.out.println("fallback-result=" + values.get(0));

        System.out.println("min-1000=" +
                supportsGeneralApi(1000));
    }
}
~~~

Run:

~~~bash
javac --release 10 VersionGateDemo.java
java VersionGateDemo
~~~

**Exact stdout in the JDK 24.0.2 environment:**

~~~text
runtime-version-parses=true
feature-at-least-10=true
fallback-result=java
min-1000=false
~~~

`supportsGeneralApi` has a descriptive name, yet its actual check **reflects only the feature-release number condition**. Never treat the method's name or a `true` return as a guarantee that an API is present; if needed, choose a clearer name such as `runtimeFeatureAtLeast(...)`. In the example, `ArrayList` behavior is long-standing fallback logic independent of any newer Java API.

`min-1000=false` simply uses a high hypothetical milestone to show the guard works on the test JDK, **not a claim that Java will never reach version 1000**.

## 10. Reasons a high version can still lack a capability

### A. Stripped-down runtime image

`jlink` can produce a runtime containing only required modules. Two images on the same feature release may have different module sets, causing `ModuleFinder.ofSystem().find("...")` to return different answers. When writing module-aware apps, verify both image presence and layer resolution.

### B. Preview/incubating/experimental features

Some language features or APIs in modern Java releases may be in **preview/incubator** status for a given release and require flags such as `--enable-preview`, special modules, or specific build/runtime policies. **`feature() >= N` does not automatically enable preview** and does not promise experimental API names/schemas stay unchanged across releases.

Consult the **specific feature's JEP**, its final/preview/incubating status in the target release, compiler/runtime flags, and test on that version. Do not take a Java milestone and assume every preview feature from that version is a stable API today.

### C. Different runtime and compile targets

An application built on JDK 24 with `--release 10` may directly use only Java 10 APIs in source. To use Java 11+ APIs, raise the baseline or design a tested optional adapter instead of wrapping uncompilable calls in `if (feature >= 11)`.

Conversely, source compiling cleanly for `--release 10` **does not prove** a given Java 10 runtime has all dependencies, optional modules, or vendor settings the app requires. Those are two separate checks.

### D. Configured or permission-gated features

Capabilities tied to backends, licenses, feature flags, user permissions, or networking can be disabled entirely independently of the JDK. The runtime version serves only platform compatibility tracking, not entitlement verification.

### E. Changed APIs, bug fixes, or backports

Newer releases may remove old features or change behavior under Java's evolution policies; updates/vendors may also backport fixes into older supported lines. Thus:

- "Newer Java" does not mean **all older APIs remain intact**, especially internal, experimental, or removed APIs.
- "Higher update number" does not automatically prove **a specific CVE is patched**; check security advisories and actual build/vendor.
- Do not use `Runtime.Version.compareTo` to compare third-party dependencies like `lib-x 2.5.1` against `lib-y 4.0` or apply Java rules to other SemVer systems. Each version system has its own policy.

## 11. `compareTo` and `compareToIgnoreOptional` are not feature detection

This is a subtle source of confusion in upgrade tooling:

~~~java
Runtime.Version a = Runtime.Version.parse("17.0.2+8-alpha");
Runtime.Version b = Runtime.Version.parse("17.0.2+8-beta");

boolean fullOrder = a.compareTo(b) < 0;           // true
boolean sameWithoutOpt = a.equalsIgnoreOptional(b); // true
~~~

These two lines are an illustrative snippet inside a method. **Both** still share `feature() == 17`, `update() == 2`, and `build() == 8`. The difference lies in **optional build metadata** included in comparison rules, not a promise that one build has extra APIs, providers, or business features.

Notes:

- `compareToIgnoreOptional` ignores only **the optional field**; it does **not** ignore version numbers, pre-release, or build number.
- `equalsIgnoreOptional` is the matching equality check when intentionally ignoring optional; `equals` still distinguishes the two full versions.
- To check "reached feature release N," use `feature()` or proper minimum-release logic, not a `"17"` substring check.
- To check "has security patch X," verify exact release notes and vendor/build advisories rather than merely ordering versions.
- To check "has module Y installed," query the module/image/loader rather than using `compareToIgnoreOptional` as a proxy.

## 12. Notes on designing compatibility and fallback

A solid compatibility strategy should be clearer than a chain of version-based `if` conditions:

1. **Declare the minimum runtime** in product docs, build pipelines, and deployment images.
2. **Use `--release` when building for older runtimes** and ensure CI actually runs on the minimum runtime.
3. **Identify required vs. optional APIs/modules**; if required ones are missing, fail fast with a clear message.
4. **Isolate optional branches into separate adapters** if supporting multiple JDKs; the shared baseline compilation must not accidentally reference newer APIs.
5. **Probe specific capabilities** with the proper mechanism: module, class, method, provider, config, or behavior; do not use one generic check to infer all of them.
6. **Do not swallow all exceptions when probing capabilities**. Certain config/linking errors should be reported as deployment failures rather than silently triggering a semantically different fallback.
7. **Specify fallback contracts**: is the fallback semantically exact, or an acceptable degradation? For example, `String.trim()` and `String.isBlank()` do not have identical Unicode whitespace checks.
8. **Test both branches** across supported runtimes and configurations, not just on a developer laptop running a newer JDK.
9. **Track preview/incubator status separately** from stable standard APIs; never describe an experimental technology as guaranteed across every newer Java release.
10. **Log version and capability separately**: logging runtime version, vendor, module/flags, and environment conditions helps pinpoint root causes.

### Common design questions

| Question | Appropriate decision approach |
| --- | --- |
| "Does the program require at least Java 17?" | Declare runtime requirement and check `Runtime.version().feature()` if failing fast |
| "Does the current image contain `java.net.http`?" | `ModuleFinder.ofSystem().find("java.net.http")`, then check resolution/access |
| "Is `String.isBlank` visible?" | Reflection or compile directly with a Java 11+ baseline |
| "Can Java 10 source directly call an API added in Java 11?" | Not directly under `javac --release 10`; see the negative test |
| "Is a JDBC library provider installed?" | Check `ServiceLoader`/actual driver and test creating a connection in test env |
| "Is the feature disabled by an administrator?" | Check config/feature flag; runtime version is irrelevant |
| "Which of two JDK 21 builds is newer?" | `Runtime.Version.compareTo` per contract; understand pre/build/optional |
| "Does JDK 21 guarantee a specific CVE is patched?" | Do not infer from `feature() == 21`; consult relevant advisory/vendor/build |
| "Can all APIs from earlier releases be used?" | Do not assume; verify API status/compatibility and run tests |

## 13. Common misconceptions and errors

| Misconception | Why it is incorrect | Remedy |
| --- | --- | --- |
| "`feature() == 21` means the runtime has every Java 21 feature in all configs" | Preview/flags, module images, and providers can differ | Check JEP/API, probe capability and config |
| "`compareTo` returning positive means feature X is supported" | Compares version metadata, does not test X | Write an appropriate capability probe |
| "`10.0.2` is greater than `10.0.10` because string comparison says so" | Lexicographical order is not numeric order | Use `Runtime.Version.compareTo` |
| "`21-ea` is completely equivalent to `21` because feature matches" | Pre-release has a different status than final | Check `pre()` and supported release conditions |
| "Higher build number means more APIs" | Build is only a release-ordering component | Check specific API/documentation |
| "`compareToIgnoreOptional` ignores all metadata" | Ignores only optional build information | Remember pre/build are still compared |
| "`Runtime.Version.major()` is still an API so keep using it" | Deprecated since Java 10 | Use `feature()` |
| "`if (feature >= 11)` lets Java 10 source call `String.isBlank()`" | Compiler resolves symbols before runtime | `--release 10`, adapter, or raise baseline |
| "Newer JDKs always include every module" | Custom `jlink` images can omit modules | Check whether the module is in the image/layer |
| "`ModuleFinder.ofSystem()` having a module means all its classes work" | Module may be unresolved or inaccessible | Check layer/exports/readability/behavior |
| "Finding a method via reflection guarantees calling it succeeds" | Access rights and runtime conditions still apply | Exercise behavior and handle errors accurately |
| "`--target 10` prevents accidentally using Java 11 APIs" | `--target` mainly controls bytecode, not platform API signatures | Use `--release 10` |
| "Newer Java means CVE X is patched" | Requires specific advisories, update version, and vendor | Verify actual patch |
| "Java version ordering matches all dependency SemVer" | Each versioning system has its own policy | Use ecosystem-appropriate comparators |
| "If a feature fails, always fall back by catching `Throwable`" | Can hide serious errors or alter semantics | Catch exact exceptions; report deploy error or use contracted fallback |

## 14. QA checklist for Java-version-dependent functionality

Before merging changes involving `Runtime.Version` or `Runtime.version()`, check:

1. **What is the purpose of the check?** Release ordering, minimum JDK check, or actual capability detection?
2. **Is `String.compareTo` or manual version-number parsing used anywhere?** If so, consider `Runtime.Version.parse`/`compareTo`.
3. **Are pre-releases and builds handled?** `feature()` cannot fully replace full-version comparison.
4. **Are deprecated `major/minor/security` methods used?** Replace with `feature/interim/update` or `patch`.
5. **Which Java version introduced the APIs used?** Check Javadoc `Since` and JEPs.
6. **Does CI run `javac --release N` where N is the minimum runtime?** Without it, overly new APIs can slip in.
7. **Does source reference new APIs inside an `if` branch?** Compilation must still resolve symbols.
8. **Does the runtime image contain required modules?** Have custom `jlink` images and module resolution been considered?
9. **Is API/module presence enough to treat the feature as ready?** Could permissions, config, or providers still be missing?
10. **Are there tests for runtimes or configs where the feature is unsupported?** Otherwise fallbacks are untrusted.
11. **Is the feature preview/incubator?** If so, have flags, release status, and current limits been identified?
12. **Can feature availability change without changing the Java version?** Feature flags, providers, or environment settings often do this.
13. **Are security patches distinguished from feature releases?** A patch/CVE cannot be inferred from `feature()`.
14. **Are version/build/vendor and capability probe results logged adequately?** Needed for deployment diagnostics.
15. **Is a version comparison being applied outside the Java ecosystem?** Never misuse `Runtime.Version` to compare arbitrary SemVer dependencies.

Testing should cover at least three verification levels: **correct version ordering**, **correct compile environment**, and **correct capability behavior**. A unit test for a comparator alone cannot confirm an application works inside a custom runtime image.

## 15. Self-check questions

1. Does `Runtime.Version.compareTo(...)` answer "which version orders later" or "does API X exist"?
2. Why can `String.compareTo("10.0.10")` on `"10.0.2"` produce the opposite of numeric version order?
3. What are `Runtime.Version.parse("17.0.12+7").feature()` and `update()`, respectively?
4. Should `Runtime.Version.major()` be used in new Java 10+ code?
5. Does `Runtime.Version.parse("21-ea").feature() == 21` prove it is the final stable release?
6. Does `compareToIgnoreOptional` also ignore pre-release and build?
7. Why does `javac --release 10` reject a direct call to `String.isBlank()` even inside `if (feature >= 11)`?
8. Do `ModuleFinder.ofSystem()` and `ModuleLayer.boot()` answer the same question?
9. If the Java feature release is 25 yet a required module was omitted from the runtime image, is the feature guaranteed usable?
10. If a method is found via reflection, why can calling it at runtime still fail?
11. Can `feature()` alone determine whether a specific CVE has been patched?
12. If an application feature flag is turned off, will a newer Java version automatically turn that feature on?
13. How does "runtime is new enough" differ from "source compiles for the minimum runtime"?
14. Should one shared comparator compare Java versions and third-party SemVer library versions?

**Answers:**

1. It answers **version ordering**, not API detection.
2. String compares characters position by position; versions must compare **numeric** components.
3. `feature=17`, `update=12`.
4. No; `major()` is deprecated; use `feature()`.
5. No; `pre()` still holds `ea`, indicating a pre-release.
6. No; it ignores only **optional build information**.
7. The compiler must resolve symbols across all source branches; `isBlank()` is a Java 11 API.
8. No; `ofSystem` searches modules in the runtime image, while `boot` searches modules resolved in the boot layer.
9. No.
10. Access permissions/module resolution, dependencies, flags, providers, or other runtime conditions may be missing.
11. No; exact advisories and build/vendor details are needed.
12. No.
13. One is a runtime version check; the other is an **API and bytecode target** contract at build time.
14. Not automatically; apply each system's own version rules.

## 16. Official references still in force

- **Oracle Javadoc — `Runtime.Version` (Java 10), `feature/interim/update/patch`, `compareTo`, `compareToIgnoreOptional`:** https://docs.oracle.com/javase/10/docs/api/java/lang/Runtime.Version.html
- **Oracle Javadoc — `Runtime.Version` (Java SE 26), current version-ordering contract:** https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Runtime.Version.html
- **Oracle Javadoc — `Runtime.version()`:** https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Runtime.html
- **OpenJDK — JEP 322, Time-Based Release Versioning:** https://openjdk.org/jeps/322
- **Oracle `javac` — `--release` and API/bytecode targets:** https://docs.oracle.com/en/java/javase/26/docs/specs/man/javac.html
- **Oracle Javadoc — `ModuleFinder.ofSystem`:** https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/module/ModuleFinder.html
- **Oracle Javadoc — `ModuleLayer.boot()`:** https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ModuleLayer.html
- **Oracle Javadoc — `Class.forName`:** https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Class.html
- **Oracle Javadoc — `String.isBlank` (since Java 11):** https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/String.html
- **OpenJDK — JEP 321, HTTP Client (Standard), Java 11:** https://openjdk.org/jeps/321
- **OpenJDK — JEP 282, jlink: The Java Linker:** https://openjdk.org/jeps/282

**Remember:** `Runtime.Version` helps **read and order Java versions**; `feature()` is **the feature-release number**, not proof that all APIs or features are ready. Compare versions numerically, compile against the **minimum runtime** with `--release`, and when a capability may be absent, inspect **the module, class, method, configuration, and required behavior** in the real environment. A "newer" JDK is only one compatibility condition, never an absolute guarantee of capability.
