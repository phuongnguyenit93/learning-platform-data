# Identifying Which Bean, Proxy, Processor, or Solver Actually Executes

In a declarative application, configuration typically describes only the components you want to use. At runtime, the dependency injection container, proxy, decorator, factory, processor chain, or engine may determine the concrete objects and execution path. Therefore, looking at an annotation or a single line of configuration is not enough to conclude which component actually handles a request.

For example, code injects a PricingService interface. The container may return a bean named discountPricingService, yet that object is a transactional proxy; the proxy invokes a target created by a factory, and the target delegates part of its calculation to a rule engine. If you only check class names in a stack trace, you may see a proxy or wrapper without knowing which business logic actually ran.

To debug accurately, trace across three layers:

1. **Configuration and registration:** which beans, providers, processors, or solvers are eligible?
2. **Selection and wrapping:** which component did the container/factory select, and which proxies or decorators wrap it?
3. **Actual execution:** which object receives the call, which interceptors run, and which engine/algorithm processes the data and produces the result?

The goal is to gather runtime evidence for a specific execution, link it to a request or trace ID, and explain why that selection happened.

## 1. Distinguishing Definition, Instance, Proxy, and Target

In dependency injection, four concepts are frequently lumped together as "bean", yet they answer different questions.

| Concept | Meaning | Diagnostic Question |
|---|---|---|
| Bean definition | Metadata describing how the container creates the bean | Which bean was registered and from which configuration? |
| Bean instance | The object managed or returned by the container | Which instance is being injected? |
| Proxy/decorator | An intermediary object wrapping calls | Which interceptors, transactions, caching, or retries wrap it? |
| Target | The object executing logic behind the proxy | Which class actually runs the business logic? |

A bean might not use a proxy. A proxy may wrap a single target or an interceptor chain. A factory may create instances per scope or per request. A service may further invoke another processor or engine.

### Call Path Diagram

~~~text
Consumer
   |
   v
Injected reference
   |
   v
Proxy / Decorator
   |
   +--> Security interceptor
   |
   +--> Transaction interceptor
   |
   +--> Cache / Retry / Metrics interceptor
   |
   v
Target service
   |
   v
Processor router
   |
   +--> Processor A
   +--> Processor B
   +--> Processor C
   |
   v
DSL / Query / Constraint engine
   |
   v
Selected backend or solver
   |
   v
Result
~~~

This is a conceptual diagram. Interceptor and processor ordering depends on actual configuration. Never infer execution order solely from an illustration.

## 2. Starting from the Actual Call Site

When an incorrect result or unexpected behavior appears, first identify:

- Which request, message, job, or test case triggered the behavior?
- Which entry point received it?
- Which interface was called?
- Which bean or component was injected into the consumer?
- Did the call pass through a proxy?
- Did any router, factory, or provider pick the downstream implementation?
- Which engine/backend produced the result?

A good starting point is generating a correlation ID or trace ID for the execution. Every related log and span should carry that same ID so logs from concurrent requests do not mix.

### Recording Context for a Single Run

~~~text
traceId: 8f3a...
requestId: req-2041
consumer: CheckoutFacade
injectedBean: pricingService
proxyType: JDK dynamic proxy
targetType: DiscountPricingService
processor: SeasonalDiscountProcessor
engine: pricing-rule-engine
engineVersion: 3.4
planId: plan-91
~~~

The names and IDs above are illustrative. In real applications, record only the values needed for diagnosis; avoid logging personal data, tokens, secrets, or entire business payloads.

## 3. Identifying Which Beans Were Registered

In Spring, beans can originate from many sources:

- Classes annotated with @Component, @Service, or @Repository.
- Methods annotated with @Bean inside @Configuration classes.
- Auto-configuration from dependencies.
- Conditional configuration based on properties, classpath, or other beans.
- Imported configurations.
- FactoryBean or custom BeanFactory implementations.
- Dynamic registration via BeanDefinitionRegistry.

