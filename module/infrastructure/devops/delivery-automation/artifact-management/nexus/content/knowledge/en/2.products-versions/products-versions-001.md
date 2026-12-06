# Distinguishing Nexus Repository from Sonatype Lifecycle and Repository Firewall

## Lesson Objectives

In a CI/CD pipeline, development teams often simultaneously need a place to store and distribute packages, visibility into whether dependencies carry risks, and a mechanism to stop dangerous packages from entering the build environment. These three needs are related, but they are **not synonymous**. Sonatype provides the corresponding capabilities through **Nexus Repository**, **Sonatype Lifecycle**, and **Sonatype Repository Firewall**.

After this lesson, you will be able to:

- Distinguish the responsibilities of **artifact management**, **application risk assessment**, and **dependency ingress control**.
- Choose the right product for Maven, npm, Docker registry, and CI/CD scenarios.
- Explain the relationship between hosted/proxy/group repositories, security policies, license checks, and quarantine mechanisms.
- Understand the limitations of each control layer to design appropriate operations, access control, and incident response.

> **Rule of thumb:** **Nexus Repository** answers "where are artifacts stored, retrieved, and published?"; **Repository Firewall** answers "are external dependencies allowed into the proxy?"; **Lifecycle** answers "do the components currently in this application meet policies at the development/release stage?".

## 1. Three Products Solve Three Different Problems

| Aspect | Nexus Repository | Sonatype Lifecycle | Repository Firewall |
|---|---|---|---|
| Primary goal | Store, cache, organize, and distribute artifacts/packages/images | Analyze the software composition of an **application**, assess risk, and enforce policies across the development lifecycle | Evaluate dependencies **when requested through a proxy**, isolating new components that violate policies |
| Primary target | Repositories, assets, components, upload/download paths | Applications, dependencies, and stage-based evaluation results | External components ingested by proxy repositories |
| Typical placement | Dev/CI pulls dependencies; pipelines push build outputs; CD retrieves artifacts | IDE/SCM/CI, pre-release quality gates, and application monitoring | Directly at the point of fetching dependencies from upstream through a proxy |
| Output/effect | Registry URLs, cache, internal packages, read/write permissions, and retention management | Risk reports, policy violations, remediation guidance; can instruct CI to block builds/releases | Audit, alerts, or **quarantine** of new components; download requests may be rejected |
| Requires an artifact repository? | It is the artifact repository itself | Does not require Nexus Repository to scan an application | Proxy download protection requires integration with a compatible repository |
| Replaces the other two products? | Does not automatically perform full SCA/policy gating | Not a package distribution repository | Not an artifact storage repository or full application scanner |

**Common misconception:** Nexus Repository can include security and Firewall capabilities depending on **edition, license, version, and deployment model**. Therefore, saying "Nexus has Firewall" may be true for a specific product tier, but it does not mean every Nexus Repository edition provides full Firewall capabilities by default. Similarly, Lifecycle's application analysis capabilities have their own objectives and activation methods.

## 2. Nexus Repository: Artifact Management and Distribution System

Nexus Repository is a **repository manager** for ecosystems such as Maven, npm, Docker/OCI, and many other formats. Its primary role is to provide a centralized access point for development teams, reduce direct reliance on public repositories, and control internal artifact publishing.

### 2.1. Three Repository Types to Understand First

| Type | How It Works | Examples | Operational Rules |
|---|---|---|---|
| **Hosted** | Stores artifacts uploaded or published by the organization | `maven-releases`, `maven-snapshots`, `npm-hosted`, `docker-hosted` | Pipelines **publish/deploy** to repositories granted write permissions |
| **Proxy** | Acts as an intermediary to an upstream; caches content on demand as configured | `maven-central-proxy`, `npm-proxy`, `dockerhub-proxy` | Dev/CI downloads dependencies through Nexus; monitor upstream connectivity and cache |
| **Group** | Combines multiple repositories into a single dependency download URL; lookup depends on member order | `maven-public`, `npm-all` | Dev/CI typically **resolves/downloads** through a group; groups are not targets for publishing internal artifacts |

Example for an organization using Maven:

~~~text
Maven Central ──> maven-central-proxy ──┐
                                        ├──> maven-public ──> Developer / CI
maven-releases (hosted) ────────────────┤
maven-snapshots (hosted) ───────────────┘

Successful build ──> Maven deploy ──> maven-releases or maven-snapshots
~~~

With npm, the model is similar: the npm client retrieves packages through a group containing `npm-proxy` and `npm-hosted`; when publishing private packages, the pipeline targets the appropriate hosted repository. With Docker, the pipeline pushes images to a Docker hosted registry, while image pulls from external registries can be served through a Docker proxy. Appropriate endpoints, TLS, ports, and login permissions must be configured for the Docker client.

