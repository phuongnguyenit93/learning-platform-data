# Access Control Lists with `AclFileAttributeView` in Java

## 1. What Are ACLs Used For?

Files and directories have an **owner**, yet determining **who has permission to read, write, delete, alter attributes, or manage access rights** also depends on the operating system / file system's access-control mechanism. A common model is the *Access Control List* (**ACL**), consisting of an **ordered list** of *Access Control Entries* (**ACEs**). Each ACE binds an identity (principal) to a rule type, associated permissions, and inheritance flags.

For example, in a document management system:

- A service account reads files but cannot modify ACLs.
- Project leads can edit contents inside project directories.
- Another group can only view metadata.
- Certain permission rules may propagate down from a parent directory to child entries.

Java NIO.2 provides `java.nio.file.attribute.AclFileAttributeView` to **read or request replacing** a file's ACL on file systems supporting this view. The API dates from Java 7 and still works on Java 21 and modern JDKs; this lesson uses no legacy APIs.

~~~java
AclFileAttributeView view = Files.getFileAttributeView(
        path, AclFileAttributeView.class);

if (view != null) {
    List<AclEntry> current = view.getAcl();
    // Reading only; file permissions are unchanged.
}
~~~

This snippet is **illustrative** with an existing `Path path`; it requires imports for `Files`, `AclFileAttributeView`, `AclEntry`, `List`, and `IOException` handling. `view` can be `null` if the provider does not offer an ACL view, which does not mean the file lacks any other permission mechanism.

**Learning objectives:** master `AclFileAttributeView`, `AclEntry` structure, `AclEntryType` / `AclEntryPermission` / `AclEntryFlag`, reading and building ordered ACLs, understanding `setAcl()` replaces the whole list, looking up `UserPrincipal` properly, controlling write permissions, handling provider differences, inheritance, symlinks, and access-control errors.

**Guiding principle:** reading ACLs to inspect metadata is much safer than modifying permissions arbitrarily. `setAcl(...)` is a security-sensitive action that can break access; invoke it only when authorized and after full policy review.

## 2. Components of an ACE

`AclEntry` is an immutable object with four components:

| Component | Accessor | Meaning |
| --- | --- | --- |
| `type` | `entry.type()` | Rule type: ALLOW, DENY, AUDIT, ALARM |
| `principal` | `entry.principal()` | `UserPrincipal` identity the entry applies to |
| `permissions` | `entry.permissions()` | Set of `AclEntryPermission` values |
| `flags` | `entry.flags()` | Set of `AclEntryFlag` values for inheritance/propagation |

An ACL is an **ordered `List<AclEntry>`**, not a `Set`. Do not casually sort ACEs by account name, rule type, or permissions. In ACL models evaluated in order, changing the relative position of ALLOW/DENY entries changes meaning. Providers may also translate Java's NFSv4-based model into a native model, so actual enforcement must be verified on the target file system.

### 2.1. `AclEntryType`

| Constant | Role | Warning |
| --- | --- | --- |
| `AclEntryType.ALLOW` | Describes allowed permissions | Having an ALLOW entry does not guarantee access if other policies block it |
| `AclEntryType.DENY` | Describes denied permissions | Do not treat every ACL as an unordered boolean AND/OR |
| `AclEntryType.AUDIT` | Describes auditing intent in the ACL model | Provider may not map this to OS auditing |
| `AclEntryType.ALARM` | Describes alarm intent in the ACL model | Does not guarantee OS alarm functionality |

According to the `AclFileAttributeView` Javadoc, when a provider has no mapping for `AUDIT` or `ALARM`, `setAcl` **may ignore** those entries. Do not infer that creating an `AUDIT` entry in Java enables security logging.

### 2.2. Common `AclEntryPermission` Constants

| Constant | General Purpose |
| --- | --- |
| `READ_DATA` | Read file contents |
| `WRITE_DATA` | Write file contents |
| `APPEND_DATA` | Append data to end of file |
| `READ_ATTRIBUTES` | Read basic metadata |
| `WRITE_ATTRIBUTES` | Modify basic metadata |
| `READ_NAMED_ATTRS` | Read named attributes if available |
| `WRITE_NAMED_ATTRS` | Write named attributes if available |
| `READ_ACL` | Read the ACL list |
| `WRITE_ACL` | Modify the ACL |
| `WRITE_OWNER` | Request changing the owner |
| `DELETE` | Delete the object per applicable permissions |
| `DELETE_CHILD` | Delete a child entry per directory semantics |
| `EXECUTE` | Execute or traverse depending on entry type |
| `SYNCHRONIZE` | Synchronize access under the ACL model |