A class name in source code does not reveal the final set of bean definitions. A new dependency can introduce auto-configuration; a profile or property can cause a bean to be registered or skipped.

### Inspecting BeanDefinitions

In Spring, you can use ConfigurableListableBeanFactory to inspect bean names matching a type and their definition metadata:

~~~java
ConfigurableListableBeanFactory factory =
    ((ConfigurableApplicationContext) context).getBeanFactory();

String[] names =
    factory.getBeanNamesForType(
        PricingService.class,
        true,
        false
    );

for (String name : names) {
    BeanDefinition definition =
        factory.getBeanDefinition(name);

    log.info(
        "beanName={}, beanClass={}, factoryBean={}, factoryMethod={}, scope={}, primary={}, resource={}",
        name,
        definition.getBeanClassName(),
        definition.getFactoryBeanName(),
        definition.getFactoryMethodName(),
        definition.getScope(),
        definition.isPrimary(),
        definition.getResourceDescription()
    );
}
~~~

This is an illustrative example; verify the ApplicationContext type and FactoryBeans in your specific application. Passing allowEagerInit=false avoids eagerly initializing FactoryBeans just to probe types, though it may miss products if a factory does not declare its object type prior to initialization. If you need a complete list, weigh that trade-off in a controlled environment.

### Distinguishing a FactoryBean from Its Product

In Spring, when a bean is created by a FactoryBean, looking up by the regular bean name normally returns the product object created by the factory. Prefix the bean name with & to request the FactoryBean itself. When investigating, note clearly whether you are inspecting the factory or the product; the two objects can have different classes, lifecycles, and proxies.

Illustrative example:

~~~java
Object product = context.getBean("pricingClient");
Object factory = context.getBean("&pricingClient");

log.info("productType={}", product.getClass().getName());
log.info("factoryType={}", factory.getClass().getName());
~~~

Not every bean is a FactoryBean. Use this convention only when the definition is actually produced by a FactoryBean.

### Reading Metadata Before Fetching Instances

When inspecting configuration, prefer reading BeanDefinitions first. Calling context.getBean(name) can initialize lazy beans, run constructors, invoke factory methods, or open connections to external systems. Simply "checking" could trigger side effects.

If you need to retrieve an instance, do so in a test environment or controlled diagnostic path, and know whether the bean initializes external resources.

### Metadata Fields to Inspect

- Bean name and aliases.
- Bean class or predicted type.
- Factory bean and factory method.
- Resource/configuration source.
- Scope: singleton, prototype, request, session, or custom.
- Primary flag.
- Qualifier metadata.
- Lazy initialization.
- Depends-on and dependency chain if needed.

Not all metadata sits in one simple field. Qualifiers, conditions, and registration sources may require consulting dedicated APIs or reports.

## 4. Understanding How Spring Selects a Bean for Injection

Suppose there are two implementations:

~~~java
public interface PricingService {
    Price quote(Order order);
}

@Service
class StandardPricingService implements PricingService {
    // ...
}

@Service
@Primary
class DiscountPricingService implements PricingService {
    // ...
}
~~~

When injecting a single PricingService without another qualifier, @Primary normally prioritizes DiscountPricingService among matching candidates.

### Qualifiers Narrow Candidates

~~~java
@Service
class CheckoutFacade {
    private final PricingService pricingService;

    CheckoutFacade(
        @Qualifier("standardPricingService")
        PricingService pricingService
    ) {
        this.pricingService = pricingService;
    }
}
~~~

Qualifiers select beans matching the corresponding metadata/qualifier. Do not assume @Primary always overrides every qualifier; qualifiers filter candidates before remaining resolution rules apply.

### @Primary Does Not Order Collections

When injecting List<PricingService> or Map<String, PricingService>, the container typically populates all matching beans into the collection. @Primary primarily resolves a single dependency; collection ordering can depend on @Order, Ordered, or registration order.

