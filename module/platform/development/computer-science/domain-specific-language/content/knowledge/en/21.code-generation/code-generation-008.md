# Safe Re-Runnable Code Generation

In a project using a Domain-Specific Language (DSL), code generators are frequently run repeatedly: whenever a user edits a DSL file, on every build, when updating a schema, or when deploying new configurations. **Safe re-runnable code generation** is the ability to re-run a generator without producing duplicate data, overwriting changes outside the generator's ownership, leaving the project in an inconsistent state when generation is interrupted, or corrupting existing artifacts.

A safe generator needs to produce predictable outputs, accurately identify the files or regions it owns, write data in ways that minimize partial states, and clearly handle conflicts with human-edited content. When identical inputs and configuration are run repeatedly, results should stay stable. When inputs change, the generator updates only what falls within its scope. When a step fails, users must know which files were created, which were left untouched, and how to recover.

Safe re-runnability is especially critical for DSLs generating source code, configs, schemas, client APIs, migrations, or pipelines. A generator may create hundreds of files; a single uncontrolled re-run can duplicate imports, overwrite custom logic, or accidentally delete files.

## 1. What Is Safe Re-Runnable Code Generation?

A generator is considered safe when multiple runs on the same input do not cause output to drift over time. The basic expectation can be expressed as:

\[
G(I, C) = O
\]

Where:

- `G` is the generator.
- `I` is the input, such as an AST or domain model.
- `C` is the code generation configuration.
- `O` is the output set.

If the input and configuration do not change, re-running the generator should produce identical output deterministically:

\[
G(I, C) = G(I, C)
\]

This is determinism. At the filesystem level, once the first run completes, subsequent runs should not create duplicate content or extra files. The final state should be equivalent to the state after the first run.

Two concepts must be distinguished:

- **Deterministic generation:** identical inputs produce identical content and output paths.
- **Idempotent application:** applying the same result multiple times causes no state changes after the first run.

A generator can be deterministic yet non-idempotent if each run appends the same code snippet to a file. Conversely, a file-write operation can be idempotent while the generated content is non-deterministic due to timestamps or random collection ordering.

## 2. Risks of Running a Generator Repeatedly

Several common failures arise when a generator is not designed for repeated runs:

- **Duplicating content:** every run appends extra imports, route registrations, or methods.
- **Overwriting custom code:** the generator replaces an entire file where users added manual logic.
- **Leftover stale files:** a schema or declaration is removed, yet its generated file lingers.
- **Accidental deletion:** a cleanup step deletes files not created by the generator.
- **Unstable output:** declaration order, temporary names, or formatting change across runs.
- **Partial writes:** the process stops mid-write, leaving files with incomplete content.
- **Concurrent runs:** two generator processes write to the same directory and overwrite each other.
- **Version conflicts:** a new generator interprets legacy metadata differently and loses data.
- **Unsafe paths:** names from the DSL construct paths escaping the target directory or writing to unexpected locations.

These risks do not merely break builds. They can lose data, create noisy Git diffs, or cause deployed code to diverge from DSL intent.

## 3. Designing a Generator with Explicit Inputs and Outputs

Generators should receive a parsed, validated model along with explicit generation configuration. They should not depend on hidden state like the current working directory, system clock, file traversal order, or undeclared environment variables.

A conceptual interface:

```java
record GenerationRequest(
    DomainModel model,
    Path outputDirectory,
    GeneratorOptions options
) {}

record GeneratedFile(
    Path relativePath,
    String content
) {}

interface CodeGenerator {
    List<GeneratedFile> generate(GenerationRequest request);
}
```

Here, `generate` builds a list of results in memory or a plan representation. File writing is separated so paths can be checked, conflicts detected, content compared, and commits executed safely.

Decoupling content generation from filesystem writes yields several benefits:

- The generator can be tested without creating real files.
- The list of files to be created or updated can be previewed.
- Duplicate paths can be checked prior to writing.
- New content can be compared against existing content.
- The full plan can be prepared before making any changes.

## 4. Output Determinism

For safe re-runs, generators must emit stable content. The same model must not produce different content merely because of element order in a `HashMap`, execution time, or machine environment.

Factors to control:

- Sort declarations by an explicit rule when input order has no meaning.
- Preserve order when the DSL treats declaration order as meaningful.
- Normalize newlines, encoding, and indentation.
- Standardize literal formatting, string escaping, and identifier naming.
- Omit timestamps or local machine paths from content when unnecessary.
- Use deterministic naming algorithms for temporary variables and symbols.
- Do not depend on iteration order returned by filesystems or external services.
- Record generator and schema versions intentionally.

