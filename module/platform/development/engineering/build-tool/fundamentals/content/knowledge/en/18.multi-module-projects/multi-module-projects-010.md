# Distinguishing Monorepos, Multi-Project Builds, and Composite Builds

As a Java system grows, source code is often divided into multiple parts: applications, shared libraries, build tools, integration adapters, and independent services. There are several ways to organize these parts in a repository and in Gradle. Three terms that are easily conflated are **monorepo**, **multi-project build**, and **composite build**.

They describe different dimensions:

- **Monorepo** describes how source code is organized in version control: multiple projects or components reside in a single repository.
- **Multi-project build** describes the structure of one Gradle build: a single root build manages multiple Gradle projects/subprojects through one settings file.
- **Composite build** describes combining multiple independent Gradle builds in a single workspace session: each build retains its own settings and boundaries, while Gradle coordinates them—for instance, substituting a module dependency with project sources from an included build.

These three concepts are not mutually exclusive. A monorepo can contain one multi-project build, multiple independent Gradle builds, or a composite build spanning multiple builds. A multi-project build can also live inside a repository containing only a single application. A composite build can combine builds located in the same repository or across different repositories on a developer's machine.

To pick the right structure, separate three questions: where source code is stored, what boundaries divide Gradle builds, and how projects depend on one another.

## 1. Three Concepts Answer Three Different Questions

| Concept | Question Answered | Primary Boundary | Common Configuration |
|---|---|---|---|
| Monorepo | Which repository stores the components? | Repository/version control | Git repository, directories, and ownership conventions |
| Multi-project build | Which projects make up a single Gradle build? | Gradle build root | `settings.gradle`, `include`, `project(...)` |
| Composite build | Which independent Gradle builds are coordinated? | Multiple Gradle build roots | `includeBuild(...)`, dependency substitution |

The relationships can be represented as follows:

~~~mermaid
flowchart TD
    R["Git repository"] --> M["Monorepo: one repo holding multiple components"]
    M --> B1["Gradle build A"]
    M --> B2["Gradle build B"]
    B1 --> P1["Project :app"]
    B1 --> P2["Project :domain"]
    B2 --> P3["Project :build-logic"]
    B1 -. "Composite build can include" .-> B2
~~~

This diagram illustrates just one layout. There is no rule that a repository must hold exactly one Gradle build, or that one Gradle build must contain every component of a product.

Another key point: **monorepo does not mean monolith**. A monorepo is a source-code storage choice. Monolith, modular monolith, and microservices are software architecture or deployment choices. A monorepo can certainly house multiple microservices built and deployed independently.

## 2. Monorepo Is a Repository Organization Model

A monorepo (monolithic repository) is a way of storing multiple projects, libraries, applications, or services in the same Git repository. Components can share commit history, developer tooling, review rules, and certain infrastructure configuration.

Example of a Java repository:

~~~text
commerce-platform/
├── services/
│   ├── orders-service/
│   ├── payments-service/
│   └── inventory-service/
├── libraries/
│   ├── money-types/
│   ├── observability/
│   └── security-client/
├── tools/
│   └── data-migration/
├── build-logic/
├── docs/
└── README.md
~~~

This structure only shows directory layout. It does not yet tell you whether the repository has one Gradle build or many Gradle builds. Each service or library directory could be a subproject of a single root build, or the root of an independent Gradle build.

### 2.1. Advantages of a Monorepo

A monorepo can offer several benefits:

- **Atomic cross-component changes:** one commit can update a library's API and its consumers together.
- **Easy discovery of related code:** developers can search services, libraries, and docs in the same repository.
- **Shared conventions:** teams can standardize formatters, static analysis, build logic, and dependency policies.
- **Cross-component change review:** pull requests can show the full impact of a change across multiple projects.
- **Coordinated versioning:** when needed, multiple components can bump versions or release on a shared milestone.
- **Tooling reuse:** CI, scripts, convention plugins, and verification workflows can be organized centrally.

These benefits do not appear automatically just because all code sits in one repository. They require ownership conventions, directory structure, build boundaries, and well-designed CI.