Never rely on @Primary to infer which processor runs first in a chain.

### @Order and Ordering

@Order/Ordered can influence ordering in certain collection injections or framework sorting mechanisms. It is not a universal guarantee that every bean is invoked in that order across all APIs.

Check where the collection is consumed and where the chain is built. A router may re-sort, filter candidates, or pick exactly one implementation based on conditions.

### Profiles and Conditions

@Profile, @ConditionalOnProperty, @ConditionalOnClass, and other conditions determine whether a bean exists in the context.

If an expected implementation is missing:

1. Confirm active profiles.
2. Check effective property values after configuration source precedence applies.
3. Verify relevant dependencies/classpath entries.
4. Inspect the condition evaluation report if using Spring Boot.
5. Check whether the bean was replaced or excluded by another configuration.

Do not read only the default YAML file. Effective values may be overridden by environment variables, command-line arguments, config servers, profile-specific files, or test properties.

## 5. Using Spring Boot Actuator and the Condition Report

In Spring Boot applications, certain Actuator endpoints (typically under /actuator/) help inspect the context:

- beans: list of beans and dependencies reported by the container.
- conditions: evaluation outcomes for auto-configuration conditions.
- mappings: web application handler mappings.
- configprops: bound configuration properties.

Endpoints must be properly enabled/exposed and protected with authentication and authorization. Never expose them publicly in production without assessing the risks of leaking configuration, classpath, or internal structure.

The condition report is especially helpful when auto-configuration fails to create an expected bean. It shows which conditions matched or failed, helping pinpoint the reason instead of guessing from class annotations.

### When Endpoints Are Disabled

Avoid enabling all endpoints just for temporary production troubleshooting. Instead, you can:

- Use a diagnostic profile in staging.
- Enable temporarily with tight network access restrictions.
- Use selective startup logging.
- Use test ApplicationContexts to verify wiring.
- Build a diagnostic command that outputs only needed metadata.

Once the investigation finishes, revert temporary settings and confirm sensitive endpoints are no longer exposed.

## 6. Checking Whether an Injected Object Is a Proxy

An injected bean may be a proxy. Therefore, the runtime class of the reference is not necessarily the target class.

Spring AOP typically uses:

- JDK dynamic proxies when proxying interfaces.
- CGLIB subclass proxies when proxying classes or when configured to do so.

Other proxy mechanisms can also come from frameworks, client libraries, or application code.

### Checking Proxies with Spring APIs

~~~java
Object bean = context.getBean("pricingService");

Class<?> runtimeClass = bean.getClass();
Class<?> targetClass = AopUtils.getTargetClass(bean);

log.info("runtimeClass={}", runtimeClass.getName());
log.info("targetClass={}", targetClass.getName());
log.info("isAopProxy={}", AopUtils.isAopProxy(bean));
log.info("isJdkProxy={}", AopUtils.isJdkDynamicProxy(bean));
log.info("isCglibProxy={}", AopUtils.isCglibProxy(bean));
~~~

AopUtils.getTargetClass identifies the target class in many Spring AOP cases. For custom proxies or complex target sources, cross-check results against configuration and runtime traces.

Never inspect bean.getClass() and immediately conclude that class is the business implementation.

### Inspecting Advisors/Interceptors on a Proxy

For Spring proxies implementing Advised, you can inspect advisors:

~~~java
if (bean instanceof Advised advised) {
    for (Advisor advisor : advised.getAdvisors()) {
        log.info(
            "advisor={}, advice={}",
            advisor.getClass().getName(),
            advisor.getAdvice().getClass().getName()
        );
    }
}
~~~

Advisors show which advice is configured on the proxy. They do not prove every advice ran for a specific method; a pointcut might not match that method.

### Do Not Unwrap Target Objects Arbitrarily

Some TargetSources create targets per request, per thread, or per call. Manually unwrapping targets can alter lifecycles, grab the wrong instance, or require proper target release.

