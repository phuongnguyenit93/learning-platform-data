# Managing APT and Yum OS Packages by Supported Repository Type

## 1. Objectives and Scope

**Sonatype Nexus Repository** manages operating system packages across two common Linux families:

- **APT** for Debian, Ubuntu, Linux Mint, and distributions using the Debian package format.
- **Yum/DNF** for RPM-based distributions such as RHEL, CentOS, Rocky Linux, AlmaLinux, and Fedora within compatible protocol scope.

This lesson belongs to the **Extensible Formats** chapter, focusing on managing APT and Yum OS packages according to supported repository types. Topics include architecture, repository creation, metadata signing, package uploads, client configuration, caching, access control, CI/CD, and troubleshooting.

After this lesson, you will be able to:

1. Distinguish APT Hosted/Proxy and Yum Hosted/Proxy/Group according to the feature matrix.
2. Understand why **APT does not support Group repositories** in the current matrix and select alternative approaches.
3. Create an APT Proxy for Ubuntu/Debian mirrors, configuring distribution, flat layout, enforce distribution, and signing.
4. Create an APT Hosted repository, upload DEBs, generate signed metadata, and distribute public keys to clients.
5. Create Yum Proxy/Hosted/Group repositories, designing Remote Storage URL, Repodata Depth, RPM paths, and metadata merging.
6. Use APT and Yum/DNF clients to verify install/update, GPG verification, and read permissions.
7. Distinguish metadata signatures from package signatures, avoiding confusion between `gpgcheck` and `repo_gpgcheck`.
8. Build CI/CD workflows, retention/backup, troubleshooting, and upgrade plans.

> **Reference baseline:** 2026-11-30. The official feature matrix currently lists **APT: Proxy and Hosted, no Group**; **Yum: Proxy, Hosted, and Group**. Support also depends on edition/deployment, Nexus version, upstream protocol, and client requirements.

## 2. Supported Repository Type Matrix

| Format | Hosted | Proxy | Group | Usage |
|---|:---:|:---:|:---:|---|
| **APT** | ✓ | ✓ | **Not supported** | Hosted for internal DEBs; Proxy caches Debian/Ubuntu upstreams |
| **Yum** | ✓ | ✓ | ✓ | Hosted for internal RPMs; Proxy for upstream; Group as shared baseURL |

