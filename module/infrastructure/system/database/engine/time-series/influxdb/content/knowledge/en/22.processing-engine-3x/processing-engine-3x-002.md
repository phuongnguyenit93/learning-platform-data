# Configuring the Plugin Directory and Execution Environment

> **Chapter:** Processing Engine (3.x)  
> **Scope:** Configuring where InfluxDB 3 finds Python plugins, how to enable the Processing Engine, how to persist the plugin directory in Docker/systemd/binary deployments, and how to select a Python virtual environment and install dependencies. This lesson focuses on InfluxDB 3 Core and Enterprise; Enterprise-only settings are marked separately.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain why the Processing Engine needs a plugin directory and how to configure it.
2. Distinguish default plugin paths across Docker, DEB/RPM, and binary/source deployments.
3. Enable or disable the Processing Engine properly using CLI flags or environment variables.
4. Understand the precedence order among CLI options, environment variables, and systemd package TOML configuration.
5. Organize the plugin directory for single-file or multi-file plugins.
6. Mount a persistent plugin directory in Docker and grant write permissions to the container user.
7. Distinguish the plugin directory from the Python runtime and virtual environment.
8. Use the Python bundled with InfluxDB 3 when creating a custom virtual environment.
9. Configure the plugin repository, package installation, and dependency control options.
10. Recognize Core/Enterprise configuration differences and important changes from InfluxDB 3.10/3.11/3.12.

## 2. The Processing Engine Runs Inside the InfluxDB 3 Server

The Processing Engine is a Python virtual machine embedded within the InfluxDB 3 process. The server loads plugin code from the filesystem and invokes it when the corresponding trigger fires. Consequently, the plugin execution environment is tied to the server process/node itself, not a standalone Python service manually installed by the operator.

Configuration components to distinguish:

| Component | Purpose | Configured by |
|---|---|---|
| Plugin directory | Location storing Python plugin code and test files | `--plugin-dir` / `INFLUXDB3_PLUGIN_DIR` |
| Plugin repository | Base URL for fetching plugins referenced with the `gh:` prefix | `--plugin-repo` / `INFLUXDB3_PLUGIN_REPO` |
| Python virtual environment | Location holding Python packages used by the plugin runtime | `--virtual-env-location` / `VIRTUAL_ENV` |
| Package installation policy | Controls whether the server allows installing dependencies via API/CLI | Package manager options and Enterprise policies |
| Plugin package allowlist | Restricts packages/versions allowed to be installed in Enterprise | `--plugin-package-allowlist` |

Do not conflate the plugin directory, Python interpreter, and virtual environment into a single concept:

- The plugin directory stores source code and the plugin folder structure.
- The Python interpreter is the runtime packaged with the InfluxDB 3 installation.
- The virtual environment contains the Python packages imported by plugins at runtime.

## 3. Enabling the Processing Engine with a Plugin Directory

The Processing Engine is activated when the server is configured with `--plugin-dir` or the `INFLUXDB3_PLUGIN_DIR` environment variable. Without this configuration, the Python environment and PyO3 bindings are not initialized; plugin-related APIs/CLIs return an error indicating no plugin directory is configured.

### 3.1. Configuring via CLI

Example running InfluxDB 3 Core with a dedicated plugin directory:

~~~bash
influxdb3 serve \
  --node-id node0 \
  --object-store file \
  --data-dir ~/.influxdb3/data \
  --plugin-dir ~/.influxdb3/plugins
~~~

`--plugin-dir` accepts a path local to the server. The path can be absolute or relative to the working directory of the `influxdb3` process. For systemd, Docker, or Kubernetes, use an absolute path so results do not vary with different working directories.

### 3.2. Configuring via Environment Variable

Instead of the CLI option, you can set:

~~~bash
export INFLUXDB3_PLUGIN_DIR="$HOME/.influxdb3/plugins"
influxdb3 serve \
  --node-id node0 \
  --object-store file \
  --data-dir "$HOME/.influxdb3/data"
~~~

Both approaches configure the plugin directory. If both the environment variable and the CLI option are set, the CLI option takes precedence.

### 3.3. Defaults by Installation Type

Current InfluxDB 3 Core and Enterprise documentation specifies:

