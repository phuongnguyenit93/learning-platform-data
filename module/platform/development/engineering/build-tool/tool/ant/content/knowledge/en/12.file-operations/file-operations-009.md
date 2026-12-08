# Setting OS-Specific File Permissions and Controlling Deletion Scope

In an Ant build, beyond compiling and packaging, you often need to prepare permissions for scripts, mark certain files read-only, or clean up old intermediate outputs. These operations interact directly with the operating system and can cause data loss if paths or processing scopes are misconfigured.

Ant provides tasks such as `chmod`, `attrib`, and `delete` to handle these jobs. However, POSIX permissions on Linux/macOS, Windows file attributes, and ACL access permissions are distinct mechanisms. Likewise, deleting files selected by a `fileset` is completely different from recursively deleting an entire directory.

This lesson explains how to set file permissions per operating system, how to organize conditional targets, and how to restrict deletion operations strictly to build-generated output directories.

## 1. Distinguishing File Permissions Across Operating Systems

### 1.1. Linux and macOS: POSIX Permissions

On Linux and macOS, traditional file access permissions are represented by permission groups for:

- Owner: the owner of the file.
- Group: the owning group.
- Others: all remaining users.

Each group has three basic permissions:

- Read (`r`): read file contents or list directory contents.
- Write (`w`): modify file contents or modify entries inside a directory.
- Execute (`x`): run an executable file; for a directory, allow traversing/accessing entries inside given appropriate permissions.

For example, common numeric modes:

| Mode | Meaning | Common use case |
|---|---|---|
| 644 | Owner read/write; group and others read-only | Regular configuration files or documentation |
| 600 | Owner read/write only | Files containing private data, if owner policy matches |
| 755 | Owner read/write/execute; group and others read/execute | Scripts or directories requiring public access |
| 700 | Owner read/write/execute only | Scripts or directories private to a single account |

For example, a script requiring execute permission can be set to `755`. Regular configuration files typically do not need execute permission. Avoid setting `777` just to bypass permission errors because doing so allows every user to read, modify, and execute the file under POSIX permissions.

Effective permissions also depend on owner, group, extended ACLs, mount options, and `umask`. Therefore, setting mode `644` or `755` will not automatically resolve all access issues if the user running the build is not the owner or does not belong to the appropriate group.

### 1.2. Windows: File Attributes and ACLs

Windows has file attributes such as Read-only, Hidden, System, and Archive. They are not fully equivalent to POSIX's three read/write/execute permission groups.

For instance, marking a file Read-only via the `attrib` command does not create an ACL guaranteeing that only a specific group of users can read it. Actual Windows access control is governed by Access Control Lists (ACLs), typically managed via security properties or tools like `icacls`.

Make a clear distinction:

| Mechanism | Purpose | Example |
|---|---|---|
| POSIX mode | Assign owner/group/others permissions on POSIX filesystems | `chmod 755 script.sh` |
| Windows file attributes | Mark flags such as read-only, hidden, archive, system | `attrib +R settings.properties` |
| Windows ACL | Specify which accounts or groups may read, modify, delete, execute | `icacls` on a directory or file |

If the requirement is to mark a file as not normally editable on Windows, the Read-only attribute can be useful. If the requirement is to restrict who may read or write data, configure appropriate ACLs. Do not use `attrib` as a substitute for ACLs.

### 1.3. Do Not Assume One Permission Configuration Applies to Every OS

A `chmod 755` command has a clear meaning on POSIX systems but is not how Windows ACLs are configured. Conversely, Windows Hidden or Read-only attributes do not replace execute permission on Linux scripts.

When a build supports multiple operating systems, define requirements accurately per platform:

- Shell scripts on Linux/macOS require execute permission.
- Batch scripts on Windows are usually invoked through Windows mechanisms and do not require `chmod`.
- Configuration files may require appropriate read permissions, without necessarily needing execute permission.
- Release documentation typically requires only read permission.
- Files containing sensitive information require restricted access per operating system policy.

## 2. Using the `chmod` Task on POSIX Operating Systems

### 2.1. Setting Permissions on a Single File

Ant's `chmod` task changes permissions in a way equivalent to the `chmod` command on Unix-like operating systems. Example:

~~~xml
<target name="set-launcher-permission">
    <chmod file="${basedir}/bin/run.sh" perm="755" />
