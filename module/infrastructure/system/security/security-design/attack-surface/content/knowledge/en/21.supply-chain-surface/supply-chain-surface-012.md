# Typosquatting

Typosquatting is the act of registering or publishing a domain name, package, repository, artifact, or account with a name closely resembling a legitimate name so that users or systems select the wrong one. In the software supply chain, an attacker can name a package similarly to a popular dependency, create a repository resembling an official project, register a domain impersonating a tool download site, or publish a container image with a name easily confused with a trusted image. When a developer mistypes a name, copies the wrong install command, or a resolver selects the wrong source, the attacker's code can be downloaded and executed in development or build environments.

Typosquatting exploits name similarity and selection habits without necessarily compromising the legitimate package. It can occur across package registries, domains, Git repositories, container registries, CI actions, plugins, extensions, IaC modules, and documentation guides. A counterfeit package may contain malicious code from the outset, or initially appear benign and be updated later once users adopt it.

The goal is to reduce mistaken selection, verify identities and release sources, control registries/namespaces, detect lookalike names, protect credentials, and rapidly handle suspicious dependencies. The inventory should link canonical names, namespaces, official registries/domains, owners, maintainers, consumers, versions, integrity, provenance, and verification evidence.

## 1. What is typosquatting?

Typosquatting is a technique of creating an identifier closely resembling a legitimate identifier to attract misdirected traffic or installations. Differences can be tiny: missing/extra characters, transposed positions, letter-to-number substitutions, added hyphens, changed suffixes, added familiar words, or visually identical Unicode characters.

In the supply chain, targeted identifiers can include:

- Package or module names on registries.
- Organization, scope, or namespace names.
- Domains hosting tools, documentation, or package downloads.
- Git repositories, release pages, or maintainer accounts.
- Container images, Helm charts, or artifacts.
- CI actions, build plugins, IDE extensions, or editor packages.
- Terraform/provider modules, scripts, or binaries.

The danger is that a counterfeit package can be installed via a syntactically valid command. Build tools cannot tell whether the user intended the official package or a lookalike name if configurations do not verify sources and identities.

## 2. Typosquatting in the supply-chain attack surface

Typosquatting creates an entry point at the dependency selection or tool download step:

| Surface | Example scenario | Potential impact |
|---|---|---|
| Package registry | Package name closely resembles a popular library | Malicious code executes during install/build |
| Scope/namespace | Organization or scope name closely resembles legitimate one | Dependencies fetched from counterfeit publisher |
| Domain | Tool download page has a minor typo | Developers download counterfeit binaries |
| Git repository | Cloned repository has name similar to upstream | Accidentally clones/forks wrong source code |
| Container registry | Image name/tag resembles standard image | Runtime runs counterfeit image |
| CI action/plugin | Action or extension has similar name | Code executes with workflow tokens |
| IaC module | Module resembles a reviewed module | Deploys malicious resources or policies |
| Documentation/commands | Install command in fake guide | Developers manually add malicious dependency |

A dependency can travel from a typo in documentation into package manifests, lockfiles, CI builds, artifacts, and production. Therefore, monitor both initial selection and subsequent updates.

## 3. Distinguishing typosquatting from related techniques

These techniques can combine but are not synonymous:

| Technique | How it works | Key distinction |
|---|---|---|
| Typosquatting | Name closely resembles a legitimate name | Relies on typing errors or misrecognition |
| Combosquatting | Combines brand/package name with extra words | Spelling may be valid yet creates false association |
| Homograph attack | Uses visually similar characters, potentially Unicode | Difference lies in lookalike characters |
| Dependency confusion | Causes resolver to pick package from unintended source, often via name/version conflict | Does not require misspelled names |
| Brandjacking | Impersonates brand, organization, or maintainer | May use names, logos, domains, or accounts |
| Repo/package takeover | Hijacks legitimate account or namespace | Uses real identifier while publishing rights are compromised |

