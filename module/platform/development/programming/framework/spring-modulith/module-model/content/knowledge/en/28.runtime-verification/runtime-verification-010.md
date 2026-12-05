# Reading Startup Logs to Isolate Issues

## Objectives

When a Spring Boot application fails to start, the startup logs usually contain enough clues to determine whether the error lies in configuration, bean creation, infrastructure connectivity, or an architectural check. However, logs can be long, and an exception at the end of a stack trace is not always the initial root cause. Reading logs in startup sequence and following the relationships between messages shortens troubleshooting time.

In a modular monolith using Spring Modulith, isolation also requires distinguishing Spring `ApplicationContext` initialization errors from module model verification errors. `ApplicationModules.verify()` checks the module structure when the application or a test calls that method. Spring Boot does not automatically run that architectural check on every startup merely because the project has a Spring Modulith dependency. Therefore, anyone reading logs needs to know where and when verification is invoked.

After this lesson, you will be able to:

- Recognize key milestones in Spring Boot startup logs.
- Locate the first error, trace `Caused by` chains, and identify the component that failed to initialize.
- Distinguish configuration, bean, connectivity, and `ApplicationModules.verify()` errors.
- Enable detailed logging selectively to gather additional evidence.
- Use package names, class names, profiles, and timing to isolate the relevant module.
- Record diagnostic findings that can be reproduced after fixing the issue.

## 1. Understand the startup sequence before reading logs

A Spring Boot startup typically progresses through the following phases:

1. The JVM executes the `main` method and `SpringApplication.run(...)`.
2. Spring Boot reads command-line arguments, configuration files, environment variables, and active profiles.
3. The `ApplicationContext` is created and auto-configurations are evaluated.
4. Beans are registered, instantiated, and dependency-injected; lifecycle callbacks and listeners are executed.
5. The web server is started if the application has web configuration.
6. The application logs `Started ...` when startup completes.

A component can fail at any stage. For example, a missing environment variable can cause `DataSource` configuration to fail before business beans are created. A bean listener can fail while `ApplicationContext` is initializing. An architectural check invoked from an `ApplicationRunner` can fail after the context is created but before `SpringApplication.run(...)` returns.

Use milestones in the log to determine how far the application progressed. If a `Started ShopApplication` line appears, the context completed startup through the normal flow. If the error appears before that line, focus on the initialization phase. If it appears afterward, it may be a request error, background task error, or event listener failure while the application is running.

## 2. Recognizing key log lines

Default Spring Boot logs typically include timestamp, log level, process ID, thread, logger, and message. Illustrative example:

```text
2026-11-27T08:30:10.125+07:00  INFO 18420 --- [main] c.a.shop.ShopApplication : Starting ShopApplication using Java 21
2026-11-27T08:30:10.412+07:00  INFO 18420 --- [main] c.a.shop.ShopApplication : The following 1 profile is active: "dev"
2026-11-27T08:30:12.031+07:00  INFO 18420 --- [main] o.s.b.w.embedded.tomcat.TomcatWebServer : Tomcat initialized with port 8080 (http)
2026-11-27T08:30:12.894+07:00  INFO 18420 --- [main] c.a.shop.ShopApplication : Started ShopApplication in 2.91 seconds
```

These lines show:

- **`Starting ShopApplication`:** which application class the process started running.
- **Java version:** the JVM version in use, useful when errors depend on Java version.
- **Active profile:** the profile determining which conditional configurations and beans are used.
- **Server initialized:** the web server has been configured and is ready to open its port.
- **`Started ShopApplication`:** the successful startup milestone commonly used to separate startup failures from runtime errors occurring afterward.

Do not search only for the word `ERROR`. An earlier `WARN` message may indicate that configuration is falling back to defaults or that a component was not activated. Conversely, some severe errors are printed as stack traces after the `APPLICATION FAILED TO START` banner.

## 3. Finding the failure point and tracing the root cause

When the application fails to start, read the logs in this order:

