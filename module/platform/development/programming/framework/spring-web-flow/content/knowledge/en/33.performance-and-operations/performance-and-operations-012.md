# Development Configuration, Definition Reloading, and Operational Policies

In development environments, editing a transition and testing it immediately in the browser shortens the Spring Web Flow learning loop. In production operations, that same change can prevent a user sitting at the confirmation step from continuing, even while brand-new journeys work fine.

This lesson belongs to the **Performance and Operations** chapter of the **SPRING_WEB_FLOW** module. Its goal is to configure development mode in the right places, understand flow definition reloading mechanics, and establish deployment policies for multi-step journeys with states, events, subflows, scoped data, and active executions.

API examples use **Spring Web Flow 3.0.1** as a concrete baseline. Sections on deployment, session routing, and system observability represent recommended application design policies; they are not automatic features obtained merely by flipping a Web Flow flag.

## 1. Distinguishing Four Types of Changes

Before enabling hot reload, identify what actually needs to be updated:

| Change | Components Involved | What Must Not Be Assumed |
| --- | --- | --- |
| Editing XML state/transition definitions | Flow model, flow builder, and registry | All active executions migrate safely |
| Editing templates or message contents | View resolver, template engine, message source | Enabling flow development mode disables all UI caches |
| Editing Java services, validators, or DTOs | Classloader, bean/application context, build/deploy pipeline | Reloading XML reloads all Java classes |
| Changing session limits, repository, or routing | Flow executor, session store, and infrastructure | Reloading definitions syncs or migrates sessions across nodes |

A **flow definition** is the reusable blueprint for creating runs. A **flow execution** is a specific user's in-progress journey with its own state and data. Reloading a definition does not equal refreshing the page, clearing scopes, or converting old executions into the new structure.

For instance, renaming a state from `review` to `confirmDetails` is a control-flow structural change. Changing a paragraph on the review page is typically a presentation change. Both may look minor on screen, yet their risk to active sessions differs completely.

## 2. Configuring Development Mode on `FlowBuilderServices`

Web Flow provides development configuration on the flow builder services. With the Java builder, the method is `setDevelopmentMode(boolean)`; the default is `false`. [FlowBuilderServicesBuilder 3.0.1 API](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/config/FlowBuilderServicesBuilder.html)

Configuration must be wired along the proper chain:

```text
Environment configuration
    -> FlowBuilderServices
    -> FlowDefinitionRegistry
    -> FlowExecutor
    -> Spring MVC integration infrastructure
```

Creating a new services bean while leaving the registry pointing to another bean will not produce the expected behavior.

### Java Example with a Local-Only Policy

The `app.webflow.development` flag below is an **application-defined** property name. It is not a standard property that every Spring or Spring Boot application automatically treats as Web Flow config.

```java
package example.webflow;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;
import org.springframework.webflow.config.AbstractFlowConfiguration;
import org.springframework.webflow.definition.registry.FlowDefinitionRegistry;
import org.springframework.webflow.engine.builder.support.FlowBuilderServices;
import org.springframework.webflow.executor.FlowExecutor;

@Configuration
public class WebFlowConfiguration extends AbstractFlowConfiguration {

    @Bean
    public FlowBuilderServices flowBuilderServices(Environment environment) {
        boolean development = environment.getProperty(
                "app.webflow.development", Boolean.class, false);
        String[] activeProfiles = environment.getActiveProfiles();
        boolean localOnly = activeProfiles.length == 1
                && "local".equals(activeProfiles[0]);

        if (development && !localOnly) {
            throw new IllegalStateException(
                    "Web Flow development mode may only be enabled when the sole active profile is local");
        }

        return getFlowBuilderServicesBuilder()
                .setDevelopmentMode(development)
                .build();
    }

    @Bean
    public FlowDefinitionRegistry flowRegistry(FlowBuilderServices services) {
        return getFlowDefinitionRegistryBuilder(services)
                .addFlowLocation(
                        "classpath:/flows/booking/booking-flow.xml", "booking")
                .addFlowLocation(
                        "classpath:/flows/address/address-flow.xml", "address")
                .build();
    }

    @Bean
    public FlowExecutor flowExecutor(FlowDefinitionRegistry registry) {
        return getFlowExecutorBuilder(registry).build();
    }
}
```

Both flow IDs are registered explicitly to avoid relying on path-based ID derivation conventions. `FlowDefinitionRegistryBuilder` wires services and registers resources alongside IDs. [FlowDefinitionRegistryBuilder API](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/config/FlowDefinitionRegistryBuilder.html)

