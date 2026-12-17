# Encryption of Stored Data and Key Management

> **Chapter:** Secure Storage  
> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Scope:** Container images, Docker writable layers, bind mounts/named volumes, Kubernetes PersistentVolume/PersistentVolumeClaim/CSI, Kubernetes Secrets/etcd, cloud/on-prem storage, object stores, backups/snapshots, KMS/HSM, and encryption key lifecycles.  
> **Learning principle:** Use synthetic data and provisioned lab environments; never format/wipe real devices, never print keys, and never modify production KMS/etcd configurations during practice.

Encryption of stored data (*encryption at rest*) protects copies of data when sitting on storage media, snapshots, backups, or storage systems controlled by another party. However, a running container normally reads/writes **already-decrypted data** through filesystems or APIs. Therefore, merely flipping an "encrypted" flag on a volume is insufficient: you must know **who controls the keys**, how keys are delivered to workloads, which data falls outside encryption scope, and what happens when credentials or nodes are compromised.

This lesson ties storage protection into all of DevSecOps: designing images without leaking secrets; restricting Linux privileges and mount paths; selecting secure Docker volumes or Kubernetes CSI storage; organizing keys through KMS/HSM; verifying encryption in CI/CD and deployment environments; monitoring, rotating, and responding to incidents.

## Learning Objectives

After this lesson, learners can:

1. Distinguish data **at rest**, **in transit**, and **in use**, and identify which adversaries each encryption layer does or does not protect against.
2. Compare disk/block encryption (LUKS/dm-crypt, cloud block-volume encryption), filesystem encryption, database TDE, application/field-level encryption, and object-store encryption.
3. Fully inventory Docker/Kubernetes data storage locations: image layers, container writable layers, named/bind volumes, node ephemeral storage, logs, image/build caches, PVCs, snapshots, backups, and registries.
4. Design Docker Compose using **host mounts already encrypted and unlocked by operators**, read-only rootfs, minimal writable paths, non-root privileges, and appropriate tmpfs.
5. Understand that Kubernetes PVCs/StorageClasses/CSI **do not automatically guarantee encryption**; configuration evidence and backend/driver/key policy/snapshot/node states must be verified.
6. Distinguish Base64 Kubernetes Secrets from API server/etcd **Encryption at Rest**, secret managers, and volume encryption.
7. Explain data encryption keys (**DEKs**), key encryption keys (**KEKs**), envelope encryption, KMS/HSM, key identifiers, AAD, nonces, key versions, and identity-based access.
8. Design key lifecycles: creation, storage, use, authorization, backup/recovery, rotate/rewrap/re-encrypt, revoke/disable, destruction, and auditing.
9. Perform **non-destructive** verification on Docker/Kubernetes in authorized environments and distinguish "encryption enabled" evidence from "recoverability tested" evidence.
10. Write runbooks for key exposure, KMS outages, lost volumes, or copied snapshots; identify limits of crypto-erasure and rollbacks.
11. Build security gates, operational checklists, threat modeling exercises, and disaster recovery plans grounded in RPO/RTO and key accessibility.

## 1. Encryption at Which State? Start from the Threat Model

### 1.1. Three States of Data

| State | Container Example | Typical Controls | Common Limitations |
|---|---|---|---|
| **At rest** | Database PVC blocks, host volumes, snapshots, backups, log files | LUKS/dm-crypt, storage encryption, TDE, application encryption | Legitimate workloads can still read plaintext after unlocking |
| **In transit** | API ↔ DB, app ↔ object storage, node ↔ remote storage | TLS/mTLS, network encryption, authenticated protocols | Does not protect stored plaintext files |
| **In use** | Process memory, page cache, actively queried data | Least privilege, memory isolation, confidential computing per env, app security | Disk encryption does not turn RAM into ciphertext |

**Disk encryption does not replace TLS**, and TLS does not replace backup encryption. A service might use TLS when uploading to an object store yet store plaintext on an unencrypted disk, or encrypt a PVC yet send credentials over internal plaintext HTTP.

### 1.2. Which Adversaries Are Within Scope?

| Threat Scenario | Can Encryption at Rest Help? | Conditions/Limitations |
|---|---|---|
| Lost/stolen powered-off disk, un-unlocked volume | **Yes**, if algorithms, key protection, and coverage are right | Keys do not sit on the same drive in an attacker-accessible way |
| Exposed raw block snapshot/copy | **Possibly**, if the snapshot holds ciphertext and keys stay separate | Depends on backend/snapshot format; verify with provider |
| Media repurposed or returned | **Possibly** | Key lifecycle, secure/crypto erase, and remaining copies |
| Adversary reads a backup without key access | **Yes** | Backups encrypted separately; never store plaintext/keys together |
| Container suffers RCE; app mounts an unlocked volume | **Insufficient** | Processes with filesystem/API access normally read plaintext |
| Docker daemon/host root compromised | **Insufficient** | Host can read unlocked mounts, process memory, or grab keys via runtime |
| App DB account stolen | **Insufficient** | Valid accounts can query plaintext through DB/TDE |
| KMS principal with decrypt rights abused | **Insufficient** | IAM/KMS audits, context constraints, rate limits, separation of duties |
| Data deletion or ransomware on a mounted volume | **No** | Backup versioning/immutability, RBAC, and recovery remain mandatory |

**Central question:** "Where is the data ciphertext, where does it become plaintext, who can perform that conversion, and where is the evidence?". An "encrypted" label alone leaves this unanswered.

### 1.3. Four Trust Domains

```mermaid
flowchart LR
  APP["Container process / application"]
  FS["Mounted filesystem / page cache"]
  BLK["Encrypted block or storage service"]
  DISK["Physical disk / snapshot / backup"]
  KMS["KMS/HSM + identity policy"]
  APP -->|"plaintext read/write"| FS
  FS -->|"kernel/storage encryption"| BLK
  BLK -->|"ciphertext at rest"| DISK
  KMS -->|"key unwrap/authorize"| BLK
```

The diagram is conceptual. With cloud storage, DEKs/KEKs may be handled by the storage service on the backend; with LUKS, kernel device-mapper handles encryption after unlocking; with application-level encryption, ciphertext is produced right inside the app before hitting the filesystem. Where plaintext↔ciphertext conversion happens **determines** which adversaries are blocked.

### 1.4. Writing a Minimal Threat Model

Before choosing a technology, document:

1. **Data:** PII, secrets, logs, backups, caches, databases, artifacts, or public data?
2. **Storage locations:** Docker volumes, host binds, Kubernetes PVCs, ephemeral volumes, node local disks, snapshots, object stores?
3. **Principals accessing:** app UID, DBA, node root, cluster admin, cloud storage operator, backup service, KMS admin?
4. **Threats:** media loss, snapshot leaks, compromised containers, malicious insiders, ransomware, key loss, regional outages?
5. **Decryption boundary:** app, DB engine, kernel, storage controller, or cloud provider?
6. **Required assurances:** confidentiality, integrity, authenticity, availability, deletion/recovery, residency/audit?
7. **Recovery capability:** RPO, RTO, key backups, restores, rollbacks, cross-region policies?

A requirement to "encrypt the PVC" is incomplete without defining the data, key owner, backup method, post-node-reboot unlock behavior, and service account permissions.

## 2. Encryption Layers: No Single Choice Fits All Data

### 2.1. Full-Disk / Block-Level Encryption

Examples: Linux dm-crypt/LUKS2, cloud-managed block-volume encryption, encrypted SAN/storage arrays.

**Strengths:** Transparent to applications once mounted; can cover filesystems, data files, and multiple block copies per backend. Often requires little to no code change.

**Limitations:** Once unlocked/mounted, users with filesystem read permissions or host root can read plaintext. Sector-level XTS encryption typically protects block confidentiality and **does not automatically provide authentication/tamper integrity**. Filesystem integrity, backups, access controls, or authenticated storage mechanisms are needed if the threat model requires them.

### 2.2. Filesystem-Level Encryption

Some filesystems/layers support file/directory-level encryption or operate atop an encrypted block device. Protection of metadata, filenames, key eviction, snapshots, and mount semantics depends on the implementation. Do not assume the entire host disk/logs/caches are covered just because one directory has an encryption flag.

### 2.3. Database Transparent Data Encryption (TDE)

TDE encrypts database files/logs/temp data via DB engine mechanics, generally transparently to queries.

**Important limitations:** Users/roles permitted to query data still receive plaintext; TDE does not replace database authorization, SQL injection prevention, audits, TLS, or encryption of exports/backups unless explicitly covered by the product. Backups, WALs, binlogs, and replication streams require separate verification per DB/vendor.

### 2.4. Application-Level or Field-Level Encryption

The application encrypts data before sending it to the DB/object store:

- Reduces trust placed in storage/DB administrators when the app holds separate keys.
- Can protect specific sensitive fields before data hits search indexes/backups.
- Requires designing AAD, nonces, key versions, indexing/search, migrations, and decrypt permissions.

**Trade-offs:** Sorting/searching/deduplication becomes harder; bugs in nonce/key management or custom crypto can break security. Use reviewed libraries/vaults/KMS SDKs and appropriate authenticated encryption (AEAD) modes; never invent algorithms.

### 2.5. Object-Store Encryption

Object stores may offer server-side encryption with provider-managed keys or customer-managed keys, or client-side encryption prior to upload.

During reviews, establish:

- Which buckets/objects/key versions have encryption enabled?
- Does default encryption apply to **existing objects**, or only new writes?
- Which keys and regions do snapshots/replicas/cross-region copies use?
- Is IAM for get/decrypt/key use separated from IAM for object reads?
- Are object versioning, retention/immutability, and deletion controlled?
- Can metadata, logs, and object names still leak?

Do not equate "SSE enabled" with clients not needing TLS, or a compromised app being unable to read plaintext via the API.

### 2.6. Quick Decision Comparison

| Option | Typically Suits | Primary Protection | Does Not Automatically Protect Against |
|---|---|---|---|
| Host LUKS/dm-crypt | On-prem Docker volumes, node local storage | Offline raw disks/media | Host root or apps after mount |
| Cloud encrypted block PVC | StatefulSet/PVC via cloud CSI | Volumes/snapshots per provider | Pods authorized to read mounted data |
| DB TDE | DB data files and engine-specific backups | Storage outside the engine | SQL users authorized to query |
| App/field encryption | Ultra-sensitive fields, shared DBs | Storage/DB access lacking keys | Compromised app performing decryption |
| Object-store SSE | Artifacts, backups, uploads | Object bytes at rest | API principals with decrypt/read |
| Client-side object encryption | Data needing keys isolated from provider | Provider sees only ciphertext | Compromised client/app holding keys |

Most high-value systems combine **multiple layers**: encrypted PVCs + database authentication/TDE where needed + TLS + KMS IAM + encrypted backups + workload least privilege.

## 3. Crypto Concepts to Understand Before Managing Keys

### 3.1. Encryption Does Not Mean "Everything Is Secret"

An encryption system must address:

- **Confidentiality:** Parties without the key cannot read contents.
- **Integrity:** Detecting unauthorized data modification.
- **Authenticity:** Verifying data and metadata belong to the exact expected context/origin.
- **Availability:** Keys/recovery remain usable during incidents.
- **Key separation:** Never use one global key across all tenants/datasets/regions.

Block encryption using AES-XTS is common for disk confidentiality, yet does not provide authenticated encryption like AES-GCM. If an attacker can alter raw blocks, a dedicated integrity/tampering threat model is required. For application messages/records, prefer appropriate AEAD with proper nonce/AAD handling per library.

### 3.2. Symmetric Keys, KEKs, and DEKs

- **DEK (Data Encryption Key):** Key used to encrypt the actual data; can be per volume, object, record, or dataset.
- **KEK (Key Encryption Key):** Key wrapping/protecting DEKs. Usually managed or protected by KMS/HSM.
- **CMK/KMS key:** Provider-specific naming for customer-managed keys; not necessarily the key directly encrypting every data byte.
- **Key version/identifier:** Metadata identifying the exact key for later decryption or rewrapping.

With **envelope encryption**, typically:

1. Generate a DEK using a cryptographically secure RNG or KMS data-key API.
2. Encrypt data with the DEK using the proper mode.
3. Wrap the DEK with the KEK/KMS, storing the **wrapped DEK** alongside ciphertext metadata if architecture permits.
4. On read, an authorized workload calls KMS to unwrap the DEK and decrypt data.
5. Never store a **plaintext DEK** beside ciphertext or inside images/configs/logs.

### 3.3. Envelope Encryption Model

```mermaid
flowchart TD
  APP["Authorized workload identity"]
  KMS["KMS/HSM-managed KEK"]
  DATA["Dataset / file / object"]
  DEK["Random DEK (temporary in memory)"]
  CT["Ciphertext + metadata + wrapped DEK"]
  APP -->|"authorized generate/unwrap"| KMS
  KMS -->|"wrapped DEK/key operation"| DEK
  DATA -->|"AEAD encrypt with DEK"| CT
  DEK -->|"encrypt/decrypt data"| CT
```

The diagram illustrates roles; actual APIs may return plaintext data keys to process memory, return only cryptographic results, or offer hardware-backed execution depending on the provider. Having KMS manage the KEK **does not guarantee** plaintext DEKs avoid process memory if the application performs encryption locally.

### 3.4. AEAD, Nonces, and AAD

For application-level encryption:

- Use AEAD such as AES-GCM or ChaCha20-Poly1305 through a **reviewed library**; never roll custom AES/nonce logic.
- Nonces must satisfy the cipher mode's uniqueness requirement **under the same key**; nonce reuse in many AEAD schemes breaks confidentiality/integrity.
- AAD (Associated Authenticated Data) can cryptographically bind ciphertext to tenant ID, record type, schema/version, or object context without encrypting those fields.
- Store metadata required for decryption: algorithm, key ID/version, nonce, tag, encoding, and referenced AAD context.
- Never put plaintext secrets/keys in metadata, logs, or backup manifests.
- Authentication/tag verification failures must fail decryption; never fall back to plaintext.

To avoid mistakes, prefer envelope-encryption SDKs/providers that enforce formatting and nonce management instead of inventing ad-hoc ciphertext formats.

### 3.5. Key Storage Differs from Key Use

A key stored in an HSM/KMS may be non-exportable as plaintext, yet any identity permitted to call `Decrypt`/`UnwrapKey` can still read data (directly or indirectly). Therefore control **permission to use the key**, not just "does the key leave the HSM".

If a workload holds both `read ciphertext` and `decrypt`, an attacker compromising that workload can read plaintext. If a storage administrator holds only snapshots without decrypt permissions, encryption provides a meaningful risk-reduction layer.

### 3.6. Never Build "Demo" Crypto with XOR/Base64

Base64/hex/compression/obfuscation **is not encryption**. Never XOR with a password, directly hash a password as an AES key, or split keys across multiple env vars for "extra security". Labs in this lesson use **metadata simulation and read-only observation**; when real encryption is needed, use official approved tools/libraries and non-sensitive data.

## 4. Inventorying Docker and Container Runtime Storage Surfaces

### 4.1. Containers Write to More Than One Volume

| Where Data Exists | Examples | Can Hold Sensitive Data? | Encryption Controls to Evaluate |
|---|---|---|---|
| Image layers & registry | Artifacts containing COPY'd configs/certs/tokens | Yes, if build hygiene is poor | Registry backend/storage encryption; never embed secrets upfront |
| Builder/cache | BuildKit cache mounts, intermediate layers, contexts | Yes: source, package credentials, temp artifacts | Builder disks, remote caches, lifecycle and access |
| Container writable layer | Files written by app outside mounts | Yes: temp data/crash dumps | Docker data-root/host disk encryption; read-only rootfs where possible |
| Named Docker volume | DB files, uploads, queue data | Yes | Volume driver/backend/host mount encryption |
| Bind mount | `/srv/app-data`, `/var/log/app` | Yes | Which encrypted filesystem/device backs the **host path** |
| tmpfs mount | `/tmp`, IPC/temp secret files | Yes | Data in RAM; check swap/core dumps/page cache/snapshots |
| Container logs | stdout/stderr via Docker log driver | Yes if app logs PII/tokens | Host log storage or remote logging encryption/retention |
| Host journal/audit | Kernel/runtime/daemon logs | Yes | Host filesystem, log pipeline, and access permissions |
| Registry/remote artifact store | Images, SBOMs, provenance, backups | Yes, including metadata | Backend/object store encryption, identity, and retention |
| Host OS/daemon metadata | Docker state, mounts, snapshots | Yes | Host disk encryption, RBAC, and audit |

