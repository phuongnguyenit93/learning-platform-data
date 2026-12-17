# Risks from Loading Untrusted Libraries, Plugins, and Search Paths

A program can load libraries or plugins at startup, when a user enables a feature, or dynamically at runtime. This mechanism allows extending functionality and updating components independently, yet also introduces a critical security boundary: **loading executable code means allowing that code to run within an environment holding specific privileges**.

Risks do not stem only from a malicious plugin selected directly. A legitimately named library can be replaced by a counterfeit file found earlier by the loader; a transitive dependency can be picked up from an untrusted directory; an environment variable or working directory can alter search results; a symlink can redirect a validated path to another file before loading. When a library runs in the same process as the host, its code can typically use the host's privileges and access host memory.

This lesson belongs to the **Security and Isolation** chapter of the **RUNTIME_FUNDAMENTALS** module. Runtime within this scope refers to the runtime of **programs and software in general**, not tied to any single programming language. The principles apply to dynamic libraries, plugins, native modules, extensions, helper executables, and runtime components discovered via paths or registries. Specific loader details and protection mechanisms depend on the operating system, binary format, and deployment environment.

## 1. Why Is Loading a Library a Sensitive Operation?

A loaded library is not merely a data file. The loader can map code into the address space, bind symbols, process relocations, load dependencies, and perform initialization steps. On many platforms, some code can execute during loading before the host invokes the intended entry point.

When a process loads a module, effects may include:

- Executing initialization code of the module or its dependencies.
- Registering callbacks, handlers, or hooks.
- Spawning threads, allocating memory, and opening files/sockets.
- Reading environment variables, configs, and data accessible to the process.
- Calling host APIs or OS APIs.
- Mutating shared process state.
- Loading additional dependencies.

Therefore, checking a plugin after it has already loaded is too late if the goal is to prevent untrusted code from executing. Verification of identity, provenance, and policy must complete before any loading step capable of triggering code execution.

### 1.1. Successful Loading Does Not Prove a Module Is Safe

Loaders typically check technical conditions such as binary format, architecture, symbols, and dependencies. These checks do not prove:

- Whether the publisher is trustworthy.
- Whether the file is the approved release build.
- Whether the code behaves safely.
- Whether the module is permitted to access current data.
- Whether the selected dependency is the expected release.

A file can be completely valid in binary format while still containing malicious code or code violating the application's trust policy.

## 2. Trust Boundaries During Loading

A loading workflow has multiple inputs that can influence which code gets executed:

1. Module name or plugin ID.
2. Configured path.
3. Directories in the search path.
4. Environment variables and working directory.
5. Package or manifest metadata.
6. Direct and transitive dependencies.
7. The actual file the path points to at load time.
8. Privileges and identity of the loading process.

~~~mermaid
flowchart TD
    A["Module load request"] --> B["Name / ID / config"]
    B --> C["Resolver and search path"]
    C --> D["Selected module file"]
    D --> E["Dependency resolver"]
    E --> F["Dependent binaries"]
    F --> G["Loader: map / relocate / initialize"]
    G --> H["Code executes in process"]
    X["Environment / working directory / directory permissions"] --> C
    Y["Manifest / signature / allowlist"] --> D
~~~

If an untrusted input can influence the resolver or selected file, an attacker can alter which code executes without modifying the main executable.

### 2.1. Trust Boundary

Determine who controls:

- Directories containing modules.
- Directories containing dependencies.
- Requested plugin names.
- Process environment variables.
- Path configurations.
- Package repositories or update sources.
- Manifest files and trust stores.
- Permissions to write, rename, delete, or create symlinks in relevant directories.

A directory located inside an application directory is not necessarily trustworthy if ordinary users or other processes can write to it. Trust must be based on actual access control over the file and entire path, not on directory names.

## 3. Dynamic Loading and Search Paths

**Dynamic loading** lets a program locate and load modules at runtime rather than linking all code into the executable at build time.

An application may request to:

- Load by explicit path.
- Load by module name.
- Search for a module across a list of directories.
- Resolve dependencies from binary metadata.
- Load plugins from a configured directory.
- Load extensions installed by a package manager.

If a request specifies only a module name, the loader or resolver locates a file according to platform rules. Those rules may inspect the application directory, system directories, configured paths, runtime paths, environment variables, current working directory, or other locations.

### 3.1. Search Order Is Part of the Security Contract

Suppose a program requests a module named `image_codec`. Two files share that name:

- The official build in a protected application directory.
- A counterfeit file in a directory writable by untrusted users or processes.

