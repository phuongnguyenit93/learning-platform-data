# Access Permissions and Integrity of the AppCDS Shared Archive

*Parent topic: AppCDS Operations — Java 10. This lesson focuses on protecting the **shared archive (class data archive, typically a `.jsa` file)** of Class Data Sharing (CDS) / Application Class-Data Sharing (AppCDS): who may create, read, modify, or replace the archive; which integrity checks exist; and how to handle immutable deployment, verification, and recovery when the archive is unusable. Content uses only knowledge still applicable in modern Java. Examples run on JDK 17 or later on HotSpot with CDS support.*

## 1. Why Does an Archive Need Protection?

AppCDS lets the JVM store prepared class data in a **CDS archive** so subsequent launches can load faster. For read-only metadata pages, multiple compatible JVMs on the same host can memory-map the same data, reducing memory duplication and class-processing time. Java 10 introduced archiving application classes via JEP 310; later JDK releases continued refining archive creation and usage.

In return, the archive becomes a **JVM input artifact**. Each starting process may read this file **very early**, before application `main` code executes custom checks. If the archive path is replaced by an unauthorized actor, corrupted during distribution, or mismatched with the JDK/JAR version, startup may fail or the JVM may skip CDS optimization depending on configuration.

Therefore, two distinct properties must be managed:

1. **Access control:** only trusted principals may create, overwrite, delete, or replace the archive and its parent directories; production JVMs receive read-only access to the right artifact.
2. **Integrity:** the archive has not been modified unauthorizedly or accidentally compared to the built/approved release; if altered or incompatible, the pipeline must detect and handle it.

**Crucial point:** **read-only** pages memory-mapped by the JVM **do not mean** the `.jsa` file on disk is protected from overwriting. Read-only memory mapping protects process memory regions; file and directory permissions are the responsibility of the OS, build/deployment pipeline, and operators.

## 2. Learning Objectives

After this lesson, you can:

1. Explain accurately that a `.jsa` archive holds JVM-prepared class data, not a shared Java heap.
2. Distinguish protecting **mapped memory pages** from protecting the **archive file and path to that file**.
3. Design permissions across three roles: build account, deployer account, and runtime application account.
4. Understand permissions/ACLs, parent directory rights, symlinks, renames, and TOCTOU.
5. Use `-XX:+VerifySharedSpaces` to detect certain archive corruption via CRC32.
6. Distinguish CRC32 (accidental corruption check), SHA-256 (cryptographic digest), and **source authentication** via signatures or manifests from trusted channels.
7. Create and use a dynamic archive on JDK 17+, confirming application classes genuinely load from `shared objects file`.
8. Test a read-only archive and understand why archives should be immutable in production.
9. Handle archives incompatible due to JDK/JAR/classpath changes without jumping to conclusions about an attack.
10. Design versioned releases, stage–verify–publish, rollout/rollback, and monitoring for CDS errors.
11. Choose between fail-open optimization (running without AppCDS) or fail-fast per product contract; never use `-Xshare:on` as a production default just to probe archives.
12. Avoid destructive tests by testing only on temporary files/copies of archives.

## 3. What Exactly Is the "Shared Archive"?

An AppCDS file `app.jsa` stores class information HotSpot can reuse. It uses an **internal JVM format**, not a general business data format, not a regular JAR, and not an object/JSON store updated by the application.

```text
       Build / training process (authorized to create archive)
                         |
                         v
              app.jar + matching JDK
                         |
                         v
                 verified app.jsa
                         |
                    [publish]
                         |
          +--------------+--------------+
          |                             |
      Production JVM A              Production JVM B
     reads app.jsa (RO)            reads app.jsa (RO)
     eligible class data           eligible class data
     private heap/threads          private heap/threads
```

This diagram shows only trust relationships and usage; JVMs must still be compatible with the archive, classpath/JAR, and runtime conditions. Read-only sharing does not turn `static` fields, stacks, Java heaps, or business objects into shared data.

### 3.1. Default Archive vs. Application Archive

- **Default CDS archive:** many modern JDK distributions bundle an archive for core classes, usually inside the JDK install directory. Manage its permissions alongside the runtime image/JDK; never modify it from an application account.
- **Application archive:** supplementary archive built by build/CI/deployment for eligible application classes; may be **dynamic** or **static**. Protect it like any release artifact.
- **Dynamic archive:** can be created with `-XX:ArchiveClassesAtExit=app.jsa` on JVM exit, layered over a suitable base archive. Useful workflow on JDK 17+.
- **Static archive:** can be created with a class list and `-Xshare:dump`; apply the same storage permissions and verification.

**Do not carry instructions requiring `-XX:+UseAppCDS` from legacy commercial/historical setups into JDK 17+ defaults.** The examples below use options supported in Java SE 17 documentation.

## 4. Two Layers of Protection to Distinguish

| Protection Layer | Example | What It Protects | What It Does Not Protect |
| --- | --- | --- | --- |
| OS memory mapping | Archive metadata pages mapped read-only | Process cannot directly write to those read-only mapped pages | Does not stop users with disk permissions from modifying the file |
| File permissions/ACLs | Runtime user has only read access to `app.jsa` | Limits writes/deletes by unauthorized principals | If parent directory allows renaming, file-only permissions may not suffice |
| Directory permissions | Only trusted deployer can create/delete/rename in release dir | Prevents swapping the file at that path | Does not validate artifact contents if the build source itself was compromised |
| HotSpot CRC check | `-XX:+VerifySharedSpaces` | Detects accidental corruption via CRC32 | Not a cryptographic signature; does not prove publisher identity |
| SHA-256 from trusted manifest | Archive hash matches approved digest | Detects contents differing from approved build | Self-computed, self-trusted hashes do not prove release origin |
| Digital signature / trusted provenance | Signed manifest, image digest, registry policy | Proves artifact belongs to approved release when verified against policy | Does not fix runtime permissions, JDK/JAR compatibility, or races by itself |
| CDS compatibility checks | `cds`/`class+load` logs | Shows whether the JVM loaded the archive and classes | Not a cryptographic authentication mechanism |