If you encrypt only the database's named volume, CSV exports in `/tmp`, debug logs containing tokens, or BuildKit caches can still sit on unencrypted storage.

### 4.2. Docker Named Volumes Are Not Encrypted Automatically

Example:

```yaml
services:
  database:
    image: registry.example.invalid/team/db@sha256:REPLACE_WITH_REAL_DIGEST
    volumes:
      - db-data:/var/lib/database

volumes:
  db-data:
```

`db-data` is a **named volume**, not an encryption toggle. With the default `local` driver on Linux, data normally lives under Docker-managed host storage; at-rest protection depends on where Docker's data-root/volume directory sits and the host/backend encryption mechanism. With volume plugins/network storage, behavior varies by driver.

**Conclusions require evidence:** Which volume driver? Where is data physically/logically stored? Does the host filesystem sit on an encrypted block device? Do snapshots/backups retain encryption and key policies?

### 4.3. Docker Container Writable Layer

Running containers typically have a temporary writable layer. Files outside volumes can reside in Docker runtime storage until the container is removed, depending on storage driver and lifecycle. Never assume it is encrypted just because the DB volume is encrypted.

Minimize sensitive data landing in the writable layer by:

- Setting `read_only: true` when supported by the app.
- Using scoped writable volumes for durable data.
- Using bounded tmpfs for suitable temporary data.
- Shipping application logs via an encrypted/retention-controlled pipeline.
- Never writing tokens/private keys into crash dumps, stacktraces, or temporary artifacts.

### 4.4. Docker Host-Root Privileges Matter Greatly

Even when a bind mount holds encrypted data and the container runs as a non-root UID:

- A rootful Docker daemon or host admin can spawn another container mounting the same path.
- Host root can generally observe the contents of **mounted unlocked filesystems**.
- An attacker compromising the app with DB file read access can read plaintext from the mount or via DB queries.

Disk encryption primarily stops raw-media/snapshot attackers **lacking the key**; it does not reduce host root privileges. Combine host hardening, Docker socket restrictions, user namespaces/rootless where suitable, and separation of duties.

### 4.5. Tmpfs Does Not Replace All At-Rest Controls

`tmpfs` is temporary memory and generally does not write directly to a volume filesystem like a named volume. However:

- Contents sit in node RAM and carry exposure risks via memory/core dumps.
- Kernel swap can write pages to disk depending on configuration and behavior.
- Hibernation, crash dumps, or hypervisor snapshots are additional boundaries to check.
- Data is lost when the mount/container stops; unsuitable for persistent DBs.
- Oversized tmpfs causes memory pressure/OOM.

If temporary data holds secrets, inspect host swap encryption, core dump policies, memory limits, lifecycles, and access rights.

### 4.6. Logs, Backups, and Shadow Copies

Consider an encrypted database whose workflow runs:

```text
Database data files: encrypted PVC
Nightly export: /tmp/customers.csv        (plaintext?)
Backup agent cache: /var/cache/backup      (encrypted?)
Remote backup: bucket A / replica bucket B
App logs: json-file driver on node disk
CI fixture: test-data.csv in build context
```

To claim "data is encrypted at rest", trace **every copy** in the data flow. Checking only StorageClass/PVC is insufficient.

## 5. Linux Host Encryption: LUKS2/dm-crypt and Protection Layers

### 5.1. Operating Model

A common on-prem approach creates an encrypted block device with dm-crypt/LUKS2, unlocks/mounts the filesystem at a host-managed path, and bind-mounts that path into Docker.

```mermaid
flowchart TD
  DISK["Physical disk / virtual block device"]
  LUKS["LUKS2 header + encrypted data sectors"]
  MAP["Open dm-crypt mapped device"]
  FS["Filesystem mounted at /srv/secure/app-data"]
  VOL["Docker bind mount or volume path"]
  PROC["Container process UID 10001"]
  KMS["Passphrase / TPM / KMS unlock policy"]
  DISK --> LUKS --> MAP --> FS --> VOL --> PROC
  KMS -->|"authorized unlock"| MAP
```

Docker/Compose need not know the passphrase once the host mounts the filesystem; that is an **operational convenience**, yet also defines the boundary: host admins and authorized processes reading the mount see plaintext after unlock.

### 5.2. LUKS Scope and What Is Not Automatically Encrypted

- Only the block device/partition/file-backed device **underneath the mapping** is covered.
- Docker data-root, container logs, or swap on **another device** are not automatically encrypted.
- Data copied out to another system may be plaintext.
- LUKS headers/keyslots hold metadata; key backups/recovery must be protected.
- AES-XTS is commonly used for sector confidentiality and does not provide authenticated integrity.
- Unlocked mounts do not prevent containers with matching UID/permissions from reading data.

### 5.3. Safety Rules for LUKS Devices

Commands like `cryptsetup luksFormat`, `mkfs`, `wipefs`, `dd`, and partitioning operations can **irreversibly wipe data** if given the wrong path. **This lab neither requires nor provides procedures to format real devices.**

In enterprise environments, platform/storage administrators must:

1. Identify exact devices by hardware/identity metadata rather than volatile `/dev/sdX` names.
2. Verify environment classification, owner, backups, and confirm the device holds no data to keep.
3. Govern passphrases/keyslots/TPM/KMS unlock policies through change management.
4. Create filesystems/mounts and protect boot-unlock paths.
5. Test post-reboot unlock/restore and recovery capabilities.
6. Hand off the **approved mount path** to the Docker workload owner.

Learners should only review evidence on a pre-prepared lab VM; never alter device mappings.

### 5.4. Non-Destructive Observation on an Authorized Host

Read-only commands (printing no keys) on a Linux lab:

```bash
# Inspect which filesystem backs the authorized mount path.
findmnt -T /srv/secure/app-data -o TARGET,SOURCE,FSTYPE,OPTIONS

# List block devices, mountpoints, and types (non-modifying).
lsblk -o NAME,TYPE,FSTYPE,MOUNTPOINTS

# View mapper names only if permitted by the platform owner.
ls /dev/mapper
```

`findmnt`/`lsblk` outputs provide **indicators only**. They cannot alone prove volume/snapshot/backup encryption policies or key protection. When a `crypt` mapping appears, cross-check with the storage administrator and reviewed configurations.

**Never run:** `cryptsetup luksDump --dump-master-key`, options exporting raw keys, `luksFormat`, `luksErase`, `luksRemoveKey`, or destructive disk operations. Learners must never print passphrases/master keys as evidence.

### 5.5. Data-Root Encryption Differs from Bind Mount Encryption

If Docker's data-root sits on an encrypted filesystem yet an app bind-mounts `/data-plain` outside it, the bind mount can still store plaintext. Conversely, bind-mounting an encrypted path does not cover the writable layer in a separate Docker data-root.

**When reviewing Docker deployments, tabulate every path** and identify which encrypted device/backend covers it.

### 5.6. Unlocking on Reboot

Common operational failures:

- KMS/TPM unavailable at host boot → filesystem fails to mount.
- Docker service starts before the encrypted mount is ready → service creates directories on the underlying plaintext path (if uncontrolled).
- Key passphrases embedded in boot scripts/cloud-init or logs.
- Cloned nodes sharing an identity unlock multiple out-of-scope volumes.

Design startup dependencies so services launch only when the **encrypted mount is actually ready**; verify the mount source and key authorization, not just directory existence. Alert when mounts are unavailable; fail closed instead of accidentally writing plaintext into an empty underlying directory.

### 5.7. Keyslots and Recoverability

LUKS provides keyslots/metadata to manage multiple unlock credentials within design limits. When rotating passphrases/credentials:

- Distinguish unlock credentials from the volume master key; changing a passphrase does not re-encrypt all data sectors.
- Maintain header/recovery backup plans per `cryptsetup` docs and security policy.
- Never keep recovery keys on the same disk/backup they protect.
- Never remove an old keyslot before verifying the new credential unlocks and restores in a lab.
- If master key compromise is suspected, rotating passphrases/keyslots alone can be **insufficient**; data re-encryption/migration and incident review are required.

Never perform keyslot operations on production during practice. Storage owners must supply reviewed evidence without disclosing keys.

## 6. Cloud Block Volumes and Object Storage: Services Encrypt, Yet IAM Remains Key

### 6.1. Provider-Managed Encryption vs. Customer-Managed Keys

Cloud providers typically offer block volume encryption at the storage service:

- **Provider-managed keys:** Provider manages the key lifecycle within the service boundary.
- **Customer-managed keys (CMK/CMEK):** Organization manages key policies, rotation, enable/disable, and audits in KMS as supported by the provider.
- **External/HYOK variants:** In some setups, keys or key authorization depend on external systems; features/availability vary by provider.

Do not assume CMK means the provider can never handle plaintext in any situation: always read the security model, trust boundaries, service integrations, and API operations.

### 6.2. What Must Be Verified on Cloud Volumes

| Question | Required Evidence |
|---|---|
| Is encryption actually enabled on the volume? | Provider volume/storage API, encryption state, volume ID |
| Which key is used? | Key ARN/URI/ID/version/region (never key material) |
| Who creates/attaches volumes? | Cloud IAM/service principal and audit trail |
| Are snapshots encrypted? | Snapshot metadata, key mapping, account/region copy policies |
| Does cross-region replication have matching keys? | Replica configuration and destination-region KMS policies |
| Can node/CSI identities decrypt/attach? | Effective IAM/KMS authorization and service integration |
| What happens if the key is disabled? | Provider behavior verified in lab and DR plan |
| Do backup restores work? | Isolated restore tests, permissions, and key availability |
| Does delete remove every copy? | Retention, backup lifecycles, legal holds, replicas |

A StorageClass named `encrypted`, a tag `kms: enabled`, or a variable `ENCRYPTION=true` **does not** prove the backend volume is encrypted. Obtain actual provider state.

### 6.3. Platform Group Examples (Without Assuming Flags)

- AWS EBS/EBS CSI: inspect EBS volume encryption, KMS key policies, CSI driver IAM, and snapshot-copy key semantics.
- GCP Persistent Disk/PD CSI: inspect disk encryption, CMEK if used, service agents/identities, and regions/snapshots.
- Azure Managed Disks/Disk CSI: inspect encryption options/disk encryption sets/Key Vault identities and restore behavior.
- Ceph/RBD/Longhorn/OpenEBS/on-prem SAN: check the **exact backend and driver version** to see at which layer encryption at rest is supported; never infer from the CSI name.

These examples indicate areas to inspect, not guarantees that every feature exists in all regions/versions/tiers.

### 6.4. Object Storage for Backups and Exports

Typical data flow:

```text
Application -> export file -> uploader -> object bucket -> replica bucket
                     |             |              |
                   local disk?   TLS?         SSE/KMS + IAM?
```

Review each step:

1. On which disk/tmpfs is the export created, and could logs/debug expose it?
2. Does the uploader use TLS and verify the target endpoint's identity?
3. Does the bucket enforce default encryption, deny insecure transport, and apply least-privilege IAM?
4. Do new/old objects and versions/replicas share the same protection level?
5. Is KMS decrypt permission separated from bucket read permission?
6. Do backup objects have retention/immutability against ransomware?
7. Can restores be tested in an independent yet properly authorized account/region?

### 6.5. Never Use Encryption as an Excuse to Skip Access Controls

An actor holding `storage:Read` and `kms:Decrypt` or application access can retrieve plaintext via APIs. Therefore combine:

- Least-privilege IAM, workload identities, and audits.
- Network restrictions/private endpoints where suitable.
- Secrets management/credential rotation.
- Bucket/volume versioning, immutable backups, and anomaly alerts.
- Key policies separating key managers from data managers when required.

## 7. Docker Compose: Using Encrypted Host Storage Without Giving Apps Disk Keys

### 7.1. Compose Has No Universal Volume Encryption Flag

There is no generic Compose property like:

```yaml
# NOT VALID UNIVERSAL COMPOSE ENCRYPTION SYNTAX.
volumes:
  app-data:
    encrypted: true
```

Never invent this field and claim data is encrypted. Compose describes mounts, volume drivers, and options supported by the driver/Engine; encryption is determined at the host/filesystem/volume plugin/storage backend or application layer.

### 7.2. Authorized Docker Lab Architecture

The host storage owner has pre-prepared:

```text
Pre-provisioned encrypted host filesystem
    /srv/secure/app-data     # mounted from encrypted device
    owner UID:GID 10001:10001
    readable/writable per policy only
Docker/Compose:
    app container UID 10001
    read_only rootfs
    RW bind only /var/lib/app
    tmpfs for /tmp
```

**Never deploy if the host path is merely an empty directory on a plaintext filesystem.** Before running Compose, the platform must verify the mount source. If the encrypted device failed to unlock/mount while the mountpoint directory exists, containers can inadvertently write data onto the underlying unencrypted filesystem.

### 7.3. Reference Compose Manifest

```yaml
name: secure-storage-lab

services:
  app:
    image: registry.example.invalid/team/app@sha256:REPLACE_WITH_REAL_DIGEST
    user: "10001:10001"
    read_only: true
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    volumes:
      - type: bind
        source: /srv/secure/app-data
        target: /var/lib/app
        read_only: false
        bind:
          create_host_path: false
    tmpfs:
      - /tmp:size=33554432,mode=1777
    mem_limit: 256m
    pids_limit: 128
    logging:
      driver: local
    networks:
      - app-net

networks:
  app-net: {}
```

**Mandatory prerequisites before running:**

- `REPLACE_WITH_REAL_DIGEST` must be a real digest from an approved registry; the sample cannot deploy as-is.
- The host path is mounted on encrypted storage **with preflight/boot dependencies** preventing container startup if the mount is unready.
- Docker Compose/Engine support `bind.create_host_path: false` depending on version; this avoids one form of auto-creating source paths, yet **does not prove the mount is encrypted**.
- The image supports UID 10001, read-only rootfs, and writable data path without requiring root.
- `logging: driver: local` still writes logs onto the Docker host. Encrypt host log storage, control retention, and avoid secrets in logs; never assume this log driver auto-encrypts.
- Volumes have backup, restore, permissions/SELinux labeling, and key recovery plans.
- Service network egress/ingress requires review; the example omits TLS/auth/app routing.

This is a **sample for review**, not a production-ready deployment.

### 7.4. Fail Closed When Mount Is Unready

Never check only:

```text
test -d /srv/secure/app-data
```

A directory existing **does not mean** the encrypted filesystem is mounted. Preflight checks must verify mount topology, device mapping, and the mountpoint identity published by the storage owner:

- Does the source of `findmnt -T /srv/secure/app-data` match the approved encrypted mapping?
- If Docker data-root uses nested bind paths, does the bind source sit on the right filesystem?
- Does systemd/service orchestration ensure mount readiness before Docker/Compose starts?
- If KMS/unlock fails, does the service halt rather than writing plaintext into an empty directory?
- After host reboots, are encrypted storage mounts and backup schedules verified?

If unverifiable, conclude `STORAGE_NOT_VERIFIED` and block stateful workload release.

### 7.5. Named Volumes with the `local` Driver

When using:

```yaml
volumes:
  app-data:
    driver: local
```

`driver: local` does not mean the volume is encrypted. Docker's data-root might sit on an encrypted filesystem or the volume driver might target an encrypted backend, yet you must verify the mountpoint/device/backend. Never assume all Docker named volumes reside on the same disk.

### 7.6. Separate Applications from Disk Unlock Material

Containerized apps only need **read/write data permissions** at the mount path; normally they do not need:

- LUKS passphrases.
- Root keys or keyslot credentials.
- Permission to invoke host `cryptsetup`.
- Access to `/dev/mapper` or block devices.
- `privileged: true` or `CAP_SYS_ADMIN` to unlock volumes.

The host/platform owner or storage controller handles unlock/mount; the app owner receives a storage path/quota with specific ownership/permissions. Putting passphrases in Compose `environment` both leaks credentials and violates responsibility boundaries.

### 7.7. Docker Rootless Is a Separate Layer of Defense

Docker rootless or Podman rootless lowers engine/workload privileges on the host, yet **does not automatically enable at-rest encryption** for named volumes. Conversely, an encrypted host volume does not stop a rootful daemon from mounting/reading data once unlocked. Control layers complement rather than replace each other.

## 8. Kubernetes PV/PVC, CSI, and StorageClass