For routine investigation, prefer AopUtils, advisor metadata, and call traces. Access targets directly only when you understand the TargetSource and are in a controlled environment.

## 7. Why Can Proxies Make Behavior Differ from Expectations?

Proxies commonly wrap calls with before/after behavior:

- Transaction boundaries.
- Security checks.
- Cache lookups.
- Retries.
- Metrics/tracing.
- Async dispatch.
- Lazy loading.
- Circuit breakers.

One call may return from cache without invoking the target. Another call may be rejected by a security interceptor. An async call may be handed off to an executor.

### Self-Invocation Can Bypass Proxies

In proxy-based AOP, when one method inside a target directly calls another method on `this`, the internal call normally bypasses the proxy. Thus, annotations like @Transactional or @Async on the internally called method may not take effect as expected.

~~~java
@Service
class OrderService {
    public void placeOrder() {
        this.persistOrder(); // internal call, normally bypasses the proxy
    }

    @Transactional
    public void persistOrder() {
        // ...
    }
}
~~~

When a transaction boundary must apply, move the method to another bean, invoke through the injected proxy, or use an architecture-appropriate mechanism. Never simply add an annotation and assume interception is guaranteed.

### Checking Whether a Method Is Intercepted

- Confirm the called object is a proxy.
- Confirm the pointcut matches the method.
- Check method visibility and overridability.
- Check advisor ordering.
- Check for self-invocation.
- Check proxy type and JDK/CGLIB constraints.
- Check whether multiple proxies are nested.

With CGLIB, final classes/methods and non-overridable methods can restrict proxying. With JDK proxies, consumers generally invoke through the proxied interface. Specifics depend on Spring configuration and proxy mode.

## 8. Tracing Decorators and Wrappers Outside Spring

Not every wrapper is a Spring AOP proxy. A service can be wrapped with manual decorators:

~~~java
PricingService measured =
    new MetricsPricingService(
        new CachedPricingService(
            new DiscountPricingService()
        )
    );
~~~

Or via:

- HTTP client wrappers.
- Retry decorators.
- Caching adapters.
- Lazy proxies.
- Library-generated transaction wrappers.
- Dynamic proxies via java.lang.reflect.Proxy.
- Bytecode instrumentation agents.

### How to Identify Them

1. Inspect the runtime class and implemented interfaces.
2. Inspect constructors/factories creating the object.
3. Locate where implementations are wrapped with decorators.
4. Set debugger breakpoints at the entry point and target.
5. Emit spans/logs when wrappers forward calls.
6. Inspect trimmed stack traces while preserving the causal chain when needed.

Class names may contain Proxy, Enhancer, $$, or Decorator, but do not rely solely on naming conventions. Some bytecode-generated proxies have cryptic names, while some decorators have completely ordinary names.

### Wrappers May Not Reach the Target

A cache hit can return immediately. A circuit breaker can reject the call. A retry wrapper can invoke the target multiple times. A fallback wrapper can call a backup implementation.

Hence, "which bean was injected?" differs from "which target ran during this request?".

## 9. Identifying Which Processor Actually Runs

Declarative systems often define multiple processors sharing one interface:

~~~java
interface RuleProcessor {
    boolean supports(Rule rule, Context context);
    Result process(Rule rule, Context context);
}
~~~

The container can inject all processors into a router. The router selects a processor based on rule type, capabilities, priority, tenant, or input data.

### Registering a Processor Does Not Mean It Is Selected

There may be five processors in the context while only one handles a given rule. A processor may be registered yet:

- supports() returns false.
- Excluded by a feature flag.
- Incompatible with the dialect/version.
- Lower priority.
- Overridden by a router fallback.
- Restricted to specific tenants or workloads.

The supports method should be pure, deterministic, and side-effect-free. If it makes network calls, mutates state, or reads an unfixed clock, selection outcomes can change between checks and become very hard to reproduce.