**A secure system requires defense in depth**, not merely enabling one JVM flag or setting a read-only file bit.

## 5. Role-Based Permission Model

Define three distinct roles:

| Role | Needed Permissions | Should Not Have |
| --- | --- | --- |
| **Build/training job** | Read authorized JDK, classpath/JAR; create archive in isolated build area | Arbitrary write access to released production archives |
| **Trusted deployer/release job** | Read and verify artifacts; place archive into release directory; manage release switches | Serving live business traffic with build/admin privileges |
| **Runtime process** | Read exact JDK, JAR, archive and traverse parent directories | Overwriting, renaming, deleting `.jsa`, or modifying release directory |

A common pattern:

- CI builds `app.jar` and `app.jsa` using the chosen runtime version.
- CI or the release pipeline records digests, provenance, and JDK/JAR info in a build manifest.
- A trusted deployer fetches artifacts from a verified source, stages them, and checks integrity.
- The deployer publishes into an immutable release directory.
- The Java service user can only **read** the archive, JAR, and runtime image; it lacks write permission on their containing directories.

### 5.1. Read Access Differs from Write Access

The JVM needs to **read and map** the archive at runtime. Normally it needs no write permission on `app.jsa` when using `-XX:SharedArchiveFile`. If the application user retains write access to the archive, a compromise in the business process could corrupt an artifact shared by other Java processes.

Conversely, the **account creating the archive** with `ArchiveClassesAtExit` needs write access in the output directory during training. Therefore, **build the archive before applying read-only runtime permissions**. Never attempt to generate a new archive inside an immutable release directory using a read-only account.

### 5.2. Parent Paths Matter as Much as File Permissions

On POSIX, reading a file inside a directory typically requires **traverse** (`x`) permission on parent directories and read (`r`) permission on the file. Creating, deleting, or renaming directory entries is controlled primarily by **directory permissions**, not just the file's read-only bit.

For instance, `chmod 0444 app.jsa` inside a directory where an untrusted user can rename or unlink entries does not prevent replacing the contents served at path `app.jsa`. Windows similarly controls folder and file rights via ACLs, not just the Explorer "Read-only" attribute.

**Protect the entire directory tree**, especially release directories, JDK installs, JARs, and archives. Never set permissions on the leaf file alone and stop there.

## 6. Linux Permission Example: Least Privilege Instead of a Single chmod

Suppose the release pipeline created `release-317` containing `app.jar` and `app.jsa`, with dedicated service accounts/groups.

Basic permissions inside a test directory you own:

```bash
# Run only on release-317 that you created yourself.
chmod 0750 release-317
chmod 0440 release-317/app.jsa
chmod 0440 release-317/app.jar

# Check current permissions and owner/group.
stat -c '%a %U %G %n' release-317
stat -c '%a %U %G %n' release-317/app.jsa
namei -l release-317/app.jsa
```

These commands **do not set trusted ownership/group by themselves**; in production, operations must assign appropriate ownership/ACLs, typically separating the deployer identity from the runtime identity. `0440` lets owner and group read with no write bits; `0750` lets owner manage the directory and group traverse/read. If the runtime user is not in that group, it will fail to read the file.

Cautions:

- Do not require production runtimes to run as `root` just to read an archive.
- Do not place archive directories inside paths writable by all local users.
- Do not run `chmod 777` to "fix" AppCDS permission errors.
- Do not place archives inside end-user upload directories.
- Do not assume POSIX file modes apply to Windows or every network filesystem: use platform-native ACLs.
- The commands above are **POSIX examples**; Windows PowerShell/ACLs require a different procedure.

**Note:** file owners or administrators can alter permissions per OS policy; a read-only bit is no absolute barrier against admins or compromised accounts.

## 7. Inspecting Permissions on Windows Example

PowerShell lets you inspect surface attributes and ACLs of an archive:

```powershell
Get-Item .\app.jsa | Select-Object Name, Length, IsReadOnly
Get-Acl .\app.jsa | Format-List Owner, Access
Get-Acl . | Format-List Owner, Access
```

These are read-only examples run in the archive directory. `IsReadOnly=True` can be informative, yet **does not prove real ACLs deny all modification, deletion, or replacement**. Inspect the service identity, parent directory ACLs, inherited ACLs, delete/rename rights, and group memberships.

In a test on modern Windows/JDK, the generated archive carried the read-only attribute. Even so, **do not rely on every vendor/JDK/OS setting that attribute automatically**. Verify actual environment ACLs. Even with the read-only attribute set, deployments still require explicit owner/write ACL policies.

When using Windows service accounts or NTFS ACLs, configure least-privilege ACLs via deployment automation rather than running `icacls /grant Everyone:F` to silence access-denied errors.

## 8. Protecting the Archive Against Path Substitution

A dangerous scenario:

1. Deployment verifies the digest of `/srv/app/current/app.jsa`.
2. An untrusted user alters a symlink or entry in `current` or a parent folder.
3. The JVM later launches with the **exact same path string**, now pointing to a different artifact.

This is a **time-of-check to time-of-use (TOCTOU)** flaw. Even after passing a SHA-256 check, a path swap afterward can cause the JVM to open a different file.

Mitigations:

- Prevent untrusted accounts from writing, altering symlinks, or renaming inside the release root.
- Prefer **versioned, immutable release paths** over in-place updates of the same file.
- Verify, stage, and publish inside areas controlled exclusively by the trusted deployer.
- If using a `current` symlink, restrict symlink updates to the trusted deployer and control rollout operations.
- Never feed unvalidated request input or untrusted config directly into `-XX:SharedArchiveFile`.
- Ensure runtime image, JAR, classpath, and archive within a release match compatibly.

**Do not rely on `Files.isReadable`, `Files.isWritable`, or a hash check inside `main` as adequate protection**, because by the time `main` runs the JVM may already have read the archive. Verify artifacts **before JVM startup** in a trusted pipeline/wrapper.

## 9. Integrity: Separate Questions

When calling an archive "intact," distinguish:

1. **No physical/accidental corruption:** bytes did not flip in storage or transit.
2. **Matches the approved release:** bytes match the specific release artifact.
3. **Trusted origin:** artifact was produced by an authorized pipeline/publisher, not crafted and self-hashed by an attacker.
4. **Compatible with JVM/JAR:** runtime can parse the archive and use archived classes.

A CRC check helps with question 1, but **does not answer 2, 3, or 4**. Similarly, checking SHA-256 against a manifest answers question 2 if the manifest is trusted, without replacing question 4.

### 9.1. CRC32: Corruption Detection, Not a Signature

HotSpot provides:

```bash
java -XX:+VerifySharedSpaces -XX:SharedArchiveFile=app.jsa -cp app.jar ArchiveSecurityDemo
```

Per Oracle Java SE 17 docs, `-XX:+VerifySharedSpaces` instructs the JVM to verify the archive using **CRC32 checksums** before use, targeting **accidental corruption during transit or storage**.

CRC32 is a **checksum**, not a keyed anti-tampering algorithm. An attacker who can create or edit an archive can recompute matching checksums; thus **CRC32 does not authenticate publisher identity**. Oracle also emphasizes preventing unauthorized archive modification.

**Do not market `-XX:+VerifySharedSpaces` as "enabling digital signatures for AppCDS."** It is a clearly bounded integrity check.

### 9.2. SHA-256: Checking Bytes Against a Trusted Digest

SHA-256 is a cryptographic hash function identifying bytes:

```text
SHA-256(bytes of app.jsa) = 256-bit digest (64 hex chars)
```

If the archive's computed digest **matches** the digest from a **verified manifest/metadata retrieved over a trusted channel**, you have strong evidence the bytes match the approved build.

However, **if you hash a file and trust that self-computed hash**, you only know the file's hash—not that the file is trustworthy. If an attacker replaces both `app.jsa` and `app.jsa.sha256`, a naive check still passes.

To authenticate origin, layer one or more controls:

- signed release manifests / digital signatures verified against trusted public keys or policy;
- artifact registries with identity/provenance and strict publish controls;
- container image digests from verified deployment channels;
- pre-verification before placing artifacts into release folders non-writable by runtime users.

Do not invent custom cryptography for archives; use organization-approved signing and verification tooling.

## 10. Checking SHA-256 with OS Tools

On Linux/macOS with matching tools:

```bash
sha256sum app.jsa

# If a trusted release provides a sha256sum-style manifest:
sha256sum --check app.jsa.sha256
```

`sha256sum` is standard GNU tooling on Linux; macOS can use `shasum -a 256` or equivalent. `--check` only **verifies the artifact matches the manifest** if the manifest came from a trusted source in valid format. Never download both archive and checksum from an untrusted source and treat their match as authentication.

In Windows PowerShell:

```powershell
Get-FileHash -LiteralPath .\app.jsa -Algorithm SHA256
```

Output shows `Algorithm`, `Hash`, and `Path`; **actual hashes vary with archive contents**, JDK build, class set, and dump. Never pin a fixed digest across arbitrary machines.

### 10.1. When Should Digest Verification Happen?

A sound sequence:

1. CI builds the archive from pinned runtime/JARs and pushes to artifact storage.
2. CI emits the digest manifest and signs/attests it per policy.
3. Deployer pulls archive, JAR, and manifest from trusted storage.
4. Deployer **verifies the manifest**, then compares archive byte digests.
5. Deployer places verified files into a release directory managed solely by the trusted account.
6. Service JVM reads the archive from that fixed path inside the release.
7. On update or rollback, switch atomically/cleanly to another verified release.

**Do not make the Java app check its own archive inside `main` and call that pre-load protection**: JVM startup ordering does not work that way.

## 11. Java 17+ Program: Streaming SHA-256 Verification

A small Java tool can compute digests without loading the whole `.jsa` into heap. **Run this tool as a standalone preflight step before starting the production app**, not inside `main` of the app that reads the archive.

Create **`ArchiveSha256.java`**:

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.HexFormat;

public class ArchiveSha256 {
    public static void main(String[] args) throws Exception {
        if (args.length < 1 || args.length > 2) {
            throw new IllegalArgumentException(
                    "usage: ArchiveSha256 <file> [trustedSHA256]");
        }

        var digest = MessageDigest.getInstance("SHA-256");

        try (var in = Files.newInputStream(Path.of(args[0]))) {
            var buffer = new byte[8192];
            int count;
            while ((count = in.read(buffer)) != -1) {
                if (count > 0) {
                    digest.update(buffer, 0, count);
                }
            }
        }

        var actual = digest.digest();
        System.out.println("sha256="
                + HexFormat.of().formatHex(actual));

        if (args.length == 2) {
            var expected = HexFormat.of().parseHex(args[1]);
            boolean match =
                    MessageDigest.isEqual(actual, expected);
            System.out.println("matchesTrustedDigest=" + match);
            if (!match) {
                System.exit(3);
            }
        }
    }
}
```

Compile and run from **a JVM separate from the protected application**:

```bash
javac --release 17 ArchiveSha256.java