| Deployment method | Default Processing Engine state | Plugin directory |
|---|---|---|
| Official Docker image | Enabled | `INFLUXDB3_PLUGIN_DIR=/plugins` |
| DEB/RPM packages | Enabled | `/var/lib/influxdb3/plugins` |
| Binary/tar archive or source build | Disabled | `plugin-dir` not configured |

Therefore, do not assume every installation enables the Processing Engine automatically. For binary/source deployments, explicitly pass `--plugin-dir` or `INFLUXDB3_PLUGIN_DIR`.

### 3.4. Disabling the Processing Engine

To disable the Processing Engine, remove the plugin directory configuration:

- Docker: unset `INFLUXDB3_PLUGIN_DIR` in the entrypoint or use the image's variable-unsetting mechanism.
- DEB/RPM: comment out or delete `plugin-dir` in the systemd package configuration file and restart the service.
- Binary/source: omit `--plugin-dir` and do not set `INFLUXDB3_PLUGIN_DIR`.

**Setting an empty value does not mean disabled.** `plugin-dir=""` or `INFLUXDB3_PLUGIN_DIR=""` does not disable the Processing Engine. You must remove the configuration line or unset the variable.

When the Engine is disabled, the Python environment and PyO3 bindings are not initialized; plugin operations return a “No plugin directory configured” error. The server continues serving other database features with lower resource usage.

## 4. Choosing and Organizing the Plugin Directory

The plugin directory is a local directory on the node running the Processing Engine. Plugin code must reside inside this directory or its subdirectories.

### 4.1. Single-File Plugins

Simple layout example:

~~~text
/var/lib/influxdb3/plugins/
├── temperature_alert.py
├── system_metrics.py
└── tests/
    └── test_temperature_alert.py
~~~

Each Python file can serve as an entry point for a plugin matching its trigger interface. Filenames and relative paths must remain consistent with the managed plugin/trigger configuration.

### 4.2. Multi-File Plugins

InfluxDB 3 supports multi-file plugin structures. Each plugin directory requires `__init__.py` as the entry point; helper modules reside inside the same directory:

~~~text
/var/lib/influxdb3/plugins/
├── sensor_pipeline/
│   ├── __init__.py
│   ├── transforms.py
│   ├── validation.py
│   └── constants.py
└── tests/
    └── test_sensor_pipeline.py
~~~

In this structure, `__init__.py` holds the trigger-compatible entry point function; the remaining files provide processing helpers and shared configuration. Do not place helper packages outside the plugin directory if the plugin runtime cannot import them.

### 4.3. Plugin Paths Are Relative to the Plugin Directory

When creating a trigger referencing a local plugin, the path is typically a relative filename or directory name:

~~~text
temperature_alert.py
sensor_pipeline
~~~

The server searches for these paths inside the configured plugin directory. Do not supply arbitrary external paths as if the plugin directory were merely a working directory.

In Enterprise, plugin path validation blocks path traversal such as `../`, absolute paths, and symlinks escaping the plugin directory. Accordingly, treat the plugin directory as the storage boundary for executable code and keep helper files inside that boundary.

### 4.4. Separating Plugin Code and Database Data

Separate the plugin directory from the data directory:

~~~text
/var/lib/influxdb3/
├── data/
└── plugins/
    ├── .venv/
    ├── temperature_alert.py
    └── sensor_pipeline/
        └── __init__.py
~~~

`data/` stores data and metadata according to the local object store configuration; `plugins/` stores plugin code and the virtual environment. Keeping them separate enables independent backups, permissions, code deployment, and dependency management.

## 5. Docker Configuration: Mounting a Persistent Plugin Directory

The official Docker image sets `INFLUXDB3_PLUGIN_DIR=/plugins` by default. If the container is deleted and the plugin directory exists only in the container's writable layer, plugin code and the virtual environment will be lost with the container. Mount a host directory or volume to the exact path used by the server.

### 5.1. Docker Example with Dedicated Paths

The example below uses separate host directories for data and plugins, then mounts them into the container:

~~~bash
mkdir -p "$HOME/.influxdb3/core/data" \
  "$HOME/.influxdb3/core/plugins"