For example, if endpoints in a model are stored in an unordered map, the generator can sort by endpoint name before emitting. However, if a route list in the DSL has priority order, sorting would alter semantics and must not be applied.

### 4.1. Newlines and Encoding

One machine might use LF while another uses CRLF. If the generator does not standardize newlines, the same input can yield whole-file diffs across environments. Pick a convention, such as UTF-8 and LF, or follow a consistent project configuration.

If the generator must preserve original newlines inside user-managed regions, distinguish those regions from generated regions. Do not unconditionally normalize the whole file if doing so introduces unnecessary churn.

### 4.2. Stable Generated Names

Generated temporary variable names or IDs should depend on stable logical structure. Incrementing counters tied to unstable traversal orders can shift every name when a declaration is inserted at the top of a list.

Use stable symbol IDs, normalized names, or appropriately scoped hashes. When hashing, specify hash inputs, algorithm, and collision handling; never rely on `Object.hashCode()` if values are unstable across processes.

## 5. Never Append Content Blindly

A common bug is opening a file in append mode and adding code snippets on each run:

```java
Files.writeString(
    outputFile,
    generatedCode,
    StandardOpenOption.CREATE,
    StandardOpenOption.APPEND
);
```

If the generator runs three times, the same snippet appears three times. This only fits true log appending or data streams with defined append semantics. For generated source code or configurations, build the complete content and perform a controlled replacement.

A safer approach:

1. Generate the full new content.
2. Read current content if the file exists.
3. Compare current content against new content.
4. If identical, skip writing.
5. If different and the file is owned by the generator, replace safely.
6. If the file has unmanaged content, report a conflict or use explicitly marked regions.

## 6. Determining Ownership of Generated Files

Generators must know which files they manage. Without ownership information, cleanup or updates can accidentally impact user files.

Ways to identify ownership:

- File headers, e.g., `// Generated by Acme DSL compiler. Do not edit.`
- Manifests listing paths, hashes, and the generator that created the files.
- Dedicated output directories, e.g., `build/generated/`.
- External metadata linking files to model elements or generator IDs.
- Region markers managed inside files.

Header example:

```java
// Generated by Workflow DSL Generator.
// Source: workflows/release.dsl
// Generator-Version: 2.4
```

Headers help humans recognize provenance, yet should not be the sole ownership mechanism if users can edit or delete them. Manifests provide structured data for verification.

### 6.1. Dedicated Generated Directories

Placing output in a directory like `build/generated/` separates generated code from handwritten code. This directory can be wiped and recreated during builds because ownership is unambiguous.

However, if the generator writes into `src/main/java` or user-managed project directories, finer-grained ownership is required. Never assume every file in a source directory can be deleted.

### 6.2. Output Manifests

A manifest can store the list of files created by the generator:

```json
{
  "generator": "workflow-dsl",
  "version": "2.4",
  "files": [
    {
      "path": "generated/ReleaseWorkflow.java",
      "sha256": "..."
    },
    {
      "path": "generated/TaskRegistry.java",
      "sha256": "..."
    }
  ]
}
```

Manifests identify which files belonged to the previous run and help detect manually edited files. Hashes must be computed over content with normalized encoding/newlines, or the hashing policy must be documented.

Manifests must also be updated safely alongside output files. If the new manifest is written while a file replacement fails, ownership state will not reflect what is on disk.

## 7. Generator-Managed Region Markers

Sometimes code must be generated into a file that users also edit. Generator-owned regions can be marked:

```java
// <generated id="imports">
import com.example.runtime.Workflow;
import com.example.runtime.Task;
// </generated>

// User-maintained code below.
public class ReleaseExtension {
    // Users can add custom logic here.
}
```

The generator replaces only content between the `generated` markers, keeping everything outside intact.

Another representation:

```text
# <dsl-generated:routes>
route GET /orders -> OrderController
# </dsl-generated:routes>
```

### 7.1. Markers Must Be Unique and Balanced

The generator must verify:

- Both opening and closing markers exist.
- Region IDs are unique within the same file.
- Closing markers match their opening markers.
- Regions are not nested if nesting is unsupported.
- Content between markers can be replaced safely.

If markers are deleted or malformed, do not guess locations and overwrite the file. Report an ownership or conflict error for the user to resolve.

### 7.2. Do Not Edit Inside Generated Regions