# Print digest to compare against external manifest:
java ArchiveSha256 app.jsa
```

Stdout looks like:

```text
sha256=<64 hex digits of the specific archive>
```

This is a **format illustration**, not fixed literal output: the value depends on `app.jsa` bytes. When passing a second argument of 64 hex characters **from a trusted manifest**:

- If matched, prints `matchesTrustedDigest=true` and exits 0.
- If mismatched, prints `matchesTrustedDigest=false` and exits 3.
- Missing or unreadable files throw `IOException`.
- Malformed hex throws `IllegalArgumentException` from `HexFormat.parseHex`.

Tested on modern Java, compiled at Java 17 level: matching digests exited 0, intentionally mismatched digests exited 3. `HexFormat` arrived in Java 17, not a required Java 10 API.

**Security limitation:** this is **digest verification**, not digital signature or publisher verification. You must protect the source of the trusted digest and the artifact path against TOCTOU.

## 12. Runnable AppCDS Example on Java 17+

To test an archive realistically, use a tiny two-class app. Create **`ArchiveSecurityDemo.java`**:

```java
public final class ArchiveSecurityDemo {
    private static int processRuns;

    static final class Helper {
        static String message() {
            return "class metadata ready";
        }
    }

    public static void main(String[] args) {
        processRuns++;

        System.out.println("processRuns=" + processRuns);
        System.out.println("message=" + Helper.message());
    }
}
```

Compile and create JAR:

```bash
mkdir classes
javac --release 17 -d classes ArchiveSecurityDemo.java
jar --create --file app.jar --main-class ArchiveSecurityDemo -C classes .
```

Run these commands inside an **isolated demo directory**; make sure `app.jar`/`classes` do not overwrite other needed files. Using classes inside a JAR models the AppCDS workflow that can archive application classes.

Normal run:

```bash
java -cp app.jar ArchiveSecurityDemo
```

Stdout:

```text
processRuns=1
message=class metadata ready
```

### 12.1. Creating a Dynamic Archive at Build/Training Time

```bash
java -XX:ArchiveClassesAtExit=app.jsa -cp app.jar ArchiveSecurityDemo
```

Application stdout remains:

```text
processRuns=1
message=class metadata ready
```

On an eligible HotSpot runtime, the JVM creates `app.jsa` on process exit. **This step requires write permission to the output directory**. Afterward, record the digest and place the archive into an immutable release package. Dynamic archives require a compatible base CDS archive; **do not pass `-Xshare:off` during dynamic dumping**.

### 12.2. Running with the Released Archive

```bash
java -XX:SharedArchiveFile=app.jsa -XX:+VerifySharedSpaces -cp app.jar ArchiveSecurityDemo
```

The application still prints:

```text
processRuns=1
message=class metadata ready
```

Depending on runtime/JVM flags, extra diagnostics may appear. If the archive is corrupted, incompatible, or rejected, startup outcome depends on configuration and implementation; never treat the stdout above as guaranteed regardless of storage errors.

### 12.3. Proving Application Classes Load from the Archive

```bash
java -XX:SharedArchiveFile=app.jsa -XX:+VerifySharedSpaces -Xlog:class+load=info -cp app.jar ArchiveSecurityDemo
```

Inspect log lines containing `ArchiveSecurityDemo`. On HotSpot with a matching dynamic archive, logs can show:

```text
[...][info][class,load] ArchiveSecurityDemo source: shared objects file (top)
[...][info][class,load] ArchiveSecurityDemo$Helper source: shared objects file (top)
```

`[...]` **abbreviates timestamp/log fields** in the example, not byte-for-byte stdout. `(top)` indicates the class came from the upper/dynamic archive layer in a two-layer setup; other JDKs or archive types may print `source: shared objects file` without `(top)`.

**An existing `app.jsa` file is not proof the JVM loaded application classes from it.** `class+load` logs show whether classes actually came from the shared archive. These logs also do not replace artifact signature/provenance checks.

### 12.4. An Archive Marked Read-Only Still Works

Once a valid `app.jsa` exists, a copy protected with read-only permissions can be deployed:

- **Build/training** must create the archive and needs write access in the build area.
- **Runtime** only reads the archive. If OS permissions allow reading and mapping, the JVM can use read-only files.

In a test on modern Windows/HotSpot, a `.jsa` marked `IsReadOnly=True` ran cleanly with `-XX:+VerifySharedSpaces`; application classes logged as loaded from the shared archive. **Do not assume a file's read-only attribute alone secures production.** Directory ACLs and trust boundaries must still be sound.

Every run prints `processRuns=1` because static variables are initialized separately per process; archives never turn business data into shared memory.

## 13. Testing Integrity Errors: Use Only Copies in Isolated Environments

A safe diagnostic test can make a **test copy** of an archive and flip one byte in the copy to observe the JVM rejecting a corrupted archive. **Never do this to a production archive** or a file actively mapped by multiple JVMs.

In a separate test environment, learners should:

1. Create `valid.jsa` with the training JDK.
2. Create `corrupted.jsa` inside a dedicated temp folder.
3. Modify bytes **only on the copy**; note its SHA-256 differs from the original.
4. Run the test with `-XX:+VerifySharedSpaces` and `-Xshare:on` so the failure surfaces clearly.
5. Read logs and exit codes without depending on exact error strings across all JDKs.
6. Delete test files when finished; never publish tampered copies to production.

Command testing the JVM on an archive **intentionally corrupted in a test environment**:

```bash
java -XX:+VerifySharedSpaces -Xshare:on -XX:SharedArchiveFile=corrupted.jsa -cp app.jar ArchiveSecurityDemo
```

A test on modern HotSpot with a dynamic archive altered by one byte inside the checksummed region printed:

```text
Checksum verification failed.
Unable to use shared archive.
```

And the process **exited non-zero**. Exact wording and checked regions depend on JDK and corruption type; the test checks that the bad archive is rejected.

**Crucial:** `-Xshare:on` enforces CDS success and per Oracle docs is intended primarily for **testing**, as it can prevent JVM startup if an archive is incompatible. **Do not use `-Xshare:on` as a production default** solely to force archive usage. In production, choose between fail-open (still runs without optimization) or fail-fast at the distribution layer **before JVM start**.

### 13.1. Why Is CRC Checking Insufficient Against Tampering?

A random bit flip can be caught by CRC, yet an attacker capable of crafting a modified archive can easily compute a matching checksum too. There is no secret key or public-key trust verification in `VerifySharedSpaces`.

To guarantee protection against unauthorized replacement, ensure:

- trusted build/deploy sources;
- proper directory and artifact permissions;
- digest matching a signed/trusted release manifest;
- runtime uses only verified artifacts;
- immutable release policies lock changes during use.

Never treat "CRC PASS" as proof of who built the archive.

## 14. Immutable Publishing Workflow

A practical model:

```text
BUILD (CI account)
  |
  |-- built app.jar
  |-- app.jsa built from matching JDK/JAR
  |-- manifest recording JDK, app version, digests
  |
  v
