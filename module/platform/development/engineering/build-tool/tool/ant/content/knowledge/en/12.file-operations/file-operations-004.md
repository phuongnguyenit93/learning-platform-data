# Synchronizing Directory Trees with `sync` and Protecting Preserved Files

In Apache Ant, the `<sync>` task is used to synchronize contents from one or more source sets into a destination directory. It performs two groups of tasks: copying selected files from the source to the destination according to Ant's copy rules, and then removing from the destination directory any files that no longer belong to the set of content to be synchronized.

The second point makes `sync` significantly different from `<copy>`. Copy delivers new or updated files to the destination, but does not automatically clean up old files that are no longer in the source. Sync can remove surplus files so that the destination directory tree reflects the current set of source files. Therefore, if the destination directory contains environment-specific configurations, logs, uploaded files, or operator-created data, you must explicitly declare which files must be kept.

The `<sync>` task supports the nested `<preserveintarget>` element to describe patterns of files in the destination directory to protect from the surplus-removal step. When used properly, the build can update the application while keeping local configurations or required operational data intact.

## 1. Distinguishing `copy` and `sync`

Suppose the build directory contains the new version of the application:

~~~text
build/distribution/
├── app.jar
├── lib/
│   ├── core.jar
│   └── json.jar
└── config/
    └── application.properties
~~~

The current deployment directory may contain old files:

~~~text
deploy/app/
├── app.jar
├── lib/
│   ├── core.jar
│   ├── old-plugin.jar
│   └── json.jar
├── config/
│   ├── application.properties
│   └── local-overrides.properties
└── logs/
    └── previous-run.log
~~~

If you only use `<copy>`, Ant can update `app.jar`, `core.jar`, `json.jar`, and other source files, but `old-plugin.jar` remains at the destination because copy has no responsibility to delete files no longer in the source.

If you use `<sync>` with the entire `build/distribution` contents as the source, Ant updates source files and deletes destination files that do not belong to the source set. In that case, `old-plugin.jar`, `local-overrides.properties`, and `previous-run.log` can be deleted unless appropriate protection rules are configured.

| Feature | `<copy>` | `<sync>` |
|---|---|---|
| Copies new files | Yes | Yes |
| Updates destination files per copy rules | Yes | Yes |
| Deletes destination files no longer in source | No | Yes |
| Protects specified destination files | No equivalent sync mechanism | Supports `<preserveintarget>` |
| Common purpose | Add or update files | Make the destination tree match the selected source set |

Use `copy` when you only need to add or update files. Use `sync` when you want the destination directory managed as a mirror of the source set and have clearly identified which data must be preserved.

## 2. Basic Syntax of `<sync>`

Minimal example:

~~~xml
<property name="dist.dir" location="build/distribution"/>
<property name="deploy.dir" location="deploy/app"/>

<target name="sync-app">
    <sync todir="${deploy.dir}">
        <fileset dir="${dist.dir}"/>
    </sync>
</target>
~~~

In this example:

- `todir` is the destination directory to synchronize.
- `<fileset dir="..."/>` defines the source file set.
- Ant copies files belonging to the FileSet to the destination directory.
- Existing files in the destination directory that do not belong to the synchronized result are removed, unless protected.

If the FileSet does not declare includes or excludes, all eligible files beneath the FileSet's root directory are candidates, except those excluded by default excludes. When using multiple FileSets, the synchronized content set is formed from the source files selected by those FileSets.

`dir` and `todir` must be specified accurately. Patterns in a FileSet are matched relative to `dir`; relative path structure is maintained when files are placed into `todir`, unless the build configures a mapper that changes output names or locations.

## 3. Which Files Does `sync` Delete at the Destination?

The general rule of `sync` can be understood as follows:

~~~text
File set selected from source
          |
          v
Copy new or updated files
          |
          v
Compare expected contents with destination directory tree
          |
          v
Remove destination files absent from source set
          |
          v
Keep destination files protected by preserveintarget
~~~

For example, the source contains:

~~~text
release/
├── app.jar
└── lib/
    └── core.jar
~~~

The destination initially contains:

~~~text
deploy/
├── app.jar
├── old-app.jar
├── lib/
│   ├── core.jar
│   └── unused.jar
└── temp/
    └── debug.txt
~~~

After synchronizing the entire source FileSet, the expected destination tree retains:

~~~text
deploy/
├── app.jar
└── lib/
    └── core.jar