If users directly modify content between markers, the next run replaces those edits. Establish a clear convention: generated regions are not for manual logic. Users should place extensions outside markers or use dedicated hooks/extension points.

If manual edits inside regions must be preserved, the generator needs merge capabilities or explicit extension structures. Markers alone cannot merge two versions of content.

## 8. Detecting Conflicts When Users Edit Generated Files

A generator-created file may still be modified by users. If the generator re-runs and overwrites it, manual edits can be lost.

Conflicts can be detected by comparing the current hash against the hash stored in the manifest:

- `H_generated_previous`: hash of content written by the generator last time.
- `H_current`: hash of content currently on disk.
- `H_new`: hash of content the generator intends to write this time.

Cases:

| Condition | Interpretation | Suggested Action |
|---|---|---|
| `H_current = H_generated_previous` | File unmodified since last run | Safe to update with new content |
| `H_current = H_new` | File already matches desired content | Skip write; update metadata only if needed |
| `H_current != H_generated_previous` and `H_current != H_new` | Unexpected external modification | Report conflict or require merge |
| No prior manifest, yet file exists | Unknown ownership | Do not overwrite by default; ask confirmation or check markers |

This resembles optimistic concurrency control: the generator only updates when the file remains in the state it expects. Never rely solely on timestamps to detect edits, as filesystem resolution and system clocks are not always trustworthy.

## 9. Atomic File Writes

Writing directly to a target file risks leaving partial content if the process stops mid-write. A common technique is writing to a temporary file in the same directory, flushing if needed, and renaming the temporary file onto the target.

Java example:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

static void writeAtomically(Path target, String content) throws IOException {
    Path directory = target.toAbsolutePath().getParent();
    Files.createDirectories(directory);

    Path temporary = Files.createTempFile(directory, ".generated-", ".tmp");
    boolean moved = false;

    try {
        Files.writeString(temporary, content, StandardCharsets.UTF_8);
        try {
            Files.move(
                temporary,
                target,
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING
            );
        } catch (AtomicMoveNotSupportedException ex) {
            Files.move(
                temporary,
                target,
                StandardCopyOption.REPLACE_EXISTING
            );
        }
        moved = true;
    } finally {
        if (!moved) {
            Files.deleteIfExists(temporary);
        }
    }
}
```

This example illustrates single-file atomic replacement. `ATOMIC_MOVE` depends on the filesystem; not all environments support it. Falling back to `REPLACE_EXISTING` lacks the same atomicity guarantee. Systems must decide whether to accept the fallback or abort if atomic moves are unavailable.

Temporary files should be created on the same filesystem as the target to maximize atomic move support. For high durability against power loss, data and metadata may need explicit flushing via OS/API calls; calling `writeString` alone does not guarantee data is persisted durably to storage hardware.

## 10. Safe Multi-File Writes

Atomic moves of individual files do not form an atomic transaction across an entire file set. If a generator creates 20 files and fails on file 12, the directory may hold part new output and part old output.

A safer workflow:

1. Generate all outputs into a staging directory.
2. Validate contents and paths in staging.
3. Compare against current state and detect conflicts.
4. Prepare lists of files to create, update, and delete.
5. Commit changes following a recoverable plan.
6. Update the manifest only after related files have been committed.

For systems demanding strong consistency, use versioned directories and switch an active pointer or symlink after staging finishes. For typical projects, keep a journal recording completed steps and roll back if a step fails.

Note that renaming directories or updating multiple files is not automatically transactional across all operating systems and filesystems. Designs should explicitly state actual guarantees: per-file atomic, best-effort rollback, or whole-output-directory switch.

## 11. Planning Before Writing

Before altering the filesystem, the generator should construct a `GenerationPlan`. The plan can list:

- New files to create.
- Existing files to update.
- Unchanged files.
- Stale files eligible for deletion because they are no longer generated.
- Conflicting files modified outside the generator.
- The new manifest.
- Reason each file is added, updated, or deleted.

Example plan summary:

| File | Status | Action |
|---|---|---|
| `generated/Order.java` | Content changed | Update |
| `generated/Customer.java` | Identical to current content | Skip |
| `generated/Invoice.java` | Does not exist yet | Create |
| `generated/OldReport.java` | Removed from model, ownership verified | Delete |
| `src/CustomExtension.java` | Not owned by generator | Preserve |

Planning separates decision-making from writing. It also allows displaying previews, running dry-runs, and prompting users to confirm risky actions like deletions.

## 12. Dry-Run and Check Modes

A helpful generator usually provides at least three modes:

- **Generate:** performs creation/updating of outputs.
- **Dry-run:** computes the plan without writing files.
- **Check/verify:** checks whether existing outputs match what would be generated; returns non-zero exit status on drift.

Dry-run shows users what the generator intends to do before changing the project. Check mode suits CI: instead of rewriting files, it reports that committed outputs in the repository are out of date.

CLI interface examples:

```text
dsl generate --output build/generated

