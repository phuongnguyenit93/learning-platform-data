# Reading Reference Guides, APIs, and Release Notes by Exact Version

## Context and Objectives

This lesson belongs to the **Platform and Versions** chapter of the `SPRING_WEB_FLOW` module. This module explores how to use Spring Web Flow to model multi-step web journeys with states, events, transitions, and subflows, while practicing form binding, validation, scope and session management, Spring MVC integration, testing, and error recovery. To apply these concepts safely, you must first read documentation matching the exact library version running in your application.

Spring Web Flow ties into the Spring ecosystem, especially Spring MVC and Spring Framework. Configuration styles, API signatures, pulled-in dependencies, and compatibility requirements can change between releases. An example that is valid in another version's Reference Guide might not compile or might behave differently in your current project. Therefore, every technical lookup should start by identifying the resolved version, then consulting the Reference Guide, Javadoc, and release notes for that exact version.

After this lesson, you will be able to:

- Identify the Spring Web Flow version that Maven or Gradle actually places on the classpath.
- Pick the right Reference Guide and Javadoc to look up states, events, transitions, subflows, binding, validation, and scopes.
- Use release notes to check changes, bug fixes, compatibility requirements, and upgrade notes.
- Evaluate an online example or tutorial before applying it to a Spring MVC application.

## 1. Why Must Documentation Match the Version?

Three types of documentation usually answer three different questions:

- **Reference Guide** explains models and usage: flow definitions, states, transitions, subflows, data binding, validation, scopes, Spring MVC integration, and testing.
- **API documentation (Javadoc)** describes exact programming contracts: classes, interfaces, constructors, methods, parameters, return types, exceptions, and deprecation status.
- **Release notes / changelog** records what changed between versions: new features, fixed bugs, behavior changes, deprecated or removed APIs, platform requirements, and upgrade notes.

No single type of documentation fully replaces the other two. The Reference Guide may show how a transition is declared and works, while Javadoc is where you verify whether a method your Java code calls exists with the right signature. Release notes help catch a behavior change or an API deprecated since an earlier release.

For example, when building a registration workflow with entry, confirmation, and completion screens, a team may need to look up how to transition from a `ViewState` to the next state, how to send an event on form submit, how to call a subflow, and how to retain data in scopes. Check those concepts in the matching Reference Guide; when calling Java APIs, confirm class names and signatures in the corresponding Javadoc. When upgrading libraries, read the release notes of every version between your current version and your target version.

## 2. Identifying the Actual Version in Your Project

The version written in one configuration file is not necessarily the final version on the runtime classpath. Maven can select a version via dependency mediation or `dependencyManagement`; Gradle can select a version via constraints, platforms, resolution rules, or another dependency. Always inspect the build tool's resolution result.

### With Maven

Direct dependency declarations typically look like:

```xml
<dependency>
    <groupId>org.springframework.webflow</groupId>
    <artifactId>spring-webflow</artifactId>
    <version>${spring-webflow.version}</version>
</dependency>
```

If the project manages versions through a parent POM or BOM, the version may be inherited from `dependencyManagement`; in that case, check where versions are managed rather than adding another version onto the dependency.

Run these commands in the directory containing `pom.xml`:

```bash
mvn dependency:tree -Dincludes=org.springframework.webflow:spring-webflow
mvn help:effective-pom
```

`dependency:tree` shows the selected dependency and the dependency path bringing it in. `effective-pom` shows the configuration after Maven applies parents, profiles, and dependency management. In a multi-module project, run the command in the exact module deploying the application.

### With Gradle

Run in the directory containing the Gradle build:

```bash
./gradlew dependencyInsight --dependency spring-webflow --configuration runtimeClasspath
./gradlew dependencies --configuration runtimeClasspath
```

`dependencyInsight` explains why a version was selected, such as conflict resolution or constraints. `dependencies` prints the dependency tree for the configuration. In projects with custom runtime configurations, select the exact configuration used by the deployed application.

### Cross-Check Related Components

Record at least the following details before opening documentation:

| Component | What to identify |
| --- | --- |
| Spring Web Flow | Resolved version of `org.springframework.webflow:spring-webflow` |
| Spring Web Flow Test | If used, verify the test artifact matches the main library's release line |
| Spring Framework / Spring MVC | Actual resolved versions of related Spring modules |
| Java | JDK version used to compile and runtime version deployed |
| Servlet container and integration libs | API/container version the application runs alongside |