1. Locate the `APPLICATION FAILED TO START` notice or the first `ERROR` line in that run.
2. Read the `Description` and `Action` sections if Spring Boot prints a configuration failure report.
3. Find the stack trace immediately following that message.
4. Follow the `Caused by:` clauses to find the most specific exception explaining the error.
5. Record the class, package, bean name, or resource mentioned in the exception.
6. Correlate the timing of the error with the startup phase to see which component was being initialized.

Example:

```text
APPLICATION FAILED TO START

Description:

Parameter 0 of constructor in com.acme.shop.orders.OrderService
required a bean of type 'com.acme.shop.inventory.InventoryReservation'
that could not be found.

Action:

Consider defining a bean of type
'com.acme.shop.inventory.InventoryReservation' in your configuration.
```

This message indicates that `OrderService` requires an `InventoryReservation` bean, but Spring could not find a matching bean. This is a Spring wiring error. It could relate to the `inventory` module not declaring an implementation, component scan not covering the package, the active profile not enabling the bean, or an unsatisfied conditional configuration. This message alone does not prove that a module boundary was violated.

### Reading `Caused by` properly

An exception can be wrapped in multiple layers. For example, `BeanCreationException` may wrap `UnsatisfiedDependencyException`, which wraps `NoSuchBeanDefinitionException`. Look for the most specific cause and also read the stack frames near where the error originated.

The deepest `Caused by` line is not always the cause you need to change. An `SQLException` may be the underlying cause when a database connection fails; however, if it occurs because of an incorrect URL configuration, the configuration property is what needs fixing. Combine the exception with the bean or resource being created at that moment.

## 4. Classifying common errors from startup logs

| Symptom | Common meaning | Isolation direction |
|---|---|---|
| `NoSuchBeanDefinitionException` | No bean matches the requested type | Check implementations, component scan, profiles, and bean creation conditions |
| `NoUniqueBeanDefinitionException` | Multiple beans satisfy the injection type | Check `@Qualifier`, `@Primary`, and configurations declaring beans |
| `UnsatisfiedDependencyException` | A bean could not receive all required dependencies | Trace the named constructor or field and read the nested cause exception |
| `BeanCreationException` | Bean failed during initialization | Read the bean name, factory method, and `Caused by` |
| `BeanCurrentlyInCreationException` | Possible circular reference during bean creation | Map the bean dependency chain and review responsibilities between modules |
| `ClassNotFoundException` or `NoClassDefFoundError` | Class missing on classpath or class loading error | Check dependencies, versions, and the runtime classpath |
| `NoSuchMethodError` | Code compiled against a different API version than what is running | Inspect dependency tree and version conflicts |
| `Connection refused`, timeout, or authentication error | Unable to connect to infrastructure service | Check host, port, credentials, network, and service status |
| `ApplicationModules` or `Violations` in stack trace | A module model verification step may have detected violations | Locate where `verify()` is called and read every listed violation |

These symptoms are starting points for investigation, not automatic conclusions. For instance, `BeanCreationException` can result from missing configuration, database access errors, or an exception inside a bean constructor. Use the bean details and nested causes to distinguish them.

## 5. Recognizing Spring Modulith verification errors

Spring Modulith provides the module model through `ApplicationModules`. A test or piece of application code can build the model from the application class and call `verify()`:

```java
ApplicationModules modules = ApplicationModules.of(ShopApplication.class);
modules.verify();
```

When `verify()` detects violations, it throws `Violations` containing details about issues in the module model. Logs or test output may show issues such as:

- A module accesses types belonging to another module's internal package.
- Two or more modules form a dependency cycle.
- A module depends on a module or Named Interface not listed in `allowedDependencies`.
- Package structure or Named Interfaces do not match the declared architectural contract.

Illustrative example when an application invokes an architectural check during a startup step:

```text
ERROR ... o.s.boot.SpringApplication : Application run failed
org.springframework.modulith.core.Violations: Module 'orders' depends on ...
    at org.springframework.modulith.core.ApplicationModules.verify(...)
    at com.acme.shop.ModuleArchitectureStartupCheck.run(...)
    at org.springframework.boot.SpringApplication.callRunner(...)
```