An `AclEntryPermission` is a **condition within an ACE**, not a final certificate that an account holds effective access. Reading a file can also require parent-directory traverse rights, proper account membership, absence of DENY rules or blocking OS policies, and the file still existing when opened.

**Principle of least privilege:** grant only permissions genuinely required. Especially avoid adding `WRITE_ACL`, `WRITE_OWNER`, `DELETE`, or `DELETE_CHILD` just to let a user read a document.

### 2.3. `AclEntryFlag` and Inheritance

| Flag | General Meaning |
| --- | --- |
| `AclEntryFlag.FILE_INHERIT` | Files created inside the directory can inherit the ACE |
| `AclEntryFlag.DIRECTORY_INHERIT` | Child directories can inherit the ACE |
| `AclEntryFlag.NO_PROPAGATE_INHERIT` | Limits further propagation to deeper levels |
| `AclEntryFlag.INHERIT_ONLY` | Entry targets inheritance, not necessarily applying directly to the current directory |

These flags **do not automatically write an entry into child files when building an ACE in memory**. Actual inheritance depends on the provider, native ACLs, and file creation. When an application must ensure a child file received permissions, re-read **the child file's own ACL** and verify effective permissions in the target environment.

## 3. What Kind of Attribute View Is `AclFileAttributeView`?

`AclFileAttributeView` extends `FileOwnerAttributeView`:

~~~text
FileAttributeView
     ↑
FileOwnerAttributeView
     ↑
AclFileAttributeView
~~~

Key methods:

- `getAcl()`: reads the **ordered list** of ACEs.
- `setAcl(List<AclEntry>)`: **replaces the current ACL** with the supplied list.
- `getOwner()`: reads the `UserPrincipal` of the file's owner.
- `setOwner(UserPrincipal)`: updates owner if file system and privileges allow.
- `name()`: view name is `"acl"`.

**Owner and ACL are two distinct concepts.** Owner identifies who owns the file; ACL describes multiple rules about principals and access. Having permission to edit file contents does not mean having permission to call `setAcl()`; changing owner also does not automatically create the ACL you might expect.

### 3.1. Obtaining the View and Handling Missing Support

~~~java
AclFileAttributeView view = Files.getFileAttributeView(
        file, AclFileAttributeView.class);

if (view == null) {
    throw new UnsupportedOperationException("ACL view unavailable");
}
List<AclEntry> entries = view.getAcl();
~~~

This is an illustrative snippet requiring `Path file` and `IOException` handling. `getFileAttributeView` returns `null` if the attribute view type is unsupported. Even when `view != null`, `getAcl` can still fail due to file deletion, denied access, I/O failure, or provider errors.

You can query `FileStore` capabilities via `supportsFileAttributeView(...)`, yet support checks do not replace **catching errors on the actual read/write calls**. The file system can change and real access permissions depend on context.

### 3.2. `getAcl()` Returns a Modifiable List — Without Changing Real Permissions Yet

The Javadoc states `getAcl()` returns a **modifiable** list for convenience in building a proposed ACL:

~~~java
List<AclEntry> current = view.getAcl();
List<AclEntry> proposed = new ArrayList<>(current);
proposed.add(0, newRule);
~~~

This is an illustrative snippet requiring `AclEntry newRule` and import `ArrayList`. These three lines mutate **in-memory data only**. No ACL changes occur on the file system until `view.setAcl(proposed)` is called.

Copying into an `ArrayList` preserves the initial snapshot for comparison. However, it **does not lock the ACL**; another actor can modify the file between `getAcl` and `setAcl`, causing a *read-modify-write* race.

### 3.3. Reading ACLs via Dynamic Attributes

The standard view name is `"acl"`. Supported dynamic attributes:

| Attribute | Actual Type | Type-Safe Equivalent Method |
| --- | --- | --- |
| `"acl:acl"` | `List<AclEntry>` | `getAcl()` |
| `"acl:owner"` | `UserPrincipal` | `getOwner()` |

~~~java
Object raw = Files.getAttribute(path, "acl:acl");
if (raw instanceof List<?>) {
    // Received a list; verify elements if needed.
}
~~~