~~~

The files `old-app.jar`, `lib/unused.jar`, and `temp/debug.txt` are no longer in the source set and are cleaned up. This behavior is useful when deploying a new version, as old JAR files can cause classpath conflicts or cause the application to load unintended plugins.

However, if the destination directory also contains environment-specific configurations or application-generated data, this rule can cause data loss. Do not point `todir` at a shared directory where build-managed content and data to be preserved have not been clearly separated.

## 4. Protecting Destination Files with `<preserveintarget>`

The nested `<preserveintarget>` element lets you declare patterns relative to the destination directory to keep files during surplus cleanup.

Example:

~~~xml
<sync todir="${deploy.dir}">
    <fileset dir="${dist.dir}"/>

    <preserveintarget>
        <include name="config/local-overrides.properties"/>
        <include name="logs/**"/>
        <include name="uploads/**"/>
    </preserveintarget>
</sync>
~~~

In this example, Ant still synchronizes the source files. When cleaning up destination files absent from the source, files matching the patterns declared in `preserveintarget` are kept.

The patterns here describe paths under `todir`, not paths under the source directory. For instance, `logs/**` protects contents under `deploy.dir/logs`; it does not mean selecting a `logs` directory from the source.

You can protect a specific file:

~~~xml
<preserveintarget>
    <include name="config/application.properties"/>
</preserveintarget>
~~~

Or protect an entire group of paths:

~~~xml
<preserveintarget>
    <include name="config/local/**"/>
    <include name="data/**"/>
</preserveintarget>
~~~

Only protect data that truly needs to persist across deployments. Using an overly broad pattern like `**` can keep almost every destination file; old files no longer belonging to the release will not be cleaned up. That undermines the purpose of synchronization and can leave behind stale libraries or classes that cause errors.

## 5. Combining Source include/exclude with `preserveintarget`

`include` and `exclude` in a FileSet determine which files belong to the source set. `preserveintarget` determines which files at the destination are kept during surplus cleanup. The two mechanisms have different scopes.

For example, a release package includes a default configuration:

~~~text
build/distribution/
├── app.jar
├── lib/
│   └── core.jar
└── config/
    └── application.properties
~~~

Each deployment machine has its own configuration file at `deploy/app/config/application.properties`. To update the application while keeping the local configuration, you must exclude the default configuration file from the synchronized source set and protect the corresponding destination file:

~~~xml
<sync todir="${deploy.dir}">
    <fileset dir="${dist.dir}">
        <exclude name="config/application.properties"/>
    </fileset>

    <preserveintarget>
        <include name="config/application.properties"/>
    </preserveintarget>
</sync>
~~~

Excluding the configuration from the source FileSet is crucial. `preserveintarget` is a mechanism for retaining files during the surplus-cleanup step; it should not be treated as a merge policy or a guarantee that a file at the same path in the source will not overwrite the destination. If the local configuration must remain untouched, omit the default configuration from the synchronized file set.

Desired result:

- `app.jar` and libraries are updated from the release.
- The local configuration file at the destination remains intact.
- Other destination files not in the release or the protected list are cleaned up.

If the local configuration file does not exist on the first deployment, excluding it from the source means `sync` will not create it automatically. A separate step is needed to install the default configuration beforehand.

## 6. Installing Default Configuration Once and Preserving Local Configuration

A common pattern is: on initial deployment, copy the sample configuration file if the destination does not have one yet; on subsequent runs, keep the local configuration and do not overwrite it.

~~~xml
<property name="dist.dir" location="build/distribution"/>
<property name="deploy.dir" location="deploy/app"/>
<property name="local.config" location="${deploy.dir}/config/application.properties"/>

<target name="check-local-config">
    <available file="${local.config}" property="local.config.exists"/>
</target>

<target name="install-default-config"
        depends="check-local-config"
        unless="local.config.exists">
    <copy file="${dist.dir}/config/application.properties"
          todir="${deploy.dir}/config"/>
</target>

<target name="deploy" depends="install-default-config">
    <sync todir="${deploy.dir}">
        <fileset dir="${dist.dir}">
            <exclude name="config/application.properties"/>
        </fileset>
        <preserveintarget>
            <include name="config/application.properties"/>
            <include name="logs/**"/>
        </preserveintarget>
    </sync>
</target>
~~~

Execution flow:

1. `check-local-config` checks for the configuration file in the destination directory using `<available>`.
2. If the file does not exist yet, `install-default-config` runs and copies the default configuration from the release.
3. If the file already exists, the `local.config.exists` property is set; because of `unless`, the default copy is skipped.
4. `deploy` runs after the configuration installation step.
5. Sync excludes the configuration file from the source set and protects the configuration path at the destination, so the local configuration is preserved across sync runs.
6. Contents of `logs/**` at the destination are also kept, even though the release does not contain those log files.

This pattern relies on Ant's property-existence rule: `unless="local.config.exists"` checks whether the property is set. Even the string value `"false"` is still considered a set property, so never set `local.config.exists=false` to represent a missing file.

In a real-world environment, you may need to create the configuration directory beforehand, verify write permissions, and define how local files are backed up prior to deployment. The example above assumes the default configuration exists in `${dist.dir}` and parent directories can be created by the copy task.

## 7. Multiple Source FileSets in a Single `sync`

A deployment directory can be assembled from multiple sources, such as the main artifact, static resources, and operational scripts:

~~~xml
<sync todir="${deploy.dir}">
    <fileset dir="build/classes">
        <include name="**/*.class"/>
    </fileset>

    <fileset dir="src/main/resources">
        <include name="**/*"/>
        <exclude name="local/**"/>
    </fileset>

    <fileset dir="distribution/scripts">
        <include name="**/*.sh"/>
        <include name="**/*.ps1"/>
    </fileset>

    <preserveintarget>
        <include name="config/local/**"/>
        <include name="logs/**"/>
    </preserveintarget>
</sync>
~~~

The FileSets form the source content set for that synchronization run. Files at the destination not belonging to the result set of any FileSet are treated as surplus and may be deleted, unless protected.

When using multiple FileSets, check whether they produce overlapping destination paths. If two sources place a file at the same destination path, the result depends on ordering and copy rules; this is usually a confusing setup and should be avoided by partitioning paths clearly.

Also be careful with excludes. When excluding a file from a FileSet, the corresponding file at the destination is no longer considered part of the source set. If you want that file to remain at the destination, protect it with `preserveintarget` or place it outside the directory tree managed by `sync`.

## 8. Copy Rules and Related Attributes

`<sync>` uses Ant's copying mechanism for selected files. Therefore, copy rules still apply:

- Files not yet at the destination are created.
- Source files newer than destination files are typically copied to update them.
- `overwrite="true"` can be used to force copying selected files even when timestamps indicate the destination file is newer.
- Copy attributes such as filtering or mappers can affect output content or file locations if supported by the task and configuration.

Example forcing updates for selected source files:

~~~xml
<sync todir="${deploy.dir}" overwrite="true">
    <fileset dir="${dist.dir}"/>
</sync>
~~~

`overwrite="true"` does not mean protecting local files. It forces selected source files to overwrite per copy configuration. If a local configuration file shares a path with a source file and is not excluded, it can still be replaced. Exclude local files from the source set and use `preserveintarget` for the surplus-cleanup step.

Do not confuse `overwrite` with deleting extra files. `overwrite` governs copying files that already exist at the destination; cleaning up files not in the source is the defining behavior of `sync`.

## 9. Protecting Data Through Directory Architecture

The safest approach is usually to separate build-managed content from runtime-managed content.

Example:

~~~text
deploy/app/
├── app/                 # Content synchronized by release
│   ├── app.jar
│   └── lib/
├── config/              # Environment-specific configuration
│   └── application.properties
├── data/                # Application- or operator-generated data
└── logs/                # Runtime logs
~~~

You can synchronize only into `deploy/app/app`, keeping `config`, `data`, and `logs` outside `todir`. Then `sync` has no authority to clean up those areas because they lie outside the task's destination tree.

If compatibility requires placing configuration and data under the same destination directory, declare very specific protection patterns:

~~~xml
<preserveintarget>
    <include name="config/application.properties"/>
    <include name="config/secrets/**"/>
    <include name="data/**"/>
    <include name="logs/**"/>
</preserveintarget>
~~~

Do not protect all of `config/**` if the release needs to update shared configuration files in that directory. List the exact local files to keep, or split the directory into `config/defaults` managed by the release and `config/local` managed by the environment.

## 10. Risks and Safe Deployment Practices

Sync can delete destination files, so clearly define the scope before running on critical environments.

### 10.1. Choosing the Right Destination Directory