### 8.1. PV/PVC Is Not an Encryption Algorithm

- **PersistentVolume (PV):** Cluster storage resource provisioned statically or dynamically.
- **PersistentVolumeClaim (PVC):** Workload request for capacity/access mode/storage class.
- **StorageClass:** Describes the provisioner and provisioning parameters; encryption parameter semantics **depend on the CSI driver/backend**.
- **CSI driver:** Integrates Kubernetes with a storage implementation (cloud block API, distributed storage, filesystem, or custom driver).
- **Snapshot/VolumeSnapshot:** Resource capturing volume state if CSI/snapshot controller supports it; snapshot encryption depends on backend.

**Mistake to avoid:** `storageClassName: encrypted-gold` is just a name. No Kubernetes standard ensures any StorageClass containing "encrypted" actually provisions an encrypted volume.

### 8.2. Verified PVC Provisioning Flow

```mermaid
flowchart TD
  POD["Pod / StatefulSet"]
  PVC["PVC requests storageClassName"]
  SC["StorageClass"]
  CSI["CSI controller / node plugin"]
  BACK["Cloud/SAN/Ceph backend volume"]
  KMS["KMS + IAM / key policy"]
  SNAP["Snapshot / backup / replica"]
  POD --> PVC --> SC --> CSI --> BACK
  CSI -->|"backend key operation"| KMS
  BACK --> SNAP
```

Key questions:

1. Which CSI provisioner and version does the StorageClass use, and are its encryption parameters valid?
2. Does the actual backend volume ID show encryption enabled?
3. Which KMS key ID/region/policy is used?
4. What permissions does the CSI controller/node service identity hold, and which actors hold key grants?
5. Does plaintext appear on node filesystems, ephemeral caches, or other filesystems?
6. What encryption/key semantics do snapshot clones, volume expansions, restores, and cross-region copies retain?
7. During node/cluster restarts or KMS unavailability, how do volume attach/mount failures behave?

### 8.3. Sample StorageClass Is a Platform *Contract*, Not Auto-Encryption

Assume the platform owner already provisioned an actual StorageClass named `encrypted-gold` and provided backend attestation/documentation:

```yaml
# DO NOT create StorageClasses yourself: managed by the platform owner.
# This is only a sample PVC referencing an attested StorageClass.
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: app-data
  namespace: storage-lab
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: encrypted-gold
  resources:
    requests:
      storage: 2Gi
```

**Limitations:** A PVC request does not verify encryption. `ReadWriteOnce` is an attach/mount access mode, not filesystem RBAC. Depending on driver/nodes, multiple Pods on the same node can access an RWO volume; if strict exclusivity is needed, inspect `ReadWriteOncePod` and CSI support while maintaining OS/file permissions.

### 8.4. Pod Referencing a PVC and `securityContext`

```yaml
# REFERENCE MANIFEST; deploy in an authorized lab cluster only after
# verifying image digest, PVC, namespace, and image behavior.
apiVersion: v1
kind: Pod
metadata:
  name: storage-demo
  namespace: storage-lab
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
  containers:
    - name: app
      image: registry.example.invalid/team/app@sha256:REPLACE_WITH_REAL_DIGEST
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: durable
          mountPath: /var/lib/app
          readOnly: false
  volumes:
    - name: durable
      persistentVolumeClaim:
        claimName: app-data
```

Controls like `runAsUser`, `fsGroup`, `readOnlyRootFilesystem`, capabilities, and `allowPrivilegeEscalation` are **runtime access controls**, not encryption flags. `fsGroup` and volume ownership depend on the CSI driver/`fsGroupPolicy` and filesystem; ownership adjustments can be slow or ignored by drivers. Verify actual effects rather than elevating privileges to bypass mount errors.

### 8.5. Provider-Specific StorageClasses

Some CSI drivers support provider-specific parameters requesting encrypted volumes or customer-managed keys. **Never invent fake parameters** like `encrypted: true` for all CSI drivers: drivers may ignore them, fail, or apply different defaults. During review:

- Read documentation for the exact driver and storage backend versions.
- Verify platform-owner-managed StorageClasses/parameters.
- Inspect actual provisioned volume metadata via backend APIs.
- Inspect KMS key policies, role bindings, and audit events.
- Test snapshots/restores independently, not trusting StorageClass names.

### 8.6. `Bound` Does Not Equal `Encrypted`

A PVC in `Bound` phase means the claim bound to a matching PV—it **does not** prove blocks are encrypted. A Pod in `Running` phase also does not prove encrypted storage. Encryption evidence must come from the provider/backend, CSI documentation/config, and real policy tests.

### 8.7. Volume Snapshots and Clones

For `VolumeSnapshot`, clones, or restores:

- Does the snapshot use the same encryption key or a different key?
- Are cross-account/cross-region copies encrypted?
- Which users can `get/list/watch` snapshot metadata or create restore PVCs?
- Can a new snapshot become a plaintext export?
- Will the KMS key needed for restore remain available throughout retention?
- Is there an immutability/retention/backup policy separate from ordinary snapshots?

Never infer "source PV is encrypted ⇒ all copies are encrypted under the same policy". Snapshot/replica capabilities must be verified per backend.

### 8.8. CSI Node Plugin and Where Plaintext Appears

With server-side storage encryption, the node plugin may mount a filesystem decrypted by the storage service on access while raw backend media stays encrypted. With host-side encryption, keys/mappers may sit on the node. Boundaries differ:

- Node root can typically read mounted filesystems.
- Pods with `volumeMount` and sufficient filesystem permissions read plaintext.
- CSI node plugins are usually high-privilege components; keep them patched, control plugin images, and restrict service identities.
- Secrets passed to CSI drivers (if any) must be protected and never logged.
- Volume mount cleanup, node detaches, and node replacements can leave caches/temp data outside encryption scope.

**Review nodes/CSI/control plane** alongside volume encryption.

### 8.9. CSI Inline Ephemeral Volumes and `emptyDir`

Disk-backed `emptyDir` normally uses node ephemeral storage, **not automatically inheriting encryption from persistent PVCs**. `emptyDir.medium: Memory` uses tmpfs with the memory/swap limits noted earlier. CSI ephemeral volumes have lifecycles/drivers and encryption depending on implementation.

For workloads storing sensitive temp data/secrets, evaluate:

- Is `emptyDir` disk or memory?
- Are node ephemeral disks/swap encrypted?
- Do container logs/crash dumps contain plaintext?
- Does the ephemeral volume/CSI driver have an appropriate key policy?
- What are TTL, quotas, and cleanup on Pod reschedule/restart?

Never use `emptyDir` for data required after Pod deletion; it is tied to Pod lifecycle.

## 9. Kubernetes Secrets and API Server/etcd Encryption at Rest

### 9.1. Why Are Base64 Kubernetes Secrets Insufficient?

Kubernetes Secrets normally have Base64-encoded `data`. Base64 only changes representation; it is not encryption. Anyone with API read access to Secrets can decode data, even if etcd encryption at rest is enabled.

Encryption at rest for Kubernetes API resources protects data **inside etcd/storage backends** (per API server config). It does not replace:

- RBAC on `get/list/watch secrets`.
- Workload isolation and Pod creation/Secret mounting restrictions.
- Node protection and process memory access controls.
- Secret managers/workload identities/rotation.
- Audit logs and network TLS to the API server/etcd.

### 9.2. `EncryptionConfiguration` Is a Cluster Admin Control

The Kubernetes API server can configure encryption-at-rest providers for resources such as Secrets. Supported provider types vary by version, for example:

- `identity`: unencrypted data; can be kept to read legacy unencrypted data during migration.
- `aescbc`: symmetric encryption managed by API server; requires protecting key material and rotation plans.
- `secretbox`: another symmetric encryption option depending on implementation/version.
- `kms`: KMS plugin integration; protocol/provider versions vary by Kubernetes release, supporting key wrapping and external key control.

Provider ordering, migration steps, and API availability vary across Kubernetes versions. Always consult official docs and your distribution's guidance. **Never modify `encryption-provider-config` on the control plane during this lab.**

### 9.3. Provider Order and Legacy Data

When enabling encryption at rest:

1. Verify the API server actually loaded the config from the exact source and all API server instances match.
2. The first provider in the list is normally used for **new writes**; subsequent providers support reading legacy data per design.
3. Secrets created before enabling encryption **are not automatically re-encrypted just by updating the config file**; a safe migration/rewrite procedure per version guidance is needed.
4. Maintain encrypted etcd backups, a key recovery plan, and restore tests.
5. Never destroy/deactivate old keys/providers before dependent resources and etcd backups are handled or a restore strategy exists.

Do not run bulk rewrites across all production Secrets just to test encryption: that can heavily impact the API server, controllers, key access, and audits. Migration belongs to the platform owner under change/rollback control.

### 9.4. KMS v2 and External Key Management

With KMS integration:

- External KMS/plugins must be deployed and operated with high availability matching the control plane.
- The API server needs proper identity/permissions to encrypt/decrypt resources.
- KMS permissions/requests must be logged and monitored without recording plaintext keys or Secret values.
- Key rotation/disabling must account for reading existing resources and restoring old snapshots.
- KMS outages can break API operations; DR plans and tests are mandatory.
- KMS integration protects etcd ciphertext, **not preventing principals with RBAC from reading Secrets via the API**.

A cluster with encrypted etcd still faces leak risks if Secrets are mounted into containers or exported into CI artifacts.

### 9.5. Etcd Encryption Differs from PVC Encryption

| Data Type | Storage Layer | Primary Protection Configuration |
|---|---|---|
| Kubernetes Secret object `data` | Kubernetes API/etcd | API server Encryption at Rest, RBAC, audit, KMS |
| PVC containing database data files | Block/file storage backend | CSI/backend storage encryption, KMS, filesystem permissions |
| Secrets written by app to DB | PVC/DB | DB/field/PVC encryption per design |
| Pod logs containing passwords | Node log storage / log collector | Secret redaction, log storage encryption, RBAC/retention |
| Docker image containing leaked API token | Registry/image layers | **Remove token, rotate**; registry encryption does not stop leaks on image pull |

An organization can have encryption enabled for Secrets in etcd while PVCs remain plaintext, or vice versa. Both must be verified independently.

### 9.6. Secret Access Is Bigger Than Encoding

In Kubernetes, `list` or `watch` on Secrets in a namespace can expose many secret values; permissions to create workloads/mount Secrets can also yield indirect access. Mitigate with:

- Per-namespace/service-account RBAC.
- Disable auto-mounting ServiceAccount tokens when unnecessary; use `automountServiceAccountToken` and workload identities.
- Admission/policies restricting privileged Pods, host access, volume mounts, and namespace escalation.
- Secret managers/external secrets/CSI secret stores where suitable, still evaluating node exposure.
- Rotating credentials upon container/namespace compromise.

### 9.7. Verifying Without Exposing Secret Data

Platform owners can supply **sanitized attestations**:

```text
Cluster: lab-cluster
Kubernetes version: <recorded>
Encrypted resources: secrets (and others if configured)
Provider: KMS-backed, supported version
Key reference: non-secret key ID
API server instances checked: all
Existing-data migration completed: yes/no/unknown
etcd backup encryption + restore test: pass/fail
Evidence owner, timestamp, config revision, audit link
```

Never request `kubectl get secrets --all-namespaces -o yaml`, and never paste etcd key material or `EncryptionConfiguration` containing symmetric keys into tickets/PRs. Even `kubectl get secret NAME` can reveal metadata/key names; inspect only when authorized and clearly needed.

## 10. KMS, HSM, and Key Authorization Architecture

### 10.1. How Does KMS Differ from HSM?

- **KMS (Key Management Service):** API/governance layer for key policies, identities, authorization, versions, lifecycles, auditing, and cryptographic operations. KMS may rely on HSMs to protect key material.
- **HSM (Hardware Security Module):** Hardware device/module protecting keys and executing operations with specific assurances depending on product/certification. Not every KMS feature executes inside the same HSM.
- **Secrets manager:** Manages secret values/credentials, rotation, and leases; not necessarily a cryptographic key/data-key-wrapping API.
- **TPM:** Hardware providing keys/sealing/attestation for a single host; not equivalent to cross-region KMS or HSM clusters.

Choose based on threat model, key custody requirements, latency, availability, jurisdiction, and storage driver support.

### 10.2. Separating Permissions into Distinct Roles

| Role | Required Permissions | Must Not Have |
|---|---|---|
| Application workload | Decrypt/unwrap **only app's own key/context** | KMS admin, key export, key deletion |
| Storage controller/CSI | Key-use/grants needed for attach/provision | Org-wide admin or all-tenant access |
| KMS key admin | Key policies/rotation and metadata | Default read access to all application data |
| Security auditor | Read-only key metadata/audits | Decrypt plaintext or alter policies |
| Backup operator | Create snapshots/restores per policy | Delete master keys, arbitrary prod decrypt |
| Break-glass operator | Controlled emergency access, MFA/approval/time-bound | Long-lived keys/API tokens or daily use |

**Separation of duties**: someone permitted to copy ciphertext should not automatically hold decrypt rights, and key administrators should not automatically read all storage. Depending on the product, admin roles can indirectly grant themselves permissions; enforce guardrails, policy boundaries, and independent audits.

### 10.3. Workload Identity Is Better Than Static Cloud Keys

When an app in Kubernetes must call KMS:

1. Workload uses an identity issued by the cloud provider or internal system (service account federation, workload identity, SPIFFE/SPIRE, etc., as supported).
2. Identity is bound to cluster, namespace, service account, and workload trust conditions.
3. KMS policy allows only operations such as `Decrypt`/`GenerateDataKey` on the specific key.
4. Encryption context/AAD or resource claims are checked where supported by the service.
5. API calls are audited and alerted on anomalies; short-lived credentials refresh automatically.

Never put a permanent cloud access key into a Kubernetes Secret mounted across Pods just to call KMS. If federation is unavailable, protect short-lived/rotated credentials via a secret manager and limit blast radius.

### 10.4. Both Key Policies and Identity Policies Need Review

A workload holding IAM `kms:Decrypt` yet denied by the key policy may still fail to use the key (or vice versa depending on provider model). Never treat a single role-assignment line as proof of effective access. Inspect:

- Effective IAM/resource-based key policies/grants.
- KMS key ARN/URI/ID, state, and region.
- Allowed principals, actions, encryption context, and service conditions.
- Cross-account/cross-region permissions.
- Separation between key admins and security auditors.
- Logging/audit events and lockout prevention.

### 10.5. Key Identifiers Are Not Key Material

Deployment metadata can record:

```yaml
# KEY-FREE METADATA TEMPLATE
encryption:
  mode: envelope
  key_reference: "kms://tenant-a/region-x/key/app-data"
  key_version_policy: "provider-managed"
  owner: "team-app-data"
  review_due: "2027-03-31"
```

**This is not real KMS config**, just a documentation sample. Key IDs/URIs are generally not cryptographic secrets, yet can reveal sensitive infrastructure details, so control sharing. Never record plaintext DEKs, KEKs, KMS bearer tokens, private keys, or HSM PINs.

### 10.6. KMS Encryption Context and Tenant Isolation

When supported by the provider, bind key use with encryption context/AAD attributes such as:

```text
Tenant = tenant-a
Dataset = customer-profile
Environment = production
Region = region-x
Key ref = app-data-key
```

**Note:** Encryption context is normally non-secret metadata that can appear in audit logs. Never put passwords, PII, or tokens inside context. Context provides security only when cryptographically bound and **actively enforced by authorization policies**; merely logging a string in the app does not restrict decryption.

### 10.7. Limiting Key Sprawl

Do not create thousands of keys lacking owners, inventories, rotation/retention, or recovery plans. Nor should you use a single global KEK for all data just for operational convenience.

Balanced practice:

- Key per data classification/tenant/environment/region per threat model.
- DEK per volume/object/dataset when suitable; shared KEK at a reasonable trust-domain boundary.
- Key names/aliases aid management, yet mutable aliases do not replace immutable key-version references when decrypting historical data.
- Key inventories linking datasets, PVC/volume IDs, snapshots, backups, and workloads.
- Limits/quotas/monitoring on decrypt calls, key states, and latency.

## 11. Key Lifecycle: Create, Use, Rotate, Revoke, Destroy

### 11.1. Key Lifecycle as a State Machine