# Official images run as UID:GID 1500:1500.
# Prepare write access before starting the server.
docker run --rm --user root \
  --volume "$HOME/.influxdb3/core:/var/lib/influxdb3" \
  --entrypoint chown influxdb:3-core \
  1500:1500 /var/lib/influxdb3/data /var/lib/influxdb3/plugins

docker run --interactive --tty \
  --name influxdb3-core \
  --publish 127.0.0.1:8181:8181 \
  --volume "$HOME/.influxdb3/core/data:/var/lib/influxdb3/data" \
  --volume "$HOME/.influxdb3/core/plugins:/var/lib/influxdb3/plugins" \
  influxdb:3-core influxdb3 serve \
  --node-id node0 \
  --object-store file \
  --data-dir /var/lib/influxdb3/data \
  --plugin-dir /var/lib/influxdb3/plugins
~~~

In this example:

- The host directory `~/.influxdb3/core/plugins` is mounted to `/var/lib/influxdb3/plugins`.
- The CLI option explicitly specifies the plugin directory inside the container.
- Write access is granted to UID/GID `1500:1500`, the default user of the official image.
- Data and plugin files live on the host so they persist when the container is removed.

If you want to keep the default `/plugins` path, mount the volume to `/plugins` and do not override `--plugin-dir` to another path. The key point is that the mount target must match the directory the server actually uses.

### 5.2. Docker Compose

Condensed example:

~~~yaml
services:
  influxdb3-core:
    image: influxdb:3-core
    command:
      - influxdb3
      - serve
      - --node-id=node0
      - --object-store=file
      - --data-dir=/var/lib/influxdb3/data
      - --plugin-dir=/var/lib/influxdb3/plugins
    volumes:
      - ./influxdb-data:/var/lib/influxdb3/data
      - ./influxdb-plugins:/var/lib/influxdb3/plugins
~~~

Before running, create both host directories and grant permissions to the UID/GID used by the image. If Compose declares `INFLUXDB3_PLUGIN_DIR` in the environment, ensure the value does not conflict with the CLI option.

### 5.3. Avoid Mounting the Wrong Path

Common mistakes:

- The server uses `/plugins` while the volume is mounted to `/var/lib/influxdb3/plugins`.
- The CLI specifies a `--plugin-dir` different from the environment variable the operator assumes is active.
- The host directory is not writable by the container user.
- An empty volume mount overlays plugin files previously baked into the image.
- A container is recreated without mounting the plugin directory, causing old code/venv to disappear.

Verify the mount source on the host, the mount target inside the container, and the final resolved value of `plugin-dir`.

## 6. DEB/RPM and Systemd Configuration

DEB/RPM packages install a TOML configuration file:

- Core: `/etc/influxdb3/influxdb3-core.conf`.
- Enterprise: `/etc/influxdb3/influxdb3-enterprise.conf`.

The default value of the plugin directory is:

~~~toml
plugin-dir = "/var/lib/influxdb3/plugins"
~~~

### 6.1. TOML Is Converted to Environment Variables by the Systemd Launcher

In current packages, `influxdb3 serve` does not read the TOML config file directly. The systemd launcher reads the TOML file and converts each entry into an environment variable using the rule:

1. Prepend `INFLUXDB3_`.
2. Replace hyphens with underscores.
3. Uppercase the variable name.

Examples:

| TOML key | Environment variable |
|---|---|
| `plugin-dir` | `INFLUXDB3_PLUGIN_DIR` |
| `plugin-repo` | `INFLUXDB3_PLUGIN_REPO` |
| `virtual-env-location` | `VIRTUAL_ENV` |

Specifically, `virtual-env-location` is documented as mapping directly to `VIRTUAL_ENV`; do not apply the general naming rule blindly to this option.

CLI options passed directly to `influxdb3 serve` take precedence over environment variables generated from TOML by the systemd launcher. Thus, if the same setting appears in both TOML and the command line, inspect the CLI values.

### 6.2. Package Configuration Example

In the Core file:

~~~toml
object-store = "file"
data-dir = "/var/lib/influxdb3/data"
plugin-dir = "/var/lib/influxdb3/plugins"
~~~

