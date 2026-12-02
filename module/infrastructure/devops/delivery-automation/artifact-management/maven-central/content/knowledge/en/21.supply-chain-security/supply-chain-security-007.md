# Reviewing Public Files to Detect Secrets or Internal Data

A JVM library published to Maven Central becomes public content that consumers can download, cache, and analyze independently. Therefore, security checks must cover **the exact set of files to be published**, including the main JAR, sources JAR, Javadoc JAR, POM, Gradle Module Metadata if present, additional classifiers, and the entire deployment bundle.

Scanning the source repository is necessary yet insufficient. A build can place secrets or internal data into filtered resources, generated configuration files, Javadoc, manifests, or packaged archives. Conversely, a secret scanner can miss strings inside binaries or fail to recognize internal data meaningful only to the organization. Automated scanners, archive structure inspections, and manual reviews of metadata and files slated for publication must be combined.

This lesson belongs to the **Supply Chain Security** chapter of the workflow for distributing JVM libraries to Maven Central. Its goal is to detect and eliminate credentials, private keys, internal endpoints, customer data, operational data, and build traces before creating a release. It also covers gating errors in CI/CD and handling incidents when sensitive information has already been published.

After this lesson, you can:

- Identify all files and metadata that consumers can download from a deployment.
- Recognize secrets, personal data, customer information, and internal infrastructure traces.
- Separately inspect POMs, JARs, sources, Javadoc, manifests, resources, and additional classifiers.
- Scan source repositories, Git history, staging directories, and final archives.
- Use Gitleaks or an organization-approved secret scanner alongside custom rules for internal data.
- Configure release gates and archive inspection evidence without leaking secret values into logs.
- Handle false positives, remove sensitive data, and respond when secrets have entered public artifacts.

## 1. Defining the Boundary of Soon-to-Be-Public Data

Before scanning, know precisely which files the Publisher will upload. Maven Central does not receive only a JAR. A typical release can contain:

~~~text
com/acme/codec/codec-core/1.4.0/
├── codec-core-1.4.0.pom
├── codec-core-1.4.0.jar
├── codec-core-1.4.0-sources.jar
├── codec-core-1.4.0-javadoc.jar
├── codec-core-1.4.0.pom.asc
├── codec-core-1.4.0.jar.asc
├── codec-core-1.4.0-sources.jar.asc
├── codec-core-1.4.0-javadoc.jar.asc
├── codec-core-1.4.0.pom.sha1
├── codec-core-1.4.0.jar.sha1
└── ...
~~~

Depending on the build tool and configuration, the bundle may also contain Gradle Module Metadata (`.module`), SBOMs, classified artifacts, additional checksum files, or other metadata. Do not assume the file list contains only the four main files.

Sonatype requires a POM, project descriptive metadata, sources/Javadoc for projects with non-`pom` packaging, checksums, and GPG/PGP signatures per current requirements. Files required for distribution do not imply their contents were checked for secrets or internal data. Sonatype also states explicitly that it does not evaluate source code or Javadoc contents during validation. Therefore, publishers must review contents themselves before uploading.

