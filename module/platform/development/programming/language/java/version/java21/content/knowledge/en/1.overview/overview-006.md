# Reading the Official Java SE Specification, API Specification, and Release Notes

## 1. Why Read Official Documentation?

When learning Java 21, we often start from books, tutorials, or online examples. Those resources are helpful for quick onboarding, yet they can sometimes be outdated, describe behavior specific to a particular library or vendor, or omit the preconditions under which a feature applies. Official documentation helps determine what Java specifies, what an API guarantees, and how a specific JDK release changes behavior.

Within the scope of Java 21, distinguish three groups of documentation:

- **Java SE Specification** describes the Java SE platform at the specification level: the language, the virtual machine, and compatibility requirements.
- **Java SE API Specification** describes the packages, classes, interfaces, methods, fields, exceptions, and usage contracts of the standard API.
- **JDK release notes** document the contents of a JDK release: features, changes, bug fixes, known issues, and operational notes.

These three documentation groups answer different questions. Do not use release notes as a substitute for the language specification, and do not infer an API's contract solely from examples in articles.

## 2. What Does the Java SE Specification Cover?

The Java SE Specification defines the platform normatively. When you need to know whether a piece of code is valid, or which rules bytecode and the JVM must follow, the two core documents to consult are the **Java Language Specification (JLS)** and the **Java Virtual Machine Specification (JVMS)**.

### 2.1. Java Language Specification (JLS)

The JLS describes the syntax and semantics of the Java programming language. It answers questions such as:

- Is a variable declaration, data type, expression, or statement valid?
- What are the rules for type conversions, overloading, overriding, inheritance, and member access?
- How are generics, lambda expressions, pattern matching, and the exception system defined?
- Which rules must a compiler follow when processing a language construct?

For example, when two overloads could match the same method call, look up the *method invocation* and *overload resolution* rules in the JLS. The outcome should not be determined by guessing from method names or from a single trial run on a compiler.