In this example, the `ModuleArchitectureStartupCheck.run(...)` frame indicates the check was invoked from an `ApplicationRunner`. Read the violation message above the stack trace to identify the source module, target module, and involved types/packages.

**Note on execution timing:** Spring Modulith does not automatically call `ApplicationModules.verify()` on every Spring Boot startup merely because the dependency is present. Many projects run this check inside JUnit tests. If startup logs contain `Violations`, look for an explicit call in the application or running integration. If no logs mention `verify()`, you cannot conclude that the module structure was verified successfully.

### When should verify be called during startup?

Normally, keep `ApplicationModules.verify()` in architecture tests so the build checks structure before deployment. In development environments, a team might want to run the check when the application starts for immediate feedback. If you choose that approach, make it clear which profile activates it and understand that verification errors will prevent the application from completing startup.

Example of a profile-conditional startup check:

```java
package com.acme.shop;

import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;
import org.springframework.modulith.core.ApplicationModules;

@Component
@Profile("architecture-check")
class ModuleArchitectureStartupCheck implements ApplicationRunner {

    @Override
    public void run(ApplicationArguments args) {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

When the `architecture-check` profile is enabled, the runner invokes verification after the `ApplicationContext` has initialized. It can be activated alongside the `dev` profile when running locally:

```bash
java -jar app.jar --spring.profiles.active=dev,architecture-check
```

This is an option to illustrate verification timing. For CI pipelines, architecture tests remain a clean way to safeguard architecture without forcing every production instance to rescan and re-verify the model on every startup.

## 6. Enabling detailed logging selectively

If default logs do not provide enough information, increase the log level for specific packages instead of turning on DEBUG for the entire application.

In the `application.yml` of the environment being diagnosed:

```yaml
logging:
  level:
    root: INFO
    org.springframework.boot: INFO
    org.springframework.context: INFO
    org.springframework.modulith: DEBUG
    com.acme.shop: DEBUG