This is an illustrative snippet inside a method handling `IOException`. `Files.getAttribute` returns `Object`, so proper type checking/casting is required. For clear ACL tasks, `AclFileAttributeView.getAcl()` is generally clearer and compiler-checked.

`Files.setAttribute(path, "acl:acl", newList)` is also a path to request replacing the ACL by attribute name; it **is no safer** than `setAcl(newList)`, and still requires authorization, error handling, and full-list review.

## 4. Building `AclEntry` via Builder Without Mutating Built Objects

Creating an ACE allowing only reading data and attributes:

~~~java
AclEntry readRule = AclEntry.newBuilder()
        .setType(AclEntryType.ALLOW)
        .setPrincipal(principal)
        .setPermissions(
                AclEntryPermission.READ_DATA,
                AclEntryPermission.READ_ATTRIBUTES)
        .build();
~~~

This is an **illustrative snippet**; `UserPrincipal principal` must be obtained or resolved from the matching provider. Determine clearly which identities are authorized to receive permissions. Never use an unauthorized principal supplied arbitrarily by a client.

`AclEntry` is immutable. To construct another entry with inheritance flags, use the copy builder:

~~~java
AclEntry inheritable = AclEntry.newBuilder(readRule)
        .setFlags(
                AclEntryFlag.FILE_INHERIT,
                AclEntryFlag.DIRECTORY_INHERIT)
        .build();
~~~

`AclEntry.newBuilder(readRule)` copies the four current components into a new builder. `setFlags` replaces the flags component; `build()` returns a distinct entry. `readRule` remains unchanged.

Inspecting components:

~~~java
boolean allows = readRule.type() == AclEntryType.ALLOW;
boolean hasReadData = readRule.permissions()
        .contains(AclEntryPermission.READ_DATA);
boolean hasNoFlags = readRule.flags().isEmpty();
~~~

These three checks describe **the in-memory Java entry**, not “real read access was granted”. Only authorized operations executed by the provider can update a file's ACL.

## 5. Complete Java 21 Program: Reading ACLs and Building Sample ACEs Without Changing Permissions

To ensure the example runs across operating systems, we **do not attempt to set ACLs** on real files. The program creates an isolated temp file, obtains the ACL view, reads owner and ACL, builds a few ACEs in memory, checks properties via booleans, and deletes only the resources it created.

Checks performed:

1. `view.name()`.
2. `view.getAcl()` returns a `List` of `AclEntry`.
3. `Files.getAttribute(file, "acl:acl")` returns a list.
4. Reading owner via `view.getOwner()` and `Files.getOwner`.
5. Building an `ALLOW` ACE with `READ_DATA`/`READ_ATTRIBUTES`.
6. `AclEntry.newBuilder(existing).build()` produces an equal entry.
7. Adding `FILE_INHERIT`/`DIRECTORY_INHERIT` to a new ACE **without updating the file system**.

Create `src/main/java/demo/AclAttributeViewExample.java`:

~~~java
package demo;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.AclEntry;
import java.nio.file.attribute.AclEntryFlag;
import java.nio.file.attribute.AclEntryPermission;
import java.nio.file.attribute.AclEntryType;
import java.nio.file.attribute.AclFileAttributeView;
import java.nio.file.attribute.UserPrincipal;
import java.util.List;

public final class AclAttributeViewExample {
    private AclAttributeViewExample() {}

    static void replaceAclIfAuthorized(Path path, List<AclEntry> desired)
            throws IOException {
        AclFileAttributeView view = Files.getFileAttributeView(
                path, AclFileAttributeView.class);
        if (view == null) {
            throw new UnsupportedOperationException("ACL view unavailable");
        }
        view.setAcl(desired);
    }

