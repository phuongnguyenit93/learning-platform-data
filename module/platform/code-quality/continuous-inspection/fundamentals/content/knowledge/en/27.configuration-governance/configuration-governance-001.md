# Storing Inspection Configuration in Git When Supported by the Tool

Code quality inspection configuration determines which tools run, which rules are applied, how source code is analyzed, how reports are generated, and which conditions cause a quality gate to pass or fail. If configuration exists only on a personal machine or is edited directly through a server UI without leaving an audit trail, results can differ across local environments, CI, and teams. Storing configuration in Git when supported by the tool helps the team review changes, trace history, reproduce results, and roll back to a known-good version.

Not every configuration can or should be stored verbatim in a repository. Some tools read configuration files directly from source control; others manage quality profiles, quality gates, or policies centrally on a server. Some products support exporting/importing or synchronizing configuration via API; others only allow storing part of it. You need to clearly identify which configurations are source-controlled, which are server-managed, and how to synchronize between them.

This lesson focuses on governing inspection configuration with Git in a continuous code quality inspection workflow: classifying configurations, organizing files, controlling tool and rule versions, reviewing changes, handling secrets, verifying configuration in CI, and detecting drift between the repository and the analysis service.

## 1. Why Store Inspection Configuration in Git?

When configuration is managed alongside source code, every change to quality criteria can be reviewed as an intentional engineering change. Reviewers know which rules were added or removed, which thresholds changed, and the expected impact on findings or the quality gate.

Key benefits:

- **Traceability:** know who changed the configuration, when, and why.
- **Review:** verify rules, thresholds, and scope before applying them.
- **Reproducibility:** run the same configuration on developer machines and CI when supported by the tool.
- **Recovery:** revert the configuration if a change generates excessive alerts or destabilizes the pipeline.
- **Consistency:** share standards across multiple team members and modules.
- **Auditability:** maintain a change history to explain analysis results at each commit.
- **Automation:** the pipeline can pull configuration from the exact commit instead of relying on manual actions.

For example, a PR modifies order processing logic while also changing a null handling inspection rule. When both the code and the rule set file are in the same commit, reviewers can inspect both changes together, understand why the new rule is needed, and evaluate whether the increase in warnings is justified.

If configuration is only modified directly on the server, code review may miss that change. Two analyses of the same commit can yield different results because the quality profile changed in between. This makes it harder to investigate findings, compare metrics, and explain quality gate outcomes.

## 2. Distinguishing Configurations That Can Be Stored in Git from Those Managed Separately

Before creating files, classify configurations by how the tool uses them.

| Configuration group | Examples | Appropriate management approach |
|---|---|---|
| Formatting conventions | .editorconfig, formatter settings | Store directly in the repository |
| File-based rule sets | Checkstyle XML, PMD ruleset, ESLint config | Store in the repository and review alongside code |
| Build plugins and analyzer versions | Gradle plugin, Maven plugin, scanner version | Store in build files or a version catalog |
| Analysis scope | Source/test paths, exclusions, report paths | Store in project files or build scripts if supported by the tool |
| Non-sensitive scanner configuration | Project key, encoding, report paths | Store in project configuration files when appropriate |
| Server-side quality profile | Rule set enabled for a language | Manage centrally or export/sync into Git if supported by the product |
| Server-side quality gate | Conditions for coverage, duplication, new findings | Manage via product-supported features/API/export |
| Credentials | Token, password, private key | Do not store in Git; use a secret store |
| Environment configuration | Internal URL, proxy, workspace path | Store templates or non-sensitive variables; inject values per environment |
| Caches and generated reports | Scanner cache, build output, run reports | Usually do not commit; store via CI cache/artifacts |

Do not assume that every product can represent a quality profile or quality gate in a single portable file. If the platform manages them on the server, check for official export/import, API, backup, or configuration-as-code mechanisms. If no synchronization mechanism is supported, document the version and server-side change procedure clearly; do not create a fake file pretending to be the source of truth.