### 2.2. Costs and Challenges of a Monorepo

Large repositories also introduce challenges:

- Checkouts, indexing, or Git operations can become heavy when a repository holds many files and deep history.
- Building the entire repository on every change can take too long.
- A change in a shared library can affect many consumers.
- Directory-based access control and ownership need clear design.
- CI must determine which projects are affected to avoid running every pipeline unnecessarily.
- Teams can become coupled to a shared release schedule unless versioning is designed appropriately.
- Shared build rules can grow complex when components have differing requirements.

These issues are addressed through proper build, dependency, and CI design. Splitting into multiple repositories does not make them disappear; it shifts part of the cost into version management, publishing, and cross-repository integration.

### 2.3. A Monorepo Does Not Dictate Gradle Build Topology

The same monorepo layout can be implemented in several ways.

**A single multi-project build:**

~~~text
commerce-platform/
├── settings.gradle
├── build.gradle
├── services/
│   ├── orders-service/
│   └── payments-service/
└── libraries/
    ├── money-types/
    └── observability/
~~~

**Multiple independent Gradle builds:**

~~~text
commerce-platform/
├── services/
│   ├── orders-service/
│   │   ├── settings.gradle
│   │   └── build.gradle
│   └── payments-service/
│       ├── settings.gradle
│       └── build.gradle
└── libraries/
    ├── money-types/
    │   ├── settings.gradle
    │   └── build.gradle
    └── observability/
        ├── settings.gradle
        └── build.gradle
~~~

**Multiple builds combined into a composite:**

~~~text
commerce-platform/
├── settings.gradle
├── services/
│   ├── orders-service/
│   └── payments-service/
├── libraries/
│   └── money-types/
└── build-logic/
~~~

In the last example, one build's settings can use `includeBuild` to coordinate other builds. Monorepo describes only the repository; Gradle configuration defines the build topology.

## 3. Multi-Project Build: One Gradle Build, Multiple Projects

A multi-project build is a single Gradle build with a root project and one or more subprojects. Project structure is declared in the root build's settings file.

For example:

~~~text
commerce-platform/
├── settings.gradle
├── build.gradle
├── orders-app/
│   └── build.gradle
├── orders-domain/
│   └── build.gradle
└── reporting/
    └── build.gradle
~~~

The `settings.gradle` file:

~~~groovy
rootProject.name = 'commerce-platform'

include 'orders-app'
include 'orders-domain'
include 'reporting'
~~~

Gradle recognizes three subprojects with project paths:

- `:orders-app`
- `:orders-domain`
- `:reporting`

Each project can apply plugins, declare dependencies, and define its own source sets, tasks, and artifacts. The root project can manage shared configuration or coordinate build-wide tasks.

### 3.1. Dependencies Between Subprojects

In a multi-project build, a project can declare a project dependency directly:

~~~groovy
// orders-app/build.gradle
plugins {
    id 'application'
}

dependencies {
    implementation project(':orders-domain')
}
~~~

This tells Gradle that `orders-domain`'s output/component is a dependency of `orders-app`. Gradle sets up the necessary task relationships to build the producer before the consumer uses the output.

Example graph:

~~~text
:orders-app
    |
    +---- project dependency ----> :orders-domain
                                      |
                                      +---- external dependency ----> jackson
~~~

A project dependency is declared using a project path within the same Gradle build. This is the right mechanism when modules share a build boundary and need coordinated development, testing, or building.

### 3.2. Shared Configuration in the Root Project

The root build can apply shared configuration. For example:

~~~groovy
allprojects {
    group = 'com.example'
    version = '1.0.0'
}

subprojects {
    repositories {
        mavenCentral()
    }
}
~~~

Or declare plugins at the root without applying them immediately:

~~~groovy
plugins {
    id 'java' apply false
    id 'application' apply false
}
~~~

Each subproject then applies the plugins it needs. For large projects, convention plugins help avoid repeating long configuration blocks across projects.

Use root configuration deliberately. Blocks such as `allprojects` or `subprojects` have broad reach and can cause new projects to receive unexpected configuration. Clear build logic helps developers see which conventions apply to which projects.

