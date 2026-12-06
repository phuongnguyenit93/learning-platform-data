# Cleaning Up the Practice Environment While Preserving Data You Want to Keep

After running a multi-container application with Docker Compose, learners often want to return their machine to a tidy state before starting the next lesson. However, **cleaning up containers/networks and deleting data are different actions**. An overly broad deletion command can wipe databases, uploaded files, or test artifacts that you still need.

This lesson belongs to the **First Compose App** chapter in the **DEVOPS_DOCKER_COMPOSE** module. We will practice a reproducible application lifecycle: bring up a stack, write data to a volume, tear down the stack, bring it back up, and verify the data remains; then inventory, back up, and remove resources only after clearly confirming they are disposable. These principles also apply when Compose manages services, networks, volumes, environment variables, secrets, healthchecks, and dependencies in development or integration testing environments.

## 1. Identifying What to Clean Up and What to Keep

Compose manages resources by **project**. A project typically takes the directory name, or can be defined via `name:` in the Compose file, the `COMPOSE_PROJECT_NAME` variable, or the `-p` flag; these options have different precedence levels. Therefore, before any destructive command, you must know **which Docker context, which project, and which Compose file** you are operating on.

| Resource | Role | What Happens on Normal `docker compose down` | Data Notes |
| --- | --- | --- | --- |
| Service container | Runs application processes, APIs, databases, workers, etc. | Stopped and removed | Files living only in the container's writable layer are lost with the container. |
| Compose-created network | Connects services inside the project | Removed if belonging to the project | Networks declared `external: true` are not removed by `down`. |
| Compose-managed named volume | Stores databases, persisted caches, or application files | **Preserved** by default | Can be deleted if `down --volumes` is used. |
| Anonymous volume | Storage area without a user-defined stable name | Not removed by default `down` | On subsequent `up`, the old volume is usually **not automatically reattached**, as it lacks a stable name in configuration. |
| Bind mount (`./data:/data`) | Mounts a host directory/file into the container | Data on the host remains | `down --volumes` does not delete this host directory; the user manages its lifecycle manually. |
| Image | Template for creating containers | Preserved | Only removed via image-removal flags or appropriate image cleanup commands. |
| Compose file, `.env`, host secret files | Stack configuration and sensitive info | Not removed | Do not include secrets in public backups/logs. |

Distinguish two commonly confused data locations further:

- **Container writable layer** is data living inside a container's filesystem outside any mounts. When the container is removed, this data is lost too. Do not store data requiring persistence here alone.
- **Volume/bind mount** decouples data lifecycles from containers. Named volumes fit when Docker manages storage location; bind mounts fit when you need direct visibility of files on the host. Both still need separate backup policies if the data has value.

`docker compose down` is usually the right choice to **clean up the runtime environment while keeping named volumes**. Still, simply keeping volumes does not guarantee data safety: you must know which volumes are used, where data lives, and have copies available when recovery is needed.

## 2. Choosing the Right Cleanup Level

These commands have different scopes:

| Command | Primary Effect | When to Use |
| --- | --- | --- |
| `docker compose stop` | Stops containers, **does not remove** them | Pausing practice and wanting a quick `start` later. |
| `docker compose start` | Starts already existing containers | Resuming a stack that was `stop`ped. |
| `docker compose down` | Stops/removes project-created containers and networks; keeps named volumes and images | Wrapping up a practice session while wanting to `up` again with old data. |
| `docker compose down --remove-orphans` | Like `down`, plus removes containers in the same project no longer defined in the current Compose file | Already verified old services are no longer needed. |
| `docker compose down --volumes` or `down -v` | Like `down`, and also removes named volumes declared in `volumes:` and anonymous volumes attached to containers | **Only use when you have confirmed data in these volumes is allowed to be deleted.** |
| `docker compose down --rmi local` / `--rmi all` | Requests removal of images within the flag's scope (may fail if in use) | When reclaiming image disk space after assessing impact on other stacks. |
| `docker compose rm` | Removes stopped service containers | When removing individual containers or specific services instead of tearing down the whole project. |