In the Enterprise file, the plugin/data path fields share the same meaning, but Enterprise clusters also have dedicated mode and cluster options. Do not copy an entire Core config to Enterprise or vice versa without checking the product's config reference.

After editing TOML:

1. Verify the file remains valid and the paths exist.
2. Ensure the service account can read plugin files and write to the virtual environment.
3. Restart the correct systemd unit, e.g., `influxdb3-core` or `influxdb3-enterprise`.
4. Check startup logs to confirm the configuration took effect.

### 6.3. Disabling the Engine on DEB/RPM

To disable the Processing Engine, comment out or delete the `plugin-dir` line in TOML and restart:

~~~toml
# plugin-dir = "/var/lib/influxdb3/plugins"
~~~

Do not replace it with an empty string. The directory on the filesystem may still exist; the Engine is only enabled when the `plugin-dir` setting is configured.

## 7. Binary and Source Installations

With binary/tar archive or source builds, the Processing Engine is disabled by default. Enable it using `--plugin-dir` or `INFLUXDB3_PLUGIN_DIR`.

### 7.1. Keep the Python Runtime Alongside the Binary

When installing manually from a tar archive, the `influxdb3` binary requires the `python/` directory beside it in the same parent directory:

~~~text
influxdb3-install/
├── influxdb3
└── python/
~~~

Do not move the binary out of the installation directory on its own and do not delete `python/`. Add the parent directory to `PATH` to invoke the binary while keeping the directory relationship between the two components intact.

### 7.2. Startup Examples

~~~bash
export INFLUXDB3_PLUGIN_DIR="$HOME/influxdb3/plugins"

influxdb3 serve \
  --node-id node0 \
  --object-store file \
  --data-dir "$HOME/influxdb3/data"
~~~

Or specify it directly:

~~~bash
influxdb3 serve \
  --node-id node0 \
  --object-store file \
  --data-dir "$HOME/influxdb3/data" \
  --plugin-dir "$HOME/influxdb3/plugins"
~~~

In deployments managed by a service manager, declare variables/flags explicitly in the unit or environment file rather than relying on an administrator's interactive shell.

## 8. Python Virtual Environment and Interpreter

### 8.1. Default Virtual Environment

When the server starts with a plugin directory, InfluxDB 3 creates a Python virtual environment at:

~~~text
<PLUGIN_DIR>/.venv/
~~~

Example:

~~~text
/var/lib/influxdb3/plugins/
├── .venv/
│   ├── bin/
│   └── lib/
├── temperature_alert.py
└── sensor_pipeline/
    └── __init__.py
~~~

Packages used by plugins are installed in this virtual environment. This environment is isolated from system-wide Python packages to reduce conflicts with other applications.

### 8.2. Use the Python Bundled with InfluxDB 3

If you need to create a custom virtual environment, use the Python interpreter packaged with InfluxDB 3. Do not use the system Python to run `python -m venv` and point the Processing Engine to it; differences in interpreter/build can cause runtime errors or plugin failures.

In tar archive installations, the requirement to keep the binary and `python/` directory side by side is also part of the runtime contract.

### 8.3. Changing the Virtual Environment Location

The `--virtual-env-location` option specifies where to place the virtual environment; the corresponding environment variable is `VIRTUAL_ENV`:

~~~bash
influxdb3 serve \
  --node-id node0 \
  --object-store file \
  --data-dir "$HOME/influxdb3/data" \
  --plugin-dir "$HOME/influxdb3/plugins" \
  --virtual-env-location "$HOME/influxdb3/python-env"
~~~

When using a custom location:

- The path must exist or be creatable by the server under the service account's permissions.
- The user running InfluxDB needs read/write permissions on that environment.
- Place the virtual environment on persistent storage if you want to preserve dependencies across container recreations.
- Do not point to another Python application's virtual environment.

Unless there is a special requirement, keeping the default `<PLUGIN_DIR>/.venv` makes the plugin and dependency layout easier to manage.

## 9. Installing Plugin Dependencies

Plugins can only import packages present in the Processing Engine's Python environment. Install packages using the CLI:

~~~bash
influxdb3 install package pandas requests
~~~

