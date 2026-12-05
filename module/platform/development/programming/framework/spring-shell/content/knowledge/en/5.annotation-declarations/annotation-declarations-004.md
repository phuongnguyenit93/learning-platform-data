# Registering Targets with `@EnableCommand` or `@CommandScan` in Spring Shell 3.x

Declaring a command with annotations only describes that command. For users to actually invoke the command, the application must also enable the registration mechanism and ensure command classes are discovered within the appropriate scope. In Spring Shell 3.x's annotation command model, `@EnableCommand` and `@CommandScan` are the configuration entry points responsible for bringing commands into the runtime.

Understanding the exact scope of both annotations prevents issues where commands are written yet missing from help, registered twice, or discovered by an overly broad scan that makes the application hard to govern. This lesson focuses on choosing the activation point and discovery scope for commands; always verify exact attribute syntax against the Spring Shell 3.x minor version your project uses.

## Learning Objectives

After this lesson, you will be able to:

- Explain why declaring a command and registering a command are two distinct steps.
- Describe the roles of `@EnableCommand` and `@CommandScan` in application configuration.
- Choose an appropriate package scope to discover command classes.
- Distinguish command scanning from Spring's standard component scanning.
- Detect and resolve issues such as missing commands, duplicate registrations, and misconfigured scan scopes.
- Verify that commands are recognized by the runtime by starting the application and invoking them.

## 1. Declaring a Command Does Not Mean It Is Registered

A Java class may describe commands via annotations, but the runtime can only execute a command if the application's registration mechanism discovers and wires that description to the execution engine.

Distinguish three concepts:

1. **Declaration:** the developer annotates a class or method to describe the command, its name, description, and parameters.
2. **Discovery:** a scanning or configuration mechanism locates command declarations within selected packages or sources.
3. **Registration:** the runtime creates the necessary command metadata or objects and adds the command to the set of invocable commands.

If only the declaration step exists, the command class sits in source code but users still cannot invoke it. Conversely, enabling scanning without valid command classes produces no business commands either.

For example, suppose an application has the following structure:

```text
com.acme.support
├── SupportApplication.java
├── commands
│   └── CustomerCommands.java
└── service
    └── CustomerService.java
```

`CustomerCommands` may contain the `customer list` command, but the runtime needs configuration to find this class. If the scan scope only covers `com.acme.support.admin`, a class located in `com.acme.support.commands` will not be discovered.

## 2. Role of `@EnableCommand`

`@EnableCommand` is the activation point for command annotation configuration in an application. Think of it as signaling that the application wants to turn on the infrastructure required to recognize and register commands declared under the corresponding model.

A minimal configuration can be illustrated as follows:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.command.annotation.EnableCommand;

@Configuration
@EnableCommand
public class ShellCommandConfiguration {
}
```

This example illustrates placing the annotation on a Spring configuration class. The annotation enables command support infrastructure; it does not itself define business operations like `customer list` or `report generate`. Those commands still need to be declared in the application's command classes.

When using `@EnableCommand`, clarify how the Spring Shell version in use discovers command classes. Some configurations rely on default scope or an established registration mechanism; if you need to restrict packages, use the corresponding scan mechanism supported by that version.

Avoid scattering `@EnableCommand` across multiple configuration classes merely because commands are split into multiple groups. Keep one easy-to-find configuration point unless the application genuinely maintains multiple independent contexts with separate registration responsibilities.

## 3. Role of `@CommandScan`

`@CommandScan` defines the search scope for command declarations. Instead of letting discovery depend on default scope or general application configuration, you can explicitly specify the packages containing command classes.

Illustrative example:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.command.annotation.CommandScan;

@Configuration
@CommandScan(basePackages = "com.acme.support.commands")
public class ShellCommandConfiguration {
}
```

In this example, the scan scope is restricted to `com.acme.support.commands`. Command classes in this package and its subpackages can be discovered according to the framework's scanning rules. A class in a package outside that scope is not automatically included merely because it lives in the same repository.

Exact attribute names, default package resolution, and the configuration relationship between `@CommandScan` and `@EnableCommand` must be confirmed against the API of the minor version in use. Do not copy an attribute from one 3.x release to another unless your IDE or project API documentation confirms that the attribute exists.

### 3.1. Choosing Scan Packages Based on Module Structure

A good scan scope usually mirrors the functional boundaries of the CLI:

```text
com.acme.support
├── SupportApplication.java
├── shell
│   ├── customer
│   │   └── CustomerCommands.java
│   ├── report
│   │   └── ReportCommands.java
│   └── system
│       └── SystemCommands.java
└── service
    ├── CustomerService.java
    └── ReportService.java
```

With this structure, you can select `com.acme.support.shell` as the command area. This organization helps readers distinguish the CLI layer from business services and avoids scanning unrelated packages.

If commands are split across multiple independent modules, explicitly decide which modules are permitted to contribute commands to the current application. A module containing only domain services does not need to participate in command scanning.

## 4. Distinguishing `@EnableCommand` and `@CommandScan`

The two annotations relate to the same registration process but express two different configuration intents:

| Annotation | Configuration Intent | Question Answered |
|---|---|---|
| `@EnableCommand` | Activate command annotation support infrastructure | Does the application enable this command registration model? |
| `@CommandScan` | Define the discovery scope for command classes | Which packages should the runtime search for commands? |

In some configurations, scanning may simultaneously activate the required infrastructure or be paired with an enablement annotation. Therefore, do not assume the two annotations are always mutually exclusive, nor sprinkle both everywhere without understanding how they interact in your exact version.

Check the API documentation and configuration examples for your specific minor version to verify whether `@CommandScan` already implies enablement or requires `@EnableCommand` on a configuration class. The goal is a clear configuration that avoids duplicate registration or creating multiple registrars for the same command set.

## 5. A Command Example and How It Is Discovered

Suppose you are building a customer management application. The command class describes the CLI operation and delegates business logic to a service:

```java
import org.springframework.shell.command.annotation.Command;

@Command
public class CustomerCommands {

    private final CustomerService customerService;

    public CustomerCommands(CustomerService customerService) {
        this.customerService = customerService;
    }

    @Command(command = "customer list", description = "List customers")
    public String list() {
        return customerService.listCustomers();
    }
}
```

`CustomerService` is the application's business service. The command class receives requests from the CLI and calls the service. The exact command declaration, annotation package, and bean creation mechanism must match the Spring Shell 3.x API used by your project.

Once the registration entry point and scan scope are configured properly, the runtime can discover `CustomerCommands` and expose the `customer list` command. When the application has not enabled or properly configured scanning, the command will not appear even though the Java code compiles cleanly.

The example above intentionally keeps parameters simple to highlight the discovery process. Lessons on arguments, options, validation, and return types dive deeper into each command's contract.

## 6. How Command Scan Differs from Component Scan

Spring Framework provides component scanning to discover classes marked with `@Component`, `@Service`, `@Repository`, or equivalent stereotypes. A Spring Boot application typically starts component scanning from the package containing the main application class, unless configured otherwise.

Command scanning serves a specialized purpose: locating command declarations under the annotation model provided by Spring Shell. Consequently, the two mechanisms should not be treated as the same concept.

| Mechanism | Target of Interest | Expected Outcome |
|---|---|---|
| Component scan | Spring beans and stereotypes | Beans are added to the `ApplicationContext` |
| Command scan | Command classes or declarations in Spring Shell's model | Commands are discovered and registered with the runtime |
| Enable command configuration | Command annotation support infrastructure | The command registration mechanism is enabled per configuration |

A class can participate in both bean configuration and command provision depending on the version's programming model. However, the fact that a class is picked up by component scanning does not automatically prove the command is registered in the command registry. Verify both the bean and the command runtime when needed.

## 7. Choosing the Right Scan Scope

The scan scope directly affects command discoverability, architectural clarity, and collision risk.

### 7.1. Scanning Too Narrowly

If the specified package excludes a command class, that command will not appear. Example:

```text
@CommandScan(basePackages = "com.acme.support.admin")

com.acme.support
├── admin
│   └── AdminCommands.java
└── customer
    └── CustomerCommands.java
```

With the illustrated scope above, `AdminCommands` lies inside the scan area while `CustomerCommands` lies outside. If a user invokes `customer list`, the runtime may report that the command was not found.

### 7.2. Scanning Too Broadly

Scanning from an overly broad root package can pull in command classes not meant for the current application. This happens especially often when multiple modules share a common root package or sit on the same classpath.

Potential consequences include:

- Experimental or internal commands showing up in a release build.
- Two modules registering commands with the same name or alias.
- The application instantiating extra dependencies solely for an unused group of commands.
- Difficulty identifying which module owns a specific command.

Scan command packages intentionally while keeping package structure aligned with module boundaries. Do not use package scanning as a substitute for clean module design.

### 7.3. Subpackages and Default Configuration

Some scan mechanisms default to using the configuration class's package as the root and descending into subpackages; other configurations allow explicit package specification. Do not guess default behavior from how `@ComponentScan` or another annotation works.

When certainty matters, declare the scan scope explicitly using the actual API and write a test verifying that commands in the expected package are discovered while out-of-scope commands do not appear.

## 8. Handling Duplicate Registration and Command Conflicts

When an application discovers commands from multiple packages or modules, command name collisions can occur. For example:

```text
module-customer: customer list
module-legacy:   customer list
```

If both are registered in the same runtime, the outcome depends on the version's conflict rules and registration mechanism. The application might fail at startup, reject one declaration, or apply a specific precedence rule. Do not rely on scan order or classpath order to decide which command wins.

To prevent conflicts:

- Plan command names by business domain, such as `customer list` and `legacy customer list`.
- Only scan modules that genuinely need to provide commands.
- Maintain a single place governing command naming and alias conventions.
- Check startup logs and registration error messages when the application starts.
- Write tests verifying that each command name is registered exactly once.

If two commands truly serve the same purpose, merge their behavior or select one implementation through module configuration. Do not keep two duplicate commands just because both classes are valid Java syntax.

## 9. Verifying Command Registration Configuration

