# Reading the Format Matrix Before Designing a New Repository

## 1. Why Should You Read the Matrix Before Creating a Repository?

Sonatype Nexus Repository is a multi-format artifact repository. Beyond Maven, npm, and Docker, Nexus supports many ecosystems such as APT, Alpine, Ansible Galaxy, Conan, Conda, Go Modules, Helm, NuGet, PyPI, Raw, RubyGems, Rust/Cargo, Swift, Terraform, and other formats.

However, **a format being listed as supported does not mean every repository type for that format is available**. You need to distinguish four questions:

1. Does Nexus support that format?
2. Which **proxy**, **hosted**, and **group** recipes does the format have?
3. Is the recipe available in the edition/license and version currently running?
4. Are the organization's clients, protocols, and toolchains compatible with how Nexus implements that format?

This lesson belongs to the **Extensible Formats** chapter of the Sonatype Nexus Repository operations module. The goal is to read the matrix accurately, check recipes in the instance, and choose the architecture before creating a repository, modifying CI, or switching package managers.

After this lesson, you will be able to read the format matrix by Proxy/Hosted/Group columns and edition; distinguish format support from per-repository-type support; check limitations by version, legacy plugins, database, and entitlement; choose repository types based on publish/consume workflows; identify client/protocol, upstream URL, and authentication; and create a pre-production testing checklist.

> **Design rule:** Do not create a repository just because you see the format name. Verify **format + type + edition/license + version + client compatibility + protocol/upstream** first.

## 2. Format and Repository Type Are Two Independent Axes

**Format** describes the protocol/layout that Nexus provides to external tools, such as Maven2, npm, Docker, PyPI, or Raw.

**Repository type** describes the storage role and data flow:

| Type | Role | Primary Behavior |
|---|---|---|
| **Proxy** | Access and cache upstream | Nexus checks its cache and can fetch from a remote |
| **Hosted** | Store artifacts published by the organization | CI/developers upload content into Nexus |
| **Group** | Aggregate multiple repositories of the same format | Consumers use a single URL; Nexus searches members in order |

A format may have all three types, only one or two types, or limitations by version/edition. For example, Terraform is documented in Formats as having proxy and hosted; do not assume a Terraform group exists. APT has proxy/hosted but no group. Therefore, read each column rather than just looking for the format name.

~~~mermaid
flowchart TD
  F["Choose format: e.g., Conda"] --> V["Read the Formats table"]
  V --> P{"Is Proxy supported?"}
  V --> H{"Is Hosted supported?"}
  V --> G{"Is Group supported?"}
  P --> E["Check edition/license"]
  H --> E
  G --> E
  E --> R["Check version/recipe in Nexus"]
  R --> C["Check client, protocol, upstream"]
  C --> D["Test before creating in production"]
~~~

## 3. Reading the Sonatype Formats Matrix