```mermaid
stateDiagram-v2
  [*] --> Proposed
  Proposed --> Approved
  Approved --> Created
  Created --> Active
  Active --> RotationPending
  RotationPending --> Active
  Active --> DecryptOnly
  DecryptOnly --> Retired
  Active --> Suspended
  Suspended --> Active
  Retired --> DestroyScheduled
  DestroyScheduled --> Destroyed
  Destroyed --> [*]
```

This is an illustrative internal model; each KMS/HSM has distinct states and behaviors (enabled/disabled, pending deletion, scheduled destroy, imported key material, replicas). **Never perform key deletion in labs.**

### 11.2. Stage-by-Stage Rules

| Stage | Control | Evidence |
|---|---|---|
| Request/approval | Data classification, owner, jurisdiction, usage scope | Change record, approver |
| Generate | CSPRNG/KMS-approved key creation, proper algorithm/strength | KMS key ID/version, no material exported |
| Store | Suitable KMS/HSM/secret store, access boundaries | Key protection attestation, policies |
| Distribute/use | Workload identity, least privilege, TLS, key-use audit | Allowed principals/contexts/operations |
| Rotate | New key version, rewrap/new writes/re-encrypt per plan | Migration scope, old/new decrypt tests |
| Suspend/revoke | Disable/deny key operations per incident/risk | Audit, impact, recovery |
| Retire | Unused for new encrypts yet kept if needed for old decrypts | Retention map, backup inventory |
| Destroy | After checking backups/replicas/legal holds and approvals | Deletion schedule, recovery/crypto-erase evidence |

### 11.3. Types of "Rotation" Frequently Confused

**Type A — Rotate wrapping KEK / rewrap DEKs**

- Issue a new KEK version or change the DEK-wrapping mechanism.
- Unwrap/re-encrypt wrapped DEKs under the new KEK if architecture requires.
- Data ciphertext may remain **unchanged**, since the old DEK continues encrypting the data.
- If the DEK was exposed, merely rewrapping under a new KEK **does not fix** that exposure.

**Type B — Rotate DEK for new data**

- New writes use the new DEK.
- Old records/blocks can still be decrypted with the old DEK; old key versions must be retained.
- Common when KMS automatic key rotation does not re-encrypt all historical data.

**Type C — Re-encrypt existing data with a new DEK/key**

- Read old data, decrypt, and re-encrypt using a new key/nonce in a controlled workflow.
- May require migrations, extra storage space, crash consistency, checksums, and rollbacks.
- Protect plaintext across pipelines, process memory, temp files, logs, and backups.
- If plaintext was already stolen, re-encrypting **does not recall leaked copies**.

**Type D — Rotate LUKS/keyslot unlock credentials**

- Replace a passphrase or keyslot credential unlocking the same volume key, per design.
- Does not rotate the volume master key or re-encrypt data.
- Test the new credential before retiring the old one; maintain header/recovery key backup policies.

### 11.4. Rotation Comparison Table

| Scenario | What Must Be Done? | What Not to Conclude |
|---|---|---|
| Old KEK version nearing end of lifecycle | Create/activate new version, rewrap where needed, keep old decrypt capability | "Every data byte has been re-encrypted" |
| Tenant DEK exposed | Isolate, rotate DEK, re-encrypt affected datasets, investigate access | "Just changing the KMS alias was enough" |
| Employee with LUKS passphrase departs | Replace credential/keyslot safely and check master-key threat | "Passphrase rotation protects against master-key leak" |
| Key admin access compromised | Lock/revoke principal, audit key-policy changes, audit key use | "Keys can't export so no data leaked" |
| Cloud CMEK disabled | Check provider attach/read behavior, snapshot recovery, restores | "All volumes instantly became unreadable in RAM" |
| Backups need restore after 2 years | Retain managed old decrypt capability until retention ends | "Deleting old keys to save cost is harmless" |

### 11.5. Sample Rotation Plan

```yaml
# DOCUMENTATION MODEL — not a KMS API or deployment manifest.
rotation_id: KEYROT-LAB-2027-001
dataset: "customer-profile"
environment: "lab"
current_key_ref: "kms://lab/key/app-data/v1"
target_key_ref: "kms://lab/key/app-data/v2"
strategy: "rewrap-DEK-and-new-writes"
owner: "team-platform"
security_reviewer: "team-security"
scope:
  - "volume-lab-a"
  - "snapshot-lab-a"
prechecks:
  - "backup-restore-tested"
  - "key-v2-permissions-reviewed"
  - "decrypt-old-record-test-passed"
  - "rollback-plan-reviewed"
postchecks:
  - "new-writes-use-v2"
  - "legacy-ciphertext-still-readable"
  - "key-use-audit-correct"
retire_v1_when: "all-dependent-data-migrated-and-retention-cleared"
```

Key/volume names are fixtures only. `rewrap-DEK-and-new-writes` **does not** re-encrypt all old ciphertext; if data falls within key compromise scope, the migration plan must change accordingly.

### 11.6. Rotation Can Be Zero-Downtime, Yet Not by Default

A zero-downtime plan typically:

1. Inventories all consumers/data records/volumes/snapshots/regions using the old key.
2. Creates the new key version and updates IAM/grants.
3. Deploys code/drivers supporting **reading both old and new keys**, writing new data with the new key.
4. Canary-tests encrypt/decrypt and restores on lab data.
5. Rewraps or background-re-encrypts old data in checkpointed batches.
6. Monitors KMS latency/errors, failed decrypts, app availability, and storage usage.
7. Retires the old key only once all dependent data/snapshots/backups are handled or covered by decrypt-only retention.
8. Verifies recovery documentation afterward.

KMS or storage driver limits may force a maintenance window. Never promise zero downtime before verifying backend support.

### 11.7. Revoking/Disabling Keys During Incidents

Disabling a KMS key can halt writes, mounts, restores, or decrypts depending on where the key is used and provider/workload caching. Do not treat key disabling as an "absolute safe kill switch" without testing; already-open volumes or cached plaintext DEKs may remain readable temporarily or from processes holding plaintext.

Coordinate the incident commander, application/DB owner, platform/KMS team, and backup operator; weigh containment, forensic preservation, and business continuity.

### 11.8. Crypto-Erasure and Its Limits

*Cryptographic erasure* renders ciphertext undecryptable by destroying or disabling required keys under a verified model. It is meaningful only if:

- **Every** copy of data in scope was actually encrypted under the destroyed/unrecoverable key.
- No out-of-scope plaintext exports, logs, caches, snapshots, or backups exist.
- No key replicas, old key versions, escrow/recovery copies, or previously unwrapped DEKs remain.
- A provider-verified deletion/disable process exists, accounting for propagation/retention delays.
- Does not violate retention/legal hold and disaster recovery obligations.

Merely deleting a key alias, deleting a Kubernetes Secret, or shutting down an app **does not prove crypto-erasure**. If the key is a shared KEK across multiple datasets, destroying it can wipe data outside the intended deletion scope.

## 12. Backups, Snapshots, Replication, and Disaster Recovery

### 12.1. An Encrypted Backup Does Not Mean It Is Restorable

A secure backup must satisfy **confidentiality, integrity, and recoverability**. If ciphertext survives yet the KMS key was destroyed, the account locked, or the key region unavailable, data cannot be recovered.

Questions:

- Which key encrypts snapshots; is it still active/decrypt-only?
- Does the backup pipeline emit temporary plaintext to disk or logs?
- Do key policies grant access to the restore identity in the DR region/account?
- How long are old key versions kept relative to backup retention?
- Do immutable backups exist against ransomware/deletion?
- Are independent restore tests run per RPO/RTO with data validation?

### 12.2. Reference Backup Flow

```mermaid
flowchart LR
  DB["Database on encrypted PVC"]
  SNAP["Encrypted snapshot/backup"]
  REPL["Replica store / second region"]
  KMS1["Primary KMS key"]
  KMS2["DR-region key + grants"]
  REST["Isolated restore validation"]
  DB --> SNAP --> REPL --> REST
  KMS1 --> SNAP
  KMS2 --> REPL
  KMS2 --> REST
```

One provider may support copying encrypted snapshots with destination-region/account re-encryption keys; another may follow different rules. The diagram shows **control points**, not feature guarantees across all backends.

### 12.3. Controlling Copies and Exports

| Copy | Common Vulnerability | Control |
|---|---|---|
| Local snapshot | Snapshot inherits overly broad shared key/privileges | Snapshot IAM, encryption/key identity, retention |
| Cross-region copy | Missing key/grants in target region | Per-region KMS policies and restore tests |
| DB dump | Plaintext dumped to temporary disk | Encrypted output/path, protected pipeline, cleanup |
| Log archive | Logs hold tokens/PII, public default bucket | Redaction, SSE/CMEK, access policy, retention |
| Developer export | Prod data copied to unencrypted laptop | Data masking, DLP, access controls, policy |
| CI artifact | Test fixtures/data snapshots persist long-term | Sanitization, encryption, deletion policies |
| ETL/data lake | Intermediate files lose owner/key lineage | Per-dataset KMS context, access audits |

### 12.4. RPO/RTO Include Key Access

Suppose DB backups meet a 15-minute RPO and 4-hour RTO, yet KMS admin approval takes 8 hours. Technically backups might be intact, yet the **overall system recovery target fails**. Include key acquisition/authorization, KMS endpoints, IAM, networking, and operator availability in DR tests.

### 12.5. Recovery Drills

In an authorized lab environment:

1. Create/receive a dummy backup containing no production data.
2. Confirm the snapshot/backup is encrypted per backend metadata.
3. Ensure the restore identity holds permissions scoped strictly to DR.
4. Restore into an isolated namespace/account/region per provider docs.
5. Verify checksums/integrity and confirm the app reads data with the right schema.
6. Record duration, KMS audit events, and actual key versions used.
7. Clean up lab resources through change control with the proper owner (never delete production resources).

This lesson's lab does not require touching real storage backends; the checklist can be executed as a tabletop if no sandbox is available.

### 12.6. Prevent Attackers from Deleting Both Keys and Backups

If one principal holds rights to delete volumes, delete backups, and schedule key deletion, ransomware or an insider can inflict unrecoverable data loss. Separate duties:

- Application identity only reads/writes data and uses keys.
- Backup service creates/reads backups; cannot delete keys.
- KMS admin manages keys yet requires approval and audit for disable/delete.
- Security auditor reads logs; cannot decrypt/delete.
- Break-glass uses MFA, approvals, and immutable logs.

### 12.7. Keep Keys Long Enough to Decrypt Historical Data

A key version retired from **new encryption** must not necessarily be deleted immediately. It may still be needed for:

- Backups not yet past retention.
- Snapshots that were not rewrapped.
- Un-re-encrypted legacy data.
- Legal holds or forensic evidence.
- Cross-region DR copies with different key mappings.

Key retention must align with **data retention**, not merely a 90-day rotation schedule or an arbitrary default.

## 13. Secrets, Identities, and Key Delivery Paths into Workloads

### 13.1. Places Never to Keep Plaintext Keys

| Location | Risk |
|---|---|
| Git repository / Compose YAML | Exposed via clones, history, PRs/forks |
| Dockerfile `ARG`/`ENV`/`RUN` | Exposed via layers, history, build cache, logs |
| Container image labels | Inspectable by any registry pull user |
| Kubernetes ConfigMap | Not designed for secrets; Base64 does not save it |
| CI variables printed to logs | Secrets copied to log collectors |
| Named volume alongside ciphertext | Storing raw DEK next to ciphertext breaks key separation |
| App exception/crash reports | Plaintext keys/tokens/records may appear |
| Shell history/CLI arguments | Process `argv` or history can be read |
| Developer laptops | Often lack consistent disk encryption/MDM/retention policies |

A **wrapped DEK** designed to live near ciphertext under envelope encryption may be valid, since it requires the KMS KEK to unwrap. **Plaintext DEKs/KEKs** do not belong there.

### 13.2. KMS Authorization Model for Applications

```text
Pod with service account identity
   |
   | identity federation / short-lived credential
   v
KMS policy verifies principal, key and context
   |
   | returns authorized cryptographic result
   v
Application AEAD decrypts only needed records
   |
   v
Plaintext held briefly, avoid logs/exports
```

Minimize plaintext DEK lifetime in memory per library/KMS provider, yet never assume memory zeroization is guaranteed in garbage-collected runtimes. The goal is minimizing privileges, lifetimes, and exposure surfaces; never claim memory dumps are impossible.

### 13.3. Kubernetes ServiceAccounts and Node Identities

Depending on cloud/cluster, identity federation lets Pods call KMS per namespace/service account or node identity. Verify who actually receives rights:

- Nodes/CSI drivers need KMS rights to attach/provision encrypted disks, yet application Pods may need **zero** KMS decrypt permissions if the backend decrypts before mounting.
- Only apps performing field-level encryption need direct KMS cryptographic operations.
- Never give all Pods on a node a broad node KMS role just for convenience.
- Restrict `automountServiceAccountToken` if the Pod does not use the Kubernetes API.
- Admission/RBAC must stop rogue Pods from borrowing a service account holding decrypt rights.

### 13.4. Secret Managers for Credentials, KMS for Cryptographic Keys

A system may require:

- A secret manager storing database passwords, API tokens, and short-lived credentials.
- KMS/HSM managing KEKs and wrapping/unwrapping or encrypt/decrypt APIs.
- Storage backends encrypting PVCs with service-specific data keys.
- Apps using SDKs for DEKs and record-level encryption on special data.

Never stash raw KMS master keys in a Kubernetes Secret for "easy mounting" across workloads. When apps must read secrets, restrict scope, rotate, and audit; Kubernetes encryption at rest does not replace workload RBAC.

### 13.5. Never Send Plaintext Data Keys Over Uncontrolled Networks

KMS APIs must be called over TLS against verified endpoints/service identities, typically via provider-maintained SDKs. Never invoke custom HTTP scripts returning raw keys via logs or environments. If an app receives a plaintext DEK from KMS `GenerateDataKey`, handle it in memory, avoid serializing into logs/caches, and minimize lifetime.

### 13.6. Tokens, Keys, and Certificates Are Three Different Things

- Tokens are API access credentials; rotate/revoke per issuer/access policy.
- Symmetric data keys protect ciphertext; losing keys loses data, leaking keys leaks copies.
- TLS private keys/certificates protect transport identity; rotate per PKI/TLS policy.

A single "rotation job" should not wipe all three with one flow. Each has distinct semantics, backups, and recovery paths.

### 13.7. Key Usage Requires Auditing Without Logging Keys

Log:

- Principal/workload identity.
- Key ID/version, operation, timestamp, region.
- Encryption context classified as non-sensitive.
- Source service/cluster/namespace/CI run where applicable.
- Allow/deny, latency/error rates, and correlation IDs.

Never log raw key bytes, plaintext DEKs, decrypted data, secret values, or full request bodies containing PII. Some KMS audit logs may omit certain cryptographic events depending on provider/config; check coverage and retention.

## 14. Verifying Encryption: Claims Must Rest on Evidence

### 14.1. Three Assurance Levels to Distinguish

| Level | What Is Verified | What Can Be Concluded? |
|---|---|---|
| **Declared** | YAML/StorageClass/Compose/config specifies `encryption` or key reference | Configuration intent/template exists; **does not prove** backend is encrypted |
| **Provisioned/attested** | Backend API confirms actual volume/object/snapshot is encrypted + key ID, exact resource | Storage-layer encryption state is evidenced |
| **Operationally verified** | IAM/KMS policies, consumer access, restores, key rotation, and failure-mode tests in lab | System meets a tested set of security/operational requirements |

No level proves encryption blocks an in-app RCE once the filesystem is mounted. Always bind claims to **scope, keys, adversaries, and timestamp**.

### 14.2. Minimal Evidence for Encrypted Docker Volumes

- Docker project, service, volume name/driver, and host mount path.
- `docker volume inspect` (selected fields only, no configs/auth) in authorized labs.
- Host filesystem/block mapping or encrypted backend attestation from the platform owner.
- Key identifier/owner (never raw keys), unlock method, and header/recovery backup status.
- Filesystem permissions, read-only/RW mounts, and process UID.
- Whether node disks/swap/log storage paths are covered.
- Snapshot/backup encryption and restore tests.
- Preflight fail-closed behavior when the encrypted mount is unready.

### 14.3. Minimal Evidence for Encrypted Kubernetes PVCs

