# Repository content filtering to restrict coordinates searched at each source in Gradle

In a JVM project using Gradle, declaring multiple repositories is a common scenario: the application fetches public libraries from **Maven Central**, private libraries from a corporate Maven repository, and occasionally uses an additional repository for prerelease builds. If every repository is allowed to receive every dependency download request, Gradle may look up the same coordinates across multiple sources. That causes unnecessary queries, complicates troubleshooting, and increases the risk of accidentally consuming an artifact with the same name from the wrong repository.

**Repository content filtering** lets you declare which coordinate groups a repository is allowed to serve; **exclusive content filtering** further lets you bind a coordinate group so it is searched only at the specified source. This is a useful tool when consuming libraries from Maven Central and integrating private artifact repositories into Gradle or CI/CD to maintain clear dependency provenance.

## 1. Distinguishing dependency coordinates from artifact lookup locations

A Maven dependency has **GAV** coordinates:

~~~text
groupId:artifactId:version

Illustrative example:
com.example.internal:billing-sdk:1.4.0
org.slf4j:slf4j-api:2.0.16
~~~

In Gradle, the corresponding fields are typically called **group**, **name** (module name), and **version**:

~~~kotlin
dependencies {
    implementation("com.example.internal:billing-sdk:1.4.0")
    implementation("org.slf4j:slf4j-api:2.0.16")
}
~~~

