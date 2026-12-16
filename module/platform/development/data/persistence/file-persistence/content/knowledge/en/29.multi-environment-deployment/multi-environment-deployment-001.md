# Separating Persistent Data from the Application Installation Directory

A Java application can be packaged as a JAR, WAR, release directory, or container image. These artifacts are frequently replaced during upgrades, rollbacks, or redeployments. Business data needs to survive those changes. If data files are placed inside the installation directory, a deployment operation can accidentally delete, overwrite, or revoke access to the data.

The deployment principle is **separating the application lifecycle from the data lifecycle**. The installation directory holds the code and libraries of one application version; the data root holds records, journals, indexes, snapshots, and metadata that must persist across many versions. Configuration specifies the data root location. On startup, the application verifies the right volume, environment, and access permissions before opening the data store.

This lesson belongs to module **DATA_PERSISTENCE_FILE_PERSISTENCE**: designing persistent file-based storage in Java via `Path`, `Files`, record formats, and directory organization. In the **Multi-Environment Deployment** chapter, the content focuses on separating persistent data from the application installation directory, preserving data across deploys/rollbacks, isolating dev/staging/production, and ensuring the storage root is properly attached in the runtime environment.

## 1. Why Not Store Data Inside the Installation Directory?

A release directory usually has a short lifecycle:

~~~text
/opt/acme/releases/1.4.0/
/opt/acme/releases/1.5.0/
/opt/acme/current -> releases/1.5.0/
~~~

When releasing a new version, the pipeline may:
- Extract the artifact into a new release directory.
- Switch the `current` symlink.
- Delete old releases.
- Replace the container image.
- Recreate the virtual machine or container.
- Restore the installation directory from a standard image.

If data resides in `releases/1.4.0/data`, deleting the old release can lose the data. If data resides under the installation directory being replaced, the deployment process can overwrite files or alter ACLs.

Specific risks:
- Deployment deletes the directory containing data.
- Rollback brings old code back up, but the data has already been incompatibly modified or migrated.
- Container recreation loses the ephemeral writable filesystem layer.
- The artifact is installed read-only, yet the application needs to write files inside.
- Two versions simultaneously write to the same release directory during a rolling deployment.
- Directory permissions change depending on the user installing the application.
- The backup pipeline accidentally copies both binaries and sensitive data.
- CI/CD artifacts contain data from an old environment.

Separating the data root allows deploying artifacts independently, reduces the risk of accidental deletion, and enables applying dedicated permissions, backups, quotas, and retention policies to the data.

## 2. Distinguishing Application Home, Data Root, Config Root, and Log Root

Do not lump everything into a single directory. Different types of content have different lifecycles and access permissions:

| Location | Content | Lifecycle |
|---|---|---|
| Application home | JARs, libraries, scripts, static assets | Per release version |
| Data root | Records, journals, indexes, snapshots, metadata | Across multiple deployments |
| Config root | Environment configuration files, policies | Per deployment configuration |
| Log root | Application logs and audit logs | Per logging retention |
| Backup root | Backup generations and manifests | Per backup retention |
| Temp/staging root | Temporary files, unpublished artifacts | Per transaction/job |

A Linux layout might look like:

~~~text
/opt/acme/
  releases/
    1.4.0/
      app.jar
    1.5.0/
      app.jar
  current -> releases/1.5.0/

/etc/acme/
  application.properties

/var/lib/acme/
  data/
    records/
    journal/
    index/
    snapshots/
    metadata/

/var/log/acme/
  application.log
  audit/

/var/backups/acme/
  backup-generations/
~~~

`/opt` holds application artifacts; `/var/lib` holds persistent state; `/etc` holds configuration; `/var/log` holds logs. Backups should reside on separate storage or a separate failure domain if the goal is recovery when the source data volume fails.

Not every system is required to use these exact paths. Follow the conventions of the operating system, deployment platform, and organizational policy, while keeping the lifecycle separation principle intact.

## 3. Data Locations Across Operating Systems

Examples of commonly used locations:

| Platform | Application | Service Persistent Data |
|---|---|---|
| Linux server | `/opt/acme/releases/version` | `/var/lib/acme/data` |
| Windows Server | `C:\Program Files\Acme` | `C:\ProgramData\Acme\Data` |
| macOS service | `/Applications/Acme` or package location | `/Library/Application Support/Acme/Data` |
| Container | Image filesystem | Volume mount such as `/var/lib/acme/data` |
| Kubernetes | Container image | PersistentVolumeClaim mounted to the data root |

For daemons/services, avoid defaulting to storing data in the logged-in user's home directory. A service account may not have a stable home; home directories may be deleted when accounts are recreated or differ across machines.

Do not use temporary directories such as `java.io.tmpdir` for data that must survive a restart. Temp directories are suitable for staging with a cleanup protocol, not for holding an authoritative store.

## 4. Independent Data Directory Structure

A data root should have an application-managed structure:

~~~text
/var/lib/acme/data/
  .store-environment
  store.meta
  generations/
    g000104/
      records.dat
      index.dat
      manifest
  journal/
    active.log
    sealed/
  staging/
  quarantine/
~~~

Example of initially provisioned metadata content:

~~~properties
storeId=prod-store-01
formatVersion=4
currentGeneration=104
~~~

The `.store-environment` file contains a value such as `production`. Both markers should be created by an authorized provisioning process and protected against arbitrary modification. The application only verifies them on startup; changing the store ID must be a controlled migration/cutover procedure.

Meaning:
- `.store-environment`: marker confirming which environment the volume was provisioned for.
- `store.meta`: store ID, format version, generation, and operational metadata.
- `generations`: committed data by generation.
- `journal`: logs required for recovery.
- `staging`: temporary files and unpublished artifacts.
- `quarantine`: corrupted data isolated for investigation.

The environment marker helps detect configuration pointing to the wrong volume. For instance, production should not start on a staging directory or a fresh empty directory simply because the production mount is missing.

Do not auto-create a production marker if the marker is missing. Bootstrapping a new store must be an intentional provisioning action that confirms the right environment and is audited.

## 5. Explicit Data Root Configuration

The data location should be passed via deployment configuration, such as the `APP_DATA_DIR` environment variable:

~~~text
Development: /srv/acme/dev/data
Staging:     /srv/acme/staging/data
Production:  /var/lib/acme/data
~~~

In a Windows service, the value might be:

~~~text
APP_DATA_DIR=C:\ProgramData\Acme\Data
~~~

You can also configure `APP_ENV` to identify the environment, `APP_STORE_ID` to identify the expected store, and `APP_INSTALL_DIR` to verify the data root is not inside the application home.

Do not hardcode production paths in source code. Do not infer the data root from:
- `System.getProperty("user.dir")`.
- The directory containing the JAR.
- Code source location.
- Current working directory of the service manager.
- Temporary directories.
- Unstable home directories.

`user.dir` depends on how the process is launched. Running from an IDE, systemd, Windows Service, or a container can yield different results.

Configuration should be validated on startup and its canonical location logged to operational logs at an appropriate level. Avoid logging paths that could expose sensitive information to public logs.

## 6. Isolating Data Between Development, Staging, and Production

Each environment needs its own data root:

| Environment | Data root | Goal |
|---|---|---|
| Development | Separate local volume or directory | Easy to reset, uses mock data |
| Test/CI | Temporary directory or separate test volume | Automatically created/deleted, contains no production data |
| Staging | Separate staging volume | Testing migrations and rollouts |
| Production | Separate production volume | Durability, backups, and access control |

Do not let staging share the production data root just to have test data. Doing so can cause staging to overwrite real data, alter schemas, or trigger cleanup on production.

If production-like data is needed, use an approved, minimized, or anonymized copy according to policy. Do not copy sensitive data directly into an environment with broader access permissions.

Beyond paths, separate:
- Service accounts.
- File permissions/ACLs.
- Backup destinations and encryption keys.
- Credentials.
- Monitoring labels and alert routing.
- Retention and cleanup policies.
- Network access to storage.

## 7. Multi-Instance and Multi-Node Deployments

A local directory on each node does not automatically become a shared data store.

There are two models:

**Each node has its own data root**

~~~text
Node A -> /var/lib/acme/data-A
Node B -> /var/lib/acme/data-B
~~~

Each node stores its own data. This model fits when data is partitioned by node or the application has its own replication mechanism.