Distinguishing them helps pick the right controls. Namespace allowlists and registry precedence mitigate dependency confusion; verifying publishers, canonical names, and domains mitigates typosquatting; MFA and publish permissions mitigate takeovers. A single incident can involve multiple techniques simultaneously.

## 4. Common name variation patterns

Fake names can be created via several transformations:

- **Omission:** dropping a character.
- **Insertion:** adding a character.
- **Substitution:** replacing a character with a similar one.
- **Transposition:** swapping two adjacent characters.
- **Duplication:** repeating a character.
- **Separator variation:** adding/removing hyphens, underscores, or dots.
- **Prefix/suffix variation:** adding words such as `official`, `secure`, `dev`, `cli`, or `api`.
- **Homoglyph:** using Unicode characters visually resembling Latin letters.
- **TLD variation:** using a different domain suffix that implies affiliation.

Not every variant is malicious. A project may legitimately use different names between its package and repository; ecosystems also have their own normalization rules. Combine name similarity with publisher, source, timing, behavior, and ownership relationships.

## 5. Package typosquatting

Package typosquatting typically targets popular dependency names or internal package names not yet registered on public registries. Attackers create lookalike packages and wait for developers or resolvers to pick the wrong one.

Review:

- Does the dependency name match the approved package exactly?
- Is the package in the official namespace/scope?
- Are publishers and maintainers linked to the original project?
- Does the repository/source URL match upstream?
- Are release history, versions, and publish timestamps reasonable?
- Does the package have unusual lifecycle scripts, binaries, or network behavior?
- Does the package request unexpected permissions or dependencies?
- Did a similar package suddenly appear with rapidly spiking downloads?

Never test-install suspicious packages on developer machines or runners holding credentials. Analyze in a sandbox without secrets and with restricted networking.

## 6. Domain typosquatting and tool download pages

Fake domains can impersonate homepages, documentation, package registries, source hosts, or binary download pages. Developers may copy install commands from those sites, log in with corporate accounts, or download files signed with a valid certificate belonging to the fake domain.

Controls:

- Maintain a list of official domains for toolchains and registries.
- Bookmark or use internal portals instead of searching repeatedly each time.
- Inspect the full hostname, not merely logos and UI.
- Verify binary checksums/signatures via independent channels.
- Monitor lookalike domains and newly issued certificates for similar domains.
- Protect official domains with MFA, registrar locks, and DNS change controls.
- Use DNS filtering or secure web gateways per policy.
- Alert when browsers/CI access new domains during tool download flows.

HTTPS only verifies a connection to the domain named in the certificate; it does not prove that domain belongs to the official vendor the organization intended to reach.

## 7. Unicode homoglyphs and canonicalization

Some Unicode characters visually resemble Latin characters. For instance, Latin `a` and characters from other scripts can look nearly identical in standard fonts. Internationalized domains are represented via IDNA/Punycode; package registries enforce their own naming acceptance and normalization rules.

Review:

- Display both original names and canonical/ASCII forms where appropriate.
- Check code points, script mixing, and confusable characters.
- Normalize Unicode per registry rules prior to comparison.
- Never blindly apply a single normalization algorithm across all package ecosystems.
- Alert on names mixing unusual writing systems.
- For domains, inspect ASCII/Punycode hostnames and certificate Subject/SANs.
- Preserve canonical package names in manifests and lockfiles.

Do not automatically block every name containing Unicode or non-ASCII characters; many ecosystems legitimately support them. Apply policies tailored to registries, namespaces, and asset types.

## 8. Package name normalization by ecosystem

Each registry has its own naming rules. Some ecosystems are case-insensitive; some normalize dots, underscores, or hyphens; some support scopes or namespaces.

Mitigations:

- Look up canonical names via the specific registry's API/documentation.
- Compare names after applying the exact normalization rules of that ecosystem.
- Preserve exact package identifiers in manifests and lockfiles.
- Avoid creating distinct internal aliases differing only by separators.
- Inspect scopes and registry sources simultaneously with names.
- Never rely on simple string comparisons to conclude two packages are identical.