TRUSTED ARTIFACT STORAGE
  |
  |-- signed / verified metadata
  |
  v
STAGING AREA (writable only by deployer)
  |
  |-- verify hashes + provenance
  |-- class load / compatibility smoke tests
  |
  v
RELEASE DIRECTORY NON-WRITABLE BY RUNTIME
  |
  |-- r1/app.jar + r1/app.jsa
  |-- r2/app.jar + r2/app.jsa
  |
  v
JVM RUNTIME: reads strictly one release
```

### 14.1. Stage First, Then Publish—Never Edit an Active Archive

When a new release arrives:

1. Use a staging folder **separate** from the live release serving traffic.
2. Verify manifest signatures and hashes on staged files.
3. Smoke test with the exact JDK/JAR that will run in production.
4. Apply ownership/ACLs for the new release.
5. Publish to a path controlled solely by the trusted deployer.
6. Switch the service to the new archive during an orderly restart/rollout.
7. Retain the prior release long enough per rollback policy, then clean up.

If renaming/moving atomically, rely on atomic semantics only where the filesystem/provider guarantees them (e.g., same filesystem and supporting APIs). **Do not assume cross-volume copies or symlink flips are atomic transactions in every environment.**

### 14.2. Why Not Modify `app.jsa` In Place?

Multiple JVMs can map regions of the same archive file. Overwriting a mapped file can expose running or starting processes to inconsistent OS/JVM states, causing CDS errors or undefined unsupported behavior.

Safer practice is releasing `app-v2.jsa` or an entire new release directory and testing before switching. An AppCDS archive is an **immutable build artifact**, not a database updated concurrently by writers.

### 14.3. Rollback Procedure

If a new release has a faulty archive, revert the application to the **tested bundle of JDK/JAR/archive together**. Never roll back `app.jar` alone while leaving an archive built from another version. Verify class-load logs and startup times after rollback.

**Do not reuse a pseudo-immutable path** that gets silently overwritten across releases. Record exact paths and artifact digests in the deployment manifest.

## 15. Archive Compatibility and Integrity Are Two Separate Issues

| Condition | CRC32 | SHA-256 vs. Trusted Digest | Usable by JVM? |
| --- | --- | --- | --- |
| Right bytes, matching JDK/JAR | Usually passes | Passes | Usable if other CDS conditions match |
| Some bytes corrupted | Can fail if checked region affected | Fails | May be skipped, error, or fall back |
| Right bytes, different JDK build | Can pass | Passes | Still likely rejected as incompatible |
| Right bytes, JAR classpath changed | Can pass | Passes | May reject archive or skip some classes |
| Replaced by attacker with new checksum | CRC does not verify publisher | Fails if trusted digest unchanged | Must not be used by JVM; stop at trust boundary |
| Archive and untrusted manifest both altered | CRC may pass | Hash matches fake manifest | Never treat as safe; authenticate manifest |

**Note:** archive compatibility depends on JVM implementation/build, runtime image, classpath, JARs, class eligibility, loader/module setup, and flags. There is no universal `.jsa` across all JDKs/vendors/OSes.

### 15.1. Build the Archive with the Same JDK Used at Runtime

In pipelines, record at least:

- JDK vendor, build, and runtime feature/update.
- CPU architecture/OS and runtime image.
- Hashes of application JAR and key classpath JARs.
- JVM options used to build the archive and run smoke tests.
- `.jsa` hash and provenance manifest.
- Smoke test results from `-Xlog:class+load=info`.
- Deployment version ID and build timestamp.

When upgrading the JDK or changing JARs, **rebuild the archive** per policy. Never use a passing CRC as an excuse to skip compatibility checks.

## 16. Choosing Behavior When an Archive Is Missing or Unreadable

Many environments treat CDS/AppCDS as an **optimization**, not a mandatory functional requirement. Possible situations:

- Archive file missing.
- Java service user lacks read permission.
- Archive bytes corrupted.
- Archive built by wrong JDK build.
- JAR/classpath changed.
- Platform does not support a specific archive mode/option.
- JVM reads archive yet some application classes fail to load from it.

### 16.1. `-Xshare:auto` vs. `-Xshare:on`

Per Oracle:

- `-Xshare:auto`: tries enabling CDS when possible, skipping CDS if unusable.
- `-Xshare:on`: requires CDS; reports an error and JVM can exit if unusable. Docs recommend **not using as a default production setting**.
- `-Xshare:off`: disables CDS; useful for baselines/debugging, not for leveraging sharing.

In production, flexible configuration can be paired with logs/metrics to detect lost optimizations. If organizational policy mandates "refuse to start on unverified artifacts," enforce **signed provenance/digest verification at the deployment layer or pre-start trust wrapper**, rather than mistaking `-Xshare:on` for an authentication mechanism.

### 16.2. Never "Fall Back" by Fetching Archives from Untrusted Sources

When an archive cannot be used, it is generally safer to start **without the app archive** as designed and tested, accepting slower startup. Never download an arbitrary `.jsa` file just because it shares a JAR name or silences an error.

To restore AppCDS, rebuild the archive from trusted JDK/JARs. In recovery workflows, maintain logging, audits, and alerts for archive rejections.

## 17. Containers and Artifact Permissions

Containers have their own filesystem layers, mounts, UIDs/GIDs, and runtime security contexts. An image bundling `app.jsa` does not automatically block container processes from editing it if image permissions, mounts, or UIDs/GIDs permit writes.

When deploying:

- Bundle verified app JAR and archive into the image or mount them read-only.
- Run with a non-root runtime user.
- Restrict writable mounts solely to paths the app genuinely needs (logs, tmp, dedicated caches).
- Never share a writable directory between app uploads and archives.
- With multiple containers on one node, protect backing archives and provenance per image/release.
- Across separate nodes, never claim they share **the same physical RAM pages** merely from identical filenames.
- Check image digests, JDK builds, and archive/JAR compatibility per release.
- Monitor exit codes, CDS warnings, and fallbacks during rolling updates.

A container **read-only root filesystem** reduces risk, though it does not replace access controls in the image pipeline or base image trust. If an image was tampered with before deploy, read-only merely freezes the forged version.

### 17.1. Do Not Store Secrets in an Archive Thinking It Is Encrypted

`.jsa` is a JVM artifact, **not an encrypted secrets vault**. Never inject credentials or user data during training assuming the shared archive protects secrets. Application secrets management must remain independent of CDS.

## 18. Observability and Auditing

To tell "permissions right, archive skipped" apart from "archive modified," collect structured telemetry:

| Data | Why It Helps |
| --- | --- |
| JDK vendor/version/build | Archives fail across different runtimes |
| Archive path / release ID | Shows which build the process was configured to use |
| Artifact SHA-256 from trusted manifest | Confirms exact release bytes |
| Classpath/JAR digests | Detects JAR shifts relative to the archive |
| Runtime & release dir UID/GID/ACLs | Debugs permission denied and unexpected write access |
| `-Xlog:cds=info` logs | Shows JVM loading, mapping, or rejecting the archive |
| `-Xlog:class+load=info` for app classes | Confirms classes show `shared objects file` source |
| Startup exit code and stderr | Separates archive loading errors from business errors |
| Release changes and audit events | Traces who/when deployed or replaced artifacts |

Useful flags in test environments:

```bash
java -Xlog:cds=info -XX:SharedArchiveFile=app.jsa -cp app.jar ArchiveSecurityDemo
```

```bash
java -Xlog:class+load=info -XX:SharedArchiveFile=app.jsa -cp app.jar ArchiveSecurityDemo
```

Full logs can be huge and format varies by JDK. Enable selectively in smoke tests or diagnostics, rather than logging every loaded class in production by default.

### 18.1. Limit Information Exposure

Build paths, usernames/service names, Java home, JAR lists, and classpaths can leak infrastructure layout. Audits need enough detail for debugging without dumping secrets, sensitive environment variables, or user payloads.

## 19. Symptom-Based Troubleshooting

### 19.1. Permission Denied

Symptom: JVM cannot read/map the archive or cannot write it during creation.

Check:

1. Is the current step **dump** (needs create/write) or **runtime** (needs read)?
2. Under which identity is the process running?
3. Do all parent directories permit traversal?
4. Are file modes/ACLs/ownership correct?
5. Are symlinks or mount paths different from expected?
6. Is SELinux/AppArmor/container policy blocking access?
7. Was the file published under the expected release path?

**Do not fix by granting the runtime user Full Control over the JDK/release folder.** Grant exact least privilege needed for each role.

### 19.2. Checksum Verification Failed

Symptom: logs with `-XX:+VerifySharedSpaces` report a checksum mismatch.

Resolution:

1. Treat this archive as **untrusted for continued use**.
2. Do not patch bytes manually or ignore logs to keep treating it as approved.
3. Compare the file's digest against the trusted manifest.
4. Check transit, storage, filesystem errors, write permissions, and deployment events.
5. Replace with a verified artifact or rebuild from trusted JDK/JARs.
6. Re-run smoke tests and inspect class-load logs.

**A checksum failure may reflect accidental corruption, not automatically an attack.** If signs of unauthorized tampering appear, trigger security incident response per policy.

### 19.3. Hash Matches, Yet Archive Is Unusable

If SHA-256 matches the approved release while the JVM still rejects it, check:

- different JDK version/vendor/architecture at dump time;
- modified classpath/module path/JAR;
- incompatible VM flags;
- missing base archive for a dynamic archive;
- custom classloader or ineligible classes;
- different read/mapping permissions;
- CDS disabled at runtime or blocked by flags.

**Byte integrity does not guarantee runtime compatibility.**

### 19.4. JVM Runs, Yet AppCDS Is Inactive

A JVM may skip the archive under flexible config and still run the app. Inspect `-Xlog:class+load=info`: do application classes come from the shared archive or JAR? If only core classes share via the default archive, your application's AppCDS may not be working.

This is an **availability/performance** issue, not necessarily an integrity breach; do not fire security alerts over one slow startup alone.

## 20. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "Archive memory maps read-only, so the disk file can't be modified." | Memory protection and file/dir permissions are two separate layers |
| "`chmod 0444 app.jsa` secures the archive even in a world-writable dir." | Anyone able to modify directory entries can swap the path |
| "`IsReadOnly=True` on Windows proves ACLs are secure." | No: inspect owner, directory ACLs, and delete/rename rights |
| "Runtime user needs write permission on the archive to use AppCDS." | Runtime normally only reads; build/deployer handles writing |
| "CRC32 is the archive's digital signature." | No: only catches accidental corruption, never authenticates origin |
| "A hash just computed from the file proves the file is trustworthy." | Trust exists only when matched against an authenticated manifest/digest |
| "A signed JAR gives `app.jsa` the same signature automatically." | No: JAR signatures and archive artifacts are separate objects |
| "SHA-256 PASS means the JVM definitely loads AppCDS." | No: JDK/JAR/classpath/flag compatibility still applies |
| "`-Xshare:on` enables strict archive security mode." | No: it enforces CDS usage, mainly for testing |
| "Two JVMs using the same `.jsa` share a Java heap." | No: only eligible metadata/pages; heaps remain isolated |
| "Having a `.jsa` file means AppCDS is active." | Must check `shared objects file` logs for target classes |
| "Directory protection isn't needed if the file is read-only." | No: renaming, symlinks, and file swaps remain risks |
| "Changing JDK while keeping the old archive is fine since the hash matches." | Compatibility is not guaranteed |
| "`.jsa` can be updated in place while multiple processes read it." | Unsafe workflow; publish immutable new versions |
| "One archive works across any host/JDK/vendor/CPU." | No: format and compatibility bind to JVM and environment |
| "Archive rejection always means an attack." | Could be corruption, mismatch, permissions, flags, or storage failure |
| "A single-container app needs no archive checks." | It remains a JVM input artifact requiring provenance/permissions |
| "We can verify inside `main` before the JVM reads the archive." | No: the JVM may read the archive before `main` starts |
| "Both CRC32 and SHA-256 prove who published the file." | Neither proves publisher identity without trust/signatures |
| "Making the release dir globally writable makes ops easier." | Widens attack surface and operational error risks |
| "A read-only archive keeps secrets safe." | No: archives are not encrypted secret vaults |

## 21. Exercises with Solutions

### Exercise 1 — What Permissions Does the Runtime User Need?

A Java service just needs to start with `-XX:SharedArchiveFile=app.jsa`. Does the runtime user need write and delete rights on `app.jsa`?

**Answer:** No. Normally it only needs read permission and traverse rights on parent directories, while build/trusted deployer handles creating/writing.

### Exercise 2 — File chmod Alone

`app.jsa` has mode `0444`, yet its containing folder gives an untrusted user create/delete rights. Is this secure?

**Answer:** No. That user can replace the directory entry via directory permissions. Protect the entire directory tree, owners, symlinks, and rollout paths.

### Exercise 3 — CRC32

`-XX:+VerifySharedSpaces` is enabled. Does this prove an authorized publisher created the archive?

**Answer:** No. CRC32 is a checksum for accidental corruption. Source authentication requires artifact provenance, trusted/signed manifests, and access control.

### Exercise 4 — Self-Hashed File

A script downloads `app.jsa` and `app.jsa.sha256` from the same untrusted URL, and `sha256sum -c` reports OK. Can the archive be considered authenticated?

**Answer:** No. An attacker could replace both the archive and checksum file. Compare the hash against a manifest/attestation chain from a trusted source.

### Exercise 5 — CRC Passes, Archive Fails

SHA-256 also matches, yet the JVM rejects the archive after a JDK upgrade. Is this a contradiction?

**Answer:** No. Byte integrity and runtime compatibility are two separate requirements.

### Exercise 6 — Verification Timing

You put SHA-256 check logic inside `public static void main`. Does that guarantee the JVM has not read the archive yet?

**Answer:** No. The archive may be read during JVM startup before `main`. Verify beforehand in a deploy pipeline or trusted pre-start wrapper.

### Exercise 7 — Immutable Paths

Why is `release-A/app.jsa` and `release-B/app.jsa` better than overwriting `release/app.jsa` when multiple JVMs run?

**Answer:** You can build and verify before publishing, avoid mutating a file actively mapped by JVMs, and roll back cleanly to a verified JDK/JAR/archive bundle.

### Exercise 8 — `-Xshare:on`

If an archive is corrupted and the JVM runs with `-Xshare:on` and `-XX:+VerifySharedSpaces`, what can happen?

**Answer:** The JVM can report a checksum/mapping error and exit because `on` requires CDS. This flag fits controlled testing, not production defaults.

### Exercise 9 — Windows Read-Only

`Get-Item .\app.jsa` shows `IsReadOnly=True`. Is it guaranteed users cannot delete/replace the file at that path?

**Answer:** No. Inspect file ACLs, folder ACLs, delete/rename permissions, and process identity. The read-only attribute does not replace least-privilege ACLs.

### Exercise 10 — Verifying Application Classes

`app.jsa` exists and the JVM runs cleanly. Which command proves an app class loaded from the archive?

**Answer:** Enable `-Xlog:class+load=info` and look for the class name with `source: shared objects file`, alongside CDS logs if errors occur.

### Exercise 11 — Java Heap

Two JVMs share an archive and both increment a `static int counter` once. Does the counter become 2 system-wide?

**Answer:** No. Each process keeps independent static state; AppCDS shares eligible read-only metadata/pages, never heap data.

### Exercise 12 — AppCDS in Containers

Two containers on two nodes have identical `/app/app.jsa`. Do they share physical RAM pages?

**Answer:** No. Physical RAM belongs to each host; AppCDS does not share RAM across nodes. Each container still needs artifact trust and runtime compatibility.

### Exercise 13 — Handling a Checksum Failure

Production `app.jsa` mismatches the trusted manifest digest. Should you update the checksum file to match the existing archive?

**Answer:** No. Treat the archive as failing verification, quarantine it, find the root cause, and pull a verified copy or rebuild from trusted sources for a new release.

### Exercise 14 — Changing the JAR

An archive was created from `app.jar` vA; `app.jar` vB is deployed keeping A's archive. Why might the archive go unused?

**Answer:** The JVM validates class source/classpath compatibility; when the JAR changes it can reject the archive or skip matching classes. Rebuild the archive with release B's JAR, JDK, and flags.

### Exercise 15 — Minimal-Privilege Environment

Runtime can read `app.jsa` yet cannot traverse its parent folder. Can it open the archive?

**Answer:** On standard POSIX, no. Opening a file requires appropriate traversal rights along all path components, not just file permissions.

### Exercise 16 — Testing Tampered Archives

Why test byte corruption only on a temporary copy of an archive?

**Answer:** Archives are JVM input artifacts potentially shared by multiple processes. Editing a live production file can crash startups or disrupt rollouts; corruption tests must be isolated to avoid service disruption.

### Exercise 17 — Why Not Grant `Full Control`?

A Java service hits `Access denied` loading an archive. Should you grant `Everyone:F` on the release folder?

**Answer:** No. Identify the missing read/traverse permission and grant least privilege to the runtime user, keeping write/delete restricted to the trusted deployer.

### Exercise 18 — Hash vs. Source Trust

An archive has a valid SHA-256, downloaded from an unapproved URL. Is it trustworthy enough?

**Answer:** Depends on whether the expected digest was independently authenticated. Matching bytes against a signed/trusted release manifest is meaningful; comparing against data from an untrusted source is not.

## 22. Pre-Production Checklist

1. **Did the archive originate from a trusted JDK/JAR/training environment?**
2. **Are archive-creating accounts separated from app-running accounts?**
3. **Does the runtime user have read-only access rather than write/edit/delete on releases?**
4. **Are parent directories and symlinks protected against unauthorized path changes?**
5. **Were actual OS ACLs/ownership reviewed on the target OS?**
6. **Are user-writable/upload folders blocked from serving as archive locations?**
7. **Is the JDK's default CDS archive managed inside the runtime image?**
8. **Is the application archive versioned alongside JDK, JAR, and runtime image?**
9. **Is there a trusted/signed manifest or trusted artifact digest?**
10. **Is SHA-256 verified against the trusted digest before publishing?**
11. **Is it understood that CRC32 does not authenticate the publisher?**
12. **If using `VerifySharedSpaces`, is its accidental-corruption goal understood?**
13. **Did smoke tests run with the exact JDK/JAR/classpath?**
14. **Were application classes confirmed loading from `shared objects file`?**
15. **Is `-Xshare:on` avoided as a default production configuration?**
16. **Is a clean fallback policy designed when only AppCDS optimization is lost?**
17. **Is fail-fast verification enforced at trust checks if an artifact fails authentication?**
18. **Do updates stage before publishing, avoiding in-place edits of active archives?**
19. **Are release directories versioned with a clear rollback plan?**
20. **Are archives inside containers/images protected with non-root users and file permissions?**
21. **Are same-named files checked against different backing archives/hosts?**
22. **Are integrity errors, compatibility errors, and permission errors clearly distinguished?**
23. **Are JDK vendor/build, digests, and deploy events audited?**
24. **Are secrets kept out of archives and unnecessary environment logs?**
25. **Are corrupted-archive tests confined strictly to isolated test environments?**
26. **Are currently supported JDK/tool versions used?**
27. **Is it clear code inside `main` runs too late to guard pre-start archive reads?**
28. **Is an investigation runbook ready if digests change or archives alter unexpectedly?**

## 23. Summary

**AppCDS sharing relies on class metadata pages memory-mapped read-only across compatible JVMs; that alone does not protect the archive file on disk.** Safe operations require role-based permissions, locking down parent directories and release paths, building archives from trusted JDK/JARs, verifying digests/provenance prior to release, and never mutating published archives in place.

HotSpot's `-XX:+VerifySharedSpaces` catches accidental corruption via CRC32, yet **CRC32 is not cryptographic authentication**. SHA-256 proves an artifact matches an approved build only when the expected digest comes from a trusted source; signed manifests/trusted distribution channels and OS permissions address origin security. Even an integrity-verified archive can mismatch JDK/JAR versions, so smoke test and watch `cds`/`class+load` logs.

On modern JDKs, create dynamic archives with `-XX:ArchiveClassesAtExit`, load with `-XX:SharedArchiveFile`, and verify with `-Xlog:class+load=info`. Treat `.jsa` as an **immutable release artifact**, give runtime read access, restrict writes to the deployer, and keep rollback and fallback clear. This captures AppCDS startup and memory benefits without turning an optimization tool into an operational or security hazard.

### Official Technical Documentation

- [Oracle Java SE 17 — java command (VerifySharedSpaces, AppCDS, options)](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html)
- [Oracle Java SE 17 — Class Data Sharing](https://docs.oracle.com/en/java/javase/17/vm/class-data-sharing.html)
- [Oracle Java SE 25 — Class Data Sharing](https://docs.oracle.com/en/java/javase/25/vm/class-data-sharing.html)
- [JEP 310 — Application Class-Data Sharing](https://openjdk.org/jeps/310)
- [JEP 350 — Dynamic CDS Archives](https://openjdk.org/jeps/350)
- [Java SE 17 — MessageDigest](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/MessageDigest.html)
- [Java SE 17 — HexFormat](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/HexFormat.html)
- [Java SE 17 — Files](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html)
