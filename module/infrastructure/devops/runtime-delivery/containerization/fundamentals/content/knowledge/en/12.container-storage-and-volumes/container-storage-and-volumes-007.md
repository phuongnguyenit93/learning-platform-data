# Data Storage with Volumes, Bind Mounts, and tmpfs

## Image Data Is Obscured When Mounting onto a Path with Existing Contents

An image may already contain files and directories at paths such as `/app/config`, `/var/www/html`, or `/usr/share/nginx/html`. When starting a container and attaching a volume, bind mount, or tmpfs onto that exact path, the mount becomes the filesystem seen at the mount point. The original contents in the image underneath the mount still exist in the image layer, but processes inside the container cannot see them while the mount overlays the path.

This phenomenon is commonly described as *mount obscures existing data*. It does not mean the image data is deleted. When the container is recreated without attaching that mount, the original image contents reappear. Understanding this behavior avoids confusion when an application reports missing configuration files, libraries, web assets, or data directories after adding a volume.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners explore how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, as well as managing networking, storage, resources, security, and deployment lifecycles. Mount obscuration behavior is a key part of the container filesystem model: the image supplies initial contents, whereas a mount replaces the filesystem view at a path inside the container.

### 1. Why is data in the image obscured?

A container has a filesystem built from image layers and its own writable layer. When the container runs, the runtime sets up mounts inside the container's mount namespace. If another filesystem is mounted onto a directory that already has contents, processes see the contents of the mounted filesystem at that path.

For example, the image contains:

```text
/app/
├── server
├── config/
│   ├── default.yml
│   └── logging.yml
└── static/
    ├── index.html
    └── app.js
```

If you run:

```bash
docker run --rm \
  --mount type=bind,src=/srv/empty-config,dst=/app/config \
  my-company/app:1.0
```

and the host directory `/srv/empty-config` is empty, inside the container `/app/config` will show the empty host directory. The two files `default.yml` and `logging.yml` originally present in the image are obscured while the mount is active. `/app/server` and `/app/static` are unaffected because they lie outside the mount target.

Diagram:

```mermaid
flowchart TB
    subgraph Image[Image filesystem]
      I1[/app/server]
      I2[/app/config/default.yml]
      I3[/app/config/logging.yml]
      I4[/app/static/index.html]
    end
    subgraph Mount[Filesystem mounted onto /app/config]
      M1[Host directory or volume]
      M2[Existing contents of the mount]
    end
    M1 -->|Mount at /app/config| V[Container view]
    I1 --> V
    I4 --> V
    M2 --> V
    I2 -. obscured .-> V
    I3 -. obscured .-> V
```

The mount target is the boundary determining which contents are obscured. Mounting onto `/app/config` obscures contents beneath `/app/config`, but does not obscure `/app/server`. Mounting onto `/app` has a broader scope and can obscure the image's entire `server`, `config`, and `static`.

### 2. Obscured data is not deleted from the image

A mount creates a new filesystem view at the mount point. Image layer files still exist in the image; they are simply not resolved through the path overlaid by the mount.

Suppose the image has `/usr/share/nginx/html/index.html`. If an empty host directory is mounted onto `/usr/share/nginx/html`, Nginx sees an empty host directory and may return a 403/404 error or a blank page depending on configuration. If the mount is removed, the image's default contents reappear.

This differs from deleting a file with `rm` inside the container:

- **Mount obscures:** the underlying content still belongs to the image or original filesystem; changing the mount can make that content appear again.
- **Deleting a file in the writable layer:** the operation creates a change in the container filesystem, which may be represented by a whiteout in an overlay filesystem; the original image content is hidden by the layer mechanism.
- **Deleting a file on a bind mount:** the operation directly affects the file on the host, not just the container's writable layer.
- **Deleting a file in a volume:** the operation affects the volume data and may persist after the container is removed.

Therefore, before concluding a file is lost, determine whether the file resides in an image layer, writable layer, bind mount, or volume.

### 3. Distinguishing bind mounts, named volumes, and tmpfs when obscuring data

All three mount types can obscure existing contents at the mount target, but their data sources and lifecycles differ.