    public static void main(String[] args) throws IOException {
        Path folder = Files.createTempDirectory("acl-learning-");
        Path file = folder.resolve("sample.txt");
        try {
            Files.writeString(file, "hello ACL", StandardCharsets.UTF_8);
            AclFileAttributeView view = Files.getFileAttributeView(
                    file, AclFileAttributeView.class);

            if (view == null) {
                System.out.println("acl-view=unsupported");
                return;
            }

            List<AclEntry> entries = view.getAcl();
            UserPrincipal owner = view.getOwner();
            Object dynamicAcl = Files.getAttribute(file, "acl:acl");

            System.out.println("acl-view=" + view.name());
            System.out.println("acl-snapshot-readable=" + (entries != null));
            System.out.println("acl-entries-valid=" + entries.stream().allMatch(
                    entry -> entry.principal() != null
                            && entry.type() != null
                            && entry.permissions() != null
                            && entry.flags() != null));
            System.out.println("owner-name-present=" + !owner.getName().isBlank());
            System.out.println("owner-matches-files="
                    + owner.equals(Files.getOwner(file)));
            System.out.println("dynamic-is-list=" + (dynamicAcl instanceof List<?>));

            AclEntry sample = AclEntry.newBuilder()
                    .setType(AclEntryType.ALLOW)
                    .setPrincipal(owner)
                    .setPermissions(AclEntryPermission.READ_DATA,
                            AclEntryPermission.READ_ATTRIBUTES)
                    .build();
            System.out.println("sample-type=" + sample.type());
            System.out.println("sample-has-read="
                    + sample.permissions().contains(AclEntryPermission.READ_DATA));
            System.out.println("sample-flags-empty=" + sample.flags().isEmpty());
            System.out.println("copy-identical="
                    + AclEntry.newBuilder(sample).build().equals(sample));

            AclEntry inherited = AclEntry.newBuilder(sample)
                    .setFlags(AclEntryFlag.FILE_INHERIT,
                            AclEntryFlag.DIRECTORY_INHERIT)
                    .build();
            System.out.println("inherit-rule-has-directory-flag="
                    + inherited.flags().contains(AclEntryFlag.DIRECTORY_INHERIT));
        } finally {
            Files.deleteIfExists(file);
            Files.deleteIfExists(folder);
        }
    }
}
~~~

Java 21 commands from the directory containing `src/`:

~~~sh
javac --release 21 -encoding UTF-8 -Xlint:all -d out src/main/java/demo/AclAttributeViewExample.java
java -cp out demo.AclAttributeViewExample
~~~

**Exact stdout verified on the Windows default file system:**

~~~text
acl-view=acl
acl-snapshot-readable=true
acl-entries-valid=true
owner-name-present=true
owner-matches-files=true
dynamic-is-list=true
sample-type=ALLOW
sample-has-read=true
sample-flags-empty=true
copy-identical=true
inherit-rule-has-directory-flag=true
~~~

**On a file system not providing an ACL view**, the program can print:

~~~text
acl-view=unsupported
~~~

The `unsupported` branch exists so the code runs according to file-system capabilities; we do **not** claim it occurred on the Windows test machine. If permission is denied or I/O fails, the program can throw `IOException`; that is not the same situation as lacking view support.

### 5.1. Explaining the Results

- `acl-view=acl`: the official view name is `"acl"`.
- `acl-snapshot-readable=true`: `getAcl()` returns a `List`; ACE count is not printed because file systems have varying policies.
- `acl-entries-valid=true`: entries in the `List` have type/principal/permissions/flags components. If the `List` is empty, `allMatch` is still true; it does not prove the system contains any specific ACE.
- `owner-name-present=true`: the temp file's owner in the test environment has a non-empty name. Code avoids exposing real account names in stdout.
- `owner-matches-files=true`: `view.getOwner` and `Files.getOwner` match when the file does not change between reads.
- `dynamic-is-list=true`: `Files.getAttribute(..., "acl:acl")` exposes the ACL as a `List`.
- `sample-type=ALLOW`: entry built via Builder has type `ALLOW`.
- `sample-has-read=true`: `sample`'s permissions contain `READ_DATA`.
- `sample-flags-empty=true`: the sample rule sets no inheritance flags.
- `copy-identical=true`: the copy builder creates an entry equal to the original.
- `inherit-rule-has-directory-flag=true`: the new entry includes `DIRECTORY_INHERIT`.

The `replaceAclIfAuthorized` helper is **syntax-checked by the compiler** yet **not called in `main`**. Thus no `setAcl` runs in this test, leaving temp and user file ACLs untouched.

## 6. `setAcl`: Replaces the List, Not “Adds One Entry”

A common danger is seeing `getAcl()` return a `List` and thinking `setAcl` acts like `addPermission`. In fact:

~~~java
view.setAcl(proposed);
~~~

This method **updates/replaces the file's entire ACL list** per the API contract. Sending only `List.of(newRule)` can wipe out existing rules. That can lock users out, grant unintended access, or break security policies.