### 3.3. A Single Invocation Can Orchestrate Multiple Projects

From the root directory, you can run a task on one project:

~~~bash
./gradlew :orders-app:build
~~~

Or run tasks with the same name across matching projects:

~~~bash
./gradlew build
~~~

Gradle builds a task graph from the requested tasks and dependencies between them. Running `:orders-app:build` can pull in necessary tasks from `orders-domain` because of the project dependency. Running `build` at the root can execute build tasks wired to subproject lifecycle tasks, depending on build configuration.

A single build invocation does not necessarily run every task of every project. Gradle runs only the tasks present in the requested task graph and their prerequisite tasks.

### 3.4. Advantages of a Multi-Project Build

A multi-project build fits when components are tightly coordinated in development:

- Projects can reference each other via project dependencies.
- An API change and its consumers can be compiled/tested in the same invocation.
- The root build can share toolchains, repositories, and conventions.
- The task graph reflects build relationships between projects.
- Gradle can run independent tasks in parallel when conditions permit.
- Developers have one clear entry point to build or test the system.

### 3.5. Limits of One Large Build Boundary

When every project resides in one build, settings and build logic become the central coordinator. In very large repositories, this can lead to:

- Complex settings and configuration logic.
- Longer configuration times as projects and plugins grow.
- Difficulty for teams to maintain independent build boundaries.
- Wide-reaching impact from changes to shared configuration.
- Coupled release lifecycles across projects if workflows do not support separate versioning.

Gradle offers optimizations such as the configuration cache and project isolation depending on version/plugin support, but do not use them as an excuse to force every project into a single build. Structure should reflect real ownership, dependency, and release boundaries.

## 4. Composite Build: Combining Multiple Independent Gradle Builds

A composite build is a set of independent Gradle builds coordinated by Gradle during a single working session. Each included build retains its own settings, project structure, and build logic. The main build declares other builds via `includeBuild`.

For example:

~~~text
workspace/
├── orders-app/
│   ├── settings.gradle
│   └── build.gradle
└── money-types/
    ├── settings.gradle
    └── build.gradle
~~~

`orders-app` and `money-types` are two separate Gradle builds. Each has its own settings file. During local development, the app build can include the library build:

~~~groovy
// orders-app/settings.gradle
rootProject.name = 'orders-app'

includeBuild('../money-types')
~~~

If a dependency in `app` has coordinates matching a component provided by an included build, Gradle can automatically substitute the external module dependency with the corresponding project from the included build. This is dependency substitution in a composite build.

For example, the app build declares:

~~~groovy
// orders-app/build.gradle
repositories {
    mavenCentral()
}

dependencies {
    implementation 'com.example:money-types:1.2.0'
}
~~~

The included build has a project providing the matching module:

~~~groovy
// money-types/build.gradle
group = 'com.example'
version = '1.2.0'
~~~

When coordinates of a project in the included build match the module dependency, Gradle can use the local source project instead of downloading a published binary from a repository. Thus, a developer can edit the library and verify the consumer immediately in the workspace without publishing a snapshot for every change.

Ensure group, module name, and version/coordinates align with the dependency being substituted. If they do not match, configure explicit substitution rules or adjust publication identity.

### 4.1. An Included Build Keeps Its Own Boundaries

A composite build does not merge builds into one giant multi-project build. Each included build has:

- Its own settings file.
- Its own root project.
- Its own project paths within its build.
- Its own build logic and plugin management.
- Its own dependency repositories and versioning per its configuration.
- The ability to build independently when not included.

The main build coordinates builds through a composite relationship. This is an important boundary: an included build does not become a subproject merely because it is declared with `includeBuild`.

### 4.2. Dependency Substitution in Composite Builds

Dependency substitution lets Gradle replace a module dependency with another component. When the composite build recognizes matching coordinates, substitution can happen automatically.

If coordinates do not match or a project does not auto-register the expected module, configure substitution explicitly:

~~~groovy
// orders-app/settings.gradle
includeBuild('../money-types') {
    dependencySubstitution {
        substitute module('com.example:money-types')
            .using project(':')
    }
}
~~~

