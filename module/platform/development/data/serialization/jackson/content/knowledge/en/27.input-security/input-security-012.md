# Tracking Security Updates Across the Entire Jackson Dependency Ecosystem

Jackson is often added to a project as "a JSON library," yet in real applications it spans an entire family of dependencies: core parsers/generators, databind, annotations, date/time modules, dataformats, language modules, and framework integration adapters. A vulnerability can affect a specific artifact, a range of versions, or a particular configuration. Therefore, checking only the jackson-databind version in a build file is insufficient to know whether an application is safely patched.

Security tracking must cover every Jackson dependency actually resolved and packaged—including transitive dependencies pulled in by frameworks or other libraries. A sound process connects these steps: building an inventory, receiving advisories, identifying affected versions, evaluating exposure, upgrading in sync, running tests, and verifying deployed artifacts no longer contain vulnerable versions.

The goal is not to upgrade every library to the newest release the moment it ships. The goal is knowing exactly what the application uses, detecting security updates promptly, picking the patched version appropriate for your supported major line, and proving the final build received the fix.

## 1. Why Track the Entire Jackson Dependency Ecosystem?

Jackson is a multi-module project. An application may call ObjectMapper from databind directly, yet data still flows through parsers in core, annotations read from annotations, or modules handling Java time, YAML, XML, CSV, Kotlin, or framework integrations.

Common components:

| Category | Common Artifacts or Module Types | Role |
|---|---|---|
| Core | jackson-core | Streaming API, JsonParser, JsonGenerator, and read/write foundation |
| Annotation | jackson-annotations | Annotations such as JsonProperty, JsonTypeInfo, JsonCreator |
| Databind | jackson-databind | ObjectMapper, serializers, deserializers, and Tree Model |
| Datatype | jackson-datatype-jsr310, jackson-datatype-jdk8 | Java Time, Optional, and extra Java types |
| Dataformat | jackson-dataformat-yaml, xml, csv, cbor, smile | Reading/writing formats beyond text JSON |
| Module | jackson-module-parameter-names, kotlin, blackbird, afterburner | Language integration or binding optimizations |
| Framework adapter | JAX-RS/Jakarta REST, JAXB, and other integration modules | Connects Jackson to frameworks or APIs |
| Extension | Community or internal modules | Support for specialized types and protocols |

The list above is illustrative. Actual components depend on your project's stack and dependency graph. Artifact names and groupIds can change across major lines; verify resolved dependency coordinates in your build rather than inferring from Java package names.

Reasons checking a single artifact is insufficient:

- Frameworks can pull a jackson-core version different from the directly declared databind version.
- Dataformat modules can bring their own transitive dependencies.
- Starters or adapters can introduce Jackson onto the runtime classpath without direct declaration.
- Fat JARs, containers, or plugins can ship a different Jackson copy than the test classpath.
- Applications may invoke YAML/XML/CSV parsers outside the main JSON flow.
- Libraries can shade or relocate Jackson classes, hiding actual artifact contents from ordinary dependency trees.

Therefore, an inventory must answer both questions: which dependencies does the build resolve, and what does the deployed artifact actually contain?

## 2. Distinguish Direct Dependencies from Transitive Dependencies

Direct dependencies are declared explicitly in the project's build file. Transitive dependencies are brought in by another library.

Maven example:

~~~xml
<dependencies>
    <dependency>
        <groupId>com.fasterxml.jackson.core</groupId>
        <artifactId>jackson-databind</artifactId>
        <version>...</version>
    </dependency>

    <dependency>
        <groupId>com.fasterxml.jackson.dataformat</groupId>
        <artifactId>jackson-dataformat-yaml</artifactId>
        <version>...</version>
    </dependency>
</dependencies>
~~~

A project might not declare jackson-core directly yet still receive it through jackson-databind. Another framework can also introduce a different version or constraint.

Gradle example:

~~~kotlin
dependencies {
    implementation("com.fasterxml.jackson.core:jackson-databind:<version>")
    implementation("com.fasterxml.jackson.dataformat:jackson-dataformat-yaml:<version>")
}
~~~

These snippets illustrate declaration syntax only. Never copy placeholder markers as real versions; use a BOM or approved versions for your project's major line.

### 2.1. The Dependency Tree Is the First Inventory Source

Maven:

~~~bash
mvn dependency:tree
~~~

Filter a specific artifact to see its dependency path:

~~~bash
mvn dependency:tree -Dincludes=com.fasterxml.jackson.core:jackson-databind
~~~

Repeat for key Jackson artifacts or apply filters suited to your Maven/plugin version. To inspect merged dependency configuration from parent POMs and profiles, view the effective POM:

~~~bash
mvn help:effective-pom
~~~

Gradle:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
~~~

Inspect why a dependency version was selected:

~~~bash
./gradlew dependencyInsight \
    --dependency jackson-databind \
    --configuration runtimeClasspath
~~~

Run dependencyInsight for each Jackson artifact under investigation, such as jackson-core, jackson-annotations, and dataformat modules.

Dependency trees reveal:

- Which Jackson artifacts appear.
- Which versions are selected.
- Which dependencies pull each artifact in.
- Whether version conflicts or constraints exist.
- Whether a module was upgraded/downgraded during resolution.

Do not inspect only compileClasspath. Libraries can appear solely on runtimeClasspath, testRuntimeClasspath, plugin classpaths, or inside deployment images.

### 2.2. Inspect Multiple Configurations and Profiles

Projects can have:

- Environment-specific Maven profiles.
- Gradle configurations like runtimeClasspath, testRuntimeClasspath, and integrationTestRuntimeClasspath.
- Application plugins or custom distributions.
- Build plugins executing in separate classloaders.
- Dependencies added only inside container images or packaging layers.

Inspect the configuration closest to how the application actually runs. A local dependency tree does not represent every environment if CI activates different profiles or production builds apply different dependency constraints.

## 3. Catalog All Jackson Artifacts

Maintain a reproducible inventory generated from the build rather than a manually edited version list in a wiki.

A minimal inventory should capture:

| Field | Meaning |
|---|---|
| GroupId | Artifact namespace |
| ArtifactId | Module name |
| Resolved version | Actual selected version |
| Scope/configuration | Compile, runtime, test, or plugin |
| Direct/transitive | Declared directly or pulled transitively |
| Introduced by | Dependency leading to the artifact |
| Packaged? | Present inside the deployed artifact/container |
| Owner | Team responsible for upgrades |
| Source of version | BOM, constraint, parent POM, or explicit declaration |

Do not filter only on artifactIds containing the string jackson. Some modules use other names or are relocated/shaded; conversely, non-Jackson dependencies can bundle packaged Jackson classes inside.

### 3.1. Generating an SBOM

A Software Bill of Materials (SBOM) lists software components in a build or artifact. Use CycloneDX or SPDX format depending on tooling and organizational requirements.

SBOMs help:

- Record package coordinates and versions.
- Match components against advisories/CVEs.
- Compare components across builds.
- Track transitive dependencies.
- Trace components inside released artifacts.
- Provide audit evidence for vulnerability management processes.

Generate the SBOM from the real build and archive it alongside release metadata. Generating an SBOM solely from declared dependency files can omit resolved versions, bundled dependencies, or libraries added during packaging.

An SBOM does not by itself prove a vulnerability is exploitable. It serves as the inventory input for matching and evaluation.

### 3.2. Inspecting Final Artifacts

If the application packages a fat JAR, inspect archive contents and included dependency manifests. For containers, inspect the image digest and image SBOM. If libraries are copied into a lib directory or application server, scan those directories as well.

A clean dependency tree in the source repository is insufficient if the production image still carries an old JAR from layer caching or another deployment folder.

## 4. Monitor Advisories and Security Feeds

A monitoring process needs multiple feeds because publication timing, package naming, and affected-version metadata can vary.

Sources to track:

- Official security advisories in Jackson/FasterXML repositories.
- Release notes and changelogs for relevant modules.
- CVE/NVD for vulnerability identifiers and impact descriptions.
- OSV for ecosystem-specific package/version matching.
- GitHub Security Advisories and repository dependency alerts.
- Advisories from JDK, framework, Linux distribution, or runtime vendors.
- Dependency management tools such as Dependabot, Renovate, and organization-approved vulnerability scanners.

Different sources play distinct roles:

| Source | Useful Information | How to Use |
|---|---|---|
| Jackson/FasterXML advisory | Project-published scope and fixes | Primary source for understanding Jackson issues |
| Release notes | Changes, fixes, dependency alignment, and migration notes | Confirm which release contains the fix |
| CVE/NVD | CVE ID, description, and severity assessment | Lookup and report cross-referencing |
| OSV | Package version and affected range matching | Automating scanners/SBOM checks |
| Dependabot/Renovate | Outdated dependency detection and update PRs | Continuous upgrade workflow |
| Organization scanner | Policies, risk scores, and centralized dashboards | Tracking SLAs and remediation status |
| Vendor/framework advisory | Impact via distributions or integrations | Checking actual deployment stacks |

Never rely on a single feed as final truth. Scanners can lag behind releases, advisories can revise affected ranges after publication, and a release may contain a fix before scanners recognize it.

### 4.1. Track the Exact Repositories and Release Lines

Follow the official Jackson repositories and the specific modules your application uses. Do not track only databind releases if the project also uses YAML, XML, CSV, Kotlin, or other adapters.

