# Organizing Packages so Command Classes Are Discovered

In a Spring Shell application using the annotation-based command declaration model, a method only becomes a command when Spring Shell receives the bean containing that method. Therefore, placing command classes in the right packages and letting Spring manage them is an important part of application initialization.

Typically, Spring Boot uses component scanning to find classes annotated with annotations such as @Component, @Service, and related stereotypes. Spring Shell provides @ShellComponent for classes containing command methods. When such a class lies within the scan scope and is instantiated as a bean, Spring Shell can recognize methods annotated with @ShellMethod and register them into the command runtime.

This lesson focuses on how to organize packages for a Spring Shell application, how to determine component scanning scope, how to handle commands located outside the root package, and how to verify that commands have been registered. The goal is to ensure reliable command discovery as the number of commands, services, and modules grows.

## 1. Why Package Organization Affects Command Discovery

Java uses packages to identify classes and organize source code. Spring uses packages as one of the criteria to locate beans through component scanning. Spring Shell then uses the command beans registered in the Spring context to build command execution capabilities.

This process can be described in steps:

1. Spring Boot starts the application and creates the ApplicationContext.
2. Component scanning searches for classes within the configured package scope.
3. Classes matching the component filter are registered as beans.
4. Spring Shell discovers command beans, reads metadata from command declaration annotations, and registers the corresponding commands.
5. Once the application is ready, users can invoke commands by their declared names.

~~~mermaid
flowchart TD
    A["Spring Boot starts"] --> B["Determine scanned packages"]
    B --> C["Component scanning finds classes"]
    C --> D{"Does class have matching stereotype?"}
    D -- "No" --> E["Do not create a bean from this class"]
    D -- "Yes" --> F["Register bean in ApplicationContext"]
    F --> G{"Does command class have Spring Shell configuration?"}
    G -- "No" --> H["Bean is managed but no annotation commands created"]
    G -- "Yes" --> I["Spring Shell reads @ShellMethod"]
    I --> J["Command is added to runtime"]
    J --> K["User invokes command"]
~~~

Therefore, simply creating a Java file inside a folder named command or commands is not enough for Spring to discover it. What matters is the package declaration in the Java file, Spring's scan scope, and the required annotations.

Three concepts need to be distinguished:

- **Java package:** the package name declared at the top of a source file, such as com.example.customercli.command.
- **Component scanning:** the mechanism by which Spring locates and registers properly annotated classes in specified packages.
- **Command discovery:** the process by which Spring Shell recognizes beans with command declarations and registers them into the execution engine.

Spring Shell does not automatically scan every directory in a project just because a folder name contains the word command. It operates based on beans already registered by Spring and the command declaration model of the library version in use.

## 2. Placing the Entry-Point Class in the Application Root Package

For a typical Spring Boot application, the clearest organization is to place the @SpringBootApplication class in the root package, then place commands, services, repositories, and configuration in subpackages.

Example structure:

~~~text
src/main/java/
└── com/example/customercli/
    ├── CustomerCliApplication.java
    ├── command/
    │   ├── CustomerCommands.java
    │   └── ReportCommands.java
    ├── service/
    │   ├── CustomerService.java
    │   └── ReportService.java
    ├── repository/
    │   └── CustomerRepository.java
    └── config/
        └── ShellConfiguration.java
~~~

Corresponding package declarations:

~~~java
// CustomerCliApplication.java
package com.example.customercli;
~~~

~~~java
// CustomerCommands.java
package com.example.customercli.command;
~~~

~~~java
// CustomerService.java
package com.example.customercli.service;
~~~

When the application starts from CustomerCliApplication, the default component scanning of @SpringBootApplication starts from the package containing this class and searches its subpackages. Consequently, command, service, and configuration classes under com.example.customercli can be found via the default mechanism.

The entry-point class can be written as follows:

~~~java
package com.example.customercli;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class CustomerCliApplication {

    public static void main(String[] args) {
        SpringApplication.run(CustomerCliApplication.class, args);
    }
}
~~~