**Multiple nodes accessing shared storage**

~~~text
Node A ----+
           |
           +---- Shared filesystem / volume
           |
Node B ----+
~~~

This model is only safe if the filesystem provides appropriate semantics for concurrent access, locking, atomic rename, cache coherence, and durability. `FileLock` working on a local filesystem does not prove that locking works properly over NFS, SMB, or a storage gateway.

Before allowing multiple nodes to write concurrently:
- Verify filesystem semantics and mount options.
- Test `FileLock` across multiple hosts.
- Test atomic move and cross-node visibility.
- Check cache coherence.
- Define a single-writer or distributed coordination protocol.
- Have a fencing procedure when a node loses connectivity while still holding write privileges.

If the storage does not guarantee the required semantics, choose a single writer or use a storage engine that supports appropriate transactions and coordination. Do not let multiple processes write to the same files simply because they see the same mount path.

## 8. Containers and Persistent Volumes

A container's filesystem layer is typically tied to the container's lifecycle. When a container is replaced, data written to the writable layer can be lost.

Use explicit volume mounts:

~~~yaml
services:
  acme:
    image: registry.example/acme:1.5.0
    environment:
      APP_DATA_DIR: /var/lib/acme/data
    volumes:
      - acme-data:/var/lib/acme/data

volumes:
  acme-data:
~~~

Named volumes help data survive container recreation within the same Docker environment, but they do not automatically create independent backups or guarantee offsite durability. You need to know where the volume is stored, how it is snapshotted, and how it is restored.

In Kubernetes, use a `PersistentVolumeClaim` instead of `emptyDir` for authoritative data. `emptyDir` is suitable for caches or reproducible staging. Verify:
- The PVC is Bound before the pod serves traffic.
- The volume mounts at the correct path.
- `securityContext` and UID/GID match filesystem permissions.
- `StorageClass` and reclaim policy are appropriate.
- Volume backups can be restored to the target cluster or namespace.
- The pod does not start with an empty container directory when the PVC mount fails.

Do not treat a pod being in the Running state as proof that the data volume is properly attached.

## 9. Java: Reading APP_DATA_DIR and Verifying the Storage Root

The application should read the data root from configuration and validate it before opening the repository.

The example below uses Java 11 or later:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.FileStore;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;

final class StorageRoot {
    static Path load() throws IOException {
        String configured = System.getenv("APP_DATA_DIR");
        if (configured == null || configured.isBlank()) {
            throw new IllegalStateException("Missing APP_DATA_DIR");
        }

        Path root = Path.of(configured);
        if (!root.isAbsolute()) {
            throw new IllegalStateException("APP_DATA_DIR must be an absolute path");
        }

        root = root.normalize();

        if (Files.isSymbolicLink(root)) {
            throw new IOException("Storage root must not be a symbolic link");
        }
        if (!Files.isDirectory(root, LinkOption.NOFOLLOW_LINKS)) {
            throw new IOException("Storage root does not exist or is not a directory");
        }

        Path realRoot = root.toRealPath();
        if (!Files.isDirectory(realRoot, LinkOption.NOFOLLOW_LINKS)) {
            throw new IOException("Invalid canonical storage root");
        }

        String installValue = System.getenv("APP_INSTALL_DIR");
        if (installValue != null && !installValue.isBlank()) {
            Path install = Path.of(installValue);
            if (!install.isAbsolute()) {
                throw new IllegalStateException("APP_INSTALL_DIR must be an absolute path");
            }
            Path realInstall = install.toRealPath();
            if (realRoot.startsWith(realInstall)) {
                throw new IOException("Data root must not reside inside application home");
            }
        }

        verifyEnvironmentMarker(realRoot);
        verifyStoreIdentity(realRoot);

        Path probe = null;
        try {
            probe = Files.createTempFile(realRoot, ".write-probe-", ".tmp");
        } finally {
            if (probe != null) {
                Files.deleteIfExists(probe);
            }
        }

        FileStore store = Files.getFileStore(realRoot);
        if (store.getUsableSpace() <= 0) {
            throw new IOException("Storage root has no usable space left");
        }

        return realRoot;
    }