`docker compose down` does not automatically remove volumes declared `external: true`. Likewise, Compose does not delete host bind-mount directories even with `down -v`. On the other hand, if you run `down` then `up`, old anonymous volumes may keep occupying disk space without being reconnected; long-lived data should be placed in named volumes or explicit bind mounts.

**Avoid running global commands like `docker system prune --volumes` or `docker volume prune` just to clean up one Compose exercise.** They act outside the project scope; unreferenced volumes might hold data you need to keep. Data-deletion choices must follow an inventory and have an explicit purpose.

## 3. Hands-On Practice: Tear Down and Rebuild Without Losing Data

The example below uses an Alpine service that logs a timestamp to a named volume on every startup. Because `name: cleanup-lab` is set, the Compose-created volume name is normally `cleanup-lab_lab_data`, unless the operator overrides the project name or sets a custom volume `name`.

Create a **new, isolated practice directory** and save the following as `compose.yaml`:

```yaml
name: cleanup-lab

services:
  memo:
    image: alpine:3.20
    command:
      - sh
      - -c
      - "date -u +%FT%TZ >> /data/visits.log; sleep 3600"
    volumes:
      - lab_data:/data

volumes:
  lab_data:
```

### Step 1 — Identify the Right Project and Bring Up the Stack

From the directory containing `compose.yaml`:

```bash
docker context show
docker compose config --quiet
docker compose config --services
docker compose config --volumes
docker compose up -d
docker compose ps
docker compose exec -T memo cat /data/visits.log
```

`config --quiet` validates configuration without printing all interpolated variable values. `exec -T` disables TTY allocation so the command works in terminals or scripts. On the first run, `visits.log` usually contains one UTC timestamp line. The Alpine image may need to be pulled over the network if not already present locally.

Confirm the named volume exists:

```bash
docker volume ls --filter label=com.docker.compose.project=cleanup-lab
docker volume inspect cleanup-lab_lab_data
```

A volume carrying the Compose project label helps identify ownership, but in real stacks you must read the `volumes:` configuration and container mount details before concluding which volume holds critical data. Do not assume every volume follows the default naming convention; an explicit `name:` or `external: true` changes the actual name.

### Step 2 — Clean Up Containers/Network, Keep the Volume

```bash
docker compose down
docker compose ps -a
docker volume inspect cleanup-lab_lab_data
```

Expected: the `memo` container is gone; the project's network was cleaned up; `docker volume inspect` still finds `cleanup-lab_lab_data`. If you only want to pause while preserving the container itself, you could use `docker compose stop` and later `docker compose start` instead of `down`.

### Step 3 — Rebuild and Verify Old Data

```bash
docker compose up -d
docker compose exec -T memo cat /data/visits.log
```

Expected: `visits.log` has **at least two lines**, containing the line from the previous run and the line just written when the new container started. That proves the named volume survived `down` and was reattached using the same project name and configuration.

If you only see one line, check the project name, volume name, and actual mounts. For example, running `docker compose -p project-khac up -d` creates a different resource scope than `name: cleanup-lab`, so the app would write to a brand-new volume. Also verify the service is not configured to delete/overwrite the file on every startup.

Tear down the stack after verification to prepare for backup:

```bash
docker compose down
docker volume inspect cleanup-lab_lab_data
```

At this point the practice environment is cleanly torn down and **sample data remains inside the named volume**. You can stop here if your goal is simply preserving data for the next study session.

## 4. Workflow for Cleaning Environments with Real Data

Before operating on a stack with databases, message brokers, uploaded files, logs, or secrets, follow this sequence:

1. **Lock down the scope**: note the Docker context, project name, Compose directory, and any `-f` or `-p` flags used when creating the stack. Run administrative commands with that exact set of Compose files and project name.
2. **Inventory resources**: inspect active containers, networks, volumes, and bind mounts; cross-check with services in the configuration. Classify data into regenerable data, data to preserve, and uncertain data.
3. **Stop writes or create a consistent copy**: stop services writing data before file-level backups, or use application-supported logical backups / consistent snapshots.
4. **Back up and test restore**: store copies separately from the source volume; verify contents and test extracting/restoring in an independent environment.
5. **Clean within scope**: prefer `docker compose down`. Remove volumes, bind mounts, or images only after each resource is verified to be no longer needed.
6. **Verify after cleanup**: confirm target containers/networks are gone while volumes or directories meant to be kept remain accessible.