With this layout, the application usually does not need an extra @ComponentScan declaration. Spring Boot already sets the scan scope based on the application class's package.

### 2.1. Parent and Subpackage Rules

Suppose the entry-point class belongs to package com.example.customercli. The following packages fall within the subpackage scope:

- com.example.customercli.command
- com.example.customercli.service
- com.example.customercli.repository
- com.example.customercli.config
- com.example.customercli.command.admin

The following packages are not subpackages of com.example.customercli:

- com.example.commands
- com.example.shared.shell
- com.example.customercli_tools

Note the last one: package hierarchy is determined by dot-separated segments. com.example.customercli_tools is a separate package, not under com.example.customercli.

### 2.2. Avoiding Placing the Entry-Point Class in a Deep Package

If the entry-point class resides in com.example.customercli.bootstrap, the default scan scope starts from the bootstrap package and its subpackages. Sibling packages such as com.example.customercli.command or com.example.customercli.service will not be scanned automatically.

Therefore, place CustomerCliApplication in the root package com.example.customercli. This structure also gives other parts of the application a clear reference point.

Do not place the entry-point class in the default package—that is, a Java file with no package declaration. Scanning from the default package can cause Spring to examine an overly broad classpath scope and lead to hard-to-control issues.

## 3. Declaring Command Classes Properly

Once a package is within the scan scope, the command class still needs to be declared according to the Spring Shell model used by the project.

In the annotation-based model, @ShellComponent marks the class containing commands. Methods are exposed to users with @ShellMethod.

Example:

~~~java
package com.example.customercli.command;

import com.example.customercli.service.CustomerService;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellOption;

@ShellComponent
public class CustomerCommands {

    private final CustomerService customerService;

    public CustomerCommands(CustomerService customerService) {
        this.customerService = customerService;
    }

    @ShellMethod(
        key = "customer find",
        value = "Look up customer by ID"
    )
    public String find(
            @ShellOption(value = "--id") long customerId) {
        return customerService.findById(customerId);
    }
}
~~~

The CustomerCommands class is in package com.example.customercli.command, a subpackage of the root package. The @ShellComponent annotation lets Spring recognize the class as a component. Constructor injection provides the Spring-managed CustomerService. The @ShellMethod annotation describes the command users can invoke.

The service can live in another subpackage:

~~~java
package com.example.customercli.service;

import org.springframework.stereotype.Service;

@Service
public class CustomerService {

    public String findById(long customerId) {
        if (customerId == 1001L) {
            return "1001 - Nguyen An";
        }

        return "Customer not found with ID " + customerId;
    }
}
~~~

When Spring initializes the context, component scanning finds both CustomerCommands and CustomerService. Spring creates the beans and injects the service into the command. Spring Shell then reads command metadata from the registered bean.

A class annotated with @ShellComponent that lies outside the scan scope will not be registered this way. Conversely, a class that is scanned and instantiated as a bean without declaring commands according to the appropriate model still will not produce invocable commands.

## 4. When Command Classes Live Outside the Root Package

In a large project, commands might be placed in a shared package or a separate module. In that case, the command's package may lie outside the entry-point class's root package.

Example:

~~~text
src/main/java/
├── com/example/customercli/
│   ├── CustomerCliApplication.java
│   └── service/
│       └── CustomerService.java
└── com/example/shared/shell/
    └── SharedCommands.java
~~~

If the application only scans com.example.customercli, the SharedCommands class in com.example.shared.shell will not be found by default. We need to expand the component scanning scope.

### 4.1. Using scanBasePackages

You can declare multiple base packages using the scanBasePackages attribute of @SpringBootApplication:

~~~java
package com.example.customercli;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication(
    scanBasePackages = {
        "com.example.customercli",
        "com.example.shared.shell"
    }
)
public class CustomerCliApplication {

    public static void main(String[] args) {
        SpringApplication.run(CustomerCliApplication.class, args);
    }
}
~~~

Spring will search for components in both packages and their subpackages. This approach works well when the packages to scan are clearly defined and rarely change.