If the resolver picks the counterfeit file first, the program executes unintended code. The problem is not the module name; it is the search order and trustworthiness of searched locations.

~~~mermaid
flowchart TD
    A["Resolve image_codec"] --> B["Search location 1"]
    B --> C{"Matching file exists?"}
    C -- "Yes" --> D["Select file at location 1"]
    C -- "No" --> E["Search next location"]
    E --> F{"Matching file exists?"}
    F -- "Yes" --> G["Select file at next location"]
    F -- "No" --> H["Continue / report not found"]
    D --> I["Load selected binary"]
    G --> I
~~~

If an earlier location is controlled by someone untrusted, they can plant a counterfeit binary there to hijack search resolution.

### 3.2. Do Not Assume Identical Search Order Across Platforms

Windows, Linux, macOS, and various runtimes have different search rules, environment variables, and security restrictions. Even on the same OS, load APIs, load flags, binary types, and application configurations can alter search order.

Secure design requires:

- Using load APIs and modes with controlled search scopes.
- Reading loader documentation for the exact target.
- Not relying on an incidental order observed on a development machine.
- Testing with clean environments and path-injected environments.
- Controlling module dependencies as well, not only the primary file.

## 4. DLL Search Order Hijacking and Binary Planting

**DLL search order hijacking** is the situation where an application requests a DLL, yet the loader selects a counterfeit file with the same name from an untrusted location before the intended file.

**Binary planting** is placing a counterfeit binary into a directory the program or loader might search. An attacker does not necessarily need to modify the main executable; they exploit how the program resolves module names.

A general scenario:

1. The application launches from a directory with improper write permissions.
2. The application requests loading a library by short name.
3. The resolver searches locations according to search order.
4. An attacker has placed a file with the same name in a location searched earlier.
5. The loader picks that file and executes its code.

~~~mermaid
sequenceDiagram
    participant A as Application
    participant L as Loader
    participant D as Untrusted directory
    participant T as Trusted directory
    A->>L: Load library by name
    L->>D: Search first candidate
    D-->>L: Return planted binary
    L->>L: Map and initialize selected module
    Note over L,T: Trusted copy may never be selected
~~~

The attack name is often cited in Windows environments, yet the principle is broader: any resolver using names and search paths must protect locations that can take precedence.

### 4.1. Risks from the Current Working Directory

The current working directory can change depending on how a program is launched. If the loader or application searches for modules relative to this directory, a file placed in the working directory can affect which module gets chosen.

Never treat the current directory as a trusted location. An application might be launched from:

- A downloads folder.
- A temporary directory.
- A user-writable directory.
- A directory chosen by an external launcher or script.
- A directory shared with other processes.

Do not use the current directory as a source for trusted binaries without explicit permission controls and policy.

## 5. Environment Variables and Search Paths

Some loaders and runtimes support environment variables to adjust where libraries or modules are searched. This is helpful for development, testing, and deployment, yet dangerous if a privileged process inherits an environment controlled by untrusted parties.

Examples of mechanism families by platform:

- Windows has PATH and DLL search rules depending on load APIs and configuration.
- Linux/glibc has mechanisms such as LD_LIBRARY_PATH, LD_PRELOAD, and runtime path metadata; secure-execution mode enforces specific restrictions.
- macOS has DYLD_* mechanisms, though certain environments and processes face restrictions such as System Integrity Protection.
- Custom runtimes or plugin frameworks may have environment variables to add module directories or alter resolvers.

These are examples to recognize the configuration surface, not an exhaustive list or a guarantee that every variable is always honored by loaders in every mode.

### 5.1. Why Is the Environment Dangerous?

If a process runs with high privileges while inheriting environment variables set by an untrusted caller, the caller can influence:

- Libraries loaded.
- Executables or helpers run.
- Plugin directories.
- Runtime configuration.
- Module caches.
- Log or temporary directories.

A search configuration intended only for development can become a code-injection point in production.

### 5.2. Environment Sanitization

For privileged processes or processes loading sensitive code:

- Do not inherit the full environment from untrusted callers.
- Construct a minimal environment allowlisting required variables.
- Strip unnecessary loader-control variables.
- Set PATH to protected directories.
- Use absolute paths for critical executables/helpers.
- Never allow user input to directly become a module search path.
- Do not enable debug/preload options in production without explicit policy.

Sanitization must occur before the runtime or loader consumes the relevant variables. Removing a variable after the process has already loaded modules cannot undo already-loaded code.