When an alert arrives, record:

- Advisory/CVE identifier.
- Publication date and last updated date.
- Affected artifacts.
- Affected version range.
- Fixed version per the advisory.
- Exploitation conditions or relevant configurations.
- Workarounds if available.
- Reference release notes or commits.
- Date the application team confirmed remediation.

If an advisory is updated, re-evaluate your assessment. Never keep an outdated conclusion simply because a ticket was already filed.

### 4.2. Do Not Assume Every Dependency Update Is a Security Fix

A new release can deliver bug fixes, features, performance improvements, or security fixes. Conversely, a security patch may ship as a patch release on a supported major/minor line.

When opening update PRs, distinguish:

- Security update: addresses a specific advisory.
- Routine update: bumps versions to reduce dependency lag.
- Major upgrade: changes that may require migration.
- Dependency alignment: synchronizes modules onto a compatible release line.

Remediation tickets should link directly to the advisory and target fixed version, rather than just saying "upgrade Jackson."

## 5. Set Up Automated Monitoring

Manual tracking easily misses advisories, especially in multi-module projects. Combine CI scanners with dependency update bots and centralized dashboards.

### 5.1. Dependabot or Renovate

These tools can:

- Monitor direct and supported transitive dependencies.
- Detect newer versions.
- Open upgrade pull requests.
- Group updates by package family or ecosystem.
- Tag security updates.
- Trigger CI on dependency changes.

Rules should cover the entire family of Jackson artifacts your project uses. Do not configure rules only for jackson-databind if the runtime also includes several other modules.

When grouping artifacts, ensure the bot updates versions in lockstep with the BOM. Separate PRs per module can temporarily leave an incompatible dependency set if merged piecemeal.

### 5.2. Scanners in CI

Run dependency vulnerability scans in the pipeline at key points:

- Pull requests altering dependencies.
- Main builds on protected branches.
- Release builds.
- Scheduled runs even when source code has not changed.

An operational cadence might include daily scans plus mandatory pre-release scans. Exact cadence follows organizational security policy; critical advisories require emergency SLA handling rather than waiting for the next scheduled review.

CI should emit machine-readable outputs to compare across builds, create tickets, and verify remediation status.

### 5.3. Managing Alerts and Suppressions

Scanners can emit false positives or non-applicable alerts. If a suppression is warranted:

- Document a concrete rationale.
- Assign an owner.
- Set an expiration/review date.
- Link the advisory and evidence that the affected path does not exist or exploitation conditions do not apply.
- Never suppress merely because tests did not fail.
- Never apply indefinite suppressions.

Passing tests do not prove a dependency lacks vulnerabilities. Security scanners and test suites answer different questions.

## 6. Evaluate Whether an Advisory Affects the Application

When an alert fires, never eyeball version numbers. Cross-check exact package coordinates and affected ranges.

Evaluation steps:

1. Identify which artifact the advisory targets.
2. Identify the resolved version in each runtime/build configuration.
3. Cross-check affected ranges and fixed versions against official sources.
4. Determine whether the artifact is packaged in deployed deliverables.
5. Trace code paths using the affected component.
6. Check whether exploitation conditions hold in your deployment.
7. Identify temporary workarounds or mitigations.
8. Estimate exposure and remediation deadline.

For example, an advisory may apply only to a dataformat module the application neither uses nor packages. That can lower exposure, provided it is backed by dependency tree and artifact scan evidence. Never assume "we don't call that API" if a framework or another endpoint exposes that module.

### 6.1. Evaluate by Exploitation Conditions

A deserialization vulnerability may depend on:

- Whether input arrives from users or trusted sources.
- Whether polymorphic typing or default typing is enabled.
- Whether specific subtypes/extensions are used.
- Whether the parser handles large or deeply nested data.
- Whether endpoints are internet-reachable.
- Whether data is processed synchronously or via queues.
- Whether size, timeout, and nesting limits are enforced.

Conditional exploitability does not mean harmless simply because the application does not currently hit that code path. Configurations evolve, new endpoints appear, and broker payloads can also be untrusted.

### 6.2. Distinguish Severity from Priority

CVSS is one input, not the entire prioritization decision. Consider:

- Advisory severity.
- Whether public exploits or active exploitation exist.
- Whether endpoints expose untrusted input.
- Whether the artifact runs in production.
- Whether the affected code path is reachable.
- Whether reliable workarounds exist.
- Business impact if exploited.
- How fast the patch can roll out.

A high-CVSS CVE on an unpackaged artifact has different priority from a lower-CVSS CVE on a public input-processing path. Still, never dismiss an advisory based on unproven reachability assumptions.

## 7. Align Versions with the Jackson BOM

Jackson releases multiple modules together along a release line. A BOM (Bill of Materials) keeps versions consistent and avoids specifying versions individually per artifact.