Package names passed as strings must be updated when refactoring. If a package name is misspelled or does not exist on the runtime classpath, the command class will still go undiscovered.

### 4.2. Using scanBasePackageClasses

A refactoring-safer option is to use scanBasePackageClasses. Create a marker class or interface placed inside the package that needs to be scanned.

For example, inside package com.example.shared.shell there is a marker interface:

~~~java
package com.example.shared.shell;

public interface SharedShellPackage {
}
~~~

The entry-point class uses these classes as package anchors:

~~~java
package com.example.customercli;

import com.example.shared.shell.SharedShellPackage;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication(
    scanBasePackageClasses = {
        CustomerCliApplication.class,
        SharedShellPackage.class
    }
)
public class CustomerCliApplication {

    public static void main(String[] args) {
        SpringApplication.run(CustomerCliApplication.class, args);
    }
}
~~~

Spring uses the package containing each passed class as a base package to scan. This avoids typos in string package names and enables better IDE refactoring support.

A marker interface does not need any business logic. Its sole purpose is to represent the package for scanning configuration.

### 4.3. Using @ComponentScan in a Configuration Class

In some layouts, you can declare the scan scope directly using @ComponentScan:

~~~java
@Configuration
@ComponentScan(basePackages = {
    "com.example.customercli",
    "com.example.shared.shell"
})
public class ComponentScanConfiguration {
}
~~~

This configuration class must itself be discovered by Spring, such as residing under the application's root package or being explicitly imported. Avoid configuring component scanning in multiple places with overlapping scopes that are hard to reason about. Choose one clear way to express the scan scope so maintainers can understand it easily.

### 4.4. Using @Import for Specific Components

If only a few classes need explicit registration, @Import can be used to bring classes into the Spring context:

~~~java
@Configuration
@Import(SharedCommands.class)
public class ShellCommandConfiguration {
}
~~~

This approach is useful when registering a fixed set of components. For a large number of commands or shared packages, component scanning generally scales better.

Do not register the same class through both component scanning and @Import without a clear reason. Overlapping configuration can cause duplicate registration or bean name conflicts depending on how it is declared.

## 5. Organizing Packages in Multi-Module Projects

When a Spring Shell application is split into multiple modules, package layout must go hand in hand with inter-module dependency management.

Example project structure:

~~~text
customer-platform/
├── customer-cli/
│   └── src/main/java/com/example/customercli/
│       ├── CustomerCliApplication.java
│       └── command/
│           └── CustomerCommands.java
├── customer-core/
│   └── src/main/java/com/example/customer/core/
│       └── CustomerService.java
└── shared-shell/
    └── src/main/java/com/example/shared/shell/
        └── SharedCommands.java
~~~

The customer-cli module is the application module containing the main class. The customer-core module contains business logic. The shared-shell module contains shared commands if the architecture genuinely requires sharing them.

For a command class in shared-shell to be discovered, all of the following conditions must be satisfied simultaneously:

1. The module containing the command class must be declared as a dependency of the runnable application module.
2. That module's classes must be present on the runtime classpath.
3. The command class's package must lie within the component scanning scope or be explicitly registered.
4. The command class must have valid annotations and dependencies for Spring to create a bean.
5. The command's dependencies must be satisfiable by Spring.

Component scanning does not automatically load missing modules into the application. If a library is not declared in the runnable module's dependencies, adding its package to scanBasePackages still will not find classes that are absent from the classpath.

If multiple modules provide commands, define clearly which module owns which command group. Avoid having multiple modules declare commands with the same name or register the same command class through multiple mechanisms.

## 6. Distinguishing Component Scanning from Other Scanning Mechanisms

The scanBasePackages attribute of @SpringBootApplication configures component scanning. It does not automatically change every scan scope of other Spring integrations.

For example, an application may need separate mechanisms:

- @EntityScan to specify packages containing JPA entities.
- @EnableJpaRepositories to specify packages containing Spring Data repositories.
- Library-specific configurations to locate mappers, plugins, or resources.

Therefore, if commands are discovered while repositories or entities are not found, check the corresponding scanning mechanism instead of assuming application component scanning is misconfigured.