| Mount Type | Filesystem Source at Mount Target | Behavior Toward Underlying Image Contents | Data Lifecycle |
|---|---|---|---|
| Bind mount | A specific file/directory on the host | Obscures image contents at target; container sees host contents | Data resides on host and exists independently of the container |
| New, empty named volume | Volume directory managed by Docker | By default, Docker may copy existing contents at target into the volume before mounting | Volume data persists after container removal |
| Named volume with existing data | Existing volume contents | Volume contents overlay image contents at target | Volume data persists according to the volume's lifecycle |
| Anonymous volume | Auto-created Docker volume | Has initialization behavior from image similar to an empty volume unless copy is disabled | Exists independently; cleanup depends on management practices |
| tmpfs | Temporary filesystem in host memory | Obscures image contents at target while mounted | Contents are lost when mount/container ends |

Key point: bind mounts and tmpfs directly replace the view at the target with the mounted filesystem. With an empty Docker volume, Docker normally performs copy-up of existing contents at the target into the volume before use, unless disabled with `volume-nocopy`. Afterward, the volume is the source of contents seen at the target.

### 4. Bind mount: host directory obscures image directory

A bind mount attaches an actual path on the host into the container. If the host path is empty, it still obscures image contents at the target with an empty directory.

Example:

```bash
mkdir -p /srv/app-config

docker run --rm \
  --mount type=bind,src=/srv/app-config,dst=/app/config \
  my-company/app:1.0
```

If the image has `/app/config/default.yml`, the application will not see that file because `/srv/app-config` is empty. To have the application use configuration files from the host, place the required files into `/srv/app-config` before starting.

You can use short syntax:

```bash
docker run --rm \
  -v /srv/app-config:/app/config \
  my-company/app:1.0
```

On Linux, the bind mount source path generally must exist or be created according to the behavior of the syntax used. `--mount` typically returns an error if the source path does not exist; `-v` may create an empty source directory in some cases. Path behavior on Docker Desktop/Windows also depends on the environment. Create and inspect the host path before running to avoid accidentally mounting an empty directory.

Bind mounts are typically suitable when sharing source code during development, providing host-managed configuration files, or saving data to a designated host location. Do not bind mount an empty host directory over an application directory just to "add a volume" if that directory holds artifacts required to run in the image.

### 5. Empty named volumes can be initialized from image contents

Docker volumes have special initialization behavior. When mounting an empty volume onto a non-empty directory in an image, Docker by default copies the existing contents at that image path into the volume before attaching it. This mechanism is commonly called *copy-up* or volume population.

Example image with default data:

```dockerfile
FROM nginx:alpine
COPY ./site/ /usr/share/nginx/html/
```

Create a named volume and mount it:

```bash
docker volume create site-data

docker run -d \
  --name web \
  --mount type=volume,src=site-data,dst=/usr/share/nginx/html \
  nginx:alpine
```

If `site-data` is new and empty, Docker can by default initialize the volume from `/usr/share/nginx/html` in the image. Once the volume is initialized, the container sees the data in the volume. Subsequent runs continue using the existing volume data; new image contents at the same path do not automatically overwrite the volume.

This differs from an empty bind mount. A bind mount pointing to an empty host directory obscures image contents without automatically copying image data into the host directory.

You can disable copy-up for a volume using the `volume-nocopy` option:

```bash
docker run --rm \
  --mount type=volume,src=site-data,dst=/usr/share/nginx/html,volume-nocopy \
  nginx:alpine
```

In that case, Docker does not copy pre-existing image data into the empty volume; the empty volume obscures contents at the mount target. This option is useful when you want the volume to start empty or have the application initialize data itself, though you must understand that default image contents will not be visible through the mount point.

### 6. Named volumes with existing data obscure new image contents

Suppose image version 1 contains `/app/data/default.json`, and a volume was created from that image. Later, image version 2 updates the default file. When running the new image with the same volume, the volume still contains the old contents and continues obscuring the new file at the same path.

```bash
docker run -d \
  --name app-v1 \
  --mount type=volume,src=app-data,dst=/app/data \
  my-company/app:1.0
```