**Do not execute real updates just to test syntax.** A fuller illustration of an administrative workflow:

~~~java
AclFileAttributeView view = Files.getFileAttributeView(
        path, AclFileAttributeView.class);
if (view == null) {
    throw new UnsupportedOperationException("ACL unsupported");
}

List<AclEntry> previous = view.getAcl();
List<AclEntry> proposed = new ArrayList<>(previous);
proposed.add(0, approvedReadRule); // Position is only an example; must be reviewed.
view.setAcl(proposed);             // Updates the ENTIRE ACL.
~~~

This is a **security-sensitive illustration**, assuming code has already authenticated the caller, `path`, and `approvedReadRule`. Never expose it as a public API allowing untrusted users to insert rules arbitrarily; index `0` is also not appropriate for every ACL.

### 6.1. Controlled Workflow When Updates Are Required

Before calling `setAcl` in a real system:

1. Verify which files/directories the requester **is authorized** to modify ACLs on, and the maximum permissions allowed.
2. Verify the target file, provider, and symbolic-link policy; never simply accept a client path and write with high privileges.
3. Look up principals from the target file system rather than constructing accounts from arbitrary strings.
4. Read the current ACL and capture a snapshot for review or rollback when policy allows.
5. Specify additions/removals using *least privilege*: for example, do not add `WRITE_ACL` or `WRITE_OWNER` if only reading is needed.
6. Preserve ACE ordering intentionally; examine `DENY` rules, inheritance flags, and existing entries.
7. Review the entire proposed list before setting; **do not review only the new entry**.
8. Call `setAcl` and handle I/O/provider/permission errors explicitly.
9. Read back the ACL with `getAcl` to inspect what the provider stored/mapped.
10. Test effective access using a valid test account if required by business rules, and record an audit log per policy.

### 6.2. No Universal Compare-and-Swap for ACLs

If two processes run concurrently:

~~~text
T1: reads ACL [A]
T2: reads ACL [A]
T1: adds B -> setAcl([A,B])
T2: adds C -> setAcl([A,C])
Final result may lose B.
~~~

This is a race diagram. `getAcl` -> modify `List` -> `setAcl` is not an atomic version-checked transaction. Do not fix it by blindly retrying over a stale ACL; that can overwrite newer administrative changes. Coordinate writers, track versions/snapshots, and re-review before writing via mechanisms outside this API.

### 6.3. Do Not Assume `setAcl` Is a Transaction

Java does not promise `setAcl` will roll back all state if an error occurs mid-way. Updating an ACL can also affect related security attributes depending on the file system. Where safety is critical, test on the target provider/OS and have a recovery plan rather than promising snapshot restoration produces an exact byte-for-byte identical result in every environment.

## 7. Resolving Principals for the Exact File System

When business logic requires adding permissions for an authenticated account, use `UserPrincipalLookupService`:

~~~java
UserPrincipalLookupService lookup =
        path.getFileSystem().getUserPrincipalLookupService();

UserPrincipal user = lookup.lookupPrincipalByName(accountName);
~~~

This snippet is illustrative with `Path path` and `String accountName`. Obtain the lookup service from **`path.getFileSystem()`**, because an account from provider A may be unusable on provider B.

- `UserPrincipalNotFoundException` if no principal matches the name.
- Other `IOException` if the identity system/I/O fails.
- `UnsupportedOperationException` if the provider does not implement lookup.
- `ProviderMismatchException` when an ACE contains a principal not belonging to the same provider as the ACL view being written.

`GroupPrincipal` extends `UserPrincipal`, represents a **group**, and has `lookupPrincipalByGroupName(...)`. Do not assume every OS/provider uses the same group name format or can resolve the same accounts. `UserPrincipal.getName()` is an implementation-supplied name, **not a universal ID** for cross-platform authorization.

### 7.1. Why Not Print Real ACL Lists to Stdout?

ACLs can contain user names, corporate groups, or service identities. In production environments, printing all principals and permissions to public logs can leak administrative information. The example in Section 5 checks only booleans and keeps real account names out of the documentation.

When auditing is required, log actor/target/changes per the system's security and personal-data policies rather than arbitrary console output.

## 8. Provider Dependency and Mapping from NFSv4 ACLs