This is an important point when organizing multi-module applications: each kind of component may have its own registration mechanism and scan scope.

## 7. Conditions That Prevent Command Discovery

When a command does not appear in the application, check each layer of potential causes in order.

| Cause | Symptom | Resolution |
|---|---|---|
| Command class is outside scanned packages | Application runs, but the command does not appear | Place the class under the root package or expand scanBasePackages |
| Package declared in Java file is wrong | Directory path looks correct, yet scanning cannot find the class | Check the package declaration and compiled package structure |
| Missing @ShellComponent in annotation-based model | Class may not be registered as a command component | Annotate the class with the appropriate Spring Shell annotation |
| Method missing @ShellMethod | Bean exists, yet method is not exposed as an annotation command | Check the annotation and method configuration |
| Module containing command is not on runtime classpath | IDE can open the code, yet the application cannot load the class | Check dependencies of the runnable module |
| Component filter excludes the class | Package is in scan scope, yet the bean is still not created | Check includeFilters, excludeFilters, and useDefaultFilters |
| Profile or configuration condition not satisfied | Bean only exists in certain environments | Check @Profile and bean creation conditions |
| Command dependency cannot be instantiated | Application may fail at startup | Check bean creation errors and constructor dependencies |
| Overlapping registration configuration | May encounter bean or command name conflicts | Remove duplicate registration config and use distinct command names |

Another note is that Spring must successfully create a bean before Spring Shell can use it. Consequently, an error message may point to a command's dependency rather than directly mentioning package scanning. Read the root cause in the stack trace, especially errors related to bean creation or dependency resolution.

## 8. Verifying Whether Spring Has Registered the Command Class

Do not rely solely on directory structure to conclude that a command has been discovered. Verify from the Spring ApplicationContext and from command execution.

### 8.1. Checking Beans in ApplicationContext

You can write a Spring Boot test to confirm that the command class has been created as a bean:

~~~java
@SpringBootTest
class CommandDiscoveryTest {

    @Autowired
    private ApplicationContext applicationContext;

    @Test
    void customerCommandsShouldBeRegistered() {
        Map<String, CustomerCommands> commands =
                applicationContext.getBeansOfType(CustomerCommands.class);

        assertThat(commands).hasSize(1);
    }
}
~~~

If the result contains one bean, it confirms Spring has registered the command class. If the map is empty, inspect package scanning, annotations, and module dependencies.

This test verifies that the bean exists. It does not yet prove every command method was successfully registered by Spring Shell. Further verification of the command runtime using the API of the Spring Shell version in use is needed.

### 8.2. Checking Commands from the Shell Interface

In interactive mode, you can use Spring Shell's help command group to view exposed commands. With the sample command, confirm that customer find appears with its corresponding description.

Then run a test invocation:

~~~text
shell:> customer find --id 1001
1001 - Nguyen An
~~~

If the bean exists yet the command does not appear in the help list, check the command annotations, Spring Shell configuration, and the command registration mechanism of the version in use.

### 8.3. Checking During Tests and Packaging

A command can work in an IDE environment yet fail after packaging if the module containing the command is missing from runtime dependencies or the runtime configuration differs from the test configuration.

You should test at least three scenarios:

- Launching the application from the main class in the development environment.
- Running Spring context integration tests.
- Running the packaged application artifact with the intended deployment configuration.

If commands live in a shared library, verify that the dependency is packaged properly and the package remains within scan scope when running the actual application.

## 9. Package Organization Conventions to Adopt

A good package structure should help developers locate commands, understand dependency relationships, and extend the application without modifying lots of configuration.

You can apply the following conventions:

**Place the main class in the root package.** This is the simplest way for the default scan scope to cover application components.

**Separate commands from services.** The command package holds classes that accept input and present results. The service package holds business logic. This prevents commands from turning into dumps for all application processing.

**Group commands by business domain.** As the number of commands grows, you can organize into customer, report, user, or admin subpackages under the command package. Subpackages still fall under the default scan scope if the main class is placed properly.