### Logging Selection Decisions

A router should be able to explain:

~~~text
processor.selection
  traceId=8f3a...
  ruleType=shipping-policy
  candidates=StandardProcessor,RegionalProcessor,LegacyProcessor
  rejected.StandardProcessor=unsupported-region
  selected=RegionalProcessor
  selectionReason=region=VN and capability=regional
~~~

Do not log only selected=RegionalProcessor. The rejection reasons for other candidates are often the most critical clues when results surprise you.

### Example Router with Explicit Decisions

~~~java
RuleProcessor selectProcessor(
    Rule rule,
    Context context,
    List<RuleProcessor> processors
) {
    List<RuleProcessor> supported = processors.stream()
        .filter(processor -> processor.supports(rule, context))
        .toList();

    return supported.stream()
        .max(Comparator.comparingInt(
            processor -> processor.priority(rule, context)))
        .orElseThrow(() ->
            new NoProcessorFoundException(rule.type()));
}
~~~

In real code, define an explicit tie-breaker if multiple processors share the same priority. Otherwise, the outcome may depend on collection or registration order.

### Testing Wiring and Selection

In Spring, a context test can verify that the expected bean is injected and proxied:

~~~java
@SpringBootTest
class PricingWiringTest {
    @Autowired
    PricingService pricingService;

    @Test
    void selectsDiscountPricingService() {
        assertEquals(
            DiscountPricingService.class,
            AopUtils.getTargetClass(pricingService)
        );
    }
}
~~~

If the application does not use Spring Boot, use an appropriate test ApplicationContext. This test locks down bean selection; a separate test should invoke methods through the proxy and verify that transactions, security, caching, or key advice actually take effect.

For processor routers, use fake processors with distinct IDs to test rejected candidates, the selected processor, and tie-breakers. Do not assert only the final output if multiple execution paths could accidentally yield the same value.

### Observing the Entire Processor Chain

When multiple processors run in sequence, record:

- Processor ID/name and version.
- Execution order.
- supports conditions.
- Input/output types or schema versions.
- Execution duration.
- Outcome: continue, stop, or skip.
- Errors and retries.
- Which processor produced the final result.

Avoid logging entire payloads if they contain sensitive data. Use record IDs, schema versions, sizes, and controlled fingerprints.

## 10. Identifying the DSL Engine, Query Planner, or Constraint Solver

In declarative systems, the same specification may be executed by multiple backends:

- Direct AST interpreter.
- Compiler generating bytecode or Java.
- SQL generator and database.
- Rule engine.
- Query planner.
- Constraint solver.
- Remote execution service.

Having an engine on the classpath does not prove it was selected. Selection may hinge on dialect, capabilities, input size, configuration, feature flags, or fallbacks.

### Distinguishing Configured Engines from Active Engines

| Level | Example |
|---|---|
| Dependency present | Solver library exists on classpath |
| Provider registered | Solver provider discovered via ServiceLoader |
| Provider eligible | Provider supports the required constraint types |
| Provider selected | Factory picks solver X for the request |
| Execution backend | Solver X uses algorithm or native backend Y |
| Actual plan | Request executes plan P with strategy Z |

Logging only a dependency or bean name does not prove which execution backend actually ran.

### Recording Selection and Execution Metadata

A useful execution record might include:

~~~text
specId: shipping-policy
specVersion: 12
engineProvider: sql-engine
engineVersion: 4.2
dialect: PostgreSQL
planner: cost-based
planId: plan-91
fallbackUsed: false
~~~

For constraint solvers, you can record:

~~~text
solverProvider: constraint-solver-x
solverVersion: 2.8
backend: CP-SAT
modelId: model-17
searchStrategy: default
termination: OPTIMAL
~~~

Values must come from actual runtime execution. Never infer the backend solely from configuration if the provider can dynamically switch backends.

### Selection Can Happen Per Request