</target>
~~~

Attributes:

- `file` specifies the file to modify.
- `perm` specifies the new mode, such as `755` or `644`.

Before invoking the task, ensure the file has already been created or copied into the right location. If the build runs on an OS that does not support `chmod` operations in this way, the target should be conditioned so it does not run on the wrong platform.

### 2.2. Setting Permissions on a Group of Files

The `chmod` task supports selecting files by directory and pattern. Example setting execute permission on scripts in the `bin` directory:

~~~xml
<target name="set-script-permissions">
    <chmod dir="${basedir}/bin"
           includes="**/*.sh"
           perm="755" />
</target>
~~~

You can use a `fileset` to explicitly specify the set of files:

~~~xml
<target name="set-script-permissions">
    <chmod perm="755">
        <fileset dir="${basedir}/bin">
            <include name="**/*.sh" />
            <exclude name="**/examples/**" />
        </fileset>
    </chmod>
</target>
~~~

The second example provides precise control over which scripts are selected. `include` and `exclude` patterns are evaluated relative to the `fileset` root directory. Verify the pattern scope to avoid setting permissions on files outside the product.

### 2.3. Setting Permissions on Directories and Contents

Execute permission on a POSIX directory means the directory can be accessed or traversed, not "executed" like a program. A directory needs the `x` bit so users can access files inside it along the path.

When setting permissions on directories, consider directory permissions and child file permissions separately. Do not apply the same mode to all object types if scripts, documentation, and configurations have different requirements.

For example, you can set permissions on a dedicated release directory:

~~~xml
<chmod dir="${basedir}/dist" perm="755" />
~~~

For complex directory trees, use separate file sets or targets to handle files and directories according to purpose. Check the `chmod` task documentation for your Ant version to confirm appropriate file/directory selection attributes.

## 3. Using the `attrib` Task on Windows

Ant's `attrib` task changes file attributes using Windows mechanisms. Example marking a configuration file as Read-only:

~~~xml
<target name="mark-default-config-readonly">
    <attrib file="${basedir}/dist/config/default.properties"
            readonly="true" />
</target>
~~~

When clearing the Read-only state:

~~~xml
<attrib file="${basedir}/dist/config/default.properties"
        readonly="false" />
~~~

The `attrib` task also supports attributes such as `hidden`, `system`, and `archive`. Example:

~~~xml
<attrib file="${basedir}/dist/internal.txt"
        hidden="true" />
~~~

Do not use the `hidden` attribute as a security measure. Hidden files can still be discovered and read by users with access permissions. To restrict read/write permissions, use Windows ACLs.

If ACL configuration via `icacls` is required, invoke the system tool via the `exec` task inside a Windows-only target. Account names, groups, and permissions must come from deployment environment policies; do not hardcode personal accounts into shared buildfiles.

## 4. Selecting Tasks by Operating System with Ant Conditions

### 4.1. Detecting the Operating System

Ant provides the `os` condition to identify the platform. You can set a property when the operating system belongs to a family:

~~~xml
<condition property="is.windows">
    <os family="windows" />
</condition>

<condition property="is.unix">
    <os family="unix" />
</condition>
~~~

The property is set only when the condition holds. Afterward, targets can use `if` or `unless` attributes to decide whether to run.

### 4.2. Separating Targets by Platform

For example, the same workflow can set script permissions on POSIX and mark configuration files on Windows:

~~~xml
<condition property="is.windows">
    <os family="windows" />
</condition>

<condition property="is.unix">
    <os family="unix" />
</condition>

<target name="set-unix-permissions" if="is.unix">
    <chmod file="${basedir}/dist/bin/run.sh" perm="755" />
</target>

<target name="set-windows-attributes" if="is.windows">
    <attrib file="${basedir}/dist/config/default.properties"
            readonly="true" />
</target>

<target name="configure-platform-files"
        depends="set-unix-permissions,set-windows-attributes">
    <echo message="Platform-specific file settings processed" />
</target>
~~~

When running `configure-platform-files`, Ant evaluates each child target's condition. A target that does not match the current operating system is skipped.

The `unix` family covers Unix-like operating systems recognized by Ant's `Os` mechanism. If the build supports only a specific subset of operating systems, check the exact OS family and version to support instead of treating all platforms as identical.

### 4.3. Keeping Shared Targets Independent of OS-Specific Commands