The `AclEntry` model is based on NFSv4 ACLs, though Windows, POSIX, or other file systems may use their own native representations. `AclFileAttributeView` applies only when the file system supports NFSv4 ACLs or an appropriate mapping.

| Case | Keep in Mind |
| --- | --- |
| Windows provider supporting ACL view | Can read ACLs, though entries are translated from the native security model |
| File system supporting only POSIX owner/group/mode | Do not infer it supports `AclFileAttributeView` |
| ZIP or specialized providers | `getFileAttributeView` may return `null` |
| Native ACL containing rules without full mapping | `getAcl` / `setAcl` depend on provider; updates may be rejected |
| `AUDIT` or `ALARM` lacking mapping | `setAcl` may ignore those entries |
| New ACL affects other permission metadata | Related permissions or attributes may change |

The Javadoc notes that when an ACL cannot be translated in a way guaranteeing the requested level of security, the provider should reject it with `IOException`. Hence, **never assume a syntactically valid Java list will definitely be stored verbatim by the file system**.

### 8.1. POSIX Permissions Are Not Full ACLs

`PosixFileAttributeView` provides owner, group, and mode permissions under the POSIX model. It differs from `AclFileAttributeView`. For example:

~~~java
PosixFileAttributeView posix = Files.getFileAttributeView(
        path, PosixFileAttributeView.class);
if (posix != null) {
    PosixFileAttributes attrs = posix.readAttributes();
    // attrs.owner(), attrs.group(), attrs.permissions()
}
~~~

This is an illustrative snippet requiring imports `PosixFileAttributeView` / `PosixFileAttributes` and `IOException` handling. If `posix == null`, do not assume the machine has no access control at all; the provider may support ACLs under a different model.

Do not try to collapse every ACL into a single mode number like `0644` and think nothing is lost—allow/deny entries, inheritance, and specific principals are usually richer.

## 9. Symbolic Links and `LinkOption.NOFOLLOW_LINKS`

By default, `Files.getFileAttributeView(path, AclFileAttributeView.class)` follows symbolic links when `path` points to a target. To request a view relating to the link itself:

~~~java
AclFileAttributeView linkView = Files.getFileAttributeView(
        linkPath,
        AclFileAttributeView.class,
        LinkOption.NOFOLLOW_LINKS);
~~~

This is an illustrative snippet; a file system may disallow accessing a symlink's own ACL or disallow certain operations under this link option.

Do not infer that `NOFOLLOW_LINKS` creates an absolute sandbox. Whenever files/links/directories can change between check and operation, **TOCTOU** (*time-of-check to time-of-use*) still exists. `getAcl` is only metadata read at that instant; a later `setAcl` can hit a different object if the path was swapped.

In sensitive administrative tools, combine OS permissions, file-object verification, symlink handling, and file-system-appropriate access primitives. Never build authorization solely from `Path.normalize()` or `startsWith(root)` string checks and believe escaping the root is impossible.

## 10. Effective Permissions Cannot Be Inferred from One ACE

An easily misunderstood scenario:

~~~text
ACE: ALLOW READ_DATA for user A
Reality: user A still cannot read the file.
~~~

There is no contradiction. Possible reasons:

- A `DENY` entry or another rule in the native model.
- Missing traverse permission on parent directories.
- The user's process does not hold the expected group/principal membership.
- OS policies, privilege levels, or security contexts block access.
- The file/symlink changed before opening.
- Provider mapping did not interpret the entry as expected.

`Files.isReadable(file)` is a best-effort check under the current identity and likewise **does not** compute effective access for another principal. To verify security policies, test opening/writing the real file in a test environment with valid test accounts and handle failures of those operations.

The ACL view also provides `getOwner()` because it extends `FileOwnerAttributeView`, yet owner does not equal ACL, and `view.setOwner(...)` differs from `view.setAcl(...)`.

## 11. Important Errors and Exceptions