- Cluster/namespace, PVC, PV, StorageClass, CSI driver, and version.
- Actual backend volume ID and encrypted state from audited provider APIs/consoles.
- KMS key reference/region/grants and CSI controller/node identities.
- Volume mount identity/permissions and Pod security context.
- Snapshot/clone/replica encryption states and DR key mappings.
- Backup/restore evidence, RPO/RTO, and alerts.
- Control-plane/etcd Secrets encryption assessed **separately**.

### 14.4. Key Lifecycle Evidence

```text
DATASET_ID: <non-sensitive identifier>
STORAGE_RESOURCE: <volume/PVC/bucket identifier>
CLASSIFICATION: <internal/confidential/restricted>
ENCRYPTION_LAYER: <block/filesystem/DB/app/object>
ALGORITHM/MODE: <from provider documentation/attestation>
KEY_REFERENCE: <non-secret KMS key ID/version>
KEY_OWNER: <team>
AUTHORIZED_PRINCIPALS: <role identifiers>
ROTATION_STRATEGY: <key/DEK/rewrap/re-encrypt>
LAST_REVIEW: <timestamp>
BACKUP_ENCRYPTION: <verified/unknown/failed>
RESTORE_TEST: <date/result>
EXCEPTIONS: <ID/owner/expiry>
```

Never upload encryption provider configs holding plaintext keys, KMS tokens, or raw backup data as evidence. Store only metadata/redacted audit links under internal access controls.

### 14.5. Fail-Closed Conditions

When a workload stores restricted data and policy requires encryption:

- Unknown whether StorageClass/backend encrypts → `ENCRYPTION_UNVERIFIED`; never infer PASS.
- Wrong KMS key reference or disabled key → block creation/attach/writes per reviewed failure mode.
- Snapshot unexpectedly created in plaintext → block export/replication, investigate, and handle copies.
- Encrypted host mount unready → block Docker from writing to underlying plaintext path.
- Backup encrypted yet un-restorable due to key policy → `DR_FAILED`; never mark compliance PASS.
- API server Secret encryption unverified → `CONTROL_PLANE_ENCRYPTION_UNKNOWN`.

### 14.6. Distinguish Access Checks from Encryption Checks

A Pod failing to read a file with `Permission denied` could stem from Unix permissions, SELinux, or RBAC—it **does not prove ciphertext**. An encrypted volume where the app UID reads files normally after mounting is expected behavior. Both **backend encryption evidence** and **runtime access checks** are needed.

## 15. CI/CD, Policy-as-Code, and Continuous Compliance

### 15.1. Inspecting at the Right Layer

```mermaid
flowchart TD
  SRC["Source/IaC + data classification"]
  POL["Static policy checks"]
  BUILD["Build image + SBOM + scan"]
  PROV["Provision encrypted storage + backend evidence"]
  KEY["KMS key-use policy + identity"]
  RUN["Staging mount/app/restore tests"]
  GATE{"Security and DR gates pass?"}
  PROD["Approved deployment"]
  MON["Audit, anomaly detection and drift"]
  SRC --> POL --> BUILD --> PROV --> KEY --> RUN --> GATE
  GATE -->|"Yes"| PROD --> MON
  GATE -->|"No"| SRC
```

Static policies can verify a PVC uses an allowlisted `storageClassName` or Compose uses an approved path, yet cannot independently verify backend encryption. Therefore add **post-provisioning reconciliation with provider attestations**.

### 15.2. Policy Checks by Data Category

| Policy ID | Target | Check | Fails When |
|---|---|---|---|
| STORAGE-001 | Docker persistent path | Path sits on attested encrypted backend | Plaintext directory only or missing evidence |
| STORAGE-002 | K8s PVC | Approved StorageClass + actual PV/backend encrypted | Name-only StorageClass, no backend status |
| STORAGE-003 | K8s Secrets | API server/etcd encryption + RBAC/access | Base64 only, encryption off/unknown |
| STORAGE-004 | KMS keys | Owner, least privilege, key state, audit | Unreviewed combined key+data admin, broad decrypt |
| STORAGE-005 | Backup/snapshot | Encrypted copies + independent restore test | Plaintext/unknown backup or failed restore |
| STORAGE-006 | App runtime | No hardcoded keys, non-root, scoped mounts | Keys in Dockerfile/env/logs, unneeded privileged |
| STORAGE-007 | DR | Key access and restore meet RPO/RTO | Key stuck in lost region, cannot decrypt |
| STORAGE-008 | Rotation | Plan and key-version metadata exist | Old key deleted before rewrap/retention finishes |
| STORAGE-009 | Ephemeral | Temp/logs/cache/swap inventoried | Sensitive data lands in uncontrolled plaintext |
| STORAGE-010 | Audit | Key-use anomalies, unauthorized access alerts | Decrypt/provision/delete untraceable |

Rule IDs are internal examples, not built-in Docker/Kubernetes controls. Organizations must translate them into tested OPA/Conftest, admission policies, cloud config rules, or platform-specific checks.

### 15.3. Separating Approvers

- Developer/app owner: defines data fields, access paths, latency, and retention.
- Storage/platform owner: implements encrypted backends, CSI/host, snapshots, and recovery.
- KMS/security owner: governs key policies, lifecycles, audits, and separation of duties.
- Compliance/data owner: sets classification, residency, retention/deletion.
- Release reviewer: inspects evidence and exceptions prior to promotion.

A PR declaring `encrypted: true` cannot self-approve backend evidence if the PR author also administers the controls without independent review.

### 15.4. Changes Requiring Re-Evaluation

- PVCs cloned, rescheduled, or migrated to new StorageClasses/zones/regions.
- Docker volumes moved off encrypted host mounts.
- Object storage bucket policies/replication/retention changed.
- KMS key alias targets, policies, principals, or service grants changed.
- DB migrations creating new dump files or analytics exports.
- CSI driver/cluster version upgrades.
- Backup schedule, snapshot class, or DR region changes.
- Apps enabling core dumps, debug logs, or local caches.

Continuous compliance must compare **actual provider state** against approved baselines, not just Git/IaC sources.

### 15.5. Alerts to Monitor

| Signal | Response Direction |
|---|---|
| KMS decrypt spike/anomaly | Verify actor, key/context, data access pattern; incident if needed |
| Key disabled/pending deletion outside change | Escalate to KMS owner; protect recovery and backups |
| New unencrypted PVC | Block promotion; investigate StorageClass/backend mapping |
| Backup/restore failure | DR alert; fix key grants/copy policies and re-test |
| New plaintext export | Identify creator/path/retention; encrypt/handle copy |
| Disk/tmpfs/swap growth | Capacity/inode/memory pressure; prevent data leaks |
| Service loses KMS access after rotation | Check identities/grants; controlled rollback |
| Snapshot copied cross-account | Audit who/why, key and access policies |
| Secret printed to logs/CI | Revoke/rotate and run incident investigation |
| Unknown encryption state | Mark `NEEDS_REVIEW`; never report 100% compliance |

### 15.6. Why Not Use a Single Compliance Percentage?

A dashboard boasting "100% encrypted PVCs" can hide unencrypted log storage, DB exports, and K8s Secrets. Separate:

- Persistent PVC/volume encryption coverage.
- Host ephemeral/log/swap encryption coverage.
- Backup/snapshot/replica encryption coverage.
- Application/TDE field encryption coverage (if required).
- Restore-test/DR readiness.
- Unknown/unverified encryption inventory.

**Never count unknown as encrypted.** Define clear denominators: by volume, dataset, byte, workload, or copy.

## 16. Layer-by-Layer Review Runbook

### 16.1. Step 0 — Classify Data

Before opening a storage ticket:

1. Identify data owner and classification.
2. Draw data flows showing where plaintext appears and all copies.
3. Specify data across databases, logs, caches, exports, backups, registries, and object stores.
4. Define retention, deletion/legal holds, and residency.
5. Identify who may read plaintext and who must see only ciphertext.

### 16.2. Step 1 — Select Encryption Layers

| Objective | Priority Layers to Consider |
|---|---|
| Media loss or raw snapshots | Encrypted block volumes/LUKS/backend SSE |
| Prevent DB operators from reading PII fields | Application/field encryption with keys isolated from DB |
| Prevent reading downloaded backup files | Backup/object encryption and key separation |
| Protect Secret bytes in etcd | API server Encryption at Rest + KMS, RBAC |
| Prevent network eavesdropping | TLS/mTLS and endpoint identity |
| Resist ransomware or data deletion | Immutable/versioned backups, ACLs, DR; **never encryption alone** |

### 16.3. Step 2 — Design Key Trust

- Do keys reside in KMS/HSM/TPM or host-managed storage?
- Which workloads need direct decrypt/unwrap?
- Can backend-managed data keys keep disk keys away from apps?
- Is key usage bound by dataset/tenant/environment context?
- Who can change policies/disable/delete, and who monitors?
- Do key versions/rotation and backup retention align?

### 16.4. Step 3 — Provision and Verify

- IaC/StorageClass/Compose defines intent.
- Backend API/storage owner provides actual encrypted state.
- Host/Pod mounts verify the exact volume/device.
- Key grants tested by authorized workloads in a sandbox.
- Negative test: unauthorized identity cannot use the KMS key.
- Snapshot/backup encryption and restore identity tested.
- Logs/audits contain no keys/plaintext.

Negative tests **never require destroying production data**, deleting KMS keys, blocking real KMS APIs, or attempting unauthorized secret reads. Only simulate or test in approved sandboxes.

### 16.5. Step 4 — Approve and Deploy

```text
APPROVED only if:
  data scope and replicas inventoried
  encryption at rest attested for each required storage path
  key owner and authorized principals reviewed
  no plaintext DEK/KEK embedded in app/image/log
  recovery key/version retention documented
  backups encrypted and restore tested as required
  exception owner/expiry explicit if something remains unknown
```

### 16.6. Step 5 — Monitor and Re-Review

Monitor inventory drift, KMS audits, key expirations/disabling, new snapshots, backend migrations, data exports, and restore tests. Re-evaluate after major changes to images, cluster/CSI, host kernels, storage providers, KMS policies, or data classification.

## 17. Lab A — **Non-Destructive** Docker Storage Inspection

### 17.1. Prerequisites

This lab targets an **authorized Linux/Docker sandbox VM** prepared beforehand by the platform owner:

- An encrypted mount path, e.g. `/srv/secure/app-data`.
- A demo Docker container/volume if available; optional.
- An account with read-only observation permissions.
- Dummy test data containing no real secrets/PII.

**Never required** to create partitions, mount devices, format LUKS, run privileged containers, edit KMS, or delete volumes. If no sandbox is available, complete the analysis table using synthetic metadata.

### 17.2. Step A1 — Identify Storage Topology

Inside the lab VM, inspect metadata:

```bash
# Read-only filesystem mapping.
findmnt -T /srv/secure/app-data -o TARGET,SOURCE,FSTYPE,OPTIONS
lsblk -o NAME,TYPE,FSTYPE,MOUNTPOINTS
```

Record:

| Field | Example Data to Record |
|---|---|
| Host path | `/srv/secure/app-data` |
| Mounted filesystem source | Mapper/device name from lab output |
| Filesystem type | ext4/xfs/... |
| Volume driver | Docker local/plugin/backend |
| Encryption evidence | Platform owner attestation or verified mapping |
| Key management owner | Platform/KMS owner; never record passphrases |
| Unlock failure behavior | Does service fail closed or write to plaintext fallback? |

**Assessment:** `FSTYPE=ext4` does not mean "unencrypted"; ext4 can sit on top of dm-crypt. Conversely, seeing a directory named `secure` proves nothing. Combine exact mappings with governance evidence.

### 17.3. Step A2 — View Docker Volume Metadata (If Already Created)

```bash
# Only if the lab already has an exact volume name provided by the platform owner.
docker volume inspect LAB_VOLUME_NAME
```

This command only reads metadata for an existing volume. It returns driver name, mountpoint, and labels/options. **Do not infer** a volume is encrypted from its name or labels. Cross-check mountpoint/backend encryption state. Do not run `docker volume create` if no lab volume exists; never run `docker volume rm` or `docker compose down -v`.

### 17.4. Step A3 — Review Compose Before Deployment

Learners copy the manifest from Section 7.3 into a dedicated lab directory after replacing the placeholder digest with a **dummy digest suitable for validation**, or inspect by eye. Run the following only on a credential-free, syntactically valid file:

```bash
docker compose -f compose.storage.lab.yaml config --quiet
```

This validates syntax without creating containers. If it fails due to an unreplaced image reference or Compose version difference, document the exact reason; never "fix" it by pulling untrusted images or elevating host privileges.

### 17.5. Step A4 — Data Escape Path Checklist

For apps using an encrypted bind mount:

- [ ] Does the container writable layer also sit on an encrypted host disk or store no sensitive data?
- [ ] Do app logs/crash dumps avoid plaintext PII/tokens?
- [ ] Does `/tmp` have tmpfs, size/memory policies, and swap/core dump controls?
- [ ] Are other named volumes inventoried?
- [ ] Are backups/exports in encrypted destinations with restore tests?
- [ ] Does the host bind source fail closed if the encrypted mount is unready?
- [ ] Is the Docker socket kept unmounted from the app?
- [ ] Are process UID/GID and directory permissions aligned?

### 17.6. Analytical Negative Test Without Breaking Devices

**Scenario:** The encrypted mount is unready after a reboot; `/srv/secure/app-data` still exists as a directory on the host root filesystem.

Have learners write a preflight rule:

```text
IF expected host storage mapping cannot be verified:
    BLOCK container start
    alert platform owner
    DO NOT create/write application data to fallback path
ELSE:
    allow staging smoke test
```

Never intentionally unmount an encrypted filesystem on production to test. Simulate with two hypothetical `findmnt` outputs instead.

### 17.7. Evidence to Submit

1. Redacted data flow and host mount topology.
2. Coverage table for container layers, logs, tmpfs, volumes, and backups.
3. Warnings covering key access/host root/`docker.sock`.
4. A justified `PASS`/`NEEDS_REVIEW`/`BLOCK` decision.
5. Description of checks runnable on staging if authorized.

## 18. Lab B — Reviewing Kubernetes PVC/CSI and Encryption at Rest

### 18.1. Prerequisites

Use only the lab namespace and granted **read-only** permissions. Never create/modify PVs/PVCs, delete StorageClasses, access etcd directly, read Secret values, or disable KMS keys.

Assume the platform provides:

```text
Cluster: training-cluster
Namespace: storage-lab
PVC: app-data
StorageClass: encrypted-gold
CSI driver: confirmed by platform owner
Backend encrypted volume: requires verification via attestation
```

Names are illustrative. Without a lab cluster, use Section 8's sample manifests and synthetic data tables.

### 18.2. Step B1 — Observe Resource Metadata

Under a lab-scoped kubeconfig:

```bash
kubectl get pvc app-data -n storage-lab -o wide
kubectl get storageclass encrypted-gold -o yaml
kubectl get pods -n storage-lab -o wide
```

StorageClass output can reveal internal names/URLs/secret references (usually non-secret values), so treat it as infrastructure metadata and do not publish publicly.

If lacking permission to read StorageClasses, request sanitized output from the platform owner; never escalate RBAC. A `Bound` PVC or a StorageClass named `encrypted` does not verify encryption.

### 18.3. Step B2 — Trace PVC to PV and Backend

In a review table:

| Component | Values to Verify | Evidence Source |
|---|---|---|
| PVC | Namespace/name, StorageClass, requested size, phase | Kubernetes API |
| PV | PV name, volume handle, CSI driver, reclaim policy | Kubernetes API/granted metadata |
| Backend | Actual volume ID, encryption state | Cloud/storage API or platform attestation |
| KMS | Key ID, region, state, service identity/grants | KMS owner/policy evidence |
| Snapshot | Snapshot class, copies, encryption/key | CSI/backend docs + attestation |
| Runtime | Pod service account, volumeMount, UID/GID | Pod spec/approved audit |
| Backup/DR | Encryption, restore tests, retention | Backup operator evidence |

Do not run `kubectl get pv -o yaml` to dump all cluster resources unnecessarily; request specific metadata within lab scope. Some PVs hold CSI secret references without raw secret values; still restrict sharing.

### 18.4. Step B3 — Separate Secret Encryption

Request the platform owner to supply status:

```text
Kubernetes Secrets at-rest:
  API server encryption enabled: YES / NO / UNKNOWN
  Provider type: <sanitized>
  Existing objects migrated: YES / NO / UNKNOWN
  etcd backups encrypted: YES / NO / UNKNOWN
  KMS recovery/restore tested: YES / NO / UNKNOWN
```

