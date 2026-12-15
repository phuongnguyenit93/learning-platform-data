# Distinguishing Final, Preview, Incubator, and Experimental Features

In the Java ecosystem, a new feature can be introduced into the JDK for developers to try before it becomes a stable part of the platform. Four commonly encountered labels are **final/permanent**, **preview**, **incubator**, and **experimental**. They describe the maturity level, technical scope, and how to enable a feature; they are not four editions of Java.

A key point when learning Java 27 is that **each feature has its own lifecycle**. JDK 27 is a GA release, yet JDK 27 still contains preview and incubator features. Therefore, you cannot conclude that every feature present in a GA JDK release is already stabilized or guaranteed long-term compatibility.

The content below uses JDK 27 as its reference point. Oracle announced JDK 27 GA on September 15, 2026; the latest Oracle JDK update with published release notes as of November 27, 2026 is 27.0.1.1, released on November 17, 2026.

## 1. First: What Does "Official" (Final/Permanent) Mean?

In Java documentation, the exact terms are usually **final** or **permanent**: the feature has exited its trial stage and been admitted into the corresponding stable product surface. Calling something "official" is informal usage, not a standalone lifecycle label defined by JEP 12.

Three scopes must be distinguished:

| Scope | Meaning | Compatibility |
| --- | --- | --- |
| **Java SE** | The Java language, JVM, and APIs belonging to the Java SE specification. Core API modules typically begin with **java.** | Specification-compliant Java SE implementations must provide the specified behavior and APIs. This is the best choice when portability across vendors is needed. |
| **JDK** | APIs and tools specific to the JDK, typically located in modules beginning with **jdk.** | May be stable JDK functionality, but is not guaranteed to exist in every Java SE implementation. |
| **HotSpot** | Functionality specific to the HotSpot virtual machine, such as garbage collector selection or optimizations and object layout | Availability and behavior depend on the JVM, vendor, OS, and architecture. Do not treat this as a portable Java SE API. |

Accordingly, a change can be **final/production in HotSpot** without being a Java SE API. Similarly, a JDK API may be stable while still being specific to the JDK. When assessing whether something is "official," check both its lifecycle status and whether its scope is Java SE, JDK, or HotSpot.

## 2. Preview: Complete for Trial Use, Not Yet Permanent

A **preview feature** is a feature of the Java language, Java virtual machine, or Java SE API that is fully specified and implemented, yet not permanent. Its purpose is to let the community try it in realistic scenarios, uncover issues in design, usability, and interaction with existing features, and submit feedback to the development team.

A preview feature may:

- Undergo another round of preview, possibly with adjustments.
- Become a final/permanent feature.
- Be withdrawn from a later release after evaluation.

There is no guarantee that every preview feature will eventually become final. Ordinal counts such as "Second Preview" or "Fifth Preview" indicate how many preview rounds the feature has gone through, not its stability level or compatibility guarantee.

### Enabling Preview in Java 27

Preview is disabled by default. At compile time, use the JDK 27 compiler with **--enable-preview** and **--release 27** (or **-source 27**). At runtime, use a runtime of the same feature release 27 and also enable **--enable-preview**.

    # Compile source code using a Java 27 preview feature
    javac --release 27 --enable-preview -d out src/Main.java

    # Run with JDK 27 with preview enabled
    java --enable-preview -cp out Main

Both steps require the flag enabling preview. Enabling it only at compile time or only at runtime is insufficient. This flag applies to preview features of the active feature release; it does not turn an incubator or experimental feature into a preview feature.

Preview is tied to a specific **feature release**. Code compiled against Java 27 preview features is not expected to continue compiling or running unchanged on a newer feature release. When upgrading the JDK, re-read the release notes and update code according to the feature's new status.

## 3. Incubator: JDK APIs or Tools Under Refinement

An **incubator feature** is a JDK API or tool that is not yet mature enough to be standardized or finalized immediately. Developers place it in an incubator module so engineers can experiment and gather experience and feedback before deciding whether to refine it further, stabilize it, or remove it.

Under the JEP 11 mechanism, incubator modules typically have names beginning with **jdk.incubator.**. This is a key sign for spotting an API in the incubator stage. These APIs belong to the JDK scope; do not assume they are part of Java SE or present in every Java implementation.

### Current Example in Java 27: Vector API

JDK 27 places the **Vector API (JEP 537)** in its **Twelfth Incubator** round. This API allows expressing vector computations so the JVM can compile them into SIMD instructions suitable for supported CPUs. The corresponding module is **jdk.incubator.vector**; the Java 27 API documentation explicitly marks it as an incubating feature that may be removed in a future release.

For applications running on the classpath, the incubator module must be requested at both compile time and runtime:

    # Compile
    javac --add-modules jdk.incubator.vector -d out src/Main.java

    # Run
    java --add-modules jdk.incubator.vector -cp out Main