| Scenario | Symptom | Appropriate Handling |
| --- | --- | --- |
| ACL view unsupported | `getFileAttributeView(...) == null` | Stop ACL workflow or use another supported model per spec |
| File deleted / path changed | `NoSuchFileException` or `IOException` | Do not trust prior check results |
| Insufficient permission to read/write ACL | `AccessDeniedException` or `IOException` | Report error and do not escalate privileges arbitrarily |
| Principal does not exist | `UserPrincipalNotFoundException` | Verify account/domain/lookup |
| Principal belongs to another provider | `ProviderMismatchException` | Look up on the target file system |
| Invalid ACL; mapping cannot guarantee semantics | `IOException` on `setAcl` | Do not overwrite blindly; check policy/native ACL |
| Lookup unsupported | `UnsupportedOperationException` | Handle provider limitation |
| Another writer changes ACL after read | Logical conflict or lost update | Coordinate concurrency; do not blindly retry stale ACL |
| Specific flags/ACE types unsupported | Mapped or ignored per contract | Re-read ACL and verify real OS permissions |

Note that errors can happen at **API invocation time**, not only when obtaining the view. For example, `view != null`, yet `getAcl()` throws `IOException` because of missing permissions, a changed file system, or I/O errors.

Catching `Exception` and returning an empty list is a dangerous anti-pattern: an ACL unreadable due to permission denial does not mean the file **has zero ACEs**. Report errors accurately so business decisions are never built on fake state.

## 12. Common Mistakes

**Mistake 1: “Modifying the `List` returned by `getAcl` automatically changes the file.”**  
No; the `List` is in-memory data. Only an authorized and successful `setAcl` call requests writing the real ACL.

**Mistake 2: “`setAcl(List.of(newRule))` adds a permission while keeping old rules.”**  
No. `setAcl` replaces the ACL, potentially wiping existing entries; very dangerous on shared files.

**Mistake 3: “ACLs can be sorted by account to look nicer.”**  
Never sort the list you are about to write back. An ACL is an ordered list and ordering can change effective access.

**Mistake 4: “`ALLOW READ_DATA` guarantees the file can be read.”**  
No. Parent directory permissions, `DENY` entries, account state, and OS policies can still block it.

**Mistake 5: “Having `FileOwnerAttributeView` guarantees having `AclFileAttributeView`.”**  
No. ACL view extends owner view, yet a provider with owner support need not support ACLs.

**Mistake 6: “All Linux/Windows/ZIP providers implement ACLs identically.”**  
No. Inspect views, native mappings, and policies on each file system.

**Mistake 7: “Building a rule with `AclEntry.Builder` grants the permission.”**  
No. The builder only creates a Java object. No file write operation has occurred.

**Mistake 8: “Inheritance flags immediately apply to every existing child file.”**  
No. Inheritance follows file-system semantics, may apply only when creating new objects, and depends on the provider. Read the child file's actual ACL when verification is needed.

**Mistake 9: “`AUDIT`/`ALARM` definitely writes security logs.”**  
No. Providers can ignore them when no mapping exists.

**Mistake 10: “Accepting an account name string is enough to set an ACL.”**  
No. You must resolve the principal on the right provider and authorize the requester.

**Mistake 11: “If reading the ACL succeeds, setting the ACL will surely succeed.”**  
No. Reading metadata and modifying permissions require different privilege levels.

**Mistake 12: “`NOFOLLOW_LINKS` eliminates all security risks.”**  
No. It only alters link handling in one API call; TOCTOU and OS permissions must be addressed separately.

## 13. Practice Exercises with Answers

**Question 1.** What are the main methods of `AclFileAttributeView`?

**Answer:** `getAcl()` and `setAcl(List<AclEntry>)`; because it extends `FileOwnerAttributeView`, it also has `getOwner()` and `setOwner()`.

**Question 2.** What are the four components of an `AclEntry`?

**Answer:** `type`, `principal`, `permissions`, `flags`.

**Question 3.** Can you call `new AclEntry()` to create an entry?

**Answer:** No. Use `AclEntry.newBuilder()`, configure its components, and call `build()`. The built entry is immutable.

**Question 4.** An `AclEntryType.ALLOW` ACE includes `READ_DATA`; does that guarantee every program of that user can read the file?

**Answer:** No; policies and other rules, parent directory permissions, security contexts, and file-system state can affect access.

**Question 5.** When calling `Files.getAttribute(file, "acl:acl")`, what is the compile-time return type?

**Answer:** `Object`. `getAcl()` is typed as `List<AclEntry>`, making it clearer when working directly with ACLs.

**Question 6.** `getAcl()` returns a modifiable `List`. Has `entries.add(rule)` changed file permissions yet?

**Answer:** Not yet. A successful `setAcl(entries)` call is required if actually permitted and intended to replace the ACL.

