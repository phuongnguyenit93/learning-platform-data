# Dependency change monitoring

## Objectives

In an evolving system, the attack surface changes whenever a team adds, upgrades, removes, or replaces a dependency. A new library may pull in numerous transitive packages; an updated version may introduce install scripts, access permissions, or network connections; a new SaaS service may receive sensitive data; a new infrastructure module may open ports or create broadly privileged identities. Point-in-time vulnerability checks alone miss changes that introduce new attack paths.

This lesson guides the design of dependency change monitoring to detect new components, new versions, new supply sources, new dependency relationships, and changes in how components are used. The results should help teams answer: which component changed, where the change appeared, who is accountable, how it expands the attack surface, what evidence confirms the change, and what priority level applies.

After this lesson, learners will be able to:

- Define dependency monitoring scope across source code, builds, runtime, infrastructure, and external services.
- Collect comparable baselines and detect both direct and transitive changes.
- Combine version, provenance, vulnerability, reachability, and execution-privilege data to assess risk.
- Design alerts, policy gates, and auditable change-handling workflows.
- Measure coverage, detection latency, and remediation quality.

## 1. Dependencies as part of the attack surface

A dependency is any component or service an application relies on to compile, test, deploy, or operate. Scope extends beyond libraries declared directly in manifests. It also includes transitive dependencies, runtime packages, base images, OS packages within images, compilers, build tools, plugins, CI actions, Infrastructure as Code modules, providers, extensions, agents, partner APIs, and services invoked over the network.

Each dependency establishes one or more trust relationships. A component's code may execute inside the application process, execute within the pipeline, execute during installation, or run remotely through a third-party-managed service. A component may also receive data, hold secrets, open connections, provision cloud resources, or influence release pipelines. Thus, dependency changes can alter:

| Aspect | Example change | Potential impact |
|---|---|---|
| Component identity | Adding a new package or changing vendor | Introduces another trusted party |
| Version | Upgrade or downgrade | Introduces new code, new bugs, or security patches |
| Dependency graph | One package pulls in transitive packages | Expands component count and supply chain |
| Distribution source | Changing registry, repository, or download URL | Alters integrity verification points |
| Install/build behavior | Adding lifecycle scripts, plugins, or actions | External code can execute in build environments |
| Permissions and connectivity | Adding cloud permissions, sockets, or endpoints | Expands access capabilities and lateral movement paths |
| Data and operations | Switching to a new API or SaaS | Creates new data flows and trust boundaries |

Monitoring dependencies must therefore tie changes to assets, environments, data flows, and owners. A flat list of package names is insufficient to determine exposure.

## 2. Defining scope and data sources

Before configuring alerts, determine which dependencies fall under management scope. Start with critical systems and release paths, then expand to all repositories, images, and runtime environments. Each component category has corresponding data sources:

| Scope | Observation sources to collect |
|---|---|
| Application source code | Manifests, lockfiles, commits, pull requests, and build configs |
| Transitive components | Dependency resolution graphs and build-time SBOMs |
| Containers and VMs | Image digests, package inventories, base images, and patch lists |
| Toolchains and CI/CD | Runner versions, actions, plugins, compilers, build tools, and scripts |
| Infrastructure | IaC modules, providers, referenced images, policies, and config changes |
| Runtime | Actually loaded packages, processes, modules, agents, and network connections |
| External services | SaaS/API catalogs, vendors, endpoints, data types, and integration permissions |

Not every system provides complete data across all sources. Clearly document observable sources, update frequencies, reliability, and gaps. For example, manifests express declared intent rather than exact packaged components; build SBOMs reflect artifacts at creation time without proving they remain running; runtime inventories confirm usage yet often lack business rationale. Combining sources reduces blind spots.

Each dependency record should include at least:

- Stable identifier: normalized name, ecosystem, namespace, and version.
- Provenance: registry/repository, URL or vendor, and digest or checksum where available.
- Relationship: direct or transitive dependency, parent component, and dependency path.
- Usage location: repository, service, artifact, environment, and deployed version.
- Owner: accountable team, approver, and escalation channel.
- Context: function, processed data, permissions, network exposure, and external reachability.
- Evidence: collection timestamp, tool/tool version, commit, or artifact digest.