## 6. RPATH, RUNPATH, and Dependency Search Metadata

A binary can carry metadata directing where to locate dependencies. On some systems, concepts such as RPATH and RUNPATH affect how the dynamic linker searches for shared libraries.

This metadata is useful for packaging applications, yet if it points to untrusted directories or uncontrolled relative paths, it can enable dependency substitution.

Examine:

- Whether paths are absolute or relative.
- Whether tokens such as paths relative to the executable/library are present.
- Whether target directories are writable by untrusted users.
- Whether dependencies could be picked up from unexpected system paths.
- Whether RPATH/RUNPATH of transitive dependencies differs.
- Whether build configs alter metadata between debug and release.

Do not assume inspecting the executable's search paths alone suffices. Each shared library may have its own dependencies and metadata.

## 7. Transitive Dependencies and Module Hijacking

A plugin may be properly verified and still load the wrong dependency. For example:

- An official plugin depends on the `crypto_backend` library.
- The dependency resolver finds `crypto_backend` in a user-writable directory.
- A counterfeit file is chosen instead of the official build.
- A trusted plugin inadvertently pulls in untrusted code.

This is why the **dependency closure** (the entire dependency tree) must be controlled, not just the entry-point file.

~~~mermaid
flowchart TD
    A["Host"] --> P["Approved plugin"]
    P --> D1["Dependency A"]
    P --> D2["Dependency B"]
    D1 --> D3["Dependency C"]
    D2 --> D4["Dependency D"]
    D3 --> X["Resolver locates file"]
    D4 --> X
    X --> Y["Trusted or untrusted path"]
    Y --> Z["Loaded code"]
~~~

### 7.1. Dependency Confusion

**Dependency confusion** commonly describes a resolver mistakenly selecting a package or module from an unintended source, such as a public package sharing the same name as an internal package or misconfigured source precedence.

The issue can happen in package managers, plugin catalogs, module resolvers, or dependency installers. It differs from DLL search order hijacking in specific mechanics, yet both exploit insufficiently tight binding between names and resolution sources.

Measures:

- Clear namespaces for internal packages.
- Explicitly specify permitted repositories per dependency.
- Pin versions and sources.
- Use lockfiles or manifests with integrity hashes.
- Do not silently fall back to public repositories.
- Review new dependencies and source changes.
- Scan transitive dependencies as well.

### 7.2. A Trusted Dependency Can Pull in an Untrusted Dependency

Signing or approving the root plugin does not automatically verify every dependency. Manifests or build pipelines must define the full set of dependencies, sources, and permitted versions. If a dependency changes, re-evaluate the dependency tree against policy.

## 8. Symlinks, Reparse Points, and Path Traversal

A path that appears to lie inside a trusted directory does not guarantee the final file resides there. Symlinks, junctions, reparse points, or equivalent filesystem mechanisms can redirect to another location.

Conceptual example:

- An application allows loading files from `trusted/plugins/example`.
- A subdirectory or file within it is actually a symlink.
- The symlink points to a directory writable by someone else.
- The loader opens the file at the final resolved target.

### 8.1. Path Canonicalization Alone Is Not Enough

Canonicalization/resolution determines the real path at one point in time, yet if an attacker can swap a symlink or file after the check, the result can change before the loader opens the file.

This is a form of **TOCTOU (Time Of Check To Time Of Use)**:

1. The program checks the path.
2. The result shows the path points to an allowed file.
3. Another process replaces the file or symlink.
4. The program loads that path.
5. The loaded file differs from the checked file.

~~~mermaid
sequenceDiagram
    participant A as Application
    participant F as Filesystem
    participant X as Attacker-controlled writer
    A->>F: Resolve and validate path
    F-->>A: Path appears trusted
    X->>F: Replace file or symlink
    A->>F: Open/load by path
    F-->>A: Different target may be returned
~~~

### 8.2. Measures to Reduce TOCTOU

Depending on the platform:

- Place modules in directories non-writable by untrusted users.
- Protect all parent directories, not only the leaf file.
- Avoid loading from temporary or shared directories.
- Use APIs opening files relative to a directory handle with flags blocking symlinks/reparse points when supported.
- Verify file identity/metadata of the opened handle rather than checking only the path string.
- Use loading mechanisms accepting an already-open handle/file descriptor when supported by the platform with suitable semantics.
- Ensure the file cannot be replaced between verification and loading.
- Avoid checking one path and then reloading via a different path.

There is no single portable API solving every TOCTOU form. Use target OS mechanisms and test races under real deployment conditions.

