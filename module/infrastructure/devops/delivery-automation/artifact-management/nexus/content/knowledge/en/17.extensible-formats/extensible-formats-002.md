# Managing Helm Charts and Distinguishing Helm Repositories from OCI Artifacts

> **Chapter:** Extensible Formats  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS  
> **Scope:** Packaging, storing, proxying, sharing, and releasing Helm charts using traditional Helm repositories and OCI registries in Sonatype Nexus Repository; integrating Helm CLI, Kubernetes CI/CD, provenance, digests, permissions, retention, and troubleshooting. Repository names, URLs, and charts in examples are hypothetical.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain a Helm chart as a Kubernetes deployment package consisting of Chart.yaml, values, templates, dependencies, and metadata.
2. Distinguish a **traditional Helm repository** (index.yaml + .tgz chart archives) from an **OCI registry** (manifest, config, and layer descriptors).
3. Select the right Nexus recipe and URL for each model.
4. Create Helm hosted, proxy, and group repositories; understand version limits, especially that Helm group is available from Nexus 3.92.
5. Package, upload, index, search, and install charts using the Helm CLI.
6. Log in and push/pull charts via OCI when Nexus supports the appropriate OCI repository.
7. Manage versions, provenance/signatures, digests, dependencies, promotion, rollback, and retention.
8. Verify permissions, caches, chart sources, and errors when migrating from Helm repositories to OCI.

**Core message:** A Helm chart is a deployment artifact. A traditional Helm repository distributes chart archives over HTTP with a metadata index; an OCI registry distributes charts as OCI artifacts via the Distribution API. Both models share the purpose of storing/sharing charts but differ in protocol, identification, URLs, metadata, and client workflows.

## 2. What Is a Helm Chart?

Helm is a package manager for Kubernetes. A chart describes an application using templates and configuration values. Helm renders templates into Kubernetes manifests and installs/upgrades releases in a cluster.

Sample chart structure:

```text
billing-api/
├── Chart.yaml
├── values.yaml
├── values.schema.json
├── charts/
│   └── (dependency archives, if vendored)
├── templates/
│   ├── deployment.yaml
│   ├── service.yaml
│   ├── ingress.yaml
│   ├── serviceaccount.yaml
│   ├── _helpers.tpl
│   └── NOTES.txt
├── crds/
└── README.md
```

| Component | Role |
|---|---|
| Chart.yaml | Chart name, version, appVersion, dependencies, and metadata |
| values.yaml | Default configuration values |
| values.schema.json | Validates values structure and data types |
| templates/ | Templates generating Deployment, Service, ConfigMap, Ingress, etc. |
| charts/ | Vendored/packaged dependencies |
| crds/ | CustomResourceDefinitions with Helm-specific handling rules |
| README.md | Documentation for chart users |
| Chart archive .tgz | Packaged archive for upload/install |
| index.yaml | Catalog of a traditional Helm repository |
| Provenance .prov | Chart verification evidence per the Helm provenance mechanism |

Chart version and application version are different:
- `version`: the version of the chart itself, used to identify the released package.
- `appVersion`: the version of the software deployed by the chart; it is metadata and does not automatically determine the chart package version.

Example Chart.yaml:

```yaml
apiVersion: v2
name: billing-api
description: Helm chart for Acme Billing API
type: application
version: 1.4.2
appVersion: "2026.11.30"
kubeVersion: ">=1.28.0-0"
maintainers:
  - name: Platform Engineering
dependencies:
  - name: redis
    version: "20.6.1"
    repository: "https://charts.example.internal/repository/helm-group/"
```

The dependency repository must match the model being used. If a dependency uses OCI, the repository field holds an OCI reference per Helm syntax; do not include the full URL with basename/version in the repository field.

## 3. Two Chart Distribution Models

### 3.1. Traditional Helm Repository

A traditional Helm repository is an HTTP(S) endpoint serving chart archives and an `index.yaml` file. The index lists chart names, versions, package URLs, and metadata.