After updating the image:

```bash
docker rm -f app-v1

docker run -d \
  --name app-v2 \
  --mount type=volume,src=app-data,dst=/app/data \
  my-company/app:2.0
```

If the `app-data` volume already contains files from the previous run, application version 2 still sees that volume's data. Docker does not automatically merge new files in the image into a volume that already has data. This is a common reason operators update an image yet do not see new default files or configurations appear.

Do not delete the volume right away to "get the new files" if the volume holds user or production data. Identify which data is persistent, back it up, and perform a controlled migration/copy.

### 7. tmpfs also obscures image contents at the mount target

A tmpfs mount creates a temporary filesystem in host memory and attaches it to the container. When mounting tmpfs over an existing directory in the image, processes see the tmpfs filesystem instead of the underlying contents. Data written to tmpfs is not stored in the writable layer or a persistent volume in the normal way and will be lost when the container/mount ends.

Example:

```bash
docker run -d \
  --name app \
  --tmpfs /app/cache:rw,noexec,nosuid,size=64m \
  my-company/app:1.0
```

If the image already had files at `/app/cache`, they are obscured while tmpfs is mounted. This is usually desirable for caches or temporary data, but unsuitable if the application needs to read default files packaged in that exact directory.

You can use `--mount` with tmpfs:

```bash
docker run -d \
  --mount type=tmpfs,dst=/run/app-cache,tmpfs-size=67108864,tmpfs-mode=1770 \
  my-company/app:1.0
```

tmpfs is often suitable for temporary files, sockets, or sensitive data that should avoid being written to persistent storage, though contents can still be accessed by privileged processes inside the container and may be affected by swap depending on host configuration. Do not treat tmpfs as a secret manager or an absolute security boundary.

### 8. The broader the mount target, the more data is obscured

Mounting onto a parent directory can obscure the entire image directory tree beneath it. Example:

```bash
# Mount onto config directory: obscures only /app/config
docker run --rm \
  -v /srv/config:/app/config \
  my-company/app:1.0

# Mount onto /app: obscures server, config, and static in the image
docker run --rm \
  -v /srv/app:/app \
  my-company/app:1.0
```

If `/srv/app` contains only a single `config.yml` file, mounting it onto `/app` can cause `/app/server` or `/app/static` from the image to vanish from the container's view. The application may report missing executables or assets even though the files exist in the image.

Mount onto the most specific subdirectory possible, such as `/app/config/production.yml` if you only need to replace one configuration file and file mounting is properly controlled. When mounting a file over an existing file in the image, that image file is also obscured by the mounted file. Verify the exact source and target, especially when the target is a parent directory containing executables.

### 9. Nested mounts and obscuration scope

A container can have multiple mounts at nested paths. A mount at a child path can sit inside a mount at a parent path, creating multiple layers of filesystem views. For example, mounting a volume at `/app` and then mounting tmpfs at `/app/cache`:

```bash
docker run -d \
  --name app \
  --mount type=volume,src=app-root,dst=/app \
  --mount type=tmpfs,dst=/app/cache \
  my-company/app:1.0
```

In this case, `/app` is served from the `app-root` volume; `/app/cache` specifically is overlaid by the tmpfs mount. `cache` contents in the volume remain beneath the tmpfs mount, but are not visible through that path. When the tmpfs is unmounted along with the container, the contents in the volume can reappear.

Mount ordering and validity are checked by the runtime. When configuring nested mounts, inspect `docker inspect` to confirm actual mounts and avoid having a parent mount obscure a target expected by the application.

### 10. Inspecting actual mounts inside a container

You can inspect the mounts Docker has applied:

```bash
docker inspect \
  --format '{{json .Mounts}}' \
  app
```

The `.Mounts` field shows type, source, destination, read/write, and related details. This is a quick way to identify which directories are overlaid by volumes or bind mounts.

Inside a Linux container, you can inspect the mount table:

```bash
docker exec app sh -c 'cat /proc/self/mountinfo'
```

If the image includes `findmnt`, you can use:

```bash
docker exec app findmnt /app/config
```