## 9. Trusted Directories and Write Permissions

A directory counts as trusted only when policies and filesystem permissions protect its contents.

Examine:

- Directory and file owners.
- ACLs or mode bits.
- Write permissions of ordinary users.
- Permissions to create/delete/rename files in the directory.
- Permissions to replace files through parent directories.
- Symlinks or mount points capable of redirecting.
- Privileges of installers and updaters.
- Privileges of the process running the plugin.

Merely placing a signed file inside a directory with uncontrolled write permissions can still allow an attacker to swap the file after verification.

### 9.1. Protect the Entire Path

If the leaf directory is non-writable yet a parent directory allows deleting and recreating subdirectories, an attacker can still replace the whole branch. Policy must protect the directory chain from trusted root down to the file.

### 9.2. Separate User Data from Executable Code

Do not place loadable plugins/binaries in the same areas where the application stores:

- Uploads.
- Untrusted caches.
- Temporary files.
- Logs.
- Archive extractions.
- User-generated content.

User data can share names with legitimate modules. If a resolver scans data and library directories together, data can be mistaken for code.

## 10. Third-Party Plugins and Supply Chain

Plugins expand the application's supply-chain surface. Each plugin can bring:

- Its own binaries.
- Its own dependencies.
- An installer or updater.
- Manifest and metadata.
- Initialization scripts.
- Configuration data.
- Host API access rights.

Risk is not limited to intentionally malicious plugins. A hijacked update, substituted dependency, mispublished package, or compromised build pipeline can also introduce unwanted code into the system.

### 10.1. Plugin Manifests

A manifest may describe:

- Plugin ID and publisher.
- Version.
- Hashes or integrity metadata.
- Required ABI/API version.
- Dependencies and version constraints.
- Entry point.
- Capabilities needing grant.
- Supported platforms/architectures.
- Signature or provenance.

The manifest itself is also input and must be verified. Do not trust capability declarations solely because the plugin self-declares them; the host must check them against policies set by an administrator or authorized user.

### 10.2. Plugin Registry/Catalog

If the host discovers plugins via a registry or catalog, protect:

- Catalog sources.
- Publisher identities.
- Plugin ID namespaces.
- Version resolution rules.
- Publish/update/unpublish permissions.
- Caches and mirrors.
- Signed metadata.

A matching plugin ID name alone is insufficient to establish identity. Bind IDs to specific publishers or trust identities.

## 11. Verifying Signatures and Integrity Before Loading

**Code signing** verifies that a binary or package was signed by a trusted identity and has not been altered since signing, according to the signature mechanism used.

**Hash pinning** binds a file to an approved digest. It can be useful for immutable binaries or artifacts in deployments.

A verification workflow may include:

1. Identify allowed plugin ID and publisher.
2. Verify package source.
3. Verify signature against trust store.
4. Check version and platform.
5. Verify hashes/integrity against manifest or policy.
6. Verify dependency closure.
7. Verify paths and file permissions.
8. Only then load.

~~~mermaid
flowchart TD
    A["Plugin package"] --> B["Check ID / publisher"]
    B --> C["Verify signature / integrity"]
    C --> D["Check version / ABI / dependencies"]
    D --> E["Check paths and permissions"]
    E --> F{"Allowed by policy?"}
    F -- "Yes" --> G["Load module"]
    F -- "No" --> H["Reject and audit"]
~~~

### 11.1. A Signature Does Not Prove Code Is Harmless

A signature proves a trust relationship and integrity under a trust model; it does not prove code has no bugs or malicious behavior. A valid publisher can ship a buggy version or be compromised.

Therefore, combine signatures with:

- Publisher allowlists.
- Version policies.
- Reviews and testing.
- Provenance/build attestations where available.
- Vulnerability scanning.
- Permission/capability policies.
- Runtime isolation for low-trust code.

### 11.2. Verify the Exact File That Will Be Loaded

A design flaw is hashing a path and then calling the loader by module name so the loader searches again. The two operations can pick two different files.

Ensure the verified file is the exact file the loader uses. This requires controlling paths, permissions, file identity, and race conditions; on some platforms, it may require an API that loads from an already-open handle.

## 12. Do Not Load by Short Name When Identity Must Be Guaranteed

A module name like `plugin_core` does not uniquely identify a file. The outcome also depends on search order, environment, architecture, version, and resolver.

For sensitive modules:

- Prefer paths resolved from a trusted installation root.
- Use verified absolute paths where APIs support them.
- Restrict dependency search scopes.
- Never add the current directory or temp directory to search paths.
- Never allow user input to directly construct paths.
- Check architecture and ABI before loading.
- Verify dependencies under the same trust policy.

Absolute paths reduce search-order ambiguity, yet do not by themselves protect against symlinks, file replacement, dependency hijacking, or writable directories. They are one control layer, not a complete solution.

## 13. Transitive Dependency Search and Side-Loading

A library loaded via an absolute path can still request dependencies by name. The loader may keep searching for dependencies according to metadata or separate search rules.

Therefore:

- Verifying only the primary file is insufficient.
- Checking only direct dependencies may be insufficient.
- Know the full dependency closure.
- Check the path of each dependency.
- Prevent trusted libraries from side-loading files from untrusted directories.
- Control whether plugins can load additional modules after initialization.

**Side-loading** occurs when a trusted program or module loads another component from an unintended or unprotected location. Attackers exploit search behavior or dependency relationships instead of replacing the main executable.

## 14. Load Order and Initialization Side Effects

Load order can affect symbol resolution, dependency selection, and initialization state. Some modules execute initialization code before the host calls the main plugin function.

Note:

- Constructors/static initializers can run during loading.
- Dependency initializers can run before the plugin's entry point.
- Modules can register TLS callbacks or runtime hooks depending on the platform.
- Initialization can spawn threads or open resources.
- Mid-load failures can leave state requiring cleanup per loader semantics.

Therefore, never load an untrusted module merely to read metadata inside it. Read metadata from non-executable manifests and verify before loading.

### 14.1. Avoid Letting Plugins Arbitrarily Decide Dependencies

If a plugin can request loading additional modules by names it supplies, the host must apply policy to those requests too. Otherwise, an initially approved plugin can become a stepping stone to load off-allowlist code.

## 15. Risks of In-Process Plugins

In-process plugins typically run with the privileges and access token/identity of the host process. They may be able to:

- Read data the host can read.
- Call APIs the host is allowed to call.
- Access process memory.
- Spawn threads or child processes.
- Open files/sockets.
- Modify global state or hooks.
- Crash or deadlock the host.
- Load additional modules.

This is a consequence of the process model, not a bug unique to any plugin framework.

### 15.1. API Allowlists Are Not Complete Sandboxes

The host may pass only a restricted API table to a plugin. This helps manage functionality and clarify contracts, yet an in-process native plugin can still invoke OS APIs directly with process privileges.

Thus, API allowlists are useful for design and controlling cooperative behavior; they do not form a strong security boundary against malicious native code running in the same process.

### 15.2. Unloading Does Not Undo Every Effect

Unloading a module may unmap code per platform semantics, yet does not automatically:

- Recall data already sent externally.
- Close all handles if the plugin failed to clean up properly.
- Stop threads still running in module code.
- Deregister callbacks registered with the host.
- Revert modifications to global state.
- Remove persistence or side effects created by the plugin.

A lifecycle contract and quiescence checks are required before unloading. If a plugin is untrusted, attempting in-process cleanup also does not replace process isolation.

## 16. Process Isolation and Sandboxes

If a plugin has low trust, running it in a separate process can provide a stronger protective boundary. The host communicates over IPC/RPC and sends only needed data or handles.

A sandbox can combine:

- Separate identity/user.
- Filesystem namespace or path allowlist.
- Network policy.
- CPU, memory, and process limits.
- Restricted capability or permission set.
- System call filtering.
- Containers, job objects, or application sandboxes per platform.
- Restricted IPC endpoints.

~~~mermaid
flowchart LR
    H["Host process"] --> I["Restricted IPC"]
    I --> S["Sandbox boundary"]
    S --> W["Plugin worker"]
    W --> F["Allowed files only"]
    W --> N["Allowed network only"]
    W --> R["Bounded CPU / memory"]
~~~

### 16.1. Sandboxes Must Be Configured per Threat Model

A separate process running under the same user with permission to read the entire filesystem can still cause major damage. The sandbox must restrict the exact resources the plugin does not need.

Check:

- Which files can be read/written?
- Which network destinations are allowed?
- Can child processes be spawned?
- Can devices or secrets be accessed?
- Which IPC channels are open?
- Are memory, CPU, and time limited?
- Can the sandbox be escaped through granted permissions or interfaces?

### 16.2. Do Not Shift Risk from Memory to Protocol

Process isolation reduces certain cross-process memory corruption risks, yet the host must still validate every message. A malicious or compromised worker can send malformed payloads, oversized responses, fake statuses, or repeated requests.