In Docker, run the command inside the container or via the server API. The package installation API requires a token with administrative permissions per the Processing Engine documentation.

Do not run `pip install` from an arbitrary terminal and assume the package is now in the server's environment. You must install into the exact virtual environment used by the Processing Engine.

### 9.1. Package Manager and Changes Since 3.10

Current configuration documentation notes:

| Version | Package manager behavior |
|---|---|
| Before 3.10 | `--package-manager` could select `discover`, `pip`, `uv`, or `disabled` per release docs |
| InfluxDB 3 Core 3.10+ | `--package-manager` deprecated; Python and pip are bundled, pip is always used |
| InfluxDB 3 Enterprise 3.10+ | `--package-manager` deprecated; Python and pip are bundled, pip is always used |

Starting in 3.10, if `--package-manager` is still set, the server may still start but emits a deprecation warning. The `disabled` value continues to be retained for compatibility and blocks package install requests via API/CLI.

Example locking down package installation:

~~~bash
influxdb3 serve \
  --node-id node0 \
  --object-store file \
  --data-dir "$HOME/influxdb3/data" \
  --plugin-dir "$HOME/influxdb3/plugins" \
  --package-manager disabled
~~~

In this mode, the plugin runtime can still operate with pre-installed dependencies; package install commands/APIs are blocked and return HTTP 403. Install all approved packages before enabling this mode.

### 9.2. Managing Dependencies in Offline Environments

For air-gapped environments or supply-chain control:

1. Identify the list of required packages and versions.
2. Prepare wheel files or an internal package mirror.
3. Install dependencies into the exact virtual environment used by the Processing Engine.
4. Verify imports for each plugin in the corresponding environment.
5. Only then disable package installation on the server.

Do not create a venv with system Python on a build machine and copy the directory to the server if the interpreter/runtime differs.

## 10. Plugin Repositories and Remote Code Sources

`--plugin-repo` configures the base URL of the repository serving plugins referenced with the `gh:` prefix. The corresponding environment variable is `INFLUXDB3_PLUGIN_REPO`.

The current default is the official plugin repository:

~~~text
https://raw.githubusercontent.com/influxdata/influxdb3_plugins/main/
~~~

Example using an internal mirror:

~~~bash
influxdb3 serve \
  --node-id node0 \
  --object-store file \
  --data-dir "$HOME/influxdb3/data" \
  --plugin-dir "$HOME/influxdb3/plugins" \
  --plugin-repo "https://plugins.example.internal/influxdb3/"
~~~

URLs with or without a trailing slash are handled. When a plugin is referenced with the `gh:` prefix, InfluxDB appends the plugin path to the configured base URL and downloads the code from that repository.

Choose the repository according to your operational model:

- Public example plugins: use the official repository.
- Internal plugins: use an internal HTTPS endpoint with access control.
- Environments without Internet access: mirror/host artifacts internally and pin versions/revisions per release procedures.

The repository only determines where remote plugin code is fetched from; it does not replace the local plugin directory, Python interpreter, or virtual environment.

## 11. Configuration Specific to InfluxDB 3 Enterprise

Core and Enterprise share many basic options, but Enterprise adds cluster-related and plugin-control configurations.

### 11.1. `plugin-dir` Affects Process Mode

In an Enterprise cluster, setting `--plugin-dir` or `INFLUXDB3_PLUGIN_DIR` enables `process` mode on that node, even when `--mode` does not list `process`. Therefore, do not configure a plugin directory on ingest/query nodes if you do not want those nodes running plugins.

Cluster architectures generally recommend running the Processing Engine on a standalone process node:

- Process nodes run plugins.
- Ingest nodes accept writes.
- Query nodes execute queries.
- The plugin node communicates with the remaining nodes via the internode protocol.

Standalone process nodes require Enterprise **3.12.0 or later** for WAL triggers to read the WAL of other ingest nodes. Before 3.12.0, an independent process node cannot read the WAL of other nodes and WAL triggers fail to run properly even though the trigger may be accepted. This is an important version constraint when deciding where to place the plugin directory.

### 11.2. Enable Plugins Only on Selected Nodes

Process node example:

~~~bash
influxdb3 serve \
  --node-id process0 \
  --cluster-id cluster0 \
  --mode process \
  --plugin-dir /var/lib/influxdb3/plugins