For modular applications, declare the dependency directly in `module-info.java`:

    module com.example.app {
        requires jdk.incubator.vector;
    }

Declaring or adding the module is the opt-in mechanism for incubator features. **Do not use --enable-preview in place of --add-modules**. The two flags serve two different mechanisms.

As an incubator module evolves, its module name, packages, APIs, or usage may change between feature releases. An incubator API can also be removed rather than becoming stable. Therefore, isolate this dependency within application code and re-verify it when upgrading the JDK.

## 4. Experimental: Primarily a HotSpot Testing Mechanism

An **experimental feature** is typically used for enhancements scoped inside the HotSpot virtual machine. Unlike preview and incubator, experimental has no unified lifecycle process governed by JEP 12. It is primarily a HotSpot convention to allow testing a VM change before deciding whether to make it a production feature.

HotSpot experimental options are locked by default. The option:

    -XX:+UnlockExperimentalVMOptions

unlocks this group of options. Afterward, you must also specify the individual flag for the feature being tested. The command pattern below illustrates only flag placement; **TenFlagExperimental** is a placeholder, not the name of a real Java option:

    java -XX:+UnlockExperimentalVMOptions -XX:+TenFlagExperimental -jar app.jar

Flag names, value types, and whether a flag exists depend on the HotSpot version, JDK vendor, OS, and architecture. The Java 27 launcher documentation classifies **-XX** options as advanced options specific to HotSpot; they are not guaranteed to be supported across all JVMs. The documentation also warns that experimental options may be removed or change behavior without prior notice.

Do not confuse experimental with incubator:

- **Experimental** mainly opens the door to testing HotSpot behaviors or optimizations.
- **Incubator** exposes unfinalized JDK APIs or tools to developers via incubator modules.
- **Preview** applies to Java language, VM, or Java SE API features that are fully specified and implemented, but not yet permanent.

Once finalized, a HotSpot feature can become a production feature. However, that does not automatically turn it into a Java SE API or guarantee its existence on other JVMs.

## 5. Quick Comparison Table

| Criterion | Final / permanent | Preview | Incubator | Experimental |
| --- | --- | --- | --- | --- |
| Goal | Deliver stable functionality | Gather feedback on non-permanent Java SE features | Mature JDK APIs or tools | Test changes, primarily in HotSpot |
| Maturity level | Accepted into the corresponding product surface | Fully specified and implemented, yet subject to change | Not enough experience yet to standardize or finalize | Under trial; maturity varies by feature |
| Related mechanism | Java SE specification, JDK, or HotSpot release | JEP 12 | JEP 11 | HotSpot convention; no single shared JEP lifecycle |
| How to identify | Spec/API docs no longer mark preview or incubating; release notes describe it as released functionality | Release notes/Javadoc mark Preview; may carry a preview round number | Module typically has the **jdk.incubator.** prefix and Javadoc marks Incubating Feature | VM docs mark Experimental; has a corresponding JVM option |
| How to enable | Used normally as standard released functionality | **--enable-preview** at both compile and runtime | **--add-modules** or declaring **requires** in a module | **-XX:+UnlockExperimentalVMOptions** and feature-specific flag if needed |
| Compatibility | Per product scope commitment: Java SE, JDK, or HotSpot | Tied to a specific feature release; may change or be withdrawn | API/module may change or be withdrawn between releases | Depends on HotSpot implementation and may change/be removed without notice |
| Recommendation | Preferred for production code | Controlled evaluation; re-check on every release | Restrict to experiments or replaceable code sections | Use only when risks are understood and a verification plan exists |

## 6. Status of Notable Features in JDK 27

The JDK 27 release notes list nine high-impact JEPs. Among them are four previews and one incubator. This is a clear example showing that a GA JDK release can still contain many non-final features.

### Preview Features

| JEP | Feature Name in JDK 27 | Status |
| --- | --- | --- |
| JEP 532 | Primitive Types in Patterns, instanceof, and switch | Fifth Preview |
| JEP 531 | Lazy Constants | Third Preview |
| JEP 533 | Structured Concurrency | Seventh Preview |
| JEP 538 | PEM Encodings of Cryptographic Objects | Third Preview |

These features must be used under the preview mechanism. For example, Primitive Types in Patterns extends pattern matching to support primitive types in pattern contexts while also extending **instanceof** and **switch**. Lazy Constants, Structured Concurrency, and PEM Encodings are preview APIs.

### Incubator Feature

| JEP | Feature Name in JDK 27 | Status |
| --- | --- | --- |
| JEP 537 | Vector API | Twelfth Incubator |

The Vector API resides in the **jdk.incubator.vector** module; it is a JDK incubator API, not a preview API. Use the corresponding module mechanism and read the Javadoc for the exact JDK version being deployed.

### Major Enhancements Not Marked Preview or Incubator