dsl generate --dry-run --output build/generated

dsl generate --check --output src/generated
```

Specify clearly whether check mode writes caches or metadata. Ideally, check mode leaves the workspace untouched so CI can reliably detect drift.

## 13. Cleaning Up Stale Files

When a user removes a DSL declaration, the generator may stop generating its corresponding file. Old files must be handled, or the output directory accumulates stale code.

However, cleanup is dangerous because it can delete user-created or modified files. Only delete files with verified ownership evidence, such as:

- Path resides in a dedicated output directory wholly managed by the generator.
- File was listed in the previous run's manifest.
- Current hash still matches the hash written by the generator, or policy allows deleting modified files after confirmation.
- File was not relocated or repurposed by another component.

If a file was edited manually, the safe default is reporting a conflict and keeping the file. Users can decide to archive, delete, or merge it.

### 13.1. Do Not Delete Using Uncontrolled Wildcards

Commands like “delete all `*.java` files in the source directory and regenerate” can wipe out handwritten code. Cleanup must rely on the list of generator-owned files, not extensions or similar names.

### 13.2. Deleting Based on Old Manifests

After successful generation, compare the old manifest and new manifest:

- Present in both: check whether to update or skip.
- Only in new manifest: create new.
- Only in old manifest: consider deleting if ownership still holds.

Publish the new manifest only after commit succeeds. Writing the manifest too early can fool the next run into thinking a file was created when it actually does not exist.

## 14. Protecting Output Paths

Declaration names in a DSL can be used to derive filenames. Without validation, names like `../../outside/secret` can make the generator write outside the target directory. This is path traversal.

Principles:

- Accept only name components matching supported grammar and naming rules.
- Never concatenate input data directly into arbitrary paths.
- Normalize target paths and verify they lie beneath the output root.
- Handle symlinks per policy; do not follow symlinks outside managed directories.
- Block absolute names, drive prefixes, or UNC paths if disallowed.
- Check duplicate paths after normalization, including case differences on case-insensitive filesystems.
- Never write into system directories or paths outside configured scope.

Java example:

```java
static Path resolveOutput(Path root, Path relative) throws IOException {
    Path normalizedRoot = root.toAbsolutePath().normalize();
    Path target = normalizedRoot.resolve(relative).normalize();

    if (!target.startsWith(normalizedRoot)) {
        throw new IOException("Generated path escapes output directory");
    }
    return target;
}
```

This is a basic lexical path check. With symlinks, also check resolved real paths and existing parent directories. If an attacker can swap a symlink between checking and writing, a race condition arises; sensitive environments need safer file APIs or isolated build directories.

## 15. Concurrency and Generator Locking

Two generator processes running concurrently on the same output directory can:

- Overwrite each other's outputs.
- Read the same old manifest and write two conflicting new manifests.
- Delete files just created by the other process.
- Mix staging content or share temporary filenames.

Solutions include:

- Use file locks or locking mechanisms per project/output root.
- Create unique staging directories per run.
- Record build IDs or revisions in manifests.
- Verify manifest revision before commit.
- Use optimistic concurrency: if state changed since planning, abort commit and recompute.
- Ensure temporary files do not collide across processes.

Locks need timeouts and clear messages identifying which process holds the lock. Never wait indefinitely if a previous process hung. If lock files can linger after crashes, use a safe stale-lock detection mechanism; removing locks solely by age risks colliding with still-running processes.

## 16. Separating Generated Code from Manual Extensions

If users need to customize behavior, generators should expose extension points instead of requiring direct edits to generated regions.

Design patterns:

- **Partial classes or partial declarations:** generated and custom parts live in separate files combined by a supporting platform.
- **Subclasses or adapters:** generator creates a base class; users write subclasses.
- **Hooks/interfaces:** generator calls user-implemented interfaces or callbacks.
- **Plugin registries:** users register extensions via dedicated APIs.
- **Template overrides:** users replace templates via documented mechanisms.
- **Protected regions:** markers designate user-editable regions the generator must preserve.

Example:

```java
// Generated file: OrderServiceBase.java
public abstract class OrderServiceBase {
    public final void createOrder(Order order) {
        validate(order);
        beforeCreate(order);
        persist(order);
    }