For example, some Python registries normalize package names by treating runs of hyphens, underscores, and dots as equivalent in canonical project names. This rule must not be mechanically applied to npm, NuGet, Cargo, or other registries.

## 9. Typosquatting targeting internal packages

Internal package names can be easily confused if short, lacking namespaces, or existing only in private registries. Attackers can register similar names on public registries or exploit resolver configurations with unclear precedence.

Controls:

- Use organization-owned scopes/namespaces for internal packages.
- Protect namespaces on public registries if registration is possible.
- Declare dedicated registries for internal scopes.
- Prevent silent fallbacks from private registries to public registries.
- Use package allowlists for production builds.
- Monitor lookalike names resembling internal packages appearing on public registries.
- Review new dependencies and package names in pull requests.
- Maintain a catalog of canonical names, owners, and registry sources.

Do not rely solely on name prefixes like `internal-` if the resolver can still fetch packages from public registries. Source boundaries must be enforced via registry configuration and policies.

## 10. Repository, organization, and maintainer impersonation

Attackers can create repositories or maintainer accounts named similarly to official projects, then publish fake releases, issues, or installation guides. A repository with many stars or forks does not by itself prove ownership.

Review:

- Is the repository URL listed in the catalog of official sources?
- Does the organization owner match the website and package metadata?
- Do releases carry signatures/provenance or confirmations from known maintainers?
- Does the repository have a plausible commit and release history?
- Did a new maintainer appear abruptly?
- Does the README contain install commands or download links pointing to unfamiliar domains?
- Was the repository recently renamed, transferred, or changed ownership?

Verify across multiple independent channels such as official websites, package metadata, source hosting organizations, and release attestations. Never rely solely on a suspected repository's own README to validate itself.

## 11. Container images, Helm charts, and artifact names

Container images and charts can be chosen using names easily confused with official images. Tags can change over time; registry namespaces matter just as much as image names.

Controls:

- Use full registry hostnames and namespaces.
- Pin images by digest rather than relying solely on mutable tags.
- Maintain registry/repository allowlists for production workloads.
- Verify signatures and provenance against trust policies.
- Inspect publishers, source repositories, and build identities.
- Restrict pulls from public namespaces when approved internal mirrors exist.
- Check chart dependencies and image references in manifests.
- Log audits for image pulls, chart updates, and registry changes.

Do not assume an image named similarly to upstream was released by upstream. Namespaces, digests, signatures, and provenance are the evidence to verify.

## 12. CI action, plugin, and extension typosquatting

CI workflows can invoke actions, plugins, or extensions by name. A name closely resembling a popular action can cause the workflow to run external code with workflow tokens and runner privileges.

Review:

- Is the action/plugin source the official organization/repository?
- Is it pinned by immutable commit SHA or verified version?
- Do the marketplace publisher and source repository match?
- What tokens, workspaces, networks, or artifacts can the plugin access?
- Was a similarly named action created recently?
- Does the workflow use an ambiguous short name instead of a fully qualified source?
- Is there a policy to review workflow dependency changes?

Prefer fully qualified sources and immutable references where supported by the platform. Do not grant write tokens or broad secrets to jobs merely because an action has a familiar name.

## 13. IaC modules, providers, and downloaded scripts

Infrastructure-as-code modules, providers, charts, and install scripts can create or modify cloud resources. Names resembling official modules can cause operators to deploy unintended resources or policies.

Controls:

- Use full registry/provider sources and explicit version constraints.
- Pin provider/module versions and verify checksums/signatures if available.
- Review sources, maintainers, resource behaviors, and permissions.
- Check whether new modules alter IAM, networking, storage, or public exposure.
- Never execute install scripts from unverified domains.
- Use private module registries or controlled mirrors.
- Review lockfiles and provider checksums.
- Separate plan/review from apply steps holding production privileges.

Do not evaluate modules solely from READMEs and examples. Read actual resources/data sources, outputs, and dependencies to understand impact.

## 14. How attackers turn fake names into code execution

An attack chain typically follows these steps:

1. Select a widely used package, domain, action, or image.
2. Register a lookalike identifier or hijack a weakly protected namespace.
3. Publish plausible-looking content and optimize metadata for discovery.
4. Wait for a developer to mistype, copy a wrong command, or a resolver to pick an unintended source.
5. Install/build code executes in the user's or CI's context.
6. Harvest credentials, modify outputs, establish persistence, or alter artifacts.
7. Propagate results through subsequent packages, images, or releases.

Not every typosquatted package contains malware in its initial version. Some wait for sufficient downloads, change maintainers, or update after establishing trust.

## 15. Signs of suspicious packages or artifacts

Signals to examine:

- Name has high similarity to a critical dependency yet a different publisher.
- Package was created shortly before anomalous download spikes.
- Maintainer/repository URLs cannot be linked back to the original project.
- Sparse release history, abnormal version jumps, or unexplained major changes.
- Install scripts, binaries, or network destinations unrelated to functionality.
- Obfuscated source code or unexplained payloads.
- Dependency tree pulls in unnecessary packages.
- Package metadata copies another project's description/logo.
- Releases appear off-schedule or outside normal release channels.
- Integrity hashes, signatures, or provenance are missing or mismatched.

Do not draw conclusions from a single isolated signal. A new package can be legitimate; an inactive maintainer is not automatically malicious. Combine name, ownership, code, behavior, and provenance.

## 16. Name similarity analysis

Organizations can use lookalike detection tools to compare package/domain/repository names against catalogs of critical assets.

Methods:

- Exact match after ecosystem-specific canonicalization.
- Edit distance or Damerau-Levenshtein to detect insertions/omissions/transpositions.
- Token similarity to detect prefixes/suffixes or combosquatting.
- Unicode confusable detection and script-mixing analysis.
- Domain/TLD similarity and Punycode inspection.
- Namespace/owner relationships and registry sources.

Tune alert thresholds according to package criticality and name popularity. Short names can produce many legitimate similar matches; triage by publisher and source rather than automatically blocking every candidate.

## 17. Developer workflows and selection mistakes

Typosquatting frequently enters through everyday behaviors: searching packages, copying install commands, reading blogs, opening issues, or choosing marketplace actions.

Reducing errors:

- Maintain a catalog of approved dependencies and install commands.
- Use project templates with preconfigured registries/scopes.
- Use autocomplete from internal catalogs instead of uncontrolled web searches.
- Clearly display publishers, namespaces, and sources in developer tooling.
- Review dependency names alongside source URLs in pull requests.
- Guide developers to verify packages prior to first installation.
- Automatically alert when a new package resembles a critical package.
- Never copy commands from unverified comments, issues, or gists.

Reducing manual steps and making official sources easier to choose lowers the chance users must recall every exact naming detail.

## 18. Package allowlists and dependency policies

Allowlists restrict packages permitted in builds or runtimes. They can apply by namespace, registry, publisher, package name, version, or digest.

Design:

- Define approved packages for production builds.
- Specify exact package names and registry sources.
- Require reviews for new dependencies or namespace changes.
- Apply allowlists to sensitive packages and toolchains.
- Check dependency graphs, including transitive dependencies.
- Maintain exceptions with owners, justifications, and expiries.
- Automatically validate manifests/lockfiles in CI.
- Manage allowlists per application and trust boundary.

Allowlists require update mechanisms and emergency handling. Stale unmaintained lists can block security patches or force uncontrolled manual exceptions.

## 19. Registry configuration and source precedence

Package managers may read from multiple registries or repositories. If precedence order is unclear, the same package name can be fetched from an unintended source.

Review:

- What are the default registry and scoped registries?
- Can private packages fall back to public registries?
- Are Git URLs/archive URLs permitted?
- Does the resolver verify TLS and integrity?
- Are registry credentials scoped read-only?
- Who can modify registry or mirror configurations?
- Can build runners reach registries directly bypassing proxies?

For example, an npm scope configuration can direct internal packages to a private registry:

```ini
@example-org:registry=https://packages.example.invalid/npm/
always-auth=true
```