Useful inventory commands, run from the right project directory:

```bash
docker context show
docker compose ps -a
docker compose config --services
docker compose config --volumes
docker volume ls
docker system df
```

Note: printing full `docker compose config` output can expose interpolated environment values to the screen/logs; when only checking syntax, use `--quiet`. Which mount holds actual data also depends on each service's configuration. To view mounts of a running container, use `docker inspect` on the exact container ID after confirming it belongs to the project; avoid sharing full inspect output because it can contain sensitive config and environment variables.

### Data Types Requiring Special Handling

- **Database named volumes:** normally kept across `down`; for PostgreSQL/MySQL and similar DBMSs, logical backups using proper tools or consistent snapshots are usually safer than archiving the data directory while the database is writing. Backups must be restore-tested.
- **Bind mounts:** data consists of files/directories on the host, such as `./uploads:/app/uploads`. Compose does not delete them automatically. Check actual paths, ownership, size, and retention policies before deleting manually.
- **Anonymous volumes:** risk being orphaned and hard to reconnect when containers are recreated. If data matters, move it to named volumes or plan backups/migrations.
- **Secrets, `.env`, and credential configs:** normally remain on the host after tearing down the stack. Retain only per policy; protect backups, avoid leaking env vars in logs, and do not commit secrets to Git.
- **Images/caches/logs:** usually reproducible or prunable by policy, though images needed for offline runs and logs needed for incident investigation must be identified beforehand.

## 5. Backing Up the Practice Lab's Named Volume

This section uses **Bash on Linux, macOS, or WSL2**; `"$PWD/backups"` is a path in that shell. On native Windows PowerShell, use a bind-mount path suitable for your Docker Desktop environment; the `docker compose` commands earlier are shell-independent.

In the lab, the container was stopped and removed via `docker compose down`, so no process is writing to the volume. Create a backup directory on the host:

```bash
mkdir -p backups
docker volume inspect cleanup-lab_lab_data
```

**Proceed only if `volume inspect` confirms the exact volume to back up exists.** When using `docker run -v`/`--mount type=volume`, Docker automatically creates a named volume if the given name does not exist, tricking users into thinking they backed up the right source when they actually created an empty volume.

Archive the entire contents of the volume into `backups/lab-data.tgz`:

```bash
docker run --rm \
  --mount type=volume,src=cleanup-lab_lab_data,dst=/source,readonly \
  --mount "type=bind,src=$PWD/backups,dst=/backup" \
  alpine:3.20 \
  sh -c 'cd /source && tar -czf /backup/lab-data.tgz .'

tar -tzf backups/lab-data.tgz
```

Expected archive listing includes `./visits.log`. The backup file sits in `backups/` on the host, **not inside the volume** being backed up. For an active database, ensure a consistent backup by halting writes or using dedicated database backup tools; archiving files while a service is actively writing can yield an unrecoverable backup.

### Test Restoring into Another Volume

To protect the source data, do not extract over `cleanup-lab_lab_data`. Test restoring into a new volume:

```bash
docker volume create cleanup-lab_restore_test

docker run --rm \
  --mount type=volume,src=cleanup-lab_restore_test,dst=/restore \
  --mount "type=bind,src=$PWD/backups,dst=/backup,readonly" \
  alpine:3.20 \
  sh -c 'cd /restore && tar -xzf /backup/lab-data.tgz && cat /restore/visits.log'
```

Expected: you can read back the saved timestamp lines. Real data requires deeper verification, such as booting the application or checking database records after restore. Backups may contain secrets or personal data; store them in repositories with proper access control and retention/deletion policies.

When you no longer need the **restore-test** volume and are certain no container uses it, you can delete just that volume:

```bash
docker volume rm cleanup-lab_restore_test
```

Apply that command only to the test volume `cleanup-lab_restore_test`; keep `cleanup-lab_lab_data` if you still want to continue learning with the old data.

## 6. When Is It Safe to Delete Project Volumes?