Do not set `todir` to a repository root, home directory, or shared directory containing unrelated data. Synchronize into a dedicated staging/deploy directory for the application.

### 10.2. Verifying the Source Before Syncing

If the source directory is empty due to a failed prior build or a wrong path, `sync` may clean up the destination directory much more aggressively than intended. Before syncing, ensure the build target produced artifacts and the source directory is valid.

~~~xml
<target name="verify-distribution">
    <available file="${dist.dir}/app.jar"
               property="distribution.ready"/>
    <fail unless="distribution.ready"
          message="Distribution is missing app.jar; refusing to sync."/>
</target>

<target name="deploy" depends="verify-distribution">
    <sync todir="${deploy.dir}">
        <fileset dir="${dist.dir}"/>
    </sync>
</target>
~~~

The `verify-distribution` target sets a property if the main artifact exists; the `<fail>` task halts the build if the artifact is missing. `deploy` only runs after the check succeeds. In real projects, you can additionally verify libraries, manifests, or other required files.

### 10.3. Testing on Staging First

Before running `sync` in production, synchronize into a staging directory with a similar structure. Check which files are copied, deleted, and preserved. Only after verifying the result should you apply the same configuration to the official target.

### 10.4. Backing Up Local Configuration and Data

Preserved files can still be lost due to other errors, manual operations, or pattern changes. Critical configurations and operational data need an independent backup policy. `preserveintarget` is not a backup system and does not provide version history.

### 10.5. Separating Synchronization from Service Restart or Deployment

Sync only updates the file tree. It does not ensure the application has reloaded the new configuration, restarted the service, passed health checks, or performed a rollback. Separate synchronization, validation, approval, restart, and post-deployment verification into clear targets or stages.

## 11. Common Errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| Old files remain at the destination | `<copy>` is used instead of `<sync>`, or files are preserved | Check the task and `preserveintarget` patterns |
| Local files deleted after deploy | Files are absent from source and not preserved | Add protection patterns or move data outside `todir` |
| Local configuration overwritten | Configuration file is still selected in the source FileSet | Exclude that file from source; `preserveintarget` only keeps destination files during cleanup |
| New files do not appear | Source FileSet does not select the files or `dir` is wrong | Print/verify base directory and include patterns |
| Old libraries still exist | Preserve pattern is too broad or files are still selected from another FileSet | Narrow preserve patterns and audit the entire source set |
| Multiple files write to the same path | Overlapping FileSets or mappers | Partition destination paths clearly |
| Almost the entire destination is wiped | Source is wrong or empty, `todir` points to the wrong location | Verify artifacts and paths; add a verify target before sync |
| Files not copied even though source changed | Copy timestamp rule did not trigger | Check Last Modified timestamps or consider `overwrite="true"` |
| Default configuration not created on first run | File was excluded without an initial setup step | Add a target to check and copy default config if missing at destination |

## 12. Process for Designing a `sync` Target

When building a synchronization target, determine the following in order:

1. Which source directories form the release?
2. Which FileSets are selected and which files are excluded?
3. Is `todir` a dedicated directory managed by the build, or does it contain other data?
4. Which files must be kept even when absent from the source?
5. Do local files share paths with source files? If so, exclude them from the source to avoid overwriting.
6. Is a default configuration installation needed on the first run?
7. Are required artifacts verified before syncing?
8. Are staging, backups, and post-sync verification steps in place?

A deployment workflow can be structured as follows:

~~~text
compile / package
       |
       v
verify distribution
       |
       v
install default config if missing
       |
       v
sync release files
       |
       v
preserve local config and runtime data
       |
       v
verify deployed tree
       |
       v
restart / health check (if pipeline requires)
~~~

Each step should have its own target if it needs to be invoked or tested independently. `depends` expresses the required order between targets; `<sync>` handles updating and cleaning the file tree; `<preserveintarget>` specifies destination files that must not be deleted during cleanup.

## Conclusion

`<sync>` synchronizes a selected set of source files into a destination directory and removes destination files no longer belonging to the source set. This is a useful way to deploy a clean release, but it can delete local configurations or data if they are not protected. Use `<preserveintarget>` with relative patterns under `todir` to retain necessary destination files, and exclude local configuration files from the source FileSet if you do not want the release to overwrite them. Always choose a dedicated destination directory, verify sources before syncing, test on staging, and back up critical data before applying to an operational environment.