This is an illustrative example only. Scope names, registry URLs, authentication, and package manager configs must be replaced with organization-verified values. Never put real tokens into committed config files.

## 20. Namespace ownership and preventing mistaken registration

Organizations should proactively protect critical package names, scopes, domains, repository organizations, and artifact namespaces.

Mitigations:

- Register/protect official namespaces on required registries.
- Enable MFA and restrict owner/publisher permissions.
- Use multiple verified maintainers while avoiding overly broad publish privileges.
- Protect domains with registrar locks, MFA, and DNS change approvals.
- Monitor owner, maintainer, and organization transfer changes.
- Register critical internal package names when policy allows.
- Establish abuse contacts and escalation procedures with registries/providers.
- Retain ownership evidence and lists of official release channels.

Do not bulk-register lookalike names solely as placeholders if registry terms or legal policies forbid it. Focus on protecting genuinely needed namespaces with clear owners.

## 21. Publisher identity and release trust

Publisher identity identifies who is authorized to release packages or artifacts. Looking at maintainer names alone is insufficient; verify permissions, authentication sources, and release evidence.

Controls:

- Use organization-owned publisher accounts.
- Enable MFA and phishing-resistant authentication where supported.
- Use trusted publishing/OIDC instead of long-lived publish tokens when appropriate.
- Restrict publish permissions per package/namespace.
- Review maintainer additions/removals and ownership transfers.
- Verify package signatures or provenance from trusted publisher identities.
- Monitor anomalous releases and alert when publish permissions change.
- Maintain procedures to revoke publisher tokens and quarantine releases.

Trusted publishing reduces long-lived token risks but does not by itself secure workflows. Protect workflow identities, branch protections, and build provenance.

## 22. Lockfiles, version pinning, and integrity verification

After selecting the right package, lockfiles and integrity metadata help preserve reviewed dependencies. They also detect when package names, sources, or versions change.

Practices:

- Commit lockfiles and review all changes.
- Pin exact versions for sensitive dependencies where appropriate.
- Inspect registries/sources recorded in lockfiles if supported by the ecosystem.
- Verify checksums/integrity hashes and signatures.
- Never delete lockfiles as a "quick fix" for dependency errors.
- Never accept a package solely on name match if publisher/source disagrees.
- Rebuild from verified caches/registries during investigations.

Lockfiles do not protect against malicious packages that were already chosen and locked. They make dependency selection reviewable and changes detectable, yet trust assessment remains essential.

## 23. Domain protection, DNS, and certificate monitoring

Lookalike domains can host counterfeit binaries, documentation, registry proxies, or logins. Protecting official domains and detecting counterfeit domains complement each other.

Mitigations:

- Maintain inventories of official domains and subdomains.
- Enable MFA/locks at registrars and segregate DNS permissions.
- Use DNSSEC where appropriate for architecture.
- Enable certificate transparency monitoring for lookalike domains.
- Monitor high-risk typo variants based on brand/package names.
- Use DNS/web filtering for tool download endpoints.
- Verify full hostnames in browsers and automation.
- Maintain reporting/takedown procedures with registrars, hosting providers, and registries.

A valid certificate on a lookalike domain does not make it an official source. Verify ownership through independent sources.

## 24. Detection in source repositories and CI

CI can inspect package manifests, lockfiles, workflows, image references, and IaC modules prior to building.

Appropriate checks:

- Compare new dependencies against the canonical package catalog.
- Alert on names closely resembling critical dependencies.
- Verify publishers, registries, and source URLs.
- Detect new packages lacking lockfiles or integrity metadata.
- Verify CI actions/plugins use fully qualified sources and pinned versions.
- Verify container images specify clear registries/namespaces/digests.
- Block dependencies from unapproved registries.
- Store review outcomes alongside commit/build evidence.

Configure alerts by risk level. For new packages or names similar to critical dependencies, require human review prior to merging.

## 25. Runtime and endpoint monitoring

Typosquatting may only be spotted after a package is installed or code begins executing. Monitoring runtime behavior helps detect packages that slipped past reviews.