Logical layout:

```text
helm-repo/
├── index.yaml
├── billing-api-1.4.2.tgz
├── billing-api-1.4.1.tgz
├── platform-common-2.3.0.tgz
└── platform-common-2.2.0.tgz
```

Clients typically:
1. Add the repository with `helm repo add`.
2. Update the local index with `helm repo update`.
3. Search for charts with `helm search repo`.
4. Download/install charts by name and version.

The Nexus Helm format supports hosted, proxy, and group. Hosted suits internal charts; proxy caches upstream charts; group provides a unified URL. Helm group repositories are available from **Nexus Repository 3.92.0**. Starting in Nexus **3.71.0**, component uploads to a Helm repository are only supported at the **repository root**; do not rely on nested directories for publishing. [Sonatype: Helm Repositories](https://help.sonatype.com/en/helm-repositories.html)

### 3.2. Charts in an OCI Registry

Helm OCI uses a registry implementing the OCI Distribution Specification to store chart packages. Charts are stored as OCI artifacts; chart name/version are mapped to repository/tag per Helm rules.

OCI support in Helm v3 is enabled by default starting from **Helm 3.8.0**. With OCI, commands use the `oci://` prefix; Helm infers the basename from the chart name and the tag from the chart version. [Helm: Use OCI-based registries](https://helm.sh/docs/v3/topics/registries/)

Example:
- Registry host: `nexus.example.internal`
- Namespace: `helm-charts`
- Chart: `billing-api`
- Chart version: `1.4.2`

```text
oci://nexus.example.internal/helm-charts/billing-api
```

Push the `billing-api-1.4.2.tgz` archive to the OCI namespace above; Helm infers the chart basename/tag from Chart.yaml. Do not append the chart name and tag to the `helm push` destination.

### 3.3. Quick Comparison

| Aspect | Traditional Helm Repository | Helm Chart in OCI |
|---|---|---|
| Protocol | HTTP(S) + Helm repository API/index | OCI Distribution API |
| Catalog | index.yaml | Registry manifests/tags and descriptors |
| Package | .tgz chart archive | .tgz packaged into an OCI artifact/layer |
| Client URL | https://host/repository/helm-group/ | oci://host/namespace/chart |
| Add source | helm repo add | helm registry login, use OCI reference |
| Update catalog | helm repo update | Query registry; does not use index.yaml |
| Version | Entry in index.yaml | Helm version becomes OCI tag |
| Provenance | Traditional .tgz.prov | Can upload .prov as a layer of the OCI manifest |
| Digest | Typically verifies archive hash/provenance | OCI manifest/artifact digest |

Do not change URL syntax arbitrarily. Helm repos use https URLs typically with the Nexus `/repository/<repo>/` path; OCI references start with `oci://` and use registry host/namespace/chart. Choosing the wrong endpoint easily leads to 404, unauthorized, or unsupported media type errors.

## 4. Helm Repository Architecture in Nexus

### 4.1. Hosted

Helm hosted stores charts published by the organization and serves as the internal distribution source. Examples:
- `helm-hosted` for charts maintained by the Platform team.
- `helm-approved` for third-party charts that have been reviewed and mirrored internally (if separate governance is needed).

Hosted has no remote upstream. Publishers upload chart packages and provenance files (if any) to the exact root endpoint. Nexus supports uploading Helm provenance files in `.tgz.prov` format alongside charts per the Helm repository documentation.

### 4.2. Proxy

Helm proxy caches charts from a remote Helm repository. For example, the remote URL can be a chart repository published by a vendor/partner. Nexus fetches charts and metadata when clients access them.

Sonatype provides an example of proxying the NVIDIA NIM Helm repository:
- Repository name example: `nvidia-helm`.
- Remote Storage URL: `https://helm.ngc.nvidia.com/nvidia`.
- HTTP authentication token obtained from an NGC API key; username `$oauthtoken` and password as the API token.

Proxies to upstreams requiring auth must store credentials in Nexus configuration/supported secret mechanisms. Do not embed API keys in Git or command history.

**Limitation to check:** Traditional Helm proxy repositories do not imply Nexus can proxy every OCI Helm source over `oci://`. Sonatype documented a Helm OCI proxy limitation in a support article in June 2026; native OCI repositories were added starting in Nexus 3.94.0. Therefore, verify the exact version/recipe and current OCI documentation of your instance. Do not enter `oci://...` into the Remote Storage URL of a traditional Helm proxy and assume it will work. [Sonatype Support: Helm OCI Proxy Repositories](https://support.sonatype.com/hc/en-us/articles/23985867143955-Support-for-Nexus-Repository-3-and-Helm-OCI-Proxy-Repositories)

### 4.3. Group

A Helm group combines hosted, proxy, and group members in order and provides a single URL for consumers. This feature is available from **Nexus 3.92.0**.

Example:

```text
helm-group
  1. helm-hosted
  2. helm-approved
  3. vendor-helm-proxy
```

Groups allow developers to use one repository URL, prevent CI/CD from needing to know whether a chart resides in hosted or proxy, and centralize member order/permission management at a single endpoint. If chart name/version overlap across members, member order can affect results. Do not add a new proxy to a production group without reviewing its source and content.

### 4.4. Helm Format vs. OCI Format in Nexus

Recognize the two options:

1. **Helm repository recipe:** Helm format with hosted/proxy and group (group from 3.92). Uses Helm repository API, index.yaml, and URLs like `/repository/helm-group/`.
2. **OCI repository recipe:** new OCI format, introduced in **Nexus 3.94.0**, supporting hosted/proxy/group for container images and OCI artifacts such as Helm charts, SBOMs, signatures, and attestations. Uses OCI-compatible clients depending on version/edition features.

Current OCI documentation states Nexus can host/proxy/group Helm charts via OCI; the support article on Helm OCI proxies noted limitations in earlier implementations/versions. Therefore:
- Confirm Nexus has the OCI format (3.94.0+).
- Verify actual version/edition/license/recipes and OCI proxy capability.
- Test push, pull, and proxy with a test chart before migrating workloads.
- Do not switch a running Helm repo to OCI just by changing client URLs.
- You can operate both models in parallel, but endpoints and workflows must be clearly documented.

Refer to [Sonatype: OCI Repositories](https://help.sonatype.com/en/oci-repositories.html) and [Nexus Repository 3.94 release notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-94-0-release-notes.html).

## 5. Creating Helm Hosted, Proxy, and Group via the UI

### 5.1. Creating Helm Hosted

**Nexus One UI:**
1. Log in with an account that has repository administration permissions.
2. Open **Settings → Repositories**.
3. Select **Create Repository**.
4. Select Format **Helm**, Type **Hosted**.
5. Set Name, e.g., `helm-hosted`.
6. Choose a Blob Store matching capacity and backup policies.
7. Enable Online and review version-specific additional fields.
8. Select Create Repository, reopen details, and verify URL/type/status.

**Classic UI:**
1. Open **Settings → Repository → Repositories**.
2. Select Create repository.
3. Choose the `helm (hosted)` recipe.
4. Enter Repository Name and Blob Store.
5. Configure appropriate fields and create the repository.

Nexus docs instruct uploading charts/provenance to the root of the Helm hosted repository. [Create a Helm Repository](https://help.sonatype.com/en/create-a-helm-repository.html)

### 5.2. Creating Helm Proxy

1. Select Create Repository.
2. Select Format Helm, Type Proxy.
3. Set a name, e.g., `vendor-helm-proxy`.
4. Enter Remote Storage URL per upstream documentation.
5. If upstream requires auth, configure credentials securely on the proxy.
6. Choose Blob Store, Online, and cache policy.
7. Save, open details, and verify URL/remote status.

For NVIDIA NIM, Sonatype guides using Remote Storage URL `https://helm.ngc.nvidia.com/nvidia` and an NGC API key for HTTP auth. Other vendor endpoints require the vendor's exact URL; do not assume all chart sources are anonymous.

### 5.3. Creating Helm Group

Requires Nexus **3.92.0+** for Helm group.

1. Open Create Repository.
2. Select Format Helm, Type Group.
3. Set name `helm-group`.
4. Select Blob Store if required by the form.
5. Add members in the desired order.
6. Save and verify member order/URL.

In Classic UI, select the `helm (group)` recipe. A group does not create a separate copy of every member's charts; it provides a unified read endpoint.

### 5.4. Creating an OCI Repository

If storing charts via OCI:
1. Confirm the Nexus version has the OCI repository format (from 3.94.0).
2. Select Create Repository, Format **OCI**, then Hosted/Proxy/Group per use case.
3. Configure blob store, online status, remote endpoint for proxy, and policies.
4. Create the repository and verify the OCI endpoint/routing.
5. Use a Helm OCI client to push/pull a test chart.

Do not choose the Docker recipe just because OCI relates to container images. Nexus has a dedicated OCI repository format starting in 3.94.0. Verify Helm OCI proxy capability on the exact release/edition before moving to production.

## 6. Packaging and Publishing Charts to Helm Hosted

### 6.1. Lint and Dependencies

```bash
helm lint ./billing-api
helm dependency update ./billing-api
helm lint ./billing-api
```

`helm dependency update` downloads dependencies per Chart.yaml and updates Chart.lock. In release builds, you can use a strict lock/pin workflow and `helm dependency build` to assemble locked dependencies.

```bash
helm dependency build ./billing-api
```

Do not leave overly broad dependency ranges without saving Chart.lock and package sources. Upstream dependency changes can alter rendered outputs.

### 6.2. Package Chart

```bash
helm package ./billing-api --destination ./dist
```

Example output:

```text
dist/billing-api-1.4.2.tgz
```

Record the archive's SHA-256, source commit, and build ID.

### 6.3. Adding the Helm Repository to the Client

Assume the Nexus Helm hosted URL is:

```text
https://nexus.example.internal/repository/helm-hosted/
```

Add the repo using an account with read permissions:

```bash
helm repo add acme-hosted \
  https://nexus.example.internal/repository/helm-hosted/ \
  --username "$NEXUS_HELM_USER" \
  --password "$NEXUS_HELM_READ_TOKEN"

helm repo update
helm repo list
```

In automation, inject secrets from a secret store and avoid echoing/logging them. Some environments use tokens/service accounts or other auth flows; verify the configured Nexus realms/tokens.

### 6.4. Uploading Charts

Traditional Helm HTTP repositories do not use the built-in `helm push` command meant for OCI. With Nexus Helm hosted, you can upload via the UI or Sonatype-supported component upload/API.

UI workflow:
1. Open Browse or Upload Components for `helm-hosted`.
2. Select chart archive `billing-api-1.4.2.tgz`.
3. Add provenance file `billing-api-1.4.2.tgz.prov` if used.
4. Upload at the Helm repository root.
5. Verify the chart appears in the index and can be downloaded via client.

Do not PUT files directly into the blob store filesystem. If using REST upload, take the exact endpoint/fields from the API Reference of your Nexus version; do not assume Maven component upload automatically accepts Helm archives.

### 6.5. Searching and Installing Charts

```bash
helm search repo acme-hosted/billing-api --versions

helm install billing-prod \
  acme-hosted/billing-api \
  --version 1.4.2 \
  --namespace billing \
  --create-namespace
```

Download the chart to review:

```bash
helm pull acme-hosted/billing-api --version 1.4.2
helm show values acme-hosted/billing-api --version 1.4.2
```

The local Helm repo index must be updated with `helm repo update` when new charts arrive. If a new version does not appear yet, check Browse, repository URL, index metadata, and client cache before deleting packages.

## 7. Publishing and Pulling Charts via OCI

### 7.1. Prerequisites

- Nexus needs an OCI repository supporting Helm artifacts per version/edition.
- The OCI repository format was introduced in Nexus **3.94.0**.
- Helm client should be **3.8.0+** for OCI support to be enabled by default.
- Registry host/namespace/repository, auth, and permissions must be correct.
- Helm uses the chart version as the registry tag; do not use a `latest` tag with OCI syntax.
- The OCI basename must match the chart name in Chart.yaml. [Helm OCI docs](https://helm.sh/docs/v3/topics/registries/)

### 7.2. Login

```bash
helm registry login nexus.example.internal \
  --username "$NEXUS_HELM_USER" \
  --password "$NEXUS_HELM_TOKEN"
```

The host consists only of the registry hostname, optionally with port, **without** scheme or path. Do not include `oci://` in the login command. In pipelines, use a secret store and password stdin if supported by the CLI to avoid exposing tokens.

### 7.3. Package and Push

```bash
helm package ./billing-api --destination ./dist

helm push ./dist/billing-api-1.4.2.tgz \
  oci://nexus.example.internal/helm-charts
```

Helm infers the chart basename `billing-api` and tag `1.4.2` from Chart.yaml. The `oci://` target only goes up to registry/namespace, without adding chart name and tag. Some registries require namespaces to be created beforehand; confirm Nexus configuration.

If a `.prov` provenance file sits next to the `.tgz` archive, Helm can upload it as an additional layer in the OCI chart manifest. [Helm OCI docs](https://helm.sh/docs/v3/topics/registries/)

### 7.4. Pull and Install

```bash
helm pull \
  oci://nexus.example.internal/helm-charts/billing-api \
  --version 1.4.2
```

Install:

```bash
helm install billing-prod \
  oci://nexus.example.internal/helm-charts/billing-api \
  --version 1.4.2 \
  --namespace billing \
  --create-namespace
```

Do not use `helm repo add` for OCI references. Use `helm registry login`, then pull/install directly with the `oci://` reference.

### 7.5. Digests and Integrity

`helm push` may output the OCI manifest digest. Record the digest in the release record and verify it with compatible registry/tools. The OCI digest identifies the manifest bytes; the chart version/tag provides a human-readable name. Retain the chart archive hash, manifest digest, provenance/signature, and source commit.

Do not confuse:
- SHA-256 of the .tgz file.
- OCI manifest digest.
- OCI config/layer digest.
- Helm chart version/tag.

These are different objects/hashes. During audits, record the digest type alongside its value.

## 8. Provenance, Signatures, and Supply Chain

Traditional Helm has `.prov` provenance files, which Helm can verify using an appropriate keyring/public key. Workflow:

1. Build the chart from a fixed source commit.
2. Generate provenance/signature per the organization's key management.
3. Upload `.tgz` and `.tgz.prov` to hosted.
4. Distribute trusted public keys/keyrings to consumers.
5. Install charts with appropriate verification.
6. Record signer identity, key ID, package checksum, and CI build ID.

With OCI, compatible signature/attestation tools like Cosign can be used when the Nexus OCI implementation/edition supports the corresponding referrers. Do not equate traditional `.prov` with OCI signatures; explicitly record the verifier/tool and subject digest.

Nexus 3.94 OCI support describes the OCI 1.1 Referrers API for storing supply chain metadata such as signatures, SBOMs, and attestations linked to artifacts. Verify instance features and entitlements before adopting. [Sonatype: OCI Repositories](https://help.sonatype.com/en/oci-repositories.html)

## 9. Dependencies, Values, and Secrets

### 9.1. Dependencies

A Helm dependency can point to a traditional Helm repository:

```yaml
dependencies:
  - name: redis
    version: "20.6.1"
    repository: "https://nexus.example.internal/repository/helm-group/"
```

With an OCI chart dependency:

```yaml
dependencies:
  - name: redis
    version: "20.6.1"
    repository: "oci://nexus.example.internal/helm-charts"
```

Choose the style matching the deployed repository. Do not mix traditional URLs and OCI references. Commit Chart.lock and test dependency resolution from a clean runner.

### 9.2. Values and Secrets

- Do not put passwords, tokens, private keys, or production secrets in values.yaml.
- Use a secret manager, Kubernetes Secrets per security procedures, or organization-supported integrations.
- Do not store secrets in chart archives, provenance metadata, or CI artifacts.
- Separate values by environment and review diffs when changing charts.
- Values schemas help catch type mismatches or missing fields.

Test rendering:

```bash
helm template billing-prod \
  ./billing-api \
  --namespace billing \
  --values values-prod.yaml
```

You can use dry-run as appropriate for the cluster/permissions. Do not render secrets into CI logs.

## 10. Versioning, Promotion, and Rollback

### 10.1. Chart Version

Use SemVer chart versions and bump the version when templates or values interfaces change. `appVersion` records the application version, not the chart version. Never republish the same chart name/version with different content.

Example:
- Chart `billing-api` version `1.4.2`, `appVersion` `2026.11.30`.
- Template change: bump chart version to `1.4.3`.
- New app image without chart interface change: release process decides whether a new chart version is needed or only values/image tags; the release record must clearly state which artifacts were tested.

### 10.2. Promotion

Helm hosted/proxy/group repositories do not automatically create a complete release approval workflow. You can use:
- `helm-candidate` hosted for unapproved charts.
- `helm-prod` hosted for approved charts.
- `helm-prod-group` group exposing only production members.
- CI gates checking charts, policies, and provenance before uploading/promoting.

With OCI, push charts to a candidate namespace and then expose/publish to production using tested methods. Prefer promoting the exact same chart bytes/digest; do not repackage from a different source after QA.

### 10.3. Rollback

Helm release rollback and artifact rollback are two separate layers:
- `helm rollback` reverts a Kubernetes release state to a previous revision if release history remains.
- Pulling/installing an older chart version from Nexus retrieves an older deployment package.
- Rolling back a chart does not guarantee older container images still exist.
- Retain charts, provenance, dependencies, and image digests within the retention window.
- Before deleting versions, check running releases, rollback windows, and reinstallation needs.

View history:

```bash
helm history billing-prod --namespace billing
```

Illustrative revision rollback:

```bash
helm rollback billing-prod 4 --namespace billing
```

Revision 4 is only an example; choose a confirmed revision. After rollback, verify workloads and runtime image digests.

## 11. Access Control and Safe Operations

| Role | Helm Hosted | Helm Proxy | Helm Group |
|---|---|---|---|
| Chart publisher CI | add/read on assigned hosted | No write needed | Readback test |
| Developer/consumer | Read if direct needed | Read if direct needed | Read/browse |
| Platform admin | Manage repo/roles | Manage remote/cache | Manage members/order |
| Release approver | Approve workflow | Review upstream | Decide exposure |

Principles:
- Dedicated service account for publishers.
- Readers only get read access to necessary repos/groups.
- Restrict delete/edit/admin permissions.
- Store credentials in CI secret stores.
- Protect CA/TLS and verify token realms.
- Do not grant production publish access to all developers.
- Review member order and remote URLs as supply chain changes.

## 12. REST API, Upload, and Inventory

Nexus provides a REST API and API Reference/Swagger on each instance; schemas vary by version/format. Before automating:

1. Open the instance's API Reference.
2. Locate Helm repository create/config endpoints.
3. Check repository list/details, component/assets APIs, and upload support.
4. Use the exact content type/fields intended for Helm.
5. Paginate inventory if continuation tokens are present.
6. Do not infer Helm upload APIs from Maven/npm endpoints.
7. Do not manipulate blob stores directly in place of component uploads.

For Helm repositories, upload via UI/API per version guidelines. For OCI, use a Helm OCI client or OCI Distribution-compatible API; do not upload archives to a traditional Helm endpoint expecting them to automatically become OCI artifacts.

## 13. Troubleshooting Common Issues

| Symptom | Possible Cause | Checks |
|---|---|---|
| helm repo add succeeds but search is empty | Wrong root path or index has no charts | Open index URL, check Browse and repo update |
| Chart uploaded but client does not see version | Index/metadata not refreshed or stale client cache | helm repo update, check index and hosted |
| Upload to subfolder fails | Root repository upload restriction from Nexus 3.71 | Upload to root endpoint |
| Cannot create Helm group | Nexus older than 3.92 or unsuitable recipe/edition | Check version and create UI |
| OCI login 401 | Wrong token/realm/hostname | Host must only be hostname[:port], check auth |
| helm push reports chart name mismatch | OCI basename does not match Chart.yaml name | Check metadata and target namespace |
| helm push reports invalid tag/version | OCI tag uses chart SemVer version | Check Chart.yaml version |
| OCI pull 404 | Wrong namespace/chart/version or unsuitable OCI repo | Inspect reference, repo type/version/routing |
| OCI Helm proxy does not work | Version/recipe limitation or proxy OCI unsupported | Check capability and Sonatype support |
| Dependency update fails | Chart URL/auth/version mismatch | Check dependencies, Chart.lock, credentials |
| Install succeeds but Pod fails | Values/render/image/Kubernetes issue | helm template, helm status, events |
| Provenance verification fails | Wrong key, archive changed, or wrong verifier | Compare hash, signer, and package |
| Rollback fails | Old chart/image was purged | Check history, retention, and backups |
| Slow downloads | Proxy upstream/egress/cache miss | Remote status, cache age, network, logs |

Do not react by deleting the entire repository or disabling auth. Pinpoint whether the issue is in index, archive, OCI manifest, auth, dependencies, Kubernetes rendering, or image runtime.

## 14. Chart Release Runbook

### Before Publishing

```text
Nexus version / edition: ___________________________________
Helm client version: _______________________________________
Repository model: Helm format / OCI format
Hosted repository / OCI namespace: _________________________
Consumer group / OCI endpoint: _____________________________
Chart name / chart version / appVersion: ___________________
Source commit / CI run ID: _________________________________
Chart dependencies / Chart.lock: ___________________________
Image references + digests in values: ______________________
Lint/template/test result: _________________________________
Chart archive SHA-256 / OCI manifest digest: _______________
Provenance/signature / signer: _____________________________
Publisher identity / upload timestamp: _____________________
Approval identity / timestamp: _____________________________
Consumer readback/install test: ____________________________
Retention / rollback chart version: ________________________
Owner / next review: _______________________________________
```

### After Publishing

1. Verify the component/asset is in the right hosted or OCI repository.
2. Read back the chart with a consumer account via the official endpoint.
3. Verify the chart version and provenance/digest.
4. Run lint/template or a test cluster install.
5. Verify dependencies, image references, and values.
6. Record release notes, source commit, and approval.
7. Retain chart/image dependencies within the rollback window.
8. Monitor download errors, auth, group members, and blob capacity.

## 15. Lab: Helm Hosted/Proxy/Group and OCI

**Objective:** Publish an internal chart and let teams consume it from a single endpoint.

### Part A — Traditional Helm Repository

1. Confirm the Nexus version has Helm format and Helm group if needed (group requires 3.92+).
2. Create `helm-hosted`.
3. Create a proxy pointing to an accessible test vendor Helm repository.
4. Create `helm-group` with hosted before proxy.
5. Run `helm create billing-api`, update Chart.yaml version to `0.1.0`.
6. Run `helm lint` and `helm package`.
7. Upload the `.tgz` chart to the root of `helm-hosted`.
8. `helm repo add` the group URL, `helm repo update`, `helm search repo`.
9. `helm install` into a test namespace or run `helm template` to verify.

### Part B — Provenance and Versioning

1. Generate provenance using a lab key per configured Helm tooling.
2. Upload `.tgz` together with `.tgz.prov`.
3. Verify the consumer can validate the chart using the distributed trusted key.
4. Modify a template, bump the chart version, and publish a new release.
5. Verify the same version is not overwritten.

### Part C — OCI If Supported by Nexus

1. Confirm Nexus 3.94.0+ and OCI repository recipe/capability supporting Helm.
2. Create an OCI hosted repository.
3. `helm registry login` using the registry host.
4. `helm push` the `.tgz` archive to the OCI namespace.
5. Record the returned digest.
6. `helm pull/install` by OCI reference/version or digest if supported by client/registry.
7. If proxy is needed, test OCI proxy per feature status; do not use the Helm proxy recipe with `oci://` if the capability is unsupported.

### Part D — Comparison

Create a table comparing:
- URL/endpoint.
- Metadata/catalog (index.yaml or OCI manifest/tags).
- Upload command/API.
- Authentication.
- Version/digest.
- Which Nexus version includes the proxy/group feature.
- Pull/install results.
- Rollback and retention.

## 16. Self-Check Questions

1. How does a Helm chart differ from plain Kubernetes manifests?
2. What do chart `version` and `appVersion` mean?
3. Which index file does a traditional Helm repository use?
4. Through which objects does an OCI registry store charts?
5. Why shouldn't you use `helm repo add` for OCI charts?
6. How does `helm registry login` accept the hostname and why shouldn't you add a path?
7. Why doesn't the `helm push` OCI target include chart basename/tag?
8. Why must Chart.yaml name/version match the OCI reference?
9. From which Nexus version are Helm group repositories available?
10. Starting in Nexus 3.71, why must charts be uploaded at the repository root?
11. Which three workflows do hosted, proxy, and group serve?
12. Why shouldn't you assume Helm OCI proxy is supported just because Nexus has a Docker proxy?
13. What is `.tgz.prov` used for? How does it differ from OCI signatures/attestations?
14. Why must `Chart.lock` be kept in source and used during release builds?
15. Does chart rollback guarantee old container images still exist?
16. Which fields need to be recorded to reproduce a chart release?
17. How do you distinguish index.yaml, OCI manifest, and Kubernetes rendering errors?
18. When should you use traditional Helm format, and when should you choose OCI?

## 17. Official Documentation

1. [Sonatype — Helm Repositories](https://help.sonatype.com/en/helm-repositories.html) — hosted/proxy/group and Helm group from 3.92.
2. [Sonatype — Create a Helm Repository](https://help.sonatype.com/en/create-a-helm-repository.html) — creating Helm hosted, group, and NVIDIA NIM proxy.
3. [Sonatype — OCI Repositories](https://help.sonatype.com/en/oci-repositories.html) — new OCI format from Nexus 3.94, hosted/proxy/group, and supply-chain metadata.
4. [Sonatype — Nexus Repository 3.94.0–3.94.4 Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-94-0-release-notes.html) — native OCI repository support.
5. [Sonatype Support — Helm OCI Proxy Repositories](https://support.sonatype.com/hc/en-us/articles/23985867143955-Support-for-Nexus-Repository-3-and-Helm-OCI-Proxy-Repositories) — documented limitations for OCI Helm proxy.
6. [Helm — Use OCI-based registries](https://helm.sh/docs/v3/topics/registries/) — login, push, pull, tag/version mapping, and provenance layer.
7. [Helm — Chart Repository Guide](https://helm.sh/docs/v3/topics/chart_repository/) — index.yaml and traditional workflow.
8. [Helm — Provenance and Integrity](https://helm.sh/docs/topics/provenance/) — signing and verifying chart archives.
9. [OCI Distribution Specification](https://specs.opencontainers.org/distribution-spec/) — registry API and artifact distribution.
10. [Kubernetes — Install Tools](https://kubernetes.io/docs/tasks/tools/) — Helm tooling in the Kubernetes ecosystem.

> **Completion criteria:** operators can create Helm hosted/proxy/group or OCI repositories matching their Nexus version; publish charts with versions/provenance; have consumers read via the corresponding endpoints; understand how index.yaml differs from OCI manifests/digests; and maintain release records, permissions, retention, testing, and rollback plans.