Maven example:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.fasterxml.jackson</groupId>
            <artifactId>jackson-bom</artifactId>
            <version>...</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

After importing the BOM, module dependencies can omit versions when managed by the BOM:

~~~xml
<dependencies>
    <dependency>
        <groupId>com.fasterxml.jackson.core</groupId>
        <artifactId>jackson-databind</artifactId>
    </dependency>
    <dependency>
        <groupId>com.fasterxml.jackson.datatype</groupId>
        <artifactId>jackson-datatype-jsr310</artifactId>
    </dependency>
    <dependency>
        <groupId>com.fasterxml.jackson.dataformat</groupId>
        <artifactId>jackson-dataformat-yaml</artifactId>
    </dependency>
</dependencies>
~~~

Gradle Kotlin DSL example:

~~~kotlin
dependencies {
    implementation(platform("com.fasterxml.jackson:jackson-bom:<version>"))

    implementation("com.fasterxml.jackson.core:jackson-databind")
    implementation("com.fasterxml.jackson.datatype:jackson-datatype-jsr310")
    implementation("com.fasterxml.jackson.dataformat:jackson-dataformat-yaml")
}
~~~

BOM coordinates depend on the major line. The examples above show Jackson 2 BOM usage; when migrating to another major line, verify official BOM and module groupId/artifactId coordinates in that release's documentation.

### 7.1. Why Not Upgrade Databind Alone?

jackson-databind depends on jackson-core and jackson-annotations. Other modules also depend on those components.

Forcing databind alone to a newer version while keeping core or annotations too old can cause:

- NoSuchMethodError or NoClassDefFoundError.
- API mismatches.
- Divergent serializer/deserializer behavior.
- Incompatible dataformat modules.
- Multiple unexpected versions on the classpath.

Use a BOM or dependency constraints to align modules along the same release line. Afterward, inspect the dependency tree to confirm actual versions, because parent POMs, constraints, resolution strategies, or direct declarations can override dependency management.

### 7.2. Do Not Force Identical Version Strings Across Modules Unless Policy Requires It

The BOM is the project's published source of truth for versions. Use the version managed by the BOM for each artifact rather than manually applying one version string to every module when some modules follow distinct release cadences.

Certain community modules or adapters fall outside the official BOM. For those, verify compatibility matrices and separate release notes.

## 8. Handle Transitive Dependencies Pulling Older Versions

Even after importing a BOM, another library may declare an older dependency version. Build tools resolve conflicts per their rules; always inspect the final outcome.

Maven dependency trees show which path pulls an older version in. When an older version must be removed, exclude it on the importing dependency and declare the version-managed dependency cleanly:

~~~xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>legacy-integration</artifactId>
    <version>...</version>
    <exclusions>
        <exclusion>
            <groupId>com.fasterxml.jackson.core</groupId>
            <artifactId>jackson-databind</artifactId>
        </exclusion>
    </exclusions>
</dependency>
~~~

Use exclusions only after confirming the replacement version is compatible and does not break the parent library. An exclusion by itself is not a security fix.

Gradle can use constraints or platforms to manage versions:

~~~kotlin
dependencies {
    implementation(platform("com.fasterxml.jackson:jackson-bom:<version>"))

    constraints {
        implementation("com.fasterxml.jackson.core:jackson-databind") {
            because("Align Jackson modules with the approved BOM")
        }
    }
}
~~~

Do not apply broad force rules without understanding side effects. Forcing a module to an incompatible version can cause runtime failures or subtle misbehavior.

### 8.1. Verify Version Convergence

After upgrading, verify:

- Every critical Jackson artifact resolves to the expected version.
- No older version remains on the runtime classpath.
- No duplicate classes appear from shaded/relocated dependencies.
- Test runtime and production runtime share identical alignment.
- Container images contain the exact built JARs.

Dependency convergence plugins or Gradle resolution diagnostics catch multiple versions of the same module. Combine them with archive/image scans because shading hides dependencies from the build dependency tree.

## 9. Monitor All Modules Beyond Core/Databind

Not all vulnerabilities reside in jackson-databind. Depending on the advisory, impacted modules can belong to several groups:

### 9.1. Core Parsers/Generators

jackson-core handles tokens, buffers, streams, parsers, and generators. When an advisory affects core, audit every JSON read/write path using Jackson, even if application code only calls ObjectMapper.

Review untrusted payloads, large input streams, parser constraints, encodings, and resource bounds.

### 9.2. Annotations and Databind

jackson-annotations governs metadata interpreted by databind. jackson-databind orchestrates binding, polymorphism, creators, serializers/deserializers, and the Tree Model.

Security changes in databind require checking polymorphic typing, custom deserializers, and untrusted input configurations closely.