### 2.2. Maven and npm Configuration Examples

Example `settings.xml` for Maven's **dependency download path** (URLs are illustrative):

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>nexus-public</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.org/repository/maven-public/</url>
    </mirror>
  </mirrors>
</settings>
~~~

For the **publish path**, `pom.xml` can declare:

~~~xml
<distributionManagement>
  <repository>
    <id>nexus-releases</id>
    <url>https://nexus.example.org/repository/maven-releases/</url>
  </repository>
  <snapshotRepository>
    <id>nexus-snapshots</id>
    <url>https://nexus.example.org/repository/maven-snapshots/</url>
  </snapshotRepository>
</distributionManagement>
~~~

The identifiers in `distributionManagement` must match the corresponding Maven authentication configuration when deploying. Do not embed passwords/tokens in `pom.xml` or commit credentials to Git; use CI secret mechanisms and least-privilege service accounts.

Example registry configuration to download npm packages through a group:

~~~ini
# .npmrc, illustrative registry URL only
registry=https://nexus.example.org/repository/npm-all/
~~~

When publishing an internal package, specify the hosted registry for the publish step (and supply credentials through a secure CI mechanism):

~~~bash
npm publish --registry=https://nexus.example.org/repository/npm-hosted/
~~~

The examples above illustrate **artifact distribution and publishing**. They do not by themselves guarantee that dependencies are compliant with security vulnerability or open-source license requirements.

### 2.3. What Does Nexus Repository Manage in Operations?

- **Access and permissions:** grant read/browse permissions to developers, artifact-add permissions to publishing accounts, and configuration admin permissions to the operations team; separate CI accounts from user accounts.
- **Availability and performance:** proxy/cache reduces direct load on upstreams; operations teams monitor upstream errors, blob storage capacity, response times, and backup/recovery needs.
- **Releases and consistency:** organize snapshot/release repositories and choose redeploy vs. non-redeploy policies according to artifact immutability requirements.
- **Retention and cleanup:** manage artifact age and count, avoiding deletion of referenced components; verify database/asset and blob storage cleanup according to the documentation for the version in use.
- **Provenance:** trace where a component was retrieved from or which pipeline published it; combine checksums, provenance, signatures, and logs/audits where supported.

Nexus Repository is the **storage and transit** layer of the software supply chain. To detect risks across an application's full set of dependencies and enforce policies throughout CI/CD, an appropriate analysis layer is needed.

## 3. Sonatype Lifecycle: Evaluating Components in Application Context

**Sonatype Lifecycle** focuses on **Software Composition Analysis (SCA)** and risk governance for third-party/open-source components used by an application. The primary working entity is an **application** identified in the policy system. Evaluation can be based on manifests, artifacts, and/or scan data provided by integrations, depending on the ecosystem and scan type.

A Lifecycle report helps engineering teams answer:

- Which dependencies does the application contain, including transitive dependencies within scan scope?
- Which components have known vulnerabilities, license issues, or violations of configured quality/policy criteria?
- Which application, team, and stage are affected by the risk?
- Which components should be upgraded, replaced, reviewed, or granted an exception waiver?

### 3.1. Stage-Based Policies

Lifecycle can apply different actions by stage, for example:

| Stage | Usage Context | Question to Answer |
|---|---|---|
| **Develop** | IDE/builds during development | Which dependencies should developers be warned about early? |
| **Source** | Source control integration | Does a commit or main branch introduce new risks? |
| **Build** | Maven/Gradle/npm or CI scanner | Does the application build violate policy severely enough to block? |
| **Stage Release / Release** | Pre-release verification | Is the application release candidate eligible to pass the quality gate? |
| **Operate** | Evaluation/monitoring of running applications | How do newly disclosed risks affect already-released applications? |
| **Proxy** | Repository Firewall channel | Should a new component coming through a proxy be admitted? |

The main actions are **No Action**, **Warn**, and **Fail**. For Lifecycle, whether `Fail` actually causes a pipeline to fail depends on whether the scanner/plugin/CI is integrated and configured to enforce that decision. A report containing violations **does not automatically mean** Jenkins/GitLab CI will stop if the enforcement gate is not configured.

Example organizational policy (illustrative only; tune according to risk appetite):

~~~text
Policy: Block components exceeding critical security risk threshold
  Develop: Warn       # warn developers early
  Build:   Fail       # fail CI pipeline if integration enforces action
  Release: Fail       # do not release non-compliant applications
~~~