    private static void verifyEnvironmentMarker(Path root)
            throws IOException {
        Path marker = root.resolve(".store-environment");
        if (Files.isSymbolicLink(marker)
                || !Files.isRegularFile(marker, LinkOption.NOFOLLOW_LINKS)) {
            throw new IOException("Missing storage environment marker");
        }

        String actual = Files.readString(marker, StandardCharsets.UTF_8).trim();
        String expected = System.getenv("APP_ENV");
        if (expected == null || !expected.equals(actual)) {
            throw new IOException("Storage root belongs to a different environment");
        }
    }

    private static void verifyStoreIdentity(Path root) throws IOException {
        Path metadata = root.resolve("store.meta");
        if (Files.isSymbolicLink(metadata)
                || !Files.isRegularFile(metadata, LinkOption.NOFOLLOW_LINKS)) {
            throw new IOException("Missing store metadata");
        }

        java.util.Properties properties = new java.util.Properties();
        try (java.io.InputStream in = Files.newInputStream(metadata)) {
            properties.load(in);
        }

        String actual = properties.getProperty("storeId");
        String expected = System.getenv("APP_STORE_ID");
        if (expected == null || !expected.equals(actual)) {
            throw new IOException("Store ID does not match deployment configuration");
        }
    }
}
~~~

This is a minimal verification example:
- `APP_DATA_DIR` must be an absolute path.
- Root must exist and be a directory.
- The final root must not be a symbolic link per the example policy.
- The marker must match `APP_ENV`.
- The store ID in `store.meta` must match `APP_STORE_ID`.
- If `APP_INSTALL_DIR` is configured, the data root must be outside application home.
- The service account must be able to create a probe file.
- `FileStore` must have usable space.

In production, provisioning creates the directory and markers before starting the service. Do not let the application auto-create a new data root if the volume or marker is missing. If local/dev bootstrap support is needed, enable it with a separate configuration dedicated only to that environment.

Checking symbolic links on the final root alone does not detect every junction, reparse point, or symlink in parent components. If policy forbids them, verify the entire path per platform and protect modification permissions on parent directories.

## 10. Do Not Use createDirectories to Mask Mount Failures

A dangerous deployment bug occurs when an application calls:

~~~java
Files.createDirectories(Path.of("/var/lib/acme/data"));
~~~

If a volume was supposed to be mounted at `/var/lib/acme` but the mount is missing, the call above can create the directory on the container's or host's root filesystem. The application then writes data to a temporary location; on the next restart or when the mount is restored, the newly written data can be shadowed.

The production procedure should:
1. Provision the mount/volume before starting the service.
2. Verify the mount source, filesystem, and capacity using deployment/OS tools.
3. Verify the marker and store ID.
4. Verify owner/ACL and write capability.
5. Only then initialize the repository.

Java `Files.getFileStore` provides filesystem information, but it is not enough to prove the intended volume is mounted. Cross-check the mount identity from the orchestrator or OS, along with the provisioning-managed marker.

## 11. Permissions for the Service Account

The service should run under a dedicated identity, not an administrator/root account unless necessary.

Linux example:
- Data root owned by the `acme` service account.
- Directory accessible only to the service account and authorized operations groups.
- Data files not world-readable.
- Backup agent has required read access without default permission to modify/delete primary data.
- Release directory read-only for the runtime process.

Windows example:
- Run under an appropriate virtual service account or managed service identity.
- NTFS ACL grants Modify on the data root to the service identity.
- Do not grant write permission to `Program Files` unless necessary.
- Backup identity has dedicated permissions per policy.
- Restrict permissions to change ACLs and delete the root directory.

Permissions on directories and files must be checked separately. On POSIX, execute permission on a directory is required to traverse; write permission on a directory affects creating/deleting entries. On Windows, ACL inheritance and Delete/Delete Child permissions can behave differently from merely checking whether a file is writable.

## 12. Separating Data Write Permissions from Deployment Permissions

Deployment pipelines typically have permissions to replace release artifacts, but they should not have default permissions to delete the data root.

Permissions can be separated into:
- Deployment identity: updates `/opt/acme/releases`, does not delete `/var/lib/acme/data`.
- Runtime service identity: reads/writes the data root, does not modify release artifacts.
- Backup identity: reads/copies data per protocol, writes to the backup vault.
- Storage administrator: manages volumes, quotas, snapshots, and ACLs.
- Operator: views metrics and executes runbooks within granted permissions.

