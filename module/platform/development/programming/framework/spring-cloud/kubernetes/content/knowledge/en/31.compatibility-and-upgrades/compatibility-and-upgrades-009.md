# Reviewing Replaced or Discontinued Features in a Release

## Objective and Scope

A Spring Cloud Kubernetes upgrade can change how ConfigMaps are loaded, how auto-configuration activates, or how refresh notifications are sent, even while the application still builds and Pods stay Ready. A release review must answer: **which behaviors does the application depend on, are those behaviors still supported in the target version, and what must change to preserve deployment requirements?**

In the **SPRING_CLOUD_KUBERNETES** module, the scope includes `DiscoveryClient`, ConfigMap, Secret, Spring Cloud LoadBalancer, Configuration Watcher, and active Kubernetes integrations. Unused features must also be clearly identified to avoid needlessly expanding dependencies, RBAC permissions, or operational components during an upgrade.

After this lesson, you will be able to:

- Distinguish deprecated, removed, changed defaults, and end-of-support for a version line.
- Build an impact inventory from release notes, version-specific docs, and actual artifacts.
- Migrate selected legacy settings to semantically accurate replacements.
- Design behavioral checks and deployment/rollback plans.
- Complete an evidence-backed review record rather than simply silencing warnings.

This lesson does not assume your system's source or target versions. Historical milestones below are sourced examples for learning how to classify changes; they do not form a recommendation to select a specific version.

## 1. Read the Exact Meaning of Each Change Type

| Change type | Meaning | Appropriate action |
| --- | --- | --- |
| Deprecated | Legacy mechanism is recommended for replacement; may still work in the examined release | Record usage scope, replacement mechanism, and migration plan |
| Marked for removal | Intended for removal, possibly with a target milestone or just "future release" | Check the target version; do not guess the removal timeline |
| Removed | Legacy API, property, module, or behavior has been deleted in a defined version | Remove dependency or migrate before adopting that version |
| Renamed/reconfigured | Different key, API, or configuration mechanism | Check aliases, data types, loading phase, and precedence |
| Changed default/behavior | Config remains valid, yet omitted-value or runtime behavior differs | Define required behavior explicitly and test semantics |
| End of support for a version line | Maintenance policy no longer covers the line under that support tier | Plan an upgrade path; do not equate this with every feature being deleted |

Three common false inferences:

1. "The doc page still exists, so the feature isn't deprecated yet."
2. "It disappeared from the summary properties page, so it must have been removed."
3. "A new mechanism exists, so the legacy one is already removed in this release."

A property may remain in metadata so IDEs warn about its replacement even when runtime no longer binds it. Conversely, an internal API removal does not mean the entire product feature was removed.