IPC is a trust boundary and must be designed as a security-critical API.

## 17. Least Privilege and Capabilities

**Least privilege** requires each component to receive only the permissions needed for its work. A **capability** is a permission or reference that can be granted to a component to perform a specific action on a resource.

Examples:

- Instead of granting read access to the entire filesystem, the host passes only a handle to one input file.
- Instead of giving a worker access to all databases, the host grants credentials or endpoints for only one set of operations.
- Instead of letting a plugin call all host APIs, the host provides only the required interface.
- Instead of granting general network access, the sandbox allows connecting only to a set of destinations.

Capabilities should:

- Have narrow scope.
- Have bounded lifetime.
- Be revocable if supported by the platform.
- Not be easily escalated into broader permissions.
- Be logged and audited.

A handle is not automatically a safe capability if it allows broad access or is unvalidated on the consumer side. Determine the exact permissions each handle represents.

## 18. Secure Plugin Discovery and Configuration

Plugin discovery is the process of finding installed or permitted plugins. Discovery should not mean loading every file with a matching extension in a directory.

A secure workflow can:

1. Read registries/manifests from trusted sources.
2. Check plugin ID and publisher.
3. Determine allowed versions.
4. Resolve paths within a trusted root.
5. Verify files and dependencies.
6. Check capabilities/policy.
7. Load the module.
8. Initialize under the chosen policy.
9. Record an audit event.

### 18.1. Do Not Scan Arbitrary Data Directories

Avoid automatically loading every file whose name or extension resembles a plugin in:

- Downloads.
- Temp.
- User profiles.
- Upload directories.
- Unverified caches.
- Shared folders.
- Current working directory.

If a product must let users install plugins from arbitrary locations, require a verified import/approval step, copy into a protected installation area, and apply trust policy before loading.

### 18.2. Path Configurations Are Sensitive Data

A config can change:

- Plugin directories.
- Library search paths.
- Executable helper paths.
- Package repositories.
- Update sources.

Permission to edit such configs should match permission to alter code that will execute. If ordinary users can alter paths used by a privileged process, that config becomes a privilege escalation path.

## 19. Installers and Updaters

Even when runtime load paths are safe, installers/updaters can undermine them if they:

- Install binaries into directories writable by ordinary users.
- Extract archives without validating paths.
- Follow symlinks inside packages.
- Update files non-atomically.
- Allow downgrading to vulnerable versions.
- Fail to verify signatures before replacing files.
- Leave wrong file permissions after updates.

### 19.1. Archive Extraction

A plugin package may contain crafted paths to write files outside the installation directory (path traversal) or overwrite other files. Installers must normalize and verify destination paths, reject path traversal, and control symlinks/hardlinks per policy.

### 19.2. Atomic Updates and Rollback

A secure update flow can:

1. Download the package into a protected staging directory.
2. Verify signature, hash, and manifest.
3. Check dependencies and compatibility.
4. Prepare the new version in a separate location.
5. Switch to the new version using an appropriate atomic/transactional operation.
6. Record the active version.
7. If health checks fail, roll back per policy.

Updates must avoid half-old/half-new states. Version metadata must also be protected so attackers cannot downgrade to older vulnerable releases.

## 20. Module Paths and Executable Paths

Search-path risks are not limited to libraries. A program may invoke helper executables by short name:

- `converter`
- `archive_tool`
- `updater`
- `shell`

If the executable resolver searches a PATH containing an untrusted directory earlier in order, a counterfeit helper can be run.

Measures:

- Use absolute paths to installed helpers.
- Set a minimal PATH.
- Check file owner and permissions.
- Never invoke a shell to concatenate command strings from input.
- Pass arguments via safe APIs.
- Verify helper version and integrity.
- Control helper dependencies.

Executable search paths and library search paths are distinct mechanisms, yet both require binding names to permitted files.

## 21. Isolating Caches and Compiled Artifacts

Runtimes may cache resolved modules, compiled binaries, or downloaded plugins. Caches improve speed yet can become a false source of trust if:

- The cache directory allows other users to write.
- Cache keys omit version/architecture.
- Cached artifacts are not re-verified.
- The cache retains old builds after policy revocation.
- Multiple users share a cache without access isolation.
- Build artifacts are produced from untrusted dependencies.

Caches need:

- Appropriate directory permissions.
- Keys bound to content/version/platform.
- Integrity verification.
- Invalidation when a publisher or version is revoked.
- Cache separation across trust domains if needed.
- Safe cleanup without arbitrarily following symlinks.