Official page: [Java Language Specification, Java SE 21](https://docs.oracle.com/javase/specs/jls/se21/html/index.html).

### 2.2. Java Virtual Machine Specification (JVMS)

The JVMS describes the Java Virtual Machine and the class file format. It is useful when investigating:

- Class file structure and the constant pool.
- The bytecode instruction set and the data types manipulated by the JVM.
- How classes and interfaces are loaded, linked, and initialized.
- Runtime data areas, frames, the operand stack, exceptions, and instruction behavior.

For example, if you need to understand the rules governing the `invokevirtual` bytecode instruction, or why a class file has a particular structure, the JVMS is the right reference. The JLS describes the meaning of a Java program at the language level; the JVMS describes the contract at the virtual machine level. Both documents are related, but neither replaces the other.

Official page: [Java Virtual Machine Specification, Java SE 21](https://docs.oracle.com/javase/specs/jvms/se21/html/index.html).

### 2.3. Reading the Right Specification Version

Always select the exact version corresponding to your target. This lesson focuses on Java SE 21, so use JLS 21 and JVMS 21 when verifying Java 21 behavior. A newer specification version may add or change rules; do not automatically backport its statements to Java 21.

Index page for all specifications: [Java SE Specifications](https://docs.oracle.com/javase/specs/).

## 3. Java SE API Specification (Javadoc)

The Java SE API Specification is the reference documentation for the standard API provided by the platform. For Java 21, the official HTML documentation is published as Javadoc at:

[Java SE 21 API Specification](https://docs.oracle.com/en/java/javase/21/docs/api/index.html).

Javadoc describes API structure and contracts, typically covering:

- **Package**: groups of related types, such as `java.util` or `java.time`.
- **Class and interface**: purpose, inheritance hierarchy, implemented interfaces, and nested types.
- **Constructor and method**: parameters, return type, exceptions that may be thrown, preconditions, and results.
- **Field and constant**: meaning of exposed values.
- **Version notes**: information such as which version introduced an API, whether it is deprecated, or usage restrictions.

For example, when choosing a data structure, inspect `java.util` and the page for specific types such as `List`, `Map`, or `ArrayList`. Read the class overview, target methods, parameters, return values, and *Implementation Requirements* or *Implementation Note* sections where present. These sections help separate the API contract from implementation details.

### 3.1. Distinguishing API Contracts from Implementations

The API Specification describes what callers are allowed to rely on. Some pages also provide implementation notes or examples, but those details are not automatically guaranteed across all implementations.

For instance, if documentation states that a method returns a collection without guaranteeing that the collection is modifiable, code should not depend on mutability. Check the exact contract of the method; if you need a mutable collection, make a copy as appropriate.

Similarly, do not assume time complexity, iteration order, or thread safety unless the specification promises them. When a contract does not guarantee a property, code should avoid depending on it.

### 3.2. Tracking Added, Deprecated, or Restricted APIs

In Javadoc, pay attention to tags and sections such as `Since`, `Deprecated`, `@deprecated`, `Preview` (where noted), and related notices. They tell you which version introduced an API, whether a replacement is recommended, or whether special usage conditions apply.

`Deprecated` means the API is still recognized but no longer recommended for use; read the rationale and replacement guidance provided in the documentation. Do not assume every deprecated API has been removed. Conversely, do not pick an API just because it still compiles: check its current status and recommended usage.

## 4. Reading JDK 21 Release Notes

Release notes describe a specific JDK distribution. They are especially important when installing, upgrading, deploying, or investigating differences between update releases. Always start from the documentation of the JDK vendor your project actually uses.

Useful official sources for JDK 21:

- [Oracle JDK 21 Release Notes](https://www.oracle.com/java/technologies/javase/21-relnote-issues.html) — release notes and issues related to Oracle JDK 21.
- [OpenJDK JDK 21 Release Notes](https://jdk.java.net/21/release-notes) — release information for OpenJDK 21.
- [OpenJDK JDK 21 project](https://openjdk.org/projects/jdk/21/) — project details and JEPs associated with the release.

When reading release notes, focus on sections that directly affect applications:

1. **New features / Enhancements**: new features and improvements included in the release.
2. **Behavioral changes**: changes to default behavior or behavior observable by applications.
3. **Removed / Deprecated features and options**: removed or no longer recommended components; assess their impact on builds, runtimes, and operations.
4. **Security**: security updates and guidance on applying appropriate patches.
5. **Known issues**: known bugs or limitations, along with trigger conditions and workarounds if available.
6. **Bug fixes**: fixes that may explain why an application behaves differently after an upgrade.

Release notes are typically tied to a specific vendor and update release. Therefore, when recording an issue, note the vendor, full version string, and build number of the running JDK. Writing only "Java 21" may not be enough to reproduce an incident.

## 5. Distinguishing Specification, API Specification, and Release Notes

| Lookup Need | Source to Use | What to Verify |
|---|---|---|
| Check syntax or semantics of Java code | JLS | Language rules applicable in Java SE 21 |
| Understand class files, bytecode, or JVM behavior | JVMS | Virtual machine rules and class file format |
| Find how to use `String`, `List`, `Stream`, or other standard APIs | Java SE 21 API Specification | Contract, parameters, return values, exceptions, and API status |
| Check features or changes in a JDK release | Vendor release notes | Version, build, changes, and known issues |
| Find the design context of a platform change | Corresponding JEP | Goals, scope, and status of the proposal |

A JEP (JDK Enhancement Proposal) explains a proposed enhancement in the JDK ecosystem. JEPs are useful for understanding the design motivation and scope of a change, but when verifying language rules or API contracts, still cross-check the official specifications and Javadoc. For a preview or incubator feature, clearly verify its status and applicable version; do not treat preview features as a stable Java SE contract.

## 6. Workflow for Investigating a Real-World Issue

Suppose a Java 21 program fails to compile after changing how a method is called. You can investigate using this workflow:

1. **Narrow the question**: is the error related to syntax, overload selection, return type, missing API, or compiler configuration?
2. **Confirm versions**: check the actual compiler and JDK, for example with `java -version` and `javac -version` in the exact build environment.
3. **Consult the JLS**: if the question involves syntax or semantics, locate the relevant chapter and section in JLS 21.
4. **Consult the API Specification**: if a method or data type is involved, open the Java SE 21 Javadoc and read the API contract.
5. **Cross-check release notes**: if behavior differs across update releases or vendors, inspect the release notes for the exact JDK in use.
6. **Create a minimal reproduction**: write a small example reproducing the issue, compile and run it on the target version. Use the test outcome to verify your hypothesis while relying on the documentation as the authority for the rules.
7. **Document the conclusion**: record URLs, documentation versions, JDK vendor/build, and the relevant rule snippets so others can verify them.

Example version check commands:

```bash
java -version
javac -version
```

These two commands report the runtime and compiler versions on the current `PATH`. In real projects, also check the Gradle or Maven toolchain configuration and CI environment, since they may use a different JDK than your open terminal.

## 7. How to Read Documentation Effectively

- **Start from a specific question** rather than reading an entire specification from cover to cover. Use the table of contents and search by terminology, then read both definitions and cross-referenced sections.
- **Read the surrounding context**. A sentence in a specification may depend on definitions, exceptions, or rules in another section.
- **Stay on the right version**. Do not mix Java 21 Javadoc with Javadoc from a newer version when drawing conclusions about Java 21 APIs.
- **Separate normative rules from notes**. Specification rules and API contracts define required behavior; implementation notes, examples, and tutorials play a supporting role.
- **Verify vendor and build** when issues involve runtime, security, or release changes. JDK distributions can have their own release schedules and notes.
- **Prioritize current status**. When documentation mentions preview, incubator, deprecated, or removed features, identify the exact status in the target version; do not apply outdated guidance as though it were current practice.

You do not need to memorize the entire JLS, JVMS, or Javadoc. The key skill is knowing which layer a question belongs to, finding the right document for the right version, and accurately interpreting the boundaries of what the documentation guarantees.

## 8. Self-Check

1. To know whether a Java expression is valid and how overload resolution works, which document should you consult?
2. To understand a bytecode instruction and class file structure, which document should you consult?
3. To determine what parameters a `java.util.List` method accepts and which exceptions it may throw, where should you look?
4. To know which behavioral changes or bug fixes a JDK update contains, which document should you read and what version details should you record?
5. Why should an implementation example or a preview feature not be treated as a stable Java SE commitment?

If you can answer these questions, you understand how to pick the right reference source: the JLS for the language, the JVMS for the virtual machine, the API Specification for API contracts, and release notes for changes in a JDK release.