Waiver/exception governance must have an approver, justification, scope, and review expiration date. Granting an exception **does not patch the vulnerability** in the component.

### 3.2. Where Does Lifecycle Fit in CI/CD?

For a Java application using Maven, the conceptual flow is:

1. The pipeline checks out source code and resolves dependencies through Nexus Repository (group/proxy).
2. Maven builds, runs tests, and produces artifacts.
3. The Lifecycle integration scans/evaluates the application with an **application ID** and the `build` stage.
4. CI reads the policy result and stops or proceeds according to enforcement configuration.
5. If compliant, the pipeline publishes the artifact to Nexus **hosted**; CD deploys the verified artifact.

Example pipeline structure at the **pseudocode** level (step names are not directly executable CLI commands):

~~~yaml
stages:
  - resolve_dependencies_from_nexus
  - build_and_test
  - evaluate_application_with_sonatype_lifecycle:
      application_id: payments-service
      policy_stage: build
      fail_pipeline_on_policy_fail: true
  - publish_artifact_to_nexus_hosted
~~~

In the npm ecosystem, it works similarly: `npm ci` fetches packages through Nexus; the Lifecycle check evaluates the application's dependency set via a supported integration method; `npm publish` or packaging runs only after the appropriate control gate. With Docker, Lifecycle provides ways to evaluate applications/containers according to licensed integration features; do not assume from a successful image push to a registry that every component inside the image has been scanned and approved.

### 3.3. How Lifecycle Differs from a "One-Off" Vulnerability Scanner

Lifecycle ties results to **applications, organizations, stages, and policies**, using that data to support remediation across development and release workflows. When a new vulnerability is disclosed for a dependency already present in an application, continuous monitoring (when licensed and configured) can re-evaluate previous snapshots. To detect newly added/removed dependencies or changes in application components, a **new scan** is still required; re-evaluating an old report alone cannot discover new source code or dependencies.

## 4. Repository Firewall: Protection as Dependencies Enter the Proxy

**Sonatype Repository Firewall** applies risk intelligence and policies to **evaluate components requested through proxy repositories**. When a new dependency from upstream violates a policy with a `Fail` action at the **Proxy** stage, Firewall can **quarantine** that component before it becomes available for downloads through the proxy.

In a self-hosted model, Firewall is delivered by the evaluation/policy component associated with **Sonatype IQ Server** and integrated with the repository manager; in a cloud model, service deployment differs. Firewall currently supports appropriate integrations with Nexus Repository and certain JFrog Artifactory configurations. Specific package format support, Docker support, and protection mechanisms must be verified against **edition, version, license, and repository type**.

### 4.1. Example: An npm Package Not Yet in Cache

Suppose the development team runs `npm ci`, and the dependency tree contains a hypothetical package `example-risky-lib@2.0.0`:

1. The npm client sends a request through `npm-all`, and Nexus routes it to `npm-proxy`.
2. Because this is a **newly requested** component, the Firewall integration evaluates it against repository/Proxy policies.
3. A component violating a policy with action `Fail` at stage `Proxy` is quarantined.
4. The npm client cannot download the component through that proxy; logs may show an HTTP error and/or a link to the quarantine report depending on the client/format.
5. The responsible team reviews the risk details, selects a safer version, or considers a **scoped, time-bound waiver**, then re-evaluates to confirm status.

~~~mermaid
flowchart LR
    U["Public Registry"] --> P["Nexus proxy"]
    F["Repository Firewall / IQ"] -. "evaluate policy at Proxy stage" .-> P
    P --> Q{"Violates Fail policy?"}
    Q -->|Yes| X["Quarantine: deny download"]
    Q -->|No| C["Cache / serve package"]
    C --> D["Developer or CI"]
    X --> R["Security team reviews, changes version or grants waiver"]
~~~

**Note on reading the diagram:** Firewall is a **capability integrated** into the proxy path, not necessarily a separate registry server placed physically between upstream and Nexus. The diagram illustrates the **policy decision** point, not physical deployment topology.

### 4.2. Quarantine Does Not Mean All Existing Cached Versions Are Blocked

A critical operational limitation: **Repository Firewall does not automatically quarantine components already present in a proxy repository simply because the feature was just enabled**. Those components can be **audited**, but quarantine primarily applies to **newly requested components**. If a component is deleted from cache and requested again, the new request can be subject to quarantine under current policies.

Consequences:

- Do not use Firewall as proof that **all artifacts currently stored in Nexus are safe**.
- To govern dependencies already existing in applications, integrate **Lifecycle** with CI/CD and application governance workflows.
- Once Firewall is enabled, review audit reports, policies, and protected proxy scope, and test behavior for each package ecosystem.
- When the proxy cannot reach the evaluation service, quarantine policies can affect downloads of new components ("fail-closed" behavior while quarantine is active). Therefore, monitor IQ/Firewall connectivity, availability, and incident procedures.