A small request might use an interpreter while a large request uses a compiled plan. A PostgreSQL dialect might use an SQL backend while another dialect falls back to an interpreter. A constraint model might switch from solver A to solver B when exceeding capabilities.

Therefore, inspecting startup configuration only answers "what the app could use". Record runtime selection decisions for each execution or execution group.

## 11. Reading Explain Plans and Actual Execution

For SQL, the query planner transforms the query into a plan:

- Table scan or index scan.
- Join strategy.
- Filter and projection.
- Aggregate.
- Sort.
- Parallel operations.

Explain plans show the chosen strategy. Actual execution metrics show what happened at runtime, such as real row counts, elapsed times, buffers, or spills.

### Estimated Plans Differ from Actual Plans

Optimizers estimate cardinality and cost. If estimates are off, the plan can choose poor join strategies. Compare:

- Estimated rows vs. actual rows.
- Estimated cost vs. actual time.
- Expected index vs. actual index used.
- Filter selectivity.
- Sort/hash spills.
- Actual parallel workers used.

Not all databases provide the same format or detail level. Some explain commands actually execute the query; read database documentation before running them in production.

### Explain for DSLs and Constraints

A DSL engine can expose:

- AST or normalized AST.
- Typed expressions.
- Lowered IR.
- Optimization decisions.
- Generated SQL/code.
- Chosen provider/backend.
- Execution statistics.

For constraint solvers, explain output can show variable counts, domains, constraint counts, presolve results, search strategy, incumbent, bounds, and termination reason.

A useful explain output answers not only "which engine" but also "why the engine chose this plan and what the plan did".

## 12. Building Execution Traces Across Layers

Scattered logs are hard to piece together under concurrent traffic. Distributed tracing or structured spans tie every step into one trace.

Example span tree:

~~~text
checkout.request
  pricing.resolve-bean
  pricing.proxy.invoke
    security.check
    transaction.begin
    pricing.target.quote
      processor.select
      processor.regional.apply
      dsl.compile
      engine.select
      sql.execute
    transaction.commit
~~~

Span names are illustrative. Real systems should use stable, concise names without user IDs or sensitive payloads.

### Useful Span Attributes

- Bean name or component ID.
- Concise runtime class and target class.
- Proxy type.
- Advisor/interceptor ID.
- Processor ID/version.
- Engine/provider/version.
- Plan ID or model ID.
- Decision reason.
- Duration and outcome.
- Retry count/fallback flag.

Never put high-cardinality values like raw order IDs into metric labels. IDs can fit controlled traces/logs, while metric labels should use bounded dimensions.

### Tracing Errors Along the Causal Chain

When an error occurs, preserve:

- Exception type and error code.
- Component/span where the error originated.
- Calling component.
- Retries/fallbacks before the final error returned.
- Root cause if available.
- Related source location or rule ID.

Do not log the same exception at every layer. Logging duplicate stack traces obscures the root error and inflates log costs.

## 13. Using Debuggers to Confirm Execution Paths

When traces are insufficient, debuggers let you inspect live objects and call stacks directly.

Workflow:

1. Set a breakpoint at the entry point.
2. Inspect the injected object reference.
3. Check its runtime class and interfaces.
4. Step through proxies or wrappers.
5. Observe which advisors/interceptors actually execute.
6. Set a breakpoint in the target method.
7. Follow processor selection and engine provider resolution.
8. Inspect the plan/solver instance at execution time.
9. Record selection conditions and outcomes.

### Conditional Breakpoints

If only one request reproduces a bug, set a condition on an allowed request ID or input key in a debug environment. Avoid halting all requests in production.

### Remote Debugging

Remote debuggers pause threads and alter timing, timeouts, or lock contention. Use them only after assessing the environment and impact. For concurrency bugs, tracing and event capture are often less invasive.

### Do Not Judge Behavior from a Single Step-Through