Source: [Sonatype Central — Requirements](https://central.sonatype.org/publish/requirements/).

### Generating the Actual File List

With the Maven Central Publishing Plugin, you can configure bundle creation while skipping the upload step to review beforehand. Depending on the tool, locate the staging directory and output ZIP file produced by the build.

Example archive inspection:

~~~bash
unzip -l target/central-publishing/central-bundle.zip
~~~

With Gradle or custom packaging pipelines, list the exact publication output directory and corresponding bundle:

~~~bash
find build/publications build/staging -type f -print
unzip -l build/central-bundle.zip
~~~

These paths are examples; use the project's actual output directory. The file list must be reviewed after the final build step because plugins can generate additional artifacts, classifiers, or metadata not directly visible in the source tree.

A release may proceed to upload only after the final file set is determined and a designated owner has approved that list.

## 2. Classifying Data Before Searching

Not every piece of information in an artifact is a secret. Certain metadata is required so consumers can identify and use the library. Distinguish intentionally public content from internal data that must not be released.

| Category | Example | Handling before publishing |
| --- | --- | --- |
| Credentials and secrets | Passwords, API tokens, cloud access keys, database URLs with passwords, OAuth client secrets | Remove; if it is a real secret ever used, revoke/rotate |
| Private keys | SSH private keys, TLS private keys, GPG/PGP private keys, signing keystores | Never place in source JARs, resources, or bundles |
| Internal endpoints | Internal hostnames, private service URLs, admin endpoints, internal repository URLs | Replace with approved public endpoints or remove if unnecessary |
| Customer data | Emails, phone numbers, tenant IDs, account IDs, production requests/responses | Remove or replace with approved synthetic/anonymized data |
| Operational data | Logs, stack traces, heap dumps, thread dumps, database dumps, crash reports | Do not publish unless it is an approved deliverable |
| Build environment traces | Absolute paths, runner usernames, machine names, CI URLs, cluster names, internal IPs | Remove if revealing internal infrastructure or identities |
| Approved public project metadata | GAV, name, description, license, project URL, SCM URL, approved developer contact | Keep per the project's publication policy |

A string resembling an email or hostname is not automatically sensitive data. For instance, a maintainer's contact email may be intentionally published in the POM; the project's GitHub URL may be required metadata. Conversely, an internal email address, URL containing credentials, or link to a private administrative system can disclose organizational information.

Classify according to organizational publication policy and data owners, rather than relying solely on whether a scanner raises an alert.

## 3. Reviewing Each File Type Slated for Release

### POM and Maven Metadata

A POM typically exposes:

- `groupId`, `artifactId`, `version`, and `packaging`.
- `name`, `description`, and `url`.
- `licenses`, `developers`, and `scm`.
- Dependencies and dependency management.
- Metadata used by consumers to resolve components.

Inspect these sections carefully:

| POM section | Common risk |
| --- | --- |
| `scm.connection` | Internal Git URL, private hostname, repository path not approved for public release |
| `scm.developerConnection` | SSH URL containing an internal username or pointing to a company-only server |
| `developers.email` | Personal address or internal email not approved for public disclosure |
| `repositories` and `pluginRepositories` | Internal Nexus/Artifactory, URL with username/password or token |
| `distributionManagement` | Private deploy endpoint, URL with credentials, or topology details |
| `properties` | Mistakenly passed token, workspace path, cluster name, or environment config |
| `dependencies` | Internal module coordinates, versions, or repositories inaccessible to public consumers |

Sonatype requires developer and SCM information in the POM. Its documentation also states that the SCM URL does not have to be publicly accessible; publishers may use values aligned with project policy. Therefore, do not put private URLs or credentials into the POM merely to populate metadata fields. Use approved values or indicate a non-public SCM per organizational guidance.

Example POM requiring review:

~~~xml
<scm>
    <connection>scm:git:https://github.com/acme/codec.git</connection>
    <developerConnection>scm:git:ssh://git@github.com/acme/codec.git</developerConnection>
    <url>https://github.com/acme/codec</url>
</scm>

<repositories>
    <repository>
        <id>company-internal</id>
        <url>https://maven.internal.example/repository/releases</url>
    </repository>
</repositories>
~~~

In this example, the internal repository URL is illustrative data requiring review. If public consumers do not need this repository, omit it from the published POM. In particular, never leave URLs in the form `https://user:password@host/...` or tokens inside query strings.

### Main JAR and Resources

The JAR contains bytecode and packaged resources. Inspect:

- `application.yml`, `application.properties`, `*.conf`, `*.json`, `*.xml`.
- Sample configuration files, logging configs, and service descriptors.
- `META-INF/MANIFEST.MF` and build-info files.
- License, notice, and documentation files copied into resources.
- Classes containing constant strings, endpoints, or default configurations.
- `.env` files, keystores, certificates, databases, dumps, or debug files packaged by mistake.

Common scenarios:

- Resource filtering replaced placeholders with CI environment secrets.
- Production profile resources were copied into the JAR instead of sample configs.
- Test resources or fixtures containing production data were placed in the main source set.
- Manifest contains absolute paths or runner details.
- A config file uses an internal hostname as the default endpoint.

Never put production configurations or secrets into library resources. If consumers need configuration, provide examples with clear placeholders like `YOUR_API_TOKEN` and explain how to pass secrets via runtime configuration or a secret manager.

### Sources JAR

The sources JAR typically contains source code from the main source set. Review:

- Comments and TODOs containing passwords, tokens, or internal URLs.
- Examples in READMEs, sample code, and Javadoc comments.
- Test fixtures or sample files packaged by mistake.
- Absolute paths, usernames, internal emails, or environment names.
- Source files generated from templates with substituted environment values.

A source file free of secrets in the repository can still contain secrets after code generation or resource filtering. Therefore, scanning the sources JAR after the build is mandatory.

### Javadoc JAR

Javadoc can expose more information than expected:

- Request/response examples containing tokens or customer data.
- Links to internal wikis, dashboards, issue trackers, or documentation.
- `@author`, emails, and internal source paths.
- Production configuration snippets.
- Exception messages or stack traces copied from real environments.
- Generated HTML containing comments, metadata, or build paths.

Review the generated HTML rather than inspecting only Javadoc comments in source. Links to internal documentation should be replaced with appropriate public pages or removed.

### Classifiers and Additional Artifacts

Files with classifiers such as `tests`, `test-fixtures`, `all`, `sources`, `javadoc`, `debug`, or native artifacts can carry unintended data.

Before publishing, explicitly ask:

- Do public consumers need this file?
- Does the file contain test data, logs, fixtures, or configuration files?
- Does it contain binaries or debug symbols disclosing internal information?
- Are the contents authorized for public distribution?

Do not keep classifiers simply because a build plugin generated them automatically. Every file added to the bundle must have a distribution purpose and owner review.

### Signatures and Checksums

Public `.asc` signature files contain GPG/PGP signatures of release files; these are signatures allowing consumers to verify integrity and signing key identity. They are not private keys.

Distinguish clearly:

- `codec-core-1.4.0.jar.asc`: public signature of the JAR, normally required in deployments.
- A file containing `BEGIN PGP PRIVATE KEY BLOCK`: private key, must never be placed in the bundle.
- Checksums `.md5`, `.sha1`, `.sha256`, `.sha512`: content integrity values, not substitutes for scanning file contents.

Sonatype requires `.asc` signatures for deployed files and does not require checksums for `.asc` files. Do not delete public signatures merely upon seeing the `.asc` extension; verify precisely whether it is a signature or a private key.

## 4. Scanning the Source Repository and Git History

Secrets can be deleted from the working tree yet remain in commit history. Scan two distinct scopes:

1. **Current files:** detects secrets still present in current source and files.
2. **Git history:** detects secrets ever committed, even if deleted in a later commit.

GitHub Secret Scanning and Push Protection can prevent supported secret types from entering a repository. Push Protection blocks pushes containing recognized credentials, yet it does not replace inspecting built artifacts and does not cover all types of internal data.

Example scanning Git history with Gitleaks:

~~~bash
gitleaks git --redact \
  --report-format sarif \
  --report-path security/gitleaks-history.sarif \
  .
~~~

Scanning current files:

~~~bash
gitleaks dir --redact \
  --report-format sarif \
  --report-path security/gitleaks-working-tree.sarif \
  .
~~~

Depending on the Gitleaks version, commands and flags may vary; pin the scanner version in CI and check `gitleaks --help` before applying. Gitleaks supports `git`, `dir`, and `stdin` modes, as well as custom rules. Reports can be exported in JSON, CSV, JUnit, or SARIF. Use redact mode to avoid printing secret values into unprotected logs or reports.

An operational note: the current Gitleaks README describes the project as feature complete and accepting only security changes going forward. Organizations must evaluate scanner lifecycle and update policies, and may select other approved tools. Never treat a tool name as proof that every secret type will be detected.

Source: [Gitleaks — README and CLI usage](https://github.com/gitleaks/gitleaks).

## 5. Scanning the Deployment Bundle Itself After Building

This is the most critical step before uploading. Scanning the source tree misses data introduced into archives by build plugins, annotation processors, resource filtering, or packaging tasks.

If Gitleaks is used to scan archives, enable archive traversal explicitly. By default `--max-archive-depth` is 0, meaning nested archives are not traversed. Example:

~~~bash
gitleaks dir --redact \
  --max-archive-depth 3 \
  --report-format sarif \
  --report-path security/gitleaks-bundle.sarif \
  target/central-publishing
~~~

The final path must be the staging or bundle directory produced by the release build. `--max-archive-depth` allows the scanner to open nested archives such as ZIP/TAR; this is useful when a ZIP bundle contains JARs, and a JAR is itself an archive.

If a tool or binary format is not fully parsed by the scanner, add a separate extraction and inspection step. In particular, `.class` files are binary bytecode; a text scanner cannot be treated as absolute proof that constant strings in every class are clean. For suspicious classes or native libraries, inspect constant pools/strings or use appropriate binary analysis tools.

Gitleaks documents archive scanning and depth limits in [Archive Scanning](https://github.com/gitleaks/gitleaks#archive-scanning).

### Inspecting File Lists and Archive Structure

Before scanning contents, list files:

~~~bash
unzip -l target/central-publishing/central-bundle.zip
~~~

Then inspect the main archives individually:

~~~bash
jar tf target/central-staging/com/acme/codec/codec-core/1.4.0/codec-core-1.4.0.jar
jar tf target/central-staging/com/acme/codec/codec-core/1.4.0/codec-core-1.4.0-sources.jar
jar tf target/central-staging/com/acme/codec/codec-core/1.4.0/codec-core-1.4.0-javadoc.jar
~~~

The paths above are Maven Repository Layout examples. Check for unusually named files, configuration files, databases, logs, dumps, keystores, or files absent from the release manifest.

You can extract archives into a temporary staging directory and run scanners on the extracted contents. Keep this directory in an isolated CI workspace, delete it per policy after review, and never include scan reports in the publication bundle.

## 6. Finding Internal Endpoints and Organizational Data

Secret scanners typically recognize passwords/tokens by pattern or entropy. They may not know which hostnames are internal, which emails belong to the company, or which tenant IDs are customer data. Additional organization-specific rules are needed.

Types of information to search for:

- Internal domains such as `*.corp.example`, `*.internal.example`, or organization-specific suffixes.
- Private service URLs, registries, artifact repositories, admin consoles, and dashboards.
- Private IP ranges or hostnames resolvable only over VPN.
- Absolute paths from developer workstations, CI runners, or workspaces.
- Internal cluster, namespace, account, tenant, and project names.
- Emails, phone numbers, customer names, and identifiers in sample data.
- Logs, stack traces, request IDs, session IDs, or production data.
- Links to internal issue trackers, wikis, source browsers, or tickets.

For example, organizations can configure custom search patterns in pipelines. The following pattern is illustrative only; replace it with the organization's real domains, IP ranges, and identifier policies:

~~~bash
rg -l -i --hidden \
  '(https?://[^[:space:]]*(corp|internal)\.example|@corp\.example|BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY)' \
  extracted-publication/
~~~

This pattern outputs only file paths. Open files with findings in a restricted-access workspace to inspect in place; never print full lines containing sensitive values into CI logs or shared reports.

Regex patterns cannot replace a maintained inventory of internal domains/IPs. A private IP address might legitimately appear in example documentation, whereas a hostname without the word `internal` can still be a private system. Review findings with context and owners.

### Reviewing Legitimately Public Metadata

Not every URL or email must be removed. POMs require project, developer, and SCM metadata. Distinguish:

| Value | Safe to publish when | Should not be published when |
| --- | --- | --- |
| Project URL | Approved public project page | URL leads to a dashboard/private portal |
| SCM connection | Clone URL approved for publication by the organization | Contains credentials or unapproved private hostname |
| Developer email | Maintainer consented to publish the contact address | Unapproved personal or internal address |
| Dependency coordinates | Publicly resolvable component | Internal-only coordinates preventing public consumers from building |
| Build commit SHA | Provenance policy allows disclosure | Tied to a repository/commit not permitted to be disclosed |

Sonatype requires POM fields such as GAV, name, description, URL, license, developer, and SCM. Its documentation also states that the SCM URL need not be public. Provide accurate yet approved metadata instead of copying raw internal environment configuration into the POM.

## 7. Checking Sample Data, Test Fixtures, and Documentation

Libraries often include examples and test fixtures so consumers understand usage. This is also a common place for real data to leak.

Do not use production data in:

- Sample JSON/XML/YAML requests or responses.
- CSV/SQL fixtures and database snapshots.
- Logs or stack traces used in unit tests.
- Screenshots, PDFs, attachments, and user guides.
- Sample configurations or demo projects.
- Javadoc code snippets and READMEs.

When illustrative data is needed, generate synthetic data unrelated to real customers. Do not merely swap names while leaving real emails, phone numbers, addresses, access tokens, or identifiers intact.

Check where resources are packaged from. In Maven, inspect `resources` and profile/filter configurations. In Gradle, inspect `sourceSets`, `processResources`, custom `Copy`/`Jar` tasks, and generated resources. Pay special attention to tasks replacing placeholders with environment variables in CI.

## 8. Secret Scanners Do Not Replace Distribution Rights Reviews

An artifact free of passwords can still contain data not authorized for publication:

- Source code from a private repository not yet approved for open source.
- Third-party files with incompatible licenses or distribution terms.
- Partially masked customer data that remains re-identifiable.
- Vendor content, internal documents, or source code from another team.
- Endpoints and package names revealing unpublished architectures or products.

Therefore, pre-publish review requires both a security owner and someone accountable for source/licensing/data. Secret scanners only assist with pattern detection; they do not determine intellectual property rights or data disclosure authorization.

## 9. Placing Release Gates in CI/CD

The release pipeline should inspect at multiple stages. Each step catches a different class of risk:

~~~mermaid
flowchart TD
    A["Checkout release source"] --> B["Scan Git history and working tree"]
    B --> C{"Secrets or prohibited data found?"}
    C -->|Yes| X["Fail, remediate findings"]
    C -->|No| D["Maven/Gradle build"]
    D --> E["Produce JAR, sources, Javadoc, and POM"]
    E --> F["Assemble Central bundle"]
    F --> G["List and scan staging/bundle"]
    G --> H{"Artifacts clean and match manifest?"}
    H -->|No| X
    H -->|Yes| I["Manual review of metadata and contents"]
    I --> J{"Owner approved?"}
    J -->|No| X
    J -->|Yes| K["Sign, checksum, and upload"]
~~~

Key principles when integrating scans into pipelines:

- Scan source and Git history before building.
- Scan the staging directory after all artifacts are created.
- Scan the final archive with archive traversal enabled.
- Add custom rules for internal domains, IPs, emails, and identifiers.
- Fail the pipeline on unresolved findings or unapproved exceptions.
- Keep reports in restricted-access CI storage with redaction enabled.
- Never upload scan reports, CI logs, or temporary files to Maven Central.
- Grant publishing tokens and signing keys to the release job only after checks pass.
- Never allow pull requests from forks to access publishing secrets.

GitHub Push Protection can block supported credential types before they reach a repository. OWASP recommends restricting secret read access in CI/CD, avoiding broad long-lived credentials, controlling forks, and using short-lived credentials or secrets managers where appropriate. These controls reduce risk yet do not replace scanning the final bundle.

Sources: [GitHub — Push Protection](https://docs.github.com/en/code-security/concepts/secret-security/push-protection) and [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html).

## 10. Handling Findings and False Positives

When a scanner reports a finding, do not ignore it merely because the release is urgent. Classify each result:

1. **Confirmed secret:** real credential, usable or previously used.
2. **Potential secret:** suspicious pattern where access capability is not yet determined.
3. **False positive:** string is not a credential, with clear evidence.
4. **Approved public metadata:** email/URL/identifier approved for publication by the owner.
5. **Internal data exposure:** not a secret, yet still violates publication policy.

For false positives, record the rule ID, file, rationale, and reviewer. If the scanner supports allowlists, allow only the specific finding with an owner; never disable broad rules or ignore an entire directory just to turn the pipeline green.

Never copy suspected secret values into tickets, chat, logs, or public reports. Reference file path, rule ID, fingerprint, and location when communicating. Reports may contain detected values, so store them in restricted storage with redaction.

### If a Real Secret Is Found

- Halt the release and determine whether the secret is real, which system it belongs to, and who owns it.
- If the secret was ever committed or placed into a shared artifact, treat it as potentially compromised.
- Revoke or rotate the credential per the owning system's procedure.
- Remove the secret from source/config and move to a secret manager or runtime injection.
- Rebuild from clean source.
- Re-scan Git history, staging, and the final bundle.
- Record remediation evidence without writing the secret value into the report.

Merely deleting the line containing the secret in a new commit does not invalidate the old credential, nor does it remove the value from Git history or already released artifacts. OWASP recommends revoking/rotating exposed secrets and addressing copies in affected systems.

## 11. If Sensitive Data Has Already Been Published

Maven Central enforces an immutable artifact model: once public, a component cannot be arbitrarily modified or deleted by the publisher under normal workflows. Therefore, pre-upload review is an especially critical barrier.

If a secret is discovered in an already public artifact:

1. Immediately notify the organization's security/incident response owner.
2. Revoke or rotate the exposed secret; prioritize blocking active access.
3. Identify affected GAV, version, files, and publication timestamp.
4. Assess the scope of data and systems potentially accessible.
5. Notify relevant parties per the organization's incident, privacy, and legal procedures.
6. Release a new version with sensitive data removed if distribution of the component must continue.
7. Contact Sonatype Support to report the incident and ask for the appropriate procedure; never assume a public artifact can be deleted or overwritten.

A new version helps consumers move to a clean artifact, yet it does not invalidate the old secret. Credentials must be rotated/revoked at the source system. For personal or customer data, also follow applicable incident response and legal notification procedures.

Sonatype clearly explains that public components are neither modified nor deleted due to Central immutability. The standard remediation for a flawed release is creating a new version; this policy ensures every consumer downloading the same version receives identical content.

Sources: [Sonatype Central — Immutability of Published Components](https://central.sonatype.org/publish/requirements/immutability/) and [Can I change, modify, delete, remove, or update a component on Central?](https://central.sonatype.org/faq/can-i-change-a-component/).

## 12. Practice Exercise: Reviewing a Release Bundle

This exercise uses a sample project and synthetic data. Never put real tokens, customer data, or private keys into fixtures.

Create a test bundle containing:

~~~text
release-bundle/
├── com/acme/codec/codec-core/1.4.0/
│   ├── codec-core-1.4.0.pom
│   ├── codec-core-1.4.0.jar
│   ├── codec-core-1.4.0-sources.jar
│   └── codec-core-1.4.0-javadoc.jar
└── README-release.txt
~~~

Perform the following:

1. List all files in the bundle and reconcile against the release manifest.
2. Open the POM and inspect GAV, developers, SCM, repository URLs, and properties.
3. List contents of the main JAR with `jar tf`.
4. Inspect resources in the JAR, especially YAML/Properties/XML/JSON files and the manifest.
5. Inspect the sources JAR for comments, sample configs, fixtures, and internal endpoints.
6. Inspect the Javadoc JAR for snippets, emails, links, and internal paths.
7. Run Gitleaks on Git history and the working tree.
8. Run Gitleaks on the bundle directory with `--max-archive-depth` greater than 0.
9. Run custom pattern scans for hypothetical internal domains, emails, IPs, and identifiers.
10. Review findings, documenting false positives with rationale and owner.
11. Fix unauthorized public data, rebuild artifacts, and re-scan.
12. Mark the release ready only after all findings are resolved and an authorized owner approves.

### Self-Check Questions

1. Why is scanning the source repository insufficient to prove the publication bundle is clean?
2. What types of information can the sources JAR and Javadoc JAR expose?
3. Why must both the POM and `scm.developerConnection` be inspected?
4. Which `.asc` file is a public signature and which file is a private key?
5. Why do checksums not replace secret scanning?
6. Which option must Gitleaks enable to scan nested archives?
7. Why might a secret scanner miss internal endpoints or customer data?
8. Does Push Protection replace scanning the final JAR/bundle?
9. When a real token is found in an artifact, why must it be revoked/rotated rather than merely deleting the file?
10. Why can you not assume Maven Central will delete or overwrite a published version?

## 13. Pre-Upload Checklist for Central Publisher Portal

### Publication Scope

- [ ] A manifest lists every file to be uploaded.
- [ ] Contents of the Central bundle and nested archives have been listed.
- [ ] Main JAR, sources, Javadoc, and additional classifiers have been inspected.
- [ ] No log, dump, database, keystore, or temporary files unrelated to the release are present.
- [ ] Scan reports are not included in the publication bundle.

### Secrets and Internal Data

- [ ] Source repository and Git history have been scanned.
- [ ] Final staging directory/bundle has been scanned after the build.
- [ ] Archive scanning is enabled with appropriate depth.
- [ ] POM, resources, manifest, sources, and Javadoc have been reviewed.
- [ ] No passwords, tokens, API keys, or private keys are present.
- [ ] No unapproved internal endpoints, IPs, hostnames, or repositories are present.
- [ ] No unapproved customer data, production logs, tenant identifiers, or personal data are present.
- [ ] Custom rules for internal domains/emails/identifiers have been applied.
- [ ] False positives have evidence, owners, and narrowly scoped allowlists.

### Process and Evidence

- [ ] Scanner version is pinned and updated per policy.
- [ ] Reports redact secrets and are stored in restricted-access storage.
- [ ] Unresolved findings fail the release gate.
- [ ] Publishing tokens and signing keys are granted only after scans pass.
- [ ] An owner is accountable for reviewing public content.
- [ ] Release records store GAV, commit, file list, and scan results.
- [ ] A credential rotation/revocation plan exists if a secret is discovered post-publish.

## Official References

- [Sonatype Central — Requirements](https://central.sonatype.org/publish/requirements/): POM files, metadata, sources/Javadoc, checksums, and GPG/PGP signatures.
- [Sonatype Central — Reducing Publishing Usage](https://central.sonatype.org/publish/reducing-publishing-usage/): reviewing build-tool-generated artifacts before publishing.
- [Sonatype Central — Immutability of Published Components](https://central.sonatype.org/publish/requirements/immutability/): policy against modifying/deleting public components.
- [Sonatype Central — Can I change a component?](https://central.sonatype.org/faq/can-i-change-a-component/): handling a flawed published version.
- [GitHub — Push Protection](https://docs.github.com/en/code-security/concepts/secret-security/push-protection): preventing supported credentials from entering repositories.
- [Gitleaks — README](https://github.com/gitleaks/gitleaks): scanning Git, directories, archives, custom rules, and reports.
- [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): managing secrets in CI/CD, least privilege, rotation, and remediation.