Signals:

- New processes or anomalous child processes after install/build.
- Outbound connections to previously unseen domains/IPs.
- Reading environment variables or credential files inconsistent with functionality.
- Unusual accesses to keychains, SSH directories, or cloud metadata.
- Modifications to startup scripts, shell profiles, or scheduled tasks.
- Creation of binaries or executables outside expected outputs.
- DNS queries to lookalike domains.
- Packages transmitting undocumented telemetry or external data.

Not every network call or child process is malicious. Baseline by tool/job and investigate by package, install timestamp, identity, and destination.

## 26. Managing false positives and triage

Lookalike names can be legitimate independent products, official forks, or compatibility packages. Detection systems must help analysts distinguish them.

Triage:

1. Identify the alerted package/domain/repository and the closest canonical name.
2. Inspect registry, owner, maintainer, and source repository.
3. Compare release histories and relationships to the original project.
4. Inspect code, scripts, binaries, network behavior, and dependency graph in a sandbox.
5. Verify signatures, provenance, and integrity.
6. Check whether the package is installed in any repository/build.
7. Record conclusion, confidence, evidence, and accountable handler.

Do not conclude solely from edit distance or package age. Combine source, behavior, and release evidence to reduce false positives.

## 27. Responding when a typosquatted dependency is detected

When a package or artifact is suspected of mistaken selection, prevent further installations and identify affected builds/hosts.

Process:

1. Identify package name, registry, version, digest, publisher, and detection timestamp.
2. Halt adding the dependency and block the version/namespace in registry proxies or CI policies.
3. Locate repositories, lockfiles, build jobs, developer workstations, and artifacts that used the package.
4. Isolate affected runners/machines if malicious code execution is indicated.
5. Preserve package tarballs, lockfiles, build logs, process/network telemetry, and provenance.
6. Identify secrets/tokens that could have been read; revoke and rotate per scope.
7. Identify downstream artifacts/packages needing quarantine, rebuilding, or revocation.
8. Replace the dependency with the verified official source.
9. Rebuild in clean environments and verify digests/signatures/provenance.
10. Notify registry/domain providers and coordinate abuse/takedown where appropriate.
11. Update allowlists, namespace protections, alerts, and developer guidance.

Do not merely delete the dependency line from the manifest. Inspect lockfiles, caches, installed packages, released artifacts, and potentially accessed credentials.

## 28. Inventory for typosquatting exposure

The inventory should describe canonical names, trusted sources, and the dependencies/endpoints consuming them.

| Field group | Suggested fields | Purpose |
|---|---|---|
| Identity | Canonical name, ecosystem, namespace | Identifies standard name |
| Source | Registry, domain, repository, publisher | Verifies origin |
| Ownership | Organization, owner, maintainer, contact | Assigns accountability |
| Criticality | Usage, business impact, privileges | Prioritizes monitoring |
| Consumers | Repositories, build jobs, services, images | Defines scope |
| Integrity | Version, digest, signature, provenance | Verifies artifacts |
| Naming risk | Known variants, homoglyphs, lookalike domains | Tracks counterfeit names |
| Policy | Allowlists, registry mappings, approvals | Prevents mistaken selection |
| Monitoring | Registry alerts, DNS alerts, runtime signals | Detection |
| Incident | Blocked versions, affected builds, remediation | Tracks response |
| Lifecycle | Review dates, support status, owner | Maintains freshness |
| Evidence | Scan results, audit references, test dates | Traceability |

Example record:

```yaml
canonical_dependency:
  ecosystem: npm
  package: "@example-org/telemetry"
  registry: internal-approved-registry
  owner: platform-observability
  criticality: high
trust:
  publisher: verified-organization
  source_repository: approved-source
  integrity: lockfile-and-digest
  provenance: required-for-release
consumers:
  - repository: service-a
    environment: production
  - repository: service-b
    environment: production
policy:
  allowed_registry: internal-approved-registry
  new_dependency_review: required
  publisher_change_review: required
monitoring:
  lookalike_detection: enabled
  registry_change_alert: enabled
lifecycle:
  owner_review_date: recorded-in-evidence
```

