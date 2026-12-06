# Compatibility Matrix Across Web Flow 2.x, 3.x, and 4.x

**Spring Web Flow (SWF)** extends Spring MVC to model multi-step web journeys using `state`, `event`, `transition`, and `subflow`. A flow can retain a draft across multiple screens, bind and validate forms, manage `flowScope` or `conversationScope`, and resume on the next request. Because these capabilities rely on Spring Framework, Java, Servlet, and UI libraries, **version compatibility is a multi-dimensional matrix**, not just picking the version number of a single JAR.

This lesson belongs to the **Platform and Versions** chapter of the `SPRING_WEB_FLOW` module. The goal is to read the **Web Flow 2.x, 3.x, 4.x** compatibility matrix, distinguish officially documented requirements from reference combinations, and verify your system before integrating Spring MVC, binding/validation, scopes, sessions, or performing an upgrade.

> **Reference checkpoint: November 25, 2026.** The version examples below are based on official documentation for Web Flow 2.5.1.RELEASE, 3.0.2, and 4.0.2, along with corresponding Spring Framework/Boot documentation. When using this at another time, re-check release notes, support levels, and security advisories.

## 1. How to Read the Matrix

A combination is only considered a viable candidate when it **simultaneously** satisfies the following axes:

1. **JDK** used to run the application and the bytecode level of libraries.
2. **Spring Framework**, including `spring-core`, `spring-context`, and `spring-webmvc`.
3. **Servlet API and container**: does it match the Java EE (`javax.servlet`) or Jakarta EE (`jakarta.servlet`) generation, and does it meet the minimum Servlet level?
4. **Spring Web Flow**: the line matching the Spring platform and an appropriately patched version.
5. **Spring Boot** if the application uses Boot: starters, BOM, embedded server, and the Spring Framework version actually resolved.
6. **Optional integrations**: JSF/Spring Faces, Bean Validation, Spring Security, template engine, EL parser, and session/execution store.
7. **Runtime behavior**: events, transitions, form binding, validation, subflows, timeouts, and flow recovery operate accurately.

Labels used in the tables:

| Label | Meaning |
| --- | --- |
| **Platform fit** | Paired according to the generation described by SWF/Framework docs; patches and actual dependencies must still be checked |
| **Legacy** | Historical combination that may need maintenance, but support lifecycle and vulnerabilities must be evaluated |
| **Needs verification** | Insufficient information to conclude; inspect specific releases and run integration tests |
| **Platform mismatch** | Fails known baseline or mixes namespaces/APIs across generations |

**"Platform fit" does not mean** every minor/patch release of the libraries has been tested together. The baseline is the starting condition; **dependency resolution and real testing** are the basis for deployment decisions.

## 2. Primary Platform Matrix: SWF × Java × Spring × Servlet

| Axis | Web Flow **2.0–2.4** | Web Flow **2.5.x** | Web Flow **3.0.x** | Web Flow **4.0.x** |
| --- | --- | --- | --- | --- |
| Status | Historical branches; requirements vary by 2.x release | Generation 2 upgrade branch for Spring 5 | Branch corresponding to Spring 6/Jakarta | Branch corresponding to Spring 7/Jakarta EE 11 |
| Java | **No single common baseline** for all 2.0–2.4; 2.4 requires JDK 6 | **Java 8+** | **Java 17+** | **Java 17+** |
| Spring Framework | Depends on the specific 2.x release; check reference for your version | **Spring Framework 5.0+**, practically the **5.x** line | Docs state **Spring Framework 6.0+**; best aligned with **6.x** | **Spring Framework 7.0 baseline** |
| Servlet/EE | Java EE/`javax.*` in traditional apps; API level varies by project era | **Servlet 3.1+**, `javax.servlet.*` | **Jakarta EE 9+** for Spring 6, `jakarta.servlet.*`; Servlet **5.0+** at Jakarta EE 9 baseline | **Servlet 6.1**, `jakarta.servlet.*`, Jakarta EE 11 baseline |
| JSF if using Spring Faces | Version-dependent; SWF 2.4 requires **JSF 2.0+** | **JSF 2.2+** | **JSF 4.0+** | **JSF 4.1+** |
| Typical Spring Boot line | Historical Boot versions; look up per project | **Boot 2.x / Spring 5** | **Boot 3.x / Spring 6** | **Boot 4.x / Spring 7** |
| Servlet namespace | `javax.servlet` | `javax.servlet` | `jakarta.servlet` | `jakarta.servlet` |
| Specific version for docs lookup | Check exact version within `2.0–2.4` | `2.5.1.RELEASE` (legacy reference) | `3.0.2` | `4.0.2` |