Separating permissions reduces the chance that a bug in a deploy script or a compromised CI/CD credential destroys production data.

Do not use `rm -rf` or cleanup globs on a parent directory that contains both releases and data. Release cleanup must target specific versions and validate paths before deletion.

## 13. Immutable Artifact Deployment and Separate Release Directories

Each version should be installed into a new release directory:

~~~text
/opt/acme/releases/1.5.0/app.jar
/opt/acme/releases/1.6.0/app.jar
/opt/acme/current -> releases/1.6.0
/var/lib/acme/data -> unchanged
~~~

Procedure:
1. Create a new release directory.
2. Copy artifacts and dependencies.
3. Verify artifact checksum/signature.
4. Configure the service to point to the new release.
5. Run startup validation against the existing data root.
6. Perform health checks.
7. Shift traffic or switch the `current` pointer.
8. Retain the previous release during the rollback window.
9. Delete old releases only when no process is still using them.

Do not modify a running JAR or release in place. Immutable deployments make code rollbacks clear and reduce the risk of files changing while a process is reading them.

## 14. Data Format Upgrades Require a Separate Process

Separating the data root from the application directory does not mean the data format can be changed arbitrarily.

When a new version requires a new schema or file format:
- Determine whether old readers can read the new format.
- Determine whether new writers produce bytes that old code cannot read.
- Take a valid backup/snapshot before migration.
- Use a migration ID and journal for recovery.
- Check staging capacity for converted data.
- Run validation before publishing the new generation.
- Record the format version in the manifest/store metadata.
- Prevent two incompatible versions from writing to the data root simultaneously.

For large migrations, you can build the new generation in staging, verify it, and switch the active pointer using a commit protocol. Retain the old generation until the rollback window ends and the new backup is verified.

## 15. Rolling Deployments and Blue/Green

In a rolling deployment, old and new versions may run concurrently for a period. If both write to the same data root, ensure:
- Read/write format compatibility between the two versions.
- Compatible locks and concurrency protocols.
- No exclusive migration running concurrently.
- Version checks and transaction semantics do not change unexpectedly.
- Background jobs do not run redundantly across both versions.

An expand/contract strategy is usually safer:
1. Expand: add new fields or structures that old readers still ignore or can read.
2. Deploy new code capable of reading both old and new formats.
3. Migrate data in checkpointed batches.
4. Switch writers to the new format after all instances are compatible.
5. Contract: remove old format support only after the rollback window and when no old readers remain.

If compatibility cannot be maintained, use a maintenance window or blue/green deployment with a single writer and controlled cutover. Do not let two releases modify the store using incompatible formats.

## 16. Application Rollback Does Not Equal Data Rollback

You can roll back the binary to an older version, but the data format may have already been upgraded. If the old reader does not understand the new format, the service will fail to start or misread data.

Before deploying, maintain a compatibility matrix:

| Binary | Reads old format | Reads new format | Writes new format |
|---|---|---|---|
| Release A | Yes | No | No |
| Release B | Yes | Yes | Yes |
| Release C | Yes | Yes | Yes |

For example, after B writes the new format, rolling back to A is unsafe. You may need to:
- Keep B/C backward-compatible with the old format.
- Enable writing the new format only after the rollback window closes.
- Have a tested reverse migration.
- Restore a backup into a new data root.
- Roll forward with a fix rather than rolling back the binary.

Do not run destructive migrations automatically during startup without a backup and rollback plan.

## 17. Backups Independent of Application Releases and Data Root

Backups should not reside under the release directory, nor should they merely be a subdirectory on the same volume without failure isolation.

Define:
- A backup destination in a different failure domain.
- A backup identity separate from the runtime identity.
- A manifest containing store ID, environment, generation, and format version.
- Digests verifying artifacts.
- Encryption keys recoverable during disaster recovery.
- Retention that cannot be deleted by deployment cleanup.
- Restore capability into a new data root without overwriting the source.
- Replay of deletion ledgers or tombstones if restoring an older backup.