**Question 7.** Why shouldn't you call `view.setAcl(List.of(rule))` to “just add read permission”?

**Answer:** Because the API **replaces the entire ACL** with the supplied list. This can erase critical existing entries.

**Question 8.** Why obtain `UserPrincipalLookupService` from `path.getFileSystem()`?

**Answer:** Principals and name resolution depend on the provider; a principal from another provider can cause `ProviderMismatchException` on write.

**Question 9.** In the example, why was the `replaceAclIfAuthorized` helper not invoked?

**Answer:** To avoid modifying real access permissions in a lesson, especially without authorization to alter ACLs. The code is verified by the compiler, while execution belongs in an authorized administrative workflow.

**Question 10.** Does `AclEntryFlag.FILE_INHERIT` guarantee all existing child files already received that rule?

**Answer:** Not necessarily. Inheritance follows file-system semantics, may apply only at creation of new objects, and depends on the provider. Read the child file's actual ACL when verification is needed.

**Question 11.** A file system has only POSIX mode bits and no ACL view. Does that mean it cannot restrict access?

**Answer:** No. POSIX permissions are another access-control model. Lacking `AclFileAttributeView` does not mean lacking access control.

**Question 12.** Two writers read the ACL concurrently, each adds an entry, and both call `setAcl`. Can an update be lost?

**Answer:** Yes. The API does not provide compare-and-swap over the read-modify-write sequence; the second writer can overwrite the list with a modified stale snapshot.

## 14. Checklist and Official Sources

- [ ] Verify the ACL view is supported by the provider and check `view != null`.
- [ ] Remember an ACL is an **ordered `List<AclEntry>`**, not an unordered set.
- [ ] Distinguish `AclEntryType.ALLOW`, `AclEntryType.DENY`, `AUDIT`, and `ALARM`.
- [ ] Review `AclEntryPermission` under the **least privilege** principle.
- [ ] Understand `AclEntryFlag` represents provider-dependent inheritance and propagation flags.
- [ ] Use `AclEntry.newBuilder()` or `newBuilder(existing)` to construct immutable ACEs.
- [ ] `getAcl()` only reads; `setAcl(list)` **replaces the entire** real ACL.
- [ ] Do not treat `getAcl()` + `setAcl()` as a CAS transaction.
- [ ] Look up principals from the exact file system; never guess OS accounts.
- [ ] When writes are necessary, include authorization, backup/snapshot, order review, effective verification, and auditing.
- [ ] Re-read the ACL to inspect mapping, while not assuming real access depends solely on readable metadata.
- [ ] With symlinks, set the `NOFOLLOW_LINKS` policy and evaluate races/TOCTOU.
- [ ] If ACL view is unsupported, never assume files lack all security.
- [ ] Never use Java tutorial examples to modify ACLs on user or system files.
- [ ] Use only APIs still supported on modern JDKs, avoiding legacy approaches.

**Java SE 21 Javadoc:**

- [AclFileAttributeView](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/attribute/AclFileAttributeView.html): reading/replacing ACLs, inheriting owner view, mapping, and dynamic attributes.
- [AclEntry](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/attribute/AclEntry.html): four ACE components, builder, immutability.
- [AclEntryType](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/attribute/AclEntryType.html): `ALLOW`, `DENY`, `AUDIT`, `ALARM`.
- [AclEntryPermission](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/attribute/AclEntryPermission.html): permissions expressible in an entry.
- [AclEntryFlag](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/attribute/AclEntryFlag.html): inheritance flags.
- [UserPrincipalLookupService](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/attribute/UserPrincipalLookupService.html): looking up users/groups per provider.
- [Files.getFileAttributeView](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/Files.html#getFileAttributeView(java.nio.file.Path,java.lang.Class,java.nio.file.LinkOption...)): obtaining the view and symlink options.
- [PosixFileAttributeView](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/attribute/PosixFileAttributeView.html): related POSIX model.
- [LinkOption](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/LinkOption.html): `NOFOLLOW_LINKS` policy.

**Conclusion:** `AclFileAttributeView` lets Java programs read and manage **ordered ACE lists** when supported by the file system. Doing it right requires more than `getAcl` / `setAcl` syntax—it requires understanding principal identity, permissions, ordering, inheritance, provider mappings, and administrative privileges. Learning should start with reading ACLs and building rules in memory; every real ACL write must pass through an authorized security workflow.