**Basis of table:** [SWF 2.5.1 Reference](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/reference/htmlsingle/), [SWF 3.0.2 Reference](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/), [SWF 4.0.2 Reference](https://docs.spring.io/spring-webflow/docs/4.0.2/reference/), [Spring Framework 6 Release Notes](https://github.com/spring-projects/spring-framework/wiki/Spring-Framework-6.0-Release-Notes), [Spring Framework Versions](https://github.com/spring-projects/spring-framework/wiki/Spring-Framework-Versions).

### 2.1. Why Split 2.x Into Two Columns?

"Web Flow 2.x" spans multiple Spring generations. You cannot say all **2.0–2.5 releases require Java 8/Spring 5**. The 2.5 documentation records:

- **2.4** required **JDK 6**, added Java configuration, improved MVC/flash scope integration, and required at least JSF 2.0.
- **2.5** was the upgrade step to run on **Spring Framework 5**, with **Java 8, Servlet 3.1, JSF 2.2** as minimums.
- Since **2.5**, the `spring-js` module is no longer an independent module in the old way; some classes moved into `spring-webflow`, while `spring-js-resources` is optional and must be declared explicitly if used.

For an app running **2.2** or **2.3**, find the exact reference/release notes for that version; applying **2.5** specs backward to all of 2.x can misjudge Java, JSF, or dependent module requirements.

### 2.2. What Does "Spring Framework 6.0 or higher" in SWF 3.0 Docs Mean?

The SWF 3.0.2 Reference lists Java 17+ and Spring Framework 6.0+. However, when Spring Framework 7 arrived, SWF **4.0** was released with a Spring 7 baseline. Therefore:

- **Spring 6.x → SWF 3.0.x** is the matching generation pairing.
- **Spring 7.x → SWF 4.0.x** is the pairing matching the documented baseline.
- **Spring 7.x + SWF 3.0.x** should not be marked compatible just from reading "or higher": you must test APIs/transitive dependencies and consider upgrading to SWF 4.

Similarly, "Java 17+" is **not** an automatic compatibility guarantee for every future JDK. Pick a JDK tested by the entire application ecosystem, server, build plugins, and third-party libraries.

## 3. Matrix by Spring Boot Generation

Web Flow is a library integrating with Spring MVC; Spring Boot helps configure the application and manage a set of dependencies. **There is no formula like "Spring Boot version = Web Flow version"**. You must look at the Spring Framework and Servlet versions Boot actually brings in.

| Ecosystem | Typical Spring Framework | Base Java | Servlet/namespace | SWF to check first |
| --- | --- | --- | --- | --- |
| **Spring Boot 2.x** | Spring 5.x | Varies by minor; usually from Java 8 | Java EE / `javax.servlet` | **2.5.x** (legacy) |
| **Spring Boot 3.x** | Spring 6.x | Java 17+ | Jakarta EE, Servlet 5.0+/6.0 depending on minor/container | **3.0.x** |
| **Spring Boot 4.x** | Spring 7.x | Java 17+ | Jakarta EE 11, Servlet 6.1+ | **4.0.x** |

**Note:** This table describes **typical combinations**, not confirmation that the Boot BOM manages `org.springframework.webflow:spring-webflow` across all Boot releases. When declaring SWF, verify explicitly whether the artifact is in dependency management or must have its version pinned, and check the final Spring Framework and Servlet versions resolved on the classpath.

### 3.1. Boot 2.x Platform

Spring Boot 2.5.1, for instance, includes Spring Framework 5.3 and supports Servlet 3.1+ across containers. This fits SWF 2.5. **However**, a legacy branch must be evaluated for support lifecycle and security patches, and an old Boot 2 template should not be used as-is for new applications.

### 3.2. Boot 3.x Platform

Spring Boot 3 uses Spring Framework 6 and Java 17+. Therefore:

- SWF **3.0.x** is the same-generation choice.
- Servlet/validation/JSF move to `jakarta.*`.
- The exact servlet container name and version still depend on the Boot release; do not assume "every Boot 3 uses Servlet 6.0".

### 3.3. Boot 4.x Platform

Spring Boot 4 is based on Spring Framework 7 and Jakarta EE 11, with a **Servlet 6.1** baseline. Therefore:

- SWF **4.0.x** is the line described in the 4.0 docs for this platform.
- Java 17 is the minimum; verify the Java version and actual runtime compatibility.
- New Gradle/Maven examples must check Boot 4's MVC starter and dependency manager, as some starter structures changed compared to Boot 3.

See [Spring Boot 4.0 System Requirements](https://docs.spring.io/spring-boot/4.0/system-requirements.html), [Spring Boot 4 Migration Guide](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.0-Migration-Guide), and [Spring Boot 3.0.2 Reference](https://docs.spring.io/spring-boot/docs/3.0.2/reference/htmlsingle/).

## 4. Java Matrix: Build JDK, Runtime JDK, and Bytecode

"The project has Java 21 installed" is not enough to decide which SWF to choose; you must know the **primary Spring Framework version**.

| Java runtime | SWF 2.5 + Spring 5 | SWF 3.0 + Spring 6 | SWF 4.0 + Spring 7 |
| --- | --- | --- | --- |
| Java 8 | Follows legacy baseline | **Platform mismatch**: needs 17+ | **Platform mismatch**: needs 17+ |
| Java 11 | Check specific Spring 5 release and libraries | **Platform mismatch**: needs 17+ | **Platform mismatch**: needs 17+ |
| Java 17 | Check support level of Spring 5 release and legacy dependencies | **Meets JDK requirement** | **Meets JDK requirement** |
| Java 21 | Verify legacy support | Meets minimum; test on JVM 21 | Meets minimum; test on JVM 21 |
| Java 25 | Verify legacy support | Meets minimum; cross-check Spring 6/Boot and JVM 25 | Meets minimum; cross-check Spring 7/Boot and JVM 25 |

This is a **Java eligibility matrix**, not a runtime certification. For example:

- A Spring 5 app running on Java 17 still carries the **`javax.*`** Servlet namespace; the JDK does not automatically convert it to Jakarta.
- **Build JDK** can differ from **server runtime JDK**. `UnsupportedClassVersionError` can occur if classes are compiled for a newer Java than the runtime.
- A Java runtime that meets the baseline on a server lacking Servlet 6.1 **still fails to meet SWF 4.0**.
- JSF libraries, database drivers, bytecode manipulation tools, Gradle plugins, and Kotlin (if used) must also support the chosen Java version.

~~~mermaid
flowchart LR
    A["JDK build / toolchain"] --> B["Application bytecode"]
    C["SWF + Spring bytecode"] --> D["JVM runtime"]
    B --> D
    D --> E["Same-generation Servlet container"]
    E --> F["Spring MVC + FlowExecutor"]
~~~

Checks must go **both ways**: bytecode/JDK must match, and the server/framework/APIs must match as well.

## 5. Servlet and Java EE/Jakarta EE Namespace Matrix

The most critical boundary when upgrading from SWF 2.x to 3.x is switching **`javax.servlet.*` to `jakarta.servlet.*`**; when moving to 4.x, **Servlet 6.1** is required.

| Technical axis | SWF 2.5 / Spring 5 | SWF 3 / Spring 6 | SWF 4 / Spring 7 |
| --- | --- | --- | --- |
| EE base | Java EE 7/8 `javax` style | Jakarta EE 9/10 `jakarta` style | Jakarta EE 11 baseline |
| Reference Servlet API | 3.1+; Spring 5.3 stack can use Servlet 4.0 | Servlet 5.0+ per Spring 6/Jakarta EE 9 baseline; Servlet 6.0 configurations also exist | Servlet 6.1 |
| Request | `javax.servlet.http.HttpServletRequest` | `jakarta.servlet.http.HttpServletRequest` | `jakarta.servlet.http.HttpServletRequest` |
| Filter | `javax.servlet.Filter` | `jakarta.servlet.Filter` | `jakarta.servlet.Filter` |
| HttpSession | `javax.servlet.http.HttpSession` | `jakarta.servlet.http.HttpSession` | `jakarta.servlet.http.HttpSession` |
| Validation API | Typically `javax.validation.*` | `jakarta.validation.*` | `jakarta.validation.*` at EE 11 level |
| Typical container | Tomcat 9 for many Spring 5 apps | Tomcat 10.x matching the required Servlet version | Tomcat 11 or another container supporting Servlet 6.1 |

Do not assume **any Tomcat 10** satisfies **SWF 4.0**: check the exact Servlet version provided by the container. For Spring 7, **Servlet 6.1** is the deciding threshold.

Example of Java type differences:

~~~java
// Legacy: Spring Framework 5 / Java EE Servlet API
import javax.servlet.http.HttpSession;

// When migrating to Spring 6/7, use in new source:
// import jakarta.servlet.http.HttpSession;
~~~

The two packages declare **two distinct types**. Changing imports in controllers is not enough if JARs for filters, validators, JSF components, or custom integrations still reference `javax.*`. Failures typically appear as `ClassNotFoundException`, `NoClassDefFoundError`, `NoSuchMethodError`, or beans failing to initialize.

## 6. JSF, View, EL, and Validation Integration Matrix

Not every SWF project uses JSF; many systems only use Spring MVC + Thymeleaf/JSP. Therefore, evaluate **optional dependencies** according to actual features.

| Component | Web Flow 2.5 | Web Flow 3.0 | Web Flow 4.0 |
| --- | --- | --- | --- |
| MVC + `DispatcherServlet` | Yes | Yes | Yes |
| XML flow `view-state` / `transition` | Yes | Yes | Yes |
| Spring Faces / JSF (if chosen) | JSF 2.2+ | JSF 4.0+ | JSF 4.1+ |
| JSF namespace/API | `javax.faces.*` Java EE generation | `jakarta.faces.*` | `jakarta.faces.*` |
| Bean Validation | Javax Validation per Spring 5 stack | Jakarta Validation per Spring 6 | Jakarta Validation per Spring 7 |
| Type conversion / formatting | Relies on Spring MVC; verify legacy custom converters | Verify converters after Jakarta/Spring 6 migration | Verify converters and API versions after Spring 7 |
| Expression parser | Spring/Unified EL expression integration per config | Yes; pay attention to Unified EL patches | Yes; pay attention to Unified EL patches |
| View engine | JSP/Thymeleaf/JSF per config; legacy may have Tiles | Choose Jakarta-compatible implementation | Choose Spring 7/Jakarta EE 11–compatible implementation |

**What does not change in purpose:** navigation states still represent the journey, events still trigger transitions, and `flowScope` still holds data for one flow execution. However, **integration details can change** due to framework versions, converters, expression parsers, rendering, and the session repository.

### 6.1. Spring Faces Is a Separate Dependency

If using JSF with SWF, check `spring-faces` and the corresponding JSF implementation. Do not assume adding `spring-webflow` alone suffices for all JSF features. Per the reference docs:

- SWF 2.5: JSF **2.2+**.
- SWF 3.0: JSF **4.0+**.
- SWF 4.0: JSF **4.1+**.

JSF 4 uses `jakarta.faces.*`. When migrating, check custom tag libraries, component libraries, Facelets, and `FacesServlet`. For Spring MVC–only projects, there is no need to pull in JSF just because Web Flow supports JSF.

### 6.2. Form Binding and Validation Must Be Tested Even When XML Is Unchanged

Partial view-state example:

~~~xml
<view-state id="enterDetails" view="booking/details" model="booking">
    <binder>
        <binding property="guestName" required="true" />
        <binding property="checkInDate" required="true" />
    </binder>
    <transition on="next" to="review"/>
</view-state>
~~~

This XML illustrates a **binding whitelist** for a form; it is not a complete flow definition. When moving from Spring 5 to 6 or 7, test:

1. Allowed properties bind; fields outside the list are not modified.
2. Date/time/number converters remain valid under the `ConversionService`/formatter configuration.
3. Model validators use the `javax.validation` or `jakarta.validation` namespace matching the generation.
4. Event `next` transitions to review only when binding/validation and actions meet policy.
5. Error messages render in the right locale; draft data stays in its designed scope.

Do not use compile success to conclude **binding/validation is already compatible**.

## 7. Practical Combination Matrix: Supported, Needs Verification, or Mismatched

| # | Application combination | Assessment | Reason / action |
| --- | --- | --- | --- |
| 1 | Java 8 + Spring 5.3 + Servlet `javax` + SWF 2.5 | **Legacy** | Same generation, but check support and SWF 2.5 patches |
| 2 | Java 17 + Boot 2.x/Spring 5.3 + SWF 2.5 | **Needs verification** | Java suffices for SWF 2.5; still check minor Boot/Spring/container support |
| 3 | Java 8 + Spring 6 + SWF 3.0 | **Platform mismatch** | Spring 6/SWF 3 requires Java 17+ |
| 4 | Java 17 + Spring 6 + Jakarta Servlet + SWF 3.0.2 | **Platform fit** | Right Spring 6 branch; check dependency tree and MVC/flow tests |
| 5 | Java 21 + Boot 3.x/Spring 6 + SWF 3.0.2 | **Needs verification** | Meets minimum Java; check minor Spring/Boot JDK 21 support and integrations |
| 6 | Java 17 + Spring 6 + `javax.servlet` + SWF 3 | **Platform mismatch** | Namespace mismatch; migrate Servlet/integrations to Jakarta |
| 7 | Java 17 + Spring 7 + Servlet 6.1 + SWF 4.0.2 | **Platform fit** | Matches baseline; check patches and integrations |
| 8 | Java 21 + Boot 4.x/Spring 7 + Servlet 6.1 + SWF 4.0.2 | **Platform fit** | Matches generation; still inspect dependencies and test behavior |
| 9 | Java 17 + Spring 7 + Servlet 5.0 + SWF 4 | **Platform mismatch** | SWF 4 requires Servlet 6.1 |
| 10 | Java 17 + Spring 6 + Servlet 6.0 + SWF 4 | **Platform mismatch** | SWF 4 has a Spring 7/Servlet 6.1 baseline |
| 11 | Java 17 + Spring 7 + Servlet 6.1 + SWF 3 | **Needs verification** | SWF 3 states Spring 6.0+, but SWF 4 is the line aligned with Spring 7 |
| 12 | Java 17 + Spring 6 + SWF 2.5 (`javax`) | **Platform mismatch** | Mixing Java EE/Spring 5 library with Spring 6/Jakarta |
| 13 | Java 17 + Spring 6 + SWF 3 + JSF 2.3 | **Platform mismatch** | SWF 3 Faces integration requires JSF 4.0+ |
| 14 | Java 17 + Spring 7 + SWF 4 + JSF 4.0 | **Platform mismatch** | SWF 4 Faces integration requires JSF 4.1+ |

**Note on labels:** "Needs verification" means there is not yet enough evidence to approve, **not** that it is broken. "Platform fit" does not replace integration tests either.

### 7.1. How to Handle Three Commonly Confused Situations

**Case A — Upgrading JDK while keeping Spring unchanged.** App moves from Java 8 to 17, still on Spring 5/Servlet `javax`. This is **not an upgrade to SWF 3**; the JDK axis changed, while the Framework/Servlet axes have not.

**Case B — Upgrading Spring Boot 2 to 3.** Boot 3 brings in Spring 6 and Jakarta. If SWF 2.5 or a plugin/filter using `javax` remains, that is a blocker; move to SWF 3 and migrate dependent integrations to Jakarta.

**Case C — Upgrading Boot 3 to 4.** Boot 4 moves to Spring 7 and Servlet 6.1. Align with SWF 4, check container, starters, and JSF if present; do not simply bump the BOM version and leave Web Flow 3 unassessed.

## 8. Patch and Support Lifecycle Matrix

API compatibility **does not equate to safe deployment**. For a module featuring form binding and expression language, Web Flow patches are especially important.

| Line | Reference source version | Relevant patch situation | Action |
| --- | --- | --- | --- |
| 2.5.x | `2.5.1.RELEASE` is the common OSS reference | CVE-2026-40985 affects `2.5.1.RELEASE` and earlier; `2.5.2` per advisory is only via enterprise support | Check valid support channel or build upgrade plan |
| 3.0.x | `3.0.2` | `3.0.0–3.0.1` affected; **3.0.2** is the OSS fix published June 10, 2026 | Choose an appropriately patched 3.0 release |
| 4.0.x | `4.0.2` (Nov 19, 2026) | `4.0.0` affected; **4.0.1** is the OSS fix, **4.0.2** is a newer release | Choose a patched 4.0 release; check subsequent release notes |

According to Spring's **June 10, 2026** announcement, **3.0.2** and **4.0.1** resolve:

- **CVE-2026-40985** — data binding issue when configuring the Unified EL parser under certain conditions.
- **CVE-2026-40986** — how JavaScript `RemotingHandler` could render a non-HTML response as HTML.

The CVE-2026-40985 advisory describes specific exploitation conditions, including configuring `WebFlowELExpressionParser`/`ELExpressionParser`, `useSpringBinding` disabled, and not declaring bound properties on the view-state. **Do not assume every app on the same version shares the same exploitability**, but every project must review the advisory to determine impact.

Sources: [Spring Security Advisory CVE-2026-40985](https://spring.io/security/cve-2026-40985/), [SWF 3.0.2 / 4.0.1 security release announcement](https://spring.io/blog/2026/06/10/spring-webflow-4-0-1-and-3-0-2-available-now/), [Spring Web Flow Releases](https://github.com/spring-projects/spring-webflow/releases).

Do not take `2.5.1.RELEASE` or `3.0.0` from an old tutorial as a production default. After identifying the right line, **choose a supported patched release** and cross-check current advisories for Spring, the Servlet container, Security, and JSF.

## 9. Artifacts and Dependencies to Inspect

| Artifact / component | Role | How to evaluate |
| --- | --- | --- |
| `org.springframework.webflow:spring-webflow` | Flow engine, states, transitions, MVC integration | 2.x/3.x/4.x version must match Spring/Servlet |
| `org.springframework.webflow:spring-faces` (when using JSF) | JSF integration | Match SWF generation and JSF version |
| `org.springframework:spring-core` | Spring core abstractions | Match Spring Framework 5/6/7 |
| `org.springframework:spring-context` | IoC, bean lifecycle | Aligned with `spring-core` |
| `org.springframework:spring-webmvc` | `DispatcherServlet`, handler mapping/adapter, binding | Aligned with main Spring Framework |
| Servlet API | Request, response, filter, session | `javax` for legacy 2.5; `jakarta` and required Servlet level for 3/4 |
| Bean Validation provider | Form/model validation | Use implementation matching namespace |
| Spring Security if used | Authentication/authorization, CSRF | Needs version compatible with current Spring generation |
| View engine/JSF | Renders screens and fragments | Check version, namespace, and implementation |

### 9.1. Maven: Inspecting Resolved Versions

~~~bash
mvn dependency:tree
mvn dependency:tree -Dincludes=org.springframework.webflow,org.springframework
mvn help:effective-pom
~~~

These commands reveal direct, transitive, and managed dependencies. `-Dincludes` quickly filters the two relevant groups; to inspect Servlet, Security, Jakarta/Javax APIs, and JSF, broaden the filter or inspect the full tree.

### 9.2. Gradle: Inspecting the Runtime Classpath

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --configuration runtimeClasspath --dependency spring-webflow
./gradlew dependencyInsight --configuration runtimeClasspath --dependency spring-webmvc
./gradlew dependencyInsight --configuration runtimeClasspath --dependency jakarta.servlet-api
~~~

These commands are **project inspection instructions**, not executed output from this lesson. For WARs with Servlet API in `provided` scope, you must inspect the **actual server**, because the local build runtime classpath may not reflect all libraries provided by the application server.

### 9.3. Spotting Conflicts in the Dependency Tree

Signals requiring action:

~~~text
spring-webflow:2.5.1.RELEASE
spring-webmvc:6.x
jakarta.servlet-api:5.0+
# Mixing javax generation (SWF 2.5) and Jakarta (Spring 6).

spring-webflow:4.0.2
spring-webmvc:7.x
javax.servlet-api:4.0
# Wrong Servlet namespace/API level for Spring 7/SWF 4.
~~~

The lines above are **hypothetical misconfiguration examples**, not actual tool output. When diagnosing, check **modules selected on the runtime classpath**, exclusions, version constraints, BOMs, and container-provided JARs; avoid looking only at `implementation` declarations.

## 10. Impact Matrix When Upgrading Web Flow Features

Switching framework lines can keep XML intact while altering flow behavior. Analyze each capability by its owner:

| Capability | Compatibility touchpoints | Required tests |
| --- | --- | --- |
| Opening flow | Spring MVC `HandlerMapping`, `FlowHandlerAdapter`, URL, and view | GET starts flow, enters right initial state |
| State navigation | Engine, event parsing, transition definitions | `next`, `back`, `cancel`, and invalid events |
| Form binding | MVC/SWF binder, converters, allowed properties | Valid case, missing fields, fields outside whitelist |
| Validation | Jakarta/Javax validation provider, Spring converters | Errors halt transition and show right messages |
| Subflow | Input/output mapping, state results, conversation | Subflow returns right event without losing data |
| `flowScope` / `viewScope` | Flow execution lifecycle | Draft retained/released at the right time |
| HTTP session | Servlet container, cookies, session store | Timeout, logout, multiple tabs, multi-node deployment |
| Auth / authorization | Spring Security + routes/flow actions | Unauthorized access and manually sent events blocked |
| View/Ajax rendering | ViewResolver, template engine, JSF, fragments | Full-page and partial rendering work properly |
| Error handling | Exception handler/listener, execution repository | Expired flow, failing action, safe restart |

### 10.1. One Flow to Test Across Three Generations

~~~mermaid
stateDiagram-v2
    [*] --> details
    details --> review: next
    details --> cancelled: cancel
    review --> details: back
    review --> confirm: submit
    confirm --> done: success
    confirm --> review: error
    done --> [*]
    cancelled --> [*]
~~~

A simple XML template illustrates the same logic:

~~~xml
<flow xmlns="http://www.springframework.org/schema/webflow">
    <var name="booking" class="com.example.booking.BookingDraft"/>

    <view-state id="details" view="booking/details" model="booking">
        <transition on="next" to="review"/>
        <transition on="cancel" to="cancelled"/>
    </view-state>

    <view-state id="review" view="booking/review">
        <transition on="back" to="details"/>
        <transition on="submit" to="confirm"/>
    </view-state>

    <action-state id="confirm">
        <evaluate expression="bookingService.save(booking)"/>
        <transition on="success" to="done"/>
        <transition on="error" to="review"/>
    </action-state>

    <end-state id="done" view="booking/done"/>
    <end-state id="cancelled" view="booking/cancelled"/>
</flow>
~~~

This is an **illustration**: `BookingDraft`, `bookingService`, views, converters, validators, and Web Flow MVC configuration must be created separately. The `success`/`error` event outcomes of the action must be returned by the service/action per contract; business errors do not automatically become an `error` event unless handled. When running on a specific SWF line, verify the XML schema and actual infrastructure.

To compare 2.x/3.x/4.x, build an **independent test environment for each line** without mixing JARs from multiple lines on the same classpath. Then compare:

1. Does the flow initialization request succeed?
2. Does the form retain and bind `booking` data correctly?
3. Do `next`/`back` events transition to the right states?
4. On validation failure, does the view keep data and show messages?
5. After `submit`, is the service called properly and is the write operation idempotent?
6. When the session times out, how is an old execution key handled?
7. If a user opens two tabs/flow executions, do states stay isolated?

Do not mutate transactional data just because "the flow reached the end". Confirmation must rely on invariants in the service/database.

## 11. Verification Workflow for an Unlisted Combination

~~~mermaid
flowchart TD
    A["Collect 5 values: JDK, Spring, Servlet, SWF, Boot/JSF"] --> B{"JDK meets minimum?"}
    B -->|"No"| X["Platform mismatch: upgrade runtime"]
    B -->|"Yes"| C{"Spring/Servlet match SWF baseline?"}
    C -->|"No"| Y["Platform mismatch: align framework/container"]
    C -->|"Yes"| D{"Namespaces and optional JSF/validation correct?"}
    D -->|"No"| Z["Fix or upgrade integration"]
    D -->|"Yes"| E["Inspect dependency tree + patches"]
    E --> F{"Clean resolution and no vulnerable version?"}
    F -->|"No"| G["Resolve version conflicts / security advisories"]
    F -->|"Yes"| H["Run flow integration tests"]
    H --> I{"States, events, binding, session pass?"}
    I -->|"No"| J["Analyze regression"]
    I -->|"Yes"| K["Candidate has compatibility evidence for deployment"]
~~~

Implementation steps:

1. **Record actual versions**: `java -version`, build files, BOM, dependency tree output, Servlet version provided by the container.
2. **Identify platform generation**: Spring 5/Java EE, Spring 6/Jakarta EE 9–10, or Spring 7/Jakarta EE 11.
3. **Select SWF line**: 2.5 legacy, 3.0 for Spring 6, 4.0 for Spring 7; check 2.0–2.4 per exact version.
4. **Cross-check optional modules**: Spring Faces, JSF, Bean Validation, Spring Security, view engine.
5. **Check patched versions**: advisories for SWF and the entire Spring stack.
6. **Test a minimal flow then real flows**: transitions, binding, sessions, subflows, and error scenarios.
7. **Document results**: approve/reject based on resolved versions and passing tests; log specific blockers if any fail.

## 12. Matrix Exercises with Answers

### Exercise 1 — Distinguish Three Causes of Incompatibility

Given three projects:

| Project | Configuration | Initial conclusion |
| --- | --- | --- |
| A | Java 11, Spring 6.0, SWF 3.0 | **Wrong JDK**: requires Java 17+ |
| B | Java 17, Spring 6.2, SWF 2.5.1, Tomcat 10 | **Wrong SWF/namespace generation**: SWF 2.5 uses `javax`, Spring 6 uses `jakarta` |
| C | Java 17, Spring 7.0, SWF 4.0.2, Servlet 6.0 | **Wrong Servlet baseline**: SWF 4 requires Servlet 6.1 |

Do not fix A by downgrading SWF alone to 2.5; that will conflict with Spring 6. You must decide the **entire platform combination**.

### Exercise 2 — Classify Using the Labels

Consider these combinations:

1. Java 17 + Spring 6.2 + SWF 3.0.2 + Jakarta Servlet 6.0.
2. Java 21 + Spring 7.0 + SWF 4.0.2 + Servlet 6.1.
3. Java 17 + Spring 7.0 + SWF 3.0.2 + Servlet 6.1.
4. Java 8 + Spring 5.3 + SWF 2.5.1 + Servlet 4.0.

**Suggested answers:** (1) and (2) are platform fits, still requiring tests; (3) needs verification, though SWF 4 is the branch aligned with Spring 7's baseline; (4) is a legacy combination requiring patch/support evaluation. Labels do not substitute for actual runtime verification.

### Exercise 3 — Spot Missing Migration Steps

An application has:

~~~text
JDK: 17
Spring Framework: 6.2.x
Spring Web Flow: 3.0.2
Servlet: Jakarta
JSF: 2.3 (javax.faces.*)
~~~

**Question:** What might an MVC-only flow not using JSF need to verify? If a flow uses JSF, what is the blocker?

**Answer:** For MVC-only, check the classpath to ensure JSF 2.3 is not pulled into runtime or affecting unnecessary beans/configs; if using JSF, SWF 3.0 requires **JSF 4.0+** and integration via `jakarta.faces.*`. You must upgrade the JSF implementation, component libraries, views, and `FacesServlet` configuration.

### Exercise 4 — Propose a Test Plan

For a system currently on Spring 5/SWF 2.5 with a 4-step order flow, JSF 2.2, and a 30-minute session timeout, build a testing sequence for moving to Spring 6/SWF 3:

| Order | Test group | Minimum evidence |
| --- | --- | --- |
| 1 | Java/Spring/Servlet | Java 17, Spring 6, unified Jakarta APIs |
| 2 | JSF | JSF 4.0+, compatible Spring Faces and component libraries |
| 3 | Wiring | Application context, flow registry/executor, MVC/JSF adapters active |
| 4 | Form | Values bind, validation errors trigger properly, no mass assignment |
| 5 | Navigation | Back/next/cancel and subflows stay in the right state |
| 6 | Session | Timeout, multiple tabs, refresh/back do not leak data |
| 7 | Business logic | Order confirmation enforces duplicate protection and access control |

## 13. Technical Checklist Before Deployment

- [ ] Clearly distinguished **2.0–2.4** from **2.5** when referring to "Web Flow 2.x".
- [ ] SWF version chosen based on **Spring Framework**, not JDK alone.
- [ ] Build and runtime JDK meet the baseline, with no bytecode exceeding runtime.
- [ ] Servlet container supports the required API level: **Servlet 6.1** for SWF 4.
- [ ] No mixing of `javax.servlet`/`jakarta.servlet` or `javax.faces`/`jakarta.faces`.
- [ ] Spring MVC, Core, and Context aligned within the same generation.
- [ ] If using Boot, inspected BOM, starters, and resolved SWF version.
- [ ] If using JSF, selected the minimum version matching each Web Flow line.
- [ ] Checked security versions and relevant CVEs.
- [ ] Flow passed tests for state/event/transition, subflows, binding/validation, and scope/session.
- [ ] Tested multiple tabs, timeouts, CSRF, access control, service exceptions, and duplicate submissions.
- [ ] Documented exact versions, dependency tree, test environment, and PASS results.

## 14. Official References

| Document | Used to verify |
| --- | --- |
| [Spring Web Flow 2.5.1 Reference](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/reference/htmlsingle/) | Java 8, Spring 5, Servlet 3.1, 2.4–2.5 history, JSF 2.2 |
| [Spring Web Flow 3.0.2 Reference](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/) | Java 17, Spring 6, JSF 4.0, MVC/flow integration |
| [Spring Web Flow 4.0.2 Reference](https://docs.spring.io/spring-webflow/docs/4.0.2/reference/) | Java 17, Spring 7 baseline, Servlet 6.1, JSF 4.1 |
| [Spring Framework Versions](https://github.com/spring-projects/spring-framework/wiki/Spring-Framework-Versions) | JDK, Java EE/Jakarta EE support by Spring line |
| [Spring Framework 6 Release Notes](https://github.com/spring-projects/spring-framework/wiki/Spring-Framework-6.0-Release-Notes) | Java 17 transition and `javax` to `jakarta` |
| [Spring Boot 4 System Requirements](https://docs.spring.io/spring-boot/4.0/system-requirements.html) | Spring 7, Java 17, Servlet 6.1, and containers |
| [Spring Web Flow Releases](https://github.com/spring-projects/spring-webflow/releases) | Released versions and dependency upgrades |
| [Spring Security Advisory CVE-2026-40985](https://spring.io/security/cve-2026-40985/) | Vulnerable versions and patched releases |

**Key takeaway:** **SWF 2.5 ↔ Spring 5/Java EE**, **SWF 3.0 ↔ Spring 6/Jakarta**, and **SWF 4.0 ↔ Spring 7/Servlet 6.1** are the three easy-to-remember platform pairings. Branches in **2.x before 2.5** must be checked individually by version. The matrix helps quickly eliminate invalid combinations; only the dependency tree, patches, and multi-step flow testing confirm the readiness of a real system.