```

Meaning:

- `root: INFO` keeps the overall log volume moderate.
- `org.springframework.boot` lets you observe Spring Boot messages.
- `org.springframework.context` can add traces about the `ApplicationContext` and bean lifecycle when libraries log at that level.
- `org.springframework.modulith` enables DEBUG for loggers under the Spring Modulith package if the corresponding components emit logs at that level.
- `com.acme.shop` helps trace logs written by your business modules themselves.

Setting the DEBUG level does not guarantee every library will print extra information. If a component does not log at that level, no new lines will appear. When you need to know which configuration created a bean, you can also use Spring Boot's condition evaluation report.

Run the application with `--debug`:

```bash
java -jar app.jar --debug
```

Or pass log levels per package:

```bash
java -jar app.jar --logging.level.org.springframework.modulith=DEBUG --logging.level.com.acme.shop=DEBUG
```

Spring Boot's `--debug` primarily enables the condition evaluation report to explain which auto-configurations matched or did not match. It is not equivalent to setting every application and framework logger to DEBUG.

After gathering enough evidence, return loggers to appropriate levels. Overly verbose logging can bury important signals in noise.

## 7. Filtering logs to find the right information

For large log files, search by keyword groups first and then inspect the lines surrounding the matches. On Windows PowerShell, you can use `Select-String`:

```powershell
Select-String -Path .\logs\application.log -Pattern 'APPLICATION FAILED TO START|Caused by:|Exception|ERROR|ApplicationModules|Violations|Started .*Application'
```

If ripgrep is installed, you can use:

```bash
rg -n -i "APPLICATION FAILED TO START|Caused by:|Exception|ERROR|ApplicationModules|Violations|Started .*Application" ./logs/application.log
```

After finding a relevant line:

1. Note the line number or timestamp.
2. Read a block before and after that line to see the opening message and the full stack trace.
3. Find the first occurrence of the mentioned bean or class.
4. Match the logger name to its package to tell whether the log came from Spring Boot, Spring Framework, Spring Modulith, or application code.
5. If the log file contains multiple startups, separate entries by process ID, container, or timestamp to avoid mixing events from different runs.

Do not copy a single `ERROR` line and jump to a conclusion. A single line often lacks nested causes or details about active profiles and the bean under construction.

## 8. Using packages and profiles to isolate modules

In a modular monolith, the package typically identifies which module owns a class. When logs mention `com.acme.shop.orders.OrderService`, start with the `orders` module. When logs mention `com.acme.shop.inventory.internal.StockRepository`, identify it as an internal detail of `inventory`.

However, the class mentioned is not necessarily where the root defect lives. For example, `OrderService` might fail while injecting `InventoryReservation`; the bug could be in `inventory`'s configuration or implementation. Distinguish:

- **Bean requiring the dependency:** the class whose constructor or field needs a bean.
- **Bean providing the dependency:** the implementation or factory method creating that bean.
- **Root cause:** the error preventing the providing bean from being created or registered.

Profiles are also critical evidence. If a bean is declared only with `@Profile("dev")` while logs show the active profile is `prod`, Spring will not register that bean. When seeing `NoSuchBeanDefinitionException`, check active profiles before changing packages or adding a new implementation.

For conditional configurations, the `--debug` report shows which auto-configurations matched or did not match. Use this report to test hypotheses, such as whether a `DataSource` or integration bean was skipped due to a missing property.

## 9. Distinguishing startup errors from post-startup errors

Not every error appearing near startup time is a startup failure.

| Timing and symptom | Interpretation | Troubleshooting direction |
|---|---|---|
| Before `Started ...`, with `Application run failed` | Startup process failed | Read the first exception and the `Caused by` chain |
| After `Started ...`, requests return errors | Application started; error likely lies in controller, service, or runtime dependencies | Use timestamp, request ID, and request stack trace |
| After `Started ...`, listener logs errors | Event handling or background task failure | Identify the listener, payload, publication, and recovery policy |
| After `Started ...`, database connection lost | Runtime infrastructure failure | Check connection pool, network, credentials, and database status |
| Test fails at `ApplicationModules.verify()` while application runs normally | Architecture test detected a module model violation | Read the test report and fix the dependency edge or module contract |

If an asynchronous listener fails after the application is running, Spring Boot may not stop the entire process. Inspect listener logs and whatever publication tracking the application has configured. Do not treat a `Started ...` line as proof that all business flows or listeners are working properly.

## 10. A repeatable isolation workflow

Apply this workflow whenever encountering a startup or runtime verification error:

1. **Record the environment:** Java version, application version, profiles, command line, and running instance/container.
2. **Identify milestones:** find `Starting`, active profiles, server startup, `Started`, or `Application run failed`.
3. **Select the first relevant error:** find the earliest message tied to the current run, not just the last line.
4. **Trace the cause:** inspect the bean, class, resource, and `Caused by` clauses.
5. **Classify:** configuration, bean wiring, classpath, infrastructure, module verification, or post-startup runtime error.
6. **Map to modules:** use packages and classes to identify the owning module; trace dependencies further to the requested bean or API.
7. **Form a concrete hypothesis:** e.g., profile does not activate the bean, component scan misses the package, dependency version mismatch, or module accesses an internal API.
8. **Gather additional evidence:** enable DEBUG selectively, use `--debug` when a condition report is needed, and filter logs by timestamp.
9. **Fix the root cause:** adjust the corresponding configuration, wiring, or module contract.
10. **Re-run under the same conditions:** keep the same profiles and relevant parameters to confirm the error disappears and startup reaches `Started ...`.
11. **Verify post-startup behavior:** if the change touches event listeners or background tasks, confirm business outcomes and processing logs.

Keep the command, profiles, primary error message, root cause, and post-fix outcome in incident notes. This lets others reproduce the issue without guessing the environment.

## 11. Complete error analysis example

Suppose the application starts with the `dev` profile and the logs show:

```text
INFO  ... The following 1 profile is active: "dev"
WARN  ... Exception encountered during context initialization - cancelling refresh attempt
ERROR ... Application run failed
org.springframework.beans.factory.UnsatisfiedDependencyException:
  Error creating bean with name 'orderService'
Caused by: org.springframework.beans.factory.NoSuchBeanDefinitionException:
  No qualifying bean of type 'com.acme.shop.inventory.InventoryReservation' available