Normalize names and versions prior to comparison. The same component may appear under varying spellings or package coordinates. For ecosystems with checksums, digests, or immutable version identifiers, store them to distinguish two artifacts sharing a version label with different contents.

## 3. Establishing baselines and detecting changes

A baseline is a reproducible snapshot of dependencies at a defined point in time. A useful baseline must tie to a specific commit, build, artifact, or environment; record the timestamp; and retain dependency relationships. Do not store only flat lists, as they hide which parent pulled in which transitive package.

The tracking workflow typically has four steps:

1. **Collect:** parse manifests and lockfiles, generate SBOMs, gather image inventories, IaC configs, and external integration catalogs.
2. **Normalize:** convert data into a unified format, deduplicate records, standardize package coordinates, and preserve evidence sources.
3. **Compare:** diff the prior baseline against the new state per artifact, environment, and commit.
4. **Classify:** tag additions, removals, upgrades, downgrades, source changes, digest changes, transitive graph shifts, or usage changes.

A diff should pinpoint changes and impact paths. Example:

```text
Service: billing-api
Artifact: billing-api:build-1842
Commit: 7f2a91c

ADDED      acme/http-client 4.2.0
ADDED      acme/retry-core 1.8.1       (transitive via acme/http-client)
UPGRADED   acme/json-parser 2.4.1 -> 2.6.0
SOURCE     registry.internal -> registry.partner.example
```

This output shows the change is not just a simple upgrade. A new transitive dependency appeared and the distribution source changed. The team must verify the reason for the registry switch, publisher, signatures or provenance, and the permissions available to the new components.

Monitoring should combine event-driven and scheduled checks. Events from commits, pull requests, builds, deployments, or config changes enable rapid detection. Scheduled scans catch drift from out-of-pipeline changes, manually installed dependencies, or delayed data feeds. Cadence should match system criticality and rate of change; Internet-facing assets or those processing sensitive data typically need shorter cycles.

## 4. Detecting security-significant changes

Not all changes carry equal risk. Monitoring should detect at least these situations:

- New components lacking an owner, approval, or originating from untrusted sources.
- New transitive dependencies substantially increasing package counts, adding poorly maintained libraries, or creating opaque dependency paths.
- Versions with security advisories, indicators of compromise, anomalous behavior, or vendor recalls.
- Packages changing maintainers, namespaces, registries, repositories, or release signatures.
- Components introducing new install/build scripts, new permissions, or unexpected network connection requirements.
- Changes to base images, runners, plugins, or CI actions capable of executing code in environments holding tokens or secrets.
- New external services receiving data or granted resource access permissions.
- Dependencies removed from manifests yet persisting in artifacts or runtime, indicating drift or desynchronized deployment workflows.

Detection can combine manifest/lockfile analysis, SBOM diffs, SCA, signature and provenance verification, package malware scanning, permission config checks, runtime connection analysis, and vendor catalog reconciliation. Tools must record evidence types and assessment timestamps. A "nothing found" result is meaningful only within the scope observed by the tool.

## 5. Contextual risk assessment

Ranking solely by CVSS scores or vulnerability counts can misprioritize work. A dependency with a critical vulnerability not loaded in an execution path may be less urgent than a new component executing scripts inside a pipeline holding release credentials. Conversely, a dependency with no known CVEs must not be treated as unconditionally safe: it may come from a hijacked source, exhibit malicious behavior, or open new data flows.

Evaluate each change across dimensions:

| Assessment dimension | Questions to answer |
|---|---|
| Exposure level | Is the component in an Internet-facing service, pipeline, or internal network? |
| Reachability/usage | Is the affected code loaded or is the functional path reachable? |
| Execution privilege | Does the component run with user, service, build, or administrative privileges? |
| Data | Which sensitive data can the component read, modify, or transmit? |
| Provenance | Are the vendor, registry, signatures, provenance, and digests verified? |
| Exploitability | Are advisories, public exploits, active exploitation, or intrusion alerts present? |
| Blast radius | How many services, artifacts, environments, and release paths are affected? |
| Recoverability | Are safe versions, patches, mitigations, and rollback paths available? |