`YES` for `Encrypted PVC` **does not imply** `Secrets at-rest YES`. If the platform owner cannot supply evidence, mark `UNKNOWN`; never try checking by exporting all Secrets.

### 18.5. Step B4 — Per-Data-Path Coverage

Given a hypothetical service with:

- Database files on a PVC.
- Cache on disk-backed `emptyDir`.
- Temp secrets on `emptyDir.medium: Memory`.
- Container logs on node disk and remote log collector.
- Backups on an object store in a second region.

Build a table:

| Data Path | Encryption Layer | Key Owner | Copy/Backup | Status |
|---|---|---|---|---|
| PVC DB | Backend/CSI | ... | Snapshot | Verified / Unknown |
| emptyDir disk | Node disk | ... | None | Verified / Unknown |
| tmpfs | RAM; check swap/dumps | ... | None | Needs review |
| Node logs | Host/storage/log driver | ... | Remote logs | Verified / Unknown |
| Object backup | SSE/CMEK/client-side | ... | Replica | Verified / Unknown |

### 18.6. Step B5 — Failure-Mode Tabletop

Using **synthetic** scenarios, describe:

1. CSI controller lacks permission to use the key → PVC provision/attach can fail per backend behavior.
2. KMS regional outage → volume attach/recovery can be impacted.
3. Backups sit in region B while the key exists only in region A → DR can fail.
4. Pod runs non-root `runAsUser` yet PVC owner disallows writes → permission denied, not an encryption failure.
5. Snapshot cloned to another cluster lacking key grants → restore error may be **correct access policy enforcement**.

Never induce these failures in production; use expected outcomes from provider docs, isolated lab tests, or tabletops.

### 18.7. PASS Conditions

PASS only when:

- PVC → PV → backend volume mapping is reconciled.
- Backend encrypted state has independent evidence.
- KMS key ID/authorization is properly scoped and audited.
- Data copies/logs/backups are covered or have approved exceptions.
- Restore tests/DR requirements pass.
- Runtime Pod mount/access controls are reviewed.
- Kubernetes Secrets/etcd encryption is assessed separately.

## 19. Lab C — Checking Coverage with Synthetic Data and Python

### 19.1. Objective

This lab tests **metadata review**, performing no actual encryption or cloud API calls. It prevents learners from confusing:

- `encryption: verified` is a **declared fixture state** requiring real backend evidence in production.
- `unknown` is not true/yes.
- Encrypted backups without restore tests still fail readiness.
- Key references and owners must not be blank.

Learners can run Python 3 standard library on a personal lab machine or evaluate manually. **Never use real secrets**, and make no connections to registries, KMS, Docker, Kubernetes, or networks.

### 19.2. Fixture

| Asset | Classification | Encryption | Key Ref | Backup | Restore |
|---|---|---|---|---|---|
| db-pvc | Sensitive | Verified (assumed) | Yes | Encrypted | Tested |
| db-export | Sensitive | None | No | Not required | Not required |
| node-logs | Sensitive | Unknown | No | Not required | Not required |
| db-snapshot | Sensitive | Verified (assumed) | Yes | Encrypted | **Untested** |
| old-archive | Restricted | Verified (assumed) | **Missing** | **Unverified** | **Untested** |

### 19.3. Metadata Check Script (Standard Library Only)

Save below as `storage_review_lab.py` in a dedicated lab directory, not inside the lesson folder:

```python
#!/usr/bin/env python3
"""Synthetic fixture: performs NO encryption, NO KMS calls, NO disk reads."""

ASSETS = [
    dict(id="db-pvc", classification="sensitive",
         encryption="verified", key_ref="kms://lab/db-key",
         owner="platform", backup_required=True,
         backup_encrypted=True, restore_tested=True),
    dict(id="db-export", classification="sensitive",
         encryption="none", key_ref="", owner="app",
         backup_required=False,
         backup_encrypted=False, restore_tested=False),
    dict(id="node-logs", classification="sensitive",
         encryption="unknown", key_ref="", owner="platform",
         backup_required=False,
         backup_encrypted=False, restore_tested=False),
    dict(id="db-snapshot", classification="sensitive",
         encryption="verified", key_ref="kms://lab/db-key",
         owner="backup", backup_required=True,
         backup_encrypted=True, restore_tested=False),
    dict(id="old-archive", classification="restricted",
         encryption="verified", key_ref="", owner="",
         backup_required=True,
         backup_encrypted=False, restore_tested=False),
]

def assess(asset):
    problems = []
    if not asset["owner"]:
        problems.append("OWNER_MISSING")
    if asset["encryption"] == "none":
        problems.append("ENCRYPTION_DISABLED")
    elif asset["encryption"] != "verified":
        problems.append("ENCRYPTION_UNVERIFIED")
    elif not asset["key_ref"]:
        problems.append("KEY_REFERENCE_MISSING")
    if asset["backup_required"]:
        if not asset["backup_encrypted"]:
            problems.append("BACKUP_NOT_ENCRYPTED")
        if not asset["restore_tested"]:
            problems.append("RESTORE_NOT_TESTED")
    return problems

findings = {asset["id"]: assess(asset) for asset in ASSETS}
for asset_id, rules in findings.items():
    print(asset_id, "=>", ",".join(rules) or "METADATA_PASS")

assert findings["db-pvc"] == []
assert findings["db-export"] == ["ENCRYPTION_DISABLED"]
assert findings["node-logs"] == ["ENCRYPTION_UNVERIFIED"]
assert findings["db-snapshot"] == ["RESTORE_NOT_TESTED"]
assert findings["old-archive"] == [
    "OWNER_MISSING", "KEY_REFERENCE_MISSING",
    "BACKUP_NOT_ENCRYPTED", "RESTORE_NOT_TESTED",
]
assert sum(map(len, findings.values())) == 7
print("LAB PASS")
```

### 19.4. Expected Output

| Asset | Result |
|---|---|
| db-pvc | METADATA_PASS |
| db-export | ENCRYPTION_DISABLED |
| node-logs | ENCRYPTION_UNVERIFIED |
| db-snapshot | RESTORE_NOT_TESTED |
| old-archive | OWNER_MISSING, KEY_REFERENCE_MISSING, BACKUP_NOT_ENCRYPTED, RESTORE_NOT_TESTED |

Total **7 flags** and line `LAB PASS`. This result verifies only the rules on the fixture; the script **cannot verify actual encrypted volumes**, has no KMS capabilities, and does not replace storage-owner evidence.

### 19.5. Negative Tests

Learners can modify a **copy** of the lab script and update the expected assertions:

1. Change `db-pvc.encryption` to `unknown` → must catch `ENCRYPTION_UNVERIFIED`.
2. Add a successful backup/restore test for `db-snapshot` → drops `RESTORE_NOT_TESTED`.
3. Fill in `owner` for `old-archive` → drops `OWNER_MISSING`, yet still lacks key/backup/recovery.
4. Change `old-archive.encryption` to `none` → replaces key-ref check with `ENCRYPTION_DISABLED`, must not report `METADATA_PASS`.
5. Add a PII data export lacking an encrypted destination → must identify scope and block before upload.

### 19.6. Interpretation Questions

- Why does asset `db-pvc` with `METADATA_PASS` still require actual backend attestation?
- Why does encryption not automatically prove backup recoverability?
- If the key for `old-archive` was destroyed, which retention/legal holds and copies might still exist?
- Why can DB users query plaintext even though the DB volume is encrypted?
- Who approves transitioning `ENCRYPTION_UNVERIFIED` to `verified`, and on what types of evidence?

## 20. Lab D — Tabletop Key Rotation and Incident Without Touching Real Data

### 20.1. Context

A service has three data categories:

```text
Dataset A: encrypted PVC / key reference K-A / production
Dataset B: object backups / key reference K-B / DR region
Dataset C: field-level encrypted PII / KEK K-C / DEKs per tenant
```

The team wants to replace K-C out of concern that a principal held overly broad decrypt rights, though no leaked key bytes were found. Meanwhile, backup B has not undergone a recent restore test.

### 20.2. Table Learners Must Complete

| Question | Required Answer |
|---|---|
| Incident severity | Misconfiguration/policy concern or confirmed compromise? |
| Who must coordinate? | KMS/security owner, app owner, storage/DR owner |
| Primary risks | Unauthorized decrypt, data exposure, DR failure |
| Immediate actions | Narrow principal grants, audit historical key usage |
| Rotation strategy | KEK rewrap, new writes, or full re-encryption per compromise scope |
| Backup dependency | Are K-B and old K-C required for recovery? |
| Canaries | Encrypt/decrypt tests on dummy data, isolated restore |
| Cutover | Dual-read/new-write or approved maintenance path |
| Audit evidence | Policy diffs, grants, KMS operations, success/failures |
| Exit criteria | No remaining unauthorized key use; data accessible/recoverable |

### 20.3. Never Use Key Disable/Delete as a Test

To simulate a KMS outage, use a tabletop or an **isolated lab key** with dummy data provisioned by the platform owner. Never disable production KMS keys, lock shared IAM principals, or revoke node grants serving live workloads.

### 20.4. Adverse Scenario Exercises

1. New KEK is active yet old backups still reference the old key version.
2. Rewrap completed yet an old plaintext DEK was already leaked.
3. Object-store backup is encrypted yet the DR service lacks KMS permissions.
4. A record encryption migration fails mid-way; app must dual-read.
5. KMS audit logs are missing some operations; assess confidence and never claim "nobody decrypted".
6. Key policy was fixed yet a principal still holds cached credentials/sessions.

For each scenario, state **evidence, owner, mitigation, recovery, and conditions forbidding key retirement**.

## 21. Incident Response: Lost Keys, Leaked Keys, and Data Integrity Loss

### 21.1. Distinguish Four Incident Types

| Type | Examples | Primary Impact |
|---|---|---|
| **Key compromise** | KMS decrypt identity abused, plaintext DEK leaked in logs | Confidentiality threatened; may require re-encryption and data access investigation |
| **Key unavailability/loss** | KMS regional outage, key deleted/disabled, recovery keyslot lost | Availability/recovery threatened; potential permanent data loss |
| **Plaintext data exposure** | Unencrypted DB export/backup/log downloaded | Data exposed even if encryption keys remain intact |
| **Storage integrity/destruction** | Attacker deletes volumes/snapshots, ransomware inside mounted FS | Data tampering/availability; requires immutable backups and restores |

A single incident can span multiple categories—e.g., an attacker with key-use rights reads data and then deletes the KMS key: impacting both confidentiality and availability. Never apply a one-size-fits-all "rotate key" playbook to everything.

### 21.2. 10-Step General Workflow

1. **Detect and confirm:** From audits, alerts, error rates, backup failures, data leak reports, or key policy changes.
2. **Assess scope:** Datasets, tenants, volume/PVC IDs, backups/snapshots, KMS key versions, affected workloads.
3. **Classify:** Plaintext leak, DEK/KEK exposure, unauthorized decrypt API use, KMS outage, or corruption.
4. **Contain:** Restrict principal grants, pause unsafe exports/replication, isolate compromised jobs/identities per incident plan.
5. **Preserve evidence:** Logs of key operations, storage accesses, IAM changes, image/Pod IDs, timestamps, and file/hash metadata; never log raw keys.
6. **Assess recoverability:** Can keys still decrypt backups; are RPO/RTO achievable?
7. **Fix root cause:** Least-privilege IAM, key policies, secret rotation, patch apps/hosts/CSI, encryption coverage.
8. **Key/data migration if needed:** Rewrap, rotate DEKs, re-encrypt affected datasets, handle plaintext copies per policy.
9. **Verify:** New key operations scoped properly, compromised access denied, re-encrypted data/restore tests pass within scope.
10. **Postmortem:** Update incident report, compliance inventory, tests, alerts, and retention/notification obligations.

### 21.3. When `kms:Decrypt` Principal Abuse Is Suspected

Do not jump to concluding KEK material was stolen. The attacker may simply hold **permission to call Decrypt**:

- Collect audit identity/key/context and request patterns.
- Identify which app/service used that credential.
- Check ciphertext storage read permissions; did the attacker hold both rights?
- Revoke/restrict principals, sessions, and federation trusts per policy.
- Inspect key-use events for unauthorized reads; missing logs do not prove absence of access.
- Decide whether to rotate/re-encrypt keys/data or only revoke permissions, based on evidence and threat model.

If the attacker already obtained plaintext copies, key rotation **does not erase leaked copies**.

### 21.4. When a Plaintext DEK Is Exposed

An exposed DEK can decrypt ciphertext encrypted under it, even if the wrapped DEK was subsequently rewrapped under a new KEK. Therefore:

1. Identify datasets/records/objects by key ID/version.
2. Restrict ciphertext read access and close the leak path.
3. Generate a new DEK and re-encrypt affected data with fresh nonces/AAD using a reviewed library.
4. Inspect old ciphertext copies/snapshots/backups; if retained, an attacker holding the DEK can still read copies already taken.
5. Evaluate data breach assessment and notifications per policy.
6. Retire the old DEK only after checking recovery/retention/legal holds; never cause data loss by hasty deletion.

### 21.5. When Keys Are Lost or Disabled

- Check key state, deletion schedule, key replicas/grants, and provider recovery windows.
- Never create a new key with the same alias expecting it to decrypt old data; distinct key material cannot replace an old key.
- Trigger DR per process; key escrow/recovery requires authorization/audits.
- Assess whether volumes are still mounted or apps cached plaintext DEKs; never assume data remains accessible.
- Protect existing snapshots/backups from deletion during handling.
- Modify key state/policies only with owners/approvers, avoiding destruction of audit/forensic evidence.

### 21.6. When Plaintext Snapshots/Backups Are Found

Investigate:

1. Which snapshots/backups, storage locations, versions/replicas, and creation times.
2. Whether unauthorized reads/downloads/shares occurred; what is the audit coverage?
3. Whether other local/temp/export plaintext copies exist.
4. Who had access to that bucket/volume and which credentials were used?
5. Can encrypted replacements be created and old copies handled per retention/legal holds?
6. Do pipelines need updates to encryption settings/defaults, admission, or policy checks?

If data was already stolen, encrypting a new copy does not fix the confidentiality breach of the old copy.

### 21.7. When Ransomware Re-Encrypts Data on an Encrypted Volume

Disk encryption at rest does not stop malware/processes with filesystem permissions from **writing malicious ciphertext onto an unlocked volume**. Prioritize containment, revoking write access, protecting immutable backups, verifying integrity, and restoring in an isolated environment. Never delete volumes/snapshots impulsively; involve the incident commander and forensic retention.

### 21.8. When a KMS Outage Causes a Production Incident

- Identify failure mode: which services cannot attach/mount/read/write/restore.
- Check KMS regional availability, plugin/controller health, IAM token expiry, DNS/TLS.
- Prefer fail-safe behavior that never writes plaintext onto an unapproved fallback storage path.
- Never "fix" by hardcoding keys in Dockerfiles/Secret YAMLs or disabling encryption.
- If the provider supports cross-region recovery, activate per tested DR plan with verified key grants.
- Preserve audit timelines, monitor recovery, and verify post-recovery data consistency.

### 21.9. Sample Post-Incident Evidence Record

```yaml
# KEY-FREE REPORT TEMPLATE; NOT A STANDARD INCIDENT SCHEMA.
incident_id: STORAGE-LAB-IR-001
classification: "suspected-key-use-abuse"
affected_assets:
  - "dataset-a"
key_references:
  - "kms://lab/app-data-key"
scope_status: "under-investigation"
containment:
  - "restricted-suspect-principal"
  - "paused-unauthorized-data-export"
forensics:
  - "kms-audit-reference"
  - "storage-read-audit-reference"
remediation:
  - "review-key-policy"
  - "evaluate-dek-rotation"
recovery:
  restore_test: "pending"
owner: "security-incident-lead"
review_trigger: "new-evidence-or-key-policy-change"
```

Never place raw tokens/private keys/DEKs/plaintext backups in incident records. An `under-investigation` case needs an owner, deadline, and open questions; never mark `fixed` solely because one credential was disabled.

## 22. Fourteen Real-World Scenarios for Analysis

### Scenario A — Docker Named Volume Called "Encrypted"

Compose declares `volumes: db-data:`. The team concludes it is encrypted because the directory name contains `secure`.