\`group\` corresponds to Maven \`groupId\`; module \`name\` corresponds to \`artifactId\`. The versions and \`com.example.*\` namespaces below are examples only; they do not imply that the hypothetical internal libraries have been published.

When Gradle needs to resolve a dependency, it inspects the configured repositories, looks up module metadata, and fetches the required artifacts. Content filtering rules out repositories that are not permitted to serve those coordinates beforehand.

| Hypothetical coordinates | Intended source | Why a rule is needed |
| --- | --- | --- |
| \`com.example.internal:billing-sdk:1.4.0\` | Internal Maven repository | Module is published only by the internal team. |
| \`com.example.internal:auth-api:2.1.0\` | Internal Maven repository | Avoid searching internal module names on public repositories. |
| \`org.slf4j:slf4j-api:2.0.16\` | Maven Central | This is a public dependency used as an example. |
| \`com.example.public:open-utils:1.0.0\` | Public repository if actually published | Do not infer storage location solely from the \`com.example\` prefix. |

**Principle:** Filters rely on module identities that you explicitly configure. Whether an artifact exists on Maven Central must still be verified against actual repositories and metadata.

## 2. Basic configuration with multiple repositories

Kotlin DSL example in \`build.gradle.kts\`:

~~~kotlin
repositories {
    maven {
        name = "companyReleases"
        url = uri("https://repo.example.org/maven/releases")
    }
    mavenCentral()
}

dependencies {
    implementation("com.example.internal:billing-sdk:1.4.0")
    implementation("org.slf4j:slf4j-api:2.0.16")
}
~~~

This configuration is structurally valid, but **does not yet specify dedicated content for each repository**. Gradle may have to consult all permitted repositories during resolution. Repository order affects source selection; once a module's metadata is found in one source, Gradle typically pins artifact downloads for that module to the selected source, so an incomplete repository can cause failures even if another repository holds a complete copy.

In a build with multiple sources, clearly define:

1. Which coordinates are **internal** and must come from internal repositories.
2. Which coordinates are **public** and can come from Maven Central.
3. Which repositories are permitted to hold prerelease builds, snapshots, or modules with different access policies.

To express these decisions, Gradle provides the \`content { ... }\` block at the repository level.

## 3. The \`content\` filter: restricting individual repositories

### 3.1. \`includeGroup\` and \`excludeGroup\`

Example allowing an internal repository to serve only an exact group while preventing Maven Central from being consulted for that group:

~~~kotlin
repositories {
    maven {
        name = "companyReleases"
        url = uri("https://repo.example.org/maven/releases")
        content {
            includeGroup("com.example.internal")
        }
    }

    mavenCentral {
        content {
            excludeGroup("com.example.internal")
        }
    }
}
~~~

Meaning of the two rules:

- \`includeGroup("com.example.internal")\`: the internal repository is consulted only for modules belonging to the **exact group** \`com.example.internal\`.
- \`excludeGroup("com.example.internal")\`: the Maven Central repository is not consulted for modules belonging to that group.

If a module has \`group=com.example.internal.utils\`, the two rules above **do not automatically cover** this subgroup. In the Maven ecosystem, dots are characters in a group name; Gradle does not treat groups as a hierarchical directory tree by default.

A repository **without** \`include...\` is normally still consulted for all non-excluded coordinates; a repository with \`include...\` is only consulted for coordinates matching the inclusion rules. A matching \`exclude...\` can exclude a module even if it also satisfies an \`include...\` rule.

### 3.2. Filtering by specific module

Sometimes an internal repository holds only certain approved modules rather than an entire group:

~~~kotlin
repositories {
    maven {
        name = "teamArtifacts"
        url = uri("https://repo.example.org/maven/team")
        content {
            includeModule("com.example.internal", "billing-sdk")
            includeModule("com.example.internal", "auth-api")
        }
    }

    mavenCentral()
}
~~~

\`includeModule(group, name)\` uses a **group and artifactId pair** to select a module. Here, the \`teamArtifacts\` repository is consulted only for the two listed modules. The example still leaves Maven Central unfiltered, so **Maven Central can still be consulted for those two coordinates** if resolution needs that source. To guarantee only one source is allowed to serve them, add symmetric exclude rules or use \`exclusiveContent\` in section 4.

Related methods:

| Method | Applicable scope | Use case |
| --- | --- | --- |
| \`includeGroup("g")\` | One exact group | Repository only holds libraries under a single namespace. |
| \`excludeGroup("g")\` | Excludes one exact group | Prevent public repository from being queried for an internal namespace. |
| \`includeModule("g", "a")\` | One exact GA module | Only specific libraries need to go through a dedicated repository. |
| \`excludeModule("g", "a")\` | Excludes one exact GA module | A specific module must be fetched from another source. |
| \`includeGroupByRegex("...")\` | Groups matching a regular expression | Applies to multiple groups sharing a prefix. |
| \`excludeGroupByRegex("...")\` | Excludes groups matching a regular expression | Exclude a family of namespaces from a repository. |

### 3.3. Filtering by group family using regex

If the team publishes under \`com.example.internal\`, \`com.example.internal.billing\`, and \`com.example.internal.security\`, you can use a regular expression:

~~~kotlin
repositories {
    maven {
        name = "companyReleases"
        url = uri("https://repo.example.org/maven/releases")
        content {
            includeGroupByRegex("com[.]example[.]internal([.].*)?")
        }
    }
    mavenCentral {
        content {
            excludeGroupByRegex("com[.]example[.]internal([.].*)?")
        }
    }
}
~~~

The expression \`com[.]example[.]internal([.].*)?\` matches the root group and groups with an added dot followed by a suffix, such as \`com.example.internal.billing\`. Writing \`[.]\` avoids confusing a regex dot with the wildcard matching any character, while avoiding multiple layers of Kotlin string escaping.

Do not write overly broad expressions like \`com[.]example.*\` if your organization also has \`com.example.public\` groups that need to be fetched from Maven Central.

### 3.4. Filtering at the version level

In Gradle versions supporting version-filtering APIs, you may see methods such as \`includeVersion\`, \`excludeVersion\`, and \`ByRegex\` variants to restrict a specific GAV. However, locking application versions should prioritize dependency declarations, version catalogs, constraints, or dependency locking. Repository filters only decide **where coordinates are permitted to be searched**, so using them as a version upgrade policy easily causes confusing errors.

For instance, to force an application to use \`billing-sdk:1.4.0\`, declare the exact version or set a constraint per project policy; do not expect a repository filter to upgrade or downgrade a requested dependency version.

## 4. \`exclusiveContent\`: binding a namespace to a chosen source

When a namespace **may only be fetched from one repository**, configuring it with \`exclusiveContent\` is the most direct way to express that intent:

~~~kotlin
repositories {
    mavenCentral()

    exclusiveContent {
        forRepository {
            maven {
                name = "companyReleases"
                url = uri("https://repo.example.org/maven/releases")
            }
        }
        filter {
            includeGroup("com.example.internal")
            includeGroupByRegex("com[.]example[.]internal[.].*")
        }
    }
}
~~~

In this example:

- \`forRepository { ... }\` specifies the repository authorized to serve exclusive content.
- \`filter { ... }\` specifies the exclusive coordinate scope: the exact group and subgroups following the naming convention.
- Gradle automatically applies corresponding exclusion rules to other repositories in the same repository set, so coordinates within the exclusive scope are not sent to Maven Central.
- Public modules like \`org.slf4j:slf4j-api\` can still be looked up on Maven Central.

Note: \`exclusiveContent\` applies to **the repository set where it is declared**. It does not automatically set rules for another repository set, such as \`pluginManagement.repositories\` or \`buildscript.repositories\`.

### Comparing \`content\` and \`exclusiveContent\`

| Aspect | Repository \`content\` | \`exclusiveContent\` |
| --- | --- | --- |
| Goal | Restrict which modules may be searched in that repository. | Assign a set of modules to a dedicated repository or group of repositories. |
| Impact on other repositories | Does not automatically exclude coordinates from other repositories. | Applies corresponding exclusions to the remaining sources in the same repository set. |
| Use case | Dedicated repository with few modules; query optimization. | Internal namespace that must come only from a corporate repository. |
| Configuration risk | Forgetting to exclude on other sources can still query the wrong place. | If the exclusive repository lacks the artifact or fails over the network, Gradle will not fall back to another repository. |

**Key provenance point:** If an internal namespace must be downloaded through a trusted repository, \`exclusiveContent\` helps avoid looking up the same coordinates on a public repository. However, this mechanism does not by itself verify signatures, ensure safe JAR contents, or prove namespace ownership. Those controls must be implemented separately in the software supply chain process.

## 5. Placing filters in \`settings.gradle.kts\` for consistency

With multi-module projects, declaring repositories in each \`build.gradle.kts\` easily leads to inconsistent configurations. Gradle supports centralized repository management in \`settings.gradle.kts\`:

~~~kotlin
import org.gradle.api.initialization.resolve.RepositoriesMode

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)

    repositories {
        mavenCentral()

        exclusiveContent {
            forRepository {
                maven {
                    name = "companyReleases"
                    url = uri("https://repo.example.org/maven/releases")
                }
            }
            filter {
                includeGroupByRegex("com[.]example[.]internal([.].*)?")
            }
        }
    }
}
~~~

Here:

1. \`dependencyResolutionManagement.repositories\` manages repositories for **project dependencies**.
2. \`RepositoriesMode.FAIL_ON_PROJECT_REPOS\` causes the build to fail if a project or project plugin tries to declare project-level repositories in violation of this policy. That keeps every module subject to the same controlled set of sources.
3. \`exclusiveContent\` ensures coordinates matching the internal namespace are looked up only at \`companyReleases\`.

With this structure, a module's \`build.gradle.kts\` file only needs:

~~~kotlin
plugins {
    \`java-library\`
}

dependencies {
    implementation("com.example.internal:billing-sdk:1.4.0")
    implementation("org.slf4j:slf4j-api:2.0.16")
}
~~~

**Do not copy \`repositories { mavenCentral() }\` into individual modules** when \`FAIL_ON_PROJECT_REPOS\` is enabled, because that declaration can fail the build for violating the centralized repository policy.

Besides \`FAIL_ON_PROJECT_REPOS\`, Gradle also has modes allowing project-level repositories or preferring repositories defined in settings. Depending on the project, choose an appropriate mode; the example here uses strict mode to demonstrate verifiable behavior.

## 6. Distinguishing dependency sources from plugin sources

In Gradle, \`repositories\` for regular dependencies and \`pluginManagement.repositories\` are not the same configuration location.

| Configuration location | What is it used to resolve? | Examples |
| --- | --- | --- |
| \`dependencyResolutionManagement.repositories\` in settings | Dependencies of project modules, such as \`implementation\`, \`api\`, \`testImplementation\`. | JAR/POM from Maven Central and internal library repositories. |
| \`repositories\` in \`build.gradle.kts\` | Project dependencies when the project uses the project-level configuration model. | Similar, but restricted if settings enforce a strict policy. |
| \`pluginManagement.repositories\` in settings | Plugins requested via the plugin DSL \`plugins { ... }\`. | Gradle Plugin Portal, private plugin repositories. |
| \`buildscript.repositories\` | Dependencies for the classpath of a \`buildscript\`-style build script. | Cases using legacy or specialized plugins/tools. |

If an internal plugin is published only to a private plugin repository, an example configuration is:

~~~kotlin
// A top-level block in settings.gradle.kts
pluginManagement {
    repositories {
        gradlePluginPortal()
        maven {
            name = "companyPlugins"
            url = uri("https://repo.example.org/gradle-plugins")
            content {
                includeGroup("com.example.gradle")
            }
        }
    }
}
~~~

The example above **only restricts the \`companyPlugins\` repository** to a single group. If plugin source exclusivity is needed or the system has plugin markers in a group different from the implementation artifact's group, appropriate rules must be designed for both the marker and the actual artifact. Simply adding filters for project libraries does not guarantee plugins are downloaded from the right source.

In an actual settings script, place \`pluginManagement\` at the position required by your Gradle version (usually the first block), and keep plugin configuration separate from \`dependencyResolutionManagement\`.

## 7. Content filtering does not replace version or metadata policies

Repository content filtering answers the question **“where is it permitted to look up these coordinates?”**, which differs from the following questions:

- **“Which version is selected?”**: governed by dependency declarations, constraints, platforms/BOMs, version catalogs, resolution strategies, and dependency locking.
- **“Does the module actually exist?”**: depends on metadata and artifacts present in a valid repository.
- **“Are the artifact contents trustworthy?”**: requires combining checksum verification, signatures, dependency verification, provenance inventory, and security policies.
- **“Is Maven Central the final source?”**: a mirror or repository proxy may serve artifacts on behalf of Maven Central, depending on organizational configuration.

Example with a version catalog:

~~~toml
# gradle/libs.versions.toml
[versions]
slf4j = "2.0.16"

[libraries]
slf4j-api = { module = "org.slf4j:slf4j-api", version.ref = "slf4j" }
~~~

~~~kotlin
dependencies {
    implementation(libs.slf4j.api)
}
~~~

A version catalog manages how GAVs and versions are referenced; \`repositories\` rules still determine which sources are permitted to serve that module. Similarly, when importing a Maven BOM with Gradle \`platform("group:artifact:version")\`, the BOM helps manage versions but **does not configure repositories by itself**.

### Why not use filters to “upgrade” versions?

Suppose a dependency requests \`billing-sdk:1.4.0\`, while the internal repository only has \`1.5.0\` left. A filter permitting \`com.example.internal\` at the internal repository **does not transform the request \`1.4.0\` into \`1.5.0\`**. Resolution can fail because the requested version does not exist. To upgrade a version, update the GAV or version management rules, then verify compatibility.

### When a repository has both Gradle and Maven metadata

A repository can serve both POMs and Gradle Module Metadata (\`.module\`). Module metadata can describe variants and contextual dependencies. A content filter allows or excludes querying **the module at a repository**; it does not directly replace how Gradle selects variants, capabilities, or resolves dependency conflicts.

If you need to change metadata sources (\`metadataSources\`), make that an explicit decision and test compatibility rather than using it as a substitute for specifying artifact sources.

## 8. Practical scenario: combining Maven Central with an internal repository and CI/CD

An organization has the following rules:

- The entire \`com.example.internal\` group and its subgroups are published via \`https://repo.example.org/maven/releases\`.
- All other public libraries are downloaded from Maven Central.
- The project has multiple Gradle modules and needs identical resolution behavior between developer machines and CI.

Recommended setup in \`settings.gradle.kts\`:

~~~kotlin
import org.gradle.api.initialization.resolve.RepositoriesMode

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)

    repositories {
        exclusiveContent {
            forRepository {
                maven {
                    name = "companyReleases"
                    url = uri("https://repo.example.org/maven/releases")
                    credentials {
                        username = providers.gradleProperty("repoUser").orNull
                        password = providers.gradleProperty("repoPassword").orNull
                    }
                }
            }
            filter {
                includeGroupByRegex("com[.]example[.]internal([.].*)?")
            }
        }

        mavenCentral()
    }
}
~~~

This example only illustrates the repository mechanism; the URL, namespace, and credentials are illustrative. For repositories **not requiring authentication**, omit the \`credentials\` block. If a repository requires authentication, supply \`repoUser\` and \`repoPassword\` via Gradle properties or CI secret injection channels; do not commit real accounts and passwords to Git.

Point to watch: declaring \`credentials\` with null/missing values can cause errors in environments using only public repositories or when the repository requires authentication. In CI, supply proper values and verify read access to the internal repository before running the build. Depending on the authentication scheme, you can also use \`PasswordCredentials\`, tokens, or an appropriate authentication mechanism instead of a username/password pair.

Implementation workflow:

1. Agree on which groups/modules are **actually managed by the organization**; avoid broadly filtering every group resembling the company domain if some are already published publicly and need to be fetched from Central.
2. Enable \`exclusiveContent\` for internal namespaces so those dependencies are never queried in out-of-policy repositories.
3. Configure public repositories and, if needed, organization-managed proxy/mirror repositories.
4. Supply credentials through CI secrets and restrict repository permissions to read-only as needed.
5. Run a build consuming both an internal dependency and a public dependency, verify the results, and record the actual versions.
6. When the team publishes a new library to Maven Central, clearly separate the public artifact namespace from groups that must remain in the internal repository; update filters in sync with publishing decisions.

When using a **proxy repository capable of mirroring multiple sources**, clearly determine which module types the proxy represents. Filters should reflect organizational policy on trusted sources rather than assuming every internal URL contains only company-authored libraries.

## 9. Verifying where Gradle actually resolved dependencies from

Content filters change which repositories may be queried for modules, but verifying effectiveness requires observing actual resolution on the project.

### 9.1. Inspecting the dependency tree and selected version

In the project directory with the Gradle Wrapper:

~~~bash
# Linux/macOS or compatible shell
./gradlew :app:dependencies --configuration runtimeClasspath

# Explain how a specific module was selected
./gradlew :app:dependencyInsight --dependency billing-sdk --configuration runtimeClasspath
~~~

On Windows, you can use \`gradlew.bat\`. Replace \`:app\` with the real module path; if running on a root project without an \`app\` module, use the corresponding project task. The configuration name must also exist in the project.

\`dependencies\` shows the dependency graph and selected versions. \`dependencyInsight\` helps explain version selection and dependency relationships. **Neither command necessarily displays the repository URL that served each artifact**.

### 9.2. Observing repository queries

When investigating the resolution path, run the build with a higher log level:

~~~bash
./gradlew :app:compileJava --info

# When you need to proactively re-check cached metadata and artifacts:
./gradlew :app:compileJava --refresh-dependencies --info
~~~

\`--info\` can provide traces of dependency queries/downloads, though the amount of detail depends on Gradle version, repository type, cache state, and other configurations. \`--refresh-dependencies\` asks Gradle to re-verify stored metadata and artifacts; it **does not guarantee re-downloading every file** when cached data is verified as still valid.

If no queries hit the internal repository, first verify that the requested module has a group matching the filter. If an internal dependency is queried on Maven Central, verify that \`exclusiveContent\` is declared in the proper repository scope and that Gradle is using the settings of the build you are inspecting.

### 9.3. Using negative tests to confirm rules

A deliberate verification approach in a test environment:

1. Use an internal dependency **present only in the internal repository** and confirm the build resolves successfully.
2. Try deliberately non-existent internal coordinates. Gradle must report not found within the permitted repository set; it should not fall back to a same-named package on a public repository.
3. Try a normal public dependency and confirm Gradle can still fetch it from Maven Central.
4. Re-check transitive dependencies as well to ensure groups used by intermediate modules are routed properly.

If the organization has download source compliance requirements, you can also inspect access logs on the internal repository/proxy. Do not use personal credentials or disable security verification mechanisms just for testing.

## 10. Common errors and troubleshooting

| Symptom | Possible cause | How to check and fix |
| --- | --- | --- |
| Dependency \`com.example.internal.billing:billing-sdk\` is not found. | Only \`includeGroup("com.example.internal")\` was used, while the module is in a subgroup. | Use a properly scoped regex or add the needed groups explicitly. |
| Gradle still searches for internal modules on Maven Central. | Only \`include...\` was added on the internal repository without excluding on Central. | Use \`exclusiveContent\` or symmetric excludes in the relevant repositories. |
| A public module is not found after adding filters. | Regex is too broad, accidentally excluding the module from Central or forcing it to the internal repository. | Narrow the regex; cross-check GA against publishing policy. |
| Artifact exists on Maven Central, yet Gradle reports missing files. | Module metadata was picked from an earlier repository that lacks the corresponding artifact. | Check repository order, metadata, and filters; avoid incomplete repositories serving the same module. |
| Build fails when adding \`repositories\` inside a module. | Settings enforce \`FAIL_ON_PROJECT_REPOS\`. | Move source configuration up to \`dependencyResolutionManagement.repositories\`. |
| Plugin cannot be found even though normal dependencies download. | Plugins use a different repository set; marker or implementation is misrouted. | Check \`pluginManagement.repositories\`, plugin markers, and repositories holding plugin artifacts. |
| Developer machine builds, CI fails to build. | Credentials, mirror, environment variables, network, or repository policy differ. | Standardize settings, inject secrets safely, and inspect CI logs. |
| Added filter, yet version still differs from expected. | Resolution is still affected by BOMs/platforms, constraints, lockfile, or transitive dependencies. | Use \`dependencyInsight\`, inspect the dependency graph, and update version policies. |
| Build still succeeds after switching a repository to exclusive mode. | Artifact may already be in cache or provided from another source; path has not been verified. | Inspect resolution logs, check cache, and test in a controlled environment with the intended sources. |
| Filter causes an error when publishing a JVM library to Maven Central. | Group moved to public release but is still forced to the internal repository. | Review the namespace list and update filters in sync with publishing policy. |

When errors occur, check in sequence: **GAV to resolve → group/module filters → repository scope → repository containing actual POM/artifact → credentials/mirror → dependency graph and versions**. This distinguishes source routing errors from version errors or artifact download failures.

## 11. Practice exercises

### Exercise 1: Does \`includeGroup\` automatically block other repositories?

Given the configuration:

~~~kotlin
repositories {
    maven {
        url = uri("https://repo.example.org/maven/releases")
        content {
            includeGroup("com.example.internal")
        }
    }
    mavenCentral()
}
~~~

**Question:** Is dependency \`com.example.internal:billing-sdk:1.4.0\` guaranteed to be searched only in the internal repository?

**Answer:** No. \`includeGroup\` restricts the content of the internal repository, but does not automatically exclude the module from Maven Central. If exclusivity is required, use \`exclusiveContent\` or add \`excludeGroup("com.example.internal")\` to Maven Central and all other disallowed repositories.

### Exercise 2: Do subgroups match?

The internal repository has \`includeGroup("com.example.internal")\` and the application requests \`com.example.internal.billing:billing-sdk:1.4.0\`.

**Question:** Why does the filter not match this request, and how do you fix it?

**Answer:** \`includeGroup\` matches the exact group; \`com.example.internal.billing\` is a different group. You can add \`includeGroup("com.example.internal.billing")\` or use \`includeGroupByRegex("com[.]example[.]internal([.].*)?")\` to cover the root group and subgroups.

### Exercise 3: Write an exclusive configuration

Suppose a team has a module group \`com.example.internal\` that may only be accessed through \`https://repo.example.org/maven/releases\`, while other modules use Maven Central.

**Requirement:** Write a \`repositories\` configuration in \`settings.gradle.kts\` preventing internal modules from being looked up on Central.

**Reference answer:**

~~~kotlin
dependencyResolutionManagement {
    repositories {
        mavenCentral()
        exclusiveContent {
            forRepository {
                maven {
                    url = uri("https://repo.example.org/maven/releases")
                }
            }
            filter {
                includeGroupByRegex("com[.]example[.]internal([.].*)?")
            }
        }
    }
}
~~~

This configuration requires adding credentials if the repository requires authentication. In real-world usage, you can add \`repositoriesMode\` to prevent modules from declaring sources outside policy.

### Exercise 4: Source routing and version selection

An application declares \`com.example.internal:billing-sdk:1.4.0\` and uses \`exclusiveContent\` to force this namespace to the internal repository. The internal repository currently has only version \`1.5.0\`.

**Question:** Will Gradle automatically download \`1.5.0\`? Should Maven Central be allowed as a fallback to “fix” the error?

**Answer:** It will not automatically change the version. The request for \`1.4.0\` remains a request for \`1.4.0\`; if that version does not exist, dependency resolution can fail. Determine which version the project intends to use, publish the missing version, or update the dependency after evaluating compatibility. Opening Maven Central as a fallback for an internal namespace can break artifact provenance policy.

### Exercise 5: Why does a plugin still fail?

The team set up \`dependencyResolutionManagement.repositories\` with the internal repository, yet the plugin \`com.example.gradle.quality\` still fails to download in \`plugins { ... }\`.

**Question:** Where should you check first?

**Answer:** Check \`pluginManagement.repositories\` in settings, the repository containing the plugin marker and plugin implementation artifact, and the corresponding content rules. Filters for application dependencies do not automatically apply to plugin resolution.

Repository filtering achieves its goal when every **group/module is clearly routed to its permitted source**, Gradle resolves the right dependency version, and results are reproducible on both developer machines and CI/CD. For libraries published to Maven Central, maintaining clear boundaries between internal and public modules keeps consumption, upgrades, and artifact provenance verification consistent.