```

A sound analysis:

1. The `dev` profile is active, so check whether the bean is conditional on a different profile.
2. The `ApplicationContext` stopped during initialization, so this is a startup error.
3. The bean that failed to initialize is `orderService`.
4. `OrderService` requires `InventoryReservation`, but Spring could not find a matching bean.
5. Inspect the `inventory` module: is an implementation registered with `@Component` or `@Bean`, is the implementation restricted to another profile, and is the package within component scan scope?
6. If the implementation exists but other modules are not allowed to use that package, distinguish a wiring error from an architectural error. Public APIs belong in packages exposed by the module; implementations remain inside the owning module.
7. After fixing, re-run the application with the same `dev` profile and confirm the `Started ShopApplication` line appears.

If architecture tests subsequently fail with `Violations`, that is a separate issue: the dependency structure must be reviewed against Spring Modulith rules. An application can wire beans and start successfully yet still have an invalid module architecture if `verify()` has not been run or is not wired into the pipeline.

## 12. Diagnostic recording template

After isolating the issue, record the results using this short template:

| Field | Value to record |
|---|---|
| Timestamp | Timestamp and timezone of the failed run |
| Environment | Java version, application version, profiles, and instance |
| Startup milestone | Whether the error occurred before or after `Started ...` |
| Component | Involved bean, class, package, or listener |
| Primary exception | Exception type and cause message |
| Involved modules | Module owning the class and module calling it |
| Hypothesis | Specific root cause to verify |
| Evidence | Log lines, condition report, stack trace, or test result |
| Fix | Configuration, wiring, or architectural contract change |
| Outcome | Post-fix logs and verified behavior |

A good record can be used by someone else to reproduce and verify the fix. Avoid vague conclusions like "Spring broke" or "Modulith didn't run"; specify the class, exception, and phase where it happened.

## 13. Hands-on exercises

Practice on a shop application with root package `com.acme.shop` and modules `orders`, `inventory`, and `payments`.

**Task A — Reading a successful startup**

1. Run the application with the `dev` profile.
2. Record the `Starting` line, active profile, web server notice, and `Started` line.
3. Explain which phases the application passed through.

**Task B — Isolating a bean error**

1. Temporarily unregister the implementation providing `InventoryReservation` in a test environment.
2. Start the application and find `APPLICATION FAILED TO START` or `Application run failed`.
3. Record the bean requiring the dependency, the root cause exception, and the involved package.
4. Restore the bean and confirm the application starts successfully.

**Task C — Distinguishing an architectural error**

1. Create an architecture test calling `ApplicationModules.of(ShopApplication.class).verify()`.
2. Temporarily create a dependency violating the designed module rules.
3. Run the test and record the `Violations` output.
4. Explain why this error differs from `NoSuchBeanDefinitionException`.
5. Fix the dependency and re-run the test.

**Task D — Enabling selective logging**

1. Set loggers `com.acme.shop` and `org.springframework.modulith` to DEBUG in the development environment.
2. Run the application with `--debug` and observe the condition evaluation report.
3. Filter the log file by `ERROR`, `Caused by`, `ApplicationModules`, and `Started`.
4. Record the new information gathered and explain which details actually helped isolate the issue.
5. Reset log levels back to normal configuration once finished.

## 14. Completion criteria

- Correctly identify the profile, Java version, and startup milestone of the run under investigation.
- Distinguish errors before `Started ...` from runtime errors occurring after startup.
- Locate the involved bean or class and the appropriate root cause exception.
- Distinguish Spring wiring errors from architectural errors reported by `ApplicationModules.verify()`.
- Know how to enable detailed logging per package and understand the scope of `--debug`.
- Map classes or packages to owning modules and related dependencies.
- Produce a diagnostic record containing evidence, hypothesis, fix, and re-run outcome.

Reading startup logs systematically helps teams identify at which phase the application stopped, which component failed, and which module needs inspection. By combining Spring Boot logs with `ApplicationModules.verify()` testing, teams can separate runtime initialization issues from architectural boundary issues, fixing the true root cause and keeping the modular monolith stable as it evolves.