**Analysis:** Volume names and the Docker `local` driver do not automatically provide encryption. Actual Docker data-root/backend and key policies must be determined.

**Handling:** Collect volume metadata, host filesystem mapping, and backend attestation. Until verified, mark `ENCRYPTION_UNVERIFIED`, not PASS.

### Scenario B — LUKS Mount Unopened After Reboot

Host filesystem `/srv/secure/app-data` failed to mount; Docker starts the service and writes into an empty directory on the host root partition.

**Analysis:** Directory existence does not guarantee an encrypted mount. New files land on plaintext disk, causing exposure.

**Handling:** Halt writes under change control, protect newly written data, verify mappings, add fail-closed preflight/systemd dependencies. Never format/unmount disks on production ad hoc.

### Scenario C — PVC Named `encrypted-gold` Yet Plaintext Backend

Kubernetes Pod/PVC are Running/Bound; the actual cloud volume lacks encryption due to a wrong StorageClass parameter.

**Analysis:** Kubernetes resources declare intent, not proof of backend implementation.

**Handling:** Inspect CSI driver/version, StorageClass parameters, and actual encrypted volume state; migrate to an encrypted backend with backup/restore and rollout plans. Never fix in production by deleting the PVC.

### Scenario D — Base64 K8s Secret Treated as "Encrypted"

The team stores credentials in Base64 Secret objects without enabling API server Encryption at Rest.

**Analysis:** Base64 is not security; etcd may store unencrypted bytes depending on provider config. Principals with RBAC can still read Secrets via the API even with encryption enabled.

**Handling:** Lock down RBAC, enable/configure encryption via platform change, migrate existing data per docs, test etcd backup/restore, and rotate exposed secrets if needed.

### Scenario E — Keys and Encrypted Backups in the Same Bucket

Backups are client-side encrypted, yet raw DEKs sit in the same object prefix as ciphertext with the same IAM principal reading both.

**Analysis:** Key separation failed; a storage leak hands over both key and ciphertext.

**Handling:** Use envelope encryption with wrapped DEKs and separate KEK/KMS policies; restrict raw key exports and migrate backups per plan.

### Scenario F — KEK Rotated Yet Old DEK Was Leaked

KMS rewrap succeeded and dashboards show rotation PASS. Forensics reveal a plaintext DEK once appeared in logs.

**Analysis:** Rewrapping does not alter ciphertext or the data key. An attacker holding the DEK can still decrypt associated ciphertexts.

**Handling:** Assess blast radius, rotate DEK + re-encrypt data, check snapshots/backups, and perform breach assessment.

### Scenario G — Encrypted PVC, Plaintext Database Export

Database files sit on an encrypted cloud PVC, yet nightly exports write `/tmp/customers.csv` to an unencrypted node ephemeral disk.

**Analysis:** Encryption covered only one copy; exports introduced a new weak point.

**Handling:** Move export pipelines to encrypted staging/temp, restrict permissions, enforce cleanup/retention, backup/object encryption, node disk policies, and audits.

### Scenario H — KMS Key Disabled Before Backups Expire

A team deletes/disables an old key version after a 90-day rotation, yet 1-year-old backups still require it.

**Analysis:** Key rotation cadence differs from historical data decryption needs. Restores will fail.

**Handling:** Extend decrypt-only retention or migrate/rewrap backups per provider mechanism; test restores before retiring keys.

### Scenario I — Cloud Snapshot Copied to Another Region

The primary volume is encrypted with a key in region A. Snapshots copy to region B, yet the DR account lacks matching keys/grants.

**Analysis:** An "encrypted" metadata field does not prove recoverability. Key/resource policies differ in the destination region.

**Handling:** Check encryption states/key mappings on snapshot copies and restore permissions; drill DR in an isolated account/region.

### Scenario J — Application Pod Can Decrypt All Tenants

A field-level encryption app uses a single service account permitted to KMS-decrypt KEKs across all tenants.

**Analysis:** An RCE in the container can decrypt multiple tenants; disk encryption cannot prevent authorized decryption.

**Handling:** Separate keys/contexts/tenant identities, scope decrypt grants and rates, audit, shorten plaintext lifetimes, and monitor anomalies.

### Scenario K — Encrypted Disks Yet Logs Contain Passwords

DB/PVC containers are encrypted, yet the application logger accidentally emits access tokens to stdout. A remote log collector lets many teams read logs.

**Analysis:** A new plaintext copy appeared outside the encrypted PVC; log encryption at rest does not stop authorized log readers from seeing tokens.

**Handling:** Redact secrets before logging, rotate leaked tokens, review log access/retention, and alert on sensitive values.

### Scenario L — `emptyDir.medium: Memory` Assumed Zero At-Rest Risk

A Pod writes temp PII to tmpfs on a node with unreviewed swap/hibernation/core dumps enabled.

**Analysis:** tmpfs reduces disk files yet cannot guarantee copies in memory/swap/dumps vanish or are encrypted.

**Handling:** Inspect kernel/kubelet/runtime/swap policies, bound tmpfs size, control core dumps and lifecycles, and keep sensitive payloads out of logs.

### Scenario M — Sudden Spike in Key-Use Audits

A service account calls KMS Decrypt thousands of times outside batch hours while the app appears normal.

**Analysis:** Could be a disabled cache, retry storm, or credential misuse. Cannot conclude an attacker from a single metric alone.

**Handling:** Check actor, key/context, source workload, storage reads, deployment changes, and incident indicators; narrow permissions if abuse is suspected.

### Scenario N — Ransomware on an Encrypted Filesystem

A container with RW access overwrites critical data even though the volume is properly encrypted and keys reside in KMS.

**Analysis:** Encryption at rest does not block authorized writes/tampering. Access controls, backup immutability, and detection are required.

**Handling:** Isolate workload, preserve snapshots/forensics, restore from immutable backups, and fix RW/least-privilege permissions rather than merely swapping encryption algorithms.

## 23. Self-Assessment and Applied Exercises

### Exercise 1 — Map Data Flow and Spot Plaintext Copies

An API receives customer images, saves temp files in `/tmp`, writes metadata to a Postgres PVC, caches thumbnails in Redis, and backs up to an object bucket.

Requirements:

1. Draw the data flow diagram.
2. Mark plaintext vs. ciphertext at each stage.
3. List all storage surfaces: tmp, logs, DB, cache, backups, snapshots.
4. Choose an encryption layer for each location and identify the key owner.
5. State which threat actors can still read data after mount/decryption.

**Hint:** Look beyond PVCs; export and log paths can create out-of-scope copies.

### Exercise 2 — Once LUKS Is Unlocked, Who Can Read?

A host mounts a dm-crypt/LUKS2 volume at `/srv/secure`. A compromised container reads files in the bind mount under its granted UID.

Analyze:

- Which attack types did disk encryption prevent?
- Why did it not block reads inside the container?
- How do Linux permissions/SELinux, read-only mounts, and app authorization help?
- Is app-level encryption needed to separate trust from DB/storage operators?

### Exercise 3 — Review Docker Compose Storage

```yaml
services:
  db:
    image: example.invalid/db:latest
    privileged: true
    volumes:
      - "/srv/secure/db:/var/lib/database"
      - "/var/run/docker.sock:/var/run/docker.sock"
    environment:
      MASTER_KEY: "EXAMPLE_NOT_A_REAL_KEY"
volumes: {}
```

List at least eight review questions. Separate image trust, privileged/socket, path encryption evidence, key exposure, rootfs/writable layer, and backup issues. Do not run this sample.

### Exercise 4 — Does PVC `Bound` Mean Encrypted?

A PVC named `db-encrypted` is `Bound` to a PV, yet lacks provider encryption evidence.

Build a verification checklist across PVC/PV/CSI driver/backend volume/KMS key/region/driver version. List possible conclusions and explain why it cannot yet PASS.

### Exercise 5 — Provider-Specific StorageClasses

An organization runs two CSI drivers: cloud block storage and on-prem distributed storage. Both use a StorageClass named "encrypted".

Explain why you cannot blindly copy the same `encrypted: true` parameter. Explain how to read driver docs, verify actual backend states, and design tests.

### Exercise 6 — K8s Secrets and etcd

A team claims Secrets are secure because they are Base64-encoded and PVCs are encrypted.

Requirements:

- Explain the difference between Base64 and encryption.
- Describe the API server `EncryptionConfiguration`/KMS concept.
- Explain why RBAC, Pod mounts, and secret managers remain necessary.
- When are legacy-data migration and restore tests required?
- Explain how to obtain sanitized evidence without dumping Secret values.

### Exercise 7 — DEK and KEK

Design envelope encryption for 1,000 objects across two tenants:

- Who generates the DEK? Where does the KEK reside?
- Where is the wrapped DEK stored; can it sit beside ciphertext?
- Which metadata is needed for key identifier/nonce/AAD?
- How do you prevent tenant A from decrypting tenant B's data?
- If the KEK rotates without changing the DEK, does ciphertext change?

### Exercise 8 — Rewrap vs. Re-Encrypt

A team discovers dataset A's plaintext DEK leaked, yet they rotated the KEK in KMS.

Determine:

1. Why risk persists.
2. Which datasets/snapshots/backups must be handled.
3. When re-encryption with fresh nonces/key versions is necessary.
4. The role of incident response and breach assessment.
5. Whether old keys can be destroyed immediately while backups remain in retention.

### Exercise 9 — KMS IAM and Data Access

A storage admin can read object ciphertext yet lacks KMS decrypt permissions. An app workload has both ciphertext read and decrypt permissions.

Describe risks for each actor, how encryption context/least privilege/audits/separation of duties work, and why "non-exportable keys" do not stop a principal with `Decrypt` access.

### Exercise 10 — Designing DR

DB backups are encrypted in region A; DR must restore in region B. Write a test plan verifying:

- Backup encryption/key state.
- Cross-region snapshot copy semantics.
- Key grants in region B.
- RPO/RTO including KMS availability.
- Post-restore integrity and app smoke tests.
- Preventing plaintext leaks in restore staging/logs.

### Exercise 11 — Crypto-Erasure

A team wants to erase customer data merely by deleting a KMS key alias.

Critique this: how key aliases differ from key material, remaining old versions/replicas/backups, potential DEK copies, who shares the KEK, and legal hold/retention impacts.

### Exercise 12 — Node Ephemeral Storage and tmpfs

A Kubernetes app writes temp PII to `emptyDir`, logs on the node, and uploads to a bucket.

Design a coverage matrix distinguishing disk-backed `emptyDir`, memory-backed `emptyDir`, swap, core dumps, log collectors, and backups. Never use "`emptyDir` auto-deletes after Pod" to dismiss copies written elsewhere.

### Exercise 13 — Python Lab

Using the fixture in Section 19:

1. Run the standard script or compute by hand to get 7 flags.
2. Change `db-pvc` to `unknown`; explain why it no longer PASSes.
3. Mark `db-snapshot` restore-tested; verify the flag count drops by one.
4. Add a new unencrypted object export.
5. Explain why the script does not replace real provider attestation.

### Exercise 14 — Key Compromise Tabletop

An audit alert shows abnormal KMS Decrypt spikes, with a Pod service account used by an unfamiliar workload. Draft an incident runbook covering containment, logs, access graph, key/data blast radius, revocation, re-encryption decisions, recovery, and postmortem.

### Exercise 15 — Pre-Deployment Approval

You are a security reviewer for a hybrid Compose + Kubernetes system. Write a report covering:

- Dataset classification/data flow.
- Docker encrypted mount mapping and fail-closed startup.
- PVC/CSI/backend encryption evidence.
- Kubernetes Secrets/etcd encryption and RBAC.
- DEK/KEK KMS access policies and rotation strategy.
- Snapshot/backup DR/RPO/RTO.
- Logs/ephemeral storage coverage.
- Exceptions with owners/expiry.
- Release PASS/BLOCK/NEEDS_REVIEW criteria and post-deploy audits.

**Requirement:** Never declare PASS solely from encrypted volume/StorageClass names or `Bound` status. Every conclusion must state evidence and limitations.

## 24. Operational Checklist: Data, Storage, Keys, Recovery

This checklist applies **per dataset and across all copies**. Any "N/A" item requires justification; an `UNKNOWN` item must never count as `PASS`.

### 24.1. Threat Model and Data Flow

- [ ] Dataset owner, classification (public/internal/confidential/restricted), and retention defined.
- [ ] Data flow indicates where plaintext appears and where it becomes ciphertext.
- [ ] Inventoried primary DB/volumes, logs, temp files, caches, exports, snapshots, backups, replicas, CI artifacts.
- [ ] Accurate threat actors identified: media loss, snapshot leak, host compromise, app RCE, insider, ransomware.
- [ ] Requirements cover confidentiality/integrity/availability, not just an encryption checkbox.
- [ ] Appropriate encryption layers chosen with awareness of which adversaries they **do not** block.
- [ ] RPO/RTO/backup retention and data-deletion/legal hold requirements defined.

### 24.2. Docker and Host

- [ ] All Docker volumes/bind mounts have clear owners, drivers, mount sources, and storage backends.
- [ ] Encrypted host disks/mounts attested by storage owners, not just named `secure`.
- [ ] Docker data-root/writable layers/caches/logs inventoried and protected if holding sensitive data.
- [ ] Compose never invents fake `encrypted: true` attributes.
- [ ] Source bind paths resolved accurately, avoiding symlink/unmounted-path fallbacks.
- [ ] When encrypted mounts are unready, apps **fail closed** rather than writing plaintext to underlying directories.
- [ ] Apps are never given LUKS passphrases/host block devices/Docker sockets unnecessarily.
- [ ] Read-only rootfs where suitable, scoped writable paths, non-root UID/GID, and proper permissions.
- [ ] Tmpfs size/swap/core dump policies reviewed; never used for persistent storage.
- [ ] Volume backup/restore tests evidenced; never use `down -v` to clean up production.

### 24.3. Kubernetes and CSI

- [ ] Complete PVC/PV/StorageClass/CSI driver mapping; CSI version and backend known.
- [ ] StorageClass names or PVC `Bound` **never treated as proof of encryption**.
- [ ] Actual volume encrypted state and key ID/region verified via backend/provider.
- [ ] CSI controller/node identities hold least-privilege rights and are audited.
- [ ] Volume mount semantics, `accessModes`/`ReadWriteOncePod` support, and filesystem permissions tested.
- [ ] Pod `securityContext` non-root/read-only/capabilities applied properly without being mistaken for encryption.
- [ ] Node ephemeral storage/`emptyDir`/logs/swap inventoried separately.
- [ ] Volume snapshots, clones, replicas, and cross-region copies assessed for encryption/keys.
- [ ] DR restore tests conducted, especially across clusters/accounts/regions.
- [ ] CSI/storage driver upgrades include encryption/permission regression tests.

### 24.4. Kubernetes Secrets and Control Plane

- [ ] Base64 in Secrets never treated as encryption.
- [ ] API server encryption-at-rest config confirmed by platform owner across **all API server instances**.
- [ ] Provider/KMS key states/versions and legacy data migrations evidenced.
- [ ] Etcd backups encrypted; retention and restore key availability verified.
- [ ] RBAC for get/list/watch Secrets, creating Pods, and mounting Secrets restricted.
- [ ] Application credentials rotated and kept out of logs, ConfigMaps, and source repos.
- [ ] Encryption provider configs holding raw keys never pasted into tickets/CI artifacts.
- [ ] Secret managers/CSI secret stores (if used) have separate access, caching, rotation, and audits.

### 24.5. Crypto Design

- [ ] Algorithms/modes chosen by use case: block confidentiality vs. authenticated record encryption.
- [ ] Never rely on Base64/XOR/custom crypto as a security control.
- [ ] For application-level AEAD, nonce uniqueness, tag verification, AAD, and key-version metadata reviewed.
- [ ] DEKs generated via CSPRNG/KMS-approved APIs; plaintext DEKs never written to disk/logs.
- [ ] KEKs protected by appropriate KMS/HSM; workloads receive only needed permissions.
- [ ] Wrapped DEKs and plaintext DEKs distinguished; key IDs not mistaken for secret material.
- [ ] Never reuse one global key/tenant scope if threat model demands separate trust domains.
- [ ] Never treat full-disk AES-XTS as complete integrity/authenticity control.

### 24.6. KMS / Identity / Authorization