A cache hit only indicates an artifact matched the cache key; it does not prove the artifact is authorized to execute.

## 22. Telemetry and Auditing for Module Loading

To investigate an unexpected loaded module, the system must record enough information to establish provenance.

Useful fields:

- Process/application identity.
- Plugin ID and publisher.
- Module version.
- Resolved absolute path.
- File identity or content hash when policy allows.
- Signature verification result.
- Dependency list or dependency hashes.
- Search source/loader configuration.
- API/ABI compatibility result.
- Load/unload timestamps.
- Initialization outcome.
- Policy decision and rejection reason.

### 22.1. Monitoring Search Path Changes

Record when:

- Environment contains unusual loader variables.
- Search directories change.
- Plugin path configs are updated.
- A module loads from a user-writable location.
- Dependencies resolve to locations differing from baseline.
- Signatures or hashes mismatch.

Do not log secrets or entire environments that might contain credentials. Record only variables and values permitted by security policy.

### 22.2. Pre-Load and Post-Load Audit Events

Two events can be logged:

- **Load decision:** which module was requested, which file was chosen, which policy applied, and whether the decision was allow/reject.
- **Load result:** loader success/failure, initialization status, and dependency issues.

Pre-load events help investigate decisions; post-load events distinguish policy allows from loader or initialization failures.

## 23. Responding When an Untrusted Module Is Detected

If a binary is found loaded from an unauthorized path or with an invalid signature:

1. Stop loading the module if not yet loaded.
2. Record path, hash, publisher, and request source.
3. Quarantine the file or package per investigation procedures.
4. Identify which process and component loaded it.
5. Check transitive dependencies and related modules.
6. Collect relevant logs/audits.
7. Revoke the version or publisher if needed.
8. If code already ran inside the process, treat the process as potentially compromised.
9. Restart from verified binaries and configs after remediation.
10. Check for persistence or side effects within the scope of privileges the module could have used.

If a malicious module already ran in-process, merely unloading it is insufficient to claim the host is clean. Code may have modified state, spawned threads, opened connections, or written data before detection.

## 24. Testing Search Paths and Plugin Loading

Tests should verify both valid cases and manipulated-path cases.

Tests may include:

- Modules with the same name in both trusted and untrusted directories.
- Altered working directory.
- Environment containing unwanted search-path variables.
- Transitive dependency having a counterfeit copy with the same name.
- Plugin manifest pointing to relative paths.
- Symlink pointing outside the trusted root.
- File swapped between verification and loading.
- Invalid signature or disallowed publisher.
- Incompatible version or ABI.
- Plugin initialization failure.
- Plugin creating callbacks/threads and then requesting unload.
- Interrupted mid-update.

### 24.1. Checking Directory Permissions

Verify:

- Ordinary users cannot write to binary directories.
- Ordinary users cannot replace parent directories.
- Plugin caches are not improperly shared.
- Temp and upload directories are not in search paths.
- Installers set proper owners/ACLs.
- Updaters write only to controlled staging/installation paths.

### 24.2. Negative Case Testing

A security test must confirm that:

- The resolver never picks binaries from untrusted paths.
- Modules fail to load if signature/integrity fails.
- Dependencies do not resolve outside the allowlist.
- Symlinks or path traversal are rejected per policy.
- Environment cannot alter search paths of privileged processes.
- Unloading does not proceed while callbacks or execution references remain.
- Audits clearly record rejection reasons.

## 25. Secure Design Checklist

Before deploying dynamic loading or a plugin system, check:

- [ ] Load only from trusted roots or approved sources.
- [ ] Never use current working directory as a trusted search location.
- [ ] Search paths have controlled order and scope.
- [ ] Environment is sanitized per threat model.
- [ ] Executable and library paths are clearly distinguished.
- [ ] Dependency closure is verified.
- [ ] Plugin IDs are bound to publisher/trust identity.
- [ ] Signatures/hashes are verified before loading.
- [ ] The loaded file is the exact verified file.
- [ ] Directories and files cannot be replaced by untrusted users.
- [ ] Symlinks, reparse points, and TOCTOU are addressed.
- [ ] Plugins have API/ABI versioning and capability policies.
- [ ] In-process plugins are used only when trust level warrants.
- [ ] Risky code is considered for sandboxed separate processes.
- [ ] IPC is authenticated and validated.
- [ ] Updates and rollbacks have integrity protection.
- [ ] Cached artifacts have clear ownership and invalidation.
- [ ] Module loads/unloads are audited.
- [ ] Tests cover untrusted paths and counterfeit dependencies.
- [ ] Incident procedures exist when an already-executed module is found untrusted.