In this example, the dependency with coordinates `com.example:money-types` is substituted with the root project of the included build. For an included build with multiple projects, point to the corresponding project path inside that build.

Verify module coordinates and project paths carefully. Substitution is a resolution rule affecting the dependency graph; misconfiguring it can give the consumer the wrong component.

### 4.3. Composite Builds Do Not Require Pre-Publishing for Local Development

A major benefit is developing multiple independent builds as if they were working together in one workspace:

~~~text
workspace/
├── checkout-service/
├── pricing-library/
└── tax-library/
~~~

The `checkout-service` build can include both library builds. When dependency coordinates match, Gradle uses project sources from the included builds. Developers can modify library APIs and build the consumer to catch integration issues early.

When CI or a release needs to verify real publication, still test publishing and consuming from the repository separately. Composite substitution proves source integration in the workspace; it does not prove publication metadata on an artifact repository is correct.

### 4.4. Running Builds Independently and Combined

An included build can still be run independently from its own directory:

~~~bash
cd money-types
./gradlew build
~~~

When coordinating with the consumer, run Gradle from the main build that includes the other build:

~~~bash
cd ../orders-app
./gradlew build
~~~

Gradle resolves the app's dependency via the included build and executes the required tasks in that build. Exact execution depends on the requested tasks and dependencies.

The key point is that the library build remains independently buildable and testable. The composite build simply adds coordination when integration is needed.

## 5. Build Logic Can Also Be an Included Build

A common pattern is separating convention plugins or build logic into its own build. For example:

~~~text
commerce-platform/
├── settings.gradle
├── build.gradle
├── services/
│   ├── orders/
│   └── payments/
└── build-logic/
    ├── settings.gradle
    └── convention/
        └── build.gradle
~~~

The main build can include build logic inside `pluginManagement`:

~~~groovy
// settings.gradle
pluginManagement {
    includeBuild('build-logic')
}

rootProject.name = 'commerce-platform'
include 'services:orders'
include 'services:payments'
~~~

Build logic provides convention plugins for projects to apply:

~~~groovy
plugins {
    id 'com.example.java-library-conventions'
}
~~~

This encapsulates build logic into a structured, testable, reusable Gradle build. It also keeps the root build script from accumulating excessive repeated configuration.

`buildSrc` is another mechanism for holding build logic tied closely to the current build. When you want build logic with clear boundaries and reusability, an included build like `build-logic` is often the more flexible choice. The two mechanisms integrate differently; do not treat `buildSrc` and an included build as identical concepts.

## 6. Comparing Multi-Project Builds and Composite Builds

Both structures allow coordinating multiple projects or components, but their build boundaries differ.

| Criterion | Multi-project build | Composite build |
|---|---|---|
| Number of Gradle builds | One build | Multiple independent builds |
| Settings | One settings file for the build | Each included build has its own settings |
| Project relationship | Subprojects within the same build | Main build includes other builds |
| Internal dependencies | `project(':module')` | Typically module coordinates and substitution |
| Independent buildability | Subprojects lack separate settings/root builds under standard structure | Included builds can build independently |
| Build logic | Can be shared from root/convention plugins | Each build keeps its own logic; can include shared build logic |
| Versioning | Can be synchronized or independent per configuration | Builds can manage versions independently |
| Typical use case | Modules belonging to one product and build/release lifecycle | Coordinating independent builds or developing library sources alongside consumers |
| Ownership boundary | Usually inside one build boundary | Can reflect distinct team/repository/build boundaries |

### 6.1. Multi-Project Example

~~~groovy
// settings.gradle
rootProject.name = 'commerce-platform'
include 'orders-app', 'orders-domain'
~~~

~~~groovy
// orders-app/build.gradle
dependencies {
    implementation project(':orders-domain')
}
~~~

Two projects in the same build. Dependencies use project paths.

### 6.2. Composite Example

~~~groovy
// orders-app/settings.gradle
rootProject.name = 'orders-app'
includeBuild('../orders-domain')
~~~