Keep compilation, testing, and packaging steps shared. Separate only operations that genuinely differ by operating system, such as `chmod`, `attrib`, or invoking native tools.

This keeps the main target readable:

~~~xml
<target name="prepare-release"
        depends="copy-release-files,configure-platform-files">
    <echo message="Release directory is ready" />
</target>
~~~

`copy-release-files` can remain shared, while `configure-platform-files` coordinates OS-specific targets.

## 5. Controlling Deletion Scope with the `delete` Task

### 5.1. Deleting a Specific File

When only a single temporary file needs to be deleted, use the `file` attribute:

~~~xml
<delete file="${basedir}/build/temporary.txt" />
~~~

This path targets one specific file. Such explicit declarations suit intermediate files with fixed names.

### 5.2. Deleting an Entire Output Directory

When cleaning all build results, you can use:

~~~xml
<delete dir="${basedir}/build" />
~~~

With the `dir` attribute, Ant recursively deletes the specified directory and all contents inside it. This is a broad operation; if the path mistakenly points to a directory containing source code or user data, data loss can occur.

A common `clean` target:

~~~xml
<property name="build.dir" location="${basedir}/build" />
<property name="dist.dir" location="${basedir}/dist" />

<target name="clean">
    <delete dir="${build.dir}" />
    <delete dir="${dist.dir}" />
</target>
~~~

Include in `clean` only directories genuinely generated by the build that can be recreated. Do not delete `src`, user-managed `config`, `.git` repository directories, home directories, or parent workspaces.

### 5.3. Deleting a Set of Files with `fileset`

If you only want to delete temporary files matching a pattern, use `fileset` instead of deleting the entire directory:

~~~xml
<delete>
    <fileset dir="${basedir}/build">
        <include name="**/*.tmp" />
        <include name="**/*.bak" />
        <exclude name="keep/**" />
    </fileset>
</delete>
~~~

In this example:

- The root directory is restricted to `build`.
- Only files with `.tmp` or `.bak` extensions are selected.
- Contents inside `keep` are excluded.

`include`/`exclude` patterns are evaluated relative to the `fileset` root directory. Note that a broad `include` like `**/*` can select nearly everything. If the goal is to delete only one file type, write the pattern as specifically as possible.

### 5.4. Deleting Empty Directories After File Deletion

When using `fileset` to delete files, parent directories may remain after files are removed. The `includeemptydirs` attribute on `delete` allows removing empty directories within the processed set:

~~~xml
<delete includeemptydirs="true">
    <fileset dir="${basedir}/build/cache">
        <include name="**/*.tmp" />
    </fileset>
</delete>
~~~

Only enable `includeemptydirs` when cleaning empty directories is actually intended. If empty directories are kept as required structure, do not enable this option for that set.

## 6. Designing a Safe `clean` Target

### 6.1. Delete Only Identified Output Directories

Explicitly declare the project's output directories:

~~~xml
<property name="build.dir" location="${basedir}/build" />
<property name="reports.dir" location="${build.dir}/reports" />
<property name="dist.dir" location="${basedir}/dist" />
~~~

Then the `clean` target can delete those areas:

~~~xml
<target name="clean">
    <echo message="Removing generated build outputs under ${build.dir}" />
    <delete dir="${build.dir}" />
    <delete dir="${dist.dir}" />
</target>
~~~

Using `basedir` as the root makes paths predictable when running from the project directory. Do not take an arbitrary deletion path from user parameters or environment variables without verifying that it lies within permitted output areas.

### 6.2. Never Delete the Project Root Directory Directly

Dangerous configurations to avoid:

~~~xml
<!-- Do not do this -->
<delete dir="${basedir}" />

<!-- Do not use an unvalidated property as a deletion target -->
<delete dir="${cleanup.path}" />
~~~

The first command can wipe the entire project. The second command can delete outside the intended scope if `cleanup.path` is passed incorrectly or overridden externally.

If custom output directories must be supported, validate the path before calling `delete`. Do not merely check whether the string contains the word `build`; inspect the normalized path and its actual relationship to an allowed root directory. Without reliable validation, keeping output paths fixed in the buildfile is the safer choice.

### 6.3. Use `fileset` for Narrow-Scope Cleanup

Example deleting only auto-generated HTML reports:

~~~xml
<target name="clean-reports">
    <delete>
        <fileset dir="${basedir}/build/reports">
            <include name="**/*.html" />
            <include name="**/*.xml" />
        </fileset>
    </delete>
</target>
~~~

This does not delete other files in `reports`. If you want to clean all old reports and subdirectories, delete `reports.dir` specifically after confirming it is an auto-generated output directory.

### 6.4. Keep Failure Reporting Enabled When Deletion Fails

The `delete` task fails by default when a deletion operation fails. For mandatory `clean` targets, preserve this behavior so CI knows the cleanup step did not finish.

The task provides options such as `failonerror` and `quiet` to adjust error handling and reporting. Only ignore errors when explicitly intended—such as an optional file that may not exist and whose failure to delete does not affect results. Do not set `quiet` or `failonerror=false` broadly just to make logs look cleaner; doing so can hide locked files or incorrect access permissions.

## 7. File Permissions and Deletion Scope in a Release Workflow

A release target may execute these steps:

1. Delete old staging directories managed by the build.
2. Recreate staging directories.
3. Copy JARs, documentation, and sample configurations.
4. Set execute permissions on scripts on POSIX or appropriate attributes on Windows.
5. Create the ZIP package or final artifact.

Example:

~~~xml
<project name="release-example" default="release" basedir=".">

    <property name="build.dir" location="${basedir}/build" />
    <property name="stage.dir" location="${build.dir}/release-stage" />
    <property name="dist.dir" location="${basedir}/dist" />

    <condition property="is.windows">
        <os family="windows" />
    </condition>

    <condition property="is.unix">
        <os family="unix" />
    </condition>

    <target name="clean-stage">
        <delete dir="${stage.dir}" />
    </target>

    <target name="copy-release-files" depends="clean-stage">
        <mkdir dir="${stage.dir}/bin" />
        <mkdir dir="${stage.dir}/config" />

        <copy file="${basedir}/build/libs/application.jar"
              todir="${stage.dir}" />
        <copy file="${basedir}/scripts/run.sh"
              todir="${stage.dir}/bin" />
        <copy file="${basedir}/config/default.properties"
              todir="${stage.dir}/config" />
    </target>

    <target name="set-unix-permissions"
            depends="copy-release-files"
            if="is.unix">
        <chmod file="${stage.dir}/bin/run.sh" perm="755" />
    </target>

    <target name="set-windows-attributes"
            depends="copy-release-files"
            if="is.windows">
        <attrib file="${stage.dir}/config/default.properties"
                readonly="true" />
    </target>

    <target name="release"
            depends="set-unix-permissions,set-windows-attributes">
        <mkdir dir="${dist.dir}" />
        <zip destfile="${dist.dir}/application.zip"
             basedir="${stage.dir}" />
    </target>

</project>
~~~

This example illustrates ordering and OS-based branching. In a real project, Windows launcher scripts may be `run.bat` or `run.cmd` instead of `run.sh`; use separate filesets and copy targets to place the proper launcher in each package. The example also assumes the JAR and input files already exist or have been built.

If both permission-setting targets are skipped on an operating system outside the `windows` or `unix` families, the `release` target could still continue. If the project supports only Windows and Linux/macOS, add a check for unsupported OSes and stop the build with `fail` to avoid releasing a package without expected permissions configured.

## 8. File Permissions When Stored in Git and When Released

Git tracks the executable bit for regular files on supported systems. Thus, a shell script may already be committed with executable status. When checked out on Linux, execute permission may be restored depending on Git configuration and the filesystem.

However:

- Do not assume every operating system and Git configuration preserves all POSIX mode bits.
- Windows does not use POSIX execute permissions in the same way.
- ACLs and effective permissions can differ across developer machines, CI runners, and deployment servers.
- Packaging workflows may not preserve permissions if the archive format or release tool does not store that metadata.

If a script must run on Linux/macOS, verify permissions after checkout and after extracting the artifact. If the build is responsible for preparing permissions, set permissions during staging before packaging and test on the corresponding runner.

On Windows, if the requirement is to restrict read/write permissions by account, configure ACLs in the deployment environment. The `readonly` attribute does not replace security access control.

## 9. Symlinks, Open Files, and Filesystem Differences

Operating systems handle symbolic links, junctions, files held open by other processes, and directory deletion permissions differently. A deletion operation may fail because:

- A file handle is held by an application or antivirus software.
- The user running the build lacks delete permissions.
- The directory contains read-only files or an ACL denies deletion.
- The path traverses a symbolic link or junction.
- Another filesystem or process is modifying the same directory.

When a build processes directories containing symbolic links or junctions, verify `fileset` and `delete` behavior on the target OS. Do not assume recursive deletion always treats links identically to real directories. For critical data, restrict `clean` to build-created staging directories and never point output paths into user-managed directory trees.

On Windows, a file with the Read-only attribute may cause deletion to fail depending on the task and system handling. If a `clean` target must delete files marked Read-only by the build, proactively clear the attribute before deleting using `attrib` on Windows inside an appropriately conditioned target. Only do this for output files owned by the build.

## 10. Pre- and Post-Operation Checks

Ant `delete` has no general dry-run mode guaranteeing all deletion operations will only be printed without executing. Therefore, before enabling a `clean` target:

1. Inspect `basedir` and output path properties.
2. Confirm every `dir` attribute points to the intended `build`/`dist` directory.
3. Verify `fileset` include/exclude rules and the fileset root directory.
4. Use `echo` or logs to display the scope to be processed.
5. If dynamic paths exist, validate normalized paths and constrain them within allowed areas.
6. Test on a scratch workspace if a new target has a broad deletion scope.

Example printing information before deleting:

~~~xml
<target name="clean">
    <echo message="Project base: ${basedir}" />
    <echo message="Build output to remove: ${build.dir}" />
    <echo message="Distribution output to remove: ${dist.dir}" />

    <delete dir="${build.dir}" />
    <delete dir="${dist.dir}" />
</target>
~~~

`echo` only prints paths; it does not validate path safety. Build authors must still ensure properties are configured properly.

After the operation, inspect the logs and Ant's exit code. If `delete` fails due to permissions or locked files, address the root cause instead of ignoring errors so the pipeline continues as if cleaning succeeded.

## 11. Common Errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| Script runs locally but fails on Linux CI | Missing execute bit or permissions lost during packaging | Use `chmod` in a Unix target and verify after extraction |
| `chmod` has no effect on Windows | `chmod` is not a Windows ACL mechanism | Use `attrib` for file attributes or `icacls` for ACLs, inside a Windows target |
| File can still be modified by others despite being read-only | Read-only does not replace security ACLs | Configure ACLs for the proper accounts/groups |
| Ant cannot delete the build directory | File is open, missing delete permissions, or restrictive attributes | Check processes holding files, permissions, and output attributes |
| `clean` target accidentally deletes data | `dir` points to the wrong location or `fileset` include is too broad | Restrict roots, check properties, and narrow patterns |
| Empty directories remain after deleting with `fileset` | `includeemptydirs` is not enabled | Enable `includeemptydirs` if empty directories truly should be removed |
| Temporary files are not deleted | Include pattern does not match relative paths or exclude filters them out | Check base directory and patterns |
| Build continues after cleanup fails | `failonerror=false` or errors masked by `quiet` configuration | Keep default `failonerror` for mandatory steps and check logs |
| Windows cannot delete read-only files | Read-only attribute is still enabled | Clear the attribute on exact outputs before deleting |
| Release package lacks proper permissions or launchers | Only handled permissions without branching content per OS | Package appropriate launchers and metadata for each platform |

## 12. Safety Principles

- Distinguish POSIX modes, Windows file attributes, and Windows ACLs.
- Use `chmod` for POSIX permissions on appropriate operating systems; use `attrib` for Windows attributes; use ACL tooling when account-level permissions are required.
- Create OS-conditioned targets to avoid invoking unsupported commands.
- Grant the minimum permissions required; do not use `777` to mask permission errors.
- Only delete directories created by the build that can be regenerated.
- Use `fileset` include/exclude when deleting only a specific group of files.
- Enable `includeemptydirs` only when cleaning empty directories is intended.
- Keep default `failonerror` for mandatory `clean` steps.
- Print the processing scope so operators can see what the target affects.
- Verify permissions and deletion results on every operating system the project officially supports.

A reliable Ant build controls both access permissions and file operation scope. When targets set permissions using each OS's proper mechanism and `clean` targets affect only defined outputs, the release workflow becomes less dependent on individual machines and reduces the risk of accidental data loss.