Debuggers alter timing and can mask race conditions. Once you identify the cause, write an automated reproduction test and verify without the debugger attached.

## 14. Distinguishing Desired Configuration from Effective Configuration

Applications can pull settings from multiple sources:

- Code defaults.
- Shared configuration files.
- Profile-specific files.
- Environment variables.
- Command-line arguments.
- Config servers or secret/config stores.
- Test overrides.
- Runtime refreshes.

A value in one file is not necessarily the effective value.

### Diagnosing Effective Properties

In Spring Boot, inspect bound configuration properties or property sources in a controlled environment. Know your version's property source precedence and how the app binds/refreshes properties.

When an expected engine is not selected:

1. Record the effective value of the relevant property.
2. Identify which property source supplied it.
3. Check active profiles.
4. Inspect the condition report.
5. Verify the bean/provider was registered.
6. Record the factory/router selection decision.

### Runtime Refresh

Some systems refresh configuration dynamically at runtime. Two consecutive requests on the same instance could pick different engines.

Attach a configuration version or snapshot ID to execution records so you know which configuration a request used.

Never log secrets or entire configuration objects. Export only diagnostic properties after stripping sensitive values.

## 15. Distinguishing Selection Bugs from Execution Bugs

An incorrect result can stem from two distinct categories:

**Selection bug:** the wrong bean, processor, engine, dialect, or solver was picked.

**Execution bug:** the right component was picked, yet it executed incorrectly due to a bug, bad input, poor plan, state, or dependency.

Examples:

| Symptom | Investigation Direction |
|---|---|
| Legacy pricing used instead of new pricing | Qualifier, Primary, profile, condition, bean override |
| Transaction does not open | Proxy, pointcut, self-invocation, advisor |
| Processor never runs | Router predicate, priority, feature flag |
| Wrong SQL dialect | Engine provider selection, datasource metadata |
| Solver returns unexpected result | Model translation, solver backend, termination status |
| Fallback always triggered | Capability check, provider error, fallback policy |
| Cache returns stale data | Cache key, TTL, invalidation, cache advisor |

Record the selected component before inspecting its internal logic. If selection is wrong, rewriting the target's algorithm may not fix the issue.

## 16. Diagnostic Workflow from Symptom to Evidence

### Step 1: Controlled Reproduction

Record request ID, input snapshot, policy version, profile, and property version. Use test/staging if possible.

### Step 2: Inspect Registered Components

Examine bean definitions, provider registries, classpath, and condition reports. Distinguish candidates from selected components.

### Step 3: Inspect Actual Objects

Record bean name, runtime class, target class, scope, and proxy type. Do not unwrap targets manually without understanding TargetSources.

### Step 4: Inspect Wrappers and Interceptors

Confirm whether advisors, decorators, caching, retries, transactions, security, and async dispatch apply to that method.

### Step 5: Inspect Routing

Log all candidates, rejection reasons, priorities, tie-breakers, and the selected processor.

### Step 6: Inspect the Engine/Backend

Record provider/version, dialect, plan/model ID, backend, fallback usage, and termination reason.

### Step 7: Inspect Execution Outcomes

Cross-check inputs/outputs, explain plans, actual metrics, state, and source/rule origins.

### Step 8: Write a Regression Test

Write a test asserting the right bean/processor/backend and expected outcome. If selection depends on config, test critical profiles and conditions too.

## 17. Designing a Safe Diagnostic Interface

A complex system can expose a diagnostic report per execution:

~~~json
{
  "traceId": "8f3a...",
  "component": {
    "beanName": "pricingService",
    "targetClass": "DiscountPricingService",
    "proxyType": "JDK"
  },
  "routing": {
    "selectedProcessor": "RegionalDiscountProcessor",
    "reason": "region-capability-match"
  },
  "execution": {
    "engine": "sql-engine",
    "version": "4.2",
    "dialect": "PostgreSQL",
    "planId": "plan-91",
    "fallback": false
  },
  "outcome": "SUCCESS"
}
~~~