~~~groovy
// orders-app/build.gradle
dependencies {
    implementation 'com.example:orders-domain:1.0.0'
}
~~~

The app build and domain build are independent. When coordinates match, the composite build can substitute the module dependency with the included build's source project.

Both examples can provide a very similar development experience, yet they manage settings, project identity, and build lifecycles differently.

## 7. How Monorepos, Multi-Project Builds, and Composite Builds Combine

Do not view these three concepts as mutually exclusive choices. Many valid combinations exist.

| Repository | Gradle Topology | Example |
|---|---|---|
| Single monorepo | One multi-project build | One root build managing apps, libraries, and modules |
| Single monorepo | Multiple independent builds | Each service has its own settings and pipeline |
| Single monorepo | Composite build | Root/consumer build includes libraries or build-logic |
| Multiple repositories | One independent build per repo | Services publish and consume libraries through a repository |
| Multiple repositories | Local composite build | Developer checks out multiple repos and includes library source builds during development |
| Single repository | Single simple project | No need for multi-project or composite just because a repo has multiple folders |

### 7.1. A Monorepo with Multiple Independent Builds

For example:

~~~text
platform/
├── orders-service/
│   ├── settings.gradle
│   └── build.gradle
├── payments-service/
│   ├── settings.gradle
│   └── build.gradle
├── inventory-service/
│   ├── settings.gradle
│   └── build.gradle
└── shared-libraries/
    ├── money-types/
    └── api-contracts/
~~~

Each service can be built, tested, and deployed independently. Shared libraries are published to an internal repository. When a developer wants to edit a library and a consumer together, they can check out the library and use a composite build in their local workspace.

This preserves service release boundaries while still supporting integrated development.

### 7.2. A Multi-Project Build Inside a Monorepo

For example:

~~~text
platform/
├── settings.gradle
├── build.gradle
├── services/
│   ├── orders/
│   └── payments/
└── libraries/
    ├── money-types/
    └── api-contracts/
~~~

Root settings includes the projects. Services use project dependencies on the libraries. CI can build relevant parts using the task graph and path filtering rules.

This fits when the team wants a unified build graph and API/consumer changes are frequently verified together.

### 7.3. A Composite Build of Builds in the Same Repository

For example:

~~~text
platform/
├── apps/
│   └── orders-app/
├── libraries/
│   └── money-types/
└── build-logic/
~~~

`orders-app` has its own settings and includes `money-types` and `build-logic`. All three live in one Git repository yet remain separate Gradle builds. This is useful when each part should keep independent configuration and build lifecycles.

## 8. Choosing a Structure by Dependency and Release Boundaries

There is no single best topology for every project. Practical factors must be weighed.

### 8.1. Coupling Between Projects

If modules always change together, frequently require coordinated compilation/testing, and belong to a single product, a multi-project build may be simpler.

If libraries or services can be developed, tested, and released independently, separate builds may reflect those boundaries better. Composite builds help coordinate sources when needed without forcing builds to merge as subprojects.

### 8.2. Team Ownership

If multiple teams work in the same repository, clarify:

- Who owns each library's API?
- Who approves changes in each service?
- Which build conventions are mandatory?
- Which components are allowed to release independently?
- When a library changes, which consumers must be verified?

A multi-project build does not automatically create clear ownership. A composite build does not automatically guarantee team independence either. Those boundaries must be defined via `CODEOWNERS`, review workflows, API contracts, and release policies.

### 8.3. Versioning and Release Cadence

Projects in a multi-project build can share a version or use separate versions. Gradle does not force every subproject to have the same version. However, if many projects ship on a single release train, sharing a version can simplify compatibility tracking.

With independent builds, each build can usually release its own version. Consumers declare the matching module coordinates. Composite builds let you replace published dependencies with local sources during development.

Distinguish:

- **Build version:** version assigned to a project/artifact.
- **Repository revision:** Git commit containing the source.
- **Release version:** version published to consumers.
- **Included build substitution:** local source project used in place of a module dependency in a composite.

These concepts are related but do not necessarily coincide.

### 8.4. Impact on CI

