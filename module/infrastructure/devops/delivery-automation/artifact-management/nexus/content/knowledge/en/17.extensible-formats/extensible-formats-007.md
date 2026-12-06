# Identifying Other Formats Such as Ansible, Alpine, and Hugging Face

## 1. Why Identify Extensible Formats?

An organization uses **Sonatype Nexus Repository** to manage Maven, npm, Docker, and build/release artifacts. When expanding into Linux infrastructure, automation, and machine learning, operations teams encounter diverse content types:

- **Ansible Collections** contain roles, modules, plugins, and automation content distributed via Ansible Galaxy.
- **Alpine packages** are `.apk` files alongside index metadata that `apk` uses to search and install packages for Alpine Linux.
- **Hugging Face models/datasets** consist of multiple large files, Git commit-based revisions, and APIs serving model or dataset downloads.

These formats cannot be operated like a plain file directory if clients require full metadata, APIs, authentication, and format integrity verification. Nexus can provide format-specific repositories to integrate with native tools. However, **each format has different capabilities**: not every format supports all of hosted, proxy, and group.

This lesson belongs to the **Extensible Formats** chapter in the Sonatype Nexus Repository operations module for managing, distributing, and controlling artifacts across the build/release pipeline. The direct focus is **identifying other formats such as Ansible, Alpine, and Hugging Face**.

After this lesson, you will be able to:

1. Identify the artifact types, clients, and protocols used by each format.
2. Distinguish hosted/proxy/group repository capabilities for Ansible, Alpine, and Hugging Face.
3. Choose the right endpoints for Ansible Galaxy, Alpine `apk`, and Hugging Face Hub clients.
4. Understand metadata/indexes, keys/signatures, revisions, tokens, and caching for each format.
5. Evaluate Nexus version, edition, and protocol limitations before designing.
6. Verify real package/model sources through Nexus instead of only confirming the UI or an HTTP endpoint responds.
7. Set up permissions, retention, CI/CD, and troubleshooting tailored to each content type.

> Hostnames, repository names, packages, and models in this lesson are examples. Capabilities, UI, endpoints, and client compatibility may vary by Nexus version and deployment. Verify against documentation for your exact version before applying.

## 2. Quick Identification Matrix

| Format | Ecosystem/Client | Primary Artifacts | Hosted | Proxy | Group |
| --- | --- | --- | --- | --- | --- |
| **Ansible** | Ansible Galaxy API v3, `ansible-galaxy` | Collection archive `.tar.gz` | Yes | Yes | Yes |
| **Alpine** | Alpine Package Keeper, `apk` | Package `.apk`, metadata index `.tar.gz` | Yes | Yes | Yes |
| **Hugging Face** | Hugging Face Hub, `hf`, `huggingface_hub` | Model/dataset files by repo and revision | No per current matrix | Yes | No per current matrix |