### 9.3. Datatype Modules

Modules for Java Time, Optional, JDK types, Hibernate, or external libraries carry their own serializers/deserializers. When advisories or release notes cite a specific module, inspect that module and its dependencies.

### 9.4. Dataformat Modules

YAML, XML, CSV, CBOR, and Smile have format-specific parser behavior. If an application ingests those formats, review the actual module parsing those inputs. Never assume a patch in core automatically resolves format-specific parser issues elsewhere.

### 9.5. Framework and Language Modules

Kotlin, parameter names, JAXB, JAX-RS/Jakarta REST, and other adapters influence how Jackson is initialized or invoked. Check release notes, compatibility, and transitive dependencies when upgrading them.

### 9.6. Community and Internal Modules

Modules outside FasterXML have their own maintainers, release cadences, and advisory processes. Never assume a module using the com.fasterxml.jackson package is released by the same core team.

Document the owner and advisory feed for every dependency outside the official BOM.

## 10. Jackson Configuration Areas to Audit for Security

Tracking versions is only half the picture. Unsafe configuration creates risk even when dependencies are fully patched.

### 10.1. Polymorphic Deserialization

Never enable broad default typing for JSON from untrusted sources. Avoid letting input choose arbitrary Java classes via class names.

Prefer logical type IDs and a subtype allowlist:

~~~java
@JsonTypeInfo(
    use = JsonTypeInfo.Id.NAME,
    include = JsonTypeInfo.As.PROPERTY,
    property = "kind"
)
@JsonSubTypes({
    @JsonSubTypes.Type(value = SafeCardPayload.class, name = "card"),
    @JsonSubTypes.Type(value = SafeBankPayload.class, name = "bank")
})
public interface PaymentPayload {}
~~~

If architecture truly mandates default typing, attach a narrow PolymorphicTypeValidator allowlist and perform a security review. Never allowlist a broad package prefix if that package holds types unsafe to instantiate.

### 10.2. Never Trust Producer Type IDs

Even logical type IDs must be bounded to an allowed subtype list. Unknown types need an explicit policy: reject, quarantine, or preserve raw payload for deferred inspection.

Never turn an unknown subtype into a default command capable of executing transactions.

### 10.3. Parser Resource Limits

On Jackson versions supporting StreamReadConstraints, enforce suitable bounds for:

- Nesting depth.
- String length.
- Number length.
- Request/file size at transport.
- Processing durations and timeouts.

Illustrative example:

~~~java
StreamReadConstraints constraints =
    StreamReadConstraints.builder()
        .maxNestingDepth(100)
        .maxStringLength(1_000_000)
        .maxNumberLength(1_000)
        .build();

JsonFactory factory = JsonFactory.builder()
    .streamReadConstraints(constraints)
    .build();

ObjectMapper mapper = new ObjectMapper(factory);
~~~

Limits must be tailored to valid application payloads. Do not copy example numbers into production without measuring real payload sizes.

StreamReadConstraints does not replace upload limits, request body caps, queue message limits, or timeouts at the gateway/server.

### 10.4. Custom Deserializers and Auto-Registered Modules

Audit custom deserializers, subtype resolvers, auto-discovered modules, and classpath extensions. Any module can alter how inputs become objects.

Register only necessary modules. Verify dependency provenance and avoid auto-loading uncontrolled modules from a broad classpath.

### 10.5. Avoid Serializing Sensitive Data

Security extends beyond deserialization. DTOs and serializers can accidentally output passwords, tokens, internal fields, or personal data. Review @JsonIgnore, views, filters, and custom serializers whenever updating modules or mapper configurations.

Never log full sensitive payloads while investigating security issues. Store controlled evidence and redact sensitive fields.

## 11. Assessing Impact Scope Across Code Paths

When an advisory is published, build a verification matrix:

| Question | Evidence Needed |
|---|---|
| Is the affected artifact in the build? | Dependency tree, lockfile, SBOM |
| Is it in production? | Runtime classpath, fat JAR, image SBOM |
| Does untrusted input reach the parser? | Endpoints, queue listeners, file imports |
| Is polymorphic typing enabled? | ObjectMapper builder/config, annotations |
| Is the relevant module used? | Code usages and dependency graph |
| Are resource limits configured? | JsonFactory, HTTP/body limits, timeouts |
| Is an appropriate fixed version available? | Official advisory and release notes |
| Is there a reliable workaround? | Advisory, vendor guidance, security review |

Do not assess reachability solely by grepping for class names. Frameworks can invoke Jackson through message converters or codecs even when application code never calls ObjectMapper directly.

Search also for:

- ObjectMapper/ObjectReader/ObjectWriter.
- JsonFactory/JsonParser/JsonGenerator.
- Spring HttpMessageConverter or codecs.
- JAX-RS/Jakarta REST providers.
- Broker message listeners and serializers.
- File imports/exports.
- YAML/XML/CSV readers.
- Custom modules and polymorphic annotations.

## 12. Remediation Prioritization and Timelines

A remediation policy should combine severity with actual exposure.

Example prioritization matrix:

| Priority | Illustrative Scenario | Action |
|---|---|---|
| Critical | Active exploitation, production artifact affected, untrusted input reaches code path | Trigger emergency patch workflow |
| High | Severe advisory, module present in production, exploitation conditions feasible | Prioritize update within tight SLA |
| Medium | Affected yet reachability constrained with verified mitigations | Schedule prompt upgrade, monitor mitigation |
| Low | Artifact not packaged or affected conditions proven absent | Document rationale, continue monitoring and revisit on build changes |

This table is a reference framework and does not replace your organization's policy/SLA. If an advisory carries specific vendor or regulatory deadlines, follow those rules.

A remediation ticket should record:

- Advisory/CVE.
- Current artifact and version.
- Target fixed version.
- Affected applications and environments.
- Dependency path introducing it.
- Exploitation conditions/reachability.
- Owner and deadline.
- Required tests.
- Post-upgrade verification evidence.
- Deployment outcome.

## 13. Safe Upgrade Process

Once an update is needed:

1. Choose the fixed release matching your current major line.
2. Review release notes and compatibility requirements.
3. Update the BOM or dependency constraints.
4. Synchronize all BOM-managed Jackson modules.
5. Resolve transitive dependencies pulling older versions.
6. Inspect the dependency tree and resolved runtime classpath.
7. Run mapping and integration tests.
8. Re-scan vulnerabilities on the updated build.
9. Verify the final SBOM/artifact.
10. Roll out per deployment policy and monitor errors.

### 13.1. Choosing the Fixed Version

Never pick a version merely because its version number looks higher. Match affected ranges and fixed versions in the official advisory.

Verify:

- Does the fix lie within the release line the project uses?
- Is there a patch release for your current major line?
- Does the fix require upgrading core/databind/other modules?
- Has the Java baseline changed?
- Are framework versions compatible?
- Are there breaking changes or behavioral shifts?
- Have all needed modules been released for that version?

If no fixed version exists for an older major line, evaluate upgrading majors, using vendor-maintained backports, or verified mitigations. Never backport security patches manually by copying a few classes without full review and testing.

### 13.2. Do Not Mix Major Lines Arbitrarily

Jackson major upgrades can alter APIs, packages, artifact coordinates, or compatibility assumptions. Never mix modules from different major lines simply because artifact names look similar.

If a major upgrade is required:

- Read the official migration guide.
- Check new groupId/artifactId coordinates.
- Review changed package imports and APIs.
- Verify equivalent modules exist.
- Run full contract and integration test suites.
- Verify framework adapter and plugin compatibility.
- Confirm the runtime classpath holds no stale modules.

A security patch within the current major line generally carries a smaller blast radius than a major migration, though choices must follow advisory and release availability.

## 14. Post-Upgrade Testing

Do not check only that the application compiles. Verify critical JSON behaviors and input-handling paths.

### 14.1. Serialization Contracts

Test:

- Property naming and inclusion.
- Date/time formatting.
- Enum representations.
- BigDecimal precision/scale.
- Custom serializers/deserializers.
- JsonValue, JsonUnwrapped, and contextual serializers.
- Polymorphic discriminators.
- Object identity if used.
- Null/missing/empty semantics.

### 14.2. Deserialization Contracts

Test both valid and invalid payloads:

- Legacy JSON fixtures.
- Unknown properties.
- Unknown subtypes.
- Scalar inputs of wrong types.
- Numeric overflow.
- Malformed/truncated JSON.
- Overly long strings and overly long numbers.
- Deep nesting.
- Duplicate/ambiguous inputs where schemas impose rules.
- Custom deserializers and coercion policies.

### 14.3. Integration Tests

Test the real production adapters:

- HTTP request bodies through Spring/JAX-RS.
- Message broker serializers/deserializers.
- YAML/XML/CSV if used by the application.
- File imports.
- Framework auto-configuration.
- Error mapping and dead-letter behavior.

A unit test creating its own ObjectMapper does not prove the production framework uses the same mapper. Obtain the mapper from application configuration or test the actual message converters/codecs.

### 14.4. Performance and Resource Tests

Security patches can alter parser behavior or limits. Run representative benchmarks/load tests when release notes indicate performance impacts or when the application processes large payloads.

Full benchmarks are unnecessary for minor patches without reason; focus on modified paths and realistic payloads.

## 15. Re-Verify After Build and After Deploy

After tests pass:

- Re-run dependency scans on the updated commit.
- Generate a fresh SBOM.
- Diff Jackson components/versions before and after.
- Scan final artifacts and container images.
- Verify no old JARs remain in deployment layers.
- Archive build ID, commit, image digest, and scan results.
- Monitor startup, binding errors, parser exceptions, and dead-letter queues post-deploy.

If scanners still flag a CVE, investigate:

- Does an old artifact remain in the dependency graph?
- Is an old JAR copied into the image?
- Does a shaded dependency embed old classes?
- Which package metadata is the scanner reading?
- Has the advisory updated its affected range?
- Is there a false positive or fixed-version mapping error?

Never close a ticket just because the build file version changed. Confirm that both the resolved version and deployed version match the patched release.

## 16. Security Monitoring in CI/CD

Reference pipeline:

~~~text
Commit / Pull Request
        |
        v
Resolve dependencies
        |
        v
Generate dependency report + SBOM
        |
        v
Vulnerability scan
        |
        +---- Critical/blocked policy ----> Fail / security review
        |
        v
Compile + unit tests
        |
        v
Contract + integration tests
        |
        v
Build application artifact
        |
        v
Scan artifact/container image
        |
        v
Publish release evidence
        |
        v
Deploy / monitor
~~~

Recommended gates:

- Disallow introducing dependencies with policy-blocked vulnerabilities.
- Disallow misaligned Jackson module versions outside approved lists.
- Require contract tests to pass.
- Generate and archive SBOMs.
- Scan the exact artifact/container digest scheduled for deployment.
- Require suppressions to carry owner, rationale, and expiration.

Scanning only at dependency resolution does not replace final artifact scanning. Image scanning alone does not replace advisory review and reachability analysis.

## 17. Operational Cadence to Avoid Missing Updates

Sample schedule:

| Cadence | Activity | Outcome |
|---|---|---|
| Every pull request | Dependency scan and update bot checks | Early detection of outdated versions |
| Daily | Scan deployed dependencies against new advisories | Prompt alert tickets |
| Weekly | Review update PRs and expiring suppressions | Lower dependency lag |
| Pre-release | Scan SBOM and artifact/image | Verify clean release per policy |
| Monthly | Audit all Jackson modules and framework adapters | Catch rarely used modules still present at runtime |
| Urgent advisory | Emergency triage, patch, and deploy per SLA | Minimize exposure window |

This is an illustrative cadence. Organizations can tune frequency to application criticality and security requirements. Ensure new advisories are detected even when repositories receive no new commits.

### 17.1. Track Dependency Lag

Dependency lag is the interval between when a fix is released and when the application deploys that fix.

Track:

- Days from fixed release to production build.
- Number of Jackson modules on older major lines.
- Open advisories count.
- Overdue suppressions count.
- Percentage of repositories with SBOMs.
- Percentage of images scanned post-build.
- Update failures caused by compatibility issues.

These metrics pinpoint bottlenecks in the upgrade workflow rather than merely counting CVEs.

## 18. Emergency Patch Workflow for Critical Vulnerabilities

When an urgent advisory drops:

1. Identify every service, job, image, and repository carrying the affected artifact.
2. Use SBOMs and dependency graphs to confirm exact versions.
3. Verify input exposure and exploitation conditions.
4. Choose the official fixed release or mitigation.
5. Prepare a focused dependency change aligning modules together.
6. Run smoke and contract tests on affected processing paths.
7. Build and scan updated artifacts/containers.
8. Deploy following the emergency release process.
9. Monitor parser errors, binding failures, throughput, and message backlogs.
10. Record remediation evidence and confirm all environments are updated.

If immediate upgrading is impossible, document the active mitigation, owner, deadline, and how effectiveness is verified. For example, temporarily disabling an affected endpoint reduces exposure yet never replaces updating the dependency.

Never let a temporary workaround turn into an indefinite suppression.

## 19. Example Inventory Checklist for an Application

A table usable during reviews:

| Component | Resolved Version | Scope | Direct/Transitive | Production Packaged | Status |
|---|---|---|---|---|---|
| jackson-core | Per build | Runtime | Transitive | Yes/No | Advisory checked |
| jackson-annotations | Per build | Runtime | Transitive | Yes/No | Advisory checked |
| jackson-databind | Per build | Runtime | Direct | Yes/No | Advisory checked |
| jackson-datatype-jsr310 | Per build | Runtime | Direct | Yes/No | Advisory checked |
| jackson-dataformat-yaml | Per build | Runtime | Transitive | Yes/No | Advisory checked |
| Framework adapter | Per build | Runtime | Transitive | Yes/No | Advisory checked |

Never populate versions from stale docs or write "latest." Pull versions from the resolved dependency report/SBOM of a specific build and record the build ID for reproducibility.

Status values should reflect evidence:

- Not reviewed.
- Not affected (with rationale).
- Affected.
- Fixed in source build.
- Fixed in release artifact.
- Deployed.
- Exception approved until date.

Never mark Deployed merely because a PR was merged.

## 20. Handling Unclear Advisories or Conflicting Scanners

Situations that can arise:

- A scanner flags an affected version while the official advisory says otherwise.
- An advisory omits a secondary module.
- A vendor backport retains an older version string.
- Shaded packages prevent accurate scanner identification.
- A CVE is disputed or has its severity revised.
- A dependency is forked or patched internally.

How to handle:

1. Preserve the scanner output and package coordinates.
2. Consult the upstream advisory and release notes.
3. Verify the actual version inside the artifact.
4. Check vendor release/backport notices.
5. Escalate to the security owner or maintainer when evidence is inconclusive.
6. Record the decision, approver, and review expiration date.
7. Continue monitoring as advisories are updated.

Never dismiss a finding as a false positive solely because a version has a suffix or someone claims a vendor backport exists. Require vendor documentation or inspect package metadata/patch provenance.

## 21. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Tracking only jackson-databind | Misses core, dataformats, or adapters | Inventory the full resolved dependency group |
| Reading only build files | Misses resolved transitive versions | Inspect dependency trees and SBOMs |
| Scanning only compile classpath | Misses runtime dependencies | Scan runtime and final artifacts |
| Tracking only CVE databases | Can miss advisory/release context | Follow official advisories and release notes too |
| Upgrading a single module alone | Creates version mismatches | Use BOM/constraints and verify convergence |
| Picking newest version without migration review | Triggers breaking changes | Choose the right fixed release and read migration notes |
| Assuming unused modules pose no risk | Frameworks may invoke them indirectly | Inspect integration and runtime paths |
| Disabling polymorphic typing but ignoring parser DoS | Addresses only one risk class | Audit all input boundaries and resource limits |
| Treating passing scanner checks as sufficient | Can overlook packaged artifacts | Scan SBOMs, JARs, and final images |
| Unbounded suppressions | Vulnerabilities forgotten | Require owner, rationale, and expiry |
| Testing compilation only | Misses binding/format shifts | Run contract and integration tests |
| Rolling back to a vulnerable version | Reopens exposure | Roll back only to a verified safe release |
| Updating BOM without checking transitive overrides | Runtime keeps stale versions | Inspect resolved dependencies and images |
| Using fixtures with real production data | Leaks PII/secrets | Use synthetic test data |

## 22. Overall Security Update Tracking Flow

~~~text
Inventory all Jackson dependencies
             |
             v
Generate dependency report + SBOM
             |
             v
Monitor advisories / CVEs / releases
             |
             v
Match affected ranges against resolved versions
             |
             v
Confirm whether artifact is in production
             |
             v
Assess exposure and reachability
             |
             v
Select fixed release / mitigation
             |
             v
Align modules via BOM or constraints
             |
             v
Verify dependency convergence
             |
             v
Run unit + contract + integration tests
             |
             v
Re-scan artifact and container image
             |
             v
Deploy and monitor
             |
             v
Archive evidence, close ticket, continue monitoring
~~~

Every step needs traceable evidence. For example, inventories link to build IDs; advisories link to CVEs; upgrade PRs link to fixed versions; tests link to commits; scans link to image digests; deployments link to target environments.

## 23. Principles to Maintain

1. Track every resolved and packaged Jackson artifact, not just databind.
2. Inspect direct, transitive, runtime, plugin, and container dependencies.
3. Maintain reproducible dependency trees and SBOMs.
4. Follow official advisories, release notes, CVE/OSV feeds, and organizational scanners.
5. Record affected ranges, fixed versions, and exploitation conditions.
6. Assess exposure/reachability using evidence, never guesswork.
7. Use a BOM or dependency constraints to align compatible modules.
8. Never mix major lines or force versions arbitrarily.
9. Audit polymorphic deserialization, custom modules, and parser resource limits.
10. Run contract/integration tests with the production mapper.
11. Re-scan final JAR/container artifacts and verify deployed versions.
12. Manage suppressions with owners, rationales, and expiry dates.
13. Handle critical advisories under emergency SLAs rather than waiting for scheduled upgrades.
14. Retain legacy fixtures/versions to protect compatibility during Jackson upgrades.
15. Archive remediation evidence and continue monitoring after closing tickets.

Jackson security tracking is an ongoing dependency management process. Know every module in use, detect advisories from trustworthy feeds, verify exact resolved versions, upgrade modules along compatible release lines, and confirm patches exist in production artifacts. Combining inventories, SBOMs, scanners, BOMs, contract tests, and final image verification enables engineering teams to catch risks early and apply security updates safely under control.