### 4.3. Ingress Policy vs. Application Gate

| Scenario | Firewall | Lifecycle |
|---|---|---|
| Developer first requests a high-risk package through the npm proxy | Can quarantine immediately at `Proxy` if policy applies | Can also alert when the dependency appears in a scanned application |
| Old package already in cache before Firewall was enabled | Can audit; **does not retroactively quarantine by default** | Detects and evaluates when scanning applications containing that package |
| Application uses many libraries and needs risk reporting per application | Does not replace application reporting | This is its primary scope |
| Pipeline must stop when application security policy is violated | May indirectly fail a build because a dependency cannot be downloaded | Can explicitly block at `Build`/`Release` stage when CI is configured |
| Image built by the team and pushed to Docker hosted | Controlling **Docker proxy ingress** is a separate case; do not assume Firewall scanned a newly pushed internal image | Evaluates applications/containers through the appropriate workflow |

## 5. Combining All Three Layers in a CI/CD Architecture

A typical architecture:

~~~mermaid
flowchart TB
    EXT["Upstream: Maven Central / npm / container registry"] --> PROXY["Nexus proxy repositories"]
    FW["Repository Firewall / IQ Server"] -. "policy and quarantine on proxy ingress" .-> PROXY
    H["Nexus hosted: internal libraries and artifacts"] --> GROUP["Nexus group (if format supports)"]
    PROXY --> GROUP
    GROUP --> CI["Dev / CI resolve dependencies"]
    CI --> BUILD["Build + Test"]
    BUILD --> LC["Sonatype Lifecycle: evaluate application"]
    LC --> DEC{"Policy gate passed?"}
    DEC -->|Pass| PUBLISH["Publish artifact -> Nexus hosted"]
    DEC -->|Fail| FIX["Fix dependency or handle exception"]
    PUBLISH --> CD["CD: deploy selected artifact"]
~~~

The **publish** path can use a separate hosted repository outside the group, as shown in the diagram. The fact that Lifecycle shares the policy platform/IQ Server with Firewall **does not mean** these two capabilities are the same product or covered by the same license.

### 5.1. Practical Implementation Sequence

1. **Standardize Nexus Repository first:** define repository formats, hosted/proxy/group, approved upstreams, URLs for dev/CI, cache strategy, permissions, and backup/restore plans.
2. **Separate resolve from publish:** developers and build jobs get read access to groups; dedicated release jobs get write access to hosted repositories. Avoid granting broad publish permissions.
3. **Integrate Firewall on proxies requiring protection:** verify feature entitlement, connect IQ/Firewall, select protected repositories, and configure appropriate Proxy policies before turning on quarantine.
4. **Integrate Lifecycle per application:** assign application IDs, configure policies/stages, run trial scans/reports, and then enable enforcement on pipelines equipped to handle violations.
5. **Establish an exception workflow:** define who approves waivers, expiration periods, justifications, tracking, and dependency replacement plans; retain evidence for audits.
6. **Monitor all three layers:** login/repository errors in Nexus, quarantined requests in Firewall, and application violations in Lifecycle; classify issues by layer to avoid misdirected troubleshooting.

### 5.2. Choosing Products by Requirement

| Requirement | Primary Capability | Rationale |
|---|---|---|
| Cache Maven Central/npm registry for more stable builds | Nexus Repository **proxy** | Reduces direct upstream calls and provides an internal endpoint |
| Distribute internal JARs or private npm packages | Nexus Repository **hosted** | Enables publishing, permissions, and version organization |
| Single Maven URL for internal and public packages | Nexus Repository **group** | Aggregates download sources in configured member order |
| Prevent new dangerous packages from entering via proxy | Repository Firewall | Makes decisions at ingress and quarantines per Proxy policy |
| Report application vulnerabilities/licenses before release | Sonatype Lifecycle | Analyzes in application, stage, and policy context |
| Stop builds when an application component violates policy | Lifecycle + CI/CD integration | Policy gate designed for applications |
| Many old packages already in cache and need risk control | Lifecycle for applications + repository audit | Firewall does not replace retroactive application-level checks |

## 6. Operations and Troubleshooting: Finding the Responsible Layer

Common symptoms have very different root causes, even when developers only see the same generic symptom of a **failed build**.