Minimal images may lack a shell or `findmnt`. In that case, use `docker inspect` from the host or run a diagnostic container in an appropriate environment. There is no need to add debugging tools into production images solely to inspect mounts.

### 11. How to diagnose "disappearing" files after adding a mount

When files that originally existed in the image are no longer visible, check in sequence:

1. Determine whether the file path in the image and the mount target match or have a parent/child relationship.
2. Use `docker inspect` to see whether the container has a mount at that path.
3. Identify the mount type: bind, volume, or tmpfs.
4. Check what contents exist in the source path/volume.
5. Determine whether the volume is new/empty or already has data from a previous run.
6. If it is an empty volume, check for copy-up from the image or the `volume-nocopy` option.
7. If it is a bind mount, check whether an empty host directory was created or the path points to the wrong location.
8. If it is tmpfs, determine whether the application expects image files inside the mount target.
9. Check whether parent and child mounts obscure each other.
10. Try running the same image without mounts in a separate test container to confirm the files still exist in the image.

Example verifying the image without mounts:

```bash
docker run --rm \
  --entrypoint sh \
  my-company/app:1.0 \
  -c 'ls -la /app/config'
```

If files appear when running without mounts but vanish when adding a bind mount, the cause lies in the mount view. If files do not appear even without mounts, check image contents/tag or build paths.

### 12. Recovering obscured contents without deleting data

Do not immediately delete a volume or host directory when encountering obscured file errors. A safer workflow:

1. Stop new writes if there is a risk the application is corrupting data.
2. Record the container name, image digest, mount source, and mount destination.
3. Back up the volume or bind source before making changes.
4. Run a test container from the same image without attaching mounts to inspect original contents.
5. If default files are needed, copy them into the volume/host directory via a controlled migration step.
6. Restart the application and verify ownership, permissions, contents, and logs.

Example backing up a named volume using a temporary container (assuming the `busybox` image is available or already pulled):

```bash
docker run --rm \
  --mount type=volume,src=app-data,dst=/data,readonly \
  --mount type=bind,src=/srv/backup,dst=/backup \
  busybox \
  tar -czf /backup/app-data-backup.tgz -C /data .
```

After backing up, you can create a temporary container without mounts to extract default files from the image:

```bash
docker create --name app-image-inspect my-company/app:1.0
docker cp app-image-inspect:/app/config/default.yml /srv/recovered/default.yml
docker rm app-image-inspect
```

`docker create` creates a container without starting a process; `docker cp` can copy files from the container filesystem. If a container is created with mounts, the path could still be obscured, so the temporary container in this example declares no mounts. Do not overwrite a production volume before comparing and confirming the files to recover.

### 13. Updating default contents in a volume across image versions

When a new image has new default files while a named volume already exists, Docker does not automatically merge new data into the volume. The application or deployment workflow must manage data migration.

Some strategies:

- **Keep volume data independent:** store only user data or configuration that must persist; do not mount a volume over a directory containing all application assets.
- **Mount onto a dedicated subdirectory:** e.g., `/app/data` instead of `/app`, so code and image assets are not obscured.
- **Versioned migrations:** when schemas or default files change, run idempotent migrations with backups and logs.
- **Init container/job:** copy or normalize data from the image into the volume by version, checking for existing files.
- **Separate read-only defaults and writable state:** keep default configuration from the image in one path, mount override data at another path, and let the application merge them.

Example directory layout:

```text
/app/
├── bin/                 # executables from image
├── defaults/            # read-only default configs from image
├── config/              # mounted config if needed
└── data/                # volume holding persistent data
```

This design reduces the risk of mounting a volume over the entire application directory. The application can read defaults from `/app/defaults`, accept overrides from `/app/config`, and write data to `/app/data`.

### 14. Read-only mounts still obscure image contents

Read-only only controls whether writes are permitted to the mounted filesystem; it does not change the obscuration rule. Example:

```bash
docker run --rm \
  --mount type=bind,src=/srv/config,dst=/app/config,readonly \
  my-company/app:1.0
```