This report is illustrative. Design it with schema versioning and include only necessary metadata.

### Protection Principles

- Restrict access to authorized operations or debugging personnel.
- Never emit credentials, tokens, secrets, or raw connection strings.
- Never place sensitive payloads in default logs.
- Enforce retention limits on trace/debug data.
- Limit cardinality and storage size.
- Audit access to diagnostic endpoints.
- Never expose Actuator or debug endpoints openly to the public Internet.
- Turn off verbose tracing once investigation concludes if unnecessary for normal operations.

### Choosing Detail Levels by Environment

| Environment | Appropriate Observability Level |
|---|---|
| Local development | Runtime class, proxy, stack trace, detailed plans |
| Test/CI | Component IDs, selection reasons, assertions, deterministic traces |
| Staging | Structured logs, sampled traces, condition reports |
| Production | Metrics, trace sampling, error summaries, controlled diagnostics |

You do not need full execution plans on every production request if overhead or data sensitivity is high. Enable detail via sampling or targeted trace flags.

## 18. Common Pitfalls

### Judging Bean Selection from Annotations Alone

Annotations are only part of the container's inputs. Profiles, conditions, qualifiers, auto-configuration, and dynamic registration also shape the outcome.

### Judging Target Implementation from Runtime Class Alone

The visible class may be a JDK proxy, CGLIB proxy, or decorator. Inspect the target class and call path.

### Treating @Primary as Processor Ordering

Primary resolves single-dependency ambiguity; collection injections and routers follow their own rules.

### Assuming Existing Advisors Executed

A pointcut might not match the method. Confirm via spans, breakpoints, or invocation instrumentation.

### Forgetting Self-Invocation

A method calling another method on the same target can bypass proxy-based advice. Verify the actual call path.

### Logging Engines Only at Startup

Factories can select backends per request. Record providers and plans at execution boundaries.

### Omitting Candidate Rejection Reasons

Logging only the selected processor makes it hard to explain why another processor did not run.

### Leaving Debug Endpoints Unprotected

Bean/configuration reports can leak internal details. Enforce authentication, network restrictions, and time limits.

### Debugging by Editing Production Config Directly

Live edits can impact unrelated traffic and destroy reproducibility. Snapshot config first, test in staging, or use controlled feature flags.

## 19. Review Checklist

- Have you captured a request/trace ID reproducing the behavior?
- Which configuration or factory defined the bean definition?
- How many candidates exist for the dependency?
- What are the effective values of qualifiers, Primary, profiles, and conditions?
- Is the injected bean instance a proxy or decorator?
- What is the actual target class?
- Which advisors/interceptors are configured, and which actually executed?
- Is self-invocation or async dispatch occurring?
- Which candidates did the processor/router evaluate?
- Why was each candidate rejected?
- Are tie-breakers and priorities deterministic?
- Which engine/provider/backend was selected for this specific execution?
- Are plan/model IDs and versions captured?
- Did fallback or retries occur?
- Do explain/actual execution results confirm the execution path?
- Do logs/traces correlate the entire call chain?
- Does diagnostic output avoid leaking secrets and sensitive payloads?
- Does a regression test lock down the expected selection and behavior?

## Conclusion

To determine which bean, proxy, processor, or solver actually executes, trace from bean definitions through injected instances, proxies/decorators, targets, routers, and the final engine/backend. In Spring, qualifiers, @Primary, profiles, conditions, and auto-configuration govern candidates; proxies and advisors can alter call paths; processor routers and engine factories can choose dynamically per request. Thus, separate what is registered, what is eligible, what is selected, and what actually runs. Attaching bean/target/proxy identities, selection reasons, engine versions, plan IDs, and outcomes to traces turns guesswork into evidence. Combining metadata inspection, condition reports, debuggers, explain plans, and regression tests isolates the failing layer while controlling side effects and safeguarding internal information.