Suppose after a while you want to reset the lab to a completely clean state, including data. The decision to delete must rest on **three confirmations**: you are in the right project; data in the project's volumes is disposable; and any needed backups have been created and verified.

The following command **is destructive to data**—run it only on the sample lab that you have verified and truly intend to wipe:

```bash
# ONLY FOR LABS WHERE DATA DELETION IS PERMITTED
docker compose down --volumes
```

With the example configuration, this command removes the `cleanup-lab_lab_data` named volume. Do not run it on a real project just because you want to clean up containers. After removing, verify with:

```bash
docker volume inspect cleanup-lab_lab_data
```

Now `inspect` must report that the volume cannot be found, **assuming** nothing recreated the volume after deletion. To start the lab fresh, `docker compose up -d` creates a new empty volume and the log file contains only data from the new run. If you ever need old data back, follow a controlled restore procedure from a verified backup instead of assuming `up` can recover deleted files.

Do not confuse `down --volumes` with `docker volume prune`:

- `down --volumes` operates on the selected project, deleting named volumes declared in the Compose file and anonymous volumes attached to project containers; external volumes are not removed by Compose.
- `docker volume prune` deletes unused volumes according to the command's scope/flags; this is a daemon-wide operation, not limited to your practice project. Depending on version and flags, its scope over named volumes can differ, so check the documentation for your version before running it.

## 7. Scenarios Prone to Data Loss or Incomplete Cleanup

| Scenario | Why It Happens | How to Handle |
| --- | --- | --- |
| `down` then `up`, yet data vanished | Data lived in container writable layer, an anonymous volume, or project/volume name changed | Check mounts and project; use stable named volumes/bind mounts. |
| Volume still exists after `down` | Default behavior keeps named/anonymous volumes | Keep if data is needed; delete only after classifying and backing up. |
| Used `down -v` and lost the entire database | The database's named volume was deleted | Restore from an independent backup; without a backup, recovery is not guaranteed. |
| App still has files in `./data` after `down -v` | This is a host bind mount | Clean up manually at the verified path if the data is allowed to be deleted. |
| `down` did not clean all containers | May be containers from another project, orphan services, or created outside Compose | Check project labels and origins; use `--remove-orphans` only after verifying scope. |
| Deleting volume reports `volume is in use` | A container still references the volume | Use `docker ps -a --filter volume=<volume-name>` to locate containers, verify, and handle one by one; do not force blindly. |
| Backed up, but extraction lacks expected files | Wrong volume chosen, wrong archive location, or backup ran mid-write | Run `docker volume inspect` before backup, check archive contents, and test restore into a new volume. |
| Accidentally cleaned a different environment | Context, `-p`, `-f`, or `COMPOSE_PROJECT_NAME` differed from expected | Halt deletion commands; re-verify daemon and project before acting. |

## 8. Before and After Practice Checklist

**Before cleanup:**

- [ ] `docker context show` points to the right Docker daemon.
- [ ] Confirmed project name, Compose file, and running services.
- [ ] Distinguished data in named volumes, anonymous volumes, bind mounts, and container writable layers.
- [ ] Identified data to keep: databases, uploads, coursework, test reports, logs, or related secrets.
- [ ] For important data, created a consistent backup **and verified restore capability**.

**After cleanup:**

- [ ] `docker compose ps -a` shows project containers cleaned up as intended.
- [ ] Unnecessary containers/networks were removed using commands scoped to the project.
- [ ] Named volumes and bind-mount directories meant to be kept still exist and are accessible.
- [ ] Did not run global prune commands or `down -v` without authorization to delete data.
- [ ] Can run `docker compose up -d` again and verify old data from preserved volumes.

**Self-check:** If you only want to pause containers until tomorrow, do you choose `stop` or `down -v`? If you want to tear down the stack, freeing containers/networks while preserving the database in a named volume, which command do you choose? If a file sits inside a bind-mounted `./uploads` directory, does `down --volumes` delete that file? The answers are **`docker compose stop`**, **`docker compose down`**, and **no**, respectively.

Safe Compose environment cleanup always starts with classifying data and pinning down project scope. Once you can explain accurately what will disappear and what will remain, you can rebuild multi-container stacks for your next practice session while keeping valuable data safe.