Spring Web Flow integrates with Spring MVC, so compatibility cannot be concluded from Spring Web Flow's version alone. Inspect release notes and dependency info for related components. If Spring Boot or a BOM manages versions, understand that management mechanism before applying manual overrides.

## 3. Selecting the Right Reference Guide

On the official Spring documentation site, choose the right Spring Web Flow product line and the exact resolved version. Check the version displayed in the title, download section, or documentation URL; do not assume the top search-engine result is the version your project needs. If docs for an older version are no longer listed prominently, look up archived documentation or the corresponding release tag.

When reading the Reference Guide, follow the questions of the feature you are implementing:

1. **Flow model:** how are flows registered and initialized; how are entry points and flow executions configured?
2. **States and transitions:** which state represents a screen, an action, or a decision branch; which events trigger transitions; where are state-transition conditions declared?
3. **Subflows:** when should a sub-journey be extracted into a subflow; how are inputs and return results passed across flow boundaries?
4. **Form binding and validation:** which model receives form data; when are validators invoked; how do validation errors affect transitions and view re-rendering?
5. **Scopes and lifecycles:** should data live in request, view, flow, or conversation scope; how long does data persist and when is it released?
6. **Spring MVC and sessions:** how are flows mapped to requests; how are flow executions resumed across requests; what needs attention in session configuration and request processing?
7. **Testing and errors:** how to launch flows in tests, emit events, assert the next state, inspect data, and simulate errors or interrupted flows.

Read the conceptual sections before copying configuration. Then find an example close to your use case, note which version the example belongs to, and identify which pieces in the example depend on your project's configuration.

## 4. Using Javadoc to Verify APIs

When the Reference Guide mentions a Java type or when your source code calls an API directly, open the Javadoc for the same Spring Web Flow version. Look up the class or interface name and verify:

- Full package name and relationship between interfaces and implementations.
- Available constructors or factory methods and supported instantiation patterns.
- Method names, parameter types, return types, and checked exceptions.
- Relevant annotations, generic types, or overloads.
- `Deprecated`, `Since` notes, and links to replacement APIs.

While learning Spring Web Flow, you may encounter names like `FlowExecutor`, `FlowDefinitionRegistry`, `RequestContext`, or components describing states and transitions. Use the Javadoc of your running version to confirm the package, signature, and role of each type; never assume a class or method exists merely because you saw it in an old article.

For example, if an action needs to read data from the request context or control an event outcome, look up `RequestContext` and related APIs in Javadoc. Then return to the Reference Guide to understand when the action runs in the flow lifecycle. The API shows how to call it; the Reference Guide explains the context and meaning of the operation.

If online Javadoc is no longer hosted for your version, check documentation bundled with the artifact or source code for that exact version. Ensure the sources JAR or source tag matches your resolved version, avoiding reading the latest development branch and applying it backward to an older release.

## 5. Reading Release Notes and Evaluating Upgrades

When upgrading Spring Web Flow from version A to version B, list all releases between A and B and read their notes in ascending order. Reading only the target version's notes can miss an important change introduced in an intermediate release.

For each release, look for these items:

- **Compatibility / prerequisites:** requirements for Java, Spring Framework, Spring MVC, Servlet API, or related platforms.
- **Breaking changes:** changes that may prevent old configurations, flow definitions, or Java code from working.
- **Deprecations and removals:** warned or removed APIs; identify replacements and migration timing.
- **Behavior changes:** changes in binding, validation, scopes, events, transitions, exception handling, or flow execution.
- **Bug fixes:** resolved bugs relevant to multi-step journeys, flow recovery, sessions, or MVC integration.
- **Known issues:** known limitations and workarounds published by maintainers.

Clearly distinguish a new feature from a behavior change. A new feature may not affect the current app, whereas a changed default or a bug fix can impact running flows even when your source code hasn't changed.

For applications with active users, turn relevant notes into regression test cases. For example: submitting an invalid form must re-render the right view and preserve appropriate data; sending a valid event must follow the right transition; subflows must receive inputs and return expected outputs; refreshing or going back as supported by the app must not leave the flow in an unwanted state; mid-flow errors must be handled and allow users to continue or restart per product rules.

## 6. Lookup Workflow for a Concrete Change