Version support status and technical operability are two distinct questions. When evaluating lifecycles, check the [Spring Cloud Support page](https://spring.io/projects/spring-cloud#support) and [Spring Generations mapping](https://spring.io/projects/generations/); record the lookup date and distinguish OSS from Enterprise support where relevant. Do not treat a historical table as proof that a version is currently supported.

## 2. Lock Down the Version Set and Components to Review

### 2.1. Record Source and Target States

Before editing code or YAML, build a table:

| Component | Currently running | Planned upgrade |
| --- | --- | --- |
| JDK | Actual version in the image | Planned version |
| Spring Boot | Packaged version | Target version |
| Spring Cloud release train/BOM | Resolved value | Target value |
| Spring Cloud Kubernetes | Version of each artifact | Target version |
| Java client | Fabric8 or Kubernetes Java Client and version | Client selected by target dependency set |
| Separately deployed components | DiscoveryServer, Configuration Watcher if any | Planned image/tag/digest |
| Kubernetes | Cluster version and distribution | Environment to deploy onto |
| Deployment configuration | Profiles, ConfigMaps/Secrets, Helm values, RBAC | Planned changes |

Use image digests or packaged artifact metadata to tie evidence to the exact workload. A POM on a development branch may differ from the running image.

In the Maven project under review, an illustrative command is:

~~~powershell
mvn dependency:tree "-Dincludes=org.springframework.cloud:*,io.fabric8:*,io.kubernetes:*"
~~~

Read the finally resolved dependencies, including transitive ones. When using a BOM, do not override an individual newer client just to silence a warning without verifying how Spring Cloud Kubernetes calls that client.

### 2.2. Distinguish Release Train From Project Version

`2020.0`, `2022.0` are Spring Cloud release train versioning formats. They are not `spring-cloud-kubernetes-*` artifact versions with the same numbers.

For example, the notice "deprecated in the 2020.0 release" in reload documentation must be read in the release train context. When documenting, record both the release train and the corresponding Spring Cloud Kubernetes version.

If crossing multiple generations, read breaking changes at intermediate milestones. Reading only the final patch notes can miss changes introduced earlier in the major line.

### 2.3. Inventory Features by Where They Execute

| Active feature | Where it runs | Constraints to record |
| --- | --- | --- |
| Direct `DiscoveryClient` | Application | Client type, namespace, resources, selectors |
| HTTP `DiscoveryClient` | Application and DiscoveryServer | Versions on both sides and server permissions |
| ConfigMap/Secret PropertySource | Application | Loaded via API or files, bootstrap or Config Data |
| In-app reload | Each application replica | Mode, strategy, refreshable objects |
| Configuration Watcher | Separate workload | Namespaces, filters, HTTP/Bus, target apps |
| Spring Cloud LoadBalancer | Application | Mode, instance lookup, and port selection |
| Leader election if any | Participating workloads | Implementation, lock type, listeners, and lifecycle |

An application that does not call the Kubernetes API directly can still depend on the API through DiscoveryServer. Upgrading the application image also does not automatically upgrade separately deployed watcher or server images.

## 3. Collect Evidence From the Right Sources

### 3.1. Documentation Reading Order

For each target version:

1. Read Spring Cloud release notes for cross-project changes.
2. Read Spring Cloud Kubernetes releases/changelogs at the exact tag.
3. Read documentation for both source and target versions covering active features.
4. Inspect configuration metadata, Javadocs, and source code at the corresponding tag when clarification is needed.
5. Verify dependencies/runtime, then test application behavior.

The official starting point is [Spring Cloud Kubernetes Releases](https://github.com/spring-cloud/spring-cloud-kubernetes/releases). In real reports, save links to the exact tag or release entry read; release list URLs can shift over time.

Do not use code on the `main` branch as proof that a change is already in a chosen GA release. Merged PRs must also be cross-checked against release tags.

### 3.2. Read the Scope of a Change, Not Just Its Title

A note containing the word "remove" might refer to a test, a build dependency, or an internal method. Inspect what changed, whether the API is public, and which consumers are affected.

For example, [Spring Cloud Kubernetes PR #2229](https://github.com/spring-cloud/spring-cloud-kubernetes/pull/2229) has a title mentioning ConfigMap/Secret deprecations, yet the discussion distinguishes internal method updates and fields marked deprecated. One cannot deduce from that title that all ConfigMap/Secret reading support was discontinued. This shows how to interpret scope from PR details; you must still verify which release contains the change before acting.

If a source states "will be removed in a future release," the record should note **removal milestone undetermined from this source**. Do not replace it with "removed in next major" unless explicit evidence exists.

### 3.3. Keep Unverified Classifications Distinct

Each finding should capture at minimum:

~~~text
Subject: specific property/API/module/behavior
Used at: config file, Java class, or workload
Source version:
Target version:
Change type:
Source and location of evidence:
Replacement mechanism:
Behavior differences to verify:
Decision and owner:
Verification evidence:
~~~

When data is insufficient, mark it `UNVERIFIED`. That status is far more useful than guessing deprecated or removed.

## 4. Locate Usages in Code, Config, and Artifacts

### 4.1. Search Deployment Configurations Too

Places to review:

- `application*.yml`, `application*.properties`, and `bootstrap*` if present.
- Environment variables, JVM flags, command-line arguments.
- ConfigMaps, referenced Secrets, Helm values, and rendered manifests.
- Custom client configuration classes, listeners, extension beans, or custom implementations.
- DiscoveryServer and Configuration Watcher images/tags.
- RBAC, probes, Service ports, and management endpoint paths.

Inside the application checkout under review, you can use `ripgrep` to find candidate files:

~~~powershell
rg -l -i --glob '*.yml' --glob '*.yaml' --glob '*.properties' --glob '*.xml' --glob '*.java' --glob 'Dockerfile*' 'kubernetes|spring[.]cloud[.]bootstrap|spring[.]config[.]import|OnGrantedEvent|OnRevokedEvent'
~~~

This command only narrows down where to read. Nested YAML structures, templates, and environment variables cannot be analyzed completely with a single regex.

In particular, search for both property and environment variable forms such as `spring.cloud.kubernetes.enabled` and `SPRING_CLOUD_KUBERNETES_ENABLED`. Relaxed binding rules do not mean a removed old name will automatically map to a new property with different semantics.

Do not dump Secret values or entire Pod environments for review. Record only key names and necessary non-sensitive configuration segments.

### 4.2. Read Metadata Inside the Exact JAR

Spring Boot describes configuration metadata at `META-INF/spring-configuration-metadata.json` inside JARs. Metadata may include `deprecation.level`, `reason`, `replacement`, and `since`; see [Metadata Format](https://docs.spring.io/spring-boot/3.3/specification/configuration-metadata/format.html).

PowerShell example reading metadata directly without extracting to disk:

~~~powershell
Add-Type -AssemblyName System.IO.Compression.FileSystem

function Get-KubernetesPropertyMetadata {
    param(
        [Parameter(Mandatory = $true)]
        [string]$JarPath
    )

    $resolvedJarPath = (Resolve-Path -LiteralPath $JarPath).Path
    $archive = [System.IO.Compression.ZipFile]::OpenRead($resolvedJarPath)

    try {
        $entry = $archive.GetEntry(
            "META-INF/spring-configuration-metadata.json"
        )
        if ($null -eq $entry) {
            throw "JAR does not contain configuration metadata at expected path"
        }

        $reader = New-Object System.IO.StreamReader($entry.Open())
        try {
            $metadata = $reader.ReadToEnd() | ConvertFrom-Json
        }
        finally {
            $reader.Dispose()
        }

        $metadata.properties |
            Where-Object {
                $_.name -like "spring.cloud.kubernetes.*"
            } |
            ForEach-Object {
                [pscustomobject]@{
                    Name = $_.name
                    Type = $_.type
                    DefaultValue = (
                        ConvertTo-Json -InputObject $_.defaultValue -Compress -Depth 10
                    )
                    DeprecationLevel = $_.deprecation.level
                    Since = $_.deprecation.since
                    Replacement = $_.deprecation.replacement
                }
            }
    }
    finally {
        $archive.Dispose()
    }
}

Get-KubernetesPropertyMetadata -JarPath "C:\lab\artifact-to-check.jar" |
    Sort-Object Name |
    Format-Table -AutoSize
~~~

The JAR path is where you substitute the actual artifact. Run this for relevant JARs in both source and target sets; a commons JAR does not necessarily contain metadata for all starters.

When reading results:

- `warning` indicates deprecation at warning level.
- `error` is used for properties no longer managed/bound per metadata description.
- Absence of metadata or a matching entry does not prove runtime lacks support.
- Presence of a property name in metadata does not prove the property still has effect.

Metadata aids investigation; it does not rewrite configuration automatically and does not replace auto-configuration or runtime behavior checks.

### 4.3. Detect Java API Dependencies

Enable deprecation warnings during compilation of the project under review, read Javadocs for SDK APIs used directly by application code, and audit custom beans.

A clean build can still miss:

- Legacy properties silently ignored without binding errors.
- Standalone dependencies such as watcher not yet upgraded.
- Methods present yet no longer invoked under current configuration branches.
- Changed defaults that only manifest with multiple replicas or multiple namespaces.
- Altered bean activation conditions.

## 5. Example of a Removed Property: Kubernetes Environment Detection

### 5.1. Detection and Classification

An old configuration might contain:

~~~properties
spring.cloud.kubernetes.enabled=false
~~~

The [Spring Cloud 2022.0 Release Notes](https://github.com/spring-cloud/spring-cloud-release/wiki/Spring-Cloud-2022.0-Release-Notes) note the Kubernetes detection change from milestone 3.0.0-M1: that property was removed and is no longer supported for the awareness mechanism. The [3.3 branch Kubernetes Awareness documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/kubernetes-awareness.html) also describes the breaking change in the 3.0.x line.

The accurate conclusion for the record is: **the legacy awareness property was removed in the documented line**. Do not conclude that Spring Cloud Kubernetes lost all ability to run outside a cluster.

### 5.2. Migrate According to Configuration Intent

The documented replacement relies on Spring Boot's `ConditionalOnCloudPlatform` and the `spring.main.cloud-platform` property.

Example forcing detection for a prepared test run:

~~~yaml
spring:
  main:
    cloud-platform: KUBERNETES
~~~

Or forcing no cloud platform detection when that is the intent to verify:

~~~yaml
spring:
  main:
    cloud-platform: NONE
~~~

These are two separate options; do not combine them into one configuration. Do not swap every occurrence of the old property via mechanical find-and-replace.

Clarify the original intent:

| Real intent | What to verify |
| --- | --- |
| Select environment for auto-configuration conditions | Cloud platform is detected properly |
| Disable only discovery in tests | Discovery flag for exact version and active beans |
| Disable ConfigMap/Secret reading via API | Source loading mechanism, matching flag, actual requests |
| Avoid using Kubernetes credentials/network on dev machines | No unintended components call the API |
| Create a profile for running in-cluster | Profile and conditions activate at the right phase |

`spring.main.cloud-platform` affects platform detection. Do not treat it as a guarantee that every user-declared client bean will be disabled.

Properties governing startup decisions must be present early enough. If still using bootstrap, check configuration placement per that branch's guide; do not place a property needed to decide source loading inside the very source not yet loaded.

### 5.3. Completion Evidence

In local/test environments and in a lab Pod, cross-check:

- Condition evaluation report or related beans.
- Which features are enabled/disabled as required.
- Whether unintended Kubernetes API requests occur.
- That legacy configuration and matching environment variables were removed from all override layers.

One startup without exceptions is not enough to prove the property replacement succeeded.

## 6. Example of Deprecated: Reading Mounted Files via config.paths

### 6.1. Scope of the Notice

The 3.3 branch ConfigMap documentation marks `spring.cloud.kubernetes.config.paths` as deprecated and points toward `spring.config.import`. The source states it will be removed in the future, without specifying an exact removal version in that sentence. See [ConfigMap PropertySource 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/configmap-propertysource.html).

What is replaced in this example is **the configuration mechanism for reading files via that property**, not Kubernetes's ability to mount ConfigMaps/Secrets.

Illustrative legacy configuration:

~~~yaml
spring:
  cloud:
    kubernetes:
      config:
        paths:
          - /etc/catalog/application.yaml
~~~

### 6.2. Choose the Import Matching Mounted Data

If `/etc/catalog/application.yaml` is a YAML file containing full configuration:

~~~yaml
spring:
  config:
    import: "file:/etc/catalog/application.yaml"
~~~

If the mount layout puts one key's value per file, you can evaluate `configtree:` under Spring Boot's Config Data mechanism. For example, a directory containing files `demo.message` and `demo.region`:

~~~yaml
spring:
  config:
    import: "configtree:/etc/catalog/keys/"
~~~

`file:` and `configtree:` interpret contents differently. Do not swap between them just because both point to a volume. `optional:` is appropriate only when a source is genuinely allowed to be absent; do not add it to mask mount errors during migration. See [Spring Boot Externalized Configuration](https://docs.spring.io/spring-boot/3.3/reference/features/external-config.html).

On the other hand:

~~~yaml
spring:
  config:
    import: "kubernetes:"
~~~

is the source-loading path through Spring Cloud Kubernetes integration matching the chosen dependencies, not a new syntax for a mounted file path.

Reading files via Config Data also does not prove the application stops making all Kubernetes requests. Discovery, watcher, or other starters must still be evaluated separately.

### 6.3. Preserve Semantics After Switching

Verify three states using a non-sensitive lab property:

| State | What to observe |
| --- | --- |
| File exists at startup | Value loads from the right source |
| Required file is missing | Application reacts according to desired policy |
| Same key exists in another source | Effective value and precedence match design |

Also test modifying the file after the Pod is running. Loading Config Data at startup and refreshing beans when files change are two distinct capabilities to verify separately.

Do not take a new property value appearing in `Environment` as proof that all beans use the new value. A bean may have captured the value at construction time or lie outside refresh scope.

## 7. Example of Loading Mechanism Change: Bootstrap and Config Data

Spring Cloud Kubernetes 3.3 branch documentation describes loading sources via `spring.config.import: "kubernetes:"` while still noting bootstrap usage via `spring-cloud-starter-bootstrap` or `spring.cloud.bootstrap.enabled=true` in the environment. The documentation also requires choosing one approach rather than loading the same Kubernetes sources with both. See [Kubernetes PropertySource implementations](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config.html).

Therefore, finding "the application uses bootstrap" does not automatically classify as "bootstrap is removed." Cross-check your target version and the system's configuration-loading plan.

When choosing to migrate to Config Data:

1. Identify which sources bootstrap currently loads and which properties must exist early.
2. Select dependencies compatible with the new loading mechanism.
3. Declare imports and source names/namespaces per the target version.
4. Remove the legacy bootstrap path within the same change plan.
5. Verify precedence order, profiles, fail-fast, and missing-source behavior.
6. Confirm each source is loaded exactly once as designed.

Do not keep both as a "fallback" if the branch's documentation does not support that setup. Having two loading paths can produce differing results between local runs and cluster runs.

Do not delete the bootstrap starter before knowing whether another integration in the application still depends on it. Decisions must rest on actual dependencies and configuration sources.

## 8. Example of Deprecated: In-App Reload and Its Replacement

### 8.1. Detecting the Legacy Reload Mechanism

Configuration like the following should be added to the review record:

~~~yaml
spring:
  cloud:
    kubernetes:
      reload:
        enabled: true
        mode: event
        strategy: refresh
~~~

The 3.3 branch `PropertySource Reload` documentation marks this mechanism deprecated since the 2020.0 release train and points to Configuration Watcher as an alternative. That does not prove it was removed from all subsequent versions. See [PropertySource Reload](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/propertysource-reload.html).

Before replacing, record the exact current contract:

| Behavioral attribute | Question to answer |
| --- | --- |
| Sources | Which ConfigMaps, Secrets, or mounted files? |
| Scope | Which namespaces, names, or labels? |
| Detection method | Event or polling? |
| Application method | Bean refresh, context restart, or application shutdown? |
| Timing | How long after a change does business logic see the new value? |
| Replica count | Does every replica receive and apply the change? |

The `refresh`, `restart_context`, and `shutdown` strategies do not share the same semantics. In particular, switching a restart/shutdown design to refresh may retain resources or state that previously got recreated.

### 8.2. Understand the Architectural Shift When Using Configuration Watcher

~~~mermaid
flowchart LR
    A[ConfigMap or Secret changes] --> B[Configuration Watcher]
    B --> C[HTTP or Spring Cloud Bus notification]
    C --> D[Application receives request]
    D --> E[Reload config and apply per refresh capability]
~~~

With in-app reload, each application runs its own change detection path. With a separately deployed watcher, evaluate the watcher workload, identity, permissions, watched sources, and notification path to applications.

The 3.3 branch watcher documentation describes labeled sources and two notification channels via HTTP or Spring Cloud Bus. With HTTP, the application's refresh endpoint must be configured and reachable from the watcher. See [Spring Cloud Kubernetes Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/spring-cloud-kubernetes-configuration-watcher.html).

This is an architectural change, not renaming `reload.enabled` to a new property while leaving everything else unchanged.

### 8.3. A Lab Source for Verification

Example ConfigMap for testing per the 3.3 watcher branch:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-service
  namespace: upgrade-lab
  labels:
    spring.cloud.kubernetes.config: "true"
data:
  application.yaml: |-
    demo:
      migration-marker: before
~~~

Configure the application to read the right source and the watcher to monitor the right namespace. When moving to another target version, re-check that version's label selectors and watcher settings rather than assuming historical examples stay unchanged.

Set up an internal observation path for `demo.migration-marker`. After updating the source to `after`, record each timestamp separately:

~~~text
t0: Kubernetes accepts the source update
t1: watcher receives or detects the change
t2: application receives the notification
t3: inspected behavior/bean observes the new value
~~~

`t3 - t0` is the effective application latency operators must evaluate. Watcher logs at `t1` do not prove replicas applied the update successfully.

### 8.4. Tasks Required to Complete Mechanism Migration

- Choose HTTP or Bus based on a verified design; do not introduce a broker just because a Bus option exists.
- Grant RBAC to the watcher for the sources and namespaces it actually monitors.
- Distinguish watcher read permissions from application source-reloading permissions.
- Protect management endpoints while permitting legitimate calls from the watcher.
- Verify every replica, not a single call through a load-balanced Service.
- Avoid letting two mechanisms emit duplicate notifications accidentally during transition.
- Once the new mechanism is proven, remove unused legacy configuration, dependencies, and permissions.

If the requirement is simply applying configuration via controlled rollouts, you can choose that workflow instead of adding a watcher. Document the change in operational expectations clearly; do not label it an equivalent substitute for instant refresh requirements.

## 9. Findings That Must Not Be Over-Classified

### 9.1. A New Option Existing Does Not Mean the Old Mechanism Was Removed

Leader election documentation showing version 5.1.0 describes a native option under `spring.cloud.kubernetes.leader.election.*`, alongside guidance toward replacing the old implementation in the future. That documentation still presents the old implementation. Therefore, directional guidance alone is insufficient to mark it "removed in 5.1.0." See [Leader Election](https://docs.spring.io/spring-cloud-kubernetes/reference/leader-election.html).

If the application uses leader election, changing implementations requires checking locks, RBAC, and listener event types. Do not bundle this migration into an upgrade merely because it appears in a new-features list.

### 9.2. Changing Modes Is Not Equivalent to Renaming a Property

Spring Cloud LoadBalancer has documented modes with different instance-lookup paths. Moving from a `DiscoveryClient`-backed mode to `SERVICE` mode is a behavioral decision, not automatically a mandatory replacement. See [LoadBalancer for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/load-balancer.html).

During review, preserve the objective of reaching the right backend, namespace, and port. A change that silences warnings yet alters routing must be documented and tested explicitly.

### 9.3. Different Clients Must Be Evaluated Independently

Fabric8, Kubernetes Java Client, and HTTP `DiscoveryClient` are distinct options described in the [DiscoveryClient documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/discovery-client.html). Do not classify one option as "discontinued" merely because a release adds or enhances another option.

Similarly, switching from API-read ConfigMaps to mounted files does not prove the application no longer needs the Kubernetes API: discovery or other components may still use it.

## 10. Turn Findings Into a Verifiable Change Plan

### 10.1. Build an Impact Table

Example record for a hypothetical application:

| ID | Usage point | Evidence-backed classification | Planned action | Completion evidence |
| --- | --- | --- | --- | --- |
| M01 | `spring.cloud.kubernetes.enabled` | Removed in 3.0.x line per cited source | Replace per awareness/feature-disable intent | Beans and requests accurate locally and in cluster |
| M02 | `config.paths` | Deprecated in 3.3 docs; removal milestone uninferred | Move mounted files to appropriate Config Data | Values, precedence, and missing-source behavior match expectations |
| M03 | In-app reload | Deprecated; legacy mechanism uses refresh | Choose watcher or rollout meeting requirements | Source changes take effect across all replicas |
| M04 | Bootstrap | Loading mechanism choice needed; not concluded removed | Pick one loading path per target release | No duplicate loads; profiles and sources accurate |
| M05 | Feature unused by application | Not applicable after verification | Do not add dependencies/permissions for this item | No unintended activation |

This is an example classification, not a template to apply unchanged across every upgrade.

Prioritize remediation by impact:

1. Features already removed in the target version that sit on the startup or business path.
2. Configuration that can be silently ignored while still letting the application start.
3. Changes to permissions, loading mechanisms, activation conditions, and multi-replica behavior.
4. Deprecations still functioning that require a phase-out roadmap.
5. Cleaning up dependencies or APIs unused by the application.

### 10.2. Test Against Behavioral Contracts

| Scope | Meaningful tests |
| --- | --- |
| Configuration loading | Startup with valid sources, missing required sources, and override values |
| Discovery | Fetch the right services/instances, then observe backends added or losing readiness |
| LoadBalancer | Reach the right backend and port before/after instance pool changes |
| Refresh | Change lab marker, observe every stage and every replica |
| Secrets | Load/rotate lab credentials per design without leaking values |
| RBAC | Only components with the right identity access required resources |
| Probes | Health status reflects defined operational requirements |
| Rollback | Old image and configuration still work under expected infrastructure state |

RBAC verification must use the exact resource, verb, and namespace of real requests. Kubernetes authorization relies on those attributes; see [Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/). Do not grant cluster-wide permissions as a default workaround for a post-migration error.

When an application does not use a feature, still verify configuration and dependencies do not accidentally enable it. "Not applicable" does not mean ignoring signs that auto-configuration is issuing requests.

### 10.3. Test Failure Modes Too

A migration plan must know how the system reacts when:

- A required file or ConfigMap is missing.
- Watcher can read the source but cannot deliver refresh notifications.
- The application can read the source, yet a bean fails to refresh.
- One replica is still running the old image/configuration.
- A ConfigMap is updated mid-rollout.
- A legacy source still exists and unexpectedly overrides the new source.

Expected outcomes may be fail-fast, continuing with observed stale values, or requiring a rollout. Choose explicitly per product requirements rather than merely making health return UP.

## 11. Deployment and Rollback Must Include Configuration

Let `A0`, `C0` denote old image and configuration; `A1`, `C1` denote the new pair:

| Combination | Meaning |
| --- | --- |
| `A0 + C0` | Pre-migration baseline |
| `A1 + C1` | Target state to prove |
| `A1 + C0` | Must test if rollout has a window where the new image reads old config |
| `A0 + C1` | Must test if rollback plans may leave new config in place |

Do not assume transition combinations are automatically supported. If new properties do not exist in the old image, rolling back only the image may fail to restore behavior.

A viable plan should record:

- How configuration is versioned and referenced.
- When labels/selectors or mount sources change.
- When the new watcher is enabled and the legacy mechanism disabled.
- DiscoveryServer/watcher versions coordinated with the application.
- When legacy permissions or dependencies are revoked/removed.
- Rollout halt conditions and the image/configuration set used for rollback.

Canary runs with multiple versions may share a ConfigMap. Editing keys or labels on a shared source can affect both old and new replicas, so evaluate upfront.

For migrations involving refresh, restoring ConfigMap contents does not always mean all beans reverted to their initial state. Rollback procedures need an appropriate refresh or restart action matching the tested design.

## 12. Hands-On Lab and Review Completion Criteria

### 12.1. Lab Scenario

The `catalog-service` application in namespace `upgrade-lab` runs two replicas, reads a YAML file mounted from a ConfigMap, and currently uses in-app reload. The team plans to upgrade to a selected new dependency set.

Execute on a lab copy:

1. Record source/target versions and watcher/server deployment layout if present.
2. Locate every usage of the legacy awareness property, bootstrap, `config.paths`, and `reload.*`.
3. Read release notes, version-specific docs, and metadata of relevant JARs.
4. Build the classification table; mark `UNVERIFIED` where sources are not clear enough.
5. Choose a file-loading mechanism and update mechanism meeting real needs.
6. Create a non-sensitive marker; verify startup and updates across both replicas.
7. Inject one failure scenario and verify detection/recovery.
8. Rehearse rolling back to the prepared image/configuration set.

Do not try to finish every migration in a single change. Independent changes can be split as long as transition states are documented and the target release no longer depends on a removed mechanism.

### 12.2. Output Record

A complete review should hand over:

- Source/target version sets, image digests, and actual configurations.
- List of active features and responsible components.
- Each finding tied to change type, version, and source of evidence.
- Decisions to migrate, retain temporarily, or mark not applicable with rationale.
- Behavioral test results, including failure modes and multi-replica checks where needed.
- Rollout/rollback plan and cleanup of legacy config, dependencies, and RBAC.
- Any unverified items, owners, and completion prerequisites.

You can close the review once every dependency removed in the target version has a proven remediation, semantic changes have been tested, and transitional states have clear operational plans. You do not need to achieve "zero warning lines" by disabling features or masking errors before deployment requirements are met.