Do not back up the installation directory as a substitute for data backups. Artifacts can be re-downloaded from a registry/repository; the data store must be backed up according to the application's consistency protocol.

## 18. Migrating the Data Root to a New Volume

When moving storage, do not merely copy files and change an environment variable. A verifiable cutover is required.

Reference procedure:
1. Verify capacity and filesystem semantics of the new volume.
2. Create the data root with proper owner/ACLs.
3. Pause the writer or seal an immutable generation.
4. Copy committed data, journals, and required metadata.
5. Copy manifests and store identity.
6. Verify sizes, digests, and file counts.
7. Run recovery/validation on the copy in staging.
8. Switch the `APP_DATA_DIR` configuration.
9. Start a single writer and verify health.
10. Keep the old volume read-only during the rollback window.
11. Retire the old volume only after backup and restore tests pass.

Do not allow both old and new volumes to accept writes after cutover unless a designed replication protocol is in place. If two independent copies diverge, merging them can be undefined.

## 19. Container Images and Data Volumes Have Independent Versions

Image version and data format version are two separate axes:

~~~text
Image release:       acme:1.6.0
Data format version: 4
Store generation:    105
Environment:         production
Volume identity:     prod-store-01
~~~

A changed image tag must not automatically create a new store. Swapping a volume must not silently attach staging data to production. Log these identifiers on startup and expose them via controlled health/diagnostic endpoints.

Do not use container or pod names as persistent store identities, as they can change after rescheduling.

## 20. Startup Checks Before Serving Traffic

A good startup check verifies:
- `APP_DATA_DIR` is configured.
- The path is absolute and complies with policy.
- The root exists, has the right mount, and has the right environment marker.
- The store ID matches deployment configuration or inventory.
- The service identity has required read/write permissions.
- `FileStore` has remaining headroom.
- The manifest and current generation are valid.
- The format version is supported.
- Any required recovery is complete.
- The lock protocol can initialize.
- No unhandled incomplete migration exists.

If any mandatory condition fails, fail startup and emit an alert. Do not fall back to a local directory, installation directory, or temp directory, because that creates an unbacked-up second data store.

## 21. Health Checks and Readiness Are Different

**Liveness** answers whether the process is still alive. It should not run a full disk scan or restore check on every probe.

**Readiness** answers whether the instance can accept business requests. Readiness should fail if:
- The data root is not mounted.
- The store marker indicates the wrong environment.
- Recovery has not completed.
- The store format is unsupported.
- Lock or storage access does not meet mandatory conditions.

**Startup probe** can allow a longer recovery window before readiness/liveness checks take full effect.

Do not use a single `/health` endpoint that mixes liveness, readiness, and dependency status if the orchestrator needs distinct actions.

## 22. Java: Keeping Path Configuration Outside Code

A factory can accept validated configuration:

~~~java
record StorageConfig(
    Path dataRoot,
    String environment,
    String storeId,
    boolean readOnly
) {}

final class StorageConfigLoader {
    static StorageConfig load() {
        String rootValue = requireEnv("APP_DATA_DIR");
        String environment = requireEnv("APP_ENV");
        String storeId = requireEnv("APP_STORE_ID");

        Path root = Path.of(rootValue);
        if (!root.isAbsolute()) {
            throw new IllegalArgumentException("APP_DATA_DIR must be absolute");
        }

        return new StorageConfig(
            root.normalize(),
            environment,
            storeId,
            Boolean.parseBoolean(
                System.getenv().getOrDefault("APP_DATA_READ_ONLY", "false")
            )
        );
    }

    private static String requireEnv(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing configuration " + key);
        }
        return value;
    }
}
~~~

This example uses `record`, so it requires Java 16 or later. For Java 11, replace `record` with an immutable class. The loader only reads configuration; verifying the root, markers, permissions, `FileStore`, and store metadata belongs to the startup validation step before initializing the repository.

Do not place secrets in `StorageConfig` unless necessary. Credentials and encryption keys should come from a secret manager or dedicated security mechanism.

## 23. Read-Only Configuration for Read-Only Workloads

Some jobs only need to read the store for export or inspection. Read-only mode can be used if the adapter genuinely opens no writers and creates no auxiliary files.