Values are illustrative only. Never store registry tokens, publisher credentials, or sensitive package contents in the inventory.

## 29. Scoped typosquatting testing

Testing must define critical packages/domains/repositories, registries, consumers, and permitted actions. Never register fake names on public registries or publish test packages that others could install by mistake.

The plan should record:

- Ecosystems, registries, namespaces, and canonical packages in scope.
- Domains/repositories/artifact sources permitted for inspection.
- Related consumers, repositories, and build jobs.
- Permitted read-only permissions and API queries.
- List of internal test fixtures/lookalikes not exposed publicly.
- Scope of DNS, domain monitoring, and certificate monitoring.
- Request rate and duration limits.
- Prohibition on registering/publishing lookalike packages or domains outside lab environments.
- Stop conditions, owners, and fixture cleanup procedures.
- Evidence, audit references, and confirming sign-off.

Safe verification steps:

1. Reconcile canonical names, owners, registries, and source repositories.
2. Verify ecosystem-accurate normalization rules.
3. Create simulated variant sets in the lab and evaluate detection/triage.
4. Verify CI alerts on new dependencies resembling critical packages.
5. Check registry scopes, source precedence, and private/public fallbacks.
6. Verify lockfile/integrity and publisher/provenance gates.
7. Check container images, CI actions, and IaC sources specify clear namespaces/digests.
8. Verify domain allowlists, DNS filtering, and certificate alerts.
9. Test block/quarantine workflows in a sandbox registry.
10. Reconcile logs, false positive handling, and inventories.
11. After remediation, repeat tests and update evidence.

Never install suspicious packages on workstations or runners holding secrets. Never create fake domains/packages on the public Internet to test detection; use organization-controlled fixtures and sandbox registries.

## 30. Risk prioritization and management metrics

Prioritize based on dependency popularity and privileges, name similarity, release source, package behavior, and consumer footprint.

| Factor | Assessment question |
|---|---|
| Name similarity | Does the name closely resemble a critical package/domain? |
| Source trust | Are registry, publisher, domain, and repository verified? |
| Privilege | Does the package run in builds/runners with secrets or publish rights? |
| Exposure | How many repositories, services, and developers could misselect it? |
| Integrity | Do lockfiles, digests, signatures, and provenance match? |
| Registry policy | Can private namespaces fall back to public registries? |
| Behavior | Do install scripts, binaries, and network accesses match functionality? |
| Detection | Are alerts, triage owners, and blocking mechanisms in place? |
| Recovery | Can affected builds/artifacts be located and credentials rotated? |

Scenarios typically requiring high priority:

- New package closely resembling a popular or internal dependency.
- Counterfeit package with install hooks running on secret-bearing runners.
- Resolver able to fetch same-named packages from public registries unexpectedly.
- CI actions/plugins with lookalike names and unverified publishers.
- Lookalike domains used in tool download commands or logins.
- Container images referenced by ambiguous names/tags lacking registry/digest.
- Anomalous changes to package publishers/maintainers.
- Missing lockfiles, integrity, or provenance for critical artifacts.

Metrics to track:

| Metric | Meaning |
|---|---|
| Percentage of critical dependencies with canonical owners/sources | Measures inventory coverage |
| Percentage of internal packages using controlled namespaces/registries | Measures namespace protection |
| Verified lookalike alerts by risk level | Measures detection workload |
| Percentage of new dependencies passing publisher/source review | Measures onboarding control |
| Percentage of builds using lockfiles and integrity verification | Measures dependency integrity |
| Count of out-of-policy resolver fallbacks to public registries | Detects source confusion |
| Percentage of artifacts with signatures/provenance | Measures release assurance |
| Time to block suspicious packages/domains | Measures containment |
| Percentage of consumers identified during incidents | Measures blast-radius visibility |
| False positive rate and triage duration | Measures detection quality |