Internal priority tiers such as Critical, High, Medium, and Low may be used, provided criteria are clearly defined. For example, a new unverified-provenance component executing in a release-privileged pipeline should be blocked or isolated for verification. A patch update for a dependency actively used in a public service may be prioritized for rapid rollout after testing. Documentation or dev-only dependency changes absent from runtime artifacts can follow normal schedules.

Any decision to lower priority requires rationale, evidence, an approver, and a review deadline. Unreachability of vulnerable code reduces risk only within the current context; when architecture, configuration, or functionality changes, that conclusion must be re-evaluated.

## 6. Designing monitoring and control flows

A monitoring architecture can be implemented along this flow:

```mermaid
flowchart TD
    A[Manifest, lockfile, IaC, image, runtime, SaaS] --> B[Collect and generate SBOM]
    B --> C[Normalize and store baseline]
    C --> D[Compare changes]
    D --> E[Enrich: advisory, provenance, permissions, data, exposure]
    E --> F[Contextual risk assessment]
    F --> G{Policy}
    G -->|Accept| H[Record and monitor]
    G -->|Needs approval| I[Exception workflow]
    G -->|Block or urgent action| J[Block build/deploy or isolate]
    H --> K[Dashboard and audit trail]
    I --> K
    J --> L[Remediate, verify, rollback if needed]
    L --> K
```

Place checks at multiple lifecycle stages:

- **At code change:** pull requests display dependency diffs, sources, advisories, and dependency graph impacts. Proposers explain why additions or upgrades are needed.
- **At build:** generate SBOMs bound to artifact digests; verify sources and signatures; enforce policies before publishing artifacts.
- **Before deploy:** compare the SBOM of the artifact being deployed against the approved state; re-evaluate advisories and active exceptions.
- **At runtime:** observe actual packages, image drift, new connections, and permission changes. Route events to the right service owner.
- **On schedule:** rescan SBOMs and inventories when new advisories emerge, registries update, or vendor catalogs change.

Policies must distinguish environments and dependency types. For example, require mandatory provenance verification for components running in release pipelines, require extra review when a package adds new install scripts, or block artifacts containing recalled versions. Policy gates should provide clear explanatory messages, remediation owners, and fix guidance so teams do not try to bypass checks.

## 7. Alert handling and exception management

An actionable alert must provide sufficient context for recipients: dependency and version; before/after change; affected services and artifacts; dependency path; distribution source; detection evidence; risk level; owner; remediation deadline; and links to relevant advisories or internal records.

Recommended handling workflow:

1. **Confirm:** verify whether the alert reflects an actual artifact or runtime state; check for missing or duplicate source data.
2. **Scope:** query all repositories, images, services, and environments sharing the same component or digest.
3. **Assess:** examine reachability, permissions, data, exposure, exploits, and provenance.
4. **Decide:** upgrade, replace, remove, pin version, isolate, block release, or grant controlled temporary acceptance.
5. **Verify:** rebuild, generate a new SBOM, inspect artifacts/runtime, and confirm the attack path is eliminated or mitigated.
6. **Close alert:** preserve evidence, actor, timestamp, new commit/artifact, and verification results.

When immediate remediation is not possible, exceptions must document component, service, and environment scope; rationale; compensating controls; authorized approver; expiration date; and revocation conditions. Never issue blanket exceptions across all repositories or versions. Systems should send reminders before expiration and automatically reopen findings if dependencies, exposure, or advisories change.

If dependency compromise is suspected, treat it as a supply chain incident: halt releases of affected artifacts, identify versions and digests, trace where it was installed or executed, revoke potentially exposed secrets, inspect build/runtime logs, replace the component from a trusted source, and preserve evidence. Simply removing the package from a manifest is insufficient if old artifacts are still running or build caches still hold the dangerous component.

## 8. Practical example: new library pulls in a transitive dependency

A team updates an HTTP client to fix a timeout bug. The pull request modifies the lockfile and adds a previously unseen retry package. Monitoring generates a new SBOM, compares it against the baseline, and detects:

- The HTTP client bumped its version and switched distribution source from the baseline.
- The new retry package is a transitive dependency containing an install script.
- The retry package requires connecting to a configuration-fetching endpoint.
- The billing service runs in an environment with access to payment provider credentials.

The system should not immediately conclude the retry package is malicious. The alert should prompt the team to verify registry, checksum/digest, maintainer, script code, and why the new endpoint is needed. The assignee inspects the dependency graph, runs a test build in an isolated least-privilege environment, verifies actual connections, and assesses whether the package can access secrets. If provenance cannot be verified, policy blocks the artifact. If legitimate, the team records the source, pins the version, verifies provenance, updates the baseline, and deploys after testing.

This example demonstrates the value of combining diffs, permission context, and network flows. Pure CVE scanning might miss the new risk because the component has no advisory yet.

## 9. Operational metrics and evidence

Track effectiveness with metrics that have clear denominators:

| Metric | Interpretation |
|---|---|
| Inventory coverage | Percentage of critical repositories, artifacts, and services with current inventories |
| SBOM coverage | Percentage of released artifacts having an SBOM bound to a digest |
| Change detection latency | Time from when a dependency changes to when the system records it |
| Triage latency | Time from alert to owner assignment and prioritization |
| Remediation time | Time from risk confirmation to verified safe artifact/runtime |
| Actionable alert rate | Percentage of alerts confirmed as requiring action after triage |
| Overdue exceptions | Count and percentage of expired exceptions not closed or validly renewed |
| Unexplained drift | Number of dependencies/runtime components mismatched against approved baselines |

Do not game metrics by suppressing alert counts or inflating ticket closure rates. Sample closed alerts, dismissed alerts, and unowned components to uncover blind spots. Retain baselines, SBOMs, diffs, provenance verification results, approval decisions, remediation tickets, and verification outcomes so decisions can be reconstructed later.

## 10. Common design mistakes

- **Monitoring only direct dependencies:** misses transitive packages, plugins, and components introduced via images or pipelines. Monitor full graphs and actual artifacts.
- **Scanning only at pull requests:** misses new advisories, out-of-pipeline changes, and runtime drift. Combine event-driven and scheduled scans.
- **Using name and version as the sole identifier:** can confuse artifacts with differing contents or sources. Store ecosystem, namespace, source, and digest where available.
- **Treating SBOMs as runtime proof:** SBOMs reflect built artifacts, not necessarily what is running. Reconcile with deployment and runtime inventories.
- **Assessing solely by CVEs:** ignores hijacked sources, install scripts, build privileges, and new data flows. Combine diverse evidence types.
- **Alerts without owners:** prevents findings from driving action. Bind dependencies to service owners and on-call processes.
- **Non-expiring exceptions:** turns temporary acceptance into permanent configuration. Set expiration dates and re-evaluate when context changes.
- **Removing only from manifests:** old artifacts, caches, or running instances may still contain the dependency. Verify the entire deployment pipeline.

## 11. Implementation checklist

- [ ] List repositories, artifacts, images, pipelines, IaC, runtime, and external services in scope.
- [ ] Assign owners to services and critical dependencies.
- [ ] Establish baselines with versions, sources, dependency relationships, and timestamped evidence.
- [ ] Generate SBOMs for artifacts and store alongside digests.
- [ ] Set up diffs for additions, removals, upgrades, downgrades, source changes, digest changes, and transitive dependency shifts.
- [ ] Combine advisories, provenance, signatures, permissions, exposure, data, and reachability.
- [ ] Define policies for new components, unverified sources, and recalled versions.
- [ ] Integrate checks across pull requests, builds, deployments, and runtime.
- [ ] Establish triage, SLAs, expiring exceptions, and compromise response workflows.
- [ ] Perform periodic drift checks and measure coverage, detection latency, and remediation time.

## Conclusion

Dependency change monitoring maintains continuous visibility into what systems trust. When baselines bind to artifacts, changes are diffed across dependency graphs, risk is assessed by permissions and data flows, and alerts route to concrete owners, teams can catch new attack paths early and control them before production. The quality of this practice depends on inventory completeness, evidence authenticity, and post-remediation verification.