Suppose the team needs to add a confirmation step to an order flow. Follow this sequence:

1. **Frame the question:** need to add a confirmation state, receive a `submit` event, validate data, and move to the completion step.
2. **Capture build context:** record resolved Spring Web Flow version, Spring Framework/Spring MVC versions, Java version, and dependency management mechanism.
3. **Read matching Reference Guide:** look up the relevant flow definition, view state, transition, binding, validation, and scope sections.
4. **Verify APIs:** if writing an action or Java flow builder, verify types and signatures in matching-version Javadoc.
5. **Check release notes:** if upgrading, read releases sequentially from current version to target version and flag any change touching the order flow.
6. **Compare examples:** compare documentation examples against your project's actual Spring MVC config, flow registry, and dependencies; never copy configuration verbatim from another version.
7. **Turn findings into tests:** test the happy path, validation failure, subflow returning an error, session expiration, and invalid/expired flow executions per application handling.
8. **Document decisions:** record the documentation version read, relevant sections/Javadoc/release notes, and the rationale for the implementation choice so others can re-verify.

This workflow also applies when studying scopes or sessions. For instance, before moving data from `viewScope` to `flowScope`, confirm the scope lifecycle in the matching Reference Guide and test behavior across multiple user requests. Then write tests proving the data persists at the right moments and is released when the flow terminates.

## 7. Common Mistakes

| Mistake | How to handle it |
| --- | --- |
| Using `latest` docs for a project running an older version | Identify the resolved version and open archived docs for that exact version |
| Looking only at versions declared in `pom.xml` or `build.gradle` | Inspect dependency tree, effective POM, or dependency insight |
| Using Spring Framework Javadoc to infer Spring Web Flow APIs | Look up the exact Spring Web Flow artifact and Javadoc; check integration dependencies separately |
| Upgrading and reading only the target release's release notes | Read notes for every release between the source version and target version |
| Copying an XML config or Java snippet from a blog without checking versions | Cross-check configuration against the Reference Guide and APIs of your project's version |
| Assuming compiling cleanly means runtime compatibility | Check Java, Spring MVC, Servlet container, and resolved dependencies; run integration tests |
| Seeing a deprecated API without looking up its replacement | Read deprecation notes in Javadoc and release notes, then plan migration |

## 8. Checklist Before Applying a Guide

- [ ] I have identified the actual Spring Web Flow version on the runtime classpath.
- [ ] I have checked Spring Framework/Spring MVC, Java, and integration component versions.
- [ ] The Reference Guide I am reading explicitly matches the version in use.
- [ ] The Javadoc matches the resolved Spring Web Flow artifact.
- [ ] I have read release notes of intermediate versions if upgrading.
- [ ] I have checked changes affecting states, events, transitions, subflows, binding, validation, scopes, sessions, and Spring MVC.
- [ ] Examples have been cross-checked against project config with tests for both success and failure paths.
- [ ] Technical decisions record exact versions and doc sources so the team can re-verify.

## 9. Practice Exercise

In a Spring MVC application using Spring Web Flow, pick a flow with at least two view states and one transition. If you do not have a sample project yet, sketch a hypothetical flow consisting of entry, confirmation, and completion.

1. Run Maven or Gradle to identify the resolved Spring Web Flow version. Record Spring MVC and Java versions as well.
2. Open the matching Reference Guide and Javadoc. Locate sections describing states, events, transitions, and form validation.
3. Find the API used to access the request context or register flows, and note the required package and signature.
4. Pick a hypothetical upgrade or a target version provided by your team. Read release notes in order from current to target version and note changes that could impact the flow.
5. Propose at least three regression tests: valid submission, invalid submission, and an error or interruption midway through a flow step.

**Completion criteria:** the learner identifies the actual version from build output; selects the three matching-version documentation types; explains why each type is used; and connects a release note entry to a concrete change or test in the flow. Conclusions based solely on a declared version string or an unsourced example are not acceptable.

## Conclusion

Reading version-matched documentation is part of the Spring Web Flow development workflow. Identify resolved dependencies, use the Reference Guide to understand the flow model, use Javadoc to verify API contracts, and use release notes to evaluate changes over time. This practice helps teams build states, events, transitions, subflows, form binding, and validation aligned with their deployed Spring MVC environment while reducing risks during testing, error handling, and library upgrades.