| Symptom | First Check | Resolution Path |
|---|---|---|
| Maven/npm receives `401` or `403` when reading a package | Credentials, realm, Nexus role/privilege, **and** Firewall/quarantine dashboard | Distinguish permission errors from policy blocks; read logs/request IDs before changing permissions |
| Maven reports artifact not found | Group/proxy URL, member order, version, upstream connectivity, cache, and negative cache | Check package coordinates, path from client to repository, and upstream |
| New component download rejected even though upstream exists | Firewall dashboard and `Fail` action at `Proxy` stage | Review violation; try another version; request a controlled waiver if necessary |
| Maven build/test completes but CI fails at security check step | Lifecycle application ID, stage, report, and policy action | Identify offending dependency; update version or process waiver per workflow |
| Docker pull fails | Registry endpoint/TLS/port, authentication, proxy cache, Firewall compatibility by version/format | Separate registry connectivity errors from quarantine/policy blocks |
| Artifact publish fails | Hosted target, deploy permissions, existing version, redeploy policy | Fix publish configuration or version instead of granting excessive read/write access |
| Nexus storage grows rapidly | Retention/cleanup tasks, blob store, snapshots, and artifact retention policies | Identify still-needed artifacts before deletion; verify backup and restore procedures |

**Example error-chain analysis:**

- **Error A:** `npm ci` fails to download a new dependency, and the Firewall screen shows `Proxy Failing` → start with policy/quarantine rather than trying to fix it by granting more Nexus permissions.
- **Error B:** `npm ci` completes, then the job is blocked at the Sonatype Lifecycle stage → the dependency was downloaded successfully, but the **application** failed policy at the `Build` stage.
- **Error C:** The artifact is valid, but CI cannot `mvn deploy` to `maven-releases` → focus on credentials, write permissions, the hosted path, and version rules in Nexus.

## 7. Limitations to Keep in Mind When Designing Security

1. **Having Nexus Repository does not automatically give you full SCA.** A repository can manage and distribute artifacts properly without evaluating risks across an entire application.
2. **Having Firewall does not guarantee everything in cache is blocked under current policies.** Pre-existing components are handled differently from components requested for the first time.
3. **Having Lifecycle does not automatically block builds.** You must bind the right application/stage, enable integration, and verify CI enforces the `Fail` action.
4. **Security products do not replace access control, backups, TLS, secrets, and retention.** These remain core repository and pipeline operational responsibilities.
5. **Support scope varies by format, version, and license.** In particular, verify Firewall capabilities for Docker/OCI and the running Nexus edition; do not extrapolate from Maven/npm to every registry type.
6. **A waiver is controlled risk acceptance, not a patch.** Prefer safer dependencies/versions; for mandatory exceptions, record the justification, owner, and review deadline.

### Self-Check Questions

1. If you want a single URL for a Maven application to retrieve both internal libraries and artifacts from Maven Central, which repository type do you create? **Group**, containing the appropriate hosted and proxy repositories.
2. If the security team wants to block new dependencies from the npm registry before developers download them, where should enforcement be placed? **Repository Firewall** on the proxy, with an appropriate policy action at the **Proxy** stage.
3. A library cached 6 months ago was just found to have a CVE. Does Firewall automatically quarantine it immediately? **No**; you need auditing and application evaluation via **Lifecycle** along with supplemental controls.
4. Why does a pipeline still publish a JAR even though the Lifecycle report shows violations? The stage/action may not be configured as a blocking gate, or CI may not be enforcing the `Fail` result.
5. If you need to store organization-built Docker images for deployment, what is the core component? A **Docker hosted repository** in Nexus, paired with appropriate security controls and image evaluation.

## Official References

- [Sonatype Platform Overview](https://help.sonatype.com/en/sonatype-product-overview.html) — roles of the products.
- [Nexus Repository: Repository Types](https://help.sonatype.com/en/repository-types.html) — hosted, proxy, and group.
- [Nexus Repository: Editions and Feature Availability](https://help.sonatype.com/en/nexus-repository-tiers-and-feature-availability.html) — capabilities by edition.
- [Sonatype Lifecycle: Policy Concepts](https://help.sonatype.com/en/policy-concepts.html) and [Policy Actions](https://help.sonatype.com/en/policy-actions.html) — stages and enforcement.
- [Sonatype Repository Firewall](https://help.sonatype.com/en/repository-firewall.html), [Firewall Quarantine](https://help.sonatype.com/en/firewall-quarantine.html) — protection scope, audit, quarantine, and limitations.
- [Firewall for Docker](https://help.sonatype.com/en/firewall-for-docker.html) — prerequisites and image protection capabilities via proxy.

*All URLs, repository identifiers, applications, and policies in the examples are illustrative. When implementing, always verify documentation matching your actual system version and edition.*