    protected void beforeCreate(Order order) {
        // Extension hook
    }
}
```

Users can implement the hook in a separate class. Regenerating `OrderServiceBase.java` never discards the extension class.

## 17. Compatibility Across Generator Versions

Generators can change naming, output structure, runtime helpers, or metadata. Running a newer generator over older outputs needs to know the prior version and migration rules.

Manifests can store:

- Generator ID and version.
- Input grammar or schema version.
- Manifest format version.
- List of files and hashes.
- Configurations affecting output.
- Build ID or source revision.

When versions change, options include:

- Update directly if legacy output is compatible.
- Run a controlled migration.
- Require wiping and regenerating the generated directory if ownership is unambiguous.
- Refuse to run if a safe transition cannot be determined.

Do not assume every legacy output can be overwritten. If a manifest is absent or unrecognized, the generator needs an adoption mode or user confirmation.

## 18. Code Generation Transactions and Failure Recovery

A code generation run can involve multiple operations: creating directories, writing files, deleting stale files, updating manifests, and emitting source maps. If one step fails, the applied state must be clear.

A commit workflow might be:

1. Parse and validate inputs.
2. Generate all content into staging.
3. Verify paths and ownership.
4. Check conflicts against existing files.
5. Write a journal containing the plan and intended state.
6. Commit new/updated files in chosen order.
7. Execute cleanup of verified stale files.
8. Write the new manifest last.
9. Remove staging and journal once completion is confirmed.

If failure occurs before commit, staging can be deleted. If failure occurs mid-commit, the journal identifies completed steps to resume or roll back. Rollbacks cannot always restore every filesystem metadata attribute, so define clear guarantees and keep backups when data is valuable.

Another option is generating all output into a new versioned directory, then switching an active path upon completion. This minimizes the window where users see half-old, half-new state, though it requires filesystem support for suitable renames and cleanup of old versioned directories.

## 19. Safe Code Generation on Input Errors

Do not start writing official outputs before DSL inputs pass required checks. If the parser or semantic validation finds errors, the generator must decide explicitly:

- Reject the entire generation run.
- Allow partial generation in preview or IDE modes, without publishing as complete artifacts.
- Generate valid independent modules if the contract allows partial builds.

For builds or deployments, the common choice is validating the whole model before writing official outputs. This prevents half the files from reflecting the new model while the other half hold old content.

If the generator supports partial generation, outputs should be marked incomplete or placed in separate staging. Runtimes must never load them as validated artifacts.

## 20. Dry-Run, Diffs, and User Experience

A safe generator should explain ahead of time what it is about to change. Dry-run can output:

```text
CREATE  generated/Order.java
UPDATE  generated/Customer.java
SKIP    generated/Registry.java (unchanged)
DELETE  generated/LegacyOrder.java (owned, unchanged)
CONFLICT generated/Payment.java (modified outside generator)
```

Diffs help users review actual changes. For large files, display summaries or paths and hashes; for risky changes, show full content or diffs.

`--check` mode in CI can fail if generated files diverge from expected output. This catches developers who forgot to run the generator or committed stale output.

Messages must clearly distinguish:

- Output created.
- Output updated.
- Content unchanged and skipped.
- Conflict needing resolution.
- Stale files needing cleanup.
- Generation failed and output was not completely committed.

## 21. Java Example: Comparing Before Writing

A simple operation is writing only when content changes:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

static boolean writeIfChanged(Path target, String generated)
        throws IOException {
    if (Files.exists(target)) {
        String current = Files.readString(target, StandardCharsets.UTF_8);
        if (current.equals(generated)) {
            return false;
        }
    }

    writeAtomically(target, generated);
    return true;
}
```

The function returns `false` if content is unchanged and `true` if written. It avoids updating timestamps and producing unnecessary diffs when outputs match.

However, this function does not verify ownership on its own. If the file exists and contains user-written code, it still overwrites. In a real system, check manifests, headers, or markers before calling `writeAtomically`.

## 22. Example: Manifests and Detecting Out-of-Band Edits

A manifest can store hashes of content generated in the previous run. Conceptual flow:

```java
String previousHash = manifest.hashFor(relativePath);
String currentHash = sha256IfExists(target);
String newHash = sha256(generatedContent);

if (previousHash == null && currentHash != null) {
    throw new GenerationConflict("Existing file has unknown ownership");
}

if (previousHash != null
        && currentHash != null
        && !previousHash.equals(currentHash)
        && !newHash.equals(currentHash)) {
    throw new GenerationConflict("Generated file was modified manually");
}

if (!newHash.equals(currentHash)) {
    writeAtomically(target, generatedContent);
}
```

This is illustrative logic. Additional handling is needed for deleted files, unreadable hashes, corrupted manifests, changed paths, and differing generator versions. Hashes only detect changed content; they do not identify who edited the file or why.

## 23. Testing Re-Run Safety

Generator tests should run the same input multiple times and compare both file contents and filesystem state.

### 23.1. Idempotence Tests

1. Generate code the first time.
2. Snapshot file contents and file list.
3. Re-run with identical inputs.
4. Assert file contents and file list did not change.
5. Assert no code snippets or imports were duplicated.

### 23.2. Deterministic Output Tests

Run the generator on the same model with varied collection iteration orders or module load orders when order has no meaning. Results must match.

### 23.3. Conflict Tests

Manually edit a generated file and re-run. Assert the generator reports a conflict or preserves custom parts per policy rather than silently overwriting.

### 23.4. Cleanup Tests

Remove a declaration from the DSL. Assert only files verified by the manifest as generator-owned are considered for deletion. Handwritten files and externally edited files must be preserved or require confirmation.

### 23.5. Mid-Run Failure Tests

Simulate a failure while writing the second file or updating the manifest. Assert the system can roll back, resume, or report partial status clearly. Never report success if only part of the output was committed.

### 23.6. Path and Concurrency Tests

Test names containing `..`, absolute paths, separator characters, and symlinks. Run two generators concurrently against one output root to verify locking or optimistic concurrency prevents mutual overwrites.

## 24. Workflow for Safe Re-Runnable Code Generation

A pipeline can be organized as follows:

```mermaid
flowchart TD
    A[Parse DSL] --> B[Validate model]
    B --> C[Generate in memory]
    C --> D[Build generation plan]
    D --> E[Validate paths and ownership]
    E --> F[Detect conflicts]
    F --> G[Write staging output]
    G --> H[Commit atomically or with journal]
    H --> I[Cleanup owned stale files]
    I --> J[Write manifest]
    J --> K[Report result]
```

Key steps:

1. **Parse and validate:** do not emit official output from an invalid model.
2. **Generate deterministically:** identical input/config yields identical content.
3. **Plan:** classify create, update, skip, delete, and conflict.
4. **Verify ownership:** know exactly which files or regions the generator may touch.
5. **Verify paths:** ensure outputs stay inside permitted roots.
6. **Write staging:** prepare all contents before committing.
7. **Commit:** use atomic per-file replacement or suitable transaction mechanisms.
8. **Cleanup:** delete only stale files with verified ownership.
9. **Update manifest:** record metadata after related changes complete.
10. **Report:** provide clear diffs, conflicts, and completion status.

## 25. Key Design Principles

- **Separate generate from write:** inspect and preview results before changing the filesystem.
- **Deterministic output:** normalize ordering, encoding, newlines, names, and literals.
- **Never append blindly:** build complete content, compare, and replace under control.
- **Track ownership:** use dedicated directories, manifests, markers, or reliable metadata.
- **Protect manual edits:** detect conflicts instead of overwriting silently.
- **Write atomically:** use staging files and atomic moves when supported by the environment.
- **Manage multi-file writes:** use commit plans, journals, or versioned directories.
- **Evidence-based cleanup:** delete only files truly owned by the generator.
- **Block path traversal:** normalize and validate paths beneath the output root.
- **Coordinate concurrent runs:** lock or verify revisions before commit.
- **Provide extension points:** let users customize in regions safe from overwrites.
- **Version metadata:** manifests record generator, schema, and relevant configs.
- **Offer dry-run and check modes:** enable previews and CI drift detection.
- **Test failure paths:** test crashes, conflicts, cleanup, malicious paths, and concurrency.

Safe re-runnable code generation turns a generator into a reliable part of the DSL development lifecycle. When outputs are deterministic, file ownership is tracked, changes are planned upfront, writes are recoverable, and manual edits are protected, users can run generators repeatedly without fearing duplicated code or out-of-scope data loss. This provides the foundation for reliably automating code generation across IDEs, build pipelines, and deployment workflows.