Adjust this checklist to platform and threat model. Not every application needs the same sandbox depth, yet every application loading code must know where that code came from and under what privileges it runs.

## 26. Common Misconceptions

**"A library next to the executable is definitely safe."** No. The directory may be writable by other users, replaceable via parent directories, or redirected via symlinks.

**"Using an absolute path prevents all search-path attacks."** No. Transitive dependencies can still be searched under separate rules; files can also be swapped between verify and load.

**"A signed plugin cannot be malicious."** No. Signatures verify publisher and integrity under a trust model, not safe code behavior.

**"Verifying only the main plugin is enough."** No. Dependency closure, helper executables, and additional modules loaded by the plugin also require policy.

**"Checking a path and loading afterward is always safe."** No. Symlinks or files can be replaced between the two points, creating TOCTOU.

**"Loading a module first and checking metadata afterward is enough."** No. Loading can run initializers or dependency code before the host invokes the entry point.

**"API allowlists turn native plugins into sandboxes."** No. In-process native code normally retains process privileges and can call OS APIs directly.

**"A separate process automatically has least privilege."** No. Identity, filesystem, network, capabilities, and resource limits must be configured.

**"Unloading a plugin erases all of its effects."** No. Side effects, threads, callbacks, files, and created data can persist.

**"Environment variables are just convenient configuration."** No. Several variables directly influence which executables or libraries get loaded.

**"Pre-installed library dependencies are always trustworthy."** No. Sources, versions, paths, and permissions of dependencies can change.

**"A previously verified cached artifact is always safe."** No. Caches can be tampered with, stale, or no longer permitted by policy.

## 27. Self-Check Questions

**Scenario 1.** An application requests a library by short name. The current directory contains a file with the same name and precedes the official library directory in search order. What is the risk?

The loader may select the file in the current directory instead of the official library. If that file is controlled by someone untrusted, this is a form of binary planting/search path hijacking.

**Scenario 2.** A plugin is signed, yet its dependency is found in a user-writable directory. Can the entire plugin be considered safe?

No. The plugin's signature does not verify the selected dependency. Check the dependency closure and ensure the resolver picks files only from authorized sources.

**Scenario 3.** An application canonicalizes a path, checks the file, and loads it a few milliseconds later. An attacker can swap a symlink in that window. What is this issue?

This is TOCTOU: the checked object can differ from the used object. Protect directories, use handle-based operations when supported, and prevent file replacement between verify and load.

**Scenario 4.** A privileged process inherits PATH or loader variables from an untrusted caller. What should be done?

Build a minimal allowlisted environment, strip unnecessary loader-control variables, and use protected paths to executables/modules. This must occur before the loader reads the environment.

**Scenario 5.** Why should you not load a plugin merely to call a function inside it to read its version?

Because loading can execute initializers or dependency code before the version function is called. Read non-executable manifests and verify first.

**Scenario 6.** A native plugin running in the host process is passed only a restricted Host API table. Does that prevent a malicious plugin from calling OS APIs?

No. A restricted API table is a contract and cooperative control tool, not a sandbox for in-process native code.

**Scenario 7.** Why does running a plugin in a separate process still require validating IPC?

A worker can be buggy or compromised and send malformed, oversized, repeated, or invalid-state messages. Process boundaries do not replace protocol validation and authorization.

**Scenario 8.** A malicious plugin is detected as having loaded and then successfully unloaded. Can you conclude the host is clean?

No. The plugin may have spawned threads, modified memory, written files, exfiltrated data, or established persistence. Treat the process as potentially compromised and recover from a trusted state.

## Summary

Loading libraries and plugins is an operation that executes code, so module names, search paths, environments, working directories, dependencies, file identities, and directory permissions all belong to the security surface. Search path hijacking, binary planting, dependency confusion, side-loading, and TOCTOU can cause a loader to select a different binary from the one intended. Verification must cover the dependency closure and ensure the checked file is the exact file loaded.

Signatures, hashes, allowlists, and manifests establish provenance and integrity, yet do not prove code is harmless. Installation directories must be protected; environments controlled; paths and symlinks handled per platform semantics; and low-trust plugins run in separate processes with sandboxes and least privilege. **A secure dynamic loading system must know exactly which code will be loaded, where that code comes from, under which privileges it runs, and which resources it can affect.**