The snippet shows Web Flow configuration; the app still needs `DispatcherServlet`, handler mapping/adapter, view technology, and appropriate dependencies. If your project already defines a custom conversion service, validator, or `ViewFactoryCreator`, attach them to the same services configuration.

The "sole active profile is local" rule is a policy choice in this example to reject even mixing `local` with `prod`. Teams may permit a different set of environments, but must express and test that guard explicitly.

Example Spring `Environment` values when running locally:

```properties
spring.profiles.active=local
app.webflow.development=true
```

In production:

```properties
spring.profiles.active=prod
app.webflow.development=false
```

These lines show illustrative settings, not an automatic file-loading mechanism. In plain Spring, the application must register an appropriate property source or supply system properties; on another config platform, use its loading mechanism. Never create an arbitrary `.properties` file and assume it was read.

### XML and Direct Method Names on Services

When using the `webflow-config` XML namespace, the corresponding fragment is:

```xml
<webflow:flow-builder-services id="flowBuilderServices" development="true"/>

<webflow:flow-registry id="flowRegistry"
                       flow-builder-services="flowBuilderServices">
    <webflow:flow-location path="/WEB-INF/flows/booking/booking-flow.xml"
                           id="booking"/>
</webflow:flow-registry>
```

This fragment assumes namespaces/schemas are declared in a complete config file. When instantiating `FlowBuilderServices` directly rather than via the builder, the setter is `setDevelopment(true)`. Documentation also describes development mode for definition changes and dependent resources like message bundles. [System Setup Documentation](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/reference/html/system-setup.html)

Do not mix both Java and XML variants just to enable the same service. Specifically, XML setting `true` lacks the Java example's profile guard; XML-based apps must enforce their own environment policy.

## 3. Understanding When Detection and Reloading Happen