### Three Questions Before Committing Configuration

1. Does the tool read this file directly from the repository?
2. If the configuration resides on the server, is there an official mechanism to export/import or synchronize it?
3. Does the file contain secrets, environment-specific data, or personal paths?

Only place a file into Git once you understand how it is used and who is responsible for updating it.

## 3. Organizing Configuration in the Repository

Place configuration files in a stable, easy-to-find location that fits the project structure. Avoid scattering the same rule set across multiple directories without a clear convention.

Example of a Java project using Gradle:

~~~
order-service/
├── build.gradle.kts
├── settings.gradle.kts
├── gradle/
│   └── libs.versions.toml
├── config/
│   ├── checkstyle/
│   │   └── checkstyle.xml
│   ├── pmd/
│   │   └── ruleset.xml
│   └── spotbugs/
│       └── exclude-filter.xml
├── quality/
│   ├── analysis.properties
│   └── README.md
├── .editorconfig
└── src/
    ├── main/
    └── test/
~~~

This structure is only a suggestion. A project may use different directory names, or place configuration alongside modules if a monorepo contains multiple independent applications.

Organizational principles:

- Group files by tool or configuration type.
- Use names that describe purpose and applicability scope.
- Keep a single primary source for each rule set.
- Reuse shared configuration via convention plugins or include files if supported by the build tool.
- Document which modules use custom configuration and why.
- Avoid creating near-duplicate copies that cause teams to update them out of sync.
- Do not commit output generated by scanners or cache directories.

If a monorepo uses multiple languages, you can organize by module or by analyzer. Ensure each module's pipeline points to the correct configuration file and does not accidentally apply another module's rule set.

## 4. Storing Formatter Configuration and Code Conventions

Some simple configurations can be shared between IDEs and CI and are suitable to place at the repository root.

Example `.editorconfig`:

~~~ini
root = true

[*]
charset = utf-8
end_of_line = lf
insert_final_newline = true
indent_style = space
indent_size = 4
trim_trailing_whitespace = true

[*.md]
trim_trailing_whitespace = false

[*.yml]
indent_size = 2
~~~

This file describes editor-level formatting conventions. Specific formatters may have their own configuration files and interpret rules differently. Verify that IDEs, formatter plugins, and CI read the same file.

If the project uses a formatter with its own configuration file, commit that file and pin the plugin version. For example, if a formatter changes line-wrapping behavior between two versions, upgrading the version is also a change that affects diffs and requires review.

Do not rely solely on `.editorconfig` to conclude that code is formatted properly. CI needs to run a check mode or verify the diff after formatting according to project conventions.

## 5. Storing Rule Sets for Analysis Tools

Many analyzers allow declaring rules in XML, YAML, JSON, or custom formats. When the tool supports reading files from the repository, store them alongside source code and reference them using relative paths.

### Checkstyle Example

A minimal Checkstyle configuration can be placed at `config/checkstyle/checkstyle.xml`:

~~~xml
<?xml version="1.0"?>
<!DOCTYPE module PUBLIC
    "-//Checkstyle//DTD Checkstyle Configuration 1.3//EN"
    "https://checkstyle.org/dtds/configuration_1_3.dtd">

<module name="Checker">
    <module name="TreeWalker">
        <module name="AvoidInlineConditionals"/>
        <module name="NeedBraces"/>
        <module name="UnusedImports"/>
    </module>
</module>
~~~

This example only illustrates file organization and a few rules. Rule IDs, XML structure, and support capabilities must match the Checkstyle version in use. Do not copy configurations without verifying the schema or documentation for that version.

In Gradle, the plugin can point to the configuration file:

~~~kotlin
checkstyle {
    toolVersion = "<pinned-checkstyle-version>"
    configFile = rootProject.file("config/checkstyle/checkstyle.xml")
}
~~~

### PMD Example

PMD can use a ruleset XML in the repository:

~~~xml
<?xml version="1.0"?>
<ruleset name="Project Quality Rules"
         xmlns="http://pmd.sourceforge.net/ruleset/2.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://pmd.sourceforge.net/ruleset/2.0.0
         https://pmd.sourceforge.io/ruleset_2_0_0.xsd">
    <description>Rules selected for this project.</description>
    <rule ref="category/java/errorprone.xml"/>
    <rule ref="category/java/bestpractices.xml">
        <exclude name="GuardLogStatement"/>
    </rule>
</ruleset>
~~~

Category names, rules, and schemas can change across PMD versions. Run the tool on the exact pinned version to verify the configuration is valid. When excluding rules, document the reason in the review or accompanying documentation; do not add exclusions just to make the pipeline green.

### SpotBugs Example

SpotBugs can use an exclude filter to exclude findings confirmed not to apply within a specific scope. The filter file should be stored in Git if the plugin supports that path. Each exclusion needs a reason, a narrow scope, and a reviewer; do not use filters to hide uninvestigated bugs.

## 6. Managing Plugin and Analyzer Versions Alongside Configuration

Rule sets can be interpreted differently across tool versions. Therefore, committing rule files alone without pinning analyzer versions may not be enough to reproduce results.

Manage:

- Build tool or wrapper version.
- Analyzer integration plugin version.
- Analysis engine version.
- Extension or custom rule version.
- Runtime/JDK and compiler versions when they affect analysis.
- Configuration file schema or format version, if applicable.
- Quality profile or quality gate revision if managed by a server.

Gradle Plugin DSL example:

~~~kotlin
plugins {
    java
    checkstyle
    id("com.github.spotbugs") version "<pinned-spotbugs-plugin-version>"
}
~~~

Maven plugin example:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-checkstyle-plugin</artifactId>
    <version>@checkstyle-plugin-version@</version>
</plugin>
~~~

The version property should be defined in the POM or parent POM. Do not use dynamic versions for tools that affect CI results if the goal is reproducible analysis. When upgrading, create a separate change or describe it clearly in the PR, run a test on the same commit, and compare findings before and after.

## 7. Scanner Configuration and Analysis Scope

Scanner configuration files usually contain non-sensitive information such as project key, source directory, test directory, encoding, or coverage report paths. These values can be stored in Git if appropriate for the environment and product.

Conceptual properties file example:

~~~properties
sonar.projectKey=order-service
sonar.sources=src/main/java
sonar.tests=src/test/java
sonar.sourceEncoding=UTF-8
sonar.java.binaries=build/classes
sonar.coverage.jacoco.xmlReportPaths=build/reports/jacoco/test/jacocoTestReport.xml
~~~

These properties illustrate common configurations in some SonarScanner/SonarQube versions; verify exact property names and support for your deployed version. Do not put authentication tokens in this file. Tokens should be passed via the CI secret store or an authentication mechanism supported by the scanner.

### Relative vs. Absolute Paths

Prefer relative paths from the project root or variables provided by the build tool. Absolute paths such as a user's home directory on a developer machine will not exist on other runners. If environment-specific paths are needed, use configuration variables or separate profiles containing no sensitive data.

### Includes and Excludes

Include/exclude scope directly affects findings and metrics. When changing it, review:

- Is any critical source code accidentally excluded?
- Is test source accidentally counted as production code?
- Is generated code excluded consistently?
- Are new files in modules included in the analysis scope?
- Does the coverage report measure the same file set as the scanner?

An exclusion change can cause findings or complexity to drop without any code actually improving. Inspect the list of analyzed files before and after to avoid misinterpretation.

## 8. Quality Profiles and Quality Gates: Server-Side Management or Configuration-as-Code?

A quality profile determines which rules are enabled for a language or project type. A quality gate defines the conditions for evaluating analysis results. These two configurations heavily influence CI/PR status, yet storage and synchronization approaches vary across products.

Some platforms support:

- Exporting a profile or gate to a file.
- Importing configuration from a versioned file.
- Managing via API or CLI.
- Applying configuration via a dedicated governance pipeline.
- Backing up server configuration and storing snapshots in a repository.