Do not stop just because the application starts cleanly. A scan configuration might discover zero commands without failing the context. You need to verify actual runtime behavior.

A helpful verification workflow:

1. Start the application using the active Spring Shell 3.x configuration.
2. Open help or the command listing using the version's built-in mechanism.
3. Confirm the expected command, such as `customer list`, appears.
4. Invoke the command with appropriate input and confirm the service executes.
5. Confirm commands outside the scan scope do not appear if your application enforces module boundaries.
6. Inspect startup logs or errors to catch duplicate commands and beans with missing dependencies.

When writing tests, include both positive and negative cases:

| Case | What to Verify |
|---|---|
| Command inside scanned package | Discovered and invocable |
| Command outside scanned package | Excluded from runtime when the scope requires exclusion |
| Two commands sharing the same key | Application detects the conflict according to defined rules |
| Command requiring an unconfigured service | Startup error identifies the missing dependency |
| Moving a command class to another package | Tests detect that the scan configuration no longer covers the class |

For unit tests, you can test command methods and services in isolation. For scan tests, create a context with the corresponding configuration and verify the registry or help interface using the version's public API. Avoid relying on internal registrar classes if the framework offers a more stable testing API.

## 10. Common Errors and Troubleshooting

### Command Compiles but Does Not Appear in Help

Check whether the command class uses the annotations of the chosen model; whether the enablement configuration has been loaded; whether the class's package falls inside the scan scope; and whether the application is running the proper Spring Shell runtime.

### Command Appears in Development but Vanishes in Packaged Builds

Verify that the package or module containing the command is included in the built artifact and runtime classpath. Check profile configurations, environment-specific scan settings, and module packaging splits.

### A Command Appears Twice or the Application Reports a Conflict

Check whether two command classes share the same key, whether a package is being scanned by multiple configurations, and which modules are pulled in via dependencies. Consolidate or rename keys by convention rather than tweaking scan order.

### Bean Is Found but Command Is Not Registered

Component scanning and command scanning can have different scopes and targets. Verify the command annotations are correct, command infrastructure is enabled, and Spring Shell's registration mechanism is properly configured.

### Annotation Configuration Fails to Compile

Check that imports come from the right Spring Shell 3.x package, dependencies reference the right artifacts, and annotation attributes exist in the minor version you are using. Do not fix compilation errors by copying imports from an example targeting a different version.

## 11. Project Guidelines for Organizing Configuration

A maintainable configuration should answer three questions whenever someone opens the codebase:

1. Where does the application enable the command annotation model?
2. Which packages are allowed to provide commands?
3. What conventions govern command names and owning modules?

Configuration can live in a CLI configuration class or the main application class, as long as it is loaded into the proper Spring context. For larger applications, separating command configuration from infrastructure configuration makes scan scope changes easier to track.

Example layout:

```text
com.acme.support
├── SupportApplication.java
├── configuration
│   └── ShellCommandConfiguration.java
├── shell
│   ├── customer
│   │   └── CustomerCommands.java
│   └── report
│       └── ReportCommands.java
└── service
    ├── CustomerService.java
    └── ReportService.java
```

In this layout, `ShellCommandConfiguration` centralizes enablement or scan configuration; classes in `shell` solely describe commands; services in `service` handle business logic. This separation prevents command classes from opening connections, running queries directly, or holding excessive logic.

## 12. Self-Check

**Question 1.** Why might a class with declared commands still not be invocable from Spring Shell?

**Suggested Answer:** Because declaration only describes the commands. The application must also enable registration infrastructure and discover that class within the configured scan scope.

**Question 2.** What two configuration intents do `@EnableCommand` and `@CommandScan` express?

**Suggested Answer:** `@EnableCommand` relates to activating command annotation infrastructure; `@CommandScan` defines the search scope for command classes. Their exact interaction must follow the minor version's API.

**Question 3.** Why should command scanning not be equated with component scanning?

**Suggested Answer:** Component scanning locates beans by Spring stereotypes; command scanning locates command declarations to register with the runtime. A discovered bean does not automatically prove the command is registered.

**Question 4.** If `CustomerCommands` moves from `com.acme.support.commands` to `com.acme.support.shell.customer`, what should you check?

**Suggested Answer:** Check whether the new package still falls within `@CommandScan` scope, then start the application and verify the command appears at runtime.

**Question 5.** What is a safe way to resolve two modules both declaring `customer list`?

**Suggested Answer:** Identify the owning module for the command, rename a key or merge the implementations, narrow the scan scope, and test to ensure the command is registered only once.

## Conclusion

For command annotations to work in Spring Shell 3.x, the application must configure command discovery and registration. `@EnableCommand` expresses the intent to activate command annotation infrastructure; `@CommandScan` specifies the package search scope for command classes according to the version's API.

Keep configuration in a predictable location, align package scan scopes with functional boundaries, distinguish command scanning from component scanning, and verify results at runtime. When upgrading or changing minor versions, cross-check imports, annotation attributes, and how enablement/scanning work together against the exact version's documentation to avoid syntactically valid configurations that silently fail to register commands.
