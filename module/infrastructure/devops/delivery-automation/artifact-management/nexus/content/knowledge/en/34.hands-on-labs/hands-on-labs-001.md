# Running Nexus in a Container with Persistent Data

In this hands-on lab, you deploy Sonatype Nexus Repository using Docker Compose, store data in a Docker named volume, and verify that the data persists after removing and recreating the container. You will perform the initial login, create a Maven hosted repository as a checkpoint, inspect where the volume is mounted, and create a consistent backup.

This is a single-node lab environment on a personal machine. It is suitable for learning how to package and manage Nexus data; production deployments require dedicated design for resources, TLS, database, blob store, backup, monitoring, and high availability.

## 1. Objectives and Prerequisites

After completing this lab, you will be able to:

- Run the official `sonatype/nexus3` image using Docker Compose.
- Mount `/nexus-data` to a named volume so configuration, database, and the default blob store persist beyond the container lifecycle.
- Retrieve the initial admin password and complete the setup wizard.
- Create a test repository, then recreate the container and verify that the repository remains intact.
- Back up named volume data after safely stopping Nexus.

Prepare Docker Engine or Docker Desktop with Linux containers support, Docker Compose v2, and a web browser. TCP port `8081` on the host must be available. Allocate CPU, RAM, and disk space according to [Sonatype's System Requirements](https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html); Nexus needs time to start up and should not be run in Docker Desktop with an overly low memory limit.

The `sonatype/nexus3` image is a Linux image. Starting with Nexus Repository 3.91.0, the default tag uses Alpine; Sonatype also provides a UBI variant with the `-ubi` suffix. The image currently supports `linux/amd64` and `linux/arm64`. If you are on Windows, enable Linux containers mode in Docker Desktop.

Choose a Nexus 3 release still supported by Sonatype and pin a specific version. The example below uses `3.98.3`, a tag listed among Sonatype's releases at the time of writing. Before practicing, check the [version support status](https://help.sonatype.com/en/sonatype-nexus-repository-3-versions-status.html) and corresponding image tag; avoid using `latest` for reproducible environments.

## 2. Create Directory and Compose Configuration

Create a dedicated directory for the lab, then create two files `compose.yaml` and `.env` inside it:

```text
nexus-container-lab/
├── .env
├── compose.yaml
└── backups/
```

Contents of `.env`:

```dotenv
NEXUS_VERSION=3.98.3
```

Contents of `compose.yaml`:

```yaml
services:
  nexus:
    image: sonatype/nexus3:${NEXUS_VERSION:?Set NEXUS_VERSION in .env}
    container_name: nexus
    restart: unless-stopped
    ports:
      - "127.0.0.1:8081:8081"
    volumes:
      - nexus-data:/nexus-data
    environment:
      INSTALL4J_ADD_VM_PARAMS: "-Djava.util.prefs.userRoot=/nexus-data/javaprefs"
    stop_grace_period: 2m

volumes:
  nexus-data:
    name: nexus-data
```

Configuration explanation:

- `sonatype/nexus3:${NEXUS_VERSION...}` reads the tag from `.env`. When changing versions, you can inspect the diff before creating the new container.
- `127.0.0.1:8081:8081` publishes the UI only to the host's loopback interface. Other machines on the network cannot access it directly through this binding.
- `nexus-data:/nexus-data` mounts the named volume to Nexus's data directory. This is the storage method recommended by Sonatype for Docker.
- `INSTALL4J_ADD_VM_PARAMS` places Java preferences under `/nexus-data/javaprefs`. Nexus uses Java preferences to store licenses; placing this directory inside the volume ensures the license persists across container recreations.
- `stop_grace_period: 2m` gives Nexus time to close the database and complete shutdown before Docker terminates the container.

The `nexus-data` named volume is explicitly named for easier inspection and backup. Docker manages the volume outside the container filesystem, so replacing the container does not lose the volume.

## 3. Pull Image and Start Nexus

Open a terminal in the lab directory and verify that the Compose configuration interpolates properly:

```bash
docker compose version
docker compose config
```

If the configuration is valid, pull the image and create the container:

```bash
docker compose pull
docker compose up -d
docker compose ps
```

Follow the startup logs:

```bash
docker compose logs -f --tail=100 nexus
```

The first startup may take a few minutes. Wait until the logs indicate that the application has finished initializing and the UI responds at `http://localhost:8081/`. Pressing `Ctrl+C` only exits log following mode; it does not stop the container.

Open `http://localhost:8081/` in a browser. Retrieve the initial password from the file inside the volume:

```bash
docker compose exec nexus cat /nexus-data/admin.password
```

The initial username is `admin`. Use the password you just read to sign in. In the first-time setup wizard:

1. Set a new admin password and save it in a password manager.
2. Configure an administrator email if the lab has SMTP.
3. Choose the anonymous access policy. For this lab, disable anonymous access so repositories require authentication.
4. Complete the wizard and sign in again if prompted by the UI.

The `admin.password` file is a temporary bootstrap file; Nexus deletes it after the admin password is changed. Therefore, if `cat` cannot find the file after the wizard is complete, that is expected behavior.

## 4. Create Data to Verify Persistence

In the Nexus UI, open **Settings → Repositories → Create repository** and choose `maven2 (hosted)`. Create a repository with the following configuration:

| Field | Lab value |
|---|---|
| Name | `maven-lab-hosted` |
| Version Policy | `Release` |
| Deployment Policy | `Disable redeploy` |
| Blob Store | Default |

Save the repository and confirm that `maven-lab-hosted` appears in the Repositories list. This serves as a configuration checkpoint stored in Nexus data. If you have a sample Maven project, you can deploy a test component to this hosted repository and record its coordinates for further verification after recreating the container.

To have a concrete artifact as a checkpoint, create `persistence-check.pom` in the lab directory with the following content:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>lab.acme</groupId>
  <artifactId>persistence-check</artifactId>
  <version>1.0.0</version>
  <packaging>pom</packaging>
</project>
```

Upload the POM following the Maven layout. `curl` will prompt for the `admin` user's password; do not pass the password directly in the command:

```bash
curl --user admin --upload-file persistence-check.pom \
  http://127.0.0.1:8081/repository/maven-lab-hosted/lab/acme/persistence-check/1.0.0/persistence-check-1.0.0.pom
```

In Windows PowerShell, call `curl.exe` to avoid PowerShell's `curl` alias:

```powershell
curl.exe --user admin --upload-file .\persistence-check.pom `
  http://127.0.0.1:8081/repository/maven-lab-hosted/lab/acme/persistence-check/1.0.0/persistence-check-1.0.0.pom
```

In Nexus, open **Browse → maven-lab-hosted** and confirm that the component `lab.acme:persistence-check:1.0.0` along with its POM asset has appeared. Record these coordinates to verify after recreating the container.

Inspect the volume in the terminal:

```bash
docker volume inspect nexus-data
docker inspect nexus --format '{{range .Mounts}}{{println .Name .Destination .RW}}{{end}}'
```

The output must show that the `nexus-data` volume is mounted at `/nexus-data` with read/write permissions. If you do not see this mount, stop the lab and fix Compose before creating important data.

## 5. Recreate the Container and Verify Data Intactness

This experiment proves that data resides outside the container. From the lab directory, run:

```bash
# Stop and remove project containers/networks; preserve the named volume
docker compose down

# Create a new container and reattach the existing named volume
docker compose up -d
docker compose ps
```

Wait for Nexus to finish starting up, then reopen `http://localhost:8081/`. Sign in with the admin password set in the previous step and verify that the `maven-lab-hosted` repository still exists. If you deployed a sample component, check that component and download it again to compare its contents/checksum.

Confirm Docker still retains the volume:

```bash
docker volume inspect nexus-data
```

**Checkpoints**

- The new container has a different ID from the old container.
- The `nexus-data` volume still exists and is mounted at `/nexus-data`.
- The changed admin password remains valid.
- The `maven-lab-hosted` repository and test data are still present.
- The `lab.acme:persistence-check:1.0.0` component and POM asset can still be browsed or downloaded.

If the repository disappears after creating the new container, check the actual volume name, Compose project, mount destination `/nexus-data`, and `.env` file. Two different Compose projects can create differently named volumes if a fixed `name` is not declared.

## 6. Create a Consistent Backup of the Named Volume

Named volumes keep data across container lifecycles, but they do not replace backups. For a single-node lab using the default configuration, the database and file-based blob store usually reside in `/nexus-data`. To create a consistent archive, stop Nexus gracefully before reading the volume.

On Linux/macOS or a Bash shell with Docker CLI:

```bash
mkdir -p backups
docker compose stop -t 120 nexus

docker run --rm \
  --mount type=volume,source=nexus-data,target=/source,readonly \
  --mount type=bind,source="$(pwd)/backups",target=/backup \
  alpine:3.22 \
  sh -c 'tar -czf /backup/nexus-data-backup.tgz -C /source .'

docker compose start nexus
```

On Windows PowerShell:

```powershell
New-Item -ItemType Directory -Force .\backups | Out-Null
docker compose stop -t 120 nexus

docker run --rm `
  --mount "type=volume,source=nexus-data,target=/source,readonly" `
  --mount "type=bind,source=$((Get-Location).Path)\backups,target=/backup" `
  alpine:3.22 `
  sh -c "tar -czf /backup/nexus-data-backup.tgz -C /source ."

docker compose start nexus
```

Verify that `backups/nexus-data-backup.tgz` exists and has a reasonable size. If the backup command fails, investigate the cause and restart Nexus with `docker compose start nexus` once resolved. Store backups separately from the Docker host or sync them to your organization's backup system.

When practicing a restore, extract the archive into a new named volume and launch a test instance using the exact same Nexus version on a different host port. Verify repositories, components, users, and configuration before considering the backup usable. Do not extract over a live serving volume.

For deployments using an external PostgreSQL database or external blob store, the `nexus-data` archive does not include all data. You must back up the database and corresponding repository data close to the same point in time per Sonatype's Backup and Restore guidelines. Do not copy only part of a blob store and treat it as a complete backup.

## 7. Experiment with Bind Mounts and Permissions

A named volume is the appropriate choice for this lab. When data must be placed on a specific filesystem on a Linux host, a bind mount can be used. For example:

```bash
mkdir -p ./nexus-data
sudo chown -R 200 ./nexus-data
```

Replace the `volumes` section in the service with:

```yaml
    volumes:
      - ./nexus-data:/nexus-data
```

The Nexus process in the official image runs as UID `200`, so the host directory must allow this user to write data. Change ownership only on the designated lab directory. Do not use `chmod -R 777` and do not run `chown` on shared directories.

On Docker Desktop for Windows/macOS, bind mount permissions and performance depend on Docker Desktop's filesystem sharing layer. If the goal is only to learn how to persist data across container lifecycles, continuing with a named volume is simpler and more reliable.

## 8. Update the Image and Clean Up the Lab

Before updating Nexus, create a backup and read the release notes and upgrade guide to determine the supported upgrade path. Update the tag in `.env`, then pull the new image and recreate the container:

```bash
docker compose pull
docker compose up -d
docker compose logs -f --tail=100 nexus
```

Do not automatically replace the version with `latest` and do not skip mandatory upgrade steps between version lines. Retain the pre-upgrade backup until you have verified login, repositories, components, and post-upgrade logs.

When finished with the lab, stop the project:

```bash
docker compose down
```

This command preserves the named volume so you can resume the lab later. If you want to completely delete the lab data, understand that the following command deletes the volume along with all configuration, accounts, repositories, and artifacts inside it:

```bash
docker compose down --volumes
```

Only run the volume deletion command when you are sure the lab data is no longer needed. Do not use this command as a routine cleanup step after every container stop.

## 9. Common Troubleshooting

| Symptom | What to check | Resolution |
|---|---|---|
| Port `8081` already in use | `docker compose ps`, check processes listening on the host port. | Stop the conflicting service or change the host port, e.g., `127.0.0.1:8082:8081`. |
| Container exits immediately after creation | `docker compose ps -a` and `docker compose logs nexus`. | Check Docker Desktop resources, disk space, image tag, CPU architecture, and volume permission errors. |
| UI not ready yet | `docker compose logs -f nexus`. | Wait for startup to complete; do not repeatedly restart while Nexus is initializing the database. |
| `Permission denied` on `/nexus-data` | Check volume type and bind mount ownership. | For Linux bind mounts, grant ownership to UID `200`; for named volumes, verify the volume mounts properly. |
| Repositories lost after creating a new container | `docker inspect nexus` and `docker volume inspect nexus-data`. | Verify the new container mounts the exact old named volume at `/nexus-data`. |
| `admin.password` not found | Check whether the wizard has already changed the password. | After changing the password, the file is deleted; use the new saved password. |
| License disappears after recreating the container | Check `INSTALL4J_ADD_VM_PARAMS` and `/nexus-data/javaprefs`. | Place Java preferences under the data volume and reinstall the license per Sonatype instructions. |
| Backup archive too small or missing repositories | Check when the container was stopped, mount source, and whether blob store/database reside outside `/nexus-data`. | Recreate a consistent backup; back up external database and storage separately if the architecture uses them. |

## 10. Extension Exercises and Completion Criteria

Try the following challenges once the basic lab is working:

1. Change the host port to `8082` while keeping container port `8081`; confirm the new URL is accessible.
2. Create an additional snapshot hosted repository and compare its Version Policy configuration with the release repository.
3. Deploy a test component, recreate the container, and verify the component is still downloadable.
4. Create a backup, initialize a separate restore named volume, and practice restoring in an isolated instance.
5. Stop and restart Docker Desktop; verify the container and named volume remain in the expected state.

The lab is complete when you can demonstrate that Nexus is running from a version-pinned image, `/nexus-data` is mounted to a named volume, you can sign in with your chosen admin password, the test repository persists after container recreation, and a data backup has been created successfully.

## References

- [Sonatype: Dockerized Nexus Repository 3](https://github.com/sonatype/docker-nexus3) — official image, port 8081, UID 200, `/nexus-data`, named volumes, and runtime parameters.
- [Sonatype: Container Deployment](https://help.sonatype.com/en/cloud-deployments.html) — official Docker image, Linux platform, and Alpine/UBI variants.
- [Sonatype: Install Self-Hosted Nexus Repository](https://help.sonatype.com/en/install-nexus-repository.html) — initial admin password, post-install checklist, and storing Java preferences/license on persistent storage.
- [Sonatype: Backup and Restore](https://help.sonatype.com/en/backup-and-restore.html) — principles for backing up the database and repository data.
- [Sonatype: Prepare a Backup](https://help.sonatype.com/en/prepare-a-backup.html) — backing up the blob store and database close to the same point in time.
- [Sonatype: Nexus Repository 3 Versions Status](https://help.sonatype.com/en/sonatype-nexus-repository-3-versions-status.html) — checking supported version lines before pinning or upgrading an image.