Distinguish between:
- Filesystem mounted read-only.
- Adapter configured as read-only.
- Repository API exposing no write methods.
- Background components that might still write checkpoints or caches.

Merely setting a `readOnly=true` boolean is insufficient if code still creates temp files, lock files, or journals. The read-only contract must be tested on a read-only mounted filesystem with all initialized components.

## 24. Avoiding Conflicts Across Environments and Releases

Common mistakes:
- Dev and staging share `APP_DATA_DIR`.
- A new release auto-creates a data root when the volume is unmounted.
- Two pods write concurrently to a local volume without coordination.
- Rolling deployment runs a migration twice.
- Backups are written under the release directory and deleted by cleanup.
- The runtime user lacks permissions on a new volume.
- The container runs with a different UID after an image update.
- A rolled-back binary cannot read the migrated format.
- The `current` symlink shifts while code is resolving relative paths.
- The old volume is deleted before restore testing completes.

Many of these errors can be prevented with store markers, store IDs, environment IDs, permission checks, startup readiness, and deployment preflight checks.

## 25. Runbook When the Application Reports Missing Data Root

Do not create a replacement directory. Check in order:
1. Actual `APP_DATA_DIR` value seen by the process.
2. Whether the volume/PVC is mounted.
3. Whether the mount source has the right environment and store ID.
4. Whether the marker exists and has the right value.
5. Whether the service account has traverse/read/write permissions.
6. Whether the filesystem has usable space and quota remaining.
7. Whether there is an unexpected symlink/junction or canonical path.
8. Whether a migration or maintenance operation is holding the volume.
9. Whether the latest backup and restore procedure are available.

Once the right volume is verified, restore the mount or ACL and restart according to the runbook. Do not copy an empty store into production just to make health checks pass.

## 26. Deployment Checklist

**Path Separation**
- Application home contains only release artifacts.
- Data root resides outside application home.
- Config, logs, temp, and backups have separate lifecycles.
- `APP_DATA_DIR` is an explicitly configured absolute path.
- Data root is never inferred from `user.dir` or the JAR directory.

**Environment Isolation**
- Dev, test, staging, and production use separate stores.
- Each store has an environment marker and store ID.
- Service accounts and ACLs are separated by environment.
- Production data is never copied to staging without approval and proper sanitization.

**Volumes and Permissions**
- Volume is provisioned before startup.
- Mount source is verified.
- Service account has least privilege.
- Application install directory is not writable by runtime.
- Headroom is sufficient for journals, atomic replace, compaction, and recovery.

**Deployment and Migration**
- Release directories are immutable per version.
- Deployment does not delete the data root.
- Format compatibility is checked before rollout.
- Migrations have backups, journals/checkpoints, and rollback plans.
- Rolling deployments do not run two incompatible writers.

**Recovery**
- Backups are independent of releases and primary volumes.
- Restoring into a new data root is tested.
- Readiness passes only after startup validation and recovery.
- Missing mounts/markers fail closed rather than falling back to another directory.

## 27. Principles to Preserve in Source Code

- Read the data root from explicit deployment configuration.
- Store persistent data only outside installation directories and image layers.
- Never use current working directory or temp directory as an authoritative store.
- Separate application, data, config, log, and backup roots.
- Isolate stores per environment using volumes, identities, ACLs, and markers.
- Verify the right mount and store identity before opening the repository.
- Never auto-bootstrap a production store when markers or volumes are missing.
- Run runtime under a least-privilege service account.
- Keep release artifacts immutable and read-only.
- Manage data format version independently of image version.
- Verify compatibility before rolling deployments and rollbacks.
- Do not let multiple nodes write to shared files unless lock/atomic semantics are verified.
- Back up data according to a consistency protocol rather than just copying the application directory.
- Include storage validation in startup/readiness.
- Keep the old volume read-only during migration/cutover windows.
- Retire old data only after backups and restores are verified.

Separating persistent data from the installation directory allows a release to be replaced without altering the data store. The data root must be explicitly configured, provisioned on an appropriate volume, tagged with an environment marker, granted dedicated permissions, and verified before the application serves traffic. When combined with immutable releases, controlled migrations, independent backups, and readiness checks, deploying or rolling back an application no longer risks accidentally destroying data.