Sonatype provides Ansible and Alpine with hosted, proxy, and group; Hugging Face is currently described as a **proxy repository** to centralize access to models/datasets. Therefore, do not take the Ansible/Alpine model and apply it verbatim to Hugging Face. Exact capabilities also depend on the deployed Nexus version and edition. See [Formats](https://help.sonatype.com/en/formats.html), [Ansible Repositories](https://help.sonatype.com/en/ansible-repositories.html), [Alpine Repositories](https://help.sonatype.com/en/alpine-repositories.html), and [Hugging Face Repositories](https://help.sonatype.com/en/hugging-face-repositories.html).

### 2.1. Version Milestones to Know

| Feature | Milestone Published by Sonatype Docs | Notes |
| --- | --- | --- |
| Ansible repository format | Nexus Repository 3.93.0 | Ansible Galaxy v3 integration; docs state `ansible-galaxy` 2.9+ compatibility |
| Alpine repository format | Nexus Repository 3.93.0 | Supports APK hosted/proxy/group, metadata generation, and RSA key management |
| Hugging Face proxy | Nexus Repository 3 | Proxies models/datasets; verify support for specific APIs |
| Hugging Face Bearer token auth | Nexus Repository 3.95.0 and later | Client and token configuration must be compatible |
| Hugging Face Xet | Current docs note under development/coming soon | Do not assume all Xet flows work through the proxy yet |

These milestones reflect what is published in format documentation. Before deploying, verify your running version, release notes, feature matrix, and deployment type (self-hosted vs. Cloud). See [Ansible](https://help.sonatype.com/en/ansible-repositories.html), [Alpine](https://help.sonatype.com/en/alpine-repositories.html), and [Hugging Face](https://help.sonatype.com/en/hugging-face-repositories.html).

### 2.2. Choose by Data Flow, Not Just File Extension

A `.tar.gz` file could be an Ansible Collection or an archive without format metadata. A `.apk` file is an Alpine package requiring properly formatted indexes/signatures. A `.safetensors` file may be a model artifact served by the Hugging Face Hub API. **File extensions alone are insufficient to identify a repository format.**

Ask:

- What is the client tool?
- Which API/paths does the client access?
- What metadata must the server generate or serve?
- Where do authentication and authorization occur?
- Is the artifact identified by collection/version, package/version, or model repository/revision/file?
- Is proxy, hosted, or only upstream caching needed?

## 3. Ansible Galaxy Collections

### 3.1. What Is a Collection?

An Ansible Collection is a distribution unit for automation content. A collection can contain roles, playbooks, modules, plugins, filters, lookups, or callback plugins, plus metadata describing namespace, collection name, version, dependencies, documentation, and supporting content.

Collection names typically take the form:

~~~text
namespace.collection
~~~

Illustrative examples:

~~~text
acme.platform
community.general
~~~

Collections are packaged as `.tar.gz` archives following the Ansible Galaxy structure. This is not a PyPI package or Maven component simply because its contents are stored as an archive.

### 3.2. Nexus Supports Ansible Galaxy v3

Nexus supports Ansible Galaxy **API v3** to integrate with the `ansible-galaxy` command. Sonatype documentation notes Ansible support starting in Nexus Repository 3.93.0 across Community/Pro and Cloud editions. Documentation also cites compatibility with `ansible-galaxy` 2.9 and later, along with hosted, proxy, and group repository types. [Sonatype Ansible Repositories](https://help.sonatype.com/en/ansible-repositories.html)

| Repository Type | Usage for Ansible |
| --- | --- |
| Hosted | Store internal collections published by automation teams |
| Proxy | Cache collections from upstream Galaxy or configured servers |
| Group | Aggregate multiple Ansible Galaxy repositories behind a single read URL |

Example naming:

~~~text
ansible-hosted
ansible-galaxy-proxy
ansible-automation-group
~~~

Flow:

~~~mermaid
flowchart LR
  CI["CI publisher"] -->|"publish collection"| H["ansible-hosted"]
  User["Developer / automation runner"] -->|"ansible-galaxy install"| G["ansible-automation-group"]
  G --> H
  G --> P["ansible-galaxy-proxy"]
  P --> U["Galaxy upstream"]
~~~

Publishers need the hosted upload endpoint. Consumers use the group's Galaxy API read endpoint. Do not publish collections to the group just because runners use that URL for installation.

### 3.3. Configuring the Ansible Client

Depending on your Nexus model and actual endpoints, servers can be configured in `ansible.cfg`:

~~~ini
[galaxy]
server_list = nexus_internal, nexus_public

[galaxy_server.nexus_internal]
url = https://nexus.example.internal/repository/ansible-automation-group/
token = <token-from-secret-store>

[galaxy_server.nexus_public]
url = https://galaxy.ansible.com/
~~~

This is an illustrative configuration. The API URL required by Ansible Galaxy v3 may be exposed by Nexus as a base URL; obtain the exact endpoint from repository configuration and version documentation rather than guessing paths. For environments permitting only approved sources, remove public servers from the list or lock sources via organizational policy.

Never commit real tokens to `ansible.cfg`. Token authentication is documented as supported in Sonatype's Ansible guide; service account tokens and exact Basic/Bearer delivery must align with both Nexus and client configurations. See [Ansible Repositories](https://help.sonatype.com/en/ansible-repositories.html) and [Service Account Tokens](https://help.sonatype.com/en/service-account-tokens.html).

### 3.4. Installing Collections via Group

Example:

~~~bash
ansible-galaxy collection install acme.platform \
  --server https://nexus.example.internal/repository/ansible-automation-group/
~~~

Pinning a version:

~~~bash
ansible-galaxy collection install acme.platform:2.4.0 \
  --server https://nexus.example.internal/repository/ansible-automation-group/
~~~

Collection names and versions are illustrative. If using `server_list` in `ansible.cfg`, you can reference server names per your CLI version and config. Verification:

~~~bash
ansible-galaxy collection list
ansible-galaxy collection verify acme.platform
~~~

Verification depends on collection metadata/signatures and tooling. The `list` command shows installed collections in the environment; it does not prove the collection was downloaded from Nexus. To verify the source, inspect verbose output and Nexus request logs.

### 3.5. Publishing Internal Collections

A collection project typically includes `galaxy.yml` with namespace, name, version, and description. Build archive:

~~~bash
ansible-galaxy collection build
~~~

This outputs a collection archive in the current directory. Before publishing, verify namespace, name, and version have correct ownership; dependencies are pinned or appropriately constrained; intended roles/modules/plugins are included in the archive; no secrets, environment files, or internal CI data are packaged; and the version has been tested.

Nexus hosted stores and serves internal collections. Obtain the exact upload method from Sonatype's Ansible Repository guide for your Nexus release and the created upload endpoint. If the client/API supports the corresponding publish command, inspect the response and confirm the collection appears in hosted before asking consumers to install from the group. Never use group/proxy endpoints as write targets.

### 3.6. Ansible Metadata and Dependencies

Collection metadata matters because the Ansible Galaxy client needs namespace/name/version, dependencies, and collection file/endpoint locations. When errors occur:

- Wrong base URL or API path can cause clients to receive 404 even while the repository is Online.
- A collection present in hosted will not be found if the group lacks the hosted member.
- Valid tokens lacking read/upload privileges still return 403.
- Missing dependency collections in the group can cause installation to fail after locating the main collection.
- Unrefreshed version metadata or stale proxy caches can hide new releases.

Investigate both the primary collection and its dependencies rather than stopping at an HTTP 200 endpoint check.

## 4. Alpine Linux APK Repositories

### 4.1. What Is APK?

Alpine Linux uses **Alpine Package Keeper (`apk`)** to install and manage packages. Package files typically have the extension:

~~~text
.apk
~~~

Repositories also serve metadata indexes so clients can look up package names/versions/dependencies. Nexus supports the Alpine repository format starting in **3.93.0**, covering hosted, proxy, and group in Community/Pro. The format supports `.apk` packages and `.tar.gz`-extension metadata; Nexus can generate metadata for hosted and aggregate multiple repositories behind a group endpoint. [Alpine Repositories](https://help.sonatype.com/en/alpine-repositories.html)

### 4.2. Alpine Repository Types

| Type | Role |
| --- | --- |
| Hosted | Store internal Alpine packages, generate repository metadata |
| Proxy | Access/cache upstream Alpine mirrors |
| Group | Combine Alpine repositories of matching scope under one client endpoint |

Example:

~~~text
alpine-hosted
alpine-v3.20-main-proxy
alpine-v3.20-community-proxy
alpine-v3.20-group
~~~

Names are examples. Separate repositories or groups can serve different channels/branches; avoid arbitrarily mixing packages from incompatible Alpine versions behind the same endpoint.

### 4.3. URLs Include Version and Channel

Alpine URLs in Nexus typically take the form:

~~~text
https://<nexus-host>/repository/<repository-name>/<alpine-version>/<channel>
~~~

Examples:

~~~text
https://nexus.example.internal/repository/alpine-v3.20-group/v3.20/main
https://nexus.example.internal/repository/alpine-v3.20-group/v3.20/community
~~~

Here `nexus-host` is the published Nexus hostname/port; `repository-name` is the Alpine repository or group name; `alpine-version` is e.g. `v3.20` or `edge`; and `channel` is e.g. `main` or `community` matching upstream structure.

Do not use paths for a different version/channel. APK packages generally depend on Alpine release, architecture, and repository channel.

### 4.4. Configuring the apk Client

In Alpine Linux, the repository list typically resides in:

~~~text
/etc/apk/repositories
~~~

Example:

~~~text
https://nexus.example.internal/repository/alpine-v3.20-group/v3.20/main
https://nexus.example.internal/repository/alpine-v3.20-group/v3.20/community
~~~

After updating configuration:

~~~bash
apk update
apk search curl
apk add curl
~~~

- `apk update` refreshes metadata indexes.
- `apk search` searches packages via repository metadata.
- `apk add` installs packages and dependencies.

These commands must run on a compatible Alpine image/host with valid TLS certificates and read permissions on the endpoint. Package search results do not prove which member supplied an installed package; inspect repository configuration, Nexus logs, and package metadata when auditing.

### 4.5. RSA Signing Keys and Package Integrity

A key operational aspect of Alpine is package/index signature verification. Nexus supports managing multiple RSA key pairs and assigning keys per Alpine repository to support integrity. Depending on configuration, clients must trust the matching public key before updating/installing packages.

High-level flow:

~~~mermaid
flowchart LR
  N["Nexus Alpine repository"] -->|"APKINDEX + signature"| C["Alpine apk client"]
  N -->|"Package .apk"| C
  K["Public signing key"] --> T["/etc/apk/keys/"]
  T --> C
  C --> V["Verify trust/integrity"]
  V --> I["Install package"]
~~~

On clients, public keys are placed in the trusted keys directory, typically:

~~~text
/etc/apk/keys/
~~~

Once the right key is present, update indexes and install packages per procedure. Never use `--allow-untrusted` as a default workaround to bypass signature errors; that flag skips trust checks and weakens package integrity protection. See [Configure Alpine with Nexus](https://help.sonatype.com/en/configure-alpine-with-nexus.html).

Notes:

- Private signing keys must be strictly protected and never placed in images or source repositories.
- Public keys must be distributed via trusted channels and tied to exact repositories/owners.
- When rotating keys, plan a transition so clients trust the new key before the repository begins signing with it.
- Do not confuse TLS certificates with APK signing keys. TLS secures transport; package/index signing keys verify content per the APK mechanism.
- Cross-check signatures/metadata from the exact source and verify architecture/version before installing.

### 4.6. apk-tools Compatibility

Sonatype documentation notes compatibility testing with Alpine Linux 3.17+ and `apk-tools` 2.12.14+; older combinations may encounter metadata format errors. When clients report package file format errors, record the Alpine version and `apk-tools` version before concluding Nexus is serving corrupt files. Check compatibility docs for your deployed Nexus version before upgrading clients or servers. [Configure Alpine with Nexus](https://help.sonatype.com/en/configure-alpine-with-nexus.html)

## 5. Hugging Face Hub Repositories

### 5.1. Models, Datasets, and Revisions

Hugging Face Hub stores multiple content types:

- **Models:** weights, tokenizer files, configuration, model cards, and supporting files.
- **Datasets:** data, scripts/configuration, and metadata to load datasets.
- **Spaces:** demo/applications integrated with models and datasets.

A model repository can contain many large files, e.g.:

~~~text
config.json
tokenizer.json
model.safetensors
model-00001-of-00004.safetensors
model-00002-of-00004.safetensors
README.md
~~~

A repository can have multiple revisions/branches/tags and commit hashes. Thus, a model name alone cannot reliably reproduce exact contents used. Record repository ID, revision/commit hash, file names, file sizes, and hashes/digests when available.

### 5.2. Nexus Supports Hugging Face as a Proxy

Current Sonatype documentation describes Nexus Repository 3 as supporting **proxying Hugging Face models and datasets** in self-hosted Community/Pro and Cloud. The current format matrix marks Hugging Face as **proxy**, with no hosted/group. This means Nexus can centralize access and cache Hub content via a proxy; do not assume Hugging Face works like Ansible/Alpine where you can publish models into hosted or aggregate into groups. See [Hugging Face Repositories](https://help.sonatype.com/en/hugging-face-repositories.html) and [Formats matrix](https://help.sonatype.com/en/formats.html).

Example proxy name:

~~~text
huggingface-models-proxy
~~~

Use the endpoint displayed by Nexus after creating the repository rather than guessing paths. When the proxy needs access to private/gated models, configure upstream credentials and appropriate Nexus permissions.

### 5.3. Hugging Face Git Revisions and Caching

Hugging Face repositories use Git revision identities. Nexus preserves Git commit hashes when caching different repository revisions, distinguishing content versions. When downloading, pin specific revisions instead of relying on moving branches like `main`.

Reference metadata to record:

| Field | Example |
| --- | --- |
| Repository ID | `acme/vision-model` |
| Revision | Approved commit hash |
| File | `model.safetensors` |
| Task/model family | Classification, embedding, generation, etc. |
| Size | Actual downloaded size |
| Hash | SHA-256 or governed checksum |
| Nexus proxy | Repository name used |
| Cache state | Initial fetch or cache hit |
| Access identity | Service account/consumer role |

Do not treat the `main` branch as an immutable version. A commit hash identifies a revision, though file bytes and access policies must still be verified.

### 5.4. Configuring Bearer Tokens

Sonatype documentation notes Hugging Face Bearer token authentication is supported starting in Nexus Repository **3.95**. Therefore, before using tokens, confirm the Nexus version meets the milestone; proxy repository and identities are properly configured; the token has upstream read rights for the model/dataset if required; clients send tokens to Nexus endpoints using mechanisms supported by Hugging Face tooling; and tokens are never placed in Git, Docker images, or logs.

On older versions, do not assume Bearer authentication is supported merely because the Hugging Face CLI can log in to Hugging Face Hub. Use authentication methods supported by both Nexus and the client. [Hugging Face Repositories](https://help.sonatype.com/en/hugging-face-repositories.html)

### 5.5. Client Configuration and Endpoint Verification

Hugging Face clients/libraries provide mechanisms to set Hub endpoints; environment variable names and credential passing depend on library version. During deployment, follow **Configure Hugging Face with Nexus** and **Hugging Face CLI Usage** in Sonatype docs for your exact Nexus version. Copy the proxy endpoint from the UI, then configure the client using variables/options supported by your `huggingface_hub` version.

Conceptual example:

~~~bash
# Illustrative endpoint: replace with the Hugging Face proxy URL published by Nexus.
export HF_ENDPOINT="https://nexus.example.internal/repository/huggingface-models-proxy"

# Check client command and revision syntax for your huggingface_hub version.
hf download acme/vision-model config.json --revision <commit-hash>
~~~

If your CLI version does not recognize `HF_ENDPOINT` or requires endpoint configuration through another API, follow the client's documentation. Do not assume every request—especially tree/snapshot APIs and multi-file downloads—is supported across every Nexus/`huggingface_hub` version.

### 5.6. Xet and Protocol Limitations

Hugging Face uses Xet for certain large-file transfer flows. Current Sonatype documentation states Hugging Face Xet support is under development/coming soon. Therefore, before upgrading `huggingface_hub` or relying on repos/models using Xet transport, check compatibility matrices and release notes for your deployment. If metadata endpoints succeed while large file downloads fail, distinguish tree/snapshot APIs, redirects, Xet transport, and proxy caching.

Do not claim "Hugging Face models proxy fine" means every API, large file, LFS/Xet flow, and client version works. Test actual workload files, pinned revisions, and representative sizes. [Hugging Face Repositories](https://help.sonatype.com/en/hugging-face-repositories.html)

## 6. Lifecycle Comparison of the Three Formats

| Criterion | Ansible | Alpine | Hugging Face |
| --- | --- | --- | --- |
| Primary unit | Collection | APK package | Model/dataset repository file |
| Client | `ansible-galaxy` | `apk` | `hf`/`huggingface_hub` |
| Metadata | Galaxy collection metadata/API | `APKINDEX` and package metadata | Hub API, repo tree, revision |
| Integrity | Collection archive/signature per supported flow | RSA keys/signatures and APK verification | Git commit revision, checksum/file integrity |
| Hosted | Yes | Yes | No per current matrix |
| Proxy | Yes | Yes | Yes |
| Group | Yes | Yes | No per current matrix |
| Internal publishing | Hosted collection | Hosted APK package | Needs storage/publishing flow outside Nexus HF proxy |
| Key concerns | Collection dependencies and Galaxy API | Version/channel/architecture/signing keys | Large files, revisions, gated access, Xet/API support |

### 6.1. Choosing Repository Types by Requirement

- To **publish internal collections** and install from multiple Ansible sources, design hosted + proxy + group.
- To **mirror Alpine packages**, cache upstreams via proxy; for internal packages, use hosted; group suits unified `apk` endpoints per version/channel.
- To **cache models/datasets from Hub**, use a Hugging Face proxy and pin commits. To store internally trained model artifacts, evaluate other suitable formats/repositories or dedicated object/model registries; do not assume Nexus Hugging Face proxy is a hosted model registry.

## 7. Repository Creation and Operational Standardization Workflow

### 7.1. Pre-Creation Preflight

| Question | Significance |
| --- | --- |
| Which Nexus version? | Determines Ansible/Alpine/HF capabilities and supported APIs |
| Self-hosted or Cloud? | Features, network routes, and admin privileges may differ |
| Which edition? | Check format/enterprise support matrix |
| Client/tool version? | Ansible 2.9+, compatible `apk-tools`, Hugging Face Hub library |
| Which upstream? | Galaxy server, Alpine mirror, Hugging Face Hub, or private registry |
| Repository type? | Hosted/proxy/group matching actual capabilities |
| Auth type? | Token/Basic/anonymous per format and client |
| Trust/integrity? | Signatures, public keys, revision hashes, TLS |
| Data size/lifecycle? | Small collections, APKs, multi-GB models |
| Owner and consumers? | Upload, read, retention permissions, and incident contact |

### 7.2. Creating Repositories by Format

In Administration → Repositories (menu names may vary by Nexus version):

1. Select Create repository.
2. Select the matching format: Ansible, Alpine, or Hugging Face.
3. Select a type supported by that format and matching requirements.
4. Choose a name reflecting upstream, version/channel, or namespace.
5. For proxy, enter remote storage/upstream and source authentication if required.
6. For Alpine hosted, configure keys/signing and metadata per guidelines.
7. For Ansible hosted, establish namespace/version conventions and collection publish workflows.
8. For Hugging Face, configure proxy, access credentials, and model/dataset scope.
9. Verify Blob Store, network/TLS, and read/write permissions.
10. Save the repository, verify Online status, and test with the native client.

Do not copy Maven/NuGet fields onto new formats. Each format has distinct metadata, endpoints, and client access patterns.

### 7.3. Group Structure and Trust Boundaries

Ansible/Alpine groups should contain only members of the same format and trust scope. For example, do not mix Alpine `v3.20/main` with `edge/community` behind one shared endpoint if consumers should not receive mixed releases/channels.

Similarly, an Ansible group should not merge sensitive internal collections with unapproved upstream servers when namespaces could collide. Groups consolidate endpoints, but do not automatically enforce a source of truth or prevent dependency confusion.

Hugging Face proxy has no group in the current matrix, so uniting multiple HF upstreams under one URL must be solved through proxy/client config or other supported architectures rather than assuming a group exists.

## 8. Authentication and Authorization by Format

### 8.1. Three Identity Layers

A proxy workflow can involve:

~~~text
Client → Nexus:
  Consumer identity/token, permission to read Nexus repository

Nexus → Upstream:
  Nexus proxy credentials, permission to read upstream

Publisher → Nexus hosted:
  Publisher identity, permission to upload to target repository
~~~

Never reuse one admin credential across all three flows. Nexus service account tokens have differing Basic/Bearer support across formats and clients; consult the official support table. For example, current docs note Alpine and Ansible support Basic per standard clients, while Hugging Face supports Bearer from Nexus 3.95. See [Service Account Tokens](https://help.sonatype.com/en/service-account-tokens.html).

### 8.2. Recommended Permissions

| Role | Ansible | Alpine | Hugging Face |
| --- | --- | --- | --- |
| Consumer | Read group | Read group | Read proxy |
| Internal publisher | Upload hosted collection | Upload hosted package | Do not publish to HF proxy |
| Proxy operator | Manage upstream/proxy | Manage mirrors, channels, and keys | Manage upstream/tokens |
| Security/key owner | Collection trust/signing per flow | RSA private/public key lifecycle | Hub tokens, revision approval |
| Cleanup/operator | Retention by collection/version | Retention by package/release | Cache policy and disk usage |

Grant least-privilege read/write rights. Delete permissions and key/proxy URL changes must require separate approval. A consumer service account does not need rights to modify repositories or publish artifacts.

## 9. Metadata, Integrity, and Source Provenance

### 9.1. Ansible

Verify namespace, collection name, version, dependencies, and archives. When release pipelines produce checksums/signatures, retain them alongside pipeline/build records. Compare collection archives downloaded via hosted/group against the pre-upload built archive.

### 9.2. Alpine

Verify Alpine version and channel; package name/version/release; architecture; corresponding `APKINDEX`; RSA signing keys and index/package signatures per flow; and hashes of downloaded `.apk` files.

Never use `--allow-untrusted` as an operational fix to bypass signature errors. If clients do not trust public keys, investigate key distribution and repository assignments.

### 9.3. Hugging Face

Verify repository ID and owner; pinned revision/commit hash; file list and file sizes; hashes of critical files if provided by workflow; gated/private access policies; upstream tokens and Nexus consumer identities; and client version/API endpoints and download methods.

A model card or model name does not authenticate weight bytes. For production inference, record revisions and hashes to trace exact deployed files.

## 10. Caching, Performance, and Retention

### 10.1. Workload Characteristics

| Format | Transfer Profile | Cache Impact |
| --- | --- | --- |
| Ansible | Collection archives are typically smaller than models; metadata and dependency lookups matter | Caching prevents runners from calling Galaxy repeatedly |
| Alpine | Many small packages, indexes by version/channel/architecture | Metadata freshness and package caching affect `apk update/add` |
| Hugging Face | Model/dataset files can be very large across many shards | Disk, bandwidth, concurrency, and revision-aware caching are critical |

### 10.2. Cache Hits Do Not Prove Upstream Health

If a collection/APK/model file is already cached, clients can download it while upstream suffers auth/network failures. Test cache misses using uncached artifacts/revisions in a lab to confirm actual outbound connectivity.

Never purge production caches just to test. For Hugging Face, a single model has many shards and huge files; mass cache misses can impose heavy load on upstream and Nexus storage.

### 10.3. Artifact-Aware Retention

- Ansible collection versions used by playbooks may need retention to reproduce automation.
- Alpine packages referenced by base images or release branches may need retention across support windows.
- Hugging Face model revisions running in production must be protected for rollback and inference reproducibility.

Do not rely solely on recent download counts. Retention must consider active consumers, locks/revisions, current deployments, backups, rollbacks, and audit obligations.

## 11. Troubleshooting by Format

| Symptom | Ansible | Alpine | Hugging Face |
| --- | --- | --- | --- |
| 404 | Wrong Galaxy API base URL, missing collection, group lacks member | Wrong version/channel path, or missing `APKINDEX`/package | Wrong repo ID, revision, or proxy endpoint |
| 401 | Wrong client token/credentials or incompatible realm/auth | Wrong token/credentials or anonymous policy | Wrong Hub/Nexus token, Bearer unsupported on version |
| 403 | Identity lacks read/upload permission | Missing read/write permission or key policy | Hub gated access, Nexus RBAC, or token scope |
| Metadata error | Galaxy v3 response/dependency/version | `APKINDEX` mismatch with package/channel | Incomplete repo tree/API/revision response |
| Install/download error | Collection dependency or incomplete archive | `apk-tools`/client compatibility, signature | Large files, redirects, revision/API, or Xet transport |
| Cache miss failure | Nexus cannot reach Galaxy upstream | Nexus cannot reach Alpine mirror | Nexus proxy cannot fetch Hub files |
| Integrity/signature | Archive hash/signature per flow | RSA trust key and APK verification | Commit/hash and file integrity |
| Wrong version | Collection version/dependency constraint | Alpine release/channel/architecture | Moving branch changed, revision unpinned |

### 11.1. Hop-by-Hop Investigation

**Client → Nexus**

- Are the endpoint and path right?
- Is the TLS certificate valid?
- Does the client send auth using the expected method?
- Does the identity have read/upload permission?
- Is the metadata request or binary file failing?

**Nexus repository**

- Is the repository Online?
- Are format and type accurate?
- Are hosted/proxy/group members configured?
- Are metadata/indexes generated/updated?
- Could caches hold not-found entries or stale metadata?
- Are signing keys/tokens/upstream credentials accurate?

**Nexus → upstream**

- Do DNS/TCP/TLS work from Nexus's environment?
- Does upstream require tokens or IP allowlisting?
- Are there redirects to other hosts?
- Are there rate limits, quotas, or file size limits?
- Do the model/revision/package actually exist and remain accessible?

### 11.2. Client-Specific Failures

Record client version and environment:

- `ansible-galaxy --version`
- Alpine release and `apk --version`
- `hf --version` or `huggingface_hub` version
- Redacted endpoint URL.
- Repository/group used.
- Revision/collection/package/version.
- HTTP status and timestamp.
- Nexus logs alongside cache state.

Do not upgrade the server or alter security realms before identifying the client version and specific failing request.

## 12. CI/CD and Publish/Consume Workflows

### 12.1. Ansible Pipeline

~~~text
Checkout collection source
  → lint/test roles, modules, playbooks
  → validate galaxy.yml and dependencies
  → ansible-galaxy collection build
  → upload archive to Ansible hosted
  → test install via Ansible group
  → verify version/content
  → record commit, archive hash, and pipeline ID
~~~

### 12.2. Alpine Pipeline

~~~text
Build package in matching Alpine environment
  → verify package metadata and dependencies
  → sign with managed key
  → publish .apk to Alpine hosted
  → verify metadata/index and signatures
  → apk update/add from group on test image
  → record package/version/architecture/key ID
~~~

Package-signing private keys must never live in source repositories. Use secret/key management, access controls, and controlled rotation.

### 12.3. Hugging Face Pipeline

Nexus HF is currently a proxy per the format matrix. A model consumption workflow can:

~~~text
Select reviewed model/revision
  → record model ID, commit hash, and file list
  → point Hugging Face client to Nexus proxy
  → supply read-only credentials
  → download files/shards
  → verify hashes, sizes, and metadata
  → record revision, Nexus endpoint, client version, and pipeline ID
  → save deployment manifest for reproducibility/rollback
~~~

If publishing organization-trained models, do not try uploading to a Hugging Face proxy as if it were hosted. Evaluate object storage or artifact/model registries supporting uploads/versioning.

### 12.4. Quality and Provenance

Every pipeline should retain at least:

| Field | Ansible | Alpine | Hugging Face |
| --- | --- | --- | --- |
| Artifact identity | `namespace.collection:version` | `package/version/release/arch` | `repo ID + commit revision` |
| Source | Source control/upstream Galaxy | Build repo/upstream mirror | Hugging Face Hub |
| Destination | Hosted/group URL | Hosted/group URL | Proxy endpoint |
| Integrity | Archive hash/signature if any | APK/index signatures and hashes | Commit/hash/file manifest |
| Client version | `ansible-galaxy` | `apk`/`apk-tools` | `hf`/`huggingface_hub` |
| Pipeline | Build/test/publish ID | Build/sign/publish ID | Model approval/download ID |
| Owner | Automation team | OS/platform team | ML/model owner |

Do not treat downloading through Nexus as proof that an artifact has been reviewed. Combine source checks, signatures/hashes, license checks, vulnerability/malware reviews, and owner approvals commensurate with risk.

## 13. Hands-On Exercise: Identifying and Testing Three Formats

### 13.1. Lab Scenario

A Nexus lab has been upgraded to a version supporting all formats in scope. The operator provides:

~~~text
ansible-hosted
ansible-proxy
ansible-group

alpine-hosted
alpine-proxy
alpine-group

huggingface-proxy
~~~

Names are examples; verify format capabilities before creating real repositories.

### 13.2. Part A — Ansible

1. Verify Ansible format and hosted/proxy/group types.
2. Inspect the proxy's upstream Galaxy URL.
3. Install a known public collection via the group.
4. Build an internal lab collection.
5. Publish to hosted via the endpoint/API guided by Nexus.
6. Install the internal collection via the group and verify namespace/name/version.
7. Test a consumer lacking read privilege and a publisher lacking write privilege.

Sample commands:

~~~bash
ansible-galaxy collection install community.general \
  --server https://nexus.example.internal/repository/ansible-group/

ansible-galaxy collection list
~~~

### 13.3. Part B — Alpine

1. Verify Alpine hosted/proxy/group and matching version/channel.
2. Add the group URL to `/etc/apk/repositories` on an Alpine test image.
3. Add the repository's public signing key to `/etc/apk/keys/` if using signed metadata.
4. Run `apk update` and `apk search`.
5. Install a test package.
6. Verify package/version/architecture and signatures.
7. Intentionally test a wrong channel or missing public key in the lab to recognize the errors.

Sample repository URL:

~~~text
https://nexus.example.internal/repository/alpine-group/v3.20/main
~~~

### 13.4. Part C — Hugging Face

1. Verify the Nexus version supports Hugging Face proxy and required authentication.
2. Create a proxy pointing upstream per version instructions.
3. Choose a small public model or test metadata file to confirm the endpoint.
4. Configure the Hugging Face client with the published proxy endpoint.
5. Pin a commit revision instead of using a moving branch.
6. Download a file, recording revision, size, and SHA-256.
7. Test a gated/private model only in an authorized environment using a provisioned read-only token.
8. Check API/large-file/Xet limitations for your client version; document what is unsupported.

Never use models with unapproved licenses or access conditions in an enterprise lab.

### 13.5. Acceptance Matrix

| Criterion | Ansible | Alpine | Hugging Face |
| --- | --- | --- | --- |
| Right format | Ansible Galaxy | Alpine/APK | Hugging Face |
| Right capabilities | Hosted/proxy/group | Hosted/proxy/group | Proxy |
| Client access | `ansible-galaxy` | `apk` | `hf`/`huggingface_hub` |
| Working metadata | Galaxy v3 collection metadata | `APKINDEX` | Hub API/revision |
| Artifact downloaded | Collection archive | `.apk` | Model/dataset file |
| Integrity verified | Archive hash/signature if any | RSA/index/package trust | Commit and hash/file manifest |
| Right auth | Token/anonymous per policy | Token/anonymous per policy | Basic/Bearer per Nexus version |
| Source recorded | Collection version/source | Release/channel/arch/source | Repo ID/commit/source |
| Cache miss test | Galaxy upstream | Alpine mirror | Hub model/file |
| Owner/retention | Automation team | OS/platform team | ML/model owner |

### 13.6. Evidence Sheet

~~~text
Nexus version/edition/deployment:
Repository format:
Repository name/type:
Client name/version:
Public endpoint (redacted):
Upstream:
Repository/group members:
Identity/role:
Metadata/index result:
Artifact identity:
Revision/version/channel/architecture:
Downloaded filename(s):
Size:
SHA-256 or signature verification:
Cache hit/miss:
Nexus log evidence:
Client result:
Known limitations:
Owner:
Reviewer/date:
~~~

## 14. Self-Assessment Questions

1. How does an Ansible Collection differ from an ordinary `.tar.gz` archive?
2. Which API does Nexus support to integrate with the Ansible Galaxy CLI?
3. Why can an Ansible group unify the collection installation endpoint?
4. What role does `APKINDEX` serve in an Alpine repository?
5. Why must Alpine clients trust the repository's public RSA key?
6. What is the difference between a TLS certificate and a package/index signing key?
7. Which components must an Alpine URL contain to avoid mixing versions/channels?
8. Why should you check the `apk-tools` version when encountering metadata errors?
9. What files can a Hugging Face model repository contain, and why do revision hashes matter?
10. According to the current capability matrix, which repository types does Nexus support for Hugging Face?
11. Which Nexus milestone does Sonatype cite for Hugging Face Bearer token authentication?
12. Why cannot a Hugging Face proxy be treated as a hosted model registry?
13. What can cause metadata/APIs to succeed while large model files fail?
14. Why doesn't a cache hit prove upstream is healthy?
15. What information must be retained in CI to reproduce a deployed collection, Alpine package, or model revision?

**Completion criteria:** learners can identify the structures and protocols of Ansible Collections, Alpine APK, and Hugging Face models/datasets; accurately distinguish hosted/proxy/group for each format; configure native clients against the right Nexus endpoints; verify metadata, integrity, authentication, and caching; and record versions, sources, and support limitations before onboarding into CI/CD.