Verification source: [Sonatype Formats](https://help.sonatype.com/en/formats.html) — APT has Hosted/Proxy and no Group; [Yum Repositories](https://help.sonatype.com/en/yum-repositories.html) describes all three types.

### 2.1. Implications for APT Design

You cannot create an APT Group simply by combining two APT repositories. If clients need visibility into both internal and upstream packages:

- Declare **multiple `deb` entries** in APT sources, each pointing to the corresponding APT Hosted or Proxy repository.
- Use an upstream mirror/repository server outside Nexus to aggregate content in a supported manner, then configure a Nexus Proxy pointing to that endpoint.
- Use controlled mirroring/package promotion tooling to place needed packages into an APT Hosted repository.

Do not call an APT Proxy containing caches of multiple upstreams an APT Group. A Proxy accesses only one configured remote storage location. If the enterprise strictly requires a single shared URL, choose a supported aggregation solution and test signature/distribution/client semantics.

### 2.2. Implications for Yum Design

Yum can use:

~~~text
yum-all
  ├── yum-proxy
  ├── yum-internal-hosted
  └── yum-thirdparty-hosted
~~~

A Group `baseURL` lets clients access multiple members via one URL. However, **Yum Group only merges metadata for members sharing the same endpoint layout**. Hosted paths must match upstream structures such as `releasever/basearch/os`; if layouts differ, packages may be accessible from the individual member but will not appear properly in the Group's merged metadata.

## 3. Background: Repository Metadata and Trust Chain

### 3.1. APT: Distribution, Component, and Architecture

A standard APT repository typically has the structure:

~~~text
ubuntu/
  dists/
    jammy/
      InRelease
      Release
      Release.gpg
      main/
        binary-amd64/
          Packages
          Packages.gz
        binary-arm64/
          Packages.gz
      universe/
        binary-amd64/
          Packages.gz
  pool/
    main/
      a/
        acme-agent/
          acme-agent_1.2.0_amd64.deb
~~~

| Term | Meaning |
|---|---|
| **Distribution / suite** | Release codename such as jammy, focal, bookworm |
| **Component** | Package section such as main, universe, restricted, multiverse, contrib, non-free |
| **Architecture** | amd64, arm64, armhf |
| **Packages / Packages.gz** | Index metadata listing packages and checksums/paths |
| **Release / InRelease** | Distribution-level metadata; InRelease contains an inline signature |
| **Release.gpg** | Detached signature for Release |
| **pool** | Directory holding `.deb` files |

The APT client reads metadata first, verifies the Release signature, and then verifies package hashes against the metadata. Therefore, **signing repository metadata** and **signing individual `.deb` files** are two separate tasks. When configuring Nexus, determine which public key validates the metadata clients download.

### 3.2. Yum/DNF: RPM and Repodata

A Yum repository typically has the structure:

~~~text
repo/
  9/
    x86_64/
      os/
        repodata/
          repomd.xml
          primary.xml.gz
          filelists.xml.gz
          other.xml.gz
        Packages/
          a/
            acme-agent-1.2.0-1.el9.x86_64.rpm
~~~

| Term | Meaning |
|---|---|
| **RPM** | Binary package for RPM-based systems |
| **repodata** | Metadata directory used by clients to locate RPMs and dependencies |
| **repomd.xml** | Index metadata pointing to metadata files and checksums |
| **primary metadata** | Package names, versions, arches, dependencies, and locations |
| **filelists / other metadata** | Files inside packages and supplementary data |
| **$releasever** | Client OS/release version |
| **$basearch** | Client base architecture |
| **comps.xml** | Package group metadata |

Yum Group requires compatible member layouts to merge metadata. Directory structure is part of the repository contract; simply copying RPMs into arbitrary folders and expecting clients to discover them automatically is not standard management.

### 3.3. Distinguishing Three Signature Layers

| Layer | APT | Yum/RPM |
|---|---|---|
| Repository metadata signature | InRelease or Release.gpg | `repomd.xml` can be signed and verified per configuration |
| Package signature | May have separate package-level signatures | RPM has its own GPG signature, verified by client via `gpgcheck` |
| Transport | HTTPS/TLS | HTTPS/TLS |

HTTPS does not replace package or metadata signatures. Conversely, a valid signature does not guarantee a package is safe; scanning, provenance, patch policies, and publisher source reviews are still required.

## 4. Creating an APT Proxy Repository

APT Proxy lets clients access upstream Debian/Ubuntu repositories through Nexus. Nexus caches packages and can either serve upstream metadata or generate re-signed metadata depending on the signing configuration.

### 4.1. Preparing Upstream

Before creating:

1. Select the upstream matching the OS, release, and support target. For example, Ubuntu archive: `https://archive.ubuntu.com/ubuntu/`.
2. Confirm whether the upstream uses standard Debian structure or a **flat repository**.
3. Choose a distribution such as **jammy**, **noble**, **bookworm**, or leave blank for multi-distribution.
4. Verify network egress, DNS, TLS/CA, and authentication to upstream.
5. Select an appropriate blob store, TTL, and caching policy.

Do not use an Ubuntu mirror for Debian packages or vice versa when metadata is incompatible. Each distribution has its own codename/component/architecture.

### 4.2. Creating via Nexus One UI

1. Open **Settings → Repositories**.
2. Select **Create Repository**.
3. Select format **APT**.
4. Select type **Proxy**.
5. Set a name, e.g., `apt-ubuntu-proxy`.
6. Enter **Remote storage URL**, e.g., `https://archive.ubuntu.com/ubuntu/`.
7. Set **Distribution**, e.g., `jammy`, if proxying a single distribution.
8. Enable **Flat** if the upstream uses a flat layout without a `dists/` tree.
9. Deliberately configure **Enforce Distribution**.
10. Select **Blob Store** and complete the repository creation.

In Classic UI, select the **apt (proxy)** recipe. UI fields may vary by release.

### 4.3. Distribution and Enforce Distribution

| Configuration | Behavior |
|---|---|
| Distribution = jammy, Enforce Distribution off | Repository has a default distribution; clients may access other distributions depending on configuration |
| Distribution blank, Enforce Distribution off | Multi-distribution mode; Nexus tracks distributions as clients access them |
| Distribution = jammy, Enforce Distribution on | Only allows the configured distribution; other distributions return HTTP 404 |
| Distribution blank, Enforce Distribution on | **Misconfiguration**; Sonatype documentation notes requests are still allowed (fail-open) |

If using Enforce Distribution, check both fields together. Do not treat enabling Enforce with a blank Distribution as deny-all.

### 4.4. Flat Repository

APT Proxy provides a **Flat** option when the remote repository does not use the `dists/<distribution>` hierarchy. In a flat structure, index metadata resides directly at the archive root or a subdirectory; client entries take the form:

~~~text
deb https://nexus.example.internal/repository/apt-flat-proxy ./
~~~

The path after the URL must match the actual metadata location. Flat repositories support `Packages` and `Sources` indices; do not assume `Translations` and `Contents` indices exist as in standard Debian archives.

### 4.5. APT Proxy: Passthrough vs. Re-signing

Nexus supports two main approaches:

| Mode | Signing Configuration | Distribution | Behavior |
|---|---|---|---|
| **Passthrough** | Not configured | Follows remote | Nexus serves upstream metadata without generating new metadata; packages are cached |
| **Re-signing, single distribution** | Key/passphrase configured | One codename | Nexus generates and signs metadata for that distribution; metadata can combine upstream + cached packages |
| **Re-signing, multi-distribution** | Key/passphrase configured | Blank | Tracks accessed distributions and generates separate metadata per distribution |

In passthrough mode, clients verify metadata with the upstream key; Nexus does not alter signatures. In re-signing mode, clients must trust Nexus's public key because Nexus generates/re-signs the metadata. Never use the wrong key or disable signature verification just to make `apt update` run.

**Runtime nuance:** the first request after enabling signing may still be served from upstream; during metadata rebuild, clients may receive HTTP 503. Metadata rebuilds automatically when packages or signing configuration change. For an existing Proxy, Sonatype documentation instructs running `apt update` to trigger metadata generation after enabling signing.

## 5. Creating an APT Hosted Repository

APT Hosted stores internal `.deb` files or approved third-party packages. Nexus generates **repository metadata** and signs it with the configured GPG/PGP key. **Nexus does not sign individual `.deb` files**; if policy requires package-level signatures, they must be applied in a separate build/package pipeline.

### 5.1. Generating a GPG Signing Key

Generate the release key in a protected key management environment:

~~~bash
gpg --full-generate-key
gpg --list-secret-keys --keyid-format LONG
gpg --armor --export <KEY_ID> > apt-repo-public.asc
gpg --armor --export-secret-keys <KEY_ID> > apt-repo-private.asc
~~~

These commands are examples; select key type, size, expiration, owner, and backup according to cryptographic policy. The private key file must be protected—never commit it to Git, upload it to an artifact repository, or paste it into tickets.

### 5.2. Creating Hosted via UI

1. Open **Settings → Repositories → Create Repository**.
2. Select format **APT**, type **Hosted**.
3. Set a name, e.g., `apt-internal`.
4. Set **Distribution** to the exact codename intended to be served.
5. Fill **Signing Key** with the private GPG/PGP key in the format required by the UI.
6. Enter the private key's **Passphrase**.
7. Select a blob store and create the repository.

The corresponding public key must be distributed to clients. The private key and passphrase are release signing secrets; do not use a personal admin key.

### 5.3. Uploading DEBs to Hosted

Packages can be uploaded via the UI or HTTP POST. Example using curl:

~~~bash
curl --fail --show-error \
  --user "$NEXUS_APT_PUBLISH_USER" \
  -H "Content-Type: multipart/form-data" \
  --data-binary "@./acme-agent_1.2.0_amd64.deb" \
  "https://nexus.example.internal/repository/apt-internal/"
~~~

On an interactive terminal, curl may prompt for a password with `--user USER`; in CI, fetch secrets from a secret manager and ensure they are not echoed. Do not embed `admin:password` in scripts or command history. The upload endpoint is the Hosted repository URL, not a manually constructed `/dists/...` path.

After uploading:

1. Open Browse/Components to confirm the package was ingested.
2. Wait for metadata generation or trigger the appropriate task if needed.
3. Retrieve the repository's public key.
4. Configure the client with `signed-by` and run `apt update`.
5. Install the specific package version, verifying dependencies and checksum/package metadata.

### 5.4. Updating GPG Keys and Rebuilding Metadata

GPG keys may expire or require rotation. When changing keys:

1. Generate/import the new key following key management procedures.
2. Update the Signing Key/Passphrase on the Hosted repository.
3. Run the **Apt - Rebuild Apt metadata** task so metadata is signed with the new key.
4. Distribute the new public key over a trusted channel.
5. Update client keyrings/`signed-by` according to the transition plan.
6. Verify `apt update` before revoking the old key.

Updating the key in the repository does not guarantee clients already trust the new key; rollout covers both Nexus and Linux clients.

## 6. Configuring Debian/Ubuntu Clients for APT

### 6.1. Using Keyrings and signed-by

Nexus documentation has historical examples using `apt-key`, but `apt-key` is deprecated on modern Debian/Ubuntu. For modern clients, prefer dedicated keyrings and `signed-by`.

Retrieve the public key over a trusted administrative channel or the Nexus key endpoint, then inspect its fingerprint before installing:

~~~bash
install -d -m 0755 /etc/apt/keyrings
curl --fail --show-error \
  https://nexus.example.internal/repository/apt-internal/gpg.key \
  -o /tmp/apt-nexus.asc
gpg --show-keys --with-fingerprint /tmp/apt-nexus.asc
~~~

After independently verifying the fingerprint, save it to the keyring:

~~~bash
gpg --dearmor \
  --output /etc/apt/keyrings/nexus-apt.gpg \
  /tmp/apt-nexus.asc
chmod 0644 /etc/apt/keyrings/nexus-apt.gpg
~~~

Create `/etc/apt/sources.list.d/nexus-internal.sources` in deb822 format:

~~~text
Types: deb
URIs: https://nexus.example.internal/repository/apt-internal/
Suites: jammy
Components: main
Signed-By: /etc/apt/keyrings/nexus-apt.gpg
~~~

Or use the one-line format in `/etc/apt/sources.list.d/nexus.list`:

~~~text
deb [signed-by=/etc/apt/keyrings/nexus-apt.gpg] https://nexus.example.internal/repository/apt-internal/ jammy main
~~~

For Proxy passthrough, use the corresponding upstream key; for Proxy re-signing, use Nexus's public key. Do not mix up the two keys.

### 6.2. Multiple Sources When APT Lacks Group

You can declare Hosted and Proxy separately:

~~~text
deb [signed-by=/etc/apt/keyrings/nexus-apt.gpg] https://nexus.example.internal/repository/apt-internal/ jammy main
deb [signed-by=/usr/share/keyrings/ubuntu-archive-keyring.gpg] https://nexus.example.internal/repository/apt-ubuntu-proxy jammy main
~~~

Each line specifies the source and its corresponding trust key. Distribution, component, and key must match repository configuration. APT combines sources according to client pinning/priority policies; if the same package/version exists in multiple sources, establish clear pinning and trust policies.

### 6.3. Refreshing and Testing

~~~bash
apt-get update
apt-cache policy acme-agent
apt-get install acme-agent=1.2.0
~~~

If metadata was already downloaded before changing keys or repositories, consider cleaning client list files per APT guidelines and then running update. Do not arbitrarily delete all of `/var/lib/apt`.

Verify `apt update` completes without Release signature errors; `apt-cache policy` shows the right repository/distribution/priority; package version and architecture match; the `.deb` file downloads and its hash matches metadata; and the client does not bypass to the internet if policy mandates centralized sources.

### 6.4. APT Snapshots

Nexus provides metadata snapshot functionality for **APT Hosted and Proxy**. A snapshot is a static copy of metadata and **does not contain binary packages**. If packages change or are deleted at the source, a snapshot may reference unavailable packages; ensure binaries are cached/preserved before using a snapshot as a release pin.

Manage snapshot ID, distribution, architecture, and component like a release manifest. Metadata snapshots do not replace blob store backups.

## 7. Creating a Yum Proxy Repository

Yum Proxy caches RPMs and repodata from an upstream RPM repository. Nexus does not create a default Yum Proxy because operators must choose the appropriate mirror, release path, and architecture.

### 7.1. Choosing the Remote Storage URL

Example CentOS mirror:

~~~text
https://mirror.example.net/centos/
~~~

The actual URL must point to the exact repository root. For RHEL, many sources require entitlements or client certificates; see the guide [Proxying RHEL Yum Repositories](https://help.sonatype.com/en/proxying-rhel-yum-repositories.html). Do not assume every public URL convention for CentOS/Rocky applies to Red Hat subscription repositories.

Before creating the Proxy, verify the URL has valid repodata, the path includes the appropriate release/architecture, Nexus can reach upstream via TLS/remote credentials, and GPG policies align.

### 7.2. Creating via UI

1. Open **Settings → Repositories → Create Repository**.
2. Select format **Yum**, type **Proxy**.
3. Set a name, e.g., `yum-centos-proxy`.
4. Enter Remote Storage URL.
5. Select a blob store.
6. Configure remote auth/CA if required by upstream.
7. Configure Signing Key/Passphrase if Nexus needs to sign Proxy metadata.
8. Create the repository, verify Online status, and test downloading metadata.

### 7.3. Proxying RHEL

RHEL repositories may require TLS client authentication, entitlement certificates, and a Nexus-side key/truststore. Per Sonatype documentation, you need to:

- Provide the right certificate/key for the upstream endpoint.
- Configure the truststore/keystore for the Nexus JVM according to the corresponding guide.
- Verify the certificate chain, expiry, and hostname.
- Restart Nexus if Java system properties or keystore files are modified as required by documentation.

Do not record private keys, entitlement certificates, or keystore passwords in tickets/logs. Access to RHEL content requires separate organizational compliance.

## 8. Creating a Yum Hosted Repository

Yum Hosted stores internal RPMs or approved third-party packages. When creating, select **Repodata Depth**, blob store, and layout policy.

### 8.1. Repodata Depth

Repodata Depth defines the directory depth at which Nexus creates the `repodata` directory and the minimum path depth allowed for uploaded RPMs. RPMs with shallower paths than the configured depth are rejected.

| RPM Path in Hosted | Directories Before File | Illustrative Repodata Depth |
|---|---:|---:|
| poker.rpm | 0 | 0 or root level as supported by UI |
| games/poker.rpm | 1 | 1 |
| games/lol/ashe.rpm | 2 | 2 |
| 9/os/x86_64/example.rpm | 3 | 3 |

If Hosted contains both `games/poker.rpm` and `games/lol/ashe.rpm`, choose Depth 1 so both paths satisfy the structure. Depth 2 will reject the file at `games/poker.rpm`.

**Do not modify Repodata Depth after the repository already contains data.** If changed to a value deeper than existing paths, metadata can break; adjust back to the appropriate value and run the **Repair - Rebuild Yum repository metadata (repodata)** task. Design paths/depth before production uploads.

### 8.2. Layout Policy

| Policy | Allows |
|---|---|
| **Strict** (default) | Only Yum-specific assets such as RPMs and `comps.xml` |
| **Permissive** | Allows uploading other file types |

Permissive Layout Policy is noted in documentation when using the Maven deploy plugin with Yum Hosted; if only uploading RPMs via HTTP PUT, keeping Strict is usually better.

### 8.3. Creating via Nexus UI

1. Open **Settings → Repositories → Create Repository**.
2. Select format **Yum**, type **Hosted**.
3. Set a name, e.g., `yum-internal`.
4. Choose **Repodata Depth** matching the designed path structure.
5. Keep Layout Policy Strict if only storing RPM/comps metadata.
6. Select a blob store and create the repository.

Yum Hosted does not have Signing Key/Passphrase fields according to the current format configuration table; Yum signing key/passphrase fields apply to **Proxy and Group**. RPM package signatures must be created in the package build pipeline prior to upload.

### 8.4. Uploading RPMs via HTTP PUT

Yum clients have no standard command to upload RPMs to Nexus. Use an HTTP tool like curl to PUT files into Hosted:

~~~bash
curl --fail --show-error \
  --user "$NEXUS_RPM_PUBLISH_USER" \
  --upload-file ./acme-agent-1.2.0-1.el9.x86_64.rpm \
  "https://nexus.example.internal/repository/yum-internal/9/x86_64/os/Packages/a/acme-agent-1.2.0-1.el9.x86_64.rpm"
~~~

The example path assumes matching Repodata Depth and baseURL. Uploads require write/add permissions on Hosted. Do not use admin accounts; fetch secrets from a CI secret store and do not echo them to logs.

Per Sonatype documentation, Yum metadata is typically generated **about 60 seconds** after uploading an RPM. Therefore, running `dnf makecache` immediately may not show the package yet. Wait for metadata generation, then inspect `repodata/repomd.xml` and metadata. If generation fails, run the `Repair - Rebuild Yum repository metadata (repodata)` task with approved operational privileges.

### 8.5. Comps.xml and Package Groups

Yum supports package groups via a file named exactly **`comps.xml`** or **`comps.xml.gz`** inside the `repodata/` directory. Nexus recognizes this filename and includes it in `repomd.xml`. Hash-prefixed files or other names may not be recognized as comps metadata.

Example:

~~~bash
curl --fail --show-error \
  --user "$NEXUS_RPM_PUBLISH_USER" \
  --upload-file ./comps.xml \
  "https://nexus.example.internal/repository/yum-internal/repodata/comps.xml"
~~~

Only use `comps.xml` matching the schema and repository content. Do not place self-generated metadata files in arbitrary locations.

## 9. Creating a Yum Group Repository

Yum Group aggregates content from multiple Yum Hosted/Proxy repositories so clients use a single URL. This is Sonatype's recommended option for simplifying client configuration.

### 9.1. Creating via UI

1. Open **Settings → Repositories → Create Repository**.
2. Select format **Yum**, type **Group**.
3. Set a name, e.g., `yum-all`.
4. Select a blob store.
5. Add Yum repositories to Members in the desired order.
6. If Group metadata signing is required, configure GPG Signing Key/Passphrase on the Group.
7. Create the Group, verify the endpoint and metadata.

Example member order:

~~~text
yum-all
  1. yum-internal
  2. yum-centos-proxy
  3. yum-thirdparty
~~~

Member order can affect results for overlapping metadata/packages. Place trusted Hosted repositories with higher match frequency first if policy permits.

### 9.2. Common Endpoint Layout Requirement

This is the most critical requirement for Yum Group: **Nexus only merges content from members using the same endpoint convention**.

For example, if the upstream Proxy uses:

~~~text
https://mirror.example.net/centos/$releasever/os/$basearch/
~~~

A Hosted member to be merged into that Group must have a path structure matching the convention, e.g.:

~~~text
yum-internal/
  9/
    os/
      x86_64/
        example.rpm
~~~

With that structure, Repodata Depth must match (e.g., 3 directories before the RPM if the path is `9/os/x86_64/example.rpm`). If Hosted uploads use a different layout such as `extras/x86_64/example.rpm`, the package may exist in Hosted, but metadata **will not be merged** with the Proxy endpoint.

Do not just check that the Group has members; verify Group metadata and package queries by `releasever`/`basearch`.

### 9.3. Group Metadata Is Generated on Request

Yum Group metadata **is not generated until a request or search is made** against the Group. After creating or changing members:

1. Send a metadata request through the Group (e.g., `dnf makecache`).
2. Inspect the Group's `repodata`.
3. Verify RPMs from each member appear properly.
4. Check Group metadata after changes.

RPMs added to Hosted/Proxy may become visible to Group users, but that does not mean Group metadata was prebuilt prior to the first request.

## 10. GPG Signing for Yum Proxy and Group

Nexus can sign **Yum repository metadata** generated by Proxy/Group. **Nexus does not sign RPM packages.** RPM signing typically occurs in the build pipeline; metadata signing happens when Nexus generates repodata.

### 10.1. Generating and Exporting GPG Keys

~~~bash
gpg --full-generate-key
gpg --list-keys --keyid-format LONG
gpg --armor --output RPM-GPG-KEY-nexus --export <KEY_ID>
gpg --armor --output RPM-GPG-KEY-nexus.secret --export-secret-key <KEY_ID>
~~~

The private key and passphrase are only provided to Nexus via the Signing Key/Passphrase fields of managed Yum Proxy/Group repositories. Do not distribute the private key to clients or commit it to repositories. The public key can be published via Raw Hosted or an approved key endpoint.

### 10.2. Configuring Proxy/Group

1. Open the repository configuration.
2. Fill **Signing Key** with the full private key content.
3. Enter the corresponding Passphrase if the key is protected.
4. Save and trigger a metadata request/build as appropriate.
5. Distribute the public key to clients.

If a Group generates merged metadata, the Group's signing key can be configured separately to sign the final metadata. Setting a key on a member Proxy does not automatically prove the Group output is signed with the same key; inspect the configuration and final repodata.

## 11. Configuring Yum/DNF Clients and Two Layers of GPG Checks

### 11.1. Client Repo File

Example `/etc/yum.repos.d/nexus.repo`:

~~~ini
[nexus]
name=Nexus Repository
baseurl=https://nexus.example.internal/repository/yum-all/$releasever/os/$basearch/
enabled=1
gpgcheck=1
repo_gpgcheck=1
gpgkey=file:///etc/pki/rpm-gpg/RPM-GPG-KEY-nexus
priority=1
~~~

The URL must match the actual Yum Group layout; do not copy `releasever/basearch/os` paths if the upstream/group uses a different endpoint.

### 11.2. Distinguishing gpgcheck and repo_gpgcheck

| Setting | What It Checks | Required Key |
|---|---|---|
| `gpgcheck=1` | GPG signature of the **RPM package** | Public key of the RPM signer |
| `repo_gpgcheck=1` | GPG signature of the **repository metadata** | Public key that signed repodata, e.g., Nexus metadata key |

These two keys may differ. A Yum repo file allows declaring multiple public keys in the `gpgkey` property. Do not assume enabling `gpgcheck` also verifies `repomd.xml`; that belongs to `repo_gpgcheck`.

Sonatype documents Yum `.repo` examples deliberately setting `repo_gpgcheck=0` alongside `gpgcheck=1` to verify RPMs. Organizations may enable metadata verification if corresponding signatures and keys are configured. Establish a consistent trust policy; do not change to `gpgcheck=0` just to get a package installed.

### 11.3. Refreshing Cache and Installing

~~~bash
dnf clean all
dnf makecache
dnf repolist -v
dnf info acme-agent
dnf install acme-agent-1.2.0-1.el9.x86_64
~~~

On older systems using yum:

~~~bash
yum clean all
yum makecache
yum repolist
yum install acme-agent
~~~

DNF is backward-compatible with part of Yum behavior and typically works with Nexus Repository 3 per documentation, though Sonatype notes **new Yum v4 features are not supported**; verify specific client capabilities.

## 12. Support Scope, Migration, and Version Limitations

### 12.1. Yum v4

Current Sonatype documentation states Nexus Repository **does not support new Yum v4 features**. DNF may work due to backward compatibility with repository metadata and older behaviors, but do not assume every new DNF/Yum v4 feature is supported.

Test on the exact OS release/client version: `dnf makecache`, `repoquery`, install/update, GPG package verification, metadata verification, and `releasever`/`basearch` resolution.

### 12.2. No Direct Upgrade for Nexus 2 Yum Repositories to Nexus 3

Sonatype explicitly notes that **upgrading Yum repositories from Nexus Repository 2 to Nexus Repository 3 is not supported**. Do not use general repository database upgrade procedures assuming Yum data will migrate automatically. If migration is needed:

1. Provision new Yum Hosted/Proxy repositories on Nexus 3.
2. Preserve source RPMs and manifests/hashes from the legacy system.
3. Re-upload RPMs into the new layout with the right Repodata Depth.
4. Generate/rebuild metadata.
5. Recreate Group members and verify common endpoint layout.
6. Verify signatures, `comps.xml`, client package resolution, and checksums.
7. Cut over only after consumer smoke tests.

Do not delete Nexus 2 or source data before having a verified migration and rollback plan.

## 13. CI/CD Workflows for OS Packages

APT and Yum do not share upload mechanics, but both require separating **build**, **sign**, **publish**, **metadata generation**, and **consumer verification**.

### 13.1. APT Pipeline

~~~mermaid
flowchart TD
    A["Source + release version"] --> B["Build DEB"]
    B --> C["Lint / test / dependency check"]
    C --> D["Generate checksum and package manifest"]
    D --> E["Publish DEB to APT Hosted"]
    E --> F["Nexus generates + signs repository metadata"]
    F --> G["Client apt update using public key"]
    G --> H{"Install and verify PASS?"}
    H -->|Yes| I["Release / promote"]
    H -->|No| J["Stop and investigate"]
~~~

Gates should verify:

- Package name/version/architecture match the release manifest.
- DEB is built on a pinned toolchain with properly declared dependencies.
- Package signature (if required) is created in the package pipeline; not confused with Nexus metadata signature.
- Publisher uploads to the right APT Hosted; client reads the right distribution/component.
- Public key has been distributed and fingerprint verified.
- `apt update` and install tests pass using a read-only account.
- Package SHA-256 and provenance are stored.

### 13.2. Yum Pipeline

~~~mermaid
flowchart TD
    A["Source + release version"] --> B["Build RPM"]
    B --> C["rpmlint / tests / dependency check"]
    C --> D["Sign RPM with package key"]
    D --> E["HTTP PUT to Yum Hosted"]
    E --> F["Nexus generates repodata"]
    F --> G["Client refreshes metadata and verifies GPG"]
    G --> H{"Install test PASS?"}
    H -->|Yes| I["Expose via Yum Group"]
    H -->|No| J["Stop and rebuild metadata/investigate"]
~~~

Gates should verify:

- RPM NEVRA (Name, Epoch, Version, Release, Architecture) matches the release manifest.
- RPM is signed with the package-signing key per trust policy.
- Upload path satisfies Repodata Depth and common endpoint convention.
- Repodata generation completes; do not rely solely on HTTP PUT returning success.
- If using a Group, metadata has merged and package queries through the Group return the right RPM.
- `gpgcheck` and `repo_gpgcheck` are tested independently per policy.
- CI records SHA-256, build ID, signing key ID/fingerprint, and repository URL.

### 13.3. Do Not Share the Same Secret Across All Jobs

| Identity | Required Permissions | Should Not Have |
|---|---|---|
| CI build | Build/test; no Nexus admin needed | Permission to delete repositories |
| APT publisher | Upload to assigned APT Hosted | Realm/blob store administration |
| Yum publisher | PUT RPM/comps to assigned Yum Hosted | Write permission to all repositories |
| Linux consumer | Read from APT Hosted/Proxy or Yum Group | Package upload |
| Repository operator | Configure repos, rotate metadata keys, run rebuild tasks | Using admin tokens in routine builds |

Signing private keys should be managed in a secret manager/HSM or organization-approved mechanism. Only signing jobs need access; never create copies of private keys in source trees, container images, or logs.

## 14. Verifying API, Packages, and Metadata

### 14.1. Listing Repositories

Nexus Repository 3 provides a REST API to list repositories:

~~~bash
curl --fail --silent --show-error \
  --user "$NEXUS_READ_USER" \
  "https://nexus.example.internal/service/rest/v1/repositories" |
  jq -r '.[] | [.name, .format, .type, (.online | tostring), .url] | @tsv'
~~~

Confirm APT/Yum formats and Hosted/Proxy/Group types match the design. Listing via API does not prove client protocol, metadata generation, GPG verification, or merge semantics; real client tests are still necessary.

### 14.2. Verifying APT

For APT Hosted/Proxy:

1. Browse distributions and components in Nexus.
2. Download `InRelease` or `Release`/`Release.gpg` via the repository URL.
3. Verify signatures using the trusted public key.
4. Read the `Packages` index and confirm package name/version/architecture.
5. Download the DEB and compare checksums against the package manifest.
6. Run `apt update`/`apt-cache policy` on a clean test machine.

With Proxy re-signing, use Nexus's public key; with passthrough, use the upstream key. While a metadata rebuild is running, HTTP 503 may occur temporarily per documentation. Wait for rebuild completion and check upstream; never disable signature verification to bypass errors.

### 14.3. Verifying Yum

For Yum Hosted/Proxy/Group:

1. GET `repodata/repomd.xml` from the expected endpoint.
2. Check primary metadata contains the expected RPM/NEVRA.
3. If Group, confirm packages from members sharing the endpoint layout are merged.
4. Download the RPM and verify the GPG package signature with the trusted key.
5. If `repo_gpgcheck` is enabled, verify repodata signature with the metadata signing key.
6. Run `dnf`/`yum makecache`, `repoquery`/`info`, and install on a test machine.

A PUT returning HTTP 2xx is insufficient to prove a package is ready: metadata may take around 60 seconds to generate. Inspect `repomd.xml` after generation.

## 15. Troubleshooting Common Issues

| Symptom | Possible Cause | Resolution |
|---|---|---|
| APT Group not visible in Create Repository | APT Group is not in the format support matrix | Use multiple APT sources or external mirror aggregation; do not try creating unsupported recipes |
| `apt update` returns 404 | Wrong distribution/component, URL missing root/path, blocked by Enforce Distribution | Check codename, endpoint, remote URL, and client source entry |
| Enforce Distribution on but all suites still accessible | Distribution is blank, fail-open behavior per docs | Set a specific distribution and test that other suites are rejected |
| APT reports NO_PUBKEY or invalid signature | Client missing public key, wrong upstream/Nexus key, or metadata not rebuilt | Verify fingerprint, signing mode, rebuild metadata, and `signed-by` |
| APT receives 503 after changing signing | Metadata is rebuilding | Wait for task/rebuild completion, check logs/tasks, and retry |
| DEB package downloads but apt cannot find it | Metadata does not contain package or wrong component/architecture | Check Packages index and repository metadata |
| APT Snapshot install gets 404 | Snapshot contains metadata only; binary not cached or lost | Ensure binaries exist before snapshotting; do not treat snapshots as backups |
| Yum Hosted rejects RPM | Repodata Depth mismatch with path | Choose suitable depth; fix path or rebuild metadata after adjusting config |
| RPM upload succeeds but dnf does not see it immediately | Metadata generation incomplete (typically ~60 seconds) | Wait, inspect `repomd.xml`; run Rebuild Yum Metadata if needed |
| Yum Group missing RPM from Hosted | Member layout does not share endpoint convention | Align `releasever/basearch/os` path and Repodata Depth |
| Yum Group does not merge metadata | Different endpoint paths or Group metadata not yet generated | Compare member endpoints, trigger Group request/search, inspect repodata |
| `gpgcheck` passes but repodata signature fails | Only package signature was verified | Configure metadata signing key and `repo_gpgcheck` per policy |
| `repo_gpgcheck` fails | Missing/wrong public metadata key or repodata unsigned | Check Proxy/Group Signing Key, public key, and client config |
| RPM signature fails | RPM unsigned or package key differs from client's trusted key | Sign RPM in build pipeline, distribute right public package key |
| RHEL Yum Proxy 401/403 or TLS failure | Missing entitlement/client cert, truststore, or subscription access | Check client certificate, JVM truststore/keystore, remote auth |
| Yum v4 feature does not work | Nexus does not support new Yum v4 features | Use compatible workflows or evaluate another repository manager |
| Upgrading Nexus 2 to 3 breaks Yum repository | Direct Yum repository upgrade is unsupported | Create new repository and migrate RPMs/metadata via procedure |
| Client uses wrong repository | BaseURL/`sources.list` points directly upstream or wrong Group | Check repo config, priority, cache, and DNS/TLS |

### 15.1. Classifying Errors by Layer

- **Client config:** `sources.list`/deb822 or `.repo`, distribution, component, `releasever`, `basearch`.
- **Repository config:** format/type, remote URL, blob store, Repodata Depth, members, layout.
- **Trust/auth:** public key, private signing key, passphrase, TLS/CA, role/privilege.
- **Metadata:** APT Release/Packages or Yum `repodata/repomd.xml`, rebuild timing.
- **Package:** DEB/RPM wrong architecture, dependencies, checksum, signature, or version.

Collect Nexus version, repository name/type, redacted URLs, distro/`releasever`, package version, architecture, HTTP status, checksum, and timestamp. Never log passwords, private keys, passphrases, entitlement certificates, or Authorization headers.

## 16. Hands-On Exercise: Deploying Internal APT and Yum

**Scenario:** The organization runs two host groups: Ubuntu 24.04 and Rocky Linux 9. The Platform team needs to cache public packages and distribute the internal package `acme-agent`. The Nexus instance supports APT and Yum.

### Task A — Designing APT

1. Create an APT Proxy pointing to the Ubuntu archive, selecting distribution `noble`.
2. Decide between passthrough or re-signing; specify which key clients must trust.
3. Create an APT Hosted with distribution `noble` and a dedicated GPG metadata key.
4. Upload DEBs for required architectures.
5. Because APT has no Group, declare two separate sources or design an approved upstream aggregation.
6. Test `apt update`, `apt-cache policy`, `apt install`, and package hashes.
7. Rotate a test key on staging and run `Apt - Rebuild Apt metadata`; verify client trust rollover.

### Task B — Designing Yum

1. Create a Yum Proxy pointing to an appropriate Rocky/RPM upstream.
2. Create a Yum Hosted with path `9/os/x86_64/` and Repodata Depth `3`.
3. Build and sign an RPM with a package-signing key.
4. HTTP PUT the RPM into Hosted.
5. Wait for repodata generation, inspect `repomd.xml`/primary metadata.
6. Create a Yum Group containing Hosted and Proxy with a common endpoint layout.
7. Configure the client file with `baseurl` using `releasever`/`basearch`.
8. Test `gpgcheck` and `repo_gpgcheck` independently if required by policy.

### Task C — Negative Permission Testing

- APT reader can run `apt update`/install but cannot upload DEBs.
- APT publisher can only upload to the assigned Hosted repository.
- Yum reader can run `dnf makecache`/install from Group but cannot PUT RPMs.
- Yum publisher cannot modify signing configuration or delete repositories.
- Client public keys match fingerprints; private keys never appear on clients.

### Task D — Analyzing Results

| Test | Sample Result | Conclusion |
|---|---|---|
| APT Proxy + Hosted created successfully | PASS | Matches the two supported types |
| Create APT Group | No recipe available | Matches support matrix limit; choose multiple sources |
| `apt update` with Nexus key on Proxy passthrough | Signature fail | Client trusts wrong key; use upstream key or enable re-signing |
| Yum PUT returns 201 but immediate `dnf makecache` misses RPM | Metadata not yet generated | Wait for generation and check repodata |
| Yum Hosted has RPM but Group misses it | Mismatched endpoint layout | Align path/depth and regenerate metadata |
| `gpgcheck` passes but `repo_gpgcheck` fails | Package key correct, metadata key wrong/missing | Fix metadata trust path independently |

**Pass criteria:** learners choose the right types per format matrix; configure signing/keys accurately; upload packages to Hosted; install via clients from intended endpoints; explain APT Group limits, Repodata Depth, and Yum Group merging; and record checksums and evidence without exposing secrets.

## 17. Production Operations Checklist

- [ ] Verified format matrix: APT Hosted/Proxy; Yum Hosted/Proxy/Group.
- [ ] Do not design or document APT Group as an available feature.
- [ ] Distribution, component, architecture, and Flat settings match APT upstream.
- [ ] APT signing mode (passthrough/re-signing) is clear; clients use the right public key.
- [ ] Hosted APT signs metadata; package-level signatures handled by pipeline if needed.
- [ ] GPG keys have owner, expiry, rotation, backup, and metadata rebuild procedures.
- [ ] Yum Remote Storage URL/entitlement/TLS match upstream.
- [ ] Repodata Depth and RPM folder layout designed before upload.
- [ ] Yum Layout Policy chosen intentionally; Strict when only accepting RPM/comps.
- [ ] Yum Group member endpoint layouts are compatible and metadata merge is verified.
- [ ] Distinguished `gpgcheck` from `repo_gpgcheck`.
- [ ] RPM signatures and metadata signatures verified with the right keys.
- [ ] Checked repodata generation timing and rebuild task.
- [ ] Checked Yum v4 limitations and avoided direct Yum repo upgrades from Nexus 2 to 3.
- [ ] Client source/baseurl, release/distribution, and architecture are accurate.
- [ ] Read/write permissions separated; secrets excluded from Git/logs.
- [ ] Backup, retention, cleanup, monitoring, and rollback documented.

## 18. Official References

### Sonatype Nexus Repository

1. [Sonatype — Formats](https://help.sonatype.com/en/formats.html): format/type support table, confirming APT has no Group.
2. [Sonatype — APT Repositories](https://help.sonatype.com/en/apt-repositories.html): APT Proxy/Hosted, distribution, flat, passthrough/re-signing, GPG, snapshots, and client.
3. [Sonatype — Yum Repositories](https://help.sonatype.com/en/yum-repositories.html): Yum Proxy/Hosted/Group, Repodata Depth, layout, upload, repodata generation, and client.
4. [Sonatype — GPG Signatures for Yum Proxy/Group](https://help.sonatype.com/en/gpg-signatures-for-yum-proxy-group.html): metadata signing, key distribution, `repo_gpgcheck`, and package signature separation.
5. [Sonatype — Proxying RHEL Yum Repositories](https://help.sonatype.com/en/proxying-rhel-yum-repositories.html): remote RHEL authentication and TLS client certificates.
6. [Sonatype — Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html): APT distribution/flat/signing and Yum Repodata Depth/Layout Policy.
7. [Sonatype — Repository Management](https://help.sonatype.com/en/repository-management.html): Hosted/Proxy/Group and repository administration.
8. [Sonatype — Feature Matrix](https://help.sonatype.com/en/nexus-repository-feature-matrix.html): edition and format support.

### Linux Packaging Standards and Clients

9. [Debian — apt-secure](https://manpages.debian.org/apt-secure): archive signatures and APT trust model.
10. [Debian — sources.list](https://manpages.debian.org/sources.list): suite, component, architecture, and source entries.
11. [DNF Documentation](https://dnf.readthedocs.io/): client configuration, repository metadata, and package operations.
12. [RPM Documentation](https://rpm.org/documentation.html): RPM packages, metadata, and GPG signature concepts.

**Remember:** APT and Yum both have Hosted/Proxy, but only **Yum has Group** in the current support matrix. APT requires multiple source entries or upstream aggregation to combine sources. For APT, distinguish passthrough from re-signing, and metadata signatures from DEB signatures. For Yum, choose the right Repodata Depth/layout, ensure Group members share the endpoint convention, wait for repodata generation, and separate `gpgcheck` from `repo_gpgcheck`. Always test with real `apt`/`dnf`/`yum` clients before moving repositories to production.