In a monorepo, CI usually needs to determine which projects are affected by a change. It can use:

- Changed-file path analysis.
- Inter-project dependency graphs.
- The Gradle task graph.
- Conventions for selecting appropriate test suites.
- Remote build cache and configuration cache where compatible.

In a multi-project build, Gradle understands internal project dependencies and can construct the task graph from those relationships. Still, the pipeline must decide whether to run root lifecycle tasks or only tasks of affected projects.

With multiple independent builds or a composite build, CI can run each build in its own pipeline, or create an integration job that includes the needed builds. This preserves independent release pipelines while retaining an interaction testing step.

### 8.5. Configuration Time and Build Scale

A build with a huge number of projects/plugins can spend significant time in the configuration phase. Splitting a build into independent builds can narrow configuration and ownership scopes, while increasing the number of settings files, plugin management setups, repositories, and pipelines to maintain.

Do not split builds based solely on directory count. Measure configuration/execution times, examine dependency relationships, co-change frequency, and release needs before deciding.

## 9. Dependencies Across Build Boundaries

In a multi-project build, internal dependencies are usually declared via project dependencies:

~~~groovy
dependencies {
    implementation project(':shared-library')
}
~~~

In a composite build, consumers usually declare module dependencies by coordinates:

~~~groovy
dependencies {
    implementation 'com.example:shared-library:2.1.0'
}
~~~

Settings then includes the build supplying the local source project:

~~~groovy
includeBuild('../shared-library')
~~~

When module coordinates are recognized and substitution applies, Gradle uses the project from the included build instead of the external module.

### 9.1. Why Do Composite Builds Usually Use Coordinates?

Each included build preserves its own project identity. The main build does not reference another build's project by project path as subprojects within the same build do. Instead, the consumer declares dependencies by module identity, and the composite build decides which included build provides that module.

This lets the consumer keep the same dependency declaration in two scenarios:

- During local development with an included build: Gradle can use the source project.
- During standalone/CI builds without including the source build: Gradle resolves the module from a repository.

As a result, the consumer's build script does not have to change between local development and CI. Workspace settings control whether source builds are included.

### 9.2. Avoid Having Multiple Included Builds Provide the Same Module

If multiple included builds provide the same coordinates, Gradle can encounter substitution conflicts or ambiguous selection. Designate one source provider for each set of module coordinates in a composite.

Do not use a composite build to silently swap a dependency for a different project with an incompatible API or version identity. Substitution should reflect the actual module the consumer expects.

## 10. Convention Plugins and Shared Configuration

When maintaining multiple independent builds, one challenge is avoiding copy-pasted plugin configuration, compiler options, test setup, and static analysis.

You can extract convention plugins into an included build:

~~~text
workspace/
├── settings.gradle
├── orders-service/
├── payments-service/
└── build-logic/
    ├── settings.gradle
    └── src/main/groovy/
        └── com.example.java-library-conventions.gradle
~~~

In the consuming build's settings:

~~~groovy
pluginManagement {
    includeBuild('../build-logic')
}
~~~

Then apply the plugin:

~~~groovy
plugins {
    id 'com.example.java-library-conventions'
}
~~~

The convention plugin can configure Java toolchains, compiler warnings, test frameworks, publication defaults, and shared build rules. Each build retains its own settings and project structure while adhering to the same conventions.

A good convention plugin supplies stable policy while letting projects declare necessary differences. Avoid making a plugin so generic that every project has to work around confusing options.

## 11. Testing and Developing with Composite Builds

Composite builds are especially helpful when a consumer needs to test source changes in a dependency without publishing on every edit.

Example workspace:

~~~text
workspace/
├── checkout-service/
└── pricing-library/
~~~

In the app build:

~~~groovy
// checkout-service/settings.gradle
includeBuild('../pricing-library')
~~~

The consumer declares module coordinates:

~~~groovy
dependencies {
    implementation 'com.example:pricing-library:3.0.0'
}
~~~

Developers can edit code in `pricing-library` and then run tests in `checkout-service`. When dependency substitution is active, Gradle uses the local source project. This helps verify API integration before publishing the library.