In the 3.0.1 `DefaultFlowHolder` implementation, fetching a definition may build the flow the first time. For an already-built definition, the holder checks development mode and whether watched resources changed before rebuilding. Get/refresh methods on this holder are synchronized on the same object. [DefaultFlowHolder Source](https://raw.githubusercontent.com/spring-projects/spring-webflow/v3.0.1/spring-webflow/src/main/java/org/springframework/webflow/engine/builder/DefaultFlowHolder.java)

Conceptual model:

```text
Fetch a flow definition
    If not yet built: build the definition
    If already built and in development mode:
        Check resources watched by the builder
        If changed: rebuild the definition
    Return definition to caller
```

This leads to three practical consequences:

- Do not treat development mode as a background file watcher guaranteeing instant updates on every IDE save.
- The request or lookup that triggers a rebuild incurs extra latency.
- A holder being thread-safe within one JVM does not mean a whole cluster of nodes switches versions atomically.

### Source Files May Differ from Runtime Resources

Suppose you edit:

```text
src/main/resources/flows/booking/booking-flow.xml
```

Yet the running application reads a copy in the build output directory. If your IDE hasn't copied the updated resource yet, Web Flow still sees the old copy. With packaged artifacts, editing a file outside the source tree certainly won't update resources inside a JAR/WAR.

When reloads do not appear, verify the runtime resource path before cranking up logs or restarting repeatedly.

In `XmlFlowModelBuilder` 3.0.1, XML change detection relies on resource timestamps; if timestamps are unavailable, do not expect the builder to detect every edit. [XmlFlowModelBuilder Source](https://raw.githubusercontent.com/spring-projects/spring-webflow/v3.0.1/spring-webflow/src/main/java/org/springframework/webflow/engine/model/builder/xml/XmlFlowModelBuilder.java)

### Editing a Registered Flow vs. Adding a New Flow

In the registry builder implementation used here, pattern-matched resources are registered when the registry is built. Enabling development mode does not mean directories are continuously rescanned to auto-register newly created flows. [FlowDefinitionRegistryBuilder Source](https://raw.githubusercontent.com/spring-projects/spring-webflow/v3.0.1/spring-webflow/src/main/java/org/springframework/webflow/config/FlowDefinitionRegistryBuilder.java)

If adding flows or changing ID derivation rules, inspect registration lists and registry initialization. If editing a subflow, exercise the call path into that subflow rather than just opening the parent flow and checking its first page.

### Explicit Refresh Is an SPI, Not a Default Admin Endpoint

`FlowDefinitionHolder` exposes a `refresh()` method and can throw definition-building errors. [FlowDefinitionHolder API](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/definition/registry/FlowDefinitionHolder.html)

However, `FlowDefinitionRegistry` in this version does not expose a blanket `registry.refreshAll()` method or built-in HTTP reload endpoint. Do not invent or infer such APIs just because holders support refresh. [FlowDefinitionRegistry Source](https://raw.githubusercontent.com/spring-projects/spring-webflow/v3.0.1/spring-webflow/src/main/java/org/springframework/webflow/definition/registry/FlowDefinitionRegistry.java)

If an application builds its own admin mechanism, that design requires an explicit update contract, authorization, and legacy-execution policy. Never call `refresh()` on the hot path of every request as a substitute for deployment.

## 4. Practicing Reloads Locally

A quick local exercise should use a change that triggers no side-effecting services, such as adding identifying metadata to the definition:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
        https://www.springframework.org/schema/webflow/spring-webflow.xsd">
    <attribute name="revision" value="local-r1"/>

    <view-state id="details">
        <transition on="next" to="review"/>
    </view-state>

    <view-state id="review">
        <transition on="confirm" to="completed"/>
    </view-state>

    <end-state id="completed"/>
</flow>
```

This is a minimal flow definition; view technology is configured separately by the application. The `revision` metadata is a custom label, not an automatic Web Flow versioning feature.

Practice steps:

1. Start locally with development enabled and confirm the registry uses the right services bean.
2. Fetch the `booking` definition and read the `revision` attribute to confirm runtime uses `local-r1`.
3. Change the attribute to `local-r2`, ensuring the runtime resource is updated.
4. Perform a lookup or start a new journey using the application's normal registry path.
5. Verify the new revision and step through the target transition.
6. Introduce an XML syntax error locally, observe the build error, fix it, and verify recovery.

You can read metadata in internal diagnostic code:

```java
Object revision = flowRegistry.getFlowDefinition("booking")
        .getAttributes().get("revision");
```

Never put debug screens or internal revisions into end-user journeys. Developer logs/diagnostics are enough.

Then repeat with an execution already paused at `review` before the edit. Compare the old execution's behavior against a fresh journey, especially when changing state IDs, events, or models. The goal is recognizing reload limitations, not assuming every edit is automatically compatible.

## 5. Why Can Reloading Affect Running Executions?

A user opens the review page on version R1. While they think, the system switches to R2:

```text
R1: details -> review -> completed
R2: details -> confirmDetails -> completed
```

The old execution may still hold state ID `review`, model data, and subflow info per R1. When restoring the execution from storage, the runtime must rebind definition/state references.

In `FlowExecutionImplFactory` 3.0.1, restoration resolves root and subflow states by saved state ID against the supplied/looked-up definitions. Hence, deleting or renaming a state can prevent the old execution from restoring as before. [FlowExecutionImplFactory Source](https://raw.githubusercontent.com/spring-projects/spring-webflow/v3.0.1/spring-webflow/src/main/java/org/springframework/webflow/engine/impl/FlowExecutionImplFactory.java)

This is an inference of compatibility risk from the restoration mechanics, not a claim that every repository and request selects R2 identically. Repositories, locators, and deployment strategies govern which definition is supplied during restoration.

| Change Type | Example Risk to R1 Executions |
| --- | --- |
| Rename/remove state ID | Saved state no longer exists |
| Change event fired by form | R1 page sends `confirm`, R2 only handles `submit` |
| Change DTO type or structure | Fails to deserialize or lacks fields required by new actions |
| Rename subflow inputs/outputs | Parent and child no longer share a matching contract |
| Change validators or binders | Legacy data fails new processing rules |
| Change services/beans or templates | Definition builds fine, yet execution/rendering fails |

Keeping the same state ID still does not guarantee compatibility: that state's action may now require an attribute missing from legacy scopes. Keeping `serialVersionUID` also does not resolve changes in data semantics.

Hot reload does not automatically migrate `flowScope`, `conversationScope`, or subflow state. To resume legacy executions on a new build, the app needs an explicit compatibility policy tested with data genuinely produced by the old build.

## 6. Choosing Policies by Environment and Release Type

A sensible default policy for many apps is allowing reloads locally while using immutable artifacts in production. Document exceptions explicitly instead of letting direct file edits become a routine deployment habit.

| Environment | Development | Flow Definitions | Purpose |
| --- | --- | --- | --- |
| Local | Can be enabled | Editable resources with identifiable runtime build | Shorten development feedback loop |
| Standard CI tests | Disabled | Fixed artifact | Prove identical inputs run against identical definitions |
| Reload-specific CI tests | Intentionally enabled | Controlled changing fixtures | Specifically verify reload mechanics and error handling |
| Release-rehearsal staging | Disabled, mirrors production | Exact candidate release artifact | Verify deploys and cross-version execution resumption |
| Production | Disabled by default policy | Artifact with pinned revision | Maintain reproducible behavior and rollbacks |

Disabling development mode only turns off resource-change checking; it does not block application code from calling custom admin APIs or replacing registries. Immutability also depends on packaging and deployment practices.

### Option A: Compatible Release Resuming Old Executions

Usable when R2 is proven to read and process state created by R1. Verify states, events, scopes, DTOs, subflows, and persistence layers.

For example, updating guidance copy has a smaller blast radius than adding a required field right before confirmation. Even so, confirm new templates read old models and users understand what they are confirming.

### Option B: Let Old Executions Finish on the Old Version

Keep an instance pool or definition serving R1 for started journeys while routing new journeys to R2. The policy must handle two paths:

- **Admission:** are new root flows still allowed to start on R1?
- **Resume:** which runtime still able to read R1 executions receives their continuation requests?

Simply removing R1 nodes from the load balancer can sever resume paths. To drain journeys, preserve proper routing for legacy sessions during an agreed window while halting new journey launches on the legacy pool.

Graceful shutdown waiting for in-flight HTTP requests does not mean waiting minutes for users to complete open forms. Separately define execution retention windows, cutoff criteria for retiring the old version, and handling for journeys exceeding the deadline.

Sticky sessions can route back to an old node while it stays alive. They do not replace session storage, failover, serializer compatibility, or plans for when that node dies.

### Option C: Maintain Versioned Flow IDs

Applications can register names such as:

```text
booking-v1 -> address-v1
booking-v2 -> address-v2
```

The old root flow explicitly invokes the old subflow; the new root invokes the new subflow. Entry points for new users select the current version per application policy.

Do not rename only the root to `booking-v2` while letting both it and `booking-v1` call a shared `address` whose contract shifts over time. Control the entire dependency graph involved.

Versioned flow IDs do not automatically isolate Java classes, services, or database schemas. Both coexisting versions still share underlying resources. Also restrict direct launches of legacy flow IDs once the product forbids new journeys on the old version.

### Option D: Terminate Continuation and Offer Controlled Restart

For incompatible changes and short journeys, you may stop resuming legacy executions, show clear messaging, and start a fresh journey. This is a product/operations decision requiring clarity on which data recovers from durable drafts and which must be re-entered.

Never automatically replay an old execution's confirmation event into a new flow. If the prior attempt might already have recorded a payment or booking, reconcile business state before allowing retries.

## 7. Pre-Building Critical Definitions Before Serving Traffic

Registering resources does not mean every definition has been built and every execution path works. A defect may surface only when a user first touches a rarely used flow.

You can force lookups of critical flows during production startup and verify each definition's effective mode. `FlowDefinition.inDevelopment()` indicates whether a definition is in development mode. [FlowDefinition API](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/definition/FlowDefinition.html)

Additional configuration example reusing the registry from Section 2:

```java
package example.webflow;

import org.springframework.beans.factory.SmartInitializingSingleton;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;
import org.springframework.webflow.definition.FlowDefinition;
import org.springframework.webflow.definition.registry.FlowDefinitionRegistry;

@Configuration
@Profile("prod")
public class ProductionFlowVerification {

    @Bean
    public SmartInitializingSingleton verifyRequiredFlowDefinitions(
            FlowDefinitionRegistry registry) {
        return () -> {
            for (String flowId : new String[] {"booking", "address"}) {
                FlowDefinition definition = registry.getFlowDefinition(flowId);
                if (definition.inDevelopment()) {
                    throw new IllegalStateException(
                            "Flow must not run in development mode in production: "
                                    + flowId);
                }
            }
        };
    }
}
```

`SmartInitializingSingleton` provides a callback after normal singleton instantiation finishes. Register and initialize this verification bean eagerly—never mark it lazy so it only runs after serving user traffic. [SmartInitializingSingleton API](https://docs.spring.io/spring-framework/docs/6.0.23/javadoc-api/org/springframework/beans/factory/SmartInitializingSingleton.html)

The list `booking`, `address` is this example's contract. Real applications must enumerate all mandatory root flows and subflows, including dynamically selected flows not visible from the landing page.

Limitations of this step:

- It catches build errors on listed definitions and misconfigured development flags.
- It does not execute every transition, render every template, or validate input data across every branch.
- It does not prove R2 can restore R1 snapshots.
- It does not prove external services or databases stay healthy after startup checks.

Combine pre-building with functional tests and proper readiness checks. Never configure liveness probes to launch journeys or rebuild definitions repeatedly; doing so creates side effects and distorts system load.

## 8. Performance: Measuring Lookup, Change Checks, and Rebuilds Separately

A simple model for reasoning about definition lookup latency:

```text
Lookup time
    = cost to fetch existing definition
    + cost to check resources if development path performs checks
    + cost to rebuild if initial build or refresh is needed
    + wait time for tasks contending on related resources
```

This is an analytical model, not a universal timing formula for every app. Costs depend on definition count, dependencies, resource types, I/O, parsers, flow context creation, and concurrency.

Compare at least three request groups:

| Group | Measurement Question |
| --- | --- |
| Lookup after build with no changes | How much does the steady-state path cost? |
| First use of a flow | Does build cost create a latency spike? |
| Requests after local edits | Which requests suffer check and rebuild overhead? |

Never claim "development mode always slows things down by X%" without measuring your exact setup. If p99 rises after a release, separate flow-building time from service calls, database queries, execution locks, and template rendering.

Application metrics you can design:

| Signal | Operational Meaning |
| --- | --- |
| Definition build time by flow/release | Spots overly slow builds or unexpected rebuilds |
| Definition build/lookup error counts | Spots missing resources, invalid XML, or broken dependencies |
| Execution restore/deserialization error counts | Spots incompatibilities or session/repository issues |
| Journey starts, completions, cancellations, and expirations | Assesses user impact and drain plans |
| Age and count of executions still needing service | Decides when legacy support can retire |
| App revision and active development config | Correlates symptoms to specific rollouts |

These are instrumentation suggestions, not built-in default Web Flow metrics. For labels, stick to bounded-cardinality values like flow ID and release. Never use execution keys or user IDs as metric labels, as they explode cardinality and risk leaking session details.

Session counters also do not automatically equal unfinished journeys: one HTTP session may hold multiple executions, and executions may be evicted by storage limits. Explicitly define measurement semantics and limits for operational decisions.

## 9. When Definitions Must Be Updated at Runtime

Some systems require updates outside normal deploy cycles. In those cases, you need a custom application-designed mechanism; development mode does not solve operational workflows on its own.

A design evaluable along this chain:

```mermaid
flowchart TD
    A[Versioned definition bundle] --> B[Validate XML and dependencies]
    B --> C[Build and test isolated from user traffic]
    C --> D[Select policy for legacy executions]
    D --> E[Publish new revision with control]
    E --> F[Monitor nodes and new journeys]
    F --> G{Results meet requirements?}
    G -->|Yes| H[Continue rollout]
    G -->|No| I[Stop routing new journeys to faulty revision]
    I --> J[Reconcile and execute rollback plan]
```

Decisions to clarify explicitly:

1. Which revision/digest identifies the definition bundle, and which Java code/schema accompanies it?
2. Where do nodes fetch the bundle, and how do they verify the active revision?
3. Who is authorized to trigger updates, and how are operations audited?
4. When do new requests switch to the new revision?
5. Which definitions do legacy executions keep using, and for how long?
6. If one node fails to update, how do routing and rollout state react?
7. Do rollback conditions cover executions created under the new revision?

If definitions reside in mutable storage, avoid publishing half-written files or mismatched old/new dependencies. Atomic publication must match actual storage semantics. An atomic file rename on one host does not atomically switch an entire cluster simultaneously.

Never promise "if the new XML fails, all requests automatically fall back to the old version" solely because a holder variable might retain an old reference. Test build failures, secondary dependencies, and post-failure lookup paths in your exact update mechanism. Last-known-good fallback must be explicitly designed and proven.

Never expose a public reload endpoint merely for operational convenience. Real admin mechanisms must be authenticated/authorized and record revisions, outcomes, and audit trails—never part of end-user navigation.

## 10. Rollbacks Must Account for Sessions, Data, and Subflows

Restoring the R1 artifact after R2 fails does not automatically revert all users to R1 state. The cluster may already contain:

- R1 executions still waiting on users.
- R2 executions holding new states or DTOs.
- Business records written by R2 actions.
- Subflows started under a different version than their root if definition policies were inconsistent.

Consequently, rollback plans must address both R2 reading R1 and R1 reading R2 if reverting to the older build is expected. If backward reads are unsupported, provide isolated handling or controlled termination for R2-created executions.

Repositories restoring executions must rebind to runtime definitions and state; never treat snapshots as self-contained applications independent of deployed code. [FlowExecutionStateRestorer Contract](https://raw.githubusercontent.com/spring-projects/spring-webflow/v3.0.1/spring-webflow/src/main/java/org/springframework/webflow/execution/repository/support/FlowExecutionStateRestorer.java)

For example, if R2 adds data requiring a new database column, rolled-back Java code may still need to tolerate that column during transition. Schema compatibility policies belong with the release plan; disabling development mode is no substitute.

For side-effecting actions, track results via durable business identifiers. Execution keys are journey continuation tokens, never the sole defense against duplicate orders or double payments.

## 11. Runbook When Users Cannot Continue After a Change

First classify the failure instead of immediately restarting every node:

| Error Category | Evidence to Check | Action Path |
| --- | --- | --- |
| Flow ID not found | Active registry, revision, registration path | Fix deployment/registration and routing |
| Definition build error | XML/runtime resources, dependencies, stack trace | Halt rollout expansion; restore verified artifact |
| State not found on restore | Saved state ID and active definition | Apply compatibility/versioning policy or controlled recovery |
| Model deserialization error | DTO/classloader version and stored payload | Check serializer compatibility; never tweak UIDs blindly to silence errors |
| Old page sends unsupported event | Open form, event, and flow version | Maintain event compatibility or guide restart per policy |
| Execution not found | Session, repository, timeout/eviction, and routing | Distinguish expected expiration from deploy-induced session loss |
| Resumes, yet action fails | Scopes, required fields, and services | Investigate data contracts, not just reload config |

An actionable response sequence:

1. Identify flow ID, state or user-visible step, node revision, and release timestamp.
2. Compare error rates between new journeys and journeys started prior to the release.
3. Stop routing new journeys to the faulty revision if the rollout is causing impact.
4. Check whether business outcomes were already created before advising retries.
5. Choose resuming on the compatible build, reloading a durable draft, or restarting per published policy.
6. Monitor recovery rates, recurring errors, and duplicate outcomes afterward.

Diagnostic logs should capture flow ID, revision, node, and correlation ID. Avoid exposing full forms, cookies, or execution URLs in user error messages. Recovery prompts must clarify actionable next steps without promising data was saved unless verified.

Never automatically replay a `confirm` event after an ambiguous timeout error. Confirmation may have succeeded in the service even though the browser never received the response.

## 12. Testing Policies Before Going to Production

A local reload test and a cross-version deployment test answer two different questions. Define separate expectations for each:

| Scenario | Predefined Expected Outcome |
| --- | --- |
| Local development enabled and runtime resource edited | New lookups/journeys observe changes per chosen mechanism |
| Local source edited without copying resource | Diagnose that runtime still uses old copy |
| Development accidentally enabled in production | Config rejected or startup verification catches it before serving traffic |
| Critical subflow missing | Startup/functional tests catch it before users hit it |
| Faulty new definition built | Rollout/update reports failure clearly without silently claiming success |
| R1 execution at review while runtime switches to R2 | Resumes cleanly, routes to isolated R1, or restarts per policy |
| R1 execution inside a subflow | Root/subflow and input/output data stay consistent |
| Resume request routed to another node | Session reads cleanly per design or recovers with proper notice |
| Rollback after R2 executions exist | R2 executions handled per verified plan |
| Timeout at confirmation step | Outcome reconciled with zero duplicate side effects |

For true compatibility tests, create the execution with **artifact R1**, persist it with the real session/repository configuration, and resume using the configuration chosen for R2. Constructing a "legacy-like map" inside R2 unit tests is helpful at the unit level, yet never proves R1 deserialization and restoration work.

Browser scenarios should also keep an R1 page open across the version switch, because that page still carries old events, hidden fields, and execution URLs. Tests that only launch fresh flows post-deploy miss this entire class of bugs.

Suggested practice exercise: enable development mode locally only, use a `revision` attribute to observe runtime definitions, and then simulate renaming a state while an execution is paused there. After observing the error, pick one of the policies in Section 6 and write concrete expectations for new journeys, legacy journeys, subflows, and rollbacks. The goal is knowing precisely when the system reloads definitions and how it treats users mid-journey.