~~~

Ingest/query nodes should not receive `--plugin-dir` if they do not run the Processing Engine. In Kubernetes/Docker Compose, check environment variables inherited from the image as well, since `INFLUXDB3_PLUGIN_DIR=/plugins` can unintentionally enable process mode.

### 11.3. `plugin-dir-only`

Enterprise supports `--plugin-dir-only` / `INFLUXDB3_PLUGIN_DIR_ONLY`. This option only allows using plugins already present in the plugin directory and blocks installing plugins from other sources.

Choose this mode when:

- Plugins are pre-deployed via a controlled release pipeline.
- You do not want triggers to be able to download plugin code from external repositories.
- You want to restrict plugin sources to a single reviewed directory.

This is an Enterprise option; do not assume it exists in every Core build.

### 11.4. `plugin-package-allowlist`

Enterprise supports `--plugin-package-allowlist` / `INFLUXDB3_PLUGIN_PACKAGE_ALLOWLIST` to restrict packages allowed to be installed into the virtual environment. The allowlist file uses pip requirements syntax and can restrict the index, packages, and versions; the server checks transitive dependencies as well.

Simple example in version-range mode:

~~~text
--index-url https://pypi.org/simple
--only-binary :all:
numpy>=1.26,<3
pandas==2.2.*
requests
~~~

Important conditions:

- Every node running the Processing Engine must have the same copy of the allowlist and be able to read it at startup.
- Modifying the allowlist file requires restarting the relevant nodes.
- Current Enterprise documentation requires pip in the virtual environment to be functional and at least version **26.1** when using an allowlist.
- Do not combine the allowlist with `--package-manager disabled` or `--disable-package-management`.
- Packages/versions or dependencies not present in the allowlist will be rejected.

This is an advanced Enterprise configuration; verify the exact release and config documentation before applying it.

## 12. Configuration Lookup Table

| Function | CLI option | Environment variable | Notes |
|---|---|---|---|
| Plugin directory | `--plugin-dir` | `INFLUXDB3_PLUGIN_DIR` | Enables Processing Engine |
| Plugin repository | `--plugin-repo` | `INFLUXDB3_PLUGIN_REPO` | Base URL for `gh:` plugins |
| Virtual environment | `--virtual-env-location` | `VIRTUAL_ENV` | Default `<PLUGIN_DIR>/.venv` |
| Package manager | `--package-manager` | `INFLUXDB3_PACKAGE_MANAGER` | Deprecated from 3.10; `disabled` still blocks package installs |
| Restrict trigger types | `--restrict-plugin-triggers-to` | `INFLUXDB3_RESTRICT_PLUGIN_TRIGGERS_TO` | Only allows `wal`, `schedule`, or `request` per config |
| Enterprise plugin directory only | `--plugin-dir-only` | `INFLUXDB3_PLUGIN_DIR_ONLY` | Only uses existing local plugins |
| Enterprise package allowlist | `--plugin-package-allowlist` | `INFLUXDB3_PLUGIN_PACKAGE_ALLOWLIST` | pip requirements allowlist file |

Environment variable names are cross-checked against the current config reference. Some Enterprise settings may be added or changed by release; check `influxdb3 serve --help-all` and the version-specific config reference.

## 13. Verifying Configuration After Startup

Do not rely solely on inspecting TOML or Compose files to conclude that the server is using the right paths. Check runtime configuration, the filesystem, and plugin visibility.

### 13.1. Checking the Filesystem

On the host/container:

~~~bash
ls -la /var/lib/influxdb3/plugins
ls -la /var/lib/influxdb3/plugins/.venv
~~~

Verify:

- Are plugin files located beneath the plugin directory?
- Does a multi-file plugin directory contain the `__init__.py` entry point?
- Does the user running InfluxDB have read access to code and write access to the virtual environment?
- Does the volume mount match the correct host path/container path?
- Is the virtual environment preserved across container recreations?

### 13.2. Viewing Loaded Plugins

On versions supporting the CLI command:

~~~bash
influxdb3 show plugins --token "$ADMIN_TOKEN"
~~~

You can output JSON:

~~~bash
influxdb3 show plugins --format json --token "$ADMIN_TOKEN"
~~~

This command uses information from the `system.plugin_files` system table in the `_internal` database. The table can report plugin name, filename, full file path, size, and modification time.

In some releases/process node architectures, `show plugins` output on a process-only node may not fully reflect files due to limitations noted in release notes. In that case, cross-check files on the filesystem and node logs rather than concluding the plugin directory is empty from a single CLI output.

### 13.3. Checking Startup Logs

When the Processing Engine does not work, check:

- Whether the server received `plugin-dir`.
- Whether the path exists in the process filesystem namespace.
- Whether the service user has access permissions.
- Whether the binary has the accompanying `python/` directory.
- Whether the virtual environment initialized successfully.
- Whether dependencies were installed into the right environment.
- Whether the Enterprise node was assigned the right process mode.

## 14. Common Configuration Errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| Plugin API reports “No plugin directory configured” | Missing `--plugin-dir` or `INFLUXDB3_PLUGIN_DIR` | Set path and restart server |
| Plugin-dir variable set to empty string but Engine stays enabled | Empty string does not disable it | Unset variable or remove configuration |
| Docker runs but plugins are not visible | Volume mounted to wrong target or path mismatches flag | Compare mount target with `plugin-dir` value |
| Permission denied when creating `.venv` | Service/container user lacks write permission | Grant appropriate owner/permissions |
| Container recreation loses plugins/dependencies | Plugin dir or venv not persistently mounted | Mount volume for plugin directory or custom venv |
| ImportError despite pip installing package | Package installed into system Python or another venv | Use `influxdb3 install package` into plugin environment |
| Plugin fails after moving machines | Used a venv created by a different build's system Python | Use InfluxDB 3's bundled Python |
| Server binary fails to initialize Python | Binary moved away from accompanying `python/` directory | Restore installation layout |
| Core/Enterprise package emits deprecation warning | `--package-manager` configured from pre-3.10 | Update per new config reference; note `disabled` remains compatible |
| Enterprise ingest/query node unexpectedly runs plugins | Image/container inherits `INFLUXDB3_PLUGIN_DIR=/plugins` | Unset variable or configure only on process nodes |
| Plugin path rejected | Path escapes plugin directory or symlink exits folder | Use relative path inside plugin directory |
| `gh:` plugin fails to download | Wrong repository URL, unreachable, or file does not exist | Check `plugin-repo`, network, and path |
| Enterprise allowlist prevents server startup | Syntax error in file, outdated pip, or conflicting install options | Check file, pip version, and package management flags |

## 15. Hands-on Exercise: Configuring Core in Docker

### Step 1 — Choose Layout

Choose two host directories:

~~~text
./influxdb-data/
./influxdb-plugins/
~~~

Data and plugins are separated for independent backup and deployment.

### Step 2 — Prepare Permissions

For the official Docker image, grant write permissions to UID/GID 1500:1500 per the image installation guide.

### Step 3 — Start the Server

~~~bash
docker run --rm \
  --name influxdb3-core \
  --publish 127.0.0.1:8181:8181 \
  --volume ./influxdb-data:/var/lib/influxdb3/data \
  --volume ./influxdb-plugins:/var/lib/influxdb3/plugins \
  influxdb:3-core influxdb3 serve \
  --node-id node0 \
  --object-store file \
  --data-dir /var/lib/influxdb3/data \
  --plugin-dir /var/lib/influxdb3/plugins
~~~

### Step 4 — Verify the Virtual Environment

After startup, check:

~~~text
./influxdb-plugins/
├── .venv/
└── ...
~~~

If there are no plugin files yet, the directory may still only contain `.venv`. That does not mean the Processing Engine is disabled.

### Step 5 — Install a Test Dependency

After creating an admin token and configuring the CLI:

~~~bash
docker exec -it influxdb3-core influxdb3 install package requests
~~~

Confirm the command succeeds and the package is installed into the plugin environment. Do not install with the host's pip.

### Step 6 — Check Plugin Visibility

Once plugins/triggers are deployed per your workflow:

~~~bash
influxdb3 show plugins --token "$ADMIN_TOKEN"
~~~