Define scope, denominators, data sources, and cadence for each metric. Never use lookalike name counts as the sole risk metric; factor in publisher, behavior, privileges, and consumers.

## 31. Practical example: dependency resembling an internal package

A development team uses internal package `@example-org/telemetry` via a private registry. A pull request adds a package with a closely resembling name outside the official scope. A test job's resolver is configured to fall back to the public registry. The new package includes an install hook and sends outbound requests during installation.

| Observation | Risk | Remediation |
|---|---|---|
| Package name resembles canonical name | Developers may misselect | CI alerts on lookalikes and mandates review |
| Public fallback for internal scope | Resolver can pull external packages | Bind scope strictly to internal registry |
| Non-organization publisher | Unverified source | Verify owner/source and block package |
| Install hook executes in test job | Can access tokens and workspace | Run secret-free installs inside sandboxes |
| Lockfiles unreviewed | Dependency changes go unnoticed | Commit and review lockfiles/integrity |

The team confirms the canonical package and registry source, removes the invalid dependency, updates scope configs, isolates test runners from release credentials, and adds lookalike checks for new dependencies. Builds re-run from clean caches in isolated runners; audits confirm the fake package was never published or included in artifacts.

This example shows how typos can turn into build-time code execution. Name controls must pair with registry sources, publisher identities, install isolation, and dependency reviews.

## 32. Common mistakes

- **Checking spelling only visually:** homoglyphs and differing normalization rules can be hard to spot.
- **Trusting packages with high download counts:** downloads do not prove legitimate publishers.
- **Reading only READMEs:** contents can be copied from official projects.
- **Allowing public registry fallbacks for internal packages:** creates paths to pick wrong sources.
- **Failing to review new dependencies:** typos slip into lockfiles and CI.
- **Letting install scripts run with secrets:** counterfeit packages can steal credentials.
- **Using incomplete image names:** omitting registries and namespaces.
- **Not pinning actions/plugins:** workflows can switch execution sources.
- **Treating HTTPS as brand verification:** fake domains can hold valid certificates.
- **Drawing conclusions from edit distance alone:** similar names can be legitimate.
- **Not protecting official namespaces:** attackers can register affiliated names.
- **Deleting only manifest entries:** caches, lockfiles, and old artifacts may still retain the package.
- **Not tracing consumers:** complicates scoping affected builds/deployments.

## 33. Typosquatting management checklist

- [ ] Canonical packages, domains, repositories, images, actions, and critical namespaces inventoried.
- [ ] Every critical dependency has a verified owner, registry/source, and publisher.
- [ ] Internal packages use dedicated scopes/namespaces and private registries.
- [ ] Source precedence is clear; private packages do not fall back to public out of policy.
- [ ] New dependencies and lockfile modifications reviewed.
- [ ] Canonicalization/normalization applied accurately per ecosystem.
- [ ] Lookalikes, homoglyphs, combosquatting, and domain variants monitored appropriately.
- [ ] CI actions/plugins use fully qualified sources and pinned versions/digests.
- [ ] Container images specify clear registries/namespaces and pinned digests.
- [ ] Publisher accounts enforce MFA, restricted publish rights, and auditing.
- [ ] Package signatures, integrity, and provenance verified where supported.
- [ ] Install scripts and package builds run on runners without unnecessary secrets.
- [ ] Official domains protected with registrar/DNS controls and certificate monitoring.
- [ ] Runtime egress and process behaviors monitored against baselines.
- [ ] False positive triage and package block/quarantine workflows established.
- [ ] Incident response covers caches, lockfiles, artifacts, consumers, and credential rotation.
- [ ] Testing uses fixtures/labs without publishing fake names to public registries.
- [ ] Inventory maintains evidence, review dates, exceptions, and lifecycle statuses.

Typosquatting exploits naming confusion at the moment of selecting packages, domains, or artifacts. When organizations define canonical sources, protect namespaces, configure registries explicitly, verify publishers and provenance, isolate builds/installs, and monitor lookalikes, the likelihood of selecting malicious dependencies and propagating untrusted code through the supply chain drops significantly.