The [Formats](https://help.sonatype.com/en/formats.html) page is the starting point to see which formats Nexus supports and which types correspond to each. The table has columns for Format, Description, Proxy, Hosted, and Group.

- **Proxy:** Can it cache remote sources?
- **Hosted:** Can it store artifacts published by the organization?
- **Group:** Can it combine repositories of the same format into a single shared endpoint?

Read each row according to your requirements. If you need to mirror external packages, check Proxy; if you publish internal packages, check Hosted; if you want a single URL for multiple sources, check Group. If you need both internal publishing and upstream caching, you need Hosted + Proxy; Group is an additional option if supported.

### 3.1. Examples of Reading Selected Formats

The table below describes representative cases from the current Formats page and does not replace looking up the full table during implementation:

| Format | Proxy | Hosted | Group | Design Interpretation |
|---|---:|---:|---:|---|
| Alpine | Yes | Yes | Yes | Cache, store internal packages, and unify sources |
| Ansible Galaxy | Yes | Yes | Yes | Organize internal collections and upstream |
| APT | Yes | Yes | No | Use separate proxy/hosted endpoints |
| CocoaPods | Yes | No | No | Proxy per format limitations; do not design hosted/group |
| Composer (PHP) | Yes | Yes | Yes | Combine internal packages and upstream |
| Conan | Yes | Yes | Yes | Organize C/C++ packages via hosted/proxy/group |
| Conda | Yes | Yes | Yes | Verify version since Conda Group was added in a recent release |
| Raw | Yes | Yes | Yes | Flexible HTTP storage, does not automatically enforce package layout |
| RubyGems | Yes | Yes | Yes | Cache and host gems, group endpoint if needed |
| Rust/Cargo | Yes | Yes | Yes | Verify compatibility/legacy plugins |
| Swift | Yes | Yes | Yes | Check how Xcode/SwiftPM accesses the registry |
| Terraform | Yes | Yes | No | Proxy/hosted; do not infer group |

The "Yes/No" markers reflect the Formats table at the time of writing. **The online matrix and the recipes of the exact target instance are the final authority** because Sonatype may add formats/types or change them by version/edition.

### 3.2. Read the Notes in the Format Description as Well

Some limitations appear in the description or on dedicated format pages rather than in the checkmarks:

- The CocoaPods format is not synonymous with Apple Swift Package Manager; they are different ecosystems.
- Rust/Cargo includes a warning about incompatibility with legacy Community plugins; you must check the migration path.
- A format may only support certain client/protocol types or require a minimum version.
- A format page may explicitly state a "NEW IN" version for a new repository type.

Do not just copy the checkmarks. Open the dedicated format page and read Requirements, Limitations, Authentication, Client Configuration, and Repository Creation.

## 4. Format Matrix and Edition/License

The Formats table tells you the repository types; the **Feature Matrix** and edition pages explain which tier provides each capability. These are two different sources:

| Document | Question Answered |
|---|---|
| [Formats](https://help.sonatype.com/en/formats.html) | Does the format have Proxy/Hosted/Group? |
| [Nexus Repository Feature Matrix](https://help.sonatype.com/en/nexus-repository-feature-matrix.html) | Is the feature in Community/Pro/Pro+? |
| [Nexus Repository Tiers and Feature Availability](https://help.sonatype.com/en/nexus-repository-tiers-and-feature-availability.html) | Capability by edition/tier and deployment model |
| Format-specific page | Client, protocol, upstream, and version requirements |
| Nexus instance recipe list | Can the actual configuration be created on this instance? |

Do not merge the two matrices into a simplistic conclusion. A format may appear across multiple distributions, while security features, HA, cloud blob stores, federation, or advanced policies depend on the edition. Having an entitled capability also does not mean recipes/types for a different format are enabled.

### 4.1. Checking Community, Pro, Pro+, and Enterprise

Tier names and entitlements may change. Use the [Nexus Repository Tiers and Feature Availability](https://help.sonatype.com/en/nexus-repository-tiers-and-feature-availability.html) page to confirm current licensing.

Before finalizing an architecture, verify the edition/plan, license and entitlement status, Feature Matrix, hosted/proxy/group recipes in UI/API, operational/usage limits, and separate add-on entitlements if any.

Do not use results from Nexus Cloud to conclude that self-hosted Nexus Community has the same feature set. Even an admin account cannot enable a license-restricted feature.

## 5. Versions Can Change the Matrix

Nexus adds repository types across releases. Dedicated documentation may mark when new support was introduced. Examples in current Sonatype documentation:

- **Go Hosted Repository** is noted as new in Nexus Repository **3.93.0**.
- **Conda Group Repository** is noted as new in Nexus Repository **3.92.0**.

Two instances with the same edition but different versions may display different recipes.

### 5.1. Example: Go

The [Create a Go Repository](https://help.sonatype.com/en/create-a-go-repository.html) documentation describes a Go proxy with remote storage such as `https://proxy.golang.org`, Go hosted for storing internal artifacts, and Go group for combining compatible repositories. Hosted is marked **NEW IN 3.93.0**.

If Nexus is on an older version, not seeing the Go Hosted recipe may be a version limitation rather than a permissions issue. Do not create a Raw repository and claim it is equivalent to Go hosted. Check the upgrade path, client support, and module path configuration. If upgrading is not yet possible, identify a supported alternative storage solution and document the trade-offs.

### 5.2. Example: Conda

The [Create a Conda Repository](https://help.sonatype.com/en/create-a-conda-repository.html) documentation notes Conda Group as **NEW IN 3.92.0**. If an organization only uses Conda proxy and hosted on an older version, do not assume group is available. Check recipes after upgrading and test the `conda`/`mamba` client with the actual channel URL.

### 5.3. Pre-Upgrade Decision Matrix

| Question | If Not Met |
|---|---|
| Does the current version have the needed recipe? | Consider upgrading or a different topology |
| Does the target version support the client/protocol? | Create a lab and test before rollout |
| What database/runtime/storage does the upgrade require? | Plan migration/backup |
| Do legacy plugins conflict with new formats? | Verify compatibility/migration |
| Can version/config/data be rolled back? | Do not upgrade production yet |

Evaluate the database, Java/runtime, plugins, blob stores, reverse proxy, backup/restore, and clients before upgrading.

## 6. Choosing a Repository Type by Requirement

| Requirement | Type to Consider | Example |
|---|---|---|
| Download and cache packages from external sources | Proxy | Maven Central, npm registry, PyPI upstream |
| Publish the organization's packages/libraries | Hosted | Maven releases, npm packages, Go modules when supported by version |
| One URL to resolve multiple sources | Group | maven-public, npm group, Cargo group |
| Format has no Group | Separate Proxy + Hosted URLs | APT or Terraform |
| Flexible HTTP file storage | Raw | Binaries, installers, generated sites |
| Different namespace/private policy | Separate Hosted or separate Group | Sensitive team packages |
| Upstream requires separate credentials | Separate Proxy | Partner registry |
| Current version lacks the recipe | Do not create in production yet | Upgrade or supported workaround |

You do not always need to create all three (Hosted/Proxy/Group). If a format only supports Proxy and the organization only needs upstream caching, create a Proxy. If a format has Hosted but no Group, use the Hosted URL for publishing and the Proxy URL for downloading. If Group provides no clear value, keep separate URLs.

With Raw, define your own naming convention, checksums, retention, and metadata because Nexus does not enforce a specialized package layout like Maven.

## 7. Checking Protocol and Client Before Creating a Repository

A checkmark in the matrix only indicates the type is supported; it does not replace testing with the package manager.

| Area | What to Verify |
|---|---|
| Client | Which package manager/tool versions are supported? |
| Protocol | REST, HTTP endpoint, registry API, or custom protocol? |
| Layout | How are paths/namespaces/versions structured? |
| Metadata | How are indexes, manifests, checksums, and signatures generated/refreshed? |
| Authentication | Which Basic/Bearer/token methods does the client support? |
| TLS | Are CA/certificate trust and hostnames valid? |
| Publish | Does publishing go directly to hosted or require special write routing? |
| Resolve | Can a group URL be used? |
| Upstream | Do remote URL, credentials, proxy, and rate limits work? |
| Cache | How do component age, metadata age, and negative cache behave? |
| Compatibility | Are there plugin, OS, CPU architecture, or database/runtime limits? |

### 7.1. Authentication Is Not Uniform Across All Formats

Nexus supports multiple authentication mechanisms, but standard clients for each format differ. The [Service Account Tokens](https://help.sonatype.com/en/service-account-tokens.html) page provides a Basic/Bearer table by format.

Do not assume every client can send a bearer token. If a client only supports Basic, confirm how to use service account tokens per the documentation. Do not store tokens in committed files. Test with the exact client version and a least-privilege account; verify 401/403 responses at both Nexus and the reverse proxy.

### 7.2. Upstream Is More Than Just a URL

For Proxy repositories, evaluate the remote URL, upstream access permissions, credentials, rate limits, metadata/artifact access, TLS trust, routing rules, cache paths, and behavior during an upstream outage.

## 8. Reading Recipes in the Nexus UI

According to [Creating Repositories](https://help.sonatype.com/en/creating-repositories.html), administrators need appropriate privileges to create a repository; the UI requires selecting a format and repository type from the available options.

1. Open **Settings → Repositories → Create Repository** (Nexus One UI); Classic UI has an equivalent menu.
2. Select the target format.
3. Observe the recipes/types that appear: Proxy, Hosted, Group.
4. Select a recipe and read required/optional fields.
5. Record remote storage, blob store, member repositories, connector/endpoint, authentication, and cache settings.
6. Check which fields are hidden/unavailable due to edition/version.
7. Cancel if only inspecting; do not create a production repository before finalizing the design.

**The recipe list is evidence of what the running instance can actually do.** If it differs from the documentation, check edition/license, admin permissions, and version before drawing conclusions.

### 8.1. When a Recipe Does Not Appear

| Cause | How to Verify |
|---|---|
| Format does not support that type | Read the exact Formats row/column |
| Nexus version is too old | Check version and NEW IN notes |
| Insufficient edition/entitlement | Feature Matrix/license |
| User lacks repository-admin-add permission | Check repository admin privileges |
| Legacy/conflicting format plugin | Plugin compatibility/migration docs |
| UI filter or wrong format selected | Re-select the correct format |
| Documentation is for a different version | Use docs/API reference matching the release |

Do not create a Raw repository to bypass an unsupported format if clients require specialized protocols, metadata, authentication, or APIs. Raw does not automatically become a standard registry.

## 9. Design Examples by Requirement

### 9.1. APT: Hosted and Proxy, No Group

~~~text
apt-internal (hosted)
apt-ubuntu-proxy (proxy)
~~~

Because the Formats table currently has no Group for APT, consumers use the appropriate endpoint for each source or an intentionally designed external configuration layer; do not create an APT group by extrapolating from Maven. Verify distribution layout, Release/Packages metadata, signatures, and client source lists.

### 9.2. Terraform: Proxy and Hosted

Terraform in the Formats table has proxy and hosted, with no group. The design must distinguish module/provider sources needing a proxy from internal content needing hosted, while verifying the Terraform registry protocol and namespace/hostname mapping. Do not assume a Terraform group exists.

### 9.3. Raw: HTTP File Storage

Raw is a flexible format that does not enforce a mandatory package layout. You can use Raw hosted to distribute installers/binaries or Raw proxy to cache upstream files if supported by the version. The organization must define naming/versioning, metadata/manifests, SHA-256/signatures, upload/download permissions, cleanup/retention, and how CI publishes.

Do not call a Raw repository a Maven/npm/OCI registry: package managers do not automatically understand Raw's protocol.

### 9.4. Go and Conda: Version-Dependent Recipes

If Go Hosted or Conda Group is required, verify the minimum version on the format guide page before creating them. Test with the real client in a lab after upgrading; do not stop at seeing the overall format listed on Formats.

## 10. Matrix-Driven Repository Design Process

~~~mermaid
flowchart TD
  A["Identify ecosystem and client"] --> B["Check the Formats page"]
  B --> C["Choose Proxy / Hosted / Group"]
  C --> D{"Is Type supported?"}
  D -->|No| E["Separate URLs / supported solution / upgrade"]
  D -->|Yes| F["Check Feature Matrix and edition/license"]
  F --> G{"Sufficient entitlement?"}
  G -->|No| E
  G -->|Yes| H["Check version and recipe in instance"]
  H --> I{"Recipe and client compatible?"}
  I -->|No| E
  I -->|Yes| J["Design upstream, RBAC, storage, cache"]
  J --> K["Lab create/publish/resolve/verify"]
  K --> L["Review before production rollout"]
~~~

### 10.1. Design Sheet

~~~yaml
repositoryDesign:
  format: "conda"
  nexusVersion: "VERSION_FROM_INSTANCE"
  edition: "EDITION_FROM_LICENSE"
  client:
    tool: "conda"
    version: "VERSION_FROM_CLIENT"
  requiredTypes:
    - proxy
    - hosted
    - group
  matrixChecked: true
  recipeCheckedInInstance: true
  upstream:
    required: true
    url: "UPSTREAM_URL"
  auth:
    method: "AUTH_METHOD_SUPPORTED_BY_CLIENT"
  storage:
    blobStore: "BLOB_STORE_NAME"
  decision:
    status: "approved-for-lab"
    notes: "Production decision after validation."
~~~

This is an internal template, not a Nexus API payload. Do not put tokens or passwords in it. Only change the status to approved after checking the matrix, entitlement, recipes, and client.

## 11. Pre-Production Checklist

| Group | Check | Evidence |
|---|---|---|
| Format | Format exists on the Formats page | Format row and description |
| Repository type | Proxy/Hosted/Group matches columns | Support markers and recipe |
| Edition | Sufficient entitlement for features | Feature Matrix/license |
| Version | Recipe exists in the running version | Version and UI/API |
| Client | Package manager is supported | Lab resolve/publish commands |
| Protocol | URL/path/metadata match | Requests/logs and client results |
| Upstream | Remote URL/auth/TLS/rate-limit | Proxy test |
| Storage | Blob store/capacity/backup | Monitoring/restore test |
| RBAC | Correct roles for publish/read/delete | Permission tests |
| Cache | Suitable metadata/component/negative cache | Cache hit/miss/refresh test |
| Group | Format has group, clear member order | Group configuration |
| Security | Token, signature, SBOM/policy as required | CI secret handling and scans |
| Operations | Cleanup, monitoring, recovery, owner | Runbook and RTO/RPO |

## 12. Troubleshooting Misconfigured Format/Type Designs

| Symptom | Common Cause | Resolution |
|---|---|---|
| Proxy/Hosted/Group recipe not visible | Unsupported type, version/license, or missing privilege | Cross-check Formats and instance |
| Proxy created but cannot publish | Format only has Proxy or target is not Hosted | Check the Hosted column |
| Hosted exists but client cannot resolve | Wrong path/metadata/protocol/auth | Format-specific client guide |
| Client resolves directly but group fails | Group unsupported, wrong member order/permissions | Check Group column/config |
| Same format behaves differently across environments | Different Nexus versions, editions/plugins | Collect versions and entitlements |
| New recipe missing after upgrade | Incomplete upgrade, conflicting plugins | Startup logs and compatibility |
| 401/403 | Incompatible client auth method/role | Token matrix and RBAC |
| Proxy returns 404 despite package upstream | Remote path, metadata age, negative cache, routing | Check upstream/cache |
| Upload succeeds but consumer cannot see it | Published to wrong hosted, group missing member, metadata | Inspect hosted assets and group |
| Used Raw instead of standard registry | Client requires specialized protocol/layout | Use the dedicated format |
| Upgrade causes regression | Client/protocol/plugin/database compatibility | Lab upgrade and rollback |

### 12.1. Investigation Sequence

1. Record the Nexus version, edition/license, and client version.
2. Record the selected format, type, and recipe.
3. Check Formats to confirm whether the type is supported.
4. Check the Feature Matrix to confirm entitlement.
5. Check whether the UI/API exposes the corresponding recipe.
6. Read format-specific documentation and compatibility notes.
7. Reproduce with the real client in a lab.
8. Classify the failure: unsupported type, auth, path/protocol, upstream/cache, or storage.
9. Only make production changes after having test results and a rollback plan.

## 13. Hands-On Exercise: Reading the Matrix Before Designing

**Objective:** Choose the right repository type for different requirements.

### Exercise A — Compare APT and Terraform

1. Open the Formats page.
2. Identify Proxy/Hosted/Group support for APT.
3. Do the same for Terraform.
4. Write a topology that meets internal publishing and upstream caching needs.
5. Explain why you must not create a group for a format that lacks support.

### Exercise B — Version Gate for Go and Conda

1. Open the Go Repository page and note the NEW IN version for Hosted.
2. Open the Conda Repository page and note the NEW IN version for Group.
3. Compare with the lab's Nexus version.
4. Determine whether the needed recipes appear in the UI.
5. Write an action plan if the current version does not yet support them.

### Exercise C — Raw or Dedicated Format?

1. Simulate a requirement to store internal installers for HTTP download.
2. Design a Raw hosted repository with paths, checksums, and retention.
3. Simulate a requirement to publish a Maven dependency.
4. Compare why Raw cannot replace Maven hosted.
5. Identify which endpoint actual consumers call.

### Exercise D — Evidence Before Creating Production Repositories

Complete the design sheet in section 10.1, attaching links to the format matrix, feature matrix, format-specific pages, Nexus version, and client test outputs. Another reviewer must be able to reproduce the rationale for choosing Proxy/Hosted/Group.

### PASS Criteria

| Criterion | PASS When... |
|---|---|
| Format | Ecosystem/client/protocol correctly identified |
| Type | Proxy/Hosted/Group columns accurately read |
| Edition | Entitlement checked rather than inferred from another instance |
| Version | Version-dependent recipes recognized |
| Client | Resolve/publish tested using the actual tool |
| Protocol | Paths, metadata, and auth understood |
| Design | Topology matches requirements, no unsupported types created |
| Evidence | Documentation links and reviewable decision sheet provided |

## 14. Self-Check Questions

1. **How do format and repository type differ?** Format is protocol/layout; type is the Proxy/Hosted/Group role.
2. **Does a format appearing in the table mean it has all three types?** No, read each column.
3. **Does Formats replace the Feature Matrix?** No; one describes types by format, the other describes capabilities by edition.
4. **Why is the Nexus version needed?** Some newer recipes are only available starting from specific versions.
5. **From which version is Go Hosted noted as new?** 3.93.0 in current documentation.
6. **From which version is Conda Group noted as new?** 3.92.0 in current documentation.
7. **Does APT have a group according to the Formats table?** No.
8. **Does Terraform have a group according to the Formats table?** No.
9. **Can Raw replace a Maven/NuGet registry?** Not automatically; Raw does not provide specialized package protocols/metadata.
10. **If a recipe does not appear, is it definitely due to licensing?** No; it could be version, type, privileges, or plugins.
11. **Do all clients support Bearer tokens?** No; check the authentication table by format/client.
12. **Is a Proxy an upstream backup?** No; caches have age/retention, and upstream can modify/delete content.
13. **Does Group order matter?** Yes, Nexus searches members sequentially and returns the first match.
14. **What evidence is needed before production?** Format/type matrix, entitlement, recipe, client smoke test, RBAC, cache, and storage.
15. **When should you choose Raw?** When flexible file storage/serving is needed and you can define metadata, naming, and integrity yourself.

## Official References

- [Formats](https://help.sonatype.com/en/formats.html): list of formats and Proxy/Hosted/Group columns.
- [Nexus Repository Feature Matrix](https://help.sonatype.com/en/nexus-repository-feature-matrix.html): features by Community/Pro/Pro+.
- [Nexus Repository Tiers and Feature Availability](https://help.sonatype.com/en/nexus-repository-tiers-and-feature-availability.html): entitlement/edition.
- [Creating Repositories](https://help.sonatype.com/en/creating-repositories.html): repository creation workflow and privileges.
- [Repository Types](https://help.sonatype.com/en/repository-types.html): hosted/proxy/group behavior and member order.
- [Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html): fields varying by format/type.
- [Service Account Tokens](https://help.sonatype.com/en/service-account-tokens.html): authentication by format.
- [Create a Go Repository](https://help.sonatype.com/en/create-a-go-repository.html): Go Hosted new in 3.93.0.
- [Create a Conda Repository](https://help.sonatype.com/en/create-a-conda-repository.html): Conda Group new in 3.92.0.
- [Repository Management](https://help.sonatype.com/en/repository-management.html): repository management and privileges.

*Format names, support markers, entitlements, and recipes may change by release. Version examples are cited from current Sonatype documentation at the time of writing. Before creating production repositories, re-verify against the online matrix, feature matrix, and the UI/API of the exact Nexus instance.*