### 11.1. Testing Both Modes

Verify both cases:

1. **Composite mode:** consumer includes the library source and resolves via substitution.
2. **Published mode:** consumer does not include the build, resolving the dependency from an actual release/snapshot repository.

Composite mode verifies source project compatibility. Published mode verifies POM/Gradle metadata, artifacts, versions, and repositories. Testing only composite mode can miss publication errors such as missing dependency metadata or artifact classifiers.

### 11.2. Locking and Verification

Dependency locking and dependency verification still play a role in independent or composite builds. However, when a module is substituted with a project dependency from an included build, what gets resolved is no longer identical to a binary module downloaded from a repository. Understand each build's lock state and verification policy, especially when CI switches between composite mode and published mode.

## 12. Common Mistakes When Choosing or Configuring Topology

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `Project with path ... could not be found` | Used a project path not in the same multi-project build or forgot to include subproject | Check settings and project path; if across builds, consider module dependencies/composite |
| Included build does not substitute external dependency | Coordinates of included project do not match module dependency or substitution is not configured | Check group/name/version and substitution rules |
| Consumer still downloads old binary | Included build not included, module identity mismatch, or a different dependency is being resolved | Inspect `dependencyInsight` and composite settings |
| Multiple projects share hard-to-control configuration | Root script has too much broadly applied configuration | Extract convention plugins and limit scope of application |
| CI builds too many projects | Pipeline always runs root lifecycle tasks or lacks affected-project analysis | Use the dependency graph and changed-path analysis |
| Local build passes yet published consumer fails | Only tested source substitution without testing real publication | Run an integration job consuming from the repository |
| Multiple included builds provide the same module | Duplicate coordinates or ambiguous substitution | Designate a single provider or fix identities |
| Library versions are unclear | Shared version or release cadence is undefined | Establish a versioning policy for each component |
| Build logic copied across multiple repos | No shared convention plugin or `build-logic` build | Create and version an appropriate convention plugin |
| Monorepo mistaken for a single application | Equating repository boundaries with architecture boundaries | Separate repo, build, and deployment architecture concepts |

## 13. Decision Workflow for Structuring Builds

You can follow this sequence when designing repositories and Gradle builds.

### Step 1: Identify Repository Boundaries

Ask whether components need to share Git history, reviews, ownership, and release workflows. If multiple teams frequently make cross-component changes, a monorepo can help. If ownership and independent releases are sharply separated, multiple repositories may fit better.

### Step 2: Identify Gradle Build Boundaries

Ask which projects need to share settings, plugin management, and build lifecycles. If modules are frequently compiled/tested together and use direct project dependencies, a multi-project build may fit.

If components can build and release independently with their own settings and build logic, consider multiple Gradle builds.

### Step 3: Identify Source Coordination Needs

If builds are independent yet developers frequently edit a library and a consumer together, a composite build can provide local source substitution. If simultaneous development is unnecessary, consumers can simply use publications from a repository.

### Step 4: Design Dependency Identity

For project dependencies within the same build, use project paths. For dependencies across build boundaries, use module coordinates and ensure included builds provide matching identities when substitution is desired.

### Step 5: Design Conventions and CI

Decide on shared convention plugins, build caching, configuration caching, test scopes, changed-path filtering, integration builds, and release workflows.

### Step 6: Verify Both Consumption Modes

If using composite builds, verify both source substitution and published artifacts. If using multi-project builds, verify the task graph and consuming projects. If using multiple independent builds, verify version/repository contracts between them.

## 14. End-to-End Example: A Monorepo Containing Multiple Builds and a Composite Workspace

Suppose an organization has a monorepo:

~~~text
commerce/
├── services/
│   ├── orders/
│   │   ├── settings.gradle
│   │   └── build.gradle
│   └── payments/
│       ├── settings.gradle
│       └── build.gradle
├── libraries/
│   ├── money-types/
│   │   ├── settings.gradle
│   │   └── build.gradle
│   └── api-contracts/
│       ├── settings.gradle
│       └── build.gradle
└── build-logic/
    ├── settings.gradle
    └── build.gradle