- [ ] Key owner and data owner identified; separation of duties reviewed.
- [ ] Workload identity/federation preferred over static cloud keys where supported.
- [ ] Effective IAM, key policies/grants, audience, encryption context, and regions verified.
- [ ] `Decrypt`/`GenerateDataKey` scoped strictly to target workload/dataset, never org-wide admin.
- [ ] Raw KEKs/DEKs not placed in Kubernetes Secrets/Compose env/images without a proper protection model.
- [ ] KMS requests use TLS/official SDKs; logs contain no plaintext keys or sensitive contexts.
- [ ] Key-use audits, anomalies, denied operations, and rotation events monitored.
- [ ] Break-glass has MFA/approval/expiry/audits, never used daily.

### 24.7. Rotation and Key Retirement

- [ ] Distinguish KEK rewrap, DEK for new writes, full data re-encryption, and LUKS credential rotation.
- [ ] Key rotation plan defines owner, data scope, canary, expected downtime, and rollback.
- [ ] Old key versions kept able to decrypt un-migrated backups/records until retention expires.
- [ ] Key compromise plans include blast-radius assessment and re-encryption when required.
- [ ] Never disable/delete old keys without verifying DR/recovery dependencies.
- [ ] Crypto-erasure never claimed if plaintext copies/key replicas/decrypted caches remain unaddressed.
- [ ] Evidence collected for key policies, old/new data reads, KMS audits, and post-rotation restore tests.

### 24.8. Backup and Disaster Recovery

- [ ] Primary volumes, snapshots, backups, and remote replicas all have encryption evidence.
- [ ] Export pipelines never write sensitive plaintext onto out-of-scope temp disks/logs.
- [ ] Backup object stores enforce IAM, retention, immutability/versioning, and audits.
- [ ] Cross-region/account KMS keys/grants provisioned and tested.
- [ ] RPO/RTO account for KMS outages, identity approvals, and key recovery.
- [ ] Restore tests actually decrypt/read data and verify integrity, not merely "snapshot created".
- [ ] Data deletion/retention/legal holds evaluated before key destruction.
- [ ] Backup operators cannot unilaterally delete both all backups and keys.

### 24.9. Incidents and Continuous Validation

- [ ] Runbooks exist for key exposure, plaintext leaks, KMS outages, unauthorized decrypts, and data tampering.
- [ ] KMS/storage/CSI/etcd logs have retention, redaction, and access controls.
- [ ] Alerts trigger on key policy changes, decrypt anomalies, unencrypted volumes, and backup restore failures.
- [ ] Runtime container/K8s permission checks complement rather than replace encryption evidence.
- [ ] CI/CD checks metadata, policies, and backend attestations bound to real resources.
- [ ] New volumes/snapshots/exports automatically discovered and reviewed.
- [ ] Exceptions have owners/approvers/expiry/compensating controls and re-reviews.
- [ ] Unknown coverage reported separately rather than inflating dashboards by assuming encrypted.

### 24.10. Release Decision Table

| Decision | Condition | Action |
|---|---|---|
| **BLOCK** | Restricted data on plaintext backend, plaintext DEK in Git/image, critical backup undecryptable | Block deployment; fix root cause first |
| **NEEDS_REVIEW** | StorageClass named encrypted yet lacks backend evidence; key owner/region unidentified | Assign owner and require evidence |
| **CONDITIONAL_APPROVAL** | Time-bound exception with threat model/mitigation and valid approver | Track expiry; never treat risk as eliminated |
| **PASS_CONFIG** | IaC/Compose/PVC and key-policy metadata valid | Proceed to backend/runtime verification |
| **PASS_STORAGE** | Actual backend encrypted state, key grants, and mount boundaries verified | Proceed to backup/restore/DR |
| **PASS_OPERATIONAL** | Restore/key lifecycle/monitoring requirements satisfied | Permit release under change control |

Never equate `PASS_CONFIG` with "all data encrypted". Final conclusions must state exact datasets, copies, and verification timestamps.

## 25. Frequently Asked Questions

**1. Are Docker named volumes encrypted by default?**

There is no universal guarantee. The Docker volume driver or host filesystem/backend determines it. Default volumes on data-root are not guaranteed encrypted; actual mount/backend evidence is needed.

**2. Does adding `encrypted: true` to a Compose volume work?**

No universal Compose encryption property works that way. A specific driver may accept custom options, so read its docs and inspect the actual backend.

**3. Does LUKS/dm-crypt stop a container mounting the volume from reading data?**

No. Once unlocked and mounted, apps with filesystem permissions normally see plaintext. LUKS primarily protects raw media/snapshots lacking keys.

**4. Does rootless Docker automatically encrypt volumes?**

No. Rootless lowers daemon/process privileges on the host; encryption is a separate storage/key mechanism.

**5. Does disk encryption replace TLS?**

No. Disk encryption protects data at rest; TLS protects data in transit. Data can leak at either boundary if one layer is missing.

**6. Does AES-XTS protect data from unauthorized tampering?**

It does not automatically provide authenticated integrity. It is common for block confidentiality; additional solutions are required if tampering detection is in the threat model.

**7. Should we write our own AES-GCM for field encryption?**

No. Use reviewed libraries/SDKs with proper key/nonce/AAD/tag management. Nonce reuse or flawed format designs can be catastrophic.

**8. Does Kubernetes PVC `Bound` prove the volume is encrypted?**

No. `Bound` only links claim and PV. Actual volume encryption state and key evidence from CSI/backend/provider are required.

**9. Is a StorageClass named `encrypted-gold` enough?**

No. The name is metadata. Encryption parameters depend on the CSI driver; verify actual volume and snapshot behavior.

**10. Are Base64 Kubernetes Secrets safe when stored in etcd?**

Base64 is encoding. API server Encryption at Rest/KMS, RBAC, audits, encrypted etcd backups, and proper secret management are needed.

**11. Does enabling etcd encryption immediately encrypt all existing Secrets?**

Not necessarily. Check provider ordering/migration per Kubernetes version docs; controlled rewrites of existing resources may be needed. Never run bulk test migrations on production.

**12. Can Secrets encrypted in etcd still be read via the Kubernetes API?**

Yes, if the caller is authorized by RBAC; the API server decrypts when serving requests. Etcd encryption does not replace RBAC or Pod creation/Secret mounting limits.

**13. Can a Pod lacking KMS decrypt permissions still read an encrypted PVC?**

Possibly. If the storage backend/node handles encryption/decryption at a lower layer, the Pod reads mounted plaintext via filesystem permissions; KMS permissions belong to CSI/storage identity. For app-level encryption, the Pod itself may need KMS.

**14. Are KMS and HSM the same?**

No. KMS is the management/API/policy system for keys; an HSM is a hardware security boundary/cryptographic module that may sit beneath KMS.

**15. How do DEKs and KEKs differ?**

DEKs encrypt data; KEKs wrap/protect DEKs. With envelope encryption, wrapped DEKs can be stored alongside ciphertext, whereas plaintext DEKs should not.

**16. Does rotating a KEK automatically re-encrypt the entire database?**

Usually not. KEK rotation/rewrap may only change how the DEK is protected; data ciphertext still uses the old DEK. Know provider semantics.

**17. If a DEK leaked, is rotating just the KEK enough?**

No. An attacker holding the old DEK can decrypt corresponding ciphertexts. Assess re-encrypting affected data/DEK rotation, backups/snapshots, and breach scope.

**18. If a KMS key is deleted, does all data vanish completely?**

Not automatically. Ciphertexts may remain, along with plaintext copies/backups/key replicas; destroying keys also risks losing valid data. Crypto-erasure needs evidence across the full scope.

**19. Are encrypted backups guaranteed restorable?**

No. KMS keys, identities/grants, regions/availability, versions, and backup integrity are all necessary. Restore tests are a separate requirement.

**20. Does object-store SSE prevent legitimate principals from reading plaintext?**

No. Principals with sufficient object-read and decrypt rights per service policy normally receive decrypted contents. Least privilege and audits are needed.

**21. Can we put a LUKS passphrase in Compose env to auto-unlock?**

You should not. It brings disk unlock credentials into apps/containers and risks leaks via configs/inspect/logs. Hosts/storage controllers should manage unlocking separately.

**22. Does `emptyDir.medium: Memory` guarantee data never hits disk?**

Cannot be claimed absolutely without inspecting swap/core dumps/hypervisor/host policies. It is tmpfs with its own lifecycle and memory pressure traits.

**23. Why doesn't disk encryption stop ransomware?**

Malware or processes with write permissions on mounted filesystems can overwrite/delete already-decrypted data. Immutable backups, access controls, monitoring, and DR are required.

**24. Do logs need encryption if the database is already encrypted?**

Potentially yes, especially if logs hold PII, sensitive metadata, stacktraces, or secrets. First avoid logging sensitive data; then enforce encryption/RBAC/retention per classification.

**25. Can old key versions be deleted on a fixed rotation schedule?**

Only after verifying old data/backups/DR/legal holds no longer depend on them or have migrated. A rotation schedule alone does not dictate key retention.

**26. Can encryption be verified without retrieving keys?**

Yes. Use sanitized backend/volume metadata, KMS key references, audits, storage mappings, and restore tests. Never demand raw KEKs/DEKs/passphrases as proof.

**27. Should `kubectl get secret -o yaml` be used to verify etcd encryption?**

No. It returns Base64-encoded secret values via the API; it does not prove etcd is encrypted. Request encryption config status and redacted attestations from the platform owner.

**28. How to handle encrypted backends when the KMS key is lost?**

Trigger DR/key recovery per policy. Never create a new key with the same name expecting it to decrypt old ciphertext. The exact key material/version is needed.

**29. When is application-level encryption required?**

When separating trust from storage/DB operators or protecting fields classified higher than volume-level controls. Weigh indexing/search, identity, nonce/AAD, and lifecycles.

**30. What is the best criterion to say "stored data encryption is achieved"?**

Clear data/copy scope, proper backend/cryptography, evidenced key/identity policies, adequate storage/snapshot/log/backup coverage, tested restores, and addressed unknowns. A single checkmark is insufficient.

## 26. Official References

Documentation varies by kernel, Docker/Compose, Kubernetes/CSI, KMS, and cloud provider versions. When applying, verify the active release, backend trust model, and alignment with enterprise policy.

### 26.1. Encryption and Key Management

- [NIST SP 800-57 Part 1 Revision 5 — Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final): key lifecycle principles, cryptoperiods, and governance.
- [NIST SP 800-38D — Galois/Counter Mode (GCM)](https://csrc.nist.gov/pubs/sp/800/38/d/final): authenticated encryption/nonces/tags.
- [NIST SP 800-38E — XTS-AES Mode for Storage Devices](https://csrc.nist.gov/pubs/sp/800/38/e/final): storage block encryption considerations.
- [NIST SP 800-88 Rev. 1 — Guidelines for Media Sanitization](https://csrc.nist.gov/pubs/sp/800/88/r1/final): sanitization and cryptographic erase references; check current revisions before applying.
- [OWASP Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html): cryptography selection and key/data handling.
- [OWASP Key Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Key_Management_Cheat_Sheet.html): key management and material protection.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): secret lifecycles, rotation/revocation.

### 26.2. Linux and Docker Storage

- [cryptsetup documentation](https://gitlab.com/cryptsetup/cryptsetup): dm-crypt/LUKS tooling, format/header/keyslot concepts.
- [Linux kernel device mapper / dm-crypt](https://docs.kernel.org/admin-guide/device-mapper/dm-crypt.html): encrypted block layer model.
- [Docker — Volumes](https://docs.docker.com/engine/storage/volumes/): named volumes and volume drivers.
- [Docker — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): host path mounts and security implications.
- [Docker — tmpfs mounts](https://docs.docker.com/engine/storage/tmpfs/): memory-backed storage.
- [Docker — Storage drivers](https://docs.docker.com/engine/storage/drivers/): container writable layers/storage paths.
- [Docker Compose file reference](https://docs.docker.com/reference/compose-file/): volumes, secrets, `read_only`, user, resources.
- [Docker Engine security](https://docs.docker.com/engine/security/): daemon/rootless/host security.
- [Docker — Build secrets](https://docs.docker.com/build/building/secrets/): secret mounts in build pipelines.
- [Docker — Logging](https://docs.docker.com/engine/logging/configure/): log drivers/retention and storage.

### 26.3. Kubernetes, etcd, and CSI

- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/): PV/PVC, access modes, and lifecycles.
- [Kubernetes — Storage Classes](https://kubernetes.io/docs/concepts/storage/storage-classes/): storage provisioners and parameters.
- [Kubernetes — CSI](https://kubernetes-csi.github.io/docs/): CSI drivers/specs and integration.
- [Kubernetes — Volume Snapshots](https://kubernetes.io/docs/concepts/storage/volume-snapshots/): snapshot controller/CSI integration.
- [Kubernetes — Volumes](https://kubernetes.io/docs/concepts/storage/volumes/): `emptyDir`/tmpfs, CSI ephemeral volumes, and mount semantics.
- [Kubernetes — Encrypting Confidential Data at Rest](https://kubernetes.io/docs/tasks/administer-cluster/encrypt-data/): `EncryptionConfiguration`, providers, and migration.
- [Kubernetes — KMS Provider for Data Encryption](https://kubernetes.io/docs/tasks/administer-cluster/kms-provider/): KMS v2/provider integration by version.
- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): Secret object scope, data encoding, and protection.
- [Kubernetes — RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): limiting Secret read access and cluster permissions.
- [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): UID/GID/`fsGroup`, read-only rootfs, and privilege controls.
- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/): audit events for API activity.

### 26.4. Cloud Storage/KMS by Platform

- [AWS EBS Encryption](https://docs.aws.amazon.com/ebs/latest/userguide/ebs-encryption.html): volume/snapshot encryption and KMS integration.
- [AWS KMS Developer Guide](https://docs.aws.amazon.com/kms/latest/developerguide/overview.html): keys, policies, grants, and encryption context.
- [Google Cloud Persistent Disk Encryption](https://cloud.google.com/compute/docs/disks/customer-managed-encryption): CMEK/PD controls per product.
- [Google Cloud KMS](https://cloud.google.com/kms/docs): key lifecycles, IAM, and encryption operations.
- [Azure Managed Disk Encryption](https://learn.microsoft.com/en-us/azure/virtual-machines/disk-encryption-overview): storage encryption options by service.
- [Azure Key Vault](https://learn.microsoft.com/en-us/azure/key-vault/general/overview): key protection, access/audit, and lifecycles.
- [S3 Server-Side Encryption](https://docs.aws.amazon.com/AmazonS3/latest/userguide/serv-side-encryption.html): object encryption models.

### 26.5. Container Security and Recovery

- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): image/runtime/registry/host risks.
- [CIS Docker Benchmark](https://www.cisecurity.org/benchmark/docker): host/daemon/container controls and review checklists.
- [CIS Kubernetes Benchmark](https://www.cisecurity.org/benchmark/kubernetes): control-plane/worker/K8s controls.
- [SLSA](https://slsa.dev/): build provenance/integrity, avoiding key/secret leaks in supply chains.
- [Open Policy Agent](https://www.openpolicyagent.org/docs/latest/): policy-as-code for configuration/security gates.

**Note:** These links are references to look up exact behavior per environment, not proof that a specific cluster/volume is encrypted. Production proof must come from **actual resources/backends, key ownership, audits, and restore tests** at check time.

## Summary

**Encryption of stored data is not merely flipping a flag on a Docker volume, Kubernetes PVC, or cloud dashboard.** Architects must classify data, map every copy, and select encryption layers matching the threat model. Disk/volume encryption reduces risk when raw media/snapshots are exposed, yet unlocked processes/hosts can still read plaintext; therefore pair it with non-root, filesystem permissions, seccomp/LSM, host hardening, identity, and audits.

**Key management is an operational system:** DEKs encrypt data; KEKs/KMS/HSM protect and control DEK usage; workload identities and policies decide who can decrypt. Rotating a KEK does not automatically re-encrypt data; deleting a key does not automatically erase all copies; encrypted backups do not prove restorability. Key lifecycles must tie into data retention, disaster recovery, incidents, and human/machine permissions.

Mature controls provide **layer-by-layer evidence**: approved config → backend encrypted state → key-use policies → container/Pod mount behavior → snapshot/backup coverage → restore tests → monitoring/drift detection. Always state inspected scope, unknowns, and exceptions explicitly. The final result must be **data that is protected, accessed under control, and recoverable when needed**, not merely wearing an "encrypted" label.