| JEP | Enhancement | General Scope |
| --- | --- | --- |
| JEP 527 | Post-Quantum Hybrid Key Exchange for TLS 1.3 | Security libraries |
| JEP 523 | Make G1 the Default Garbage Collector in All Environments | HotSpot default behavior |
| JEP 534 | Compact Object Headers by Default | HotSpot object layout |
| JEP 536 | JFR In-Process Data Redaction | Recording and monitoring with JDK Flight Recorder |

These enhancements are introduced in the release notes as JDK 27 functionality without preview or incubator labels. However, they belong to different scopes: some relate to security libraries, while others are HotSpot-specific behaviors or JDK tools. Accordingly, do not deduce that all four are Java SE APIs available across every JVM.

The Java 27 release notes on major JEPs do not list a separate experimental feature. That does not mean every JDK build or platform lacks HotSpot experimental flags; check the documentation for the exact distribution and platform you use.

## 7. Which Mechanism to Choose When Developing Applications?

### For Production Deployment

Prefer final/permanent features. If cross-vendor portability is needed, prefer Java SE APIs and verify whether an API is in the Java SE specification or only in the JDK. Do not rely on a JEP or on a feature appearing in a GA JDK to conclude that an API is already stabilized.

### When Evaluating Preview

Create a separate experimental branch or module, pin the JDK feature release in both CI and runtime environments, and enable preview at both compile and runtime. Document which preview features are used and check release notes when upgrading the JDK. Avoid publishing public libraries that depend on preview features, as library consumers must run the matching feature release.

### When Evaluating Incubator

Wrap the incubator dependency behind an internal adapter layer so it can be replaced if the API changes or is removed. Check the module name and Javadoc for each JDK release. Do not expose incubator types in a library's public contract unless compatibility risks are accepted.

### When Evaluating Experimental

Enable experimental flags only when the documentation for the exact JVM confirms the flag exists and explains its impact. Test on the exact target OS, architecture, and JDK vendor. Track flag changes across updates and keep a plan to disable or replace them.

## 8. How to Verify a Feature's Status

When encountering a new feature, verify it in the following order:

1. **Read the release notes for the exact feature release.** Look up the feature name, JEP, and labels such as Preview, Second Preview, Incubator, or Experimental. Do not use release notes from another version to infer status.
2. **Read the related JEP.** The JEP describes goals, scope, and technical decisions; the existence of a JEP does not by itself prove a feature is final.
3. **Check specifications and Javadoc.** The Java SE specification tells whether the feature belongs to the standard platform. Javadoc may mark an API as Preview or Incubating Feature; the module name helps spot JDK-specific APIs.
4. **Check compiler and launcher documentation.** Preview requires **--enable-preview**; incubator requires module resolution; experimental requires documented HotSpot options.
5. **Re-check when upgrading the JDK.** A feature may move from preview to another preview round, become final, or be withdrawn; incubator APIs and experimental flags can also change or disappear.

JDK Early Access (EA) builds are an early release channel for testing changes under development. EA is not a replacement label for preview, incubator, or experimental. A prototype in EA may still lack components and change significantly; use it only within the testing scope stated by the project.

## 9. Conclusion

Read the four labels according to their exact scope: **final/permanent** denotes a stabilized release state; **preview** denotes a Java SE feature implemented but not yet permanent; **incubator** denotes a JDK API or tool under refinement; **experimental** is primarily a testing mechanism for HotSpot. How they are enabled, their compatibility commitments, and their risks differ.

For Java 27, remember the four previews (JEPs 531, 532, 533, 538) and one incubator (JEP 537). When reading documentation or upgrading a JDK, check the status of each individual feature rather than assigning one blanket status to an entire Java version.

## References

- [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) — GA date, notable JEPs, preview/incubator labels, and JDK 27 changes.
- [JDK 27.0.1.1 Release Notes](https://www.oracle.com/java/technologies/javase/27-0-1-1-relnotes.html) — Oracle JDK update release on November 17, 2026.
- [Significant Changes in JDK 27 Release](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html) — description of previews, incubators, and major improvements in Java 27.
- [Preview Features — Java 27](https://docs.oracle.com/en/java/javase/27/language/preview-language-vm-features.html) — definition of preview and how to enable it at compile and run time.
- [The java Command — Java 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — **--enable-preview**, **--add-modules**, and **-XX:+UnlockExperimentalVMOptions**.
- [The javac Command — Java 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html) — preview compilation options.
- [Module jdk.incubator.vector — Java 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/module-summary.html) — incubator status of the Vector API.
- [Java SE 27 API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/) — distinguishing Java SE modules (**java.**) and JDK-specific modules (**jdk.**).
- [Using JDK Preview Features — dev.java](https://dev.java/learn/first-steps/using-preview/) — explanation of preview, incubator, experimental, and Early Access lifecycles.
- [JEP 11: Incubator Modules](https://openjdk.org/jeps/11) and [JEP 12: Preview Features](https://openjdk.org/jeps/12) — foundational mechanisms for incubator and preview.