~~~

Each service and library is an independent Gradle build. Each build can run individually in CI and publish its own versions. When developing `orders` alongside `money-types`, `orders`'s settings can include the libraries and build logic:

~~~groovy
// services/orders/settings.gradle
pluginManagement {
    includeBuild('../../build-logic')
}

rootProject.name = 'orders'

includeBuild('../../libraries/money-types')
includeBuild('../../libraries/api-contracts')
~~~

`orders`'s build script still declares dependencies by coordinates:

~~~groovy
dependencies {
    implementation 'com.example:money-types:2.0.0'
    implementation 'com.example:api-contracts:1.5.0'
}
~~~

When the included builds provide the matching module identities, Gradle substitutes external dependencies with local source projects. When running a release CI build for `orders` without including the library builds, dependencies resolve from the internal repository at the declared versions.

This model brings all three concepts together:

- Monorepo: all components are stored in the `commerce` Git repository.
- Multiple Gradle builds: services and libraries retain separate settings/build boundaries.
- Composite build: `orders` coordinates with libraries and build logic when development/integration requires it.

If replaced with a single multi-project build, root settings would include `orders`, `payments`, `money-types`, and `api-contracts` inside one Gradle build, and internal dependencies could use project paths. That is a different topology, even within the same monorepo.

## 15. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| Monorepo means there is only one Gradle build | One repo can contain many Gradle builds |
| Monorepo means monolith | Repository layout does not dictate deployment architecture |
| Many folders mean a multi-project build | Subprojects must belong to one Gradle build and be declared in settings |
| `include()` and `includeBuild()` are the same | One adds a subproject to a build; the other includes an independent Gradle build |
| Composite build turns an included build into a subproject | Included builds retain their own settings and project identities |
| You can use `project(':x')` to reference another build's project | Project dependency paths apply only within their build; across build boundaries use module coordinates/substitution |
| Composite builds always replace every external dependency | Only recognized modules or configured substitutions are replaced |
| Composite builds replace publication | They assist source development; published artifacts/metadata must still be verified |
| Multi-project builds require sharing a single version | Each project's version can be configured independently |
| Every service must be its own repository | Multiple independent services can reside in a monorepo |
| Multiple repositories cannot be developed together | Composite builds can include local builds from multiple checkouts |
| A convention plugin is an ordinary project dependency | Convention plugins are build logic supplied through the plugin mechanism |
| Splitting builds always makes builds faster | Configuration, orchestration, dependency, and CI overhead must be weighed |

## 16. Checklist for Choosing the Right Model

Before deciding on a structure, answer:

- [ ] Do repository boundaries reflect ownership and review workflows?
- [ ] Does a single commit need to modify multiple components together?
- [ ] Which projects are frequently compiled/tested together?
- [ ] Do they need to share settings and plugin management?
- [ ] Should dependencies between modules use project paths or module coordinates?
- [ ] Which components need to build and release independently?
- [ ] Do developers frequently edit library sources alongside consumers?
- [ ] Would composite substitution reduce snapshot publish loops?
- [ ] Are repository publications verified separately?
- [ ] Can convention plugins share build logic without creating overly broad coupling?
- [ ] Can CI run only affected projects/builds?
- [ ] Are versioning policy and release cadence clear?
- [ ] Is an integration build needed to coordinate multiple services/libraries?

## Conclusion

Monorepos, multi-project builds, and composite builds describe three distinct layers. A monorepo determines that multiple components are stored in the same repository. A multi-project build groups multiple Gradle projects under one Gradle build root and typically connects them with project dependencies. A composite build coordinates multiple independent Gradle builds—keeping their settings and project identities separate—while allowing module dependencies to be substituted with local source projects via dependency substitution.

These models can be combined. A monorepo can house one multi-project build, multiple independent builds, or a composite workspace. The choice should rest on ownership boundaries, co-change frequency, dependency contracts, release cadences, and CI needs. When independent builds need simultaneous development, composite builds provide a clean bridge; when modules share a single build lifecycle, a multi-project build is usually simpler.