Some platforms only allow editing through the UI or an API with administrative privileges. In that case, do not assume that a hand-written YAML file in Git will automatically control the server.

### Appropriate Management Approach

If the tool supports configuration-as-code:

1. Export or define the profile/gate in the official format.
2. Commit the configuration file and record the required schema/tool version.
3. Review changes like code.
4. Run validation or test import in a staging environment.
5. Apply to the server via a pipeline with restricted administrative privileges.
6. Record the revision or checksum of the applied configuration.

If the tool does not support it:

1. Document where the profile/gate is managed.
2. Define who has permission to change it and the approval workflow.
3. Save an export/backup copy if the product allows it.
4. Record the revision, application date, and person who applied it.
5. Periodically audit server configuration against the agreed standard.

Do not modify the product's internal database directly or invoke unsupported vendor APIs just to force configuration into Git.

## 9. Separating Shared, Module-Specific, and Environment-Specific Configuration

A large repository may contain multiple modules with different needs. Identify which parts need standardization and which need customization.

### Shared Configuration

May include formatters, encoding conventions, analyzer versions, baseline rules, and quality gate principles for new code. Shared configuration should be managed at the root or via convention plugins so modules do not duplicate it themselves.

### Module-Specific Configuration

Modules may require specific rules due to different languages, frameworks, or risk levels. For example, a module processing financial data may need stricter checks than an internal report generator module. Differences require justification and review, avoiding exceptions created simply because a module does not want to fix findings.

### Environment-Specific Configuration

Server URLs, proxies, credentials, workspace paths, and certain connection parameters can differ between local, staging, and CI. Do not put secrets or single-machine values into shared configuration files. You can commit secret-free templates and inject actual values via environment variables or a secret store.

| Scope | Examples | Suggested management location |
|---|---|---|
| Repository-wide | Formatter, baseline rules, version catalog | Repository root |
| Module | Justified exclusions, source/test paths | Module directory or build convention |
| Environment | Server URL, proxy, workspace path | CI variables or environment-specific config |
| Secret | Token, password, private key | Secret manager / CI secret store |
| Server-managed | Profile, gate, project permissions | Server or official API, with snapshot/audit if supported |

## 10. Reviewing Configuration Changes Like Source Code Changes

A configuration change can affect the entire repository even if only a few lines are modified. A PR changing a rule set or quality gate must clearly explain its impact.

The PR description should answer:

- Why is the configuration change needed?
- Which rules or conditions are added, modified, or removed?
- Which module/language scope is affected?
- Will existing findings increase or decrease?
- Are include/exclude patterns or baselines changed?
- Do plugin/analyzer versions change?
- Has testing been run on a representative commit?
- Who approves exceptions or threshold changes?

### Example: Reviewing a New Rule

Suppose the team enables a rule detecting swallowed exceptions. The PR should state affected modules, expected count of existing findings, why the rule is important, and the plan for addressing legacy code. If enabling the rule repository-wide creates too many findings, it can be rolled out in phases or gated only on new code, while keeping a backlog and owner for legacy debt remediation.

### Review Permissions

Require someone familiar with the tool or responsible for quality to review high-impact changes such as:

- Adding/removing rules.
- Changing severity.
- Increasing/decreasing coverage, duplication, or complexity thresholds.
- Changing source/test/exclusion scope.
- Changing scanner version or profile.
- Changing the quality gate or suppression mechanisms.

You can use CODEOWNERS or the Git platform's approval mechanisms to require reviews from the configuration-owning group. Configuration affects merge standards, so it should not be changed solely by feature code authors without proper review.

## 11. Verifying Configuration in CI

CI must use the configuration committed in the exact commit being checked. Do not pull a configuration file from the default branch or an unpinned URL if doing so makes results diverge from the PR.

A pipeline can perform:

1. Check out the exact source commit and base commit when needed.
2. Restore dependencies according to the lockfile.
3. Use pinned build tool and analyzer versions.
4. Check that configuration files exist and match the schema.
5. Run formatter/linter/analyzer with the configuration file from the repository.
6. Run tests and generate a fresh coverage report.
7. Upload reports or submit scanner results to the server.
8. Evaluate the quality gate and store configuration metadata.
9. Publish status tied to the exact commit.

### Validating Configuration Files Before Analysis

Some tools provide a validate command or can run the analyzer directly to detect schema errors. If there is no dedicated validate command, create a smoke test step on a small source subset or run a configuration check task in CI.

When configuration is invalid, the pipeline should fail explicitly and point out the offending file/rule. Do not silently fall back to a default configuration because results may differ from the team's expected standard.

### Do Not Use Cache as a Configuration Source

Caches can hold analyzer data or dependencies, but configuration must be taken from the current commit or a server source with an identified revision. Do not pull a rule file from an old cache simply because the file exists. If the scanner cache depends on profile revisions, verify the tool's invalidation mechanism.

## 12. Detecting Configuration Drift

Configuration drift occurs when the active configuration differs from what the team believes is in effect. Drift can appear when:

- An administrator edits a profile/gate directly on the server.
- A project is created manually with different default settings.
- CI uses a different scanner version than local environments.
- A module ignores the shared configuration file.
- A long-lived branch has not received new rule updates.
- A pipeline downloads configuration from an unpinned URL or branch.
- An exported snapshot in Git is stale compared to the server.

### Comparing Desired State and Actual State

If the product supports export/API, you can fetch the actual configuration, normalize its format, and compare it against the committed snapshot. If the product does not support this, use a manual verification process with a checklist and audit log.

You can store metadata of the applied configuration:

~~~yaml
project: order-service
analysis_tool: spotbugs
tool_version: 4.x
config_path: config/spotbugs/exclude-filter.xml
config_revision: 8f31c2a
quality_profile_revision: profile-v12
quality_gate_revision: gate-v5
applied_at: 2026-12-01
~~~

This is an illustrative manifest, not a universal schema for all tools. Revision values must reflect actual state. Do not fabricate a static revision if the server does not provide one or it has not been verified.

### When Drift Is Detected

1. Identify the actual configuration currently running.
2. Compare against the approved file/revision.
3. Find the timestamp and person who made the change if audit logs are available.
4. Evaluate whether findings and quality gates were affected.
5. Restore the standard configuration or create a PR to update it if the change was intentional.
6. Re-run analysis on the same commit to confirm results.

Do not automatically overwrite server configuration before understanding the existing change and who owns it. There may be an approved emergency change not yet synced to Git; treat it as a change that needs to be reconciled.

## 13. Protecting Secrets and Sensitive Data in Configuration Files

Storing configuration in Git does not mean putting every value into the repository. The following data must not be committed:

- Analysis tokens or API tokens.
- Proxy usernames/passwords.
- Private keys, keystore passwords, or client certificate bundles containing private keys.
- Registry or database credentials.
- Webhook secrets and signing keys.
- Personal data or sensitive environment information.

You can commit variable names or placeholders:

~~~properties
analysis.serverUrl=https://quality.example.internal
analysis.projectKey=order-service
~~~

Tokens are passed through the CI secret store:

~~~yaml
- name: Run quality analysis
  env:
    ANALYSIS_TOKEN: <injected-by-ci-secret-store>
  run: ./gradlew qualityScan
~~~

Secret syntax examples depend on the CI provider. The scanner must be configured to read the token from the environment or a supported credential provider. Do not write tokens in properties files, logged command-line arguments, or artifacts.

If a secret has already been committed, revoke/rotate it first; merely deleting it from a new commit does not remove the value from Git history or clones.

## 14. Managing Rule and Quality Gate Changes in Phases

Profile/gate changes can cause finding counts to spike or fail pipelines across many PRs. Roll them out in a controlled manner.

One approach:

1. Select a pilot project or module.
2. Export or duplicate the current configuration if supported by the tool.
3. Add new rules/conditions in a test environment.
4. Run analysis on a fixed commit and compare results.
5. Classify new findings, false positives, and legacy debt.
6. Decide whether to apply immediately, apply to new code, or roll out by module.
7. Review and store configuration using the supported source control mechanism.
8. Apply to production and monitor the first CI runs.
9. Have a rollback plan to the previous revision if the configuration causes unexpected impact.

### Quality Gate on New Code

For legacy codebases with heavy technical debt, teams can start with a gate on new code to prevent issues from growing. Specific conditions must be based on metrics and product capabilities. When changing a gate, explicitly document the baseline, applicability scope, and effective timestamp to avoid comparing results between two different configurations as if they were equivalent.

Do not lower thresholds or disable rules just to make a PR pass. If an exception is needed, record the reason, approver, scope, and review deadline.

## 15. Configuration Rollback and Recovery

Git helps revert committed configuration files, but rolling back server configuration requires its own mechanism. Before applying major changes, retain a snapshot or export as supported by the product.

When rollback is needed:

- Identify the last known-good configuration revision.
- Revert the configuration commit or re-apply the snapshot through the official mechanism.
- Verify the server has received the correct revision.
- Re-run analysis on a fixed commit.
- Compare findings, metrics, and gates against pre-change results.
- Record the rollback reason and required actions before the next attempt.

If configuration is managed concurrently in Git and on the server, define the synchronization order to avoid having the pipeline re-apply the new revision right after rollback. Do not edit internal databases or delete analysis history to hide a bad configuration change.

## 16. Example: Managing Inspection Configuration in a PR

A PR updates a PMD ruleset file and a Gradle plugin version. The PR author describes the new rule, rationale, and applicable modules. CI checks out the exact commit, runs PMD using the repository file, saves the report, and compares findings against the baseline.

A review process may include:

- Confirming the plugin version is pinned and compatible with the JDK.
- Validating the ruleset using the exact engine version.
- Running the analyzer on a representative module.
- Comparing finding counts by rule and severity.
- Checking that new exclusions have narrow scope and justification.
- Confirming whether the quality profile/gate on the server is synchronized.
- If server-managed, storing the revision or audit evidence of the applied configuration.
- Merging only after required checks pass.

If a PR changes only configuration files and CI does not run the analyzer, that change is unverified. Have a pipeline or configuration validation job to catch invalid schemas and ensure the new configuration is actually used.

## 17. Checklist for Storing Inspection Configuration in Git

- [ ] Verified whether the tool supports reading configuration directly from the repository.
- [ ] Distinguished source-controlled files from server-managed configurations.
- [ ] Established an official export/import or API mechanism if profile/gate synchronization is needed.
- [ ] Placed configuration files in a stable location with clear ownership.
- [ ] Versioned rule sets, formatters, and analysis scope.
- [ ] Explicitly managed plugin, engine, scanner, and schema versions.
- [ ] Preferred relative paths; committed no personal paths.
- [ ] Reviewed includes/excludes to avoid missing source or test code.
- [ ] Kept tokens, passwords, private keys, and credentials out of Git.
- [ ] Configured CI to use configuration from the exact commit without silent fallback.
- [ ] Added a configuration validation or smoke test step.
- [ ] Required PRs changing rules/profiles/gates to state rationale and expected impact.
- [ ] Required quality owners to review wide-impact changes.
- [ ] Maintained revisions or metadata to cross-check applied configurations.
- [ ] Established a process to detect drift between Git and the server.
- [ ] Prepared a rollout, monitoring, and rollback plan.
- [ ] Linked finding, coverage, duplication, complexity, and quality gate reports to the commit and configuration revision.

Storing inspection configuration in Git when supported by the tool turns quality standards into a reviewable, traceable, and reproducible part of the development workflow. Clearly separate configuration files read directly by the tool from profiles/gates managed on the server, keep secrets out of the repository, and pin analyzer versions. When CI verifies the exact configuration per commit, teams can explain changes in findings and metrics, detect drift, and recover known-good configurations through a controlled process.