Verify the returned file path against the mounted plugin directory.

## 16. Hands-on Exercise: Enterprise Cluster with a Dedicated Process Node

Suppose a cluster has ingest/query nodes and a standalone process node. Before configuring:

1. Confirm the Enterprise server is 3.12.0 or later if the standalone node needs to run WAL triggers.
2. Prepare a persistent plugin directory on the process node.
3. Only set `--plugin-dir` on the process node; do not let the image environment auto-enable process mode on ingest/query nodes.
4. Set `--mode process` together with the plugin directory on the process node.
5. Install the exact same version of plugin files and package dependencies per the release manifest.
6. For an allowlist, copy the same file to every node running the Processing Engine.
7. Restart the process nodes after changing config/allowlist.

Example:

~~~bash
influxdb3 serve \
  --node-id process0 \
  --cluster-id cluster0 \
  --mode process \
  --plugin-dir /var/lib/influxdb3/plugins
~~~

This is an illustrative example for node mode and directory. A complete cluster also requires configuring internode communication, object store, license, and ingest/query nodes per the Enterprise documentation.

## 17. Pre-Production Configuration Checklist

- [ ] Identified Core or Enterprise and exact server release.
- [ ] Identified installation method: Docker, DEB/RPM, or binary/source.
- [ ] Plugin directory is a valid, stable local path.
- [ ] CLI values and environment variables do not conflict.
- [ ] If using systemd packages, understood that TOML is converted to environment variables by the launcher.
- [ ] Docker volume mounts the exact target and persists across container recreations.
- [ ] Service/container user has read access to plugin code and write access to the virtual environment.
- [ ] Binary and accompanying Python directory remain in the correct layout.
- [ ] Virtual environment uses InfluxDB 3's bundled Python.
- [ ] Dependencies are installed into the exact plugin environment.
- [ ] Reviewed `package-manager` deprecation from 3.10.
- [ ] Plugin repository uses appropriate HTTPS/mirror and is reachable.
- [ ] Enterprise only enables the plugin directory on designated nodes.
- [ ] If using an Enterprise allowlist, the file is valid, identical across process nodes, and pip meets version requirements.
- [ ] Verified startup logs and plugin visibility.
- [ ] Backup/versioning process exists for plugin files and dependency manifests.

## 18. Official References

1. [InfluxDB 3 Core — Processing engine and Python plugins](https://docs.influxdata.com/influxdb3/core/plugins/).
2. [InfluxDB 3 Core — Processing engine reference](https://docs.influxdata.com/influxdb3/core/reference/processing-engine/).
3. [InfluxDB 3 Core — Configuration options](https://docs.influxdata.com/influxdb3/core/reference/config-options/).
4. [InfluxDB 3 Core — Set up and activate Processing Engine](https://docs.influxdata.com/influxdb3/core/get-started/process/).
5. [InfluxDB 3 Core — Install plugin packages](https://docs.influxdata.com/influxdb3/core/reference/cli/influxdb3/install/package/).
6. [InfluxDB 3 Core — Docker setup and persistent plugin directory](https://docs.influxdata.com/influxdb3/core/get-started/setup/).
7. [InfluxDB 3 Enterprise — Processing engine and Python plugins](https://docs.influxdata.com/influxdb3/enterprise/plugins/).
8. [InfluxDB 3 Enterprise — Configuration options](https://docs.influxdata.com/influxdb3/enterprise/reference/config-options/).
9. [InfluxDB 3 Enterprise — Configure a standalone process node](https://docs.influxdata.com/influxdb3/enterprise/admin/processing-engine/).
10. [InfluxDB 3 Enterprise — Installation and DEB/RPM configuration](https://docs.influxdata.com/influxdb3/enterprise/install/).

**Key takeaway:** `--plugin-dir` determines where InfluxDB 3 loads plugin code and simultaneously enables the Processing Engine. Plugin code lives in the plugin directory; Python packages live in the default `<PLUGIN_DIR>/.venv` virtual environment and must use the Python bundled with InfluxDB 3. Configure appropriately for your deployment method, mount/persist the directory, grant permissions to the service user, and designate the exact Enterprise nodes allowed to run process mode before deploying plugins.