The container sees the contents of `/srv/config` at `/app/config`, and cannot write into that mount. The original image files at `/app/config` remain obscured. `readonly` does not make Docker merge the two directory trees, nor does it cause image files to act as a fallback if the source is empty.

Read-only mounts are suitable for configuration or reference data that does not need to change inside the container. If the application needs to write files, mount a separate writable directory instead of opening write permissions across the entire config or application directory.

### 15. Docker Compose: bind mounts and volume targets

Compose declares mounts in a service's `volumes` field. Bind mount example:

```yaml
services:
  api:
    image: my-company/api:1.0
    volumes:
      - type: bind
        source: ./config
        target: /app/config
        read_only: true
```

If `./config` on the host is empty, it obscures existing files in `/app/config` of the image. Compose does not automatically copy files from the image into a bind source.

Named volume example:

```yaml
services:
  api:
    image: my-company/api:1.0
    volumes:
      - app-data:/app/data

volumes:
  app-data: {}
```

If the `app-data` volume is new and empty, Docker can initialize contents from `/app/data` in the image under default volume copy-up behavior. If the volume already has data, that data is seen at `/app/data` and obscures image contents at the target.

With long syntax, you can control copy-up via `volume.nocopy` if the Compose implementation/version supports it:

```yaml
services:
  api:
    image: my-company/api:1.0
    volumes:
      - type: volume
        source: empty-data
        target: /app/data
        volume:
          nocopy: true

volumes:
  empty-data: {}
```

Check your Compose version and schema support for `nocopy` before using it in a pipeline. Unsupported configuration may be rejected or fail to deliver the intended behavior.

### 16. Common errors

| Symptom | Common Cause | Resolution |
|---|---|---|
| Config files in image vanish after mounting | Bind mount or volume overlays directory containing config | Check `.Mounts`, mount target, and source content |
| Web server returns blank page after bind mount | Empty host directory obscures static assets in image | Copy assets into host directory or mount the exact subdirectory |
| Volume has default files the first time, but does not update next time | Volume was already initialized and retains old data | Use versioned migrations; do not expect copy-up to run again |
| Empty bind mount does not receive files from image | Bind mounts do not perform copy-up | Prepare host contents or use a named volume if appropriate |
| Application cannot write to mount | Read-only mount or mismatched permissions/UID | Check `RW`, owner, mode, and container user |
| Files vanish after container stops | Files were written to tmpfs or the container's writable layer | Use volumes/bind mounts for data needing persistence |
| Executable not found | Mounting onto parent directory like `/app` obscures executable | Narrow the mount target or move executable outside the target |
| Unclear which source is providing a file | Multiple nested mounts exist | Check `docker inspect .Mounts` and `/proc/self/mountinfo` |
| Removing volume causes data loss | Confused volume with regenerable image contents | Back up and verify before any volume removal operation |

### 17. Checklist before mounting onto a directory with existing data

- [ ] Identify existing image files/directories at the mount target.
- [ ] Choose the narrowest possible target; avoid mounting onto the application root directory.
- [ ] Determine whether the mount type is bind, named volume, anonymous volume, or tmpfs.
- [ ] Verify the source path exists and has appropriate contents.
- [ ] For named volumes, determine whether the volume is new/empty or already contains data.
- [ ] Understand default volume copy-up and the `volume-nocopy` option.
- [ ] Identify data that must survive container recreation and choose an appropriate volume/bind.
- [ ] Check read/write permissions, UID/GID, and read-only mode.
- [ ] Check `docker inspect` to confirm actual mounts.
- [ ] Back up data before migrating, changing sources, or deleting volumes.
- [ ] Test the image without mounts and with mounts to compare filesystem views.

Mounting onto a path that already has contents replaces the filesystem view at that path with the contents of the mounted filesystem. Original data in the image remains intact but is obscured while the mount is active. Empty bind mounts and tmpfs do not automatically copy image data; new/empty named volumes can be initialized by Docker from image contents, while volumes with existing data continue obscuring new image contents. By choosing narrow mount targets, understanding copy-up, and backing up before making changes, operators can manage container data without accidentally causing the application to lose essential files.