**Use shared packages only for genuinely shared components.** Move commands into a shared module only when there is a clear reuse need. When doing so, make dependency configuration and scan scope explicit.

**Avoid overly broad scanning.** Scanning entire packages of many libraries can create unintended beans, increase conflict risks, and make startup time unpredictable. Choose your application root packages and required modules intentionally.

**Do not rely on folder names in place of package declarations.** When moving files or renaming packages, check both the package declaration and component scanning configuration.

**Do not register the same command twice.** Use a single clear registration mechanism per command class, avoiding overlapping scans and duplicate imports.

## 10. Complete Example of Structure and Discovery

Suppose the Customer CLI application has the following components:

~~~text
src/main/java/
└── com/example/customercli/
    ├── CustomerCliApplication.java
    ├── command/
    │   └── CustomerCommands.java
    └── service/
        └── CustomerService.java
~~~

Entry-point class:

~~~java
package com.example.customercli;

@SpringBootApplication
public class CustomerCliApplication {

    public static void main(String[] args) {
        SpringApplication.run(CustomerCliApplication.class, args);
    }
}
~~~

Service:

~~~java
package com.example.customercli.service;

@Service
public class CustomerService {

    public String findById(long id) {
        return id == 1001L
                ? "1001 - Nguyen An"
                : "Customer not found with ID " + id;
    }
}
~~~

Command:

~~~java
package com.example.customercli.command;

@ShellComponent
public class CustomerCommands {

    private final CustomerService customerService;

    public CustomerCommands(CustomerService customerService) {
        this.customerService = customerService;
    }

    @ShellMethod(
        key = "customer find",
        value = "Look up customer by ID"
    )
    public String find(@ShellOption("--id") long id) {
        return customerService.findById(id);
    }
}
~~~

All three classes belong to the root package or subpackages of com.example.customercli. Therefore, Spring Boot can discover the components via its default mechanism. Spring IoC creates CustomerService and CustomerCommands, then injects the service into the command. Spring Shell reads the metadata of the find method and exposes the customer find command.

Users can invoke:

~~~text
shell:> customer find --id 1001
1001 - Nguyen An

shell:> customer find --id 2002
Customer not found with ID 2002
~~~

If CustomerCommands is later moved to com.example.shared.shell, we must update the component scanning scope or register the bean explicitly. Simply moving the file to another directory in the IDE will not automatically make Spring scan the new package.

The illustrative example uses the annotation-based command declaration model. If a project uses a direct command registration API or the Command/CommandRegistration model from another Spring Shell version, follow that API's bean creation and command registration mechanisms. The general principle remains: an active component must be instantiated and registered in the application context or command runtime using the exact mechanism chosen by the application.

## 11. Checklist When Adding a New Command Class

Before concluding a command is ready, check:

- [ ] The package line in the Java file matches the intended package structure.
- [ ] The package sits under the main class's root package or is declared in the scan scope.
- [ ] The module containing the command class is on the runtime classpath.
- [ ] The command class uses annotations or a registration mechanism matching the Spring Shell version.
- [ ] Command methods have valid declaration metadata.
- [ ] All constructor dependencies have corresponding beans.
- [ ] No filter or profile unintentionally excludes the component.
- [ ] ApplicationContext contains the command bean.
- [ ] The command appears in shell help or the corresponding command registry.
- [ ] The command works when running the packaged application artifact.

## 12. Conclusion

For Spring Shell to discover annotation-based command classes, the command class must be registered as a bean by Spring and have appropriate command configuration. The simplest organization is placing the Spring Boot entry-point class in the root package, then placing commands, services, repositories, and configuration in subpackages.

When commands reside outside the root package, expand component scanning with scanBasePackages, scanBasePackageClasses, @ComponentScan, or register explicitly with @Import. For multi-module projects, also ensure the module containing the commands is present on the runtime classpath.

Understanding the relationship between Java packages, component scanning, bean registration, and command discovery helps diagnose issues faster, avoid overly broad scanning configurations, and keep a CLI application maintainable as more commands are added.
